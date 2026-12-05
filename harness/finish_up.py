"""Shared durable finish-up trigger sidecar (`finish-up-request/1`).

Neutral: standard library plus `harness.jsonio` only so the computer store,
spend broker, supervision, campaign CLI, and experiment overlay share one
atomic first-cause-wins implementation. Strictly independent of Emergency Pause.
"""
from __future__ import annotations

import math
import os
from pathlib import Path
import re
import secrets
import stat
import time
from typing import Any

from harness.jsonio import canonical, strict_loads

FINISH_UP_REQUEST = 'finish-up-request.json'
FINISH_UP_SCHEMA = 'finish-up-request/1'

CAUSE_DISK_PRESSURE = 'disk-pressure'
CAUSE_ENVELOPE_EXPIRY = 'envelope-expiring'
CAUSE_SPEND_RESERVE = 'spend-reserve-reached'
CAUSE_BROKER_CRASH = 'broker-crash'
CAUSE_OPERATOR = 'operator'
CAUSE_EXPERIMENT_POLICY = 'experiment-policy'

_HEX32_RE = re.compile(r'\A[0-9a-f]{32}\Z')
_CAUSE_RE = re.compile(r'\A[a-z0-9][a-z0-9_-]{0,63}\Z')
_FIELDS = frozenset({'schema', 'finish_up_id', 'session', 'cause', 'observed_at', 'hard_deadline', 'reason'})
_MAX_BYTES = 4096


def _positive_finite(value: object) -> bool:
    return type(value) in (int, float) and 0 < value < math.inf


def sync_directory(path: Path) -> None:
    """Flush directory entries to durable storage."""
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def validate_finish_up_request(value: object, session: str) -> dict[str, Any]:
    """Validate one `finish-up-request/1` JSON object bound to `session`."""
    if type(value) is not dict or set(value) != _FIELDS:
        raise ValueError('Invalid finish-up-request/1 fields')
    if value['schema'] != FINISH_UP_SCHEMA:
        raise ValueError(f"Expected schema {FINISH_UP_SCHEMA!r}")
    if not isinstance(value['finish_up_id'], str) or not _HEX32_RE.fullmatch(value['finish_up_id']):
        raise ValueError('Invalid finish_up_id')
    if not isinstance(session, str) or not _HEX32_RE.fullmatch(session):
        raise ValueError('Invalid session id')
    if value['session'] != session:
        raise ValueError('finish-up-request/1 session mismatch')
    cause = value['cause']
    if not isinstance(cause, str) or not _CAUSE_RE.fullmatch(cause):
        raise ValueError('Invalid finish-up cause')
    observed_at = value['observed_at']
    if not _positive_finite(observed_at):
        raise ValueError('Invalid finish-up observed_at')
    hard_deadline = value['hard_deadline']
    if hard_deadline is not None and (not _positive_finite(hard_deadline) or hard_deadline < observed_at):
        raise ValueError('Invalid finish-up hard_deadline')
    reason = value['reason']
    if reason is not None and (not isinstance(reason, str) or not reason.strip() or len(reason) > 200):
        raise ValueError('Invalid finish-up reason')
    return value


def read_finish_up_request(directory: Path, session: str) -> dict[str, Any] | None:
    """Read and validate `finish-up-request.json` if present; return None if absent."""
    path = Path(directory) / FINISH_UP_REQUEST
    if path.is_symlink():
        raise ValueError(f'{path}: symlink is not allowed')
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f'{path}: expected a regular file')
    if info.st_size > _MAX_BYTES:
        raise ValueError(f'{path}: exceeds byte limit')
    with path.open('rb') as stream:
        raw = stream.read(_MAX_BYTES + 1)
    if len(raw) > _MAX_BYTES:
        raise ValueError(f'{path}: exceeds byte limit')
    return validate_finish_up_request(strict_loads(raw, ValueError), session)


def finish_up_requested(directory: Path, session: str) -> bool:
    """Return True when a valid `finish-up-request/1` is present for `session`."""
    return read_finish_up_request(directory, session) is not None


def request_finish_up(
    directory: Path,
    session: str,
    cause: str,
    observed_at: float | None = None,
    hard_deadline: float | None = None,
    *,
    reason: str | None = None,
) -> str:
    """Atomically publish `finish-up-request/1` with first-cause-wins semantics.

    Writes and fsyncs a unique `O_EXCL` temp file in `directory`, links it to
    `finish-up-request.json` via `os.link` (so concurrent writers get `EEXIST`
    without truncating or overwriting the winner), fsyncs `directory` on win,
    and always unlinks the writer's temp file. Returns the winning `finish_up_id`.
    """
    target_dir = Path(directory)
    target = target_dir / FINISH_UP_REQUEST
    now = time.time() if observed_at is None else observed_at
    finish_up_id = secrets.token_hex(16)
    record: dict[str, Any] = {
        'schema': FINISH_UP_SCHEMA,
        'finish_up_id': finish_up_id,
        'session': session,
        'cause': cause,
        'observed_at': now,
        'hard_deadline': hard_deadline,
        'reason': reason,
    }
    validate_finish_up_request(record, session)
    data = (canonical(record, sort_keys=True) + '\n').encode('utf-8')

    tmp_path: Path | None = None
    for _ in range(8):
        candidate = target_dir / f'.{FINISH_UP_REQUEST}.{secrets.token_hex(8)}.tmp'
        try:
            fd = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            continue
        tmp_path = candidate
        break
    else:
        raise OSError('Could not allocate unique finish-up temporary file')

    won = False
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(tmp_path, target)
            won = True
        except FileExistsError:
            won = False
        if won:
            sync_directory(target_dir)
    finally:
        tmp_path.unlink(missing_ok=True)

    if won:
        return finish_up_id
    existing = read_finish_up_request(target_dir, session)
    if existing is None:
        raise ValueError(f'{target}: link raced with missing finish-up request')
    return existing['finish_up_id']
