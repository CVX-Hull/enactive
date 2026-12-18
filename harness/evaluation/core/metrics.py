"""Metric rows and the current run-ending classification."""
from __future__ import annotations

import math
from typing import Any, Sequence

from .host import HostFacts
from .records import MetricRow
from .sources import EndFacts

VERSION = 2
INSUFFICIENT = 5
LOST_REASONS = ('infrastructure', 'custody')
BUDGET_FAILURE_REASONS = ('spend-limit', 'spend-reserve-timeout')


def nearest_rank(values: Sequence[float], fraction: float) -> float | None:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(fraction * len(ordered)) - 1)] if ordered else None


def _row(name: str, value: Any, count: int | None, denominator: float | None, missing: str | None = None,
         key: str = '') -> MetricRow:
    return MetricRow(name, VERSION, value, count, denominator, missing, key)


def censor_reason(died: bool, stopped: bool, facts: HostFacts, end: EndFacts) -> str | None:
    """Why a run's survival observation ended. First match wins:

    1. `died`: a death event in the survival episode (or after it).
    2. `owner_pause`: the supervisor's `watch-terminal.json` records a `paused` outcome.
    3. `custody`: a `custody_stop` event (a settled partial delivery), or a supervisor terminal of
       `failed_post_actor` (a failure after an actor started; an unknown delivery never settles, so the
       terminal is its only record).
    4. `infrastructure` (or `budget` on spend stops): the last actor's host settled unsuccessfully, from
       the host trace; `spend-limit` and `spend-reserve-timeout` classify as `budget`,
       while provider errors, `cost-unreported` and other failed settlements classify as `infrastructure`.
    5. `player_stop`: the last player finish was `cannot_continue` or `task_complete`.
    6. `operator_stop`: the run's `finish-up-request.json` names the operator as its cause.
    7. `budget`: an orderly stop was requested (a `control-accepted` host event, or any other
       `finish-up-request.json` cause), or the last actor settled with a handoff that no successor continued (hosts exhausted).
    Otherwise None: the run is still live, or its end is not recorded."""
    if died:
        return 'died'
    if end.paused:
        return 'owner_pause'
    if stopped:
        return 'custody'
    actor = facts.actors[-1] if facts.actors else None
    settled = facts.settles.get(actor)
    last = settled.fields if settled else None
    if last is not None and last.get('ok') is False:
        if last.get('reason') in BUDGET_FAILURE_REASONS:
            return 'budget'
        return 'infrastructure'
    finish = next(
        (e.fields.get('disposition') for e in reversed(facts.finishes)
         if facts.actors and e.actor == facts.actors[-1]), None)
    if finish in ('cannot_continue', 'task_complete'):
        return 'player_stop'
    if end.ending_trigger == 'operator':
        return 'operator_stop'
    if facts.controls or end.ending_trigger:
        return 'budget'
    if last is not None and last.get('reason') == 'handoff':
        return 'budget'
    if finish:
        return 'player_stop'
    return None
