"""Shared validators for `campaign-watch-start/5`, `campaign-watch-terminal/5`,
`operational-notes-head/1`, and strict integer sighting order.

Neutral: standard library plus `harness.jsonio` and `harness.finish_up` only, so
supervision, lineage, resume, evaluation, trace, curator, and Sleep all share one
authoritative contract implementation without violating Import Linter boundaries.
"""
from __future__ import annotations

import math
import os
from pathlib import Path
import re
import secrets
import stat
from typing import Any

from harness.finish_up import sync_directory
from harness.contracts import CAMPAIGN_RECEIPT as RECEIPT_SCHEMA, PLAYER_DRIVER as DRIVER_SCHEMA
from harness.jsonio import canonical, file_sha256, strict_loads

WATCH_START_FILE = 'watch-start.json'
WATCH_TERMINAL_FILE = 'watch-terminal.json'
PAUSE_REQUESTED_FILE = 'pause-requested.json'
RECEIPT_FILE = 'receipt.json'

WATCH_START_SCHEMA = 'campaign-watch-start/5'
WATCH_TERMINAL_SCHEMA = 'campaign-watch-terminal/5'
OPERATIONAL_NOTES_HEAD_SCHEMA = 'operational-notes-head/1'

WATCH_START_FIELDS = frozenset({
    'schema', 'session', 'claim_id', 'manifest_sha256', 'viewer_port', 'source_commit',
})
WATCH_TERMINAL_FIELDS = frozenset({
    'schema', 'session', 'claim_id', 'manifest_sha256', 'outcome', 'ended_at',
    'receipt_sha256', 'receipt_ref', 'pause_requested', 'reason',
})
WATCH_TERMINAL_OUTCOMES = frozenset({
    'completed', 'orderly_stop', 'failed_pre_actor', 'failed_post_actor', 'paused', 'cancelled_starting',
})
ADVANCE_ELIGIBLE_OUTCOMES = frozenset({'completed', 'orderly_stop'})

OPERATIONAL_NOTES_HEAD_FIELDS = frozenset({
    'schema', 'lineage_key', 'session_id', 'claim_id', 'parent_checkpoint_sha256',
    'notes_sha256', 'notes_cursor', 'pinned_inputs_sha256',
})

MAX_SAFE_INT = (1 << 53) - 1

_HEX32_RE = re.compile(r'\A[0-9a-f]{32}\Z')
_HEX64_RE = re.compile(r'\A[0-9a-f]{64}\Z')
_COMMIT_RE = re.compile(r'\A[0-9a-f]{7,40}\Z')
_ACTOR_ID_RE = re.compile(r'\Aactor-([1-9][0-9]*)\Z')
_LINEAGE_KEY_RE = re.compile(r'\A[a-z0-9][a-z0-9._-]{0,63}\Z')
_MAX_ARTIFACT_BYTES = 262_144


def is_hex32(value: object) -> bool:
    return isinstance(value, str) and _HEX32_RE.fullmatch(value) is not None


def is_hex64(value: object) -> bool:
    return isinstance(value, str) and _HEX64_RE.fullmatch(value) is not None


def actor_id_ordinal(actor_id: object, *, error: type[Exception] = ValueError) -> int:
    """Parse canonical `actor-<N>` (`N >= 1`, no leading zeros) into positive int `N`."""
    if not isinstance(actor_id, str):
        raise error(f'Invalid actor id: {actor_id!r}')
    match = _ACTOR_ID_RE.fullmatch(actor_id)
    if match is None:
        raise error(f'Actor id must match actor-<N> without leading zeros: {actor_id!r}')
    ordinal = int(match.group(1))
    if ordinal > MAX_SAFE_INT:
        raise error(f'Actor ordinal exceeds safe integer bound: {ordinal}')
    return ordinal


def validate_sighting_order(value: object, *, error: type[Exception] = ValueError) -> list[int]:
    """Validate strict integer `[session_ordinal, actor_ordinal, op_seq]` in `[1, 2**53 - 1]`."""
    if type(value) is not list or len(value) != 3:
        raise error(f'Sighting order must be a 3-element integer list, got {value!r}')
    for component in value:
        if type(component) is not int or not (1 <= component <= MAX_SAFE_INT):
            raise error(f'Sighting order component must be strict int in [1, {MAX_SAFE_INT}], got {component!r}')
    return list(value)


def _positive_finite(value: object) -> bool:
    return type(value) in (int, float) and 0 < value < math.inf


def _read_regular_json(path: Path, *, limit: int = _MAX_ARTIFACT_BYTES) -> dict[str, Any]:
    if path.is_symlink():
        raise ValueError(f'{path}: symlink is not allowed')
    info = path.stat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f'{path}: expected a regular file')
    if info.st_size > limit:
        raise ValueError(f'{path}: exceeds byte limit')
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f'{path}: exceeds byte limit')
    value = strict_loads(raw, ValueError)
    if type(value) is not dict:
        raise ValueError(f'{path}: expected a JSON object')
    return value


def _present(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def list_actor_dirs(run_dir: Path) -> list[str]:
    """Return numerically sorted canonical `actor-<N>` directories under `run_dir / 'actors'`."""
    actors_root = Path(run_dir) / 'actors'
    if not actors_root.exists():
        return []
    if actors_root.is_symlink() or not actors_root.is_dir():
        raise ValueError(f'{actors_root}: invalid actors directory')
    entries: list[tuple[int, str]] = []
    for child in actors_root.iterdir():
        if child.is_symlink() or not child.is_dir():
            raise ValueError(f'{child}: unexpected non-directory entry in actors/')
        entries.append((actor_id_ordinal(child.name), child.name))
    entries.sort(key=lambda item: item[0])
    return [name for _, name in entries]


def validate_watch_start(
    value: object,
    *,
    expected_session: str | None = None,
    expected_claim_id: str | None = None,
    expected_manifest_sha256: str | None = None,
) -> dict[str, Any]:
    """Validate one `campaign-watch-start/5` object."""
    if type(value) is not dict or set(value) != WATCH_START_FIELDS:
        raise ValueError('Invalid campaign-watch-start/5 fields')
    if value['schema'] != WATCH_START_SCHEMA:
        raise ValueError(f'Expected {WATCH_START_SCHEMA!r}')
    if not is_hex32(value['session']):
        raise ValueError('Invalid watch-start session')
    if not is_hex32(value['claim_id']):
        raise ValueError('Invalid watch-start claim_id')
    if not is_hex64(value['manifest_sha256']):
        raise ValueError('Invalid watch-start manifest_sha256')
    port = value['viewer_port']
    if port is not None and (type(port) is not int or not (1 <= port <= 65535)):
        raise ValueError('Invalid watch-start viewer_port')
    commit = value['source_commit']
    if not isinstance(commit, str) or _COMMIT_RE.fullmatch(commit) is None:
        raise ValueError('Invalid watch-start source_commit')
    if expected_session is not None and value['session'] != expected_session:
        raise ValueError('watch-start session mismatch')
    if expected_claim_id is not None and value['claim_id'] != expected_claim_id:
        raise ValueError('watch-start claim_id mismatch')
    if expected_manifest_sha256 is not None and value['manifest_sha256'] != expected_manifest_sha256:
        raise ValueError('watch-start manifest_sha256 mismatch')
    return value


def write_watch_start_atomic(run_dir: Path, payload: dict[str, Any]) -> Path:
    """Atomically publish `watch-start.json` via temp + fsync + os.replace + dir fsync."""
    validate_watch_start(payload)
    target_dir = Path(run_dir)
    target = target_dir / WATCH_START_FILE
    data = (canonical(payload, sort_keys=True) + '\n').encode('utf-8')
    tmp_path = target_dir / f'.{WATCH_START_FILE}.{secrets.token_hex(8)}.tmp'
    fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_path, target)
        sync_directory(target_dir)
    finally:
        tmp_path.unlink(missing_ok=True)
    return target


def read_watch_start(
    run_dir: Path,
    *,
    expected_session: str | None = None,
    expected_claim_id: str | None = None,
    expected_manifest_sha256: str | None = None,
) -> dict[str, Any]:
    """Read and validate `watch-start.json` from `run_dir`."""
    data = _read_regular_json(Path(run_dir) / WATCH_START_FILE, limit=8192)
    return validate_watch_start(
        data,
        expected_session=expected_session,
        expected_claim_id=expected_claim_id,
        expected_manifest_sha256=expected_manifest_sha256,
    )


def validate_watch_terminal(
    value: object,
    *,
    expected_session: str | None = None,
    expected_claim_id: str | None = None,
    expected_manifest_sha256: str | None = None,
) -> dict[str, Any]:
    """Validate closed `campaign-watch-terminal/5` structural fields and invariants."""
    if type(value) is not dict or set(value) != WATCH_TERMINAL_FIELDS:
        raise ValueError('Invalid campaign-watch-terminal/5 fields')
    if value['schema'] != WATCH_TERMINAL_SCHEMA:
        raise ValueError(f'Expected {WATCH_TERMINAL_SCHEMA!r}')
    if not is_hex32(value['session']):
        raise ValueError('Invalid watch-terminal session')
    if not is_hex32(value['claim_id']):
        raise ValueError('Invalid watch-terminal claim_id')
    if not is_hex64(value['manifest_sha256']):
        raise ValueError('Invalid watch-terminal manifest_sha256')
    outcome = value['outcome']
    if outcome not in WATCH_TERMINAL_OUTCOMES:
        raise ValueError(f'Invalid watch-terminal outcome: {outcome!r}')
    if not _positive_finite(value['ended_at']):
        raise ValueError('Invalid watch-terminal ended_at')
    pause_requested = value['pause_requested']
    if type(pause_requested) is not bool:
        raise ValueError('Invalid watch-terminal pause_requested')
    if outcome == 'paused':
        if not pause_requested:
            raise ValueError('paused watch-terminal requires pause_requested=True')
    elif pause_requested:
        raise ValueError(f'Non-Pause outcome {outcome!r} requires pause_requested=False')
    reason = value['reason']
    if reason is not None and (not isinstance(reason, str) or not reason.strip() or len(reason) > 600):
        raise ValueError('Invalid watch-terminal reason')

    receipt_sha = value['receipt_sha256']
    receipt_ref = value['receipt_ref']
    if (receipt_sha is None) != (receipt_ref is None):
        raise ValueError('receipt_sha256 and receipt_ref must be strictly paired (both null or both non-null)')
    if receipt_sha is not None:
        if not is_hex64(receipt_sha):
            raise ValueError('Invalid watch-terminal receipt_sha256')
        if receipt_ref != RECEIPT_FILE:
            raise ValueError(f'watch-terminal receipt_ref must be {RECEIPT_FILE!r}')

    if outcome in ADVANCE_ELIGIBLE_OUTCOMES and receipt_sha is None:
        raise ValueError(f'Outcome {outcome!r} requires a verified receipt binding')
    if outcome == 'cancelled_starting' and receipt_sha is not None:
        raise ValueError('cancelled_starting must not reference a receipt')

    if expected_session is not None and value['session'] != expected_session:
        raise ValueError('watch-terminal session mismatch')
    if expected_claim_id is not None and value['claim_id'] != expected_claim_id:
        raise ValueError('watch-terminal claim_id mismatch')
    if expected_manifest_sha256 is not None and value['manifest_sha256'] != expected_manifest_sha256:
        raise ValueError('watch-terminal manifest_sha256 mismatch')
    return value


def _verify_bound_receipt(
    run_dir: Path,
    terminal: dict[str, Any],
    *,
    require_zero_actors: bool = False,
) -> dict[str, Any] | None:
    receipt_path = run_dir / RECEIPT_FILE
    receipt_present = _present(receipt_path)
    receipt_sha = terminal['receipt_sha256']
    outcome = terminal['outcome']

    if receipt_sha is None:
        if receipt_present and outcome in ('paused', 'failed_post_actor', 'failed_pre_actor', 'cancelled_starting'):
            raise ValueError(f'{outcome} with null receipt is invalid while receipt.json exists')
        return None

    if not receipt_present:
        raise ValueError('watch-terminal references receipt.json but file is missing')
    actual_sha = file_sha256(receipt_path)
    if actual_sha != receipt_sha:
        raise ValueError('watch-terminal receipt_sha256 does not match receipt.json')
    receipt = _read_regular_json(receipt_path)
    if receipt.get('schema') != RECEIPT_SCHEMA:
        raise ValueError(f'Expected {RECEIPT_SCHEMA!r} in receipt.json')
    if receipt.get('session') != terminal['session']:
        raise ValueError('receipt.json session does not match watch-terminal')
    if receipt.get('manifest_sha256') != terminal['manifest_sha256']:
        raise ValueError('receipt.json manifest_sha256 does not match watch-terminal')
    if require_zero_actors:
        driver_ref = receipt.get('driver_ref')
        if isinstance(driver_ref, dict) and driver_ref.get('actor_count', 0) != 0:
            raise ValueError('failed_pre_actor receipt must report zero actors')
    return receipt


def verify_watch_terminal_on_disk(
    run_dir: Path,
    *,
    expected_session: str | None = None,
    expected_claim_id: str | None = None,
    expected_manifest_sha256: str | None = None,
    fsync_dir: bool = True,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Crash-durable verification of `watch-terminal.json` against `run_dir`.

    Flushes `run_dir` via `sync_directory` first when `fsync_dir=True` so a
    rename that survived crash before publisher directory fsync is made durable
    before trusting the terminal outcome. Returns `(terminal, receipt_or_none)`.
    """
    target_dir = Path(run_dir)
    if fsync_dir:
        sync_directory(target_dir)
    terminal = validate_watch_terminal(
        _read_regular_json(target_dir / WATCH_TERMINAL_FILE, limit=16384),
        expected_session=expected_session,
        expected_claim_id=expected_claim_id,
        expected_manifest_sha256=expected_manifest_sha256,
    )
    outcome = terminal['outcome']
    pause_marker = target_dir / PAUSE_REQUESTED_FILE
    if outcome != 'paused' and _present(pause_marker):
        raise ValueError(f'Non-Pause watch-terminal {outcome!r} is invalid while {PAUSE_REQUESTED_FILE} exists')

    manifest_path = target_dir / 'manifest.json'
    if _present(manifest_path) and file_sha256(manifest_path) != terminal['manifest_sha256']:
        raise ValueError('watch-terminal manifest_sha256 does not match manifest.json')

    actors = list_actor_dirs(target_dir)
    if outcome in ('failed_pre_actor', 'cancelled_starting') and actors:
        raise ValueError(f'{outcome} is invalid when actor directories exist: {actors}')
    if outcome == 'cancelled_starting' and _present(target_dir / 'session.sqlite3'):
        raise ValueError('cancelled_starting is invalid when session.sqlite3 exists')

    receipt = _verify_bound_receipt(
        target_dir,
        terminal,
        require_zero_actors=(outcome == 'failed_pre_actor'),
    )
    return terminal, receipt


def validate_operational_notes_head(value: object) -> dict[str, Any]:
    """Validate one `operational-notes-head/1` active-lineage pointer."""
    if type(value) is not dict or set(value) != OPERATIONAL_NOTES_HEAD_FIELDS:
        raise ValueError('Invalid operational-notes-head/1 fields')
    if value['schema'] != OPERATIONAL_NOTES_HEAD_SCHEMA:
        raise ValueError(f'Expected {OPERATIONAL_NOTES_HEAD_SCHEMA!r}')
    if not isinstance(value['lineage_key'], str) or _LINEAGE_KEY_RE.fullmatch(value['lineage_key']) is None:
        raise ValueError('Invalid operational-notes-head lineage_key')
    if not is_hex32(value['session_id']):
        raise ValueError('Invalid operational-notes-head session_id')
    if not is_hex32(value['claim_id']):
        raise ValueError('Invalid operational-notes-head claim_id')
    parent_sha = value['parent_checkpoint_sha256']
    if parent_sha is not None and not is_hex64(parent_sha):
        raise ValueError('Invalid operational-notes-head parent_checkpoint_sha256')
    if not is_hex64(value['notes_sha256']):
        raise ValueError('Invalid operational-notes-head notes_sha256')
    cursor = value['notes_cursor']
    if type(cursor) is not int or not (0 <= cursor <= MAX_SAFE_INT):
        raise ValueError('Invalid operational-notes-head notes_cursor')
    if not is_hex64(value['pinned_inputs_sha256']):
        raise ValueError('Invalid operational-notes-head pinned_inputs_sha256')
    return value
