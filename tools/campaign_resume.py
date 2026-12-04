"""Request a bounded finish-up or prepare a fresh admission from a verified clean stop."""
from __future__ import annotations

import argparse
import hashlib
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tempfile
import time

from harness.computer.protocol import ControlError
from harness.evaluation.core.sources import DRIVER_SCHEMA, MANIFEST_SCHEMA, RECEIPT_SCHEMA
from harness.jsonio import canonical, file_sha256, strict_loads

ROOT = Path(__file__).resolve().parents[1]
SESSIONS = Path('.runtime/computer-sessions')
STOP_REQUEST = 'operator-stop-request.json'
FINGERPRINT = 'userdir-fingerprint.json'
EXPECTED_FINGERPRINT = 'expected-userdir-fingerprint.json'
WORKING_STATE_PROVENANCE = 'working-state-provenance.json'
WORKING_STATE_PROVENANCE_SCHEMA = 'player-working-state-provenance/1'
LAUNCH_ARTIFACTS = ('started.json', 'session.sqlite3', 'native-process.json')

_STOP_SCHEMA = 'operator-stop-request/1'
_FINGERPRINT_SCHEMA = 'userdir-fingerprint/1'
_FINGERPRINT_FIELDS = {
    'schema', 'session', 'captured_wall', 'captured_under_lock', 'userdir_relpath',
    'entries', 'entries_sha256', 'file_count', 'total_bytes', 'receipt_sha256',
}


def _hex(value, length: int) -> bool:
    return isinstance(value, str) and re.fullmatch(f'[0-9a-f]{{{length}}}', value) is not None


def _positive_wall(value) -> bool:
    return type(value) in (int, float) and 0 < value < math.inf


def _present(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def _project_path(path: Path, parent: Path) -> Path:
    path = path.absolute()
    if parent not in path.parents or path != path.resolve():
        raise ValueError(f'{path}: select a canonical path inside {parent}')
    return path


def _bytes(path: Path, limit: int = 1024 * 1024) -> bytes:
    if path.is_symlink():
        raise ValueError(f'{path}: symlink is not allowed')
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError(f'{path}: expected a regular file')
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f'{path}: exceeds the byte limit')
    return data


def _object(path: Path, schema: str | None = None, *, limit: int = 1024 * 1024) -> dict:
    value = strict_loads(_bytes(path, limit))
    if not isinstance(value, dict) or (schema is not None and value.get('schema') != schema):
        raise ValueError(f'{path}: expected {schema or "a JSON object"}')
    return value


def atomic_sidecar(path: Path, payload: dict | bytes, *, replace: bool = False, durable: bool = False) -> None:
    """Publish complete 0600 bytes. With no replacement, the link reserves the name exclusively."""
    data = payload if isinstance(payload, bytes) else (canonical(payload, sort_keys=True) + '\n').encode()
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f'.{path.name}.')
    temporary = Path(name)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            if durable:
                stream.flush()
                os.fsync(stream.fileno())
        if replace:
            temporary.replace(path)
        else:
            os.link(temporary, path)
        if durable:
            sync_directory(path.parent)
    finally:
        temporary.unlink(missing_ok=True)



def sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def _check_stop_request(value: dict, session: str) -> None:
    if (set(value) != {'schema', 'session', 'requested_wall', 'reason'}
            or value['schema'] != _STOP_SCHEMA or value['session'] != session
            or not _positive_wall(value['requested_wall'])
            or not isinstance(value['reason'], str) or not value['reason'].strip()
            or len(value['reason']) > 200):
        raise ValueError('Invalid operator stop request schema, session, wall time or reason')


def operator_stop_requested(directory: Path, session: str) -> bool:
    path = directory / STOP_REQUEST
    try:
        _check_stop_request(_object(path, limit=4096), session)
    except FileNotFoundError:
        return False
    except (OSError, ValueError, RecursionError) as exc:
        raise ControlError(f'{path.name}: {exc}') from exc
    return True


def request_stop(run: Path, reason: str = 'Operator requested finish-up', *, root: Path = ROOT) -> dict:
    run = _project_path(run, root / SESSIONS)
    manifest = _object(run / 'manifest.json', MANIFEST_SCHEMA)
    session = manifest.get('session')
    started = _object(run / 'started.json', 'computer-start/1')
    if not _hex(session, 32) or started.get('session') != session:
        raise ValueError(f'{run}: invalid or mismatched session')
    if any(_present(run / name) for name in ('receipt.json', 'watch-terminal.json')):
        raise ValueError(f'{run}: admission has already ended')
    request = dict(schema=_STOP_SCHEMA, session=session, requested_wall=time.time(), reason=reason)
    _check_stop_request(request, session)
    atomic_sidecar(run / STOP_REQUEST, request)
    return request


def prepared_userdir(profile: dict) -> Path:
    path = Path(profile['shared_lock']).parent.parent / 'user'
    if path != path.resolve():
        raise ValueError(f'{path}: prepared userdir must be canonical and symlink-free')
    return path


def _entries_hash(entries: list[dict]) -> str:
    return hashlib.sha256(canonical(entries, sort_keys=True).encode()).hexdigest()


def _userdir_entries(userdir: Path) -> list[dict]:
    def fail(exc):
        raise exc

    def identity(info):
        return info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns

    if not stat.S_ISDIR(userdir.lstat().st_mode):
        raise ValueError(f'{userdir}: expected a symlink-free userdir')
    entries = []
    for directory, subdirectories, files, fd in os.fwalk(userdir, onerror=fail):
        for name in subdirectories:
            if not stat.S_ISDIR(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode):
                raise ValueError(f'{Path(directory) / name}: userdir contains a symlink')
        for name in files:
            path = Path(directory) / name
            file_fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(file_fd, 'rb') as stream:
                before = os.fstat(stream.fileno())
                if not stat.S_ISREG(before.st_mode):
                    raise ValueError(f'{path}: userdir contains a nonregular file')
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
                if (identity(before) != identity(os.fstat(stream.fileno()))
                        or identity(before) != identity(os.stat(name, dir_fd=fd, follow_symlinks=False))):
                    raise ValueError(f'{path}: file changed during fingerprint capture')
            entries.append(dict(path=path.relative_to(userdir).as_posix(), size=before.st_size, sha256=digest))
    return sorted(entries, key=lambda entry: entry['path'])


def _userdir_label(userdir: Path, root: Path) -> str:
    return userdir.relative_to(root).as_posix() if userdir.is_relative_to(root) else str(userdir)


def capture_userdir_fingerprint(userdir: Path, session: str, *, root: Path = ROOT) -> dict:
    """Called by the custodian after native absence while it owns the launch lock."""
    entries = _userdir_entries(userdir)
    return dict(schema=_FINGERPRINT_SCHEMA, session=session, captured_wall=time.time(),
                captured_under_lock=True, userdir_relpath=_userdir_label(userdir, root), entries=entries,
                entries_sha256=_entries_hash(entries), file_count=len(entries),
                total_bytes=sum(entry['size'] for entry in entries), receipt_sha256=None)


def verify_userdir_fingerprint(path: Path, userdir: Path, *, root: Path = ROOT,
                               session: str | None = None, receipt_sha256: str | None = None,
                               frozen_sha256: str | None = None) -> dict:
    raw = _bytes(path, 64 * 1024 * 1024)
    if frozen_sha256 is not None and hashlib.sha256(raw).hexdigest() != frozen_sha256:
        raise ValueError(f'{path}: frozen fingerprint bytes differ')
    fingerprint = strict_loads(raw)
    if (not isinstance(fingerprint, dict) or set(fingerprint) != _FINGERPRINT_FIELDS
            or fingerprint['schema'] != _FINGERPRINT_SCHEMA or fingerprint['captured_under_lock'] is not True
            or not _hex(fingerprint['session'], 32) or not _positive_wall(fingerprint['captured_wall'])
            or not _hex(fingerprint['receipt_sha256'], 64)
            or (session is not None and fingerprint['session'] != session)
            or (receipt_sha256 is not None and fingerprint['receipt_sha256'] != receipt_sha256)
            or fingerprint['userdir_relpath'] != _userdir_label(userdir, root)):
        raise ValueError(f'{path}: invalid fingerprint identity, lock attestation or receipt binding')
    entries = fingerprint['entries']
    if not isinstance(entries, list):
        raise ValueError(f'{path}: invalid fingerprint entries')
    previous = ''
    for entry in entries:
        if (not isinstance(entry, dict) or set(entry) != {'path', 'size', 'sha256'}
                or not isinstance(entry['path'], str) or entry['path'] <= previous
                or type(entry['size']) is not int or entry['size'] < 0 or not _hex(entry['sha256'], 64)):
            raise ValueError(f'{path}: invalid fingerprint entry or order')
        relative = PurePosixPath(entry['path'])
        if relative.is_absolute() or not relative.parts or '..' in relative.parts or relative.as_posix() != entry['path']:
            raise ValueError(f'{path}: invalid fingerprint entry path')
        previous = entry['path']
    if (type(fingerprint['file_count']) is not int or fingerprint['file_count'] != len(entries)
            or type(fingerprint['total_bytes']) is not int
            or fingerprint['total_bytes'] != sum(entry['size'] for entry in entries)
            or fingerprint['entries_sha256'] != _entries_hash(entries)):
        raise ValueError(f'{path}: fingerprint digest or totals differ')
    actual = _userdir_entries(userdir)
    if actual != entries or _entries_hash(actual) != fingerprint['entries_sha256']:
        raise ValueError(f'{userdir}: prepared userdir differs from {path.name}')
    return fingerprint


def _known_pid_absent(value, path: Path) -> None:
    if value is None:
        return
    if type(value) is not int or value <= 0:
        raise ValueError(f'{path}: invalid active-process evidence')
    try:
        os.kill(value, 0)
    except ProcessLookupError:
        return
    except PermissionError:
        pass
    raise ValueError(f'{path}: recorded process {value} is still present')


def _clean_stop(run: Path, manifest: dict, receipt: dict, *, driver_schema=DRIVER_SCHEMA) -> tuple[bool, list]:
    from harness.computer.channel import NATIVE_EOF_REASON
    from harness.evaluation.core.sources import read_operations
    from harness.trace.stores import sealed

    session = manifest['session']
    terminal = _object(run / 'watch-terminal.json', 'campaign-watch-terminal/4')
    coverage = ('terminal_coverage_verified', 'cleanup_verified', 'custodian_receipt_unchanged', 'manifest_unchanged')
    if (terminal.get('session') != session or terminal.get('reason') != 'custodian_terminal'
            or not all(terminal.get(field) is True for field in coverage)
            or terminal.get('manifest_sha256') != file_sha256(run / 'manifest.json')
            or terminal.get('custodian_receipt') != receipt):
        raise ValueError(f'{run}: positive custodian terminal coverage is required')
    if any(key.endswith('_error') for key in receipt) or not all(receipt.get(field) is True for field in (
            'input_authority_revoked', 'deciding_hosts_quiescent', 'native_absence_verified')):
        raise ValueError(f'{run}: custodian authority or process absence is unresolved')
    runner = terminal.get('children', {}).get('curator_runner', {})
    if runner.get('pid') is not None:
        cleanup = terminal.get('cleanup', {}).get('curator_runner', {})
        if not all(cleanup.get(field) is True for field in ('process_absent', 'group_absent')):
            raise ValueError(f'{run}: supervised curator cleanup is unresolved')
        _known_pid_absent(runner['pid'], run / 'watch-terminal.json')

    driver = receipt.get('driver') or {}
    actors = driver.get('actors')
    if (driver.get('schema') != driver_schema or driver.get('spend_complete') is not True
            or (receipt.get('accounting') or {}).get('spend_complete') is not True
            or not isinstance(actors, list) or not actors or any(not isinstance(actor, dict) for actor in actors)):
        raise ValueError(f'{run}: clean driver settlement and complete spend are required')
    final = actors[-1]
    settled, finish = final.get('settled') or {}, final.get('player_finish') or {}
    if not isinstance(settled, dict) or not isinstance(finish, dict):
        raise ValueError(f'{run}: final actor did not finish and settle cleanly')
    reason = settled.get('reason')
    actor_cleanup = final.get('cleanup') or {}
    if (settled.get('ok') is not True or reason not in ('external_stop_complete', 'task_complete', 'cannot_continue')
            or finish.get('disposition') != reason or final.get('orchestration_error') is not None
            or any(actor.get('receipt_error') is not None or actor.get('interruption') is not None for actor in actors)
            or final.get('accounting_complete') is not True or actor_cleanup.get('returncode') != 0
            or actor_cleanup.get('signals') != [] or actor_cleanup.get('process_absent') is not True
            or actor_cleanup.get('group_absent') is not True
            or driver.get('outcome') != f'player_{reason}_unassessed' or receipt.get('outcome') != driver['outcome']):
        raise ValueError(f'{run}: final actor did not finish and settle cleanly')
    ending_id = (driver.get('ending_request') or {}).get('id') if reason == 'external_stop_complete' else None
    if ((reason == 'external_stop_complete' and not _hex(ending_id, 32))
            or settled.get('control_id') != ending_id or finish.get('control_id') != ending_id):
        raise ValueError(f'{run}: final actor control ID does not match the accepted finish')

    native = (receipt.get('cleanup') or {}).get('native') or {}
    normal_exit = (receipt.get('normal_native_exit_zero') is True and native.get('returncode') == 0
                   and native.get('signals') == [])
    db, wal = run / 'session.sqlite3', run / 'session.sqlite3-wal'
    if db.is_symlink() or wal.is_symlink() or (_present(wal) and (not wal.is_file() or wal.stat().st_size)):
        raise ValueError(f'{run}: session database must be closed with no nonempty WAL or symlinks')
    stored_session, operations = read_operations(run)
    if stored_session != session:
        raise ValueError(f'{run}: operation store belongs to a different session')
    with sealed(db) as connection:
        if connection.execute('SELECT 1 FROM native_intents WHERE receipt IS NULL LIMIT 1').fetchone():
            raise ValueError(f'{run}: a native intent has no receipt')
        collections = {}
        for identity, encoded in connection.execute('SELECT operation, collections.receipt FROM collections '
                                                     'JOIN native_intents ON native_id=native_intents.id'):
            collections.setdefault(identity, []).append(strict_loads(encoded))
    for index, operation in enumerate(operations):
        receipts = (*operation.receipts, *collections.get(operation.operation_id, ()))
        deliveries = {entry['disposition'] for entry in receipts}
        eof = (normal_exit and index == len(operations) - 1 and operation.status == 'unknown'
               and operation.reason == NATIVE_EOF_REASON
               and all(entry['reason'] == NATIVE_EOF_REASON for entry in receipts if entry['disposition'] == 'unknown'))
        if (operation.status in ('pending', 'partial') or 'partial' in deliveries
                or (operation.status == 'unknown' or 'unknown' in deliveries) and not eof):
            raise ValueError(f'{run}: unresolved, partial or unknown delivery at operation {operation.operation_id}')
    return normal_exit, operations


def _carried_working_state(run: Path, session: str, receipt: dict) -> str:
    from tools.source_index import read_board

    actors = receipt['driver']['actors']
    final = actors[-1]
    index, actor = final.get('index'), final.get('actor_id')
    digest = final['player_finish'].get('working_state_sha256')
    if type(index) is not int or index != len(actors) or not _hex(actor, 32) or not _hex(digest, 64):
        raise ValueError(f'{run}: final actor receipt lacks a bound working state')
    actor_dir = run / 'actors' / f'{index:03d}'
    _project_path(actor_dir, run)
    for path in (run / 'working-state-final.json', actor_dir / 'working-state-final.json'):
        data, _ = read_board(path)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f'{path}: working state differs from the closed finish digest')
    provenance = _object(run / WORKING_STATE_PROVENANCE, WORKING_STATE_PROVENANCE_SCHEMA, limit=4096)
    expected = dict(schema=WORKING_STATE_PROVENANCE_SCHEMA, session=session, actor_id=actor,
                    actor_index=index, kind='finish', working_state_sha256=digest)
    if type(provenance.get('actor_index')) is not int or provenance != expected:
        raise ValueError(f'{run}: working state provenance differs from the closed finish')
    return digest


def _tail_gap(predecessor: Path, session: str, operations: list, coverage: dict, provenance: dict) -> dict:
    from collections import Counter
    from contextlib import closing
    from harness.trace.stores import sealed

    counts = Counter(operation.actor for operation in operations)
    with sealed(predecessor / 'session.sqlite3') as db:
        actors = [actor for (actor,) in db.execute('SELECT id FROM actors ORDER BY rowid')]
    if counts.keys() - set(actors):
        raise ValueError(f'{predecessor}: operations reference an unknown actor')
    names = {predecessor.name, session}
    for source, row in provenance['frames'].items():
        if source.startswith(session + '-'):
            names.add(row['session'])
    covered = 0
    stamps = (coverage, (provenance.get('last_admission') or {}).get('coverage'))
    for stamp in stamps:
        if not stamp or stamp['session'] not in names or stamp['actor'] is None:
            continue
        for index, actor in enumerate(actors, 1):
            if stamp['actor'] == f'{index:03d}':
                step = stamp['last_step']
                if type(step) is not int or not 0 <= step <= counts[actor]:
                    raise ValueError(f'{predecessor}: published coverage exceeds the sealed operation prefix')
                covered = max(covered, sum(counts[prior] for prior in actors[:index - 1]) + step)
                break
        else:
            raise ValueError(f'{predecessor}: published coverage references an unknown actor')
    return dict(total_operations=len(operations), covered_operations=covered, uncovered_operations=len(operations) - covered)


def abandon(package: Path, *, root: Path = ROOT) -> dict:
    """Release a prepared successor or a proven zero-actor launch from its parent claim."""
    from tools import campaign_package, lineage_head, spend_authorization

    root = root.resolve()
    runtime = root / '.runtime'
    package = _project_path(package, root / SESSIONS)
    manifest = package / 'manifest.json'
    profile, manifest_digest = spend_authorization.read_proof(manifest)
    labels = profile['labels']
    ref = profile.get('lineage_head')
    if profile.get('schema') != MANIFEST_SCHEMA or ref is None:
        raise ValueError('Abandon requires a current successor package with a parent claim')
    lineage_head.validate_ref(ref, world=labels['world'], lineage=labels['lineage'])
    lineage = lineage_head.Lineage(runtime, ref['lineage_key'])
    with lineage.paired():
        if spend_authorization.read_proof(manifest)[1] != manifest_digest:
            raise ValueError('Successor manifest changed before disposition')
        head = lineage.require_claim(ref, profile['session'], package, manifest_sha256=manifest_digest)
        claim = lineage._claim_path(ref['head_sha256'])
        marker = claim.with_suffix('.launched.json')
        receipt_path = package / 'receipt.json'
        spend = profile['spend_authorization']
        spend_authorization.validate_ref(spend)
        ledger = spend_authorization.Ledger(runtime, spend['authorization_id'])
        if not any(_present(path) for path in (marker, receipt_path, *(package / name for name in LAUNCH_ARTIFACTS))):
            ledger._release_package_unstarted(package, profile, lineage.key, manifest_sha256=manifest_digest,
                                              allow_missing=True)
            reason, evidence = 'abandoned-unstarted', manifest_digest
        else:
            receipt, evidence = spend_authorization.read_proof(receipt_path)
            if (receipt.get('driver') is not None or receipt.get('lineage_head') != ref
                    or receipt.get('session') != profile['session'] or receipt.get('spend_authorization') != spend
                    or not all(receipt.get(field) is True for field in (
                        'native_absence_verified', 'deciding_hosts_quiescent', 'input_authority_revoked'))):
                raise ValueError('Abandon requires a sealed zero-actor receipt and verified custody close-out')
            if _present(marker) and _object(marker, limit=4096) != dict(claim_sha256=file_sha256(claim)):
                raise ValueError('Launch marker differs from the durable claim')
            fingerprint = _project_path(root / head['checkpoint']['userdir_fingerprint_path'], runtime)
            lineage_head.verify_checkpoint(head, fingerprint, runtime / 'user', root=root)
            ledger.settle_player(package)
            curator_key = spend['curator_reservation_key']
            if curator_key is not None:
                runner_dir = package / campaign_package.RUNNER_DIRECTORY
                if not _present(package / 'watch-start.json') and not _present(runner_dir):
                    ledger._release_package_unstarted(package, profile, lineage.key, manifest_sha256=manifest_digest,
                                                      lanes=('curator_reservation_key',))
                else:
                    ledger.settle(curator_key)
            reason = 'abandoned-zero-actor'
        record = lineage.archive_claim(ref['head_sha256'], reason, evidence=evidence)
        return _object(record)


def prepare_resume(args, *, root: Path = ROOT) -> dict:
    """Freeze one successor from the active lineage head and reserve its complete spend slice."""
    from contextlib import ExitStack
    import shutil
    import subprocess
    from uuid import uuid4

    from harness.curator.knowledge import Repository
    from tools import campaign_package, knowledge_export, lineage_head, source_index, spend_authorization
    from tools.curator_host import live_runner

    root = root.resolve()
    runtime = root / '.runtime'
    key = lineage_head.lineage_key(args.world, args.lineage)
    lineage = lineage_head.Lineage(runtime, key)
    out = _project_path(args.out, root / SESSIONS)
    if _present(out):
        raise ValueError(f'{out}: Resume needs a fresh directory')
    with lineage.paired(), ExitStack() as locks:
        head, digest = lineage.read()
        lineage.assert_unclaimed(digest)
        predecessor = _project_path(root / head['last_clean_session']['run_path'], runtime)
        if out.is_relative_to(predecessor):
            raise ValueError('Resume output must be outside its predecessor')
        fingerprint_path = _project_path(root / head['checkpoint']['userdir_fingerprint_path'], runtime)
        fingerprint = lineage_head.verify_checkpoint(head, fingerprint_path, runtime / 'user', root=root)
        board_bytes, _ = source_index.read_board(predecessor / 'working-state-final.json')
        board_digest = hashlib.sha256(board_bytes).hexdigest()
        if (board_digest != head['board']['working_state_sha256']
                or hashlib.sha256(_bytes(predecessor / WORKING_STATE_PROVENANCE)).hexdigest() != head['board']['provenance_sha256']):
            raise ValueError('Predecessor Board or provenance differs from the lineage head')

        # The conversion/close-out retained the exact profile bytes in head storage.
        # An explicit current template supplies launch settings after a schema or installation change.
        template = predecessor
        if args.template is None:
            profile = lineage.profile(head)
        else:
            template = _project_path(args.template, runtime)
            profile = _object(template / 'manifest.json', MANIFEST_SCHEMA)
        if profile.get('schema') != MANIFEST_SCHEMA or set(profile) != campaign_package.FIELDS:
            raise ValueError('Select a current launch template for this migrated lineage')
        if (profile['labels']['world'], profile['labels']['lineage']) != (args.world, args.lineage):
            raise ValueError('Launch template labels differ from the lineage head')
        if prepared_userdir(profile) != runtime / 'user':
            raise ValueError('Launch template must use the canonical preparation lock and userdir')
        session, claim_id = uuid4().hex, uuid4().hex
        config_bytes, config = None, None
        pin = head['knowledge']
        if pin is not None:
            knowledge_root = _project_path(root / pin['root'], runtime / 'knowledge')
            repo = Repository(knowledge_root, live_runner.shadow.GAME)
            locks.enter_context(lineage_head.exclusive_lock(repo.state / 'lock', create=True))
            if knowledge_export.tag_commit(repo.path, pin['version']) != pin['commit']:
                raise ValueError('Pinned knowledge tag differs from the lineage head')
        if args.curator_config is not None:
            config_bytes = _bytes(args.curator_config)
            config = live_runner.read_config(args.curator_config, runtime)
            if pin is None or config['knowledge_root'] != knowledge_root or config_bytes != _bytes(args.curator_config):
                raise ValueError('Curator configuration changed or differs from the pinned knowledge repository')

        authorization_id = args.spend_authorization
        if head['spend_authorization'] not in (None, authorization_id):
            spend_authorization.Ledger(runtime, head['spend_authorization']).assert_settled(lineage=key)
        ledger = spend_authorization.Ledger(runtime, authorization_id)
        ref = spend_authorization.package_ref(ledger, session, reflection=profile['reflection'], curator=config is not None)
        successor = dict(profile, session=session, labels=dict(profile['labels'], admission=head['admission'] + 1),
                         source_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
                         player_store=str(out / 'player.sqlite3'), experiment_overlay=None,
                         lineage_head=lineage_head.reference(head, digest, claim_id), spend_authorization=ref,
                         spend_limit_usd=args.spend_limit_usd,
                         live_knowledge_updates=config is not None and profile['live_knowledge_updates'])
        for field in ('wall_seconds', 'max_actors'):
            override = getattr(args, field)
            if override is not None:
                successor[field] = override
        spend_authorization.check_deadline(ref['deadline_utc'], successor['wall_seconds'])
        index = source_index.index_from_roots(args.world, args.lineage, head['source_roots'],
                                             root=root, verify_images=True)
        initial_files = {}
        local_pins = (EXPECTED_FINGERPRINT, 'curator-runner-config.json')
        for name, sha in profile['initial_files'].items():
            path = Path(name)
            if path.parent == template:
                if path.name not in local_pins and profile.get('lineage_head') is not None:
                    raise ValueError(f'Launch template contains an unsupported session-local pin: {name}')
                continue
            copied = template / path.name
            if (template.is_relative_to(runtime / 'evidence') and path.name in local_pins
                    and not copied.is_symlink() and copied.is_file() and file_sha256(copied) == sha):
                # The sealed copy preserves the launch inputs, but its manifest
                # still names the old live package's absolute pins.
                continue
            initial_files[name] = sha

        out.mkdir(mode=0o700, parents=True)
        try:
            hashes = {}
            for name in ('route.json', 'mcp-template.json', 'context.txt', 'prompt.txt', 'target.json'):
                data = _bytes(template / name)
                if hashlib.sha256(data).hexdigest() != profile['files'][name]:
                    raise ValueError(f'{template / name}: frozen launch input differs from the pinned profile')
                if name == 'route.json':
                    route = strict_loads(data)
                    if route.get('schema') != campaign_package.HOST_SCHEMA or route.get('reflection') != profile['reflection']:
                        raise ValueError('Launch route schema or reflection differs from the profile')
                    route['spend_limit_usd'] = args.spend_limit_usd
                    data = (canonical(route) + '\n').encode()
                atomic_sidecar(out / name, data, durable=True)
                hashes[name] = hashlib.sha256(data).hexdigest()
            if pin is not None:
                exports = knowledge_export.export(out, repo, version=pin['version'], world=args.world, lineage=args.lineage,
                                                  context=profile['context'])
                successor['private_files'] = {name: exports[f'private/{name}'] for name in ('knowledge-full.json', 'units.json')}
                hashes['delivered-knowledge.json'] = exports['delivered-knowledge.json']
            else:
                # A standalone closed package may carry only its already frozen delivery.
                (out / 'private').mkdir()
                for name, sha in dict(profile['private_files'], **{'delivered-knowledge.json':
                                      profile['files']['delivered-knowledge.json']}).items():
                    relative = name if name == 'delivered-knowledge.json' else f'private/{name}'
                    data = _bytes(template / relative, 64 * 1024 * 1024)
                    if hashlib.sha256(data).hexdigest() != sha:
                        raise ValueError(f'{relative}: frozen knowledge bytes differ')
                    atomic_sidecar(out / relative, data, durable=True)
                hashes['delivered-knowledge.json'] = profile['files']['delivered-knowledge.json']
            atomic_sidecar(out / 'source-index.json', index, durable=True)
            atomic_sidecar(out / 'working-state.json', board_bytes, durable=True)
            hashes.update({'source-index.json': file_sha256(out / 'source-index.json'), 'working-state.json': board_digest})
            expected = out / EXPECTED_FINGERPRINT
            atomic_sidecar(expected, fingerprint, durable=True)
            initial_files[str(expected)] = file_sha256(expected)
            if config_bytes is not None:
                path = out / 'curator-runner-config.json'
                atomic_sidecar(path, config_bytes, durable=True)
                initial_files[str(path)] = file_sha256(path)
            successor.update(files=hashes, initial_files=initial_files)
            manifest = out / 'manifest.json'
            atomic_sidecar(manifest, successor, durable=True)
            campaign_package.preflight(out)
            rows = spend_authorization.player_requests(out, successor, route, key)
            if config is not None:
                rows.append(spend_authorization.curator_request(out, out / campaign_package.RUNNER_DIRECTORY,
                                                               successor, config, key))
            sync_directory(out.parent)
            manifest_digest = file_sha256(manifest)
            lineage.claim(digest, session, claim_id, out, manifest_sha256=manifest_digest)
            try:
                ledger.reserve_many(rows, wall_seconds=successor['wall_seconds'])
            except ValueError:
                # Admission failed before committing any additions. Keep the claim
                # as evidence and leave the parent available for a corrected package.
                lineage.archive_claim(digest, 'reservation-refused', evidence=manifest_digest)
                raise
        except BaseException:
            # Preserve a published package after an ambiguous reservation outcome
            # so abandon can reconcile it under the same locks.
            if not _present(lineage._claim_path(digest)):
                shutil.rmtree(out)
            raise
    return successor


def main(argv=None) -> int:
    import json
    import sqlite3
    import subprocess
    from harness.evaluation.core.sources import EvaluationError

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    stop = commands.add_parser('request-stop', help='request one bounded finish-up in an active admission')
    stop.add_argument('--run', type=Path, required=True)
    stop.add_argument('--reason', default='Operator requested finish-up')
    release = commands.add_parser('abandon', help='archive a successor claim with zero-actor or unstarted proof')
    release.add_argument('--package', type=Path, required=True)
    resume = commands.add_parser('resume', help='freeze one successor from the current lineage head')
    resume.add_argument('--world', required=True)
    resume.add_argument('--lineage', required=True)
    resume.add_argument('--out', type=Path, required=True)
    resume.add_argument('--template', type=Path, help='current launch package supplying updated launch inputs')
    resume.add_argument('--curator-config', type=Path)
    resume.add_argument('--spend-authorization', required=True)
    resume.add_argument('--spend-limit-usd', required=True)
    for field in ('wall-seconds', 'max-actors'):
        resume.add_argument(f'--{field}', type=int)
    args = parser.parse_args(argv)
    try:
        if args.command == 'request-stop':
            result = request_stop(args.run, args.reason)
        elif args.command == 'abandon':
            result = abandon(args.package)
        else:
            result = prepare_resume(args)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError,
            RecursionError, sqlite3.Error, subprocess.SubprocessError, EvaluationError, ControlError) as exc:
        parser.exit(1, f'campaign_resume: {exc}\n')
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
