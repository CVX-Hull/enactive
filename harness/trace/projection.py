"""Allowlisted projection of sealed session stores into a curator `trace/` (#452).

The projection copies what the actor saw and did, with verified session labels. Each structured field
is named here; a session directory is never copied wholesale. Never projected: custody
tokens (`actor.json`), routes and provider settings (`route.json`), MCP and host
configuration, process records, custodian, viewer and watch files, receipts and logs.
Identities that grant nothing (session, actor and operation IDs) are kept, because they are
how frames and steps are cited. Frames are copied byte for byte after their SHA-256 matches
the sealed source metadata.

Some channels are free text the actor or a service wrote: its report, handoff knowledge,
journal records and error reasons. An allowlist cannot vet free text, so every
projection ends with a **fail-closed secret guard**: the written bytes are scanned for every
value of the sessions' custody and route files and for key-like patterns. On any hit,
nothing is published. The projection is built in a sibling directory and renamed into place
only when complete, so a failure never leaves a partial `trace/`.

Layout written under `out`:
  manifest.json                          trace-projection/4: session labels and projected file hashes
  frames/<source_id>.png                 frames, verified
  <session>/<actor>/steps.jsonl          operations in canonical `seq` order: kind, input actions, status, frame, frame_state
  <session>/<actor>/tools.jsonl          tool calls: name, allowlisted arguments, outcome
  <session>/<actor>/received.txt         the actor's prompt (`prompt.txt`, the public-file allowlist below)
  <session>/<actor>/guide.txt            the working guide it was given
  <session>/<actor>/final.txt            its final report, when one exists
  <session>/handoffs/<context_id>.json   sealed handoff packets
  journal.json                           sealed player-journal/3 public data, without image bytes

The manifest records which optional journal was included and what the projection drops.

**Public-file allowlist.** Only `PUBLIC_ACTOR_FILES` are copied from an actor directory (`prompt.txt` as
`received.txt`, `context.txt` as `guide.txt`, `player-final.txt` as `final.txt`). The private
`operational-notes.json`, its rendered parts and every other manifest entry are never copied, and the
guard also scans the output for the notes' own text, so a copy through any other channel fails closed.
Private Notes phrases of any length are redacted from player-written prose (tool arguments, step input
text, hints and the final report `final.txt`); the received prompt and guide are copied verbatim, and
Notes text in them fails the guard.

**Ordering and identity.** Operations are read and numbered by the store's canonical `operations.seq`
(never a wall clock; a step's `seq` is that number), actors are the numeric `actor-<N>` directories,
and only `computer-session/2` stores (`PRAGMA user_version = 2`) are read: a `/1` store belongs to
`harness/historical/`. A frame whose source row is `evicted`, or whose file cannot be read, is never
projected: its step carries `frame: null` and `frame_state` `evicted` or `missing` and `frame_source` still names the source.
"""
from __future__ import annotations

from fnmatch import fnmatchcase
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
from typing import Literal
import uuid

from harness.contracts import (CAMPAIGN_RUN as LIVE_PACKAGE_SCHEMA, PLAYER_HOST, PLAYER_HOST_INPUTS, PLAYER_HOST_TELEMETRY,
                               PLAYER_KNOWLEDGE, PLAYER_SOURCE_READ, valid_world_label)
from harness.jsonio import strict_loads
from harness.watch_terminal import is_hex64, list_actor_dirs, validate_watch_start

from . import journal_reader
from .manifest import ProjectionError, SCHEMA
from .stores import STAGED_SCHEMA, STAGED_USER_VERSION, STORE_SCHEMA, STORE_USER_VERSION, SealedStoreError, sealed

LIVE_HOST = (PLAYER_HOST, PLAYER_HOST_TELEMETRY)
HISTORY_MODES = ('history_id', 'history_key', 'history_topic')
PRIVATE_TOOLS = ('update_plan',)
#: Restricted plan audit telemetry: commits and the exact host-authored tail notices (with any fenced plan data).
#: Neither reaches the curator.
PRIVATE_EVENTS = ('working-state-commit', 'tail-notice')

PACKAGE_LABELS = ('world', 'lineage')
PUBLIC_ACTOR_FILES = (('prompt.txt', 'received.txt'), ('context.txt', 'guide.txt'), ('player-final.txt', 'final.txt'))
#: Public actor files the player wrote: free prose, so private Notes phrases in them are redacted like any other
#: prose. The other public files are inputs the harness gave the actor; Notes text there fails the guard closed.
PLAYER_PROSE_FILES = frozenset(('final.txt',))
NOTES_FILES = ('operational-notes.json',)
NOTES_GUARD = 'private-notes-guard.json'  # guard input in the private staging directory only
#: Fields whose values are free prose a player wrote, at any depth (a tool call's or hint's `text` and `intent`, a
#: knowledge `query` or title, and the typed `text` of an input action).
PROSE_FIELDS = frozenset(('text', 'intent', 'query', 'id_or_title'))
NOTES_TEXT_FIELDS = frozenset(('statement', 'condition', 'text', 'rationale', 'title', 'notes',
                               'precondition', 'guidance', 'root_cause', 'predicted_vs_observed', 'detail'))
HANDOFF_FIELDS = ('schema', 'context_id', 'session', 'actor_id', 'knowledge', 'created_wall',
                  'grants_authority', 'summary_is_hint')
ACTION_FIELDS = ('type', 'key', 'modifiers', 'text', 'seconds', 'x', 'y', 'button')
TOOL_ARGUMENTS = {
    'computer_input': ('actions', 'source_id'),
    'computer_observe': (),
    'computer_result': ('operation_id',),
    'computer_stop': (),
    'player_source': ('source_id',),
    'player_hint': ('text', 'source_ids', 'about', 'kind'),
    'player_result': ('operation_id',),
    'player_handoff': ('ids',),
    'player_knowledge_read': ('id_or_title', 'by'),
    'player_knowledge_query': ('query',),
}
RESULT_FIELDS = ('schema', 'operation_id', 'kind', 'status', 'reason', 'id', 'error', 'submission')
EXCLUDED_EVIDENCE = ('memorial*', 'save*', '*.sav', 'evaluation*', 'evaluations/', 'harness/evaluation/**')
NEVER = (*EXCLUDED_EVIDENCE, 'actor.json', 'route.json', 'mcp.json', 'mcp-template.json', 'host-process.json', 'frozen.json',
         'working-state.json', 'working-state-final.json',
         'working-state-provenance.json', 'working-state-commits', 'source-index.json',
         'driver-receipt.json', 'host-stderr.log', 'host.jsonl (raw)', 'custodian-*', 'native-*', 'viewer-*',
         'watch-*', 'operational-notes.json', 'operational-notes-*', 'notes-head.json', 'receipt.json', 'started.json', 'ready.json', 'target.json', 'orderly-stop.json',
         'session.sqlite3 (raw)', 'manifest.json (raw run package)')
DROPPED = ('host request and response telemetry', 'contents returned by player_result',
           'receipts and timing of native intents')
KEY_PATTERN = re.compile(rb'sk-[A-Za-z0-9_-]{16,}|Bearer [A-Za-z0-9._-]{16,}')
SECRET_FILES = ('actor.json', 'route.json', 'mcp.json', 'mcp-template.json', 'host-process.json')
GRANTS_NOTHING = ('actor_id', 'session', 'schema')


def excluded_evidence(path: Path) -> bool:
    return any(fnmatchcase(part.lower(), pattern) for part in path.parts
               for pattern in EXCLUDED_EVIDENCE if '/' not in pattern)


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
            value = next((v for v in tool_result_values(result) if isinstance(v, dict)), result)
            records = value.get('records')
            if (value.get('schema') == PLAYER_KNOWLEDGE and value.get('resolution') == 'history'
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
    return kept


def tool_result_values(result):
    """Read JSON text values followed by the structured operation record when present."""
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


def tool_result(result, tool=None, *, current=True) -> dict:
    """Project a tool call's error flag and allowlisted result fields. On a current trace a `player_source` result
    must carry the current `player-source-read` version; older versions are read only by historical inspection."""
    out = dict(error=bool(isinstance(result, dict) and result.get('isError')))
    for value in tool_result_values(result):
        if current and tool == 'player_source' and isinstance(value, dict):
            schema = value.get('schema')
            if isinstance(schema, str) and schema.startswith('player-source-read/') and schema != PLAYER_SOURCE_READ:
                raise ProjectionError(f'unsupported source read {schema!r}; expected {PLAYER_SOURCE_READ}')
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


def valid_context(value: object) -> bool:
    """A run's declared curator axes, shared by the package readers and exporter."""
    return (isinstance(value, dict) and len(value) <= 8
            and all(isinstance(key, str) and re.fullmatch(r'[a-z][a-z0-9_]{0,31}', key)
                    and key not in ('game', 'world', 'lineage') and isinstance(text, str)
                    and re.fullmatch(r'[ -~]{1,64}', text) for key, text in value.items()))


def _verified_labels(session: Path, session_id: str, *, package_schema=LIVE_PACKAGE_SCHEMA, fields=PACKAGE_LABELS, context_required=True) -> dict:
    data, package = _label_evidence(session/'manifest.json', 1048576, 'manifest-schema')
    schema = package.get('schema') if isinstance(package, dict) else None
    if schema != package_schema:
        raise _LabelEvidenceError('manifest-schema', 'unsupported run package manifest schema')
    if package.get('session') != session_id:
        raise _LabelEvidenceError('manifest-session', 'manifest session differs from sealed session')
    _, opening = _label_evidence(session/'watch-start.json', 65536, 'supervisor-digest')
    try:
        opening = validate_watch_start(opening)
    except ValueError as exc:
        raise _LabelEvidenceError('supervisor-digest', f'unsupported supervisor launch record: {exc}') from exc
    if opening.get('session') != session_id:
        raise _LabelEvidenceError('supervisor-digest', 'supervisor launch record session differs from sealed session')
    if opening.get('manifest_sha256') != hashlib.sha256(data).hexdigest():
        raise _LabelEvidenceError('supervisor-digest', 'manifest SHA-256 differs from supervisor launch record')

    labels = package.get('labels')
    if not isinstance(labels, dict) or set(labels) != set(fields):
        raise _LabelEvidenceError('manifest-schema', 'run package manifest lacks its required labels')
    selected = _pick(labels, fields)
    for field in ('world', 'lineage'):
        value = selected.get(field)
        if value is not None and not valid_world_label(value):
            raise _LabelEvidenceError('manifest-schema', f'run package manifest has an invalid {field} label')
    if 'world' in fields and selected['lineage'] is not None and selected['world'] is None:
        raise _LabelEvidenceError('manifest-schema', 'run package manifest must label the world of a lineage')
    context = package.get('context') if context_required else {}
    if not valid_context(context):
        raise _LabelEvidenceError('manifest-schema', 'run package manifest has invalid context axes')
    binding = package.get('lineage')
    parent = binding.get('parent_checkpoint_sha256') if isinstance(binding, dict) else None
    if parent is not None and not is_hex64(parent):
        raise _LabelEvidenceError('manifest-schema', 'run package manifest has an invalid parent checkpoint digest')
    return dict(selected, parent_checkpoint_sha256=parent, context=context)


def _session_labels(session: Path, session_id: str, *, package_schema=LIVE_PACKAGE_SCHEMA, fields=PACKAGE_LABELS, context_required=True) -> dict:
    """Read only the label fields bound to this sealed session at launch."""
    labels = dict(world=None, lineage=None, parent_checkpoint_sha256=None, context={}, label_check=None, label_error=None)
    try:
        labels.update(_verified_labels(session, session_id, package_schema=package_schema, fields=fields, context_required=context_required))
    except _LabelEvidenceError as exc:
        labels.update(label_check=exc.check, label_error=str(exc))
    return labels


def verified_world(labels: object) -> str | None:
    """Return the world from a successfully verified session label record."""
    if not isinstance(labels, dict) or 'label_check' not in labels or labels['label_check'] is not None:
        return None
    world = labels.get('world')
    return world if valid_world_label(world) else None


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


def notes_text(document) -> set[str]:
    """Collect Notes prose by field. Anchors, labels and provenance identifiers are public."""
    found = set()
    stack = [(None, document)]
    while stack:
        field, value = stack.pop()
        if isinstance(value, dict):
            stack.extend(value.items())
        elif isinstance(value, list):
            stack.extend((field, item) for item in value)
        elif field in NOTES_TEXT_FIELDS and isinstance(value, str) and value.strip():
            found.add(value)
    return found


def _notes_guard(session: Path) -> set[str]:
    found = set()
    directories = [session, session/'contexts', *session.glob('actors/*')]
    for directory in directories:
        for name in NOTES_FILES:
            path = directory/name
            if path.exists() or path.is_symlink():
                found.update(notes_text(_json(path)))
        path = directory/NOTES_GUARD
        if path.exists() or path.is_symlink():
            values = _json(path)
            if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
                raise ProjectionError(f'{path}: invalid private Notes guard')
            found.update(values)
    return found


def notes_pattern(private: set[str]) -> re.Pattern | None:
    """One pattern that finds any private Notes text, whatever its length, as a whole phrase: not inside a longer
    word, so a short Note such as `Turn left` is found in prose without matching identifiers that merely contain it."""
    texts = sorted({text.strip() for text in private if text.strip()}, key=len, reverse=True)
    if not texts:
        return None
    return re.compile(r'(?<!\w)(?:' + '|'.join(map(re.escape, texts)) + r')(?!\w)')


def _notes_replacement(pattern: re.Pattern | None) -> str:
    replacement = '[redacted]'
    suffix = 0
    # A single word in the fallback can match only a whole Note, so a finite pattern cannot exhaust the choices.
    while pattern is not None and pattern.search(replacement):
        replacement = f'r{suffix}'
        suffix += 1
    return replacement


def redact_notes(value, pattern: re.Pattern | None, replacement: str, *, prose: bool = False):
    """Field-aware redaction: every string at any depth under a prose field (`PROSE_FIELDS`), such as the `text` of a
    nested `actions[]` entry, is replaced when it carries private Notes text; identifiers outside prose fields
    (`source_id`, `operation_id`, `session`, labels) are kept as recorded."""
    if pattern is None:
        return value
    if isinstance(value, dict):
        return {key: redact_notes(item, pattern, replacement, prose=prose or key in PROSE_FIELDS) for key, item in value.items()}
    if isinstance(value, list):
        return [redact_notes(item, pattern, replacement, prose=prose) for item in value]
    if prose and isinstance(value, str) and pattern.search(value):
        return replacement
    return value


def _prose_leak(value, pattern: re.Pattern, *, prose: bool = False) -> bool:
    if isinstance(value, dict):
        return any(_prose_leak(item, pattern, prose=prose or key in PROSE_FIELDS) for key, item in value.items())
    if isinstance(value, list):
        return any(_prose_leak(item, pattern, prose=prose) for item in value)
    return prose and isinstance(value, str) and pattern.search(value) is not None


def _copy_prose(source: Path, dest: Path, pattern: re.Pattern | None, replacement: str) -> None:
    """Copy a player-written plain-text file with every private Notes phrase, of any length, replaced in place."""
    if source.is_symlink():
        raise ProjectionError(f'{source}: symbolic link in sealed evidence')
    with source.open(newline='') as stream:
        text = stream.read()
    with dest.open('w', newline='') as stream:
        stream.write(text if pattern is None else pattern.sub(replacement, text))


def notes_guard(out: Path, pattern: re.Pattern | None) -> None:
    """Fail closed when any projected JSON document still carries private Notes text, of any length, in a prose
    field, or any projected plain-text file (all prose) carries it anywhere. The byte guard covers long Notes text
    everywhere; this covers short Notes where prose is written."""
    if pattern is None:
        return
    for path in sorted(p for p in out.rglob('*') if p.is_file() and p.suffix in ('.json', '.jsonl', '.txt')):
        if path.suffix == '.txt':
            with path.open(newline='') as stream:
                if pattern.search(stream.read()):
                    raise ProjectionError(f'Secret guard: {path.relative_to(out)} carries private Notes text; nothing was projected')
            continue
        text = path.read_text()
        documents = [json.loads(line) for line in text.splitlines() if line.strip()] if path.suffix == '.jsonl' else [
            json.loads(text)]
        if any(_prose_leak(document, pattern) for document in documents):
            raise ProjectionError(f'Secret guard: {path.relative_to(out)} carries private Notes text; nothing was projected')


def _steps(session: Path, session_id: str) -> tuple[dict[str, list[dict]], dict[str, dict]]:
    frame_id = re.compile(re.escape(session_id) + r'-([0-9]+)')
    try:
        with sealed(session/'session.sqlite3') as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            schema = json.loads(dict(db.execute('SELECT key, value FROM metadata')).get('schema', 'null'))
            if (version, schema) not in ((STORE_USER_VERSION, STORE_SCHEMA), (STAGED_USER_VERSION, STAGED_SCHEMA)):
                raise ProjectionError(f'{session}: unsupported store {schema!r} (user_version {version}); '
                                      f'expected {STORE_SCHEMA}')
            sources = {sid: dict(json.loads(meta), state=state)
                       for sid, meta, state in db.execute('SELECT id, metadata, state FROM sources')}
            rows = db.execute(
                'SELECT o.seq, o.id, o.actor, o.kind, o.created_wall, o.input_json, o.final_json, '
                'COALESCE(c.source, n.source) FROM operations o '
                'LEFT JOIN native_intents n ON n.operation = o.id LEFT JOIN collections c ON c.native_id = n.id '
                'ORDER BY o.seq, n.id').fetchall()
    except (SealedStoreError, sqlite3.Error, ValueError) as exc:
        raise ProjectionError(f'{session}: unreadable session store: {exc}') from exc
    by_operation: dict[str, dict] = {}
    for seq, op_id, actor, kind, wall, payload, final, source in rows:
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
                seq=seq, operation_id=op_id, actor_id=actor, kind=kind, created_wall=wall, status=status, frame=None,
                frame_state=None, frame_source=None, sources=[],
                actions=[a for a in map(_action, actions if isinstance(actions, list) else []) if a is not None])
        if source:
            step['sources'].append(source)
        if source and (step['frame'] is None
                       or int(frame_id.fullmatch(source)[1]) > int(frame_id.fullmatch(step['frame'])[1])):
            step['frame'] = step['frame_source'] = source
    per_actor: dict[str, list[dict]] = {}
    for step in sorted(by_operation.values(), key=lambda s: s['seq']):
        per_actor.setdefault(step['actor_id'], []).append(step)
    return per_actor, sources


def _private_event(event: dict, private_calls: set[tuple[object, object]]) -> bool:
    """Drop plan updates, their results, and private plan telemetry."""
    kind = event.get('type')
    if kind in PRIVATE_EVENTS:
        return True
    if kind in ('tool-start', 'tool-result', 'tool-refused'):
        call = (event.get('request_id'), event.get('tool_call_id'))
        if event.get('tool') in PRIVATE_TOOLS:
            if kind == 'tool-start':
                private_calls.add(call)
            return True
        return call in private_calls
    return False


def _tools(host: Path, expected=LIVE_HOST, arguments=_arguments, *, omit_event=None) -> list[dict]:
    if not host.is_file():
        return []
    if host.is_symlink():
        raise ProjectionError(f'{host}: symbolic link in sealed evidence')
    starts, calls, private_calls = {}, [], set()
    header_read = False
    for number, line in enumerate(host.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError as exc:
            raise ProjectionError(f'{host}:{number}: unreadable event') from exc
        if not isinstance(event, dict):
            raise ProjectionError(f'{host}:{number}: expected an event object')
        if not header_read or event.get('type') == 'host-start':
            if header_read or event.get('type') != 'host-start':
                raise ProjectionError(f'{host}:{number}: expected a single leading host-start event')
            found = event.get('schema'), event.get('telemetry_version')
            if type(found[1]) is not int or found != expected:
                raise ProjectionError(f'{host}:{number}: unsupported host trace version {found!r}; expected {expected!r}')
            header_read = True
        if omit_event is not None and omit_event(event):
            continue
        if _private_event(event, private_calls):
            continue
        kind = event.get('type')
        if kind == 'tool-start':
            starts[event.get('tool_call_id')] = event
        elif kind in ('tool-result', 'tool-refused'):
            start = starts.pop(event.get('tool_call_id'), {})
            tool = event.get('tool') or start.get('tool')
            try:
                outcome = tool_result(event.get('result'), tool, current=expected == LIVE_HOST) if kind == 'tool-result' \
                    else dict(refused=True, reason=event.get('reason') if isinstance(event.get('reason'), str) else None)
            except ProjectionError as exc:
                raise ProjectionError(f'{host}:{number}: {exc}') from exc
            if by := history_mode(tool, start.get('arguments')):
                outcome = history_summary(event.get('result'), by)
            calls.append(dict(tool=tool, wall_time=event.get('wall_time'),
                              arguments=arguments(tool, start.get('arguments')), outcome=outcome))
    for start in starts.values():  # started but never answered
        calls.append(dict(tool=start.get('tool'), wall_time=start.get('wall_time'),
                          arguments=arguments(start.get('tool'), start.get('arguments')),
                          outcome=dict(unfinished=True)))
    return calls


def _project_into(sessions: list[Path], out: Path, journal: Path | None, *, private_notes, all_notes_pattern,
                  package_contract, write_artifacts, read_steps, read_actors, read_labels, read_journal) -> dict:
    (out/'frames').mkdir(parents=True)
    hashes: dict[str, str] = {}
    replacement = _notes_replacement(all_notes_pattern)

    def record_file(path: Path):
        relative = path.relative_to(out)
        if excluded_evidence(relative):
            raise ProjectionError(f'excluded evidence in projection: {relative}')
        hashes[str(relative)] = hashlib.sha256(path.read_bytes()).hexdigest()

    if len({s.name for s in sessions}) != len(sessions):
        raise ProjectionError('Two sessions share a name')
    projected = []
    session_ids = set()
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
        fields, context_required, host, arguments, handoff_fields, omit_event = package_contract(session, session_id, package)
        per_actor, sources = read_steps(session, session_id)
        actors = []
        try:
            actor_names = read_actors(session)
        except ValueError as exc:
            raise ProjectionError(f'{session}: {exc}') from exc
        for entry in actor_names:
            source_name, projected_name = entry if isinstance(entry, tuple) else (entry, entry)
            directory = session/'actors'/source_name
            if not (directory/'frozen.json').is_file():
                raise ProjectionError(f'{directory}: no frozen inputs, so the actor cannot be identified')
            frozen = _json(directory/'frozen.json')
            if host == LIVE_HOST:
                if (not isinstance(frozen, dict) or frozen.get('schema') != PLAYER_HOST_INPUTS
                        or not isinstance(frozen.get('files'), dict)
                        or not is_hex64(frozen['files'].get('opening.txt'))):
                    raise ProjectionError(f'{directory}/frozen.json: expected current {PLAYER_HOST_INPUTS} with opening.txt binding')
            actor_id = frozen.get('actor_id')
            steps = per_actor.get(actor_id, [])
            target = out/session.name/projected_name
            target.mkdir(parents=True)
            frames = 0
            for step in steps:
                sid = step['frame']
                if sid is None or (out/'frames'/f'{sid}.png').exists():
                    continue
                png, meta = session/'sources'/f'{sid}.png', sources.get(sid)
                if meta is not None and meta['state'] == 'evicted':
                    step['frame'], step['frame_state'] = None, 'evicted'  # a tombstone: never covered
                    continue
                if png.is_symlink() or not png.is_file() or meta is None:
                    step['frame'], step['frame_state'] = None, 'missing'  # referenced but not sealed: never invent one
                    continue
                if hashlib.sha256(png.read_bytes()).hexdigest() != meta.get('sha256'):
                    raise ProjectionError(f'{png}: SHA-256 differs from sealed metadata')
                _copy(png, out/'frames'/f'{sid}.png')
                record_file(out/'frames'/f'{sid}.png')
                frames += 1
            for step in steps:
                if step['frame'] is not None:
                    step['frame_state'] = 'present'
                    for source in step.get('sources', ()):
                        meta = sources.get(source)
                        path = session/'sources'/f'{source}.png'
                        if meta is None or meta['state'] == 'evicted' or path.is_symlink() or not path.is_file():
                            step['unverified_frame'] = True
                            break
            pattern = notes_pattern(private_notes[session])
            _write_jsonl(target/'steps.jsonl', ({k: redact_notes(s[k], pattern, replacement) if k == 'actions' else s[k]
                                                 for k in ('seq', 'operation_id', 'kind', 'created_wall',
                                                           'actions', 'status', 'frame', 'frame_state',
                                                           'frame_source', 'unverified_frame') if k in s}
                                                for s in steps))
            record_file(target/'steps.jsonl')
            tools = _tools(directory/'host.jsonl', host, arguments, omit_event=omit_event)
            for call in tools:
                call['arguments'] = redact_notes(call['arguments'], pattern, replacement)
            _write_jsonl(target/'tools.jsonl', tools)
            record_file(target/'tools.jsonl')
            for name, out_name in PUBLIC_ACTOR_FILES:
                if (directory/name).is_file() or (directory/name).is_symlink():
                    if out_name in PLAYER_PROSE_FILES:
                        _copy_prose(directory/name, target/out_name, pattern, replacement)
                    else:
                        _copy(directory/name, target/out_name)
                    record_file(target/out_name)
            actors.append(dict(directory=projected_name, actor_id=actor_id, steps=len(steps), frames=frames,
                               tool_calls=len(tools)))
        labels = read_labels(session, session_id,
            package_schema=schema if schema is not None else LIVE_PACKAGE_SCHEMA, fields=fields,
            context_required=context_required)
        handoffs = []
        for path in sorted((session/'contexts').glob('*.json')) if (session/'contexts').is_dir() else []:
            packet = _json(path)
            if not (isinstance(packet, dict) and str(packet.get('schema')).startswith('player-handoff-context/')
                    and packet.get('context_id') == path.stem):
                continue  # only sealed handoff packets are public; anything else beside them is never copied
            kept = _pick(packet, handoff_fields)
            target = out/session.name/'handoffs'/f'{path.stem}.json'
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(kept, sort_keys=True, ensure_ascii=False, indent=1))
            record_file(target)
            handoffs.append(path.stem)
        projected.append(dict(name=session.name, session_id=session_id, actors=actors, handoffs=handoffs,
                              **labels))
    if write_artifacts is not None:
        for path in write_artifacts(out):
            record_file(path)
    if journal is not None:
        try:
            store = read_journal(journal)
        except ValueError as exc:
            raise ProjectionError(str(exc)) from exc
        store['calls'] = [call for call in store['calls'] if call['tool'] not in PRIVATE_TOOLS]
        for call in store['calls']:
            call['arguments'] = redact_notes(_arguments(call['tool'], call['arguments']), all_notes_pattern, replacement)
        store['hints'] = [redact_notes(hint, all_notes_pattern, replacement) for hint in store['hints']]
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


def _live_package_contract(session, session_id, package):
    schema = package.get('schema') if isinstance(package, dict) else None
    if schema is not None and schema != LIVE_PACKAGE_SCHEMA:
        raise ProjectionError(f'{session / "manifest.json"}: unsupported {schema}; expected {LIVE_PACKAGE_SCHEMA}')
    return PACKAGE_LABELS, True, LIVE_HOST, _arguments, HANDOFF_FIELDS, None


def project(sessions: list[Path], out: Path, *, journal: Path | None = None) -> dict:
    """Project sealed current sessions into a new directory."""
    return _project(sessions, out, journal=journal, package_contract=_live_package_contract)


def _project(sessions, out, *, journal, package_contract, write_artifacts=None,
             read_steps=_steps, read_actors=list_actor_dirs, read_labels=_session_labels,
             read_journal=journal_reader.read) -> dict:
    if out.exists():
        raise ProjectionError(f'{out}: projection target must not exist')
    partial = out.with_name(f'.{out.name}.partial-{uuid.uuid4().hex[:8]}')
    try:
        private_notes = {session: _notes_guard(session) for session in sessions}
        every_note = set().union(*private_notes.values())
        pattern = notes_pattern(every_note)
        manifest = _project_into(sessions, partial, journal, private_notes=private_notes, all_notes_pattern=pattern,
                                 package_contract=package_contract,
                                 write_artifacts=write_artifacts, read_steps=read_steps, read_actors=read_actors,
                                 read_labels=read_labels, read_journal=read_journal)
        secrets = set().union(*(_secrets(s) for s in sessions))
        for text in every_note:
            if len(text) >= 12:
                secrets.update((text.encode(), json.dumps(text, ensure_ascii=False)[1:-1].encode()))
        guard(partial, secrets)
        notes_guard(partial, pattern)
        partial.rename(out)
        return manifest
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)
        raise
