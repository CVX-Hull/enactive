"""Bounded-page, crash-consistent readers of a session store that is still being written (#837, #1191).

The custodian writes `session.sqlite3` (`computer-session/2`) in write-ahead-log mode until the run
closes. A reader never copies the store. Each poll is one short explicit `BEGIN ... COMMIT` read
transaction on a read-only connection, bounded by a progress handler, that reads at most one page
of each of two independent cursors and then closes the connection:

- `op_cursor` reads at most `op_page_limit` complete settled operations,
  `WHERE seq > op_cursor AND seq <= settled_through ORDER BY seq ASC LIMIT ?`. The order is the
  store's canonical `operations.seq`, never a wall clock, and an unsettled operation never blocks
  or enters a page: `settled_through` is the greatest `seq` before the first unsettled operation.
- `change_cursor` reads at most `change_page_limit` settled-only amendment rows,
  `WHERE seq > change_cursor AND op_seq <= settled_through ORDER BY seq ASC LIMIT ?`. An
  `evict_source` row whose `op_seq <= op_cursor` marks the already-materialized source `evicted`
  (even when no new operation arrives); one whose `op_seq > op_cursor` is a safe no-op, because
  `evicted` is terminal-monotone (`retained -> evicted`) and `op_cursor` reads `sources.state`
  directly when it later pages that operation.

A page is materialized into the reader's own `ReadModel` (a small SQLite file beside the runner's
state) in **one local transaction that also advances both cursors**, so a crash between reading a
page and committing it re-reads the same page (idempotent upserts keyed by `op_seq` and source id),
and a restart with a backlog larger than one page needs exactly one page per poll: zero skipped
evictions, zero duplicate records, `O(1)` work per poll.

**Admission against the store's closing.** `store-read.lock` exists in the run directory only when
a reader is configured. A read opens that existing file (a missing one refuses the read), checks that
`store-closing.json` is absent, takes a shared non-blocking `flock`, checks the marker again, opens
its connection, and holds the lock until the connection is really closed. In close-out the custodian
writes the marker, then waits at most `READ_HOLD_BOUND_SECONDS` for an exclusive lock, truncates the
log and seals the store: a reader that sees the marker drops its lock at once and never blocks the
truncation. The whole hold is bounded by `READ_HOLD_BOUND_SECONDS`, the transaction by
`TRANSACTION_BOUND_SECONDS`. An exception raised inside the progress handler cancels the statement
and is raised again once the connection is closed.

**Pixels.** `read_frame` opens a frame's PNG; on `FileNotFoundError` it re-queries the committed
`sources.state` in a fresh bounded transaction and answers `evicted` (the tombstone is committed) or
`missing` (the row is retained, or the answer cannot be had). Coverage is never awarded on either.

**A window** (`stage_window`) is built from the read model: a fresh store of one actor's operations in
`[first, last]`, its settled frames that still exist (an `evicted` or `missing` frame is left out and
marked), the actor's frozen inputs, and its scrubbed host log cut after the last included
operation's answer. The projection and the windows then read it through `sealed()` unchanged. A live
actor's run (`ReadModel.next_run`) stops before an operation whose host answer is still only `pending`, so
no window closes before the host logs its terminal collection; an ended actor's pending answer is final.
"""
from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import dataclass
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import time
import uuid

from harness.contracts import PLAYER_HOST_INPUTS as FROZEN_SCHEMA
from harness.watch_terminal import MAX_SAFE_INT, actor_id_ordinal

from .projection import NOTES_FILES, NOTES_GUARD, SECRET_FILES, _private_event, _result, history_mode, history_summary, notes_text
from .stores import (READ_HOLD_BOUND_SECONDS, STAGED_SCHEMA, STAGED_USER_VERSION, STORE_CLOSING_MARKER,
                     STORE_READ_LOCK, STORE_SCHEMA, STORE_USER_VERSION, sealed)

TRANSACTION_BOUND_SECONDS = 1.5  # the read transaction is cancelled here, from the lock's taking
STORE = 'session.sqlite3'
READ_MODEL = 'read-model.sqlite3'
FROZEN_INPUTS = ('prompt.txt', 'context.txt')
PRIVATE_FROZEN_INPUT = 'working-state.json'
RUN_FILES = ('manifest.json', 'watch-start.json')
PROGRESS_STEPS = 1000
DEFAULT_OP_PAGE_LIMIT = 256
DEFAULT_CHANGE_PAGE_LIMIT = 256
SOURCE_ID_CHUNK = 400
REQUIRED_TABLES = ('metadata', 'session_state', 'actors', 'operations', 'native_intents', 'collections', 'sources',
                   'changes')


class ReadRefused(Exception):
    """The live store does not admit a read now, and nothing was read. `reason` is `no-read-lock`
    (no reader is configured), `closing` (the custodian is closing the store) or `no-store` (no
    store, or one still being created)."""

    def __init__(self, reason: str, detail: str):
        super().__init__(detail)
        self.reason = reason


class SnapshotError(ValueError):
    """A read failed and nothing was materialized."""


class BoundExceeded(SnapshotError):
    """The read passed its bound and was cancelled; nothing was materialized."""


@dataclass(frozen=True)
class Page:
    """One poll's reading: at most one page of each cursor, as the store committed it."""

    session: str
    settled_through: int
    sealed: bool
    op_cursor: int  # the cursors this page was read from
    change_cursor: int
    operations: tuple[dict, ...]  # each carries `frames`: its source ids
    sources: tuple[dict, ...]
    actors: tuple[dict, ...]  # the actors the page names and the newest actor, `{id, ordinal, stage}`
    changes: tuple[dict, ...]
    hold_seconds: float
    transaction_seconds: float
    changes_exhausted: bool  # `changes` reaches the last committed amendment of the settled prefix
    run: Path  # the run directory the page was read from: its actors' host logs answer the operations

    @property
    def next_op_cursor(self) -> int:
        return self.operations[-1]['seq'] if self.operations else self.op_cursor

    @property
    def next_change_cursor(self) -> int:
        return self.changes[-1]['seq'] if self.changes else self.change_cursor


@dataclass(frozen=True)
class Frame:
    """What a pixel read found: `present` (with its bytes), `evicted` (a committed tombstone) or `missing`."""

    state: str
    data: bytes | None = None


# ------------------------------------------------------------------------------ admission and bound


@contextmanager
def admitted(run: Path):
    """Hold the shared read lock against the store's closing; yields when the lock was taken."""
    if os.path.lexists(run/STORE_CLOSING_MARKER):
        raise ReadRefused('closing', f'{run}: {STORE_CLOSING_MARKER} exists, so the store is closing')
    try:
        descriptor = os.open(run/STORE_READ_LOCK, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except FileNotFoundError as exc:
        if not os.path.lexists(run/STORE):
            raise ReadRefused('no-store', f'{run}: no {STORE}, so play has not begun') from exc
        # Writer publishes store-read.lock before session.sqlite3; retry once if both appeared
        # between our first open and the store existence check.
        try:
            descriptor = os.open(run/STORE_READ_LOCK, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        except FileNotFoundError as retry_exc:
            raise ReadRefused('no-read-lock', f'{run}: no {STORE_READ_LOCK}, so no reader is configured') from retry_exc
        except OSError as retry_exc:
            raise SnapshotError(f'{run/STORE_READ_LOCK}: cannot open the read lock') from retry_exc
    except OSError as exc:
        raise SnapshotError(f'{run/STORE_READ_LOCK}: cannot open the read lock') from exc
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ReadRefused('closing', f'{run}: the custodian holds the read lock to close the store') from exc
        taken = time.monotonic()
        if os.path.lexists(run/STORE_CLOSING_MARKER):
            raise ReadRefused('closing', f'{run}: {STORE_CLOSING_MARKER} exists, so the store is closing')
        yield taken
    finally:
        os.close(descriptor)


def _bounded(db: sqlite3.Connection, deadline: float) -> list[BaseException]:
    """Cancel any statement on `db` still running when `deadline` passes, or when the handler itself
    raises; the returned list receives what it raised, for the caller to raise once the connection is closed."""
    raised: list[BaseException] = []

    def handler() -> bool:
        try:
            return time.monotonic() >= deadline
        except BaseException as exc:
            raised.append(exc)
            return True

    db.set_progress_handler(handler, PROGRESS_STEPS)
    return raised


def _query(db: sqlite3.Connection, sql: str, parameters: tuple = ()) -> tuple[list[str], list[tuple]]:
    """Run one statement to its end on its own cursor, closed (its statement reset) on every path."""
    cursor = db.cursor()
    try:
        cursor.execute(sql, parameters)
        return [c[0] for c in cursor.description or ()], cursor.fetchall()
    finally:
        cursor.close()


def _dicts(db: sqlite3.Connection, sql: str, parameters: tuple = ()) -> list[dict]:
    columns, rows = _query(db, sql, parameters)
    return [dict(zip(columns, row, strict=True)) for row in rows]


def _close(db: sqlite3.Connection) -> None:
    """End any transaction and close the connection; no cursor holds a statement by now."""
    try:
        if db.in_transaction:
            db.set_progress_handler(None, 0)  # the rollback runs after the deadline that cancelled the read
            _query(db, 'ROLLBACK')
    finally:
        db.close()


def _chunks(values: list, size: int):
    for start in range(0, len(values), size):
        yield values[start:start + size]


def _read_transaction(db: sqlite3.Connection, op_cursor: int, change_cursor: int, op_limit: int,
                      change_limit: int) -> dict | None:
    """Everything one page needs, read inside the caller's one transaction; None while the store's
    tables are still being created."""
    present = {name for (name,) in _query(db, "SELECT name FROM sqlite_master WHERE type='table'")[1]}
    if 'metadata' not in present:
        return None
    version = _query(db, 'PRAGMA user_version')[1][0][0]
    metadata = {k: v for k, v in _query(db, 'SELECT key, value FROM metadata')[1]}
    if not {'schema', 'session'} <= metadata.keys():
        return None  # the custodian has not committed the session's identity yet
    if version != STORE_USER_VERSION or metadata.get('schema') != json.dumps(STORE_SCHEMA):
        # Another contract: never query it for this one's columns; the caller names it and refuses.
        return dict(version=version, metadata=metadata, state=dict(settled_through=0, sealed=0), operations=[],
                    sources=[], actors=[], changes=[], changes_exhausted=True)
    if not present >= set(REQUIRED_TABLES):
        return None
    state = _dicts(db, 'SELECT session, settled_through, sealed FROM session_state WHERE singleton=1')
    if not state:
        return None
    settled = state[0]['settled_through']
    operations = _dicts(
        db, 'SELECT seq, id, actor, kind, created_wall, deadline, input_json, final_json, status '
            'FROM operations WHERE seq > ? AND seq <= ? ORDER BY seq ASC LIMIT ?', (op_cursor, settled, op_limit))
    for operation in operations:
        operation['frames'] = []
        operation['receipts'] = []
    by_seq = {o['seq']: o for o in operations}
    sources: list[dict] = []
    if operations:
        low, high = operations[0]['seq'], operations[-1]['seq']
        named: dict[str, int] = {}
        for seq, frame, receipt in _query(
                db, 'SELECT n.op_seq, COALESCE(c.source, n.source), n.receipt FROM native_intents n '
                    'LEFT JOIN collections c ON c.native_id = n.id WHERE n.op_seq BETWEEN ? AND ? '
                    'ORDER BY n.op_seq, n.id', (low, high))[1]:
            if receipt is not None and seq in by_seq:
                by_seq[seq]['receipts'].append(receipt)
            if frame is not None and seq in by_seq and frame not in by_seq[seq]['frames']:
                by_seq[seq]['frames'].append(frame)
                named[frame] = seq
        sources = _dicts(db, 'SELECT id, op_seq, created_wall, metadata, bytes, state FROM sources '
                             'WHERE op_seq BETWEEN ? AND ?', (low, high))
        missing = sorted(named.keys() - {s['id'] for s in sources})
        for chunk in _chunks(missing, SOURCE_ID_CHUNK):
            sources += _dicts(db, 'SELECT id, op_seq, created_wall, metadata, bytes, state FROM sources WHERE id IN '
                                  f'({",".join("?" * len(chunk))})', tuple(chunk))
    wanted = sorted({o['actor'] for o in operations})
    actors = []
    for chunk in _chunks(wanted, SOURCE_ID_CHUNK):
        actors += _dicts(db, f'SELECT id, ordinal, stage FROM actors WHERE id IN ({",".join("?" * len(chunk))})',
                         tuple(chunk))
    newest = _dicts(db, 'SELECT id, ordinal, stage FROM actors ORDER BY ordinal DESC LIMIT 1')
    actors += [a for a in newest if a['id'] not in {x['id'] for x in actors}]
    # One row past the page says whether the change cursor reaches every committed settled amendment.
    changes = _dicts(db, 'SELECT seq, kind, source_id, op_seq, changed_wall, detail_json FROM changes '
                         'WHERE seq > ? AND op_seq <= ? ORDER BY seq ASC LIMIT ?', (change_cursor, settled, change_limit + 1))
    return dict(version=version, metadata=metadata, state=state[0], operations=operations, sources=sources,
                actors=actors, changes=changes[:change_limit], changes_exhausted=len(changes) <= change_limit)


def _read(path: Path, deadline: float, op_cursor: int, change_cursor: int, op_limit: int,
          change_limit: int) -> tuple[dict | None, float]:
    """One read transaction on a read-only, non-immutable connection, cancelled at `deadline`."""
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise BoundExceeded(f'{path}: the read bound passed before the connection opened')
    raised: list[BaseException] = []
    target = path.resolve()
    uri = target.as_uri() + '?mode=ro'
    if not (os.access(target, os.W_OK) and os.access(target.parent, os.W_OK)):
        # A sealed store cannot create the shared memory a write-ahead-log reader needs: read it as immutable,
        # which ignores the log, so one sealed with an un-checkpointed log is refused, never read incomplete.
        wal = target.with_name(target.name + '-wal')
        if wal.is_file() and wal.stat().st_size > 0:
            raise SnapshotError(f'{path}: sealed store with an un-checkpointed write-ahead log; it would read incomplete')
        uri += '&immutable=1'
    try:
        db = sqlite3.connect(uri, uri=True, timeout=remaining, isolation_level=None)
        try:
            raised = _bounded(db, deadline)
            began = time.monotonic()
            _query(db, 'BEGIN')
            rows = _read_transaction(db, op_cursor, change_cursor, op_limit, change_limit)
            _query(db, 'COMMIT')
            held = time.monotonic() - began
        finally:
            _close(db)
    except sqlite3.Error as exc:
        if raised:
            raise raised[0] from None
        if time.monotonic() >= deadline:
            raise BoundExceeded(f'{path}: the read passed its bound and was cancelled') from exc
        raise SnapshotError(f'{path}: unreadable live store: {exc}') from exc
    if raised:
        raise raised[0]
    if time.monotonic() >= deadline:
        raise BoundExceeded(f'{path}: the read passed its bound')
    return rows, held


def read_page(run: Path, op_cursor: int = 0, change_cursor: int = 0, *,
              op_page_limit: int = DEFAULT_OP_PAGE_LIMIT, change_page_limit: int = DEFAULT_CHANGE_PAGE_LIMIT,
              transaction_bound: float = TRANSACTION_BOUND_SECONDS, hold_bound: float = READ_HOLD_BOUND_SECONDS,
              closed_store: bool = False) -> Page:
    """Read one page of each cursor from the live run directory `run`. Raises `ReadRefused` when the
    store does not admit a read, `BoundExceeded` when the read passes either bound, and `SnapshotError`
    for any other failure, including a store that is not `computer-session/2`; nothing is kept then."""
    run = Path(run)
    if min(op_page_limit, change_page_limit) < 1 or min(op_cursor, change_cursor) < 0:
        raise SnapshotError('page limits must be positive and cursors non-negative')
    if closed_store:
        began = time.monotonic()
        rows, transaction = _read(run/STORE, began + transaction_bound, op_cursor, change_cursor,
                                  op_page_limit, change_page_limit)
        hold = 0.0
    else:
        with admitted(run) as taken:
            if not (run/STORE).is_file():
                raise ReadRefused('no-store', f'{run}: no {STORE} yet')
            rows, transaction = _read(run/STORE, taken + transaction_bound, op_cursor, change_cursor,
                                      op_page_limit, change_page_limit)
        hold = time.monotonic() - taken
    if hold >= hold_bound:
        raise BoundExceeded(f'{run}: the read lock was held {hold:.3f} s, past its bound')
    if rows is None:
        raise ReadRefused('no-store', f'{run/STORE}: tables or session identity not yet committed')
    try:
        schema, session = json.loads(rows['metadata']['schema']), json.loads(rows['metadata']['session'])
    except ValueError as exc:
        raise SnapshotError(f'{run/STORE}: unreadable session identity') from exc
    if rows['version'] != STORE_USER_VERSION or schema != STORE_SCHEMA:
        raise SnapshotError(f'{run/STORE}: unsupported store {schema!r} (user_version {rows["version"]}); '
                            f'expected {STORE_SCHEMA}')
    return Page(session, rows['state']['settled_through'], bool(rows['state']['sealed']), op_cursor, change_cursor,
                tuple(rows['operations']), tuple(rows['sources']), tuple(rows['actors']), tuple(rows['changes']),
                hold, transaction, rows['changes_exhausted'], run)


# ------------------------------------------------------------------------------------------ pixels


def committed_source_state(run: Path, source_id: str, *, transaction_bound: float = TRANSACTION_BOUND_SECONDS) -> str | None:
    """A source's committed state in a fresh bounded transaction, or None when it cannot be read now."""
    try:
        with admitted(Path(run)) as taken:
            db = sqlite3.connect((Path(run)/STORE).resolve().as_uri() + '?mode=ro', uri=True,
                                 timeout=transaction_bound, isolation_level=None)
            try:
                _bounded(db, taken + transaction_bound)
                _query(db, 'BEGIN')
                rows = _query(db, 'SELECT state FROM sources WHERE id=?', (source_id,))[1]
                _query(db, 'COMMIT')
            finally:
                _close(db)
    except (ReadRefused, SnapshotError, sqlite3.Error, OSError):
        return None
    return rows[0][0] if rows else None


def read_frame(run: Path, source_id: str, *, expected_sha256: str | None = None) -> Frame:
    """Open one frame's PNG. A vanished file is `evicted` only when the store's committed row says so;
    anything else absent (or whose digest differs) is `missing`. Never a fabricated frame."""
    path = Path(run)/'sources'/f'{source_id}.png'
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except FileNotFoundError:
        return Frame('evicted' if committed_source_state(run, source_id) == 'evicted' else 'missing')
    except OSError:
        return Frame('missing')
    with os.fdopen(descriptor, 'rb') as stream:
        data = stream.read()
    if expected_sha256 is not None and hashlib.sha256(data).hexdigest() != expected_sha256:
        raise SnapshotError(f'{path}: SHA-256 differs from the recorded source metadata')
    return Frame('present', data)


# --------------------------------------------------------------------------------------- read model

READ_MODEL_VERSION = 3
_MODEL_SCHEMA = f'''
CREATE TABLE cursors(singleton INTEGER PRIMARY KEY CHECK(singleton=1), session TEXT NOT NULL,
    op_cursor INTEGER NOT NULL, change_cursor INTEGER NOT NULL, settled_through INTEGER NOT NULL,
    sealed INTEGER NOT NULL);
CREATE TABLE operations(seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, actor TEXT NOT NULL, kind TEXT NOT NULL,
    created_wall REAL NOT NULL, deadline REAL NOT NULL, input_json TEXT NOT NULL, final_json TEXT, status TEXT NOT NULL,
    frames TEXT NOT NULL);
CREATE INDEX idx_model_operations_actor ON operations(actor, seq);
CREATE TABLE sources(id TEXT PRIMARY KEY, op_seq INTEGER NOT NULL, created_wall REAL NOT NULL, metadata TEXT NOT NULL,
    bytes INTEGER NOT NULL, state TEXT NOT NULL CHECK(state IN ('retained','evicted')));
CREATE TABLE actors(id TEXT PRIMARY KEY, ordinal INTEGER NOT NULL UNIQUE, stage TEXT NOT NULL);
CREATE TABLE host_offsets(actor TEXT PRIMARY KEY, offset INTEGER NOT NULL, header BLOB NOT NULL);
CREATE TABLE host_answers(actor TEXT NOT NULL, op_seq INTEGER NOT NULL, offset INTEGER NOT NULL,
    terminal INTEGER NOT NULL CHECK(terminal IN (0, 1)), PRIMARY KEY(actor, op_seq));
CREATE TABLE host_pending(actor TEXT NOT NULL, operation TEXT NOT NULL, offset INTEGER NOT NULL,
    terminal INTEGER NOT NULL CHECK(terminal IN (0, 1)), PRIMARY KEY(actor, operation));
PRAGMA user_version={READ_MODEL_VERSION};
'''
#: An answer row settles its operation's window only at its terminal collection (any status but `pending`); an
#: earlier `pending` collection is held until then and stays inside the staged window, before the terminal line.
_UPSERT_ANSWER = ('INSERT INTO {table} VALUES(?,?,?,?) ON CONFLICT DO UPDATE SET offset=excluded.offset, terminal=1 '
                  'WHERE {table}.terminal=0 AND excluded.terminal=1')


@dataclass(frozen=True)
class Position:
    """Where the reader stands: `O(1)`, whatever the history."""

    session: str
    op_cursor: int
    change_cursor: int
    settled_through: int
    sealed: bool
    last_operation: dict | None  # {actor_id, op_seq, operation} at `op_cursor`
    newest_actor: dict | None  # {id, ordinal, stage}


class ReadModel:
    """The reader's materialized settled operations, with both cursors committed in the same transaction."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.run: Path | None = None  # bound by the first applied page
        fresh = not self.path.exists()
        self.db = sqlite3.connect(self.path, isolation_level=None)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        if fresh:
            self.db.executescript(_MODEL_SCHEMA)
        elif self.db.execute('PRAGMA user_version').fetchone()[0] != READ_MODEL_VERSION:
            self.db.close()
            raise SnapshotError(f'{self.path}: unsupported read model')

    def close(self) -> None:
        self.db.close()

    def cursors(self) -> tuple[int, int]:
        row = self.db.execute('SELECT op_cursor, change_cursor FROM cursors WHERE singleton=1').fetchone()
        return row if row else (0, 0)

    def position(self) -> Position | None:
        row = self.db.execute('SELECT session, op_cursor, change_cursor, settled_through, sealed FROM cursors '
                              'WHERE singleton=1').fetchone()
        if row is None:
            return None
        last = self.db.execute('SELECT seq, id, actor FROM operations WHERE seq <= ? ORDER BY seq DESC LIMIT 1',
                               (row[1],)).fetchone()
        newest = self.db.execute('SELECT id, ordinal, stage FROM actors ORDER BY ordinal DESC LIMIT 1').fetchone()
        return Position(row[0], row[1], row[2], row[3], bool(row[4]),
                        None if last is None else dict(actor_id=last[2], op_seq=last[0], operation=last[1]),
                        None if newest is None else dict(id=newest[0], ordinal=newest[1], stage=newest[2]))

    def apply(self, page: Page) -> Position:
        """Materialize `page` and advance both cursors in one transaction."""
        self.db.execute('BEGIN IMMEDIATE')
        try:
            current = self.db.execute('SELECT session, op_cursor, change_cursor FROM cursors WHERE singleton=1').fetchone()
            if current is not None and current[0] != page.session:
                raise SnapshotError('the read model belongs to another session')
            if (current[1:] if current else (0, 0)) != (page.op_cursor, page.change_cursor):
                raise SnapshotError('the page was read from other cursors than the read model holds')
            for o in page.operations:
                self.db.execute('INSERT OR REPLACE INTO operations VALUES(?,?,?,?,?,?,?,?,?,?)',
                                (o['seq'], o['id'], o['actor'], o['kind'], o['created_wall'], o['deadline'],
                                 o['input_json'], o['final_json'], o['status'], json.dumps(o['frames'])))
                held = self.db.execute('SELECT offset, terminal FROM host_pending WHERE actor=? AND operation=?',
                                       (o['actor'], o['id'])).fetchone()
                if held is not None:
                    self.db.execute(_UPSERT_ANSWER.format(table='host_answers'), (o['actor'], o['seq'], *held))
                self.db.execute('DELETE FROM host_pending WHERE actor=? AND operation=?', (o['actor'], o['id']))
            for s in page.sources:
                # `evicted` is terminal-monotone: a replayed older read never revives a tombstoned source.
                self.db.execute(
                    'INSERT INTO sources VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET '
                    "state=CASE WHEN sources.state='evicted' OR excluded.state='evicted' THEN 'evicted' ELSE 'retained' END",
                    (s['id'], s['op_seq'], s['created_wall'], s['metadata'], s['bytes'], s['state']))
            for a in page.actors:
                self.db.execute('INSERT OR REPLACE INTO actors VALUES(?,?,?)', (a['id'], a['ordinal'], a['stage']))
            op_cursor = page.next_op_cursor
            for change in page.changes:
                if change['kind'] == 'evict_source' and change['op_seq'] <= op_cursor:
                    self.db.execute("UPDATE sources SET state='evicted' WHERE id=?", (change['source_id'],))
            self.db.execute(
                'INSERT INTO cursors VALUES(1,?,?,?,?,?) ON CONFLICT(singleton) DO UPDATE SET op_cursor=excluded.op_cursor,'
                'change_cursor=excluded.change_cursor, settled_through=excluded.settled_through, sealed=excluded.sealed',
                (page.session, op_cursor, page.next_change_cursor, page.settled_through, int(page.sealed)))
            self.db.execute('COMMIT')
        except BaseException:
            if self.db.in_transaction:
                self.db.execute('ROLLBACK')
            raise
        self.run = Path(page.run)
        return self.position()

    def operation(self, seq: int) -> dict | None:
        row = self.db.execute('SELECT seq, id, actor FROM operations WHERE seq=?', (seq,)).fetchone()
        return None if row is None else dict(actor_id=row[2], op_seq=row[0], operation=row[1])

    def next_run(self, after: int, limit: int, upto: int | None = None) -> list[dict]:
        """The leading run, at most `limit` operations beyond `after` and within `op_cursor` (and `upto`), of one actor.

        A live actor's run stops before its first operation without a terminal host answer: the custodian settled
        it before the host logged the result. Once the actor has ended, the run includes all its settled operations
        and uses whatever evidence its log holds."""
        rows = self.db.execute(
            'SELECT o.seq, o.id, o.actor FROM operations o WHERE o.seq > ? AND o.seq <= '
            'MIN((SELECT op_cursor FROM cursors WHERE singleton=1), ?) ORDER BY o.seq LIMIT ?',
            (after, MAX_SAFE_INT if upto is None else upto, limit)).fetchall()
        run = []
        for seq, identity, actor in rows:
            if run and run[0]['actor_id'] != actor:
                break
            run.append(dict(op_seq=seq, operation=identity, actor_id=actor))
        if run and self.run is not None and not self.actor_ended(run[0]['actor_id']):
            unanswered = self._first_without_terminal_answer(run[0]['actor_id'], run[0]['op_seq'], run[-1]['op_seq'])
            if unanswered is not None:
                run = [operation for operation in run if operation['op_seq'] < unanswered]
        return run

    def _first_without_terminal_answer(self, actor: str, first: int, last: int) -> int | None:
        """Index the host log through `last` and read on for any earlier operation's missing terminal answer."""
        actors_dir = self.run/'actors'
        if not actors_dir.is_dir():
            return None
        path = actors_dir/actor/'host.jsonl'
        if path.is_symlink() or not path.is_file():
            return first

        def earliest() -> int | None:
            return self.db.execute(
                'SELECT MIN(o.seq) FROM operations o WHERE o.actor=? AND o.seq BETWEEN ? AND ? AND NOT EXISTS ('
                'SELECT 1 FROM host_answers h WHERE h.actor=o.actor AND h.op_seq=o.seq AND h.terminal=1)',
                (actor, first, last)).fetchone()[0]

        with path.open('rb') as stream:
            _index_host(self, stream, path, actor, last)
            unanswered = earliest()
            while unanswered is not None:
                _index_host(self, stream, path, actor, unanswered)
                previous, unanswered = unanswered, earliest()
                if unanswered == previous:
                    break
        return unanswered

    def actor_ended(self, actor_id: str) -> bool:
        """An actor whose stage is `quiescent`, one with a newer actor after it, or any actor once the store is sealed."""
        row = self.db.execute('SELECT ordinal, stage FROM actors WHERE id=?', (actor_id,)).fetchone()
        if row is None:
            return False
        if row[1] == 'quiescent' or self.db.execute('SELECT sealed FROM cursors WHERE singleton=1').fetchone()[0]:
            return True
        return self.db.execute('SELECT 1 FROM actors WHERE ordinal > ? LIMIT 1', (row[0],)).fetchone() is not None

    def window_rows(self, actor_id: str, first: int, last: int) -> tuple[list[dict], dict[str, dict]]:
        operations = [dict(zip(('seq', 'id', 'actor', 'kind', 'created_wall', 'deadline', 'input_json', 'final_json',
                                'status', 'frames'), row, strict=True))
                      for row in self.db.execute(
                          'SELECT seq, id, actor, kind, created_wall, deadline, input_json, final_json, status, frames '
                          'FROM operations WHERE actor=? AND seq BETWEEN ? AND ? ORDER BY seq', (actor_id, first, last))]
        for operation in operations:
            operation['frames'] = json.loads(operation['frames'])
        wanted = sorted({f for o in operations for f in o['frames']})
        sources = {}
        for chunk in _chunks(wanted, SOURCE_ID_CHUNK):
            for row in self.db.execute('SELECT id, op_seq, created_wall, metadata, bytes, state FROM sources WHERE id IN '
                                       f'({",".join("?" * len(chunk))})', tuple(chunk)):
                sources[row[0]] = dict(zip(('id', 'op_seq', 'created_wall', 'metadata', 'bytes', 'state'), row, strict=True))
        return operations, sources


def poll(run: Path, model: ReadModel, **kwargs) -> Position:
    """One poll: read one page from the model's cursors, then materialize it with the cursors."""
    op_cursor, change_cursor = model.cursors()
    return model.apply(read_page(run, op_cursor, change_cursor, **kwargs))


# --------------------------------------------------------------------------------------- windowing

PRIVATE_FIELDS = frozenset(('agenda', 'affects_agenda', 'board', 'strategic_board', 'affects_board',
                            'working_state', 'working_state_version', 'working_state_cut_count', 'working_state_sha256'))

_STAGED_SCHEMA = f'''
CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE actors(id TEXT PRIMARY KEY, ordinal INTEGER NOT NULL UNIQUE, token_hash TEXT NOT NULL, stage TEXT NOT NULL);
CREATE TABLE operations(seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, actor TEXT NOT NULL, kind TEXT NOT NULL,
    created_wall REAL NOT NULL, deadline REAL NOT NULL, input_json TEXT NOT NULL, final_json TEXT,
    status TEXT NOT NULL, settled INTEGER NOT NULL);
CREATE TABLE sources(id TEXT PRIMARY KEY, op_seq INTEGER, created_wall REAL NOT NULL, metadata TEXT NOT NULL,
    bytes INTEGER NOT NULL, state TEXT NOT NULL);
CREATE TABLE native_intents(id TEXT PRIMARY KEY, operation TEXT NOT NULL, op_seq INTEGER NOT NULL, receipt TEXT,
    source TEXT, timing TEXT NOT NULL);
CREATE TABLE collections(native_id TEXT PRIMARY KEY, receipt TEXT NOT NULL, source TEXT);
PRAGMA user_version={STAGED_USER_VERSION};
'''


def _json(data: bytes, where: str):
    try:
        return json.loads(data)
    except ValueError as exc:
        raise SnapshotError(f'{where}: unreadable JSON') from exc


def _file(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise SnapshotError(f'{path}: missing or not a regular file')
    return path.read_bytes()


def _host_event(line: bytes, path: Path, offset: int) -> dict | None:
    event = _json(line, f'{path} at byte {offset}') if line.strip() else None
    if event is not None and not isinstance(event, dict):
        raise SnapshotError(f'{path} at byte {offset}: expected an event object')
    return event


def _index_host(model: ReadModel, stream, path: Path, actor: str, last: int) -> bytes:
    """Index complete lines through the requested answer once, without storing their private payloads."""
    db = model.db
    offset, header = db.execute('SELECT offset, header FROM host_offsets WHERE actor=?', (actor,)).fetchone() or (0, b'')
    if db.execute('SELECT 1 FROM host_answers WHERE actor=? AND op_seq=? AND terminal=1', (actor, last)).fetchone():
        return header
    stream.seek(offset)
    db.execute('BEGIN IMMEDIATE')
    try:
        while line := stream.readline():
            if not line.endswith(b'\n'):
                break
            event = _host_event(line, path, offset)
            offset += len(line)
            if not event:
                if not header or not header.strip():
                    header += line
                continue
            if not header or not header.strip():
                if event.get('type') != 'host-start':
                    raise SnapshotError(f'{path}: expected a leading host-start event')
                header += line
            if event.get('type') != 'tool-result':
                continue
            outcome = _result(event.get('result'))
            identity = outcome.get('operation_id')
            if not isinstance(identity, str):
                continue
            terminal = int(outcome.get('status') != 'pending')
            row = db.execute('SELECT seq FROM operations WHERE id=? AND actor=?', (identity, actor)).fetchone()
            if row is None:
                # It may be a result beyond the page's watermark. Bind it when the operation is paged.
                db.execute(_UPSERT_ANSWER.format(table='host_pending'), (actor, identity, offset, terminal))
                continue
            db.execute(_UPSERT_ANSWER.format(table='host_answers'), (actor, row[0], offset, terminal))
            if row[0] == last and terminal:
                break
        db.execute('INSERT OR REPLACE INTO host_offsets VALUES(?,?,?)', (actor, offset, header))
        db.execute('COMMIT')
    except BaseException:
        db.execute('ROLLBACK')
        raise
    return header


def _host(model: ReadModel, path: Path, actor: str, first: int, last: int) -> list[tuple[bytes, dict | None]]:
    if not path.is_file() or path.is_symlink():
        return []
    with path.open('rb') as stream:
        header = _index_host(model, stream, path, actor, last)
        first_answer, end = model.db.execute('SELECT MIN(offset), MAX(offset) FROM host_answers '
                                             'WHERE actor=? AND op_seq BETWEEN ? AND ?', (actor, first, last)).fetchone()
        if end is None:
            return []
        previous = model.db.execute('SELECT offset FROM host_answers WHERE actor=? AND op_seq < ? AND offset < ? '
                                    'ORDER BY op_seq DESC LIMIT 1', (actor, first, first_answer)).fetchone()
        start = previous[0] if previous else len(header)
        stream.seek(start)
        lines = [(header.lstrip(), _host_event(header, path, 0))]
        while start < end:
            line = stream.readline()
            if not line.endswith(b'\n'):
                raise SnapshotError(f'{path}: indexed host log was truncated')
            lines.append((line, _host_event(line, path, start)))
            start += len(line)
        return lines


def _without_private(value):
    if isinstance(value, dict):
        return {k: _without_private(v) for k, v in value.items() if k not in PRIVATE_FIELDS}
    if isinstance(value, list):
        return [_without_private(v) for v in value]
    return value


def _scrub_log(lines):
    reflections = {event['request_id'] for _, event in lines if event and event.get('type') == 'request-start'
                   and event.get('purpose') == 'reflection' and isinstance(event.get('request_id'), str)}
    private_calls, history_calls = set(), {}
    for line, event in lines:
        if event is None:
            yield line, event
            continue
        if _private_event(event, private_calls, reflections):
            continue
        cleaned = _without_private(event)
        kind, tool = event.get('type'), event.get('tool')
        key = (event.get('request_id'), event.get('tool_call_id'))
        if kind == 'tool-start':
            args = event.get('arguments')
            if by := history_mode(tool, args):
                history_calls[key] = by
                cleaned['arguments'] = {'by': by}
            elif tool in ('player_handoff', 'player_finish') and isinstance(args, dict):
                allowed = ('intent', 'cites', 'report', 'source_ids', 'disposition', 'control_id') if tool == 'player_finish' else ('intent', 'cites')
                cleaned['arguments'] = {k: args[k] for k in allowed if k in args}
        elif kind == 'tool-result' and key in history_calls:
            cleaned['result'] = history_summary(event.get('result'), history_calls.pop(key))
        elif kind in ('knowledge-delivery', 'knowledge-undelivered') and isinstance(event.get('text'), str):
            parts = event['text'].split('\n')
            if len(parts) == 3:
                try:
                    body = json.loads(parts[1])
                except ValueError:
                    body = None
                public = _without_private(body)
                if public != body:
                    parts[1] = json.dumps(public, separators=(',', ':'), ensure_ascii=False)
                    cleaned['text'] = '\n'.join(parts)
        if cleaned != event:
            line = (json.dumps(cleaned, separators=(',', ':'), ensure_ascii=False) + '\n').encode()
        yield line, cleaned


def _cut_log(operations: list[dict], lines: list[tuple[bytes, dict | None]]) -> list[bytes]:
    """Keep answered calls from the selected operations and intervening public calls, through the last answer read
    for a selected operation: its terminal collection, after any earlier `pending` one."""
    lines = list(_scrub_log(lines))
    wanted = {operation['id'] for operation in operations}
    rejected = set()
    end = -1
    for index, (_, event) in enumerate(lines):
        if event is not None and event.get('type') == 'tool-result':
            named = _result(event.get('result')).get('operation_id')
            if isinstance(named, str):
                if named not in wanted:
                    rejected.add((event.get('request_id'), event.get('tool_call_id')))
                else:
                    end = index
    kept = lines[:end + 1]
    closed = {(e.get('request_id'), e.get('tool_call_id')) for _, e in kept
              if e and e.get('type') in ('tool-result', 'tool-refused')}
    output = []
    for line, event in kept:
        if event and event.get('type') in ('tool-start', 'tool-result', 'tool-refused'):
            identity = (event.get('request_id'), event.get('tool_call_id'))
            if identity in rejected or identity not in closed:
                continue
        output.append(line)
    return output


def _frozen(run: Path, actor_id: str) -> tuple[str, dict[str, bytes]]:
    """The actor's directory name and the frozen inputs and guard files a window copies, each checked
    against the frozen manifest's digest where it names one."""
    directory = run/'actors'/actor_id
    if directory.is_symlink() or not directory.is_dir():
        raise SnapshotError(f'{directory}: no actor directory')
    path = directory/'frozen.json'
    manifest = _file(path)
    frozen = _json(manifest, str(path))
    if (not isinstance(frozen, dict) or frozen.get('schema') != FROZEN_SCHEMA or frozen.get('actor_id') != actor_id
            or not isinstance(frozen.get('files'), dict)):
        raise SnapshotError(f'{path}: unsupported frozen manifest; expected {FROZEN_SCHEMA}')
    board = frozen['files'].get(PRIVATE_FROZEN_INPUT)
    if not isinstance(board, str) or hashlib.sha256(_file(directory/PRIVATE_FROZEN_INPUT)).hexdigest() != board:
        raise SnapshotError(f'{directory/PRIVATE_FROZEN_INPUT}: not bound by the frozen manifest')
    files = {'frozen.json': manifest}
    for name in dict.fromkeys((*FROZEN_INPUTS, *SECRET_FILES)):
        digest = frozen['files'].get(name)
        if digest is None and name in FROZEN_INPUTS:
            raise SnapshotError(f'{path}: the frozen manifest does not bind {name}')
        if digest is None and not (directory/name).exists():
            continue
        data = _file(directory/name)
        if digest is not None and hashlib.sha256(data).hexdigest() != digest:
            raise SnapshotError(f'{directory/name}: SHA-256 differs from the frozen manifest')
        files[name] = data
    return actor_id, files


@dataclass(frozen=True)
class Staged:
    directory: Path
    session_id: str
    actor_id: str
    first: int
    last: int
    operations: tuple[dict, ...]
    frames: tuple[str, ...]  # frames placed
    evicted: tuple[str, ...]  # frames the window names that were evicted (never covered)
    missing: tuple[str, ...]  # frames the window names that could not be read

    @property
    def verified_last(self) -> int:
        unavailable = set(self.evicted) | set(self.missing)
        for operation in self.operations:
            if unavailable.intersection(operation['frames']):
                return operation['seq'] - 1
        return self.last


def _place_frame(source: Path, dest: Path, digest: object) -> bool:
    """Link or copy one frame, never over an existing file, and check its recorded digest."""
    try:
        os.link(source, dest)
    except FileNotFoundError:
        return False
    except FileExistsError:
        raise
    except OSError:
        try:
            with source.open('rb') as reading, dest.open('xb') as writing:
                shutil.copyfileobj(reading, writing)
        except FileNotFoundError:
            return False
    if hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
        raise SnapshotError(f'{source}: SHA-256 differs from the recorded source metadata')
    return True


def _write_new(path: Path, data: bytes) -> None:
    with path.open('xb') as stream:
        stream.write(data)
    path.chmod(0o600)


def stage_window(model: ReadModel, run: Path, parent: Path, actor_id: str, first: int, last: int) -> Staged:
    """Stage one actor's operations `first`..`last` (canonical `op_seq`, inclusive, all at or before the
    op cursor) as `parent/<run's name>`. The target must not exist; it is built in a hidden sibling and renamed."""
    run, parent = Path(run), Path(parent)
    target = parent/run.name
    if target.exists() or target.is_symlink():
        raise SnapshotError(f'{target}: staging target must not exist')
    position = model.position()
    if position is None or last > position.op_cursor:
        raise SnapshotError('a window may not pass the read model\'s op cursor')
    operations, sources = model.window_rows(actor_id, first, last)
    if not operations:
        raise SnapshotError(f'actor {actor_id} has no operation in [{first}, {last}]')
    ordinal = actor_id_ordinal(actor_id, error=SnapshotError)
    _, files = _frozen(run, actor_id)
    actor = run/'actors'/actor_id
    private_notes = set()
    frozen = _json(files['frozen.json'], str(actor/'frozen.json'))['files']
    for name in NOTES_FILES:
        path = actor/name
        if name in frozen or path.exists() or path.is_symlink():
            data = _file(path)
            if hashlib.sha256(data).hexdigest() != frozen.get(name):
                raise SnapshotError(f'{path}: not bound by the frozen manifest')
            private_notes.update(notes_text(_json(data, str(path))))
    lines = _host(model, actor/'host.jsonl', actor_id, first, last)
    log = _cut_log(operations, lines)
    captured = {name: _file(run/name) for name in RUN_FILES if (run/name).exists()}
    partial = parent/f'.{run.name}.window-{uuid.uuid4().hex[:8]}'
    placed, evicted, missing = [], [], []
    examined = set()
    try:
        partial.mkdir(mode=0o700)
        (partial/'sources').mkdir(mode=0o700)
        (partial/'actors'/actor_id).mkdir(parents=True, mode=0o700)
        with closing(sqlite3.connect(partial/STORE)) as db:
            db.executescript(_STAGED_SCHEMA)
            db.executemany('INSERT INTO metadata VALUES(?,?)', [
                ('schema', json.dumps(STAGED_SCHEMA)), ('session', json.dumps(position.session))])
            db.execute('INSERT INTO actors VALUES(?,?,?,?)', (actor_id, ordinal, '-', 'quiescent'))
            for o in operations:
                db.execute('INSERT INTO operations VALUES(?,?,?,?,?,?,?,?,?,1)',
                           (o['seq'], o['id'], o['actor'], o['kind'], o['created_wall'], o['deadline'], o['input_json'],
                            o['final_json'], o['status']))
            for o in operations:
                for number, frame in enumerate(o['frames']):
                    if frame not in examined:
                        examined.add(frame)
                        row = sources.get(frame)
                        if row is None:
                            missing.append(frame)
                        else:
                            state = row['state']
                            if state == 'retained':
                                digest = _json(row['metadata'].encode(), f'source {frame}').get('sha256')
                                if _place_frame(run/'sources'/f'{frame}.png', partial/'sources'/f'{frame}.png', digest):
                                    placed.append(frame)
                                else:
                                    # Only a committed tombstone distinguishes eviction from missing bytes.
                                    state = 'evicted' if committed_source_state(run, frame) == 'evicted' else 'retained'
                                    (missing if state == 'retained' else evicted).append(frame)
                            else:
                                evicted.append(frame)
                            db.execute('INSERT INTO sources VALUES(?,?,?,?,?,?)',
                                       (frame, row['op_seq'], row['created_wall'], row['metadata'], row['bytes'], state))
                    db.execute('INSERT INTO native_intents VALUES(?,?,?,NULL,?,?)',
                               (f'{o["id"]}-{number}', o['id'], o['seq'], frame, '{}'))
            db.commit()
        for name, data in files.items():
            _write_new(partial/'actors'/actor_id/name, data)
        _write_new(partial/'actors'/actor_id/'host.jsonl', b''.join(log))
        if private_notes:
            _write_new(partial/'actors'/actor_id/NOTES_GUARD, json.dumps(sorted(private_notes)).encode())
        for name, data in captured.items():
            _write_new(partial/name, data)
        partial.rename(target)
    except BaseException as exc:
        shutil.rmtree(partial, ignore_errors=True)
        if isinstance(exc, OSError):
            raise SnapshotError(f'{target}: staging failed: {exc}') from exc
        raise
    return Staged(target, position.session, actor_id, first, last, tuple(operations), tuple(dict.fromkeys(placed)),
                  tuple(dict.fromkeys(evicted)), tuple(dict.fromkeys(missing)))
