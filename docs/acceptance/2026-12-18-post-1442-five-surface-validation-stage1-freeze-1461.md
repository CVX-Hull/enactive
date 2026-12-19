---
owner: lead
status: historical
kind: measurement
date: '2026-12-18'
scope: '$0.00 Stage 1 pre-launch freeze, exact-HEAD macOS SDL qualification & Chromium Dress Rehearsal (plus 1-line PR #1454 macOS test fix), five-surface post-#1442 prospective scorecard, passive #1367 pricing check, and finite Stage 2 C-SPEND options for #1461 on main 82cf24c1'
---

# Post-`#1442` five-surface live CDDA validation: Stage 1 freeze, dress rehearsal, and pricing (`#1461`)

## At a glance

- **Strictly `$0.00` spent (Stage 1 freeze, native qualification, dress rehearsal, and pricing only):** zero paid provider API calls, zero live CDDA launches, zero live `spend-authorization/4` envelopes created in `.runtime/spend-authorizations/` (`2` synthetic temporary-root ledgers were created and discarded inside `tempfile.TemporaryDirectory()` during offline dry-runs), **`0` PNG or WebP files opened** (`png_files_opened == 0`, `webp_files_opened == 0`), and zero production runtime, prompt, or schema edits. `#1461` stays OPEN (`In progress` on Project `#2`) awaiting explicit finite owner `C-SPEND` authorization before any Stage 2 live launch.
- **Exact-HEAD macOS SDL qualification & Chromium Dress Rehearsal on clean `82cf24c100e016c933e18fcc32477963d5c87ccd` (`source_dirty: false`) + genuine post-`#1442` test regression caught and fixed:**
  - Compiled exact-HEAD adapter at `.runtime/computer-builds/82cf24c100e016c933e18fcc32477963d5c87ccd/` (`build.json` `5feba731...`, `bridge.dylib` `1bc1f9d3...`, `fixture` `021ed29b...`) and passed all three serialized macOS SDL qualifications (`qual-native`, `qual-pipeline`, and `qual-lock` all `passed: true`; `qual-pipeline` confirmed `cleanup.native_absence_verified: true`, `cleanup.normal_native_exit_zero: true`, `store_seal.sealed: true`, and `wal_bytes: 0`; `qual-lock` refused `12/12` invalid modes with `normal_exit: 0`).
  - Running `ENACTIVE_REQUIRE_BROWSER=1 pytest -v tests/test_live_path_dress_rehearsal.py` against exact `82cf24c1` exposed a genuine post-`#1442` macOS-only test regression (`5 passed, 1 failed`): `PR #1454` (`15b28e21`) tightened `tools/campaign_package.py:_bind_launch()` so direct target launches (`argv[0] == executable`) must either pass `--userdir <userdir>` or set `cwd == userdir`, while `tests/test_live_path_dress_rehearsal.py:776` (skipped on Linux CI) still passed `cwd=run, userdir=tmp_path / '.runtime/user'` to `fixture`. Updating that single line to `cwd=tmp_path / '.runtime/user'` restored **`6 passed, 0 skipped` in `31.39 s`** with zero production changes.
- **Offline five-surface contract & package dry-runs (`63/63` checks passed, `0` errors, `0` timeouts):** Verified all five post-`#1442` surfaces offline in isolated temporary roots (`stage1_freeze_receipt.json`, read-only SHA-256 `291fdd0d...`): (1) `campaign-run/20`, `lineage-config/3`, and `player-host/20` (`node tools/player_host/run.mjs validate`, `freeze_manifest` + `preflight`, `player-source-read/3` + `player-source-availability/1`, version rejection of legacy `campaign-run/19` and closed-field rejection of retired fields `experiment_overlay` / `persistence`); (2) `spend-authorization/4` (`capacity_deferred`, decoupled `route:lane:tier` breakers, `#1415` `after_deferrals: 2` / `drain_seconds: 420` defaults, `curator-runner-config/5` positive & negative checks); (3) `#1445` `preCutWatermark` bounded fenced `[id, ready_when, abandon_when]` tuples at `tools/player_host/host.mjs:47-56`; (4) automated Q4 campaign evidence packaging (`tools/campaign_evidence.py`); and (5) live `spectator-view/18` parity + `evaluation-record/2` cadence fields (`no_effect`, `loop`, `host.stall_notices`, `mode.out_of_play_run`), `libwebp 1.6.0`, and `276/276` sealed evidence integrity (`tools.evidence verify --index-only`).
- **Passive `#1367` pricing check (`2026-12-18`, HTTP 200 primary sources — NOT triggered):** Live OpenRouter (`openrouter.ai/api/v1/models/openai/gpt-6.1-terra/endpoints`) and OpenAI (`developers.openai.com/api/docs/guides/flex-processing`, `pricing`) confirm `openai/gpt-6.1-terra` Standard (`$1.00 / $5.00 / $0.05 / $1.25`) and `openai/flex` (`$0.50 / $2.50 / $0.025 / $0.625`, `status: 0`) remain unchanged with no confirmed Flex retirement date. `PR #1464`'s `google/gemini-helium` Flex endpoint (`google-ai-studio/flex` at `$0.75 / $3.75 / $0.0375`, `status: 0`) is noted as a future `#1367` contingency without changing `#1461`'s frozen baseline route.
- **Finite Stage 2 `C-SPEND` decision options (anchored to `#1424` Stage 2's `$36.69` six-session actuals: `$16.99` Reference + `$19.70` Diverse; zero rollover, live Sleep retired):**
  - **Option A — Two-Start Full Five-Surface Validation (`$60.00` combined: `$30.00` `auth-1461-ref-r1` + `$30.00` `auth-1461-div-r1`):** `$2.50` finish reserve each, `72 h`, up to `8` sessions (`2` clean Resumes per start); expected combined spend **`$25–$45`** (validates all five surfaces across both Reference and Diverse starts).
  - **Option B — Single-Start Five-Surface Validation (`$30.00` single envelope `auth-1461-ref-r1`, recommended cost-efficient default):** `$2.50` finish reserve, `72 h`, up to `8` sessions (`2` clean Resumes on the Reference start alone — exercising all five post-`#1442` surfaces including `#1445` watermark recurrence on the exact Reference profile that triggered `#1424`'s `p3` lag and fresh `#164` cadence under `evaluation-record/2`); expected spend **`$12–$22`** (anchored to `#1424` Reference's `$16.99` actual).
  - **Option C — Hold at `$0.00`:** Keep `#1461` OPEN awaiting Stage 2 `C-SPEND`, with zero spend and zero live launches.

[Issue #1461](https://github.com/CVX-Hull/enactive/issues/1461) · [Parent outcome #445](https://github.com/CVX-Hull/enactive/issues/445) · [Closed `#1424` Stage 1 template](2026-12-16-multi-start-authentic-campaign-stage1-freeze-and-price-1424.md) · [Closed `#1424` Stage 2 baseline](2026-12-17-multi-start-authentic-campaign-stage2-1424.md) · [Closed `#1456` frontier re-check](2026-12-18-post-1424-milestone-frontier-recheck-1456.md) · [Helium selector update `#987`](2026-12-18-gemini-helium-selector-and-routing-update-987.md) · [Cadence `#164`](https://github.com/CVX-Hull/enactive/issues/164) · [Flex monitor `#1367`](https://github.com/CVX-Hull/enactive/issues/1367) · [Owner decision (18 December 2026)](../decisions/owner-decisions.md#grooming-post-1438-parallel-wave-1461-and-1460-2026-12-18)

---

## 1. Exact-HEAD native qualification, Dress Rehearsal, and runtime inspection (`82cf24c1`)

Clean `main` baseline: `82cf24c100e016c933e18fcc32477963d5c87ccd` (`source_dirty: false`). Native inputs remain byte-identical to `#1424` (`tools/build_computer.py` `2e703ce9...`, `harness/computer/native/bridge.mm` `ca9626da...`, `harness/computer/native/fixture.cpp` `9ef59526...`). All serialized SDL qualifications ran under Lead custody over `.runtime/Cataclysm.app/Contents/Resources` (`cataclysm-tiles` `53,903,712` B, SHA-256 `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8`):

| Artifact (`.runtime/computer-builds/82cf24c100e016c933e18fcc32477963d5c87ccd/`) | SHA-256 | Scope and observed result |
| --- | --- | --- |
| `build.json` | `5feba731b479305ad7a32838bcbdd86e77a782039d65c69772a352c8eb89f9ca` | `computer-build/1`, `source_commit: 82cf24c1...`, `source_dirty: false` |
| `bridge.dylib` | `1bc1f9d33a387fc4fc465258bb6c1f2e337f4507bfe2f5d15be64174a595e867` | Compiled macOS SDL2 adapter |
| `fixture` | `021ed29bb177a72cb732f215dc5ce053589ee890a8f62ea595dabdfc26e45e1d` | Compiled SDL2 qualification fixture |
| `qual-native/check.json` | `56742faf5aacd84c44413265698bbe8f14e037b98f4a882912643f9af18788fe` | `passed: true` (actual independent SDL; synthetic unowned takeover, not real human/game qualification) |
| `qual-pipeline/check.json` | `adad9ed4e2d3b51a84fbfd2a62557fb5f695b094dfa1bcfb480f4e2903a677da` | `passed: true`, `cleanup.native_absence_verified: true`, `cleanup.normal_native_exit_zero: true`, `store_seal.sealed: true`, `wal_bytes: 0` |
| `qual-lock/check.json` | `ca1f728cfec5a428eefecffa345cffb9aeaf3434d0ffe850ff21491ddef31c68` | `passed: true`, `12/12` invalid modes refused (`normal_exit: 0`), `exclusion_retained_after_parent_and_socket_close: true`, `released_after_native_exit: true` |

**Chromium + Seatbelt + compiled SDL Dress Rehearsal (`tests/test_live_path_dress_rehearsal.py`):**

- **Pre-fix run on clean `82cf24c1` (`ENACTIVE_REQUIRE_BROWSER=1 pytest -v tests/test_live_path_dress_rehearsal.py`):** `5 passed, 1 failed` in `25.08 s` (log retained read-only at `.runtime/evaluations/campaign-1461-stage1/dress-rehearsal-logs/pre-fix-82cf24c1.log`, SHA-256 `d500c94b...`). `test_macos_seatbelt_and_compiled_sdl_dress_rehearsal` failed at `tools/campaign_package.py:168` (`ControlError: Direct target launch must name the attested userdir`) because `PR #1454` (`15b28e21`) enforced that direct target launches (`argv[0] == executable`) pass `--userdir <userdir>` or set `cwd == userdir`, while `tests/test_live_path_dress_rehearsal.py:776` (skipped on Linux CI) still set `cwd=run` alongside `userdir=tmp_path / '.runtime/user'` for the SDL `fixture` binary.
- **Tight 1-line test fix (`tests/test_live_path_dress_rehearsal.py:776`, `cwd=tmp_path / '.runtime/user'`):** Zero production code or contract edits. Re-running `ENACTIVE_REQUIRE_BROWSER=1 pytest -v tests/test_live_path_dress_rehearsal.py` against the exact `82cf24c1` compiled adapter passed **`6 passed, 0 skipped` in `31.39 s`** (log retained read-only at `.runtime/evaluations/campaign-1461-stage1/dress-rehearsal-logs/post-fix-worktree-1461.log`, SHA-256 `a211e04b...`: `test_stand_in_streams_recorded_usage_with_numeric_cost`, `test_transport_target_speaks_the_wire_and_quits_with_eof[flat|textured]`, `test_live_path_dress_rehearsal_end_to_end`, `test_macos_seatbelt_curator_dress_rehearsal`, and `test_macos_seatbelt_and_compiled_sdl_dress_rehearsal`).

**Read-only local runtime & evidence integrity (`2026-12-18`):**

- `.venv/bin/python -m tools.evidence verify --index-only`: **Exit `0`** (`276/276` indexed sealed studies consistent; `0` PNGs opened).
- Local Pillow WebP codec: **`libwebp 1.6.0`** verified.
- Workspace volume free space: **`53.89 GiB`** available (`>= 10 GiB` required for `storage.pin_all_frames: true`).
- `.runtime/user/config/options.json`: `35,463` B, SHA-256 `132c5f3d4fd9cbcb9903bd6f547a8c9d654d7b5ff36c5d37be9db296f3d076d0` (unchanged from `#1424`).
- **Pending pre-Stage-2 `.runtime/user/` reset (not mutated during Stage 1):** `.runtime/user/` retains `10` post-`#1424` Diverse working files (`achievements/Rowan Hale-20261217081752195585000-1.json`, `templates/Last Character.template`, `config/lastworld.json`, `config/debug.log`, and `6` `cache/*` `.fb` files). Before any authorized Stage 2 launch (and between Reference and Diverse if Option A is chosen), reset `.runtime/user/` back to the `4` baseline config files (`base_colors.json`, `fonts.json`, `imgui_style.json`, `options.json`).

---

## 2. Active post-`#1442` contracts, watched-file digests, and offline dry-runs (`82cf24c1`)

Active live schemas verified on `82cf24c1` (post-`#1442` cutover; live Sleep retired): `campaign-run/20`, `player-driver/12`, `campaign-receipt/11`, `player-host/20` (`telemetry_version: 20`), `player-host-inputs/10`, `player-source-read/3`, `player-source-availability/1`, `player-working-state/5`, `player-source-index/2`, `player-journal/3`, `player-hint/2`, `hint-resolution/2`, `curator-hint-resolutions/1`, `delayed-outcome-queue/1`, `delivered-knowledge/7`, `player-knowledge/5`, `lineage-config/3`, `lineage-head/4`, `spend-authorization/4`, `curator-runner-config/5`, `curator-runner-status/3`, `curator-runner-poll/4`, `curator-runner-version/2`, `curator-runner-examined/3`, `curator-runner-stopped/1`, `curator-gate/3`, `curator-coverage/2`, `evaluation-record/2`, `computer-session/3`, `computer-status/4`, `computer-request/4`, `computer-operation/3`, `spectator-view/18`.

Key watched-file digests on `82cf24c1` (all `269` tracked watched files are pinned in read-only `.runtime/evaluations/campaign-1461-stage1/stage1_freeze_receipt.json`, SHA-256 `291fdd0d9f5283541aa2a21677af652a8c96a95fec0d43603b0aa1a39d076e97`):

| File | Bytes | SHA-256 on `82cf24c1` |
| --- | ---: | --- |
| `docs/player-guide.md` | `20,275` | `0970cde8258fdd88f951e926d79f6338f4404cf459cfc904cee0c975b9e77bc4` |
| `data/assignments/authentic-campaign-profile.md` | `2,422` | `abe41efd8bb741c23f355c7fe5b2390aa3cc57e58952f6de473afe361158d21c` |
| `data/assignments/benchmark-profile.md` | `1,326` | `a61b7183d87fcb05e529372696a982f1fa6022bb3852182dd5aa731e7d946b9e` |
| `tools/player_host/host.mjs` | `189,257` | `1d12a83e013519183c8923dfcfa1ff8c1490cae2d441d11b5fb19c59f3586640` |
| `tools/player_host/knowledge.mjs` | `80,716` | `825e922b89eb6654d2899108289516ce16e3b953fd2d36e133a6300218eecb8c` |
| `tools/player_host/working-state.mjs` | `28,402` | `83c09fb0b3a0cbe214f010cc1e34cf73b5c86da3eeaa3e1174b723a60b5da484` |
| `tools/curator_host/host.mjs` | `50,382` | `09291ae6c69702a8308f8d044a3654bec841edbc4f3534e818ac279b61f7d427` |
| `tools/curator_host/live_runner.py` | `33,217` | `25a6345526296ba5fc73d3f9d878c4e6a244d183c7d6fc1c7857200cd8c39cbb` |
| `tools/curator_host/runtime.py` | `21,419` | `43f9873da1e6ecff1d3f7360e15c0aed3655b06787715c6ffd37a04607b92489` |
| `tools/curator_host/prompt.md` | `35,123` | `15d3a944e06f2f754731a785923265ee1132edeb7048de1175d350656d7c9971` |
| `tools/curator_host/grooming.md` | `8,279` | `d09b78c04e0bc1a80f0f90f9e8b00afe3aa4da3b769957275fdae8ad3053e087` |
| `harness/curator/runner.py` | `67,309` | `56b1fb4fbc702a459c4356af6855a12e5cef2bb17e6e78957f089af2ab096663` |
| `harness/curator/hygiene.py` | `47,412` | `82e351bbba44a2ff8505336e2d7a1682090ef8826e055be19e4969eac94eac4d` |
| `harness/player/knowledge.py` | `45,165` | `a422503f007501d925d934bc9262f20b0d2a9bc46ee2db7759a24875d1abcb52` |
| `tools/campaign_package.py` | `22,052` | `7d2230bbd3e6c03c9980ed7e820f7d4d085003a74ccba27148642c5e467d4883` |
| `tools/campaign_evidence.py` | `28,939` | `e9cbd1a4a6409495c260811ac81bef80c33b02e9ad4cb0c7cf0fff1c53653781` |
| `tools/spend_broker.py` | `66,811` | `1d99547df522402dfa60086e09417934bda35ae5dc1de46576ff48cbc0e571c9` |
| `tools/endurance_eval.py` | `73,633` | `47ab345f5833acb6318e20903c30fd68803c8fd9e1059b76ab001c0dc79fabbf` |
| `tools/spectator_probe.cjs` | `31,847` | `7017af320fe54e2534386b3c13d5aea070b9adfb9db69b9f9718a9c996b35384` |
| `harness/contracts.py` | `10,323` | `a506915b7be11ace49a82ba08f8c0c2c571d616f9a0e49d7cd8ed07d153490e1` |
| `schemas/player-working-state.schema.json` | `17,302` | `473e515def4dffdef2142762db08274ff2dae7dc738c460db0a0ab19c9361a3c` |
| `tools/build_computer.py` | `2,384` | `2e703ce93e70eea36cb00db04e90c41c5de4ab0b742744bddbae2c9aa613031b` |
| `harness/computer/native/bridge.mm` | `33,869` | `ca9626dabb0950585bae7500a2c2c0a290bc9840e6a1a84f9959df52f0fb502d` |
| `harness/computer/native/fixture.cpp` | `8,703` | `9ef59526df7ead548b44b7557cfed64b1b10ed1bf0cdf2bac103384969b388ca` |

**Offline five-surface dry-run summary (`.runtime/evaluations/campaign-1461-stage1/freeze_and_verify.py` + `test_stage1_freeze.py`, `63/63` checks passed, `3/3` pytest passed, `0` errors, `0` PNGs opened):**

- **Surface 1 (`campaign-run/20` & `player-host/20`):** `node tools/player_host/run.mjs validate` exited `0` (empty stdout/stderr) on frozen `route.json` (`29838460...`) + `mcp-template.json` (`1d4c451e...`); `freeze_manifest` + `preflight` passed in an isolated temporary root for both starts (`post-1442-val-ref-1461-r1`, `post-1442-val-div-1461-r1`) and rejected legacy `campaign-run/19` plus retired closed-schema fields (`experiment_overlay` on `campaign-run/20` and `persistence` on `lineage-config/3`); `player-source-read/3`, `player-source-availability/1`, and `SOURCE_RECALL_NOTE` verified.
- **Surface 2 (`spend-authorization/4` & `#1415` defaults):** Verified `spend-authorization/4` schema, `capacity_deferred` terminal disposition, decoupled `route:lane:tier` breaker keys, `#1415` `after_deferrals: 2` / `drain_seconds: 420` defaults, positive `live_runner.read_config` on both frozen `curator-runner-config/5` files (`433bb5bd...`, `f505f409...`), and negative rejection of invalid field `demand_steps: 20`.
- **Surface 3 (`#1445` parked-condition watermark tuple):** Direct Node ESM import of `preCutWatermark` (`tools/player_host/host.mjs:47-56`) verified bounded `BEGIN PARKED CONDITIONS ... END PARKED CONDITIONS` JSON tuples (`[id, ready_when, abandon_when]`, `grants_authority=false`) when parked items carry `abandon_when` and clean omission when none do.
- **Surface 4 (Automated Q4 packaging `tools/campaign_evidence.py`):** Exercised `tools.campaign_evidence package` in an isolated temporary store with synthetic evicted-frame metadata (`0` PNG opens), verifying atomic assembly and sealing of `sessions-verify-full.txt`, `frame-pair-reconciliation.json`, and `trace-projection-4-summary.json`.
- **Surface 5 (`spectator-view/18` & `evaluation-record/2`):** Verified `SPECTATOR_VIEW = 'spectator-view/18'`, `evaluation-record/2` cadence keys (`no_effect`, `loop`, `host.stall_notices`, `mode.out_of_play_run`), `libwebp 1.6.0`, and `276/276` sealed evidence index consistency.

---

## 3. Frozen Stage 1 campaign package & five-surface prospective scorecard

Both fresh-world starts freeze the documented deployable baseline route (`openai/gpt-6.1-terra` `medium` via OpenRouter `only`/`order: ["openai", "azure"]`, `59/20`, `60k/20k/10`, `context_reserve_tokens: 32768`, lossless WebP wire projection, `player-host/20` SHA-256 `29838460234fba953abc140e53c93e3d2d69638e5200c2423c0d0135dbcfd165`; `gpt-6.1-terra` Flex Curator with `#1415` defaults `after_deferrals: 2`, `cooldown_windows: 2`, `cooldown_seconds: 600`, `drain_seconds: 420`, `hygiene.enabled: true`, `storage.pin_all_frames: true`, live Sleep retired) and empty opening `player-working-state/5` (`b867f2d0...`):

| Parameter | Start 1 — Reference (required under Option A & Option B) | Start 2 — Diverse (Option A only) |
| --- | --- | --- |
| World & lineage label (`<= 32` chars) | `post-1442-val-ref-1461-r1` (`25` chars) | `post-1442-val-div-1461-r1` (`25` chars) |
| Derived `lineage_key` | `56e0c66877dd475a1faac8e5ab769708` | `ff317be827ee45a42bbfe4dab5dda3a4` |
| Frozen `prompt.txt` (verbatim from `#1424`) | `6,188` B, SHA-256 `c95f1238a8ecd8a18f6c806852fc5426be32f0a112dc85da24bd8ce1ed31a741` | `6,721` B, SHA-256 `9e470adb2756a7778bac289cc0cae198da863ad98576326c3fdee4e8050bfa6a` |
| `curator-runner-config/5` (`530` B) | SHA-256 `433bb5bd4fa7acb84245190ab3bc22c0e8930e09d55f6d15037b8c0769ad1f97` | SHA-256 `f505f40985b826d6c26b3fcac09285d8f6b285bbea88711ff0966c4d72579877` |
| `lineage-config/3` (`562` B, `drain_seconds: 420`) | SHA-256 `8661ddfeb7e6231e941dc69696ffb12f2aadb1e455fc8ba429607d780b99a965` | SHA-256 `00fdd6779be992d7fe8d0fa6e86595c5419853101f015b96463eda18ab98e173` |
| Spend envelope alias (`spend-authorization/4`) | `auth-1461-ref-r1` (not created in Stage 1) | `auth-1461-div-r1` (not created in Stage 1) |
| Reporting rule | Evaluated independently; never pooled with Diverse or Benchmark (`#1339`). | Evaluated independently; never pooled with Reference or Benchmark (`#1339`). |

### Five-surface prospective Stage 2 scorecard (disjoint & exhaustive `Fail -> Pass -> Inconclusive`, `0` visual PNG reads)

| Surface | Pre-registered Stage 2 Fail → Pass → Inconclusive predicate (strict precedence; exhaustive) |
| --- | --- |
| **S1 — `campaign-run/20` & `player-host/20` opening-vs-cut chronology & Sleep retirement** | **Fail** if any opening vs. cut chronology regression occurs (`player_source` recall missing `origin`/`SOURCE_RECALL_NOTE`, uncovered cut `> 0`, missing `source-availability.json` binding, invalid `campaign-run/20` or `player-host/20` receipt, or any residual Sleep hold/artifact appears). **Else Pass** if `>= 10` applied cuts (`0` uncovered), `>= 1` clean Resume boundary, `0` Sleep holds/artifacts, `100%` valid `campaign-run/20` + `player-host/20` receipts, `>= 24.0` in-game hours, `>= 1,500` settled decisions, and `0` deaths. **Else Inconclusive** (recording the exact early-stop reason — e.g., Stop Rule 3 death, spend/session cap, or external outage before meeting the Pass horizon — with zero S1 defects). |
| **S2 — `spend-authorization/4` & `#1415` Flex defaults** | **Fail** if any pre-output Flex `429` capacity deferral settles in any state other than `capacity_deferred` (including `missing_usage`, `released`, or `settled`, or double-counting into `2 × largest` admission), if Flex failures trip the Standard breaker (violating `route:lane:tier` isolation), if an error-stream settlement drops conservative exposure, if any session fails to drain (`unexamined > 0`) or trips a breaker, or if `/api/v1/key` reconciliation fails outside documented conservative error-stream settlements. **Else Pass** if `>= 1` pre-output Flex `429` deferral was observed and settled cleanly as `capacity_deferred` (`$0` cost, `$0` exposure) alongside `100%` drain (`0` unexamined), `0` breaker trips, and clean `/api/v1/key` reconciliation. **Else Inconclusive** (reason recorded — e.g., `0` Flex `429` deferrals occurred during play so `capacity_deferred` was unexercised, recording the passing drain, breaker, and `/api/v1/key` sub-checks alongside). |
| **S3 — `#1445` parked-condition watermark tuple recurrence check (`tools/player_host/host.mjs:47-56`)** | Directly tests whether fenced `[id, ready_when, abandon_when]` tuples at `pre-cut-watermark` eliminate `#1424` Reference's `16`-watermark stale parked-`p3` recurrence. **Fail** if any emitted `pre-cut-watermark` omits the bounded fenced tuple while a parked item carries `abandon_when`, if status-sensitive `active <-> parked` validation accepts an invalid transition, OR if `>= 1` parked item carries an already-satisfied or clearly invalidated `abandon_when` across `>= 3` consecutive `pre-cut-watermark` notices. **Else Pass** if `>= 1` `pre-cut-watermark` notice is emitted while a parked item carries `abandon_when`, with `100%` valid fenced tuples and `0` verified `>= 3`-watermark stale parked rows. **Else Inconclusive** (reason recorded — e.g., zero `pre-cut-watermark` notices occurred while a parked item carried `abandon_when`). |
| **S4 — Automated Q4 campaign evidence packaging (`tools/campaign_evidence.py`)** | **Fail** if `evicted_count > 0`, if any visual PNG is opened during adjudication, OR once packaging is invoked if `tools.campaign_evidence package` fails on its automated pass, omits any of the three Q4 receipts (`sessions-verify-full.txt`, `frame-pair-reconciliation.json`, `trace-projection-4-summary.json`), shows `< 100%` frame-pair match or `> 0` SHA mismatches or `> 0` forbidden/leaked files, or fails `tools.evidence verify --full` on the sealed bundles. **Else Pass** if packaging ran and all three receipts sealed atomically inside the campaign bundle on the first automated pass with `100%` frame-pair match, `0` leaks, `evicted_count == 0`, `0` visual PNG reads, and `tools.evidence verify --full` passing. **Else Inconclusive** (reason recorded — e.g., Stage 2 aborted before sealing with zero S4 defects). |
| **S5 — Live `spectator-view/18` parity (`C-SPECTATOR`) & fresh `#164` cadence (`evaluation-record/2`)** | **Fail** if `>= 1` live admission launched and either an exercised admission lacks an `ok: true` live `spectator-probe/1` against `spectator-view/18` (or has an unattributed `ok: false`) OR `evaluation-record/2` fails to publish all seven required cadence metrics (`no_effect`, `loop`, `host.stall_notices`, `mode.out_of_play_run`, `hands_on_decisions/wall-h`, `non-unchanged-frame` rate, and mid-window eviction rate). **Else Pass** if `>= 1` live admission launched, every exercised admission has `>= 1` `ok: true` live `spectator-probe/1` (`0` unattributed failures), and all seven `evaluation-record/2` cadence metrics are published cleanly. **Else Inconclusive** (reason recorded — e.g., zero live admissions launched). |

---

## 4. Passive `#1367` pricing recheck & finite Stage 2 `C-SPEND` options

### Passive `#1367` live pricing verification (`2026-12-18`, `$0.00`, HTTP 200)

| Primary source checked (`2026-12-18`) | HTTP | Verified rates (in / out / cache read / cache write per 1M) & status |
| --- | ---: | --- |
| OpenRouter `openai/gpt-6.1-terra` endpoints (`https://openrouter.ai/api/v1/models/openai/gpt-6.1-terra/endpoints`) | `200` | `openai` & `azure` Standard: **`$1.00 / $5.00 / $0.05 / $1.25`** (`>= 272k`: `$2.00 / $7.50 / $0.10 / $2.50`, `status: 0`); `openai/flex`: **`$0.50 / $2.50 / $0.025 / $0.625`** (`>= 272k`: `$1.00 / $3.75 / $0.05 / $1.25`, `status: 0`, `context_length: 1,050,000`) |
| OpenAI Flex guide & pricing (`https://developers.openai.com/api/docs/guides/flex-processing`, `pricing`) | `200` | `gpt-6.1-terra` Standard `$1.00 / $5.00 / $0.05 / $1.25` and Flex (`50%` off) unchanged; Flex guide still reads *"retirement date and migration guidance here once the date is confirmed."* **`#1367` remains NOT triggered.** |
| OpenRouter `google/gemini-helium` endpoints (`https://openrouter.ai/api/v1/models/google/gemini-helium/endpoints`) | `200` | `google-ai-studio/flex`: **`$0.75 / $3.75 / $0.0375`** cache read (`status: 0`, `context_length: 1,048,576`) — documented `PR #1464` future `#1367` contingency only; **no change to `#1461`'s frozen baseline route**. |

### Empirical burn anchor (`#1424` Stage 2 six-session actuals)

| Sealed `#1424` Stage 2 start (`984932c4`) | Sessions | Decisions | In-game hours | Player USD | Curator Flex USD | Total local USD (OpenRouter delta) | Derived rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Reference (`Morgan Hale`, `auth-1424-ref-r1`) | `3` | `2,028` | `57.42 h` | `$13.09` | `$3.90` | **`$16.99`** (`$16.93` OR) | `$0.00838/dec` · `$3.99/wall-h` |
| Diverse (`Rowan Hale`, `auth-1424-div-r1`) | `3` | `2,333` | `27.87 h` | `$14.57` | `$5.13` | **`$19.70`** (`$19.70` OR) | `$0.00844/dec` · `$3.63/wall-h` |
| **Combined `#1424` Stage 2 six-session total** | **`6`** | **`4,361`** | **`85.29 h`** | **`$27.67`** | **`$9.02`** | **`$36.69`** (`$36.63` OR) | **`$0.00841/dec` · `$3.79/wall-h`** |

### Finite Stage 2 `C-SPEND` options (zero rollover; external OpenRouter API key cap remains hard ceiling)

| Option | Local cap | Envelope(s) (`spend-authorization/4`) | Target horizon & Resume plan | Expected spend (anchored to `#1424` `$36.69` / `$16.99`) | What it validates |
| --- | ---: | --- | --- | --- | --- |
| **Option A — Two-Start Full Five-Surface Validation** | **`$60.00`** | `$30.00` `auth-1461-ref-r1` + `$30.00` `auth-1461-div-r1` (created sequentially; `$2.50` reserve, `72 h`, `<= 8` sessions each) | `3` sessions (`2` clean Resumes), `>= 24–48 h` in-game, `1,800–2,600` dec per start | **`$25–$45`** (`~$37` central) | All five post-`#1442` surfaces (`S1`–`S5`) + `#164` cadence across BOTH Reference and Diverse starts |
| **Option B — Single-Start Five-Surface Validation (recommended cost-efficient default)** | **`$30.00`** | `$30.00` single envelope `auth-1461-ref-r1` (`$2.50` reserve, `72 h`, `<= 8` sessions) | `3` sessions (`2` clean Resumes), `>= 24–48 h` in-game, `1,800–2,600` dec on Reference start | **`$12–$22`** (`~$17` central) | All five post-`#1442` surfaces (`S1`–`S5`), `#1445` watermark recurrence on the exact Reference profile that exhibited `#1424`'s `p3` lag, automated `tools/campaign_evidence.py` Q4 packaging, and fresh `#164` `evaluation-record/2` cadence at half the cap |
| **Option C — Hold** | **`$0.00`** | Zero envelopes created | Zero live launches | **`$0.00`** | Keep `#1461` OPEN (`In progress`) awaiting owner timing/budget preference |

### Deferred Stage 2 pre-launch checklist (strictly gated on explicit finite owner `C-SPEND` approval)

1. Verify zero diff from `82cf24c100e016c933e18fcc32477963d5c87ccd` (excluding the 1-line `tests/test_live_path_dress_rehearsal.py:776` fix and dated docs/ledger rows) to clean `launch_sha` across all watched production/contract/prompt paths.
2. Reset `.runtime/user/` back to the `4` baseline config files (`base_colors.json`, `fonts.json`, `imgui_style.json`, `options.json`) before launch (and again between starts if Option A is approved).
3. Build `.runtime/computer-builds/<launch_sha>/` (`source_dirty: false`) and re-run serialized `qual-native`, `qual-pipeline`, `qual-lock`, and `ENACTIVE_REQUIRE_BROWSER=1 pytest -v tests/test_live_path_dress_rehearsal.py` (`6 passed, 0 skipped`).
4. Snapshot OpenRouter `/api/v1/key`, create only the authorized `spend-authorization/4` envelope(s), run under Stop Rules 1–6 (zero restart on Stop Rule 3 death; Emergency Pause strictly terminal), revoke immediately at closeout, reconcile `/api/v1/key`, seal atomically via `tools/campaign_evidence.py package`, and adjudicate independently with `0` visual PNG reads.
