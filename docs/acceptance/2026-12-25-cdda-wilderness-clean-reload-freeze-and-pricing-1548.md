---
owner: lead
status: historical
kind: measurement
date: '2026-12-25'
scope: '$0.00 freeze, offline dry-runs, evaluator parity on #1461 bundles, passive #1367 pricing check, prospective scorecard, and finite C-SPEND options for #1548 on main 6dfba305'
---

# CDDA Wilderness clean-reload campaign: freeze, offline parity, and pricing (`#1548`)

## At a glance

- **Strictly `$0.00` spent (freeze, offline validation, evaluator parity, and pricing only):** zero provider inference calls, zero live CDDA launches, zero live `spend-authorization/4` envelopes created in `.runtime/spend-authorizations/` (still contains only revoked `auth-1461-ref-r1`; one temporary-root synthetic ledger was created and discarded inside `tempfile.TemporaryDirectory()`), zero `.runtime/user/` mutations, zero `.runtime/lineages/` mutations (still contains only `#1461`'s `56e0c66877dd475a1faac8e5ab769708`), and **`0` PNG files opened**. All failed `#1461` verdicts, sealed bundles, active launch claim, and revoked spending authorization remain preserved untouched.
- **Zero runtime/native/schema diff since `#1461` (`d8ce5f45`) + verified CDDA 0.I-1 labels:** `git diff --stat d8ce5f45..6dfba305 -- harness/ tools/ web/ data/assignments/ native/ schemas/ docs/player-guide.md` is completely empty (`0` files changed). Read-only inspection of `.runtime/Cataclysm.app/Contents/Resources/data/json/scenarios.json` confirmed exact scenario entry `id: "wilderness"`, `name: "Wilderness"`, `points: 0`, `allowed_locs: ['sloc_field', 'sloc_forest', 'sloc_campsite', 'sloc_campground', 'sloc_desert_island', 'sloc_river']`, `professions: null`, and read-only binary string inspection confirmed `story_teller`, `Legacy: Single pool`, and `Quit` on the pinned `cataclysm-tiles` binary (`0a5649cf...`).
- **Offline freeze validation, dress rehearsal, and `#1461` evaluator parity passed (`$0.00`):** Assembled read-only `.runtime/evaluations/campaign-1548-freeze/` (`freeze_receipt.json` SHA-256 `6e4d532f...`) for opaque label `cdda-reload-1548-r1` (`lineage_key: c2ca396485528465f5dbe864cd74e2fa`) with `#1513`-reviewed `prompt.txt` (`9,718 B`, `7e084748...`). Verified `node tools/player_host/run.mjs validate`, `live_runner.read_config` positive & negative rejection (`ConfigError` on invalid `demand_steps`), opaque-label non-leakage and zero retired strings in `prompt.txt`, isolated `spend-authorization/4` + `tools.run_ledger totals` opening check (`admit: true`, strict `$12`, conservative `$9.5`, remaining reserve `$2.5`), `ENACTIVE_REQUIRE_BROWSER=1 pytest -v tests/test_live_path_dress_rehearsal.py` (`5 passed, 1 skipped` in `24.78 s`, skipping only the exact-HEAD compiled SDL test pending `launch_sha` build), and `#1461` sealed-bundle evaluator parity (`tools.endurance_eval`, `tools.eviction_prefix_replay`, `tools.evaluate host-summary`, `tools.evaluate control-summary` reproducing `1,707` hands-on decisions, `9,840.547176361084 s`, `41` cuts, `0` uncovered cuts, `1,898` attempts, and `0` mid-window eviction rewrites with `0` PNGs opened).
- **Passive `#1367` pricing check (`2026-12-25`, HTTP 200 — NOT triggered):** OpenRouter `openai/gpt-6.1-terra` Standard (`$1.00 / $5.00 / $0.05 / $1.25` per 1M) and `openai/flex` (`$0.50 / $2.50 / $0.025 / $0.625` per 1M, `status: 0`) remain unchanged, and OpenAI's Flex processing guide still states no confirmed retirement date.
- **Finite live-campaign `C-SPEND` options (for separate owner decision):**
  - **Option A — Authorize `$30` study allowance & `$30` rolling lineage ceiling (Recommended):** One fresh Wilderness lineage + one planned clean Resume (`auth-1548-reload-r1`, `$2.50` finish reserve, `$1` minimum remaining finish reserve at Resume, `6 h` fixed UTC window, `> 7,200 s` pre-Resume margin, `$9` opening forecast; expected two-sitting spend `~$11–$15` anchored to `#1461`'s `$11.13` two-sitting actual).
  - **Option B — Hold at `$0.00`:** Keep `#1548` open with zero live envelopes created and zero live launches.

[Issue #1548](https://github.com/CVX-Hull/enactive/issues/1548) · [Parent #445](https://github.com/CVX-Hull/enactive/issues/445) · [Owner decision (25 December 2026)](../decisions/owner-decisions.md#adopt-wilderness-cdda-clean-reload-freeze-2026-12-25) · [Active campaign brief](../design/cdda-clean-reload-campaign-brief.md) · [Wording review `#1513`](2026-12-25-cdda-clean-reload-wording-review-1513.md) · [Reference verdict `#1461`](2026-12-24-reference-campaign-1461.md)

---

## 1. Baseline invariance, CDDA 0.I-1 labels, and local runtime checks (`6dfba305`)

Clean `main` baseline: `6dfba30513c9afa1801d857342c0a3d00aa39300` (`source_dirty: false`).

- **Zero runtime/native/prompt/schema drift since `#1461` (`d8ce5f45`):** `git diff --stat d8ce5f45..6dfba305 -- harness/ tools/ web/ data/assignments/ native/ schemas/ docs/player-guide.md` returned empty output. All native inputs remain byte-identical to `d8ce5f45` (`tools/build_computer.py` `2e703ce9...`, `harness/computer/native/bridge.mm` `ca9626da...`, `harness/computer/native/fixture.cpp` `9ef59526...`), where `.runtime/computer-builds/d8ce5f455f14819a331917d6726ceede13f7e417/` passed all three serialized macOS SDL qualifications (`qual-native`, `qual-pipeline`, `qual-lock` all `passed: true`). Exact-`launch_sha` adapter compilation and `6/6` dress rehearsal are staged in the deferred pre-launch checklist below once finite spend is approved.
- **Chromium & Seatbelt dress rehearsal on `6dfba305`:** `ENACTIVE_REQUIRE_BROWSER=1 .venv/bin/python -m pytest -v tests/test_live_path_dress_rehearsal.py` passed **`5 passed, 1 skipped` in `24.78 s`** (`test_stand_in_streams_recorded_usage_with_numeric_cost`, `test_transport_target_speaks_the_wire_and_quits_with_eof[flat|textured]`, `test_live_path_dress_rehearsal_end_to_end`, `test_macos_seatbelt_curator_dress_rehearsal`; `test_macos_seatbelt_and_compiled_sdl_dress_rehearsal` skipped solely because `.runtime/computer-builds/6dfba305.../` is not built prior to live-launch approval).
- **Read-only CDDA 0.I-1 label check (`cataclysm-tiles` `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8`):**
  - `.runtime/Cataclysm.app/Contents/Resources/data/json/scenarios.json` confirms exact scenario `id: "wilderness"`, `name: "Wilderness"`, `points: 0`, `allowed_locs: ['sloc_field', 'sloc_forest', 'sloc_campsite', 'sloc_campground', 'sloc_desert_island', 'sloc_river']`, and `professions: null`.
  - `strings` on `cataclysm-tiles` confirms `story_teller`, `Legacy: Single pool`, and `Quit`. Note: exact menu phrasing of the in-game Save-and-Quit item is confirmed from `#1461`'s published evidence ([Reference closeout](2026-12-24-reference-closeout-and-checkpoints.md#what-the-player-was-asked-to-finish-1507)).
- **Local environment & evidence integrity (`2026-12-25`):**
  - Free workspace volume space: **`52 GiB`** available (`>= 10 GiB` required for `storage.pin_all_frames: true`).
  - Pillow WebP codec: **`libwebp 1.6.0`**.
  - `.venv/bin/python -m tools.evidence verify --index-only`: **Exit `0`** (`consistent`, `0` PNGs opened).
  - `.runtime/user/config/options.json`: `35,463 B`, SHA-256 `132c5f3d4fd9cbcb9903bd6f547a8c9d654d7b5ff36c5d37be9db296f3d076d0` (unchanged from `#1424` and `#1461`).
  - **Pending pre-live `.runtime/user/` reset (not mutated here):** `.runtime/user/` currently retains `#1461`'s working files (`achievements/`, `cache/`, `config/debug.log`, `config/lastworld.json`, `save/`, `templates/`). Before an authorized live launch, back up `.runtime/user/` and reset it to the `4` baseline config files (`base_colors.json`, `fonts.json`, `imgui_style.json`, `options.json`) so no `#1461` save appears on the Load screen.

---

## 2. Frozen `#1548` candidate inputs, offline dry-runs, and `#1461` evaluator parity

All candidate inputs are retained read-only under `.runtime/evaluations/campaign-1548-freeze/` (`freeze_receipt.json` SHA-256 `6e4d532f6604dea5556074bfdbc162ef553b56242eccd9a8563980d15b04086e`). Opaque labels: `world = lineage = "cdda-reload-1548-r1"` (`19` chars, printable ASCII; `lineage_key = "c2ca396485528465f5dbe864cd74e2fa"` via `tools.lineage_head key`).

| Frozen artifact (`.runtime/evaluations/campaign-1548-freeze/`) | Bytes | SHA-256 | Notes |
| --- | ---: | --- | --- |
| `prompt.txt` | `9,718` | `7e0847487f47aefaa4de1d227a2bcf8ecaf65870828708a7c9b3743b1b7aa2d0` | Verbatim `authentic-campaign-profile.md` + `#1513`-reviewed CDDA `[GAME-BINDING]` Clauses 1–2 |
| `context.txt` | `20,275` | `0970cde8258fdd88f951e926d79f6338f4404cf459cfc904cee0c975b9e77bc4` | Verbatim `docs/player-guide.md` |
| `route.json` | `1,583` | `29838460234fba953abc140e53c93e3d2d69638e5200c2423c0d0135dbcfd165` | `player-host/20`: `openai/gpt-6.1-terra` `medium`, OpenRouter `only`/`order: ["openai", "azure"]`, `59/20`, `60k/20k/10`, `context_reserve_tokens: 32768`, lossless WebP |
| `mcp-template.json` | `575` | `1d4c451e731710da042e7d7756a042682af314327a230ae82c1ef3977b281bca` | Generated via `tools.configure_player_tools --template` |
| `curator-runner-config.json` | `524` | `3f1c71cb73498d294b2ba2277a5d6371bba2523818561c7df0b49e03dc73716a` | `curator-runner-config/5`: `terra` `flex`, `after_deferrals: 2`, `cooldown_windows: 2`, `cooldown_seconds: 600`, `hygiene.enabled: true`, `knowledge_root: .runtime/knowledge/cdda-reload-1548-r1` |
| `lineage-config.json` | `556` | `d623a121e8cbbdfac4312e8b87dafcdb2f1e00593764bdd0221714f0ad482c12` | `lineage-config/3`: `drain_seconds: 420`, `finish_up.grace_seconds: 600`, `live_knowledge_updates: true`, `pin_all_frames: true` |
| `delivered-knowledge.json` | `334` | `ab95c6fec45427ce8268362a1f5d222e765cc4069fea84c340ff3dc4cd5d5a27` | Empty opening export (`tools.knowledge_export --empty`) |
| `private/knowledge-full.json` | `599` | `7a08dddc7f592fe15945072abbdb9f8c091ee405d5c00a16e2240eeee989f1e5` | Empty opening private knowledge |
| `private/units.json` | `86` | `21210078ca8805b1d4b8e363b6133561d3463468d97b4d9151a5f17ebcb9a3aa` | Empty `knowledge-units/2` |
| `source-index.json` | `121` | `444c5c1eddea85ebe8d3efde74341614faefdc4ac2459019c3505cf92a1c8a48` | Empty opening `player-source-index/2` |
| `working-state.json` | `156` | `b867f2d09d2284c91ac69214a4428559a2c9a501ffbd7816dd5333e2e8f160d3` | Empty opening `player-working-state/5` |

**Offline contract & evaluator parity dry-runs (`$0.00`, `0` PNGs opened):**

- **Host & curator config validation:** `node tools/player_host/run.mjs validate` exited `0` (empty stdout/stderr) on `route.json` + `mcp-template.json`. `tools.curator_host.live_runner.read_config` accepted `curator-runner-config.json` (`arm: "terra"`, `service_tier: "flex"`) and rejected invalid field `demand_steps: 20` (`ConfigError`).
- **Label non-leakage & retired-string scan:** Verified `cdda-reload-1548-r1` does not appear in `prompt.txt`, `context.txt`, `route.json`, or `mcp-template.json`, and zero retired surface strings (`Save & Quit`, `Save/Quit`, `host-timeout`, `final actor`, `spend-reserve-reached`, `Strategic Board`) appear in `prompt.txt`.
- **Isolated `spend-authorization/4` & `run_ledger totals` opening dry-run:** In a discarded `tempfile.TemporaryDirectory()` (`Path(td).resolve() / ".runtime"`), created synthetic `auth-1548-reload-r1` (`limit_usd: "30"`, `finish_reserve_usd: "2.5"`, `expires_at: "2026-12-26T00:00:00Z"`), confirmed `status` bindings (`lineage_key`, `limit_usd`, `finish_reserve_usd`), and ran `tools.run_ledger totals --study 1548 --envelope 30 --spend-ledger <TMP> --forecast-largest 9 --finish-reserve 2.5 --min-finish-reserve 1 --min-remaining-seconds 7200` → **`admit: true`, `headroom_usd: "12"`, `conservative_headroom_usd: "9.5"`, `remaining_finish_reserve_usd: "2.5"`**.
- **Pre-launch evaluator parity on sealed `#1461` bundles ([campaign admission](../workflows/campaign-admission.md)):** Ran `tools.endurance_eval`, `tools.eviction_prefix_replay`, `tools.evaluate host-summary`, and `tools.evaluate control-summary` on `.runtime/evidence/post-1442-val-ref-1461-r1-d8ce5f45-{s01,s02,campaign}` with `0` PNG opens: reproduced `endurance-eval/5` (`1,707` hands-on decisions, `9,840.547176361084 s`, `41` cuts, `1` resume boundary, `26.3278` game hours), `eviction_prefix_replay` (`1,898` foreground attempts, `41` applied cuts, `0` uncovered cuts, `0` mid-window eviction rewrites, `0` usage mismatches), `host-summary` (`2` runs, `complete: true`), and `control-summary` (`2` sessions).

---

## 3. Prospective live-campaign scorecard (disjoint `Fail -> Pass -> Inconclusive`, `0` visual PNG reads)

Deterministic host/custody mechanics stay verified by the `531/531` offline fixtures recorded in [`#1513`](2026-12-25-cdda-clean-reload-wording-review-1513.md); the live scorecard below tests organic live-play predicates only (`R-FALSE-CLAIM`), preserving strict `Fail -> Pass -> Inconclusive` precedence and scoring each surface independently:

| Surface | Pre-registered Fail → Pass → Inconclusive predicate |
| --- | --- |
| **Expiring Wilderness setup & post-expiry autonomy (`#1519`)** | **Fail** if Freeform/Overpowered mode is used, if fallback occurs without visible scenario-list inspection establishing unavailability, if the spent setup constraint or fallback note is written into `aim` or behavioral anchors, or if a resumed actor enters `New Game` / recreates the character. **Else Pass** if ordinary `story_teller` creation produces a confirmed Wilderness start (or verified unavailability fallback) with visible creation summary, setup expires cleanly at live play opening, brief setup status carries across lifecycle `summary`, and subsequent goals/revisions remain player-directed across cuts and Clean Resume. **Else Inconclusive** (recording early stop before live play or Resume with zero setup defects). |
| **Normal application exit & clean custody (`#1507`)** | **Fail** if any exercised admission ends with `normal_native_exit_zero: false`, forced cleanup on an open game, non-Quit-EOF unsettled tail, Pause, or custody/seal failure. **Else Pass** if both the opening sitting and the resumed sitting close with verified `normal_native_exit_zero: true`, clean custody (`native_absence_verified`, `input_authority_revoked`, `deciding_hosts_quiescent`), sealed store, bound `save_evidence_ref`, and either a fully settled tail or a verified Quit-EOF exception matching live `TERMINAL_INPUT_FIELDS`. **Else Inconclusive** (e.g., opening sitting passes clean exit while resumed sitting is unaffordable under the continuation stop rule, recording exact reason). |
| **Final curator drain, publication coverage & billing settlement** | **Fail** if any clean-closing admission fails drain (`drain.state != "drained"`, `custody.curator_drain_error` present, `drain.examined_ops != store_seal.settled_through`, or watermark mismatch across `drain-request.json.settled_through`, `store_seal.settled_through`, and `status.json.drain.target_settled_through` or `last_operation`/`target_last_operation` vs. SQLite op at `settled_through`), if a pre-output Flex `429` deferral mis-settles outside `capacity_deferred`, or if `/api/v1/key` reconciliation fails outside documented conservative settlements. **Else Pass** if every clean-closing admission achieves `100%` drain examination with `0` breaker trips and clean `/api/v1/key` reconciliation (reporting contiguous publication coverage `drain.confirmed_covered_ops` / `covered_prefix.end` separately: partial publication coverage prevents a full-publication-coverage Pass while verified custody and full examination gate the planned Resume). **Else Inconclusive** (recording exact early-stop reason with zero drain/billing defects). |
| **Matching clean reload, spectator parity & Q4 packaging (`#1509` / `#164`)** | **Fail** if `lineage-head/4`, `save_manifest_sha256`, or `working-state.json` / `board_tip` fails verification, if resumed live identity/clock/detail disagrees with the predecessor baseline, if any exercised admission lacks an `ok: true` exit-`0` live `spectator-probe/2` on `computer-status/4` and `spectator-view/18` with verified session/claim/manifest/source provenance (plus `--sibling-session` bound to the opening session on the resumed admission), if automated `tools/campaign_evidence.py` Q4 packaging fails (`evicted_count > 0`, `< 100%` frame-pair match, leak, or `verify --full` failure), or if visual PNGs are opened during adjudication. **Else Pass** if all reload custody + live identity/clock/detail checks pass (scoring knowledge carryover separately by repository, version, commit, and digest, and treating evaluator `lineage.continuity = 0/1` `unknown_identity` as evaluator abstention), every exercised admission passes live `spectator-probe/2`, Q4 packaging seals cleanly on first pass, and all seven `#164` cadence measures publish via finalized `evaluation-record/2` + `endurance-eval/5` + `eviction_prefix_replay` (marking replay `unavailable` on any no-trace failed launch). **Else Inconclusive** (e.g., Resume skipped under unaffordable continuation stop rule with zero opening defects). |

---

## 4. Passive `#1367` pricing check (`2026-12-25`) & finite live-campaign `C-SPEND` options

### Passive `#1367` live pricing verification (`2026-12-25`, `$0.00`, HTTP 200)

| Primary source checked (`2026-12-25`) | HTTP | Verified rates (in / out / cache read / cache write per 1M) & status |
| --- | ---: | --- |
| OpenRouter `openai/gpt-6.1-terra` endpoints (`https://openrouter.ai/api/v1/models/openai/gpt-6.1-terra/endpoints`) | `200` | `openai/flex` (`service_tier: "flex"`, `status: 0`, `context_length: 1,050,000`): **`$0.50 / $2.50 / $0.025 / $0.625`** (`>= 272k`: `$1.00 / $3.75 / $0.05 / $1.25`); `openai` & `azure` Standard (`status: 0`): **`$1.00 / $5.00 / $0.05 / $1.25`** (`>= 272k`: `$2.00 / $7.50 / $0.10 / $2.50`). |
| OpenAI Flex guide (`https://developers.openai.com/api/docs/guides/flex-processing`) | `200` | Still states *"We’ll share the retirement date and migration guidance here once the date is confirmed."* **`#1367` remains NOT triggered.** |
| OpenRouter `google/gemini-helium` endpoints (`https://openrouter.ai/api/v1/models/google/gemini-helium/endpoints`) | `200` | `google-ai-studio/flex` at `$0.75 / $3.75` (`status: 0`) noted as future `#1367` contingency only; zero change to frozen baseline route. |

### Finite live-campaign `C-SPEND` options (zero rollover; external provider key credit limit remains hard cap)

| Option | Study allowance / rolling ceiling | Envelope parameters (`auth-1548-reload-r1`) | Planned sitting triggers & expected spend | What approval authorizes |
| --- | --- | --- | --- | --- |
| **Option A — Authorize live `#1548` campaign (Recommended)** | **`$30`** study allowance and equal **`$30`** rolling lineage ceiling | `spend-authorization/4`: `limit_usd: "30"`, `finish_reserve_usd: "2.5"`, `min_finish_reserve: "1"`, `6 h` fixed UTC window (`> 7,200 s` pre-Resume), `$9` opening forecast | Opening stop at earliest of `75 min`, `$4.50` all-lane commitments (targeting `$5.50` all-in), or `1,200 s` before expiry; resumed stop at earliest of `75 min`, `$5.50` all-lane commitments (or `$0.50` ordinary headroom), or `1,200 s` before expiry. Expected combined spend **`~$11–$15`** (anchored to `#1461`'s `$11.13` two-sitting actual). | Authorizes exact-`launch_sha` native build & `6/6` dress rehearsal, `.runtime/user/` backup + 4-file reset, creating `auth-1548-reload-r1`, launching one fresh Wilderness lineage + one planned clean Resume under strict continuation/stop rules, revoking at closeout, Q4 sealing, and independent adjudication. |
| **Option B — Hold at `$0.00`** | **`$0.00`** | Zero envelopes created | `$0.00` spent, zero live launches | Keeps `#1548` open with the frozen `$0` package ready for a later spend decision. |

### Deferred pre-launch checklist (strictly gated on explicit finite owner `C-SPEND` approval)

1. Verify clean `launch_sha` has zero runtime/native/prompt/schema diff from `6dfba305` (and `d8ce5f45`).
2. Compile `.runtime/computer-builds/<launch_sha>/` (`source_dirty: false`) and run serialized `qual-native`, `qual-pipeline`, `qual-lock`, and `ENACTIVE_REQUIRE_BROWSER=1 pytest -v tests/test_live_path_dress_rehearsal.py` (`6 passed, 0 skipped`).
3. Back up `.runtime/user/` outside the active userdir and reset `.runtime/user/` to the `4` baseline config files (`base_colors.json`, `fonts.json`, `imgui_style.json`, `options.json`).
4. Snapshot OpenRouter `/api/v1/key`, create `auth-1548-reload-r1` (`limit_usd: 30`, `finish_reserve_usd: 2.5`, `6 h` UTC), verify internal envelope `id`, `lineage_key`, and `policy_sha256` from the same `AUTH_DIR_ID` before both opening and pre-Resume `run_ledger totals` checks, launch under the planned-ending rules, stop immediately without Resume if continuation is unaffordable or closeout fails, revoke immediately at closeout, reconcile `/api/v1/key`, seal Q4 evidence, and adjudicate independently with `0` visual PNG reads.
