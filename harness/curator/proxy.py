"""Stateless request validation, pricing and response decoding for the spend broker."""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from decimal import Decimal
import json
import re

MAX_BODY = 8 << 20
MAX_RESPONSE = 32 << 20
READ_TIMEOUT = 30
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

    Everything provider-specific is data or a small callable here, so the broker has no provider branch.
    """
    name: str
    routes: frozenset[str]
    key_header: str  # 'x-api-key' or 'authorization'
    output_field: str  # body field holding the output-token limit
    fields: frozenset[str]  # allowed top-level body fields
    blocks: frozenset[str]  # allowed content-block types
    tool_refusal: Callable[[dict], str | None]  # why one `tools` entry is refused, or None
    estimate: Callable[[Price, dict[str, int]], Decimal | None]
    usage_cost: Callable[[dict], Decimal | None] | None = None
    request_refusal: Callable[[dict], str | None] = no_refusal  # extra body rules, run after the tool rule
    forward_headers: frozenset[str] = frozenset()  # lower-case headers forwarded besides FORWARD_HEADERS
    beta_header: str | None = None  # header listing beta flags; only flags in the broker's frozen set pass
    affinity_header: str | None = None  # session-affinity header the broker sets, if the provider has one
    response_error: Callable[[bytes], dict | None] = no_response_error  # safe provider-specific classifications only
    prompt_bound: Callable[[str, bytes, object], int] | None = None
    prompt_bound_tokens: int | None = None
    # Adapter-owned additions to the upstream body, never accepted from a host.
    fixed_fields: dict = field(default_factory=dict, hash=False)

    def __post_init__(self):
        if self.fields.intersection(self.fixed_fields):
            raise ValueError('Fixed upstream fields must be outside the host allowlist')
        # The broker sets these itself; a provider must not let the host's values through.
        owned = {'authorization', 'x-api-key', 'content-length', 'accept-encoding', 'transfer-encoding', 'host',
                 *(h.lower() for h in (self.key_header, self.beta_header, self.affinity_header) if h)}
        clash = sorted({h.lower() for h in self.forward_headers} & owned)
        if clash:
            raise ValueError(f'forward_headers may not carry headers the broker sets: {", ".join(clash)}')

    def auth(self, key: str) -> tuple[str, str]:
        return (self.key_header, key) if self.key_header == 'x-api-key' else ('authorization', f'Bearer {key}')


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


def sse_event_kind(frame: bytes) -> str | None:
    """Classify a complete SSE event. Role, usage and heartbeat frames carry no model progress."""
    event_name = next((line[6:].strip() for line in reversed(frame.splitlines()) if line.startswith(b'event:')), None)
    if event_name == b'error':
        return 'error'
    if event_name == b'message_stop':
        return 'complete'
    document = next(_sse_documents(frame), b'')
    if document.strip() == b'[DONE]':
        return 'complete'
    event = next(response_events(document, strict=True), None)
    if event is None:
        return None
    if event.get('error') is not None or event.get('type') == 'error':
        return 'error'
    if event.get('finish_reason') or event.get('type') == 'message_stop':
        return 'complete'
    choices = event.get('choices')
    choices = [choice for choice in choices if isinstance(choice, dict)] if isinstance(choices, list) else []
    if any(choice.get('finish_reason') for choice in choices):
        return 'complete'
    delta = event.get('delta')
    if isinstance(delta, dict) and delta.get('stop_reason'):
        return 'complete'
    blocks = [event, delta, event.get('content_block'), *choices]
    blocks.extend(choice.get(key) for choice in choices for key in ('delta', 'message'))
    for block in blocks:
        if not isinstance(block, dict):
            continue
        if any(block.get(key) for key in ('text', 'content', 'thinking', 'reasoning', 'reasoning_content',
                                         'reasoning_details', 'tool_calls', 'partial_json')):
            return 'progress'
        if block.get('type') == 'tool_use' and block.get('name'):
            return 'progress'
    return None


def body_token_bound(_model: str, body: bytes, request: object) -> int:
    return len(body) + sum(IMAGE_TOKENS - len(data) for data in inline_images(request))


# Fields whose values are tool arguments or schemas, not content blocks.
# `source` is checked where it appears; `cache_control` carries its own unrelated `type`.
OPAQUE = frozenset({'input', 'arguments', 'input_schema', 'parameters', 'data', 'text', 'thinking', 'signature',
                    'source', 'cache_control'})


def canonical_bytes(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def usage_of(body: bytes) -> dict[str, int] | None:
    return token_usage(usage_events(body)) or None


def token_usage(events: Iterable[dict]) -> dict[str, int]:
    """Keep peak nonnegative token counts and flatten cache-creation details."""
    usage: dict[str, int] = {}
    for found in events:
        for key, value in found.items():
            if key.endswith('_tokens') and type(value) is int and value >= 0:
                usage[key] = max(usage.get(key, 0), value)
        nested = found.get('cache_creation')
        if 'cache_creation_input_tokens' not in found and isinstance(nested, dict) and all(
                type(value) is int and value >= 0 for value in nested.values()):
            total = sum(nested.values())
            usage['cache_creation_input_tokens'] = max(usage.get('cache_creation_input_tokens', 0), total)
    return usage


def _sse_documents(body: bytes):
    data = []
    for line in body.splitlines():
        if line.startswith(b'data:'):
            data.append(line[5:].removeprefix(b' '))
        elif not line and data:
            yield b'\n'.join(data)
            data.clear()
    if data:
        yield b'\n'.join(data)


def response_events(body: bytes, *, strict: bool = False):
    """Decode JSON objects or SSE frames, including usable data captured before a cut."""
    documents = (body,) if body.lstrip().startswith(b'{') else _sse_documents(body)
    for document in documents:
        if document.strip() == b'[DONE]':
            return
        try:
            event = json.loads(document, parse_float=Decimal)
        except (ValueError, ArithmeticError, RecursionError):
            if strict:
                return
            continue
        if isinstance(event, dict):
            yield event


def usage_events(body: bytes):
    """Every usage object, refusing malformed container shapes without assuming their types."""
    for event in response_events(body):
        for container in (event, event.get('message'), event.get('response')):
            found = container.get('usage') if isinstance(container, dict) else None
            if isinstance(found, dict) and found:
                yield found
                break
