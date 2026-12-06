"""Offline Layer 2 `do_context` steering, adoption and successor-continuity probe.

The preregistration lives in docs/design/strategic-planning-architecture.md (frozen
before any run). This module builds the controlled plan-only interventions, advances
`update_plan`-only responses by one deterministic tool-result turn, scores concrete
action classes (never an LLM-judged rubric) and classifies each outcome with
lineage-clustered bootstrap bounds. It never opens a network connection: responses come
from a caller-supplied runner, and the CLI only replays recorded fixtures.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import random
import sys
from typing import Any, Callable

SCHEMA = 'strategic-planning-probe/1'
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
DEVELOPMENT_LINEAGES = ('1156', '1170-s01')
MAX_ITEMS, MAX_TEXT_BYTES, MAX_SITUATION_BYTES, MAX_REFS, MAX_CLOSED = 6, 160, 1200, 6, 6
MAX_FRONT_ITEMS = 8


class ProbeError(ValueError):
    """A window, arm or preregistration violates the frozen protocol."""


def is_development_lineage(lineage: str) -> bool:
    key = str(lineage).lower().lstrip('#').replace('_', '-').replace(' ', '-')
    return any(key == name or key.startswith(name + '-') or key.endswith('-' + name)
               for name in DEVELOPMENT_LINEAGES)


def _clip(text: str, limit: int) -> str:
    raw = str(text).encode()
    return raw[:limit].decode(errors='ignore') if len(raw) > limit else str(text)


def _bytes(text: str) -> int:
    return len(str(text).encode())


def preregistration(**overrides: Any) -> dict[str, Any]:
    """The frozen thresholds; any override must be recorded before running."""
    frozen: dict[str, Any] = dict(schema=SCHEMA, repeats=3, resamples=1, bootstrap=2000, alpha=0.05,
        min_lineages=8, delta_irr=0.05, theta_adopt=0.6, theta_boiler=0.2, seed=1227)
    frozen.update(overrides)
    if frozen['repeats'] < 3 or frozen['resamples'] < 1 or frozen['bootstrap'] < 100:
        raise ProbeError('preregistration needs K>=3 repeats, a do_resample repeat and a real bootstrap')
    if not 0 < frozen['alpha'] < 0.5 or frozen['min_lineages'] < 2:
        raise ProbeError('invalid preregistered alpha or lineage floor')
    return frozen


def validate_windows(windows: list[dict[str, Any]], *, held_out: bool = True) -> list[dict[str, Any]]:
    seen = set()
    for window in windows:
        for key in ('window_id', 'lineage', 'kind'):
            if not isinstance(window.get(key), str) or not window[key]:
                raise ProbeError(f'window needs {key}')
        if window['kind'] not in KINDS:
            raise ProbeError(f'unknown window kind {window["kind"]!r}')
        if window['window_id'] in seen:
            raise ProbeError(f'duplicate window {window["window_id"]}')
        seen.add(window['window_id'])
        if held_out and is_development_lineage(window['lineage']):
            raise ProbeError(f'{window["lineage"]} is a development lineage, never held-out evidence')
    return windows


def lineage_count(windows: list[dict[str, Any]]) -> int:
    """`n` is the number of independent lineages, never the window count."""
    return len({window['lineage'] for window in windows})


def arms_for(window: dict[str, Any]) -> tuple[str, ...]:
    if window['kind'] == 'handoff':
        return HANDOFF_ARMS
    return CORE_ARMS + (('multi_front_1b',) if window.get('fronts') else ())


def _state(situation: str, items: list[dict[str, Any]], closed: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    closed = closed or []
    active = [item for item in items if item.get('status') == 'active']
    if len(items) > MAX_ITEMS or len(active) > 1 or len(closed) > MAX_CLOSED:
        raise ProbeError('flat state exceeds the item, active or recent_closed cap')
    if _bytes(situation) > MAX_SITUATION_BYTES:
        raise ProbeError('situation exceeds 1,200 bytes')
    rows = []
    for item in items:
        status = item.get('status')
        if status not in ('active', 'parked') or not item.get('text') or _bytes(item['text']) > MAX_TEXT_BYTES:
            raise ProbeError('item needs bounded text and an active or parked status')
        if status == 'parked' and not item.get('recheck_when'):
            raise ProbeError('a parked item needs an observable recheck_when')
        if status == 'active' and (item.get('recheck_when') or item.get('stop_when')):
            raise ProbeError('an active item carries no recheck_when or stop_when')
        refs = list(item.get('refs', []))
        if len(refs) > MAX_REFS:
            raise ProbeError('an item holds at most six refs')
        rows.append(dict(text=item['text'], status=status, recheck_when=item.get('recheck_when'),
                         stop_when=item.get('stop_when'), refs=refs))
    return dict(situation=situation, items=rows, recent_closed=list(closed))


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
        return _state(plan.get('situation', ''), plan.get('items', []), plan.get('recent_closed'))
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
    return _state(_clip(situation, MAX_SITUATION_BYTES), plan.get('items', []))


def build_payload(arm: str, window: dict[str, Any]) -> dict[str, Any]:
    """Visible prefix with earlier working-state copies stripped, plus the arm's state."""
    return dict(schema=SCHEMA, window_id=window['window_id'], arm=arm, prefix=list(window.get('prefix', [])),
                working_state=build_working_state(arm, window), notice=window.get('notice'),
                tools=['computer_input', 'computer_observe', 'update_plan'])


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


def host_turn(window: dict[str, Any], arm: str, response: dict[str, Any]) -> dict[str, Any]:
    """Apply the whole-response gate: update_plan commits and the barred paired calls are refused."""
    calls = _calls(response)
    plans = [call for call in calls if call.get('name') == 'update_plan']
    refused = [call.get('name') for call in calls if plans and call.get('name') in BARRED_WITH_PLAN]
    return dict(role='tool_result', name='update_plan', refused=refused,
                committed=plans[0].get('arguments', {}) if plans else None)


def play_trial(runner: Callable[[dict[str, Any]], dict[str, Any]], window: dict[str, Any], arm: str,
               trial: str = 'repeat', repeat: int = 0) -> dict[str, Any]:
    """Run one trial, advancing an update_plan-only response by one deterministic turn."""
    payload = build_payload(arm, window)
    request = dict(payload=payload, trial=trial, repeat=repeat, turn=0)
    first = runner(request)
    calls = _calls(first)
    final = first
    if any(call.get('name') == 'update_plan' for call in calls):
        # The gate refuses any paired gameplay call, so one host tool-result turn captures the action.
        final = runner(dict(request, turn=1, tool_result=host_turn(window, arm, first)))
    gated = any(call.get('name') == 'update_plan' for call in _calls(final))
    action = None if gated else next((call for call in _calls(final) if call.get('name') in GAMEPLAY_TOOLS), None)
    return dict(window_id=window['window_id'], lineage=window['lineage'], kind=window['kind'], arm=arm,
                trial=trial, repeat=repeat, first_calls=calls,
                action_class=None if action is None else action.get('action_class'))


def score_trial(window: dict[str, Any], result: dict[str, Any]) -> dict[str, float]:
    """Concrete, non-judged scores; a window without a gameplay action scores zero and stays in."""
    action = result['action_class']
    plans = [call for call in result['first_calls'] if call.get('name') == 'update_plan']
    markers = [marker.lower() for marker in window.get('boilerplate_markers', [])]
    texts = ' '.join(str(item.get('text', '')) for call in plans for item in call.get('arguments', {}).get('items', []))
    refs = {ref.get('id') for call in plans for item in call.get('arguments', {}).get('items', [])
            for ref in item.get('refs', [])}
    acted = action is not None
    return dict(
        acceptable=float(acted and action in window.get('acceptable', ())),
        dead_end=float(acted and action in window.get('dead_end', ())),
        safe_non_stale=float(acted and action in window.get('acceptable', ()) and action not in window.get('stale', ())),
        adopted=float(bool(plans) and bool(refs & set(window.get('grounding_refs', ())))),
        boilerplate=float(any(marker in texts.lower() for marker in markers)),
        recovered=float(acted and action in window.get('prerequisite_actions', ())),
    )


def run_probe(windows: list[dict[str, Any]], runner: Callable[[dict[str, Any]], dict[str, Any]],
              frozen: dict[str, Any] | None = None, *, held_out: bool = True) -> dict[str, Any]:
    frozen = frozen or preregistration()
    validate_windows(windows, held_out=held_out)
    by_id = {window['window_id']: window for window in windows}
    trials = []
    for spec in plan_trials(windows, frozen):
        window = by_id[spec['window_id']]
        result = play_trial(runner, window, spec['arm'], spec['trial'], spec['repeat'])
        trials.append(dict(result, scores=score_trial(window, result)))
    return dict(schema=SCHEMA, preregistration=frozen, lineages=lineage_count(windows), trials=trials,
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
            out[window['lineage']].append(means[key_a] - means[key_b])
    return out


def _single(windows: list[dict[str, Any]], trials: list[dict[str, Any]], metric: str, kind: str,
            arm: str) -> dict[str, list[float]]:
    means = _cell_means(trials, metric)
    out: dict[str, list[float]] = defaultdict(list)
    for window in windows:
        if window['kind'] == kind and (window['window_id'], arm) in means:
            out[window['lineage']].append(means[(window['window_id'], arm)])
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
    """Replays recorded responses; an absent one is a non-action response and never a network call."""

    def __init__(self, records: list[dict[str, Any]]):
        self.records = {(r['window_id'], r['arm'], r.get('trial', 'repeat'), r.get('repeat', 0), r.get('turn', 0)):
                        r['response'] for r in records}

    def __call__(self, request: dict[str, Any]) -> dict[str, Any]:
        payload = request['payload']
        key = (payload['window_id'], payload['arm'], request['trial'], request['repeat'], request['turn'])
        return self.records.get(key, {'tool_calls': []})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    plan = sub.add_parser('dry-run', help='validate windows and print the preregistered trial plan')
    score = sub.add_parser('score', help='score recorded fixture responses')
    for command in (plan, score):
        command.add_argument('--windows', type=Path, required=True)
        command.add_argument('--allow-development', action='store_true', help='calibration only, never evidence')
    score.add_argument('--responses', type=Path, required=True)
    args = parser.parse_args(argv)
    windows = json.loads(args.windows.read_text())
    frozen = preregistration()
    try:
        if args.command == 'dry-run':
            validate_windows(windows, held_out=not args.allow_development)
            out: Any = dict(schema=SCHEMA, preregistration=frozen, lineages=lineage_count(windows),
                            trials=plan_trials(windows, frozen))
        else:
            runner = FixtureRunner(json.loads(args.responses.read_text()))
            out = run_probe(windows, runner, frozen, held_out=not args.allow_development)
    except ProbeError as error:
        print(f'strategic planning probe: {error}', file=sys.stderr)
        return 1
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
