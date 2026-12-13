"""Choose proportionate validation from complete Git comparisons.

A pull request gets the narrowest closed profile its complete diff qualifies for, and full otherwise.
A push to main gets the structural `main` profile: main's ruleset requires the pull request's
`controller` check with strict up-to-date status and squash merges, so main's new tree is the pull
request head that check already tested."""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ".github/workflows/check.yml"
_SHA = re.compile(r"[0-9a-f]{40}\Z")
_REGULAR = {"000000", "100644", "100755"}
_ASSETS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".mp4", ".webm"}


class EvidenceUnavailable(ValueError):
    """The requested cheap profile is not established; use full validation."""


@dataclass(frozen=True)
class Change:
    path: str
    before: str
    after: str

    @property
    def regular(self) -> bool:
        return self.before in _REGULAR and self.after in _REGULAR


@dataclass(frozen=True)
class Plan:
    profile: str
    reason: str
    scale: bool = False


# The checker inspects these root documents and every Markdown file in docs/.
ROOT_DOCUMENTS = {"README.md", "AGENTS.md", "NOTICE.md", "CONTRIBUTING.md", "SECURITY.md"}
SMOKE_TESTS = (
    "tests/test_computer_protocol.py",
    "tests/test_computer_runtime.py",
    "tests/test_player_application.py",
    "tests/test_server.py",
)
CODING_AGENT_ATTEMPTS = "data/evaluation/coding-agent-attempts.jsonl"
RECORDS_PATHS = {
    CODING_AGENT_ATTEMPTS, "docs/operations/model-routing.md", "data/evaluation/runs.jsonl",
    "data/evaluation/run-metrics.jsonl", "data/evidence/index.json",
}
RECORDS_SUFFIXES = {"data/evidence": ".sha256", ".agents/roles": ".md"}
SCALE_PATHS = {"harness/computer/store.py", "harness/trace/snapshot.py", "harness/curator/runner.py"}
# Explicit demonstrated boundaries, not inferred dependency-impact analysis.
COMPONENT_PATHS = {
    # Entries ending in "/" cover that whole tree (the spectator page, its modules and vendored libraries).
    "viewer": {"web/", "harness/viewer/", "harness/spectator_assets.py", "tools/spectator_probe.cjs",
               "tests/test_viewer.cjs", "tests/test_investigation.cjs", "tests/test_investigation_session.cjs",
               "tests/test_spectator_probe.cjs", "tests/fixtures/spectator/"},
}
COMPONENT_TESTS = {
    "viewer": ("tests/test_cli.py", *SMOKE_TESTS, "tests/test_viewer_api.py", "tests/test_viewer_frame.py",
               "tests/test_campaign_watch.py", "tests/test_continuous_play_scale.py", "tests/test_player_isolation.py",
               "tests/test_historical_isolation.py", "tests/test_legacy_runtime_purge.py",
               "tests/test_coding_agent_attempts.py"),
    "records": ("tests/test_coding_agent_attempts.py", "tests/test_coding_agent_config.py", "tests/test_run_ledger.py",
                "tests/test_evidence.py", "tests/test_delegate.py", "tests/test_host_neutrality.py",
                "tests/test_record_indexes.py", "tests/test_documents.py", "tests/test_viewer_api.py"),
}
# The hosted check runs each lane as its own job. Every lane job always runs and selects the profile for
# itself; a lane the profile does not list reports that it has nothing to do. A profile without a row is
# refused, never treated as needing no lane. The checker (`tools/check.py --lane`) and the workflow test
# read this table.
PROFILE_LANES = {
    "full": ("structure-and-python", "adapter", "browser"),
    "viewer": ("structure-and-python", "browser"),
    "records": ("structure-and-python",),
    "editorial": ("structure-and-python",),
    "main": ("structure-and-python",),
}
LANES = PROFILE_LANES["full"]
# The adapter lane runs exactly these files; the Python lane of the full profile runs every other test.
ADAPTER_TESTS = ("tests/test_player_host_adapter.py",)
# The browser lane's scripts, `tests/NAME.cjs`; the hosted job runs one per runner.
BROWSER_SUITES = ("test_viewer", "test_investigation", "test_investigation_session", "test_spectator_probe")


def editorial(path: str) -> bool:
    if path == "docs/player-guide.md":
        # The player host sends this page as its live system prompt.
        return False
    if path == "docs/operations/model-routing.md":
        # Parsed by tests/test_coding_agent_attempts.py for ledger kinds and wrapper defaults.
        return False
    value = PurePosixPath(path)
    if path in ROOT_DOCUMENTS or path.startswith("docs/") and value.suffix == ".md":
        return True
    if path.startswith("docs/acceptance/") and value.suffix in {".json", *_ASSETS}:
        return True
    return path.startswith("docs/assets/") and value.suffix in _ASSETS


def component(changes: list[Change], *, host_role_dirs: tuple[str, ...] = ()) -> str | None:
    if not changes or any(not change.regular for change in changes):
        return None
    paths = {change.path for change in changes if not editorial(change.path)}
    if paths and all(records_path(path, host_role_dirs) for path in paths):
        return "records"
    paths.discard(CODING_AGENT_ATTEMPTS)
    for name, allowed in COMPONENT_PATHS.items():
        covered = lambda path: path in allowed or any(entry.endswith("/") and path.startswith(entry) for entry in allowed)
        if paths and all(covered(path) for path in paths):
            return name
    return None


def records_path(path: str, host_role_dirs: tuple[str, ...]) -> bool:
    value = PurePosixPath(path)
    parent = value.parent.as_posix()
    return (path in RECORDS_PATHS or RECORDS_SUFFIXES.get(parent) == value.suffix
            or parent in host_role_dirs and value.suffix == ".md")


def _sha(value) -> str:
    if not isinstance(value, str) or not _SHA.fullmatch(value):
        raise EvidenceUnavailable("Missing or unsupported Git identity")
    return value


class Repository:
    def __init__(self, root: Path):
        self.root = root

    def command(self, arguments: list[str]) -> bytes:
        return subprocess.run(arguments, cwd=self.root, check=True, capture_output=True,
                              timeout=60).stdout

    def git(self, *arguments: str) -> str:
        return self.command(["git", *arguments]).decode().strip()

    def changes(self, before: str, after: str, *, merge_base: bool = False) -> list[Change]:
        before, after = _sha(before), _sha(after)
        if merge_base:
            before = _sha(self.git("merge-base", before, after))
        raw = self.command(["git", "diff", "--raw", "-z", "--no-renames", before, after, "--"])
        if not raw:
            raise EvidenceUnavailable("Empty comparison requires full validation")
        parts = raw.split(b"\0")
        if parts.pop() != b"" or len(parts) % 2:
            raise EvidenceUnavailable("Incomplete Git comparison")
        result = []
        for header, path in zip(parts[::2], parts[1::2]):
            fields = header.decode().split()
            if len(fields) != 5 or not fields[0].startswith(":") or fields[-1] not in ("A", "D", "M", "T"):
                raise EvidenceUnavailable("Unsupported Git comparison")
            result.append(Change(path.decode(), fields[0][1:], fields[1]))
        return result


def choose(repository: Repository, event_name: str, event: dict, sha: str, *,
           host_role_dirs: tuple[str, ...] = ()) -> Plan:
    head = _sha(sha)
    if repository.git("rev-parse", "HEAD") != head:
        # Full checks cannot repair validation of the wrong checkout.
        raise RuntimeError("Checkout differs from the event; refusing validation of another candidate")
    if event_name == "push" and event.get("ref") == "refs/heads/main" and event.get("after") == head:
        return Plan("main", "Main's ruleset merged this tree only after its pull request's controller check "
                            "passed on it, strict and up to date")
    try:
        if event_name != "pull_request":
            raise EvidenceUnavailable("Unsupported event requires full validation")
        pr = event.get("pull_request") or {}
        if pr.get("base", {}).get("ref") != "main":
            raise EvidenceUnavailable("Only main-targeting PRs have reduced validation")
        changes = repository.changes(pr["base"]["sha"], pr["head"]["sha"], merge_base=True)
        if changes and all(change.regular and editorial(change.path) for change in changes):
            return Plan("editorial", "Complete comparison contains only eligible editorial paths")
        if selected := component(changes, host_role_dirs=host_role_dirs):
            return Plan(selected, f"Complete comparison is contained in the explicit {selected} boundary")
        return Plan("full", "Cross-cutting, validation or unknown PR changes",
                    any(change.path in SCALE_PATHS for change in changes))
    except (EvidenceUnavailable, subprocess.SubprocessError, OSError, UnicodeError,
            json.JSONDecodeError, KeyError, TypeError) as error:
        # Expected missing/invalid read evidence never grants a reduced lane.
        # Execution failures remain outside this selector and fail the job.
        detail = str(error) if isinstance(error, EvidenceUnavailable) else type(error).__name__
        return Plan("full", f"{detail}; full validation required", scale=True)


_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_FENCE = re.compile(r"(?m)^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?^[ \t]*\1[ \t]*$", re.DOTALL)
_MODELS_LINE = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?Models?(?:\*\*)?:(?:\*\*)?\s*(.*)$", re.IGNORECASE | re.MULTILINE)
_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|[0-9]+[.)])\s+\S")


def check_pr_models_line(event: dict) -> str | None:
    """Return an error message unless the pull request body has a non-empty `Models:` line.

    Presence only: which coding agent, model or effort the lead chose is not restricted. The value may
    follow on the same line or as a populated list item right after it; fenced examples and comments are ignored."""
    raw = (event.get("pull_request") or {}).get("body") or ""
    body = _FENCE.sub("", _COMMENT.sub("", raw))
    lines = body.splitlines()
    for index, line in enumerate(lines):
        match = _MODELS_LINE.match(line)
        if match is None:
            continue
        if match.group(1).strip():
            return None
        following = next((text for text in lines[index + 1:] if text.strip()), "")
        if _LIST_ITEM.match(following):
            return None
    return ("Pull requests must include a non-empty `Models:` line in the description (the lead's and each "
            "delegate's coding agent, model and effort, or human; see the pull request template). This "
            "checks presence only and does not restrict which coding agent, model or effort was chosen.")


def main(argv=()) -> None:
    parser = argparse.ArgumentParser(description="Select a hosted validation profile.")
    parser.add_argument("--check-models", action="store_true", help="Require a Models: line on pull requests.")
    args = parser.parse_args(argv)
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    event_name = os.environ["GITHUB_EVENT_NAME"]
    if args.check_models and event_name == "pull_request" and (message := check_pr_models_line(event)):
        raise SystemExit(message)
    repository = Repository(ROOT)
    host_role_dirs = tuple(os.environ.get("RECORDS_HOST_ROLE_DIRS", "").split())
    plan = choose(repository, event_name, event, os.environ["GITHUB_SHA"], host_role_dirs=host_role_dirs)
    print(json.dumps(asdict(plan), indent=2))
    if destination := os.environ.get("GITHUB_OUTPUT"):
        with Path(destination).open("a") as stream:
            stream.write(f"profile={plan.profile}\nscale={int(plan.scale)}\n")
    if destination := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(destination).open("a") as stream:
            stream.write(f"### Portable validation: {plan.profile}\n\n{plan.reason}.\n\n")
            if plan.profile == "main":
                stream.write("Tests ran on the pull request; this push runs the structural checks only.\n")
            if plan.scale:
                stream.write("The Python lane includes the 72-hour synthetic scale tests.\n")
            stream.write("Selected checks must pass; native/gameplay qualification is separate.\n")


if __name__ == "__main__":
    main(sys.argv[1:])
