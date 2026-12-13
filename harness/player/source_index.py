"""Frozen same-lineage ancestor source index (`player-source-index/2`).

Pure player-domain data/verification helpers with no custody, server, evaluation, or curator imports.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import stat
from typing import Any

from harness.computer.protocol import ControlError, source as validate_computer_source
from harness.contracts import MAX_SOURCE_IMAGE_BYTES as IMAGE_LIMIT
from harness.contracts import valid_world_label
from harness.contracts import PLAYER_SOURCE_READ as SOURCE_READ_SCHEMA
from harness.jsonio import strict_loads
from harness.watch_terminal import MAX_SAFE_INT, actor_id_ordinal

SOURCE_INDEX_SCHEMA = 'player-source-index/2'


_HEX32 = re.compile(r'[0-9a-f]{32}')
_HEX64 = re.compile(r'[0-9a-f]{64}')
_SOURCE_ID = re.compile(r'[0-9a-f]{32}-[1-9][0-9]*')
_PROVENANCE_KINDS = frozenset(('sealed-evidence', 'closed-session'))
_UNAVAILABLE_REASONS = frozenset(('unknown-or-out-of-scope', 'missing', 'integrity-failed', 'image-limit', 'evicted'))


class SourceIndexError(ValueError):
    """Raised when a frozen `player-source-index/2` document is malformed."""


class SourceUnavailable(Exception):
    """Raised when an eligible disclosed ancestor frame cannot be read cleanly without tripping live runtime stop."""

    def __init__(self, reason: str, detail: str = '') -> None:
        if reason not in _UNAVAILABLE_REASONS:
            raise ValueError(f'Unknown source unavailable reason: {reason!r}')
        super().__init__(detail or reason)
        self.reason = reason


def empty_source_index(world: str | None = None, lineage: str | None = None) -> dict[str, Any]:
    return dict(schema=SOURCE_INDEX_SCHEMA, world=world, lineage=lineage, roots={}, sources={})


def _safe_rel_parts(rel: str, *, require_prefix: tuple[str, ...] | None = None) -> tuple[str, ...]:
    if not isinstance(rel, str) or not rel or rel.startswith('/') or '\\' in rel or '\x00' in rel:
        raise SourceIndexError(f'Invalid relative path {rel!r}')
    parts = tuple(rel.split('/'))
    if any(part in ('', '.', '..') for part in parts):
        raise SourceIndexError(f'Relative path must not traverse or contain empty segments: {rel!r}')
    if require_prefix is not None and parts[:len(require_prefix)] != require_prefix:
        raise SourceIndexError(f'Path {rel!r} must live under {"/".join(require_prefix)}/')
    return parts


def validate_source_index(
    value: object,
    *,
    root_dir: Path | None = None,
    expected_world: str | None = None,
    expected_lineage: str | None = None,
    check_labels: bool = False,
) -> dict[str, Any]:
    """Validate a closed `player-source-index/2` sidecar."""
    if not isinstance(value, dict) or set(value) != {'schema', 'world', 'lineage', 'roots', 'sources'}:
        raise SourceIndexError(f'Expected closed {SOURCE_INDEX_SCHEMA} object')
    if value['schema'] != SOURCE_INDEX_SCHEMA:
        raise SourceIndexError(f'Unsupported source index schema {value["schema"]!r}; expected {SOURCE_INDEX_SCHEMA}')
    world, lineage = value['world'], value['lineage']
    for name, label in (('world', world), ('lineage', lineage)):
        if label is not None and not valid_world_label(label):
            raise SourceIndexError(f'Invalid {name} label in source index')
    if lineage is not None and world is None:
        raise SourceIndexError('Source index lineage requires a world')
    if check_labels and (world != expected_world or lineage != expected_lineage):
        raise SourceIndexError('Source index world/lineage differs from package labels')
    roots = value['roots']
    sources = value['sources']
    if not isinstance(roots, dict) or not isinstance(sources, dict):
        raise SourceIndexError('Source index roots and sources must be objects')
    if lineage is None and (roots or sources):
        raise SourceIndexError('Source index without a lineage must have empty roots and sources')

    root_fields = {'path', 'provenance', 'session_id', 'evidence_manifest_sha256'}
    for alias, entry in roots.items():
        if not isinstance(alias, str) or _HEX32.fullmatch(alias) is None:
            raise SourceIndexError(f'Invalid ancestor root alias {alias!r}')
        if not isinstance(entry, dict) or set(entry) != root_fields:
            raise SourceIndexError(f'Ancestor root {alias!r} has invalid fields')
        _safe_rel_parts(entry['path'], require_prefix=('.runtime',))
        prov = entry['provenance']
        if prov not in _PROVENANCE_KINDS:
            raise SourceIndexError(f'Ancestor root {alias!r} has invalid provenance {prov!r}')
        if entry['session_id'] != alias:
            raise SourceIndexError(f'Ancestor root {alias!r} session does not match its key')
        ev_sha = entry['evidence_manifest_sha256']
        if prov == 'sealed-evidence':
            if not isinstance(ev_sha, str) or _HEX64.fullmatch(ev_sha) is None:
                raise SourceIndexError(f'Sealed-evidence root {alias!r} requires evidence_manifest_sha256')
        elif ev_sha is not None:
            raise SourceIndexError(f'Closed-session root {alias!r} must have null evidence_manifest_sha256')
        if root_dir is not None:
            resolved_root = (root_dir / '.runtime').resolve()
            candidate = (root_dir / entry['path']).resolve()
            if not candidate.is_relative_to(resolved_root):
                raise SourceIndexError(f'Ancestor root {alias!r} escapes .runtime/')

    source_fields = {'root', 'relpath', 'source', 'actor', 'op_seq', 'state'}
    for source_id, entry in sources.items():
        if not isinstance(source_id, str) or _SOURCE_ID.fullmatch(source_id) is None:
            raise SourceIndexError(f'Invalid ancestor source_id {source_id!r}')
        if not isinstance(entry, dict) or set(entry) != source_fields:
            raise SourceIndexError(f'Ancestor source {source_id!r} has invalid fields')
        root_alias = entry['root']
        if not isinstance(root_alias, str) or root_alias not in roots:
            raise SourceIndexError(f'Ancestor source {source_id!r} names unknown root {root_alias!r}')
        if not source_id.startswith(roots[root_alias]['session_id'] + '-'):
            raise SourceIndexError(f'Ancestor source {source_id!r} session prefix differs from root {root_alias!r}')
        parts = _safe_rel_parts(entry['relpath'])
        if parts[0] not in ('sources', 'frames') or not parts[-1].endswith('.png'):
            raise SourceIndexError(f'Ancestor source {source_id!r} relpath must point to a PNG under sources/ or frames/')
        try:
            meta = validate_computer_source(entry['source'])
        except (ControlError, ValueError, TypeError) as exc:
            raise SourceIndexError(f'Ancestor source {source_id!r} has invalid computer-source/1 metadata: {exc}') from exc
        if meta['source_id'] != source_id or meta['session'] != roots[root_alias]['session_id']:
            raise SourceIndexError(f'Ancestor source {source_id!r} metadata identity differs from index entry')
        actor_id_ordinal(entry['actor'], error=SourceIndexError)
        if type(entry['op_seq']) is not int or not 1 <= entry['op_seq'] <= MAX_SAFE_INT:
            raise SourceIndexError(f'Ancestor source {source_id!r} has invalid op_seq')
        if entry['state'] not in ('retained', 'evicted'):
            raise SourceIndexError(f'Ancestor source {source_id!r} has invalid state')
    return value


def _open_nofollow_file(base: Path, parts: tuple[str, ...]) -> int:
    """Walk every path component from `base` using O_NOFOLLOW; refuse symlinks and non-regular files."""
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, 'O_CLOEXEC', 0)
    file_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, 'O_CLOEXEC', 0)
    dfd = os.open(base, dir_flags)
    try:
        for segment in parts[:-1]:
            try:
                nxt = os.open(segment, dir_flags, dir_fd=dfd)
            except FileNotFoundError as exc:
                raise SourceUnavailable('missing', f'Missing directory segment {segment!r}') from exc
            except OSError as exc:
                raise SourceUnavailable('integrity-failed', f'Refused directory segment {segment!r}: {exc}') from exc
            os.close(dfd)
            dfd = nxt
        try:
            ffd = os.open(parts[-1], file_flags, dir_fd=dfd)
        except FileNotFoundError as exc:
            raise SourceUnavailable('missing', f'Missing ancestor frame {parts[-1]!r}') from exc
        except OSError as exc:
            raise SourceUnavailable('integrity-failed', f'Refused ancestor frame {parts[-1]!r}: {exc}') from exc
        return ffd
    finally:
        os.close(dfd)


class SourceIndex:
    """Read-only verified reader for a frozen `player-source-index/2` sidecar."""

    def __init__(self, value: dict[str, Any], *, root_dir: Path) -> None:
        self.root_dir = root_dir.absolute()
        if self.root_dir != self.root_dir.resolve():
            raise SourceIndexError('Project root must be canonical and symlink-free')
        self.value = validate_source_index(value, root_dir=self.root_dir)
        self.roots: dict[str, dict[str, Any]] = self.value['roots']
        self.sources: dict[str, dict[str, Any]] = self.value['sources']

    @classmethod
    def from_file(
        cls,
        path: Path,
        *,
        root_dir: Path,
        expected_world: str | None = None,
        expected_lineage: str | None = None,
        check_labels: bool = False,
    ) -> SourceIndex:
        try:
            absolute = path.absolute()
            parts = _safe_rel_parts(absolute.relative_to(absolute.anchor).as_posix())
            fd = _open_nofollow_file(Path(absolute.anchor), parts)
            with os.fdopen(fd, 'rb') as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                    raise SourceIndexError('Expected a regular source index file')
                data = strict_loads(stream.read())
        except (OSError, ValueError, RecursionError, SourceUnavailable) as exc:
            raise SourceIndexError(f'Unreadable source index {path}: {exc}') from exc
        validate_source_index(
            data,
            root_dir=root_dir,
            expected_world=expected_world,
            expected_lineage=expected_lineage,
            check_labels=check_labels,
        )
        return cls(data, root_dir=root_dir)

    def contains(self, source_id: str) -> bool:
        return isinstance(source_id, str) and source_id in self.sources

    def read_verified(
        self,
        source_id: str,
        *,
        max_bytes: int = IMAGE_LIMIT,
    ) -> tuple[dict[str, Any], bytes, dict[str, Any]]:
        """Read and verify an eligible ancestor frame with O_NOFOLLOW, regular-file, size, and SHA-256 checks."""
        if not self.contains(source_id):
            raise SourceUnavailable('unknown-or-out-of-scope')
        entry = self.sources[source_id]
        if entry['state'] == 'evicted':
            raise SourceUnavailable('evicted')
        root = self.roots[entry['root']]
        parts = _safe_rel_parts(root['path'], require_prefix=('.runtime',)) + _safe_rel_parts(entry['relpath'])
        fd = _open_nofollow_file(self.root_dir, parts)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                raise SourceUnavailable('integrity-failed', 'Ancestor frame is not a regular file')
            if st.st_size > max_bytes:
                raise SourceUnavailable('image-limit', 'Ancestor frame exceeds image byte cap')
            with os.fdopen(fd, 'rb', closefd=False) as stream:
                png = stream.read(max_bytes + 1)
        finally:
            os.close(fd)
        if len(png) > max_bytes:
            raise SourceUnavailable('image-limit', 'Ancestor frame exceeds image byte cap')
        if not png.startswith(b'\x89PNG\r\n\x1a\n'):
            raise SourceUnavailable('integrity-failed', 'Ancestor frame is not valid PNG bytes')
        digest = hashlib.sha256(png).hexdigest()
        meta = dict(entry['source'])
        if digest != meta['sha256']:
            raise SourceUnavailable('integrity-failed', 'Ancestor frame SHA-256 differs from frozen index')
        origin = dict(session=root['session_id'], actor=entry['actor'], op_seq=entry['op_seq'])
        return meta, png, origin
