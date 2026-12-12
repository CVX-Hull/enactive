"""Provider request rules, price estimates and response classifiers for the spend broker."""
from __future__ import annotations

import base64
from dataclasses import replace
from decimal import Context, Decimal, MAX_EMAX, MIN_EMIN, getcontext
import json

from harness.curator.proxy import IMAGE_TOKENS, Price, Provider, body_token_bound, inline_images, response_events, usage_events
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
# The fields are those the project's curator host serializer sends for an OpenRouter model, plus the
# strict JSON Schema `response_format` that Sleep sends for its compact proposal.

# Provider preferences that only choose among backends for the requested model.
ROUTING = frozenset({'order', 'only', 'ignore', 'allow_fallbacks', 'require_parameters', 'data_collection', 'zdr'})
TERRA = 'openai/gpt-6.1-terra'
PNG_960X640_PREFIX = 'data:image/png;base64,' + base64.b64encode(
    b'\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR' + (960).to_bytes(4) + (640).to_bytes(4)).decode()
WEBP_DATA_PREFIX = 'data:image/webp;base64,'
# Four such frames added about 3,600 prompt tokens in the sealed #896-b A7 trace.
# Reserve for the route's full image detail, including variation across frames.
TERRA_FRAME_TOKENS = 3_000


def _pinned_terra(model: str, request: object) -> bool:
    routing = request.get('provider') if isinstance(request, dict) else None
    return (model == TERRA and isinstance(routing, dict)
            and routing.keys() == {'only', 'order', 'allow_fallbacks', 'require_parameters'}
            and routing['allow_fallbacks'] is False and routing['require_parameters'] is True
            and routing['only'] == routing['order'] and routing['only'] in (['openai'], ['openai/flex']))


def _openrouter_prompt_bound(model: str, body: bytes, request: object) -> int:
    if not _pinned_terra(model, request):
        return body_token_bound(model, body, request)
    messages = request.get('messages', [])
    tools = request.get('tools') or []
    if not isinstance(messages, list) or not isinstance(tools, list):
        return body_token_bound(model, body, request)
    return _terra_bound(body, messages, request) + 32 * len(tools)


def _terra_frame(data: str) -> bool:
    if data.startswith(PNG_960X640_PREFIX):
        return True
    if not data.startswith(WEBP_DATA_PREFIX):
        return False
    offset = len(WEBP_DATA_PREFIX)
    try:
        header = base64.b64decode(data[offset:offset + 36], validate=True)
    except ValueError:
        return False
    if len(header) < 25 or header[:4] != b'RIFF' or header[8:16] != b'WEBPVP8L' or header[20] != 0x2f:
        return False
    dimensions = int.from_bytes(header[21:25], 'little') & ~(1 << 28)  # allow alpha_is_used
    return dimensions == (959 | (639 << 14))


def _terra_bound(body: bytes, messages: list, request: dict) -> int:
    # Text in a message is tokenized as decoded content. Exclude the wire JSON's
    # escaping for that content only. Keep the complete byte bound for arguments,
    # schemas and unfamiliar shapes, and allow for provider-side prompt framing.
    saved = 0
    for message in messages:
        content = message.get('content') if isinstance(message, dict) else None
        parts = content if isinstance(content, list) else []
        texts = [content] if isinstance(content, str) else [
            part.get('text') for part in parts if isinstance(part, dict) and part.get('type') == 'text']
        for value in texts:
            if isinstance(value, str):
                saved += len(json.dumps(value)) - 2 - len(value.encode('utf-8', 'backslashreplace'))
    image_adjustment = sum((TERRA_FRAME_TOKENS if _terra_frame(data) else IMAGE_TOKENS) - len(data)
                           for data in inline_images(request))
    return len(body) - saved + image_adjustment + 256 + 32 * len(messages)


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
               'tools', 'tool_choice', 'reasoning', 'provider', 'store', 'service_tier', 'response_format'}),
    frozenset({'text', 'image_url', 'function', 'reasoning.text', 'reasoning.summary', 'reasoning.encrypted'}),
    tool_refusal=_openrouter_tool, estimate=_openrouter_estimate, usage_cost=_openrouter_usage_cost,
    request_refusal=_openrouter_request,
    affinity_header='x-session-id', response_error=_openrouter_error, prompt_bound=_openrouter_prompt_bound, **COMMON)


def player_provider_spec(model: dict) -> tuple[Provider, str, str, dict | None]:
    """Return `(provider, key_env_name, upstream_origin, routing)` for one player route model."""
    routing = model.get('compat', {}).get('openRouterRouting')
    if model['provider'] == 'openrouter':
        return OPENROUTER, 'OPENROUTER_API_KEY', 'https://openrouter.ai', routing

    def direct_request(payload: dict) -> str | None:
        if payload.get('store') not in (None, False):
            return 'provider-side storage is not allowed'
        return None

    output_field = model.get('compat', {}).get('maxTokensField', 'max_completion_tokens')
    provider = replace(
        OPENROUTER, name='openai-completions', routes=frozenset({'/chat/completions'}),
        output_field=output_field, fields=(OPENROUTER.fields - {'provider'}) | {output_field, 'reasoning_effort'},
        request_refusal=direct_request, affinity_header=None)
    return provider, 'OPENAI_API_KEY', model['baseUrl'], routing
