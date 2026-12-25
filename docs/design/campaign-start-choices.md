---
owner: lead
status: historical
date: '2026-12-25'
scope: 'Design rationale for one expiring setting constraint and deferred alternatives under #1519'
replacement: docs/workflows/campaign-admission.md
---

# How much of a campaign should the owner choose?

## At a glance

The [owner decision](../decisions/owner-decisions.md#expiring-campaign-setting)
settles the setup choice. The [campaign workflow](../workflows/campaign-admission.md)
records the direction for future briefs. The comparison below remains unapproved.

**Vary the starting situation first. Leave the next goal to the player.**
For a future Authentic Campaign, choose one ordinary starting constraint
such as a wilderness setting and let it expire when play opens. Keep the
objective and the player's freedom to change course. Compare that with
open creation before adding later direction. A difficult start can still
produce familiar, sensible play.

This is a $0 proposal for [#1519](https://github.com/CVX-Hull/enactive/issues/1519).
The [owner's priority](../decisions/owner-decisions.md#player-competence-and-owner-direction)
is competence. No reward for surprise, variety, narrative or obedience.
No audience role, tactical hints, mid-play messages or change to a live
mission, prompt, contract or tool. No campaign or comparison is approved.

## What did the starts change?

The [creation comparison](../acceptance/2026-12-24-player-interface-observations.md#creation-choices)
finds convergence across five open starts. For the relevant three first
admissions I checked the same sealed `story_teller` paragraphs and first
matching delivered creation summaries (v1, v2, v2 in table order).
These are recorded observations, without fresh frame adjudication.

| Start | Creation | Later evidence |
| --- | --- | --- |
| [#1424 Reference][two] | Morgan, Evacuee, Survivor, all four attributes eight | Recovered a coupe, developed tailoring and made a spear. |
| [#1424 Diverse][two] | Rowan, Wilderness, Campground, Bow Hunter | Faced frozen supplies, hunted, processed water in bulk and turned salvaged sheet metal into cooking equipment. |
| [#1461 Reference][one] | Alex, same creation paragraph and same scenario, profession and attribute values as Morgan | Changed the water plan after finding tablets and later dropped an ambulance fallback when a sedan worked. |

Common openings can still lead to adaptation. The two #1424 starts used
the same runtime but changed world seed, scenario, location, profession,
skills and gear together. Diverse also asked for option comparison and an
explicit tradeoff. Time exposed to hazards and opportunities differed.
The later Reference used another revision, with one clean Resume and a
failed second closeout. Neither #1424 frozen overall verdict passed.
Keep both #1461 failed surfaces, its outstanding claim and revoked spending authorization
intact. None of these starts tests a later offer, identifies a motive for
defaults or estimates a causal benefit. All are development evidence.

## What persists?

The [Authentic Campaign profile](../../data/assignments/authentic-campaign-profile.md)
keeps the objective above plans and preferences. Current evidence and
survival outrank a preference. The player chooses behavioral anchors and
an observable capability aim, and can explicitly revise them. A self-chosen
hard line remains revisable. An owner-imposed restriction changes the task.

| Choice | Boundary | What a successor should do |
| --- | --- | --- |
| Setup only | Keep setup outside the ongoing objective. The brief itself must say which ordinary choice to make, what visible event ends setup, that nothing further is owed and which fallback is allowed. For example, require Wilderness if offered, otherwise record unavailability and allow open creation. | Before completion, check the visible stage and continue without repeating uncertain input. Once the accepted start opens, the instruction is spent even if still printed. No obligation to stay there, recover lost equipment or recreate the character. Keep a fallback distinct from a confirmed start. |
| Optional later preference | If ever supported, offer one broad interest such as mobility once per lineage at the planning point below. No route, item, target or deadline. | The player may decline, ignore, adapt, adopt or later abandon it without penalty. Only a goal the player chooses to carry continues. Preserve its origin when interpreting play. |
| Hard challenge | The owner selects its exact scope, duration, exceptions and failure rule before creation. Keep them in the objective through every admission. | Continue the same terms even under pressure. A breach stays a failure. Report impossibility or conflict, never quietly weaken the rule or rewrite intent. Changed terms require a separate agreed objective and fresh comparison lineage. |

A context cut rebuilds the briefing with the continuing assignment and
committed [working state](../contracts/player-host.md#working-state).
A handoff or finish replaces `situation` with the lifecycle summary.
Carry relevant setup evidence, exceptions and live commitments through
that summary when stored there. Preserve or explicitly revise anchors.
A clean Resume is a new admission in the same lineage. Reassess the live
screen and carried plan, without resetting spent setup or reopening a
decline. An unrelated fresh lineage starts from its own brief. A failed
closeout or Emergency Pause supplies no Resume opportunity.

Keep the same objective and any challenge in each successor freeze.
[Package checks](../../tools/campaign_package.py) verify the selected files.
[Resume preparation](../../tools/campaign_resume.py) binds a predecessor
checkpoint and configuration. Neither check establishes equality of
mission prose between admissions. The [Resume notice](../contracts/player-host.md#request-stability-and-tail-notices)
leaves that package's prompt intact. A new package is no permission
to substitute a goal.

### Why defer later direction?

Consider only the first verified clean Resume after completed setup,
during the first planning review after observing the current situation.
Choose the interest and eligibility before play, independent of current
tactics. Skip it if a pressing decision intervenes. No eligible review
means no offer. One presentation consumes the opportunity even if the
actor changes. Silence through that review, interruption, a cut or a
handoff before adoption lets it expire. Never repeat on uncertain delivery,
a retry or a later admission. A player can pursue the same idea independently.

This is a design limit. The [driver](../../tools/campaign_player.py)
repeats assignment text, and each actor's opening notice carries
admission facts before observation and disappears at a cut. Neither
implements that timing or a once-only record. Player prose is revisable
and `aim` influences retrieval. Do not use it as a delivery receipt or
have the curator set goals. Leave the offer absent. Any future proposal
would need separate review of origin, delivery, expiry and continuity
across the host, evidence and spectator, including ambiguous delivery
and cost. Setup alone adds no interactive round trip.

### Does a Mechanitor start mean solo play?

No. Suppose the ordinary creation screen offers a Mechanitor origin.
Confirming that start establishes only origin. Losing the role later
does not undo it. Availability and the events below are hypothetical,
with no claim about a particular installation.

For a separate **no voluntary recruitment** challenge, a possible rule
from first control to the declared end is to forbid choosing to add
another human colonist, including accepting an offer or choosing a
visibly disclosed permanent join. A deliberate breach fails immediately,
even if reversed. A forced join with no choice is recorded and allowed,
with no dismissal duty. Temporary guests, rescue and care are allowed.
A later choice to retain a rescued person permanently counts as joining.
An automatic join after rescue takes the forced exception unless joining
was an explicit consequence of the choice. Machines do not count under
this example. Judge by visible options, outcomes and identities.
Ambiguity leaves compliance unresolved.

That rule allows a larger colony. A strict single-human-roster claim
would instead require one verified founder throughout, with even a
forced second member or founder loss breaking it. Missing roster evidence
leaves it unproven. Neither challenge is proposed for adoption.

## How could we distinguish setup from direction?

1. **Compare openings without later direction.** Within each of several
   preselected world seeds, randomly assign paired fresh lineages before creation
   to open choice or one setting requirement. Keep the rest of the wording identical, including any
   request to compare options. Rotate eligible settings across seeds.
   Use independent new lineages and balance order with repeated pairs.
   If the game cannot reproduce seeds through ordinary setup, use
   randomized independent starts and report the loss of matching.
   Record actual starts and unavailable options. Compare assigned arms
   even when the player freely chooses the required setting. This tests
   a setup policy including downstream choices, not setting alone.
2. **Only separately, compare offering with silence.** Within the same
   initial setting and seed blocks, first establish eligibility after
   clean Resume. Only then randomize independent lineages at the same
   planning boundary to the fixed offer or no offer.
   Match pre-offer opportunity and progress where feasible. Keep the same
   review in both. This estimates the effect among eligible returners only. Report ineligible starts and failed handoffs. Compare
   all assigned lineages, including declines and missed deliveries.
   Acceptors self-select. Do not attribute their outcomes to the offer.
   Keep hard challenges and [Benchmark](../../data/assignments/benchmark-profile.md)
   outside both comparisons.
3. **Match resources and judge later play.** Pin game, difficulty, player
   and curator versions, route, tools, memory policy and initial knowledge.
   Use the existing manifest digests for each admission's `prompt.txt`
   and `context.txt` against the frozen texts for its arm. Treat any
   unplanned mismatch as a deviation. Share no learned state. Match input, call, token, cost and time budgets
   or report imbalances. Freeze equal decision windows after setup or
   the equivalent review, excluding forced opening actions. Report game
   and wall time, early stops and missing windows, including losses.

Use blinded review where feasible of issued views, action receipts and
plan changes. Record where the start or offer reveals the arm.
For comparable visible problems, classify distinct approaches
actually attempted and report their distribution by opportunity, separately
from settings, menu paths and key counts. For example, travel on foot and
recovering a vehicle differ even when the destination agrees. Also report
how often a contradicted plan led to an appropriate revision and visible
recovery, durable capabilities demonstrated per window, survival, setbacks
and time to useful progress. Count owner interventions, forced stops and continuity failures with reasons. Separate
planned offers from overrides. No opportunity means unassessed.

Prefer a setup policy only if it broadens later approaches across seeds
without material loss of useful progress, adaptation or autonomy. Otherwise
keep open creation. Before any deciding study, [freeze and calibrate](../standards/evidence.md)
the rubric, primary contrast, margins, stopping rules, sample size and
uncertainty bounds. Account for repeated observations within lineages and
shared seed blocks. Insufficient exposure or bounds crossing the decision
margins leave the result inconclusive. The smallest owner choice is whether
a future brief should allow one expiring setting constraint. No hard rule
or live preference is needed to make that choice.

[two]: ../acceptance/2026-12-17-multi-start-authentic-campaign-stage2-1424.md
[one]: ../acceptance/2026-12-24-reference-campaign-1461.md
