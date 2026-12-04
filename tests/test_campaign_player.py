"""Original host-attempt and spend accounting, and known prelaunch failures."""
from decimal import Decimal
import hashlib
import json
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from harness.computer.protocol import ControlError
from harness.computer.channel import NATIVE_EOF_REASON
from harness.player.knowledge import empty
from tools.campaign_player import COVERED_PREFIX_FILE,UPDATES_FILE,HostEvents,LiveKnowledge,ending_trigger,finish_interruption,run_hosts
from tools.configure_player_tools import configuration
from tools.player_working_state import empty_working_state, serialize_working_state


def actor_evidence(directory, index):
    return json.loads((directory/'actors'/f'{index:03d}'/'driver-receipt.json').read_bytes())


START=dict(type='host-start',telemetry_version=14,schema='player-host/14',reflection=None)


def cost(request,amount,how='provider-reported',kind='response-complete',purpose='player'):
    return dict(type=kind,request_id=request,purpose=purpose,reported_cost_usd=amount,counted_cost_usd=amount,cost_counted_as=how)


def finished(tmp_path,rows):
    path=tmp_path/'host.jsonl'
    path.write_text(''.join(json.dumps(row)+'\n' for row in rows))
    events=HostEvents(path)
    try:return events.finish()
    finally:events.close()


def test_host_events_refuse_obsolete_agenda(tmp_path):
    with pytest.raises(ControlError, match='Obsolete'):
        finished(tmp_path, [START, dict(type='player-agenda', agenda={})])


def test_pre_start_refusal_has_complete_zero_spend(tmp_path):
    result = finished(tmp_path, [dict(type='settled', ok=False, requests=0, player_requests=0,
                                      spent_usd='0', unpriced_requests=0)])
    assert result['accounting_complete'] and result['spend_complete']


@pytest.mark.parametrize('start, response', [
    ({}, {'purpose': 'player'}),
    ({'purpose': 'bogus'}, {'purpose': 'player'}),
    ({'purpose': 'player', 'request_role': 'player'}, {'purpose': 'player'}),
    ({'purpose': 'player'}, {}),
    ({'purpose': 'player'}, {'purpose': 'reflection'}),
    ({'purpose': 'player'}, {'purpose': 'player', 'request_role': 'player'}),
])
def test_attempt_purpose_is_required_consistent_and_unique(tmp_path, start, response):
    rows = [START, dict(type='request-start', request_id='request-1', **start),
            dict(type='response-complete', request_id='request-1', **response)]
    with pytest.raises(ControlError, match='purpose'):
        finished(tmp_path, rows)


def test_observed_attempts_and_partial_trace(tmp_path):
    """Three requests: two priced by the provider and one unknown. A trace that cannot be read to its
    end is incomplete."""
    path=tmp_path/'host.jsonl'
    rows=[START,
          dict(type='request-start',request_id='request-1',purpose='player'),cost('request-1','0.1'),
          dict(type='request-start',request_id='request-2',purpose='player'),cost('request-2',None,'unpriced'),
          dict(type='request-start',request_id='request-3',purpose='player'),cost('request-3','0.7'),
          dict(type='settled',requests=3,player_requests=3,ok=False,spent_usd='0.8',unpriced_requests=1)]
    path.write_text(''.join(json.dumps(row)+'\n' for row in rows))
    events=HostEvents(path)
    try:
        result=events.finish()
        assert result['observed_attempts']==3 and result['accounting_complete']
        # 0.1 + 0.7 is exactly 0.8 here; the floating-point sum is 0.7999999999999999.
        assert (result['reported_usd'],result['unpriced_requests'],result['spent_usd'],result['spend_complete'])==('0.8',1,'0.8',True)
        assert events.counted_usd()==Decimal('0.8')
        with path.open('a') as stream:stream.write('{"partial":')
        result=events.finish()
        assert not result['accounting_complete'] and result['observed_attempts']==3
        assert (result['spent_usd'],result['spend_complete'])==('0.8',False)
    finally:events.close()


def test_recall_request_ids_and_settled_recall_fields_are_refused(tmp_path):
    path=tmp_path/'host.jsonl'
    rows=[START,dict(type='request-start',request_id='recall-1',request_role='recall')]
    path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
    events=HostEvents(path)
    try:
        with pytest.raises(ControlError,match='lacks current origin'):events.finish()
    finally:events.close()
    # Retired recall fields in settled also fail host agreement.
    bad_settled=[START,dict(type='request-start',request_id='request-1',purpose='player'),cost('request-1','0.1'),
                 dict(type='settled',requests=1,player_requests=1,recall_requests=0,unpriced_requests=0,unpriced_recall_requests=0,spent_usd='0.1')]
    res=finished(tmp_path,bad_settled)
    assert not res['accounting_complete'] and not res['spend_complete']
    # Event after settlement still raises.
    good=[START,dict(type='request-start',request_id='request-1',purpose='player'),cost('request-1','0.1'),
          dict(type='settled',requests=1,player_requests=1,unpriced_requests=0,spent_usd='0.1')]
    path.write_text(''.join(json.dumps(r)+'\n' for r in good))
    with path.open('a') as stream:stream.write(json.dumps(dict(type='request-start',request_id='request-2',purpose='player'))+'\n')
    events=HostEvents(path)
    try:
        with pytest.raises(ControlError,match='event follows settlement'):events.finish()
        assert events.observations()['observed_attempts']==1
    finally:events.close()


def test_a_started_request_without_a_cost_record_keeps_the_subtotal_and_flags_incomplete_trace(tmp_path):
    """A host killed mid-request preserves the observed provider subtotal and lacks a complete trace."""
    rows=[START,dict(type='request-start',request_id='request-1',purpose='player'),cost('request-1','0.1'),
          dict(type='request-start',request_id='request-2',purpose='player')]
    result=finished(tmp_path,rows)
    assert (result['reported_usd'],result['unpriced_requests'],result['spent_usd'],result['spend_complete'])==('0.1',1,'0.1',False)
    assert not result['accounting_complete'] and result['observed_attempts']==2


@pytest.mark.parametrize('totals',[dict(spent_usd='0.35',unpriced_requests=1),dict(spent_usd='0.1',unpriced_requests=0),
    dict(spent_usd='0.1'),dict(unpriced_requests=1),dict(spent_usd=0.1,unpriced_requests=1),dict(spent_usd='0.1',unpriced_requests=True),{}])
def test_host_totals_that_differ_from_the_drivers_own_sums_leave_the_spend_incomplete(tmp_path,totals):
    rows=[START,dict(type='request-start',request_id='request-1',purpose='player'),cost('request-1','0.1'),
          dict(type='request-start',request_id='request-2',purpose='player'),cost('request-2',None,'unpriced')]
    agreed=finished(tmp_path,[*rows,dict(type='settled',requests=2,player_requests=2,ok=True,spent_usd='0.1',unpriced_requests=1)])
    assert agreed['accounting_complete'] and agreed['spend_complete'] and agreed['observed_attempts']==2
    (tmp_path/'host.jsonl').unlink()
    result=finished(tmp_path,[*rows,dict(type='settled',requests=2,player_requests=2,ok=True,**totals)])
    assert not result['accounting_complete'] and not result['spend_complete'] and result['observed_attempts']==2
    assert result['spent_usd']=='0.1'


def test_a_reported_cost_longer_than_a_declared_amount_may_be_is_counted_exactly(tmp_path):
    """The host writes the provider's own digits: 19 and 23 fractional digits here, more than a declared amount
    may carry. The trace is read, and no digit is rounded away in the sums."""
    long19,long23='0.0034500000000000004','0.00000012345678901234567'
    rows=[START,dict(type='request-start',request_id='request-1',purpose='player'),cost('request-1',long19),
          dict(type='request-start',request_id='request-2',purpose='player'),cost('request-2',long23),
          dict(type='request-start',request_id='request-3',purpose='player'),cost('request-3','123456789012.5'),
          dict(type='settled',requests=3,player_requests=3,ok=True,spent_usd='123456789012.50345012345678901274567',unpriced_requests=0)]
    result=finished(tmp_path,rows)
    assert result['accounting_complete'] and result['spend_complete']
    assert result['reported_usd']==result['spent_usd']=='123456789012.50345012345678901274567'


@pytest.mark.parametrize('record',[cost('request-2','0.1'),cost('request-1','0.1','estimated'),cost('request-1',0.1),
    cost('request-1','1e-1'),cost('request-1','0.2','unpriced-bound'),dict(type='response-complete',request_id='request-1')])
def test_a_cost_record_the_driver_cannot_count_makes_the_trace_unreadable(tmp_path,record):
    path=tmp_path/'host.jsonl'
    rows=[START,dict(type='request-start',request_id='request-1',purpose='player'),record,dict(type='settled',requests=1,ok=True)]
    path.write_text(''.join(json.dumps(row)+'\n' for row in rows))
    events=HostEvents(path)
    try:
        with pytest.raises(ControlError):events.finish()
        assert events.spend(False)==dict(reported_usd='0',unpriced_requests=1,unpriced_recall_requests=0,spent_usd='0',spend_complete=False,
            reflection_requests_used=0,reflection_reported_usd='0',reflection_unpriced_requests=0)
    finally:events.close()


@pytest.mark.parametrize('schema,telemetry',
    [('pi-player-host/6',4), ('player-host/3',4), ('player-host/13',12), ('player-host/12',13), (None,4)]
    + [(f'player-host/{version}',version) for version in (3, 6, 7, 8, 9, 10, 11, 12, 13)])
def test_trace_from_another_host_contract_is_refused(tmp_path,schema,telemetry):
    path=tmp_path/'host.jsonl'
    path.write_text(json.dumps(dict(type='host-start',telemetry_version=telemetry,schema=schema))+'\n')
    events=HostEvents(path)
    try:
        with pytest.raises(ControlError,match='Unsupported'):events.finish()
    finally:events.close()


def test_known_prelaunch_failure_has_zero_attempts_and_no_successor(tmp_path):
    application=SimpleNamespace(runtime=SimpleNamespace(add_actor=Mock(side_effect=OSError('fixture store refusal')),
        stop=Mock(),lease_healthy=lambda:True,remaining=lambda:dict(inputs=100,requests=100,frames=100,frame_bytes=100)))
    board_bytes = serialize_working_state(empty_working_state())
    profile=dict(max_actors=2,recovery=dict(max_consecutive_recoveries=0,max_lease_recoveries=0,backoff_seconds=0),spend_limit_usd='1',session='e'*32,
                 ending_reserve={'usd':'0.1'},files={'working-state.json':hashlib.sha256(board_bytes).hexdigest()})
    (tmp_path/'working-state.json').write_bytes(board_bytes)
    with patch('tools.campaign_player.subprocess.Popen') as launch:
        result=run_hosts(tmp_path,profile,dict(unpriced_request_usd='0.25'),application,'fixture-secret',
            threading.Event(),time.monotonic()+300)
    assert result['outcome']=='incomplete' and result['observed_attempts']==0
    assert (result['spent_usd'],result['spend_complete'])==('0',True)
    assert result['actors'][0]['cleanup']==dict(process_absent=True,group_absent=True)
    assert 'OSError' in result['reason'] and not launch.called
    assert application.runtime.add_actor.call_count==1


def test_invalid_consumed_trace_cannot_become_valid_during_cleanup(tmp_path):
    path=tmp_path/'host.jsonl'
    rows=[START,
          dict(type='request-start',request_id='request-1',purpose='player'),
          dict(type='player-finish',disposition='task_complete'),
          dict(type='handoff')]
    path.write_text(''.join(json.dumps(row)+'\n' for row in rows))
    events=HostEvents(path)
    try:
        with pytest.raises(ControlError,match='Conflicting'):events.read()
        with pytest.raises(ControlError,match='trace failed validation'):events.finish()
    finally:events.close()


FAKE_HOST = """
import hashlib, json, os, sys
from pathlib import Path
from datetime import datetime, timezone
mode, *rest = sys.argv[1:]
flags = dict(zip(rest[::2], rest[1::2]))
updates = flags.pop('--knowledge-updates', None)
assert mode == 'run' and sorted(flags) == ['--actor-id', '--config', '--context', '--delivered-knowledge', '--effort', '--finish-reserve-usd', '--mcp-config', '--model', '--pending-control-id', '--prompt', '--session', '--timeout-seconds', '--working-state', '--working-state-out', '-o'], sys.argv
assert sorted(os.environ) >= ['FIXTURE_KEY', 'LANG', 'PATH'] and os.environ['FIXTURE_KEY'] == 'fixture-secret'
prompt = open(flags['--prompt']).read()
assert (updates is not None) == ('LIVE_UPDATES' in prompt), sys.argv
board = json.load(open(flags['--working-state']))
assert board['schema'] == 'player-working-state/1', board
if flags['--actor-id'] == 'a'*32 and 'HANDOFF_RACE' in prompt:
    board.update(situation='unfinished work', situation_rev=1, version=1)
pause = 'PAUSE_FIRST' in prompt or ('PAUSE_SUCCESSOR' in prompt and flags['--actor-id'] == 'c'*32)
board_bytes = json.dumps(board, separators=(',', ':')).encode()
digest = hashlib.sha256(board_bytes).hexdigest()
if 'BAD_BOARD_DIGEST' in prompt:
    digest = '0' * 64
if 'BAD_BOARD_SUMMARY' in prompt:
    board_bytes = board_bytes.replace(b'unfinished work', b'wrong summary')
    digest = hashlib.sha256(board_bytes).hexdigest()
if not pause or 'UNVERIFIED_BOARD' in prompt:
    Path(flags['--working-state-out']).write_bytes(board_bytes)
    os.chmod(flags['--working-state-out'], 0o600)
import time
if updates is not None and flags['--actor-id'] == 'a'*32 and 'STALLED' not in prompt:
    # The first actor's host stands in for the curator runner: it leaves a version whole in the run's
    # delivery directory, then waits for the driver to list it, as a host would find it before a request.
    import hashlib
    actor = os.path.dirname(updates)
    run = os.path.dirname(os.path.dirname(actor))
    assert open(updates).read() == ''
    delivered = os.path.join(run, 'curator-runner', 'delivered')
    os.makedirs(delivered)
    data = open(os.path.join(run, 'published-v3.json'), 'rb').read()
    with open(os.path.join(delivered, '.v3.json.tmp'), 'wb') as stream: stream.write(data)
    os.replace(os.path.join(delivered, '.v3.json.tmp'), os.path.join(delivered, 'v3.json'))
    end = time.monotonic() + 20
    while not open(updates).read().endswith('\\n') and time.monotonic() < end: time.sleep(.02)
    entry, = map(json.loads, open(updates).read().splitlines())
    listed = open(os.path.join(actor, entry['file']), 'rb').read()
    assert listed == data and hashlib.sha256(listed).hexdigest() == entry['sha256'], entry
    assert sorted(entry) == ['commit', 'coverage', 'file', 'repository_id', 'schema', 'sha256', 'version'], entry
    assert (entry['schema'], entry['version'], entry['file']) == ('knowledge-update-entry/1', 'v3', 'knowledge/v3.json'), entry
assert prompt.startswith('Frozen mission') and 'Software actor/resource note' not in prompt
assert 'HTTP attempts' not in prompt and 'final actor' not in prompt
def emit(**value): print(json.dumps(dict(wall_time=datetime.now(timezone.utc).isoformat(),**value)), flush=True)
route = json.load(open(flags['--config']))
emit(type='host-start', telemetry_version=14, schema='player-host/14', reflection=route['reflection'], spend_limit_usd=route['spend_limit_usd'])
if pause:
    open(flags['--working-state-out'] + '.paused', 'w').close()
    time.sleep(120)  # the driver stops this fixture when grace expires
if 'HANG' in prompt: time.sleep(120)  # a host still playing when the driver must stop it
reflection = 'FENCED_REFLECTION' in prompt and flags['--actor-id'] == 'a'*32
unpriced = int('WITH_UNPRICED' in prompt or reflection)
if unpriced:
    purpose = 'reflection' if reflection else 'player'
    emit(type='request-start', request_id='request-1', purpose=purpose)
    emit(type='response-complete', request_id='request-1', purpose=purpose,
         reported_cost_usd=None, counted_cost_usd=None, cost_counted_as='unpriced')
    if reflection:
        assert route['reflection'] is not None
        emit(type='working-state-reflection', request_id='request-1', outcome='discarded', reason='fenced')
request_id = f'request-{1+unpriced}'
emit(type='request-start', request_id=request_id, purpose='player')
spent = '0.0034500000000000004' if 'LONG_COST' in prompt else '0.004'
emit(type='response-complete', request_id=request_id, reported_cost_usd=spent, counted_cost_usd=spent, cost_counted_as='provider-reported', purpose='player')
if 'RESERVE_REACHED' in prompt:
    emit(type='spend-reserve-reached', actor_id='0'*32 if 'WRONG_ACTOR_RESERVE' in prompt else flags['--actor-id'],
         spent_usd=spent, spend_limit_usd=route['spend_limit_usd'],
         finish_reserve_usd=flags['--finish-reserve-usd'], unpriced_bound_usd=route['unpriced_request_usd'])
ending = 'READ_CONTROL' in prompt or 'RESERVE_REACHED' in prompt or flags['--pending-control-id']!='none'
handoff = 'HANDOFF_RACE' in prompt and flags['--actor-id'] == 'a'*32
control = json.loads(sys.stdin.readline()) if ending else None
if control:
    assert control['schema'] == 'player-control/1' and control['type'] == 'orderly_stop'
    assert control['actor_id'] == flags['--actor-id'] and control['session'] == flags['--session']
if handoff:
    context = Path(flags['--working-state']).parents[2] / 'handoff-contexts' / ('e'*32 + '.json')
    context_digest = hashlib.sha256(context.read_bytes()).hexdigest()
    emit(type='handoff', actor_id=flags['--actor-id'], session=flags['--session'], handoff_id='d'*32,
         context_id='e'*32, context_sha256=context_digest, working_state_sha256=digest, grants_authority=False)
    emit(type='settled',ok=True,reason='handoff',requests=1+unpriced,player_requests=1+unpriced-int(reflection),spent_usd=spent,unpriced_requests=unpriced)
else:
    reason = 'external_stop_complete' if ending else 'task_complete'
    if 'CANNOT_CONTINUE' in prompt: reason = 'cannot_continue'
    control_id = control['id'] if control else None
    if 'WRONG_CONTROL' in prompt: control_id='f'*32
    failed = 'HOST_FAILURE' in prompt
    if 'NO_FINISH' not in prompt and not failed:
        emit(type='player-finish',disposition=reason,control_id=control_id,report='report',source_ids=[],working_state_sha256=digest)
    emit(type='settled',ok=not failed,reason='provider-error' if failed else reason,control_id=control_id,requests=1+unpriced,player_requests=1+unpriced-int(reflection),spent_usd=spent,unpriced_requests=unpriced)
open(flags['-o'], 'w').write('report\\n')
"""


def driver_case(tmp_path,prompt='Frozen mission',*,two_actors=False,low_frames=False,session='b'*32):
    adapter=tmp_path/'adapter.py';adapter.write_text(FAKE_HOST)
    (tmp_path/'context.txt').write_text('Frozen context');(tmp_path/'prompt.txt').write_text(prompt)
    (tmp_path/'delivered-knowledge.json').write_text(json.dumps(empty()))
    board_bytes = serialize_working_state(empty_working_state())
    (tmp_path/'working-state.json').write_bytes(board_bytes)
    actors=[dict(actor_id=c*32,token='t') for c in ('a','c')]
    contexts=tmp_path/'handoff-contexts';contexts.mkdir()
    origin=dict(operation_id='d'*32,actor_id='a'*32,session=session)
    context=dict(schema='player-handoff-context/2',context_id='e'*32,session=session,actor_id='a'*32,
                 summary='unfinished work',summary_is_hint=True,created_wall=100,grants_authority=False)
    data=json.dumps(context).encode()
    (contexts/('e'*32+'.json')).write_bytes(data)
    handoff=dict(schema='player-handoff/1',**origin,context_id='e'*32,context_sha256=hashlib.sha256(data).hexdigest(),
                 sealed_wall=101,grants_authority=False)
    operation=Mock(return_value=dict(**origin,kind='handoff',status='sealed',handoff=handoff))
    application=SimpleNamespace(set_knowledge=Mock(),context_directory=contexts,
        runtime=SimpleNamespace(add_actor=Mock(side_effect=actors),stop=Mock(),confirm_quiescent=Mock(),
            store=SimpleNamespace(operation=operation),
            remaining=Mock(return_value=dict(inputs=10000,requests=10000,frames=5 if low_frames else 10000,frame_bytes=10**9)),
            process=SimpleNamespace(poll=lambda:None),channel=SimpleNamespace(stopped=threading.Event(),
                stop_origin=lambda:dict(requested_wall=None,reason='fixture fence'),fault=None),session=session),
        host=None)
    application.runtime.lease_healthy=lambda: not application.runtime.channel.stopped.is_set() and application.runtime.process.poll() is None
    reserve=dict(seconds=10,inputs=10,requests=10,frames=5,frame_bytes=1000,usd='0.997' if 'READ_CONTROL' in prompt else '0.01')
    profile=dict(max_actors=2 if two_actors else 1,effort='off',port=8766,
                 recovery=dict(max_consecutive_recoveries=0,max_lease_recoveries=0,backoff_seconds=0),
                 ending_reserve=reserve,session=session,host=dict(argv=[sys.executable,str(adapter)]),spend_limit_usd='1',
                 files={'working-state.json':hashlib.sha256(board_bytes).hexdigest()})
    # Each fake host makes one request that reports $0.004.
    route=dict(reflection=None,spend_limit_usd='1',unpriced_request_usd='0.25',api_key_env='FIXTURE_KEY',model=dict(id='fixture',name='fixture'))
    return profile,route,application


def test_direct_driver_rejects_a_valid_board_with_a_different_digest(tmp_path):
    profile, route, application = driver_case(tmp_path)
    changed = dict(empty_working_state(), situation='Changed Board', situation_rev=1, version=1)
    (tmp_path / 'working-state.json').write_bytes(serialize_working_state(changed))
    with pytest.raises(ValueError, match='Frozen working state digest differs'):
        run_hosts(tmp_path, profile, route, application, 'fixture-secret', threading.Event(), time.monotonic()+300)
    application.runtime.add_actor.assert_not_called()
    assert not (tmp_path / 'actors').exists()


def test_driver_launches_selected_host_without_experimental_prompt_additions(tmp_path):
    profile,route,application=driver_case(tmp_path)
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    actor=actor_evidence(tmp_path,1)
    assert result['outcome']=='player_task_complete_unassessed' and result['observed_attempts']==1, result
    assert actor['accounting_complete'] and actor['settled']['reason']=='task_complete'
    launched=json.loads((tmp_path/'actors/001/host-process.json').read_text())['argv']
    assert launched[:3]==[*profile['host']['argv'],'run']
    assert (tmp_path/'actors/001/player-final.txt').read_text()=='report\n'
    assert 'Verified Resume closure.' not in (tmp_path/'actors/001/prompt.txt').read_text()
    assert result['ending_request'] is None


@pytest.mark.parametrize('invalid_usage',[None,'None',"{'cost': {'total': 10**400}}"])
def test_driver_cleanup_retains_observations_after_invalid_consumed_trace(tmp_path,invalid_usage):
    profile,route,application=driver_case(tmp_path,two_actors=True)
    adapter=tmp_path/'adapter.py'
    script = FAKE_HOST+"\nemit(type='handoff')\n"
    if invalid_usage is not None:
        script=FAKE_HOST.replace(
            "emit(type='response-complete', request_id=request_id,",
            f"emit(type='response-complete', request_id=request_id, usage_available=True, usage={invalid_usage},")
    adapter.write_text(script)
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    actor=actor_evidence(tmp_path,1)
    assert result['outcome']=='incomplete' and result['observed_attempts']==1,result
    assert not actor['accounting_complete'] and actor['observed_attempts']==1
    # The trace could not be read to its end: what it showed is recorded, the spend is incomplete and no successor starts.
    assert (actor['spent_usd'],actor['spend_complete'])==('0.004',False)
    assert (result['reported_usd'],result['spent_usd'],result['spend_complete'])==('0.004','0.004',False)
    assert application.runtime.add_actor.call_count==1 and not application.runtime.confirm_quiescent.called
    assert actor['cleanup']['process_absent'] and actor['cleanup']['group_absent']




@pytest.mark.parametrize('invalid_value',['1e309',r"'\ud800'"])
def test_invalid_terminal_diagnostic_keeps_incomplete_receipt_writable(tmp_path,invalid_value):
    profile,route,application=driver_case(tmp_path)
    (tmp_path/'adapter.py').write_text(FAKE_HOST.replace(
        "emit(type='settled',", f"emit(type='settled',event_output={{'max_callback_ms': {invalid_value}}},"))
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    actor=actor_evidence(tmp_path,1)
    assert (actor['observed_attempts'],actor['spent_usd'],actor['spend_complete'])==(1,'0.004',False)
    assert result['outcome']=='incomplete'
    assert (tmp_path/'actors/001/driver-receipt.json').is_file()
    json.dumps(result,allow_nan=False)


def test_overflowing_configured_estimate_leaves_actual_spend_intact(tmp_path):
    profile,route,application=driver_case(tmp_path,'Frozen mission HANDOFF_RACE',two_actors=True)
    (tmp_path/'adapter.py').write_text(FAKE_HOST.replace(
        "emit(type='response-complete', request_id=request_id,",
        "emit(type='response-complete', request_id=request_id, usage_available=True, usage={'cost': {'total': 1e308}},"))
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    assert [actor['configured_estimate_usd'] for actor in (actor_evidence(tmp_path,i) for i in (1,2))]==[1e308,1e308]
    assert result['configured_estimate_usd'] is None
    assert (result['spent_usd'],result['spend_complete'])==('0.008',True)
    json.dumps(result,allow_nan=False)


def test_driver_total_keeps_unknown_attempts_separate_from_spend(tmp_path):
    profile,route,application=driver_case(tmp_path,'Frozen mission WITH_UNPRICED')
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    assert result['observed_attempts']==2 and result['observed_recall_attempts']==0
    for receipt in (result,actor_evidence(tmp_path,1)):
        assert receipt['spend_complete']
        assert receipt['unpriced_requests']==1 and receipt['unpriced_recall_requests']==0
        assert receipt['spent_usd']==receipt['reported_usd']=='0.004'


@pytest.mark.parametrize('trigger',['seconds','usd','inputs','requests','frames','frame_bytes'])
def test_each_external_resource_can_trigger_ending(trigger):
    reserve=dict(seconds=10,inputs=20,requests=20,frames=20,frame_bytes=100,usd='0.05')
    seconds,dollars=100.,Decimal('0.0500001')
    mechanical=dict(inputs=100,requests=100,frames=100,frame_bytes=1000)
    assert ending_trigger(reserve,seconds,dollars,mechanical) is None
    if trigger=='seconds':seconds=10
    elif trigger=='usd':dollars=Decimal('0.05')
    else:mechanical[trigger]=reserve[trigger]
    assert ending_trigger(reserve,seconds,dollars,mechanical)==dict(seconds='wall_seconds',usd='spend').get(trigger,trigger)


def test_the_dollar_reserve_requests_the_orderly_finish(tmp_path):
    """$0.01 declared, $0.007 kept for the ending: after one $0.004 response $0.006 is left, so the driver asks
    the player to finish with mechanical capacity still available."""
    profile,route,application=driver_case(tmp_path,'Frozen mission READ_CONTROL')
    profile['spend_limit_usd']='0.01';profile['ending_reserve'].update(usd='0.007')
    route['unpriced_request_usd']='0.001'
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    assert result['outcome']=='player_external_stop_complete_unassessed',result
    intent=json.loads((tmp_path/'orderly-stop.json').read_text())
    assert (intent['trigger'],intent['spend_remaining_usd'])==('spend','0.006')
    assert intent['id']==json.loads((tmp_path/'actors/001/control.json').read_text())['id']==result['actors'][0]['settled']['control_id']
    assert (result['reported_usd'],result['unpriced_requests'],result['unpriced_request_usd'],result['spent_usd'],
            result['spend_complete'])==('0.004',0,'0.001','0.004',True)


def test_a_successors_limit_is_cut_to_the_digits_a_route_may_carry(tmp_path):
    """The first actor's cost has 19 fractional digits. What remains has 19 too; the successor's route gets it cut
    down to 18, never rounded up, and the totals keep every digit."""
    profile,route,application=driver_case(tmp_path,'Frozen mission READ_CONTROL HANDOFF_RACE LONG_COST',two_actors=True)
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    assert result['outcome']=='player_external_stop_complete_unassessed',result
    assert json.loads((tmp_path/'actors/002/route.json').read_text())['spend_limit_usd']=='0.996549999999999999'
    assert (result['reported_usd'],result['spent_usd'],result['spend_complete'])==('0.0069000000000000008','0.0069000000000000008',True)


def test_no_successor_is_started_when_no_dollars_remain(tmp_path):
    profile,route,application=driver_case(tmp_path,'Frozen mission READ_CONTROL HANDOFF_RACE',two_actors=True)
    profile['spend_limit_usd']='0.004';profile['ending_reserve'].update(usd='0.001')
    route['unpriced_request_usd']='0.001'
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    assert result['outcome']=='incomplete' and result['reason']=='Original spend or mechanical resources prevent another actor',result
    assert application.runtime.add_actor.call_count==1 and len(result['actors'])==1
    assert not (tmp_path/'actors/002').exists()
    assert (result['spent_usd'],result['spend_complete'])==('0.004',True)


def test_board_and_budget_continue_after_verified_handoff(tmp_path):
    profile,route,application=driver_case(tmp_path,'Frozen mission HANDOFF_RACE',two_actors=True)
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    assert result['outcome']=='player_task_complete_unassessed',result
    assert [actor_evidence(tmp_path,i)['observed_recall_attempts'] for i in (1,2)]==[0,0]
    assert result['observed_attempts']==2 and result['observed_recall_attempts']==0
    assert application.runtime.confirm_quiescent.call_count==1
    for name,spend_limit in (('001','1'),('002','0.996')):
        actor=tmp_path/'actors'/name
        assert json.loads((actor/'route.json').read_text()) == dict(route,spend_limit_usd=spend_limit)
        frozen=json.loads((actor/'frozen.json').read_text())
        assert frozen['schema']=='player-host-inputs/6' and frozen['knowledge_updates'] is None
        assert 'delivered-knowledge.json' in frozen['files'] and 'working-state.json' in frozen['files']
        assert not any('private' in key for key in frozen['files'])
        assert not (actor/'knowledge-updates.jsonl').exists() and '--knowledge-updates' not in json.loads((actor/'host-process.json').read_text())['argv']
    assert json.loads((tmp_path/'actors/001/working-state.json').read_text())==empty_working_state()
    carried=json.loads((tmp_path/'actors/002/working-state.json').read_text())
    assert carried['situation']=='unfinished work' and carried['situation_rev']==1
    first, second = (actor_evidence(tmp_path,i) for i in (1,2))
    assert first['handoff']['working_state_sha256'] == hashlib.sha256(
        (tmp_path/'actors/002/working-state.json').read_bytes()).hexdigest()
    assert json.loads((tmp_path/'actors/001/driver-receipt.json').read_text())['handoff'] == first['handoff']
    assert json.loads((tmp_path/'working-state-provenance.json').read_text()) == dict(
        schema='player-working-state-provenance/1', session=profile['session'], actor_id=second['actor_id'],
        actor_index=2, kind='finish', working_state_sha256=second['player_finish']['working_state_sha256'])
    assert json.loads((tmp_path/'working-state-final.json').read_text())==carried
    assert not application.set_knowledge.called


def published(number,*,repository='d'*40,**change):
    """A published version as the exporter writes it, with one plainly active, unbound fact per version number."""
    def fact(n):
        return dict(id=f'fact-{n}',statement_kind='observation',tags=[],text=f'Claim {n}.',
            scope=dict(game='example'),branch_relation=None,lifecycle_state='active',needs_review=False,stale_citations=[],
            unverified_branch=False,links=[],backlinks=[],shadowed_by=[],contradicted_by=[],
            cited_by_articles=[],citation_source_ids=[f"{'b'*32}-{n}"],seen=dict(session='s01',actor='001',step=n,order=[1,'001',n]))
    return dict(schema='delivered-knowledge/5',version=f'v{number}',commit=f'{number:040x}',repository_id=repository,
        coverage=dict(schema='curator-coverage/2',session='s01',actor='001',last_step=number),frame_clocks={},articles=[],
        archive={'records': []},facts=[fact(n) for n in range(1,number+1)],history=dict(replaced={},ended=[],retracted=[]),**change)


def test_a_version_left_during_play_is_listed_for_the_running_actor_and_seeds_its_successor(tmp_path):
    """R-REGRESSION: the driver's part of live delivery. The first actor's host leaves v3 as the runner would and
    finds it listed; the application serves it; the successor starts from it and has nothing listed."""
    import hashlib
    profile,route,application=driver_case(tmp_path,'Frozen mission HANDOFF_RACE LIVE_UPDATES',two_actors=True)
    data=(json.dumps(published(3),sort_keys=True,indent=2)+'\n').encode()
    (tmp_path/'published-v3.json').write_bytes(data)
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300,
                     tmp_path/'curator-runner'/'delivered')
    assert result['outcome']=='player_task_complete_unassessed',result
    first,second=tmp_path/'actors/001',tmp_path/'actors/002'
    # The first actor's frozen file is the package's; the listed version is beside it, bound by the entry.
    assert first.joinpath('delivered-knowledge.json').read_bytes()==(tmp_path/'delivered-knowledge.json').read_bytes()
    entry,=map(json.loads,first.joinpath('knowledge-updates.jsonl').read_text().splitlines())
    assert entry==dict(schema='knowledge-update-entry/1',version='v3',commit=published(3)['commit'],repository_id='d'*40,
        file='knowledge/v3.json',sha256=hashlib.sha256(data).hexdigest(),coverage=published(3)['coverage'])
    assert first.joinpath('knowledge/v3.json').read_bytes()==data
    served,=application.set_knowledge.call_args_list
    assert served.args[0].value==published(3)
    # The successor starts from the adopted version, hashed into its own frozen inputs.
    assert second.joinpath('delivered-knowledge.json').read_bytes()==data
    assert second.joinpath('knowledge-updates.jsonl').read_text()=='' and not second.joinpath('knowledge').exists()
    for actor in (first,second):
        frozen=json.loads((actor/'frozen.json').read_text())
        assert (frozen['schema'],frozen['knowledge_updates'])==('player-host-inputs/6','knowledge-updates.jsonl')
        assert frozen['files']['delivered-knowledge.json']==hashlib.sha256((actor/'delivered-knowledge.json').read_bytes()).hexdigest()
        assert 'knowledge-updates.jsonl' not in frozen['files']
        argv=json.loads((actor/'host-process.json').read_text())['argv']
        assert argv[argv.index('--knowledge-updates')+1]==str(actor/'knowledge-updates.jsonl')


def live_case(tmp_path,package=None):
    source=tmp_path/'delivered';source.mkdir()
    (tmp_path/'delivered-knowledge.json').write_text(json.dumps(package or empty()))
    actor=tmp_path/'actor';actor.mkdir()
    def leave(value,name=None):
        (source/(name or f"{value['version']}.json")).write_text(json.dumps(value))
    def listed():
        path=actor/'knowledge-updates.jsonl'
        return [json.loads(line)['version'] for line in path.read_text().splitlines()] if path.exists() else []
    return LiveKnowledge(source,tmp_path/'delivered-knowledge.json',session='b'*32),Mock(),actor,leave,listed


def covered_prefix(**changes):
    value = dict(schema='curator-covered-prefix/1',session='b'*32,actor='001',actor_id='a'*32,
                 operation_id='c'*32,version='v2',restored=False)
    return dict(value,**changes)


def coverage_entry(prefix):
    return dict(schema='coverage-update-entry/1', **{key: prefix[key] for key in (
        'session','actor_id','operation_id','version','restored')})


def updates(target):
    return [json.loads(line) for line in (target/UPDATES_FILE).read_text().splitlines()]


def test_coverage_is_listed_after_adoption_and_restore_is_seeded_for_successors(tmp_path,capsys):
    live,application,actor,leave,_=live_case(tmp_path,published(1))
    live.begin(actor)
    prefix=covered_prefix()
    leave(prefix,COVERED_PREFIX_FILE)
    live.poll(application)
    live.poll(application)
    assert not (actor/UPDATES_FILE).exists()
    assert capsys.readouterr().err.count('must name an adopted publication')==1

    leave(published(2))
    live.poll(application)
    live.poll(application)
    knowledge,coverage=updates(actor)
    assert (knowledge['schema'],knowledge['version'])==('knowledge-update-entry/1','v2')
    assert coverage==coverage_entry(prefix)
    assert live.current_coverage==live.actor_coverage==coverage

    live.end()
    successor=tmp_path/'successor';successor.mkdir()
    assert json.loads(live.begin(successor))['version']=='v2'
    live.poll(application)
    assert updates(successor)==[coverage]  # unchanged source bytes, a new actor list

    restore=covered_prefix(restored=True,actor=None,actor_id=None,operation_id=None,version=None)
    leave(restore,COVERED_PREFIX_FILE)
    live.poll(application)
    assert updates(successor)==[coverage,coverage_entry(restore)] and live.restored
    live.end()
    (live.source/COVERED_PREFIX_FILE).unlink()
    final_actor=tmp_path/'final-actor';final_actor.mkdir()
    live.begin(final_actor)
    assert updates(final_actor)==[coverage_entry(restore)]  # available even before the next poll
    leave(prefix,COVERED_PREFIX_FILE)
    live.poll(application)
    assert updates(final_actor)==[coverage_entry(restore)]


@pytest.mark.parametrize('value', [None, covered_prefix(extra=True), covered_prefix(session='a'*32),
    covered_prefix(session='B'*32), covered_prefix(actor=''), covered_prefix(actor_id='001'),
    covered_prefix(operation_id='unknown'), covered_prefix(version='v02'), covered_prefix(version='v0'),
    covered_prefix(restored=1), covered_prefix(restored=True)])
def test_invalid_coverage_is_reported_once_while_live_knowledge_continues(tmp_path,capsys,value):
    live,application,actor,leave,listed=live_case(tmp_path,published(1))
    live.begin(actor)
    if value is None:
        (live.source/COVERED_PREFIX_FILE).write_text('{')
    else:
        leave(value,COVERED_PREFIX_FILE)
    leave(published(2))
    live.poll(application)
    live.poll(application)
    assert listed()==['v2'] and live.current_coverage is None and not live.restored
    assert capsys.readouterr().err.count('live coverage refused')==1


def test_the_highest_verified_version_above_the_current_one_is_adopted_and_a_refused_one_is_never_retried(tmp_path,capsys):
    live,application,actor,leave,listed=live_case(tmp_path,published(2))
    live.begin(actor)
    live.poll(application)  # nothing left yet
    for value in (published(1),published(2)):leave(value)  # not above the version held
    (tmp_path/'delivered'/'.v9.json.tmp').write_text('{')  # a file still being written is not a version
    (tmp_path/'delivered'/'notes.txt').write_text('ignored')
    live.poll(application)
    assert listed()==[] and not application.set_knowledge.called
    assert capsys.readouterr().err==''
    leave(published(3))
    leave(published(4,repository='e'*40))  # another repository
    leave(published(5),'v6.json')  # names another version than its file
    leave(dict(published(7),schema='delivered-knowledge/3'))  # the retired schema
    (tmp_path/'delivered'/'v8.json').write_text('{"schema":"delivered-knowledge/4","schema":"delivered-knowledge/4"}')
    live.poll(application)
    assert listed()==['v3'] and live.current.value['version']=='v3' and live.data==(tmp_path/'delivered'/'v3.json').read_bytes()
    assert application.set_knowledge.call_args.args[0].read('fact-3')['version']=='v3'
    refusals=capsys.readouterr().err.splitlines()
    assert [line.split(' refused: ')[0] for line in refusals]==[f'campaign_player: live knowledge v{n}' for n in (8,7,6,4)]
    assert 'another knowledge repository' in refusals[3] and 'another version' in refusals[2]
    live.poll(application)  # the refused versions stay refused, without another report
    assert listed()==['v3'] and application.set_knowledge.call_count==1 and capsys.readouterr().err==''
    leave(published(9))
    live.poll(application)
    assert listed()==['v3','v9'] and sorted(p.name for p in (actor/'knowledge').iterdir())==['v3.json','v9.json']
    assert sorted(p.name for p in actor.iterdir())==['knowledge','knowledge-updates.jsonl'],'no temporary list is left'


def test_the_first_version_after_an_empty_file_fixes_the_repository_and_between_actors_nothing_is_listed(tmp_path):
    live,application,actor,leave,listed=live_case(tmp_path)
    assert live.number==-1
    leave(published(0,repository='e'*40))
    live.poll(application)  # between actors: adopted for the next frozen file alone
    assert live.current.value['version']=='v0' and listed()==[] and not (actor/'knowledge').exists()
    assert application.set_knowledge.call_count==1
    leave(published(1))  # the default repository is not the adopted one
    leave(published(2,repository='e'*40))
    assert live.begin(actor)==live.data and json.loads(live.data)['version']=='v0'
    live.poll(application)
    assert listed()==['v2'] and live.current.value['repository_id']=='e'*40
    live.end()
    leave(published(3,repository='e'*40))
    live.poll(application)  # after the actor ended, nothing more is listed for it
    assert listed()==['v2'] and live.current.value['version']=='v3'


def test_without_a_source_the_driver_never_looks(tmp_path):
    (tmp_path/'delivered-knowledge.json').write_text(json.dumps(empty()))
    live,application=LiveKnowledge(None,tmp_path/'delivered-knowledge.json'),Mock()
    live.start(application);live.begin(tmp_path)
    live.poll(application)
    assert live.thread is None and not application.set_knowledge.called
    assert list(tmp_path.iterdir())==[tmp_path/'delivered-knowledge.json']


def test_a_list_publication_that_fails_to_reach_disk_leaves_the_list_the_application_and_the_successor_on_the_held_version(tmp_path,capsys):
    """R-REGRESSION (B2): the list is replaced whole only after its new bytes are durable, and the application and
    the next actor's frozen file move only after that. A failed fsync of the new list changes none of them."""
    import os
    live,application,actor,leave,listed=live_case(tmp_path,published(2))
    (actor/'knowledge-updates.jsonl').write_bytes(b'')
    live.begin(actor)
    leave(published(3))
    live.poll(application)
    before=(actor/'knowledge-updates.jsonl').read_bytes()
    assert listed()==['v3'] and application.set_knowledge.call_count==1
    leave(published(4))
    real,calls=os.fsync,[]
    def failing(fd):
        calls.append(fd)
        if len(calls)==2:raise OSError(5,'Input/output error')  # the copy reaches disk; the new list does not
        return real(fd)
    with patch('tools.campaign_player.os.fsync',side_effect=failing):
        live.poll(application)
    assert len(calls)==2
    assert (actor/'knowledge-updates.jsonl').read_bytes()==before and listed()==['v3']
    assert not (actor/'.knowledge-updates.jsonl.tmp').exists()
    assert application.set_knowledge.call_count==1 and application.set_knowledge.call_args.args[0].value['version']=='v3'
    assert live.current.value['version']=='v3' and live.data==(tmp_path/'delivered'/'v3.json').read_bytes()
    live.end()
    assert json.loads(live.begin(tmp_path/'successor'))['version']=='v3','the successor starts where the host and application are'
    assert 'live knowledge v4 refused: OSError' in capsys.readouterr().err


def test_a_version_prepared_for_an_actor_that_ended_is_decided_again_for_the_next(tmp_path):
    live,application,actor,leave,listed=live_case(tmp_path,published(2))
    live.begin(actor)
    leave(published(3))
    real=LiveKnowledge._adopt
    def ending_meanwhile(self,*args):
        self.end()  # the actor stops while its version is read
        return real(self,*args)
    with patch.object(LiveKnowledge,'_adopt',ending_meanwhile):
        live.poll(application)
    assert listed()==[] and not application.set_knowledge.called and live.current.value['version']=='v2'
    assert not (actor/'.knowledge-updates.jsonl.tmp').exists()
    live.poll(application)  # between actors: adopted for the next frozen file
    assert json.loads(live.begin(tmp_path/'next'))['version']=='v3' and application.set_knowledge.call_count==1


@pytest.mark.parametrize('kind',['knowledge','coverage'])
def test_a_stalled_list_replace_does_not_block_end_or_begin(tmp_path,kind):
    """R-REGRESSION (B1): `LiveKnowledge` performs `os.replace` outside `self.lock` so a stalled
    filesystem rename cannot block `end()` or `begin()` on the driver thread, and once the rename finishes
    after the actor ended it restores the old actor's list to its prior bytes rather than leaving an
    unadopted version listed."""
    import os
    live,application,actor,leave,listed=live_case(tmp_path,published(2))
    (actor/'knowledge-updates.jsonl').write_bytes(b'')
    live.begin(actor)
    if kind=='coverage':
        leave(covered_prefix(),COVERED_PREFIX_FILE)
    else:
        leave(published(3))
    entered,release=threading.Event(),threading.Event()
    real_replace=os.replace
    def stalling_replace(src,dst):
        if os.path.basename(dst)=='knowledge-updates.jsonl' and not entered.is_set():
            entered.set();release.wait(10)
        return real_replace(src,dst)
    with patch('tools.campaign_player.os.replace',side_effect=stalling_replace):
        worker=threading.Thread(target=live.poll,args=(application,),daemon=True)
        worker.start()
        assert entered.wait(5)
        began=time.monotonic()
        live.end()
        successor=live.begin(tmp_path/'successor')
        elapsed=time.monotonic()-began
        release.set()
        worker.join(5)
    assert elapsed<2 and not worker.is_alive()
    assert json.loads(successor)['version']=='v2' and not application.set_knowledge.called
    assert listed()==[] and (actor/'knowledge-updates.jsonl').read_bytes()==b''
    assert live.current_coverage is None and live.actor_coverage is None


def stalled_source(tmp_path):
    """A version file that is a FIFO without a writer: reading it blocks, as a hung disk read would."""
    import os
    source=tmp_path/'curator-runner'/'delivered';source.mkdir(parents=True)
    os.mkfifo(source/'v3.json')
    def release():
        try:os.close(os.open(source/'v3.json',os.O_WRONLY|os.O_NONBLOCK))
        except OSError:pass
    return source,release


def bounded_run(*args):
    result={}
    thread=threading.Thread(target=lambda:result.update(value=run_hosts(*args)),daemon=True)
    began=time.monotonic();thread.start();thread.join(30)
    return result.get('value'),time.monotonic()-began


def test_a_stalled_read_of_the_delivery_directory_delays_neither_the_deadline_stop_nor_the_successor(tmp_path):
    """R-REGRESSION (B1): live delivery's reads happen on their own thread. With the only version file stalled,
    the operator stop still ends a hanging host at once, and a handoff starts the successor at once."""
    source,release=stalled_source(tmp_path/'stop')
    try:
        profile,route,application=driver_case(tmp_path/'stop','Frozen mission LIVE_UPDATES STALLED HANG')
        stopped=threading.Event();threading.Timer(1,stopped.set).start()
        result,seconds=bounded_run(tmp_path/'stop',profile,route,application,'fixture-secret',stopped,time.monotonic()+300,source)
        assert result is not None and seconds<15,'the stop was not held up by the stalled read'
        application.runtime.stop.assert_any_call('Original host deadline/operator cancellation')
        assert not application.set_knowledge.called
    finally:release()
    source,release=stalled_source(tmp_path/'handoff')
    try:
        profile,route,application=driver_case(tmp_path/'handoff','Frozen mission HANDOFF_RACE LIVE_UPDATES STALLED',two_actors=True)
        result,seconds=bounded_run(tmp_path/'handoff',profile,route,application,'fixture-secret',threading.Event(),
                                   time.monotonic()+300,source)
        assert result is not None and seconds<15 and result['outcome']=='player_task_complete_unassessed',result
        second=tmp_path/'handoff'/'actors'/'002'
        assert second.joinpath('delivered-knowledge.json').read_bytes()==(tmp_path/'handoff'/'delivered-knowledge.json').read_bytes()
        assert second.joinpath('knowledge-updates.jsonl').read_text()=='' and not application.set_knowledge.called
    finally:release()


def test_the_applications_knowledge_tools_answer_from_the_version_the_driver_adopts(tmp_path):
    """R-REGRESSION (N2): the real application's read and query tools, before and after live adoption."""
    import uuid
    from harness.application import Application
    from harness.computer.runtime import ComputerRuntime
    from harness.player.journal import Journal
    from tests.test_computer_runtime import Channel,Process
    live,_,actor,leave,listed=live_case(tmp_path,published(2))
    (tmp_path/'computer').mkdir()
    runtime=ComputerRuntime(tmp_path/'computer','a'*32,Channel(),Process(),time.monotonic()+90,
        dict(max_inputs=10,max_requests=10,max_frames=10,max_bytes=2**20))
    journal=Journal(tmp_path/'player.sqlite3')
    try:
        application=Application(runtime,journal,tmp_path/'contexts',knowledge=tmp_path/'delivered-knowledge.json')
        token=runtime.add_actor()['token']
        def tool(name,**args):
            result,_=application.call(token,name,dict(intent='Check delivered knowledge',cites=[],**args),uuid.uuid4().hex)
            items=result['hits'] if name=='player_knowledge_query' else result['records']
            return result['version'],[r['id'] for r in items]
        assert tool('player_knowledge_read',id_or_title='fact-3')==('v2',[])
        assert tool('player_knowledge_query',query='claim')==('v2',['fact-1','fact-2'])
        live.begin(actor);leave(published(3))
        live.poll(application)
        assert listed()==['v3']
        assert tool('player_knowledge_read',id_or_title='fact-3')==('v3',['fact-3'])
        assert tool('player_knowledge_query',query='claim')==('v3',['fact-1','fact-2','fact-3'])
    finally:
        runtime.close();journal.close()


def test_driver_copies_delivered_knowledge_as_exact_bytes(tmp_path):
    import hashlib
    profile,route,application=driver_case(tmp_path)
    source=tmp_path/'delivered-knowledge.json'
    data=source.read_bytes()+b'\r\n'
    source.write_bytes(data)
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    assert result['actors'][0]['accounting_complete']
    target=tmp_path/'actors/001/delivered-knowledge.json'
    assert target.read_bytes()==data
    frozen=json.loads((target.parent/'frozen.json').read_text())
    assert frozen['files']['delivered-knowledge.json']==hashlib.sha256(data).hexdigest()


def test_missing_response_record_cannot_pass_as_an_unpriced_settlement(tmp_path):
    rows=[START,dict(type='request-start',request_id='request-1',purpose='player'),
          dict(type='settled',requests=1,player_requests=1,spent_usd='0',unpriced_requests=1)]
    result=finished(tmp_path,rows)
    assert result['spent_usd']=='0' and result['unpriced_requests']==1
    assert not result['accounting_complete'] and result['observed_attempts']==1


def test_controller_retains_control_intent_and_checks_direct_finish_identity(tmp_path):
    profile,route,application=driver_case(tmp_path,'Frozen mission READ_CONTROL')
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    assert result['outcome']=='player_external_stop_complete_unassessed',result
    intent=json.loads((tmp_path/'orderly-stop.json').read_text())
    command=json.loads((tmp_path/'actors/001/control.json').read_text())
    assert intent['id']==command['id']==result['actors'][0]['settled']['control_id']
    assert intent['trigger']=='spend'
    assert set(command)=={'schema','id','session','actor_id','type'}


def test_frame_reserve_requests_ending_with_budget_left(tmp_path):
    profile,route,application=driver_case(tmp_path,'Frozen mission READ_CONTROL',low_frames=True)
    profile['ending_reserve']['usd']='0.01'
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    assert result['ending_request']['trigger']=='frames' and result['observed_attempts']==1,result


@pytest.mark.parametrize('fault',['WRONG_CONTROL','NO_FINISH'])
def test_unbound_or_missing_direct_finish_never_accepts_stop(tmp_path,fault):
    profile,route,application=driver_case(tmp_path,'Frozen mission READ_CONTROL '+fault)
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    assert result['outcome']=='incomplete' and result['actors'][0]['orchestration_error'],result
    application.runtime.stop.assert_called()
    assert result['observed_attempts']==1


def test_pending_stop_survives_verified_handoff_before_successor_action(tmp_path):
    profile,route,application=driver_case(tmp_path,'Frozen mission READ_CONTROL HANDOFF_RACE',two_actors=True)
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    assert result['outcome']=='player_external_stop_complete_unassessed',result
    first=json.loads((tmp_path/'actors/001/control.json').read_text())
    second=json.loads((tmp_path/'actors/002/control.json').read_text())
    assert first['id']==second['id'] and first['actor_id']!=second['actor_id']
    assert result['observed_attempts']==2 and application.runtime.confirm_quiescent.call_count==1
    # The successor's route carries the dollars the first actor left, and the totals add both actors' counted cost.
    limits=[json.loads((tmp_path/f'actors/{n}/route.json').read_text())['spend_limit_usd'] for n in ('001','002')]
    assert limits==['1','0.996'] and [actor_evidence(tmp_path,i)['allocated_usd'] for i in (1,2)]==limits
    assert (result['reported_usd'],result['spent_usd'],result['spend_complete'])==('0.008','0.008',True)
    launched=json.loads((tmp_path/'actors/002/host-process.json').read_text())['argv']
    assert launched[launched.index('--pending-control-id')+1]==first['id']
    # Every actor gets the same tool table and system prompt, so their request prefixes are byte-identical;
    # only the final actor's service refuses a handoff.
    files=[{name:(tmp_path/f'actors/{n}/{name}').read_bytes() for name in ('mcp.json','context.txt')} for n in ('001','002')]
    tools=[json.loads(entry['mcp.json'])['enabled_tools'] for entry in files]
    assert 'player_handoff' in tools[0] and tools[0]==tools[1]
    assert files[0]['context.txt']==files[1]['context.txt']
    # The per-actor audit IDs sit in the first user message, never in the system prompt.
    prompts=[(tmp_path/f'actors/{n}/prompt.txt').read_text() for n in ('001','002')]
    for prompt,record in zip(prompts,(first,second)):
        assert f"Current mechanical session={'b'*32}; your actor={record['actor_id']}; these audit IDs grant no authority." in prompt
        assert record['actor_id'] not in files[0]['context.txt'].decode()
    assert 'unfinished work' not in prompts[1] and 'from your predecessor actor' not in prompts[1]


def test_operator_labels_never_reach_the_player_host(tmp_path):
    """Frozen analysis labels are operator data, absent from every player-visible input."""
    marks=dict(arm='LABEL-ARM-9f3',start='LABEL-START-9f3',scenario='LABEL-SCENARIO-9f3',world='LABEL-WORLD-9f3',lineage='LABEL-LINEAGE-9f3',admission=7777)
    profile,route,application=driver_case(tmp_path,'Frozen mission READ_CONTROL HANDOFF_RACE',two_actors=True)
    profile['labels']=marks
    launches=[];real=subprocess.Popen
    def spy(*args,**kwargs):
        launches.append((args[0],kwargs['env']));return real(*args,**kwargs)
    with patch('tools.campaign_player.subprocess.Popen',side_effect=spy):
        result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    assert result['outcome']=='player_external_stop_complete_unassessed',result
    assert len(launches)==2
    # The integer position is checked through the label object; its digits alone could collide with hashes.
    needles=[value for value in marks.values() if isinstance(value,str)]+['LABEL-']
    # Argv and environment handed to each host process.
    for argv,env in launches:
        text=json.dumps([argv,env])
        assert not any(needle in text for needle in needles),text
    # Every file the driver wrote for the actors: route, prompt, context, MCP config,
    # actor identity, control command, frozen digests and final report.
    written=[path for path in (tmp_path/'actors').rglob('*') if path.is_file()]
    assert {'route.json','prompt.txt','context.txt','mcp.json','actor.json','frozen.json','control.json'}<={p.name for p in written}
    for path in written:
        content=path.read_text()
        assert not any(needle in content for needle in needles),path
    # Nothing label-derived was requested of the runtime on behalf of an actor.
    assert application.runtime.add_actor.call_args_list==[((),{}),((),{})]


def test_single_host_admission_keeps_the_constant_tool_table_and_marks_its_actor_final(tmp_path):
    profile,route,application=driver_case(tmp_path)
    run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    assert json.loads((tmp_path/'actors/001/mcp.json').read_text())['enabled_tools']==configuration('x')['enabled_tools']
    assert 'player_handoff' in json.loads((tmp_path/'actors/001/mcp.json').read_text())['enabled_tools']


def test_permanent_fence_prevents_actor_admission(tmp_path):
    profile,route,application=driver_case(tmp_path)
    application.runtime.channel.stopped.set()
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)
    assert result['outcome']=='interrupted' and not result['actors']
    application.runtime.add_actor.assert_not_called()


def test_actor_stop_is_a_permanent_fence_without_normal_native_exit():
    channel=SimpleNamespace(stopped=threading.Event(),stop_origin=lambda:dict(requested_wall=100.002,reason='Actor adapter closed'))
    channel.stopped.set()
    assert finish_interruption(channel)['reason']=='Input permanently fenced outside accepted host cleanup'


def fence_on_host_settlement(monkeypatch,runtime,reason=NATIVE_EOF_REASON):
    """Simulate the native fault by the time the host's final trace is collected."""
    finish=HostEvents.finish
    def finish_with_fence(events):
        runtime.channel.stop_origin=lambda:dict(reason=reason)
        runtime.channel.fault=reason
        runtime.channel.stopped.set()
        return finish(events)
    monkeypatch.setattr(HostEvents,'finish',finish_with_fence)


@pytest.mark.parametrize('suffix,stop_reason,verified,expected',[
    ('',NATIVE_EOF_REASON,True,'player_task_complete_unassessed'),
    (' READ_CONTROL',NATIVE_EOF_REASON,True,'player_external_stop_complete_unassessed'),
    (' CANNOT_CONTINUE',NATIVE_EOF_REASON,True,'player_cannot_continue_unassessed'),
    (' CANNOT_CONTINUE',None,True,'player_cannot_continue_unassessed'),
    (' CANNOT_CONTINUE',NATIVE_EOF_REASON,False,'interrupted'),
    (' CANNOT_CONTINUE','Native receive failed: Bad header',True,'interrupted'),
    ('',NATIVE_EOF_REASON,False,'interrupted'),
    (' NO_FINISH',NATIVE_EOF_REASON,True,'interrupted'),
    (' HOST_FAILURE',NATIVE_EOF_REASON,True,'interrupted'),
    (' READ_CONTROL WRONG_CONTROL',NATIVE_EOF_REASON,True,'interrupted'),
    ('','Native receive failed: Bad header',True,'interrupted'),
])
def test_terminal_fence_requires_native_exit_and_an_accepted_finish(tmp_path,monkeypatch,suffix,stop_reason,verified,expected):
    profile,route,application=driver_case(tmp_path,'Frozen mission'+suffix)
    if stop_reason is not None:fence_on_host_settlement(monkeypatch,application.runtime,stop_reason)
    verify_exit=Mock(return_value=verified)
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300,
        native_exit_zero=verify_exit)
    assert result['outcome']==expected,result
    if stop_reason is not None:assert application.runtime.channel.stopped.is_set()
    actor=actor_evidence(tmp_path,1)
    final=tmp_path/'working-state-final.json'
    provenance=tmp_path/'working-state-provenance.json'
    if 'CANNOT_CONTINUE' in suffix:assert actor['player_finish']['disposition']=='cannot_continue'
    if expected=='interrupted':
        assert actor['interruption']['stop']['reason']==stop_reason
        assert not final.exists() and not provenance.exists()
    else:
        assert 'interruption' not in actor
        assert final.read_bytes()==(tmp_path/'actors/001/working-state-final.json').read_bytes()
        assert json.loads(provenance.read_text())['working_state_sha256']==actor['player_finish']['working_state_sha256']
    assert verify_exit.call_count==int(suffix in ('',' READ_CONTROL',' CANNOT_CONTINUE') and stop_reason==NATIVE_EOF_REASON)
    if 'READ_CONTROL' in suffix:assert result['ending_request']['trigger']=='spend'


def test_successor_starts_in_ending_if_predecessor_crossed_reserve_between_polls(tmp_path):
    profile,route,application=driver_case(tmp_path,'Frozen mission HANDOFF_RACE',two_actors=True)
    profile['ending_reserve']['usd']='0.997'
    popen=subprocess.Popen

    def wait_for_fast_handoff(arguments,**kwargs):
        child=popen(arguments,**kwargs)
        if arguments[arguments.index('--actor-id')+1]=='a'*32:
            # Complete the first host before the driver can perform a live budget poll.
            child.wait(timeout=5)
        return child

    with patch('tools.campaign_player.subprocess.Popen',side_effect=wait_for_fast_handoff):
        result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),time.monotonic()+300)

    assert result['outcome']=='player_external_stop_complete_unassessed',result
    intent=result['ending_request']
    assert (intent['trigger'],intent['spend_remaining_usd'])==('spend','0.996')
    assert not (tmp_path/'actors/001/control.json').exists()
    launched=json.loads((tmp_path/'actors/002/host-process.json').read_text())['argv']
    assert launched[launched.index('--pending-control-id')+1]==intent['id']


def test_a_trace_line_within_the_bound_is_read_wherever_read_boundaries_fall(tmp_path):
    """R-REGRESSION (#946): the bound was checked on the read buffer, so an allowed line that began
    partway through a read made the buffer exceed the bound and the whole trace unreadable."""
    padding=lambda size:dict(type='assistant-text',text='x'*size)
    # The long line starts three quarters into the first read and ends inside a later, full read.
    rows=[START,padding(786432),padding(31*1048576+524288),padding(1048576),
          dict(type='request-start',request_id='request-1',purpose='player'),cost('request-1','0.1'),
          dict(type='settled',requests=1,player_requests=1,ok=True,spent_usd='0.1',unpriced_requests=0)]
    result=finished(tmp_path,rows)
    assert result['accounting_complete'] and result['spent_usd']=='0.1',result
    path=tmp_path/'host.jsonl'
    path.write_text(json.dumps(START)+'\n'+json.dumps(padding(32*1048576)))
    events=HostEvents(path)
    try:
        with pytest.raises(ControlError,match='exceeds original telemetry bound'):events.finish()
    finally:events.close()


def test_a_driver_stop_stays_the_reason_when_the_stopped_hosts_accounting_is_unresolved(tmp_path):
    """R-REGRESSION (#946): the driver's own stop reason was replaced by the ControlError its stopped,
    unsettled host then raised, hiding why the run ended."""
    profile,route,application=driver_case(tmp_path,'Frozen mission HANG')
    stopped=threading.Event();threading.Timer(1,stopped.set).start()
    result=run_hosts(tmp_path,profile,route,application,'fixture-secret',stopped,time.monotonic()+300)
    actor=actor_evidence(tmp_path,1)
    assert result['reason']=='Original host deadline/cancellation',result
    assert actor['orchestration_error'].startswith('ControlError: Host accounting'),actor
    assert not actor['accounting_complete']


def test_exhausted_final_report_grace_stays_the_reason_when_the_stopped_hosts_accounting_is_unresolved(tmp_path):
    profile,route,application=driver_case(tmp_path,'Frozen mission HANG')
    popen=subprocess.Popen
    def launch(*args,**kwargs):
        child=popen(*args,**kwargs)
        application.runtime.channel.stopped.set()
        return child
    # Only the driver's clock runs fast, so the 30-second grace passes in about a second and a half.
    start=time.monotonic()
    fast=SimpleNamespace(monotonic=lambda:start+(time.monotonic()-start)*20,sleep=time.sleep,time=time.time)
    with patch('tools.campaign_player.time',fast), patch('tools.campaign_player.subprocess.Popen',launch):
        result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),fast.monotonic()+300)
    assert result['reason']=='Original final-report grace exhausted',result
    assert result['actors'][0]['orchestration_error'].startswith('ControlError: Host accounting')


@pytest.mark.parametrize('after_handoff',[False,True])
def test_pause_grace_cannot_claim_admission_final_board(tmp_path,after_handoff):
    prompt='HANDOFF_RACE PAUSE_SUCCESSOR' if after_handoff else 'PAUSE_FIRST UNVERIFIED_BOARD'
    profile,route,application=driver_case(tmp_path,'Frozen mission '+prompt,two_actors=True)
    paused_actor=tmp_path/'actors'/('002' if after_handoff else '001')
    channel=application.runtime.channel
    elapsed=0

    def sleep(seconds):
        nonlocal elapsed
        if channel.stopped.is_set():
            elapsed+=31
        elif (paused_actor/'working-state-final.json.paused').exists():
            channel.stopped.set()
        else:
            time.sleep(min(seconds,.01))

    clock=SimpleNamespace(monotonic=lambda:time.monotonic()+elapsed,sleep=sleep,time=time.time)
    with patch('tools.campaign_player.time',clock):
        result=run_hosts(tmp_path,profile,route,application,'fixture-secret',threading.Event(),clock.monotonic()+300)

    assert result['reason']=='Original final-report grace exhausted',result
    assert len(result['actors'])==(2 if after_handoff else 1)
    assert application.runtime.add_actor.call_count==len(result['actors'])
    actor=actor_evidence(tmp_path,len(result['actors']))
    assert actor['settled'] is None and not actor['accounting_complete'] and not actor['spend_complete']
    assert not result['spend_complete']
    assert not (tmp_path/'working-state-final.json').exists()
    assert not (tmp_path/'working-state-provenance.json').exists()
    if after_handoff:
        assert result['actors'][0]['accounting_complete']
        assert (paused_actor/'working-state.json').read_bytes() == (
            tmp_path/'actors/001/working-state-final.json').read_bytes()
    else:
        assert (paused_actor/'working-state-final.json').is_file()



def test_a_driver_stop_stays_the_reason_even_when_the_stopped_host_settles_cleanly(tmp_path):
    """R-REGRESSION (#946): when a cancelled host still emits a complete settlement and exits cleanly,
    the latched driver stop reason must survive instead of being overwritten by generic host failure."""
    profile,route,application=driver_case(tmp_path,'Frozen mission HANG')
    stopped=threading.Event();threading.Timer(0.3,stopped.set).start()
    clean_events={'accounting_complete':True,'settled':{'ok':False,'reason':'cancelled','requests':0,'player_requests':0,'spent_usd':'0','unpriced_requests':0},
        'handoff':None,'player_finish':None,'observed_attempts':0,'observed_recall_attempts':0,'requests':[],'spent_usd':'0','unpriced_requests':0,'unpriced_recall_requests':0,'spend_complete':True,'reported_usd':'0',
        'reflection_requests_used':0,'reflection_reported_usd':'0','reflection_unpriced_requests':0}
    with patch.object(HostEvents,'finish',return_value=clean_events):
        result=run_hosts(tmp_path,profile,route,application,'fixture-secret',stopped,time.monotonic()+300)
    assert result['reason']=='Original host deadline/cancellation',result
    assert len(result['actors'])==1 and 'orchestration_error' not in result['actors'][0]


def test_spend_reserve_reached_triggers_orderly_stop_even_above_raw_ending_reserve(tmp_path):
    """Ballot 7: when `spend-reserve-reached` arrives for the active actor, the driver sends `orderly_stop`
    immediately even though `dollars_left` is still above raw `ending_reserve.usd`."""
    profile, route, application = driver_case(tmp_path, 'Frozen mission RESERVE_REACHED')
    result = run_hosts(tmp_path, profile, route, application, 'fixture-secret', threading.Event(), time.monotonic() + 300)
    assert result['outcome'] == 'player_external_stop_complete_unassessed', result
    assert result['ending_request'] is not None and result['ending_request']['trigger'] == 'spend'
    assert actor_evidence(tmp_path,1)['ending_control_id'] == result['ending_request']['id']
    assert result['actors'][0]['accounting_complete'] is True
    # Pre-host-start spend-reserve-reached is rejected cleanly.
    bad = tmp_path / 'bad-host.jsonl'
    bad.write_text(json.dumps(dict(type='spend-reserve-reached', actor_id='a' * 32)) + '\n')
    events = HostEvents(bad)
    try:
        with pytest.raises(ControlError, match='lacks current origin'):
            events.finish()
    finally:
        events.close()


def test_wall_reserve_gives_even_the_first_actor_the_pending_ending_control(tmp_path):
    profile, route, application = driver_case(tmp_path, two_actors=True)
    profile['ending_reserve']['seconds'] = 120
    result = run_hosts(tmp_path, profile, route, application, 'fixture-secret', threading.Event(), time.monotonic() + 125)
    assert result['outcome'] == 'player_external_stop_complete_unassessed', result
    assert result['ending_request']['trigger'] == 'wall_seconds'
    assert len(result['actors']) == 1
    assert result['actors'][0]['settled']['control_id'] == result['ending_request']['id']


@pytest.mark.parametrize('when', ['pre-launch', 'live'])
def test_operator_finish_up_uses_existing_one_shot_control(tmp_path, when):
    from tools.campaign_resume import STOP_REQUEST, atomic_sidecar

    profile, route, application = driver_case(tmp_path, 'Frozen mission READ_CONTROL')
    profile['ending_reserve']['usd'] = '0.01'
    request = dict(schema='operator-stop-request/1', session=profile['session'],
                   requested_wall=time.time(), reason='Wrap up now')
    popen = subprocess.Popen

    def spawn(*args, **kwargs):
        child = popen(*args, **kwargs)
        if when == 'live':
            atomic_sidecar(tmp_path / STOP_REQUEST, request)
        return child

    if when == 'pre-launch':
        atomic_sidecar(tmp_path / STOP_REQUEST, request)
    with patch('tools.campaign_player.subprocess.Popen', side_effect=spawn):
        result = run_hosts(tmp_path, profile, route, application, 'fixture-secret', threading.Event(),
                           time.monotonic() + 300)
    assert result['outcome'] == 'player_external_stop_complete_unassessed', result
    intent = json.loads((tmp_path / 'orderly-stop.json').read_text())
    control = json.loads((tmp_path / 'actors/001/control.json').read_text())
    launched = json.loads((tmp_path / 'actors/001/host-process.json').read_text())['argv']
    assert intent['trigger'] == 'operator' and set(intent) == {
        'id', 'trigger', 'requested_wall', 'remaining', 'spend_remaining_usd'}
    assert control['id'] == result['actors'][0]['settled']['control_id'] == intent['id']
    assert launched[launched.index('--pending-control-id') + 1] == (intent['id'] if when == 'pre-launch' else 'none')


def test_invalid_operator_request_fences_instead_of_starting_an_actor(tmp_path):
    from tools.campaign_resume import STOP_REQUEST, atomic_sidecar

    profile, route, application = driver_case(tmp_path, 'Frozen mission')
    atomic_sidecar(tmp_path / STOP_REQUEST, dict(schema='operator-stop-request/1', session='f' * 32,
                                                requested_wall=time.time(), reason='Wrong target'))
    with patch('tools.campaign_player.subprocess.Popen') as popen:
        result = run_hosts(tmp_path, profile, route, application, 'fixture-secret', threading.Event(),
                           time.monotonic() + 300)
    popen.assert_not_called()
    application.runtime.stop.assert_called_once()
    assert result['outcome'] == 'incomplete' and 'Invalid operator stop request' in result['reason']


def test_board_output_failure_prevents_a_clean_finish(tmp_path):
    profile, route, application = driver_case(tmp_path, 'Frozen mission')
    (tmp_path / 'working-state-provenance.json').mkdir()
    result = run_hosts(tmp_path, profile, route, application, 'fixture-secret', threading.Event(),
                       time.monotonic() + 300)
    assert result['outcome'] == 'incomplete'
    assert result['reason'] == 'Could not persist admission final working state'
    assert not (tmp_path / 'working-state-final.json').exists()


@pytest.mark.parametrize('handoff', [False, True])
def test_driver_receipt_failure_blocks_admission_finish_and_succession(tmp_path, handoff):
    from tools import campaign_player

    suffix = ' HANDOFF_RACE' if handoff else ''
    profile, route, application = driver_case(tmp_path, 'Frozen mission'+suffix, two_actors=True)
    write = campaign_player.write_new

    def refuse_receipt(path, *args, **kwargs):
        if path.name == 'driver-receipt.json':
            raise PermissionError('fixture')
        write(path, *args, **kwargs)

    with patch.object(campaign_player, 'write_new', side_effect=refuse_receipt):
        result = run_hosts(tmp_path, profile, route, application, 'fixture-secret', threading.Event(),
                           time.monotonic() + 300)
    assert result['outcome'] == 'incomplete' and result['reason'] == 'Could not persist actor driver receipt'
    assert result['actors'][0]['receipt_error'] == 'PermissionError'
    assert application.runtime.add_actor.call_count == 1
    assert not (tmp_path / 'working-state-final.json').exists()


@pytest.mark.parametrize('suffix, message', [
    ('BAD_BOARD_DIGEST', 'terminal digest'),
    ('HANDOFF_RACE BAD_BOARD_DIGEST', 'terminal digest'),
    ('HANDOFF_RACE BAD_BOARD_SUMMARY', 'sealed handoff summary'),
])
def test_terminal_board_must_match_digest_and_sealed_handoff_summary(tmp_path, suffix, message):
    profile, route, application = driver_case(tmp_path, 'Frozen mission '+suffix, two_actors=True)
    result = run_hosts(tmp_path, profile, route, application, 'fixture-secret', threading.Event(), time.monotonic()+300)
    assert result['outcome'] == 'incomplete' and message in result['reason']
    assert application.runtime.add_actor.call_count == 1
    assert not (tmp_path / 'working-state-final.json').exists()


def test_unpriced_fenced_reflection_closes_before_successor_at_reserve_boundary(tmp_path):
    profile, route, app = driver_case(tmp_path, 'Frozen mission HANDOFF_RACE FENCED_REFLECTION', two_actors=True)
    profile['ending_reserve']['usd'] = '0.496'
    config = dict(every_decisions=1, max_requests=2, spend_cap_usd='0.5', timeout_seconds=5)
    profile['reflection'] = route['reflection'] = config
    result = run_hosts(tmp_path, profile, route, app, 'fixture-secret', threading.Event(), time.monotonic()+300)

    assert result['outcome'] == 'player_task_complete_unassessed', result
    first, second = (actor_evidence(tmp_path,i) for i in (1,2))
    assert first['settled']['requests'] == 2 and first['settled']['player_requests'] == 1
    assert (result['reflection_requests_used'], result['reflection_reported_usd'],
            result['reflection_unpriced_requests']) == (1, '0', 1)
    assert result['reported_usd'] == '0.008' and result['unpriced_requests'] == 1
    assert second['allocated_usd'] == '0.746'
    assert json.loads((tmp_path/'actors/001/route.json').read_text())['reflection']['spend_cap_usd'] == '0.254'
    assert json.loads((tmp_path/'actors/002/route.json').read_text())['reflection'] is None


def test_reflection_carryover_and_settlement_preserve_the_frozen_lane_split(tmp_path):
    from tools import campaign_run, spend_authorization as spend
    from tests.test_spend_authorization import envelope, LINEAGE

    profile, route, app = driver_case(tmp_path, 'Frozen mission HANDOFF_RACE FENCED_REFLECTION', two_actors=True)
    config = dict(every_decisions=1, max_requests=2, spend_cap_usd='0.45', timeout_seconds=5)
    profile['reflection'] = route['reflection'] = config
    profile['spend_limit_usd'] = route['spend_limit_usd']
    profile['ending_reserve']['usd'] = '0.10'
    ledger = envelope(tmp_path, limit='1.2', reserve='0.2')
    ref = dict(schema=spend.REF_SCHEMA, authorization_id='test', deadline_utc=ledger.status()['deadline_utc'],
               player_reservation_key='player', reflection_reservation_key='reflection', curator_reservation_key=None)
    profile['spend_authorization'] = ref
    rows = spend.player_requests(tmp_path, profile, route, LINEAGE)
    ledger.reserve_many(rows)
    ledger.verify(rows, deadline=ref['deadline_utc'], start=True)
    driver = run_hosts(tmp_path, profile, route, app, 'fixture-secret', threading.Event(), time.monotonic()+300)
    assert driver['outcome'] == 'player_task_complete_unassessed', driver
    assert driver['spend_authorization'] == ref
    assert json.loads((tmp_path/'actors/001/route.json').read_text())['reflection']['spend_cap_usd'] == '0.45'
    assert json.loads((tmp_path/'actors/002/route.json').read_text())['reflection'] is None
    receipt = dict(schema='campaign-receipt/8', session=profile['session'], ended_wall=time.time(),
                   deciding_hosts_quiescent=True, spend_authorization=ref, driver=driver,
                   accounting=campaign_run.accounting(profile, route, driver, True))
    for name, value in (('driver.json', driver), ('receipt.json', receipt)):
        (tmp_path / name).write_text(json.dumps(value))
    ledger.settle_player(tmp_path)
    status = ledger.status()
    assert status['settled_usd'] == '0.258' and status['pending_conservative_usd'] == '0'
    assert {row['lane']: row['charge'] for row in status['reservations']} == {'player': '0.008', 'reflection': '0.25'}


LEASE_HOST = r"""
import hashlib
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, os.getcwd())
from harness.player_client import PlayerClient
from tools.player_working_state import serialize_working_state

flags = dict(zip(sys.argv[2::2], sys.argv[3::2]))
opening = Path(flags['--working-state'])
index = int(opening.parent.name)
prompt = Path(flags['--prompt']).read_text()
config = json.loads(Path(flags['--mcp-config']).read_text())
client = PlayerClient(Path(config['args'][-1]))
actor = flags['--actor-id']
session = flags['--session']
board = json.loads(opening.read_bytes())
route = json.loads(Path(flags['--config']).read_text())

def emit(kind, **row):
    print(json.dumps(dict(type=kind, **row)), flush=True)

def cost(purpose, request, amount):
    emit('request-start', request_id=request, purpose=purpose)
    emit('response-complete', request_id=request, purpose=purpose,
         reported_cost_usd=amount, counted_cost_usd=amount,
         cost_counted_as='unpriced' if amount is None else 'provider-reported')

emit('host-start', schema='player-host/14', telemetry_version=14, session=session, actor_id=actor, reflection=route['reflection'])
rotations, failures = map(int, prompt.splitlines()[0].split())
if index <= failures:
    if 'no-board' not in prompt:
        board.update(situation=f'verified progress from {index}', version=board['version']+1, situation_rev=board['situation_rev']+1)
        data = serialize_working_state(board)
        commits = opening.parent/'working-state-commits'
        commits.mkdir()
        if 'missing' not in prompt:
            (commits/f'v{board["version"]}.json').write_bytes(data)
        if 'orphan' not in prompt:
            emit('working-state-commit', actor_id=actor, version=board['version'], base_version=board['version']-1,
                 working_state_sha256='a'*64 if 'bad-digest' in prompt else hashlib.sha256(data).hexdigest())
    priced = 'priced-reflection' in prompt
    cost('reflection', 'request-1', '0.01' if priced else None)
    cost('player', 'request-2', None)
    if 'open-tool' in prompt:
        emit('tool-start', request_id='request-2', tool_call_id='lost', tool='computer_input')
    if 'uncertain' in prompt:
        emit('tool-refused', reason='uncertain-input')
    emit('abort', reason='provider-error', response_progress=dict(tool_argument_bytes=1 if 'arg-bytes' in prompt else 0))
    if 'no-retire' not in prompt:
        client.close()
    emit('settled', ok=False, reason='provider-error', requests=2, player_requests=1,
         spent_usd='0.01' if priced else '0', unpriced_requests=1 if priced else 2, diagnostics={'original': True})
    sys.exit(1)

cost('player', 'request-1', '0.01')
if index <= rotations:
    summary = f'Rotation {index}'
    handoff, _, error = client.call('player_handoff', dict(intent='Continue the fixture', summary=summary))
    assert not error and client.sealed, handoff
    board.update(situation=summary, version=board['version']+1, situation_rev=board['situation_rev']+1)
    data = serialize_working_state(board)
    Path(flags['--working-state-out']).write_bytes(data)
    issued = handoff['handoff']
    emit('handoff', session=session, actor_id=actor, handoff_id=issued['operation_id'], context_id=issued['context_id'],
         context_sha256=issued['context_sha256'], grants_authority=False, working_state_sha256=hashlib.sha256(data).hexdigest())
    reason = 'handoff'
else:
    data = serialize_working_state(board)
    Path(flags['--working-state-out']).write_bytes(data)
    reason = 'task_complete'
    emit('player-finish', disposition=reason, control_id=None, working_state_sha256=hashlib.sha256(data).hexdigest(),
         report='x'*8192)
client.close()
emit('settled', ok=True, reason=reason, requests=1, player_requests=1, spent_usd='0.01', unpriced_requests=0)
"""


@pytest.fixture
def lease_case(tmp_path):
    from harness.application import Application
    from harness.computer.runtime import ComputerRuntime
    from harness.player.journal import Journal
    from harness.server import serve
    from test_computer_runtime import Channel, Process

    profile, route, _ = driver_case(tmp_path, session='a'*32)
    profile.update(max_actors=25, recovery=dict(max_consecutive_recoveries=3,max_lease_recoveries=5,backoff_seconds=0))
    route['unpriced_request_usd']='0.04'
    (tmp_path/'adapter.py').write_text(LEASE_HOST)
    native = Process()
    deadline=time.monotonic()+300
    runtime=ComputerRuntime(tmp_path,profile['session'],Channel(),native,deadline,
        dict(max_inputs=100,max_requests=100,max_frames=100,max_bytes=10**8),max_actors=25)
    memory=Journal(tmp_path/'journal.sqlite3')
    app=Application(runtime,memory,tmp_path/'contexts',knowledge=tmp_path/'delivered-knowledge.json')
    server, thread=serve(app,0)
    profile['port']=server.server_port
    stopped=threading.Event()
    def run_case(rotations, failures, options=''):
        (tmp_path/'prompt.txt').write_text(f'{rotations} {failures}\n{options}')
        return run_hosts(tmp_path,profile,route,app,'fixture-secret',stopped,deadline)
    try:
        yield run_case, profile, runtime, native, stopped
    finally:
        server.shutdown()
        server.server_close()
        thread.join(2)
        runtime.close()
        memory.close()


def test_thirteen_actors_rotate_under_one_native_lease_with_bounded_receipt(tmp_path, lease_case):
    from tools.campaign_player import _compact_actor

    run_case, _, runtime, native, _ = lease_case
    result=run_case(12,0)
    assert result['outcome']=='player_task_complete_unassessed', result
    assert runtime.process is native and not runtime.channel.stopped.is_set()
    assert [r['index'] for r in result['actors']]==list(range(1,14))
    assert [r['stage'] for r in runtime.status()['actors']]==['quiescent']*13
    assert runtime.store.counts()['requests']==12 and runtime.channel.calls==[]
    last = actor_evidence(tmp_path,13)
    assert len(last['player_finish']['report'])==8192
    assert result['actors'][-1]['receipt_sha256']==hashlib.sha256(
        (tmp_path/'actors/013/driver-receipt.json').read_bytes()).hexdigest()
    largest_actor=_compact_actor(dict(last,receipt_sha256='f'*64))
    assert len(json.dumps(dict(schema='campaign-receipt/8',driver=dict(result,actors=[largest_actor]*999))).encode()) < 1048576


@pytest.mark.parametrize('board', ['committed','no-board'])
def test_predispatch_recovery_carries_exact_board_and_conservative_exposure(tmp_path, lease_case, board):
    run_case, _, runtime, native, _=lease_case
    result=run_case(0,1,board)
    assert result['outcome']=='player_task_complete_unassessed', result
    first,second=result['actors']
    assert first['settled']==dict(ok=False,reason='provider-error')
    assert actor_evidence(tmp_path,1)['settled']['diagnostics']=={'original': True}
    assert first['recovery']['successor_index']==2 and second['recovered_from_index']==1
    assert first['recovery']['conservative_spend_remaining_usd']=='0.92'
    assert actor_evidence(tmp_path,2)['allocated_usd']=='0.92'
    assert result['unpriced_requests']==2 and result['reflection_unpriced_requests']==1
    old=tmp_path/'actors/001'/('working-state.json' if board=='no-board' else 'working-state-commits/v1.json')
    assert (tmp_path/'actors/002/working-state.json').read_bytes() == old.read_bytes()
    assert runtime.process is native and not runtime.channel.stopped.is_set()
    assert runtime.store.counts()['requests']==0


@pytest.mark.parametrize('fault',['missing','bad-digest','orphan','open-tool','uncertain','arg-bytes','no-retire'])
def test_failed_recovery_proof_never_admits_a_successor(tmp_path, lease_case, fault):
    run_case, _, _, _, _=lease_case
    result=run_case(0,1,fault)
    assert result['actors'][0]['settled']['ok'] is False
    assert result['outcome']!='player_task_complete_unassessed'
    assert len(result['actors'])==1 and 'recovery' not in result['actors'][0]
    assert not (tmp_path/'actors/002').exists()


@pytest.mark.parametrize('selected', ['max_consecutive_recoveries','max_lease_recoveries'])
def test_predispatch_recovery_caps_each_successor(tmp_path, lease_case, selected):
    run_case, profile, _, _, _=lease_case
    profile['recovery'][selected]=1
    result=run_case(0,3)
    assert len(result['actors'])==2 and result['actors'][1]['recovered_from_index']==1
    assert 'recovery' not in result['actors'][1]


@pytest.mark.parametrize('pause', [False, True])
def test_pause_or_pending_orderly_stop_preempts_recovery_backoff(tmp_path, lease_case, monkeypatch, pause):
    from tools.campaign_resume import STOP_REQUEST

    run_case, profile, runtime, _, stopped=lease_case
    profile['recovery']['backoff_seconds']=5
    delays=[]
    def interrupt(delay):
        delays.append(delay)
        if pause:
            runtime.stop('Operator Pause')
        else:
            (tmp_path/STOP_REQUEST).write_text(json.dumps(dict(schema='operator-stop-request/1',
                session=profile['session'],requested_wall=time.time(),reason='finish the fixture')))
        return False
    monkeypatch.setattr(stopped,'wait',interrupt)
    result=run_case(0,1)
    assert len(result['actors'])==1 and len(delays)==1 and 0 < delays[0] <= .1
    assert (result['ending_request'] is None) if pause else (result['ending_request']['trigger']=='operator')


def test_priced_response_resets_consecutive_but_not_lease_recovery_count(lease_case):
    run_case, profile, _, _, _=lease_case
    profile['recovery'].update(max_consecutive_recoveries=1,max_lease_recoveries=2)
    result=run_case(0,4,'priced-reflection')
    assert len(result['actors'])==3
    assert [a.get('recovered_from_index') for a in result['actors']]==[None,1,2]
    assert result['reported_usd']=='0.03'


def test_prior_unresolved_delivery_prevents_recovery_after_current_writer_retires(lease_case):
    run_case, _, runtime, _, _=lease_case
    old=runtime.add_actor()
    assert runtime.retire_actor(old['actor_id'])==dict(retired=True)
    operation=dict(operation_id='f'*32,actor_id=old['actor_id'],kind='input',created_wall=time.time(),
                   deadline_monotonic=runtime.deadline)
    runtime.store.begin(operation,[],0)
    runtime.store.finish(dict(operation,status='unknown'))
    result=run_case(0,1)
    assert len(result['actors'])==1 and result['actors'][0]['accounting_complete']
    assert runtime.channel.stopped.is_set() and 'recovery' not in result['actors'][0]
    assert runtime.actor_stage(result['actors'][0]['actor_id'])=='quiescent'


def test_recovery_preserves_finishing_reserve_after_unpriced_exposure(lease_case):
    run_case, profile, _, _, _=lease_case
    profile['spend_limit_usd']='0.10'
    result=run_case(0,1)
    assert len(result['actors'])==1 and result['unpriced_requests']==2
    assert result['ending_request'] is None and 'recovery' not in result['actors'][0]
