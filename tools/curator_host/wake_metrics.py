"""Offline foreground request coverage, result occurrence joins, and Wake token totals."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import hashlib

from harness.evaluation.core.context import replay_manifests
from harness.evaluation.core.sources import EvaluationError, iter_host
from harness.jsonio import strict_loads
from tools import campaign_resume as boundary, source_index

PROMPT = ('input', 'cacheRead', 'cacheWrite')
FOREGROUND = (*PROMPT, 'output')
THRESHOLD = 0.05
INCOMPLETE_REASON_LIMIT = 100  # spectator-view/6 list limit
TRUNCATED_REASONS = 'additional_incomplete_reasons_truncated'


def count_fields(value, fields):
    if isinstance(value, dict) and all(type(value.get(key)) is int and value[key] >= 0 for key in fields):
        return sum(value[key] for key in fields)
    return None


def proxy_tokens(row):
    usage = row.get('usage')
    if isinstance(usage, dict) and 'prompt_tokens' in usage:
        return count_fields(usage, ('prompt_tokens', 'completion_tokens'))
    if isinstance(usage, dict):
        return count_fields({'cache_read_input_tokens': 0, 'cache_creation_input_tokens': 0, **usage},
                            ('input_tokens', 'output_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens'))
    return None


def proxy_rows(path):
    with path.open('rb') as stream:
        for line in stream:
            row = strict_loads(line)
            if not isinstance(row, dict):
                raise ValueError('invalid proxy ledger entry')
            yield row


@dataclass(frozen=True)
class Result:
    line: int
    request: str
    tool: str | None
    refused: bool
    error: bool
    text_hashes: tuple


def _result(event):
    fields = event.fields
    result = fields.get('result')
    refused = event.type == 'tool-refused'
    content = result.get('content') if isinstance(result, dict) else None
    texts = tuple(hashlib.sha256(part['text'].encode()).hexdigest() for part in content or ()
                  if isinstance(part, dict) and isinstance(part.get('text'), str))
    return Result(event.line, fields.get('request_id'), fields.get('tool'), refused,
                  refused or (isinstance(result, dict) and result.get('isError') is True), texts)


def _groups(parts):
    groups = defaultdict(list)
    active = {}
    for part in parts:
        call = part.get('tool_call_id')
        if part['kind'] not in ('tool_call', 'tool_result_text'):
            continue
        if not isinstance(call, str) or not call:
            raise ValueError('unmatched_tool_result')
        if part['kind'] == 'tool_call':
            active[call] = []
        else:
            if call not in active:
                groups[call].append([part])
            else:
                group = active[call]
                if not group:
                    groups[call].append(group)
                group.append(part)
    return groups


def _ordered_matches(options):
    """The earliest and latest monotone joins coincide only for a unique assignment."""
    first, last = [], []
    before = -1
    for choices in options:
        chosen = next((item for item in choices if item.line > before), None)
        if chosen is None:
            raise ValueError('unmatched_tool_result')
        before = chosen.line
        first.append(chosen)
    after = float('inf')
    for choices in reversed(options):
        chosen = next((item for item in reversed(choices) if item.line < after), None)
        if chosen is None:
            raise ValueError('unmatched_tool_result')
        after = chosen.line
        last.append(chosen)
    if first != last[::-1]:
        raise ValueError('ambiguous_tool_result')
    return first


def _score_manifest(parts, results, matched):
    error_tokens = errors = refusals = 0
    for call, groups in _groups(parts).items():
        options = []
        for group in groups:
            if any(type(part.get('bytes')) is not int or part['bytes'] < 0 for part in group):
                raise ValueError('invalid_tool_result_bytes')
            known = {matched[id(part)] for part in group if id(part) in matched}
            tools = {part['tool'] for part in group if isinstance(part.get('tool'), str)}
            choices = [result for result in results[call] if not tools or result.tool in tools]
            if known:
                choices = [result for result in choices if result in known] if len(known) == 1 else []
            else:
                hashes = tuple(part.get('sha256') for part in group)
                exact = [result for result in choices if result.text_hashes and result.text_hashes == hashes]
                if exact:
                    # A refused or redacted occurrence has no full text in telemetry.
                    choices = [result for result in choices if result in exact or not result.text_hashes]
            options.append(choices)
        for group, result in zip(groups, _ordered_matches(options)):
            for part in group:
                matched[id(part)] = result
            if result.error:
                errors += not result.refused
                refusals += result.refused
                error_tokens += sum((part['bytes'] + 3) // 4 for part in group)
    return error_tokens, errors, refusals


def _player_manifests(events, requests):
    selected = []
    seen = set()
    for event in events:
        if event.type != 'context-manifest':
            continue
        fields = event.fields
        request = fields.get('request_id')
        if not isinstance(request, str) or request not in requests:
            raise ValueError('manifest_without_request')
        start = requests[request]
        purpose = start.fields['purpose']
        if fields.get('purpose', purpose) != purpose or event.line <= start.line:
            raise ValueError('invalid_manifest_purpose_or_order')
        if purpose != 'player':
            continue
        if (request in seen or type(fields.get('part_count')) is not int or not isinstance(fields.get('parts'), list)
                or any(not isinstance(part, dict) or type(part.get('index')) is not int
                       or not isinstance(part.get('kind'), str) for part in fields['parts'])):
            raise ValueError('invalid_context_manifest')
        seen.add(request)
        selected.append(event)
    replayed = replay_manifests(selected)
    for value in replayed.values():
        omitted = value['omitted_image_indexes']
        parts = value['parts']
        if any(type(index) is not int or not 0 <= index < len(parts) for index in omitted):
            raise ValueError('invalid_omitted_image_index')
        if any(part.get('kind') != 'tool_result_text'
               and (type(part.get('bytes')) is not int or part['bytes'] < 0) for part in parts):
            raise ValueError('invalid_context_part_bytes')
    return selected, replayed


def _trace(events, tokens, density, incomplete):
    requests, responses = {}, {}
    usage_ok = events[-1].type == 'host-end'
    if not usage_ok:
        incomplete('missing_host_end')
    for event in events:
        fields = event.fields
        request = fields.get('request_id')
        if event.type == 'request-start':
            if request in requests:
                incomplete('duplicate_request_start')
                usage_ok = False
            requests[request] = event
        elif event.type == 'response-complete':
            usage = fields.get('usage') if fields.get('usage_available') is True else None
            total = count_fields(usage, FOREGROUND)
            if fields['purpose'] == 'reflection':
                tokens['wake_reflection_tokens'] += total or 0
                tokens['wake_reflection_usage_complete'] &= total is not None
                continue
            start = requests.get(request)
            if start is None or start.fields['purpose'] != 'player' or request in responses:
                incomplete('unmatched_or_duplicate_foreground_response')
                usage_ok = False
            prompt = count_fields(usage, PROMPT)
            if total is None:
                usage_ok = False
            if prompt is None:
                incomplete('unusable_foreground_usage')
            responses[request] = event.line
            tokens['wake_foreground_tokens'] += total or 0
            density['foreground_prompt_tokens'] += prompt or 0
        elif event.type == 'provider-refusal':
            density['excluded_provider_refusals'] += 1
    if any(event.fields['purpose'] == 'player' and request not in responses for request, event in requests.items()):
        usage_ok = False
        incomplete('unmatched_foreground_request')

    try:
        manifest_events, manifests = _player_manifests(events, requests)
    except (EvaluationError, KeyError, TypeError, ValueError):
        incomplete('invalid_manifest_replay')
        return usage_ok
    if responses.keys() - manifests.keys():
        incomplete('missing_foreground_manifest')
    results = defaultdict(list)
    matched = {}
    manifest_at = {event.line: event.fields['request_id'] for event in manifest_events}
    for event in events:
        if event.type in ('tool-result', 'tool-refused'):
            fields = event.fields
            call, origin = fields.get('tool_call_id'), fields.get('request_id')
            if isinstance(origin, str) and origin in requests and requests[origin].fields['purpose'] != 'player':
                continue
            if not isinstance(call, str) or not isinstance(origin, str) or responses.get(origin, event.line) >= event.line:
                incomplete('invalid_tool_result_origin')
            else:
                results[call].append(_result(event))
        if event.line not in manifest_at:
            continue
        request = manifest_at[event.line]
        if event.line >= responses.get(request, float('inf')):
            incomplete('manifest_after_foreground_response')
            continue
        try:
            error_tokens, errors, refusals = _score_manifest(manifests[request]['parts'], results, matched)
        except ValueError as exc:
            incomplete(str(exc))
            continue
        density['error_tokens'] += error_tokens
        density['error_result_occurrences'] += errors
        density['refused_result_occurrences'] += refusals
    return usage_ok


def _regular(path):
    if path != path.resolve(strict=True) or not path.is_file():
        raise ValueError(f'{path}: expected a canonical regular file')
    return path


def _curator_tokens(run, seal):
    count, complete = 0, True
    for directory in sorted((run / 'curator-runner' / 'sessions').glob('*/*')):
        if not directory.is_dir() and not directory.is_symlink():
            continue
        try:
            close = _regular(directory / 'proxy-close.json')
            ledger = _regular(directory / 'proxy-ledger.jsonl')
            if seal is not None:
                for path in (close, ledger):
                    source_index._sealed_file(path, seal)
            if boundary._object(close, 'curator-proxy-close/1').get('settled') is not True:
                complete = False
                continue
            for row in proxy_rows(ledger):
                amount = proxy_tokens(row)
                complete &= amount is not None
                count += amount or 0
        except (OSError, ValueError):
            complete = False
    return count, complete


def measure_wake(runs):
    """Read every sealed actor once. A failed density join is independent of usable Wake usage."""
    tokens = dict(wake_foreground_tokens=0, wake_reflection_tokens=0, wake_curator_tokens=0, wake_usage_complete=True,
                  wake_reflection_usage_complete=True, wake_curator_usage_complete=True)
    density = dict(complete=False, incomplete_reasons=[], error_tokens=0, foreground_prompt_tokens=0,
                   density_ratio=None, trigger_threshold=THRESHOLD, compaction_trigger_fired=False,
                   actors_measured=0, error_result_occurrences=0, refused_result_occurrences=0,
                   excluded_provider_refusals=0)

    def add_reason(message):
        reasons = density['incomplete_reasons']
        if len(reasons) < INCOMPLETE_REASON_LIMIT and message not in reasons:
            reasons.append(message if len(reasons) < INCOMPLETE_REASON_LIMIT - 1 else TRUNCATED_REASONS)

    for wake in runs:
        run, session = wake.path, wake.session
        curator_tokens, curator_complete = _curator_tokens(run, wake.seal)
        tokens['wake_curator_tokens'] += curator_tokens
        tokens['wake_curator_usage_complete'] &= curator_complete
        driver = wake.receipt.get('driver')
        actors = driver.get('actors') if isinstance(driver, dict) else []
        expected = {f"{actor['index']:03d}": actor.get('actor_id') for actor in actors}
        directories = {path.name for path in (run / 'actors').glob('*') if path.is_dir() or path.is_symlink()}
        if not directories:
            add_reason(f'{session}: missing_actor_trace')
            tokens['wake_usage_complete'] = False
            tokens['wake_reflection_usage_complete'] = False
        for name in sorted(directories | expected.keys()):
            def incomplete(reason):
                add_reason(f'{session}:{name}: {reason}'.replace(chr(92), '_'))

            try:
                trace = _regular(run / 'actors' / name / 'host.jsonl')
                if wake.seal is not None:
                    source_index._sealed_file(trace, wake.seal)
                events = tuple(iter_host(trace, name, session=session))
                if expected.get(name) is not None and events[0].actor != expected[name]:
                    raise ValueError('host actor differs from the sealed driver')
                density['actors_measured'] += 1
                if not _trace(events, tokens, density, incomplete):
                    tokens['wake_usage_complete'] = False
            except (OSError, EvaluationError, ValueError, TypeError, KeyError):
                incomplete('unreadable_actor_trace')
                tokens['wake_usage_complete'] = False
                tokens['wake_reflection_usage_complete'] = False

    tokens['wake_usage_complete'] &= tokens['wake_foreground_tokens'] > 0
    denominator = density['foreground_prompt_tokens']
    if denominator == 0:
        add_reason('zero_foreground_prompt_tokens')
    if not density['incomplete_reasons']:
        numerator = density['error_tokens']
        density.update(complete=True, density_ratio=round(numerator / denominator, 6),
                       compaction_trigger_fired=numerator * 20 >= denominator)
    return tokens, density
