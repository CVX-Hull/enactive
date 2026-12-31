---
owner: lead
review_trigger: Changes to this delivery decision, ownership or review policy
status: active
---

# Development-first delivery

Get a coherent behavior working through real use, then qualify it. The lead selects
one useful integration outcome and spends development effort finding its important
failures. Review and verification protect the resulting acceptance claim; they are
not a ritual to repeat before each short attempt. This applies to code, gameplay,
documentation and project controls under P-CHANGE/P-KNOWLEDGE/P-REVIEW and
S-WORK/S-EVIDENCE/S-DOCS. The full user outcome remains the definition of Done.

| Checkpoint | Required work and evidence | What may proceed |
| --- | --- | --- |
| Development checkpoint | Fast checks, relevant focused behavioral/negative tests, inspected diff and a Git commit; record unrun or failed lanes | A finite development run on that exact source; full review/CI may be pending |
| Development run | Declared development purpose, objective, actor, source/native/configuration, finite attempts/resources/reserve and stop rules; retain original ledger/frames/unknowns | Player-owned meaningful gameplay and learning about the implementation. A qualifying run can establish the prospective functional mission outcome after full checks on its unchanged source and independent evidence review. Held-out and generalized claims require separately frozen evidence under the [evidence workflow](evidence-cadence.md). |
| Integration checkpoint | A useful behavior composes end to end, or evidence identifies a concrete blocker; consolidate findings and current contracts | One cohesive independent review and appropriate portable profile/PR validation; broad source changes receive full regression before merge |
| Formal acceptance and merge | Review the exact frozen candidate and retained run evidence; require the appropriate passed exact PR `controller` profile, full regression for broad source changes, required native/graphical outcomes and finding dispositions | The lead merges through existing main protection under the [standing delegation](../operator-permissions.md#engineering-decision-and-merge-delegation), without waiting for owner approval; Done/release waits for merged-main validation (the passed controller on the tree main receives; see [CI profiles](ci-profiles.md#protected-ci-profiles)) and applicable outcome evidence |

The [milestone](work-items.md#outcome-focused-iterations) sets the intended
improvement when a demonstration is active. Otherwise use the strategic outcome. Each contributing issue names its next meaningful checkpoint.
A menu failure is development evidence. Preserve it against the original
target. Any further attempt must fit its own authorization and stop rules.

## Gameplay as the primary feedback loop

Real gameplay is the main test of player behavior and system composition. Give
the player a coherent useful objective and enough finite capacity to encounter
its consequences. Prefer substantive acquisition, exploration, survival and
continuation over separate games for technical checkboxes. Let routines,
corrections and reuse arise from actual experience; do not manufacture a bad
parent, counterexample, task or need to satisfy a learning demonstration. Preserve
the selected acceptance requirements when they do not occur naturally: report
incomplete, learn from the trajectory and shape the next development continuation.

Keep task constraints and measurement rules distinct in the frozen brief. For
example, excluding starting inventory from new gains must not accidentally forbid
acquiring supplies. Review the player's interpretation against the original brief
and retain unintended constraints alongside model mistakes and incomplete outcomes.

Choose the next development run to resolve an important observed failure or
assumption about useful play. Offline fixtures isolate that failure and protect
the changed boundary; they cannot establish model judgment, organic behavior,
context sufficiency, native consequences or end-to-end usefulness. Use fast and
focused checks, an inspected committed checkpoint and current native/configuration
evidence to return to play promptly. Full PR and actual-main completion are not
automatic prerequisites for development play. Consolidate independent review,
required broad regression and protected publication at the integration/acceptance
checkpoint. Applicable authority, identity, uncertainty, migration, cleanup and
resource failures still block affected input. Never use a development label to
bypass a known failure or count assisted play as independent.

API spending is an approved development/research resource, not an optimization
target that outranks revealing gameplay. The lead records a prospective finite
allocation within the user's actual authorization, preserves cleanup capacity
and reassesses at meaningful boundaries. Standing approval is reused within its
scope; this policy itself grants no provider spending or data-export permission.
Choose models/context/harnesses by observed useful outcomes and apparent time to
useful progress, including useful local execution while inference is pending.
Call count, API duration, cache hits and token cost remain diagnostic measures.
Report configured API estimates and provider-returned charges separately. Record
settled attempts without a usable charge as unknown. The
[campaign procedure](../operations/campaign-run.md#spend-limit) defines the
planning allowances, and the [owner manages provider billing](../operator-permissions.md#finite-gameplay-budget-delegation).
Include setup/review/rework burden and explicitly unknown labor when judging the
whole workflow. No labor database, cost-saving quota or per-action approval
ceremony is required.

Keep the existing Issue's next action grounded in what the trajectory revealed.
Freeze each new admission's data and original limits; use maintained launch/control
paths and Git source identity. Reuse unchanged setup/check evidence and avoid
copying a new launcher or repeating an unchanged readiness proof for every case.
Retain failures and original raw evidence; consolidate their conclusions in the
existing evidence family when the behavior composes or a concrete blocker merits
integration. A run is feedback, not automatically a new iteration or publication.

## Minimum checks and escalation

Count the enabled commit hook as `.venv/bin/python tools/check.py --fast` on the
same working tree. Otherwise run it explicitly. Run focused tests that exercise the
changed behavior and its consequential failure boundaries. The fast command checks
syntax/lint, imports, document structure/links and checks, evidence and whitespace; it does
not run behavioral tests or the viewer browser suites. The lead names focused commands and
results in the existing issue/PR or run note. Missing checks are explicit, never
implied green. A documentation-only correction needs the applicable document checks;
a controller change needs relevant behavior and negative cases, not just lint.

An applicable failure in input authority, Pause, identity, budgets, delivery
uncertainty, required version migration or owned cleanup blocks affected play.
Consequential new boundaries/dependencies still need S-ARCH's design/risk review.
Relevant native changes need a valid matching build and bounded checks of affected
input boundaries. No full suite or second readiness reviewer is automatically
required before every ordinary development attempt. Pending unrelated CI is not
a development gate; a discovered applicable failure stops affected new inputs for
repair. Preserve all prior evidence and costs. Never suppress a failed gate or use
`--no-verify` as the workflow.

**Streamlined milestone ceremony (`R-CONTROL-BLOAT`).** Avoid standalone milestone
kickoff PRs: fold a new owner-decision row into the first code PR or the milestone
closeout PR. Run local checks (and hosted CI where practical) **before** requesting
the final approving review, so review covers the CI-green candidate once rather than
iterating across multiple rounds. Auto-generate factual counts and rollups from
tracked ledgers/JSON instead of hand-typing duplicate tallies. Treat frozen `C-STUDY`
stop rules as strictly binary: stop immediately on any trigger with zero unapproved
departures ([Milestone `#19` decision](../decisions/owner-decisions.md#milestone-19-governance-bridge-challenger-uptake-7day-2026-12-30)).

**Waiting for PR validation.** Select [local publication or hosted execution](ci-profiles.md#jobs-of-the-check)
once for the integrated candidate. Use `gh run list --workflow check.yml --commit <HEAD-SHA>`
to identify the run. When only the controller is pending, queue pinned auto-merge
under the [standing delegation](../operator-permissions.md#engineering-decision-and-merge-delegation).
Use one `gh run watch <RUN> --exit-status`. A superseding push requires the new
head's run. A failure returns to repair.

If GraphQL-backed `gh pr merge` is rate-limited after required checks pass, merge via
REST with the same pinned head commit under the
[standing delegation](../operator-permissions.md#engineering-decision-and-merge-delegation)
([REST option decision](../decisions/owner-decisions.md#github-rest-always-an-option)):
`gh api -X PUT "/repos/CVX-Hull/enactive/pulls/${PR}/merge" -f merge_method=squash -f "sha=${HEAD_SHA}"`.
Confirm the merge once with `gh pr view "$PR" --json state,mergeCommit` (or REST:
`gh api "/repos/CVX-Hull/enactive/pulls/${PR}" --jq '{state, merged, merge_commit_sha}'`).
Fetch main and compare `git rev-parse <merge-sha>^{tree}` with
`git rev-parse <reviewed-head>^{tree}` before Done. Investigate any mismatch.
This comparison replaces post-merge CI.

A task whose finish line includes CI either ends with that wait running or contains
it. [Coding-agent hosts](../operations/coding-agents.md#waiting-on-ci) maps how each
host runs the wait.

Freeze source and declared conditions for EACH finite run, including development.
A source repair happens only after the deciding actor is quiescent and the owned
runtime is closed; a new run gets a new identity and prospective allowance. No
patching a live run, replaying uncertain input, restoring old authority or silently
extending a stopped phase. Native freshness, one input owner, independent user
Pause, project-local state and normal CDDA behavior apply in every checkpoint.
Routine gameplay keeps zero human/automatic approval-review round trips. The lead
owns engineering and observes; development labeling does not authorize tactical
rescue or make assisted evidence independent.

Separate **qualification** from **development continuation** in each prospective
brief. A missed latency target or incomplete useful-decision cohort rejects the
configuration's responsiveness claim; alone it need not end an explicitly finite
development campaign. Within its original limits, the player can continue useful
survival, acquisition, revision and memory succession to expose the next important
failure. Do not manufacture samples, count filler as progress or deploy the slow
configuration as qualified. Freeze an ending deadline and reassess the coupled
forecast at meaningful boundaries. Pause/custody loss and uncertain delivery still
stop dispatch; insufficient ending capacity, terminal failure or unresolved
authority/source uncertainty require the declared quiescence/ending procedure.
No automatic extension, revival or retrospective change to a failed run follows.
This applies the [existing non-myopic development distinction](../research-executable-policies.md#evidence-matrix-and-project-judgment),
not a guarantee of convergence. C-REVIEW checks the two decisions in the brief and
closed evidence; C-USABILITY keeps the original acceptance criteria.

[Workflow index](../project-management.md).
