"""Read-only projections of a run's host traces and curator spend (docs/contracts/spectator-view.md).

`read` parses every `actors/*/host.jsonl` with the one offline trace parser (`harness.evaluation.core.sources`) and
keeps only the bounded values the view routes show; the parse is cached per state of the trace files. Every file is
opened from the run directory down without following a symlink, and read up to the 16 MiB input limit. A run without
readable traces, or with one that is larger, a symlink or damaged, has no projection (`None`): nothing is guessed from a
trace this reader does not support.

Player, reflection and recall dollars are the provider's own decimal text and curator dollars its proxy's, each summed exactly. The
configured-rate estimate is a separate field and never stands in for either.
"""
from __future__ import annotations

from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Context, Decimal, InvalidOperation
import io
import json
import math
import re
from pathlib import Path
import sqlite3
import stat
import threading
from typing import Any

from jsonschema import Draft202012Validator

from harness.evaluation.core.host import HostFacts, ToolCall, host_facts
from harness.evaluation.core.metrics import nearest_rank
from harness.evaluation.core.records import EvaluationError
from harness.evaluation.core.sources import (AGENDA_MANIFEST_SCHEMA, BOARD_MANIFEST_SCHEMAS, HOST_TELEMETRY, INPUTS_BY_MANIFEST, HostEvent,
    archive_entry, attempt_purpose, background_requests, is_delivered_exposure, read_host, read_manifest)
from harness.jsonio import canonical, strict_loads

from .catalog import ID_LIMIT, LIST_LIMIT, RunInfo
from .curator import read_file, read_rooted, rooted_entries, rooted_status

#: Sums are exact: no provider amount here approaches this many digits.
EXACT = Context(prec=200)
LABEL_LIMIT = 128
ENDPOINT_LIMIT = 50
TRIGGER_LIMIT = 10
MAX_POINTS = 2000
MAX_CUTS = 1000
SLEEP_SCHEMA = 'sleep-consolidation/1'
SLEEP_DISPOSITIONS = frozenset(('published', 'abstained', 'rejected', 'failed'))
SLEEP_SETTLEMENT_STATES = frozenset(('settled', 'pending', 'not_charged', 'unsettled'))
UNKNOWN_ENDPOINT = 'unknown'
#: `context-cut` outcomes as the host writes them, and as the view names them.
CUT_OUTCOMES = {'cut': 'applied', 'held-back': 'held_back', 'applied': 'applied'}
CUT_RESULTS = ('target', 'best_effort', 'rescue')
CUT_DETAIL_FIELDS = ('cut_result', 'cumulative_removed_turns', 'briefing_tokens', 'source_ids_count', 'uncovered_turns')
RESERVE_AMOUNTS = ('spent_usd', 'spend_limit_usd', 'finish_reserve_usd', 'unpriced_bound_usd')
TAIL_NOTICE_KINDS = ('context-capacity', 'host-timeout', 'spend-limit')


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
    """A finite, non-negative decimal written as text, as the host and the proxy write it."""
    if not isinstance(value, str) or len(value) > 128:
        return None
    try:
        amount = Decimal(value)
    except InvalidOperation:
        return None
    if not (amount.is_finite() and amount >= 0 and abs(amount.adjusted()) < 60):
        return None
    return Decimal(0) if amount == 0 else amount


def usd_sum(amounts: Iterable[Decimal]) -> Decimal:
    total = Decimal(0)
    for amount in amounts:
        total = EXACT.add(total, amount)
    return total


def usd_text(amount: Decimal) -> str:
    """Plain decimal digits without an exponent or trailing zeros (`0E-7` is `0`)."""
    text = format(amount, 'f')
    return text.rstrip('0').rstrip('.') if '.' in text else text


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
    coverage_waits: list[dict] = field(default_factory=list)
    agenda_events: list[Mark] = field(default_factory=list)
    working_state_events: list[Mark] = field(default_factory=list)
    host_diagnostics: list[Mark] = field(default_factory=list)  # provider refusals and cut overflows, as recorded
    reflections: dict[tuple[str, str], dict] = field(default_factory=dict)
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
    return Response(actor, event.line, request_id, event.wall, purpose,
        None if not usage or any(p is None for p in parts) else sum(parts), *parts, _tokens(usage, 'output'),
        identifier(f.get('reported_provider'), LABEL_LIMIT), usd(f.get('reported_cost_usd')), usd(f.get('spent_usd')),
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
AGENDA_SCHEMA = 'player-agenda-continuation/1'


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
    world = [row for row in briefing_world_rows(data)
             if ('lead' in row or (isinstance(row.get('id'), str) and row['id'] in articles)) == (name == 'leads')]
    rows = data.get(name)
    return world + [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else world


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
        if f.get('delivered_knowledge_schema') == 'delivered-knowledge/5' and f.get('kind') == 'briefing' and delta:
            return len(briefing_rows(delta, ids if name == 'leads' else f.get('article_ids'), name))
        if world_rows and isinstance(ids, list):
            # Membership includes ID-only pins. Filed facts have no entry in index_ids.
            return len(ids)
        if isinstance(delta.get(name), list):
            return len(delta[name]) + sum(prose_field in row for row in world_rows)
        return len(ids) if isinstance(ids, list) else None

    leads, index = entries('leads', 'article_ids', 'lead'), entries('index', 'index_ids', 'index')
    words = [f"{n} {key.replace('_', ' ')}" for key, n in (delta_counts or {}).items() if n] if modern else []
    if omitted:
        words.append(f'{omitted} omitted')
    if f.get('kind') == 'briefing' and kind in ('opening_briefing', 'post_cut_briefing'):
        words = [f'{n} {label}' for n, label in ((leads, 'leads'), (index, 'index entries')) if n is not None] + words
    reason = identifier(f.get('reason'), LABEL_LIMIT)
    fallback = {'opening_briefing': 'Opening briefing', 'post_cut_briefing': 'Post-cut briefing',
                'empty_suppressed': 'No substantive changes', 'refused': 'Delivery refused',
                'undelivered': 'Delivery did not reach the player', 'update': 'Knowledge update'}
    coverage = f.get('coverage') if isinstance(f.get('coverage'), dict) else {}
    return dict(out, kind=f['kind'], delivery_kind=kind, outcome=outcome, reason=reason, request_id=request_id,
        receiving_player_request_id=identifier(f.get('receiving_player_request_id')),
        knowledge_version=identifier(f.get('version'), LABEL_LIMIT), previous_version=identifier(f.get('previous_version'), LABEL_LIMIT),
        covered_step=count(coverage.get('last_step')), delta_counts=delta_counts, delta_preview=_preview(changes, buckets),
        leads_count=leads, index_count=index, overflow_omitted_count=omitted if omitted is not None else 0 if parsed else None,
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


BOARD_CAUSES = ('cut', 'reflection', 'handoff', 'finish')
REFLECTION_OUTCOMES = ('applied', 'unchanged', 'discarded', 'failed', 'skipped')
REFLECTION_REASONS = ('budget', 'timeout', 'provider', 'invalid_batch', 'stale', 'fenced')
REFLECTION_TRIGGERS = ('cut_pending', 'decision_interval', 'premise_degraded')
REFLECTION_CODES = ('tool_output', 'oversized_output', 'incomplete_stop', 'json_syntax', 'wire_shape',
                    'base_revs_footprint', 'unearned_ref', 'board_stale', 'invalid_board', 'other_semantic', 'fenced')
REFLECTION_EVENTS = ('working-state-reflection', 'working-state-reflection-diagnostic')
BOARD_HISTORY_EVENTS = ('working-state-commit', *REFLECTION_EVENTS)
BOARD_COUNTS = ('version', 'base_version', 'cut_count', 'active_count', 'tombstone_count', 'changed_nodes')
MAX_BOARD_BYTES = 32_768
BOARD_SCHEMA = json.loads((Path(__file__).resolve().parents[2] / 'schemas/player-working-state.schema.json').read_bytes())
BOARD_VALIDATOR = Draft202012Validator(BOARD_SCHEMA)


def _board_field_orders(schema):
    if isinstance(schema, dict):
        if schema.get('additionalProperties') is False and 'properties' in schema:
            yield tuple(schema['properties'])
        for value in schema.values():
            yield from _board_field_orders(value)
    elif isinstance(schema, list):
        for value in schema:
            yield from _board_field_orders(value)


BOARD_FIELD_ORDERS = frozenset(_board_field_orders(BOARD_SCHEMA))


def _ordered_board_fields(value):
    if isinstance(value, dict):
        return tuple(value) in BOARD_FIELD_ORDERS and all(map(_ordered_board_fields, value.values()))
    if isinstance(value, list):
        return all(map(_ordered_board_fields, value))
    return type(value) is not float


def digest(value):
    return value if isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) else None


def working_state_event(kind, f):
    common = dict(event=kind, request_id=identifier(f.get('request_id')))
    if kind == 'working-state-commit':
        cause = f.get('cause')
        sha = digest(f.get('working_state_sha256'))
        counts = {key: count(f.get(key)) for key in BOARD_COUNTS}
        if cause in BOARD_CAUSES and sha is not None and None not in counts.values():
            return dict(common, cause=cause, **counts, working_state_sha256=sha,
                        tool_call_id=identifier(f.get('tool_call_id')))
    elif kind == 'working-state-reflection':
        outcome, reason = f.get('outcome'), f.get('reason')
        triggers = f.get('triggers')
        if outcome in REFLECTION_OUTCOMES:
            return dict(common, outcome=outcome, reason=reason if reason in REFLECTION_REASONS else None,
                base_version=count(f.get('base_version')), reserved_usd=f['reserved_usd'] if usd(f.get('reserved_usd')) is not None else None,
                triggers=[t for t in REFLECTION_TRIGGERS if isinstance(triggers, list) and t in triggers])
    elif kind == 'working-state-reflection-diagnostic':
        if common['request_id'] is not None and f.get('code') in REFLECTION_CODES:
            return dict(common, code=f['code'])
    elif kind in ('tail-notice', 'handoff', 'player-finish'):
        sha = digest(f.get('working_state_sha256'))
        if sha is not None:
            if kind == 'tail-notice':
                kinds = f.get('kinds')
                common.update(version=count(f.get('working_state_version')), tokens=count(f.get('tokens')),
                    kinds=[k for k in TAIL_NOTICE_KINDS if isinstance(kinds, list) and k in kinds])
            else:
                common.update(context_id=identifier(f.get('context_id')), tool_call_id=identifier(f.get('tool_call_id')))
            return dict(common, working_state_sha256=sha)
    return None


HOST_DIAGNOSTIC_EVENTS = ('provider-refusal', 'context-cut-overflow')
REFUSAL_CLASSES = ('credits-or-limit', 'moderation', 'auth', 'upstream-provider', 'unknown')


def host_diagnostic(kind, f):
    """A recorded `provider-refusal` or `context-cut-overflow`, bounded to identifiers and counts; no body, message or id list."""
    request = identifier(f.get('request_id'))
    if request is None:
        return None
    if kind == 'provider-refusal':
        refusal = f.get('refusal_class')
        return dict(event=kind, request_id=request, status=count(f.get('status')), body_read=f.get('body_read') is True,
            stream_start_error=f.get('stream_start_error') is True, refusal_class=refusal if refusal in REFUSAL_CLASSES else None,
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
    """A canonical Board whose original bytes match the recorded digest."""
    if digest(expected) is None:
        return None
    state, snapshot, data = read_rooted(run_dir, *parts, maximum=MAX_BOARD_BYTES + 1)
    if state != 'available' or snapshot['sha256'] != expected:
        return None
    try:
        board = strict_loads(data)
        encoded = canonical(board).encode('utf-8')
        if (len(encoded) <= MAX_BOARD_BYTES and data in (encoded, encoded + b'\n')
                and BOARD_VALIDATOR.is_valid(board) and _ordered_board_fields(board)
                and board['cut_count'] <= board['version'] and len(board['situation'].encode()) <= 2048):
            return dict(board, working_state_sha256=expected)
    except (ValueError, RecursionError):
        pass
    return None


def working_state_input(run_dir, parts, bindings):
    expected = bindings.get('working-state.json') if isinstance(bindings, dict) else None
    return bound_working_state(run_dir, (*parts, 'working-state.json'), expected)


def board_metadata(board):
    if board is None:
        return None
    return dict(version=board['version'], cut_count=board['cut_count'],
        active_count=sum(node['terminal_cut'] is None for node in board['nodes']),
        tombstone_count=len(board['tombstones']), working_state_sha256=board['working_state_sha256'])


def actor_board_input(run_dir, directory, actor, session, manifest_schema):
    if manifest_schema not in BOARD_MANIFEST_SCHEMAS:
        return None
    parts = ('actors', directory)
    _, frozen = _document(read_rooted(run_dir, *parts, 'frozen.json'))
    if (isinstance(frozen, dict) and (frozen.get('schema'), frozen.get('actor_id'), frozen.get('session'))
            == (INPUTS_BY_MANIFEST[manifest_schema][0], actor, session)):
        return working_state_input(run_dir, parts, frozen.get('files'))
    return None


def actor_working_state(run_dir, directory, actor, session, manifest_schema):
    return board_metadata(actor_board_input(run_dir, directory, actor, session, manifest_schema))


def working_state_summary(info, host):
    manifest = run_manifest(info)
    if manifest is None or manifest['schema'] not in BOARD_MANIFEST_SCHEMAS:
        return None
    events = host.working_state_events if host else []
    commits = [mark for mark in events if mark.fields['event'] == 'working-state-commit']
    terminal = next((mark for mark in reversed(events) if mark.fields['event'] == 'player-finish'), None)
    reflections = Counter(mark.fields['outcome'] for mark in events if mark.fields['event'] == 'working-state-reflection')
    initial = board_metadata(working_state_input(info.run_dir, (), manifest.get('files')))
    return dict(schema='player-working-state/1', initial=initial,
        latest=None if not commits else dict(**commits[-1].fields, actor=commits[-1].actor, wall_time=commits[-1].wall),
        final=None if terminal is None else dict(**terminal.fields, actor=terminal.actor, wall_time=terminal.wall),
        commits_count=len(commits), reflections=dict(reflections))


def reflection_context(host: HostProjection | None, actor: str, request_id: str) -> dict:
    response = host.by_request.get((actor, request_id)) if host else None
    fields = host.reflections.get((actor, request_id), {}) if host else {}
    priced = response is not None and response.purpose == 'reflection'
    return dict(**{key: fields.get(key) for key in ('outcome', 'reason', 'base_version', 'rejection_code', 'reserved_usd')},
        **{key: getattr(response, key) if priced else None for key in
           ('prompt_tokens', 'input_tokens', 'cache_read', 'cache_write', 'output_tokens', 'estimated_dollars')},
        reported_cost_usd=usd_text(response.reported_usd) if priced and response.reported_usd is not None else None)


def agenda(value):
    """A bounded continuation projection shared by the summary, feed and handoffs."""
    if not isinstance(value, dict) or value.get('schema') != AGENDA_SCHEMA or not isinstance(value.get('threads'), list):
        return None
    cut_count = count(value.get('cut_count'))
    if cut_count is None:
        return None
    threads = []
    for item in value['threads'][:16]:
        if not isinstance(item, dict) or item.get('status') not in ('active', 'paused', 'done', 'dropped'):
            return None
        if not identifier(item.get('id'), 32) or not isinstance(item.get('title'), str):
            return None
        thread = {key: item[key][:limit] for key, limit in (('id', 32), ('title', 120), ('status', 16), ('notes', 240),
                  ('summary', 240), ('stop_when', 160), ('drop_reason', 160)) if isinstance(item.get(key), str)}
        refs = item.get('refs')
        thread['refs'] = [v for x in refs[:8] if (v := identifier(x, 128)) is not None] if isinstance(refs, list) else []
        threads.append(thread)
    return dict(cut_count=cut_count, thread_count=len(value['threads']),
                active_count=sum(t['status'] in ('active', 'paused') for t in threads), threads=threads)


def read_agenda(run_dir, *parts):
    return agenda(_document(read_rooted(run_dir, *parts))[1]) if run_dir is not None else None


def _agenda_directories(run_dir):
    try:
        return _actor_directories(run_dir)
    except OSError:
        return []


def agenda_for_actor(info, actor, *, previous_actor=None):
    run_dir = info.run_dir
    manifest = run_manifest(info)
    if manifest is None or manifest['schema'] != AGENDA_MANIFEST_SCHEMA:
        return None
    names = _agenda_directories(run_dir)
    directory = None
    for name in names:
        _, value = _document(read_rooted(run_dir, 'actors', name, 'actor.json'))
        if actor is not None and (name == actor or isinstance(value, dict) and value.get('actor_id') == actor):
            directory = name
            break
        if previous_actor is not None and isinstance(value, dict) and value.get('actor_id') == previous_actor:
            at = names.index(name) + 1
            directory = names[at] if at < len(names) else None
    if directory is None:
        return None
    return (read_agenda(run_dir, 'actors', directory, 'agenda.json')
            or read_agenda(run_dir, 'actors', directory, 'agenda-final.json') or read_agenda(run_dir, 'agenda.json'))


def agenda_summary(info, host):
    manifest = run_manifest(info)
    if manifest is None or manifest['schema'] != AGENDA_MANIFEST_SCHEMA:
        return None
    initial = read_agenda(info.run_dir, 'agenda.json')
    final = read_agenda(info.run_dir, 'agenda-final.json')
    if final is None and info.run_dir is not None:
        for name in reversed(_agenda_directories(info.run_dir)):
            final = read_agenda(info.run_dir, 'actors', name, 'agenda-final.json')
            if final is not None:
                break
    events = host.agenda_events if host is not None else []
    calls = sum(call.tool == 'player_agenda' for call in host.calls) if host is not None else 0
    latest = events[-1].fields['agenda'] if events else None
    return dict(initial=initial, latest=latest or final or initial, final=final, tool_calls=calls,
                events_count=len(events), reconstructed=bool(latest is not None and final is None))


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
        board_events = []
        reflections: dict[str, dict] = {}
        # By request ID (None: not an identifier): attempts started, answered, and answered with a provider's price.
        started: Counter = Counter()
        answered: Counter = Counter()
        priced: Counter = Counter()
        for event in events:
            f = event.fields
            if manifest_schema in BOARD_MANIFEST_SCHEMAS and (meta := working_state_event(event.type, f)):
                board_events.append(Mark(actor, index, event.line, event.wall, meta))
                request = meta['request_id']
                if request is not None and event.type in REFLECTION_EVENTS:
                    fields = reflections.setdefault(request, {})
                    if event.type == 'working-state-reflection':
                        fields.update((key, value) for key, value in meta.items() if key not in ('event', 'request_id'))
                    else:
                        fields['rejection_code'] = meta['code']
            if event.type == 'request-start':
                started[identifier(f.get('request_id'))] += 1
            elif event.type == 'response-complete':
                out.prices_recorded |= 'reported_cost_usd' in f
                out.endpoints_recorded |= 'reported_provider' in f
                response = _response(actor, event, tiers.get(identifier(f.get('request_id'))), attempt_purpose(f, host_telemetry))
                answered[None if response is None else response.request_id] += 1
                if response is not None:
                    priced[response.request_id] += response.reported_usd is not None
                    actor_responses.append(response)
                    out.responses.append(response)
                    out.by_request[(actor, response.request_id)] = response
            elif event.type == 'context-cut' and identifier(f.get('request_id')) not in background:
                fields = cut_fields(f)
                if manifest_schema in BOARD_MANIFEST_SCHEMAS:
                    fields.update({k: count(f.get(k)) if fields['outcome'] == 'applied' else None
                                   for k in ('working_state_version', 'working_state_cut_count')})
                out.cuts.append(Mark(actor, index, event.line, event.wall, fields))
            elif event.type in HOST_DIAGNOSTIC_EVENTS and (diagnostic := host_diagnostic(event.type, f)) is not None:
                out.host_diagnostics.append(Mark(actor, index, event.line, event.wall, diagnostic))
            elif event.type == 'spend-reserve-reached':
                amounts = {key: usd(f.get(key)) for key in RESERVE_AMOUNTS}
                out.spend_reserves.append(Mark(actor, index, event.line, event.wall, dict(
                    actor_id=identifier(f.get('actor_id')),
                    **{key: None if amount is None else usd_text(amount) for key, amount in amounts.items()})))
            elif event.type == 'tail-notice':
                out.tail_notice_events += 1
                kinds = f.get('kinds')
                if isinstance(kinds, list):
                    out.tail_notice_kinds.update(kind for kind in kinds if kind in TAIL_NOTICE_KINDS)
            elif event.type in ('knowledge-delivery', 'knowledge-undelivered') and f.get('kind') in ('update', 'briefing'):
                if (f.get('receiving_player_request_id') or f.get('request_id')) in background:
                    continue
                delivered = event.type == 'knowledge-delivery' and is_delivered_exposure(f, host_telemetry, background)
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
            elif event.type == 'player-agenda' and manifest_schema == AGENDA_MANIFEST_SCHEMA:
                state = agenda(f.get('agenda'))
                if state is not None:
                    out.agenda_events.append(Mark(actor, index, event.line, event.wall, dict(
                        request_id=identifier(f.get('request_id')), tool_call_id=identifier(f.get('tool_call_id')),
                        op=identifier(f.get('op'), LABEL_LIMIT), cut_count=state['cut_count'], thread_count=state['thread_count'],
                        active_count=state['active_count'], agenda=state)))
            elif event.type == 'tool-refused':
                reason = identifier(f.get('reason'), 1024)
                if reason is not None:
                    out.refusals[(actor, identifier(f.get('request_id')), identifier(f.get('tool_call_id')))] = reason
            elif event.type == 'settled':
                out.settled[actor] = {key: f.get(key) for key in
                    ('requests', 'player_requests', 'recall_requests', 'spent_usd', 'unpriced_requests', 'unpriced_recall_requests')}
                if host_telemetry in (13, HOST_TELEMETRY):
                    for key in ('recall_requests', 'unpriced_recall_requests'):
                        out.settled[actor][key] = f.get(key, 0)
        for mark in board_events:
            if mark.fields['event'] in REFLECTION_EVENTS:
                mark.fields.update(reflections.get(mark.fields['request_id'], {}))
        out.working_state_events.extend(board_events)
        out.reflections.update({(actor, request): fields for request, fields in reflections.items()})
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
    return [name for name, status in rooted_entries(run_dir, 'actors') if stat.S_ISDIR(status.st_mode) or stat.S_ISLNK(status.st_mode)]


def _state(status: Any) -> tuple | None:
    return None if status is None else (status.st_mode, status.st_ino, status.st_mtime_ns, status.st_size)


def _project_run(info: RunInfo, run_dir: Path, directories: list[str]) -> HostProjection | None:
    manifest = read_manifest(run_dir)
    if manifest.get('session') != info.session:
        raise EvaluationError(f'{run_dir}: manifest session differs from the evaluation record')
    entry = archive_entry(manifest)
    actors, untraced = [], []
    for name in directories:
        state, _, data = read_rooted(run_dir, 'actors', name, 'host.jsonl')
        if state in ('missing', 'empty'):
            untraced.append(name)
            continue
        if state != 'available':
            raise EvaluationError(f'actors/{name}/host.jsonl: {state}')
        captured: Any = Captured(f'actors/{name}/host.jsonl', data)
        actor, events = read_host(captured, name, entry)
        session = events[0].fields.get('session')
        if session is not None and session != info.session:
            raise EvaluationError(f'{captured}: the trace belongs to another session')
        actors.append((name, actor, events))
    if len({actor for _, actor, _ in actors}) != len(actors):
        raise EvaluationError('an actor appears in two host traces')
    return project(actors, tuple(untraced), manifest_schema=manifest['schema']) if actors else None


def read(info: RunInfo) -> HostProjection | None:
    """The run's host projection, or None when it has no trace this reader supports. One parse per state of the
    trace files: the page polls several routes that share it."""
    if info.run_dir is None:
        return None
    run_dir = info.run_dir
    with _lock:
        try:
            directories = _actor_directories(run_dir)
        except OSError:
            return None
        stamp = (_state(rooted_status(run_dir, 'manifest.json')),
                 tuple((name, _state(rooted_status(run_dir, 'actors', name, 'host.jsonl'))) for name in directories))
        cached = _cache.get(run_dir)
        if cached is not None and cached[0] == (info.session, stamp):
            return cached[1]
        projection: HostProjection | None
        try:
            projection = _project_run(info, run_dir, directories)
        except (OSError, EvaluationError):
            projection = None
        _cache.pop(run_dir, None)
        _cache[run_dir] = ((info.session, stamp), projection)
        while len(_cache) > CACHED_RUNS:
            _cache.pop(next(iter(_cache)))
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


def reflection_route(host: HostProjection) -> dict | None:
    replies = [response for response in host.responses if response.purpose == 'reflection']
    if not replies:
        return None
    last = max(enumerate(replies), key=lambda item: (item[1].wall or 0, item[0]))[1]
    return dict(endpoint=last.reported_provider if last.reported_provider != UNKNOWN_ENDPOINT else None,
                provider=last.provider if last.provider != UNKNOWN_ENDPOINT else None, model=last.model)


def spend(host: HostProjection) -> dict:
    """Provider-reported spend of player, reflection and archived recall requests. `spend_complete` is true only when every actor
    directory has a trace, every actor has settled, its settlement agrees with the events read here, and every request
    started has a priced response. A settlement that claims fewer unpriced requests than the events show is not
    believed: the larger count stands. A trace that records no provider cost has unknown (null) completeness and
    unpriced counts."""
    reported = {purpose: [] for purpose in ('player', 'reflection', 'recall')}
    for response in host.responses:
        if response.reported_usd is not None:
            reported[response.purpose].append(response.reported_usd)
    spent: list[Decimal] = []
    totals: dict[str, Any] = dict(player_requests=0, recall_requests=0, unpriced_requests=0, unpriced_recall_requests=0)
    reflection_requests = unpriced_player = unpriced_reflection = 0
    complete = not host.untraced
    for actor in host.actors:
        mine = [r for r in host.responses if r.actor == actor]
        settled = host.settled.get(actor)
        observed = dict(player_requests=host.starts[actor]['player'], recall_requests=host.starts[actor]['recall'],
            unpriced_requests=host.unpriced[actor]['player'], unpriced_recall_requests=host.unpriced[actor]['recall'])
        current = host.telemetry_versions.get(actor) == HOST_TELEMETRY
        unpriced_player += observed['unpriced_requests']
        if current:
            reflection_requests += host.starts[actor]['reflection']
            unpriced_reflection += host.unpriced[actor]['reflection']
            observed['unpriced_requests'] += host.unpriced[actor]['reflection']
        total = None if settled is None else usd(settled['spent_usd'])
        stated = {} if settled is None else {key: count(settled[key]) for key in totals}
        if (settled is not None and settled['spent_usd'] is None and not any(host.starts[actor].values())
                and not mine and not any(v for v in stated.values() if v)):
            continue  # a host that settled before it started made no request and states no totals
        own = usd_sum(r.reported_usd for r in mine if r.reported_usd is not None)
        for key in totals:
            value = stated.get(key)
            if value is None or (key.startswith('unpriced') and value < observed[key]):
                value = observed[key]
            totals[key] += value
            if key == 'unpriced_requests' and not current:
                unpriced_player += value - observed[key]
        if (settled is None or total != own or any(stated[key] != observed[key] for key in totals)
                or any(host.unpriced[actor].values()) or host.unmatched[actor]
                or current and settled.get('requests') != sum(host.starts[actor].values())):
            complete = False
        if total is None:
            total = next((r.spent_usd for r in reversed(mine) if r.spent_usd is not None), None)
        if total is not None:
            spent.append(total)
    if not host.prices_recorded:
        totals.update(unpriced_requests=None, unpriced_recall_requests=None)
    return dict(reported_cost_usd=usd_text(usd_sum(amount for prices in reported.values() for amount in prices))
        if any(reported.values()) else None,
        **{f'{purpose}_reported_cost_usd': usd_text(usd_sum(reported[purpose])) if reported[purpose] else None
           for purpose in ('player', 'reflection')},
        spent_usd=usd_text(usd_sum(spent)) if spent else None, **totals,
        reflection_requests=reflection_requests, unpriced_player_requests=unpriced_player if host.prices_recorded else None,
        unpriced_reflection_requests=unpriced_reflection if host.prices_recorded else None,
        spend_complete=complete if host.prices_recorded else None)


def token_summary(host: HostProjection) -> dict:
    """Foreground prompt sizes and cache shares across all responses and by purpose."""
    prompts = [r.prompt_tokens for r in host.responses if r.purpose == 'player' and r.prompt_tokens is not None]
    used = [r for r in host.responses if r.prompt_tokens is not None]
    def share(responses):
        total = sum(r.prompt_tokens for r in responses)
        return sum(r.cache_read or 0 for r in responses) / total if total else None

    return dict(latest_prompt_tokens=prompts[-1] if prompts else None,
        p50_prompt_tokens=int(nearest_rank(prompts, .5)) if prompts else None,
        max_prompt_tokens=max(prompts) if prompts else None,
        cache_hit_share=share(used),
        player_cache_hit_share=share([r for r in used if r.purpose == 'player']),
        reflection_cache_hit_share=share([r for r in used if r.purpose == 'reflection']))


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
        for key in ('working_state_version', 'working_state_cut_count'):
            if mark.fields.get(key) is not None:
                latest[key] = mark.fields[key]
    by_result = Counter(mark.fields['cut_result'] for mark in applied)
    reserve = host.spend_reserves[-1] if host.spend_reserves else None
    return dict(**spend(host), telemetry_version=next(iter(host.telemetry_versions.values()), None), response_by_endpoint=endpoints(host), latest_provider=latest_provider(host),
        reflection_route=reflection_route(host),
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


def board_history(host: HostProjection | None, after: int, limit: int) -> dict:
    marks = [mark for mark in host.working_state_events if mark.fields['event'] in BOARD_HISTORY_EVENTS] if host else []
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
        rows = [dict(request_id=r.request_id, actor=r.actor, seq=seq(r.wall) if r.purpose != 'reflection' else None, wall=r.wall, prompt_tokens=r.prompt_tokens,
            cache_read=r.cache_read, cache_write=r.cache_write, output_tokens=r.output_tokens,
            reported_provider=r.reported_provider, reported_cost_usd=None if r.reported_usd is None else usd_text(r.reported_usd),
            estimated_dollars=r.estimated_dollars, purpose=r.purpose, is_recall=r.purpose == 'recall', applied_service_tier=r.applied_service_tier) for r in host.responses]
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
                purpose=None if info.facts.get('manifest_schema') in BOARD_MANIFEST_SCHEMAS else
                    'recall' if request_id.startswith('recall-') else 'player',
                is_recall=request_id.startswith('recall-'), applied_service_tier=None))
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
    working_state_total = sum(mark.fields['event'] in BOARD_HISTORY_EVENTS for mark in host.working_state_events) if host else 0
    working_state = board_history(host, max(0, working_state_total - LIST_LIMIT), LIST_LIMIT)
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
            spend_limit_usd=info.facts.get('spend_allowance_usd'), spend_complete=money.get('spend_complete'),
            unpriced_requests=money.get('unpriced_requests'), unpriced_recall_requests=money.get('unpriced_recall_requests'),
            unpriced_player_requests=money.get('unpriced_player_requests'),
            unpriced_reflection_requests=money.get('unpriced_reflection_requests'),
            player_reported_cost_usd=money.get('player_reported_cost_usd'),
            reflection_reported_cost_usd=money.get('reflection_reported_cost_usd'),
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


def _sleep_ratio(value, positive=False) -> bool:
    return type(value) in (int, float) and math.isfinite(value) and (value > 0 if positive else value >= 0)


def _sleep_counts(value, keys) -> bool:
    return isinstance(value, dict) and all(type(value.get(key)) is int and value[key] >= 0 for key in keys)


PROVENANCE_DIGESTS = ('lineage_head_before_sha256', 'lineage_head_after_sha256', 'operational_notes_before_sha256',
                      'operational_notes_after_sha256', 'frozen_manifest_after_sha256')
TOKEN_COUNTS = ('wake_foreground_tokens', 'wake_reflection_tokens', 'wake_curator_tokens', 'sleep_tokens', 'sleep_attempts',
                'sleep_retries', 'sleep_rejections', 'rsi_tax_budget_tokens')
TOKEN_FLAGS = ('wake_usage_complete', 'wake_reflection_usage_complete', 'wake_curator_usage_complete',
               'sleep_usage_complete', 'rsi_tax_within_budget')


def _sleep_projection(value) -> dict | None:
    """The bounded projection of a `sleep-consolidation/1` receipt, or None where any field breaks the contract."""
    if not isinstance(value, dict) or value.get('schema') != SLEEP_SCHEMA or value.get('disposition') not in SLEEP_DISPOSITIONS:
        return None
    sleep_id, reason = _sleep_text(value.get('sleep_id')), value.get('reason')
    if sleep_id is None or (reason is not None and _sleep_text(reason) is None):
        return None
    wake = value.get('wake_range')
    if not isinstance(wake, dict):
        return None
    sessions, admissions = wake.get('sessions'), wake.get('admissions')
    if (not isinstance(sessions, list) or not 0 < len(sessions) <= LIST_LIMIT
            or not all(isinstance(item, str) and re.fullmatch(r'[0-9a-f]{32}', item, re.ASCII) for item in sessions)
            or not isinstance(admissions, list) or len(admissions) != len(sessions)
            or not all(type(item) is int and item > 0 for item in admissions)
            or any(a >= b for a, b in zip(admissions, admissions[1:]))
            or wake.get('first_session') != sessions[0] or wake.get('last_session') != sessions[-1]
            or wake.get('non_overlapping') is not True):
        return None
    provenance = value.get('provenance')
    if (not isinstance(provenance, dict) or not _sleep_digest(provenance.get('frozen_manifest_before_sha256'))
            or not all(provenance.get(key) is None or _sleep_digest(provenance[key]) for key in PROVENANCE_DIGESTS)
            or type(provenance.get('frozen_manifest_unchanged')) is not bool):
        return None
    tokens = value.get('tokens')
    if (not _sleep_counts(tokens, TOKEN_COUNTS) or not all(type(tokens.get(key)) is bool for key in TOKEN_FLAGS)
            or not (tokens.get('rsi_tax_ratio') is None or _sleep_ratio(tokens['rsi_tax_ratio']))
            or not _sleep_ratio(tokens.get('rsi_tax_limit_ratio'), True)):
        return None
    density = value.get('wake_error_density')
    reasons = density.get('incomplete_reasons') if isinstance(density, dict) else None
    if (not _sleep_counts(density, ('error_tokens', 'foreground_prompt_tokens'))
            or type(density.get('complete')) is not bool or type(density.get('compaction_trigger_fired')) is not bool
            or not isinstance(reasons, list) or len(reasons) > LIST_LIMIT or any(_sleep_text(item, 512) is None for item in reasons)
            or not (density.get('density_ratio') is None or _sleep_ratio(density['density_ratio']))
            or not _sleep_ratio(density.get('trigger_threshold'), True)):
        return None
    if not density['complete'] and (density['compaction_trigger_fired'] or density['density_ratio'] is not None):
        return None
    spend = value.get('spend')
    if (not isinstance(spend, dict) or spend.get('lane') != 'sleep' or spend.get('settlement_state') not in SLEEP_SETTLEMENT_STATES
            or type(spend.get('spend_complete')) is not bool
            or not all(spend.get(key) is None or _sleep_text(spend[key]) is not None for key in ('authorization_id', 'reservation_key'))
            or not (spend.get('spent_usd') is None or usd(spend['spent_usd']) is not None)):
        return None
    return dict(sleep_id=sleep_id, disposition=value['disposition'], reason=reason,
        wake_range=dict(sessions=list(sessions), admissions=list(admissions), first_session=sessions[0], last_session=sessions[-1],
                        non_overlapping=True),
        provenance={key: provenance.get(key) for key in ('frozen_manifest_before_sha256', *PROVENANCE_DIGESTS)}
                   | dict(frozen_manifest_unchanged=provenance['frozen_manifest_unchanged']),
        tokens={key: tokens[key] for key in (*TOKEN_COUNTS, *TOKEN_FLAGS)}
               | dict(rsi_tax_ratio=tokens.get('rsi_tax_ratio'), rsi_tax_limit_ratio=tokens['rsi_tax_limit_ratio']),
        wake_error_density=dict(complete=density['complete'], incomplete_reasons=list(reasons),
            error_tokens=density['error_tokens'], foreground_prompt_tokens=density['foreground_prompt_tokens'],
            density_ratio=density.get('density_ratio'), trigger_threshold=density['trigger_threshold'],
            compaction_trigger_fired=density['compaction_trigger_fired']),
        spend=dict(authorization_id=spend.get('authorization_id'), reservation_key=spend.get('reservation_key'), lane='sleep',
                   settlement_state=spend['settlement_state'],
                   spent_usd=None if spend.get('spent_usd') is None else usd_text(usd(spend['spent_usd'])),
                   spend_complete=spend['spend_complete']))


def sleep_consolidation(info: RunInfo, path: Path | None) -> dict:
    """The configured Sleep consolidation receipt, for a run in its closed Wake range. Sleep runs after the Wake range
    closes and writes outside every run package; no filesystem path is projected."""
    blank = dict(source_status='not_configured', sleep_id=None, disposition=None, reason=None, wake_range=None,
        provenance=None, tokens=None, wake_error_density=None, spend=None)
    if path is None:
        return blank
    state, value = _document(read_file(path))
    if state != 'available':
        return dict(blank, source_status=state)
    projected = _sleep_projection(value)
    if projected is None:
        return dict(blank, source_status='unsupported')
    if info.session not in projected['wake_range']['sessions']:
        return dict(blank, source_status='other_run')
    return dict(source_status='available', **projected)
