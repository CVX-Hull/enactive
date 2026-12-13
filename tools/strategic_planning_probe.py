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
from copy import deepcopy
import json
import math
from pathlib import Path
import random
import re
import subprocess
import sys
from typing import Any, Callable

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


def main(argv: list[str] | None = None) -> int:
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
