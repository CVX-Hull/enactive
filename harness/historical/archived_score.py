"""Materialize a score using indexed archive interpretations."""
from dataclasses import replace as replace_row
from functools import partial
from pathlib import Path

from harness.evaluation.core.facts import run_facts
from harness.evaluation.core.host import HostFacts, host_events, host_facts, seq_resolver
from harness.evaluation.core.pipeline import LINEAGE_METRICS, _read_new_steps, write_record
from harness.evaluation.core.records import MetricRow, RecordWriter
from harness.evaluation.core.sources import RunInputs
from harness.evaluation.core.lineage import METRIC as LINEAGE_METRIC
from harness.evaluation.core.binding import Binding
from typing import Any, Mapping

from .archived_metrics import compute_metrics
from .archived_timeline import (
    READER_CLOCK, ArchivedEventRow, build_timeline, clock_readings, core_events, operation_events,
)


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
            extra_event_deriver=None, extend_metrics=None, extend_facts=None) -> dict:
    knowledge_versions = _knowledge_versions(inputs, facts, digests=digests, opening_knowledge=opening_knowledge)
    steps = writer.steps()
    timeline = build_timeline(steps, writer.readings(), binding)
    clock = clock_readings(timeline, binding)
    for row in clock:  # the guarded clock is a reader of its own, replacing any earlier pass's rows
        timeline.readings.setdefault(row.seq, {})[READER_CLOCK] = row
    resolve = seq_resolver([(s.seq, s.wall) for s in steps])
    events = [*core_events(timeline, binding), *operation_events(inputs.operations, inputs.end),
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


def evaluate_archived_inputs(inputs, binding, root, memory_store, replace, *, arm, external, created_wall,
                             opening_knowledge, build_host_facts=host_facts, extra_event_deriver=None,
                             extend_metrics=None, extend_facts=None):
    def score(writer):
        facts = build_host_facts(inputs.actors, inputs.host)
        steps, readings = _read_new_steps(inputs, binding, None, None, facts)
        writer.append_steps(steps, readings)
        derived = _derive(writer, inputs, binding, facts, external, digests=True,
                          opening_knowledge=opening_knowledge, extra_event_deriver=extra_event_deriver,
                          extend_metrics=extend_metrics, extend_facts=extend_facts)
        writer.set_metadata(dict(last_seq=inputs.last_seq or 0, inputs=inputs.digests, **derived))

    return write_record(Path(root), inputs, binding, memory_store, replace, created_wall, 'final', score,
                        extra_metadata={'arm': arm}, create=partial(RecordWriter.create, event_kinds=ArchivedEventRow.kinds))
