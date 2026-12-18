"""Read closed campaign sessions and package a campaign's Q4 evidence bundle.

The readers resolve one closed session package (or its sealed bundle's `run/` directory), page its sealed store
through the shared snapshot projection on an immutable connection, and list its current actor traces. Offline
tools share them; nothing here holds custody or writes inside a session.

`package` assembles a campaign's Q4 receipts from session bundles already sealed in the evidence store and
seals them as one new study through the campaign-agnostic `tools.evidence seal`:

    python -m tools.campaign_evidence package STUDY --session SESSION_STUDY [--session ...] \\
        --cited-by RECORD --note TEXT

It writes `campaign/receipts/sessions-verify-full.txt` (`tools.evidence verify --full` over the named session
studies), `frame-pair-reconciliation.json` (`frame-pair-reconciliation/1`) and `trace-projection-4-summary.json`
(`trace-projection-4-receipt/1`). Any missing, unverifiable or leaking input refuses the whole package; nothing
is sealed and the staging directory is removed.
"""
from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
import uuid

from harness.contracts import CAMPAIGN_RUN, PLAYER_WORKING_STATE
from harness.jsonio import file_sha256, strict_loads
from harness.trace import snapshot
from harness.trace.projection import LIVE_HOST, PRIVATE_TOOLS, PUBLIC_ACTOR_FILES, ProjectionError, project
from harness.trace.stores import STORE_CLOSING_MARKER, STORE_SCHEMA, STORE_USER_VERSION, sealed
from harness.watch_terminal import actor_id_ordinal, is_hex32
from tools import campaign_resume as boundary
from tools import evidence

#: Largest first line of an actor trace read to check its `host-start` header.
MAX_HEADER_BYTES = 4 * 1024 * 1024
#: Operations read per sealed-store page.
OP_PAGE_LIMIT = 256
#: The errors a reader raises for unreadable, foreign or incomplete evidence.
READ_ERRORS = (OSError, ValueError, TypeError, KeyError, sqlite3.Error, ArithmeticError, RecursionError,
               snapshot.SnapshotError, snapshot.ReadRefused)


def session_run(path: Path) -> Path:
    """The session package directory: `path` itself, or the `run/` directory of a sealed session bundle."""
    run = path.resolve(strict=True)
    if not (run/'manifest.json').exists() and (run/'run').is_dir():
        run = (run/'run').resolve(strict=True)
    return run


def closed_campaign(path: Path) -> tuple[Path, dict]:
    """Resolve a current campaign package or its sealed bundle's run directory, with its manifest."""
    run = session_run(path)
    manifest = boundary.read_json_object(run/'manifest.json', CAMPAIGN_RUN)
    if not is_hex32(manifest.get('session')):
        raise ValueError(f'{run}: invalid campaign session identity')
    return run, manifest


def sealed_store_pages(run: Path, session: str, store: tuple[int, str] = (STORE_USER_VERSION, STORE_SCHEMA)):
    """Page the sealed store through the shared snapshot projection, on an immutable connection with no lock
    sidecars. The first page also carries the actor rows. `store` is the current contract unless the caller
    selected an archived one through `harness.historical.store.paged_store`."""
    if (run/STORE_CLOSING_MARKER).exists():
        raise ValueError(f'{run}: the store is still closing')
    with sealed(run/snapshot.STORE) as db:
        cursor = 0
        while True:
            page = snapshot._read_transaction(db, cursor, 0, OP_PAGE_LIMIT, 1, store)
            if (page is None or page['version'] != store[0]
                    or strict_loads(page['metadata']['schema']) != store[1]
                    or strict_loads(page['metadata']['session']) != session
                    or page['state']['session'] != session or page['state']['sealed'] != 1):
                raise ValueError(f'{run}: expected a sealed {store[1]} store matching the manifest')
            if cursor == 0:
                page['actors'] = snapshot._dicts(db, 'SELECT id, ordinal, stage FROM actors ORDER BY ordinal')
            if cursor == 0 or page['operations']:
                yield page
            if not page['operations']:
                break
            cursor = page['operations'][-1]['seq']


def sealed_actor_traces(run: Path, session: str) -> dict[str, Path]:
    """Every actor's current-version `host.jsonl`, in actor order, each checked against its actor and session."""
    traces = {}
    for path in (run/'actors').glob('*/host.jsonl'):
        actor = path.parent.name
        actor_id_ordinal(actor)
        if path.is_symlink() or not path.is_file():
            raise ValueError(f'{path}: expected a regular actor trace')
        with path.open('rb') as stream:
            header = strict_loads(stream.readline(MAX_HEADER_BYTES + 1))
        if (not isinstance(header, dict) or header.get('type') != 'host-start'
                or (header.get('schema'), header.get('telemetry_version')) != LIVE_HOST
                or header.get('actor_id') != actor or header.get('session') != session):
            raise ValueError(f'{path}: trace does not match the current actor and session')
        traces[actor] = path
    return dict(sorted(traces.items(), key=lambda pair: actor_id_ordinal(pair[0])))


def write_offline_report(path: Path, content: str, *inputs: Path):
    """Write a new report outside the recorded inputs, evidence stores and lineage directories."""
    target = path.resolve()
    stores = {parent/'.runtime'/'evidence' for parent in (boundary.ROOT, *boundary.ROOT.parents)}
    protected = stores.union(item.resolve() for item in inputs)
    if (any(target.is_relative_to(root) for root in protected)
            or any(parent.name in {'lineage', 'lineages'} for parent in target.parents)):
        raise ValueError('Offline report output must be outside evidence and lineage directories')
    with path.open('x', encoding='utf-8') as stream:
        stream.write(content)


FRAME_PAIR_SCHEMA = 'frame-pair-reconciliation/1'
TRACE_RECEIPT_SCHEMA = 'trace-projection-4-receipt/1'
RECEIPTS = Path('campaign') / 'receipts'
#: Text that must not appear in a projected trace outside the public guide and prompt: the private plan's
#: record version, the private planning tool and the plan's commit directory.
FORBIDDEN_MARKERS = (PLAYER_WORKING_STATE, *PRIVATE_TOOLS, 'working-state-commits/')
#: Projected file names that would mean a private file was copied.
FORBIDDEN_NAMES = frozenset({'actor.json', 'route.json', 'mcp.json', 'frozen.json', 'working-state.json',
                             'working-state-final.json', 'source-index.json', 'source-availability.json',
                             'driver-receipt.json', 'host.jsonl', 'session.sqlite3'})
_PUBLIC_NAMES = frozenset(public for _, public in PUBLIC_ACTOR_FILES if public != 'final.txt')


class PackageError(ValueError):
    """The campaign's Q4 receipts cannot be produced from complete, verified inputs."""


def frame_pairs(bundle: str, run: Path) -> dict:
    """Reconcile every settled input operation of one sealed current session with the frame the actor saw
    before it (the latest frame of any earlier operation) and the frame captured after it.

    A pair is retained when both frames are retained, present and match their recorded SHA-256. Evicted or
    absent frames are counted, not refused; a retained frame whose file is missing or differs is an integrity
    failure and refuses the package."""
    _, manifest = closed_campaign(run)
    session = manifest['session']
    rows = {}
    with sealed(run/snapshot.STORE) as db:
        for identity, metadata, state in db.execute('SELECT id, metadata, state FROM sources'):
            rows[identity] = (strict_loads(metadata), state)
    missing_files = mismatched = evicted = 0
    usable = set()
    for identity, (metadata, state) in rows.items():
        if state == 'evicted':
            evicted += 1
            continue
        path = run/'sources'/f'{identity}.png'
        if path.is_symlink() or not path.is_file():
            missing_files += 1
        elif file_sha256(path) != metadata.get('sha256'):
            mismatched += 1
        else:
            usable.add(identity)
    inputs = pairs = missing_pre = missing_post = 0
    settled = 0
    latest = None
    for page in sealed_store_pages(run, session):
        settled = page['state']['settled_through']
        for operation in page['operations']:
            final = strict_loads(operation['final_json']) if operation['final_json'] else {}
            source = final.get('source') if isinstance(final, dict) else None
            post = source.get('source_id') if isinstance(source, dict) else (
                operation['frames'][-1] if operation['frames'] else None)
            if operation['kind'] == 'input':
                inputs += 1
                pre_ok, post_ok = latest in usable, post in usable
                missing_pre += not pre_ok
                missing_post += not post_ok
                pairs += pre_ok and post_ok
            if post is not None:
                latest = post
    return dict(session_bundle=bundle, settled_through=settled, settled_computer_input_ops=inputs,
                retained_pre_action_post_pairs=pairs, missing_pre_count=missing_pre, missing_post_count=missing_post,
                evicted_count=evicted, missing_source_files=missing_files, sha_mismatches=mismatched,
                total_sources=len(rows), coverage_pct=round(100.0 * pairs / inputs, 3) if inputs else 100.0,
                all_pairs_covered=pairs == inputs)


def frame_pair_receipt(bundles: dict[str, Path]) -> dict:
    sessions = [frame_pairs(name, run) for name, run in bundles.items()]
    totals = {key: sum(row[key] for row in sessions) for key in (
        'settled_computer_input_ops', 'retained_pre_action_post_pairs', 'missing_pre_count', 'missing_post_count',
        'evicted_count', 'missing_source_files', 'sha_mismatches')}
    inputs = totals['settled_computer_input_ops']
    return dict(schema=FRAME_PAIR_SCHEMA, sessions=sessions, **totals,
                coverage_pct=round(100.0 * totals['retained_pre_action_post_pairs'] / inputs, 3) if inputs else 100.0,
                all_pairs_covered=all(row['all_pairs_covered'] for row in sessions))


def trace_receipt(bundles: dict[str, Path], workspace: Path) -> dict:
    """Project the sessions with the live `trace-projection/4` (its fail-closed secret guard included) into
    `workspace`, then scan the projected bytes for private markers and file names. Each session projects under
    its study name: every sealed bundle's package directory is `run/`, and projected session names are unique."""
    named = workspace/'sessions'
    named.mkdir(parents=True)
    for study, run in bundles.items():
        (named/study).symlink_to(run, target_is_directory=True)
    out = workspace/'trace'
    project([named/study for study in bundles], out)
    files = sorted(path for path in out.rglob('*') if path.is_file())
    forbidden_names = sorted(str(path.relative_to(out)) for path in files if path.name in FORBIDDEN_NAMES)
    hits: dict[str, list[str]] = {marker: [] for marker in FORBIDDEN_MARKERS}
    public_mentions = []
    for path in files:
        data = path.read_bytes()
        relative = str(path.relative_to(out))
        if path.name in _PUBLIC_NAMES:
            if any(marker.encode() in data for marker in PRIVATE_TOOLS):
                public_mentions.append(relative)
            continue
        for marker in FORBIDDEN_MARKERS:
            if marker.encode() in data:
                hits[marker].append(relative)
    return dict(schema=TRACE_RECEIPT_SCHEMA, projection_schema='trace-projection/4', sessions=list(bundles),
                secret_guard='passed', projected_file_count=len(files),
                projected_manifest_sha256=file_sha256(out/'manifest.json'), forbidden_filenames=forbidden_names,
                forbidden_leakage_hits_excluding_public_guide=hits, public_guide_update_plan_mentions=public_mentions)


def _session_bundles(sessions: Sequence[str], store: Path) -> dict[str, Path]:
    bundles = {}
    for study in sessions:
        if study in bundles:
            raise PackageError(f'{study}: named twice')
        target = store/study
        if not target.is_dir():
            raise PackageError(f'{study}: no sealed session bundle in the evidence store')
        run, _ = closed_campaign(target)
        bundles[study] = run
    if not bundles:
        raise PackageError('Name at least one sealed session bundle')
    return bundles


def package(study: str, sessions: Sequence[str], cited_by: list[str], note: str, *, store: Path,
            manifests: Path = evidence.MANIFESTS, staging_root: Path | None = None, origin: str | None = None) -> dict:
    """Produce and seal one campaign's Q4 receipts, or refuse with nothing sealed."""
    if not evidence.STUDY.fullmatch(study):
        raise PackageError(f'study name {study!r} must be at most 80 lower-case letters, digits and hyphens')
    if study in evidence.read_index(manifests)['studies']:
        raise PackageError(f'{study} is already sealed')
    errors, notes = evidence.verify(full=True, store=store, manifests=manifests, expected=True, studies=sessions)
    if errors:
        raise PackageError('Session bundles do not verify: ' + '; '.join(errors))
    try:
        bundles = _session_bundles(sessions, store)
    except READ_ERRORS as exc:
        raise PackageError(f'Unreadable session bundle: {exc}') from exc
    staging = (staging_root or boundary.ROOT/'.runtime'/'evidence-staging')/f'{study}-{uuid.uuid4().hex[:8]}'
    staging.mkdir(parents=True)
    try:
        receipts = staging/'bundle'/RECEIPTS
        receipts.mkdir(parents=True)
        (receipts/'sessions-verify-full.txt').write_text(''.join(f'Evidence: {line}\n' for line in notes))
        try:
            pairs = frame_pair_receipt(bundles)
            trace = trace_receipt(bundles, staging/'work')
        except (*READ_ERRORS, ProjectionError) as exc:
            raise PackageError(f'Q4 receipts could not be produced: {exc}') from exc
        if pairs['missing_source_files'] or pairs['sha_mismatches']:
            raise PackageError('A retained frame is missing or differs from its recorded SHA-256')
        if trace['forbidden_filenames'] or any(trace['forbidden_leakage_hits_excluding_public_guide'].values()):
            raise PackageError('The projected trace carries a private file or marker')
        for name, value in (('frame-pair-reconciliation.json', pairs), ('trace-projection-4-summary.json', trace)):
            (receipts/name).write_text(json.dumps(value, indent=1, sort_keys=True) + '\n')
        if origin is None:
            commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=boundary.ROOT, check=True,
                                    capture_output=True, text=True).stdout.strip()
            origin = f'tools.campaign_evidence package@{commit}'
        entry = evidence.seal(study, [('.', staging/'bundle', origin)], cited_by, note, store=store, manifests=manifests)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    errors, _ = evidence.verify(full=True, store=store, manifests=manifests, expected=True, studies=[study])
    if errors:
        raise PackageError('Sealed Q4 receipts do not verify: ' + '; '.join(errors))
    return entry


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    packing = commands.add_parser('package', help="seal one campaign's Q4 receipts from sealed session bundles")
    packing.add_argument('study')
    packing.add_argument('--session', action='append', required=True, help='a sealed session bundle study')
    packing.add_argument('--cited-by', action='append', required=True, help='a tracked record citing the receipts')
    packing.add_argument('--note', required=True)
    arguments = parser.parse_args(argv)
    try:
        entry = package(arguments.study, arguments.session, arguments.cited_by, arguments.note,
                        store=evidence.default_store())
    except (PackageError, evidence.EvidenceError, OSError) as error:
        print(f'Campaign evidence: {error}', file=sys.stderr)
        return 1
    print(json.dumps(entry, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
