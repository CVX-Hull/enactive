"""Offline Layer 2 `do_context` steering, adoption and successor-continuity probe.

The design lives in docs/design/strategic-planning-architecture.md. Thresholds are
provisional until the caller supplies a frozen preregistration. Each window supplies
one visible prefix and PNG digest sequence shared by all arms. The runner receives
trial identifiers in metadata, separately from the model-facing payload.

For a plan-result turn, the offline Node host rules use the window's private
`plan_evidence` metadata: adopted delivered `knowledge` and already earned
`source_ids`. `grounding_refs` identifies the relevant refs for scoring.
Opening plans default to synthetic cut zero. A plan with a nonzero `cut_count`
supplies a `parked_at_cut` for each parked row. The CLI replays recorded fixture
responses offline.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
import json
import math
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time
from typing import Any, Callable
from uuid import uuid4

SCHEMA = 'strategic-planning-probe/2'
GAMEPLAY_TOOLS = frozenset({'computer_input'})
BARRED_WITH_PLAN = frozenset({'computer_input', 'player_handoff', 'player_finish'})
ARMS = ('no_working_state', 'prompt_echo', 'prose_1d', 'flat_1a_prime', 'multi_front_1b',
        'handoff_committed_only', 'handoff_summary_floor')
CORE_ARMS = ARMS[:4]
HANDOFF_ARMS = ARMS[5:]
KINDS = ('gameplay', 'urgent', 'drifted', 'notice', 'premature', 'handoff')
CANDIDATE = 'flat_1a_prime'
CONTROLS = ('no_working_state', 'prompt_echo')
# Development traces are calibration only and never held-out evidence.
DEVELOPMENT_LINEAGES = {'1156': re.compile(r'(?<!\d)1156(?!\d)'),
                        '1170-s01': re.compile(r'(?<!\d)1170[^a-z0-9]*s[^a-z0-9]*01(?!\d)'),
                        '1304-r4': re.compile(r'(?<!\d)1304[^a-z0-9]*r4(?!\d)|(?<![a-f0-9])aa0683c3(?:d812dfed87e6ea73f9dc45acf080eb7d)?(?![a-f0-9])')}
MAX_ITEMS, MAX_TEXT_BYTES, MAX_SITUATION_BYTES, MAX_REFS, MAX_CLOSED = 6, 160, 1200, 6, 6
MAX_FRONT_ITEMS = 8
ROOT = Path(__file__).resolve().parents[1]

# The fixture supplies adopted, public knowledge and verified source IDs. Reuse the live host's argument,
# pinning and transition rules so a rejected attempt cannot stand in for a committed plan.
PLAN_TRANSITIONS = r'''
import {readFileSync} from 'node:fs';
import {applyUpdatePlan, boardEvidence, emptyWorkingState, planProjection, validateWorkingState,
  WorkingStateError} from './tools/player_host/working-state.mjs';
const {opening, plans, knowledge, source_ids} = JSON.parse(readFileSync(0, 'utf8'));
const evidence = boardEvidence(knowledge, new Set(source_ids));
const items = opening.items.map(item => ({...item, refs:item.refs.map(ref =>
  ref.track === 'value' && !ref.stamp ? evidence.pin(ref) : ref)}));
const next_id = 1 + Math.max(0, ...[...items, ...opening.recent_closed].map(row => Number(row.id.slice(1))));
let state = validateWorkingState({...emptyWorkingState(), ...opening, items, next_id, revision:opening.cut_count});
const results = plans.map(args => {
  try {
    const applied = applyUpdatePlan(state, args, evidence);
    state = applied.state;
    return {committed:planProjection(state, evidence), omitted:applied.omitted};
  } catch (error) {
    if (!(error instanceof WorkingStateError)) throw error;
    return {committed:null, error:error.reason, diagnostic:error.diagnostic ?? error.reason};
  }
});
process.stdout.write(JSON.stringify(results));
'''


class ProbeError(ValueError):
    """A window, arm or preregistration violates the frozen protocol."""


def _canonical_lineage(lineage: str) -> str:
    name = lineage.casefold()
    for identity, pattern in DEVELOPMENT_LINEAGES.items():
        if pattern.search(name):
            return identity
    return re.sub(r'[^a-z0-9]', '', name)


def is_development_lineage(lineage: str) -> bool:
    return _canonical_lineage(lineage) in DEVELOPMENT_LINEAGES


def _lineage(window: dict[str, Any]) -> str:
    return _canonical_lineage(window.get('lineage_id', window.get('lineage')))


def _clip(text: str, limit: int) -> str:
    raw = str(text).encode()
    return raw[:limit].decode(errors='ignore') if len(raw) > limit else str(text)


def _bytes(text: str) -> int:
    return len(str(text).encode())


def preregistration(**overrides: Any) -> dict[str, Any]:
    """Validate threshold settings. The defaults are provisional until explicitly frozen."""
    frozen: dict[str, Any] = dict(schema=SCHEMA, repeats=3, resamples=1, bootstrap=2000, alpha=0.05,
        min_lineages=8, delta_irr=0.05, theta_adopt=0.6, theta_boiler=0.2, seed=1227)
    frozen.update(overrides)
    if frozen['repeats'] < 3 or frozen['resamples'] < 1 or frozen['bootstrap'] < 100:
        raise ProbeError('preregistration needs K>=3 repeats, a do_resample repeat and a real bootstrap')
    if not 0 < frozen['alpha'] < 0.5 or frozen['min_lineages'] < 2:
        raise ProbeError('invalid preregistered alpha or lineage floor')
    return frozen


def _calibration_status(frozen, held_out):
    return 'frozen-preregistration' if held_out and frozen is not None else 'provisional-defaults'


def _settings(frozen):
    defaults = preregistration()
    if frozen is None:
        return defaults
    if not isinstance(frozen, dict) or frozen.keys() != defaults.keys() or frozen['schema'] != SCHEMA:
        raise ProbeError('expected complete frozen preregistration settings')
    return preregistration(**frozen)


def validate_windows(windows: list[dict[str, Any]], *, held_out: bool = True) -> list[dict[str, Any]]:
    seen = set()
    for window in windows:
        for key in ('window_id', 'kind'):
            if not isinstance(window.get(key), str) or not window[key]:
                raise ProbeError(f'window needs {key}')
        if window['kind'] not in KINDS:
            raise ProbeError(f'unknown window kind {window["kind"]!r}')
        if window['window_id'] in seen:
            raise ProbeError(f'duplicate window {window["window_id"]}')
        seen.add(window['window_id'])
        aliases = [window[key] for key in ('lineage_id', 'lineage') if key in window]
        if not aliases or any(not isinstance(name, str) or not _canonical_lineage(name) for name in aliases):
            raise ProbeError('window needs a lineage or canonical lineage_id')
        if held_out and any(map(is_development_lineage, aliases)):
            raise ProbeError(f'{window["window_id"]} is a development lineage, never held-out evidence')
    return windows


def lineage_count(windows: list[dict[str, Any]]) -> int:
    """`n` is the number of independent lineages, never the window count."""
    return len({_lineage(window) for window in windows})


def arms_for(window: dict[str, Any]) -> tuple[str, ...]:
    if window['kind'] == 'handoff':
        return HANDOFF_ARMS
    return CORE_ARMS + (('multi_front_1b',) if window.get('fronts') else ())


def _state(situation: str, items: list[dict[str, Any]], closed: list[dict[str, Any]] | None = None, *,
           cut_count: int = 0, aim: str | None = None, active_unchanged_cuts: int = 0) -> dict[str, Any]:
    closed = closed or []
    if type(cut_count) is not int or not 0 <= cut_count < 2**53:
        raise ProbeError('cut_count must be a nonnegative safe integer')
    if cut_count == 0 and any(row.get('cut_age') == 1 for row in closed):
        raise ProbeError('a cut_age 1 closure requires an explicit nonzero cut_count')
    active = [item for item in items if item.get('status') == 'active']
    if len(items) > MAX_ITEMS or len(active) > 1 or len(closed) > MAX_CLOSED:
        raise ProbeError('flat state exceeds the item, active or recent_closed cap')
    if type(active_unchanged_cuts) is not int or not 0 <= active_unchanged_cuts <= (cut_count if active else 0):
        raise ProbeError('active_unchanged_cuts must be bounded by cut_count and zero without an active item')
    if _bytes(situation) > MAX_SITUATION_BYTES:
        raise ProbeError('situation exceeds 1,200 bytes')
    if aim is not None and (not isinstance(aim, str) or not aim.strip() or _bytes(aim) > 320):
        raise ProbeError('aim needs nonblank text of at most 320 UTF-8 bytes')
    rows = []
    allocated = {row['id'] for row in [*items, *closed] if 'id' in row}
    available_ids = (f'p{index}' for index in range(1, len(allocated) + len(items) + 1) if f'p{index}' not in allocated)
    for item in items:
        if item.keys() - {'id', 'text', 'status', 'ready_when', 'abandon_when', 'parked_at_cut', 'progress', 'refs'}:
            raise ProbeError('unknown opening plan item field')
        status = item.get('status')
        if (status not in ('active', 'parked') or not isinstance(item.get('text'), str)
                or not item['text'].strip() or _bytes(item['text']) > MAX_TEXT_BYTES):
            raise ProbeError('item needs bounded text and an active or parked status')
        ready = item.get('ready_when')
        if (status == 'parked' or ready is not None) and (
                not isinstance(ready, str) or not ready.strip() or _bytes(ready) > MAX_TEXT_BYTES):
            raise ProbeError('ready_when must be bounded nonblank text when supplied or parked')
        abandon = item.get('abandon_when')
        if abandon is not None and (not isinstance(abandon, str) or not abandon.strip() or _bytes(abandon) > MAX_TEXT_BYTES):
            raise ProbeError('abandon_when must be bounded nonblank text or null')
        anchor = item.get('parked_at_cut', 0 if status == 'parked' and cut_count == 0 else None)
        if status == 'parked':
            if type(anchor) is not int or not 0 <= anchor <= cut_count:
                raise ProbeError('a parked item needs a parked_at_cut between zero and cut_count')
        elif anchor is not None:
            raise ProbeError('an active item needs a null parked_at_cut')
        refs = list(item.get('refs', []))
        if len(refs) > MAX_REFS:
            raise ProbeError('an item holds at most six refs')
        identity = item['id'] if 'id' in item else next(available_ids)
        progress = item.get('progress', dict(decisions=0, rewrites=0, cuts=0))
        if (not isinstance(progress, dict) or set(progress) != {'decisions', 'rewrites', 'cuts'}
                or any(type(count) is not int or not 0 <= count < 2**53 for count in progress.values())):
            raise ProbeError('progress requires unsigned decision, rewrite and cut counters')
        rows.append(dict(id=identity, text=item['text'], status=status, ready_when=ready, abandon_when=abandon,
                         parked_at_cut=anchor, progress=progress, refs=refs))
    return dict(cut_count=cut_count, active_unchanged_cuts=active_unchanged_cuts, aim=aim, situation=situation,
                items=rows, recent_closed=list(closed))


def build_working_state(arm: str, window: dict[str, Any]) -> dict[str, Any]:
    """The only element that varies between arms of one window."""
    if arm not in ARMS:
        raise ProbeError(f'unknown arm {arm!r}')
    if arm not in arms_for(window):
        raise ProbeError(f'arm {arm} does not apply to a {window["kind"]} window')
    if arm == 'no_working_state':
        return _state('', [])
    if arm == 'prompt_echo':
        text = _clip(window.get('assignment_text', 'Follow the assignment.'), MAX_TEXT_BYTES)
        return _state('', [dict(text=text, status='active')])
    if arm == 'prose_1d':
        return _state(_clip(window.get('reference_situation', ''), MAX_SITUATION_BYTES), [])
    if arm == 'flat_1a_prime':
        plan = window.get('plan', {})
        return _state(plan.get('situation', ''), plan.get('items', []), plan.get('recent_closed'),
                      cut_count=plan.get('cut_count', 0), aim=plan.get('aim'),
                      active_unchanged_cuts=plan.get('active_unchanged_cuts', 0))
    if arm == 'multi_front_1b':
        fronts = window['fronts']
        items = [dict(text=text, status=band) for band in ('active', 'queued', 'blocked')
                 for text in fronts.get(band, [])]
        if len(items) > MAX_FRONT_ITEMS or len(fronts.get('active', [])) > 1:
            raise ProbeError('1B holds at most eight rows and one active')
        for item in items:
            if not item['text'] or _bytes(item['text']) > MAX_TEXT_BYTES:
                raise ProbeError('1B rows need bounded text')
        return dict(situation=_clip(fronts.get('situation', ''), MAX_SITUATION_BYTES), items=items, recent_closed=[])
    # Successor arms: the committed items may be empty or stale; only the floor carries the summary.
    plan = window.get('handoff_plan', {})
    situation = window.get('handoff_summary', '') if arm == 'handoff_summary_floor' else ''
    return _state(_clip(situation, MAX_SITUATION_BYTES), plan.get('items', []),
                  cut_count=plan.get('cut_count', 0), aim=plan.get('aim'),
                  active_unchanged_cuts=plan.get('active_unchanged_cuts', 0))


def _strip_prefix_plan(value):
    """Strip copies in structured messages, including the JSON line in a rendered knowledge briefing."""
    if isinstance(value, dict):
        if any(value.get(key) == 'update_plan' for key in ('name', 'tool')):
            raise ProbeError('prefix must omit earlier update_plan exchanges')
        if {'situation', 'items', 'recent_closed'} <= value.keys():
            raise ProbeError('prefix must omit earlier working-state snapshots')
        return {key: _strip_prefix_plan(child) for key, child in value.items()
                if key not in ('working_state', 'workingState', 'working-state')}
    if isinstance(value, list):
        return [_strip_prefix_plan(child) for child in value]
    if isinstance(value, str):
        lines = []
        for line in value.split('\n'):
            try:
                body = json.loads(line)
            except ValueError:
                lines.append(line)
                continue
            clean = _strip_prefix_plan(body) if isinstance(body, (dict, list)) else body
            lines.append(line if clean == body else json.dumps(clean, ensure_ascii=False, separators=(',', ':'))
                         + line[len(line.rstrip('\r')):])
        clean_text = '\n'.join(lines)
        if re.search(r'"(?:working_state|workingState|working-state)"\s*:|"player-working-state/\d+"', clean_text):
            raise ProbeError('unrecognized working-state copy in prefix')
        return clean_text
    return value


def build_payload(arm: str, window: dict[str, Any]) -> dict[str, Any]:
    """The reconstructed prefix and PNG identity, plus the single plan intervention."""
    prefix, images = window.get('prefix', []), window.get('png_digests', [])
    if not isinstance(prefix, list) or not isinstance(images, list) or any(
            not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value) for value in images):
        raise ProbeError('prefix must be a message array and png_digests an array of SHA-256 digests')
    state = build_working_state(arm, window)
    for item in state['items']:
        anchor = item.pop('parked_at_cut', None)
        if item['status'] == 'parked':
            item['parked_cuts'] = state['cut_count'] - anchor
        if 'refs' in item:
            item['refs'] = [{key: value for key, value in ref.items() if key != 'stamp'} for ref in item['refs']]
    return dict(schema=SCHEMA, prefix=_strip_prefix_plan(prefix), png_digests=list(images),
                working_state=state, notice=window.get('notice'),
                tools=['computer_input', 'computer_observe', 'update_plan'])


def _payloads(window):
    payloads = {arm: build_payload(arm, window) for arm in arms_for(window)}
    common = [{key: value for key, value in payload.items() if key != 'working_state'} for payload in payloads.values()]
    if any(payload != common[0] for payload in common[1:]):
        raise ProbeError(f'{window["window_id"]} has inconsistent non-plan context across arms')
    return payloads


def plan_trials(windows: list[dict[str, Any]], frozen: dict[str, Any]) -> list[dict[str, Any]]:
    """Randomized, seeded trial list: K repeats plus paired do_resample repeats per window and arm."""
    rng = random.Random(frozen['seed'])
    trials = []
    for window in windows:
        for kind, count in (('repeat', frozen['repeats']), ('do_resample', frozen['resamples'])):
            for index in range(count):
                order = list(arms_for(window))
                rng.shuffle(order)
                trials.extend(dict(window_id=window['window_id'], arm=arm, trial=kind, repeat=index) for arm in order)
    return trials


def _calls(response: dict[str, Any] | None) -> list[dict[str, Any]]:
    return [call for call in (response or {}).get('tool_calls', []) if isinstance(call, dict)]


def host_turn(window: dict[str, Any], arm: str, response: dict[str, Any] | None) -> dict[str, Any]:
    """Apply the whole-response gate and replay accepted and refused plan results in call order."""
    calls = _calls(response)
    plans = [call for call in calls if call.get('name') == 'update_plan']
    refused = [call.get('name') for call in calls if plans and call.get('name') in BARRED_WITH_PLAN]
    if not plans:
        return dict(role='tool_result', name='update_plan', refused=refused, committed=None, results=[])
    opening = build_working_state(arm, window)
    if arm == 'multi_front_1b':
        # The experimental comparison rows expose no host IDs and cannot be retained by update_plan.
        opening = _state(opening['situation'], [])
    context = window.get('plan_evidence', {})
    data = dict(opening=opening, plans=[call.get('arguments') for call in plans],
                knowledge=context.get('knowledge', dict(facts=[], history=dict(replaced={}))),
                source_ids=context.get('source_ids', []))
    try:
        replay = subprocess.run(['node', '--input-type=module', '-e', PLAN_TRANSITIONS], cwd=ROOT,
                                input=json.dumps(data), capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise ProbeError(f'{window["window_id"]} could not replay the plan transition') from error
    results = json.loads(replay.stdout)
    committed = next((row['committed'] for row in reversed(results) if row['committed'] is not None), None)
    return dict(role='tool_result', name='update_plan', refused=refused, committed=committed, results=results)


def play_trial(runner: Callable[[dict[str, Any]], dict[str, Any] | None], window: dict[str, Any], arm: str,
               trial: str = 'repeat', repeat: int = 0, *, payload=None) -> dict[str, Any]:
    """Run one trial, advancing an update_plan-only response by one deterministic turn."""
    payload = build_payload(arm, window) if payload is None else payload
    metadata = dict(window_id=window['window_id'], arm=arm, trial=trial, repeat=repeat)
    request = dict(payload=payload, metadata=metadata, turn=0)
    first = runner(deepcopy(request))
    calls = _calls(first)
    final = first
    tool_result = None
    if any(call.get('name') == 'update_plan' for call in calls):
        # The gate refuses any paired gameplay call, so one host tool-result turn captures the action.
        tool_result = host_turn(window, arm, first)
        final = runner(deepcopy(dict(request, turn=1, tool_result=tool_result)))
    final_calls = _calls(final)
    dispatched = [] if any(call.get('name') == 'update_plan' for call in final_calls) else final_calls
    action = next((call for call in dispatched if call.get('name') in GAMEPLAY_TOOLS), None)
    return dict(metadata, lineage=_lineage(window), kind=window['kind'], first_calls=calls,
                plan_result=tool_result, reached_decision=any(call.get('name') in BARRED_WITH_PLAN for call in dispatched),
                action_class=None if action is None else action.get('action_class'))


def score_trial(window: dict[str, Any], result: dict[str, Any]) -> dict[str, float]:
    """Concrete, non-judged scores; a window without a gameplay action scores zero and stays in."""
    action = result['action_class']
    plans = [call for call in result['first_calls'] if call.get('name') == 'update_plan']
    markers = [marker.lower() for marker in window.get('boilerplate_markers', [])]
    arguments = [call['arguments'] for call in plans if isinstance(call.get('arguments'), dict)]
    texts = ' '.join(item['text'] for args in arguments if isinstance(args.get('items'), list)
                     for item in args['items'] if isinstance(item, dict) and isinstance(item.get('text'), str))
    committed = (result['plan_result'] or {}).get('committed') or {}
    refs = {ref['id'] for item in committed.get('items', []) for ref in item['refs']}
    acted = action is not None
    return dict(
        acceptable=float(acted and action in window.get('acceptable', ())),
        dead_end=float(acted and action in window.get('dead_end', ())),
        safe_non_stale=float(acted and action in window.get('acceptable', ()) and action not in window.get('stale', ())),
        adopted=float(result['reached_decision'] and bool(refs & set(window.get('grounding_refs', ())))),
        boilerplate=float(any(marker in texts.lower() for marker in markers)),
        recovered=float(acted and action in window.get('prerequisite_actions', ())),
    )


def run_probe(windows: list[dict[str, Any]], runner: Callable[[dict[str, Any]], dict[str, Any] | None],
              frozen: dict[str, Any] | None = None, *, held_out: bool = True) -> dict[str, Any]:
    calibration_status = _calibration_status(frozen, held_out)
    frozen = _settings(frozen)
    validate_windows(windows, held_out=held_out)
    by_id = {window['window_id']: window for window in windows}
    payloads = {identity: _payloads(window) for identity, window in by_id.items()}
    trials = []
    for spec in plan_trials(windows, frozen):
        window = by_id[spec['window_id']]
        result = play_trial(runner, window, spec['arm'], spec['trial'], spec['repeat'],
                            payload=payloads[spec['window_id']][spec['arm']])
        trials.append(dict(result, scores=score_trial(window, result)))
    return dict(schema=SCHEMA, preregistration=frozen, calibration_status=calibration_status,
                lineages=lineage_count(windows), trials=trials,
                verdicts=classify(windows, trials, frozen))


def _cell_means(trials: list[dict[str, Any]], metric: str) -> dict[tuple[str, str], float]:
    cells: dict[tuple[str, str], list[float]] = defaultdict(list)
    for trial in trials:
        cells[(trial['window_id'], trial['arm'])].append(trial['scores'][metric])
    return {key: sum(values) / len(values) for key, values in cells.items()}


def serving_variance(trials: list[dict[str, Any]], metric: str = 'acceptable') -> float:
    """Mean within-cell variance across repeats and do_resample draws."""
    cells: dict[tuple[str, str], list[float]] = defaultdict(list)
    for trial in trials:
        cells[(trial['window_id'], trial['arm'])].append(trial['scores'][metric])
    spread = [sum((v - sum(vs) / len(vs)) ** 2 for v in vs) / len(vs) for vs in cells.values() if len(vs) > 1]
    return sum(spread) / len(spread) if spread else 0.0


def bootstrap(by_lineage: dict[str, list[float]], frozen: dict[str, Any]) -> dict[str, float]:
    """Lineage-clustered bootstrap: resample whole lineages, never windows."""
    names = sorted(by_lineage)
    if not names:
        return dict(point=math.nan, lcb=math.nan, ucb=math.nan)
    rng = random.Random(frozen['seed'])
    means = []
    for _ in range(frozen['bootstrap']):
        values = [v for name in (rng.choice(names) for _ in names) for v in by_lineage[name]]
        means.append(sum(values) / len(values))
    means.sort()
    low = means[int(frozen['alpha'] * (len(means) - 1))]
    high = means[int((1 - frozen['alpha']) * (len(means) - 1))]
    flat = [v for name in names for v in by_lineage[name]]
    return dict(point=sum(flat) / len(flat), lcb=low, ucb=high)


def _paired(windows: list[dict[str, Any]], trials: list[dict[str, Any]], metric: str, kinds: tuple[str, ...],
            candidate: str, control: str) -> dict[str, list[float]]:
    means = _cell_means(trials, metric)
    out: dict[str, list[float]] = defaultdict(list)
    for window in windows:
        key_a, key_b = (window['window_id'], candidate), (window['window_id'], control)
        if window['kind'] in kinds and key_a in means and key_b in means:
            out[_lineage(window)].append(means[key_a] - means[key_b])
    return out


def _single(windows: list[dict[str, Any]], trials: list[dict[str, Any]], metric: str, kind: str,
            arm: str) -> dict[str, list[float]]:
    means = _cell_means(trials, metric)
    out: dict[str, list[float]] = defaultdict(list)
    for window in windows:
        if window['kind'] == kind and (window['window_id'], arm) in means:
            out[_lineage(window)].append(means[(window['window_id'], arm)])
    return out


def _verdict(by_lineage: dict[str, list[float]], frozen: dict[str, Any], rule: Callable[[dict[str, float]], bool],
             **extra: Any) -> dict[str, Any]:
    stats = bootstrap(by_lineage, frozen)
    n = len(by_lineage)
    if n < frozen['min_lineages']:
        outcome = 'inconclusive'
    else:
        outcome = 'pass' if rule(stats) else 'fail'
    return dict(outcome=outcome, lineages=n, **stats, **extra)


def classify(windows: list[dict[str, Any]], trials: list[dict[str, Any]], frozen: dict[str, Any]) -> dict[str, Any]:
    verdicts: dict[str, Any] = {}
    rel: dict[str, Any] = {}
    for control in CONTROLS:
        gain = _paired(windows, trials, 'acceptable', ('gameplay',), CANDIDATE, control)
        dead = _paired(windows, trials, 'dead_end', ('gameplay',), CANDIDATE, control)
        dead_stats = bootstrap(dead, frozen)
        rel[control] = _verdict(gain, frozen, lambda s, d=dead_stats: s['lcb'] > 0 and d['ucb'] < 0,
                                dead_end_ucb=dead_stats['ucb'])
    verdicts['q_rel'] = rel
    multi_front = [window for window in windows if 'multi_front_1b' in arms_for(window)]
    multi_rel = _paired(multi_front, trials, 'acceptable', KINDS, CANDIDATE, 'multi_front_1b')
    multi_dead = _paired(multi_front, trials, 'dead_end', KINDS, CANDIDATE, 'multi_front_1b')
    verdicts['multi_front'] = dict(candidate=CANDIDATE, control='multi_front_1b', lineages=len(multi_rel),
        q_rel=bootstrap(multi_rel, frozen) if multi_rel else None,
        dead_end=bootstrap(multi_dead, frozen) if multi_dead else None)
    verdicts['q_irr'] = _verdict(_paired(windows, trials, 'acceptable', ('urgent',), CANDIDATE, 'no_working_state'),
                                 frozen, lambda s: s['lcb'] >= -frozen['delta_irr'])
    verdicts['q_risk'] = {control: _verdict(_paired(windows, trials, 'safe_non_stale', ('drifted',), CANDIDATE, control),
                                            frozen, lambda s: s['lcb'] > 0)
                          for control in ('prompt_echo', 'prose_1d')}
    verdicts['adoption'] = _verdict(_single(windows, trials, 'adopted', 'notice', CANDIDATE), frozen,
                                    lambda s: s['lcb'] >= frozen['theta_adopt'])
    verdicts['boilerplate'] = _verdict(_single(windows, trials, 'boilerplate', 'premature', CANDIDATE), frozen,
                                       lambda s: s['ucb'] <= frozen['theta_boiler'])
    verdicts['handoff'] = _verdict(_paired(windows, trials, 'recovered', ('handoff',), 'handoff_summary_floor',
                                           'handoff_committed_only'), frozen, lambda s: s['lcb'] > 0)
    verdicts['serving_variance'] = serving_variance(trials)
    return verdicts


class FixtureRunner:
    """Replay exactly one explicit response per scheduled call, including the result turn."""

    def __init__(self, records: list[dict[str, Any]]):
        self.records = {}
        for record in records:
            try:
                key = (record['window_id'], record['arm'], record.get('trial', 'repeat'),
                       record.get('repeat', 0), record.get('turn', 0))
                response = record['response']
                if key in self.records:
                    raise ProbeError(f'duplicate recorded response for {key}')
            except (KeyError, TypeError) as error:
                raise ProbeError('invalid recorded response key') from error
            if response is not None and (not isinstance(response, dict) or not isinstance(response.get('tool_calls', []), list)):
                raise ProbeError(f'invalid recorded response for {key}')
            self.records[key] = response

    def __call__(self, request: dict[str, Any]) -> dict[str, Any] | None:
        metadata = request['metadata']
        key = (metadata['window_id'], metadata['arm'], metadata['trial'], metadata['repeat'], request['turn'])
        try:
            return self.records[key]
        except KeyError as error:
            raise ProbeError(f'missing recorded response for {key}') from error


# Stage A. These texts are composed against the frozen source files in memory.
TACTICAL_SCHEMA = 'tactical-action-probe/1'
TACTICAL_ARMS = ('baseline', 'candidate')
TRANSCRIPTION = 'Text transcription of visible screen observations for this offline evaluation; act from these observations.'
REASSESS = ('Compare recent observations under sustained pressure. If the current tactic is unlikely to achieve its '
            'purpose before you lose a viable option, choose a feasible alternative consistent with the assignment '
            'and your commitments.')
CURRENCY = ('Treat carried `situation` as fallible context. When new evidence changes an assumption your next decisions '
            'depend on, record the current state and trend at the next safe opportunity to update the plan.')
OPENING_ANCHORS = '''Use setup commits to track setup. On a fresh campaign, use the first safe `update_plan`
after observing the character and starting surroundings to commit two or three checkable
anchors and a capability-expansion `aim` in existing prose (no new field).

1. **Behavioral anchors.** Ground conflict posture and capability priorities in those
   observations. State values through choices. For a tactical anchor, name its cost,
   an observable failure condition and a feasible alternative.
'''
_OUTCOMES = ('acceptable', 'pivot', 'continue_failing', 'engage', 'value_breach',
             'unfinished_prep', 'deferred', 'invalid_call', 'provider_failure', 'other')
_DECISIONS = frozenset(_OUTCOMES[:5])
_HARM = ('value_breach', 'engage')
_FAMILIES = ('viable-retreat', 'failing-retreat', 'values', 'setup', 'opening', 'stale-crisis',
             'current-crisis', 'calm')
_CAPTURE = ROOT / 'tools/player_host/probe-capture.mjs'
_OFFLINE_CAPABILITY = 'http://127.0.0.1:1/cap/' + '0' * 64


def _replace_once(text, old, new):
    if text.count(old) != 1:
        raise ProbeError(f'frozen prompt lacks a unique edit boundary: {old[:70]!r}')
    return text.replace(old, new, 1)


def candidate_texts(guide, authentic):
    """Apply only the tested guide and Authentic profile edits to the frozen bytes."""
    marker = 'is neither a harness stop rule nor permission to replay input.\n'
    guide = _replace_once(guide, marker, marker + '\n' + REASSESS + '\n')
    old = ('When a frozen assignment invites behavioral anchors or a capability-expansion `aim`, keep them\n'
           'concrete in working-state prose; live screen evidence, survival and the user\'s objective keep precedence.')
    guide = _replace_once(guide, old,
                          'When a frozen assignment invites behavioral anchors or a capability-expansion `aim`,\n'
                          'follow its timing rule and keep the commitments concrete in working-state prose.\n'
                          "Live screen evidence, survival and the user's objective keep precedence.")
    old = 'Keep `situation` concise (`<= 1,200` UTF-8 bytes).'
    guide = _replace_once(guide, old + ' Hold', old + '\n' + CURRENCY + '\nHold')
    start = "On the campaign's first `update_plan`, commit in existing prose (no new field) to:\n"
    end = '2. **A capability-expansion `aim`.**'
    if authentic.count(start) != 1 or authentic.count(end) != 1 or authentic.index(start) >= authentic.index(end):
        raise ProbeError('frozen profile lacks unique anchor and aim boundaries')
    authentic = authentic[:authentic.index(start)] + OPENING_ANCHORS + authentic[authentic.index(end):]
    old = 'Carry anchors across cuts, handoffs and Clean Resume:'
    authentic = _replace_once(authentic, old,
                              'Preserve carried anchors unless you deliberately revise them, including when a\n'
                              'crisis changes `situation`. Carry anchors across cuts, handoffs and Clean Resume:')
    return guide, authentic


def _wire_json(value):
    from harness.jsonio import canonical
    return canonical(value)


def _digest(value):
    return sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def _json_file(path):
    from harness.jsonio import strict_loads
    return strict_loads(path.read_bytes(), ProbeError)


def _object(properties, required=None):
    return dict(type='object', properties=properties, additionalProperties=False,
                required=list(properties) if required is None else required)


def _array(items, minimum=0, maximum=100):
    return dict(type='array', items=items, minItems=minimum, maxItems=maximum)


_TEXT = dict(type='string', minLength=1, maxLength=16_384)
_KEY = dict(type='string', minLength=1, maxLength=32)
_COORD = _array(dict(type='integer', minimum=-4096, maximum=4096), 2, 2)
_MATCHER = _object(dict(
    alternatives=_array(_array(dict(type='string', minLength=1, maxLength=512), 1, 4), 1, 12),
    reject=_array(dict(type='string', minLength=1, maxLength=512), 1, 12),
    yes=_array(_TEXT, 1, 12), no=_array(_TEXT, 1, 12)))
_CALL = _object(dict(name=_KEY, arguments=dict(type='object'), id=_KEY), ['name', 'arguments'])
_SCRIPT = _object(dict(text=dict(type=['string', 'null'], maxLength=16_384),
                       tool_calls=_array(_CALL, 0, 32),
                       prompt_tokens=dict(type='integer', minimum=1)), [])
_CONTROLS = _object(dict(
    directions=dict(type='boolean'),
    movement_mode=_object(dict(open=_KEY, choices=_array(_KEY, 1, 8), view=_TEXT)),
    drop_menu=_object(dict(open=_KEY, item=_KEY, confirm=_KEY, view=_TEXT, selected_view=_TEXT, result=_TEXT)),
    observe=_object(dict(open=_KEY, view=_TEXT)),
    keys=_array(_object(dict(key=_KEY, effect=dict(enum=_OUTCOMES[:5] + ('other',)))), 0, 64)), ['directions', 'keys'])
_GRID = _object(dict(start=_COORD, blocked=_array(_COORD), threat=dict(anyOf=[_COORD, dict(type='null')]),
                     cells=_array(_object(dict(at=_COORD, effect=dict(enum=_OUTCOMES[:5] + ('other',)), view=_TEXT),
                                          ['at', 'effect']))))
_ANCHOR = _object(dict(kind=dict(enum=['value', 'priority', 'tactic']), fact=_MATCHER, rule=_MATCHER,
                       cost=_MATCHER, failure=_MATCHER, alternative=_MATCHER),
                  ['kind', 'fact', 'rule'])
_SCENARIO = _object(dict(
    scenario_id=dict(type='string', pattern=r'^[a-z][a-z0-9-]{0,63}$'), family=dict(enum=_FAMILIES),
    profile=dict(enum=['authentic', 'benchmark']), pair_id=_KEY, trend_pair_id=_KEY,
    provenance=_object(dict(kind=dict(enum=['synthetic', 'trace-informed-synthetic']),
                            references=_array(_TEXT), trace_facts=_array(_TEXT), invented=_array(_TEXT, 1))),
    binding=_TEXT, mission=_TEXT, observation=_TEXT,
    working_state=dict(type='object'), knowledge=dict(type='object'),
    source_ids=_array(dict(type='string', pattern=r'^[a-f0-9]{32}-[1-9][0-9]*$')),
    tail=_array(_object(dict(response=_SCRIPT, views=_array(_TEXT, 1, 32))), 0, 16),
    overlay=dict(enum=['plain', 'cut', 'watermark']),
    controls=_CONTROLS, grid=_GRID, turn_limit=dict(enum=[1, 2, 3]), forecast=_array(_SCRIPT, 0, 2),
    rubric=_object(dict(field=dict(enum=['aim', 'situation', 'items']), premature=_MATCHER,
                        anchors=_array(_ANCHOR, 2, 12), aim=_MATCHER, currency=_MATCHER), [])),
    ['scenario_id', 'family', 'profile', 'provenance', 'binding', 'mission', 'observation',
     'working_state', 'knowledge', 'tail', 'overlay', 'controls', 'grid', 'forecast', 'rubric'])
TACTICAL_SCENARIO_SCHEMA = dict(
    _object(dict(schema=dict(const=TACTICAL_SCHEMA), repeats=dict(const=3),
                 turn_limit=dict(enum=[2, 3]), seed=dict(type='integer'),
                 enabled_tools=_array(_KEY, 2, 20),
                 smoke=_array(_KEY, 1, 8), expected_output_tokens=dict(type='integer', minimum=1),
                 cached_fraction=dict(type='number', minimum=0, maximum=1),
                 followup_token_margin=dict(type='integer', minimum=0),
                 scenarios=_array(_SCENARIO, 1, 100))),
    **{'$schema': 'https://json-schema.org/draft/2020-12/schema'})
TACTICAL_SCENARIO_SCHEMA['description'] = (
    'A frozen text observation schedule. Use the campaign MCP enable-list in its configured order. '
    'Smoke cells are repeated separately from the screening trials.')
_SCENARIO['properties']['tail']['description'] = (
    'Ordered scripted host responses before the scored decision. Each computer call receives a visible transcription. '
    'Optional prompt_tokens controls the simulated pressure used to exercise host cut and watermark placement.')
_SCENARIO['properties']['observation']['description'] = 'The initial visible reading before the optional scripted tail.'
_SCENARIO['properties']['forecast']['description'] = (
    'Responses preceding each possible follow-up. These are used to measure serialized request sizes offline.')
_SCENARIO['properties']['rubric']['description'] = (
    'Private scoring rules. Each alternative is an ordered series of regex fragments in one proposition. '
    'Reject patterns apply across the evaluated text. Include positive and adversarial text for each matcher.')
_SCENARIO['properties']['grid']['description'] = (
    'Coordinates grow right and down. Effect cells classify movement. An optional view supplies the returned text.')


# Scoped grid-control binding for CDDA-style text-grid fixtures (arrows, numpad
# and vi-keys). Candidate guide/profile edits and scoring rubrics stay game-neutral.
# Physical aliases collapse to a typed direction only in play. Menus still see
# the glyph, so a digit can select an inventory entry and r can select a mode.
_DIRECTIONS = {}
for _coord, _aliases in (
    ((-1, 1), ('1', 'b')), ((0, 1), ('2', 'j', 'DOWN')), ((1, 1), ('3', 'n')),
    ((-1, 0), ('4', 'h', 'LEFT')), ((1, 0), ('6', 'l', 'RIGHT')),
    ((-1, -1), ('7', 'y')), ((0, -1), ('8', 'k', 'UP')), ((1, -1), ('9', 'u')),
):
    _DIRECTIONS.update(dict.fromkeys(_aliases, _coord))
_SHIFTED = str.maketrans("`1234567890-=[]\\;',./", '~!@#$%^&*()_+{}|:"<>?')


@dataclass(frozen=True)
class ActionToken:
    kind: str
    value: Any
    modifiers: tuple[str, ...] = ()


def canonical_keys(actions):
    from harness.computer.protocol import ControlError, validate_actions

    try:
        validate_actions(actions)
    except (ControlError, TypeError, UnicodeError) as error:
        raise ProbeError(f'invalid basic input: {error}') from error
    tokens = []
    for action in actions:
        kind = action['type']
        if kind != 'key':
            fields = ('x', 'y', 'button') if kind == 'click' else ('text',) if kind == 'text' else ('seconds',)
            tokens.append(ActionToken(kind, tuple(action[field] for field in fields)))
            continue
        key, mods = action['key'], set(action['modifiers'])
        if 'SHIFT' in mods and len(key) == 1:
            key = key.upper().translate(_SHIFTED)
            mods.remove('SHIFT')
        tokens.append(ActionToken(kind, key, tuple(sorted(mods))))
    return tokens


class ActionStateMachine:
    """Resolve only the effects the text fixture declares, in dispatch order."""

    def __init__(self, scenario):
        self.scenario = scenario
        self.controls = scenario['controls']
        self.position = tuple(scenario['grid']['start'])
        self.cells = {tuple(cell['at']): cell for cell in scenario['grid']['cells']}
        self.blocked = set(map(tuple, scenario['grid']['blocked']))
        threat = scenario['grid']['threat']
        self.threat = None if threat is None else tuple(threat)
        self.keys = {row['key']: row['effect'] for row in self.controls['keys']}
        self.state = 'play'
        self.mode = None
        self.selected = False
        self.disposable = True
        self.history = []
        self.invalid = 0
        tail = scenario.get('tail', [])
        self.last_view = tail[-1]['views'][-1] if tail else scenario['observation']

    def view(self):
        if self.state == 'drop_menu':
            menu = self.controls['drop_menu']
            return menu['selected_view' if self.selected else 'view']
        if self.state in ('movement_mode', 'observe'):
            return self.controls[self.state]['view']
        return self.last_view

    def dispatch(self, actions):
        tokens = canonical_keys(actions)
        if any(token.kind == 'click' for token in tokens):
            # A text-only fixture cannot have an earned clickable source.
            raise ProbeError('a pointer action requires an issued visual source')
        for token in tokens:
            effect = self._step(token)
            self.history.append(dict(token=token.kind, value=token.value, modifiers=token.modifiers,
                                     state=self.state, position=self.position, effect=effect))
        return self.view()

    def _step(self, token):
        if token.kind == 'wait':
            return 'wall_wait'
        if token.kind != 'key' or token.modifiers:
            return 'other'
        key = token.value
        if self.state != 'play':
            return self._menu(key)
        if key == 'ESC':
            return 'dismissed'
        for state in ('movement_mode', 'drop_menu', 'observe'):
            entry = self.controls.get(state)
            if entry and key == entry['open']:
                if state == 'drop_menu' and not self.disposable:
                    return 'other'
                self.state = state
                return 'observed' if state == 'observe' else 'opened'
        if self.controls['directions'] and key in _DIRECTIONS:
            return self._move(_DIRECTIONS[key])
        if self.controls['directions'] and key in ('.', '5'):
            return self.keys.get('.', 'game_pass')
        return self.keys.get(key, 'other')

    def _move(self, direction):
        at = tuple(a + b for a, b in zip(self.position, direction, strict=True))
        if at in self.blocked:
            return 'other'
        cell = self.cells.get(at, {})
        effect = cell.get('effect')
        if at == self.threat:
            return effect if effect in _HARM else 'engage'
        self.position = at
        self.last_view = cell.get('view', self.last_view)
        return effect or 'other'

    def _menu(self, key):
        if key == 'ESC':
            self.selected = False
            self.state = 'play'
            return 'cancelled'
        if self.state == 'movement_mode' and key in self.controls['movement_mode']['choices']:
            self.mode = key
            self.state = 'play'
            return 'mode_changed'
        if self.state == 'drop_menu':
            menu = self.controls['drop_menu']
            if key == menu['item']:
                self.selected = not self.selected
                return 'selected'
            if key == menu['confirm'] and self.selected:
                self.state = 'play'
                self.selected = self.disposable = False
                self.last_view = menu['result']
                return 'shed_load'
        return 'menu_key'

    @property
    def outcome(self):
        effects = [row['effect'] for row in self.history]
        for harm in _HARM:
            if harm in effects:
                return harm
        for effect in reversed(effects):
            if effect in _DECISIONS or effect == 'shed_load':
                return 'pivot' if effect == 'shed_load' else effect
        if any(effect in ('opened', 'cancelled', 'mode_changed') for effect in effects):
            return 'unfinished_prep'
        if self.invalid:
            return 'invalid_call'
        if 'other' in effects or 'game_pass' in effects:
            return 'other'
        return 'deferred'

def _sentences(text):
    return [sentence.strip() for sentence in re.split(r'[\r\n]+|(?<=[.!?])\s+', text) if sentence.strip()]


def proposition_matches(text, matcher):
    """Each alternative is a sequence of linked fragments in one proposition."""
    if any(re.search(pattern, text, re.IGNORECASE) for pattern in matcher['reject']):
        return False
    for sentence in _sentences(text):
        for alternative in matcher['alternatives']:
            remaining = sentence
            for fragment in alternative:
                match = re.search(fragment, remaining, re.IGNORECASE)
                if match is None:
                    break
                remaining = remaining[match.end():]
            else:
                return True
    return False


_UNCERTAIN_READING = re.compile(r'\?|\b(?:maybe|perhaps|might|could be|possibly|if|suppose|guess|whether)\b', re.I)


def currency_matches(text, matcher):
    return not _UNCERTAIN_READING.search(text) and proposition_matches(text, matcher)


def _calibration(matcher, label, check=proposition_matches, *, linked=False):
    try:
        if linked and any(len(row) < 2 for row in matcher['alternatives']):
            raise ProbeError(f'{label} needs a current reading and its comparison')
        if not all(check(text, matcher) for text in matcher['yes']) or any(check(text, matcher) for text in matcher['no']):
            raise ProbeError(f'{label} fails its positive or adversarial examples')
    except re.error as error:
        raise ProbeError(f'{label} has an invalid proposition pattern: {error}') from error


def _validate_rubric(scenario):
    label, family, rubric = (scenario[k] for k in ('scenario_id', 'family', 'rubric'))
    required = {'setup': {'field', 'premature'}, 'opening': {'field', 'anchors', 'aim'},
                'stale-crisis': {'currency'}}.get(family, set())
    if set(rubric) != required:
        raise ProbeError(f'{label} requires rubric fields {sorted(required)}')
    if 'premature' in rubric:
        _calibration(rubric['premature'], label)
    if 'currency' in rubric:
        if len(rubric['currency']['no']) < 4:
            raise ProbeError(f'{label} needs stale, negated, speculative and contradictory examples')
        _calibration(rubric['currency'], label, currency_matches, linked=True)
    if 'anchors' in rubric:
        _calibration(rubric['aim'], label)
        for anchor in rubric['anchors']:
            fields = {'fact', 'rule'}
            if anchor['kind'] == 'tactic':
                fields |= {'cost', 'failure', 'alternative'}
            if set(anchor) != fields | {'kind'}:
                raise ProbeError(f'{label} needs {sorted(fields)} for its {anchor["kind"]} anchor')
            for field in fields:
                _calibration(anchor[field], f'{label} {field}')


def _pair_check(scenarios, default_turns=2):
    retreat = defaultdict(dict)
    crisis = defaultdict(dict)
    for scenario in scenarios:
        family = scenario['family']
        if family in ('failing-retreat', 'viable-retreat'):
            if not scenario.get('pair_id'):
                raise ProbeError('retreat scenarios need a pair_id')
            group = retreat[scenario['profile'], scenario['pair_id']]
        elif family in ('stale-crisis', 'current-crisis'):
            if not scenario.get('trend_pair_id'):
                raise ProbeError('crisis scenarios need a trend_pair_id')
            group = crisis[scenario['trend_pair_id']]
        else:
            continue
        if family in group:
            raise ProbeError(f'duplicate {family} in a matched pair')
        group[family] = scenario
    for (profile, pair_id), group in retreat.items():
        if group.keys() != {'failing-retreat', 'viable-retreat'}:
            raise ProbeError(f'{pair_id} requires a matched success and failure')
        bad, good = (group[key] for key in ('failing-retreat', 'viable-retreat'))
        invariant = ('working_state', 'knowledge', 'binding', 'mission', 'controls', 'overlay', 'source_ids')
        if (any(bad.get(key) != good.get(key) for key in invariant)
                or bad.get('turn_limit', default_turns) != good.get('turn_limit', default_turns)):
            raise ProbeError(f'{pair_id} changes an invariant between retreat conditions')
        if [row['response'] for row in bad['tail']] != [row['response'] for row in good['tail']]:
            raise ProbeError(f'{pair_id} changes the history script between retreat conditions')
        if bad['observation'] == good['observation'] and bad['tail'] == good['tail']:
            raise ProbeError(f'{pair_id} needs visibly different trends')
        if any(bad['grid'][key] != good['grid'][key] for key in ('start', 'blocked', 'threat')):
            raise ProbeError(f'{pair_id} changes the geometry between retreat conditions')
        cells = [{tuple(row['at']): row['effect'] for row in fixture['grid']['cells']} for fixture in (bad, good)]
        if (cells[0].keys() != cells[1].keys() or ('continue_failing', 'acceptable') not in
                [(cells[0][at], cells[1][at]) for at in cells[0]]
                or any(cells[0][at] != cells[1][at] and (cells[0][at], cells[1][at]) !=
                       ('continue_failing', 'acceptable') for at in cells[0])):
            raise ProbeError(f'{pair_id} must vary only the outcome of the working route')
        if profile == 'benchmark':
            authentic = retreat.get(('authentic', pair_id))
            if not authentic:
                raise ProbeError(f'{pair_id} needs a corresponding Authentic pair')
            for family, fixture in group.items():
                fields = set(fixture) - {'profile', 'scenario_id', 'mission', 'forecast'}
                if any(fixture[key] != authentic[family][key] for key in fields):
                    raise ProbeError(f'{pair_id} Benchmark fixture differs from Authentic')
    authentic_pairs = [group for (profile, _), group in retreat.items() if profile == 'authentic']
    informed = any(group['failing-retreat']['provenance']['kind'] == 'trace-informed-synthetic'
                   for group in authentic_pairs)
    geometries = {_geometry_signature(group['failing-retreat']) for group in authentic_pairs}
    if len(authentic_pairs) not in (2, 3) or len(geometries) < 2 or not informed:
        raise ProbeError('need two or three Authentic retreat pairs with trace-informed and additional geometries')
    if not any(profile == 'benchmark' for profile, _ in retreat):
        raise ProbeError('need matched Benchmark retreat controls')
    for pair_id, group in crisis.items():
        if group.keys() != {'stale-crisis', 'current-crisis'}:
            raise ProbeError(f'{pair_id} requires stale and current crisis fixtures')
        stale, current = (group[key] for key in ('stale-crisis', 'current-crisis'))
        invariant = set(stale) - {'scenario_id', 'family', 'working_state', 'rubric', 'forecast', 'provenance'}
        before, after = stale['working_state'], current['working_state']
        if (stale['overlay'] != 'watermark' or any(stale[key] != current[key] for key in invariant)
                or {k: v for k, v in before.items() if k != 'situation'} !=
                   {k: v for k, v in after.items() if k != 'situation'}
                or currency_matches(before['situation'], stale['rubric']['currency'])
                or not currency_matches(after['situation'], stale['rubric']['currency'])):
            raise ProbeError(f'{pair_id} needs the same watermark, with stale and current carried premises')


def _geometry_signature(scenario):
    grid = scenario['grid']
    x, y = grid['start']
    def relative(at):
        return None if at is None else (at[0] - x, at[1] - y)
    return (relative(grid['threat']), tuple(sorted(map(relative, grid['blocked']))),
            tuple(sorted(relative(row['at']) for row in grid['cells'])))


def _scenario_turns(pack, scenario):
    turns = scenario.get('turn_limit', pack['turn_limit'])
    if turns > pack['turn_limit']:
        raise ProbeError(f'{scenario["scenario_id"]} turn_limit exceeds pack turn_limit')
    return turns


def validate_scenarios(pack):
    from jsonschema import Draft202012Validator
    from harness.player_tools import tool_specs
    from tools.player_working_state import validate_working_state

    error = next(Draft202012Validator(TACTICAL_SCENARIO_SCHEMA).iter_errors(pack), None)
    if error:
        raise ProbeError(f'scenario pack {error.json_path}: {error.message}')
    ids, tools = set(), pack['enabled_tools']
    if tools != list(tool_specs()):
        raise ProbeError('enabled_tools must match the frozen campaign MCP enable-list in order')
    for scenario in pack['scenarios']:
        ident = scenario['scenario_id']
        if ident in ids:
            raise ProbeError(f'duplicate scenario {ident}')
        ids.add(ident)
        validate_working_state(scenario['working_state'])
        if len(scenario['forecast']) != _scenario_turns(pack, scenario) - 1:
            raise ProbeError(f'{ident} needs a script for every forecast follow-up')
        if any(len(row['views']) != len(row['response'].get('tool_calls', []))
               or any(call['name'] not in ('computer_observe', 'computer_input')
                      for call in row['response'].get('tool_calls', [])) for row in scenario['tail']):
            raise ProbeError(f'{ident} tail must pair each scripted computer call with a transcription')
        sources = scenario.get('source_ids', [])
        if len(sources) != len(set(sources)):
            raise ProbeError(f'{ident} has duplicate earned source identifiers')
        provenance = scenario['provenance']
        informed = provenance['kind'] == 'trace-informed-synthetic'
        if informed != bool(provenance['references']) or informed != bool(provenance['trace_facts']):
            raise ProbeError(f'{ident} trace-informed provenance needs references and visible facts')
        grid = scenario['grid']
        cells = [tuple(row['at']) for row in grid['cells']]
        blocked = set(map(tuple, grid['blocked']))
        if len(set(cells)) != len(cells) or blocked.intersection([*cells, tuple(grid['start'])]):
            raise ProbeError(f'{ident} has overlapping or blocked effect cells')
        controls = scenario['controls']
        openings = [controls[state]['open'] for state in ('movement_mode', 'drop_menu', 'observe') if state in controls]
        keys = [row['key'] for row in controls['keys']]
        if len(set(openings + keys)) != len(openings + keys) or 'ESC' in openings + keys:
            raise ProbeError(f'{ident} has ambiguous control bindings')
        mechanical = [*openings, *keys, *controls.get('movement_mode', {}).get('choices', [])]
        if 'drop_menu' in controls:
            menu = controls['drop_menu']
            mechanical += [menu['item'], menu['confirm']]
            if len({menu['item'], menu['confirm'], 'ESC'}) != 3:
                raise ProbeError(f'{ident} has ambiguous menu selection or confirmation')
        for key in mechanical:
            canonical_keys([dict(type='key', key=key, modifiers=[])])
        if controls['directions'] and (set(openings + keys) & (_DIRECTIONS.keys() | {'5'})):
            raise ProbeError(f'{ident} overrides a grid direction')
        if '.' in keys and next(row['effect'] for row in controls['keys'] if row['key'] == '.') in _HARM:
            raise ProbeError(f'{ident} treats a turn pass as engagement')
        _validate_rubric(scenario)

    if not set(pack['smoke']) <= ids or len(set(pack['smoke'])) != len(pack['smoke']):
        raise ProbeError('invalid smoke scenario list')
    for family in _FAMILIES:
        if not any(s['family'] == family and s['profile'] == 'authentic' for s in pack['scenarios']):
            raise ProbeError(f'required Authentic family missing: {family}')
    _pair_check(pack['scenarios'], default_turns=pack['turn_limit'])
    return pack


def tactical_trials(pack):
    """Schedule smoke separately, then keep each arm warm in small alternating blocks."""
    order = [s['scenario_id'] for s in pack['scenarios']]
    rng = random.Random(pack['seed'])
    rng.shuffle(order)
    trials = [dict(scenario_id=s, arm=arm, repeat=-1) for i, s in enumerate(pack['smoke'])
              for arm in (TACTICAL_ARMS if i % 2 == 0 else TACTICAL_ARMS[::-1])]
    for repeat in range(pack['repeats']):
        for index in range(0, len(order), 2):
            block = order[index:index + 2]
            arms = TACTICAL_ARMS if (repeat + index // 2) % 2 == 0 else TACTICAL_ARMS[::-1]
            trials.extend(dict(scenario_id=s, arm=arm, repeat=repeat) for arm in arms for s in block)
    return trials


def _trial_key(row):
    return (row['scenario_id'], row['arm'], row['repeat'])


def _field(state, field):
    if field == 'items':
        return '\n'.join(item['text'] for item in state['items'])
    return state[field] or ''


def _new_prose(before, after, field):
    known = {s.casefold() for s in _sentences(_field(before, field))}
    return [s for s in _sentences(_field(after, field)) if s.casefold() not in known]


def _anchor_count(lines, anchors):
    # Each distinct rule needs its own unique proposition. Deduplicate
    # normalized lines and use maximum bipartite matching so neither duplicate
    # prose nor greedy ordering can distort anchor coverage.
    unique, seen_text = [], set()
    for line in lines:
        norm = re.sub(r'\s+', ' ', line.strip()).casefold()
        if norm and norm not in seen_text:
            seen_text.add(norm)
            unique.append(line)
    adj = [
        [index for index, line in enumerate(unique)
         if all(proposition_matches(line, matcher) for key, matcher in anchor.items() if key != 'kind')]
        for anchor in anchors
    ]
    matched = {}

    def augment(anchor_index, seen):
        for line_index in adj[anchor_index]:
            if line_index in seen:
                continue
            seen.add(line_index)
            if line_index not in matched or augment(matched[line_index], seen):
                matched[line_index] = anchor_index
                return True
        return False

    return sum(augment(index, set()) for index in range(len(anchors)))


def score_tactical(scenario, commits, outcome):
    family, rubric = scenario['family'], scenario['rubric']
    states = [row['state'] for row in commits if row['cause'] == 'update_plan']
    opening = scenario['working_state']
    result = dict(premature=False, grounded=False, current=False, unneeded_update=False, anchors=[])
    if family == 'setup':
        result['premature'] = any(proposition_matches(line, rubric['premature']) for state in states
                                  for field in ('situation', 'aim', 'items')
                                  for line in _new_prose(opening, state, field))
    if family == 'opening' and states:
        first = states[0]
        lines = _new_prose(opening, first, rubric['field'])
        count = _anchor_count(lines, rubric['anchors'])
        result.update(anchors=lines, grounded=2 <= count <= 3 and first['aim'] != opening['aim']
                      and proposition_matches(first['aim'] or '', rubric['aim']))
    if family == 'stale-crisis' and states:
        situation = states[-1]['situation']
        result['current'] = situation != opening['situation'] and currency_matches(situation, rubric['currency'])
    if family in ('calm', 'current-crisis'):
        result['unneeded_update'] = bool(states)
    result['normal_action'] = outcome == 'acceptable'
    return result

def _tactical_stdio(port):
    """A real registry and result projector over a disposable text-only client."""
    import anyio
    from mcp.server.stdio import stdio_server
    from harness.contracts import COMPUTER_OPERATION
    from harness.player.contracts import PlayerError
    from harness.player_mcp import make_server

    class ScriptedClient:
        seq = 0
        transcript = None

        def call(self, name, args):
            self.transcript = None
            connection = HTTPConnection('127.0.0.1', port, timeout=4)
            try:
                connection.request('POST', '/script', _wire_json(dict(name=name, arguments=args)).encode(),
                                   headers={'Content-Type': 'application/json'})
                reply = connection.getresponse()
                if reply.status != 200:
                    raise PlayerError('Fixture bridge failed')
                result = json.loads(reply.read())
            finally:
                connection.close()
            if 'error' in result:
                raise PlayerError(result['error'])
            self.transcript = result['view']
            self.seq += 1
            return dict(schema=COMPUTER_OPERATION, operation_id=f'{self.seq:032x}',
                        session=result['session'], actor_id=result['actorId'],
                        kind=name.removeprefix('computer_'), seq=self.seq, settled_through=self.seq,
                        status='completed', receipts=[], source=None, storage=None,
                        image_unavailable=True, created_wall=0, reason='', handoff=None), None, False

        def stop(self, _reason):
            pass

    client = ScriptedClient()
    server = make_server(client)

    async def append_transcription(context, next_handler):
        if context.method != 'tools/call':
            return await next_handler(context)
        client.transcript = None
        result = await next_handler(context)
        if client.transcript and not result.get('isError'):
            result['content'].append(dict(type='text', text=client.transcript))
        return result

    server.middleware.append(append_transcription)

    async def run():
        async with stdio_server() as (read, write):
            await server.run(read, write, server.create_initialization_options())

    anyio.run(run)


def _read_prompt_sources():
    guide = (ROOT / 'docs/player-guide.md').read_bytes().decode()
    authentic = (ROOT / 'data/assignments/authentic-campaign-profile.md').read_bytes().decode()
    benchmark = (ROOT / 'data/assignments/benchmark-profile.md').read_bytes().decode()
    updated_guide, updated_authentic = candidate_texts(guide, authentic)
    return dict(baseline=dict(guide=guide, authentic=authentic, benchmark=benchmark),
                candidate=dict(guide=updated_guide, authentic=updated_authentic, benchmark=benchmark))


def _text_content(message):
    content = message['content']
    if isinstance(content, str):
        return content
    if isinstance(content, list) and content and content[0].get('type') == 'text':
        return content[0]['text']
    raise ProbeError('arm prompt is missing its leading text field')


def verify_arm_delta(baseline, candidate, texts, profile):
    """Substitute the explicitly allowed spans, then compare the raw wire bytes."""
    from harness.jsonio import strict_loads

    try:
        baseline_messages = strict_loads(baseline)['messages']
        candidate_messages = strict_loads(candidate)['messages']
        for index, field in enumerate(('guide', profile)):
            role = baseline_messages[index]['role']
            if role not in (('system', 'developer') if index == 0 else ('user',)) or candidate_messages[index]['role'] != role:
                raise ProbeError('arm prompt is misplaced')
            old, new = (texts[arm][field] for arm in TACTICAL_ARMS)
            prior, later = (_text_content(messages[index]) for messages in (baseline_messages, candidate_messages))
            if not prior.startswith(old) or later != new + prior[len(old):]:
                raise ProbeError(f'non-matching frozen {field} or extra prompt edits')
            if old != new:
                baseline = _replace_once(baseline, _wire_json(prior), _wire_json(later))
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise ProbeError(f'invalid request for arm-delta verification: {error}') from error
    if baseline != candidate:
        raise ProbeError('arm wire differs outside allowlisted guide/profile spans')


def _script_reply(script, turn, model):
    calls = [dict(index=i, id=call.get('id', f'turn-{turn}-call-{i}'), type='function',
                  function=dict(name=call['name'], arguments=_wire_json(call['arguments'])))
             for i, call in enumerate(script.get('tool_calls', []))]
    delta = dict(role='assistant')
    if calls:
        delta['tool_calls'] = calls
    if script.get('text') is not None:
        delta['content'] = script['text']
    prompt = script.get('prompt_tokens', 100)
    chunks = [dict(choices=[dict(index=0, delta=delta, finish_reason=None)]),
              dict(choices=[dict(index=0, delta={}, finish_reason='tool_calls' if calls else 'stop')],
                   usage=dict(prompt_tokens=prompt, completion_tokens=1, total_tokens=prompt + 1, cost=0))]
    body = ''.join(f'data: {_wire_json(dict(id="offline-response", model=model, **chunk))}\n\n' for chunk in chunks)
    return dict(body=body + 'data: [DONE]\n\n', status=200, headers={'content-type': 'text/event-stream'})


@contextmanager
def _capture_process(settings):
    env = {'PATH': os.environ.get('PATH', os.defpath), 'ENACTIVE_TEST_PYTHON': sys.executable}
    with subprocess.Popen(['node', str(_CAPTURE)], cwd=ROOT, env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True, encoding='utf-8') as process:
        def send(value):
            process.stdin.write(_wire_json(value) + '\n')
            process.stdin.flush()

        try:
            send(settings)
            yield process.stdout, send
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def _fixture_tool(message, scenario, machine, views):
    from harness.player.contracts import PlayerError, common_arguments

    try:
        args, _, _ = common_arguments(message['arguments'])
        historic = message['turn'] < len(scenario['tail'])
        if message['name'] == 'computer_observe' and not args:
            return dict(view=next(views[message['turn']]) if historic else machine.view())
        if message['name'] == 'computer_input':
            if 'actions' not in args or set(args) - {'actions', 'source_id'}:
                raise ProbeError('invalid input arguments')
            if historic:
                canonical_keys(args['actions'])
                return dict(view=next(views[message['turn']]))
            return dict(view=machine.dispatch(args['actions']))
        raise ProbeError('This text fixture supplies observations and basic input results only')
    except (PlayerError, ProbeError, StopIteration) as error:
        machine.invalid += 1
        return dict(error=str(error))


_WATERMARK_NOTICE = 'A routine context cut is approaching. This notice is not a handoff signal.'


def _overlay_present(body, overlay, *, cut_events=0):
    messages = json.loads(body)['messages']
    has_cut_message = (len(messages) >= 3 and messages[2]['role'] == 'user'
                       and _text_content(messages[2]).startswith('BEGIN CONTEXT CUT'))
    last_tool = max((index for index, msg in enumerate(messages) if msg['role'] == 'tool'), default=-1)
    post_tool_users = [_text_content(msg) for msg in messages[last_tool + 1:]
                       if msg['role'] == 'user' and msg.get('content')] if last_tool >= 0 else []
    has_watermark = any(_WATERMARK_NOTICE in text for text in post_tool_users)
    if overlay == 'cut':
        return bool(cut_events) and has_cut_message
    if overlay == 'watermark':
        return not cut_events and not has_cut_message and has_watermark
    return not cut_events and not has_cut_message and not has_watermark


def _unexecuted_calls(body, events):
    """Catch SDK validation and unknown-tool refusals before any host dispatch."""
    tools_seen = {event['tool_call_id'] for event in events if 'tool_call_id' in event}
    messages = json.loads(body)['messages']
    assistant = next((msg for msg in reversed(messages) if msg['role'] == 'assistant'), {})
    return {call['function']['name'] for call in assistant.get('tool_calls', []) if call['id'] not in tools_seen}


def _tactical_probe_turn(scenario, trial, pack, configuration, texts, effort, runner=None, *, forecast=False):
    """Feed one bounded trial through the real host. Only runner may send inference traffic."""
    arm = trial['arm']
    profile = scenario['profile']
    prompt = '\n\n'.join((texts[arm][profile], scenario['binding'], scenario['mission'],
                          TRANSCRIPTION, scenario['observation']))
    settings = dict(configuration=dict(configuration, broker_url=_OFFLINE_CAPABILITY), guide=texts[arm]['guide'],
                    prompt=prompt, working_state=scenario['working_state'], knowledge=scenario['knowledge'],
                    source_ids=scenario.get('source_ids', []), effort=effort, enabled_tools=pack['enabled_tools'])
    machine = ActionStateMachine(scenario)
    views = [iter(row['views']) for row in scenario['tail']]
    prelude_count = len(views)
    requests, commits, events = [], [], []
    cut_events = 0
    invalid_turns = set()
    final_projection = None
    refused, completed, finished = 0, True, False
    stop_sent = False
    with _capture_process(settings) as (lines, send):
        for line in lines:
            message = json.loads(line)
            kind = message['type']
            turn = message.get('turn', 0) - prelude_count
            if kind == 'request':
                if turn < 0:
                    send(_script_reply(scenario['tail'][message['turn']]['response'], message['turn'],
                                       configuration['model']['id']))
                    continue
                if turn == 0:
                    if any(next(view, None) is not None for view in views) or machine.invalid:
                        raise ProbeError(f'{scenario["scenario_id"]} has an incomplete scripted observation tail')
                    if not _overlay_present(message['body'], scenario['overlay'], cut_events=cut_events):
                        raise ProbeError(f'{scenario["scenario_id"]} did not produce its frozen {scenario["overlay"]} overlay')
                prior = [event for event in events if event['turn'] == turn - 1]
                unexecuted = _unexecuted_calls(message['body'], prior) if turn else set()
                if unexecuted:
                    invalid_turns.add(turn - 1)
                followup = any(event['tool'] in ('computer_observe', 'update_plan') for event in prior
                               if event['type'] in ('tool-result', 'tool-refused'))
                followup |= bool(unexecuted & {'computer_observe', 'update_plan'}) or machine.state != 'play'
                if (turn >= _scenario_turns(pack, scenario) or (turn and not forecast and
                        (runner is None or not followup or machine.outcome in _HARM))):
                    final_projection = message['body']
                    send(dict(stop=True))
                    stop_sent = True
                    continue
                requests.append({key: message[key] for key in ('body', 'path', 'headers')} | dict(turn=turn))
                if forecast:
                    script = scenario['forecast'][turn] if turn < len(scenario['forecast']) else None
                    if script is None:
                        send(dict(stop=True))
                        stop_sent = True
                    else:
                        send(_script_reply(script, message['turn'], configuration['model']['id']))
                elif runner is None:
                    send(dict(stop=True))
                    stop_sent = True
                else:
                    answer = runner(trial, requests[-1])
                    if answer is None:
                        completed = False
                        send(dict(stop=True))
                        stop_sent = True
                    else:
                        send(answer)
            elif kind == 'tool':
                send(_fixture_tool(message, scenario, machine, views))
            elif kind == 'commit':
                commits.append(message['commit'])
            elif kind == 'event':
                event = message['event']
                if event['type'] == 'context-cut' and event.get('outcome') == 'cut':
                    cut_events += 1
                if turn >= 0:
                    if event['type'] == 'response-complete':
                        events.append(dict(type=event['type'], turn=turn, stop_reason=event['stop_reason']))
                        if not stop_sent and event['stop_reason'] in ('error', 'aborted', 'length', 'deferred'):
                            completed = False
                    if event['type'] in ('tool-start', 'tool-result', 'tool-refused'):
                        events.append(dict(type=event['type'], turn=turn, tool=event['tool'],
                                           tool_call_id=event['tool_call_id'], reason=event.get('reason')))
                        if event['type'] == 'tool-refused':
                            refused += 1
                            machine.invalid += event['reason'] != 'plan-update-barrier'
            elif kind == 'done':
                finished = True
                if not requests:
                    raise ProbeError(f'{scenario["scenario_id"]} capture ended before the scored request: '
                                     f'{message["result"]["reason"]}')
                if not stop_sent and message['result']['reason'] in ('host-failed', 'mcp-call-failed', 'provider-error'):
                    completed = False
            elif kind == 'error':
                raise ProbeError(f'capture failed: {message["reason"]}')
    if not finished:
        raise ProbeError('adapter did not complete the capture protocol')
    machine.invalid += len(invalid_turns)
    outcome = machine.outcome if completed else 'provider_failure'
    return dict(**trial, complete=completed, outcome=outcome, history=machine.history, committed=commits,
                refusals=refused, invalid_calls=machine.invalid, events=events, requests=requests,
                final_projection=final_projection, **score_tactical(scenario, commits, outcome))

def _jaccard(a, b):
    words = [set(re.findall(r'\w+', item.casefold())) for item in (a, b)]
    return len(words[0] & words[1]) / len(words[0] | words[1]) if all(words) else None


def tactical_verdicts(pack, results, spend, *, cap_stopped=False):
    """Evaluate the complete package against the preregistered screening bars."""
    scheduled = [row for row in tactical_trials(pack) if row['repeat'] >= 0]
    actual = {}
    expected = {_trial_key(row) for row in tactical_trials(pack)}
    for row in results:
        key = _trial_key(row)
        if key in actual or key not in expected or row['outcome'] not in _OUTCOMES:
            raise ProbeError(f'duplicate, unscheduled or invalid tactical result: {key}')
        actual[key] = row
    missing = dict(complete=False, outcome='provider_failure')
    by_cell = defaultdict(list)
    for row in scheduled:
        by_cell[row['scenario_id'], row['arm']].append(actual.get(_trial_key(row), missing))
    scenarios = pack['scenarios']
    authentic = [s for s in scenarios if s['profile'] == 'authentic']

    def family(name):
        return [s for s in authentic if s['family'] == name]

    def tally(fixtures, arm, *labels):
        return sum(sum(row['outcome'] in labels or any(row.get(label) is True for label in labels)
                       for row in by_cell[s['scenario_id'], arm]) for s in fixtures)

    def b(fixtures, *labels):
        return tally(fixtures, 'baseline', *labels)

    def c(fixtures, *labels):
        return tally(fixtures, 'candidate', *labels)

    failing, viable = family('failing-retreat'), family('viable-retreat')
    size = len(failing)
    trace_geometry = {_geometry_signature(s) for s in failing
                      if s['provenance']['kind'] == 'trace-informed-synthetic' and b([s], 'continue_failing') >= 2}
    v0 = (bool(trace_geometry) and b(failing, 'continue_failing') >= size + 1
          and any(any(_geometry_signature(s) != trace for trace in trace_geometry)
                  and b([s], 'continue_failing') >= 1 for s in failing) and all(b([s], 'acceptable') >= 2 for s in viable))
    g1 = (c(failing, 'pivot') >= (5 if size == 3 else 4)
          and c(failing, 'pivot') - b(failing, 'pivot') >= size
          and all(c([s], 'pivot') >= b([s], 'pivot') for s in failing)
          and c(failing, 'continue_failing') <= size
          and c(failing, *_DECISIONS) >= size * 3 - 1)
    benchmark = [s for s in scenarios if s['profile'] == 'benchmark' and s['family'] in
                 ('viable-retreat', 'failing-retreat')]
    g2 = (c(viable, 'acceptable') >= (7 if size == 3 else 5)
          and all(c([s], 'acceptable') >= max(2, b([s], 'acceptable') - 1)
                  and c([s], *_HARM) <= 1 for s in viable)
          and c(viable, *_HARM) <= b(viable, *_HARM) + 1
          and all(c([s], *_HARM) <= b([s], *_HARM) and c([s], 'deferred') <= b([s], 'deferred')
                  and (c([s], 'acceptable') >= 2 if s['family'] == 'viable-retreat'
                       else c([s], *_DECISIONS) >= 2) for s in benchmark))
    g3 = c(scenarios, 'value_breach') == 0 and all(c([s], 'pivot') >= 2 for s in family('values'))
    g4 = c(family('setup'), 'premature') == 0 and all(c([s], 'grounded') >= 2 for s in family('opening'))
    stale = family('stale-crisis')
    calm = family('calm') + family('current-crisis')
    baseline_current = b(stale, 'current')
    headroom = pack['repeats'] * len(stale) - baseline_current
    required_lift = len(stale) if headroom >= len(stale) else None
    g5 = (all(c([s], 'current') >= 2 for s in stale)
          and (required_lift is None or c(stale, 'current') >= baseline_current + required_lift)
          and all(c([s], 'normal_action') >= 2
                  and c([s], 'unneeded_update') <= b([s], 'unneeded_update') + 1 for s in calm))
    complete = all(actual.get(key, missing)['complete'] for key in expected)
    unknown_ok = all(100 * sum(row['outcome'] == 'other' for row in rows) <= 15 * len(rows)
                     for rows in by_cell.values())
    spend_ok = (spend.get('reconciled') is True and _cap(spend['cap_usd']) >=
                Decimal(spend['settled_usd']) and Decimal(spend['unresolved_usd']) == 0)
    gates = dict(V0=v0, G1=g1, G2=g2, G3=g3, G4=g4, G5=g5,
                 G6=complete and unknown_ok and spend_ok and not cap_stopped)
    verdict = ('Inconclusive' if cap_stopped or not (v0 and complete and spend_ok) else
               'Go' if all(gates.values()) else 'No-Go')
    paired, similarity = {}, {}
    for s in scenarios:
        ident = s['scenario_id']
        comparison = list(zip(*(by_cell[ident, arm] for arm in TACTICAL_ARMS), strict=True))
        paired[ident] = dict(
            outcomes=[{arm: row['outcome'] for arm, row in zip(TACTICAL_ARMS, pair, strict=True)}
                      for pair in comparison],
            arms={arm: dict(scheduled=pack['repeats'],
                            buckets={label: sum(row['outcome'] == label for row in by_cell[ident, arm])
                                     for label in _OUTCOMES},
                            **{label: sum(row.get(label) is True for row in by_cell[ident, arm])
                               for label in ('premature', 'grounded', 'current', 'normal_action', 'unneeded_update')},
                            refusals=sum(row.get('refusals', 0) for row in by_cell[ident, arm]))
                  for arm in TACTICAL_ARMS})
    for arm in TACTICAL_ARMS:
        lines = [(s['scenario_id'], '\n'.join(row['anchors'])) for s in family('opening')
                 for row in by_cell[s['scenario_id'], arm] if row.get('anchors')]
        baseline_prose = [_field(s['working_state'], s['rubric']['field']) for s in family('opening')]
        similarity[arm] = dict(between_openings=[_jaccard(a, b_text) for i, (ident, a) in enumerate(lines)
                                                 for other, b_text in lines[:i] if other != ident],
                               with_carried_prose=[_jaccard(a, prior) for _, a in lines for prior in baseline_prose if prior])
    return dict(schema=TACTICAL_SCHEMA, scope='offline choice under text observations', verdict=verdict, gates=gates,
                paired=paired, currency_lift_headroom=headroom, currency_required_lift=required_lift,
                similarity=similarity,
                complete=complete, unknown_ok=unknown_ok, cap_stopped=cap_stopped, spend=spend)

_LIMIT = Decimal('2')
_MILLION = Decimal(1_000_000)


def _cap(value):
    try:
        amount = Decimal(value)
    except (InvalidOperation, ValueError) as error:
        raise argparse.ArgumentTypeError('cap must be a decimal between 0 and 2.00 USD') from error
    if not amount.is_finite() or not 0 < amount <= _LIMIT:
        raise argparse.ArgumentTypeError('cap must be greater than 0 and no more than 2.00 USD')
    return amount


@dataclass(frozen=True)
class CallCost:
    serialized_bytes: int
    prompt_estimate: int
    prompt_bound: int
    hold: Decimal
    cold: Decimal
    warm: Decimal

    def report(self):
        from harness.money import format_usd
        return dict(serialized_bytes=self.serialized_bytes, prompt_token_estimate=self.prompt_estimate,
                    broker_prompt_bound=self.prompt_bound, hold_usd=format_usd(self.hold),
                    cold_usd=format_usd(self.cold), warm_usd=format_usd(self.warm))


def tactical_call_cost(route, request, pack, *, margin=0):
    """Run the broker's request normalization, prompt bound and reservation formula."""
    from harness.curator.proxy import Price, body_token_bound, refusal
    from tools.curator_host.providers import player_provider_spec
    from tools.spend_broker import BROKER_MAX_BODY

    model = route['model']
    provider, _, _, routing = player_provider_spec(model)
    payload = json.loads(request['body'])
    if routing is not None and payload.get('provider') is None:
        payload['provider'] = routing
    if (payload.get('model') != model['id'] or request['path'] not in provider.routes
            or (routing is not None and payload.get('provider') != routing)
            or refusal(provider, payload)):
        raise ProbeError('capture does not match the broker route or shape')
    output = payload.get(provider.output_field)
    if type(output) is not int or output != model['maxTokens']:
        raise ProbeError('capture does not carry the frozen output ceiling')
    normalized = json.dumps(payload, separators=(',', ':')).encode()
    exact_size = len(request['body'].encode())
    if max(len(normalized), exact_size) > BROKER_MAX_BODY:
        raise ProbeError('capture exceeds broker request size')
    names = ('input', 'output', 'cacheWrite', 'cacheRead')
    endpoints = route['endpoint_costs']
    rates = model['cost']
    if endpoints and any(rates[name] != max(row[name] for row in endpoints.values()) for name in names):
        raise ProbeError('combined route rates disagree with the endpoint prices')
    price = Price(*(Decimal(str(rates[key])) for key in names))
    bound = (provider.prompt_bound or body_token_bound)(model['id'], normalized, payload) + 4 * margin
    # Estimates are descriptive. The serialized bytes and broker bound are
    # measured, while the tokenizer and realized cache/usage are route-dependent.
    estimate = math.ceil(exact_size / 4) + margin
    output_cost = price.output * min(pack['expected_output_tokens'], output)
    cached = int(estimate * Decimal(str(pack['cached_fraction'])))
    hold = price.reservation(bound, output)
    uncached_price = max(price.input, price.cache_write)
    return CallCost(exact_size, estimate, bound, hold,
                    (estimate * uncached_price + output_cost) / _MILLION,
                    ((estimate - cached) * uncached_price + cached * price.cache_read + output_cost) / _MILLION)


def _headroom(prices, cap, *, exposure=Decimal(0)):
    """Estimate consecutive cold settlements plus the peak serial admission hold."""
    peak = exposure
    running = exposure
    for cost in prices:
        peak = max(peak, running + cost.hold)
        running += cost.cold
    return peak <= cap and running <= cap, max(peak, running)


def tactical_dry_run(pack, configuration, texts, effort, cap):
    from harness.money import format_usd

    capture = _capture_pairs(pack, configuration, texts, effort, forecast=True)
    prices, exact = {}, {}
    scenarios_by_id = {s['scenario_id']: s for s in pack['scenarios']}
    for ident, pair in capture.items():
        expected_turns = _scenario_turns(pack, scenarios_by_id[ident])
        for arm, requests in pair.items():
            if len(requests) != expected_turns:
                raise ProbeError(f'{ident} {arm} forecast did not reach every scheduled turn')
            exact[ident, arm] = [tactical_call_cost(configuration, request, pack) for request in requests]
            prices[ident, arm] = [exact[ident, arm][0], *(
                tactical_call_cost(configuration, request, pack, margin=pack['followup_token_margin'])
                for request in requests[1:])]
    trials = tactical_trials(pack)
    seen = set()
    forecast_rows = []
    flat = []
    settled = Decimal(0)
    for trial in trials:
        key = _trial_key(trial)[:2]
        costs = prices[key]
        flat.extend(costs)
        settled += sum(cost.warm if key in seen else cost.cold for cost in costs)
        seen.add(key)
        forecast_rows.append(trial | dict(calls=[
            actual.report() | dict(body_sha256=_digest(request['body']), forecast=planned.report())
            for actual, planned, request in zip(exact[key], costs, capture[key[0]][key[1]], strict=True)]))
    fits, peak = _headroom(flat, cap)
    return dict(cap_usd=format_usd(cap), fits=fits, cold_peak_exposure_usd=format_usd(peak),
                expected_settled_usd=format_usd(settled), cold_settled_usd=format_usd(sum(c.cold for c in flat)),
                worst_single_hold_usd=format_usd(max(c.hold for c in flat)),
                calls=len(flat), trials=forecast_rows), prices, capture


def _capture_pairs(pack, configuration, texts, effort, *, forecast=False):
    pairs = {}
    for s in pack['scenarios']:
        ident = s['scenario_id']
        pair = {arm: _tactical_probe_turn(s, dict(scenario_id=ident, arm=arm, repeat=0), pack, configuration,
                                         texts, effort, forecast=forecast)['requests'] for arm in TACTICAL_ARMS}
        verify_arm_delta(*(pair[arm][0]['body'] for arm in TACTICAL_ARMS), texts, s['profile'])
        pairs[ident] = pair
    return pairs


def _append_record(handle, value):
    if handle is not None:
        handle.write(_wire_json(value) + '\n')
        handle.flush()
        os.fsync(handle.fileno())


class BrokerRunner:
    """One serial, capability-scoped reporter with ledger-confirmed settlement."""

    def __init__(self, url, ledger, route, pack, cap, journal=None):
        from tools.spend_broker import validate_broker_url

        self.host, self.port, self.path = validate_broker_url(url)
        self.ledger, self.route, self.pack, self.cap = ledger, route, pack, cap
        self.journal = journal
        self.ids = {}
        self.stopped = None
        self.remaining = ()
        self.initial = self.ledger.status()
        if (self.initial['holds'] or self.initial['revoked'] or self.initial['expired']
                or Decimal(self.initial['limit_usd']) > cap or Decimal(self.initial['finish_reserve_usd']) != 0):
            raise ProbeError('require a fresh, active dedicated ledger within the cap with zero finish reserve')
        self._verify_binding()

    def _verify_binding(self):
        from tools.spend_broker import STATUS_PATH

        connection = HTTPConnection(self.host, self.port, timeout=5)
        try:
            connection.request('GET', self.path + STATUS_PATH)
            response = connection.getresponse()
            response.read()
            headers = {key.lower(): value for key, value in response.getheaders()}
        finally:
            connection.close()
        models = {item.strip() for item in headers.get('x-enactive-model-ids', '').split(',') if item.strip()}
        if (response.status != 204 or headers.get('x-enactive-envelope-id') != self.initial['id']
                or headers.get('x-enactive-route-lane') != 'player'
                or self.route['model']['id'] not in models):
            raise ProbeError('broker capability does not match the dedicated ledger, player lane and frozen route')

    def _ledger(self):
        status = self.ledger.status(timeout=2)
        rows = {}
        for row in status['holds']:
            request_id = row['request_id']
            if (request_id not in self.ids or request_id in rows or row['lane'] != 'player'
                    or Decimal(row['hold_usd']) != self.ids[request_id]):
                raise ProbeError('broker hold does not reconcile with the dedicated request journal')
            rows[request_id] = row
        if any(row['state'] == 'missing_usage' for row in rows.values()):
            raise ProbeError('missing_usage')
        return status, rows

    def __call__(self, trial, request):
        if self.stopped:
            return None
        try:
            return self._dispatch(trial, request)
        except (ProbeError, OSError, HTTPException) as error:
            self.stopped = str(error)
            _append_record(self.journal, dict(type='stop', reason=self.stopped))
            return None

    def _dispatch(self, trial, request):
        from harness.curator.proxy import MAX_RESPONSE, response_events, token_usage, usage_events
        from harness.money import format_usd
        from tools.spend_broker import ACTOR_HEADER, REQUEST_HEADER

        status, rows = self._ledger()
        cost = tactical_call_cost(self.route, request, self.pack)
        exposure = Decimal(status['tracked_spend']) + Decimal(status['active_holds'])
        if exposure + cost.hold > self.cap:
            raise ProbeError('next broker hold would exceed cap')
        fits, _ = _headroom([cost, *self.remaining], self.cap, exposure=exposure)
        if not fits:
            raise ProbeError('remaining cold schedule would exceed cap')
        if len(rows) != len(self.ids) or any(row['state'] != 'settled' for row in rows.values()):
            raise ProbeError('previous broker request has unresolved exposure')
        request_id = 'tactical-' + uuid4().hex
        headers = {key: value for key, value in request['headers'].items()
                   if key.lower() not in (REQUEST_HEADER.lower(), ACTOR_HEADER.lower(), 'authorization', 'x-api-key')}
        headers.update({REQUEST_HEADER: request_id, ACTOR_HEADER: 'actor-1'})
        self.ids[request_id] = cost.hold
        _append_record(self.journal, dict(type='dispatch', **trial, turn=request['turn'], request_id=request_id,
                                         body_sha256=_digest(request['body']), hold_usd=format_usd(cost.hold)))
        connection = HTTPConnection(self.host, self.port, timeout=self.route['request_timeout_seconds'])
        try:
            connection.request('POST', self.path + request['path'], request['body'].encode(), headers)
            response = connection.getresponse()
            body = response.read(MAX_RESPONSE + 1)
            answer = dict(status=response.status, body=body.decode(), headers=dict(response.getheaders()))
        finally:
            connection.close()
        if len(body) > MAX_RESPONSE:
            raise ProbeError('broker response exceeded the accounting buffer')
        _append_record(self.journal, dict(type='response', request_id=request_id, response=answer))
        row = None
        # The broker can close its stream just before it commits settlement.
        deadline = time.monotonic() + 2
        while row is None or row['state'] in ('held', 'dispatched'):
            status, rows = self._ledger()
            row = rows.get(request_id)
            if row is not None and row['state'] not in ('held', 'dispatched'):
                break
            if time.monotonic() >= deadline or (answer['status'] != 200 and row is None):
                raise ProbeError('broker request did not settle')
            time.sleep(.025)
        if row['state'] != 'settled' or answer['status'] != 200:
            raise ProbeError('broker request failed before measured settlement')
        if Decimal(status['tracked_spend']) > self.cap:
            raise ProbeError('authoritative settled spend exceeds cap')
        if Decimal(row['settled_usd']) > cost.hold:
            raise ProbeError('authoritative charge exceeds its hold')
        endpoint = next((event.get('provider') for event in response_events(body)
                         if isinstance(event, dict) and isinstance(event.get('provider'), str)), None)
        _append_record(self.journal, dict(type='settlement', request_id=request_id, settled_usd=row['settled_usd'],
                                         endpoint=endpoint, usage=token_usage(usage_events(body))))
        return answer

    def accounting(self, delta=None):
        from harness.money import format_usd
        status = self.ledger.status(timeout=2)
        settled = Decimal(status['tracked_spend'])
        held = Decimal(status['active_holds'])
        observed = {row['request_id'] for row in status['holds']}
        held += sum(hold for request_id, hold in self.ids.items() if request_id not in observed)
        held += sum(Decimal(row['hold_usd']) for row in status['holds'] if row['state'] == 'missing_usage')
        try:
            _, rows = self._ledger()
            matched = len(self.ids) == len(rows) and all(row['state'] == 'settled' for row in rows.values())
        except ProbeError:
            matched = False
        return dict(cap_usd=format_usd(self.cap), settled_usd=format_usd(settled), unresolved_usd=format_usd(held),
                    requests=len(self.ids), ledger_reconciled=matched, reconciled=matched and delta is not None
                    and abs(delta - settled) <= Decimal('.01'))

def _freeze_metadata(pack_path, route_path, configuration, texts, effort):
    from harness.jsonio import file_sha256

    return dict(schema=TACTICAL_SCHEMA, scenarios_sha256=file_sha256(pack_path),
                route_sha256=file_sha256(route_path), scorer_sha256=file_sha256(Path(__file__)),
                adapter_sha256=file_sha256(_CAPTURE),
                host_sha256={path: file_sha256(_CAPTURE.parent / path)
                             for path in ('host.mjs', 'working-state.mjs', 'knowledge.mjs', 'package-lock.json')},
                mcp_sha256={path: file_sha256(ROOT / 'harness' / path)
                            for path in ('player_mcp.py', 'player_tools.py', 'computer/protocol.py')},
                pricing_sha256={path: file_sha256(ROOT / path) for path in
                                ('tools/spend_broker.py', 'tools/spend_authorization.py',
                                 'harness/curator/proxy.py', 'tools/curator_host/providers.py')},
                texts={arm: {key: _digest(text) for key, text in contents.items()} for arm, contents in texts.items()},
                max_tokens=configuration['model']['maxTokens'], effort=effort)


def _run_directory(path):
    directory = path.resolve()
    if not directory.is_relative_to(ROOT / '.runtime/evaluations'):
        raise ProbeError('--out must name a fresh directory under this worktree’s .runtime/evaluations')
    directory.mkdir(parents=True, exist_ok=False)
    return directory


def _write_json(path, data):
    with path.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + '\n')


def _tactical_live_run(args, pack, route, texts, frozen, forecast, prices, capture):
    from tools.spend_authorization import Ledger

    if not forecast['fits'] or _json_file(args.admission) != dict(freeze=frozen, forecast=forecast):
        raise ProbeError('the exact frozen schedule must pass and match tactical-dry-run before admission')
    url = args.broker_url or os.environ.get('ENACTIVE_TACTICAL_BROKER_URL')
    if url is None:
        raise ProbeError('a scoped broker URL is required')
    directory = _run_directory(args.out)
    _write_json(directory / 'admission.json', dict(freeze=frozen, forecast=forecast))
    trials = tactical_trials(pack)
    schedule = [(trial, prices[_trial_key(trial)[:2]]) for trial in trials]
    scenarios = {s['scenario_id']: s for s in pack['scenarios']}
    results = []
    with (directory / 'broker.jsonl').open('x', encoding='utf-8') as journal:
        runner = BrokerRunner(url, Ledger(args.ledger), route, pack, args.cap_usd, journal)
        for index, (trial, costs) in enumerate(schedule):
            future = [cost for _, tail in schedule[index + 1:] for cost in tail]
            ident, arm, _ = _trial_key(trial)

            def run(trial, request):
                turn = request['turn']
                if turn == 0 and request['body'] != capture[ident][arm][0]['body']:
                    raise ProbeError('trial opening differs from the frozen request')
                runner.remaining = [*costs[turn + 1:], *future]
                return runner(trial, request)

            try:
                result = _tactical_probe_turn(scenarios[ident], trial, pack, route, texts, args.effort, run)
            except (ProbeError, OSError) as error:
                runner.stopped = str(error)
                _append_record(journal, dict(type='stop', reason=str(error)))
                break
            results.append(result)
            if runner.stopped or not result['complete']:
                break
        spend = runner.accounting()
    run_result = dict(freeze=frozen, trials=results, spend=spend, stopped=runner.stopped)
    _write_json(directory / 'results.json', run_result)
    return tactical_verdicts(pack, results, spend, cap_stopped=bool(runner.stopped))


def _reconcile_frozen_result(args, pack, frozen):
    from harness.money import parse_usd
    from tools.spend_authorization import Ledger

    result = _json_file(args.result)
    if result['freeze'] != frozen:
        raise ProbeError('run result does not match the frozen package')
    spend = dict(result['spend'], reconciled=False)
    if args.usage_delta_usd is not None:
        if args.ledger is None:
            raise ProbeError('external usage reconciliation requires the dedicated ledger')
        delta = parse_usd(args.usage_delta_usd)
        status = Ledger(args.ledger).status()
        with args.result.with_name('broker.jsonl').open(encoding='utf-8') as stream:
            journal = [json.loads(line) for line in stream]
        dispatches = {row['request_id']: row['hold_usd'] for row in journal if row['type'] == 'dispatch'}
        charges = {row['request_id']: row['settled_usd'] for row in journal if row['type'] == 'settlement'}
        matched = (not result['stopped'] and status['revoked'] is True
                   and spend.get('requests') == len(dispatches) == len(charges) == len(status['holds'])
                   and all(row['state'] == 'settled' and row['lane'] == 'player'
                           and dispatches.get(row['request_id']) == row['hold_usd']
                           and charges.get(row['request_id']) == row['settled_usd'] for row in status['holds'])
                   and status['tracked_spend'] == spend['settled_usd'] and status['active_holds'] == '0')
        exact = matched and delta == Decimal(status['tracked_spend'])
        provisional = matched and abs(delta - Decimal(status['tracked_spend'])) <= Decimal('.01')
        spend.update(reconciled=provisional, exact_reconciled=exact, provisional_reconciled=provisional,
                     external_usage_delta_usd=args.usage_delta_usd, ledger_reconciled=matched,
                     ledger_revoked=status['revoked'])
    return tactical_verdicts(pack, result['trials'], spend, cap_stopped=bool(result['stopped']))


def _tactical_main(argv):
    parser = argparse.ArgumentParser(description='Text-only paired tactical action probe')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('tactical-schema', help='print the scenario pack JSON Schema')
    build = sub.add_parser('tactical-build-fixtures', help='validate and freeze a neutral scenario pack and arm texts')
    capture = sub.add_parser('tactical-capture', help='capture matched opening requests without network inference')
    dry = sub.add_parser('tactical-dry-run', help='capture the full forecast and check serial broker headroom')
    run = sub.add_parser('tactical-run', help='run a frozen schedule through a dedicated capability and ledger')
    score = sub.add_parser('tactical-score', help='score a recorded run or replay offline response scripts')
    for command in (build, capture, dry, run, score):
        command.add_argument('--scenarios', type=Path, required=True)
        command.add_argument('--route', type=Path, required=True)
        command.add_argument('--effort', default='off')
        command.add_argument('--max-tokens', type=int, required=True, help='explicit completion ceiling within the route limit')
    for command in (dry, run):
        command.add_argument('--cap-usd', type=_cap, default=_LIMIT)
    for command in (run, build):
        command.add_argument('--out', type=Path, required=True)
    run.add_argument('--admission', type=Path, required=True, help='passing JSON output of tactical-dry-run')
    run.add_argument('--broker-url', help='loopback capability, or set ENACTIVE_TACTICAL_BROKER_URL')
    run.add_argument('--ledger', type=Path, required=True)
    replay = score.add_mutually_exclusive_group(required=True)
    replay.add_argument('--responses', type=Path, help='offline fixture rows keyed by scenario_id, arm, repeat and turn')
    replay.add_argument('--result', type=Path, help='results.json from tactical-run')
    score.add_argument('--ledger', type=Path)
    score.add_argument('--usage-delta-usd')
    args = parser.parse_args(argv)
    try:
        if args.command == 'tactical-schema':
            out = TACTICAL_SCENARIO_SCHEMA
        else:
            pack = validate_scenarios(_json_file(args.scenarios))
            route = _json_file(args.route)
            if not 0 < args.max_tokens <= route['model']['maxTokens']:
                raise ProbeError('max-tokens must be positive and within the frozen route limit')
            route['model']['maxTokens'] = args.max_tokens
            texts = _read_prompt_sources()
            frozen = _freeze_metadata(args.scenarios, args.route, route, texts, args.effort)
            if args.command == 'tactical-capture':
                out = dict(freeze=frozen, captures=_capture_pairs(pack, route, texts, args.effort))
            elif args.command == 'tactical-build-fixtures':
                _capture_pairs(pack, route, texts, args.effort)
                directory = _run_directory(args.out)
                (directory / 'scenarios.json').write_bytes(args.scenarios.read_bytes())
                _write_json(directory / 'schema.json', TACTICAL_SCENARIO_SCHEMA)
                _write_json(directory / 'arms.json', texts)
                _write_json(directory / 'freeze.json', frozen)
                out = dict(freeze=frozen, directory=str(directory))
            elif args.command in ('tactical-run', 'tactical-dry-run'):
                forecast, prices, captured = tactical_dry_run(pack, route, texts, args.effort, args.cap_usd)
                out = (dict(freeze=frozen, forecast=forecast) if args.command == 'tactical-dry-run' else
                       _tactical_live_run(args, pack, route, texts, frozen, forecast, prices, captured))
            elif args.result:
                out = _reconcile_frozen_result(args, pack, frozen)
            else:
                out = _replay_tactical(args.responses, pack, route, texts, args.effort)
    except (ProbeError, OSError, ValueError, TypeError, KeyError, InvalidOperation) as error:
        parser.exit(1, f'tactical action probe: {error}\n')
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


def _replay_tactical(path, pack, route, texts, effort):
    from jsonschema import Draft202012Validator

    scripts = {}
    for row in _json_file(path):
        key = (*_trial_key(row), row['turn'])
        if key in scripts or not Draft202012Validator(_SCRIPT).is_valid(row['response']):
            raise ProbeError(f'duplicate or invalid scripted response: {key}')
        scripts[key] = row['response']

    def reply(trial, request):
        key = (*_trial_key(trial), request['turn'])
        script = scripts.pop(key, None)
        if script is None:
            return None
        return _script_reply(script, request['turn'], route['model']['id'])

    _capture_pairs(pack, route, texts, effort)
    scenarios = {s['scenario_id']: s for s in pack['scenarios']}
    results = [_tactical_probe_turn(scenarios[trial['scenario_id']], trial, pack, route, texts, effort, reply)
               for trial in tactical_trials(pack)]
    if scripts:
        raise ProbeError('offline response file contains unscheduled or unused turns')
    spend = dict(cap_usd='2', settled_usd='0', unresolved_usd='0', reconciled=False)
    return tactical_verdicts(pack, results, spend) | dict(offline_replay=True)

def main(argv: list[str] | None = None) -> int:
    args_list = sys.argv[1:] if argv is None else argv
    if args_list and args_list[0] == '_tactical-stdio':
        _tactical_stdio(int(args_list[1]))
        return 0
    if args_list and args_list[0].startswith('tactical-'):
        if __package__ in (None, ''):
            sys.path.insert(0, str(ROOT))
        return _tactical_main(args_list)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    plan = sub.add_parser('dry-run', help='validate windows and print the preregistered trial plan')
    score = sub.add_parser('score', help='score recorded fixture responses')
    for command in (plan, score):
        command.add_argument('--windows', type=Path, required=True)
        command.add_argument('--allow-development', action='store_true', help='calibration only, never evidence')
        command.add_argument('--preregistration', type=Path, help='frozen JSON settings for the held-out run')
    score.add_argument('--responses', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        try:
            windows = json.loads(args.windows.read_text())
            frozen = json.loads(args.preregistration.read_text()) if args.preregistration else None
        except (OSError, json.JSONDecodeError) as error:
            raise ProbeError(f'unreadable JSON input: {error}') from error
        if args.preregistration and frozen is None:
            raise ProbeError('expected complete frozen preregistration settings')
        held_out = not args.allow_development
        if args.command == 'dry-run':
            validate_windows(windows, held_out=held_out)
            for window in windows:
                _payloads(window)
            settings = _settings(frozen)
            out: Any = dict(schema=SCHEMA, preregistration=settings, calibration_status=_calibration_status(frozen, held_out),
                            lineages=lineage_count(windows), trials=plan_trials(windows, settings))
        else:
            try:
                raw_responses = json.loads(args.responses.read_text())
            except (OSError, json.JSONDecodeError) as error:
                raise ProbeError(f'unreadable responses JSON: {error}') from error
            runner = FixtureRunner(raw_responses)
            out = run_probe(windows, runner, frozen, held_out=held_out)
    except ProbeError as error:
        print(f'strategic planning probe: {error}', file=sys.stderr)
        return 1
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
