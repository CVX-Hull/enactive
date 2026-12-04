"""Allowlisted projection of sealed session stores into a curator `trace/` (#452).

The projection copies what the actor saw and did, with verified session labels. Each structured field
is named here; a session directory is never copied wholesale. Never projected: custody
tokens (`actor.json`), routes and provider settings (`route.json`), MCP and host
configuration, process records, custodian, viewer and watch files, receipts and logs.
Identities that grant nothing (session, actor and operation IDs) are kept, because they are
how frames and steps are cited. Frames are copied byte for byte after their SHA-256 matches
the sealed source metadata.

Some channels are free text the actor or a service wrote: its report, handoff summaries and
knowledge, memory records, and error reasons. An allowlist cannot vet free text, so every
projection ends with a **fail-closed secret guard**: the written bytes are scanned for every
value of the sessions' custody and route files and for key-like patterns. On any hit,
nothing is published. The projection is built in a sibling directory and renamed into place
only when complete, so a failure never leaves a partial `trace/`.

Layout written under `out`:
  manifest.json                          trace-projection/3: session labels and projected file hashes
  frames/<source_id>.png                 frames, verified
  <session>/<actor>/steps.jsonl          operations in order: kind, input actions, status, frame
  <session>/<actor>/tools.jsonl          tool calls: name, allowlisted arguments, outcome
  <session>/<actor>/received.txt         the actor's prompt
  <session>/<actor>/guide.txt            the working guide it was given
  <session>/<actor>/final.txt            its final report, when one exists
  <session>/handoffs/<context_id>.json   sealed handoff packets: summary and knowledge
  memory.json                            historical sealed player-memory/2 evidence
  journal.json                           sealed player-journal/1 public data, without image bytes

The manifest records which optional journal was included and what the projection drops.
"""
from __future__ import annotations

from functools import cache
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
from typing import Literal
import uuid

from harness.jsonio import strict_loads

from . import journal_reader, memory_reader
from .manifest import ProjectionError, SCHEMA
from .stores import SealedStoreError, sealed

LIVE_PACKAGE_SCHEMA = 'campaign-run/16'
HISTORY_MODES = ('history_id', 'history_key', 'history_topic')
PRIVATE_TOOLS = ('player_agenda', 'working_state_reflection')
PRIVATE_EVENTS = ('player-agenda', 'working-state-commit', 'working-state-reflection',
                  'working-state-reflection-diagnostic', 'tail-notice')

# Label fields supplied by each supported sealed run package version.
PACKAGE_LABELS = {
    LIVE_PACKAGE_SCHEMA: ('world', 'lineage', 'admission'),
    'campaign-run/14': ('world', 'lineage', 'admission'),
    'campaign-run/13': ('world', 'lineage', 'admission'),
    'campaign-run/12': ('world', 'lineage', 'admission'),
    'campaign-run/10': ('lineage', 'admission'),
}
ACTION_FIELDS = ('type', 'key', 'modifiers', 'text', 'seconds', 'x', 'y', 'button')
RECORD_FIELDS = ('kind', 'text', 'data', 'sources', 'supports', 'supersedes', 'applicability', 'program_id')
TOOL_ARGUMENTS = {
    'computer_input': ('actions', 'source_id'),
    'computer_observe': (),
    'computer_result': ('operation_id',),
    'computer_stop': (),
    'player_source': ('source_id',),
    'player_hint': ('text', 'source_ids'),
    'player_result': ('operation_id',),
    'player_handoff': ('ids', 'summary'),
    'player_memory_append': ('record',),
    'player_knowledge_read': ('id_or_title', 'by'),
    'player_knowledge_query': ('query',),
    'player_memory_read': ('record_id',),
    'player_memory_query': ('kind', 'limit', 'include_superseded'),
    'player_memory_context': ('ids', 'max_bytes'),
    'player_program_read': ('program_id',),
    'player_program_run': ('program_id', 'initial_state', 'interpretation', 'selection', 'max_steps', 'max_seconds'),
    'player_program_save': ('program',),
}
RESULT_FIELDS = ('schema', 'operation_id', 'kind', 'status', 'reason', 'id', 'error', 'submission')
NEVER = ('actor.json', 'route.json', 'mcp.json', 'mcp-template.json', 'host-process.json', 'frozen.json',
         'agenda.json', 'agenda-final.json', 'working-state.json', 'working-state-final.json',
         'working-state-provenance.json', 'working-state-commits', 'source-index.json',
         'driver-receipt.json', 'host-stderr.log', 'host.jsonl (raw)', 'custodian-*', 'native-*', 'viewer-*',
         'watch-*', 'receipt.json', 'started.json', 'ready.json', 'target.json', 'orderly-stop.json',
         'session.sqlite3 (raw)', 'manifest.json (raw run package)')
DROPPED = ('host request and response telemetry', 'contents returned by memory queries and player_result '
           '(the records themselves are in memory.json)', 'receipts and timing of native intents')
KEY_PATTERN = re.compile(rb'sk-[A-Za-z0-9_-]{16,}|Bearer [A-Za-z0-9._-]{16,}')
SECRET_FILES = ('actor.json', 'route.json', 'mcp.json', 'mcp-template.json', 'host-process.json')
GRANTS_NOTHING = ('actor_id', 'session', 'schema')


def _pick(value: dict, fields) -> dict:
    return {k: value[k] for k in fields if k in value}


def _action(value) -> dict | None:
    return _pick(value, ACTION_FIELDS) if isinstance(value, dict) else None


def history_mode(tool, arguments) -> str | None:
    by = arguments.get('by') if isinstance(arguments, dict) else None
    return by if tool == 'player_knowledge_read' and by in HISTORY_MODES else None


def history_summary(result, by: str) -> dict:
    """Close both raw MCP and already-redacted history results to the same metadata envelope."""
    summary = dict(version=None, by=by, record_count=0, more=False, outcome='error')
    if isinstance(result, dict) and not result.get('isError'):
        recorded = result.get('history')
        if not isinstance(recorded, dict):
            value = next((v for v in _result_values(result) if isinstance(v, dict)), result)
            records = value.get('records')
            if (value.get('schema') == 'player-knowledge/5' and value.get('resolution') == 'history'
                    and value.get('grants_authority') is False and value.get('resolved_from') is None
                    and isinstance(value.get('identity'), str) and isinstance(records, list)
                    and all(isinstance(record, dict) for record in records)):
                recorded = dict(version=value.get('version'), by=value.get('by'), record_count=len(records),
                                more=value.get('more'), outcome='ok')
        if isinstance(recorded, dict):
            version, count = recorded.get('version'), recorded.get('record_count')
            if (recorded.get('by') == by and recorded.get('outcome') == 'ok'
                    and (version is None or isinstance(version, str) and re.fullmatch(r'v[0-9]{1,16}', version))
                    and type(count) is int and 0 <= count <= 10 and type(recorded.get('more')) is bool):
                summary.update(version=version, record_count=count, more=recorded['more'], outcome='ok')
    return {'history': summary}


def _arguments(tool: str, arguments) -> dict:
    if not isinstance(arguments, dict):
        return {}
    if by := history_mode(tool, arguments):
        return {'by': by}
    kept = _pick(arguments, (*TOOL_ARGUMENTS.get(tool, ()), 'intent', 'cites') if tool in TOOL_ARGUMENTS else ())
    if 'actions' in kept:
        kept['actions'] = [a for a in map(_action, kept['actions'] or []) if a is not None]
    if 'record' in kept and isinstance(kept['record'], dict):
        kept['record'] = _pick(kept['record'], RECORD_FIELDS)
    if 'program' in kept and isinstance(kept['program'], dict):
        kept['program'] = _pick(kept['program'], ('code', 'reason', 'parent_id', 'record_ids', 'source_ids'))
    return kept


def _result_values(result):
    values = []
    parts = result.get('content') if isinstance(result, dict) else None
    for part in parts if isinstance(parts, list) else []:
        if isinstance(part, dict) and part.get('type') == 'text':
            try:
                values.append(json.loads(part['text']))
            except (ValueError, TypeError):
                continue
    # A computer result the model read short carries its full operation record beside the text; that record wins.
    if isinstance(result, dict) and isinstance(result.get('structuredContent'), dict):
        values.append(result['structuredContent'])
    return values


def _result(result) -> dict:
    """The outcome of a tool call: error flag plus allowlisted fields of its JSON text."""
    out = dict(error=bool(isinstance(result, dict) and result.get('isError')))
    for value in _result_values(result):
        if isinstance(value, dict):
            out.update(_pick(value, RESULT_FIELDS))
            source = value.get('source')
            if isinstance(source, dict) and isinstance(source.get('source_id'), str):
                out['source_id'] = source['source_id']
    return out


def _json(path: Path):
    if path.is_symlink():
        raise ProjectionError(f'{path}: symbolic link in sealed evidence')
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise ProjectionError(f'{path}: unreadable JSON') from exc


_LabelCheck = Literal['manifest-schema', 'manifest-session', 'supervisor-digest']


class _LabelEvidenceError(ValueError):
    def __init__(self, check: _LabelCheck, detail: str):
        super().__init__(detail)
        self.check = check


def _label_evidence(path: Path, limit: int, check: _LabelCheck) -> tuple[bytes, object]:
    try:
        if path.is_symlink() or not path.is_file():
            raise _LabelEvidenceError(check, f'{path.name} missing or unreadable')
        with path.open('rb') as stream:
            data = stream.read(limit + 1)
    except OSError as exc:
        raise _LabelEvidenceError(check, f'{path.name} unreadable') from exc
    if len(data) > limit:
        raise _LabelEvidenceError(check, f'{path.name} exceeds its byte bound')
    try:
        return data, strict_loads(data)
    except (ValueError, RecursionError) as exc:
        raise _LabelEvidenceError(check, f'{path.name} has invalid JSON') from exc


ARCHIVE_INDEX = Path(__file__).resolve().parents[2] / 'data' / 'evaluation' / 'archive-sessions.json'


@cache
def _archived_manifests() -> dict[str, str]:
    """Closed archive session -> manifest schema map, read directly to preserve trace/evaluation isolation."""
    if not ARCHIVE_INDEX.is_file():
        return {}
    data = strict_loads(ARCHIVE_INDEX.read_bytes())
    sessions = data.get('sessions') if isinstance(data, dict) else None
    if not isinstance(sessions, dict):
        return {}
    return {sid: row['versions']['manifest'] for sid, row in sessions.items()
            if isinstance(row, dict) and isinstance(row.get('versions'), dict)
            and isinstance(row['versions'].get('manifest'), str)}


def valid_context(value: object) -> bool:
    """A run's declared curator axes, shared by the package readers and exporter."""
    return (isinstance(value, dict) and len(value) <= 8
            and all(isinstance(key, str) and re.fullmatch(r'[a-z][a-z0-9_]{0,31}', key)
                    and key not in ('game', 'world', 'lineage') and isinstance(text, str)
                    and re.fullmatch(r'[ -~]{1,64}', text) for key, text in value.items()))


def _verified_labels(session: Path, session_id: str, *, offline_archive=False) -> dict:
    data, package = _label_evidence(session/'manifest.json', 1048576, 'manifest-schema')
    schema = package.get('schema') if isinstance(package, dict) else None
    if not isinstance(schema, str) or schema not in PACKAGE_LABELS:
        raise _LabelEvidenceError('manifest-schema', 'unsupported run package manifest schema')
    if package.get('session') != session_id:
        raise _LabelEvidenceError('manifest-session', 'manifest session differs from sealed session')
    indexed = _archived_manifests().get(session_id)
    if (schema == 'campaign-run/14' and not offline_archive
            or (schema != LIVE_PACKAGE_SCHEMA and schema != 'campaign-run/10' or indexed is not None)
            and indexed != schema):
        raise _LabelEvidenceError('manifest-schema', 'unsupported run package manifest schema')

    _, opening = _label_evidence(session/'watch-start.json', 65536, 'supervisor-digest')
    if not isinstance(opening, dict) or opening.get('schema') != 'campaign-watch-start/4':
        raise _LabelEvidenceError('supervisor-digest', 'unsupported supervisor launch record schema')
    if opening.get('session') != session_id:
        raise _LabelEvidenceError('supervisor-digest', 'supervisor launch record session differs from sealed session')
    if opening.get('manifest_sha256') != hashlib.sha256(data).hexdigest():
        raise _LabelEvidenceError('supervisor-digest', 'manifest SHA-256 differs from supervisor launch record')

    fields = PACKAGE_LABELS[schema]
    labels = package.get('labels')
    if not isinstance(labels, dict) or not all(field in labels for field in fields):
        raise _LabelEvidenceError('manifest-schema', 'run package manifest lacks its required labels')
    selected = _pick(labels, fields)
    for field in ('world', 'lineage'):
        value = selected.get(field)
        if value is not None and (not isinstance(value, str) or re.fullmatch(r'[ -~]{1,40}', value) is None):
            raise _LabelEvidenceError('manifest-schema', f'run package manifest has an invalid {field} label')
    admission = selected['admission']
    if admission is not None and (type(admission) is not int or not 1 <= admission <= 10000):
        raise _LabelEvidenceError('manifest-schema', 'run package manifest has an invalid admission position')
    if (selected['lineage'] is None) != (admission is None):
        raise _LabelEvidenceError('manifest-schema', 'run package manifest must label lineage and admission together')
    # Sealed /10 sessions retain their verified lineage with no world.
    if 'world' in fields and selected['lineage'] is not None and selected['world'] is None:
        raise _LabelEvidenceError('manifest-schema', 'run package manifest must label the world of a lineage')
    context = package.get('context') if schema in (LIVE_PACKAGE_SCHEMA, 'campaign-run/14', 'campaign-run/13') else {}
    if not valid_context(context):
        raise _LabelEvidenceError('manifest-schema', 'run package manifest has invalid context axes')
    return dict(selected, context=context)


def _session_labels(session: Path, session_id: str, *, offline_archive=False) -> dict:
    """Read only the label fields bound to this sealed session at launch."""
    labels = dict(world=None, lineage=None, admission=None, context={}, label_check=None, label_error=None)
    try:
        labels.update(_verified_labels(session, session_id, offline_archive=offline_archive))
    except _LabelEvidenceError as exc:
        labels.update(label_check=exc.check, label_error=str(exc))
    return labels


def _copy(source: Path, dest: Path) -> None:
    if source.is_symlink():
        raise ProjectionError(f'{source}: symbolic link in sealed evidence')
    shutil.copyfile(source, dest)


def _write_jsonl(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w') as stream:
        for row in rows:
            stream.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + '\n')


SECRET_KEY = re.compile(r'token|key|secret|auth|password|credential|url|endpoint', re.IGNORECASE)


def _secrets(session: Path) -> set[bytes]:
    """Every value the guard must not find: custody tokens, custodian URLs, routes, keys.

    Values under credential- or address-like keys, and any URL anywhere, in the session's
    custody, route, MCP and process files. Identities the projection keeps by design (session
    and actor IDs) are excluded, so the guard does not fire on its own citations.
    """
    found: set[bytes] = set()
    for name in SECRET_FILES:
        for path in session.glob(f'actors/*/{name}'):
            try:
                stack = [(None, json.loads(path.read_text()))]
            except (OSError, ValueError):
                continue
            while stack:
                key, item = stack.pop()
                if isinstance(item, dict):
                    stack.extend((k, v) for k, v in item.items() if k not in GRANTS_NOTHING)
                elif isinstance(item, list):
                    stack.extend((key, v) for v in item)
                elif isinstance(item, str) and len(item) >= 8 and (
                        '://' in item or (key is not None and SECRET_KEY.search(key))):
                    found.add(item.encode())
    try:
        with sealed(session/'session.sqlite3') as db:
            keep = {json.loads(dict(db.execute('SELECT key, value FROM metadata'))['session'])}
            keep |= {row[0] for row in db.execute('SELECT id FROM actors')}
    except (SealedStoreError, sqlite3.Error, ValueError, KeyError):
        keep = set()
    return {s for s in found if s.decode() not in keep}


def _steps(session: Path, session_id: str) -> tuple[dict[str, list[dict]], dict[str, dict]]:
    frame_id = re.compile(re.escape(session_id) + r'-([0-9]+)')
    try:
        with sealed(session/'session.sqlite3') as db:
            sources = {sid: json.loads(meta) for sid, meta in db.execute('SELECT id, metadata FROM sources')}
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
                operation_id=op_id, actor_id=actor, kind=kind, created_wall=wall, status=status, frame=None,
                actions=[a for a in map(_action, actions if isinstance(actions, list) else []) if a is not None])
        if source and (step['frame'] is None
                       or int(frame_id.fullmatch(source)[1]) > int(frame_id.fullmatch(step['frame'])[1])):
            step['frame'] = source
    per_actor: dict[str, list[dict]] = {}
    for step in by_operation.values():
        per_actor.setdefault(step['actor_id'], []).append(step)
    for steps in per_actor.values():
        steps.sort(key=lambda s: (s['created_wall'], s['operation_id']))
        for seq, step in enumerate(steps, 1):
            step['seq'] = seq
    return per_actor, sources


def _private_event(event: dict, private_calls: set[tuple[object, object]], reflections: set[str]) -> bool:
    """Drop private lifecycle events and all traffic for a reflection attempt."""
    kind = event.get('type')
    if kind in PRIVATE_EVENTS or event.get('purpose') == 'reflection' or event.get('request_id') in reflections:
        return True
    if kind in ('tool-start', 'tool-result', 'tool-refused'):
        call = (event.get('request_id'), event.get('tool_call_id'))
        if event.get('tool') in PRIVATE_TOOLS:
            if kind == 'tool-start':
                private_calls.add(call)
            return True
        return call in private_calls
    return False


def _tools(host: Path) -> list[dict]:
    if not host.is_file():
        return []
    if host.is_symlink():
        raise ProjectionError(f'{host}: symbolic link in sealed evidence')
    starts, calls, private_calls, reflections = {}, [], set(), set()
    current = False
    for number, line in enumerate(host.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError as exc:
            raise ProjectionError(f'{host}:{number}: unreadable event') from exc
        if event.get('type') == 'host-start':
            current = event.get('telemetry_version') == 14
        if (event.get('type') == 'request-start' and event.get('purpose') == 'reflection'
                and isinstance(event.get('request_id'), str)):
            reflections.add(event['request_id'])
        if _private_event(event, private_calls, reflections):
            continue
        kind = event.get('type')
        if kind == 'tool-start':
            if current and event.get('tool') == 'player_handoff' and isinstance(event.get('arguments'), dict):
                event['arguments'].pop('summary', None)
            starts[event.get('tool_call_id')] = event
        elif kind in ('tool-result', 'tool-refused'):
            start = starts.pop(event.get('tool_call_id'), {})
            tool = event.get('tool') or start.get('tool')
            outcome = _result(event.get('result')) if kind == 'tool-result' else dict(
                refused=True, reason=event.get('reason') if isinstance(event.get('reason'), str) else None)
            if by := history_mode(tool, start.get('arguments')):
                outcome = history_summary(event.get('result'), by)
            calls.append(dict(tool=tool, wall_time=event.get('wall_time'),
                              arguments=_arguments(tool, start.get('arguments')), outcome=outcome))
    for start in starts.values():  # started but never answered
        calls.append(dict(tool=start.get('tool'), wall_time=start.get('wall_time'),
                          arguments=_arguments(start.get('tool'), start.get('arguments')),
                          outcome=dict(unfinished=True)))
    return calls


def _project_into(sessions: list[Path], out: Path, memory: Path | None, journal: Path | None, *, offline_archive: bool) -> dict:
    (out/'frames').mkdir(parents=True)
    hashes: dict[str, str] = {}

    def record_file(path: Path):
        hashes[str(path.relative_to(out))] = hashlib.sha256(path.read_bytes()).hexdigest()

    if len({s.name for s in sessions}) != len(sessions):
        raise ProjectionError('Two sessions share a name')
    projected = []
    session_ids, current_actors = set(), set()
    for session in sessions:
        try:
            with sealed(session/'session.sqlite3') as db:
                session_id = json.loads(dict(db.execute('SELECT key, value FROM metadata'))['session'])
        except (SealedStoreError, sqlite3.Error, ValueError, KeyError) as exc:
            raise ProjectionError(f'{session}: unreadable session identity') from exc
        if session_id in session_ids:
            raise ProjectionError('Two session directories share a sealed identifier')
        session_ids.add(session_id)
        try:
            _, package = _label_evidence(session/'manifest.json', 1048576, 'manifest-schema')
        except _LabelEvidenceError:
            package = None
        schema = package.get('schema') if isinstance(package, dict) else None
        version = re.fullmatch(r'campaign-run/([0-9]{1,4})', schema) if isinstance(schema, str) else None
        if not offline_archive and version and int(version[1]) < int(LIVE_PACKAGE_SCHEMA.partition('/')[2]):
            raise ProjectionError(f'{session / "manifest.json"}: obsolete {schema}; expected {LIVE_PACKAGE_SCHEMA}')
        if not offline_archive and session_id in _archived_manifests():
            raise ProjectionError(f'{session}: sealed session {session_id} requires explicit offline archive projection')
        current = schema == LIVE_PACKAGE_SCHEMA
        per_actor, sources = _steps(session, session_id)
        actors = []
        for directory in sorted(p for p in (session/'actors').iterdir() if p.is_dir() and not p.is_symlink()):
            if not (directory/'frozen.json').is_file():
                raise ProjectionError(f'{directory}: no frozen inputs, so the actor cannot be identified')
            actor_id = _json(directory/'frozen.json').get('actor_id')
            steps = per_actor.get(actor_id, [])
            target = out/session.name/directory.name
            target.mkdir(parents=True)
            frames = 0
            for step in steps:
                sid = step['frame']
                if sid is None or (out/'frames'/f'{sid}.png').exists():
                    continue
                png, meta = session/'sources'/f'{sid}.png', sources.get(sid)
                if png.is_symlink() or not png.is_file() or meta is None:
                    step['frame'] = None  # referenced but not sealed: never invent one
                    continue
                if hashlib.sha256(png.read_bytes()).hexdigest() != meta.get('sha256'):
                    raise ProjectionError(f'{png}: SHA-256 differs from sealed metadata')
                _copy(png, out/'frames'/f'{sid}.png')
                record_file(out/'frames'/f'{sid}.png')
                frames += 1
            _write_jsonl(target/'steps.jsonl', ({k: s[k] for k in ('seq', 'operation_id', 'kind', 'created_wall',
                                                                    'actions', 'status', 'frame')} for s in steps))
            record_file(target/'steps.jsonl')
            tools = _tools(directory/'host.jsonl')
            _write_jsonl(target/'tools.jsonl', tools)
            record_file(target/'tools.jsonl')
            for name, out_name in (('prompt.txt', 'received.txt'), ('context.txt', 'guide.txt'),
                                   ('player-final.txt', 'final.txt')):
                if (directory/name).is_file() or (directory/name).is_symlink():
                    _copy(directory/name, target/out_name)
                    record_file(target/out_name)
            actors.append(dict(directory=directory.name, actor_id=actor_id, steps=len(steps), frames=frames,
                               tool_calls=len(tools)))
        labels = _session_labels(session, session_id, offline_archive=offline_archive)
        if current:
            current_actors.update(actor['actor_id'] for actor in actors)
        handoffs = []
        for path in sorted((session/'contexts').glob('*.json')) if (session/'contexts').is_dir() else []:
            kept = _pick(_json(path), ('schema', 'context_id', 'session', 'actor_id', 'summary', 'knowledge',
                                       'created_wall', 'grants_authority', 'summary_is_hint'))
            if current:
                kept.pop('summary', None)
            target = out/session.name/'handoffs'/f'{path.stem}.json'
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(kept, sort_keys=True, ensure_ascii=False, indent=1))
            record_file(target)
            handoffs.append(path.stem)
        projected.append(dict(name=session.name, session_id=session_id, actors=actors, handoffs=handoffs,
                              **labels))
    if memory is not None:
        try:
            store = memory_reader.read(memory)
        except memory_reader.StoreError as exc:
            raise ProjectionError(str(exc)) from exc
        (out/'memory.json').write_text(json.dumps(store, sort_keys=True, ensure_ascii=False, indent=1))
        record_file(out/'memory.json')
    if journal is not None:
        try:
            store = journal_reader.read(journal)
        except journal_reader.StoreError as exc:
            raise ProjectionError(str(exc)) from exc
        store['calls'] = [call for call in store['calls'] if call['tool'] not in PRIVATE_TOOLS]
        for call in store['calls']:
            call['arguments'] = _arguments(call['tool'], call['arguments'])
            if call['tool'] == 'player_handoff' and call['actor_id'] in current_actors:
                call['arguments'].pop('summary', None)
        (out/'journal.json').write_text(json.dumps(store, sort_keys=True, ensure_ascii=False, indent=1))
        record_file(out/'journal.json')
    manifest = dict(schema=SCHEMA, sessions=projected, files=hashes, never_projected=list(NEVER),
                    dropped=list(DROPPED), secret_guard='passed',
                    emissions='public intent/cites included where recorded; private model reasoning is not projected',
                    hints='journal.json and tool calls' if journal is not None else 'tool calls only')
    (out/'manifest.json').write_text(json.dumps(manifest, sort_keys=True, indent=1))
    return manifest


def guard(out: Path, secrets: set[bytes]) -> None:
    """Fail closed: raise if any written byte carries a known secret or a key-like string."""
    for path in sorted(p for p in out.rglob('*') if p.is_file()):
        data = path.read_bytes()
        if any(secret in data for secret in secrets) or KEY_PATTERN.search(data):
            raise ProjectionError(f'Secret guard: {path.relative_to(out)} carries a custody, route or key value; '
                                  'nothing was projected')


def project(sessions: list[Path], out: Path, *, memory: Path | None = None, journal: Path | None = None,
            offline_archive: bool = False) -> dict:
    """Project sealed sessions into `out` (which must not exist). Returns the manifest."""
    if memory is not None and journal is not None:
        raise ProjectionError('select either historical memory or current journal')
    if out.exists():
        raise ProjectionError(f'{out}: projection target must not exist')
    partial = out.with_name(f'.{out.name}.partial-{uuid.uuid4().hex[:8]}')
    try:
        manifest = _project_into(sessions, partial, memory, journal, offline_archive=offline_archive)
        guard(partial, set().union(*(_secrets(s) for s in sessions)) if sessions else set())
        partial.rename(out)
        return manifest
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)
        raise
