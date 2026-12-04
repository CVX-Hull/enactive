"""Open sealed SQLite evidence without writing beside it (#452)."""
from __future__ import annotations

from contextlib import closing, contextmanager
from math import isfinite
from pathlib import Path
import sqlite3

from harness.jsonio import strict_loads


# The read admission between a curator snapshot reader and the custodian's close (#837, #850),
# all in the live run directory beside `session.sqlite3`. The lock exists only when a reader is
# configured; the custodian writes the marker in close-out and waits at most the hold bound for
# an exclusive lock, and a reader's whole hold of the shared lock fits that bound.
CURATOR_READ_LOCK = 'curator-read.lock'
STORE_CLOSING_MARKER = 'store-closing.json'
READ_HOLD_BOUND_SECONDS = 2.0
DRAIN_REQUEST = 'drain-request.json'
DRAIN_REQUEST_SCHEMA = 'curator-drain-request/1'
PLANNED_OUTCOMES = frozenset(('player_task_complete_unassessed', 'player_cannot_continue_unassessed',
                              'player_external_stop_complete_unassessed'))


def read_drain_request(path: Path, session: str) -> dict | None:
    if path.is_symlink():
        raise SealedStoreError('Curator drain request must be a regular file')
    if not path.exists():
        return None
    if not path.is_file():
        raise SealedStoreError('Curator drain request must be a regular file')
    with path.open('rb') as stream:
        data = stream.read(1048577)
    if len(data) > 1048576:
        raise SealedStoreError('Curator drain request exceeds its byte bound')
    value = strict_loads(data)
    if not isinstance(value, dict) or set(value) != {'schema', 'session', 'actors', 'last_operation', 'drain_deadline_wall'}:
        raise SealedStoreError('Unknown curator drain request fields')
    deadline = value['drain_deadline_wall']
    if (value['schema'] != DRAIN_REQUEST_SCHEMA or value['session'] != session
            or not isinstance(value['actors'], list) or len(value['actors']) > 999
            or type(deadline) not in (int, float) or not isfinite(deadline)):
        raise SealedStoreError('Curator drain request differs from the original session or bounds')
    for actor in value['actors']:
        if not isinstance(actor, dict) or set(actor) != {'directory', 'actor_id', 'steps', 'last_operation'}:
            raise SealedStoreError('Unknown curator drain actor fields')
    last = next((a['last_operation'] for a in reversed(value['actors']) if a['steps']), None)
    if last != value['last_operation']:
        raise SealedStoreError('Curator drain request has an inconsistent eligible prefix')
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
