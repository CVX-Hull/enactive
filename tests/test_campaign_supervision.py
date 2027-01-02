"""Crash and concurrency checkpoints at the supervisor's actual publication boundary."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from decimal import Decimal
from http.client import HTTPConnection
import json
import os
import stat
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from harness.computer.launch import group_alive
from harness.finish_up import CAUSE_OPERATOR, FINISH_UP_REQUEST, read_finish_up_request, request_finish_up
from harness.jsonio import file_sha256
from harness.server import serve
from harness.watch_terminal import (
    PAUSE_REQUESTED_FILE, WATCH_TERMINAL_FILE, read_watch_start, verify_watch_terminal_on_disk,
)
from tests.test_campaign_resume import QUIT_TAIL, put, quit_eof_record, sealed_with_driver
from tests.test_campaign_resume import launched as resume_launched
from tests.test_campaign_run import CAPS, CLAIM, COMMIT, SESSION, package
from tests.wait_helpers import wait_for
from harness.computer.store import SessionStore


def empty_sealed_store(run: Path) -> dict:
    """A clean closeout before any operation: the custodian's sealed empty store and its seal."""
    return SessionStore(run, SESSION).seal_and_close()
from tools import campaign_supervision as guard
from tools import campaign_resume as resume
from tools.campaign_resume import atomic_sidecar
from tools.campaign_watch import gateway
from tools.lineage_head import Lineage, supervisor_live
from tools.spend_authorization import Ledger


def _clean(directory):
    return dict(schema='campaign-watch-terminal/5', session=SESSION, claim_id=CLAIM,
        manifest_sha256=file_sha256(directory / 'manifest.json'), outcome='failed_pre_actor',
        ended_at=1, receipt_sha256=None, receipt_ref=None, pause_requested=False, reason='fixture')


def _pause_http(port, reason='fault', path='/api/pause', token=None):
    conn = HTTPConnection('127.0.0.1', port, timeout=5)
    headers = {'Content-Type': 'application/json'}
    if token is not None:
        headers['X-Enactive-Fence-Token'] = token
    try:
        conn.request('POST', path, json.dumps({'reason': reason} if path == '/api/pause' else {}), headers)
        response = conn.getresponse()
        return response.status, json.loads(response.read())
    finally:
        conn.close()


# Readiness doubles for the supervisor's pre-admission handshake. They answer the same probes the real
# viewer, custodian and curator runner answer; the supervisor under test is unchanged.
VIEWER_DOUBLE = """import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass
    def do_GET(self):
        body = json.dumps(dict(schema='spectator-view/18', items=[])).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)
ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), Handler).serve_forever()
"""
# Prepended to a custodian double: publish `ready.json` and serve `computer-status/4` + `/api/source/<id>`, then hold until release.
CUSTODIAN_READY = """import json, os, pathlib, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
_session = os.environ['FIXTURE_SESSION']
_port = int(os.environ['FIXTURE_PORT'])
_run = pathlib.Path(os.environ['FIXTURE_RUN'])
_ownership = int(os.environ['ENACTIVE_SUPERVISOR_FD'])
_expected = (os.environ['ENACTIVE_ADMISSION_RELEASE_TOKEN'] + '\\n').encode()
_stop_req = os.environ.get('FIXTURE_STOP_REQUESTED', '0') == '1'
_native_rc = int(os.environ['FIXTURE_NATIVE_RC']) if os.environ.get('FIXTURE_NATIVE_RC') else None
_png = b'\\x89PNG\\r\\n\\x1a\\nfixture'
class _Status(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass
    def do_GET(self):
        if self.path.startswith('/api/source/'):
            self.send_response(200)
            self.send_header('Content-Type', 'image/png')
            self.send_header('Content-Length', str(len(_png)))
            self.end_headers()
            self.wfile.write(_png)
            return
        body = json.dumps(dict(
            schema='computer-status/4', session=_session,
            target=dict(window_id=1),
            stop=dict(stop_requested=_stop_req),
            native_returncode=_native_rc,
        )).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)
if os.environ.get('FIXTURE_STATUS', '1') == '1':
    _server = ThreadingHTTPServer(('127.0.0.1', _port), _Status)
    threading.Thread(target=_server.serve_forever, daemon=True).start()
    if os.environ.get('FIXTURE_READY_MARKER', '1') == '1':
        (_run / 'ready.json').write_text(json.dumps(dict(schema='computer-ready/3', session=_session,
                                                         viewer_url=f'http://127.0.0.1:{_port}/')))
_received = b''
while _received != _expected:  # admission arrives only on the bound ownership pipe
    _chunk = os.read(_ownership, 4096)
    if not _chunk or not _expected.startswith(_received + _chunk):
        raise SystemExit(3)
    _received += _chunk
pathlib.Path(os.environ['FIXTURE_RELEASED']).touch()
"""
RUNNER_POLLED = """import json, pathlib, sys, time
_state = pathlib.Path(sys.argv[1]) / 'curator-runner'
(_state / 'polls.jsonl').write_text(json.dumps(dict(schema='curator-runner-poll/4', poll_id=1, outcome='read',
                                                    began_wall=time.time())) + '\\n')
(_state / 'status.json').write_text(json.dumps(dict(schema='curator-runner-status/3', session=sys.argv[2],
                                                    state='polling')))
"""


def viewer_double(argv, kwargs, code=VIEWER_DOUBLE):
    return subprocess.Popen([sys.executable, '-c', code, argv[argv.index('--port') + 1]], **kwargs)


def custodian_double(run, profile, code, args, kwargs, *, status=True, ready_marker=True,
                     stop_requested=False, native_returncode=None):
    env = kwargs['env'] | dict(FIXTURE_PORT=str(profile['port']), FIXTURE_SESSION=profile['session'],
                               FIXTURE_RUN=str(run), FIXTURE_STATUS='1' if status else '0',
                               FIXTURE_READY_MARKER='1' if ready_marker else '0',
                               FIXTURE_STOP_REQUESTED='1' if stop_requested else '0',
                               FIXTURE_RELEASED=str(run / 'released'))
    if native_returncode is not None:
        env['FIXTURE_NATIVE_RC'] = str(native_returncode)
    return subprocess.Popen([sys.executable, '-c', CUSTODIAN_READY + code, *args], **dict(kwargs, env=env))


def supervised(run, profile, lineage, broker, caps, monkeypatch, root):
    """Bind the supervisor to a fixture package with fresh loopback ports and a stand-in broker."""
    profile['port'] = guard.free_loopback_port()
    monkeypatch.setattr(guard, 'ROOT', root)
    monkeypatch.setattr(guard, 'read_lineage_config', lambda *_, **__: lineage.read_config())
    monkeypatch.setattr(guard, 'preflight', lambda *_, **__: (profile, {}, profile['target']))
    monkeypatch.setattr(guard, '_broker', lambda *_, **__: (broker, caps, time.time() + 1000))


def stand_in_broker(holds=()):
    return SimpleNamespace(
        revoke_all=Mock(), shutdown=Mock(), close_background_admission=Mock(return_value=True),
        _thread=SimpleNamespace(is_alive=lambda: True),
        ledger=SimpleNamespace(
            status=lambda timeout=None, include_holds=False: dict(holds=list(holds)),
            session_live_holds=lambda session, lanes=None, timeout=None: [],
        ))


def _wire_fixture(tmp_path):
    directory, profile = package(tmp_path)
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    lineage.launch_start_two_phase(directory, session=SESSION, claim_id=CLAIM,
        manifest_sha256=file_sha256(directory / 'manifest.json'), viewer_port=12345, source_commit=COMMIT)
    return directory, lineage


def test_credential_uses_environment_and_never_prints_the_key(tmp_path):
    path = tmp_path / 'credential-map.json'
    path.write_text(json.dumps(dict(KEY=dict(keychain_service='test-service'))))
    run = Mock(return_value=SimpleNamespace(returncode=0, stdout='fake-key\n'))
    assert guard.credential('KEY', environ={'KEY': 'fake-env'}, mapping=path, run=run) == 'fake-env'
    run.assert_not_called()
    assert guard.credential('KEY', environ={}, mapping=path, run=run) == 'fake-key'
    assert run.call_args.args[0][-3:] == ['-s', 'test-service', '-w']


@pytest.mark.parametrize('origin', [
    'https://127.0.0.1:9', 'http://localhost:9', 'http://127.0.0.1', 'http://127.0.0.1:9/', 'http://127.0.0.1:9/api',
    'http://127.0.0.1:9?x=1', 'http://127.0.0.1:9?', 'http://127.0.0.1:9#f', 'http://127.0.0.1:9#',
    'HTTP://127.0.0.1:9', 'http://127.0.0.1:9\n', 'http://user@127.0.0.1:9', 'http://127.0.0.2:9',
    'http://127.0.0.1:99999', 'https://openrouter.ai', 7,
])
def test_upstream_override_accepts_only_an_exact_loopback_origin(origin):
    assert guard.loopback_origin(None) is None and guard.loopback_origin('http://127.0.0.1:9') == 'http://127.0.0.1:9'
    with pytest.raises(ValueError, match='exact http://127.0.0.1'):
        guard.loopback_origin(origin)


def test_loopback_override_binds_the_sentinel_key_and_never_reads_a_credential(tmp_path, monkeypatch):
    from tools.spend_authorization import Ledger

    run, profile = package(tmp_path)
    route = json.loads((run / 'route.json').read_bytes())
    Ledger.create(profile['lineage']['key'], '1', '0', '2099-01-01T00:00:00Z',
                  path=Ledger.path_for(tmp_path / '.runtime', profile['authorization']['id']),
                  policy_sha256=profile['authorization']['policy_sha256'])
    reader = Mock(side_effect=AssertionError('credential read'))
    monkeypatch.setattr(guard, 'credential', reader)
    broker, caps, _ = guard._broker(profile, route, None, run, root=tmp_path, upstream_override='http://127.0.0.1:9')
    try:
        player = broker.routes['player']
        assert (player.upstream, player.key) == ('http://127.0.0.1:9', guard.STAND_IN_KEY)
        assert set(caps) == {'player'}
    finally:
        broker.shutdown()
    reader.assert_not_called()
    with pytest.raises(ValueError, match='Curator upstream differs'):
        guard._broker(profile, route, dict(upstream='https://openrouter.ai'), run, root=tmp_path,
                      upstream_override='http://127.0.0.1:9')
    reader.assert_not_called()


def test_flex_curator_broker_waits_for_headers_until_the_route_deadline(tmp_path, monkeypatch):
    from tools.curator_host import live_runner
    from tools.spend_authorization import Ledger

    runtime = live_runner.host_runtime
    arm = next(name for name, route in runtime.ARMS.items() if route.flex_provider)
    config = dict(prices=runtime.DEFAULT_PRICES, upstream='http://127.0.0.1:9', arm=arm,
                  service_tier='flex', flex_escalation={},
                  host={**runtime.HOST_DEFAULTS, 'request_timeout_seconds': 925})
    routes = live_runner.broker_routes(config, Mock(side_effect=AssertionError('credential read')))
    assert routes['curator'].header_timeout == routes['curator'].absolute_timeout == 925
    assert routes['curator-default'].header_timeout == 60
    assert routes['curator-default'].absolute_timeout == 925
    run, profile = package(tmp_path)
    route = json.loads((run / 'route.json').read_bytes())
    Ledger.create(profile['lineage']['key'], '1', '0', '2099-01-01T00:00:00Z',
                  path=Ledger.path_for(tmp_path / '.runtime', profile['authorization']['id']),
                  policy_sha256=profile['authorization']['policy_sha256'])
    monkeypatch.setattr(guard, 'credential', Mock(side_effect=AssertionError('credential read')))
    broker, caps, _ = guard._broker(profile, route, config, run, root=tmp_path, upstream_override=config['upstream'])
    try:
        assert {lane: broker._tokens[url.rsplit('/', 1)[-1]].route for lane, url in caps.items()} == {
            'player': 'player', 'curator': 'curator', 'curator_default': 'curator-default',
        }
    finally:
        broker.shutdown()


def test_pause_during_staging_and_second_pause_during_aborted_unlink(tmp_path, monkeypatch):
    directory, _ = _wire_fixture(tmp_path)
    entered_sync, release_sync, entered_unlink, release_unlink = [threading.Event() for _ in range(4)]
    revoked = threading.Event()
    arbiter = guard.PauseArbiter(directory, SESSION, revoked.set)
    thread_name = None
    real_sync, real_unlink = os.fsync, Path.unlink

    def clean_fsync(fd):
        if threading.get_ident() == thread_name and not entered_sync.is_set():
            entered_sync.set()
            assert release_sync.wait(3)
        return real_sync(fd)

    def clean_unlink(path, *args, **kwargs):
        if path.name == 'watch-terminal.json.tmp':
            entered_unlink.set()
            assert release_unlink.wait(3)
        return real_unlink(path, *args, **kwargs)

    def publish():
        nonlocal thread_name
        thread_name = threading.get_ident()
        return arbiter.publish_clean(_clean(directory))

    monkeypatch.setattr(guard.os, 'fsync', clean_fsync)
    monkeypatch.setattr(Path, 'unlink', clean_unlink)
    with ThreadPoolExecutor(max_workers=3) as pool:
        publisher = pool.submit(publish)
        try:
            assert entered_sync.wait(2)
            reply = pool.submit(arbiter.request, 'loop')
            assert revoked.wait(.5)
            assert reply.result(1)[0] == 200
            release_sync.set()
            assert entered_unlink.wait(1)
            repeat = pool.submit(arbiter.request, 'other')
            assert repeat.result(.5)[0] == 200 and arbiter.reason == 'loop'
            assert not (directory / WATCH_TERMINAL_FILE).exists()
        finally:
            release_sync.set()
            release_unlink.set()
        assert publisher.result(2) is False
    assert arbiter.state is guard.State.PAUSE_WON


@pytest.mark.parametrize('replace_succeeds', [False, True])
def test_pause_in_committing_clean_fires_immediately_then_rename_decides(tmp_path, monkeypatch, replace_succeeds):
    directory, _ = _wire_fixture(tmp_path)
    in_replace, release_replace, revoked = [threading.Event() for _ in range(3)]
    arbiter = guard.PauseArbiter(directory, SESSION, revoked.set)
    real_replace = os.replace

    def replace(src, dst):
        if Path(dst).name == WATCH_TERMINAL_FILE:
            in_replace.set()
            assert release_replace.wait(3)
            if not replace_succeeds:
                raise OSError('injected terminal rename failure')
        return real_replace(src, dst)

    monkeypatch.setattr(guard.os, 'replace', replace)
    with ThreadPoolExecutor(max_workers=2) as pool:
        publish = pool.submit(arbiter.publish_clean, _clean(directory))
        try:
            assert in_replace.wait(1)
            pause = pool.submit(arbiter.request, 'fault')
            assert revoked.wait(.5)
            assert arbiter.pause_seen_during_commit and arbiter.state is guard.State.COMMITTING_CLEAN
            assert not (directory / PAUSE_REQUESTED_FILE).exists()
        finally:
            release_replace.set()
        assert publish.result(2) is replace_succeeds
        assert pause.result(2)[0] == (409 if replace_succeeds else 200)
    if replace_succeeds:
        assert verify_watch_terminal_on_disk(directory)[0]['outcome'] == 'failed_pre_actor'
        assert arbiter.request('other') == (409, {'error': 'already-terminated'})
        assert not (directory / PAUSE_REQUESTED_FILE).exists()
    else:
        assert arbiter.state is guard.State.PAUSE_WON
        assert json.loads((directory / PAUSE_REQUESTED_FILE).read_bytes())['reason'] == 'fault'
        assert not (directory / WATCH_TERMINAL_FILE).exists()


def test_pause_can_win_after_replace_failure_without_a_concurrent_request(tmp_path, monkeypatch):
    directory, _ = _wire_fixture(tmp_path)
    revoked = Mock()
    arbiter = guard.PauseArbiter(directory, SESSION, revoked)

    def replace(_src, _dst):
        raise OSError('injected terminal rename failure')

    monkeypatch.setattr(guard.os, 'replace', replace)
    with pytest.raises(OSError, match='injected'):
        arbiter.publish_clean(_clean(directory))
    assert arbiter.state is guard.State.CLEAN_FAILED
    revoked.assert_not_called()
    assert arbiter.request('spend')[0] == 200
    assert arbiter.state is guard.State.PAUSE_WON
    revoked.assert_called_once()


def test_successful_rename_is_committed_before_directory_fsync_and_reader_can_retry(tmp_path, monkeypatch):
    directory, lineage = _wire_fixture(tmp_path)
    syncing, release = threading.Event(), threading.Event()
    teardown = Mock()
    arbiter = guard.PauseArbiter(directory, SESSION, teardown)

    def fail_publisher_fsync(_directory):
        syncing.set()
        assert release.wait(3)
        raise OSError('injected directory fsync failure')

    monkeypatch.setattr(guard, 'sync_directory', fail_publisher_fsync)
    with ThreadPoolExecutor() as pool:
        publish = pool.submit(arbiter.publish_clean, _clean(directory))
        try:
            assert syncing.wait(1) and arbiter.state is guard.State.CLEAN_COMMITTED
            terminal, _ = verify_watch_terminal_on_disk(directory)
            assert terminal['outcome'] == 'failed_pre_actor'
            assert arbiter.request('loop') == (409, {'error': 'already-terminated'})
            assert lineage.read()[0]['claim']['state'] == 'active'
        finally:
            release.set()
        with pytest.raises(OSError, match='injected directory fsync failure'):
            publish.result(2)
    assert not (directory / PAUSE_REQUESTED_FILE).exists()
    teardown.assert_not_called()


def test_supervised_direct_pause_uses_shared_arbiter_and_private_fence_applies_once(tmp_path):
    directory, _ = _wire_fixture(tmp_path)
    # Reserve the port used in the gateway and bind the custodian to it before sending any request.
    custodian_port = guard.free_loopback_port()
    token = secrets.token_hex(16)
    stopped = threading.Event()
    applied = Mock(return_value=dict(stop_requested=True))
    application = SimpleNamespace(runtime=SimpleNamespace(session=SESSION), stop=applied)
    fence = Mock(side_effect=lambda: guard._fence(custodian_port, token))
    arbiter = guard.PauseArbiter(directory, SESSION, fence)
    server = gateway(directory, SESSION, COMMIT, custodian_port, arbiter.request, viewer_port=12345)
    watch = threading.Thread(target=server.serve_forever, daemon=True)
    watch.start()
    native, native_thread = serve(application, custodian_port, operator_stopped=stopped, fence_token=token,
        supervisor_pause_url=f'http://127.0.0.1:{server.server_port}/api/pause')
    try:
        assert _pause_http(custodian_port, path='/internal/fence', token='wrong')[0] != 200
        applied.assert_not_called()
        assert _pause_http(custodian_port, 'spend')[0] == 200
        assert _pause_http(server.server_port, 'loop')[0] == 200
        assert _pause_http(custodian_port, path='/internal/fence', token=token)[0] == 200
        assert stopped.is_set() and arbiter.reason == 'spend'
        fence.assert_called_once()
        applied.assert_called_once_with('Operator Pause')
    finally:
        native.shutdown()
        native.server_close()
        native_thread.join(2)
        server.shutdown()
        server.server_close()
        watch.join(2)


@pytest.mark.parametrize('phase', [
    'sealing', 'planned-drain', 'relay-and-marker-failure', 'receiptless', 'clean', 'clean-fsync-failure',
    'clean-game-lock-contention',
])
def test_supervision_reaps_before_paused_terminal_and_binds_the_final_receipt(tmp_path, monkeypatch, phase):
    curator = dict(arm='terra', schema='curator-runner-config/5',
                   knowledge_root=str(tmp_path / '.runtime/state/knowledge/fixture'))
    run, profile = package(tmp_path, curator=curator if phase in ('planned-drain', 'clean', 'clean-fsync-failure') else None)
    digest = file_sha256(run / 'manifest.json')
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    caps = CAPS | {'curator': CAPS['player']}
    broker = SimpleNamespace(
        revoke_all=Mock(), shutdown=Mock(), close_background_admission=Mock(return_value=True),
        _thread=SimpleNamespace(is_alive=lambda: True),
        ledger=SimpleNamespace(
            status=lambda timeout=None, include_holds=False: dict(holds=[]),
            session_live_holds=lambda session, lanes=None, timeout=None: [],
        ))
    addr_ready, child_sealed, relay_failed = [threading.Event() for _ in range(3)]
    children = {}
    finishing = phase in ('clean', 'clean-fsync-failure', 'clean-game-lock-contention')
    clean = finishing or phase == 'planned-drain'
    expected = 'orderly_stop' if clean else 'interrupted'
    receipt = dict(schema='campaign-receipt/11', session=SESSION, manifest_sha256=digest, outcome=expected,
        started_at='2026-01-01T00:00:00Z', ended_at='2026-01-01T00:01:00Z',
        custody=dict(native_absence_verified=True, normal_native_exit_zero=True, deciding_hosts_quiescent=True,
                     input_authority_revoked=True), pause=not clean,
        store_seal=dict(session=SESSION, sealed=True, settled_through=0, wal_bytes=0), driver_ref=None,
        save_evidence_ref=None, spend=None)
    if clean:
        driver = run / 'driver.json'
        index = run / 'actors.jsonl'
        index.touch()
        atomic_sidecar(driver, dict(schema='player-driver/12', session=SESSION, board_tip=None,
            outcome='orderly_stop', finish_up=None, actor_count=0, actor_index_sha256=file_sha256(index),
            settled_through=0, last_actor=None, operation_tail=None, terminal_unacknowledged_input=None))
        save = run / 'save-manifest.jsonl'
        save.write_bytes(b'{"schema":"save-manifest/2"}\n')
        receipt |= dict(driver_ref=dict(ref='driver.json', sha256=file_sha256(driver), actor_count=0),
                        save_evidence_ref=dict(ref=save.name, sha256=file_sha256(save)),
                        spend=dict(reported_usd='0', observed_attempts=0, unreported_attempts=0, complete=True))
    drain_payload = json.dumps(dict(schema='curator-drain-request/2', session=SESSION, settled_through=0,
                                    last_operation=None, drain_deadline_wall=time.time() + 8)) if clean else ''

    supervised(run, profile, lineage, broker, caps, monkeypatch, tmp_path)
    real_gateway = guard.watch_gateway
    port = None

    def launch_gateway(*args, **kwargs):
        nonlocal port
        watch = real_gateway(*args, **kwargs)
        port = watch.server_port
        addr_ready.set()
        return watch

    def relay(*_):
        relay_failed.set()
        raise OSError('intentional relay failure')

    child_code = """import os, pathlib, signal, sys, time
directory, raw, clean, phase, drain = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3] == '1', sys.argv[4], sys.argv[5]
def seal(*_):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    if phase == 'receiptless':
        raise SystemExit(1)
    (directory / 'sealing').touch()
    time.sleep(.25)
    if drain and (directory / 'curator-runner').is_dir():
        (directory / 'curator-runner' / 'drain-request.json').write_text(drain)
    path = directory / 'temp-receipt'
    path.write_text(raw)
    os.replace(path, directory / 'receipt.json')
    time.sleep(.10)
    raise SystemExit(0 if clean else 1)
signal.signal(signal.SIGTERM, seal)
(directory / 'child-armed').touch()
if clean or phase == 'sealing':
    seal()
while True:
    time.sleep(.05)
"""
    runner_code = RUNNER_POLLED + """import time
run = pathlib.Path(sys.argv[1])
while not (run / 'receipt.json').exists():
    time.sleep(.01)
(run / 'tail-started').touch()
time.sleep(float(sys.argv[3]))
"""

    def popen(argv, **kwargs):
        active, _ = lineage.read()
        assert supervisor_live(run)
        assert active['claim']['state'] == 'active' and broker.shutdown.call_count == 0
        read_watch_start(run, expected_session=SESSION, expected_claim_id=CLAIM, expected_manifest_sha256=digest)
        if 'tools.campaign_run' in argv:
            env = kwargs['env']
            assert not any('KEY' in key for key in env)
            assert json.loads(env['ENACTIVE_CAMPAIGN_CAPABILITIES']) == CAPS
            assert '/api/pause' in env['ENACTIVE_PAUSE_URL'] and env['ENACTIVE_FENCE_TOKEN']
            assert (run / 'released').exists() is False
            if clean:
                assert empty_sealed_store(run) == receipt['store_seal']
            children['custodian'] = custodian_double(run, profile, child_code,
                                                     [str(run), json.dumps(receipt), str(int(clean)), phase, drain_payload],
                                                     kwargs)
            return children['custodian']
        if 'tools.curator_host.live_runner' in argv:
            assert kwargs['env']['ENACTIVE_CURATOR_BROKER_URL'] == caps['curator']
            assert argv[argv.index('--runtime-root') + 1] == str(tmp_path / '.runtime')
            children['curator'] = subprocess.Popen(
                [sys.executable, '-c', runner_code, str(run), SESSION, '.75' if finishing else '7'], **kwargs)
            return children['curator']
        if 'harness.viewer' in argv:
            return viewer_double(argv, kwargs)
        return subprocess.Popen([sys.executable, '-c', 'pass'], **kwargs)

    original_atomic = guard.atomic_sidecar

    def sidecar(path, value, **kwargs):
        if path.name == PAUSE_REQUESTED_FILE and phase == 'relay-and-marker-failure':
            assert relay_failed.wait(1)
            raise OSError('intentional marker fsync failure')
        if path.name == WATCH_TERMINAL_FILE:
            child = children['custodian']
            assert child.poll() is not None and not guard.close_group(child)['signals']
            assert (run / 'receipt.json').exists() == (phase != 'receiptless')
            child_sealed.set()
        return original_atomic(path, value, **kwargs)

    monkeypatch.setattr(guard, 'watch_gateway', launch_gateway)
    monkeypatch.setattr(guard, '_fence', relay)
    monkeypatch.setattr(guard, 'atomic_sidecar', sidecar)

    def request_pause():
        assert addr_ready.wait(3)
        expected_file = run / ('tail-started' if clean else 'sealing' if phase == 'sealing' else 'child-armed')
        end = time.monotonic() + 5
        while time.monotonic() < end and not expected_file.exists():
            time.sleep(.01)
        assert expected_file.exists() and not (run / WATCH_TERMINAL_FILE).exists()
        assert broker.shutdown.call_count == 0
        if finishing:
            children['custodian'].wait(timeout=2)
            assert children['curator'].poll() is None
        return _pause_http(port, 'loop')

    if phase == 'clean-fsync-failure':
        real_sync = guard.sync_directory

        def fail_directory_sync(target):
            if Path(target) == run:
                raise OSError('injected directory fsync failure')
            return real_sync(target)

        monkeypatch.setattr(guard, 'sync_directory', fail_directory_sync)
        with pytest.raises(OSError, match='injected directory fsync failure'):
            guard.run_supervised(run, popen=popen)
        assert not supervisor_live(run)
        assert lineage.read()[0]['claim']['state'] == 'active'
        broker.shutdown.assert_called_once()
        recovered = resume.advance_deferred_cli(run, root=tmp_path)
        assert recovered['action'] == 'advanced'
        head = lineage.read()[0]
        assert head['claim'] is None and head['checkpoint']['session'] == SESSION
        assert (lineage.path / 'save-snapshots' / head['checkpoint']['save_manifest_sha256']).is_dir()
        assert resume.advance_deferred_cli(run, root=tmp_path) == dict(
            action='already_advanced', checkpoint_sha256=head['checkpoint_sha256'])
        return
    with ThreadPoolExecutor() as pool:
        holder = None
        release = threading.Event()
        spawn = popen
        if phase == 'clean-game-lock-contention':
            game_locked = Lineage.game_locked
            holding = threading.Event()

            def hold_during_closeout():
                with game_locked(lineage):
                    holding.set()
                    assert release.wait(5)

            def spawn(argv, **kwargs):
                nonlocal holder
                child = popen(argv, **kwargs)
                if 'tools.campaign_run' in argv:
                    holder = pool.submit(hold_during_closeout)
                    assert holding.wait(2)
                return child

            @contextmanager
            def contend_at_closeout(self, timeout=0.0):
                if (run / WATCH_TERMINAL_FILE).exists():
                    assert timeout == guard.GAME_LOCK_WAIT_SECONDS
                    assert holding.is_set() and not release.is_set()
                    with pytest.raises(ValueError, match='holds the lock'):
                        with game_locked(self):
                            pytest.fail('Game lock was not held during close-out')
                    threading.Timer(.12, release.set).start()
                with game_locked(self, timeout=timeout):
                    yield self

            monkeypatch.setattr(Lineage, 'game_locked', contend_at_closeout)
        pause = None if finishing else pool.submit(request_pause)
        try:
            terminal = guard.run_supervised(run, popen=spawn)
        finally:
            release.set()
        if holder is not None:
            holder.result(timeout=2)
        if pause is not None:
            assert pause.result(5)[0] == 200
    bound_terminal, bound_receipt = verify_watch_terminal_on_disk(run)
    assert bound_terminal == terminal and bound_receipt == (None if phase == 'receiptless' else receipt)
    broker.shutdown.assert_called_once()
    assert not supervisor_live(run)
    if finishing:
        assert terminal['outcome'] == 'orderly_stop'
        head, _ = lineage.read()
        assert head['claim'] is None
        assert (lineage.path / 'save-snapshots' / head['checkpoint']['save_manifest_sha256']).is_dir()
    else:
        assert child_sealed.is_set() and relay_failed.is_set()
        broker.revoke_all.assert_called_once()
        assert terminal['outcome'] == 'paused' and terminal['reason'] == 'loop'
        assert lineage.read()[0]['claim']['state'] == 'paused_terminal'


def test_unexpected_exception_still_cleans_up_and_releases_the_supervisor_lock(tmp_path, monkeypatch):
    run, profile = package(tmp_path)
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    broker = stand_in_broker()
    supervised(run, profile, lineage, broker, CAPS, monkeypatch, tmp_path)

    def broken_gateway(*_args, **_kwargs):
        raise AttributeError('unexpected fixture failure')

    monkeypatch.setattr(guard, 'watch_gateway', broken_gateway)
    terminal = guard.run_supervised(run, popen=Mock())
    assert terminal['outcome'] == 'failed_pre_actor' and 'AttributeError' in terminal['reason']
    broker.shutdown.assert_called_once()
    assert not supervisor_live(run)


def test_clean_closeout_refuses_advancement_when_broker_and_receipt_spend_diverge(tmp_path, monkeypatch):
    run, profile = package(tmp_path)
    digest = file_sha256(run / 'manifest.json')
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    driver = run / 'driver.json'
    index = run / 'actors.jsonl'
    index.touch()
    atomic_sidecar(driver, dict(schema='player-driver/12', session=SESSION, board_tip=None,
        outcome='orderly_stop', finish_up=None, actor_count=0, actor_index_sha256=file_sha256(index),
        settled_through=0, last_actor=None, operation_tail=None, terminal_unacknowledged_input=None))
    save = run / 'save-manifest.jsonl'
    save.write_bytes(b'{"schema":"save-manifest/2"}\n')
    receipt = dict(schema='campaign-receipt/11', session=SESSION, manifest_sha256=digest, outcome='orderly_stop',
        started_at='2026-01-01T00:00:00Z', ended_at='2026-01-01T00:01:00Z', custody=dict(native_absence_verified=True, normal_native_exit_zero=True, deciding_hosts_quiescent=True,
                     input_authority_revoked=True), pause=False,
        store_seal=dict(session=SESSION, sealed=True, settled_through=0, wal_bytes=0),
        driver_ref=dict(ref='driver.json', sha256=file_sha256(driver), actor_count=0),
        save_evidence_ref=dict(ref=save.name, sha256=file_sha256(save)),
        spend=dict(reported_usd='0', observed_attempts=1, unreported_attempts=1, complete=False))
    holds = [dict(session=SESSION, lane='player', state='settled', settled_usd='0.05', diagnostic_json='{}')]
    broker = stand_in_broker(holds)
    supervised(run, profile, lineage, broker, CAPS, monkeypatch, tmp_path)

    def spawn(argv, **kwargs):
        if 'tools.campaign_run' in argv:
            assert empty_sealed_store(run) == receipt['store_seal']
            atomic_sidecar(run / 'receipt.json', receipt)
            return custodian_double(run, profile, '', [], kwargs)
        if 'harness.viewer' in argv:
            return viewer_double(argv, kwargs)
        return subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session=True)

    terminal = guard.run_supervised(run, popen=spawn)
    assert terminal['outcome'] == 'failed_pre_actor'
    assert 'Spend reconciliation failed' in terminal['reason']
    assert lineage.read()[0]['claim']['state'] == 'active'  # not silently advanced
    bound_terminal, _ = verify_watch_terminal_on_disk(run)
    assert bound_terminal == terminal


@pytest.mark.parametrize('driver_changes, receipt_changes, returncode, planned', [
    ({}, {}, 0, True),
    (dict(terminal_unacknowledged_input=None), {}, 0, False),
    (dict(terminal_unacknowledged_input=quit_eof_record(status='completed')), {}, 0, False),
    (dict(schema='player-driver/9'), {}, 0, False),
    ({}, dict(pause=True), 0, False),
    ({}, dict(outcome='interrupted'), 0, False),
    ({}, {}, 1, False),
], ids=['terminal-quit-eof', 'unrecorded-tail', 'tampered-record', 'retired-driver', 'pause', 'interrupted',
        'custodian-failed'])
def test_planned_closeout_admits_only_a_verified_terminal_quit_input(tmp_path, driver_changes, receipt_changes,
                                                                     returncode, planned):
    run = tmp_path / 'run'
    userdir = tmp_path / 'user'
    userdir.mkdir()
    put(run / 'manifest.json', dict(schema='campaign-run/20', session=SESSION, target=dict(userdir=str(userdir))))
    sealed_with_driver(run, settled_through=68, tail=QUIT_TAIL, terminal_input=quit_eof_record(),
                       driver_changes=driver_changes, receipt_changes=receipt_changes)
    receipt = json.loads((run / 'receipt.json').read_bytes())
    assert guard._planned(receipt, SimpleNamespace(returncode=returncode), run) is planned


def test_publish_clean_aborts_if_cancellation_arrives_during_staging_fsync(tmp_path, monkeypatch):
    run = tmp_path / 'run'
    run.mkdir()
    cancelled = threading.Event()
    arbiter = guard.PauseArbiter(run, SESSION, teardown=lambda: None)
    real_fsync = guard.os.fsync

    def fsync_with_sigterm(fd):
        real_fsync(fd)
        cancelled.set()

    monkeypatch.setattr(guard.os, 'fsync', fsync_with_sigterm)
    committed = arbiter.publish_clean(dict(outcome='orderly_stop'), cancelled=cancelled.is_set)
    assert committed is False
    assert arbiter.won() is True
    assert not (run / 'watch-terminal.json').exists()


def test_supervised_viewer_receives_only_the_evaluation_root(tmp_path, monkeypatch):
    run, profile = package(tmp_path)
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    supervised(run, profile, lineage, stand_in_broker(), CAPS, monkeypatch, tmp_path)
    seen = []

    def spawn(argv, **_kwargs):
        seen.append(list(argv))
        return subprocess.Popen([sys.executable, '-c', 'pass'], start_new_session=True)

    guard.run_supervised(run, popen=spawn)
    [viewer] = [argv for argv in seen if 'harness.viewer' in argv]
    assert not any(argument.startswith('--sleep') for argument in viewer)
    assert viewer[viewer.index('--root') + 1] == str(tmp_path / '.runtime' / 'state/evaluations')


def _handshake(tmp_path, monkeypatch, *, curator=False):
    """A package bound to stand-in services, with the gateway port published for Pause and probes."""
    config = dict(arm='terra', schema='curator-runner-config/5', knowledge_root=str(tmp_path / '.runtime/state/knowledge/f'))
    run, profile = package(tmp_path, curator=config if curator else None)
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    broker = stand_in_broker()
    caps = CAPS | ({'curator': CAPS['player']} if curator else {})
    supervised(run, profile, lineage, broker, caps, monkeypatch, tmp_path)
    real_gateway, ports = guard.watch_gateway, []

    def launch_gateway(*args, **kwargs):
        watch = real_gateway(*args, **kwargs)
        ports.append(watch.server_port)
        return watch

    monkeypatch.setattr(guard, 'watch_gateway', launch_gateway)
    monkeypatch.setattr(guard, '_fence', Mock(side_effect=OSError('no private fence in this fixture')))
    return run, profile, lineage, broker, ports


def _never_admitted(run, *, released=False):
    assert not list(run.glob('actors*')) and not (run / 'private' / 'admission-release.json').exists()
    assert (run / 'released').exists() is released
    assert not supervisor_live(run)


@pytest.mark.parametrize('scenario', ['transient', 'disk-pressure', 'spend-reserve-reached', 'envelope-expiring',
                                     'retry', 'pause-before', 'pause-during'])
def test_supervised_session_commitment_stop(tmp_path, monkeypatch, scenario):
    from tools.curator_host.providers import TERRA
    real_broker = guard._broker
    run, profile, lineage, _, ports = _handshake(tmp_path, monkeypatch)
    route = json.loads((run / 'route.json').read_bytes())
    route['model'].update(
        id=TERRA, contextWindow=1_050_000, maxTokens=16_384,
        cost=dict(input=1, output=5, cacheRead=0.05, cacheWrite=1.25),
        compat=dict(openRouterRouting=dict(only=['openai'], allow_fallbacks=False)),
    )
    manifest_before = (run / 'manifest.json').read_bytes()
    Ledger.create(profile['lineage']['key'], '10', '3', '2099-01-01T00:00:00Z',
                  path=Ledger.path_for(tmp_path / '.runtime', profile['authorization']['id']),
                  policy_sha256=profile['authorization']['policy_sha256'])
    # Use the real broker wiring and a ledger-only workload. All spawned children are stand-ins.
    brokers = []
    threshold = '3.23456789'
    observed_at = time.time()
    calls = []
    notify_entered, release_notify = threading.Event(), threading.Event()

    def build_broker(profile, _route, config, directory, **options):
        broker, caps, expires = real_broker(profile, route, config, directory, **options)
        brokers.append(broker)
        if scenario == 'envelope-expiring':
            expires = time.time() + profile['finish_up']['grace_seconds'] / 2
        return broker, caps, expires

    def publish(directory, session, cause, observed=None, hard_deadline=None, **options):
        if cause == CAUSE_OPERATOR:
            calls.append((observed, threading.current_thread()))
            if scenario == 'retry' and len(calls) == 1:
                raise OSError('transient finish-up write failure')
            if scenario == 'pause-during':
                notify_entered.set()
                assert release_notify.wait(5)
        return request_finish_up(directory, session, cause, observed, hard_deadline, **options)

    monkeypatch.setattr(guard, 'preflight', lambda *_, **__: (profile, route, {}))
    monkeypatch.setattr(guard, '_broker', build_broker)
    monkeypatch.setattr(guard, 'request_finish_up', publish)

    def spawn(argv, **kwargs):
        assert threshold not in repr((argv, kwargs['env']))
        if 'harness.viewer' in argv:
            return viewer_double(argv, kwargs)
        if 'tools.campaign_run' in argv:
            return custodian_double(run, profile, '''
while not (_run / 'fixture-done').exists():
    time.sleep(.01)
''', [], kwargs)
        return subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session=True)

    if scenario in ('disk-pressure', 'spend-reserve-reached'):
        request_finish_up(run, SESSION, scenario)
    prior = read_finish_up_request(run, SESSION)

    def drive():
        try:
            assert wait_for((run / 'released').exists, timeout=5)
            broker, = brokers
            ledger = broker.ledger
            winner = prior
            if scenario == 'envelope-expiring':
                assert wait_for((run / FINISH_UP_REQUEST).exists, timeout=5)
                winner = read_finish_up_request(run, SESSION)
                assert winner['cause'] == scenario and winner['hard_deadline'] is not None
            if scenario == 'pause-before':
                assert _pause_http(ports[0])[0] == 200

            def cross():
                decision = ledger.place_hold(ledger.envelope_id, SESSION, 'curator', '4', broker.instance_id,
                                             time.time() + 30, now=observed_at)
                assert decision.admitted
                ledger.settle_hold(decision.hold_id, Decimal('0.01'))
                assert ledger.session_commitment(SESSION) == '0.01'

            if scenario == 'pause-during':
                with ThreadPoolExecutor(1) as notifier:
                    crossing = notifier.submit(cross)
                    try:
                        assert notify_entered.wait(5)
                        assert _pause_http(ports[0])[0] == 200
                        assert not crossing.done()
                    finally:
                        release_notify.set()
                    crossing.result(timeout=5)
            else:
                cross()
                if scenario == 'pause-before':
                    assert read_finish_up_request(run, SESSION) is None
                    assert calls == []
                elif scenario == 'retry':
                    assert wait_for((run / FINISH_UP_REQUEST).exists, timeout=5)
                    assert calls == [(observed_at, threading.current_thread()), (observed_at, threading.main_thread())]
                    assert any(e['event'] == 'study-stop-notify-failed' and e['error'] == 'OSError' for e in broker.events)
                else:
                    assert calls == [(observed_at, threading.current_thread())]

            if winner is not None:
                assert read_finish_up_request(run, SESSION) == winner
            elif scenario != 'pause-before':
                record = read_finish_up_request(run, SESSION)
                assert (record['schema'], record['cause'], record['observed_at']) == (
                    'finish-up-request/1', CAUSE_OPERATOR, observed_at)
                assert threshold not in repr(record)
        finally:
            (run / 'fixture-done').touch()

    with ThreadPoolExecutor(1) as operator:
        driving = operator.submit(drive)
        terminal = guard.run_supervised(run, popen=spawn, upstream_override='http://127.0.0.1:9',
                                        commitment_stop_usd=threshold)
        driving.result(timeout=5)
    assert (run / 'manifest.json').read_bytes() == manifest_before
    if scenario.startswith('pause-'):
        assert terminal['outcome'] == 'paused'
        assert lineage.read()[0]['claim']['state'] == 'paused_terminal'


@pytest.mark.parametrize('threshold', ['0', '-1', '1.0', '1e-3', 'NaN'])
def test_supervision_rejects_invalid_commitment_stop_before_launch(tmp_path, monkeypatch, threshold):
    preflight = Mock(side_effect=AssertionError('preflight ran with an invalid threshold'))
    monkeypatch.setattr(guard, 'preflight', preflight)
    with pytest.raises(ValueError, match='(canonical USD|positive USD)'):
        guard.main(['--run', str(tmp_path), '--commitment-stop-usd', threshold])
    preflight.assert_not_called()


def test_supervision_rejects_commitment_stop_at_or_below_concurrent_hold_floor_before_claim(tmp_path, monkeypatch):
    from tools.curator_host import live_runner
    from tools.curator_host.providers import TERRA

    runtime = live_runner.host_runtime
    arm = next(name for name, spec in runtime.ARMS.items() if spec.model == TERRA and spec.flex_provider)
    curator_cfg = dict(
        schema=live_runner.CONFIG_SCHEMA, knowledge_root=str(tmp_path / '.runtime/state/knowledge/fixture'),
        arm=arm, service_tier='flex', flex_escalation={}, upstream='http://127.0.0.1:9',
        host={**runtime.HOST_DEFAULTS, 'max_output_tokens': 16_384},
    )
    run, profile = package(tmp_path, curator=curator_cfg)
    route_path = run / 'route.json'
    route = json.loads(route_path.read_bytes())
    route['model'].update(
        id=TERRA, contextWindow=1_050_000, maxTokens=16_384,
        cost=dict(input=1, output=5, cacheRead=0.05, cacheWrite=1.25),
        compat=dict(openRouterRouting=dict(only=['openai'], allow_fallbacks=False)),
    )
    route_path.write_text(json.dumps(route))
    profile['files']['route.json'] = file_sha256(route_path)
    (run / 'manifest.json').write_text(json.dumps(profile))
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    monkeypatch.setattr(guard, 'ROOT', tmp_path)
    monkeypatch.setattr(guard, 'preflight', lambda *_, **__: (profile, route, {}))
    monkeypatch.setattr(guard, 'credential', Mock(side_effect=AssertionError('credential read')))
    for bad in ('3.7', '5.49576'):
        with pytest.raises(ValueError, match=r'must exceed concurrent active-lane hold floor 5\.49576 USD'):
            guard.run_supervised(run, root=tmp_path, upstream_override='http://127.0.0.1:9',
                                 commitment_stop_usd=bad)
        # Claim must never be acquired when the floor check refuses.
        assert lineage.read()[0]['claim'] is None
    # Single-lane check computes $2.74788 and refuses equal/below without reading credentials.
    assert guard._commitment_stop_floor(route, None) == Decimal('2.74788')
    # Generic route without static prompt_bound_tokens fails closed before acquiring a launch claim.
    unbounded_route = json.loads(json.dumps(route))
    unbounded_route['model']['id'] = 'fixture/unbounded'
    monkeypatch.setattr(guard, 'preflight', lambda *_, **__: (profile, unbounded_route, {}))
    with pytest.raises(ValueError, match='static prompt token ceiling'):
        guard.run_supervised(run, root=tmp_path, upstream_override='http://127.0.0.1:9',
                             commitment_stop_usd='10.5')
    assert lineage.read()[0]['claim'] is None


def test_supervision_rejects_finish_reserve_below_foreground_hold_before_claim(tmp_path, monkeypatch):
    from tools.curator_host.providers import TERRA

    run, profile = package(tmp_path)
    route_path = run / 'route.json'
    route = json.loads(route_path.read_bytes())
    route['model'].update(
        id=TERRA, contextWindow=1_050_000, maxTokens=16_384,
        cost=dict(input=1, output=5, cacheRead=0.05, cacheWrite=1.25),
        compat=dict(openRouterRouting=dict(only=['openai'], allow_fallbacks=False)),
    )
    route_path.write_text(json.dumps(route))
    profile['files']['route.json'] = file_sha256(route_path)
    (run / 'manifest.json').write_text(json.dumps(profile))
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    ledger_path = Ledger.path_for(tmp_path / '.runtime', profile['authorization']['id'])
    monkeypatch.setattr(guard, 'ROOT', tmp_path)
    monkeypatch.setattr(guard, 'preflight', lambda *_, **__: (profile, route, {}))
    monkeypatch.setattr(guard, 'credential', Mock(side_effect=AssertionError('credential read')))
    # Missing ledger or inactive/mismatched envelopes report envelope binding failure (not reserve error) before claim.
    if ledger_path.exists():
        ledger_path.unlink()
    with pytest.raises(ValueError, match='active authorized envelope'):
        guard.run_supervised(run, root=tmp_path, upstream_override='http://127.0.0.1:9')
    assert lineage.read()[0]['claim'] is None

    for bad_env in ('revoked', 'expired', 'wrong-lineage', 'wrong-policy'):
        if ledger_path.exists():
            ledger_path.unlink()
        key = 'other-lineage' if bad_env == 'wrong-lineage' else profile['lineage']['key']
        policy = ('f' * 64) if bad_env == 'wrong-policy' else profile['authorization']['policy_sha256']
        expires = '2020-01-01T00:00:00Z' if bad_env == 'expired' else '2099-01-01T00:00:00Z'
        created = Ledger.create(key, '10', '0', expires, path=ledger_path, policy_sha256=policy,
                                now=(1_500_000_000.0 if bad_env == 'expired' else None))
        if bad_env == 'revoked':
            created.revoke()
        with pytest.raises(ValueError, match='active authorized envelope'):
            guard.run_supervised(run, root=tmp_path, upstream_override='http://127.0.0.1:9')
        assert lineage.read()[0]['claim'] is None

    for bad in ('0', '2', '2.74787'):
        if ledger_path.exists():
            ledger_path.unlink()
        Ledger.create(profile['lineage']['key'], '10', bad, '2099-01-01T00:00:00Z',
                      path=ledger_path, policy_sha256=profile['authorization']['policy_sha256'])
        with pytest.raises(ValueError, match=r'at least one foreground player hold \(2\.74788 USD\)'):
            guard.run_supervised(run, root=tmp_path, upstream_override='http://127.0.0.1:9')
        assert lineage.read()[0]['claim'] is None
    # Exact floor passes _broker validation with loopback override without reading credentials.
    ledger_path.unlink()
    Ledger.create(profile['lineage']['key'], '10', '2.74788', '2099-01-01T00:00:00Z',
                  path=ledger_path, policy_sha256=profile['authorization']['policy_sha256'])
    broker, caps, _ = guard._broker(profile, route, None, run, root=tmp_path, upstream_override='http://127.0.0.1:9')
    try:
        assert set(caps) == {'player'}
    finally:
        broker.shutdown()

    # Unbounded routes still reject an invalid/missing envelope before acquiring a launch claim.
    unbounded_route = json.loads(json.dumps(route))
    unbounded_route['model']['id'] = 'fixture/unbounded'
    monkeypatch.setattr(guard, 'preflight', lambda *_, **__: (profile, unbounded_route, {}))
    launch_spy = Mock(side_effect=AssertionError('launch claim acquired despite invalid envelope'))
    monkeypatch.setattr(Lineage, 'launch_start_two_phase', launch_spy)
    ledger_path.unlink()
    with pytest.raises(ValueError, match='active authorized envelope'):
        guard.run_supervised(run, root=tmp_path, upstream_override='http://127.0.0.1:9')
    launch_spy.assert_not_called()
    assert lineage.read()[0]['claim'] is None


@pytest.mark.parametrize('failure', ['viewer', 'custodian-timeout', 'curator'])
def test_pre_admission_failure_reaps_every_group_and_releases_nothing(tmp_path, monkeypatch, failure):
    run, profile, lineage, broker, _ = _handshake(tmp_path, monkeypatch, curator=failure == 'curator')
    children = []

    def spawn(argv, **kwargs):
        if 'harness.viewer' in argv:
            assert not kwargs['pass_fds']
            child = viewer_double(argv, kwargs, 'raise SystemExit(3)' if failure == 'viewer' else VIEWER_DOUBLE)
        elif 'tools.campaign_run' in argv:
            fd = int(kwargs['env']['ENACTIVE_SUPERVISOR_FD'])
            assert kwargs['pass_fds'] == (fd,) and stat.S_ISFIFO(os.fstat(fd).st_mode)
            child = custodian_double(run, profile, '', [], kwargs, status=failure != 'custodian-timeout')
        elif 'tools.curator_host.live_runner' in argv:
            assert not kwargs['pass_fds']
            child = subprocess.Popen([sys.executable, '-c', 'raise SystemExit(1)'], **kwargs)
        else:
            pytest.fail(f'Unexpected launch before admission: {argv}')
        children.append(child)
        return child

    started = time.monotonic()
    terminal = guard.run_supervised(run, popen=spawn, readiness_timeout_seconds=2)
    assert time.monotonic() - started < 15
    expected = {'viewer': 'Viewer exited before readiness (viewer)',
                'custodian-timeout': 'Pre-admission readiness timed out (custodian status)',
                'curator': 'Curator runner exited before readiness (curator store poll)'}[failure]
    assert terminal['outcome'] == 'failed_pre_actor' and expected in terminal['reason']
    assert len(children) == {'viewer': 1, 'custodian-timeout': 2, 'curator': 3}[failure]
    assert all(child.poll() is not None and not group_alive(child.pid) for child in children)
    _never_admitted(run)
    broker.revoke_all.assert_not_called()
    broker.shutdown.assert_called_once()
    assert verify_watch_terminal_on_disk(run)[0] == terminal
    assert lineage.read()[0]['claim']['state'] == 'active'
    resume.abandon(run, root=tmp_path)
    assert lineage.read()[0]['claim'] is None


def test_pause_during_pre_admission_wait_wins_and_never_releases_actor_one(tmp_path, monkeypatch):
    run, profile, lineage, broker, ports = _handshake(tmp_path, monkeypatch)
    waiting = threading.Event()

    def spawn(argv, **kwargs):
        if 'harness.viewer' in argv:
            return viewer_double(argv, kwargs)
        if 'tools.campaign_run' in argv:
            waiting.set()  # the custodian never answers status, so the supervisor stays in the handshake
            return custodian_double(run, profile, '', [], kwargs, status=False)
        pytest.fail(f'Unexpected launch before admission: {argv}')

    with ThreadPoolExecutor(max_workers=1) as pool:
        def pause():
            assert waiting.wait(10)
            time.sleep(.3)
            return _pause_http(ports[0], 'fault')

        reply = pool.submit(pause)
        terminal = guard.run_supervised(run, popen=spawn, readiness_timeout_seconds=20)
        assert reply.result(5)[0] == 200
    assert terminal['outcome'] == 'paused' and terminal['reason'] == 'fault'
    assert lineage.read()[0]['claim']['state'] == 'paused_terminal'
    broker.revoke_all.assert_called_once()
    _never_admitted(run)


def test_after_release_killing_the_viewer_never_stops_status_pause_or_the_custodian(tmp_path, monkeypatch):
    run, profile, lineage, broker, ports = _handshake(tmp_path, monkeypatch)
    viewers = []
    custodian_body = """import signal, sys
signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
while True:
    time.sleep(.05)
"""

    def spawn(argv, **kwargs):
        if 'harness.viewer' in argv:
            viewers.append(viewer_double(argv, kwargs))
            return viewers[-1]
        if 'tools.campaign_run' in argv:
            return custodian_double(run, profile, custodian_body, [], kwargs)
        return subprocess.Popen([sys.executable, '-c', 'pass'], **kwargs)

    def after_release():
        end = time.monotonic() + 15
        while not (run / 'released').exists():
            assert time.monotonic() < end
            time.sleep(.02)
        viewers[0].kill()
        viewers[0].wait(5)
        time.sleep(.5)
        status = HTTPConnection('127.0.0.1', ports[0], timeout=5)
        try:
            status.request('GET', '/api/status')
            response = status.getresponse()
            body = json.loads(response.read())
            assert response.status == 200 and body['schema'] == 'computer-status/4'
            status.request('GET', f'/api/source/{SESSION}-1')
            frame_resp = status.getresponse()
            assert frame_resp.status == 200 and frame_resp.read() == b'\x89PNG\r\n\x1a\nfixture'
            status.request('GET', '/api/view/runs')
            assert status.getresponse().status == 503  # the viewer is gone; only its reads degrade
        finally:
            status.close()
        assert not (run / WATCH_TERMINAL_FILE).exists()
        return _pause_http(ports[0], 'other')

    with ThreadPoolExecutor(max_workers=1) as pool:
        reply = pool.submit(after_release)
        terminal = guard.run_supervised(run, popen=spawn)
        assert reply.result(5)[0] == 200
    assert terminal['outcome'] == 'paused' and terminal['reason'] == 'other'
    assert not (run / 'private' / 'admission-release.json').exists()


def test_default_entry_points_preserve_root_none_into_preflight(tmp_path, monkeypatch):
    """P1 #1 regression: omitting `root` keeps `root=None` into `preflight` so production checks clean git state."""
    from tools import campaign_run

    run, profile = package(tmp_path)
    seen = []

    def spy_preflight(directory, *, root=None):
        seen.append(root)
        raise ValueError('stop-after-preflight')

    monkeypatch.setattr(guard, 'preflight', spy_preflight)
    monkeypatch.setattr(campaign_run, 'preflight', spy_preflight)
    with pytest.raises(ValueError, match='stop-after-preflight'):
        guard.run_supervised(run)
    with pytest.raises(ValueError, match='stop-after-preflight'):
        campaign_run.run_campaign(run, capabilities=CAPS, fence_token='f', supervisor_pause_url='http://x/api/pause',
                                  admission_release_token='t', supervisor_fd=0)
    assert seen == [None, None]


def test_pause_or_signal_at_admission_commit_publishes_neither_file(tmp_path):
    """P1 #2 regression: PauseArbiter.admit never runs commit_admission when Pause or cancellation won."""
    directory, _ = _wire_fixture(tmp_path)
    revoked = Mock()
    arbiter = guard.PauseArbiter(directory, SESSION, revoked)
    committed = Mock()
    assert arbiter.admit(committed, cancelled=lambda: True) is False
    committed.assert_not_called()
    assert arbiter.won() is True
    revoked.assert_called_once()

    dir2 = tmp_path / 'pause-wins'
    dir2.mkdir()
    arbiter2 = guard.PauseArbiter(dir2, SESSION, Mock())
    assert arbiter2.request('loop')[0] == 200
    committed2 = Mock()
    assert arbiter2.admit(committed2) is False
    committed2.assert_not_called()

    # R2 #1 regression: a signal arriving during check_ready still wins before commit_admission.
    dir3 = tmp_path / 'signal-during-check'
    dir3.mkdir()
    arbiter3 = guard.PauseArbiter(dir3, SESSION, Mock())
    cancelled = threading.Event()
    committed3 = Mock()
    assert arbiter3.admit(committed3, cancelled=cancelled.is_set, check_ready=cancelled.set) is False
    committed3.assert_not_called()
    assert arbiter3.won() is True


@pytest.mark.parametrize('fault', ['no-marker', 'stop-requested', 'dead-native'])
def test_custodian_status_requires_ready_marker_and_healthy_native_target(tmp_path, monkeypatch, fault):
    """P2 #3 / R2 #3 regression: missing ready.json, stop_requested=True, or dead native fails readiness."""
    run, profile, lineage, _, _ = _handshake(tmp_path, monkeypatch)

    def spawn(argv, **kwargs):
        if 'harness.viewer' in argv:
            return viewer_double(argv, kwargs)
        if 'tools.campaign_run' in argv:
            return custodian_double(
                run, profile, '', [], kwargs, status=True,
                ready_marker=fault != 'no-marker',
                stop_requested=fault == 'stop-requested',
                native_returncode=1 if fault == 'dead-native' else None,
            )
        pytest.fail(f'Unexpected launch: {argv}')

    terminal = guard.run_supervised(run, popen=spawn, readiness_timeout_seconds=1.5)
    assert terminal['outcome'] == 'failed_pre_actor'
    assert 'custodian status' in terminal['reason']
    _never_admitted(run)


def test_orphaned_native_process_group_is_reaped_when_custodian_crashes_before_cleanup(tmp_path):
    """P2 #4 regression: a native group recorded in `native-process.json` is reaped even if custodian died hard."""
    import signal

    run = tmp_path / 'run'
    run.mkdir()
    # Spawn through a short-lived parent that exits immediately (reparenting the orphan to PID 1, like a crashed custodian).
    spawn_orphan = (
        'import subprocess, sys; '
        'p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], '
        'stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); '
        'print(p.pid)'
    )
    orphan_pid = int(subprocess.check_output([sys.executable, '-c', spawn_orphan], text=True).strip())
    try:
        (run / 'native-process.json').write_text(json.dumps(dict(
            schema='computer-process/1', pid=orphan_pid, pgid=orphan_pid, session=SESSION)))
        assert group_alive(orphan_pid)
        guard._reap_orphaned_native(run, SESSION, None)
        assert not group_alive(orphan_pid)
    finally:
        if group_alive(orphan_pid):
            try:
                os.killpg(orphan_pid, signal.SIGKILL)
            except OSError:
                pass


def test_broker_holds_dispatch_until_admitted_and_runner_poll_requires_fresh_timestamp(tmp_path):
    """P2 #5 regression: broker refuses requests before admission; stale curator polls are ignored."""
    from tools.curator_host.providers import OPENROUTER
    from tools.spend_authorization import Ledger
    from tools.spend_broker import DISPATCHED_HEADER, ProviderRoute, SpendBroker
    from harness.curator.proxy import Price
    from decimal import Decimal

    runner_dir = tmp_path / 'curator-runner'
    runner_dir.mkdir()
    (runner_dir / 'status.json').write_text(json.dumps(dict(
        schema='curator-runner-status/3', session=SESSION, state='polling')))
    (runner_dir / 'polls.jsonl').write_text(json.dumps(dict(
        schema='curator-runner-poll/4', poll_id=1, outcome='read', began_wall=100.0)) + '\n')
    assert guard._runner_polled(runner_dir, SESSION, min_began_wall=200.0) is False
    assert guard._runner_polled(runner_dir, SESSION, min_began_wall=100.0) is True

    ledger = Ledger.create('test-gate', '1', '0', '2099-01-01T00:00:00Z', path=tmp_path / 'ledger.sqlite3')
    route = ProviderRoute('router', OPENROUTER, 'http://127.0.0.1:9', 'local-stand-in',
                          {'m': Price(Decimal(1), Decimal(1), Decimal(1), Decimal(1))})
    broker = SpendBroker(ledger, route, hold_until_admitted=True)
    port = broker.start()
    token = broker.issue_token('curator', SESSION)['token']
    try:
        conn = HTTPConnection('127.0.0.1', port, timeout=5)
        try:
            conn.request('POST', f'/cap/{token}/api/v1/chat/completions', b'{}', {'Content-Type': 'application/json'})
            resp = conn.getresponse()
            body = json.loads(resp.read())
            assert resp.status == 403 and body['error']['code'] == 'admission-pending'
            assert resp.getheader(DISPATCHED_HEADER) == '0'
        finally:
            conn.close()
        assert ledger.status(include_holds=True)['holds'] == []
    finally:
        broker.shutdown()


def _slow_upstream_sse(started: threading.Event, release: threading.Event, cost_usd: str = '0.0042'):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    body = (
        b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\n'
        + f'data: {{"choices":[],"usage":{{"prompt_tokens":10,"completion_tokens":5,"cost":{cost_usd}}}}}\n\n'.encode()
        + b'data: [DONE]\n\n'
    )

    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, *_args):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get('content-length', '0')))
            started.set()
            if not release.wait(5):
                return
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
                self.wfile.flush()
            except OSError:
                pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def test_failed_non_pause_closeout_quiesces_inflight_curator_stream_before_sigterm(tmp_path, monkeypatch):
    """Non-Pause teardown closes background admission and lets an in-flight curator stream settle before SIGTERM."""
    from decimal import Decimal
    from harness.curator.proxy import Price
    from tools.curator_host.providers import OPENROUTER
    from tools.spend_authorization import Ledger
    from tools.spend_broker import DISPATCHED_HEADER, ProviderRoute, SpendBroker

    started, release = threading.Event(), threading.Event()
    upstream = _slow_upstream_sse(started, release, '0.0042')
    ledger = Ledger.create('test-quiesce', '10', '1', '2099-01-01T00:00:00Z', path=tmp_path / 'ledger.sqlite3')
    route = ProviderRoute('router', OPENROUTER, f'http://127.0.0.1:{upstream.server_port}', 'local-stand-in',
                          {'m': Price(Decimal(1), Decimal(1), Decimal(1), Decimal(1))})
    broker = SpendBroker(ledger, route, hold_until_admitted=True)
    broker.start()
    try:
        player_cap = broker.issue_token('player', SESSION)['base_url']
        curator_cap = broker.issue_token('curator', SESSION)['base_url']
        run, profile = package(tmp_path)
        lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
        supervised(run, profile, lineage, broker, {'player': player_cap, 'curator': curator_cap}, monkeypatch, tmp_path)

        second_status = {}
        curator_inflight = None

        def run_curator_stream():
            from urllib.parse import urlsplit
            parts = urlsplit(curator_cap)
            conn = HTTPConnection(parts.hostname, parts.port, timeout=5)
            payload = json.dumps(dict(
                model='m', service_tier='default', stream=True, stream_options=dict(include_usage=True),
                messages=[dict(role='user', content='hi')], max_completion_tokens=16)).encode()
            try:
                conn.request('POST', parts.path + '/api/v1/chat/completions', payload,
                             {'Content-Type': 'application/json', 'X-Enactive-Request-Id': 'req-c1',
                              'X-Enactive-Actor-Id': 'curator-1'})
                resp = conn.getresponse()
                resp.read()
                second_status['first'] = resp.status
            finally:
                conn.close()

        def try_second_after_closing():
            assert started.wait(5)
            # Wait until close_background_admission() has been called by supervisor teardown, then probe.
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and not broker._background_closed:
                time.sleep(0.02)
            from urllib.parse import urlsplit
            parts = urlsplit(curator_cap)
            conn = HTTPConnection(parts.hostname, parts.port, timeout=5)
            payload = json.dumps(dict(
                model='m', service_tier='default', stream=True, stream_options=dict(include_usage=True),
                messages=[dict(role='user', content='hi')], max_completion_tokens=16)).encode()
            try:
                conn.request('POST', parts.path + '/api/v1/chat/completions', payload,
                             {'Content-Type': 'application/json', 'X-Enactive-Request-Id': 'req-c2',
                              'X-Enactive-Actor-Id': 'curator-1'})
                resp = conn.getresponse()
                body = json.loads(resp.read())
                second_status['second'] = (resp.status, body['error']['code'], resp.getheader(DISPATCHED_HEADER))
            finally:
                conn.close()
                release.set()

        def spawn(argv, **kwargs):
            nonlocal curator_inflight
            if 'harness.viewer' in argv:
                return viewer_double(argv, kwargs)
            if 'tools.campaign_run' in argv:
                # Start an in-flight curator stream after admission, then exit failed (non-Pause).
                curator_inflight = threading.Thread(target=run_curator_stream, daemon=True)
                probe = threading.Thread(target=try_second_after_closing, daemon=True)

                def trigger():
                    deadline = time.monotonic() + 5
                    while time.monotonic() < deadline and not (run / 'private' / guard.ADMISSION_RELEASE_FILE).exists():
                        time.sleep(0.02)
                    curator_inflight.start()
                    probe.start()

                threading.Thread(target=trigger, daemon=True).start()
                return custodian_double(run, profile, 'import time; time.sleep(0.35); raise SystemExit(1)', [], kwargs)
            return subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session=True)

        terminal = guard.run_supervised(run, popen=spawn, background_quiesce_seconds=5.0)
        curator_inflight.join(timeout=5)
        assert terminal['outcome'] == 'failed_pre_actor'
        assert second_status['first'] == 200
        assert second_status['second'] == (402, 'broker-closing', '0')
        holds = ledger.status(include_holds=True)['holds']
        assert [(h['lane'], h['state'], h['settled_usd']) for h in holds] == [('curator', 'settled', '0.0042')]
    finally:
        release.set()
        broker.shutdown()
        upstream.shutdown()
        upstream.server_close()


def test_pause_during_background_quiescence_still_wins_immediately(tmp_path, monkeypatch):
    """Emergency Pause arriving during non-Pause background quiescence still finishes well under 2 s."""
    from decimal import Decimal
    from harness.curator.proxy import Price
    from tools.curator_host.providers import OPENROUTER
    from tools.spend_authorization import Ledger
    from tools.spend_broker import ProviderRoute, SpendBroker

    started, release = threading.Event(), threading.Event()
    upstream = _slow_upstream_sse(started, release, '0.0042')
    ledger = Ledger.create('test-pause-quiesce', '10', '1', '2099-01-01T00:00:00Z', path=tmp_path / 'ledger.sqlite3')
    route = ProviderRoute('router', OPENROUTER, f'http://127.0.0.1:{upstream.server_port}', 'local-stand-in',
                          {'m': Price(Decimal(1), Decimal(1), Decimal(1), Decimal(1))})
    broker = SpendBroker(ledger, route, hold_until_admitted=True)
    broker.start()
    try:
        player_cap = broker.issue_token('player', SESSION)['base_url']
        curator_cap = broker.issue_token('curator', SESSION)['base_url']
        run, profile = package(tmp_path)
        lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
        supervised(run, profile, lineage, broker, {'player': player_cap, 'curator': curator_cap}, monkeypatch, tmp_path)

        pause_url = {}
        pause_elapsed = {}

        def run_curator_stream():
            from urllib.parse import urlsplit
            parts = urlsplit(curator_cap)
            conn = HTTPConnection(parts.hostname, parts.port, timeout=10)
            payload = json.dumps(dict(
                model='m', service_tier='default', stream=True, stream_options=dict(include_usage=True),
                messages=[dict(role='user', content='hi')], max_completion_tokens=16)).encode()
            try:
                conn.request('POST', parts.path + '/api/v1/chat/completions', payload,
                             {'Content-Type': 'application/json', 'X-Enactive-Request-Id': 'req-c1',
                              'X-Enactive-Actor-Id': 'curator-1'})
                resp = conn.getresponse()
                resp.read()
            except Exception:
                pass
            finally:
                conn.close()

        def trigger_pause_during_quiescence():
            assert started.wait(5)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and not broker._background_closed:
                time.sleep(0.02)
            assert broker._background_closed
            t0 = time.monotonic()
            from urllib.parse import urlsplit
            parts = urlsplit(pause_url['url'])
            conn = HTTPConnection(parts.hostname, parts.port, timeout=5)
            try:
                conn.request('POST', parts.path, b'{"reason":"operator pause"}', {'Content-Type': 'application/json'})
                resp = conn.getresponse()
                resp.read()
                pause_elapsed['status'] = resp.status
                pause_elapsed['seconds'] = time.monotonic() - t0
            finally:
                conn.close()

        def spawn(argv, **kwargs):
            if 'harness.viewer' in argv:
                return viewer_double(argv, kwargs)
            if 'tools.campaign_run' in argv:
                pause_url['url'] = kwargs['env']['ENACTIVE_PAUSE_URL']
                def start_stream():
                    deadline = time.monotonic() + 5
                    while time.monotonic() < deadline and not (run / 'private' / guard.ADMISSION_RELEASE_FILE).exists():
                        time.sleep(0.02)
                    threading.Thread(target=run_curator_stream, daemon=True).start()
                    threading.Thread(target=trigger_pause_during_quiescence, daemon=True).start()
                threading.Thread(target=start_stream, daemon=True).start()
                return custodian_double(run, profile, 'import time; time.sleep(0.35); raise SystemExit(1)', [], kwargs)
            return subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session=True)

        t_supervise = time.monotonic()
        terminal = guard.run_supervised(run, popen=spawn, background_quiesce_seconds=10.0)
        total_elapsed = time.monotonic() - t_supervise
        assert terminal['outcome'] == 'paused'
        assert pause_elapsed['status'] == 200 and pause_elapsed['seconds'] < 2.0
        assert total_elapsed < 5.0  # never waited the 10 s background quiescence cap
    finally:
        release.set()
        broker.shutdown()
        upstream.shutdown()
        upstream.server_close()


def test_resume_refuses_pre_cutover_working_state(tmp_path, resume_launched):
    from hashlib import sha256

    lineage, run = resume_launched
    sealed_with_driver(run)
    commits = lineage.path / 'board-commits'
    commits.mkdir()
    state = dict(schema='player-working-state/4', cut_count=0, revision=1, next_id=1, aim=None,
                 situation='', episode=None, items=[], recent_closed=[])
    raw = json.dumps(dict(session=SESSION, state=state)).encode()
    identity = sha256(raw).hexdigest()
    (commits / f'{identity}.json').write_bytes(raw)
    from tools.campaign_resume import checkpoint_userdir

    with lineage.game_locked():
        checkpoint_userdir(lineage, run, tmp_path / 'user', json.loads((run / 'receipt.json').read_bytes()))
    lineage.advance_on_closeout(run, closeout_sha256=file_sha256(run / WATCH_TERMINAL_FILE),
        save_manifest_sha256=file_sha256(run / 'save-manifest.jsonl'),
        board_tip=dict(ordinal=1, commit_sha256=identity, state_sha256=sha256(json.dumps(state).encode()).hexdigest()))
    with pytest.raises(ValueError, match=r'Checkpoint uses .*player-working-state/4.*Resume requires player-working-state/5'):
        resume.prepare_resume(run, root=tmp_path)
