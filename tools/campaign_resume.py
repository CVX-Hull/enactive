"""Request orderly finish-up and verify the checkpoint for a successor launch."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import socket
import sqlite3
import stat
import tempfile

from harness.contracts import CAMPAIGN_RUN as MANIFEST_SCHEMA
from harness.contracts import PLAYER_WORKING_STATE, SAVE_MANIFEST_SCHEMA
from harness.computer.channel import NATIVE_EOF_REASON
from harness.computer.protocol import START_SCHEMA, read_json
from harness.computer.store import durable_progress
from harness.trace.stores import STORE_SCHEMA, STORE_USER_VERSION, SealedStoreError, sealed
from harness.finish_up import (
    CAUSE_OPERATOR, FINISH_UP_REQUEST as FINISH_UP_REQUEST, FINISH_UP_SCHEMA as FINISH_UP_SCHEMA,
    finish_up_requested as finish_up_requested, read_finish_up_request, request_finish_up,
    sync_directory as sync_directory,
)
from harness.watch_terminal import (
    ADVANCE_ELIGIBLE_OUTCOMES, DRIVER_SCHEMA, PAUSE_REQUESTED_FILE, RECEIPT_FILE, WATCH_TERMINAL_FILE,
    WATCH_START_FILE, actor_id_ordinal, read_watch_start, verify_watch_terminal_on_disk,
)
from harness.jsonio import canonical, file_sha256, strict_loads
from tools.player_working_state import MAX_COMMIT_BYTES, read_board_commit

ROOT = Path(__file__).resolve().parents[1]
SESSIONS = Path('.runtime/state/computer-sessions')
DRIVER_FILE = 'driver.json'
ACTOR_INDEX = 'actors.jsonl'
#: The closed `campaign-receipt/11` record the custodian writes.
RECEIPT_FIELDS = frozenset({'schema', 'session', 'manifest_sha256', 'started_at', 'ended_at', 'outcome', 'custody',
                            'pause', 'driver_ref', 'store_seal', 'save_evidence_ref', 'spend'})
#: The closed outcome set a custodian `campaign-receipt/11` can report.
CUSTODIAN_RECEIPT_OUTCOMES = frozenset({'completed', 'orderly_stop', 'incomplete', 'interrupted'})
#: The closed `player-driver/12` summary.
DRIVER_FIELDS = frozenset({'schema', 'session', 'outcome', 'finish_up', 'actor_count', 'last_actor',
                           'actor_index_sha256', 'board_tip', 'operation_tail', 'settled_through',
                           'terminal_unacknowledged_input'})
#: Custody facts every clean receipt reports as true.
CLEAN_CUSTODY = ('deciding_hosts_quiescent', 'native_absence_verified', 'input_authority_revoked',
                 'normal_native_exit_zero')
#: The closed `player-driver/12` record of the one native request a normal native exit cut off: the
#: tail input operation and the request's kind and (for input) action ordinal.
TERMINAL_INPUT_FIELDS = frozenset({'actor_id', 'op_seq', 'operation', 'request_kind', 'action_index',
                                   'native_exit_zero'})
#: The closed operation tail a driver names and the closed store seal a receipt binds.
TAIL_FIELDS = frozenset({'actor_id', 'op_seq', 'operation'})
STORE_SEAL_FIELDS = frozenset({'session', 'sealed', 'settled_through', 'wal_bytes'})


def terminal_input_record(tail: dict, request_kind: str, action_index: int | None) -> dict:
    """The only `terminal_unacknowledged_input` value a sealed operation tail admits."""
    return dict(tail, request_kind=request_kind, action_index=action_index, native_exit_zero=True)


def _eof_cut(final: dict, request_kind: str, action_index: int | None) -> bool:
    """Whether the tail's final record says native EOF cut off exactly this request."""
    delivery, observation = final.get('delivery'), final.get('observation')
    if not isinstance(delivery, dict) or not isinstance(observation, dict):
        return False
    if request_kind == 'input':
        return (final.get('status') == 'unknown' and delivery.get('remaining') == 'unresolved'
                and delivery.get('reason') == NATIVE_EOF_REASON and delivery.get('delivered') == action_index)
    return (request_kind == 'observe' and action_index is None and final.get('status') == 'completed'
            and delivery.get('remaining') == 'none'
            and observation == dict(status='unresolved', reason=NATIVE_EOF_REASON))


def verify_terminal_input_in_store(directory: Path, driver: dict, settled_through: int) -> dict | None:
    """Verify against the sealed `session.sqlite3` that the sole unsettled operation is the final actor's
    input whose one unreceipted native request native EOF cut off: an input action (delivery unresolved)
    or the post-input observation after full delivery. Never fabricates receipts or advances `settled_through`."""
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
            unsettled = db.execute('SELECT seq, id, actor, kind, status, final_json, input_json FROM operations '
                                   'WHERE settled=0 ORDER BY seq LIMIT 2').fetchall()
            durable = [(request, index, strict_loads(receipt) if receipt is not None else None)
                       for request, index, receipt in db.execute(
                           'SELECT request_kind, action_index, receipt FROM native_intents WHERE op_seq=? '
                           'ORDER BY rowid', (unsettled[0][0] if unsettled else 0,))]
            latest = db.execute('SELECT MAX(seq) FROM operations').fetchone()[0]
            # No DISTINCT: two unreceipted native intents on the tail operation must fail the single-intent rule.
            unreceipted = db.execute('SELECT op_seq, operation, request_kind, action_index FROM native_intents '
                                     'WHERE receipt IS NULL ORDER BY op_seq LIMIT 2').fetchall()
    except (OSError, ValueError, SealedStoreError, sqlite3.Error):
        return None
    if state != (driver.get('session'), 1, settled_through) or len(unsettled) != 1 or len(unreceipted) != 1:
        return None
    seq, identity, actor, kind, status, final, actions = unsettled[0]
    tail = dict(actor_id=actor, op_seq=seq, operation=identity)
    last = driver.get('last_actor')
    intent_seq, intent_operation, request_kind, action_index = unreceipted[0]
    if (seq != settled_through + 1 or latest != seq or (intent_seq, intent_operation) != (seq, identity)
            or kind != 'input'
            or driver.get('operation_tail') != tail or not isinstance(last, dict) or last.get('actor_id') != actor):
        return None
    try:
        # The durable native rows alone say what was delivered; a custodian that ended before
        # finalizing leaves only them, which describe its crash and never a native EOF cut.
        delivery, observation = durable_progress(kind, strict_loads(actions), durable)
        final_obj = strict_loads(final) if final is not None else dict(
            status=status, delivery=delivery, observation=observation)
    except ValueError:
        return None
    if (not isinstance(final_obj, dict) or final_obj.get('status') != status
            or not isinstance(final_obj.get('delivery'), dict)
            or final_obj['delivery'].get('delivered') != delivery['delivered']
            or not _eof_cut(final_obj, request_kind, action_index)):
        return None
    return terminal_input_record(tail, request_kind, action_index)


def valid_operation_tail(tail: object) -> bool:
    """A closed `{actor_id, op_seq, operation}` naming one stored operation by actor, sequence and ID."""
    if type(tail) is not dict or set(tail) != TAIL_FIELDS:
        return False
    try:
        actor_id_ordinal(tail['actor_id'])
    except ValueError:
        return False
    return type(tail['op_seq']) is int and tail['op_seq'] >= 1 and _hex(tail['operation'], 32)


def verify_closeout_store(directory: Path, driver: dict) -> None:
    """Compare a closeout's driver tail and settled prefix with the sealed `session.sqlite3` itself.

    The store must be the sealed current store of the driver's session, settled exactly through the
    driver's `settled_through`, its last operation must be the driver's tail (or none), and the only
    unsettled operation may be the tail a verified terminal unacknowledged input names."""
    store_path = directory / 'session.sqlite3'
    if store_path.is_symlink() or not store_path.is_file():
        raise ValueError('Sealed store is missing or not a regular file')
    try:
        with sealed(store_path) as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            meta = dict(db.execute('SELECT key, value FROM metadata').fetchall())
            state = db.execute('SELECT session, sealed, settled_through FROM session_state WHERE singleton=1').fetchone()
            latest = db.execute('SELECT seq, id, actor FROM operations ORDER BY seq DESC LIMIT 1').fetchone()
            unsettled = [seq for (seq,) in db.execute('SELECT seq FROM operations WHERE settled=0 ORDER BY seq')]
        schema, session = strict_loads(meta.get('schema', 'null')), strict_loads(meta.get('session', 'null'))
    except (OSError, ValueError, SealedStoreError, sqlite3.Error) as exc:
        raise ValueError(f'Sealed store is unreadable: {exc}') from exc
    expected = driver['session']
    if (version, schema, session, state) != (STORE_USER_VERSION, STORE_SCHEMA, expected,
                                             (expected, 1, driver['settled_through'])):
        raise ValueError('Sealed store does not match the closeout session or settled prefix')
    tail = driver['operation_tail']
    if (None if tail is None else (tail['op_seq'], tail['operation'], tail['actor_id'])) != latest:
        raise ValueError('Sealed store does not match the driver operation tail')
    if unsettled != ([] if driver['terminal_unacknowledged_input'] is None else [tail['op_seq']]):
        raise ValueError('Sealed store has unsettled operations the closeout does not name')


def settled_closeout(driver: dict, receipt: dict) -> bool:
    """Whether a driver's operation tail permits clean advancement under its receipt.

    Either every operation through the tail is settled, or the sole unsettled operation is the
    final actor's input whose native delivery a normal game exit (status 0) cut off before its
    receipt. That input stays unsettled: `settled_through` never covers it and nothing replays it.
    A Pause, abnormal exit, earlier gap or any other unsettled kind never qualifies.
    """
    seal = receipt.get('store_seal')
    if (type(seal) is not dict or set(seal) != STORE_SEAL_FIELDS or seal['sealed'] is not True
            or seal['session'] != driver.get('session') or type(seal['wal_bytes']) is not int
            or seal['wal_bytes'] != 0):
        return False
    settled = seal.get('settled_through')
    if type(settled) is not int or settled < 0 or type(driver.get('settled_through')) is not int or driver['settled_through'] != settled:
        return False
    custody = receipt.get('custody')
    if (type(custody) is not dict or set(custody) != set(CLEAN_CUSTODY)
            or not all(custody.get(key) is True for key in CLEAN_CUSTODY)
            or receipt.get('pause') is not False):
        return False
    tail, terminal = driver.get('operation_tail'), driver.get('terminal_unacknowledged_input')
    if tail is not None and not valid_operation_tail(tail):
        return False
    if terminal is None:
        if tail is None:
            return settled == 0
        return tail['op_seq'] == settled
    last = driver.get('last_actor')
    return (type(terminal) is dict and set(terminal) == TERMINAL_INPUT_FIELDS
            and type(terminal.get('op_seq')) is int
            and type(terminal.get('native_exit_zero')) is bool and terminal['native_exit_zero'] is True
            and receipt.get('save_evidence_ref') is not None
            and tail is not None and tail['op_seq'] == settled + 1
            and isinstance(last, dict) and tail['actor_id'] == last.get('actor_id')
            and terminal.get('request_kind') in ('input', 'observe')
            and (terminal.get('action_index') is None if terminal['request_kind'] == 'observe'
                 else type(terminal.get('action_index')) is int and terminal['action_index'] >= 0)
            and terminal == terminal_input_record(tail, terminal['request_kind'], terminal['action_index']))


def _valid_manifest_path(value: object) -> bool:
    if type(value) is not str or not value or value.startswith('/') or '\x00' in value:
        return False
    parts = value.split('/')
    return all(part and part not in ('.', '..') for part in parts)


def _verify_save_manifest(directory: Path, receipt: dict) -> None:
    save = receipt.get('save_evidence_ref')
    if not isinstance(save, dict) or save.get('ref') != 'save-manifest.jsonl' or not _hex(save.get('sha256'), 64):
        raise ValueError('Receipt does not bind a valid save manifest')
    path = directory / save['ref']
    if path.is_symlink() or not path.is_file() or file_sha256(path) != save['sha256']:
        raise ValueError('Bound save manifest is missing or differs from the verified receipt')
    expected_header = (canonical(dict(schema=SAVE_MANIFEST_SCHEMA), sort_keys=True) + '\n').encode()
    previous_path = None
    with path.open('rb') as stream:
        header = stream.readline()
        if header != expected_header:
            raise ValueError(f'Bound save manifest is not a current {SAVE_MANIFEST_SCHEMA} inventory')
        for raw in stream:
            if not raw.endswith(b'\n'):
                raise ValueError('Bound save manifest has an unterminated row')
            try:
                entry = json.loads(raw)
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ValueError('Bound save manifest contains invalid JSON') from exc
            if type(entry) is not dict:
                raise ValueError('Bound save manifest row must be an object')
            kind = entry.get('kind')
            if kind == 'dir':
                valid = set(entry) == {'kind', 'path'} and _valid_manifest_path(entry['path'])
            elif kind == 'file':
                valid = (set(entry) == {'kind', 'path', 'size', 'sha256', 'executable'}
                         and _valid_manifest_path(entry['path'])
                         and type(entry['size']) is int and entry['size'] >= 0
                         and _hex(entry['sha256'], 64)
                         and type(entry['executable']) is bool)
            else:
                valid = False
            if not valid or raw != (canonical(entry, sort_keys=True) + '\n').encode():
                raise ValueError(f'Bound save manifest is not a current {SAVE_MANIFEST_SCHEMA} inventory')
            if previous_path is not None and entry['path'] <= previous_path:
                raise ValueError('Bound save manifest paths are not strictly sorted')
            previous_path = entry['path']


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
    """Read the `player-driver/12` summary a clean receipt binds and verify its settled tail and sealed store."""
    from harness.contracts import CAMPAIGN_RECEIPT

    if receipt.get('schema') != CAMPAIGN_RECEIPT or set(receipt) != RECEIPT_FIELDS:
        raise ValueError(f'Receipt is not a current {CAMPAIGN_RECEIPT} record')
    if expected_outcome is not None and receipt.get('outcome') != expected_outcome:
        raise ValueError(f'Receipt outcome {receipt.get("outcome")!r} disagrees with terminal {expected_outcome!r}')
    if receipt.get('outcome') not in ADVANCE_ELIGIBLE_OUTCOMES:
        raise ValueError(f'Receipt outcome {receipt.get("outcome")!r} does not permit clean advancement')
    if verify_save:
        _verify_save_manifest(directory, receipt)
    driver_ref = receipt.get('driver_ref')
    if (type(driver_ref) is not dict or set(driver_ref) != {'ref', 'sha256', 'actor_count'}
            or driver_ref['ref'] != DRIVER_FILE or not _hex(driver_ref['sha256'], 64)
            or type(driver_ref['actor_count']) is not int or driver_ref['actor_count'] < 0):
        raise ValueError('Receipt does not bind a valid closed driver record')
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
    if (not isinstance(driver, dict) or set(driver) != DRIVER_FIELDS or driver['schema'] != DRIVER_SCHEMA
            or driver['session'] != receipt.get('session')
            or driver['outcome'] != receipt.get('outcome') or driver['actor_count'] != driver_ref.get('actor_count')
            or file_sha256(index) != driver['actor_index_sha256']):
        raise ValueError(f'Driver record is not the {DRIVER_SCHEMA} summary of this receipt')
    validate_board_tip(driver['board_tip'])
    if not settled_closeout(driver, receipt):
        raise ValueError('Driver operation tail does not permit clean advancement')
    verify_closeout_store(directory, driver)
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



def target_userdir(target: dict) -> Path:
    """The userdir the verified prepared-target descriptor names; never derived from another path."""
    path = Path(target['userdir'])
    if not path.is_absolute() or path != path.resolve() or path.is_symlink():
        raise ValueError(f'{path}: prepared userdir must be canonical and symlink-free')
    return path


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
            path = Path(directory) / name
            if not stat.S_ISDIR(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode):
                raise ValueError(f'{path}: userdir contains a symlink')
            rel = path.relative_to(userdir).as_posix()
            if not _valid_manifest_path(rel):
                raise ValueError(f'{path}: invalid save manifest path')
            entries.append(dict(kind='dir', path=rel))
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
                    raise ValueError(f'{path}: file changed during save manifest capture')
            rel = path.relative_to(userdir).as_posix()
            if not _valid_manifest_path(rel):
                raise ValueError(f'{path}: invalid save manifest path')
            entries.append(dict(kind='file', path=rel,
                                size=before.st_size, sha256=digest,
                                executable=bool(before.st_mode & 0o111)))
    return sorted(entries, key=lambda entry: entry['path'])


def userdir_manifest(userdir: Path):
    """Yield the `save-manifest/2` header and each canonical inventory row with its exact bytes."""
    if userdir != userdir.resolve():
        raise ValueError(f'{userdir}: expected a canonical, symlink-free userdir')
    header = dict(schema=SAVE_MANIFEST_SCHEMA)
    yield header, (canonical(header, sort_keys=True) + '\n').encode()
    for entry in _userdir_entries(userdir):
        yield entry, (canonical(entry, sort_keys=True) + '\n').encode()


def userdir_digest(userdir: Path) -> str:
    digest = hashlib.sha256()
    for _, row in userdir_manifest(userdir):
        digest.update(row)
    return digest.hexdigest()


def verify_userdir_digest(userdir: Path, expected: str) -> None:
    if userdir_digest(userdir) != expected:
        raise ValueError(f'{userdir}: userdir differs from save manifest {expected}')


def verified_checkpoint_snapshot(lineage, checkpoint: dict) -> Path:
    save_sha = checkpoint['save_manifest_sha256']
    snapshot = lineage.path / 'save-snapshots' / save_sha
    verify_userdir_digest(snapshot, save_sha)
    return snapshot


def sync_tree(root: Path) -> None:
    """Fsync every regular file and directory in a verified userdir tree bottom-up."""
    def fail(error):
        raise error

    for directory, children, files, fd in os.fwalk(root, topdown=False, onerror=fail):
        for name in children:
            if not stat.S_ISDIR(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode):
                raise ValueError(f'{Path(directory) / name}: userdir contains a symlink')
        for name in files:
            file_fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            try:
                if not stat.S_ISREG(os.fstat(file_fd).st_mode):
                    raise ValueError(f'{Path(directory) / name}: userdir contains a nonregular file')
                os.fsync(file_fd)
            finally:
                os.close(file_fd)
        sync_directory(Path(directory))


@contextmanager
def staged_userdir(source: Path, stage: Path, expected: str):
    """Copy, verify and sync a userdir before the caller publishes it by rename."""
    if _present(stage):
        # An interrupted attempt can leave a partial copy at this reserved name.
        shutil.rmtree(stage)
    stage.mkdir(mode=0o700)

    def fail(error):
        raise error

    try:
        for directory, children, files, fd in os.fwalk(source, onerror=fail):
            dest = stage / Path(directory).relative_to(source)
            for name in children:
                if not stat.S_ISDIR(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode):
                    raise ValueError(f'{Path(directory) / name}: userdir contains a symlink')
                (dest / name).mkdir(mode=0o700)
            for name in files:
                file_fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
                with os.fdopen(file_fd, 'rb') as src:
                    src_stat = os.fstat(src.fileno())
                    if not stat.S_ISREG(src_stat.st_mode):
                        raise ValueError(f'{Path(directory) / name}: userdir contains a nonregular file')
                    with (dest / name).open('xb') as dst:
                        os.fchmod(dst.fileno(), 0o700 if (src_stat.st_mode & 0o111) else 0o600)
                        shutil.copyfileobj(src, dst)
                        dst.flush()
                        os.fsync(dst.fileno())
        verify_userdir_digest(stage, expected)
        for directory, _, _ in os.walk(stage, topdown=False, onerror=fail):
            sync_directory(Path(directory))
        yield stage
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def checkpoint_userdir(lineage, run_dir: Path, userdir: Path, receipt: dict) -> str:
    """Publish or verify the receipt-bound clean save snapshot while the caller owns the game lock."""
    from tools.lineage_head import _mkdir

    _verify_save_manifest(run_dir, receipt)
    save_sha = receipt['save_evidence_ref']['sha256']
    snapshots = lineage.path / 'save-snapshots'
    target = snapshots / save_sha
    if _present(target):
        verify_userdir_digest(target, save_sha)
        sync_directory(snapshots)
    else:
        verify_userdir_digest(userdir, save_sha)
        _mkdir(snapshots)
        sync_directory(lineage.path)
        with staged_userdir(userdir, snapshots / f'.stage-{save_sha}', save_sha) as stage:
            stage.rename(target)
        sync_directory(snapshots)
    return save_sha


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
        verified_checkpoint_snapshot(lineage, checkpoint)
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
    schema = state.get('schema') if isinstance(state, dict) else None
    if schema != PLAYER_WORKING_STATE:
        raise ValueError(f'Checkpoint uses {schema!r}. Resume requires {PLAYER_WORKING_STATE}. Start a fresh lineage.')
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
    except ConnectionRefusedError:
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


def recover_aborted_cli(package: Path, reason: str, *, root: Path = ROOT) -> dict:
    """Restore the parent checkpoint after a verified non-Pause post-actor failure."""
    package = _project_path(package, root / SESSIONS)
    profile, _ = _read_profile(package)
    lineage = _selected_lineage(package, profile, root)
    return lineage.recover_aborted_post_actor(package, reason=reason)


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
            verified_checkpoint_snapshot(lineage, checkpoint)
            return dict(action='already_advanced', checkpoint_sha256=head['checkpoint_sha256'])
        if terminal['outcome'] not in ADVANCE_ELIGIBLE_OUTCOMES or receipt is None:
            raise ValueError(f'Cannot advance from {terminal["outcome"]} terminal')
        driver = read_closeout_driver(run, receipt, expected_outcome=terminal['outcome'], verify_save=True)
        board_tip = checkpoint_board(lineage, run, profile['session'], driver)
        save_sha = checkpoint_userdir(lineage, run, target_userdir(profile['target']), receipt)
        head = lineage.advance_on_closeout(
            run, closeout_sha256=terminal_sha256, save_manifest_sha256=save_sha, board_tip=board_tip)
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
    aborted = commands.add_parser('recover-aborted', help='restore the clean parent of a non-Pause failed admission')
    aborted.add_argument('--package', type=Path, required=True)
    aborted.add_argument('--reason', required=True)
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
        elif args.command == 'recover-aborted':
            result = recover_aborted_cli(args.package, args.reason)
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
