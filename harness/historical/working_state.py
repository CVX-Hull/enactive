"""Verify the canonical /2, /3 or /4 working-state bytes of an indexed sealed session."""
from __future__ import annotations

from dataclasses import dataclass
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import stat

from jsonschema import Draft202012Validator

from harness.evaluation.core.records import EvaluationError
from harness.evaluation.core.sources import MAX_JSON_FILE_BYTES
from harness.jsonio import canonical, strict_loads

from .archive import archive_entry
from .evaluation import iter_historical_host

MAX_STATE_BYTES = 16_384
MAX_COMMIT_BYTES = MAX_STATE_BYTES + 4096
SITUATION_MAX_BYTES = 1200
ITEM_TEXT_MAX_BYTES = 160
COMMIT_CAUSES = ('update_plan', 'cut', 'handoff', 'finish')
COMMIT_FIELDS = ('session', 'actor', 'ordinal', 'parent_sha256', 'cause', 'request_id', 'tool_call_id', 'state_sha256',
                 'state')
_ACTOR_NAME = re.compile(r'actor-[1-9][0-9]*')
_COMMIT_NAME = re.compile(r'v([1-9][0-9]{0,15})\.json')
_HEX64 = re.compile(r'[0-9a-f]{64}')
_SCHEMAS = {f'player-working-state/{version}': json.loads(
    Path(__file__).with_name(f'player-working-state-v{version}.schema.json').read_bytes())
    for version in (2, 3, 4)}
_VALIDATORS = {name: Draft202012Validator(schema) for name, schema in _SCHEMAS.items()}


def _field_orders(schema):
    if isinstance(schema, dict):
        if schema.get('additionalProperties') is False and 'properties' in schema:
            yield tuple(schema['properties'])
        for value in schema.values():
            yield from _field_orders(value)
    elif isinstance(schema, list):
        for value in schema:
            yield from _field_orders(value)


_FIELD_ORDERS = {name: frozenset(_field_orders(schema)) for name, schema in _SCHEMAS.items()}


@dataclass(frozen=True)
class HistoricalPlan:
    """One verified archived plan: where it was recorded (`opening`, `actor-opening`, `actor-final` or `commit`), the actor
    directory it belongs to, the SHA-256 of its canonical bytes, the state itself and, for a commit, the record's
    other fields."""

    source: str
    actor: str | None
    path: Path
    sha256: str
    state: dict
    commit: dict | None = None


def _ordered(value, fields) -> bool:
    if isinstance(value, dict):
        return tuple(value) in fields and all(_ordered(item, fields) for item in value.values())
    if isinstance(value, list):
        return all(_ordered(item, fields) for item in value)
    return type(value) is not float


def _ordinal(identity: str) -> int:
    return int(identity[1:]) if len(identity) <= 17 else 1 << 53


def _bounded(text: str) -> bool:
    return bool(text.strip()) and len(text.encode('utf-8')) <= ITEM_TEXT_MAX_BYTES


def _increasing(values) -> bool:
    return all(left < right for left, right in zip(values, values[1:]))


def archived_cut_fields(state: dict) -> dict:
    """Frozen fields a cut changed on the /4 plan outside the shared counters and closures."""
    if state['schema'] != 'player-working-state/4':
        return {}
    episode = state['episode']
    return dict(episode=dict(episode, cut_age=1) if episode and episode['cut_age'] == 0 else None)


def _valid_state(state: dict, schema: str) -> bool:
    """Check the frozen schema, canonical field order and its semantic bounds."""
    if not (_VALIDATORS[schema].is_valid(state) and _ordered(state, _FIELD_ORDERS[schema])):
        return False
    items, recent = state['items'], state['recent_closed']
    ids = [row['id'] for row in (*items, *recent)]
    has_readiness = schema != 'player-working-state/2'
    conditions = ('ready_when',) if has_readiness else ('recheck_when', 'stop_when')
    texts = [row['text'] for row in (*items, *recent)] + [
        item[key] for item in items for key in conditions if item[key] is not None]
    if has_readiness and any(
            item['status'] == 'parked' and item['parked_at_cut'] > state['cut_count'] for item in items):
        return False
    if schema == 'player-working-state/4':
        continuity = (state['aim'], state['episode']['text'] if state['episode'] is not None else None)
        if any(text is not None and len(text.encode('utf-8')) > 320 for text in continuity):
            return False
    return (len(ids) == len(set(ids)) and all(_ordinal(identity) < state['next_id'] for identity in ids)
            and state['cut_count'] <= state['revision'] and len(state['situation'].encode()) <= SITUATION_MAX_BYTES
            and sum(item['status'] == 'active' for item in items) <= 1 and all(map(_bounded, texts))
            and _increasing([_ordinal(item['id']) for item in items])
            and all(left['cut_age'] <= right['cut_age'] for left, right in zip(recent, recent[1:]))
            and all(_increasing([(ref['kind'], ref['id']) for ref in item['refs']])
                    and all(_increasing([reading['id'] for reading in ref['stamp']['readings']])
                            for ref in item['refs'] if 'stamp' in ref)
                    for item in items))


def _open_dir(parent_fd: int | None, name: str | Path, display: Path, *, optional: bool = False) -> int | None:
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        return os.open(name, flags, dir_fd=parent_fd) if parent_fd is not None else os.open(name, flags)
    except OSError as exc:
        if optional and exc.errno == errno.ENOENT:
            return None
        raise EvaluationError(f'{display}: missing, symlinked or not a directory') from exc


def _read_file(dir_fd: int, name: str, display: Path, maximum: int, *, optional: bool = False) -> bytes | None:
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=dir_fd)
    except OSError as exc:
        if optional and exc.errno == errno.ENOENT:
            return None
        raise EvaluationError(f'{display}: missing or not a regular file') from exc
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise EvaluationError(f'{display}: missing or not a regular file')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            data = stream.read(maximum + 1)
    finally:
        os.close(fd)
    if len(data) > maximum:
        raise EvaluationError(f'{display}: larger than {maximum} bytes')
    return data


def _read_json(dir_fd: int, name: str, display: Path, maximum: int) -> tuple[bytes, object]:
    data = _read_file(dir_fd, name, display, maximum)
    assert data is not None
    try:
        return data, strict_loads(data)
    except (ValueError, RecursionError) as exc:
        raise EvaluationError(f'{display}: not JSON ({exc})') from exc


def _state(value: object, path: Path, schema: str) -> tuple[dict, str]:
    if not isinstance(value, dict) or value.get('schema') != schema:
        found = value.get('schema') if isinstance(value, dict) else None
        raise EvaluationError(f'{path}: unsupported working state version {found!r}; expected {schema}')
    encoded = canonical(value).encode('utf-8')
    if len(encoded) > MAX_STATE_BYTES or not _valid_state(value, schema):
        raise EvaluationError(f'{path}: invalid {schema}')
    return value, hashlib.sha256(encoded).hexdigest()


def _read_working_state(dir_fd: int, name: str, display: Path, expected: str, schema: str, *, match_raw: bool = True) -> tuple[dict, str]:
    data, value = _read_json(dir_fd, name, display, MAX_STATE_BYTES + 1)
    state, digest = _state(value, display, schema)
    encoded = canonical(state).encode('utf-8')
    if data not in (encoded, encoded + b'\n'):
        raise EvaluationError(f'{display}: not the canonical {schema} encoding')
    actual = hashlib.sha256(data).hexdigest() if match_raw else digest
    if actual != expected:
        raise EvaluationError(f'{display}: bytes differ from the bound digest')
    return state, digest


def _snapshot(source: str, actor: str | None, dir_fd: int, name: str, display: Path, expected: str, schema: str, *,
              match_raw: bool = True) -> HistoricalPlan:
    state, digest = _read_working_state(dir_fd, name, display, expected, schema, match_raw=match_raw)
    return HistoricalPlan(source, actor, display, digest, state)


def _read_board_tip(dir_fd: int, display: Path, expected: str) -> tuple[int, str, str]:
    data, tip = _read_json(dir_fd, 'board-tip.json', display, MAX_STATE_BYTES)
    if hashlib.sha256(data).hexdigest() != expected:
        raise EvaluationError(f'{display}: bytes differ from the bound digest')
    if (not isinstance(tip, dict) or set(tip) != {'ordinal', 'commit_sha256', 'state_sha256'}
            or type(tip['ordinal']) is not int or tip['ordinal'] < 1
            or not isinstance(tip['commit_sha256'], str) or not _HEX64.fullmatch(tip['commit_sha256'])
            or not isinstance(tip['state_sha256'], str) or not _HEX64.fullmatch(tip['state_sha256'])):
        raise EvaluationError(f'{display}: invalid frozen board-tip.json')
    return tip['ordinal'], tip['commit_sha256'], tip['state_sha256']


def _host_bindings(actor_fd: int, actor_dir: Path, actor_name: str, entry) -> tuple[dict[int, dict], str | None]:
    trace = actor_dir / 'host.jsonl'
    fd = None
    try:
        fd = os.open('host.jsonl', os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=actor_fd)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise EvaluationError(f'{trace}: missing or not a regular file')
    except OSError as exc:
        raise EvaluationError(f'{trace}: missing or not a regular file') from exc
    finally:
        if fd is not None:
            os.close(fd)
    commits: dict[int, dict] = {}
    terminal_sha: str | None = None
    for event in iter_historical_host(trace, actor_name, entry, session=entry.session):
        if event.actor != actor_name:
            raise EvaluationError(f'{trace}:{event.line}: actor {event.actor!r} differs from directory {actor_name!r}')
        fields = event.fields
        if event.type == 'working-state-commit':
            ordinal = fields.get('ordinal')
            commit_sha = fields.get('commit_sha256')
            state_sha = fields.get('state_sha256')
            cause = fields.get('cause')
            if (type(ordinal) is not int or ordinal < 1 or cause not in COMMIT_CAUSES
                    or not isinstance(commit_sha, str) or not _HEX64.fullmatch(commit_sha)
                    or not isinstance(state_sha, str) or not _HEX64.fullmatch(state_sha)):
                raise EvaluationError(f'{trace}:{event.line}: invalid working-state-commit event')
            binding = dict(actor=actor_name, cause=cause, commit_sha256=commit_sha, state_sha256=state_sha,
                           request_id=fields.get('request_id'), tool_call_id=fields.get('tool_call_id'))
            if ordinal in commits and commits[ordinal] != binding:
                raise EvaluationError(f'{trace}:{event.line}: conflicting working-state-commit for ordinal {ordinal}')
            commits[ordinal] = binding
        elif event.type in ('player-finish', 'handoff'):
            sha = fields.get('working_state_sha256')
            if isinstance(sha, str) and _HEX64.fullmatch(sha):
                terminal_sha = sha
        elif event.type == 'settled':
            tip = fields.get('board_tip')
            if isinstance(tip, dict) and isinstance(tip.get('state_sha256'), str) and _HEX64.fullmatch(tip['state_sha256']):
                terminal_sha = tip['state_sha256']
    return commits, terminal_sha


def _commits(root_fd: int, run_dir: Path, session: str, expected_commits: dict[int, dict],
             seed_ordinal: int, seed_parent: str | None, schema: str) -> list[HistoricalPlan]:
    commits_dir = run_dir / 'working-state-commits'
    dir_fd = _open_dir(root_fd, 'working-state-commits', commits_dir, optional=True)
    if dir_fd is None:
        if expected_commits:
            raise EvaluationError(f'{commits_dir}: missing commit directory for {len(expected_commits)} recorded commits')
        return []
    try:
        numbered = []
        for name in sorted(os.listdir(dir_fd)):
            match = _COMMIT_NAME.fullmatch(name)
            if match is None:
                raise EvaluationError(f'{commits_dir / name}: not a working-state commit record name')
            numbered.append((int(match[1]), name))
        numbered.sort()
        found_ordinals = [ordinal for ordinal, _ in numbered]
        expected_ordinals = sorted(expected_commits)
        if expected_ordinals:
            contiguous = list(range(seed_ordinal + 1, seed_ordinal + 1 + len(expected_ordinals)))
            if expected_ordinals != contiguous:
                raise EvaluationError(f'{commits_dir}: recorded commit ordinals {expected_ordinals!r} are not contiguous from {seed_ordinal + 1}')
        if found_ordinals != expected_ordinals:
            raise EvaluationError(f'{commits_dir}: commit files {found_ordinals!r} differ from recorded revisions {expected_ordinals!r}')
        plans: list[HistoricalPlan] = []
        parent = seed_parent
        for ordinal, name in numbered:
            path = commits_dir / name
            data, record = _read_json(dir_fd, name, path, MAX_COMMIT_BYTES)
            expected = expected_commits[ordinal]
            commit_sha = hashlib.sha256(data).hexdigest()
            if commit_sha != expected['commit_sha256']:
                raise EvaluationError(f'{path}: commit digest differs from recorded host trace')
            if not isinstance(record, dict) or tuple(record) != COMMIT_FIELDS:
                raise EvaluationError(f'{path}: expected exactly {", ".join(COMMIT_FIELDS)}')
            encoded_record = canonical(record).encode('utf-8')
            if data not in (encoded_record, encoded_record + b'\n'):
                raise EvaluationError(f'{path}: commit record is not canonical JSON')
            state, digest = _state(record['state'], path, schema)
            actor = record['actor']
            if (record['session'] != session or type(record['ordinal']) is not int or record['ordinal'] != ordinal
                    or not isinstance(actor, str) or not _ACTOR_NAME.fullmatch(actor) or actor != expected['actor']
                    or record['parent_sha256'] != parent or record['cause'] not in COMMIT_CAUSES
                    or record['cause'] != expected['cause']
                    or record['request_id'] != expected['request_id']
                    or record['tool_call_id'] != expected['tool_call_id']
                    or record['state_sha256'] != digest or digest != expected['state_sha256']
                    or state['revision'] != ordinal):
                raise EvaluationError(f'{path}: commit record does not match its session, actor, ordinal, state or parent')
            parent = commit_sha
            plans.append(HistoricalPlan('commit', actor, path, digest, state,
                                        {key: record[key] for key in COMMIT_FIELDS if key != 'state'}))
        return plans
    finally:
        os.close(dir_fd)


def read_historical_plans(run_dir: Path, *, index: Path | None = None) -> tuple[HistoricalPlan, ...]:
    """Read the bound opening, actor snapshots and commit chain for one indexed session."""
    run_dir = Path(run_dir)
    root_fd = _open_dir(None, run_dir, run_dir)
    try:
        _, manifest = _read_json(root_fd, 'manifest.json', run_dir / 'manifest.json', MAX_JSON_FILE_BYTES)
        if not isinstance(manifest, dict):
            raise EvaluationError(f'{run_dir / "manifest.json"}: unsupported manifest document')
        entry = archive_entry(manifest, index=index)
        if entry is None:
            raise EvaluationError(f'{run_dir / "manifest.json"}: {manifest.get("schema")!r} session '
                                  f'{manifest.get("session")!r} is not listed for historical inspection')
        schema = entry.combination.working_state
        if schema not in _SCHEMAS:
            raise EvaluationError(f'{run_dir / "manifest.json"}: {manifest["schema"]} session {entry.session!r} '
                                  f'is not listed with supported working-state plans')
        frozen_inputs = entry.combination.inputs[0]
        files = manifest.get('files')
        opening_sha = files.get('working-state.json') if isinstance(files, dict) else None
        if not isinstance(opening_sha, str) or not _HEX64.fullmatch(opening_sha):
            raise EvaluationError(f'{run_dir / "manifest.json"}: missing bound working-state.json digest')
        plans = [_snapshot('opening', None, root_fd, 'working-state.json', run_dir / 'working-state.json', opening_sha, schema)]
        lineage = manifest.get('lineage')
        has_parent_checkpoint = isinstance(lineage, dict) and lineage.get('parent_checkpoint_sha256') is not None
        seed_ordinal = 0
        seed_parent: str | None = None
        expected_commits: dict[int, dict] = {}
        actors_dir = run_dir / 'actors'
        actors_fd = _open_dir(root_fd, 'actors', actors_dir, optional=True)
        if actors_fd is not None:
            try:
                actor_names = sorted(os.listdir(actors_fd))
                for idx, name in enumerate(actor_names):
                    if not _ACTOR_NAME.fullmatch(name):
                        raise EvaluationError(f'{actors_dir / name}: unexpected entry in actors directory')
                    actor_path = actors_dir / name
                    actor_fd = _open_dir(actors_fd, name, actor_path)
                    try:
                        _, frozen = _read_json(actor_fd, 'frozen.json', actor_path / 'frozen.json', MAX_STATE_BYTES)
                        bound = frozen.get('files') if isinstance(frozen, dict) else None
                        if (not isinstance(frozen, dict) or frozen.get('schema') != frozen_inputs
                                or frozen.get('session') != entry.session or frozen.get('actor_id') != name
                                or not isinstance(bound, dict)
                                or not isinstance(bound.get('working-state.json'), str)
                                or not _HEX64.fullmatch(bound['working-state.json'])):
                            raise EvaluationError(f'{actor_path / "frozen.json"}: expected {frozen_inputs} binding this session\'s plan')
                        plans.append(_snapshot('actor-opening', name, actor_fd, 'working-state.json',
                                               actor_path / 'working-state.json', bound['working-state.json'], schema))
                        if idx == 0:
                            tip_sha = bound.get('board-tip.json')
                            if has_parent_checkpoint:
                                if not isinstance(tip_sha, str) or not _HEX64.fullmatch(tip_sha):
                                    raise EvaluationError(f'{actor_path / "frozen.json"}: resumed session missing bound board-tip.json')
                                seed_ordinal, seed_parent, tip_state_sha = _read_board_tip(
                                    actor_fd, actor_path / 'board-tip.json', tip_sha)
                                if tip_state_sha != bound['working-state.json']:
                                    raise EvaluationError(f'{actor_path / "board-tip.json"}: state digest differs from opening plan')
                            elif tip_sha is not None:
                                raise EvaluationError(f'{actor_path / "frozen.json"}: fresh session carries unexpected board-tip.json')
                        actor_commits, terminal_sha = _host_bindings(actor_fd, actor_path, name, entry)
                        for ordinal, binding in actor_commits.items():
                            if ordinal in expected_commits and expected_commits[ordinal] != binding:
                                raise EvaluationError(f'{actor_path / "host.jsonl"}: duplicate commit ordinal {ordinal}')
                            expected_commits[ordinal] = binding
                        final_path = actor_path / 'working-state-final.json'
                        final_bytes = _read_file(actor_fd, 'working-state-final.json', final_path, MAX_STATE_BYTES + 1, optional=True)
                        if final_bytes is not None:
                            if terminal_sha is None:
                                raise EvaluationError(f'{final_path}: actor final plan has no bound terminal digest in host.jsonl')
                            plans.append(_snapshot('actor-final', name, actor_fd, 'working-state-final.json',
                                                   final_path, terminal_sha, schema, match_raw=False))
                    finally:
                        os.close(actor_fd)
            finally:
                os.close(actors_fd)
        return (*plans, *_commits(root_fd, run_dir, entry.session, expected_commits, seed_ordinal, seed_parent, schema))
    finally:
        os.close(root_fd)
