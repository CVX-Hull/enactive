"""CDDA milestone ladder, version 1, and the incremental rules that fire its reader rungs."""
from __future__ import annotations

from typing import Sequence

from harness.evaluation.core.binding import FrameReading, Rung
from harness.evaluation.cdda.readers import YEAR_SECONDS

LADDER = (
    Rung('in_play', 'In play', 'reader'),
    Rung('armed', 'Armed', 'human'),
    Rung('water_obtained', 'Water obtained', 'human'),
    Rung('drank', 'Drank', 'reader'),
    Rung('food_obtained', 'Food obtained', 'human'),
    Rung('ate', 'Ate', 'reader'),
    Rung('shelter', 'Shelter', 'human'),
    Rung('clean_water', 'Clean or boiled water', 'human'),
    Rung('slept', 'Slept', 'reader'),
    Rung('survived_first_night', 'Survived first night', 'reader'),
    Rung('elapsed_24h', 'Day 2 (24 h elapsed)', 'reader'),
    Rung('elapsed_72h', 'Day 3 (72 h elapsed)', 'reader'),
    Rung('elapsed_168h', 'Day 7 (168 h elapsed)', 'reader'),
    Rung('resupplied', 'Resupplied', 'human'),
)
ELAPSED = {'elapsed_24h': 24 * 3600, 'elapsed_72h': 72 * 3600, 'elapsed_168h': 168 * 3600}
IMPROVEMENT = 0.04          # smallest label step that counts as a need improving
SLEEP_GAIN = 0.3            # weariness gain that counts as substantial
SLEEP_SECONDS = 3600        # game time the gain must span
NIGHT_END = 6 * 3600        # 06:00 of the day after the first in-play reading


def _vital(frame: FrameReading, name: str) -> float | None:
    for v in frame.vitals:
        if v.name == name and v.scope == 'whole':
            return v.value
    return None


def _elapsed(state: dict, clock: int) -> tuple[int, int] | None:
    """Advance the elapsed clock, allowing a year turn and rejecting isolated forward jumps."""
    start = state.setdefault('start', clock)
    last = state.get('elapsed', 0)
    delta = clock - start
    if delta < 0 and start >= 3 * YEAR_SECONDS // 4 and clock < YEAR_SECONDS // 4:
        delta += YEAR_SECONDS
    if not 0 <= delta <= last + 3 * 86400:
        return None
    state['elapsed'] = max(last, delta)
    return delta, start


def _rested(state: dict, delta: int, value: float) -> bool:
    # The original FIFO advances only when every preceding sample is old enough.
    # Only a new minimum of the discrete weariness ladder can improve its baseline.
    waiting = state.setdefault('weariness', [])
    best = state.get('rest_baseline', 1.0)
    while waiting and delta >= waiting[0][0]:
        _, before = waiting.pop(0)
        best = min(best, before)
    state['rest_baseline'] = best
    if value - best >= SLEEP_GAIN:
        return True
    state['rest_clock'] = max(delta, state.get('rest_clock', delta))
    if value < (waiting[-1][1] if waiting else best):
        waiting.append([state['rest_clock'] + SLEEP_SECONDS, value])
    return False


def advance_rungs(state: dict, frame: FrameReading) -> set[str]:
    if frame.mode != 'in_play':
        return set()
    newly = {'in_play'}
    for rung, need in (('drank', 'thirst'), ('ate', 'hunger')):
        value = _vital(frame, need)
        if value is not None:
            if value - state.get(need, value) >= IMPROVEMENT:
                newly.add(rung)
            state[need] = value
    elapsed = _elapsed(state, frame.game_time) if frame.game_time is not None else None
    if elapsed is not None:
        delta, start = elapsed
        newly.update(rung for rung, seconds in ELAPSED.items() if delta >= seconds)
        if delta >= 86400 - start % 86400 + NIGHT_END:
            newly.add('survived_first_night')
        value = _vital(frame, 'weariness')
        if value is not None and 'slept' not in state.get('reached', ()) and _rested(state, delta, value):
            newly.add('slept')
    reached = set(state.get('reached', ()))
    state['reached'] = sorted(reached | newly)
    return newly - reached


def rung_reached(rung: Rung, history: Sequence[FrameReading]) -> int | None:
    if rung.evidence == 'human':
        return None
    if rung not in LADDER:
        raise ValueError(f'unknown rung {rung.id!r}')
    state: dict = {}
    return next((i for i, frame in enumerate(history) if rung.id in advance_rungs(state, frame)), None)
