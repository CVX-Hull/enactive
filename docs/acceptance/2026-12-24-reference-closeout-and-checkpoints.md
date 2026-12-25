---
owner: lead
status: historical
kind: study
date: '2026-12-24'
scope: 'Offline closeout disposition (#1507), checkpoint economics (#1506) and prospective spectator receipt check (#1509) on the sealed Reference start'
---

# When to stop a campaign and what permits another sitting

## At a glance

Prefer one longer sitting when the question is endurance. Schedule an early
checkpoint when the question requires a reload. Even a cheap, timely save
can leave the lineage locked. In CDDA the player needs to attempt **application
exit after returning to the title screen** while it still has usable control.

The [Reference verdict](2026-12-24-reference-campaign-1461.md) stands, including
the failed curator and spectator criteria. This review extends the
[run diagnosis](2026-12-24-reference-run-diagnosis-445.md) using the sealed
`post-1442-val-ref-1461-r1-d8ce5f45-{s01,s02,campaign}` packages under
`.runtime/evidence/`. It informs the [second-game comparison](../design/second-game-feasibility.md)
and changes no prompt, enforcement, claim, save or approval.

## What the player was asked to finish (#1507)

Both `prompt.txt` files assign an ongoing objective across sessions. At a valid
stop, time and control permitting, the player must capture identity, clock and
a persisted detail, use ordinary save and exit controls, then report. The
[guide](../player-guide.md) separates menu return, process exit, fencing input
and ending automation. The [host](../../tools/player_host/host.mjs) puts the
same obligation in control, refusal and reminder text. Read `tool-refused`,
`tail-notice`, `tool-start`, `tool-result`, `player-finish` and `settled` by
request in each `actors/actor-1/host.jsonl`.

| First | Second | Evidence |
| --- | --- | --- |
| 952 | 931 | An orderly stop superseded one unsent input in each. Both show `dispatched: false`, `undelivered`. |
| 953 | 932–934 | The first notice in each range says “Follow your frozen assignment's ending actions when authority and time permit”, then names `external_stop_complete` and the control ID. Tools remain available subject to other gates. Handoff closes. First player checks identity. Second inspects controls, stops driving and checks identity. |
| 954–955 | 935–936 | Request and confirm Save and Quit. The reported title screen supports a menu return. Only the first save has successor reload evidence. |
| 956–958 | No counterpart | First requests application exit, confirms, then collects the original unknown operation without replay. |
| 959–960 | 937–938 | Both retrieve the creation summary and finish. Second explicitly says “Native application exit was not requested”. |

The finish tool warns that an open game forces cleanup. It accepts a
control-bound player claim with persistence and exit unverified. Both actors
settled successfully. In [#1221](https://github.com/CVX-Hull/enactive/issues/1221)
the actor finished immediately after refusal amid conflicting stop instructions.
Here both continued using input. Neither the common refusal nor exhausted grace
explains the divergence. The evidence cannot identify why the second player
considered the ending sufficient.

**Disposition.** For the next CDDA assignment that requires clean Resume,
replace its ambiguous “save and exit” clause in that assignment alone. Suggested
meaning for review before any new freeze:

> The campaign continues across application launches. If Save and Quit returns
> to the title screen, the application is still open. While time and control
> permit, request normal application exit and handle any confirmation before
> reporting. Collect uncertain input by its original ID, never repeat it. If
> blocked, report the last observation and what remains unknown.

Keep interpretation and choice of controls with the player. No generic menu
detector, forced keys, automatic retry or stronger finish claim. Offline checks
cannot establish that the clarification improves behavior. A separately
authorized fresh run would need to observe exit, tail coverage and a matching
reload, including failures.

### What the operator can establish

Read `receipt.json` custody and seal alongside `driver.json`,
`watch-terminal.json`, `curator-runner/status.json` and the campaign
`lineage/head.json`. Both receipts verify host quiescence, revoked input,
native absence and sealed stores. Absence after cleanup alone cannot establish
normal exit. The second terminal's `reason` is null. Its outcome identifies
the phase, while the receipt's false `normal_native_exit_zero` and the player's
report identify the missing condition and action.

- A fully settled ending with verified normal exit can advance subject to the
  [other closeout checks](../operations/campaign-run.md#clean-stop-resume).
  The first admission used the narrow Quit-EOF exception. Normal exit zero
  was verified and only the final actor's terminal input 873 lacked a receipt.
  It remains unknown outside the prefix drained through 872.
- In the second, all operations through 837 settled. The
  [custodian](../../tools/campaign_run.py) downgraded the outcome to
  `incomplete` before the planned drain branch. [Supervision](../../tools/campaign_supervision.py)
  recorded `failed_post_actor`. No drain was requested. Quiescing background
  work cannot substitute for examining the suffix.
- With uncertain input, collect only the original operation before considering
  more input. A continuing barrier or fence rules out further input, even to
  save. A blocked actor can report inability. Emergency Pause permanently
  revokes automation and precludes continuation even with unchanged save bytes.

Read `operations` in each immutable `session.sqlite3` ordered by `seq`, comparing
`status`, `settled` and `input_json` with host intents. In the second, 818–832
cover the final drive and stop, 833–834 vehicle controls, 835 identity and
836–837 save. All 20 completed beyond examined operation 817. The moving-car
sighting and parked final board in the diagnosis describe different points in
time. No evidence shows what a drain would have published. The active second
claim still covers the first checkpoint. Neither a save nor spare money
authorizes abandoning it, advancing it or resuming. Recovery is outside this
disposition.

## Planning for the next admission (#1506)

The owner controls the external credit limit and approves the local envelope.
The [rolling broker](../../tools/spend_authorization.py) protects both lanes
within that one envelope. The $5.50 interval scheduled reload observations in
this study. It imposed no session cap. All scenarios below are illustrative.

The permissions page also speaks of each run's own dollar limit. The
[owner's rolling-pool decision](../decisions/owner-decisions.md#continuous-play-boundary-contracts-1193-2026-12-05)
and [package contract](../operations/campaign-run.md#spend-envelope) explain
the distinction here. The approved start had a finite limit shared across
admissions. The package references it without declaring a separate amount.
Resolve that terminology before relying on it for a new approval.

1. **Opening.** With no history, subtract twice the largest forecast and the
   reserve. The $9 forecast left $9.50 under $30 with $2.50 protected.
   Forecasts of $30 and $60 need $62.50 and $122.50 respectively. Even a
   $60 envelope supports only a $28.75 opening forecast at that reserve.
2. **While playing.** Ordinary requests need room for tracked charges, active
   holds, unresolved exposure, the proposed hold and unused protected reserve.
   Only foreground finish requests can draw on that reserve and must fit both
   limits. The broker checks expiry and revocation at dispatch. A sitting can
   grow beyond forecast without preserving a future admission.
3. **Before each restart.** Follow the [continuation calculation](../contracts/run-ledger.md#conservative-continuation).
   For each admission count player charges floored by the receipt subtotal,
   curator charges and uncovered missing usage. Subtract their sum, twice
   the largest such admission and remaining reserve from the ceiling. Require
   nonnegative headroom, matching authorization, no live holds, coverage of
   incomplete sessions, no revocation, and time strictly beyond the applicable
   margin. When specified, the reserve floor also requires covering the largest
   prior finish debit. Clean custody is independently necessary.

With equal all-lane totals x, one Resume needs at least 3x plus remaining
reserve after one sitting. Two need both checks, including 4x plus remaining
reserve after two. Using the observed reserve balances as examples:

| Equal sitting cost | Open if forecast equals cost | Admit second | Admit third |
| --- | ---: | ---: | ---: |
| $30 | $62.50 | $92.4757092 | $122.45301355 |
| $60 | $122.50 | $182.4757092 | $242.45301355 |

The second ending failed. Its reserve balance illustrates arithmetic only.
With $2.50 kept intact for planning, a $30 ceiling leaves at most about
$9.17 per equal sitting before one Resume or $6.88 before two, versus
$19.17 or $14.38 under $60 (rounded break-even values, unsafe targets).
For example, $8 then $5 under $30 leaves $17 nominally, yet the larger
$8 still sets the margin and $13 + $16 + $2.50 exceeds $30.

**Operator choice.** Use [status with holds](../operations/campaign-run.md#spend-authorization)
to estimate the current all-lane total, counting open requests at risk and
allowing for further play to safety, exit, drain and uncertainty. For prior
sum S, maximum M and projected current total x, budget
`S + x + 2 × max(M, x) + remaining reserve`. A snapshot bounds known
commitments. It cannot price the next safe point or promise admission.
Recalculate with [ledger totals](../../tools/run_ledger.py) after settlement.

For two required Resumes under a hypothetical $30, aiming near $5.50 **all in**
twice leaves $5.50 arithmetic slack at the second check with $2.50 protected.
Request the stop early enough to include closeout in that estimate. For an
optional checkpoint, use the same projection if continuing matters. Crossing
it means accepting that even a clean stop might end the study. For endurance
without a required reload, favor a longer sitting within the live limits.
It avoids reload overhead and another failure opportunity at the cost of
more work exposed to interruption. Retain the [twice-largest rule](../operator-permissions.md#finite-gameplay-budget-delegation).
The broker can refuse the next request while the player is still far from
a safe save. The finish reserve only funds a bounded foreground ending.
The margin makes it less likely that a fresh admission immediately consumes
its ordinary capacity before reaching a checkpoint. It does not earmark
those funds or guarantee a reachable save. One expensive outlier can strand
useful funds and past costs cannot bound a new game. This evidence cannot
calibrate a replacement.

### The ending needs money, time and disk together

Read `holds` ordered by `created_wall` in immutable `campaign/spend/ledger.sqlite3`,
grouping by session, lane and `finish_up`, summing `settled_usd` as decimals.
Compare `finish-up-request.json` observation time to receipt and terminal end times.

| Admission | Player including finish | Curator | Finish requests and debits | Largest finish hold | Seconds to receipt / terminal |
| --- | ---: | ---: | ---: | ---: | ---: |
| First | $4.37815765 | $1.20492735 | 8 / $0.02429080 | $0.559585 | 32.94 / 119.58 |
| Second | $4.39221390 | $1.15787365 | 7 / $0.02269565 | $0.6139675 | 31.54 / 32.11 |

The 15 finish holds were serial by creation and update time. Prior finish
debits plus each next hold peaked at **$0.656324**, despite total debits of
$0.04698645. A $0.50 floor would not guarantee dispatch. The first curator
settled $0.049210975 after the stop request, from ordinary capacity. Retain
separate headroom for that work. The second ending omits application exit
and drain, so it cannot establish a safe minimum. The first Resume had
$10.7750358 conservative slack. The later $5.2476439 arithmetic remainder
did not overcome revocation (`staging/totals.json` shows null conservative
headroom and refusal) or failed custody.

Neither the 600-second grace nor the 1 GiB `finish_bytes` in these manifests
guarantees safety. Pinned frames restrict eviction. [Storage pressure](../operations/campaign-run.md)
counts WAL and pending capture space before requesting finish-up. Allow for
growth through grace and sealing, plus time before expiry for drain. In
turn-based play the player can often wait at a decision. In advancing worlds
allow for change during inference and verify whether pause permits orders
and saves. Restricted saves require earlier planning around reachable windows.
Autosaves can lose intervening progress and prove neither exit nor reload.
Measure those delays, holds, disk growth and continuity in the intended game
before relying on a schedule.

## Prospective spectator scoring (#1509)

The [supervision procedure](../operations/campaign-supervision.md#freeze-launch-and-inspect)
now follows the [producer](../../tools/spectator_probe.cjs). The
[probe tests](../../tests/test_spectator_probe.cjs) use its schema constant.
The [dress rehearsal](../../tests/test_live_path_dress_rehearsal.py) checks
exit, success and intermediate commits without imposing a competing version.
It does not authenticate campaign provenance.

For each `campaign/probes/s0{1,2}/probe.json`, compare requested, resolved,
status and selected sessions with the corresponding manifest and terminal.
Check the claim against the terminal, hash the raw manifest with SHA-256
and compare its source revision. Both match at `d8ce5f45`, with respective
claim prefixes `5b03c73a` and `04fe730f` and manifest prefixes `ad2ccde2`
and `7abb11cf`. Both report `ok: true` on `spectator-probe/2`, status
`computer-status/4` and runs and required reads on `spectator-view/18`.
Both satisfy the prospective receipt comparison. Neither includes a sibling
read. The two brief observation windows establish no whole-session guarantee.
The qualification logs record success without an independent process status.
Neither satisfies the frozen
`/1` predicate. An absent observation supplies no evidence, a false result
records failure and wrong provenance cannot establish the target. No live
probe, alternate reader or retroactive rescore was used.
