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
from harness.evaluation.core.sources import MANIFEST_SCHEMA
from harness.jsonio import canonical, file_sha256, strict_loads

ROOT = Path(__file__).resolve().parents[1]
SESSIONS = Path('.runtime/computer-sessions')
STOP_REQUEST = 'operator-stop-request.json'
FINGERPRINT = 'userdir-fingerprint.json'
EXPECTED_FINGERPRINT = 'expected-userdir-fingerprint.json'
WORKING_STATE_PROVENANCE = 'working-state-provenance.json'
WORKING_STATE_PROVENANCE_SCHEMA = 'player-working-state-provenance/1'
RESUME_SCHEMA = 'campaign-resume-summary/2'
RESUME_SUMMARY = 'resume-summary.json'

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


def atomic_sidecar(path: Path, payload: dict | bytes, *, replace: bool = False) -> None:
    """Publish complete 0600 bytes. With no replacement, the link reserves the name exclusively."""
    data = payload if isinstance(payload, bytes) else (canonical(payload, sort_keys=True) + '\n').encode()
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f'.{path.name}.')
    temporary = Path(name)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
        if replace:
            temporary.replace(path)
        else:
            os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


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


def _closed_receipt(run: Path, session: str) -> dict:
    receipt = _object(run / 'receipt.json', 'campaign-receipt/7')
    if receipt.get('session') != session or not _positive_wall(receipt.get('ended_wall')):
        raise ValueError(f'{run}: receipt does not establish closure for {session}')
    return receipt


def _lineage_runs(predecessor: Path, manifest: dict, roots: tuple[Path, ...]) -> list[tuple[Path, dict]]:
    selected = manifest['labels']
    position = selected['admission']
    by_position = {position: (predecessor, manifest)}
    for root in roots:
        for path in sorted(root.rglob('manifest.json')):
            if path.parent == predecessor:
                continue
            try:
                candidate = _object(path)
            except (OSError, ValueError, RecursionError):
                # Evidence also contains curator and study manifests. Only abort when a
                # broken manifest is in a session root or has run-specific markers.
                if (path.parent.parent == root and root.name == 'computer-sessions'
                        or any(_present(path.parent / name) for name in ('watch-start.json', 'receipt.json', 'started.json'))):
                    raise
                continue
            if not str(candidate.get('schema', '')).startswith('campaign-run/'):
                continue
            labels = candidate.get('labels')
            if not isinstance(labels, dict) or (labels.get('world'), labels.get('lineage')) != (
                    selected['world'], selected['lineage']):
                continue
            if candidate.get('schema') != MANIFEST_SCHEMA:
                raise ValueError(f'{path}: obsolete campaign version cannot continue a live lineage')
            admission, session = labels.get('admission'), candidate.get('session')
            if type(admission) is not int or admission < 1 or not _hex(session, 32):
                raise ValueError(f'{path}: invalid lineage position or session')
            other = by_position.get(admission)
            if (other is not None and candidate == other[1]
                    and (root.name == 'evidence' or predecessor.is_relative_to(root.parent / 'evidence'))):
                continue  # The same frozen admission may also have a retained copy.
            if admission >= position or other is not None:
                raise ValueError(f'{predecessor}: latest lineage is ambiguous or superseded by {path.parent}')
            by_position[admission] = (path.parent, candidate)
    runs = [by_position[admission] for admission in sorted(by_position)]
    if len(runs) != position or len({item['session'] for _, item in runs}) != len(runs):
        raise ValueError(f'{predecessor}: prior lineage admissions are missing or reuse a session')
    return runs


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


def _clean_stop(run: Path, manifest: dict, receipt: dict) -> tuple[bool, list]:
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
    if not all(receipt.get(field) is True for field in (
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
    if (driver.get('schema') != 'player-driver/7' or driver.get('spend_complete') is not True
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


def _player_spend(run: Path, receipt: dict):
    from tools.campaign_package import EXACT, counted_usd, usd

    accounting, driver = receipt.get('accounting') or {}, receipt.get('driver') or {}
    if (accounting.get('spend_complete') is not True or driver.get('schema') != 'player-driver/7'
            or driver.get('spend_complete') is not True):
        raise ValueError(f'{run}: prior player spend is incomplete')
    reported = counted_usd(accounting.get('reported_usd'), f'{run}: reported_usd')
    bound = usd(accounting.get('unpriced_request_usd'), f'{run}: unpriced_request_usd')
    unpriced = accounting.get('unpriced_requests')
    if (type(unpriced) is not int or unpriced < 0 or (unpriced and not bound)
            or any(accounting.get(key) != driver.get(key)
                   for key in ('reported_usd', 'unpriced_requests', 'unpriced_request_usd'))):
        raise ValueError(f'{run}: incomplete or conflicting player spend counts')
    return EXACT.add(reported, EXACT.multiply(unpriced, bound))


def _proxy_spend(out: Path):
    from decimal import localcontext
    from tools.campaign_package import EXACT
    from tools.curator_host import live_runner

    if out.is_symlink() or not out.is_dir():
        raise ValueError(f'{out}: expected a retained curator sessions directory')
    for directory in sorted(out.iterdir()):
        if directory.is_symlink():
            raise ValueError(f'{directory}: symlink in curator sessions')
        if not directory.is_dir():
            continue
        for session in sorted(directory.iterdir()):
            if session.is_symlink():
                raise ValueError(f'{session}: symlink in curator sessions')
            if not session.is_dir():
                continue
            start = _object(session / 'proxy-start.json')
            live_runner._usd(start.get('cap_usd'), f'{session}: recorded session cap')
            close = session / 'proxy-close.json'
            if _present(close):
                closure = _object(close, 'curator-proxy-close/1')
                if 'receipt_error' not in closure:
                    raise ValueError(f'{close}: missing receipt_error')
                if closure['receipt_error'] is None:
                    for field in ('spent_snapshot_usd', 'pending_reserved_usd'):
                        live_runner._usd(closure.get(field), f'{close}: {field}', allow_zero=True)
    with localcontext(EXACT):
        return live_runner.counted_spend(out)


def _live_curator_spend(run: Path, session: str):
    from decimal import Decimal
    from tools.campaign_package import RUNNER_DIRECTORY

    runner = run / RUNNER_DIRECTORY
    if not _present(runner):
        return Decimal(0)
    if runner.is_symlink() or not runner.is_dir():
        raise ValueError(f'{runner}: invalid curator runner directory')
    status = _object(runner / 'status.json', 'curator-runner-status/2')
    if status.get('session') not in (run.name, session) or status.get('state') not in ('ended', 'stopped'):
        raise ValueError(f'{runner}: curator runner is not terminal for this admission')
    sessions = runner / 'sessions'
    return _proxy_spend(sessions) if _present(sessions) else Decimal(0)


def _grooming_spend(path: Path, admitted_runs: set[str]):
    from decimal import Decimal
    from tools.curator_host.groom import SCHEMA, SUMMARY

    summary_path = path / SUMMARY if path.is_dir() else path
    out = summary_path.parent
    summary = _object(summary_path, SCHEMA)
    if summary.get('run') not in admitted_runs:
        raise ValueError(f'{summary_path}: grooming run is outside the spend envelope')
    if (summary.get('status') == 'skipped' and summary.get('reason') == 'no-published-admission'
            and summary.get('cost_usd') == '0' and summary.get('summary') is None and not _present(out / 'boundary')):
        return Decimal(0)
    name = summary.get('summary')
    if summary.get('status') not in ('completed', 'failed') or not isinstance(name, str):
        raise ValueError(f'{summary_path}: grooming accounting is incomplete')
    session_summary = _project_path(out / name, out)
    if session_summary.name != 'summary.json' or len(session_summary.relative_to(out).parts) != 3:
        raise ValueError(f'{summary_path}: invalid grooming session summary path')
    _object(session_summary, 'curator-shadow/2')
    _object(session_summary.with_name('proxy-start.json'))
    return _proxy_spend(out)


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


def _discover_uncharged_grooming(runtime: Path, admission_names: set[str], seen: set[Path],
                                 runs: list[tuple[Path, dict]]) -> None:
    from tools.curator_host.groom import SCHEMA, SUMMARY

    if not runtime.is_dir():
        return
    evidence_root = runtime / 'evidence'
    skip = {'worktrees', 'Cataclysm.app', 'user', 'computer-builds', 'logs', 'knowledge', 'archive'}
    for dirpath, dirnames, filenames in os.walk(runtime, followlinks=False):
        current = Path(dirpath)
        if current == runtime:
            dirnames[:] = [name for name in dirnames if name not in skip and not (current / name).is_symlink()]
        else:
            dirnames[:] = [name for name in dirnames if not (current / name).is_symlink()]
        if SUMMARY not in filenames:
            continue
        if any(current.is_relative_to(run / 'curator-runner') for run, _ in runs):
            continue
        if current in seen or current.is_relative_to(evidence_root):
            continue
        summary_path = current / SUMMARY
        if summary_path.is_symlink():
            continue
        try:
            summary = _object(summary_path, SCHEMA)
        except (OSError, ValueError):
            continue
        if summary.get('run') in admission_names:
            raise ValueError(f'{summary_path}: uncharged grooming summary for an admission in this envelope; pass --grooming')


def _resume_budgets(args, runs: list[tuple[Path, dict]], prior_receipt: dict, predecessor: Path,
                    prior_runs: tuple[Path, ...], grooming: tuple[Path, ...], curator_cap,
                    *, runtime: Path | None = None) -> dict:
    from decimal import Decimal
    from tools.campaign_package import usd, usd_sum, usd_text

    totals = {key: [] for key in ('player', 'live_curator', 'grooming')}
    admission_detail = []
    for run, manifest in runs:
        session = manifest['session']
        receipt = prior_receipt if run == predecessor else _closed_receipt(run, session)
        player = _player_spend(run, receipt)
        curator = _live_curator_spend(run, session)
        totals['player'].append(player)
        totals['live_curator'].append(curator)
        admission_detail.append(dict(session=session, path=str(run), player_usd=usd_text(player),
                                     live_curator_usd=usd_text(curator)))
    grooming_detail = []
    admission_names = {run.name for run, _ in runs} | {run.name for run in prior_runs}
    seen = set()
    for path in grooming:
        directory = path if path.is_dir() else path.parent
        if directory in seen or any(directory.is_relative_to(run / 'curator-runner') for run, _ in runs):
            raise ValueError(f'{path}: overlapping or duplicate curator spend evidence')
        seen.add(directory)
        cost = _grooming_spend(path, admission_names)
        totals['grooming'].append(cost)
        grooming_detail.append(dict(path=str(path), exposure_usd=usd_text(cost)))
    if runtime is not None:
        _discover_uncharged_grooming(runtime, admission_names, seen, runs)

    spent = {lane: usd_sum(values) for lane, values in totals.items()}
    prior = usd_sum(spent.values())
    new_player = usd(args.spend_limit_usd, '--spend-limit-usd')
    cap = usd(args.envelope_cap_usd, '--envelope-cap-usd')
    exposure = usd_sum((prior, new_player, curator_cap))
    if new_player <= Decimal(0) or exposure > cap:
        raise ValueError(f'Envelope would reserve ${usd_text(exposure)} against cap ${usd_text(cap)}')
    if args.max_admissions is not None and len(runs) + 1 > args.max_admissions:
        raise ValueError('Envelope admission count would exceed --max-admissions')
    return dict(**{f'prior_{key}_usd': usd_text(value) for key, value in spent.items()},
                prior_total_usd=usd_text(prior), new_player_spend_limit_usd=usd_text(new_player),
                new_curator_cap_usd=usd_text(curator_cap), total_exposure_usd=usd_text(exposure),
                envelope_cap_usd=usd_text(cap), admission_count=len(runs) + 1, max_admissions=args.max_admissions,
                deadline_utc=args.deadline_utc, admissions=admission_detail, grooming=grooming_detail)


def check_envelope_deadline(value: str | None, *, wall_seconds: int = 0) -> None:
    """Verify an optional UTC deadline has not expired and fits the planned wall horizon."""
    from datetime import datetime, timedelta, timezone

    if value is not None:
        deadline = datetime.fromisoformat(value)
        if deadline.utcoffset() != timedelta(0):
            raise ValueError('--deadline-utc must be a timezone-aware UTC timestamp')
        now = datetime.now(timezone.utc)
        if now >= deadline:
            raise ValueError('Envelope deadline has expired')
        if wall_seconds > 0 and now + timedelta(seconds=wall_seconds) > deadline:
            raise ValueError('Planned wall_seconds exceeds the envelope deadline')


def _lock(path: Path, stack, *, create: bool = False) -> None:
    import fcntl

    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    if create:
        flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CREAT
    fd = os.open(path, flags, 0o600)
    stack.callback(os.close, fd)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        raise ValueError(f'{path}: expected a regular lock file')
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        raise ValueError(f'{path}: an active process holds the lock') from exc


def _write_package(out: Path, args, *, root: Path, predecessor: Path, profile: dict, fingerprint: dict,
                   repo, version: str, commit: str, summary: dict, ancestor_runs: list[Path],
                   config_bytes: bytes | None, receipt: dict) -> None:
    import subprocess
    from tools import campaign_package, knowledge_export, source_index

    labels = dict(profile['labels'], admission=profile['labels']['admission'] + 1)
    hashes = {}
    reflection = profile['reflection']
    for name in ('route.json', 'mcp-template.json', 'context.txt', 'prompt.txt', 'target.json'):
        data = _bytes(predecessor / name)
        if hashlib.sha256(data).hexdigest() != profile['files'][name]:
            raise ValueError(f'{predecessor / name}: frozen input differs from predecessor manifest')
        if name == 'route.json':
            route = strict_loads(data)
            if (route.get('schema') != campaign_package.HOST_SCHEMA or 'reflection' not in route
                    or route['reflection'] != reflection):
                raise ValueError('Predecessor route version or reflection differs from the package')
            bound = campaign_package.usd(route.get('unpriced_request_usd'), 'unpriced_request_usd')
            old_limit = campaign_package.usd(profile['spend_limit_usd'], 'predecessor spend_limit_usd')
            new_limit = campaign_package.usd(args.spend_limit_usd, '--spend-limit-usd')
            campaign_package.reflection_config(route['reflection'], limit=old_limit, bound=bound)
            campaign_package.reflection_config(reflection, limit=old_limit, bound=bound)
            if reflection is not None:
                cap = campaign_package.usd(reflection['spend_cap_usd'], 'reflection.spend_cap_usd')
                reserve = campaign_package.usd(profile['ending_reserve']['usd'], 'ending_reserve.usd')
                if campaign_package.usd_sum((cap, bound, reserve)) > new_limit:
                    reflection = None
            if route['spend_limit_usd'] != args.spend_limit_usd or route['reflection'] != reflection:
                route.update(spend_limit_usd=args.spend_limit_usd, reflection=reflection)
                data = (canonical(route) + '\n').encode()
        atomic_sidecar(out / name, data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    exports = knowledge_export.export(out, repo, version=version, world=labels['world'], lineage=labels['lineage'],
                                      context=profile['context'])
    if knowledge_export.tag_commit(repo.path, version) != commit or repo.published() != version:
        raise ValueError('Published knowledge changed during the pinned export')
    hashes['delivered-knowledge.json'] = exports['delivered-knowledge.json']
    hashes.update(source_index.write_package_continuity(
        out, root=root, world=labels['world'], lineage=labels['lineage'], before_admission=labels['admission'],
        extra_runs=ancestor_runs, prior_working_state=predecessor / 'working-state-final.json', require_retained_roots=True))
    if (hashes['working-state.json'] != summary['working_state_sha256']
            or _carried_working_state(predecessor, profile['session'], receipt) != summary['working_state_sha256']):
        raise ValueError('Carried working state changed during packaging')
    expected = out / EXPECTED_FINGERPRINT
    atomic_sidecar(expected, fingerprint)
    initial_files = dict(profile['initial_files'])
    for name in (EXPECTED_FINGERPRINT, 'curator-runner-config.json', RESUME_SUMMARY):
        initial_files.pop(str(predecessor / name), None)
    initial_files[str(expected)] = file_sha256(expected)
    if config_bytes is not None:
        config_path = out / 'curator-runner-config.json'
        atomic_sidecar(config_path, config_bytes)
        initial_files[str(config_path)] = file_sha256(config_path)
    summary_path = out / RESUME_SUMMARY
    atomic_sidecar(summary_path, summary)
    initial_files[str(summary_path)] = file_sha256(summary_path)
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    successor = dict(profile, session=summary['session'], source_commit=head, labels=labels, files=hashes,
                     private_files={name: exports[f'private/{name}'] for name in ('knowledge-full.json', 'units.json')},
                     initial_files=initial_files, player_store=str(out / 'player.sqlite3'),
                     spend_limit_usd=args.spend_limit_usd, reflection=reflection, live_knowledge_updates=(
                         config_bytes is not None and profile['live_knowledge_updates']))
    for field in ('wall_seconds', 'host_seconds', 'total_host_seconds'):
        override = getattr(args, field)
        if override is not None:
            successor[field] = override
    atomic_sidecar(out / 'manifest.json', successor)
    campaign_package.preflight(out)


def build_resume(args, *, root: Path = ROOT, search_roots: tuple[Path, ...] | None = None) -> dict:
    """Verify one clean predecessor and its full spend envelope before creating a package."""
    from contextlib import ExitStack
    from decimal import Decimal
    import shutil
    import uuid
    from harness.curator.gate import published_history
    from harness.curator.knowledge import Repository
    from harness.player.source_index import SourceIndex
    from harness.prepared_app import game_lock_path
    from harness.trace.stores import CURATOR_READ_LOCK
    from tools import knowledge_export
    from tools.curator_host import live_runner

    runtime = root / '.runtime'
    if args.persistence_mode not in ('native-exit-zero', 'save-to-title'):
        raise ValueError('Select an approved persistence mode')
    predecessor = _project_path(args.run, runtime)
    out = _project_path(args.out, root / SESSIONS)
    if not predecessor.is_relative_to(root / SESSIONS) and not predecessor.is_relative_to(runtime / 'evidence'):
        raise ValueError('Select a predecessor under computer-sessions or retained evidence')
    if _present(out) or out.is_relative_to(predecessor):
        raise ValueError(f'{out}: Resume needs a fresh directory outside the predecessor')
    profile = _object(predecessor / 'manifest.json', MANIFEST_SCHEMA)
    session = profile.get('session')
    labels = profile['labels']
    if (not _hex(session, 32) or not labels.get('world') or not labels.get('lineage')
            or type(labels.get('admission')) is not int or labels['admission'] < 1):
        raise ValueError(f'{predecessor}: Resume requires a labelled lineage admission')
    lock_path = game_lock_path(runtime)
    if Path(profile['shared_lock']) != lock_path or lock_path != lock_path.resolve():
        raise ValueError('Predecessor does not use the canonical preparation lock')
    knowledge_root = _project_path(args.knowledge_root, runtime / 'knowledge')
    repo = Repository(knowledge_root, live_runner.shadow.GAME)
    if repo.path != repo.path.resolve() or repo.state != repo.state.resolve() or not (repo.path / '.git').is_dir():
        raise ValueError('Resume requires an existing published knowledge repository')
    curator_cap = Decimal(0)
    config_bytes = None
    if args.curator_config is not None:
        config_bytes = _bytes(args.curator_config)
        config = live_runner.read_config(args.curator_config, runtime)
        if config['knowledge_root'] != knowledge_root or config_bytes != _bytes(args.curator_config):
            raise ValueError('Curator configuration changed or targets a different knowledge repository')
        curator_cap = config['cap']
    if args.curator_cap_usd is not None:
        from tools.campaign_package import usd
        if usd(args.curator_cap_usd, '--curator-cap-usd') != curator_cap:
            raise ValueError('--curator-cap-usd must match the supplied configuration or be zero without one')

    planned_wall = args.wall_seconds if args.wall_seconds is not None else profile['wall_seconds']
    with ExitStack() as locks:
        check_envelope_deadline(args.deadline_utc, wall_seconds=planned_wall)
        _lock(lock_path, locks)
        roots = search_roots if search_roots is not None else (root / SESSIONS, runtime / 'evidence')
        lineage = _lineage_runs(predecessor, profile, roots)
        runs = {item['session']: (run, item) for run, item in lineage}
        prior_runs = tuple(_project_path(path, runtime) for path in args.prior_runs)
        for path in prior_runs:
            prior = _object(path / 'manifest.json')
            identity = prior.get('session')
            if not _hex(identity, 32) or not str(prior.get('schema', '')).startswith('campaign-run/'):
                raise ValueError(f'{path}: invalid explicit prior run')
            if identity in runs and runs[identity][1] != prior:
                raise ValueError(f'{path}: conflicting manifest for prior session {identity}')
            if identity not in runs:
                runs[identity] = (path, prior)

        # The supervisor's cleanup and terminal runner state cover its process.
        # Existing read locks and the knowledge writer lock also close concurrent
        # reads and grooming while the package and pin are verified.
        for run, _ in runs.values():
            read_lock = run / CURATOR_READ_LOCK
            if _present(read_lock):
                _lock(read_lock, locks)
        repo.state.mkdir(exist_ok=True)
        _lock(repo.state / 'lock', locks, create=True)
        receipt = _closed_receipt(predecessor, session)
        normal_exit, operations = _clean_stop(predecessor, profile, receipt)
        if args.persistence_mode == 'native-exit-zero' and not normal_exit:
            raise ValueError('Resume requires normal native exit zero or an explicit save-to-title declaration')
        userdir = prepared_userdir(profile)
        fingerprint = verify_userdir_fingerprint(predecessor / FINGERPRINT, userdir, root=root,
                                                 session=session, receipt_sha256=file_sha256(predecessor / 'receipt.json'))
        if fingerprint['file_count'] == 0 or fingerprint['total_bytes'] == 0:
            raise ValueError('Resume requires nonempty checkpoint bytes')
        if args.persistence_mode == 'save-to-title':
            prior_expected = predecessor / EXPECTED_FINGERPRINT
            if prior_expected.is_file() and not prior_expected.is_symlink():
                prior_fp = _object(prior_expected, _FINGERPRINT_SCHEMA)
                if prior_fp.get('entries_sha256') == fingerprint['entries_sha256']:
                    raise ValueError('save-to-title refused: userdir fingerprint is unchanged from predecessor launch')
        working_state_sha256 = _carried_working_state(predecessor, session, receipt)
        source_path = predecessor / 'source-index.json'
        if source_path.is_symlink() or file_sha256(source_path) != profile['files']['source-index.json']:
            raise ValueError('Predecessor source index differs from its frozen package')
        inherited = SourceIndex.from_file(source_path, root_dir=root, expected_world=labels['world'],
                                          expected_lineage=labels['lineage'], check_labels=True)
        lineage_positions = {item['session']: item['labels']['admission'] for _, item in lineage}
        for entry in inherited.roots.values():
            if (entry['provenance'] not in ('closed-session', 'sealed-evidence')
                    or lineage_positions.get(entry['session_id']) != entry['admission']):
                raise ValueError(f"Required ancestor root unavailable: {entry['path']}")

        spending = _resume_budgets(args, list(runs.values()), receipt, predecessor, prior_runs,
                                   tuple(_project_path(path, runtime) for path in args.grooming), curator_cap,
                                   runtime=runtime)
        version = repo.published()
        snapshots, _, _, _ = published_history(repo)
        snapshot = snapshots[version]
        commit = knowledge_export.tag_commit(repo.path, version)
        gap = _tail_gap(predecessor, session, operations, strict_loads(snapshot.get('coverage.json', b'null')),
                        strict_loads(snapshot['provenance.json']))
        summary = dict(schema=RESUME_SCHEMA, session=uuid.uuid4().hex, predecessor_session=session,
                       world=labels['world'], lineage=labels['lineage'], predecessor_admission=labels['admission'],
                       admission=labels['admission'] + 1, persistence_mode=args.persistence_mode,
                       knowledge=dict(version=version, commit=commit, **gap), working_state_sha256=working_state_sha256, spend=spending)
        # Reserve the public name. Publish the manifest only after assembling the
        # frozen inputs and remove this builder's directory on preflight refusal.
        out.mkdir(mode=0o700, parents=True)
        try:
            _write_package(out, args, root=root, predecessor=predecessor, profile=profile, fingerprint=fingerprint,
                           repo=repo, version=version, commit=commit, summary=summary,
                           ancestor_runs=[run for run, _ in lineage], config_bytes=config_bytes, receipt=receipt)
            check_envelope_deadline(args.deadline_utc, wall_seconds=planned_wall)
        except BaseException:
            shutil.rmtree(out)
            raise
    return summary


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
    resume = commands.add_parser('resume', help='build and preflight a fresh admission offline')
    resume.add_argument('--run', type=Path, required=True, help='latest clean predecessor')
    resume.add_argument('--out', type=Path, required=True, help='fresh runtime computer-sessions directory')
    resume.add_argument('--persistence-mode', choices=('native-exit-zero', 'save-to-title'), default='native-exit-zero')
    resume.add_argument('--knowledge-root', type=Path, required=True)
    resume.add_argument('--curator-config', type=Path)
    resume.add_argument('--curator-cap-usd', help='optional check against the supplied config cap')
    resume.add_argument('--prior-runs', type=Path, nargs='+', action='extend', default=[],
                        help='additional admissions charged to the same envelope')
    resume.add_argument('--grooming', type=Path, action='append', default=[], help='grooming output or summary to charge')
    resume.add_argument('--envelope-cap-usd', required=True)
    resume.add_argument('--spend-limit-usd', '--new-player-spend-limit-usd', required=True, dest='spend_limit_usd')
    resume.add_argument('--max-admissions', type=int)
    resume.add_argument('--deadline-utc')
    for field in ('wall-seconds', 'host-seconds', 'total-host-seconds'):
        resume.add_argument(f'--{field}', type=int)
    args = parser.parse_args(argv)
    try:
        result = request_stop(args.run, args.reason) if args.command == 'request-stop' else build_resume(args)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError,
            RecursionError, sqlite3.Error, subprocess.SubprocessError, EvaluationError) as exc:
        parser.exit(1, f'campaign_resume: {exc}\n')
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
