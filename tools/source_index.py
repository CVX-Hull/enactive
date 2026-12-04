"""Build frozen `player-source-index/1` sidecars from verified sealed-evidence or closed-session ancestors (#1025)."""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
from typing import Sequence

from harness.evaluation.core.sources import MANIFEST_SCHEMA, RECEIPT_SCHEMA
from harness.jsonio import canonical, file_sha256, strict_loads
from harness.player.source_index import (
    IMAGE_LIMIT,
    SOURCE_INDEX_SCHEMA,
    SourceIndex,
    SourceIndexError,
    SourceUnavailable,
    empty_source_index,
    validate_source_index,
)
from tools.evidence import read_index, read_manifest
from tools.player_working_state import MAX_BYTES, classify_source_pins, empty_working_state, parse_working_state, serialize_working_state


def _read_json(path: Path, limit: int = 4 * 1024 * 1024) -> tuple[bytes, dict]:
    if path.is_symlink() or not path.is_file():
        raise SourceIndexError(f'{path}: missing or symlink')
    data = path.read_bytes()
    if len(data) > limit:
        raise SourceIndexError(f'{path}: exceeds byte limit')
    value = strict_loads(data)
    if not isinstance(value, dict):
        raise SourceIndexError(f'{path}: expected JSON object')
    return data, value


def _verified_run_root(
    run_dir: Path,
    *,
    root: Path,
    world: str,
    lineage: str,
    before_admission: int | None,
    provenance: str,
    evidence_manifest_sha256: str | None,
    seal: tuple[Path, dict[str, str]] | None = None,
) -> tuple[int, str, dict, list[tuple[str, dict]]]:
    """Verify one candidate or explain why it cannot be included."""
    run_dir = run_dir.absolute()
    if not run_dir.is_relative_to(root / '.runtime') or run_dir != run_dir.resolve() or not run_dir.is_dir():
        raise SourceIndexError('expected a canonical run directory inside the project runtime')
    manifest_bytes, manifest = _read_json(run_dir / 'manifest.json')
    _, watch_start = _read_json(run_dir / 'watch-start.json', 65536)

    schema = manifest.get('schema')
    session_id = manifest.get('session')
    if schema != MANIFEST_SCHEMA or not isinstance(session_id, str):
        raise SourceIndexError('unsupported manifest or missing session identity')
    if (watch_start.get('schema') != 'campaign-watch-start/4'
            or watch_start.get('session') != session_id
            or watch_start.get('manifest_sha256') != hashlib.sha256(manifest_bytes).hexdigest()):
        raise SourceIndexError('watch-start does not bind the run manifest')

    labels = manifest.get('labels')
    if not isinstance(labels, dict):
        raise SourceIndexError('manifest labels are missing')
    if labels.get('world') != world or labels.get('lineage') != lineage:
        raise SourceIndexError('run world or lineage differs')
    admission = labels.get('admission')
    if type(admission) is not int or admission < 1:
        raise SourceIndexError('invalid run admission')
    if before_admission is not None and admission >= before_admission:
        raise SourceIndexError('run admission is at or above before-admission')

    if provenance == 'closed-session':
        # Never rely on `store-closing.json` alone; require sealed receipt.json + closed non-WAL DB.
        _, receipt = _read_json(run_dir / 'receipt.json')
        if (receipt.get('schema') != RECEIPT_SCHEMA or receipt.get('session') != session_id
                or type(receipt.get('ended_wall')) not in (int, float) or not 0 < receipt['ended_wall'] < float('inf')):
            raise SourceIndexError('receipt does not establish a closed session')

    if seal is not None:
        bundle, hashes = seal
        for name in ('manifest.json', 'watch-start.json'):
            path = run_dir / name
            if hashes.get(path.relative_to(bundle).as_posix()) != file_sha256(path):
                raise SourceIndexError(f'{name} differs from sealed evidence')
    sources_rows = closed_source_rows(run_dir, session_id, seal=seal)

    rel_root = run_dir.relative_to(root).as_posix()
    root_entry = dict(
        path=rel_root,
        provenance=provenance,
        session_id=session_id,
        admission=admission,
        evidence_manifest_sha256=evidence_manifest_sha256,
    )
    return admission, session_id, root_entry, sources_rows



def closed_source_rows(run_dir: Path, session_id: str, *, seal=None, strict=False) -> list[tuple[str, dict]]:
    """Read the closed store and verify original image hashes without opening a run manifest."""
    db_path = run_dir / 'session.sqlite3'
    if db_path.is_symlink() or not db_path.is_file():
        raise SourceIndexError('missing or symlink session database')
    wal_path = run_dir / 'session.sqlite3-wal'
    if wal_path.is_symlink() or (wal_path.exists() and wal_path.stat().st_size > 0):
        # Never open an ancestor WAL database with uncheckpointed data.
        raise SourceIndexError('session database has an uncheckpointed or symlink WAL')
    if (run_dir / 'sources').is_symlink():
        raise SourceIndexError('source directory is a symlink')
    if seal is not None:
        bundle, hashes = seal
        for name in ('session.sqlite3',):
            path = run_dir / name
            if hashes.get(path.relative_to(bundle).as_posix()) != file_sha256(path):
                raise SourceIndexError(f'{name} differs from sealed evidence')

    # Read sources and actor/step mapping from immutable closed SQLite store.
    sources_rows: list[tuple[str, dict]] = []
    uri = db_path.as_uri() + '?mode=ro&immutable=1'
    with closing(sqlite3.connect(uri, uri=True, timeout=1.0)) as conn:
        actor_dirs: dict[str, str] = {}
        for idx, (aid,) in enumerate(conn.execute('SELECT id FROM actors ORDER BY rowid').fetchall(), 1):
            actor_dirs[aid] = f'{idx:03d}'
        source_origin: dict[str, tuple[str, int]] = {}
        op_counts: dict[str, int] = {}
        for op_id, actor_id, final_json in conn.execute(
            'SELECT id, actor, final_json FROM operations ORDER BY created_wall, id'
        ).fetchall():
            op_counts[actor_id] = op_counts.get(actor_id, 0) + 1
            step = op_counts[actor_id]
            actor_label = actor_dirs.get(actor_id, actor_id[:8])
            if final_json:
                try:
                    final = json.loads(final_json)
                    src = final.get('source') if isinstance(final, dict) else None
                    if isinstance(src, dict) and isinstance(src.get('source_id'), str):
                        source_origin.setdefault(src['source_id'], (actor_label, step))
                except ValueError:
                    pass
            for (src_id,) in conn.execute(
                'SELECT source FROM native_intents WHERE operation=? AND source IS NOT NULL ORDER BY rowid',
                (op_id,),
            ).fetchall():
                source_origin.setdefault(src_id, (actor_label, step))
            for (src_id,) in conn.execute(
                'SELECT source FROM collections WHERE native_id IN '
                '(SELECT id FROM native_intents WHERE operation=?) AND source IS NOT NULL ORDER BY rowid',
                (op_id,),
            ).fetchall():
                source_origin.setdefault(src_id, (actor_label, step))

        for src_id, meta_json in conn.execute('SELECT id, metadata FROM sources ORDER BY rowid').fetchall():
            if not isinstance(src_id, str) or not src_id.startswith(session_id + '-'):
                if strict:
                    raise SourceIndexError('Foreign source in closed session store')
                continue
            try:
                meta = json.loads(meta_json)
            except ValueError:
                if strict:
                    raise
                continue
            rel = f'sources/{src_id}.png'
            png_path = run_dir / rel
            if png_path.is_symlink() or not png_path.is_file():
                if strict:
                    raise SourceIndexError(f'Invalid or changed retained source {png_path}')
                continue
            st = png_path.stat()
            if st.st_size > IMAGE_LIMIT or not isinstance(meta, dict):
                if strict:
                    raise SourceIndexError(f'Invalid or changed retained source {png_path}')
                continue
            digest = file_sha256(png_path)
            if digest != meta.get('sha256'):
                if strict:
                    raise SourceIndexError(f'Invalid or changed retained source {png_path}')
                continue
            if seal is not None and hashes.get(png_path.relative_to(bundle).as_posix()) != digest:
                raise SourceIndexError(f'{rel} differs from sealed evidence')
            actor_label, step = source_origin.get(src_id, ('001', None))
            sources_rows.append((
                src_id,
                dict(
                    relpath=rel,
                    source=meta,
                    actor=actor_label,
                    step=step,
                ),
            ))

    return sources_rows


def index_from_roots(world: str, lineage: str, entries: list, *, root: Path | None = None,
                     verify_images: bool = False) -> dict:
    """Materialize a source index solely from a normalized lineage head."""
    if not isinstance(entries, list):
        raise SourceIndexError('Lineage source roots must be a list')
    document = empty_source_index(world, lineage)
    previous = (0, '')
    for number, entry in enumerate(entries, 1):
        if not isinstance(entry, dict) or not isinstance(entry.get('sources'), dict):
            raise SourceIndexError('Malformed lineage source root')
        metadata = {key: value for key, value in entry.items() if key != 'sources'}
        position = metadata.get('admission'), metadata.get('session_id')
        if type(position[0]) is not int or not isinstance(position[1], str) or position <= previous:
            raise SourceIndexError('Lineage source roots are not in normalized order')
        previous = position
        alias = f's{number:02d}'
        document['roots'][alias] = metadata
        for identity, source in entry['sources'].items():
            if not isinstance(source, dict) or 'root' in source or identity in document['sources']:
                raise SourceIndexError('Invalid or duplicate lineage source entry')
            document['sources'][identity] = dict(root=alias, **source)
    validate_source_index(document, root_dir=root)
    if verify_images:
        if root is None:
            raise ValueError('A project root is required to verify original images')
        index = SourceIndex(document, root_dir=root)
        for entry in index.roots.values():
            directory = root / entry['path']
            if directory != directory.resolve() or not directory.is_dir():
                raise SourceIndexError(f'Required ancestor root unavailable: {directory}')
        for identity in index.sources:
            try:
                index.read_verified(identity)
            except (OSError, SourceUnavailable) as exc:
                raise SourceIndexError(f'{identity}: {exc}') from exc
    return document


def roots_from_index(index: dict) -> list[dict]:
    entries = {alias: dict(metadata, sources={}) for alias, metadata in index['roots'].items()}
    for identity, source in index['sources'].items():
        entries[source['root']]['sources'][identity] = {key: value for key, value in source.items() if key != 'root'}
    return sorted(entries.values(), key=lambda entry: (entry['admission'], entry['session_id']))


def evidence_seal(run: Path, root: Path, *, studies=None):
    """Read the indexed seal for a selected run within a canonical evidence bundle."""
    evidence = root / '.runtime' / 'evidence'
    if not run.is_relative_to(evidence) or run == evidence:
        return None, None
    name = run.relative_to(evidence).parts[0]
    bundle = evidence / name
    manifests = root / 'data' / 'evidence'
    if studies is None:
        studies = read_index(manifests)['studies']
    entry = studies.get(name, {})
    digest = entry.get('manifest_sha256')
    manifest = manifests / f'{name}.sha256'
    if (entry.get('availability') != 'present' or not isinstance(digest, str)
            or re.fullmatch(r'[0-9a-f]{64}', digest) is None or run != run.resolve()
            or manifest != manifest.resolve() or file_sha256(manifest) != digest):
        raise SourceIndexError(f'{run}: the retained evidence seal is missing or changed')
    return (bundle, read_manifest(manifest)), digest


def _sealed_file(path: Path, seal) -> str:
    bundle, hashes = seal
    if path != path.resolve() or not path.is_file():
        raise SourceIndexError(f'{path}: missing or noncanonical sealed artifact')
    digest = file_sha256(path)
    if hashes.get(path.relative_to(bundle).as_posix()) != digest:
        raise SourceIndexError(f'{path}: artifact differs from sealed evidence')
    return digest


def resolve_sealed_run(root: Path, live: Path, session: str):
    """Find the verified sealed copy by session identity after its live directory was removed."""
    if (not live.is_relative_to(root / '.runtime/computer-sessions') or live != live.resolve()
            or os.path.lexists(live)):
        raise SourceIndexError(f'{live}: only a deleted live session can be re-pointed')
    studies = read_index(root / 'data' / 'evidence')['studies']
    matches = []
    for name, entry in sorted(studies.items()):
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', name) or entry.get('availability') != 'present':
            continue
        run = root / '.runtime' / 'evidence' / name / 'run'
        if not (run / 'manifest.json').is_file():
            continue
        try:
            raw, manifest = _read_json(run / 'manifest.json')
        except (OSError, ValueError, RecursionError):
            continue
        if manifest.get('session') != session:
            continue
        seal, digest = evidence_seal(run, root, studies=studies)
        if _sealed_file(run / 'manifest.json', seal) != hashlib.sha256(raw).hexdigest():
            raise SourceIndexError(f'{run}: retained manifest changed during verification')
        matches.append((run, seal, digest))
    if len(matches) != 1:
        raise SourceIndexError(f'{live}: expected one verified sealed evidence bundle for session {session}')
    return matches[0]


def resolve_source_roots(world: str, lineage: str, entries: list, *, root: Path) -> list:
    """Verify existing roots and replace deleted live roots without changing their frozen source rows."""
    resolved = []
    for entry in entries:
        run = root / entry['path']
        if not os.path.lexists(run) and entry['provenance'] == 'closed-session':
            run, seal, digest = resolve_sealed_run(root, run, entry['session_id'])
            entry = dict(entry, path=run.relative_to(root).as_posix(), provenance='sealed-evidence',
                         evidence_manifest_sha256=digest)
        elif entry['provenance'] == 'sealed-evidence':
            seal, digest = evidence_seal(run, root)
            if seal is None or digest != entry['evidence_manifest_sha256']:
                raise SourceIndexError(f'{run}: evidence seal differs from the frozen source root')
        else:
            seal = None
        if seal is not None:
            manifest_digest = _sealed_file(run / 'manifest.json', seal)
            raw, manifest = _read_json(run / 'manifest.json')
            labels = manifest.get('labels', {})
            if (manifest_digest != hashlib.sha256(raw).hexdigest() or manifest.get('session') != entry['session_id']
                    or (labels.get('world'), labels.get('lineage'), labels.get('admission'))
                    != (world, lineage, entry['admission'])):
                raise SourceIndexError(f'{run}: sealed source root differs from the frozen session or labels')
            bundle, hashes = seal
            for source in entry['sources'].values():
                image_path = run / source['relpath']
                if hashes.get(image_path.relative_to(bundle).as_posix()) != source['source']['sha256']:
                    raise SourceIndexError(f'{image_path}: sealed image differs from the frozen source')
        resolved.append(entry)
    index_from_roots(world, lineage, resolved, root=root, verify_images=True)
    return resolved


def build_source_index(
    *,
    root: Path,
    world: str | None,
    lineage: str | None,
    before_admission: int | None = None,
    extra_runs: Sequence[Path] = (),
    include_sealed_evidence: bool = True,
    require_retained_roots: bool = False,
) -> dict:
    """Build a frozen `player-source-index/1` dict for `(world, lineage)` before `before_admission`.

    Uses canonical `.runtime/` ancestor roots backed by explicit sealed-evidence manifests or
    verified closed-session checkpoints (`receipt.json` + `watch-start.json`, non-WAL DB).
    Never copies PNGs and never opens live WAL SQLite databases.
    """
    root = root.resolve()
    if world is None or lineage is None:
        if extra_runs:
            raise SourceIndexError('explicit --extra-run requires a world and lineage')
        return empty_source_index(world, lineage)

    candidates: list[tuple[int, str, dict, list[tuple[str, dict]]]] = []
    seen_sessions: set[str] = set()
    sealed_bundles: dict[Path, tuple[Path, str | None]] = {}

    if include_sealed_evidence:
        ev_index_path = root / 'data' / 'evidence' / 'index.json'
        if ev_index_path.is_file():
            try:
                _, ev_index = _read_json(ev_index_path, 16 * 1024 * 1024)
            except (OSError, ValueError, SourceIndexError):
                ev_index = {}
            for name, entry in sorted((ev_index.get('studies') or {}).items()):
                if not isinstance(entry, dict):
                    continue
                if entry.get('availability') == 'removed':
                    continue
                bundle_dir = root / '.runtime' / 'evidence' / name
                ev_sha = entry.get('manifest_sha256')
                ev_manifest = root / 'data' / 'evidence' / f'{name}.sha256'
                verified = (isinstance(ev_sha, str) and len(ev_sha) == 64 and ev_manifest.is_file()
                            and not ev_manifest.is_symlink() and file_sha256(ev_manifest) == ev_sha)
                sealed_bundles[bundle_dir] = (ev_manifest, ev_sha if verified else None)
                if not verified:
                    continue
                run_dir = bundle_dir / 'run' if (bundle_dir / 'run' / 'manifest.json').is_file() else bundle_dir
                try:
                    found = _verified_run_root(
                        run_dir, root=root, world=world, lineage=lineage, before_admission=before_admission,
                        provenance='sealed-evidence', evidence_manifest_sha256=ev_sha,
                        seal=(bundle_dir, read_manifest(ev_manifest)) if require_retained_roots else None,
                    )
                except (OSError, ValueError, RecursionError, sqlite3.Error):
                    # Discovery is optional. Every root required for continuation enters via extra_runs.
                    continue
                if found[1] not in seen_sessions:
                    seen_sessions.add(found[1])
                    candidates.append(found)

    for extra in extra_runs:
        try:
            extra = Path(extra).absolute()
            bundle = next((path for path in sealed_bundles if extra.is_relative_to(path)), None)
            seal, digest = None, None
            if require_retained_roots:
                if bundle is not None:
                    seal_path, digest = sealed_bundles[bundle]
                    if digest is None:
                        raise SourceIndexError('required evidence seal is missing or changed')
                    seal = (bundle, read_manifest(seal_path))
                elif extra.is_relative_to(root / '.runtime' / 'evidence'):
                    raise SourceIndexError('required evidence bundle is not indexed in data/evidence/index.json')
            found = _verified_run_root(
                extra, root=root, world=world, lineage=lineage, before_admission=before_admission,
                provenance='sealed-evidence' if seal is not None else 'closed-session', evidence_manifest_sha256=digest,
                seal=seal,
            )
        except (OSError, ValueError, RecursionError, sqlite3.Error) as exc:
            raise SourceIndexError(f'Explicit --extra-run {extra} rejected: {exc}') from exc
        if found[1] not in seen_sessions:
            seen_sessions.add(found[1])
            candidates.append(found)

    candidates.sort(key=lambda item: (item[0], item[1]))
    roots: dict[str, dict] = {}
    sources: dict[str, dict] = {}
    for index, (_, _, root_entry, rows) in enumerate(candidates, 1):
        alias = f's{index:02d}'
        roots[alias] = root_entry
        for src_id, src_entry in rows:
            sources[src_id] = dict(root=alias, **src_entry)

    result = dict(schema=SOURCE_INDEX_SCHEMA, world=world, lineage=lineage, roots=roots, sources=sources)
    return validate_source_index(result, root_dir=root, expected_world=world, expected_lineage=lineage, check_labels=True)


def read_board(path: Path) -> tuple[bytes, dict]:
    """Read bounded continuation bytes without following a symlink or waiting on a special file."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(f'{path}: expected a regular working-state file')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            data = stream.read(MAX_BYTES + 2)
    finally:
        os.close(fd)
    return data, parse_working_state(data)


def board_source_pins(board: dict, index: SourceIndex, knowledge: dict, *, session: str) -> dict[str, set[str]]:
    """Keep carried pins intact and authorize only eligible, verified ancestor PNGs."""
    identities = {ref['id'] for node in board['nodes'] for ref in node['refs'] if ref['kind'] == 'source_id'}
    pins = classify_source_pins(identities, session=session, indexed=index.sources, knowledge=knowledge)
    for identity in sorted(pins['retrievable']):
        try:
            index.read_verified(identity)
        except (OSError, SourceUnavailable):
            pins['retrievable'].remove(identity)
    return pins


def write_package_continuity(
    package_dir: Path,
    *,
    root: Path,
    world: str | None = None,
    lineage: str | None = None,
    before_admission: int | None = None,
    extra_runs: Sequence[Path] = (),
    include_sealed_evidence: bool = True,
    prior_working_state: Path | None = None,
    require_retained_roots: bool = False,
) -> dict[str, str]:
    """Freeze the source index and exact Board input, and return their digests."""
    from tools.campaign_resume import atomic_sidecar

    board = (read_board(prior_working_state)[0] if prior_working_state is not None
             else serialize_working_state(empty_working_state()))
    package_dir.mkdir(parents=True, exist_ok=True)
    source_index = build_source_index(
        root=root,
        world=world,
        lineage=lineage,
        before_admission=before_admission,
        extra_runs=extra_runs,
        include_sealed_evidence=include_sealed_evidence,
        require_retained_roots=require_retained_roots,
    )
    hashes: dict[str, str] = {}
    index_bytes = (canonical(source_index) + '\n').encode('utf-8')
    for filename, data in (('source-index.json', index_bytes), ('working-state.json', board)):
        atomic_sidecar(package_dir / filename, data)
        hashes[filename] = file_sha256(package_dir / filename)
    return hashes


def main(argv: Sequence[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description='Build frozen source-index.json (player-source-index/1) and working-state.json (player-working-state/1) for a campaign package.'
    )
    parser.add_argument('--package', type=Path, required=True, help='Target package directory')
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1], help='Project root directory')
    parser.add_argument('--world', default=None, help='Package labels.world (omit for unbound)')
    parser.add_argument('--lineage', default=None, help='Package labels.lineage (omit for non-lineage)')
    parser.add_argument('--before-admission', type=int, default=None, help='Include only ancestor admissions strictly below N')
    parser.add_argument('--extra-run', type=Path, action='append', default=[], help='Additional verified closed-session run directory')
    parser.add_argument('--no-sealed-evidence', action='store_true', help='Skip data/evidence/index.json sealed bundles')
    parser.add_argument('--require-retained-roots', action='store_true', help='Verify discovered roots against their seals')
    parser.add_argument('--prior-working-state', type=Path, default=None, help='Prior admission working-state-final.json to carry into working-state.json')
    args = parser.parse_args(argv)
    try:
        hashes = write_package_continuity(
            args.package,
            root=args.root,
            world=args.world,
            lineage=args.lineage,
            before_admission=args.before_admission,
            extra_runs=args.extra_run,
            include_sealed_evidence=not args.no_sealed_evidence,
            prior_working_state=args.prior_working_state,
            require_retained_roots=args.require_retained_roots,
        )
    except (OSError, ValueError, SourceIndexError) as exc:
        parser.exit(1, f'source_index refused: {exc}\n')
    print(json.dumps(hashes, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
