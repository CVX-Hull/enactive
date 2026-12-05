"""Offline checks for prefix reservations and atomic spend admission."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from decimal import Decimal
from http.client import HTTPConnection, IncompleteRead
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

import pytest

from harness.curator.proxy import IMAGE_TOKENS, ModelProxy, Price, body_token_bound, canonical_bytes, is_sse_semantic_event
from tools.curator_host.providers import ANTHROPIC, OPENROUTER


MODEL = 'test-model'


def _proxy(tmp_path, *, cap='1', provider=OPENROUTER, price=None):
    return ModelProxy(provider=provider, upstream='http://127.0.0.1:1', key='offline',
                      prices={MODEL: price or Price(Decimal(1), Decimal(1))},
                      cap_usd=Decimal(cap), ledger=tmp_path/'ledger.jsonl')


def _reserve(proxy, request):
    receipt = {}
    amount = proxy._reserve(MODEL, canonical_bytes(request), 100, request, receipt=receipt)
    return amount, receipt.get('reservation_mode')


def _seed(proxy, request, usage=None, actual='0.00004', **outcome):
    reserve, mode = _reserve(proxy, request)
    assert isinstance(reserve, Decimal) and mode == 'full-bound'
    settled = dict(status=200, error=None, accounting_error=None)
    settled.update(outcome)
    proxy._settle(reserve, Decimal(actual), request=request,
                  usage={'prompt_tokens': 40} if usage is None else usage, **settled)


@pytest.fixture
def request_body():
    return dict(model=MODEL, service_tier='default', max_completion_tokens=100,
                provider=dict(only=['example'], order=['example']),
                tools=[dict(type='function', function=dict(name='read', parameters={'type': 'object'}))],
                messages=[dict(role='user', content='several paragraphs ' * 200)])


@pytest.mark.parametrize('change', ['tool', 'tier', 'provider', 'system', 'message', 'evicted', 'malformed', 'output'])
def test_prefix_compares_canonical_messages_and_every_prompt_header(tmp_path, request_body, change):
    proxy = _proxy(tmp_path)
    _seed(proxy, request_body)
    previous, = request_body['messages']
    extended = dict(request_body, messages=[dict(reversed(list(previous.items()))), dict(role='assistant', content='ok')])
    if change == 'tool':
        extended['tools'] = [dict(type='function', function=dict(name='write', parameters={'type': 'object'}))]
    elif change == 'tier':
        extended['service_tier'] = 'flex'
    elif change == 'provider':
        extended['provider'] = {'only': ['alternative']}
    elif change == 'system':
        extended['system'] = 'new instructions'
    elif change == 'message':
        extended['messages'][0]['content'] += ' edited'
    elif change == 'evicted':
        extended['messages'] = extended['messages'][1:]
    elif change == 'malformed':
        extended['messages'] = 'invalid'
    else:
        extended['max_completion_tokens'] = 200

    amount, mode = _reserve(proxy, extended)
    full = proxy.prices[MODEL].reservation(body_token_bound(MODEL, canonical_bytes(extended), extended), 100)
    if change == 'output':
        assert mode == 'prefix-suffix' and amount < full
    else:
        assert mode == 'full-bound' and amount == full


@pytest.mark.parametrize('usage,outcome', [
    ({'prompt_tokens': -1}, {}),
    ({'prompt_tokens': True}, {}),
    ({'completion_tokens': 5}, {}),
    ({'prompt_tokens': 20}, {'status': 400}),
    ({'prompt_tokens': 20}, {'error': 'TimeoutError'}),
    ({'prompt_tokens': 20}, {'accounting_error': 'ValueError'}),
])
def test_unsuccessful_or_unaccounted_prefix_is_never_used(tmp_path, request_body, usage, outcome):
    proxy = _proxy(tmp_path)
    _seed(proxy, request_body, usage, **outcome)
    assert _reserve(proxy, request_body)[1] == 'full-bound'


def test_generic_suffix_counts_image_and_anthropic_cache_tokens(tmp_path):
    proxy = _proxy(tmp_path, provider=ANTHROPIC)
    initial = dict(model=MODEL, max_tokens=100, messages=[dict(role='user', content='x' * 30_000)])
    _seed(proxy, initial, dict(input_tokens=180, cache_creation_input_tokens=200, cache_read_input_tokens=300))
    data = 'A' * 80_000
    suffix = [dict(role='user', content=[dict(type='image', source=dict(type='base64', media_type='image/png', data=data))])]
    amount, mode = _reserve(proxy, dict(initial, messages=initial['messages'] + suffix))
    expected = 680 + len(canonical_bytes(suffix)) - len(data) + IMAGE_TOKENS + 256 + 32
    assert mode == 'prefix-suffix'
    assert amount == proxy.prices[MODEL].reservation(expected, 100)


def test_prefix_reservation_uses_reachable_long_prompt_price_cliff(tmp_path, request_body):
    price = Price(Decimal(1), Decimal(1), long_prompt=(600, Price(Decimal(10), Decimal(20))))
    proxy = _proxy(tmp_path, price=price)
    _seed(proxy, request_body, {'prompt_tokens': 200})
    for content, above_cliff in [('x', False), ('x'*200, True)]:
        suffix = [dict(role='user', content=content)]
        extended = dict(request_body, messages=request_body['messages'] + suffix)
        amount, mode = _reserve(proxy, extended)
        bound = 200 + OPENROUTER.suffix_bound(MODEL, suffix, extended)
        assert (bound >= 600) == above_cliff
        assert mode == 'prefix-suffix' and amount == price.reservation(bound, 100)


def test_concurrent_prefix_reservations_do_not_overspend(tmp_path, request_body):
    proxy = _proxy(tmp_path, cap='0.0042')
    _seed(proxy, request_body, actual='0.00355')
    suffix = [dict(role='user', content='continue')]
    extended = dict(request_body, messages=request_body['messages'] + suffix)
    workers = 8
    ready = threading.Barrier(workers)

    def try_reserve():
        ready.wait(timeout=5)
        return _reserve(proxy, extended)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(lambda _: try_reserve(), range(workers)))
    assert all(mode == 'prefix-suffix' for _, mode in results)
    accepted = [amount for amount, _ in results if isinstance(amount, Decimal)]
    assert len(accepted) == 1
    assert results.count(('spend cap reached', 'prefix-suffix')) == workers - 1
    assert proxy.spent + proxy.reserved <= proxy.cap < proxy.spent + 2 * accepted[0]


def test_zero_prompt_tokens_never_seeds_prefix_baseline(tmp_path):
    proxy = _proxy(tmp_path, cap='10')
    first = dict(model=MODEL, service_tier='default', stream=True, stream_options=dict(include_usage=True),
                 max_completion_tokens=100, messages=[dict(role='user', content='hello')])
    _seed(proxy, first, usage=dict(prompt_tokens=0, completion_tokens=5))
    second = dict(first, messages=[*first['messages'], dict(role='assistant', content='ok')])
    amount, mode = _reserve(proxy, second)
    assert isinstance(amount, Decimal) and mode == 'full-bound'


def sse(value):
    return b'data: ' + canonical_bytes(value) + b'\n\n'


RATE_LIMIT = dict(error=dict(message='capacity temporarily unavailable', code=429,
                             metadata=dict(error_type='rate_limit_exceeded', provider_name='stand-in')))
DONE = b'data: [DONE]\n\n'


@pytest.fixture
def upstream():
    class Upstream(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers['content-length']))
            reply = self.server.reply
            if 'before_reply' in reply:
                reply['before_reply']()
            self.send_response(reply.get('status', 200))
            self.send_header('content-type', reply.get('content_type', 'text/event-stream'))
            if 'encoding' in reply:
                self.send_header('content-encoding', reply['encoding'])
            body = reply.get('body', sse(RATE_LIMIT) + DONE)
            self.send_header('content-length', str(len(body) + reply.get('missing_bytes', 0)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer(('127.0.0.1', 0), Upstream) as server:
        server.reply = {}
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def stream_proxy(tmp_path, upstream, *, provider=OPENROUTER):
    return ModelProxy(provider=provider, upstream=f'http://127.0.0.1:{upstream.server_port}', key='offline',
                      prices={MODEL: Price(Decimal(1), Decimal(1))}, cap_usd=Decimal(1),
                      ledger=tmp_path)


def send(proxy, port, request):
    client = HTTPConnection('127.0.0.1', port, timeout=5)
    try:
        client.request('POST', '/api/v1/chat/completions', body=canonical_bytes(request),
                       headers={'authorization': f'Bearer {proxy.token}'})
        response = client.getresponse()
        try:
            response.read()
        except IncompleteRead:
            pass  # the proxy closes an unfinished downstream response after settlement
    finally:
        client.close()
    return json.loads(proxy.ledger.read_text().splitlines()[-1])


@pytest.mark.parametrize('body', [
    sse(RATE_LIMIT) + DONE,
    b': queued\r\n\r\nevent: error\r\n' + sse(dict(RATE_LIMIT, usage=None)).replace(b'\n', b'\r\n') + DONE,
    b'\xef\xbb\xbfdata: {"error":\ndata: {"code":429,"metadata":{"error_type":"rate_limit_exceeded"}}}\n\n' + DONE,
    sse(dict(error=dict(metadata=dict(error_type='rate_limit_exceeded')))),
])
def test_empty_flex_stream_rate_limit_releases_the_reservation(tmp_path, request_body, upstream, body):
    upstream.reply = dict(body=body, encoding='identity')
    proxy = stream_proxy(tmp_path/'ledger', upstream)
    try:
        row = send(proxy, proxy.start(), dict(request_body, service_tier='flex'))
    finally:
        closed = proxy.close()
    assert row['status'] == 200 and row['usage_missing'] and row['provider_refused']
    assert row['response_error']['error_type'] == 'rate_limit_exceeded'
    assert Decimal(row['reserved']) > 0 and Decimal(row['charged']) == 0 and not row['breach']
    assert closed['settled'] and not closed['revoked'] and Decimal(closed['spent_snapshot_usd']) == 0


@pytest.mark.parametrize('override', [
    pytest.param(dict(content_type='application/json'), id='media-type'),
    pytest.param(dict(encoding='gzip'), id='content-encoding'),
    pytest.param(dict(missing_bytes=4), id='truncated-transport'),
    pytest.param(dict(body=sse(dict(RATE_LIMIT, usage={'prompt_tokens': 0}))), id='accounting-error'),
    pytest.param(dict(body=sse(dict(RATE_LIMIT, usage={'prompt_tokens': 4, 'completion_tokens': 2}))), id='valid-usage'),
    pytest.param(dict(body=sse(dict(RATE_LIMIT, response={'message': {'usage': {}}}))), id='nested-usage'),
    pytest.param(dict(body=sse(dict(RATE_LIMIT, usage={}))), id='empty-usage'),
    pytest.param(dict(body=sse(dict(error=dict(code='429')))), id='untyped-code'),
    pytest.param(dict(body=sse(dict(id='gen-before')) + sse(RATE_LIMIT)), id='preceding-generation-id'),
    pytest.param(dict(body=sse({}) + sse(RATE_LIMIT)), id='preceding-empty-event'),
    pytest.param(dict(body=sse(RATE_LIMIT) + sse({}) + DONE), id='subsequent-event'),
    pytest.param(dict(body=sse(RATE_LIMIT) + DONE + sse(dict(id='gen-after'))), id='event-after-done'),
    pytest.param(dict(body=DONE + sse(RATE_LIMIT)), id='done-before-error'),
    pytest.param(dict(body=canonical_bytes(RATE_LIMIT)), id='json-body-with-sse-type'),
    pytest.param(dict(body=b'data: broken JSON\n\n' + sse(RATE_LIMIT)), id='malformed-event-before-error'),
    pytest.param(dict(body=sse(RATE_LIMIT).rstrip()), id='incomplete-frame'),
    *[pytest.param(dict(body=sse(dict(RATE_LIMIT, **{key: None})) + DONE), id=key)
      for key in ('choices', 'delta', 'content', 'tool_calls', 'applied_service_tier', 'service_tier')],
    pytest.param(dict(tier='default'), id='request-tier'),
])
def test_rate_limit_release_fails_closed_on_any_missing_precondition(tmp_path, request_body, upstream, override):
    upstream.reply = override
    proxy = stream_proxy(tmp_path/'ledger', upstream)
    try:
        row = send(proxy, proxy.start(), dict(request_body, service_tier=override.get('tier', 'flex')))
    finally:
        closed = proxy.close()
    assert not row['provider_refused'] and Decimal(row['charged']) == Decimal(row['reserved']) > 0
    assert closed['settled']
    if row['status'] == 200 and row['usage_missing']:
        assert closed['revoked']


def test_billable_rate_limit_can_still_breach_its_reservation(tmp_path, request_body, upstream):
    upstream.reply = dict(body=sse(dict(RATE_LIMIT, usage={'prompt_tokens': 4, 'completion_tokens': 2, 'cost': 0.7})))
    proxy = stream_proxy(tmp_path/'ledger', upstream)
    try:
        row = send(proxy, proxy.start(), dict(request_body, service_tier='flex'))
    finally:
        closed = proxy.close()
    assert not row['provider_refused'] and row['breach'] and Decimal(row['charged']) == Decimal('0.7')
    assert closed['revoked'] and closed['breaches'] == 1


def test_proxy_rate_limit_release_is_capped_per_session_with_no_admission_counter(tmp_path, request_body, upstream):
    """The retired lifetime 12/admission counter is gone: each fresh session gets its own two releases."""
    request = dict(request_body, service_tier='flex')
    for number in range(7):
        proxy = stream_proxy(tmp_path/f'session-{number}', upstream)
        try:
            port = proxy.start()
            for _ in range(2):
                row = send(proxy, port, request)
                assert row['provider_refused'] and Decimal(row['charged']) == 0 and not proxy.revoked
            row = send(proxy, port, request)
            assert not row['provider_refused'] and Decimal(row['charged']) == Decimal(row['reserved']) > 0
            assert proxy.revoked
        finally:
            assert proxy.close()['settled']


def test_proxy_rate_limit_release_leaves_prior_revocation_latched(tmp_path, request_body, upstream):
    proxy = stream_proxy(tmp_path/'ledger', upstream)
    upstream.reply = dict(before_reply=proxy.revoke)
    try:
        port = proxy.start()
        row = send(proxy, port, dict(request_body, service_tier='flex'))
    finally:
        closed = proxy.close()
    assert row['provider_refused'] and Decimal(row['charged']) == 0
    assert closed['settled'] and closed['revoked'] and not closed['breaches']


def test_sse_accounting_exception_never_releases(tmp_path, request_body, upstream):
    def broken_decoder(_body):
        raise ValueError('cannot account for this response')

    provider = replace(OPENROUTER, response_error=broken_decoder)
    proxy = stream_proxy(tmp_path/'broken', upstream, provider=provider)
    try:
        row = send(proxy, proxy.start(), dict(request_body, service_tier='flex'))
    finally:
        assert proxy.close()['revoked']
    assert row['accounting_error'] == 'ValueError' and not row['provider_refused']
    assert row['charged'] == row['reserved']


@pytest.mark.parametrize('line,semantic', [
    (b'data: {"choices":[]}\n', True), (b'event: error\n', True), (b'data: [DONE]', True),
    (b': OPENROUTER PROCESSING\n', False), (b':\n', False), (b': ping\r\n', False), (b'\n', False), (b'\r\n', False),
    (b'', False), (b'   \n', False),
])
def test_sse_keepalive_and_blank_lines_are_not_semantic_progress(line, semantic):
    assert is_sse_semantic_event(line) is semantic


def test_close_snapshot_money_is_canonical_plain_decimal(tmp_path):
    from harness.money import is_canonical_usd
    proxy = _proxy(tmp_path, cap='1')
    proxy.spent = Decimal('1E-7')
    proxy.reserved = Decimal('2.50')
    closed = proxy.close()
    assert closed['spent_snapshot_usd'] == '0.0000001' and closed['pending_reserved_usd'] == '2.5'
    assert all(is_canonical_usd(closed[key]) for key in ('spent_snapshot_usd', 'pending_reserved_usd'))
