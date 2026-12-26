"""Offline data and command tests for the on-demand GitHub audit."""
import json
from pathlib import Path
import re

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

    def fetch(repo, owner, project, count):
        assert (repo, owner, project, count) == ("org/repo", "owner", 7, 3)
        return data

    monkeypatch.setattr(audit, "fetch_snapshot", fetch)
    args = ["--repo", "org/repo", "--owner", "owner", "--project", "7", "--recent-closed", "3"]
    assert audit.main(args) == 0
    assert "open issue missing from Project #7" in capsys.readouterr().out
    assert audit.main([*args, "--json", "--strict"]) == 1
    assert json.loads(capsys.readouterr().out)["findings"][0] == "#42: open issue missing from Project #7."
    data["opened"].clear()
    assert audit.main([*args, "--strict"]) == 0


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
    assert [issue["number"] for issue in data["opened"]] == list(range(1, 102))
    assert [issue["number"] for issue in data["closed"]] == [104]
    assert queried == list(data["details"]) == [*range(1, 102), 104]
