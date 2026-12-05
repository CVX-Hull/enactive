"""Rolling Wake-segment Sleep (`sleep-consolidation/2`) publishing private `operational-notes/2`.

Sleep claims disjoint closed Wake segments `{session, op_seq_range, attempt_range}` strictly below the store's
`settled_through` and the foreground attempt frontier, reads them in short bounded pages, runs the model through
the shared loopback spend broker with no game or lineage lock held, and publishes each revision with the six-field
`operational-notes-head/1` compare-and-swap. It never mutates the claimed parent checkpoint in `lineage-head/2`.
A worker that returns after close-out, a successor launch or Pause is refused by that same compare-and-swap.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import time
from typing import Callable
from uuid import uuid4

from harness.curator import operational_notes as notes
from harness.jsonio import canonical, strict_loads
from harness.trace import snapshot
from tools import campaign_resume as boundary, lineage_head
from tools.curator_host import sleep_gate, sleep_model, wake_metrics

SCHEMA = 'sleep-consolidation/2'
STATE_SCHEMA = 'sleep-state/1'
FROZEN_FILES = (
    'harness/curator/operational_notes.py', 'tools/curator_host/sleep.py', 'tools/curator_host/sleep_gate.py',
    'tools/curator_host/sleep_model.py', 'tools/curator_host/wake_metrics.py', 'tools/lineage_head.py',
    'docs/player-guide.md',
)
NOTES_DIRECTORY = 'operational-notes'
STATE_DIRECTORY = 'sleep'
MAX_SEGMENT_OPS = 4096
OP_PAGE_LIMIT = 256
DISPOSITIONS = ('published', 'abstained', 'rejected', 'failed')
ERRORS = (OSError, ValueError, TypeError, KeyError, sqlite3.Error, ArithmeticError, RecursionError,
          snapshot.SnapshotError, snapshot.ReadRefused)
# Message fragments of `Lineage.publish_operational_notes` refusals, in matching order.
CAS_REASONS = (
    ('permanently fenced', 'claim_paused_terminal'), ('pinned inputs', 'pinned_inputs_mismatch'),
    ('requires a claim in state', 'claim_not_active'), ('session, claim or parent', 'claim_superseded'),
    ('base or cursor', 'notes_base_or_cursor_stale'), ('must advance', 'notes_cursor_not_advancing'),
)


@dataclass(frozen=True)
class Binding:
    """The actively held launch claim a Sleep worker is bound to."""
    session: str
    claim_id: str
    manifest_sha256: str
    parent_checkpoint_sha256: str | None


@dataclass(frozen=True)
class NotesBase:
    notes_sha256: str | None
    cursor: int


@dataclass
class Segment:
    segment_id: str
    session: str
    op_seq_range: tuple[int, int]
    attempt_range: tuple[int, int]
    wake_tokens: int
    wake_complete: bool
    observations: dict = field(default_factory=dict, compare=False)

    def row(self) -> dict:
        return dict(segment_id=self.segment_id, session=self.session, op_seq_range=list(self.op_seq_range),
                    attempt_range=list(self.attempt_range))


def _digest(value) -> str:
    return hashlib.sha256((canonical(value, sort_keys=True) + '\n').encode()).hexdigest()


def pinned_inputs(binding: Binding, root: Path = boundary.ROOT) -> str:
    """The authoritative attempt input pin: the frozen Sleep sources bound to one launch claim."""
    files = {}
    for name in FROZEN_FILES:
        path = root / name
        if path != path.resolve(strict=True) or not path.is_file():
            raise ValueError(f'{name}: frozen Sleep input is not a canonical regular file')
        files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return _digest(dict(schema='sleep-pinned-inputs/1', session=binding.session, claim_id=binding.claim_id,
                        manifest_sha256=binding.manifest_sha256,
                        parent_checkpoint_sha256=binding.parent_checkpoint_sha256, files=files))


def cas_reason(error: ValueError) -> str:
    message = str(error)
    return next((reason for fragment, reason in CAS_REASONS if fragment in message), 'notes_cas_rejected')


# ---------------------------------------------------------------------------------- notes content store


def notes_path(lineage: lineage_head.Lineage, digest: str) -> Path:
    return lineage.path / NOTES_DIRECTORY / f'{digest}.json'


def store_notes(lineage: lineage_head.Lineage, document: dict) -> str:
    """Write one immutable, content-addressed revision. A reader only trusts one a CAS pointed at."""
    raw = notes.encoded(notes.validate(document))
    digest = hashlib.sha256(raw).hexdigest()
    path = notes_path(lineage, digest)
    if not boundary._present(path):
        lineage_head._mkdir(path.parent)
        boundary.atomic_sidecar(path, raw, durable=True)
    return digest


def read_notes(lineage: lineage_head.Lineage, digest: str | None, *, world: str, label: str) -> dict | None:
    if digest is None:
        return None
    raw = boundary._bytes(notes_path(lineage, digest), 4 * 1024 * 1024)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('Operational Notes revision differs from its digest')
    return notes.validate(strict_loads(raw), lineage_key=lineage.key, world=world, lineage=label)


def read_binding(lineage: lineage_head.Lineage, session: str) -> tuple[Binding, NotesBase]:
    """Under the short lineage lock: the active claim for `session` and the current Notes base and cursor."""
    with lineage.locked():
        head, _ = lineage.read()
        claim = lineage_head._claim_in(head, 'active')
        if claim['session'] != session:
            raise ValueError('Sleep session is not the actively claimed session')
        binding = Binding(session, claim['claim_id'], claim['manifest_sha256'], head['checkpoint_sha256'])
        pointer = lineage.read_notes_head()
        if pointer is not None and (pointer['session_id'], pointer['claim_id']) == (session, claim['claim_id']):
            return binding, NotesBase(pointer['notes_sha256'], pointer['notes_cursor'])
        parent = head['checkpoint']
        return binding, NotesBase(parent['notes_tip'] if parent else None, 0)


# ------------------------------------------------------------------------------------- durable state


class State:
    """`sleep-state/1`: the segment claims, the incremental Wake meter and the Sleep token ledger."""

    def __init__(self, lineage: lineage_head.Lineage, session: str):
        self.directory = lineage.path / STATE_DIRECTORY / session
        self.path = self.directory / 'state.json'
        self.session = session

    @contextmanager
    def locked(self, claim_id: str):
        lineage_head._mkdir(self.directory)
        with lineage_head.exclusive_lock(self.directory / 'sleep.lock', create=True, wait=True):
            if boundary._present(self.path):
                value = boundary._object(self.path, STATE_SCHEMA, limit=64 * 1024 * 1024)
                if value['session'] != self.session or value['claim_id'] != claim_id:
                    raise ValueError('Sleep state belongs to another session or claim')
                wake_metrics.valid_state(value['wake'])
            else:
                value = dict(schema=STATE_SCHEMA, session=self.session, claim_id=claim_id, claimed_through=0,
                             wake=wake_metrics.new_state(), segments={}, attempts={})
            yield value
            boundary.atomic_sidecar(self.path, value, replace=True, durable=True)

    def read(self) -> dict:
        return boundary._object(self.path, STATE_SCHEMA, limit=64 * 1024 * 1024)


def totals(state: dict) -> dict:
    """Cumulative Sleep usage across every attempt, retry and rejection; a reservation counts in full."""
    rows = list(state['attempts'].values())
    per_segment: dict[str, int] = {}
    for row in rows:
        per_segment[row['segment_id']] = per_segment.get(row['segment_id'], 0) + 1
    return dict(sleep_tokens=sum(row['tokens'] for row in rows), sleep_attempts=len(rows),
                sleep_retries=sum(count - 1 for count in per_segment.values()),
                sleep_rejections=sum(row['disposition'] == 'rejected' for row in rows),
                sleep_usage_complete=all(row['complete'] for row in rows))


def remaining_budget(state: dict) -> int:
    return max(0, wake_metrics.rsi_budget(state['wake']['tokens']) - totals(state)['sleep_tokens'])


# ------------------------------------------------------------------------------------- segments


def read_closed_range(run: Path, start: int, *, session: str, limit: int = MAX_SEGMENT_OPS):
    """Short bounded-page reads (each closes its own SQLite connection) of closed operations after `start`.

    Closed means strictly below `settled_through`, or at it once the store is sealed. Returns
    `(end_seq, observations)`, with `end_seq == start` when nothing is closed yet."""
    end, observations, cursor = start, {}, start
    while end - start < limit:
        page = snapshot.read_page(run, cursor, 0, op_page_limit=min(OP_PAGE_LIMIT, limit - (end - start)),
                                  change_page_limit=1)
        if page.session != session:
            raise ValueError('Sleep store belongs to another session')
        bound = page.settled_through if page.sealed else page.settled_through - 1
        rows = [row for row in page.operations if row['seq'] <= bound]
        if not rows:
            break
        for source in page.sources:
            if source['op_seq'] is not None and rows[0]['seq'] <= source['op_seq'] <= rows[-1]['seq']:
                metadata = strict_loads(source['metadata'])
                observations[source['id']] = sleep_gate.Observation(
                    session, source['op_seq'], metadata['sha256'], source['created_wall'], metadata.get('clock_label'))
        end, cursor = rows[-1]['seq'], rows[-1]['seq']
        if len(rows) < len(page.operations):
            break
    return end, observations


class Sleep:
    """One session's rolling Sleep worker.

    `frontier_attempt(end_seq)` is the host's foreground attempt frontier for a segment closing at `end_seq`: the
    first foreground attempt that segment does not close. `traces()` names each actor's `host.jsonl`."""

    def __init__(self, lineage: lineage_head.Lineage, run: Path, *, session: str, world: str, label: str,
                 traces: Callable[[], dict[str, Path]], frontier_attempt: Callable[[int], int],
                 broker_url: str | None = None, settings: sleep_model.ModelSettings | None = None,
                 pin_inputs: Callable[[Binding], str] = pinned_inputs,
                 evidence: Callable[[dict], dict] | None = None):
        if lineage_head.lineage_key(world, label) != lineage.key:
            raise ValueError('Sleep world and lineage labels differ from the lineage key')
        self.lineage, self.run, self.session, self.world, self.label = lineage, Path(run), session, world, label
        self.traces, self.frontier_attempt = traces, frontier_attempt
        self.broker_url, self.settings, self.pin_inputs, self.evidence = broker_url, settings, pin_inputs, evidence
        self.state = State(lineage, session)

    # -- claiming a disjoint closed segment ----------------------------------------------------
    def claim_segment(self) -> Segment | None:
        binding, base = read_binding(self.lineage, self.session)
        with self.state.locked(binding.claim_id) as state:
            for identity, row in state['segments'].items():
                if row['state'] == 'released':
                    row['state'] = 'open'
                    return self._segment(identity, row)
            start = max(state['claimed_through'], base.cursor)
            end, observations = read_closed_range(self.run, start, session=self.session)
            if end <= start:
                return None
            before = state['wake']['attempts']
            wake_metrics.advance(state['wake'], self.traces(), below_attempt=self.frontier_attempt(end))
            identity = uuid4().hex
            row = dict(state='open', op_seq_range=[start + 1, end],
                       attempt_range=[before + 1, state['wake']['attempts']],
                       wake_tokens=state['wake']['tokens'], wake_complete=state['wake']['complete'])
            state['segments'][identity] = row
            state['claimed_through'] = end
            return self._segment(identity, row, observations)

    def _segment(self, identity: str, row: dict, observations: dict | None = None) -> Segment:
        first, last = row['op_seq_range']
        if observations is None:
            end, observations = read_closed_range(self.run, first - 1, session=self.session, limit=last - first + 1)
            if end != last:
                raise ValueError('Closed Wake segment is no longer readable')
        return Segment(identity, self.session, (first, last), tuple(row['attempt_range']),
                       row['wake_tokens'], row['wake_complete'], observations)

    # -- one segment, end to end ---------------------------------------------------------------
    def consolidate(self, segment: Segment, *, candidate=None, transitions=()) -> dict:
        """Gate and publish one proposal for `segment`; every failure leaves the notes head untouched."""
        started = time.time()
        try:
            binding, base = read_binding(self.lineage, self.session)
        except ValueError as exc:
            return dict(schema=SCHEMA, session=self.session, wake_segment=segment.row(), disposition='rejected',
                        reason=cas_reason(exc), notes_sha256=None, started_wall=started, ended_wall=time.time())
        summary = dict(schema=SCHEMA, sleep_id=uuid4().hex, session=self.session, lineage_key=self.lineage.key,
                       wake_segment=segment.row(), notes_base=base.notes_sha256, notes_cursor_before=base.cursor,
                       disposition=None, reason=None, notes_sha256=None, tokens=None, started_wall=started)
        attempt = None
        try:
            summary['pinned_inputs_sha256'] = self.pin_inputs(binding)
            disposition, reason, attempt = self._run(segment, binding, base, candidate, transitions, summary)
        except ERRORS as exc:
            print(f'sleep: {exc}', file=sys.stderr)
            disposition, reason = 'failed', 'sleep_consolidation_failed'
        self._finish(binding, segment, attempt, disposition, reason)
        with self.state.locked(binding.claim_id) as state:
            summary['tokens'] = dict(totals(state), wake_foreground_tokens=state['wake']['tokens'],
                                     wake_usage_complete=state['wake']['complete'],
                                     rsi_tax_budget_tokens=wake_metrics.rsi_budget(state['wake']['tokens']),
                                     rsi_tax_limit_ratio=wake_metrics.THRESHOLD)
        summary.update(disposition=disposition, reason=reason, ended_wall=time.time())
        return summary

    def _run(self, segment, binding, base, candidate, transitions, summary):
        previous = read_notes(self.lineage, base.notes_sha256, world=self.world, label=self.label)
        seed = self._seed(previous, base.notes_sha256)
        observations = dict(segment.observations)
        if self.evidence is not None:
            observations = self.evidence(observations)
        attempt = None
        if candidate is None:
            if self.broker_url is None or self.settings is None:
                return 'abstained', 'no_model_configured', None
            if not segment.wake_complete or segment.wake_tokens <= 0:
                return 'abstained', 'wake_usage_unusable_or_zero', None
            if not transitions and not any(item.evidence for item in observations.values()):
                return 'abstained', 'noisy_or_unresolved_evidence', None
            attempt, candidate, failure = self._model(segment, binding, seed, observations, transitions)
            if failure is not None:
                return ('abstained' if failure in ('sleep_prompt_exceeds_rsi_budget', 'rsi_tax_budget_exhausted')
                        else 'failed'), failure, attempt
            with self.state.locked(binding.claim_id) as state:
                if totals(state)['sleep_tokens'] > wake_metrics.rsi_budget(state['wake']['tokens']):
                    return 'rejected', 'rsi_tax_exceeded', attempt
        document, disposition, reason, detail, gate = sleep_gate.evaluate(
            candidate, current=previous, digest=base.notes_sha256, world=self.world, lineage=self.label,
            lineage_key=self.lineage.key, observations=observations, transitions=transitions)
        summary['gate'] = gate
        if disposition == 'rejected' and reason != 'duplicate_rejected_fingerprint':
            entry = dict(fingerprint=gate['candidate_fingerprint'], reason_code=reason, detail=detail[:240],
                         sleep_id=summary['sleep_id'], recorded_wall=time.time())
            document = dict(seed, rejection_ledger=[*seed['rejection_ledger'], entry][-notes.MAX_REJECTIONS:])
            document['token_count'] = notes.estimate_tokens(document)
        if document is None:
            return disposition, reason, attempt
        published = self.publish(document, segment, binding, base, summary['pinned_inputs_sha256'])
        summary['notes_sha256'] = published.get('notes_sha256')
        if published.get('rejected') is not None:
            return 'rejected', published['rejected'], attempt
        return disposition, reason, attempt

    def _seed(self, previous, parent_sha):
        document = dict(schema=notes.SCHEMA, lineage_key=self.lineage.key, world=self.world, lineage=self.label,
                        revision=previous['revision'] + 1 if previous else 1, parent_sha256=parent_sha,
                        max_tokens=notes.MAX_TOKENS, records=previous['records'] if previous else [],
                        rejection_ledger=previous['rejection_ledger'] if previous else [])
        document['token_count'] = notes.estimate_tokens(document)
        return document

    # -- the brokered model call, outside every game and lineage lock ---------------------------
    def _model(self, segment, binding, seed, observations, transitions):
        with self.state.locked(binding.claim_id) as state:
            remaining = remaining_budget(state)
        if remaining <= 0:
            return None, None, 'rsi_tax_budget_exhausted'
        prepared = sleep_model.prepare(self.settings, seed=seed, observations=observations,
                                       transitions=transitions, token_budget=remaining)
        if prepared is None:
            return None, None, 'sleep_prompt_exceeds_rsi_budget'
        body, bound = prepared
        attempt = f'{segment.segment_id}-{uuid4().hex[:8]}'
        with self.state.locked(binding.claim_id) as state:
            if bound > remaining_budget(state):
                return None, None, 'rsi_tax_budget_exhausted'
            state['attempts'][attempt] = dict(segment_id=segment.segment_id, tokens=bound, complete=False,
                                              disposition=None)
        reply = sleep_model.call(self.broker_url, body, request_id=attempt, timeout=self.settings.timeout_seconds)
        with self.state.locked(binding.claim_id) as state:
            row = state['attempts'][attempt]
            if reply.tokens is not None:
                row.update(tokens=reply.tokens, complete=True)
            elif reply.failure is not None and reply.failure.startswith('sleep_broker_refused:'):
                row.update(tokens=0, complete=True)
        return attempt, reply.candidate, reply.failure

    def _finish(self, binding, segment, attempt, disposition, reason):
        """Settle one attempt exactly once and release the segment unless its range was consumed."""
        with self.state.locked(binding.claim_id) as state:
            if attempt is not None and state['attempts'][attempt]['disposition'] is None:
                state['attempts'][attempt].update(disposition=disposition, reason=reason)
            row = state['segments'][segment.segment_id]
            retryable = disposition == 'failed' or reason == 'no_model_configured' or (
                disposition == 'rejected' and reason in (
                'claim_not_active', 'claim_superseded', 'claim_paused_terminal', 'pinned_inputs_mismatch',
                'notes_base_or_cursor_stale', 'notes_cas_rejected'))
            row['state'] = 'released' if retryable else 'done'

    # -- publication: the six-field compare-and-swap ----------------------------------------------
    def publish(self, document: dict, segment: Segment, binding: Binding, base: NotesBase,
                stage_pin: str | None = None) -> dict:
        digest = store_notes(self.lineage, document)
        try:
            pointer = self.lineage.publish_operational_notes(
                session_id=binding.session, claim_id=binding.claim_id,
                parent_checkpoint_sha256=binding.parent_checkpoint_sha256, notes_base=base.notes_sha256,
                expected_cursor=base.cursor,
                pinned_inputs_sha256=stage_pin or self.pin_inputs(binding),
                new_notes_sha256=digest, new_notes_cursor=segment.op_seq_range[1],
                expected_pinned_inputs_sha256=self.pin_inputs(binding))
        except ValueError as exc:
            return dict(rejected=cas_reason(exc), notes_sha256=digest)
        return dict(rejected=None, notes_sha256=pointer['notes_sha256'])


def parser():
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument('--runtime-root', type=Path, default=boundary.ROOT / '.runtime')
    command.add_argument('--world', required=True)
    command.add_argument('--lineage', required=True)
    command.add_argument('--run', type=Path, required=True)
    command.add_argument('--session', required=True)
    command.add_argument('--traces', type=Path, nargs='*', default=[], help='actor-N/host.jsonl files')
    command.add_argument('--frontier-attempt', type=int, required=True)
    command.add_argument('--broker-url')
    command.add_argument('--model')
    command.add_argument('--service-tier', default='default')
    command.add_argument('--candidate-notes', type=Path)
    return command


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        lineage = lineage_head.Lineage(args.runtime_root, lineage_head.lineage_key(args.world, args.lineage))
        settings = sleep_model.ModelSettings(args.model, args.service_tier) if args.model else None
        worker = Sleep(lineage, args.run, session=args.session, world=args.world, label=args.lineage,
                       traces=lambda: {path.parent.name: path for path in args.traces},
                       frontier_attempt=lambda end: args.frontier_attempt, broker_url=args.broker_url, settings=settings)
        segment = worker.claim_segment()
        if segment is None:
            print('sleep: no closed Wake segment')
            return 0
        candidate = (strict_loads(boundary._bytes(args.candidate_notes, 16 * 1024 * 1024))
                     if args.candidate_notes else None)
        summary = worker.consolidate(segment, candidate=candidate)
    except ERRORS as exc:
        print(f'sleep: {exc}', file=sys.stderr)
        return 2
    print(f"sleep: {summary['disposition']} ({summary['reason'] or summary['sleep_id']})")
    print(json.dumps(summary['wake_segment']))
    return int(summary['disposition'] in ('rejected', 'failed'))


if __name__ == '__main__':
    raise SystemExit(main())
