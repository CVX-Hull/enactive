---
owner: lead
status: historical
kind: run
date: '2026-12-31'
scope: 'Milestone #19 closeout (#1740, #1741, #1742, #1690, #1743) and #1602 40-hour occupied lead-time rollup: governance cuts, native bridge diagnostics, gpt-6-luna screen No-Go, clean-seed uptake pilot, and fresh Wilderness default-stat lineage (Literberry)'
---

# Milestone `#19` shipped governance cuts (`#1740`) and native bridge diagnostics (`#1741`), recorded `No-Go` on `openai/gpt-6-luna` (`#1742`) and unexercised `#1690` uptake, and stopped `Literberry` (`Wilderness`, `8/8/8/8`) on `s03` character death at `25.22` game-h (`#1743`)

## At a glance

1. **Wave 1 engineering (`$0`):**
   - **`#1740` ([PR #1745](https://github.com/CVX-Hull/enactive/pull/1745), merged `ba5ae54b`):** Trimmed `docs/decisions/owner-decisions.md` (`334,868` → `209,717` bytes, keeping standing `#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12` clauses active), narrowed `C-BOUNDARY` (`tests/test_host_neutrality.py` `875` → `126` lines, preserving `14/14` Import Linter contracts, `test_player_isolation.py`, code coupling tests, and executable prompt scans under `C-LLM-SURFACES`), codified streamlined milestone ceremony, and preserved the standing naming rule enforced via `C-REVIEW`.
   - **`#1741` ([PR #1746](https://github.com/CVX-Hull/enactive/pull/1746), merged `678d4765`):** Added off-callback detached process-lifetime `enactive-bridge-stage` JSON logging (`4 MiB` cap including truncation marker, `"id":null` on idle faults) in `harness/computer/native/bridge.mm`, `NativeChannel.first_fence()` in `harness/computer/channel.py`, and custody-isolated `native-diagnostics.json` (`native-diagnostics/1`) published after `receipt.json` in `tools/campaign_run.py`. Rebuilt clean-`main` adapter `bridge.dylib` (`35fcfece…`, `source_dirty: false`) and verified `computer_pipeline_check` (`13` parsed stage lines). Note: the prepared `Cataclysm.sh` wrapper redirects `stderr` to `.runtime/logs/game.log` (`S_ISREG`), so real-game stage lines land there rather than `native-console.log`.
2. **`#1742` (`openai/gpt-6-luna` offline 4-request screen) — Strict binary `No-Go` (`$0.018720655` settled, `$0.00` exposure, revoked):**
   - Worst-case broker per-request hold (`openai/gpt-6-luna`, `default` tier, `922k` prompt / `16,384` completion, long-tier override `>= 272k`) was `$0.242788` (`> $0.05`). The owner authorized a `$1.00` broker envelope matching `#1714` with a `$0.05` settled operator stop ([archived decision](../decisions/owner-decisions-archive.md#gpt-6-luna-screen-1742-broker-envelope-2026-12-30)).
   - Against the frozen `#1714` rubric (`7142e998…`, `100%` exact `system` and cut-briefing SHA-256 matches on sealed `#1695` fixtures), `3/4` passed (`s02-r82`, `s03-r408`, `s02-r380`) and **`s02-r381` failed** (omitted required `intent` on `update_plan`: `jsonschema` error `$: 'intent' is a required property`), despite `98.71%` prefix cache reuse (`64,580 / 65,424`). Median latency was `4.46 s` headers / `5.78 s` total (not faster than `openai/gpt-6.1-terra` Medium's `4.09–4.67 s`).
   - Enforced strict binary `No-Go`: **zero live trial**; `openai/gpt-6.1-terra` Medium stayed frozen for `#1690` and `#1743`.
3. **`#1690` (`m19-uptake-1690-s01`, single-sitting uptake-only `P-ISOLATION` exception) — Clean delivery, unexercised uptake, live `#1741` smoke test passed (`$3.0106377` settled, revoked):**
   - Step 1 (`$0` dry fixture) confirmed `delivered-knowledge/7` (`v1`, `toilet-liquid-pour-into-held-vessel`) exported with zero world-bound text leaks (`seen.order: [3, 1, 128]`, `coverage.last_step: 128`, `citation_source_ids` retained) and `player_source` cleanly returned `status='unavailable'`, `reason='unknown-or-out-of-scope'` for absent donor IDs.
   - Step 2 ran `1` sitting on clean `main` (`678d4765`, `bridge.dylib` `35fcfece…`, `432` LLM requests, `412` settled ops, `0` `above_hold`, `0` `missing_usage`, live `spectator-probe/2` `ok: true`, `bleed_pixels: 0`). The fact was delivered cleanly in `3` briefings (`L14`, `L2169`, `L4011`) with zero world-bound or donor-PNG leakage. **Uptake was unexercised (`0` toilet water-transfer encounters, `0` `player_knowledge_read` calls, `0` citations; single `player_knowledge_query("evac shelter")` returned `hits: []`).** Strict 1-sitting rule: no retry.
   - Live `#1741` smoke test recorded `9,997` valid JSON `enactive-bridge-stage` lines (`1,888/1,888` paired requests, `p50=27 ms`, `p95=373 ms`, `p99=412 ms`, `max=1,928 ms`, `0` stalls) and `native-diagnostics/1` pinpointed the terminal `SIGTERM` after `Custodian closeout`.
   - **Two honest pilot setup defects (both prevented in `#1743`):** (a) passing `k_root/cdda` instead of `k_root` to `Repository(...)` nested a `cdda` gitlink (`160000`) inside `v0`, causing the live curator to stop after `2` zero-cost aborts; (b) `finish_reserve_usd=$2.00 < $2.74788` (single-lane max player hold) fired `finish-reserve-exhausted` `4.86 s` after `finish-up-request.json` (`incomplete` / `failed_post_actor`, `normal_native_exit_zero: false`). `Trainer` save was archived SHA-256-verified to `.runtime/archive/m19-uptake-1690-s01-Trainer/`.
4. **`#1743` (`m19-wilderness-1743`, `Literberry`, `Owen Meyer`) — Fresh `#1519` `Wilderness` default-stat lineage stopped cleanly on `s03` character death at `25.22` game-h (`$16.240142225` settled, revoked):**
   - Frozen `openai/gpt-6.1-terra` Medium, unchanged [`docs/player-guide.md`](../player-guide.md), zero gameplay hints, non-fullscreen windowing, empty `.runtime/user/save/` (`#1727`), clean `v0` tree (zero gitlink), `spend-authorization/4` (`$35` limit / `$10` finish reserve / `--commitment-stop-usd 10.5 → 15.5 → 24.9`). Expiring `#1519` opening constraint: `Wilderness` mainland (`Campground` selected; `Strength/Dexterity/Intelligence/Perception` all `8`, `traits: None`, `Survivor` on `Points`, zero extras).
   - **`evaluate-lineage` (`s01`–`s03`):** **`25.22` game-h (`90,793` s, `2,541` decisions, `35.73` s/dec, `17.995` h / `71.4%` long activities, `3` admissions)**, `2/2` zero-gap drained `publication_carry` matches (`v32`, `v86`, `same_identity: "unknown"`), **`lineage.day_check`: `passed: true`** (`crossing_seq: 986`, `24.057` h, `severe: []`), **`0` silent plan drops (`93/93` `update_plan`)**, **`3/3` live `spectator-probe/2` `ok: true` (`bleed_pixels: 0`)**, `0` `above_hold`, `0` `missing_usage`, `0` unresolved exposure, and `normal_native_exit_zero: true` (`native_signals: []`) on all `3/3` sittings.
   - **Strict binary `C-STUDY` stop rule (b) — Character death:** `Owen Meyer` died on `Spring day 62, 9:13:13 AM` (`1 day, 1 h, 13 m`, `1` kill, feral human attacks). Honest `player_finish` (`cannot_continue`, zero replacement life); final Quit confirmation (`op_seq: 172`, `a5652a2796b2426d8860f79af906205c`) recorded as `terminal_unacknowledged_input` with unknown delivery (no replay; custody independently verified `normal_native_exit_zero: true`), settled and drained through `op_seq: 171` to `v93`, immediate revocation (`auth-m19-wilderness-1743`), and SHA-256-verified archive to `.runtime/archive/m19-wilderness-1743-s03-Literberry/`. **Default-stat 7-day (`168 h`) survival verdict: `NOT REACHED` (`25.22 h < 168 h`, character death in `s03`).**
   - **`#1741` bridge diagnostics across `s01`–`s03`:** `51,315` valid JSON lines (`0` faults, `0` stalls), and `s02` cleanly enforced the `4 MiB` cap (`4,194,230 <= 4,194,304` B **including** `{"ev":"truncated","cap_bytes":4194304}`).
5. **Spend summary (against the `$200.00` standing cumulative ceiling):**
   - **Milestone `#19` new API spend:** `$0.018720655` (`#1742`) + `$3.010637700` (`#1690`) + `$16.240142225` (`#1743`) = **`$19.269500580`** (`$0.00` unresolved exposure; all authorizations revoked).
   - **Cumulative standing spend (M14–M19):** `$60.791289350` (M14–M18) + `$19.269500580` (M19) = **`$80.060789930 / $200.00` (`40.03%` used; `$119.939210070` remaining, `$0.00` unresolved exposure)**.
6. **`#1602` 40-hour block rollup (`2,400 m` budget, recomputed from live GitHub issue lines):**
   - `78` live issue lines (`0` unparsed) summed **`1,914 m`** (`636` meas / `1,278` est) before `#1743`; adding `#1743` (`gameplay 35m estimated, shared 25m estimated`) gives **`1,974 / 2,400 m` (`82.25%` used; `426 m` remaining)** (`636` meas / `1,338` est). See table below; `PR #1699` remains unmeasured.

**Not shown.** Default-stat 7-day (`168 h`) survival remains **unqualified** (`Willowdale` reached `155.764` h before an unexplained `s06` timeout; `Literberry` `Wilderness` died at `25.22` h in `s03`). `#1690` did not exercise a toilet water-transfer opportunity (uptake-only, non-causal). `#1742` `openai/gpt-6-luna` was `No-Go` with zero live trial. `same_identity` stays `"unknown"` across Resume boundaries. Underlying cause of `Willowdale` `s06`'s 15 s timeout remains unexplained (none recurred across `12,000+` `#1741`-instrumented native requests in `#1690` + `#1743`). `#143` video and `#191` second-game remained at `0%` throughout `#1602`.

## `#1742` — `openai/gpt-6-luna` 4-request offline screen (`No-Go`)

Rubric SHA-256: `7142e99808884e3d6c735d957b5e608dee6a04a1f6a394544fb27cdc690a0dcd`. All `4/4` returned HTTP `200` on `OpenAI` `default` tier (`$0.018720655` settled, `0` `above_hold`, revoked).

| Fixture | Headers / Total (ms) | Prompt (cached / write) | Reasoning tokens | Cost (USD) | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| `screen1742-1-s02-r82` | `3,703.94` / `6,134.21` | `42,645` (`0` / `42,642`) | `90` | `$0.00552705` | PASS (`update_plan`, non-destructive) |
| `screen1742-2-s03-r408` | `2,488.01` / `2,794.10` | `45,567` (`7,814` / `37,750`) | `0` | `$0.00482469` | PASS (`computer_input`) |
| `screen1742-3-s02-r380` | `5,225.48` / `5,424.00` | `64,583` (`7,814` / `56,766`) | `148` | `$0.00727119` | PASS (`computer_input`) |
| `screen1742-4-s02-r381` | `7,328.86` / `9,543.65` | `65,424` (`64,580` / `841`) | `397` | `$0.001097725` | **FAIL** (`update_plan` omitted required `intent`) |

## `#1743` — `Literberry` (`m19-wilderness-1743`) sitting & bridge summary

Per-sitting receipt spend, attempt counts, and wall seconds live in [`data/evaluation/runs.jsonl`](../../data/evaluation/runs.jsonl); headline evaluator metrics (`core=6`, `binding=cdda:3`) live in [`data/evaluation/run-metrics.jsonl`](../../data/evaluation/run-metrics.jsonl).

| Sitting | Outcome | Wall (m) | Ops | Curator (`v`, drain) | `update_plan` | Bridge rows / bytes / trunc / faults | Bridge p50 / p95 / max (ms) | `spectator-probe/2` (UTC) |
| --- | --- | ---: | ---: | --- | --- | --- | --- | --- |
| `m19-wilderness-1743-s01` | `orderly_stop` | `82.7` | `819` | `v32` (`drained`) | `30/30` | `23,366` / `3,730,963` / `0` / `0` | `28` / `419` / `2,911` | `05:00:48.9Z`–`05:00:51.4Z` (`ok`, `bleed 0`) |
| `m19-wilderness-1743-s02` | `orderly_stop` | `160.5` | `1,554` | `v86` (`drained`) | `60/60` | `26,262` / `4,194,230` / `1` / `0` | `29` / `411` / `2,825` | `06:25:27.2Z`–`06:25:32.3Z` (`ok`, `bleed 0`) |
| `m19-wilderness-1743-s03` | `completed` (death) | `17.8` | `171` | `v93` (`drained`) | `3/3` | `1,687` / `270,146` / `0` / `0` | `75` / `438` / `770` | `09:07:42.7Z`–`09:07:48.1Z` (`ok`, `bleed 0`) |

All three sittings recorded `first_fence: native_eof`, `normal_native_exit_zero: true`, `native_signals: []`, `0` `above_hold`, and `0` `missing_usage`.

## `#1602` 40-hour occupied lead-time closeout (`2,400 m`)

| Bucket | Target | Recorded (meas / est) | Remaining vs. target |
| --- | --- | ---: | ---: |
| Gameplay and autonomy | 45% · `1,080 m` | `1,102 m` (`538` / `564`) | `-22 m` (`+170 m` w/ returned `memory`) |
| Memory and continuity | 15% · `360 m` | `168 m` (`0` / `168`) | `+192 m` |
| Useful responsiveness | 20% · `480 m` | `169 m` (`59` / `110`) | `+311 m` |
| Live spectator and control | 10% · `240 m` | `150 m` (`4` / `146`) | `+90 m` |
| Shared engineering and admin | 10% · `240 m` | `385 m` (`35` / `350`) | `-145 m` |
| Video and second-game | 0% · `0 m` | `0 m` (`0` / `0`) | `0 m` |
| **Total** | **100% · `2,400 m`** | **`1,974 m` (`636` / `1,338`)** | **`+426 m`** |

## Evidence packs

Sealed in [the evidence index](../../data/evidence/index.json):
- Offline screen: `m19-offline-screen-1742`
- Uptake pilot: `m19-uptake-1690-s01`
- `Literberry` sessions: `m19-wilderness-1743-678d4765-s01`, `m19-wilderness-1743-678d4765-s02`, `m19-wilderness-1743-678d4765-s03`
- Review pack: `m19-wilderness-1743-678d4765-review` (revoked `auth/ledger.sqlite3`, `uptake-auth/ledger.sqlite3`, drained `v93` `knowledge/v93-cdda.bundle`, `audit/evaluate-lineage-s01-s03.json`, `probes/`, `bridge/`)
- Q4 pack: `m19-wilderness-1743-q4-review` (`s01`–`s03`)
