"""Provider request rules, price estimates and response classifiers for the spend broker."""
from __future__ import annotations

from dataclasses import replace
from decimal import Context, Decimal, MAX_EMAX, MIN_EMIN, getcontext

from harness.curator.proxy import Price, Provider, response_events, usage_events
from harness.money import format_usd, parse_provider_usd

PER = Decimal(1_000_000)

# The API version and the beta flags come from the broker's frozen allowlists.
COMMON = dict(forward_headers=frozenset({'anthropic-version'}), beta_header='anthropic-beta')


# -- Anthropic messages ------------------------------------------------------------------------
def _anthropic_tool(tool: dict) -> str | None:
    if 'input_schema' not in tool or tool.get('type') not in (None, 'custom'):
        return 'only client tools with an input schema are allowed'
    return None


def _anthropic_estimate(price: Price, usage: dict[str, int]) -> Decimal | None:
    if 'input_tokens' not in usage or 'output_tokens' not in usage:
        return None
    return (usage['input_tokens'] * price.input + usage['output_tokens'] * price.output
            + usage.get('cache_creation_input_tokens', 0) * price.cache_write
            + usage.get('cache_read_input_tokens', 0) * price.cache_read) / PER


def _anthropic_error(body: bytes) -> dict | None:
    for event in response_events(body, strict=True):
        if event.get('type') == 'error' and isinstance(event.get('error'), dict):
            return {'kind': 'provider-error-event'}
    return None


ANTHROPIC = Provider(
    'anthropic', frozenset({'/v1/messages'}), 'x-api-key', 'max_tokens',
    frozenset({'model', 'max_tokens', 'messages', 'system', 'tools', 'tool_choice', 'stream', 'metadata',
               'stop_sequences', 'thinking', 'output_config', 'cache_control', 'temperature', 'top_p', 'top_k',
               'context_management'}),
    frozenset({'text', 'image', 'tool_use', 'tool_result', 'thinking', 'redacted_thinking'}),
    tool_refusal=_anthropic_tool, estimate=_anthropic_estimate, response_error=_anthropic_error, **COMMON)


# -- OpenRouter chat completions ---------------------------------------------------------------
# (#454; ADR 009's owner decision on the curator's spend cap and model). Checked on 8 November 2026 against
# openrouter.ai/docs/api/reference/overview, /docs/use-cases/usage-accounting and /docs/faq:
# - usage, including `cost`, is always returned, and the base currency is US dollars;
# - `plugins` (`web` is live web search), `models` and `route` (fallback models), `prompt`, `debug`
#   and `user` are left out of the allowlist;
# - `image_url` accepts remote URLs, so only `data:` URLs pass.
# The fields are those the project's host serializers send for an OpenRouter model.

# Provider preferences that only choose among backends for the requested model.
ROUTING = frozenset({'order', 'only', 'ignore', 'allow_fallbacks', 'require_parameters', 'data_collection', 'zdr'})
TERRA = 'openai/gpt-6.1-terra'
# Public endpoint context, including headroom above the advertised prompt maximum.
# Recheck alongside the shared table and eligible tags at freeze (see player-host operations).
TERRA_CONTEXT = 1_050_000
# Endpoint tag, full billed prompt bound, output limit, and whether pricing is tiered.
PINNED_MAX_TOKENS_ROUTES = {
    'mistralai/mistral-5-flash': ('mistral/zdr', 1_048_576, 262_144, False),
    'anthropic/claude-haiku-5.5': ('anthropic', 1_000_000, 128_000, True),
    'google/gemini-helium': ('google-ai-studio', 1_048_576, 65_536, False),
    'google/gemini-4-hydrogen': ('google-ai-studio', 1_048_576, 65_536, False),
    'moonshotai/kimi-k3.2-flash': ('fireworks', 1_048_576, 943_718, False),
}


def _openrouter_tool(tool: dict) -> str | None:
    return None if tool.get('type') == 'function' else 'only function tools are allowed'


def _openrouter_request(request: dict) -> str | None:
    if request.get('service_tier') not in ('default', 'flex'):
        return 'the service tier must be explicitly requested as default or flex'
    routing = request.get('provider')
    if routing is not None and not (isinstance(routing, dict) and set(routing) <= ROUTING):
        return 'provider routing may only order, require or restrict providers'
    if request.get('store') not in (None, False):
        return 'provider-side storage is not allowed'
    return None


def _amount(value) -> Decimal | None:
    """Parse one provider-reported JSON number once into `Decimal` (`parse_provider_usd`).

    Responses are decoded with `parse_float=Decimal`, so a float or string here is not a provider
    number; bools, strings, floats, negatives and non-finite values are all rejected as None."""
    if not isinstance(value, (Decimal, int)):
        return None
    try:
        amount = parse_provider_usd(value)
    except ValueError:
        return None
    # Reject exponents that cannot be represented in the ledger's Decimal arithmetic.
    context = getcontext()
    return amount if context.Etiny() <= amount.adjusted() <= context.Emax else None


def reported_cost_usd(body: bytes) -> str | None:
    """`reported_cost` as a canonical USD wire string, or None when the provider reported none."""
    cost = reported_cost(body)
    return None if cost is None else format_usd(cost)


def reported_cost(body: bytes) -> Decimal | None:
    """The largest authoritative charge reported in the response."""
    return max((cost for found in usage_events(body) if (cost := _openrouter_usage_cost(found)) is not None),
               default=None)


def _openrouter_usage_cost(found: dict) -> Decimal | None:
    """Decode a reported charge. BYOK accounts pay both the router and the provider."""
    cost = _amount(found.get('cost'))
    if found.get('cost') is not None and cost is None:
        raise ValueError('invalid reported cost')
    details = found.get('cost_details')
    if details is not None and not isinstance(details, dict):
        raise ValueError('invalid cost details')
    details = details or {}
    upstream = _amount(details.get('upstream_inference_cost'))
    if details.get('upstream_inference_cost') is not None and upstream is None:
        raise ValueError('invalid upstream cost')
    if found.get('is_byok') is not None and not isinstance(found['is_byok'], bool):
        raise ValueError('invalid billing route indicator')
    if found.get('is_byok') is True:
        if cost is None or upstream is None:
            raise ValueError('incomplete bring-your-own-key accounting')
        highest = max(cost.adjusted(), upstream.adjusted())
        lowest = min(cost.as_tuple().exponent, upstream.as_tuple().exponent)
        total = Context(prec=highest - lowest + 2, Emin=MIN_EMIN, Emax=MAX_EMAX).add(cost, upstream)
        context = getcontext()
        if not (context.Etiny() <= total.adjusted() <= context.Emax):
            raise ValueError('bring-your-own-key charge out of range')
        return total
    return max((amount for amount in (cost, upstream) if amount is not None), default=None)


def _openrouter_estimate(price: Price, usage: dict[str, int]) -> Decimal | None:
    if 'prompt_tokens' not in usage or 'completion_tokens' not in usage:
        return None
    prompt = usage['prompt_tokens']
    return price.at(prompt).charge(prompt, usage['completion_tokens'])


# OpenRouter's canonical error types (errors-and-debugging, checked 11 November 2026).
# Values are an allowlist: arbitrary messages, metadata and provider-native codes never leave here.
ERROR_TYPES = frozenset({'context_length_exceeded', 'max_tokens_exceeded', 'token_limit_exceeded', 'string_too_long',
                         'authentication', 'permission_denied', 'payment_required', 'rate_limit_exceeded',
                         'provider_overloaded', 'provider_unavailable', 'invalid_request', 'invalid_prompt',
                         'not_found', 'refusal', 'content_policy_violation', 'invalid_image', 'image_too_large',
                         'image_too_small', 'server', 'timeout', 'unmapped', 'precondition_failed',
                         'payload_too_large', 'unprocessable', 'unsupported_image_format', 'image_not_found',
                         'image_download_failed'})


def _error_details(event: object) -> dict | None:
    error = event.get('error') if isinstance(event, dict) else None
    if not isinstance(error, dict):
        return None
    metadata = error.get('metadata')
    kind = metadata.get('error_type') if isinstance(metadata, dict) else None
    code = error.get('code')
    return dict(kind='provider-error-event', error_type=kind if isinstance(kind, str) and kind in ERROR_TYPES else None,
                error_code=code if type(code) is int and 100 <= code <= 599 else None)


def _openrouter_error(body: bytes) -> dict | None:
    return next((details for event in response_events(body, strict=True)
                 if (details := _error_details(event)) is not None), None)


OPENROUTER = Provider(
    'openrouter', frozenset({'/api/v1/chat/completions'}), 'authorization', 'max_completion_tokens',
    frozenset({'model', 'messages', 'stream', 'stream_options', 'max_completion_tokens', 'temperature', 'top_p',
               'tools', 'tool_choice', 'reasoning', 'provider', 'store', 'service_tier'}),
    frozenset({'text', 'image_url', 'function', 'reasoning.text', 'reasoning.summary', 'reasoning.encrypted'}),
    tool_refusal=_openrouter_tool, estimate=_openrouter_estimate, usage_cost=_openrouter_usage_cost,
    request_refusal=_openrouter_request,
    affinity_header='x-session-id', response_error=_openrouter_error, **COMMON)


def _base_price(cost: dict) -> Price:
    return Price(*(Decimal(str(cost[key])) for key in ('input', 'output', 'cacheWrite', 'cacheRead')))


def _pinned_max_tokens_route(model: dict, tier: str, curator_price: Price | None,
                             endpoint_costs: dict | None) -> tuple[Provider, Price]:
    from tools.curator_host.runtime import DEFAULT_PRICES, load_prices

    tag, context_limit, max_output, tiered = PINNED_MAX_TOKENS_ROUTES[model['id']]
    routing = model['compat'].get('openRouterRouting') or {}
    if (tier != 'default' or routing.get('only') != [tag] or routing.get('order') != [tag]
            or routing.get('allow_fallbacks') is not False or routing.get('require_parameters') is not True
            or model['compat'].get('maxTokensField') != 'max_tokens' or endpoint_costs is not None
            or model['maxTokens'] > max_output or model['contextWindow'] > context_limit):
        raise ValueError('Unsupported campaign endpoint, service tier or token limit')

    price = load_prices(DEFAULT_PRICES)[model['id']]
    if ((price.long_prompt is not None) != tiered or _base_price(model['cost']) != replace(price, long_prompt=None)
            or (curator_price is not None and curator_price != price)):
        raise ValueError('Campaign rates differ from the frozen price')

    def pinned_request(request: dict) -> str | None:
        if request.get('service_tier') != tier:
            return 'service tier must match the frozen route'
        if 'max_completion_tokens' in request:
            return 'max_completion_tokens is not allowed on a max_tokens route'
        return _openrouter_request(request)

    return replace(OPENROUTER, output_field='max_tokens',
                   fields=(OPENROUTER.fields - {'max_completion_tokens'}) | {'max_tokens'},
                   request_refusal=pinned_request,
                   fixed_fields={'plugins': [{'id': 'web', 'enabled': False}]},
                   prompt_bound=lambda *_: context_limit,
                   prompt_bound_tokens=context_limit), price


def campaign_openrouter(model: dict, tier: str, *, curator_price: Price | None = None,
                        endpoint_costs: dict | None = None) -> tuple[Provider, Price]:
    """Bind the supervised route to the tiers that its frozen prices cover."""
    if model['id'] in PINNED_MAX_TOKENS_ROUTES:
        return _pinned_max_tokens_route(model, tier, curator_price, endpoint_costs)

    if model['id'] != TERRA:
        return OPENROUTER, curator_price or _base_price(model['cost'])

    from tools.curator_host.runtime import DEFAULT_PRICES, load_prices

    price = load_prices(DEFAULT_PRICES)[TERRA]
    base = replace(price, long_prompt=None)
    routing = model['compat']['openRouterRouting']
    allowed = {'default': {'openai', 'azure'}, 'flex': {'openai/flex', 'openai'}}
    if (not routing['only'] or not set(routing['only']) <= allowed.get(tier, set())
            or model['maxTokens'] > 128_000 or model['contextWindow'] > TERRA_CONTEXT):
        raise ValueError('Unsupported campaign endpoint, service tier or token limit')
    if (price.long_prompt is None or _base_price(model['cost']) != base
            or any(_base_price(cost) != base for cost in (endpoint_costs or {}).values())
            or (curator_price is not None and curator_price != price)):
        raise ValueError('Campaign rates differ from the frozen tiered price')

    def pinned_request(request: dict) -> str | None:
        if request.get('service_tier') != tier:
            return 'service tier must match the frozen route'
        return _openrouter_request(request)

    # Count the whole context even for a small body. Wire bytes and image dimensions
    # cannot establish the billed prompt size after provider-side conversion.
    # Omitting plugins can inherit paid search from the workspace. At freeze
    # verify that the workspace permits this request-level override.
    return replace(OPENROUTER, request_refusal=pinned_request,
                   fixed_fields={'plugins': [{'id': 'web', 'enabled': False}]},
                   prompt_bound=lambda *_: TERRA_CONTEXT,
                   prompt_bound_tokens=TERRA_CONTEXT), price


def player_provider_spec(route: dict) -> tuple[Provider, str, str, dict | None, Price]:
    """Return provider, credential name, origin, routing and price for the player."""
    model = route['model']
    routing = model.get('compat', {}).get('openRouterRouting')
    if model['provider'] == 'openrouter':
        provider, price = campaign_openrouter(model, route['service_tier'], endpoint_costs=route['endpoint_costs'])
        return provider, 'OPENROUTER_API_KEY', 'https://openrouter.ai', routing, price

    def direct_request(payload: dict) -> str | None:
        if payload.get('store') not in (None, False):
            return 'provider-side storage is not allowed'
        return None

    output_field = model.get('compat', {}).get('maxTokensField', 'max_completion_tokens')
    provider = replace(
        OPENROUTER, name='openai-completions', routes=frozenset({'/chat/completions'}),
        output_field=output_field, fields=(OPENROUTER.fields - {'provider'}) | {output_field, 'reasoning_effort'},
        request_refusal=direct_request, affinity_header=None)
    return provider, 'OPENAI_API_KEY', model['baseUrl'], routing, _base_price(model['cost'])
