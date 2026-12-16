"""Rolling Wake-segment Sleep (`sleep-consolidation/2`) publishing private `operational-notes/2`.

Sleep claims disjoint closed Wake segments `{session, op_seq_range, attempt_range}` strictly below the store's
`settled_through` and the foreground attempt frontier, reads them in short bounded pages, runs the model through
the shared loopback spend broker with no game or lineage lock held, and publishes each revision with the six-field
`operational-notes-head/1` compare-and-swap. It never mutates the claimed parent checkpoint in `lineage-head/2`.
A worker that returns after close-out, a successor launch or Pause is refused by that same compare-and-swap.
"""
from __future__ import annotations

import argparse
from contextlib import closing, contextmanager
from itertools import groupby
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
from typing import Callable
from uuid import uuid4

from harness.contracts import CAMPAIGN_RUN, SLEEP_CONSOLIDATION as SCHEMA, SLEEP_PINNED_INPUTS
from harness.curator import operational_notes as notes
from harness.jsonio import canonical, strict_loads
from harness.trace import snapshot
from harness.trace.projection import LIVE_HOST
from harness.trace.stores import STORE_CLOSING_MARKER, STORE_SCHEMA, STORE_USER_VERSION, sealed
from harness.watch_terminal import actor_id_ordinal, is_hex32
from tools import campaign_resume as boundary, lineage_head
from tools.curator_host import sleep_gate, sleep_model, wake_metrics

STATE_SCHEMA = 2
HISTORY_LIMIT = 64
PENDING_LIMIT = 16
MIN_LEASE_SECONDS = 300
_STATE_DDL = (
    """CREATE TABLE progress(session TEXT NOT NULL, claim_id TEXT NOT NULL,
        claimed_through INTEGER NOT NULL DEFAULT 0, claimed_attempt INTEGER NOT NULL DEFAULT 0,
        wake_tokens INTEGER NOT NULL DEFAULT 0,
        wake_attempts INTEGER NOT NULL DEFAULT 0, wake_complete INTEGER NOT NULL DEFAULT 1,
        sleep_tokens INTEGER NOT NULL DEFAULT 0, sleep_attempts INTEGER NOT NULL DEFAULT 0,
        sleep_retries INTEGER NOT NULL DEFAULT 0, sleep_rejections INTEGER NOT NULL DEFAULT 0,
        incomplete_attempts INTEGER NOT NULL DEFAULT 0)""",
    'CREATE TABLE wake_offsets(actor TEXT PRIMARY KEY, offset INTEGER NOT NULL)',
    """CREATE TABLE segments(id TEXT PRIMARY KEY, first_op INTEGER NOT NULL, last_op INTEGER NOT NULL,
        first_attempt INTEGER NOT NULL, last_attempt INTEGER NOT NULL, wake_tokens INTEGER NOT NULL,
        wake_complete INTEGER NOT NULL, trace_start INTEGER, trace_end INTEGER,
        status TEXT NOT NULL, lease_id TEXT, lease_until REAL,
        attempt_count INTEGER NOT NULL DEFAULT 0, disposition TEXT, reason TEXT)""",
    'CREATE INDEX segment_queue ON segments(status, first_op)',
    'CREATE INDEX segment_leases ON segments(status, lease_until)',
    """CREATE TABLE attempts(id TEXT PRIMARY KEY, segment TEXT NOT NULL,
        tokens INTEGER NOT NULL, phase TEXT NOT NULL, complete INTEGER NOT NULL)""",
    'CREATE INDEX attempt_segment ON attempts(segment)',
)
FROZEN_FILES = (
    'harness/curator/operational_notes.py', 'tools/curator_host/sleep.py', 'tools/curator_host/sleep_gate.py',
    'tools/curator_host/sleep_model.py', 'tools/curator_host/wake_metrics.py', 'tools/lineage_head.py',
    'docs/player-guide.md', 'tools/player_host/operational-notes.mjs',
)
NOTES_DIRECTORY = 'operational-notes'
STATE_DIRECTORY = 'sleep'
MAX_SEGMENT_OPS = 4096
OP_PAGE_LIMIT = 256
DISPOSITIONS = ('published', 'abstained', 'rejected', 'failed')
_MODEL_PROPOSAL = object()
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
    lease_id: str = field(default='', compare=False)

    def row(self) -> dict:
        return dict(segment_id=self.segment_id, session=self.session, op_seq_range=list(self.op_seq_range),
                    attempt_range=list(self.attempt_range))


def _digest(value) -> str:
    return hashlib.sha256((canonical(value, sort_keys=True) + '\n').encode()).hexdigest()


def frozen_digests(root: Path) -> dict:
    files = {}
    for name in FROZEN_FILES:
        path = root / name
        if path != path.resolve(strict=True) or not path.is_file():
            raise ValueError(f'{name}: frozen Sleep input is not a canonical regular file')
        files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def pinned_inputs(binding: Binding, root: Path = boundary.ROOT) -> str:
    """The authoritative attempt input pin: the frozen Sleep sources bound to one launch claim."""
    return _digest(dict(schema=SLEEP_PINNED_INPUTS, session=binding.session, claim_id=binding.claim_id,
                        manifest_sha256=binding.manifest_sha256,
                        parent_checkpoint_sha256=binding.parent_checkpoint_sha256, files=frozen_digests(root)))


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
    raw = boundary._bytes(notes_path(lineage, digest), notes.MAX_PERSISTED_BYTES)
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
    """Bounded WAL state, scoped to one session and its launch claim."""

    def __init__(self, lineage: lineage_head.Lineage, session: str):
        self.directory = lineage.path / STATE_DIRECTORY / session
        self.path = self.directory / 'sleep-state.sqlite3'
        self.session = session

    @contextmanager
    def locked(self, claim_id: str):
        lineage_head._mkdir(self.directory)
        if (self.directory/'state.json').exists():
            raise ValueError('Unsupported Sleep JSON state. Archive it before starting fresh.')
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('PRAGMA synchronous=FULL')
            db.execute('PRAGMA journal_size_limit=1048576')
            with db:
                db.execute('BEGIN IMMEDIATE')
                version = db.execute('PRAGMA user_version').fetchone()[0]
                if version == 0:
                    for statement in _STATE_DDL:
                        db.execute(statement)
                    db.execute('INSERT INTO progress(session, claim_id) VALUES(?,?)', (self.session, claim_id))
                    db.execute(f'PRAGMA user_version={STATE_SCHEMA}')
                elif version != STATE_SCHEMA:
                    raise ValueError('Unsupported Sleep SQLite state')
                row = db.execute('SELECT session, claim_id FROM progress').fetchone()
                if tuple(row) != (self.session, claim_id):
                    raise ValueError('Sleep state belongs to another session or claim')
                yield db

    def read(self) -> dict:
        with closing(sqlite3.connect(self.path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            db.row_factory = sqlite3.Row
            return dict(progress(db))


def progress(db: sqlite3.Connection) -> sqlite3.Row:
    return db.execute('SELECT * FROM progress').fetchone()


def totals(state) -> dict:
    """Cumulative usage survives pruning of finished segment and attempt details."""
    return {key: state[key] for key in ('sleep_tokens', 'sleep_attempts', 'sleep_retries', 'sleep_rejections')} | {
        'sleep_usage_complete': state['incomplete_attempts'] == 0}


def remaining_budget(state) -> int:
    return max(0, wake_metrics.rsi_budget(state['wake_tokens']) - state['sleep_tokens'])


def settle_attempt(db, attempt, tokens, complete, phase):
    previous = db.execute('SELECT tokens, complete FROM attempts WHERE id=?', (attempt,)).fetchone()
    db.execute('UPDATE attempts SET tokens=?, complete=?, phase=? WHERE id=?',
               (tokens, int(complete), phase, attempt))
    db.execute('UPDATE progress SET sleep_tokens=sleep_tokens+?, incomplete_attempts=incomplete_attempts+?',
               (tokens - previous['tokens'], previous['complete'] - int(complete)))


def finish_segment(db, identity, disposition, reason, *, release=False):
    db.execute('UPDATE segments SET status=?, disposition=?, reason=?, lease_id=NULL, lease_until=NULL WHERE id=?',
               ('released' if release else 'done', disposition, reason, identity))
    db.execute("DELETE FROM segments WHERE id IN (SELECT id FROM segments WHERE status='done' "
               'ORDER BY first_op DESC LIMIT -1 OFFSET ?)', (HISTORY_LIMIT,))
    db.execute("DELETE FROM attempts WHERE segment=? AND phase='done' AND rowid < "
               "(SELECT MAX(rowid) FROM attempts WHERE segment=?)", (identity, identity))
    db.execute('DELETE FROM attempts WHERE segment NOT IN (SELECT id FROM segments)')


# ------------------------------------------------------------------------------------- segments


def read_closed_range(run: Path, start: int, *, session: str, limit: int = MAX_SEGMENT_OPS,
                      one_actor: bool = False):
    """Read a bounded range strictly below the settled watermark, or through it once sealed."""
    operations, observations, ended = [], {}, set()
    cursor = start
    while cursor - start < limit:
        closing_store = (run/STORE_CLOSING_MARKER).exists()
        if closing_store:
            raise snapshot.ReadRefused('closing', f'{run}: Sleep waits for the store to seal')
        page = snapshot.read_page(run, cursor, 0, op_page_limit=min(OP_PAGE_LIMIT, limit - (cursor - start)),
                                  change_page_limit=1)
        if page.session != session:
            raise ValueError('Sleep store belongs to another session')
        bound = page.settled_through if page.sealed else page.settled_through - 1
        rows = [row for row in page.operations if row['seq'] <= bound]
        if one_actor and rows:
            actor = (operations or rows)[0]['actor']
            rows = [row for row in rows if row['actor'] == actor]
        if not rows:
            break
        newest = max((actor['ordinal'] for actor in page.actors), default=0)
        ended.update(actor['id'] for actor in page.actors
                     if page.sealed or actor['stage'] in ('sealed', 'quiescent') or actor['ordinal'] < newest)
        for source in page.sources:
            if (source['state'] == 'retained' and source['op_seq'] is not None
                    and rows[0]['seq'] <= source['op_seq'] <= rows[-1]['seq']):
                metadata = strict_loads(source['metadata'])
                if snapshot.read_frame(run, source['id'], expected_sha256=metadata['sha256']).state == 'present':
                    observations[source['id']] = sleep_gate.Observation(
                        session, source['op_seq'], metadata['sha256'], source['created_wall'], metadata.get('clock_label'))
        operations.extend(rows)
        cursor = rows[-1]['seq']
        if len(rows) < len(page.operations):
            break
    return operations, observations, ended


class Sleep:
    """One session's rolling Sleep worker.

    `frontier_attempt(end_seq)` is the host's foreground attempt frontier for a segment closing at `end_seq`: the
    first foreground attempt that segment does not close. `traces()` names each actor's `host.jsonl`."""

    def __init__(self, lineage: lineage_head.Lineage, run: Path, *, session: str, world: str, label: str,
                 traces: Callable[[], dict[str, Path]] | None = None,
                 frontier_attempt: Callable[[int], int] | None = None, evidence_dir: Path | None = None,
                 broker_url: str | None = None, settings: sleep_model.ModelSettings | None = None,
                 pin_inputs: Callable[[Binding], str] = pinned_inputs,
                 evidence: Callable[[dict], dict] | None = None):
        if lineage_head.lineage_key(world, label) != lineage.key:
            raise ValueError('Sleep world and lineage labels differ from the lineage key')
        self.lineage, self.run, self.session, self.world, self.label = lineage, Path(run), session, world, label
        self.traces, self.frontier_attempt = traces, frontier_attempt
        self.broker_url, self.settings, self.pin_inputs, self.evidence = broker_url, settings, pin_inputs, evidence
        self.state = State(lineage, session)
        self.evidence_dir = evidence_dir if evidence_dir is not None else self.run/'actors'
        self.lease_seconds = max(MIN_LEASE_SECONDS, 2 * settings.timeout_seconds if settings else 0)

    # -- claiming a disjoint closed segment ----------------------------------------------------
    def claim_segment(self) -> Segment | None:
        binding, base = read_binding(self.lineage, self.session)
        with self.state.locked(binding.claim_id) as db:
            for row in db.execute("SELECT id, last_op FROM segments WHERE status='open' AND lease_until<=?",
                                  (time.time(),)).fetchall():
                for attempt in db.execute("SELECT * FROM attempts WHERE segment=? AND phase!='done'", (row['id'],)):
                    # A dispatched request can have spent tokens before the worker died.
                    tokens = 0 if attempt['phase'] == 'reserved' else attempt['tokens']
                    settle_attempt(db, attempt['id'], tokens, tokens == 0 or bool(attempt['complete']), 'done')
                already_applied = row['last_op'] <= base.cursor
                finish_segment(db, row['id'], 'abstained' if already_applied else 'failed',
                               'notes_cursor_advanced' if already_applied else 'interrupted_claim',
                               release=not already_applied)
            row = db.execute("SELECT * FROM segments WHERE status='released' ORDER BY first_op LIMIT 1").fetchone()
            if row is None:
                pending = db.execute("SELECT count(*) FROM segments WHERE status='open'").fetchone()[0]
                if pending >= PENDING_LIMIT:
                    return None
                state = progress(db)
                start = max(state['claimed_through'], base.cursor)
                operations, observations, ended = read_closed_range(
                    self.run, start, session=self.session, one_actor=self.traces is None)
                if not operations:
                    return None
                end, trace_range = self._advance_wake(db, state, operations, ended)
                if end <= start:
                    return None
                operations = [op for op in operations if op['seq'] <= end]
                updated = progress(db)
                identity = uuid4().hex
                db.execute('INSERT INTO segments(id, first_op, last_op, first_attempt, last_attempt, '
                           'wake_tokens, wake_complete, trace_start, trace_end, status) VALUES(?,?,?,?,?,?,?,?,?,?)',
                           (identity, start + 1, end, state['claimed_attempt'] + 1, updated['wake_attempts'],
                            updated['wake_tokens'], updated['wake_complete'], *trace_range, 'open'))
                db.execute('UPDATE progress SET claimed_through=?, claimed_attempt=wake_attempts', (end,))
                row = db.execute('SELECT * FROM segments WHERE id=?', (identity,)).fetchone()
            else:
                operations, observations, _ = read_closed_range(
                    self.run, row['first_op'] - 1, session=self.session, limit=row['last_op'] - row['first_op'] + 1)
                if not operations or operations[-1]['seq'] != row['last_op']:
                    raise ValueError('Closed Wake segment is no longer readable')
            trace_range = (row['trace_start'], row['trace_end']) if row['trace_start'] is not None else None
            observations = wake_metrics.operation_evidence(self.run, operations, observations,
                                                           self.evidence_dir, trace_range)
            lease = uuid4().hex
            db.execute("UPDATE segments SET status='open', lease_id=?, lease_until=? WHERE id=?",
                       (lease, time.time() + self.lease_seconds, row['id']))
            return Segment(row['id'], self.session, (row['first_op'], row['last_op']),
                           (row['first_attempt'], row['last_attempt']), row['wake_tokens'],
                           bool(row['wake_complete']), observations, lease)

    def _advance_wake(self, db, state, operations, ended):
        end = operations[-1]['seq']
        trace_range = (None, None)
        wake = dict(tokens=state['wake_tokens'], attempts=state['wake_attempts'], complete=bool(state['wake_complete']))
        if self.traces is not None:
            wake['offsets'] = dict(db.execute('SELECT actor, offset FROM wake_offsets'))
            wake_metrics.advance(wake, self.traces(), below_attempt=self.frontier_attempt(end))
        else:
            actor = operations[0]['actor']
            row = db.execute('SELECT offset FROM wake_offsets WHERE actor=?', (actor,)).fetchone()
            offset = row['offset'] if row else 0
            path = self.evidence_dir/actor/'host.jsonl'
            end, safe_offset = wake_metrics.closed_attempts(
                self.run, path, offset, operations, wake,
                actor_ended=actor in ended, expected_host=LIVE_HOST, session=self.session)
            trace_range = (offset, safe_offset)
            wake['offsets'] = {actor: safe_offset}
            db.execute('DELETE FROM wake_offsets WHERE actor!=?', (actor,))
        db.executemany('INSERT OR REPLACE INTO wake_offsets VALUES(?,?)', wake['offsets'].items())
        db.execute('UPDATE progress SET wake_tokens=?, wake_attempts=?, wake_complete=?',
                   (wake['tokens'], wake['attempts'], wake['complete']))
        return end, trace_range

    def _renew(self, db, segment):
        changed = db.execute("UPDATE segments SET lease_until=? WHERE id=? AND lease_id=? AND status='open' "
                             'AND lease_until>?', (time.time() + self.lease_seconds, segment.segment_id,
                                                   segment.lease_id, time.time())).rowcount
        if not changed:
            raise ValueError('Sleep segment lease expired or was replaced')

    # -- one segment, end to end ---------------------------------------------------------------
    def consolidate(self, segment: Segment, *, candidate=_MODEL_PROPOSAL) -> dict:
        """Gate and publish one proposal for `segment`; every failure leaves the notes head untouched."""
        summary = dict(schema=SCHEMA, session=self.session, lineage_key=self.lineage.key,
                       wake_segment=segment.row(), disposition=None, reason=None, notes_sha256=None,
                       notes_base=None, notes_cursor_before=None, pinned_inputs_sha256=None,
                       started_wall=time.time(), gate=None, spend_usd='0',
                       input_diagnostics=dict(observation_count=len(segment.observations),
                                              supplied_observation_count=0, supplied_op_seq_range=None,
                                              prompt_bytes=0, max_completion_tokens=0),
                       provenance=dict(manifest_sha256=None, claim_id=None, parent_checkpoint_sha256=None,
                                       pinned_inputs_sha256=None, notes_base_sha256=None))
        attempt = None
        try:
            binding, base = read_binding(self.lineage, self.session)
        except ValueError as exc:
            rejected = dict(summary, disposition='rejected', reason=cas_reason(exc), ended_wall=time.time())
            return self._record_summary(segment, rejected)
        summary.update(sleep_id=uuid4().hex, notes_base=base.notes_sha256, notes_cursor_before=base.cursor)
        summary['provenance'].update(manifest_sha256=binding.manifest_sha256, claim_id=binding.claim_id,
                                     parent_checkpoint_sha256=binding.parent_checkpoint_sha256,
                                     notes_base_sha256=base.notes_sha256)
        try:
            with self.state.locked(binding.claim_id) as db:
                self._renew(db, segment)
            pin = self.pin_inputs(binding)
            summary['pinned_inputs_sha256'] = summary['provenance']['pinned_inputs_sha256'] = pin
            disposition, reason, attempt = self._run(segment, binding, base, candidate, summary)
        except ERRORS as exc:
            print(f'sleep: {exc}', file=sys.stderr)
            disposition, reason = 'failed', 'sleep_consolidation_failed'
        self._finish(binding, segment, attempt, disposition, reason)
        return self._record_summary(segment, self._summary(summary, disposition, reason))

    def _record_summary(self, segment, summary):
        directory = self.state.directory / 'segments'
        created = not directory.exists()
        directory.mkdir(exist_ok=True)
        if created:
            parent_fd = os.open(self.state.directory, os.O_RDONLY)
            try:
                os.fsync(parent_fd)
            finally:
                os.close(parent_fd)
        try:
            boundary.atomic_sidecar(directory / f'{segment.segment_id}.json', summary, durable=True)
        except FileExistsError:
            # A reclaimed segment retains its original receipt and each subsequent outcome.
            receipt_id = summary['sleep_id'] if 'sleep_id' in summary else uuid4().hex
            boundary.atomic_sidecar(directory / f'{segment.segment_id}-{receipt_id}.json',
                                    summary, durable=True)
        return summary

    def _summary(self, summary, disposition, reason):
        state = self.state.read()
        wake = state['wake_tokens']
        budget = wake_metrics.rsi_budget(wake)
        summary['tokens'] = dict(totals(state), wake_foreground_tokens=wake,
                                 wake_usage_complete=bool(state['wake_complete']), rsi_tax_budget_tokens=budget,
                                 rsi_tax_limit_ratio=wake_metrics.THRESHOLD,
                                 rsi_tax_ratio=state['sleep_tokens'] / wake if wake else None,
                                 rsi_tax_within_budget=state['sleep_tokens'] <= budget)
        summary.update(disposition=disposition, reason=reason, ended_wall=time.time())
        return summary

    def _run(self, segment, binding, base, candidate, summary):
        previous = read_notes(self.lineage, base.notes_sha256, world=self.world, label=self.label)
        seed = self._seed(previous, base.notes_sha256)
        observations = dict(segment.observations)
        if self.evidence is not None:
            observations = self.evidence(observations)
        summary['input_diagnostics']['observation_count'] = len(observations)
        attempt, supplied = None, None
        if candidate is _MODEL_PROPOSAL:
            if self.broker_url is None or self.settings is None:
                return 'abstained', 'no_model_configured', None
            if segment.wake_tokens <= 0:
                return 'abstained', 'wake_usage_unusable_or_zero', None
            if not any(item.grounded for item in observations.values()):
                return 'abstained', 'no_grounded_wake_evidence', None
            attempt, candidate, supplied, failure = self._model(segment, binding, seed, observations, summary)
            if failure is not None:
                return ('abstained' if failure in ('sleep_prompt_exceeds_rsi_budget', 'rsi_tax_budget_exhausted')
                        else 'failed'), failure, attempt
            with self.state.locked(binding.claim_id) as db:
                state = progress(db)
                if state['sleep_tokens'] > wake_metrics.rsi_budget(state['wake_tokens']):
                    return 'rejected', 'rsi_tax_exceeded', attempt
        document, disposition, reason, detail, gate = sleep_gate.evaluate(
            candidate, current=previous, digest=base.notes_sha256, world=self.world, lineage=self.label,
            lineage_key=self.lineage.key, observations=observations, supplied=supplied)
        summary['gate'] = gate
        if disposition == 'rejected' and reason != 'duplicate_rejected_fingerprint':
            entry = dict(fingerprint=gate['candidate_fingerprint'], reason_code=reason, detail=detail[:240],
                         sleep_id=summary['sleep_id'], recorded_wall=time.time())
            candidate_doc = dict(seed, rejection_ledger=[*seed['rejection_ledger'], entry][-notes.MAX_REJECTIONS:])
            candidate_doc['token_count'] = notes.estimate_tokens(candidate_doc)
            try:
                notes.encoded(candidate_doc)
            except ValueError:
                document = None
            else:
                document = candidate_doc
        if document is None:
            return disposition, reason, attempt
        digest = store_notes(self.lineage, document)
        expected_pin = self.pin_inputs(binding)
        with self.state.locked(binding.claim_id) as db:
            self._renew(db, segment)
            published = self._publish_digest(digest, segment, binding, base, summary['pinned_inputs_sha256'],
                                             expected_pin)
        summary['notes_sha256'] = published.get('notes_sha256')
        if published.get('rejected') is not None:
            return 'rejected', published['rejected'], attempt
        return disposition, reason, attempt

    def _seed(self, previous, parent_sha):
        return notes_seed(previous, parent_sha, world=self.world, label=self.label, key=self.lineage.key)

    # -- the brokered model call, outside every game and lineage lock ---------------------------
    def _model(self, segment, binding, seed, observations, summary):
        with self.state.locked(binding.claim_id) as db:
            remaining = remaining_budget(progress(db))
        if remaining <= 0:
            return None, None, None, 'rsi_tax_budget_exhausted'
        prepared = sleep_model.prepare(self.settings, seed=seed, observations=observations, token_budget=remaining)
        if prepared is None:
            return None, None, None, 'sleep_prompt_exceeds_rsi_budget'
        body, bound = prepared
        request = json.loads(body)
        packet = json.loads(request['messages'][1]['content'])
        # Only the citable observations the model was shown can anchor its proposal.
        supplied = {entry['source_id']: observations[entry['source_id']] for entry in packet['observations']}
        seqs = [entry['op_seq'] for entry in (*packet['observations'], *packet['context'])]
        summary['input_diagnostics'].update(
            supplied_observation_count=len(seqs), supplied_op_seq_range=[min(seqs), max(seqs)] if seqs else None,
            prompt_bytes=len(body), max_completion_tokens=request['max_completion_tokens'])
        attempt = f'{segment.segment_id}-{uuid4().hex[:8]}'
        with self.state.locked(binding.claim_id) as db:
            self._renew(db, segment)
            if bound > remaining_budget(progress(db)):
                return None, None, None, 'rsi_tax_budget_exhausted'
            retries = db.execute('SELECT attempt_count FROM segments WHERE id=?', (segment.segment_id,)).fetchone()[0]
            db.execute('UPDATE segments SET attempt_count=attempt_count+1 WHERE id=?', (segment.segment_id,))
            db.execute('INSERT INTO attempts VALUES(?,?,?,?,?)', (attempt, segment.segment_id, bound, 'reserved', 0))
            db.execute('UPDATE progress SET sleep_tokens=sleep_tokens+?, sleep_attempts=sleep_attempts+1, '
                       'sleep_retries=sleep_retries+?, incomplete_attempts=incomplete_attempts+1',
                       (bound, int(retries > 0)))
        with self.state.locked(binding.claim_id) as db:
            self._renew(db, segment)
            db.execute("UPDATE attempts SET phase='dispatched' WHERE id=?", (attempt,))
        summary['spend_usd'] = None
        summary['broker_request_id'] = attempt
        reply = sleep_model.call(self.broker_url, body, request_id=attempt, timeout=self.settings.timeout_seconds)
        summary['spend_usd'] = reply.spend_usd
        failure = reply.failure
        if failure in ('sleep_model_failed', 'sleep_model_transport_timeout'):
            head, _ = self.lineage.read()
            claim = head['claim']
            if claim and claim['claim_id'] == binding.claim_id and claim['state'] == 'paused_terminal':
                failure = 'claim_paused_terminal'
        with self.state.locked(binding.claim_id) as db:
            self._renew(db, segment)
            tokens = bound if reply.tokens is None else reply.tokens
            phase = 'failed' if reply.status is None else 'answered'
            settle_attempt(db, attempt, tokens, reply.tokens is not None, phase)
            if sleep_model.terminal_refusal(failure):
                db.execute("UPDATE attempts SET phase='done' WHERE id=?", (attempt,))
                finish_segment(db, segment.segment_id, 'failed', failure)
        if failure is not None:
            return attempt, None, supplied, failure
        candidate = sleep_model.materialize(reply.candidate, seed=seed, supplied=supplied, model=self.settings.model)
        return attempt, candidate, supplied, 'sleep_model_failed' if candidate is None else None

    def _finish(self, binding, segment, attempt, disposition, reason):
        """Settle the owned lease once. Policy refusal consumes its range."""
        with self.state.locked(binding.claim_id) as db:
            owned = db.execute("SELECT 1 FROM segments WHERE id=? AND lease_id=? AND status='open'",
                               (segment.segment_id, segment.lease_id)).fetchone()
            if owned is None:
                return
            if attempt is not None:
                db.execute("UPDATE attempts SET phase='done' WHERE id=?", (attempt,))
                if disposition == 'rejected':
                    db.execute('UPDATE progress SET sleep_rejections=sleep_rejections+1')
            else:
                # An exception after reserve/dispatch may have lost the returned attempt id.
                for row in db.execute("SELECT * FROM attempts WHERE segment=? AND phase!='done'", (segment.segment_id,)):
                    tokens = 0 if row['phase'] == 'reserved' else row['tokens']
                    settle_attempt(db, row['id'], tokens, tokens == 0 or bool(row['complete']), 'done')
            retryable = (disposition == 'failed' and not sleep_model.terminal_refusal(reason)) or reason in (
                'no_model_configured', 'notes_base_or_cursor_stale', 'notes_cas_rejected')
            finish_segment(db, segment.segment_id, disposition, reason, release=retryable)

    # -- publication: the six-field compare-and-swap ----------------------------------------------
    def publish(self, document: dict, segment: Segment, binding: Binding, base: NotesBase,
                stage_pin: str | None = None) -> dict:
        digest = store_notes(self.lineage, document)
        return self._publish_digest(digest, segment, binding, base, stage_pin or self.pin_inputs(binding),
                                    self.pin_inputs(binding))

    def _publish_digest(self, digest, segment, binding, base, stage_pin, expected_pin):
        try:
            pointer = self.lineage.publish_operational_notes(
                session_id=binding.session, claim_id=binding.claim_id,
                parent_checkpoint_sha256=binding.parent_checkpoint_sha256, notes_base=base.notes_sha256,
                expected_cursor=base.cursor,
                pinned_inputs_sha256=stage_pin,
                new_notes_sha256=digest, new_notes_cursor=segment.op_seq_range[1],
                expected_pinned_inputs_sha256=expected_pin)
        except ValueError as exc:
            return dict(rejected=cas_reason(exc), notes_sha256=None)
        return dict(rejected=None, notes_sha256=pointer['notes_sha256'])


def notes_seed(previous, parent_sha, *, world, label, key):
    document = dict(schema=notes.SCHEMA, lineage_key=key, world=world, lineage=label,
                    revision=previous['revision'] + 1 if previous else 1, parent_sha256=parent_sha,
                    max_tokens=notes.MAX_TOKENS, records=previous['records'] if previous else [],
                    rejection_ledger=previous['rejection_ledger'] if previous else [])
    document['token_count'] = notes.estimate_tokens(document)
    return document


def closed_campaign(path: Path) -> tuple[Path, dict]:
    """Resolve a campaign package or its sealed bundle's run subdirectory."""
    run = path.resolve(strict=True)
    if not (run/'manifest.json').exists() and (run/'run').is_dir():
        run = (run/'run').resolve(strict=True)
    manifest = boundary.read_json_object(run/'manifest.json', CAMPAIGN_RUN)
    if not is_hex32(manifest.get('session')):
        raise ValueError(f'{run}: invalid campaign session identity')
    return run, manifest


def sealed_wake_pages(run, session):
    """Use the existing store projection against an immutable connection, with no lock sidecars."""
    if (run/STORE_CLOSING_MARKER).exists():
        raise ValueError(f'{run}: the store is still closing')
    with sealed(run/snapshot.STORE) as db:
        cursor = 0
        while True:
            page = snapshot._read_transaction(db, cursor, 0, OP_PAGE_LIMIT, 1)
            if (page is None or page['version'] != STORE_USER_VERSION
                    or strict_loads(page['metadata']['schema']) != STORE_SCHEMA
                    or strict_loads(page['metadata']['session']) != session
                    or page['state']['session'] != session or page['state']['sealed'] != 1):
                raise ValueError(f'{run}: expected a sealed {STORE_SCHEMA} store matching the manifest')
            if cursor == 0:
                page['actors'] = snapshot._dicts(db, 'SELECT id, ordinal, stage FROM actors ORDER BY ordinal')
            if cursor == 0 or page['operations']:
                yield page
            if not page['operations']:
                break
            cursor = page['operations'][-1]['seq']


def sealed_actor_traces(run, session):
    traces = {}
    for path in (run/'actors').glob('*/host.jsonl'):
        actor = path.parent.name
        actor_id_ordinal(actor)
        if path.is_symlink() or not path.is_file():
            raise ValueError(f'{path}: expected a regular actor trace')
        with path.open('rb') as stream:
            header = strict_loads(stream.readline(wake_metrics.MAX_LINE_BYTES + 1))
        if (not isinstance(header, dict) or header.get('type') != 'host-start'
                or (header.get('schema'), header.get('telemetry_version')) != LIVE_HOST
                or header.get('actor_id') != actor or header.get('session') != session):
            raise ValueError(f'{path}: trace does not match the current actor and session')
        traces[actor] = path
    return dict(sorted(traces.items(), key=lambda pair: actor_id_ordinal(pair[0])))


def _shadow_observations(run, operations, sources, session):
    by_seq = {op['seq']: op for op in operations}
    observations = {}
    for source in sources:
        identity, seq = source['id'], source['op_seq']
        if (source['state'] != 'retained' or seq not in by_seq or identity not in by_seq[seq]['frames']):
            continue
        metadata = strict_loads(source['metadata'])
        if not identity.startswith(session + '-') or not identity[len(session) + 1:].isdigit():
            raise ValueError('Invalid sealed frame source identity')
        path = run/'sources'/f'{identity}.png'
        try:
            with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), 'rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        except FileNotFoundError:
            continue
        if digest != metadata['sha256']:
            raise ValueError(f'{path}: SHA-256 differs from the recorded source metadata')
        observations[identity] = sleep_gate.Observation(
            session, seq, digest, source['created_wall'], metadata.get('clock_label'))
    return observations


def _shadow_ranges(run, session, sources):
    """Group bounded operation ranges by actor. The completed actor trace supplies their Wake evidence."""
    ops, frames = [], {}
    for page in sealed_wake_pages(run, session):
        sources(page)
        for actor, rows in groupby(page['operations'], key=lambda row: row['actor']):
            rows = list(rows)
            if ops and (actor != ops[0]['actor'] or len(ops) + len(rows) > MAX_SEGMENT_OPS):
                yield ops, frames
                ops, frames = [], {}
            ops.extend(rows)
            frames.update(_shadow_observations(run, rows, page['sources'], session))
    if ops:
        yield ops, frames


def _read_shadow_seed(path, *, world, label, key, expected=None):
    raw = boundary._bytes(path, notes.MAX_PERSISTED_BYTES)
    digest = hashlib.sha256(raw).hexdigest()
    if expected is not None and digest != expected:
        raise ValueError(f'{path}: replay Notes base differs from its recorded digest')
    return notes.validate(strict_loads(raw), world=world, lineage=label, lineage_key=key), digest


def _shadow_base(manifest, lineage_dir, seed_path, *, world, label, key):
    lineage = manifest.get('lineage')
    if lineage is not None and not isinstance(lineage, dict):
        raise ValueError('Campaign manifest lineage must be an object or null')
    tip = None
    if lineage_dir is not None:
        head = lineage_head.validate_head(boundary.read_json_object(lineage_dir/'head.json', limit=16384))
        if head['lineage_key'] != key:
            raise ValueError('Replay lineage head differs from the campaign manifest')
        parent = lineage.get('parent_checkpoint_sha256') if lineage is not None else None
        if seed_path is None and parent is not None and head['checkpoint_sha256'] == parent:
            tip = head['checkpoint']['notes_tip']
            if tip is not None:
                seed_path = lineage_dir / NOTES_DIRECTORY / f'{tip}.json'

    if seed_path is None:
        return None, None
    return _read_shadow_seed(seed_path, world=world, label=label, key=key, expected=tip)


def _shadow_candidate(candidate, body, observations, previous, digest, *, world, label, key):
    packet = strict_loads(strict_loads(body)['messages'][1]['content'])
    supplied = {row['source_id']: observations[row['source_id']] for row in packet['observations']}
    # Accept either a recorded model delta or a fully materialized gate envelope.
    if isinstance(candidate, dict) and set(candidate) == {'evidence_resolved', 'upserts', 'prunes'}:
        candidate = sleep_model.materialize(candidate, seed=notes_seed(previous, digest, world=world, label=label,
                                                                       key=key),
                                            supplied=supplied, model=strict_loads(body)['model'])
    document, disposition, reason, detail, gate = sleep_gate.evaluate(
        candidate, current=previous, digest=digest, world=world, lineage=label, lineage_key=key,
        observations=observations, supplied=supplied)
    return dict(disposition=disposition, reason=reason, detail=detail, gate=gate, materialized_notes=document)


_NEARBY_OP_SEQ = re.compile(r'^op_seq (\d+):')


def _packed_packet(body: bytes | None, observations: dict, sampler: str) -> dict:
    obs_rows, ctx_rows, nearby_seqs = [], [], set()
    if body is not None:
        packet = strict_loads(strict_loads(body)['messages'][1]['content'])
        obs_rows = packet['observations']
        ctx_rows = packet['context']
        for row in (*obs_rows, *ctx_rows):
            for entry in row.get('nearby_operations', ()):
                if match := _NEARBY_OP_SEQ.match(entry):
                    nearby_seqs.add(int(match.group(1)))
    return dict(
        sampler=sampler,
        observation_count=len(obs_rows),
        context_count=len(ctx_rows),
        observation_sources=[r['source_id'] for r in obs_rows],
        observation_op_seqs=[r['op_seq'] for r in obs_rows],
        context_sources=[r['source_id'] for r in ctx_rows],
        context_op_seqs=[r['op_seq'] for r in ctx_rows],
        nearby_op_seqs=sorted(nearby_seqs),
        unchanged_observations=sum(r.get('frame_changed') is False for r in obs_rows),
        total_unchanged_observations=sum(item.frame_changed is False for item in observations.values()),
    )


def shadow_replay(run: Path, *, settings: sleep_model.ModelSettings, lineage_dir: Path | None = None,
                  seed_path: Path | None = None, candidate=None, sampler: str = 'stock',
                  _on_page=lambda page: None) -> dict:
    """Inspect sealed Wake ranges and optionally gate an offline proposal in memory."""
    if sampler not in sleep_model.OFFLINE_SAMPLERS:
        raise ValueError(f'Unsupported Sleep sampler: {sampler!r}')
    run, manifest = closed_campaign(run)
    session = manifest['session']
    world, label = (manifest['labels'][name] for name in ('world', 'lineage'))
    key = lineage_head.lineage_key(world, label)
    previous, digest = _shadow_base(manifest, lineage_dir, seed_path, world=world, label=label, key=key)
    traces = sealed_actor_traces(run, session)
    wake = wake_metrics.new_state()
    attempts = {actor: wake_metrics.advance(wake, {actor: trace}) for actor, trace in traces.items()}
    complete = wake['complete'] and all(wake['offsets'][actor] == path.stat().st_size
                                        for actor, path in traces.items())
    budget = wake_metrics.rsi_budget(wake['tokens'])
    reserved, segments = 0, []
    for ops, frames in _shadow_ranges(run, session, _on_page):
        actor = ops[0]['actor']
        complete &= actor in traces
        delta = attempts.get(actor)
        trace_range = (0, wake['offsets'][actor]) if actor in traces else None
        observations = (wake_metrics.operation_evidence(run, ops, frames, run/'actors', trace_range)
                        if trace_range is not None else {})
        # A caller may provide a counterfactual base. Otherwise use only the actor's own verified frozen seed.
        current, base = previous, digest
        if base is None and trace_range is not None:
            actor_dir = run/'actors'/actor
            frozen = actor_dir/'frozen.json'
            if frozen.is_file() and (base := boundary.read_json_object(frozen).get('operational_notes_sha256')):
                current, base = _read_shadow_seed(actor_dir/'operational-notes.json', world=world, label=label,
                                                  key=key, expected=base)
        grounded = sum(item.grounded for item in observations.values())
        reason = None
        bound = 0
        body = None
        verdict = None
        if trace_range is None:
            reason = 'no_actor_trace'
        elif not wake['tokens']:
            reason = 'wake_usage_unusable_or_zero'
        elif not grounded:
            reason = 'no_grounded_wake_evidence'
        elif prepared := sleep_model.prepare(
                settings, seed=notes_seed(current, base, world=world, label=label, key=key),
                observations=observations, token_budget=budget - reserved, sampler=sampler):
            body, bound = prepared
            reserved += bound
            if candidate is not None:
                verdict = _shadow_candidate(candidate, body, observations, current, base, world=world,
                                            label=label, key=key)
        else:
            reason = 'sleep_prompt_exceeds_rsi_budget'
        segments.append(dict(actor=actor, op_seq_range=[ops[0]['seq'], ops[-1]['seq']],
                             actor_attempt_range=[delta['first_attempt'], delta['last_attempt']]
                             if delta and delta['attempts'] else None,
                             observation_count=len(observations), grounded_observations=grounded,
                             notes_base_sha256=base, prompt_fits=body is not None, reason=reason,
                             request_json=body.decode() if body is not None else None,
                             request_token_bound=bound, verdict=verdict,
                             packed_packet=_packed_packet(body, observations, sampler)))
    if not traces:
        complete = False
    return dict(schema='sleep-shadow-replay/1', sampler=sampler, session=session, lineage_key=key, spend_usd='0',
                manifest_sha256=hashlib.sha256((run/'manifest.json').read_bytes()).hexdigest(),
                frozen_files=frozen_digests(boundary.ROOT), wake_foreground_tokens=wake['tokens'],
                wake_foreground_responses=wake['attempts'], wake_usage_complete=complete,
                rsi_tax_limit_ratio=wake_metrics.THRESHOLD, rsi_tax_budget_tokens=budget,
                reserved_token_bound=reserved, remaining_rsi_budget_tokens=budget - reserved,
                reserved_rsi_tax_ratio=reserved / wake['tokens'] if wake['tokens'] else None,
                actual_sleep_tokens=0, segments=segments)


def write_offline_report(path: Path, content: str, *inputs: Path):
    """Write a new report outside the recorded inputs, evidence stores and lineage directories."""
    target = path.resolve()
    evidence = {parent/'.runtime'/'evidence' for parent in (boundary.ROOT, *boundary.ROOT.parents)}
    protected = evidence.union(item.resolve() for item in inputs)
    if (any(target.is_relative_to(root) for root in protected)
            or any(parent.name in {'lineage', 'lineages'} for parent in target.parents)):
        raise ValueError('Offline report output must be outside evidence and lineage directories')
    with path.open('x', encoding='utf-8') as stream:
        stream.write(content)



def parser():
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument('--runtime-root', type=Path, default=boundary.ROOT / '.runtime')
    command.add_argument('--world')
    command.add_argument('--lineage')
    command.add_argument('--run', type=Path, required=True)
    command.add_argument('--session')
    command.add_argument('--shadow-replay', action='store_true', help='Inspect a sealed run offline')
    command.add_argument('--lineage-dir', type=Path, help='Read a sealed lineage head in shadow mode')
    command.add_argument('--base-notes', type=Path, help='Read a Notes seed in shadow mode')
    command.add_argument('--evidence-dir', type=Path, help='Directory containing actor-N/host.jsonl (default: RUN/actors)')
    command.add_argument('--out', type=Path, help='Summary file or directory (default: lineage Sleep directory)')
    command.add_argument('--broker-url')
    command.add_argument('--model')
    command.add_argument('--service-tier', default='default')
    command.add_argument('--sampler', choices=sleep_model.OFFLINE_SAMPLERS, default='stock',
                         help='Offline shadow-replay observation sampler (default: stock)')
    command.add_argument('--candidate-notes', type=Path,
                         help='JSON file with exactly notes, prunes and evidence_resolved')
    return command


def main(argv=None):
    command = parser()
    args = command.parse_args(argv)
    if args.shadow_replay:
        if not args.model or any((args.broker_url, args.evidence_dir, args.world, args.lineage, args.session)):
            command.error('shadow replay requires --model and reads actor, session and lineage bindings from --run')
        try:
            candidate = (strict_loads(boundary._bytes(args.candidate_notes, 16 * 1024 * 1024))
                         if args.candidate_notes is not None else None)
            report = shadow_replay(args.run, settings=sleep_model.ModelSettings(args.model, args.service_tier),
                                   lineage_dir=args.lineage_dir, seed_path=args.base_notes, candidate=candidate,
                                   sampler=args.sampler)
            rendered = json.dumps(report, indent=2, sort_keys=True) + '\n'
            if args.out is None:
                sys.stdout.write(rendered)
            else:
                write_offline_report(args.out, rendered, args.run, *([args.lineage_dir] if args.lineage_dir else []))
        except ERRORS as exc:
            print(f'sleep: {exc}', file=sys.stderr)
            return 2
        return 0
    if args.sampler != 'stock':
        command.error('--sampler is restricted to --shadow-replay; live Sleep uses stock ordering')
    if not all((args.world, args.lineage, args.session)) or args.lineage_dir or args.base_notes:
        command.error('live Sleep requires --world, --lineage and --session')
    if args.candidate_notes is None and not (args.broker_url and args.model):
        command.error('provide both --broker-url and --model, or provide --candidate-notes')
    try:
        candidate = _MODEL_PROPOSAL
        if args.candidate_notes is not None:
            candidate = strict_loads(boundary._bytes(args.candidate_notes, 16 * 1024 * 1024))
            if (not isinstance(candidate, dict) or candidate.keys() != {'notes', 'prunes', 'evidence_resolved'}
                    or not isinstance(candidate['prunes'], list)
                    or not isinstance(candidate['evidence_resolved'], bool)):
                raise ValueError('--candidate-notes requires a JSON object with notes, prunes and evidence_resolved')
            notes.validate(candidate['notes'], world=args.world, lineage=args.lineage, check_size=False)
        lineage = lineage_head.Lineage(args.runtime_root, lineage_head.lineage_key(args.world, args.lineage))
        timeout_seconds = sleep_model.ModelSettings.timeout_seconds
        route_path = args.run / 'route.json'
        if route_path.is_file():
            route_doc = strict_loads(boundary._bytes(route_path, 1024 * 1024))
            req_timeout = route_doc.get('request_timeout_seconds') if isinstance(route_doc, dict) else None
            if type(req_timeout) in (int, float) and req_timeout > 0:
                timeout_seconds = max(timeout_seconds, float(req_timeout) + 30.0)
        settings = sleep_model.ModelSettings(args.model, args.service_tier, timeout_seconds=timeout_seconds) if args.model else None
        worker = Sleep(lineage, args.run, session=args.session, world=args.world, label=args.lineage,
                       evidence_dir=args.evidence_dir, broker_url=args.broker_url, settings=settings)
        segment = worker.claim_segment()
        if segment is None:
            print('sleep: no closed Wake segment')
            return 0
        summary = worker.consolidate(segment, candidate=candidate)
        out = args.out or worker.state.directory
        path = out if out.suffix == '.json' else out/'sleep-summary.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        boundary.atomic_sidecar(path, summary, replace=True, durable=True)
    except ERRORS as exc:
        print(f'sleep: {exc}', file=sys.stderr)
        return 2
    print(f"sleep: {summary['disposition']} ({summary['reason'] or summary['sleep_id']})")
    print(json.dumps(summary['wake_segment']))
    return int(summary['disposition'] in ('rejected', 'failed'))


if __name__ == '__main__':
    raise SystemExit(main())
