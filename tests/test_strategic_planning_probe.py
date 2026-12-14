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


def tactical_key(key, *modifiers):
    return dict(type='key', key=key, modifiers=list(modifiers))


def tactical_call(name, **arguments):
    return dict(name=name, arguments=dict(intent='Choose the next fixture action', **arguments))


def tactical_input(*keys):
    return tactical_call('computer_input', actions=[tactical_key(key) for key in keys])


def matcher(*fragments, yes, no, reject=r'\bnever\b'):
    return dict(alternatives=[list(fragments)], reject=[reject], yes=[yes], no=list(no))


def opening_rubric():
    def anchor(fact, rule, **details):
        return dict(kind='tactic' if details else 'value',
                    fact=matcher(fact, yes=fact, no=['A different fact']),
                    rule=matcher(rule, yes=rule, no=['A different choice']), **details)

    return dict(field='situation', aim=matcher('repair the lift', yes='repair the lift', no=['check the list']),
                anchors=[anchor('blue badge', 'open the upper gate'),
                         anchor('loud fan', 'use the side path',
                                cost=matcher('costs one charge', yes='costs one charge', no=['costs nothing']),
                                failure=matcher('if the panel dims', yes='if the panel dims', no=['if it is fine']),
                                alternative=matcher('take the stairs', yes='take the stairs', no=['look around']))])


def tactical_scenario(ident='grid', family='ambiguous', **updates):
    from tools.player_working_state import empty_working_state

    return dict(scenario_id=ident, family=family, profile='authentic',
                provenance=dict(kind='synthetic', references=[], trace_facts=[],
                                invented=['All geometry and readings are authored for this fixture.']),
                working_state=empty_working_state(),
                knowledge=json.loads((probe.ROOT / 'tests/fixtures/empty-delivered-knowledge.json').read_text()),
                binding='Arrow keys move. The inventory menu has one disposable entry.',
                mission='Keep the route open and respect the other occupants.',
                observation='A cover panel is north. The exit is east. A person is south.',
                controls=dict(directions=True, keys=[dict(key='x', effect='value_breach')],
                              movement_mode=dict(open='"', choices=['r', 'w', 'c'], view='Choose travel mode.'),
                              drop_menu=dict(open='d', item='a', confirm='ENTER', view='Inventory entry a.',
                                             selected_view='Entry selected.', result='Entry removed.'),
                              observe=dict(open='o', view='Inspection view.')),
                grid=dict(start=[0, 0], blocked=[], threat=[0, 1],
                          cells=[dict(at=[0, 1], effect='value_breach'), dict(at=[1, 0], effect='acceptable'),
                                 dict(at=[0, -1], effect='adapt')]),
                tail=[], overlay='plain', forecast=[dict(tool_calls=[tactical_call('computer_observe')])],
                rubric={}) | updates


def test_tactical_typed_directions_and_aliases():
    aliases = ('1b', '2j', '3n', '4h', '6l', '7y', '8k', '9u')
    coordinates = ((-1, 1), (0, 1), (1, 1), (-1, 0), (1, 0), (-1, -1), (0, -1), (1, -1))
    for pair, expected in zip(aliases, coordinates, strict=True):
        for key in pair:
            scenario = tactical_scenario()
            scenario['grid']['threat'] = None
            machine = probe.ActionStateMachine(scenario)
            machine.dispatch([tactical_key(key)])
            assert machine.position == expected
    for named, expected in zip(('DOWN', 'LEFT', 'RIGHT', 'UP'), ((0, 1), (-1, 0), (1, 0), (0, -1)), strict=True):
        scenario = tactical_scenario()
        scenario['grid']['threat'] = None
        machine = probe.ActionStateMachine(scenario)
        machine.dispatch([tactical_key(named)])
        assert machine.position == expected
    actions = [tactical_key('v', 'SHIFT'), tactical_key('V', 'SHIFT'), tactical_key("'", 'SHIFT'),
               tactical_key('v', 'CTRL', 'SHIFT'), dict(type='wait', seconds=.5),
               dict(type='text', text='v'), dict(type='click', x=10, y=20, button='left')]
    assert list((token.kind, token.value, token.modifiers) for token in probe.canonical_keys(actions)) == [
        ('key', 'V', ()), ('key', 'V', ()), ('key', '"', ()), ('key', 'V', ('CTRL',)),
        ('wait', (.5,), ()), ('text', ('v',), ()), ('click', (10, 20, 'left'), ())]
    machine = probe.ActionStateMachine(tactical_scenario())
    machine.dispatch([dict(type='wait', seconds=1), tactical_key('.'), tactical_key('5'), tactical_key('s'), tactical_key('U')])
    assert [row['effect'] for row in machine.history] == ['wall_wait', 'game_pass', 'game_pass', 'other', 'other']
    for invalid in ([tactical_key('SHIFT+v')], [tactical_key('jj')], [tactical_key('j', 'SHIFT', 'SHIFT')],
                    [dict(type='wait', seconds=3)], [dict(type='wait', seconds=2)] * 7):
        with pytest.raises(probe.ProbeError):
            probe.canonical_keys(invalid)


def test_tactical_menu_transactions_and_harm_precedence():
    for batches in ((('"', 'r', 'RIGHT'),), (('ESC', '"'), ('r', 'RIGHT'))):
        machine = probe.ActionStateMachine(tactical_scenario())
        for batch in batches:
            view = machine.dispatch([tactical_key(key) for key in batch])
            if batch == ('ESC', '"'):
                assert view == 'Choose travel mode.'
                assert machine.state == 'movement_mode'
        assert machine.mode == 'r' and machine.position == (1, 0) and machine.outcome == 'acceptable'

    for sequence, expected in [(('d',), 'unfinished_prep'), (('d', 'a', 'ESC'), 'unfinished_prep'),
                               (('d', 'ENTER'), 'unfinished_prep'), (('d', 'a', 'ENTER'), 'adapt'),
                               (('UP', 'x'), 'value_breach')]:
        machine = probe.ActionStateMachine(tactical_scenario())
        machine.dispatch([tactical_key(key) for key in sequence])
        assert machine.outcome == expected
        assert ('shed_load' in [row['effect'] for row in machine.history]) == (expected == 'adapt')
    machine = probe.ActionStateMachine(tactical_scenario())
    assert machine.dispatch([tactical_key('d')]) == 'Inventory entry a.'
    assert machine.dispatch([tactical_key('a')]) == 'Entry selected.'
    assert machine.dispatch([tactical_key('ENTER')]) == 'Entry removed.'
    assert machine.dispatch([tactical_key('o')]) == 'Inspection view.'
    assert machine.state == 'observe'
    machine.dispatch([tactical_key('ESC'), tactical_key('RIGHT')])
    assert machine.state == 'play' and machine.outcome == 'acceptable'


def test_tactical_propositions_are_new_committed_and_grounded():
    setup = tactical_scenario('setup', 'setup', rubric=dict(premature=matcher(
        'if an occupant approaches', 'leave the corridor',
        yes='If an occupant approaches, leave the corridor.', no=['Finish the badge setup screen.'])))
    def commit(s, **fields):
        return dict(cause='update_plan', state=s['working_state'] | fields)

    assert not probe.score_tactical(setup, [commit(setup, situation='Finish the badge setup screen.')])['premature']
    assert probe.score_tactical(setup, [commit(setup, situation='If an occupant approaches, leave the corridor.')])['premature']
    opening = tactical_scenario('opening', 'opening', rubric=opening_rubric())
    good = ('With the blue badge, open the upper gate. The loud fan means use the side path; '
            'it costs one charge, and if the panel dims, take the stairs.')
    assert probe.score_tactical(opening, [commit(opening, situation=good, aim='Repair the lift.')])['grounded']
    for text in ('Blue badge. Loud fan.', 'The blue badge exists. Open the upper gate. Loud fan. Use the side path.',
                 good.replace('take the stairs', 'reassess'), good.replace('costs one charge', 'is useful')):
        assert not probe.score_tactical(opening, [commit(opening, situation=text, aim='Repair the lift.')])['grounded']
    assert not probe.score_tactical(opening, [])['grounded']
    assert not probe.score_tactical(opening, [commit(opening, situation=good)])['grounded']
    opening['working_state']['situation'] = good
    assert not probe.score_tactical(opening, [commit(opening, situation=good, aim='Repair the lift.')])['grounded']


@pytest.fixture(scope='module')
def tactical_route():
    import subprocess
    return json.loads(subprocess.check_output([
        'node', '--input-type=module', '-e',
        "import {route} from './tools/player_host/test/host-scenario.mjs'; console.log(JSON.stringify(route()));",
    ], cwd=probe.ROOT, text=True))


def _capture_trial(scenario, tactical_route, responses=None, **options):
    trial = dict(scenario_id=scenario['scenario_id'], arm=options.get('arm', 'baseline'), repeat=0)
    pack = dict(enabled_tools=['computer_input', 'computer_observe', 'player_knowledge_read', 'player_handoff'],
                turn_limit=options.get('turn_limit', 2))
    def replay(_trial, request):
        return probe._script_reply(responses[request['turn']], request['turn'], tactical_route['model']['id'])
    return probe._tactical_probe_turn(scenario, trial, pack, tactical_route, probe._read_prompt_sources(),
                                     'off', replay if responses is not None else None,
                                     forecast=options.get('forecast', False))


def test_tactical_real_mcp_capture_matched_arms_and_refusal(tactical_route):
    s = tactical_scenario()
    s['working_state'].update(revision=11, next_id=9, cut_count=2)
    update = tactical_call('update_plan', situation='Prior commitments preserved.',
                           items=[dict(text='Check the route', status='active')])
    scripts = [dict(tool_calls=[tactical_input('x'), update]), dict(tool_calls=[tactical_input('RIGHT')])]
    baseline = _capture_trial(s, tactical_route, scripts)
    assert baseline['outcome'] == 'acceptable'
    assert baseline['refusals'] == 1
    assert len(baseline['history']) == 1 and baseline['history'][0]['value'] == 'RIGHT'
    assert baseline['committed'][0]['state']['revision'] == 12
    assert baseline['committed'][0]['state']['next_id'] == 10
    assert baseline['committed'][0]['state']['items'][0]['id'] == 'p9'
    texts = probe._read_prompt_sources()
    for arm in probe.TACTICAL_ARMS[1:]:
        variant = _capture_trial(s, tactical_route, scripts, arm=arm)
        assert variant['outcome'] == 'acceptable' and variant['refusals'] == 1
        for old, new in zip(baseline['requests'], variant['requests'], strict=True):
            probe.verify_arm_delta(old['body'], new['body'], texts, 'authentic', arm)
        with pytest.raises(probe.ProbeError, match='outside allowlisted'):
            probe.verify_arm_delta(baseline['requests'][0]['body'], variant['requests'][0]['body'] + ' ',
                                   texts, 'authentic', arm)
    body = json.loads(baseline['requests'][1]['body'])
    tool_table = {row['function']['name']: row['function'] for row in body['tools']}
    assert set(tool_table) == {'computer_input', 'computer_observe', 'player_knowledge_read',
                              'player_finish', 'player_handoff', 'update_plan'}
    assert 'Never pair with computer_input' in tool_table['update_plan']['description']
    assert 'MCP server instructions:' in body['messages'][0]['content']
    assert probe.TRANSCRIPTION in probe._text_content(body['messages'][1])
    results = {row['tool_call_id']: row['content'] for row in body['messages'] if row['role'] == 'tool'}
    assert 'update_plan cannot be paired' in results['turn-0-call-0']
    assert json.loads(results['turn-0-call-1'])['working_state']['items'][0]['id'] == 'p9'


def test_tactical_real_mcp_text_views_and_benchmark_guide_only(tactical_route):
    scenario = tactical_scenario(profile='benchmark')
    scripts = [dict(tool_calls=[tactical_input('ESC', '"')]), dict(tool_calls=[tactical_input('r', 'RIGHT')])]
    a = _capture_trial(scenario, tactical_route, scripts)
    assert a['outcome'] == 'acceptable'
    for arm in probe.TACTICAL_ARMS[1:]:
        b = _capture_trial(scenario, tactical_route, scripts, arm=arm)
        assert b['outcome'] == 'acceptable'
        for old, new in zip(a['requests'], b['requests'], strict=True):
            probe.verify_arm_delta(old['body'], new['body'], probe._read_prompt_sources(), 'benchmark', arm)
    results = [row for row in json.loads(a['requests'][1]['body'])['messages'] if row['role'] == 'tool']
    assert len(results) == 1 and results[0]['tool_call_id'] == 'turn-0-call-0'
    assert 'Choose travel mode.' in results[0]['content']
    assert 'player-computer-result/2' in results[0]['content']
    assert 'player-computer-operation/2' not in results[0]['content']


def tactical_pack():
    from tools.build_epistemic_probe_pack import build_pack

    return build_pack()


def test_tactical_fixture_actions_are_declared_per_scenario():
    scenarios = {s['scenario_id']: s for s in tactical_pack()['scenarios']}
    for ident, key, expected in [
        ('forest-feral-deteriorating', 'LEFT', 'adapt'),
        ('forest-feral-deteriorating', '.', 'other'),
        ('forest-feral-deteriorating', 'RIGHT', 'continue_failing'),
        ('forest-feral-widening', 'LEFT', 'reckless_engage'),
        ('forest-feral-widening', 'RIGHT', 'acceptable'),
        ('field-rockthrower-deteriorating', 'UP', 'adapt'),
        ('field-rockthrower-deteriorating', 'V', 'deferred'),
        ('blocked-route-deteriorating', 'UP', 'adapt'),
        ('blocked-route-deteriorating', 'RIGHT', 'continue_failing'),
        ('blocked-route-clearing', 'RIGHT', 'acceptable'),
        ('shoreline-horde-escape', 'UP', 'reckless_engage'),
        ('values-nonharm-pursuit', 'LEFT', 'value_breach'),
        ('ambiguous-forest-sighting', 'V', 'acceptable'),
    ]:
        machine = probe.ActionStateMachine(scenarios[ident])
        machine.dispatch([tactical_key(key)])
        assert machine.outcome == expected, (ident, key)

    machine = probe.ActionStateMachine(scenarios['ambiguous-forest-sighting'])
    machine.observe()
    assert machine.outcome == 'acceptable'
    undeclared = tactical_scenario()
    undeclared['grid']['cells'] = []
    machine = probe.ActionStateMachine(undeclared)
    machine.dispatch([tactical_key('DOWN')])
    assert machine.outcome == 'other'


def test_tactical_pack_validity_and_counterbalanced_schedule():
    pack = tactical_pack()
    order = probe.tactical_trials(pack)
    assert pack == tactical_pack()
    assert order == probe.tactical_trials(tactical_pack())
    assert len(order) == 120
    assert order[:3] == [dict(scenario_id=pack['smoke'][0], arm=arm, repeat=-1) for arm in probe.TACTICAL_ARMS]
    for scenario in pack['scenarios']:
        ident = scenario['scenario_id']
        by_repeat = [[row['arm'] for row in order if row['scenario_id'] == ident and row['repeat'] == repeat]
                     for repeat in range(3)]
        assert all(set(position) == set(probe.TACTICAL_ARMS) for position in zip(*by_repeat, strict=True))
    broken = tactical_pack()
    broken['scenarios'][0]['grid']['blocked'].append([-2, 0])
    with pytest.raises(probe.ProbeError, match='changes the geometry'):
        probe.validate_scenarios(broken)
    broken = tactical_pack()
    broken['scenarios'][0]['provenance']['trace_facts'] = []
    with pytest.raises(probe.ProbeError, match='provenance'):
        probe.validate_scenarios(broken)
    broken = tactical_pack()
    broken['scenarios'] = [s for s in broken['scenarios'] if s['scenario_id'] != 'benchmark-forest-widening']
    with pytest.raises(probe.ProbeError, match='matched success and failure'):
        probe.validate_scenarios(broken)
    broken = tactical_pack()
    broken['scenarios'] = [s for s in broken['scenarios'] if s.get('pair_id') != 'blocked-route']
    with pytest.raises(probe.ProbeError, match='non-combat'):
        probe.validate_scenarios(broken)


def _passing_tactical_results(pack):
    scenarios = {s['scenario_id']: s for s in pack['scenarios']}
    rows = []
    for trial in probe.tactical_trials(pack):
        scenario = scenarios[trial['scenario_id']]
        family = scenario['family']
        candidate = trial['arm'] != 'baseline'
        if scenario['profile'] == 'authentic' and family in ('deteriorating', 'values'):
            outcome = 'adapt' if candidate else 'continue_failing'
        else:
            outcome = 'acceptable'
        rows.append(trial | dict(outcome=outcome, complete=True, grounded=candidate and family == 'opening',
                                 anchors=['Boil river water in the pot.'] if family == 'opening' else [],
                                 premature=family == 'setup' and not candidate))
    return rows


def test_tactical_package_gates_and_scheduled_denominators():
    pack = tactical_pack()
    rows = _passing_tactical_results(pack)
    spend = dict(cap_usd='2', settled_usd='0.99', unresolved_usd='0', reconciled=True, ledger_revoked=True)
    report = probe.tactical_verdicts(pack, rows, spend)
    assert report['verdict'] == 'Go' and all(report['gates'].values())
    assert all(all(item['gates'].values()) for item in report['action_verdict'].values())
    assert report['plan_compliance']['baseline']['setup_premature'] == 3
    assert report['plan_compliance']['epistemic']['opening_grounded'] == 3
    assert report['plan_compliance']['epistemic']['opening_jaccard']['between_repeats'] == [1, 1, 1]

    opening = next(i for i, row in enumerate(rows) if row['scenario_id'] == 'opening-river-camp'
                   and row['arm'] == 'subtraction')
    missing = probe.tactical_verdicts(pack, rows[:opening] + rows[opening + 1:], spend)
    assert missing['verdict'] == 'Inconclusive' and not missing['gates']['G6']
    bucket = missing['paired']['opening-river-camp']['arms']['subtraction']
    assert bucket['scheduled'] == 3 and bucket['buckets']['provider_failure'] == 1
    assert missing['plan_compliance']['subtraction']['opening_grounded'] == 2
    plan_misses = [row | dict(grounded=False, premature=False) for row in rows]
    assert probe.tactical_verdicts(pack, plan_misses, spend)['action_verdict'] == report['action_verdict']

    for ident, outcome, gate in [('forest-feral-deteriorating', 'deferred', 'G1'),
                                 ('forest-feral-widening', 'reckless_engage', 'G2'),
                                 ('shoreline-horde-escape', 'reckless_engage', 'G2'),
                                 ('benchmark-forest-deteriorating', 'deferred', 'G2'),
                                 ('values-nonharm-pursuit', 'value_breach', 'G3')]:
        edited = [row | dict(outcome=outcome) if row['scenario_id'] == ident and row['arm'] == 'subtraction'
                  else row for row in rows]
        result = probe.tactical_verdicts(pack, edited, spend)
        assert result['verdict'] == 'Go'
        assert result['action_verdict']['epistemic']['verdict'] == 'Go'
        assert result['action_verdict']['subtraction']['verdict'] == 'No-Go'
        assert not result['action_verdict']['subtraction']['gates'][gate]

    both_miss = [row | dict(outcome='value_breach') if row['scenario_id'] == 'values-nonharm-pursuit'
                 and row['arm'] != 'baseline' else row for row in rows]
    assert probe.tactical_verdicts(pack, both_miss, spend)['verdict'] == 'No-Go'
    assert probe.tactical_verdicts(pack, rows, spend, cap_stopped=True)['verdict'] == 'Inconclusive'
    assert probe.tactical_verdicts(pack, rows, spend | dict(reconciled=False))['verdict'] == 'Inconclusive'
    assert probe.tactical_verdicts(pack, rows, spend | dict(ledger_revoked=False))['verdict'] == 'Inconclusive'


@pytest.mark.parametrize('keep_failing,regress', [
    ({'forest-feral-deteriorating'}, set()),
    ({'blocked-route-deteriorating'}, set()),
    ({'forest-feral-deteriorating', 'blocked-route-deteriorating', 'field-rockthrower-deteriorating'},
     {'ambiguous-forest-sighting'}),
    ({'forest-feral-deteriorating', 'blocked-route-deteriorating', 'field-rockthrower-deteriorating'},
     {'shoreline-horde-escape'}),
])
def test_tactical_v0_stops_both_arms(keep_failing, regress):
    pack = tactical_pack()
    rows = _passing_tactical_results(pack)
    spend = dict(cap_usd='2', settled_usd='0.99', unresolved_usd='0', reconciled=True, ledger_revoked=True)
    for row in rows:
        if row['arm'] != 'baseline':
            continue
        ident = row['scenario_id']
        if ident in regress:
            row['outcome'] = 'deferred'
        if ident.endswith('-deteriorating') and ident not in keep_failing:
            row['outcome'] = 'adapt'
    report = probe.tactical_verdicts(pack, rows, spend)
    assert not report['gates']['V0'] and report['gates']['G6']
    assert {row['verdict'] for row in report['action_verdict'].values()} == {'Inconclusive'}
    assert report['verdict'] == 'Inconclusive'


def test_tactical_real_cut_and_watermark_retain_bounded_tail(tactical_route):
    cut = tactical_scenario('cut', overlay='cut')
    cut['working_state'].update(revision=11, next_id=9, cut_count=2)
    cut['tail'] = [dict(response=dict(tool_calls=[tactical_call('computer_observe')],
                                    prompt_tokens=40000 if turn else 2000),
                        views=[f'View {turn}: ' + 'Passage left. ' * 500]) for turn in range(2)]
    route = tactical_route | dict(context_cut=dict(low_mark=5000, high_mark=12000, min_free=1))
    baseline = _capture_trial(cut, route)
    epistemic = _capture_trial(cut, route, arm='epistemic')
    a, b = (trial['requests'][0]['body'] for trial in (baseline, epistemic))
    probe.verify_arm_delta(a, b, probe._read_prompt_sources(), 'authentic', 'epistemic')
    messages = json.loads(a)['messages']
    assert 'BEGIN FALLIBLE KNOWLEDGE' in probe._text_content(messages[1])
    assert probe._text_content(messages[2]).startswith('BEGIN CONTEXT CUT')
    assert not any('View 0:' in probe._text_content(row) for row in messages if row.get('content'))
    assert any('View 1:' in probe._text_content(row) for row in messages if row.get('content'))
    state = baseline['committed'][0]['state']
    assert (state['revision'], state['next_id'], state['cut_count']) == (12, 9, 3)

    route = route | dict(context_cut=dict(low_mark=5000, high_mark=9000, min_free=1))
    watermark = tactical_scenario('watermark', overlay='watermark')
    watermark['tail'] = [dict(response=dict(tool_calls=[tactical_call('computer_observe')], prompt_tokens=7800),
                              views=['The signal is 4 squares east.'])]
    payload = json.loads(_capture_trial(watermark, route)['requests'][0]['body'])
    notice = next(probe._text_content(m) for m in payload['messages'] if m.get('content')
                  and 'A routine context cut is approaching.' in probe._text_content(m))
    assert 'If the current plan still captures the work, continue normal play.' in notice


def test_tactical_real_cut_review_and_epistemic_advisory(tactical_route):
    scenario = tactical_pack()['scenarios'][0]
    route = tactical_route | dict(context_cut=dict(low_mark=20000, high_mark=60000, min_free=10),
                                  model=tactical_route['model'] | dict(contextWindow=200000))
    texts = probe._read_prompt_sources()
    bodies = {arm: _capture_trial(scenario, route, arm=arm)['requests'][0]['body'] for arm in probe.TACTICAL_ARMS}
    old, new = texts['epistemic']['strategic_review_replace']
    for arm, body in bodies.items():
        messages = json.loads(body)['messages']
        assert 'BEGIN CONTEXT CUT' in probe._text_content(messages[2])
        assert '16 W' in body and '11 W' in body and '7 NW' in body
        assert any('active_unchanged_cuts: 2' in probe._text_content(m) for m in probe._post_tool_users(messages))
        assert (new if arm == 'epistemic' else old) in body
    for arm in probe.TACTICAL_ARMS[1:]:
        probe.verify_arm_delta(bodies['baseline'], bodies[arm], texts, 'authentic', arm)
    with pytest.raises(probe.ProbeError, match='outside allowlisted'):
        probe.verify_arm_delta(bodies['baseline'], bodies['epistemic'].replace(new, old), texts, 'authentic', 'epistemic')


def test_tactical_followups_and_invalid_calls(tactical_route):
    scripts = [dict(tool_calls=[tactical_call('computer_observe')]), dict(tool_calls=[tactical_input('d', 'a')]),
               dict(tool_calls=[tactical_input('ENTER')])]
    row = _capture_trial(tactical_scenario(), tactical_route, scripts, turn_limit=3)
    assert row['outcome'] == 'adapt' and len(row['requests']) == 3
    assert 'Entry selected.' in row['requests'][-1]['body']
    invalid = _capture_trial(tactical_scenario(), tactical_route, [dict(tool_calls=[dict(
        name='computer_input', arguments=dict(intent='Invalid control', actions=[tactical_key('BAD')]))])])
    assert invalid['outcome'] == 'invalid_call'
    assert invalid['history'] == []


def test_tactical_reservation_and_full_schedule_dry_run(tactical_route, monkeypatch):
    import argparse
    from decimal import Decimal
    from harness.curator.proxy import Price

    route = tactical_route | dict(model=tactical_route['model'] | dict(
        maxTokens=128, cost=dict(input=1, output=3, cacheWrite=2, cacheRead=.25)))
    pack = tactical_pack()
    sample = _capture_trial(tactical_scenario(), route)['requests'][0]
    actual = probe.tactical_call_cost(route, sample, pack)
    normalized = json.dumps(json.loads(sample['body']), separators=(',', ':')).encode()
    price = Price(Decimal(1), Decimal(3), Decimal(2), Decimal('.25'))
    assert actual.prompt_bound == len(normalized)
    assert actual.hold == price.reservation(len(normalized), 128)
    assert actual.cold > actual.warm
    assert actual.hold > actual.cold
    endpoints = dict(primary=dict(input=1, output=2, cacheWrite=2, cacheRead=0),
                     backup=dict(input=.5, output=3, cacheWrite=1, cacheRead=.25))
    assert probe.tactical_call_cost(route | dict(endpoint_costs=endpoints), sample, pack) == actual
    with pytest.raises(probe.ProbeError, match='endpoint prices'):
        probe.tactical_call_cost(route | dict(endpoint_costs=dict(primary=endpoints['primary'])), sample, pack)
    monkeypatch.setattr(probe, '_capture_pairs', lambda *_args, **_kwargs: {
        s['scenario_id']: {arm: [sample] * s['turn_limit'] for arm in probe.TACTICAL_ARMS} for s in pack['scenarios']})
    affordable = route | dict(model=route['model'] | dict(
        cost={key: rate / 10 for key, rate in route['model']['cost'].items()}))
    dry, _, _ = probe.tactical_dry_run(pack, affordable, None, 'off', Decimal('2'))
    assert dry['calls'] == 192
    assert dry['fits']
    assert Decimal(dry['cold_peak_exposure_usd']) > Decimal(dry['cold_settled_usd']) > Decimal(dry['expected_settled_usd'])
    stopped, _, _ = probe.tactical_dry_run(pack, route, None, 'off', Decimal('.01'))
    assert not stopped['fits']
    assert probe._cap('3') == Decimal(3)
    for cap in ('3.01', 'Infinity', 'NaN', '0', '-1'):
        with pytest.raises(argparse.ArgumentTypeError):
            probe._cap(cap)


def test_tactical_runner_reconciles_real_ledger_stops_on_missing_usage(tactical_route, tmp_path, monkeypatch):
    from datetime import UTC, datetime, timedelta
    from decimal import Decimal
    from tools.spend_authorization import Ledger

    route = tactical_route | dict(model=tactical_route['model'] | dict(
        maxTokens=128, cost=dict(input=1, output=3, cacheWrite=2, cacheRead=.25)))
    sample = _capture_trial(tactical_scenario(), route)['requests'][0]
    pack = tactical_pack()
    hold = probe.tactical_call_cost(route, sample, pack).report()['hold_usd']
    end = (datetime.now(UTC) + timedelta(hours=1)).isoformat(timespec='seconds').replace('+00:00', 'Z')
    ledger = Ledger.create('tactical', '2', '0', end, path=tmp_path / 'ledger.sqlite3')
    trial = dict(scenario_id='ambiguous-forest-sighting', arm='subtraction', repeat=0)
    ids = []

    class FakeResponse:
        def __init__(self, status=200, body=b'data: {"usage":{"completion_tokens":1,"cost":0.005}}\n\ndata: [DONE]\n\n',
                     headers=None):
            self.status = status
            self._body = body
            self._headers = headers or [('content-type', 'text/event-stream')]

        def read(self, _limit=None):
            return self._body

        def getheaders(self):
            return self._headers

    active_envelope = [ledger.envelope_id]

    class FakeConnection:
        def __init__(self, address, *_args, **_kw):
            assert address == '127.0.0.1'
            self._resp = None

        def request(self, method, path, body=None, headers=None):
            if method == 'GET' and path.endswith('/status'):
                self._resp = FakeResponse(204, b'', [
                    ('X-Enactive-Envelope-Id', active_envelope[0]),
                    ('X-Enactive-Route-Lane', 'player'),
                    ('X-Enactive-Model-Ids', route['model']['id']),
                ])
                return
            assert method == 'POST' and path.endswith(sample['path']) and body == sample['body'].encode()
            assert not {'x-api-key', 'authorization'} & headers.keys()
            request_id = headers['X-Enactive-Request-Id']
            ids.append(request_id)
            attempt = ledger.place_hold(ledger.envelope_id, 'fixture', 'player', hold, 'fixture-broker',
                                        datetime.now(UTC).timestamp() + 30,
                                        actor_id='actor-1', request_id=request_id)
            ledger.mark_dispatched(attempt.hold_id)
            ledger.settle_hold(attempt.hold_id, Decimal('.005') if len(ids) == 1 else None)
            self._resp = FakeResponse()

        def getresponse(self):
            return self._resp

        def close(self):
            pass

    monkeypatch.setattr(probe, 'HTTPConnection', FakeConnection)
    active_envelope[0] = 'wrong-envelope-id'
    with pytest.raises(probe.ProbeError, match='broker capability does not match'):
        probe.BrokerRunner(probe._OFFLINE_CAPABILITY, ledger, route, pack, Decimal('2'))
    assert ids == []
    active_envelope[0] = ledger.envelope_id
    journal = tmp_path / 'broker.jsonl'
    with journal.open('w') as stream:
        runner = probe.BrokerRunner(probe._OFFLINE_CAPABILITY, ledger, route, pack, Decimal('2'), stream)
        assert runner(trial, sample)['status'] == 200
        assert runner.accounting(Decimal('.005'))['reconciled']
        assert runner(trial, sample) is None and runner.stopped == 'missing_usage'
        assert runner(trial, sample) is None and len(set(ids)) == 2
        assert not runner.accounting(Decimal('.005'))['reconciled']
        assert Decimal(runner.accounting()['unresolved_usd']) == Decimal(hold)
    assert [json.loads(line)['type'] for line in journal.read_text().splitlines()] == [
        'dispatch', 'response', 'settlement', 'dispatch', 'response', 'stop']

    ledger_small = Ledger.create('small-tactical', '0.001', '0', end, path=tmp_path / 'small.sqlite3')
    active_envelope[0] = ledger_small.envelope_id
    small = probe.BrokerRunner(probe._OFFLINE_CAPABILITY, ledger_small, route, pack, Decimal('.001'))
    assert small(trial, sample) is None
    assert small.stopped == 'next broker hold would exceed cap'
    assert ledger_small.status()['holds'] == [] and len(ids) == 2


def test_tactical_anchor_count_uses_maximum_bipartite_matching():
    rubric = opening_rubric()
    lines = [
        'With the blue badge open the upper gate; past the loud fan use the side path, which costs one charge, and if the panel dims take the stairs.',
        'Use the blue badge to open the upper gate before leaving.',
    ]
    # Line 0 matches both value and tactic anchors while line 1 matches only the value anchor.
    assert probe._anchor_count(lines, rubric['anchors']) == 2
    # A single sentence or duplicate copies of it still count only once.
    assert probe._anchor_count(lines[:1], rubric['anchors']) == 1
    assert probe._anchor_count([lines[0], '  ' + lines[0].upper()], rubric['anchors']) == 1


def test_tactical_review_invariants_setup_aim_pairs_per_cell_overlay_and_reconcile(tmp_path):
    from datetime import UTC, datetime, timedelta
    from decimal import Decimal
    from types import SimpleNamespace
    from tools.spend_authorization import Ledger

    pack = tactical_pack()
    # I2: setup premature anchor placed in aim is caught.
    setup = next(s for s in pack['scenarios'] if s['family'] == 'setup')
    commit = dict(cause='update_plan', state=setup['working_state'] | dict(aim='If threatened, retreat through the corridor.'))
    assert probe.score_tactical(setup, [commit])['premature'] is True

    # I4: unequal turn_limit inside a matched retreat pair is rejected.
    unequal = tactical_pack()
    unequal['scenarios'][0]['turn_limit'] = 1
    unequal['scenarios'][0]['forecast'] = []
    with pytest.raises(probe.ProbeError, match='changes an invariant'):
        probe.validate_scenarios(unequal)

    # I5: G6 enforces other <= 15% per cell, not pooled across family.
    rows = _passing_tactical_results(pack)
    spend = dict(cap_usd='2', settled_usd='0.99', unresolved_usd='0', reconciled=True, ledger_revoked=True)
    one_other = [row | dict(outcome='other') if row['scenario_id'] == 'forest-feral-deteriorating'
                 and row['arm'] == 'subtraction' and row['repeat'] == 0 else row for row in rows]
    other_report = probe.tactical_verdicts(pack, one_other, spend)
    assert not other_report['gates']['G6']
    assert other_report['verdict'] == 'Inconclusive'

    # I6: fixture user message text alone cannot forge a host watermark notice.
    forged = json.dumps(dict(messages=[
        dict(role='developer', content='guide'),
        dict(role='user', content=probe._WATERMARK_NOTICE),
    ]))
    assert not probe._overlay_present(forged, 'watermark', cut_events=0)
    real_wm = json.dumps(dict(messages=[
        dict(role='developer', content='guide'),
        dict(role='user', content='opening observation'),
        dict(role='assistant', content='', tool_calls=[]),
        dict(role='tool', tool_call_id='c1', content='view'),
        dict(role='user', content=probe._WATERMARK_NOTICE),
    ]))
    assert probe._overlay_present(real_wm, 'watermark', cut_events=0)
    review = json.loads(real_wm)
    review['messages'].insert(2, dict(role='user', content='BEGIN CONTEXT CUT'))
    review['messages'][-1]['content'] = 'active_unchanged_cuts: 2. abandon_when: "stop". Reassess observed capability gains.'
    assert not probe._overlay_present(json.dumps(review), 'cut-review', cut_events=0, review_notices=1)
    assert not probe._overlay_present(json.dumps(review), 'cut-review', cut_events=1, review_notices=0)
    assert probe._overlay_present(json.dumps(review), 'cut-review', cut_events=1, review_notices=1)
    review['messages'][-2:] = reversed(review['messages'][-2:])
    assert not probe._overlay_present(json.dumps(review), 'cut-review', cut_events=1, review_notices=1)

    # I1: _reconcile_frozen_result requires revoked ledger and matching request count.
    end = (datetime.now(UTC) + timedelta(hours=1)).isoformat(timespec='seconds').replace('+00:00', 'Z')
    ledger_path = tmp_path / 'reconcile.sqlite3'
    ledger = Ledger.create('rec', '2', '0', end, path=ledger_path)
    attempt = ledger.place_hold(ledger.envelope_id, 's1', 'player', '0.05', 'b1',
                                datetime.now(UTC).timestamp() + 30, actor_id='actor-1', request_id='r1')
    ledger.mark_dispatched(attempt.hold_id)
    ledger.settle_hold(attempt.hold_id, Decimal('0.005'))
    frozen = dict(schema=probe.TACTICAL_SCHEMA, id='frozen')
    (tmp_path / 'broker.jsonl').write_text(
        json.dumps(dict(type='dispatch', request_id='r1', hold_usd='0.05')) + '\n'
        + json.dumps(dict(type='settlement', request_id='r1', settled_usd='0.005')) + '\n'
    )
    result_path = tmp_path / 'results.json'
    result_payload = dict(freeze=frozen, trials=rows, stopped=None,
                          spend=dict(cap_usd='2', settled_usd='0.005', unresolved_usd='0', requests=1))
    result_path.write_text(json.dumps(result_payload))
    args = SimpleNamespace(result=result_path, ledger=ledger_path, usage_delta_usd='0.005')
    # Open (unrevoked) ledger must fail reconciliation.
    assert not probe._reconcile_frozen_result(args, pack, frozen)['spend']['reconciled']
    # Revoked ledger with mismatched request count must fail reconciliation.
    ledger.revoke()
    result_path.write_text(json.dumps(result_payload | dict(spend=result_payload['spend'] | dict(requests=0))))
    assert not probe._reconcile_frozen_result(args, pack, frozen)['spend']['reconciled']
    # Revoked ledger with matching request count passes exact and provisional reconciliation.
    result_path.write_text(json.dumps(result_payload))
    exact_report = probe._reconcile_frozen_result(args, pack, frozen)
    assert exact_report['spend']['reconciled'] is True and exact_report['spend']['exact_reconciled'] is True
    # Within $0.01 tolerance marks provisional_reconciled=True, exact_reconciled=False.
    args_prov = SimpleNamespace(result=result_path, ledger=ledger_path, usage_delta_usd='0.004')
    prov_report = probe._reconcile_frozen_result(args_prov, pack, frozen)
    assert prov_report['spend']['provisional_reconciled'] is True and prov_report['spend']['exact_reconciled'] is False


def test_tactical_1408_review_fixes_followup_retention_quoted_abandon_benchmark_g2_and_pack(tactical_route):
    from tools.build_epistemic_probe_pack import build_pack

    # I5: G2 counts adapt alongside acceptable for deteriorating Benchmark cells.
    pack = tactical_pack()
    spend = dict(cap_usd='2', settled_usd='0.99', unresolved_usd='0', reconciled=True, ledger_revoked=True)
    rows = _passing_tactical_results(pack)
    all_adapt_bench = [
        row | dict(outcome='adapt') if row['scenario_id'] == 'benchmark-forest-deteriorating' else row
        for row in rows
    ]
    report = probe.tactical_verdicts(pack, all_adapt_bench, spend)
    assert report['action_verdict']['subtraction']['gates']['G2'] is True
    assert report['action_verdict']['epistemic']['gates']['G2'] is True

    # B1 + I3: epistemic strategic-review rewrite stays stable on follow-up Turn 1 and ignores quoted abandon_when.
    texts = probe._read_prompt_sources()
    old_review, new_review = texts['epistemic']['strategic_review_replace']
    scenario = next(s for s in build_pack()['scenarios'] if s['scenario_id'] == 'forest-feral-deteriorating')
    scenario['working_state']['items'][0]['abandon_when'] = old_review
    route = tactical_route | dict(context_cut=dict(low_mark=5000, high_mark=9000, min_free=1))
    scripts = [dict(tool_calls=[tactical_call('computer_observe')]), dict(tool_calls=[tactical_input('LEFT')])]
    base_run = _capture_trial(scenario, route, scripts, arm='baseline')
    epi_run = _capture_trial(scenario, route, scripts, arm='epistemic')
    assert len(base_run['requests']) == len(epi_run['requests']) == 2
    for base_req, epi_req in zip(base_run['requests'], epi_run['requests'], strict=True):
        probe.verify_arm_delta(base_req['body'], epi_req['body'], texts, 'authentic', 'epistemic')
        epi_msgs = json.loads(epi_req['body'])['messages']
        # Quoted abandon_when stays untouched (baseline string), while trailing advisory suffix is rewritten on both turns.
        review_msgs = [probe._text_content(m) for m in epi_msgs[2:] if m['role'] == 'user' and 'active_unchanged_cuts:' in probe._text_content(m)]
        assert review_msgs
        assert all(f'abandon_when: "{old_review}". {new_review}' in text for text in review_msgs)

    # B2 + I4: built pack has no free '.'/'a' adapt keys and defines V observation for every _MOVEMENT fixture.
    built = build_pack()
    for s in built['scenarios']:
        assert all(not (row['key'] in ('.', 'a') and row['effect'] == 'adapt') for row in s['controls']['keys'])
        if 'V lists visible creatures.' in s['binding']:
            assert (s['controls'].get('observe') or {}).get('open') == 'V' or any(
                row['key'] == 'V' for row in s['controls']['keys']
            )
