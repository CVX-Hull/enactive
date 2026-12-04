"""Read-only access to one run directory (docs/contracts/evaluation-record.md, Inputs).

Opens `session.sqlite3` read-only with a one-second busy timeout (`mode=ro`, or `immutable=1`
for a sealed read-only run directory whose write-ahead log is empty; see records.connect_readonly), reads
`actors/NNN/host.jsonl`, `manifest.json`, the handoff contexts and the run's
player-memory/2 store. A live run may grow while it is read: `after_seq` returns only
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

from ._archive_knowledge import valid_archive_delivery
from .records import EvaluationError, connect_readonly, loads

SESSION_SCHEMA = 'computer-session/1'
OPERATION_SCHEMA = 'computer-operation/1'
#: The current versions. Any other version of these records is an error naming the file and version, except where
#: the closed archive index below lists that exact version for that session.
HOST_SCHEMA = 'player-host/14'
HOST_TELEMETRY = 14
#: Admitted historical telemetry versions where `briefing` and `reminder` `knowledge-delivery` events predated `outcome`.
HISTORICAL_DELIVERY_TELEMETRY = frozenset((5, 8, 9, 11))
MANIFEST_SCHEMA = 'campaign-run/16'
BOARD_ARCHIVE_MANIFEST_SCHEMA = 'campaign-run/15'
BOARD_MANIFEST_SCHEMAS = (MANIFEST_SCHEMA, BOARD_ARCHIVE_MANIFEST_SCHEMA)
AGENDA_MANIFEST_SCHEMA = 'campaign-run/14'
CURRENT_INPUTS = ('player-host-inputs/6', 'delivered-knowledge/5', 'player-knowledge/5')
#: These package versions use player-journal/1 and player-handoff-context/2.
JOURNAL_MANIFEST_SCHEMAS = (*BOARD_MANIFEST_SCHEMAS, AGENDA_MANIFEST_SCHEMA, 'campaign-run/13', 'campaign-run/12', 'campaign-run/10')
RECEIPT_SCHEMA = 'campaign-receipt/8'
DRIVER_SCHEMA = 'player-driver/8'
WATCH_TERMINAL_SCHEMA = 'campaign-watch-terminal/4'
MEMORY_SCHEMA = 'player-memory/2'
CONTEXT_SCHEMA = 'player-handoff-context/2'
BUSY_TIMEOUT_SECONDS = 1.0
#: Bounds of one JSON file and of one host trace (4096 traces and 8 GiB are `host-summary`'s selection bounds).
MAX_JSON_FILE_BYTES = 16 * 1024 * 1024
MAX_HOST_LINE_BYTES = 64 * 1024 * 1024
MAX_HOST_EVENTS = 2_000_000

#: The closed archive index (S-MIGRATION, closed archive reads): the sealed sessions the evaluator reads, keyed by
#: session ID, each with the record versions its files carry and, for the `campaign-run/4` sessions, the operator
#: labels their manifests predate. The index is closed; adding a session is an owner decision.
#:
#: An entry's presence does not by itself make an old version readable. The reader accepts an old version of a
#: record only where the index lists that exact version for that session.
ARCHIVE_INDEX = Path(__file__).resolve().parents[3] / 'data' / 'evaluation' / 'archive-sessions.json'
ARCHIVE_INDEX_SCHEMA = 'archive-sessions/1'
#: What `versions` names in an index entry: the manifest, the receipt, the receipt's driver record, the host traces
#: with their telemetry version, and the run-ending record (`watch-terminal.json`).
ARCHIVE_VERSION_KEYS = ('manifest', 'receipt', 'driver', 'host', 'host_telemetry', 'run_ending')


@dataclass(frozen=True)
class ArchiveCombination:
    """One accepted set of record versions. `fields` names, for each record whose version here is not the current
    one, the fields read from it; `labels` says whether its entries carry the operator labels."""

    versions: dict
    fields: dict[str, tuple[str, ...]]
    labels: bool = False
    inputs: tuple[str, str, str] | None = None


#: An old manifest is returned whole, as a current one is; its fields are the ones `read_run`, `facts.run_facts`
#: and the viewer take from a manifest. Before the dollar limit, the manifest's `accounting` recorded the
#: worst-case reservation that `facts.run_facts` uses to derive the spend allowance.
_MANIFEST_4 = ('schema', 'session', 'player_store', 'source_commit', 'effort', 'files', 'accounting', 'limits',
               'ending_reserve', 'wall_seconds', 'host_seconds', 'max_hosts', 'max_http_attempts')
_MANIFEST_5 = (*_MANIFEST_4, 'labels')
_MANIFEST_10 = (*(key for key in _MANIFEST_5 if key not in ('accounting', 'max_http_attempts')),
                'spend_limit_usd', 'total_host_seconds', 'private_files')
_MANIFEST_12 = (*_MANIFEST_10, 'live_knowledge_updates')
#: `read_end_facts` takes `outcome`, `normal_native_exit_zero` and `driver`; host-summary takes the rest.
_RECEIPT_3 = ('session', 'source_commit', 'outcome', 'normal_save_claimed_by_harness', 'native_absence_verified',
              'normal_native_exit_zero', 'deciding_hosts_quiescent', 'input_authority_revoked', 'driver')
#: `read_end_facts` takes `actors` (each one's `settled` and `player_finish`) and `ending_request`; host-summary
#: takes the rest.
_DRIVER_3 = ('schema', 'outcome', 'attempts_charged', 'host_seconds_used', 'configured_estimate_usd',
             'missing_usage_attempts', 'actors', 'ending_request')
_DRIVER_4 = (*_DRIVER_3, 'reported_usd', 'unpriced_requests', 'unpriced_request_usd', 'spent_usd', 'spend_complete')
_DRIVER_5 = (*_DRIVER_4, 'unpriced_recall_requests', 'unpriced_recall_request_usd')
_RECEIPT_7 = (*_RECEIPT_3, 'cleanup', 'accounting', 'started_wall', 'ended_wall', 'elapsed_seconds')
_DRIVER_7 = (*_DRIVER_5, 'observed_attempts', 'observed_recall_attempts',
             'reflection_requests_used', 'reflection_reported_usd', 'reflection_unpriced_requests')
_COST_ARCHIVE_FIELDS = dict(receipt=_RECEIPT_7, driver=_DRIVER_7)
#: An old host trace is returned whole, event by event, as a current one is. These are the `host-start` fields
#: the reader checks (`schema`, `telemetry_version`, `session`) and the ones the reader and `facts.run_facts` take.
#: Nothing else differs for a reader: the dollar-limit fields a current trace adds are read by no evaluator code.
_HOST_3 = ('schema', 'telemetry_version', 'session', 'actor_id', 'model', 'provider', 'effort', 'provider_routing')
_SHARED = dict(receipt=_RECEIPT_3, driver=_DRIVER_3, host=_HOST_3)
#: Every accepted historical combination, bound to exact sealed session IDs. An index entry with any other is an error
#: at load. `read_end_facts` applies the receipt, driver and run-ending fields and takes nothing else from an old
#: record.
ARCHIVE_COMBINATIONS = (
    # The 30 development-loop sessions. Their manifests predate the operator labels, which the index holds, and
    # their terminals predate Pause reasons.
    ArchiveCombination(
        dict(manifest='campaign-run/4', receipt='campaign-receipt/3', driver='player-driver/3', host='player-host/3',
             host_telemetry=3, run_ending='campaign-watch-terminal/2'),
        dict(_SHARED, manifest=_MANIFEST_4, run_ending=('reason',)),
        labels=True),
    # The 22 sessions whose terminal is one version old. `session` is checked against the manifest's.
    ArchiveCombination(
        dict(manifest='campaign-run/5', receipt='campaign-receipt/3', driver='player-driver/3', host='player-host/3',
             host_telemetry=3, run_ending='campaign-watch-terminal/3'),
        dict(_SHARED, manifest=_MANIFEST_5, run_ending=('session', 'reason', 'pause_reason'))),
    # The two sessions of the supervised launch check: only their run-ending record is current.
    ArchiveCombination(
        dict(manifest='campaign-run/5', receipt='campaign-receipt/3', driver='player-driver/3', host='player-host/3',
             host_telemetry=3, run_ending='campaign-watch-terminal/4'),
        dict(_SHARED, manifest=_MANIFEST_5)),
    # Owner decision, 13 November 2026: the one sealed dollar-limit run.
    ArchiveCombination(
        dict(manifest='campaign-run/6', receipt='campaign-receipt/4', driver='player-driver/4', host='player-host/4',
             host_telemetry=4, run_ending='campaign-watch-terminal/4'),
        dict(manifest=(*(key for key in _MANIFEST_5 if key != 'accounting'), 'spend_limit_usd'),
             receipt=_RECEIPT_3, driver=_DRIVER_4, host=_HOST_3)),
    # Memory adoption #463 preserves these exact sealed pre-migration sessions.
    ArchiveCombination(
        dict(manifest='campaign-run/7', receipt='campaign-receipt/5', driver='player-driver/5', host='player-host/5',
             host_telemetry=5, run_ending='campaign-watch-terminal/4'),
        dict(manifest=(*(key for key in _MANIFEST_5 if key != 'accounting'), 'spend_limit_usd'),
             receipt=_RECEIPT_3, driver=_DRIVER_5, host=_HOST_3)),
    # #835 preserves 12 sealed sessions whose manifests predate the world label. Their host traces are one
    # version old since #838: they predate delivery of a newer knowledge version to a running actor.
    ArchiveCombination(
        dict(manifest='campaign-run/10', receipt='campaign-receipt/7', driver='player-driver/7', host='player-host/8',
             host_telemetry=8, run_ending='campaign-watch-terminal/4'),
        dict(_COST_ARCHIVE_FIELDS, manifest=_MANIFEST_10, host=_HOST_3)),
    # Owner decision, 22 November 2026: #889's sealed live validation and initial zero-spend aborted launch.
    ArchiveCombination(
        dict(manifest='campaign-run/12', receipt='campaign-receipt/7', driver='player-driver/7', host='player-host/9',
             host_telemetry=9, run_ending='campaign-watch-terminal/4'),
        dict(_COST_ARCHIVE_FIELDS, manifest=_MANIFEST_12, host=_HOST_3)),
    # Owner decision, 24 November 2026: #896's 11 sealed seven-day campaign admissions (`campaign-run/12`, `player-host/11`).
    ArchiveCombination(
        dict(manifest='campaign-run/12', receipt='campaign-receipt/7', driver='player-driver/7', host='player-host/11',
             host_telemetry=11, run_ending='campaign-watch-terminal/4'),
        dict(_COST_ARCHIVE_FIELDS, manifest=_MANIFEST_12, host=_HOST_3)),
    # Owner-approved sealed #963 validation and #998 multi-day admissions.
    ArchiveCombination(
        dict(manifest='campaign-run/13', receipt='campaign-receipt/7', driver='player-driver/7', host='player-host/12',
             host_telemetry=12, run_ending='campaign-watch-terminal/4'),
        dict(_COST_ARCHIVE_FIELDS, manifest=(*_MANIFEST_12, 'context'), host=_HOST_3),
        inputs=('player-host-inputs/4', 'delivered-knowledge/3', 'player-knowledge/3')),
    # Sealed continuous-memory and post-Wave-S2 validation admissions.
    ArchiveCombination(
        dict(manifest=AGENDA_MANIFEST_SCHEMA, receipt='campaign-receipt/7', driver='player-driver/7',
             host='player-host/13', host_telemetry=13, run_ending='campaign-watch-terminal/4'),
        dict(_COST_ARCHIVE_FIELDS, manifest=(*_MANIFEST_12, 'context'), host=_HOST_3),
        inputs=('player-host-inputs/5', 'delivered-knowledge/4', 'player-knowledge/4')),
    # Owner-approved Strategic Board sessions from #1104, #1115, #1128, #1142 and #1156.
    ArchiveCombination(
        dict(manifest=BOARD_ARCHIVE_MANIFEST_SCHEMA, receipt='campaign-receipt/7', driver='player-driver/7',
             host='player-host/14', host_telemetry=14, run_ending='campaign-watch-terminal/4'),
        dict(_COST_ARCHIVE_FIELDS, manifest=(*_MANIFEST_12, 'context', 'reflection')),
        inputs=('player-host-inputs/6', 'delivered-knowledge/5', 'player-knowledge/5')),
)
INPUTS_BY_MANIFEST = {MANIFEST_SCHEMA: CURRENT_INPUTS, **{
    c.versions['manifest']: c.inputs for c in ARCHIVE_COMBINATIONS if c.inputs is not None}}
#: The manifest versions `read_manifest` names when it refuses one: the archived ones, then the current one.
MANIFEST_SCHEMAS = tuple(dict.fromkeys([*(c.versions['manifest'] for c in ARCHIVE_COMBINATIONS), MANIFEST_SCHEMA]))


@dataclass(frozen=True)
class ArchiveSession:
    """One entry of the archive index."""

    session: str
    study: str
    run: str
    combination: ArchiveCombination
    labels: dict | None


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
                or (schema == 'delivered-knowledge/4' and not valid_archive_delivery(value))):
            raise EvaluationError(f'{path}: expected {schema}')
    except EvaluationError:
        if strict:
            raise
        return None
    return value


def _archive_actor_inputs(directory: Path, entry: ArchiveSession, actor: str) -> dict[str, str]:
    frozen_schema, delivery_schema, _ = entry.combination.inputs
    path = directory / 'frozen.json'
    data = _read_frozen_bytes(directory, path.name)
    if data is None or len(data) > MAX_JSON_FILE_BYTES:
        raise EvaluationError(f'{path}: missing or oversized frozen actor inputs')
    frozen = loads(data, str(path))
    if not isinstance(frozen, dict) or frozen.get('schema') != frozen_schema:
        raise EvaluationError(f'{path}: expected {frozen_schema}')
    if frozen.get('actor_id') != actor or frozen.get('session') != entry.session:
        raise EvaluationError(f'{path}: actor or session differs from the archived host trace')
    files = frozen.get('files')
    name = 'delivered-knowledge.json'
    expected = files.get(name) if isinstance(files, dict) else None
    if not isinstance(expected, str):
        raise EvaluationError(f'{path}: missing bound {name} digest')
    if read_bound_knowledge(directory, expected, delivery_schema, strict=True) is None:
        raise EvaluationError(f'{directory / name}: missing frozen actor delivery')
    return {path.name: hashlib.sha256(data).hexdigest(), name: expected}


def read_manifest(run_dir: Path) -> dict:
    from harness.trace.projection import valid_context

    path = run_dir / 'manifest.json'
    if not path.is_file():
        raise EvaluationError(f'{path}: missing campaign-run manifest')
    value = read_json_file(path)
    if not isinstance(value, dict) or value.get('schema') not in MANIFEST_SCHEMAS:
        found = value.get('schema') if isinstance(value, dict) else None
        raise EvaluationError(f'{path}: unsupported manifest version {found!r}; expected one of {", ".join(MANIFEST_SCHEMAS)}')
    if archive_entry(value) is None and value['schema'] != MANIFEST_SCHEMA:
        raise EvaluationError(f'{path}: {value["schema"]} is read only for the sealed sessions that '
            f'{ARCHIVE_INDEX.name} lists with that version; session {value.get("session")!r} is not listed')
    if value['schema'] in INPUTS_BY_MANIFEST and not valid_context(value.get('context')):
        raise EvaluationError(f'{path}: missing or invalid context axes')
    return value


def archive_sessions() -> dict[str, ArchiveSession]:
    """The closed archive index, by session ID. The whole index is checked on every load: an entry whose versions
    are not one of `ARCHIVE_COMBINATIONS`, or whose shape is not that combination's, is an error naming the index."""
    path = ARCHIVE_INDEX
    if not path.is_file():
        raise EvaluationError(f'{path}: missing archive index')
    value = read_json_file(path)
    found = value.get('schema') if isinstance(value, dict) else None
    if found != ARCHIVE_INDEX_SCHEMA or not isinstance(value.get('sessions'), dict):
        raise EvaluationError(f'{path}: unsupported archive index version {found!r}; expected {ARCHIVE_INDEX_SCHEMA}')
    sessions = {}
    for session, entry in value['sessions'].items():
        versions = entry.get('versions') if isinstance(entry, dict) else None
        combination = (next((c for c in ARCHIVE_COMBINATIONS if c.versions == versions), None)
                       if isinstance(versions, dict) and type(versions.get('host_telemetry')) is int else None)
        if combination is None:
            raise EvaluationError(f'{path}: session {session!r} records a version combination that is not accepted: {versions!r}')
        expected = {'study', 'run', 'versions'} | ({'labels'} if combination.labels else set())
        if (set(entry) != expected or not isinstance(entry['study'], str) or not isinstance(entry['run'], str)
                or not isinstance(entry.get('labels', {}), dict)):
            raise EvaluationError(f'{path}: session {session!r} must hold exactly {", ".join(sorted(expected))}')
        sessions[session] = ArchiveSession(session, entry['study'], entry['run'], combination, entry.get('labels'))
    return sessions


def archive_entry(manifest: dict) -> ArchiveSession | None:
    """The index entry of this manifest's session, when the index lists exactly this manifest version for it."""
    session = manifest.get('session')
    entry = archive_sessions().get(session) if isinstance(session, str) else None
    if entry is not None and entry.combination.versions['manifest'] != manifest.get('schema'):
        raise EvaluationError(f'{ARCHIVE_INDEX.name}: session {session!r} requires manifest '
            f'{entry.combination.versions["manifest"]!r}, found {manifest.get("schema")!r}')
    return entry


def run_archive_entry(run_dir: Path) -> ArchiveSession | None:
    """Admit the manifest beside a trace, if present, and return its exact archive entry if indexed."""
    return archive_entry(read_manifest(Path(run_dir))) if (Path(run_dir) / 'manifest.json').exists() else None


def accepted_versions(entry: ArchiveSession | None, record: str, current: str | int) -> tuple[str | int, ...]:
    """The exact record version in the admitted archive tuple, or the current version."""
    return (entry.combination.versions[record] if entry is not None else current,)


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
    event is not a `host-start`) or `version` (a `host-start` of a schema or telemetry version that is neither the
    current one nor the one the archive index lists for the trace's session)."""

    def __init__(self, message: str, kind: str) -> None:
        super().__init__(message)
        self.kind = kind


def attempt_purpose(fields: dict, telemetry: int | None) -> str:
    """Classify an admitted HTTP attempt using its telemetry generation's discriminator."""
    if telemetry == HOST_TELEMETRY:
        return fields['purpose']
    key = fields.get('request_id')
    return 'recall' if fields.get('request_role') == 'recall' or (
        isinstance(key, str) and key.startswith('recall-')) else 'player'


def background_requests(events) -> dict[str, str]:
    telemetry = events[0].fields.get('telemetry_version') if events else None
    return {e.fields['request_id']: purpose for e in events if e.type == 'request-start'
        and isinstance(e.fields.get('request_id'), str)
        and (purpose := attempt_purpose(e.fields, telemetry)) != 'player'}


def is_delivered_exposure(fields: dict, host_telemetry: int | None, background=()) -> bool:
    """Whether a `knowledge-delivery` event records a placement the player actually received.

    Current deliveries always carry an explicit `outcome`, including `empty-suppressed` for an update without
    substantive changes. Some admitted historical traces emitted `briefing` and `reminder` rows without
    `outcome`.
    """
    kind = fields.get('kind')
    if (kind not in ('briefing', 'reminder', 'update')
            or (fields.get('receiving_player_request_id') or fields.get('request_id')) in background):
        return False
    if fields.get('outcome') == 'delivered':
        return True
    return (host_telemetry in HISTORICAL_DELIVERY_TELEMETRY
            and kind in ('briefing', 'reminder')
            and 'outcome' not in fields)


def iter_host(path: Path, actor_hint: str, *, partial_tail: bool = False,
              entry: ArchiveSession | None = None, session: str | None = None) -> Iterator[HostEvent]:
    """Stream one current or indexed host trace: the one offline parser of `host.jsonl` (the evaluator, the viewer and
    host-summary). The supervisor's live incremental reader in tools/campaign_player.py stays separate because
    evaluation never gates the control path (ADR008).

    `entry` is the archive index entry of the session the trace belongs to, when it has one. An older trace is read
    only as the version that entry lists, and only when its `host-start` names that session.

    Bounded: a line over `MAX_HOST_LINE_BYTES`, or more than `MAX_HOST_EVENTS` lines, is an error. A blank line is
    skipped. A duplicate key, a non-finite number or an event without a string `type` is an error. An unterminated
    final line that does not parse is an error too, unless `partial_tail` (a trace may still be appending) ignores
    it. A newline-terminated malformed line is always an error."""
    actor = actor_hint
    count = 0
    purposes = {}
    inputs = None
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
                expected = (accepted_versions(entry, 'host', HOST_SCHEMA)[0],
                            accepted_versions(entry, 'host_telemetry', HOST_TELEMETRY)[0])
                named = event.get('session')
                if type(found[1]) is not int or found != expected or (
                        entry is not None and named != entry.session) or (session is not None and named != session):
                    raise HostTraceUnsupported(f"{path}: unsupported host trace version {found[0]!r}/{found[1]!r}; "
                        f"expected {expected[0]} telemetry {expected[1]} for the admitted session", 'version')
                inputs = entry.combination.inputs if entry is not None else CURRENT_INPUTS
                inputs = inputs if found[1] >= 13 else None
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


def read_host(path: Path, actor_hint: str, entry: ArchiveSession | None = None, *, session: str | None = None) -> tuple[str, tuple[HostEvent, ...]]:
    """One whole host trace and its actor (the `host-start`'s `actor_id`, else `actor_hint`). A trace may
    still be appending, so an unterminated final line that does not parse is ignored on every pass, live or final.
    `entry` is its session's archive index entry, as in `iter_host`."""
    events = tuple(iter_host(path, actor_hint, partial_tail=True, entry=entry, session=session))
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


def read_historical_memory(path: Path) -> MemoryFacts:
    """Read a player-memory/2 store: only authorship and structure, never the PNG blobs."""
    connection = _connect_readonly(path)
    try:
        version = connection.execute('PRAGMA user_version').fetchone()[0]
        schemas = [row[0] for row in connection.execute('SELECT schema FROM metadata')]
        if version != 2 or schemas != [MEMORY_SCHEMA]:
            raise EvaluationError(f'{path}: unsupported player memory version (user_version {version}, '
                f'schema {schemas!r}); expected {MEMORY_SCHEMA}')
        records = {}
        for identity, document in connection.execute('SELECT id,document FROM records ORDER BY rowid'):
            records[identity] = loads(document, f'{path}:records:{identity}')
        programs = {}
        for identity, document in connection.execute('SELECT id,document FROM programs ORDER BY rowid'):
            programs[identity] = loads(document, f'{path}:programs:{identity}')
    except sqlite3.Error as exc:
        raise EvaluationError(f'{path}: cannot read {MEMORY_SCHEMA} ({exc})') from exc
    finally:
        connection.close()
    return MemoryFacts(path, records, programs)


def read_carry(run_dir: Path, *, historical: bool = False) -> dict[str, frozenset[str]]:
    """Record and program IDs each handing-off actor carried, from its contexts/<id>.json."""
    carry: dict[str, frozenset[str]] = {}
    directory = run_dir / 'contexts'
    if not directory.is_dir():
        return carry
    for path in sorted(directory.glob('*.json')):
        packet = read_json_file(path)
        if not isinstance(packet, dict) or packet.get('schema') != ('player-handoff-context/1' if historical else CONTEXT_SCHEMA):
            found = packet.get('schema') if isinstance(packet, dict) else None
            raise EvaluationError(f'{path}: unsupported handoff context version {found!r}; expected {CONTEXT_SCHEMA}')
        if not historical and (packet.get('summary_is_hint') is not True or 'knowledge' in packet or 'ids' in packet):
            raise EvaluationError(f'{path}: unsupported current handoff hint shape')
        knowledge = (packet.get('knowledge') or {}) if historical else {}
        ids = {node['id'] for key in ('records', 'programs') for node in knowledge.get(key, ()) if isinstance(node, dict) and 'id' in node}
        carry[packet['actor_id']] = frozenset(ids)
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


def read_end_facts(run_dir: Path, manifest: dict, *, archived_actors: list[str] | None = None) -> EndFacts:
    """`receipt.json` (campaign-receipt/8, with its player-driver/8 record) and `watch-terminal.json`
    (campaign-watch-terminal/4), when the run has ended. An older receipt, driver record or terminal is read only
    for a session the archive index lists with this manifest's version and that record's version, and then only
    the fields its combination names: a terminal's `session`, when named, must be the manifest's. The owner Pause
    is the terminal's `reason == 'operator_pause'`."""
    entry = archive_entry(manifest)
    if manifest.get('schema') == BOARD_ARCHIVE_MANIFEST_SCHEMA and entry is None:
        raise EvaluationError(f'{run_dir / "manifest.json"}: Board archive session is not listed')
    receipt_path = run_dir / 'receipt.json'
    receipt = _optional_json(receipt_path, accepted_versions(entry, 'receipt', RECEIPT_SCHEMA)) or {}
    watch_path = run_dir / 'watch-terminal.json'
    watch = _optional_json(watch_path, accepted_versions(entry, 'run_ending', WATCH_TERMINAL_SCHEMA)) or {}
    session = manifest.get('session')
    if receipt:
        if not isinstance(session, str) or not session:
            raise EvaluationError(f'{run_dir / "manifest.json"}: expected a non-empty session for receipt.json')
        if receipt.get('session') != session:
            raise EvaluationError(f'{receipt_path}: session differs from the manifest session {session!r}')
    if watch:
        fields = () if watch['schema'] == WATCH_TERMINAL_SCHEMA else entry.combination.fields['run_ending']
        if (watch['schema'] == WATCH_TERMINAL_SCHEMA or 'session' in fields) and watch.get('session') != session:
            raise EvaluationError(f'{watch_path}: {watch["schema"]} session '
                f'{watch.get("session")!r} differs from the manifest session {session!r}')
        if watch['schema'] == WATCH_TERMINAL_SCHEMA:
            if not receipt or canonical(watch.get('custodian_receipt'), sort_keys=True) != canonical(receipt, sort_keys=True):
                raise EvaluationError(f'{watch_path}: custodian receipt differs from receipt.json')
        else:
            watch = {key: watch.get(key) for key in fields}
    if receipt and receipt['schema'] != RECEIPT_SCHEMA:
        receipt = {key: receipt.get(key) for key in entry.combination.fields['receipt']}
    driver = receipt.get('driver') if isinstance(receipt.get('driver'), dict) else {}
    if driver:
        drivers = accepted_versions(entry, 'driver', DRIVER_SCHEMA)
        if driver.get('schema') not in drivers:
            raise EvaluationError(f'{run_dir / "receipt.json"}: unsupported driver record version '
                f'{driver.get("schema")!r}; expected {" or ".join(drivers)}')
        if driver['schema'] != DRIVER_SCHEMA:
            driver = {key: driver[key] for key in entry.combination.fields['driver'] if key in driver}
    if manifest.get('schema') == MANIFEST_SCHEMA and receipt:
        for field in ('lineage_head', 'spend_authorization'):
            if receipt.get(field) != manifest.get(field) or (driver and driver.get(field) != manifest.get(field)):
                raise EvaluationError(f'{receipt_path}: {field} differs from the frozen campaign package')
    if archived_actors is not None:
        actor_rows = driver.get('actors')
        if (not isinstance(actor_rows, list)
                or any(not isinstance(row, dict) or not isinstance(row.get('actor_id'), str) for row in actor_rows)):
            raise EvaluationError(f'{receipt_path}: missing or invalid archived driver actor list')
        expected_actors = {row['actor_id'] for row in actor_rows}
        if expected_actors != set(archived_actors) or len(actor_rows) != len(archived_actors):
            raise EvaluationError(f'{receipt_path}: archived driver actor list differs from discovered actor directories')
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
    entry = archive_entry(manifest)
    pinned_inputs = entry is not None and manifest['schema'] in (AGENDA_MANIFEST_SCHEMA, BOARD_ARCHIVE_MANIFEST_SCHEMA)
    for directory in sorted(p for p in actor_root.iterdir() if p.is_dir()) if actor_root.is_dir() else ():
        trace = directory / 'host.jsonl'
        if not trace.is_file():
            if pinned_inputs:
                raise EvaluationError(f'{trace}: missing archived host trace')
            continue
        actor, events = read_host(trace, directory.name, entry, session=manifest.get('session'))
        if pinned_inputs:
            for name, sha256 in _archive_actor_inputs(directory, entry, actor).items():
                found[f'actors/{directory.name}/{name}'] = sha256 if digests else ''
        if actor in host:
            raise EvaluationError(f'{trace}: actor {actor} appears in two host traces')
        host[actor] = events
        actors.append(actor)
        found[f'actors/{directory.name}/host.jsonl'] = digest(trace)
    end = read_end_facts(run_dir, manifest, archived_actors=actors if pinned_inputs else None)
    selected = memory_path
    if selected is None and isinstance(manifest.get('player_store'), str):
        candidate = Path(manifest['player_store'])
        candidate = candidate if candidate.is_absolute() else run_dir / candidate
        selected = candidate if candidate.is_file() else None
    legacy_memory = manifest['schema'] not in JOURNAL_MANIFEST_SCHEMAS
    memory = (read_historical_memory(Path(selected)) if legacy_memory else read_player_store(Path(selected))) if selected is not None else None
    if selected is not None:
        found['player-memory'] = digest(Path(selected))
    return RunInputs(run_dir, session, manifest, tuple(operations), operations[-1].seq if operations else None,
        tuple(actors), host, read_carry(run_dir, historical=legacy_memory), memory, found, end)
