"""Actual loopback service over a receiver double; no native/game acceptance."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time
import uuid
from unittest.mock import patch

import pytest

from harness.application import Application
from harness.player.journal import Journal
from harness.server import serve
from harness.player_client import PlayerClient
from tests.player_service_fixture import write_empty_knowledge
from test_computer_runtime import make_runtime,key


@pytest.fixture
def service(tmp_path):
    runtime,channel,actor=make_runtime(tmp_path)
    memory=Journal(tmp_path/'player.sqlite3')
    app=Application(runtime,memory,tmp_path/'contexts',knowledge=write_empty_knowledge(tmp_path))
    server,thread=serve(app,0)
    config=tmp_path/'actor.json';config.write_text(json.dumps(dict(schema='player-adapter/2',
        base_url=f'http://127.0.0.1:{server.server_port}',session=runtime.session,**actor)))
    try:yield app,channel,actor,server.server_port,PlayerClient(config)
    finally:
        server.shutdown();server.server_close();thread.join(2);runtime.close();memory.close()


def actor_call(client, tool, args):
    return client.call(tool,{'intent':'Exercise the fixture '+tool,**args})


def post(port,path,value,token=None,origin=None,fence_token=None):
    if path == '/api/tool' and isinstance(value.get('arguments'),dict):
        value = dict(value,arguments={'intent':'Exercise the fixture '+value['tool'],**value['arguments']})
    conn=HTTPConnection('127.0.0.1',port,timeout=3)
    headers={'Content-Type':'application/json'}
    if token:headers['Authorization']='Bearer '+token
    if origin:headers['Origin']=origin
    if fence_token is not None:headers['X-Enactive-Fence-Token']=fence_token
    try:
        conn.request('POST',path,json.dumps(value),headers)
        reply=conn.getresponse();return reply.status,json.loads(reply.read())
    finally:conn.close()


def test_adapter_exact_image_and_duplicate_original_id(service):
    app,channel,actor,port,client=service
    value,png,error=actor_call(client,'computer_observe',{})
    assert not error and png==channel.png and value['source']['schema']=='computer-source/1'
    identity=uuid.uuid4().hex
    request=dict(operation_id=identity,tool='computer_input',arguments=dict(actions=[key()]))
    status,first=post(port,'/api/tool',request,actor['token']);calls=len(channel.calls)
    assert status==200
    assert post(port,'/api/tool',request,actor['token'])==(200,first)
    assert len(channel.calls)==calls
    assert post(port,'/api/mission/start',{},actor['token'])[0]==404
    assert post(port,'/api/tool',request,None)[0]==400
    assert post(port,'/api/pause',{},origin='http://example.com')[0]==400
    assert not channel.stopped.is_set()


def test_operator_pause_does_not_wait_for_player_service_lock(service):
    app,channel,actor,port,client=service
    assert post(port, '/internal/fence', {})[0] == 404
    with app.serial:
        started=time.monotonic()
        status,value=post(port,'/api/pause',{})
        assert status==200 and value['schema']=='computer-pause/1'
        assert value['session']==app.runtime.session and value['stop']['stop_requested']
        assert time.monotonic()-started<1 and channel.stopped.is_set()


def get(port,path):
    connection=HTTPConnection('127.0.0.1',port,timeout=3)
    try:
        connection.request('GET',path)
        reply=connection.getresponse();return reply.status,reply.read(),reply
    finally:connection.close()


def test_custodian_serves_only_status_source_pause_and_actor_routes(service):
    app,channel,actor,port,client=service
    before=len(channel.calls)
    for path in ('/','/index.html','/app.js','/app/main.js','/api/activity','/api/investigation',
                 '/api/view/runs','/investigation.js'):
        assert get(port,path)[0]==404,path
    assert post(port,'/api/investigation',{})[0]==400
    status,body,reply=get(port,'/api/status')
    assert status==200 and json.loads(body)['schema']=='computer-status/4'
    assert reply.getheader('Content-Security-Policy')=="default-src 'none'; frame-ancestors 'none'"
    assert get(port,'/api/source/'+app.runtime.session+'-1')[0]==404
    assert len(channel.calls)==before and not channel.stopped.is_set()


def test_hint_lost_reply_is_collectable_without_input_or_duplicate_authoring(service):
    app,channel,actor,port,client=service
    original=client._post
    arguments=dict(intent='Report uncertainty',text='This is an unverified player hint')
    def lose(path,value,**kwargs):
        result=original(path,value,**kwargs)
        if path=='/api/tool' and value['tool']=='player_hint':
            raise OSError('Fixture lost reply after committed hint')
        return result
    before=len(channel.calls)
    with patch.object(client,'_post',side_effect=lose):
        unknown,_,error=actor_call(client,'player_hint',arguments)
    assert not error and unknown['status']=='unknown' and unknown['collect_with']=='player_result'
    collected,_,error=actor_call(client,'player_result',dict(operation_id=unknown['operation_id']))
    assert not error and collected['status']=='completed' and collected['value']['schema']=='player-hint/2'
    status,repeated=post(port,'/api/tool',dict(operation_id=unknown['operation_id'],tool='player_hint',arguments=arguments),actor['token'])
    assert status==200 and repeated['value']==collected['value'] and len(app.journal.hints())==1
    assert len(channel.calls)==before and not channel.stopped.is_set()


def test_direct_http_cannot_omit_public_intent(service):
    app,channel,actor,port,client=service
    before=len(channel.calls)
    result,_,error=client.call('computer_input',dict(actions=[key()]))
    assert error and result['submission']=='none' and len(channel.calls)==before
    assert app.journal.calls()==[] and not channel.stopped.is_set()


def test_sealed_actor_can_collect_but_cannot_stop_successor(service):
    app,channel,actor,port,client=service
    result,_,error=actor_call(client,'player_handoff',dict(summary='Fixture unfinished task'))
    assert not error and client.sealed
    assert actor_call(client,'computer_result',dict(operation_id=result['operation_id']))[0]['status']=='sealed'
    app.runtime.confirm_quiescent(actor['actor_id'],result['operation_id'],host_quiescent=True)
    successor=app.runtime.add_actor()
    assert successor['actor_id']!=actor['actor_id']
    status,_=post(port,'/api/actor-stop',dict(session=app.runtime.session,reason='old actor'),actor['token'])
    assert status==400 and not channel.stopped.is_set()



@pytest.mark.parametrize('extra', [{'ids':[]},{'ids':['retired-root']},{'knowledge':{}}])
def test_retired_handoff_roots_are_refused_before_sealing(service,extra):
    app,channel,actor,port,client=service
    refused,_,error=actor_call(client,'player_handoff',dict(summary='Fixture unfinished task',**extra))
    assert error and refused['submission']=='none' and not client.sealed
    assert list(app.context_directory.glob('*.json'))==[] and not channel.stopped.is_set()
    value,_,error=actor_call(client,'computer_observe',{})
    assert not error and value['status']=='completed'


def test_idle_adapter_retirement_retires_only_its_writer(service):
    app,channel,actor,port,client=service
    assert actor_call(client,'computer_observe',{})[0]['status']=='completed'
    client.close()
    assert app.runtime.actor_stage(actor['actor_id'])=='quiescent'
    assert not channel.stopped.is_set()
    successor=app.runtime.add_actor()
    assert app.runtime.authorize(successor['token'],write=True)==successor['actor_id']
    with pytest.raises(ValueError, match='original collection'):
        app.runtime.authorize(actor['token'],write=True)


def test_lost_handoff_response_stops_current_sealed_actor_and_cannot_resume(service):
    app,channel,actor,port,client=service
    original=client._post
    def lose(path,value,**kwargs):
        result=original(path,value,**kwargs)
        if path=='/api/tool' and value['tool']=='player_handoff':
            raise OSError('Fixture lost response after actual sealing')
        return result
    with patch.object(client,'_post',side_effect=lose):
        value,_,error=actor_call(client,'player_handoff',dict(summary='Fixture unfinished work'))
    assert value['status']=='unknown' and not error and channel.stopped.is_set()
    collected,_,_=actor_call(client,'computer_result',dict(operation_id=value['operation_id']))
    assert collected['status']=='sealed'
    with pytest.raises(ValueError):
        app.runtime.confirm_quiescent(actor['actor_id'],value['operation_id'],host_quiescent=True)
    with pytest.raises(ValueError):app.runtime.add_actor()


def test_explicit_mcp_cancellation_can_stop_the_current_sealed_actor(service):
    app,channel,actor,port,client=service
    actor_call(client,'player_handoff',dict(summary='Fixture unfinished work'))
    assert client.sealed and not channel.stopped.is_set()
    result=client.stop('MCP operation cancelled')
    assert result['stop_requested'] and channel.stopped.is_set()


# A `partial` input has a determined remainder and settles; it is not an uncertain writer.
@pytest.mark.parametrize('state', ['pending','unreceipted','unknown'])
def test_idle_adapter_cannot_retire_an_uncertain_writer(service, state):
    app,channel,actor,_,client=service
    runtime=app.runtime
    operation=dict(operation_id='c'*32,actor_id=actor['actor_id'],kind='input',
        created_wall=time.time())
    operation['seq'] = runtime.store.begin(operation, [key()], deadline=time.monotonic() + 5)
    if state == 'unreceipted':
        runtime.store.native_intent(operation['operation_id'],'d'*32,'input',0)
    if state != 'pending':
        runtime.store.finish(dict(operation,status=state if state != 'unreceipted' else 'completed'))
    client.close()
    assert channel.stopped.is_set() and runtime.actor_stage(actor['actor_id'])=='active'
    with pytest.raises(ValueError, match='Stopped run'):
        runtime.add_actor()


def test_supervised_pause_forwards_arbiter_reply_and_fences_once(service):
    app, channel, actor, _, _ = service
    calls = []
    arbiter_reply = {'schema': 'test-arbiter/1', 'disposition': 'already-terminated'}

    class Arbiter(BaseHTTPRequestHandler):
        def do_POST(self):
            calls.append((self.path, json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
            self.send_response(409)
            self.end_headers()
            self.wfile.write(json.dumps(arbiter_reply).encode())

        def log_message(self, *_):
            pass

    arbiter = ThreadingHTTPServer(('127.0.0.1', 0), Arbiter)
    arbiter_thread = threading.Thread(target=arbiter.serve_forever, daemon=True)
    arbiter_thread.start()
    stopped = threading.Event()
    url = f'http://127.0.0.1:{arbiter.server_port}/api/pause'
    server, thread = serve(app, 0, fence_token='supervisor-token',
                           supervisor_pause_url=url, operator_stopped=stopped)
    try:
        port = server.server_port
        assert post(port, '/api/pause', {'reason': 'operator'}) == (409, arbiter_reply)
        assert calls == [('/api/pause', {'reason': 'operator'})]
        assert not channel.stopped.is_set() and not stopped.is_set()
        for token in (None, 'wrong-token', actor['token']):
            assert post(port, '/internal/fence', {}, fence_token=token)[0] == 403
        assert not channel.stopped.is_set() and not stopped.is_set()
        with app.serial, patch.object(app, 'stop', wraps=app.stop) as stop, ThreadPoolExecutor(2) as pool:
            def fence(_):
                return post(port, '/internal/fence', {}, fence_token='supervisor-token')
            replies = list(pool.map(fence, range(2)))
        assert replies[0] == replies[1]
        status, value = replies[0]
        assert status == 200 and value['schema'] == 'computer-pause/1' and value['stop']['stop_requested']
        assert stopped.is_set() and channel.stopped.is_set()
        stop.assert_called_once_with('Operator Pause')
        assert calls == [('/api/pause', {'reason': 'operator'})]
        arbiter.shutdown()
        arbiter.server_close()
        assert post(port, '/api/pause', {})[0] == 502
        stop.assert_called_once()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(2)
        arbiter.shutdown()
        arbiter.server_close()
        arbiter_thread.join(2)


def test_player_and_spectator_see_eviction_without_fencing_or_replaying(service):
    app, channel, actor, port, client = service
    original, png, error = actor_call(client, 'computer_observe', {})
    source_id = original['source']['source_id']
    assert actor['actor_id'] == 'actor-1' and png == channel.png and not error
    store = app.runtime.store
    store.release_pin('latest_view', actor['actor_id'], source_id)
    later = time.time() + store.storage['recent_frame_seconds'] + 1
    assert store.evict_oldest_unpinned(now=later, free_bytes_fn=lambda _: 0)['evicted_count'] == 1
    before = len(channel.calls)
    collected, png, error = actor_call(client, 'computer_result', {'operation_id': original['operation_id']})
    assert collected['status'] == 'completed' and collected['source']['state'] == 'evicted'
    assert collected['source']['sha256'] == original['source']['sha256']
    assert png is None and not error
    view, png, error = actor_call(client, 'player_source', {'source_id': source_id})
    assert view['status'] == view['reason'] == 'evicted' and png is None and not error
    result, body, _ = get(port, '/api/source/' + source_id)
    assert result == 410 and json.loads(body) == {'state': 'evicted'}
    assert len(channel.calls) == before and not channel.stopped.is_set()
