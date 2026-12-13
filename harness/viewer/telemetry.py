"""Read-only projections of a run's host traces and curator spend (docs/contracts/spectator-view.md).

`read` parses every `actors/*/host.jsonl` with the one offline trace parser (`harness.evaluation.core.sources`) and
keeps only the bounded values the view routes show; the parse is cached per state of the trace files. Every file is
opened from the run directory down without following a symlink, and read up to the 16 MiB input limit. A run without
readable traces, or with one that is larger, a symlink or damaged, has no projection (`None`): nothing is guessed from a
trace this reader does not support.

Player dollars are the provider's own decimal text and curator dollars its proxy's, each summed exactly. The
configured-rate estimate is a separate field and never stands in for either.
"""
from __future__ import annotations

from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Context, Decimal
import io
import json
import math
import os
import re
from pathlib import Path
import sqlite3
import stat
import threading
from typing import Any

from jsonschema import Draft202012Validator

from harness.contracts import PLAYER_WORKING_STATE, SLEEP_CONSOLIDATION as SLEEP_SCHEMA, host_coverage_milestone
from harness.evaluation.core.host import HostFacts, ToolCall, host_facts
from harness.money import verified_pre_dispatch_refusal
from harness.evaluation.core.metrics import nearest_rank
from harness.evaluation.core.records import EvaluationError
from harness.evaluation.core.sources import (CURRENT_INPUTS, MANIFEST_SCHEMA, HOST_TELEMETRY, HostCursor, HostEvent,
    attempt_purpose, background_requests, is_delivered_exposure, read_host_tail, read_manifest)
from harness.jsonio import canonical, strict_loads
from harness.money import format_usd, is_canonical_usd, parse_usd
from harness.watch_terminal import MAX_SAFE_INT, actor_id_ordinal

from .catalog import ID_LIMIT, LIST_LIMIT, RunInfo
from .curator import FILE, component, opened_directory, read_file, read_rooted, rooted_entries, rooted_status

#: Sums are exact: no provider amount here approaches this many digits.
EXACT = Context(prec=200)
LABEL_LIMIT = 128
ENDPOINT_LIMIT = 50
TRIGGER_LIMIT = 10
MAX_POINTS = 2000
MAX_CUTS = 1000
SLEEP_DISPOSITIONS = frozenset(('published', 'abstained', 'rejected', 'failed'))
UNKNOWN_ENDPOINT = 'unknown'
#: `context-cut` outcomes as the host writes them, and as the view names them.
CUT_OUTCOMES = {'cut': 'applied', 'held-back': 'held_back', 'applied': 'applied'}
CUT_RESULTS = ('target', 'best_effort', 'rescue')
CUT_DETAIL_FIELDS = ('cut_result', 'cumulative_removed_turns', 'briefing_tokens', 'source_ids_count', 'uncovered_turns')
TAIL_NOTICE_KINDS = ('context-capacity', 'orderly_stop', 'premise-degraded', 'parked-recheck', 'resume-degraded',
                     'stall-detected', 'pre-cut-watermark', 'strategic-review', 'recurrence-cue')


def count(value: object) -> int | None:
    """A non-negative count; a whole-valued float is one too (the trace's numbers are JSON)."""
    if type(value) is int and value >= 0:
        return value
    return int(value) if type(value) is float and math.isfinite(value) and value >= 0 and value.is_integer() else None


def identifier(value: object, limit: int = ID_LIMIT) -> str | None:
    """An identifier is whole or absent; it is never shortened into another one."""
    return value if isinstance(value, str) and 0 < len(value) <= limit else None


def model_id(value: object) -> str | None:
    """A model slug may include one provider namespace."""
    value = identifier(value)
    return value if value and re.fullmatch(r'[a-zA-Z0-9][\w.:@-]*(?:/[a-zA-Z0-9][\w.:@-]*)?', value, re.ASCII) else None


def usd(value: object) -> Decimal | None:
    """Canonical decimal USD, bounded before conversion."""
    if not isinstance(value, str) or len(value) > 128 or not is_canonical_usd(value):
        return None
    amount = parse_usd(value)
    return amount if abs(amount.adjusted()) < 60 else None


def usd_sum(amounts: Iterable[Decimal]) -> Decimal:
    total = Decimal(0)
    for amount in amounts:
        total = EXACT.add(total, amount)
    return total


def usd_text(amount: Decimal) -> str:
    return format_usd(amount)


@dataclass(frozen=True)
class Response:
    actor: str
    line: int
    request_id: str
    wall: float | None
    purpose: str
    prompt_tokens: int | None
    input_tokens: int | None
    cache_read: int | None
    cache_write: int | None
    output_tokens: int | None
    reported_provider: str | None
    reported_usd: Decimal | None
    spent_usd: Decimal | None
    estimated_dollars: float | None
    applied_service_tier: str | None = None
    model: str | None = None
    provider: str | None = None


@dataclass(frozen=True)
class Mark:
    """A projected trace event with its actor, trace position and wall time."""
    actor: str
    actor_index: int
    line: int
    wall: float | None
    fields: dict


@dataclass
class HostProjection:
    actors: tuple[str, ...] = ()
    directories: dict[str, str] = field(default_factory=dict)  # `actors/NNN` directory name -> actor ID
    lines: dict[str, int] = field(default_factory=dict)        # actor ID -> its index in directory order
    actor_started: dict[str, float] = field(default_factory=dict)  # actor ID -> earliest recorded event wall time
    responses: list[Response] = field(default_factory=list)
    by_request: dict[tuple[str, str], Response] = field(default_factory=dict)
    calls: list[ToolCall] = field(default_factory=list)
    refusals: dict[tuple[str, str | None, str | None], str] = field(default_factory=dict)
    cuts: list[Mark] = field(default_factory=list)
    spend_reserves: list[Mark] = field(default_factory=list)
    tail_notice_events: int = 0
    tail_notice_kinds: Counter = field(default_factory=Counter)
    updates: list[Mark] = field(default_factory=list)
    briefings: list[Mark] = field(default_factory=list)
    deliveries: list[Mark] = field(default_factory=list)
    coverage_milestones: list[Mark] = field(default_factory=list)
    coverage_waits: list[dict] = field(default_factory=list)
    working_state_events: list[Mark] = field(default_factory=list)
    host_diagnostics: list[Mark] = field(default_factory=list)  # provider refusals and cut overflows, as recorded
    telemetry_versions: dict[str, int | None] = field(default_factory=dict)
    applied_tiers: dict[tuple[str, str], str] = field(default_factory=dict)
    logical_requests: dict[tuple[str, str], str] = field(default_factory=dict)
    settled: dict[str, dict] = field(default_factory=dict)
    starts: dict[str, Counter] = field(default_factory=dict)   # actor ID -> request starts by role
    unpriced: dict[str, Counter] = field(default_factory=dict)  # actor ID -> starts without a priced response, by role
    unmatched: dict[str, int] = field(default_factory=dict)    # actor ID -> responses that no start accounts for
    untraced: tuple[str, ...] = ()    # actor directories without a trace
    latest_version: str | None = None
    prices_recorded: bool = False     # some response carries a provider cost field; an older trace has none
    endpoints_recorded: bool = False  # likewise for the answering endpoint's label
    #: The plan's commit index, built once per projection (`working_state.commit_index`); a snapshot page reads it.
    commit_index: Any = None


def _tokens(usage: dict, key: str) -> int | None:
    return count(usage.get(key))


def _response(actor: str, event: HostEvent, tier: str | None, purpose: str) -> Response | None:
    f = event.fields
    request_id = identifier(f.get('request_id'))
    if request_id is None:
        return None
    usage = f.get('usage') if f.get('usage_available') is True and isinstance(f.get('usage'), dict) else {}
    parts = [_tokens(usage, key) for key in ('input', 'cacheRead', 'cacheWrite')]
    cost = usage.get('cost') if isinstance(usage.get('cost'), dict) else {}
    total = cost.get('total')
    reported = f.get('reported_cost_usd')
    if (f.get('cost_source') == 'pre-dispatch-refusal' or f.get('upstream_dispatched') is False
            ) and not verified_pre_dispatch_refusal(f):
        reported = None
    return Response(actor, event.line, request_id, event.wall, purpose,
        None if not usage or any(p is None for p in parts) else sum(parts), *parts, _tokens(usage, 'output'),
        identifier(f.get('reported_provider'), LABEL_LIMIT), usd(reported), usd(f.get('spent_usd')),
        float(total) if type(total) in (int, float) and math.isfinite(total) and total >= 0 else None, tier,
        model_id(f.get('model')), identifier(f.get('provider'), LABEL_LIMIT))


def cut_fields(f: dict) -> dict:
    triggers = f.get('triggers') if isinstance(f.get('triggers'), list) else []
    outcome = CUT_OUTCOMES.get(identifier(f.get('outcome')), 'unknown')
    applied = outcome == 'applied'
    result = f.get('cut_result') if applied else None
    return dict(request_id=identifier(f.get('request_id'), LABEL_LIMIT), outcome=outcome,
        reason=identifier(f.get('reason'), LABEL_LIMIT), knowledge_version=identifier(f.get('knowledge_version'), LABEL_LIMIT),
        covered_through_operation_id=identifier(f.get('covered_through_operation_id'), LABEL_LIMIT),
        available_turns=count(f.get('available_turns')), min_free=count(f.get('min_free')),
        triggers=[t for t in (identifier(v, LABEL_LIMIT) for v in triggers[:TRIGGER_LIMIT]) if t is not None],
        cut_result=result if result in CUT_RESULTS else None,
        **{key: count(f.get(key)) for key in ('tokens_before', 'tokens_after', 'images_before', 'images_after',
                                            'removed_turns', 'uncovered_turns')},
        **{key: count(f.get(key)) if applied else None for key in ('cumulative_removed_turns', 'briefing_tokens', 'source_ids_count')})


#: The rows of an update's text that state a difference; from an empty store the host writes `index` in their place.
DIFFERENCE = ('added', 'updated', 'removed')
DELTA_BUCKETS = ('corrections', 'state_changes', 'flag_changes', 'added_facts', 'claim_updates', 'article_changes')
SERVICE_TIERS = ('default', 'priority', 'flex')


def _preview(delta, buckets):
    preview = []
    for bucket in buckets:
        values = delta.get(bucket)
        if not isinstance(values, list):
            continue
        for value in values:
            if len(preview) == 12:
                return preview
            if not isinstance(value, dict):
                continue
            item = {key: value[key][:256] for key in ('id', 'state_key', 'old_id', 'reason', 'change', 'text', 'title', 'subject')
                    if isinstance(value.get(key), str)}
            readings = value.get('after', value.get('readings', value.get('before')))
            if isinstance(readings, list) and readings and isinstance(readings[0], dict):
                for key in ('text', 'subject'):
                    text = readings[0].get(key)
                    if isinstance(text, str):
                        item.setdefault(key, text[:256])
            if 'text' not in item and isinstance(value.get('lead'), str):
                item['text'] = value['lead'][:256]
            preview.append(dict(bucket=bucket, **item))
    return preview


def _delivery_delta(f):
    text = f.get('text')
    stated = None
    if isinstance(text, str):
        try:
            stated = json.loads(text.split('\n', 2)[1])
        except (ValueError, IndexError, RecursionError):
            pass
    if not isinstance(stated, dict):
        stated = f.get('delta')
    return stated if isinstance(stated, dict) else {}


def briefing_world_rows(data):
    world = data.get('world_situation')
    rows = world.get('rows') if isinstance(world, dict) else None
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []



def briefing_rows(data, article_ids, name):
    articles = set(i for i in article_ids if isinstance(i, str)) if isinstance(article_ids, list) else set()
    def is_article(row):
        if row.get('kind') in ('article', 'fact'):
            return row['kind'] == 'article'
        return 'lead' in row or (isinstance(row.get('id'), str) and row['id'] in articles)
    world = [row for row in briefing_world_rows(data) if is_article(row) == (name == 'leads')]
    rows = data.get(name)
    return world + [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else world


def briefing_printed_counts(f):
    printed = f.get('printed')
    if f.get('kind') != 'briefing' or not isinstance(printed, dict):
        return None

    def ids(value):
        return sum(isinstance(identity, str) for identity in value) if isinstance(value, list) else 0

    articles, pointers, groups = (printed.get(key) for key in ('article_fact_ids', 'read_ids', 'stale_premises'))
    groups = [group for group in groups if isinstance(group, dict)] if isinstance(groups, list) else []
    pointers = pointers if isinstance(pointers, dict) else {}
    return dict({key: ids(printed.get(key)) for key in ('world', 'world_compact', 'leads', 'index')},
        article_fact_ids=sum(map(ids, articles.values())) if isinstance(articles, dict) else 0,
        read_ids_world=ids(pointers.get('world')), read_ids_tactical=ids(pointers.get('tactical')),
        handbook=ids(printed.get('handbook')), stale_premises=len(groups),
        stale_dependents=sum(ids(group.get('dependent_ids')) for group in groups))


def delivery_fields(f, *, applied_requests, delivered, undelivered, logical_requests=None):
    delta = _delivery_delta(f)
    changes = delta.get('changes_since') if isinstance(delta.get('changes_since'), dict) else delta
    overflow = changes.get('overflow')
    omitted = count(overflow.get('omitted_count')) if isinstance(overflow, dict) else None
    modern = omitted is not None or changes.get('empty') is True or any(isinstance(changes.get(key), list) for key in DELTA_BUCKETS)
    buckets = DELTA_BUCKETS if modern else DIFFERENCE
    parsed = modern or any(isinstance(changes.get(key), list) for key in buckets)
    delta_counts = {key: len(changes[key]) if isinstance(changes.get(key), list) else 0 for key in buckets} if parsed else None
    out = update_fields(f, delta) if f.get('kind') == 'update' else {}
    receiving = identifier(f.get('receiving_player_request_id'))
    request_id = receiving or identifier(f.get('request_id'))
    logical_receiving = (logical_requests or {}).get(receiving, receiving) if receiving is not None else None
    outcome = identifier(f.get('outcome'), LABEL_LIMIT)
    if undelivered or outcome == 'undelivered':
        kind, outcome = 'undelivered', 'undelivered'
    elif outcome == 'empty-suppressed' or f.get('empty') is True or changes.get('empty') is True:
        kind, outcome = 'empty_suppressed', 'empty-suppressed'
    elif outcome == 'refused':
        kind = 'refused'
    elif f.get('kind') == 'briefing':
        post_cut = logical_receiving in applied_requests or f.get('briefing_kind') == 'cut'
        kind = 'post_cut_briefing' if post_cut else 'opening_briefing'
    else:
        kind = 'update'
    if delivered and outcome is None:
        outcome = 'delivered'

    world_rows = briefing_world_rows(delta) if f.get('kind') == 'briefing' else []

    def entries(name, ids_field, prose_field):
        ids = f.get(ids_field)
        if f.get('delivered_knowledge_schema') == CURRENT_INPUTS[1] and f.get('kind') == 'briefing' and delta:
            return len(briefing_rows(delta, ids if name == 'leads' else f.get('article_ids'), name))
        if world_rows and isinstance(ids, list):
            # Membership includes ID-only pins. Filed facts have no entry in index_ids.
            return len(ids)
        if isinstance(delta.get(name), list):
            return len(delta[name]) + sum(prose_field in row for row in world_rows)
        return len(ids) if isinstance(ids, list) else None

    leads, index = entries('leads', 'article_ids', 'lead'), entries('index', 'index_ids', 'index')
    printed = briefing_printed_counts(f)
    if printed is not None:
        leads, index = printed['leads'], printed['index']
    words = [f"{n} {key.replace('_', ' ')}" for key, n in (delta_counts or {}).items() if n] if modern else []
    if omitted:
        words.append(f'{omitted} omitted')
    if f.get('kind') == 'briefing' and kind in ('opening_briefing', 'post_cut_briefing'):
        briefing = [f'{n} {label}' for n, label in ((leads, 'leads'), (index, 'index entries')) if n is not None]
        if printed is not None:
            labels = {'world': 'world rows', 'world_compact': 'compact world rows', 'article_fact_ids': 'article facts',
                      'read_ids_world': 'world read pointers', 'read_ids_tactical': 'tactical read pointers',
                      'handbook': 'handbook hubs', 'stale_premises': 'stale premises', 'stale_dependents': 'stale dependents'}
            briefing.extend(f'{printed[key]} {label}' for key, label in labels.items() if printed[key])
        words = briefing + words
    reason = identifier(f.get('reason'), LABEL_LIMIT)
    fallback = {'opening_briefing': 'Opening briefing', 'post_cut_briefing': 'Post-cut briefing',
                'empty_suppressed': 'No substantive changes', 'refused': 'Delivery refused',
                'undelivered': 'Delivery did not reach the player', 'update': 'Knowledge update'}
    coverage = f.get('coverage') if isinstance(f.get('coverage'), dict) else {}
    return dict(out, kind=f['kind'], delivery_kind=kind, outcome=outcome, reason=reason, request_id=request_id,
        receiving_player_request_id=identifier(f.get('receiving_player_request_id')),
        knowledge_version=identifier(f.get('version'), LABEL_LIMIT), previous_version=identifier(f.get('previous_version'), LABEL_LIMIT),
        covered_step=count(coverage.get('last_step')), delta_counts=delta_counts, delta_preview=_preview(changes, buckets),
        leads_count=leads, index_count=index, printed_counts=printed,
        overflow_omitted_count=omitted if omitted is not None else 0 if parsed else None,
        summary=' · '.join(words) if words else out.get('summary') or fallback[kind])



def update_fields(f: dict, stated: dict) -> dict:
    """One newer version during play. The counts are those of the text the player received; a refused update, or one
    whose text does not parse, has unknown (null) counts, never zero."""
    counts: dict[str, int | None] = dict.fromkeys(DIFFERENCE)
    added_articles = added_facts = None
    from_empty = False
    if stated:
        from_empty = isinstance(stated.get('index'), list) and not any(isinstance(stated.get(k), list) for k in DIFFERENCE)
        rows = dict(added=stated['index'], updated=[], removed=[]) if from_empty else stated
        counts = {key: len(rows[key]) if isinstance(rows.get(key), list) else None for key in DIFFERENCE}
        if not from_empty and counts['added'] is not None and isinstance(f.get('article_ids'), list):
            articles = {v for v in f['article_ids'] if isinstance(v, str)}
            added_articles = sum(isinstance(r, dict) and isinstance(r.get('id'), str) and r['id'] in articles for r in rows['added'])
            added_facts = counts['added'] - added_articles
    if from_empty:
        words = [f"first version · {counts['added']} {'entry' if counts['added'] == 1 else 'entries'}"]
    elif added_articles is not None:
        words = [f"+{n} {noun}{'' if n == 1 else 's'}" for n, noun in ((added_articles, 'article'), (added_facts, 'fact')) if n]
    else:
        words = [f"+{counts['added']} added"] if counts['added'] else []
    words += [f'{sign}{counts[key]} {key}' for key, sign in (('updated', '~'), ('removed', '−')) if counts[key]]
    if not words and counts['added'] is not None:
        words = ['no entries changed']
    coverage = f.get('coverage') if isinstance(f.get('coverage'), dict) else {}
    return dict(knowledge_version=identifier(f.get('version')), previous_version=identifier(f.get('previous_version')),
        outcome=identifier(f.get('outcome')), reason=identifier(f.get('reason')),
        request_id=identifier(f.get('receiving_player_request_id')), added_count=counts['added'],
        updated_count=counts['updated'], removed_count=counts['removed'], added_articles=added_articles,
        added_facts=added_facts, covered_step=count(coverage.get('last_step')),
        summary=' · '.join(words) if words else None)


COMMIT_CAUSES = ('update_plan', 'cut', 'handoff', 'finish')
#: The tail-notice kinds about the working plan; the feed shows them beside the plan's commits.
PLAN_NOTICE_KINDS = TAIL_NOTICE_KINDS[2:]
MAX_STATE_BYTES = 16_384
SITUATION_MAX_BYTES = 1200
ITEM_TEXT_MAX_BYTES = 160
STATE_SCHEMA = json.loads((Path(__file__).resolve().parents[2] / 'schemas/player-working-state.schema.json').read_bytes())
STATE_VALIDATOR = Draft202012Validator(STATE_SCHEMA)


def _state_field_orders(schema):
    if isinstance(schema, dict):
        if schema.get('additionalProperties') is False and 'properties' in schema:
            yield tuple(schema['properties'])
        for value in schema.values():
            yield from _state_field_orders(value)
    elif isinstance(schema, list):
        for value in schema:
            yield from _state_field_orders(value)


STATE_FIELD_ORDERS = frozenset(
    order for fields in _state_field_orders(STATE_SCHEMA)
    for order in (fields, tuple(key for key in fields if key != 'abandon_when')))


def _ordered_state_fields(value):
    if isinstance(value, dict):
        return tuple(value) in STATE_FIELD_ORDERS and all(map(_ordered_state_fields, value.values()))
    if isinstance(value, list):
        return all(map(_ordered_state_fields, value))
    return type(value) is not float


def _ordinal(identity):
    suffix = identity[1:]
    return int(suffix) if len(suffix) <= 16 else MAX_SAFE_INT + 1


def _strictly_increasing(values):
    return all(left < right for left, right in zip(values, values[1:]))


def valid_state(state):
    """The persisted host state's canonical field and array order, uniqueness and semantic bounds."""
    if not (STATE_VALIDATOR.is_valid(state) and _ordered_state_fields(state)):
        return False
    rows = (*state['items'], *state['recent_closed'])
    ids = [row['id'] for row in rows]
    texts = [row['text'] for row in rows] + [
        text for item in state['items'] for key in ('ready_when', 'abandon_when') if (text := item.get(key)) is not None]
    active = sum(item['status'] == 'active' for item in state['items'])
    unchanged = state['active_unchanged_cuts']
    if not all(item['ready_when'] is not None and type(item['parked_at_cut']) is int
               and 0 <= item['parked_at_cut'] <= state['cut_count'] if item['status'] == 'parked'
               else item['parked_at_cut'] is None for item in state['items']):
        return False
    if not (len(ids) == len(set(ids)) and all(_ordinal(identity) < state['next_id'] for identity in ids)
            and state['cut_count'] <= state['revision'] and len(state['situation'].encode()) <= SITUATION_MAX_BYTES
            and (state['aim'] is None or len(state['aim'].encode()) <= 320)
            and active <= 1 and unchanged <= state['cut_count'] and (active or unchanged == 0)
            and all(text.strip() and len(text.encode()) <= ITEM_TEXT_MAX_BYTES for text in texts)):
        return False
    if (not _strictly_increasing([_ordinal(item['id']) for item in state['items']])
            or any(left['cut_age'] > right['cut_age'] for left, right in zip(state['recent_closed'], state['recent_closed'][1:]))):
        return False
    return all(
        _strictly_increasing([(ref['kind'], ref['id']) for ref in item['refs']])
        and all(_strictly_increasing([reading['id'] for reading in ref['stamp']['readings']])
                for ref in item['refs'] if 'stamp' in ref)
        for item in state['items'])


def digest(value):
    return value if isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) else None


def working_state_event(kind, f):
    """A recorded plan commit, a handoff or finish that seals the plan, or a tail notice about the plan, bounded to
    allowlisted identifiers and counts."""
    common = dict(event=kind, request_id=identifier(f.get('request_id')))
    if kind == 'working-state-commit':
        cause = f.get('cause')
        sha, commit = digest(f.get('state_sha256')), digest(f.get('commit_sha256'))
        ordinal = f.get('ordinal')
        if cause in COMMIT_CAUSES and sha is not None and commit is not None and type(ordinal) is int and ordinal >= 1:
            return dict(common, cause=cause, ordinal=ordinal, revision=ordinal,
                        working_state_sha256=sha, commit_sha256=commit,
                        tool_call_id=identifier(f.get('tool_call_id')))
    elif kind == 'tail-notice':
        kinds = f.get('kinds')
        plan = [k for k in PLAN_NOTICE_KINDS if isinstance(kinds, list) and k in kinds]
        if plan:
            return dict(common, kinds=plan, tokens=count(f.get('tokens')))
    elif kind in ('handoff', 'player-finish'):
        sha = digest(f.get('working_state_sha256'))
        if sha is not None:
            return dict(common, working_state_sha256=sha, context_id=identifier(f.get('context_id')),
                        tool_call_id=identifier(f.get('tool_call_id')))
    return None


HOST_DIAGNOSTIC_EVENTS = ('broker-refusal', 'provider-refusal', 'context-cut-overflow')
REFUSAL_CLASSES = ('credits-or-limit', 'moderation', 'auth', 'upstream-provider', 'unknown')


def host_diagnostic(kind, f):
    """A recorded `provider-refusal` or `context-cut-overflow`, bounded to identifiers and counts; no body, message or id list."""
    request = identifier(f.get('request_id'))
    if request is None:
        return None
    if kind == 'broker-refusal':
        return dict(event=kind, request_id=request, status=count(f.get('status')),
                    reason=identifier(f.get('code')), purpose=identifier(f.get('purpose')))
    if kind == 'provider-refusal':
        refusal = f.get('refusal_class')
        return dict(event=kind, request_id=request, status=count(f.get('status')), body_read=f.get('body_read') is True,
            stream_start_error=f.get('stream_start_error') is True, mid_stream_error=f.get('mid_stream_error') is True,
            refusal_class=refusal if refusal in REFUSAL_CLASSES else None,
            **{key: identifier(f.get(key), LABEL_LIMIT) for key in ('provider_name', 'error_type', 'error_code', 'provider_error_code', 'limit_source', 'reason')})
    overflow = f.get('overflow')
    if not isinstance(overflow, dict):
        return None
    read_ids = overflow.get('read_ids')
    return dict(event=kind, request_id=request, from_version=identifier(f.get('from_version'), 64), to_version=identifier(f.get('to_version'), 64),
        omitted_count=count(overflow.get('omitted_count')), read_id_count=len(read_ids) if isinstance(read_ids, list) else None)


def run_manifest(info):
    if info.run_dir is not None:
        try:
            value = read_manifest(info.run_dir)
        except (EvaluationError, OSError):
            return None
        if value.get('session') == info.session:
            return value
    return None


def bound_working_state(run_dir, parts, expected):
    """A canonical working state whose original bytes match the recorded digest."""
    if digest(expected) is None:
        return None
    state, snapshot, data = read_rooted(run_dir, *parts, maximum=MAX_STATE_BYTES + 1)
    if state != 'available' or snapshot['sha256'] != expected:
        return None
    try:
        value = strict_loads(data)
        encoded = canonical(value).encode('utf-8')
        if len(encoded) <= MAX_STATE_BYTES and data in (encoded, encoded + b'\n') and valid_state(value):
            return dict(value, working_state_sha256=expected)
    except (ValueError, RecursionError):
        pass
    return None


def working_state_input(run_dir, parts, bindings):
    expected = bindings.get('working-state.json') if isinstance(bindings, dict) else None
    return bound_working_state(run_dir, (*parts, 'working-state.json'), expected)


def state_metadata(state):
    if state is None:
        return None
    items = state['items']
    return dict(revision=state['revision'], cut_count=state['cut_count'], item_count=len(items),
        active_count=sum(item['status'] == 'active' for item in items),
        parked_count=sum(item['status'] == 'parked' for item in items),
        recent_closed_count=len(state['recent_closed']), working_state_sha256=state['working_state_sha256'])


def actor_input_bindings(run_dir, directory, actor, session, manifest_schema):
    if manifest_schema != MANIFEST_SCHEMA:
        return None
    parts = ('actors', directory)
    _, frozen = _document(read_rooted(run_dir, *parts, 'frozen.json'))
    if (isinstance(frozen, dict) and (frozen.get('schema'), frozen.get('actor_id'), frozen.get('session'))
            == (CURRENT_INPUTS[0], actor, session)):
        files = frozen.get('files')
        return files if isinstance(files, dict) else None
    return None


def actor_state_input(run_dir, directory, actor, session, manifest_schema):
    bindings = actor_input_bindings(run_dir, directory, actor, session, manifest_schema)
    return working_state_input(run_dir, ('actors', directory), bindings)


def actor_working_state(run_dir, directory, actor, session, manifest_schema):
    return state_metadata(actor_state_input(run_dir, directory, actor, session, manifest_schema))


def working_state_summary(info, host):
    manifest = run_manifest(info)
    if manifest is None or manifest['schema'] != MANIFEST_SCHEMA:
        return None
    events = host.working_state_events if host else []
    commits = [mark for mark in events if mark.fields['event'] == 'working-state-commit']
    terminal = next((mark for mark in reversed(events) if mark.fields['event'] == 'player-finish'), None)
    causes = Counter(mark.fields['cause'] for mark in commits)
    initial = state_metadata(working_state_input(info.run_dir, (), manifest.get('files')))
    return dict(schema=PLAYER_WORKING_STATE, initial=initial,
        latest=None if not commits else dict(**commits[-1].fields, actor=commits[-1].actor, wall_time=commits[-1].wall),
        final=None if terminal is None else dict(**terminal.fields, actor=terminal.actor, wall_time=terminal.wall),
        commits_count=len(commits), commits_by_cause={cause: causes[cause] for cause in COMMIT_CAUSES},
        plan_notices=sum(mark.fields['event'] == 'tail-notice' for mark in events))


def coverage_waits(actor, index, events, responses, *, is_last_actor: bool = True):
    """A held-back event starts a span. Ordinary requests extend it until the next cut or actor settlement."""
    waits, opening, requests, peak = [], None, {}, None
    prompts = {r.line: r.prompt_tokens for r in responses if r.purpose == 'player'}
    background = background_requests(events)
    request_peaks: dict[str, int] = {}
    for response in responses:
        if response.purpose == 'player' and response.prompt_tokens is not None:
            request_peaks[response.request_id] = max(request_peaks.get(response.request_id, 0), response.prompt_tokens)

    def finish(ending, ended_by):
        fields = opening.fields
        active = ended_by == 'trace_end'
        cut_request = identifier(ending.fields.get('request_id')) if ended_by == 'cut' else None
        end_request = cut_request or next(reversed(requests), None) or identifier(fields.get('request_id'))
        duration = max(0.0, ending.wall - opening.wall) if ending.wall is not None and opening.wall is not None else None
        waits.append(dict(id=f'wait:{index}:{opening.line}', actor=actor, actor_index=index, line=opening.line,
            reason=identifier(fields.get('reason'), LABEL_LIMIT), start_request_id=identifier(fields.get('request_id')),
            end_request_id=end_request, start_wall=opening.wall, end_wall=ending.wall, duration_seconds=duration,
            requests=len(requests), peak_tokens=peak, covered_through_operation_id=identifier(
                fields.get('covered_through_operation_id'), LABEL_LIMIT),
            knowledge_version=identifier(fields.get('knowledge_version'), LABEL_LIMIT),
            available_turns=count(fields.get('available_turns')), min_free=count(fields.get('min_free')),
            active=active, ended_by=ended_by, cut_request_id=cut_request, restore_possible=active))

    for event in events:
        fields = event.fields
        request_id = identifier(fields.get('request_id'))
        if event.type in ('settled', 'handoff') and opening is not None:
            finish(event, event.type)
            opening = None
            continue
        if event.type == 'context-cut' and request_id not in background:
            outcome = CUT_OUTCOMES.get(identifier(fields.get('outcome')))
            if outcome == 'held_back':
                edge = (fields.get('reason'), fields.get('covered_through_operation_id'))
                if opening is not None and edge == (opening.fields.get('reason'), opening.fields.get('covered_through_operation_id')):
                    continue
                if opening is not None:
                    finish(event, 'superseded')
                opening, requests = event, {}
                peak = count(fields.get('tokens_before'))
                continue
            if outcome == 'applied' and opening is not None:
                if request_id:
                    requests.setdefault(request_id, None)
                for tokens in (count(fields.get('tokens_before')), request_peaks.get(request_id)):
                    if tokens is not None:
                        peak = max(tokens, peak or 0)
                finish(event, 'cut')
                opening = None
        if opening is not None and request_id and request_id not in background:
            if event.type in ('request-start', 'response-complete'):
                requests.setdefault(request_id, None)
                tokens = prompts.get(event.line)
                if tokens is not None:
                    peak = max(tokens, peak or 0)
    if opening is not None:
        finish(events[-1], 'trace_end' if is_last_actor else 'handoff')
    return waits


def project(actors: list[tuple[str, str, tuple[HostEvent, ...]]], untraced: tuple[str, ...] = (), *,
            manifest_schema: str | None = None) -> HostProjection:
    """`actors` is (directory name, actor ID, events) in directory order; `untraced` names the directories without any."""
    out = HostProjection(tuple(a for _, a, _ in actors), {d: a for d, a, _ in actors},
        {a: index for index, (_, a, _) in enumerate(actors)}, untraced=untraced)
    facts: HostFacts = host_facts(out.actors, {a: events for _, a, events in actors})
    out.calls = facts.calls
    for index, (_, actor, events) in enumerate(actors):
        host_telemetry = (events[0].fields.get('telemetry_version')
            if events and events[0].type == 'host-start' and type(events[0].fields.get('telemetry_version')) is int else None)
        out.telemetry_versions[actor] = host_telemetry
        walls = [e.wall for e in events if e.wall is not None]
        if walls:
            out.actor_started[actor] = min(walls)
        background = background_requests(events)
        logical = {request: (identifier(e.fields.get('logical_request_id')) or request) for e in events
                   if e.type == 'request-start' if (request := identifier(e.fields.get('request_id'))) is not None
                   and request not in background}
        out.logical_requests.update({(actor, request): target for request, target in logical.items()})
        applied = {logical.get(request, request) for e in events if e.type == 'context-cut' and e.fields.get('outcome') in ('cut', 'applied')
                   if (request := identifier(e.fields.get('request_id'))) is not None}
        tiers = {request: e.fields['applied_service_tier'] for e in events if e.type == 'response-service-tier'
                 and e.fields.get('applied_service_tier') in SERVICE_TIERS
                 if (request := identifier(e.fields.get('request_id'))) is not None}
        out.applied_tiers.update({(actor, request): tier for request, tier in tiers.items()})
        actor_responses = []
        state_events = []
        # By request ID (None: not an identifier): attempts started, answered, and answered with a provider's price.
        started: Counter = Counter()
        answered: Counter = Counter()
        priced: Counter = Counter()
        for event in events:
            f = event.fields
            if manifest_schema == MANIFEST_SCHEMA and (meta := working_state_event(event.type, f)):
                state_events.append(Mark(actor, index, event.line, event.wall, meta))
            if event.type == 'request-start':
                started[identifier(f.get('request_id'))] += 1
            elif event.type == 'response-complete':
                out.prices_recorded |= 'reported_cost_usd' in f
                out.endpoints_recorded |= 'reported_provider' in f
                response = _response(actor, event, tiers.get(identifier(f.get('request_id'))), attempt_purpose(f))
                answered[None if response is None else response.request_id] += 1
                if response is not None:
                    priced[response.request_id] += response.reported_usd is not None
                    actor_responses.append(response)
                    out.responses.append(response)
                    out.by_request[(actor, response.request_id)] = response
            elif event.type == 'context-cut' and identifier(f.get('request_id')) not in background:
                fields = cut_fields(f)
                if manifest_schema == MANIFEST_SCHEMA:
                    fields.update({k: count(f.get(k)) if fields['outcome'] == 'applied' else None
                                   for k in ('working_state_revision', 'working_state_cut_count')})
                out.cuts.append(Mark(actor, index, event.line, event.wall, fields))
            elif event.type in HOST_DIAGNOSTIC_EVENTS and (diagnostic := host_diagnostic(event.type, f)) is not None:
                out.host_diagnostics.append(Mark(actor, index, event.line, event.wall, diagnostic))
                if event.type == 'broker-refusal' and diagnostic['reason'] == 'spend-reserve-reached' and diagnostic['purpose'] == 'player':
                    out.spend_reserves.append(Mark(actor, index, event.line, event.wall, dict(
                        actor_id=actor if f.get('actor_id') == actor else None,
                        request_id=diagnostic['request_id'], status=diagnostic['status'])))
            elif event.type == 'tail-notice':
                out.tail_notice_events += 1
                kinds = f.get('kinds')
                if isinstance(kinds, list):
                    out.tail_notice_kinds.update(kind for kind in kinds if kind in TAIL_NOTICE_KINDS)
            elif event.type == 'knowledge-coverage' and host_telemetry == HOST_TELEMETRY:
                if (milestone := host_coverage_milestone(f)) is not None and milestone['actor_id'] == actor:
                    request = milestone.get('request_id')
                    if request is None or request in started:
                        out.coverage_milestones.append(Mark(actor, index, event.line, milestone['milestone_wall'], milestone))
            elif event.type in ('knowledge-delivery', 'knowledge-undelivered') and f.get('kind') in ('update', 'briefing'):
                if (f.get('receiving_player_request_id') or f.get('request_id')) in background:
                    continue
                delivered = event.type == 'knowledge-delivery' and is_delivered_exposure(f, background)
                delivery = delivery_fields(f, applied_requests=applied, delivered=delivered,
                                           undelivered=event.type == 'knowledge-undelivered', logical_requests=logical)
                mark = Mark(actor, index, event.line, event.wall, delivery)
                out.deliveries.append(mark)
                if f['kind'] == 'update' and event.type == 'knowledge-delivery':
                    out.updates.append(mark)
                elif f['kind'] == 'briefing' and delivered:
                    out.briefings.append(mark)
                if delivered:
                    out.latest_version = delivery['knowledge_version'] or out.latest_version
            elif event.type == 'tool-refused':
                reason = identifier(f.get('reason'), 1024)
                if reason is not None:
                    out.refusals[(actor, identifier(f.get('request_id')), identifier(f.get('tool_call_id')))] = reason
            elif event.type == 'settled':
                out.settled[actor] = {key: f.get(key) for key in
                    ('requests', 'player_requests', 'spent_usd')}
        out.working_state_events.extend(state_events)
        out.coverage_waits.extend(coverage_waits(actor, index, events, actor_responses, is_last_actor=index == len(actors) - 1))
        out.starts[actor], out.unpriced[actor] = Counter(), Counter()
        for request_id, number in started.items():
            purpose = background.get(request_id, 'player')
            out.starts[actor][purpose] += number
            out.unpriced[actor][purpose] += max(0, number - priced[request_id])
        out.unmatched[actor] = sum(max(0, number - started[request_id]) for request_id, number in answered.items())
    return out


_lock = threading.Lock()
_cache: dict[Path, tuple[tuple, HostProjection | None]] = {}
CACHED_RUNS = 8


class Captured:
    """Bytes already read, in place of the path the trace parser opens."""

    def __init__(self, name: str, data: bytes) -> None:
        self.name, self.data = name, data

    def open(self, mode: str) -> io.BytesIO:
        return io.BytesIO(self.data)

    def __str__(self) -> str:
        return self.name


def _actor_directories(run_dir: Path) -> list[str]:
    """Every actor directory. A symlink counts as one, so that it is read, and refused, rather than passed over."""
    names = [name for name, status in rooted_entries(run_dir, 'actors')
             if stat.S_ISDIR(status.st_mode) or stat.S_ISLNK(status.st_mode)]
    return sorted(names, key=lambda name: actor_id_ordinal(name, error=EvaluationError))


def _state(status: Any) -> tuple | None:
    return None if status is None else (status.st_mode, status.st_ino, status.st_mtime_ns, status.st_size)


ANCHOR_BYTES = 256


@dataclass
class _Trace:
    """One actor trace as decoded so far: only bytes appended after `cursor.offset` are read again, after the
    `anchor` (the last bytes before it) confirms the trace was appended to rather than rewritten."""
    inode: tuple
    session: str
    cursor: HostCursor
    events: list[HostEvent]
    purposes: dict[str, str]
    provisional: HostEvent | None = None
    mtime_ns: int = 0
    anchor: bytes = b''


_traces: dict[tuple[Path, str], _Trace] = {}


def _advance_trace(info: RunInfo, run_dir: Path, name: str, status) -> _Trace:
    """The actor trace with any newly appended lines decoded, reading only the bytes after its cursor. An unchanged
    trace is not opened. A host only appends, so a trace whose inode changed, that shrank, whose bytes changed without
    growing, or whose anchor no longer matches was rewritten, and is decoded again from its start."""
    key = (run_dir, name)
    known = _traces.get(key)
    inode = (status.st_dev, status.st_ino)
    if known is not None and (known.inode != inode or known.session != info.session or status.st_size < known.cursor.offset
                              or (status.st_size == known.cursor.offset and status.st_mtime_ns != known.mtime_ns)):
        known = None
    if known is not None and status.st_size == known.cursor.offset:
        return known
    with opened_directory(run_dir, 'actors', name) as directory:
        fd = os.open(component('host.jsonl'), FILE, dir_fd=directory)
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise EvaluationError(f'actors/{name}/host.jsonl: unreadable')
        if known is not None and known.anchor:
            stream.seek(known.cursor.offset - len(known.anchor))
            if stream.read(len(known.anchor)) != known.anchor:
                known = None
        trace = known if known is not None else _Trace(inode, info.session, HostCursor(), [], {})
        tail = read_host_tail(stream, f'actors/{name}/host.jsonl', name, trace.cursor, session=info.session,
                              purposes=trace.purposes, size=status.st_size)
        start = max(0, tail.cursor.offset - ANCHOR_BYTES)
        stream.seek(start)
        anchor = stream.read(tail.cursor.offset - start)
    if tail.cursor.actor != name and (tail.cursor.count or tail.provisional is not None):
        raise EvaluationError(f'actors/{name}/host.jsonl: the trace belongs to another actor')
    trace.events.extend(tail.events)
    trace.cursor, trace.provisional, trace.mtime_ns, trace.anchor = tail.cursor, tail.provisional, status.st_mtime_ns, anchor
    _traces[key] = trace
    return trace


def _project_run(info: RunInfo, run_dir: Path, directories: list[str], statuses: dict) -> HostProjection | None:
    manifest = read_manifest(run_dir)
    if manifest.get('session') != info.session:
        raise EvaluationError(f'{run_dir}: manifest session differs from the evaluation record')
    actors, untraced = [], []
    for name in directories:
        status = statuses[name]
        if status is None or status.st_size == 0:
            _traces.pop((run_dir, name), None)
            untraced.append(name)
            continue
        if not stat.S_ISREG(status.st_mode):
            raise EvaluationError(f'actors/{name}/host.jsonl: unreadable')
        trace = _advance_trace(info, run_dir, name, status)
        events = (*trace.events, *((trace.provisional,) if trace.provisional is not None else ()))
        actors.append((name, name, events))
    return project(actors, tuple(untraced), manifest_schema=manifest['schema']) if actors else None


def read(info: RunInfo) -> HostProjection | None:
    """The run's host projection, or None when it has no trace this reader supports. Each actor trace is decoded
    incrementally: when one actor appends, only its appended bytes are read, and no other trace is opened. The
    projection is built once per state of the trace files: the page polls several routes that share it."""
    if info.run_dir is None:
        return None
    run_dir = info.run_dir
    with _lock:
        try:
            directories = _actor_directories(run_dir)
        except OSError:
            return None
        statuses = {name: rooted_status(run_dir, 'actors', name, 'host.jsonl') for name in directories}
        stamp = (_state(rooted_status(run_dir, 'manifest.json')), tuple((name, _state(statuses[name])) for name in directories))
        cached = _cache.get(run_dir)
        if cached is not None and cached[0] == (info.session, stamp):
            return cached[1]
        projection: HostProjection | None
        try:
            projection = _project_run(info, run_dir, directories, statuses)
        except (OSError, EvaluationError):
            for name in directories:
                _traces.pop((run_dir, name), None)
            projection = None
        _cache.pop(run_dir, None)
        _cache[run_dir] = ((info.session, stamp), projection)
        while len(_cache) > CACHED_RUNS:
            evicted = next(iter(_cache))
            _cache.pop(evicted)
            for key in [key for key in _traces if key[0] == evicted]:
                _traces.pop(key)
        return projection


# Steps as seen from the trace -----------------------------------------------------------------------

@dataclass(frozen=True)
class Step:
    seq: int
    operation_id: str
    actor: str
    wall: float | None
    decision: int | None
    game_time: int | None
    mode: str | None
    source_id: str | None


class Steps:
    """The run's evaluated steps: by operation, by actor-local ordinal, and by nearest wall time."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.rows = [Step(*row) for row in connection.execute(
            'SELECT seq, operation_id, actor, wall, decision, game_time, mode, source_id FROM steps ORDER BY seq')]
        self.by_operation = {s.operation_id: s for s in self.rows}
        self.by_seq = {s.seq: s for s in self.rows}
        placed = sorted((s.wall, s.seq) for s in self.rows if s.wall is not None)
        self._walls, self._seqs = [w for w, _ in placed], [q for _, q in placed]
        self._ordinals: dict[str, list[Step]] = {}

    def nearest(self, wall: float | None) -> Step | None:
        """The latest step at or before `wall`; None before the first, never a step that had not happened yet."""
        at = -1 if wall is None else bisect_right(self._walls, wall) - 1
        return self.by_seq[self._seqs[at]] if at >= 0 else None

    def ordinal(self, actor: str, number: int) -> Step | None:
        """An actor's `number`-th operation, in the order a trace numbers them (creation wall, operation ID)."""
        if actor not in self._ordinals:
            self._ordinals[actor] = sorted((s for s in self.rows if s.actor == actor),
                key=lambda s: (s.wall or 0.0, s.operation_id))
        rows = self._ordinals[actor]
        return rows[number - 1] if 1 <= number <= len(rows) else None


# Summary and telemetry ------------------------------------------------------------------------------

def endpoints(host: HostProjection) -> dict[str, int]:
    if not host.endpoints_recorded:
        return {}
    counts = Counter(r.reported_provider or UNKNOWN_ENDPOINT for r in host.responses)
    return dict(counts.most_common(ENDPOINT_LIMIT))


def latest_provider(host: HostProjection) -> str | None:
    """The endpoint that answered last, by the responses' own times."""
    if not host.responses or not host.endpoints_recorded:
        return None
    last = max(enumerate(host.responses),
        key=lambda item: (-math.inf if item[1].wall is None else item[1].wall, item[0]))[1]
    return last.reported_provider or UNKNOWN_ENDPOINT


def spend(host: HostProjection) -> dict:
    """Exact reported subtotals and observed usage gaps from the current telemetry."""
    reported = [response.reported_usd for response in host.responses if response.reported_usd is not None]
    starts = sum((value for value in host.starts.values()), Counter())
    unpriced = sum((value for value in host.unpriced.values()), Counter())
    gaps = sum(unpriced.values())
    settled = [usd(row.get('spent_usd')) for row in host.settled.values()]
    settled = [amount for amount in settled if amount is not None]
    complete = (not host.untraced and not gaps and not any(host.unmatched.values())
                and all(actor in host.settled for actor in host.actors))
    return dict(reported_cost_usd=usd_text(usd_sum(reported)) if reported else None,
        spent_usd=usd_text(usd_sum(settled)) if settled else None,
        player_requests=starts['player'], unpriced_requests=gaps,
        spend_complete=complete if host.prices_recorded else None)


def token_summary(host: HostProjection) -> dict:
    """Player prompt sizes and the cache share of every priced prompt."""
    prompts = [r.prompt_tokens for r in host.responses if r.purpose == 'player' and r.prompt_tokens is not None]
    used = [r for r in host.responses if r.prompt_tokens is not None]
    def share(responses):
        total = sum(r.prompt_tokens for r in responses)
        return sum(r.cache_read or 0 for r in responses) / total if total else None

    return dict(latest_prompt_tokens=prompts[-1] if prompts else None,
        p50_prompt_tokens=int(nearest_rank(prompts, .5)) if prompts else None,
        max_prompt_tokens=max(prompts) if prompts else None,
        cache_hit_share=share(used))


def tail_notice_summary(host: HostProjection | None) -> dict:
    return dict(count=host.tail_notice_events if host is not None else 0,
        by_kind={kind: host.tail_notice_kinds[kind] if host is not None else 0 for kind in TAIL_NOTICE_KINDS})


def service_tiers(host):
    player = [r.applied_service_tier for r in host.responses if r.purpose == 'player' and r.applied_service_tier] if host else []
    return dict(player=dict(Counter(player)), latest_player_tier=player[-1] if player else None)


def delivery_summary(host):
    totals = Counter(mark.fields['delivery_kind'] for mark in host.deliveries)
    return dict(total=len(host.deliveries), briefings=totals['opening_briefing'] + totals['post_cut_briefing'],
                post_cut_briefings=totals['post_cut_briefing'], updates=totals['update'],
                empty_suppressed=totals['empty_suppressed'], refused=totals['refused'], undelivered=totals['undelivered'],
                latest_version=host.latest_version)


def wait_summary(waits):
    return dict(count=len(waits), active_count=sum(w['active'] for w in waits),
        longest_seconds=max((w['duration_seconds'] for w in waits if w['duration_seconds'] is not None), default=None),
        total_requests=sum(w['requests'] for w in waits),
        peak_tokens=max((w['peak_tokens'] for w in waits if w['peak_tokens'] is not None), default=None),
        latest=waits[-1] if waits else None)


def summary(host: HostProjection | None) -> dict | None:
    if host is None:
        return None
    applied = [c for c in host.cuts if c.fields['outcome'] == 'applied']
    latest = None
    if applied:
        mark = applied[-1]
        latest = dict({key: mark.fields[key] for key in ('request_id', 'knowledge_version', 'tokens_before', 'tokens_after',
            'images_before', 'images_after', 'removed_turns', 'triggers', *CUT_DETAIL_FIELDS)}, wall_time=mark.wall)
        for key in ('working_state_revision', 'working_state_cut_count'):
            if mark.fields.get(key) is not None:
                latest[key] = mark.fields[key]
    by_result = Counter(mark.fields['cut_result'] for mark in applied)
    reserve = host.spend_reserves[-1] if host.spend_reserves else None
    return dict(**spend(host), telemetry_version=next(iter(host.telemetry_versions.values()), None), response_by_endpoint=endpoints(host), latest_provider=latest_provider(host),
        context_cuts=dict(applied=len(applied), held_back=sum(c.fields['outcome'] == 'held_back' for c in host.cuts),
            latest=latest, uncovered_cuts=sum((mark.fields['uncovered_turns'] or 0) > 0 for mark in applied),
            uncovered_turns_total=sum(mark.fields['uncovered_turns'] or 0 for mark in applied), by_result={result: by_result[result] for result in CUT_RESULTS}),
        spend_reserve_reached=dict(count=len(host.spend_reserves),
            latest=None if reserve is None else dict(actor=reserve.actor, wall_time=reserve.wall, **reserve.fields)),
        tail_notices=tail_notice_summary(host),
        knowledge_updates=dict(count=sum(u.fields['outcome'] == 'delivered' for u in host.updates), latest_version=host.latest_version),
        coverage_waits=wait_summary(host.coverage_waits), knowledge_deliveries=delivery_summary(host),
        service_tiers=service_tiers(host), token_summary=token_summary(host))


def _kept(total: int, always: set[int]) -> list[int]:
    """At most `MAX_POINTS` indexes: an even stride, with the points a marker needs and the last one kept."""
    if total <= MAX_POINTS:
        return list(range(total))
    stride = math.ceil(total / (MAX_POINTS // 2))
    chosen = set(range(0, total, stride)) | {total - 1}
    for index in sorted(always):
        if len(chosen) >= MAX_POINTS:
            break
        chosen.add(index)
    return sorted(chosen)


def commit_history(host: HostProjection | None, after: int, limit: int) -> dict:
    marks = [mark for mark in host.working_state_events if mark.fields['event'] == 'working-state-commit'] if host else []
    return dict(items=[dict(actor=mark.actor, line=mark.line, wall=mark.wall, **mark.fields) for mark in marks[after:after + limit]],
        next=after + limit if after + limit < len(marks) else None, total=len(marks))


def telemetry(info: RunInfo, connection: sqlite3.Connection) -> dict:
    from . import curator_ops

    host = read(info)
    steps = Steps(connection)

    def seq(wall: float | None) -> int | None:
        step = steps.nearest(wall)
        return None if step is None else step.seq

    cuts: list[dict] = []
    waits: list[dict] = []
    reserves = host.spend_reserves if host is not None else []
    if host is not None:
        rows = [dict(request_id=r.request_id, actor=r.actor, seq=seq(r.wall), wall=r.wall, prompt_tokens=r.prompt_tokens,
            cache_read=r.cache_read, cache_write=r.cache_write, output_tokens=r.output_tokens,
            reported_provider=r.reported_provider, reported_cost_usd=None if r.reported_usd is None else usd_text(r.reported_usd),
            estimated_dollars=r.estimated_dollars, purpose=r.purpose, applied_service_tier=r.applied_service_tier) for r in host.responses]
        # A request that was retried answers more than once; a cut belongs to its first answer.
        position: dict[tuple[str, str], int] = {}
        for index, r in enumerate(host.responses):
            position.setdefault((r.actor, r.request_id), index)
        cuts = [dict(**mark.fields, index=position.get((mark.actor, mark.fields['request_id'])),
            seq=seq(mark.wall)) for mark in host.cuts]
        waits = [dict(wait, start_index=position.get((wait['actor'], wait['start_request_id'])),
            end_index=position.get((wait['actor'], wait['end_request_id'])),
            start_seq=seq(wait['start_wall']), end_seq=seq(wait['end_wall'])) for wait in host.coverage_waits]
        money, by_endpoint = spend(host), endpoints(host)
    else:
        rows = []
        for request_id, actor, wall, tokens, cache_read, cache_write, output, dollars in connection.execute(
                'SELECT request_id, actor, wall, input_tokens, cache_read, cache_write, output_tokens, dollars FROM requests ORDER BY rowid'):
            known = [tokens, cache_read, cache_write]
            rows.append(dict(request_id=request_id, actor=actor, seq=seq(wall), wall=wall,
                prompt_tokens=None if any(v is None for v in known) else sum(known), cache_read=cache_read, cache_write=cache_write,
                output_tokens=output, reported_provider=None, reported_cost_usd=None, estimated_dollars=dollars,
                purpose=None, applied_service_tier=None))
        money, by_endpoint = {}, {}
    marked = {c['index'] + offset for c in cuts if c['index'] is not None and c['outcome'] == 'applied'
        for offset in (-1, 0) if c['index'] + offset >= 0}
    def cost(row):
        reported = usd(row['reported_cost_usd'])
        estimate = row['estimated_dollars']
        return reported if reported is not None else Decimal(str(estimate)) if estimate is not None else Decimal(-1)

    top = sorted(range(len(rows)), key=lambda i: cost(rows[i]), reverse=True)[:15]
    top_costliest = [dict(index=i, **rows[i]) for i in top if cost(rows[i]) >= 0]
    handoffs = [dict(actor=row['actor'], index=i, seq=row['seq'], wall=row['wall'])
                for i, row in enumerate(rows[1:], 1) if row['actor'] != rows[i - 1]['actor']]
    marked.update(wait[key] for wait in waits for key in ('start_index', 'end_index') if wait[key] is not None)
    marked.update(handoff['index'] for handoff in handoffs)
    kept = _kept(len(rows), marked)
    index = curator_ops.index(info)
    curator = index.spend or {}
    sessions = [dict({key: row[key] for key in ('label', 'session_id', 'session_kind', 'started_wall',
                'wall_seconds', 'cost_usd', 'settled')}, seq=seq(row['started_wall'])) for row in index.rows[-curator_ops.MAX_SESSIONS:]]
    working_state_total = sum(mark.fields['event'] == 'working-state-commit' for mark in host.working_state_events) if host else 0
    working_state = commit_history(host, max(0, working_state_total - LIST_LIMIT), LIST_LIMIT)
    return dict(source='host_trace' if host is not None else 'evaluation_record',
        requests=[dict(index=i, **rows[i]) for i in kept], requests_total=len(rows), requests_omitted=len(rows) - len(kept),
        top_costliest=top_costliest, coverage_waits=waits[-MAX_CUTS:], coverage_waits_omitted=max(0, len(waits) - MAX_CUTS),
        curator_sessions=sessions, handoffs=handoffs[-MAX_CUTS:], service_tiers=service_tiers(host),
        cuts=cuts[-MAX_CUTS:], cuts_omitted=max(0, len(cuts) - MAX_CUTS), response_by_endpoint=by_endpoint,
        spend_reserve_reached=[dict(actor=mark.actor, seq=seq(mark.wall), wall=mark.wall, **mark.fields)
            for mark in reserves[-MAX_CUTS:]],
        spend_reserve_reached_omitted=max(0, len(reserves) - MAX_CUTS), tail_notices=tail_notice_summary(host),
        working_state_events=working_state['items'],
        host_diagnostics=[dict(actor=mark.actor, line=mark.line, seq=seq(mark.wall), wall=mark.wall, **mark.fields) for mark in (host.host_diagnostics if host else [])[-MAX_CUTS:]],
        host_diagnostics_omitted=max(0, len(host.host_diagnostics) - MAX_CUTS) if host else 0,
        working_state_events_omitted=max(0, working_state_total - LIST_LIMIT),
        spend=dict(player_reported_usd=money.get('reported_cost_usd'), player_estimated_usd=info.dollars,
            spend_complete=money.get('spend_complete'), unpriced_requests=money.get('unpriced_requests'),
            curator_spent_usd=curator.get('spent_usd'), curator_spend_complete=curator.get('spend_complete'),
            curator_sessions_settled=curator.get('sessions_settled'), curator_sessions_total=curator.get('sessions_total')))


# Curator spend ---------------------------------------------------------------------------------------

def _document(read: tuple) -> tuple[str, Any]:
    """(status, the JSON value) of a file read; `malformed` where its bytes are not JSON."""
    state, _, data = read
    if state != 'available':
        return state, None
    try:
        return state, json.loads(data.decode('utf-8'))
    except (ValueError, UnicodeError, RecursionError):
        return 'malformed', None


def curator_spend(info: RunInfo) -> dict | None:
    from .curator_ops import curator_spend as spend

    return spend(info)


def _sleep_text(value, limit=ID_LIMIT):
    text = identifier(value, limit)
    return text if text is not None and '/' not in text and chr(92) not in text else None


def _sleep_digest(value) -> bool:
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value, re.ASCII) is not None


def _sleep_hex(value) -> bool:
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{32}', value, re.ASCII) is not None


def _finite_nonneg(value) -> bool:
    """True for a strict int >= 0 within IEEE-754 finite range, or finite float >= 0 (never OverflowError)."""
    if type(value) is int:
        return 0 <= value <= 10 ** 300
    return type(value) is float and math.isfinite(value) and value >= 0


def _sleep_wall(value) -> bool:
    return _finite_nonneg(value)


def _sleep_range(value, *, empty: bool) -> list | None:
    """An inclusive `[first, last]` pair of positive JS-safe integers; an attempt range may be empty (`last == first - 1`)."""
    if (not isinstance(value, list) or len(value) != 2
            or not all(type(item) is int and 0 <= item <= MAX_SAFE_INT for item in value)
            or value[0] < 1 or value[1] < value[0] - (1 if empty else 0)):
        return None
    return list(value)


TOKEN_COUNTS = ('wake_foreground_tokens', 'sleep_tokens', 'sleep_attempts', 'sleep_retries', 'sleep_rejections',
                'rsi_tax_budget_tokens')
TOKEN_FLAGS = ('wake_usage_complete', 'sleep_usage_complete')


def _sleep_tokens(value) -> dict | None:
    if (not isinstance(value, dict)
            or not all(type(value.get(key)) is int and 0 <= value[key] <= MAX_SAFE_INT for key in TOKEN_COUNTS)
            or not all(type(value.get(key)) is bool for key in TOKEN_FLAGS)):
        return None
    limit = value.get('rsi_tax_limit_ratio')
    if type(limit) is not float or not math.isfinite(limit) or not 0 < limit < 1:
        return None
    if 'rsi_tax_ratio' not in value:
        return None
    ratio = value['rsi_tax_ratio']
    if ratio is not None and not _finite_nonneg(ratio):
        return None
    if type(value.get('rsi_tax_within_budget')) is not bool:
        return None
    return {key: value[key] for key in (*TOKEN_COUNTS, *TOKEN_FLAGS)} | dict(
        rsi_tax_limit_ratio=limit, rsi_tax_ratio=ratio, rsi_tax_within_budget=value['rsi_tax_within_budget'])


def _sleep_projection(value) -> dict | None:
    """The bounded projection of a `sleep-consolidation/2` summary, or None where any field breaks the contract.

    A summary refused before Sleep began (its launch claim was superseded or fenced) has no `sleep_id` and no
    `tokens`; every other summary carries both."""
    if (not isinstance(value, dict) or value.get('schema') != SLEEP_SCHEMA
            or not isinstance(value.get('disposition'), str) or value['disposition'] not in SLEEP_DISPOSITIONS):
        return None
    session, reason = value.get('session'), value.get('reason')
    if not _sleep_hex(session) or (reason is not None and _sleep_text(reason) is None):
        return None
    segment = value.get('wake_segment')
    if not isinstance(segment, dict) or segment.get('session') != session or not _sleep_hex(segment.get('segment_id')):
        return None
    ops, attempts = _sleep_range(segment.get('op_seq_range'), empty=False), _sleep_range(segment.get('attempt_range'), empty=True)
    if ops is None or attempts is None:
        return None
    if not all(value.get(key) is None or _sleep_digest(value[key]) for key in ('notes_base', 'notes_sha256', 'pinned_inputs_sha256')):
        return None
    spend_usd = value.get('spend_usd', False)
    if spend_usd is not None and not is_canonical_usd(spend_usd):
        return None
    if not all(_sleep_wall(value.get(key)) for key in ('started_wall', 'ended_wall')) or value['ended_wall'] < value['started_wall']:
        return None
    sleep_id = value.get('sleep_id')
    if sleep_id is None:
        if value['disposition'] != 'rejected' or value.get('tokens') is not None:
            return None
        tokens, cursor = None, None
    else:
        tokens, cursor = _sleep_tokens(value.get('tokens')), value.get('notes_cursor_before')
        if not _sleep_hex(sleep_id) or tokens is None or type(cursor) is not int or not 0 <= cursor <= MAX_SAFE_INT:
            return None
    return dict(sleep_id=sleep_id, disposition=value['disposition'], reason=reason,
        wake_segment=dict(segment_id=segment['segment_id'], session=session, op_seq_range=ops, attempt_range=attempts),
        notes=dict(base_sha256=value.get('notes_base'), cursor_before=cursor, published_sha256=value.get('notes_sha256')),
        pinned_inputs_sha256=value.get('pinned_inputs_sha256'), tokens=tokens, spend_usd=spend_usd,
        started_wall=value['started_wall'], ended_wall=value['ended_wall'])


def sleep_consolidation(info: RunInfo, path: Path | None) -> dict:
    """The configured Sleep consolidation summary, for a run whose session its closed Wake segment belongs to. Sleep
    writes outside every run package; no filesystem path is projected."""
    blank = dict(source_status='not_configured', sleep_id=None, disposition=None, reason=None, wake_segment=None,
        notes=None, pinned_inputs_sha256=None, tokens=None, spend_usd=None, started_wall=None, ended_wall=None)
    if path is None:
        return blank
    state, value = _document(read_file(path))
    if state != 'available':
        return dict(blank, source_status=state)
    projected = _sleep_projection(value)
    if projected is None:
        return dict(blank, source_status='unsupported')
    if info.session != projected['wake_segment']['session']:
        return dict(blank, source_status='other_run')
    return dict(source_status='available', **projected)
