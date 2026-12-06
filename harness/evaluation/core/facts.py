"""Run facts from the frozen package and the opening host event."""
from .sources import HostEvent
from typing import Mapping, Sequence

LABEL_KEYS = ('arm', 'start', 'scenario', 'lineage', 'world')


def run_facts(manifest: dict, host: Mapping[str, Sequence[HostEvent]], actors: Sequence[str]) -> dict:
    labels = dict(manifest.get('labels') or {})
    overlay = manifest.get('experiment_overlay')
    if isinstance(overlay, dict):
        for key in ('arm', 'start', 'scenario'):
            if key in overlay:
                labels[key] = overlay[key]
    files = manifest.get('files') or {}
    start = host[actors[0]][0].fields if actors and host.get(actors[0]) else {}
    return dict(labels={key: labels.get(key) for key in LABEL_KEYS}, manifest_schema=manifest.get('schema'),
                source_commit=manifest.get('source_commit'), model=start.get('model'), provider=start.get('provider'),
                effort=manifest.get('effort', start.get('effort')), route=start.get('provider_routing'),
                guide_sha256=files.get('context.txt'), assignment_sha256=files.get('prompt.txt'),
                lineage=manifest.get('lineage'), authorization=manifest.get('authorization'),
                operation_bounds=manifest.get('operation_bounds'), storage=manifest.get('storage'),
                recovery=manifest.get('recovery'), finish_up=manifest.get('finish_up'))
