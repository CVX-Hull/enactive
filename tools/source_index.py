"""Build frozen `player-source-index/2` sidecars from verified sealed-evidence or closed-session ancestors (#1025)."""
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

from harness.computer.protocol import SESSION_SCHEMA
from harness.computer.store import STORE_USER_VERSION
from harness.jsonio import canonical, file_sha256, strict_loads
from harness.watch_terminal import (
    WATCH_START_FILE, WATCH_TERMINAL_FILE, actor_id_ordinal, is_hex32, read_watch_start,
    verify_watch_terminal_on_disk,
)
from harness.player.source_index import (
    IMAGE_LIMIT,
    SOURCE_INDEX_SCHEMA,
    SourceIndex,
    SourceIndexError,
    SourceUnavailable,
    _open_nofollow_file,
    empty_source_index,
    validate_source_index,
)
from tools.campaign_resume import MANIFEST_SCHEMA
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
    provenance: str,
    evidence_manifest_sha256: str | None,
    seal: tuple[Path, dict[str, str]] | None = None,
    strict: bool = False,
) -> tuple[str, dict, list[tuple[str, dict]]]:
    """Verify one candidate or explain why it cannot be included."""
    run_dir = run_dir.absolute()
    if not run_dir.is_relative_to(root / '.runtime') or run_dir != run_dir.resolve() or not run_dir.is_dir():
        raise SourceIndexError('expected a canonical run directory inside the project runtime')
    manifest_bytes, manifest = _read_json(run_dir / 'manifest.json')
    session_id = manifest.get('session')
    if manifest.get('schema') != MANIFEST_SCHEMA or not is_hex32(session_id):
        raise SourceIndexError('unsupported manifest or missing session identity')
    labels = manifest.get('labels')
    if not isinstance(labels, dict):
        raise SourceIndexError('manifest labels are missing')
    if (labels.get('world'), labels.get('lineage')) != (world, lineage):
        raise SourceIndexError('run world or lineage differs')

    binding = dict(expected_session=session_id, expected_manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest())
    watch_start = read_watch_start(run_dir, **binding)
    terminal, receipt = verify_watch_terminal_on_disk(run_dir, expected_claim_id=watch_start['claim_id'], **binding)
    if receipt is None:
        raise SourceIndexError('source root requires a verified closed session receipt')
    if seal is not None:
        for name in ('manifest.json', WATCH_START_FILE, WATCH_TERMINAL_FILE, terminal['receipt_ref']):
            _sealed_file(run_dir / name, seal)
    rows = closed_source_rows(run_dir, session_id, seal=seal, strict=strict)

    return session_id, dict(
        path=run_dir.relative_to(root).as_posix(), provenance=provenance, session_id=session_id,
        evidence_manifest_sha256=evidence_manifest_sha256,
    ), rows


def closed_source_rows(run_dir: Path, session_id: str, *, seal=None, strict=False) -> list[tuple[str, dict]]:
    """Read retained and evicted rows from a sealed computer-session/3 store."""
    run_dir = run_dir.absolute()
    if run_dir != run_dir.resolve():
        raise SourceIndexError('session directory must be canonical')
    db_path = run_dir / 'session.sqlite3'
    if db_path.is_symlink() or not db_path.is_file():
        raise SourceIndexError('missing or symlink session database')
    wal_path = run_dir / 'session.sqlite3-wal'
    if wal_path.is_symlink() or (wal_path.exists() and (not wal_path.is_file() or wal_path.stat().st_size)):
        raise SourceIndexError('session database has an uncheckpointed or symlink WAL')
    if seal is not None:
        _sealed_file(db_path, seal)

    rows = []
    with closing(sqlite3.connect(db_path.as_uri() + '?mode=ro&immutable=1', uri=True)) as conn:
        schema = conn.execute("SELECT value FROM metadata WHERE key='schema'").fetchone()
        if conn.execute('PRAGMA user_version').fetchone() != (STORE_USER_VERSION,) or schema != (canonical(SESSION_SCHEMA),):
            raise SourceIndexError(f'expected {SESSION_SCHEMA}')
        if conn.execute('SELECT session, sealed FROM session_state WHERE singleton=1').fetchone() != (session_id, 1):
            raise SourceIndexError('session store identity or sealed state differs')
        for identity, encoded, state, actor, seq in conn.execute(
            'SELECT s.id, s.metadata, s.state, o.actor, s.op_seq FROM sources s '
            'LEFT JOIN operations o ON o.seq=s.op_seq ORDER BY s.op_seq, s.id'
        ):
            meta = strict_loads(encoded)
            if (not isinstance(meta, dict) or meta.get('source_id') != identity
                    or meta.get('session') != session_id or not isinstance(identity, str)
                    or re.fullmatch(r'[0-9a-f]{32}-[1-9][0-9]*', identity) is None):
                raise SourceIndexError('invalid source identity in session store')
            actor_id_ordinal(actor, error=SourceIndexError)
            relpath = f'sources/{identity}.png'
            if state == 'retained':
                try:
                    with os.fdopen(_open_nofollow_file(run_dir, ('sources', f'{identity}.png')), 'rb') as stream:
                        info = os.fstat(stream.fileno())
                        if not stat.S_ISREG(info.st_mode) or info.st_size > IMAGE_LIMIT:
                            raise SourceIndexError('invalid retained image file')
                        raw = stream.read(IMAGE_LIMIT + 1)
                    digest = hashlib.sha256(raw).hexdigest()
                    if len(raw) > IMAGE_LIMIT or digest != meta.get('sha256') or not raw.startswith(b'\x89PNG\r\n\x1a\n'):
                        raise SourceIndexError('retained image differs from store metadata')
                except (OSError, SourceUnavailable, SourceIndexError) as exc:
                    if strict or seal is not None:
                        raise SourceIndexError(f'{relpath}: {exc}') from exc
                    continue
                if seal is not None and seal[1].get((run_dir / relpath).relative_to(seal[0]).as_posix()) != digest:
                    raise SourceIndexError(f'{relpath}: image differs from sealed evidence')
            rows.append((identity, dict(relpath=relpath, source=meta, state=state, actor=actor, op_seq=seq)))
    return rows


def index_from_roots(world: str, lineage: str, entries: list, *, root: Path | None = None,
                     verify_images: bool = False) -> dict:
    """Materialize a source index from a normalized source catalog."""
    if not isinstance(entries, list):
        raise SourceIndexError('Lineage source roots must be a list')
    document = empty_source_index(world, lineage)
    previous = ''
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get('sources'), dict):
            raise SourceIndexError('Malformed lineage source root')
        metadata = {key: value for key, value in entry.items() if key != 'sources'}
        position = metadata.get('session_id')
        if not is_hex32(position) or position <= previous:
            raise SourceIndexError('Lineage source roots are not in normalized order')
        previous = position
        document['roots'][position] = metadata
        for identity, source in entry['sources'].items():
            if not isinstance(source, dict) or 'root' in source or identity in document['sources']:
                raise SourceIndexError('Invalid or duplicate lineage source entry')
            document['sources'][identity] = dict(root=position, **source)
    validate_source_index(document, root_dir=root)
    if verify_images:
        if root is None:
            raise ValueError('A project root is required to verify original images')
        index = SourceIndex(document, root_dir=root)
        for entry in index.roots.values():
            directory = root / entry['path']
            if directory != directory.resolve() or not directory.is_dir():
                raise SourceIndexError(f'Required ancestor root unavailable: {directory}')
        for identity, entry in index.sources.items():
            if entry['state'] == 'evicted':
                continue
            try:
                index.read_verified(identity)
            except (OSError, SourceUnavailable) as exc:
                raise SourceIndexError(f'{identity}: {exc}') from exc
    return document


def roots_from_index(index: dict) -> list[dict]:
    validate_source_index(index)
    entries = {alias: dict(metadata, sources={}) for alias, metadata in index['roots'].items()}
    for identity, source in index['sources'].items():
        entries[source['root']]['sources'][identity] = {key: value for key, value in source.items() if key != 'root'}
    return sorted(entries.values(), key=lambda entry: entry['session_id'])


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
    if (not live.is_relative_to(root / '.runtime/state/computer-sessions') or live != live.resolve()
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
    index_from_roots(world, lineage, entries)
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
                    or manifest.get('schema') != MANIFEST_SCHEMA
                    or (labels.get('world'), labels.get('lineage')) != (world, lineage)):
                raise SourceIndexError(f'{run}: sealed source root differs from the frozen session or labels')
            bundle, hashes = seal
            for source in entry['sources'].values():
                if source['state'] == 'evicted':
                    continue
                image_path = run / source['relpath']
                if hashes.get(image_path.relative_to(bundle).as_posix()) != source['source']['sha256']:
                    raise SourceIndexError(f'{image_path}: sealed image differs from the frozen source')
        resolved.append(entry)
    resolved.sort(key=lambda entry: entry['session_id'])
    index_from_roots(world, lineage, resolved, root=root, verify_images=True)
    return resolved


def build_source_index(
    *,
    root: Path,
    world: str | None,
    lineage: str | None,
    extra_runs: Sequence[Path] = (),
    include_sealed_evidence: bool = True,
    require_retained_roots: bool = False,
) -> dict:
    """Build a frozen `player-source-index/2` dict for `(world, lineage)`.

    Uses canonical `.runtime/` ancestor roots backed by explicit sealed-evidence manifests or
    verified closed-session checkpoints (`watch-terminal.json` and a sealed DB).
    Never copies PNGs and never opens live WAL SQLite databases.
    """
    root = root.resolve()
    if world is None or lineage is None:
        if extra_runs:
            raise SourceIndexError('explicit --extra-run requires a world and lineage')
        return empty_source_index(world, lineage)

    candidates: list[tuple[str, dict, list[tuple[str, dict]]]] = []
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
                        run_dir, root=root, world=world, lineage=lineage,
                        provenance='sealed-evidence', evidence_manifest_sha256=ev_sha,
                        seal=(bundle_dir, read_manifest(ev_manifest)),
                    )
                except (OSError, ValueError, RecursionError, sqlite3.Error):
                    # Discovery is optional. Every root required for continuation enters via extra_runs.
                    continue
                if found[0] not in seen_sessions:
                    seen_sessions.add(found[0])
                    candidates.append(found)

    for extra in extra_runs:
        try:
            extra = Path(extra).absolute()
            bundle = next((path for path in sealed_bundles if extra.is_relative_to(path)), None)
            seal, digest = None, None
            if bundle is not None:
                seal_path, digest = sealed_bundles[bundle]
                if digest is None:
                    raise SourceIndexError('required evidence seal is missing or changed')
                seal = (bundle, read_manifest(seal_path))
            elif extra.is_relative_to(root / '.runtime' / 'evidence'):
                raise SourceIndexError('required evidence bundle is not indexed in data/evidence/index.json')
            found = _verified_run_root(
                extra, root=root, world=world, lineage=lineage,
                provenance='sealed-evidence' if seal is not None else 'closed-session', evidence_manifest_sha256=digest,
                seal=seal, strict=require_retained_roots,
            )
        except (OSError, ValueError, RecursionError, sqlite3.Error) as exc:
            raise SourceIndexError(f'Explicit --extra-run {extra} rejected: {exc}') from exc
        if found[0] not in seen_sessions:
            seen_sessions.add(found[0])
            candidates.append(found)

    candidates.sort(key=lambda item: item[0])
    roots: dict[str, dict] = {}
    sources: dict[str, dict] = {}
    for session, root_entry, rows in candidates:
        roots[session] = root_entry
        for src_id, src_entry in rows:
            sources[src_id] = dict(root=session, **src_entry)

    result = dict(schema=SOURCE_INDEX_SCHEMA, world=world, lineage=lineage, roots=roots, sources=sources)
    validate_source_index(result, root_dir=root, expected_world=world, expected_lineage=lineage, check_labels=True)
    if require_retained_roots:
        return index_from_roots(world, lineage, roots_from_index(result), root=root, verify_images=True)
    return result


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
    identities = {ref['id'] for item in board['items'] for ref in item['refs'] if ref['kind'] == 'source_id'}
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
        description='Build frozen source-index.json (player-source-index/2) and current working-state.json for a campaign package.'
    )
    parser.add_argument('--package', type=Path, required=True, help='Target package directory')
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1], help='Project root directory')
    parser.add_argument('--world', default=None, help='Package labels.world (omit for unbound)')
    parser.add_argument('--lineage', default=None, help='Package labels.lineage (omit for non-lineage)')
    parser.add_argument('--extra-run', type=Path, action='append', default=[], help='Additional verified closed-session run directory')
    parser.add_argument('--no-sealed-evidence', action='store_true', help='Skip data/evidence/index.json sealed bundles')
    parser.add_argument('--require-retained-roots', action='store_true', help='Verify discovered roots against their seals')
    parser.add_argument('--prior-working-state', type=Path, default=None, help='Prior session working-state-final.json to carry into working-state.json')
    args = parser.parse_args(argv)
    try:
        hashes = write_package_continuity(
            args.package,
            root=args.root,
            world=args.world,
            lineage=args.lineage,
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
