"""Request orderly finish-up and verify the checkpoint for a successor launch."""
from __future__ import annotations

import argparse
import hashlib
import math
import os
from pathlib import Path, PurePosixPath
import re
import socket
import sqlite3
import stat
import tempfile
import time

from harness.contracts import CAMPAIGN_RUN as MANIFEST_SCHEMA
from harness.computer.channel import NATIVE_EOF_REASON
from harness.computer.protocol import START_SCHEMA, read_json
from harness.trace.stores import STORE_SCHEMA, STORE_USER_VERSION, SealedStoreError, sealed
from harness.finish_up import (
    CAUSE_OPERATOR, FINISH_UP_REQUEST as FINISH_UP_REQUEST, FINISH_UP_SCHEMA as FINISH_UP_SCHEMA,
    finish_up_requested as finish_up_requested, read_finish_up_request, request_finish_up,
    sync_directory as sync_directory,
)
from harness.watch_terminal import (
    ADVANCE_ELIGIBLE_OUTCOMES, DRIVER_SCHEMA, PAUSE_REQUESTED_FILE, RECEIPT_FILE, WATCH_TERMINAL_FILE,
    WATCH_START_FILE, read_watch_start, verify_watch_terminal_on_disk,
)
from harness.jsonio import canonical, file_sha256, strict_loads
from tools.player_working_state import MAX_COMMIT_BYTES, read_board_commit

ROOT = Path(__file__).resolve().parents[1]
SESSIONS = Path('.runtime/computer-sessions')
FINGERPRINT = 'userdir-fingerprint.json'
EXPECTED_FINGERPRINT = 'expected-userdir-fingerprint.json'
RETIRED_REFLECTION_FIELDS = frozenset({
    'reflection_requests_used', 'reflection_reported_usd', 'reflection_unpriced_requests',
})
_FINGERPRINT_SCHEMA = 'userdir-fingerprint/1'
_FINGERPRINT_FIELDS = {
    'schema', 'session', 'captured_wall', 'captured_under_lock', 'userdir_relpath',
    'entries', 'entries_sha256', 'file_count', 'total_bytes', 'receipt_sha256',
}
DRIVER_FILE = 'driver.json'
ACTOR_INDEX = 'actors.jsonl'
#: Custody facts every clean receipt reports as true.
CLEAN_CUSTODY = ('deciding_hosts_quiescent', 'native_absence_verified', 'input_authority_revoked',
                 'normal_native_exit_zero')
#: The closed `player-driver/11` record of a terminal input cut off by normal native exit.
TERMINAL_INPUT_FIELDS = frozenset({'actor_id', 'op_seq', 'operation', 'kind', 'status', 'reason',
                                   'native_exit_zero'})


def terminal_input_record(tail: dict) -> dict:
    """The only `terminal_unacknowledged_input` value a sealed operation tail admits."""
    return dict(tail, kind='input', status='unknown', reason=NATIVE_EOF_REASON, native_exit_zero=True)


def verify_terminal_input_in_store(directory: Path, driver: dict, settled_through: int) -> dict | None:
    """Verify against the sealed `session.sqlite3` that the sole unsettled operation is the final actor's
    unreceipted terminal input closed by native EOF (never fabricating receipts or advancing `settled_through`)."""
    store_path = directory / 'session.sqlite3'
    if store_path.is_symlink() or not store_path.is_file():
        return None
    try:
        with sealed(store_path) as db:
            if db.execute('PRAGMA user_version').fetchone()[0] != STORE_USER_VERSION:
                return None
            meta = dict(db.execute('SELECT key, value FROM metadata').fetchall())
            if (strict_loads(meta.get('schema', 'null')) != STORE_SCHEMA
                    or strict_loads(meta.get('session', 'null')) != driver.get('session')):
                return None
            state = db.execute('SELECT session, sealed, settled_through FROM session_state WHERE singleton=1').fetchone()
            unsettled = db.execute('SELECT seq, id, actor, kind, status, final_json FROM operations '
                                   'WHERE settled=0 ORDER BY seq LIMIT 2').fetchall()
            latest = db.execute('SELECT MAX(seq) FROM operations').fetchone()[0]
            # No DISTINCT: two unreceipted native intents on the tail operation must fail the single-intent rule.
            unreceipted = db.execute('SELECT op_seq, operation FROM native_intents WHERE receipt IS NULL '
                                     'ORDER BY op_seq LIMIT 2').fetchall()
    except (OSError, ValueError, SealedStoreError, sqlite3.Error):
        return None
    if state != (driver.get('session'), 1, settled_through) or len(unsettled) != 1:
        return None
    seq, identity, actor, kind, status, final = unsettled[0]
    tail = dict(actor_id=actor, op_seq=seq, operation=identity)
    last = driver.get('last_actor')
    if (seq != settled_through + 1 or latest != seq or unreceipted != [(seq, identity)] or final is None
            or driver.get('operation_tail') != tail or not isinstance(last, dict) or last.get('actor_id') != actor):
        return None
    record = terminal_input_record(tail)
    try:
        final_obj = strict_loads(final)
    except ValueError:
        return None
    if not isinstance(final_obj, dict) or (kind, status, final_obj.get('reason')) != (
            record['kind'], record['status'], record['reason']):
        return None
    return record


def settled_closeout(driver: dict, receipt: dict) -> bool:
    """Whether a driver's operation tail permits clean advancement under its receipt.

    Either every operation through the tail is settled, or the sole unsettled operation is the
    final actor's input whose native delivery a normal game exit (status 0) cut off before its
    receipt. That input stays unsettled: `settled_through` never covers it and nothing replays it.
    A Pause, abnormal exit, earlier gap or any other unsettled kind never qualifies.
    """
    seal = receipt.get('store_seal')
    if not isinstance(seal, dict) or seal.get('sealed') is not True:
        return False
    settled = seal.get('settled_through')
    if type(settled) is not int or settled < 0 or type(driver.get('settled_through')) is not int or driver['settled_through'] != settled:
        return False
    tail, terminal = driver.get('operation_tail'), driver.get('terminal_unacknowledged_input')
    if terminal is None:
        if tail is None:
            return settled == 0
        return (isinstance(tail, dict) and set(tail) == {'actor_id', 'op_seq', 'operation'}
                and type(tail.get('op_seq')) is int and tail['op_seq'] == settled)
    custody, last = receipt.get('custody'), driver.get('last_actor')
    return (type(terminal) is dict and set(terminal) == TERMINAL_INPUT_FIELDS
            and type(terminal.get('op_seq')) is int
            and type(terminal.get('native_exit_zero')) is bool and terminal['native_exit_zero'] is True
            and isinstance(custody, dict) and all(custody.get(key) is True for key in CLEAN_CUSTODY)
            and receipt.get('pause') is False and receipt.get('save_evidence_ref') is not None
            and isinstance(tail, dict) and set(tail) == {'actor_id', 'op_seq', 'operation'}
            and type(tail['op_seq']) is int and tail['op_seq'] == settled + 1
            and isinstance(last, dict) and tail['actor_id'] == last.get('actor_id')
            and terminal == terminal_input_record(tail))


def _verify_save_manifest(directory: Path, receipt: dict) -> None:
    save = receipt.get('save_evidence_ref')
    if not isinstance(save, dict) or save.get('ref') != 'save-manifest.jsonl' or not _hex(save.get('sha256'), 64):
        raise ValueError('Receipt does not bind a valid save manifest')
    path = directory / save['ref']
    if path.is_symlink() or not path.is_file() or file_sha256(path) != save['sha256']:
        raise ValueError('Bound save manifest is missing or differs from the verified receipt')


def _read_bounded_regular(path: Path, limit: int) -> bytes:
    """Open a regular non-symlink file once and read at most `limit` bytes (rejecting overflow)."""
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(path, flags)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(f'{path.name} must be a regular file')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(limit + 1)
    finally:
        os.close(fd)
    if len(raw) > limit:
        raise ValueError(f'{path.name} exceeds the {limit}-byte limit')
    return raw


def read_closeout_driver(directory: Path, receipt: dict, *, expected_outcome: str | None = None,
                         verify_save: bool = False) -> dict:
    """Read the `player-driver/11` summary a clean receipt binds and verify its settled tail and sealed store."""
    from harness.contracts import CAMPAIGN_RECEIPT

    if receipt.get('schema') != CAMPAIGN_RECEIPT or RETIRED_REFLECTION_FIELDS & receipt.keys():
        raise ValueError(f'Receipt is not a current {CAMPAIGN_RECEIPT} record')
    if expected_outcome is not None and receipt.get('outcome') != expected_outcome:
        raise ValueError(f'Receipt outcome {receipt.get("outcome")!r} disagrees with terminal {expected_outcome!r}')
    if receipt.get('outcome') not in ADVANCE_ELIGIBLE_OUTCOMES:
        raise ValueError(f'Receipt outcome {receipt.get("outcome")!r} does not permit clean advancement')
    if verify_save:
        _verify_save_manifest(directory, receipt)
    driver_ref = receipt.get('driver_ref')
    if not isinstance(driver_ref, dict) or driver_ref.get('ref') != DRIVER_FILE:
        raise ValueError('Receipt does not bind the driver record')
    path, index = directory / DRIVER_FILE, directory / ACTOR_INDEX
    if index.is_symlink() or not index.is_file():
        raise ValueError('Driver record and actor index must be regular files')
    try:
        driver_bytes = _read_bounded_regular(path, 262144)
    except OSError as exc:
        raise ValueError('Driver record and actor index must be regular files') from exc
    if hashlib.sha256(driver_bytes).hexdigest() != driver_ref.get('sha256'):
        raise ValueError('Driver record does not match the verified receipt')
    driver = strict_loads(driver_bytes.decode('utf-8'))
    if (not isinstance(driver, dict) or driver.get('schema') != DRIVER_SCHEMA or driver.get('session') != receipt.get('session')
            or driver.get('outcome') != receipt.get('outcome') or driver.get('actor_count') != driver_ref.get('actor_count')
            or RETIRED_REFLECTION_FIELDS & driver.keys()
            or 'board_tip' not in driver or file_sha256(index) != driver.get('actor_index_sha256')):
        raise ValueError(f'Driver record is not the {DRIVER_SCHEMA} summary of this receipt')
    validate_board_tip(driver['board_tip'])
    if not settled_closeout(driver, receipt):
        raise ValueError('Driver operation tail does not permit clean advancement')
    if driver.get('terminal_unacknowledged_input') is not None:
        verified = verify_terminal_input_in_store(directory, driver, driver['settled_through'])
        if verified != driver['terminal_unacknowledged_input']:
            raise ValueError('Sealed store does not verify terminal_unacknowledged_input')
    return driver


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


def read_json_object(path: Path, schema: str | None = None, *, limit: int = 1024 * 1024) -> dict:
    """Read a size-bounded JSON object and verify its schema when specified."""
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



def request_finish_up_cli(
    run: Path, reason: str = 'Operator requested finish-up', *, root: Path = ROOT,
) -> dict:
    run = _project_path(run, root / SESSIONS)
    manifest = read_json_object(run / 'manifest.json', MANIFEST_SCHEMA)
    session = manifest.get('session')
    started = read_json_object(run / 'started.json', START_SCHEMA)
    if not _hex(session, 32) or started.get('session') != session:
        raise ValueError(f'{run}: invalid or mismatched session')
    if any(_present(run / name) for name in (RECEIPT_FILE, WATCH_TERMINAL_FILE, PAUSE_REQUESTED_FILE)):
        raise ValueError(f'{run}: session has already ended or Emergency Pause was requested')
    finish_up_id = request_finish_up(run, session, CAUSE_OPERATOR, reason=reason)
    request = read_finish_up_request(run, session)
    if request is None or request['finish_up_id'] != finish_up_id:
        raise ValueError(f'{run}: published finish-up request is unavailable')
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


def _selected_lineage(run: Path, profile: dict, root: Path):
    from tools.lineage_head import Lineage

    if not _hex(profile.get('session'), 32):
        raise ValueError(f'{run}: invalid session identity')
    binding = profile.get('lineage')
    if not isinstance(binding, dict) or set(binding) != {
            'key', 'config_sha256', 'parent_checkpoint_sha256', 'claim_id'}:
        raise ValueError(f'{run}: invalid lineage binding')
    if (not _hex(binding['config_sha256'], 64) or not _hex(binding['claim_id'], 32)
            or binding['parent_checkpoint_sha256'] is not None and not _hex(binding['parent_checkpoint_sha256'], 64)):
        raise ValueError(f'{run}: invalid lineage digest or claim')
    return Lineage(root / '.runtime', binding['key'])


def _read_profile(run: Path) -> tuple[dict, str]:
    raw = _bytes(run / 'manifest.json')
    profile = strict_loads(raw)
    if not isinstance(profile, dict) or profile.get('schema') != MANIFEST_SCHEMA:
        raise ValueError(f'{run}: expected {MANIFEST_SCHEMA}')
    return profile, hashlib.sha256(raw).hexdigest()


def prepare_resume(run: Path, *, root: Path = ROOT) -> dict:
    """Verify predecessor authority and freeze the new lineage binding for package preparation."""
    from uuid import uuid4

    run = _project_path(run, root / SESSIONS)
    profile, manifest_sha256 = _read_profile(run)
    lineage = _selected_lineage(run, profile, root)
    with lineage.paired():
        head, _ = lineage.read()
        claim = head['claim']
        if claim is not None and claim['state'] == 'paused_terminal':
            raise ValueError('Emergency Pause permanently fenced this lineage (paused_terminal)')
        binding = dict(expected_session=profile['session'], expected_claim_id=profile['lineage']['claim_id'],
                       expected_manifest_sha256=manifest_sha256)
        terminal, receipt = verify_watch_terminal_on_disk(run, **binding)
        if terminal['outcome'] == 'paused':
            raise ValueError('Emergency Pause permanently fenced this session (paused)')
        if terminal['outcome'] not in ADVANCE_ELIGIBLE_OUTCOMES or receipt is None:
            raise ValueError(f'Cannot resume from {terminal["outcome"]} terminal')
        read_closeout_driver(run, receipt, expected_outcome=terminal['outcome'], verify_save=True)
        read_watch_start(run, **binding)
        if claim is not None:
            raise ValueError('Lineage already has a launch claim')
        checkpoint = head['checkpoint']
        terminal_sha256 = file_sha256(run / WATCH_TERMINAL_FILE)
        if (checkpoint is None or checkpoint['session'] != profile['session']
                or checkpoint['closeout_sha256'] != terminal_sha256
                or checkpoint['parent_checkpoint_sha256'] != profile['lineage']['parent_checkpoint_sha256']
                or head['config_sha256'] != profile['lineage']['config_sha256']):
            raise ValueError('Verified predecessor does not match the current checkpoint')
        if checkpoint['board_tip'] is not None:
            read_lineage_board_commit(lineage, checkpoint['board_tip'])
        return dict(key=lineage.key, config_sha256=head['config_sha256'],
                    parent_checkpoint_sha256=head['checkpoint_sha256'], claim_id=uuid4().hex)


def abandon(package: Path, *, root: Path = ROOT) -> dict:
    """Release only a launch with a verified zero-actor terminal."""
    package = _project_path(package, root / SESSIONS)
    profile, _ = _read_profile(package)
    lineage = _selected_lineage(package, profile, root)
    with lineage.game_locked():
        return lineage.abandon_pre_actor(package)


def validate_board_tip(tip):
    if tip is not None and (
            not isinstance(tip, dict) or set(tip) != {'ordinal', 'commit_sha256', 'state_sha256'}
            or type(tip['ordinal']) is not int or not 1 <= tip['ordinal'] < 2**53
            or not all(_hex(tip[field], 64) for field in ('commit_sha256', 'state_sha256'))):
        raise ValueError('Invalid working-state board tip')
    return tip


def read_lineage_board_commit(lineage, tip):
    """Read a checkpoint's content-addressed commit, which can predate the checkpoint session."""
    path = lineage.path / 'board-commits' / f'{tip["commit_sha256"]}.json'
    if path.parent.is_symlink():
        raise ValueError('Lineage Board commit directory must be canonical')
    record = strict_loads(_read_bounded_regular(path, MAX_COMMIT_BYTES))
    state = record.get('state') if isinstance(record, dict) else None
    if isinstance(state, dict) and state.get('schema') == 'player-working-state/3':
        raise ValueError('Checkpoint uses player-working-state/3. Resume requires player-working-state/4. '
                         'Convert the checkpoint offline or retire this lineage and start a fresh one.')
    return read_board_commit(path, session=record['session'], tip=tip)


def checkpoint_board(lineage, directory, session, driver):
    """Keep a content-addressed Board commit available to the next session."""
    tip = validate_board_tip(driver['board_tip'])
    head, _ = lineage.read()
    parent_tip = head['checkpoint']['board_tip'] if head['checkpoint'] else None
    if tip is None:
        if parent_tip is not None:
            raise ValueError('Driver omitted the inherited Board tip')
        return None
    source = directory / 'working-state-commits' / f'v{tip["ordinal"]}.json'
    if tip == parent_tip and not (source.exists() or source.is_symlink()):
        read_lineage_board_commit(lineage, tip)
        return tip
    read_board_commit(source, session=session, tip=tip)
    with source.open('rb') as stream:
        raw = stream.read(MAX_COMMIT_BYTES + 1)
    identity = tip['commit_sha256']

    if hashlib.sha256(raw).hexdigest() != identity:
        raise ValueError('Board commit changed during close-out')
    parent = lineage.path / 'board-commits'
    parent.mkdir(mode=0o700, exist_ok=True)
    if parent.is_symlink():
        raise ValueError('Lineage Board commit directory must be canonical')
    sync_directory(lineage.path)
    target = parent / f'{identity}.json'
    try:
        atomic_sidecar(target, raw, durable=True)
    except FileExistsError:
        if target.is_symlink() or file_sha256(target) != identity:
            raise ValueError('Existing lineage Board commit differs from its digest')
        sync_directory(parent)
    return tip


def _port_listening(port) -> bool:
    if type(port) is not int or not 0 < port < 65536:
        return False
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=.5):
            return True
    except OSError:
        return False


def _pre_spawn_processes_alive(run: Path, profile: dict) -> bool:
    """Liveness proof beyond the supervisor lock: the loopback ports the launch published."""
    ports = [profile.get('port')]
    try:
        ports.append(read_json(run / WATCH_START_FILE, 16384).get('viewer_port'))
    except (OSError, ValueError):
        pass
    return any(_port_listening(port) for port in ports)


def recover_pre_spawn_cli(package: Path, *, root: Path = ROOT) -> dict:
    """Clear a `starting` or pre-spawn `active` claim only when no supervisor can be alive."""
    package = _project_path(package, root / SESSIONS)
    profile, _ = _read_profile(package)
    lineage = _selected_lineage(package, profile, root)
    with lineage.game_locked():
        return lineage.recover_pre_spawn_claim(
            package, processes_alive_fn=lambda: _pre_spawn_processes_alive(package, profile))


def advance_deferred_cli(run: Path, *, root: Path = ROOT) -> dict:
    """Retry clean advancement from the verified durable terminal; idempotent once advanced."""
    from tools.lineage_head import supervisor_live

    run = _project_path(run, root / SESSIONS)
    if supervisor_live(run):
        raise ValueError('Cannot advance while the supervisor holds supervisor-live.lock')
    profile, digest = _read_profile(run)
    lineage = _selected_lineage(run, profile, root)
    binding = dict(expected_session=profile['session'], expected_claim_id=profile['lineage']['claim_id'],
                   expected_manifest_sha256=digest)
    with lineage.game_locked():
        terminal, receipt = verify_watch_terminal_on_disk(run, **binding, fsync_dir=True)
        terminal_sha256 = file_sha256(run / WATCH_TERMINAL_FILE)
        head, _ = lineage.read()
        checkpoint = head['checkpoint']
        if head['claim'] is None and checkpoint is not None and checkpoint['session'] == profile['session']:
            if checkpoint['closeout_sha256'] != terminal_sha256:
                raise ValueError('Verified terminal digest disagrees with committed lineage checkpoint')
            return dict(action='already_advanced', checkpoint_sha256=head['checkpoint_sha256'])
        if terminal['outcome'] not in ADVANCE_ELIGIBLE_OUTCOMES or receipt is None:
            raise ValueError(f'Cannot advance from {terminal["outcome"]} terminal')
        driver = read_closeout_driver(run, receipt, expected_outcome=terminal['outcome'], verify_save=True)
        board_tip = checkpoint_board(lineage, run, profile['session'], driver)
        head = lineage.advance_on_closeout(
            run, closeout_sha256=terminal_sha256,
            save_manifest_sha256=receipt['save_evidence_ref']['sha256'], board_tip=board_tip)
        return dict(action='advanced', checkpoint_sha256=head['checkpoint_sha256'])


def main(argv=None) -> int:
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    stop = commands.add_parser('request-finish-up', help='request bounded finish-up in an active session')
    stop.add_argument('--run', type=Path, required=True)
    stop.add_argument('--reason', default='Operator requested finish-up')
    release = commands.add_parser('abandon', help='release a verified zero-actor launch claim')
    release.add_argument('--package', type=Path, required=True)
    recover = commands.add_parser('recover', help='clear a pre-spawn launch claim left by a crashed supervisor')
    recover.add_argument('--package', type=Path, required=True)
    advance = commands.add_parser('advance', help='finish a deferred clean advancement from a verified terminal')
    advance.add_argument('--run', type=Path, required=True)
    resume = commands.add_parser('resume', help='verify the predecessor and print the successor lineage binding')
    resume.add_argument('--run', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'request-finish-up':
            result = request_finish_up_cli(args.run, args.reason)
        elif args.command == 'abandon':
            result = abandon(args.package)
        elif args.command == 'recover':
            result = recover_pre_spawn_cli(args.package)
        elif args.command == 'advance':
            result = advance_deferred_cli(args.run)
        else:
            result = prepare_resume(args.run)
    except (OSError, ValueError, RecursionError) as exc:
        parser.exit(1, f'campaign_resume: {exc}\n')
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
