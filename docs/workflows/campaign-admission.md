---
owner: lead
review_trigger: Changes to this delivery decision, ownership or review policy
status: active
---

# Campaign-driven improvement

Every gameplay campaign is both a bounded product outcome and a source of evidence
for future work. The lead owns this manual workflow for development rehearsals,
deciding runs and future campaign objectives. Use the campaign issue, bounded
segment children and any applicable [capability milestone](work-items.md#outcome-focused-iterations).
An attempt does not need a new tracker
or milestone. GitHub owns findings, the lead's dispositions of them and follow-ups;
an owner decision is a row in the [owner decision log](../decisions/owner-decisions.md),
even when an issue also carries the agreement; retained gameplay artifacts supply
evidence. A campaign is not automatically a learning experiment.

Before Ready, record the campaign objective/scenario, success and failure criteria,
source/configuration, player/executor, finite run and cumulative resource limits,
stop/save/handoff rules, evidence retention, and review checkpoints and effort.
Distinguish development evidence from any held-out assessment before using it to
choose changes. Keep campaign-specific observed facts separate from reusable lesson
candidates. Unknown identity, absent observations and uncertain delivery remain
unknown; a review cannot reconstruct an unobserved outcome.

When drafting a study scorecard, separate deterministic guarantees verified by unit
tests from predicates that need organic exposure during live play, and state which
evidence satisfies each criterion ([R-FALSE-CLAIM](../risks.md#development-risks)).

During Stage 1 or the pre-launch freeze, run the frozen evaluators at `$0.00` against
the most recent compatible sealed bundle when one is available so schema and evaluator
parity failures surface before paid play, retaining the result with the freeze evidence
([R-FALSE-CLAIM](../risks.md#development-risks),
[R-STUDY-OVERRUN](../risks.md#development-risks)). Use the scorecard's live criteria to
assess the new attempt.

A frozen campaign brief selects one of two assignment profiles over the same runtime
(no engine fork, no schema change;
[owner decision](../decisions/owner-decisions.md#post-attempt3-agency-foresight-controls-and-backlog-2026-12-13)).
Benchmark and Authentic Campaign outcomes are compared separately and never pooled.

- **Benchmark profile** ([template](../../data/assignments/benchmark-profile.md)): for
  comparative and deciding multi-day benchmarks, use the game's default
  point pool with unmodified baseline stats (`8/8/8/8` in CDDA) and no extra pool
  points spent on starting skills beyond the chosen scenario and profession
  (pool points may go only to traits unless the frozen campaign brief declares
  and justifies a non-default build variant). Optional unrestricted modes, overpowered or other
  non-default builds require an explicit declaration in the frozen campaign brief.
  At the first [segment-boundary review](#campaign-review-and-finding-disposition),
  record the starting build and any game-displayed rating from first observation
  to catch unintended advantages before comparing outcomes
  ([R-FALSE-CLAIM](../risks.md#development-risks)).
- **Authentic Campaign profile** ([template](../../data/assignments/authentic-campaign-profile.md)):
  for organic long-horizon play, the player creates the character through the game's
  ordinary, visible creation screens (profession, traits, scenario and
  stats), and the Curator records the displayed choices as
  [creation evidence](../contracts/curator.md) (its "Creation evidence" rule). On the
  campaign's first `update_plan`, the player commits in existing prose to two or three
  concrete behavioral anchors and an observable capability-expansion `aim`; successors
  preserve or explicitly revise those anchors (carrying anchors held in `situation` into
  replacement prose and lifecycle summaries, or storing them in `aim` where they persist
  automatically and also seed briefing retrieval). Live evidence, survival and the user's
  objective keep precedence over stated preferences, and abandoned aims and failures stay
  truthful. When revising unfinished work, the player leads with the purpose, available
  means and unmet needs together in the existing item. Reassessment uses current evidence. This adds
  no required item or extra update. Promote anchors to a dedicated bounded `compass` schema field, excluded from
  automatic retrieval ranking, only if live Authentic Campaign evidence shows anchors
  drifting across context cuts in plan prose.

### Binding the ordinary starting build

In either profile, distinguish the default creation screen from what the
player may spend. When the default has no enforced budget, the frozen
brief must name the visible option and supply explicit limits. Preserve
the displayed choices and any uncertainty for review. The
[owner's decision](../decisions/owner-decisions.md#ordinary-survivor)
applies to future starts only.

For the [pinned CDDA release](../../native/upstream.json), `story_teller`
offers only [Survivor on the Points tab](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/src/newcharacter.cpp#L1191-L1216).
The game implements it as Freeform. Put this binding in the fresh
assignment alongside the scenario and profile-specific choices.

> During initial creation, choose **Survivor** on **Points**. The message
> that no point limits are enforced is expected. This choice leaves
> profession open unless the brief specifies one. Keep the four base
> stats at 8 each. Keep the traits and skills supplied by the scenario
> and profession. Add no optional traits, backgrounds or skill levels.
> Inspect the summary before starting. If the required option or build
> cannot be verified, report what is missing and stop before starting.
> This instruction expires at first playable control. On Resume load
> the existing survivor and never create a replacement.

If a brief permits a different allocation, replace the relevant limits
with its explicit bounds. Apply the Benchmark variant rule above. Keep
Authentic choices ordinary and within the stated bounds.

### Choosing the opening setting

For a fresh Authentic Campaign, the [chosen approach](../decisions/owner-decisions.md#expiring-campaign-setting)
is one ordinary setting constraint outside the ongoing objective. It expires
when play opens, at the visible event named in the brief. A cut, handoff
or clean Resume does not renew it. The player chooses and revises later aims. Later owner
preferences and binding challenges remain deferred. This direction leaves
frozen assignments and Benchmark unchanged and authorizes no run.

Before banking long optional work, reconcile actual current inventory and observed
resource dependencies with the full remaining outcome. Separate current visibility,
remembered terrain, historical possession and generic mechanics. A replenishment
candidate or recipe screen is not a demonstrated supply chain: require actual
output, source/storage/fuel coverage and safe access where the outcome depends on
it. Include required startup, midpoint and final cleanup in remaining fit. An early
readiness failure stops its frozen attempt; another attempt needs its own
prospective finite decision and cannot silently renew old authority. In an explicitly
reviewed functional continuation, bounded essential exploration may proceed while
current needs, usable stock and a next-decision/retreat margin support it. A verified
week of supplies is not required before acquisition gameplay; actual output and
coverage remain necessary before banking optional work on that supply.

Prefer one cohesive functional admission and rolling evidence/needs review over
serial short probe–cleanup–amendment–publication cycles. Retire redundant internal
class limits prospectively when their measured cost no longer serves the outcome;
retain every prior limit/result/cost and finite new spending, segment and operational limits.
Never change user guarantees or original whole ceilings through an internal exception.
[Operator permissions](../operator-permissions.md#finite-gameplay-budget-delegation)
owns the standing delegation and its limits. Record finite revised ceilings/
endpoints, reason/forecast and retained costs before input; preserve the effective
final cleanup reserve against both whole and aggregate limits.
Use the [development-first checkpoints](development.md#development-first-delivery) to select
validation timing: frozen finite development runs follow fast/focused checks;
formal acceptance follows reviewed exact-candidate checks under the
[profile policy](ci-profiles.md#protected-ci-profiles). Unchanged-runtime
procedural admissions reuse applicable evidence; they do not trigger another suite
or reviewer. Consolidate publication, review and protected validation for the coherent
outcome. Do not require a new PR per tactical segment. Source/native changes and
held-out assessments retain their declared verification and freeze requirements.
C-REVIEW, C-NATIVE and C-RELEASE own these manual checks.

## Campaign review and finding disposition

Review at planned segment boundaries, handoffs, material failure/unknown stops and
campaign closeout. A stopped attempt gets a concise finding/closure disposition even if it cannot
supply a successful gameplay result; an independent acceptance review waits for
the integration checkpoint unless a concrete risk requires it earlier. List each
finding in the campaign issue or its dated report with what was observed, where in
the evidence, and its disposition. Diagnose missing observations, memory or
retrieval, planning, execution/authority, outcome monitoring and UI separately;
one failure may involve several areas. Record what the owner could not understand
or control, not just what the player failed to accomplish.

Route findings to existing issues first. Create a bounded child only for an actual
unowned gap; do not reopen accepted foundations or add every research program to
the critical path. Mark a finding as fix now, investigate, defer, reject/no change,
or unresolved. A true readiness blocker gets a native GitHub dependency, blocked
label, owner and next action; optional research gets a link and revisit trigger.
Explain how the finding changes the next segment's objective, context, plan or
limits, or why no change is justified. Never renew an attempt or budget silently.

Before adopting an improvement, apply the existing reuse, review, migration and
validation controls. Retest the demonstrated defect and relevant regression cases;
generalized memory/lesson or performance claims also require separate held-out
evidence with source-episode separation. Failed and successful development episodes
remain development data, not fresh tests. In a deciding run, freeze the declared
implementation and reusable lesson/prompt configuration; ordinary observations,
campaign facts and plan corrections may still evolve under its protocol. If a
repair changes the frozen candidate, stop and replan prospectively, retain the old
attempt and declare any new assessment. Never patch away a deciding-run failure.

At closeout, assess the gameplay outcome separately from the improvement findings.
A useful failure review can complete its review task but cannot satisfy successful
survival acceptance. Link accepted changes, unresolved risks and deferred work into
the next campaign brief. A successful run alone does not establish causal benefit,
general reliability or continuous learning. Read-only evidence/area reviews may run
in parallel; shared execution, integration and native validation stay serialized.

Enforce this through the existing Ready/Done and C-REVIEW checks: a campaign cannot
be Ready without its review plan or Done without its outcome and finding dispositions.
The lead verifies issue links/dependencies and the exact evidence; GitHub fields do
not enforce semantic completeness. A step here that cost more than the failures it
caught is reconsidered under the [control rule](../standards/authority.md#control-review).

[Workflow index](../project-management.md).
