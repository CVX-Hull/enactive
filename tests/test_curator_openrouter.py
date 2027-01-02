"""OpenRouter request validation and settlement through the spend broker."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
from decimal import Decimal
import http.client
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import time

import pytest

from harness.curator.proxy import IMAGE_TOKENS, Price, refusal
from tests.fixtures.openrouter_stand_in import ROUTE, serve, sse as _sse_chunks
from tools.curator_host.providers import ANTHROPIC, OPENROUTER, TERRA, player_provider_spec, reported_cost, reported_cost_usd

from tools.spend_authorization import Ledger
from tools.spend_broker import ProviderRoute, SpendBroker, session_affinity

MODEL = 'vendor/model-a'
PRICES = {MODEL: Price(input=Decimal(2), output=Decimal(10), cache_write=Decimal('2.5'), cache_read=Decimal('0.2'))}


def body(**extra):
    return {**dict(model=MODEL, service_tier='default', stream=True, stream_options=dict(include_usage=True), max_completion_tokens=100,
                   messages=[dict(role='user', content='hi')]), **extra}


def sse(usage):
    return _sse_chunks([dict(id='g', object='chat.completion.chunk', choices=[dict(index=0, delta=dict(content='ok'))]),
                        dict(id='g', object='chat.completion.chunk', choices=[], usage=usage)])


@contextmanager
def openrouter(tmp_path, usage, cap='1', *, truncated=False, status=200, betas=frozenset(), session='test-curator',
               route=None, lane='curator'):
    data = usage if isinstance(usage, bytes) else sse(usage)
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            seen.append(dict(path=self.path, headers=dict(self.headers.items()),
                             body=json.loads(self.rfile.read(int(self.headers['content-length'])))))
            self.send_response(status)
            self.send_header('content-type', 'text/event-stream')
            self.send_header('content-length', str(len(data) + int(truncated)))
            self.end_headers()
            self.wfile.write(data)

    server, origin = serve(Handler)
    ledger = Ledger.create('test-curator', cap, '0', '2099-01-01T00:00:00Z', path=tmp_path/'ledger.sqlite3')
    route = (replace(route, upstream=origin) if route else
             ProviderRoute('router', OPENROUTER, origin, 'real-router-key', PRICES, max_output_tokens=4096, betas=betas))
    broker = SpendBroker(ledger, route)
    port = broker.start()
    token = broker.issue_token(lane, session)['token']
    try:
        yield ledger, port, token, seen
    finally:
        broker.shutdown()
        server.shutdown()
        server.server_close()


def post(port, payload, token, extra=None):
    data = json.dumps(payload).encode()
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
    connection.request('POST', f'/cap/{token}{ROUTE}', body=data, headers={
        'x-enactive-request-id': f'test-{time.monotonic_ns()}', 'content-type': 'application/json',
        'x-session-id': 'host-selected-session', **(extra or {})})
    try:
        with connection.getresponse() as response:
            return response.status, response.read()
    finally:
        connection.close()


REFUSED = {
    'web search plugin': body(plugins=[dict(id='web')]),
    'fallback models': body(models=['other/model']),
    'fallback route': body(route='fallback'),
    'raw prompt': dict(model=MODEL, prompt='hi', max_completion_tokens=10),
    'debug echo': body(debug=dict(echo_upstream_body=True)),
    'remote image': body(messages=[dict(role='user', content=[
        dict(type='image_url', image_url=dict(url='https://example.com/x.png'))])]),
    'remote image as string': body(messages=[dict(role='user', content=[
        dict(type='image_url', image_url='https://example.com/x.png')])]),
    'file part': body(messages=[dict(role='user', content=[dict(type='file', file=dict(file_data='x'))])]),
    'audio part': body(messages=[dict(role='user', content=[dict(type='input_audio', input_audio={})])]),
    'non-function tool': body(tools=[dict(type='web_search')]),
    'routing that sorts by price': body(provider=dict(sort='price')),
    'stored response': body(store=True),
}


@pytest.mark.parametrize('case', sorted(REFUSED))
def test_openrouter_requests_that_could_fetch_route_or_store_are_refused(case):
    assert refusal(OPENROUTER, json.loads(json.dumps(REFUSED[case])))


def test_the_shapes_pi_sends_for_an_openrouter_model_pass():
    allowed = body(
        reasoning=dict(effort='medium'), store=False,
        provider=dict(only=['vendor'], order=['vendor'], allow_fallbacks=False, require_parameters=True),
        tools=[dict(type='function', function=dict(name='read_file', description='d',
                                                   parameters=dict(type='object', properties={})))],
        tool_choice='auto',
        messages=[
            dict(role='system', content='brief'),
            dict(role='user', content=[dict(type='text', text='look', cache_control=dict(type='ephemeral')),
                                       dict(type='image_url', image_url=dict(url='data:image/png;base64,AA=='))]),
            dict(role='assistant', content=None, reasoning_details=[
                dict(type='reasoning.encrypted', data='opaque', id='r1', format='x', index=0),
                dict(type='reasoning.summary', summary='s', index=1)],
                 tool_calls=[dict(id='c1', type='function', function=dict(name='read_file', arguments='{}'))]),
            dict(role='tool', tool_call_id='c1', content='file text')])
    assert refusal(OPENROUTER, allowed) is None


@pytest.mark.parametrize('tier', [None, 'auto', 'priority', 'fast', '', {}, True])
def test_unapproved_service_tiers_are_refused(tier):
    assert refusal(OPENROUTER, body(service_tier=tier)) == 'the service tier must be explicitly requested as default or flex'


def test_omitting_the_tier_cannot_inherit_a_workspace_default():
    request = body()
    del request['service_tier']
    assert refusal(OPENROUTER, request) == 'the service tier must be explicitly requested as default or flex'


def test_an_unpriced_or_online_model_is_refused_before_reaching_openrouter(tmp_path):
    with openrouter(tmp_path, {}) as (ledger, port, token, seen):
        for model in ('vendor/model-a:online', 'other/model'):
            assert post(port, body(model=model), token)[0] == 400
        assert seen == [] and ledger.status(include_holds=True)['holds'] == []


def test_only_a_positive_integer_output_limit_is_forwarded(tmp_path):
    with openrouter(tmp_path, {}) as (ledger, port, token, seen):
        for limit in (None, True, 1.5, '1', 0, -1, 4097):
            status, payload = post(port, body(max_completion_tokens=limit), token)
            assert status == 400 and b'output limit must be between 1 and 4096' in payload
        assert seen == [] and ledger.status(include_holds=True)['holds'] == []


def test_the_reported_cost_settles_and_the_key_stays_with_the_broker(tmp_path):
    usage = dict(prompt_tokens=100, completion_tokens=20, total_tokens=120, cost=0.00042,
                 prompt_tokens_details=dict(cached_tokens=80), completion_tokens_details=dict(reasoning_tokens=5))
    with openrouter(tmp_path, usage, betas=frozenset({'allowed-beta'})) as (ledger, port, token, seen):
        extra = {'anthropic-version': '2026-10-21', 'anthropic-beta': 'allowed-beta,unlisted-beta', 'x-other': 'no'}
        status, payload = post(port, body(), token, extra)
        assert status == 200 and b'[DONE]' in payload
        snapshot = ledger.status()
        assert snapshot['tracked_spend'] == '0.00042' and not snapshot['revoked']
        sent = {k.lower(): v for k, v in seen[0]['headers'].items()}
        affinity = session_affinity('test-curator', 'curator')
        assert sent['authorization'] == 'Bearer real-router-key' and sent['x-session-id'] == affinity
        assert sent['anthropic-version'] == '2026-10-21' and sent['anthropic-beta'] == 'allowed-beta'
        assert 'x-other' not in sent and sent['accept-encoding'] == 'identity'
        assert seen[0]['path'] == ROUTE and seen[0]['body']['service_tier'] == 'default'
        assert 'plugins' not in seen[0]['body']
        assert all(secret not in json.dumps(snapshot) for secret in ('real-router-key', token, affinity))


def test_context_management_is_not_an_openrouter_field():
    assert 'context_management' in refusal(OPENROUTER, body(context_management=dict(edits=[])))


def test_inline_images_reserve_a_bounded_token_count_not_their_encoding(tmp_path):
    from harness.curator.proxy import inline_images
    frame = 'A' * 280_000
    request = body(messages=[dict(role='user', content=[
        dict(type='text', text='look'), dict(type='image_url', image_url=dict(url=f'data:image/png;base64,{frame}')),
        dict(type='image_url', image_url=dict(url=f'data:image/png;base64,{frame}'))])])
    assert list(inline_images(request)) == [f'data:image/png;base64,{frame}'] * 2
    nested = dict(messages=[dict(role='user', content=[dict(type='tool_result', content=[
        dict(type='image', source=dict(type='base64', media_type='image/png', data=frame))])])])
    assert list(inline_images(nested)) == [frame] and list(inline_images(None)) == []
    assert refusal(ANTHROPIC, dict(nested, model='m', max_tokens=1)) is None
    with openrouter(tmp_path, dict(cost=0.0001)) as (ledger, port, token, seen):
        assert post(port, request, token)[0] == 200
        (row,) = ledger.status(include_holds=True)['holds']
        encoded = len(json.dumps(request, separators=(',', ':')).encode())
        expected = ((encoded - sum(map(len, inline_images(request))) + 2 * IMAGE_TOKENS) * Decimal('2.5') + 100 * 10) / Decimal(1_000_000)
        assert Decimal(row['hold_usd']) == expected < Decimal('0.06')
        assert len(seen) == 1


def terra_route(tags):
    cost = dict(input=1, output=5, cacheRead=.05, cacheWrite=1.25)
    routing = dict(only=tags, order=tags, allow_fallbacks=False, require_parameters=True)
    return dict(service_tier='default', endpoint_costs={tag: cost.copy() for tag in tags} if len(tags) > 1 else None,
                model=dict(id=TERRA, provider='openrouter', maxTokens=16384, contextWindow=1048576,
                           cost=cost, compat=dict(openRouterRouting=routing)))


@pytest.mark.parametrize(('name', 'tier'), [('player', 'default'), ('curator', 'flex'), ('curator-default', 'default')])
def test_terra_broker_disables_inherited_search_without_accepting_host_plugins(tmp_path, name, tier):
    from tools.curator_host import live_runner, runtime

    origin = 'http://127.0.0.1:9'
    if name == 'player':
        provider, _, _, routing, price = player_provider_spec(terra_route(['openai', 'azure']))
        route = ProviderRoute(name, provider, origin, 'stand-in', {TERRA: price}, routing=routing)
    else:
        config = dict(prices=runtime.DEFAULT_PRICES, upstream=origin, arm='terra',
                      service_tier='flex', flex_escalation={}, host=runtime.HOST_DEFAULTS)
        route = live_runner.broker_routes(config, None)[name]
    lane = 'player' if name == 'player' else 'curator'
    request = body(model=TERRA, service_tier=tier, max_completion_tokens=16384,
                   tools=[dict(type='function', function=dict(name='look'))])
    with openrouter(tmp_path, dict(cost=0.001), cap='3', route=route, lane=lane) as (ledger, port, token, seen):
        for plugins in ([], [dict(id='web')], [dict(id='web', enabled=False)]):
            assert post(port, dict(request, plugins=plugins), token)[0] == 400
        assert not seen and not ledger.status(include_holds=True)['holds']
        assert post(port, request, token)[0] == 200
        (sent,) = seen
        assert sent['body'] == dict(request, provider=route.routing, plugins=[dict(id='web', enabled=False)])
        (row,) = ledger.status(include_holds=True)['holds']
        assert row['hold_usd'] == '2.74788' and row['settled_usd'] == '0.001'


@pytest.mark.parametrize('tags', [['openai'], ['azure'], ['openai', 'azure']])
def test_player_reserves_full_context_but_estimates_at_the_reported_prompt_tier(tags):
    provider, _, _, routing, price = player_provider_spec(terra_route(tags))
    request = body(model=TERRA, provider=routing, max_completion_tokens=16384)
    assert refusal(provider, request) is None
    assert refusal(provider, dict(request, service_tier='flex'))
    for text in ['short', 'x' * 1_100_000]:
        request['messages'][0]['content'] = text
        tokens = provider.prompt_bound(TERRA, json.dumps(request).encode(), request)
        assert price.reservation(tokens, 16384) == Decimal('2.74788')
    for prompt, expected in [(271999, '0.42191875'), (272000, '0.80288')]:
        assert provider.estimate(price, dict(prompt_tokens=prompt, completion_tokens=16384)) == Decimal(expected)
    assert provider.usage_cost(dict(cost=Decimal('0.001'))) == Decimal('0.001')


def test_fixed_fields_cannot_replace_a_validated_host_field():
    with pytest.raises(ValueError, match='host allowlist'):
        replace(OPENROUTER, fixed_fields={'service_tier': 'priority'})


def test_player_refuses_uncovered_endpoints_and_mismatched_base_rates():
    with pytest.raises(ValueError, match='endpoint'):
        player_provider_spec(terra_route(['openai', 'openai/fast']))
    route = terra_route(['openai', 'azure'])
    route['endpoint_costs']['azure']['cacheWrite'] = 1
    with pytest.raises(ValueError, match='rates'):
        player_provider_spec(route)
    route = terra_route(['openai'])
    route['model']['cost']['output'] = 6
    with pytest.raises(ValueError, match='rates'):
        player_provider_spec(route)


def mistral_route(tags=None, *, tier='default', max_tokens_field='max_tokens', endpoint_costs=None):
    tags = ['mistral/zdr'] if tags is None else tags
    cost = dict(input=0.21, output=0.6, cacheRead=0.025, cacheWrite=0.21)
    routing = dict(only=tags, order=tags, allow_fallbacks=False, require_parameters=True)
    return dict(service_tier=tier, endpoint_costs=endpoint_costs,
                model=dict(id='mistralai/mistral-5-flash', provider='openrouter', maxTokens=16384,
                           contextWindow=1048576, cost=cost,
                           compat=dict(maxTokensField=max_tokens_field, openRouterRouting=routing)))


def test_mistral_broker_pins_zdr_uses_max_tokens_and_reserves_regular_ceiling(tmp_path):
    provider, _, _, routing, price = player_provider_spec(mistral_route())
    assert provider.output_field == 'max_tokens'
    assert 'max_tokens' in provider.fields and 'max_completion_tokens' not in provider.fields
    route = ProviderRoute('player', provider, 'http://127.0.0.1:9', 'stand-in',
                          {'mistralai/mistral-5-flash': price}, routing=routing)
    request = body(model='mistralai/mistral-5-flash', service_tier='default', max_tokens=16384,
                   tools=[dict(type='function', function=dict(name='look'))])
    request.pop('max_completion_tokens', None)
    with openrouter(tmp_path, dict(cost=0.0005), cap='1', route=route, lane='player') as (ledger, port, token, seen):
        # Reject host plugins, wrong tier, numeric routing flags (0/1 != False/True), and max_completion_tokens.
        assert post(port, dict(request, plugins=[dict(id='web', enabled=False)]), token)[0] == 400
        assert post(port, dict(request, service_tier='flex'), token)[0] == 400
        assert post(port, dict(request, provider=dict(routing, allow_fallbacks=0, require_parameters=1)), token)[0] == 400
        assert post(port, dict(request, max_completion_tokens=16384), token)[0] == 400
        assert not seen and not ledger.status(include_holds=True)['holds']
        assert post(port, request, token)[0] == 200
        (sent,) = seen
        assert sent['body'] == dict(request, provider=routing, plugins=[dict(id='web', enabled=False)])
        (row,) = ledger.status(include_holds=True)['holds']
        assert row['hold_usd'] == '0.23003136' and row['settled_usd'] == '0.0005'


def test_mistral_route_rejects_uncovered_endpoints_tier_field_and_rates():
    for bad in (
        mistral_route(['mistral/contributor']),
        mistral_route(tier='flex'),
        mistral_route(max_tokens_field='max_completion_tokens'),
        mistral_route(endpoint_costs={'mistral/zdr': dict(input=0.21, output=0.6, cacheRead=0.025, cacheWrite=0.21)}),
    ):
        with pytest.raises(ValueError, match='endpoint|tier|token'):
            player_provider_spec(bad)
    wrong_rate = mistral_route()
    wrong_rate['model']['cost']['input'] = 0.105  # promo rate is rejected for reservation bounds
    with pytest.raises(ValueError, match='rates'):
        player_provider_spec(wrong_rate)


@pytest.mark.parametrize('model,tag,context,output,cost,hold', [
    ('anthropic/claude-haiku-5.5', 'anthropic', 1_000_000, 128_000,
     (0.1, 0.5, 0.01, 0.2), '1.04096'),
    ('google/gemini-helium', 'google-ai-studio', 1_048_576, 65_536,
     (1.5, 7.5, 0.075, 1.875), '2.08896'),
    ('google/gemini-4-hydrogen', 'google-ai-studio', 1_048_576, 65_536,
     (1.5, 7.5, 0.075, 1.875), '2.08896'),
    ('moonshotai/kimi-k3.2-flash', 'fireworks', 1_048_576, 943_718,
     (0.3, 1.2, 0.006, 0.3), '0.3342336'),
])
def test_challenger_bounds_and_request_contract(model, tag, context, output, cost, hold):
    route = mistral_route([tag])
    route['model'].update(id=model, contextWindow=context, maxTokens=output,
                          cost=dict(zip(('input', 'output', 'cacheRead', 'cacheWrite'), cost)))
    provider, _, _, routing, price = player_provider_spec(route)
    assert provider.output_field == 'max_tokens'
    assert 'max_tokens' in provider.fields and 'max_completion_tokens' not in provider.fields
    assert provider.prompt_bound(model, b'{}', {}) == provider.prompt_bound_tokens == context
    assert price.reservation(context, 16_384) == Decimal(hold)
    assert provider.fixed_fields == {'plugins': [{'id': 'web', 'enabled': False}]}
    assert provider.request_refusal({'service_tier': 'default'}) is None
    assert provider.request_refusal({'service_tier': 'flex'})
    assert provider.request_refusal({'service_tier': 'default', 'max_completion_tokens': 1})

    for change in ({'order': ['uncovered']}, {'only': [tag, 'uncovered']},
                   {'allow_fallbacks': True}, {'require_parameters': False}):
        route['model']['compat']['openRouterRouting'] = dict(routing, **change)
        with pytest.raises(ValueError, match='endpoint'):
            player_provider_spec(route)
    route['model']['compat']['openRouterRouting'] = routing
    for key in ('maxTokens', 'contextWindow'):
        original = route['model'][key]
        route['model'][key] = original + 1
        with pytest.raises(ValueError, match='token'):
            player_provider_spec(route)
        route['model'][key] = original
    route['model']['cost']['cacheRead'] = 0
    with pytest.raises(ValueError, match='rates'):
        player_provider_spec(route)


def test_curator_pins_both_campaign_tiers_and_rejects_a_flat_override(tmp_path):
    from tools.curator_host import live_runner, runtime

    config = dict(prices=runtime.DEFAULT_PRICES, upstream='http://127.0.0.1:9', arm='terra',
                  service_tier='flex', flex_escalation={}, host=runtime.HOST_DEFAULTS)
    routes = live_runner.broker_routes(config, None)
    for name, tier in [('curator', 'flex'), ('curator-default', 'default')]:
        route = routes[name]
        price = route.prices[TERRA]
        assert route.provider.request_refusal(dict(service_tier=tier)) is None
        assert route.provider.request_refusal(dict(service_tier='default' if tier == 'flex' else 'flex'))
        tokens = route.provider.prompt_bound(TERRA, b'{}', {})
        assert price.reservation(tokens, route.max_output_tokens) == Decimal('2.74788')
        assert price.reservation(tokens, live_runner.HYGIENE_MAX_OUTPUT_TOKENS) == Decimal('2.68644')
    flat = json.loads(runtime.DEFAULT_PRICES.read_text())
    del flat['models'][TERRA]['long_prompt']
    override = tmp_path / 'flat.json'
    override.write_text(json.dumps(flat))
    with pytest.raises(ValueError, match='rates'):
        live_runner.broker_routes(dict(config, prices=override), None)


def test_a_bring_your_own_key_route_settles_at_the_upstream_charge_too():
    byok = sse(dict(prompt_tokens=10, completion_tokens=2, cost=0.00001, is_byok=True,
                    cost_details=dict(upstream_inference_cost=0.5)))
    assert reported_cost(byok) == Decimal('0.50001')
    routed = sse(dict(prompt_tokens=10, completion_tokens=2, cost=0.002, cost_details=dict(upstream_inference_cost=0.0019)))
    assert reported_cost(routed) == Decimal('0.002')
    with pytest.raises(ValueError, match='invalid reported cost'):
        reported_cost(sse(dict(prompt_tokens=1, cost='free', cost_details=dict(upstream_inference_cost=-1))))


# The player host reads reported cost by the same rule in Node, so both suites run one file of usage
# records (#555, R-OVERSPEND); its other reader is tools/player_host/test/reported-cost.test.mjs.
SHARED_COSTS = json.loads((Path(__file__).parent/'fixtures'/'provider-usage-cost.json').read_text())['cases']


@pytest.mark.parametrize('case', SHARED_COSTS, ids=[case['name'] for case in SHARED_COSTS])
def test_shared_usage_records_give_the_reported_cost_the_player_host_gives(case):
    # json.dumps writes each number at its shortest exact text, and infinity as the token the proxy's
    # reader takes for a non-finite number. (A literal 1e999 on the wire would reach it as a finite Decimal.)
    response = sse(case['usage'])
    if case['curator'] == 'error':
        # Where the curator refuses a record, the player host records no cost; neither guesses one.
        assert case['player_host'] is None
        with pytest.raises(ValueError):
            reported_cost(response)
    else:
        assert reported_cost(response) == (None if case['curator'] is None else Decimal(case['curator']))
        assert case['player_host'] == case['curator']


def test_byok_addition_retains_exact_precision_across_wide_exponents():
    payload = b'data: {"usage":{"cost":1e25,"is_byok":true,"cost_details":{"upstream_inference_cost":1e-25}}}\n\n'
    assert reported_cost(payload) == Decimal('10000000000000000000000000.0000000000000000000000001')


def test_only_image_blocks_are_discounted_as_images():
    from harness.curator.proxy import inline_images
    big = 'A' * 600_000
    smuggled = [
        dict(messages=[dict(role='assistant', content=[dict(type='tool_use', id='t', name='n', input=dict(
            source=dict(type='base64', media_type='image/png', data=big)))])]),
        dict(messages=[dict(role='user', content=[dict(type='image_url', image_url=f'data:text/plain;base64,{big}')])]),
        dict(messages=[dict(role='user', content=[dict(type='text', text='x', image_url=f'data:image/png;base64,{big}')])]),
        dict(messages=[dict(role='user', content=[dict(type='image', source=dict(type='base64', media_type='text/plain', data=big))])]),
    ]
    for request in smuggled:
        assert list(inline_images(request)) == [], request


@pytest.mark.parametrize(('usage', 'state', 'cost'), [
    (dict(prompt_tokens=50_000, completion_tokens=2), 'missing_usage', '0.12502'),
    (dict(cost=5), 'settled', '5'),
])
def test_charges_above_the_hold_are_recorded_and_flagged(tmp_path, usage, state, cost):
    with openrouter(tmp_path, usage) as (ledger, port, token, _seen):
        assert post(port, body(), token)[0] == 200
        (row,) = ledger.status(include_holds=True)['holds']
        assert (row['state'], row['settled_usd']) == (state, cost)
        assert json.loads(row['diagnostic_json'])['above_hold']


@pytest.mark.parametrize('usage', [
    dict(prompt_tokens=True, completion_tokens=0),
    dict(prompt_tokens=-1, completion_tokens=0),
    dict(cost='free'),
    dict(cost=-1),
    dict(cost=0.001, is_byok=True),
])
def test_invalid_usage_is_diagnosed_and_the_hold_is_freed(tmp_path, usage):
    with openrouter(tmp_path, usage) as (ledger, port, token, _seen):
        assert post(port, body(), token)[0] == 200
        snapshot = ledger.status(include_holds=True)
        (row,) = snapshot['holds']
        assert (row['state'], row['settled_usd'], snapshot['active_holds']) == ('missing_usage', '0', '0')
        assert json.loads(row['diagnostic_json'])['missing_usage'] == 'no-usage'


def test_unrepresentable_provider_cost_leaves_a_diagnosed_hold(tmp_path):
    with openrouter(tmp_path, b'data: {"usage":{"cost":1e1000000}}\n\n') as (ledger, port, token, _seen):
        assert post(port, body(), token)[0] == 200
        (row,) = ledger.status(include_holds=True)['holds']
        assert (row['state'], row['settled_usd']) == ('missing_usage', '0')
        assert json.loads(row['diagnostic_json'])['accounting_error'] == 'ValueError'


def test_valid_cost_survives_another_malformed_usage_record(tmp_path):
    broken = b'data: {"usage":{"cost":"bad"}}\n\n'
    with openrouter(tmp_path, broken + sse(dict(cost=0.00042))) as (ledger, port, token, _seen):
        assert post(port, body(), token)[0] == 200
        (row,) = ledger.status(include_holds=True)['holds']
        assert (row['state'], row['settled_usd']) == ('settled', '0.00042')
        assert json.loads(row['diagnostic_json'])['accounting_error'] == 'ValueError'


@pytest.mark.parametrize(('metadata', 'code', 'expected_type', 'expected_code'), [
    ({'error_type': 'provider_unavailable', 'raw': 'SECRET raw'}, 502, 'provider_unavailable', 502),
    ({'error_type': 'SECRET-type'}, True, None, None),
    (['SECRET malformed metadata'], {'SECRET': 'code'}, None, None),
])
def test_stream_error_classification_keeps_only_allowlisted_provider_fields(tmp_path, metadata, code, expected_type, expected_code):
    error = json.dumps(dict(message='SECRET provider text', code=code, metadata=metadata)).encode()
    response = b'event: error\r\ndata: {"error":\r\ndata: ' + error + b'}\r\n\r\n'
    with openrouter(tmp_path, response) as (ledger, port, token, _seen):
        assert post(port, body(), token)[0] == 200
        (row,) = ledger.status(include_holds=True)['holds']
        error = json.loads(row['diagnostic_json'])['response_error']
        assert error == dict(kind='provider-error-event', error_type=expected_type, error_code=expected_code)
        assert 'SECRET' not in row['diagnostic_json']
        assert ledger.rate_breaker_status('router:curator:default')['failures'] == 1


@pytest.mark.parametrize('status', [400, 429, 503])
def test_http_error_status_preserves_cost_when_reported(tmp_path, status):
    with openrouter(tmp_path, sse(dict(cost=0.002)), status=status) as (ledger, port, token, _seen):
        assert post(port, body(), token)[0] == status
        (row,) = ledger.status(include_holds=True)['holds']
        assert (row['state'], row['settled_usd']) == ('settled', '0.002')
        assert json.loads(row['diagnostic_json'])['status'] == status


def test_a_truncated_error_is_charged_if_it_contains_an_exact_cost(tmp_path):
    with openrouter(tmp_path, dict(cost=0.002), truncated=True, status=500) as (ledger, port, token, _seen):
        with pytest.raises(http.client.IncompleteRead):
            post(port, body(), token)
        (row,) = ledger.status(include_holds=True)['holds']
        assert (row['state'], row['settled_usd']) == ('settled', '0.002')
        assert json.loads(row['diagnostic_json'])['transport'] == 'IncompleteRead'
        assert ledger.rate_breaker_status('router:curator:default')['failures'] == 1


def usage_event(cost):
    return b'data: {"usage":{"prompt_tokens":1,"completion_tokens":1,"cost":' + cost + b'}}\n\n'


@pytest.mark.parametrize('cost,expected', [(b'0', '0'), (b'0.0', '0'), (b'0.025', '0.025'), (b'12.50', '12.5'),
                                           (b'1E-7', '0.0000001'), (b'10', '10'), (b'null', None)])
def test_provider_costs_are_parsed_once_into_decimal_and_emitted_as_canonical_usd(cost, expected):
    assert reported_cost_usd(usage_event(cost)) == expected
    if expected is not None:
        assert isinstance(reported_cost(usage_event(cost)), Decimal)


@pytest.mark.parametrize('cost', [b'"0.5"', b'"0\\n"', b'-1', b'true', b'[]', b'{}', b'"1e-3"'])
def test_non_numeric_negative_or_boolean_provider_costs_are_rejected(cost):
    with pytest.raises(ValueError):
        reported_cost(usage_event(cost))


def test_provider_costs_do_not_accumulate_float_drift():
    total = sum((reported_cost(usage_event(b'0.1')) for _ in range(10)), Decimal(0))
    assert total == Decimal(1) and reported_cost_usd(usage_event(b'0.30000000000000004')) == '0.30000000000000004'
