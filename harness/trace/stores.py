"""Open sealed SQLite evidence without writing beside it (#452)."""
from __future__ import annotations

from contextlib import closing, contextmanager
import json
from math import isfinite
import os
from pathlib import Path
import sqlite3
from typing import Any

from harness.contracts import COMPUTER_SESSION as STORE_SCHEMA
from harness.jsonio import strict_loads
from harness.watch_terminal import MAX_SAFE_INT, actor_id_ordinal


# The read admission between a bounded reader and the custodian's close (#837, #850, #1191), all in
# the live run directory beside `session.sqlite3`. The lock exists only when a reader is configured;
# the custodian writes the marker in close-out and waits at most the hold bound for an exclusive
# lock, and a reader's whole hold of the shared lock fits that bound.
STORE_READ_LOCK = 'store-read.lock'
STORE_CLOSING_MARKER = 'store-closing.json'
STORE_USER_VERSION = 3
# The curator stages only projection inputs. This store carries no custody or paging state.
STAGED_SCHEMA = 'curator-window-store/1'
STAGED_USER_VERSION = 1
READ_HOLD_BOUND_SECONDS = 2.0
DRAIN_REQUEST = 'drain-request.json'
DRAIN_REQUEST_SCHEMA = 'curator-drain-request/2'
DRAIN_FIELDS = frozenset(('schema', 'session', 'settled_through', 'last_operation', 'drain_deadline_wall'))
LAST_OPERATION_FIELDS = frozenset(('actor_id', 'op_seq', 'operation'))
PLANNED_OUTCOMES = frozenset(('player_task_complete_unassessed', 'player_cannot_continue_unassessed',
                              'player_external_stop_complete_unassessed'))
#: Why an operation the custodian never finalized has no settled delivery or observation.
CUSTODY_ENDED_REASON = 'Custodian ended before the operation was finalized'


def durable_progress(kind: str, actions: object, intents: list[tuple[str, int | None, dict | None]]
                     ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """The delivery and observation facts an operation's durable native rows establish by themselves.

    `intents` are `(request_kind, action_index, receipt or None)`. Every native request is durable
    before any byte is published, so an action with no intent was never attempted; an intent with no
    receipt is unresolved. A wait counts as delivered only when a later request proves it elapsed.
    Read-only: this never fabricates a receipt or changes the stored final record."""
    if kind not in ('input', 'observe'):
        return None, None
    delivery = None
    if kind == 'input':
        actions = actions if isinstance(actions, list) else []
        inputs = {index: receipt for request, index, receipt in intents if request == 'input'}
        later = max([index for index in inputs] + ([len(actions)] if any(
            request == 'observe' for request, _, _ in intents) else []), default=-1)
        delivered, remaining, reason = 0, 'none', None
        for index, action in enumerate(actions):
            if isinstance(action, dict) and action.get('type') == 'wait':
                if index < later:
                    delivered += 1
                    continue
                remaining, reason = 'not_attempted', CUSTODY_ENDED_REASON
                break
            if index not in inputs:
                remaining, reason = 'not_attempted', CUSTODY_ENDED_REASON
                break
            receipt = inputs[index]
            if receipt is None:
                remaining, reason = 'unresolved', CUSTODY_ENDED_REASON
                break
            if receipt.get('disposition') != 'delivered':
                remaining = 'unresolved' if receipt.get('disposition') in ('partial', 'unknown') else 'refused'
                reason = receipt.get('reason') if isinstance(receipt.get('reason'), str) else CUSTODY_ENDED_REASON
                break
            delivered += 1
        delivery = dict(actions=len(actions), delivered=delivered, remaining=remaining, reason=reason)
        if remaining != 'none':
            return delivery, dict(status='skipped', reason='Delivery ended before observation')
    return delivery, _durable_observation(intents)


def _durable_observation(intents: list[tuple[str, int | None, dict | None]]) -> dict[str, Any]:
    observed = [receipt for request, _, receipt in intents if request == 'observe']
    if not observed:
        return dict(status='skipped', reason=CUSTODY_ENDED_REASON)
    receipt = observed[-1]
    if receipt is None:
        return dict(status='unresolved', reason=CUSTODY_ENDED_REASON)
    if receipt.get('frame') is not None:
        return dict(status='captured', reason=None)
    reason = receipt.get('reason') if isinstance(receipt.get('reason'), str) else CUSTODY_ENDED_REASON
    return dict(status='unresolved' if receipt.get('disposition') in ('partial', 'unknown') else 'refused',
                reason=reason)


def valid_last_operation(value: object) -> bool:
    """`None`, or `{actor_id: 'actor-<N>', op_seq: strict positive int, operation: non-empty str}`."""
    if value is None:
        return True
    if type(value) is not dict or set(value) != LAST_OPERATION_FIELDS:
        return False
    try:
        actor_id_ordinal(value['actor_id'])
    except ValueError:
        return False
    return (type(value['op_seq']) is int and 1 <= value['op_seq'] <= MAX_SAFE_INT
            and isinstance(value['operation'], str) and bool(value['operation']))


def drain_request(session: str, settled_through: int, last_operation: dict | None,
                  drain_deadline_wall: float | None) -> dict:
    """The bounded `curator-drain-request/2` value: one settled prefix, `O(1)` in actor count."""
    value = dict(schema=DRAIN_REQUEST_SCHEMA, session=session, settled_through=settled_through,
                 last_operation=last_operation, drain_deadline_wall=drain_deadline_wall)
    _check_drain(value, session)
    return value


def _check_drain(value: object, session: str) -> None:
    if not isinstance(value, dict) or set(value) != DRAIN_FIELDS:
        raise SealedStoreError('Unknown curator drain request fields')
    deadline = value['drain_deadline_wall']
    settled = value['settled_through']
    if (value['schema'] != DRAIN_REQUEST_SCHEMA or value['session'] != session
            or type(settled) is not int or not 0 <= settled <= MAX_SAFE_INT
            or not valid_last_operation(value['last_operation'])
            or (deadline is not None and (type(deadline) not in (int, float) or not isfinite(deadline)
                                          or deadline <= 0))):
        raise SealedStoreError('Curator drain request differs from the original session or bounds')
    last = value['last_operation']
    if (last is None) != (settled == 0) or (last is not None and last['op_seq'] != settled):
        raise SealedStoreError('Curator drain request has an inconsistent settled prefix')


def read_drain_request(path: Path, session: str) -> dict | None:
    if path.is_symlink():
        raise SealedStoreError('Curator drain request must be a regular file')
    if not path.exists():
        return None
    if not path.is_file():
        raise SealedStoreError('Curator drain request must be a regular file')
    with path.open('rb') as stream:
        data = stream.read(4097)
    if len(data) > 4096:
        raise SealedStoreError('Curator drain request exceeds its byte bound')
    try:
        value = strict_loads(data)
    except (ValueError, RecursionError) as exc:
        raise SealedStoreError('Curator drain request is not valid JSON') from exc
    _check_drain(value, session)
    return value


def write_drain_request(path: Path, session: str, settled_through: int, last_operation: dict | None,
                        drain_deadline_wall: float | None) -> dict:
    """Atomically replace the drain request: a temporary file beside it, then a rename."""
    value = drain_request(session, settled_through, last_operation, drain_deadline_wall)
    partial = path.with_name(f'.{path.name}.partial')
    partial.write_text(json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n')
    os.replace(partial, path)
    return value


class SealedStoreError(ValueError):
    """A sealed store is missing or cannot be read completely."""


@contextmanager
def sealed(path: Path):
    """An immutable read-only connection, closed on exit.

    SQLite's immutable mode ignores a write-ahead log, so a store sealed before its log was
    checkpointed would read incomplete. Such a store is refused, never read partially.
    """
    if path.is_symlink() or not path.is_file():
        raise SealedStoreError(f'{path}: missing store')
    wal = path.with_name(path.name + '-wal')
    if wal.is_symlink() or (wal.is_file() and wal.stat().st_size > 0):
        raise SealedStoreError(f'{path}: un-checkpointed write-ahead log; the sealed store would read incomplete')
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
        yield db
