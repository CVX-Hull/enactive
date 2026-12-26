---
owner: lead
status: historical
kind: measurement
date: '2026-12-25'
scope: '$0.00 freeze, offline dry-runs, #1548 evaluator parity, passive #1367 pricing check, exact-HEAD native qualification at a5c50883, and finite C-SPEND options for #1558'
---

# CDDA Wilderness clean-reload verification campaign: freeze, pricing, and qualification (`#1558`)

## At a glance

- **Question:** Is the fresh `#1558` CDDA Wilderness clean-reload verification candidate (`cdda-reload-1558-r1`) frozen, offline-validated against `#1548` sealed bundles, priced against current live endpoints, and exact-HEAD qualified at `$0.00` for an owner `C-SPEND` live-campaign approval?
- **Answer:** Yes. Completed at `$0.00` spent (`0` live admissions, `0` live envelopes created in `.runtime/spend-authorizations/`, `0` `.runtime/user/` mutations, `0` visual PNG reads) on clean merged `main` **`a5c50883df8cfd7a7b444709901e23b4f09c0392`** (`PR #1559`, `source_dirty: false`). Candidate inputs (`freeze_receipt.json` `c60fd491…`), offline dry-runs, `#1548` evaluator parity (`complete_session` OK on `s01`/`s02`, `0.5139 h` / `1.5172 h`), passive `#1367` pricing (`2026-12-26T03:31Z`, HTTP `200`, unchanged and untriggered), serialized native qualifications (`qual-native`, `qual-pipeline`, `qual-lock` all `passed: true`), and `6/6` Chromium/Seatbelt dress rehearsal (`dress-rehearsal.log` retained) all passed.
- **What is not known:** Live player adherence to `#1551`'s updated `authentic-campaign-profile.md` anchor rules from the first `update_plan` onward, live `--commitment-stop-usd` triggering on an actual transient hold spike, organic HTTP `403` `moderation_reasons` capture (when usable categories survive sanitization), Flex `429` deferral settlement, and actual live sitting spend remain unverified before authorized live play.
- **Owner decisions needed:** Choose whether to authorize the finite live-campaign envelope (**Option A — Recommended:** `$30` study allowance and equal `$30` rolling lineage ceiling, expected spend `~$8–$13`), a tighter envelope (**Option B:** `$25` ceiling), or hold at `$0.00` (**Option C**). All `#1461` (`d8ce5f45`) and `#1548` (`0983be7a`) sealed bundles, launch claims, revoked authorizations, and verdicts remain untouched.

[Issue #1558](https://github.com/CVX-Hull/enactive/issues/1558) · [Parent #445](https://github.com/CVX-Hull/enactive/issues/445) · [Verification brief](../design/cdda-clean-reload-verification-brief.md) · [Campaign record `#1548`](2026-12-25-cdda-wilderness-clean-reload-campaign-1548.md) · [Freeze record `#1548`](2026-12-25-cdda-wilderness-clean-reload-freeze-and-pricing-1548.md)

---

## 1. Local runtime environment & preservation checks (`2026-12-25`, `$0.00`)

- **Free workspace volume space:** `74 GiB` available (`>= 10 GiB` required for `storage.pin_all_frames: true`).
- **Pillow WebP codec:** `PIL.features.check("webp") == True`, `version("webp") == "1.6.0"`.
- **Evidence store integrity:** `.venv/bin/python -m tools.evidence verify --index-only` exited `0` (`Evidence index, manifests and study directories: consistent.`).
- **Pinned CDDA binary & baseline options:** `cataclysm-tiles` SHA-256 `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8`; `.runtime/user/config/options.json` SHA-256 `132c5f3d4fd9cbcb9903bd6f547a8c9d654d7b5ff36c5d37be9db296f3d076d0`.
- **Preserved prior authorizations & lineages (untouched):**
  - `.runtime/spend-authorizations/auth-1461-ref-r1`: `revoked: true`, `active_holds: "0"`, `tracked_spend: "11.13317255"`.
  - `.runtime/spend-authorizations/auth-1548-reload-r1`: `revoked: true`, `active_holds: "0"`, `tracked_spend: "8.2827444"`, `unresolved_exposure: "0.69678875"`.
  - `.runtime/lineages/`: contains only `#1461` (`56e0c66877dd475a1faac8e5ab769708`) and `#1548` (`c2ca396485528465f5dbe864cd74e2fa`).
- **Pending pre-live `.runtime/user/` reset (not mutated here):** `.runtime/user/` retains `#1548`'s working files (`achievements/`, `cache/`, `config/debug.log`, `config/lastworld.json`, `save/`, `templates/`). Before an authorized live launch, back up `.runtime/user/` outside the active userdir and reset to the `4` baseline config files (`base_colors.json`, `fonts.json`, `imgui_style.json`, `options.json`).

---

## 2. Staged `#1558` candidate inputs & `$0.00` offline dry-runs

Staged read-only candidate inputs under `.runtime/evaluations/campaign-1558-freeze/` (`freeze_receipt.json` SHA-256 `c60fd491aa4d0ea727d6d0ff1ad83a1143d3113ea8f21a23d9a42a9de3513048`, pinned to `source_commit: a5c50883df8cfd7a7b444709901e23b4f09c0392`). Opaque labels: `world = lineage = "cdda-reload-1558-r1"` (`19` chars, printable ASCII; `lineage_key = "544fd5161fd118f2048fbb42e5835305"` via `tools.lineage_head key`).

| Candidate artifact (`.runtime/evaluations/campaign-1558-freeze/`) | Bytes | SHA-256 | Notes |
| --- | ---: | --- | --- |
| `prompt.txt` | `10,109` | `e5c8ea8919c3c1cf64038be7b4cb2a51b4dff3d2e11398a681a763dbc86ace23` | Verbatim updated `data/assignments/authentic-campaign-profile.md` (`#1551`) + `#1513`-reviewed CDDA binding Clauses 1–2 |
| `context.txt` | `20,275` | `0970cde8258fdd88f951e926d79f6338f4404cf459cfc904cee0c975b9e77bc4` | Verbatim `docs/player-guide.md` |
| `route.json` | `1,583` | `29838460234fba953abc140e53c93e3d2d69638e5200c2423c0d0135dbcfd165` | `player-host/20`: `openai/gpt-6.1-terra` `medium`, OpenRouter `only`/`order: ["openai", "azure"]`, `59/20`, `60k/20k/10`, `context_reserve_tokens: 32768`, lossless WebP |
| `mcp-template.json` | `575` | `1d4c451e731710da042e7d7756a042682af314327a230ae82c1ef3977b281bca` | Generated via `tools.configure_player_tools --template` |
| `curator-runner-config.json` | `524` | `37e8f0002346dd0914e57ed327910f5a8b3fa7834013ba6ff57b3e1cd7c61a64` | `curator-runner-config/5`: `terra` `flex`, `after_deferrals: 2`, `cooldown_windows: 2`, `cooldown_seconds: 600`, `hygiene.enabled: true`, `knowledge_root: .runtime/knowledge/cdda-reload-1558-r1` |
| `lineage-config.json` | `556` | `c60e2794f97ef59b6d0c27d26fc85af8fb9e696ee0821c41f2ac854bbfede433` | `lineage-config/3`: `world: cdda-reload-1558-r1`, `lineage_key: 544fd516…`, `drain_seconds: 420`, `finish_up.grace_seconds: 600`, `live_knowledge_updates: true`, `pin_all_frames: true` |
| `delivered-knowledge.json` | `334` | `ab95c6fec45427ce8268362a1f5d222e765cc4069fea84c340ff3dc4cd5d5a27` | Empty opening export (`tools.knowledge_export --empty`) |
| `private/knowledge-full.json` | `599` | `465a442eefa8f49ab0f25afc93ea048f8c922767fac81533066edf25ebf8bd26` | Empty opening private knowledge (`cdda-reload-1558-r1`) |
| `private/units.json` | `86` | `21210078ca8805b1d4b8e363b6133561d3463468d97b4d9151a5f17ebcb9a3aa` | Empty `knowledge-units/2` |
| `source-index.json` | `121` | `d32af4317099d6e2daf399595cdeb78a600973093c4c3f14218eff599d087f06` | Empty opening `player-source-index/2` |
| `working-state.json` | `156` | `b867f2d09d2284c91ac69214a4428559a2c9a501ffbd7816dd5333e2e8f160d3` | Empty opening `player-working-state/5` |

**Offline contract & dry-run verification:**
- `node tools/player_host/run.mjs validate --config ... --mcp-config ... --model openai/gpt-6.1-terra --effort medium` exited `0`.
- `tools.curator_host.live_runner.read_config` accepted `curator-runner-config.json` (`arm: terra`, `service_tier: flex`) and rejected invalid `demand_steps: 20` (`ConfigError`).
- `tools.spend_broker.parse_commitment_stop_usd` accepted `"4.5"` and `"5.5"`.
- Non-leakage & retired-string scan confirmed neither `cdda-reload-1558-r1` nor `cdda-reload-1548-r1` appears in `prompt.txt`, `context.txt`, `route.json`, or `mcp-template.json`, and zero retired strings (`Save & Quit`, `Save/Quit`, `host-timeout`, `final actor`, `spend-reserve-reached`, `Strategic Board`) appear in `prompt.txt`.
- Isolated `tempfile.TemporaryDirectory()` `spend-authorization/4` + `tools.run_ledger totals` dry-runs (`--study 1558 --forecast-largest 9 --finish-reserve 2.5 --min-finish-reserve 1 --min-remaining-seconds 7200`):
  - `$30` ceiling: `admit: true`, `headroom_usd: "12"`, `conservative_headroom_usd: "9.5"`, `remaining_finish_reserve_usd: "2.5"`.
  - `$25` ceiling: `admit: true`, `headroom_usd: "7"`, `conservative_headroom_usd: "4.5"`, `remaining_finish_reserve_usd: "2.5"`.

---

## 3. Passive `#1367` pricing check (`2026-12-26T03:31Z`, `$0.00`, HTTP `200`)

| Primary source checked (`2026-12-26T03:31Z`) | HTTP | Verified rates (in / out / cache read / cache write per 1M) & status |
| --- | ---: | --- |
| OpenRouter `openai/gpt-6.1-terra` endpoints (`https://openrouter.ai/api/v1/models/openai/gpt-6.1-terra/endpoints`) | `200` | `openai/flex` (`service_tier: "flex"`, `status: 0`, `ctx: 1,050,000`): **`$0.50 / $2.50 / $0.025 / $0.625`** (`>= 272k`: `$1.00 / $3.75 / $0.05 / $1.25`); `openai`, `azure`, and `google-vertex/global` Standard (`status: 0`): **`$1.00 / $5.00 / $0.05 / $1.25`** (`>= 272k`: `$2.00 / $7.50 / $0.10 / $2.50`); `openai/fast` priority (`status: 0`): `$2.00 / $10.00 / $0.10 / $2.50`. |
| OpenAI Flex guide (`https://developers.openai.com/api/docs/guides/flex-processing`) | `200` | Still states *"is unavailable on GPT-6.2 Astra and GPT-6.2 Sol, and we won’t be adding it to future models. We’ll share the retirement date and migration guidance here once the date is confirmed."* **`#1367` remains NOT triggered.** |
| OpenRouter `google/gemini-helium` endpoints (`https://openrouter.ai/api/v1/models/google/gemini-helium/endpoints`) | `200` | `google-ai-studio/flex` (`status: 0`, `ctx: 1,048,576`): **`$0.75 / $3.75 / $0.0375`**; Standard `google-vertex/global` & `google-ai-studio`: `$1.50 / $7.50 / $0.075` (future `#1367` contingency only; zero route change). |

---

## 4. Exact-HEAD `source_commit` pin, `#1548` evaluator parity, and native qualification (`a5c50883`)

Clean merged `main` commit: **`a5c50883df8cfd7a7b444709901e23b4f09c0392`** (`PR #1559`, `source_dirty: false`, `.runtime/bridge/game.lock` verified free before execution, zero diff in `native/`, `harness/computer/`, or `tools/build_computer.py` since `d8ce5f45`).

- **Compiled native adapter & fixture (`.runtime/computer-builds/a5c50883df8cfd7a7b444709901e23b4f09c0392/`):**
  - `build.json` (`computer-build/1`, `source_dirty: false`): SHA-256 `065867b1c1efee552b8e9c6beec97e442fbeaa3e98c95c072fbd115ce39eb0ea`
  - `bridge.dylib`: SHA-256 `f82796ae4b3e8d3da9ce9d90117f7e4f38e66fe2ef24b340cdd72efaa32e449d`
  - `fixture`: SHA-256 `021ed29bb177a72cb732f215dc5ce053589ee890a8f62ea595dabdfc26e45e1d`
  - Inputs unchanged from `d8ce5f45`/`0983be7a`: `tools/build_computer.py` `2e703ce9…`, `harness/computer/native/bridge.mm` `ca9626da…`, `harness/computer/native/fixture.cpp` `9ef59526…`.
- **Serialized `$0` native qualifications (strictly serialized away from `#290` / `#1533`):**
  - `tests.computer_native_check` (`qual-native/check.json`): **`passed: true`**
  - `tests.computer_pipeline_check` (`qual-pipeline/check.json`): **`passed: true`**
  - `tests.computer_lock_check` (`qual-lock/check.json`): **`passed: true`**
- **Chromium & Seatbelt dress rehearsal (`ENACTIVE_REQUIRE_BROWSER=1 pytest -v tests/test_live_path_dress_rehearsal.py`):**
  - **`6 passed in 38.77s`** (`0` skipped; includes `test_macos_seatbelt_and_compiled_sdl_dress_rehearsal`).
  - Retained log: `.runtime/computer-builds/a5c50883df8cfd7a7b444709901e23b4f09c0392/dress-rehearsal.log` (SHA-256 `6279dda59f6ddb3db06417d1698f869ef4af313abd719343ae8fceabc5b33f9d`).
- **Pre-launch offline `#1548` evaluator parity at `a5c50883` (`0` visual PNG reads, zero mutations):**
  - `tools.campaign_evidence.complete_session`: `s01 OK`, `s02 OK`.
  - `tools.endurance_eval.evaluate`: `s01` `0.5139 h` (`601` hands-on decisions), `s02` `1.5172 h` (`824` hands-on decisions).
  - `tools.eviction_prefix_replay`: `1,530` foreground attempts, `32` applied cuts, `0` mid-window eviction rewrites, `3` baseline `usage_mismatches`.
  - `tools.evaluate host-summary`: `complete: true`, `2` runs; `tools.evaluate control-summary`: `2` sessions.
- **Pre-launch procedure:** See the [pre-launch checklist in the proposed verification brief](../design/cdda-clean-reload-verification-brief.md#pre-launch-checklist-strictly-gated-on-explicit-owner-c-spend-approval). This record holds dated `$0` measurements and adds no runtime, native, prompt, or schema changes relative to `a5c50883`.

---

## 5. Finite live-campaign `C-SPEND` options (zero rollover; external provider key limit remains hard cap)

Cost anchor from sealed `#1548` (`$8.282744400` settled total: `$3.418444525` S01 + `$4.864299875` S02, plus `$0.69678875` S01 `missing_usage` conservative exposure; `#1461` was `$11.13317255`). Because `--commitment-stop-usd` *requests* finish-up at the first committed upward crossing of `4.5` (S01) and `5.5` (S02) — settlements can fall below holds, while finish-up and drain can add spend afterward — **`~$8–$13`** is an empirical planning estimate anchored to `#1548`/`#1461`, not a hard cap. Both `run_ledger totals` checks require `--spend-ledger .runtime/spend-authorizations/auth-1558-reload-r1/ledger.sqlite3` and explicit verification of JSON `admit: true` (`run_ledger.py` exits `0` on valid refusal); the `75 min` and `1,200 s` pre-expiry stop triggers are operator-owned `request-finish-up` calls (the supervisor's automatic `envelope-expiring` trigger fires at `expires_at - 600 s`).

| Option | Study allowance / rolling ceiling | Envelope & continuation parameters | Pre-Resume conservative headroom (`#1548` actual / hypothetical S01 `$5.50` all-in) | What approval authorizes |
| --- | --- | --- | --- | --- |
| **Option A — Authorize live `#1558` campaign (Recommended)** | **`$30`** study allowance and equal **`$30`** rolling ceiling | `auth-1558-reload-r1`: `limit_usd: "30"`, `finish_reserve_usd: "2.5"`, `6 h` fixed UTC window; `run_ledger totals`: `--study 1558 --envelope 30 --spend-ledger .runtime/spend-authorizations/auth-1558-reload-r1/ledger.sqlite3 --forecast-largest 9 --finish-reserve 2.5 --min-finish-reserve 1 --min-remaining-seconds 7200` (verify JSON `admit: true`); `--commitment-stop-usd 4.5` (S01) / `5.5` (S02) | **`$15.181536475`** (`#1548` case) / **`$11.00`** (hypothetical S01 all-in conservative spend `$5.50` with full `$2.50` reserve intact, distinct from S02's `$5.50` threshold); matches `#1461`/`#1548` margin against `missing_usage` spikes | `.runtime/user/` backup + 4-file reset, OpenRouter `/api/v1/key` snapshot, creating `auth-1558-reload-r1`, running S01 + planned clean Resume S02 under `--commitment-stop-usd` and operator timers, revoking at closeout, lag-settled reconciliation, Q4 sealing, and independent adjudication (`0` visual PNG reads). |
| **Option B — Tighter `$25` ceiling** | **`$25`** study allowance and equal **`$25`** rolling ceiling | Same parameters with `limit_usd: "25"` / `--envelope 25` | **`$10.181536475`** (`#1548` case) / **`$6.00`** (hypothetical S01 all-in conservative spend `$5.50` with full `$2.50` reserve intact); tighter against unexpected `$2+` ordinary `missing_usage` exposure (`$3` headroom loss per `$1`) | Same live campaign authorization with `$5` lower hard ceiling inside the rolling envelope. |
| **Option C — Hold at `$0.00`** | **`$0.00`** | Zero envelopes created | — | Leaves `#1558` frozen and qualified at `$0.00` for a later decision. |
