"""Current player journal composition over an explicit receiver double."""
import json
import uuid
import pytest

from harness.application import Application
from harness.player.journal import Journal
from harness.player.contracts import PlayerError
from tests.player_service_fixture import write_empty_knowledge
from test_computer_runtime import make_runtime, key


def test_hint_identity_sources_collection_and_conflicts(tmp_path):
    runtime, channel, actor = make_runtime(tmp_path)
    journal = Journal(tmp_path/'player.sqlite3')
    app = Application(runtime, journal, tmp_path/'contexts', knowledge=write_empty_knowledge(tmp_path))
    try:
        frame, _ = runtime.observe(actor['actor_id'])
        source_id = frame['source']['source_id']
        request_id = uuid.uuid4().hex
        args = dict(text='A fallible hint', source_ids=[source_id], about=['stream-location'], kind='question', intent='record observation', cites=['citation'])
        first, _ = app.call(actor['token'], 'player_hint', args, request_id)
        assert app.call(actor['token'], 'player_hint', args, request_id)[0] == first
        assert journal.read_source(source_id, runtime.store.read_source_bytes)[2] == channel.png
        assert journal.hints() == [first] and first['id'] == request_id
        assert first['about'] == ['stream-location'] and first['kind'] == 'question'
        for invalid in (dict(kind=None), dict(kind='prediction'), dict(about=['id', 'id']),
                        dict(about=['a' * 65]), dict(about=['malformed_id']), dict(about='id'),
                        dict(about=[f'key-{i}' for i in range(17)])):
            with pytest.raises(PlayerError, match='Hint (kind|about)'):
                app.call(actor['token'], 'player_hint', dict(args, **invalid), uuid.uuid4().hex)
        result, _ = app.call(actor['token'], 'player_result', dict(operation_id=request_id, intent='collect'), uuid.uuid4().hex)
        assert result == dict(schema='player-service-result/2', operation_id=request_id, actor_id=actor['actor_id'], kind='player_hint', status='completed', value=first, grants_authority=False)
        with pytest.raises(PlayerError, match='conflicts'):
            app.call(actor['token'], 'player_hint', dict(args, text='different'), request_id)
        assert app.submission_status(actor['actor_id'], request_id) == 'uncertain'
    finally:
        runtime.close(); journal.close()


def test_calls_do_not_imply_submission_and_native_retries_do_not_dispatch(tmp_path):
    runtime, channel, actor = make_runtime(tmp_path)
    journal = Journal(tmp_path/'player.sqlite3')
    app = Application(runtime, journal, tmp_path/'contexts', knowledge=write_empty_knowledge(tmp_path))
    try:
        missing = uuid.uuid4().hex
        with pytest.raises(ValueError):
            app.call(actor['token'], 'player_hint', dict(text='x', source_ids=['missing'], intent='remember'), missing)
        assert app.submission_status(actor['actor_id'], missing) == 'none'
        request_id = uuid.uuid4().hex
        args = dict(actions=[key()], intent='move')
        first, _ = app.call(actor['token'], 'computer_input', args, request_id)
        count = len(channel.calls)
        assert app.call(actor['token'], 'computer_input', args, request_id)[0] == first
        assert len(channel.calls) == count
        with pytest.raises(PlayerError, match='conflicts'):
            app.call(actor['token'], 'player_hint', dict(text='x', intent='remember'), request_id)
    finally:
        runtime.close(); journal.close()


def test_handoff_packet_is_summary_hint(tmp_path):
    runtime, _, actor = make_runtime(tmp_path)
    journal = Journal(tmp_path/'player.sqlite3')
    app = Application(runtime, journal, tmp_path/'contexts', knowledge=write_empty_knowledge(tmp_path))
    try:
        result, _ = app.call(actor['token'], 'player_handoff', dict(summary='unfinished', intent='handoff'), uuid.uuid4().hex)
        packet = json.loads((tmp_path/'contexts'/f"{result['handoff']['context_id']}.json").read_text())
        assert packet['schema'] == 'player-handoff-context/2' and packet['summary_is_hint'] is True
        assert packet['summary'] == 'unfinished' and 'knowledge' not in packet
    finally:
        runtime.close(); journal.close()


@pytest.mark.parametrize('args', [{}, {'intent': ''}, {'intent': 'x\ny'}, {'intent': 'x'*513}, {'intent': 'x', 'cites': ['a','a']}, {'intent': 'x', 'cites': ['a']*17}])
def test_common_metadata_is_required_and_validated(tmp_path, args):
    runtime, channel, actor = make_runtime(tmp_path)
    journal = Journal(tmp_path/'player.sqlite3')
    app = Application(runtime, journal, tmp_path/'contexts', knowledge=write_empty_knowledge(tmp_path))
    try:
        with pytest.raises(PlayerError):
            app.call(actor['token'], 'computer_observe', args, uuid.uuid4().hex)
        assert channel.calls == [] and journal.calls() == []
    finally:
        runtime.close(); journal.close()


def test_advertised_schemas_have_stable_required_metadata():
    from jsonschema import Draft202012Validator
    from harness.player_tools import tool_specs

    for _ in range(2):
        for _, schema in tool_specs().values():
            Draft202012Validator.check_schema(schema)
            assert schema['required'].count('intent') == 1
            assert 'cites' in schema['properties']


def test_source_availability_declares_current_pixels_only_after_custodys_verified_read(tmp_path):
    """A retained row whose file exists but no longer matches its digest is indexed, never available."""
    runtime, channel, actor = make_runtime(tmp_path)
    journal = Journal(tmp_path/'player.sqlite3')
    app = Application(runtime, journal, tmp_path/'contexts', knowledge=write_empty_knowledge(tmp_path))
    try:
        intact, _ = runtime.observe(actor['actor_id'])
        channel.capture += 1
        corrupt, _ = runtime.observe(actor['actor_id'])
        intact_id, corrupt_id = intact['source']['source_id'], corrupt['source']['source_id']
        assert app.source_availability([intact_id, corrupt_id]) == dict(
            schema='player-source-availability/1', session=runtime.session,
            indexed=sorted([intact_id, corrupt_id]), available=sorted([intact_id, corrupt_id]))
        path = runtime.store.source_status(corrupt_id)['path']
        path.write_bytes(path.read_bytes() + b'tampered')  # present, but no longer the recorded pixels
        value = app.source_availability([intact_id, corrupt_id])
        assert value['indexed'] == sorted([intact_id, corrupt_id]) and value['available'] == [intact_id]
        # Custody's verified read treats the corrupt retained pixels as an integrity failure and fences input.
        assert channel.stopped.is_set()
    finally:
        runtime.close(); journal.close()
