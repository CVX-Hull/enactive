"""Offline Wave 2 replay through the curator gate, host, evaluator, and spectator.

The provider and mechanical tools are scripted stand-ins. The exported knowledge,
host telemetry, and curator-safe projections are produced by the real readers.
"""
from __future__ import annotations

from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

import pytest
from tests.test_viewer_api import TestClient

from harness.computer.store import SessionStore

from harness.curator import gate, sandbox
from harness.curator.check import current
from harness.curator.knowledge import Repository
from harness.curator.proxy import Price
from harness.curator.runner import Runner, Settings, TagLook, staged
from harness.evaluation.cdda import CddaBinding
from harness.evaluation.core.pipeline import evaluate
from harness.trace.sidecar import validate as validate_container
from harness.viewer.app import create_app
from harness.viewer.catalog import Catalog
from harness.viewer.frame import FrameSources
from tests import curator_stand_in
from tests.curator_stand_in import StandIn
from tests.curator_trace import SESSION_ID, LiveWriter, record_package
from tests.test_viewer_api import FakeBinding, data_directory
from tools import host_analysis, knowledge_export
from tools.curator_host import groom, live_runner, shadow

ROOT = Path(__file__).resolve().parents[1]
REPLAY_SCRIPT = ROOT / 'tests' / 'fixtures' / 'combined_rehearsal_replay.mjs'
PLAYER_HOST_READY = shutil.which('node') is not None and (ROOT / 'tools' / 'player_host' / 'node_modules').is_dir()
CURATOR_HOST_READY = (
    platform.system() == 'Darwin'
    and Path(sandbox.SANDBOX_EXEC).exists()
    and shutil.which('node') is not None
    and (shadow.HOST_DIR / 'node_modules').is_dir()
)
ACTOR_ID = '3' * 32


def _submit(repo: Repository, work: Path, name: str, frames: list[str], changes: list[dict], *,
            session_kind: str = 'admission', from_drafts: list[str] | None = None,
            last_step: int = 2) -> dict:
    sub_dir = work / name
    sub_dir.mkdir(parents=True, exist_ok=True)
    submission = dict(schema='curator-submission/4', base_version=repo.published(), summary=name, changes=changes)
    if from_drafts:
        submission['from_drafts'] = from_drafts
    (sub_dir / 'submission.json').write_text(json.dumps(submission))
    positions = {
        frame: dict(session='rehearsal-source', actor='001', step=index, order=[1, '001', index])
        for index, frame in enumerate(frames, 1)
    }
    labels = {SESSION_ID: dict(name='rehearsal-source', world='rehearsal-world', lineage='rehearsal-main', admission=1, context=dict(ruleset='standard'))}
    coverage = dict(schema='curator-coverage/2', session='rehearsal-source', actor='001', last_step=last_step)
    result = gate.gate(repo, sub_dir, session_id=f'sess-{name}', window_frames=positions,
                       coverage=coverage, session_kind=session_kind, session_labels=labels)
    assert result['status'] == 'published', result['diagnostics']
    return result


@pytest.mark.skipif(not PLAYER_HOST_READY, reason='requires node and tools/player_host/node_modules')
def test_wave2_gate_host_evaluator_and_spectator_rehearsal(tmp_path, monkeypatch):
    # 1. Build a real `curator-knowledge/6` repository exercising `curator-submission/4`:
    #    `add_fact`, `add_article`, `edit_article`, `remap_citations`, `retire_fact`.
    frames = [f'{SESSION_ID}-{1000 + i}' for i in range(1, 5)]

    repo = Repository(tmp_path / 'knowledge', shadow.GAME)
    repo.ensure()
    sub_work = tmp_path / 'submissions'

    def reserve_note(identity, text):
        return dict(schema='curator-fact/7', record='fact', id=identity,
                    statement_kind='observation', tags=['reserve'], text=text,
                    scope=dict(ruleset='standard'), binds=['world'], links=[], citations=[frames[0]])

    _submit(repo, sub_work, 'sub-v1', frames, [
        dict(op='add_fact', fact=reserve_note('reserve-old', 'A blue can is visible.')),
        dict(op='add_fact', fact=reserve_note('crate-old', 'An ochre crate was visible.')),
        dict(op='add_fact', fact=reserve_note('crate-private-origin', 'A second container was visible.')),
        dict(op='add_fact', fact=dict(
            schema='curator-fact/7', record='fact', id='fact-boil-old', statement_kind='observation',
            subject='Purify water', tags=['water'], text='Boiling river water in a pot purifies dirty water.',
            scope=dict(ruleset='standard'), links=[], citations=[frames[0]])),
        dict(op='add_fact', fact=dict(
            schema='curator-fact/7', record='fact', id='fact-clean-water', statement_kind='observation',
            subject='Clean water container', tags=['water'], text='Store purified water inside sealed jugs.',
            scope=dict(ruleset='standard'), links=[], citations=[frames[1]])),
        dict(op='add_article', article=dict(
            schema='curator-fact/7', record='article', slug='water-purification', tags=['water'],
            title='Water Purification', lead='Boil dirty river water before drinking.',
            body=[dict(text='Purify water by boiling river water in a metal pot.', facts=['fact-boil-old'])],
            links=[])),
    ], from_drafts=['draft-water-01'])
    assert repo.published() == 'v1'

    # Publish both replacement shapes before the opening snapshot.
    _submit(repo, sub_work, 'sub-v2', frames, [
        dict(op='supersede_fact', ids=['reserve-old'], reason_kind='restated',
             fact=dict(reserve_note('reserve-current', 'A blue can is visible.'), tags=['reserve', 'can'])),
        dict(op='supersede_fact', ids=['crate-old', 'crate-private-origin'], reason_kind='restated',
             fact=reserve_note('crate-current', 'Two containers are visible.')),
    ])
    assert repo.published() == 'v2'

    # A later correction leaves a stale article citation for grooming to repair.
    _submit(repo, sub_work, 'sub-v3', frames, [
        dict(op='supersede_fact', ids=['fact-boil-old'], reason_kind='restated', fact=dict(
            schema='curator-fact/7', record='fact', id='fact-boil-new', statement_kind='observation',
            subject='Purify water', tags=['water'], text='Boil dirty river water over fire for five minutes.',
            scope=dict(ruleset='standard'), links=[], citations=[frames[2]])),
    ])
    assert repo.published() == 'v3'
    assert groom.stale_records(repo, 'v3') == 1

    # Grooming submission clears stale citations via `remap_citations` + `edit_article`.
    _submit(repo, sub_work, 'sub-v4-groom', frames, [
        dict(op='remap_citations', **{'from': ['fact-boil-old'], 'to': 'fact-boil-new', 'in': ['water-purification']}),
        dict(op='edit_article', slug='water-purification',
             set_lead='Boil dirty river water over fire for five minutes before drinking.',
             add_claims=[dict(text='Keep purified water inside sealed jugs.', facts=['fact-clean-water'])]),
    ], session_kind='grooming')
    assert repo.published() == 'v4'
    assert groom.stale_records(repo, 'v4') == 0

    # Verify `#918` proxy reservation bounds against frozen terra prices.
    prices = shadow.load_prices(shadow.DEFAULT_PRICES)
    terra_price = prices[shadow.ARMS['terra'].model]
    assert isinstance(terra_price, Price)
    reservation = terra_price.reservation(120_000, 16_384)
    assert Decimal('0') < reservation < Decimal('5.00')

    # 2. Export the opening v2 delivery and the groomed v4 live update.
    #    under `context={"ruleset": "standard"}`.
    run_dir = tmp_path / 'runs' / 'combined-rehearsal'
    (run_dir / 'actors' / '001').mkdir(parents=True)
    (run_dir / 'actors' / '002').mkdir(parents=True)
    target = dict(world='rehearsal-world', lineage='rehearsal-main', context=dict(ruleset='standard'))
    disclose_old_id = knowledge_export._TargetView.disclose_old_id
    with monkeypatch.context() as withholding:
        withholding.setattr(knowledge_export._TargetView, 'disclose_old_id',
            lambda view, row, live, withholds: row['id'] != 'crate-private-origin'
            and disclose_old_id(view, row, live, withholds))
        v2_export = knowledge_export.published(repo, 'v2', **target)
        v4_export = knowledge_export.published(repo, 'v4', **target)
    assert v2_export['schema'] == v4_export['schema'] == 'delivered-knowledge/5'
    assert v4_export['history']['replaced']['reserve-old']['premise'] == 'ok'
    assert v4_export['history']['replaced']['crate-old'] == dict(reason='restated', by=['crate-current'], premise='uncertain')
    assert 'crate-private-origin' not in json.dumps(v4_export)
    v2_bytes = (json.dumps(v2_export) + '\n').encode('utf-8')
    (run_dir / 'delivered-knowledge.json').write_bytes(v2_bytes)
    (run_dir / 'actors' / '001' / 'delivered-knowledge.json').write_bytes(v2_bytes)
    (run_dir / 'actors' / '002' / 'delivered-knowledge.json').write_bytes(v2_bytes)
    v4_path = tmp_path / 'v4-update.json'
    v4_path.write_text(json.dumps(v4_export) + '\n')

    # 3. Run two real Node `player-host/14` actors in place over real Python MCP (`player-knowledge/5`).
    completed = subprocess.run(
        ['node', str(REPLAY_SCRIPT), str(run_dir), str(v4_path)],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
        env=dict(PATH=os.environ.get('PATH', '/usr/bin:/bin'), LANG='en_US.UTF-8', ENACTIVE_TEST_PYTHON=sys.executable),
    )
    assert completed.returncode == 0, completed.stderr + '\n' + completed.stdout
    rehearsal = json.loads(completed.stdout.strip().splitlines()[-1])

    assert rehearsal['actor1'] == dict(ok=True, reason='external_stop_complete'), rehearsal['actor1']
    assert rehearsal['actor2'] == dict(ok=False, reason='provider-error'), rehearsal['actor2']
    assert rehearsal['host1']['schema'] == 'player-host/14' and rehearsal['host1']['telemetry_version'] == 14
    assert rehearsal['host1']['actor_id'] == ACTOR_ID
    assert rehearsal['host2']['schema'] == 'player-host/14' and rehearsal['host2']['telemetry_version'] == 14
    assert rehearsal['host2']['actor_id'] == '4' * 32
    assert rehearsal['cut_prompt_has_recent_intents'] is True
    assert rehearsal['cut_prompt_has_board'] is True
    assert rehearsal['premises'] == ['ok', 'uncertain']
    assert rehearsal['history_read'] == dict(history=dict(
        version='v2', by='history_id', record_count=1, more=False, outcome='ok'))
    assert rehearsal['unknown_history_read'] == dict(history=dict(
        version='v2', by='history_id', record_count=0, more=False, outcome='ok'))
    assert rehearsal['history_body_reached_player']
    assert rehearsal['reflection'] == [{'outcome': 'discarded', 'reason': 'fenced'}]
    applied_cuts = [c for c in rehearsal['cuts'] if c.get('outcome') == 'cut']
    assert any(c.get('cut_result') == 'best_effort' and c.get('uncovered_turns') == 0 for c in applied_cuts), rehearsal['cuts']
    assert len(rehearsal['tail_notices']) >= 1
    assert len(rehearsal['spend_reserves']) >= 1
    assert [u.get('outcome') for u in rehearsal['actor1_updates']] == ['delivered'], rehearsal['actor1_updates']
    assert [u.get('outcome') for u in rehearsal['actor2_updates']] == ['undelivered'], rehearsal['actor2_updates']

    # 4. Complete `campaign-run/16` run directory with real `player-host-inputs/6` frozen manifests
    #    so evaluator, `spectator-view/5`, and `host_analysis` verify snapshots and inspect both actors.
    manifest = dict(
        schema='campaign-run/16', session=SESSION_ID, source_commit='c' * 40,
        labels=dict(arm='rehearsal', start='S1', scenario='Wilderness / Campground / Survivor',
                    world='rehearsal-world', lineage='rehearsal-main', admission=1),
        context=dict(ruleset='standard'), live_knowledge_updates=True,
        reflection=dict(every_decisions=1, max_requests=1, spend_cap_usd='0.20', timeout_seconds=5),
        spend_limit_usd='2.00', host=dict(argv=['/usr/bin/node']),
    )
    (run_dir / 'manifest.json').write_text(json.dumps(manifest))
    for actor_dir_name, actor_hex in (('001', ACTOR_ID), ('002', '4' * 32)):
        actor_dir = run_dir / 'actors' / actor_dir_name
        (actor_dir / 'actor.json').write_text(json.dumps(dict(actor_id=actor_hex)))
        actual_sha = hashlib.sha256((actor_dir / 'delivered-knowledge.json').read_bytes()).hexdigest()
        (actor_dir / 'frozen.json').write_text(json.dumps(dict(
            schema='player-host-inputs/6', session=SESSION_ID, actor_id=actor_hex,
            finish_reserve_usd='0.50', knowledge_updates='knowledge-updates.jsonl',
            files={'delivered-knowledge.json': actual_sha,
                   'working-state.json': hashlib.sha256((actor_dir / 'working-state.json').read_bytes()).hexdigest()},
        )))
    (run_dir / 'receipt.json').write_text(json.dumps(dict(
        schema='campaign-receipt/8', session=SESSION_ID, source_commit='c' * 40,
        started_wall=1.0, ended_wall=5.0, elapsed_seconds=4.0, outcome='player_external_stop_complete_unassessed',
        native_absence_verified=True, deciding_hosts_quiescent=True, input_authority_revoked=True,
        normal_native_exit_zero=True,
        cleanup=dict(schema='computer-cleanup/1', session=SESSION_ID, native_absence_verified=True,
                     normal_native_exit_zero=True, native=dict(pid=1, pgid=1, returncode=0,
                     process_absent=True, group_absent=True)),
    )))
    # Real sealed `SessionStore` (`computer-session/1`) matching the run's session ID.
    store = SessionStore(run_dir, SESSION_ID, dict(max_inputs=100, max_requests=100, max_frames=100, max_bytes=10**7),
                         time.monotonic() + 3600)
    store.close()

    # 5. Prepare `#464` read-only curator drafts dir + gate journal + `curator-boundary-grooming/2` receipt.
    drafts_root = tmp_path / 'curator-drafts-source'
    draft_dir = drafts_root / 'drafts' / 'draft-water-01'
    draft_dir.mkdir(parents=True)
    draft_manifest = dict(
        schema='container-manifest/1', id='draft-water-01', kind='draft', owner_role='curator',
        inputs=dict(created_by_session='sess-sub-v1'), pinned={}, budgets=dict(max_bytes=4096),
        lifecycle=dict(state='open', untouched_sessions=0, last_touched_session='sess-sub-v1'),
        provenance=dict(sessions=['sess-sub-v1']),
        retention=dict(policy='stale after untouched sessions'),
    )
    validate_container(draft_manifest)
    (draft_dir / 'manifest.json').write_text(json.dumps(draft_manifest))
    grooming_receipt = tmp_path / 'grooming-summary.json'
    grooming_receipt.write_text(json.dumps(dict(
        schema='curator-boundary-grooming/2', run=SESSION_ID, knowledge_root=str(repo.path.parent),
        status='completed', reason=None, published_before='v3', published_after='v4',
        stale_records=0, cap_usd='2.50', cost_usd='0', session_state='sealed',
        verdicts=[dict(status='published', version='v4')],
        proxy=dict(settled=True, revoked=False, breaches=0), sandbox=dict(survivors=[]), summary=None,
    )))

    # 6. Evaluate and verify `spectator-view/5` (`#464` + `#957` + `"undelivered"`) and `tools.host_analysis`.
    eval_root = tmp_path / 'evaluations'
    evaluate(run_dir, FakeBinding(), eval_root, created_wall=1.0)
    frames_cfg = FrameSources(
        curator_results=(('rehearsal-gate', repo.state / 'gate.jsonl'),),
        curator_drafts=(('rehearsal-drafts', drafts_root),),
        curator_grooming=grooming_receipt,
    )
    client = TestClient(create_app(
        Catalog(eval_root, (run_dir.parent,), data_dir=data_directory(tmp_path)),
        frame_sources=frames_cfg,
    ))

    # `#957` summary, feed, telemetry, and knowledge compact hits.
    summary_resp = client.get(f'/api/view/run/{SESSION_ID}/summary')
    assert summary_resp.status_code == 200
    summary_body = summary_resp.json()
    assert summary_body['schema'] == 'spectator-view/5'
    host = summary_body['host_telemetry']
    assert host['context_cuts']['applied'] >= 1
    assert host['context_cuts']['by_result']['best_effort'] >= 1
    assert host['context_cuts']['latest']['cut_result'] == 'best_effort'
    assert host['spend_reserve_reached']['count'] >= 1
    assert host['tail_notices']['count'] >= 1
    assert summary_body['boundary_grooming']['source_status'] == 'available'
    assert summary_body['boundary_grooming']['status'] == 'completed'

    feed_items = client.get(f'/api/view/run/{SESSION_ID}/feed').json()['items']
    assert any(i['entry_kind'] == 'context_cut' and i.get('cut_result') == 'best_effort' for i in feed_items)
    assert any(i['entry_kind'] == 'knowledge_delivery' and i.get('outcome') == 'undelivered' for i in feed_items)
    assert any(i['entry_kind'] == 'knowledge_delivery' and i.get('outcome') == 'delivered' for i in feed_items)

    telem = client.get(f'/api/view/run/{SESSION_ID}/telemetry').json()
    assert any(c.get('cut_result') == 'best_effort' for c in telem['cuts'])
    assert len(telem['spend_reserve_reached']) >= 1 and telem['tail_notices']['count'] >= 1

    knowledge_page = client.get(f'/api/view/run/{SESSION_ID}/knowledge', params=dict(actor=ACTOR_ID)).json()
    assert knowledge_page['snapshot_status'] == 'verified'
    assert knowledge_page['snapshot']['version'] == 'v2'
    query_calls = [c for c in knowledge_page['calls'] if c['tool'] == 'player_knowledge_query']
    read_calls = [c for c in knowledge_page['calls'] if c['tool'] == 'player_knowledge_read']
    assert len(query_calls) == 1 and query_calls[0]['returned_hits'], query_calls
    hit_ids = [h['id'] for h in query_calls[0]['returned_hits']]
    assert 'water-purification' in hit_ids, hit_ids
    article_hit = next(h for h in query_calls[0]['returned_hits'] if h['id'] == 'water-purification')
    assert article_hit['kind'] == 'article' and article_hit['via'] in ('match', 'hop') and article_hit['snippet']
    assert sum(c.get('returned_ids') == ['water-purification'] for c in read_calls) == 1

    # `#464` curator draft & gate views + API-scoped JSON 404/405 envelopes.
    draft_sources = client.get('/api/view/curator-sources/draft-sources').json()
    assert draft_sources['schema'] == 'spectator-view/5'
    assert [i['label'] for i in draft_sources['items']] == ['rehearsal-drafts']
    drafts_body = client.get('/api/view/curator-sources/drafts', params=dict(source='rehearsal-drafts')).json()
    assert drafts_body['schema'] == 'spectator-view/5' and drafts_body['source_status'] == 'available'
    assert [d['id'] for d in drafts_body['items']] == ['draft-water-01']
    gate_results = client.get('/api/view/curator-sources/results', params=dict(source='rehearsal-gate')).json()
    assert gate_results['schema'] == 'spectator-view/5' and gate_results['source_status'] == 'available'
    assert any('draft-water-01' in (r.get('from_drafts') or ()) for r in gate_results['items'])

    r404 = client.get('/api/view/does-not-exist')
    assert r404.status_code == 404 and r404.json()['schema'] == 'spectator-view/5' and r404.json()['error'] == 'not_found'
    r405 = client.post('/api/view/runs')
    assert r405.status_code == 405 and r405.json()['schema'] == 'spectator-view/5' and r405.json()['error'] == 'method_not_allowed'

    # `#957` `tools.host_analysis` roll-up on the real `player-host/14` trace, plus `#1026` zero curator leakage.
    from harness.trace import projection
    trace_path = run_dir / 'actors' / '001' / 'host.jsonl'
    analyzed = host_analysis.analyze_trace(trace_path)
    assert analyzed['context_cuts']['by_result']['best_effort'] >= 1
    assert analyzed['spend_reserve_reached']['count'] >= 1
    rolled = host_analysis.host_summary([trace_path])
    assert rolled['selection']['context_cuts']['by_result']['best_effort'] >= 1
    assert rolled['selection']['spend_reserve_reached']['count'] >= 1
    actor_dir = trace_path.parent
    trace = trace_path.read_text()
    assert all(private not in trace for private in ('Ochre crate history', 'crate-private-origin',
                                                     'An ochre crate was visible.', 'Inspect the stove'))
    terminal = rehearsal['finish']
    assert terminal['working_state_sha256'] == hashlib.sha256((actor_dir / 'working-state-final.json').read_bytes()).hexdigest()
    proj_dir = tmp_path / 'projected-trace'
    projection.project([run_dir], proj_dir)
    assert not any(p.name in ('working-state.json', 'working-state-final.json', 'source-index.json')
                   for p in proj_dir.rglob('*'))
    for p in proj_dir.rglob('*'):
        if p.is_file() and p.suffix in ('.json', '.jsonl', '.txt'):
            raw = p.read_text(encoding='utf-8', errors='ignore')
            assert all(private not in raw for private in ('Ochre crate history', 'crate-private-origin',
                                                          'An ochre crate was visible.', 'Inspect the stove')), p


@pytest.mark.skipif(not CURATOR_HOST_READY, reason='requires macOS Seatbelt and tools/curator_host/node_modules')
def test_combined_wave3_boundary_grooming_closeout_with_seatbelt_stand_in(tmp_path, monkeypatch):
    """Run real `tools.curator_host.groom` (`curator-boundary-grooming/2`) under macOS Seatbelt against
    loopback `StandIn` on a `campaign-run/16` run, verifying `validate_submission`, `remap_citations`,
    `edit_article`, stale-citation close-out (`stale_records == 0`), and settled proxy bounds."""
    original_script = curator_stand_in.script

    def rehearsal_script(messages, *args, **kwargs):
        calls = original_script(messages, *args, **kwargs)
        for index, (tool, params) in enumerate(calls or ()):
            if tool != 'write_file' or not params['path'].endswith('/submission.json'):
                continue
            submission = json.loads(params['content'])
            if params['path'].startswith('submissions/grooming/'):
                submission['changes'] = [
                    dict(op='remap_citations', **{'from': ['f1'], 'to': 'f2', 'in': ['guide']}),
                    dict(op='edit_article', slug='guide', set_lead='Updated stand-in lead after grooming.'),
                ]
                calls[index] = (tool, dict(params, content=json.dumps(submission)))
                calls.insert(index + 1, ('validate_submission', {'path': params['path']}))
            else:
                number = int(submission['base_version'][1:]) + 1
                fact = submission['changes'][-1]['fact']
                if number == 1:
                    fact.update(id='f1', text='initial observed control')
                    submission['changes'].append(dict(op='add_article', article=dict(
                        schema='curator-fact/7', record='article', slug='guide', tags=['control'],
                        title='Stand-in guide', lead='Initial stand-in lead.',
                        body=[dict(text='Initial control claim.', facts=['f1'])], links=[],
                    )))
                else:
                    fact.update(id='f2', text='refined observed control')
                    submission['changes'] = [dict(
                        op='supersede_fact', ids=['f1'], reason_kind='restated', fact=fact,
                    )]
                calls[index] = (tool, dict(params, content=json.dumps(submission)))
                calls.insert(index + 1, ('validate_submission', {'path': params['path']}))
            break
        return calls

    monkeypatch.setattr(curator_stand_in, 'script', rehearsal_script)
    runtime, run = tmp_path / 'runtime', tmp_path / 'rehearsal-admission'
    out = runtime / 'grooming'
    knowledge_root = runtime / 'knowledge' / 'cdda'
    with StandIn(cost=0) as stand_in:
        config_path = tmp_path / 'runner-config.json'
        config_path.write_text(json.dumps(dict(
            schema='curator-runner-config/3', knowledge_root=str(knowledge_root), arm='terra',
            service_tier='flex', cap_usd='2.00', session_cap_usd='1.00', upstream=stand_in.url,
            trigger_steps=2, ceiling_steps=2,
            host=dict(max_requests=10, max_output_tokens=4096, wall_seconds=120),
        )))
        config = live_runner.read_config(config_path, runtime)
        assert config['service_tier'] == 'flex' and config['host']['request_timeout_seconds'] == 960
        repo = Repository(config['knowledge_root'], shadow.GAME)
        repo.ensure()
        sessions = live_runner.Sessions(tmp_path / 'runner', config, repo, shadow.LOOPBACK_KEY)
        hygiene_sessions = live_runner.HygieneSessions(tmp_path / 'runner', config, repo, shadow.LOOPBACK_KEY, sessions=sessions)
        with LiveWriter(run) as writer:
            record_package(run, labels=dict(world='rehearsal-world', lineage='rehearsal-lineage', admission=1),
                           context=dict(ruleset='standard'), live=True)
            runner = Runner(tmp_path / 'runner', run.name, snapshot=staged(run), session_call=sessions,
                            hygiene_call=hygiene_sessions,
                            hygiene_check=lambda: dict(triggered=False, digest='d', reasons=[], counts={}),
                            look=TagLook(repo), settings=Settings(trigger_steps=2, ceiling_steps=2, poll_seconds=0.1, watch_seconds=0.1),
                            limits=live_runner.limits(config))
            writer(op='new_actor')
            for expected_version in ('v1', 'v2'):
                for _ in range(2):
                    writer(op='step')
                assert runner.poll()
                assert repo.published() == expected_version
            assert writer(op='close')['wal'] == 0
        status = runner.status()
        assert status['schema'] == 'curator-runner-status/2'
        assert status['limits'] == dict(
            cap_usd='2.00', session_cap_usd='1.00', service_tier='flex', flex_deferral_limit=None,
            hygiene=dict(enabled=True, min_windows=3, max_unexamined_steps=25, pass_cap_usd='0.30',
                         max_spend_share='0.10', max_requests=8, wall_seconds=150, host_wall_seconds=120,
                         max_consecutive_failures=2))
        assert status['failures'] == dict(sessions=0, snapshots=0, hygiene=0, flex_deferrals=0)
        json.dumps(status)  # the status file's content stays JSON-serializable
        # Before grooming, `v2` retired `f1` so `guide` carries 1 stale citation.
        assert groom.stale_records(repo, 'v2') == 1
        # Verify flex tier & prefix-suffix reservation mode reached the proxy ledger.
        ledgers = list((tmp_path / 'runner' / 'sessions').rglob('proxy-ledger.jsonl'))
        assert ledgers and any(
            json.loads(line).get('reservation_mode') == 'prefix-suffix'
            and json.loads(line).get('requested_service_tier') == 'flex'
            for path in ledgers for line in path.read_text().splitlines() if line.strip()
        )
        from tests.test_spend_authorization import envelope
        ledger = envelope(runtime, limit='2')
        assert groom.main(['--run', str(run), '--config', str(config_path), '--runtime-root', str(runtime),
                           '--out', str(out), '--cap-usd', '1.00', '--spend-authorization', 'test']) == 0
        spend = ledger.status()
        reservation, = spend['reservations']
        assert (reservation['lane'], reservation['status'], reservation['charge']) == ('grooming', 'settled', '0')
        assert spend['pending_conservative_usd'] == '0' and not spend['breached']

    summary = json.loads((out / 'grooming-summary.json').read_text())
    assert summary['schema'] == 'curator-boundary-grooming/2'
    assert (summary['status'], summary['reason']) == ('completed', None)
    assert (summary['published_before'], summary['published_after']) == ('v2', 'v3')
    assert summary['stale_records'] == 0
    assert summary['proxy']['settled'] is True and summary['proxy']['breaches'] == 0
    assert Decimal(summary['cost_usd']) == 0
    assert Decimal(summary['proxy']['max_reserved_usd']) > 0
    articles = [a for a in repo.articles('v3') if current(a)]
    assert len(articles) == 1 and articles[0]['lead'] == 'Updated stand-in lead after grooming.'
    assert articles[0]['body'][0]['facts'] == ['f2']

    # Pass the real `tools.curator_host.groom` receipt directly into `spectator-view/5`.
    eval_root = tmp_path / 'seatbelt-evaluations'
    evaluate(run, CddaBinding(), eval_root, created_wall=1.0)
    client = TestClient(create_app(
        Catalog(eval_root, (run.parent,), data_dir=data_directory(tmp_path)),
        frame_sources=FrameSources(curator_grooming=out / 'grooming-summary.json'),
    ))
    viewer_summary = client.get(f'/api/view/run/{SESSION_ID}/summary').json()
    assert viewer_summary['schema'] == 'spectator-view/5'
    assert viewer_summary['boundary_grooming']['source_status'] == 'available'
    assert viewer_summary['boundary_grooming']['status'] == 'completed'
    assert viewer_summary['boundary_grooming']['published_after'] == 'v3'
    assert viewer_summary['boundary_grooming']['stale_records'] == 0



@pytest.mark.skipif(not PLAYER_HOST_READY, reason='requires node and tools/player_host/node_modules')
def test_wave2_provider_replay_exercises_cas_lifecycle_collection_and_reserves():
    # Use the Consumer scenarios unchanged so the offline matrix exercises the exact host
    # race, collection and limit assertions that were frozen with the wire contract.
    completed = subprocess.run(
        ['node', '--test', 'tools/player_host/test/reflection.test.mjs', 'tools/player_host/test/handoff.test.mjs',
         'tools/player_host/test/spend-notice.test.mjs'],
        cwd=ROOT, capture_output=True, text=True, timeout=90,
        env=dict(PATH=os.environ.get('PATH', '/usr/bin:/bin'), LANG='en_US.UTF-8', ENACTIVE_TEST_PYTHON=sys.executable),
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_six_sealed_wave1_admissions_read_at_their_original_versions(tmp_path):
    from harness.evaluation.core import sources
    from harness.evaluation.core.pipeline import _read_opening_knowledge
    from harness.jsonio import file_sha256
    from tools.evidence import default_store, read_index, read_manifest
    from tools.campaign_package import preflight

    archives = {session: entry for session, entry in sources.archive_sessions().items()
                if entry.combination.versions['manifest'] == 'campaign-run/14'}
    assert {entry.run for entry in archives.values()} == {
        'continuous-memory-1060-admission-01',
        *(f'continuous-memory-1060-lineage2-admission-0{i}' for i in (1, 2, 3)),
        *(f'post-wave-s2-validation-1084-admission-0{i}' for i in (1, 2)),
    }
    evidence = default_store()
    if not all((evidence / entry.run / 'run').is_dir() for entry in archives.values()):
        pytest.skip('requires the six sealed #1060 and #1084 evidence bundles')
    index = ROOT / 'data/evidence'
    rows = read_index(index)['studies']
    for session, entry in archives.items():
        assert entry.combination.inputs == ('player-host-inputs/5', 'delivered-knowledge/4', 'player-knowledge/4')
        run = evidence / entry.run / 'run'
        seal = index / f'{entry.run}.sha256'
        assert file_sha256(seal) == rows[entry.run]['manifest_sha256']
        hashes = read_manifest(seal)
        paths = [run / name for name in ('manifest.json', 'receipt.json', 'watch-terminal.json',
                                          'delivered-knowledge.json')]
        traces = sorted(run.glob('actors/*/host.jsonl'))
        for trace in traces:
            paths.extend([trace, trace.with_name('frozen.json')])
        for path in paths:
            assert hashes[path.relative_to(run.parent).as_posix()] == file_sha256(path)
        manifest = sources.read_manifest(run)
        assert sources.archive_entry(manifest) == entry
        assert _read_opening_knowledge(run, manifest)[1] == manifest['files']['delivered-knowledge.json']
        assert sources.read_end_facts(run, manifest).outcome == json.loads((run / 'receipt.json').read_bytes())['outcome']
        for trace in traces:
            with pytest.raises(sources.HostTraceUnsupported):
                sources.read_host(trace, trace.parent.name)
            _, events = sources.read_host(trace, trace.parent.name, entry, session=session)
            assert events[0].fields['schema'] == 'player-host/13' and events[0].fields['telemetry_version'] == 13
        with pytest.raises(sources.EvaluationError):
            sources.archive_entry(dict(manifest, schema='campaign-run/16'))

    # Same bytes are refused by the live package reader at its entry point.
    from unittest.mock import patch
    from tools import campaign_package
    live = tmp_path / '.runtime/computer-sessions/current'
    live.mkdir(parents=True)
    shutil.copyfile(run / 'manifest.json', live / 'manifest.json')
    with patch.object(campaign_package, 'ROOT', tmp_path), pytest.raises(ValueError, match='Unsupported campaign package'):
        preflight(live)
