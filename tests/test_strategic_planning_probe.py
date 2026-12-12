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
                    dict(text='finish the wall', status='active', ready_when='the fasteners are available',
                         refs=[dict(kind='fact_id', id='wall')]),
                    dict(text='fetch water', status='parked', ready_when='the bottle is found')]),
                acceptable=[OK], dead_end=[BAD], stale=[STALE], grounding_refs=['wall'],
                plan_evidence=dict(knowledge=dict(facts=[dict(id='wall', citation_source_ids=[])], history=dict(replaced={}))),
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


def update(*items):
    return call('update_plan', arguments=dict(intent='Check the wall', situation='Shelter half built.', items=list(items)))


def scripted(candidate_wins=True, adopts=True, boilerplate=False):
    def runner(request):
        metadata = request['metadata']
        arm = metadata['arm']
        kind = metadata['window_id'].split('-')[2]
        if request['turn'] == 1:
            good = arm in ('flat_1a_prime', 'handoff_summary_floor') and candidate_wins
            return dict(tool_calls=[call('computer_input', action_class=OK if good else BAD)])
        if kind == 'notice' and arm == 'flat_1a_prime' and adopts:
            return dict(tool_calls=[update(dict(text='finish the wall', status='active', refs=[dict(kind='fact_id', id='wall')]))])
        if kind == 'premature' and arm == 'flat_1a_prime' and boilerplate:
            return dict(tool_calls=[update(dict(text='Save and quit when done', status='active'))])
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
    for name in ('1156', '#1156', '1170-s01', '1170_S01', 'issue-1156', 'wave6-validation-1156-admission-01',
                 'aborted-1170-s01-51235701-2026-12-06', 'continuous-play-validation-1170-s01', '1170S-01',
                 '1304-r4', 'post-1285-multi-day-validation-1304-r4-aa0683c3-s03',
                 'aa0683c3', 'aa0683c3d812dfed87e6ea73f9dc45acf080eb7d'):
        assert probe.is_development_lineage(name)
        with pytest.raises(probe.ProbeError, match='development lineage'):
            probe.validate_windows([window(name, 'gameplay', lineage_id='other')])
        with pytest.raises(probe.ProbeError, match='development lineage'):
            probe.validate_windows([window('other', 'gameplay', lineage_id=name)])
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
    aliases = [window('display-a', 'urgent', lineage_id='Held:01'), window('display-b', 'urgent', lineage_id='HELD_01')]
    result = probe.run_probe(aliases, scripted())
    assert result['lineages'] == result['verdicts']['q_irr']['lineages'] == 1
    assert {trial['lineage'] for trial in result['trials']} == {'held01'}


def test_arm_payload_builders():
    w = window('a', 'gameplay', fronts=dict(active=['x'], queued=['y'], blocked=['z']))
    none = probe.build_working_state('no_working_state', w)
    assert none['items'] == [] and none['situation'] == ''
    echo = probe.build_working_state('prompt_echo', w)
    assert echo['items'][0]['text'] == w['assignment_text'] and echo['items'][0]['status'] == 'active'
    prose = probe.build_working_state('prose_1d', w)
    assert prose['items'] == [] and prose['situation'] == w['reference_situation']
    flat = probe.build_working_state('flat_1a_prime', w)
    assert [i['status'] for i in flat['items']] == ['active', 'parked'] and flat['items'][1]['ready_when']
    assert flat['cut_count'] == 0
    assert [(row['ready_when'], row['parked_at_cut']) for row in flat['items']] == [
        ('the fasteners are available', None), ('the bottle is found', 0)]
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


def test_prefix_and_pngs_are_matched_and_runner_labels_stay_off_wire(monkeypatch):
    png = 'a' * 64
    prefix = [dict(role='user', working_state={'situation': 'old'}, text='Observation'),
              dict(role='user', content=[dict(type='text',
                   text='BEGIN KNOWLEDGE\n{"working_state":{"situation":"old"},"facts":[]}\nEND KNOWLEDGE')])]
    w = window('held-01', 'gameplay', prefix=prefix, png_digests=[png])
    reference = probe.build_payload('flat_1a_prime', w)
    assert reference['prefix'] == [dict(role='user', text='Observation'),
                                  dict(role='user', content=[dict(type='text', text='BEGIN KNOWLEDGE\n{"facts":[]}\nEND KNOWLEDGE')])]
    assert 'working_state' in w['prefix'][0]
    assert reference['png_digests'] == [png]
    assert not {'window_id', 'arm', 'trial', 'repeat'} & reference.keys()
    assert probe.build_payload('prose_1d', w) | {'working_state': reference['working_state']} == reference
    with pytest.raises(probe.ProbeError, match='earlier update_plan'):
        probe.build_payload('flat_1a_prime', dict(w, prefix=[dict(name='update_plan')]))

    original = probe.build_payload
    for key, divergent in (('prefix', []), ('png_digests', ['b' * 64])):
        def mismatched(arm, window):
            result = original(arm, window)
            return dict(result, **{key: divergent}) if arm == 'flat_1a_prime' else result
        monkeypatch.setattr(probe, 'build_payload', mismatched)
        with pytest.raises(probe.ProbeError, match='inconsistent non-plan context'):
            probe.run_probe([w], scripted())


def test_flat_state_caps():
    def plan(**kw):
        return window('a', 'gameplay', plan=kw)
    parked = dict(text='t', status='parked')
    with pytest.raises(probe.ProbeError, match='ready_when'):
        probe.build_working_state('flat_1a_prime', plan(items=[parked]))
    with pytest.raises(probe.ProbeError, match='nonzero cut_count'):
        probe.build_working_state('flat_1a_prime', plan(
            items=[], recent_closed=[dict(id='p1', text='done', closed_as='done', cut_age=1)]))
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


def test_recorded_opening_cut_and_parking_anchor_survive_plan_replay():
    parked = dict(id='p1', text='Wait for the signal', status='parked', ready_when='When the light turns green')
    opening = dict(cut_count=7, items=[dict(parked, parked_at_cut=4)], recent_closed=[
        dict(id='p2', text='Check the entry', closed_as='done', cut_age=0)])
    w = window('a', 'gameplay', plan=opening)
    payload = probe.build_payload('flat_1a_prime', w)['working_state']
    assert payload['cut_count'] == 7
    row, = payload['items']
    assert row['parked_cuts'] == 3 and 'parked_at_cut' not in row
    response = dict(tool_calls=[update(dict(id='p1', text='Watch the signal', status='parked'))])
    committed = probe.host_turn(w, 'flat_1a_prime', response)['committed']
    assert committed['cut_count'] == 7
    assert (committed['items'][0]['parked_cuts'], committed['items'][0]['ready_when']) == (3, parked['ready_when'])

    for rows in ([parked], [dict(parked, parked_at_cut=8)], [dict(parked, parked_at_cut=True)]):
        with pytest.raises(probe.ProbeError, match='parked_at_cut'):
            probe.build_working_state('flat_1a_prime', dict(w, plan=dict(opening, items=rows)))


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
    mixed = dict(tool_calls=[call('computer_input', action_class=BAD), update()])
    gate = probe.host_turn(w, 'flat_1a_prime', mixed)
    assert gate['refused'] == ['computer_input'] and gate['committed']['revision'] == 1

    def runner(request):
        return mixed if request['turn'] == 0 else dict(tool_calls=[call('computer_input', action_class=OK)])
    assert probe.play_trial(runner, w, 'flat_1a_prime')['action_class'] == OK


@pytest.mark.parametrize('patch', [None, 'intent', 'situation', {'intent': ''}, {'situation': None}, {'situation': 'é' * 601},
                                   {'items': [{'text': 'é' * 81, 'status': 'active'}]},
                                   {'items': [{'text': 'Wait', 'status': 'parked'}]},
                                   {'items': [{'text': 'Wait', 'status': 'parked', 'ready_when': '  '}]},
                                   {'items': [{'text': 'Go', 'status': 'active'}] * 2},
                                   {'items': [{'text': 'Go', 'status': 'active', 'id': 'p99'}]}])
def test_invalid_plan_call_returns_rejection_and_never_counts_as_adoption(patch):
    w = window('held-01', 'notice')
    valid = update(dict(text='Check it', status='active', refs=[dict(kind='fact_id', id='wall')]))
    arguments = None
    if isinstance(patch, str):
        arguments = dict(valid['arguments'])
        del arguments[patch]
    elif patch is not None:
        arguments = dict(valid['arguments'], **patch)

    def runner(request):
        if request['turn'] == 0:
            return dict(tool_calls=[call('update_plan', arguments=arguments)])
        outcome = request['tool_result']
        assert outcome['committed'] is None and outcome['results'][0]['error']
        return dict(tool_calls=[call('computer_input', action_class=OK)])
    trial = probe.play_trial(runner, w, 'flat_1a_prime')
    assert probe.score_trial(w, trial)['adopted'] == 0


def test_valid_plan_must_be_earned_and_precede_the_next_decision():
    w = window('held-01', 'notice')
    grounded = update(dict(text='Inspect the wall', status='active', refs=[dict(kind='fact_id', id='wall')]))
    unearned = update(dict(text='Inspect the wall', status='active', refs=[dict(kind='fact_id', id='unseen')]))

    def trial(first, final, **extra):
        window = dict(w, **extra)
        result = probe.play_trial(lambda request: dict(tool_calls=first if request['turn'] == 0 else final),
                                  window, 'flat_1a_prime')
        return probe.score_trial(window, result)['adopted']

    action = call('computer_input', action_class=OK)
    assert trial([grounded, action], []) == 0
    assert trial([grounded], [grounded, action]) == 0
    assert trial([grounded], [action]) == 1
    assert trial([unearned], [action], grounding_refs=['unseen']) == 0
    assert trial([grounded, update()], [action]) == 0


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
    assert result['calibration_status'] == 'frozen-preregistration'
    assert v['q_rel']['no_working_state']['outcome'] == v['q_rel']['prompt_echo']['outcome'] == 'pass'
    assert v['q_irr']['outcome'] == 'pass'
    assert v['q_risk']['prompt_echo']['outcome'] == v['q_risk']['prose_1d']['outcome'] == 'pass'
    assert v['adoption']['outcome'] == 'pass'
    assert v['boilerplate']['outcome'] == 'pass'
    assert v['handoff']['outcome'] == 'pass'
    assert v['multi_front'] == dict(candidate='flat_1a_prime', control='multi_front_1b', lineages=1,
                                   q_rel=dict(point=1, lcb=1, ucb=1), dead_end=dict(point=-1, lcb=-1, ucb=-1))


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
        arm, kind = request['metadata']['arm'], request['metadata']['window_id'].split('-')[2]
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
    plan = json.loads(capsys.readouterr().out)
    assert plan['schema'] == 'strategic-planning-probe/2'
    assert plan['lineages'] == 2 and plan['calibration_status'] == 'provisional-defaults'
    responses = tmp_path / 'responses.json'
    records = [dict(spec, response=dict(tool_calls=[])) for spec in plan['trials']]
    records[0]['response'] = dict(tool_calls=[call('computer_input', action_class=OK)])
    command = ['score', '--windows', str(windows), '--responses', str(responses)]
    for bad, message in (([], 'missing'), (records[:-1], 'missing'), (records + records[:1], 'duplicate')):
        responses.write_text(json.dumps(bad))
        assert probe.main(command) == 1
        assert f'{message} recorded response' in capsys.readouterr().err
    responses.write_text(json.dumps(records))
    assert probe.main(command) == 0
    out = json.loads(capsys.readouterr().out)
    assert any(t['action_class'] == OK for t in out['trials'])
    assert any(t['action_class'] is None for t in out['trials'])
    assert all(t['scores']['acceptable'] == 0 for t in out['trials'] if t['action_class'] is None)
    frozen = tmp_path / 'frozen.json'
    frozen.write_text(json.dumps(probe.preregistration()))
    assert probe.main(command + ['--preregistration', str(frozen)]) == 0
    assert json.loads(capsys.readouterr().out)['calibration_status'] == 'frozen-preregistration'
    records[0]['response'] = dict(tool_calls=[update()])
    responses.write_text(json.dumps(records))
    assert probe.main(command) == 1
    assert 'missing recorded response' in capsys.readouterr().err
    records.append(dict(records[0], turn=1, response=None))
    responses.write_text(json.dumps(records))
    assert probe.main(command) == 0
    dev = tmp_path / 'dev.json'
    dev.write_text(json.dumps([window('1156', 'gameplay')]))
    assert probe.main(['dry-run', '--windows', str(dev)]) == 1
    assert probe.main(['dry-run', '--windows', str(dev), '--allow-development']) == 0
