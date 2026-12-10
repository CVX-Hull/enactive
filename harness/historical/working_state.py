"""Read-only `player-working-state/2` plans of the indexed sealed sessions that recorded them (S-MIGRATION).

The current plan is `player-working-state/3`, and no live path reads a `/2` plan. This reader verifies a listed
session's `/2` snapshots: the run's opening `working-state.json`, each actor's bound opening and its
`working-state-final.json`, and every `working-state-commits/v<N>.json` record. Each must hold canonical bytes that
the frozen `/2` schema and its semantic bounds accept. It reads only a session whose archive combination records
`/2` plans, and never writes to the sealed directory."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

from jsonschema import Draft202012Validator

from harness.evaluation.core.records import EvaluationError
from harness.jsonio import canonical, strict_loads

from .evaluation import _historical_manifest

SCHEMA = 'player-working-state/2'
FROZEN_INPUTS = 'player-host-inputs/8'
MAX_STATE_BYTES = 16_384
MAX_COMMIT_BYTES = MAX_STATE_BYTES + 4096
SITUATION_MAX_BYTES = 1200
ITEM_TEXT_MAX_BYTES = 160
COMMIT_CAUSES = ('update_plan', 'cut', 'handoff', 'finish')
COMMIT_FIELDS = ('session', 'actor', 'ordinal', 'parent_sha256', 'cause', 'request_id', 'tool_call_id', 'state_sha256',
                 'state')
_COMMIT_NAME = re.compile(r'v([1-9][0-9]{0,15})\.json')
_STATE_SCHEMA = json.loads(Path(__file__).with_name('player-working-state-v2.schema.json').read_bytes())
_VALIDATOR = Draft202012Validator(_STATE_SCHEMA)


def _field_orders(schema):
    if isinstance(schema, dict):
        if schema.get('additionalProperties') is False and 'properties' in schema:
            yield tuple(schema['properties'])
        for value in schema.values():
            yield from _field_orders(value)
    elif isinstance(schema, list):
        for value in schema:
            yield from _field_orders(value)


_FIELD_ORDERS = frozenset(_field_orders(_STATE_SCHEMA))


@dataclass(frozen=True)
class HistoricalPlan:
    """One verified `/2` plan: where it was recorded (`opening`, `actor-opening`, `actor-final` or `commit`), the actor
    directory it belongs to, the SHA-256 of its canonical bytes, the state itself and, for a commit, the record's
    other fields."""

    source: str
    actor: str | None
    path: Path
    sha256: str
    state: dict
    commit: dict | None = None


def _ordered(value) -> bool:
    if isinstance(value, dict):
        return tuple(value) in _FIELD_ORDERS and all(map(_ordered, value.values()))
    if isinstance(value, list):
        return all(map(_ordered, value))
    return type(value) is not float


def _ordinal(identity: str) -> int:
    return int(identity[1:]) if len(identity) <= 17 else 1 << 53


def _bounded(text: str) -> bool:
    return bool(text.strip()) and len(text.encode('utf-8')) <= ITEM_TEXT_MAX_BYTES


def _increasing(values) -> bool:
    return all(left < right for left, right in zip(values, values[1:]))


def valid_historical_working_state(state: object) -> bool:
    """A `/2` state's schema, canonical field order and semantic bounds, as the `/2` host and viewer enforced them."""
    if not (_VALIDATOR.is_valid(state) and _ordered(state)):
        return False
    items, recent = state['items'], state['recent_closed']
    ids = [row['id'] for row in (*items, *recent)]
    texts = [row['text'] for row in (*items, *recent)] + [
        text for item in items for text in (item['recheck_when'], item['stop_when']) if text is not None]
    return (len(ids) == len(set(ids)) and all(_ordinal(identity) < state['next_id'] for identity in ids)
            and state['cut_count'] <= state['revision'] and len(state['situation'].encode()) <= SITUATION_MAX_BYTES
            and sum(item['status'] == 'active' for item in items) <= 1 and all(map(_bounded, texts))
            and _increasing([_ordinal(item['id']) for item in items])
            and all(left['cut_age'] <= right['cut_age'] for left, right in zip(recent, recent[1:]))
            and all(_increasing([(ref['kind'], ref['id']) for ref in item['refs']])
                    and all(_increasing([reading['id'] for reading in ref['stamp']['readings']])
                            for ref in item['refs'] if 'stamp' in ref)
                    for item in items))


def _read(path: Path, maximum: int) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise EvaluationError(f'{path}: missing or not a regular file')
    with path.open('rb') as stream:
        data = stream.read(maximum + 1)
    if len(data) > maximum:
        raise EvaluationError(f'{path}: larger than {maximum} bytes')
    return data


def _state(value: object, path: Path) -> tuple[dict, str]:
    if not isinstance(value, dict) or value.get('schema') != SCHEMA:
        found = value.get('schema') if isinstance(value, dict) else None
        raise EvaluationError(f'{path}: unsupported working state version {found!r}; expected {SCHEMA}')
    encoded = canonical(value).encode('utf-8')
    if len(encoded) > MAX_STATE_BYTES or not valid_historical_working_state(value):
        raise EvaluationError(f'{path}: invalid {SCHEMA}')
    return value, hashlib.sha256(encoded).hexdigest()


def read_historical_working_state(path: Path, expected: str | None = None) -> tuple[dict, str]:
    """A `/2` snapshot file's state and digest. Its bytes must be the state's canonical encoding (with at most one
    trailing newline) and, when `expected` is given, hash to it."""
    data = _read(path, MAX_STATE_BYTES + 1)
    try:
        value = strict_loads(data)
    except (ValueError, RecursionError) as exc:
        raise EvaluationError(f'{path}: not JSON ({exc})') from exc
    state, digest = _state(value, path)
    if data not in (canonical(state).encode('utf-8'), canonical(state).encode('utf-8') + b'\n'):
        raise EvaluationError(f'{path}: not the canonical {SCHEMA} encoding')
    if expected is not None and hashlib.sha256(data).hexdigest() != expected:
        raise EvaluationError(f'{path}: bytes differ from the bound digest')
    return state, digest


def _snapshot(source: str, actor: str | None, path: Path, expected: str | None = None) -> HistoricalPlan:
    state, digest = read_historical_working_state(path, expected)
    return HistoricalPlan(source, actor, path, digest, state)


def _commits(run_dir: Path, session: str) -> list[HistoricalPlan]:
    directory = run_dir / 'working-state-commits'
    if not directory.is_dir() or directory.is_symlink():
        return []
    numbered = []
    for path in directory.iterdir():
        match = _COMMIT_NAME.fullmatch(path.name)
        if match is None:
            raise EvaluationError(f'{path}: not a working-state commit record name')
        numbered.append((int(match[1]), path))
    plans, parents = [], {}
    for ordinal, path in sorted(numbered):
        data = _read(path, MAX_COMMIT_BYTES)
        try:
            record = strict_loads(data)
        except (ValueError, RecursionError) as exc:
            raise EvaluationError(f'{path}: not JSON ({exc})') from exc
        if not isinstance(record, dict) or tuple(record) != COMMIT_FIELDS:
            raise EvaluationError(f'{path}: expected exactly {", ".join(COMMIT_FIELDS)}')
        state, digest = _state(record['state'], path)
        previous = parents.get(ordinal - 1)
        if (record['session'] != session or record['ordinal'] != ordinal or record['cause'] not in COMMIT_CAUSES
                or record['state_sha256'] != digest or state['revision'] != ordinal
                or not isinstance(record['actor'], str)
                or (previous is not None and record['parent_sha256'] != previous)):
            raise EvaluationError(f'{path}: commit record does not match its session, ordinal, state or parent')
        parents[ordinal] = hashlib.sha256(data).hexdigest()
        plans.append(HistoricalPlan('commit', record['actor'], path, digest, state,
                                    {key: record[key] for key in COMMIT_FIELDS if key != 'state'}))
    return plans


def read_historical_plans(run_dir: Path, *, index: Path | None = None) -> tuple[HistoricalPlan, ...]:
    """Every verified `/2` plan of one indexed sealed session: the run's opening, then each actor's bound opening and
    final plan in actor-directory order, then the commit records in ordinal order. A session the index does not
    list, or lists with no `/2` plans, is refused, as is any snapshot that is not a valid `/2` plan."""
    run_dir = Path(run_dir)
    manifest, entry = _historical_manifest(run_dir, index)
    if entry.combination.working_state != SCHEMA:
        raise EvaluationError(f'{run_dir / "manifest.json"}: {manifest["schema"]} session {entry.session!r} '
                              f'is not listed with {SCHEMA} plans')
    files = manifest.get('files')
    opening = files.get('working-state.json') if isinstance(files, dict) else None
    if not isinstance(opening, str):
        raise EvaluationError(f'{run_dir / "manifest.json"}: missing bound working-state.json digest')
    plans = [_snapshot('opening', None, run_dir / 'working-state.json', opening)]
    actors = run_dir / 'actors'
    for directory in sorted(actors.iterdir() if actors.is_dir() else (), key=lambda path: path.name):
        if not directory.is_dir() or directory.is_symlink():
            continue
        frozen = strict_loads(_read(directory / 'frozen.json', MAX_STATE_BYTES))
        bound = frozen.get('files') if isinstance(frozen, dict) else None
        if (not isinstance(frozen, dict) or frozen.get('schema') != FROZEN_INPUTS or frozen.get('session') != entry.session
                or not isinstance(bound, dict) or not isinstance(bound.get('working-state.json'), str)):
            raise EvaluationError(f'{directory / "frozen.json"}: expected {FROZEN_INPUTS} binding this session\'s plan')
        plans.append(_snapshot('actor-opening', directory.name, directory / 'working-state.json', bound['working-state.json']))
        final = directory / 'working-state-final.json'
        if final.exists() or final.is_symlink():
            plans.append(_snapshot('actor-final', directory.name, final))
    return (*plans, *_commits(run_dir, entry.session))
