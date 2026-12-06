"""The deterministic 72-hour synthetic scale and integration fixture for cap-free continuous play (#1186, #1191).

One real `computer-session/2` `SessionStore` is filled in bulk batched SQLite transactions with 262,144 operations
(72 hours at one operation per ~1 s), 131,072 native publications and 1,024 actors `actor-1..actor-1024`, on a
synthetic clock. The real current producers then read it: the bounded-page reader, the curator runner and its
`curator-runner-status/3`, the lineage with its launch claim and `operational-notes-head/1`, the loopback spend
broker, and rolling Sleep. No game, no provider, no spend, no real sleeps.

Each test names the Section 5 verification checkpoint it covers.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sqlite3
import statistics
import time

import pytest

from harness.computer.store import SessionStore
from harness.curator.runner import LiveReader, Outcome, Runner, Settings
from harness.jsonio import canonical
from harness.trace import snapshot
from harness.trace.snapshot import ReadModel, read_page
from harness.trace.stores import STORE_CLOSING_MARKER, write_drain_request
from harness.watch_terminal import actor_id_ordinal, validate_sighting_order

SESSION = 'a' * 32
OPERATIONS = 262_144
ACTORS = 1024
PER_ACTOR = OPERATIONS // ACTORS  # 256: every actor owns one contiguous run of operations
PUBLICATIONS = OPERATIONS // 2  # one native publication on every second operation: 131,072
FRAME_EVERY = 64
WALL0 = 1_700_000_000.0  # the synthetic clock's origin; one operation is one synthetic second
METRICS: dict[str, object] = {}


def synthetic_wall(seq: int) -> float:
    return WALL0 + seq


@dataclass
class Big:
    directory: Path
    store: SessionStore
    build_seconds: float


def build_big_store(directory: Path) -> Big:
    """Fill the real store with the 72-hour run in a handful of bulk transactions."""
    began = time.perf_counter()
    store = SessionStore(directory, SESSION, dict(floor_bytes=0, finish_bytes=0, recent_frame_seconds=300,
                                                  pin_all_frames=False))
    from tests.test_evaluation_core import F, png_bytes

    pixels = png_bytes(F('in_play', 3600))
    digest = hashlib.sha256(pixels).hexdigest()
    for seq in range(FRAME_EVERY, OPERATIONS + 1, FRAME_EVERY):
        (directory / 'sources' / f'{SESSION}-{seq}.png').write_bytes(pixels)
    db = store.connection
    with db:
        db.executemany('INSERT INTO actors VALUES(?,?,?,?)', (
            (f'actor-{n}', actor_id_ordinal(f'actor-{n}'), f'{n:064x}', 'active' if n == ACTORS else 'quiescent')
            for n in range(1, ACTORS + 1)))
        db.executemany(
            'INSERT INTO operations(seq,id,actor,kind,created_wall,deadline,input_json,final_json,status,settled) '
            "VALUES(?,?,?,'observe',?,?,'[]',?,'completed',1)",
            ((seq, f'{seq:032x}', f'actor-{(seq - 1) // PER_ACTOR + 1}', synthetic_wall(seq), synthetic_wall(seq) + 30,
              canonical(dict(status='completed', seq=seq))) for seq in range(1, OPERATIONS + 1)))
        frames = [seq for seq in range(2, OPERATIONS + 1, 2)]
        db.executemany(
            'INSERT INTO sources(id,op_seq,created_wall,metadata,bytes) VALUES(?,?,?,?,?)',
            ((f'{SESSION}-{seq}', seq, synthetic_wall(seq),
              canonical(dict(source_id=f'{SESSION}-{seq}', sha256=digest, clock_label=None)), len(pixels))
             for seq in frames if seq % FRAME_EVERY == 0))
        db.executemany(
            'INSERT INTO native_intents(id,operation,op_seq,receipt,source,timing) VALUES(?,?,?,?,?,?)',
            ((f'{seq:032x}', f'{seq:032x}', seq, canonical(dict(id=f'{seq:032x}', disposition='delivered')),
              f'{SESSION}-{seq}' if seq % FRAME_EVERY == 0 else None, '{}') for seq in frames))
        db.execute('UPDATE session_state SET settled_through=?', (OPERATIONS,))
    db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    return Big(directory, store, time.perf_counter() - began)


@pytest.fixture(scope='module')
def big(tmp_path_factory):
    directory = tmp_path_factory.mktemp('seventy-two-hours').resolve()
    built = build_big_store(directory)
    METRICS['build_seconds'] = round(built.build_seconds, 2)
    yield built
    built.store.connection.close()


def median_seconds(call, repeats=15) -> float:
    samples = []
    for _ in range(repeats):
        began = time.perf_counter()
        call()
        samples.append(time.perf_counter() - began)
    return statistics.median(samples)


# ----------------------------------------------------------------------------------------- checkpoint 1


def test_the_synthetic_run_has_the_required_scale_and_actor_ordinals(big):
    db = sqlite3.connect(big.directory / 'session.sqlite3')
    try:
        counts = dict(
            operations=db.execute('SELECT COUNT(*), MAX(seq) FROM operations').fetchone(),
            publications=db.execute('SELECT COUNT(*) FROM native_intents WHERE receipt IS NOT NULL').fetchone()[0],
            actors=db.execute('SELECT COUNT(*), MIN(ordinal), MAX(ordinal) FROM actors').fetchone(),
            settled=db.execute('SELECT settled_through FROM session_state').fetchone()[0])
        names = [row[0] for row in db.execute('SELECT id FROM actors ORDER BY ordinal')]
    finally:
        db.close()
    assert counts['operations'] == (OPERATIONS, OPERATIONS) and counts['publications'] >= 131_072
    assert counts['actors'] == (1024, 1, 1024) and counts['settled'] == OPERATIONS
    assert names == [f'actor-{n}' for n in range(1, 1025)]  # numeric order: actor-10 follows actor-9
    assert names.index('actor-10') > names.index('actor-2')
    METRICS.update(operations=OPERATIONS, publications=counts['publications'], actors=1024)


def test_the_operations_page_is_a_primary_key_range_scan_never_a_history_scan(big):
    db = sqlite3.connect((big.directory / 'session.sqlite3').resolve().as_uri() + '?mode=ro', uri=True)
    try:
        plan = ' '.join(row[3] for row in db.execute(
            'EXPLAIN QUERY PLAN SELECT seq, id FROM operations WHERE seq > ? AND seq <= ? ORDER BY seq ASC LIMIT ?',
            (1, 2, 3)))
    finally:
        db.close()
    assert 'USING INTEGER PRIMARY KEY' in plan and 'SCAN' not in plan.replace('SEARCH', '')


def test_per_poll_cost_is_constant_early_and_late_including_a_restart_with_an_unread_backlog(big):
    early = median_seconds(lambda: read_page(big.directory, 0, 0))
    late = median_seconds(lambda: read_page(big.directory, OPERATIONS - 300, 0))
    middle = median_seconds(lambda: read_page(big.directory, OPERATIONS // 2, 0))
    page = read_page(big.directory, OPERATIONS - 300, 0)
    assert len(page.operations) == snapshot.DEFAULT_OP_PAGE_LIMIT and page.settled_through == OPERATIONS
    assert late <= 3 * early + 0.02 and middle <= 3 * early + 0.02  # constant, not proportional to history
    METRICS.update(early_poll_ms=round(early * 1000, 2), middle_poll_ms=round(middle * 1000, 2),
                   late_poll_ms=round(late * 1000, 2))
    # A restarted reader whose committed cursor trails the store by more than one page of each kind.
    model = ReadModel(big.directory.parent / 'restart-model.sqlite3')
    backlog = 1000
    with model.db:
        model.db.execute('INSERT INTO cursors VALUES(1,?,?,?,?,?)', (SESSION, OPERATIONS - backlog, 0, OPERATIONS - backlog, 0))
    reads, spent = [], []
    while model.cursors()[0] < OPERATIONS:
        began = time.perf_counter()
        before = model.cursors()
        position = snapshot.poll(big.directory, model, op_page_limit=256, change_page_limit=256)
        spent.append(time.perf_counter() - began)
        reads.append(position.op_cursor - before[0])
        assert reads[-1] <= 256
    assert reads == [256, 256, 256, 232] and max(spent) <= 3 * early + 0.05  # four bounded polls, no duplicates
    assert model.db.execute('SELECT COUNT(*), COUNT(DISTINCT seq) FROM operations').fetchone() == (backlog, backlog)
    model.close()


def run_status_probe(directory: Path, run_directory: Path | None = None, *, drain=None):
    settings = Settings(trigger_steps=PER_ACTOR, ceiling_steps=PER_ACTOR, poll_seconds=15, watch_seconds=3600,
                        op_page_limit=PER_ACTOR, change_page_limit=64)
    reader = LiveReader(run_directory or directory, directory, settings)
    return settings, reader


class Clock:
    """The synthetic clock: every reading is one synthetic second after the last, with no real sleeping."""

    def __init__(self):
        self.now = WALL0 + OPERATIONS + 10

    def time(self):
        self.now += 1
        return self.now

    monotonic = time


def make_runner(directory: Path, big: Big, session_call, **kwargs):
    directory.mkdir(parents=True)
    settings, reader = run_status_probe(directory, big.directory)
    return Runner(directory, SESSION, snapshot=reader, session_call=session_call, look=lambda: {},
                  settings=settings, clock=Clock(), sleep=lambda seconds: None, run=big.directory, **kwargs), reader


def test_runner_polls_status_bytes_and_construction_time_stay_constant_across_a_thousand_actors(big, tmp_path):
    windows = []

    def nothing(read, window, label, **route):
        windows.append(window)
        return Outcome('sealed', (), session_id=label)

    runner, _ = make_runner(tmp_path / 'runner', big, nothing)
    poll_seconds, sizes, status_seconds = [], [], []
    while True:
        began = time.perf_counter()
        more = runner.poll()
        poll_seconds.append(time.perf_counter() - began)
        began = time.perf_counter()
        runner.status()
        status_seconds.append(time.perf_counter() - began)
        sizes.append((runner.directory / 'status.json').stat().st_size)
        if not more or runner.cursor >= OPERATIONS:
            break
    status = json.loads((runner.directory / 'status.json').read_text())
    assert runner.cursor == OPERATIONS and len(windows) == ACTORS
    assert {w.actor for w in windows} == {f'actor-{n}' for n in range(1, ACTORS + 1)}
    assert windows[9].actor == 'actor-10' and windows[1].actor == 'actor-2'  # numeric, one window per actor
    assert status['schema'] == 'curator-runner-status/3' and max(sizes) - min(sizes[10:]) < 200 and max(sizes) < 1500
    early, late = statistics.median(status_seconds[:100]), statistics.median(status_seconds[-100:])
    assert late <= 3 * early + 0.002  # building the report never touches history or actors
    first, last = statistics.median(poll_seconds[:100]), statistics.median(poll_seconds[-100:])
    assert last <= 3 * first + 0.02  # a whole poll (read, window, status write) is as cheap at hour 72 as at hour 0
    METRICS.update(runner_poll_early_ms=round(first * 1000, 2), runner_poll_late_ms=round(last * 1000, 2))
    poll_row = json.loads((runner.directory / 'polls.jsonl').read_text().splitlines()[-1])
    assert poll_row['schema'] == 'curator-runner-poll/2' and len(json.dumps(poll_row)) < 1500
    METRICS.update(status_bytes=max(sizes), status_early_us=round(early * 1e6, 1), status_late_us=round(late * 1e6, 1))
    # The terminal status is the same constant size.
    runner._finish('ended', 'drained')
    assert (runner.directory / 'status.json').stat().st_size < 1500


def test_a_thousand_actor_drain_succeeds_with_a_live_brokered_curator_request_after_custodian_exit(big, tmp_path):
    from tests.test_sleep_consolidation import stand_in  # noqa: PLC0415
    from tools.curator_host import sleep_model  # noqa: PLC0415
    upstream, broker, _ = stand_in(tmp_path, content={'ok': True}, limit='100')
    url = None
    requests = []
    exited = {'custodian': False}

    def curator(read, window, label, **route):
        if window.last == OPERATIONS:  # the final window of the frozen prefix runs after the custodian has exited
            assert exited['custodian'], 'the custodian has exited before the last curator window'
            body = json.dumps(dict(model='vendor/sleep-model', stream=False, max_completion_tokens=8, service_tier='default',
                                   messages=[dict(role='user', content='curate the final window')])).encode()
            reply = sleep_model.call(url, body, request_id=f'drain-{label}'[:100])
            requests.append(reply)
        return Outcome('sealed', (), session_id=label)

    url = broker.issue_token('curator', SESSION)['base_url']  # the curator lane's capability, not Sleep's
    runner, _ = make_runner(tmp_path / 'drain-runner', big, curator, drain_session=SESSION)
    big.store.set_actor_stage(f'actor-{ACTORS}', 'sealed')
    sealed = big.store.seal_and_close()  # the custodian exits: sealed, WAL truncated, read lock released
    exited['custodian'] = True
    assert sealed['sealed'] and sealed['wal_bytes'] == 0 and not (big.directory / STORE_CLOSING_MARKER).exists()
    request = write_drain_request(runner.directory / 'drain-request.json', SESSION, OPERATIONS,
                                  dict(actor_id=f'actor-{ACTORS}', op_seq=OPERATIONS, operation=f'{OPERATIONS:032x}'), None)
    assert len(json.dumps(request)) < 400  # one constant-size request at 1,024 actors
    while runner.poll():
        pass
    status = json.loads((runner.directory / 'status.json').read_text())
    assert runner.reason == 'drained' and runner.cursor == OPERATIONS
    assert status['drain']['state'] == 'drained' and len(json.dumps(status)) < 1500
    assert len(requests) == 1 and requests[0].failure is None and requests[0].status == 200  # broker still live
    holds = broker.stand_in_ledger.status()['holds']
    assert [(row['lane'], row['state']) for row in holds] == [('curator', 'settled')]
    broker.shutdown()
    upstream.close()


# ---- numeric sighting order, Python and Node ------------------------------------------------------------


def node_available() -> bool:
    import shutil  # noqa: PLC0415
    return shutil.which('node') is not None


@pytest.mark.parametrize('literal', ['1.0', '1.0000000000000001', str(2**53), '0', '-1', 'true'])
def test_python_rejects_fractional_and_unsafe_sighting_literals(literal):
    order = json.loads(f'[{literal}, 10, 1]')
    with pytest.raises(ValueError):
        validate_sighting_order(order)


def test_actor_10_follows_actor_2_in_python_and_node_and_ordinals_survive_publish_restore_publish(tmp_path):
    ordered = sorted((f'actor-{n}' for n in range(1, ACTORS + 1)), key=actor_id_ordinal)
    assert ordered[:3] == ['actor-1', 'actor-2', 'actor-3'] and ordered[-1] == 'actor-1024'
    assert 'actor-10' < 'actor-2' and [1, 10, 1] > [1, 2, 999]  # lexical text order is not the sighting order
    assert validate_sighting_order([1, 10, 42]) == [1, 10, 42]
    if node_available():
        script = (
            "import {parseDeliveredKnowledgeJson, compareSightingOrder} from './tools/player_host/knowledge.mjs';"
            "const out = {order: compareSightingOrder([1, 10, 1], [1, 2, 999]), refused: {}};"
            "for (const literal of ['1.0', '1.0000000000000001', '9007199254740992', '1e2']) {"
            "  try { parseDeliveredKnowledgeJson(`{\"order\":[${literal},10,1]}`); out.refused[literal] = 'accepted'; }"
            "  catch (error) { out.refused[literal] = error.message; } }"
            "console.log(JSON.stringify(out));")
        found = run_node(script)
        assert found['order'] > 0
        assert all('sighting order requires' in message for message in found['refused'].values()), found
    # The curator gate suite owns the `current_contracts` schema fixture, so its publish -> restore -> publish
    # ordinal high-water oracle runs in its own pytest process rather than being re-implemented here.
    run_suite('tests/test_curator_gate.py::test_publish_restore_publish_never_reuses_a_session_ordinal',
              'tests/test_curator_gate.py::test_actor_10_follows_actor_2_in_the_numeric_order_and_never_lexically')


def run_suite(*nodes: str) -> None:
    import subprocess  # noqa: PLC0415
    import sys  # noqa: PLC0415
    from tools import campaign_resume  # noqa: PLC0415
    done = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', *nodes],
                          cwd=campaign_resume.ROOT, capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-1000:]


def run_node(script: str) -> dict:
    import subprocess  # noqa: PLC0415
    from tools import campaign_resume  # noqa: PLC0415
    done = subprocess.run(['node', '--input-type=module', '-e', script], cwd=campaign_resume.ROOT, check=True,
                          capture_output=True, text=True, timeout=60)
    return json.loads(done.stdout)


# ---- checkpoint 2: exact paged op_cursor + change_cursor union ----------------------------------------


def test_the_op_and_change_cursors_union_has_no_duplicate_and_no_skipped_eviction(tmp_path):
    from tests.test_trace_stores import Run  # noqa: PLC0415
    run = Run(tmp_path)
    for wall in (50., 40., 30., 20., 10., 5., 1.):  # a wall clock that steps backwards on every operation
        run.settle(frame=True, wall=wall)
    model = run.model()
    snapshot.poll(run.directory, model, op_page_limit=3, change_page_limit=2)
    assert model.cursors() == (3, 0)
    run.evict(f'{run.session}-7')  # an eviction of a frame the op cursor has not reached yet
    # A crash after the page was read and before the read model committed: the next process re-reads the same page.
    lost = read_page(run.directory, 3, 0, op_page_limit=3, change_page_limit=2)
    model.close()
    model = run.model()
    assert model.cursors() == (3, 0)
    again = read_page(run.directory, 3, 0, op_page_limit=3, change_page_limit=2)
    assert [o['seq'] for o in again.operations] == [o['seq'] for o in lost.operations] == [4, 5, 6]
    model.apply(lost)  # the restarted process commits the re-read page once ...
    with pytest.raises(snapshot.SnapshotError, match='other cursors'):
        model.apply(again)  # ... and the same page can never be committed twice
    sources = dict(model.db.execute('SELECT id, state FROM sources'))
    assert model.cursors() == (6, 1) and f'{run.session}-7' not in sources  # ahead of the op cursor: a safe no-op
    run.evict(f'{run.session}-2')  # an already-paged frame, evicted with zero new operations needed
    snapshot.poll(run.directory, model, op_page_limit=3, change_page_limit=2)
    sources = dict(model.db.execute('SELECT id, state FROM sources'))
    assert model.cursors() == (7, 2) and sources[f'{run.session}-7'] == 'evicted'  # nothing skipped, none doubled
    assert sources[f'{run.session}-2'] == 'evicted' and sources[f'{run.session}-6'] == 'retained'
    assert model.db.execute('SELECT COUNT(*), COUNT(DISTINCT seq) FROM operations').fetchone() == (7, 7)
    # An eviction after settlement of an already-paged frame still flows with no new operation at all.
    run.evict(f'{run.session}-4')
    position = snapshot.poll(run.directory, model)
    assert position.op_cursor == 7 and dict(model.db.execute('SELECT id, state FROM sources'))[f'{run.session}-4'] == 'evicted'
    assert [row[0] for row in model.db.execute('SELECT seq FROM operations ORDER BY seq')] == list(range(1, 8))
    model.close()
    run.store.connection.close()


def test_a_late_original_collection_receipt_holds_then_advances_settled_through_with_no_new_dispatch(tmp_path):
    from tests.test_computer_store import ACTOR, begin, capture, receipt  # noqa: PLC0415
    directory = tmp_path / 'late'
    directory.mkdir()
    store = SessionStore(directory, SESSION, dict(floor_bytes=0, finish_bytes=0, recent_frame_seconds=10,
                                                  pin_all_frames=False))
    store.add_actor(ACTOR, 'token-hash')
    first, second = begin(store, 1), begin(store, 2)
    native = f'{1:032x}'
    store.native_intent(first['operation_id'], native)
    store.finish(dict(first, status='completed'))
    store.finish(dict(second, status='completed'))
    assert store.settled_through() == 0  # the unreceipted original holds the prefix, whatever settled after it
    assert read_page(directory, 0, 0).operations == () and read_page(directory, 0, 0).settled_through == 0
    source_id = capture(store, first, 1)
    store.record_collection(native, receipt(native, {'capture_id': 1}), source_id)  # the late original receipt
    page = read_page(directory, 0, 0)
    assert page.settled_through == 2 and [o['seq'] for o in page.operations] == [1, 2]
    assert [source['id'] for source in page.sources] == [source_id]
    store.close()


# ---- checkpoint 3: WAL checkpointing under active readers -----------------------------------------------


def test_opportunistic_checkpoints_never_trip_the_busy_timeout_under_readers_and_seal_truncates_the_wal(tmp_path):
    import threading  # noqa: PLC0415
    from tests.test_computer_store import ACTOR, begin  # noqa: PLC0415
    directory = tmp_path / 'wal'
    directory.mkdir()
    store = SessionStore(directory, SESSION, dict(floor_bytes=0, finish_bytes=0, recent_frame_seconds=10,
                                                  pin_all_frames=False))
    store.add_actor(ACTOR, 'token-hash')
    stop, failures, reads = threading.Event(), [], []

    def reader():
        while not stop.is_set():
            try:
                reads.append(read_page(directory, 0, 0, op_page_limit=8).settled_through)
            except Exception as exc:  # noqa: BLE001
                failures.append(exc)
            time.sleep(0.001)

    thread = threading.Thread(target=reader)
    thread.start()
    slowest = 0.0
    for number in range(1, 400):
        operation = begin(store, number)
        store.finish(dict(operation, status='completed'))
        if number % 20 == 0:
            began = time.monotonic()
            store.checkpoint_wal()  # busy readers make this a harmless None, never a raised error or a stall
            slowest = max(slowest, time.monotonic() - began)
    stop.set()
    thread.join(5)
    assert not failures and reads and slowest < 0.25
    assert store.connection.execute('PRAGMA busy_timeout').fetchone() == (250,)
    assert store.wal_bytes() > 0 or store.checkpoint_wal() is not None
    sealed = store.seal_and_close()
    assert sealed['wal_bytes'] == 0 and sealed['settled_through'] == 399
    wal = directory / 'session.sqlite3-wal'
    assert not wal.exists() or wal.stat().st_size == 0
    METRICS['wal_checkpoint_slowest_ms'] = round(slowest * 1000, 2)


# ---- checkpoint 4: oldest-unpinned eviction, pin atomicity, ENOENT recheck and player-journal/2 --------


def test_disk_pressure_eviction_keeps_every_pin_class_and_recent_frames_and_asks_to_finish_up(tmp_path):
    from harness.finish_up import CAUSE_DISK_PRESSURE, read_finish_up_request  # noqa: PLC0415
    from harness.player.journal import Journal  # noqa: PLC0415
    from tests.test_computer_store import ACTOR, begin, capture  # noqa: PLC0415
    directory = tmp_path / 'pressure'
    directory.mkdir()
    store = SessionStore(directory, SESSION, dict(floor_bytes=1 << 40, finish_bytes=1 << 41, recent_frame_seconds=300,
                                                  pin_all_frames=False))
    store.add_actor(ACTOR, 'token-hash')
    now = 10_000.0
    operations = [begin(store, number) for number in range(1, 10)]
    frames = [capture(store, op, number, received=now - 1000 if number <= 6 else now - 1)
              for number, op in enumerate(operations, 1)]
    for op in operations[:8]:
        store.finish(dict(op, status='completed'))  # op 9 stays unresolved: an `in_flight` pin keeps its frame
    store.release_pin('latest_view', ACTOR)
    store.acquire_pin('board', 'tip', frames[1])
    store.acquire_pin('curator_window', 'w', frames[3], expires_at=now + 600)
    store.acquire_pin('sleep', 'expired', frames[4], expires_at=now - 1)  # an expired pin protects nothing
    journal_dir = tmp_path / 'journal'
    journal_dir.mkdir()
    journal = Journal(journal_dir / 'player.sqlite3')  # the player names two frames before pressure begins
    journal.register_source(frames[0], store.read_source_bytes)
    journal.register_source(frames[1], store.read_source_bytes)
    report = store.evict_oldest_unpinned(now, free_bytes_fn=lambda _: 0, max_batch=2)
    state = {frame: store.source_status(frame)['state'] for frame in frames}
    assert [n for n, frame in enumerate(frames, 1) if state[frame] == 'evicted'] == [1, 3, 5, 6]
    assert all(state[frames[n]] == 'retained' for n in (1, 3, 6, 7, 8))  # board, window, recent, in-flight
    assert report['evicted_count'] == 4
    request = read_finish_up_request(directory, SESSION)
    assert request['cause'] == CAUSE_DISK_PRESSURE and request['finish_up_id'] == report['finish_up_id']
    # Pin versus eviction is one BEGIN IMMEDIATE decision: a pin never crosses a tombstone.
    assert store.acquire_pin('late', 'owner', frames[0]) == 'evicted'
    assert store.connection.execute('SELECT COUNT(*) FROM frame_pins WHERE source_id=?', (frames[0],)).fetchone() == (0,)
    # The ENOENT recheck: a tombstoned frame reads `evicted`, a vanished untombstoned one reads `missing`.
    assert snapshot.read_frame(directory, frames[0]).state == 'evicted'
    (directory / 'sources' / f'{frames[7]}.png').unlink()
    assert snapshot.read_frame(directory, frames[7]).state == 'missing'
    # player-journal/2 refers to retained sources without copying pixels, and says `evicted` distinctly.
    assert journal.read_source(frames[1], store.read_source_bytes)[0] == 'retained'
    assert journal.read_source(frames[0], store.read_source_bytes)[0] == 'evicted'
    journal.close()
    with sqlite3.connect(journal_dir / 'player.sqlite3') as db:
        assert db.execute('SELECT schema FROM metadata').fetchone() == ('player-journal/2',)
        assert [column[1] for column in db.execute('PRAGMA table_info(sources)')] == ['source_id', 'sha256']
    assert not list(journal_dir.rglob('*.png'))
    store.close()


def test_recent_unpinned_frames_that_prevent_headroom_trigger_finish_up_instead_of_eviction(tmp_path):
    from harness.finish_up import read_finish_up_request  # noqa: PLC0415
    from tests.test_computer_store import ACTOR, begin, capture  # noqa: PLC0415
    directory = tmp_path / 'recent'
    directory.mkdir()
    store = SessionStore(directory, SESSION, dict(floor_bytes=1 << 40, finish_bytes=1 << 41, recent_frame_seconds=300,
                                                  pin_all_frames=False))
    store.add_actor(ACTOR, 'token-hash')
    now = 10_000.0
    operation = begin(store, 1)
    frame = capture(store, operation, 1, received=now - 5)
    store.finish(dict(operation, status='completed'))
    store.release_pin('latest_view', ACTOR)
    report = store.evict_oldest_unpinned(now, free_bytes_fn=lambda _: 0)
    assert report['evicted_count'] == 0 and store.source_status(frame)['state'] == 'retained'
    assert read_finish_up_request(directory, SESSION)['cause'] == 'disk-pressure'
    store.close()


# ---- checkpoint 5: spend broker, reserve R, best-effort recovery, Pause revocation, cross-runtime USD --------

from tests import test_spend_broker as broker_suite  # noqa: E402
from tests.test_spend_broker import stack, tls_material  # noqa: E402, F401  (the suite's broker and TLS fixtures)


def test_foreground_reaching_the_reserve_finishes_up_and_unlocks_it_only_for_the_finishing_actor(stack, tmp_path):
    broker_suite.test_foreground_reaching_the_reserve_requests_finish_up_and_unlocks_it_only_for_itself(stack, tmp_path)


def test_a_missing_usage_is_recovered_best_effort_and_never_wedges_the_envelope(stack):
    broker_suite.test_missing_usage_settles_diagnostically_and_never_wedges_the_envelope(stack)


def test_a_new_broker_releases_the_orphaned_holds_of_a_crashed_instance(stack):
    broker_suite.test_a_new_broker_recovers_the_holds_of_a_crashed_instance(stack)


def test_pause_between_the_last_revocation_check_and_the_dial_never_dials_and_releases_the_hold(stack):
    broker_suite.test_pause_between_the_last_check_and_the_dial_prevents_dialing(stack)


def test_pause_during_the_tls_handshake_cancels_it_and_releases_the_pre_dispatch_hold(stack, tls_material):
    broker_suite.test_pause_during_the_tls_handshake_cancels_it_and_releases_the_hold(stack, tls_material)


def test_pause_mid_stream_revokes_every_token_and_cancels_the_upstream_at_once(stack):
    broker_suite.test_pause_mid_stream_revokes_tokens_and_cancels_the_upstream(stack)


def test_pause_revokes_the_sleep_lane_like_every_other_and_sleep_reports_the_refusal_without_retrying(tmp_path):
    from tests.test_sleep_consolidation import stand_in  # noqa: PLC0415
    from tools.curator_host import sleep_model  # noqa: PLC0415
    upstream, broker, url = stand_in(tmp_path, content={'ok': True})
    body = json.dumps(dict(model='vendor/sleep-model', stream=False, max_completion_tokens=8, service_tier='default',
                           messages=[dict(role='user', content='hi')])).encode()
    assert sleep_model.call(url, body, request_id='sleep-live').failure is None
    broker.revoke_all()  # Pause: every capability, the sleep lane included, is revoked at once
    refused = sleep_model.call(url, body, request_id='sleep-after-pause')
    assert refused.failure == 'sleep_broker_refused:broker-revoked' and refused.status == 402 and refused.tokens is None
    assert len(upstream.seen) == 1  # the refusal never reached the provider and was not retried
    assert [row['lane'] for row in broker.stand_in_ledger.status()['holds']] == ['sleep']
    broker.shutdown()
    upstream.close()


def test_a_wire_usd_amount_is_the_same_canonical_string_in_python_and_node(tmp_path):
    from harness.money import is_canonical_usd, parse_usd  # noqa: PLC0415
    for bad in ('0\n', '10\n', '01', '1.0', '1.', '.5', '+1', '-1', '1e-3', ''):
        assert not is_canonical_usd(bad)
        with pytest.raises(ValueError):
            parse_usd(bad)
    assert is_canonical_usd('0') and is_canonical_usd('0.025')
    found = run_node_with_dependencies(tmp_path, (
        "import {reportedCostUsd} from './tools/player_host/host.mjs';"
        "console.log(JSON.stringify({bad: ['0\\n', '01', '1.0', '+1', '1e-3', 0.25].map(cost => reportedCostUsd([{cost}])),"
        " good: reportedCostUsd([{cost: '0.025'}])}));"))
    assert found['bad'] == [None] * 6 and found['good'] == '0.025'


def run_node_with_dependencies(tmp_path: Path, script: str) -> dict:
    """Run `script` beside copies of the host `.mjs` files with the main checkout's installed packages."""
    import shutil  # noqa: PLC0415
    import subprocess  # noqa: PLC0415
    from tools import campaign_resume  # noqa: PLC0415
    common = subprocess.run(['git', 'rev-parse', '--git-common-dir'], cwd=campaign_resume.ROOT, check=True,
                            capture_output=True, text=True).stdout.strip()
    packages = (Path(common).resolve().parent / 'tools' / 'player_host' / 'node_modules')
    if not node_available() or not packages.is_dir():
        pytest.skip('node and the installed player-host packages are unavailable; the Python half still ran')
    work = tmp_path / 'node'
    shutil.copytree(campaign_resume.ROOT / 'tools' / 'player_host', work / 'tools' / 'player_host',
                    ignore=shutil.ignore_patterns('test', 'node_modules'))
    shutil.copytree(campaign_resume.ROOT / 'schemas', work / 'schemas')
    (work / 'tools' / 'player_host' / 'node_modules').symlink_to(packages)
    done = subprocess.run(['node', '--input-type=module', '-e', script], cwd=work, capture_output=True, text=True,
                          timeout=60)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


# ---- checkpoint 6: crash-atomic launch start, /5 terminal validation, strictly terminal Pause --------------

from tests.test_lineage_head import (  # noqa: E402
    BOUND, CLOSEOUT, MANIFEST, NOTES, SESSION as LINEAGE_SESSION, SimulatedCrash, crash, launch, lineage_run, seal_run,
)
from harness.watch_terminal import verify_watch_terminal_on_disk  # noqa: E402


@pytest.mark.parametrize('hook', ['after_starting_hook', 'after_watch_start_hook'])
def test_a_starting_claim_recovers_on_both_sides_of_watch_start_and_recovery_is_idempotent(lineage_run, monkeypatch, hook):
    lineage, run = lineage_run
    with pytest.raises(SimulatedCrash):
        launch(lineage, run, **{hook: crash})
    assert lineage.read()[0]['claim']['state'] == 'starting'
    if hook == 'after_starting_hook':
        assert lineage.recover_pre_spawn_claim(run, processes_alive_fn=lambda: False) == {'action': 'cleared_starting_no_watch_start'}
    else:
        with monkeypatch.context() as patch:
            patch.setattr(lineage, '_write_head', lambda _: crash())
            with pytest.raises(SimulatedCrash):  # recovery itself interrupted after the tombstone
                lineage.recover_pre_spawn_claim(run, processes_alive_fn=lambda: False)
        tombstone = (run / 'watch-terminal.json').read_bytes()
        assert lineage.recover_pre_spawn_claim(run, processes_alive_fn=lambda: False) == {'action': 'cancelled_starting'}
        assert (run / 'watch-terminal.json').read_bytes() == tombstone
        assert verify_watch_terminal_on_disk(run)[0]['outcome'] == 'cancelled_starting'
    assert lineage.read()[0]['claim'] is None


def test_an_active_claim_crashed_before_any_child_becomes_failed_pre_actor_and_ambiguity_stays_fenced(lineage_run):
    lineage, run = lineage_run
    launch(lineage, run)
    (run / 'session.sqlite3').touch()  # an ambiguous artifact: a store exists, so nothing can be proven absent
    before = lineage.read()
    with pytest.raises(ValueError, match='children may be running'):
        lineage.recover_pre_spawn_claim(run, processes_alive_fn=lambda: True)
    with pytest.raises(ValueError, match='recovery refused'):
        lineage.recover_pre_spawn_claim(run, processes_alive_fn=lambda: False)
    assert lineage.read() == before and not (run / 'watch-terminal.json').exists()
    (run / 'session.sqlite3').unlink()
    assert lineage.recover_pre_spawn_claim(run, processes_alive_fn=lambda: False) == {'action': 'failed_pre_actor'}
    terminal, receipt = verify_watch_terminal_on_disk(run)
    assert (terminal['outcome'], terminal['reason'], terminal['pause_requested'], receipt) == (
        'failed_pre_actor', 'supervisor-crashed-pre-spawn', False, None)
    assert lineage.read()[0]['claim'] is None


@pytest.mark.parametrize('outcome, receipt', [
    ('completed', True), ('orderly_stop', True), ('failed_pre_actor', False), ('failed_post_actor', True),
    ('failed_post_actor', False), ('paused', True), ('paused', False), ('cancelled_starting', False),
])
def test_the_shared_terminal_validator_binds_receipts_and_every_non_pause_outcome_needs_the_marker_absent(
        lineage_run, outcome, receipt):
    lineage, run = lineage_run
    launch(lineage, run)
    seal_run(run, outcome, receipt=receipt)
    terminal, bound = verify_watch_terminal_on_disk(run, **{f'expected_{k}': v for k, v in BOUND.items()})
    assert terminal['outcome'] == outcome and (bound is not None) == receipt
    assert terminal['pause_requested'] == (outcome == 'paused')
    if outcome == 'paused':
        return
    (run / 'pause-requested.json').touch()  # marker absence is enforced for every non-Pause outcome
    with pytest.raises(ValueError, match='pause-requested'):
        verify_watch_terminal_on_disk(run)


def test_failed_post_actor_retains_the_claim_and_blocks_advance_and_abandon(lineage_run):
    lineage, run = lineage_run
    launch(lineage, run)
    seal_run(run, 'failed_post_actor', receipt=True)
    with pytest.raises(ValueError, match='Cannot advance'):
        lineage.advance_on_closeout(run, **CLOSEOUT)
    with pytest.raises(ValueError, match='failed_pre_actor'):
        lineage.abandon_pre_actor(run)
    assert lineage.read()[0]['claim']['state'] == 'active'  # the claim stays: nothing advances or abandons it


def test_a_receipt_less_pause_keeps_the_operators_reason_in_the_terminal_and_the_head(lineage_run):
    from harness.watch_terminal import WATCH_TERMINAL_SCHEMA  # noqa: PLC0415
    from tools.campaign_resume import atomic_sidecar  # noqa: PLC0415
    lineage, run = lineage_run
    launch(lineage, run)
    reason = 'Operator took over before any receipt'
    atomic_sidecar(run / 'watch-terminal.json', dict(
        schema=WATCH_TERMINAL_SCHEMA, **BOUND, outcome='paused', ended_at=59.0, receipt_sha256=None,
        receipt_ref=None, pause_requested=True, reason=reason))
    terminal, receipt = verify_watch_terminal_on_disk(run)
    assert (terminal['reason'], terminal['pause_requested'], receipt) == (reason, True, None)
    head = lineage.record_paused_terminal(run)  # the head adopts the terminal's reason when none is passed
    assert head['claim']['state'] == 'paused_terminal' and head['claim']['reason'] == reason


def test_a_paused_terminal_head_refuses_advance_continue_and_rollback_across_restarts(lineage_run):
    from tools import lineage_head  # noqa: PLC0415
    lineage, run = lineage_run
    launch(lineage, run)
    sealed = lineage.record_paused_terminal(run, reason='Operator took over')
    for generation in range(3):  # restarts: a fresh `Lineage` over the same directory every time
        reopened = lineage_head.Lineage(lineage.runtime, lineage.key)
        assert reopened.read()[0] == sealed
        for operation in (
            lambda: reopened.begin_launch_claim('7' * 32, MANIFEST),
            lambda: reopened.advance_on_closeout(run, **CLOSEOUT),
            lambda: reopened.abandon_pre_actor(run),
            lambda: reopened.recover_pre_spawn_claim(run, processes_alive_fn=lambda: False),
            lambda: reopened.publish_operational_notes(**NOTES),
        ):
            with pytest.raises(ValueError, match='paused_terminal'):
                operation()
        assert reopened.read()[0] == sealed
    assert not any(hasattr(lineage, name) for name in ('rollback', 'continue_from_pause', 'resume_after_pause'))
    assert LINEAGE_SESSION == BOUND['session']


def test_scale_terminal_rename_and_a_losing_pause_keep_one_bounded_disposition(tmp_path):
    from threading import Event  # noqa: PLC0415
    from harness.jsonio import file_sha256  # noqa: PLC0415
    from tests.test_campaign_run import package  # noqa: PLC0415
    from tools.campaign_resume import atomic_sidecar  # noqa: PLC0415
    from tools.campaign_supervision import PauseArbiter, _terminal  # noqa: PLC0415

    run, profile = package(tmp_path)
    digest = file_sha256(run / 'manifest.json')
    receipt = dict(schema='campaign-receipt/9', session=SESSION, manifest_sha256=digest,
        started_at=WALL0, ended_at=synthetic_wall(OPERATIONS), outcome='orderly_stop',
        custody=dict(deciding_hosts_quiescent=True), pause=False,
        driver_ref=dict(ref='driver.json', sha256='a' * 64, actor_count=ACTORS),
        spend=dict(reported_usd='0'), store_seal=dict(sealed=True, settled_through=OPERATIONS),
        save_evidence_ref=dict(ref='save-manifest.jsonl', sha256='b' * 64))
    atomic_sidecar(run / 'receipt.json', receipt, durable=True)
    teardown = Event()
    arbiter = PauseArbiter(run, SESSION, teardown.set)
    terminal = _terminal(run, profile, digest, receipt, 'orderly_stop', None, time)
    assert arbiter.publish_clean(terminal)
    assert arbiter.request('spend') == (409, {'error': 'already-terminated'})
    assert not teardown.is_set() and not (run / 'pause-requested.json').exists()
    assert verify_watch_terminal_on_disk(run) == (terminal, receipt)
    assert (run / 'watch-terminal.json').stat().st_size < 512
    assert (run / 'receipt.json').stat().st_size < 1024


@pytest.mark.parametrize('scenario', ['staging', 'rename-commits', 'rename-fails', 'after-failure', 'directory-fsync',
    'private-fence', 'sealing', 'planned-drain', 'relay-and-marker-failure', 'receiptless'])
def test_pause_arbiter_checkpoints_use_the_production_supervisor(tmp_path, monkeypatch, scenario):
    from tests import test_campaign_supervision as supervision  # noqa: PLC0415

    cases = {
        'staging': lambda: supervision.test_pause_during_staging_and_second_pause_during_aborted_unlink(tmp_path, monkeypatch),
        'rename-commits': lambda: supervision.test_pause_in_committing_clean_fires_immediately_then_rename_decides(
            tmp_path, monkeypatch, True),
        'rename-fails': lambda: supervision.test_pause_in_committing_clean_fires_immediately_then_rename_decides(
            tmp_path, monkeypatch, False),
        'after-failure': lambda: supervision.test_pause_can_win_after_replace_failure_without_a_concurrent_request(
            tmp_path, monkeypatch),
        'directory-fsync': lambda: supervision.test_successful_rename_is_committed_before_directory_fsync_and_reader_can_retry(
            tmp_path, monkeypatch),
        'private-fence': lambda: supervision.test_supervised_direct_pause_uses_shared_arbiter_and_private_fence_applies_once(
            tmp_path),
    }
    if scenario in cases:
        cases[scenario]()
    else:
        supervision.test_supervision_reaps_before_paused_terminal_and_binds_the_final_receipt(tmp_path, monkeypatch, scenario)


# ---- checkpoint 7: rolling Sleep over the 72-hour session -----------------------------------------------

from tests.test_sleep_consolidation import MODEL as SLEEP_MODEL  # noqa: E402, F401
from tools import lineage_head as lineage_heads  # noqa: E402
from tools.curator_host import sleep as sleep_worker  # noqa: E402


def test_rolling_sleep_claims_sixty_four_disjoint_closed_segments_below_settled_through_in_constant_time(big, tmp_path):
    """Sleep over the 72-hour store: strictly below `settled_through`, never overlapping, `O(1)` per segment."""
    from harness.curator import operational_notes as notes  # noqa: PLC0415
    from tests.test_lineage_head import config  # noqa: PLC0415
    from tests.test_sleep_consolidation import LABEL, WORLD, write_trace  # noqa: PLC0415
    from tools.curator_host.sleep_model import ModelSettings  # noqa: PLC0415
    lineage = lineage_heads.Lineage(tmp_path / '.runtime', lineage_heads.lineage_key(WORLD, LABEL))
    lineage.write_config(config(lineage.key))
    lineage.begin_launch_claim(SESSION, 'c' * 64, claim_id='b' * 32)
    lineage.activate_launch_claim(SESSION, 'b' * 32, 'c' * 64)
    # 8,192 foreground attempts over the run: one per 32 operations, 500 tokens each.
    trace = tmp_path / 'trace' / 'actor-1' / 'host.jsonl'
    write_trace(trace, [dict(type='response-complete', request_id=f'r{n}', purpose='player', usage_available=True,
                             usage=dict(input=400, output=100, cacheRead=0, cacheWrite=0)) for n in range(8192)])
    worker = sleep_worker.Sleep(lineage, big.directory, session=SESSION, world=WORLD, label=LABEL,
                                traces=lambda: {'actor-1': trace}, frontier_attempt=lambda end: 1 + end // 32,
                                pin_inputs=lambda binding: 'f' * 64, broker_url='http://127.0.0.1:0',
                                settings=ModelSettings(SLEEP_MODEL))
    segments, seconds = [], []
    before = lineage.read()[0]
    while True:
        began = time.perf_counter()
        segment = worker.claim_segment()
        seconds.append(time.perf_counter() - began)
        if segment is None:
            break
        segments.append(segment)
        assert segment.observations
        if len(segments) in (1, 33):  # publish two consecutive revisions through the real CAS
            source = max(segment.observations)
            observation = segment.observations[source]
            base = sleep_worker.read_binding(lineage, SESSION)[1]
            previous = sleep_worker.read_notes(lineage, base.notes_sha256, world=WORLD, label=LABEL)
            seed = worker._seed(previous, base.notes_sha256)
            from tests.test_operational_notes import record  # noqa: PLC0415
            seed['records'] = [*seed['records'], record(
                identity=f'note-{len(segments)}', revision=seed['revision'], session=SESSION,
                op_seq=observation.op_seq, source_id=source, source_sha256=observation.source_sha256,
                wall=observation.observed_wall)]
            seed['token_count'] = notes.estimate_tokens(seed)
            assert worker.consolidate(segment, candidate=seed)['disposition'] == 'published'
        else:
            assert worker.consolidate(segment)['reason'] == 'noisy_or_unresolved_evidence'
    ranges = [segment.op_seq_range for segment in segments]
    closed = OPERATIONS if read_page(big.directory, OPERATIONS - 1, 0).sealed else OPERATIONS - 1
    # Strictly below settled_through while the custodian runs; through its last operation once the store is sealed.
    assert len(segments) == 64 and ranges[0] == (1, 4096) and ranges[-1][1] == closed
    assert all(left[1] + 1 == right[0] for left, right in zip(ranges, ranges[1:]))  # disjoint and gap free
    attempts = [segment.attempt_range for segment in segments]
    assert attempts[0][0] == 1 and all(a[1] + 1 == b[0] for a, b in zip(attempts, attempts[1:]))
    assert sum(segment.wake_tokens for segment in segments[-1:]) == (attempts[-1][1]) * 500  # incremental, not rescanned
    early, late = statistics.median(seconds[:8]), statistics.median(seconds[-8:-1])
    assert late <= 3 * early + 0.05  # a segment costs its own pages, never the history before it
    assert lineage.read()[0] == before  # lineage-head/2 never changed: Sleep only moved notes-head.json
    pointer = lineage.read_notes_head()
    assert pointer['notes_cursor'] == ranges[32][1] and (pointer['session_id'], pointer['claim_id']) == (SESSION, 'b' * 32)
    METRICS.update(sleep_segments=len(segments), sleep_segment_early_ms=round(early * 1000, 2),
                   sleep_segment_late_ms=round(late * 1000, 2))


def test_sleep_publication_rules_hold_beside_the_scale_producers(tmp_path):
    """Section 5 checkpoint 7 against the real lineage, store and broker: the Sleep suite's scenarios, run here."""
    from tests import test_sleep_consolidation as suite  # noqa: PLC0415
    sentinel = suite.test_sleep_published_private_notes_never_reach_received_text_or_projected_traces
    scenarios = {
        'publish': lambda fx, root: suite.test_active_sleep_publishes_to_the_notes_head_without_touching_the_claimed_checkpoint(fx),
        'pinned': lambda fx, root: suite.test_a_pinned_inputs_mismatch_is_rejected_and_the_head_is_unchanged(fx),
        'sentinel-start': lambda fx, root: sentinel(fx, root, False),
        'sentinel-handoff': lambda fx, root: sentinel(fx, root, True),
        'delayed': suite.test_a_delayed_worker_is_rejected_after_close_out_and_after_a_successor_launch,
        'paused': suite.test_a_paused_terminal_head_refuses_every_sleep_publication,
    }
    for name, scenario in scenarios.items():
        root = tmp_path / name
        root.mkdir()
        fixture = suite.Fixture(root)
        try:
            scenario(fixture, root)
        finally:
            fixture.close()
    (tmp_path / 'race').mkdir()
    suite.test_concurrent_sleep_publishers_have_one_winner_and_tokens_are_counted_once(tmp_path / 'race')
    (tmp_path / 'tax').mkdir()
    suite.test_rsi_tax_counts_every_attempt_retry_and_rejection_and_stays_below_five_percent(tmp_path / 'tax')


def test_scale_restart_drains_both_cursors_and_projects_the_brokered_sleep_summary(tmp_path, monkeypatch):
    """Pass 4 #13: the real producer, both cursor consumers, staged drain, and Sleep-to-Watch handoff."""
    from importlib import import_module

    from harness.curator.knowledge import Repository
    from harness.curator.operational_notes import SCHEMA as NOTES_SCHEMA, MAX_TOKENS, estimate_tokens
    from harness.curator.runner import TagLook
    from harness.evaluation.core.pipeline import evaluate
    from harness.evaluation.core.records import open_readonly, read_metadata
    from harness.viewer.catalog import RunInfo
    from harness.viewer.telemetry import sleep_consolidation
    from tests.test_curator_gate import change_fact, publish, seeded
    from tests.test_evaluation_core import BASE, F, FakeBinding, PassCost, Run, key
    from tests.test_lineage_head import config
    from tests.test_operational_notes import record
    from tests.test_sleep_consolidation import CLAIM, LABEL, WORLD, stand_in

    page_size = snapshot.DEFAULT_OP_PAGE_LIMIT
    change_size = snapshot.DEFAULT_CHANGE_PAGE_LIMIT
    history = 3 * max(page_size, change_size)
    run = Run(tmp_path / 'run')
    actor = run.actor()

    def append(count):
        identity = None
        for _ in range(count):
            identity = run.step(actor, 'input', [key('j')], F('in_play', 3600 + run.count, fill=run.count % 3),
                                usage=Run.usage(cache_write=40_000))
        run.finish(close=False)
        return identity

    def evict(count):
        # Reserve a byte deficit matching the first N eligible frames. The free-byte probe clears
        # the deficit only after the store has written its tombstones and unlinked that batch.
        now = BASE + 10**6
        size = run.store.connection.execute(
            "SELECT SUM(bytes) FROM (SELECT bytes FROM sources WHERE state='retained' ORDER BY op_seq LIMIT ?)",
            (count,)).fetchone()[0]
        wal = run.store.wal_bytes()
        free = iter([wal])
        report = run.store.evict_oldest_unpinned(now, needed_bytes=size, max_batch=count,
                                                free_bytes_fn=lambda _: next(free, 10**12))
        assert report['evicted_count'] == count

    append(history)
    path = evaluate(run.directory, FakeBinding(), tmp_path / 'eval', state='live')
    for cursor in range(page_size, history, page_size):
        evaluate(run.directory, FakeBinding(), tmp_path / 'eval', state='live', after_seq=cursor)

    trace = run.directory / 'actors' / actor / 'host.jsonl'
    old_bytes = trace.stat().st_size
    append(page_size)
    with monkeypatch.context() as patch:
        cost = PassCost(patch)
        evaluate(run.directory, FakeBinding(), tmp_path / 'eval', state='live', after_seq=history)
        assert cost.tails == [(old_bytes, trace.stat().st_size - old_bytes)]
        assert cost.rows <= 40 * page_size + 100 and cost.instructions <= 100 * page_size
        assert cost.source_rows <= 5 * page_size + 100
        assert cost.changes <= 90 * page_size

        evict(1)
        cost.reset()
        evaluate(run.directory, FakeBinding(), tmp_path / 'eval', state='live', after_seq=history + page_size)
        assert cost.rows + cost.source_rows < 65 and cost.instructions < 15 and cost.changes <= 3
        assert cost.tails == []

    knowledge = tmp_path / 'knowledge'
    knowledge.mkdir()
    repo = seeded(knowledge)
    for ordinal in range(2, 9):
        assert publish(repo, knowledge, [change_fact(f'fact-{ordinal}')], name=f'publish-{ordinal}')['status'] == 'published'
    reader_repo = Repository(repo.path.parent, repo.game)
    look = TagLook(reader_repo)
    settings = Settings(trigger_steps=page_size, ceiling_steps=page_size, watch_seconds=3600,
                        op_page_limit=page_size, change_page_limit=change_size)
    runner_dir = tmp_path / 'runner'
    runner_dir.mkdir()
    reader = LiveReader(run.directory, runner_dir, settings)
    actor_dir = trace.parent
    (actor_dir / 'working-state.json').write_text('{}')
    files = {name: hashlib.sha256((actor_dir / name).read_bytes()).hexdigest()
             for name in ('context.txt', 'prompt.txt', 'working-state.json')}
    (actor_dir / 'frozen.json').write_text(json.dumps(dict(schema=snapshot.FROZEN_SCHEMA, actor_id=actor, files=files)))
    staged = []

    def session_call(read, window, label, **route):
        with sqlite3.connect(read.directory / snapshot.STORE) as db:
            seqs = [seq for seq, in db.execute('SELECT seq FROM operations ORDER BY seq')]
        staged.append((seqs, read.verified_last))
        assert seqs == list(range(window.first, window.last + 1))
        assert len(seqs) <= page_size
        return Outcome('sealed', (), session_id=label)

    def make(reader):
        return Runner(runner_dir, SESSION, snapshot=reader, stage=reader.stage, settings=settings, look=look,
                      session_call=session_call, clock=Clock(), run=run.directory, drain_session=SESSION)

    runner = make(reader)
    assert runner.poll() and reader.model.cursors() == (page_size, 1)
    assert len(staged) == 1 and look.next_tag == 9
    evict(2 * change_size + 3)
    last_operation = append(2 * page_size + 5)
    total = run.count
    lost = read_page(run.directory, *reader.model.cursors(), op_page_limit=page_size, change_page_limit=change_size)
    assert len(lost.operations) == page_size and len(lost.changes) == change_size
    reader.model.close()

    retired = dict(run.store.connection.execute('SELECT id, state FROM sources'))
    evicted = {identity for identity, state in retired.items() if state == 'evicted'}
    final_change = run.store.connection.execute('SELECT MAX(seq) FROM changes').fetchone()[0]
    run.store.set_actor_stage(actor, 'sealed')
    assert run.store.seal_and_close()['settled_through'] == total
    reader = LiveReader(run.directory, runner_dir, settings)
    assert reader.model.cursors() == (page_size, 1)
    runner = make(reader)
    write_drain_request(runner_dir / 'drain-request.json', SESSION, total,
                        dict(actor_id=actor, op_seq=total, operation=last_operation), None)

    runner_module = import_module('harness.curator.runner')
    gate_module = import_module('harness.curator.gate')
    git, validate = runner_module._git, gate_module._validate_verdict
    probes, journal = [], []

    def inspect_git(directory, *args):
        if args[0] == 'rev-parse':
            probes.append(args[-1])
        return git(directory, *args)

    def inspect_row(row, number):
        journal.append(number)
        return validate(row, number)

    assert publish(repo, knowledge, [change_fact('drain-append')], name='drain-append')['version'] == 'v9'
    with monkeypatch.context() as patch:
        patch.setattr(runner_module, '_git', inspect_git)
        patch.setattr(gate_module, '_validate_verdict', inspect_row)
        patch.setattr(reader_repo, '_tags', lambda: pytest.fail('TagLook scanned all tags during a drain poll'))
        for _ in range(total // page_size + 2):
            previous = reader.model.cursors()
            count_before = len(staged)
            runner.poll()
            current = reader.model.cursors()
            assert 0 <= current[0] - previous[0] <= page_size
            assert 0 <= current[1] - previous[1] <= change_size
            assert len(staged) - count_before <= 1
            if current[1] < final_change:
                assert current[1] > previous[1]
            assert runner.state != 'stopped'
            if runner.state == 'ended':
                break
    assert journal == [9] and probes[0] == 'refs/tags/v9' and set(probes[1:]) == {'refs/tags/v10'}
    assert runner.reason == 'drained' and reader.model.cursors() == (total, final_change)
    assert [seq for seqs, _ in staged for seq in seqs] == list(range(1, total + 1))
    assert staged[-1][1] == total
    assert reader.model.db.execute('SELECT COUNT(*), COUNT(DISTINCT seq) FROM operations').fetchone() == (total, total)
    assert {identity for identity, in reader.model.db.execute("SELECT id FROM sources WHERE state='evicted'")} == evicted
    reader.model.close()

    # An evaluator process can resume independently from its two committed cursors.
    cursor = history + page_size
    final_meta = dict(change_cursor=1)
    for _ in range(1 + max((total - cursor) // page_size, (final_change - 1) // change_size)):
        evaluate(run.directory, FakeBinding(), tmp_path / 'eval', state='live', after_seq=cursor)
        with open_readonly(path) as db:
            next_meta = read_metadata(db)
        assert 0 <= next_meta['last_seq'] - cursor <= page_size
        assert 0 <= next_meta['change_cursor'] - final_meta['change_cursor'] <= change_size
        final_meta, cursor = next_meta, next_meta['last_seq']
    assert (cursor, final_meta['change_cursor']) == (total, final_change)
    with open_readonly(path) as db:
        assert db.execute('SELECT COUNT(*), COUNT(DISTINCT seq) FROM steps').fetchone() == (total, total)
        assert {identity for identity, in db.execute("SELECT source_id FROM steps WHERE frame_state='evicted'")} == evicted

    lineage = lineage_heads.Lineage(tmp_path / '.runtime', lineage_heads.lineage_key(WORLD, LABEL))
    lineage.write_config(config(lineage.key))
    digest = hashlib.sha256((run.directory / 'manifest.json').read_bytes()).hexdigest()
    lineage.begin_launch_claim(SESSION, digest, claim_id=CLAIM)
    lineage.activate_launch_claim(SESSION, CLAIM, digest)
    source = f'{SESSION}-{total}'
    metadata = json.loads(read_page(run.directory, total - 1, final_change).sources[0]['metadata'])
    note = record(identity='last-settled-frame', revision=1, session=SESSION, op_seq=total, source_id=source,
                  source_sha256=metadata['sha256'], wall=run.wall())
    proposal = dict(schema=NOTES_SCHEMA, lineage_key=lineage.key, world=WORLD, lineage=LABEL, revision=1,
                    parent_sha256=None, max_tokens=MAX_TOKENS, records=[note], rejection_ledger=[])
    proposal['token_count'] = estimate_tokens(proposal)
    upstream, broker, url = stand_in(tmp_path, content=dict(notes=proposal, evidence_resolved=True))
    try:
        out = tmp_path / 'out'
        result = sleep_worker.main(['--runtime-root', str(lineage.runtime), '--world', WORLD, '--lineage', LABEL,
                                   '--run', str(run.directory), '--session', SESSION, '--evidence-dir', str(trace.parent.parent),
                                   '--broker-url', url, '--model', SLEEP_MODEL, '--out', str(out)])
        assert result == 0 and len(upstream.seen) == 1
        holds = broker.stand_in_ledger.status()['holds']
        assert [(row['lane'], row['state']) for row in holds] == [('sleep', 'settled')]
        info = RunInfo(SESSION, run.directory.name, path, run.directory, final_meta, {}, {}, total, 0)
        displayed = sleep_consolidation(info, out / 'sleep-summary.json')
        assert (displayed['source_status'], displayed['disposition']) == ('available', 'published')
        assert displayed['tokens']['sleep_tokens'] == 40
        assert displayed['wake_segment']['op_seq_range'] == [1, total]
    finally:
        broker.shutdown()
        upstream.close()


def test_the_72_hour_drain_waits_for_an_amendment_backlog_that_outlasts_the_operations(big, tmp_path):
    """Pass 4 R2 #14: the 262,144-operation, 1,024-actor store with 1,200 frames evicted, read by the maintained curator
    (`TagLook`, `LiveReader`, `Runner`) at one amendment a page, so the amendment backlog (1,200 pages) outlasts the
    operation backlog (1,024 pages). The drain does not end when the examined cursor reaches the target: it ends
    `drained` only once the change cursor has read the last amendment, each poll reading at most one page of each
    cursor. The viewer then pages the same scale of evaluation record, its steps and amendments, at a cost that does
    not grow from hour 0 to hour 72."""
    from harness.curator.knowledge import Repository
    from harness.curator.runner import TagLook
    from tests.test_curator_gate import seeded

    run_dir = tmp_path / 'run'
    run_dir.mkdir()
    source = sqlite3.connect((big.directory / 'session.sqlite3').resolve().as_uri() + '?mode=ro', uri=True)
    copy = sqlite3.connect(run_dir / 'session.sqlite3')
    try:
        source.backup(copy)
        frames = [row for row in copy.execute('SELECT id, op_seq FROM sources ORDER BY op_seq LIMIT 1200')]
        with copy:
            copy.executemany("UPDATE sources SET state='evicted' WHERE id=?", ((identity,) for identity, _ in frames))
            copy.executemany("INSERT INTO changes(kind,source_id,op_seq,changed_wall,detail_json) VALUES('evict_source',?,?,?,'{}')",
                             ((identity, seq, synthetic_wall(OPERATIONS) + n) for n, (identity, seq) in enumerate(frames)))
        final_change = copy.execute('SELECT MAX(seq) FROM changes').fetchone()[0]
    finally:
        copy.close()
        source.close()
    assert len(frames) == 1200 and final_change == len(frames)
    change_page = 1
    assert final_change // change_page > OPERATIONS // PER_ACTOR      # amendment pages outlast operation pages

    knowledge = tmp_path / 'knowledge'
    knowledge.mkdir()
    repo = seeded(knowledge)
    look = TagLook(Repository(repo.path.parent, repo.game))
    settings = Settings(trigger_steps=PER_ACTOR, ceiling_steps=PER_ACTOR, poll_seconds=15, watch_seconds=3600,
                        op_page_limit=PER_ACTOR, change_page_limit=change_page)
    directory = tmp_path / 'runner'
    directory.mkdir()
    reader = LiveReader(run_dir, directory, settings)
    windows = []

    def curate(read, window, label, **route):
        windows.append(window)
        return Outcome('sealed', (), session_id=label)

    runner = Runner(directory, SESSION, snapshot=reader, session_call=curate, look=look, settings=settings, clock=Clock(),
                    sleep=lambda seconds: None, run=run_dir, drain_session=SESSION)
    write_drain_request(directory / 'drain-request.json', SESSION, OPERATIONS,
                        dict(actor_id=f'actor-{ACTORS}', op_seq=OPERATIONS, operation=f'{OPERATIONS:032x}'), None)
    reached, polls, poll_seconds = None, 0, []
    while True:
        previous = reader.model.cursors()
        began = time.perf_counter()
        more = runner.poll()
        poll_seconds.append(time.perf_counter() - began)
        current = reader.model.cursors()
        polls += 1
        assert 0 <= current[0] - previous[0] <= PER_ACTOR and 0 <= current[1] - previous[1] <= change_page
        if reached is None and runner.cursor >= OPERATIONS:
            reached = polls
        if runner.cursor >= OPERATIONS and current[1] < final_change:
            assert more and runner.state != 'ended', 'the drain ended with amendments still unread'
        if not more:
            break
    assert runner.reason == 'drained' and runner.cursor == OPERATIONS and reader.model.cursors() == (OPERATIONS, final_change)
    assert len(windows) == ACTORS and reached is not None and polls - reached >= final_change // change_page - reached - 1
    assert reader.model.db.execute("SELECT COUNT(*) FROM sources WHERE state='evicted'").fetchone()[0] == len(frames)
    first, last = statistics.median(poll_seconds[:100]), statistics.median(poll_seconds[-100:])
    assert last <= 3 * first + 0.02                                    # an hour-72 poll costs what an hour-0 poll does
    reader.model.close()
    METRICS.update(amendment_drain_polls=polls, operations_examined_at_poll=reached)

    # The viewer over an evaluation record of the same scale: one page of steps or amendments costs the same early and
    # late, and reads the steps' extent from the record's metadata, never by counting the table.
    from harness.evaluation.core.records import RecordWriter, StepRow, open_readonly
    from harness.viewer import views
    record = tmp_path / 'record.sqlite3'
    base = dict(core_version=4, binding_id='fake', binding_version=3, game_time_unit='seconds', run='run',
                run_dir=str(run_dir), session=SESSION, arm=None, memory_store=None, state='live', created_wall=WALL0,
                last_seq=OPERATIONS, first_in_play_seq=None, inputs={})
    with RecordWriter.create(record, base, replace=True) as writer, writer.transaction():
        writer.append_steps((StepRow(seq, f'{seq:032x}', f'actor-{(seq - 1) // PER_ACTOR + 1}', 'observe', synthetic_wall(seq),
                                     seq, None, None, None, 'in_play', f'{SESSION}-{seq}' if seq % FRAME_EVERY == 0 else None,
                                     None, None, 'retained' if seq % FRAME_EVERY == 0 else None)
                             for seq in range(1, OPERATIONS + 1)), [])
        for batch in range(0, len(frames), 64):
            writer.amend_evicted(identity for identity, _ in frames[batch:batch + 64])
    connection = open_readonly(record)
    try:
        early = median_seconds(lambda: views.steps(connection, 0, 100))
        late = median_seconds(lambda: views.steps(connection, 0, 100, before=OPERATIONS + 1))
        assert late <= 3 * early + 0.005
        page = views.steps(connection, 0, 100, before=OPERATIONS + 1)
        assert (page['first_seq'], page['last_seq'], page['total']) == (1, OPERATIONS, OPERATIONS)
        assert page['amended_through'] == -(-len(frames) // 64)
        after, seen = 0, 0
        while True:
            amendments = views.frame_amendments(connection, after, 100)
            assert len(amendments['items']) <= 128
            seen += len(amendments['items'])
            if amendments['next'] is None:
                break
            after = amendments['next']
        assert seen == len(frames)
    finally:
        connection.close()


def test_the_synthetic_72_hour_run_report():
    """The metrics this fixture measured, printed with `-s`; skipped when the scale tests did not run first."""
    if not {'early_poll_ms', 'status_bytes', 'sleep_segments'} <= METRICS.keys():
        pytest.skip('the scale measurements were not collected in this selection')
    assert {'operations', 'publications', 'actors', 'early_poll_ms', 'late_poll_ms', 'status_bytes'} <= METRICS.keys()
    print('\n72-hour synthetic scale report: ' + json.dumps(METRICS, sort_keys=True))
