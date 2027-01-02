"""Frozen package and custodian checks with a synthetic target and no paid routes."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import signal
import shutil
import socket
import threading
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from harness.computer.channel import NATIVE_EOF_REASON, NativeChannel
from harness.computer.protocol import (
    DEFAULT_STORAGE_POLICY, OPERATION_SCHEMA, ControlError, NoDispatch, operation_outcome,
)
from harness.contracts import COMPUTER_READY, COMPUTER_START, PLAYER_DRIVER
from harness.computer.store import SessionStore
from harness.jsonio import canonical, file_sha256
from harness.prepared_app import game_lock_path
from harness.player.knowledge import empty
from harness.player.source_index import empty_source_index
from harness.trace.stores import DRAIN_REQUEST, read_drain_request, sealed
from tools import campaign_package as packages, campaign_run, campaign_supervision as supervision
from tools.campaign_player import run_hosts, settled_tail
from tools.campaign_resume import atomic_sidecar, checkpoint_board, read_closeout_driver, settled_closeout
from tools.configure_player_tools import configuration
from tools.knowledge_export import export
from tools.lineage_head import SUPERVISOR_LAUNCH_SCHEMA, Lineage, hold_supervisor_live, lineage_key
from tools.player_working_state import empty_working_state, serialize_working_state

SESSION = 'a' * 32
CLAIM = 'c' * 32
COMMIT = 'f' * 40
CAPS = {'player': 'http://127.0.0.1:12345/cap/' + '1' * 64}


def package(root, *, world='fixture-world', lineage='fixture-lineage', context=None, knowledge=None,
            live=False, name='selected', curator=None, drain_seconds=30):
    directory = root / '.runtime/state/computer-sessions' / name
    directory.mkdir(parents=True)
    for artifact in ('native', 'library', 'options', 'interpreter', 'adapter'):
        (root / artifact).write_bytes(artifact.encode())
    hashes = export(directory, empty() if knowledge is None else knowledge,
                    world=world, lineage=lineage, context=context)
    values = {
        'route.json': dict(schema='player-host/20', endpoint_costs=None, service_tier='default',
            broker_url=CAPS['player'], context_reserve_tokens=200, context_cut=None, request_timeout_seconds=120,
            model=dict(id='fixture', provider='openrouter', baseUrl='https://openrouter.ai/api/v1',
                       contextWindow=1000, maxTokens=100, cost=dict(input=.45, cacheRead=.45, cacheWrite=.45, output=1.8))),
        'mcp-template.json': configuration('@ACTOR_CONFIG@'),
        'context.txt': 'Frozen context',
        'prompt.txt': 'Frozen mission',
        'source-index.json': empty_source_index(world, lineage),
    }
    for filename, value in values.items():
        (directory / filename).write_text(value if isinstance(value, str) else json.dumps(value))
    atomic_sidecar(directory / 'working-state.json', serialize_working_state(empty_working_state()))
    key = lineage_key(world, lineage)
    storage = dict(DEFAULT_STORAGE_POLICY)
    recovery = dict(consecutive_failures=3, failures_per_hour=10, backoff_seconds=0)
    finish_up = dict(grace_seconds=60)
    initial = {str(root / name): file_sha256(root / name) for name in ('options', 'native')}
    (root / 'user').mkdir(exist_ok=True)
    curator_settings = None
    if curator is not None:
        path = directory / 'curator-runner-config.json'
        atomic_sidecar(path, curator)
        curator_settings = dict(config_sha256=file_sha256(path), drain_seconds=drain_seconds)
        initial[str(path)] = curator_settings['config_sha256']
    config = dict(schema='lineage-config/3', lineage_key=key, world=world, live_knowledge_updates=live,
                  curator=curator_settings, storage=storage, recovery=recovery,
                  finish_up=finish_up)
    digest = Lineage(root / '.runtime', key).write_config(config)

    def pin(path):
        return dict(path=str(path), sha256=file_sha256(path))

    target = dict(executable=pin(root / 'native'), adapter=pin(root / 'library'),
                  argv=[str(root / 'native'), '--userdir', str(root / 'user')],
                  cwd=str(root), env={}, userdir=str(root / 'user'),
                  lock=str(game_lock_path(root / '.runtime').resolve()))
    profile = dict(schema='campaign-run/20', context=context or {}, session=SESSION, source_commit=COMMIT,
        labels=dict(lineage=lineage, world=world),
        files={filename: file_sha256(directory / filename) for filename in (*values, 'delivered-knowledge.json', 'working-state.json')},
        private_files={filename: hashes['private/' + filename] for filename in ('knowledge-full.json', 'units.json')},
        initial_files=initial, target=target, player_store=str(root / 'player.sqlite3'),
        host=dict(argv=[str(root / 'interpreter'), str(root / 'adapter')]), effort='off', port=8766,
        recovery=recovery, finish_up=finish_up, storage=storage,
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
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    assert rows[0] == {'schema': 'save-manifest/2'}
    assert [row['path'] for row in rows[1:]] == ['a', 'a/x', 'z']
    assert rows[1] == dict(kind='dir', path='a')
    assert rows[2] == dict(kind='file', path='a/x', size=1, sha256=hashlib.sha256(b'x').hexdigest(), executable=False)


def test_require_launch_refuses_non_empty_fresh_save_root_under_lock(tmp_path):
    from tools.lineage_head import SUPERVISOR_LAUNCH_SCHEMA, hold_supervisor_live

    directory, profile = package(tmp_path)
    save_root = tmp_path / 'user' / 'save'
    (save_root / 'retained-world').mkdir(parents=True)
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    manifest_sha = file_sha256(directory / 'manifest.json')
    token = 'a' * 64
    lineage.launch_start_two_phase(directory, session=SESSION, claim_id=CLAIM,
                                   manifest_sha256=manifest_sha, viewer_port=None, source_commit=COMMIT)
    with hold_supervisor_live(directory) as bind_launch:
        bind_launch(dict(schema=SUPERVISOR_LAUNCH_SCHEMA, session=SESSION, claim_id=CLAIM,
                         manifest_sha256=manifest_sha,
                         admission_token_sha256=hashlib.sha256(token.encode()).hexdigest()))
        with pytest.raises(ControlError, match=r'empty save root.*retained-world'):
            campaign_run._require_launch(directory, profile, profile['target'], manifest_sha, lineage, tmp_path, token)
        # Once cleared (or only regular .DS_Store present), fresh launch passes.
        (save_root / 'retained-world').rmdir()
        (save_root / '.DS_Store').write_bytes(b'finder')
        campaign_run._require_launch(directory, profile, profile['target'], manifest_sha, lineage, tmp_path, token)


def test_require_launch_resume_verifies_non_empty_save_manifest_under_lock(tmp_path):
    from tools.lineage_head import SUPERVISOR_LAUNCH_SCHEMA, hold_supervisor_live

    directory, profile = package(tmp_path)
    save_file = tmp_path / 'user' / 'save' / 'existing-world' / 'world.sav'
    save_file.parent.mkdir(parents=True)
    save_file.write_bytes(b'original-save-bytes')
    rows = b''.join(row for _, row in campaign_run.userdir_manifest(tmp_path / 'user'))
    expected_manifest = directory / campaign_run.EXPECTED_SAVE_MANIFEST
    expected_manifest.write_bytes(rows)
    save_sha = hashlib.sha256(rows).hexdigest()
    profile['initial_files'][str(expected_manifest)] = file_sha256(expected_manifest)
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    snapshot = lineage.path / 'save-snapshots' / save_sha
    shutil.copytree(tmp_path / 'user', snapshot)
    head, _ = lineage.read()
    checkpoint = dict(session='d' * 32, parent_checkpoint_sha256=None, closeout_sha256='e' * 64,
                      save_manifest_sha256=save_sha, board_tip=None)
    parent_sha = hashlib.sha256(canonical(checkpoint, sort_keys=True).encode()).hexdigest()
    lineage._write_head(dict(head, checkpoint=checkpoint, checkpoint_sha256=parent_sha))
    profile['lineage']['parent_checkpoint_sha256'] = parent_sha
    write_manifest(directory, profile)
    manifest_sha = file_sha256(directory / 'manifest.json')
    token = 'a' * 64
    lineage.launch_start_two_phase(directory, session=SESSION, claim_id=CLAIM,
                                   manifest_sha256=manifest_sha, viewer_port=None, source_commit=COMMIT)
    with hold_supervisor_live(directory) as bind_launch:
        bind_launch(dict(schema=SUPERVISOR_LAUNCH_SCHEMA, session=SESSION, claim_id=CLAIM,
                         manifest_sha256=manifest_sha,
                         admission_token_sha256=hashlib.sha256(token.encode()).hexdigest()))
        campaign_run._require_launch(directory, profile, profile['target'], manifest_sha, lineage, tmp_path, token)
        save_file.write_bytes(b'tampered-save-bytes')
        with pytest.raises(ValueError, match='userdir differs from save manifest'):
            campaign_run._require_launch(directory, profile, profile['target'], manifest_sha, lineage, tmp_path, token)
        save_file.write_bytes(b'original-save-bytes')
        (snapshot / 'extra').mkdir()
        with pytest.raises(ValueError, match='userdir differs from save manifest'):
            campaign_run._require_launch(directory, profile, profile['target'], manifest_sha, lineage, tmp_path, token)


def test_resumed_driver_and_closeout_keep_the_tip_without_local_commits(tmp_path, monkeypatch):
    from tools import campaign_player

    directory, profile = package(tmp_path)
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    state = dict(empty_working_state(), revision=3, situation='Inherited situation')
    board = serialize_working_state(state)
    (directory / 'working-state.json').write_bytes(board)
    state_sha = file_sha256(directory / 'working-state.json')
    profile['files']['working-state.json'] = state_sha
    # A tip may survive multiple checkpoint advances, so its commit can be older than the previous session.
    commit = dict(session='b' * 32, actor='actor-1', ordinal=3, parent_sha256='c' * 64, cause='finish',
                  request_id='request-3', tool_call_id='call-3', state_sha256=state_sha, state=state)
    raw = canonical(commit).encode()
    tip = dict(ordinal=3, commit_sha256=hashlib.sha256(raw).hexdigest(), state_sha256=state_sha)
    head, _ = lineage.read()
    checkpoint = dict(session='d' * 32, parent_checkpoint_sha256='e' * 64, closeout_sha256='f' * 64,
                      save_manifest_sha256='0' * 64, board_tip=tip)
    parent_sha = hashlib.sha256(canonical(checkpoint, sort_keys=True).encode()).hexdigest()
    lineage._write_head(dict(head, checkpoint=checkpoint, checkpoint_sha256=parent_sha))
    profile['lineage']['parent_checkpoint_sha256'] = parent_sha
    write_manifest(directory, profile)
    lineage.launch_start_two_phase(directory, session=SESSION, claim_id=CLAIM,
                                  manifest_sha256=file_sha256(directory / 'manifest.json'),
                                  viewer_port=None, source_commit=COMMIT)
    canonical_commit = lineage.path / 'board-commits' / f'{tip["commit_sha256"]}.json'
    canonical_commit.parent.mkdir()
    atomic_sidecar(canonical_commit, raw)

    def host(argv, *, stdout, **_):
        path = Path(argv[argv.index('--parent-board-tip') + 1])
        inherited = json.loads(path.read_bytes())
        stdout.write(canonical(dict(type='settled', ok=False, reason='provider-error', requests=0,
                                    player_requests=0, spent_usd='0', board_tip=inherited)) + '\n')
        stdout.flush()
        return SimpleNamespace(pid=99, poll=lambda: 1, returncode=1, stdin=None)

    monkeypatch.setattr(campaign_player.subprocess, 'Popen', host)
    monkeypatch.setattr(campaign_player, 'close_group',
                        lambda _: dict(process_absent=True, group_absent=True, signals=[]))
    store = SessionStore(directory, SESSION)
    runtime = SimpleNamespace(store=store, lease_healthy=lambda: True,
                              add_actor=lambda: dict(actor_id='actor-1'), stop=Mock())
    try:
        route = json.loads((directory / 'route.json').read_bytes())
        application = SimpleNamespace(runtime=runtime, source_availability=lambda pins: dict(
            schema='player-source-availability/1', session=SESSION, indexed=[], available=[]))
        driver = run_hosts(directory, profile, route, application, CAPS,
                           threading.Event(), lineage=lineage)
    finally:
        store.seal_and_close()
    runtime.stop.assert_not_called()
    atomic_sidecar(directory / 'driver.json', driver)
    driver = json.loads((directory / 'driver.json').read_bytes())
    evidence = json.loads((directory / driver['last_actor']['ref']).read_bytes())
    assert driver['board_tip'] == evidence['settled']['board_tip'] == tip
    assert not (directory / 'working-state-commits').exists()
    assert checkpoint_board(lineage, directory, SESSION, driver) == tip

    with pytest.raises(ValueError, match='Driver omitted the inherited Board tip'):
        checkpoint_board(lineage, directory, SESSION, dict(driver, board_tip=None))
    with pytest.raises(campaign_player.ControlError, match='Opening Board differs from the parent tip'):
        campaign_player._parent_board_tip(lineage, profile, serialize_working_state(empty_working_state()))
    active = lineage.read()[0]
    monkeypatch.setattr(lineage, 'read',
                        lambda: (dict(active, checkpoint=dict(checkpoint, board_tip=None)), 0))
    with pytest.raises(campaign_player.ControlError, match='Opening Board revision requires a parent tip'):
        campaign_player._parent_board_tip(lineage, profile, (directory / 'working-state.json').read_bytes())
    monkeypatch.setattr(lineage, 'read', lambda: (dict(active, claim=None), 0))
    with pytest.raises(campaign_player.ControlError, match='launch authority'):
        campaign_player._parent_board_tip(lineage, profile, (directory / 'working-state.json').read_bytes())
    monkeypatch.undo()

    redirected = canonical_commit.with_name('redirected.json')
    canonical_commit.rename(redirected)
    canonical_commit.symlink_to(redirected)
    with pytest.raises(OSError):
        checkpoint_board(lineage, directory, SESSION, driver)


CAPTURED = dict(status='captured', reason=None)


def store_operation(store, n, *, actor='actor-1', kind='input', intents=None, delivery=None, observation=CAPTURED):
    """One original operation as the runtime records it. `intents` are its native requests in order,
    `(request_kind, action_index, receipted)`; an unresolved request keeps no receipt."""
    if kind == 'input' and delivery is None:
        delivery = dict(actions=1, delivered=1, remaining='none', reason=None)
    if intents is None:
        intents = [*(('input', 0, True),) * (kind == 'input'), ('observe', None, True)]
    operation = dict(schema=OPERATION_SCHEMA, operation_id=f'{n:032x}', session=SESSION, actor_id=actor, kind=kind,
                     status='pending', created_wall=100., receipts=[], source=None, storage=store.storage,
                     reason='Original operation in progress', handoff=None, delivery=delivery, observation=None)
    actions = [dict(type='key', key='Q', modifiers=[])] * (delivery['actions'] if delivery else 0)
    operation['seq'] = store.begin(operation, actions, deadline=500.)
    for index, (request_kind, action_index, receipted) in enumerate(intents):
        native = f'{n * 16 + index:032x}'
        store.native_intent(operation['operation_id'], native, request_kind, action_index)
        if receipted:
            store.native_result(native, dict(schema='computer-receipt/2', id=native, session=SESSION, frame=None,
                disposition='delivered', emitted_events=int(request_kind == 'input'), reason='SDL events emitted'), None)
    status, reason = operation_outcome(kind, delivery, observation)
    store.finish(dict(operation, status=status, reason=reason, observation=observation))
    return operation


def quit_eof(store, *, kind='input', cut='input', reason=NATIVE_EOF_REASON, gap=False):
    """The #1170 shape: settled play, then actor-2's Quit input whose native request the game's own
    exit cut off: its single action, its second action, or the observation after full delivery."""
    store.add_actor('actor-1', '1' * 64)
    store_operation(store, 1, actor='actor-1')
    store.set_actor_stage('actor-1', 'quiescent')
    store.add_actor('actor-2', '2' * 64)
    store_operation(store, 2, actor='actor-2', kind='observe', **(dict(
        intents=[('observe', None, False)], observation=dict(status='unresolved', reason=NATIVE_EOF_REASON))
        if gap else {}))
    fenced = dict(status='skipped', reason='Input fenced before observation')
    if kind == 'observe':
        case = dict(intents=[('observe', None, False)], observation=dict(status='unresolved', reason=reason))
    elif cut == 'input':
        case = dict(intents=[('input', 0, False)], observation=fenced,
                    delivery=dict(actions=1, delivered=0, remaining='unresolved', reason=reason))
    elif cut == 'second-action':
        case = dict(intents=[('input', 0, True), ('input', 1, False)], observation=fenced,
                    delivery=dict(actions=2, delivered=1, remaining='unresolved', reason=reason))
    else:
        case = dict(intents=[('input', 0, True), ('observe', None, False)],
                    observation=dict(status='unresolved', reason=reason))
    store_operation(store, 3, actor='actor-2', kind=kind, **case)


RELEASE_TOKEN = '7' * 64


def custodian(tmp_path, monkeypatch, *, operations=None, last_actor='actor-1024', origin=NATIVE_EOF_REASON,
              returncode=0, pause=False, supervisor_exit=None, supervisor_owned=True, release=None,
              bound_token=None, after_capture=None, takeover_free=True, closeout_takeover_free=None):
    """Run the custodian over a synthetic target whose real store `operations` populates."""
    curator = dict(schema='curator-runner-config/5', arm='terra',
                   knowledge_root=str(tmp_path / '.runtime/state/knowledge/stand-in'))
    directory, profile = package(tmp_path, curator=curator)
    (directory / 'curator-runner').mkdir()
    (tmp_path / '.runtime/state/user').mkdir()
    (tmp_path / '.runtime/state/user/save').write_bytes(b'save')
    target = profile['target']
    route = json.loads((directory / 'route.json').read_bytes())
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    manifest_sha = file_sha256(directory / 'manifest.json')
    lineage.launch_start_two_phase(directory, session=SESSION, claim_id=CLAIM, manifest_sha256=manifest_sha,
                                  viewer_port=12345, source_commit=COMMIT)
    monkeypatch.setattr(campaign_run, 'ROOT', tmp_path)
    monkeypatch.setattr(packages, 'ROOT', tmp_path)
    monkeypatch.setattr(campaign_run, 'preflight', lambda _, root: (profile, route, target))

    custody_closed = Mock()

    class Target:
        receipt = None
        channel = SimpleNamespace(stopped=Mock(is_set=lambda: True), stop=lambda _reason: None,
                                  stopped_by_native_eof=(origin == NATIVE_EOF_REASON),
                                  stop_origin=lambda: dict(requested_wall=1., requested_monotonic=1., reason=origin))
        process = SimpleNamespace(pid=44)

        def reserve(self):
            atomic_sidecar(directory / 'started.json', dict(schema=COMPUTER_START, session=SESSION))

        def start(self):
            if supervisor_exit == 'spawn':
                # Ownership ends after native spawn, before the process marker exists.
                assert not (directory / 'native-process.json').exists()
                os.close(write_fd)
            return self.channel

        def wait_target(self):
            pass

        def close(self, before_unlock):
            custody_closed()
            self.native_takeover_free_through_exit = takeover_free
            self.native_closeout_takeover_free = (
                takeover_free if closeout_takeover_free is None else closeout_takeover_free
            )
            self.receipt = dict(native_absence_verified=True, normal_native_exit_zero=returncode == 0,
                                native=dict(returncode=returncode, signals=[]))
            before_unlock(self.receipt)
            if after_capture is not None:
                after_capture(Path(target['userdir']))
            return self.receipt

    class Runtime:
        def __init__(self, directory, session, channel, process, *, storage):
            assert storage == profile['storage']
            self.store = SessionStore(directory, session, storage)
            if operations is not None:
                operations(self.store)
            runtimes.append(self)

        def ready(self, port):
            return dict(schema=COMPUTER_READY, session=SESSION, pid=44, viewer_url=f'http://127.0.0.1:{port}/')

        def stop(self, _reason, *, automatic=False, preserve_automatic=False, cause='other'):
            pass

        def close(self):
            return self.store.seal_and_close()

    def hosts(*_, diagnostics, **_options):
        assert supervisor_exit is None, 'Actor 1 started after loss of supervisor'
        diagnostics.update(deciding_hosts_quiescent=True, spend=dict(reported_usd='0', complete=True))
        if pause:
            signal.getsignal(signal.SIGTERM)(signal.SIGTERM, None)
        store = runtimes[0].store
        index = directory / 'actors.jsonl'
        index.write_bytes(b'')
        return dict(schema=PLAYER_DRIVER, session=SESSION, outcome='orderly_stop', actor_count=1024,
                    board_tip=None, finish_up=None, actor_index_sha256=file_sha256(index),
                    last_actor=dict(actor_id=last_actor), operation_tail=settled_tail(store),
                    settled_through=store.settled_through(), terminal_unacknowledged_input=None)

    def target_factory(*args, storage):
        assert args[2] == {key: target[key] for key in ('argv', 'cwd', 'env')}
        assert args[3:5] == (Path(target['adapter']['path']), Path(target['lock']))
        assert storage == profile['storage']
        return Target()

    runtimes = []
    serve = Mock(return_value=(Mock(), Mock()))
    for key, value in dict(OwnedTarget=target_factory, ComputerRuntime=Runtime, Application=Mock(), run_hosts=hosts, serve=serve).items():
        monkeypatch.setattr(campaign_run, key, value)
    read_fd, write_fd = os.pipe()
    if supervisor_exit == 'admission':
        original = campaign_run._await_admission

        def lose_supervisor(stopped):
            os.close(write_fd)
            return original(stopped)

        monkeypatch.setattr(campaign_run, '_await_admission', lose_supervisor)
    else:
        # The supervisor's admission release: its token line on the bound ownership pipe.
        os.write(write_fd, (RELEASE_TOKEN + '\n').encode() if release is None else release)
    manifest_data = json.loads((directory / 'manifest.json').read_bytes())
    binding = dict(
        schema=SUPERVISOR_LAUNCH_SCHEMA, session=manifest_data['session'],
        claim_id=manifest_data['lineage']['claim_id'],
        manifest_sha256=file_sha256(directory / 'manifest.json'),
        admission_token_sha256=hashlib.sha256((bound_token or RELEASE_TOKEN).encode()).hexdigest(),
    )
    lock = hold_supervisor_live(directory, binding=binding) if supervisor_owned else contextlib.nullcontext()
    try:
        with lock:
            receipt = campaign_run.run_campaign(directory, capabilities=CAPS, fence_token='fence',
                                                supervisor_pause_url='http://127.0.0.1:12345/api/pause',
                                                admission_release_token=RELEASE_TOKEN, supervisor_fd=read_fd)
    finally:
        os.close(read_fd)
        if supervisor_exit is None:
            os.close(write_fd)
    custody_closed.assert_called_once()
    if supervisor_exit is not None or not supervisor_owned or release is not None or bound_token is not None:
        return directory, receipt, None
    assert {k: serve.call_args.kwargs[k] for k in ('fence_token', 'supervisor_pause_url')} == dict(
        fence_token='fence', supervisor_pause_url='http://127.0.0.1:12345/api/pause')
    assert receipt == json.loads((directory / 'receipt.json').read_bytes())
    return directory, receipt, json.loads((directory / 'driver.json').read_bytes())


def test_custodian_seals_store_and_references_bounded_driver_and_drain(tmp_path, monkeypatch):
    directory, receipt, driver = custodian(tmp_path, monkeypatch)
    assert driver['terminal_unacknowledged_input'] is None and driver['operation_tail'] is None
    assert receipt['schema'] == 'campaign-receipt/11' and receipt['outcome'] == 'orderly_stop'
    assert receipt['driver_ref'] == dict(ref='driver.json', actor_count=1024, sha256=file_sha256(directory / 'driver.json'))
    assert receipt['store_seal'] == dict(session=SESSION, sealed=True, settled_through=0, wal_bytes=0)
    assert receipt['save_evidence_ref']['sha256'] == file_sha256(directory / campaign_run.SAVE_MANIFEST)
    request = read_drain_request(directory / 'curator-runner' / DRAIN_REQUEST, SESSION)
    assert request['schema'] == 'curator-drain-request/2' and request['settled_through'] == 0
    assert request['last_operation'] is None and request['drain_deadline_wall'] > receipt['ended_at']
    assert set(receipt['custody']) == set(campaign_run.CLEAN_CUSTODY)
    diag = json.loads((directory / 'native-diagnostics.json').read_bytes())
    assert diag['schema'] == 'native-diagnostics/2' and diag['session'] == SESSION
    assert diag['native_cleanup']['native_returncode'] == 0
    assert diag['native_cleanup']['native_signals'] == []
    assert diag['first_fence'] is None
    assert diag['native_takeover_free_through_exit'] is False
    assert diag['aborted_userdir_sha256'] == receipt['save_evidence_ref']['sha256']


def test_custodian_binds_failed_tree_before_releasing_game_lock(tmp_path, monkeypatch):
    def change_after_unlock(userdir):
        (userdir / 'operator-world').mkdir()

    directory, receipt, _ = custodian(tmp_path, monkeypatch, returncode=1, after_capture=change_after_unlock)
    assert receipt['outcome'] == 'incomplete' and receipt['custody']['native_absence_verified'] is True
    diagnostics = json.loads((directory / 'native-diagnostics.json').read_bytes())
    assert diagnostics['aborted_userdir_sha256'] == receipt['save_evidence_ref']['sha256']
    userdir = Path(json.loads((directory / 'manifest.json').read_bytes())['target']['userdir'])
    with pytest.raises(ValueError, match='differs from save manifest'):
        campaign_run.verify_userdir_digest(userdir, diagnostics['aborted_userdir_sha256'])


def test_quit_eof_with_pending_native_request_refuses_clean_closeout_when_stage_records_takeover(tmp_path, monkeypatch):
    from harness.computer.channel import NATIVE_EOF_REASON
    from harness.computer.launch import stage_takeover_free_through_exit
    from tools.campaign_player import finish_interruption

    class _PendingEofChannel:
        stopped = threading.Event()
        stopped_by_native_eof = True

        def stop_origin(self):
            return dict(reason=NATIVE_EOF_REASON, source='native')

    _PendingEofChannel.stopped.set()
    # Simulate bridge stage log recording a physical takeover (takeover=1) before exit 0.
    stage_dir = tmp_path / 'takeover-eof'
    stage_dir.mkdir()
    req_id = '7' * 32
    (stage_dir / 'bridge-stage-0.log').write_text(
        'enactive-bridge-stage {"ev":"segment","sequence":0,"dropped":0}\n'
        f'enactive-bridge-stage {{"ev":"claim","id":"{req_id}","kind":"input","rem_ms":5000,"cont_ms":15000,"mono_ms":10,"wall_ms":10}}\n'
        f'enactive-bridge-stage {{"ev":"shutdown","session":"{SESSION}","takeover":1,"gen":1,"dropped":0,"mono_ms":20,"wall_ms":20}}\n',
        encoding='utf-8',
    )
    (stage_dir / 'bridge-stage-1.log').touch()
    takeover_free = stage_takeover_free_through_exit(stage_dir, SESSION)
    assert takeover_free is False
    # With normal exit 0 but takeover_free=False, close_native() returns False so Quit-EOF is NOT excused.
    interruption = finish_interruption(
        _PendingEofChannel(), accepted_finish=True, native_exit_zero=lambda: True and takeover_free,
    )
    assert interruption is not None
    assert interruption['reason'] == 'Input permanently fenced outside accepted host cleanup'
    # Contrast: takeover=0, gen=0, dropped=0 excuses clean Quit-EOF.
    clean_dir = tmp_path / 'clean-eof'
    clean_dir.mkdir()
    (clean_dir / 'bridge-stage-0.log').write_text(
        'enactive-bridge-stage {"ev":"segment","sequence":0,"dropped":0}\n'
        f'enactive-bridge-stage {{"ev":"claim","id":"{req_id}","kind":"input","rem_ms":5000,"cont_ms":15000,"mono_ms":10,"wall_ms":10}}\n'
        f'enactive-bridge-stage {{"ev":"shutdown","session":"{SESSION}","takeover":0,"gen":0,"dropped":0,"mono_ms":20,"wall_ms":20}}\n',
        encoding='utf-8',
    )
    (clean_dir / 'bridge-stage-1.log').touch()
    clean_takeover_free = stage_takeover_free_through_exit(clean_dir, SESSION)
    assert clean_takeover_free is True
    assert finish_interruption(
        _PendingEofChannel(), accepted_finish=True, native_exit_zero=lambda: True and clean_takeover_free,
    ) is None


def _ownership(token=RELEASE_TOKEN):
    """A started cancellation latch bound to a fresh ownership pipe; returns it and the pipe's write end."""
    read_fd, write_fd = os.pipe()
    owner = SimpleNamespace(channel=None)
    latch = campaign_run._Cancellation(owner, read_fd, token)
    latch.start()
    return latch, read_fd, write_fd


@pytest.mark.parametrize('sent, admitted', [
    ((RELEASE_TOKEN + '\n').encode(), True),
    ((RELEASE_TOKEN[:32] + '\n').encode(), False),
    (b'{"session": "' + SESSION.encode() + b'", "token": "' + RELEASE_TOKEN.encode() + b'"}\n', False),
    (None, False),
], ids=['exact-token', 'wrong-token', 'forged-file-payload', 'supervisor-eof'])
def test_admission_arrives_only_as_the_exact_token_on_the_ownership_pipe(sent, admitted):
    latch, read_fd, write_fd = _ownership()
    try:
        if sent is None:
            os.close(write_fd)
        else:
            os.write(write_fd, sent)
        if admitted:
            campaign_run._await_admission(latch)
            assert latch.admitted.is_set() and not latch.is_set()
            os.close(write_fd)  # after admission, supervisor EOF still cancels custody
            assert latch.stopped.wait(2) and latch.reason() == 'Campaign supervisor exited'
        else:
            with pytest.raises(ValueError, match='Cancelled before actor admission'):
                campaign_run._await_admission(latch)
            assert not latch.admitted.is_set()
            if sent is not None:
                assert latch.reason() == 'Supervisor ownership channel sent an invalid admission'
                os.close(write_fd)
    finally:
        latch.close()
        os.close(read_fd)


def test_a_stop_wins_before_admission():
    latch, read_fd, write_fd = _ownership()
    try:
        threading.Timer(.2, latch._signal, (signal.SIGTERM, None)).start()
        with pytest.raises(ValueError, match='Cancelled before actor admission'):
            campaign_run._await_admission(latch)
    finally:
        latch.close()
        os.close(write_fd)
        os.close(read_fd)


def test_supervised_custodian_requires_admission_release_credentials_and_an_ownership_pipe(tmp_path, monkeypatch):
    directory, profile = package(tmp_path)
    monkeypatch.setattr(campaign_run, 'preflight', lambda *_, **__: (profile, json.loads((directory / 'route.json').read_bytes()), {}))
    monkeypatch.setattr(campaign_run, 'read_lineage_config', lambda *_, **__: Lineage(tmp_path / '.runtime', profile['lineage']['key']).read_config())
    read_fd, write_fd = os.pipe()
    regular = os.open(tmp_path / 'not-a-pipe', os.O_RDWR | os.O_CREAT, 0o600)
    try:
        for missing, diagnostic in ((dict(admission_release_token=''), 'admission release'),
                                    (dict(admission_release_token='t'), 'admission release'),
                                    (dict(fence_token=''), 'admission release'),
                                    (dict(supervisor_pause_url=''), 'admission release'),
                                    (dict(supervisor_fd=None), 'ownership pipe'),
                                    (dict(supervisor_fd=regular), 'ownership pipe'),
                                    (dict(supervisor_fd=10_000), 'ownership pipe')):
            arguments = dict(fence_token='fence', supervisor_pause_url='http://127.0.0.1:12345/api/pause',
                             admission_release_token=RELEASE_TOKEN, supervisor_fd=read_fd) | missing
            with pytest.raises(ValueError, match=diagnostic):
                campaign_run.run_campaign(directory, capabilities=CAPS, root=tmp_path, **arguments)
    finally:
        for fd in (read_fd, write_fd, regular):
            os.close(fd)


def test_unowned_custodian_never_launches_or_admits(tmp_path, monkeypatch):
    """A direct invocation without the supervisor's lifetime lock is refused under the game lock."""
    directory, receipt, _ = custodian(tmp_path, monkeypatch, supervisor_owned=False)
    assert receipt['outcome'] == 'incomplete' and receipt['driver_ref'] is None
    assert 'No supervisor holds the launch transaction' in receipt['custody']['error']
    assert not (directory / 'ready.json').exists()


def test_forged_admission_on_the_ownership_pipe_never_admits(tmp_path, monkeypatch):
    directory, receipt, _ = custodian(tmp_path, monkeypatch, release=b'{"token": "forged"}\n')
    # The invalid message on the bound channel cancels custody as soon as it arrives; no actor is admitted.
    assert receipt['outcome'] == 'interrupted' and receipt['driver_ref'] is None
    assert receipt['custody']['error'].startswith('ValueError: Cancelled before')
    assert not (directory / 'actors').exists()


def planned(directory, receipt):
    """Whether supervision would publish the receipt's clean outcome and advance the lineage."""
    return supervision._planned(receipt, SimpleNamespace(returncode=0), directory)


@pytest.mark.parametrize(('cut', 'native'), [
    ('input', ('input', 0)), ('second-action', ('input', 1)), ('observation', ('observe', None)),
], ids=['unacknowledged-input', 'second-action', 'lost-observation'])
def test_quit_input_cut_off_by_normal_exit_preserves_orderly_stop_without_a_receipt(tmp_path, monkeypatch, cut, native):
    # The game saved and exited 0 while handling actor-2's Quit: one native request (an input
    # action or the observation after full delivery) has no receipt, and the channel EOF fenced input first.
    directory, receipt, driver = custodian(tmp_path, monkeypatch, last_actor='actor-2',
                                           operations=lambda store: quit_eof(store, cut=cut))
    tail = dict(actor_id='actor-2', op_seq=3, operation=f'{3:032x}')
    assert receipt['outcome'] == driver['outcome'] == 'orderly_stop' and receipt['pause'] is False
    assert driver['operation_tail'] == tail
    assert driver['terminal_unacknowledged_input'] == dict(tail, request_kind=native[0], action_index=native[1],
                                                           native_exit_zero=True)
    # Nothing is fabricated: the input stays unsettled and the prefix, seal and drain stop before it.
    assert driver['settled_through'] == receipt['store_seal']['settled_through'] == 2
    with sealed(directory / 'session.sqlite3') as db:
        assert db.execute('SELECT seq, settled FROM operations ORDER BY seq').fetchall() == [(1, 1), (2, 1), (3, 0)]
        assert db.execute('SELECT op_seq FROM native_intents WHERE receipt IS NULL').fetchall() == [(3,)]
    request = read_drain_request(directory / 'curator-runner' / DRAIN_REQUEST, SESSION)
    assert request['settled_through'] == 2 and request['last_operation']['op_seq'] == 2
    assert planned(directory, receipt)
    assert read_closeout_driver(directory, receipt) == driver


@pytest.mark.parametrize('case', [
    dict(operations=lambda store: quit_eof(store, gap=True)),
    dict(operations=quit_eof, last_actor='actor-3'),
    dict(operations=lambda store: quit_eof(store, kind='observe')),
    dict(operations=lambda store: quit_eof(store, reason='Native delivery unresolved; original collection only')),
    dict(operations=lambda store: quit_eof(store, cut='observation', reason='Native frame unresolved')),
    dict(operations=quit_eof, origin='Finish-up grace expired'),
    dict(operations=quit_eof, returncode=1),
], ids=['earlier-gap', 'other-actor', 'observe-tail', 'non-eof-reason', 'non-eof-observation', 'non-eof-fence',
        'abnormal-exit'])
def test_any_other_unsettled_tail_downgrades_the_closeout(tmp_path, monkeypatch, case):
    directory, receipt, driver = custodian(tmp_path, monkeypatch, **dict(dict(last_actor='actor-2'), **case))
    assert receipt['outcome'] == driver['outcome'] == 'incomplete'
    assert driver['terminal_unacknowledged_input'] is None
    assert driver['settled_through'] == receipt['store_seal']['settled_through'] < driver['operation_tail']['op_seq']
    assert not (directory / 'curator-runner' / DRAIN_REQUEST).exists()
    assert not planned(directory, receipt)


def test_pause_during_quit_stays_interrupted(tmp_path, monkeypatch):
    directory, receipt, driver = custodian(tmp_path, monkeypatch, last_actor='actor-2', operations=quit_eof,
                                           pause=True)
    assert receipt['outcome'] == driver['outcome'] == 'interrupted' and receipt['pause'] is True
    assert driver['terminal_unacknowledged_input'] is None
    assert not planned(directory, receipt)


def test_settled_closeout_refuses_a_tampered_terminal_input_record(tmp_path, monkeypatch):
    directory, receipt, driver = custodian(tmp_path, monkeypatch, last_actor='actor-2', operations=quit_eof)
    assert settled_closeout(driver, receipt)
    record = driver['terminal_unacknowledged_input']
    for changed in (dict(driver, terminal_unacknowledged_input=dict(record, op_seq=4)),
                    dict(driver, terminal_unacknowledged_input=dict(record, request_kind='observe')),
                    dict(driver, terminal_unacknowledged_input=dict(record, request_kind='observe', action_index=None,
                                                                    reason=NATIVE_EOF_REASON)),
                    dict(driver, terminal_unacknowledged_input=dict(record, native_exit_zero=False)),
                    dict(driver, terminal_unacknowledged_input=dict(record, extra=True)),
                    dict(driver, settled_through=3),
                    dict(driver, last_actor=dict(driver['last_actor'], actor_id='actor-1'))):
        assert not settled_closeout(changed, receipt)
    for changed in (dict(receipt, pause=True), dict(receipt, save_evidence_ref=None),
                    dict(receipt, custody=dict(receipt['custody'], normal_native_exit_zero=False)),
                    dict(receipt, store_seal=dict(receipt['store_seal'], settled_through=1))):
        assert not settled_closeout(driver, changed)


@pytest.mark.parametrize('stage', ['spawn', 'admission'])
def test_supervisor_eof_closes_custody_without_admission(tmp_path, monkeypatch, stage):
    directory, receipt, driver = custodian(tmp_path, monkeypatch, supervisor_exit=stage)
    assert receipt['outcome'] == 'interrupted'
    assert receipt['custody']['native_absence_verified']
    assert receipt['driver_ref'] is None and driver is None
    assert not (directory / 'actors').exists()


def test_signal_while_stop_lock_is_held_fences_before_waiter_can_latch():
    local, peer = socket.socketpair()
    channel = NativeChannel(local, SESSION, 44)
    cancellation = campaign_run._Cancellation(SimpleNamespace(channel=channel), None)
    cancellation.start()
    channel.cancel_reason = cancellation.reason
    try:
        with channel._stop_origin_lock:
            signal.raise_signal(signal.SIGTERM)
            assert cancellation.is_set()
            with pytest.raises(NoDispatch, match='Stop preceded native publication'):
                channel._write(b'input', float('inf'))
        assert channel.stopped.wait(1)
        assert channel.stop_origin()['reason'] == 'Operator signal cancellation'
        channel._latch_stop('later closeout')
        assert channel.stop_origin()['reason'] == 'Operator signal cancellation'
    finally:
        cancellation.close()
        channel.close()
        peer.close()


def test_custodian_refuses_independent_pipe_when_supervisor_lock_binds_different_token(tmp_path, monkeypatch):
    """R2 #1342 I1: a caller-supplied pipe + token is refused if the locked supervisor bound a different credential."""
    directory, receipt, _ = custodian(tmp_path, monkeypatch, bound_token='b' * 64)
    assert receipt['outcome'] == 'incomplete' and receipt['driver_ref'] is None
    assert 'No supervisor holds the launch transaction' in receipt['custody']['error']
    assert not (directory / 'ready.json').exists()


def test_native_diagnostics_write_failure_preserves_clean_closeout(tmp_path, monkeypatch):
    real_atomic_sidecar = campaign_run.atomic_sidecar

    def fail_diagnostics(path, value, **kwargs):
        if Path(path).name == 'native-diagnostics.json':
            raise FileExistsError('injected sidecar fault')
        return real_atomic_sidecar(path, value, **kwargs)

    class BrokenStderr:
        def write(self, _):
            raise OSError('stderr unavailable')

        def flush(self):
            raise OSError('stderr unavailable')

    monkeypatch.setattr(campaign_run, 'atomic_sidecar', fail_diagnostics)
    monkeypatch.setattr(campaign_run.sys, 'stderr', BrokenStderr())
    directory, receipt, driver = custodian(tmp_path, monkeypatch)
    assert receipt['outcome'] == driver['outcome'] == 'orderly_stop'
    assert set(receipt['custody']) == set(campaign_run.CLEAN_CUSTODY)
    assert all(receipt['custody'][key] is True for key in campaign_run.CLEAN_CUSTODY)
    assert settled_closeout(driver, receipt) is True
    assert planned(directory, receipt) is True
    assert not (directory / 'native-diagnostics.json').exists()


def test_late_physical_takeover_after_finish_refuses_clean_closeout_and_lossy_trace_does_not_strand(tmp_path, monkeypatch):
    # Late physical takeover after finish acceptance must downgrade clean closeout even with normal exit 0,
    # and must NOT pre-capture a full userdir copy into save-snapshots while still sealing save_evidence_ref.
    takeover_dir, receipt, driver = custodian(tmp_path / 'late-takeover', monkeypatch, takeover_free=False)
    assert receipt['outcome'] == driver['outcome'] == 'incomplete'
    assert receipt['save_evidence_ref'] is not None
    takeover_key = json.loads((takeover_dir / 'manifest.json').read_text())['lineage']['key']
    takeover_snaps = tmp_path / 'late-takeover' / '.runtime' / 'state' / 'lineages' / takeover_key / 'save-snapshots'
    assert not (takeover_snaps / receipt['save_evidence_ref']['sha256']).exists()

    # One dropped diagnostic trace row with clean shutdown attestation (takeover=0, gen=0) allows clean closeout
    # AND pre-captures the verified save snapshot under exclusive native custody before unlock,
    # while keeping strict lossless recovery attestation False.
    from harness.computer.launch import stage_takeover_free_through_exit
    stage_dir = tmp_path / 'lossy-stage'
    stage_dir.mkdir()
    (stage_dir / 'bridge-stage-0.log').write_text(
        'enactive-bridge-stage {"ev":"segment","sequence":0,"dropped":0}\n'
        'enactive-bridge-stage {"ev":"shutdown","session":"' + SESSION + '","takeover":0,"gen":0,"dropped":1,"mono_ms":100,"wall_ms":100}\n',
        encoding='utf-8',
    )
    (stage_dir / 'bridge-stage-1.log').touch()
    assert stage_takeover_free_through_exit(stage_dir, SESSION, require_lossless=True) is False
    assert stage_takeover_free_through_exit(stage_dir, SESSION, require_lossless=False) is True
    lossy_dir, lossy_receipt, lossy_driver = custodian(
        tmp_path / 'lossy-clean', monkeypatch, takeover_free=False, closeout_takeover_free=True,
    )
    assert lossy_receipt['outcome'] == lossy_driver['outcome'] == 'orderly_stop'
    lossy_key = json.loads((lossy_dir / 'manifest.json').read_text())['lineage']['key']
    lossy_snaps = tmp_path / 'lossy-clean' / '.runtime' / 'state' / 'lineages' / lossy_key / 'save-snapshots'
    assert (lossy_snaps / lossy_receipt['save_evidence_ref']['sha256']).is_dir()

    # Custodian closeout fence is recognized as a non-takeover automatic fence, unlike operator Pause.
    local, peer = socket.socketpair()
    ch = NativeChannel(local, SESSION, 44)
    try:
        ch.stop('Custodian closeout', preserve_automatic=True, cause='custodian_closeout')
        assert campaign_run.non_takeover_fence(ch.first_fence()) is True
        assert ch.automatic_fence_pause_id() is not None
    finally:
        ch.close()
        peer.close()
