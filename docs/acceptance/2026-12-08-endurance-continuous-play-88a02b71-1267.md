---
owner: lead
status: historical
kind: measurement
date: '2026-12-08'
scope: 'Live #1267 Stage 2 Option A endurance attempt 1 measurement on clean main 88a02b71 (Session 1 6e249199, Morgan, orderly_stop under Stop Rule 3 character death at Spring day 61 9:35:30 AM, 1.592 h in-game, 351 hands-on decisions, 8 covered cuts, 0 key-grammar errors, v0..v16 curator drained with 86 facts / 69 world facts / 0 articles, live Sleep OFF, $2.4000251 settled across 471/471 holds, 0 missing_usage, revoked zero rollover, 647 sealed files verified --full) with offline #1269 endurance-eval/1 and sleep-shadow-replay/1 scoring: all three preregistered endurance questions Inconclusive due to early Stop Rule 3 death'
---

# Endurance continuous-play measurement (#1267, `88a02b71`)

## At a glance

- **Executed `#1267` Stage 2 Option A (attempt 1)** on clean `main` (`88a02b7161d894d94b278c33c030b043e907a9c6`, `source_dirty: false`, zero production/contract/dependency diff from qualified code baseline `9cc4a55f`) under the owner's 8 December 2026 Option A approval (`$48.00` single-pool rolling `spend-authorization/3` envelope `auth-1267` `8a798761dd9c31879276f2fc59b99cf3`, `finish_reserve_usd: "3"`, `72 h` UTC expiry `2026-12-12T00:26:10Z`, zero rollover, active paid lanes `player` + `curator`, **live Sleep note delivery held OFF**; [archived `auth-1267` envelope](../decisions/owner-decisions-archive.md#used-1267-option-a-envelope-88a02b71-2026-12-08)).
- **Session 1 (`6e24919980ee4f79b81d1833f2d1eb2b`, `endurance-continuous-play-1267-s01`, survivor Morgan, standard `S2` `8/8/8/8` Evacuee / Shelter / Survivor) ended cleanly under Stop Rule 3 (character death) with zero engineering or billing defects:**
  - **Gameplay & Stop Rule 3 trigger:** Morgan looted the evac shelter basement, spoke with Korey, scouted the forest and wetland (collecting 34 cattail stalks), spotted a mi-go 59 tiles southeast and retreated back to evac shelter A-23 (`9:24:50 AM`), then fled southwest after Korey died and zombies/the mi-go pursued. At `+35:47` (`Step 348`, `Spring, day 61, 9:35:30 AM`, `1.592 h` in-game), Morgan died to the mi-go and a decayed zombie (`"Open diary for the last time?"`, `limbs: 6 critical`, evaluator `outcome: "died"`, `censor_reason: "died"`). Per Stop Rule 3, the lead immediately issued `finish-up-request/1` (`6a4dad449d59d89dfe77cb0767e8a902`, `cause: "operator"`), closing cleanly with `outcome: "orderly_stop"`, `pause: false`, `normal_native_exit_zero: true`, `native_absence_verified: true`, `deciding_hosts_quiescent: true`, `input_authority_revoked: true`, `store_seal: {sealed: true, settled_through: 352, wal_bytes: 0}`, `board_tip: v17` (`5806f99b...`), and `lineage-head/3` cleanly advanced (`claim: null`).
  - **Exposure (`endurance-eval/1`):** `371` foreground turns / attempts, **`351` hands-on decisions** (`1,491` non-wait input actions), `8` covered `#1118` context cuts (`0` uncovered cuts), `1` actor, `0` handoffs/Resumes, `2,212.947 s` (`36.88 min`) wall time, `1.592 h` in-game (`start_game_time: 5,212,800` -> `end_game_time: 5,218,530`).
  - **Post-Wave-1/2 behavioral validation (`#1264`, `#1265`, `#1266`, `#1269`):**
    - **`#1264`:** **`0` `player-error/2` tool errors** and **`0` bare modifier-key errors** across all `371` turns (`1,491` actions); only `1` host `tool-refused` event occurred in the entire session (`request-370` `player_finish` `orderly-stop` obligation check, followed by clean `request-371` `player_finish` `external_stop_complete`); Morgan adapted to threats by retreating instead of stopping prematurely; **`0` wait-only or unchanged-frame stall episodes (`>= 3` consecutive inputs)**.
    - **`#1265`:** Curator ran cleanly through **`v0..v16`** (`352/352` ops covered, `drain.state: "drained"`, `rate_breaker: closed`, `0` failures), publishing **`86` facts (`69` world-scoped) and `0` articles** under the keyed-fact default for volatile world state; `trace-projection/4` verified **`0` privacy leaks** across `358` projected files (`9cd1f39f...`).
    - **Live spectator & Sleep-OFF verification:** Three live read-only `tools/spectator_probe.cjs` captures (`s01-early`, `s01-mid`, `s01-late`) all returned **`ok: true`**, `sleep_consolidation.source_status: "missing"`, `intermediate_commits_without_bytes: 0`, and `0` console/page/request/blocked-mutation errors.
- **Total broker-tracked spend: `$2.4000251` of `$48.00` (`471/471` settled holds, `0` `missing_usage`, `0` active holds, `0` provider errors, `0` retries):** `$1.86416900` player (`371` settled holds, exact match with `receipt.json` `spend.reported_usd: "1.864169"`, `spend.complete: true`, `unreported_attempts: 0`, `finish_spent_or_held: "$0.00521505"`), `$0.535856100` curator (`100` settled holds), and `$0.00` Sleep (`0` holds). Envelope `auth-1267` was revoked immediately with **`$45.5999749` unused and zero rollover**.
- **Preregistered endurance questions (`tools.endurance_eval`, `endurance-eval/1` + `tools.curator_host.sleep --shadow-replay`, `sleep-shadow-replay/1`) — all three Inconclusive due to early Stop Rule 3 death:**
  1. **Difficulty Recurrence & Sleep Counterfactual Value (`difficulty_recurrence`):** `1` signal occurrence, `0` cross-boundary recurrences, `0` paired negative controls; `1/1` offline Sleep shadow range fit `< 5%` RSI (`0.1418%` reserved RSI tax ratio, `19,778` bound tokens of `697,419` budget tokens, `actual_sleep_tokens: 0`). **Inconclusive** (ended at `351` decisions / `1.592 h` before multi-boundary endurance exposure).
  2. **Briefing Overflow & World Articles (`briefing_omissions`):** Active world facts overflowed `> 24` (`69` world-scoped facts by `v16`), yielding `110` omission instances across `37` distinct omitted facts in `9` briefings (`10` same-epoch discoveries / `10` distinct discovery events, `4` discovered before a decision, `100` undiscovered, `0` world articles). **Inconclusive** (halted in Session 1 before multi-day exposure, though confirms `> 24`-fact overflow already emerges inside a single 37-minute session).
  3. **Interrupted Goals & Working-State/2 Utility (`interrupted_goals`):** `2` distinct parked items (`p2`, `p3`) with `5` `recheck_when` snapshots (Morgan organically parked `p2` during wetland scouting, resumed `p2` upon spotting the mi-go, and parked `p3` with explicit `recheck_when` and `stop_when`), `0` cross-boundary carry opportunities because Session 1 ended in death before any handoff or Resume. **Inconclusive** (no cross-boundary actor/Resume carry occurred, though in-session organic `parked` + `recheck_when` behavior was clearly exercised).
- **Next step held at `$0.00`:** `#1267` remains open with `decision-needed` pending owner approval of a fresh finite `C-SPEND` envelope for a new unseen world/survivor to reach multi-day endurance play (zero rollover from revoked `auth-1267`).

[Issue #1267](https://github.com/CVX-Hull/enactive/issues/1267) · [Parent outcome #1263](https://github.com/CVX-Hull/enactive/issues/1263) · [Governing Stage 1 freeze](2026-12-08-endurance-continuous-play-freeze-and-price-1267.md) · [Archived `auth-1267` envelope](../decisions/owner-decisions-archive.md#used-1267-option-a-envelope-88a02b71-2026-12-08) · [7 December endurance decision](../decisions/owner-decisions.md#pre-long-run-behavioral-package-and-endurance-questions-2026-12-07) · [Evidence index](../../data/evidence/index.json)

## Launch checkpoint and sealed evidence inventory

Clean `launch_sha` `88a02b7161d894d94b278c33c030b043e907a9c6` (`source_dirty: false`) had zero diff from qualified `9cc4a55f` across all production runtime, contract, native, and dependency paths. Exact-HEAD SDL adapter compiled at `.runtime/computer-builds/88a02b7161d894d94b278c33c030b043e907a9c6/` (`bridge.dylib` `9db0bd5ed842af8f5d04ebf27841e931240373d144cd3bf527620bb6d6667564`, `fixture` `bd1ad2e6a9928a84123378b9d88b76a98fa79a2598ab35d8e85ca7beece57877`, byte-identical native inputs).

Both studies were sealed via `python -m tools.evidence seal` and verified via `python -m tools.evidence verify --full` (**`235/235` studies consistent; `647` newly sealed files**):

| Study | Files | Bytes | Manifest SHA-256 | Contents |
| --- | ---: | ---: | --- | --- |
| `endurance-continuous-play-1267-88a02b71-s01` | 451 | 67,429,926 | `fd5e6ae0645b63fab2f951c4119dbd7ba2aafc0462a742408c3cf6d8c2a888dd` | Session 1 (`6e24919980ee4f79b81d1833f2d1eb2b`, `claim_id: 6c7a4bc892624cd8ae52b92be13be828`, `orderly_stop` under Stop Rule 3 death, `v0..v16` drained, `v1..v17` Board commits, sealed `session.sqlite3`) |
| `endurance-continuous-play-1267-88a02b71-campaign` | 196 | 6,140,417 | `3a2f4563418b934bb11c029129361b4e1646825824439c116da89d6fe7148285` | Revoked `auth-1267` ledger, `curator-knowledge/7` (`v0..v16`), `lineage-head/3`, three live `spectator-probe/1` captures (`s01-early`, `s01-mid`, `s01-late`), `dev-run/4` staging ledger, `run-metrics/2`, `5-cdda-3.sqlite3`, `trace-projection-check.json`, post-death save snapshot |

## Spend and runtime accounting

| Lane | Holds | Settled USD | `missing_usage` holds | Notes |
| --- | ---: | ---: | ---: | --- |
| `player` | 371 | `$1.86416900` | 0 | Exact match to `receipt.json` `spend.reported_usd: "1.864169"` (`complete: true`, `unreported_attempts: 0`, `$0.005311/decision`, finish reserve drawn `$0.00521505`) |
| `curator` | 100 | `$0.535856100` | 0 | `v0..v16` Flex curator (`drain.state: "drained"`, `352/352` ops covered, `0` failures) |
| `sleep` | 0 | `$0.00` | 0 | Live Sleep note delivery held OFF per frozen `#1267` protocol |
| **Total (`auth-1267`)** | **471** | **`$2.4000251`** | **0** | **`$45.5999749` unused of `$48.00`; revoked immediately, `active_holds: 0`, zero rollover** |

## Offline endurance evaluation (`endurance-eval/1`) and Sleep shadow replay (`sleep-shadow-replay/1`)

Executed read-only at `$0.00` against `.runtime/evidence/endurance-continuous-play-1267-88a02b71-{s01,campaign}/` (zero mutations to sealed evidence or lineage state):

### Exposure summary

| Session | Foreground turns | Hands-on decisions | Input actions | Actors | Handoffs | Cuts | Resumes | Wall seconds | Elapsed game hours |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `6e24919980ee4f79b81d1833f2d1eb2b` | 371 | 351 | 1,491 | 1 | 0 | 8 | 0 | 2,212.947 | 1.592 |
| **Lineage** | **371** | **351** | **1,491** | **1** | **0** | **8** | **0** | **2,212.947** | **1.592** |

### Preregistered question outcomes

| Preregistered question (`endurance-eval/1` key) | Observed sealed evidence | Disposition |
| --- | --- | --- |
| **1. Difficulty Recurrence & Sleep Counterfactual Value** (`difficulty_recurrence` + `sleep-shadow-replay/1`) | `1` signal occurrence (`request-370` `orderly-stop` closeout refusal), `0` cross-boundary recurrences, `0` paired negative controls. Offline Sleep shadow replay (`sleep-shadow-replay/1`) packed `1/1` fitting range within `< 5%` RSI (`reserved_token_bound: 19,778` of `697,419` budget tokens, `reserved_rsi_tax_ratio: 0.001418`, `actual_sleep_tokens: 0`). | **Inconclusive** (halted at `351` decisions / `1.592 h` by Stop Rule 3 death before multi-boundary exposure; keep live Sleep OFF and defer retirement decision). |
| **2. Briefing Overflow & World Articles** (`briefing_omissions`) | Curator published `86` facts (`69` world-scoped) and `0` articles across `v0..v16`, overflowing the `24`-fact briefing cap inside Session 1: `9` briefings recorded `110` omission instances across `37` distinct omitted facts (`10` same-epoch discoveries / `10` distinct discovery events, `4` discovered before a decision, `100` undiscovered, `10` shown in later briefings, `0` missing snapshots). | **Inconclusive** (halted in Session 1 before multi-day exposure; keep short world articles and atomic repair unchanged pending multi-day trace adjudication). |
| **3. Interrupted Goals & Working-State/2 Utility** (`interrupted_goals`) | `17` working-state commits (`v1..v17`), `2` distinct parked items (`p2`, `p3`) with `5` `recheck_when` snapshots, `8` earned `ok` `source_id` refs. Morgan organically parked `p2` while scouting the wetland, resumed `p2` upon spotting the mi-go, and parked `p3` with concrete `recheck_when` and `stop_when`. `0` cross-boundary carry opportunities occurred because Session 1 ended in death before any handoff or Resume. | **Inconclusive** (no cross-boundary actor/Resume carry occurred due to Stop Rule 3 death; keep `player-working-state/2` unchanged). |
| **Polling ergonomics** | `0` wait-only stall episodes (`>= 3` consecutive completed wait-only inputs) and `0` unchanged-frame stall episodes (`>= 3` consecutive unchanged-frame inputs) across all `351` completed inputs. | **Retain zero new polling machinery.** |

## Operational hygiene and post-run cleanup

- **Live spectator probes (`spectator-probe/1`):** All three live captures (`s01-early`, `s01-mid`, `s01-late`) passed `ok: true` with `curator.sleep_consolidation.source_status == "missing"`, `working_state.intermediate_commits_without_bytes == 0`, and zero console, page, failed-request, or blocked-mutation errors. Because the curator organically authored `0` articles in `v0..v16` (and live `/api/view/run/<session>/knowledge` returned `v13` event/snapshot metadata without article rows), live article `fact_ids` rendering remains covered offline by `tests/test_viewer_api.py` and `tests/test_viewer.cjs`.
- **Privacy & custody:** `trace-projection/4` produced `358` projected files (`9cd1f39fb329d09cfb49deb8aeb8e99e5fde63c77c2e4e405fab8ac13b6a04fb`) with `0` working-state, `update_plan`, or operational-notes leaks.
- **Transient cleanup:** After sealing and `tools.evidence verify --full` (`235/235` passing), transient `.runtime/` working copies (`.runtime/user/save/`, `.runtime/computer-sessions/endurance-continuous-play-1267-s01/`, `.runtime/spend-authorizations/auth-1267/`, `.runtime/lineages/610c1ac00469008114d4495d9fb92539/`, `.runtime/knowledge/endurance-continuous-play-1267/`, `.runtime/staging-1267-88a02b71/`, `.runtime/staging-runs-1267-88a02b71.jsonl`, and `.runtime/spectator-probes-1267-88a02b71/`) were cleared so the workspace is spotless and ready for whatever fresh envelope the owner chooses next.
