"""Frozen package and custodian checks with a synthetic target and no paid routes."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from harness.computer.protocol import DEFAULT_STORAGE_POLICY, ControlError
from harness.computer.store import SessionStore
from harness.jsonio import file_sha256
from harness.player.knowledge import empty
from harness.player.source_index import empty_source_index
from harness.trace.stores import DRAIN_REQUEST, read_drain_request
from tools import campaign_package as packages, campaign_run
from tools.campaign_resume import atomic_sidecar
from tools.configure_player_tools import configuration
from tools.knowledge_export import export
from tools.lineage_head import Lineage, lineage_key
from tools.player_working_state import empty_working_state, serialize_working_state

SESSION = 'a' * 32
CLAIM = 'c' * 32
COMMIT = 'f' * 40
CAPS = {'player': 'http://127.0.0.1:12345/cap/' + '1' * 64}


def package(root, *, world='fixture-world', lineage='fixture-lineage', context=None, knowledge=None,
            live=False, seed=None, name='selected', curator=None):
    directory = root / '.runtime/computer-sessions' / name
    directory.mkdir(parents=True)
    for artifact in ('native', 'library', 'options', 'interpreter', 'adapter'):
        (root / artifact).write_bytes(artifact.encode())
    hashes = export(directory, empty() if knowledge is None else knowledge, seed,
                    world=world, lineage=lineage, context=context)
    values = {
        'route.json': dict(schema='player-host/15', reflection=None, endpoint_costs=None, service_tier='default',
            broker_url=CAPS['player'], context_reserve_tokens=200, context_cut=None, request_timeout_seconds=120,
            model=dict(id='fixture', provider='openrouter', baseUrl='https://openrouter.ai/api/v1',
                       contextWindow=1000, maxTokens=100, cost=dict(input=.45, cacheRead=.45, cacheWrite=.45, output=1.8))),
        'mcp-template.json': configuration('@ACTOR_CONFIG@'),
        'context.txt': 'Frozen context',
        'prompt.txt': 'Frozen mission',
        'target.json': dict(argv=[str(root / 'native')], cwd=str(root), env={}),
        'source-index.json': empty_source_index(world, lineage),
    }
    for filename, value in values.items():
        (directory / filename).write_text(value if isinstance(value, str) else json.dumps(value))
    atomic_sidecar(directory / 'working-state.json', serialize_working_state(empty_working_state()))
    key = lineage_key(world, lineage)
    storage = dict(DEFAULT_STORAGE_POLICY)
    recovery = dict(consecutive_failures=3, failures_per_hour=10, backoff_seconds=0)
    finish_up = dict(grace_seconds=60)
    initial = {str(root / 'options'): file_sha256(root / 'options')}
    curator_settings = None
    if curator is not None:
        path = directory / 'curator-runner-config.json'
        atomic_sidecar(path, curator)
        curator_settings = dict(config_sha256=file_sha256(path), drain_seconds=30)
        initial[str(path)] = curator_settings['config_sha256']
    config = dict(schema='lineage-config/1', lineage_key=key, world=world, live_knowledge_updates=live,
                  reflection=None, curator=curator_settings, persistence={}, storage=storage, recovery=recovery,
                  finish_up=finish_up)
    digest = Lineage(root / '.runtime', key).write_config(config)

    def pin(path):
        return dict(path=str(path), sha256=file_sha256(path))

    profile = dict(schema='campaign-run/17', context=context or {}, session=SESSION, source_commit=COMMIT,
        labels=dict(lineage=lineage, world=world),
        files={filename: file_sha256(directory / filename) for filename in (*values, 'delivered-knowledge.json', 'working-state.json')},
        private_files={filename: hashes['private/' + filename] for filename in ('knowledge-full.json', 'units.json')},
        initial_files=initial, native=pin(root / 'native'), library=pin(root / 'library'),
        shared_lock=str(root / '.runtime/bridge/game.lock'), player_store=str(root / 'player.sqlite3'),
        host=dict(argv=[str(root / 'interpreter'), str(root / 'adapter')]), effort='off', port=8766,
        recovery=recovery, finish_up=finish_up, storage=storage, operation_bounds={}, experiment_overlay=None,
        lineage=dict(key=key, config_sha256=digest, parent_checkpoint_sha256=None, claim_id=CLAIM),
        authorization=dict(id='fixture-envelope', policy_sha256='d' * 64))
    write_manifest(directory, profile)
    return directory, profile


def write_manifest(directory, profile):
    (directory / 'manifest.json').write_text(json.dumps(profile))


def rewrite_route(directory, profile, **changes):
    path = directory / 'route.json'
    path.write_text(json.dumps(json.loads(path.read_bytes()) | changes))
    profile['files'][path.name] = file_sha256(path)
    write_manifest(directory, profile)


def git(status=b'', untracked=()):
    def output(argv, **_):
        if argv[1] == 'rev-parse':
            return COMMIT
        if argv[1] == 'status':
            return status
        assert argv[1:4] == ['ls-files', '-z', '--']
        return b''.join(path.encode() + b'\0' for path in argv[4:] if path not in untracked)
    return patch.object(packages.subprocess, 'check_output', side_effect=output)


def validate(directory, root):
    with patch.object(packages, 'ROOT', root), git(), patch.object(packages.subprocess, 'run') as adapter:
        result = packages.preflight(directory)
        assert set(adapter.call_args.kwargs['env']) == {'PATH', 'LANG'}
        assert adapter.call_args.args[0][2:5] == ['validate', '--config', str(directory / 'route.json')]
        return result


@pytest.mark.parametrize('version', [9, 12, 14])
def test_old_routes_are_inert(tmp_path, version):
    directory, profile = package(tmp_path)
    rewrite_route(directory, profile, schema=f'player-host/{version}')
    with patch.object(packages, 'ROOT', tmp_path), git(), patch.object(packages.subprocess, 'run') as validator:
        with pytest.raises(ControlError, match='Unsupported player host'):
            packages.preflight(directory)
        validator.assert_not_called()


@pytest.mark.parametrize('fault', ['dirty', 'untracked', 'spend', 'storage', 'actor-cap', 'admission'])
def test_preflight_rejects_mutation_before_any_adapter(tmp_path, fault):
    directory, profile = package(tmp_path)
    if fault == 'spend':
        profile['spend_limit_usd'] = '10'
    elif fault == 'storage':
        profile['storage']['finish_bytes'] += 1
    elif fault == 'actor-cap':
        profile['max_actors'] = 2
    elif fault == 'admission':
        profile['labels']['admission'] = 1
    write_manifest(directory, profile)
    with patch.object(packages, 'ROOT', tmp_path), git(
            b'M tracked' if fault == 'dirty' else b'', ('adapter',) if fault == 'untracked' else ()),             patch.object(packages.subprocess, 'run') as validator, pytest.raises(ControlError):
        packages.preflight(directory)
    validator.assert_not_called()


def test_save_stream_is_ordered_and_exactly_hash_bound(tmp_path):
    user = tmp_path / 'user'
    user.mkdir()
    (user / 'z').write_bytes(b'z')
    (user / 'a').mkdir()
    (user / 'a' / 'x').write_bytes(b'x')
    run = tmp_path / 'run'
    run.mkdir()
    ref = campaign_run._save_evidence(run, user)
    path = run / ref['ref']
    assert ref['sha256'] == file_sha256(path)
    assert ref['manifest_bytes'] == path.stat().st_size
    assert ref['file_count'] == 2
    assert [json.loads(line)['path'] for line in path.read_bytes().splitlines()] == ['a/x', 'z']
    assert json.loads(path.read_bytes().splitlines()[0])['sha256'] == hashlib.sha256(b'x').hexdigest()


def test_custodian_seals_store_and_references_bounded_driver_and_drain(tmp_path, monkeypatch):
    curator = dict(schema='curator-runner-config/4', arm='terra',
                   knowledge_root=str(tmp_path / '.runtime/knowledge/stand-in'))
    directory, profile = package(tmp_path, curator=curator)
    (directory / 'curator-runner').mkdir()
    (tmp_path / '.runtime/user').mkdir()
    (tmp_path / '.runtime/user/save').write_bytes(b'save')
    target = json.loads((directory / 'target.json').read_bytes())
    route = json.loads((directory / 'route.json').read_bytes())
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    manifest_sha = file_sha256(directory / 'manifest.json')
    lineage.launch_start_two_phase(directory, session=SESSION, claim_id=CLAIM, manifest_sha256=manifest_sha,
                                  viewer_port=12345, source_commit=COMMIT)
    monkeypatch.setattr(campaign_run, 'ROOT', tmp_path)
    monkeypatch.setattr(packages, 'ROOT', tmp_path)
    monkeypatch.setattr(campaign_run, 'preflight', lambda _: (profile, route, target))

    class Target:
        receipt = None
        channel = SimpleNamespace(stopped=Mock(is_set=lambda: True))
        process = SimpleNamespace(pid=44)

        def reserve(self):
            atomic_sidecar(directory / 'started.json', dict(schema='computer-start/2', session=SESSION))

        def start(self):
            return self.channel

        def wait_target(self):
            pass

        def close(self, before_unlock):
            self.receipt = dict(native_absence_verified=True, normal_native_exit_zero=True,
                                native=dict(returncode=0, signals=[]))
            before_unlock(self.receipt)
            return self.receipt

    class Runtime:
        def __init__(self, directory, session, channel, process, *, storage):
            assert storage == profile['storage']
            self.store = SessionStore(directory, session, storage)

        def ready(self, port):
            return dict(schema='computer-ready/2', session=SESSION, pid=44, viewer_url=f'http://127.0.0.1:{port}/')

        def stop(self, _reason):
            pass

        def close(self):
            return self.store.seal_and_close()

    def hosts(*_, diagnostics, **_options):
        diagnostics.update(deciding_hosts_quiescent=True, spend=dict(reported_usd='0', complete=True))
        return dict(schema='player-driver/9', session=SESSION, outcome='orderly_stop', actor_count=1024,
                    board_tip=None, finish_up=None, actor_index_sha256='1' * 64,
                    last_actor=dict(actor_id='actor-1024'), operation_tail=None, settled_through=0)

    def target_factory(*args, storage):
        assert args[4] == Path(profile['shared_lock']) and storage == profile['storage']
        return Target()

    serve = Mock(return_value=(Mock(), Mock()))
    for key, value in dict(OwnedTarget=target_factory, ComputerRuntime=Runtime, Application=Mock(), run_hosts=hosts, serve=serve).items():
        monkeypatch.setattr(campaign_run, key, value)
    receipt = campaign_run.run_campaign(directory, capabilities=CAPS, fence_token='fence',
                                        supervisor_pause_url='http://127.0.0.1:12345/api/pause')
    assert {k: serve.call_args.kwargs[k] for k in ('fence_token', 'supervisor_pause_url')} == dict(
        fence_token='fence', supervisor_pause_url='http://127.0.0.1:12345/api/pause')
    assert receipt == json.loads((directory / 'receipt.json').read_bytes())
    assert receipt['schema'] == 'campaign-receipt/9' and receipt['outcome'] == 'orderly_stop'
    assert receipt['driver_ref'] == dict(ref='driver.json', actor_count=1024, sha256=file_sha256(directory / 'driver.json'))
    assert receipt['store_seal'] == dict(session=SESSION, sealed=True, settled_through=0, wal_bytes=0)
    assert receipt['save_evidence_ref']['sha256'] == file_sha256(directory / campaign_run.SAVE_MANIFEST)
    request = read_drain_request(directory / 'curator-runner' / DRAIN_REQUEST, SESSION)
    assert request['schema'] == 'curator-drain-request/2' and request['settled_through'] == 0
    assert request['last_operation'] is None and request['drain_deadline_wall'] > receipt['ended_at']
