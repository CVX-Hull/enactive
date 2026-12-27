---
owner: lead
status: historical
kind: measurement
date: '2026-12-27'
scope: 'Unfinished goals, time to effects and recorded Watch across four exposed reloads (#1622)'
---

# What did the player pick up again after loading?

## At a glance

**Each survivor acted on the carried goal and made at least partial
progress.** The Benchmark player continued a house search and checked
water. In the Authentic histories a manual proved useful, a retreat
resumed despite an interruption, and a second attempt at boiling added
to the water reserve. A threat returned and one player corrected a
premature claim of completion.

**Keep one question for possible future play.** When the player closes
or replaces the interrupted goal, can we see what happened to the
unfinished requirement? Look for a visible result or an explicit,
evidence-backed reason to change course that accounts for what remains.
A silent switch or unsupported closure with opportunity would count
against it. Missing evidence or opportunity would leave it open.

These cases show why that distinction matters. They cannot establish
reliability, a memory benefit or a useful-decision rate. No reproducible
discrepancy here warrants engineering. No owner decision is needed.
The [one-off approval](../decisions/owner-decisions-archive.md#unfinished-goals-after-reload)
ends with this review. No preparation, implementation or new play.

## How to select and judge a reload

At `e0580cf0477fc5264939ba1d7a03838c2cf06b33` use the
[sealed index](../../data/evidence/index.json) and its SHA-256 manifests
for #1589, #1461, #1548 and #1558, each s01, s02 and campaign plus
evaluators or review where present. Use the run ledger, existing timing
joins, retained PNGs and recorded Watch at that commit. These exposed
histories include known examples. Describe each lineage separately.
No holdout, pooling, causal estimate, performance comparison or new test.

Before reading Resume for this analysis, lock the sole active item in
the last committed plan before the opening finish request. Check the
preceding aim, actions, visible state and any change through save.
Keep missing, already finished, conflicting or ambiguous targets as such.
Never promote a parked item or later success. Compare the carried plan
separately. Follow the item through its first disposition and check later
reversals through the Resume finish request. Exclude finish inputs and
straddling work from credit. Stop unresolved endpoints at the last
observed eligible return, without imputing times.

Count continuation only when intent and a visible result advance that
item, including a concrete prerequisite or resolving a specific outstanding
survey question. Distinguish attempts, partial progress and completion.
Plan edits, reload, generic reorientation, menus alone and elapsed time
earn nothing. For revision or abandonment require an identifiable obstacle,
new information or competing need and a matching decision. Report
unexplained switches separately. Call repeated setup avoidable only with
the same known state, no intervening reason to check and no new result.
Retain corrections, contrary evidence, lack of opportunity and uncertainty.

Measure wall seconds from first Resume foreground request through first
returned playable frame, then to first goal-directed consequential input
(tool start) and first returned frame showing progress. Keep failed attempts
and distinguish the first other game change if earlier. Report end-to-end
and separate loading, checks, corrections and repeats by purpose. Within
each span intersect foreground request-to-response intervals, including
retries. Do not add those waits twice. Preserve null game clocks. Check
Watch at the opening interruption, reload and consequence or censor,
comparing displayed image, intent and plan to evidence available then.
Report gaps and stale or future information. Infer no live or human result.

Recommend engineering only for a reproducible, consequential discrepancy
with a specific remedy. Consult #457 and #1569 only for a new independent
actionable memory conflict. Otherwise pose a prospective question only if
a linked effect and a discriminating alternative are observable. If neither
condition holds, report insufficient evidence. Preserve prior verdicts.
No further action follows automatically.

## What remained at interruption

A and B denote opening and Resume operation sequence. v denotes plan
revision. These are the selections from A, before examining B here.

- **Benchmark #1589, v58 p11.** Scout the western building for food
  and check treated water. Food is already in hand at A985 (cheese,
  pudding and lemonade). Still thirsty. The book search at A986–987
  is a diversion. Look for a further food survey or the outstanding
  check of purification, not another credit for those pickups.
- **Authentic #1461, v66 p20.** Assess the house as a base and identify
  useful manuals and practical crafts. Already searched. The last
  concrete thread is how to supply a bow. A861 shows missing stick or
  plank and cordage alternatives, A868 a long-string recipe with red
  materials. Require a new finding or step on the unfinished assessment,
  not just reopening crafting. Making a bow was not the stated goal.
- **Authentic #1548, v31 p3.** Actor 2 is withdrawing west toward camp,
  monitoring a soldier and stamina before investigating water. The
  soldier can see the survivor at 44 east at A597. Two moves later
  the threat still shows east at A599. Look for further withdrawal,
  not just identifying the forest.
- **Authentic #1558, v31 p9.** Eat and drink, then secure evening
  provisions at camp. The immediate needs were addressed. The bottle
  filled at A483 holds murky water. A495 shows failed examination and
  A497 shows the survivor, no confirmed salsify harvest. Look for a
  step toward additional food or usable water, not a need recheck.

## What the next decisions changed

The final opening revisions v59, v67, v32 and v32 respectively retain
those items. Each final state digest matches the bytes of its B opening
plan. The playable views match the outgoing scenes and clocks. Those
checks establish carry. The actions below are the evidence for use.

### Wilderness Benchmark #1589

**Continued, with some backtracking.** A973 already showed one water
purifying. The open question is whether it is ready yet. v59 calls for
more exploration and caution after vomiting. At B6 the old pickup log is
still on screen. B7–9 confirm nausea. B10 starts the route out of the
kitchen. B11–12 revisit the dining area and list four objects already
visible in A967. The route leads to other rooms, so the movement has a
purpose even though that list adds little. The northern door proves
locked at B14. B17 opens a different door and B18 shows new supplies
including books, with no food apparent on that list.

After reading, B24 no longer shows nausea. B25 still shows one water
purifying, B26 shows a drink of lemonade and thirst clears. The
consumption list alone cannot show what the player noticed. Request 22
had sought the treatment history, and v61 explicitly records the still
purifying bottle, closes p11 and opens p12 for reliable purification.
B34 also showed another water source. Evidence supports checking the
water. It does not show that this bottle became drinkable. The later
craft at B368 belongs to separate work.

### Authentic Reference #1461

**Continued by testing a known option.** B6 checks the survivor.
B7 repeats the manual list from A843. B8 offers reading choices. These
are also the path to using the book. At B9 the log reports reading
finished and 5% archery learning. That demonstrates practical value to
the assessment, without a level gain or a solution to the cordage problem.
B10–11 revisit the bow recipe. The missing materials agree with A861.
The saved situation in v67 did not specify the recipe, and the player
has just read a chapter. Rechecking feasibility is understandable.

At v69 the player closes p20 and turns the specific gap into p21.
B51 shows a long string picked up after taking down curtains. B69 shows
two strings and wood available with Shane's recipe. These later steps
corroborate the thread. They cannot make the first inspection novel or
prove the house safe.

### Authentic Wilderness #1548

**Continued, then revised for danger.** B6 tries west. Safe mode flags
the soldier 44 east and the scene stays put. B7 acknowledges that enemy,
B8 moves west. The tree and shrub shift east relative to the survivor.
This is progress along the route, with no demonstrated gain in separation.
At B92 the soldier can see the survivor at 43 east and is faster. v36
changes the priority to breaking pursuit away from camp. At B107 the
soldier is visible at 38 east. Repeated checks track a changing threat.

B345 has no enemy on the sidebar. v46 closes p3 and opens a water
survey, explicitly allowing for renewed pursuit. v47 returns to retreat
under p5. At B350 a faster soldier can see the survivor at 24 southeast.
The diversion is justified. The closure cannot establish lasting escape
or safe arrival at camp.

### Authentic Wilderness #1558

**Partial recovery, with a misleading closure.** At B6 a food check
moves onto a hydrangea with another failed examination. A113 shows
the same pattern by the same landmarks hours earlier. Treat this as
repeated effort with uncertain avoidability. After the map at B7, B8–9
move west toward camp. B10 still shows two clean and two murky portions.
B12 reaches camp. The jug recheck at B14 finds oil, as in A36, now
without the frozen label. Request 12 had retrieved the frozen observation.
The current state matters. Neither inspection added provisions.

B25 identifies fresh but unsafe water. The player replaces the murky
contents and fills the bottle at B31. B78 reports no suitable container
for hot clean water. B81 records a craft after the decision to pour it
away. Do not count that portion as stored. v37 prioritizes the container
problem. B112 shows two clean portions plus a hot clean one in a second
bottle. That is tangible progress. B127 again shows no successful
examination by the salsify. v40 closes the rewritten p9 and opens p10.
The very next request (147) sends a correction that food and shelter
still need assessment. The hint acknowledges the gap. Its durable effect
is unknown.

The reassessment does happen. B161 lists burdock, cattail stalks and
three clean water portions. Still chilly after waiting by the fire at
B166, the survivor sets off for enclosed shelter at B167. v44 explains
the change of destination. B181 shows entry and B187 shows comfortable
status after a blanket and another wait. The player had grounds to give
up staying at camp. The original evening reserve there remains only
partly demonstrated.

No sampled repeat clearly meets all three avoidability conditions.
No new actionable conflict between retrieved evidence and a decision
emerged. Leave #457 and #1569 parked.

## Seconds to a visible consequence

Start at B request 1, excluding supervisor startup and time between
sittings. Load ends at the first playable return. Count the first
goal-directed attempt, even when blocked. For the effect count the
first visible advance, including movement on a purposeful route. The
last two columns subtract load. Wait is foreground response time
**inside** each interval. These are host clocks, not display latency.

| Case | Load end B · seconds / wait | Attempt B · start | Advance B · return | Start after load | Return after load / wait |
| --- | ---: | ---: | ---: | ---: | ---: |
| Benchmark #1589 | 6 · 18.771 / 10.109 | 10 · 36.999 | 10 · 37.453 | 18.228 | 18.682 / 16.962 |
| Authentic #1461 | 5 · 20.781 / 12.718 | 9 · 34.017 | 9 · 35.777 | 13.236 | 14.996 / 12.004 |
| Authentic #1548 | 5 · 17.015 / 8.622 | 6 · 23.202 | 8 · 28.615 | 6.187 | 11.600 / 10.047 |
| Authentic #1558 | 5 · 16.656 / 8.368 | 6 · 23.225 | 8 · 31.084 | 6.569 | 14.428 / 12.644 |

The following splits use successive returns, including intervening plan
work and gaps. Pairs are wall / response seconds. Each reload includes
six seconds of requested waits. The balance outside response includes
tool time and gaps. It cannot all be assigned to loading the game.

- **#1589.** Plan and condition checks through B9 took 12.118 / 10.876,
  then the first move 6.564 / 6.086. The overlapping list at B12 took
  2.245 / 1.793 from B11. From request 1 the lock was visible at
  51.265, new room contents at 69.532 and water status at 102.991.
- **#1461.** Condition check 3.896 / 3.517, repeated list 3.145 / 2.735,
  choice prompt 3.769 / 3.357, reading 4.186 / 2.395. The later bow
  recheck B10–11 took 5.545 / 4.799 from B9. The string pickup took
  263.680 from request 1.
- **#1548.** Through the blocked step 6.785 / 6.135, warning response
  2.136 / 1.696, successful retry 2.679 / 2.216. B6–7 kept the clock
  at 08:31:36. The effective input started at 28.178 from request 1.
- **#1558.** Through the repeated bush check 7.052 / 6.501, map
  2.763 / 2.350, westward movement 4.613 / 3.793. The failed check
  itself changed position at 23.708. Travel started at 30.279. From
  request 1 the campsite label appeared at B9 by 35.551, the chair
  crossing at B12 by 62.839, fresh water at 141.584,
  and the bottled gain at 629.772. From B81 through B112 recovery
  including fuel and equipment took 167.853 / 143.187.

The first advances change the readable game clock from load by 1,
1,203, 1 and 14 seconds respectively. All pre-playable clocks are null,
as are #1589 B12, B18 and B25, #1461 B7–8 and B10–11 and #1558 B7,
B10, B14, B25 and B112. Use wall times there. No first advance was
censored. Last full computer returns before finish were B1261, B832,
B821 and B578. Keep unresolved requirements open at those boundaries.

## What recorded Watch lets an observer establish

At all 50 sampled positions the painted pixels, exact step intent,
settled revision, active text, situation and selected plan digest
matched the source. **Use the exact numbered card.** At 19 positions
another highlighted card marked “on screen” shared the picture. The
feed can show later decisions. They did not produce those pixels.

| Case | Opening A and Resume B samples | What was knowable at that point |
| --- | --- | --- |
| Benchmark #1589 | A985, 987 · B6, 9–12, 14, 17–18, 24–25, 44–45 | B6 is a loading wait with v59 and the old pickup log. The additional plan action comes later. B25 shows the water label. B44 still has v60 and B45 has the new purification goal. |
| Authentic #1461 | A843, 868 · B5, 7–9, 11, 17–18, 51, 69 | The v68 situation still describes the title screen at B5 even though the house is visible. That is the actual last plan until after B17. B9 shows learning. B18 carries the gathering goal. |
| Authentic #1548 | A597, 599 · B5–8, 92, 345–346, 350 | The westward intent at B6 could fool a reader who missed the warning. B345 still has the retreat plan v45. The switch to water is visible at B346. B350 contradicts lasting safety. |
| Authentic #1558 | A495, 497 · B5–8, 10, 12, 14, 25, 31, 81, 112, 127–128 | B81 alone cannot establish storage. B112 shows the inventory. B127 has v39. The closure and correction cards attached to it are later. B128 has v40. |

A first read as soon as the frame, story and active row appeared caught
older active text at 15 of the initial 42 positions. For example, #1589
B45 named revision 61 but qualified the bytes as unverified and identified
r59 as the verified plan. The dock showed the old survey. On a second
pass allowing 350 ms for the earlier page, the mismatch cleared. This
interval is a sampling choice, not a promised bound. The
[dock](../../web/app/watch.js) asks for the page through the painted
frame's wall time. The [plan reader](../../web/app/records.js) can also
be focused manually. Leave it following the frame. A labelled fallback,
a player's stale situation and a wrong settled projection are distinct.
No persistent disagreement found. This says nothing about live parity,
Pause, human comprehension or whether anyone noticed the qualification.

## Reproduction and scope

On macOS the SHA-256 of each frozen section, from its heading through
its last line including the final LF but excluding the blank separator,
was recorded locally in order. The rule preceded scoring. The selections
preceded the B pass. Prior published examples were known.

- “How to select and judge a reload” —
  `1e18ae4842700bf39318d6c1954791b2098fbb0f57f70d826499435507925dc0`
- “What remained at interruption” —
  `8a10a7a920e2a9ae4ec51b593f58a53ebf3807f88de8cab94f0461e09cfc3f6d`

One-off local reads with the project Python and Chromium. No evaluator,
simulation or statistical test. All 15 named bundles passed
`tools.evidence.verify` with `full=True`, `expected=True` and those studies
only. Keep them sealed under the existing [retention policy](../operations/evidence-cleanup.md).
Use [runs](../../data/evaluation/runs.jsonl) for source and session.

1. Read each actor's [host events](../../harness/evaluation/core/sources.py)
   with `read_host`. Order working-state commits by ordinal, compare
   `wall_time` with `finish-up-request.json`'s `observed_at`, and read
   `working-state-commits/v<ordinal>.json`. Include cuts and the recovered
   opening in #1548. Compare the final `state_sha256` to SHA-256 of
   B's `working-state.json`. Check changes of item, closure and later
   reversals against intents and retained frames.
2. Use immutable, read-only `6-cdda-3.sqlite3` steps in #1589 review
   live-eval, #1461 campaign staging and the two evaluators bundles.
   Match completed computer results by session, sequence, operation,
   source ID and PNG SHA-256. The #1589 first and second review joins
   matched request and capture on all 970 and 1,255 selected inputs.
   As in [#1612](2026-12-27-wilderness-travel-and-response-1612.md#reproduction-and-decision),
   pair requests by attempt ID and tool starts and results by call ID
   within actor. Round wall endpoints to milliseconds, intersect disjoint
   request-start to response-complete spans with each interval and sum.
   Use `steps.game_time` only where present. Check the first in-play
   return against the preceding loading image.
3. Use the [recorded browser entry](../operations/start-observe.md#recorded-browser-entry)
   with session-named local copies of those databases and the evidence
   directory as package parent. Open `#watch?run=<session>&step=<seq>`.
   In Puppeteer compare the feed source and SHA-256 of canvas RGBA with
   the PNG composited over black. Match the highlighted exact card to
   input intent and the dock to the latest commit through `steps.wall`
   or opening state. Expand Inspect plan snapshots to check situation,
   as-of label and verified digest. After the initial read and settled
   pass, repeat with the snapshot open and include eight more checks
   (#1589 B14, 17–18, 24, #1461 B51 and #1558 B10, 12, 31). The extra
   checks follow the same transitions. No change to selection or scoring.

Keep the [#1619 no-go](2026-12-27-later-date-reuse-feasibility-1619.md)
and original first-output, later-date, 36-hour benchmark. The
[#1589 verdicts](2026-12-27-wilderness-benchmark-1589.md#verdicts-from-one-start)
remain gameplay censored, operations passed, cadence measured, both
spectator samples passed and cost bounded but incomplete. Preserve the
[#1461](2026-12-24-reference-campaign-1461.md) closeout, coverage and
receipt failures, [#1548](2026-12-25-cdda-wilderness-clean-reload-campaign-1548.md)
anchor and packaging failures and stop deviations, and
[#1558](2026-12-26-cdda-wilderness-clean-reload-campaign-1558.md)
as adjudicated. No spending, provider evaluation, billing lookup,
raw export, native probe or change to production. #1607 stays deferred.
