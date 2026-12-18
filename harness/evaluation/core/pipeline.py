"""One evaluation pass over a run directory (docs/contracts/evaluation-record.md).

`evaluate` reads the run read-only, reads each new original frame through the binding,
appends the raw rows, and derives guarded game time, events and metrics. A full pass is deterministic: the same run, binding and
`created_wall` give the same record. An incremental pass (`after_seq`, the record's
`last_seq`) continues a record for a live run. Only operations at or below the store's
`settled_through` watermark are read, so an operation whose terminal receipt or captured
source is not yet durable (and every later operation) waits for a later pass; nothing is
recorded for it. Late host events can amend the accounting for earlier steps.

A live pass reads one store page of operations and changes and only the bytes each host
trace appended since its cursor. The guarded clock, ladder and metric aggregates move
forward from their persisted frontier. Timed host events are rebound when a newly
settled step could change their position. Late trace events refresh only the accounting
intervals they affect. An eviction-only page amends availability without opening a
trace or running derivation.

A binding that returns a reader name the core uses itself is refused; the core's own
readers are `frame` (the normalised frame reading), `input`, `game_time` and `map_change`.
"""
from __future__ import annotations

from dataclasses import asdict, replace as replace_row
import hashlib
import os
from pathlib import Path
import time
from types import SimpleNamespace
from typing import Any, Mapping

from harness.trace.snapshot import committed_source_state
from harness.watch_terminal import actor_id_ordinal

from .binding import Binding
from .derive import (CORE_READERS, NO_FRAME, READER_FRAME, READER_INPUT, READER_MAP,
    describe_actions, frame_summary, map_change_fraction,
    operation_events, receipt_uncertain)
from .facts import run_facts
from .host import CREATING_TOOLS
from .live_host import LiveHost
from .live_rows import LiveRows
from .live_timeline import RECONCILE_ROWS, LiveTimeline
from .lineage import DAY_METRIC, ELAPSED_METRIC, KNOWLEDGE_METRIC, METRIC as LINEAGE_METRIC
LINEAGE_METRICS = (LINEAGE_METRIC, ELAPSED_METRIC, DAY_METRIC, KNOWLEDGE_METRIC)
from .records import (CORE_VERSION, EvaluationError, MetricRow, ReadingRow, RecordWriter, StepRow, dumps,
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


def advance_host_traces(writer: RecordWriter, inputs: RunInputs) -> dict[str, tuple[HostEvent, ...]]:
    """Store each complete appended host line and return only the newly decoded events."""
    cursors = writer.open_host_cursors()
    root = inputs.run_dir / 'actors'
    newest = writer.metadata_value('host_actor_ordinal')
    if newest is None:
        names = list_actor_dirs(inputs.run_dir)
        newest = actor_id_ordinal(names[-1]) if names else 0
    else:
        # The campaign allocates actor directories in ordinal order. Discover successors
        # without enumerating the directories of every actor that has already stopped.
        names = []
        while (root / (name := f'actor-{newest + 1}')).is_dir():
            names.append(name)
            newest += 1
    for name in names:
        cursors.setdefault(name, HostCursor())
    if names:
        writer.set_metadata(dict(host_actor_ordinal=newest))

    new = {}
    for name, cursor in sorted(cursors.items(), key=lambda item: actor_id_ordinal(item[0])):
        trace = inputs.run_dir / 'actors' / name / 'host.jsonl'
        if not trace.is_file():
            if cursor.actor is None:
                writer.connection.execute('INSERT OR IGNORE INTO host_traces VALUES(?,?,0,0,0,0)', (name, None))
            continue
        size = trace.stat().st_size
        if size == cursor.offset:
            if cursor.actor is None:
                writer.connection.execute('INSERT OR IGNORE INTO host_traces VALUES(?,?,0,0,0,0)', (name, None))
            continue
        with trace.open('rb') as stream:
            tail = read_host_tail(stream, str(trace), name, cursor, session=inputs.manifest.get('session'),
                                  purposes=writer.purposes(name), size=size)
        if tail.cursor.actor != name and (tail.cursor.count or tail.provisional is not None):
            raise EvaluationError(f'{trace}: actor differs from its directory')
        if tail.cursor != cursor:
            writer.append_host(name, tail.cursor.actor, tail.cursor.offset, tail.cursor.line, tail.cursor.count,
                               [(offset, e.line, e.type, e.wall, e.monotonic_ms, e.fields)
                                for offset, e in zip(tail.offsets, tail.events)],
                               closed=bool(tail.events and tail.events[-1].type == 'settled'))
        if tail.events:
            new[name] = tail.events
    # A successor's host starts after its predecessor is quiescent. Read the predecessor's
    # final delta above, then retire its cursor even if it died before logging settlement.
    started = max((actor_id_ordinal(name) for name, events in new.items()
                   if any(event.type == 'host-start' for event in events)), default=0)
    if started:
        writer.connection.executemany('UPDATE host_traces SET closed=1 WHERE directory=? AND closed=0',
                                      [(name,) for name in cursors if actor_id_ordinal(name) < started])
    return new


def _prior_accounting_starts(rows, traces, through_wall):
    """Find already-published tool starts whose request accounting can change."""
    starts = set()
    for actor, events in traces.items():
        logical_ids = {}
        decisions = set()
        for event in events:
            key = event.fields.get('request_id')
            if event.type == 'request-start':
                logical_ids[key] = event.fields.get('logical_request_id') or key
            elif event.type == 'response-complete':
                request = rows.get('request', dumps([actor, key]))
                logical = rows.get('logical', dumps([actor, logical_ids.get(key, key)]))
                for recorded in (request, logical):
                    if recorded and recorded['decision'] is not None:
                        decisions.add(recorded['decision'])
            elif (event.type == 'tool-start' and event.fields.get('tool') in CREATING_TOOLS
                  and event.wall is not None and event.wall <= through_wall):
                starts.add((actor, event.wall))
        # An earlier tool start always initialized its decision's accounting. Skip that
        # lookup for ordinary completions whose tools have yet to start.
        for decision in decisions:
            if rows.get('accounting', str(decision)) is not None:
                starts.update((actor, wall) for (wall,) in rows.db.execute(
                    'SELECT wall FROM live_host_starts WHERE actor=? AND wall<=? AND decision=?',
                    (actor, through_wall, decision)))
    return starts


def _rebind_step_accounting(rows, host, starts):
    """Refresh existing steps on the wall intervals owned by changed tool starts."""
    for actor, wall in sorted(starts):
        following = rows.db.execute('SELECT wall FROM live_host_starts WHERE actor=? AND wall>? ORDER BY wall LIMIT 1',
                                    (actor, wall)).fetchone()
        _, tokens, dollars = host.accounting(SimpleNamespace(actor=actor, created_wall=wall))
        sql = 'UPDATE steps SET tokens=?,dollars=? WHERE actor=? AND wall>=? AND (tokens,dollars) IS NOT (?,?)'
        args = (tokens, dollars, actor, wall, tokens, dollars)
        if following:
            sql += ' AND wall<?'
            args += following
        rows.db.execute(sql, args)


def step(writer, inputs, binding, external, opening_knowledge, recorded, *, final=False):
    end = asdict(inputs.end)
    reconciling = LiveTimeline.reconciling(writer.connection)
    if not inputs.operations and inputs.change_cursor != recorded.get('change_cursor', 0) and not reconciling:
        return dict(first_in_play_seq=recorded.get('first_in_play_seq'))

    host_delta = inputs.host if final else advance_host_traces(writer, inputs)
    human = writer.connection.execute("SELECT MAX(id) FROM events WHERE source='human' AND kind='milestone'").fetchone()[0]
    signature = dumps(dict(end=end, human=human, custody=external['custody']))
    if not (inputs.operations or host_delta or reconciling or recorded.get('derived_signature') != signature):
        return dict(first_in_play_seq=recorded.get('first_in_play_seq'), derived_signature=signature)

    rows = LiveRows(writer)
    host = LiveHost(rows)
    timeline = LiveTimeline(rows, binding)
    previous_wall = rows.db.execute('SELECT MAX(wall) FROM steps').fetchone()[0] if inputs.operations or host_delta else None
    accounting_starts = _prior_accounting_starts(rows, host_delta, previous_wall) if previous_wall is not None else ()
    host.advance(host_delta)
    _rebind_step_accounting(rows, host, accounting_starts)
    if inputs.operations:
        last = writer.last_step()
        steps, readings = _read_new_steps(inputs, binding, last, writer.last_step(with_frame=True), host)
        writer.append_steps(steps, readings)
        if steps:
            rows.rebind_events(min(step.wall for step in steps), previous_wall)
        timeline.advance(steps, readings, operation_events(inputs.operations))
    else:
        timeline.reconcile()  # a pass with no new operation still settles its bounded part of a queued branch
    if final:
        while timeline.state.get('reconcile'):
            timeline.budget = RECONCILE_ROWS
            timeline.reconcile()
    return finalize(writer, rows, host, timeline, inputs, external, opening_knowledge, recorded, signature)


def finalize(writer, rows, host, timeline, inputs, external, opening_knowledge, recorded, signature):
    """Publish the current frontier without consuming additional operations."""
    timeline.record_carry(host)

    host_open = host.state.get('opening')
    opening_actor = host.state.get('first_actor')
    opening = {opening_actor: (HostEvent(opening_actor, 0, 'host-start', None, None, host_open),)} if host_open else {}
    run = run_facts(inputs.manifest, opening, tuple(opening))
    frozen = recorded.get('frozen_knowledge', opening_knowledge[0])
    run.update(opening_knowledge_version=host.state.get('briefing') or frozen,
               closing_knowledge_version=host.state.get('closing'))
    writer.replace_run_facts(run)
    writer.set_metadata(dict(labels=run['labels']))
    metrics = timeline.metrics(host, inputs.end, external)
    if inputs.terminal_only:
        metrics = [row if row.name.startswith('run.') else
                   replace_row(row, value=None, count=None, denominator=None, missing='no_store') for row in metrics]
    writer.update_metrics(metrics + timeline.handoff_rows)
    if host.tools:
        rows.db.execute("DELETE FROM metrics WHERE name='tools.calls' AND key=''")
    writer.upsert_metrics([MetricRow(LINEAGE_METRIC, 1, [], 0, 0, None)], replace=False)
    rows.flush()
    first = timeline.state.get('first_in_play')
    return dict(first_in_play_seq=first[0] if first else None, derived_signature=signature, frozen_knowledge=frozen)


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
        meta = read_metadata(connection)
        return meta.get('state') if meta.get('core_version') == CORE_VERSION else None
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
    recorded state is the requested one, so a `final` record is never continued. `external` may override the
    custody counts derived from operation receipts (`{"custody": {"receipts": n, "uncertain": n}}`).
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
    opening = (None, None) if state == 'live' and after_seq is not None else _read_opening_knowledge(inputs.run_dir, inputs.manifest)
    if state == 'final' and opening[1] is not None:
        inputs.digests['delivered-knowledge.json'] = opening[1]

    def score(writer):
        recorded = writer.metadata()
        if after_seq is not None:
            if recorded.get('state') != state or state == 'final':
                raise EvaluationError(f'{writer.path}: the record is {recorded.get("state")!r}; '
                                      f'a {state!r} pass cannot continue it')
            if recorded.get('session') != inputs.session or recorded.get('last_seq') != after_seq:
                raise EvaluationError(f'{writer.path}: after_seq {after_seq} does not continue this record '
                                      f'(last_seq {recorded.get("last_seq")})')
            if recorded.get('change_cursor', 0) != change_cursor:
                raise EvaluationError(f'{writer.path}: concurrent evaluation pass advanced a cursor')
        custody = dict(recorded.get('custody') or {})
        receipts = [r for op in inputs.operations for r in op.receipts]
        custody['receipts'] = custody.get('receipts', 0) + len(receipts)
        custody['uncertain'] = custody.get('uncertain', 0) + sum(map(receipt_uncertain, receipts))
        writer.amend_evicted(inputs.evicted)
        derived = step(writer, inputs, binding, {'custody': custody, **(external or {})}, opening, recorded,
                       final=state == 'final')
        writer.set_metadata(dict(last_seq=inputs.last_seq or after_seq or 0,
            op_cursor=inputs.last_seq or after_seq or 0, change_cursor=inputs.change_cursor,
            settled_through=inputs.settled_through, terminal_only=inputs.terminal_only,
            outcome=inputs.end.outcome, finish_up=inputs.end.finish_up, custody=custody, **derived))

    return write_record(Path(root), inputs, binding, memory_store, replace, created_wall, state, score,
                        after_seq=after_seq, extra_metadata={'arm': arm or (inputs.manifest.get('labels') or {}).get('arm')})


def write_record(root, inputs, binding, memory_store, replace, created_wall, state, score, *,
                 after_seq=None, extra_metadata=None, create=RecordWriter.create):
    """Update a current record transactionally or atomically publish a new one."""
    incremental = after_seq is not None
    final = record_path(root, inputs.session, binding.binding_id, binding.binding_version)
    base = dict(core_version=CORE_VERSION, binding_id=binding.binding_id, binding_version=binding.binding_version,
        game_time_unit=binding.game_time_unit, run=run_name(inputs.run_dir), run_dir=str(inputs.run_dir.resolve()),
        session=inputs.session, memory_store=str(memory_store) if memory_store else None, state=state,
        **(extra_metadata or {}))
    if state == 'live' and existing_state(final) == 'final':
        raise EvaluationError(f'{final}: a final evaluation record for these versions exists; a live pass never touches it')
    if incremental:
        target = final
        writer = RecordWriter.open(final)
    else:
        if final.exists() and not replace and existing_state(final) != 'live':
            raise EvaluationError(f'{final}: an evaluation record for these versions exists; pass replace=True to rewrite it')
        target = final.with_name(final.name + '.partial')
        writer = create(target, dict(base, created_wall=created_wall if created_wall is not None else time.time(),
            last_seq=0, first_in_play_seq=None, inputs=inputs.digests if state == 'final' else {}), replace=True)
    try:
        with writer.transaction():
            score(writer)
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
