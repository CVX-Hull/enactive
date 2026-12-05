"""Read and evaluate indexed evidence using its registered record versions."""
from __future__ import annotations

from dataclasses import replace as replace_event
from functools import partial
import hashlib
from pathlib import Path
import sqlite3
from typing import Iterator

from harness.evaluation.core import sources
from harness.evaluation.core.facts import LABEL_KEYS
from harness.evaluation.core.pipeline import _evaluate_inputs
from harness.evaluation.core.records import EvaluationError, loads
from harness.evaluation.core.sources import (
    DRIVER_SCHEMA, MANIFEST_SCHEMA, MAX_JSON_FILE_BYTES, RECEIPT_SCHEMA, WATCH_TERMINAL_SCHEMA,
    HostEvent, MemoryFacts, RunInputs,
    _bound_knowledge, _connect_readonly, _ending, _iter_host, _manifest_document,
    _optional_json, _read_frozen_bytes, _read_run, read_json_file,
)
from harness.jsonio import canonical
from harness.trace.projection import valid_context

from .archive import (
    AGENDA_MANIFEST_SCHEMA, BOARD_ARCHIVE_MANIFEST_SCHEMA, BOARD_MANIFEST_SCHEMAS,
    HISTORICAL_DELIVERY_TELEMETRY, JOURNAL_MANIFEST_SCHEMAS, MANIFEST_SCHEMAS,
    ArchiveSession, accepted_versions, archive_entry,
)
from .knowledge import valid_archive_delivery

MEMORY_SCHEMA = 'player-memory/2'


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
    if manifest.get('schema') == MANIFEST_SCHEMA:
        return None
    return _historical_manifest(run_dir, index)[1]


def iter_historical_host(path: Path, actor_hint: str, entry: ArchiveSession | None, *,
                         partial_tail: bool = False, session: str | None = None) -> Iterator[HostEvent]:
    if entry is None:
        return sources.iter_host(path, actor_hint, partial_tail=partial_tail, session=session)
    if session is not None and session != entry.session:
        raise EvaluationError(f'{path}: requested session differs from archive entry')
    versions = entry.combination.versions
    telemetry = versions['host_telemetry']
    events = _iter_host(path, actor_hint, partial_tail=partial_tail, session=entry.session,
                        expected=(versions['host'], telemetry),
                        inputs=entry.combination.inputs if telemetry >= 13 else None)
    return (_interpret_host(event, telemetry) for event in events)


def _interpret_host(event: HostEvent, telemetry: int) -> HostEvent:
    fields = event.fields
    if event.type in ('request-start', 'response-complete') and telemetry < sources.HOST_TELEMETRY:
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
    return MemoryFacts(path, records, programs, MEMORY_SCHEMA)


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


def read_historical_end_facts(run_dir, manifest, *, entry=None, archived_actors=None):
    entry = entry if entry is not None else archive_entry(manifest)
    if entry is None:
        raise EvaluationError(f'{run_dir / "manifest.json"}: session is not listed for historical inspection')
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
    journal = schema in JOURNAL_MANIFEST_SCHEMAS
    return _read_run(run_dir, manifest,
        host_reader=partial(read_historical_host, entry=entry),
        end_reader=lambda actors: read_historical_end_facts(run_dir, manifest, entry=entry,
                                                           archived_actors=actors if pinned else None),
        carry_reader=sources.read_carry if journal else read_historical_carry,
        memory_reader=sources.read_player_store if journal else read_historical_memory,
        actor_inputs=partial(_archive_actor_inputs, entry=entry) if pinned else None,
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
    strict = manifest['schema'] in (*BOARD_MANIFEST_SCHEMAS, AGENDA_MANIFEST_SCHEMA)
    value = _bound_knowledge(run_dir, expected, schema, strict=strict, validate=_delivery_validator(schema))
    if value is None:
        return None, None
    version = value.get('version')
    return (version if isinstance(version, str) and version else None), expected


def evaluate_historical(run_dir, binding, root, memory_store=None, replace=False, *, index=None,
                        arm=None, external=None, created_wall=None, labels=None):
    """Derive an evaluation record in a separate output root from an indexed run."""
    run_dir, root = Path(run_dir), Path(root)
    if root.resolve().is_relative_to(run_dir.resolve()):
        raise EvaluationError(f'{root}: historical evaluation output must be outside the source run')
    inputs, entry = _read_historical_inputs(run_dir, index=index, memory_path=memory_store)
    if labels is None and entry.labels is not None:
        labels = {key: entry.labels.get(key) for key in LABEL_KEYS}
    return _evaluate_inputs(inputs, binding, root, memory_store, replace, None, arm=arm, external=external,
        created_wall=created_wall, state='final', labels=labels,
        opening_knowledge=_opening_knowledge(run_dir, inputs.manifest, entry),
        world_labels=inputs.manifest['schema'] in (*BOARD_MANIFEST_SCHEMAS, AGENDA_MANIFEST_SCHEMA,
                                                   'campaign-run/13', 'campaign-run/12'))
