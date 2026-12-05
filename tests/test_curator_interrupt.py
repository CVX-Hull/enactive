"""Portable cancellation receipts and shared broker capability cleanup; no provider calls."""
from __future__ import annotations

import fcntl
from http.client import HTTPConnection
import json
from types import SimpleNamespace

import pytest

from harness.curator import session
from harness.curator.knowledge import Repository
from tests.test_curator_host import BROKER_URL, fixture_broker, host_config, synthetic_evidence
from tests.test_trace_projection import make_session
from tools.curator_host import runtime as host_runtime, shadow


def test_workspace_cleanup_does_not_require_a_fileflags_api(tmp_path, monkeypatch):
    workspace = tmp_path/'workspace'
    workspace.mkdir()
    owned = workspace/'readonly'
    owned.write_text('fixture')
    owned.chmod(0o400)
    monkeypatch.delattr(session.os, 'chflags', raising=False)
    session._remove(workspace)
    assert not workspace.exists()


@pytest.mark.parametrize('phase', ['prepare', 'run'])
def test_interruption_seals_abort_and_reraises_before_workspace_and_lock_cleanup(tmp_path, monkeypatch, phase):
    repo = Repository(tmp_path/'knowledge', 'testgame')
    trace = make_session(tmp_path/'evidence')
    interrupt = KeyboardInterrupt('operator cancelled')

    def stop(*args, **kwargs):
        interrupt.add_note('Sandbox cleanup failed: process-tree/OSError')
        raise interrupt

    monkeypatch.setattr(session if phase == 'prepare' else session.sandbox, 'project' if phase == 'prepare' else 'run', stop)
    with pytest.raises(KeyboardInterrupt) as caught:
        session.run_session(repo, [trace], session.SessionConfig(argv=('never-run',)), session_id='interrupted')
    assert caught.value is interrupt
    record = json.loads((repo.state/'sessions/interrupted/close-out.json').read_text())
    life = record['manifest']['lifecycle']
    assert life['state'] == 'aborted' and life['returncode'] is None and life['survivors'] is None
    assert any('KeyboardInterrupt' in error for error in life['errors'])
    assert 'Sandbox cleanup failed: process-tree/OSError' in life['errors']
    assert record['verdicts'] == [] and repo.published() == 'v0'
    assert not any((repo.state/'workspaces').iterdir())
    with (repo.state/'lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(lock, fcntl.LOCK_UN)


def test_failed_interruption_closeout_preserves_the_interrupt_and_failure_receipt(tmp_path, monkeypatch):
    repo = Repository(tmp_path/'knowledge', 'testgame')
    trace = make_session(tmp_path/'evidence')
    interrupt = KeyboardInterrupt('operator cancelled')

    def stop(*args, **kwargs):
        raise interrupt

    def fail(*args, **kwargs):
        raise OSError('cannot write close-out')

    monkeypatch.setattr(session.sandbox, 'run', stop)
    monkeypatch.setattr(session, '_close_out', fail)
    with pytest.raises(KeyboardInterrupt) as caught:
        session.run_session(repo, [trace], session.SessionConfig(argv=('never-run',)), session_id='interrupted')
    assert caught.value is interrupt
    failure = json.loads((repo.state/'sessions/interrupted/close-out-failed.json').read_text())
    assert failure == {'interrupted': True, 'error': 'OSError'}
    assert not any((repo.state/'workspaces').iterdir())


@pytest.mark.parametrize('phase', ['configure', 'interrupt', 'success'])
def test_capability_file_is_removed_without_closing_the_shared_broker(tmp_path, monkeypatch, phase):
    repo = Repository(tmp_path/'knowledge', 'testgame')
    repo.ensure()
    trace = make_session(tmp_path/'evidence')
    model, _, directory = host_config(tmp_path)
    seen = []

    def host_identity(*args):
        if phase == 'configure':
            raise OSError('configuration failed')
        return {'name': 'fixture'}

    def run_session(repo, traces, config, **kwargs):
        path = next(directory.glob('curator-host-*/host.json'))
        seen.append(json.loads(path.read_text()))
        assert config.proxy is None and config.proxy_port == broker.port
        if phase == 'interrupt':
            raise KeyboardInterrupt('operator cancelled')
        return session.run_session(repo, traces, config, **kwargs)

    monkeypatch.setattr(host_runtime, 'host_argv', lambda *args: ('never-run',))
    monkeypatch.setattr(host_runtime, 'host_identity', host_identity)
    monkeypatch.setattr(host_runtime, 'run_session', run_session)
    monkeypatch.setattr(session.sandbox, 'run', lambda *args, **kwargs: session.sandbox.Result(0, None, 0, 0, 0., []))
    with fixture_broker(tmp_path, 'http://127.0.0.1:9') as (broker, url):
        def run():
            return host_runtime.run_one(arm_name='terra', lineage='syn', name='one', trace=trace, repo=repo,
                                        host={'roots': (), 'env': {}}, config_dir=directory, model_config=model,
                                        broker_url=url, actor_id='curator-test', out=tmp_path/'out', wall_seconds=10)

        if phase == 'interrupt':
            with pytest.raises(KeyboardInterrupt, match='operator cancelled'):
                run()
        elif phase == 'configure':
            assert run()['run_state'].startswith('error: OSError:')
        else:
            assert run()['session_state'] == 'sealed'
        assert seen == ([] if phase == 'configure' else [dict(model, broker_url=url, actor_id='curator-test')])
        assert not list(directory.glob('curator-host-*'))
        assert broker.issue_token('curator', 'next-window')['base_url'] != url
        connection = HTTPConnection('127.0.0.1', broker.port, timeout=2)
        try:
            connection.request('GET', '/')
            assert connection.getresponse().status == 404
        finally:
            connection.close()


@pytest.mark.parametrize(('run_state', 'survivors', 'expected'), [
    ('broker-refusal', [], 'broker-refusal'),
    ('broker-revoked', [], 'broker-revoked'),
    ('completed', None, 'cleanup-unconfirmed'),
    ('completed', [12345], 'cleanup-unconfirmed'),
])
def test_shadow_stops_on_broker_or_cleanup_outcomes(tmp_path, monkeypatch, run_state, survivors, expected):
    evidence = synthetic_evidence(tmp_path, names=('sd1a1', 'sd1a2'))
    runtime = tmp_path/'runtime'
    out = runtime/'curator-shadow/stopped'
    calls = []

    def stopped(**kwargs):
        calls.append(kwargs['name'])
        return dict(run_state=run_state, session_state='sealed' if survivors == [] else 'aborted',
                    host_reported_cost_usd='.001', requests=1, accepted=0, rejected=0, sandbox=dict(survivors=survivors))

    monkeypatch.setattr(shadow, 'host_tools', lambda: {})
    monkeypatch.setattr(shadow, 'host_identity', lambda *args: {'name': 'fixture'})
    monkeypatch.setattr(shadow, 'run_one', stopped)
    args = shadow.parser().parse_args(['--arm', 'terra', '--lineage', '397', '--sessions', 'sd1a1', 'sd1a2',
                                      '--broker-url', BROKER_URL, '--runtime-root', str(runtime), '--out', str(out),
                                      '--evidence-root', str(evidence)])
    assert not args.stop_on_abort
    run = shadow.run_shadow(args)
    assert calls == ['sd1a1'] and run['stopped'] == expected and not run['complete']


@pytest.mark.parametrize(('unresolved', 'rejected', 'flags', 'expected'), [
    (True, 0, [], 'unresolved-result'),
    (False, 1, ['--stop-on-reject'], 'submission-rejected'),
])
def test_shadow_stop_policy_distinguishes_unresolved_and_rejection(tmp_path, monkeypatch, unresolved, rejected, flags, expected):
    evidence = synthetic_evidence(tmp_path, names=('sd1a1', 'sd1a2'))
    runtime = tmp_path/'runtime'
    calls = []
    def summary(**kwargs):
        calls.append(kwargs['name'])
        return dict(run_state='completed', session_state='sealed', host_reported_cost_usd='.001', requests=1,
                    accepted=0, rejected=rejected, unresolved=unresolved,
                    sandbox=dict(survivors=[]))
    monkeypatch.setattr(shadow, 'host_tools', lambda: {})
    monkeypatch.setattr(shadow, 'host_identity', lambda *args: {'name': 'fixture'})
    monkeypatch.setattr(shadow, 'run_one', summary)
    args = shadow.parser().parse_args(['--arm', 'terra', '--lineage', '397', '--sessions', 'sd1a1', 'sd1a2',
                                      '--broker-url', BROKER_URL, '--runtime-root', str(runtime),
                                      '--out', str(runtime/'curator-shadow/result'),
                                      '--evidence-root', str(evidence), *flags])
    run = shadow.run_shadow(args)
    assert calls == ['sd1a1'] and run['stopped'] == expected and not run['complete']


@pytest.fixture
def synthetic_sandbox(tmp_path, monkeypatch):
    workspace, home = tmp_path/'workspace', tmp_path/'home'
    workspace.mkdir()
    home.mkdir()
    scratch = workspace/'scratch'
    scratch.mkdir()
    child = SimpleNamespace(pid=12345, poll=lambda: None, returncode=0)
    monkeypatch.setattr(session.sandbox.subprocess, 'Popen', lambda *args, **kwargs: child)
    monkeypatch.setattr(session.sandbox, '_user_processes', lambda: 1)
    monkeypatch.setattr(session.sandbox, '_tree', lambda pid: {pid: 0})
    monkeypatch.setattr(session.sandbox, '_disk', lambda paths: 0)
    return session.sandbox.Layout(workspace=workspace, home=home, writable=(scratch,)), child


@pytest.mark.parametrize('phase', ['process-tree', 'profile'])
def test_native_cleanup_failures_cannot_replace_a_pending_interrupt(synthetic_sandbox, monkeypatch, phase):
    layout, _child = synthetic_sandbox
    interrupt = KeyboardInterrupt('operator cancelled')
    unlinked = []
    unlink = session.sandbox.os.unlink

    def stop(seconds):
        raise interrupt

    def close(child):
        if phase == 'process-tree':
            raise OSError('fixture tree cleanup failure')
        return []

    def remove(path):
        unlinked.append(path)
        if phase == 'profile':
            raise OSError('fixture profile cleanup failure')
        unlink(path)

    monkeypatch.setattr(session.sandbox.time, 'sleep', stop)
    monkeypatch.setattr(session.sandbox, '_close', close)
    monkeypatch.setattr(session.sandbox.os, 'unlink', remove)
    with pytest.raises(KeyboardInterrupt) as caught:
        session.sandbox.run(['never-run'], layout)
    assert caught.value is interrupt and unlinked
    assert f'Sandbox cleanup failed: {phase}/OSError' in interrupt.__notes__


def test_a_callers_handled_exception_does_not_hide_a_new_cleanup_failure(synthetic_sandbox, monkeypatch):
    layout, child = synthetic_sandbox
    child.poll = lambda: 0

    def fail(child):
        raise OSError('fixture tree cleanup failure')

    monkeypatch.setattr(session.sandbox, '_close', fail)
    try:
        raise ValueError('already handled by caller')
    except ValueError:
        with pytest.raises(OSError, match='tree cleanup failure'):
            session.sandbox.run(['never-run'], layout)

@pytest.mark.parametrize('option', ['--groom', '--groom-only'])
def test_shadow_refuses_retired_boundary_grooming_options(option, capsys):
    with pytest.raises(SystemExit) as error:
        shadow.parser().parse_args(['--arm', 'terra', '--lineage', '397', '--out', 'unused', '--broker-url', BROKER_URL, option])
    assert error.value.code == 2
    assert f'unrecognized arguments: {option}' in capsys.readouterr().err
