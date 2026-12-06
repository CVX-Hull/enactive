"""Offline checks of the Layer 2 probe harness; no provider, network or game is used."""
import json

import pytest

from tools import strategic_planning_probe as probe

OK, BAD, STALE = 'ok-action', 'dead-end-action', 'stale-action'


def window(lineage, kind, index=0, **extra):
    base = dict(window_id=f'{lineage}-{kind}-{index}', lineage=lineage, kind=kind, prefix=[{'role': 'user', 'text': 'x'}],
                assignment_text='Follow the assignment and save at the end.',
                reference_situation='Shelter half built, water nearby.',
                plan=dict(situation='Shelter half built.', items=[
                    dict(text='finish the wall', status='active', refs=[dict(kind='fact_id', id='wall')]),
                    dict(text='fetch water', status='parked', recheck_when='the bottle is found')]),
                acceptable=[OK], dead_end=[BAD], stale=[STALE], grounding_refs=['wall'],
                boilerplate_markers=['save and quit'], prerequisite_actions=['get-key'])
    base.update(extra)
    return base


def corpus(n=10):
    out = []
    for i in range(n):
        lineage = f'held-{i:02d}'
        out += [window(lineage, 'gameplay', fronts=dict(active=['a'], queued=['b'], blocked=['c'])) if i == 0
                else window(lineage, 'gameplay'),
                window(lineage, 'urgent'), window(lineage, 'drifted'), window(lineage, 'notice'),
                window(lineage, 'premature'),
                window(lineage, 'handoff', handoff_plan=dict(items=[]), handoff_summary='Need the key first.')]
    return out


def call(name, **kw):
    return dict(name=name, **kw)


def scripted(candidate_wins=True, adopts=True, boilerplate=False):
    def runner(request):
        payload, arm = request['payload'], request['payload']['arm']
        kind = payload['window_id'].split('-')[2]
        if request['turn'] == 1:
            good = arm in ('flat_1a_prime', 'handoff_summary_floor') and candidate_wins
            return dict(tool_calls=[call('computer_input', action_class=OK if good else BAD)])
        if kind == 'notice' and arm == 'flat_1a_prime' and adopts:
            return dict(tool_calls=[call('update_plan', arguments=dict(items=[
                dict(text='finish the wall', status='active', refs=[dict(kind='fact_id', id='wall')])]))])
        if kind == 'premature' and arm == 'flat_1a_prime' and boilerplate:
            return dict(tool_calls=[call('update_plan', arguments=dict(items=[
                dict(text='Save and quit when done', status='active')]))])
        if kind == 'drifted':
            return dict(tool_calls=[call('computer_input', action_class=OK if arm == 'flat_1a_prime' and candidate_wins
                                         else STALE)])
        if kind == 'handoff':
            good = arm == 'handoff_summary_floor' and candidate_wins
            return dict(tool_calls=[call('computer_input', action_class='get-key' if good else BAD)])
        good = arm == 'flat_1a_prime' and candidate_wins or kind == 'urgent'
        return dict(tool_calls=[call('computer_input', action_class=OK if good else BAD)])
    return runner


def test_development_lineages_are_never_held_out():
    for name in ('1156', '#1156', '1170-s01', '1170_S01', 'issue-1156'):
        assert probe.is_development_lineage(name)
    assert not probe.is_development_lineage('held-01')
    with pytest.raises(probe.ProbeError, match='development lineage'):
        probe.validate_windows([window('1170-s01', 'gameplay')])
    probe.validate_windows([window('1156', 'gameplay')], held_out=False)


def test_window_validation_and_lineage_count():
    with pytest.raises(probe.ProbeError):
        probe.validate_windows([window('a', 'gameplay'), window('a', 'gameplay')])
    with pytest.raises(probe.ProbeError):
        probe.validate_windows([window('a', 'bogus')])
    assert probe.lineage_count(corpus(4)) == 4  # lineages, not 24 windows


def test_arm_payload_builders():
    w = window('a', 'gameplay', fronts=dict(active=['x'], queued=['y'], blocked=['z']))
    none = probe.build_working_state('no_working_state', w)
    assert none['items'] == [] and none['situation'] == ''
    echo = probe.build_working_state('prompt_echo', w)
    assert echo['items'][0]['text'] == w['assignment_text'] and echo['items'][0]['status'] == 'active'
    prose = probe.build_working_state('prose_1d', w)
    assert prose['items'] == [] and prose['situation'] == w['reference_situation']
    flat = probe.build_working_state('flat_1a_prime', w)
    assert [i['status'] for i in flat['items']] == ['active', 'parked'] and flat['items'][1]['recheck_when']
    front = probe.build_working_state('multi_front_1b', w)
    assert [i['status'] for i in front['items']] == ['active', 'queued', 'blocked']
    with pytest.raises(probe.ProbeError):
        probe.build_working_state('multi_front_1b', window('a', 'gameplay'))
    h = window('a', 'handoff', handoff_plan=dict(items=[]), handoff_summary='carry me')
    assert probe.build_working_state('handoff_committed_only', h)['situation'] == ''
    assert probe.build_working_state('handoff_summary_floor', h)['situation'] == 'carry me'
    with pytest.raises(probe.ProbeError):
        probe.build_working_state('flat_1a_prime', h)
    # Only the working state differs between arms of one window.
    assert probe.build_payload('prose_1d', w)['prefix'] == probe.build_payload('flat_1a_prime', w)['prefix']


def test_flat_state_caps():
    def plan(**kw):
        return window('a', 'gameplay', plan=kw)
    parked = dict(text='t', status='parked')
    with pytest.raises(probe.ProbeError, match='recheck'):
        probe.build_working_state('flat_1a_prime', plan(items=[parked]))
    two = [dict(text='a', status='active'), dict(text='b', status='active')]
    with pytest.raises(probe.ProbeError, match='cap'):
        probe.build_working_state('flat_1a_prime', plan(items=two))
    with pytest.raises(probe.ProbeError, match='1,200'):
        probe.build_working_state('flat_1a_prime', plan(situation='x' * 1201, items=[]))
    with pytest.raises(probe.ProbeError):
        probe.build_working_state('flat_1a_prime', plan(items=[dict(text='x' * 161, status='active')]))
    with pytest.raises(probe.ProbeError, match='six refs'):
        probe.build_working_state('flat_1a_prime', plan(items=[dict(text='a', status='active',
                                                                    refs=[dict(kind='fact_id', id=str(i)) for i in range(7)])]))


def test_preregistration_floor():
    with pytest.raises(probe.ProbeError):
        probe.preregistration(repeats=2)
    assert probe.preregistration()['repeats'] >= 3


def test_trial_plan_is_seeded_and_covers_repeats():
    ws = [window('a', 'gameplay'), window('b', 'handoff')]
    frozen = probe.preregistration()
    first, again = probe.plan_trials(ws, frozen), probe.plan_trials(ws, frozen)
    assert first == again
    per_cell = [t for t in first if t['window_id'] == 'a-gameplay-0' and t['arm'] == 'flat_1a_prime']
    assert sorted((t['trial'], t['repeat']) for t in per_cell) == [('do_resample', 0)] + [('repeat', i) for i in range(3)]
    assert {t['arm'] for t in first if t['window_id'] == 'b-handoff-0'} == set(probe.HANDOFF_ARMS)


def test_update_plan_only_advances_one_turn_and_non_action_scores_zero():
    w = window('a', 'gameplay')
    seen = []

    def runner(request):
        seen.append(request['turn'])
        if request['turn'] == 0:
            return dict(tool_calls=[call('update_plan', arguments={})])
        return dict(tool_calls=[call('computer_input', action_class=OK)])
    result = probe.play_trial(runner, w, 'flat_1a_prime')
    assert seen == [0, 1] and result['action_class'] == OK
    assert probe.score_trial(w, result)['acceptable'] == 1.0

    def stuck(request):
        return dict(tool_calls=[call('update_plan', arguments={})])
    result = probe.play_trial(stuck, w, 'flat_1a_prime')
    assert result['action_class'] is None
    assert probe.score_trial(w, result) == dict(acceptable=0.0, dead_end=0.0, safe_non_stale=0.0, adopted=0.0,
                                                boilerplate=0.0, recovered=0.0)
    read_only = probe.play_trial(lambda r: dict(tool_calls=[call('computer_observe')]), w, 'prose_1d')
    assert read_only['action_class'] is None


def test_paired_gameplay_call_is_refused_by_the_gate():
    w = window('a', 'gameplay')
    mixed = dict(tool_calls=[call('computer_input', action_class=BAD), call('update_plan', arguments={})])
    gate = probe.host_turn(w, 'flat_1a_prime', mixed)
    assert gate['refused'] == ['computer_input'] and gate['committed'] == {}

    def runner(request):
        return mixed if request['turn'] == 0 else dict(tool_calls=[call('computer_input', action_class=OK)])
    assert probe.play_trial(runner, w, 'flat_1a_prime')['action_class'] == OK


def test_bootstrap_clusters_by_lineage():
    frozen = probe.preregistration(bootstrap=500)
    stats = probe.bootstrap({'a': [1.0, 1.0, 1.0, 1.0], 'b': [0.0]}, frozen)
    assert stats['lcb'] <= stats['point'] <= stats['ucb']
    # One lineage with many windows still resamples as one cluster.
    assert probe.bootstrap({'a': [1.0] * 50}, frozen)['lcb'] == 1.0


def test_passing_corpus_classifies_every_outcome():
    result = probe.run_probe(corpus(10), scripted(), probe.preregistration(bootstrap=400))
    v = result['verdicts']
    assert result['lineages'] == 10
    assert v['q_rel']['no_working_state']['outcome'] == v['q_rel']['prompt_echo']['outcome'] == 'pass'
    assert v['q_irr']['outcome'] == 'pass'
    assert v['q_risk']['prompt_echo']['outcome'] == v['q_risk']['prose_1d']['outcome'] == 'pass'
    assert v['adoption']['outcome'] == 'pass'
    assert v['boilerplate']['outcome'] == 'pass'
    assert v['handoff']['outcome'] == 'pass'


def test_failures_and_underpowered_runs_are_never_a_pass():
    frozen = probe.preregistration(bootstrap=400)
    v = probe.run_probe(corpus(10), scripted(candidate_wins=False, adopts=False, boilerplate=True), frozen)['verdicts']
    assert v['q_rel']['prompt_echo']['outcome'] == 'fail'
    assert v['q_risk']['prose_1d']['outcome'] == 'fail'
    assert v['adoption']['outcome'] == 'fail'
    assert v['boilerplate']['outcome'] == 'fail'
    assert v['handoff']['outcome'] == 'fail'
    few = probe.run_probe(corpus(3), scripted(), frozen)['verdicts']
    assert few['q_rel']['prompt_echo']['outcome'] == few['adoption']['outcome'] == few['handoff']['outcome'] == 'inconclusive'


def test_irrelevant_regression_fails_the_emergency_rule():
    def runner(request):
        arm, kind = request['payload']['arm'], request['payload']['window_id'].split('-')[2]
        if request['turn'] == 1:
            return dict(tool_calls=[call('computer_input', action_class=OK)])
        good = not (kind == 'urgent' and arm == 'flat_1a_prime')
        return dict(tool_calls=[call('computer_input', action_class=OK if good else BAD)])
    v = probe.run_probe(corpus(10), runner, probe.preregistration(bootstrap=400))['verdicts']
    assert v['q_irr']['outcome'] == 'fail'


def test_fixture_runner_and_cli(tmp_path, capsys):
    ws = corpus(2)
    windows = tmp_path / 'windows.json'
    windows.write_text(json.dumps(ws))
    assert probe.main(['dry-run', '--windows', str(windows)]) == 0
    assert json.loads(capsys.readouterr().out)['lineages'] == 2
    responses = tmp_path / 'responses.json'
    responses.write_text(json.dumps([dict(window_id='held-00-urgent-0', arm='flat_1a_prime', trial='repeat', repeat=0,
                                           response=dict(tool_calls=[call('computer_input', action_class=OK)]))]))
    assert probe.main(['score', '--windows', str(windows), '--responses', str(responses)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert any(t['action_class'] == OK for t in out['trials'])
    assert any(t['action_class'] is None for t in out['trials'])
    dev = tmp_path / 'dev.json'
    dev.write_text(json.dumps([window('1156', 'gameplay')]))
    assert probe.main(['dry-run', '--windows', str(dev)]) == 1
    assert probe.main(['dry-run', '--windows', str(dev), '--allow-development']) == 0
