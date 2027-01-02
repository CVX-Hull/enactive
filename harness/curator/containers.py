"""Draft containers for curator sessions (ADR 009's managed-draft-containers direction; #453).

A draft is work in progress the curator carries between sessions. Software, not the curator,
lists drafts, surfaces open and stale ones, renews a draft a session writes to, ages the
others, and archives one that is abandoned or promoted. Each draft is a directory with a
`curator-draft-manifest/2` manifest (kind `draft`) kept beside its files, outside the workspace.

Lifecycle: `open` → `stale` after STALE_AFTER untouched sessions → `abandoned` after
ABANDON_AFTER more, then archived. A write renews it to `open`. A submission accepted with
`from_drafts` promotes it, and it is archived.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
from tempfile import TemporaryDirectory, mkdtemp

from harness.contracts import CURATOR_DRAFT_MANIFEST
from harness.finish_up import sync_directory

STALE_AFTER = 3
ABANDON_AFTER = 3
DRAFT_ID = re.compile(r'[a-z0-9][a-z0-9-]{0,63}')
MAX_DRAFT_BYTES = 4 << 20
GENERATION_PREFIX = '.generation-'


class UnsafeTree(ValueError):
    """A tree the curator wrote holds a link, a special file or an unreadable entry."""


MAX_ENTRIES = 10_000
_DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_FILE = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def open_directory(name: str | os.PathLike, dir_fd: int | None = None) -> int:
    """Open a directory without following a link at its last component; refuse anything else."""
    try:
        fd = os.open(name, _DIRECTORY, dir_fd=dir_fd)
    except OSError as exc:
        raise UnsafeTree(f'{os.fsdecode(name)!r}: not a plain, readable directory ({type(exc).__name__})') from exc
    if not stat.S_ISDIR(os.fstat(fd).st_mode):
        os.close(fd)
        raise UnsafeTree(f'{os.fsdecode(name)!r}: not a directory')
    return fd


def read_tree(root: str | os.PathLike, *, limit: int, file_limit: int | None = None, dir_fd: int | None = None,
              max_entries: int = MAX_ENTRIES) -> dict[str, bytes]:
    """Every regular file under `root`, by relative POSIX path, read through directory descriptors.

    Each component is opened relative to its parent's descriptor with `O_NOFOLLOW`, and each
    opened object is checked with `fstat`, so a writer that swaps a directory for a link while
    this runs cannot redirect the walk outside `root`. A link, a special file, an unreadable
    entry, more than `max_entries` entries, a file over `file_limit` or a total over `limit`
    refuses the whole tree; nothing is truncated.
    """
    file_limit = limit if file_limit is None else file_limit
    files: dict[str, bytes] = {}
    total = entries = 0
    stack = [(open_directory(root, dir_fd), '')]
    try:
        while stack:
            directory, prefix = stack.pop()
            try:
                with os.scandir(directory) as listing:
                    names = [(entry.name, entry.stat(follow_symlinks=False).st_mode) for entry in listing]
                for name, mode in names:
                    entries += 1
                    if entries > max_entries:
                        raise UnsafeTree(f'more than {max_entries} entries')
                    relative = prefix + name
                    if stat.S_ISDIR(mode):
                        stack.append((open_directory(name, directory), relative + '/'))
                        continue
                    if not stat.S_ISREG(mode):
                        raise UnsafeTree(f'{relative!r}: a link or special file')
                    fd = os.open(name, _FILE, dir_fd=directory)
                    try:
                        size = os.fstat(fd)
                        if not stat.S_ISREG(size.st_mode):
                            raise UnsafeTree(f'{relative!r}: not a regular file')
                        if size.st_size > file_limit or total + size.st_size > limit:
                            raise UnsafeTree(f'{relative!r}: over the size limit')
                        with os.fdopen(fd, 'rb', closefd=False) as stream:
                            content = stream.read(min(file_limit, limit - total) + 1)
                    finally:
                        os.close(fd)
                    total += len(content)
                    if len(content) > file_limit or total > limit:
                        raise UnsafeTree(f'{relative!r}: over the size limit')
                    files[relative] = content
            finally:
                os.close(directory)
    except OSError as exc:
        raise UnsafeTree(f'unreadable entry ({type(exc).__name__})') from exc
    finally:
        for directory, _ in stack:
            os.close(directory)
    return dict(sorted(files.items()))


def write_tree(files: dict[str, bytes], dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for relative, content in files.items():
        (dest/relative).parent.mkdir(parents=True, exist_ok=True)
        (dest/relative).write_bytes(content)


def copy_tree(source: Path, dest: Path, *, limit: int = MAX_DRAFT_BYTES, file_limit: int | None = None) -> None:
    """Copy a plain tree of regular files, never following links; refuse it over the limits."""
    write_tree(read_tree(source, limit=limit, file_limit=file_limit), dest)


def _reserved_manifest(relative: str) -> bool:
    name = relative.partition('/')[0]
    return name.isascii() and name.lower() == 'manifest.json'


def digest(files: dict[str, bytes]) -> str:
    """A content digest of a draft's files (length-prefixed names and bytes), ignoring the manifest."""
    h = hashlib.sha256()
    for relative, content in sorted(files.items()):
        if _reserved_manifest(relative):
            continue
        name = relative.encode()
        h.update(len(name).to_bytes(8, 'big') + name + len(content).to_bytes(8, 'big') + content)
    return h.hexdigest()


def _digest(directory: Path) -> str:
    return digest(read_tree(directory, limit=MAX_DRAFT_BYTES))


def publish_generation(staged: Path, current: Path) -> None:
    """Flush a complete tree, then publish it with one atomic directory operation.

    After an exchange, the old generation stays at the staging path until both
    directory entries are durable. A failed write or sync can leave debris at
    the staging path. Readers use only the current path.
    """
    def fail(exc: OSError) -> None:
        raise exc

    for directory, _, names in os.walk(staged, topdown=False, onerror=fail):
        for name in names:
            with (Path(directory) / name).open('rb') as stream:
                os.fsync(stream.fileno())
        sync_directory(Path(directory))
    sync_directory(staged.parent)
    if current.exists():
        # POSIX rename alone cannot replace a populated directory.
        libc = ctypes.CDLL(None, use_errno=True)
        source, destination = os.fsencode(staged), os.fsencode(current)
        if sys.platform == 'darwin':
            result = libc.renamex_np(source, destination, ctypes.c_uint(0x2))  # RENAME_SWAP
        else:
            result = libc.renameat2(-100, source, -100, destination, ctypes.c_uint(0x2))  # AT_FDCWD, RENAME_EXCHANGE
        if result != 0:
            error = ctypes.get_errno()
            raise OSError(error, os.strerror(error), current)
    else:
        os.rename(staged, current)
    sync_directory(current.parent)
    if staged.parent != current.parent:
        sync_directory(staged.parent)
    if staged.exists():
        shutil.rmtree(staged)


def discard_staging(staging: Path, *temporary_prefixes: str) -> None:
    """Remove abandoned staging trees while the repository session lock is held."""
    for path in staging.iterdir():
        if (path.name.startswith((GENERATION_PREFIX, *temporary_prefixes))
                and path.is_dir() and not path.is_symlink()):
            shutil.rmtree(path)


def write_generation(files: dict[str, bytes], current: Path, staging: Path) -> None:
    staged = Path(mkdtemp(dir=staging, prefix=GENERATION_PREFIX))
    write_tree(files, staged)
    publish_generation(staged, current)


class Drafts:
    def __init__(self, state: Path):
        self.root = state/'drafts'
        self.archive = state/'drafts-archive'
        self.staging = state/'drafts-staging'
        for directory in (self.root, self.archive, self.staging):
            directory.mkdir(parents=True, exist_ok=True)
        discard_staging(self.staging, 'tmp')
        sync_directory(state)

    def _manifest(self, draft_id: str) -> dict:
        from harness.trace.sidecar import ManifestError, validate

        manifest = json.loads((self.root/draft_id/'manifest.json').read_text())
        try:
            validate(manifest)
        except ManifestError as exc:
            raise UnsafeTree(f'draft {draft_id!r} manifest invalid: {exc}') from exc
        if manifest['kind'] != 'draft' or manifest['id'] != draft_id:
            raise UnsafeTree(f'draft {draft_id!r} manifest identity mismatch')
        return manifest

    @staticmethod
    def _manifest_bytes(manifest: dict) -> bytes:
        from harness.trace.sidecar import validate

        validate(manifest)
        return json.dumps(manifest, indent=1, sort_keys=True).encode()

    def _write(self, draft_id: str, manifest: dict) -> None:
        target = self.root / draft_id
        with TemporaryDirectory(dir=self.staging) as tmp:
            staged = Path(tmp) / 'manifest.json'
            with staged.open('xb') as stream:
                stream.write(self._manifest_bytes(manifest))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(staged, target / 'manifest.json')
            sync_directory(target)

    def _sync_tree(self, directory: Path) -> None:
        def fail(exc: OSError) -> None:
            raise exc

        for current, _, names in os.walk(directory, topdown=False, onerror=fail):
            for name in names:
                with (Path(current) / name).open('rb') as stream:
                    os.fsync(stream.fileno())
            sync_directory(Path(current))

    def _verified_archived(self, draft_id: str) -> tuple[dict, dict[str, bytes]] | None:
        from harness.trace.sidecar import ManifestError, validate

        target = self.archive / draft_id
        manifest_path = target / 'manifest.json'
        if not manifest_path.is_file():
            return None
        try:
            raw = manifest_path.read_text(encoding='utf-8')
            manifest = json.loads(raw)
            validate(manifest)
        except (OSError, UnicodeDecodeError, ValueError, RecursionError, ManifestError) as exc:
            raise UnsafeTree(f'archived draft {draft_id!r} manifest invalid: {exc}') from exc
        if manifest['kind'] != 'draft' or manifest['id'] != draft_id:
            raise UnsafeTree(f'archived draft {draft_id!r} manifest identity mismatch')
        if manifest['lifecycle']['state'] not in ('abandoned', 'promoted'):
            raise UnsafeTree(f'archived draft {draft_id!r} has non-terminal state')
        files = {
            k: v for k, v in read_tree(target, limit=MAX_DRAFT_BYTES * 2).items()
            if not _reserved_manifest(k)
        }
        return manifest, files

    def _retire_active_dir(self, draft_id: str) -> None:
        source = self.root / draft_id
        retired_parent = Path(mkdtemp(dir=self.staging, prefix='tmp-'))
        retired = retired_parent / draft_id
        source.rename(retired)
        sync_directory(self.root)
        sync_directory(retired_parent)
        sync_directory(self.staging)
        shutil.rmtree(retired_parent)
        sync_directory(self.staging)

    def reconcile_archived(self) -> list[str]:
        """Verify archive durability and finish retiring any active copy already archived."""
        retired: list[str] = []
        for directory in sorted(p for p in self.root.iterdir() if p.is_dir()):
            draft_id = directory.name
            verified = self._verified_archived(draft_id)
            if verified is None:
                continue
            _, archived_files = verified
            active_files = {
                k: v for k, v in read_tree(directory, limit=MAX_DRAFT_BYTES * 2).items()
                if not _reserved_manifest(k)
            }
            if digest(archived_files) != digest(active_files):
                raise UnsafeTree(f'cannot retire active draft {draft_id!r}: archived payload differs')
            # Ensure the archive directory and its files are durable before removing the active copy.
            self._sync_tree(self.archive / draft_id)
            sync_directory(self.archive)
            self._retire_active_dir(draft_id)
            retired.append(draft_id)
        return retired

    def _archive_with_manifest(self, draft_id: str, manifest: dict) -> None:
        """Atomically publish the terminal archived draft before removing the active directory.

        Never writes an archived lifecycle state into `drafts/`, so a crash at any point leaves
        both `drafts/` and `drafts-archive/` readable with valid bucket/state pairs.
        """
        source = self.root / draft_id
        target = self.archive / draft_id
        files = {
            k: v for k, v in read_tree(source, limit=MAX_DRAFT_BYTES * 2).items()
            if not _reserved_manifest(k)
        }
        payload = files | {'manifest.json': self._manifest_bytes(manifest)}
        if target.exists():
            verified = self._verified_archived(draft_id)
            if verified is None:
                raise UnsafeTree(f'cannot archive draft {draft_id!r}: archive already exists')
            _, existing = verified
            if digest(existing) != digest(files):
                raise UnsafeTree(f'cannot archive draft {draft_id!r}: archive already exists')
            self._sync_tree(target)
            sync_directory(self.archive)
        else:
            write_generation(payload, target, self.staging)
            sync_directory(self.archive)
        # Move the active directory out of `drafts/` into staging atomically before recursive
        # deletion so a mid-delete crash can never leave a half-deleted active draft in `drafts/`.
        self._retire_active_dir(draft_id)

    @staticmethod
    def _touches_excluded(manifest: dict, excluded: set[str]) -> bool:
        if not excluded:
            return False
        prov = manifest.get('provenance') or {}
        touched = set(prov.get('sessions') or ()) | set(prov.get('trace_sessions') or ())
        return bool(touched & excluded)

    def list(self, states=('open', 'stale'), *, excluded_sessions=(),
             require_trace_sessions: bool = False) -> list[dict]:
        excluded = set(excluded_sessions)
        out = []
        for directory in sorted(p for p in self.root.iterdir() if p.is_dir()):
            if self._verified_archived(directory.name) is not None:
                continue
            manifest = self._manifest(directory.name)
            if manifest['lifecycle']['state'] not in states:
                continue
            if require_trace_sessions and not (manifest['provenance'].get('trace_sessions') or ()):
                raise UnsafeTree(f'draft {directory.name!r} lacks required trace_sessions attribution')
            if not self._touches_excluded(manifest, excluded):
                out.append(manifest)
        return out

    def checkout(self, target: Path, *, excluded_sessions=(),
                 require_trace_sessions: bool = False) -> dict[str, str]:
        """Copy open and stale drafts into a workspace's `drafts/`; returns their digests."""
        from harness.trace.projection import excluded_evidence

        self.reconcile_archived()
        before = {}
        for manifest in self.list(excluded_sessions=excluded_sessions,
                                  require_trace_sessions=require_trace_sessions):
            draft_id = manifest['id']
            files = {k: v for k, v in read_tree(self.root/draft_id, limit=MAX_DRAFT_BYTES * 2).items()
                     if not _reserved_manifest(k)}
            if any(excluded_evidence(Path(path)) for path in files):
                raise UnsafeTree(f'draft {draft_id!r} contains excluded evidence')
            write_tree(files, target/draft_id)
            before[draft_id] = digest(files)
        return before

    def invalidate_sessions(self, excluded_sessions) -> list[str]:
        """Persistently archive active drafts touching recovered sessions as abandoned."""
        self.reconcile_archived()
        excluded = set(excluded_sessions)
        if not excluded:
            return []
        invalidated = []
        for directory in sorted(p for p in self.root.iterdir() if p.is_dir()):
            draft_id = directory.name
            manifest = self._manifest(draft_id)
            if not self._touches_excluded(manifest, excluded):
                continue
            manifest['lifecycle'] = dict(manifest['lifecycle'], state='abandoned')
            self._archive_with_manifest(draft_id, manifest)
            invalidated.append(draft_id)
        return invalidated

    def collect(self, source: Path, session_id: str, before: dict[str, str], *, age: bool = True,
                trace_sessions=(), excluded_sessions=()) -> dict:
        """Bring a workspace's drafts back after a session; renew, create, age and archive.

        `source` and every draft are read through directory descriptors without following a
        link (see `read_tree`): a link, a special file or a tree holding one is refused, never
        copied, even if a surviving writer swaps entries during collection. `age=False` (an
        aborted session) collects without ageing. Raises `UnsafeTree` if `source` itself is
        not a plain directory.
        """
        from harness.trace.projection import excluded_evidence

        self.reconcile_archived()

        excluded = set(excluded_sessions)
        report = dict(created=[], renewed=[], aged=[], stale=[], abandoned=[], refused=[])
        parent = open_directory(source)
        try:
            with os.scandir(parent) as listing:
                names = sorted(entry.name for entry in listing)
            for draft_id in names:
                if not DRAFT_ID.fullmatch(draft_id) or (self.archive/draft_id).exists():
                    report['refused'].append(dict(id=draft_id, reason='invalid or already-archived draft id'))
                    continue
                if excluded and (self.root / draft_id / 'manifest.json').is_file():
                    if self._touches_excluded(self._manifest(draft_id), excluded):
                        report['refused'].append(dict(id=draft_id, reason='draft invalidated by aborted-session recovery'))
                        continue
                try:
                    files = read_tree(draft_id, dir_fd=parent, limit=MAX_DRAFT_BYTES)
                except UnsafeTree as exc:
                    report['refused'].append(dict(id=draft_id, reason=str(exc)))
                    continue
                if any(_reserved_manifest(path) for path in files):
                    report['refused'].append(dict(id=draft_id, reason='draft manifest.json is reserved'))
                    continue
                if any(excluded_evidence(Path(path)) for path in files):
                    report['refused'].append(dict(id=draft_id, reason='excluded evidence in draft'))
                    continue
                if digest(files) == before.get(draft_id):
                    continue
                self._renew(draft_id, files, session_id, report, trace_sessions=trace_sessions)
        finally:
            os.close(parent)
        if age:
            self._age(report)
        return report

    def _renew(self, draft_id: str, files: dict[str, bytes], session_id: str, report: dict, *,
               trace_sessions=()) -> None:
        """Replace a draft's files with the staged copy and mark it open (created or renewed)."""
        existing = (self.root/draft_id/'manifest.json').is_file()
        manifest = self._manifest(draft_id) if existing else dict(
            schema=CURATOR_DRAFT_MANIFEST, id=draft_id, kind='draft', owner_role='curator',
            inputs=dict(created_by_session=session_id), pinned={}, budgets=dict(max_bytes=MAX_DRAFT_BYTES),
            lifecycle={}, provenance=dict(sessions=[], trace_sessions=[]), retention=dict(
                policy=f'stale after {STALE_AFTER} untouched sessions, abandoned after {ABANDON_AFTER} more'))
        manifest['lifecycle'] = dict(state='open', untouched_sessions=0, last_touched_session=session_id)
        manifest['provenance']['sessions'].append(session_id)
        existing_trace = list(manifest['provenance'].get('trace_sessions') or ())
        for sid in trace_sessions:
            if isinstance(sid, str) and sid and sid not in existing_trace:
                existing_trace.append(sid)
        manifest['provenance']['trace_sessions'] = existing_trace
        write_generation(files | {'manifest.json': self._manifest_bytes(manifest)},
                         self.root / draft_id, self.staging)
        report['renewed' if existing else 'created'].append(draft_id)

    def _age(self, report: dict) -> None:
        """Age every open or stale draft this session did not write; archive the abandoned."""
        for manifest in self.list():
            draft_id = manifest['id']
            if draft_id in report['created'] or draft_id in report['renewed']:
                continue
            life = manifest['lifecycle']
            life['untouched_sessions'] = life.get('untouched_sessions', 0) + 1
            if life['state'] == 'open' and life['untouched_sessions'] >= STALE_AFTER:
                life['state'] = 'stale'
                report['stale'].append(draft_id)
            elif life['state'] == 'stale' and life['untouched_sessions'] >= STALE_AFTER + ABANDON_AFTER:
                life['state'] = 'abandoned'
                report['abandoned'].append(draft_id)
            else:
                report['aged'].append(draft_id)
            if life['state'] == 'abandoned':
                self._archive_with_manifest(draft_id, manifest)
            else:
                self._write(draft_id, manifest)

    def promote(self, draft_ids, session_id: str, *, excluded_sessions=()) -> list[str]:
        self.reconcile_archived()
        excluded = set(excluded_sessions)
        promoted = []
        for draft_id in draft_ids:
            if (not isinstance(draft_id, str) or not DRAFT_ID.fullmatch(draft_id)
                    or not (self.root/draft_id/'manifest.json').is_file()):
                continue
            manifest = self._manifest(draft_id)
            if self._touches_excluded(manifest, excluded):
                continue
            manifest['lifecycle'] = dict(manifest['lifecycle'], state='promoted', promoted_by_session=session_id)
            self._archive_with_manifest(draft_id, manifest)
            promoted.append(draft_id)
        return promoted
