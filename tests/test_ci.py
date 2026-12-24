"""Profile selection over real temporary Git history."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import yaml

from tools import ci


class ProfileTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.git("init", "-q", "-b", "main")
        (self.root / "tools/player_host/node_modules").mkdir(parents=True)
        self.write("README.md", "Base\n")
        self.write("harness/example.py", "value=1\n")
        self.parent = self.commit("base")
        self.write("harness/example.py", "value=2\n")
        self.candidate = self.commit("feature")
        self.main = self.squash()
        self.repository = ci.Repository(self.root)
        self.event = dict(ref="refs/heads/main", before=self.parent, after=self.main)

    def git(self, *arguments, input=None):
        return subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *arguments], cwd=self.root,
            input=input, capture_output=True, check=True, text=True).stdout.strip()

    def write(self, name, value):
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(value)

    def commit(self, message):
        self.git("add", "--all")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def squash(self):
        tree = self.git("rev-parse", "HEAD^{tree}")
        merged = self.git("commit-tree", tree, "-p", self.parent, "-m", "ordinary squash")
        self.git("update-ref", "HEAD", merged)
        return merged

    def pr(self, base=None, head=None, target="main"):
        return dict(pull_request=dict(base=dict(ref=target, sha=base or self.parent),
                                      head=dict(sha=head or self.candidate)))

    def test_editorial_complete_pr_comparison(self):
        before = self.main
        self.write("docs/research-ci.md", "Evidence\n")
        after = self.commit("editorial")
        self.assertEqual(ci.choose(self.repository, "pull_request", self.pr(base=before, head=after), after).profile,
                         "editorial")

    def test_earlier_source_commit_cannot_hide_behind_last_editorial_commit(self):
        self.write("docs/research-ci.md", "Later editorial\n")
        after = self.commit("last editorial")
        plan = ci.choose(self.repository, "pull_request", self.pr(head=after), after)
        self.assertEqual(plan.profile, "full")

    def test_player_guide_only_change_runs_behavioral_checks(self):
        self.write("docs/player-guide.md", "Updated player instructions\n")
        after = self.commit("player prompt")
        self.assertEqual(ci.choose(self.repository, "pull_request", self.pr(head=after), after).profile, "full")

    def test_rename_delete_and_file_modes_preserve_both_sides(self):
        before = self.main
        (self.root / "docs").mkdir()
        self.git("mv", "harness/example.py", "docs/research-hidden.md")
        after = self.commit("rename source")
        changed = self.repository.changes(before, after)
        self.assertEqual({value.path for value in changed}, {"harness/example.py", "docs/research-hidden.md"})
        self.assertEqual(ci.choose(self.repository, "pull_request", self.pr(base=before, head=after), after).profile, "full")
        self.git("reset", "--hard", before)
        (self.root / "README.md").unlink()
        (self.root / "README.md").symlink_to("harness/example.py")
        linked = self.commit("symlink")
        self.assertFalse(self.repository.changes(before, linked)[0].regular)
        self.assertEqual(ci.choose(self.repository, "pull_request", self.pr(base=before, head=linked), linked).profile, "full")

    def test_unsupported_events_and_checkout_mismatch(self):
        for name, event in (("workflow_dispatch", {}), ("pull_request", self.pr(target="other")),
                            ("pull_request", {}), ("push", {**self.event, "ref": "refs/heads/other"}),
                            ("push", {**self.event, "after": self.parent})):
            with self.subTest(name=name, event=event):
                self.assertEqual(ci.choose(self.repository, name, event, self.main).profile, "full")
        with self.assertRaisesRegex(RuntimeError, "another candidate"):
            ci.choose(self.repository, "push", self.event, self.parent)

    def test_document_scope_matches_checked_markdown_and_regular_assets(self):
        for name in ("README.md", "AGENTS.md", "docs/protocol.md",
                     "docs/setup.md", "docs/runbook.md", "docs/engineering.md", "docs/project-management.md",
                     "docs/research-ci.md", "docs/acceptance/report.json", "docs/assets/example.png"):
            with self.subTest(name=name): self.assertTrue(ci.editorial(name))
        for name in (".github/pull_request_template.md", "elsewhere.md", "docs/diagrams/player.svg",
                     "docs/acceptance/run.py", "docs/assets/script.js",
                     "docs/player-guide.md", "docs/operations/model-routing.md",
                     ".github/workflows/check.yml"):
            with self.subTest(name=name): self.assertFalse(ci.editorial(name))

    def test_component_complete_comparisons_run_selected_scope_on_a_pr(self):
        for path in ("web/app/app.css", "web/app/main.js", "harness/viewer/views.py", "harness/spectator_assets.py"):
            self.git("reset", "--hard", self.main)
            self.write(path, "Changed")
            self.write("docs/architecture.md", "Current explanation")
            self.write("data/evaluation/coding-agent-attempts.jsonl", "Attempt record")
            after = self.commit("contained")
            with self.subTest(path=path):
                self.assertEqual(ci.choose(self.repository, "pull_request", self.pr(base=self.main, head=after),
                                           after).profile, "viewer")

    def test_records_comparison_keeps_only_explicit_records_and_editorial_paths(self):
        workflow = yaml.load((ci.ROOT / ci.WORKFLOW).read_text(), Loader=yaml.BaseLoader)
        host_role_dirs = tuple(workflow["env"]["RECORDS_HOST_ROLE_DIRS"].split())
        self.assertEqual(set(host_role_dirs), {".claude/agents", ".codex/agents"})
        records = (
            "data/evaluation/coding-agent-attempts.jsonl", "data/evaluation/runs.jsonl",
            "data/evaluation/run-metrics.jsonl", "docs/operations/model-routing.md",
            "data/evidence/index.json", "data/evidence/a-study.sha256",
            ".agents/roles/worker.md", ".claude/agents/worker.md", ".codex/agents/worker.md",
        )
        for path in (*records, "docs/architecture.md"):
            self.write(path, "Changed")
        after = self.commit("records and explanation")
        self.assertEqual(ci.choose(self.repository, "pull_request", self.pr(base=self.main, head=after),
                                   after, host_role_dirs=host_role_dirs).profile, "records")
        for path in records:
            with self.subTest(path=path):
                self.assertEqual(ci.component([ci.Change(path, "100644", "100644")],
                                              host_role_dirs=host_role_dirs), "records")
                self.assertIsNone(ci.component([ci.Change(path, "100644", "120000")],
                                               host_role_dirs=host_role_dirs))
        for path in (".agents/delegates.json", ".claude/settings.json", ".claude/settings.local.json",
                     ".agents/roles/worker.py", ".codex/agents/worker.toml", ".unknown/agents/worker.md",
                     "data/evidence/other.txt",
                     "data/evidence/nested/a.sha256", "harness/computer/runtime.py", "tools/check.py"):
            self.write(path, "Executable or unknown")
            self.git("add", "-f", path)  # Even a usually ignored settings file is full if it enters a PR.
            mixed = self.commit("mixed scope")
            with self.subTest(path=path):
                self.assertEqual(ci.choose(self.repository, "pull_request", self.pr(base=after, head=mixed),
                                           mixed, host_role_dirs=host_role_dirs).profile, "full")
                self.assertEqual(ci.choose(self.repository, "pull_request", self.pr(base=self.main, head=mixed),
                                           mixed, host_role_dirs=host_role_dirs).profile, "full")
            self.git("reset", "--hard", after)

    def test_storage_projection_and_runner_changes_request_the_scale_tests(self):
        for path in ("harness/computer/store.py", "harness/trace/snapshot.py", "harness/curator/runner.py",
                     "harness/computer/runtime.py"):
            self.git("reset", "--hard", self.main)
            self.write(path, "Changed")
            after = self.commit("implementation change")
            with self.subTest(path=path):
                plan = ci.choose(self.repository, "pull_request", self.pr(base=self.main, head=after), after)
                self.assertEqual(plan.profile, "full")
                self.assertEqual(plan.scale, path != "harness/computer/runtime.py")

    def test_component_cannot_hide_crosscutting_files_renames_or_nonregular_objects(self):
        def change(path, after="100644"):
            return ci.Change(path, "100644", after)
        for paths in (("harness/movement.py", "web/app/main.js"),
                      ("web/app/main.js", "harness/server.py"),
                      ("harness/movement.py", "tests/test_controller.py"),
                      ("harness/movement.py", "schemas/gameplay.schema.json"),
                      ("web/app/app.css", "tools/check.py"), ("web/app/app.css", "unknown"),
                      ("harness/viewer/views.py", "data/evaluation/runs.jsonl"),
                      ("harness/viewer/views.py", ".agents/roles/worker.md"),
                      ("web/app/main.js", ".agents/delegates.json"), ("web/app/main.js", ".claude/settings.json")):
            with self.subTest(paths=paths): self.assertIsNone(ci.component([change(p) for p in paths]))
        self.assertIsNone(ci.component([change("web/app/main.js", "120000")]))
        self.assertIsNone(ci.component([]))
        before = self.main
        self.write("web/app/main.js", "Source")
        base = self.commit("viewer source")
        (self.root / "docs").mkdir(exist_ok=True)
        self.git("mv", "web/app/main.js", "docs/renamed.md")
        head = self.commit("rename")
        # Both sides participate: deleting the viewer source is still viewer scope.
        self.assertEqual(ci.choose(self.repository, "pull_request", self.pr(base=base, head=head), head).profile, "viewer")
        self.git("reset", "--hard", before)
        self.git("mv", "harness/example.py", "web/app/main.js")
        head = self.commit("cross boundary rename")
        self.assertEqual(ci.choose(self.repository, "pull_request", self.pr(base=before, head=head), head).profile, "full")

    def test_dependency_and_workflow_changes_require_a_hosted_install_even_with_local_evidence(self):
        self.git("update-ref", "refs/remotes/origin/main", self.main)
        for path in (ci.WORKFLOW, "requirements-dev.lock", "tools/player_host/package-lock.json"):
            with self.subTest(path=path):
                self.git("reset", "--hard", self.main)
                self.write(path, "new input")
                self.write("harness/computer/store.py", "scale")
                head = self.commit("hosted install")
                event = self.pr(self.main, head)
                plan = ci.choose(self.repository, "pull_request", event, head)
                self.assertEqual((plan.profile, plan.scale, plan.hosted_only), ("full", True, True))
                self.assertFalse(ci.reusable(self.repository, event, plan))
                with self.assertRaisesRegex(ValueError, "hosted controller"):
                    ci.publish_local(self.repository)

    def test_viewer_status_requires_the_host_packages_used_by_the_scale_fixture(self):
        self.git("update-ref", "refs/remotes/origin/main", self.main)
        self.write("web/app/example.js", "source")
        self.commit("viewer")
        (self.root / "tools/player_host/node_modules").rmdir()
        with self.assertRaisesRegex(ValueError, "player-host packages"):
            ci.publish_local(self.repository)

    def test_publish_runs_the_complete_clean_profile_and_binds_the_status(self):
        self.git("update-ref", "refs/remotes/origin/main", self.main)
        self.write("harness/computer/store.py", "store")
        head = self.commit("scale")
        expected = f"description={self.main} {self.git('rev-parse', 'HEAD^{tree}')} full scale=1"
        commands = []
        original = self.repository.command

        def record(args):
            if args[0] == "gh":
                commands.append(args)
                return b""
            return original(args)

        original_run = subprocess.run

        def run(command, **kwargs):
            if command[0] == "git":
                return original_run(command, **kwargs)
            commands.append(command)

        with patch.object(self.repository, "command", side_effect=record), patch.object(subprocess, "run", run):
            ci.publish_local(self.repository)
            self.assertEqual(len(commands), 2)
            self.assertEqual(commands[0][1:], ["tools/check.py", "--profile", "full", "--no-cache", "--scale"])
            self.assertIn(f"repos/{ci.REPO}/statuses/{head}", commands[1])
            self.assertIn(expected, commands[1])
            self.write("untracked", "not in candidate")
            with self.assertRaisesRegex(ValueError, "clean commit"):
                ci.publish_local(self.repository)
            self.assertEqual(len(commands), 2)

    def test_failure_and_mutation_never_post_a_success(self):
        self.git("update-ref", "refs/remotes/origin/main", self.parent)
        original_run = subprocess.run
        for change in (False, True):
            def run(command, **kwargs):
                if command[0] == "git":
                    return original_run(command, **kwargs)
                self.assertEqual(command[1], "tools/check.py")
                if change:
                    self.write("README.md", "changed")
                else:
                    raise subprocess.CalledProcessError(1, command)
            with patch.object(subprocess, "run", run), self.assertRaises(
                    ValueError if change else subprocess.CalledProcessError):
                ci.publish_local(self.repository)

    def test_only_current_owner_result_for_the_exact_merge_tree_and_scope_is_reused(self):
        event = self.pr()
        event["repository"] = dict(full_name=ci.REPO, id=10, owner=dict(id=11))
        event["pull_request"]["head"]["repo"] = {"id": 10}
        plan = ci.Plan("full", "source")
        tree = self.git("rev-parse", "HEAD^{tree}")
        good = dict(context=ci.LOCAL_CONTEXT, creator=dict(id=11), state="success",
                    description=ci.description(self.parent, tree, plan))
        original = self.repository.command
        statuses = [good]

        def read(args):
            if args[0] == "gh":
                self.assertIn(f"repos/{ci.REPO}/commits/{self.candidate}/statuses", args)
                return json.dumps(statuses).encode()
            return original(args)

        with patch.object(self.repository, "command", side_effect=read):
            self.assertTrue(ci.reusable(self.repository, event, plan))
            self.assertFalse(ci.reusable(self.repository, event, ci.Plan("full", "scale", True)))
            self.assertFalse(ci.reusable(self.repository, event, ci.Plan("records", "other")))
            for mismatch in (dict(creator={"id": 12}), dict(state="failure"), dict(state="pending"),
                             dict(description=ci.description(self.main, tree, plan)),
                             dict(description=ci.description(self.parent, "0"*40, plan))):
                statuses = [good | mismatch, good]
                self.assertFalse(ci.reusable(self.repository, event, plan))
            statuses = []
            self.assertFalse(ci.reusable(self.repository, event, plan))
            statuses = [good]
            event["pull_request"]["head"]["repo"]["id"] = 99
            self.assertFalse(ci.reusable(self.repository, event, plan))
            event["pull_request"]["head"]["repo"]["id"] = 10
            self.git("reset", "--hard", self.parent)
            self.assertFalse(ci.reusable(self.repository, event, plan))

    def test_deleted_editorial_file_and_odd_filename_use_native_complete_diff(self):
        before = self.main
        (self.root / "README.md").unlink()
        self.write("docs/research-line\nbreak.md", "Research\n")
        after = self.commit("editorial deletion and newline")
        event = self.pr(base=before, head=after)
        self.assertEqual(ci.choose(self.repository, "pull_request", event, after).profile, "editorial")
        self.assertEqual({change.path for change in self.repository.changes(before, after)},
                         {"README.md", "docs/research-line\nbreak.md"})


def _pull_request_body(body):
    return dict(pull_request=dict(body=body))


class ModelsLineTests(unittest.TestCase):
    def test_inline_models_line_passes(self):
        for body in ("Models: lead A at high; worker B at medium", "- **Models:** lead A",
                     "**Models**: lead A at high", "model: human",
                     "## Models\n\nModels: x\n\n## Review"):
            with self.subTest(body=body):
                self.assertIsNone(ci.check_pr_models_line(_pull_request_body(body)))

    def test_multiline_models_section_passes(self):
        for body in ("## Models\n\nModels:\n- lead A at high\n- worker B at medium\n\n## Review\n",
                     "Models:\n1. lead A at high\n"):
            with self.subTest(body=body):
                self.assertIsNone(ci.check_pr_models_line(_pull_request_body(body)))

    def test_missing_models_line_fails(self):
        for event in (_pull_request_body("## Problem\n\nNothing here"), _pull_request_body(None),
                      _pull_request_body(""), dict(pull_request=None), {}):
            with self.subTest(event=event):
                self.assertIn("`Models:`", ci.check_pr_models_line(event))

    def test_empty_template_placeholder_and_fenced_examples_fail(self):
        template = Path(ci.ROOT / ".github" / "pull_request_template.md").read_text()
        self.assertIn("`Models:`", ci.check_pr_models_line(_pull_request_body(template)))
        for body in (
            "## Models\n\nModels:\n\n<!-- State the lead's agent -->\n\n## Review\n",
            "Models:",
            "Models: <!-- later -->",
            "Models:\n\nTests pass locally.\n",
            "Models:\n-\n",
            "```text\nModels: example only\n```\n",
        ):
            with self.subTest(body=body):
                self.assertIn("`Models:`", ci.check_pr_models_line(_pull_request_body(body)))

    def test_commented_models_line_does_not_count(self):
        self.assertIsNotNone(ci.check_pr_models_line(_pull_request_body("<!--\nModels: hidden\n-->")))

    def test_controller_checks_models_before_reuse_and_reports_selection(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            environment = dict(GITHUB_EVENT_PATH=str(directory / "event"), GITHUB_EVENT_NAME="pull_request",
                               GITHUB_SHA="0"*40, GITHUB_OUTPUT=str(directory / "output"), RECORDS_HOST_ROLE_DIRS="")
            with patch.dict(os.environ, environment), patch.object(ci, "choose", return_value=ci.Plan("full", "stub")), \
                    patch.object(ci, "reusable", return_value=True) as reused:
                (directory / "event").write_text(json.dumps(_pull_request_body("No models")))
                with self.assertRaisesRegex(SystemExit, "Models:"):
                    ci.main()
                reused.assert_not_called()
                (directory / "event").write_text(json.dumps(_pull_request_body("Models: lead A")))
                ci.main()
            self.assertEqual((directory / "output").read_text(), "profile=full\nscale=0\nreuse=true\n")


class WorkflowPolicyTests(unittest.TestCase):
    """R-WRONG-MERGE: the protected job must run even without local evidence."""

    def test_a_single_required_controller_validates_each_pr_and_falls_back_to_the_whole_profile(self):
        workflow = yaml.load((ci.ROOT / ci.WORKFLOW).read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(workflow["on"], {"pull_request":
            dict(branches=["main"], types=["opened", "synchronize", "reopened", "edited"])})
        self.assertEqual(workflow["permissions"], {"contents": "read", "statuses": "read"})
        self.assertEqual(set(workflow["jobs"]), {"controller"})
        job = workflow["jobs"]["controller"]
        self.assertIn("timeout-minutes", job)
        self.assertNotIn("if", job)
        checkout, select, *fallback = job["steps"]
        self.assertEqual(checkout["with"]["fetch-depth"], "0")
        self.assertEqual(checkout["with"]["persist-credentials"], "false")
        self.assertEqual(select["run"], "python3 tools/ci.py")
        self.assertEqual(select["id"], "validation")
        for step in (checkout, select):
            self.assertNotIn("if", step)
        for step in fallback:
            self.assertEqual(step["if"], "steps.validation.outputs.reuse != 'true'")
        for step in job["steps"]:
            self.assertNotIn("continue-on-error", step)
            if "uses" in step:
                self.assertRegex(step["uses"], r"^actions/[a-z-]+@[0-9a-f]{40}$")
        run = fallback[-1]
        self.assertEqual(run["env"], {"VALIDATION_PROFILE": "${{ steps.validation.outputs.profile }}",
                                      "ENACTIVE_RUN_SCALE": "${{ steps.validation.outputs.scale }}"})
        script = run["run"]
        subprocess.run(["bash", "-n"], input=script, text=True, check=True)
        for text in ("--require-hashes", "--ignore-scripts", "tools/player_host", "tools/curator_host",
                     "puppeteer browsers install chrome", "apparmor_parser", "--workspace tools/anchors"):
            self.assertIn(text, script)
        self.assertTrue(script.strip().endswith('.venv/bin/python tools/check.py --profile "$VALIDATION_PROFILE"'))


if __name__ == "__main__":
    unittest.main()
