"""Prepare an indexed sealed admission for offline endurance measurement."""
from functools import partial
from pathlib import Path

from harness.contracts import DELIVERED_KNOWLEDGE, PLAYER_HOST_INPUTS, PLAYER_WORKING_STATE
from harness.evaluation.core.sources import read_bound_knowledge
from harness.trace.stores import sealed
from harness.watch_terminal import actor_id_ordinal

from .evaluation import (
    briefing_shown_ids, iter_historical_host, read_historical_knowledge, read_historical_manifest,
    run_archive_entry,
)
from .store import paged_store
from .working_state import archived_cut_fields, read_historical_plans


def admission_inputs(run: Path):
    entry = run_archive_entry(run)
    if entry is None:
        raise ValueError(f'{run}: session is unavailable for indexed historical inspection')
    manifest = read_historical_manifest(run)
    inputs = entry.combination.inputs or (PLAYER_HOST_INPUTS, DELIVERED_KNOWLEDGE)
    delivery = inputs[1] == DELIVERED_KNOWLEDGE
    plans = None
    if entry.combination.working_state != PLAYER_WORKING_STATE:
        plans = {(plan.source, plan.commit['ordinal'] if plan.commit else plan.actor): plan.state
                 for plan in read_historical_plans(run)}
    with sealed(run/'session.sqlite3') as db:
        store, _ = paged_store(db, str(run))
    paths = {path.parent.name: path for path in (run/'actors').glob('*/host.jsonl')}
    return manifest, dict(
        store_version=store, traces_on_disk=dict(sorted(paths.items(), key=lambda pair: actor_id_ordinal(pair[0]))),
        read_trace=partial(iter_historical_host, entry=entry), frozen_schema=inputs[0], delivery_schema=inputs[1],
        read_knowledge=read_bound_knowledge if delivery else read_historical_knowledge,
        plan_states=plans, briefing_ids=None if delivery else briefing_shown_ids,
        cut_fields=archived_cut_fields if plans is not None else None)
