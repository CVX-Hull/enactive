---
owner: lead
review_trigger: Changes to this delivery decision, ownership or review policy
status: active
---

# Work items and flow

A GitHub milestone owns the improvement selected for demonstration and its
effort limit. Issues own the strategic outcomes and each contribution’s scope,
acceptance, accountable owner, blockers and exceptions.
Project `#2` owns the authoritative `Status` for leaves and `Horizon` for outcomes.
Ignore GitHub's separate repository-level REST `issue.status` field. Pull requests own implementation,
checks and review. GitHub holds the only
list of open outcomes and work, and no page in the repository lists them. The
[tracking and dossier decision](../decisions/owner-decisions.md#tracking-research-dossier-governance-2026-12-25)
sets this division of responsibility.

A backlog grooming, the lead's review of open issues and the Project with the owner,
is recorded by the issues and the Project it changes; it gets no dated record. A
measurement or review made during one may still be a dated record of its own
([S-DOCS](../standards/documentation.md#current-pages-records-and-decisions)).

| Scale | Home |
| --- | --- |
| Strategic outcome | An issue labelled `outcome` whose children carry execution; it owns the outcome's acceptance and limitations |
| Milestone | One demonstrable improvement across the contributing issues, with the original baseline and target in the milestone description |
| Leaf | One independently reviewable contribution under its primary outcome. Link other outcomes that share its work. Assign a milestone only when it contributes to an active demonstration |
| Experiment | A question inside a leaf. Give it a separate issue only for an independently useful decision with an owner and a stop |
| Change | One pull request per leaf, or one for a coordinated S-MIGRATION batch |
| Runtime attempt | A frozen finite run; its run record owns the evidence |

## Outcome-focused iterations

**Choose the improvement.** Start with the [charter](../charter.md#purpose-and-success)
and the gap between today's strongest demonstrated capability and what the
user should experience next. Name the beneficiary and describe the difference
someone could see in a before-and-after demonstration. Distinguish an isolated
success from repeatable behavior. Link existing evidence and retain contrary
cases. A broad strategic outcome can span multiple milestones.

**Decide whether a milestone is warranted.** Keep the same product objective
through investigation, implementation and assessment. While the original
demonstration remains feasible within its appetite, continue in that milestone.
A blocked attempt, correction or new campaign does not reset the budget.
When no demonstration is committed, select useful work under its strategic
outcome and leave Milestone blank. A question that can end in a recommendation
or no-go belongs on an issue.

Open a milestone for a materially different user-visible improvement or an
explicit owner recommitment to a stopped target. For a recommitment, link the
original verdict and explain what changed and why another comparison is worth
its cost. Preserve the earlier result. Use the existing [milestone review](review.md#milestone-review-and-controls)
to settle achievement or stopping before selecting another demonstration.

**Shape the milestone in GitHub.** Use the description to answer four questions.

- What happens today, and under which conditions?
- What must improve, by how much or by what observable test? Specify the
  comparison, the required demonstration and what must stay safe and usable.
- How much occupied lead time is the result worth, including verification
  and cleanup? Distinguish this appetite from a forecast. Name optional scope
  and any separate quota, funding or authorization dependency.
- What would cause us to change course or stop? If the core cannot fit,
  cut optional work first. Make a changed target explicit and preserve the
  original verdict. An extension needs a deliberate new commitment.

**Pull work toward the demonstration.** Select the smallest useful change
that could deliver part of the improvement or remove a demonstrated obstacle.
Keep strategic issues open across milestones. Give each leaf one primary parent.
Assign contributing leaves to the active demonstration. Link related issues for shared
fixtures, runs and reviews. Reserve native dependency edges for prerequisites
that actually prevent the work. Keep distinct acceptance decisions even when
one setup exercises several of them.

At the existing checkpoints, compare observed effects with the target. Keep,
change or drop the proposed solution. Name the decision an experiment can
change before investing in it. Fold a diagnostic into the change it informs
when they share evidence and ownership. A study, campaign or PR does not
automatically earn a milestone. Stop when further investigation cannot change
the decision. Keep necessary maintenance visible without inventing a product
gain for it.

Use [occupied time](#occupied-lead-time) to compare investment with the
appetite and allocation. Judge value separately at [milestone review](review.md#milestone-review-and-controls).
A time allocation grants no gameplay, spending or export authority.

## Status, fields and dates

| Status | Meaning |
| --- | --- |
| Backlog | A problem and intended outcome; no commitment |
| Ready | The Ready brief is complete and needed decisions are made |
| In progress | Being built, checked, reviewed or validated; the PR shows which |
| Done | The lead verified acceptance, evidence and documentation on merged main |

- Set **Priority** on every leaf. Use *Urgent* for a broken user constraint or a
  failed control, *Important* for the next outcome, and *Follow-up* for useful later work.
- Set only **Horizon** on outcomes. Use *Now*, *Next* or *Later*, with a revisit
  trigger for *Later*. Leave their **Status** and **Priority** unset. See
  [authority and review surfaces](authority.md) for the saved views.
- **Dates:** none kept by hand. Cycle time comes from GitHub's own timestamps: a PR
  opened to merged, an issue opened to closed.
- **Review and validation** state lives on the PR (draft, checks, review threads) and in
  the issue's description.
- **An issue has one current description**, in the shape of the
  [Ready brief](#ready-brief-and-execution-capacity). When things change the description
  is replaced, not added to: no stacked state sections and no history narrative. GitHub
  keeps the edit history, comments record events, and owner decisions go in the
  [owner decision log](../decisions/owner-decisions.md). A description does not repeat
  Project fields.
- **Parking or deferring** returns a leaf to Backlog. Record the reason and resumption
  trigger in its description. For outcomes, update Horizon and the revisit trigger.
  Duplicates and cancellations close as not planned and are excluded from delivery.
- A merged pull request never closes an issue: the repository's "Auto-close issues with
  merged linked pull requests" setting is off, and no merge-to-Done rule is used, so
  the lead need not check for issue-closing phrases before merging. Reference issues with
  `Refs #N`, and move an item to Done only after merged-main validation and its outcome
  evidence. If the setting is ever turned on again, this rule needs its manual check
  back.

## Ready brief and execution capacity

The issue form collects the current state, problem or intended outcome, and
acceptance at proposal intake. Fill in the other fields during grooming. Copy this
eight-part brief when grooming in the GitHub UI or preparing a body file for
`gh issue create --body-file <file>` or `gh issue edit <issue> --body-file <file>`.
For an outcome, use `## Outcome` in place of `## Problem`.

```markdown
## Current state

Describe what is built, what is decided and what comes next.

## Problem

Name the problem, who benefits and the improvement or decision this serves.

## Acceptance

State the observable result, comparison and evidence. Link the milestone when applicable.

## Owner and paths

Name the accountable owner and affected paths or boundaries.

## Stop condition

State when to stop or rescope and what a negative result changes.

## Owner decision needed

State the question or resolution. Write "None" if no decision is needed.

## Depends on

List prerequisites, or write "None".

**Revisit when.** State the trigger, or write "None".

## Links

Link the parent issue and governing design or dossier as applicable.
Include at most three dated acceptance records.
```

- **Outcome** owns the result, acceptance and limitations across its children and links the governing design or dossier.
- **Bounded implementation leaf** names one reviewable change, its owned paths and the checks that establish acceptance.
- **Discovery or research leaf** names the question or decision, the evidence that can settle it and the stopping rule.
- **Campaign or run leaf** names the frozen run inputs and limits, outcome evidence and stopping rule.

A leaf is Ready when the brief is complete and required owner decisions for
its scope are made. Prefer work that advances the active milestone. Count work
through review and validation as in progress. Finish or unblock it before
opening another integration slice. At handoff name the next action on aging
work or return it to Backlog with its trigger.
Use the [approval request requirements](../operator-permissions.md#requesting-owner-approval)
for open decisions and the [brief template](../standards/agents.md#brief-template) for
a worker handoff.

For fresh-session orientation, start with the filtered Project query and use the
read-only audit when grooming calls for checking the issue hierarchy. Keep GitHub
REST available alongside GraphQL-backed `gh` subcommands so GraphQL rate limits do
not block orientation, issue updates, or Project reconciliation
([decision](../decisions/owner-decisions.md#github-rest-always-an-option)).

```sh
gh project item-list 2 --owner CVX-Hull --query 'repo:CVX-Hull/enactive is:issue is:open' --limit 100
.venv/bin/python tools/github_audit.py
# REST equivalents (when GraphQL is rate-limited or unavailable):
gh api --paginate --slurp '/users/CVX-Hull/projectsV2/2/items?per_page=100&q=repo%3ACVX-Hull%2Fenactive%20is%3Aissue%20is%3Aopen'
.venv/bin/python tools/github_audit.py --api rest
```

The filter and limit avoid the default 30-item Project listing. The audit fetches up
to 100 sub-issues per parent on GraphQL and warns on truncation; `--api auto` (the
default) falls back to REST automatically when GraphQL fails, and `--api rest` uses
REST directly (issues, `sub_issues_summary`, `issue_dependencies_summary`, and
Projects v2 REST endpoints). Issue reads and edits also work over REST via
`gh api /repos/CVX-Hull/enactive/issues/<N>` (`GET` / `PATCH`) and Project v2 item
updates via `PATCH /users/CVX-Hull/projectsV2/2/items/<ITEM_ID>`.

Keep one active integration slice and at most two implementation workers, each in its own
project-local worktree (`.runtime/ephemeral/worktrees/<leaf>`, or where the host's worktree
isolation puts it: [environment facts](../operations/coding-agents.md#environment-facts-for-agents))
and one writer per checkout, with disjoint named paths except in a matched run
([S-AGENT](../standards/agents.md#the-leads-duties)). A worktree installs its own npm dependencies with `npm ci` for each Node package it tests
(repository root `.`, `--prefix tools/player_host`, and `--prefix tools/curator_host`) and
uses the main checkout's `.venv`; a leaf that changes the Python lockfile builds its own. Explorers read only;
reviewers get fresh context. The lead alone integrates and serializes the game, saves,
bridge, ports, builds, dependency environments and caches; workers do not run native
demonstrations. Pull new work only when implementation, review and validation capacity
exist, and reconcile the Project when selecting work. After two unsuccessful repairs, or
drift beyond owned paths, the worker stops and the lead takes the work back.

Done includes removing the leaf's worktree and local branch once `git status` shows
nothing uncommitted.

## Estimates and forecasts

When it helps a decision, state the effort an outcome merits and estimate a range
for the whole outcome, including review, integration and validation. Forecast only
when useful, using local evidence, stated capacity and assumptions. Update the range
when scope or evidence changes. Lines, commits, PRs, tests and agent utilization measure
activity. Judge success by the outcome's acceptance. Run, token and financial allowances
require separate authorization.

## Occupied lead time

For the [approved allocation](../decisions/owner-decisions.md#next-40h-allocation-milestone-20-video-memory-openttd-2026-12-31)
(superseding the closed `#1602` [first 40-hour mix](../decisions/owner-decisions-archive.md#occupied-lead-time)),
keep one cumulative line per allocation block under **Current state** on the
accountable work issue. Keep a prior block’s line until its review records totals.
Update it at the usual handoff, pause or close, including work without a PR.
Use the allocation issue number for the block (`#1748` for the current second 40-hour block; `#1602` was the closed first 40-hour block).
A mixed handoff might read

`Lead time #1748 | video 50m measured | memory 10m estimated | gaps none`

Use elapsed time from readily available session or run boundaries, subtracting
idle time and unattended waits. Mark rough estimates and unknown gaps explicitly.
Count occupied supervision once under gameplay. Attribute tests, review and
delivery to the outcome served. Split only material additional work. Shared
infrastructure and administration stand alone. Exclude parallel agent time,
unattended runtime and CI waits. Never substitute issue age or PR duration.

At the existing outcome review, search open and closed issue bodies for the
block’s identifier (for example, `Lead time #1748`). Check coverage against
selected work. Count each issue’s latest line for that block once, including
paused work. Compare minutes and shares of known time against targets on
the coordinating issue. Identify estimates, missing
work and remaining overlaps before shifting the next selection. Preserve the
line across edits. No timer, separate ledger or merge gate. One line per
existing update limits overhead while reducing the risk of mistaking parallel
activity for lead effort (R-FALSE-CLAIM).

[Workflow index](../project-management.md).
