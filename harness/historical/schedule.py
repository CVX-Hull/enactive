"""Frozen status and poll coverage schedule for sealed curator runs."""
import json
import math
from pathlib import Path
from typing import Sequence

POLLS = 'polls.jsonl'
STATUS = 'status.json'
POLL_SCHEMA = 'curator-runner-poll/1'
STATUS_SCHEMA = 'curator-runner-status/2'
FLAT_POLL_SCHEMAS = {18: 'curator-runner-poll/2', 19: 'curator-runner-poll/3'}


def uses_flat_runner_records(archive) -> bool:
    return archive is not None and archive.combination.versions['host_telemetry'] in FLAT_POLL_SCHEMAS


def read_flat_poll(archive, row: dict) -> dict:
    if not uses_flat_runner_records(archive):
        raise ScheduleError('archive has no flat curator poll schema')
    telemetry = archive.combination.versions['host_telemetry']
    schema = FLAT_POLL_SCHEMAS[telemetry]
    if not isinstance(row, dict) or row.get('schema') != schema:
        raise ScheduleError(f'unsupported schema; expected {schema}')
    keys = ('schema', 'began_wall', 'ended_wall', 'outcome', 'covered_prefix')
    if telemetry == 19:
        keys += ('decision', 'coverage_delivery')
    # The historical joins use poll timing and coverage (plus telemetry-19 decision/delivery diagnostics).
    return {key: row[key] for key in keys if key in row}


SCHEDULE_SCHEMA = 'curator-coverage-schedule/1'


class ScheduleError(ValueError):
    """A coverage schedule, or the runner files it is written from, that cannot be replayed as they stand."""


def check_schedule(value: object, actors: Sequence[str]) -> list[dict]:
    """A schedule's changes, refused with the change named when a field is missing or of the wrong type, when a step
    is below one, when a time decreases, when a prefix moves backwards by its steps without a restore or names an
    actor not in `actors` (the run's actor directories in admission order). Nothing is repaired or reordered."""
    if not isinstance(value, dict) or value.get('schema') != SCHEDULE_SCHEMA:
        raise ScheduleError(f'unsupported coverage schedule schema; expected {SCHEDULE_SCHEMA}')
    changes = value.get('changes')
    if not isinstance(changes, list):
        raise ScheduleError('the schedule has no list of changes')
    before = None
    for number, change in enumerate(changes, 1):
        name = f'change {number}'
        if not isinstance(change, dict):
            raise ScheduleError(f'{name} is not an object')
        wall, end = change.get('wall'), change.get('end')
        if type(wall) not in (int, float) or not math.isfinite(wall):
            raise ScheduleError(f'{name}: wall is missing or not a number')
        if type(change.get('restore')) is not bool:
            raise ScheduleError(f'{name}: restore is missing or not true or false')
        if 'end' not in change or end is not None and not (isinstance(end, dict) and type(end.get('actor')) is str
                and type(end.get('step')) is int and type(end.get('operation')) is str):
            raise ScheduleError(f'{name}: end is missing or not null or an actor, a step and an operation')
        if end is not None and end['step'] < 1:
            raise ScheduleError(f'{name}: step {end["step"]} is below one')
        if end is not None and end['actor'] not in actors:
            raise ScheduleError(f'{name}: actor {end["actor"]} is not an actor of the run')
        position = (-1, 0) if end is None else (list(actors).index(end['actor']), end['step'])
        if before is not None and wall < before[0]:
            raise ScheduleError(f'{name}: its time is earlier than the change before it')
        if before is not None and position < before[1] and not change['restore']:
            raise ScheduleError(f'{name}: the covered prefix moves backwards without a restore')
        before = (wall, position)
    return changes


def schedule_from_runner(run: Path) -> dict:
    """The run's recorded covered prefix as a schedule: one change for each row of `curator-runner/polls.jsonl`, then
    the final `status.json`, whose prefix differs from the row before, timed by the poll's `ended_wall` and the
    status file's `updated_wall`. A change whose row shows a restore the row before did not show takes coverage away,
    so it is timed by the row before (by its own row when it is the first). A last line a killed runner left half
    written is not read. Reads only."""
    directory = run / 'curator-runner'
    data = (directory / POLLS).read_text()
    rows = []
    for number, line in enumerate(data[:data.rfind('\n') + 1].splitlines(), 1):
        try:
            rows.append((f'{POLLS} row {number}', json.loads(line), POLL_SCHEMA, 'ended_wall', 'coverage'))
        except ValueError:
            raise ScheduleError(f'{POLLS} row {number}: unreadable') from None
    try:
        rows.append((STATUS, json.loads((directory / STATUS).read_text()), STATUS_SCHEMA, 'updated_wall', None))
    except ValueError:
        raise ScheduleError(f'{STATUS}: unreadable') from None
    changes, before = [], None  # before: the previous row's time and restore
    for name, row, schema, time, holder in rows:
        if not isinstance(row, dict) or row.get('schema') != schema:
            raise ScheduleError(f'{name}: unsupported schema; expected {schema}')
        try:
            prefix = (row[holder] if holder else row)['covered_prefix']
            end, restore, wall = prefix['end'], prefix['restore'], row[time]
            change = dict(wall=wall, end=None if end is None else {key: end[key] for key in ('actor', 'step', 'operation')},
                          restore=restore is not None)
        except (KeyError, TypeError):
            raise ScheduleError(f'{name}: no {time} and covered prefix') from None
        if type(wall) not in (int, float) or not math.isfinite(wall):
            raise ScheduleError(f'{name}: {time} is not a number')
        if not changes or (change['end'], change['restore']) != (changes[-1]['end'], changes[-1]['restore']):
            if restore is not None and before is not None and restore != before[1]:
                change['wall'] = before[0]
            changes.append(change)
        before = (wall, restore)
    schedule = dict(schema=SCHEDULE_SCHEMA, changes=changes)
    check_schedule(schedule, [p.name for p in sorted((run / 'actors').iterdir()) if p.is_dir() and not p.is_symlink()])
    return schedule
