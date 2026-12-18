"""Offline trace projection for indexed, sealed sessions."""
import hashlib
import json
import re
import sqlite3
from pathlib import Path

from harness.trace.projection import (
    _action,
    HANDOFF_FIELDS, ProjectionError, _arguments, _label_evidence, _LabelEvidenceError, _pick, _project, valid_context,
)
from harness.trace.stores import SealedStoreError, sealed

from . import journal, memory_reader
from .archive import archive_sessions

PACKAGE_LABELS = ('world', 'lineage', 'admission')
#: Archived session stores this projection reads, by `(user_version, schema)`.
ARCHIVED_STORES = {(1, 'computer-session/1'), (2, 'computer-session/2')}
#: The bound-terminal archives (`campaign-run/18` and `/19`) end with this record. They also open with
#: `campaign-watch-start/5`, name actor directories `actor-<N>` and label only world and lineage.
BOUND_TERMINAL = 'campaign-watch-terminal/5'


def _shape(combination) -> tuple[tuple[str, ...], str, bool]:
    """The label fields, watch-start version and actor naming the registered combination recorded."""
    versions = combination.versions
    if versions['run_ending'] == BOUND_TERMINAL:
        return ('world', 'lineage'), 'campaign-watch-start/5', True
    fields = ('lineage', 'admission') if versions['manifest'] == 'campaign-run/10' else PACKAGE_LABELS
    return fields, 'campaign-watch-start/4', False


def archived_manifests(*, index: Path | None = None) -> dict[str, str]:
    return {session: entry.combination.versions['manifest']
            for session, entry in archive_sessions(index=index).items()}


def project_historical(sessions, out, *, memory=None, journal=None, index=None):
    """Project indexed archives into a new output directory outside the runs."""
    if memory is not None and journal is not None:
        raise ProjectionError('select either historical memory or historical journal')
    entries = archive_sessions(index=index)
    out = Path(out)
    sessions = [Path(session) for session in sessions]
    if any(out.resolve().is_relative_to(session.resolve()) for session in sessions):
        raise ProjectionError(f'{out}: historical projection output must be outside the source runs')

    shapes: dict[Path, tuple[tuple[str, ...], str, bool]] = {}

    def contract(session, session_id, package):
        entry = entries.get(session_id)
        if entry is None:
            raise ProjectionError(f'{session}: historical session {session_id} is not listed')
        versions = entry.combination.versions
        expected = versions['manifest']
        if not isinstance(package, dict) or package.get('schema') != expected or package.get('session') != session_id:
            raise ProjectionError(f'{session}: historical manifest must identify {session_id} with {expected}')
        shapes[session] = _shape(entry.combination)
        fields = shapes[session][0]
        host = versions['host'], versions['host_telemetry']
        return (fields, entry.combination.inputs is not None, host,
                _arguments if host[0] == 'player-host/14' else _archived_arguments,
                (*HANDOFF_FIELDS, 'summary'), _private_filter())

    def write_memory(target):
        try:
            store = memory_reader.read(memory)
        except memory_reader.StoreError as exc:
            raise ProjectionError(str(exc)) from exc
        path = target/'memory.json'
        path.write_text(json.dumps(store, sort_keys=True, ensure_ascii=False, indent=1))
        return (path,)

    def actors(session):
        return _actors(session, numbered=shapes[session][2])

    def labels(session, session_id, **options):
        return _labels(session, session_id, start=shapes[session][1], **options)

    return _project(sessions, out, journal=journal, package_contract=contract,
                    write_artifacts=write_memory if memory is not None else None,
                    read_journal=_read_journal,
                    read_steps=_steps, read_actors=actors, read_labels=labels)


def _private_filter():
    requests, calls = set(), set()

    def omit(event):
        kind, request = event.get('type'), event.get('request_id')
        if kind == 'host-start':
            requests.clear()
            calls.clear()
        if event.get('purpose') == 'reflection':
            if isinstance(request, str):
                requests.add(request)
            return True
        if request in requests or kind in ('player-agenda', 'working-state-reflection',
                                           'working-state-reflection-diagnostic'):
            return True
        if kind in ('tool-start', 'tool-result', 'tool-refused'):
            key = request, event.get('tool_call_id')
            if event.get('tool') in ('player_agenda', 'working_state_reflection'):
                calls.add(key)
                return True
            return key in calls
        return False

    return omit


_ARCHIVED_TOOL_FIELDS = {
    'player_handoff': ('ids', 'summary'),
    'player_memory_append': ('record',),
    'player_memory_read': ('record_id',),
    'player_memory_query': ('kind', 'limit', 'include_superseded'),
    'player_memory_context': ('ids', 'max_bytes'),
    'player_program_read': ('program_id',),
    'player_program_run': ('program_id', 'initial_state', 'interpretation', 'selection', 'max_steps', 'max_seconds'),
    'player_program_save': ('program',),
}


def _archived_arguments(tool, arguments):
    if not isinstance(arguments, dict) or tool not in _ARCHIVED_TOOL_FIELDS:
        return _arguments(tool, arguments)
    kept = _pick(arguments, (*_ARCHIVED_TOOL_FIELDS[tool], 'intent', 'cites'))
    if isinstance(kept.get('record'), dict):
        kept['record'] = _pick(kept['record'], ('kind', 'text', 'data', 'sources', 'supports', 'supersedes',
                                             'applicability', 'program_id'))
    if isinstance(kept.get('program'), dict):
        kept['program'] = _pick(kept['program'], ('code', 'reason', 'parent_id', 'record_ids', 'source_ids'))
    return kept


def _read_journal(path):
    return journal.read(path)


def _actors(run, *, numbered):
    """Actor directories as `(name, projected actor ID)`: `actor-<N>` in the bound-terminal archives, else `NNN`."""
    pattern = r'actor-([1-9][0-9]*)' if numbered else r'([0-9]{3})'
    found = []
    for path in (run / 'actors').iterdir():
        match = re.fullmatch(pattern, path.name)
        if path.is_dir() and not path.is_symlink() and match and int(match[1]) >= 1:
            found.append((int(match[1]), path.name))
    return [(name, f'actor-{ordinal}') for ordinal, name in sorted(found)]


def _labels(session, session_id, *, start, package_schema, fields, context_required):
    result = dict(world=None, lineage=None, admission=None, context={}, parent_checkpoint_sha256=None,
                  label_check=None, label_error=None)
    try:
        data, package = _label_evidence(session/'manifest.json', 1048576, 'manifest-schema')
        _, opening = _label_evidence(session/'watch-start.json', 65536, 'supervisor-digest')
        if package.get('schema') != package_schema or package.get('session') != session_id:
            raise _LabelEvidenceError('manifest-schema', 'historical package is not bound to the session')
        if (not isinstance(opening, dict) or opening.get('schema') != start
                or opening.get('session') != session_id
                or opening.get('manifest_sha256') != hashlib.sha256(data).hexdigest()):
            raise _LabelEvidenceError('supervisor-digest', 'historical launch is not bound to the manifest')
        labels = package.get('labels')
        if not isinstance(labels, dict) or not set(fields) <= labels.keys():
            raise _LabelEvidenceError('manifest-schema', 'historical manifest lacks the required labels')
        context = package.get('context') if context_required else {}
        if not valid_context(context):
            raise _LabelEvidenceError('manifest-schema', 'invalid historical context axes')
        result.update(_pick(labels, fields), context=context)
    except _LabelEvidenceError as exc:
        result.update(label_check=exc.check, label_error=str(exc))
    return result


def _steps(session: Path, session_id: str) -> tuple[dict[str, list[dict]], dict[str, dict]]:
    frame_id = re.compile(re.escape(session_id) + r'-([0-9]+)')
    try:
        with sealed(session/'session.sqlite3') as db:
            schema = db.execute("SELECT value FROM metadata WHERE key='schema'").fetchone()
            store = (db.execute('PRAGMA user_version').fetchone()[0], json.loads(schema[0]) if schema else None)
            if store not in ARCHIVED_STORES:
                raise ProjectionError(f'{session}: unsupported session store; expected one of {sorted(ARCHIVED_STORES)}')
            # A `computer-session/1` store predates eviction; a `/2` store records each source's state.
            sources = ({sid: dict(json.loads(meta), state='retained')
                        for sid, meta in db.execute('SELECT id, metadata FROM sources')} if store[0] == 1 else
                       {sid: dict(json.loads(meta), state=state)
                        for sid, meta, state in db.execute('SELECT id, metadata, state FROM sources')})
            rows = db.execute(
                'SELECT o.id, o.actor, o.kind, o.created_wall, o.input_json, o.final_json, '
                'COALESCE(c.source, n.source) FROM operations o '
                'LEFT JOIN native_intents n ON n.operation = o.id LEFT JOIN collections c ON c.native_id = n.id '
                'ORDER BY o.created_wall, o.id').fetchall()
    except (SealedStoreError, sqlite3.Error, ValueError) as exc:
        raise ProjectionError(f'{session}: unreadable session store: {exc}') from exc
    by_operation: dict[str, dict] = {}
    for op_id, actor, kind, wall, payload, final, source in rows:
        if source is not None and frame_id.fullmatch(source) is None:
            raise ProjectionError(f'{session}: frame id outside this session: {source!r}')
        step = by_operation.get(op_id)
        if step is None:
            try:
                actions = json.loads(payload)
                status = json.loads(final).get('status') if final else None
            except (ValueError, AttributeError) as exc:
                raise ProjectionError(f'{session}: unreadable operation {op_id}') from exc
            step = by_operation[op_id] = dict(
                operation_id=op_id, actor_id=actor, kind=kind, created_wall=wall, status=status, frame=None, frame_state=None, frame_source=None,
                actions=[a for a in map(_action, actions if isinstance(actions, list) else []) if a is not None])
        if source and (step['frame'] is None
                       or int(frame_id.fullmatch(source)[1]) > int(frame_id.fullmatch(step['frame'])[1])):
            step['frame'] = step['frame_source'] = source
    per_actor: dict[str, list[dict]] = {}
    for step in by_operation.values():
        per_actor.setdefault(step['actor_id'], []).append(step)
    for steps in per_actor.values():
        steps.sort(key=lambda s: (s['created_wall'], s['operation_id']))
        for seq, step in enumerate(steps, 1):
            step['seq'] = seq
    return per_actor, sources
