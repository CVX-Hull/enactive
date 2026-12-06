"""Facts from current and indexed host traces: decisions, cost, tool calls and host-side events.

Dollars here are the configured-rate estimate of each response (`usage.cost.total`), the one figure every run
carries. The cost the provider reported, which the host counts toward the dollar limit, is not read.

Request ordinals are cumulative over the run's actors in directory order. They index
cumulative tokens and dollars. An operation is attributed to the last operation-creating
tool call that started at or before its creation time on the same actor.

The same pass builds the `tool_calls` and `requests` rows and derives events from
knowledge reads, refusals, evictions, custody stops and orderly run endings.
"""
from __future__ import annotations

from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass, field
import json
import math
from typing import Callable, Sequence

from harness.trace.projection import history_mode, history_summary

from .records import EventRow, RequestRow, ToolCallRow

from .sources import HostEvent, Operation, attempt_purpose, background_requests, is_delivered_exposure

CREATING_TOOLS = ('computer_input', 'computer_observe', 'player_handoff')
LARGE_REWRITE_CACHE_TOKENS = 30_000
UNCERTAIN_DELIVERY = ('partial', 'unknown')


def _number(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


@dataclass
class Request:
    key: str
    logical: str
    actor: str
    decision: int | None
    start_ms: float | None
    wall: float | None = None
    attempt: int = 1
    fetch_ms: float | None = None
    first_ms: float | None = None
    end_ms: float | None = None
    stop_reason: str | None = None
    usage_available: bool = False
    pre_dispatch_refusal: bool = False
    tokens: int | None = None
    dollars: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cache_read_tokens: int | None = None
    cache_write_tokens: float | None = None
    cache_write_dollars: float | None = None
    retry: bool = False
    retry_class: str | None = None
    aborted: bool = False
    manifest: bool = False
    rewrite_cause: str = 'unknown'

    role: str = 'player'

    @property
    def completed(self) -> bool:
        return self.role == 'player' and self.end_ms is not None and self.stop_reason in ('stop', 'toolUse') and not self.aborted

    @property
    def non_tool_stop(self) -> bool:
        return self.role == 'player' and self.stop_reason is not None and self.stop_reason != 'toolUse'


@dataclass
class ToolCall:
    actor: str
    index: int
    wall: float | None
    line: int
    decision: int | None
    tool: str
    arguments: dict
    request_id: str | None = None
    tool_call_id: str | None = None
    start_ms: float | None = None
    end_ms: float | None = None
    result: object | None = None
    result_bytes: int | None = None
    error: bool = False
    refused: bool = False
    finished: bool = False

    @property
    def history(self) -> dict | None:
        by = history_mode(self.tool, self.arguments)
        return history_summary(self.result, by)['history'] if by else None

    @property
    def operation_id(self) -> str | None:
        value = self.result.get('operation_id') if isinstance(self.result, dict) else None
        return value if isinstance(value, str) else None


@dataclass(frozen=True)
class DeliveryEvent:
    actor: str
    kind: str
    request_id: str | None
    text_bytes: int
    version: str | None


@dataclass
class HostFacts:
    actors: tuple[str, ...]
    requests: list[Request] = field(default_factory=list)
    calls: list[ToolCall] = field(default_factory=list)
    estimates: dict[str, list[int]] = field(default_factory=dict)
    refusals: list[HostEvent] = field(default_factory=list)
    evictions: list[HostEvent] = field(default_factory=list)
    controls: list[HostEvent] = field(default_factory=list)
    finishes: list[HostEvent] = field(default_factory=list)
    settles: dict[str, HostEvent] = field(default_factory=dict)
    manifests: dict[str, list[dict]] = field(default_factory=dict)
    omitted: dict[tuple[str, str], int] = field(default_factory=dict)
    images: dict[tuple[str, str], int] = field(default_factory=dict)  # images the conversation held, kept or omitted
    deliveries: list[DeliveryEvent] = field(default_factory=list)
    knowledge_delivery_events: int = 0
    knowledge_delivery_outcomes: Counter[str] = field(default_factory=Counter)
    applied_cuts: int = 0
    cuts_with_uncovered_field: int = 0
    uncovered_cuts: int = 0
    _starts: dict[str, list[tuple[float, int]]] = field(default_factory=dict)
    _prefix: dict[int, tuple[int, float]] = field(default_factory=dict)
    _keys: list[int] | None = None
    _walls: dict[str, list[float]] = field(default_factory=dict)

    @property
    def present(self) -> bool:
        return bool(self.requests)

    def accounting(self, operation: Operation) -> tuple[int | None, int | None, float | None]:
        """(decision, cumulative tokens, cumulative dollars) of the request that issued `operation`."""
        starts = self._starts.get(operation.actor)
        if not starts:
            return None, None, None
        at = bisect_right(self._walls[operation.actor], operation.created_wall) - 1
        if at < 0:
            return None, None, None
        decision = starts[at][1]
        tokens, dollars = self.cumulative(decision)
        return decision, tokens, dollars

    def cumulative(self, decision: int | None) -> tuple[int, float]:
        if decision is None:return 0, 0.0
        if not self._prefix:
            total_tokens, total_dollars = 0, 0.0
            for request in self.requests:
                total_tokens += request.tokens or 0
                total_dollars += request.dollars or 0.0
                if request.decision is not None:
                    self._prefix[request.decision] = (total_tokens, total_dollars)
        keys = sorted(self._prefix) if self._keys is None else self._keys
        self._keys = keys
        at = bisect_right(keys, decision) - 1
        return self._prefix[keys[at]] if at >= 0 else (0, 0.0)

    def tool_rows(self) -> list[ToolCallRow]:
        """One row per tool call: `ok`, `error` (the result flagged an error) or `refused` (never dispatched).
        A call still in flight, or cut off without a result, has no row yet."""
        rows = []
        for call in self.calls:
            if call.request_id is None or call.tool_call_id is None or not (call.finished or call.refused):
                continue
            status = 'refused' if call.refused else 'error' if call.error else 'ok'
            latency = call.end_ms - call.start_ms if call.start_ms is not None and call.end_ms is not None \
                and call.end_ms >= call.start_ms else None
            rows.append(ToolCallRow(call.request_id, call.tool_call_id, call.actor, call.decision, call.tool, status,
                latency, call.result_bytes, call.wall, call.operation_id))
        return rows

    def request_rows(self) -> list[RequestRow]:
        return [RequestRow(r.key, r.actor, r.wall, r.attempt, r.input_tokens, r.cache_read_tokens,
            None if r.cache_write_tokens is None else int(r.cache_write_tokens), r.output_tokens, r.dollars, r.retry_class,
            self.omitted.get((r.actor, r.key)), 'exact' if r.manifest else 'absent') for r in self.requests]


def _text(result: object) -> object | None:
    """The value a tool result carries: its full operation record where the model read a short result (a computer
    observe, input or handoff recorded with `structuredContent`), else the JSON of its first text part (every earlier
    trace, and each result the model reads whole)."""
    if isinstance(result, dict) and isinstance(result.get('structuredContent'), dict):
        return result['structuredContent']
    if not isinstance(result, dict) or not isinstance(result.get('content'), list):
        return None
    for part in result['content']:
        if isinstance(part, dict) and part.get('type') == 'text' and isinstance(part.get('text'), str):
            try:
                return json.loads(part['text'])
            except ValueError:
                return None
    return None


def _result_bytes(result: object) -> int | None:
    """UTF-8 size of the text a tool result adds to the player's context (image references excluded)."""
    if not isinstance(result, dict) or not isinstance(result.get('content'), list):
        return None
    return sum(len(part['text'].encode('utf-8')) for part in result['content']
        if isinstance(part, dict) and isinstance(part.get('text'), str))


def verified_pre_dispatch_refusal(fields: dict) -> bool:
    return (fields.get('cost_source') == 'pre-dispatch-refusal'
            and fields.get('upstream_dispatched') is False
            and fields.get('reported_cost_usd') == '0')


def complete_request(request: Request, event: HostEvent, *, response_cost=None) -> None:
    fields = event.fields
    request.end_ms = event.monotonic_ms
    request.stop_reason = fields.get('stop_reason')
    if verified_pre_dispatch_refusal(fields):
        request.pre_dispatch_refusal = True
    if response_cost is not None:
        request.dollars = response_cost(fields)
    usage = fields.get('usage')
    if fields.get('usage_available') is True and isinstance(usage, dict):
        request.usage_available = True
        request.tokens = int(sum(usage[k] for k in ('input', 'output', 'cacheRead', 'cacheWrite')
            if _number(usage.get(k))))
        cost = usage.get('cost') if isinstance(usage.get('cost'), dict) else {}
        if response_cost is None:  # the configured-rate estimate; the provider's reported cost is a separate field
            request.dollars = float(cost['total']) if _number(cost.get('total')) else None
        request.input_tokens = int(usage['input']) if _number(usage.get('input')) else None
        request.output_tokens = int(usage['output']) if _number(usage.get('output')) else None
        request.cache_read_tokens = int(usage['cacheRead']) if _number(usage.get('cacheRead')) else None
        request.cache_write_tokens = usage.get('cacheWrite') if _number(usage.get('cacheWrite')) else None
        request.cache_write_dollars = float(cost['cacheWrite']) if _number(cost.get('cacheWrite')) else None


def finish_call(call: ToolCall, event: HostEvent) -> None:
    fields = event.fields
    result = fields.get('result')
    call.finished = True
    call.end_ms = event.monotonic_ms
    call.error = isinstance(result, dict) and result.get('isError') is True
    by = history_mode(call.tool, call.arguments)
    if by:
        call.arguments = {'by': by}
        call.result = history_summary(result, by)
        call.error = call.result['history']['outcome'] == 'error'
    else:
        call.result = _text(result)
    call.result_bytes = _result_bytes(result)


def host_facts(actors: Sequence[str], host: dict[str, Sequence[HostEvent]], *,
               creating_tools: Sequence[str] = CREATING_TOOLS, response_cost=None) -> HostFacts:
    facts = HostFacts(tuple(actors))
    offset = 0
    for actor in actors:
        by_key: dict[str, Request] = {}
        by_logical: dict[str, Request] = {}
        attempts: dict[str, int] = {}
        ordinals: dict[str, int] = {}
        open_calls: dict[tuple[object, object], ToolCall] = {}
        retries: set[object] = set()
        classes: dict[object, str] = {}
        cut_requests: set[str] = set()
        manifest_omissions: dict[str, int] = {}
        calls = 0
        facts._starts[actor] = []
        facts.estimates[actor] = []
        facts.manifests[actor] = []

        def request_for(key: object) -> Request | None:
            return by_key.get(key) or by_logical.get(key)  # type: ignore[arg-type]

        events = host.get(actor, ())
        background = background_requests(events)
        for event in events:
            fields = event.fields
            kind = event.type
            receiving = fields.get('receiving_player_request_id') or fields.get('request_id')
            if receiving in background and (kind.startswith(('context-', 'tool-', 'knowledge-'))
                    or kind == 'provider-retry'):
                continue
            if kind == 'request-start':
                key = fields.get('request_id')
                logical = fields.get('logical_request_id') or key
                if not isinstance(key, str):
                    continue
                role = event.purpose or attempt_purpose(fields)
                if role == 'player' and logical not in ordinals:
                    ordinals[logical] = len(ordinals) + 1
                attempts[logical] = attempts.get(logical, 0) + 1
                request = Request(key, logical, actor, offset + ordinals[logical] if role == 'player' else None, event.monotonic_ms, event.wall,
                    attempts[logical], retry=key in retries, retry_class=classes.get(key), role=role)
                by_key[key] = by_logical[logical] = request
                facts.requests.append(request)
            elif kind == 'broker-refusal':
                if (request := by_key.get(fields.get('request_id'))) is not None:
                    request.aborted = True
                    request.retry_class = 'broker-refusal'
            elif kind == 'provider-retry':
                if fields.get('stage') == 'started':
                    # Emitted just before the retry attempt's own request-start.
                    retries.add(fields.get('request_id'))
                    if request_for(fields.get('request_id')) is not None:
                        request_for(fields.get('request_id')).retry = True
                elif fields.get('stage') == 'eligible' and isinstance(fields.get('retry_class'), str):
                    # The failed attempt carries the class; its own request-start is already recorded.
                    classes[fields.get('request_id')] = fields['retry_class']
                    failed = by_key.get(fields.get('request_id'))
                    if failed is not None:
                        failed.retry_class = fields['retry_class']
            elif kind == 'context-manifest':
                facts.manifests[actor].append(fields)
                request = by_key.get(fields.get('request_id'))
                if request is not None:
                    request.manifest = True
                    base_id = fields.get('base_request_id')
                    indexes = fields.get('omitted_image_indexes')
                    if isinstance(indexes, list):
                        manifest_omissions[request.key] = len(indexes)
                    elif 'omitted_image_indexes' not in fields:
                        if 'base_request_id' in fields and base_id is None:
                            manifest_omissions[request.key] = 0
                        elif isinstance(base_id, str) and base_id in manifest_omissions:
                            manifest_omissions[request.key] = manifest_omissions[base_id]
            elif kind in ('request-fetch-start', 'response-first-chunk', 'response-complete', 'abort'):
                request = request_for(fields.get('request_id'))
                if request is None:
                    continue
                if kind == 'request-fetch-start':
                    request.fetch_ms = event.monotonic_ms
                elif kind == 'response-first-chunk':
                    request.first_ms = event.monotonic_ms
                elif kind == 'abort':
                    request.aborted = True
                else:
                    complete_request(request, event, response_cost=response_cost)
            elif kind == 'tool-start':
                request = request_for(fields.get('request_id'))
                call = ToolCall(actor, calls, event.wall, event.line, request.decision if request else None,
                    str(fields.get('tool')), fields.get('arguments') if isinstance(fields.get('arguments'), dict) else {},
                    fields.get('request_id') if isinstance(fields.get('request_id'), str) else None,
                    fields.get('tool_call_id') if isinstance(fields.get('tool_call_id'), str) else None, event.monotonic_ms)
                calls += 1
                open_calls[(fields.get('request_id'), fields.get('tool_call_id'))] = call
                facts.calls.append(call)
                if call.tool in creating_tools and event.wall is not None and call.decision is not None:
                    facts._starts[actor].append((event.wall, call.decision))
            elif kind == 'tool-result':
                call = open_calls.pop((fields.get('request_id'), fields.get('tool_call_id')), None)
                if call is not None:
                    finish_call(call, event)
            elif kind == 'tool-refused':
                facts.refusals.append(event)
                call = open_calls.pop((fields.get('request_id'), fields.get('tool_call_id')), None)
                request = request_for(fields.get('request_id'))
                if call is None:
                    call = ToolCall(actor, calls, event.wall, event.line, request.decision if request else None,
                        str(fields.get('tool')), {}, fields.get('request_id') if isinstance(fields.get('request_id'), str) else None,
                        fields.get('tool_call_id') if isinstance(fields.get('tool_call_id'), str) else None, event.monotonic_ms)
                    calls += 1
                    facts.calls.append(call)
                call.refused = True
            elif kind == 'context-image-projection':
                if _number(fields.get('omitted_images')) and isinstance(fields.get('request_id'), str):
                    facts.omitted[(actor, fields['request_id'])] = int(fields['omitted_images'])
                if _number(fields.get('input_images')) and isinstance(fields.get('request_id'), str):
                    facts.images[(actor, fields['request_id'])] = int(fields['input_images'])
                if (_number(fields.get('omitted_images')) and fields['omitted_images'] > 0) or fields.get('blocked'):
                    facts.evictions.append(event)
            elif kind == 'context-estimate':
                if _number(fields.get('tokens')):
                    facts.estimates[actor].append(int(fields['tokens']))
            elif kind == 'knowledge-delivery':
                facts.knowledge_delivery_events += 1
                exposed = event.exposed or is_delivered_exposure(fields, background)
                outcome = fields.get('outcome', 'delivered' if exposed else None)
                if outcome in ('delivered', 'empty-suppressed', 'refused', 'undelivered'):
                    facts.knowledge_delivery_outcomes[outcome] += 1
                if exposed:
                    delivery = fields.get('kind')
                    receiving = fields.get('receiving_player_request_id')
                    if not isinstance(receiving, str):
                        receiving = fields.get('request_id')
                    text = fields.get('text')
                    version = fields.get('version')
                    facts.deliveries.append(DeliveryEvent(actor, delivery, receiving if isinstance(receiving, str) else None,
                        len(text.encode('utf-8')) if isinstance(text, str) else 0,
                        version if isinstance(version, str) and version else None))
            elif kind == 'knowledge-undelivered':
                facts.knowledge_delivery_events += 1
                facts.knowledge_delivery_outcomes['undelivered'] += 1
            elif kind == 'context-cut' and fields.get('outcome') in ('cut', 'applied'):
                if isinstance(fields.get('request_id'), str):
                    cut_requests.add(fields['request_id'])
                facts.applied_cuts += 1
                uncovered = fields.get('uncovered_turns')
                if type(uncovered) is int and uncovered >= 0:
                    facts.cuts_with_uncovered_field += 1
                    facts.uncovered_cuts += uncovered > 0
            elif kind == 'control-accepted':
                facts.controls.append(event)
            elif kind == 'player-finish':
                facts.finishes.append(event)
            elif kind == 'settled':
                facts.settles[actor] = event
        causes: dict[str, str] = {}
        previous_manifest = previous_projection = 0
        for request in by_key.values():
            if request.role != 'player':
                continue
            manifest = manifest_omissions.get(request.key)
            projection = facts.omitted.get((actor, request.key))
            before, after = (previous_manifest, manifest) if None not in (previous_manifest, manifest) else (
                previous_projection, projection)
            if request.key in cut_requests:
                request.rewrite_cause = 'cut'
            elif request.logical in causes:
                # The same logical request retries with the same projected context.
                request.rewrite_cause = causes[request.logical]
            elif before is not None and after is not None and after > before:
                request.rewrite_cause = 'eviction'
            causes[request.logical] = request.rewrite_cause
            previous_manifest, previous_projection = manifest, projection
        facts._starts[actor].sort()
        facts._walls[actor] = [wall for wall, _ in facts._starts[actor]]
        offset += len(ordinals)
    return facts


def returned_records(call: ToolCall) -> list[dict]:
    """Records a knowledge read returned, in their original order."""
    value = call.result
    if call.history is not None:
        return []
    if isinstance(value, dict) and isinstance(value.get('records'), list):
        return [n for n in value['records'] if isinstance(n, dict) and isinstance(n.get('id'), str)]
    return []


def returned_hits(call: ToolCall) -> list[dict]:
    """Compact query hits with a recorded string ID, in the order returned."""
    value = call.result
    if call.history is not None:
        return []
    if isinstance(value, dict) and isinstance(value.get('hits'), list):
        return [h for h in value['hits'] if isinstance(h, dict) and isinstance(h.get('id'), str)]
    return []


def record_ids(call: ToolCall) -> list[str]:
    """IDs of returned knowledge records or compact query hits."""
    return [row['id'] for row in returned_records(call) or returned_hits(call)]


def typed_text(call: ToolCall) -> list[str]:
    """What one input call typed: the `text` actions of `computer_input`, in order. Key presses are not text."""
    actions = call.arguments.get('actions') if call.tool == 'computer_input' else None
    return [a['text'] for a in actions if isinstance(a, dict) and a.get('type') == 'text'
        and isinstance(a.get('text'), str)] if isinstance(actions, list) else []


def frame_source(call: ToolCall) -> str | None:
    """The source ID of the frame a computer call returned, for a reader who goes on to view it."""
    source = call.result.get('source') if isinstance(call.result, dict) else None
    return source['source_id'] if isinstance(source, dict) and isinstance(source.get('source_id'), str) else None


def seq_resolver(walls: Sequence[tuple[int, float]]) -> Callable[[float | None], int]:
    """Map a wall time to the sequence of the last step at or before it (0 before the first)."""
    ordered = sorted(walls, key=lambda pair: pair[1])
    times = [wall for _, wall in ordered]

    def resolve(wall: float | None) -> int:
        if wall is None or not ordered:
            return ordered[0][0] if ordered else 0
        at = bisect_right(times, wall) - 1
        return ordered[at][0] if at >= 0 else ordered[0][0]
    return resolve


def host_events(facts: HostFacts, resolve: Callable[[float | None], int], *,
                extra_event_deriver: Callable[[HostFacts, Callable[[float | None], int]], list[EventRow]] | None = None
                ) -> list[EventRow]:
    """Core events that come from the host trace."""
    events: list[EventRow] = []
    for call in facts.calls:
        if call.tool in ('player_knowledge_read', 'player_knowledge_query') and call.finished and not call.error and not call.refused:
            seq = resolve(call.wall)
            events.append(EventRow(seq, seq, 'memory_read', 'harness', None, dict(actor=call.actor, tool=call.tool,
                record_ids=record_ids(call), call=call.index, **({'history': call.history} if call.history else {}))))
    if extra_event_deriver is not None:
        events.extend(extra_event_deriver(facts, resolve))
    for event in facts.refusals:
        seq = resolve(event.wall)
        events.append(EventRow(seq, seq, 'tool_refused', 'harness', None, dict(actor=event.actor,
            tool=event.fields.get('tool'), reason=event.fields.get('reason'), delivery=event.fields.get('delivery'))))
        if event.fields.get('delivery') in UNCERTAIN_DELIVERY:  # a custody fence: delivery of the refused call is unknown
            events.append(EventRow(seq, seq, 'custody_stop', 'harness', None, dict(actor=event.actor,
                cause='fence', tool=event.fields.get('tool'), delivery=event.fields.get('delivery'))))
    for event in facts.evictions:
        seq = resolve(event.wall)
        fields = event.fields
        events.append(EventRow(seq, seq, 'context_eviction', 'harness', None, dict(actor=event.actor,
            omitted_images=fields.get('omitted_images'), retained_images=fields.get('retained_images'),
            blocked=bool(fields.get('blocked')))))
    # run_end: a player finish, or an accepted orderly stop the actor never finished. Neither is a custody stop.
    finished = {e.actor for e in facts.finishes}
    for event in facts.finishes:
        seq = resolve(event.wall)
        orderly = any(c.actor == event.actor and c.fields.get('control_id') == event.fields.get('control_id')
            for c in facts.controls) if event.fields.get('control_id') else False
        events.append(EventRow(seq, seq, 'run_end', 'harness', None, dict(actor=event.actor,
            reason=event.fields.get('disposition'), control_id=event.fields.get('control_id'), orderly_stop=orderly)))
    for event in facts.controls:
        if event.actor not in finished:
            seq = resolve(event.wall)
            events.append(EventRow(seq, seq, 'run_end', 'harness', None, dict(actor=event.actor, reason='orderly_stop',
                control_id=event.fields.get('control_id'), orderly_stop=True)))
    return events
