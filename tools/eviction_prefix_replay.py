#!/usr/bin/env python3
"""Replay the image projections of current (player-host/20, telemetry 20) and sealed historical (player-host/13, /14,
/17 through /19) runs without a provider or the game. A run is read as the kind its manifest and archive index
identify: a current run's actors `actor-<N>` in numeric order, a sealed run through `harness/historical/`.
One command never mixes the two kinds. `--schedule FILE` (one run) replays each
request's covered prefix from the recorded curator coverage to project each recorded cut, its uncovered-cut fallback
and the request's headroom. `--coordinated` compares fixed-cap, fixed-stride image policies using the
host's recorded covered cuts as boundaries. Add `--wire-codec lossless_webp` to project the one-block
candidate with the runtime codec. `--wire-transcoding` benchmarks the tracked sealed source
PNGs and projects their encoded sizes onto the observed requests."""
from __future__ import annotations

import argparse
from base64 import b64encode
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from itertools import takewhile
from math import ceil
import json
from pathlib import Path
from statistics import median, median_low
import sys
from time import perf_counter_ns

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness.evaluation.core.context import replay_manifests  # noqa: E402
from harness.evaluation.core.records import EvaluationError  # noqa: E402
from harness.evaluation.core.sources import (  # noqa: E402
    HOST_SCHEMA, HOST_TELEMETRY, HostEvent, attempt_purpose, read_json_file, read_manifest, run_name,
)
from harness.contracts import CURATOR_RUNNER_POLL
from harness.historical import schedule as historical_schedule
from harness.historical import iter_historical_host, run_archive_entry  # noqa: E402
from harness.watch_terminal import list_actor_dirs  # noqa: E402
from tools.memory_screen_checks import (  # noqa: E402
    coverage_wait_diagnosis, read_lineage, replay_schedule,
)
from tools.replay_helpers import IMAGE_CHARS, chars, tokens  # noqa: E402
from tools.player_host.image_wire import lossless_webp  # noqa: E402

MILLION = Decimal(1_000_000)
LARGE_WRITE = 30_000
IMAGE_HEADER = 'Attached image(s) from tool result:'
RATE_FIELDS = ('input', 'output', 'cacheRead', 'cacheWrite')
HOST_CHARS_PER_TOKEN = Decimal('3.5')
DEFAULT_PAYLOAD_LIMIT = 20 << 20
WIRE_ENVELOPE_MARGIN = 64 << 10
PROJECTION_PAYLOAD_LIMIT = DEFAULT_PAYLOAD_LIMIT - WIRE_ENVELOPE_MARGIN
WIRE_BYTES_CUT_WATERMARK = DEFAULT_PAYLOAD_LIMIT * 85 // 100


def text_part(role, kind, text):
    raw = text.encode()
    return dict(role=role, kind=kind, bytes=len(raw), sha256=sha256(raw).hexdigest())


IMAGE_HEADER_PART = text_part('user', 'text', IMAGE_HEADER)
BRIDGE_PART = text_part('assistant', 'text', 'I have processed the tool results.')


def image_key(part):
    return part.get('tool_call_id'), part.get('image_index'), source_digest(part), part.get('source_id')


def image_slot_key(part, occurrence=0):
    key = image_key(part)
    return (occurrence, key) if occurrence else key


def image_ref(part):
    return part['image_index'], source_digest(part), source_bytes(part)


def source_digest(part):
    return part.get('source_sha256', part['sha256'])


def source_bytes(part):
    return part.get('source_bytes', part['bytes'])


def marker(part):
    source = part.get('source_id')
    provenance = f'source_id={source}; ' if source is not None else ''
    reread = f' To see this frame again, read source_id {source} with player_source.' if source is not None else ''
    return ('Historical pixels omitted from this request by frozen image policy; '
            f'toolCallId={part["tool_call_id"]}; {provenance}image_index={part["image_index"]}; '
            f'SHA256={source_digest(part)}. Pixels were not reread; this marker grants no authority or source-read proof.'
            f'{reread}')


def canonical_image(part):
    if 'source_sha256' not in part:
        return part
    return dict({k: v for k, v in part.items() if k not in ('media_type', 'source_sha256', 'source_bytes')},
                sha256=source_digest(part), bytes=source_bytes(part))


def wire_image(part, encodings):
    if encodings is None:
        return part
    projected = encodings.get(source_digest(part))
    if projected is None:
        return canonical_image(part)
    original, size, digest = projected
    if original != source_bytes(part):
        raise ValueError(f'{source_digest(part)}: source image length differs from wire projection')
    return dict(part, media_type='image/webp', bytes=size, sha256=digest,
                source_bytes=original, source_sha256=source_digest(part))


@dataclass
class Result:
    part: dict
    images: list[dict]
    content: list[dict]
    occurrence: int = 0
    slot_id: int | None = None

    def slot_key(self, image):
        if self.slot_id is not None:
            return (self.slot_id, image_key(image))
        return image_slot_key(image, self.occurrence)

    def render(self, omitted, encodings=None):
        if not self.images:
            return [self.part], []
        by_index = {p['image_index']: p for p in self.images}
        hidden, sent, texts = [], [], []
        for item in self.content:
            if item['type'] == 'text':
                texts.append(item['text'])
            elif item['type'] == 'image_reference':
                image = by_index[item['image_index']]
                slot = self.slot_key(image)
                if slot in omitted:
                    hidden.append(dict(canonical_image(image), role='tool', state='omitted'))
                    texts.append(marker(image))
                else:
                    sent.append(dict(wire_image(image, encodings), role='user', state='sent'))
        body = '\n'.join(texts)
        if not body.strip():
            body = '(see attached image)' if sent else '(no tool output)'
        changed = text_part('tool', 'tool_result_text', body)
        return [dict(self.part, **changed), *hidden], sent


@dataclass
class Batch:
    results: list[Result]
    bridge: dict | None = None

    def render(self, omitted, encodings=None, *, next_is_user=False, requires_bridge=None):
        parts, images = [], []
        for result in self.results:
            body, sent = result.render(omitted, encodings)
            parts.extend(body)
            images.extend(sent)
        bridge_needed = (self.bridge is not None) if requires_bridge is None else bool(requires_bridge)
        bridge = self.bridge if self.bridge is not None else BRIDGE_PART
        if images:
            if bridge_needed:
                parts.append(bridge)
            parts.extend([IMAGE_HEADER_PART, *images])
        elif bridge_needed and next_is_user:
            parts.append(bridge)
        return parts


def decode_projection(parts, result_content, *, requires_bridge=None, ordered_results=None,
                      real_assistant_after_batches=None, prefix_results=None,
                      new_turn_content=None, allow_ambiguous=False):
    """Rejoin each tool result with its images from the adapter's shared wrapper."""
    blocks, images = [], []
    ambiguous_decode = False
    total_in_manifest = Counter(p['tool_call_id'] for p in parts if p['kind'] == 'tool_result_text')
    call_occurrence = Counter()
    seen_slots = set()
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
            call_id = parts[end]['tool_call_id']
            result = Result(parts[end], [], [], call_occurrence[call_id])
            call_occurrence[call_id] += 1
            end += 1
            while end < len(parts) and parts[end].get('state') == 'omitted':
                result.images.append(parts[end])
                end += 1
            results.append(result)
        bridge = None
        if (requires_bridge is not False and end + 1 < len(parts)
                and parts[end] == BRIDGE_PART and parts[end + 1].get('role') == 'user'):
            batch_sig = tuple((r.part['tool_call_id'], r.occurrence) for r in results)
            if isinstance(real_assistant_after_batches, dict):
                excluded_next = real_assistant_after_batches.get(batch_sig)
                is_real_narration = (
                    parts[end + 1] != IMAGE_HEADER_PART
                    and batch_sig in real_assistant_after_batches
                    and (excluded_next is None or parts[end + 1] != excluded_next)
                )
            else:
                is_real_narration = (
                    parts[end + 1] != IMAGE_HEADER_PART
                    and real_assistant_after_batches is not None
                    and batch_sig in real_assistant_after_batches
                )
            if not is_real_narration:
                bridge = parts[end]
                end += 1
        if end < len(parts) and parts[end] == IMAGE_HEADER_PART:
            end += 1
            by_call = defaultdict(list)
            for r in results:
                by_call[r.part['tool_call_id']].append(r)
            sent_by_call = defaultdict(list)
            while end < len(parts) and parts[end].get('state') == 'sent':
                sent_by_call[parts[end]['tool_call_id']].append(parts[end])
                end += 1
            for cid, sent_list in sent_by_call.items():
                candidates = by_call[cid]
                if len(candidates) == 1:
                    candidates[0].images.extend(sent_list)
                    continue
                def _matches(res, run, expected=None):
                    combined = sorted([*res.images, *run], key=lambda p: p['image_index'])
                    if len({p['image_index'] for p in combined}) != len(combined):
                        return False
                    refs = tuple(map(image_ref, combined))
                    if expected is not None:
                        exp_refs, exp_items = expected
                        if exp_refs != refs:
                            return False
                        if exp_items is None:
                            return True
                        if not combined:
                            body = '\n'.join(i['text'] for i in exp_items if i['type'] == 'text')
                            if not body.strip():
                                body = '(no tool output)'
                            return dict(res.part, **text_part('tool', 'tool_result_text', body)) == res.part
                        obs_omitted = {image_slot_key(p, res.occurrence) for p in combined if p['state'] == 'omitted'}
                        probe = Result(res.part, combined, exp_items, res.occurrence)
                        return probe.render(obs_omitted)[0][0] == res.part
                    key = (cid, refs)
                    obs_omitted = {image_slot_key(p, res.occurrence) for p in combined if p['state'] == 'omitted'}
                    for cand in reversed(result_content.get(key, ())):
                        probe = Result(res.part, combined, cand, res.occurrence)
                        if probe.render(obs_omitted)[0][0] == res.part:
                            return True
                    return False

                seq = (ordered_results or {}).get(cid)
                prefix = (prefix_results or {}).get(cid)
                matched = None
                total_occ = total_in_manifest[cid]
                if prefix is not None and all(res.occurrence < len(prefix) for res in candidates):
                    window = [prefix[res.occurrence] for res in candidates]
                    cursor = 0
                    chosen = []
                    ok = True
                    for pos, (res, exp) in enumerate(zip(candidates, window)):
                        exp_refs, _ = exp
                        need = len(exp_refs) - len(res.images)
                        if need < 0 or cursor + need > len(sent_list):
                            ok = False
                            break
                        chunk = sent_list[cursor:cursor + need]
                        cursor += need
                        if not _matches(res, chunk, expected=exp):
                            ok = False
                            break
                        if chunk:
                            chosen.append((pos, chunk))
                    if ok and cursor == len(sent_list):
                        matched = chosen
                elif seq and len(seq) >= total_occ:
                    # The manifest holds the newest `total_occ` surviving occurrences of `cid`;
                    # consume each candidate's exact expected sent count (ordered refs minus omissions).
                    base_off = len(seq) - total_occ
                    window = [seq[base_off + res.occurrence] for res in candidates]
                    cursor = 0
                    chosen = []
                    ok = True
                    for pos, (res, exp) in enumerate(zip(candidates, window)):
                        exp_refs, _ = exp
                        need = len(exp_refs) - len(res.images)
                        if need < 0 or cursor + need > len(sent_list):
                            ok = False
                            break
                        chunk = sent_list[cursor:cursor + need]
                        cursor += need
                        if not _matches(res, chunk, expected=exp):
                            ok = False
                            break
                        if chunk:
                            chosen.append((pos, chunk))
                    if ok and cursor == len(sent_list):
                        matched = chosen
                if matched is None:
                    solutions = []
                    def _assign_slices(s_idx, c_idx, chosen):
                        if len(solutions) > 1:
                            return
                        if c_idx == len(candidates):
                            if s_idx == len(sent_list):
                                solutions.append(chosen)
                            return
                        # Try assigning 0 or more strictly increasing sent images to candidates[c_idx].
                        if not candidates[c_idx].images or _matches(candidates[c_idx], []):
                            _assign_slices(s_idx, c_idx + 1, chosen)
                        chunk = []
                        for end_idx in range(s_idx, len(sent_list)):
                            if chunk and sent_list[end_idx]['image_index'] <= chunk[-1]['image_index']:
                                break
                            chunk = [*chunk, sent_list[end_idx]]
                            if _matches(candidates[c_idx], chunk):
                                _assign_slices(end_idx + 1, c_idx + 1, [*chosen, (c_idx, chunk)])
                    _assign_slices(0, 0, [])
                    if len(solutions) > 1:
                        if allow_ambiguous:
                            ambiguous_decode = True
                            matched = solutions[0]
                        else:
                            raise ValueError(f'ambiguous tool result image assignment for {cid}')
                    else:
                        matched = solutions[0] if solutions else None
                if matched is None:
                    raise ValueError(f'no matching tool result for {cid}')
                for pos, run in matched:
                    candidates[pos].images.extend(run)
        batch_by_cid = defaultdict(list)
        for result in results:
            result.images.sort(key=lambda p: p['image_index'])
            batch_by_cid[result.part['tool_call_id']].append(result)
        for result in results:
            if result.images:
                for p in result.images:
                    slot = (result.occurrence, image_key(p))
                    if slot in seen_slots:
                        raise ValueError('duplicate image identity in one request')
                    seen_slots.add(slot)
                observed = result.part
                observed_omitted = {image_slot_key(p, result.occurrence) for p in result.images if p['state'] == 'omitted'}
                cid = observed['tool_call_id']
                seq = (ordered_results or {}).get(cid)
                prefix = (prefix_results or {}).get(cid)
                total_occ = total_in_manifest[cid]
                matched_content = False
                if prefix is not None and result.occurrence < len(prefix):
                    exp_refs, exp_items = prefix[result.occurrence]
                    if exp_items is not None and exp_refs == tuple(map(image_ref, result.images)):
                        result.content = exp_items
                        if result.render(observed_omitted)[0][0] == observed:
                            matched_content = True
                elif seq and len(seq) >= total_occ:
                    base_off = len(seq) - total_occ
                    # Verify every result for `cid` in this batch aligns with the trailing `seq` window
                    # before trusting positional indexing (an SDK-only error without telemetry shifts `seq`).
                    batch_aligned = all(
                        0 <= base_off + r.occurrence < len(seq)
                        and seq[base_off + r.occurrence][0] == tuple(map(image_ref, r.images))
                        for r in batch_by_cid[cid]
                    )
                    if batch_aligned:
                        exp_refs, exp_items = seq[base_off + result.occurrence]
                        if exp_items is not None and exp_refs == tuple(map(image_ref, result.images)):
                            result.content = exp_items
                            if result.render(observed_omitted)[0][0] == observed:
                                matched_content = True
                if not matched_content:
                    refs_key = (cid, tuple(map(image_ref, result.images)))
                    if (new_turn_content is not None and prefix is not None
                            and result.occurrence >= len(prefix) and refs_key in new_turn_content):
                        content = new_turn_content[refs_key]
                    else:
                        content = result_content[refs_key]
                    # A reused call ID can name different results, even for the same frame; reject ambiguous layouts.
                    matches = []
                    for candidate in content:
                        result.content = candidate
                        if result.render(observed_omitted)[0][0] == observed:
                            matches.append(candidate)
                    if not matches:
                        raise ValueError(f'no matching tool result for {cid}')
                    if len({json.dumps(m, sort_keys=True, separators=(',', ':')) for m in matches}) > 1:
                        if allow_ambiguous:
                            ambiguous_decode = True
                        else:
                            raise ValueError(f'ambiguous tool result binding for {cid}')
                    result.content = matches[-1]
                images.extend(result.images)
        blocks.append(Batch(results, bridge))
    if allow_ambiguous:
        return blocks, images, ambiguous_decode
    return blocks, images


def _conversation_block_signature(block):
    if isinstance(block, Batch):
        return (
            'batch',
            tuple(
                (r.part['tool_call_id'], tuple(image_ref(p) for p in r.images),
                 json.dumps(r.content, sort_keys=True, separators=(',', ':')))
                for r in block.results
            ),
        )
    return ('part', block.get('role'), block.get('kind'), block.get('sha256'))


def assign_stable_result_ids(blocks, previous_history, next_result_id, *, cut_removed_turns=0):
    """Assign monotonic cross-request `slot_id`s to Batch results that survive across context cuts.

    Each entry in `previous_history` is `(sig, slot_ids, turn_id)` where `turn_id` is assigned per
    logical request append (or inferred from turn starts on an initial multi-turn snapshot), so
    cutting `cut_removed_turns` logical turns drops exact turn IDs even across narration-only or
    multi-part assistant turns.
    """
    current = [
        (_conversation_block_signature(b), b)
        for b in blocks
        if isinstance(b, Batch) or b.get('role') == 'assistant'
    ]
    cur_sigs = [sig for sig, _ in current]
    prev_sigs = [entry[0] for entry in previous_history]
    min_drop = 0
    if cut_removed_turns > 0 and previous_history:
        seen_turns: list[int] = []
        for idx, entry in enumerate(previous_history):
            turn_id = entry[2]
            if not seen_turns or seen_turns[-1] != turn_id:
                if len(seen_turns) == cut_removed_turns:
                    min_drop = idx
                    break
                seen_turns.append(turn_id)
        else:
            min_drop = len(previous_history)
    matched_k = len(prev_sigs)
    for k in range(min_drop, len(prev_sigs) + 1):
        suffix_len = len(prev_sigs) - k
        if suffix_len <= len(cur_sigs) and prev_sigs[k:] == cur_sigs[:suffix_len]:
            matched_k = k
            break
    matched_len = len(prev_sigs) - matched_k
    next_turn_id = max((entry[2] for entry in previous_history), default=-1) + 1
    new_history = []
    unmatched_has_asst = any(
        sig[0] == 'part' and sig[1] == 'assistant' for sig, _ in current[matched_len:]
    )
    unmatched_turn = next_turn_id
    for idx, (sig, block) in enumerate(current):
        if idx < matched_len:
            slot_ids = previous_history[matched_k + idx][1]
            turn_id = previous_history[matched_k + idx][2]
            if isinstance(block, Batch):
                for result, sid in zip(block.results, slot_ids):
                    result.slot_id = sid
        else:
            if not previous_history and idx > matched_len:
                # Initial multi-turn snapshot with no prior step-by-step history: split on turn starts.
                prev_sig = current[idx - 1][0]
                if unmatched_has_asst:
                    is_asst = sig[0] == 'part' and sig[1] == 'assistant'
                    prev_is_asst = prev_sig[0] == 'part' and prev_sig[1] == 'assistant'
                    if is_asst and not prev_is_asst:
                        unmatched_turn += 1
                elif sig[0] == 'batch':
                    unmatched_turn += 1
            turn_id = unmatched_turn
            if isinstance(block, Batch):
                slot_ids = tuple(range(next_result_id, next_result_id + len(block.results)))
                next_result_id += len(block.results)
                for result, sid in zip(block.results, slot_ids):
                    result.slot_id = sid
            else:
                slot_ids = ()
        new_history.append((sig, slot_ids, turn_id))
    return new_history, next_result_id


def render(blocks, omitted, encodings=None, *, followed_by_user=False, requires_bridge=None):
    parts = []
    for index, block in enumerate(blocks):
        if isinstance(block, Batch):
            if index + 1 < len(blocks):
                nxt = blocks[index + 1]
                next_is_user = not isinstance(nxt, Batch) and nxt.get('role') == 'user'
            else:
                next_is_user = followed_by_user
            parts.extend(block.render(omitted, encodings, next_is_user=next_is_user,
                                      requires_bridge=requires_bridge))
        else:
            parts.append(block)
    return parts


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


def base64_size(size):
    return 4 * ((size + 2) // 3)


def payload_upper_estimate(payload_bytes, images, omitted, encodings=None, *, image_keys=None):
    """Estimate changed request size from the logged JSON body, padding changed envelopes."""
    keys = image_keys if image_keys is not None else [image_key(image) for image in images]
    for image, slot_key in zip(images, keys):
        was_sent = image['state'] == 'sent'
        now_sent = slot_key not in omitted
        if was_sent == now_sent and (not now_sent or encodings is None):
            continue
        if was_sent:
            payload_bytes -= base64_size(image['bytes']) + (image.get('media_type') == 'image/webp')
        if now_sent:
            projected = wire_image(image, encodings)
            payload_bytes += base64_size(projected['bytes']) + (projected.get('media_type') == 'image/webp')
        # Restoring an image removes its omission marker and can add an image
        # envelope and batch wrapper. Omitting it can add JSON-escaped marker text.
        if was_sent != now_sent:
            payload_bytes += 256 if now_sent else 6 * len(marker(image).encode()) + 256
    return payload_bytes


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
    covered_boundaries: bool = False
    encodings: dict | None = None
    totals: Counter = field(default_factory=Counter)
    previous: list[dict] | None = None
    previous_billed: list[dict] | None = None
    previous_cached: int | None = None
    sent: set = field(default_factory=set)
    omitted: set = field(default_factory=set)
    prompt_delta: int = 0

    def evaluate(self, *, route, blocks, images, observed_size, projection, context, cut,
                 briefing_tokens, usage, rates, calibration, payload_bytes, omission_increase):
        count = len(images)
        protected = projection['protected_images']
        cut_applied = bool(cut and cut['outcome'] == 'cut')
        uncovered_turns = cut.get('uncovered_turns') if cut_applied else 0
        covered_cut = cut_applied and uncovered_turns == 0
        image_keys = [
            r.slot_key(p)
            for b in blocks if isinstance(b, Batch) for r in b.results for p in r.images
        ]
        if self.name == 'baseline':
            indices = [i for i, image in enumerate(images) if image['state'] == 'omitted']
            blocked = protected > self.peak
        elif self.covered_boundaries:
            if covered_cut:
                indices, blocked = image_projection(count, protected, route['max_context_images'],
                                                    route['context_image_block'])
            else:
                held, eligible = [], []
                for i, key in enumerate(image_keys[:count - protected]):
                    (held if key in self.omitted else eligible).append(i)
                stride, blocked = image_projection(count - len(held), protected, self.peak, self.block)
                indices = [*held, *eligible[:len(stride)]]
        else:
            indices, blocked = image_projection(count, protected, self.peak, self.block, self.pin)
        omitted = {image_keys[i] for i in indices}
        requires_bridge = bool(((route.get('model') or {}).get('compat') or {}).get('requiresAssistantAfterToolResult'))
        parts = render(blocks, omitted, self.encodings, requires_bridge=requires_bridge)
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
        totals = self.totals
        pure_append = (None if self.previous is None else common_prefix(self.previous, parts) == len(self.previous))
        totals['requests'] += 1
        totals['eviction_rewrites'] += bool(self.sent & omitted)
        totals['mid_window_eviction_rewrites'] += bool(self.sent & omitted) and not covered_cut
        totals['prefix_rewrites'] += pure_append is False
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
        if payload_bytes is not None:
            body_estimate = payload_upper_estimate(payload_bytes, images, omitted, self.encodings,
                                                   image_keys=image_keys)
            totals['payload_limit_failures'] += body_estimate > DEFAULT_PAYLOAD_LIMIT
            totals['projection_limit_failures'] += body_estimate > PROJECTION_PAYLOAD_LIMIT
            totals['above_wire_bytes_watermark'] += body_estimate >= WIRE_BYTES_CUT_WATERMARK
            totals['max_estimated_payload_bytes'] = max(totals['max_estimated_payload_bytes'], body_estimate)
        if cfg:
            totals['above_high_mark'] += estimate - briefing_tokens > cfg['high_mark']
            totals['cuts_above_low_mark'] += cut_applied and estimate - briefing_tokens > cfg['low_mark']
            totals['cuts_above_image_target'] += cut_applied and count > self.peak - self.block
        totals['applied_cuts'] += cut_applied
        totals['cuts_without_coverage_count'] += uncovered_turns is None
        totals['uncovered_turns_lost'] += uncovered_turns or 0
        if usage is not None and prompt_size(usage) > 0:
            billing_append = (None if self.previous_billed is None
                              else common_prefix(self.previous_billed, parts) == len(self.previous_billed))
            write, uncached, read = estimate_usage(
                usage, image_delta, text_delta, calibration,
                pure_append=billing_append, previous_cached=self.previous_cached)
            previous_cached = read + write
            if self.name == 'baseline':
                totals['usage_mismatches'] += (write, uncached, read) != (
                    usage['cacheWrite'], usage['input'], usage['cacheRead'])
            totals['write_tokens_saved'] += usage['cacheWrite'] - write
            write_usd_saved = charge(usage['cacheWrite'] - write, rates['cacheWrite'])
            totals['write_usd_saved'] += write_usd_saved
            if omission_increase:
                totals['omission_group_write_tokens_saved'] += usage['cacheWrite'] - write
                totals['omission_group_write_usd_saved'] += write_usd_saved
            totals['usd_saved'] += (write_usd_saved + charge(usage['input'] - uncached, rates['input'])
                                    + charge(usage['cacheRead'] - read, rates['cacheRead']))
            self.previous_billed, self.previous_cached = parts, previous_cached
        self.previous = parts
        self.sent, self.prompt_delta = sent, prompt_delta
        self.omitted = omitted
        return parts, indices, blocked


def new_policies(route, coordinated=False, *, observed_encodings=None, wire_encodings=None):
    peak, block = route['max_context_images'], route['context_image_block']
    policies = [
        Projection('baseline', peak, block),
        Projection('modest-stride', peak, min(peak, block + max(1, (peak - block + 3) // 4))),
        Projection('larger-stride', peak, peak),
        Projection('cut-aligned', peak + block, block),
        Projection('head-pinned', peak, block, max(1, block // 4)),
    ]
    if coordinated:
        policies.extend(Projection(name, peak + stride, stride, covered_boundaries=True)
                        for name, stride in (('covered-cut-one-block', block),
                                             ('covered-cut-two-blocks', 2 * block),
                                             ('covered-cut-three-blocks', 3 * block)))
    for policy in policies[1:]:
        policy.encodings = observed_encodings
    if wire_encodings is not None:
        policies.append(Projection('covered-cut-one-block-lossless-webp', peak + block, block,
                                   covered_boundaries=True, encodings=wire_encodings))
    return policies


def indexed(events, kind):
    return {event.fields['request_id']: event for event in events if event.type == kind}


@dataclass
class ActorTrace:
    events: tuple[HostEvent, ...]
    route: dict
    manifests: dict
    completions: dict
    coverage: list[int] | None = None  # covered turns at each foreground request, from a recorded schedule
    mcp: dict | None = None

    @property
    def billing_group(self):
        opening = next(iter(self.manifests.values()), None)
        system_prompt = (
            tuple(part['sha256'] for part in opening['parts'] if part['role'] == 'system')
            if opening is not None else ()
        )
        return json.dumps(self.route['model'], sort_keys=True), system_prompt


def calibrate_billing(actors):
    """Fit token deltas on adjacent foreground requests with an unchanged prefix."""
    text_rates, image_appends, break_reads = [], [], []
    append_samples = append_matches = 0
    for actor in actors:
        previous_parts, previous_usage, previous_billed_id = None, None, None
        for request_id, manifest in actor.manifests.items():
            completion = actor.completions.get(request_id)
            response = completion.fields if completion else {}
            usage = response['usage'] if response.get('usage_available') else None
            if usage is None or prompt_size(usage) <= 0:
                continue
            parts = manifest['parts']
            if previous_parts is not None:
                prefix = (manifest['reused_prefix_parts'] if manifest.get('base_request_id') == previous_billed_id
                          else common_prefix(previous_parts, parts))
                if prefix < len(previous_parts):
                    break_reads.append(usage['cacheRead'])
                else:
                    append_samples += 1
                    append_matches += usage['cacheRead'] == previous_usage['cacheRead'] + previous_usage['cacheWrite']
                    added_tokens = prompt_size(usage) - prompt_size(previous_usage)
                    images, text_bytes = projection_size(manifest['parts'][prefix:])
                    if added_tokens > 0 and images == 0 and text_bytes > 0:
                        text_rates.append(Decimal(text_bytes) / added_tokens)
                    elif added_tokens > 0 and images == 1:
                        image_appends.append((added_tokens, text_bytes))
            previous_parts, previous_usage, previous_billed_id = parts, usage, request_id

    text_rate = round(median(text_rates), 6) if text_rates else HOST_CHARS_PER_TOKEN
    image_rates = [tokens - text_bytes / text_rate for tokens, text_bytes in image_appends
                   if tokens > text_bytes / text_rate]
    image_rate = round(median(image_rates), 6) if image_rates else IMAGE_CHARS / HOST_CHARS_PER_TOKEN
    floor = median_low(break_reads) if break_reads else 0
    return BillingCalibration(image_rate, text_rate, floor, len(text_rates), len(image_rates), len(break_reads),
                              break_reads.count(floor), append_samples, append_matches)


def response_accounting(events, starts, settled):
    """Reconcile the reported charge of each physical response with the cumulative spend."""
    spend = Counter()
    running = Decimal(0)
    for event in events:
        if event.type != 'response-complete':
            continue
        row = event.fields
        start = starts[row['request_id']]
        counted_text = row['reported_cost_usd']
        counted = Decimal(counted_text) if counted_text is not None else Decimal(0)
        running += counted
        if running != Decimal(row['spent_usd']):
            raise ValueError(f'line {event.line}: response spend does not reconcile')
        purpose = start.purpose or attempt_purpose(start.fields)
        spend[purpose] += counted
        spend['responses_without_reported_cost'] += row['reported_cost_usd'] is None
    if running != Decimal(settled['spent_usd']):
        raise ValueError('response spend does not reconcile with settlement')
    return spend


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


PRE_DISPATCH_STOP_REASONS = frozenset({
    'context-image-limit', 'context-capacity', 'context-projection-failed', 'body-size',
})


def read_actor(path, route, archive, *, allow_zero_dispatches=False):
    sealed = archive is not None
    events = tuple(iter_historical_host(path, path.parent.name, archive))
    host = events[0].fields
    if events[-1].type != 'settled':
        raise ValueError('expected a settled host trace')
    for key in ('schema', 'max_context_images', 'context_image_block', 'context_cut'):
        if host[key] != route[key]:
            raise ValueError(f'host-start and route disagree on {key}')
    telemetry = host['telemetry_version']
    if sealed and telemetry not in (13, 14, 17, 18, 19):
        raise ValueError(f'unsupported manifest replay from sealed telemetry {telemetry}')
    if not sealed and (host['schema'], telemetry) != (HOST_SCHEMA, HOST_TELEMETRY):
        raise ValueError(f'unsupported manifest replay: expected {HOST_SCHEMA} telemetry {HOST_TELEMETRY}')
    manifests = replay_manifests(events)
    starts = indexed(events, 'request-start')
    expected = {key for key, event in starts.items() if (event.purpose or attempt_purpose(event.fields)) == 'player'}
    if expected != manifests.keys():
        raise ValueError('foreground request starts and exact manifests differ')
    if not expected:
        pre_dispatch_stop = (
            allow_zero_dispatches
            and (
                events[-1].fields.get('reason') in PRE_DISPATCH_STOP_REASONS
                or any(
                    ev.type == 'host-end' and ev.fields.get('reason') in PRE_DISPATCH_STOP_REASONS
                    for ev in events
                )
            )
        )
        if not pre_dispatch_stop:
            raise ValueError('foreground request starts and exact manifests differ')
    mcp_path = path.parent / 'mcp.json'
    mcp = read_json_file(mcp_path) if mcp_path.is_file() else None
    return ActorTrace(events, route, manifests, indexed(events, 'response-complete'), mcp=mcp)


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


def orderly_stop_context(request_id, previous_id, logical, previous_logical, manifest, notices, refusals,
                         projections, estimates):
    """The accepted stop control appends text to the refused attempt's already-projected context."""
    notice = notices.get(request_id)
    refusal = refusals.get(previous_id)
    appended = manifest['parts'][manifest['reused_prefix_parts']:]
    if (logical == request_id and appended and notice and 'orderly_stop' in notice.fields['kinds']
            and refusal and refusal.fields['status'] == 402 and refusal.fields['code'] == 'spend-reserve-reached'
            and previous_logical in projections and previous_logical in estimates
            and all(part['role'] == 'user' and part['kind'] == 'text' for part in appended)):
        before = estimates[previous_logical].fields
        # The notice's own estimate was taken before serialization of the notice.
        added = ceil(sum(part['bytes'] for part in appended) / HOST_CHARS_PER_TOKEN)
        context = dict(before, tokens=max(before['tokens'], notice.fields['tokens']) + added,
                       heuristic_tokens=before['heuristic_tokens'] + added)
        return projections[previous_logical].fields, context
    raise ValueError(f'{request_id}: missing logical projection or context estimate')


def analyze_actor(actor, calibration, *, coordinated=False, wire_encodings=None):
    events, route, manifests, completions = actor.events, actor.route, actor.manifests, actor.completions
    starts = indexed(events, 'request-start')
    recorded_projections = indexed(events, 'context-image-projection')
    estimates = indexed(events, 'context-estimate')
    cuts = indexed(events, 'context-cut')
    notices = indexed(events, 'tail-notice')
    refusals = indexed(events, 'broker-refusal')
    telemetry = events[0].fields['telemetry_version']
    spend = response_accounting(events, starts, events[-1].fields)
    observed_totals = Counter()

    observed_encodings = {}
    for manifest in manifests.values():
        for part in manifest['parts']:
            if 'source_sha256' in part:
                encoding = source_bytes(part), part['bytes'], part['sha256']
                if observed_encodings.setdefault(source_digest(part), encoding) != encoding:
                    raise ValueError('wire projection changed within one actor')
    policies = new_policies(route, coordinated, observed_encodings=observed_encodings or None,
                            wire_encodings=wire_encodings)
    content = defaultdict(list)
    ordered_results = defaultdict(list)
    real_bridge_text_after_seq = set()
    last_batch_seq_ids = None
    rows = []
    previous, previous_sent, previous_omitted = [], set(), set()
    previous_id, previous_logical = None, None
    omission_increase = False
    previous_block_history = []
    next_result_id = 0
    plan_updates = 0
    deliveries = defaultdict(list)
    for event in events:
        row = event.fields
        if event.type == 'knowledge-delivery' and row.get('outcome') == 'delivered':
            deliveries[row['receiving_player_request_id']].append(row)
    first_briefing = next((r for r in deliveries[next(iter(manifests))] if r['kind'] == 'briefing'), None)
    briefing_tokens = tokens(chars(first_briefing.get('text', ''))) if first_briefing else 0
    warm = {}
    turn_of = {}  # each logical foreground request's turn (from 0), as a recorded schedule counts turns
    for event in events:
        row = event.fields
        request_id = row.get('request_id')
        if event.type == 'tool-result':
            items = row['result'].get('content') or []
            if row['result'].get('isError'):
                items = [{'type': 'text', 'text': 'MCP isError: true'}, *items]
            refs = tuple(image_ref(item) for item in items if item.get('type') == 'image_reference')
            cid = row['tool_call_id']
            seq_idx = len(ordered_results[cid])
            ordered_results[cid].append((refs, items))
            if last_batch_seq_ids is None or last_batch_seq_ids[0] != request_id:
                last_batch_seq_ids = (request_id, [(cid, seq_idx)])
            else:
                last_batch_seq_ids[1].append((cid, seq_idx))
            if refs:
                content[(cid, refs)].append(items)
        elif event.type == 'tool-refused':
            cid = row.get('tool_call_id')
            if cid is not None:
                seq_idx = len(ordered_results[cid])
                ordered_results[cid].append(((), None))
                if last_batch_seq_ids is None or last_batch_seq_ids[0] != request_id:
                    last_batch_seq_ids = (request_id, [(cid, seq_idx)])
                else:
                    last_batch_seq_ids[1].append((cid, seq_idx))
        elif event.type == 'assistant-text':
            if row.get('text') == 'I have processed the tool results.' and last_batch_seq_ids is not None:
                real_bridge_text_after_seq.add(tuple(last_batch_seq_ids[1]))
            last_batch_seq_ids = None
        elif event.type == 'working-state-commit' and row.get('cause') == 'update_plan':
            plan_updates += 1
        if event.type != 'context-manifest' or request_id not in manifests:
            continue

        start = starts[request_id].fields
        logical = start.get('logical_request_id', request_id)
        manifest = manifests[request_id]
        observed = [{k: v for k, v in part.items() if k != 'index'} for part in manifest['parts']]
        reuse = manifest['reused_prefix_parts']
        if manifest['base_request_id'] != previous_id or reuse != common_prefix(previous, observed):
            raise ValueError(f'{request_id}: manifest is not the longest prefix against the previous attempt')
        if logical not in recorded_projections and logical not in estimates and reuse == len(previous):
            projection, context = orderly_stop_context(request_id, previous_id, logical, previous_logical, manifest,
                                                       notices, refusals, recorded_projections, estimates)
            observed_totals['orderly_stop_projection_carries'] += 1
        elif logical in recorded_projections and logical in estimates:
            projection = recorded_projections[logical].fields
            context = estimates[logical].fields
        else:
            raise ValueError(f'{request_id}: missing logical projection or context estimate')
        cut = cuts[logical].fields if logical in cuts else None
        retry = logical == previous_logical
        turn = turn_of.setdefault(logical, len(turn_of))
        cut_applied = bool(cut and cut['outcome'] == 'cut' and not retry)
        if cut_applied:
            briefing_tokens = cut['briefing_tokens']
        requires_bridge = bool(((route.get('model') or {}).get('compat') or {}).get('requiresAssistantAfterToolResult'))
        real_after_batches = None
        if real_bridge_text_after_seq:
            total_manifest = Counter(p['tool_call_id'] for p in observed if p['kind'] == 'tool_result_text')
            real_after_batches = set()
            for seq_batch in real_bridge_text_after_seq:
                mapped = []
                valid = True
                for cid, seq_idx in seq_batch:
                    base_off = len(ordered_results[cid]) - total_manifest[cid]
                    occ = seq_idx - base_off
                    if occ < 0 or occ >= total_manifest[cid]:
                        valid = False
                        break
                    mapped.append((cid, occ))
                if valid:
                    real_after_batches.add(tuple(mapped))
        blocks, images = decode_projection(observed, content, requires_bridge=requires_bridge,
                                           ordered_results=ordered_results,
                                           real_assistant_after_batches=real_after_batches)
        if last_batch_seq_ids is not None and observed and observed[-1].get('role') == 'user' and observed[-1].get('kind') != 'image':
            last_batch_seq_ids = None
        cut_removed_turns = (cut.get('removed_turns') or 0) if cut_applied else 0
        previous_block_history, next_result_id = assign_stable_result_ids(
            blocks, previous_block_history, next_result_id, cut_removed_turns=cut_removed_turns)
        slot_images = [
            (r.slot_key(p), p)
            for b in blocks if isinstance(b, Batch) for r in b.results for p in r.images
        ]
        omitted = {slot for slot, p in slot_images if p['state'] == 'omitted'}
        sent = {slot for slot, p in slot_images if p['state'] == 'sent'}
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
            observed_totals['foreground_cache_write_usd'] += charge(usage['cacheWrite'], rates['cacheWrite'])
        else:
            observed_totals['missing_foreground_usage'] += 1
        observed_size = projection_size(observed)
        identical_retry = retry and observed == previous
        if not identical_retry:
            omission_increase = not cut_applied and len(omitted) > len(previous_omitted)
        if omission_increase and usage is not None:
            observed_totals['omission_group_requests'] += 1
            observed_totals['omission_group_cache_write_tokens'] += usage['cacheWrite']
            observed_totals['omission_group_cache_write_usd'] += charge(usage['cacheWrite'], rates['cacheWrite'])
        for policy in policies:
            parts, indices, blocked = policy.evaluate(
                route=route, blocks=blocks, images=images, observed_size=observed_size,
                projection=projection, context=context, cut=cut if not retry else None,
                briefing_tokens=briefing_tokens, usage=usage, rates=rates, calibration=calibration,
                payload_bytes=start.get('payload_bytes'), omission_increase=omission_increase)
            if policy.name == 'baseline':
                if parts != observed or blocked != projection['blocked']:
                    diff = common_prefix(parts, observed)
                    raise ValueError(f'{request_id}: baseline does not reproduce manifest at part {diff}')
                actual_omissions = [dict(tool_call_id=images[i]['tool_call_id'],
                                         image_index=images[i]['image_index'], sha256=source_digest(images[i]))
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
        if identical_retry:
            event_class = rows[-1]['event']
        elif introduced_omissions:
            event_class = 'image-eviction'
            if plan_updates:
                event_class += '+plan-update'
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
                      wall=event.wall, cut_wall=cuts[logical].wall if cut and not retry else None,
                      previous_part_count=len(previous), part_count=len(observed), reused_prefix_parts=reuse,
                      first_change=first_change(previous, observed), evicted_images=len(evicted),
                      newly_omitted_images=len(introduced_omissions),
                      evicted_image_bytes=sum(source_bytes(p) for slot, p in slot_images if slot in evicted),
                      retained_images=len(sent), omitted_images=len(omitted),
                      sent_image_delta=len(sent) - len(previous_sent),
                      plan_updates=plan_updates,
                      knowledge_updates=updates,
                      cut=dict(outcome=cut['outcome'], triggers=cut['triggers'],
                               **{k: cut[k] for k in ('cut_result', 'uncovered_turns', 'images_before',
                                                    'images_after', 'tokens_before', 'tokens_after') if k in cut})
                      if cut and not retry else None,
                      reported_cost_usd=response.get('reported_cost_usd'),
                      counted_cost_usd=response.get('reported_cost_usd'),
                      spent_usd=response.get('spent_usd'), **({} if scheduled is None else dict(scheduled=scheduled)))
        if usage is not None:
            detail.update(transition_cost(usage, rates, warm.get(reference_key)))
        rows.append(detail)
        if not identical_retry:
            observed_totals[event_class] += 1
        observed_totals['applied_cuts'] += cut_applied
        observed_totals['covered_cuts'] += cut_applied and cut.get('uncovered_turns') == 0
        observed_totals['cuts_triggered_by_image_peak_only'] += cut_applied and cut['triggers'] == ['image_peak']
        if event_class.startswith('image-eviction'):
            observed_totals['eviction_responses'] += bool(response)
            observed_totals['eviction_held_cut'] += not identical_retry and bool(cut and cut['outcome'] == 'held-back')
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
                and not retry and not introduced_omissions and not updates):
            warm[reference_key] = (request_id, usage)

        previous, previous_id, previous_logical = observed, request_id, logical
        previous_sent, previous_omitted = sent, omitted
        plan_updates = 0

    return dict(telemetry_version=telemetry, observed=observed_totals,
                spend=spend, policies={p.name: p.totals for p in policies}, requests=rows,
                limits=dict(image_peak=route['max_context_images'], image_block=route['context_image_block'],
                            context_cut=route['context_cut'],
                            hard_limit=route['model']['contextWindow'] - route['model']['maxTokens']))


def _account_historical_replay(actor, result):
    """Add the retired reflection stream and validate the archived charge field."""
    from harness.historical.replay import BackgroundReplay, account_background

    requests = {row['request_id']: row for row in result['requests']}
    starts = indexed(actor.events, 'request-start')
    observed = result['observed']
    prior_rewrites = {}
    background = BackgroundReplay()
    for event in actor.events:
        background.observe(event)
        row = event.fields
        if event.type == 'response-complete':
            charged = row['counted_cost_usd']
            if charged != row['reported_cost_usd']:
                raise ValueError(f'line {event.line}: counted and reported response costs differ')
            start = starts[row['request_id']]
            purpose = start.purpose or attempt_purpose(start.fields)
            account_background(observed, purpose, row, Decimal(charged or '0'), LARGE_WRITE)
        if event.type != 'context-manifest' or row['request_id'] not in requests:
            continue
        detail = requests[row['request_id']]
        detail.update(background.details())
        if detail['newly_omitted_images']:
            background.record_eviction(observed)
            if background.eviction_label:
                old = detail['event']
                detail['event'] = 'image-eviction' + background.eviction_label + old.removeprefix('image-eviction')
                observed[old] -= 1
                observed[detail['event']] += 1
                prior_rewrites[detail['logical_request_id']] = detail['event']
        elif detail['retry'] and detail['first_change'] is None:
            detail['event'] = prior_rewrites.get(detail['logical_request_id'], detail['event'])
        background.next_request()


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
    total_spend = sum(amount for kind, amount in spend.items() if kind != 'responses_without_reported_cost')
    for name, row in policies.items():
        result[name] = dict(row, mean_retained_images=round(Decimal(row['retained_image_sum']) / row['requests'], 3),
                            percent_reported_spend_saved=round(100 * row['usd_saved'] / total_spend, 5)
                            if total_spend else None)
    spend['reported_spend_usd'] = total_spend
    return dict(foreground_attempts=sum(len(a['requests']) for a in actors),
                actors=len(actors), spend=spend, observed=observed, policies=result)


def _historical_totals_for(actors):
    from harness.historical.replay import ARCHIVE_SPEND_KEYS

    result = totals_for(actors)
    if any(actor['telemetry_version'] in (13, 14) for actor in actors):
        percent_key, total_key = ARCHIVE_SPEND_KEYS
        result['spend'][total_key] = result['spend'].pop('reported_spend_usd')
        for row in result['policies'].values():
            row[percent_key] = row.pop('percent_reported_spend_saved')
    return result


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
    for name in actor_names(run, archive is not None and not historical_schedule.uses_flat_runner_records(archive)):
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
        changes, by_actor, left_out = replay_schedule(placed, schedule)
        for actor_id, limits in by_actor.items():
            actors[run / 'actors' / placed.directories[placed.facts.actors.index(actor_id)]].coverage = limits
        replayed = dict(read=len(changes), applied=len(changes) - left_out, left_out=left_out)
    return actors, replayed


def read_runner_rows(run, name, *, archive=None):
    """`(rows, complete)` of `curator-runner/<name>`: the complete JSON-object lines (a half-written last line is not
    read) and whether every non-empty line was one; `([], True)` when the file is absent. A malformed or non-object
    line is skipped and makes `complete` false, never an error: the runner files are a join, not the base replay."""
    path = run / 'curator-runner' / name
    if not path.is_file():
        return [], True
    try:
        data = path.read_text()
    except (OSError, UnicodeDecodeError):
        return [], False
    rows, complete = [], True
    split_at = data.rfind('\n') + 1
    if data[split_at:].strip():
        complete = False
    for line in data[:split_at].splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        if name == 'polls.jsonl' and archive is not None:
            try:
                row = historical_schedule.read_flat_poll(archive, row)
            except ValueError:
                row = None
        if isinstance(row, dict) and (name != 'polls.jsonl' or archive is not None or row.get('schema') == CURATOR_RUNNER_POLL):
            rows.append(row)
        else:
            complete = False
    return rows, complete


def held_cut_intervals(requests, polls, versions, *, runner_complete=True, actor=None):
    """Maximal runs of consecutive foreground requests whose recorded cut was `held-back`, joined with the curator
    runner's polls, its published coverage versions and the foreground eviction rewrites inside each run.
    `requests` are the detail rows of one actor (with `wall` and, where a cut was recorded, `cut_wall`), `polls` the
    rows of `polls.jsonl` and `versions` the rows of `versions.jsonl`. A poll or version is joined by its wall time
    lying in the interval from the first held request to the request that ends the hold; a hold nothing ended
    (`closed_by` null) runs to the actor's last request, so trailing polls and eviction rewrites are kept. A request's
    boundary time is its cut event's own recorded wall, else its manifest wall. Rows without a wall are never joined
    by time. A version listed more than once is counted once. The host records a `held-back` cut only when its
    reason changes, so `held_events` counts those records, not requests. `closed_by` is the outcome of the cut that
    ended the hold, else null. `runner_join_status` is `complete`, or `partial` when `runner_complete` is false or a
    runner row lacked a field the join reads; the base replay never depends on it."""
    intervals, current = [], None
    for index, row in enumerate(requests):
        held = bool(row.get('cut')) and row['cut']['outcome'] == 'held-back' and not row['retry']
        if held and current is None:
            current = dict(first=index, last=index)
        elif held:
            current['last'] = index
        elif current is not None and not row['retry']:
            if row.get('cut'):
                current['closed_by'] = row['cut']['outcome']
                current['end'] = index
                intervals.append(current)
                current = None
    if current is not None:
        intervals.append(current)
    result = []
    for span in intervals:
        rows = requests[span['first']:span['end'] + 1] if 'end' in span else requests[span['first']:]
        walls = [row['cut_wall'] if row.get('cut_wall') is not None else row.get('wall') for row in rows]
        walls = [wall for wall in walls if wall is not None]
        start, end = (min(walls), max(walls)) if walls else (None, None)

        def within(wall, start=start, end=end):
            return start is not None and isinstance(wall, (int, float)) and start <= wall <= end
        inside = [poll for poll in polls if within(poll.get('ended_wall'))]
        candidates = [row for row in versions if not row.get('baseline') and within(row.get('first_present_ended_wall'))]
        status = 'complete' if runner_complete else 'partial'
        valid_versions = [
            row for row in candidates
            if isinstance(row.get('version'), str) and row['version']
            and 'coverage' in row and 'covered_end' in row
        ]
        if len(valid_versions) != len(candidates):
            status = 'partial'
        published = list({row['version']: dict(version=row['version'],
                                               first_present_ended_wall=row['first_present_ended_wall'],
                                               restore=row.get('restore') is not None,
                                               coverage=row['coverage'], covered_end=row['covered_end'])
                          for row in valid_versions}.values())
        valid_prefixes = []
        for poll in inside:
            prefix = poll.get('covered_prefix')
            settled_through = prefix.get('settled_through') if isinstance(prefix, dict) else None
            if (isinstance(prefix, dict) and 'end' in prefix
                    and isinstance(settled_through, (int, float)) and not isinstance(settled_through, bool)):
                valid_prefixes.append(prefix)
        if len(valid_prefixes) != len(inside):
            status = 'partial'
        settled = [prefix['settled_through'] for prefix in valid_prefixes]
        rewrites = [row for row in rows if row['event'].startswith('image-eviction')]
        result.append(dict(
            first_request_id=requests[span['first']]['request_id'], last_held_request_id=requests[span['last']]['request_id'],
            held_events=sum(1 for row in rows if row.get('cut') and row['cut']['outcome'] == 'held-back'), closed_by=span.get('closed_by'),
            start_wall=start, end_wall=end, polls=len(valid_prefixes), runner_join_status=status,
            diagnosis=coverage_wait_diagnosis(inside, actor, start, end) if actor is not None else None,
            settled_through=[min(settled), max(settled)] if settled else None,
            covered_prefix_end=valid_prefixes[-1]['end'] if valid_prefixes else None,
            published_versions=published,
            eviction_rewrites=len({row.get('logical_request_id', row['request_id']) for row in rewrites}),
            eviction_rewrite_cache_write_tokens=sum(row.get('cache_write_tokens', 0) for row in rewrites)))
    return result


PRIVATE_BRIEFING_SCRIPT = """
import {readFileSync as read, lstatSync as lstat} from 'node:fs';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
import {MAX_SOURCE_IMAGE_BYTES as SOURCE_IMAGE_LIMIT} from './web/app/contracts.js';
import {cutKnowledge, cutUserText, openingBriefing, openingUserText, validateKnowledge} from './tools/player_host/knowledge.mjs';
import {boardEvidence, classifySourcePins, parseWorkingState} from './tools/player_host/working-state.mjs';

// The first user message is assembled with the live host's own functions: the opening carries the frozen
// opening notice, and a cut carries the continuity record its context-cut event recorded.
// A failure names only the artifact being read, never its contents.
let step = 'setup';
const artifact = name => name.startsWith('knowledge/') ? 'knowledge-snapshot'
  : name.startsWith('working-state-commits/') ? 'working-state-commit' : name.replace(/[^a-z.-]/g, '');
try {
const [actorDirectory, runDirectory, originRoot] = process.argv.slice(1);
const file = (directory, name) => { step = artifact(name); return read(join(directory, name)); };
const data = (directory, name) => JSON.parse(file(directory, name));
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const prompt = file(actorDirectory, 'prompt.txt').toString();
const openingNotice = file(actorDirectory, 'opening.txt').toString();
const identify = (text, briefing) => ({bytes:Buffer.byteLength(text), sha256:sha(text), briefing_chars:briefing.text.length});
const continuityKeys = ['grants_authority', 'same_session', 'actor_id', 'cut', 'reload_or_resume', 'handoff',
  'curator_covered_through', 'retained_op_seq', 'situation_revision', 'situation_written_after_op_seq', 'plan_revision'];
const recordedContinuity = value => value !== null && typeof value === 'object' && !Array.isArray(value)
  && Object.keys(value).join() === continuityKeys.join();
const committed = revision => {
  const record = data(runDirectory, 'working-state-commits/v' + revision + '.json');
  return parseWorkingState(Buffer.from(JSON.stringify(record.state)));
};
const toolRecord = result => result.structuredContent
  ?? JSON.parse(result.content?.find(part => part.type === 'text')?.text ?? 'null');
const remember = (set, value, limit) => {
  set.delete(value);
  set.add(value);
  if (set.size > limit) set.delete(set.values().next().value);
};
const issued = new Set(), recentIntents = new Set(), recentReadIds = new Set(), calls = new Map();
let boundary = validateKnowledge(data(actorDirectory, 'delivered-knowledge.json'));
const openingKnowledge = boundary;
step = 'working-state.json';
const opening = parseWorkingState(file(actorDirectory, 'working-state.json'));
const digests = {};
const first = file(actorDirectory, 'host.jsonl').toString().trim().split('\\n').map(line => JSON.parse(line));
const session = first.find(event => event.type === 'host-start')?.session;
const firstRequest = first.find(event => event.type === 'request-start')?.request_id;

// The host's own classification of the carried source pins (tools/player_host/run.mjs `pinSources`): each pin is
// indexed and available from the frozen run artifacts. A pin whose bytes cannot be read here is unverifiable.
const PNG_SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
const carried = new Set(opening.items.flatMap(item => item.refs.filter(ref => ref.kind === 'source_id').map(ref => ref.id)));
const base = {indexed:new Set(), available:new Set()};
let unverified = null;
if (carried.size) {
  let index = null, indexUnreadable = false;
  const indexPath = join(runDirectory, 'source-index.json');
  let indexStat = null;
  try { indexStat = lstat(indexPath); } catch (err) { if (err?.code !== 'ENOENT') indexUnreadable = true; }
  if (indexStat) {
    if (!indexStat.isFile()) {
      indexUnreadable = true;
    } else {
      try {
        index = JSON.parse(read(indexPath, 'utf8'));
        if (index?.schema !== 'player-source-index/2') indexUnreadable = true;
      } catch {
        index = null;
        indexUnreadable = true;
      }
    }
  }
  const relative = value => typeof value === 'string' && value.split('/').every(part => part && part !== '.' && part !== '..');
  const regular = path => { try { return lstat(path).isFile(); } catch { return false; } };
  for (const id of carried) {
    if (id.startsWith(session + '-')) {
      if (regular(join(runDirectory, 'sources', id + '.png'))) { base.indexed.add(id); base.available.add(id); }
      continue;
    }
    if (indexUnreadable) {
      unverified = 'carried-source-index-unreadable';
      continue;
    }
    const entry = index?.schema === 'player-source-index/2' ? index.sources?.[id] : null;
    const origin = entry && index.roots?.[entry.root];
    if (!origin?.path?.startsWith('.runtime/') || !relative(origin.path) || !relative(entry.relpath)
        || !id.startsWith(origin.session_id + '-')) continue;
    base.indexed.add(id);
    try {
      const parts = `${origin.path}/${entry.relpath}`.split('/');
      const filename = parts.pop();
      let parent = originRoot;
      let validPath = true;
      for (const part of parts) {
        parent = join(parent, part);
        if (!lstat(parent).isDirectory()) { validPath = false; break; }
      }
      if (!validPath) continue;
      const fullPath = join(parent, filename);
      const stat = lstat(fullPath);
      if (!stat.isFile() || stat.size > SOURCE_IMAGE_LIMIT) continue;
      const png = read(fullPath);
      if (png.length <= SOURCE_IMAGE_LIMIT && png.subarray(0, PNG_SIGNATURE.length).equals(PNG_SIGNATURE)
          && sha(png) === entry.source?.sha256) base.available.add(id);
    } catch { unverified = 'carried-source-pin-unreadable'; }
  }
}
const evidence = target => {
  const indexed = new Set([...base.indexed, ...issued]);
  const available = new Set([...base.available, ...issued]);
  const classified = classifySourcePins(indexed, {session, issued, indexed, available, knowledge:target});
  return boardEvidence(target, classified.retrievable, classified.provenance);
};
const openingText = openingBriefing(boundary, {workingState:opening, evidence:evidence(boundary)});
digests[firstRequest] = identify(openingUserText(prompt, openingNotice, openingText.text), openingText);
const unrecorded = new Set();
for (const event of first) {
  const {type, tool_call_id, tool, result, arguments:args} = event;
  if (type === 'tool-start') calls.set(tool_call_id, args);
  if (type === 'tool-result' && result?.isError !== true && tool !== 'player_handoff') {
    let record;
    try { record = toolRecord(result); } catch { record = null; }
    const start = calls.get(tool_call_id);
    if (['computer_input', 'computer_observe', 'computer_result'].includes(tool)
        && record?.status === 'completed' && record.source?.source_id) issued.add(record.source.source_id);
    if (tool === 'player_source' && record?.status === 'available') issued.add(record.source_id);
    if (['refused', 'rejected'].includes(record?.status) || result.history) continue;
    if (start?.intent?.trim()) remember(recentIntents, start.intent, 5);
    if (record?.schema?.startsWith('player-knowledge/') && record.resolution !== 'history') {
      const rows = tool === 'player_knowledge_read' ? record.records : record.hits;
      for (const row of rows?.slice(0, tool === 'player_knowledge_read' ? 8 : 3).reverse() ?? []) {
        remember(recentReadIds, row.id, 8);
      }
    }
  }
  if (type === 'context-cut' && event.outcome === 'cut') {
    // A cut to the opening snapshot's own version (null for an empty snapshot) has no later `knowledge/` file.
    const knowledge = event.knowledge_version === openingKnowledge.version ? openingKnowledge
      : validateKnowledge(data(actorDirectory, 'knowledge/' + event.knowledge_version + '.json'));
    const {briefing} = cutKnowledge(boundary, knowledge, {workingState:committed(event.working_state_revision),
      recentIntents:[...recentIntents], recentReadIds:[...recentReadIds], evidence:evidence(knowledge)});
    // A cut whose event lacks the exact continuity record cannot be rebuilt; it is unverified, never guessed.
    if (recordedContinuity(event.continuity)) {
      digests[event.request_id] = identify(cutUserText(prompt, event.continuity, briefing.text), briefing);
    } else {
      digests[event.request_id] = identify(prompt + '\\n\\n' + briefing.text, briefing);
      unrecorded.add(event.request_id);
    }
    boundary = knowledge;
  }
}
for (const id of unrecorded) digests[id].unverified = 'cut-continuity-unrecorded';
console.log(JSON.stringify({digests, unverified}));
} catch {
  console.error('reconstruction-error:' + step);
  process.exitCode = 2;
}
"""


def reconstruct_private_briefings(actor_directory, *, project_root=None):
    """Re-render an actor's opening and applied-cut first user messages from its sealed artifacts with the
    repository's own JS producers (`knowledge.mjs`, `working-state.mjs`), as `{request_id: {bytes, sha256,
    briefing_chars}}`. The message is assembled as the live `player-host/20` host does: the opening carries the
    frozen `opening.txt` notice between the assignment and the briefing, and a cut carries the `BEGIN HOST
    CONTINUITY` block rendered from the continuity record its `context-cut` event recorded (a cut event without
    that record is `unverified`). The private working state stays in the sealed run: only lengths and digests are
    returned, never message text, and a failure names only a fixed artifact label, never artifact contents. When
    carried source pins cannot be classified the way the host did, every row carries `unverified`. A current run's
    actor directory is `<run>/actors/<actor>`."""
    import re  # noqa: PLC0415
    import subprocess  # noqa: PLC0415
    root = Path(__file__).resolve().parents[1]
    origin_root = root if project_root is None else Path(project_root).resolve()
    actor_directory = Path(actor_directory).resolve()
    done = subprocess.run(['node', '--input-type=module', '-e', PRIVATE_BRIEFING_SCRIPT, str(actor_directory),
                           str(actor_directory.parent.parent), str(origin_root)],
                          cwd=root, capture_output=True, text=True, timeout=120)
    if done.returncode:
        found = re.search(r'^reconstruction-error:([a-z.-]{1,40})$', done.stderr, re.MULTILINE)
        raise ValueError(f'{actor_directory}: briefing reconstruction failed at '
                         f'{found.group(1) if found else "an unreadable artifact"} (exit {done.returncode})')
    result = json.loads(done.stdout)
    if result['unverified']:
        return {request_id: dict(row, unverified=result['unverified']) for request_id, row in result['digests'].items()}
    return result['digests']


def verify_private_briefings(reconstructed, manifests):
    """Each reconstructed briefing against the provider-bound `context-manifest` user text part (the second part)
    of its request. `matches` is true only for equal byte counts and SHA-256; a request the manifests lack, or whose
    part is not user text, is `null` (unverified), never assumed equal."""
    rows = {}
    for request_id, found in reconstructed.items():
        parts = manifests.get(request_id, {}).get('parts', [])
        part = parts[1] if len(parts) > 1 and (parts[1]['role'], parts[1]['kind']) == ('user', 'text') else None
        rows[request_id] = dict(found, matches=None if part is None or found.get('unverified') else
                                (part['bytes'], part['sha256']) == (found['bytes'], found['sha256']))
    return rows


def read_runs(paths, details, schedule=None, *, coordinated=False, wire_encodings=None, private_briefings=False):
    if schedule is not None and len(paths) != 1:
        raise ValueError(f'a schedule is replayed over exactly one run; {len(paths)} were given')
    kinds = {run_archive_entry(path) is not None for path in paths}
    if len(kinds) > 1:
        raise ValueError('current and sealed historical runs are never replayed together; select one kind')
    summarize = _historical_totals_for if kinds == {True} else totals_for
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
        archive = run_archive_entry(path)
        breakdown = {}
        for directory, actor in actors.items():
            calibration = calibrations[actor.billing_group]
            try:
                result = analyze_actor(actor, calibration, coordinated=coordinated, wire_encodings=wire_encodings)
                if archive is not None and result['telemetry_version'] in (13, 14):
                    _account_historical_replay(actor, result)
            except (EvaluationError, KeyError, OSError, TypeError, ValueError) as error:
                raise ValueError(f'{directory}: {error}') from error
            result['billing_calibration'] = asdict(calibration)
            if archive is None or historical_schedule.uses_flat_runner_records(archive):
                polls, polls_complete = read_runner_rows(path, 'polls.jsonl', archive=archive)
                versions, versions_complete = read_runner_rows(path, 'versions.jsonl', archive=archive)
                result['held_cut_intervals'] = held_cut_intervals(
                    result['requests'], polls, versions, runner_complete=polls_complete and versions_complete, actor=directory.name)
                if private_briefings and archive is None:
                    result['private_briefings'] = verify_private_briefings(
                        reconstruct_private_briefings(directory), actor.manifests)
            breakdown[directory.name] = result
        run_actors = list(breakdown.values())
        all_actors.extend(run_actors)
        output = dict(run=run_name(path), **summarize(run_actors))
        if replayed[path] is not None:
            output['schedule'] = replayed[path]
        output['actor_breakdown'] = {
            key: actor if details else {k: v for k, v in actor.items() if k != 'requests'}
            for key, actor in breakdown.items()
        }
        runs.append(output)
    return dict(total=summarize(all_actors), runs=runs,
                billing_calibrations=[asdict(calibration) for calibration in calibrations.values()])


def encode_palette_png(frame, colors, opaque):
    """Use the exact straight RGBA palette, including RGB beneath alpha zero."""
    from PIL import Image

    if colors is None:
        encoded = frame.convert('RGB') if opaque else frame
    else:
        palette = sorted(color for _, color in colors)
        indexes = dict(zip(palette, range(len(palette))))
        rgba = iter(frame.tobytes())
        pixels = bytes(indexes[color] for color in zip(rgba, rgba, rgba, rgba))
        encoded = Image.frombytes('P', frame.size, pixels)
        encoded.putpalette(bytes(channel for color in palette for channel in color), 'RGBA')
    buffer = BytesIO()
    encoded.save(buffer, format='PNG', compress_level=6)
    return buffer.getvalue()


def serialize_image(raw, media_type):
    url = f'data:{media_type};base64,' + b64encode(raw).decode('ascii')
    return json.dumps(dict(type='image_url', image_url=dict(url=url)), separators=(',', ':')).encode('ascii')


def benchmark_frame(raw, timings):
    from PIL import Image

    with Image.open(BytesIO(raw), formats=['PNG']) as original:
        if original.mode not in ('RGB', 'RGBA'):
            raise ValueError(f'expected 8-bit RGB/RGBA source, got {original.mode}')
        original.load()
        frame = original.convert('RGBA')
    expected = frame.tobytes()
    alpha_zero = frame.getchannel('A').histogram()[0]
    sizes = {}
    for variant, media_type in (('raw_png', 'image/png'), ('palette_png', 'image/png'),
                                ('palette_or_original_png', 'image/png'), ('lossless_webp', 'image/webp')):
        start = perf_counter_ns()
        encoded = raw
        indexed = False
        if variant == 'palette_png':
            colors = frame.getcolors(256)
            encoded = encode_palette_png(frame, colors, frame.getextrema()[3] == (255, 255))
            indexed = colors is not None
        elif variant == 'palette_or_original_png':
            colors = frame.getcolors(256)
            if colors is not None:
                encoded = encode_palette_png(frame, colors, frame.getextrema()[3] == (255, 255))
                indexed = True
        elif variant == 'lossless_webp':
            buffer = BytesIO()
            frame.save(buffer, format='WEBP', lossless=True, exact=True, method=0)
            encoded = buffer.getvalue()
        wire = serialize_image(encoded, media_type)
        timings[variant].append(perf_counter_ns() - start)
        with Image.open(BytesIO(encoded)) as decoded:
            if decoded.size != frame.size or decoded.convert('RGBA').tobytes() != expected:
                raise ValueError(f'{variant}: decoded dimensions or RGBA bytes differ')
        sizes[variant] = (len(encoded), base64_size(len(encoded)), len(wire),
                          sha256(encoded).hexdigest(), indexed)
    return sizes, alpha_zero


def sealed_sources(run, manifests_dir):
    seal = manifests_dir / f'{run_name(run)}.sha256'
    for line in seal.read_text().splitlines():
        digest, relative = line.split('  ', 1)
        path = Path(relative)
        if path.parent != Path('sources') or path.suffix != '.png':
            continue
        raw = (run / path).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f'{run / path}: sealed source SHA-256 differs')
        yield digest, path, raw


def lossless_wire_sizes(paths, manifests_dir):
    from PIL import features

    if not features.check('webp'):
        raise ValueError('Pillow lacks WebP support')
    encodings, seen = {}, set()
    for run in paths:
        for digest, _, raw in sealed_sources(run, manifests_dir):
            if digest in seen:
                continue
            seen.add(digest)
            encoded = lossless_webp(raw)
            if encoded is not None:
                encodings[digest] = len(raw), len(encoded), sha256(encoded).hexdigest()
    if not seen:
        raise ValueError('combined replay needs sealed source PNGs')
    return encodings


def benchmark_wire(paths, manifests_dir):
    """Measure every sealed source file and weight each encoded size by observed foreground sends."""
    from PIL import __version__ as pillow_version, features

    if not features.check('webp'):
        raise ValueError('Pillow lacks WebP support')
    timings = defaultdict(list)
    variants = defaultdict(Counter)
    output_digests = defaultdict(sha256)
    encodings = {}
    frames = Counter()
    requests = Counter()
    logged_data_bytes = 0
    sends = Counter()
    for run in paths:
        for digest, path, raw in sealed_sources(run, manifests_dir):
            try:
                sizes, alpha_zero = benchmark_frame(raw, timings)
            except ValueError as error:
                raise ValueError(f'{run / path}: {error}') from error
            frames['files'] += 1
            frames['with_alpha_zero'] += bool(alpha_zero)
            frames['alpha_zero_pixels'] += alpha_zero
            if digest in encodings and encodings[digest] != sizes:
                raise ValueError(f'{run / path}: encoding changed for identical input')
            encodings[digest] = sizes
            for variant, (raw_size, encoded_size, wire_size, wire_hash, used_palette) in sizes.items():
                row = variants[variant]
                row.update(raw_bytes=raw_size, base64_bytes=encoded_size, serialized_image_bytes=wire_size,
                           pixel_identical=1, alpha_zero_pixel_identical=bool(alpha_zero), indexed=used_palette)
                if used_palette:
                    row.update(indexed_original_raw_bytes=len(raw), indexed_encoded_raw_bytes=raw_size)
                output_digests[variant].update(bytes.fromhex(wire_hash))

        actors, _ = read_run_traces(run)
        for actor in actors.values():
            starts = indexed(actor.events, 'request-start')
            for request_id, manifest in actor.manifests.items():
                sent = [part for part in manifest['parts'] if part.get('state') == 'sent']
                start = starts[request_id].fields
                raw_size = sum(part['bytes'] for part in sent)
                if (len(sent), raw_size) != (start['image_parts'], start['image_bytes']):
                    raise ValueError(f'{run}: {request_id}: manifest image bytes differ from logged request')
                requests.update(count=1, logged_body_bytes=start['payload_bytes'],
                                raw_image_bytes=raw_size, image_parts=len(sent))
                logged_data_bytes += sum(base64_size(part['bytes']) + (part.get('media_type') == 'image/webp')
                                         for part in sent)
                sends.update((source_digest(part), source_bytes(part)) for part in sent)

    if not frames['files'] or not requests['count']:
        raise ValueError('wire benchmark needs sealed source PNGs and foreground requests')
    missing = Counter()
    for (digest, raw_size), count in sends.items():
        if digest not in encodings:
            missing.update(parts=count, distinct_digests=1)
            sizes = {variant: (raw_size, base64_size(raw_size), 0, None, False) for variant in variants}
        else:
            sizes = encodings[digest]
            if sizes['raw_png'][0] != raw_size:
                raise ValueError(f'{digest}: sealed source length differs from manifest')
        for variant, (size, encoded_size, _, _, _) in sizes.items():
            variants[variant].update(request_raw_image_bytes=size * count, request_base64_bytes=encoded_size * count)

    baseline = variants['raw_png']
    for variant, row in variants.items():
        mime_delta = len('image/webp') - len('image/png') if variant == 'lossless_webp' else 0
        row['projected_body_bytes'] = (requests['logged_body_bytes'] - logged_data_bytes
                                      + row['request_base64_bytes']
                                      + mime_delta * (requests['image_parts'] - missing['parts']))
        row['body_reduction_percent'] = round(
            100 * Decimal(requests['logged_body_bytes'] - row['projected_body_bytes'])
            / requests['logged_body_bytes'], 6)
        row['raw_reduction_percent'] = round(100 * Decimal(baseline['raw_bytes'] - row['raw_bytes'])
                                              / baseline['raw_bytes'], 6)
        ns = sorted(timings[variant])
        row['encode_and_serialize_ms'] = dict(median=median(ns) / 1e6, p95=ns[ceil(len(ns) * .95) - 1] / 1e6,
                                              total=sum(ns) / 1e6)
        row['encoded_digest_sequence_sha256'] = output_digests[variant].hexdigest()
    return dict(pillow=pillow_version, webp=features.version('webp'), frames=frames, requests=requests,
                unchanged_unmatched_images=missing, variants=variants, provider_ttfb='unmeasured offline')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', metavar='RUN_DIR', nargs='+', type=Path)
    parser.add_argument('--details', action='store_true', help='also emit every foreground attempt and its exact manifest diff')
    parser.add_argument('--schedule', type=Path,
                        help='an operation-sequence (/2) or historical actor-step (/1) schedule for the one run')
    parser.add_argument('--private-briefings', action='store_true',
                        help='re-render each current actor\'s opening and cut briefings from its sealed artifacts and check '
                             'their lengths and SHA-256 against the context manifests (digests only; no briefing text)')
    parser.add_argument('--coordinated', action='store_true', help='compare fixed image strides between recorded covered cuts')
    parser.add_argument('--wire-codec', choices=['lossless_webp'], help='add a wire codec to the coordinated one-block candidate')
    parser.add_argument('--wire-transcoding', action='store_true', help='benchmark lossless wire encoding of sealed PNGs')
    parser.add_argument('--evidence-manifests', type=Path, default=Path(__file__).resolve().parents[1] / 'data/evidence',
                        help='tracked digest files for wire encoding checks')
    args = parser.parse_args(argv)
    if args.wire_transcoding and (args.schedule or args.details or args.coordinated):
        parser.error('--wire-transcoding is separate from --schedule, --details and --coordinated')
    if args.wire_codec and not args.coordinated:
        parser.error('--wire-codec requires --coordinated')
    try:
        schedule = None if args.schedule is None else json.loads(args.schedule.read_text())
        wire_encodings = lossless_wire_sizes(args.runs, args.evidence_manifests) if args.wire_codec else None
        output = (benchmark_wire(args.runs, args.evidence_manifests) if args.wire_transcoding else
                  read_runs(args.runs, args.details, schedule, coordinated=args.coordinated, wire_encodings=wire_encodings,
                             private_briefings=args.private_briefings))
    except (EvaluationError, OSError, ValueError) as error:
        parser.exit(1, f'{parser.prog}: {error}\n')
    print(json.dumps(output, indent=2, sort_keys=True,
                     default=lambda value: format(value, 'f') if isinstance(value, Decimal) else None))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
