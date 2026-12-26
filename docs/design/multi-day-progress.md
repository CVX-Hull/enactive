---
owner: lead
status: proposed
review_trigger: Owner considers a longer default-stat start or the assignment, cost basis or continuation gate changes
scope: 'One default-stat start testing next-day reuse of player-chosen work (#1570)'
---

# Can the player use yesterday's work?

## At a glance

One bounded start is worth considering if the decision is whether to
replicate a visible chain of self-directed work. The [offline cases](../acceptance/2026-12-26-commitment-reuse-1570.md)
include selected next-day skill use. Whether the first eligible project
will yield that result remains open. Hold replication until the first result. The forecast is about $17 settled with
a proposed $40 ceiling for the core. The [preparation decision](../decisions/owner-decisions-archive.md#prepare-default-wilderness-benchmark)
covered [offline checks and pricing](../acceptance/2026-12-26-wilderness-benchmark-feasibility-1588.md) at $0.
Resolve player price coverage and finish reserve fit before considering funding.
No live package, provider calls, spending or gameplay are authorized.

## One world and one question

Use the [Benchmark profile](../../data/assignments/benchmark-profile.md)
because it fixes default stats. Keep the [Authentic profile](../workflows/campaign-admission.md)
and its player-selected build separate. Propose one fresh unseen world,
default rules, ordinary non-Freeform creation, 8/8/8/8, default Survivor
profession and no discretionary skill, stat or trait changes. Use Wilderness
as the sole opening setting. Verify compatibility at freeze. If unavailable,
stop without substitution. At the first visible controllable world view the
setting expires permanently. No later preferences, assigned tactics, reward
changes or renewal at a cut, handoff or Resume. The objective leaves what to
pursue and revise to the player. Keep scoring outside player and curator.

Follow the first player-chosen commitment to acquire, make or improve
something for later use after setup, in order of plan revision and
item position. Include every later disposition, even
if the player changes aim. Record other projects separately. No replacement
of a failed first case by a better example. Apply the
[observer rubric](../acceptance/2026-12-26-commitment-reuse-1570.md#the-test-before-pricing)
to visible evidence with a clean independent read at closeout. This limits
selection bias and false credit (R-FALSE-CLAIM) at the cost of following
one full chain plus checks of contrary cases.

| Verdict | What would settle it |
| --- | --- |
| Gameplay | Reach 36 elapsed game hours on one survivor and show the first commitment producing a resource or skill that is used for a distinct visible consequence on a later game date after a cut or Resume. Record justified revision, abandonment, recovery, loss and repeated setup separately. Waiting alone never passes. |
| Operations | Visible build and rating evidence, normal stop and sealed custody, verified save, same survivor and clock on the one clean Resume, confirmed drain and matching frozen publication, final evidence package and no unaccounted input. Wrong setup, failed closeout or identity mismatch fails its lane. |
| Cadence | Report the [seven measures](../acceptance/2026-12-26-visible-progress-1568.md#recomputing-the-seven-measures), timings of cited effects and exclusions. Missing data stays incomplete. No useful-rate threshold. |
| Cost | Reconcile all lanes, holds, unresolved exposure, key delta and final revocation. Report actual charges separately. Unbounded or unexplained charges block continuation. |
| Spectator | Apply C-SPECTATOR and the frozen probe on each admission, including visible operation and independent Pause availability. A failed sample fails its lane. Sampling cannot establish continuous parity or enjoyment. |

Score through the first verified game clock observation at or beyond
36 elapsed hours, inclusive. Count no later effects. Exclude finish-up
and any reload-only check, even if the clock advances during either.
If a gap spans the deadline and the order of events matters, mark it
unknown. Death before the endpoint is gameplay failure. With adequate coverage through
36 hours, no qualifying chain is a negative result even after sensible
abandonment or no opportunity. Tag the latter separately. Missing essential
evidence, ambiguous linkage, or an earlier operational, time or money stop
censors the unresolved question. Retain known failures even if another
lane is censored. Use finalized [clock and continuity evidence](../contracts/evaluation-record.md)
and inspect the date transition. No second life, restart, extra sitting
or extension to rescue a miss.

A positive, operationally sound example justifies considering one independent
repeat. A negative calls for inspecting the first broken link. A censored
result calls for resolving the limiting factor before another decision.
Keep separate worlds, survivors, knowledge and authorizations. Report
both starts separately before any breadth discussion. Even two successes
cannot identify a learning effect or a population rate.

## Fit and cost

Assume the [Wilderness route and accounting basis](../acceptance/2026-12-26-cdda-wilderness-clean-reload-campaign-1558.md)
at its observed prices, subject to a new freeze. These are historical-rate
scenarios. Use a fresh opening and at most one clean Resume. Request
finish-up at the first of 120 wall minutes per sitting, $11 session
commitment across both lanes, 1,200 seconds before the fixed eight-hour
expiry, storage pressure or 36 elapsed game hours as observed by the
operator, regardless of outcome. Keep the existing
600-second grace, 420-second drain and quiescence. A transient hold can
trigger early and finishing can add charges. Preserve Emergency Pause.
An early target in the opening still requires a clean reload check if
admissible, then finish immediately. Otherwise mark that check unexercised.

A one-off projection divides four hours by summed receipt hours in
[runs](../../data/evaluation/runs.jsonl) and scales the corresponding
[final game hours](../../data/evaluation/run-metrics.jsonl) and all-lane
settlements. For #1558, sum settled amounts in the sealed campaign ledger's
holds. For #1461 and #1548 use the [freeze cost anchors](../acceptance/2026-12-25-cdda-wilderness-clean-reload-freeze-and-pricing-1558.md).
The #1558 pace gives 47.8 game hours and $16.53, #1461 gives 38.5 and
$16.29, #1548 gives just 4.0 and $15.14 before unresolved exposure.
These are stress cases, with different builds and events. Clock speed,
safety and spend per hour need not persist.

For each start separately, forecast $12 as the largest admission, allowing
room above the roughly $8.27 per sitting implied by #1558. Plan a $40 study
and equal rolling ceiling including $3 for finish-up. Optional independent
replication in a separate study adds about $17 expected and a proposed $40
ceiling, or about $34 and $80 combined. No pooling or rollover.

Apply [ledger admission](../../tools/run_ledger.py) and the
[broker rules](../operations/campaign-run.md#spend-authorization).
Before any admission, the receipt-only margin is $40 − 2 × $12 = $16.
Protecting the $3 reserve leaves $13 conservative headroom.
After one sitting replace the forecast by actual all-lane conservative
cost A, including receipt floors and unresolved exposure. Subtract A,
twice A and remaining reserve R from $40. The examples assume that other entry conditions hold.

| First sitting | R | Resume margin | Arithmetic decision |
| --- | ---: | ---: | --- |
| $8 settled including $0.10 finishing, no exposure | $2.90 | $13.10 | Fits |
| $12 including non-finish `missing_usage` exposure, full reserve | $3 | $1 | Fits |
| $12 settled plus $1 non-finish `missing_usage` exposure | $3 | −$2 | Stop |
| Any `held` or `dispatched` row | Any | Unavailable | Stop |

The first example leaves $32 of the ceiling, of which $2.90 remains
protected. The $13.10 entry margin does not allocate the next sitting.
Require the study rule and explicit conservative admission, verified
bindings, no active holds, more than 9,000 seconds
left before Resume and reserve at least the larger of $1 and prior
finish spend. Stop on a failed gate. The owner controls the separate
provider hard cap.

## Before a future freeze

No live fix follows from the rubric. Use the current finalized clock and
publication checks. Recheck prompt and binding under C-LLM-SURFACES,
prices, context and storage fit, retained-bundle evaluation and
[admission requirements](../workflows/campaign-admission.md).
The six prior admissions project roughly 1,380–1,410 foreground attempts
per two hours from ledger attempts and receipt seconds. At #1558's
ratio of captures to attempts that is about 1,260 captures per sitting.
The six sealed session stores average 132–207 KiB per capture by
`sum(sources.bytes) / count(*)`. Allow for automatic records, cuts,
retries and larger images. At 250 KiB
per frame two such sittings use about 615 MiB for one PNG copy. Budget
multiple copies, saves, journals, evaluator stores and the finish margin.
Keep all frames, check at least 10 GiB free and reforecast at Resume.
Verify the 59-image projection, 60k/20k cuts, 32,768-token reserve and
growing plan, knowledge, source index and trace sizes against actual
reader and package limits. Stop on an unsupported capacity assumption.

Before play, require separately approved scope, finite allowance, fresh
freeze, reviewed exact source, matching native adapter, pipeline and
lock qualification, Chromium/Seatbelt rehearsal and a working independent
Pause. Resolve any reproduced production issue first. Retain negative
receipts and seal the evidence. Nothing here reopens a prior authorization.
