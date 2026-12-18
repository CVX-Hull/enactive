"""Read current campaign artifacts and their bounded, settled computer-store pages."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime
import hashlib
import os
from pathlib import Path
import sqlite3
import stat
from typing import Iterator

from harness.contracts import (
    PLAYER_HOST_TELEMETRY,
    CAMPAIGN_RECEIPT as RECEIPT_SCHEMA,
    CAMPAIGN_RUN as MANIFEST_SCHEMA,
    COMPUTER_OPERATION as OPERATION_SCHEMA,
    COMPUTER_SESSION as SESSION_SCHEMA,
    DELIVERED_KNOWLEDGE,
    PLAYER_DRIVER as DRIVER_SCHEMA,
    PLAYER_HOST as HOST_SCHEMA,
    PLAYER_HOST_INPUTS,
    PLAYER_JOURNAL as JOURNAL_SCHEMA,
    PLAYER_KNOWLEDGE,
    PLAYER_SOURCE_READ,
)
from harness.finish_up import read_finish_up_request
from harness.jsonio import file_sha256
from harness.money import is_canonical_usd
from harness.trace import snapshot
from harness.watch_terminal import (DRIVER_SCHEMA as DRIVER_SCHEMA, RECEIPT_SCHEMA as RECEIPT_SCHEMA,
                                    WATCH_START_SCHEMA as WATCH_START_SCHEMA, is_hex32, list_actor_dirs,
                                    verify_watch_terminal_on_disk)

from .records import EvaluationError, connect_readonly, loads

#: The current campaign input versions.
HOST_TELEMETRY = PLAYER_HOST_TELEMETRY
CURRENT_INPUTS = (PLAYER_HOST_INPUTS, DELIVERED_KNOWLEDGE, PLAYER_KNOWLEDGE)
WATCH_TERMINAL_SCHEMA = 'campaign-watch-terminal/5'
CONTEXT_SCHEMA = 'player-handoff-context/2'
DEV_RUN_SCHEMA = 'dev-run/4'
RUN_METRICS_SCHEMA = 'run-metrics/2'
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
    frame_state: str | None = None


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
    schema: str
    hints: tuple[dict, ...] = ()
    calls: tuple[dict, ...] = ()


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
    finish_up: dict | None = None
    custody_failed: bool = False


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
    settled_through: int | None = None
    change_cursor: int = 0
    evicted: frozenset[str] = frozenset()
    terminal_only: bool = False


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
    if not is_hex32(value.get('session')):
        raise EvaluationError(f'{path}: missing or invalid session')
    if not valid_context(value.get('context')):
        raise EvaluationError(f'{path}: missing or invalid context axes')
    if value.get('experiment_overlay') is not None:
        raise EvaluationError(f'{path}: experiment overlays are retired; experiment_overlay must be null')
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
    if resolved.name == 'run' and resolved.parent.name and resolved.parent.parts[-2:] != ('.runtime', 'computer-sessions'):
        return resolved.parent.name
    return resolved.name


def _connect_readonly(path: Path) -> sqlite3.Connection:
    if not path.is_file():
        raise EvaluationError(f'{path}: missing database')
    return connect_readonly(path, BUSY_TIMEOUT_SECONDS)


def _operation(run_dir: Path, row: dict, sources: dict) -> Operation:
    identity = row['id']
    where = f'{run_dir}/session.sqlite3:{identity}'
    final = loads(row['final_json'], where)
    if (not isinstance(final, dict) or final.get('schema') != OPERATION_SCHEMA
            or final.get('operation_id') != identity):
        raise EvaluationError(f'{where}: expected a settled {OPERATION_SCHEMA} operation')
    source = final.get('source')
    source_id = source.get('source_id') if isinstance(source, dict) else None
    if source_id is None and row['frames']:
        source_id = row['frames'][-1]
    indexed = sources.get(source_id)
    metadata = loads(indexed['metadata'], where) if indexed else {}
    digest = metadata.get('sha256')
    state = indexed['state'] if indexed else 'missing' if source_id else None
    png = run_dir / 'sources' / f'{source_id}.png' if state == 'retained' else None
    actions = loads(row['input_json'], where)
    return Operation(row['seq'], identity, row['actor'], row['kind'], float(row['created_wall']),
                     final['status'], final.get('reason'), tuple(actions) if isinstance(actions, list) else None,
                     source_id, digest, png, tuple(loads(r, where) for r in row['receipts']),
                     final.get('handoff') if isinstance(final.get('handoff'), dict) else None, state)


def _sealed_store_watermark(receipt: dict | None) -> int | None:
    seal = receipt.get('store_seal') if isinstance(receipt, dict) else None
    if not isinstance(seal, dict) or seal.get('sealed') is not True:
        return None
    settled = seal.get('settled_through')
    return settled if type(settled) is int and settled >= 0 else None


def _closed_store_target(run_dir: Path, receipt: dict | None = None) -> tuple[bool, int | None, str | None]:
    """Return `(closed_store, expected_settled, manifest_session)` when `store-read.lock` is absent
    and a verified receipt declares a sealed store with a non-negative integer watermark."""
    if os.path.lexists(run_dir / snapshot.STORE_READ_LOCK):
        return False, None, None
    manifest_session = None
    if receipt is None:
        if not (os.path.lexists(run_dir / 'manifest.json') and os.path.lexists(run_dir / 'watch-terminal.json')):
            return False, None, None
        manifest = read_manifest(run_dir)
        manifest_session = manifest['session']
        _, receipt = read_terminal(run_dir, manifest)
    expected_settled = _sealed_store_watermark(receipt)
    if expected_settled is None:
        return False, None, None
    return True, expected_settled, manifest_session


def _operation_pages(run_dir: Path, *, op_cursor: int, change_cursor: int, one_page: bool,
                     closed_store: bool = False, expected_settled: int | None = None):
    if closed_store and (type(expected_settled) is not int or expected_settled < 0):
        raise EvaluationError(f'{run_dir / snapshot.STORE}: sealed store read requires a non-negative integer settled_through')
    operations = []
    evicted = set()
    target = None
    while True:
        try:
            page = snapshot.read_page(run_dir, op_cursor, change_cursor, closed_store=closed_store)
        except (snapshot.SnapshotError, snapshot.ReadRefused) as exc:
            raise EvaluationError(str(exc)) from exc
        if closed_store:
            if not page.sealed:
                raise EvaluationError(f'{run_dir / snapshot.STORE}: expected a sealed store')
            if page.settled_through != expected_settled:
                raise EvaluationError(f'{run_dir / snapshot.STORE}: settled_through {page.settled_through} '
                                      f'differs from receipt store_seal {expected_settled}')
        if target is None:
            target = page.settled_through
        sources = {r['id']: r for r in page.sources}
        operations.extend(_operation(run_dir, row, sources) for row in page.operations if row['seq'] <= target)
        evicted.update(r['source_id'] for r in page.changes if r['kind'] == 'evict_source')
        op_cursor, change_cursor = page.next_op_cursor, page.next_change_cursor
        if one_page or ((op_cursor >= target or not page.operations) and len(page.changes) < snapshot.DEFAULT_CHANGE_PAGE_LIMIT):
            return page.session, operations, page.settled_through if one_page else target, change_cursor, frozenset(evicted)


def read_operations(run_dir: Path, *, after_seq: int | None = None,
                    settled_only: bool = True) -> tuple[str, list[Operation]]:
    """Return the committed settled prefix in canonical insertion order."""
    run_dir = Path(run_dir)
    closed_store, expected_settled, manifest_session = _closed_store_target(run_dir)
    session, operations, _, _, _ = _operation_pages(
        run_dir, op_cursor=after_seq or 0, change_cursor=0, one_page=False,
        closed_store=closed_store, expected_settled=expected_settled)
    if closed_store and manifest_session is not None and session != manifest_session:
        raise EvaluationError(f'{run_dir / "manifest.json"}: session {manifest_session!r} differs from the session database')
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


def attempt_purpose(fields: dict) -> str:
    """Classify an attempt by the current host's explicit purpose."""
    return fields['purpose']


def background_requests(events) -> dict[str, str]:
    return {e.fields['request_id']: purpose for e in events if e.type == 'request-start'
        and isinstance(e.fields.get('request_id'), str)
        and (purpose := e.purpose or attempt_purpose(e.fields)) != 'player'}


def is_delivered_exposure(fields: dict, background=()) -> bool:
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
                      expected=(HOST_SCHEMA, HOST_TELEMETRY), inputs=CURRENT_INPUTS, purpose_contract='player_only')


def _iter_host(path, actor_hint, *, partial_tail, session, expected, inputs, purpose_contract) -> Iterator[HostEvent]:
    """Decode a trace under the caller's exact host header and output contract.

    Bounded: a line over `MAX_HOST_LINE_BYTES`, or more than `MAX_HOST_EVENTS` lines, is an error. A blank line is
    skipped. A duplicate key, a non-finite number or an event without a string `type` is an error. An unterminated
    final line that does not parse is an error too, unless `partial_tail` (a trace may still be appending) ignores
    it. A newline-terminated malformed line is always an error."""
    decoder = _HostDecoder(path, actor_hint, session=session, expected=expected, inputs=inputs,
                           purpose_contract=purpose_contract)
    with path.open('rb') as stream:
        number = 0
        while line := stream.readline(MAX_HOST_LINE_BYTES + 1):
            number += 1
            try:
                event = decoder.decode(number, line)
            except EvaluationError:
                if partial_tail and not line.endswith(b'\n') and decoder.parse_failed:
                    break
                raise
            if event is not None:
                yield event
    decoder.finish()


class _HostDecoder:
    """The per-line rules of one host trace, with the state they carry from line to line (the header's actor, the
    decoded event count and each request's attempt purpose), so a trace can be decoded whole or one appended page
    at a time with the same result."""

    def __init__(self, path, actor_hint, *, session, expected, inputs, purpose_contract, cursor=None, purposes=None):
        if purpose_contract not in ('player_only', 'legacy_implicit', 'explicit_reflection'):
            raise ValueError(f'unknown attempt purpose contract {purpose_contract!r}')
        self.path, self.session, self.expected, self.inputs = path, session, expected, inputs
        self.purpose_contract = purpose_contract
        self.actor = cursor.actor if cursor is not None and cursor.actor is not None else actor_hint
        self.count = cursor.count if cursor is not None else 0
        #: `request_id -> purpose`; any mapping with `get` and item assignment (a persisted index for a live record).
        self.purposes = {} if purposes is None else purposes
        self.parse_failed = False

    def decode(self, number: int, line: bytes, *, commit: bool = True) -> HostEvent | None:
        """One line's event, or None for a blank line. `commit=False` decodes a line that may still change (an
        unterminated tail): it is checked but leaves the count and the purpose index as they were."""
        from harness.trace.projection import tool_result_values
        path = self.path
        self.parse_failed = False
        if len(line) > MAX_HOST_LINE_BYTES:
            raise EvaluationError(f'{path}:{number}: trace line exceeds {MAX_HOST_LINE_BYTES} bytes')
        if number > MAX_HOST_EVENTS:
            raise EvaluationError(f'{path}: trace exceeds {MAX_HOST_EVENTS} lines')
        if not line.strip():
            return None
        try:
            event = loads(line, f'{path}:{number}')
        except EvaluationError:
            self.parse_failed = True
            raise
        if not isinstance(event, dict):
            raise EvaluationError(f'{path}:{number}: expected an event object')
        expected, session, inputs = self.expected, self.session, self.inputs
        if not self.count:
            if event.get('type') != 'host-start':
                raise HostTraceUnsupported(f"{path}: not a host trace; the first event is {event.get('type')!r}", 'format')
            found = (event.get('schema'), event.get('telemetry_version'))
            named = event.get('session')
            if type(found[1]) is not int or found != expected or (
                    session is not None and named != session):
                raise HostTraceUnsupported(f"{path}: unsupported host trace version {found[0]!r}/{found[1]!r}; "
                    f"expected {expected[0]} telemetry {expected[1]} for the admitted session", 'version')
            if isinstance(event.get('actor_id'), str):
                self.actor = event['actor_id']
        elif not isinstance(event.get('type'), str):
            raise EvaluationError(f'{path}:{number}: expected an event with a type')
        if self.purpose_contract == 'player_only' and event['type'] == 'host-start' and 'reflection' in event:
            raise EvaluationError(f'{path}:{number}: invalid current host header')
        if self.purpose_contract != 'legacy_implicit' and event['type'] in ('request-start', 'response-complete'):
            purpose = event.get('purpose')
            key = event.get('request_id')
            allowed = ('player',) if self.purpose_contract == 'player_only' else ('player', 'reflection')
            if (purpose not in allowed or 'request_role' in event
                    or not isinstance(key, str)):
                raise EvaluationError(f'{path}:{number}: invalid attempt purpose or request ID')
            if event['type'] == 'request-start':
                if commit:
                    self.purposes[key] = purpose
            elif (known := self.purposes.get(key)) is not None and known != purpose:
                raise EvaluationError(f'{path}:{number}: response purpose does not match its request')
        if expected == (HOST_SCHEMA, HOST_TELEMETRY) and event['type'] == 'response-complete':
            amount = event.get('reported_cost_usd')
            if amount is not None and not is_canonical_usd(amount):
                raise EvaluationError(f'{path}:{number}: invalid canonical USD')
        if inputs is not None and event['type'] in ('knowledge-delivery', 'knowledge-undelivered'):
            declared = event.get('delivered_knowledge_schema')
            exposed = event['type'] == 'knowledge-delivery' and is_delivered_exposure(event)
            if (declared is not None or exposed) and declared != inputs[1]:
                raise EvaluationError(f'{path}:{number}: expected delivery schema {inputs[1]}')
        if inputs is not None and event['type'] == 'tool-result' and event.get('tool') in (
                'player_knowledge_query', 'player_knowledge_read'):
            for value in tool_result_values(event.get('result')):
                schema = value.get('schema') if isinstance(value, dict) else None
                if isinstance(schema, str) and schema.startswith('player-knowledge/') and schema != inputs[2]:
                    raise EvaluationError(f'{path}:{number}: expected knowledge result schema {inputs[2]}')
        # Older source-read versions belong only to historical inspection, which decodes its own archived traces.
        if (expected == (HOST_SCHEMA, HOST_TELEMETRY) and event['type'] == 'tool-result'
                and event.get('tool') == 'player_source'):
            for value in tool_result_values(event.get('result')):
                schema = value.get('schema') if isinstance(value, dict) else None
                if isinstance(schema, str) and schema.startswith('player-source-read/') and schema != PLAYER_SOURCE_READ:
                    raise EvaluationError(f'{path}:{number}: expected source read schema {PLAYER_SOURCE_READ}')
        if commit:
            self.count += 1
        return HostEvent(self.actor, number, event['type'], _wall(event.get('wall_time')),
            _milliseconds(event.get('monotonic_ms')), event)

    def finish(self) -> None:
        if not self.count:
            raise HostTraceUnsupported(f'{self.path}: empty host trace', 'empty')


@dataclass(frozen=True)
class HostCursor:
    """How far one actor's current host trace has been decoded: the byte offset just after its last
    newline-terminated line, the physical lines and the events read before it, and the header's actor."""

    offset: int = 0
    line: int = 0
    count: int = 0
    actor: str | None = None


@dataclass(frozen=True)
class HostTail:
    cursor: HostCursor
    events: tuple[HostEvent, ...]          # newly appended newline-terminated lines: never read again
    provisional: HostEvent | None = None   # an unterminated final line that parses; read again until terminated
    read_bytes: int = 0
    offsets: tuple[int, ...] = ()         # start byte of each event in `events`


def read_host_tail(stream, name: str, actor_hint: str, cursor: HostCursor = HostCursor(), *,
                   session: str | None = None, purposes=None, size: int | None = None) -> HostTail:
    """Decode only what follows `cursor.offset` of one current host trace, read from the open binary `stream`.

    Bytes before the offset are never read. Each newline-terminated line after it is decoded under the same rules
    as `iter_host` and advances the cursor. An unterminated final line that parses is returned as `provisional`
    (the full reader includes it too) without advancing the cursor; one that does not parse is ignored, because the
    trace may still be appending. `purposes` carries each request's purpose across calls; `size` bounds the read to
    the file size the caller observed. A trace that shrank below its cursor is an error, never a silent reread."""
    if size is not None and size < cursor.offset:
        raise EvaluationError(f'{name}: host trace shrank below its decoded offset {cursor.offset}')
    decoder = _HostDecoder(name, actor_hint, session=session, expected=(HOST_SCHEMA, HOST_TELEMETRY),
                           inputs=CURRENT_INPUTS, purpose_contract='player_only', cursor=cursor, purposes=purposes)
    stream.seek(cursor.offset)
    offset, number, events, provisional, read_bytes = cursor.offset, cursor.line, [], None, 0
    offsets = []
    while True:
        limit = MAX_HOST_LINE_BYTES + 1 if size is None else min(MAX_HOST_LINE_BYTES + 1, size - offset)
        line = stream.readline(limit) if limit > 0 else b''
        if not line:
            break
        read_bytes += len(line)
        if not line.endswith(b'\n') and len(line) <= MAX_HOST_LINE_BYTES:
            try:
                provisional = decoder.decode(number + 1, line, commit=False)
            except EvaluationError:
                if not decoder.parse_failed:
                    raise
            break
        number += 1
        event = decoder.decode(number, line)
        if event is not None:
            events.append(event)
            offsets.append(offset)
        offset += len(line)
    if provisional is None:
        decoder.finish()
    return HostTail(HostCursor(offset, number, decoder.count, decoder.actor), tuple(events), provisional, read_bytes, tuple(offsets))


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
        raise EvaluationError(f'{path}: cannot read {JOURNAL_SCHEMA} ({exc})') from exc
    finally:
        connection.close()
    return MemoryFacts(path, {}, data['schema'], hints=tuple(data['hints']), calls=tuple(data['calls']))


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


def read_terminal(run_dir: Path, manifest: dict) -> tuple[dict | None, dict | None]:
    """Verify a durable terminal and its bound receipt before opening the store."""
    if not os.path.lexists(run_dir / 'watch-terminal.json'):
        return None, None
    lineage = manifest.get('lineage')
    try:
        return verify_watch_terminal_on_disk(run_dir, expected_session=manifest['session'],
            expected_claim_id=lineage.get('claim_id') if isinstance(lineage, dict) else None)
    except (ValueError, OSError, KeyError) as exc:
        raise EvaluationError(f'{run_dir / "watch-terminal.json"}: {exc}') from exc


def is_pre_store_terminal(run_dir: Path, terminal: dict | None) -> bool:
    return (terminal is not None and terminal['outcome'] in ('cancelled_starting', 'failed_pre_actor', 'paused')
            and terminal['receipt_ref'] is None and not os.path.lexists(run_dir / 'session.sqlite3'))


def read_end_facts(run_dir: Path, manifest: dict) -> EndFacts:
    """How a current run ended: the supervisor's `campaign-watch-terminal/5`, verified against the
    `campaign-receipt/11` it binds (whose `driver_ref` names the `player-driver/11` summary), and the first
    `finish-up-request/1`. A run with no terminal has not ended."""
    _require_current_manifest(run_dir / 'manifest.json', manifest)
    watch, receipt = read_terminal(run_dir, manifest)
    return _live_ending(run_dir, manifest, watch, receipt)


def _live_ending(run_dir, manifest, terminal, receipt):
    finish = read_finish_up_request(run_dir, manifest['session'])
    if terminal is None:
        return EndFacts(ending_trigger=finish['cause'] if finish else None, finish_up=finish)
    outcome = terminal['outcome']
    return EndFacts(outcome=outcome, ending_trigger=finish['cause'] if finish else None,
                    paused=outcome == 'paused', pause_reason=terminal['reason'] if outcome == 'paused' else None,
                    normal_native_exit_zero=outcome in ('completed', 'orderly_stop'), finish_up=finish,
                    custody_failed=outcome == 'failed_post_actor')


def read_run(run_dir: Path, *, after_seq: int | None = None, settled_only: bool = True,
             memory_path: Path | None = None, digests: bool = True, change_cursor: int = 0,
             one_page: bool = False, read_hosts: bool = True) -> RunInputs:
    """The run's inputs. With `read_hosts=False` no host trace is opened: a live record decodes only what each
    trace appended since its recorded cursor (`pipeline.advance_host_traces`)."""
    run_dir = Path(run_dir)
    if not run_dir.is_dir():
        raise EvaluationError(f'{run_dir}: not a run directory')
    manifest = read_manifest(run_dir)
    terminal, receipt = read_terminal(run_dir, manifest)
    end = _live_ending(run_dir, manifest, terminal, receipt)
    if is_pre_store_terminal(run_dir, terminal):
        found = {name: file_sha256(run_dir / name) for name in ('manifest.json', 'watch-terminal.json')} if digests else {}
        return RunInputs(run_dir, manifest['session'], manifest, (), None, (), {}, {}, None, found, end,
                         terminal_only=True)

    closed_store, expected_settled, _ = _closed_store_target(run_dir, receipt)
    session, operations, watermark, change_cursor, evicted = _operation_pages(
        run_dir, op_cursor=after_seq or 0, change_cursor=change_cursor, one_page=one_page,
        closed_store=closed_store, expected_settled=expected_settled)
    if not read_hosts and one_page:
        if manifest['session'] != session:
            raise EvaluationError(f'{run_dir}: manifest session differs from the session database')
        return RunInputs(run_dir, session, manifest, tuple(operations), operations[-1].seq if operations else None,
                         (), {}, {}, None, end=end, settled_through=watermark, change_cursor=change_cursor, evicted=evicted)
    inputs = _read_run(run_dir, manifest, memory_path=memory_path, digests=digests, host_reader=read_host,
                       end_reader=lambda actors: end, carry_reader=read_carry, memory_reader=read_player_store,
                       operations_reader=lambda *_args, **_kwargs: (session, operations),
                       actor_directories=list_actor_dirs if read_hosts else lambda _run_dir: ())
    return replace(inputs, settled_through=watermark, change_cursor=change_cursor, evicted=evicted)


def _read_run(run_dir, manifest, *, host_reader, end_reader, carry_reader, memory_reader,
              operations_reader, actor_directories, after_seq=None, settled_only=False, memory_path=None, digests=True, actor_inputs=None):
    session, operations = operations_reader(run_dir, after_seq=after_seq, settled_only=settled_only)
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
    for name in actor_directories(run_dir):
        directory = actor_root / name
        trace = directory / 'host.jsonl'
        if not trace.is_file():
            if actor_inputs is not None:
                raise EvaluationError(f'{trace}: missing host trace for pinned actor inputs')
            continue
        actor, events = host_reader(trace, directory.name, session=manifest.get('session'))
        if host_reader is read_host and actor != directory.name:
            raise EvaluationError(f'{trace}: actor differs from its directory')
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
