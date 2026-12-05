"""Request orderly finish-up and verify the checkpoint for a successor launch."""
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

from harness.computer.protocol import START_SCHEMA
from harness.finish_up import (
    CAUSE_OPERATOR, FINISH_UP_REQUEST as FINISH_UP_REQUEST, FINISH_UP_SCHEMA as FINISH_UP_SCHEMA,
    finish_up_requested as finish_up_requested, read_finish_up_request, request_finish_up,
    sync_directory as sync_directory,
)
from harness.watch_terminal import (
    ADVANCE_ELIGIBLE_OUTCOMES, PAUSE_REQUESTED_FILE, RECEIPT_FILE, WATCH_TERMINAL_FILE,
    read_watch_start, verify_watch_terminal_on_disk,
)
from harness.jsonio import canonical, file_sha256, strict_loads

ROOT = Path(__file__).resolve().parents[1]
SESSIONS = Path('.runtime/computer-sessions')
MANIFEST_SCHEMA = 'campaign-run/17'
FINGERPRINT = 'userdir-fingerprint.json'
EXPECTED_FINGERPRINT = 'expected-userdir-fingerprint.json'
WORKING_STATE_PROVENANCE = 'working-state-provenance.json'
WORKING_STATE_PROVENANCE_SCHEMA = 'player-working-state-provenance/1'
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



def request_finish_up_cli(
    run: Path, reason: str = 'Operator requested finish-up', *, root: Path = ROOT,
) -> dict:
    run = _project_path(run, root / SESSIONS)
    manifest = _object(run / 'manifest.json', MANIFEST_SCHEMA)
    session = manifest.get('session')
    started = _object(run / 'started.json', START_SCHEMA)
    if not _hex(session, 32) or started.get('session') != session:
        raise ValueError(f'{run}: invalid or mismatched session')
    if any(_present(run / name) for name in (RECEIPT_FILE, WATCH_TERMINAL_FILE, PAUSE_REQUESTED_FILE)):
        raise ValueError(f'{run}: session has already ended or Emergency Pause was requested')
    finish_up_id = request_finish_up(run, session, CAUSE_OPERATOR, reason=reason)
    request = read_finish_up_request(run, session)
    if request is None or request['finish_up_id'] != finish_up_id:
        raise ValueError(f'{run}: published finish-up request is unavailable')
    return request


request_stop = request_finish_up_cli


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
        terminal, _ = verify_watch_terminal_on_disk(run, **binding)
        if terminal['outcome'] == 'paused':
            raise ValueError('Emergency Pause permanently fenced this session (paused)')
        if terminal['outcome'] not in ADVANCE_ELIGIBLE_OUTCOMES:
            raise ValueError(f'Cannot resume from {terminal["outcome"]} terminal')
        read_watch_start(run, **binding)
        if claim is not None:
            raise ValueError('Lineage already has a launch claim')
        checkpoint = head['checkpoint']
        if (checkpoint is None or checkpoint['session'] != profile['session']
                or checkpoint['parent_checkpoint_sha256'] != profile['lineage']['parent_checkpoint_sha256']
                or head['config_sha256'] != profile['lineage']['config_sha256']):
            raise ValueError('Verified predecessor does not match the current checkpoint')
        return dict(key=lineage.key, config_sha256=head['config_sha256'],
                    parent_checkpoint_sha256=head['checkpoint_sha256'], claim_id=uuid4().hex)


def abandon(package: Path, *, root: Path = ROOT) -> dict:
    """Release only a launch with a verified zero-actor terminal."""
    package = _project_path(package, root / SESSIONS)
    profile, _ = _read_profile(package)
    lineage = _selected_lineage(package, profile, root)
    with lineage.game_locked():
        return lineage.abandon_pre_actor(package)


def main(argv=None) -> int:
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    stop = commands.add_parser('request-finish-up', aliases=['request_finish_up'],
                               help='request bounded finish-up in an active session')
    stop.add_argument('--run', type=Path, required=True)
    stop.add_argument('--reason', default='Operator requested finish-up')
    release = commands.add_parser('abandon', help='release a verified zero-actor launch claim')
    release.add_argument('--package', type=Path, required=True)
    resume = commands.add_parser('resume', help='verify the predecessor and print the successor lineage binding')
    resume.add_argument('--run', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command in ('request-finish-up', 'request_finish_up'):
            result = request_finish_up_cli(args.run, args.reason)
        elif args.command == 'abandon':
            result = abandon(args.package)
        else:
            result = prepare_resume(args.run)
    except (OSError, ValueError, RecursionError) as exc:
        parser.exit(1, f'campaign_resume: {exc}\n')
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
