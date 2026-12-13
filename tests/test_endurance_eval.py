"""Synthetic scoring and read-only input checks for the endurance evaluator."""
import hashlib
import json
import shutil

import pytest

from harness.jsonio import canonical
from tests.test_trace_stores import Run
from tools import endurance_eval
from tools.player_working_state import empty_working_state, serialize_working_state, working_state_sha256


REPOSITORY = 'a' * 40
WORLD = 'Test world'
LABEL = 'Test lineage'
KEY = dict(type='key', key='a', modifiers=[])
PRESS = [KEY, dict(type='wait', seconds=1)]


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(data))


def snapshot(*roots):
    return {path: (path.stat().st_mode, path.stat().st_mtime_ns,
                   hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None)
            for root in roots for path in (root, *root.rglob('*'))}


class Campaign:
    def __init__(self, root, session='1' * 32, *, resume=False, start=100):
        root.mkdir(parents=True)
        self.run = Run(root, session)
        self.path = self.run.directory
        self.session = session
        self.traces = {}
        write(self.path/'manifest.json', dict(schema='campaign-run/19', session=session,
              labels=dict(world=WORLD, lineage=LABEL),
              lineage=dict(parent_checkpoint_sha256='e' * 64 if resume else None)))
        write(self.path/'receipt.json', dict(schema='campaign-receipt/11', session=session,
                                             started_at=start, ended_at=start + 90))

    def event(self, actor, **event):
        if actor not in self.traces:
            self.traces[actor] = [dict(type='host-start', schema='player-host/19', telemetry_version=19,
                                       session=self.session, actor_id=actor)]
        self.traces[actor].append(event)

    def turn(self, actor, request, *, cut=None, board=None):
        if cut is not None:
            self.event(actor, type='context-cut', request_id=request, outcome=cut,
                       working_state_revision=board['revision'] if board else None,
                       working_state_cut_count=board['cut_count'] if board else None)
        self.event(actor, type='request-start', request_id=request, purpose='player')
        self.event(actor, type='response-complete', request_id=request, purpose='player', usage_available=True,
                   usage=dict(input=60_000, output=1000, cacheRead=0, cacheWrite=0))

    def result(self, actor, request, tool, value):
        self.event(actor, type='tool-result', request_id=request, tool=tool,
                   result=dict(structuredContent=value, isError=False))

    def operation(self, actor, request, actions=None, *, clock=None):
        tool = 'computer_input' if actions else 'computer_observe'
        seq, op, source = self.run.begin(actor, frame=True)
        if actions or clock:
            with self.run.store.connection as db:
                if actions:
                    db.execute("UPDATE operations SET kind='input', input_json=? WHERE id=?", (json.dumps(actions), op))
                if clock:
                    raw, = db.execute('SELECT metadata FROM sources WHERE id=?', (source,)).fetchone()
                    db.execute('UPDATE sources SET metadata=? WHERE id=?',
                               (json.dumps(dict(json.loads(raw), clock_label=clock)), source))
        self.run.finish(op, actor)
        self.event(actor, type='tool-start', request_id=request, tool=tool, arguments=dict(intent='Inspect the panel.'))
        self.result(actor, request, tool, dict(schema='player-computer-operation/2', status='completed',
                                              operation_id=op, seq=seq, source=dict(source_id=source)))
        return source

    def delivery(self, actor, request, version, *, index=(), facts=(), articles=(),
                 article_facts=None, world_rows=(), outcome='delivered'):
        article_facts = article_facts or {}
        payload = dict(
            world_situation=dict(rows=list(world_rows)),
            leads=[dict(id=aid, kind='article', fact_ids=list(article_facts.get(aid, ()))) for aid in articles],
            index=[dict(id=fid, kind='fact') for fid in index],
        )
        text = f'[curated-memory-briefing]\n{json.dumps(payload)}\n[/curated-memory-briefing]'
        printed = dict(world=[row['id'] for row in world_rows if row['kind'] == 'fact'],
                       world_compact=[], leads=list(articles), index=list(index), article_fact_ids=article_facts,
                       read_ids=dict(world=[], tactical=[]), handbook=[], stale_premises=[])
        self.event(actor, type='knowledge-delivery', kind='briefing', receiving_player_request_id=request,
                   outcome=outcome, version=version, delivered_knowledge_schema='delivered-knowledge/7',
                   printed=printed, text=text)

    def commit(self, actor, request, state, *, parent=None, cause='update_plan', wall_time=None):
        record = dict(session=self.session, actor=actor, ordinal=state['revision'], parent_sha256=parent,
                      cause=cause, request_id=request, tool_call_id=f'call-{request}' if request else None,
                      state_sha256=working_state_sha256(state), state=state)
        path = self.path/'working-state-commits'/f"v{record['ordinal']}.json"
        write(path, record)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        self.event(actor, type='working-state-commit', actor_id=actor, commit_sha256=digest, wall_time=wall_time,
                   **{key: record[key] for key in ('ordinal', 'cause', 'request_id', 'tool_call_id', 'state_sha256')})
        return digest

    def board(self, relative, state):
        path = self.path/relative
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(serialize_working_state(state) + b'\n')

    def seal(self):
        previous = None
        for actor, events in self.traces.items():
            if previous is not None:
                self.run.store.set_actor_stage(previous, 'quiescent')
            self.run.actor(actor)
            previous = actor
            path = self.path/'actors'/actor/'host.jsonl'
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(''.join(json.dumps(row) + '\n' for row in [*events, dict(type='settled')]))
        self.run.store.seal_and_close()
        return self.path


def test_recurrence_pairs_same_epoch_control_and_counts_exposure(tmp_path):
    campaign = Campaign(tmp_path/'admission')
    actor = 'actor-1'

    def refusal(request, wait):
        campaign.result(actor, request, 'computer_input', dict(schema='player-error/2',
                        reason=f'Input denied for {wait} seconds', submission='none'))

    campaign.turn(actor, 'request-1')
    campaign.operation(actor, 'request-1', clock='Day 1 8:00 AM')
    refusal('request-1', 1)
    campaign.turn(actor, 'request-2', cut='held-back')
    refusal('request-2', 2)
    campaign.turn(actor, 'request-3', cut='cut')
    refusal('request-3', 3)
    campaign.operation(actor, 'request-3')
    campaign.turn(actor, 'request-4')
    campaign.operation(actor, 'request-4', PRESS, clock='Day 1 10:30 AM')
    campaign.event(actor, type='handoff', request_id='request-4')
    campaign.run.store.set_actor_stage(actor, 'sealed')
    campaign.turn('actor-2', 'request-1')
    campaign.operation('actor-2', 'request-1', PRESS, clock='Day 1 11:00 AM')
    path = campaign.seal()

    before = snapshot(path)
    report = endurance_eval.evaluate([path])
    assert report == endurance_eval.evaluate([path])
    assert snapshot(path) == before
    exposure = report['exposure']
    assert {key: exposure[key] for key in ('foreground_turns', 'hands_on_decisions', 'input_actions', 'actors',
                                           'actor_boundaries', 'handoffs', 'context_cuts', 'wall_seconds',
                                           'elapsed_game_hours')} == dict(
        foreground_turns=5, hands_on_decisions=2, input_actions=2, actors=2, actor_boundaries=1, handoffs=1,
        context_cuts=1, wall_seconds=90, elapsed_game_hours=3)
    recurrence = report['difficulty_recurrence']
    packet, = recurrence['recurrence_packets']
    assert recurrence['signal_occurrences'] == 3 and recurrence['paired_negative_controls'] == 1
    assert packet['boundary'] == 'context-cut' and packet['decision_effect'] is None
    assert packet['prior_evidence']['at']['request_id'] == 'request-2'
    assert packet['target']['at']['request_id'] == 'request-3'
    assert packet['negative_control']['at']['request_id'] == 'request-4'
    assert packet['negative_control']['expected'] == 'ignore_advice'
    assert packet['prior_eligible_sleep_ranges'] == []


def test_pre_request_stall_notice_and_same_epoch_repeats_deduplicate_per_epoch(tmp_path):
    campaign = Campaign(tmp_path/'admission')
    actor = 'actor-1'
    # Host emits tail-notice before request-start.
    campaign.event(actor, type='tail-notice', request_id='request-1', kinds=['stall-detected'])
    campaign.turn(actor, 'request-1')
    campaign.event(actor, type='tail-notice', request_id='request-2', kinds=['stall-detected'])
    campaign.turn(actor, 'request-2', cut='cut')
    campaign.event(actor, type='tail-notice', request_id='request-3', kinds=['stall-detected'])
    campaign.turn(actor, 'request-3')
    report = endurance_eval.evaluate([campaign.seal()])
    recurrence = report['difficulty_recurrence']
    assert recurrence['signal_occurrences'] == 3
    # Same-epoch repeat (request-2 and request-3 in epoch 2) yields one cross-boundary recurrence packet.
    packet, = recurrence['recurrence_packets']
    assert packet['signature'] == ['stall-notice', None, '']
    assert packet['prior_evidence']['at']['request_id'] == 'request-1'
    assert packet['target']['at']['request_id'] == 'request-2'


def test_briefing_overflow_distinguishes_query_article_ref_and_unseen_facts(tmp_path):
    campaign = Campaign(tmp_path/'admission')
    actor = 'actor-1'
    ids = [f'fact-{index:02}' for index in range(31)]
    facts = [dict(id=identity, scope={'world': None}, lifecycle_state='active') for identity in ids]
    # Listed article cites 4 facts; host article rows display only the first 3 inline, leaving ids[27] omitted.
    articles = [dict(id='article-a', scope={'world': None}, lifecycle_state='active',
                     body=[dict(facts=[ids[24], ids[25], ids[26], ids[27]])])]
    opening = dict(schema='delivered-knowledge/7', version='v1', repository_id=REPOSITORY, commit='a' * 40,
                   facts=facts, articles=articles)
    write(campaign.path/'delivered-knowledge.json', opening)
    campaign.turn(actor, 'request-1')
    campaign.delivery(actor, 'request-1', 'v1', index=ids[:24], articles=['article-a'],
                      article_facts={'article-a': ids[24:27]})
    campaign.turn(actor, 'request-2')
    campaign.result(actor, 'request-2', 'player_knowledge_query',
                    dict(schema='player-knowledge/5', hits=[dict(kind='fact', id=ids[28])]))
    campaign.turn(actor, 'request-3')
    campaign.result(actor, 'request-3', 'player_knowledge_read',
                    dict(schema='player-knowledge/5', records=articles))
    campaign.turn(actor, 'request-4')
    campaign.event(actor, type='tool-start', request_id='request-4', tool='computer_input',
                   arguments=dict(cites=[ids[29]]))
    campaign.operation(actor, 'request-4', PRESS)
    campaign.turn(actor, 'request-5', cut='cut')
    campaign.delivery(actor, 'request-5', 'v2', outcome='delivered')
    # Later-epoch query for ids[30] must not be credited to the opening epoch's omission.
    campaign.result(actor, 'request-5', 'player_knowledge_query',
                    dict(schema='player-knowledge/5', hits=[dict(kind='fact', id=ids[30])]))
    path = campaign.seal()
    result = endurance_eval.evaluate([path])
    assert result['exposure']['elapsed_game_hours'] is None
    omissions = result['briefing_omissions']
    assert [b['boundary'] for b in omissions['briefings']] == ['opening', 'cut']
    assert omissions['missing_snapshots'] == 1
    assert (omissions['omission_instances'], omissions['discovered'], omissions['distinct_discovery_events'],
            omissions['undiscovered']) == (4, 3, 3, 1)
    omission = {row['fact_id']: row for row in omissions['briefings'][0]['omissions']}
    for identity, method in zip((ids[28], ids[27], ids[29]), ('query-hit', 'article-read', 'explicit-cite'), strict=True):
        discovery = omission[identity]['discovery']
        assert discovery['method'] == method
        assert discovery['next_decision']['at']['request_id'] == 'request-4'
    assert omission[ids[27]]['citing_world_articles'] == ['article-a']
    assert omission[ids[27]]['listed_world_articles'] == ['article-a']
    assert omission[ids[30]]['discovery'] is None


def test_recorded_briefing_counts_direct_filed_rows_and_only_printed_citations():
    payload = dict(world_situation=dict(rows=[dict(id='filed', kind='fact'),
                                             dict(id='compact', kind='article')]),
                   leads=[dict(id='listed', kind='article', fact_ids=['inline'])],
                   index=[dict(id='standalone', kind='fact')])
    event = dict(text=f'BEGIN\n{json.dumps(payload)}\nEND', index_ids=['standalone'],
                 fact_ids=['filed', 'inline', 'not-printed'])
    assert endurance_eval._briefing_shown_ids(event, archived=True) == {'filed', 'inline', 'standalone'}
    printed = dict(world=['filed'], world_compact=['compact'], leads=['listed'], index=['standalone'],
                   article_fact_ids={'listed': ['inline']}, read_ids=dict(world=['pointer'], tactical=['tactical']),
                   handbook=['hub'], stale_premises=[dict(premise_id='stale', dependent_ids=['dependent'])])
    assert endurance_eval._briefing_shown_ids(dict(printed=printed, **event)) == {'filed', 'inline', 'standalone'}



def test_working_state_park_recheck_and_resume_are_verified_across_sessions(tmp_path):
    first = Campaign(tmp_path/'first')
    second = Campaign(tmp_path/'second', '2' * 32, resume=True, start=200)
    actor = 'actor-1'
    source = f'{first.session}-1'
    item = dict(id='p1', text='Open the access panel.', status='parked', ready_when='When the status light turns green.',
                abandon_when=None, parked_at_cut=0, progress=dict(decisions=0, rewrites=0, cuts=0), refs=[dict(kind='source_id', id=source)])
    active = dict(id='p2', text='Inspect the nearby entrance.', status='active', ready_when=None, abandon_when=None, parked_at_cut=None, progress=dict(decisions=0, rewrites=0, cuts=0), refs=[])
    initial = empty_working_state()
    parked = dict(initial, revision=1, next_id=3, items=[item, active])
    resumed = dict(parked, revision=2, items=[dict(item, status='active', parked_at_cut=None)],
                   recent_closed=[dict(id='p2', text=active['text'], closed_as='done', cut_age=0)])
    first.board('working-state.json', initial)
    first.turn(actor, 'request-1')
    first.operation(actor, 'request-1')
    prior = first.commit(actor, 'request-1', parked)
    first.event(actor, type='player-finish', request_id='request-1', working_state_sha256=working_state_sha256(parked))
    first.board('actors/actor-1/working-state-final.json', parked)
    second.board('working-state.json', parked)
    second.board('actors/actor-1/working-state.json', parked)
    # Match real player_host order: tail-notice precedes request-start.
    second.event(actor, type='tail-notice', request_id='request-1', kinds=['parked-recheck', 'premise-degraded'])
    second.turn(actor, 'request-1')
    second.commit(actor, 'request-1', resumed, parent=prior)
    second.board('actors/actor-1/working-state-final.json', resumed)

    report = endurance_eval.evaluate([first.seal(), second.seal()])
    assert report['exposure']['resume_boundaries'] == 1
    assert report['exposure']['session_boundaries'] == 1
    goals = report['interrupted_goals']
    assert (goals['distinct_parked_items'], goals['parked_ready_when'], goals['active_ready_when']) == (1, 1, 1)
    snapshots = [row['items'][0] for row in goals['state_snapshots'] if row['items']]
    assert [(row['parked_at_cut'], row['parked_cuts']) for row in snapshots] == [(0, 0), (0, 0), (None, None)]
    assert {row['ready_when'] for row in snapshots} == {item['ready_when']}
    assert (goals['parked_recheck_notices'], goals['premise_degraded_notices']) == (1, 1)
    assert goals['successor_recoveries'] == 2
    assert {row['boundary'] for row in goals['carry_opportunities']} == {'session'}
    assert {row['item_id']: row['recovery']['kind'] for row in goals['carry_opportunities']} == {
        'p1': 'resumed', 'p2': 'closed_done'}
    assert {row['premise']: row['earned'] for row in goals['refs'] if row['kind'] == 'source_id'} == {
        'ok': 1, 'unknown': 0}


@pytest.mark.parametrize('second_boundary', ['verified', 'held-back', 'missing-commit', 'mismatched-count',
                                             'changed-items', 'changed-parking-anchor', 'skipped-revision'])
def test_cut_carries_follow_the_latest_successful_boundary(tmp_path, second_boundary):
    campaign = Campaign(tmp_path/'admission')
    actor = 'actor-1'
    parked = dict(id='p1', text='Open the access panel.', status='parked', ready_when='When the light turns green.',
                  abandon_when=None, parked_at_cut=0, progress=dict(decisions=0, rewrites=0, cuts=0), refs=[])
    closed = dict(id='p2', text='Inspect the panel.', closed_as='done', cut_age=0)
    initial = dict(empty_working_state(), revision=1, next_id=3, situation='At the panel.',
                   items=[parked], recent_closed=[closed])
    first_cut = dict(initial, revision=2, cut_count=1, recent_closed=[dict(closed, cut_age=1)],
                     items=[dict(parked, progress=dict(decisions=0, rewrites=0, cuts=1))])
    second_cut = dict(first_cut, revision=3, cut_count=2, recent_closed=[],
                      items=[dict(parked, progress=dict(decisions=0, rewrites=0, cuts=2))])
    campaign.board('working-state.json', initial)
    campaign.turn(actor, 'request-1')
    parent = campaign.commit(actor, None, first_cut, cause='cut')
    campaign.turn(actor, 'request-2', cut='cut', board=first_cut)
    current = first_cut
    if second_boundary not in {'held-back', 'missing-commit'}:
        if second_boundary == 'changed-items':
            second_cut = dict(second_cut, items=[dict(second_cut['items'][0], text='Replace the panel.')])
        if second_boundary == 'changed-parking-anchor':
            second_cut = dict(second_cut, items=[dict(second_cut['items'][0], parked_at_cut=2)])
        if second_boundary == 'skipped-revision':
            second_cut = dict(second_cut, revision=4)
        parent = campaign.commit(actor, None, second_cut, parent=parent, cause='cut')
        current = second_cut
    marker = dict(second_cut, cut_count=3) if second_boundary == 'mismatched-count' else second_cut
    campaign.turn(actor, 'request-3', cut='held-back' if second_boundary == 'held-back' else 'cut', board=marker)
    resumed = dict(current, revision=current['revision'] + 1,
                   items=[dict(current['items'][0], status='active', parked_at_cut=None)])
    campaign.commit(actor, 'request-3', resumed, parent=parent)

    report = endurance_eval.evaluate([campaign.seal()])
    assert report['schema'] == 'endurance-eval/3'
    goals = report['interrupted_goals']
    carries = goals['carry_opportunities']
    expected = [('request-1', 'request-2')]
    if second_boundary == 'verified':
        expected.append(('request-2', 'request-3'))
    assert [(row['before']['request_id'], row['successor']['request_id']) for row in carries] == expected
    assert all(row['item_id'] == 'p1' and row['boundary'] == 'context-cut'
               and row['before']['trace_line'] < row['successor']['trace_line'] for row in carries)
    recoveries = [row for row in carries if row['recovery'] is not None]
    if second_boundary in {'verified', 'held-back'}:
        assert recoveries == [carries[-1]]
        assert recoveries[0]['recovery']['kind'] == 'resumed'
        assert recoveries[0]['recovery']['at']['request_id'] == 'request-3'
    else:
        assert not recoveries
    assert goals['successor_recoveries'] == len(recoveries)
    cuts = 1 if second_boundary in {'held-back', 'missing-commit'} else 2
    assert (goals['update_plan_commits'], goals['cut_commits'], len(goals['state_snapshots'])) == (1, cuts, 2 + cuts)
    if second_boundary == 'verified':
        assert [(row['items'][0]['parked_at_cut'], row['items'][0]['parked_cuts'])
                for row in goals['state_snapshots']] == [(0, 0), (0, 1), (0, 2), (None, None)]
    assert f'1 `update_plan` commits and {cuts} mechanical cut commits' in endurance_eval.markdown(report)


def test_intra_session_actor_handoff_carries_and_recovers(tmp_path):
    campaign = Campaign(tmp_path/'admission')
    item = dict(id='p1', text='Open the access panel.', status='parked', ready_when='When the light turns green.',
                abandon_when=None, parked_at_cut=0, progress=dict(decisions=0, rewrites=0, cuts=0), refs=[])
    initial = dict(empty_working_state(), revision=1, next_id=2, items=[item])
    resumed = dict(initial, revision=2, items=[dict(item, status='active', parked_at_cut=None)])
    campaign.board('working-state.json', initial)
    campaign.turn('actor-1', 'request-1')
    campaign.board('actors/actor-1/working-state-final.json', initial)
    campaign.board('actors/actor-2/working-state.json', initial)
    campaign.turn('actor-2', 'request-1')
    campaign.commit('actor-2', 'request-1', resumed)
    campaign.board('actors/actor-2/working-state-final.json', resumed)

    report = endurance_eval.evaluate([campaign.seal()])
    assert report['exposure']['actor_boundaries'] == 1
    goals = report['interrupted_goals']
    carry, = goals['carry_opportunities']
    assert carry['boundary'] == 'actor'
    assert carry['item_id'] == 'p1'
    assert (carry['before']['actor'], carry['successor']['actor']) == ('actor-1', 'actor-2')
    assert carry['recovery']['kind'] == 'resumed'
    assert carry['recovery']['at']['actor'] == 'actor-2'
    assert goals['successor_recoveries'] == 1


def test_readiness_only_edit_does_not_count_as_carry_progress(tmp_path):
    campaign = Campaign(tmp_path/'admission')
    actor = 'actor-1'
    item = dict(id='p1', text='Open the access panel.', status='active', ready_when=None, abandon_when=None, parked_at_cut=None, progress=dict(decisions=0, rewrites=0, cuts=0), refs=[])
    initial = dict(empty_working_state(), revision=1, next_id=2, items=[item])
    carried = dict(item, progress=dict(decisions=1, rewrites=0, cuts=1))
    cut = dict(initial, revision=2, cut_count=1, active_unchanged_cuts=1, items=[carried])
    advised = dict(carried, ready_when='When the light turns green.', abandon_when='The panel loses power.',
                   progress=dict(decisions=2, rewrites=1, cuts=1))
    ready_edit = dict(cut, revision=3, active_unchanged_cuts=0, items=[advised])
    progressed = dict(ready_edit, revision=4, items=[dict(advised, text='Check the panel latch.',
                                                         progress=dict(decisions=3, rewrites=2, cuts=1))])
    campaign.board('working-state.json', initial)
    campaign.turn(actor, 'request-1')
    parent = campaign.commit(actor, None, cut, cause='cut')
    campaign.turn(actor, 'request-2', cut='cut', board=cut)
    parent = campaign.commit(actor, 'request-2', ready_edit, parent=parent)
    campaign.turn(actor, 'request-3')
    campaign.commit(actor, 'request-3', progressed, parent=parent)

    goals = endurance_eval.evaluate([campaign.seal()])['interrupted_goals']
    carry, = goals['carry_opportunities']
    assert carry['recovery']['kind'] == 'plan_progressed'
    assert carry['recovery']['at']['request_id'] == 'request-3'
    assert (goals['parked_ready_when'], goals['active_ready_when']) == (0, 1)


def test_inherited_source_premises_use_authoritative_local_rows_at_observation(tmp_path):
    campaign = Campaign(tmp_path/'admission')
    actor = 'actor-1'
    campaign.turn(actor, 'request-1')
    campaign.traces[actor][0]['wall_time'] = '1970-01-01T00:16:41Z'
    retained, evicted, future = [campaign.operation(actor, 'request-1') for _ in range(3)]
    missing = f'{campaign.session}-99'
    with campaign.run.store.connection as db:
        db.execute("UPDATE sources SET state='evicted', created_wall=1000, metadata=? WHERE id=?",
                   (json.dumps(dict(state='retained', created_wall=1)), evicted))
    item = dict(id='p1', text='Inspect the panel.', status='active', ready_when=None, abandon_when=None, parked_at_cut=None,
                progress=dict(decisions=0, rewrites=0, cuts=0),
                refs=[dict(kind='source_id', id=identity) for identity in (retained, evicted, future, missing)])
    initial = dict(empty_working_state(), revision=1, next_id=2, items=[item])
    campaign.board('working-state.json', initial)
    campaign.commit(actor, 'request-1', dict(initial, revision=2), wall_time='1970-01-01T00:16:44Z')

    goals = endurance_eval.evaluate([campaign.seal()])['interrupted_goals']
    opening, update = goals['state_snapshots']
    for recorded, future_status in ((opening, 'unknown'), (update, 'ok')):
        refs = recorded['items'][0]['refs']
        assert {ref['id']: ref['premise'] for ref in refs} == {
            retained: 'ok', evicted: 'unknown', future: future_status, missing: 'unknown'}
        assert not any(ref['earned_here'] for ref in refs)

    ref = dict(kind='source_id', id=retained, premise='stale')
    assert endurance_eval._premise(ref, None, {}, None, earned=True) == 'stale'


def test_endurance_cli_rejects_retired_campaign_version_without_mutation(tmp_path, capsys):
    run = tmp_path/'bundle'/'run'
    write(run/'manifest.json', dict(schema='campaign-run/18', session='1' * 32))
    before = snapshot(run)
    markdown = tmp_path/'summary.md'
    assert endurance_eval.main([str(run.parent), '--markdown', str(markdown)]) == 2
    assert 'expected campaign-run/19' in capsys.readouterr().err
    assert snapshot(run) == before
    assert not markdown.exists()


def test_briefing_row_includes_world_situation_articles_in_listed_world_articles():
    class FakeTurn:
        def where(self, line):
            return dict(line=line)

    snapshot = dict(
        repository_id='r' * 40,
        articles=[dict(id='world-art', scope=dict(game='cdda', world=None), lifecycle_state='active',
                       body=[dict(text='World claim', facts=['world-fact'])])],
        facts=[dict(id='world-fact', scope=dict(game='cdda', world=None), lifecycle_state='active', state_key='camp-status')],
    )
    event = dict(
        version='v1',
        printed=dict(world=['world-art'], world_compact=[], leads=[], index=[],
                     article_fact_ids={}, read_ids=dict(world=[], tactical=[]),
                     handbook=[], stale_premises=[]),
    )
    row = endurance_eval._briefing_row(FakeTurn(), 1, event, snapshot, True, set())
    assert len(row['omissions']) == 1
    assert row['omissions'][0]['fact_id'] == 'world-fact'
    assert row['omissions'][0]['listed_world_articles'] == ['world-art']


def test_shown_standalone_facts_counts_world_situation_and_index_rows_like_the_host(tmp_path):
    """Node renders the briefing; Python's count of unfiled facts printed in either section must equal the host's."""
    import subprocess  # noqa: PLC0415
    from tools import campaign_resume  # noqa: PLC0415
    root = campaign_resume.ROOT
    if shutil.which('node') is None or not (root/'tools'/'player_host'/'node_modules').is_dir():
        pytest.skip('node and the installed player-host packages are unavailable')
    script = """
import { fact, article, position } from './tools/player_host/test/host-scenario.mjs';
import { knowledge } from './tools/player_host/test/delivery-scenario.mjs';
import { openingBriefing, validateKnowledge } from './tools/player_host/knowledge.mjs';
const bound = {scope:{game:'example', world:null}, branch_relation:'same'};
const value = {...knowledge('v1'), articles:[], facts:[]};
for (let n = 0; n < 3; n++) {
  value.articles.push(article(`article-${n}`, {body:[{text:`Claim ${n}`, facts:[`filed-${n}`]}], last_confirmed:position(1)}));
  value.facts.push(fact(`filed-${n}`, {...bound, cited_by_articles:[`article-${n}`]}));
}
for (let n = 0; n < 14; n++) value.facts.push(fact(`state-${n}`, {...bound, statement_kind:'state', state_key:`key-${n}`, seen:position(n + 2)}));
for (let n = 0; n < 40; n++) value.facts.push(fact(`plain-${n}`, {tags:[`topic-${n}`], seen:position(n + 20)}));
const briefing = openingBriefing(validateKnowledge(value));
const filed = new Set(value.articles.flatMap(a => a.body.flatMap(c => c.facts)));
const unfiled = new Set(value.facts.map(f => f.id).filter(id => !filed.has(id)));
const shown = [...briefing.printed.world, ...briefing.printed.world_compact, ...briefing.printed.index].filter(id => unfiled.has(id));
console.log(JSON.stringify({value, printed:briefing.printed, text:briefing.text, expected:new Set(shown).size,
  index:briefing.printed.index.length}));
"""
    done = subprocess.run(['node', '--input-type=module', '-e', script], cwd=root, capture_output=True, text=True,
                          timeout=60)
    assert done.returncode == 0, done.stderr[-1500:]
    found = json.loads(done.stdout)
    printed = found['printed']
    # The fixture must put standalone facts in World Situation as well as the Tactical Index.
    assert any(identity.startswith('state-') for identity in printed['world'])
    assert found['expected'] > found['index'] > 0
    # All 24 standalone slots are filled; filed facts, articles and overflow pointers are excluded.
    assert found['expected'] == 24
    assert printed['read_ids']['tactical'] and printed['leads']
    assert not {'filed-0', 'filed-1', 'filed-2'} & (set(printed['world']) | set(printed['index']))
    campaign = Campaign(tmp_path/'admission')
    actor = 'actor-1'
    write(campaign.path/'delivered-knowledge.json', found['value'])
    campaign.turn(actor, 'request-1')
    campaign.event(actor, type='knowledge-delivery', kind='briefing', receiving_player_request_id='request-1',
                   outcome='delivered', version='v1', delivered_knowledge_schema=found['value']['schema'],
                   printed=printed, text=found['text'])
    result = endurance_eval.evaluate([campaign.seal()])
    row = result['briefing_omissions']['briefings'][0]
    assert row['shown_standalone_facts'] == found['expected']
    assert row['printed_counts']['index'] == found['index']


def test_shown_standalone_facts_without_a_snapshot_falls_back_to_the_printed_index():
    printed = dict(world=['a'], index=['b', 'c'])
    assert endurance_eval._shown_standalone_facts(dict(printed=printed), None) == 2
    assert endurance_eval._shown_standalone_facts(dict(index_ids=['x']), None) == 1
    snapshot = dict(facts=[dict(id='a'), dict(id='b'), dict(id='f')],
                    articles=[dict(body=[dict(facts=['f'])])])
    assert endurance_eval._shown_standalone_facts(dict(printed=dict(world=['a', 'f'], index=['b'])), snapshot) == 2


def test_shown_standalone_facts_counts_compact_world_rows_but_not_articles_or_pointers():
    snapshot = dict(facts=[dict(id=name) for name in ('a', 'c', 'i', 'f', 'p')],
                    articles=[dict(id='art', body=[dict(facts=['f'])])])
    printed = dict(world=['a', 'art'], world_compact=['c', 'f'], index=['i'], leads=['art'],
                   read_ids=dict(world=['p'], tactical=[]))
    assert endurance_eval._shown_standalone_facts(dict(printed=printed), snapshot) == 3


def test_archived_player_host_18_uses_frozen_working_state_and_current_delivery_reader(tmp_path):
    """An indexed player-host/18 session combines frozen player-working-state/4 with current delivered-knowledge/7."""
    session = 'd0895e9bf0bd45ac8bde22ce7978a84c'
    campaign = Campaign(tmp_path/'attempt2-archive', session=session)
    manifest = json.loads((campaign.path/'manifest.json').read_text())
    actor = 'actor-1'
    opening = dict(schema='player-working-state/4', cut_count=0, revision=0, next_id=1, aim=None,
                   situation='', episode=None, items=[], recent_closed=[])
    raw = canonical(opening).encode()
    bindings = {'working-state.json': hashlib.sha256(raw).hexdigest()}
    actor_dir = campaign.path/'actors'/actor
    actor_dir.mkdir(parents=True)
    write(campaign.path/'manifest.json', dict(manifest, context={}, files=bindings))
    write(actor_dir/'frozen.json', dict(schema='player-host-inputs/8', session=session, actor_id=actor, files=bindings))
    (campaign.path/'working-state.json').write_bytes(raw)
    (actor_dir/'working-state.json').write_bytes(raw)
    campaign.traces[actor] = [dict(type='host-start', schema='player-host/18', telemetry_version=18,
                                   session=session, actor_id=actor)]
    campaign.turn(actor, 'request-1')
    # delivered-knowledge/7 carries typed `printed` IDs without a redacted `text` envelope.
    printed = dict(world=['fact-a'], world_compact=[], leads=[], index=['fact-b'],
                   article_fact_ids={}, read_ids=dict(world=[], tactical=[]), handbook=[], stale_premises=[])
    campaign.event(actor, type='knowledge-delivery', kind='briefing', receiving_player_request_id='request-1',
                   outcome='delivered', version='v1', delivered_knowledge_schema='delivered-knowledge/7',
                   printed=printed)
    updated = dict(opening, revision=1, aim='Hold position until dawn.')
    state_sha = hashlib.sha256(canonical(updated).encode()).hexdigest()
    record = dict(session=session, actor=actor, ordinal=1, parent_sha256=None, cause='update_plan',
                  request_id='request-1', tool_call_id='call-1', state_sha256=state_sha, state=updated)
    raw_commit = canonical(record).encode()
    commits = campaign.path/'working-state-commits'
    commits.mkdir()
    (commits/'v1.json').write_bytes(raw_commit)
    campaign.event(actor, type='working-state-commit', actor_id=actor, ordinal=1, cause='update_plan',
                   request_id='request-1', tool_call_id='call-1', state_sha256=state_sha,
                   commit_sha256=hashlib.sha256(raw_commit).hexdigest())
    campaign.operation(actor, 'request-1', PRESS, clock='Spring, day 61 8:00:00 AM')
    campaign.event(actor, type='player-finish', request_id='request-1', working_state_sha256=state_sha)
    (actor_dir/'working-state-final.json').write_bytes(canonical(updated).encode())
    result = endurance_eval.evaluate([campaign.seal()])
    assert result['sessions'][0]['session'] == session
    assert result['exposure']['hands_on_decisions'] == 1
    assert result['interrupted_goals']['update_plan_commits'] == 1
    assert result['briefing_omissions']['briefings'][0]['printed_counts']['world'] == 1
    assert result['briefing_omissions']['briefings'][0]['printed_counts']['index'] == 1
