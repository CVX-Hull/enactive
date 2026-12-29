"""Offline data and command tests for the on-demand GitHub audit."""
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml

from tools import github_audit as audit


ROOT = Path(__file__).resolve().parents[1]
BRIEF = """## Current state
## Problem
## Acceptance
## Owner and paths
## Stop condition
## Owner decision needed
## Depends on
**Revisit when:** after review
## Links
"""


def project_item(status=None, priority=None, horizon=None, *, number=2, owner="CVX-Hull"):
    item = {"project": {"number": number, "owner": {"login": owner}}}
    item.update({key: {"name": value} if value else None
                 for key, value in (("status", status), ("priority", priority), ("horizon", horizon))})
    return item


def connection(*nodes, total=None):
    return dict(nodes=list(nodes), totalCount=len(nodes) if total is None else total)


def snapshot(*, total=0):
    return dict(opened=[], closed=[], details={}, project_listing=dict(items=[], totalCount=total))


def add(data, number, *items, labels=(), reason=None, body=BRIEF, assigned=True, rest_status=None,
        children=None, blockers=(), blocking=(), open_blockers=None):
    issue = dict(number=number, labels=[{"name": name} for name in labels], body=body,
                 assignees=[{"login": "lead"}] if assigned else [], status={"name": rest_status} if rest_status else None)
    data["closed" if reason else "opened"].append(issue)
    if open_blockers is None:
        open_blockers = sum(blocker["state"] == "OPEN" for blocker in blockers)
    data["details"][number] = dict(
        stateReason=reason, parent=None, subIssues=children or connection(),
        blockedBy=connection(*blockers), blocking=connection(*blocking),
        projectItems=dict(connection(*items), pageInfo={"hasNextPage": False, "endCursor": None}),
        issueDependenciesSummary={"blockedBy": open_blockers},
    )


def test_canonical_ready_brief_has_all_required_headings():
    workflow = (ROOT / "docs/workflows/work-items.md").read_text()
    ready_section = workflow.split("## Ready brief and execution capacity\n", 1)[1]
    body = ready_section.split("```markdown\n", 1)[1].split("\n```", 1)[0]
    data = snapshot()
    add(data, 1, project_item("Ready", "Important"), body=body)
    assert audit.audit_snapshot(data)["findings"] == []


def test_rendered_work_form_has_all_required_headings():
    form = yaml.safe_load((ROOT / ".github/ISSUE_TEMPLATE/work.yml").read_text())
    body = "\n\n".join(f"### {field['attributes']['label']}\n\nExample response."
                       for field in form["body"] if field["type"] == "textarea")
    data = snapshot()
    add(data, 1, project_item("Ready", "Important"), body=body)
    assert audit.audit_snapshot(data)["findings"] == []


@pytest.mark.parametrize(("more_pages", "omitted"), [(True, 1), (True, 0), (False, 1)])
def test_truncated_project_items_warn_without_missing_field_findings(more_pages, omitted):
    data = snapshot()
    add(data, 1, project_item(owner="different"))
    add(data, 2, project_item())
    add(data, 3, project_item(), labels=("outcome",))
    add(data, 4, project_item(), reason="COMPLETED")
    for issue in data["details"].values():
        items = issue["projectItems"]
        items["pageInfo"] = {"hasNextPage": more_pages, "endCursor": "cursor"}
        items["totalCount"] += omitted

    report = audit.audit_snapshot(data)
    assert report["findings"] == []
    detail = "returned 1 of 2 items." if omitted else "returned 1 items and has more pages."
    assert report["warnings"] == [f"#{number}: GraphQL projectItems {detail}" for number in range(1, 5)]


def test_completed_outcome_does_not_require_done_status():
    data = snapshot()
    add(data, 1, project_item(horizon="Now"), labels=("outcome",), reason="COMPLETED")
    add(data, 2, reason="COMPLETED", children=connection({"number": 1}))
    assert audit.audit_snapshot(data)["findings"] == []


def test_orientation_uses_project_status_outcomes_and_open_dependencies():
    data = snapshot()
    add(data, 1, project_item("Ready", "Urgent"), labels=("blocked",), rest_status="Backlog")
    add(data, 2, project_item("In progress", "Important"), blockers=({"number": 30, "state": "OPEN"},))
    add(data, 3, project_item("Backlog", "Follow-up"), labels=("decision-needed",),
        blockers=({"number": 30, "state": "CLOSED"},))
    for number, horizon in enumerate(("Now", "Next", "Later"), start=4):
        add(data, number, project_item(horizon=horizon), labels=("outcome",),
            children=connection({"number": 1}))
    add(data, 7, project_item("Backlog", "Important"), labels=("risk",),
        blocking=({"number": 2, "state": "OPEN"},))
    add(data, 8, project_item("Backlog", "Important"), labels=("blocked",), open_blockers=1)
    add(data, 9, project_item("Backlog", "Important"), children=connection({"number": 2}))

    report = audit.audit_snapshot(data)
    assert report["leaf_counts"] == {"Ready": 1, "In progress": 1, "Backlog": 3}
    assert report["outcomes"] == {"Now": [4], "Next": [5], "Later": [6], "Other or missing": []}
    assert report["blocked"] == [1, 2, 8]
    assert report["attention_label_only"] == [1, 3]
    assert report["attention_dependency_only"] == [2]
    assert report["rest_status_disagreements"] == 1
    assert report["findings"] == []
    [warning] = report["warnings"]
    assert "cross-field OR limitation" in warning
    markdown = audit.format_markdown(report)
    for text in ("## Orientation summary", "Ready 1, In progress 1, Backlog 3", "Later: #6",
                 "Blocked open issues: #1, #2, #8", "Needs attention, dependency only: #2",
                 "REST issue status disagreements with Project Status: 1", "## Advisory drift findings", warning):
        assert text in markdown


def test_all_drift_findings_and_truncation_warnings():
    data = snapshot(total=101)
    data["project_listing"]["items"] = [{}] * 100
    add(data, 1, project_item("Ready", "Urgent", owner="different"))
    add(data, 2, project_item("Done"), project_item("Backlog"))
    add(data, 3, project_item("Ready", horizon="Now"), body="Status: Ready", assigned=False)
    add(data, 4, project_item("Backlog", "Urgent"), labels=("outcome",), body="(Ready / Urgent draft)")
    add(data, 5, project_item("Backlog"), reason="COMPLETED")
    add(data, 6, project_item("Done", number=7), reason="COMPLETED")
    add(data, 7, project_item("Done"), reason="COMPLETED")
    add(data, 8, project_item("Backlog"), reason="NOT_PLANNED")
    add(data, 9, reason="DUPLICATE")
    add(data, 10, project_item(), children=connection({"number": 11}, total=125))
    add(data, 11, project_item("In progress", "Urgent"), assigned=False, body=BRIEF.replace("**Revisit when:** after review", ""))
    add(data, 12, project_item("Ready", "Urgent"), body=BRIEF.replace("## Problem", "## Outcome")
        + "\n```text\nStatus: Ready\n```\n")
    add(data, 13, project_item("Backlog", "Urgent"), body="The release status: unknown.")
    add(data, 14, project_item("Backlog", "Urgent"), body="**Horizon:** Later")
    report = audit.audit_snapshot(data)
    assert report["findings"] == [
        "#1: open issue missing from Project #2.",
        "#1: leaf missing Status and Priority.",
        "#2: open issue appears 2 times in Project #2.",
        "#2: open issue marked Done.",
        "#3: leaf missing Priority.",
        "#3: leaf carries Horizon.",
        "#3: Ready leaf brief missing Current state, Problem/Outcome, Acceptance, Owner and paths, Stop condition, Owner decision needed, Depends on, Links, Revisit when.",
        "#3: Ready leaf is unassigned.",
        "#3: body may mirror Project fields.",
        "#4: outcome missing Horizon.",
        "#4: outcome carries Priority or Status.",
        "#4: body may mirror Project fields.",
        "#11: In progress leaf brief missing Revisit when.",
        "#11: In progress leaf is unassigned.",
        "#14: body may mirror Project fields.",
        "#5: closed as completed and missing Project #2 Done status.",
        "#6: closed as completed and missing Project #2 Done status.",
    ]
    assert report["warnings"] == [
        "Project #2 open listing returned 100 of 101 items.",
        "#10: GraphQL subIssues returned 1 of 125 items.",
    ]


def test_cli_default_strict_and_json(monkeypatch, capsys):
    data = snapshot()
    add(data, 42)
    seen_apis = []

    def fetch(repo, owner, project, count, *, api="auto"):
        assert (repo, owner, project, count) == ("org/repo", "owner", 7, 3)
        seen_apis.append(api)
        return data

    monkeypatch.setattr(audit, "fetch_snapshot", fetch)
    args = ["--repo", "org/repo", "--owner", "owner", "--project", "7", "--recent-closed", "3"]
    assert audit.main(args) == 0
    assert "open issue missing from Project #7" in capsys.readouterr().out
    assert audit.main([*args, "--api", "rest", "--json", "--strict"]) == 1
    assert json.loads(capsys.readouterr().out)["findings"][0] == "#42: open issue missing from Project #7."
    data["opened"].clear()
    assert audit.main([*args, "--api", "graphql", "--strict"]) == 0
    assert seen_apis == ["auto", "rest", "graphql"]


def test_fetch_paginates_open_issues_and_bounds_closed_issue_sampling(monkeypatch):
    queried = []

    def gh_json(*args):
        if args[:3] == ("api", "--paginate", "--slurp"):
            assert args[3] == "repos/org/repo/issues?state=open&per_page=100"
            return [[{"number": number} for number in range(1, 101)],
                    [{"number": 101}, {"number": 102, "pull_request": {}}]]
        if args == ("api", "repos/org/repo/issues?state=closed&sort=updated&direction=desc&per_page=100"):
            return [{"number": 103, "closed_at": "2026-12-01T00:00:00Z"},
                    {"number": 104, "closed_at": "2026-12-02T00:00:00Z"},
                    {"number": 105, "closed_at": "2026-12-03T00:00:00Z", "pull_request": {}}]
        if args[0] == "project":
            assert args == ("project", "item-list", "7", "--owner", "org", "--query",
                            "repo:org/repo is:issue is:open", "--limit", "100", "--format", "json")
            return dict(items=[], totalCount=0)
        assert args[:2] == ("api", "graphql")
        query = args[3]
        assert "query=query(" in query
        assert args[4:] == ("-f", "owner=org", "-f", "repo=repo")
        for field in ("parent", "subIssues(first: 100)", "blockedBy(first: 100)", "blocking(first: 100)",
                      "stateReason", "projectItems(first: 100)", "pageInfo { hasNextPage endCursor }",
                      'fieldValueByName(name: "Status")', 'fieldValueByName(name: "Priority")',
                      'fieldValueByName(name: "Horizon")'):
            assert field in query
        numbers = re.findall(r"issue(\d+): issue\(", query)
        assert 1 <= len(numbers) <= 20
        queried.extend(map(int, numbers))
        return {"data": {"repository": {f"issue{number}": {"number": int(number)} for number in numbers}}}

    monkeypatch.setattr(audit, "_gh_json", gh_json)
    data = audit.fetch_snapshot("org/repo", "org", 7, 1)
    assert data["api"] == "graphql"
    assert [issue["number"] for issue in data["opened"]] == list(range(1, 102))
    assert [issue["number"] for issue in data["closed"]] == [104]
    assert queried == list(data["details"]) == [*range(1, 102), 104]


def _rest_item(number, *, status=None, priority=None, horizon=None, repo="org/repo", content_type="Issue"):
    fields = []
    for name, value in (("Status", status), ("Priority", priority), ("Horizon", horizon)):
        fields.append({"name": name, "value": {"name": {"raw": value}} if value else None})
    return {
        "content_type": content_type,
        "content": {"number": number, "repository_url": f"https://api.github.com/repos/{repo}"},
        "fields": fields,
    }


@pytest.mark.parametrize(("owner_type", "expected_prefix"), [("User", "users/lead"), ("Organization", "orgs/lead")])
def test_fetch_rest_maps_project_items_and_audits_cleanly(monkeypatch, owner_type, expected_prefix):
    calls = []

    def gh_json(*args):
        calls.append(args)
        if args == ("api", "--paginate", "--slurp", "repos/org/repo/issues?state=open&per_page=100"):
            return [[
                {
                    "number": 10,
                    "labels": [{"name": "outcome"}],
                    "body": BRIEF,
                    "assignees": [{"login": "lead"}],
                    "sub_issues_summary": {"total": 1},
                    "issue_dependencies_summary": {"blocked_by": 0, "blocking": 0},
                },
                {
                    "number": 11,
                    "labels": [],
                    "body": BRIEF,
                    "assignees": [{"login": "lead"}],
                    "sub_issues_summary": {"total": 0},
                    "issue_dependencies_summary": {"blocked_by": 1, "blocking": 0},
                },
            ]]
        if args == ("api", "repos/org/repo/issues?state=closed&sort=updated&direction=desc&per_page=100"):
            return [{
                "number": 12,
                "closed_at": "2026-12-29T00:00:00Z",
                "state_reason": "completed",
                "labels": [],
                "body": BRIEF,
                "assignees": [{"login": "lead"}],
                "sub_issues_summary": {"total": 0},
                "issue_dependencies_summary": {"blocked_by": 0, "blocking": 0},
            }]
        if args == ("api", "users/lead"):
            return {"login": "lead", "type": owner_type}
        if args == ("api", "--paginate", "--slurp", f"{expected_prefix}/projectsV2/7/fields?per_page=100"):
            return [[{"id": 101, "name": "Status"}, {"id": 102, "name": "Priority"},
                     {"id": 103, "name": "Horizon"}, {"id": 104, "name": "Title"}]]
        assert args[:3] == ("api", "--paginate", "--slurp")
        parsed = urlsplit(args[3])
        assert parsed.path == f"{expected_prefix}/projectsV2/7/items"
        params = parse_qs(parsed.query)
        assert params["fields[]"] == ["101", "102", "103"]
        if params["q"] == ["repo:org/repo is:issue is:open"]:
            return [
                [_rest_item(10, horizon="Now"), _rest_item(99, status="Ready", priority="Urgent", repo="org/other")],
                [_rest_item(11, status="Ready", priority="Urgent"),
                 _rest_item(11, status="Ready", priority="Urgent", content_type="PullRequest")],
            ]
        if params["q"] == ["repo:org/repo is:issue #12"]:
            return [[
                _rest_item(11, status="Ready", priority="Urgent"),
                _rest_item(12, status="Done", priority="Important"),
            ]]
        raise AssertionError(f"Unexpected call: {args}")

    monkeypatch.setattr(audit, "_gh_json", gh_json)
    data = audit.fetch_snapshot("org/repo", "lead", 7, 1, api="rest")
    assert data["api"] == "rest"
    report = audit.audit_snapshot(data, owner="lead", project=7)
    assert report["leaf_counts"] == {"Ready": 1, "In progress": 0, "Backlog": 0}
    assert report["outcomes"] == {"Now": [10], "Next": [], "Later": [], "Other or missing": []}
    assert report["blocked"] == [11]
    assert report["attention_dependency_only"] == [11]
    assert report["findings"] == []
    assert all("GraphQL" not in warning for warning in report["warnings"])
    assert not any(call[0] == "project" or call[:2] == ("api", "graphql") for call in calls)


@pytest.mark.parametrize("failure_mode", ["subprocess", "graphql_errors"])
def test_fetch_auto_falls_back_to_rest_when_graphql_fails(monkeypatch, failure_mode):
    def gh_json(*args):
        if args == ("api", "--paginate", "--slurp", "repos/org/repo/issues?state=open&per_page=100"):
            return [[{"number": 5, "labels": [], "body": BRIEF, "assignees": [{"login": "lead"}],
                      "sub_issues_summary": {"total": 0},
                      "issue_dependencies_summary": {"blocked_by": 0, "blocking": 0}}]]
        if args[0] == "project":
            if failure_mode == "subprocess":
                raise subprocess.CalledProcessError(1, ["gh"], stderr="API rate limit already exceeded")
            return {"items": [], "totalCount": 0}
        if args[:2] == ("api", "graphql"):
            return {"errors": [{"type": "RATE_LIMITED"}]}
        if args == ("api", "users/lead"):
            return {"login": "lead", "type": "User"}
        if args == ("api", "--paginate", "--slurp", "users/lead/projectsV2/7/fields?per_page=100"):
            return [[{"id": 1, "name": "Status"}, {"id": 2, "name": "Priority"}]]
        if args[:3] == ("api", "--paginate", "--slurp") and args[3].startswith("users/lead/projectsV2/7/items?"):
            return [[_rest_item(5, status="Backlog", priority="Follow-up")]]
        raise AssertionError(f"Unexpected call: {args}")

    monkeypatch.setattr(audit, "_gh_json", gh_json)
    data = audit.fetch_snapshot("org/repo", "lead", 7, 0, api="auto")
    assert data["api"] == "rest"
    report = audit.audit_snapshot(data, owner="lead", project=7)
    assert report["leaf_counts"] == {"Ready": 0, "In progress": 0, "Backlog": 1}
    assert report["findings"] == []
    assert report["warnings"] == []


def test_fetch_auto_surfaces_programmer_errors_from_graphql_path(monkeypatch):
    monkeypatch.setattr(audit, "_fetch_issues_rest", lambda repo, recent: ([], []))

    def broken_graphql(*args):
        raise TypeError("unexpected programmer bug")

    monkeypatch.setattr(audit, "_fetch_details_graphql", broken_graphql)
    with pytest.raises(TypeError, match="unexpected programmer bug"):
        audit.fetch_snapshot("org/repo", "lead", 7, 0, api="auto")


def test_fetch_rest_warns_and_skips_incomplete_checks_when_optional_fields_omitted(monkeypatch):
    def gh_json(*args):
        if args == ("api", "--paginate", "--slurp", "repos/org/repo/issues?state=open&per_page=100"):
            return [[{
                "number": 20,
                "labels": [{"name": "blocked"}],
                "body": BRIEF,
                "assignees": [{"login": "lead"}],
            }]]
        if args == ("api", "repos/org/repo/issues?state=closed&sort=updated&direction=desc&per_page=100"):
            return [{
                "number": 21,
                "closed_at": "2026-12-29T00:00:00Z",
                "labels": [],
                "body": BRIEF,
                "assignees": [{"login": "lead"}],
                "sub_issues_summary": {"total": 0},
            }]
        if args == ("api", "users/lead"):
            return {"login": "lead", "type": "User"}
        if args == ("api", "--paginate", "--slurp", "users/lead/projectsV2/7/fields?per_page=100"):
            return [[{"id": 1, "name": "Status"}, {"id": 2, "name": "Priority"}]]
        if args[:3] == ("api", "--paginate", "--slurp") and args[3].startswith("users/lead/projectsV2/7/items?"):
            parsed = urlsplit(args[3])
            params = parse_qs(parsed.query)
            if params["q"] == ["repo:org/repo is:issue is:open"]:
                return [[_rest_item(20)]]
            if params["q"] == ["repo:org/repo is:issue #21"]:
                return [[_rest_item(21, status="Backlog")]]
        raise AssertionError(f"Unexpected call: {args}")

    monkeypatch.setattr(audit, "_gh_json", gh_json)
    data = audit.fetch_snapshot("org/repo", "lead", 7, 1, api="rest")
    report = audit.audit_snapshot(data, owner="lead", project=7)
    assert report["findings"] == []
    assert report["blocked"] == [20]
    assert report["attention_label_only"] == []
    assert report["attention_dependency_only"] == []
    assert report["warnings"] == [
        "#20: REST response omitted sub_issues_summary; leaf classification skipped.",
        "#20: REST response omitted issue_dependencies_summary; dependency classification skipped.",
        "#21: REST response omitted or returned unknown state_reason; completed-issue check skipped.",
    ]


def test_fetch_graphql_mode_does_not_fall_back(monkeypatch):
    def gh_json(*args):
        if args == ("api", "--paginate", "--slurp", "repos/org/repo/issues?state=open&per_page=100"):
            return [[{"number": 5, "labels": [], "body": BRIEF, "assignees": []}]]
        if args[0] == "project":
            raise subprocess.CalledProcessError(1, ["gh"], stderr="API rate limit already exceeded")
        raise AssertionError(f"Unexpected call: {args}")

    monkeypatch.setattr(audit, "_gh_json", gh_json)
    with pytest.raises(subprocess.CalledProcessError):
        audit.fetch_snapshot("org/repo", "lead", 7, 0, api="graphql")
