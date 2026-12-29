#!/usr/bin/env python3
"""Read-only orientation and drift audit of GitHub Issues and their Project."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from urllib.parse import urlencode


LEAF_STATUSES = ("Ready", "In progress", "Backlog")
HORIZONS = ("Now", "Next", "Later")
ATTENTION_LABELS = {"blocked", "decision-needed"}
BRIEF_HEADINGS = ("Current state", "Problem/Outcome", "Acceptance", "Owner and paths",
                  "Stop condition", "Owner decision needed", "Depends on", "Links", "Revisit when")
FORM_HEADINGS = {
    "problem and intended outcome": ("problem", "outcome"),
    "depends on and revisit when": ("depends on", "revisit when"),
}
PROJECT_FIELD_MIRROR = re.compile(
    r"\b(?:Status\*{0,2}\s*:\*{0,2}\s*\*{0,2}(?:Ready|In progress|Backlog|Done)|"
    r"Priority\*{0,2}\s*:\*{0,2}\s*\*{0,2}(?:Urgent|Important|Follow-up)|"
    r"Horizon\*{0,2}\s*:\*{0,2}\s*\*{0,2}(?:Now|Next|Later))\b|"
    r"\((?:Ready|In progress|Backlog|Done)\s*/\s*(?:Urgent|Important|Follow-up)\b", re.I
)
ISSUE_FIELDS = """
  number
  stateReason
  parent { number }
  subIssues(first: 100) { totalCount nodes { number } }
  blockedBy(first: 100) { totalCount nodes { number state } }
  blocking(first: 100) { totalCount nodes { number state } }
  issueDependenciesSummary { blockedBy }
  projectItems(first: 100) {
    totalCount
    pageInfo { hasNextPage endCursor }
    nodes {
      project { number owner { ... on User { login } ... on Organization { login } } }
      status: fieldValueByName(name: "Status") { ... on ProjectV2ItemFieldSingleSelectValue { name } }
      priority: fieldValueByName(name: "Priority") { ... on ProjectV2ItemFieldSingleSelectValue { name } }
      horizon: fieldValueByName(name: "Horizon") { ... on ProjectV2ItemFieldSingleSelectValue { name } }
    }
  }
"""


_REST_STATE_REASONS = {
    "completed": "COMPLETED",
    "not_planned": "NOT_PLANNED",
    "duplicate": "DUPLICATE",
}
_PROJECT_FIELD_NAMES = ("Status", "Priority", "Horizon")


class GraphQLFetchError(ValueError):
    """Raised when the GraphQL transport returns an error or invalid payload."""


def _gh_json(*args: str):
    result = subprocess.run(["gh", *args], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def _fetch_issues_rest(repo: str, recent_closed: int) -> tuple[list[dict], list[dict]]:
    pages = _gh_json("api", "--paginate", "--slurp", f"repos/{repo}/issues?state=open&per_page=100")
    opened = [issue for page in pages for issue in page if "pull_request" not in issue]
    closed = []
    if recent_closed:
        # The repository issues endpoint cannot sort by closed_at. Use one page of recent updates.
        candidates = _gh_json("api", f"repos/{repo}/issues?state=closed&sort=updated&direction=desc&per_page=100")
        closed = sorted((issue for issue in candidates if "pull_request" not in issue),
                        key=lambda issue: issue["closed_at"], reverse=True)[:recent_closed]
    return opened, closed


def _rest_project_item(raw_item: dict, *, owner: str, project: int) -> dict:
    values = {}
    for field in raw_item.get("fields") or ():
        name = (field.get("name") or "").casefold()
        if name in ("status", "priority", "horizon"):
            val = field.get("value")
            if isinstance(val, dict):
                raw_name = val.get("name")
                text = raw_name.get("raw") if isinstance(raw_name, dict) else raw_name
                values[name] = {"name": text} if text else None
            else:
                values[name] = None
    return {
        "project": {"number": project, "owner": {"login": owner}},
        "status": values.get("status"),
        "priority": values.get("priority"),
        "horizon": values.get("horizon"),
    }


def _fetch_details_graphql(repo: str, owner: str, project: int,
                           opened: list[dict], closed: list[dict]) -> tuple[dict, dict]:
    try:
        project_listing = _gh_json(
            "project", "item-list", str(project), "--owner", owner,
            "--query", f"repo:{repo} is:issue is:open", "--limit", "100", "--format", "json"
        )
    except json.JSONDecodeError as error:
        raise GraphQLFetchError(f"Invalid JSON from gh project item-list: {error}") from error
    if (not isinstance(project_listing, dict)
            or not isinstance(project_listing.get("items"), list)
            or not isinstance(project_listing.get("totalCount"), int)):
        raise GraphQLFetchError("GraphQL project listing returned an unexpected payload.")
    repo_owner, repo_name = repo.split("/")
    numbers = sorted({issue["number"] for issue in opened + closed})
    details = {}
    # Keep the nested connection cost bounded per request.
    for start in range(0, len(numbers), 20):
        batch = numbers[start:start + 20]
        fields = "\n".join(f"issue{number}: issue(number: {number}) {{ {ISSUE_FIELDS} }}" for number in batch)
        query = "query($owner: String!, $repo: String!) { repository(owner: $owner, name: $repo) {" + fields + "} }"
        try:
            result = _gh_json("api", "graphql", "-f", f"query={query}", "-f", f"owner={repo_owner}", "-f", f"repo={repo_name}")
        except json.JSONDecodeError as error:
            raise GraphQLFetchError(f"Invalid JSON from GraphQL response: {error}") from error
        if not isinstance(result, dict):
            raise GraphQLFetchError("GraphQL returned a non-object payload.")
        if result.get("errors"):
            raise GraphQLFetchError(f"GraphQL errors: {result['errors']}")
        data = result.get("data")
        issues = data.get("repository") if isinstance(data, dict) else None
        if not isinstance(issues, dict):
            raise GraphQLFetchError("GraphQL omitted data.repository.")
        for number in batch:
            issue = issues.get(f"issue{number}")
            if issue is None:
                raise GraphQLFetchError(f"GraphQL omitted issue #{number}.")
            details[number] = issue
    return details, project_listing


def _fetch_details_rest(repo: str, owner: str, project: int,
                        opened: list[dict], closed: list[dict]) -> tuple[dict, dict]:
    owner_info = _gh_json("api", f"users/{owner}")
    owner_kind = "orgs" if (owner_info.get("type") or "").casefold() == "organization" else "users"
    project_base = f"{owner_kind}/{owner}/projectsV2/{project}"
    fields = _gh_json("api", "--paginate", "--slurp", f"{project_base}/fields?per_page=100")
    field_ids = [
        str(field["id"])
        for page in fields
        for field in (page if isinstance(page, list) else [page])
        if field.get("name") in _PROJECT_FIELD_NAMES and field.get("id") is not None
    ]

    def _query_items(query_text: str) -> list[dict]:
        params = [("per_page", "100"), ("q", query_text), *(("fields[]", fid) for fid in field_ids)]
        pages = _gh_json("api", "--paginate", "--slurp", f"{project_base}/items?{urlencode(params)}")
        return [item for page in pages for item in page]

    repo_suffix = f"/repos/{repo}".casefold()

    def _matches_issue(raw_item: dict) -> bool:
        content_type = raw_item.get("content_type")
        if content_type and content_type != "Issue":
            return False
        content = raw_item.get("content") or {}
        if "pull_request" in content:
            return False
        repo_url = (content.get("repository_url") or "").casefold()
        return not repo_url or repo_url.endswith(repo_suffix)

    open_raw = [item for item in _query_items(f"repo:{repo} is:issue is:open") if _matches_issue(item)]
    items_by_number: dict[int, list[dict]] = {}
    for raw_item in open_raw:
        number = (raw_item.get("content") or {}).get("number")
        if isinstance(number, int):
            items_by_number.setdefault(number, []).append(_rest_project_item(raw_item, owner=owner, project=project))

    for issue in closed:
        number = issue["number"]
        closed_raw = _query_items(f"repo:{repo} is:issue #{number}")
        matched = [
            _rest_project_item(raw_item, owner=owner, project=project)
            for raw_item in closed_raw
            if _matches_issue(raw_item) and (raw_item.get("content") or {}).get("number") == number
        ]
        if matched:
            items_by_number[number] = matched

    details = {}
    for issue in opened + closed:
        number = issue["number"]
        sub_summary = issue.get("sub_issues_summary")
        sub_total = sub_summary.get("total") if isinstance(sub_summary, dict) else None
        if not isinstance(sub_total, int) or isinstance(sub_total, bool):
            sub_total = None
        dep_summary = issue.get("issue_dependencies_summary")
        blocked_by = dep_summary.get("blocked_by") if isinstance(dep_summary, dict) else None
        if not isinstance(blocked_by, int) or isinstance(blocked_by, bool):
            blocked_by = None
        blocking = dep_summary.get("blocking") if isinstance(dep_summary, dict) else None
        if not isinstance(blocking, int) or isinstance(blocking, bool):
            blocking = None
        has_state_reason = "state_reason" in issue
        raw_state_reason = issue.get("state_reason")
        state_reason_unknown = not has_state_reason or (
            raw_state_reason is not None and raw_state_reason not in _REST_STATE_REASONS
        )
        project_nodes = items_by_number.get(number, [])
        details[number] = {
            "number": number,
            "stateReason": _REST_STATE_REASONS.get(raw_state_reason),
            "stateReasonUnknown": state_reason_unknown,
            "parent": None,
            "subIssues": {"totalCount": sub_total, "nodes": None},
            "blockedBy": {"totalCount": blocked_by, "nodes": None},
            "blocking": {"totalCount": blocking, "nodes": None},
            "issueDependenciesSummary": {"blockedBy": blocked_by},
            "projectItems": {
                "totalCount": len(project_nodes),
                "pageInfo": {"hasNextPage": False, "endCursor": None},
                "nodes": project_nodes,
            },
        }
    project_listing = {"items": open_raw, "totalCount": len(open_raw)}
    return details, project_listing


def fetch_snapshot(repo: str, owner: str, project: int, recent_closed: int, *, api: str = "auto") -> dict:
    if api not in ("auto", "graphql", "rest"):
        raise ValueError(f"Unsupported API mode: {api}")
    opened, closed = _fetch_issues_rest(repo, recent_closed)
    if api == "rest":
        details, project_listing = _fetch_details_rest(repo, owner, project, opened, closed)
        return dict(opened=opened, closed=closed, details=details, project_listing=project_listing, api="rest")
    if api == "graphql":
        details, project_listing = _fetch_details_graphql(repo, owner, project, opened, closed)
        return dict(opened=opened, closed=closed, details=details, project_listing=project_listing, api="graphql")
    try:
        details, project_listing = _fetch_details_graphql(repo, owner, project, opened, closed)
        return dict(opened=opened, closed=closed, details=details, project_listing=project_listing, api="graphql")
    except (subprocess.CalledProcessError, GraphQLFetchError):
        details, project_listing = _fetch_details_rest(repo, owner, project, opened, closed)
        return dict(opened=opened, closed=closed, details=details, project_listing=project_listing, api="rest")


def _body_lines(body: str):
    fence = None
    for line in body.splitlines():
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if marker:
            run, suffix = marker.groups()
            if fence is None:
                fence = run
            elif run.startswith(fence) and not suffix.strip():
                fence = None
        elif fence is None:
            yield line


def _missing_brief_headings(lines: list[str]) -> list[str]:
    headings = set()
    for line in lines:
        match = re.match(
            r"^\s*(?:#{1,6}\s+(.+?)\s*#*\s*$|(?:\d+\.\s+|[-*]\s+)?\*\*(.+?)(?:[.:]\*\*|\*\*\s*(?::|$)))",
            line,
        )
        if match:
            heading = (match[1] or match[2]).strip().rstrip(":.").casefold()
            headings.update(FORM_HEADINGS.get(heading, (heading,)))
    return [heading for heading in BRIEF_HEADINGS if not headings.intersection(heading.casefold().split("/"))]


def audit_snapshot(snapshot: dict, *, owner: str = "CVX-Hull", project: int = 2) -> dict:
    """Analyze REST issues, their GraphQL or REST details, and the filtered Project listing."""
    leaf_counts = dict.fromkeys(LEAF_STATUSES, 0)
    outcomes = {horizon: [] for horizon in (*HORIZONS, "Other or missing")}
    blocked = []
    label_only = []
    dependency_only = []
    findings = []
    warnings = []
    disagreements = 0
    listing = snapshot["project_listing"]
    if listing["totalCount"] > len(listing["items"]):
        warnings.append(f"Project #{project} open listing returned {len(listing['items'])} of {listing['totalCount']} items.")

    for opened, issues in ((True, snapshot["opened"]), (False, snapshot["closed"])):
        for issue in sorted(issues, key=lambda item: item["number"]):
            number = issue["number"]
            info = snapshot["details"][number]
            project_items = info["projectItems"]
            project_truncated = (project_items["pageInfo"]["hasNextPage"]
                                 or project_items["totalCount"] > len(project_items["nodes"]))
            for field in ("subIssues", "blockedBy", "blocking", "projectItems"):
                connection = info[field]
                nodes = connection["nodes"]
                if nodes is None:
                    continue
                fetched, total = len(nodes), connection["totalCount"]
                if total > fetched:
                    warnings.append(f"#{number}: GraphQL {field} returned {fetched} of {total} items.")
                elif field == "projectItems" and project_truncated:
                    warnings.append(f"#{number}: GraphQL projectItems returned {fetched} items and has more pages.")
            items = [item for item in project_items["nodes"]
                     if item["project"]["number"] == project
                     and item["project"]["owner"]["login"].casefold() == owner.casefold()]
            statuses = [(item.get("status") or {}).get("name") for item in items]
            rest_status = (issue.get("status") or {}).get("name")
            if len(items) == 1 and rest_status and rest_status != statuses[0]:
                disagreements += 1

            labels = {label["name"].casefold() for label in issue["labels"]}
            is_outcome = "outcome" in labels
            sub_count = info["subIssues"]["totalCount"]
            if not is_outcome and sub_count is None:
                warnings.append(f"#{number}: REST response omitted sub_issues_summary; leaf classification skipped.")
            is_leaf = not is_outcome and sub_count == 0
            if not opened:
                if is_leaf and info.get("stateReasonUnknown"):
                    warnings.append(f"#{number}: REST response omitted or returned unknown state_reason; completed-issue check skipped.")
                elif is_leaf and not project_truncated and info["stateReason"] == "COMPLETED" and "Done" not in statuses:
                    findings.append(f"#{number}: closed as completed and missing Project #{project} Done status.")
                continue

            if not items and not project_truncated:
                findings.append(f"#{number}: open issue missing from Project #{project}.")
            elif len(items) > 1:
                findings.append(f"#{number}: open issue appears {len(items)} times in Project #{project}.")
            if "Done" in statuses:
                findings.append(f"#{number}: open issue marked Done.")

            item = items[0] if len(items) == 1 else {}
            status, priority, horizon = ((item.get(field) or {}).get("name")
                                         for field in ("status", "priority", "horizon"))
            by_label = bool(labels & ATTENTION_LABELS)
            blocked_by_count = info["issueDependenciesSummary"]["blockedBy"]
            if blocked_by_count is None:
                warnings.append(f"#{number}: REST response omitted issue_dependencies_summary; dependency classification skipped.")
                if "blocked" in labels:
                    blocked.append(number)
            else:
                by_dependency = blocked_by_count > 0
                if "blocked" in labels or by_dependency:
                    blocked.append(number)
                if by_label and not by_dependency:
                    label_only.append(number)
                if by_dependency and not by_label:
                    dependency_only.append(number)

            if is_outcome:
                outcomes[horizon if horizon in HORIZONS else "Other or missing"].append(number)
                if not project_truncated and len(items) <= 1 and not horizon:
                    findings.append(f"#{number}: outcome missing Horizon.")
                if priority or status:
                    findings.append(f"#{number}: outcome carries Priority or Status.")
            elif is_leaf:
                if status in leaf_counts:
                    leaf_counts[status] += 1
                if not project_truncated and len(items) <= 1 and (not status or not priority):
                    missing = " and ".join(field for field, value in (("Status", status), ("Priority", priority)) if not value)
                    findings.append(f"#{number}: leaf missing {missing}.")
                if horizon:
                    findings.append(f"#{number}: leaf carries Horizon.")

                if status in ("Ready", "In progress"):
                    missing_headings = _missing_brief_headings(list(_body_lines(issue.get("body") or "")))
                    if missing_headings:
                        findings.append(f"#{number}: {status} leaf brief missing {', '.join(missing_headings)}.")
                    if not issue["assignees"]:
                        findings.append(f"#{number}: {status} leaf is unassigned.")

            if any(PROJECT_FIELD_MIRROR.search(line) for line in _body_lines(issue.get("body") or "")):
                findings.append(f"#{number}: body may mirror Project fields.")

    if label_only or dependency_only:
        warnings.append("GitHub's cross-field OR limitation can hide Needs attention items. Check the label and dependency filters separately.")
    return dict(leaf_counts=leaf_counts, outcomes=outcomes, blocked=blocked,
                attention_label_only=label_only, attention_dependency_only=dependency_only,
                rest_status_disagreements=disagreements, findings=findings, warnings=warnings)


def _issue_list(numbers: list[int]) -> str:
    return ", ".join(f"#{number}" for number in numbers) or "none"


def format_markdown(report: dict) -> str:
    lines = ["## Orientation summary", "",
             "- Leaves: " + ", ".join(f"{status} {count}" for status, count in report["leaf_counts"].items()),
             "- Outcomes by Horizon:"]
    lines.extend(f"  - {horizon}: {_issue_list(numbers)}" for horizon, numbers in report["outcomes"].items())
    lines.extend([
        f"- Blocked open issues: {_issue_list(report['blocked'])}",
        f"- Needs attention, label only: {_issue_list(report['attention_label_only'])}",
        f"- Needs attention, dependency only: {_issue_list(report['attention_dependency_only'])}",
        f"- REST issue status disagreements with Project Status: {report['rest_status_disagreements']}",
        "", "## Advisory drift findings", "",
    ])
    lines.extend(f"- {finding}" for finding in report["findings"] or ["None."])
    if report["warnings"]:
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {warning}" for warning in report["warnings"])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="CVX-Hull/enactive")
    parser.add_argument("--project", type=int, default=2)
    parser.add_argument("--owner", default="CVX-Hull")
    parser.add_argument("--recent-closed", type=int, default=20,
                        help="maximum closed issues to check from one page of the latest closed-item updates")
    parser.add_argument("--api", choices=("auto", "graphql", "rest"), default="auto",
                        help="GitHub API transport (auto tries GraphQL then falls back to REST)")
    parser.add_argument("--json", action="store_true", help="emit the report as JSON")
    parser.add_argument("--strict", action="store_true", help="exit 1 if advisory drift findings exist")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo):
        parser.error("--repo must be OWNER/REPO")
    if args.project < 1 or args.recent_closed < 0:
        parser.error("--project must be positive and --recent-closed must be nonnegative")
    try:
        snapshot = fetch_snapshot(args.repo, args.owner, args.project, args.recent_closed, api=args.api)
        report = audit_snapshot(snapshot, owner=args.owner, project=args.project)
    except subprocess.CalledProcessError as error:
        print(f"GitHub audit failed: {error.stderr.strip() or error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"GitHub audit failed: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else format_markdown(report))
    return int(args.strict and bool(report["findings"]))


if __name__ == "__main__":
    raise SystemExit(main())
