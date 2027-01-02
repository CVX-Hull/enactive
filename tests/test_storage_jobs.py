import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import sys

import pytest

from tools import storage_jobs


@pytest.fixture
def storage(tmp_path):
    parser = argparse.ArgumentParser()
    storage_jobs.add_commands(parser.add_subparsers(required=True))
    runtime = tmp_path / ".runtime"

    def invoke(*argv):
        args = parser.parse_args(argv)
        return args.handler(args, runtime)

    return invoke, runtime / "ephemeral" / "jobs"


def run_python(invoke, name, source, *args, keep=False):
    options = ["--keep-success"] if keep else []
    return invoke("run", *options, name, "--", sys.executable, "-B", "-c", source, *args)


def test_success_uses_private_scratch_and_removes_it(storage, tmp_path, monkeypatch):
    invoke, jobs = storage
    monkeypatch.chdir(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "keep.txt"
    sentinel.write_text("keep")
    code = """
import os
from pathlib import Path
import sys

scratch = Path(os.environ["ENACTIVE_JOB_DIR"])
assert str(scratch) == os.environ["TMPDIR"]
assert scratch.is_absolute() and scratch.parent.parent.name == "jobs"
assert scratch.stat().st_mode & 0o777 == 0o700
assert Path.cwd().samefile(sys.argv[1])
assert sys.argv[2] == "--argument"
(scratch / "temporary.txt").write_text("scratch")
(scratch / "linked").symlink_to(Path.cwd() / "outside", target_is_directory=True)
"""
    assert run_python(invoke, "test-job", code, str(tmp_path), "--argument") == 0
    assert list(jobs.iterdir()) == []
    assert sentinel.read_text() == "keep"


def test_failure_and_explicitly_kept_success(storage, capsys):
    invoke, jobs = storage
    write_scratch = (
        "import os, pathlib; "
        "(pathlib.Path(os.environ['TMPDIR']) / 'output').write_text('job data'); "
    )
    assert run_python(invoke, "failure", write_scratch + "raise SystemExit(7)") == 7
    assert run_python(invoke, "success", write_scratch, keep=True) == 0
    failed = next(jobs.glob("failure-*"))
    successful = next(jobs.glob("success-*"))
    for job, status, code in ((failed, "failed", 7), (successful, "success", 0)):
        assert (job / "scratch" / "output").read_text() == "job data"
        result = json.loads((job / "result.json").read_text())
        assert (result["status"], result["returncode"]) == (status, code)

    assert invoke("gc", "--dry-run") == 0
    report = capsys.readouterr().out
    assert f"would remove: {successful.name!r}" in report
    assert f"kept (failed, incomplete or unverified): {failed.name!r}" in report
    assert successful.exists()

    assert invoke("gc") == 0
    assert f"removed: {successful.name!r}" in capsys.readouterr().out
    assert not successful.exists()
    assert (failed / "scratch" / "output").read_text() == "job data"


def test_gc_keeps_successful_scratch_with_active_lock(storage, capsys):
    invoke, jobs = storage
    assert run_python(invoke, "active", "pass", keep=True) == 0
    job = next(jobs.glob("active-*"))
    lock = os.open(job, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        assert invoke("gc") == 0
        assert f"kept (active): {job.name!r}" in capsys.readouterr().out
        assert (job / "scratch").is_dir()
    finally:
        os.close(lock)
    assert invoke("gc") == 0
    assert not job.exists()


def test_gc_keeps_incomplete_unknown_and_linked_entries(storage, tmp_path):
    invoke, jobs = storage
    assert run_python(invoke, "success", "pass", keep=True) == 0
    successful = next(jobs.glob("success-*"))
    unverified = jobs / ("unverified-" + "1" * 32)
    shutil.copytree(successful, unverified)
    incomplete = jobs / ("incomplete-" + "2" * 32)
    (incomplete / "scratch").mkdir(parents=True)
    unknown = jobs / "unknown"
    unknown.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "important"
    sentinel.write_text("keep")
    linked_job = jobs / ("linked-job-" + "3" * 32)
    linked_job.symlink_to(outside, target_is_directory=True)

    assert run_python(invoke, "linked-scratch", "pass", keep=True) == 0
    job_with_link = next(jobs.glob("linked-scratch-*"))
    (job_with_link / "scratch").rmdir()
    (job_with_link / "scratch").symlink_to(outside, target_is_directory=True)

    assert run_python(invoke, "linked-result", "pass", keep=True) == 0
    job_with_linked_result = next(jobs.glob("linked-result-*"))
    outside_result = outside / "result.json"
    (job_with_linked_result / "result.json").rename(outside_result)
    (job_with_linked_result / "result.json").symlink_to(outside_result)

    assert invoke("gc") == 0
    assert not successful.exists()
    assert set(jobs.iterdir()) == {
        unverified, incomplete, unknown, linked_job, job_with_link, job_with_linked_result,
    }
    assert sentinel.read_text() == "keep"


def test_gc_refuses_linked_jobs_root(storage, tmp_path):
    invoke, jobs = storage
    jobs.parent.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    jobs.symlink_to(outside, target_is_directory=True)
    assert invoke("gc") == 1
    assert run_python(invoke, "test", "pass") == 1
    assert list(outside.iterdir()) == []


def test_run_rejects_unowned_names_and_requires_separator(storage):
    invoke, jobs = storage
    assert run_python(invoke, "../saved-world", "pass") == 2
    assert invoke("run", "test", "command") == 2
    assert invoke("run", "test", "--") == 2
    assert not jobs.exists()


@pytest.mark.parametrize("keep", [False, True])
def test_cleanup_handles_copies_of_sealed_directories(storage, tmp_path, keep):
    invoke, jobs = storage
    outside = tmp_path / "sealed"
    outside.mkdir(mode=0o555)
    try:
        code = """
import os, sys
from pathlib import Path
copy = Path(os.environ['ENACTIVE_JOB_DIR']) / 'copied'
copy.mkdir()
(copy / 'speech').write_text('retained elsewhere')
(copy / 'original').symlink_to(sys.argv[1], target_is_directory=True)
copy.chmod(0o555)
"""
        assert run_python(invoke, "render", code, str(outside), keep=keep) == 0
        if keep:
            assert invoke("gc", "--dry-run") == 0
            assert next(jobs.glob("*/scratch/copied")).stat().st_mode & 0o777 == 0o555
            assert invoke("gc") == 0
        assert not list(jobs.iterdir())
        assert outside.stat().st_mode & 0o777 == 0o555
    finally:
        outside.chmod(0o700)
