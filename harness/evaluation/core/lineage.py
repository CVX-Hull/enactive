"""Lineage across chained admissions of one survivor (docs/contracts/evaluation-record.md).

A lineage is an ordered list of runs. For each boundary the core reports whether the
survivor is the same (from the binding's legible identity, else `unknown`) and the
game-time gap between the last reading of one admission and the first of the next; a
negative gap means the world was rewound. The result is written to each admission's
record as `continuity` events (on the later admission) and the `lineage.continuity` metric.

Lineage-wide metrics are written to every admission's record as well:
- `lineage.elapsed`: game time from admission 1's first reading to the lineage's last reading;
  a rewind lowers it. Also decisions, overall game seconds per decision and long activities.
- `lineage.day_check`: the first step at or after one binding-defined game day with legible
  needs; it passes when no death was read before it and the binding reports no severe need.
- `lineage.knowledge_carry`: adjacent admissions whose opening and preceding closing
  delivered knowledge versions match.
- `lineage.publication_carry`: confirmed export bytes compared with a linked successor's frozen opening.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

from .binding import Binding
from .derive import UNIT_SECONDS
from .records import (EvaluationError, EventRow, MetricRow, RecordWriter, loads, open_readonly, read_metadata, read_run_facts)

METRIC = 'lineage.continuity'
ELAPSED_METRIC = 'lineage.elapsed'
DAY_METRIC = 'lineage.day_check'
KNOWLEDGE_METRIC = 'lineage.knowledge_carry'
PUBLICATION_METRIC = 'lineage.publication_carry'


@dataclass(frozen=True)
class Admission:
    run: str
    first_seq: int | None
    first_game_seconds: int | None
    last_game_seconds: int | None
    first_identity: str | None
    last_identity: str | None


def summarise(record: Path) -> Admission:
    """First and last guarded game time and legible identity of one evaluation record."""
    connection = open_readonly(record)
    try:
        metadata = read_metadata(connection)
        unit = UNIT_SECONDS.get(metadata.get('game_time_unit', ''))
        if unit is None:
            raise EvaluationError(f'{record}: unsupported game time unit {metadata.get("game_time_unit")!r}')
        rows = connection.execute('SELECT s.seq,s.game_time,r.value FROM steps s LEFT JOIN readings r '
            "ON r.seq=s.seq AND r.reader='core.frame' ORDER BY s.seq").fetchall()
    finally:
        connection.close()
    times = [(seq, t * unit) for seq, t, _ in rows if t is not None]
    identities = [v for _, _, raw in rows if raw is not None for v in [loads(raw).get('identity')] if v is not None]
    return Admission(str(metadata.get('run')), rows[0][0] if rows else None, times[0][1] if times else None,
        times[-1][1] if times else None, identities[0] if identities else None, identities[-1] if identities else None)


def boundaries(admissions: Sequence[Admission]) -> list[dict]:
    """One entry per boundary between consecutive admissions."""
    result = []
    for index in range(1, len(admissions)):
        before, after = admissions[index - 1], admissions[index]
        gap = None if before.last_game_seconds is None or after.first_game_seconds is None \
            else after.first_game_seconds - before.last_game_seconds
        same: bool | str = 'unknown' if before.last_identity is None or after.first_identity is None \
            else before.last_identity == after.first_identity
        result.append(dict(boundary=index, previous_run=before.run, run=after.run, same_identity=same,
            gap_seconds=gap, rewound=None if gap is None else gap < 0))
    return result


def metric(items: Sequence[dict]) -> MetricRow:
    continuous = sum(1 for b in items if b['same_identity'] is True and b['gap_seconds'] is not None and b['gap_seconds'] >= 0)
    unknown = any(b['same_identity'] == 'unknown' for b in items)
    return MetricRow(METRIC, 1, list(items), continuous, len(items), 'unknown_identity' if unknown else None)


@dataclass(frozen=True)
class Timeline:
    """What the lineage-wide metrics need from one admission's record."""
    record: Path
    run: str
    unit: int
    decisions: int
    long_seconds: float
    points: tuple[tuple[int, int, str], ...]      # (seq, game seconds, mode) for steps with a game time
    deaths: tuple[int, ...]                       # seq of each death event
    episodes: tuple[int, ...]                     # seq of each new episode (restarted clock or other survivor)
    opening_knowledge_version: str | None
    closing_knowledge_version: str | None


def timeline(record: Path) -> Timeline:
    connection = open_readonly(record)
    try:
        metadata = read_metadata(connection)
        unit = UNIT_SECONDS.get(metadata.get('game_time_unit', ''))
        if unit is None:
            raise EvaluationError(f'{record}: unsupported game time unit {metadata.get("game_time_unit")!r}')
        points = tuple((seq, t * unit, mode) for seq, t, mode in connection.execute(
            'SELECT seq,game_time,mode FROM steps WHERE game_time IS NOT NULL ORDER BY seq'))
        decisions = connection.execute('SELECT COALESCE(MAX(decision), 0) FROM steps').fetchone()[0]
        long_row = connection.execute("SELECT value FROM metrics WHERE name='pace.long_activities' AND key=''").fetchone()
        long_value = loads(long_row[0]) if long_row else None
        events = list(connection.execute(
            "SELECT kind,seq_start FROM events WHERE kind IN ('death','episode') ORDER BY seq_start"))
        deaths = tuple(seq for kind, seq in events if kind == 'death')
        episodes = tuple(seq for kind, seq in events if kind == 'episode')
        run = read_run_facts(connection)
    finally:
        connection.close()
    long_seconds = float(long_value.get('total_game_seconds') or 0) if isinstance(long_value, dict) else 0.0
    return Timeline(record, str(metadata.get('run')), unit, int(decisions), long_seconds, points, deaths,
        episodes, run.get('opening_knowledge_version'), run.get('closing_knowledge_version'))


def _flat(timelines: Sequence[Timeline]) -> list[tuple[int, int, int, str]]:
    """(admission index, seq, game seconds, mode) for every step with a game time, in lineage order."""
    return [(index, seq, seconds, mode) for index, line in enumerate(timelines) for seq, seconds, mode in line.points]


def _start(timelines: Sequence[Timeline]) -> int | None:
    """Admission 1's first in-play clock: the lineage's zero (#382)."""
    return next((seconds for _, _, seconds, mode in _flat(timelines) if mode == 'in_play'), None)


def _episode_changes(timelines: Sequence[Timeline]) -> list[dict]:
    return [dict(run=line.run, seq=seq) for line in timelines for seq in line.episodes]


def elapsed_metric(timelines: Sequence[Timeline]) -> MetricRow:
    first = _start(timelines)
    last = next((t.points[-1][1] for t in reversed(timelines) if t.points), None)
    decisions = sum(t.decisions for t in timelines)
    long_seconds = sum(t.long_seconds for t in timelines)
    if first is None or last is None:
        return MetricRow(ELAPSED_METRIC, 1, None, decisions, None, 'no_game_time')
    seconds = last - first
    value = dict(game_seconds=seconds, game_hours=round(seconds / 3600, 3), decisions=decisions,
        game_seconds_per_decision=round(seconds / decisions, 2) if decisions and seconds > 0 else None,
        long_activity_hours=round(long_seconds / 3600, 3),
        long_activity_share=round(long_seconds / seconds, 3) if seconds > 0 else None,
        admissions=len(timelines), episode_changes=_episode_changes(timelines))
    return MetricRow(ELAPSED_METRIC, 1, value, decisions, seconds, None)


def _step_values(record: Path, seq: int) -> dict[str, object]:
    connection = open_readonly(record)
    try:
        return {reader: loads(value) for reader, value in connection.execute(
            'SELECT reader,value FROM readings WHERE seq=? AND value IS NOT NULL', (seq,))}
    finally:
        connection.close()


def day_check_metric(timelines: Sequence[Timeline], binding: Binding) -> MetricRow:
    """Alive at one game day after admission 1's first in-play clock, with no severe need (binding's rule).

    The crossing is the first step after the lineage's LAST reading below one day, so a reload that
    rewinds below the day undoes an earlier crossing. The needs are read at the first legible in-play
    step from the crossing on, in that admission or a later one; `lag_hours` reports how far past the
    day that step is. Deaths are compared in lineage order: one at or before the crossing fails the
    check (#382's "death before 24 elapsed hours"); one after the crossing but before the scored step
    leaves it unscored (`died_in_lag`). New episodes (another world or survivor inside an admission)
    are listed; #382 classifies those as continuity failures first. If admission 1 never reaches play,
    the first in-play clock of a later admission is the zero.
    """
    first = _start(timelines)
    if first is None:
        return MetricRow(DAY_METRIC, 1, None, 0, 1, 'no_game_time')
    flat = _flat(timelines)
    below = [i for i, (_, _, seconds, _) in enumerate(flat) if seconds - first < binding.game_day_seconds]
    after = below[-1] + 1 if below else 0
    if after >= len(flat):
        return MetricRow(DAY_METRIC, 1, None, 0, 1, 'not_reached')
    index, crossing, _, _ = flat[after]
    base = dict(run=timelines[index].run, crossing_seq=crossing, episode_changes=_episode_changes(timelines))
    # Deaths in lineage order (admission, seq): a death read in an admission a reload later rewound still counts.
    deaths = [(i, d) for i, t in enumerate(timelines) for d in t.deaths]
    if any(death <= (index, crossing) for death in deaths):
        return MetricRow(DAY_METRIC, 1, dict(base, died_before=True, severe=None, passed=False), 0, 1, None)
    for line_index, seq, seconds, mode in flat[after:]:
        if mode != 'in_play':
            continue
        severe = binding.severe_needs(_step_values(timelines[line_index].record, seq))
        if severe is None:
            continue
        hours = (seconds - first) / 3600
        value = dict(base, scored_run=timelines[line_index].run, seq=seq, elapsed_hours=round(hours, 3),
            lag_hours=round(hours - binding.game_day_seconds / 3600, 3), died_before=False)
        # Alive at the day, then a death before the needs could be read: the day check cannot be scored.
        if any((index, crossing) < death <= (line_index, seq) for death in deaths):
            return MetricRow(DAY_METRIC, 1, dict(value, died_in_lag=True, severe=None, passed=None), 0, 1, 'died_in_lag')
        value.update(died_in_lag=False, severe=list(severe), passed=not severe)
        return MetricRow(DAY_METRIC, 1, value, int(value['passed']), 1, None)
    return MetricRow(DAY_METRIC, 1, dict(base, passed=None, severe=None), 0, 1, 'needs_not_legible')


def knowledge_carry_metric(timelines: Sequence[Timeline]) -> MetricRow:
    items = []
    for before, after in zip(timelines, timelines[1:]):
        closing, opening = before.closing_knowledge_version, after.opening_knowledge_version
        matches = closing == opening if closing is not None and opening is not None else None
        items.append(dict(previous_run=before.run, run=after.run, closing_knowledge_version=closing,
            opening_knowledge_version=opening, matches=matches))
    return _comparison_metric(KNOWLEDGE_METRIC, items, 'no_delivered_knowledge')


def publication_carry_metric(runs: Sequence[tuple[Path, dict]], timelines: Sequence[Timeline]) -> MetricRow:
    from .sources import publication_comparison

    items = [dict(previous_run=timelines[i].run, run=timelines[i + 1].run,
                  **publication_comparison(a, first, b, second))
             for i, ((a, first), (b, second)) in enumerate(zip(runs, runs[1:]))]
    return _comparison_metric(PUBLICATION_METRIC, items, 'unverified_boundary')


def _comparison_metric(name: str, items: list[dict], incomplete: str) -> MetricRow:
    compared = sum(item['matches'] is not None for item in items)
    matched = sum(item['matches'] is True for item in items)
    missing = 'single_admission' if not items else incomplete if compared < len(items) else None
    return MetricRow(name, 1, dict(boundaries=items, matched=matched), matched, compared, missing)


def apply(records: Sequence[Path], items: Sequence[dict], extra: Sequence[MetricRow] = ()) -> None:
    """Write the continuity events and the lineage metrics into each record of the lineage."""
    for index, record in enumerate(records):
        with RecordWriter.open(record) as writer:
            first = writer.connection.execute('SELECT MIN(seq) FROM steps').fetchone()[0]
            events = []
            if index > 0 and first is not None:
                events.append(EventRow(first, first, 'continuity', 'derived', None, dict(items[index - 1])))
            with writer.transaction():
                writer.replace_continuity(events)
                writer.upsert_metrics([metric(items), *extra])


def stitch(run_dirs: Sequence[Path], binding: Binding, root: Path, *, memory_stores: Mapping[str, Path] | None = None,
           replace: bool = False, manifest_reader=None) -> dict:
    """Evaluate each run (an existing record is reused unless `replace`), then write the lineage."""
    from .pipeline import evaluate
    from .records import record_path
    from .sources import MANIFEST_SCHEMA, read_manifest
    if len(run_dirs) < 1:
        raise EvaluationError('A lineage needs at least one run')
    paths, runs = [], []
    for run_dir in run_dirs:
        manifest = (manifest_reader or read_manifest)(Path(run_dir))
        runs.append((Path(run_dir), manifest))
        session = manifest['session']
        existing = record_path(root, session, binding.binding_id, binding.binding_version)
        if existing.exists() and not replace:
            paths.append(existing)
        else:
            paths.append(evaluate(Path(run_dir), binding, root, memory_store=(memory_stores or {}).get(str(run_dir)),
                replace=replace))
    items = boundaries([summarise(path) for path in paths])
    timelines = [timeline(path) for path in paths]
    extra = [elapsed_metric(timelines), day_check_metric(timelines, binding), knowledge_carry_metric(timelines)]
    if all(manifest['schema'] == MANIFEST_SCHEMA for _, manifest in runs):
        extra.append(publication_carry_metric(runs, timelines))
    apply(paths, items, extra)
    return dict(records=[str(p) for p in paths], boundaries=items, **{row.name: row.value for row in extra})
