"""Foreground commands with disposable, project-owned scratch."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
from uuid import uuid4


_JOB_LABEL = r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}"
_JOB_NAME = re.compile(rf"{_JOB_LABEL}-[a-f0-9]{{32}}")
_DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def add_commands(subparsers: argparse._SubParsersAction) -> None:
    run = subparsers.add_parser("run", help="run a foreground command with disposable scratch")
    run.add_argument("--keep-success", action="store_true", help="retain successful scratch for later gc")
    run.add_argument("job", nargs=argparse.REMAINDER, metavar="NAME -- COMMAND ...")
    run.set_defaults(handler=_run)

    gc = subparsers.add_parser("gc", help="collect inactive successful job scratch")
    gc.add_argument("--dry-run", action="store_true", help="show what would be removed")
    gc.set_defaults(handler=_gc)


@contextmanager
def _directory(path: Path | str, *, parent: int | None = None, create: bool = False):
    if create:
        try:
            os.mkdir(path, mode=0o700, dir_fd=parent)
        except FileExistsError:
            pass
    directory = os.open(path, _DIRECTORY, dir_fd=parent)
    try:
        yield directory
    finally:
        os.close(directory)


@contextmanager
def _jobs_root(runtime: Path, *, create: bool = False):
    with _directory(runtime, create=create) as runtime_fd:
        with _directory("ephemeral", parent=runtime_fd, create=create) as ephemeral_fd:
            with _directory("jobs", parent=ephemeral_fd, create=create) as jobs_fd:
                yield jobs_fd


def _result(name: str, scratch: os.stat_result, returncode: int) -> bytes:
    return json.dumps({
        "job": name,
        "scratch_device": scratch.st_dev,
        "scratch_inode": scratch.st_ino,
        "status": "success" if returncode == 0 else "failed",
        "returncode": returncode,
    }).encode("utf-8") + b"\n"


def _write_result(job: int, result: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open("result.json", flags, 0o600, dir_fd=job), "wb") as handle:
        handle.write(result)


def _successful(job: int, name: str) -> bool:
    if set(os.listdir(job)) != {"scratch", "result.json"}:
        return False
    scratch = os.stat("scratch", dir_fd=job, follow_symlinks=False)
    if not stat.S_ISDIR(scratch.st_mode):
        return False
    expected = _result(name, scratch, 0)
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    # Check before and after opening: a replacement link or special file is unverified.
    marker = os.stat("result.json", dir_fd=job, follow_symlinks=False)
    if not stat.S_ISREG(marker.st_mode):
        return False
    with os.fdopen(os.open("result.json", flags, dir_fd=job), "rb") as handle:
        if not os.path.samestat(marker, os.fstat(handle.fileno())):
            return False
        return handle.read(len(expected) + 1) == expected


def remove_scratch(path: str | Path, *, parent: int | None = None) -> None:
    """Remove a completed command's private tree without following links."""
    if not shutil.rmtree.avoids_symlink_attacks:
        raise OSError("symlink-resistant directory removal is unavailable")
    try:
        shutil.rmtree(path, dir_fd=parent)
    except PermissionError:
        # copytree can preserve sealed directory modes. Only adjust owned
        # directories opened inside scratch, never symlinks or linked files.
        for _, _, _, fd in os.fwalk(path, dir_fd=parent, follow_symlinks=False):
            info = os.fstat(fd)
            if info.st_uid == os.geteuid() and not info.st_mode & stat.S_IWUSR:
                os.fchmod(fd, stat.S_IMODE(info.st_mode) | stat.S_IWUSR)
        shutil.rmtree(path, dir_fd=parent)


def _remove_job(root: int, name: str, job: int) -> None:
    if not os.path.samestat(os.stat(name, dir_fd=root, follow_symlinks=False), os.fstat(job)):
        raise OSError("job directory was replaced")
    remove_scratch("scratch", parent=job)
    os.unlink("result.json", dir_fd=job)
    os.rmdir(name, dir_fd=root)


def _run(args: argparse.Namespace, runtime: Path) -> int:
    if len(args.job) < 3 or args.job[1] != "--" or not re.fullmatch(_JOB_LABEL, args.job[0]):
        print(
            "usage: run [--keep-success] NAME -- COMMAND ...\n"
            "NAME must start with a letter or digit and use 1–64 letters, digits, underscores or hyphens.",
            file=sys.stderr,
        )
        return 2
    label, _, *command = args.job
    runtime = runtime.absolute()
    name = f"{label}-{uuid4().hex}"
    path = runtime / "ephemeral" / "jobs" / name / "scratch"

    try:
        with _jobs_root(runtime, create=True) as root:
            os.mkdir(name, mode=0o700, dir_fd=root)
            with _directory(name, parent=root) as job:
                fcntl.flock(job, fcntl.LOCK_EX)
                os.mkdir("scratch", mode=0o700, dir_fd=job)
                scratch = os.stat("scratch", dir_fd=job, follow_symlinks=False)
                print(f"Job scratch: {path}", file=sys.stderr, flush=True)
                env = {**os.environ, "ENACTIVE_JOB_DIR": str(path), "TMPDIR": str(path)}
                try:
                    returncode = subprocess.run(command, env=env, check=False).returncode
                except OSError as exc:
                    print(f"Cannot start command: {exc}", file=sys.stderr)
                    returncode = 127 if isinstance(exc, FileNotFoundError) else 126
                _write_result(job, _result(name, scratch, returncode))
                if returncode == 0 and not args.keep_success and _successful(job, name):
                    _remove_job(root, name, job)
                    print(f"Removed job scratch: {path}", file=sys.stderr)
                else:
                    print(f"Kept job scratch: {path}", file=sys.stderr)
                return returncode if returncode >= 0 else 128 - returncode
    except KeyboardInterrupt:
        print(f"Job interrupted, scratch may remain at {path}", file=sys.stderr)
        return 130
    except OSError as exc:
        print(f"Job storage error at {path}: {exc}", file=sys.stderr)
        return 1


def _collect(root: int, name: str, *, dry_run: bool) -> str:
    if not _JOB_NAME.fullmatch(name):
        return "kept (unmanaged)"
    entry = os.stat(name, dir_fd=root, follow_symlinks=False)
    if not stat.S_ISDIR(entry.st_mode):
        return "kept (unmanaged)"
    with _directory(name, parent=root) as job:
        if not os.path.samestat(entry, os.fstat(job)):
            return "kept (job directory was replaced)"
        try:
            fcntl.flock(job, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "kept (active)"
        if not _successful(job, name):
            return "kept (failed, incomplete or unverified)"
        if dry_run:
            return "would remove"
        _remove_job(root, name, job)
        return "removed"


def _gc(args: argparse.Namespace, runtime: Path) -> int:
    exit_code = 0
    try:
        with _jobs_root(runtime) as root:
            for name in sorted(os.listdir(root)):
                try:
                    result = _collect(root, name, dry_run=args.dry_run)
                except FileNotFoundError:
                    result = "skipped (entry changed)"
                except OSError as exc:
                    result = f"cleanup error ({exc})"
                    exit_code = 1
                print(f"{result}: {name!r}")
    except FileNotFoundError:
        print("No managed job directory")
    except OSError as exc:
        print(f"Cannot open managed job directory: {exc}", file=sys.stderr)
        return 1
    return exit_code
