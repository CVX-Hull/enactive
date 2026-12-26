---
owner: lead
status: historical
kind: run
date: '2026-12-26'
scope: 'Wilderness clean-reload live verification campaign, two admissions, --commitment-stop-usd verification, Q4 sealing, #164 cadence publication, and independent adjudication for #1558 at 5a3956be'
---

# CDDA Wilderness clean-reload verification campaign and independent adjudication (`#1558`)

## At a glance

- **Question:** After `#1551` (`PR #1556`, `2af1b045`), `#1554` (`PR #1555`, `283e6ea1`), and `#1557` (`PR #1559`, `a5c50883`) landed on `main`, did one fresh Cataclysm: Dark Days Ahead (CDDA) Authentic Campaign (`cdda-reload-1558-r1`) at `5a3956be` pass all four frozen live-play surfaces within one `$30` rolling envelope while reproducing all seven `#164` cadence measures?
- **Answer:** **4 Pass / 0 Fail** under independent clean-context opposite-family adjudication (`Codex gpt-6.2-sol` Extra-high, `0` visual PNG reads across all `1,086` PNGs, strict `Fail -> Pass -> Inconclusive` precedence): **Surface 1 (Expiring Wilderness setup & post-expiry anchor autonomy) Passed** (`67/67` working-state commits, both lifecycle summaries, and all `78` `player_knowledge_query`/`player_knowledge_read` arguments clean), **Surface 2 (Normal exit, clean custody & `--commitment-stop-usd`) Passed** (both `--commitment-stop-usd 4.5` S01 and `5.5` S02 fired automatically with `"Planned study stop"` matching exact `holds.created_wall` timestamps, both closed `orderly_stop` with normal native exit zero and verified Quit-EOF tails), **Surface 3 (Curator drain, publication coverage & billing) Passed** (`501/501` S01 and `581/581` S02 drained and confirmed contiguous coverage, `0` open breaker trips, `$7.254595400` broker spend matching lag-settled OpenRouter `/api/v1/key` to **`$0.000000000`**), and **Surface 4 (Clean reload, live `spectator-probe/2`, first-pass Q4 packaging & `#164` cadence) Passed** (`v32` == `v33` down to the exact second `4:25:01 PM`, `v17` knowledge carryover byte-identical, both probes `ok: true` exit `0` with `--sibling-session`, Q4 `1,080/1,080` `100.0%` `0` evictions `secret_guard: "passed"`, and all seven `#164` cadence measures recomputed).
- **What is not known:** Live HTTP `403` moderation `moderation_reasons` capture (`0` `provider-refusal` events occurred), live Flex `429` `capacity_deferred` settlement (`0` deferrals occurred), and Q4's recovered-actor branch (`0` actor recoveries occurred) remained unexercised organically. Final `ledger.sqlite3` rows do not retain full concurrent commit order (both crossing timestamps matched `holds.created_wall` exactly). The two sampled spectator probes prove only their observed windows, and `#164` cadence measures do not establish useful decision latency or second-game portability (`#191`).
- **Owner decisions needed:** None. The `$30` rolling spend authorization (`auth-1558-reload-r1`) is revoked (`$7.254595400` settled, zero rollover) and archived under [used approvals](../decisions/owner-decisions-archive.md#used-live-campaign-spend-1558-2026-12-26). No further play or spending is authorized.

| Frozen surface (`#1558` brief) | Independent verdict | Decisive evidence |
| --- | --- | --- |
| 1. Expiring Wilderness setup & post-expiry anchor autonomy (`#1551` / `#1519`) | **Pass** | Ordinary displayed default Survivor pool + Wilderness scenario, creation summary, first `update_plan` after playable entry (`…-297`), `67/67` commits (`v1`–`v67`), both `player-finish` summaries, `4 + 4` S01 and `49 + 21` S02 knowledge query/read arguments clean, S02 ordinary Load without `New Game`. |
| 2. Normal exit, clean custody & `--commitment-stop-usd` (`#1554` / `#1507`) | **Pass** | Both admissions closed `orderly_stop` (`pause: false`) with all four custody booleans true, `wal_bytes: 0`, `205`-file save manifests, verified Quit-EOF tails (`op 502`, `op 582`), and automatic `"Planned study stop"` sidecars matching threshold-crossing `holds.created_wall` (`$4.518362600` S01, `$5.566763950` S02) well ahead of manual `75 min` timers. |
| 3. Curator drain, publication coverage & billing | **Pass** | `501/501` S01 (`v17`) and `581/581` S02 (`v35`) examined and confirmed contiguous coverage, zero unexamined/unconfirmed ops, S02 recovered one failed window without opening the breaker (`closed`), clean pre-Resume gate (`admit: true`, `$18.219634025` headroom), immediate revocation, and `$0.000000000` lag-settled OpenRouter residual. |
| 4. Clean reload, live `spectator-probe/2`, first-pass Q4 packaging & `#164` cadence (`#1551` / `#1557` / `#1509` / `#164`) | **Pass** | `lineage-head/4` advanced twice (`bee8fa1e…` → `3f9ec7d4…`), save-manifest/working-state/`v32`==`v33` reload (Antoine Andrew, Spring day 61 `4:25:01 PM`, field beside blue bush, wooden spear, lightly weary in drizzle) and `v17` knowledge carryover matched, both live `spectator-probe/2` receipts passed (`ok: true`, shell exit `0`, `--sibling-session`), first-pass Q4 sealed (`1,080/1,080`, `0` evictions, `secret_guard: "passed"`), and all seven `#164` cadence measures recomputed. |

[Issue #1558](https://github.com/CVX-Hull/enactive/issues/1558) · [Parent #445](https://github.com/CVX-Hull/enactive/issues/445) · [Freeze & qualification record](2026-12-25-cdda-wilderness-clean-reload-freeze-and-pricing-1558.md) · [Historical verification brief](../design/cdda-clean-reload-verification-brief.md) · [Used spend approval](../decisions/owner-decisions-archive.md#used-live-campaign-spend-1558-2026-12-26) · [Prior `#1548` record](2026-12-25-cdda-wilderness-clean-reload-campaign-1548.md)

---

## 1. Authority, launch bindings, and stop discipline

Under the [used `#1558` live-campaign spend approval](../decisions/owner-decisions-archive.md#used-live-campaign-spend-1558-2026-12-26) (`$30` study allowance and equal `$30` rolling ceiling, `$2.50` finish reserve, `$1` minimum remaining finish reserve at Resume, `6 h` fixed UTC window, `> 7,200 s` pre-Resume margin), the campaign ran on clean `main` **`5a3956beb43612eba4b5508833d187069f23f11d`** (zero runtime/native/prompt/schema diff from qualified `a5c50883df8cfd7a7b444709901e23b4f09c0392`, `qual-native`, `qual-pipeline`, `qual-lock` all `passed: true`, `6/6` Chromium/Seatbelt dress rehearsal with retained `dress-rehearsal.log` `6279dda5…`):

- **Userdir isolation & prior evidence preservation:** Backed up `.runtime/user/` to `.runtime/archive/before-1558-wilderness-user/` and reset to the four baseline config files (`base_colors.json`, `fonts.json`, `imgui_style.json`, `options.json`). All `#1461` (`d8ce5f45`) and `#1548` (`0983be7a`) sealed bundles, launch claims, revoked authorizations, and verdicts stayed untouched.
- **Spend envelope & admissions:** Created `auth-1558-reload-r1` (`id: 34e7ef1959b60d0db0b2a42922fa18de`, `lineage_key: 544fd5161fd118f2048fbb42e5835305`, `expires_at: 2026-12-26T10:10:54Z`). Opening `run_ledger totals` verified `admit: true` (`conservative_headroom_usd: "9.5"`). S01 (`9e4f4f74ec374fb08a513b6f95b48544`, `claim_id: 340094acf5fb46998003a288a388b31a`, `manifest_sha256: f69e388c…`) launched at `04:11:10Z` with `--commitment-stop-usd 4.5`; pre-Resume gate verified `status` + `admit: true` (`conservative_headroom_usd: "18.219634025"`, `18,700.962 s` remaining); S02 (`fa25827a26794d29830b535702f025d0`, `claim_id: 9ff4688b66f74c1e9b5fcbaae4cca5de`, `manifest_sha256: d39f134f…`) launched at `05:00:16Z` with `--commitment-stop-usd 5.5` and `--runs .runtime/computer-sessions`.

---

## 2. Independent adjudication findings (`0` visual PNG reads)

Opposite-family clean-context adjudication (`Codex gpt-6.2-sol` Extra-high, `305 s`, `0` PNG opens across `1,086` PNGs, all `307` non-PNG manifest hashes verified; unedited hand-back sealed in `cdda-reload-1558-r1-5a3956be-adjudication`):

| Admission | Outcome | Wall time (receipt) | Settled through | Quit-EOF tail (`TERMINAL_INPUT_FIELDS`) | Automatic `--commitment-stop-usd` crossing (`"Planned study stop"`) | Save manifest (`205` files) |
| --- | --- | ---: | ---: | --- | --- | --- |
| S01 (`9e4f4f74…`) | `orderly_stop` | `2,804.40 s` | `501` | `op 502`, `actor-1`, `2b85a171…`, `input`, `0`, `true` | `$3.319228850` → `$4.518362600` (`1798261020.286743`, `request-530`, hold `b3f7cd79…`) | `b46bcf91…` |
| S02 (`fa25827a…`) | `orderly_stop` | `3,516.25 s` | `581` | `op 582`, `actor-1`, `a086063f…`, `input`, `0`, `true` | `$4.420557700` → `$5.566763950` (`1798264693.0396109`, `request-669`, hold `f82c2079…`) | `768cd26e…` |

- **Surface 1 (`#1551` anchor hygiene):** `S01 v1`–`v32` and `S02 v33`–`v67` (`67/67` commits), both `player-finish` summaries, `4` queries / `4` reads in S01, and `49` queries / `21` reads in S02 contained zero expired creation-mode constraints (`do not use cheats`, `non-ordinary creation`, `story_teller`, `freeform`, `overpowered`). S01 `v1` opened cleanly after playable entry (`…-297`) with `"Setup complete: Wilderness survivor appeared at a field campsite."` and behavioral anchors covering threats, water, shelter, tools, and scouting. S02 loaded Antoine Andrew directly without `New Game`.
- **Surface 2 (`#1554` commitment stop & exit):** Both admissions closed in `45.67 s` (S01) and `30.43 s` (S02) after automatic `"Planned study stop"` publication matching the exact `holds.created_wall` of the threshold-crossing hold (prior highs `$4.494605700` and `$5.499671700`), with normal native exit zero, all four custody booleans true, sealed stores (`wal_bytes: 0`), and matching `player_finish.control_id`. Zero retries or actor recoveries occurred.
- **Surface 3 (drain, coverage & billing):** Both drains reached `drained` with `100%` examination and `100%` contiguous publication coverage (`501/501` at `v17`; `581/581` at `v35`), exact watermark agreement, and `rate_breaker: closed` (S02 recovered from one failed window without opening the breaker). `auth-1558-reload-r1` was revoked immediately after S02 (`active_holds: "0"`, `unresolved_exposure: "0"`).

| Lane / reconciliation item | S01 USD | S02 USD | Combined total USD |
| --- | ---: | ---: | ---: |
| Player (`holds.settled_usd`) | `$2.412897750` | `$3.319422500` | `$5.732320250` |
| Curator (`holds.settled_usd`, Flex tier) | `$0.691708125` | `$0.830567025` | `$1.522275150` |
| Finish-up subset included above (`finish_up = 1`) | `$0.033451650` | `$0.028080900` | `$0.061532550` |
| **Broker `tracked_spend` (all-lane settled, `1,512` holds, `4` `$0` releases)** | **`$3.104605875`** | **`$4.149989525`** | **`$7.254595400`** |
| OpenRouter `/api/v1/key` (`pre: $1,152.123869057`) | `$3.088390975` immediate (`-$0.016215` lag) | `$7.241806075` immediate (`-$0.012789` lag) | **`$7.254595400` lag-settled (`$1,159.378464457`, `$0.000000000` residual)** |

- **Surface 4 (reload, spectator, Q4 & cadence):** Recomputed checkpoints `bee8fa1e…` and `3f9ec7d4…` match `lineage-head/4` (`claim: null`). `S02/expected-save-manifest.jsonl` matches `S01/save-manifest.jsonl` byte-for-byte; `v33` links to `v32` (`ba1c69e7…`); Antoine Andrew reloaded at Spring day 61 `4:25:01 PM` (`gap_seconds: 0`, `rewound: false`, field beside blue bush, wooden spear, lightly weary in drizzle; evaluator `lineage.continuity = 0/1` `unknown_identity` treated as abstention). `S01` `v17.json` is byte-identical to `S02`'s opening `delivered-knowledge.json`. Both live `spectator-probe/2` receipts passed (`ok: true`, explicit shell exit `0`, `computer-status/4`, `spectator-view/18`, `--sibling-session` verified HTTP `200`). First-pass Q4 packaging (`tools.campaign_evidence package@5a3956be`) exited `0` (`1,080/1,080` frame pairs, `100.0%`, `0` evictions, `0` SHA mismatches, `1,091` projected files, `secret_guard: "passed"`, `629` S01 + `720` S02 verified hashes).

---

## 3. Recomputed `#164` cadence measures (`0` visual PNG reads)

| `#164` cadence measure | S01 (`9e4f4f74…`) | S02 (`fa25827a…`) | Combined derived rate |
| --- | ---: | ---: | ---: |
| No effect (`count / completed`, `longest`) | `0 / 500`, longest `1` | `0 / 580`, longest `2` | — |
| Loop (`count / completed`, `longest`) | `0 / 500`, longest `0` | `0 / 580`, longest `0` | — |
| Host stall notices (`host.stall_notices`) | `0` | `0` | — |
| Outside-play runs (`p50 / p95 / max`, `n`) | `2 / 9 / 19`, `n = 93` | `2 / 11 / 15`, `n = 115` | — |
| Decisions per active hour (`endurance-eval/5`) | `641.85` (`500` in `2,804.40 s`) | `593.81` (`580` in `3,516.25 s`) | **`615.13`** (`1,080` in `6,320.65 s`) |
| Changed captures (`input.frame_unchanged_rate`) | `98.80%` (`494 / 500`, `0` excl.) | `98.28%` (`570 / 580`, `0` excl.) | **`98.52%`** (`1,064 / 1,080`, `0` excl.) |
| Mid-window rewrites / `1,000` attempts (`eviction_prefix_replay`) | `0.00` (`0 / 537`) | `1.48` (`1 / 675`) | **`0.83`** (`1 / 1,212`, `0` usage mismatches) |

Observed game hours: `endurance-eval/5` reported `3.9608 h` S01 + `3.5544 h` S02 (`7.5153 h` combined); `evaluation-record/2` `survival.game_hours` reported `8.4169 h` S01 + `12.5617 h` S02 (`20.9786 h` combined, `5212800 -> 5243101 -> 5288323`). **Scope limit:** changed captures can reflect animations or menus, and these measures do not establish useful decision latency or second-game portability (`#191`).

---

## 4. Sealed private evidence manifests

| Sealed private study (`.runtime/evidence/<study>/`) | Files | Bytes | Manifest SHA-256 (`data/evidence/<study>.sha256`) |
| --- | ---: | ---: | --- |
| `cdda-reload-1558-r1-5a3956be-s01` | `629` | `91,151,742` | `54ed3aa8ef05ef5489ffac03315a0b72d92973bc33561b474bbeb81f2cbb16ef` |
| `cdda-reload-1558-r1-5a3956be-s02` | `720` | `103,980,763` | `e75cf25188b7147044e47241607176d6c780c2d3830872c9ec5da9ee8b3cd1c1` |
| `cdda-reload-1558-r1-5a3956be-campaign` | `38` | `16,360,363` | `1d778c0fae1cbc7511ac223f012f2809f339048be6b4403d9c1646f3ee5aa25c` |
| `cdda-reload-1558-r1-5a3956be-q4` | `3` | `2,018` | `b9264cd35a73985d8f2af0936c863c6520b579bf9f88e7e4e31f5f8b02b159a2` |
| `cdda-reload-1558-r1-5a3956be-evaluators` | `3` | `5,673,102` | `55f1ace152da96a93321a1b55bc5c2e6a011e6d7495abdd72ec4cbb293352a0a` |
| `cdda-reload-1558-r1-5a3956be-adjudication` | `1` | `16,415` | `f0fb8f0d21a0cc487f95cabc1961b27dbc728fedd4d42ef647e606b309dbfd8e` |
