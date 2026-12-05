"""Read-only access to one run directory (docs/contracts/evaluation-record.md, Inputs).

Opens `session.sqlite3` read-only with a one-second busy timeout (`mode=ro`, or `immutable=1`
for a sealed read-only run directory whose write-ahead log is empty; see records.connect_readonly), reads
`actors/NNN/host.jsonl`, `manifest.json`, the handoff contexts and the run's
public journal. A live run may grow while it is read: `after_seq` returns only
newer operations and `settled_only` stops at the first operation whose terminal state is
not yet recorded, so an incremental pass never skips a later-settled operation.
A missing or unsupported input names its file and version; nothing is guessed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import os
from pathlib import Path
import sqlite3
import stat
from typing import Iterator

from harness.jsonio import canonical, file_sha256

from .records import EvaluationError, connect_readonly, loads

SESSION_SCHEMA = 'computer-session/1'
OPERATION_SCHEMA = 'computer-operation/1'
#: The current campaign input versions.
HOST_SCHEMA = 'player-host/14'
HOST_TELEMETRY = 14
MANIFEST_SCHEMA = 'campaign-run/16'
CURRENT_INPUTS = ('player-host-inputs/6', 'delivered-knowledge/5', 'player-knowledge/5')
RECEIPT_SCHEMA = 'campaign-receipt/8'
DRIVER_SCHEMA = 'player-driver/8'
WATCH_TERMINAL_SCHEMA = 'campaign-watch-terminal/4'
CONTEXT_SCHEMA = 'player-handoff-context/2'
BUSY_TIMEOUT_SECONDS = 1.0
#: Bounds of one JSON file and of one host trace (4096 traces and 8 GiB are `host-summary`'s selection bounds).
MAX_JSON_FILE_BYTES = 16 * 1024 * 1024
MAX_HOST_LINE_BYTES = 64 * 1024 * 1024
MAX_HOST_EVENTS = 2_000_000

@dataclass(frozen=True)
class Operation:
    seq: int
    operation_id: str
    actor: str
    kind: str
    created_wall: float
    status: str
    reason: str | None
    actions: tuple[dict, ...] | None
    source_id: str | None
    sha256: str | None
    png: Path | None
    receipts: tuple[dict, ...]
    handoff: dict | None


@dataclass(frozen=True)
class HostEvent:
    actor: str
    line: int
    type: str
    wall: float | None
    monotonic_ms: float | None
    fields: dict
    purpose: str | None = None
    exposed: bool | None = None


@dataclass(frozen=True)
class MemoryFacts:
    path: Path
    records: dict[str, dict]
    programs: dict[str, dict]
    hints: tuple[dict, ...] = ()
    calls: tuple[dict, ...] = ()
    schema: str = 'player-memory/2'


@dataclass(frozen=True)
class EndFacts:
    """How the run ended, from the custodian's `receipt.json` and the gateway's `watch-terminal.json`.
    Both are absent while a run is live."""

    outcome: str | None = None
    ending_trigger: str | None = None
    settled: tuple[dict, ...] = ()
    finishes: tuple[str | None, ...] = ()
    paused: bool = False
    pause_reason: str | None = None
    normal_native_exit_zero: bool = False
    host_finish_failed: bool = False
    final_settled: dict | None = None


@dataclass(frozen=True)
class RunInputs:
    run_dir: Path
    session: str
    manifest: dict
    operations: tuple[Operation, ...]
    last_seq: int | None
    actors: tuple[str, ...]
    host: dict[str, tuple[HostEvent, ...]]
    carry: dict[str, frozenset[str]]
    memory: MemoryFacts | None
    digests: dict[str, str] = field(default_factory=dict)
    end: EndFacts = field(default_factory=EndFacts)


def read_json_file(path: Path, maximum: int = MAX_JSON_FILE_BYTES) -> object:
    """One bounded JSON file, decoded by `records.loads`; a file over `maximum` bytes is an error."""
    if path.stat().st_size > maximum:
        raise EvaluationError(f'{path}: larger than {maximum} bytes')
    return loads(path.read_bytes(), str(path))


def read_json_lines(path: Path, maximum: int = MAX_JSON_FILE_BYTES) -> list[object]:
    """The documents of one bounded JSON-lines file; a blank line is skipped."""
    if path.stat().st_size > maximum:
        raise EvaluationError(f'{path}: larger than {maximum} bytes')
    return [loads(line, f'{path}:{number}') for number, line in enumerate(path.read_bytes().splitlines(), 1) if line.strip()]


def _read_frozen_bytes(directory: Path, name: str) -> bytes | None:
    dir_fd = fd = None
    try:
        dir_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=dir_fd)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            return stream.read(MAX_JSON_FILE_BYTES + 1)
    except OSError:
        return None
    finally:
        if fd is not None:
            os.close(fd)
        if dir_fd is not None:
            os.close(dir_fd)


def read_bound_knowledge(directory: Path, expected: str, schema: str, *, strict: bool) -> dict | None:
    if schema != CURRENT_INPUTS[1]:
        raise EvaluationError(f'{directory}: expected {CURRENT_INPUTS[1]}, found {schema!r}')
    return _bound_knowledge(directory, expected, schema, strict=strict)


def _bound_knowledge(directory, expected, schema, *, strict, validate=None):
    """Verify a frozen delivery against the digest of the exact bytes being decoded."""
    name = 'delivered-knowledge.json'
    data = _read_frozen_bytes(directory, name)
    if data is None:
        return None
    path = directory / name
    try:
        if not data or len(data) > MAX_JSON_FILE_BYTES or hashlib.sha256(data).hexdigest() != expected:
            raise EvaluationError(f'{path}: frozen knowledge digest differs from its recorded digest')
        value = loads(data, str(path))
        if (not isinstance(value, dict) or value.get('schema') != schema
                or (validate is not None and not validate(value))):
            raise EvaluationError(f'{path}: expected {schema}')
    except EvaluationError:
        if strict:
            raise
        return None
    return value


def _manifest_document(run_dir: Path) -> tuple[Path, dict]:
    path = run_dir / 'manifest.json'
    if not path.is_file():
        raise EvaluationError(f'{path}: missing campaign-run manifest')
    value = read_json_file(path)
    if not isinstance(value, dict):
        raise EvaluationError(f'{path}: unsupported manifest document; expected {MANIFEST_SCHEMA}')
    return path, value


def _require_current_manifest(path: Path, value: dict) -> None:
    found = value.get('schema')
    if found != MANIFEST_SCHEMA:
        message = f'{path}: unsupported manifest version {found!r}; expected {MANIFEST_SCHEMA}'
        if isinstance(found, str) and found.startswith('campaign-run/'):
            version = found.partition('/')[2]
            if version.isascii() and version.isdecimal() and len(version) <= 4 and int(version) < int(MANIFEST_SCHEMA.partition('/')[2]):
                message += f'. {found} is read only through indexed historical inspection'
        raise EvaluationError(message)


def read_manifest(run_dir: Path) -> dict:
    from harness.trace.projection import valid_context

    path, value = _manifest_document(run_dir)
    _require_current_manifest(path, value)
    if not valid_context(value.get('context')):
        raise EvaluationError(f'{path}: missing or invalid context axes')
    return value


def run_name(run_dir: Path) -> str:
    """A run directory's name in records, tables and the run ledger: its basename, except that a sealed
    evidence bundle's `<bundle>/run` directory takes its bundle's name, so two bundles never share `run`.
    The supplied basename is kept, so a symlink `baseline -> ordinary` is named `baseline`; the path is
    resolved only when that basename is `run`, empty (`.`) or `..`."""
    supplied = Path(run_dir)
    if supplied.name not in ('run', '', '..'):
        return supplied.name
    resolved = supplied.resolve()
    return resolved.parent.name if resolved.name == 'run' and resolved.parent.name else resolved.name


def _connect_readonly(path: Path) -> sqlite3.Connection:
    if not path.is_file():
        raise EvaluationError(f'{path}: missing database')
    return connect_readonly(path, BUSY_TIMEOUT_SECONDS)


def _session_connection(path: Path) -> tuple[sqlite3.Connection, str]:
    connection = _connect_readonly(path)
    try:
        version = connection.execute('PRAGMA user_version').fetchone()[0]
        rows = dict(connection.execute("SELECT key,value FROM metadata WHERE key IN ('schema','session')"))
    except sqlite3.Error as exc:
        connection.close()
        raise EvaluationError(f'{path}: cannot read {SESSION_SCHEMA} ({exc})') from exc
    schema = loads(rows['schema'], str(path)) if 'schema' in rows else None
    if version != 1 or schema != SESSION_SCHEMA:
        connection.close()
        raise EvaluationError(f'{path}: unsupported session version {schema!r} (user_version {version}); expected {SESSION_SCHEMA}')
    session = loads(rows.get('session', 'null'), str(path))
    if not isinstance(session, str) or not session:
        connection.close()
        raise EvaluationError(f'{path}: missing session identity')
    return connection, session


def read_operations(run_dir: Path, *, after_seq: int | None = None, settled_only: bool = False) -> tuple[str, list[Operation]]:
    """Operations in created order; `seq` is the store's insertion row number."""
    path = run_dir / 'session.sqlite3'
    connection, session = _session_connection(path)
    try:
        sources = {identity: loads(encoded, f'{path}:sources') for identity, encoded in connection.execute(
            'SELECT id,metadata FROM sources')}
        receipts: dict[str, list[dict]] = {}
        for operation, encoded in connection.execute(
                'SELECT operation,receipt FROM native_intents WHERE receipt IS NOT NULL ORDER BY rowid'):
            receipts.setdefault(operation, []).append(loads(encoded, f'{path}:native_intents'))
        operations = []
        rows = connection.execute('SELECT rowid,id,actor,kind,created_wall,input_json,final_json FROM operations '
            'WHERE rowid > ? ORDER BY rowid', (after_seq or 0,)).fetchall()
    except sqlite3.Error as exc:
        raise EvaluationError(f'{path}: cannot read {SESSION_SCHEMA} operations ({exc})') from exc
    finally:
        connection.close()
    for seq, identity, actor, kind, created, encoded_input, encoded_final in rows:
        final = loads(encoded_final, f'{path}:{identity}')
        if encoded_final is None and settled_only:
            break
        if final is not None and (not isinstance(final, dict) or final.get('schema') != OPERATION_SCHEMA
                or final.get('operation_id') != identity):
            found = final.get('schema') if isinstance(final, dict) else None
            raise EvaluationError(f'{path}: operation {identity} has unsupported version {found!r}; expected {OPERATION_SCHEMA}')
        final = final or {}
        source = final.get('source')
        source_id = source.get('source_id') if isinstance(source, dict) else None
        sha = None
        if source_id is not None:
            indexed = sources.get(source_id)
            sha = (indexed or source).get('sha256')
        png = run_dir / 'sources' / f'{source_id}.png' if source_id is not None else None
        actions = loads(encoded_input, f'{path}:{identity}')
        operations.append(Operation(seq, identity, actor, kind, float(created), final.get('status', 'pending'),
            final.get('reason'), tuple(actions) if isinstance(actions, list) else None, source_id, sha,
            png if png is not None and png.is_file() else None, tuple(receipts.get(identity, ())),
            final.get('handoff') if isinstance(final.get('handoff'), dict) else None))
    return session, operations


def _wall(value: object) -> float | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value).timestamp()
    except ValueError:
        return None


def _milliseconds(value: object) -> float | None:
    try:
        return float(value) if type(value) in (int, float) else None
    except OverflowError:  # an integer beyond the float range is not a clock reading
        return None


class HostTraceUnsupported(EvaluationError):
    """A host trace that is not a readable `player-host` trace. `kind` is `empty` (no event), `format` (the first
    event is not a `host-start`) or `version` (a `host-start` of a schema or telemetry version that differs from the
    required one for the trace's session)."""

    def __init__(self, message: str, kind: str) -> None:
        super().__init__(message)
        self.kind = kind


def attempt_purpose(fields: dict, telemetry: int | None) -> str:
    """Classify an attempt by the current host's explicit purpose."""
    return fields.get('purpose', 'player')


def background_requests(events) -> dict[str, str]:
    telemetry = events[0].fields.get('telemetry_version') if events else None
    return {e.fields['request_id']: purpose for e in events if e.type == 'request-start'
        and isinstance(e.fields.get('request_id'), str)
        and (purpose := e.purpose or attempt_purpose(e.fields, telemetry)) != 'player'}


def is_delivered_exposure(fields: dict, host_telemetry: int | None, background=()) -> bool:
    """Whether a `knowledge-delivery` event records a placement the player actually received.

    Current deliveries always carry an explicit `outcome`, including `empty-suppressed` for an update without
    substantive changes.
    """
    kind = fields.get('kind')
    if (kind not in ('briefing', 'reminder', 'update')
            or (fields.get('receiving_player_request_id') or fields.get('request_id')) in background):
        return False
    if fields.get('outcome') == 'delivered':
        return True
    return False


def iter_host(path: Path, actor_hint: str, *, partial_tail: bool = False,
              session: str | None = None) -> Iterator[HostEvent]:
    """Stream one current player host trace."""
    return _iter_host(path, actor_hint, partial_tail=partial_tail, session=session,
                      expected=(HOST_SCHEMA, HOST_TELEMETRY), inputs=CURRENT_INPUTS)


def _iter_host(path, actor_hint, *, partial_tail, session, expected, inputs) -> Iterator[HostEvent]:
    """Decode a trace under the caller's exact host header and output contract.

    Bounded: a line over `MAX_HOST_LINE_BYTES`, or more than `MAX_HOST_EVENTS` lines, is an error. A blank line is
    skipped. A duplicate key, a non-finite number or an event without a string `type` is an error. An unterminated
    final line that does not parse is an error too, unless `partial_tail` (a trace may still be appending) ignores
    it. A newline-terminated malformed line is always an error."""
    actor = actor_hint
    count = 0
    purposes = {}
    from harness.trace.projection import _result_values
    with path.open('rb') as stream:
        number = 0
        while line := stream.readline(MAX_HOST_LINE_BYTES + 1):
            number += 1
            if len(line) > MAX_HOST_LINE_BYTES:
                raise EvaluationError(f'{path}:{number}: trace line exceeds {MAX_HOST_LINE_BYTES} bytes')
            if number > MAX_HOST_EVENTS:
                raise EvaluationError(f'{path}: trace exceeds {MAX_HOST_EVENTS} lines')
            if not line.strip():
                continue
            try:
                event = loads(line, f'{path}:{number}')
            except EvaluationError:
                if partial_tail and not line.endswith(b'\n'):
                    break
                raise
            if not isinstance(event, dict):
                raise EvaluationError(f'{path}:{number}: expected an event object')
            if not count:
                if event.get('type') != 'host-start':
                    raise HostTraceUnsupported(f"{path}: not a host trace; the first event is {event.get('type')!r}", 'format')
                found = (event.get('schema'), event.get('telemetry_version'))
                named = event.get('session')
                if type(found[1]) is not int or found != expected or (
                        session is not None and named != session):
                    raise HostTraceUnsupported(f"{path}: unsupported host trace version {found[0]!r}/{found[1]!r}; "
                        f"expected {expected[0]} telemetry {expected[1]} for the admitted session", 'version')
                if isinstance(event.get('actor_id'), str):
                    actor = event['actor_id']
            elif not isinstance(event.get('type'), str):
                raise EvaluationError(f'{path}:{number}: expected an event with a type')
            if expected[1] == HOST_TELEMETRY and event['type'] in ('request-start', 'response-complete'):
                purpose = event.get('purpose')
                key = event.get('request_id')
                if (purpose not in ('player', 'reflection') or 'request_role' in event
                        or not isinstance(key, str)):
                    raise EvaluationError(f'{path}:{number}: invalid attempt purpose or request ID')
                if event['type'] == 'request-start':
                    purposes[key] = purpose
                elif key in purposes and purposes[key] != purpose:
                    raise EvaluationError(f'{path}:{number}: response purpose does not match its request')
            if inputs is not None and event['type'] in ('knowledge-delivery', 'knowledge-undelivered'):
                declared = event.get('delivered_knowledge_schema')
                exposed = event['type'] == 'knowledge-delivery' and is_delivered_exposure(event, expected[1])
                if (declared is not None or exposed) and declared != inputs[1]:
                    raise EvaluationError(f'{path}:{number}: expected delivery schema {inputs[1]}')
            if inputs is not None and event['type'] == 'tool-result' and event.get('tool') in (
                    'player_knowledge_query', 'player_knowledge_read'):
                for value in _result_values(event.get('result')):
                    schema = value.get('schema') if isinstance(value, dict) else None
                    if isinstance(schema, str) and schema.startswith('player-knowledge/') and schema != inputs[2]:
                        raise EvaluationError(f'{path}:{number}: expected knowledge result schema {inputs[2]}')
            count += 1
            yield HostEvent(actor, number, event['type'], _wall(event.get('wall_time')),
                _milliseconds(event.get('monotonic_ms')), event)
    if not count:
        raise HostTraceUnsupported(f'{path}: empty host trace', 'empty')


def read_host(path: Path, actor_hint: str, *, session: str | None = None) -> tuple[str, tuple[HostEvent, ...]]:
    """One whole host trace and its actor (the `host-start`'s `actor_id`, else `actor_hint`). A trace may
    still be appending, so an unterminated final line that does not parse is ignored on every pass, live or final.
    """
    events = tuple(iter_host(path, actor_hint, partial_tail=True, session=session))
    return events[0].actor, events


def read_player_store(path: Path) -> MemoryFacts:
    """Read a current public journal through a read-only connection, without player writers."""
    from harness.trace.journal_reader import StoreError, read_connection
    connection = _connect_readonly(path)
    try:
        data = read_connection(connection, path)
    except (sqlite3.Error, StoreError) as exc:
        raise EvaluationError(f'{path}: cannot read player-journal/1 ({exc})') from exc
    finally:
        connection.close()
    return MemoryFacts(path, {}, {}, tuple(data['hints']), tuple(data['calls']), data['schema'])


def read_carry(run_dir: Path) -> dict[str, frozenset[str]]:
    """Read the actors that recorded a current handoff context."""
    carry: dict[str, frozenset[str]] = {}
    for path in sorted((run_dir / 'contexts').glob('*.json')):
        packet = read_json_file(path)
        if not isinstance(packet, dict) or packet.get('schema') != CONTEXT_SCHEMA:
            found = packet.get('schema') if isinstance(packet, dict) else None
            raise EvaluationError(f'{path}: unsupported handoff context version {found!r}; expected {CONTEXT_SCHEMA}')
        if packet.get('summary_is_hint') is not True or 'knowledge' in packet or 'ids' in packet:
            raise EvaluationError(f'{path}: unsupported current handoff hint shape')
        carry[packet['actor_id']] = frozenset()
    return carry


def _optional_json(path: Path, schemas: tuple[str, ...]) -> dict | None:
    """A file that exists only once a run has ended; when present, only the named versions are read."""
    if not path.is_file():
        return None
    value = read_json_file(path)
    found = value.get('schema') if isinstance(value, dict) else None
    if found not in schemas:
        raise EvaluationError(f'{path}: unsupported version {found!r}; expected {" or ".join(schemas)}')
    return value


def read_end_facts(run_dir: Path, manifest: dict) -> EndFacts:
    """Read campaign-receipt/8, its player-driver/8 record and campaign-watch-terminal/4."""
    _require_current_manifest(run_dir / 'manifest.json', manifest)
    receipt_path = run_dir / 'receipt.json'
    watch_path = run_dir / 'watch-terminal.json'
    receipt = _optional_json(receipt_path, (RECEIPT_SCHEMA,)) or {}
    watch = _optional_json(watch_path, (WATCH_TERMINAL_SCHEMA,)) or {}
    session = manifest.get('session')
    if receipt:
        if not isinstance(session, str) or not session:
            raise EvaluationError(f'{run_dir / "manifest.json"}: expected a non-empty session for receipt.json')
        if receipt.get('session') != session:
            raise EvaluationError(f'{receipt_path}: session differs from the manifest session {session!r}')
    if watch:
        if watch.get('session') != session:
            raise EvaluationError(f'{watch_path}: {WATCH_TERMINAL_SCHEMA} session '
                f'{watch.get("session")!r} differs from the manifest session {session!r}')
        if not receipt or canonical(watch.get('custodian_receipt'), sort_keys=True) != canonical(receipt, sort_keys=True):
            raise EvaluationError(f'{watch_path}: custodian receipt differs from receipt.json')
    driver = receipt.get('driver') if isinstance(receipt.get('driver'), dict) else {}
    if driver and driver.get('schema') != DRIVER_SCHEMA:
        raise EvaluationError(f'{receipt_path}: unsupported driver record version '
            f'{driver.get("schema")!r}; expected {DRIVER_SCHEMA}')
    if receipt:
        for field in ('lineage_head', 'spend_authorization'):
            if receipt.get(field) != manifest.get(field) or (driver and driver.get(field) != manifest.get(field)):
                raise EvaluationError(f'{receipt_path}: {field} differs from the frozen campaign package')
    return _ending(receipt, watch, driver)


def _ending(receipt: dict, watch: dict, driver: dict) -> EndFacts:
    actors = [a for a in driver.get('actors') or () if isinstance(a, dict)]
    ending = driver.get('ending_request') if isinstance(driver.get('ending_request'), dict) else {}
    reason = watch.get('pause_reason')
    cleanup = receipt.get('cleanup')
    native = cleanup.get('native') if isinstance(cleanup, dict) else None
    normal_exit = (receipt.get('normal_native_exit_zero') is True and isinstance(native, dict)
        and native.get('signals') == [] and native.get('returncode') == 0)
    final_actor = actors[-1] if actors else {}
    host_cleanup = final_actor.get('cleanup')
    host_cleanup = host_cleanup if isinstance(host_cleanup, dict) else {}
    host_failed = (final_actor.get('accounting_complete') is False or final_actor.get('orchestration_error') is not None
        or any(a.get('receipt_error') is not None or a.get('interruption') is not None for a in actors)
        or ('outcome' in driver and driver['outcome'] != receipt.get('outcome'))
        or host_cleanup.get('returncode', 0) != 0 or bool(host_cleanup.get('signals'))
        or host_cleanup.get('process_absent') is False or host_cleanup.get('group_absent') is False)
    return EndFacts(receipt.get('outcome') if isinstance(receipt.get('outcome'), str) else None,
        ending.get('trigger') if isinstance(ending.get('trigger'), str) else None,
        tuple(a['settled'] for a in actors if isinstance(a.get('settled'), dict)),
        tuple((a.get('player_finish') or {}).get('disposition') for a in actors),
        watch.get('reason') == 'operator_pause',
        reason if isinstance(reason, str) else None,
        normal_native_exit_zero=normal_exit, host_finish_failed=host_failed,
        final_settled=final_actor.get('settled') if isinstance(final_actor.get('settled'), dict) else None)


def read_run(run_dir: Path, *, after_seq: int | None = None, settled_only: bool = False,
             memory_path: Path | None = None, digests: bool = True) -> RunInputs:
    """`digests=False` skips the SHA-256 of every input, which only a final record keeps."""
    run_dir = Path(run_dir)
    if not run_dir.is_dir():
        raise EvaluationError(f'{run_dir}: not a run directory')
    manifest = read_manifest(run_dir)
    return _read_run(run_dir, manifest, after_seq=after_seq, settled_only=settled_only,
                     memory_path=memory_path, digests=digests, host_reader=read_host,
                     end_reader=lambda actors: read_end_facts(run_dir, manifest),
                     carry_reader=read_carry, memory_reader=read_player_store)


def _read_run(run_dir, manifest, *, host_reader, end_reader, carry_reader, memory_reader,
              after_seq=None, settled_only=False, memory_path=None, digests=True, actor_inputs=None):
    session, operations = read_operations(run_dir, after_seq=after_seq, settled_only=settled_only)
    if manifest.get('session') not in (None, session):
        raise EvaluationError(f'{run_dir / "manifest.json"}: session {manifest.get("session")!r} differs from the session database')
    def digest(path: Path) -> str:
        if not digests:
            return ''
        return file_sha256(path)

    found = {'manifest.json': digest(run_dir / 'manifest.json'), 'session.sqlite3': digest(run_dir / 'session.sqlite3')}
    host: dict[str, tuple[HostEvent, ...]] = {}
    actors: list[str] = []
    actor_root = run_dir / 'actors'
    for directory in sorted(p for p in actor_root.iterdir() if p.is_dir()) if actor_root.is_dir() else ():
        trace = directory / 'host.jsonl'
        if not trace.is_file():
            if actor_inputs is not None:
                raise EvaluationError(f'{trace}: missing host trace for pinned actor inputs')
            continue
        actor, events = host_reader(trace, directory.name, session=manifest.get('session'))
        if actor_inputs is not None:
            for name, sha256 in actor_inputs(directory, actor=actor).items():
                found[f'actors/{directory.name}/{name}'] = sha256 if digests else ''
        if actor in host:
            raise EvaluationError(f'{trace}: actor {actor} appears in two host traces')
        host[actor] = events
        actors.append(actor)
        found[f'actors/{directory.name}/host.jsonl'] = digest(trace)
    end = end_reader(actors)
    selected = memory_path
    if selected is None and isinstance(manifest.get('player_store'), str):
        candidate = Path(manifest['player_store'])
        candidate = candidate if candidate.is_absolute() else run_dir / candidate
        selected = candidate if candidate.is_file() else None
    memory = memory_reader(Path(selected)) if selected is not None else None
    if selected is not None:
        found['player-memory'] = digest(Path(selected))
    return RunInputs(run_dir, session, manifest, tuple(operations), operations[-1].seq if operations else None,
        tuple(actors), host, carry_reader(run_dir), memory, found, end)
