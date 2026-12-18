"""Exercise our tool configuration against isolated source and document fixtures."""
import os
from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from harness.contracts import GENERATED_PATHS, render_js
from tools import check, ci, documents

ROOT = Path(__file__).resolve().parents[1]


class DevToolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        shutil.copyfile(ROOT / "pyproject.toml", self.root / "pyproject.toml")
        for relative in GENERATED_PATHS:
            generated = self.root / relative
            generated.parent.mkdir(parents=True, exist_ok=True)
            generated.write_bytes(render_js())
        (self.root / "tests").mkdir()
        for suite in ci.BROWSER_SUITES:
            (self.root / "tests" / f"{suite}.cjs").touch()
        (self.root / "harness").mkdir()
        self.write("__init__.py", "")
        for package in ("computer", "player", "evaluation", "evaluation/core", "evaluation/cdda", "historical",
                        "viewer", "curator", "trace"):
            (self.root / "harness" / package).mkdir()
            self.write(f"{package}/__init__.py", "")
        for module in ("contracts", "computer/protocol", "computer/ports", "computer/runtime", "computer/channel", "computer/store", "computer/launch", "player/memory", "application", "player_client", "player_tools", "player_mcp", "server", "__main__"):
            self.write(module+".py", "")
        self.write("application.py", "from .computer import runtime\nfrom .player import memory\n")
        self.write("server.py", "import http.server\nfrom .computer import protocol\n")
        self.write("__main__.py", "from . import server\n")

    def write(self, filename, source):
        (self.root / "harness" / filename).write_text(source)

    def lint_imports(self):
        # Give Grimp only this source root, never the real checkout's harness.
        env = dict(os.environ, PYTHONPATH=str(self.root))
        return subprocess.run(
            [str(Path(sys.executable).parent / "lint-imports"), "--config", "pyproject.toml",
             "--no-cache", "--no-logo"], cwd=self.root, env=env,
            capture_output=True, text=True, timeout=30)

    def assert_broken(self, result, *modules):
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        self.assertIn("BROKEN", output)
        for module in modules:
            self.assertIn(module, output)

    def test_composition_root_and_http_adapter_are_allowed(self):
        result = self.lint_imports()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        contracts = (ROOT / "pyproject.toml").read_text().count("[[tool.importlinter.contracts]]")
        self.assertIn(f"{contracts} kept, 0 broken", result.stdout)

    def test_player_and_computer_cannot_reach_evaluation(self):
        for source in ("player/memory", "player_tools", "computer/runtime", "server"):
            self.write(source+".py", "from harness.evaluation import core\n")
            self.assert_broken(self.lint_imports(), "harness.evaluation")
            self.write(source+".py", "import http.server\nfrom .computer import protocol\n" if source == "server" else "")

    def test_contract_identifiers_cannot_import_project_or_io_modules(self):
        for module in ("harness.viewer", "harness.computer.protocol", "tools", "http", "urllib", "socket", "subprocess"):
            with self.subTest(module=module):
                self.write("contracts.py", f"import {module}\n")
                self.assert_broken(self.lint_imports(), "harness.contracts is not allowed to import", module)

    def test_evaluation_core_cannot_import_a_binding(self):
        self.write("evaluation/core/__init__.py", "from harness.evaluation import cdda\n")
        self.assert_broken(self.lint_imports(), "harness.evaluation.cdda")

    def test_live_packages_cannot_import_historical_readers(self):
        for source in ("evaluation/core/__init__.py", "trace/__init__.py", "viewer/__init__.py", "curator/__init__.py", "computer/runtime.py"):
            self.write(source, "import harness.historical\n")
            self.assert_broken(self.lint_imports(), "harness.historical")
            self.write(source, "")

    def test_player_adapters_cannot_acquire_executor_directly_or_indirectly(self):
        for source in ("player_client", "player_tools", "player_mcp"):
            self.write(source+".py", "from .computer import runtime\n")
            self.assert_broken(self.lint_imports(), "harness."+source, "harness.computer.runtime")
            self.write(source+".py", "")
        self.write("player_client.py", "from . import helper\n")
        self.write("helper.py", "from .computer import launch\n")
        self.assert_broken(self.lint_imports(), "harness.player_client", "harness.helper")

    def test_player_logic_cannot_acquire_custody_or_network(self):
        for module in ("harness.computer.runtime", "harness.computer.store", "subprocess", "socket", "tools"):
            self.write("player/memory.py", f"import {module}\n")
            self.assert_broken(self.lint_imports(), "harness.player")

    def test_computer_cannot_acquire_semantics_or_adapters(self):
        for module in ("harness.player.journal", "harness.application", "harness.player_client", "harness.server", "tools"):
            self.write("computer/runtime.py", f"import {module}\n")
            self.assert_broken(self.lint_imports(), "harness.computer")

    def test_evaluation_cannot_acquire_custody_or_network(self):
        for module in ("harness.computer.runtime", "harness.computer.channel", "harness.computer.launch",
                       "harness.application", "harness.server", "harness.player_mcp", "harness.player_client",
                       "tools", "http", "urllib", "socket", "subprocess"):
            self.write("evaluation/core/__init__.py", f"import {module}\n")
            self.assert_broken(self.lint_imports(), f"harness.evaluation is not allowed to import {module}")
            self.write("evaluation/core/__init__.py", "")

    def test_viewer_cannot_acquire_custody_or_player_access(self):
        for module in ("harness.computer.runtime", "harness.computer.channel", "harness.computer.launch",
                       "harness.application", "harness.server", "harness.player", "harness.player_client",
                       "harness.player_tools", "harness.player_mcp", "harness.__main__", "tools", "subprocess"):
            self.write("viewer/__init__.py", f"import {module}\n")
            self.assert_broken(self.lint_imports(), f"harness.viewer is not allowed to import {module}")
            self.write("viewer/__init__.py", "")

    def test_trace_cannot_acquire_custody_player_evaluation_curator_or_network(self):
        for module in ("harness.computer", "harness.application", "harness.server", "harness.player",
                       "harness.player_client", "harness.player_tools", "harness.player_mcp", "harness.evaluation",
                       "harness.viewer", "harness.curator", "harness.__main__", "tools", "http", "urllib", "socket",
                       "subprocess"):
            self.write("trace/__init__.py", f"import {module}\n")
            self.assert_broken(self.lint_imports(), f"harness.trace is not allowed to import {module}")
            self.write("trace/__init__.py", "")

    def test_curator_cannot_acquire_custody_player_or_evaluation(self):
        for module in ("harness.computer", "harness.application", "harness.server", "harness.player",
                       "harness.player_client", "harness.player_tools", "harness.player_mcp", "harness.evaluation",
                       "harness.viewer", "harness.__main__", "tools"):
            self.write("curator/__init__.py", f"import {module}\n")
            self.assert_broken(self.lint_imports(), f"harness.curator is not allowed to import {module}")
            self.write("curator/__init__.py", "")

    def test_player_computer_evaluation_and_viewer_cannot_reach_curator(self):
        defaults = {
            "application": "from .computer import runtime\nfrom .player import memory\n",
            "server": "import http.server\nfrom .computer import protocol\n",
        }
        for source, expected in (
            ("player/memory", "harness.player"),
            ("player_client", "harness.player_client"),
            ("player_tools", "harness.player_tools"),
            ("player_mcp", "harness.player_mcp"),
            ("computer/runtime", "harness.computer"),
            ("application", "harness.application"),
            ("server", "harness.server"),
            ("evaluation/core/__init__", "harness.evaluation"),
            ("viewer/__init__", "harness.viewer"),
        ):
            self.write(source + ".py", "import harness.curator\n")
            self.assert_broken(self.lint_imports(), f"{expected} is not allowed to import harness.curator")
            self.write(source + ".py", defaults.get(source, ""))

    def test_server_cannot_depend_on_cli_or_tooling(self):
        for module in ("harness.__main__", "tools"):
            self.write("server.py", f"import {module}\n")
            self.assert_broken(self.lint_imports(), "harness.server")

    def test_ruff_configuration_detects_undefined_name(self):
        self.write("computer/runtime.py", "def value():\n    return unknown_value\n")
        result = subprocess.run(
            [sys.executable, "-m", "ruff", "check", "--config", "pyproject.toml",
             "--no-cache", "harness"], cwd=self.root, capture_output=True, text=True, timeout=30)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("F821", result.stdout)
        self.assertIn("unknown_value", result.stdout)
        # The checker relies on Ruff for parse errors (it has no separate compile step).
        self.write("computer/runtime.py", "def broken(:\n")
        result = subprocess.run(
            [sys.executable, "-m", "ruff", "check", "--config", "pyproject.toml",
             "--no-cache", "harness"], cwd=self.root, capture_output=True, text=True, timeout=30)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("runtime.py", result.stdout)

    def test_markdown_reference_links_and_images_are_checked(self):
        for name in check.REQUIRED_DOCS:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        (self.root / "README.md").write_text(
            "[missing][target]\n\n[target]: docs/missing.md\n\n"
            "![picture][image]\n\n[image]: ../outside.png\n\n"
            "`[code](ignored.md)`\n\n```md\n[example](ignored.md)\n```\n")
        errors = check.check_documents(self.root)
        self.assertEqual(len(errors), 2, errors)
        self.assertTrue(any("docs/missing.md" in error for error in errors))
        self.assertTrue(any("../outside.png" in error for error in errors))

    def test_spectator_suites_must_use_real_responses(self):
        for suite in ci.BROWSER_SUITES:
            path = self.root / "tests" / f"{suite}.cjs"
            path.write_text("// a response rewrite using setRequestInterception\n")
            with self.subTest(suite=suite):
                self.assertEqual(check.check_contract_literals(self.root),
                                 [f"tests/{suite}.cjs:1: browser interception is forbidden. Use real stack inputs."])
            path.write_text("")

    def checker_commands(self, arguments, fail_command=None, output=None):
        (self.root / "web").mkdir(exist_ok=True)
        (self.root / "web/viewer.js").write_text("export const ready = true;\n")
        executed = []
        output = output if output is not None else io.StringIO()

        def record(command, **kwargs):
            if command[-1] in {f"tests/{suite}.cjs" for suite in ci.BROWSER_SUITES}:
                self.assertEqual(kwargs["env"]["PYTHON"], sys.executable)
            executed.append(command.copy())
            if fail_command is not None and fail_command(command):
                raise subprocess.CalledProcessError(1, command)

        with patch.object(check, "ROOT", self.root), \
                patch.object(check, "check_documents", return_value=[]), \
                patch.object(documents, "check_all", return_value=[]), \
                patch.object(check.shutil, "which", return_value="/fixture/node"), \
                patch.object(check, "run", side_effect=record), redirect_stdout(output):
            result = check.main(arguments)
        return result, executed, output.getvalue()

    def test_each_profile_runs_its_scope_and_reports_only_what_ran(self):
        # Which lanes each profile runs; the exact commands are the checker's and the manifest's own.
        structural = {"fast", "main"}
        components = set(ci.COMPONENT_TESTS)
        for arguments, profile in ((["--fast"], "fast"), ([], "full"),
                *((["--profile", name], name) for name in ("full", "editorial", "main", *components))):
            with self.subTest(arguments=arguments):
                result, executed, output = self.checker_commands(arguments)
                self.assertEqual(result, 0)
                ran = lambda text: any(text in " ".join(command) for command in executed)  # noqa: E731
                tests = [command for command in executed if "pytest" in command]
                if profile in structural | {"editorial"}:
                    self.assertEqual(tests, [])
                else:
                    targets = ["tests"] if profile == "full" else list(ci.COMPONENT_TESTS[profile])
                    self.assertEqual(len(tests), 1)
                    self.assertEqual(tests[0][-len(targets):], targets)
                self.assertEqual(ran("tests/test_viewer.cjs"), profile in {"full", "viewer"})
                for common in ("ruff check", "lint-imports", "tools.evidence verify --index-only",
                               "git diff --check", "git diff --cached --check"):
                    self.assertTrue(ran(common), common)
                self.assertEqual(sum("--experimental-vm-modules" in command for command in executed), 1)
                self.assertIn("record indexes: passed", output)
                self.assertEqual("Portable checks passed." in output, profile == "full")
                if profile in {"editorial", *components}:
                    self.assertIn("Full regression" if profile != "editorial" else "full regression", output)
                if profile == "main":
                    self.assertIn("Tests, viewer tests", output)
                self.assertIn("real gameplay", output)

    def test_a_lane_runs_only_its_part_of_the_profile_and_never_reports_the_whole_profile(self):
        structure = ("ruff check", "lint-imports", "tools.evidence verify --index-only",
                     "git diff --cached --check")
        adapter = [sys.executable, "-m", "pytest", "-q", *ci.ADAPTER_TESTS]
        for profile in ("full", "editorial", "main", *ci.COMPONENT_TESTS):
            for lane in ci.LANES:
                with self.subTest(profile=profile, lane=lane):
                    result, executed, output = self.checker_commands(["--profile", profile, "--lane", lane])
                    self.assertEqual(result, 0)
                    self.assertNotIn("checks passed", output)
                    self.assertNotIn("tests passed", output)
                    if lane not in ci.PROFILE_LANES[profile]:
                        self.assertEqual(executed, [])
                        self.assertIn(f"Lane {lane} has nothing to do in the {profile} profile; nothing was run.",
                                      output)
                        continue
                    self.assertIn(f"Lane {lane} of the {profile} profile passed", output)
                    self.assertIn("Only this lane's part of the profile ran here", output)
                    ran = lambda text: any(text in " ".join(command) for command in executed)  # noqa: E731
                    for common in structure:
                        self.assertEqual(ran(common), lane == "structure-and-python", common)
                    tests = [command for command in executed if "pytest" in command]
                    if lane == "adapter":
                        self.assertEqual(executed, [adapter])
                    elif lane == "browser":
                        expected_browser = [["/fixture/node", f"tests/{suite}.cjs"] for suite in ci.BROWSER_SUITES]
                        if profile == "full":
                            expected_browser.append(
                                [sys.executable, "-m", "pytest", "-q", "tests/test_live_path_dress_rehearsal.py"]
                            )
                        self.assertCountEqual(executed, expected_browser)
                    elif profile in ("editorial", "main"):
                        self.assertEqual(tests, [])
                    else:
                        targets = ["tests"] if profile == "full" else list(ci.COMPONENT_TESTS[profile])
                        self.assertEqual(len(tests), 1)
                        self.assertEqual(tests[0][-len(targets):], targets)
                        self.assertIn("--max-worker-restart=0", tests[0])
                        ignored = [f"--ignore={path}" for path in ci.ADAPTER_TESTS]
                        self.assertEqual([part for part in tests[0] if part.startswith("--ignore")],
                                         ignored if profile == "full" else [])
                        self.assertFalse(ran(".cjs"))
        _, executed, output = self.checker_commands(["--lane", "browser", "--suite", "test_investigation"])
        self.assertEqual(executed, [["/fixture/node", "tests/test_investigation.cjs"]])
        self.assertIn("browser suite test_investigation.", output)
        # Without a lane the full profile keeps the adapter suite in its one pytest command.
        _, executed, _ = self.checker_commands([])
        self.assertFalse(any(part.startswith("--ignore") for command in executed for part in command))

    def test_full_evidence_and_cold_import_lint_are_explicit_local_options(self):
        with patch.dict(os.environ, {"CI": ""}):
            _, routine, _ = self.checker_commands(["--fast"])
            _, explicit, _ = self.checker_commands(["--fast", "--verify-evidence-full", "--no-cache"])
        with patch.dict(os.environ, {"CI": "true"}):
            _, hosted, _ = self.checker_commands(["--fast"])
        self.assertIn([sys.executable, "-m", "tools.evidence", "verify", "--full"], explicit)
        self.assertTrue(any("--cache-dir" in command for command in routine))
        self.assertTrue(any("--no-cache" in command for command in explicit))
        self.assertTrue(any("--no-cache" in command for command in hosted))

    def test_the_scale_option_enables_the_soak_in_the_python_lane(self):
        with patch.object(check, "_structural"), patch.object(check, "run") as run:
            with redirect_stdout(io.StringIO()) as output:
                check.main(["--lane", "structure-and-python", "--scale"])
            command = run.call_args.args[0]
            self.assertIn("loadfile", command)
            self.assertEqual(run.call_args.kwargs["env"], {"ENACTIVE_RUN_SCALE": "1"})
            self.assertIn("including the 72-hour soak", output.getvalue())

    def test_a_failing_lane_command_propagates_without_a_passed_line(self):
        for lane in ci.LANES:
            _, expected, _ = self.checker_commands(["--lane", lane])
            with self.subTest(lane=lane):
                output = io.StringIO()
                with self.assertRaises(subprocess.CalledProcessError):
                    self.checker_commands(["--lane", lane], lambda actual: actual == expected[-1], output=output)
                self.assertNotIn("profile passed", output.getvalue())

    def test_a_profile_without_a_lane_table_row_is_refused_instead_of_having_nothing_to_do(self):
        with patch.dict(check.COMPONENT_TESTS, {"other": ("tests/test_cli.py",)}):
            for lane in ci.LANES:
                with self.subTest(lane=lane), patch.object(check, "run") as commands, \
                        redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, "no row in the lane table"):
                    check.main(["--profile", "other", "--lane", lane])
                commands.assert_not_called()

    def test_profiles_reject_fast_combination_and_unknown_names_before_execution(self):
        for arguments in (["--fast", "--profile", "full"], ["--profile", "unknown"],
                          ["--fast", "--lane", "adapter"], ["--lane", "unknown"], ["--lane", "pytest"],
                          ["--suite", "test_viewer"], ["--lane", "adapter", "--suite", "test_viewer"],
                          ["--lane", "browser", "--suite", "unknown"]):
            with self.subTest(arguments=arguments), patch.object(check, "run") as commands, \
                    redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()), \
                    self.assertRaises(SystemExit) as error:
                check.main(arguments)
            self.assertEqual(error.exception.code, 2)
            commands.assert_not_called()

    def test_selected_command_failures_propagate_without_success_report(self):
        for profile in ("full", "editorial", "main", "viewer"):
            _, expected, _ = self.checker_commands(["--profile", profile])
            for command in expected:
                with self.subTest(profile=profile, command=command):
                    output = io.StringIO()
                    with self.assertRaises(subprocess.CalledProcessError) as error:
                        self.checker_commands(["--profile", profile],
                                              lambda actual: actual == command, output=output)
                    self.assertEqual(error.exception.cmd, command)
                    self.assertNotIn("checks passed", output.getvalue())
                    self.assertNotIn("tests passed", output.getvalue())

    def test_command_elapsed_is_logged_even_when_subprocess_fails(self):
        output = io.StringIO()
        failure = subprocess.CalledProcessError(2, ["fixture"])
        with patch.object(check.subprocess, "run", side_effect=failure) as process, \
                patch.object(check.time, "perf_counter", side_effect=[10.0, 12.5]), \
                redirect_stdout(output), self.assertRaises(subprocess.CalledProcessError) as error:
            check.run(["fixture"], input=b"source")
        self.assertIs(error.exception, failure)
        process.assert_called_once_with(["fixture"], cwd=check.ROOT, check=True, input=b"source")
        self.assertIn("Command elapsed: 2.50s", output.getvalue())

    def test_failed_command_output_is_kept_and_its_log_path_reported(self):
        output, success = io.StringIO(), io.StringIO()
        script = "import sys; print('first line'); print('assertion detail', file=sys.stderr); sys.exit(3)"
        with patch.object(check, "ROOT", self.root), patch.object(check, "_log_directory", None):
            with redirect_stdout(output), self.assertRaises(subprocess.CalledProcessError) as error:
                check.run([sys.executable, "-c", script])
            with redirect_stdout(success):
                check.run([sys.executable, "-c", "print('ok')"])
        self.assertEqual(error.exception.returncode, 3)
        logs = sorted((self.root / check.CHECK_LOGS).rglob("*.log"))
        self.assertEqual([path.name[:3] for path in logs], ["01-", "02-"])  # one log per command, one run directory
        self.assertEqual(len({path.parent for path in logs}), 1)
        self.assertEqual(logs[0].read_text().splitlines(), ["first line", "assertion detail"])
        self.assertIn("first line", output.getvalue())  # still streamed live
        self.assertIn(f"Full output of the failed command: {logs[0].relative_to(self.root)}", output.getvalue())
        self.assertNotIn("Full output", success.getvalue())

    def test_quiet_success_is_one_line_with_what_ran_what_did_not_and_the_time(self):
        for arguments, passed in ((["--fast"], "Fast checkpoint checks passed. Behavioral tests, viewer tests,"),
                                  (["--lane", "adapter"], "Lane adapter of the full profile passed:")):
            with self.subTest(arguments=arguments):
                result, executed, output = self.checker_commands([*arguments, "--quiet"])
                self.assertEqual(result, 0)
                self.assertTrue(executed)
                self.assertEqual(output.count("\n"), 1, output)
                self.assertTrue(output.startswith(passed), output)
                self.assertRegex(output, r"real gameplay were not run\. Checker elapsed: \d+\.\d\ds\n$")
                self.assertFalse(check._quiet)  # quiet lasts one run, not the process

    def test_quiet_prints_only_a_failing_command_and_its_whole_output(self):
        passing, failing = io.StringIO(), io.StringIO()
        script = "import sys; print('first line'); print('assertion detail', file=sys.stderr); sys.exit(3)"
        command = [sys.executable, "-c", script]
        with patch.object(check, "ROOT", self.root), patch.object(check, "_log_directory", None), \
                patch.object(check, "_quiet", True):
            with redirect_stdout(passing):
                check.run([sys.executable, "-c", "print('ok')"])
            with redirect_stdout(failing), self.assertRaises(subprocess.CalledProcessError):
                check.run(command)
        self.assertEqual(passing.getvalue(), "")
        self.assertEqual(failing.getvalue(), "+ " + " ".join(command) + "\nfirst line\nassertion detail\n")
        logs = sorted((self.root / check.CHECK_LOGS).rglob("*.log"))
        self.assertEqual([log.read_text() for log in logs], ["ok\n", "first line\nassertion detail\n"])
        # The whole checker adds nothing to that on a failure: no closing line, no elapsed time.
        output = io.StringIO()
        with self.assertRaises(subprocess.CalledProcessError):
            self.checker_commands(["--fast", "--quiet"], lambda actual: "ruff" in actual, output=output)
        self.assertEqual(output.getvalue(), "")
        self.assertFalse(check._quiet)

    def test_a_broken_terminal_fails_the_check_instead_of_hanging_it(self):
        class Broken(io.StringIO):  # like `check.py | head` once head exits: the runner's own lines get through first
            def write(self, text):
                if text.startswith(("+ ", "Command elapsed")) or text == "\n":
                    return super().write(text)
                raise BrokenPipeError(32, "Broken pipe")

        # About 1 MB, far more than a pipe buffer, so a reader that stopped draining would block the command.
        script = "import sys\nfor i in range(20000): print('x' * 50, i)"
        outcome = {}

        def attempt():
            with patch.object(check, "ROOT", self.root), patch.object(check, "_log_directory", None), \
                    redirect_stdout(Broken()):
                try:
                    check.run([sys.executable, "-c", script])
                except OSError as error:
                    outcome["error"] = error

        worker = threading.Thread(target=attempt, daemon=True)
        worker.start()
        worker.join(60)
        self.assertFalse(worker.is_alive(), "the checker hung after its terminal broke")
        self.assertIn("could not write command output to the terminal", str(outcome.get("error")))
        log = next((self.root / check.CHECK_LOGS).rglob("*.log")).read_text().splitlines()
        self.assertEqual(len(log), 20000)  # the log kept everything
        self.assertTrue(log[-1].endswith(" 19999"))

    def test_a_descendant_holding_the_output_pipe_cannot_hang_the_checker(self):
        # The command exits at once, but a grandchild keeps the inherited pipe open for much longer.
        # The cut-off note is asserted, not the parent's line, which a loaded machine may schedule late.
        script = ("import subprocess, sys; subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(4)']);"
                  " print('parent done')")
        output = io.StringIO()
        with patch.object(check, "ROOT", self.root), patch.object(check, "_log_directory", None), \
                patch.object(check, "DRAIN_SECONDS", 1), redirect_stdout(output):
            started = time.monotonic()
            check.run([sys.executable, "-c", script])
            elapsed = time.monotonic() - started
        self.assertLess(elapsed, 3.5)  # returned before the grandchild released the pipe
        self.assertIn("Output pipe still held by a descendant", output.getvalue())
        log = next((self.root / check.CHECK_LOGS).rglob("*.log")).read_text()
        self.assertIn("still held by a descendant", log)

    def test_lanes_run_at_once_print_whole_outputs_and_fail_after_every_lane_ends(self):
        # Lane a can only pass its wait while lane b's first command runs: no clock is involved.
        flag = self.root / "b-started"
        wait = [sys.executable, "-c", f"import pathlib, sys, time; print('alpha start'); f = pathlib.Path({str(flag)!r})\n"
                                      "for _ in range(600):\n    if f.exists(): break\n    time.sleep(.05)\n"
                                      "else: sys.exit(9)\nprint('alpha end'); sys.exit(4)"]
        mark = [sys.executable, "-c", f"import pathlib, time; print('beta start'); pathlib.Path({str(flag)!r}).touch(); "
                                      "time.sleep(.3); print('beta end')"]
        after = [sys.executable, "-c", "print('gamma start'); print('gamma end')"]
        output = io.StringIO()
        with patch.object(check, "ROOT", self.root), patch.object(check, "_log_directory", None), \
                redirect_stdout(output):
            with self.assertRaises(subprocess.CalledProcessError) as error:
                check.run_lanes({"a": [wait], "b": [mark, after]})
        self.assertEqual(error.exception.returncode, 4)  # 9 would mean the lanes did not overlap
        text = output.getvalue()
        for name in ("alpha", "beta", "gamma"):  # every lane finished, failing lane included
            self.assertIn(f"{name} start\n{name} end\n", text)  # whole, not interleaved
        header = text.index("[a] + ")
        self.assertLess(header, text.index("[a] Full output of the failed command"))  # notes follow the log

    def test_an_interrupted_lane_run_kills_its_commands_and_starts_no_more(self):
        flag = self.root / "started"
        slow = [sys.executable, "-c", f"import pathlib, time; pathlib.Path({str(flag)!r}).touch(); time.sleep(30)"]
        never = [sys.executable, "-c", f"import pathlib; pathlib.Path({str(self.root / 'next')!r}).touch()"]
        real_join, calls = threading.Thread.join, []

        def interrupted_join(thread, timeout=None):
            if not calls:  # the first wait for the lanes is interrupted, once the command is running
                calls.append(thread)
                while not flag.exists():
                    time.sleep(.02)
                raise KeyboardInterrupt
            return real_join(thread, timeout)

        started = time.perf_counter()
        with patch.object(check, "ROOT", self.root), patch.object(check, "_log_directory", None), \
                patch.object(threading.Thread, "join", interrupted_join), redirect_stdout(io.StringIO()), \
                self.assertRaises(KeyboardInterrupt):
            check.run_lanes({"a": [slow, never]})
        self.assertLess(time.perf_counter() - started, 20)  # the 30 s command was killed
        self.assertFalse((self.root / "next").exists())
        self.assertEqual(check._lane_processes, set())

    def test_all_profiles_reject_broken_document_links_before_reporting_success(self):
        for arguments in (["--fast"], [], ["--profile", "editorial"], ["--profile", "main"],
                          ["--profile", "viewer"]):
            output = io.StringIO()
            with self.subTest(arguments=arguments), patch.object(check, "ROOT", self.root), \
                    patch.object(check, "check_documents", return_value=["Broken local link"]), \
                    patch.object(check.shutil, "which", return_value="/fixture/node"), \
                    patch.object(check, "run") as commands, redirect_stdout(output), \
                    self.assertRaisesRegex(ValueError, "Broken local link"):
                check.main(arguments)
            self.assertFalse(any("tools.documents" in call.args[0] for call in commands.call_args_list))
            self.assertNotIn("checks passed", output.getvalue())


class CommitHookTests(unittest.TestCase):
    """The commit hook finds the project environment from a git worktree, which holds no `.venv` of its own."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.main = Path(temporary.name).resolve() / "main"
        self.worktree = self.main.parent / "worktree"
        self.main.mkdir()
        for arguments in (("init", "-q", "-b", "main"), ("commit", "-q", "--allow-empty", "-m", "base"),
                          ("worktree", "add", "-q", str(self.worktree))):
            subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *arguments], cwd=self.main,
                capture_output=True, check=True, text=True)

    def environment(self, checkout):
        """A stand-in interpreter that reports the directory it lives in, where it ran and its arguments."""
        python = checkout / ".venv/bin/python"
        python.parent.mkdir(parents=True)
        python.write_text('#!/bin/sh\necho "$(cd "$(dirname "$0")" && pwd -P)|$(pwd -P)|$*"\n')
        python.chmod(0o755)

    def hook(self, checkout):
        return subprocess.run(["sh", str(ROOT / ".githooks/pre-commit")], cwd=checkout,
                              capture_output=True, text=True, timeout=30)

    def test_the_hook_uses_the_checkouts_environment_else_the_main_checkouts_else_names_setup(self):
        (self.worktree / "below").mkdir()
        missing = self.hook(self.worktree)
        self.assertEqual((missing.returncode, missing.stdout), (1, ""))
        self.assertEqual(missing.stderr.count("\n"), 1, missing.stderr)
        self.assertIn("python3 tools/setup.py --venv", missing.stderr)
        fast = "tools/check.py --fast --quiet"
        self.environment(self.main)
        for checkout in (self.worktree, self.worktree / "below"):  # the check runs at the worktree's top level
            shared = self.hook(checkout)
            self.assertEqual((shared.returncode, shared.stdout, shared.stderr),
                             (0, f"{self.main}/.venv/bin|{self.worktree}|{fast}\n", ""))
        self.environment(self.worktree)
        own = self.hook(self.worktree)
        self.assertEqual((own.returncode, own.stdout, own.stderr),
                         (0, f"{self.worktree}/.venv/bin|{self.worktree}|{fast}\n", ""))


class LanePartitionTests(unittest.TestCase):
    """Splitting the full profile over hosted lanes must not drop or repeat a test (R-REGRESSION)."""

    def collected(self, lane=None):
        # The checker's own command, so its targets and exclusions are what is measured. Collection does
        # not start the xdist workers the command asks for.
        result = subprocess.run([*check.pytest_command("full", lane), "--collect-only"], cwd=ROOT,
                                capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout[-2000:] + result.stderr[-2000:])
        lines = result.stdout.splitlines()
        return sorted(lines[:lines.index("")])  # test IDs end at the first blank line

    def test_the_python_and_adapter_lanes_collect_exactly_the_full_profiles_tests(self):
        whole, python, adapter = self.collected(), self.collected("structure-and-python"), self.collected("adapter")
        self.assertTrue(adapter)
        self.assertTrue(all("::" in test for test in whole))
        self.assertEqual(len(set(whole)), len(whole))
        self.assertEqual(sorted(python + adapter), whole)


if __name__ == "__main__":
    unittest.main()
