"""Model proxy for curator sessions (ADR 009 isolation; #451).

The proxy runs outside the sandbox on one loopback port. It holds the provider key; the curator
holds only a per-session token the proxy can revoke.

What reaches the provider is allowlisted, not filtered:
- **Route.** Only the provider's model route is forwarded.
- **Headers.** Only a few headers pass, and beta flags only from a frozen set. Responses
  are always requested uncompressed, so usage stays readable. For a provider with a
  session-affinity header the proxy sets one value per proxy, that is per session, on
  every request; the host's own value is never forwarded.
- **Body.** Top-level fields and content blocks are allowlisted. Inline text and base64
  images pass. Fetched or stored sources (URLs, files), documents, provider-run tools
  (server tools, MCP servers, containers), stored provider state and unapproved pricing tiers are
  refused.

Without that, a few-hundred-byte request could make the provider fetch any URL or bill far
above the reservation.

The dollar cap is enforced by reservation:
- **Reserve.** Before forwarding, the proxy bounds the prompt and requested output and
  reserves their worst possible charge across the reachable price tiers. A request whose
  reservation would exceed the cap is refused.
- **Settle.** Afterwards it settles at the reported usage. The response is read to the end
  even if the client has gone, so usage is not lost.
- **Release proven refusals.** An HTTP error without usage releases its reservation after
  clean transport and accounting, regardless of content type. An identity-encoded Flex
  HTTP 200 SSE response can also release its reservation when the adapter certifies a
  zero-output rate limit, within the session and admission limits.
- **Fail closed.** Every other response without usage keeps the whole reservation: a 200, a
  stream cut after it began, a timeout and a transport failure. A 200 without usage or a proven
  refusal revokes the token. A charge above its reservation is a breach and revokes.

Every request is appended to the proxy's ledger, without the key or token. Prices are a frozen
input supplied by the caller (with their source and date), never a default.

This module holds no provider names. A `Provider` carries everything one provider needs (route,
key header, allowlists, extra request rules, forwarded headers, how usage turns into dollars);
the host adapter that talks to a provider defines it (`tools/curator_host/providers.py`) and
passes it in.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal, DecimalException
import hashlib
import hmac
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import threading
import time
from urllib.parse import urlsplit

MAX_BODY = 8 << 20
MAX_RESPONSE = 32 << 20
READ_TIMEOUT = 30
CLOSE_TIMEOUT = 5.0
MAX_CONCURRENT = 8
SSE_RELEASES_PER_SESSION = 2
SSE_RELEASES_PER_ADMISSION = 12
# Headers every provider receives from the host; `Provider.forward_headers` adds its own.
FORWARD_HEADERS = frozenset({'content-type', 'accept', 'user-agent'})


class ResponseTooLarge(ValueError):
    """An upstream response exceeded the bounded accounting buffer."""


@dataclass(frozen=True)
class Price:
    """US dollars per million tokens. `cache_write` must be the highest cache-write tier allowed."""
    input: Decimal
    output: Decimal
    cache_write: Decimal = Decimal(0)
    cache_read: Decimal = Decimal(0)
    long_prompt: tuple[int, Price] | None = None

    @property
    def worst_input(self) -> Decimal:
        return max(self.input, self.cache_write, self.cache_read)

    def at(self, prompt_tokens: int) -> Price:
        if self.long_prompt is not None and prompt_tokens >= self.long_prompt[0]:
            return self.long_prompt[1]
        return self

    def charge(self, prompt_tokens: int, output_tokens: int) -> Decimal:
        return (prompt_tokens * self.worst_input + output_tokens * self.output) / Decimal(1_000_000)

    def reservation(self, prompt_bound: int, output_limit: int) -> Decimal:
        if self.long_prompt is None or prompt_bound < self.long_prompt[0]:
            return self.charge(prompt_bound, output_limit)
        threshold, longer = self.long_prompt
        return max(self.charge(threshold - 1, output_limit), longer.charge(prompt_bound, output_limit))


def no_refusal(_request: dict) -> str | None:
    return None


def no_response_error(_body: bytes) -> dict | None:
    return None


@dataclass(frozen=True)
class Provider:
    """How one provider authenticates, which request shapes are allowed and what a response costs.

    Everything provider-specific is data or a small callable here, so the proxy has no provider branch.
    """
    name: str
    routes: frozenset[str]
    key_header: str  # 'x-api-key' or 'authorization'
    output_field: str  # body field holding the output-token limit
    fields: frozenset[str]  # allowed top-level body fields
    blocks: frozenset[str]  # allowed content-block types
    tool_refusal: Callable[[dict], str | None]  # why one `tools` entry is refused, or None
    cost: Callable[[Price, dict[str, int], bytes], Decimal]  # (price, usage, raw response body) -> dollars
    request_refusal: Callable[[dict], str | None] = no_refusal  # extra body rules, run after the tool rule
    forward_headers: frozenset[str] = frozenset()  # lower-case headers forwarded besides FORWARD_HEADERS
    beta_header: str | None = None  # header listing beta flags; only flags in the proxy's frozen set pass
    affinity_header: str | None = None  # session-affinity header the proxy itself sets, if the provider has one
    response_error: Callable[[bytes], dict | None] = no_response_error  # safe provider-specific classifications only
    prompt_bound: Callable[[str, bytes, object], int] | None = None
    suffix_bound: Callable[[str, list, object], int] | None = None
    zero_output_rate_limit: Callable[[bytes], dict | None] | None = None

    def __post_init__(self):
        # The proxy sets these itself; a provider must not let the host's values through.
        owned = {'authorization', 'x-api-key', 'content-length', 'accept-encoding', 'transfer-encoding', 'host',
                 *(h.lower() for h in (self.key_header, self.beta_header, self.affinity_header) if h)}
        clash = sorted({h.lower() for h in self.forward_headers} & owned)
        if clash:
            raise ValueError(f'forward_headers may not carry headers the proxy sets: {", ".join(clash)}')

    def auth(self, key: str) -> tuple[str, str]:
        return (self.key_header, key) if self.key_header == 'x-api-key' else ('authorization', f'Bearer {key}')

    def presented(self, headers) -> str:
        value = headers.get('x-api-key') or ''
        bearer = headers.get('authorization') or ''
        return value or (bearer[7:] if bearer.lower().startswith('bearer ') else '')


def refusal(provider: Provider, request: object) -> str | None:
    """Why this request body may not be forwarded, or None."""
    if not isinstance(request, dict):
        return 'body must be a JSON object'
    extra = sorted(set(request) - provider.fields)
    if extra:
        return f'fields not allowed: {", ".join(extra)}'
    for tool in request.get('tools') or []:
        if not isinstance(tool, dict):
            return 'malformed tool'
        reason = provider.tool_refusal(tool)
        if reason:
            return reason
    reason = provider.request_refusal(request)
    if reason:
        return reason
    management = request.get('context_management')
    if management is not None:
        # Clearing old tool results or thinking only removes context; server-side compaction
        # runs extra model work whose billing is not verified, so it is refused.
        edits = management.get('edits') if isinstance(management, dict) else None
        if not isinstance(edits, list) or any(
                not isinstance(e, dict) or not str(e.get('type', '')).startswith(('clear_tool_uses_', 'clear_thinking_'))
                for e in edits):
            return 'only clearing context edits are allowed'
    # Walk every nested value of the conversation, except fields that are opaque arguments
    # or schemas rather than content.
    stack = [request.get('messages'), request.get('system'), request.get('input')]
    while stack:
        item = stack.pop()
        if isinstance(item, list):
            stack.extend(item)
        elif isinstance(item, dict):
            kind = item.get('type')
            if kind is not None and (not isinstance(kind, str) or kind not in provider.blocks):
                return f'content block {kind!r} not allowed'
            source = item.get('source')
            if isinstance(source, dict) and source.get('type') != 'base64':
                return 'only inline base64 sources are allowed'
            image_url = item.get('image_url')
            if isinstance(image_url, dict):  # chat completions: {"url": ..., "detail": ...}
                image_url = image_url.get('url')
            if 'image_url' in item and not (isinstance(image_url, str) and image_url.startswith('data:')):
                return 'only inline images are allowed'
            if 'file_id' in item or 'file_url' in item:
                return 'stored or fetched files are not allowed'
            stack.extend(v for k, v in item.items() if k not in OPAQUE)
    return None


# Generic inline image bound for routes without a more specific bound.
IMAGE_TOKENS = 10_000


IMAGE_MEDIA = re.compile(r'image/(png|jpeg|gif|webp)')
IMAGE_DATA_URL = re.compile(r'data:image/(png|jpeg|gif|webp);base64,')


def inline_images(request: object):
    """The encoded strings of inline images in an already-allowlisted request body.

    Only image content blocks count: an `image` block with a base64 `image/*` source,
    or an `image_url`/`input_image` part with a `data:image/...;base64,` URL. The walk skips the
    same opaque fields as `refusal`, so a tool argument or text that merely looks like an image
    is billed by its bytes.
    """
    stack = [request.get('messages'), request.get('system'), request.get('input')] if isinstance(request, dict) else []
    while stack:
        item = stack.pop()
        if isinstance(item, list):
            stack.extend(item)
        elif isinstance(item, dict):
            kind = item.get('type')
            data = None
            if kind == 'image':
                source = item.get('source')
                if (isinstance(source, dict) and source.get('type') == 'base64'
                        and isinstance(source.get('media_type'), str) and IMAGE_MEDIA.fullmatch(source['media_type'])):
                    data = source.get('data')
            elif kind in ('image_url', 'input_image'):
                url = item.get('image_url')
                url = url.get('url') if isinstance(url, dict) else url
                if isinstance(url, str) and IMAGE_DATA_URL.match(url):
                    data = url
            if isinstance(data, str):
                yield data
                continue
            stack.extend(v for k, v in item.items() if k not in OPAQUE)


def body_token_bound(_model: str, body: bytes, request: object) -> int:
    return len(body) + sum(IMAGE_TOKENS - len(data) for data in inline_images(request))


# Fields whose values are tool arguments or schemas, not content blocks.
# `source` is checked where it appears; `cache_control` carries its own unrelated `type`.
OPAQUE = frozenset({'input', 'arguments', 'input_schema', 'parameters', 'data', 'text', 'thinking', 'signature',
                    'source', 'cache_control'})


def canonical_bytes(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def _prompt_header(request: dict) -> bytes:
    return canonical_bytes({key: value for key, value in request.items()
                            if key not in ('messages', 'max_tokens', 'max_completion_tokens')})


def _prompt_tokens(usage: dict[str, int]) -> int | None:
    fields = ('prompt_tokens',) if 'prompt_tokens' in usage else (
        'input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens')
    if fields[0] not in usage:
        return None
    counts = [usage.get(field, 0) for field in fields]
    return sum(counts) if all(type(count) is int and count >= 0 for count in counts) else None


def _applied_service_tier(body: bytes) -> str | None:
    tier = None
    for event in response_events(body):
        response = event.get('response')
        candidate = event.get('service_tier') or (response.get('service_tier') if isinstance(response, dict) else None)
        if isinstance(candidate, str) and candidate:
            tier = candidate
    return tier


def usage_of(body: bytes) -> dict[str, int] | None:
    """Token usage from a JSON or server-sent-event response, or None when absent.

    Integer counts are kept at their maximum across events; nested cache-creation detail is
    summed into `cache_creation_input_tokens` when the flat total is absent.
    """
    usage: dict[str, int] = {}
    for found in usage_events(body):
        for key, value in found.items():
            if isinstance(value, int) and not isinstance(value, bool):
                usage[key] = max(usage.get(key, value), value)
        nested = found.get('cache_creation')
        if isinstance(nested, dict) and 'cache_creation_input_tokens' not in found:
            total = sum(v for v in nested.values() if isinstance(v, int) and not isinstance(v, bool))
            usage['cache_creation_input_tokens'] = max(usage.get('cache_creation_input_tokens', total), total)
    return usage or None


def response_events(body: bytes, *, strict: bool = False):
    """Decode JSON/SSE objects. Strict error observation stops at malformed JSON or the stream sentinel."""
    text = body.decode('utf-8', 'replace')
    documents = [text] if text.lstrip().startswith('{') else [
        line[5:].strip() for line in text.splitlines() if line.startswith('data:') or (strict and line == 'data')]
    for document in documents:
        if strict and document == '[DONE]':
            return
        try:
            event = json.loads(document, parse_float=Decimal)
        except ValueError:
            if strict:
                return
            continue
        if not isinstance(event, dict):
            continue
        yield event


def usage_events(body: bytes):
    """Every usage object, refusing malformed container shapes without assuming their types."""
    for event in response_events(body):
        for container in (event, event.get('message'), event.get('response')):
            found = container.get('usage') if isinstance(container, dict) else None
            if isinstance(found, dict) and found:
                yield found
                break


class SseReleaseBudget:
    """Shared between the proxies of one admission, including hygiene."""

    def __init__(self, used: int = 0):
        self._remaining = max(0, SSE_RELEASES_PER_ADMISSION - used)
        self._lock = threading.Lock()

    def take(self) -> bool:
        with self._lock:
            if self._remaining <= 0:
                return False
            self._remaining -= 1
            return True


class ModelProxy:
    """One proxy per session. `upstream` is the provider base URL (https in use; http only in tests)."""

    def __init__(self, *, provider: Provider, upstream: str, key: str, prices: dict[str, Price],
                 cap_usd: Decimal, ledger: Path, max_output_tokens: int = 64_000,
                 betas: frozenset[str] = frozenset(), routing: dict | None = None,
                 upstream_timeout: float = 960.0, sse_release_budget: SseReleaseBudget | None = None):
        parts = urlsplit(upstream)
        if parts.scheme not in ('https', 'http') or not parts.hostname or parts.path not in ('', '/'):
            raise ValueError('Upstream must be a bare http(s) origin')
        if not key or cap_usd <= 0 or not prices:
            raise ValueError('Proxy needs a key, a positive cap and frozen prices')
        self.provider, self.upstream, self._key = provider, parts, key
        self.prices, self.cap = dict(prices), Decimal(cap_usd)
        self.ledger, self.max_output_tokens, self.betas = ledger, max_output_tokens, frozenset(betas)
        # When set, every request must carry exactly this value in its `provider` field (which of the
        # provider's backends may serve it), so a host cannot widen it to fallbacks or other backends.
        self.routing = None if routing is None else json.loads(json.dumps(routing))
        self.upstream_timeout = upstream_timeout
        self.token = secrets.token_hex(32)
        # One provider session-affinity value for this proxy, hence for the session, so the provider keeps the
        # session on one backend and its prompt cache. The proxy sets it; a value from the host is never
        # forwarded, and it is independent of the token. Only a short digest of it enters the ledger.
        self.affinity = 'curator-' + secrets.token_hex(16)
        self.affinity_digest = hashlib.sha256(self.affinity.encode()).hexdigest()[:16]
        self.spent = Decimal(0)
        self.reserved = Decimal(0)
        self.revoked = False
        self.breaches = 0
        self._lock = threading.Lock()
        self._sse_release_budget = sse_release_budget if sse_release_budget is not None else SseReleaseBudget()
        self._sse_releases = 0
        self._settled_prefix: tuple[int, list[bytes], bytes] | None = None
        self._ledger_lock = threading.Lock()  # blocked disk I/O must not prevent bounded accounting shutdown
        self._condition = threading.Condition(self._lock)
        self._closed = False
        self._active = 0
        self._receipt_error: str | None = None
        self._slots = threading.BoundedSemaphore(MAX_CONCURRENT)
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    # -- accounting -------------------------------------------------------
    def _reserve(self, model: str, body: bytes, output_limit: int, request: object = None,
                 *, receipt: dict | None = None) -> Decimal | str:
        price = self.prices.get(model)
        if price is None:
            return f'model {model!r} has no frozen price'
        if not (0 < output_limit <= self.max_output_tokens):
            return f'output limit must be between 1 and {self.max_output_tokens}'
        input_tokens = (self.provider.prompt_bound or body_token_bound)(model, body, request)
        mode = 'full-bound'
        messages = request.get('messages') if isinstance(request, dict) else None
        with self._lock:
            if self.revoked or self._closed:
                return 'session token revoked'
            if self._settled_prefix is not None and isinstance(messages, list):
                previous_tokens, previous_messages, previous_header = self._settled_prefix
                size = len(previous_messages)
                if (len(messages) >= size and _prompt_header(request) == previous_header
                        and all(canonical_bytes(messages[i]) == previous_messages[i] for i in range(size))):
                    suffix = messages[size:]
                    if self.provider.suffix_bound is not None:
                        suffix_tokens = self.provider.suffix_bound(model, suffix, request)
                    else:
                        suffix_tokens = body_token_bound(model, canonical_bytes(suffix), {'messages': suffix})
                        suffix_tokens += 256 + 32 * len(suffix)
                    input_tokens = min(input_tokens, previous_tokens + suffix_tokens)
                    mode = 'prefix-suffix'
            worst = price.reservation(input_tokens, output_limit)
            if receipt is not None:
                receipt['reservation_mode'] = mode
            if self.spent + self.reserved + worst > self.cap:
                return 'spend cap reached'
            self.reserved += worst
            self._active += 1
        return worst

    def _settle(self, reservation: Decimal, actual: Decimal | None, status: int, *,
                request: dict, usage: dict | None, error: str | None,
                accounting_error: str | None, response_error: dict | None = None,
                sse_refusal: bool = False, sse_rate_limit: bool = False) -> tuple[Decimal, bool, str | None, bool]:
        """Charge the actual cost (or the reservation when unknown). Fail closed on surprises.

        A provider refusal passes an actual cost of zero, so it releases its reservation and revokes nothing.
        """
        settlement_error = None
        if actual is not None and (not actual.is_finite() or actual < 0):
            actual, settlement_error = None, 'invalid-cost'
        breach = actual is not None and actual > reservation
        with self._lock:
            sse_released = (sse_refusal and actual is None and usage is None and error is None
                            and accounting_error is None and settlement_error is None
                            and self._sse_releases < SSE_RELEASES_PER_SESSION and self._sse_release_budget.take())
            if sse_released:
                self._sse_releases += 1
            charge = reservation if actual is None else actual
            if sse_released:
                charge = Decimal(0)
            elif sse_rate_limit:
                charge = max(reservation, charge)
            # Validate the arithmetic before releasing any reservation. Unrepresentable provider
            # figures are uncertain charges, not permission to continue with a partially updated cap.
            try:
                spent = self.spent + charge
            except DecimalException:
                charge, settlement_error = reservation, 'unrepresentable-cost'
                spent = self.spent + charge
            self.reserved -= reservation
            self.spent = spent
            if breach or settlement_error or (actual is None and status == 200 and not sse_released):
                self.revoked = True
            self.breaches += breach
            messages = request.get('messages')
            if (status == 200 and actual is not None and error is None and response_error is None and accounting_error is None
                    and settlement_error is None and not breach and usage is not None and isinstance(messages, list)):
                prompt_tokens = _prompt_tokens(usage)
                if prompt_tokens is not None and prompt_tokens > 0:
                    self._settled_prefix = (prompt_tokens, [canonical_bytes(message) for message in messages],
                                            _prompt_header(request))
        return charge, breach, settlement_error, sse_released

    def _record(self, **entry):
        entry['time'] = time.time()
        with self._ledger_lock, self.ledger.open('a') as stream:
            stream.write(json.dumps(entry, default=str, sort_keys=True) + '\n')

    def revoke(self):
        with self._lock:
            self.revoked = True

    # -- serving ----------------------------------------------------------
    def start(self) -> int:
        proxy = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'
            timeout = READ_TIMEOUT

            def log_message(self, *_args):
                pass

            def handle(self):
                self.request_active = False
                try:
                    super().handle()
                except ConnectionResetError:
                    if self.request_active:
                        raise
                    # A peer can reset an idle keep-alive socket after its response.
                    # Active forwarding still drains and settles in handle_post's
                    # finally; receipt failures and other exceptions stay visible.
                    self.close_connection = True

            def refuse(self, status: int, reason: str, **fields):
                proxy._record(path=urlsplit(self.path).path, status=status, refused=reason, **fields)
                data = json.dumps(dict(type='error', error=dict(type='curator_proxy', message=reason))).encode()
                self.send_response(status)
                self.send_header('content-type', 'application/json')
                self.send_header('content-length', str(len(data)))
                if reason == 'spend cap reached':
                    self.send_header('x-curator-spend-refused', '1')
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                self.request_active = True
                self.refuse(404, 'route not allowed')
                self.request_active = False

            def do_POST(self):
                self.request_active = True
                if not proxy._slots.acquire(blocking=False):
                    self.close_connection = True
                    self.refuse(429, 'too many concurrent requests')
                    self.request_active = False
                    return
                try:
                    self.handle_post()
                finally:
                    proxy._slots.release()
                self.request_active = False

            def handle_post(self):
                path = urlsplit(self.path).path
                if not hmac.compare_digest(proxy.provider.presented(self.headers).encode(), proxy.token.encode()):
                    return self.refuse(401, 'unknown session token')
                if path not in proxy.provider.routes:
                    return self.refuse(404, 'route not allowed')
                if self.headers.get('transfer-encoding'):
                    return self.refuse(411, 'a content length is required')
                try:
                    length = int(self.headers.get('content-length', '-1'))
                except ValueError:
                    length = -1
                if not (0 <= length <= MAX_BODY):
                    return self.refuse(413, 'body length missing or too large')
                body = self.rfile.read(length)
                if len(body) != length:
                    return self.refuse(400, 'incomplete body')
                try:
                    request = json.loads(body)
                    reason = refusal(proxy.provider, request)
                    if reason is None and proxy.routing is not None and request.get('provider') != proxy.routing:
                        reason = 'provider routing must be the pinned routing'
                    body = json.dumps(request, separators=(',', ':')).encode()
                except (ValueError, TypeError, RecursionError):
                    return self.refuse(400, 'body must be well-formed JSON')
                if reason:
                    return self.refuse(400, reason)
                model = request.get('model')
                output_limit = request.get(proxy.provider.output_field)
                listed = self.headers.get(proxy.provider.beta_header) if proxy.provider.beta_header else None
                betas = [b.strip() for b in (listed or '').split(',') if b.strip()]
                dropped = sorted(set(betas) - proxy.betas)
                receipt = dict(reservation_mode=None, requested_service_tier=request.get('service_tier'),
                               applied_service_tier=None)
                reservation = proxy._reserve(model if isinstance(model, str) else '', body,
                                             output_limit if type(output_limit) is int else 0, request, receipt=receipt)
                if isinstance(reservation, str):
                    return self.refuse(429, reservation, model=model, **receipt)
                status, received, actual, error = 502, b'', None, None
                self.upstream_status = None
                self.upstream_is_sse = False
                self.upstream_clean = False
                try:
                    status, received = self.forward(path, body, [b for b in betas if b in proxy.betas])
                except Exception as exc:  # noqa: BLE001 - every failure settles below and fails closed
                    error = type(exc).__name__
                    status = self.upstream_status or status
                finally:
                    try:
                        accounting_error, response_error, usage = None, None, None
                        sse_refusal = False
                        try:
                            receipt['applied_service_tier'] = _applied_service_tier(received)
                            response_error = proxy.provider.response_error(received) if received else None
                            usage = usage_of(received) if received else None
                            actual = None if usage is None else proxy.provider.cost(proxy.prices[model], usage, received)
                            if (status == 200 and self.upstream_is_sse and self.upstream_clean and error is None
                                    and request.get('service_tier') == 'flex' and usage is None
                                    and proxy.provider.zero_output_rate_limit is not None):
                                refusal_details = proxy.provider.zero_output_rate_limit(received)
                                if refusal_details is not None:
                                    sse_refusal = True
                                    response_error = refusal_details
                        except (ValueError, TypeError, AttributeError, RecursionError, OverflowError, DecimalException) as exc:
                            actual, accounting_error = None, type(exc).__name__
                        # The provider answered with an HTTP error status, the response was read to its end
                        # (no transport failure, timeout or cut stream) and it carried no usage: it refused
                        # the request before generating and is trusted not to have billed it.
                        provider_refused = (status >= 400 and error is None and usage is None
                                            and accounting_error is None)
                        sse_rate_limit = (not provider_refused and self.upstream_is_sse and response_error is not None
                                          and (response_error.get('error_code') == 429
                                               or response_error.get('error_type') == 'rate_limit_exceeded'))
                        charge, breach, settlement_error, sse_released = proxy._settle(
                            reservation, Decimal(0) if provider_refused else actual, status,
                            request=request, usage=usage, error=error, accounting_error=accounting_error,
                            response_error=response_error, sse_refusal=sse_refusal, sse_rate_limit=sse_rate_limit)
                        proxy._record(path=path, model=model, status=status, reserved=reservation, charged=charge,
                                      usage_missing=actual is None or settlement_error is not None,
                                      provider_refused=provider_refused or sse_released,
                                      usage=usage if accounting_error is None else None,
                                      breach=breach, error=error, dropped_betas=dropped,
                                      **(dict(accounting_error=accounting_error or settlement_error)
                                         if accounting_error or settlement_error else {}),
                                      **(dict(response_error=response_error) if response_error else {}),
                                      affinity_sha256=proxy.affinity_digest if proxy.provider.affinity_header else None, **receipt)
                    except Exception as exc:  # noqa: BLE001 - an unwritten receipt cannot certify settlement
                        with proxy._condition:
                            proxy._receipt_error = type(exc).__name__
                            proxy.revoked = True
                        raise
                    finally:
                        with proxy._condition:
                            proxy._active -= 1
                            proxy._condition.notify_all()
                if error and not self.started:
                    self.refuse(502, f'upstream failed: {error}')
                elif self.started and self.client_open and not error:
                    try:
                        self.wfile.write(b'0\r\n\r\n')
                    except OSError:
                        pass
                elif self.started:
                    self.close_connection = True  # an unfinished chunked body: never reuse the connection

            started = False
            client_open = False

            def forward(self, path: str, body: bytes, betas: list[str]) -> tuple[int, bytes]:
                up = proxy.upstream
                connection_type = http.client.HTTPSConnection if up.scheme == 'https' else http.client.HTTPConnection
                connection = connection_type(up.hostname, up.port, timeout=proxy.upstream_timeout)
                passed = FORWARD_HEADERS | proxy.provider.forward_headers
                headers = {k: v for k, v in self.headers.items() if k.lower() in passed}
                if betas and proxy.provider.beta_header:
                    headers[proxy.provider.beta_header] = ','.join(betas)
                name, value = proxy.provider.auth(proxy._key)
                headers[name] = value
                if proxy.provider.affinity_header:
                    headers[proxy.provider.affinity_header] = proxy.affinity
                headers['accept-encoding'] = 'identity'
                headers['content-length'] = str(len(body))
                try:
                    connection.request('POST', path, body=body, headers=headers)
                    response = connection.getresponse()
                    self.upstream_status = response.status
                    self.upstream_is_sse = response.headers.get_content_type() == 'text/event-stream'
                    encoding = (response.getheader('content-encoding') or 'identity').lower()
                    self.started = True
                    client = True
                    try:
                        self.send_response(response.status)
                        for k, v in response.getheaders():
                            if k.lower() in ('content-type', 'request-id', 'retry-after', 'x-should-retry'):
                                self.send_header(k, v)
                        self.send_header('transfer-encoding', 'chunked')
                        self.end_headers()
                    except OSError:
                        client = False  # Header delivery can fail before the body; still settle upstream usage.
                    received = bytearray()
                    while chunk := response.read1(65536):
                        if len(received) + len(chunk) > MAX_RESPONSE:
                            raise ResponseTooLarge('upstream response exceeded its byte limit')
                        received += chunk
                        if client:
                            try:
                                self.wfile.write(b'%x\r\n%s\r\n' % (len(chunk), chunk))
                                self.wfile.flush()
                            except OSError:
                                client = False  # keep reading so the usage is settled
                    if response.length:
                        # read1 can report EOF without raising when a Content-Length body is cut short.
                        raise http.client.IncompleteRead(b'', response.length)
                    # The final chunk is written by the caller after settlement, so a client
                    # never sees a complete response before its charge and any revocation.
                    self.client_open = client
                    self.upstream_clean = encoding == 'identity'
                    # An encoded body cannot be read for usage: settle it as missing usage.
                    return response.status, bytes(received) if encoding == 'identity' else b''
                finally:
                    connection.close()

        self._server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self._server.server_port

    def close(self) -> dict:
        """Close admission and boundedly await accounting receipts; do not cancel remote billing.

        Closing is distinct from an incident. An incomplete snapshot is not a final charge and
        must stop orchestration even if the host exited cleanly. A later handler may still settle.
        """
        with self._condition:
            self._closed = True
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._thread.join(5)
        with self._condition:
            idle = self._condition.wait_for(lambda: self._active == 0, timeout=CLOSE_TIMEOUT)
            return dict(schema='curator-proxy-close/1', settled=idle and self.reserved == 0 and self._receipt_error is None,
                        unsettled_requests=self._active, pending_reserved_usd=str(self.reserved),
                        spent_snapshot_usd=str(self.spent), revoked=self.revoked, breaches=self.breaches,
                        receipt_error=self._receipt_error)
