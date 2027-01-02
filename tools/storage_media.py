"""Publish local media links backed by the sealed evidence index."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import stat
import sys

from harness.jsonio import file_sha256
from tools import evidence

COLLECTIONS = ('assets', 'releases')


def _relative_path(value: str, label: str) -> Path:
    if (any(part in ('', '.', '..') for part in value.split('/'))
            or '\\' in value or any(ord(character) < 32 or ord(character) == 127 for character in value)):
        raise evidence.EvidenceError(f'{label} must be a relative path without empty or traversal components: {value!r}')
    return Path(value)


def _require_directory(path: Path) -> None:
    if not stat.S_ISDIR(path.lstat().st_mode):
        raise evidence.EvidenceError(f'{path}: expected a directory without a symlink')


def _check_source(runtime: Path, study: str, filename: Path) -> Path:
    if not evidence.STUDY.fullmatch(study):
        raise evidence.EvidenceError(f'{study!r}: invalid study name')
    manifests = runtime.parent / 'data/evidence'
    entry = evidence.read_index(manifests)['studies'].get(study)
    if not isinstance(entry, dict) or entry.get('availability') != 'present':
        raise evidence.EvidenceError(f'{study}: study is not indexed as present')
    manifest = manifests / f'{study}.sha256'
    if not manifest.is_file() or file_sha256(manifest) != entry.get('manifest_sha256'):
        raise evidence.EvidenceError(f'{study}: manifest missing or changed since sealing')
    expected = evidence.read_manifest(manifest).get(filename.as_posix())
    if expected is None:
        raise evidence.EvidenceError(f'{study}/{filename}: not listed in the sealed manifest')

    parent = runtime
    for part in ('evidence', study, *filename.parts[:-1]):
        parent /= part
        _require_directory(parent)
    source = parent / filename.name
    mode = source.lstat().st_mode
    if not stat.S_ISREG(mode) or mode & 0o222:
        raise evidence.EvidenceError(f'{source}: expected a regular read-only sealed file without a symlink')
    if file_sha256(source) != expected:
        raise evidence.EvidenceError(f'{source}: file content differs from the sealed manifest')
    return source


def _publish(args: argparse.Namespace, runtime: Path) -> int:
    try:
        name = _relative_path(args.name, 'Published name')
        filename = _relative_path(args.relative_file, 'Evidence file')
        _require_directory(runtime)
        source = _check_source(runtime, args.study, filename)
        parent = runtime
        for part in (args.collection, *name.parts[:-1]):
            parent /= part
            parent.mkdir(exist_ok=True)
            _require_directory(parent)
        link = parent / name.name
        target = os.path.relpath(source, start=parent)
        try:
            link.symlink_to(target)
        except FileExistsError:
            if not link.is_symlink() or os.readlink(link) != target:
                raise evidence.EvidenceError(f'{link}: destination already exists') from None
        print(link)
        return 0
    except (OSError, ValueError) as error:
        print(f'Storage: {error}', file=sys.stderr)
        return 1


def _check_link(runtime: Path, link: Path) -> None:
    target = os.readlink(link)
    store = runtime / 'evidence'
    source = Path(os.path.normpath(link.parent / target))
    if (source == store or not source.is_relative_to(store)
            or target != os.path.relpath(source, start=link.parent)):
        raise evidence.EvidenceError(f'{link}: expected a canonical relative link into the evidence store')
    study, *parts = source.relative_to(store).parts
    filename = _relative_path('/'.join(parts), 'Evidence file')
    _check_source(runtime, study, filename)


def verify_links(args: argparse.Namespace, runtime: Path) -> int:
    errors = []
    verified = 0
    try:
        _require_directory(runtime)
    except FileNotFoundError:
        print('Storage: no media links to verify.')
        return 0
    except (OSError, ValueError) as error:
        print(f'Storage: {error}', file=sys.stderr)
        return 1

    for collection in COLLECTIONS:
        root = runtime / collection
        try:
            _require_directory(root)
        except FileNotFoundError:
            continue
        except (OSError, ValueError) as error:
            errors.append(str(error))
            continue
        pending = [root]
        while pending:
            path = pending.pop()
            try:
                mode = path.lstat().st_mode
                if stat.S_ISDIR(mode):
                    pending.extend(sorted(path.iterdir(), reverse=True))
                elif stat.S_ISLNK(mode):
                    _check_link(runtime, path)
                    verified += 1
                else:
                    raise evidence.EvidenceError(f'{path}: expected a published media symlink')
            except (OSError, ValueError) as error:
                errors.append(str(error))

    for error in errors:
        print(f'Storage: {error}', file=sys.stderr)
    if errors:
        return 1
    print(f'Storage: verified {verified} media links.')
    return 0


def add_commands(subparsers) -> None:
    publish = subparsers.add_parser('publish', help='link a local asset or release to a sealed evidence file')
    publish.add_argument('collection', choices=COLLECTIONS)
    publish.add_argument('name', metavar='NAME')
    publish.add_argument('study', metavar='STUDY')
    publish.add_argument('relative_file', metavar='RELATIVE_FILE')
    publish.set_defaults(shared=True, handler=_publish)
    verify = subparsers.add_parser('verify-links', help='verify local asset and release links against sealed evidence')
    verify.set_defaults(shared=True, handler=verify_links)
