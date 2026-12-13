"""Read-only, bounded projection of the curator runner's status file.

The runner (`harness/curator/runner.py`) owns the file and its format and replaces it whole at each poll and
at each session's start and end. This reader opens it for reading at request time, with no lock, and writes
nothing; nothing it returns reaches the curator. It shows what the curator has done since the actor's
delivered version, which `knowledge.py` projects separately: the two are never merged.

A value that is absent, the runner's `unknown`, or of a type this projection does not accept is `unknown`; it
is never shown as zero. A null the runner wrote (no session in flight, no stop reason, nothing confirmed yet)
stays null. Identifiers and text that look like paths or exceed the identifier limit are withheld whole with
`omitted_characters`, as the other curator readers do.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from harness.contracts import CURATOR_RUNNER_POLL as POLL_SCHEMA, CURATOR_RUNNER_STATUS as SCHEMA
from harness.contracts import COVERAGE_REFUSAL_REASONS
from harness.jsonio import strict_loads

from .catalog import ID_LIMIT
from .curator import read_file, read_rooted, tail_jsonl

OWN = ('curator-runner', 'status.json')  # where the runner writes it in a run package
UNKNOWN = 'unknown'
STATES = ('polling', 'in-session', 'stopped', 'ended')


def _text(value):
    return value if isinstance(value, str) else UNKNOWN


def _count(value):
    return value if type(value) is int and value >= 0 else UNKNOWN


def _number(value):
    ok = (type(value) is int and value >= 0) or (type(value) is float and math.isfinite(value) and value >= 0)
    return value if ok else UNKNOWN


def _flag(value):
    return value if type(value) is bool else UNKNOWN


def _state(value):
    return value if value in STATES else UNKNOWN


OPERATION = {'actor_id': _text, 'op_seq': _count, 'operation': _text}
STATUS = {
    'session': _text, 'state': _state, 'updated_wall': _number, 'ended_wall': _number,
    'covered_prefix': {'settled_through': _count, 'end': OPERATION,
                       'restore': {'seq': _count, 'wall': _number, 'target_version': _count}},
    'examined_ops': _count, 'unconfirmed_ops': _count, 'unexamined_ops': _count,
    'latest_version': _count, 'publication_count': _count, 'baseline_published': _flag,
    'drain': {'state': _text, 'target_settled_through': _count, 'target_last_operation': OPERATION,
              'deadline_wall': _number, 'examined_ops': _count, 'confirmed_covered_ops': _count},
    'hygiene': {'state': _text, 'last_version': _count, 'pending_count': _count},
    'rate_breaker': {'state': _text, 'failures': _count, 'open_until_wall': _number},
}


def _choice(*choices):
    return lambda value: value if value in choices else UNKNOWN


POLL = dict(STATUS, outcome=_text, poll_id=_count, began_wall=_number,
    decision=dict(leading_actor=_text, leading_run_length=_count, actor_ended=_flag, regular_threshold=_count,
                  demand_threshold=_count, window_label=_text, disposition=_choice(
                      'below_threshold', 'regular', 'demand_accelerated', 'ended_tail', 'blocked', 'unevaluated')),
    demand=dict(disposition=_choice('absent', 'fresh', 'stale', 'invalid', 'unevaluated'), actor=_text,
                demand_generation=_count, request_id=_text, armed_wall=_number, refreshed_wall=_number,
                first_published_wall=_number),
    coverage_delivery=dict(actor_id=_text, version=_text, operation_id=_text, confirmed_wall=_number,
                           export_ready_wall=_number, driver_list_ready_wall=_number, host_staged_wall=_number,
                           host_adopted_wall=_number, host_adopted_request_id=_text,
                           ops_uncovered_at_request_start=_count, restore_wall=_number,
                           restore_list_ready_wall=_number, host_restored_wall=_number,
                           host_refused_wall=_number, host_refusal_reason=_choice(*COVERAGE_REFUSAL_REASONS)))


def _withheld(value: object) -> bool:
    return isinstance(value, str) and (len(value) > ID_LIMIT or '/' in value or '\\' in value)


def _project(value, kind):
    """One value by its kind: a projector for a scalar, a dict of kinds for an object."""
    if value is None or value == UNKNOWN:
        return value
    if not isinstance(kind, dict):
        return kind(value)
    if not isinstance(value, dict):
        return UNKNOWN
    out, omitted = {}, {}
    for key, sub in kind.items():
        item = value.get(key, None if key == 'session_kind' else UNKNOWN)
        if _withheld(item):
            omitted[key], out[key] = len(item), None
        else:
            out[key] = _project(item, sub)
    if omitted:
        out['omitted_characters'] = omitted
    return out


def projection(document: dict) -> dict:
    """Project one bounded status or completed poll row."""
    schema = document.get('schema')
    if schema not in (SCHEMA, POLL_SCHEMA):
        raise ValueError(f'unsupported curator runner schema {schema!r}')
    shape = STATUS if schema == SCHEMA else POLL
    return dict(_project(document, shape), status_schema=schema)



def latest_poll(run_dir: Path | None, session: str) -> dict:
    if run_dir is None:
        return dict(source_status='not_configured', status=None)
    try:
        lines = tail_jsonl(run_dir, 'curator-runner', 'polls.jsonl')
        if not lines:
            return dict(source_status='empty', status=None)
        row = strict_loads(lines[-1])
        if not isinstance(row, dict) or row.get('schema') != POLL_SCHEMA:
            return dict(source_status='unsupported', status=None)
        if type(row.get('poll_id')) is not int or row['poll_id'] <= 0 or not all(
                isinstance(row.get(field), dict) for field in ('decision', 'demand')):
            return dict(source_status='invalid', status=None)
        if row.get('session') not in (session, None):
            return dict(source_status='other_run', status=None)
        return dict(source_status='available', status=projection(row))
    except FileNotFoundError:
        return dict(source_status='missing', status=None)
    except (OSError, ValueError, RecursionError):
        return dict(source_status='invalid', status=None)

def status(path: Path | None, now: float, *, expected_sessions: set[str] | None = None) -> dict:
    """The payload of the configured status file. One in a run package's own place is read from that package's root."""
    if path is None:
        return dict(source_status='not_configured', snapshot=None, read_wall=now, status=None)
    if path.parts[-2:] == OWN:
        return run_status(path.parent.parent, now, expected_sessions=expected_sessions)
    return payload(*read_file(path), now, expected_sessions=expected_sessions)


def run_status(run_dir: Path, now: float, *, expected_sessions: set[str] | None = None) -> dict:
    """The payload of a run package's own status file."""
    return payload(*read_rooted(run_dir, *OWN), now, expected_sessions=expected_sessions)


def payload(state: str, snapshot: dict | None, data: bytes | None, now: float, *, expected_sessions: set[str] | None = None) -> dict:
    """The route's payload: `source_status`, the bytes read (`snapshot`), when this read happened and the projection."""
    if state != 'available' or data is None:
        return dict(source_status=state, snapshot=snapshot, read_wall=now, status=None)
    try:
        document = json.loads(data.decode('utf-8'))
    except (ValueError, UnicodeError, RecursionError):
        return dict(source_status='malformed', snapshot=snapshot, read_wall=now, status=None)
    if not isinstance(document, dict) or document.get('schema') != SCHEMA:
        return dict(source_status='unsupported', snapshot=snapshot, read_wall=now, status=None)
    session = document.get('session')
    if expected_sessions is not None and not (isinstance(session, str) and session in expected_sessions):
        return dict(source_status='other_run', snapshot=snapshot, read_wall=now, status=None)
    return dict(source_status='available', snapshot=snapshot, read_wall=now, status=projection(document))
