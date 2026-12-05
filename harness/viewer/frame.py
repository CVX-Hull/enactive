"""Read-only inventory and probe episodes for the spectator archive."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

from harness.evaluation.core.probes import ProbeError, _episode_rows, episodes as validate_episodes
from harness.trace.snapshot import committed_source_state
from harness.trace.sidecar import INDEX_SCHEMA, ManifestError, validate

from .catalog import Catalog, RunInfo, ViewError
from . import views
from .curator import read_rooted

DATA_ROOT = Path(__file__).resolve().parents[2] / 'data'


@dataclass(frozen=True)
class FrameSources:
    """Where the frame reads its tracked data from; tests point both at synthetic directories."""
    containers: Path = DATA_ROOT / 'containers'
    probes: Path = DATA_ROOT / 'evaluation' / 'probe-episodes'
    curator_results: tuple[tuple[str, Path], ...] = ()
    curator_sessions: tuple[tuple[str, Path], ...] = ()
    curator_runner_status: Path | None = None  # the curator runner's status.json, read at each request
    sleep_consolidation: Path | None = None  # one Sleep consolidation receipt, shown only for a run in its closed Wake range
    curator_drafts: tuple[tuple[str, Path], ...] = ()
    #: Sealed `probe-episodes/1` documents already decoded to structured anchors by the historical reader, which
    #: the viewer may not import; `--sealed-episodes FILE` supplies them (`read_sealed_episodes`), shown beside
    #: the live ones.
    sealed_episodes: tuple[dict, ...] = ()


#: The derived inspection record `python -m harness.historical.probes --out FILE` writes: the tracked sealed
#: `probe-episodes/1` documents, already decoded by the isolated historical reader to the structured
#: `{run, actor, frame, text}` anchors the live `probe-episodes/2` route serves. The viewer never decodes `/1` itself.
SEALED_EPISODES_SCHEMA = 'sealed-probe-episodes/1'
SEALED_SOURCE_SCHEMA = 'probe-episodes/1'


def _sealed_anchor(anchor, where):
    if (not isinstance(anchor, dict) or set(anchor) != {'run', 'actor', 'frame', 'text'}
            or not all(isinstance(anchor[key], str) and anchor[key] for key in ('run', 'actor'))
            or not all(anchor[key] is None or isinstance(anchor[key], str) for key in ('frame', 'text'))):
        raise ProbeError(f'{where}: expected a decoded run, actor, frame and text')


def read_sealed_episodes(path: Path) -> tuple[dict, ...]:
    """The decoded sealed lineages of one `sealed-probe-episodes/1` file, each checked to the structured anchor shape;
    any other file, version or shape is refused whole (a ValueError), never shown half-read."""
    from .curator import read_file
    state, _, data = read_file(path)
    if state != 'available':
        raise ValueError(f'{path}: {state}')
    try:
        value = json.loads(data)
    except (ValueError, RecursionError) as exc:
        raise ValueError(f'{path}: malformed JSON') from exc
    documents = value.get('documents') if isinstance(value, dict) else None
    if not isinstance(value, dict) or value.get('schema') != SEALED_EPISODES_SCHEMA or not isinstance(documents, list):
        raise ValueError(f'{path}: expected {SEALED_EPISODES_SCHEMA}')
    for index, document in enumerate(documents):
        if not isinstance(document, dict) or document.get('schema') != SEALED_SOURCE_SCHEMA:
            raise ValueError(f'{path}: documents[{index}]: expected a decoded {SEALED_SOURCE_SCHEMA} document')
        try:
            _episode_rows(document, _sealed_anchor)
        except ProbeError as exc:
            raise ValueError(f'{path}: documents[{index}]: {exc}') from exc
    return tuple(documents)


def read_json(root: Path, *parts: str):
    what = "/".join(parts)
    try:
        state, _, data = read_rooted(root, *parts)
        if state != 'available':
            raise ViewError(500, 'bad_data_file', f'{what}: {state}')
        return json.loads(data)
    except (ValueError, RecursionError) as exc:
        raise ViewError(500, 'bad_data_file', f'{what}: malformed JSON') from exc


# Containers ---------------------------------------------------------------------------------------

def container_manifests(sources: FrameSources) -> list[dict]:
    """Every manifest from every `container-index/1` file, each validated. An invalid index or manifest, or a repeated
    ID, refuses the whole listing: the inventory never shows a container that does not follow the manifest shape."""
    found: list[dict] = []
    seen: set[str] = set()
    paths = sorted(sources.containers.glob('*.json')) if sources.containers.is_dir() else []
    for path in paths:
        index = read_json(sources.containers, path.name)
        if not isinstance(index, dict) or index.get('schema') != INDEX_SCHEMA or not isinstance(index.get('containers'), list):
            raise ViewError(500, 'bad_data_file', f'{path.name}: expected {INDEX_SCHEMA}')
        for manifest in index['containers']:
            try:
                validate(manifest)
            except (ManifestError, KeyError, TypeError, AttributeError) as exc:
                name = manifest.get('id') if isinstance(manifest, dict) else None
                raise ViewError(500, 'invalid_container', f'{path.name}: {name}: {exc}') from exc
            if manifest['id'] in seen:
                raise ViewError(500, 'invalid_container', f'{path.name}: {manifest["id"]}: repeated container id')
            seen.add(manifest['id'])
            found.append(dict(manifest, _study=index.get('study')))
    return found


def container_row(manifest: dict) -> dict:
    return dict(id=manifest['id'], kind=manifest['kind'], owner_role=manifest['owner_role'],
        lifecycle_state=manifest['lifecycle']['state'], retention_policy=manifest['retention'].get('policy'),
        evidence_study=manifest['provenance'].get('evidence_study'), index_study=manifest['_study'])


def containers(sources: FrameSources, after: int, limit: int) -> dict:
    rows = [container_row(m) for m in container_manifests(sources)]
    kinds: dict[str, int] = {}
    for row in rows:
        kinds[row['kind']] = kinds.get(row['kind'], 0) + 1
    window = rows[after:after + limit + 1]
    more = len(window) > limit
    return dict(items=window[:limit], next=after + limit if more else None, limit=limit, total=len(rows), kinds=kinds)


def container(sources: FrameSources, container_id: str) -> dict:
    for manifest in container_manifests(sources):
        if manifest['id'] == container_id:
            study = manifest.pop('_study')
            return dict(container=manifest, index_study=study)
    raise ViewError(404, 'unknown_container', container_id)


# Episodes -----------------------------------------------------------------------------------------

def resolve(catalog: Catalog, runs: list[RunInfo], manifests: list[dict], anchor: dict | None) -> dict | None:
    """Resolve a structured episode anchor while preserving its recorded text and frame."""
    if anchor is None:
        return None
    run_name, actor, source_id = anchor['run'], anchor['actor'], anchor['frame']
    session = source_id.rsplit('-', 1)[0] if source_id else None
    info = next((r for r in runs if (r.session == session if session is not None else r.run == run_name)), None)
    owner = info.session if info else session
    described = next((m for m in manifests if owner and m['inputs'].get('session_id') == owner), None)
    out = dict(run=info.run if info else run_name, actor=actor, frame=source_id, text=anchor['text'],
        container=described['id'] if described else None, source_id=source_id, available=False,
        availability='missing', reason=None)
    if source_id is None:
        out['reason'] = 'no_frame'
    else:
        location = source_location(catalog, runs, info, source_id)
        out.update(available=location['available'], availability=location['availability'], reason=location['reason'])
    return out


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


def episodes(catalog: Catalog, sources: FrameSources) -> dict:
    manifests = container_manifests(sources)
    runs = catalog.runs()
    documents = []
    paths = sorted(sources.probes.glob('*/episodes.json')) if sources.probes.is_dir() else []
    for path in paths:
        document = read_json(sources.probes, path.parent.name, path.name)
        try:
            found = validate_episodes(document)
        except ProbeError as exc:
            raise ViewError(500, 'bad_data_file', f'{path.parent.name}/{path.name}: {exc}') from exc
        documents.append((document, found))
    documents.extend((document, document['episodes']) for document in sources.sealed_episodes)
    lineages = []
    for document, found in documents:
        items = []
        for episode in found:
            items.append(dict(id=episode['id'], title=episode['title'], fact=episode.get('fact'), lost_at=episode['lost_at'],
                probe=episode['probe'], observed=resolve(catalog, runs, manifests, episode['observed']),
                needed=resolve(catalog, runs, manifests, episode['needed']),
                acted_without=resolve(catalog, runs, manifests, episode['acted_without'])))
        lineages.append(dict(lineage=document.get('lineage'), study=document.get('study'), note=document.get('note'),
            source=document.get('source'), episodes=items))
    return dict(lineages=lineages)


def frame_absence(run_dir: Path, source_id: str) -> str:
    return 'frame_evicted' if committed_source_state(run_dir, source_id) == 'evicted' else 'frame_unavailable'
