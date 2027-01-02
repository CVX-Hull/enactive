"""The live runner uses only pinned delivery settings and broker capabilities."""
import json
from pathlib import Path
import subprocess
from threading import Lock
from types import SimpleNamespace

import pytest

from harness.jsonio import file_sha256
from harness.player.knowledge import Knowledge
from harness.trace.projection import _arguments, _session_labels
from harness.watch_terminal import write_watch_start_atomic
from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder, build_two_world_two_lineage_repo, position
from tests.test_campaign_run import CLAIM, COMMIT, SESSION, package
from tools.curator_host import live_runner
from tools.knowledge_export import published


@pytest.mark.parametrize(('run_state', 'stop'), [('completed', None), ('broker-revoked', 'broker-revoked'),
                                                 ('broker-refusal', live_runner.SPEND_REFUSED)])
def test_session_reports_provider_and_broker_outcomes(run_state, stop):
    summary = dict(sandbox=dict(stopped='provider-error', survivors=[]), session_id='fixture',
                   session_state='aborted', run_state=run_state, host_reported_cost_usd='0')
    outcome = live_runner._outcome(summary)
    assert outcome.provider_error is True and outcome.stop == stop


def launch_record(run):
    write_watch_start_atomic(run, dict(schema='campaign-watch-start/5', session=SESSION, claim_id=CLAIM,
        source_commit=COMMIT, manifest_sha256=file_sha256(run / 'manifest.json'), viewer_port=12345))


def test_live_delivery_uses_verified_context_and_blinds_positions(tmp_path):
    fixture = build_two_world_two_lineage_repo(tmp_path / 'repository')
    world, lineage = fixture['worlds'][0], fixture['lineages'][0]
    context = {'ruleset': 'standard', 'difficulty': 'hard'}
    run, manifest = package(tmp_path, world=world, lineage=lineage, context=context, live=True)
    launch_record(run)
    assert manifest['schema'] == 'campaign-run/20'
    labels = _session_labels(run, SESSION)
    assert labels['world'] == world and labels['lineage'] == lineage and labels['context'] == context
    assert live_runner.delivery_target(run, root=tmp_path) == (True, world, lineage, context, SESSION)
    version = fixture['version']
    runner = SimpleNamespace(lock=Lock(), confirmed_numbers=[int(version[1:])], last_hygiene_version=None,
                             covered_prefix=lambda: dict(end=None, restore=None))
    out = tmp_path / 'runner'
    out.mkdir()
    live_runner.Delivery(out, fixture['repo_path'], world, session=SESSION, lineage=lineage, context=context)(runner)
    path = out / 'delivered' / f'{version}.json'
    delivered = Knowledge(path)
    assert delivered.read('hard-only-rule', by='id')['resolution'] == 'current'
    assert delivered.read('alpha-crate', by='id')['records'][0]['branch_relation'] == 'same'
    for label in (*fixture['worlds'], *fixture['lineages'], *fixture['session_names'].values()):
        assert label.encode() not in path.read_bytes()
    assert delivered.value['coverage']['session'].startswith('s')

    with (run / 'manifest.json').open('ab') as stream:
        stream.write(b'\n')
    with pytest.raises(ValueError, match='manifest_sha256'):
        live_runner.delivery_target(run, root=tmp_path)


@pytest.mark.parametrize('context', [{'game': 'reserved'}, {'world': 'reserved'}, {'Upper': 'bad'}, {'axis': 'é'}])
def test_invalid_target_context_is_refused_by_live_and_trace_readers(tmp_path, context):
    run, manifest = package(tmp_path, live=True)
    (run / 'manifest.json').write_text(json.dumps(dict(manifest, context=context)))
    launch_record(run)
    with pytest.raises(ValueError, match='Invalid campaign context'):
        live_runner.delivery_target(run, root=tmp_path)
    projected = _session_labels(run, SESSION)
    assert projected['context'] == {} and projected['label_check'] == 'manifest-schema'


def test_trace_keeps_the_read_identifier_mode():
    assert _arguments('player_knowledge_read', dict(id_or_title='fact', by='id', operator='private')) == dict(
        id_or_title='fact', by='id')


@pytest.mark.parametrize('extra', [dict(cap_usd='1'), dict(session_cap_usd='0.5'),
                                  dict(hygiene=dict(pass_cap_usd='0.2')), dict(hygiene=dict(max_spend_share='0.1'))])
def test_runner_rejects_retired_spend_fields(tmp_path, extra):
    path = tmp_path / 'runner.json'
    value = dict(schema='curator-runner-config/5', arm='terra', knowledge_root=str(tmp_path / 'state/knowledge' / 'stand-in'))
    path.write_text(json.dumps(value | extra))
    with pytest.raises(live_runner.ConfigError):
        live_runner.read_config(path, tmp_path)
    path.write_text(json.dumps(value))
    settings = live_runner.read_config(path, tmp_path)
    assert settings['host']['wall_seconds'] == 1800
    assert not {'cap', 'session_cap'} & set(settings)


def test_session_passes_supervisor_capability_and_bounded_window_to_current_host(tmp_path, monkeypatch):
    path = tmp_path / 'runner.json'
    path.write_text(json.dumps(dict(schema='curator-runner-config/5', arm='terra',
        knowledge_root=str(tmp_path / 'state/knowledge' / 'stand-in'), upstream='http://127.0.0.1:12345')))
    config = live_runner.read_config(path, tmp_path)
    broker = 'http://127.0.0.1:12345/cap/' + 'a' * 64
    sessions = live_runner.Sessions(tmp_path / 'runner', config, object(), broker)
    monkeypatch.setattr(live_runner.host_runtime, 'host_tools', lambda: object())
    seen = []

    def run_one(**kwargs):
        seen.append(kwargs)
        return dict(run_state='completed', session_state='sealed')

    monkeypatch.setattr(live_runner.host_runtime, 'run_one', run_one)
    window = live_runner.Window('run', 'actor-1', 100, 101)
    outcome = sessions(SimpleNamespace(directory=Path('run')), window, 'actor-1-100-101-fixture')
    assert outcome.state == 'sealed' and outcome.stop is None
    call, = seen
    assert call['broker_url'] == broker and call['window'] == window
    assert call['model_config']['schema'] == 'curator-host/3'
    assert not {'budget_usd', 'api_key'} & set(call['model_config'])


def test_live_delivery_exports_hygiene_then_a_later_ingestion(tmp_path):
    from harness.curator.knowledge import Repository

    root = tmp_path/'knowledge'
    fixture = build_two_world_two_lineage_repo(root)
    world, lineage = fixture['worlds'][0], fixture['lineages'][0]
    repo = Repository(fixture['repo_path'].parent, fixture['repo_path'].name)
    hygiene = fixture['version']
    files = repo.snapshot(hygiene)
    coverage = json.loads(files['coverage.json'])
    coverage['last_step'] = 42
    ingestion = repo.commit_snapshot(files | {'coverage.json': json.dumps(coverage).encode()},
                                     'Publish more admission evidence\n\ntrace-sessions: []')
    runner = SimpleNamespace(lock=Lock(), confirmed_numbers=[], last_hygiene_version=int(hygiene[1:]),
                             covered_prefix=lambda: dict(end=None, restore=None))
    directory = tmp_path/'curator'
    directory.mkdir()
    delivery = live_runner.Delivery(directory, repo.path, world, session=SESSION, lineage=lineage)
    delivery(runner)
    runner.confirmed_numbers.append(int(ingestion[1:]))
    delivery(runner)
    assert Knowledge(directory/'delivered'/f'{hygiene}.json')
    assert Knowledge(directory/'delivered'/f'{ingestion}.json')



# R-REGRESSION: atomic relay evidence must join the confirmed endpoint across process boundaries.
def test_poll_delivery_snapshot_joins_only_the_confirmed_endpoint(tmp_path):
    from tools.campaign_player import COVERAGE_ENTRY_SCHEMA, CoverageDelivery

    fixture = build_two_world_two_lineage_repo(tmp_path / 'repository')
    version = fixture['version']
    actor, operation = 'actor-1', 'a' * 32
    endpoint = dict(actor_id=actor, operation_id=operation, version=version)
    current = dict(end=dict(actor_id=actor, op_seq=3, operation=operation), restore=None)
    runner = SimpleNamespace(lock=Lock(), confirmed_numbers=[int(version[1:])], last_hygiene_version=None,
        covered_prefix=lambda: current, confirmation=(version, 100.),
        clock=SimpleNamespace(time=lambda: 101.))
    delivery = live_runner.Delivery(tmp_path, fixture['repo_path'], fixture['worlds'][0], session=SESSION,
                                   lineage=fixture['lineages'][0])
    delivery(runner)
    assert delivery.snapshot(runner)['export_ready_wall'] == 101.
    relay = CoverageDelivery(delivery.relay, SESSION)
    relay.list_ready([dict(endpoint, schema=COVERAGE_ENTRY_SCHEMA, restored=False)], 102.)
    relay.host_event(dict(endpoint, stage='staged', milestone_wall=103.))
    relay.host_event(dict(endpoint, stage='adopted', milestone_wall=104.,
                          request_id='request-4', ops_uncovered_at_request_start=2, private_text='withheld'))
    snapshot = delivery.snapshot(runner)
    assert [snapshot[k] for k in ('confirmed_wall', 'export_ready_wall', 'driver_list_ready_wall',
                                  'host_staged_wall', 'host_adopted_wall')] == list(range(100, 105))
    assert snapshot['host_adopted_request_id'] == 'request-4' and snapshot['ops_uncovered_at_request_start'] == 2
    assert b'private_text' not in delivery.relay.read_bytes()
    current['end'] = dict(current['end'], operation='b' * 32)
    assert delivery.snapshot(runner)['host_adopted_wall'] is None

    # Restore milestones: non-numeric restore wall becomes None, and stale earlier restore timestamps are ignored.
    current['restore'] = dict(seq=2, wall='unknown', target_version=0)
    assert delivery.snapshot(runner)['restore_wall'] is None
    relay.list_ready([dict(schema=COVERAGE_ENTRY_SCHEMA, session=SESSION, actor=None, actor_id=None,
                           operation_id=None, version=None, restored=True)], 150.)
    relay.host_event(dict(actor_id=actor, stage='restored', milestone_wall=155.))
    current['restore'] = dict(seq=3, wall=200., target_version=0)
    stale_restore = delivery.snapshot(runner)
    assert stale_restore['restore_wall'] == 200.
    assert stale_restore['restore_list_ready_wall'] is None and stale_restore['host_restored_wall'] is None
    relay.list_ready([dict(schema=COVERAGE_ENTRY_SCHEMA, session=SESSION, actor=None, actor_id=None,
                           operation_id=None, version=None, restored=True)], 205.)
    relay.host_event(dict(actor_id=actor, stage='restored', milestone_wall=210.))
    fresh_restore = delivery.snapshot(runner)
    assert fresh_restore['restore_list_ready_wall'] == 205. and fresh_restore['host_restored_wall'] == 210.


def test_export_git_process_count_is_bounded_across_historical_snapshots(tmp_path, monkeypatch):
    from harness.curator import knowledge

    builder = SyntheticKnowledgeBuilder(tmp_path/'repository')
    for number in range(1, 13):
        session = f'run-{number}'
        lineage = f'branch-{number}'
        sid = f'{number:032x}'
        fork = None if number == 1 else dict(parent=f'branch-{number-1}',
            fork_at=position(f'run-{number-1}', 1, order_index=number-1), fork_version=builder.version)
        builder.add_session(sid, session, world='field', lineage=lineage, branch=fork)
        frame = builder.add_frame(sid, 1, 1)
        builder.records.append(builder.make_fact(fact_id=f'fact-{number}', text=f'Marker {number} is visible.',
            citations=[frame], published_in=builder.next_version(), session='curator', bind_world=True))
        builder.commit_version(coverage_session=session, last_step=1)

    commands = []

    def count(run):
        def counted(args, **kwargs):
            commands.append(tuple(args[1 + len(knowledge.IDENTITY):]))
            return run(args, **kwargs)
        return counted

    monkeypatch.setattr(knowledge, 'subprocess', SimpleNamespace(
        run=count(subprocess.run), Popen=count(subprocess.Popen), PIPE=subprocess.PIPE, DEVNULL=subprocess.DEVNULL))
    for number in (1, 12):
        commands.clear()
        value = published(builder.path, f'v{number}', world='field', lineage=f'branch-{number}')
        assert len(value['facts']) == number  # Each inherited fact needs its own historical snapshot.
        assert len(commands) == 6
        assert [args[0] for args in commands] == [
            'rev-parse', 'rev-parse', 'rev-parse', 'for-each-ref', 'cat-file', 'cat-file',
        ]
