"""Original host-attempt and spend accounting, and known prelaunch failures."""
from contextlib import nullcontext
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
from tools import campaign_player
from tools.campaign_player import COVERED_PREFIX_FILE,UPDATES_FILE,HostEvents,LiveKnowledge,_actor_opening,_actor_prompt,_pre_dispatch,finish_interruption,run_hosts
from tools.configure_player_tools import configuration
from tools.player_working_state import empty_working_state, serialize_working_state


START=dict(type='host-start',telemetry_version=20,schema='player-host/20')


def test_fresh_actor_prompts_scope_custody_without_rewriting_package(tmp_path):
    mission = b'Observe the live screen.\n'
    working_state = serialize_working_state(empty_working_state())
    (tmp_path / 'prompt.txt').write_bytes(mission)
    (tmp_path / 'working-state.json').write_bytes(working_state)
    profile = dict(session='b' * 32, lineage=dict(parent_checkpoint_sha256=None))
    resumed = dict(profile, lineage=dict(parent_checkpoint_sha256='c' * 64))
    for index in (1, 2):
        # The continuing assignment every request carries, cut or not, never holds one-time admission facts.
        for current in (profile, resumed):
            prompt = _actor_prompt(tmp_path, current, index)
            assert prompt.encode().startswith(mission)
            assert f'Current mechanical session={profile["session"]}; your actor=actor-{index}' in prompt
            assert 'your own tools in this session' in prompt
            assert 'prose cannot carry an input fence across a handoff or clean Resume' in prompt
            assert 'zero pending uncertain operations' not in prompt
            assert 'Verified clean Resume.' not in prompt
    assert (tmp_path / 'prompt.txt').read_bytes() == mission
    assert (tmp_path / 'working-state.json').read_bytes() == working_state


@pytest.mark.parametrize('index, parent, transition, expected, absent', [
    (1, None, None, 'first actor of this admission', ('Verified clean Resume.', 'actor-0')),
    (1, 'c' * 64, None, 'Never replay prior input.', ('sealed its handoff', 'pre-dispatch abort')),
    (2, 'c' * 64, 'handoff', 'after actor-1 sealed its handoff', ('Verified clean Resume.', 'pre-dispatch abort')),
    (2, 'c' * 64, 'recovery', 'actor-1’s pre-dispatch abort', ('Verified clean Resume.', 'sealed its handoff')),
])
def test_actor_opening_reports_only_its_verified_transition(index, parent, transition, expected, absent):
    opening = _actor_opening(dict(lineage=dict(parent_checkpoint_sha256=parent)), index, transition)
    assert expected in opening
    assert 'zero pending uncertain operations' in opening
    assert opening.endswith('This opening notice belongs to your opening context only; context cuts do not repeat it.')
    assert all(phrase not in opening for phrase in absent)
    if parent and index == 1:
        assert 'Verified clean Resume.' in opening
    if transition == 'recovery':
        assert 'verified working state carries over' in opening


def cost(request, amount, purpose='player'):
    return dict(type='response-complete', request_id=request, purpose=purpose, reported_cost_usd=amount)


def finished(tmp_path,rows):
    path=tmp_path/'host.jsonl'
    path.write_text(''.join(json.dumps(row)+'\n' for row in rows))
    events=HostEvents(path)
    try:return events.finish()
    finally:events.close()


def test_host_events_in_flight_tracks_requests_and_tools(tmp_path):
    path = tmp_path / 'host.jsonl'
    path.touch()
    events = HostEvents(path)
    request = dict(request_id='request-1', purpose='player')
    tool = dict(request_id='request-1', tool_call_id='tool-1', tool='update_plan')

    def check(expected, *rows):
        with path.open('a') as stream:
            for row in rows:
                stream.write(json.dumps(row) + '\n')
        events.read()
        assert events.in_flight() is expected

    try:
        check(False, START)
        check(True, dict(request, type='request-start'))
        check(False, cost('request-1', None))
        check(True, dict(request_id='request-2', purpose='player', type='request-start'))
        check(True, dict(cost('request-2', '0'), stop_reason='toolUse'))
        check(True, dict(tool, request_id='request-2', type='tool-start'))
        check(False, dict(tool, request_id='request-2', type='tool-result'))
        check(True, dict(type='player-finish', disposition='task_complete', control_id=None, working_state_sha256='0' * 64))
        check(False, dict(type='settled', ok=True, reason='task_complete', requests=2, player_requests=2,
                          spent_usd='0', board_tip=None, control_id=None))
    finally:
        events.close()


def report_grace_case(tmp_path, monkeypatch, *, finish_limit=None, fence=False, idle=False, wedged=False,
                      settle_gap=False, publish_at=0, expire_at_launch=False, external=None, recover=False):
    """Run the real driver and telemetry reader with scripted child events on a deterministic clock."""
    session = 'a' * 32
    board = serialize_working_state(empty_working_state())
    digest = hashlib.sha256(board).hexdigest()
    (tmp_path / 'prompt.txt').write_text('Observe the fixture.')
    (tmp_path / 'context.txt').write_text('')
    (tmp_path / 'delivered-knowledge.json').write_text(json.dumps(empty()))
    profile = dict(session=session, files={'working-state.json': digest}, port=12345, effort='low',
                   lineage=dict(parent_checkpoint_sha256=None, claim_id='c' * 32), host=dict(argv=['fixture-host']),
                   finish_up=dict(grace_seconds=5))
    route = dict(model=dict(id='fixture', provider='fixture'), request_timeout_seconds=0.2)
    lineage = Mock()
    lineage.read.return_value = (dict(checkpoint_sha256=None, checkpoint=None, claim=dict(
        state='active', session=session, claim_id='c' * 32)), None)
    now = 0.0
    fenced = threading.Event()
    native = SimpleNamespace(poll=lambda: 0 if not (fence or recover) and now >= .1 else None)
    channel = SimpleNamespace(stopped=fenced, stop_origin=lambda: dict(reason='Test input fence'))
    runtime = Mock(process=native, channel=channel)
    actor_id = 'actor-1'
    actor_ids = iter(('actor-1', 'actor-2') if recover else ('actor-1',))

    def add_actor():
        nonlocal actor_id
        actor_id = next(actor_ids)
        return dict(actor_id=actor_id)

    runtime.add_actor.side_effect = add_actor
    if recover:
        runtime.serial = nullcontext()
        runtime.store.deliveries_settled.return_value = True
        runtime.retire_actor.return_value = dict(retired=True)
        profile['recovery'] = dict(consecutive_failures=1, failures_per_hour=2, backoff_seconds=0)
    request = (None if finish_limit is None else
               dict(observed_at=100, hard_deadline=100 + finish_limit, finish_up_id='b' * 32))
    monkeypatch.setattr(campaign_player, 'read_finish_up_request', lambda *_: request if now >= publish_at else None)
    atomic = campaign_player.atomic_sidecar

    def freeze(path, *args, **kwargs):
        nonlocal now
        atomic(path, *args, **kwargs)
        if expire_at_launch and path.name == 'frozen.json':
            now = 1.0

    monkeypatch.setattr(campaign_player, 'atomic_sidecar', freeze)
    monkeypatch.setattr(campaign_player, 'time', SimpleNamespace(monotonic=lambda: now, time=lambda: 100 + now))
    monkeypatch.setattr(campaign_player, 'settled_tail', lambda _: None)
    child = Mock(pid=123, returncode=None)
    child.poll.side_effect = lambda: child.returncode
    output = None

    def emit(*rows):
        for row in rows:
            output.write(json.dumps(row) + '\n')
        output.flush()

    def popen(*_, stdout, **kwargs):
        nonlocal output
        assert not expire_at_launch, 'Host launched after its deadline'
        output = stdout
        emit(START)
        child.returncode = None
        if recover and actor_id == 'actor-1':
            request_id = 'request-1'
            emit(dict(type='request-start', request_id=request_id, purpose='player'),
                 dict(type='broker-refusal', request_id=request_id, purpose='player', status=504, code='upstream-stall'),
                 dict(cost(request_id, '0'), usage_available=False, upstream_dispatched=False,
                      cost_source='pre-dispatch-refusal'),
                 dict(type='abort', reason='upstream-stall', response_progress=dict(tool_argument_bytes=0)),
                 dict(type='settled', ok=False, reason='upstream-stall', requests=1, player_requests=1,
                      spent_usd='0', board_tip=None))
            child.returncode = 1
        return child

    def wait(seconds):
        nonlocal now
        now = round(now + seconds, 2)
        if now == .1 and fence:
            fenced.set()
        if now == .2 and not idle:
            emit(dict(type='request-start', request_id='request-1', purpose='player'))
        if now == .4 and not (idle or wedged):
            emit(cost('request-1', '0'), dict(type='request-start', request_id='request-2', purpose='player'))
        if now == .8 and not (idle or wedged):
            disposition = 'cannot_continue' if fence else 'task_complete'
            control_id = None
            if external:
                disposition, control_id = 'external_stop_complete', request['finish_up_id']
            if settle_gap:
                emit(dict(cost('request-2', '0'), stop_reason='toolUse'))
            else:
                (tmp_path / 'actors' / actor_id / 'working-state-final.json').write_bytes(board)
                emit(cost('request-2', '0'),
                     dict(type='player-finish', disposition=disposition, control_id=control_id, working_state_sha256=digest),
                     dict(type='settled', ok=True, reason=disposition, requests=2, player_requests=2,
                          spent_usd='0', board_tip=None, control_id=control_id,
                          accepted_control_id=control_id if external == 'matched' else None))
                child.returncode = 0
        if settle_gap and now == 1.0:
            disposition = 'cannot_continue' if fence else 'task_complete'
            (tmp_path / 'actors' / actor_id / 'working-state-final.json').write_bytes(board)
            emit(dict(type='player-finish', disposition=disposition, control_id=None, working_state_sha256=digest))
        if settle_gap and now == 1.2:
            disposition = 'cannot_continue' if fence else 'task_complete'
            emit(dict(type='settled', ok=True, reason=disposition, requests=2, player_requests=2,
                      spent_usd='0', board_tip=None, control_id=None))
            child.returncode = 0

    def close_group(process):
        signals = [] if process.poll() is not None else ['SIGINT']
        return dict(process_absent=True, group_absent=True, signals=signals)

    monkeypatch.setattr(campaign_player, 'subprocess', SimpleNamespace(Popen=popen, PIPE=subprocess.PIPE))
    monkeypatch.setattr(campaign_player, 'close_group', close_group)
    availability = lambda pins: dict(schema='player-source-availability/1', session=session, indexed=[], available=[])
    result = run_hosts(tmp_path, profile, route, SimpleNamespace(runtime=runtime, source_availability=availability),
                       dict(player=f"http://127.0.0.1:12345/cap/{'c' * 64}"),
                       SimpleNamespace(is_set=lambda: False, wait=wait),
                       board_bytes=board, lineage=lineage)
    record = json.loads((tmp_path / result['last_actor']['ref']).read_bytes())
    return result, record, runtime, now


def test_run_hosts_opens_successor_after_verified_pre_dispatch_abort(tmp_path, monkeypatch):
    result, record, runtime, _ = report_grace_case(tmp_path, monkeypatch, recover=True)
    assert result['outcome'] == 'completed' and result['actor_count'] == 2
    assert record['actor_id'] == 'actor-2'
    runtime.retire_actor.assert_called_once_with('actor-1')
    predecessor = json.loads((tmp_path / 'actors/actor-1/driver-receipt.json').read_bytes())
    assert predecessor['recovery'] == dict(reason='upstream-stall', successor_index=2)
    opening = (tmp_path / 'actors/actor-2/opening.txt').read_text()
    assert 'actor-1’s pre-dispatch abort' in opening
    assert 'verified working state carries over' in opening
    assert 'sealed its handoff' not in opening


def test_native_exit_allows_in_flight_report_turn_to_finish(tmp_path, monkeypatch):
    result, record, runtime, elapsed = report_grace_case(tmp_path, monkeypatch, finish_limit=2)
    assert elapsed == .8
    assert result['outcome'] == 'completed'
    assert record['settled']['requests'] == 2 and record['cleanup']['signals'] == []
    runtime.stop.assert_not_called()


def test_native_exit_keeps_waiting_between_tool_use_response_player_finish_and_settled(tmp_path, monkeypatch):
    result, record, runtime, elapsed = report_grace_case(tmp_path, monkeypatch, finish_limit=2, settle_gap=True)
    assert elapsed == 1.2
    assert result['outcome'] == 'completed'
    assert record['settled']['requests'] == 2 and record['cleanup']['signals'] == []
    runtime.stop.assert_not_called()


def test_finish_up_arriving_at_normal_completion_is_reported_without_claiming_ack(tmp_path, monkeypatch):
    result, record, _, _ = report_grace_case(tmp_path, monkeypatch, finish_limit=2, publish_at=.8)
    assert result['finish_up']['finish_up_id'] == 'b' * 32
    assert result['outcome'] == 'completed'
    assert record['settled']['control_id'] is None
    assert not (tmp_path / 'actors/actor-1/control.json').exists()


@pytest.mark.parametrize('ack, outcome', [('matched', 'orderly_stop'), ('missing', 'incomplete')])
def test_finish_up_requires_matching_host_ack(tmp_path, monkeypatch, ack, outcome):
    result, _, _, _ = report_grace_case(tmp_path, monkeypatch, finish_limit=2, external=ack)
    assert result['outcome'] == outcome


def test_finish_up_expiring_during_frozen_actor_writes_prevents_host_launch(tmp_path, monkeypatch):
    result, record, runtime, _ = report_grace_case(tmp_path, monkeypatch, finish_limit=.5, expire_at_launch=True)
    assert result['outcome'] == 'incomplete'
    assert record['cleanup']['process_absent']
    assert not (tmp_path / 'actors/actor-1/host-process.json').exists()
    runtime.stop.assert_called_once_with('Finish-up grace expired')


def test_finish_up_expiring_during_control_intent_write_cannot_dispatch(tmp_path, monkeypatch):
    child = Mock()
    now = 0.0
    write = campaign_player.write_new

    def stall(path, value):
        nonlocal now
        write(path, value)
        now = 2.0

    monkeypatch.setattr(campaign_player, 'write_new', stall)
    monkeypatch.setattr(campaign_player, 'time', SimpleNamespace(monotonic=lambda: now))
    request = dict(finish_up_id='b' * 32)
    assert not campaign_player._send_control(child, tmp_path, 'a' * 32, 'actor-1', request, 1.0)
    assert (tmp_path / 'control.json').is_file()
    child.stdin.write.assert_not_called()


@pytest.mark.parametrize(('wedged', 'deadline'), [(False, .5), (True, 10.7)], ids=['idle', 'in-flight-ceiling'])
def test_unplanned_native_exit_has_bounded_report_grace(tmp_path, monkeypatch, wedged, deadline):
    result, record, _, elapsed = report_grace_case(tmp_path, monkeypatch, idle=not wedged, wedged=wedged)
    assert elapsed == deadline
    assert result['finish_up'] is None and result['outcome'] == 'incomplete'
    assert record['cleanup']['signals'] == ['SIGINT']


def test_finish_deadline_pre_empts_in_flight_report_turn(tmp_path, monkeypatch):
    result, record, runtime, elapsed = report_grace_case(tmp_path, monkeypatch, finish_limit=.65)
    assert elapsed == .7
    runtime.stop.assert_any_call('Finish-up grace expired')
    assert result['outcome'] == 'incomplete' and record['cleanup']['signals'] == ['SIGINT']


def test_non_eof_input_fence_allows_cannot_continue_report(tmp_path, monkeypatch):
    result, record, runtime, elapsed = report_grace_case(tmp_path, monkeypatch, fence=True)
    assert elapsed == .8 and runtime.process.poll() is None
    assert result['outcome'] == 'interrupted'  # The report settles while the original fence still stands.
    assert record['settled']['reason'] == 'cannot_continue' and record['cleanup']['signals'] == []
    runtime.stop.assert_not_called()


@pytest.mark.parametrize('header', [dict(START, schema='player-host/15', telemetry_version=15),
                                    dict(START, reflection=None)])
def test_host_events_refuse_retired_headers(tmp_path, header):
    with pytest.raises(ControlError, match='Unsupported'):
        finished(tmp_path, [header])


def test_pre_start_refusal_has_complete_zero_spend(tmp_path):
    result = finished(tmp_path, [dict(type='settled', ok=False, requests=0, player_requests=0,
                                      spent_usd='0', unpriced_requests=0)])
    assert result['accounting_complete'] and result['spend_complete']


@pytest.mark.parametrize('start, response', [
    ({}, {'purpose': 'player'}),
    ({'purpose': 'bogus'}, {'purpose': 'player'}),
    ({'purpose': 'reflection'}, {'purpose': 'reflection'}),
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


def test_host_totals_preserve_exact_reported_and_unknown_costs(tmp_path):
    rows = [START]
    for index, amount in enumerate(('0.1', None, '0.7000000000000000004'), 1):
        key = f'request-{index}'
        rows.extend((dict(type='request-start', request_id=key, purpose='player'), cost(key, amount)))
    terminal = dict(type='settled', requests=3, player_requests=3, ok=True, spent_usd='0.8000000000000000004')
    result = finished(tmp_path, [*rows, terminal])
    assert result['spend_complete'] is False
    assert (result['reported_usd'], result['unreported_attempts']) == ('0.8000000000000000004', 1)
    assert finished(tmp_path, [*rows, dict(terminal, spent_usd='0.8')])['spend_complete'] is False


@pytest.mark.parametrize('status, code, dispatched', [
    (402, 'spend-reserve-reached', False),
    (413, 'body-size', False),
    (502, 'upstream-failed', True),
    (504, 'upstream-stall', True),
])
def test_broker_refusal_counts_the_attempt_and_requires_verified_zero(tmp_path, status, code, dispatched):
    key = 'request-1'
    rows = [START, dict(type='request-start', request_id=key, purpose='player'),
            dict(type='broker-refusal', request_id=key, purpose='player', status=status, code=code),
            dict(cost(key, None if dispatched else '0'), usage_available=False, upstream_dispatched=dispatched,
                 cost_source=None if dispatched else 'pre-dispatch-refusal'),
            dict(type='settled', ok=False, requests=1, player_requests=1, spent_usd='0')]
    result = finished(tmp_path, rows)
    assert result['observed_attempts'] == 1
    assert result['reported_usd'] == '0'
    assert result['usage_available_attempts'] == 0
    assert result['missing_usage_attempts'] == result['unreported_attempts'] == int(dispatched)
    assert result['accounting_complete'] == result['spend_complete'] == (not dispatched)
    if not dispatched:
        rows[-2]['upstream_dispatched'] = True
        result = finished(tmp_path, rows)
        assert result['unreported_attempts'] == 1 and result['accounting_complete'] is False


@pytest.mark.parametrize('verified', [True, False])
def test_upstream_stall_allows_in_lease_recovery_only_with_verified_zero(tmp_path, verified):
    request = 'request-1'
    rows = [
        START, dict(type='request-start', request_id=request, purpose='player'),
        dict(type='broker-refusal', request_id=request, purpose='player', status=504, code='upstream-stall'),
        dict(cost(request, '0' if verified else None), usage_available=False, upstream_dispatched=not verified,
             cost_source='pre-dispatch-refusal' if verified else None),
        dict(type='settled', ok=False, reason='upstream-stall', requests=1, player_requests=1, spent_usd='0'),
    ]
    path = tmp_path / 'host.jsonl'
    path.write_text(''.join(json.dumps(event) + '\n' for event in rows))
    events = HostEvents(path)
    try:
        record = events.finish()
        assert record['unreported_attempts'] == int(not verified)
        assert record['spend_complete'] is verified
        assert _pre_dispatch(events, record) is verified
    finally:
        events.close()


def published(number,*,repository='d'*40,**change):
    """A published version as the exporter writes it, with one plainly active, unbound fact per version number."""
    def fact(n):
        return dict(id=f'fact-{n}',statement_kind='observation',tags=[],text=f'Claim {n}.',
            scope=dict(game='example'),branch_relation=None,lifecycle_state='active',needs_review=False,stale_citations=[],
            unverified_branch=False,links=[],backlinks=[],shadowed_by=[],contradicted_by=[],
            cited_by_articles=[],citation_source_ids=[f"{'b'*32}-{n}"],seen=dict(session='s01',actor='actor-1',step=n,order=[1,1,n]))
    return dict(schema='delivered-knowledge/7',version=f'v{number}',commit=f'{number:040x}',repository_id=repository,
        coverage=dict(schema='curator-coverage/2',session='s01',actor='actor-1',last_step=number),frame_clocks={},articles=[],
        archive={'records': []},facts=[fact(n) for n in range(1,number+1)],history=dict(replaced={},ended=[],retracted=[],retirement_evidence_candidates={}),**change)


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
    value = dict(schema='curator-covered-prefix/2',session='b'*32,actor_id='actor-1',
                 operation_id='c'*32,version='v2',restored=False)
    return dict(value,**changes)


def coverage_entry(prefix):
    return dict(schema='coverage-update-entry/1', **{key: prefix[key] for key in (
        'session','actor_id','operation_id','version','restored')})


def updates(target):
    return [json.loads(line) for line in (target/UPDATES_FILE).read_text().splitlines()]


def test_coverage_is_listed_with_adoption_and_restore_is_seeded_for_successors(tmp_path,capsys):
    live,application,actor,leave,_=live_case(tmp_path,published(1))
    live.begin(actor)
    prefix=covered_prefix()
    leave(prefix,COVERED_PREFIX_FILE)
    live.poll(application)
    live.poll(application)
    assert not (actor/UPDATES_FILE).exists()
    assert capsys.readouterr().err.count('must name an adopted publication')==1

    leave(published(2))
    replacements = []
    replace = live._replace_listing

    def capture(listing):
        replace(listing)
        replacements.append(updates(actor))
        assert live.number == 1 and live.current_coverage is None

    with patch.object(live,'_replace_listing',side_effect=capture):
        live.poll(application)
        live.poll(application)
    knowledge,coverage=updates(actor)
    assert replacements==[[knowledge,coverage]]
    assert (knowledge['schema'],knowledge['version'])==('knowledge-update-entry/1','v2')
    assert coverage==coverage_entry(prefix)
    assert live.current_coverage==live.actor_coverage==coverage

    live.end()
    successor=tmp_path/'successor';successor.mkdir()
    assert json.loads(live.begin(successor))['version']=='v2'
    live.poll(application)
    assert updates(successor)==[coverage]  # unchanged source bytes, a new actor list

    restore=covered_prefix(restored=True,actor_id=None,operation_id=None,version=None)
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
    covered_prefix(session='B'*32), covered_prefix(actor='actor-1'), covered_prefix(schema='curator-covered-prefix/1'),
    covered_prefix(actor_id='001'),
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
    leave(covered_prefix(version='v4'),COVERED_PREFIX_FILE)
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
    assert live.current_coverage is None and live.actor_coverage is None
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


@pytest.mark.parametrize('kind',['knowledge','coverage','paired'])
def test_a_stalled_list_replace_does_not_block_end_or_begin(tmp_path,kind):
    """R-REGRESSION (B1): `LiveKnowledge` performs `os.replace` outside `self.lock` so a stalled
    filesystem rename cannot block `end()` or `begin()` on the driver thread, and once the rename finishes
    after the actor ended it restores the old actor's list to its prior bytes rather than leaving an
    unadopted version listed."""
    import os
    live,application,actor,leave,listed=live_case(tmp_path,published(2))
    (actor/'knowledge-updates.jsonl').write_bytes(b'')
    live.begin(actor)
    if kind!='coverage':
        leave(published(3))
    if kind!='knowledge':
        leave(covered_prefix(version='v3' if kind=='paired' else 'v2'),COVERED_PREFIX_FILE)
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


@pytest.mark.parametrize('acknowledged', [False, True], ids=['unacknowledged-quit', 'lost-observation'])
def test_quit_input_cut_off_by_game_exit_is_the_sole_unsettled_tail(tmp_path, acknowledged):
    """The real runtime and channel: the game exits while handling the Quit, before its next receipt."""
    import socket

    from harness.computer.channel import NativeChannel
    from harness.computer.protocol import encode_packet
    from harness.computer.runtime import ComputerRuntime
    from tests.test_computer_channel import native_receipt, receive_packet
    from tools.campaign_player import settled_tail
    from tools.campaign_resume import verify_terminal_input_in_store as terminal_input

    session = 'a' * 32
    left, right = socket.socketpair()
    right.settimeout(2)
    channel = NativeChannel(left, session, 123)
    runtime = ComputerRuntime(tmp_path, session, channel, SimpleNamespace(pid=123, poll=lambda: None))
    results = []
    worker = None
    try:
        right.sendall(encode_packet('state', dict(schema='computer-target/2', session=session, pid=123, window_id=1,
            paused=False, takeover_generation=0, latest_frame=None, error='')))
        end = time.monotonic() + 2
        while channel.target() is None and time.monotonic() < end:
            time.sleep(.001)
        actor = runtime.add_actor()['actor_id']
        worker = threading.Thread(target=lambda: results.append(
            runtime.input(actor, [dict(type='key', key='y', modifiers=[])])))
        worker.start()
        header, _ = receive_packet(right)
        assert header['value']['kind'] == 'input'
        if acknowledged:
            right.sendall(encode_packet('receipt', native_receipt(header['value']['id'])))
            header, _ = receive_packet(right)
            assert header['value']['kind'] == 'observe'
        right.close()
        worker.join(5)
        operation = results[0][0]
        # Delivery and observation stay separate facts: a delivered Quit is not undone by the lost frame.
        if acknowledged:
            assert (operation['kind'], operation['status']) == ('input', 'completed')
            assert operation['delivery'] == dict(actions=1, delivered=1, remaining='none', reason=None)
            assert operation['observation'] == dict(status='unresolved', reason=NATIVE_EOF_REASON)
        else:
            assert (operation['kind'], operation['status'], operation['reason']) == ('input', 'unknown', NATIVE_EOF_REASON)
            assert operation['delivery'] == dict(actions=1, delivered=0, remaining='unresolved', reason=NATIVE_EOF_REASON)
        assert channel.stop_origin()['reason'] == NATIVE_EOF_REASON
        # Only a verified normal exit excuses the EOF fence; nothing replays the input.
        assert finish_interruption(channel, native_exit_zero=lambda: True) is None
        assert finish_interruption(channel, native_exit_zero=lambda: False) is not None
        tail, settled = settled_tail(runtime.store), runtime.store.settled_through()
        assert tail == dict(actor_id=actor, op_seq=operation['seq'], operation=operation['operation_id'])
        assert settled == operation['seq'] - 1
    finally:
        right.close()
        if worker is not None:
            worker.join(5)
        seal = runtime.close()
    assert seal['settled_through'] == settled
    driver = dict(session=session, operation_tail=tail, last_actor=dict(actor_id=actor))
    assert terminal_input(tmp_path, driver, settled) == dict(
        tail, request_kind='observe' if acknowledged else 'input', action_index=None if acknowledged else 0,
        native_exit_zero=True)
    assert terminal_input(tmp_path, dict(driver, last_actor=dict(actor_id='actor-2')), settled) is None


def test_spoofed_native_eof_reason_string_cannot_impersonate_real_channel_eof():
    import socket
    from harness.computer.channel import NATIVE_EOF_REASON, NativeChannel
    from tools.campaign_player import finish_interruption
    left, right = socket.socketpair()
    channel = NativeChannel(left, 'a' * 32, 123)
    try:
        channel.stop(NATIVE_EOF_REASON)
        assert channel.stop_origin()['reason'] == NATIVE_EOF_REASON
        assert channel.stopped_by_native_eof is False
        assert finish_interruption(channel, native_exit_zero=lambda: True) is not None
    finally:
        channel.close()
        right.close()


def test_selected_board_walks_update_cut_and_handoff_commits_with_empty_items(tmp_path):
    from tools.campaign_player import _final_board, _selected_board
    from tools.player_working_state import working_state_sha256

    directory = tmp_path / 'working-state-commits'
    directory.mkdir()
    session, actor = 'a' * 32, 'actor-1'
    initial = empty_working_state()
    final = None
    parent = None
    events = []
    for revision, cause in enumerate(('update_plan', 'cut', 'handoff'), start=1):
        final = dict(initial, revision=revision, cut_count=int(revision >= 2), situation='Resume from here')
        payload = dict(session=session, actor=actor, ordinal=revision, parent_sha256=parent, cause=cause,
                       request_id=f'request-{revision}' if cause != 'cut' else None,
                       tool_call_id=f'call-{revision}' if cause != 'cut' else None,
                       state_sha256=working_state_sha256(final), state=final)
        raw = json.dumps(payload, separators=(',', ':')).encode()
        (directory / f'v{revision}.json').write_bytes(raw)
        parent = hashlib.sha256(raw).hexdigest()
        tip = dict(ordinal=revision, commit_sha256=parent, state_sha256=payload['state_sha256'])
        events.append(dict(actor_id=actor, cause=cause, request_id=payload['request_id'],
                           tool_call_id=payload['tool_call_id'], **tip))
    selected = SimpleNamespace(commits=events, settled={'board_tip': tip})
    initial_bytes = serialize_working_state(initial)
    final_bytes = serialize_working_state(final)
    assert _selected_board(tmp_path, {'session': session}, actor, selected, initial_bytes, None) == (final_bytes, tip)
    (tmp_path / 'working-state-final.json').write_bytes(final_bytes)
    _, state = _final_board(tmp_path, {'working_state_sha256': tip['state_sha256']})
    assert state['items'] == [] and state['situation'] == 'Resume from here'
    with pytest.raises(ControlError, match='terminal digest'):
        _final_board(tmp_path, {'working_state_sha256': '0' * 64})

    events[1]['cause'] = 'update_plan'
    with pytest.raises(ValueError, match='differs from the host event'):
        _selected_board(tmp_path, {'session': session}, actor, selected, initial_bytes, None)
