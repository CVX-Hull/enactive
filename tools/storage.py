"""Inspect local disk use, run disposable jobs and publish sealed media."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import stat
import sys

from tools import evidence, storage_jobs, storage_media

ROOT = Path(__file__).resolve().parents[1]
ZONES = ('state', 'assets', 'releases', 'evidence', 'cache', 'ephemeral')
GIB = 1024**3


def _usage(path: Path) -> Counter:
    # Logical bytes count each file name once, even on copy-on-write volumes.
    sizes = Counter(files=0, links=0, bytes=0)
    def count(info: os.stat_result) -> None:
        if stat.S_ISREG(info.st_mode):
            sizes.update(files=1, bytes=info.st_size)
        elif stat.S_ISLNK(info.st_mode):
            sizes.update(links=1)

    def on_error(error: OSError) -> None:
        if not isinstance(error, FileNotFoundError):
            raise error

    try:
        top = path.lstat()
        count(top)
        if stat.S_ISDIR(top.st_mode):
            # The native long-path fixture exceeds macOS's absolute path limit.
            for _, dirs, files, fd in os.fwalk(path, onerror=on_error, follow_symlinks=False):
                for name in dirs + files:
                    try:
                        count(os.stat(name, dir_fd=fd, follow_symlinks=False))
                    except FileNotFoundError:  # scratch may disappear mid-survey
                        continue
    except FileNotFoundError:
        pass
    return sizes


def _status(args: argparse.Namespace, runtime: Path) -> int:
    if runtime.is_symlink():
        raise ValueError(f'Unexpected linked runtime: {runtime}')
    free = shutil.disk_usage(runtime if runtime.exists() else runtime.parent).free
    pressure = next((label for limit, label in ((25, 'critical'), (50, 'low'), (75, 'watch'))
                     if free < limit * GIB), 'normal')
    entries = set(p.name for p in runtime.iterdir()) if runtime.exists() else set()
    other = sorted(entries.difference(ZONES))
    zones = {name: _usage(runtime / name) for name in (*ZONES, *other)}
    if args.json:
        print(json.dumps(dict(runtime=str(runtime), free_bytes=free, pressure=pressure,
                              usage=zones, unclassified=other), indent=2))
    else:
        print(f'{runtime}  |  {free / GIB:.1f} GiB free ({pressure})')
        for name, row in zones.items():
            label = ' (unclassified)' if name in other else ''
            print(f"{row['bytes'] / GIB:8.3f} GiB  {row['files']:7} files  {row['links']:5} links  {name}{label}")
    return 0


def _audit(args: argparse.Namespace, runtime: Path) -> int:
    errors, _ = evidence.verify(full=True, store=runtime / 'evidence', expected=True,
                                root=runtime.parent, manifests=runtime.parent / 'data/evidence')
    for error in errors:
        print(error, file=sys.stderr)
    if errors:
        return 1
    print('Verified sealed evidence.')
    return storage_media.verify_links(args, runtime)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    status = commands.add_parser('status', help='current checkout logical bytes and volume free space')
    status.add_argument('--json', action='store_true')
    status.set_defaults(handler=_status)
    storage_jobs.add_commands(commands)
    storage_media.add_commands(commands)
    audit = commands.add_parser('audit', help='verify the main evidence store and published links')
    audit.set_defaults(handler=_audit, shared=True)
    args = parser.parse_args(argv)
    try:
        runtime = evidence.default_store().parent if getattr(args, 'shared', False) else ROOT / '.runtime'
        return args.handler(args, runtime)
    except (ValueError, OSError) as error:
        print(f'Storage: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
