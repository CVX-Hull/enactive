"""Read closed campaign sessions and package a campaign's Q4 evidence bundle.

The readers resolve one closed session package (or its sealed bundle's `run/` directory), page its sealed store
through the shared snapshot projection on an immutable connection, and list its current actor traces. Offline
tools share them; nothing here holds custody or writes inside a session.

`package` assembles a campaign's Q4 receipts from session bundles already sealed in the evidence store and
seals them as one new study through the campaign-agnostic `tools.evidence seal`:

    python -m tools.campaign_evidence package STUDY --session SESSION_STUDY [--session ...] \\
        --cited-by RECORD --note TEXT

It writes `campaign/receipts/sessions-verify-full.txt` (`tools.evidence verify --full` over the named session
studies), `frame-pair-reconciliation.json` (`frame-pair-reconciliation/1`) and `trace-projection-4-summary.json`
(`trace-projection-4-receipt/1`). Each named study must be indexed as present, contained in the store without
links, and a complete session (`complete_session`: terminal-bound receipt, driver summary, sealed store and every
actor's frozen inputs and trace). The receipts are sealed and fully verified as an unpublished trial copy before
publication. Any missing, unverifiable or leaking input refuses the whole package; nothing is sealed and the
staging directory is removed.
"""
from __future__ import annotations

import argparse
from collections.abc import Sequence
import hashlib
import json
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
import uuid

from harness.contracts import (
    CAMPAIGN_RECEIPT, CAMPAIGN_RUN, PLAYER_DRIVER, PLAYER_HOST_INPUTS, PLAYER_WORKING_STATE, SOURCE_AVAILABILITY,
    SOURCE_AVAILABILITY_FILE,
)
from harness.jsonio import file_sha256, strict_loads
from harness.trace import snapshot
from harness.trace.projection import LIVE_HOST, PRIVATE_TOOLS, PUBLIC_ACTOR_FILES, ProjectionError, project
from harness.trace.stores import STORE_CLOSING_MARKER, STORE_SCHEMA, STORE_USER_VERSION, sealed
from harness.watch_terminal import (
    actor_id_ordinal, is_hex32, is_hex64, list_actor_dirs, verify_watch_terminal_on_disk,
)
from tools import campaign_resume as boundary
from tools import evidence

#: Largest first line of an actor trace read to check its `host-start` header.
MAX_HEADER_BYTES = 4 * 1024 * 1024
#: Operations read per sealed-store page.
OP_PAGE_LIMIT = 256
#: The errors a reader raises for unreadable, foreign or incomplete evidence.
READ_ERRORS = (OSError, ValueError, TypeError, KeyError, sqlite3.Error, ArithmeticError, RecursionError,
               snapshot.SnapshotError, snapshot.ReadRefused)


def session_run(path: Path) -> Path:
    """The session package directory: `path` itself, or the `run/` directory of a sealed session bundle.
    Neither may be a symbolic link."""
    if path.is_symlink():
        raise ValueError(f'{path}: a session directory must not be a symbolic link')
    run = path.resolve(strict=True)
    if not (run/'manifest.json').exists() and (run/'run').is_dir():
        if (run/'run').is_symlink():
            raise ValueError(f'{run}/run: a session directory must not be a symbolic link')
        run = (run/'run').resolve(strict=True)
    return run


def closed_campaign(path: Path) -> tuple[Path, dict]:
    """Resolve a current campaign package or its sealed bundle's run directory, with its manifest."""
    run = session_run(path)
    manifest = boundary.read_json_object(run/'manifest.json', CAMPAIGN_RUN)
    if not is_hex32(manifest.get('session')):
        raise ValueError(f'{run}: invalid campaign session identity')
    return run, manifest


def sealed_store_pages(run: Path, session: str, store: tuple[int, str] = (STORE_USER_VERSION, STORE_SCHEMA)):
    """Page the sealed store through the shared snapshot projection, on an immutable connection with no lock
    sidecars. The first page also carries the actor rows. `store` is the current contract unless the caller
    selected an archived one through `harness.historical.store.paged_store`."""
    if (run/STORE_CLOSING_MARKER).exists():
        raise ValueError(f'{run}: the store is still closing')
    with sealed(run/snapshot.STORE) as db:
        cursor = 0
        while True:
            page = snapshot._read_transaction(db, cursor, 0, OP_PAGE_LIMIT, 1, store)
            if (page is None or page['version'] != store[0]
                    or strict_loads(page['metadata']['schema']) != store[1]
                    or strict_loads(page['metadata']['session']) != session
                    or page['state']['session'] != session or page['state']['sealed'] != 1):
                raise ValueError(f'{run}: expected a sealed {store[1]} store matching the manifest')
            if cursor == 0:
                page['actors'] = snapshot._dicts(db, 'SELECT id, ordinal, stage FROM actors ORDER BY ordinal')
            if cursor == 0 or page['operations']:
                yield page
            if not page['operations']:
                break
            cursor = page['operations'][-1]['seq']


def sealed_actor_traces(run: Path, session: str) -> dict[str, Path]:
    """Every actor's current-version `host.jsonl`, in actor order, each checked against its actor and session."""
    traces = {}
    for path in (run/'actors').glob('*/host.jsonl'):
        actor = path.parent.name
        actor_id_ordinal(actor)
        if path.is_symlink() or not path.is_file():
            raise ValueError(f'{path}: expected a regular actor trace')
        with path.open('rb') as stream:
            header = strict_loads(stream.readline(MAX_HEADER_BYTES + 1))
        if (not isinstance(header, dict) or header.get('type') != 'host-start'
                or (header.get('schema'), header.get('telemetry_version')) != LIVE_HOST
                or header.get('actor_id') != actor or header.get('session') != session):
            raise ValueError(f'{path}: trace does not match the current actor and session')
        traces[actor] = path
    return dict(sorted(traces.items(), key=lambda pair: actor_id_ordinal(pair[0])))


#: Every actor input the player host received, each bound by the actor's `frozen.json`.
REQUIRED_ACTOR_INPUTS = ('actor.json', 'route.json', 'mcp.json', 'context.txt', 'prompt.txt',
                         'opening.txt', 'delivered-knowledge.json', 'working-state.json',
                         SOURCE_AVAILABILITY_FILE)
#: Outcomes for which the final actor must close in a successful `settled` event.
_CLEAN_ACTOR_OUTCOMES = frozenset(('completed', 'orderly_stop'))


def _verify_actor_receipt(path: Path, actor: str, expected_index: int) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'{path}: actor driver receipt must be a regular file')
    record = strict_loads(_regular_bytes(path, 262144))
    cleanup = record.get('cleanup') if isinstance(record, dict) else None
    if (type(record) is not dict or record.get('actor_id') != actor
            or type(record.get('index')) is not int or record['index'] != expected_index
            or type(cleanup) is not dict
            or type(cleanup.get('process_absent')) is not bool or type(cleanup.get('group_absent')) is not bool
            or type(record.get('observed_attempts')) is not int or record['observed_attempts'] < 0
            or type(record.get('unreported_attempts')) is not int or record['unreported_attempts'] < 0
            or type(record.get('spend_complete')) is not bool
            or not isinstance(record.get('reported_usd'), str)):
        raise ValueError(f'{path}: incomplete or malformed actor driver receipt')
    return record


def _verify_actor_trace_settlement(path: Path, actor: str, session: str, record: dict) -> dict:
    """Every actor trace must end in the terminal event bound by its indexed driver receipt."""
    last = None
    with path.open('rb') as stream:
        for line_no, raw in enumerate(stream, 1):
            if not raw.strip():
                raise ValueError(f'{path}:{line_no}: blank line in actor trace')
            event = strict_loads(raw)
            if type(event) is not dict:
                raise ValueError(f'{path}:{line_no}: trace row is not a JSON object')
            if line_no == 1:
                if (event.get('type') != 'host-start'
                        or (event.get('schema'), event.get('telemetry_version')) != LIVE_HOST
                        or event.get('actor_id') != actor or event.get('session') != session):
                    raise ValueError(f'{path}: trace header does not match actor and session')
            last = event
    if (last is None or last.get('type') != 'settled' or type(last.get('ok')) is not bool
            or type(last.get('requests')) is not int or last['requests'] < 0):
        raise ValueError(f'{path}: actor trace is missing its terminal settled event')
    bound = record.get('settled')
    if (not isinstance(last.get('reason'), str) or not last['reason']
            or not isinstance(bound, dict) or type(bound.get('ok')) is not bool or bound != last):
        raise ValueError(f'{path}: terminal settled event differs from its actor driver receipt')
    return last


def _verify_recovered_actor(run, stored_actor, record, settlement, successor_index, unsettled_actors):
    recovery = record.get('recovery')
    cleanup = record['cleanup']
    if (type(recovery) is not dict or set(recovery) != {'reason', 'successor_index'}
            or recovery['reason'] != settlement['reason']
            or type(recovery['successor_index']) is not int or recovery['successor_index'] != successor_index
            or any(key not in record or record[key] is not None for key in ('handoff', 'player_finish'))
            or record.get('orchestration_error') is not None
            or record.get('trace_error') is not None
            or cleanup['process_absent'] is not True or cleanup['group_absent'] is not True
            or cleanup.get('signals') != [] or stored_actor['stage'] != 'quiescent'
            or stored_actor['id'] in unsettled_actors):
        raise ValueError(f'{run}: {stored_actor["id"]} has no verified recovery to actor-{successor_index}')


def _regular_bytes(path: Path, limit: int = 1024 * 1024) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'{path}: expected a regular file')
    data = path.read_bytes()
    if len(data) > limit:
        raise ValueError(f'{path}: exceeds {limit} bytes')
    return data


def _actor_inputs(run: Path, actor: str, session: str) -> None:
    """The actor's `frozen.json` binds every required input, and every bound file is present and unchanged."""
    directory = run/'actors'/actor
    frozen = strict_loads(_regular_bytes(directory/'frozen.json'))
    if (not isinstance(frozen, dict) or frozen.get('schema') != PLAYER_HOST_INPUTS
            or frozen.get('session') != session or frozen.get('actor_id') != actor
            or not isinstance(frozen.get('files'), dict)
            or any(name not in frozen['files'] for name in REQUIRED_ACTOR_INPUTS)):
        raise ValueError(f'{directory}/frozen.json: not the current {PLAYER_HOST_INPUTS} binding of every input')
    for name, digest in frozen['files'].items():
        if not isinstance(name, str) or '/' in name or name in ('', '.', '..') or not is_hex64(digest):
            raise ValueError(f'{directory}/frozen.json: invalid input binding {name!r}')
        path = directory/name
        if path.is_symlink() or not path.is_file() or file_sha256(path) != digest:
            raise ValueError(f'{path}: frozen input is missing or differs from its binding')
    availability = strict_loads(_regular_bytes(directory/SOURCE_AVAILABILITY_FILE))
    if not isinstance(availability, dict) or (availability.get('schema'), availability.get('session')) != (
            SOURCE_AVAILABILITY, session):
        raise ValueError(f'{directory}/{SOURCE_AVAILABILITY_FILE}: not this session\'s {SOURCE_AVAILABILITY}')


def complete_session(path: Path) -> tuple[Path, dict]:
    """Verify one closed session is complete before any Q4 receipt uses it.

    The watch terminal must bind the session's `receipt.json`; the receipt must be the closed current record
    binding the driver summary by hash and a store seal equal to the sealed store's own state; the driver's
    tail and settled prefix must match the store; and the store's actors, the actor directories, the driver's
    actor index and the actor traces must name the same actors, each with every frozen input it was bound to."""
    run, manifest = closed_campaign(path)
    session = manifest['session']
    claim_id = (manifest.get('lineage') or {}).get('claim_id')
    if not isinstance(claim_id, str):
        raise ValueError(f'{run}: manifest lacks its lineage claim_id')
    terminal, receipt = verify_watch_terminal_on_disk(run, expected_session=session,
                                                      expected_claim_id=claim_id,
                                                      expected_manifest_sha256=file_sha256(run/'manifest.json'),
                                                      fsync_dir=False)
    if receipt is None:
        raise ValueError(f'{run}: watch terminal {terminal["outcome"]!r} binds no receipt')
    if receipt.get('schema') != CAMPAIGN_RECEIPT or set(receipt) != boundary.RECEIPT_FIELDS:
        raise ValueError(f'{run}: receipt.json is not a closed {CAMPAIGN_RECEIPT} record')
    driver_ref = receipt['driver_ref']
    if type(driver_ref) is not dict or set(driver_ref) != {'ref', 'sha256', 'actor_count'} \
            or driver_ref['ref'] != boundary.DRIVER_FILE:
        raise ValueError(f'{run}: receipt binds no driver summary')
    driver_bytes = _regular_bytes(run/boundary.DRIVER_FILE, 262144)
    driver = strict_loads(driver_bytes)
    if (hashlib.sha256(driver_bytes).hexdigest() != driver_ref['sha256'] or not isinstance(driver, dict)
            or set(driver) != boundary.DRIVER_FIELDS or driver['schema'] != PLAYER_DRIVER
            or driver['session'] != session or driver['outcome'] != receipt['outcome']
            or driver['actor_count'] != driver_ref['actor_count']):
        raise ValueError(f'{run}: driver.json is not the {PLAYER_DRIVER} summary the receipt binds')
    index = run/boundary.ACTOR_INDEX
    rows = [strict_loads(line) for line in _regular_bytes(index, 64 * 1024 * 1024).splitlines()]
    if file_sha256(index) != driver['actor_index_sha256'] or len(rows) != driver['actor_count']:
        raise ValueError(f'{run}: actor index differs from the driver summary')
    records = {}
    for position, row in enumerate(rows, 1):
        actor = row.get('actor_id') if isinstance(row, dict) else None
        if (actor_id_ordinal(actor) != position or set(row) != {'actor_id', 'ref', 'sha256'}
                or row['ref'] != f'actors/{actor}/driver-receipt.json'
                or file_sha256(run/row['ref']) != row['sha256'] or (run/row['ref']).is_symlink()):
            raise ValueError(f'{run}: actor index row for {actor} does not bind its driver receipt')
        records[actor] = _verify_actor_receipt(run/row['ref'], actor, position)
    if driver['last_actor'] != (rows[-1] if rows else None):
        raise ValueError(f'{run}: driver last actor differs from its index')
    indexed = list(records)
    first = next(sealed_store_pages(run, session))
    settled = first['state']['settled_through']
    with sealed(run/snapshot.STORE) as db:
        latest = db.execute('SELECT seq, id, actor FROM operations ORDER BY seq DESC LIMIT 1').fetchone()
        unsettled = db.execute('SELECT seq, actor FROM operations WHERE settled=0 ORDER BY seq').fetchall()
    tail = driver['operation_tail']
    if (receipt['store_seal'] != dict(session=session, sealed=True, settled_through=settled, wal_bytes=0)
            or driver['settled_through'] != settled
            or (None if tail is None else (tail.get('op_seq'), tail.get('operation'), tail.get('actor_id'))) != latest):
        raise ValueError(f'{run}: receipt store seal or driver tail differs from the sealed store')
    stored = [actor['id'] for actor in first['actors']]
    directories = list_actor_dirs(run)
    trace_map = sealed_actor_traces(run, session)
    traces = list(trace_map)
    if not stored == directories == traces == indexed:
        raise ValueError(f'{run}: store actors {stored}, actor directories {directories}, traces {traces} and '
                         f'indexed actors {indexed} differ')
    clean = receipt['outcome'] in _CLEAN_ACTOR_OUTCOMES
    if clean and not stored:
        raise ValueError(f'{run}: clean outcome lacks a final actor')
    unsettled_actors = {actor for _, actor in unsettled}
    for position, stored_actor in enumerate(first['actors'], 1):
        actor = stored_actor['id']
        if stored_actor['ordinal'] != position:
            raise ValueError(f'{run}: store ordinal for {actor} differs from the actor index')
        _actor_inputs(run, actor, session)
        record = records[actor]
        settlement = _verify_actor_trace_settlement(trace_map[actor], actor, session, record)
        if position < len(stored) and not settlement['ok']:
            _verify_recovered_actor(run, stored_actor, record, settlement, position + 1, unsettled_actors)
        elif position == len(stored) and clean and not settlement['ok']:
            raise ValueError(f'{run}: final actor settled ok=False disagrees with {receipt["outcome"]!r}')
    terminal_input = driver['terminal_unacknowledged_input']
    if terminal_input is not None:
        if (not clean or not boundary.settled_closeout(driver, receipt)
                or boundary.verify_terminal_input_in_store(run, driver, settled) != terminal_input):
            raise ValueError(f'{run}: sealed store does not verify the terminal unacknowledged input')
    elif clean and (unsettled or settled != (latest[0] if latest else 0)):
        raise ValueError(f'{run}: clean outcome has an unsettled operation tail')
    return run, manifest


def write_offline_report(path: Path, content: str, *inputs: Path):
    """Write a new report outside the recorded inputs, evidence stores and lineage directories."""
    target = path.resolve()
    stores = {parent/'.runtime'/'evidence' for parent in (boundary.ROOT, *boundary.ROOT.parents)}
    protected = stores.union(item.resolve() for item in inputs)
    if (any(target.is_relative_to(root) for root in protected)
            or any(parent.name in {'lineage', 'lineages'} for parent in target.parents)):
        raise ValueError('Offline report output must be outside evidence and lineage directories')
    with path.open('x', encoding='utf-8') as stream:
        stream.write(content)


FRAME_PAIR_SCHEMA = 'frame-pair-reconciliation/1'
TRACE_RECEIPT_SCHEMA = 'trace-projection-4-receipt/1'
RECEIPTS = Path('campaign') / 'receipts'
#: Text that must not appear in a projected trace outside the public guide and prompt: the private plan's
#: record version, the private planning tool and the plan's commit directory.
FORBIDDEN_MARKERS = (PLAYER_WORKING_STATE, *PRIVATE_TOOLS, 'working-state-commits/')
#: Projected file names that would mean a private file was copied.
FORBIDDEN_NAMES = frozenset({'actor.json', 'route.json', 'mcp.json', 'frozen.json', 'working-state.json',
                             'working-state-final.json', 'source-index.json', 'source-availability.json',
                             'driver-receipt.json', 'host.jsonl', 'session.sqlite3'})
_PUBLIC_NAMES = frozenset(public for _, public in PUBLIC_ACTOR_FILES if public != 'final.txt')


class PackageError(ValueError):
    """The campaign's Q4 receipts cannot be produced from complete, verified inputs."""


def frame_pairs(bundle: str, run: Path) -> dict:
    """Reconcile every settled input operation of one sealed current session with the frame the actor saw
    before it (the latest frame of any earlier operation) and the frame captured after it.

    A pair is retained when both frames are retained, present and match their recorded SHA-256. Evicted or
    absent frames are counted, not refused; a retained frame whose file is missing or differs is an integrity
    failure and refuses the package."""
    _, manifest = closed_campaign(run)
    session = manifest['session']
    rows = {}
    with sealed(run/snapshot.STORE) as db:
        for identity, metadata, state in db.execute('SELECT id, metadata, state FROM sources'):
            rows[identity] = (strict_loads(metadata), state)
    missing_files = mismatched = evicted = 0
    usable = set()
    source_id = re.compile(re.escape(session) + r'-[0-9]{1,20}')
    for identity, (metadata, state) in rows.items():
        if not isinstance(identity, str) or source_id.fullmatch(identity) is None:
            raise ValueError(f'{run}: source ID {identity!r} is not a frame of this session')
        if state == 'evicted':
            evicted += 1
            continue
        path = run/'sources'/f'{identity}.png'
        if path.is_symlink() or not path.is_file():
            missing_files += 1
        elif file_sha256(path) != metadata.get('sha256'):
            mismatched += 1
        else:
            usable.add(identity)
    inputs = pairs = missing_pre = missing_post = 0
    settled = 0
    latest = None
    for page in sealed_store_pages(run, session):
        settled = page['state']['settled_through']
        for operation in page['operations']:
            final = strict_loads(operation['final_json']) if operation['final_json'] else {}
            source = final.get('source') if isinstance(final, dict) else None
            post = source.get('source_id') if isinstance(source, dict) else (
                operation['frames'][-1] if operation['frames'] else None)
            if operation['kind'] == 'input':
                inputs += 1
                pre_ok, post_ok = latest in usable, post in usable
                missing_pre += not pre_ok
                missing_post += not post_ok
                pairs += pre_ok and post_ok
            if post is not None:
                latest = post
    return dict(session_bundle=bundle, settled_through=settled, settled_computer_input_ops=inputs,
                retained_pre_action_post_pairs=pairs, missing_pre_count=missing_pre, missing_post_count=missing_post,
                evicted_count=evicted, missing_source_files=missing_files, sha_mismatches=mismatched,
                total_sources=len(rows), coverage_pct=round(100.0 * pairs / inputs, 3) if inputs else 100.0,
                all_pairs_covered=pairs == inputs)


def frame_pair_receipt(bundles: dict[str, Path]) -> dict:
    sessions = [frame_pairs(name, run) for name, run in bundles.items()]
    totals = {key: sum(row[key] for row in sessions) for key in (
        'settled_computer_input_ops', 'retained_pre_action_post_pairs', 'missing_pre_count', 'missing_post_count',
        'evicted_count', 'missing_source_files', 'sha_mismatches')}
    inputs = totals['settled_computer_input_ops']
    return dict(schema=FRAME_PAIR_SCHEMA, sessions=sessions, **totals,
                coverage_pct=round(100.0 * totals['retained_pre_action_post_pairs'] / inputs, 3) if inputs else 100.0,
                all_pairs_covered=all(row['all_pairs_covered'] for row in sessions))


def trace_receipt(bundles: dict[str, Path], workspace: Path) -> dict:
    """Project the sessions with the live `trace-projection/4` (its fail-closed secret guard included) into
    `workspace`, then scan the projected bytes for private markers and file names. Each session projects under
    its study name: every sealed bundle's package directory is `run/`, and projected session names are unique."""
    named = workspace/'sessions'
    named.mkdir(parents=True)
    for study, run in bundles.items():
        (named/study).symlink_to(run, target_is_directory=True)
    out = workspace/'trace'
    project([named/study for study in bundles], out)
    files = sorted(path for path in out.rglob('*') if path.is_file())
    forbidden_names = sorted(str(path.relative_to(out)) for path in files if path.name in FORBIDDEN_NAMES)
    hits: dict[str, list[str]] = {marker: [] for marker in FORBIDDEN_MARKERS}
    public_mentions = []
    for path in files:
        data = path.read_bytes()
        relative = str(path.relative_to(out))
        if path.name in _PUBLIC_NAMES:
            if any(marker.encode() in data for marker in PRIVATE_TOOLS):
                public_mentions.append(relative)
            continue
        for marker in FORBIDDEN_MARKERS:
            if marker.encode() in data:
                hits[marker].append(relative)
    return dict(schema=TRACE_RECEIPT_SCHEMA, projection_schema='trace-projection/4', sessions=list(bundles),
                secret_guard='passed', projected_file_count=len(files),
                projected_manifest_sha256=file_sha256(out/'manifest.json'), forbidden_filenames=forbidden_names,
                forbidden_leakage_hits_excluding_public_guide=hits, public_guide_update_plan_mentions=public_mentions)


def _named_sessions(sessions: Sequence[str], index: dict) -> list[str]:
    """Validate each named session study before any path is joined: a study name, named once, indexed as present."""
    named: list[str] = []
    for study in sessions:
        if not isinstance(study, str) or not evidence.STUDY.fullmatch(study):
            raise PackageError(f'session study name {study!r} must be at most 80 lower-case letters, digits and hyphens')
        if study in named:
            raise PackageError(f'{study}: named twice')
        entry = index['studies'].get(study)
        if entry is None:
            raise PackageError(f'{study}: not an indexed study')
        if entry.get('availability') != 'present':
            raise PackageError(f'{study}: indexed as {entry.get("availability")!r}, not a present sealed bundle')
        named.append(study)
    if not named:
        raise PackageError('Name at least one sealed session bundle')
    return named


def _check_study_roots(sessions: Sequence[str], store: Path) -> Path:
    """Reject any symlinked or out-of-store study root BEFORE hashing or traversing any files."""
    if store.is_symlink() or not store.is_dir():
        raise PackageError('Evidence store must be a regular directory')
    root = store.resolve(strict=True)
    for study in sessions:
        target = store/study
        if target.is_symlink() or not target.is_dir() or target.resolve(strict=True).parent != root:
            raise PackageError(f'{study}: no sealed session bundle contained in the evidence store')
    return root


def _session_bundles(sessions: Sequence[str], store: Path) -> dict[str, Path]:
    """Each named study's complete session, contained in the store: no linked study root or run directory."""
    root = _check_study_roots(sessions, store)
    bundles = {}
    for study in sessions:
        target = store/study
        run, _ = complete_session(target)
        if not run.is_relative_to(root/study):
            raise PackageError(f'{study}: session directory escapes its sealed bundle')
        bundles[study] = run
    return bundles


def package(study: str, sessions: Sequence[str], cited_by: list[str], note: str, *, store: Path,
            manifests: Path = evidence.MANIFESTS, staging_root: Path | None = None, origin: str | None = None) -> dict:
    """Produce and seal one campaign's Q4 receipts, or refuse with nothing sealed."""
    if not evidence.STUDY.fullmatch(study):
        raise PackageError(f'study name {study!r} must be at most 80 lower-case letters, digits and hyphens')
    index = evidence.read_index(manifests)
    if study in index['studies']:
        raise PackageError(f'{study} is already sealed')
    sessions = _named_sessions(sessions, index)
    _check_study_roots(sessions, store)
    errors, notes = evidence.verify(full=True, store=store, manifests=manifests, expected=True, studies=sessions)
    if errors:
        raise PackageError('Session bundles do not verify: ' + '; '.join(errors))
    try:
        bundles = _session_bundles(sessions, store)
    except READ_ERRORS as exc:
        raise PackageError(f'Unreadable session bundle: {exc}') from exc
    staging = (staging_root or boundary.ROOT/'.runtime'/'ephemeral/evidence-staging')/f'{study}-{uuid.uuid4().hex[:8]}'
    staging.mkdir(parents=True)
    try:
        receipts = staging/'bundle'/RECEIPTS
        receipts.mkdir(parents=True)
        (receipts/'sessions-verify-full.txt').write_text(''.join(f'Evidence: {line}\n' for line in notes))
        try:
            pairs = frame_pair_receipt(bundles)
            trace = trace_receipt(bundles, staging/'work')
        except (*READ_ERRORS, ProjectionError) as exc:
            raise PackageError(f'Q4 receipts could not be produced: {exc}') from exc
        if pairs['missing_source_files'] or pairs['sha_mismatches']:
            raise PackageError('A retained frame is missing or differs from its recorded SHA-256')
        if trace['forbidden_filenames'] or any(trace['forbidden_leakage_hits_excluding_public_guide'].values()):
            raise PackageError('The projected trace carries a private file or marker')
        for name, value in (('frame-pair-reconciliation.json', pairs), ('trace-projection-4-summary.json', trace)):
            (receipts/name).write_text(json.dumps(value, indent=1, sort_keys=True) + '\n')
        if origin is None:
            commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=boundary.ROOT, check=True,
                                    capture_output=True, text=True).stdout.strip()
            origin = f'tools.campaign_evidence package@{commit}'
        # Seal and fully verify an unpublished trial copy first: publication happens only after every
        # receipt is produced and the exact bundle verifies, so no published study can fail verification.
        trial = dict(store=staging/'trial-store', manifests=staging/'trial-manifests')
        evidence.seal(study, [('.', staging/'bundle', origin)], cited_by, note, **trial)
        errors, _ = evidence.verify(full=True, expected=True, studies=[study], **trial)
        if errors:
            raise PackageError('Q4 receipts do not verify before publication: ' + '; '.join(errors))
        entry = evidence.seal(study, [('.', staging/'bundle', origin)], cited_by, note, store=store, manifests=manifests)
    finally:
        if staging.exists():
            evidence._writable(staging)  # the sealed trial copy is read-only
        shutil.rmtree(staging, ignore_errors=True)
    return entry


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    packing = commands.add_parser('package', help="seal one campaign's Q4 receipts from sealed session bundles")
    packing.add_argument('study')
    packing.add_argument('--session', action='append', required=True, help='a sealed session bundle study')
    packing.add_argument('--cited-by', action='append', required=True, help='a tracked record citing the receipts')
    packing.add_argument('--note', required=True)
    arguments = parser.parse_args(argv)
    try:
        entry = package(arguments.study, arguments.session, arguments.cited_by, arguments.note,
                        store=evidence.default_store())
    except (PackageError, evidence.EvidenceError, OSError) as error:
        print(f'Campaign evidence: {error}', file=sys.stderr)
        return 1
    print(json.dumps(entry, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
