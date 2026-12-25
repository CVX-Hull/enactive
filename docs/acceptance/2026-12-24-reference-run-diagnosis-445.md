---
owner: lead
status: historical
kind: measurement
date: '2026-12-24'
scope: 'Offline analysis of the #1461 Reference start for #445, covering budget, closeout, knowledge use and cadence'
---

# What stopped the Reference campaign and what the player learned

## At a glance

The player navigated back to its rural base in a working sedan and reported
saving. It ended automation at the title screen. The first session had taken
two further steps to quit the application. **The second session had both
time and money left to try those steps.** The missing exit also prevented
the final curator drain. Its last account of the car still had it moving.

The [independent verdict](2026-12-24-reference-campaign-1461.md) stands.
This retrospective uses one start as development evidence. No new gameplay,
visual image inspection, model inference on game frames or change to spending
authority took place. All times and costs below describe this route and host.

## How much room a longer session would leave

The operator scheduled saves near $5.50 to exercise Resume. The
[shared authorization](../operations/campaign-run.md#spend-envelope) had a
$30 ceiling and a $2.50 reserve inside it. The owner-managed provider credit
limit is a separate backstop. None of these amounts specifies a universal
session length.

The [continuation calculation](../contracts/run-ledger.md#conservative-continuation)
subtracts all conservative charges, twice the largest admission and the remaining
reserve. Before the first admission it uses the largest forecast in place
of actual session history. During play, the
[broker](../../tools/spend_authorization.py) checks each new request against
committed spend, live holds, unresolved exposure and the protected reserve.

| Question | Result for this start |
| --- | --- |
| How did play start? | The $9 forecast left $9.50 of initial headroom after twice the forecast and the reserve. |
| Why was Resume affordable? | The second admission passed with $10.7750 conservative headroom. The player-only figure of $16.8655 omits background and reserve effects. |
| Was there money for another admission? | Arithmetic alone leaves $5.2476 after both. The revoked envelope returns `admit: false` and null conservative headroom. The failed terminal independently rules out continuation. |
| What if the first session were much longer? | Holding the first remaining reserve fixed at $2.4757, a single settled session costing x needs a ceiling of at least 3x + $2.4757 to admit the next one. The break-even first spend is about $9.17 under $30 and $19.17 under a hypothetical $60. |

The sealed `staging/qualification/admit-s01.json` and `admit-s02.json`
record the first two decisions. The revoked result is in `staging/totals.json`.

**Illustrative ceilings.** In an empty envelope with a $2.50 reserve, a
$60 ceiling permits an initial forecast of at most $28.75. A $30 forecast
would fail that check even though the live broker could accommodate $30 in
settled charges. The forecast is a planning input. It does not stop an
admitted session when its running cost reaches the forecast.

| Hypothetical first sitting | Initial minimum, twice forecast plus reserve | Minimum for a subsequent Resume if actual cost equals forecast |
| --- | ---: | ---: |
| $30 | $62.50 | about $92.48 |
| $60 | $122.50 | about $182.48 |

These are arithmetic thresholds assuming the same reserve usage as the
first admission and no outstanding charges. They are neither spending
requests nor evidence that this margin is optimal. Other eligibility
conditions still apply.

The observed all-lane burn was **$4.07 per active wall hour** or **$6.52 per
1,000 completed inputs**, with 21.22% of charges outside the player lane.
The two admissions cost almost the same but the second advanced over four
times as much game time, including an overnight rest. A price alone is a
poor proxy for in-game progress or a safe place to stop.

### Why a cheap ending can still require a substantial reserve

The 15 finishing requests were serial. Their aggregate actual charge was
under $0.05. The last request of the second session alone needed a $0.614
temporary hold. With prior finish debits in the same envelope, the peak
reserve needed for the observed sequence was $0.656324. A $0.50 admission
floor by itself would not guarantee the recorded requests could be dispatched.
The actual reserve was ample. These figures describe the requests that ran,
including an incomplete ending. They do not price an unobserved successful exit.

For future planning, state whether another Resume is needed before choosing
a session target. A continuous endurance observation can use a longer sitting.
Where safe saving is restricted, plan around the next reachable checkpoint
and preserve room for the exit sequence. In a real-time game, also consider
whether the world advances during model calls. These are planning questions
for [#445](https://github.com/CVX-Hull/enactive/issues/445). No second game was tested.

## Where the endings diverged

Both admissions used the same assignment and both stop requests superseded
one unsent call. The host refused those calls without dispatch. The player
continued to receive input results. The first session had the same refusal
and closed cleanly.

| Evidence | First admission | Second admission |
| --- | --- | --- |
| Operator request to receipt, from a 600 s grace period | 32.94 s | 31.54 s |
| Save and Quit requests | 954–955 | 935–936 |
| What followed | 956–957 attempted application exit. Final quit delivery remained unknown. | 937 retrieved the creation summary. 938 finished and explicitly reported no application exit request. |
| Custody and curator | Normal exit verified. Drain completed through 872. | Normal exit check failed. The runner ended at 817 of 837 settled operations. |

The [guide](../player-guide.md) distinguishes returning to a menu from
application exit and warns about forced cleanup in a finite run. The
[frozen assignment](../../data/evidence/post-1442-val-ref-1461-r1-d8ce5f45-s02.sha256)
calls the campaign continuous and asks for ordinary save and exit controls.
The [finish tool](../../tools/player_host/host.mjs) accepts an actor's claim
and marks persistence and native exit unverified. [Custody](../../tools/campaign_run.py)
and [supervision](../../tools/campaign_supervision.py) then check the process
outcome and eligibility for drain. This is consistent with a player stopping
one step too early. The trace cannot establish what caused the choice.

The last curated position, `church-sedan-eastbound-road-bend-sighting`, has
the sedan moving east at 10:18:39. The final board, revision 122, puts it
parked at the house at 10:19:40 with the engine off and 19% fuel. Operations
818–837 include the end of the drive, shutdown and save. The active claim
still points back to the first checkpoint. No second reload was attempted.

## What the memory system retained

- **The knowledge version advanced during drain.** The last delivery to the
  first actor was v25. Version 27 became available after that actor ended
  and covered step 872. The next opening carried v27, with 149 facts and
  13 articles. The [stitcher](../../harness/evaluation/core/lineage.py)
  correctly reports unequal delivered versions. This comparison alone cannot
  establish loss or full semantic continuity.
- **A correction reached the article but left a competing search result.**
  In the first session the player read a vehicle sighting at request 635,
  approached the barn, examined the doorway and challenged that sighting
  at 651–652. The v18 correction identifies a refrigerator at that tile.
  The resumed article uses the correction. The v11 sighting remained active,
  unflagged and connected by `see_also`, with an empty `contradicted_by`.
  In the second session, search 777 returned the older vehicle sighting
  fifth and the refrigerator seventh. Both were visible. Different
  observation times leave room for other explanations. There is no evidence
  of a second wasted trip or a general spatial-reference defect.
- **The player recovered from a retrieval miss.** The two sessions issued
  54 searches and 41 reads. Two searches returned no hits. One read returned
  no records at second-session request 668. At 669 a revised identifier
  returned the barn route, followed by an overmap check. At 929–930 the
  player found the earlier stationary engine test before using the controls.
  Sequence shows access, without establishing causal benefit.
- **The player underestimated an optional activity.** First-session requests
  537–540 show an effort to conserve battery, then a deliberate short morale
  break. Revision 42 records that all 35 remaining phone charges were used
  while focus rose from 14 to 42. A separate flashlight remained. Hint
  resolution v16 incorporated this observation. The runner logs contain
  nine rows across sessions but only five distinct hint IDs, four incorporated
  and one deferred. Counting each session's repeated history overstates feedback.

The [endurance reader](../contracts/measurement-tools.md#endurance-evaluation-endurance-eval5)
reports 2,830 repeated omissions of 163 distinct facts from full briefing
exposure. It found 116 in-epoch discoveries, 108 before a subsequent decision.
A fact can be irrelevant, accessible through a pointer or shown later. These
counts do not measure forgotten goals or a failure rate.

## Where the time and money went

| Recorded interval or charge | First admission | Second admission |
| --- | ---: | ---: |
| Foreground request time / receipt wall time | 89.63% | 87.83% |
| Request p50 / p95 / p99, seconds | 4.39 / 7.67 / 10.04 | 4.36 / 7.34 / 10.02 |
| Ten slowest requests / total request time | 2.62% | 2.83% |
| Median request seconds when calling input / updating the plan | 4.29 / 7.18 | 4.25 / 7.14 |

Across the start, foreground request intervals accounted for 88.74% of active
wall time and computer-input tool intervals for 10.46%. Treat these as
instrumented intervals, including service and transport where applicable.
Investigating the common request path has more potential than eliminating
only the longest waits. The record does not isolate provider inference time.

Cache reads and writes together account for 85.45% of configured player cost.
Requests coinciding with 41 applied cuts account for 11.93% of player cost.
Those groups overlap. The latter includes ordinary work on those requests,
so it is not a savings estimate. The zero mid-window eviction count in the
original record concerns a different event.

Of 1,707 completed inputs, 1,149 carried multiple non-wait actions and 26
carried only waits. Eight consecutive identical up-arrow inputs at operations
366–373 in the first admission span combat with changing circumstances.
Requests 388–396 describe the approach, a grab, a bite and a kill.
Repeated keys alone do not justify more aggressive batching. A changed frame
alone does not establish useful progress.

## Reproduction and limits

Use the [session manifests](2026-12-24-reference-campaign-1461.md#reference-cadence-for-164),
the [campaign manifest](../../data/evidence/post-1442-val-ref-1461-r1-d8ce5f45-campaign.sha256)
and the [run ledger](../../data/evaluation/runs.jsonl). The
[one-off calculation](../../data/evidence/reference-run-diagnosis-445-7cd9b99c.sha256)
reads text and immutable SQLite only. From the repository root run

```sh
python .runtime/evidence/reference-run-diagnosis-445-7cd9b99c/measure.py .runtime/evidence/post-1442-val-ref-1461-r1-d8ce5f45
```

The calculation sums settled holds by lane, divides charges by summed receipt
time or completed inputs and checks configured player cost against settlements.
Peak reserve is the maximum prior finish debits plus the current finish hold.
Reconstructed headroom omits the independent authorization and lifecycle gates.
Match host request starts and completions by request ID and tool start and
result by call ID. Percentiles use median and nearest rank for the upper tail.
Request numbers above refer to `actors/actor-1/host.jsonl` within each
session. Board revisions are in `working-state-commits/`. The gameplay
and memory findings use recorded reports and curated claims. They do not
independently establish the contents of the underlying frames.
