#!/usr/bin/env python3
"""Replay the image projections of current (player-host/15, telemetry 15) and sealed historical (player-host/13 and
/14) runs without a provider or the game. A run is read as the kind its manifest says: a current run's actors
`actor-<N>` in numeric order, a sealed run through `harness/historical/`; one command never mixes the two kinds.
`--schedule FILE` (`curator-coverage-schedule/2` for a current run, `/1` for a sealed one; one run) replays each
request's covered prefix from the recorded curator coverage to project each recorded cut, its uncovered-cut fallback
and the request's headroom."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from hashlib import sha256
from itertools import takewhile
from math import ceil
import json
from pathlib import Path
from statistics import median, median_low
import sys

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness.evaluation.core.context import replay_manifests  # noqa: E402
from harness.evaluation.core.records import EvaluationError  # noqa: E402
from harness.evaluation.core.sources import (  # noqa: E402
    HOST_SCHEMA, HOST_TELEMETRY, HostEvent, attempt_purpose, read_json_file, read_manifest, run_name,
)
from harness.historical import iter_historical_host, run_archive_entry  # noqa: E402
from harness.watch_terminal import list_actor_dirs  # noqa: E402
from tools.memory_screen_checks import (  # noqa: E402
    check_schedule, read_lineage, schedule_coverage, turn_starts,
)
from tools.player_host_replay_benchmark import IMAGE_CHARS, chars, tokens  # noqa: E402

MILLION = Decimal(1_000_000)
LARGE_WRITE = 30_000
IMAGE_HEADER = 'Attached image(s) from tool result:'
RATE_FIELDS = ('input', 'output', 'cacheRead', 'cacheWrite')
HOST_CHARS_PER_TOKEN = Decimal('3.5')


def text_part(role, kind, text):
    raw = text.encode()
    return dict(role=role, kind=kind, bytes=len(raw), sha256=sha256(raw).hexdigest())


IMAGE_HEADER_PART = text_part('user', 'text', IMAGE_HEADER)


def image_key(part):
    return tuple(part.get(key) for key in ('tool_call_id', 'image_index', 'sha256', 'source_id'))


def image_ref(part):
    return part['image_index'], part['sha256'], part['bytes']


def marker(part):
    source = part.get('source_id')
    provenance = f'source_id={source}; ' if source is not None else ''
    reread = f' To see this frame again, read source_id {source} with player_source.' if source is not None else ''
    return ('Historical pixels omitted from this request by frozen image policy; '
            f'toolCallId={part["tool_call_id"]}; {provenance}image_index={part["image_index"]}; '
            f'SHA256={part["sha256"]}. Pixels were not reread; this marker grants no authority or source-read proof.'
            f'{reread}')


@dataclass
class Result:
    part: dict
    images: list[dict]
    content: list[dict]

    def render(self, omitted):
        if not self.images:
            return [self.part], []
        by_index = {p['image_index']: p for p in self.images}
        hidden, sent, texts = [], [], []
        for item in self.content:
            if item['type'] == 'text':
                texts.append(item['text'])
            elif item['type'] == 'image_reference':
                image = by_index[item['image_index']]
                if image_key(image) in omitted:
                    hidden.append(dict(image, role='tool', state='omitted'))
                    texts.append(marker(image))
                else:
                    sent.append(dict(image, role='user', state='sent'))
        body = '\n'.join(texts)
        if not body.strip():
            body = '(see attached image)' if sent else '(no tool output)'
        changed = text_part('tool', 'tool_result_text', body)
        return [dict(self.part, **changed), *hidden], sent


@dataclass
class Batch:
    results: list[Result]

    def render(self, omitted):
        parts, images = [], []
        for result in self.results:
            body, sent = result.render(omitted)
            parts.extend(body)
            images.extend(sent)
        if images:
            parts.extend([IMAGE_HEADER_PART, *images])
        return parts


def decode_projection(parts, result_content):
    """Rejoin each tool result with its images from the adapter's shared wrapper."""
    blocks, images = [], []
    end = 0
    while end < len(parts):
        part = parts[end]
        if part['kind'] != 'tool_result_text':
            if part['kind'] == 'image':
                raise ValueError('image outside an attributed tool batch')
            blocks.append(part)
            end += 1
            continue
        results = []
        while end < len(parts) and parts[end]['kind'] == 'tool_result_text':
            result = Result(parts[end], [], [])
            end += 1
            while end < len(parts) and parts[end].get('state') == 'omitted':
                result.images.append(parts[end])
                end += 1
            results.append(result)
        if end < len(parts) and parts[end] == IMAGE_HEADER_PART:
            end += 1
            by_call = {r.part['tool_call_id']: r for r in results}
            while end < len(parts) and parts[end].get('state') == 'sent':
                by_call[parts[end]['tool_call_id']].images.append(parts[end])
                end += 1
        for result in results:
            result.images.sort(key=lambda p: p['image_index'])
            if result.images:
                content = result_content[(result.part['tool_call_id'], tuple(map(image_ref, result.images)))]
                # A reused call ID can name different results, even for the same frame.
                observed = result.part
                observed_omitted = {image_key(p) for p in result.images if p['state'] == 'omitted'}
                for candidate in reversed(content):
                    result.content = candidate
                    if result.render(observed_omitted)[0][0] == observed:
                        break
                else:
                    raise ValueError(f'no matching tool result for {observed["tool_call_id"]}')
                images.extend(result.images)
        blocks.append(Batch(results))
    if len({image_key(p) for p in images}) != len(images):
        raise ValueError('duplicate image identity in one request')
    return blocks, images


def render(blocks, omitted):
    return [
        part for block in blocks
        for part in (block.render(omitted) if isinstance(block, Batch) else (block,))
    ]


def common_prefix(before, after):
    return sum(1 for _ in takewhile(lambda pair: pair[0] == pair[1], zip(before, after)))


def first_change(before, after):
    index = common_prefix(before, after)
    if index == len(before):
        return None
    old = before[index]
    new = after[index] if index < len(after) else None
    return dict(index=index, before=old, after=new,
                byte_delta=(new['bytes'] if new else 0) - old['bytes'],
                sent_image_delta=int(bool(new and new.get('state') == 'sent')) - int(old.get('state') == 'sent'))


def image_projection(count, protected, peak, block, pin=0):
    """Match host imageOmission, with an optional retained oldest head before the omitted block."""
    if not 0 <= protected <= count or not 0 < block <= peak or pin < 0:
        raise ValueError('invalid image projection bounds')
    blocked = protected > peak
    omitted = 0 if blocked else min((max(0, count - peak) + block - 1) // block * block, count - protected)
    head = min(pin, count - protected - omitted)
    return range(head, head + omitted), blocked


def rates_for(route, response):
    rates = route['model']['cost']
    endpoints = route.get('endpoint_costs') or {}
    provider = (response.get('reported_provider') or '').casefold()
    for name, value in endpoints.items():
        if provider == name.casefold():
            rates = value
            break
    else:
        if endpoints and any(value != rates for value in endpoints.values()):
            raise ValueError('response has no matched endpoint and route rates differ')
    return {key: Decimal(str(rates[key])) for key in RATE_FIELDS}


def charge(tokens, rate):
    return tokens * rate / MILLION


def premium(write, uncached, rates):
    return (charge(write, rates['cacheWrite'] - rates['cacheRead'])
            + charge(uncached, rates['input'] - rates['cacheRead']))


def projection_size(parts):
    """Count sent images and UTF-8 text bytes, including omission marker text."""
    return (sum(part.get('state') == 'sent' for part in parts),
            sum(part['bytes'] for part in parts if part['kind'] != 'image'))


def prompt_size(usage):
    return usage['input'] + usage['cacheRead'] + usage['cacheWrite']


@dataclass(frozen=True)
class BillingCalibration:
    tokens_per_image: Decimal
    text_bytes_per_token: Decimal
    system_prompt_cache_floor: int
    text_append_samples: int
    single_image_append_samples: int
    prefix_break_samples: int
    prefix_break_samples_at_floor: int
    append_samples: int
    append_samples_matching_cache: int


def estimate_usage(usage, image_delta, text_delta, calibration, *, pure_append, previous_cached):
    """Estimate prompt size and apply the observed route cache rule to candidate history."""
    billing_delta = image_delta * calibration.tokens_per_image + text_delta / calibration.text_bytes_per_token
    floor = calibration.system_prompt_cache_floor
    size = max(floor, prompt_size(usage) + round(billing_delta))
    if pure_append is None:
        read = usage['cacheRead']
        size = max(size, read)
    elif pure_append:
        # An append after missing usage has no candidate cache state to carry forward.
        read = min(size, usage['cacheRead'] if previous_cached is None else previous_cached)
    else:
        read = floor
    uncached = min(usage['input'], size - read)
    return size - read - uncached, uncached, read


@dataclass
class Projection:
    name: str
    peak: int
    block: int
    pin: int = 0
    totals: Counter = field(default_factory=Counter)
    previous: list[dict] | None = None
    previous_cached: int | None = None
    sent: set = field(default_factory=set)
    prompt_delta: int = 0

    def evaluate(self, *, route, blocks, images, observed_size, projection, context, cut,
                 briefing_tokens, usage, rates, calibration):
        count = len(images)
        protected = projection['protected_images']
        indices, blocked = image_projection(count, protected, self.peak, self.block, self.pin)
        omitted = {image_key(images[i]) for i in indices}
        parts = render(blocks, omitted)
        image_keys = list(map(image_key, images))
        sent = set(image_keys) - omitted
        recent = route['max_context_images'] - route['context_image_block']
        image_count, text_bytes = projection_size(parts)
        image_delta, text_delta = image_count - observed_size[0], text_bytes - observed_size[1]
        # The host heuristic uses UTF-16 code units. The available part sizes are UTF-8 bytes.
        prompt_delta = round(Decimal(image_delta * IMAGE_CHARS + text_delta) / HOST_CHARS_PER_TOKEN)
        # Context estimates use the max of the message heuristic and the usage-based
        # estimate, which can carry the previous reply's input length into this request.
        heuristic = context['heuristic_tokens'] + prompt_delta
        usage_estimate = context['tokens'] + self.prompt_delta if context['usage_tokens'] else 0
        if context['usage_tokens'] and context['heuristic_tokens'] == context['tokens']:
            # The usage-based branch is masked by the heuristic. Using the published
            # maximum as its baseline yields a conservative check at the recorded limit.
            usage_estimate = max(context['usage_tokens'], usage_estimate)
        estimate = max(0, heuristic, usage_estimate)
        input_limit = route['model']['contextWindow'] - route['model']['maxTokens']
        cfg = route.get('context_cut')
        cut_applied = bool(cut and cut['outcome'] == 'cut')
        totals = self.totals
        totals['requests'] += 1
        totals['eviction_rewrites'] += bool(self.sent & omitted)
        if omitted:
            totals['min_after_omission'] = min(totals.get('min_after_omission', len(sent)), len(sent))
        totals['retained_image_sum'] += len(sent)
        totals['max_images'] = max(totals['max_images'], len(sent))
        totals['over_recorded_peak'] += len(sent) > route['max_context_images']
        totals['over_policy_peak'] += len(sent) > self.peak
        totals['blocked'] += blocked
        totals['latest_batch_lost'] += len(omitted.intersection(image_keys[count - protected:]))
        missing_recent = len(omitted.intersection(image_keys[max(0, count - recent):]))
        totals['recent_window_missing'] += missing_recent
        totals['requests_missing_recent'] += bool(missing_recent)
        totals['hard_limit_failures'] += estimate >= input_limit
        totals['max_estimated_input_tokens'] = max(totals['max_estimated_input_tokens'], estimate)
        if cfg:
            totals['above_high_mark'] += estimate - briefing_tokens > cfg['high_mark']
            totals['cuts_above_low_mark'] += cut_applied and estimate - briefing_tokens > cfg['low_mark']
            totals['cuts_above_image_target'] += cut_applied and count > self.peak - self.block
        totals['applied_cuts'] += cut_applied
        previous_cached = None
        if usage is not None:
            pure_append = (None if self.previous is None else
                           common_prefix(self.previous, parts) == len(self.previous))
            write, uncached, read = estimate_usage(
                usage, image_delta, text_delta, calibration,
                pure_append=pure_append, previous_cached=self.previous_cached)
            previous_cached = read + write
            if self.name == 'baseline':
                totals['usage_mismatches'] += (write, uncached, read) != (
                    usage['cacheWrite'], usage['input'], usage['cacheRead'])
            totals['write_tokens_saved'] += usage['cacheWrite'] - write
            totals['usd_saved'] += (charge(usage['cacheWrite'] - write, rates['cacheWrite'])
                                    + charge(usage['input'] - uncached, rates['input'])
                                    + charge(usage['cacheRead'] - read, rates['cacheRead']))
        self.previous, self.previous_cached = parts, previous_cached
        self.sent, self.prompt_delta = sent, prompt_delta
        return parts, indices, blocked


def new_policies(route):
    peak, block = route['max_context_images'], route['context_image_block']
    return [
        Projection('baseline', peak, block),
        Projection('modest-stride', peak, min(peak, block + max(1, (peak - block + 3) // 4))),
        Projection('larger-stride', peak, peak),
        Projection('cut-aligned', peak + block, block),
        Projection('head-pinned', peak, block, max(1, block // 4)),
    ]


def indexed(events, kind):
    return {event.fields['request_id']: event for event in events if event.type == kind}


@dataclass
class ActorTrace:
    events: tuple[HostEvent, ...]
    route: dict
    manifests: dict
    completions: dict
    coverage: list[int] | None = None  # covered turns at each foreground request, from a recorded schedule

    @property
    def billing_group(self):
        opening = next(iter(self.manifests.values()))
        system_prompt = tuple(part['sha256'] for part in opening['parts'] if part['role'] == 'system')
        return json.dumps(self.route['model'], sort_keys=True), system_prompt


def calibrate_billing(actors):
    """Fit token deltas on adjacent foreground requests with an unchanged prefix."""
    text_rates, image_appends, break_reads = [], [], []
    append_samples = append_matches = 0
    for actor in actors:
        previous_count, previous_usage = None, None
        for request_id, manifest in actor.manifests.items():
            completion = actor.completions.get(request_id)
            response = completion.fields if completion else {}
            usage = response['usage'] if response.get('usage_available') else None
            prefix = manifest['reused_prefix_parts']
            if usage is not None and previous_count is not None:
                if prefix < previous_count:
                    break_reads.append(usage['cacheRead'])
                elif previous_usage is not None:
                    append_samples += 1
                    append_matches += usage['cacheRead'] == previous_usage['cacheRead'] + previous_usage['cacheWrite']
                    added_tokens = prompt_size(usage) - prompt_size(previous_usage)
                    images, text_bytes = projection_size(manifest['parts'][prefix:])
                    if added_tokens > 0 and images == 0 and text_bytes > 0:
                        text_rates.append(Decimal(text_bytes) / added_tokens)
                    elif added_tokens > 0 and images == 1:
                        image_appends.append((added_tokens, text_bytes))
            previous_count, previous_usage = manifest['part_count'], usage

    text_rate = round(median(text_rates), 6) if text_rates else HOST_CHARS_PER_TOKEN
    image_rates = [tokens - text_bytes / text_rate for tokens, text_bytes in image_appends
                   if tokens > text_bytes / text_rate]
    image_rate = round(median(image_rates), 6) if image_rates else IMAGE_CHARS / HOST_CHARS_PER_TOKEN
    floor = median_low(break_reads) if break_reads else 0
    return BillingCalibration(image_rate, text_rate, floor, len(text_rates), len(image_rates), len(break_reads),
                              break_reads.count(floor), append_samples, append_matches)


def response_accounting(events, starts, settled, sealed):
    """Use counted charges and reconcile each response's cumulative settlement. A current trace's counted charge is
    its `reported_cost_usd` (canonical USD, `null` when the provider reported none); a sealed one also records the
    `counted_cost_usd` it must match."""
    spend = Counter()
    large_reflections = Counter()
    running = Decimal(0)
    for event in events:
        if event.type != 'response-complete':
            continue
        row = event.fields
        start = starts[row['request_id']]
        counted_text = row['counted_cost_usd'] if sealed else row['reported_cost_usd']
        if counted_text != row['reported_cost_usd']:
            raise ValueError(f'line {event.line}: counted and reported response costs differ')
        counted = Decimal(counted_text) if counted_text is not None else Decimal(0)
        running += counted
        if running != Decimal(row['spent_usd']):
            raise ValueError(f'line {event.line}: response spend does not reconcile')
        purpose = start.purpose or attempt_purpose(start.fields)
        spend[purpose] += counted
        spend['responses_without_reported_cost'] += row['reported_cost_usd'] is None
        usage = row['usage'] if row.get('usage_available') else None
        if purpose == 'reflection' and usage is not None and usage['cacheWrite'] > LARGE_WRITE:
            large_reflections['large_reflection_responses'] += 1
            large_reflections['large_reflection_write_tokens'] += usage['cacheWrite']
            large_reflections['large_reflection_reported_usd'] += counted
    if running != Decimal(settled['spent_usd']):
        raise ValueError('response spend does not reconcile with settlement')
    return spend, large_reflections


def transition_cost(usage, rates, warm):
    if usage is None:
        return {}
    write, uncached = usage['cacheWrite'], usage['input']
    result = dict(cache_write_tokens=write, uncached_input_tokens=uncached, cache_read_tokens=usage['cacheRead'],
                  fresh_prompt_tokens=write + uncached, cache_write_usd=charge(write, rates['cacheWrite']),
                  fresh_input_premium_usd=premium(write, uncached, rates))
    if warm is not None:
        warm_id, warm_usage = warm
        excess_write, excess_uncached = write - warm_usage['cacheWrite'], uncached - warm_usage['input']
        result.update(warm_reference_request_id=warm_id,
                      excess_fresh_tokens_vs_warm=excess_write + excess_uncached,
                      excess_premium_vs_warm_usd=premium(excess_write, excess_uncached, rates))
    return result


def read_actor(path, route, archive):
    sealed = archive is not None
    events = tuple(iter_historical_host(path, path.parent.name, archive))
    host = events[0].fields
    if events[-1].type != 'settled':
        raise ValueError('expected a settled host trace')
    for key in ('schema', 'max_context_images', 'context_image_block', 'context_cut'):
        if host[key] != route[key]:
            raise ValueError(f'host-start and route disagree on {key}')
    telemetry = host['telemetry_version']
    if sealed and telemetry not in (13, 14):
        raise ValueError(f'unsupported manifest replay from sealed telemetry {telemetry}')
    if not sealed and (host['schema'], telemetry) != (HOST_SCHEMA, HOST_TELEMETRY):
        raise ValueError(f'unsupported manifest replay: expected {HOST_SCHEMA} telemetry {HOST_TELEMETRY}')
    manifests = replay_manifests(events)
    starts = indexed(events, 'request-start')
    expected = {key for key, event in starts.items() if (event.purpose or attempt_purpose(event.fields)) == 'player'}
    if not expected or expected != manifests.keys():
        raise ValueError('foreground request starts and exact manifests differ')
    return ActorTrace(events, route, manifests, indexed(events, 'response-complete'))


def scheduled_cut(route, context, cut, briefing_tokens, turn, covered):
    """What a recorded schedule makes of the request at `turn` (from 0), whose context holds `turn` earlier turns of
    which the schedule covers `covered`. A recorded cut decision (`cut`, none on a retry) is `covered` when the
    covered turns reach the cut's `min_free`, an `uncovered-fallback` when they do not but the context is past the
    uncovered high mark with `min_free` turns to cut, else `held-back`. `headroom_tokens` is what the recorded context
    estimate leaves below the model's input limit."""
    config, model = route['context_cut'], route['model']
    limit = model['contextWindow'] - model['maxTokens']
    eligible = min(covered, turn)
    row = dict(covered_turns=eligible, uncovered_turns=turn - eligible, projected_cut=None,
               headroom_tokens=limit - context['tokens'])
    if cut is not None and config:
        uncovered_high = min(max(config['high_mark'], limit - config['low_mark']), ceil(config['high_mark'] * 5 / 3))
        pressure = context['tokens'] - briefing_tokens > uncovered_high
        row['projected_cut'] = ('covered' if eligible >= config['min_free'] else
                                'uncovered-fallback' if pressure and turn >= config['min_free'] else 'held-back')
    return row


def analyze_actor(actor, calibration):
    events, route, manifests, completions = actor.events, actor.route, actor.manifests, actor.completions
    starts = indexed(events, 'request-start')
    recorded_projections = indexed(events, 'context-image-projection')
    estimates = indexed(events, 'context-estimate')
    cuts = indexed(events, 'context-cut')
    telemetry = events[0].fields['telemetry_version']
    spend, observed_totals = response_accounting(events, starts, events[-1].fields, telemetry in (13, 14))

    policies = new_policies(route)
    content = defaultdict(list)
    rows = []
    previous, previous_sent, previous_omitted = [], set(), set()
    previous_id, previous_logical = None, None
    reflections, reflection_commits, reflection_in_flight = set(), [], set()
    deliveries = defaultdict(list)
    for event in events:
        row = event.fields
        if event.type == 'knowledge-delivery' and row.get('outcome') == 'delivered':
            deliveries[row['receiving_player_request_id']].append(row)
    first_briefing = next((r for r in deliveries[next(iter(manifests))] if r['kind'] == 'briefing'), None)
    briefing_tokens = tokens(chars(first_briefing['text'])) if first_briefing else 0
    warm = {}
    turn_of = {}  # each logical foreground request's turn (from 0), as a recorded schedule counts turns
    for event in events:
        row = event.fields
        request_id = row.get('request_id')
        if event.type == 'tool-result':
            items = row['result'].get('content') or []
            refs = tuple(image_ref(item) for item in items if item.get('type') == 'image_reference')
            if refs:
                content[(row['tool_call_id'], refs)].append(items)
        elif event.type == 'working-state-commit' and row.get('cause') == 'reflection':
            reflection_commits.append(request_id)
        elif event.type in ('request-start', 'response-complete') and request_id not in manifests:
            start = starts[request_id]
            if (start.purpose or attempt_purpose(start.fields)) == 'reflection':
                reflections.add(request_id)
                if event.type == 'request-start':
                    reflection_in_flight.add(request_id)
                else:
                    reflection_in_flight.discard(request_id)
        if event.type != 'context-manifest' or request_id not in manifests:
            continue

        start = starts[request_id].fields
        logical = start.get('logical_request_id', request_id)
        if logical not in recorded_projections or logical not in estimates:
            raise ValueError(f'{request_id}: missing logical projection or context estimate')
        projection = recorded_projections[logical].fields
        context = estimates[logical].fields
        cut = cuts[logical].fields if logical in cuts else None
        retry = logical == previous_logical
        turn = turn_of.setdefault(logical, len(turn_of))
        cut_applied = bool(cut and cut['outcome'] == 'cut' and not retry)
        if cut_applied:
            briefing_tokens = cut['briefing_tokens']
        manifest = manifests[request_id]
        observed = [{k: v for k, v in part.items() if k != 'index'} for part in manifest['parts']]
        reuse = manifest['reused_prefix_parts']
        if manifest['base_request_id'] != previous_id or reuse != common_prefix(previous, observed):
            raise ValueError(f'{request_id}: manifest is not the longest prefix against the previous attempt')
        blocks, images = decode_projection(observed, content)
        omitted = {image_key(p) for p in images if p['state'] == 'omitted'}
        sent = {image_key(p) for p in images if p['state'] == 'sent'}
        if (projection['input_images'], projection['retained_images'], projection['omitted_images']) != (
                len(images), len(sent), len(omitted)):
            raise ValueError(f'{request_id}: manifest and projection image counts differ')
        if [i for i, p in enumerate(observed) if p.get('state') == 'omitted'] != manifest['omitted_image_indexes']:
            raise ValueError(f'{request_id}: manifest and omitted indexes differ')
        image_bytes = sum(p['bytes'] for p in images if p['state'] == 'sent')
        if start.get('image_parts', len(sent)) != len(sent) or start.get('image_bytes', image_bytes) != image_bytes:
            raise ValueError(f'{request_id}: manifest and payload image sizes differ')

        response = completions[request_id].fields if request_id in completions else {}
        usage = response['usage'] if response.get('usage_available') else None
        rates = rates_for(route, response) if usage is not None else None
        if usage is not None:
            observed_totals['foreground_cache_write_tokens'] += usage['cacheWrite']
        else:
            observed_totals['missing_foreground_usage'] += 1
        observed_size = projection_size(observed)
        for policy in policies:
            parts, indices, blocked = policy.evaluate(
                route=route, blocks=blocks, images=images, observed_size=observed_size,
                projection=projection, context=context, cut=cut if not retry else None,
                briefing_tokens=briefing_tokens, usage=usage, rates=rates, calibration=calibration)
            if policy.name == 'baseline':
                if parts != observed or blocked != projection['blocked']:
                    diff = common_prefix(parts, observed)
                    raise ValueError(f'{request_id}: baseline does not reproduce manifest at part {diff}')
                actual_omissions = [dict(tool_call_id=images[i]['tool_call_id'],
                                         image_index=images[i]['image_index'], sha256=images[i]['sha256'])
                                    for i in indices]
                preview = projection['omissions']
                if actual_omissions[:16] != preview:
                    raise ValueError(f'{request_id}: baseline does not reproduce omission provenance')

        scheduled = None
        if actor.coverage is not None:
            scheduled = scheduled_cut(route, context, cut if not retry else None, briefing_tokens, turn, actor.coverage[turn])
            observed_totals['scheduled_requests'] += 1
            if scheduled['projected_cut'] is not None:
                observed_totals[f'scheduled_cut_{scheduled["projected_cut"]}'.replace('-', '_')] += 1
            observed_totals['scheduled_applied_cuts_not_covered'] += cut_applied and scheduled['projected_cut'] != 'covered'
            observed_totals['scheduled_requests_without_headroom'] += scheduled['headroom_tokens'] <= 0
        evicted = previous_sent & omitted
        introduced_omissions = omitted - previous_omitted
        updates = [r['version'] for r in deliveries[request_id] if r['kind'] == 'update']
        event_class = 'append-or-retry'
        if introduced_omissions:
            event_class = 'image-eviction'
            if reflection_commits:
                event_class += '+reflection'
            if cut_applied:
                event_class += '+cut'
            if updates:
                event_class += '+knowledge-update'
        elif cut_applied:
            event_class = 'context-cut'
        elif reuse < len(previous):
            event_class = 'other-prefix-change'

        endpoint = (response.get('reported_provider') or '').casefold()
        reference_key = endpoint, projection['protected_images']
        detail = dict(request_id=request_id, logical_request_id=logical, retry=retry, event=event_class,
                      previous_part_count=len(previous), part_count=len(observed), reused_prefix_parts=reuse,
                      first_change=first_change(previous, observed), evicted_images=len(evicted),
                      newly_omitted_images=len(introduced_omissions),
                      evicted_image_bytes=sum(p['bytes'] for p in images if image_key(p) in evicted),
                      retained_images=len(sent), omitted_images=len(omitted),
                      sent_image_delta=len(sent) - len(previous_sent),
                      reflection_activity=sorted(reflections), reflection_commits=reflection_commits,
                      reflection_in_flight=sorted(reflection_in_flight),
                      knowledge_updates=updates,
                      cut=dict(outcome=cut['outcome'], triggers=cut['triggers'],
                               **{k: cut[k] for k in ('cut_result', 'uncovered_turns', 'images_before',
                                                    'images_after', 'tokens_before', 'tokens_after') if k in cut})
                      if cut and not retry else None,
                      reported_cost_usd=response.get('reported_cost_usd'),
                      counted_cost_usd=response.get('counted_cost_usd', response.get('reported_cost_usd')),
                      spent_usd=response.get('spent_usd'), **({} if scheduled is None else dict(scheduled=scheduled)))
        if usage is not None:
            detail.update(transition_cost(usage, rates, warm.get(reference_key)))
        rows.append(detail)
        observed_totals[event_class] += 1
        observed_totals['applied_cuts'] += cut_applied
        observed_totals['covered_cuts'] += cut_applied and cut.get('uncovered_turns') == 0
        observed_totals['cuts_triggered_by_image_peak_only'] += cut_applied and cut['triggers'] == ['image_peak']
        if introduced_omissions:
            observed_totals['eviction_responses'] += bool(response)
            observed_totals['eviction_reflection_activity'] += bool(reflections or reflection_in_flight)
            observed_totals['eviction_reflection_in_flight'] += bool(reflection_in_flight)
            observed_totals['eviction_held_cut'] += bool(cut and cut['outcome'] == 'held-back')
            observed_totals['evicted_images'] += len(evicted)
            if response.get('reported_cost_usd') is not None:
                observed_totals['eviction_reported_usd'] += Decimal(response['reported_cost_usd'])
            if usage is not None:
                for key in ('cache_write_tokens', 'uncached_input_tokens', 'fresh_prompt_tokens',
                            'cache_write_usd', 'fresh_input_premium_usd', 'excess_fresh_tokens_vs_warm',
                            'excess_premium_vs_warm_usd'):
                    observed_totals[f'eviction_{key}'] += detail.get(key, 0)
                observed_totals['evictions_with_warm_reference'] += 'warm_reference_request_id' in detail
                if usage['cacheWrite'] > LARGE_WRITE:
                    observed_totals['large_eviction_responses'] += 1
                    observed_totals['large_eviction_write_tokens'] += detail['cache_write_tokens']
                    observed_totals['large_eviction_cache_write_usd'] += detail['cache_write_usd']
                    if response.get('reported_cost_usd') is not None:
                        observed_totals['large_eviction_reported_usd'] += Decimal(response['reported_cost_usd'])
        if (usage is not None and usage['cacheRead'] > 0 and previous and reuse == len(previous)
                and not retry and not introduced_omissions and not reflection_commits and not updates):
            warm[reference_key] = (request_id, usage)

        previous, previous_id, previous_logical = observed, request_id, logical
        previous_sent, previous_omitted = sent, omitted
        reflections, reflection_commits = set(), []

    return dict(telemetry_version=telemetry, observed=observed_totals,
                spend=spend, policies={p.name: p.totals for p in policies}, requests=rows,
                limits=dict(image_peak=route['max_context_images'], image_block=route['context_image_block'],
                            context_cut=route['context_cut'],
                            hard_limit=route['model']['contextWindow'] - route['model']['maxTokens']))


def totals_for(actors):
    spend = Counter()
    observed = Counter()
    policies = {name: Counter() for name in actors[0]['policies']}
    for actor in actors:
        spend.update(actor['spend'])
        observed.update(actor['observed'])
        for name, totals in actor['policies'].items():
            target = policies[name]
            for key, value in totals.items():
                if key.startswith('max_'):
                    target[key] = max(target[key], value)
                elif key == 'min_after_omission':
                    target[key] = min(target.get(key, value), value)
                else:
                    target[key] += value
    result = {}
    total_spend = spend['player'] + spend['reflection']
    for name, row in policies.items():
        result[name] = dict(row, mean_retained_images=round(Decimal(row['retained_image_sum']) / row['requests'], 3),
                            percent_player_plus_reflection_saved=round(100 * row['usd_saved'] / total_spend, 5)
                            if total_spend else None)
    spend['player_plus_reflection'] = total_spend
    return dict(foreground_attempts=sum(len(a['requests']) for a in actors),
                actors=len(actors), spend=spend, observed=observed, policies=result)


def actor_names(run, archived):
    """The run's actor directories in admission order: numeric `actor-<N>` for a current run, sorted names for a
    sealed one."""
    if archived:
        names = sorted(p.name for p in (run / 'actors').iterdir() if p.is_dir())
    else:
        names = list_actor_dirs(run)
    if not names:
        raise ValueError(f'{run}: no actor directories')
    return names


def read_run_traces(run, schedule=None):
    """The run's actors by directory and, with a schedule, what replaying it over the run left in and out."""
    archive = run_archive_entry(run)
    if archive is None and (run / 'manifest.json').exists():
        read_manifest(run)
    actors = {}
    for name in actor_names(run, archive is not None):
        directory = run / 'actors' / name
        try:
            route = read_json_file(directory / 'route.json') if (directory / 'route.json').exists() else read_json_file(run / 'route.json')
            actors[directory] = read_actor(directory / 'host.jsonl', route, archive)
        except (EvaluationError, KeyError, OSError, TypeError, ValueError) as error:
            raise ValueError(f'{directory}: {error}') from error
    replayed = None
    if schedule is not None:
        lineage, _ = read_lineage([run])
        placed = lineage[0]
        changes = check_schedule(schedule, placed.directories, archived=placed.archived)
        by_actor, left_out = schedule_coverage(placed, changes, turn_starts(placed))
        for actor_id, limits in by_actor.items():
            actors[run / 'actors' / placed.directories[placed.facts.actors.index(actor_id)]].coverage = limits
        replayed = dict(read=len(changes), applied=len(changes) - left_out, left_out=left_out)
    return actors, replayed


def read_runs(paths, details, schedule=None):
    if schedule is not None and len(paths) != 1:
        raise ValueError(f'a schedule is replayed over exactly one run; {len(paths)} were given')
    kinds = {run_archive_entry(path) is not None for path in paths}
    if len(kinds) > 1:
        raise ValueError('current and sealed historical runs are never replayed together; select one kind')
    traces = []
    replayed = {}
    for path in paths:
        actors, replayed[path] = read_run_traces(path, schedule)
        traces.append((path, actors))
    groups = defaultdict(list)
    for _, actors in traces:
        for actor in actors.values():
            groups[actor.billing_group].append(actor)
    calibrations = {group: calibrate_billing(actors) for group, actors in groups.items()}

    runs, all_actors = [], []
    for path, actors in traces:
        breakdown = {}
        for directory, actor in actors.items():
            calibration = calibrations[actor.billing_group]
            try:
                result = analyze_actor(actor, calibration)
            except (EvaluationError, KeyError, OSError, TypeError, ValueError) as error:
                raise ValueError(f'{directory}: {error}') from error
            result['billing_calibration'] = asdict(calibration)
            breakdown[directory.name] = result
        run_actors = list(breakdown.values())
        all_actors.extend(run_actors)
        output = dict(run=run_name(path), **totals_for(run_actors))
        if replayed[path] is not None:
            output['schedule'] = replayed[path]
        output['actor_breakdown'] = {
            key: actor if details else {k: v for k, v in actor.items() if k != 'requests'}
            for key, actor in breakdown.items()
        }
        runs.append(output)
    return dict(total=totals_for(all_actors), runs=runs,
                billing_calibrations=[asdict(calibration) for calibration in calibrations.values()])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', metavar='RUN_DIR', nargs='+', type=Path)
    parser.add_argument('--details', action='store_true', help='also emit every foreground attempt and its exact manifest diff')
    parser.add_argument('--schedule', type=Path, help='a curator-coverage-schedule file (/2 current, /1 sealed) replayed over the one run')
    args = parser.parse_args(argv)
    try:
        schedule = None if args.schedule is None else json.loads(args.schedule.read_text())
        output = read_runs(args.runs, args.details, schedule)
    except (EvaluationError, OSError, ValueError) as error:
        parser.exit(1, f'{parser.prog}: {error}\n')
    print(json.dumps(output, indent=2, sort_keys=True,
                     default=lambda value: format(value, 'f') if isinstance(value, Decimal) else None))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
