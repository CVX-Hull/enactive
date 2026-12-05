"""Fault suite for the unified spend broker, using loopback HTTP/TLS stand-in upstreams only."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
import sqlite3
import ssl
import subprocess
import threading
import time

import pytest

from harness.curator.proxy import Price, body_token_bound
from harness.finish_up import FINISH_UP_REQUEST, FINISH_UP_SCHEMA, read_finish_up_request
from harness.money import format_usd, is_canonical_usd
from tools.curator_host.providers import OPENROUTER
from tools.spend_authorization import Ledger
from tools.spend_broker import ProviderRoute, SpendBroker, session_affinity, validate_broker_url

MODEL = 'vendor/model-a'
PRICE = Price(Decimal(100), Decimal(100))
ROUTE_PATH = '/api/v1/chat/completions'
SESSION = 'a' * 32
REAL_KEY = 'real-provider-key'
EVENT = b'data: {"choices":[{"index":0,"delta":{"content":"hi"}}]}\n\n'


def request_body(**extra):
    return {**dict(model=MODEL, service_tier='default', stream=True, stream_options=dict(include_usage=True),
                   max_completion_tokens=100, messages=[dict(role='user', content='hi')]), **extra}


def unit_hold(route, request=None) -> Decimal:
    request = request or request_body()
    body = json.dumps(request, separators=(',', ':')).encode()
    tokens = (route.provider.prompt_bound or body_token_bound)(request['model'], body, request)
    return route.prices[request['model']].reservation(tokens, request['max_completion_tokens'])


def sse_with_cost(cost: Decimal | None) -> bytes:
    usage = '{"prompt_tokens":10,"completion_tokens":5' + ('' if cost is None else f',"cost":{format_usd(cost)}') + '}'
    return (b': PROCESSING\n\n' + EVENT + f'data: {{"choices":[],"usage":{usage}}}\n\n'.encode() + b'data: [DONE]\n\n')


class Upstream:
    """A local stand-in provider. `script(handler, connection_number)` decides each reply."""

    def __init__(self, script=None, *, cost=None, tls: tuple[Path, Path] | None = None):
        self.seen, self.connections, self.cost = [], 0, cost
        self.disconnected = threading.Event()
        self.script = script or self.ok
        upstream = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *_args):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers['content-length']))
                upstream.seen.append(dict(path=self.path, headers={k.lower(): v for k, v in self.headers.items()},
                                          body=json.loads(body)))
                upstream.script(self, len(upstream.seen))

        class Server(ThreadingHTTPServer):
            daemon_threads = True

            def get_request(self):
                request = super().get_request()
                upstream.connections += 1
                return request

        self.server = Server(('127.0.0.1', 0), Handler)
        self.tls = tls is not None
        if tls is not None:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(*tls)
            self.server.socket = context.wrap_socket(self.server.socket, server_side=True)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def origin(self):
        return f"{'https' if self.tls else 'http'}://127.0.0.1:{self.server.server_port}"

    def ok(self, handler, _number):
        self.reply(handler, sse_with_cost(self.cost))

    @staticmethod
    def reply(handler, data, status=200, headers=(), content_type='text/event-stream'):
        handler.send_response(status)
        handler.send_header('content-type', content_type)
        handler.send_header('content-length', str(len(data)))
        for name, value in headers:
            handler.send_header(name, value)
        handler.end_headers()
        handler.wfile.write(data)

    def stream(self, handler, _number, *, event=EVENT, interval=0.05, count=400, headers_first=True):
        handler.send_response(200)
        handler.send_header('content-type', 'text/event-stream')
        handler.send_header('transfer-encoding', 'chunked')
        handler.end_headers()
        try:
            for _ in range(count):
                handler.wfile.write(b'%x\r\n%s\r\n' % (len(event), event))
                time.sleep(interval)
        except OSError:
            self.disconnected.set()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def wait_for(predicate, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if value := predicate():
            return value
        time.sleep(0.02)
    raise AssertionError('condition never became true')


def holds(ledger):
    return ledger.status()['holds']


def post(broker, capability, request=None, *, headers=None, path=ROUTE_PATH, timeout=15):
    sent = {'x-enactive-request-id': f'req-{time.monotonic_ns()}', 'x-enactive-actor-id': 'actor-1', **(headers or {})}
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=timeout)
    connection.request('POST', capability['base_url'].split(str(broker.port), 1)[1] + path,
                       body=json.dumps(request or request_body()).encode(), headers=sent)
    response = connection.getresponse()
    data = response.read()
    status, received = response.status, {k.lower(): v for k, v in response.getheaders()}
    connection.close()
    return status, received, data


def refusal_code(headers, data):
    body = json.loads(data)
    assert body['error']['type'] == 'broker_refusal'
    assert body['error']['code'] == headers['x-enactive-broker-refusal']
    return body['error']['code']


@pytest.fixture
def stack(tmp_path):
    made = []

    def build(upstream, *, limit=None, reserve='0', units=10, route_kwargs=None, expires=3600, ledger=None, **broker_kwargs):
        route = ProviderRoute('router', OPENROUTER, upstream.origin, REAL_KEY, {MODEL: PRICE},
                              **{**dict(header_timeout=5, semantic_idle_timeout=5, absolute_timeout=20, retry_backoff=0.02),
                                 **(route_kwargs or {})})
        if ledger is None:
            stamp = (datetime.now(timezone.utc) + timedelta(seconds=expires)).strftime('%Y-%m-%dT%H:%M:%SZ')
            ledger = Ledger.create('lineage-1', limit or format_usd(unit_hold(route) * units), reserve, stamp,
                                   path=tmp_path / f'ledger-{len(made)}' / 'ledger.sqlite3')
        broker = SpendBroker(ledger, route, **broker_kwargs)
        broker.start()
        made.append((broker, upstream))
        return ledger, broker, route

    yield build
    for broker, upstream in made:
        broker.shutdown()
        upstream.close()


# -- capability URLs and pinning ---------------------------------------------------------------
@pytest.mark.parametrize('url', [
    'http://127.0.0.1:8080/cap/' + 'a' * 64, 'http://127.0.0.1:8080/cap/' + 'a' * 64 + '/'])
def test_a_loopback_capability_url_is_accepted(url):
    assert validate_broker_url(url) == ('127.0.0.1', 8080, '/cap/' + 'a' * 64)


@pytest.mark.parametrize('url', [
    'https://127.0.0.1:8080/cap/' + 'a' * 64, 'http://localhost:8080/cap/' + 'a' * 64,
    'http://evil.example:8080/cap/' + 'a' * 64, 'http://user@127.0.0.1:8080/cap/' + 'a' * 64,
    'http://127.0.0.1/cap/' + 'a' * 64, 'http://127.0.0.1:8080/', 'http://127.0.0.1:8080/cap/short',
    'http://127.0.0.1:8080/cap/' + 'a' * 64 + '?x=1', 'http://127.0.0.1:8080/other/' + 'a' * 64,
    'http://127.0.0.1:8080/cap/' + 'A' * 64, 'http://[::1]:8080/cap/' + 'a' * 64])
def test_a_non_loopback_or_malformed_capability_url_is_refused(url):
    with pytest.raises(ValueError):
        validate_broker_url(url)


def test_the_broker_binds_loopback_only(stack, tmp_path):
    upstream = Upstream()
    route = ProviderRoute('r', OPENROUTER, upstream.origin, REAL_KEY, {MODEL: PRICE})
    stamp = (datetime.now(timezone.utc) + timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%SZ')
    ledger = Ledger.create('l', '1', '0', stamp, path=tmp_path / 'x' / 'ledger.sqlite3')
    with pytest.raises(ValueError):
        SpendBroker(ledger, route, host='0.0.0.0')
    upstream.close()


def test_hosts_see_neither_the_key_nor_the_upstream_and_cannot_choose_either(stack):
    upstream = Upstream()
    ledger, broker, _ = stack(upstream)
    capability = broker.issue_token('player', SESSION)
    status, headers, _ = post(broker, capability, headers={'authorization': 'Bearer ' + capability['token'],
                                                          'x-session-id': 'host-chosen', 'host': 'evil.example'})
    assert status == 200 and headers['content-type'] == 'text/event-stream'
    seen = upstream.seen[0]
    assert seen['headers']['authorization'] == f'Bearer {REAL_KEY}'
    assert seen['headers']['x-session-id'] == session_affinity(SESSION, 'player') != 'host-chosen'
    assert seen['headers']['host'] == f'127.0.0.1:{upstream.server.server_port}'
    assert REAL_KEY not in json.dumps(capability)
    other = post(broker, dict(capability, base_url=capability['base_url'].replace('a', 'b', 1)))
    assert other[0] == 401 and refusal_code(other[1], other[2]) == 'unknown-capability'
    assert post(broker, capability, path='/v1/other')[0] == 404
    assert len(upstream.seen) == 1


def test_pinned_provider_routing_is_enforced_by_the_broker(stack):
    upstream = Upstream()
    ledger, broker, route = stack(upstream)
    pinned = dict(only=['example'], order=['example'])
    object.__setattr__(route, 'routing', pinned)
    capability = broker.issue_token('curator', 'curator-session')
    assert post(broker, capability, request_body(provider=dict(only=['other'])))[0] == 400
    assert post(broker, capability, request_body(provider=pinned))[0] == 200


# -- accounting ------------------------------------------------------------------------------------
def test_all_lanes_share_one_pool_and_the_correlation_ids_are_persisted(stack):
    upstream = Upstream()
    ledger, broker, route = stack(upstream, units=4)
    unit = unit_hold(route)
    upstream.cost = unit / 2
    for lane in ('player', 'reflection', 'curator', 'sleep'):
        capability = broker.issue_token(lane, f'{lane}-session')
        status, _, _ = post(broker, capability, headers={'x-enactive-actor-id': f'actor-{lane}',
                                                         'x-enactive-request-id': f'request-{lane}'})
        assert status == 200
    rows = {row['lane']: row for row in holds(ledger)}
    assert {lane: (row['actor_id'], row['request_id'], row['state']) for lane, row in rows.items()} == {
        lane: (f'actor-{lane}', f'request-{lane}', 'settled') for lane in rows} and len(rows) == 4
    assert all(is_canonical_usd(row['hold_usd']) and is_canonical_usd(row['settled_usd']) for row in rows.values())
    assert ledger.status()['tracked_spend'] == format_usd(unit * 2)
    # One lane may take everything left; there is no slice or sub-cap to hit first.
    sleeper = broker.issue_token('sleep', 'sleep-session')
    for _ in range(3):
        assert post(broker, sleeper)[0] == 200
    status, headers, data = post(broker, sleeper)
    assert status == 402 and refusal_code(headers, data) == 'envelope-exhausted'
    assert len(upstream.seen) == 7


def test_correlation_headers_are_required_and_validated(stack):
    ledger, broker, _ = stack(Upstream())
    capability = broker.issue_token('player', SESSION)
    for headers in ({'x-enactive-request-id': 'bad id!'}, {'x-enactive-actor-id': ''}):
        status, received, data = post(broker, capability, headers=headers)
        assert status == 400 and refusal_code(received, data) == 'bad-correlation'
    connection = http.client.HTTPConnection('127.0.0.1', broker.port)
    connection.request('POST', '/cap/' + capability['token'] + ROUTE_PATH, body=b'{}', headers={'content-length': '2'})
    assert connection.getresponse().status == 400
    connection.close()
    assert holds(ledger) == []


def test_foreground_reaching_the_reserve_requests_finish_up_and_unlocks_it_only_for_itself(stack, tmp_path):
    upstream = Upstream()
    ledger, broker, route = stack(upstream, units=3, reserve=format_usd(unit_hold(OPENROUTER_ROUTE(upstream)) ))
    unit = unit_hold(route)
    upstream.cost = unit
    directory = tmp_path / 'session'
    directory.mkdir()
    player = broker.issue_token('player', SESSION, session_dir=directory)
    background = {lane: broker.issue_token(lane, f'{lane}-s', session_dir=directory)
                  for lane in ('reflection', 'curator', 'sleep')}
    for _ in range(2):
        assert post(broker, background['curator'])[0] == 200
    for lane, capability in background.items():
        status, headers, data = post(broker, capability)
        assert status == 402 and refusal_code(headers, data) == 'spend-reserve-reached', lane
    assert not (directory / FINISH_UP_REQUEST).exists()
    assert ledger.status()['finish_spent_or_held'] == '0'
    calls = len(upstream.seen)
    status, headers, data = post(broker, player)
    assert status == 402 and refusal_code(headers, data) == 'spend-reserve-reached'
    request = read_finish_up_request(directory, SESSION)
    assert request['schema'] == FINISH_UP_SCHEMA and request['cause'] == 'spend-reserve-reached'
    assert len(upstream.seen) == calls
    assert {event['event'] for event in broker.events} >= {'broker-refusal'}
    # Background lanes still cannot touch R after finish-up began; the finishing foreground can.
    assert post(broker, background['curator'])[0] == 402
    assert post(broker, player)[0] == 200
    assert ledger.status()['finish_spent_or_held'] == format_usd(unit)
    status, headers, data = post(broker, player)
    assert status == 402 and refusal_code(headers, data) == 'finish-reserve-exhausted'


def OPENROUTER_ROUTE(upstream):
    return ProviderRoute('r', OPENROUTER, upstream.origin, REAL_KEY, {MODEL: PRICE})


def test_missing_usage_settles_diagnostically_and_never_wedges_the_envelope(stack):
    def no_usage(handler, _number):
        Upstream.reply(handler, b': PROCESSING\n\n' + EVENT + b'data: [DONE]\n\n')

    upstream = Upstream(no_usage)
    ledger, broker, _ = stack(upstream, units=2)
    capability = broker.issue_token('curator', 'c-session')
    for _ in range(4):
        assert post(broker, capability)[0] == 200
    states = {(row['state'], row['settled_usd']) for row in holds(ledger)}
    assert states == {('missing_usage', '0')}
    assert not ledger.status()['revoked'] and ledger.status()['active_holds'] == '0'
    assert json.loads(holds(ledger)[0]['diagnostic_json'])['missing_usage'] == 'no-usage'


def test_a_cut_stream_with_partial_usage_is_estimated_from_tokens(stack):
    def cut(handler, _number):
        handler.send_response(200)
        handler.send_header('content-type', 'text/event-stream')
        handler.send_header('transfer-encoding', 'chunked')
        handler.end_headers()
        data = EVENT + b'data: {"choices":[],"usage":{"prompt_tokens":1000000,"completion_tokens":1000000}}\n\n'
        handler.wfile.write(b'%x\r\n%s\r\n' % (len(data), data) + b'100\r\ntrunc')
        handler.close_connection = True

    upstream = Upstream(cut)
    ledger, broker, _ = stack(upstream, limit='1000')
    post_result = None
    try:
        post_result = post(broker, broker.issue_token('curator', 'c-session'))
    except (http.client.IncompleteRead, http.client.HTTPException):
        pass
    row = wait_for(lambda: next((r for r in holds(ledger) if r['state'] != 'dispatched'), None))
    assert post_result is None or post_result[0] == 200
    assert (row['state'], row['settled_usd']) == ('missing_usage', '200')
    assert json.loads(row['diagnostic_json'])['transport'] == 'IncompleteRead'
    assert not ledger.status()['revoked']


def test_a_provider_error_without_usage_costs_nothing_and_forwards_its_headers(stack):
    def limited(handler, _number):
        Upstream.reply(handler, b'{"error":{"code":429}}', 429, content_type='application/json', headers=[
            ('Request-Id', 'req_up'), ('X-Request-Id', 'xreq_up'), ('Retry-After', '7'), ('Retry-After-Ms', '6500'),
            ('X-Should-Retry', 'true'), ('Set-Cookie', 'secret=1'), ('X-Internal', 'no')])

    upstream = Upstream(limited)
    ledger, broker, _ = stack(upstream)
    status, headers, data = post(broker, broker.issue_token('player', SESSION))
    assert status == 429 and json.loads(data)['error']['code'] == 429
    assert (headers['request-id'], headers['x-request-id'], headers['retry-after'], headers['retry-after-ms'],
            headers['x-should-retry'], headers['content-type']) == ('req_up', 'xreq_up', '7', '6500', 'true', 'application/json')
    assert 'set-cookie' not in headers and 'x-internal' not in headers and 'x-enactive-broker-refusal' not in headers
    assert [(row['state'], row['settled_usd']) for row in holds(ledger)] == [('settled', '0')]


def test_player_session_affinity_is_stable_across_successor_actors_and_never_random(stack):
    upstream = Upstream()
    ledger, broker, _ = stack(upstream)
    first = broker.issue_token('player', SESSION, actor_id='actor-1')
    successor = broker.issue_token('player', SESSION, actor_id='actor-2')
    reflection = broker.issue_token('reflection', SESSION)
    elsewhere = broker.issue_token('player', 'b' * 32)
    curator = broker.issue_token('curator', SESSION)
    for capability in (first, successor, reflection, elsewhere, curator):
        assert post(broker, capability)[0] == 200
    keys = [seen['headers']['x-session-id'] for seen in upstream.seen]
    assert keys[0] == keys[1] == keys[2] == session_affinity(SESSION, 'player')
    assert len({*keys}) == 3 and keys[3] != keys[0] and keys[4] != keys[0]
    restarted = SpendBroker(ledger, broker.routes['router'])
    restarted.start()
    try:
        assert post(restarted, restarted.issue_token('player', SESSION))[0] == 200
    finally:
        restarted.shutdown()
    assert upstream.seen[-1]['headers']['x-session-id'] == keys[0]


# -- crash recovery and abort ------------------------------------------------------------------------
def test_a_new_broker_recovers_the_holds_of_a_crashed_instance(stack):
    upstream = Upstream()
    ledger, broker, route = stack(upstream, units=2)
    unit = format_usd(unit_hold(route))
    orphans = []
    for number, usd in enumerate((unit, unit)):
        decision = ledger.place_hold(ledger.envelope_id, f'dead-{number}', 'curator', usd, 'broker-crashed',
                                     time.time() + 600)
        assert decision.admitted
        orphans.append(decision.hold_id)
    ledger.mark_dispatched(orphans[0])
    assert post(broker, broker.issue_token('curator', 'c'))[0] == 402  # blocked by the dead broker's holds
    replacement = SpendBroker(ledger, route)
    replacement.start()
    try:
        assert {row['hold_id'] for row in replacement.recovered} == set(orphans)
        for row in holds(ledger):
            if row['hold_id'] in orphans:
                assert row['state'] == 'missing_usage'
                assert json.loads(row['diagnostic_json'])['recovery'] == 'orphaned-broker-hold'
        assert post(replacement, replacement.issue_token('curator', 'c'))[0] == 200
    finally:
        replacement.shutdown()


def raw_client(broker, capability, body=None, **headers):
    sock = socket.create_connection(('127.0.0.1', broker.port), timeout=10)
    data = json.dumps(body or request_body()).encode()
    head = {'content-length': str(len(data)), 'x-enactive-request-id': 'req-raw', 'x-enactive-actor-id': 'actor-raw',
            **headers}
    path = capability['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH
    sock.sendall((f'POST {path} HTTP/1.1\r\nHost: x\r\n' + ''.join(f'{k}: {v}\r\n' for k, v in head.items())
                  + '\r\n').encode() + data)
    return sock


def test_a_client_that_leaves_before_dispatch_releases_its_hold_without_dialing(stack):
    upstream = Upstream()
    ledger, broker, _ = stack(upstream)
    capability = broker.issue_token('player', SESSION)
    sock = raw_client(broker, capability)
    original = ledger.place_hold

    def place_then_leave(*args, **kwargs):
        decision = original(*args, **kwargs)
        sock.close()
        time.sleep(0.3)
        return decision

    ledger.place_hold = place_then_leave
    row = wait_for(lambda: next((r for r in holds(ledger) if r['state'] == 'released'), None))
    assert row['settled_usd'] == '0' and json.loads(row['diagnostic_json'])['release'] == 'client-closed-before-dispatch'
    assert upstream.connections == 0 and upstream.seen == []


def test_a_client_that_leaves_after_dispatch_closes_the_upstream_at_once(stack):
    upstream = Upstream()
    upstream.script = upstream.stream
    ledger, broker, _ = stack(upstream)
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=10)
    capability = broker.issue_token('curator', 'c-session')
    connection.request('POST', capability['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH,
                       body=json.dumps(request_body()).encode(),
                       headers={'x-enactive-request-id': 'req-1', 'x-enactive-actor-id': 'actor-1'})
    response = connection.getresponse()
    assert response.read1(64).startswith(b'data:')
    response.close()  # `connection: close` handed the socket to the response
    connection.close()
    assert upstream.disconnected.wait(5), 'the upstream kept generating after the client left'
    row = wait_for(lambda: next((r for r in holds(ledger) if r['state'] == 'missing_usage'), None))
    assert json.loads(row['diagnostic_json'])['aborted'] == 'client-disconnect'
    assert ledger.status()['active_holds'] == '0'


# -- Pause races -------------------------------------------------------------------------------------
def test_pause_between_the_last_check_and_the_dial_prevents_dialing(stack):
    upstream = Upstream()
    ledger, broker, _ = stack(upstream)
    broker._before_connect_lock_hook = broker.revoke_all
    status, headers, data = post(broker, broker.issue_token('player', SESSION))
    assert status == 402 and refusal_code(headers, data) == 'broker-revoked'
    assert upstream.connections == 0
    (row,) = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('released', '0')
    assert json.loads(row['diagnostic_json'])['release'] == 'revoked-before-dial'
    assert post(broker, broker.issue_token('player', SESSION))[0] in (401, 402)


def test_pause_during_the_tls_handshake_cancels_it_and_releases_the_hold(stack, tls_material):
    upstream = Upstream(tls=tls_material)
    context = ssl.create_default_context(cafile=str(tls_material[0]))
    ledger, broker, route = stack(upstream, route_kwargs=dict(ssl_context=context))
    broker._during_tls_handshake_hook = broker.revoke_all
    status, headers, data = post(broker, broker.issue_token('player', SESSION))
    assert status == 402 and refusal_code(headers, data) == 'broker-revoked'
    (row,) = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('released', '0')
    assert upstream.seen == []


def test_tls_requests_complete_end_to_end(stack, tls_material):
    upstream = Upstream(tls=tls_material, cost=Decimal('0.0001'))
    context = ssl.create_default_context(cafile=str(tls_material[0]))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(ssl_context=context))
    status, headers, data = post(broker, broker.issue_token('player', SESSION))
    assert status == 200 and b'[DONE]' in data
    assert [(row['state'], row['settled_usd']) for row in holds(ledger)] == [('settled', '0.0001')]


def test_untrusted_upstream_certificates_fail_the_request_not_the_envelope(stack, tls_material):
    upstream = Upstream(tls=tls_material)
    ledger, broker, _ = stack(upstream, route_kwargs=dict(ssl_context=ssl.create_default_context()))
    status, headers, data = post(broker, broker.issue_token('player', SESSION))
    assert status == 502 and upstream.seen == []
    (row,) = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('released', '0')


def test_pause_mid_stream_revokes_tokens_and_cancels_the_upstream(stack):
    upstream = Upstream()
    upstream.script = upstream.stream
    ledger, broker, _ = stack(upstream)
    capability = broker.issue_token('curator', 'c-session')
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=10)
    connection.request('POST', capability['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH,
                       body=json.dumps(request_body()).encode(),
                       headers={'x-enactive-request-id': 'req-1', 'x-enactive-actor-id': 'actor-1'})
    response = connection.getresponse()
    response.read1(64)
    broker.revoke_all()
    assert upstream.disconnected.wait(5)
    row = wait_for(lambda: next((r for r in holds(ledger) if r['state'] == 'missing_usage'), None))
    assert json.loads(row['diagnostic_json'])['aborted'] == 'revoked'
    connection.close()
    status, headers, data = post(broker, capability)
    assert status == 402 and refusal_code(headers, data) == 'broker-revoked'
    assert not broker._active_upstreams


def test_revoking_one_token_leaves_the_others_running(stack):
    upstream = Upstream()
    ledger, broker, _ = stack(upstream)
    first, second = broker.issue_token('player', SESSION), broker.issue_token('curator', 'c')
    broker.revoke_token(first['token'])
    assert post(broker, first)[0] == 402
    assert post(broker, second)[0] == 200


# -- stalls, retry and the breaker ------------------------------------------------------------------
def keepalive_only(upstream):
    def script(handler, _number):
        upstream.stream(handler, _number, event=b': ping\n\n', interval=0.05, count=200)

    return script


def test_keepalives_do_not_reset_the_idle_timer_and_a_second_stall_fails_after_one_retry(stack):
    upstream = Upstream()
    upstream.script = keepalive_only(upstream)
    ledger, broker, _ = stack(upstream, route_kwargs=dict(semantic_idle_timeout=0.4))
    started = time.monotonic()
    status, headers, data = post(broker, broker.issue_token('curator', 'c'))
    assert status == 504 and refusal_code(headers, data) == 'upstream-stall'
    assert time.monotonic() - started < 4 and len(upstream.seen) == 2  # one retry, no more
    assert {row['state'] for row in holds(ledger)} == {'missing_usage'} and ledger.status()['active_holds'] == '0'
    assert ledger.rate_breaker_status('router:curator')['failures'] == 2


def test_a_pre_output_stall_is_retried_once_and_can_succeed(stack):
    def script(handler, number):
        if number == 1:
            time.sleep(2)  # never sends headers within the broker's header deadline
            return
        Upstream.reply(handler, sse_with_cost(Decimal('0.0001')))

    upstream = Upstream(script)
    ledger, broker, _ = stack(upstream, route_kwargs=dict(header_timeout=0.3))
    status, _, data = post(broker, broker.issue_token('player', SESSION))
    assert status == 200 and b'[DONE]' in data and len(upstream.seen) == 2
    assert sorted((row['state'], row['settled_usd']) for row in holds(ledger)) == [
        ('missing_usage', '0'), ('settled', '0.0001')]
    assert any(event['event'] == 'upstream-stall' and event['retry'] for event in broker.events)
    assert ledger.rate_breaker_status('router:player')['failures'] == 0  # the recovered retry ends the failure loop


def test_a_stall_after_output_began_is_not_retried(stack):
    def script(handler, _number):
        handler.send_response(200)
        handler.send_header('content-type', 'text/event-stream')
        handler.send_header('transfer-encoding', 'chunked')
        handler.end_headers()
        handler.wfile.write(b'%x\r\n%s\r\n' % (len(EVENT), EVENT))
        time.sleep(1.5)

    upstream = Upstream(script)
    ledger, broker, _ = stack(upstream, route_kwargs=dict(semantic_idle_timeout=0.3))
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=10)
    capability = broker.issue_token('player', SESSION)
    connection.request('POST', capability['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH,
                       body=json.dumps(request_body()).encode(),
                       headers={'x-enactive-request-id': 'req-1', 'x-enactive-actor-id': 'actor-1'})
    response = connection.getresponse()
    try:
        response.read()
    except http.client.IncompleteRead:
        pass
    connection.close()
    assert len(upstream.seen) == 1
    row = wait_for(lambda: next((r for r in holds(ledger) if r['state'] == 'missing_usage'), None))
    assert json.loads(row['diagnostic_json'])['stall'] == 'deadline'


def test_the_persisted_breaker_opens_probes_and_survives_a_broker_restart(stack):
    upstream = Upstream()
    upstream.script = keepalive_only(upstream)
    ledger, broker, route = stack(upstream, route_kwargs=dict(semantic_idle_timeout=0.2))
    capability = broker.issue_token('curator', 'c')
    assert post(broker, capability)[0] == 504
    status, headers, data = post(broker, capability)
    assert status == 402 and refusal_code(headers, data) == 'rate-breaker-open'
    assert len(upstream.seen) == 3  # two stalled attempts, then a third before the breaker opened
    assert ledger.rate_breaker_status('router:curator')['state'] == 'open'
    # A restarted broker over the same ledger honours the open breaker without dialing.
    broker.shutdown()
    restarted = SpendBroker(Ledger(ledger.path), route)
    restarted.start()
    try:
        fresh = restarted.issue_token('curator', 'c')
        status, headers, data = post(restarted, fresh)
        assert status == 402 and refusal_code(headers, data) == 'rate-breaker-open' and len(upstream.seen) == 3
        # After the cooldown one probe is admitted; its success closes the breaker.
        with sqlite3.connect(ledger.path) as db:
            db.execute('UPDATE rate_breakers SET open_until_wall = ?', (time.time() - 1,))
        assert ledger.rate_breaker_status('router:curator')['state'] == 'half_open'
        upstream.script = upstream.ok
        assert post(restarted, fresh)[0] == 200
        assert ledger.rate_breaker_status('router:curator') == dict(state='closed', failures=0, open_until_wall=None)
    finally:
        restarted.shutdown()


def test_other_routes_are_unaffected_by_an_open_breaker(stack):
    upstream = Upstream()
    upstream.script = keepalive_only(upstream)
    ledger, broker, _ = stack(upstream, route_kwargs=dict(semantic_idle_timeout=0.2))
    assert post(broker, broker.issue_token('curator', 'c'))[0] == 504
    assert post(broker, broker.issue_token('curator', 'c'))[0] == 402
    upstream.script = upstream.ok
    assert post(broker, broker.issue_token('player', SESSION))[0] == 200


@pytest.fixture(scope='module')
def tls_material(tmp_path_factory):
    directory = tmp_path_factory.mktemp('tls')
    certificate, key = directory / 'cert.pem', directory / 'key.pem'
    try:
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', str(key), '-out',
                        str(certificate), '-days', '2', '-subj', '/CN=127.0.0.1', '-addext',
                        'subjectAltName=IP:127.0.0.1'], check=True, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        pytest.skip(f'cannot create a local TLS certificate: {exc}')
    return certificate, key
