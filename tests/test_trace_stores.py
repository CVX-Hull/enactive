"""The bounded-page, crash-consistent readers of `computer-session/2` and `curator-drain-request/2` (#1191).

Each test drives a real `harness.computer.store.SessionStore` in this process and reads it back through
`harness.trace.snapshot`: two independent cursors, one short read transaction per poll, canonical
`operations.seq` order, settled-only changes, and the pixel re-check on a vanished file. No game, no provider.
"""
from __future__ import annotations

import fcntl
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import time

from PIL import Image
import pytest

from harness.computer.store import SessionStore
from harness.trace import snapshot
from harness.trace.snapshot import BoundExceeded, ReadModel, ReadRefused, SnapshotError, read_frame, read_page
from harness.trace.stores import (DRAIN_REQUEST_SCHEMA, STORE_CLOSING_MARKER, STORE_READ_LOCK, SealedStoreError,
                                  read_drain_request, write_drain_request)

SESSION = 'a' * 32


def png(color) -> bytes:
    stream = io.BytesIO()
    Image.new('RGB', (4, 4), color).save(stream, format='PNG')
    return stream.getvalue()


class Run:
    """A live run directory with a real custodian store, written the way the custodian writes it."""

    def __init__(self, root: Path, session: str = SESSION):
        self.directory = root/'run'
        self.directory.mkdir()
        self.store = SessionStore(self.directory, session)
        self.session, self.count, self.wall = session, 0, 1000.0
        self.actors: set[str] = set()

    def actor(self, actor_id: str) -> None:
        if actor_id not in self.actors:
            self.store.add_actor(actor_id, hashlib.sha256(actor_id.encode()).hexdigest())
            self.actors.add(actor_id)

    def begin(self, actor_id: str = 'actor-1', *, frame: bool = False, wall: float | None = None) -> tuple[int, str, str | None]:
        """An unsettled operation, with a frame named by a received native intent when asked."""
        self.actor(actor_id)
        self.count += 1
        identity = f'op-{self.count}'
        self.wall += 1
        seq = self.store.begin(dict(operation_id=identity, actor_id=actor_id, kind='observe',
                                    created_wall=self.wall if wall is None else wall), [], deadline=1e12)
        source_id = None
        if frame:
            source_id = f'{self.session}-{self.count}'
            data = png((self.count * 11 % 256, 0, 0))
            (self.directory/'sources'/f'{source_id}.png').write_bytes(data)
            meta = json.dumps(dict(source_id=source_id, sha256=hashlib.sha256(data).hexdigest()))
            with self.store.connection:
                self.store.connection.execute('INSERT INTO sources(id,op_seq,created_wall,metadata,bytes) VALUES(?,?,?,?,?)',
                                              (source_id, seq, self.wall, meta, len(data)))
                self.store.connection.execute(
                    "INSERT INTO native_intents(id,operation,op_seq,request_kind,receipt,source,timing) "
                    "VALUES(?,?,?,'observe','{}',?,'{}')",
                    (f'n-{self.count}', identity, seq, source_id))
        return seq, identity, source_id

    def finish(self, identity: str, actor_id: str = 'actor-1') -> int:
        return self.store.finish(dict(operation_id=identity, actor_id=actor_id, status='completed'))

    def settle(self, actor_id: str = 'actor-1', **kwargs) -> tuple[int, str, str | None]:
        seq, identity, source_id = self.begin(actor_id, **kwargs)
        self.finish(identity, actor_id)
        return seq, identity, source_id

    def evict(self, source_id: str, *, unlink: bool = True) -> int:
        """The custodian's tombstone: state and change row in one write transaction, then the unlink."""
        with self.store.connection:
            seq = self.store.connection.execute('SELECT op_seq FROM sources WHERE id=?', (source_id,)).fetchone()[0]
            self.store.connection.execute("UPDATE sources SET state='evicted' WHERE id=?", (source_id,))
            self.store.connection.execute("INSERT INTO changes(kind,source_id,op_seq,changed_wall,detail_json) "
                                          "VALUES('evict_source',?,?,?,'{}')", (source_id, seq, time.time()))
        if unlink:
            (self.directory/'sources'/f'{source_id}.png').unlink()
        return seq

    def model(self, name: str = 'model.sqlite3') -> ReadModel:
        return ReadModel(self.directory.parent/name)


@pytest.fixture
def run(tmp_path):
    handle = Run(tmp_path)
    yield handle
    handle.store.connection.close()


def states(model: ReadModel) -> dict[str, str]:
    return dict(model.db.execute('SELECT id, state FROM sources'))


# ------------------------------------------------------------------------------- the two cursors


def test_op_cursor_reads_one_bounded_page_per_poll_in_canonical_seq_order_not_wall_order(run):
    for walls in (50., 40., 30., 20., 10., 5., 1.):  # a wall clock that steps back on every operation
        run.settle(wall=walls)
    model = run.model()
    seen = []
    for _ in range(4):
        position = snapshot.poll(run.directory, model, op_page_limit=3)
        seen.append(position.op_cursor)
    assert seen == [3, 6, 7, 7]  # at most 3 operations a poll, then nothing new
    assert [row[0] for row in model.db.execute('SELECT seq FROM operations ORDER BY seq')] == list(range(1, 8))
    assert model.position().last_operation == dict(actor_id='actor-1', op_seq=7, operation='op-7')


def test_a_page_never_exceeds_either_limit_and_unsettled_operations_never_block_or_enter_one(run):
    run.settle()
    run.settle()
    _, pending, _ = run.begin()  # op 3 is unsettled
    _, later, _ = run.begin()
    run.finish(later)  # op 4 is finished, but settled_through stays below the unsettled op 3
    page = read_page(run.directory, op_page_limit=10, change_page_limit=10)
    assert (page.settled_through, [o['seq'] for o in page.operations]) == (2, [1, 2])
    run.finish(pending)
    page = read_page(run.directory, 2, 0, op_page_limit=10)
    assert (page.settled_through, [o['seq'] for o in page.operations]) == (4, [3, 4])
    assert len(read_page(run.directory, op_page_limit=1).operations) == 1


def test_restart_with_a_backlog_larger_than_one_page_resumes_one_page_per_poll_with_no_duplicates(run, tmp_path):
    for _ in range(9):
        run.settle()
    model = run.model()
    assert snapshot.poll(run.directory, model, op_page_limit=2).op_cursor == 2
    model.close()
    restarted = run.model()  # the runner restarted: the cursors come from the committed read model
    assert restarted.cursors() == (2, 0)
    cursors = []
    for _ in range(5):
        cursors.append(snapshot.poll(run.directory, restarted, op_page_limit=2).op_cursor)
    assert cursors == [4, 6, 8, 9, 9]
    assert restarted.db.execute('SELECT COUNT(*), COUNT(DISTINCT seq) FROM operations').fetchone() == (9, 9)


def test_a_crash_between_reading_a_page_and_committing_it_reads_the_same_page_again(run):
    for _ in range(4):
        run.settle(frame=True)
    model = run.model()
    first = read_page(run.directory, *model.cursors(), op_page_limit=2)
    # The runner died before `apply`: nothing is committed, the next read is the same page.
    again = read_page(run.directory, *model.cursors(), op_page_limit=2)
    assert [o['seq'] for o in first.operations] == [o['seq'] for o in again.operations] == [1, 2]
    # Dying inside the materializing transaction rolls the page and both cursors back together.
    real = model.db
    model.db = _Dying(real, 'INSERT INTO cursors')
    with pytest.raises(RuntimeError):
        model.apply(first)
    model.db = real
    assert not real.in_transaction
    assert real.execute('SELECT COUNT(*) FROM operations').fetchone() == (0,) and model.cursors() == (0, 0)
    model.apply(first)
    model.apply(read_page(run.directory, *model.cursors(), op_page_limit=2))
    assert model.db.execute('SELECT COUNT(*), COUNT(DISTINCT seq) FROM operations').fetchone() == (4, 4)
    assert model.cursors() == (4, 0)


class _Dying:
    """A connection that fails on the statement beginning with `trigger`, for a crash inside a transaction."""

    def __init__(self, db, trigger):
        self.db, self.trigger = db, trigger

    def execute(self, sql, *args):
        if sql.startswith(self.trigger):
            raise RuntimeError('killed while committing the cursors')
        return self.db.execute(sql, *args)

    def __getattr__(self, name):
        return getattr(self.db, name)


def test_a_stale_page_is_refused_so_cursors_never_move_backwards_or_skip(run):
    for _ in range(3):
        run.settle()
    model = run.model()
    first = read_page(run.directory, 0, 0, op_page_limit=1)
    model.apply(first)
    with pytest.raises(SnapshotError, match='other cursors'):
        model.apply(first)  # the same page twice would duplicate or skip


# ------------------------------------------------------------------------------- amendments


def test_evict_source_updates_already_paged_frames_even_when_no_new_operation_arrives(run):
    _, _, source = run.settle(frame=True)
    model = run.model()
    snapshot.poll(run.directory, model)
    assert states(model) == {source: 'retained'}
    run.evict(source)
    position = snapshot.poll(run.directory, model)  # zero new operations, one new change
    assert (position.op_cursor, position.change_cursor) == (1, 1)
    assert states(model) == {source: 'evicted'}


def test_evict_source_ahead_of_the_op_cursor_is_a_safe_no_op_the_later_page_reads_directly(run):
    sources = [run.settle(frame=True)[2] for _ in range(3)]
    run.evict(sources[2])  # the third frame is tombstoned before op_cursor has paged its operation
    model = run.model()
    snapshot.poll(run.directory, model, op_page_limit=1, change_page_limit=10)
    assert model.cursors() == (1, 1)  # the change was consumed ...
    assert states(model) == {sources[0]: 'retained'}  # ... as a no-op: that source is not materialized yet
    snapshot.poll(run.directory, model, op_page_limit=1, change_page_limit=10)
    snapshot.poll(run.directory, model, op_page_limit=1, change_page_limit=10)
    assert states(model) == {sources[0]: 'retained', sources[1]: 'retained', sources[2]: 'evicted'}


def test_change_pages_are_bounded_and_a_backlog_of_evictions_is_delivered_without_skips(run):
    sources = [run.settle(frame=True)[2] for _ in range(5)]
    model = run.model()
    snapshot.poll(run.directory, model)
    for source in sources[:4]:
        run.evict(source)
    seen = []
    for _ in range(5):
        position = snapshot.poll(run.directory, model, change_page_limit=1)
        seen.append(position.change_cursor)
    assert seen == [1, 2, 3, 4, 4]
    assert [states(model)[s] for s in sources] == ['evicted'] * 4 + ['retained']


def test_a_replayed_older_read_never_revives_an_evicted_source(run):
    _, _, source = run.settle(frame=True)
    stale = read_page(run.directory)  # read while the frame was still retained
    run.evict(source)
    model = run.model()
    model.apply(read_page(run.directory))  # the tombstone, read directly
    assert states(model) == {source: 'evicted'}
    model.db.execute('UPDATE cursors SET op_cursor=0, change_cursor=0')  # a restart replaying the first page
    model.apply(stale)
    assert states(model) == {source: 'evicted'}


# ------------------------------------------------------------------------------- pixels


def test_a_vanished_frame_is_evicted_only_when_the_committed_row_says_so_and_is_otherwise_missing(run):
    _, _, kept = run.settle(frame=True)
    _, _, tombstoned = run.settle(frame=True)
    _, _, lost = run.settle(frame=True)
    run.evict(tombstoned)
    (run.directory/'sources'/f'{lost}.png').unlink()  # bytes gone with no tombstone: lost data
    assert read_frame(run.directory, kept).state == 'present'
    assert read_frame(run.directory, kept).data == (run.directory/'sources'/f'{kept}.png').read_bytes()
    assert read_frame(run.directory, tombstoned).state == 'evicted'
    assert read_frame(run.directory, lost).state == 'missing'
    assert read_frame(run.directory, 'no-such-frame').state == 'missing'
    with pytest.raises(SnapshotError, match='SHA-256'):
        read_frame(run.directory, kept, expected_sha256='0' * 64)


def test_the_recheck_never_blocks_the_closing_store_and_answers_missing_while_it_cannot_be_read(run):
    _, _, tombstoned = run.settle(frame=True)
    run.evict(tombstoned)
    (run.directory/STORE_CLOSING_MARKER).write_text('{}')
    assert read_frame(run.directory, tombstoned).state == 'missing'  # never awards a frame it cannot verify


# ------------------------------------------------------------------------------- admission and closing


def test_a_read_needs_the_configured_lock_and_yields_to_the_closing_marker_and_an_exclusive_holder(run):
    (run.directory/STORE_CLOSING_MARKER).write_text('{}')
    with pytest.raises(ReadRefused) as refused:
        read_page(run.directory)
    assert refused.value.reason == 'closing'
    (run.directory/STORE_CLOSING_MARKER).unlink()
    with (run.directory/STORE_READ_LOCK).open('rb') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with pytest.raises(ReadRefused) as refused:
            read_page(run.directory)
        assert refused.value.reason == 'closing'
    (run.directory/STORE_READ_LOCK).unlink()
    with pytest.raises(ReadRefused) as refused:
        read_page(run.directory)
    assert refused.value.reason == 'no-read-lock'


def test_a_run_without_a_store_is_a_retryable_startup_wait_and_a_store_without_the_lock_is_permanent(tmp_path, monkeypatch):
    empty = tmp_path/'empty-run'
    empty.mkdir()
    with pytest.raises(ReadRefused) as refused:
        read_page(empty)
    assert refused.value.reason == 'no-store'
    (empty/snapshot.STORE).write_bytes(b'')
    with pytest.raises(ReadRefused) as refused:
        read_page(empty)
    assert refused.value.reason == 'no-read-lock'

    # Writer order: SessionStore publishes store-read.lock before sqlite3.connect creates session.sqlite3.
    ordered = tmp_path/'ordered-run'
    ordered.mkdir()
    seen_lock_before_connect = []
    real_connect = sqlite3.connect

    def checking_connect(path, *args, **kwargs):
        if Path(path) == ordered/snapshot.STORE:
            seen_lock_before_connect.append((ordered/STORE_READ_LOCK).is_file())
        return real_connect(path, *args, **kwargs)

    monkeypatch.setattr(sqlite3, 'connect', checking_connect)
    store = SessionStore(ordered, SESSION)
    try:
        assert seen_lock_before_connect == [True]
    finally:
        store.connection.close()

    # Reader TOCTOU: if lock and store both appear between the first open and lexists, admitted retries once.
    import os
    raced = tmp_path/'raced-run'
    raced.mkdir()
    real_open = os.open
    first = True

    def raced_open(path, flags, *args, **kwargs):
        nonlocal first
        if Path(path) == raced/STORE_READ_LOCK and first:
            first = False
            (raced/STORE_READ_LOCK).write_bytes(b'')
            (raced/snapshot.STORE).write_bytes(b'')
            raise FileNotFoundError(path)
        return real_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(os, 'open', raced_open)
    with snapshot.admitted(raced):
        pass


def test_the_read_closes_its_connection_and_releases_the_lock_before_close_out_truncates_the_wal(run):
    for _ in range(3):
        run.settle()
    read_page(run.directory)
    with (run.directory/STORE_READ_LOCK).open('rb') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)  # the reader holds nothing once it returns
    seal = run.store.seal_and_close()
    assert seal['wal_bytes'] == 0 and (run.directory/'session.sqlite3-wal').stat().st_size == 0 \
        if (run.directory/'session.sqlite3-wal').exists() else True
    page = read_page(run.directory, closed_store=True)
    assert page.sealed and page.settled_through == 3 and len(page.operations) == 3


def test_a_store_that_is_not_computer_session_2_is_refused_not_read(tmp_path):
    run = tmp_path/'run'
    run.mkdir()
    (run/STORE_READ_LOCK).touch()
    db = sqlite3.connect(run/'session.sqlite3')
    db.executescript('''CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE session_state(singleton INTEGER, session TEXT, settled_through INTEGER, sealed INTEGER);
        CREATE TABLE actors(id TEXT, ordinal INTEGER, stage TEXT); CREATE TABLE operations(seq INTEGER);
        CREATE TABLE native_intents(id TEXT); CREATE TABLE collections(native_id TEXT); CREATE TABLE sources(id TEXT);
        CREATE TABLE changes(seq INTEGER); PRAGMA user_version=1;''')
    db.executemany('INSERT INTO metadata VALUES(?,?)', [('schema', '"computer-session/1"'), ('session', f'"{SESSION}"')])
    db.execute('INSERT INTO session_state VALUES(1, ?, 0, 0)', (SESSION,))
    db.commit()
    db.close()
    with pytest.raises(SnapshotError, match='unsupported store'):
        read_page(run)


def test_a_read_that_passes_its_bound_is_cancelled_and_materializes_nothing(run):
    run.settle()
    with pytest.raises(BoundExceeded):
        read_page(run.directory, transaction_bound=0.0)
    model = run.model()
    assert model.cursors() == (0, 0)


# ------------------------------------------------------------------------------- curator-drain-request/2


def test_drain_request_2_is_a_bounded_settled_prefix_whatever_the_actor_count(tmp_path):
    path = tmp_path/'drain-request.json'
    last = dict(actor_id='actor-1024', op_seq=262144, operation='op-262144')
    value = write_drain_request(path, SESSION, 262144, last, 1.8e9)
    assert value == dict(schema=DRAIN_REQUEST_SCHEMA, session=SESSION, settled_through=262144, last_operation=last,
                         drain_deadline_wall=1.8e9)
    assert read_drain_request(path, SESSION) == value
    assert path.stat().st_size < 400  # constant in the number of actors
    write_drain_request(path, SESSION, 0, None, None)
    assert read_drain_request(path, SESSION)['last_operation'] is None
    assert read_drain_request(tmp_path/'absent.json', SESSION) is None


@pytest.mark.parametrize('change', [
    dict(schema='curator-drain-request/1'), dict(session='b' * 32), dict(settled_through=-1), dict(settled_through=True),
    dict(settled_through=2**53), dict(drain_deadline_wall=0), dict(drain_deadline_wall=float('inf')),
    dict(drain_deadline_wall=True), dict(last_operation=dict(actor_id='actor-001', op_seq=5, operation='op-5')),
    dict(last_operation=dict(actor_id='actor-1', op_seq=4, operation='op-4')),  # not the settled prefix's last
    dict(last_operation=dict(actor_id='actor-1', op_seq=5)), dict(last_operation=None),
    dict(actors=[]),
])
def test_drain_request_2_refuses_other_shapes_and_the_retired_actor_list(tmp_path, change):
    base = dict(schema=DRAIN_REQUEST_SCHEMA, session=SESSION, settled_through=5,
                last_operation=dict(actor_id='actor-1', op_seq=5, operation='op-5'), drain_deadline_wall=1.8e9)
    path = tmp_path/'drain-request.json'
    path.write_text(json.dumps(dict(base, **change)))
    with pytest.raises(SealedStoreError):
        read_drain_request(path, SESSION)
    path.write_text(json.dumps({k: v for k, v in base.items() if k != 'drain_deadline_wall'}))
    with pytest.raises(SealedStoreError):
        read_drain_request(path, SESSION)


def test_drain_request_2_must_be_a_regular_bounded_file(tmp_path):
    path = tmp_path/'drain-request.json'
    path.write_text(' ' * 5000)
    with pytest.raises(SealedStoreError, match='byte bound'):
        read_drain_request(path, SESSION)
    path.unlink()
    path.symlink_to(tmp_path/'elsewhere.json')
    with pytest.raises(SealedStoreError, match='regular file'):
        read_drain_request(path, SESSION)
