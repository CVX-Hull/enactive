"""Read and evaluate indexed evidence using its registered record versions."""
from __future__ import annotations

from collections import Counter

from decimal import Decimal, InvalidOperation
from dataclasses import dataclass, replace as replace_event
from functools import partial
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from typing import Callable, Iterator, Mapping, Sequence

from harness.evaluation.core import sources
from harness.evaluation.core.host import (
    CREATING_TOOLS as CURRENT_CREATING_TOOLS, HostFacts, ToolCall, host_facts, returned_hits,
    returned_records as knowledge_records, typed_text,
)
from .archived_metrics import _row
from .archived_score import evaluate_archived_inputs
from .archived_timeline import ArchivedEventRow
from harness.evaluation.core.records import EvaluationError, EventRow, MetricRow, loads
from harness.evaluation.core.sources import (
    MANIFEST_SCHEMA, MAX_JSON_FILE_BYTES,
    EndFacts, HostEvent, MemoryFacts, RunInputs,
    _bound_knowledge, _connect_readonly, _iter_host, _manifest_document,
    _optional_json, _read_frozen_bytes, _read_run, read_json_file,
)
from harness.jsonio import canonical, strict_loads
from harness.trace import snapshot
from harness.trace.projection import valid_context
from harness.trace.stores import sealed
from harness.watch_terminal import verify_watch_terminal_on_disk

from .archive import (
    AGENDA_MANIFEST_SCHEMA, ATTEMPT_FOUR_MANIFEST_SCHEMA, BOARD_ARCHIVE_MANIFEST_SCHEMA, BOARD_MANIFEST_SCHEMAS,
    BOUND_TERMINAL_MANIFEST_SCHEMA, BOUND_TERMINAL_SCHEMA,
    HISTORICAL_DELIVERY_TELEMETRY, JOURNAL_MANIFEST_SCHEMAS, MANIFEST_SCHEMAS,
    ArchiveSession, accepted_versions, archive_entry,
)
from .knowledge import valid_archive_delivery
from . import journal as archived_journal
from .store import paged_store, read_operations

DRIVER_SCHEMA = 'player-driver/8'
RECEIPT_SCHEMA = 'campaign-receipt/8'
WATCH_TERMINAL_SCHEMA = 'campaign-watch-terminal/4'
BOUND_RECEIPT_SCHEMA = 'campaign-receipt/11'
BOUND_DRIVER_SCHEMA = 'player-driver/11'
LABEL_KEYS = ('arm', 'start', 'scenario', 'lineage', 'admission', 'world')


@dataclass(frozen=True)
class HistoricalMemoryFacts(MemoryFacts):
    programs: dict[str, dict] | None = None


def read_historical_journal(path: Path) -> MemoryFacts:
    return _read_historical_journal(path, archived_journal.read_connection, archived_journal.SCHEMA)


def read_historical_journal_v2(path: Path) -> MemoryFacts:
    return _read_historical_journal(path, archived_journal.read_connection_v2, archived_journal.SCHEMA_V2)


def _read_historical_journal(path: Path, decode, schema: str) -> MemoryFacts:
    connection = _connect_readonly(path)
    try:
        data = decode(connection, path)
    except (sqlite3.Error, archived_journal.StoreError) as exc:
        raise EvaluationError(f'{path}: cannot read {schema} ({exc})') from exc
    finally:
        connection.close()
    return MemoryFacts(path, {}, data['schema'], hints=tuple(data['hints']), calls=tuple(data['calls']))


MEMORY_SCHEMA = 'player-memory/2'

CREATING_TOOLS = (*CURRENT_CREATING_TOOLS, 'player_program_run')
RETIRED_MEMORY_READ_TOOLS = ('player_memory_query', 'player_memory_read', 'player_memory_context')
MEMORY_READ_TOOLS = (*RETIRED_MEMORY_READ_TOOLS, 'player_knowledge_read', 'player_knowledge_query')


def historical_host_facts(actors: Sequence[str], host: dict[str, Sequence[HostEvent]]) -> HostFacts:
    def cost(fields):
        usage = fields.get('usage')
        parts = usage.get('cost') if isinstance(usage, dict) else None
        total = parts.get('total') if isinstance(parts, dict) else None
        return float(total) if type(total) in (int, float) and total >= 0 else None

    return host_facts(actors, host, creating_tools=CREATING_TOOLS, response_cost=cost)


def returned_records(call: ToolCall) -> list[dict]:
    """Records from either a knowledge result or a retired memory tool."""
    value = call.result
    if (call.history is None and isinstance(value, dict) and isinstance(value.get('id'), str)
            and not isinstance(value.get('records'), list)):
        return [value]
    return knowledge_records(call)


def record_ids(call: ToolCall) -> list[str]:
    return [row['id'] for row in returned_records(call) or returned_hits(call)]


_WORD = re.compile(r'[^\W\d_]{3,}')


def names_record(text: str, record: dict) -> bool:
    """Whether every word of `text` occurs in the record's text or data. A word is three letters or more; two words
    match when they are equal or share their first five letters ("battery", "batteries"). It is a lexical pointer
    that knows nothing of the game: it finds where to look and decides nothing."""
    def words(value: str) -> set[str]:
        return set(_WORD.findall(value.casefold()))
    wanted = words(text)
    have = words(f"{record.get('text', '')} {json.dumps(record.get('data'), ensure_ascii=False)}")
    return bool(wanted) and all(any(w == h or len(w) >= 5 and w[:5] == h[:5] for h in have) for w in wanted)


@dataclass(frozen=True)
class RecordReference:
    """A later call of the reading actor that points at a returned record.

    `how` is `typed` (the call typed text that `names_record` finds in the record; `detail` is the text), `source`
    (it read a source the record cites; `detail` is the source ID) or `record` (a memory or handoff call named the
    record; `detail` is `supports`, `supersedes`, `read`, `context` or `handoff`). `repeated` says the actor had
    already typed that text, or read that source, before the memory read, so the read cannot be what prompted it.
    A reference is a place to look. It is not a finding that the record was used."""

    call: ToolCall
    record_id: str
    how: str
    detail: str
    repeated: bool


@dataclass(frozen=True)
class MemoryRead:
    """One memory read, what it returned and what its actor did around it.

    `request` is the actor's own request number (the N of its trace's `request-N`), of `actor_requests`. `held` holds
    the returned IDs the actor already had when it read: it wrote them, an earlier read of its own returned them, or
    the handoff context it started from carried them. `before` and `after` are the actor's other tool calls, in
    order; `after` runs to the end of its trace."""

    call: ToolCall
    request: int | None
    actor_requests: int
    records: tuple[dict, ...]
    held: frozenset[str]
    before: tuple[ToolCall, ...]
    after: tuple[ToolCall, ...]
    references: tuple[RecordReference, ...]


def _references(records: Sequence[dict], before: Sequence[ToolCall], after: Sequence[ToolCall]) -> list[RecordReference]:
    typed = {text.casefold() for call in before for text in typed_text(call)}
    sources = {call.arguments.get('source_id') for call in before if call.tool == 'player_source'}
    found = []
    for call in after:
        arguments = call.arguments
        written = arguments.get('record') if isinstance(arguments.get('record'), dict) else {}
        named = {  # how a memory or handoff call can name a record
            'supports': written.get('supports') if call.tool == 'player_memory_append' else None,
            'supersedes': [written.get('supersedes')] if call.tool == 'player_memory_append' else None,
            'read': [arguments.get('record_id')] if call.tool == 'player_memory_read' else None,
            'context': arguments.get('ids') if call.tool == 'player_memory_context' else None,
            'handoff': arguments.get('ids') if call.tool == 'player_handoff' else None}
        for record in records:
            for text in typed_text(call):
                if names_record(text, record):
                    found.append(RecordReference(call, record['id'], 'typed', text, text.casefold() in typed))
            cited = record.get('sources') if isinstance(record.get('sources'), list) else ()
            if call.tool == 'player_source' and arguments.get('source_id') in cited:
                found.append(RecordReference(call, record['id'], 'source', arguments['source_id'],
                    arguments['source_id'] in sources))
            for detail, ids in named.items():
                if isinstance(ids, list) and record['id'] in ids:
                    found.append(RecordReference(call, record['id'], 'record', detail, False))
    return found


def memory_reads(facts: HostFacts, carry: dict[str, frozenset[str]] | None = None) -> list[MemoryRead]:
    """Every finished memory read (`MEMORY_READ_TOOLS`) of a run, in actor and call order.

    `carry` is `sources.read_carry`: the IDs each handing-off actor's context carried. An actor starts holding what
    the actor before it carried. A failed, refused or unfinished read is not listed, as in `host_events`. Nothing
    here reads a game screen or judges use: it lists what a reviewer needs in order to judge it."""
    received = {taker: (carry or {}).get(giver, frozenset()) for giver, taker in zip(facts.actors, facts.actors[1:])}
    spans: dict[str, tuple[int, int]] = {}
    for request in facts.requests:
        if request.decision is None:continue
        low, high = spans.get(request.actor, (request.decision, request.decision))
        spans[request.actor] = (min(low, request.decision), max(high, request.decision))
    calls: dict[str, list[ToolCall]] = {}
    for call in facts.calls:
        calls.setdefault(call.actor, []).append(call)
    reads = []
    for actor in facts.actors:
        held = set(received.get(actor, ()))
        first, last = spans.get(actor, (1, 0))
        for position, call in enumerate(calls.get(actor, ())):
            if not call.finished or call.error or call.refused:
                continue
            value = call.result if isinstance(call.result, dict) else {}
            if call.tool == 'player_memory_append' and isinstance(value.get('id'), str):
                held.add(value['id'])
            if call.tool not in MEMORY_READ_TOOLS:
                continue
            records = tuple(returned_records(call))
            ids = {record['id'] for record in records}
            before, after = tuple(calls[actor][:position]), tuple(calls[actor][position + 1:])
            reads.append(MemoryRead(call, None if call.decision is None else call.decision - first + 1,
                last - first + 1, records, frozenset(held & ids), before, after,
                tuple(_references(records, before, after))))
            held |= ids
    return reads


def _historical_manifest(run_dir: Path, index: Path | None) -> tuple[dict, ArchiveSession]:
    path, manifest = _manifest_document(run_dir)
    found = manifest.get('schema')
    if found not in MANIFEST_SCHEMAS:
        raise EvaluationError(f'{path}: unsupported manifest version {found!r}; expected one of {", ".join(MANIFEST_SCHEMAS)}')
    entry = archive_entry(manifest, index=index)
    if entry is None:
        raise EvaluationError(f'{path}: {found} session {manifest.get("session")!r} is not listed for historical inspection')
    if entry.combination.inputs is not None and not valid_context(manifest.get('context')):
        raise EvaluationError(f'{path}: missing or invalid context axes')
    return manifest, entry


def read_historical_manifest(run_dir: Path, *, index: Path | None = None) -> dict:
    return _historical_manifest(Path(run_dir), index)[0]


def run_archive_entry(run_dir: Path, *, index: Path | None = None) -> ArchiveSession | None:
    """Select the historical reader for an offline tool with mixed inputs."""
    run_dir = Path(run_dir)
    if not (run_dir / 'manifest.json').exists():
        return None
    _, manifest = _manifest_document(run_dir)
    if manifest.get('schema') == MANIFEST_SCHEMA and archive_entry(manifest, index=index) is None:
        return None
    return _historical_manifest(run_dir, index)[1]


def briefing_shown_ids(event):
    """Read the archived redacted briefing's rows and inline article fact IDs."""
    if 'text' not in event:
        raise ValueError('delivered briefing event is missing its redacted text envelope')
    payload = strict_loads(event['text'].split('\n', 2)[1])
    rows = [*payload['world_situation']['rows'], *payload['leads'], *payload['index']]
    return ({row['id'] for row in rows if row['kind'] == 'fact'}
            | {identity for row in rows for identity in row.get('fact_ids', [])})


def _sealed_operations(run_dir, *, after_seq=None, settled_only=True):
    """Read a bound archive’s sealed operation store without live sidecars."""
    cursor = after_seq or 0
    operations = []
    with sealed(run_dir / snapshot.STORE) as db:
        store, operation_schema = paged_store(db, str(run_dir))
        while True:
            page = snapshot._read_transaction(db, cursor, 0, snapshot.DEFAULT_OP_PAGE_LIMIT, 1, store)
            if (page is None or page['version'] != store[0]
                    or loads(page['metadata']['schema'], str(run_dir)) != store[1]
                    or page['state']['sealed'] != 1):
                raise EvaluationError(f'{run_dir}: expected a sealed {store[1]} store')
            indexed = {row['id']: row for row in page['sources']}
            operations.extend(sources._operation(run_dir, row, indexed, operation_schema) for row in page['operations'])
            if not page['operations']:
                return page['state']['session'], operations
            cursor = page['operations'][-1]['seq']


def iter_historical_host(path: Path, actor_hint: str, entry: ArchiveSession | None, *,
                         partial_tail: bool = False, session: str | None = None) -> Iterator[HostEvent]:
    if entry is None:
        return sources.iter_host(path, actor_hint, partial_tail=partial_tail, session=session)
    if session is not None and session != entry.session:
        raise EvaluationError(f'{path}: requested session differs from archive entry')
    versions = entry.combination.versions
    telemetry = versions['host_telemetry']
    def validate(event, purposes, commit, where):
        if telemetry >= 14 and event['type'] in ('request-start', 'response-complete'):
            allowed = ('player', 'reflection') if telemetry == 14 else ('player',)
            sources._validate_attempt(event, purposes, commit, where, allowed)
        if telemetry >= 13:
            sources._validate_knowledge(event, entry.combination.inputs, where)

    events = _iter_host(path, actor_hint, partial_tail=partial_tail, session=entry.session,
                        expected=(versions['host'], telemetry), validate=validate)
    return (_interpret_host(event, telemetry) for event in events)


def _interpret_host(event: HostEvent, telemetry: int) -> HostEvent:
    fields = event.fields
    if event.type == 'context-cut' and fields.get('outcome') == 'applied':
        return replace_event(event, fields=dict(fields, outcome='cut'))
    if event.type in ('request-start', 'response-complete') and telemetry <= 13:
        key = fields.get('request_id')
        purpose = 'recall' if fields.get('request_role') == 'recall' or (
            isinstance(key, str) and key.startswith('recall-')) else 'player'
        return replace_event(event, purpose=purpose)
    if (event.type == 'knowledge-delivery' and telemetry in HISTORICAL_DELIVERY_TELEMETRY
            and fields.get('kind') in ('briefing', 'reminder') and 'outcome' not in fields):
        return replace_event(event, exposed=True)
    return event


def delivery_exposed(event: HostEvent, background=()) -> bool:
    fields = event.fields
    if (fields.get('receiving_player_request_id') or fields.get('request_id')) in background:
        return False
    return event.exposed is True or sources.is_delivered_exposure(fields, background)


def read_historical_host(path: Path, actor_hint: str, entry: ArchiveSession | None, *,
                         session: str | None = None) -> tuple[str, tuple[HostEvent, ...]]:
    events = tuple(iter_historical_host(path, actor_hint, entry, partial_tail=True, session=session))
    return events[0].actor, events


def _delivery_validator(schema):
    return valid_archive_delivery if schema == 'delivered-knowledge/4' else None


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
    if _bound_knowledge(directory, expected, delivery_schema, strict=True, validate=_delivery_validator(delivery_schema)) is None:
        raise EvaluationError(f'{directory / name}: missing frozen actor delivery')
    return {path.name: hashlib.sha256(data).hexdigest(), name: expected}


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
    return HistoricalMemoryFacts(path, records, MEMORY_SCHEMA, programs=programs)


def read_historical_carry(run_dir: Path) -> dict[str, frozenset[str]]:
    """Record and program IDs each handing-off actor carried, from its contexts/<id>.json."""
    carry: dict[str, frozenset[str]] = {}
    directory = run_dir / 'contexts'
    if not directory.is_dir():
        return carry
    for path in sorted(directory.glob('*.json')):
        packet = read_json_file(path)
        if not isinstance(packet, dict) or packet.get('schema') != 'player-handoff-context/1':
            found = packet.get('schema') if isinstance(packet, dict) else None
            raise EvaluationError(f'{path}: unsupported handoff context version {found!r}; expected player-handoff-context/1')
        knowledge = packet.get('knowledge') or {}
        ids = {node['id'] for key in ('records', 'programs') for node in knowledge.get(key, ()) if isinstance(node, dict) and 'id' in node}
        carry[packet['actor_id']] = frozenset(ids)
    return carry


@dataclass(frozen=True)
class ArchivedEndFacts(EndFacts):
    settled: tuple[dict, ...] = ()
    finishes: tuple[str | None, ...] = ()
    host_finish_failed: bool = False
    final_settled: dict | None = None


def _ending(receipt: dict, watch: dict, driver: dict) -> ArchivedEndFacts:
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
    return ArchivedEndFacts(receipt.get('outcome') if isinstance(receipt.get('outcome'), str) else None,
        ending.get('trigger') if isinstance(ending.get('trigger'), str) else None,
        paused=watch.get('reason') == 'operator_pause',
        pause_reason=reason if isinstance(reason, str) else None,
        settled=tuple(a['settled'] for a in actors if isinstance(a.get('settled'), dict)),
        finishes=tuple((a.get('player_finish') or {}).get('disposition') for a in actors),
        normal_native_exit_zero=normal_exit, host_finish_failed=host_failed,
        final_settled=final_actor.get('settled') if isinstance(final_actor.get('settled'), dict) else None)


def _bound_ending(run_dir: Path, manifest: dict, entry: ArchiveSession) -> EndFacts:
    """A sealed run whose `campaign-watch-terminal/5` binds its receipt and `driver_ref` summary: verified on disk
    without writing to the sealed directory, pinning the indexed receipt, terminal and driver schemas."""
    terminal_path = run_dir / 'watch-terminal.json'
    if terminal_path.is_symlink() or not terminal_path.is_file():
        raise EvaluationError(f'{terminal_path}: missing or symlinked watch-terminal.json')
    lineage = manifest.get('lineage')
    try:
        terminal, receipt = verify_watch_terminal_on_disk(run_dir, expected_session=manifest['session'],
            expected_claim_id=lineage.get('claim_id') if isinstance(lineage, dict) else None, fsync_dir=False)
    except (ValueError, OSError, KeyError) as exc:
        raise EvaluationError(f'{terminal_path}: {exc}') from exc
    versions = entry.combination.versions
    if terminal.get('schema') != versions['run_ending'] or versions['run_ending'] != BOUND_TERMINAL_SCHEMA:
        raise EvaluationError(f'{terminal_path}: expected {versions["run_ending"]!r}, found {terminal.get("schema")!r}')
    if receipt.get('schema') != versions['receipt'] or versions['receipt'] != BOUND_RECEIPT_SCHEMA:
        raise EvaluationError(f'{run_dir / "receipt.json"}: expected {versions["receipt"]!r}, found {receipt.get("schema")!r}')
    driver_ref = receipt.get('driver_ref')
    ref_name = driver_ref.get('ref') if isinstance(driver_ref, dict) else None
    ref_sha = driver_ref.get('sha256') if isinstance(driver_ref, dict) else None
    if (not isinstance(ref_name, str) or not ref_name or '/' in ref_name or '\\' in ref_name
            or ref_name in ('.', '..') or not isinstance(ref_sha, str) or len(ref_sha) != 64):
        raise EvaluationError(f'{run_dir / "receipt.json"}: missing or invalid driver_ref')
    driver_bytes = _read_frozen_bytes(run_dir, ref_name)
    driver_path = run_dir / ref_name
    if driver_bytes is None or len(driver_bytes) > MAX_JSON_FILE_BYTES:
        raise EvaluationError(f'{driver_path}: missing, symlinked or oversized driver summary')
    if hashlib.sha256(driver_bytes).hexdigest() != ref_sha:
        raise EvaluationError(f'{driver_path}: bytes differ from receipt driver_ref digest')
    driver = loads(driver_bytes, str(driver_path))
    if (not isinstance(driver, dict) or driver.get('schema') != versions['driver']
            or versions['driver'] != BOUND_DRIVER_SCHEMA or driver.get('session') != manifest['session']):
        raise EvaluationError(f'{driver_path}: expected {versions["driver"]!r} for session {manifest["session"]!r}')
    return ArchivedEndFacts(**vars(sources._live_ending(run_dir, manifest, terminal, receipt)))


def read_historical_end_facts(run_dir, manifest, *, entry=None, archived_actors=None):
    entry = entry if entry is not None else archive_entry(manifest)
    if entry is None:
        raise EvaluationError(f'{run_dir / "manifest.json"}: session is not listed for historical inspection')
    if entry.combination.versions['run_ending'] == BOUND_TERMINAL_SCHEMA:
        return _bound_ending(Path(run_dir), manifest, entry)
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
        fields = entry.combination.fields.get('run_ending', ())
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
    if archived_actors is not None:
        actor_rows = driver.get('actors')
        if (not isinstance(actor_rows, list)
                or any(not isinstance(row, dict) or not isinstance(row.get('actor_id'), str) for row in actor_rows)):
            raise EvaluationError(f'{receipt_path}: missing or invalid archived driver actor list')
        expected_actors = {row['actor_id'] for row in actor_rows}
        if expected_actors != set(archived_actors) or len(actor_rows) != len(archived_actors):
            raise EvaluationError(f'{receipt_path}: archived driver actor list differs from discovered actor directories')
    return _ending(receipt, watch, driver)


def _read_historical_inputs(run_dir, *, index, **kwargs):
    manifest, entry = _historical_manifest(run_dir, index)
    schema = manifest['schema']
    pinned = schema in (AGENDA_MANIFEST_SCHEMA, BOARD_ARCHIVE_MANIFEST_SCHEMA)
    cutover_archive = schema == ATTEMPT_FOUR_MANIFEST_SCHEMA
    journal = schema in JOURNAL_MANIFEST_SCHEMAS
    digest_journal = cutover_archive or schema == BOUND_TERMINAL_MANIFEST_SCHEMA
    return _read_run(run_dir, manifest,
        host_reader=partial(read_historical_host, entry=entry),
        end_reader=lambda actors: read_historical_end_facts(run_dir, manifest, entry=entry,
                                                           archived_actors=actors if pinned else None),
        carry_reader=sources.read_carry if journal or digest_journal else read_historical_carry,
        memory_reader=(read_historical_journal_v2 if digest_journal else
                       read_historical_journal if journal else read_historical_memory),
        operations_reader=_sealed_operations if digest_journal else read_operations,
        actor_directories=sources.list_actor_dirs if digest_journal else lambda directory:
            sorted(p.name for p in (directory/'actors').iterdir() if p.is_dir()) if (directory/'actors').is_dir() else (),
        actor_inputs=partial(_archive_actor_inputs, entry=entry) if pinned or cutover_archive else None,
        **kwargs), entry


def read_historical_run(run_dir: Path, *, index: Path | None = None, after_seq: int | None = None,
                        settled_only: bool = False, memory_path: Path | None = None,
                        digests: bool = True) -> RunInputs:
    return _read_historical_inputs(Path(run_dir), index=index, after_seq=after_seq,
                                   settled_only=settled_only, memory_path=memory_path, digests=digests)[0]


def read_historical_knowledge(directory, expected, schema, *, strict=True):
    """Verify a sealed delivery's pinned bytes and recorded schema."""
    return _bound_knowledge(directory, expected, schema, strict=strict, validate=_delivery_validator(schema))


def _opening_knowledge(run_dir, manifest, entry):
    versions = entry.combination.inputs
    schema = versions[1] if versions else {
        'campaign-run/12': 'delivered-knowledge/2',
        'campaign-run/10': 'delivered-knowledge/1',
        'campaign-run/7': 'delivered-knowledge/1',
    }.get(manifest['schema'])
    files = manifest.get('files')
    expected = files.get('delivered-knowledge.json') if isinstance(files, dict) else None
    if schema is None or not isinstance(expected, str):
        return None, None
    strict = manifest['schema'] in (*BOARD_MANIFEST_SCHEMAS, AGENDA_MANIFEST_SCHEMA, ATTEMPT_FOUR_MANIFEST_SCHEMA)
    value = _bound_knowledge(run_dir, expected, schema, strict=strict, validate=_delivery_validator(schema))
    if value is None:
        return None, None
    version = value.get('version')
    return (version if isinstance(version, str) and version else None), expected


def _retired_tool_events(facts: HostFacts, resolve: Callable[[float | None], int], *,
                         memory: MemoryFacts | None) -> list[EventRow]:
    events: list[EventRow] = []
    saved_by: dict[str, str] = {}
    for call in facts.calls:
        if not call.finished or call.error or call.refused:
            continue
        seq = resolve(call.wall)
        value = call.result if isinstance(call.result, dict) else {}
        if call.tool == 'player_memory_append' and isinstance(value.get('id'), str):
            events.append(ArchivedEventRow(seq, seq, 'memory_write', 'player_claim', None, dict(actor=call.actor,
                record_id=value['id'], record_kind=value.get('kind'), supports=len(value.get('supports') or ()),
                sources=len(value.get('sources') or ()), call=call.index)))
        elif call.tool in RETIRED_MEMORY_READ_TOOLS:
            events.append(EventRow(seq, seq, 'memory_read', 'harness', None, dict(actor=call.actor, tool=call.tool,
                record_ids=record_ids(call), call=call.index)))
        elif call.tool == 'player_program_save' and isinstance(value.get('id'), str):
            saved_by[value['id']] = call.actor
            events.append(ArchivedEventRow(seq, seq, 'program_save', 'player_claim', None, dict(actor=call.actor,
                program_id=value['id'], parent_id=value.get('parent_id'), call=call.index)))
    for call in facts.calls:
        if call.tool != 'player_program_run' or not call.finished or call.error or call.refused:
            continue
        seq = resolve(call.wall)
        value = call.result if isinstance(call.result, dict) else {}
        program_id = value.get('program_id') or call.arguments.get('program_id')
        author = saved_by.get(program_id)
        if author is None and isinstance(memory, HistoricalMemoryFacts) and program_id in (memory.programs or {}):
            author = memory.programs[program_id].get('actor_id')
        events.append(ArchivedEventRow(seq, seq, 'program_run', 'harness', None, dict(actor=call.actor, program_id=program_id,
            status=value.get('status'), run_id=value.get('run_id'), author=author,
            reused=None if author is None else author != call.actor, call=call.index)))
    return events


def _legacy_memory_metrics(events: Sequence[EventRow], reads: Sequence[EventRow], facts: HostFacts,
                           carry: Mapping[str, frozenset[str]], no_host: str | None) -> list[MetricRow]:
    rows: list[MetricRow] = []
    writes = [e for e in events if e.kind == 'memory_write']
    rows.append(_row('memory.writes', len(writes) if facts.present else None, len(writes), None, no_host))
    rows.append(_row('memory.reads', len(reads) if facts.present else None, len(reads), None, no_host))
    previous_actor = {actor: facts.actors[i - 1] for i, actor in enumerate(facts.actors) if i > 0}
    beyond: set[str] = set()  # distinct record IDs read that the reading actor's handoff context did not carry
    for actor in facts.actors:
        returned_ids = {r for e in reads if e.payload['actor'] == actor for r in e.payload['record_ids']}
        beyond |= returned_ids - carry.get(previous_actor.get(actor, ''), frozenset())
    written = {e.payload['record_id'] for e in writes}
    rows.append(_row('memory.retrieved_beyond_carry', min(1.0, len(beyond) / len(written)) if written else None, len(beyond),
        len(written), None if written else ('no_writes' if facts.present else no_host)))
    calls = {actor: sum(1 for c in facts.calls if c.actor == actor and not c.refused) for actor in facts.actors}
    late = sum(1 for e in writes if e.payload['call'] >= calls[e.payload['actor']] - 6)
    rows.append(_row('memory.late_write_share', late / len(writes) if writes else None, late, len(writes),
        None if writes else ('no_writes' if facts.present else no_host)))
    saves = [e for e in events if e.kind == 'program_save']
    runs = [e for e in events if e.kind == 'program_run']
    outcomes: dict[str, int] = {}
    for e in runs:
        outcomes[str(e.payload['status'])] = outcomes.get(str(e.payload['status']), 0) + 1
    rows.append(_row('programs.saved', len(saves) if facts.present else None, len(saves), None, no_host))
    rows.append(_row('programs.runs', len(runs) if facts.present else None, len(runs), None, no_host))
    reused = sum(1 for e in runs if e.payload['reused'])
    rows.append(_row('programs.reused', reused if facts.present else None, reused, None, no_host))
    if not facts.present or not outcomes:
        rows.append(_row('programs.outcomes', None if not facts.present else 0, len(runs), None,
            no_host or 'no_program_runs'))
    for status in sorted(outcomes):
        rows.append(_row('programs.outcomes', outcomes[status], outcomes[status], len(runs), key=status))
    kinds: dict[str, int] = {}
    for e in writes:
        kinds[str(e.payload['record_kind'])] = kinds.get(str(e.payload['record_kind']), 0) + 1
    if not kinds:
        rows.append(_row('memory.records', None if not facts.present else 0, 0, 0, no_host or 'no_writes'))
    for kind in sorted(kinds):
        rows.append(_row('memory.records', kinds[kind], kinds[kind], len(writes), key=kind))
    return rows


def _extend_metrics(rows: list[MetricRow], events: Sequence[EventRow], facts: HostFacts, *,
                    inputs: RunInputs) -> None:
    no_host = None if facts.present else 'no_host'
    agenda_calls = sum(1 for call in facts.calls if call.tool == 'player_agenda' and not call.refused)
    rows.append(_row('agenda.calls', agenda_calls if facts.present else None, agenda_calls, None, no_host))

    legacy_store = inputs.memory is not None and inputs.memory.schema == MEMORY_SCHEMA
    legacy_writes = any(event.kind in ('memory_write', 'program_save', 'program_run') for event in events)
    if inputs.manifest['schema'] not in JOURNAL_MANIFEST_SCHEMAS or legacy_store or legacy_writes:
        rows[:] = [row for row in rows if row.name != 'knowledge.reads']
        reads = [event for event in events if event.kind == 'memory_read']
        rows.extend(_legacy_memory_metrics(events, reads, facts, inputs.carry,
                                          None if facts.present else 'no_host_trace'))


def _usd(value: object) -> Decimal | None:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _archived_facts(manifest: dict, host: Mapping[str, Sequence[HostEvent]], actors: Sequence[str]) -> dict:
    labels = manifest.get('labels')
    labels = labels if isinstance(labels, dict) else {}
    files = manifest.get('files') if isinstance(manifest.get('files'), dict) else {}
    start = host[actors[0]][0].fields if actors and host.get(actors[0]) else {}
    accounting = manifest.get('accounting') if isinstance(manifest.get('accounting'), dict) else {}
    ceiling, prior = _usd(accounting.get('ceiling_usd')), _usd(accounting.get('prior_reserved_usd'))
    allowance = _usd(manifest['spend_limit_usd']) if 'spend_limit_usd' in manifest else (
        None if ceiling is None or prior is None else ceiling - prior)
    return dict(
        labels={key: labels.get(key) for key in LABEL_KEYS},
        manifest_schema=manifest.get('schema'),
        source_commit=manifest.get('source_commit'),
        model=start.get('model'), provider=start.get('provider'), effort=manifest.get('effort', start.get('effort')),
        route=start.get('provider_routing'),
        guide_sha256=files.get('context.txt'), assignment_sha256=files.get('prompt.txt'),
        limits=manifest.get('limits'), ending_reserve=manifest.get('ending_reserve'),
        wall_seconds=manifest.get('wall_seconds'), host_seconds=manifest.get('host_seconds'),
        max_hosts=manifest.get('max_hosts'),
        **({'max_actors': manifest['max_actors']} if 'max_actors' in manifest else {}),
        declared_ceiling_usd=None if ceiling is None else float(ceiling),
        prior_reserved_usd=None if prior is None else float(prior),
        spend_allowance_usd=None if allowance is None else float(allowance))


def _extend_facts(run: dict, manifest: dict, labels: Mapping[str, object] | None, inputs: RunInputs) -> None:
    run.clear()
    run.update(_archived_facts(manifest, inputs.host, inputs.actors))
    if not isinstance(manifest.get('labels'), dict) and labels is not None:
        run['labels'] = {key: labels.get(key) if key != 'world' else None for key in LABEL_KEYS}
    if manifest['schema'] not in (*BOARD_MANIFEST_SCHEMAS, AGENDA_MANIFEST_SCHEMA, 'campaign-run/13', 'campaign-run/12'):
        run['labels']['world'] = None
        if 'max_http_attempts' in manifest:
            run['max_http_attempts'] = manifest['max_http_attempts']


def evaluate_historical(run_dir, binding, root, memory_store=None, replace=False, *, index=None,
                        arm=None, external=None, created_wall=None, labels=None):
    """Derive an evaluation record in a separate output root from an indexed run."""
    run_dir, root = Path(run_dir), Path(root)
    if root.resolve().is_relative_to(run_dir.resolve()):
        raise EvaluationError(f'{root}: historical evaluation output must be outside the source run')
    inputs, entry = _read_historical_inputs(run_dir, index=index, memory_path=memory_store)
    if labels is None:
        labels = entry.labels if entry.labels is not None else (dict(arm=arm) if arm is not None else None)
    interpretation = {}
    if inputs.manifest['schema'] != ATTEMPT_FOUR_MANIFEST_SCHEMA:
        interpretation = dict(
            build_host_facts=historical_host_facts,
            extra_event_deriver=partial(_retired_tool_events, memory=inputs.memory),
            extend_metrics=partial(_extend_metrics, inputs=inputs),
            extend_facts=partial(_extend_facts, manifest=inputs.manifest, labels=labels, inputs=inputs))
    return evaluate_archived_inputs(inputs, binding, root, memory_store, replace, arm=arm or (labels or {}).get('arm'),
        external=external, created_wall=created_wall,
        opening_knowledge=_opening_knowledge(run_dir, inputs.manifest, entry), **interpretation)


REFLECTION_DIAGNOSTIC_CODES = ("tool_output", "oversized_output", "incomplete_stop", "json_syntax", "wire_shape",
    "base_revs_footprint", "unearned_ref", "board_stale", "invalid_board", "other_semantic", "fenced")


def reflection_diagnostic_summary(counts):
    return {"status": "recorded", "by_code": dict(sorted(counts.items()))} if counts else {
        "status": "not recorded", "by_code": None}

class ReflectionDiagnostics:
    def __init__(self):
        self.counts = Counter()

    def observe(self, kind, event, requests, path, line):
        if kind != "working-state-reflection-diagnostic":
            return
        code, identity = event.get("code"), event.get("request_id")
        if (code not in REFLECTION_DIAGNOSTIC_CODES or not isinstance(identity, str)
                or requests.get(identity, {}).get("purpose") != "reflection"):
            raise EvaluationError(f"Invalid reflection diagnostic: {path}:{line}")
        self.counts[code] += 1

    def summary(self):
        return reflection_diagnostic_summary(self.counts)


def summarize_reflection_diagnostics(reports):
    counts = Counter()
    recorded = 0
    for report in reports:
        if report["by_code"] is not None:
            counts.update(report["by_code"])
            recorded += 1
    return {**reflection_diagnostic_summary(counts),
            "recorded_traces": recorded, "not_recorded_traces": len(reports) - recorded}
