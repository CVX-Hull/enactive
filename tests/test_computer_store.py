"""SQLite and filesystem acceptance for the continuous-play mechanical store."""
import fcntl
import hashlib
import json
from pathlib import Path
import sqlite3
import threading
import time

import pytest

from harness.computer import store as store_module
from harness.computer.protocol import OPERATION_SCHEMA, ControlError, read_json
from harness.computer.store import (
    STORE_CLOSING_MARKER, STORE_READ_LOCK, STORE_SCHEMA, STORE_USER_VERSION, WAL_JOURNAL_SIZE_LIMIT,
    SessionStore,
)
from harness.finish_up import CAUSE_DISK_PRESSURE, FINISH_UP_SCHEMA, read_finish_up_request

SESSION = 'a' * 32
PNG = b'\x89PNG\r\n\x1a\nfixture original pixels'
ACTOR = 'actor-1'


@pytest.fixture
def make_store(tmp_path):
    stores = []

    def make(**policy):
        storage = dict(finish_bytes=0, recent_frame_seconds=10, pin_all_frames=False)
        store = SessionStore(tmp_path, SESSION, dict(storage, **policy))
        store.add_actor(ACTOR, 'actor-token-hash')
        stores.append(store)
        return store

    yield make
    for store in stores:
        store.close()


def begin(store, n, *, created=100):
    operation = dict(schema=OPERATION_SCHEMA, operation_id=f'{n:032x}', session=SESSION,
                     actor_id=ACTOR, kind='observe', created_wall=created, receipts=[], source=None,
                     storage=store.storage, reason='', handoff=None)
    operation['seq'] = store.begin(operation, [], deadline=500.)
    return operation


def receipt(native_id, frame=None, disposition='delivered'):
    return dict(schema='computer-receipt/2', id=native_id, session=SESSION, frame=frame,
                disposition=disposition, emitted_events=0, reason='Original receipt')


def capture(store, operation, n, *, received=100):
    metadata = dict(schema='computer-source/1', source_id=f'{SESSION}-{n}', session=SESSION,
                    capture_id=n, sha256=hashlib.sha256(PNG).hexdigest(), media_type='image/png',
                    presented_ms=1000, received_wall=received, width=1, height=1,
                    window_width=1, window_height=1, viewport=[0, 0, 1, 1])
    return store.put_source(metadata, PNG, ACTOR, operation['seq'])['source_id']


def test_v3_schema_ordinals_and_sqlite_configuration(make_store):
    store = make_store()
    db = store.connection
    assert STORE_SCHEMA == 'computer-session/3'
    assert dict(db.execute('SELECT key,value FROM metadata')) == {
        'schema': '"computer-session/3"', 'session': '"' + SESSION + '"',
        'storage': '{"finish_bytes":0,"recent_frame_seconds":10,"pin_all_frames":false}',
    }
    assert STORE_USER_VERSION == db.execute('PRAGMA user_version').fetchone()[0] == 3
    assert db.execute("SELECT name FROM sqlite_master WHERE name IN ('resources', 'idx_sources_eviction')").fetchall() == []
    assert db.execute("SELECT name FROM sqlite_master WHERE name='idx_sources_state_op_seq'").fetchone() is not None
    for pragma, value in [('foreign_keys', 1), ('journal_mode', 'wal'), ('synchronous', 2),
                          ('journal_size_limit', WAL_JOURNAL_SIZE_LIMIT),
                          ('wal_autocheckpoint', 1000), ('busy_timeout', 250)]:
        assert db.execute(f'PRAGMA {pragma}').fetchone() == (value,)
    indexes = dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='index' AND tbl_name='native_intents'"))
    assert '(op_seq)' in indexes['idx_native_intents_op_seq']
    assert 'WHERE receipt IS NULL' in indexes['idx_native_intents_unreceipted']
    with pytest.raises(ControlError):
        store.add_actor('actor-02', 'other-token')
    store.set_actor_stage(ACTOR, 'quiescent')
    store.add_actor('actor-1024', 'other-token')
    assert db.execute('SELECT id, ordinal FROM actors ORDER BY ordinal').fetchall() == [
        (ACTOR, 1), ('actor-1024', 1024)]


def test_sparse_prefix_advances_on_durable_late_collection_without_new_operation(make_store):
    store = make_store()
    first, second, third = [begin(store, n) for n in range(1, 4)]
    native = f'{2:032x}'
    store.native_intent(second['operation_id'], native, 'observe', None)
    source_id = capture(store, second, 2)
    assert store.finish(dict(first, status='completed')) == 1
    assert store.finish(dict(second, status='completed')) == 1
    assert store.finish(dict(third, status='refused')) == 1
    assert store.operation_seq(third['operation_id']) == 3
    assert store.connection.execute('SELECT settled FROM operations ORDER BY seq').fetchall() == [(1,), (0,), (1,)]
    assert store.connection.execute(
        "SELECT json_extract(final_json,'$.seq'),json_extract(final_json,'$.settled_through') "
        'FROM operations ORDER BY seq').fetchall() == [(1, 1), (2, 1), (3, 1)]

    frame = {'capture_id': 2}
    original = receipt(native, frame)
    with pytest.raises(ControlError, match='durable source'):
        store.record_collection(native, original, None)
    assert store.settled_through() == 1
    store.record_collection(native, original, source_id)
    store.record_collection(native, original, source_id)
    assert store.settled_through() == 3
    assert store.operation(second['operation_id'])['receipts'] == [original]
    assert store.connection.execute('SELECT source FROM collections').fetchall() == [(source_id,)]
    assert store.connection.execute('SELECT source FROM native_intents').fetchall() == [(source_id,)]
    assert store.connection.execute("SELECT 1 FROM frame_pins WHERE owner_kind='in_flight'").fetchone() is None


def test_unknown_status_never_settles_even_when_original_delivery_later_arrives(make_store):
    store = make_store()
    operation = begin(store, 1)
    native = f'{1:032x}'
    store.native_intent(operation['operation_id'], native, 'observe', None)
    store.native_result(native, receipt(native, disposition='unknown'), None)
    assert store.native_records(operation['operation_id']) == [(native, None)]
    store.finish(dict(operation, status='unknown'))
    store.record_collection(native, receipt(native), None)
    assert store.settled_through() == 0
    assert not store.deliveries_settled()


KEY = dict(type='key', key='a', modifiers=[])


def begin_input(store, n, actions):
    operation = dict(schema=OPERATION_SCHEMA, operation_id=f'{n:032x}', session=SESSION, actor_id=ACTOR,
                     kind='input', created_wall=100, receipts=[], source=None, storage=store.storage,
                     reason='', handoff=None)
    operation['seq'] = store.begin(operation, actions, deadline=500.)
    return operation


@pytest.mark.parametrize('case,expected', [
    # Delivered, delivered (with a wait between them proven elapsed), then a request with no receipt.
    ('unreceipted', dict(actions=4, delivered=3, remaining='unresolved', reason=store_module.CUSTODY_ENDED_REASON)),
    # Every native request is durable before publication: no intent means never attempted.
    ('no-intent', dict(actions=4, delivered=3, remaining='not_attempted', reason=store_module.CUSTODY_ENDED_REASON)),
    ('rejected', dict(actions=4, delivered=3, remaining='refused', reason='Original receipt')),
])
def test_an_unfinished_input_reports_the_durable_delivered_prefix(make_store, case, expected):
    """I2: a custodian that ended before finalizing leaves the prefix its native receipts prove, never None."""
    store = make_store()
    operation = begin_input(store, 1, [KEY, dict(type='wait', seconds=.1), KEY, KEY])
    for index, native in ((0, '1' * 32), (2, '2' * 32)):
        store.native_intent(operation['operation_id'], native, 'input', index)
        store.native_result(native, receipt(native), None)
    if case != 'no-intent':
        store.native_intent(operation['operation_id'], '3' * 32, 'input', 3)
    if case == 'rejected':
        store.native_result('3' * 32, receipt('3' * 32, disposition='rejected'), None)
    value = store.operation(operation['operation_id'], ACTOR)
    assert (value['status'], value['delivery']) == ('pending', expected)
    assert value['observation'] == dict(status='skipped', reason='Delivery ended before observation')
    assert store.connection.execute('SELECT final_json FROM operations').fetchone() == (None,)


def test_an_unfinished_fully_delivered_input_reports_its_unresolved_observation(make_store):
    store = make_store()
    operation = begin_input(store, 1, [KEY, dict(type='wait', seconds=.1)])
    store.native_intent(operation['operation_id'], '1' * 32, 'input', 0)
    store.native_result('1' * 32, receipt('1' * 32), None)
    store.native_intent(operation['operation_id'], '2' * 32, 'observe', None)
    value = store.operation(operation['operation_id'], ACTOR)
    assert value['delivery'] == dict(actions=2, delivered=2, remaining='none', reason=None)
    assert value['observation'] == dict(status='unresolved', reason=store_module.CUSTODY_ENDED_REASON)


def test_late_collection_resolves_the_effective_observation_and_keeps_the_original_outcome(make_store):
    """I2: a frame collected after the final record makes the observation captured; status and reason stay."""
    store = make_store()
    operation = begin(store, 1)
    native = f'{1:032x}'
    store.native_intent(operation['operation_id'], native, 'observe', None)
    unresolved = dict(status='unresolved', reason='Native receive failed: Native channel EOF')
    final = dict(operation, status='unknown', reason=unresolved['reason'], delivery=None, observation=unresolved)
    store.finish(final)
    assert store.operation(operation['operation_id'])['observation'] == unresolved
    source_id = capture(store, operation, 1)
    store.record_collection(native, receipt(native, {'capture_id': 1}), source_id)
    value = store.operation(operation['operation_id'])
    assert value['observation'] == dict(status='captured', reason=None)
    assert (value['status'], value['reason']) == ('unknown', unresolved['reason'])
    assert value['source']['source_id'] == source_id
    # The stored final record is the original outcome, unchanged by the read.
    stored = json.loads(store.connection.execute('SELECT final_json FROM operations').fetchone()[0])
    assert stored['observation'] == unresolved


def test_wal_truncate_is_nonblocking_under_reader_and_seal_waits_for_shared_lock(make_store):
    store = make_store()
    marker = store.directory / STORE_CLOSING_MARKER
    seals = []
    writer = threading.Thread(target=lambda: seals.append(store.seal_and_close()))
    with (store.directory / STORE_READ_LOCK).open('rb') as lock:
        fcntl.flock(lock, fcntl.LOCK_SH)
        reader = sqlite3.connect(store.path)
        try:
            reader.execute('BEGIN')
            assert reader.execute('SELECT COUNT(*) FROM operations').fetchone() == (0,)
            begin(store, 1)
            assert store.wal_bytes() > 0
            started = time.monotonic()
            result = store.checkpoint_wal()
            assert time.monotonic() - started < .25
            assert result is None or result[0] == 1
            assert store.connection.execute('PRAGMA busy_timeout').fetchone() == (250,)
            begin(store, 2)
            writer.start()
            deadline = time.monotonic() + 2
            while not marker.exists() and time.monotonic() < deadline:
                time.sleep(.001)
            assert read_json(marker) == dict(schema='computer-store-closing/1', session=SESSION)
            assert writer.is_alive()
        finally:
            reader.close()
    writer.join(2)
    assert not writer.is_alive()
    assert seals == [dict(session=SESSION, sealed=True, settled_through=0, wal_bytes=0)]
    assert store.wal_bytes() == 0 and not marker.exists()
    with sqlite3.connect(f'{store.path.as_uri()}?mode=ro', uri=True) as offline:
        assert offline.execute('SELECT sealed FROM session_state').fetchone() == (1,)


def test_pin_and_eviction_begin_immediate_and_pin_cannot_cross_tombstone(make_store, monkeypatch):
    store = make_store(finish_bytes=1)
    op = begin(store, 1)
    identity = capture(store, op, 1)
    path = store.source_status(identity)['path']
    store.finish(dict(op, status='completed'))
    store.release_pin('latest_view', ACTOR)
    statements = []
    store.connection.set_trace_callback(statements.append)
    assert store.acquire_pin('board', 'entry', identity) == 'retained'
    assert store.evict_oldest_unpinned(200, free_bytes_fn=lambda _: 0)['evicted_count'] == 0
    assert path.exists()
    assert statements.count('BEGIN IMMEDIATE') == 2
    store.release_pin('board', 'entry', identity)

    original_unlink = Path.unlink

    def unlink(candidate, *args, **kwargs):
        if candidate == path:
            # The state and amendment are visible from another connection
            # before the PNG is touched, and a new pin must refuse.
            with sqlite3.connect(store.path) as reader:
                assert reader.execute('SELECT state FROM sources').fetchone() == ('evicted',)
                assert reader.execute('SELECT kind FROM changes').fetchone() == ('evict_source',)
            assert store.acquire_pin('board', 'racing-entry', identity) == 'evicted'
        original_unlink(candidate, *args, **kwargs)

    monkeypatch.setattr(Path, 'unlink', unlink)
    assert store.evict_oldest_unpinned(200, free_bytes_fn=lambda _: 0)['evicted_count'] == 1
    assert not path.exists()
    assert store.read_source_bytes(identity)[0] == 'evicted'
    assert store.source_status(identity)['metadata']['sha256'] == hashlib.sha256(PNG).hexdigest()


def test_eviction_waits_for_competing_pin_commit(make_store):
    store = make_store(finish_bytes=1)
    op = begin(store, 1)
    identity = capture(store, op, 1)
    store.finish(dict(op, status='completed'))
    store.release_pin('latest_view', ACTOR)
    entered = threading.Event()
    store.connection.set_trace_callback(lambda sql: entered.set() if sql == 'BEGIN IMMEDIATE' else None)
    reports = []
    worker = threading.Thread(target=lambda: reports.append(store.evict_oldest_unpinned(200, free_bytes_fn=lambda _: 0)))
    with sqlite3.connect(store.path) as other:
        other.execute('BEGIN IMMEDIATE')
        other.execute('INSERT INTO frame_pins VALUES(?,?,?,NULL)', ('curator', 'active-window', identity))
        worker.start()
        assert entered.wait(1)
        assert worker.is_alive()
    worker.join(1)
    assert reports[0]['evicted_count'] == 0
    assert store.source_status(identity)['state'] == 'retained'


def test_retention_uses_sequence_and_protects_recent_unsettled_and_all_active_pins(make_store):
    store = make_store(finish_bytes=2)
    first, second, pinned, recent, unresolved, after_gap = [begin(store, n) for n in range(1, 7)]
    replicas = [capture(store, op, n, received=created) for op, n, created in zip(
        (first, second, pinned, recent, unresolved, after_gap), range(1, 7), (105, 101, 100, 197, 100, 100), strict=True)]
    older_seq, older_wall, board, fresh, pending, stranded = replicas
    for op in (first, second, pinned, recent, after_gap):
        store.finish(dict(op, status='completed'))
    assert store.settled_through() == 4
    store.release_pin('latest_view', ACTOR)
    store.acquire_pin('board', 'tip', board)
    store.acquire_pin('board', 'expired', older_seq, expires_at=200)

    def measured(_):
        path = store.directory / 'sources' / (older_seq + '.png')
        return store.wal_bytes() + (0 if path.exists() else 2)

    report = store.evict_oldest_unpinned(200, free_bytes_fn=measured)
    assert report['available_bytes'] == 2 and report['evicted_count'] == 1 and report['finish_up_id'] is None
    assert store.source_status(older_seq)['state'] == 'evicted'
    assert store.source_status(older_wall)['state'] == 'retained'
    report = store.evict_oldest_unpinned(200, free_bytes_fn=lambda _: 0)
    assert report['evicted_count'] == 1
    assert store.source_status(older_wall)['state'] == 'evicted'
    assert all(store.source_status(identity)['state'] == 'retained' for identity in (board, fresh, pending, stranded))
    request = read_finish_up_request(store.directory, SESSION)
    assert request['schema'] == FINISH_UP_SCHEMA and request['cause'] == CAUSE_DISK_PRESSURE
    assert request['finish_up_id'] == report['finish_up_id']


def test_pressure_between_floor_and_finish_evicts_before_requesting_finish_up(make_store):
    store = make_store(finish_bytes=len(PNG) + 1000)
    operation = begin(store, 1)
    identity = capture(store, operation, 1)
    store.finish(dict(operation, status='completed'))
    store.release_pin('latest_view', ACTOR)
    path = store.source_status(identity)['path']

    def measured(_):
        return store.wal_bytes() + 10 + (0 if path.exists() else 10**9)

    report = store.evict_oldest_unpinned(200, free_bytes_fn=measured)
    assert report['evicted_count'] == 1 and report['finish_up_id'] is None
    assert store.source_status(identity)['state'] == 'evicted'
    assert read_finish_up_request(store.directory, SESSION) is None


def test_exhausted_eviction_requests_finish_up_once_and_reuses_it(make_store, monkeypatch):
    store = make_store(finish_bytes=100)
    first = store.evict_oldest_unpinned(200, free_bytes_fn=lambda _: 50)['finish_up_id']
    assert first == read_finish_up_request(store.directory, SESSION)['finish_up_id']
    monkeypatch.setattr(store_module, 'request_finish_up', lambda *_args, **_kwargs: pytest.fail('Finish-up requested twice'))
    assert store.evict_oldest_unpinned(201, free_bytes_fn=lambda _: 50)['finish_up_id'] == first


def test_study_flag_pins_pixels_permanently(make_store):
    store = make_store(pin_all_frames=True, finish_bytes=1)
    operation = begin(store, 1)
    identity = capture(store, operation, 1)
    store.finish(dict(operation, status='completed'))
    store.release_pin('latest_view', ACTOR)
    assert store.connection.execute('SELECT * FROM frame_pins').fetchall() == [
        ('study_pin_all', 'session', identity, None)]
    assert store.evict_oldest_unpinned(200, free_bytes_fn=lambda _: 0)['evicted_count'] == 0
    assert store.read_source_bytes(identity)[2] == PNG


def test_retries_interrupted_unlink_without_another_change_or_pressure(make_store, monkeypatch):
    store = make_store(finish_bytes=1)
    operation = begin(store, 1)
    identity = capture(store, operation, 1)
    path = store.source_status(identity)['path']
    store.finish(dict(operation, status='completed'))
    store.release_pin('latest_view', ACTOR)
    original_unlink = Path.unlink

    def unlink(candidate, *args, **kwargs):
        if candidate == path:
            raise PermissionError('fixture interrupted unlink')
        original_unlink(candidate, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, 'unlink', unlink)
        assert store.evict_oldest_unpinned(200, free_bytes_fn=lambda _: 0)['evicted_count'] == 1
    assert path.exists() and store.read_source_bytes(identity)[0] == 'evicted'
    assert store.evict_oldest_unpinned(201, free_bytes_fn=lambda _: 10**9)['evicted_count'] == 0
    assert not path.exists()
    assert store.connection.execute('SELECT COUNT(*) FROM changes').fetchone() == (1,)


@pytest.mark.parametrize('eviction_won', [False, True])
def test_enoent_rechecks_committed_state(make_store, monkeypatch, eviction_won):
    store = make_store(finish_bytes=1)
    operation = begin(store, 1)
    identity = capture(store, operation, 1)
    path = store.source_status(identity)['path']
    store.finish(dict(operation, status='completed'))
    store.release_pin('latest_view', ACTOR)
    original_open = Path.open

    def open_path(candidate, *args, **kwargs):
        if candidate == path:
            if eviction_won:
                store.evict_oldest_unpinned(200, free_bytes_fn=lambda _: 0)
            else:
                path.unlink()
        return original_open(candidate, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', open_path)
    state, metadata, png = store.read_source_bytes(identity)
    assert state == ('evicted' if eviction_won else 'missing')
    assert metadata['source_id'] == identity and png is None
