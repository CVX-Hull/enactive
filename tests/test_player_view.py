"""Actor serialization over real service records; no native/game/provider calls."""
from contextlib import asynccontextmanager
import copy
import json
import signal
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch
import uuid

import anyio
from mcp import types
import pytest

from harness.application import Application
from harness.computer.protocol import ControlError
from harness.contracts import PLAYER_SOURCE_READ, SOURCE_RECALL_NOTE
from harness.player.contracts import PlayerError, canonical
from harness.player.journal import Journal
from harness.player_mcp import StopRequests, make_server, run
from harness.player_view import UnsupportedResult, actor_error, actor_result, short_result
from tests.player_service_fixture import write_empty_knowledge
from test_computer_runtime import counts, make_runtime, key


OPAQUE = dict(remaining={'requests': 987654}, deadline_monotonic=123456,
              schema='computer-operation/999', value={'remaining': 'player meaning'})


@pytest.fixture
def service(tmp_path):
    runtime, channel, actor = make_runtime(tmp_path)
    memory = Journal(tmp_path / 'player.sqlite3')
    app = Application(runtime, memory, tmp_path / 'contexts',knowledge=write_empty_knowledge(tmp_path))
    try:
        yield app, runtime, channel, actor
    finally:
        runtime.close()
        memory.close()


def call(app, actor, name, args):
    return app.call(actor['token'], name, dict(args, intent='test'), uuid.uuid4().hex)[0]


def test_direct_collection_handoff_and_accounting_stay_original(service):
    app, runtime, channel, actor = service
    raw = call(app, actor, 'computer_input', {'actions': [key()]})
    original = copy.deepcopy(raw)
    before = counts(runtime.store)
    view = actor_result(raw)
    assert view['schema'] == 'player-computer-operation/2'
    assert 'remaining' not in view and 'deadline_monotonic' not in view
    assert view['receipts'] == original['receipts']
    assert view['source'] == original['source']
    for field in ('operation_id', 'actor_id', 'session', 'status', 'created_wall', 'kind'):
        assert view[field] == original[field]
    collected = call(app, actor, 'computer_result', {'operation_id': raw['operation_id']})
    assert actor_result(collected) == view
    assert raw == original and runtime.store.operation(raw['operation_id']) == original
    assert counts(runtime.store) == before
    assert [item[0] for item in channel.calls] == ['input', 'observe']
    handoff = call(app, actor, 'player_handoff', {'summary': 'unfinished'})
    assert actor_result(handoff)['handoff'] == handoff['handoff']
    assert actor_result(handoff)['status'] == 'sealed'


def test_malformed_collection_id_keeps_repairable_feedback_without_computer_calls(service):
    app,runtime,channel,actor=service
    with pytest.raises(ControlError) as failure:
        call(app,actor,'computer_result',{'operation_id':'typo'})
    view=actor_result(dict(schema='player-error/1',error='ControlError',reason=str(failure.value),submission='rejected'))
    assert view['reason']=='Operation ID must be 32 lowercase hexadecimal characters'
    assert view['input_replayed'] is False and channel.calls==[] and counts(runtime.store)['inputs']==0


def test_controller_diagnostics_are_bounded_but_native_receipts_are_exact(service):
    app, runtime, channel, actor = service
    channel.unknown = True
    raw = call(app, actor, 'computer_input', {'actions': [key()]})
    raw['reason'] = 'Original trial has 987654 requests remaining'
    raw['receipts'][0]['reason'] = 'Controller private diagnostic 987654'
    view = actor_result(raw)
    assert view['status'] == 'unknown'
    assert '987654' not in canonical(view)
    assert view['receipts'][0]['id'] == raw['receipts'][0]['id']
    native = dict(raw['receipts'][0], schema='computer-receipt/2', disposition='partial', emitted_events=1)
    raw['receipts'] = [native]
    assert actor_result(raw)['receipts'] == [native]
    local = dict(native, schema='computer-local/1', disposition='rejected', emitted_events=0,
                 reason='Private controller remaining=987654')
    local_view = actor_result(dict(raw, status='refused', receipts=[local]))
    assert local_view['receipts'][0]['disposition'] == 'rejected'
    assert '987654' not in canonical(local_view)
    # A late native receipt adds evidence to the original unknown operation;
    # projection never rewrites its terminal status or sends input again.
    late_receipt = dict(native, disposition='delivered', emitted_events=2)
    channel.late[native['id']] = (late_receipt, None)
    before = counts(runtime.store)
    collected = call(app, actor, 'computer_result', {'operation_id': raw['operation_id']})
    late_view = actor_result(collected)
    assert late_view['status'] == 'unknown'
    assert [r['schema'] for r in late_view['receipts']] == ['computer-transport/2', 'computer-receipt/2']
    assert late_view['receipts'][-1] == late_receipt
    assert counts(runtime.store) == before
    with pytest.raises(ValueError):
        call(app, actor, 'computer_input', {'actions': [key()]})
    assert len(channel.calls) == 1


def test_transport_error_stop_and_validation_paths_preserve_control_facts(service):
    app, runtime, channel, actor = service
    raw = dict(schema='player-transport/1', operation_id='b'*32, session=runtime.session,
               actor_id=actor['actor_id'], kind='computer_input', status='unknown', reason='987654 left',
               collect_with='computer_result', input_replayed=False)
    result = actor_result(raw)
    assert result['schema'] == 'player-transport/2' and result['status'] == 'unknown'
    assert result['operation_id'] == raw['operation_id'] and result['input_replayed'] is False
    assert '987654' not in canonical(result) and raw['reason'] == '987654 left'
    error = dict(schema='player-error/1', error='ControlError', reason='987654 left',
                 operation_id='b'*32, submission='uncertain')
    assert actor_result(error)['submission'] == 'uncertain'
    assert actor_result(error)['operation_id'] == error['operation_id']
    for feedback in ('Unsupported basic key', 'Pointer exceeds original full-image coordinates',
                     "Invalid player data: 'view_schema' is a required property"):
        assert actor_result(dict(error, reason=feedback))['reason'] == feedback
    for feedback in ('Missing sources reference: absent', 'Integer must be within 1..96',
                     'Source unavailable: absent', 'Context selects at most 32 roots'):
        assert actor_result(dict(error, error='PlayerError', reason=feedback))['reason'] == feedback
        assert actor_error(PlayerError(feedback))['reason'] == feedback
    stop = call(app, actor, 'computer_stop', {})
    projected = actor_result(stop)
    assert projected['stop_requested'] == stop['stop_requested']
    assert projected['native_pause_confirmed'] == stop['native_pause_confirmed']
    assert actor_error(RuntimeError('987654 left'))['schema'] == 'player-error/2'
    assert '987654' not in canonical(actor_error(RuntimeError('987654 left')))


def test_unknown_envelopes_and_nested_versions_never_pass_through(service):
    app, runtime, channel, actor = service
    raw = call(app, actor, 'computer_observe', {})
    for bad in (dict(raw, schema='computer-operation/99'), dict(raw, surprise=987654),
                dict(raw, receipts=[dict(raw['receipts'][0], schema='computer-receipt/99')])):
        with pytest.raises(UnsupportedResult):
            actor_result(bad)
    for bad in ({'schema': 'unknown/1', 'value': OPAQUE}, {'remaining': 987654},
                {'schema': 'player-program/1', 'code': 'old executable'}):
        with pytest.raises(UnsupportedResult):
            actor_result(bad)
    assert actor_error(UnsupportedResult('PRIVATE'))['error'] == 'unsupported_result'
    nested = dict(schema='player-service-result/1', operation_id='b'*32, actor_id=actor['actor_id'],
                  kind='player_program_run', status='completed', value={'schema': 'player-program-run/99'},
                  progress={'steps': []}, grants_authority=False)
    with pytest.raises(UnsupportedResult):
        actor_result(nested)
    nested.update(status='pending', value=None, collected_operations=[dict(raw, schema='computer-operation/99')])
    with pytest.raises(UnsupportedResult):
        actor_result(nested)


def test_real_adapter_instructions_are_identical_across_actors_and_name_no_identity():
    # The host's system prompt embeds these instructions, so per-actor text here would change every
    # successor's request prefix; the host-side serialization tests use a fixture server instead.
    seen = []
    for session, actor in (('a' * 32, 'actor-1'), ('c' * 32, 'actor-2')):
        client = SimpleNamespace(config={'session': session, 'actor_id': actor}, call=lambda name, args: None)
        with patch('harness.player_mcp.Server') as server:
            make_server(client)
        text = server.call_args.kwargs['instructions']
        assert session not in text and actor not in text
        seen.append(text)
    assert seen[0] == seen[1]


def test_mcp_projects_success_errors_and_unknown_result_without_image_leak(service):
    app, runtime, channel, actor = service
    raw = call(app, actor, 'computer_observe', {})
    client = SimpleNamespace(config={'session': runtime.session, 'actor_id': actor['actor_id']},
                             call=lambda name, args: (raw, channel.png, False))
    # Capture the real adapter callback; exercise exactly its serialization and
    # exception path without starting a native receiver or provider connection.
    with patch('harness.player_mcp.Server') as server:
        make_server(client)
        callback = server.call_args.kwargs['on_call_tool']
    async def invoke():
        return await callback(None, types.CallToolRequestParams(name='computer_observe', arguments={}))
    result = anyio.run(invoke)
    assert json.loads(result.content[0].text) == short_result(actor_result(raw))
    assert result.structured_content == actor_result(raw)
    assert result.content[1].mime_type == 'image/png'
    raw['schema'] = 'computer-operation/99'
    result = anyio.run(invoke)
    assert result.is_error and len(result.content) == 1
    assert json.loads(result.content[0].text)['error'] == 'unsupported_result'
    transport = dict(schema='player-transport/1', operation_id='b'*32, session=runtime.session,
                     actor_id=actor['actor_id'], kind='computer_input', status='unknown', reason='987654 left',
                     collect_with='computer_result', input_replayed=False)
    client.call = lambda name, args: (transport, None, False)
    result = anyio.run(invoke)
    assert json.loads(result.content[0].text) == actor_result(transport)
    error = dict(schema='player-error/1', error='ControlError', reason='Unsupported basic key', submission='none')
    client.call = lambda name, args: (error, None, True)
    result = anyio.run(invoke)
    assert result.is_error and json.loads(result.content[0].text) == actor_result(error)
    client.call = lambda name, args: (_ for _ in ()).throw(RuntimeError('987654 left'))
    result = anyio.run(invoke)
    assert result.is_error and '987654' not in result.content[0].text


def mcp_call(client, name, args=None):
    """One call through the real adapter callback, with a stand-in for the HTTP client."""
    with patch('harness.player_mcp.Server') as server:
        make_server(client)
        callback = server.call_args.kwargs['on_call_tool']
    async def invoke():
        return await callback(None, types.CallToolRequestParams(name=name, arguments=args or {}))
    return anyio.run(invoke)


def test_short_result_of_a_completed_input_with_a_frame_and_the_full_record_kept(service):
    app, runtime, channel, actor = service
    raw = call(app, actor, 'computer_input', {'actions': [key()]})
    client = SimpleNamespace(config={}, call=lambda name, args: (copy.deepcopy(raw), channel.png, False))
    result = mcp_call(client, 'computer_input', {'actions': [key()]})
    shown = json.loads(result.content[0].text)
    assert shown == dict(schema='player-computer-result/2', status='completed',
                         source_id=raw['source']['source_id'], width=4, height=4, source_state='retained')
    full = actor_result(raw)
    assert result.structured_content == full and full['schema'] == 'player-computer-operation/2'
    assert len(result.content[0].text) * 8 < len(canonical(full))
    assert [part.type for part in result.content] == ['text', 'image']
    # The session database keeps the original receipts, and the call changed nothing in it.
    stored = runtime.store.operation(raw['operation_id'])
    assert stored == raw and stored['receipts'][0]['schema'] == 'computer-receipt/2'
    assert actor_result(stored)['receipts'] == result.structured_content['receipts']
    # The host and the trace read the full record; none of it is in what the model reads.
    for field in ('session', 'actor_id', 'receipts', 'created_wall', 'kind', 'operation_id'):
        assert field not in shown


def test_short_result_of_an_input_with_no_frame_and_of_an_observe(service):
    app, runtime, channel, actor = service
    raw = call(app, actor, 'computer_input', {'actions': [key()]})
    bare = dict(raw, source=None)
    result = mcp_call(SimpleNamespace(config={}, call=lambda name, args: (bare, None, False)), 'computer_input')
    assert json.loads(result.content[0].text) == dict(schema='player-computer-result/2', status='completed')
    assert [part.type for part in result.content] == ['text']
    assert result.structured_content == actor_result(bare)
    seen = call(app, actor, 'computer_observe', {})
    result = mcp_call(SimpleNamespace(config={}, call=lambda name, args: (seen, channel.png, False)), 'computer_observe')
    assert json.loads(result.content[0].text) == dict(schema='player-computer-result/2', status='completed',
        source_id=seen['source']['source_id'], width=4, height=4, source_state='retained')
    assert result.structured_content == actor_result(seen)
    unread = dict(seen, image_unavailable=True, image_limit_bytes=1, image_note='Full source remains retained')
    result = mcp_call(SimpleNamespace(config={}, call=lambda name, args: (unread, None, False)), 'computer_observe')
    assert json.loads(result.content[0].text)['image_unavailable'] is True


def test_short_result_of_a_partial_or_unknown_delivery_names_the_operation_and_the_next_step(service):
    app, runtime, channel, actor = service
    channel.unknown = True
    raw = call(app, actor, 'computer_input', {'actions': [key()]})
    assert raw['status'] == 'unknown'
    prefix = {'actions': 2, 'delivered': 1, 'remaining': 'refused', 'reason': 'Unsupported basic key'}
    for status, delivery, next_step in (('unknown', raw['delivery'], 'computer_result'),
                                        ('partial', prefix, 'Observe before continuing')):
        record = dict(raw, status=status, delivery=delivery)
        result = mcp_call(SimpleNamespace(config={}, call=lambda name, args: (record, None, False)), 'computer_input')
        shown = json.loads(result.content[0].text)
        assert shown['status'] == status and shown['operation_id'] == raw['operation_id']
        assert 'never replayed' in shown['reason'] and next_step in shown['reason']
        assert 'delivery' not in shown and 'observation' not in shown
        assert 'receipts' not in shown and 'session' not in shown and 'actor_id' not in shown
        assert result.structured_content['receipts'] == actor_result(record)['receipts']
    pending = dict(raw, status='pending', source=None)
    shown = short_result(actor_result(pending))
    assert shown['operation_id'] == raw['operation_id'] and 'computer_result' in shown['reason']
    refused = short_result(actor_result(dict(raw, status='refused', reason='Unsupported basic key')))
    assert refused['status'] == 'refused' and refused['reason'] == 'Unsupported basic key'
    assert refused['operation_id'] == raw['operation_id']  # a refusal can follow a part-delivered batch


def test_unknown_or_unfinished_input_keeps_its_known_prefix_and_a_collected_frame_is_not_denied(service):
    """I2: the model reads the delivered prefix of an unresolved input, and never "no new observation"
    beside a frame collected after the operation ended."""
    app, runtime, channel, actor = service
    channel.unknown = True
    raw = call(app, actor, 'computer_input', {'actions': [key()]})
    unresolved = dict(actions=3, delivered=2, remaining='unresolved', reason='Native receive failed')
    for status in ('unknown', 'pending'):
        shown = actor_result(dict(raw, status=status, delivery=unresolved))
        assert shown['reason'].startswith('Delivered 2 of 3 basic actions; the effect of the rest is unknown.')
        assert 'never replayed' in shown['reason'] and 'computer_result' in shown['reason']
    crashed = dict(actions=3, delivered=1, remaining='not_attempted', reason='Custodian ended')
    assert actor_result(dict(raw, status='pending', delivery=crashed))['reason'].startswith(
        'Delivered 1 of 3 basic actions; the rest were not attempted.')
    late = dict(raw, kind='observe', status='unknown', reason='Native receive failed', delivery=None,
                observation=dict(status='captured', reason=None))
    reason = actor_result(late)['reason']
    assert 'no new observation' not in reason and reason.startswith('Observation collected after the operation ended')


def test_computer_result_returns_the_full_record_and_every_other_result_is_unchanged(service):
    app, runtime, channel, actor = service
    raw = call(app, actor, 'computer_input', {'actions': [key()]})
    collected = call(app, actor, 'computer_result', {'operation_id': raw['operation_id']})
    result = mcp_call(SimpleNamespace(config={}, call=lambda name, args: (collected, channel.png, False)),
                      'computer_result', {'operation_id': raw['operation_id']})
    assert json.loads(result.content[0].text) == actor_result(collected)
    assert json.loads(result.content[0].text)['receipts'] and result.structured_content is None
    handoff = call(app, actor, 'player_handoff', {'summary': 'unfinished'})
    result = mcp_call(SimpleNamespace(config={}, call=lambda name, args: (handoff, None, False)), 'player_handoff')
    assert json.loads(result.content[0].text) == dict(schema='player-computer-result/2', status='sealed')
    assert result.structured_content['handoff'] == handoff['handoff']


def test_a_recalled_current_session_frame_names_its_capturing_actor_and_operation_never_the_reader(service):
    """`player-source-read/3` (#1445): a successor reading its predecessor's frame sees who captured it and when."""
    app, runtime, channel, actor = service
    first = call(app, actor, 'computer_observe', {})
    call(app, actor, 'computer_observe', {})
    handoff = call(app, actor, 'player_handoff', {'summary': 'unfinished'})
    runtime.confirm_quiescent(actor['actor_id'], handoff['operation_id'], host_quiescent=True)
    successor = runtime.add_actor()
    read = call(app, successor, 'player_source', {'source_id': first['source']['source_id']})
    assert read['schema'] == PLAYER_SOURCE_READ and read['status'] == 'available'
    assert read['origin'] == dict(session=runtime.session, actor=actor['actor_id'], op_seq=first['seq'],
                                  scope='current-session')
    assert read['origin']['actor'] != successor['actor_id']
    assert read['recall'] == SOURCE_RECALL_NOTE and read['clickable'] is True
    assert actor_result(read)['origin'] == read['origin']
    # The projection refuses a reader-less, sequence-less or mislabelled origin and a missing recall label.
    for bad in (dict(read, origin=dict(read['origin'], actor=None)), dict(read, origin=dict(read['origin'], op_seq=None)),
                dict(read, origin=dict(read['origin'], scope='ancestor-session')),
                dict(read, origin={k: v for k, v in read['origin'].items() if k != 'scope'}),
                {k: v for k, v in read.items() if k != 'recall'}, dict(read, recall='A new observation.')):
        with pytest.raises(UnsupportedResult):
            actor_result(bad)


def test_an_old_result_version_is_not_a_current_operation_record(service):
    app, runtime, channel, actor = service
    with pytest.raises(UnsupportedResult):
        short_result(dict(actor_result(call(app, actor, 'computer_observe', {})), schema='player-computer-result/1'))
    with pytest.raises(UnsupportedResult):
        short_result(call(app, actor, 'computer_observe', {}))


@pytest.mark.parametrize('reason', ['Cannot write journal: database is locked', 'Cannot read source: disk I/O error',
                                    'Cannot open current player journal: file is not a database'])
def test_a_player_store_failure_reaches_the_model_without_the_storage_engines_text(reason):
    """R-REGRESSION (#946): every PlayerError text passed through, including SQLite's own error text."""
    failure = reason.split(':')[0]
    for view in (actor_result(dict(schema='player-error/1', error='PlayerError', reason=reason, submission='none')),
                 actor_error(PlayerError(reason))):
        assert view['reason'].startswith(failure + ';') and reason.split(': ')[1] not in view['reason'], view
    prefixed = actor_result(dict(schema='player-error/1', error='ControlError', reason='PlayerError: ' + reason, submission='none'))
    assert prefixed['reason'].startswith('PlayerError: ' + failure + ';') and reason.split(': ')[1] not in prefixed['reason']
    # Actionable player-data feedback still reads as written.
    actionable = 'Handoff summary must be within 8192 characters'
    assert actor_error(PlayerError(actionable))['reason'] == actionable


@pytest.mark.parametrize('retired', ['Unknown memory-query fields', 'Yield/done actions must be null',
    'Selection requires exactly crop and size', 'Selection size requires two dimensions', 'Crop requires x,y,width,height',
    'Crop exceeds the captured image', 'Program duration must be finite within (0,20] seconds'])
def test_retired_controller_texts_are_no_longer_passed_through(retired):
    view = actor_result(dict(schema='player-error/1', error='ControlError', reason=retired, submission='none'))
    assert view['reason'].startswith('Service unavailable')


def test_a_cancelled_call_fences_at_once_without_blocking_the_event_loop():
    """R-REGRESSION (#946): the cancellation handler sent the stop's HTTP request on the event loop."""
    release, stopped = threading.Event(), []

    def stop(reason):
        stopped.append((threading.current_thread(), reason))
        release.wait(5)

    client = SimpleNamespace(config={}, call=lambda name, args: release.wait(5), stop=stop)
    stops = StopRequests(client)
    with patch('harness.player_mcp.Server') as server:
        make_server(client, stops)
        callback = server.call_args.kwargs['on_call_tool']

    async def cancelled():
        with anyio.move_on_after(.2):
            await callback(None, types.CallToolRequestParams(name='computer_input', arguments={}))
    started = time.monotonic()
    try:
        anyio.run(cancelled)
        elapsed = time.monotonic() - started
    finally:
        release.set()
        stops.join()
    assert elapsed < 2, elapsed
    assert [(thread is threading.main_thread(), reason) for thread, reason in stopped] == [
        (False, 'MCP operation cancelled; original collection only')]


def test_a_signal_fences_without_blocking_its_handler_or_retiring(tmp_path):
    """R-REGRESSION (#946): the SIGINT/SIGTERM path must fence on a worker thread without retiring."""
    from contextlib import contextmanager

    release, events = threading.Event(), []

    class Client:
        def stop(self, reason):
            events.append(('stop', threading.current_thread() is threading.main_thread(), reason))
            release.wait(5)

        def close(self):
            events.append(('close', threading.current_thread() is threading.main_thread(), None))

    @contextmanager
    def fake_signals(*_sigs):
        async def _iter():
            started = time.monotonic()
            yield signal.SIGTERM
            events.append(('handled', time.monotonic() - started < 1, None))
        yield _iter()

    async def serve(read, write, options):
        threading.Timer(.2, release.set).start()
        await anyio.sleep(5)

    @asynccontextmanager
    async def stdio():
        yield None, None
    with (patch('harness.player_mcp.PlayerClient', return_value=Client()),
          patch('harness.player_mcp.anyio.open_signal_receiver', side_effect=fake_signals),
          patch('harness.player_mcp.make_server', return_value=SimpleNamespace(run=serve, create_initialization_options=lambda: None)),
          patch('harness.player_mcp.stdio_server', stdio)):
        anyio.run(run, tmp_path / 'actor.json')
    assert events == [('stop', False, 'MCP signal cancellation')]
