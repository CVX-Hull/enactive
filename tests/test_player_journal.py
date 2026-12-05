"""Journal persistence and old-store rejection."""
import sqlite3
import time
import pytest
from harness.player.contracts import PlayerError
from harness.player.journal import Journal
from test_computer_runtime import make_runtime


def test_journal_reopens_and_preserves_calls_and_hint(tmp_path):
    path = tmp_path/'journal'
    with Journal(path) as journal:
        assert journal.record_call('id', 'actor-1', 'player_hint', {'intent': 'remember', 'text': 'hello'})
        hint = journal.hint('id', 'actor-1', 'hello', [], 'remember', [])
    with Journal(path) as journal:
        assert journal.hints() == [hint]
        assert journal.calls() == [dict(id='id', actor_id='actor-1', tool='player_hint', arguments={'intent': 'remember', 'text': 'hello'})]
        assert not journal.record_call('id', 'actor-1', 'player_hint', {'text': 'hello', 'intent': 'remember'})
        with pytest.raises(PlayerError, match='conflicts'):
            journal.record_call('id', 'actor-2', 'player_hint', {'intent': 'remember', 'text': 'hello'})


def test_unsupported_store_rejected_without_mutation(tmp_path):
    path = tmp_path/'old'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE metadata(schema TEXT)')
        db.execute("INSERT INTO metadata VALUES ('player-journal/1')")
        db.execute('PRAGMA user_version=1')
    before = path.read_bytes()
    with pytest.raises(PlayerError, match='Unsupported player store'):
        Journal(path)
    assert path.read_bytes() == before


def test_source_references_resolve_verified_store_pixels_or_report_eviction(tmp_path):
    journal_dir = tmp_path / 'journal'
    journal_dir.mkdir()
    path = journal_dir / 'player.sqlite3'
    runtime, channel, actor = make_runtime(tmp_path, storage=dict(
        floor_bytes=1, finish_bytes=1, recent_frame_seconds=0, pin_all_frames=False))
    store = runtime.store
    try:
        operation, png = runtime.observe(actor['actor_id'])
        source_id = operation['source']['source_id']
        metadata = store.source_status(source_id)['metadata']
        assert png == channel.png and metadata is not None
        with Journal(path) as journal:
            with pytest.raises(PlayerError, match='integrity'):
                journal.register_source(source_id, lambda _: ('retained', metadata, png + b'changed'))
            journal.register_source(source_id, store.read_source_bytes)
            journal.register_source(source_id, store.read_source_bytes)
        with sqlite3.connect(path) as db:
            assert db.execute('SELECT schema FROM metadata').fetchall() == [('player-journal/2',)]
            assert [column[1] for column in db.execute('PRAGMA table_info(sources)')] == ['source_id', 'sha256']
            assert db.execute('SELECT * FROM sources').fetchall() == [(source_id, metadata['sha256'])]
        assert not list(journal_dir.rglob('*.png'))
        with Journal(path) as journal:
            assert journal.read_source(source_id, store.read_source_bytes) == ('retained', metadata, png)
            assert journal.read_source('unreferenced', store.read_source_bytes) == ('missing', None, None)
            store.release_pin('latest_view', actor['actor_id'], source_id)
            assert store.evict_oldest_unpinned(now=time.time() + 1, free_bytes_fn=lambda _: 0)['evicted_count'] == 1
            assert journal.read_source(source_id, store.read_source_bytes) == ('evicted', metadata, None)
            with pytest.raises(PlayerError, match='evicted'):
                journal.register_source(source_id, store.read_source_bytes)
            with pytest.raises(PlayerError, match='SHA'):
                journal.read_source(source_id, lambda _: ('evicted', dict(metadata, sha256='f' * 64), None))
            assert not channel.stopped.is_set()
    finally:
        runtime.close()
