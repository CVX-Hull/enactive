"""One evaluation pass over a run directory (docs/contracts/evaluation-record.md).

`evaluate` reads the run read-only, reads each new original frame through the binding,
appends the raw rows, and rewrites the derived rows (guarded game time, events, metrics)
from the whole record. A full pass is deterministic: the same run, binding and
`created_wall` give the same record. An incremental pass (`after_seq`, the record's
`last_seq`) continues a record for a live run. Only operations at or below the store's
`settled_through` watermark are read, so an operation whose terminal receipt or captured
source is not yet durable (and every later operation) waits for a later pass; nothing is
recorded for it and no earlier row is ever rewritten.

A live pass costs the delta, not the history, in what it reads from the run and what it
writes: it reads one store page of operations and changes, and only the bytes each host
trace appended since the record's cursor for it. An `evict_source` change amends only the
step's frame availability. When nothing a derived row depends on moved (an idle or
eviction-only pass) no derived row is touched; otherwise the derivation runs over the
stored record and writes only the rows that differ. The derivation itself still reads the
stored steps and decoded host events (the guarded clock confirms a reading by its
successor, and the metrics are whole-run aggregates); it never re-reads the run's files.

A binding that returns a reader name the core uses itself is refused; the core's own
readers are `frame` (the normalised frame reading), `input`, `game_time` and `map_change`.
"""
from __future__ import annotations

from dataclasses import asdict, replace as replace_row
import hashlib
import os
from pathlib import Path
import time
from typing import Any, Mapping

from harness.trace.snapshot import committed_source_state

from .binding import Binding
from .derive import (CORE_READERS, CORE_VERSION, NO_FRAME, READER_CLOCK, READER_FRAME, READER_INPUT, READER_MAP,
    build_timeline, clock_readings, core_events, describe_actions, frame_summary, map_change_fraction,
    operation_events, receipt_uncertain)
from .facts import run_facts
from .host import HostFacts, host_events, host_facts, seq_resolver
from .metrics import compute_metrics
from .lineage import DAY_METRIC, ELAPSED_METRIC, KNOWLEDGE_METRIC, METRIC as LINEAGE_METRIC
LINEAGE_METRICS = (LINEAGE_METRIC, ELAPSED_METRIC, DAY_METRIC, KNOWLEDGE_METRIC)
from .records import (PRESERVED, EvaluationError, EventRow, MetricRow, ReadingRow, RecordWriter, StepRow, dumps,
    record_path)
from .sources import (CURRENT_INPUTS, HostCursor, HostEvent, RunInputs, list_actor_dirs, read_bound_knowledge,
    read_host_tail, read_manifest, read_run, run_name)


def _frame_matches(png: Path, sha256: str | None) -> bool:
    with png.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest() == sha256


def _read_new_steps(inputs: RunInputs, binding: Binding, last: StepRow | None, previous: StepRow | None,
                    facts) -> tuple[list[StepRow], list[ReadingRow]]:
    """The steps and readings of the operations after `last`; `previous` is the last recorded step with a frame."""
    previous_sha = previous.frame_sha256 if previous else None
    previous_png = inputs.run_dir / 'sources' / f'{previous.source_id}.png' if previous else None
    last_seq = last.seq if last else 0
    decisions = last.decision if last and last.decision is not None else 0
    steps, readings = [], []
    for op in inputs.operations:
        if op.seq <= last_seq:
            continue
        frame, frame_abstain = None, None
        frame_state = None if op.source_id is None else 'retained'
        if op.source_id is None:
            frame_abstain = 'no_frame'
        elif op.source_id in inputs.evicted or op.frame_state == 'evicted':
            frame_abstain = frame_state = 'evicted'
        elif op.png is None:
            frame_abstain = frame_state = 'missing'
        else:
            try:
                if _frame_matches(op.png, op.sha256):
                    frame = binding.read_frame(op.png)
                else:
                    frame_abstain, frame_state = 'frame_integrity', 'missing'
            except FileNotFoundError:
                frame_abstain = frame_state = ('evicted' if committed_source_state(inputs.run_dir, op.source_id) == 'evicted'
                                               else 'missing')
            except Exception as exc:
                raise EvaluationError(f'{op.png}: binding {binding.binding_id} raised {type(exc).__name__}: {exc}') from exc
            for reading in frame.readings if frame else ():
                if reading.reader in CORE_READERS:
                    raise EvaluationError(f'binding {binding.binding_id} uses the core reader name {reading.reader!r}')
        _, tokens, dollars = facts.accounting(op)
        # A decision is one completed computer_input operation; other operations belong to the latest one.
        if op.kind == 'input' and op.status == 'completed':
            decisions += 1
        decision = decisions
        changed = None if op.sha256 is None or previous_sha is None else op.sha256 != previous_sha
        steps.append(StepRow(op.seq, op.operation_id, op.actor, op.kind, op.created_wall, decision, tokens, dollars,
            None, frame.mode if frame else NO_FRAME.mode, op.source_id, op.sha256, changed, frame_state))
        readings.append(ReadingRow(op.seq, READER_FRAME, binding.binding_version,
            frame_summary(frame) if frame else None, None, frame_abstain))
        for reading in frame.readings if frame else ():
            readings.append(ReadingRow(op.seq, reading.reader, reading.version, reading.value, reading.confidence, reading.abstain))
        if op.kind == 'input':
            readings.append(ReadingRow(op.seq, READER_INPUT, CORE_VERSION, describe_actions(op.actions), None, None))
            if frame is not None and previous_png is not None and previous_png.is_file():
                fraction = map_change_fraction(previous_png, op.png, binding.map_region)
                readings.append(ReadingRow(op.seq, READER_MAP, CORE_VERSION, fraction, None,
                    None if fraction is not None else 'unreadable'))
            else:
                readings.append(ReadingRow(op.seq, READER_MAP, CORE_VERSION, None, None,
                    'no_frame' if frame is None else 'no_previous_capture'))
        else:
            readings.append(ReadingRow(op.seq, READER_INPUT, CORE_VERSION, None, None, 'not_input'))
            readings.append(ReadingRow(op.seq, READER_MAP, CORE_VERSION, None, None, 'not_input'))
        if op.source_id is not None:
            previous_sha, previous_png = op.sha256, op.png
    return steps, readings


def advance_host_traces(writer: RecordWriter, inputs: RunInputs) -> tuple[int, dict[str, HostEvent]]:
    """Decode only the bytes appended to each actor's host trace since the record's cursor for it, and record the
    new events and cursors in the pass's transaction. A trace whose size equals its cursor is not opened. Returns the
    number of newly recorded events and each trace's unterminated provisional tail event (read again on the next
    pass, never recorded)."""
    cursors = writer.host_cursors()
    new, provisional = 0, {}
    for name in list_actor_dirs(inputs.run_dir):
        trace = inputs.run_dir / 'actors' / name / 'host.jsonl'
        if not trace.is_file():
            continue
        actor, offset, line, count = cursors.get(name, (None, 0, 0, 0))
        size = trace.stat().st_size
        if name in cursors and size == offset:
            continue
        cursor = HostCursor(offset, line, count, actor)
        with trace.open('rb') as stream:
            tail = read_host_tail(stream, str(trace), name, cursor, session=inputs.manifest.get('session'),
                                  purposes=writer.purposes(name), size=size)
        if tail.cursor.actor != name and (tail.cursor.count or tail.provisional is not None):
            raise EvaluationError(f'{trace}: actor differs from its directory')
        if tail.provisional is not None:
            provisional[name] = tail.provisional
        if tail.events or tail.cursor != cursor or name not in cursors:
            writer.append_host(name, tail.cursor.actor, tail.cursor.offset, tail.cursor.line, tail.cursor.count,
                               [(e.line, e.actor, e.type, e.wall, e.monotonic_ms, e.fields) for e in tail.events])
            new += len(tail.events)
    return new, provisional


def load_host_traces(writer: RecordWriter, inputs: RunInputs,
                     provisional: Mapping[str, HostEvent]) -> tuple[tuple[str, ...], dict[str, tuple[HostEvent, ...]]]:
    """Every recorded host event, per actor in actor order, followed by that trace's provisional tail event."""
    actors, host = [], {}
    for name in list_actor_dirs(inputs.run_dir):
        events = [HostEvent(actor, line, kind, wall, ms, fields) for line, actor, kind, wall, ms, fields in writer.host_rows(name)]
        if name in provisional:
            events.append(provisional[name])
        if events:
            host[name] = tuple(events)
            actors.append(name)
    return tuple(actors), host


def _provisional_signature(provisional: Mapping[str, HostEvent]) -> dict:
    return {name: [event.line, hashlib.sha256(dumps(event.fields).encode()).hexdigest()]
            for name, event in sorted(provisional.items())}


def _read_opening_knowledge(run_dir: Path, manifest: dict) -> tuple[str | None, str | None]:
    """Read `delivered-knowledge.json` from `run_dir` through a rooted non-symlink descriptor, hashing the exact bytes."""
    name = 'delivered-knowledge.json'
    files = manifest.get('files')
    expected = files.get(name) if isinstance(files, dict) else None
    if not isinstance(expected, str):
        return None, None
    snapshot = read_bound_knowledge(run_dir, expected, CURRENT_INPUTS[1], strict=True)
    if snapshot is None:
        return None, None
    version = snapshot.get('version')
    return (version if isinstance(version, str) and version else None), expected


def _knowledge_versions(inputs: RunInputs, facts: HostFacts, *, digests: bool, opening_knowledge: tuple[str | None, str | None]) -> dict[str, str | None]:
    briefing = next((delivery for delivery in facts.deliveries if delivery.kind == 'briefing'), None)
    frozen_version, digest = opening_knowledge
    if digests and digest is not None:
        inputs.digests['delivered-knowledge.json'] = digest
    opening = briefing.version if briefing is not None and briefing.version is not None else frozen_version
    return dict(opening_knowledge_version=opening,
        closing_knowledge_version=facts.deliveries[-1].version if facts.deliveries else None)


def _derive(writer: RecordWriter, inputs: RunInputs, binding: Binding, facts: HostFacts, external: Mapping[str, Any] | None,
            *, digests: bool, opening_knowledge: tuple[str | None, str | None],
            extra_event_deriver=None, extend_metrics=None, extend_facts=None, previous_operations=()) -> dict:
    knowledge_versions = _knowledge_versions(inputs, facts, digests=digests, opening_knowledge=opening_knowledge)
    steps = writer.steps()
    timeline = build_timeline(steps, writer.readings(), binding)
    clock = clock_readings(timeline, binding)
    for row in clock:  # the guarded clock is a reader of its own, replacing any earlier pass's rows
        timeline.readings.setdefault(row.seq, {})[READER_CLOCK] = row
    resolve = seq_resolver([(s.seq, s.wall) for s in steps])
    events = [*core_events(timeline, binding), *previous_operations, *operation_events(inputs.operations, inputs.end),
        *host_events(facts, resolve, extra_event_deriver=extra_event_deriver)]
    human = frozenset(e['payload'].get('rung') for e in writer.events() if e['source'] == 'human' and e['kind'] == 'milestone')
    metrics = compute_metrics(timeline, inputs.operations, events, facts, binding, human, external,
        inputs.end, extend_metrics=extend_metrics)
    if inputs.terminal_only:
        metrics = [row if row.name.startswith('run.') else
                   replace_row(row, value=None, count=None, denominator=None, missing='no_store') for row in metrics]
    run = run_facts(inputs.manifest, inputs.host, inputs.actors)
    if extend_facts is not None:
        extend_facts(run)
    run.update(knowledge_versions)
    writer.replace_run_facts(run)
    writer.replace_host_rows(facts.tool_rows(), facts.request_rows())
    writer.set_metadata(dict(labels=run['labels']))
    writer.replace_readings(READER_CLOCK, clock)
    writer.set_game_times([(row.seq, row.value) for row in clock])
    writer.replace_events(events)
    writer.replace_metrics(metrics, keep=LINEAGE_METRICS)  # stitching owns these; a pass never drops them
    writer.upsert_metrics([MetricRow(LINEAGE_METRIC, 1, [], 0, 0, None)], replace=False)
    return dict(first_in_play_seq=steps[timeline.first_in_play].seq if timeline.first_in_play is not None else None)


def existing_state(path: Path) -> str | None:
    """The `state` of the record at `path` (`live` or `final`), or None when there is none or it is unreadable."""
    from .records import open_readonly, read_metadata
    if not path.is_file():
        return None
    try:
        connection = open_readonly(path)
    except EvaluationError:
        return None
    try:
        return read_metadata(connection).get('state')
    finally:
        connection.close()


def evaluate(run_dir: Path, binding: Binding, root: Path, memory_store: Path | None = None, replace: bool = False,
             after_seq: int | None = None, *, arm: str | None = None, external: Mapping[str, Any] | None = None,
             created_wall: float | None = None, state: str = 'final') -> Path:
    """Evaluate one run and return its record path.

    `state` is `final` (default: after the run ended; input digests are taken) or `live` (the viewer's
    incremental store; no digests). A `live` store is replaced by any pass of the same versions; a `final`
    store is only rewritten by a `final` pass with `replace=True`. A `live` pass is refused when a `final`
    store of the same versions exists, and an incremental pass (`after_seq`) continues only a record whose
    recorded state is the requested one, so a `final` record is never continued. `external` optionally carries numbers computed by the existing host and
    control summaries: `response_ms` and `first_chunk_ms` (lists) and `custody` (`{"receipts": n, "uncertain": n}`).
    `created_wall` defaults to the current time; fix it for byte-identical records.
    """
    if state not in ('live', 'final'):
        raise ValueError(f'state must be live or final, not {state!r}')
    change_cursor = 0
    if state == 'live' and after_seq is not None:
        from .records import open_readonly, read_metadata
        manifest = read_manifest(run_dir)
        record = record_path(root, manifest['session'], binding.binding_id, binding.binding_version)
        connection = open_readonly(record)
        try:
            change_cursor = read_metadata(connection).get('change_cursor', 0)
        finally:
            connection.close()
    inputs = read_run(Path(run_dir), memory_path=memory_store, digests=state == 'final',
                      after_seq=after_seq, change_cursor=change_cursor, one_page=state == 'live',
                      read_hosts=state != 'live')
    return _evaluate_inputs(inputs, binding, root, memory_store, replace, after_seq, arm=arm,
        external=external, created_wall=created_wall, state=state,
        opening_knowledge=_read_opening_knowledge(inputs.run_dir, inputs.manifest), change_cursor=change_cursor)


def _evaluate_inputs(inputs, binding, root, memory_store, replace, after_seq, *, arm, external,
                     created_wall, state, opening_knowledge, build_host_facts=host_facts,
                     extra_event_deriver=None, extend_metrics=None, extend_facts=None, change_cursor=0):
    run_dir = inputs.run_dir
    incremental = after_seq is not None
    final = record_path(Path(root), inputs.session, binding.binding_id, binding.binding_version)
    facts = build_host_facts(inputs.actors, inputs.host)
    base = dict(core_version=CORE_VERSION, binding_id=binding.binding_id, binding_version=binding.binding_version,
        game_time_unit=binding.game_time_unit, run=run_name(run_dir), run_dir=str(run_dir.resolve()),
        session=inputs.session, arm=arm or (inputs.manifest.get('labels') or {}).get('arm'),
        memory_store=str(memory_store) if memory_store else None, state=state)
    if state == 'live' and existing_state(final) == 'final':
        raise EvaluationError(f'{final}: a final evaluation record for these versions exists; a live pass never touches it')
    if incremental:
        writer = RecordWriter.open(final)
        recorded = writer.metadata()
        if recorded.get('state') != state or state == 'final':
            writer.close()
            raise EvaluationError(f'{final}: the record is {recorded.get("state")!r}; a {state!r} pass cannot continue it')
        if recorded.get('session') != inputs.session or recorded.get('last_seq') != after_seq:
            writer.close()
            raise EvaluationError(f'{final}: after_seq {after_seq} does not continue this record '
                f'(last_seq {recorded.get("last_seq")})')
        target = final
    else:
        if final.exists() and not replace and existing_state(final) != 'live':
            raise EvaluationError(f'{final}: an evaluation record for these versions exists; pass replace=True to rewrite it')
        target = final.with_name(final.name + '.partial')
        writer = RecordWriter.create(target, dict(base, created_wall=created_wall if created_wall is not None else time.time(),
            last_seq=0, first_in_play_seq=None, inputs=inputs.digests if state == 'final' else {}), replace=True)
    try:
        with writer.transaction():
            if incremental and recorded.get('change_cursor', 0) != change_cursor:
                raise EvaluationError(f'{final}: concurrent evaluation pass advanced the change cursor')
            custody = dict(recorded.get('custody') or {}) if incremental else {}
            receipts = [r for op in inputs.operations for r in op.receipts]
            custody['receipts'] = custody.get('receipts', 0) + len(receipts)
            custody['uncertain'] = custody.get('uncertain', 0) + sum(map(receipt_uncertain, receipts))
            external = {'custody': custody, **(external or {})}
            # A live record keeps each trace's decoded prefix: only appended bytes are read (`advance_host_traces`).
            new_host, provisional = advance_host_traces(writer, inputs) if state == 'live' else (0, {})
            writer.amend_evicted(inputs.evicted)   # availability only: no derived row depends on it
            last = writer.last_step()
            fresh = any(op.seq > (last.seq if last else 0) for op in inputs.operations)
            signature = None if state != 'live' else dumps(dict(
                provisional=_provisional_signature(provisional), end=asdict(inputs.end), custody=custody,
                preserved=writer.connection.execute(f'SELECT COALESCE(MAX(id),0) FROM events WHERE {PRESERVED}').fetchone()[0]))
            if incremental and not fresh and not new_host and recorded.get('derived_signature') == signature:
                # Nothing a derived row depends on moved (an idle or eviction-only pass): no derived row is touched.
                derived = dict(first_in_play_seq=recorded.get('first_in_play_seq'))
            else:
                if state == 'live':
                    actors, host = load_host_traces(writer, inputs, provisional)
                    inputs = replace_row(inputs, actors=actors, host=host)
                    facts = build_host_facts(inputs.actors, inputs.host)
                previous = [EventRow(row['seq_start'], row['seq_end'], row['kind'], row['source'], row['confidence'],
                                     row['payload']) for row in writer.events()
                            if row['payload'].get('operation_id') and row['kind'] in ('handoff', 'custody_stop')]
                steps, readings = _read_new_steps(inputs, binding, last, writer.last_step(with_frame=True), facts)
                writer.append_steps(steps, readings)
                derived = _derive(writer, inputs, binding, facts, external, digests=state == 'final',
                                  opening_knowledge=opening_knowledge, extra_event_deriver=extra_event_deriver,
                                  extend_metrics=extend_metrics, extend_facts=extend_facts, previous_operations=previous)
            writer.set_metadata(dict(derived_signature=signature, last_seq=inputs.last_seq or after_seq or 0,
                op_cursor=inputs.last_seq or after_seq or 0, change_cursor=inputs.change_cursor,
                settled_through=inputs.settled_through, terminal_only=inputs.terminal_only,
                outcome=inputs.end.outcome, finish_up=inputs.end.finish_up, custody=custody,
                inputs=inputs.digests if state == 'final' else {}, **derived))
    except BaseException:
        writer.close()
        if not incremental:
            for suffix in ('', '-wal', '-shm'):
                Path(str(target) + suffix).unlink(missing_ok=True)
        raise
    writer.close()
    if not incremental:
        for suffix in ('-wal', '-shm'):
            Path(str(final) + suffix).unlink(missing_ok=True)
        os.replace(target, final)
        for suffix in ('-wal', '-shm'):
            Path(str(target) + suffix).unlink(missing_ok=True)
    return final


def record_summary(path: Path) -> dict:
    """Metadata and metrics of a record, for the command line and tests."""
    from .records import open_readonly, read_metadata, read_metrics
    connection = open_readonly(path)
    try:
        return dict(metadata=read_metadata(connection),
            metrics={name if not key else f'{name}[{key}]': dict(value=row.value, count=row.count,
                denominator=row.denominator, missing=row.missing) for (name, key), row in read_metrics(connection).items()})
    finally:
        connection.close()
