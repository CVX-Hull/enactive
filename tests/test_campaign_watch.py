"""Actual local socket/HTTP fixtures; no real native target or provider calls."""
from contextlib import contextmanager
from hashlib import sha256
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from harness.computer.launch import close_group
from harness.contracts import CAMPAIGN_RUN, SPECTATOR_VIEW
from tools.campaign_supervision import PauseArbiter
from harness.watch_terminal import write_watch_start_atomic
from tools import campaign_watch as watch

ROOT = Path(__file__).resolve().parents[1]
SESSION = 'a'*32
COMMIT = 'b'*40
PNG = b'synthetic immutable source bytes'
INDEX = (b'<html><head></head><body><button id="pause">Pause</button>'
         b'<div class="frame-shell"></div></body></html>')
VIEW_BODY = json.dumps(dict(schema=SPECTATOR_VIEW), separators=(',', ':')).encode()
VIEWER_SCRIPT = (
    'import http.server,sys\n'
    'class H(http.server.BaseHTTPRequestHandler):\n'
    '    def log_message(self,*a):pass\n'
    '    def do_GET(self):\n'
    f'        d={VIEW_BODY!r}\n'
    '        self.send_response(200);self.send_header("Content-Type","application/json")\n'
    '        self.send_header("Content-Length",str(len(d)));self.end_headers();self.wfile.write(d)\n'
    'http.server.ThreadingHTTPServer(("127.0.0.1",int(sys.argv[1])),H).serve_forever()\n')


def unused_port():
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        return probe.getsockname()[1]


def put(path, value):
    path.write_text(json.dumps(value))


@contextmanager
def fixture(tmp_path, *, viewer='thread'):
    state = dict(block=False, fetching=threading.Event(), unblock=threading.Event(), paused=False,
                 status_session=SESSION, native=None, reason=None, source_bytes=PNG, pause_body=None,
                 view=dict(status=200, media='application/json', body=VIEW_BODY,
                           declared=None, delay=0, paths=[]))
    class Upstream(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path == '/api/status':
                value = dict(schema='computer-status/3', session=state['status_session'],
                    native_returncode=state['native'],
                    stop=dict(stop_requested=state['paused'], reason=state['reason']))
                data = json.dumps(value).encode()
            elif self.path.startswith('/api/source/'):
                state['fetching'].set()
                if state['block']:
                    state['unblock'].wait(3)
                data = state['source_bytes']
            else:
                self.send_error(404); return
            self.send_response(200); self.send_header('Content-Length', str(len(data))); self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_POST(self):
            state['paused'] = True
            state['pause_body'] = self.rfile.read(int(self.headers['Content-Length']))
            data = json.dumps(dict(schema='computer-pause/1', session=SESSION,
                                   stop=dict(stop_requested=True))).encode()
            self.send_response(200); self.send_header('Content-Length', str(len(data))); self.end_headers()
            self.wfile.write(data)

    class Viewer(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            view = state['view']
            view['paths'].append(self.path)
            time.sleep(view['delay'])
            body = view['body']
            try:
                if view.get('trickle'):
                    self.send_response(200); self.send_header('Content-Type', 'application/json')
                    self.send_header('Content-Length', '100'); self.end_headers()
                    for _ in range(100):
                        self.wfile.write(b' '); self.wfile.flush(); time.sleep(.1)
                    return
                self.send_response(view['status'])
                self.send_header('Content-Type', view['media'])
                self.send_header('Content-Length', str(len(body) if view['declared'] is None else view['declared']))
                self.send_header('Content-Security-Policy', "default-src *; script-src 'unsafe-inline'")
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Upstream)
    serving = threading.Thread(target=server.serve_forever, daemon=True); serving.start()
    web = tmp_path/'web'
    (web/'app').mkdir(parents=True); (web/'vendor').mkdir(); (web/'private').mkdir()
    (web/'index.html').write_bytes(INDEX)
    (web/'app'/'main.js').write_text('export const ready = true;')
    (web/'app'/'style.css').write_text('body{margin:0}')
    (web/'vendor'/'chart.js').write_text('/* vendored */')
    (web/'app'/'notes.txt').write_text('not a served type')
    (web/'private'/'secret.js').write_text('not under app or vendor')
    (tmp_path/'outside.js').write_text('outside the web root')
    (web/'app'/'link.js').symlink_to(tmp_path/'outside.js')
    viewing = viewer_process = None
    if viewer == 'process':
        port_of_viewer = unused_port()
        viewer_process = subprocess.Popen([sys.executable, '-c', VIEWER_SCRIPT, str(port_of_viewer)],
                                          start_new_session=True)
    elif viewer == 'thread':
        viewing = ThreadingHTTPServer(('127.0.0.1', 0), Viewer)
        threading.Thread(target=viewing.serve_forever, daemon=True).start()
        port_of_viewer = viewing.server_port
    else:
        port_of_viewer = unused_port()
    manifest = tmp_path / 'manifest.json'
    put(manifest, dict(schema=CAMPAIGN_RUN, session=SESSION, source_commit=COMMIT,
                       lineage=dict(claim_id='c' * 32)))
    write_watch_start_atomic(tmp_path, dict(schema='campaign-watch-start/5', session=SESSION,
        claim_id='c' * 32, source_commit=COMMIT, manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),
        viewer_port=port_of_viewer))
    arbiter = PauseArbiter(tmp_path, SESSION, lambda: state.update(paused=True))
    gateway = watch.gateway(tmp_path, SESSION, COMMIT, server.server_port, arbiter.request,
                            viewer_port=port_of_viewer, web=web)
    thread = threading.Thread(target=gateway.serve_forever, daemon=True)
    thread.start()
    port = gateway.server_port
    try:
        def reply(path, form=None, origin=True):
            connection = HTTPConnection('127.0.0.1', port, timeout=8)
            try:
                headers = {'Content-Type': 'application/json'}
                if origin:
                    headers['Origin'] = f'http://127.0.0.1:{port}'
                connection.request('GET' if form is None else 'POST', path,
                                   None if form is None else json.dumps(form), headers)
                response = connection.getresponse()
                return response, response.read()
            finally:
                connection.close()

        def call(path, form=None, origin=True):
            response, data = reply(path, form, origin)
            return response.status, data
        yield SimpleNamespace(state=state, call=call, reply=reply, arbiter=arbiter, port=port,
                              viewer_process=viewer_process, web=web)
    finally:
        state['unblock'].set()
        gateway.shutdown()
        gateway.server_close()
        thread.join(2)
        if viewer_process is not None:
            close_group(viewer_process)
        if viewing is not None:
            viewing.shutdown()
            viewing.server_close()
        server.shutdown()
        server.server_close()
        serving.join(2)


def test_gateway_serves_page_frames_and_only_pause_mutation(tmp_path):
    with fixture(tmp_path) as f:
        assert f.call('/') == (200, INDEX)
        assert f.call('/api/source/' + SESSION + '-91') == (200, PNG)
        assert f.call('/api/status')[0] == 200
        assert f.call('/api/tool', {})[0] == 403
        assert f.call('/api/pause', {'reason': 'fault'})[0] == 200
        assert f.state['paused'] and f.state['pause_body'] is None
        assert f.arbiter.reason == 'fault'


@pytest.mark.parametrize('change', [dict(schema='campaign-watch-start/4'), dict(viewer_port=5001),
    dict(session='c'*32), dict(source_commit='d'*40), dict(claim_id='f'*32),
    dict(manifest_sha256=sha256(b'{"other":1}').hexdigest())])
def test_gateway_refuses_old_or_mismatched_watch_start(tmp_path, change):
    manifest = tmp_path / 'manifest.json'
    put(manifest, dict(schema=CAMPAIGN_RUN, session=SESSION, source_commit=COMMIT,
                       lineage=dict(claim_id='c' * 32)))
    opening =dict(schema='campaign-watch-start/5', session=SESSION, source_commit=COMMIT, claim_id='c'*32,
                   manifest_sha256=sha256(manifest.read_bytes()).hexdigest(), viewer_port=5000)
    put(tmp_path / 'watch-start.json', opening | change)
    with pytest.raises(ValueError):
        watch.gateway(tmp_path, SESSION, COMMIT, 1, lambda _: None, viewer_port=5000)


@pytest.mark.parametrize(('body', 'reason'), [(dict(reason=k), k) for k in watch.PAUSE_REASONS] +
    [(value, watch.UNSPECIFIED) for value in ({}, {'reason': 'unknown'}, {'reason': []}, [], 'loop')])
def test_pause_preserves_bounded_reason(tmp_path, body, reason):
    with fixture(tmp_path) as f:
        assert f.call('/api/pause', body)[0] == 200
        assert f.arbiter.reason == reason


def test_blocked_source_read_cannot_delay_pause(tmp_path):
    with fixture(tmp_path) as f:
        f.state['block'] = True
        read = threading.Thread(target=f.call, args=('/api/source/' + SESSION + '-91',))
        read.start()
        assert f.state['fetching'].wait(1)
        assert f.call('/api/pause', {'reason': 'fault'})[0] == 200
        assert read.is_alive()
        f.state['unblock'].set()
        read.join(2)


def test_viewer_json_and_png_pass_with_gateway_owned_headers(tmp_path):
    with fixture(tmp_path) as f:
        response, data = f.reply('/api/view/runs?limit=5')
        assert response.status == 200 and json.loads(data) == {'schema': SPECTATOR_VIEW}
        assert f.state['view']['paths'] == ['/api/view/runs?limit=5']
        assert response.getheader('Content-Type') == 'application/json'
        policy = response.getheader('Content-Security-Policy')
        assert policy.startswith("default-src 'self'") and 'unsafe-inline' not in policy
        assert response.getheader('X-Content-Type-Options') == 'nosniff'
        assert response.getheader('Cache-Control') == 'no-store'
        f.state['view'].update(media='image/png; charset=binary', body=b'\x89PNG viewer bytes')
        response, data = f.reply('/api/view/run/'+SESSION+'/frame/'+SESSION+'-1')
        assert response.status == 200 and data == b'\x89PNG viewer bytes'
        assert response.getheader('Content-Type') == 'image/png'
        f.state['view'].update(media='application/json', status=404, body=b'{"error":"unknown run"}')
        assert f.call('/api/view/run/other/summary')[0] == 404


@pytest.mark.parametrize('media', ['text/html', 'text/html; charset=utf-8', 'text/javascript',
                                   'application/javascript', 'image/svg+xml', 'application/octet-stream', ''])
def test_forwarding_refuses_html_script_and_untyped_viewer_responses(tmp_path, media):
    with fixture(tmp_path) as f:
        f.state['view'].update(media=media, body=b'<script>alert(1)</script>')
        code, data = f.call('/api/view/runs')
        assert code == 502 and b'<script' not in data


@pytest.mark.parametrize('declared', [None, 4*1024*1024+1])
def test_forwarding_refuses_oversize_bodies_declared_or_not(tmp_path, declared):
    with fixture(tmp_path) as f:
        f.state['view'].update(body=b'{"pad":"' + b'x'*(4*1024*1024) + b'"}', declared=declared)
        assert f.call('/api/view/runs')[0] == 502
        f.state['view'].update(body=b'{"ok":true}', declared=None)
        assert f.call('/api/view/runs')[0] == 200


def test_forwarding_accepts_a_body_exactly_at_the_cap(tmp_path):
    with fixture(tmp_path) as f:
        body = b'{"pad":"' + b'x'*(4*1024*1024-10) + b'"}'
        assert len(body) == 4*1024*1024
        f.state['view'].update(body=body)
        code, data = f.call('/api/view/runs')
        assert code == 200 and len(data) == 4*1024*1024


@pytest.mark.parametrize('status', [400, 404, 409, 413])
def test_documented_viewer_statuses_pass_through(tmp_path, status):
    with fixture(tmp_path) as f:
        f.state['view'].update(status=status, media='application/json', body=b'{"error":"documented"}')
        code, data = f.call('/api/view/runs')
        assert code == status and json.loads(data) == {'error': 'documented'}


@pytest.mark.parametrize('status', [301, 401, 429, 500, 502, 503])
def test_viewer_failure_statuses_become_unavailable(tmp_path, status):
    with fixture(tmp_path) as f:
        f.state['view'].update(status=status)
        code, data = f.call('/api/view/runs')
        assert code == 503 and json.loads(data) == {'viewer': 'unavailable'}


@pytest.mark.parametrize('path', ['/api/view/../status', '/api/view/%00x#', '/api/viewer/runs',
                                  '/api/view'])
def test_forwarding_only_takes_view_routes(tmp_path, path):
    with fixture(tmp_path) as f:
        assert f.call(path)[0] in (403, 404)
        assert f.state['view']['paths'] == []


def test_unreachable_viewer_is_unavailable_and_never_blocks_pause_status_or_frames(tmp_path):
    with fixture(tmp_path, viewer='absent') as f:
        code, data = f.call('/api/view/runs')
        assert code == 503 and json.loads(data) == {'viewer': 'unavailable'}
        assert f.call('/api/status')[0] == 200
        assert f.call('/api/source/'+SESSION+'-91') == (200, PNG)
        assert f.call('/api/pause', {'reason': 'fault'})[0] == 200
        assert f.state['paused']


def test_killed_viewer_mid_run_leaves_status_frames_and_pause_working(tmp_path):
    with fixture(tmp_path, viewer='process') as f:
        deadline = time.monotonic()+5
        while True:
            code, data = f.call('/api/view/runs')
            if code == 200 or time.monotonic() > deadline:
                break
            time.sleep(.05)
        assert code == 200 and json.loads(data)['schema'] == SPECTATOR_VIEW
        os.killpg(f.viewer_process.pid, signal.SIGKILL)
        f.viewer_process.wait(3)
        assert json.loads(f.call('/api/view/runs')[1]) == {'viewer': 'unavailable'}
        assert not f.state['paused']
        assert f.call('/api/source/'+SESSION+'-91') == (200, PNG)
        assert f.call('/api/status')[0] == 200
        assert f.call('/api/pause', {'reason': 'loop'})[0] == 200
        assert f.state['paused']
        assert f.arbiter.reason == 'loop'


def test_slow_viewer_times_out_without_delaying_pause_or_status(tmp_path):
    with fixture(tmp_path) as f:
        f.state['view'].update(delay=4)
        outcome = []
        slow = threading.Thread(target=lambda: outcome.append((f.call('/api/view/runs'), time.monotonic())))
        started = time.monotonic()
        slow.start()
        time.sleep(.3)
        began = time.monotonic()
        assert f.call('/api/source/'+SESSION+'-91') == (200, PNG)
        assert f.call('/api/status')[0] == 200
        assert f.call('/api/pause', {'reason': 'other'})[0] == 200
        assert time.monotonic()-began < 1.5
        slow.join(6)
        (code, data), finished = outcome[0]
        assert code == 503 and json.loads(data) == {'viewer': 'unavailable'}
        assert 1.8 <= finished-started < 3.5


def test_slow_trickling_viewer_cannot_exceed_the_total_deadline(tmp_path):
    with fixture(tmp_path) as f:
        f.state['view'].update(trickle=True)
        started = time.monotonic()
        code, data = f.call('/api/view/runs')
        assert code == 503 and json.loads(data) == {'viewer': 'unavailable'}
        assert time.monotonic()-started < 3.5


def test_gateway_serves_only_the_page_app_and_vendor_files_with_media_types(tmp_path):
    with fixture(tmp_path) as f:
        response, page = f.reply('/')
        assert response.status == 200 and response.getheader('Content-Type').startswith('text/html')
        for path, media, text in [('/app/main.js', 'text/javascript', b'export const ready'),
                                  ('/app/style.css', 'text/css', b'margin'),
                                  ('/vendor/chart.js', 'text/javascript', b'vendored')]:
            response, data = f.reply(path)
            assert response.status == 200 and text in data and response.getheader('Content-Type').startswith(media)
            assert response.getheader('X-Content-Type-Options') == 'nosniff'
        for path in ['/app/notes.txt', '/private/secret.js', '/app/link.js', '/app/missing.js', '/app/', '/app',
                     '/vendor/', '/index.html', '/app.js', '/style.css', '/investigation.js', '/api/activity',
                     '/api/investigation', '/app/../private/secret.js', '/app/%2e%2e/private/secret.js',
                     '/app//main.js', '/../outside.js']:
            assert f.call(path)[0] in (403, 404), path



def test_gateway_refuses_a_hash_bound_archive_manifest(tmp_path):
    manifest = tmp_path/'manifest.json'
    put(manifest, dict(schema='campaign-run/14', session=SESSION, source_commit=COMMIT))
    put(tmp_path/'watch-start.json', dict(schema='campaign-watch-start/4', session=SESSION, source_commit=COMMIT,
        manifest_sha256=sha256(manifest.read_bytes()).hexdigest(), viewer_port=5000))
    with pytest.raises(ValueError, match='current exclusively reserved supervision'):
        watch.gateway(tmp_path, SESSION, COMMIT, 1, lambda _: None, viewer_port=5000)


def _ledger_status(*holds):
    rows = []
    for entry in holds:
        lane, state, usd = entry[:3]
        diag = entry[3] if len(entry) > 3 else {}
        rows.append(dict(session=SESSION, lane=lane, state=state, settled_usd=usd,
                         diagnostic_json=json.dumps(diag)))
    return dict(holds=rows)


def test_spend_reconciliation_catches_zero_and_partial_undercounts_with_exact_precision_and_bounded_reason():
    from tools.campaign_supervision import _wait_session_holds_terminal, reconcile_session_spend
    status = _ledger_status(('player', 'settled', '0.000038'), ('player', 'settled', '0.01'), ('curator', 'settled', '5'))
    zero = reconcile_session_spend(status, SESSION, dict(spend=dict(reported_usd='0')))
    assert zero['diverged'] and zero['broker_comparable_usd'] == '0.010038' and zero['receipt_reported_usd'] == '0'
    partial = reconcile_session_spend(status, SESSION, dict(spend=dict(reported_usd='0.01')))
    assert partial['diverged'] and partial['broker_comparable_usd'] == '0.010038' and partial['receipt_reported_usd'] == '0.01'
    exact = _ledger_status(('player', 'settled', '1'), ('player', 'settled', '0.000000000000000000000000000001'))
    exact_res = reconcile_session_spend(exact, SESSION, dict(spend=dict(reported_usd='0.5')))
    assert exact_res['diverged'] and exact_res['broker_comparable_usd'] == '1.000000000000000000000000000001'
    # Unsettled in-flight hold fails reconciliation instead of silently passing.
    in_flight = _ledger_status(('player', 'dispatched', '0'))
    assert reconcile_session_spend(in_flight, SESSION, dict(spend=dict(reported_usd='0')))['diverged']
    # Waiter polls until a still-settling player hold transitions to settled.
    states = [_ledger_status(('player', 'dispatched', '0')), _ledger_status(('player', 'settled', '0.02'))]
    fake_ledger = type('L', (), {'status': lambda self, timeout=None, include_holds=False: states.pop(0) if len(states) > 1 else states[0]})()
    settled, timed_out = _wait_session_holds_terminal(fake_ledger, SESSION, timeout=0.5)
    assert not timed_out and reconcile_session_spend(settled, SESSION, dict(spend=dict(reported_usd='0.02')))['diverged'] is False
    # A snapshot returned after the monotonic deadline expires fails reconciliation.
    ticks = iter([0.0, 0.5, 2.5])
    slow_clock = type('C', (), {'monotonic': staticmethod(lambda: next(ticks)), 'sleep': staticmethod(lambda _: None)})()
    slow_status, slow_timed_out = _wait_session_holds_terminal(fake_ledger, SESSION, clock=slow_clock, timeout=2.0)
    assert slow_timed_out and reconcile_session_spend(slow_status, SESSION, dict(spend=dict(reported_usd='0.02')), timed_out=slow_timed_out)['diverged']
    huge = _ledger_status(('player', 'settled', '1' + '0' * 1000))
    huge_res = reconcile_session_spend(huge, SESSION, dict(spend=dict(reported_usd='0')))
    assert huge_res['diverged'] and len(huge_res['reason']) <= 240


def test_spend_reconciliation_passes_matching_estimate_only_non200_and_double_precision_holds():
    from tools.campaign_supervision import reconcile_session_spend
    status = _ledger_status(('player', 'settled', '0.004', {'status': 200}),
                            ('player', 'settled', '0.006', {'status': 200}),
                            ('player', 'settled', '0.02', {'accounting_error': 'ValueError', 'status': 200}),
                            ('player', 'settled', '0.05', {'status': 503}))
    # Both SSE 503 (host omits 0.05 -> 0.01) and JSON 502 (host includes 0.05 -> 0.06) pass; out-of-range fails.
    matching = reconcile_session_spend(status, SESSION, dict(spend=dict(reported_usd='0.01')))
    assert not matching['diverged'] and matching['reason'] is None
    assert matching['broker_comparable_usd'] == '0.01' and matching['broker_comparable_max_usd'] == '0.06'
    assert matching['broker_accounting_error_usd'] == '0.02' and matching['broker_non_200_usd'] == '0.05'
    assert matching['broker_actual_usd'] == '0.08'
    json_error = _ledger_status(('player', 'settled', '0.25', {'status': 502}),
                                ('player', 'settled', '0.000038', {'status': 200}))
    assert not reconcile_session_spend(json_error, SESSION, dict(spend=dict(reported_usd='0.250038')))['diverged']
    assert not reconcile_session_spend(json_error, SESSION, dict(spend=dict(reported_usd='0.000038')))['diverged']
    assert reconcile_session_spend(json_error, SESSION, dict(spend=dict(reported_usd='0.5')))['diverged']
    # IEEE-754 double rounding beyond 15 digits does not false-positive against Python Decimal.
    double_rounded = _ledger_status(('player', 'settled', '0.10000000000000001', {'status': 200}))
    assert not reconcile_session_spend(double_rounded, SESSION, dict(spend=dict(reported_usd='0.1')))['diverged']
    estimated = _ledger_status(('player', 'missing_usage', '0.5'), ('curator', 'settled', '2'))
    assert not reconcile_session_spend(estimated, SESSION, dict(spend=dict(reported_usd='0')))['diverged']
    assert not reconcile_session_spend(estimated, SESSION, dict(spend=None))['diverged']
    other = dict(holds=[dict(session='b' * 32, lane='player', state='settled', settled_usd='1', diagnostic_json='{}')])
    assert not reconcile_session_spend(other, SESSION, dict(spend=dict(reported_usd='0')))['diverged']


def test_view_path_accepts_the_punctuation_encode_uri_component_leaves_unescaped(tmp_path):
    with fixture(tmp_path) as f:
        query = "/api/view/run/" + SESSION + "/memory/search?q=" + "a!b'c(d)e*f"
        response, _ = f.reply(query)
        assert response.status == 200 and f.state['view']['paths'][-1] == query
        assert f.call('/api/view/run/' + SESSION + '/x/../y')[0] != 200
