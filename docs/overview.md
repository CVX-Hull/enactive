---
owner: maintainer
review_trigger: Responsibility, supported behavior, interfaces or qualification change
status: active
---

# Project overview

## What we are building

Enactive lets a designated agent play CDDA-class survival/roguelike games from
visible computer observations while a user watches and can stop automation. The
[charter](charter.md) owns purpose, the continuous long-horizon play target (with
operator-initiated pause and resume carrying over game knowledge and prior goals)
and the non-blocking latency constraints. Emergency Pause permanently fences automation
and terminates the supervised admission; it is strictly terminal and never resumes. CLI Request
finish-up (`finish-up-request/1`) asks the deciding player to wrap up. Clean-stop CLI Resume verifies the predecessor (either a fully settled tail or a verified Quit-EOF closeout whose sole unsettled operation is the final actor's terminal input cut off by a normal status-0 exit, never fabricating receipts and distinct from Emergency Pause) against the
lineage's atomic-CAS head under `.runtime/lineages/<key>/` (`lineage-head/3` beside its
`lineage-config/2`) and prints the proposed lineage binding for packaging a fresh run (with
verified checkpoint bytes, published knowledge, pinned operational notes and a receipt-bound
working state); at launch the supervisor acquires the exclusive two-phase launch claim,
runs a bounded pre-admission readiness handshake for the viewer, custodian and any configured
curator before releasing Actor 1 and opening broker dispatch (keeping ADR 008 mid-run isolation
once admitted), and draws on one rolling spend envelope in `.runtime/spend-authorizations/<id>/ledger.sqlite3`
(`spend-authorization/3`, settled by the supervisor-owned spend broker with no per-admission
slices or background sub-caps).
[Pause and timeout](operations/pause-timeout.md) ·
[Campaign procedure](operations/campaign-run.md#clean-stop-resume). CDDA is the first actual
target; no second game or unattended survival service is qualified.
The [glossary](glossary.md) defines the project's terms.

The current source uses a basic computer-control boundary. The harness provides
actual PNGs, mechanical window geometry, key/text/pointer/wait, exact operation
collection, one writer and bounded storage. It contains no game-phase, menu,
activity, item or character-identity eligibility checks. The playing system owns
all interpretation, save/load choices, plans, quantities, Work and success claims.
Curated knowledge and fallible player hints support continuity. The curator tracks
hint outcomes and delayed questions in its editorial state. Ordinary input remains
available when a hint fails and mechanical custody is healthy.

A separate [curator](components/curator.md) is the sole writer of durable long-term
memory: it reads what happened, publishes cited facts and articles through a gate,
and holds no custody. It works beside play without making the player wait, and
between runs. Each fact (`curator-fact/8`) carries an open scope map, a closed five-value
`statement_kind` (Kinds 1–5 only, with no recommendations or plans), optional `state_key`,
kinematic `anchor`, grounded `when`, `depiction_source_id` and typed links, so world-bound
and context-scoped knowledge is delivered only to matching runs. Player-owned ephemeral
working state and self-directed goals live in the host-owned flat plan
(`player-working-state/5`), which carries across cuts, verified handoffs and clean
Resume. Explicit history reads retrieve eligible original bodies from
`delivered-knowledge/7` as fallible provenance. The
[migration procedure](operations/migration.md) lists the live format versions.

## How it works

The [architecture diagram](architecture.md#scope-and-responsibilities) answers “Who
decides, who can stop input and how does curated knowledge reach the player?” Its boxes
are responsibilities, not separate required models. The player interprets pixels; the
custodian serializes basic actions through the SDL adapter; the game determines
effects. The user can Pause independently. Curated knowledge and hints never grant custody.

The player rewrites its flat plan itself with the foreground `update_plan` tool; no second model request runs.
[Host contract](contracts/player-host.md#working-state) · [Spend control](controls.md)

Each supervised session freezes one [player host](components/player-interface.md) adapter
behind the substitutable [player host contract](contracts/player-host.md); a session is a
bounded evaluation unit inside a longer lineage, not one of the product's
intended play interruptions ([decision](decisions/owner-decisions.md#continuous-long-horizon-play-and-broader-pace-scope)). The selected
route, model and effort are in [player host activation](operations/player-host.md); the
exact route, metadata, context and limits are frozen per run, and the selection is not a
claim of model quality or provider performance.

The player keeps an ongoing user objective. A package fixes no per-admission quota, time
or actor limit; the spend envelope, its finish-up reserve and the storage bounds stay
outside its supplied context. The original game process and
lease span verified handoffs and bounded recovery from pre-dispatch transport
abort. A separate control channel can offer bounded finish-up; direct `player_finish` reports the
player's disposition. User Pause, finish-up and owned cleanup stop automation
independently of a model reply, saving or Quit. Saving remains an ordinary game
action, and stopping automation certifies neither persistence nor a paused game.
The [host contract](contracts/player-host.md#external-control) owns this current
source behavior; real-play qualification is a separate claim.

Knowledge moves beside play in four steps, each optional for a run:

1. **Curate.** A lineage whose configuration names a curator has a
   [curator runner](components/curator.md#runner-windows) that takes bounded snapshots of
   the live write-ahead-log store and runs sandboxed sessions over windows of finished
   steps. Its failure or lag never stops play.
2. **Deliver.** With [`live_knowledge_updates`](operations/campaign-run.md#live-knowledge-updates),
   on each poll the driver adopts the highest newer confirmed version it can verify and
   publish for the application and any successor. Between requests, the running host
   delivers the newest verified update that fits within context capacity as one message
   (refusing an oversized one for context capacity), while a successor starts from the
   driver's latest adopted version. Otherwise every actor keeps the package's frozen
   version.
3. **Cut.** The `player-host/19` route can enable `context_cut`. The host then replaces
   older turns with a fresh deterministic briefing (zero background LLM recall) and a cut
   marker carrying `recent_intents`, removed `source_ids`, a bounded substantive
   `changes_since` delta, `uncovered_turns` and the committed plan,
   preferring turns that the curator's confirmed
   [unbroken coverage](contracts/player-host.md#coverage-gated-context-cut) has reached.
   Under sustained curator lag above the secondary pressure ceiling or on hard-capacity
   rescue, the host applies a bounded deterministic uncovered-cut fallback without advancing
   `covered_through_operation_id` and while keeping disk WAL ingestion unchanged
   ([#1037](https://github.com/CVX-Hull/enactive/issues/1037)).
4. **Consolidate.** After a planned stop, the live runner can drain the sealed eligible tail. Live Sleep delivery (`sleep-consolidation/2`) is held OFF on `campaign-run/19` ([decision](decisions/owner-decisions.md#grooming-post-1414-closeout-sleep-and-1424-stage1-2026-12-15), [`#1418`](acceptance/2026-12-15-aborted-actor-sleep-packet-inclusion-and-episode-sampler-simulation-1418.md)); operators can still run [offline Sleep shadow replay](contracts/measurement-tools.md#offline-sleep-shadow-replay-sleep-shadow-replay1) (`sleep-shadow-replay/1`) over sealed traces to inspect packet inclusion under `<5%` RSI Tax and deterministic source-anchor gates without a launch claim.

No cheaper player model is adopted; the
[acceptance index](acceptance/index.md) holds each investigation and its limits.
Successful serving does not qualify useful cadence, and the player stays
self-sufficient: the lead gives no gameplay hints.

The [architecture](architecture.md) explains ownership, the
[player guide](player-guide.md) supplies compact working context, and the
[computer-control contract](contracts/computer-control.md) owns exact interfaces.

## What works and what the evidence means

| Boundary | Current scope and limit |
| --- | --- |
| Mechanical control | Actual CDDA key/text/pointer effects, useful stock, deliberate Save/new-child reload and separate normal exit are documented in the [production evidence](acceptance/2026-10-29-computer-control.md). Original uncertain exit ACKs remain unknown. |
| Player services | Curated knowledge is delivered to the player, at the start of an actor and during play, and hints are retained for curation. Benefit and safe-navigation guarantees are unclaimed. Player-authored programs are retired. |
| Player context | The [player guide](player-guide.md#play-from-observed-effects) works from observed effects. The player's spatial and search claims can exceed the evidence. No causal prompt benefit or general reliability is qualified. Live coverage-gated context cuts ran in the [seven-day campaign (#896)](acceptance/2026-11-22-seven-day-campaign-896.md) on `player-host/11` (the current contract is `player-host/19`); causal benefit on task outcome remains unqualified. |
| Actor replacement | Actual old host/MCP quiescence and immutable context preceded a fresh successor under the same lease. No game menu, save or identity condition grants authority. Real-play actor handoffs alongside the live curator ran in the [seven-day campaign (#896)](acceptance/2026-11-22-seven-day-campaign-896.md) (`A4`, `A9`). |
| Historical inspection | [`harness/historical/`](../harness/historical) reads exact indexed versions of sealed runs for offline evaluation and trace projection. |
| Spectator | The [spectator](components/spectator.md) separates a supervised control path (frame, status, Pause with a recorded reason) from a read-only viewer of the [run evaluator](contracts/evaluation-record.md), curator activity, editorial outcomes and Sleep consolidation summaries (`spectator-view/16`). It shows whether anything warrants a Pause, drills from every number to its instances, and tracks changes, failure modes and cross-run comparisons with provenance on every value. Reader accuracy is validated on held-out frames, with gaps in night clocks, popups, need labels, creature counting and death recall ([reader validation](acceptance/2026-11-06-development-loop.md#evaluator-re-score-and-power-check-383)). Human-usability efficacy remains unqualified. |
| Strategic Board | [Wave 2 (#1128)](acceptance/2026-12-01-wave2-live-validation-1128.md) verified `curator-knowledge/6` (`v0`→`v19`, `139` facts; now `curator-knowledge/7`), `9/9` covered `#1118` cuts, `v0`→`v36` Board transport across handoff and two `0 s` Resumes, and `23/23` reflections (prior [`#1104`](acceptance/2026-12-01-wave2-live-validation-1104.md), [`#1115`](acceptance/2026-12-01-wave2-live-validation-1115.md)). Partial runs [`#1142`](acceptance/2026-12-03-wave4-live-validation-1142.md) and [`#1156`](acceptance/2026-12-03-wave6-live-validation-1156.md) added `#1138` reflection efficiency (`94.34%`–`94.69%` cache reuse), `#1139` steering, `100%` `#1141` commit byte verification (`7/7`, `14/14`), `24.04 h` survival with `normal_native_exit_zero: true` (`#1156`), and live `#1125` SSE `429` deferral handling (`7` sessions, `#1142`). Full `#1120` alignment, live `#1136` hygiene, non-SSE `429` retry, `#1155` escalation, causal benefit, and multi-lineage reliability remain unqualified. |
| Spend-reserve finish-up | A01 Actor 002 reached `spend-reserve-reached` and emitted `control-accepted` for `orderly_stop` 26 ms later in the sealed host trace. [Wave 2 live validation (#1104)](acceptance/2026-12-01-wave2-live-validation-1104.md) |
| Not yet qualified | Useful apparent cadence, causal learning benefit, general or default-stat seven-day survival beyond the single custom-character [#896](acceptance/2026-11-22-seven-day-campaign-896.md) lineage (bounded 1-to-3-day standard-build play is recorded in [#998](acceptance/2026-11-26-multi-day-standard-build-campaign-998.md), [#1267](acceptance/2026-12-09-endurance-continuous-play-0774dcaa-1267.md), [#1304](acceptance/2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md), [#1385 Attempt 3](acceptance/2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md), and [#1424 Stage 2](acceptance/2026-12-17-multi-start-authentic-campaign-stage2-1424.md)), causal effect of starting customization, second-game control, broader geometry, Unicode/IME and actual-human takeover are not qualified. |

### Qualification and evidence matrix

Each row names the records that own its numbers and limits. “Live-verified” means it was observed in real play. “Offline or stand-in” means tests, replays or a
synthetic run. “No confirmed effect” means a study looked for a benefit and did not
confirm one. “Unqualified” means the evidence does not establish the outcome, or the
question is parked.

| Subject and evidence | Standing | What it shows | What it does not show |
| --- | --- | --- | --- |
| Seven-day survival campaign: [seven-day campaign (#896)](acceptance/2026-11-22-seven-day-campaign-896.md) | Live-verified, single lineage | Autonomous survival past seven full in-game days (`168 h 24 m 07 s`, `606,247` s) across 10 supervised admissions (`campground-seven-day-896-b`) on `campaign-run/12`, `player-host/11`, and `curator-knowledge/3`, with `86/86` settled live curator sessions (`v0`→`v91`) and `0` manual inputs. | Default-stat or multi-seed survival (custom `12/12/12/12` `overpowered` Survivor) or causal benefit of delivered memory (unablated). |
| Earlier day-scale play: [long-horizon arm (#382)](acceptance/2026-11-07-long-horizon-382.md) and [seven-day development lineage (#397)](acceptance/2026-11-07-seven-day-397.md) | Unqualified | Chained save/reload play past one in-game day. The #397 survivor passed its day 1 check and died on day 2. | Seven-day survival or useful cadence. |
| Benefit of delivered memory: [withholding study (#651)](acceptance/2026-11-14-withholding-study.md) | No confirmed effect | Delivered facts are used: the player acted in line with a delivered lead in most windows where it applied. | A benefit. The frozen primary is not positive, and harm was not tested. |
| A stated earlier sighting: [paired trunk replay (#829)](acceptance/2026-11-20-malvern-trunk-paired-replay-829.md) | Offline or stand-in | One supplied sentence moved every proposal to checking the trunk, at both context sizes. | That the check was the better move, or any effect in play. |
| Live curation: [first live curator run (#859)](acceptance/2026-11-21-live-curator-run-859.md) | Live-verified, partial | Every live snapshot read succeeded, and the published windows kept the backlog from growing. | A full admission: a gate defect stopped publication, and play ended early. |
| Live delivery, world and game scope, and boundary grooming: [live validation run (#889)](acceptance/2026-11-22-live-validation-run-889.md) | Live-verified, one actor | Every examined window was published and delivered during play, world facts stayed out of articles, and one grooming session reorganized the store. | Actor handoff, or that delivery improved play. |
| Curation across an actor handoff: [seven-day campaign (#896)](acceptance/2026-11-22-seven-day-campaign-896.md) (`A4`, `A9`), [stand-in run (#851)](acceptance/2026-11-20-live-curator-stand-in-run-851.md), and host/driver tests | Live-verified on `curator-knowledge/3` | Beside play on `campaign-run/12` + `curator-knowledge/3`, actor handoffs (`001`→`002`) ran alongside the live curator runner; stand-in and tests cover ended-actor tails and successor version adoption. | Causal benefit or a live Strategic Board handoff on this older stack (prior [#963](acceptance/2026-11-25-wave3-wave4-live-validation-963.md) and [#998](acceptance/2026-11-26-multi-day-standard-build-campaign-998.md) runs each used one actor per admission). |
| Coverage-gated context cut: [seven-day campaign (#896)](acceptance/2026-11-22-seven-day-campaign-896.md), [decision brief (#890)](acceptance/2026-11-22-context-cut-decision-brief-890.md) and [#900](https://github.com/CVX-Hull/enactive/issues/900) | Live-verified, unablated | Executed `77` live cuts (`2,128` held-back checks) across 10 admissions in `#896-b` with `92.27%` prompt cache share; offline replay projects lower prompt cost. | Paired with/without cut comparison or causal effect on survival. |
| Scoped knowledge graph & ranking (`curator-knowledge/4`, `delivered-knowledge/3`, `campaign-run/13`, `spectator-view/3`): [retrieval baseline (#936)](acceptance/2026-11-24-wave3-retrieval-baseline-and-curator-recount-936.md), [#937](https://github.com/CVX-Hull/enactive/issues/937) and [bounded live validation (#963)](acceptance/2026-11-25-wave3-wave4-live-validation-963.md) | Live-verified, one actor, bounded | `#936`/`#937` cover ranking and fixtures offline. `#963` played one unmodified `8/8/8/8` Survivor (Rowan Reed, `Doering`) on standard rules: `27/27` live curator windows (`v1`–`v29`) accepted, grooming `v29`→`v30` with `stale_records: 0`, and `151` active facts and `9` active articles (`4` world-scoped), all with `scope.ruleset == "standard"`; operator-observed `spectator-view/3` probes answered. | A multi-actor live handoff on this store, a multi-day standard-build campaign, populated draft containers in live play, or a benefit of delivered memory. |
| Player runtime, recall dedup, hysteresis cuts & compact queries (`player-host/12`, `player-knowledge/3`): [Porter2 and replay gates (#949)](acceptance/2026-11-25-player-host-12-porter2-and-replay-gates-949.md), [#950](https://github.com/CVX-Hull/enactive/issues/950) and [bounded live validation (#963)](acceptance/2026-11-25-wave3-wave4-live-validation-963.md) | Live-verified, one actor, bounded | `#949` replay and `#950` tests verify the design offline. In `#963`, `797` player and `60` recall requests ran at `94.04%` cache read share, `4%` large rewrites and `$0.0051` per decision, with `26` context cuts and `0` hard capacity stops, `69` reminder checks with `0` `already_in_context` overlap, and `16` compact `player-knowledge/3` queries; play ended on an orderly `host_seconds` stop with `normal_native_exit_zero: true`. | A live `spend-reserve-reached` handshake (`0` events), a multi-actor handoff, multi-day play, or a causal benefit of cuts or recall. |
| Multi-day standard-build campaign (`campaign-run/13`, `curator-knowledge/4`, `delivered-knowledge/3`, `player-host/12`): [three-day campaign (#998)](acceptance/2026-11-26-multi-day-standard-build-campaign-998.md) | Live-verified, single lineage | The [owner](decisions/owner-decisions-archive.md#multi-day-campaign-accepted-reserve-stop-waived-998) accepted it for the player-owned campaign outcome with the reserve-stop item waived. One unmodified `8/8/8/8` survivor reached a saved clock 72 h 2 min 48 s past the start in four admissions for `$35.45`, each ending with a save, a separate quit and a zero native exit. The knowledge chain is unbroken from v0 to v101, and in later admissions the player read and acted on records from earlier ones. All 2,201 game inputs match a hosted actor's tool call. | A stop on the dollar reserve (the advisory spend notice ended three admissions first), an actor handoff, a sustainable food supply, a second lineage, or a causal benefit of memory. |
| Keyed fluents, anchors, clocks, Kinds 1–5 & hygiene (`curator-knowledge/5`, `curator-fact/6`, `curator-submission/3`, `delivered-knowledge/4`, `player-knowledge/4`): [store-migration contract](design/store-migration-contract.md), [freeze/baselines (#1046)](acceptance/2026-11-27-store-migration-freeze-and-998-baselines-1046.md) and [Batch 1 checks](acceptance/2026-11-27-batch1-store-migration-checks.md) | Offline or stand-in | Gate invariants, exporter, reader, deterministic hygiene worklist, spectator projections, paired retrieval replay adopting query-matched claim snippets (`4/4` `#998` snippet pass, zero regression on `#896-b`/`#889`), and standing `C-MODEL-CHECK` (`3/3` publications `v0`→`v3`, `$0.3909`) pass with zero compatibility shims. | Fresh-world live validation on `curator-knowledge/5`, a multi-actor live handoff, or a causal benefit in play. |
| Player working-state agenda, substantive deltas, retired recall & same-lineage ancestor source index (`campaign-run/14`, `player-host/13`, `player-host-inputs/5`, `player-source-index/1`, `player-source-read/2`, `player-agenda-continuation/1`): [Batch 2 checks (#1025, #1026)](acceptance/2026-11-27-batch2-player-continuity-checks.md) | Offline or stand-in | Host-local `player_agenda` carryover across cuts/handoffs/resumes with zero curator leakage, bounded claim-level substantive deltas (`0` empty updates on `#998` replay), deterministic `bm25_1hop` overflow briefing, zero LLM recall, same-lineage ancestor `player_source` reads (`785/785` `#998 v94` frames), 5-session `#963`+`#998` archive cutover, and pre-merge `C-MODEL-CHECK` pass offline. | Fresh-world live validation on `campaign-run/14` / `player-host/13`, multi-actor live handoff, or causal benefit in play. |
| Continuous memory and clean Resume on the pre-Wave 2 stack (`campaign-run/14`, `player-host/13`): [#1060](acceptance/2026-11-28-fresh-world-continuous-memory-campaign-1060.md), [#1084](acceptance/2026-11-29-post-wave-s2-live-validation-1084.md) | Sealed live evidence | `#1084` records two actor handoffs after time notices, accepted orderly stops by the successor actors, and verified checkpoint continuity. `#1060` includes player-initiated Save & Quit after a time notice. | Wave 2 Board continuity, reflection behavior, or causal benefit in play. |
| Tiered uncovered-cut fallback (`player-host/13`): [lag replay (#1037)](acceptance/2026-11-27-uncovered-cut-lag-replay-1037.md) | Offline or stand-in | On `#998` replay (`2,504` requests), Tiered `100k` matches baseline on recorded `default` tier (`0` uncovered cuts), cuts mean prompt tokens by `-34.5%` under heavy `flex` + `15m` `429` burst, eliminates all `3/4` curator-stall stops, and retains `100%` of dropped frames in `source_ids` without advancing `covered_prefix`. | Live gameplay quality when unsynthesized turns leave the prompt before publication, or real provider `flex` queue latency. |
| Non-real-time curation cost levers, `40/60` cadence & `flex` probe (`curator-host/2`, `curator-runner-config/2`): [cadence replay (#1027)](acceptance/2026-11-27-curation-cost-cadence-1027.md) and [flex probe (#1047)](acceptance/2026-11-27-flex-tier-probe-1047.md) | Offline replay & bounded probe | `#1027` replay shows `40/60` cadence cuts windows by `20.7%–48.2%` across lag regimes with `0/4` stops; `#1047`'s 2-window sealed `#998` probe verified `20/20` applied `flex` responses, exact `0.5000×` billing (`$0.0938`, `-77.9%` vs. `#998` baseline), `0` `429`s, `18/20` prefix-suffix reservations, and `2/2` clean `curator-knowledge/5` publications. | `flex` contention, queue wait and `429` frequency across multi-admission live play, `40–60`-step windows, long-prompt (`>= 272k`) `flex` pricing, or live interleaved hygiene passes. |
| Wave 2 Strategic Board, live curation, clean Resume & async reflection (`campaign-run/15`, `player-host/14`, `player-working-state/1`, `curator-knowledge/6`, `delivered-knowledge/5`, `spectator-view/4`): [Wave 2 live validation (#1128)](acceptance/2026-12-01-wave2-live-validation-1128.md), [Wave 2 live validation (#1115)](acceptance/2026-12-01-wave2-live-validation-1115.md), and [Wave 2 live validation (#1104)](acceptance/2026-12-01-wave2-live-validation-1104.md) | Live-verified, partial (`4` Pass, `1` Fail, `1` Unverified) | `#1128` verified integrated Wave 2 play on one fresh `S2` lineage (`22.45 h` across three clean admissions, `$4.79` reported / `$4.94` conservative): `v0`→`v19` `curator-knowledge/6` (`139` `curator-fact/7`, `0` validation errors, `#457` quiescent, `2` `derived_from_history` records), `9/9` covered `#1118` cuts (`uncovered_turns: 0`, post-`submission: "none"` recovery), `v0`→`v36` Board transport across handoff and two `0 s` Resumes, an `ok → stale` premise transition adopting `v19` with `b3` reassessment, `23/23` applied reflections (`72.30%` cache reuse, spend isolation), `560/560` 1:1 provenance, and read-only `#1129` spectator observation. `#1104`/`#1115` also verified spend-reserve finish-up (`26 ms`) and `96.3%` reflection cache reuse. | Full `#1120` live curator hygiene (`#1128` failed on coarse `mara-vale` temporal alignment closing at exclusive step `106` over step-85 frame `-3302` and one ungrounded synthesis edge resolving `stale` with `needs_review: true`), independent byte verification of seven intermediate cut digests, causal survival benefit, multi-lineage reliability, live non-real-time `429` deferral (`#1125` offline tests), natural `history_*` reads, debug modals, or boundary grooming. |
| Wave 4 and Wave 6 live validation, then continuous lease, lineage head, spend authorization, Sleep consolidation and `spectator-view/6` (`campaign-run/16`, `player-driver/8`, `campaign-receipt/8`, `lineage-head/1`, `spend-authorization/1`, `operational-notes/1`, `sleep-consolidation/1`, `spectator-view/6`): [Wave 4 (#1142)](acceptance/2026-12-03-wave4-live-validation-1142.md), [Wave 6 (#1156)](acceptance/2026-12-03-wave6-live-validation-1156.md), [#1155](https://github.com/CVX-Hull/enactive/issues/1155), [#1164](https://github.com/CVX-Hull/enactive/issues/1164), [#1165](https://github.com/CVX-Hull/enactive/issues/1165), [#1168](https://github.com/CVX-Hull/enactive/issues/1168), [#1169](https://github.com/CVX-Hull/enactive/issues/1169), [#1166](https://github.com/CVX-Hull/enactive/issues/1166) and [#1178](https://github.com/CVX-Hull/enactive/issues/1178) | Live-verified, partial for `#1142` and `#1156`; offline or stand-in for the later changes | Each live validation halted cleanly after its first admission and recorded its own Pass, Fail and Unexercised rows. Later offline-qualified changes add disposition-independent clean Resume, the continuous custody lease with idle retirement and verified pre-dispatch recovery, curator tail drain, transition-evidence and hygiene verification, opt-in Flex escalation cooldown, verified live Board snapshots, atomic-CAS `lineage-head/1`, SQLite `spend-authorization/1` (retiring `campaign-resume-summary/2`), and `#1178`'s `operational-notes/1`, `sleep-consolidation/1`, offline Wake error-token density, and spectator Sleep summaries. | That `campaign-run/16`, `lineage-head/1`, `spend-authorization/1`, `operational-notes/1`, `sleep-consolidation/1`, `spectator-view/6`, or recovery paths were live-verified in play, that live hygiene was exercised on a clean store, or any survival benefit. Paid play needs separate spend approval. |
| Cap-free continuous play (`#1186`, delivered by `#1188`–`#1191` and `#1197`): [PR `#1198`](https://github.com/CVX-Hull/enactive/pull/1198), [boundary contracts](design/continuous-play-boundary-contracts.md) (`campaign-run/17`, `player-driver/9`, `campaign-receipt/9`, `player-host/15`, `lineage-head/2`, `lineage-config/1`, `spend-authorization/2`, `computer-session/2`, `trace-projection/4`, `spectator-view/8`) | Offline, 72-hour synthetic scale, and compiled SDL fixture qualified; live game unqualified | The portable suite, deterministic 72-hour synthetic scale fixture (`tests/test_continuous_play_scale.py`: SQL bulk-seeded store of `262,144` operations, `131,072` native publications and `1,024` actors exercised through current bounded readers and runtime components, no game, provider or spend), and compiled macOS SDL fixture checks (`qual-native`, `qual-pipeline`, `qual-lock` on `b9bcce1f` in PR `#1198`) cover bounded readers, WAL and eviction, finish-up triggers, the spend broker, launch claims, strictly terminal Pause and Sleep. | Real-game qualification of the changed native bridge (`C-NATIVE` against real CDDA), a live run on `campaign-run/17`, real provider billing under the broker, 72 hours of real play, or a benefit of any of it. Paid play needs separate spend approval. |
| Continuity Cutover and later live measurements (`#1227`, `#1170`, `#1267`, `#1304`, `#1340`; `campaign-run/19`, `player-host/18`, `player-working-state/4`, `curator-knowledge/7`, `curator-fact/8`, `delivered-knowledge/7`, `spectator-view/12`): [`#1227` probe (PRs `#1235`/`#1242`)](acceptance/2026-12-06-strategic-planning-layer2-probe-1227.md), [`#1170` (`bd781801`)](acceptance/2026-12-07-continuous-play-live-validation-bd781801-1170.md), [`#1267` (`88a02b71`, `e0aadb65`, `0774dcaa`)](acceptance/2026-12-09-endurance-continuous-play-0774dcaa-1267.md), [`#1304` (`aa0683c3`)](acceptance/2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md) and [Continuity Cutover PR `#1340` (`3399ae4e`)](decisions/owner-decisions.md#continuity-cutover-and-editorial-separation-1325-2026-12-12) | Live-verified, bounded (`#1170`, `#1267`, `#1304`); offline (`#1227` probe, `#1340` cutover) | `#1227` passed `6/6` offline `do_context` steering gates at `$2.16563630`. `#1170` (`bd781801`) ran three clean continuous sessions (`469/469` holds, `$2.02346095`), closing `#1170`, `#387` and `#136` core. `#1267` (`8/8/8/8`, Hot Sulphur Springs) ran `76.074 h` over three attempts (`$24.4881167`). `#1304` (`aa0683c3`, `8/8/8/8`, Parkline) ran `76.544 h` in three clean `orderly_stop` sessions (`10.90` wall-hours, `189` publications, `$44.0749021`). PR `#1340` (`#1316`–`#1319`) migrated the live contracts together. | Live play on the cutover contracts (`player-working-state/4`, `delivered-knowledge/7`, `spectator-view/12`), a causal benefit of delivered memory or the new cues, and default-stat seven-day survival. Paid play needs separate spend approval. |
| First Authentic Campaign (`#1385` Attempt 3, `#1323`) and `#1414` hardening (`#1415`–`#1418`, `#1423`; `campaign-run/19`, `player-host/19`, `player-working-state/5`, `delivered-knowledge/7`, `spectator-view/16`): [`#1385` Attempt 3 (`a09e8060`, PR `#1412`)](acceptance/2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md), [`#1323` screening (PR `#1413`)](acceptance/2026-12-15-unexposed-program-screening-a09e8060-1323.md), [`#1417` retrieval parity (PR `#1422`)](acceptance/2026-12-15-retrieval-parity-7arm-benchmark-and-local-pilot-1417.md), [`#1418` Sleep simulation (PR `#1426`)](acceptance/2026-12-15-aborted-actor-sleep-packet-inclusion-and-episode-sampler-simulation-1418.md) and [`#1423` multi-lineage retrieval pilot (PR `#1427`)](acceptance/2026-12-15-multi-lineage-heldout-hybrid-mlx-colbert-retrieval-pilot-1423.md) | Live-verified, single lineage (`#1385` Attempt 3); offline (`#1323`, `#1415`–`#1418`, `#1423`) | `#1385` Attempt 3 (`a09e8060`) passed Q5 (`3,094` decisions, `51.70 h` in-game across `3` admissions with `2` Clean Resumes, `0` deaths, `v1`→`v119` knowledge with `406` current facts / `37` articles, `6/6` live `spectator-probe/1`, `$26.51` settled). `#1323` retained `#177` production No-Go on unexposed Attempt 3 traces. `#1415`–`#1417` landed zero-schema Curator scheduling/backoff/drain fixes, discoverability/Hygiene selectivity, and `220/220` Python/JS `bm25_1hop` parity. `#1418` added verified aborted-actor attribution and `4`-lineage Sleep simulation (`No-Go` for live Sleep; kept OFF). `#1423` evaluated `779` held-out + `220` dev queries across `19` arms (`No-Go` for any live semantic dependency; zero live deps added). | Default-stat seven-day survival or causal benefit of curated memory (live `#1415`–`#1417`, `#164`, and `#666` checks are reported separately in `#1424` Stage 2 below). |
| Multi-start campaign (`#1424` Stage 1 & Stage 2, `984932c4`) and offline Chronicle probe (`#1431`, PRs `#1436`/`#1437`): [`#1424` Stage 1](acceptance/2026-12-16-multi-start-authentic-campaign-stage1-freeze-and-price-1424.md), [`#1424` Stage 2](acceptance/2026-12-17-multi-start-authentic-campaign-stage2-1424.md), and [`#1431` probe](acceptance/2026-12-16-offline-retrospective-chronicle-synthesis-probe-1431.md) | Live-verified, two separate starts (`#1424` Stage 2: frozen overall `Fail` for both starts; Diverse passed `(a)`–`(e)` with supplemental Q4 verification); offline (`#1431`) | `#1424` Stage 2 ran Reference (`57.42 h`, `2,028` dec, `$16.99`) and Diverse Wilderness (`27.87 h`, `2,333` dec, `$19.70`) on clean `984932c4` (`$36.69` total, both ledgers revoked, `0` deaths, `0` frame evictions, `6/6` `100%` `#1415` drains, `229/229` `#1417` parity, `0` `#1416` failures, `#164` rewrites `8.70‰`/`7.08‰`, `#666` transfer supported, `#445` cut leaf deferred). Frozen adjudication scored both starts `Fail`: Reference failed `(b)` (`16`-watermark parked-`p3` lag) plus original `(f)` packaging, while Diverse passed `(a)`–`(e)` and failed original `(f)` packaging; post-sealing Q4 verification passed `100%` separately. `#1431` (`$0.00`, `0` PNGs) ranked Curator-only `1st` (`4/5` clarity) over Curator+Working State (`3/5`, `4/4` failures). | Causal attribution of starting customization, resolution of parked-`abandon_when` lag, multi-start Chronicle transfer (`#1438`), or `#143` Chronicle UI readiness (parked pending human-voice separation, Clock-4 slicing, and entailment checks). |

Delivered means SDL events were handed over. It does not mean the application
consumed them, saved a character or achieved an objective. Exact receipts,
original PNGs and player claims stay distinct. Unknown or partial input permanently
stops further input and is collected by its original ID without replay.

## How development reaches acceptance

[Development-first delivery](workflows/development.md#development-first-delivery)
uses focused checks and coherent committed checkpoints for authentic play.
Source tests, compiled native interoperability, actual game outcomes, independent
review and protected CI are separate evidence lanes. A fixture cannot substitute
for failed gameplay. Keep every failed or abandoned chain and its original limits.
The [acceptance index](acceptance/index.md) lists the evidence; GitHub owns execution
and remaining gates.

## Current direction and decisions

[ADR006](decisions/006-computer-control-boundary.md) explains the selected boundary;
[#164](https://github.com/CVX-Hull/enactive/issues/164) and
[#445](https://github.com/CVX-Hull/enactive/issues/445) own cadence and curated memory
and programs; the campaign outcome [#136](https://github.com/CVX-Hull/enactive/issues/136)
core closed on the [7 December 2026 owner decision](decisions/owner-decisions.md#accept-1170-bd781801-and-close-core-2026-12-07).
Independent survival campaigns beyond it are not implied by the boundary.
The [16 December 2026 strategic roadmap decision](decisions/owner-decisions.md#short-mid-long-term-roadmap-chronicle-and-frontier-recheck-2026-12-16)
([frontier study](acceptance/2026-12-16-strategic-roadmap-ai-velocity-and-emergent-narrative-research.md))
sets the short-, mid-, and long-term horizon gates and periodic frontier re-check rhythm;
the [16 December `#1431` human adjudication](decisions/owner-decisions.md#chronicle-probe-1431-human-adjudication-and-human-voice-rule-2026-12-16)
keeps `#143` Chronicle UI parked until future synthesis satisfies non-technical human-voice
separation, strict delivery-clock slicing, and automated claim-level entailment checks,
and the fulfilled [Option A Stage 2 decision](decisions/owner-decisions-archive.md#approve-1424-stage2-option-a-envelope-2026-12-16)
([`#1424` Stage 2 measurement](acceptance/2026-12-17-multi-start-authentic-campaign-stage2-1424.md))
settled both starts (`$36.69` combined, both ledgers revoked, zero active spend envelopes).

Each development run freezes its route and configuration; the
[development-run method](development-runs.md) says how comparisons are measured and
recorded. The [run evaluator](contracts/evaluation-record.md) scores runs from recorded frames
and traces, and the [spectator](components/spectator.md) presents them.

## How you stay in control of the project

Use the [Project](https://github.com/users/CVX-Hull/projects/2) for priorities and open
work, the [acceptance index](acceptance/index.md) for evidence, and the [documentation map](documentation.md) for
review. The lead owns design, integration and verification; the deciding player
owns routine tactics and interpretation. [Setup](setup.md) and the
[runbook](runbook.md) explain project-local operation and exact cleanup.
