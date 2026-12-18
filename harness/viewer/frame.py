"""Resolve recorded frame sources for the spectator."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from harness.trace.snapshot import committed_source_state

from .catalog import Catalog, RunInfo, ViewError
from . import views


@dataclass(frozen=True)
class FrameSources:
    """The operator sources configured for the spectator."""
    curator_results: tuple[tuple[str, Path], ...] = ()
    curator_sessions: tuple[tuple[str, Path], ...] = ()
    curator_runner_status: Path | None = None  # the curator runner's status.json, read at each request
    curator_drafts: tuple[tuple[str, Path], ...] = ()


def source_location(catalog: Catalog, runs: list[RunInfo], info: RunInfo | None, source_id: str,
                    connection=None) -> dict:
    out = dict(run=info.run if info else None, session=info.session if info else None, seq=None,
               source_id=source_id, available=False, availability='missing', reason=None)
    if info is None:
        out['reason'] = 'run_not_in_catalog'
    elif next((r for r in runs if r.run == info.run), info).session != info.session:
        out['reason'] = 'ambiguous_run'  # the route's run name would select another session's run
    else:
        try:
            own = connection if connection is not None else catalog.connect(info)
            try:
                row = own.execute('SELECT seq FROM steps WHERE source_id=? ORDER BY seq LIMIT 1', (source_id,)).fetchone()
                out['seq'] = None if row is None else row[0]
                out['reason'] = views.frame_available(catalog, info, own, source_id)
                out['available'] = out['reason'] is None
                out['availability'] = ('retained' if out['available'] else
                                       'evicted' if out['reason'] == 'frame_evicted' else 'missing')
            finally:
                if connection is None:
                    own.close()
        except ViewError as error:
            out['reason'] = error.code
    return out


def frame_absence(run_dir: Path, source_id: str) -> str:
    return 'frame_evicted' if committed_source_state(run_dir, source_id) == 'evicted' else 'frame_unavailable'
