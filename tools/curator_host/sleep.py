"""Consolidate a closed Wake range into bounded, lineage-pinned Operational Notes."""
from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass, replace
import hashlib
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from uuid import uuid4

from harness.curator import operational_notes as notes
from harness.curator.knowledge import Repository
from harness.evaluation.core.sources import DRIVER_SCHEMA, EvaluationError, MANIFEST_SCHEMA, RECEIPT_SCHEMA
from harness.jsonio import canonical, file_sha256, strict_loads
from tools import campaign_resume as boundary, knowledge_export, lineage_head, source_index
from tools.curator_host import runtime as host_runtime, sleep_gate, sleep_model, wake_metrics

SCHEMA = 'sleep-consolidation/1'
RANGES_SCHEMA = 'sleep-ranges/1'
FROZEN_FILES = (
    'harness/application.py', 'harness/curator/operational_notes.py', 'harness/server.py', 'tools/campaign_package.py',
    'tools/campaign_run.py', 'tools/campaign_player.py', 'tools/curator_host/sleep_gate.py',
    'tools/campaign_resume.py', 'tools/spend_authorization.py', 'tools/lineage_head.py', 'docs/player-guide.md',
)
RUN_FILES = ('manifest.json', 'receipt.json', 'watch-terminal.json', 'context.txt', 'prompt.txt')
ERRORS = (OSError, ValueError, TypeError, KeyError, sqlite3.Error, EvaluationError, ArithmeticError,
          subprocess.SubprocessError, RecursionError)
USAGE_COUNTS = ('sleep_tokens', 'sleep_attempts', 'sleep_retries', 'sleep_rejections')


@dataclass(frozen=True)
class WakeRun:
    path: Path
    session: str
    world: str
    lineage: str
    admission: int
    pins: dict
    receipt: dict
    seal: tuple | None


def _digest(value):
    return hashlib.sha256((canonical(value, sort_keys=True) + '\n').encode()).hexdigest()


def _file_digest(path):
    if path != path.resolve(strict=True) or not path.is_file():
        raise ValueError(f'{path}: expected a canonical regular file')
    return file_sha256(path)


def _wake(path, runtime):
    run = boundary._project_path(path, runtime)
    seal, _ = source_index.evidence_seal(run, runtime.parent)
    pins = {name: _file_digest(run / name) for name in RUN_FILES}
    if seal is not None:
        for name in RUN_FILES:
            if pins[name] != source_index._sealed_file(run / name, seal):
                raise ValueError(f'{run}: Wake artifact changed during seal verification')
    manifest = boundary._object(run / 'manifest.json')
    if manifest.get('schema') != MANIFEST_SCHEMA:
        raise ValueError(f'{run}: unsupported Wake campaign schema')
    receipt = boundary._object(run / 'receipt.json', RECEIPT_SCHEMA)
    terminal = boundary._object(run / 'watch-terminal.json', 'campaign-watch-terminal/4')
    session = manifest.get('session')
    if (not notes.is_hex(session, 32) or receipt.get('session') != session or terminal.get('session') != session
            or not boundary._positive_wall(receipt.get('ended_wall'))
            or terminal.get('reason') != 'custodian_terminal'
            or terminal.get('custodian_receipt') != receipt
            or terminal.get('manifest_sha256') != pins['manifest.json']
            or not all(terminal.get(field) is True for field in (
                'terminal_coverage_verified', 'cleanup_verified', 'manifest_unchanged', 'custodian_receipt_unchanged'))
            or not all(receipt.get(field) is True for field in (
                'input_authority_revoked', 'native_absence_verified', 'deciding_hosts_quiescent'))):
        raise ValueError(f'{run}: closed Wake custody proof required')
    if any(manifest.get('files', {}).get(name) != pins[name] for name in ('context.txt', 'prompt.txt')):
        raise ValueError(f'{run}: Wake instructions differ from the frozen package')
    driver = receipt.get('driver')
    if not isinstance(driver, dict) or driver.get('schema') != DRIVER_SCHEMA:
        raise ValueError(f'{run}: unsupported Wake driver schema; expected {DRIVER_SCHEMA}')
    actors = driver.get('actors')
    if not isinstance(actors, list) or any(not isinstance(actor, dict) or actor.get('index') != index
                                           or type(actor['index']) is not int for index, actor in enumerate(actors, 1)):
        raise ValueError(f'{run}: malformed closed Wake actor inventory')
    labels = manifest['labels']
    admission = labels['admission']
    if type(admission) is not int or admission <= 0:
        raise ValueError(f'{run}: invalid Wake admission')
    return WakeRun(run, session, labels['world'], labels['lineage'], admission, pins, receipt, seal)


def read_wake_range(runs, runtime):
    selected = [_wake(path, runtime) for path in runs]
    if not selected:
        raise ValueError('Select at least one closed Wake run')
    first = selected[0]
    lineage_head.lineage_key(first.world, first.lineage)
    if any((run.world, run.lineage) != (first.world, first.lineage) for run in selected):
        raise ValueError('Wake range crosses world or lineage')
    if len({run.session for run in selected}) != len(selected):
        raise ValueError('Wake range repeats a session')
    if any(left.admission >= right.admission for left, right in zip(selected, selected[1:])):
        raise ValueError('Wake admissions must strictly increase')
    return selected


def frozen_manifest(runs, *, source_root=boundary.ROOT):
    computer = source_root / 'harness/computer'
    if computer != computer.resolve(strict=True) or not computer.is_dir():
        raise ValueError('Frozen computer implementation path changed')
    sources = {}
    for path in sorted(computer.rglob('*')):
        if path.is_symlink():
            raise ValueError(f'{path}: symlink in frozen computer files')
        if path.is_file() and '__pycache__' not in path.parts:
            sources[path.relative_to(source_root).as_posix()] = _file_digest(path)
    sources.update({name: _file_digest(source_root / name) for name in FROZEN_FILES})
    wake = {run.session: {name: _file_digest(run.path / name) for name in RUN_FILES} for run in runs}
    return _digest(dict(sources=sources, wake=wake)), wake


def _known_roots(lineage, head, runs):
    roots = {entry['session_id']: entry for entry in head['source_roots']}
    for wake in runs:
        entry = roots.get(wake.session)
        if entry is None or entry['admission'] != wake.admission:
            raise ValueError(f'{wake.path}: Wake admission is outside the pinned lineage')
        path = lineage.runtime.parent / entry['path']
        if path != wake.path:
            if wake.seal is None or source_index.resolve_sealed_run(
                    lineage.runtime.parent, path, wake.session)[0] != wake.path:
                raise ValueError(f'{wake.path}: Wake path differs from its pinned lineage source root')
        if entry['provenance'] == 'sealed-evidence':
            _, digest = source_index.evidence_seal(wake.path, lineage.runtime.parent)
            if digest != entry['evidence_manifest_sha256']:
                raise ValueError(f'{wake.path}: Wake evidence seal differs from its pinned lineage')
        clean = head['last_clean_session']
        if wake.session == clean['session'] and any(wake.pins[name] != clean[field] for name, field in (
                ('manifest.json', 'manifest_sha256'), ('receipt.json', 'receipt_sha256'),
                ('watch-terminal.json', 'watch_terminal_sha256'))):
            raise ValueError(f'{wake.path}: Wake closure differs from the last clean lineage checkpoint')
    return roots


def _observations(runs, roots):
    verified = {}
    for wake in runs:
        actor_ids = {f"{row['index']:03d}": row.get('actor_id')
                     for row in (wake.receipt.get('driver') or {}).get('actors', [])}
        for source_id, row in roots[wake.session]['sources'].items():
            image = wake.path / row['relpath']
            metadata = row['source']
            if (_file_digest(image) != metadata['sha256']
                    or (wake.seal is not None and source_index._sealed_file(image, wake.seal) != metadata['sha256'])):
                raise ValueError(f'{source_id}: Wake source differs from its lineage pin')
            step, wall = row['step'], metadata.get('received_wall')
            if type(step) is int and step > 0 and boundary._positive_wall(wall):
                actor = row['actor']
                aliases = tuple(dict.fromkeys(item for item in (actor, actor_ids.get(actor)) if item))
                verified[source_id] = sleep_gate.Observation(wake.session, aliases, step, wall)
    return verified


def _knowledge_evidence(lineage, head, observations):
    """Read the exact pinned publication's citations and state changes for this range."""
    pin = head['knowledge']
    if pin is None:
        return ()
    repo = Repository(lineage.runtime.parent / pin['root'], host_runtime.GAME)
    if repo.path != repo.path.resolve() or knowledge_export.tag_commit(repo.path, pin['version']) != pin['commit']:
        raise ValueError('Pinned Wake knowledge tag or path changed')
    provenance = strict_loads(repo._show(pin['commit'], 'provenance.json'))
    clocks = provenance.get('frame_clocks', {})
    rows = [strict_loads(line) for line in repo._show(pin['commit'], 'facts.jsonl').splitlines() if line.strip()]
    evidence = defaultdict(list)
    for row in rows:
        if row.get('record') == 'fact' and row.get('lifecycle_state') == 'active':
            for source in row['citations']:
                if source in observations:
                    evidence[source].append(row['text'])
    for source, observation in observations.items():
        observations[source] = replace(observation, clock_label=clocks.get(source),
                                       evidence=tuple(dict.fromkeys(evidence[source]))[:4])
    states = {row['id']: row for row in rows if row.get('statement_kind') == 'state'
              and row.get('lineages') == [head['lineage']]}
    transitions = []
    for row in states.values():
        for successor_id in row.get('superseded_by', ()):
            successor = states.get(successor_id)
            if (successor is None or successor['state_key'] != row['state_key']
                    or row.get('valid_to') != successor.get('valid_from')):
                continue
            matching = [source for source in successor['citations'] if source in observations]
            if matching:
                proof = min(matching, key=lambda source: observations[source].step)
                terms = lambda item: tuple(dict.fromkeys(  # noqa: E731
                    reword(value) for value in (item['id'], item['text'])))
                transitions.append(sleep_gate.Transition(proof, terms(row), terms(successor)))
    return tuple(transitions)


def reword(value):
    return ' '.join(value.lower().replace('-', ' ').replace('_', ' ').split())


def _range_identity(row):
    sessions, admissions = row['sessions'], row['admissions']
    if (not isinstance(sessions, list) or not isinstance(admissions, list) or not admissions
            or len(sessions) != len(admissions) or not all(notes.is_hex(item, 32) for item in sessions)
            or len(set(sessions)) != len(sessions) or not all(type(item) is int and item > 0 for item in admissions)
            or not all(a < b for a, b in zip(admissions, admissions[1:]))):
        raise ValueError('Invalid Sleep range identity')
    return sessions, admissions


def _ranges(lineage, head, selected):
    path = lineage.path / 'sleep-ranges.json'
    if not boundary._present(path):
        return path, [], []
    data = boundary._object(path, RANGES_SCHEMA, limit=64 * 1024 * 1024)
    if (set(data) != {'schema', 'ranges', 'attempts'} or not isinstance(data['ranges'], list)
            or not isinstance(data['attempts'], list)):
        raise ValueError('Invalid Sleep range index')
    attempts = data['attempts']
    sleep_ids = set()
    for row in attempts:
        if (not isinstance(row, dict) or set(row) != {'sleep_id', 'sessions', 'admissions', 'disposition', 'reason',
                                                    'sleep_usage_complete', *USAGE_COUNTS}
                or not notes.is_hex(row['sleep_id'], 32) or row['sleep_id'] in sleep_ids
                or row['disposition'] not in ('published', 'abstained', 'rejected', 'failed')
                or (row['reason'] is not None and not isinstance(row['reason'], str))
                or not all(type(row[field]) is int and row[field] >= 0 for field in USAGE_COUNTS)
                or type(row['sleep_usage_complete']) is not bool):
            raise ValueError('Invalid Sleep attempt index row')
        _range_identity(row)
        sleep_ids.add(row['sleep_id'])
    committed = []
    sessions = {run.session for run in selected}
    for row in data['ranges']:
        if (not isinstance(row, dict) or set(row) != {'sessions', 'admissions', 'head_sequence', 'head_sha256', 'prunes'}
                or not notes.is_hex(row['head_sha256'], 64) or type(row['head_sequence']) is not int
                or row['head_sequence'] < 2 or not isinstance(row['prunes'], list)):
            raise ValueError('Invalid Sleep range index row')
        sequence = row['head_sequence']
        if sequence > head['sequence']:
            continue  # staged before CAS and never made active
        # An interrupted CAS may be superseded by a different snapshot at the same sequence.
        if _file_digest(lineage._snapshot(sequence)) != row['head_sha256']:
            continue
        prior_sessions, admissions = _range_identity(row)
        if (sessions.intersection(prior_sessions)
                or max(admissions[0], selected[0].admission) <= min(admissions[-1], selected[-1].admission)):
            raise ValueError('Wake range overlaps an already consolidated range')
        committed.append(row)
    return path, committed, attempts


def _seed(head, previous):
    document = dict(schema=notes.SCHEMA, world=head['world'], lineage=head['lineage'], lineage_key=head['lineage_key'],
                    parent_sha256=head['operational_notes'], max_tokens=notes.MAX_TOKENS,
                    revision=previous['revision'] + 1 if previous else 1,
                    records=previous['records'] if previous else [],
                    rejection_ledger=previous['rejection_ledger'] if previous else [])
    document['token_count'] = notes.estimate_tokens(document)
    return document


def _offline_usage(path):
    if path is None:
        return []
    value = boundary._object(path, limit=16 * 1024 * 1024)
    if set(value) != {'attempts'} or not isinstance(value['attempts'], list):
        return [(None, True, False)]
    attempts = []
    for index, row in enumerate(value['attempts']):
        if (not isinstance(row, dict) or set(row) != {'usage', 'usage_available', 'retry', 'rejected'}
                or type(row['retry']) is not bool or type(row['rejected']) is not bool or (not index and row['retry'])):
            attempts.append((None, True, bool(index)))
            continue
        count = (wake_metrics.count_fields(row['usage'], wake_metrics.FOREGROUND)
                 if row['usage_available'] is True else None)
        attempts.append((count, row['rejected'], row['retry']))
    return attempts


def _sleep_delta(attempts, *, retrying=False):
    return dict(sleep_tokens=sum(count or 0 for count, _, _ in attempts), sleep_attempts=len(attempts),
                sleep_retries=len(attempts) if retrying else sum(retry for _, _, retry in attempts),
                sleep_rejections=sum(rejected for _, rejected, _ in attempts),
                sleep_usage_complete=all(count is not None for count, _, _ in attempts))


def _sleep_totals(tokens, prior, delta):
    tokens.update({field: sum(row[field] for row in prior) + delta[field] for field in USAGE_COUNTS})
    used = tokens['sleep_tokens']
    complete = delta['sleep_usage_complete'] and all(row['sleep_usage_complete'] for row in prior)
    wake = tokens['wake_foreground_tokens']
    budget = max(0, (wake - 1) // 20)
    tokens.update(sleep_usage_complete=complete,
                  rsi_tax_budget_tokens=budget, rsi_tax_ratio=used / wake if complete and tokens['wake_usage_complete'] else None,
                  rsi_tax_limit_ratio=wake_metrics.THRESHOLD,
                  rsi_tax_within_budget=complete and tokens['wake_usage_complete'] and budget > 0 and used <= budget)


def _write_ranges(path, ranges, history, summary, delta, disposition, reason, *, record=None):
    history = [row for row in history if row['sleep_id'] != summary['sleep_id']]
    if record is None:
        record = bool(delta['sleep_attempts'] or disposition == 'rejected')
    if record:
        sessions, admissions = _range_identity(summary['wake_range'])
        history = [*history, dict(sleep_id=summary['sleep_id'], sessions=sessions, admissions=admissions,
                                  disposition=disposition, reason=reason, **delta)]
    boundary.atomic_sidecar(path, dict(schema=RANGES_SCHEMA, ranges=ranges, attempts=history), replace=True, durable=True)


def _execute(args, lineage, out, runs, head, previous, summary, roots, range_path, ranges, history, delta, provisional,
             supplied_observations, supplied_transitions):
    tokens, gate, spend = (summary[key] for key in ('tokens', 'gate', 'spend'))
    sessions = set(summary['wake_range']['sessions'])
    prior = [row for row in history if sessions.intersection(row['sessions'])]
    _sleep_totals(tokens, prior, delta)
    prior_complete = tokens['sleep_usage_complete']
    retrying = bool(tokens['sleep_attempts'])
    remaining_budget = max(0, tokens['rsi_tax_budget_tokens'] - tokens['sleep_tokens'])
    attempts = _offline_usage(args.sleep_usage)
    if attempts:
        delta.update(_sleep_delta(attempts, retrying=retrying))
        _sleep_totals(tokens, prior, delta)
    if not prior_complete:
        return 'abstained', 'prior_sleep_usage_incomplete'
    if not tokens['wake_usage_complete']:
        return 'abstained', 'wake_usage_unusable_or_zero'
    if remaining_budget == 0:
        return 'abstained', 'rsi_tax_budget_exhausted'
    observations = _observations(runs, roots)
    transitions = _knowledge_evidence(lineage, head, observations)
    if supplied_observations is not None:
        observations = dict(supplied_observations) | observations
    transitions += tuple(supplied_transitions)
    seed = _seed(head, previous)
    candidate, failure = None, None
    if args.candidate_notes is None:
        if args.config is None:
            return 'abstained', 'no_op_unchanged'
        if not transitions and not any(item.evidence for item in observations.values()):
            return 'abstained', 'noisy_or_unresolved_evidence'
        # Durably stage an incomplete attempt before dispatch so Ctrl-C/SIGKILL cannot grant a fresh RSI budget.
        pending = dict(sleep_tokens=0, sleep_attempts=1, sleep_retries=1 if retrying else 0,
                       sleep_rejections=0, sleep_usage_complete=False)
        _write_ranges(range_path, ranges, history, summary, pending, 'failed', 'sleep_attempt_interrupted', record=True)
        provisional[0] = True
        candidate, reported, failure = sleep_model.propose(args.config, runtime=lineage.runtime, out=out,
            sleep_id=summary['sleep_id'], lineage_key=lineage.key, cap_usd=args.cap_usd,
            authorization_id=args.spend_authorization, token_budget=remaining_budget,
            seed=seed, observations=observations, transitions=transitions, spend=spend)
        attempts = [(count, rejected, bool(index)) for index, (count, rejected) in enumerate(reported)]
        if failure == 'sleep_spend_unsettled' and not attempts:
            attempts = [(None, True, False)]
        delta.update(_sleep_delta(attempts, retrying=retrying))
        _sleep_totals(tokens, prior, delta)
    if failure in ('sleep_spend_unsettled', 'sleep_spend_breached', 'sleep_model_failed'):
        return 'failed', failure
    if failure == 'sleep_prompt_exceeds_rsi_budget':
        return 'abstained', failure
    if not tokens['sleep_usage_complete']:
        return 'rejected', 'sleep_usage_incomplete'
    if not tokens['rsi_tax_within_budget']:
        return 'rejected', 'rsi_tax_exceeded'
    if failure is not None:
        return 'failed', failure
    if args.candidate_notes is not None:
        candidate = strict_loads(boundary._bytes(args.candidate_notes, 16 * 1024 * 1024))
    elif candidate is None:
        return 'abstained', 'no_op_unchanged'

    provenance = summary['provenance']
    parent_digest = provenance['lineage_head_before_sha256']
    document, disposition, reason, detail, result = sleep_gate.evaluate(candidate, current=previous,
        digest=head['operational_notes'], world=head['world'], lineage=head['lineage'], lineage_key=lineage.key,
        observations=observations, transitions=transitions)
    gate.update(result)
    if disposition == 'rejected':
        if attempts and not attempts[-1][1]:
            delta['sleep_rejections'] += 1
            tokens['sleep_rejections'] += 1
        if reason != 'duplicate_rejected_fingerprint':
            entry = dict(fingerprint=gate['candidate_fingerprint'], reason_code=reason, detail=detail[:240],
                         sleep_id=summary['sleep_id'], recorded_wall=time.time())
            document = dict(seed, rejection_ledger=[*seed['rejection_ledger'], entry][-notes.MAX_REJECTIONS:])
    if document is None:
        return disposition, reason
    if not _recheck(runs, provenance):
        return 'failed', 'frozen_manifest_mismatch'
    if disposition == 'published':
        # Stage the range with the exact next head digest before the CAS. Recovery sees
        # it as consolidated only once that immutable head has actually become active.
        next_head = lineage._notes_update(document, previous_sha256=parent_digest, sequence=head['sequence'])
        wake_range = summary['wake_range']
        entry = dict(sessions=wake_range['sessions'], admissions=wake_range['admissions'],
                     head_sequence=next_head['sequence'], head_sha256=_digest(next_head),
                     prunes=candidate.get('prunes', []) if 'notes' in candidate else [])
        _write_ranges(range_path, [*ranges, entry], history, summary, delta, disposition, reason)
    _, head_digest, notes_digest = lineage._pin_operational_notes_locked(
        document, previous_sha256=parent_digest, sequence=head['sequence'])
    provenance.update(lineage_head_after_sha256=head_digest, operational_notes_after_sha256=notes_digest)
    gate['rejection_ledger_size'] = len(document['rejection_ledger'])
    return disposition, reason


def _recheck(runs, provenance):
    try:
        after, _ = frozen_manifest(runs)
    except (OSError, ValueError):
        after = None
    provenance.update(frozen_manifest_after_sha256=after,
                      frozen_manifest_unchanged=after == provenance['frozen_manifest_before_sha256'])
    return provenance['frozen_manifest_unchanged']


def consolidate(args, *, probe_observations=None, probe_transitions=()):
    """Verify evidence and atomically pin the eligible proposal while the lineage is unclaimed."""
    started = time.time()
    runtime = args.runtime_root.absolute()
    if ((args.candidate_notes is None and (args.config is None) != (args.spend_authorization is None))
            or (args.sleep_usage is not None and args.candidate_notes is None)
            or (args.cap_usd is not None and args.config is None)):
        raise ValueError('Sleep needs both config and spend authorization for a model, or an offline candidate')
    out = boundary._project_path(args.out, runtime)
    runs = read_wake_range(args.runs, runtime)
    if boundary._present(out) or any(out.is_relative_to(run.path) for run in runs) or out.relative_to(runtime).parts[0] in (
            'lineages', 'user', 'evidence', 'spend-authorizations', 'knowledge', 'computer-sessions'):
        raise ValueError('Sleep needs a fresh output directory outside protected runtime data')
    first, last = runs[0], runs[-1]
    lineage = lineage_head.Lineage(runtime, lineage_head.lineage_key(first.world, first.lineage))
    with lineage.locked():
        head, digest = lineage.read()
        lineage.assert_unclaimed(digest)
        roots = _known_roots(lineage, head, runs)
        range_path, ranges, history = _ranges(lineage, head, runs)
        notes_digest = head['operational_notes']
        previous = (lineage.read_operational_notes(notes_digest, world=head['world'], lineage=head['lineage'])
                    if notes_digest is not None else None)
        before, wake_pins = frozen_manifest(runs)
        if any(wake_pins[run.session] != run.pins for run in runs):
            raise ValueError('Wake evidence changed before Sleep')
        tokens, density = wake_metrics.measure_wake(runs)
        out.mkdir(parents=True, mode=0o700)
        provenance = dict(lineage_head_before_sha256=digest, lineage_head_after_sha256=digest,
                          operational_notes_before_sha256=notes_digest, operational_notes_after_sha256=notes_digest,
                          frozen_manifest_before_sha256=before, frozen_manifest_after_sha256=None,
                          frozen_manifest_unchanged=False)
        summary = dict(schema=SCHEMA, sleep_id=uuid4().hex, world=first.world, lineage=first.lineage,
                       lineage_key=lineage.key, wake_range=dict(sessions=[run.session for run in runs],
                       admissions=[run.admission for run in runs], first_session=first.session,
                       last_session=last.session, non_overlapping=True), disposition=None, reason=None,
                       provenance=provenance, tokens=tokens, wake_error_density=density,
                       gate=dict(passed=False, probes_run=0, probes_passed=0, reason_codes=[],
                                 rejection_ledger_size=len(previous['rejection_ledger']) if previous else 0,
                                 candidate_fingerprint=None),
                       spend=dict(authorization_id=args.spend_authorization, reservation_key=None, lane='sleep',
                                  settlement_state='not_charged', cap_usd=None, spent_usd='0', spend_complete=True),
                       started_wall=started, ended_wall=None)
        delta, provisional = _sleep_delta([]), [False]
        try:
            disposition, reason = _execute(args, lineage, out, runs, head, previous, summary, roots,
                                           range_path, ranges, history, delta, provisional,
                                           probe_observations, probe_transitions)
        except ERRORS as exc:
            print(f'sleep: {exc}', file=sys.stderr)
            disposition, reason = 'failed', 'sleep_consolidation_failed'
        # A pin already passed the recheck immediately before CAS. Every other path also
        # reports the final frozen comparison, including abstentions and preflight failures.
        if provenance['frozen_manifest_after_sha256'] is None or provenance['frozen_manifest_unchanged'] is False:
            if reason != 'frozen_manifest_mismatch' and not _recheck(runs, provenance):
                disposition, reason = 'failed', 'frozen_manifest_mismatch'
        summary.update(disposition=disposition, reason=reason, ended_wall=time.time())
        if disposition != 'published' and (delta['sleep_attempts'] or disposition == 'rejected' or provisional[0]):
            _write_ranges(range_path, ranges, history, summary, delta, disposition, reason)
        boundary.atomic_sidecar(out / 'sleep-summary.json', summary, durable=True)
        return summary


def parser():
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument('--runs', nargs='+', type=Path, required=True)
    command.add_argument('--out', type=Path, required=True)
    command.add_argument('--spend-authorization')
    command.add_argument('--cap-usd')
    command.add_argument('--config', type=Path)
    command.add_argument('--candidate-notes', type=Path)
    command.add_argument('--sleep-usage', type=Path,
                         help='Offline JSON object with an attempts array of usage, usage_available, retry and rejected')
    command.add_argument('--runtime-root', type=Path, default=boundary.ROOT / '.runtime')
    return command


def main(argv=None):
    try:
        summary = consolidate(parser().parse_args(argv))
    except ERRORS as exc:
        print(f'sleep: {exc}', file=sys.stderr)
        return 2
    print(f"sleep: {summary['disposition']} ({summary['reason'] or summary['sleep_id']})")
    return int(summary['disposition'] in ('rejected', 'failed'))


if __name__ == '__main__':
    raise SystemExit(main())
