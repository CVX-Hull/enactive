"""Fault suite for the unified spend broker, using loopback HTTP/TLS stand-in upstreams only."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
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
from tests.wait_helpers import wait_for
from tools.curator_host.providers import OPENROUTER
from tools.run_ledger import totals
from tools.spend_authorization import DispatchRefused, Ledger
from tools.spend_broker import BROKER_MAX_BODY, DISPATCHED_HEADER, ProviderRoute, SpendBroker, session_affinity, validate_broker_url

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


def holds(ledger):
    return ledger.status(include_holds=True)['holds']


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
                              **{**dict(header_timeout=5, semantic_idle_timeout=5, absolute_timeout=20),
                                 **(route_kwargs or {})})
        if ledger is None:
            stamp = (datetime.now(timezone.utc) + timedelta(seconds=expires)).isoformat()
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


def test_session_commitment_stop_latches_a_transient_hold_and_ignores_other_sessions(stack):
    seen = []
    ledger, broker, route = stack(Upstream(cost=Decimal('0.001')),
                                  route_kwargs=dict(max_prompt_tokens=200, max_output_tokens=100),
                                  session_commitment_stop=(SESSION, '0.035'), notify_commitment_stop=seen.append)
    # Seed prior settled spend so one valid hold crosses the threshold (above the $0.03 route floor)
    # transiently before settling back below it.
    prior = ledger.place_hold(ledger.envelope_id, SESSION, 'curator', '0.02', broker.instance_id, time.time() + 30)
    assert prior.admitted
    ledger.settle_hold(prior.hold_id, Decimal('0.02'))
    other = broker.issue_token('curator', 'b' * 32)
    player = broker.issue_token('player', SESSION)
    assert post(broker, other)[0] == 200
    assert seen == []

    assert post(broker, player)[0] == 200
    assert ledger.session_commitment(SESSION) == '0.021'
    event, = seen
    assert (event.session, event.lane, event.previous_usd, event.committed_usd, event.mutation) == (
        SESSION, 'player', '0.02', format_usd(Decimal('0.02') + unit_hold(route)), 'place_hold')
    crossing, = (row for row in broker.events if row['event'] == 'study-commitment-threshold-crossed')
    assert crossing['threshold_usd'] == '0.035'
    assert crossing['observed_at'] == event.observed_at
    assert crossing['hold_id'] == event.hold_id
    assert SESSION not in ledger._commitment_observers
    assert post(broker, player)[0] == 200
    broker.retry_commitment_stop()
    assert seen == [event]


def test_above_hold_stop_retries_the_same_crossing_without_failing_settlement(stack):
    seen = []

    def notify(event):
        seen.append(event)
        if len(seen) <= 2:
            raise OSError('private failure detail')

    ledger, broker, route = stack(Upstream(cost=Decimal('0.2')), limit='1',
                                  route_kwargs=dict(max_prompt_tokens=200, max_output_tokens=100),
                                  session_commitment_stop=(SESSION, '0.1'), notify_commitment_stop=notify)
    assert post(broker, broker.issue_token('curator', SESSION))[0] == 200
    assert ledger.session_commitment(SESSION) == '0.2'
    event, = seen
    assert (event.lane, event.previous_usd, event.committed_usd, event.mutation) == (
        'curator', format_usd(unit_hold(route)), '0.2', 'settle_hold')
    assert SESSION not in ledger._commitment_observers
    broker.retry_commitment_stop()
    broker.retry_commitment_stop()
    broker.retry_commitment_stop()
    assert seen == [event, event, event]
    failure, = (row for row in broker.events if row['event'] == 'study-stop-notify-failed')
    assert failure['error'] == 'OSError' and 'private failure detail' not in repr(failure)


def test_revocation_blocks_stop_retries_and_shutdown_unsubscribes_from_shared_ledger(stack):
    seen = []

    def notify(event):
        seen.append(event)
        raise ValueError('failed')

    ledger, broker, _ = stack(Upstream(cost=Decimal('0')),
                              route_kwargs=dict(max_prompt_tokens=200, max_output_tokens=100),
                              session_commitment_stop=(SESSION, '0.035'), notify_commitment_stop=notify)
    prior = ledger.place_hold(ledger.envelope_id, SESSION, 'curator', '0.02', broker.instance_id, time.time() + 30)
    assert prior.admitted
    ledger.settle_hold(prior.hold_id, Decimal('0.02'))
    assert post(broker, broker.issue_token('player', SESSION))[0] == 200
    broker.revoke_all()
    broker.retry_commitment_stop()
    assert len(seen) == 1
    broker.shutdown()
    assert SESSION not in ledger._commitment_observers
    _, unconfigured, _ = stack(Upstream(cost=Decimal('0')), ledger=ledger)
    assert post(unconfigured, unconfigured.issue_token('player', SESSION))[0] == 200
    assert len(seen) == 1
    assert not any(row['event'].startswith('study-') for row in unconfigured.events)


def test_commitment_threshold_stays_out_of_capability_status_and_refusals(stack):
    threshold = '123.456789'
    _, broker, _ = stack(Upstream(), route_kwargs=dict(max_prompt_tokens=200, max_output_tokens=100),
                         session_commitment_stop=(SESSION, threshold), notify_commitment_stop=lambda _: None)
    cap = broker.issue_token('player', SESSION)
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=5)
    try:
        connection.request('GET', cap['base_url'].split(str(broker.port), 1)[1] + '/v1/enactive/status')
        response = connection.getresponse()
        assert response.status == 204
        assert threshold not in repr((response.getheaders(), response.read()))
    finally:
        connection.close()
    status, headers, body = post(broker, cap, path='/unknown')
    assert status == 404
    assert threshold not in repr((cap, headers, body))


def test_concurrent_hold_floor_and_broker_refusal_for_single_and_two_lanes(tmp_path):
    from dataclasses import replace
    from tools.curator_host.providers import TERRA, TERRA_CONTEXT
    from tools.curator_host.runtime import DEFAULT_PRICES, load_prices
    from tools.spend_broker import concurrent_hold_floor_usd, parse_commitment_stop_usd

    terra_price = load_prices(DEFAULT_PRICES)[TERRA]
    terra_provider = replace(OPENROUTER, prompt_bound=lambda *_: TERRA_CONTEXT, prompt_bound_tokens=TERRA_CONTEXT)
    player = ProviderRoute('player', terra_provider, 'http://127.0.0.1:9', REAL_KEY,
                           {TERRA: terra_price}, max_output_tokens=16_384)
    curator = ProviderRoute('curator', terra_provider, 'http://127.0.0.1:9', REAL_KEY,
                            {TERRA: terra_price}, max_output_tokens=16_384)
    curator_default = ProviderRoute('curator-default', terra_provider, 'http://127.0.0.1:9', REAL_KEY,
                                    {TERRA: terra_price}, max_output_tokens=16_384)
    # Single player lane: 1,050,000 * $2.50/1M + 16,384 * $7.50/1M = $2.74788.
    assert concurrent_hold_floor_usd({'player': player}) == Decimal('2.74788')
    # Curator + curator-default share the sequential curator lane: 2 * $2.74788 = $5.49576.
    two_lane_routes = {'player': player, 'curator': curator, 'curator-default': curator_default}
    assert concurrent_hold_floor_usd(two_lane_routes) == Decimal('5.49576')
    with pytest.raises(ValueError, match=r'3\.7 USD must exceed.*5\.49576 USD'):
        parse_commitment_stop_usd('3.7', min_exclusive_usd=concurrent_hold_floor_usd(two_lane_routes))
    assert parse_commitment_stop_usd('5.49577', min_exclusive_usd=concurrent_hold_floor_usd(two_lane_routes)) == Decimal('5.49577')

    stamp = (datetime.now(timezone.utc) + timedelta(seconds=3600)).isoformat()
    ledger = Ledger.create('lineage-floor', '20', '0', stamp, path=tmp_path / 'ledger.sqlite3')
    for bad in ('3.7', '5.49576'):
        with pytest.raises(ValueError, match=r'must exceed concurrent active-lane hold floor 5\.49576 USD'):
            SpendBroker(ledger, two_lane_routes, session_commitment_stop=(SESSION, bad),
                        notify_commitment_stop=lambda _: None)
    broker = SpendBroker(ledger, two_lane_routes, session_commitment_stop=(SESSION, '5.49577'),
                         notify_commitment_stop=lambda _: None)
    broker.shutdown()

    # Routes without a static prompt ceiling fail closed (never treat prompt cost as 0 or call prompt_bound({})).
    dynamic = ProviderRoute('dynamic', replace(OPENROUTER, prompt_bound=lambda _m, _b, req: len(req['messages'])),
                            'http://127.0.0.1:9', REAL_KEY, {MODEL: PRICE}, max_output_tokens=100)
    unbounded = ProviderRoute('unbounded', OPENROUTER, 'http://127.0.0.1:9', REAL_KEY,
                              {MODEL: PRICE}, max_output_tokens=100)
    for bad_route in (dynamic, unbounded):
        with pytest.raises(ValueError, match='static prompt token ceiling'):
            SpendBroker(ledger, {bad_route.name: bad_route}, session_commitment_stop=(SESSION, '10'),
                        notify_commitment_stop=lambda _: None)


def test_validate_finish_reserve_usd():
    from dataclasses import replace
    from decimal import Decimal
    from tools.curator_host.providers import OPENROUTER, TERRA, TERRA_CONTEXT
    from tools.curator_host.runtime import DEFAULT_PRICES, load_prices
    from tools.spend_broker import ProviderRoute, validate_finish_reserve_usd

    terra_price = load_prices(DEFAULT_PRICES)[TERRA]
    terra_provider = replace(OPENROUTER, prompt_bound=lambda *_: TERRA_CONTEXT, prompt_bound_tokens=TERRA_CONTEXT)
    player = ProviderRoute('player', terra_provider, 'http://127.0.0.1:9', REAL_KEY,
                           {TERRA: terra_price}, max_output_tokens=16_384)
    for bad in ('0', '2', '2.74787'):
        with pytest.raises(ValueError, match=r'at least one foreground player hold \(2\.74788 USD\)'):
            validate_finish_reserve_usd(bad, player)
    assert validate_finish_reserve_usd('2.74788', player) == Decimal('2.74788')
    assert validate_finish_reserve_usd('10', player) == Decimal('10')
    unbounded = ProviderRoute('player', OPENROUTER, 'http://127.0.0.1:9', REAL_KEY,
                              {MODEL: PRICE}, max_output_tokens=100)
    assert validate_finish_reserve_usd('0', unbounded) == Decimal('0')


def test_broker_refuses_requests_exceeding_max_prompt_tokens(stack, tmp_path):
    from dataclasses import replace
    from tools.spend_broker import route_max_hold_usd

    _, broker, _ = stack(Upstream(cost=Decimal('0.001')), route_kwargs=dict(max_prompt_tokens=10, max_output_tokens=100))
    status, headers, data = post(broker, broker.issue_token('player', SESSION))
    assert status == 400 and refusal_code(headers, data) == 'prompt-limit'

    # When only provider.prompt_bound_tokens is set, or when it is lower than route.max_prompt_tokens,
    # the lower effective ceiling governs BOTH pricing and live admission.
    upstream = Upstream(cost=Decimal('0.001'))
    tight = replace(OPENROUTER, prompt_bound=lambda *_: 200, prompt_bound_tokens=100)
    stamp = (datetime.now(timezone.utc) + timedelta(seconds=3600)).isoformat()
    ledger = Ledger.create('lineage-tight', '10', '0', stamp, path=tmp_path / 'tight.sqlite3')
    try:
        provider_only = ProviderRoute('tight', tight, upstream.origin, REAL_KEY, {MODEL: PRICE}, max_output_tokens=100)
        broker_provider_only = SpendBroker(ledger, provider_only)
        broker_provider_only.start()
        try:
            status, headers, data = post(broker_provider_only, broker_provider_only.issue_token('player', SESSION))
            assert status == 400 and refusal_code(headers, data) == 'prompt-limit'
        finally:
            broker_provider_only.shutdown()

        both_route = ProviderRoute('both', tight, upstream.origin, REAL_KEY,
                                   {MODEL: PRICE}, max_prompt_tokens=200, max_output_tokens=100)
        assert route_max_hold_usd(both_route) == PRICE.reservation(100, 100)
        broker_both = SpendBroker(ledger, both_route)
        broker_both.start()
        try:
            status, headers, data = post(broker_both, broker_both.issue_token('player', SESSION))
            assert status == 400 and refusal_code(headers, data) == 'prompt-limit'
        finally:
            broker_both.shutdown()
    finally:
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


def test_a_curator_capability_uses_frozen_routing_if_the_host_omits_it(stack):
    upstream = Upstream()
    pinned = dict(only=['example'], order=['example'])
    _, broker, _ = stack(upstream, route_kwargs=dict(routing=pinned))
    capability = broker.issue_token('curator', 'curator-session')
    for request in (request_body(), request_body(provider=None), request_body(provider=pinned)):
        assert post(broker, capability, request)[0] == 200
    status, headers, data = post(broker, capability, request_body(provider=dict(only=['other'])))
    assert status == 400 and refusal_code(headers, data) == 'request-not-allowed'
    assert [record['body']['provider'] for record in upstream.seen] == [pinned] * 3


# -- accounting ------------------------------------------------------------------------------------
def test_all_lanes_share_one_pool_and_the_correlation_ids_are_persisted(stack):
    upstream = Upstream()
    ledger, broker, route = stack(upstream, units=3)
    unit = unit_hold(route)
    upstream.cost = unit / 2
    callers = (('player', 'player-session'), ('curator', 'curator-session'), ('curator', 'other-session'))
    for lane, session in callers:
        capability = broker.issue_token(lane, session)
        status, _, _ = post(broker, capability, headers={'x-enactive-actor-id': f'actor-{session}',
                                                         'x-enactive-request-id': f'request-{session}'})
        assert status == 200
    rows = {row['session']: row for row in holds(ledger)}
    assert {session: (row['lane'], row['actor_id'], row['request_id'], row['state'])
            for session, row in rows.items()} == {
        session: (lane, f'actor-{session}', f'request-{session}', 'settled') for lane, session in callers}
    assert all(is_canonical_usd(row['hold_usd']) and is_canonical_usd(row['settled_usd']) for row in rows.values())
    assert ledger.status()['tracked_spend'] == format_usd(unit * Decimal('1.5'))
    # One lane may take everything left; there is no slice or sub-cap to hit first.
    taker = broker.issue_token('curator', 'taker-session')
    for _ in range(2):
        assert post(broker, taker)[0] == 200
    status, headers, data = post(broker, taker)
    assert status == 402 and refusal_code(headers, data) == 'envelope-exhausted'
    assert len(upstream.seen) == 5


def test_correlation_headers_are_required_and_validated(stack):
    ledger, broker, _ = stack(Upstream())
    capability = broker.issue_token('player', SESSION)
    for headers in ({'x-enactive-request-id': 'bad id!'}, {'x-enactive-actor-id': ''}):
        status, received, data = post(broker, capability, headers=headers)
        assert status == 400 and refusal_code(received, data) == 'bad-correlation'
        assert received[DISPATCHED_HEADER.lower()] == '0'
    connection = http.client.HTTPConnection('127.0.0.1', broker.port)
    connection.request('POST', '/cap/' + capability['token'] + ROUTE_PATH, body=b'{}', headers={'content-length': '2'})
    assert connection.getresponse().status == 400
    connection.close()
    assert holds(ledger) == []


def test_broker_accepts_24_mib_and_flushes_a_refusal_above_it(stack):
    upstream = Upstream()
    ledger, broker, _ = stack(upstream, limit='10000')
    player = broker.issue_token('player', SESSION)
    path = '/cap/' + player['token'] + ROUTE_PATH
    body = json.dumps(request_body()).encode()
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=10)
    try:
        connection.request('POST', path, body.ljust(BROKER_MAX_BODY, b' '),
                           headers={'x-enactive-request-id': 'at-limit'})
        response = connection.getresponse()
        assert response.status == 200 and b'[DONE]' in response.read()
        # Only send headers. A too-large body must get a complete refusal immediately.
        connection.request('POST', path, headers={'content-length': str(BROKER_MAX_BODY + 1),
                                                   'x-enactive-request-id': 'above-limit'})
        response = connection.getresponse()
        assert response.status == 413
        assert response.getheader(DISPATCHED_HEADER) == '0'
        assert response.getheader('x-should-retry') == 'false'
        assert json.loads(response.read())['error']['code'] == 'body-size'
    finally:
        connection.close()
    # Node may still be writing the upload when it receives the refusal.
    checked = subprocess.run(['node', '--input-type=module', '-e', """
        import assert from 'node:assert/strict';
        const response = await fetch(process.argv[1], {
          method:'POST', body:Buffer.alloc(Number(process.argv[2])),
          headers:{'X-Enactive-Request-Id':'above-limit-upload'},
        });
        assert.equal(response.status, 413);
        assert.equal(response.headers.get('X-Enactive-Broker-Dispatched'), '0');
        assert.equal((await response.json()).error.code, 'body-size');
        """, player['base_url'] + ROUTE_PATH, str(BROKER_MAX_BODY + 1)],
        capture_output=True, text=True, timeout=10)
    assert checked.returncode == 0, checked.stderr
    assert BROKER_MAX_BODY == 24 * 1024 * 1024
    assert upstream.connections == len(holds(ledger)) == 1


def test_foreground_reaching_the_reserve_requests_finish_up_and_unlocks_it_only_for_itself(stack, tmp_path):
    upstream = Upstream()
    ledger, broker, route = stack(upstream, units=3, reserve=format_usd(unit_hold(OPENROUTER_ROUTE(upstream)) ))
    unit = unit_hold(route)
    upstream.cost = unit
    directory = tmp_path / 'session'
    directory.mkdir()
    player = broker.issue_token('player', SESSION, session_dir=directory)
    background = {name: broker.issue_token('curator', f'{name}-s', session_dir=directory)
                  for name in ('curator', 'hygiene')}
    for _ in range(2):
        assert post(broker, background['curator'])[0] == 200
    for lane, capability in background.items():
        status, headers, data = post(broker, capability)
        assert status == 402 and refusal_code(headers, data) == 'reserve-protected', lane
    assert not (directory / FINISH_UP_REQUEST).exists()
    assert ledger.status()['finish_spent_or_held'] == '0'
    calls = len(upstream.seen)
    status, headers, data = post(broker, player)
    assert status == 402 and refusal_code(headers, data) == 'spend-reserve-reached'
    assert headers[DISPATCHED_HEADER.lower()] == '0'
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


def test_missing_usage_frees_concurrency_but_retains_the_hold_ceiling(stack):
    def no_usage(handler, _number):
        Upstream.reply(handler, b': PROCESSING\n\n' + EVENT + b'data: [DONE]\n\n')

    upstream = Upstream(no_usage)
    ledger, broker, _ = stack(upstream, units=2)
    capability = broker.issue_token('curator', 'c-session')
    for _ in range(2):
        assert post(broker, capability)[0] == 200
    row, other = holds(ledger)
    assert all((r['state'], r['settled_usd']) == ('missing_usage', '0') for r in (row, other))
    status = ledger.status()
    assert not status['revoked'] and status['active_holds'] == '0'
    assert json.loads(row['diagnostic_json'])['missing_usage'] == 'no-usage'
    assert status['unresolved_exposure'] == status['limit_usd']
    refused, headers, body = post(broker, capability)
    assert refused == 402 and refusal_code(headers, body) == 'envelope-exhausted'
    assert len(upstream.seen) == 2


@pytest.mark.parametrize(('usage', 'state', 'settled', 'missing'), [
    (dict(cost=0.0042), 'settled', '0.0042', None),
    (dict(prompt_tokens=10, completion_tokens=5), 'missing_usage', '0.0015', 'estimated-from-tokens'),
])
def test_json_cost_and_token_accounting_are_independent(stack, usage, state, settled, missing):
    def reply(handler, _number):
        Upstream.reply(handler, json.dumps(dict(usage=usage)).encode(), content_type='application/json')

    ledger, broker, _ = stack(Upstream(reply))
    assert post(broker, broker.issue_token('curator', 'c-session'))[0] == 200
    (row,) = holds(ledger)
    assert (row['state'], row['settled_usd']) == (state, settled)
    assert json.loads(row['diagnostic_json']).get('missing_usage') == missing


# The player host (Node) and the curator read provider cost by the same rule, so all three consumers run one
# file of usage records (#555, #1206): tools/player_host/test/reported-cost.test.mjs,
# tests/test_curator_openrouter.py and this suite.
SHARED_COSTS = json.loads((Path(__file__).parent/'fixtures'/'provider-usage-cost.json').read_text())['cases']
SHARED_COST_CONSUMERS = ('tools/player_host/test/reported-cost.test.mjs', 'tests/test_curator_openrouter.py',
                         'tests/test_spend_broker.py')


def test_every_consumer_of_the_shared_usage_cost_records_still_reads_them():
    import ast
    import re
    root = Path(__file__).parent.parent
    expected_count = len(json.loads((root/'tests'/'fixtures'/'provider-usage-cost.json').read_text())['cases'])
    assert expected_count >= 20 and len(SHARED_COSTS) == expected_count
    # Python suites: AST must verify a module-level json.loads(...) of provider-usage-cost.json,
    # a pytest.mark.parametrize decorator whose second argument is literally that loaded Name,
    # and a real call to the suite's parser inside that test function body.
    python_consumers = (
        ('tests/test_curator_openrouter.py', 'reported_cost'),
        ('tests/test_spend_broker.py', 'post'),
    )
    for rel, required_call in python_consumers:
        tree = ast.parse((root/rel).read_text())
        loaders = {
            target.id for node in tree.body if isinstance(node, ast.Assign)
            for target in node.targets if isinstance(target, ast.Name)
            and 'provider-usage-cost.json' in ast.unparse(node.value)
            and any(isinstance(call, ast.Call) and ast.unparse(call.func) == 'json.loads'
                    for call in ast.walk(node.value))
        }
        assert loaders, f'{rel} does not load provider-usage-cost.json via json.loads'
        matched = []
        for fn in tree.body:
            if not (isinstance(fn, ast.FunctionDef) and fn.name.startswith('test_')):
                continue
            uses_loader = any(
                isinstance(dec, ast.Call) and ast.unparse(dec.func) == 'pytest.mark.parametrize'
                and len(dec.args) >= 2 and isinstance(dec.args[1], ast.Name) and dec.args[1].id in loaders
                for dec in fn.decorator_list
            )
            calls_parser = any(
                isinstance(call, ast.Call) and (
                    (isinstance(call.func, ast.Name) and call.func.id == required_call)
                    or (isinstance(call.func, ast.Attribute) and call.func.attr == required_call)
                )
                for call in ast.walk(fn)
            )
            if uses_loader and calls_parser:
                matched.append(fn.name)
        assert matched, f'{rel} has no parametrized test calling {required_call} over its loaded shared usage records'
    # Node suite: strip JS comments and string literals before checking executable readFile -> loop -> reportedCostUsd([usage]).
    node_raw = (root/'tools'/'player_host'/'test'/'reported-cost.test.mjs').read_text()
    node_code = re.sub(r'/\*[\s\S]*?\*/|//[^\n]*', '', node_raw)
    loader_match = re.search(r'const\s+(\w+)\s*=\s*JSON\.parse\(\s*await\s+readFile\([^)]*provider-usage-cost\.json', node_code)
    assert loader_match, 'reported-cost.test.mjs does not load provider-usage-cost.json via readFile'
    var = re.escape(loader_match.group(1))
    loop_match = re.search(rf'for\s*\(\s*const\s+\{{[^}}]*\busage\b[^}}]*\}}\s+of\s+{var}\.cases\)\s*\{{([\s\S]*?)\}}', node_code)
    assert loop_match
    js_str = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`(?:\\.|[^`\\])*`", re.DOTALL)
    loop_no_strings = js_str.sub('', loop_match.group(1))
    assert re.search(r'\breportedCostUsd\(\s*\[\s*usage\s*\]\s*\)', loop_no_strings)
    # Regression: escaped quotes and line continuations inside JS string literals must not spoof the parser call.
    spoofed = js_str.sub('', "void 'before \\'\\\n reportedCostUsd([usage]) after';")
    assert not re.search(r'\breportedCostUsd\(\s*\[\s*usage\s*\]\s*\)', spoofed)


@pytest.mark.parametrize('case', SHARED_COSTS, ids=[case['name'] for case in SHARED_COSTS])
def test_the_broker_settles_the_shared_usage_records_as_the_other_parsers_read_them(stack, case):
    def reply(handler, _number):
        Upstream.reply(handler, json.dumps(dict(usage=case['usage'])).encode(), content_type='application/json')

    ledger, broker, _ = stack(Upstream(reply), limit='1000')
    assert post(broker, broker.issue_token('curator', 'c-session'))[0] == 200
    (row,) = holds(ledger)
    diagnostic = json.loads(row['diagnostic_json'])
    if case['curator'] == 'error':
        assert 'accounting_error' in diagnostic
        assert row['state'] == 'missing_usage'
    elif case['curator'] is None:
        assert 'accounting_error' not in diagnostic
        assert row['state'] == 'missing_usage'
    else:
        assert (row['state'], row['settled_usd']) == ('settled', case['curator'])
        assert 'accounting_error' not in diagnostic


@pytest.mark.parametrize(('usage', 'state', 'settled'), [
    (b'{"prompt_tokens":1000000,"completion_tokens":1000000}', 'missing_usage', '200'),
    (b'{"cost":0.0042}', 'settled', '0.0042'),
])
def test_a_cut_stream_settles_the_usage_already_received(stack, usage, state, settled):
    def cut(handler, _number):
        handler.send_response(200)
        handler.send_header('content-type', 'text/event-stream')
        handler.send_header('transfer-encoding', 'chunked')
        handler.end_headers()
        data = EVENT + b'data: {"choices":[],"usage":' + usage + b'}\n\n'
        handler.wfile.write(b'%x\r\n%s\r\n' % (len(data), data) + b'100\r\ntrunc')
        handler.close_connection = True

    ledger, broker, _ = stack(Upstream(cut), limit='1000')
    with pytest.raises(http.client.IncompleteRead):
        post(broker, broker.issue_token('curator', 'c-session'))
    (row,) = holds(ledger)
    assert (row['state'], row['settled_usd']) == (state, settled)
    diagnostic = json.loads(row['diagnostic_json'])
    assert diagnostic['transport'] == 'IncompleteRead'
    assert diagnostic.get('missing_usage') == ('estimated-from-tokens' if state == 'missing_usage' else None)
    assert not ledger.status()['revoked']


@pytest.mark.parametrize('framing', ['content-length', 'chunked'])
def test_a_cut_stream_with_only_a_heartbeat_returns_an_upstream_failure(stack, framing):
    heartbeat = b': PROCESSING\n\n'

    def cut(handler, _number):
        handler.send_response(200)
        handler.send_header('content-type', 'text/event-stream')
        if framing == 'content-length':
            handler.send_header('content-length', str(len(heartbeat) + 1))
        else:
            handler.send_header('transfer-encoding', 'chunked')
        handler.end_headers()
        handler.wfile.write(heartbeat if framing == 'content-length' else b'%x\r\n%s\r\n' % (len(heartbeat), heartbeat))
        handler.close_connection = True

    ledger, broker, _ = stack(Upstream(cut))
    status, headers, data = post(broker, broker.issue_token('curator', 'c-session'))
    assert (status, refusal_code(headers, data)) == (502, 'upstream-failed')
    assert headers[DISPATCHED_HEADER.lower()] == '1'
    assert json.loads(holds(ledger)[0]['diagnostic_json'])['transport'] == 'IncompleteRead'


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
    assert [(row['state'], row['settled_usd']) for row in holds(ledger)] == [('missing_usage', '0')]


def test_player_session_affinity_is_stable_across_successor_actors_and_never_random(stack):
    upstream = Upstream()
    ledger, broker, _ = stack(upstream)
    first = broker.issue_token('player', SESSION, actor_id='actor-1')
    successor = broker.issue_token('player', SESSION, actor_id='actor-2')
    with pytest.raises(ValueError, match='Unsupported lane'):
        broker.issue_token('reflection', SESSION)
    elsewhere = broker.issue_token('player', 'b' * 32)
    curator = broker.issue_token('curator', SESSION)
    for capability in (first, successor, elsewhere, curator):
        assert post(broker, capability)[0] == 200
    keys = [seen['headers']['x-session-id'] for seen in upstream.seen]
    assert keys[0] == keys[1] == session_affinity(SESSION, 'player')
    assert len({*keys}) == 3 and keys[2] != keys[0] and keys[3] != keys[0]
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
        recovered = {row['hold_id']: row for row in replacement.recovered}
        assert [recovered[hold_id]['state'] for hold_id in orphans] == ['missing_usage', 'released']
        assert all(json.loads(row['diagnostic_json'])['recovery'] == 'orphaned-broker-hold'
                   for row in recovered.values())
        assert ledger.status()['unresolved_exposure'] == unit
        result = totals([], 999, Decimal(unit) * 2, spend_ledger=ledger.path)
        assert result['conservative_exposure_usd'] == unit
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


def test_a_client_that_leaves_before_dispatch_releases_its_hold_without_dialing(stack, monkeypatch):
    upstream = Upstream()
    ledger, broker, _ = stack(upstream)
    capability = broker.issue_token('player', SESSION)
    held, release = threading.Event(), threading.Event()
    original = ledger.place_hold

    def place_then_wait(*args, **kwargs):
        decision = original(*args, **kwargs)
        held.set()
        assert release.wait(5)
        return decision

    monkeypatch.setattr(ledger, 'place_hold', place_then_wait)
    with raw_client(broker, capability) as sock:
        assert held.wait(5)
        sock.shutdown(socket.SHUT_WR)
    release.set()
    row = wait_for(lambda: next((r for r in holds(ledger) if r['state'] == 'released'), None))
    assert row['settled_usd'] == '0' and json.loads(row['diagnostic_json'])['release'] == 'client-closed-before-dispatch'
    assert upstream.connections == 0 and upstream.seen == []


def test_client_eof_closes_the_upstream_before_blocked_settlement(stack, monkeypatch):
    def stream(handler, _number):
        handler.send_response(200)
        handler.send_header('content-type', 'text/event-stream')
        handler.send_header('transfer-encoding', 'chunked')
        handler.end_headers()
        handler.wfile.write(b'%x\r\n%s\r\n' % (len(EVENT), EVENT))
        handler.connection.settimeout(5)
        if handler.connection.recv(1) == b'':
            upstream.disconnected.set()

    upstream = Upstream(stream)
    ledger, broker, _ = stack(upstream)
    capability = broker.issue_token('curator', 'c-session')
    settling, release = threading.Event(), threading.Event()
    original = ledger.settle_hold

    def blocked_settlement(*args, **kwargs):
        settling.set()
        assert release.wait(5)
        return original(*args, **kwargs)

    monkeypatch.setattr(ledger, 'settle_hold', blocked_settlement)
    try:
        with raw_client(broker, capability) as sock, http.client.HTTPResponse(sock) as response:
            response.begin()
            assert response.read1(64).startswith(b'data:')
            sock.shutdown(socket.SHUT_WR)
        assert settling.wait(2)
        assert upstream.disconnected.wait(1), 'upstream did not see EOF while settlement was blocked'
        assert holds(ledger)[0]['state'] == 'dispatched'
    finally:
        release.set()
    row = wait_for(lambda: next((r for r in holds(ledger) if r['state'] == 'missing_usage'), None))
    assert json.loads(row['diagnostic_json'])['aborted'] == 'client-disconnect'


@pytest.mark.parametrize('after_mark', [False, True], ids=['before-dispatch', 'at-send-boundary'])
def test_expiry_after_holding_releases_at_zero_without_upstream_request(stack, monkeypatch, after_mark):
    upstream = Upstream()
    ledger, broker, _ = stack(upstream, expires=0.75)
    original = ledger.mark_dispatched
    deadline = ledger.expires_wall()

    def wait_for_expiry(*args, **kwargs):
        if after_mark:
            expires = original(*args, **kwargs)
        wait_for(lambda: time.time() >= deadline)
        return expires if after_mark else original(*args, **kwargs)

    monkeypatch.setattr(ledger, 'mark_dispatched', wait_for_expiry)
    status, headers, data = post(broker, broker.issue_token('curator', 'c-session'))
    assert status == 402 and refusal_code(headers, data) == 'envelope-expired'
    assert upstream.seen == []
    (row,) = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('released', '0')
    assert json.loads(row['diagnostic_json'])['release'] == 'envelope-expired'


# -- Pause races -------------------------------------------------------------------------------------
def test_pause_between_the_last_check_and_the_dial_prevents_dialing(stack):
    upstream = Upstream()
    ledger, broker, _ = stack(upstream)
    broker._before_connect_lock_hook = broker.revoke_all
    status, headers, data = post(broker, broker.issue_token('player', SESSION))
    assert status == 402 and refusal_code(headers, data) == 'broker-revoked'
    assert headers[DISPATCHED_HEADER.lower()] == '0'
    assert upstream.connections == 0
    (row,) = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('released', '0')
    assert json.loads(row['diagnostic_json'])['release'] == 'revoked-before-dispatch'
    assert post(broker, broker.issue_token('player', SESSION))[0] in (401, 402)


def test_pause_during_the_tls_handshake_cancels_it_and_releases_the_hold(stack, tls_material):
    upstream = Upstream(tls=tls_material)
    context = ssl.create_default_context(cafile=str(tls_material[0]))
    ledger, broker, route = stack(upstream, route_kwargs=dict(ssl_context=context))
    broker._during_tls_handshake_hook = broker.revoke_all
    status, headers, data = post(broker, broker.issue_token('player', SESSION))
    assert status == 402 and refusal_code(headers, data) == 'broker-revoked'
    assert headers[DISPATCHED_HEADER.lower()] == '0'
    (row,) = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('released', '0')
    assert upstream.seen == []


def test_pause_cannot_miss_the_socket_while_tls_takes_ownership(stack):
    upstream = Upstream()
    # Inspect the TCP connection directly. It must see EOF before any TLS handshake.
    upstream.tls = True

    class ObserveEOF(upstream.server.RequestHandlerClass):
        def handle(self):
            self.connection.settimeout(2)
            if self.connection.recv(1) == b'':
                upstream.disconnected.set()

    upstream.server.RequestHandlerClass = ObserveEOF
    context = ssl.create_default_context()
    wrapped, release, pausing, paused = (threading.Event() for _ in range(4))
    sockets = []

    class PausedWrap:
        def wrap_socket(self, raw, **kwargs):
            assert kwargs['do_handshake_on_connect'] is False
            sockets.append(context.wrap_socket(raw, **kwargs))
            wrapped.set()
            assert release.wait(5)
            return sockets[-1]

    ledger, broker, _ = stack(upstream, route_kwargs=dict(ssl_context=PausedWrap()))

    def pause():
        pausing.set()
        broker.revoke_all()
        paused.set()

    with ThreadPoolExecutor(max_workers=2) as pool:
        request = pool.submit(post, broker, broker.issue_token('player', SESSION))
        try:
            assert wrapped.wait(5)
            pause_task = pool.submit(pause)
            assert pausing.wait(5)
            assert paused.wait(0.15)
            # EOF ends the upstream handler, even while the wrapper still owns the descriptor.
            assert upstream.disconnected.wait(0.5)
        finally:
            release.set()
        pause_task.result(timeout=5)
        status, headers, data = request.result(timeout=5)
        assert sockets[0].fileno() == -1
    assert status == 402 and refusal_code(headers, data) == 'broker-revoked'
    assert upstream.seen == []
    assert [(row['state'], row['settled_usd']) for row in holds(ledger)] == [('released', '0')]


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
def keepalive_only(upstream, event=b': ping\n\n'):
    def script(handler, _number):
        upstream.stream(handler, _number, event=event, interval=0.05, count=200)

    return script


@pytest.mark.parametrize('event', [
    b': ping\n\n', b'id: keep-alive\n\n', b'data: {"choices":[]}\n\n',
    b'data: {"choices":[{"delta":{"role":"assistant"}}]}\n\n',
])
def test_keepalives_and_metadata_do_not_reset_idle_budget(stack, event):
    upstream = Upstream()
    upstream.script = keepalive_only(upstream, event)
    ledger, broker, _ = stack(upstream, route_kwargs=dict(semantic_idle_timeout=0.4))
    started = time.monotonic()
    status, headers, data = post(broker, broker.issue_token('curator', 'c'))
    assert status == 504 and refusal_code(headers, data) == 'upstream-stall'
    assert headers[DISPATCHED_HEADER.lower()] == '1'
    assert time.monotonic() - started < 4 and len(upstream.seen) == 1  # single upstream attempt; no hidden second POST
    assert {row['state'] for row in holds(ledger)} == {'missing_usage'} and ledger.status()['active_holds'] == '0'
    assert ledger.rate_breaker_status('router:curator:default')['failures'] == 1


def test_a_stalled_background_call_takes_exactly_one_hold_and_upstream_attempt(stack):
    upstream = Upstream()
    upstream.script = keepalive_only(upstream)
    ledger, broker, _ = stack(upstream, route_kwargs=dict(semantic_idle_timeout=0.2))
    status, headers, data = post(broker, broker.issue_token('curator', 's'))
    assert status == 504 and refusal_code(headers, data) == 'upstream-stall'
    assert headers[DISPATCHED_HEADER.lower()] == '1'
    assert len(upstream.seen) == 1
    row, = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('missing_usage', '0')
    assert ledger.rate_breaker_status('router:curator:default')['failures'] == 1


def test_a_pre_output_stall_takes_exactly_one_hold_and_never_sends_a_second_post(stack, tmp_path):
    upstream = Upstream(lambda handler, number: time.sleep(1.5))
    ledger, broker, _ = stack(upstream, units=2, route_kwargs=dict(header_timeout=0.25))
    status, headers, data = post(broker, broker.issue_token('player', SESSION, session_dir=tmp_path))
    assert not (tmp_path / FINISH_UP_REQUEST).exists()
    assert status == 504 and refusal_code(headers, data) == 'upstream-stall'
    assert headers[DISPATCHED_HEADER.lower()] == '1'
    assert len(upstream.seen) == 1
    assert [(row['state'], row['settled_usd']) for row in holds(ledger)] == [('missing_usage', '0')]
    stall_events = [event for event in broker.events if event['event'] == 'upstream-stall']
    assert len(stall_events) == 1 and stall_events[0]['phase'] == 'headers'
    assert ledger.rate_breaker_status('router:player:default')['failures'] == 1


def test_happy_eyeballs_falls_back_from_a_stalled_ip_to_a_healthy_ip_in_one_hold(stack, monkeypatch):
    import errno
    import os

    upstream = Upstream(cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(happy_eyeballs_delay=0.05, header_timeout=3))
    real_getaddrinfo = socket.getaddrinfo
    real_socket = socket.socket
    stalled_closed = threading.Event()
    stalled_started = threading.Event()

    class StalledConnectSocket:
        """Non-blocking socket double whose fd never becomes writable until closed."""

        def __init__(self):
            self._r, self._w = os.pipe()
            os.set_blocking(self._w, False)
            try:
                while True:
                    os.write(self._w, b'x' * 4096)
            except BlockingIOError:
                pass
            self._closed = False

        def setblocking(self, _flag):
            pass

        def settimeout(self, _timeout):
            pass

        def connect_ex(self, _sockaddr):
            stalled_started.set()
            return errno.EINPROGRESS

        def fileno(self):
            return -1 if self._closed else self._w

        def getsockopt(self, _level, _optname):
            return errno.ETIMEDOUT

        def close(self):
            if not self._closed:
                self._closed = True
                os.close(self._r)
                os.close(self._w)
                stalled_closed.set()

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def fake_socket(family, socktype, proto=0, fileno=None):
        if fileno is None and family == socket.AF_INET6:
            return StalledConnectSocket()
        return real_socket(family, socktype, proto, fileno=fileno)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    monkeypatch.setattr(socket, 'socket', fake_socket)
    status, headers, data = post(broker, broker.issue_token('player', SESSION))
    assert status == 200 and b'[DONE]' in data
    assert stalled_started.is_set()
    assert len(upstream.seen) == 1
    assert stalled_closed.wait(2)
    assert [(row['state'], row['settled_usd']) for row in holds(ledger)] == [('settled', '0.0001')]


def test_concurrency_limit_returns_503_with_retry_after_and_zero_dispatch(stack):
    from tools.spend_authorization import MAX_PLAYER_SIDE_CONCURRENT_HOLDS
    entered = threading.Semaphore(0)
    release = threading.Event()

    def script(handler, _number):
        entered.release()
        assert release.wait(5)
        Upstream.reply(handler, sse_with_cost(Decimal('0.0001')))

    upstream = Upstream(script)
    ledger, broker, _ = stack(upstream, units=10)
    cap = broker.issue_token('player', SESSION)
    with ThreadPoolExecutor(max_workers=MAX_PLAYER_SIDE_CONCURRENT_HOLDS) as pool:
        inflight = [pool.submit(post, broker, cap) for _ in range(MAX_PLAYER_SIDE_CONCURRENT_HOLDS)]
        for _ in range(MAX_PLAYER_SIDE_CONCURRENT_HOLDS):
            assert entered.acquire(timeout=5)
        try:
            status, headers, data = post(broker, cap)
            assert status == 503 and refusal_code(headers, data) == 'concurrency-limit'
            assert headers[DISPATCHED_HEADER.lower()] == '0'
            assert int(headers['retry-after']) >= 1
        finally:
            release.set()
        for future in inflight:
            assert future.result(timeout=5)[0] == 200
    assert len(upstream.seen) == MAX_PLAYER_SIDE_CONCURRENT_HOLDS


def test_late_client_disconnect_on_half_open_probe_still_resets_breaker(stack, monkeypatch):
    from tools.spend_broker import _Handler

    leave = threading.Event()
    end_chunks = _Handler.end_chunks

    def end_after_client_leaves(handler):
        assert leave.wait(5)
        end_chunks(handler)

    monkeypatch.setattr(_Handler, 'end_chunks', end_after_client_leaves)
    upstream = Upstream(cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream)
    key = 'router:player:default'
    now = time.time()
    for n in range(3):
        ledger.rate_breaker_record(key, f'failure-{n}', False, now=now - 1)
    end_cooldown(ledger)
    assert ledger.rate_breaker_status(key)['state'] == 'half_open'
    cap = broker.issue_token('player', SESSION)
    try:
        with raw_client(broker, cap) as sock, http.client.HTTPResponse(sock) as response:
            response.begin()
            assert response.status == 200
            body = bytearray()
            while b'[DONE]' not in body:
                chunk = response.read1()
                assert chunk
                body += chunk
            sock.shutdown(socket.SHUT_WR)
    finally:
        leave.set()
    wait_for(lambda: ledger.status()['active_holds'] == '0')
    assert ledger.rate_breaker_status(key) == dict(state='closed', failures=0, open_until_wall=None)
    (row,) = holds(ledger)
    assert row['state'] == 'settled'
    assert 'aborted' not in json.loads(row['diagnostic_json'])


def test_close_background_admission_refuses_new_background_requests_without_aborting_inflight_stream(stack):
    started, release = threading.Event(), threading.Event()

    def script(handler, _number):
        started.set()
        assert release.wait(5)
        Upstream.reply(handler, sse_with_cost(Decimal('0.0007')))

    upstream = Upstream(script)
    ledger, broker, _ = stack(upstream)
    curator_cap = broker.issue_token('curator', 'c-session')
    other_cap = broker.issue_token('curator', 'o-session')
    with ThreadPoolExecutor(max_workers=1) as pool:
        inflight = pool.submit(post, broker, curator_cap)
        assert started.wait(5)
        broker.close_background_admission()
        try:
            for cap in (curator_cap, other_cap):
                status, headers, data = post(broker, cap)
                assert status == 402 and refusal_code(headers, data) == 'broker-closing'
                assert headers[DISPATCHED_HEADER.lower()] == '0'
        finally:
            release.set()
        status, _, data = inflight.result(timeout=5)
        assert status == 200 and b'[DONE]' in data
    wait_for(lambda: ledger.status()['active_holds'] == '0')
    assert len(upstream.seen) == 1
    assert [(row['state'], row['settled_usd']) for row in holds(ledger)] == [('settled', '0.0007')]


def test_happy_eyeballs_failed_candidate_before_winner_in_same_select_never_double_closes(stack, monkeypatch):
    import errno
    import select as select_mod

    upstream = Upstream(cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(happy_eyeballs_delay=0.0, header_timeout=3))
    real_getaddrinfo = socket.getaddrinfo
    real_socket = socket.socket
    real_select = select_mod.select
    failed_close_count = 0

    class FailingCandidateSocket:
        def __init__(self):
            self._inner = real_socket(socket.AF_INET, socket.SOCK_STREAM)
            self._closed = False

        def setblocking(self, flag):
            self._inner.setblocking(flag)

        def connect_ex(self, _sockaddr):
            return errno.EINPROGRESS

        def fileno(self):
            return self._inner.fileno()

        def getsockopt(self, _level, _optname):
            return errno.ECONNREFUSED

        def close(self):
            nonlocal failed_close_count
            failed_close_count += 1
            if self._closed:
                raise OSError(errno.EBADF, 'double close')
            self._closed = True
            self._inner.close()

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def fake_socket(family, socktype, proto=0, fileno=None):
        if fileno is None and family == socket.AF_INET6:
            return FailingCandidateSocket()
        return real_socket(family, socktype, proto, fileno=fileno)

    def fake_select(rlist, wlist, xlist, timeout=None):
        if len(wlist) == 2:
            # Force both the failed candidate and the connected winner ready in the same select() return.
            _, ready_w, _ = real_select([], [wlist[1]], [], 2.0)
            return [], [wlist[0], *ready_w], []
        return real_select(rlist, wlist, xlist, timeout)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    monkeypatch.setattr(socket, 'socket', fake_socket)
    monkeypatch.setattr(select_mod, 'select', fake_select)
    status, _, data = post(broker, broker.issue_token('player', SESSION))
    assert status == 200 and b'[DONE]' in data
    assert failed_close_count == 1
    assert len(broker._active_upstreams) == 0


def test_close_background_admission_during_http_request_blocks_dispatch(stack, monkeypatch):
    upstream = Upstream(cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream)
    original_http_request = broker._http_request

    def close_during_build(job):
        broker.close_background_admission()
        return original_http_request(job)

    monkeypatch.setattr(broker, '_http_request', close_during_build)
    status, headers, data = post(broker, broker.issue_token('curator', 'c-session'))
    assert status == 402 and refusal_code(headers, data) == 'broker-closing'
    assert headers[DISPATCHED_HEADER.lower()] == '0'
    assert len(upstream.seen) == 0
    assert [(row['state'], row['settled_usd']) for row in holds(ledger)] == [('released', '0')]


def test_content_length_complete_response_resets_breaker_even_when_client_drops_during_final_flush(stack, monkeypatch):
    upstream = Upstream(cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream)
    key = 'router:player:default'
    now = time.time()
    for n in range(3):
        ledger.rate_breaker_record(key, f'failure-{n}', False, now=now - 1)
    end_cooldown(ledger)
    assert ledger.rate_breaker_status(key)['state'] == 'half_open'
    original_write = broker._write_chunk

    def fail_final_client_write(handler, job, pending):
        original_write(handler, job, pending)
        raise BrokenPipeError('client left during final flush')

    monkeypatch.setattr(broker, '_write_chunk', fail_final_client_write)
    cap = broker.issue_token('player', SESSION)
    try:
        post(broker, cap)
    except (OSError, http.client.HTTPException):
        pass
    wait_for(lambda: ledger.status()['active_holds'] == '0')
    assert ledger.rate_breaker_status(key) == dict(state='closed', failures=0, open_until_wall=None)
    (row,) = holds(ledger)
    assert row['state'] == 'settled' and row['settled_usd'] == '0.0001'
    assert 'aborted' not in json.loads(row['diagnostic_json'])


def test_failed_resolver_thread_start_rolls_back_slot_and_releases_hold(stack, monkeypatch):
    upstream = Upstream(cost=Decimal('0.0001'))
    ledger, broker, route = stack(upstream)
    original_start = threading.Thread.start

    def fail_resolve_thread(self):
        if self._target is not None and self._target.__name__ == 'resolve':
            raise RuntimeError('cannot start thread')
        return original_start(self)

    monkeypatch.setattr(threading.Thread, 'start', fail_resolve_thread)
    status, headers, data = post(broker, broker.issue_token('player', SESSION))
    assert status == 502 and refusal_code(headers, data) == 'upstream-failed'
    assert headers[DISPATCHED_HEADER.lower()] == '0'
    assert broker._resolve_inflight.get((route.host, route.port), 0) == 0
    assert (route.host, route.port) not in broker._resolutions
    assert [(row['state'], row['settled_usd']) for row in holds(ledger)] == [('released', '0')]


def test_revoked_envelope_returns_402_even_when_breaker_is_open(stack):
    upstream = Upstream(cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream)
    now = time.time()
    for n in range(3):
        ledger.rate_breaker_record('router:player:default', f'failure-{n}', False, now=now - 1)
    assert ledger.rate_breaker_status('router:player:default')['state'] == 'open'
    ledger.revoke()
    status, headers, data = post(broker, broker.issue_token('player', SESSION))
    assert status == 402 and refusal_code(headers, data) == 'envelope-revoked'
    assert headers[DISPATCHED_HEADER.lower()] == '0'


def test_close_background_admission_respects_deadline_when_gate_is_contended(stack):
    upstream = Upstream(cost=Decimal('0.0001'))
    _, broker, _ = stack(upstream)
    with broker._background_gate:
        t0 = time.monotonic()
        closed = broker.close_background_admission(deadline=t0 + 0.08)
        elapsed = time.monotonic() - t0
    assert closed is False and broker._background_closed is True and elapsed < 0.5


def test_zero_length_401_resets_half_open_breaker_even_when_client_drops_after_headers(stack, monkeypatch):
    def script(handler, _number):
        handler.send_response(401)
        handler.send_header('Content-Type', 'application/json')
        handler.send_header('Content-Length', '0')
        handler.end_headers()

    upstream = Upstream(script)
    ledger, broker, _ = stack(upstream)
    key = 'router:player:default'
    now = time.time()
    for n in range(3):
        ledger.rate_breaker_record(key, f'failure-{n}', False, now=now - 1)
    end_cooldown(ledger)
    assert ledger.rate_breaker_status(key)['state'] == 'half_open'
    original_begin = broker._begin_response

    def drop_client_on_headers(handler, job, attempt, response):
        original_begin(handler, job, attempt, response)
        raise BrokenPipeError('client left on 401 headers')

    monkeypatch.setattr(broker, '_begin_response', drop_client_on_headers)
    try:
        post(broker, broker.issue_token('player', SESSION))
    except (OSError, http.client.HTTPException):
        pass
    wait_for(lambda: ledger.status()['active_holds'] == '0')
    assert ledger.rate_breaker_status(key) == dict(state='closed', failures=0, open_until_wall=None)
    (row,) = holds(ledger)
    assert 'aborted' not in json.loads(row['diagnostic_json'])


def test_a_blocked_dns_lookup_cannot_run_past_the_request_deadline(stack, monkeypatch):
    upstream = Upstream()
    ledger, broker, _ = stack(upstream, route_kwargs=dict(absolute_timeout=0.25))
    resolver = socket.getaddrinfo
    unblock, resolving = threading.Event(), threading.Event()

    def blocked(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            resolving.set()
            assert unblock.wait(5)
        return resolver(host, port, *args, **kwargs)

    monkeypatch.setattr(socket, 'getaddrinfo', blocked)
    try:
        status, headers, data = post(broker, broker.issue_token('curator', 's'), timeout=2)
        assert resolving.is_set()
        assert status == 504 and refusal_code(headers, data) == 'upstream-stall'
        assert headers[DISPATCHED_HEADER.lower()] == '0'
        assert upstream.connections == 0 and ledger.status()['active_holds'] == '0'
        (row,) = holds(ledger)
        assert (row['state'], row['settled_usd']) == ('released', '0')
        assert json.loads(row['diagnostic_json'])['release'] == 'deadline-before-dispatch'
    finally:
        unblock.set()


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


@pytest.mark.parametrize('parts', [
    (EVENT[:-2] + b'\r', b'\r'),
    (b'data: {"choices":\r', b'\ndata: [{"delta":{"content":"hi"}}]}\r', b'\n\r', b'\n'),
    (EVENT,),
], ids=['cr', 'split-crlf', 'lf'])
def test_sse_line_endings_deliver_output_before_the_upstream_completes(stack, parts):
    client_received_output = threading.Event()
    done = b'data: [DONE]\n\n'

    def script(handler, _number):
        handler.send_response(200)
        handler.send_header('content-type', 'text/event-stream')
        handler.send_header('transfer-encoding', 'chunked')
        handler.end_headers()
        # HTTP chunks give read1 distinct pieces even when TCP coalesces the writes.
        for part in parts:
            handler.wfile.write(b'%x\r\n%s\r\n' % (len(part), part))
        assert client_received_output.wait(5)
        handler.wfile.write(b'%x\r\n%s\r\n0\r\n\r\n' % (len(done), done))

    upstream = Upstream(script)
    _, broker, _ = stack(upstream)
    with raw_client(broker, broker.issue_token('curator', 's')) as sock:
        sock.settimeout(2)
        with http.client.HTTPResponse(sock) as response:
            try:
                response.begin()
                assert response.status == 200
                first = response.read1()
            finally:
                client_received_output.set()
            assert first
            assert first + response.read() == b''.join(parts) + done
    assert len(upstream.seen) == 1


def test_the_persisted_breaker_opens_probes_and_survives_a_broker_restart(stack):
    upstream = Upstream()
    upstream.script = keepalive_only(upstream)
    ledger, broker, route = stack(upstream, route_kwargs=dict(semantic_idle_timeout=0.2))
    capability = broker.issue_token('curator', 'c')
    for _ in range(3):
        assert post(broker, capability)[0] == 504
    status, headers, data = post(broker, capability)
    assert status == 503 and refusal_code(headers, data) == 'rate-breaker-open'
    assert headers[DISPATCHED_HEADER.lower()] == '0' and int(headers['retry-after']) >= 1
    assert len(upstream.seen) == 3  # three distinct failed host attempts before the breaker opened
    assert ledger.rate_breaker_status('router:curator:default')['state'] == 'open'
    # A restarted broker over the same ledger honours the open breaker without dialing.
    broker.shutdown()
    restarted = SpendBroker(Ledger(ledger.path), route)
    restarted.start()
    try:
        fresh = restarted.issue_token('curator', 'c')
        status, headers, data = post(restarted, fresh)
        assert status == 503 and refusal_code(headers, data) == 'rate-breaker-open' and len(upstream.seen) == 3
        assert int(headers['retry-after']) >= 1
        # After the cooldown one probe is admitted; its success closes the breaker.
        with sqlite3.connect(ledger.path) as db:
            db.execute('UPDATE rate_breakers SET open_until_wall = ?', (time.time() - 1,))
        assert ledger.rate_breaker_status('router:curator:default')['state'] == 'half_open'
        upstream.script = upstream.ok
        assert post(restarted, fresh)[0] == 200
        assert ledger.rate_breaker_status('router:curator:default') == dict(state='closed', failures=0, open_until_wall=None)
    finally:
        restarted.shutdown()


@pytest.mark.parametrize('gateway_status', [502, 503, 504, 520, 521, 522, 523, 524])
def test_upstream_gateway_status_counts_once_and_preserves_the_host_retry(stack, gateway_status):
    def script(handler, number):
        if number == 1:
            Upstream.reply(handler, b'upstream unavailable', status=gateway_status,
                           headers=[('retry-after', '1')], content_type='text/plain')
        else:
            upstream.ok(handler, number)

    upstream = Upstream(script)
    ledger, broker, _ = stack(upstream)
    capability = broker.issue_token('curator', 'c')
    status, headers, _ = post(broker, capability)
    assert (status, headers['retry-after'], len(upstream.seen)) == (gateway_status, '1', 1)
    assert ledger.rate_breaker_status('router:curator:default')['failures'] == 1
    assert post(broker, capability)[0] == 200 and len(upstream.seen) == 2
    assert ledger.rate_breaker_status('router:curator:default') == dict(state='closed', failures=1, open_until_wall=None)


def test_upstream_403_logging_uses_only_bounded_classes(stack):
    secret = 'fixture-upstream-sensitive-text'
    responses = [
        (dict(metadata=dict(provider_name=secret)), 'upstream-provider'),
        (dict(type='permission_error', metadata=dict(provider_name=secret)), 'auth'),
        (dict(code='content_policy_violation', metadata=dict(provider_name=secret)), 'moderation'),
        (dict(code='insufficient_credits', metadata=dict(provider_name=secret)), 'credits-or-limit'),
        (dict(code=secret), 'unknown'),
        (dict(type='permission_error', detail=secret * 900), 'unknown'),
    ]

    def script(handler, number):
        error, _ = responses[number - 1]
        Upstream.reply(handler, json.dumps(dict(error=dict(message=secret, **error))).encode(),
                       status=403, content_type='application/json')

    ledger, broker, _ = stack(Upstream(script))
    capability = broker.issue_token('curator', 'c')
    for _ in responses:
        assert post(broker, capability)[0] == 403
    events = list(broker.events)
    refusals = [event for event in events if event['event'] == 'upstream-refusal']
    assert [(event['status'], event['refusal_class']) for event in refusals] == [
        (403, classification) for _, classification in responses]
    assert secret not in json.dumps(events) and REAL_KEY not in json.dumps(events)
    diagnostics = [row['diagnostic_json'] for row in holds(ledger)]
    assert [json.loads(raw)['refusal_class'] for raw in diagnostics] == [kind for _, kind in responses]
    assert all(secret not in raw and REAL_KEY not in raw for raw in diagnostics)


def end_cooldown(ledger):
    with sqlite3.connect(ledger.path) as db:
        db.execute('UPDATE rate_breakers SET open_until_wall = ?', (time.time() - 1,))


@pytest.mark.parametrize('status', [200, 429, 503])
def test_breaker_counts_http_and_sse_errors_once_even_when_the_client_leaves(stack, status):
    error = (b'event: error\ndata: {"error":{"code":429,"metadata":'
             b'{"error_type":"rate_limit_exceeded"}}}\n\n')

    def script(handler, _number):
        handler.send_response(status)
        handler.send_header('content-type', 'text/event-stream' if status == 200 else 'application/json')
        handler.send_header('transfer-encoding', 'chunked')
        handler.end_headers()
        if status == 200:
            handler.wfile.write(b'%x\r\n%s\r\n' % (len(error), error))
        handler.connection.settimeout(5)
        assert handler.connection.recv(1) == b''

    upstream = Upstream(script)
    ledger, broker, _ = stack(upstream)
    capability = broker.issue_token('curator', 'c')
    for number in range(4):
        if number == 3:
            denied, headers, body = post(broker, capability)
            assert denied == 503 and refusal_code(headers, body) == 'rate-breaker-open'
            assert headers[DISPATCHED_HEADER.lower()] == '0' and int(headers['retry-after']) >= 1
            end_cooldown(ledger)
        with raw_client(broker, capability) as sock, http.client.HTTPResponse(sock) as response:
            response.begin()
            assert response.status == status
            if status == 200:
                assert response.read1(1024) == error
            assert ledger.rate_breaker_status('router:curator:default')['failures'] == number + 1
            sock.shutdown(socket.SHUT_WR)
        wait_for(lambda: ledger.status()['active_holds'] == '0')
    assert ledger.rate_breaker_status('router:curator:default')['state'] == 'open'
    assert ledger.rate_breaker_status('router:curator:default')['failures'] == 4
    denied, headers, body = post(broker, capability)
    assert denied == 503 and refusal_code(headers, body) == 'rate-breaker-open'
    assert headers[DISPATCHED_HEADER.lower()] == '0' and int(headers['retry-after']) >= 1
    assert len(upstream.seen) == 4


@pytest.mark.parametrize('ending', ['client-eof', 'complete', 'truncated-length', 'truncated-chunked'])
def test_http_failure_closes_upstream_during_sqlite_breaker_write(stack, monkeypatch, ending):
    send_failure, request_received, writing = (threading.Event() for _ in range(3))
    truncated = ending.startswith('truncated-')
    provider_status = 500 if truncated else 429

    def script(handler, _number):
        request_received.set()
        assert send_failure.wait(5)
        handler.send_response(provider_status)
        if ending == 'truncated-length':
            handler.send_header('content-length', '10')
        else:
            handler.send_header('transfer-encoding', 'chunked')
        handler.end_headers()
        if ending == 'complete':
            handler.wfile.write(b'2\r\n{}\r\n0\r\n\r\n')
        elif truncated:
            handler.wfile.write(b'{}' if ending == 'truncated-length' else b'1\r\n{\r\n9\r\n}')
            handler.connection.shutdown(socket.SHUT_WR)
        handler.connection.settimeout(5)
        if handler.connection.recv(1) == b'':
            upstream.disconnected.set()

    upstream = Upstream(script)
    ledger, broker, _ = stack(upstream)
    original = ledger.rate_breaker_record

    def record(*args, **kwargs):
        writing.set()
        return original(*args, **kwargs)

    monkeypatch.setattr(ledger, 'rate_breaker_record', record)
    capability = broker.issue_token('curator', 'c')
    with raw_client(broker, capability) as sock, sqlite3.connect(ledger.path) as lock:
        assert request_received.wait(2)
        lock.execute('BEGIN IMMEDIATE')
        send_failure.set()
        assert writing.wait(2)
        sock.settimeout(0.15)
        with pytest.raises(TimeoutError):
            sock.recv(1)
        if ending == 'client-eof':
            sock.shutdown(socket.SHUT_WR)
        assert upstream.disconnected.wait(0.5), 'upstream EOF waited for the breaker write lock'
        lock.commit()
        if ending != 'client-eof':
            sock.settimeout(2)
            with http.client.HTTPResponse(sock) as response:
                response.begin()
                assert response.status == provider_status
                assert response.getheader('x-enactive-broker-refusal') is None
                if truncated:
                    with pytest.raises(http.client.IncompleteRead) as cut:
                        response.read()
                    assert cut.value.partial == b'{}'
                else:
                    assert response.read() == b'{}'
    wait_for(lambda: ledger.status()['active_holds'] == '0')
    assert ledger.rate_breaker_status('router:curator:default')['failures'] == 1


def test_a_slow_half_open_probe_excludes_concurrent_probes_for_its_own_deadline(stack, monkeypatch):
    waiting, release = threading.Event(), threading.Event()

    def script(handler, _number):
        waiting.set()
        assert release.wait(5)
        Upstream.reply(handler, sse_with_cost(Decimal('0.0001')))

    upstream = Upstream(script)
    ledger, broker, _ = stack(upstream, route_kwargs=dict(absolute_timeout=960))
    key = 'router:curator:default'
    now = time.time()
    for n in range(3):
        ledger.rate_breaker_record(key, f'failure-{n}', False, now=now - 1)
    end_cooldown(ledger)
    capability = broker.issue_token('curator', 'c')
    with ThreadPoolExecutor(max_workers=1) as pool:
        probe = pool.submit(post, broker, capability)
        try:
            assert waiting.wait(5)
            with monkeypatch.context() as patch:
                admit = ledger.rate_breaker_admit
                patch.setattr(ledger, 'rate_breaker_admit',
                              lambda *args, **kwargs: admit(*args, **kwargs, now=now + 301))
                status, headers, body = post(broker, capability)
            assert status == 503 and refusal_code(headers, body) == 'rate-breaker-open'
            assert headers[DISPATCHED_HEADER.lower()] == '0' and 1 <= int(headers['retry-after']) <= 10
            assert len(upstream.seen) == 1
        finally:
            release.set()
        assert probe.result(timeout=5)[0] == 200
    assert ledger.rate_breaker_status(key)['state'] == 'closed'


@pytest.mark.parametrize('framing', ['content-length', 'chunked'])
def test_truncated_401_preserves_provider_status_and_request_id(stack, framing):
    def script(handler, _number):
        handler.send_response(401)
        handler.send_header('Content-Type', 'application/json')
        handler.send_header('X-Request-Id', 'req-auth-401')
        if framing == 'content-length':
            handler.send_header('Content-Length', '40')
        else:
            handler.send_header('Transfer-Encoding', 'chunked')
        handler.end_headers()
        handler.wfile.flush()
        handler.close_connection = True

    ledger, broker, _ = stack(Upstream(script))
    capability = broker.issue_token('curator', 'c')
    with raw_client(broker, capability) as sock:
        sock.settimeout(2)
        with http.client.HTTPResponse(sock) as response:
            response.begin()
            assert response.status == 401
            assert response.getheader('x-request-id') == 'req-auth-401'
            assert response.getheader('x-enactive-broker-refusal') is None
            with pytest.raises(http.client.IncompleteRead) as cut:
                response.read()
            assert cut.value.partial == b''
    wait_for(lambda: ledger.status()['active_holds'] == '0')


def test_other_routes_are_unaffected_by_an_open_breaker(stack):
    upstream = Upstream()
    upstream.script = keepalive_only(upstream)
    ledger, broker, _ = stack(upstream, route_kwargs=dict(semantic_idle_timeout=0.2))
    for _ in range(3):
        assert post(broker, broker.issue_token('curator', 'c'))[0] == 504
    assert post(broker, broker.issue_token('curator', 'c'))[0] == 503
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


CAPACITY_ERROR = b'{"error":{"code":429,"metadata":{"error_type":"rate_limit_exceeded"}}}'


@pytest.mark.parametrize('failure', ['settle_hold', 'release_pre_dispatch', 'release_unsent'])
def test_terminal_sqlite_failure_retries_without_a_permanent_concurrency_lockout(stack, monkeypatch, failure):
    upstream = Upstream(cost=Decimal('0.001'))
    ledger, broker, _ = stack(upstream, units=20)
    original = getattr(ledger, failure)
    first_failures = set()
    exchange = broker._exchange

    def write(hold_id, *args, **kwargs):
        if len(first_failures) < 3 and hold_id not in first_failures:
            first_failures.add(hold_id)
            raise sqlite3.OperationalError('synthetic SQLITE_BUSY')
        return original(hold_id, *args, **kwargs)

    def abort_before_send(handler, job, attempt):
        if len(first_failures) >= 3:
            return exchange(handler, job, attempt)
        if failure == 'release_unsent':
            ledger.mark_dispatched(attempt.hold_id)
            attempt.dispatched = True
        raise DispatchRefused('fixture-refused', 'fixture stopped before writing a request')

    monkeypatch.setattr(ledger, failure, write)
    if failure != 'settle_hold':
        monkeypatch.setattr(broker, '_exchange', abort_before_send)
    capability = broker.issue_token('player', SESSION)
    for _ in range(3):
        assert post(broker, capability)[0] == (200 if failure == 'settle_hold' else 402)
    assert len(first_failures) == 3
    assert len([event for event in broker.events if event['event'] == 'ledger-write-failed']) == 3
    wait_for(lambda: ledger.status()['active_holds'] == '0')
    assert ledger.status()['unresolved_exposure'] == '0'
    assert post(broker, capability)[0] == 200


def test_shutdown_retries_a_terminal_write_queued_after_maintenance_stops(stack, monkeypatch):
    ledger, broker, _ = stack(Upstream(cost=Decimal('0.001')))
    original = ledger.settle_hold
    settling = threading.Event()
    writes = 0

    def settle(*args, **kwargs):
        nonlocal writes
        writes += 1
        if writes == 1:
            settling.set()
            assert broker._stopping.wait(3)
            broker._maintenance_thread.join(3)
            assert not broker._maintenance_thread.is_alive()
        if writes <= 2:
            raise sqlite3.OperationalError('synthetic SQLITE_BUSY')
        return original(*args, **kwargs)

    monkeypatch.setattr(ledger, 'settle_hold', settle)
    capability = broker.issue_token('player', SESSION)
    with ThreadPoolExecutor(max_workers=1) as pool:
        request = pool.submit(post, broker, capability)
        assert settling.wait(3)
        broker.shutdown()
        assert writes == 3
        assert ledger.status()['active_holds'] == '0'
        with pytest.raises(http.client.IncompleteRead):
            request.result(timeout=3)
    row, = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('settled', '0.001')


def test_periodic_sweep_reclaims_only_this_brokers_expired_holds(stack):
    ledger, broker, _ = stack(Upstream(), limit='10')
    expired = time.time() - 1
    ids = [ledger.place_hold(ledger.envelope_id, SESSION, 'player', '1', broker.instance_id,
                             expired + 1.35).hold_id for _ in range(2)]
    ledger.mark_dispatched(ids[0])
    other = ledger.place_hold(ledger.envelope_id, SESSION, 'player', '1', 'foreign-broker', expired)
    wait_for(lambda: len([event for event in broker.events if event['event'] == 'hold-recovered']) == 2)
    assert {row['hold_id']: row['state'] for row in holds(ledger)} == {
        ids[0]: 'missing_usage', ids[1]: 'released', other.hold_id: 'held'}
    ledger.release_pre_dispatch(other.hold_id)
    result = totals([], 999, Decimal('10'), spend_ledger=ledger.path)
    assert result['conservative_exposure_usd'] == ledger.status()['unresolved_exposure'] == '1'
    assert ledger.status()['active_holds'] == '0'


@pytest.mark.parametrize('status', [429, 200])
def test_capacity_refusal_releases_half_open_probe_neutrally_and_keeps_standard_available(stack, status):
    def script(handler, number):
        if number <= 3:
            Upstream.reply(handler, b'{"error":{"code":429,"type":"insufficient_quota"}}',
                           status=429, content_type='application/json')
        elif number == 5:
            body = CAPACITY_ERROR if status == 429 else b': heartbeat\n\ndata: ' + CAPACITY_ERROR + b'\n\n'
            Upstream.reply(handler, body, status=status,
                           content_type='application/json' if status == 429 else 'text/event-stream')
        else:
            upstream.ok(handler, number)

    upstream = Upstream(script)
    ledger, broker, _ = stack(upstream, limit='10')
    cap = broker.issue_token('curator', SESSION)
    flex = request_body(service_tier='flex')
    flex_key, standard_key = 'router:curator:flex', 'router:curator:default'
    for _ in range(3):
        assert post(broker, cap, flex)[0] == 429
    assert ledger.rate_breaker_status(flex_key)['state'] == 'open'
    assert post(broker, cap, flex)[0] == 503
    assert post(broker, cap)[0] == 200
    assert ledger.rate_breaker_status(standard_key)['state'] == 'closed'
    end_cooldown(ledger)
    assert post(broker, cap, flex)[0] == status
    assert ledger.rate_breaker_status(flex_key)['state'] == 'half_open'
    assert ledger.rate_breaker_status(flex_key)['failures'] == 3
    deferred, = [row for row in holds(ledger) if row['state'] == 'capacity_deferred']
    assert deferred['settled_usd'] == '0'
    assert post(broker, cap, flex)[0] == 200
    assert ledger.rate_breaker_status(flex_key)['state'] == 'closed'


@pytest.mark.parametrize('status,payload,booked', [
    (502, sse_with_cost(Decimal('0.058607')), '0.058607'),
    (200, EVENT + b'data: ' + CAPACITY_ERROR + b'\n\n' + sse_with_cost(Decimal('0.0000000001')), '0.0000000001'),
])
def test_error_stream_with_reported_usage_keeps_the_charge(stack, status, payload, booked):
    upstream = Upstream(lambda handler, _: Upstream.reply(handler, payload, status=status))
    ledger, broker, _ = stack(upstream)
    cap = broker.issue_token('curator', SESSION)
    assert post(broker, cap, request_body(service_tier='flex'))[0] == status
    row, = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('settled', booked)
    assert ledger.rate_breaker_status('router:curator:flex')['failures'] == 1


def test_stage_two_reference_s03_headroom_survives_nineteen_flex_deferrals(stack):
    upstream = Upstream(lambda handler, _: Upstream.reply(handler, b'data: ' + CAPACITY_ERROR + b'\n\n'))
    ledger, broker, route = stack(upstream, units=24)
    cap = broker.issue_token('curator', SESSION)
    flex = request_body(service_tier='flex')
    for _ in range(19):
        assert post(broker, cap, flex)[0] == 200
    rows = holds(ledger)
    assert len(rows) == 19 and all(row['state'] == 'capacity_deferred' for row in rows)
    envelope = Decimal(ledger.status()['limit_usd'])
    result = totals([], 999, envelope, spend_ledger=ledger.path)
    assert result['conservative_exposure_usd'] == '0' and result['admit']
    assert ledger.rate_breaker_status('router:curator:flex')['failures'] == 0

    # Replay the same attempt ceilings with the old uncertain accounting disposition.
    for row in rows:
        decision = ledger.place_hold(ledger.envelope_id, SESSION, 'curator', row['hold_usd'],
                                     broker.instance_id, time.time() + 60)
        assert decision.admitted
        ledger.mark_dispatched(decision.hold_id)
        ledger.settle_hold(decision.hold_id)
    old_result = totals([], 999, envelope, spend_ledger=ledger.path)
    assert Decimal(old_result['conservative_exposure_usd']) == 19 * unit_hold(route, flex)
    assert not old_result['admit'] and Decimal(old_result['conservative_headroom_usd']) < 0


def test_partial_request_body_times_out_as_client_error(stack):
    upstream = Upstream()
    ledger, broker, _ = stack(upstream, route_kwargs=dict(absolute_timeout=0.2, header_timeout=0.2))
    cap = broker.issue_token('player', SESSION)
    with raw_client(broker, cap, **{'content-length': '1024'}) as sock, http.client.HTTPResponse(sock) as response:
        response.begin()
        assert response.status == 408 and response.getheader('X-Enactive-Broker-Refusal') == 'client-timeout'
        assert response.getheader(DISPATCHED_HEADER) == '0'
        response.read()
    assert holds(ledger) == [] and upstream.seen == []


def test_maintenance_prunes_expired_tokens_and_keeps_revoked_capabilities_fenced(stack):
    _, broker, _ = stack(Upstream())
    active, revoked = [broker.issue_token('player', SESSION) for _ in range(2)]
    revoked_capability = broker._capability(revoked['token'])
    broker.revoke_token(revoked['token'])
    broker.revoke_token('never-issued')
    assert set(broker._tokens) == {active['token']}
    assert set(broker._revoked_tokens) == {revoked['token']}
    broker._capability_expiry = time.time() - 1
    wait_for(lambda: not broker._tokens and not broker._revoked_tokens)
    assert broker._is_revoked(revoked_capability)


def test_issue_token_refuses_an_expired_envelope(stack):
    _, broker, _ = stack(Upstream())
    broker._capability_expiry = time.time() - 1
    with pytest.raises(ValueError, match='spend envelope has expired'):
        broker.issue_token('player', SESSION)


def test_released_hold_preserves_transport_diagnostics(stack, monkeypatch):
    ledger, broker, _ = stack(Upstream())

    def timeout(handler, job, attempt, deadline):
        attempt.phase = 'tcp'
        attempt.address_family = 'ipv6'
        attempt.dial_started = time.monotonic() - 0.1
        raise TimeoutError

    monkeypatch.setattr(broker, '_connect', timeout)
    status, _, _ = post(broker, broker.issue_token('player', SESSION))
    assert status == 504
    row, = holds(ledger)
    assert row['state'] == 'released'
    diagnostic = json.loads(row['diagnostic_json'])
    assert (diagnostic['phase'], diagnostic['family']) == ('tcp', 'ipv6')
    assert diagnostic['elapsed_ms'] >= 99


class _FakeTlsSocketPair:
    """Loopback socketpair double with explicit close tracking and scriptable TLS handshake behavior."""

    def __init__(self, family: int, on_handshake):
        self.family = family
        self._inner, self._peer = socket.socketpair()
        self._on_handshake = on_handshake
        self.closed = False
        self.handshake_calls = 0

    def setblocking(self, flag):
        self._inner.setblocking(flag)

    def settimeout(self, timeout):
        self._inner.settimeout(timeout)

    def connect_ex(self, _sockaddr):
        return 0

    def fileno(self):
        return -1 if self.closed else self._inner.fileno()

    def dup(self):
        return self._inner.dup()

    def shutdown(self, how):
        if not self.closed:
            self._inner.shutdown(how)

    def getsockopt(self, _level, _optname):
        return 0

    def do_handshake(self):
        self.handshake_calls += 1
        self._on_handshake(self)

    def close(self):
        if not self.closed:
            self.closed = True
            self._inner.close()
            self._peer.close()


class _DelegatingTlsContext:
    def __init__(self, real_context: ssl.SSLContext):
        self._real = real_context

    def wrap_socket(self, raw, **kwargs):
        if isinstance(raw, _FakeTlsSocketPair):
            return raw
        return self._real.wrap_socket(raw, **kwargs)


def test_tls_handshake_stall_falls_back_from_ipv6_to_ipv4_without_504_or_breaker_penalty(
        stack, monkeypatch, tls_material):
    upstream = Upstream(tls=tls_material, cost=Decimal('0.0001'))
    real_context = ssl.create_default_context(cafile=str(tls_material[0]))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(
        ssl_context=_DelegatingTlsContext(real_context),
        connect_timeout=2.0,
        tls_handshake_timeout=0.15,
        happy_eyeballs_delay=0.05,
        header_timeout=3,
    ))
    real_getaddrinfo = socket.getaddrinfo
    real_socket = socket.socket
    created_v6: list[_FakeTlsSocketPair] = []

    def stall_handshake(_sock):
        raise ssl.SSLWantReadError()

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def fake_socket(family, socktype, proto=0, fileno=None):
        if fileno is None and family == socket.AF_INET6:
            sock = _FakeTlsSocketPair(family, stall_handshake)
            created_v6.append(sock)
            return sock
        return real_socket(family, socktype, proto, fileno=fileno)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    monkeypatch.setattr(socket, 'socket', fake_socket)
    started = time.monotonic()
    status, headers, data = post(broker, broker.issue_token('player', SESSION))
    elapsed = time.monotonic() - started
    assert status == 200 and b'[DONE]' in data
    assert elapsed < 1.2
    assert len(created_v6) == 1 and created_v6[0].closed and created_v6[0].handshake_calls >= 1
    assert not broker._active_upstreams
    assert len(upstream.seen) == 1
    assert ledger.rate_breaker_status('router:player:default')['failures'] == 0
    fallback_events = [event for event in broker.events if event['event'] == 'tls-fallback']
    assert len(fallback_events) == 1
    assert fallback_events[0]['failed_family'] == 'ipv6'
    assert fallback_events[0]['error'] == 'TimeoutError'
    succeeded_events = [event for event in broker.events if event['event'] == 'tls-fallback-succeeded']
    assert len(succeeded_events) == 1
    assert succeeded_events[0]['family'] == 'ipv4'
    assert succeeded_events[0]['hold_id'] == fallback_events[0]['hold_id']
    assert succeeded_events[0]['request_id'] == fallback_events[0]['request_id']
    assert succeeded_events[0]['tls_fallbacks'][0]['family'] == 'ipv6'
    row, = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('settled', '0.0001')
    diagnostic = json.loads(row['diagnostic_json'])
    assert diagnostic['family'] == 'ipv4'
    assert len(diagnostic['tls_fallbacks']) == 1
    assert diagnostic['tls_fallbacks'][0]['family'] == 'ipv6'
    assert diagnostic['tls_fallbacks'][0]['phase'] == 'tls'
    assert diagnostic['tls_fallbacks'][0]['error'] == 'TimeoutError'


def test_tls_socket_error_falls_back_even_when_ipv4_lost_tcp_race(stack, monkeypatch, tls_material):
    upstream = Upstream(tls=tls_material, cost=Decimal('0.0001'))
    real_context = ssl.create_default_context(cafile=str(tls_material[0]))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(
        ssl_context=_DelegatingTlsContext(real_context),
        connect_timeout=2.0,
        tls_handshake_timeout=0.3,
        happy_eyeballs_delay=0.0,
        header_timeout=3,
    ))
    real_getaddrinfo = socket.getaddrinfo
    real_socket = socket.socket
    created_v6: list[_FakeTlsSocketPair] = []
    v4_dials = 0
    first_v6_tcp = threading.Event()

    class _DelayedV6Socket(_FakeTlsSocketPair):
        def connect_ex(self, _sockaddr):
            import errno
            first_v6_tcp.set()
            return errno.EINPROGRESS

    class _PendingV4Socket:
        def __init__(self):
            import os
            self._r, self._w = os.pipe()
            self._closed = False

        def setblocking(self, _flag):
            pass

        def connect_ex(self, _sockaddr):
            import errno
            return errno.EINPROGRESS

        def fileno(self):
            return -1 if self._closed else self._w

        def getsockopt(self, _level, _optname):
            return 0

        def close(self):
            import os
            if not self._closed:
                self._closed = True
                os.close(self._r)
                os.close(self._w)

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def reset_handshake(_sock):
        raise ConnectionResetError('simulated IPv6 TLS reset')

    def fake_socket(family, socktype, proto=0, fileno=None):
        nonlocal v4_dials
        if fileno is None and family == socket.AF_INET6:
            sock = _DelayedV6Socket(family, reset_handshake)
            created_v6.append(sock)
            return sock
        if fileno is None and family == socket.AF_INET:
            v4_dials += 1
            if v4_dials == 1:
                return _PendingV4Socket()
        return real_socket(family, socktype, proto, fileno=fileno)

    import select as select_mod
    real_select = select_mod.select
    forced_race = False

    def fake_select(rlist, wlist, xlist, timeout=None):
        nonlocal forced_race
        if not forced_race and len(wlist) == 2:
            forced_race = True
            return [], [wlist[0]], []
        return real_select(rlist, wlist, xlist, timeout)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    monkeypatch.setattr(select_mod, 'select', fake_select)
    cap = broker.issue_token('player', SESSION)
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=15)
    connection.connect()
    try:
        monkeypatch.setattr(socket, 'socket', fake_socket)
        connection.request('POST', cap['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH,
                           body=json.dumps(request_body()).encode(),
                           headers={'x-enactive-request-id': f'req-{time.monotonic_ns()}',
                                    'x-enactive-actor-id': 'actor-1'})
        response = connection.getresponse()
        data = response.read()
        status = response.status
    finally:
        connection.close()
    assert status == 200 and b'[DONE]' in data
    assert first_v6_tcp.is_set() and forced_race and v4_dials == 2
    assert len(created_v6) == 1 and created_v6[0].closed
    assert not broker._active_upstreams
    assert ledger.rate_breaker_status('router:player:default')['failures'] == 0
    diagnostic = json.loads(holds(ledger)[0]['diagnostic_json'])
    assert diagnostic['family'] == 'ipv4'
    assert diagnostic['tls_fallbacks'][0]['error'] == 'ConnectionResetError'


def test_tls_fallback_prioritizes_untried_family_ahead_of_failed_family():
    from tools.spend_broker import _Attempt
    attempt = _Attempt('a', 'h', False)
    v6_a = (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', 443, 0, 0))
    v6_b = (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::2', 443, 0, 0))
    v4_a = (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', 443))
    attempt._candidates = [v6_a, v6_b, v4_a]
    attempt._failed_candidates = {(v6_a[0], v6_a[4])}
    assert SpendBroker._remaining_candidates(attempt, {'ipv6'}) == [v4_a, v6_b]


def test_pause_during_tls_fallback_cancels_immediately_with_zero_leaked_sockets(
        stack, monkeypatch, tls_material):
    upstream = Upstream(tls=tls_material, cost=Decimal('0.0001'))
    real_context = ssl.create_default_context(cafile=str(tls_material[0]))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(
        ssl_context=_DelegatingTlsContext(real_context),
        connect_timeout=3.0,
        tls_handshake_timeout=0.15,
        happy_eyeballs_delay=0.05,
        header_timeout=3,
    ))
    real_getaddrinfo = socket.getaddrinfo
    real_socket = socket.socket
    created_v6: list[_FakeTlsSocketPair] = []
    handshake_count = 0

    def revoke_on_fallback():
        nonlocal handshake_count
        handshake_count += 1
        if handshake_count == 2:
            broker.revoke_all()

    broker._during_tls_handshake_hook = revoke_on_fallback

    def stall_handshake(_sock):
        raise ssl.SSLWantReadError()

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def fake_socket(family, socktype, proto=0, fileno=None):
        if fileno is None and family == socket.AF_INET6:
            sock = _FakeTlsSocketPair(family, stall_handshake)
            created_v6.append(sock)
            return sock
        return real_socket(family, socktype, proto, fileno=fileno)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    monkeypatch.setattr(socket, 'socket', fake_socket)
    status, headers, data = post(broker, broker.issue_token('player', SESSION))
    assert status == 402 and refusal_code(headers, data) == 'broker-revoked'
    assert headers[DISPATCHED_HEADER.lower()] == '0'
    assert handshake_count == 2
    assert len(created_v6) == 1 and created_v6[0].closed
    assert not broker._active_upstreams
    assert upstream.seen == []
    row, = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('released', '0')
    assert json.loads(row['diagnostic_json'])['release'] == 'revoked-before-dispatch'


def test_both_ipv6_and_ipv4_tls_stalls_return_504_and_release_hold_at_zero(stack, monkeypatch, tls_material):
    upstream = Upstream(tls=tls_material, cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(
        ssl_context=_DelegatingTlsContext(ssl.create_default_context(cafile=str(tls_material[0]))),
        connect_timeout=0.4,
        tls_handshake_timeout=0.15,
        happy_eyeballs_delay=0.05,
        header_timeout=3,
    ))
    real_getaddrinfo = socket.getaddrinfo
    real_socket = socket.socket
    created: list[_FakeTlsSocketPair] = []

    def stall_handshake(_sock):
        raise ssl.SSLWantReadError()

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def fake_socket(family, socktype, proto=0, fileno=None):
        if fileno is None and family in (socket.AF_INET6, socket.AF_INET):
            sock = _FakeTlsSocketPair(family, stall_handshake)
            created.append(sock)
            return sock
        return real_socket(family, socktype, proto, fileno=fileno)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    cap = broker.issue_token('player', SESSION)
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=15)
    connection.connect()
    try:
        monkeypatch.setattr(socket, 'socket', fake_socket)
        connection.request('POST', cap['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH,
                           body=json.dumps(request_body()).encode(),
                           headers={'x-enactive-request-id': f'req-{time.monotonic_ns()}',
                                    'x-enactive-actor-id': 'actor-1'})
        response = connection.getresponse()
        data = response.read()
        status, headers = response.status, {k.lower(): v for k, v in response.getheaders()}
    finally:
        connection.close()
    assert status == 504 and refusal_code(headers, data) == 'upstream-stall'
    assert headers[DISPATCHED_HEADER.lower()] == '0'
    assert [s.family for s in created] == [socket.AF_INET6, socket.AF_INET]
    assert all(s.closed for s in created)
    assert not broker._active_upstreams
    assert upstream.seen == []
    assert ledger.rate_breaker_status('router:player:default')['failures'] == 1
    row, = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('released', '0')
    diagnostic = json.loads(row['diagnostic_json'])
    assert diagnostic['release'] == 'deadline-before-dispatch'
    assert (diagnostic['phase'], diagnostic['family']) == ('tls', 'ipv4')
    assert len(diagnostic['tls_fallbacks']) == 1 and diagnostic['tls_fallbacks'][0]['family'] == 'ipv6'


def test_cert_verification_error_does_not_fall_back_across_families(stack, monkeypatch, tls_material):
    upstream = Upstream(tls=tls_material, cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(
        ssl_context=_DelegatingTlsContext(ssl.create_default_context(cafile=str(tls_material[0]))),
        connect_timeout=2.0,
        tls_handshake_timeout=0.3,
        happy_eyeballs_delay=0.05,
    ))
    real_getaddrinfo = socket.getaddrinfo
    real_socket = socket.socket
    created_v6: list[_FakeTlsSocketPair] = []
    v4_dials = 0

    def bad_cert(_sock):
        raise ssl.SSLCertVerificationError('certificate verify failed')

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def fake_socket(family, socktype, proto=0, fileno=None):
        nonlocal v4_dials
        if fileno is None and family == socket.AF_INET6:
            sock = _FakeTlsSocketPair(family, bad_cert)
            created_v6.append(sock)
            return sock
        if fileno is None and family == socket.AF_INET:
            v4_dials += 1
        return real_socket(family, socktype, proto, fileno=fileno)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    cap = broker.issue_token('player', SESSION)
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=15)
    connection.connect()
    try:
        monkeypatch.setattr(socket, 'socket', fake_socket)
        connection.request('POST', cap['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH,
                           body=json.dumps(request_body()).encode(),
                           headers={'x-enactive-request-id': f'req-{time.monotonic_ns()}',
                                    'x-enactive-actor-id': 'actor-1'})
        response = connection.getresponse()
        data = response.read()
        status, headers = response.status, {k.lower(): v for k, v in response.getheaders()}
    finally:
        connection.close()
    assert status == 502 and refusal_code(headers, data) == 'upstream-failed'
    assert headers[DISPATCHED_HEADER.lower()] == '0'
    assert v4_dials == 0
    assert len(created_v6) == 1 and created_v6[0].closed
    assert not broker._active_upstreams
    row, = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('released', '0')
    assert 'tls_fallbacks' not in json.loads(row['diagnostic_json'])


def test_provider_route_rejects_nonpositive_tls_handshake_timeout():
    with pytest.raises(ValueError, match='tls_handshake_timeout must be positive'):
        ProviderRoute('r', OPENROUTER, 'https://127.0.0.1:443', REAL_KEY, {MODEL: PRICE},
                      tls_handshake_timeout=0.0)
    with pytest.raises(ValueError, match='tls_handshake_timeout must be positive'):
        ProviderRoute('r', OPENROUTER, 'https://127.0.0.1:443', REAL_KEY, {MODEL: PRICE},
                      tls_handshake_timeout=float('nan'))


def test_mixed_ipv6_tls_timeout_and_ipv4_tcp_refusal_reports_both_accurately(stack, monkeypatch, tls_material):
    import errno
    upstream = Upstream(tls=tls_material, cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(
        ssl_context=_DelegatingTlsContext(ssl.create_default_context(cafile=str(tls_material[0]))),
        connect_timeout=1.0,
        tls_handshake_timeout=0.15,
        happy_eyeballs_delay=0.05,
    ))
    real_getaddrinfo = socket.getaddrinfo
    real_socket = socket.socket

    class _RefusedV4Socket:
        def setblocking(self, _flag):
            pass

        def connect_ex(self, _sockaddr):
            return errno.ECONNREFUSED

        def close(self):
            pass

    def stall_handshake(_sock):
        raise ssl.SSLWantReadError()

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def fake_socket(family, socktype, proto=0, fileno=None):
        if fileno is None and family == socket.AF_INET6:
            return _FakeTlsSocketPair(family, stall_handshake)
        if fileno is None and family == socket.AF_INET:
            return _RefusedV4Socket()
        return real_socket(family, socktype, proto, fileno=fileno)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    cap = broker.issue_token('player', SESSION)
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=15)
    connection.connect()
    try:
        monkeypatch.setattr(socket, 'socket', fake_socket)
        connection.request('POST', cap['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH,
                           body=json.dumps(request_body()).encode(),
                           headers={'x-enactive-request-id': f'req-{time.monotonic_ns()}',
                                    'x-enactive-actor-id': 'actor-1'})
        response = connection.getresponse()
        data = response.read()
        status, headers = response.status, {k.lower(): v for k, v in response.getheaders()}
    finally:
        connection.close()
    assert status == 504 and refusal_code(headers, data) == 'upstream-stall'
    assert headers[DISPATCHED_HEADER.lower()] == '0'
    assert not broker._active_upstreams
    assert ledger.rate_breaker_status('router:player:default')['failures'] == 1
    diagnostic = json.loads(holds(ledger)[0]['diagnostic_json'])
    assert diagnostic['release'] == 'deadline-before-dispatch'
    assert (diagnostic['phase'], diagnostic['family']) == ('tls', 'ipv6')
    assert diagnostic['tls_fallbacks'][0]['family'] == 'ipv6'
    assert diagnostic['terminal_error'] == dict(phase='tcp', family='ipv4', error='ConnectionRefusedError')


@pytest.mark.parametrize('mode', ['revoke', 'client-eof', 'background-close', 'cert-client-eof'])
def test_cancel_or_closing_at_fallback_boundaries_never_charges_breaker(stack, monkeypatch, tls_material, mode):
    import errno
    upstream = Upstream(tls=tls_material, cost=Decimal('0.0001'))
    lane = 'curator' if mode == 'background-close' else 'player'
    breaker_key = f'router:{lane}:default'
    ledger, broker, _ = stack(upstream, route_kwargs=dict(
        ssl_context=_DelegatingTlsContext(ssl.create_default_context(cafile=str(tls_material[0]))),
        connect_timeout=1.0,
        tls_handshake_timeout=0.15,
        happy_eyeballs_delay=0.05,
    ))
    real_getaddrinfo = socket.getaddrinfo
    real_socket = socket.socket
    client_sock_ref = []
    server_conn_ref = []
    trigger_done = threading.Event()
    original_serve = broker.serve_request

    def capture_server_conn(handler):
        server_conn_ref.append(handler.connection)
        return original_serve(handler)

    monkeypatch.setattr(broker, 'serve_request', capture_server_conn)

    def wait_for_server_eof():
        import select as select_mod
        assert server_conn_ref
        conn = server_conn_ref[0]
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline:
            ready, _, _ = select_mod.select([conn], [], [], max(0.0, deadline - time.monotonic()))
            if ready and conn.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT) == b'':
                return
        raise AssertionError('broker server socket did not observe client EOF before timeout')

    def fire_boundary():
        if trigger_done.is_set():
            return
        trigger_done.set()
        if mode == 'revoke':
            broker.revoke_all()
        elif mode in ('client-eof', 'cert-client-eof'):
            client_sock_ref[0].shutdown(socket.SHUT_WR)
            wait_for_server_eof()
        elif mode == 'background-close':
            broker.close_background_admission()

    class _RefusedOnTriggerV4:
        def __init__(self):
            import os
            self._r, self._w = os.pipe()
            self._closed = False

        def setblocking(self, _flag):
            pass

        def connect_ex(self, _sockaddr):
            return errno.EINPROGRESS

        def fileno(self):
            return -1 if self._closed else self._w

        def getsockopt(self, _level, _optname):
            fire_boundary()
            return errno.ECONNREFUSED

        def close(self):
            import os
            if not self._closed:
                self._closed = True
                os.close(self._r)
                os.close(self._w)

    def v6_handshake(_sock):
        if mode == 'cert-client-eof':
            fire_boundary()
            raise ssl.SSLCertVerificationError('certificate verify failed')
        raise ssl.SSLWantReadError()

    def v4_handshake(_sock):
        fire_boundary()
        raise ConnectionResetError('reset while background closing')

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def fake_socket(family, socktype, proto=0, fileno=None):
        if fileno is None and family == socket.AF_INET6:
            return _FakeTlsSocketPair(family, v6_handshake)
        if fileno is None and family == socket.AF_INET:
            if mode in ('revoke', 'client-eof'):
                return _RefusedOnTriggerV4()
            return _FakeTlsSocketPair(family, v4_handshake)
        return real_socket(family, socktype, proto, fileno=fileno)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    cap = broker.issue_token(lane, SESSION)
    sock = socket.create_connection(('127.0.0.1', broker.port), timeout=10)
    client_sock_ref.append(sock)
    try:
        monkeypatch.setattr(socket, 'socket', fake_socket)
        data = json.dumps(request_body()).encode()
        head = {'content-length': str(len(data)), 'x-enactive-request-id': 'req-raw', 'x-enactive-actor-id': 'actor-raw'}
        path = cap['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH
        sock.sendall((f'POST {path} HTTP/1.1\r\nHost: x\r\n' + ''.join(f'{k}: {v}\r\n' for k, v in head.items())
                      + '\r\n').encode() + data)
        if mode in ('client-eof', 'cert-client-eof'):
            assert trigger_done.wait(2)
            row = wait_for(lambda: next((r for r in holds(ledger) if r['state'] == 'released'), None))
            assert json.loads(row['diagnostic_json'])['release'] == 'client-closed-before-dispatch'
        else:
            with http.client.HTTPResponse(sock) as response:
                response.begin()
                data = response.read()
                headers = {k.lower(): v for k, v in response.getheaders()}
                expected = 'broker-revoked' if mode == 'revoke' else 'broker-closing'
                assert response.status == 402 and refusal_code(headers, data) == expected
                assert headers[DISPATCHED_HEADER.lower()] == '0'
    finally:
        sock.close()
    wait_for(lambda: ledger.status()['active_holds'] == '0')
    assert not broker._active_upstreams
    assert ledger.rate_breaker_status(breaker_key)['failures'] == 0
    row, = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('released', '0')


@pytest.mark.parametrize('boundary', ['first-dial-poll-error', 'tls-poll-error', 'post-tls-deadline'])
def test_background_close_before_dispatch_never_charges_breaker(stack, monkeypatch, tls_material, boundary):
    import select as select_mod
    from tools.spend_broker import _Io
    upstream = Upstream(tls=tls_material, cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(
        ssl_context=ssl.create_default_context(cafile=str(tls_material[0])),
        connect_timeout=1.0,
        tls_handshake_timeout=0.3,
    ))
    real_select = select_mod.select
    original_tls = broker._tls
    original_check = _Io.check
    tls_done = False

    if boundary == 'first-dial-poll-error':
        def close_and_fail_select(rlist, wlist, xlist, timeout=None):
            if wlist:
                broker.close_background_admission()
                raise OSError('simulated TCP poll error')
            return real_select(rlist, wlist, xlist, timeout)

        monkeypatch.setattr(select_mod, 'select', close_and_fail_select)
    elif boundary == 'tls-poll-error':
        class _WantReadWrapper:
            def __init__(self, raw):
                self._raw = raw

            def fileno(self):
                return self._raw.fileno()

            def do_handshake(self):
                raise ssl.SSLWantReadError()

            def close(self):
                self._raw.close()

        class _WantReadContext:
            def wrap_socket(self, raw, **_kwargs):
                return _WantReadWrapper(raw)

        broker.routes['router'] = ProviderRoute(
            'router', OPENROUTER, upstream.origin, REAL_KEY, {MODEL: PRICE},
            ssl_context=_WantReadContext(), connect_timeout=1.0, tls_handshake_timeout=0.3,
        )
        tls_started = False

        def mark_tls_started():
            nonlocal tls_started
            tls_started = True

        broker._during_tls_handshake_hook = mark_tls_started

        def close_and_fail_tls_select(rlist, wlist, xlist, timeout=None):
            if tls_started and not wlist and len(rlist) == 3:
                broker.close_background_admission()
                raise ValueError('simulated TLS poll error')
            return real_select(rlist, wlist, xlist, timeout)

        monkeypatch.setattr(select_mod, 'select', close_and_fail_tls_select)
    else:
        def mark_tls_done(handle, route, io_):
            nonlocal tls_done
            original_tls(handle, route, io_)
            tls_done = True

        def close_and_expire_post_tls(self):
            if tls_done:
                broker.close_background_admission()
                raise TimeoutError('post-TLS deadline')
            return original_check(self)

        monkeypatch.setattr(broker, '_tls', mark_tls_done)
        monkeypatch.setattr(_Io, 'check', close_and_expire_post_tls)

    status, headers, data = post(broker, broker.issue_token('curator', SESSION))
    assert status == 402 and refusal_code(headers, data) == 'broker-closing'
    assert headers[DISPATCHED_HEADER.lower()] == '0'
    assert not broker._active_upstreams
    assert ledger.rate_breaker_status('router:curator:default')['failures'] == 0
    row, = holds(ledger)
    assert (row['state'], row['settled_usd']) == ('released', '0')


def test_initial_ipv4_refusal_is_preserved_on_pending_ipv6_tcp_deadline(stack, monkeypatch, tls_material):
    import errno
    upstream = Upstream(tls=tls_material, cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(
        ssl_context=_DelegatingTlsContext(ssl.create_default_context(cafile=str(tls_material[0]))),
        connect_timeout=0.25,
        tls_handshake_timeout=0.12,
        happy_eyeballs_delay=0.05,
    ))
    real_getaddrinfo = socket.getaddrinfo
    real_socket = socket.socket

    class _RefusedV4Socket:
        def setblocking(self, _flag):
            pass

        def connect_ex(self, _sockaddr):
            return errno.ECONNREFUSED

        def close(self):
            pass

    class _StalledTcpV6Socket:
        def __init__(self):
            import os
            self._r, self._w = os.pipe()
            os.set_blocking(self._w, False)
            try:
                while True:
                    os.write(self._w, b'x' * 4096)
            except BlockingIOError:
                pass
            self._closed = False

        def setblocking(self, _flag):
            pass

        def connect_ex(self, _sockaddr):
            return errno.EINPROGRESS

        def fileno(self):
            return -1 if self._closed else self._w

        def close(self):
            import os
            if not self._closed:
                self._closed = True
                os.close(self._r)
                os.close(self._w)

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def fake_socket(family, socktype, proto=0, fileno=None):
        if fileno is None and family == socket.AF_INET:
            return _RefusedV4Socket()
        if fileno is None and family == socket.AF_INET6:
            return _StalledTcpV6Socket()
        return real_socket(family, socktype, proto, fileno=fileno)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    cap = broker.issue_token('player', SESSION)
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=15)
    connection.connect()
    try:
        monkeypatch.setattr(socket, 'socket', fake_socket)
        connection.request('POST', cap['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH,
                           body=json.dumps(request_body()).encode(),
                           headers={'x-enactive-request-id': f'req-{time.monotonic_ns()}',
                                    'x-enactive-actor-id': 'actor-1'})
        response = connection.getresponse()
        data = response.read()
        status, headers = response.status, {k.lower(): v for k, v in response.getheaders()}
    finally:
        connection.close()
    assert status == 504 and refusal_code(headers, data) == 'upstream-stall'
    assert not broker._active_upstreams
    diagnostic = json.loads(holds(ledger)[0]['diagnostic_json'])
    assert (diagnostic['phase'], diagnostic['family']) == ('tcp', 'ipv6')
    assert diagnostic['terminal_error'] == dict(phase='tcp', family='ipv4', error='ConnectionRefusedError')


def test_async_ipv6_etimedout_and_request_deadline_preserve_earlier_ipv4_refusal(stack, monkeypatch, tls_material):
    import errno
    upstream = Upstream(tls=tls_material, cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(
        ssl_context=_DelegatingTlsContext(ssl.create_default_context(cafile=str(tls_material[0]))),
        connect_timeout=5.0,
        absolute_timeout=0.3,
        tls_handshake_timeout=0.12,
        happy_eyeballs_delay=0.05,
    ))
    real_getaddrinfo = socket.getaddrinfo
    real_socket = socket.socket
    v6_calls = 0

    class _RefusedV4Socket:
        def setblocking(self, _flag):
            pass

        def connect_ex(self, _sockaddr):
            return errno.ECONNREFUSED

        def close(self):
            pass

    class _TimedOutV6Socket:
        def __init__(self, err_code):
            import os
            self._r, self._w = os.pipe()
            self._err_code = err_code
            self._closed = False

        def setblocking(self, _flag):
            pass

        def connect_ex(self, _sockaddr):
            return errno.EINPROGRESS

        def fileno(self):
            return -1 if self._closed else self._w

        def getsockopt(self, _level, _optname):
            return self._err_code

        def close(self):
            import os
            if not self._closed:
                self._closed = True
                os.close(self._r)
                os.close(self._w)

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def fake_socket(family, socktype, proto=0, fileno=None):
        nonlocal v6_calls
        if fileno is None and family == socket.AF_INET:
            return _RefusedV4Socket()
        if fileno is None and family == socket.AF_INET6:
            v6_calls += 1
            return _TimedOutV6Socket(errno.ETIMEDOUT)
        return real_socket(family, socktype, proto, fileno=fileno)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    cap = broker.issue_token('player', SESSION)
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=15)
    connection.connect()
    try:
        monkeypatch.setattr(socket, 'socket', fake_socket)
        connection.request('POST', cap['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH,
                           body=json.dumps(request_body()).encode(),
                           headers={'x-enactive-request-id': f'req-{time.monotonic_ns()}',
                                    'x-enactive-actor-id': 'actor-1'})
        response = connection.getresponse()
        data = response.read()
        status, headers = response.status, {k.lower(): v for k, v in response.getheaders()}
    finally:
        connection.close()
    assert status == 504 and refusal_code(headers, data) == 'upstream-stall'
    assert not broker._active_upstreams
    diagnostic = json.loads(holds(ledger)[0]['diagnostic_json'])
    assert (diagnostic['phase'], diagnostic['family']) == ('tcp', 'ipv6')
    assert diagnostic['terminal_error'] == dict(phase='tcp', family='ipv4', error='ConnectionRefusedError')


def test_request_deadline_and_pre_tls_expiry_preserve_earlier_ipv4_refusal(stack, monkeypatch, tls_material):
    import errno
    upstream = Upstream(tls=tls_material, cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(
        ssl_context=_DelegatingTlsContext(ssl.create_default_context(cafile=str(tls_material[0]))),
        connect_timeout=5.0,
        absolute_timeout=0.25,
        tls_handshake_timeout=0.12,
        happy_eyeballs_delay=0.05,
    ))
    real_getaddrinfo = socket.getaddrinfo
    real_socket = socket.socket

    class _RefusedV4Socket:
        def setblocking(self, _flag):
            pass

        def connect_ex(self, _sockaddr):
            return errno.ECONNREFUSED

        def close(self):
            pass

    class _StalledTcpV6Socket:
        def __init__(self):
            import os
            self._r, self._w = os.pipe()
            os.set_blocking(self._w, False)
            try:
                while True:
                    os.write(self._w, b'x' * 4096)
            except BlockingIOError:
                pass
            self._closed = False

        def setblocking(self, _flag):
            pass

        def connect_ex(self, _sockaddr):
            return errno.EINPROGRESS

        def fileno(self):
            return -1 if self._closed else self._w

        def close(self):
            import os
            if not self._closed:
                self._closed = True
                os.close(self._r)
                os.close(self._w)

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def fake_socket(family, socktype, proto=0, fileno=None):
        if fileno is None and family == socket.AF_INET:
            return _RefusedV4Socket()
        if fileno is None and family == socket.AF_INET6:
            return _StalledTcpV6Socket()
        return real_socket(family, socktype, proto, fileno=fileno)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    cap = broker.issue_token('player', SESSION)
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=15)
    connection.connect()
    try:
        monkeypatch.setattr(socket, 'socket', fake_socket)
        connection.request('POST', cap['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH,
                           body=json.dumps(request_body()).encode(),
                           headers={'x-enactive-request-id': f'req-{time.monotonic_ns()}',
                                    'x-enactive-actor-id': 'actor-1'})
        response = connection.getresponse()
        data = response.read()
        status, headers = response.status, {k.lower(): v for k, v in response.getheaders()}
    finally:
        connection.close()
    assert status == 504 and refusal_code(headers, data) == 'upstream-stall'
    assert not broker._active_upstreams
    diagnostic = json.loads(holds(ledger)[0]['diagnostic_json'])
    assert (diagnostic['phase'], diagnostic['family']) == ('tcp', 'ipv6')
    assert diagnostic['terminal_error'] == dict(phase='tcp', family='ipv4', error='ConnectionRefusedError')


def test_mixed_multi_address_refusal_keeps_actual_failed_family_even_on_deadline(stack, monkeypatch, tls_material):
    import errno
    upstream = Upstream(tls=tls_material, cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(
        ssl_context=_DelegatingTlsContext(ssl.create_default_context(cafile=str(tls_material[0]))),
        connect_timeout=0.35,
        tls_handshake_timeout=0.12,
        happy_eyeballs_delay=0.05,
    ))
    real_getaddrinfo = socket.getaddrinfo
    real_socket = socket.socket
    v6_count = 0

    class _RefusedV4Socket:
        def setblocking(self, _flag):
            pass

        def connect_ex(self, _sockaddr):
            return errno.ECONNREFUSED

        def close(self):
            pass

    class _StalledTcpV6Socket:
        def __init__(self):
            import os
            self._r, self._w = os.pipe()
            os.set_blocking(self._w, False)
            try:
                while True:
                    os.write(self._w, b'x' * 4096)
            except BlockingIOError:
                pass
            self._closed = False

        def setblocking(self, _flag):
            pass

        def connect_ex(self, _sockaddr):
            return errno.EINPROGRESS

        def fileno(self):
            return -1 if self._closed else self._w

        def close(self):
            import os
            if not self._closed:
                self._closed = True
                os.close(self._r)
                os.close(self._w)

    def stall_handshake(_sock):
        raise ssl.SSLWantReadError()

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::2', port, 0, 0)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def fake_socket(family, socktype, proto=0, fileno=None):
        nonlocal v6_count
        if fileno is None and family == socket.AF_INET6:
            v6_count += 1
            if v6_count == 1:
                return _FakeTlsSocketPair(family, stall_handshake)
            return _StalledTcpV6Socket()
        if fileno is None and family == socket.AF_INET:
            return _RefusedV4Socket()
        return real_socket(family, socktype, proto, fileno=fileno)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    cap = broker.issue_token('player', SESSION)
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=15)
    connection.connect()
    try:
        monkeypatch.setattr(socket, 'socket', fake_socket)
        connection.request('POST', cap['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH,
                           body=json.dumps(request_body()).encode(),
                           headers={'x-enactive-request-id': f'req-{time.monotonic_ns()}',
                                    'x-enactive-actor-id': 'actor-1'})
        response = connection.getresponse()
        data = response.read()
        status, headers = response.status, {k.lower(): v for k, v in response.getheaders()}
    finally:
        connection.close()
    assert status == 504 and refusal_code(headers, data) == 'upstream-stall'
    assert not broker._active_upstreams
    assert ledger.rate_breaker_status('router:player:default')['failures'] == 1
    diagnostic = json.loads(holds(ledger)[0]['diagnostic_json'])
    assert (diagnostic['phase'], diagnostic['family']) == ('tls', 'ipv6')
    assert diagnostic['terminal_error'] == dict(phase='tcp', family='ipv4', error='ConnectionRefusedError')


def test_pre_tls_expiry_after_tcp_win_and_tls_timeout_after_ipv4_refusal_preserve_refusal(
        stack, monkeypatch, tls_material):
    import errno
    upstream = Upstream(tls=tls_material, cost=Decimal('0.0001'))
    ledger, broker, _ = stack(upstream, route_kwargs=dict(
        ssl_context=_DelegatingTlsContext(ssl.create_default_context(cafile=str(tls_material[0]))),
        connect_timeout=0.35,
        tls_handshake_timeout=0.15,
        happy_eyeballs_delay=0.05,
    ))
    real_getaddrinfo = socket.getaddrinfo
    real_socket = socket.socket
    original_connect = broker._connect
    real_monotonic = time.monotonic
    offset = 0.0

    class _RefusedV4Socket:
        def setblocking(self, _flag):
            pass

        def connect_ex(self, _sockaddr):
            return errno.ECONNREFUSED

        def close(self):
            pass

    def stall_handshake(_sock):
        raise ssl.SSLWantReadError()

    def fake_getaddrinfo(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def fake_socket(family, socktype, proto=0, fileno=None):
        if fileno is None and family == socket.AF_INET:
            return _RefusedV4Socket()
        if fileno is None and family == socket.AF_INET6:
            return _FakeTlsSocketPair(family, stall_handshake)
        return real_socket(family, socktype, proto, fileno=fileno)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    # Case 1: IPv4 refused, IPv6 won TCP, then clock expires right before TLS starts (remaining_total <= 0).
    def expire_right_after_tcp_win(handler, job, attempt, deadline):
        nonlocal offset
        handle = original_connect(handler, job, attempt, deadline)
        offset = 1.0
        return handle

    cap = broker.issue_token('player', SESSION)
    connection = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=15)
    connection.connect()
    try:
        monkeypatch.setattr(socket, 'socket', fake_socket)
        monkeypatch.setattr(broker, '_connect', expire_right_after_tcp_win)
        monkeypatch.setattr(time, 'monotonic', lambda: real_monotonic() + offset)
        connection.request('POST', cap['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH,
                           body=json.dumps(request_body()).encode(),
                           headers={'x-enactive-request-id': f'req-{time.monotonic_ns()}',
                                    'x-enactive-actor-id': 'actor-1'})
        response = connection.getresponse()
        data = response.read()
        status, headers = response.status, {k.lower(): v for k, v in response.getheaders()}
    finally:
        connection.close()
    assert status == 504 and refusal_code(headers, data) == 'upstream-stall'
    assert not broker._active_upstreams
    diag1 = json.loads(holds(ledger)[-1]['diagnostic_json'])
    assert (diag1['phase'], diag1['family']) == ('tcp', 'ipv6')
    assert diag1['terminal_error'] == dict(phase='tcp', family='ipv4', error='ConnectionRefusedError')

    # Case 2: IPv4 refused, IPv6 won TCP and then timed out in TLS handshake.
    offset = 0.0
    monkeypatch.setattr(broker, '_connect', original_connect)
    monkeypatch.setattr(socket, 'socket', real_socket)
    connection2 = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=15)
    connection2.connect()
    try:
        monkeypatch.setattr(socket, 'socket', fake_socket)
        connection2.request('POST', cap['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH,
                            body=json.dumps(request_body()).encode(),
                            headers={'x-enactive-request-id': f'req-{time.monotonic_ns()}',
                                     'x-enactive-actor-id': 'actor-1'})
        response2 = connection2.getresponse()
        data2 = response2.read()
        status2, headers2 = response2.status, {k.lower(): v for k, v in response2.getheaders()}
    finally:
        connection2.close()
    assert status2 == 504 and refusal_code(headers2, data2) == 'upstream-stall'
    assert not broker._active_upstreams
    diag2 = json.loads(holds(ledger)[-1]['diagnostic_json'])
    assert (diag2['phase'], diag2['family']) == ('tls', 'ipv6')
    assert diag2['terminal_error'] == dict(phase='tcp', family='ipv4', error='ConnectionRefusedError')

    # Case 3: IPv4_a refused TCP, IPv6 timed out in TLS, and IPv4_b won TCP then reset TLS -> both preserved.
    v4_calls = 0

    def reset_handshake(_sock):
        raise ConnectionResetError('simulated IPv4_b TLS reset')

    def fake_getaddrinfo_3(host, port, *args, **kwargs):
        if port == upstream.server.server_port:
            return [
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.1', port)),
                (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('::1', port, 0, 0)),
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('127.0.0.2', port)),
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    def fake_socket_3(family, socktype, proto=0, fileno=None):
        nonlocal v4_calls
        if fileno is None and family == socket.AF_INET:
            v4_calls += 1
            if v4_calls == 1:
                return _RefusedV4Socket()
            return _FakeTlsSocketPair(family, reset_handshake)
        if fileno is None and family == socket.AF_INET6:
            return _FakeTlsSocketPair(family, stall_handshake)
        return real_socket(family, socktype, proto, fileno=fileno)

    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo_3)
    monkeypatch.setattr(socket, 'socket', real_socket)
    connection3 = http.client.HTTPConnection('127.0.0.1', broker.port, timeout=15)
    connection3.connect()
    try:
        monkeypatch.setattr(socket, 'socket', fake_socket_3)
        connection3.request('POST', cap['base_url'].split(str(broker.port), 1)[1] + ROUTE_PATH,
                            body=json.dumps(request_body()).encode(),
                            headers={'x-enactive-request-id': f'req-{time.monotonic_ns()}',
                                     'x-enactive-actor-id': 'actor-1'})
        response3 = connection3.getresponse()
        data3 = response3.read()
        status3, headers3 = response3.status, {k.lower(): v for k, v in response3.getheaders()}
    finally:
        connection3.close()
    assert status3 == 504 and refusal_code(headers3, data3) == 'upstream-stall'
    assert not broker._active_upstreams
    diag3 = json.loads(holds(ledger)[-1]['diagnostic_json'])
    assert (diag3['phase'], diag3['family']) == ('tls', 'ipv6')
    assert diag3['terminal_error'] == dict(phase='tls', family='ipv4', error='ConnectionResetError')
    assert diag3['last_tcp_error'] == dict(phase='tcp', family='ipv4', error='ConnectionRefusedError')
