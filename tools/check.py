#!/usr/bin/env python3
"""Portable computer/player checks; native compilation/gameplay are separate acceptance."""
from __future__ import annotations

import argparse
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_DOCS = ("README.md", "AGENTS.md", "NOTICE.md", "CONTRIBUTING.md", "SECURITY.md", "docs/project-management.md", "docs/overview.md", "docs/charter.md",
                 "docs/engineering.md", "docs/architecture.md", "docs/protocol.md",
                 "docs/controls.md", "docs/risks.md", "docs/runbook.md",
                 "docs/environment.md", "docs/research.md", "docs/setup.md")
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))
from harness.contracts import CONTRACTS, GENERATED_PATH, check_generated
from tools.ci import ADAPTER_TESTS, BROWSER_SUITES, COMPONENT_TESTS, LANES, PROFILE_LANES


def _document_parsers():
    """The lockfile's Markdown parsers, imported on first use.

    This file then loads on the standard library alone, which the hosted adapter and browser lanes rely on:
    they run it without the lockfile when they have nothing to do."""
    try:
        import frontmatter
        from markdown_it import MarkdownIt
    except ImportError as error:
        raise SystemExit("Development dependencies are missing; use .venv/bin/python after installing requirements-dev.lock (see docs/setup.md).") from error
    return frontmatter, MarkdownIt


class _HTMLAnchors(HTMLParser):
    def __init__(self):
        super().__init__()
        self.anchors = set()
        self.text = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if value and (key == "id" or tag == "a" and key == "name"):
                self.anchors.add(value)

    def handle_data(self, data):
        self.text.append(data)


def _heading_text(children) -> str:
    parts = []
    for token in children or ():
        if token.type in ("text", "code_inline"):
            parts.append(token.content)
        elif token.type in ("softbreak", "hardbreak"):
            parts.append(" ")
        elif token.type == "image":
            parts.append(_heading_text(token.children))
        elif token.type == "html_inline":
            html = _HTMLAnchors()
            html.feed(token.content)
            parts.extend(html.text)
    return "".join(parts)


def check_documents(root: Path) -> list[str]:
    frontmatter, MarkdownIt = _document_parsers()
    root = root.resolve()
    errors = [f"Missing required document: {name}" for name in REQUIRED_DOCS
              if not (root / name).is_file()]
    markdown = [*(root / name for name in ("README.md", "AGENTS.md", "NOTICE.md", "CONTRIBUTING.md", "SECURITY.md")), *sorted((root / "docs").rglob("*.md"))]
    parser = MarkdownIt("commonmark").enable("table")
    documents = {}
    for document in markdown:
        if not document.is_file():
            continue
        parsed = frontmatter.loads(document.read_text())
        tokens = parser.parse(parsed.content)
        headings, explicit, links = [], set(), []
        for index, block in enumerate(tokens):
            if block.type == "heading_open":
                headings.append(_heading_text(tokens[index + 1].children))
            if block.type in ("html_block", "html_inline"):
                html = _HTMLAnchors()
                html.feed(block.content)
                explicit.update(html.anchors)
            for child in block.children or ():
                if child.type == "html_inline":
                    html = _HTMLAnchors()
                    html.feed(child.content)
                    explicit.update(html.anchors)
                link = child.attrGet("href") if child.type == "link_open" else (
                    child.attrGet("src") if child.type == "image" else None)
                if link is not None:
                    links.append(link)
        documents[document.resolve()] = dict(headings=headings, anchors=explicit,
            links=links, current=parsed.metadata.get("status") in ("active", "proposed"))
    node = shutil.which("node")
    if node is None:
        errors.append("Node.js is required to validate GitHub Markdown fragments")
        return errors
    try:
        result = subprocess.run([node, str(ROOT / "tools/document_anchors.mjs")],
            input=json.dumps([doc["headings"] for doc in documents.values()]),
            text=True, capture_output=True, timeout=30, check=True, cwd=ROOT)
        for doc, anchors in zip(documents.values(), json.loads(result.stdout), strict=True):
            doc["anchors"].update(anchors)
    except (OSError, ValueError, subprocess.SubprocessError):
        errors.append("GitHub heading validator unavailable; install project-local package-lock.json dependencies")
        return errors
    graph = {}
    for document, doc in documents.items():
        graph[document] = set()
        for link in doc["links"]:
            parsed = urlsplit(link)
            if parsed.scheme or parsed.netloc:
                continue
            target = (document.parent / unquote(parsed.path)).resolve() if parsed.path else document
            if not target.is_relative_to(root.resolve()) or not target.exists():
                errors.append(f"Broken local link in {document.relative_to(root)}: {link}")
                continue
            if target in documents:
                graph[document].add(target)
                # Frozen historical prose retains its original links. Current
                # guidance must point to an actual current or historical anchor.
                if doc["current"] and parsed.fragment and unquote(parsed.fragment) not in documents[target]["anchors"]:
                    errors.append(f"Broken local fragment in {document.relative_to(root)}: {link}")
    # Each responsibility index must actually lead to its canonical content.
    # This checks reachability, not task comprehension or arbitrary file sizes.
    for index, directory in (("protocol.md", "contracts"), ("engineering.md", "standards"),
                             ("project-management.md", "workflows"), ("runbook.md", "operations"),
                             ("documentation.md", "decisions")):
        reachable, pending = set(), [(root / "docs" / index).resolve()]
        while pending:
            path = pending.pop()
            if path in reachable:
                continue
            reachable.add(path)
            pending.extend(target for target in graph.get(path, ())
                           if documents.get(target, {}).get("current"))
        for path in (root / "docs" / directory).rglob("*.md"):
            if documents.get(path.resolve(), {}).get("current") and path.resolve() not in reachable:
                errors.append(f"Current content is unreachable from docs/{index}: {path.relative_to(root)}")
    return errors


#: Each checker invocation keeps the full output of every subprocess command (except the short stdin-fed syntax
#: checks) in its own directory here, so a failure stays diagnosable even when terminal output was truncated (#421).
CHECK_LOGS = Path(".runtime") / "check-logs"
#: How long output may keep arriving after the command exits, from descendants that inherited the pipe.
DRAIN_SECONDS = 10
_log_directory: Path | None = None
_log_count = 0
_log_lock = threading.Lock()


def _log_path(command: list[str]) -> Path:
    global _log_directory, _log_count
    with _log_lock:  # lanes allocate log names concurrently
        if _log_directory is None or not _log_directory.is_dir() or not _log_directory.is_relative_to(ROOT):
            (ROOT / CHECK_LOGS).mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
            _log_directory, _log_count = Path(tempfile.mkdtemp(prefix=f"{stamp}-", dir=ROOT / CHECK_LOGS)), 0
        _log_count += 1
        count = _log_count
    name = "-".join(Path(part).name for part in command[:4])
    name = "".join(c if c.isalnum() or c in "._-" else "-" for c in name)[:60]
    return _log_directory / f"{count:02d}-{name}.log"


class _Output:
    """Copies a command's merged output to its log and the terminal until stopped.

    The thread owns the pipe: it always reads to the end (or until stopped) and closes it, even when a write
    fails, because a pipe nobody drains would block the command. The first write error is kept in `error`.
    """

    def __init__(self, stream, log, *, terminal: bool = True):
        self.stream, self.log, self.lock, self.stopped = stream, log, threading.Lock(), False
        self.error: Exception | None = None
        self.sinks = {"log": self._to_log, **({"terminal": self._to_terminal} if terminal else {})}
        self.thread = threading.Thread(target=self._copy, daemon=True)
        self.thread.start()

    def _to_log(self, line: bytes) -> None:
        self.log.write(line)
        self.log.flush()  # a killed checker still leaves the output so far

    @staticmethod
    def _to_terminal(line: bytes) -> None:
        sys.stdout.write(line.decode(errors="replace"))
        sys.stdout.flush()

    def _copy(self) -> None:
        try:
            for line in self.stream:
                with self.lock:
                    if self.stopped:
                        return
                    for name, write in list(self.sinks.items()):
                        try:
                            write(line)
                        except (OSError, ValueError) as error:  # e.g. `check.py | head`, a closed terminal, a full disk
                            del self.sinks[name]
                            self.error = self.error or OSError(f"could not write command output to the {name}: {error}")
        finally:
            self.stream.close()

    def finish(self, timeout: float) -> bool:
        """Wait for the end of output; True when it ended, False when it was cut off after `timeout` seconds."""
        self.thread.join(timeout)
        with self.lock:
            self.stopped = True
        return not self.thread.is_alive()


_print_lock = threading.Lock()
#: Commands running in lanes; an interrupt of the checker kills them (see run_lanes).
_lane_processes: set[subprocess.Popen] = set()
_lane_lock = threading.Lock()
#: Set by --quiet for one main(): print a failing command with its output and one closing line, nothing else.
_quiet = False


def run(command: list[str], *, lane: str | None = None, env: dict[str, str] | None = None, **kwargs) -> None:
    """Run one command, keeping its full output in a check log.

    Without a lane, output streams to the terminal. In a lane (run beside other lanes), the output is
    printed whole when the command ends, so lanes do not interleave on the terminal. In quiet mode a
    command is printed, whole, only when it fails."""
    label = f"[{lane}] " if lane else ""
    whole = bool(lane) or _quiet  # printed from the log when the command ends, not streamed
    if not whole:
        print("+ " + " ".join(command), flush=True)
    started = time.perf_counter()
    path, notes, failed = None, [], True
    try:
        if "input" in kwargs:  # stdin-fed syntax checks: short, silent on success
            subprocess.run(command, cwd=ROOT, check=True, **kwargs)
            failed = False
            return
        path = _log_path(command)
        environment = {**os.environ, **(env or {}), "PYTHONUNBUFFERED": "1"}
        with path.open("xb") as log:
            process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       env=environment, **kwargs)
            if lane:
                with _lane_lock:
                    _lane_processes.add(process)
            output = _Output(process.stdout, log, terminal=not whole)
            try:
                returncode = process.wait()
                # A descendant that outlived the command (an orphaned fixture server, say) can hold the pipe
                # open; read what it still sends for a bounded time instead of waiting for it to exit.
                drained = output.finish(DRAIN_SECONDS)
            except BaseException:  # as subprocess.run does: an interrupted check leaves no child running
                process.kill()
                process.wait()
                output.finish(0)  # stop the reader before the log closes
                raise
            finally:
                with _lane_lock:
                    _lane_processes.discard(process)
            if not drained:
                note = (f"Output pipe still held by a descendant {DRAIN_SECONDS}s after the command exited "
                        f"(status {returncode}); stopped reading.\n")
                log.write(note.encode())
                if not whole:  # otherwise printed with the log below
                    print(note, end="", flush=True)
        if returncode:
            notes.append(f"{label}Full output of the failed command: {path.relative_to(ROOT)}")
            raise subprocess.CalledProcessError(returncode, command)
        if output.error:
            raise output.error
        failed = False
    finally:
        notes.append(f"{label}Command elapsed: {time.perf_counter() - started:.2f}s")
        with _print_lock:
            if whole and (failed or not _quiet):
                print(f"{label}+ " + " ".join(command), flush=True)
                if path is not None and path.is_file():
                    sys.stdout.write(path.read_bytes().decode(errors="replace"))
                    sys.stdout.flush()
            if not _quiet:
                for note in notes:
                    print(note, flush=True)


def run_lanes(lanes: dict[str, list[list[str]]], *, env: dict[str, str] | None = None) -> None:
    """Run each lane's commands in order, all lanes at once; fail after every lane ends if any failed.

    An interrupt (or any error) in the checker itself kills every running lane command and starts no
    further one, then propagates."""
    failures: list[BaseException] = []
    stopped = threading.Event()

    def lane(name: str, commands: list[list[str]]) -> None:
        try:
            for command in commands:
                if stopped.is_set():
                    return
                run(command, lane=name, env=env)
        except BaseException as error:  # reported once every lane has ended
            failures.append(error)

    threads = [threading.Thread(target=lane, args=item, daemon=True) for item in lanes.items()]
    try:
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    except BaseException:
        stopped.set()
        with _lane_lock:
            for process in list(_lane_processes):
                process.kill()
        for thread in threads:
            thread.join(DRAIN_SECONDS)
        raise
    if failures:
        raise failures[0]


def main(argv: list[str] | None = None) -> int:
    """Run the selected checks, then print what passed and what was not run, and the elapsed time.

    In quiet mode those two are one line and the only output of a passing run; a failing run prints
    the failed command with its output (see run) and the error its caller reports."""
    global _quiet
    started = time.perf_counter()
    passed = None
    try:
        passed = _check(argv)
        return 0
    finally:
        elapsed = f"Checker elapsed: {time.perf_counter() - started:.2f}s"
        if not _quiet:
            print(*filter(None, (passed, elapsed)), sep="\n", flush=True)
        elif passed:
            print(passed, elapsed, flush=True)
        _quiet = False


def pytest_command(profile: str, lane: str | None = None, *, scale: bool = False) -> list[str]:
    """The pytest command of a profile that runs tests: the whole of it, or the part one hosted lane runs."""
    if lane == "adapter":
        return [sys.executable, "-m", "pytest", "-q", *ADAPTER_TESTS]
    targets = ("tests",) if profile == "full" else COMPONENT_TESTS[profile]
    # The adapter lane runs these files on its own runner, so the Python lane leaves them out.
    without = [f"--ignore={path}" for path in ADAPTER_TESTS] if lane and profile == "full" else []
    workers = min(os.cpu_count() or 4, 8) if lane is None else 4
    distribution = "worksteal" if profile == "full" and not scale else "loadfile"
    return [sys.executable, "-m", "pytest", "-q", "-n", str(workers), "--dist", distribution,
            "--max-worker-restart=0", "--durations=20", *without, *targets]


def _lane(profile: str, lane: str, suite: str | None, *, scale: bool, evidence_full: bool, no_cache: bool) -> str:
    """Run one hosted lane's part of a profile; return what ran, or that the profile has nothing for it."""
    if profile not in PROFILE_LANES:
        raise ValueError(f"Profile {profile} has no row in the lane table of tools/ci.py; refusing to treat "
                         f"lane {lane} as having nothing to do")
    if lane not in PROFILE_LANES[profile]:
        return f"Lane {lane} has nothing to do in the {profile} profile; nothing was run."
    if lane == "structure-and-python":
        _structural(evidence_full=evidence_full, no_cache=no_cache)
        ran = "structural checks only"
        if profile == "full" or profile in COMPONENT_TESTS:
            run(pytest_command(profile, lane, scale=scale), env={"ENACTIVE_RUN_SCALE": "1"} if scale else None)
            ran = ("structural checks and the Python tests except " + ", ".join(ADAPTER_TESTS) if profile == "full"
                   else f"structural checks and the {profile} tests")
            if profile == "full":
                ran += " (including the 72-hour soak)" if scale else " (routine suite)"
    elif lane == "adapter":
        run(pytest_command(profile, lane))
        ran = ", ".join(ADAPTER_TESTS)
    else:
        node = shutil.which("node")
        if node is None:
            raise ValueError("Node.js is required for the browser suites; use an existing/local runtime")
        browser_env = {"PYTHON": sys.executable}
        rehearsal_cmd = [sys.executable, "-m", "pytest", "-q", "tests/test_live_path_dress_rehearsal.py"]
        rehearsal_env = {"PYTHON": sys.executable, "ENACTIVE_REQUIRE_BROWSER": "1"}
        if suite:
            run([node, f"tests/{suite}.cjs"], env=browser_env)
            ran = f"browser suite {suite}"
            if profile == "full" and suite == "test_investigation_session":
                run(rehearsal_cmd, env=rehearsal_env)
                ran += " and live-path dress rehearsal (Chromium)"
        else:
            lanes_map = {name: [[node, f"tests/{name}.cjs"]] for name in BROWSER_SUITES}
            if profile == "full":
                lanes_map["dress_rehearsal"] = [rehearsal_cmd]
            run_lanes(lanes_map, env=rehearsal_env if profile == "full" else browser_env)
            ran = "browser suites " + ", ".join(BROWSER_SUITES) + (
                " and live-path dress rehearsal (Chromium)" if profile == "full" else "")
    return (f"Lane {lane} of the {profile} profile passed: {ran}. Only this lane's part of the profile ran "
            "here; native build and real gameplay were not run.")


def _check(argv: list[str] | None = None) -> str:
    """Run what the arguments select; return the closing line: what passed and what was not run."""
    global _quiet
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--fast", action="store_true",
                       help="Checkpoint structure/lint checks only; no behavioral or viewer tests")
    scope.add_argument("--profile", choices=("full", "editorial", "main", *COMPONENT_TESTS), default="full",
                       help="Strict validation profile (default: full); main is the structural checks a main "
                            "push runs on the tree its pull request's run already tested")
    parser.add_argument("--lane", choices=LANES,
                        help="Run only this hosted lane's part of the profile; without it the whole profile runs")
    parser.add_argument("--suite", choices=BROWSER_SUITES,
                        help="With --lane browser: run this one suite instead of the full browser lane")
    parser.add_argument("--verify-evidence-full", action="store_true", help="Hash every retained evidence file")
    parser.add_argument("--no-cache", action="store_true", help="Run Import Linter without its local cache")
    parser.add_argument("--scale", action="store_true", help="Include the 72-hour synthetic scale tests")
    parser.add_argument("--quiet", action="store_true",
                        help="Print one closing line on success, or the failing command with its full output; "
                             "the check logs keep everything either way")
    args = parser.parse_args(argv)
    if args.lane and args.fast:
        parser.error("--lane selects part of a profile and cannot be combined with --fast")
    if args.suite and args.lane != "browser":
        parser.error("--suite applies only with --lane browser")
    if args.scale and (args.fast or args.profile != "full" or args.lane not in (None, "structure-and-python")):
        parser.error("--scale requires the full profile and its Python tests")
    scale = args.scale or os.environ.get("ENACTIVE_RUN_SCALE") == "1"
    _quiet = args.quiet
    if args.lane:
        return _lane(args.profile, args.lane, args.suite, scale=scale,
                     evidence_full=args.verify_evidence_full, no_cache=args.no_cache)
    node = _structural(evidence_full=args.verify_evidence_full, no_cache=args.no_cache)
    if not args.fast and (args.profile == "full" or args.profile in COMPONENT_TESTS):
        lanes = {"pytest": [pytest_command(args.profile, scale=scale)]}
        env = {"ENACTIVE_RUN_SCALE": "1"} if scale else {}
        if "browser" in PROFILE_LANES[args.profile]:
            env["PYTHON"] = sys.executable
            lanes.update({suite: [[node, f"tests/{suite}.cjs"]] for suite in BROWSER_SUITES})
        run_lanes(lanes, env=env or None)
    if args.fast:
        return "Fast checkpoint checks passed. Behavioral tests, viewer tests, native build and real gameplay were not run."
    if args.profile == "main":
        return ("Main structural checks passed on the tree its pull request's run tested. Tests, viewer "
                "tests, native build and real gameplay were not run here.")
    if args.profile == "editorial":
        return "Editorial checks passed. Runtime tests, viewer tests, full regression, native build and real gameplay were not run."
    if args.profile in COMPONENT_TESTS:
        return f"{args.profile.capitalize()} profile checks passed. Full regression, native build and real gameplay were not run."
    soak = "72-hour soak included." if scale else "72-hour soak is opt-in."
    return f"Portable checks passed. {soak} Native build and real gameplay were not tested."


_MODULE_SYNTAX = """
const { readFileSync } = require('node:fs');
const { SourceTextModule } = require('node:vm');
for (const path of process.argv.slice(1)) {
    try {
        new SourceTextModule(readFileSync(path, 'utf8'), { identifier: path });
    } catch (error) {
        console.error(path + ': ' + error.message);
        process.exitCode = 1;
    }
}
"""


_BARE_CONTRACT_PY = re.compile(r"""(['"])([a-z]+(?:-[a-z]+)+/[0-9]+)\1""")
_BARE_CONTRACT_JS = re.compile(r"""(['"`])([a-z]+(?:-[a-z]+)+/[0-9]+)\1""")
_REJECTION_COMMENT = re.compile(r"//\s*allow-bare-contract-literal\s*$")


def _strip_js_comments(text: str) -> str:
    """Replace JS comments with spaces while preserving line count and allow-marker comments."""
    def _keep_newlines(match: re.Match[str]) -> str:
        raw = match.group(0)
        if _REJECTION_COMMENT.match(raw):
            return raw
        return re.sub(r"[^\n]", " ", raw)
    return re.sub(r"/\*[\s\S]*?\*/|//[^\n]*", _keep_newlines, text)


def check_contract_literals(root: Path) -> list[str]:
    """Catch duplicated schemas and intercepted responses at the spectator boundary (R-TECH-DEBT)."""
    browser_tests = set((root / 'tests').glob('*.cjs'))
    support_files = set((root / 'tests/fixtures/spectator').glob('*.cjs'))
    rehearsal_file = root / 'tests/test_live_path_dress_rehearsal.py'
    spectator_suites = {*(p for suite in BROWSER_SUITES if (p := root / 'tests' / f'{suite}.cjs').is_file()),
                        *support_files}
    if rehearsal_file.is_file():
        spectator_suites.add(rehearsal_file)
    files = {*browser_tests, *support_files, *(root / 'web/app').glob('*.js'), *(root / 'harness/viewer').rglob('*.py')}
    errors = []
    for path in sorted(spectator_suites):
        raw = path.read_text(encoding='utf-8')
        for number, line in enumerate(raw.splitlines(), start=1):
            if 'setRequestInterception' in line:
                errors.append(f'{path.relative_to(root)}:{number}: browser interception is forbidden. Use real stack inputs.')
    current = set(CONTRACTS.values())
    for path in sorted(files - {root / GENERATED_PATH}):
        raw = path.read_text(encoding='utf-8')
        text = raw if path.suffix == '.py' else _strip_js_comments(raw)
        pattern = _BARE_CONTRACT_PY if path.suffix == '.py' else _BARE_CONTRACT_JS
        for number, line in enumerate(text.splitlines(), start=1):
            for match in pattern.finditer(line):
                schema = match[2]
                if path in browser_tests and schema not in current and _REJECTION_COMMENT.search(line, match.end()):
                    continue
                errors.append(f'{path.relative_to(root)}:{number}: bare contract literal {schema!r}. Import its current constant.')
    return errors


def _structural(*, evidence_full: bool, no_cache: bool) -> str:
    """Run the structural checks every profile runs; return the Node executable they found."""
    _document_parsers()  # a Python without the lockfile is told so before anything runs
    if error := check_generated(ROOT):
        raise ValueError(error)
    if errors := check_contract_literals(ROOT):
        raise ValueError("\n".join(errors))
    if not _quiet:
        print("Generated spectator contracts and schema literals: passed", flush=True)
    import_linter = Path(sys.executable).parent / "lint-imports"
    if not import_linter.is_file():
        raise ValueError(f"Import Linter is missing beside {sys.executable}; use the project .venv with requirements-dev.lock installed (see docs/setup.md)")
    run([sys.executable, "-m", "ruff", "check", "--config", "pyproject.toml",  # E9 covers parse errors
         "harness", "tools", "tests"])
    cache = ["--no-cache"] if no_cache or os.environ.get("CI") else ["--cache-dir", ".runtime/import-linter"]
    run([str(import_linter), "--config", "pyproject.toml", *cache, "--no-logo"])
    node = shutil.which("node")
    if node is None:
        raise ValueError("Node.js is required for JavaScript syntax checks; use an existing/local runtime")
    modules = sorted((ROOT / "web").rglob("*.js"))
    for host in (ROOT / "tools" / "player_host", ROOT / "tools" / "curator_host"):
        modules.extend(sorted((*host.glob("*.mjs"), *host.glob("test/*.mjs"))))
    modules.extend(sorted((ROOT / "tools" / "host_shared").glob("*.mjs")))
    run([node, "--experimental-vm-modules", "--disable-warning=ExperimentalWarning", "--input-type=commonjs",
         "-e", _MODULE_SYNTAX, "--", *(str(path.relative_to(ROOT)) for path in modules)])
    errors = check_documents(ROOT)
    if errors:
        raise ValueError("\n".join(errors))
    if not _quiet:
        print("Required documents, current Markdown fragments and responsibility navigation: passed", flush=True)
    from tools.documents import check_all
    if errors := check_all(ROOT):
        raise ValueError("Document checks failed:\n" + "\n".join(errors))
    if not _quiet:
        print("Document metadata, active-page structure, the data rule, risk IDs and record indexes: passed", flush=True)
    run([sys.executable, "-m", "tools.run_ledger", "check"])
    run([sys.executable, "-m", "tools.evidence", "verify", "--full" if evidence_full else "--index-only"])
    from tools.evaluate import has_blocks
    generated = sorted(str(path.relative_to(ROOT)) for path in (ROOT / "docs").rglob("*.md")
                       if has_blocks(path.read_text()))
    run([sys.executable, "-m", "tools.evaluate", "--historical", "evaluate-table",
         "data/evaluation/run-metrics-historical-v1.jsonl",
         "--ledger", "data/evaluation/runs-historical-v3.jsonl",
         "--check", *generated])
    run(["git", "diff", "--check"])
    run(["git", "diff", "--cached", "--check"])
    return node


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, SyntaxError, subprocess.CalledProcessError) as error:
        print(f"Check failed: {error}", file=sys.stderr)
        raise SystemExit(1)
