---
owner: lead
status: historical
kind: measurement
date: '2026-12-06'
scope: 'Renewed $0 offline candidate re-freeze, compiled SDL adapter qualification on ae32ad21, $0 exact-HEAD Chromium/Seatbelt/SDL Dress Rehearsal, bounded pre-#1170 live CDDA smoke verification ($0.6216617 broker-tracked under revoked $10 C-MODEL-CHECK pre-approval), single-pool rolling pricing options ($36.00 Option A versus $18.00 Option B) and prospective acceptance for continuous play and clean lineage continuation in live CDDA (#1170) under campaign-run/17, player-driver/10, campaign-receipt/10, player-host/15, curator-knowledge/7, lineage-head/2, lineage-config/1, spend-authorization/2, sleep-consolidation/2, computer-session/2, trace-projection/4, dev-run/4 and spectator-view/9 (superseding the 2026-12-05 freeze)'
---

# Continuous-play live validation renewed re-freeze and pricing (#1170)

## At a glance

- This renewed Stage 1 re-freeze and pricing pass itself spent **$0** on candidate compilation and offline qualification (compiled macOS SDL adapter + `qual-native`, `qual-pipeline`, `qual-lock` + exact-HEAD `$0` Chromium/Seatbelt/SDL Live-Path Dress Rehearsal and supervision gate suites on clean `main` `ae32ad213e7ce9fda19512f0b2fa574e119e2583`), paired with a separate bounded pre-`#1170` live CDDA smoke run (`smoke-pre-1170-s01`, session `fc0fc023e05240e3944a922fdd4530c0`) under the owner's pre-approved up-to-`$10.00` `C-MODEL-CHECK` envelope (`auth-smoke-pre-1170`, zero rollover) that recorded **`$0.6216617`** broker-tracked spend across `117` settled holds (plus `2` zero-valued client-disconnect `missing_usage` rows; `0` Sleep holds), verified the live Wake, reflection, curator ingestion (`default` tier, `12/18` cadence, hygiene disabled), Quit-EOF closeout (`orderly_stop`, `normal_native_exit_zero: true`, `prepare_resume` eligible), and read-only browser spectator UI end to end, and was immediately revoked and archived with `.runtime/user/save/` restored empty. [Pre-`#1170` smoke approval archive](../decisions/owner-decisions-archive.md#pre-1170-live-smoke-spend-2026-12-06)
- This record supersedes the 5 December 2026 freeze ([`2026-12-05-continuous-play-live-validation-freeze-and-price-1170.md`](2026-12-05-continuous-play-live-validation-freeze-and-price-1170.md) on `9f53f7d0`) after the aborted `#1170` Session 1 (`f909f6c3`, archived at `$0.3115205`) triggered the owner-approved 6 December 2026 structural overhaul across `#1204`–`#1211` ([6 December decision](../decisions/owner-decisions.md#spectator-parity-preadmission-gate-and-check-efficiency-2026-12-06)): mandatory live spectator parity (`C-SPECTATOR`), faster CI (`#1205`), live curator lock and numeric `usage.cost` / configured-rate `dollars` accounting fixes (`#1206`), verified Quit-EOF closeout under `player-driver/10` and `campaign-receipt/10` (`#1207`), generated shared Python/JS contract registry `harness/contracts.py` -> `web/app/contracts.js` and `computer-status/3` consumer fixes (`#1208`), `spectator-view/9` live Sleep `spend_usd` / `rsi_tax_ratio` surfacing and supervisor `--sleep-consolidation` auto-wiring (`#1209`), retirement of the fake spectator browser fixtures (`#1210`), and the bounded pre-admission readiness handshake plus hosted CI Chromium Dress Rehearsal (`#1211`).
- The planned live campaign is one fresh unseen standard-build `S2` lineage (`continuous-play-validation-1170`, key `e4e994403a60315a6dacc35120068650`) played under `campaign-run/17`, `player-driver/10`, `campaign-receipt/10`, `player-host/15`, `curator-knowledge/7`, `spend-authorization/2`, `sleep-consolidation/2`, and `spectator-view/9`: cap-free continuous custody lease with same-process actor rotation (zero artificial `wall_seconds`, `max_actors` or `limits.max_*` ceilings), bounded pre-admission startup verification (`failed_pre_actor` at `$0` if viewer/custodian/curator startup fails before Actor 1; ADR 008 mid-run fail-isolation thereafter), `finish-up-request/1` planned stop with `curator.drain_seconds: 180`, rolling Wake-segment Sleep consolidation (`sleep-consolidation/2`, private `operational-notes/2` via `operational-notes-head/1` compare-and-swap), and verified clean Resume through `lineage-head/2`. Two sessions (opening play plus clean Resume continuation) are planned; up to two contingency continuations are allowed under Option A only if a **required** scorecard row remains unexercised.
- Live OpenRouter catalog pricing for `openai/gpt-6.1-terra` verified unchanged on 6 December 2026 (`$1.00 / $5.00 / $0.05 / $1.25` per MTok base; `$2.00 / $7.50 / $0.10 / $2.50` per MTok at `>= 272k` prompt tokens; `context_length: 1,050,000`). The owner's `C-SPEND` pricing choice remains between two finite **single-pool rolling** `spend-authorization/2` local admission envelopes (zero per-admission slices and zero artificial background sub-caps, governed by the supervisor-owned loopback broker `tools/spend_broker.py`, with the owner-managed external OpenRouter API key credit cap as the ultimate upstream request-admission ceiling): **Option A, `$36.00`** (`finish_reserve_usd: "2"`, up to 4 sessions, recommended) and **Option B, `$18.00`** (`finish_reserve_usd: "1.5"`, up to 2 sessions, no contingency). Expected actual spend for 2–4 sessions is **about `$2.50–$8.00`**. Paid Stage 2 live execution remains strictly held at `$0` pending fresh finite owner `C-SPEND` approval of one option after this freeze merges.
- Live curator hygiene is scored under the carried-forward 4 December 2026 owner rule: verified clean-store live `no-work` telemetry plus deterministic offline exercised coverage under unchanged `#1068` thresholds is a **Pass** for that row. [Clean-store hygiene rule](../decisions/owner-decisions.md#clean-store-live-curator-hygiene-rule-1170-2026-12-04)

[Issue #1170](https://github.com/CVX-Hull/enactive/issues/1170) · [Parent outcome #387](https://github.com/CVX-Hull/enactive/issues/387) · [Core outcome #136](https://github.com/CVX-Hull/enactive/issues/136) · [Superseded 5 December freeze](2026-12-05-continuous-play-live-validation-freeze-and-price-1170.md) · [6 December decision](../decisions/owner-decisions.md#spectator-parity-preadmission-gate-and-check-efficiency-2026-12-06) · [Continuous-play boundary contracts](../design/continuous-play-boundary-contracts.md)

## Candidate and launch checkpoint

The frozen code baseline is clean `main` at `ae32ad213e7ce9fda19512f0b2fa574e119e2583` (`source_dirty: false`). Since the superseded `9f53f7d0` freeze, `main` has landed all eight owner-approved `$0` structural-overhaul leaves:

- `#1204` (`C-SPECTATOR` invariant, producer-to-viewer doc links, 6 December decision log, archived aborted `$36` Option A envelope — [PR `#1212`](https://github.com/CVX-Hull/enactive/pull/1212), `1057cc1f`);
- `#1205` (CI/local check efficiency: 262k soak moved to `--scale` with 26 duplicated re-calls removed, raw `.runtime/evidence/` hashing moved off routine local check/pre-commit into explicit seal/acceptance `tools.evidence verify --full` while keeping tracked index/citation/manifest checks — [PR `#1213`](https://github.com/CVX-Hull/enactive/pull/1213), `5cfb5d61`);
- `#1206` (live curator read-only SQLite lock race fix, OpenRouter numeric `usage.cost` parsing in `tools/player_host/host.mjs`, and evaluation configured-rate `dollars` + Sleep `spend_usd` accounting — [PR `#1214`](https://github.com/CVX-Hull/enactive/pull/1214), `96e0667d`);
- `#1208` (generated shared Python/JS contract registry `harness/contracts.py` -> `web/app/contracts.js`, drift/literal checks, and live schema-rot fixes including `computer-status/3` consumer handling in `web/app/control.js` — [PR `#1215`](https://github.com/CVX-Hull/enactive/pull/1215), `1f303d64`);
- `#1207` (`player-driver/10` + `campaign-receipt/10` verified normal Quit-EOF closeout as `orderly_stop` eligible for clean Resume — [PR `#1216`](https://github.com/CVX-Hull/enactive/pull/1216), `5ca671fb`);
- `#1209` (`spectator-view/9` live Sleep `spend_usd` and `tokens.rsi_tax_ratio` / `rsi_tax_within_budget` surfacing in Curator & Diagnostics plus automatic `--sleep-consolidation` wiring in `tools/campaign_supervision.py` — [PR `#1217`](https://github.com/CVX-Hull/enactive/pull/1217), `7bf8cb79`);
- `#1210` (retirement of fake spectator browser fixtures in favor of real `harness.viewer` + unmodified `tools.campaign_watch` + `harness.server`, sandboxed Chromium, and shared `.venv` cache — [PR `#1218`](https://github.com/CVX-Hull/enactive/pull/1218), `a833c887`);
- `#1211` (bounded pre-admission readiness handshake with atomic `PauseArbiter.admit` and broker `hold_until_admitted`, orphan native-group reaper, unified `openrouter_stand_in` + `transport_target`, hosted CI Chromium `$0` Live-Path Dress Rehearsal + macOS Seatbelt/compiled-SDL variants, and retirement of finished `#1083` `tools/program_spike/` — [PR `#1219`](https://github.com/CVX-Hull/enactive/pull/1219), `ae32ad21`).

`docs/player-guide.md` on disk has SHA-256 `9cc8e992e9b2588714187c499e94300b58d8ec6200b40a5618e4ba9e842e9ad7` (unchanged).

### Launch-SHA qualification

This Stage 1 PR adds only this dated record, its regenerated index (`docs/acceptance/index.md`), the owner-decision archive/status note rows, and the Stage 1 review attempts-ledger entries appended to `data/evaluation/coding-agent-attempts.jsonl` before push. Before Session 1 launches (after this PR merges and fresh finite `C-SPEND` approval is granted), the lead:

1. verifies **zero diff** from `ae32ad213e7ce9fda19512f0b2fa574e119e2583` to the clean launch `HEAD` (`launch_sha`) across `harness/`, `tools/`, `native/`, `schemas/`, `web/`, `data/curator/` and `docs/player-guide.md`;
2. builds `.runtime/computer-builds/<launch_sha>/` at exact `launch_sha` (verifying byte-identical native inputs and `build.json.source_commit == launch_sha`, and running the three serialized SDL fixture checks if any native input changed);
3. freezes the Session 1 `campaign-run/17` package against clean `launch_sha` via `tools/campaign_package.py` (`freeze_manifest` + `preflight`).

Any code, schema, native, dependency, route or guide change before launch requires a renewed and re-verified freeze. [Campaign package validator](../../tools/campaign_package.py) · [Development-first delivery](../workflows/development.md#development-first-delivery) · [Supervised launch](../operations/campaign-supervision.md#freeze-launch-and-inspect)

### Prepared game binary

The prepared windowed CDDA binary `.runtime/Cataclysm.app/Contents/Resources/cataclysm-tiles` (`CDDA 0.I-1`) has SHA-256 `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8`. It is intact and unchanged, so no game rebuild is needed.

### Compiled SDL adapter on `ae32ad21`

Built cleanly at `.runtime/computer-builds/ae32ad213e7ce9fda19512f0b2fa574e119e2583/` (`build.json` `schema: "computer-build/1"`, `source_dirty: false`, SHA-256 `e7ddda62db85e382a7d0cc813bcee9cd3ae1b64c17ad34821034d34004470af3`).

| Input | SHA-256 |
| --- | --- |
| `tools/build_computer.py` | `2e703ce93e70eea36cb00db04e90c41c5de4ab0b742744bddbae2c9aa613031b` |
| `harness/computer/native/bridge.mm` | `ca9626dabb0950585bae7500a2c2c0a290bc9840e6a1a84f9959df52f0fb502d` |
| `harness/computer/native/fixture.cpp` | `9ef59526df7ead548b44b7557cfed64b1b10ed1bf0cdf2bac103384969b388ca` |

| Output | SHA-256 |
| --- | --- |
| `bridge.dylib` | `22df21ca76a2f7841755765700c6340d53154b529d52e3994bdd70f5a75a1228` |
| `fixture` | `bd1ad2e6a9928a84123378b9d88b76a98fa79a2598ab35d8e85ca7beece57877` |

| Artifact | SHA-256 | Scope and result |
| --- | --- | --- |
| `build.json` | `e7ddda62db85e382a7d0cc813bcee9cd3ae1b64c17ad34821034d34004470af3` | `computer-build/1`, clean `ae32ad213e7ce9fda19512f0b2fa574e119e2583` |
| `qual-native/check.json` | `56742faf5aacd84c44413265698bbe8f14e037b98f4a882912643f9af18788fe` | `passed: true` (independent SDL key mapping, takeover/target-loss, stall and channel checks; synthetic unowned takeover, not real human or game qualification) |
| `qual-pipeline/check.json` | `44b912614cd48a36df2d93633b088f7d9e5b934c9154679df4d05e9ef7c67a34` | `passed: true`, `cleanup.native_absence_verified: true`, `cleanup.normal_native_exit_zero: true`, `cleanup.native.normal_exit_zero_before_forced_signal: true` (single-actor production owner/channel/SQLite/player composition against independent SDL; does not rotate actors) |
| `qual-lock/check.json` | `ca1f728cfec5a428eefecffa345cffb9aeaf3434d0ffe850ff21491ddef31c68` | `passed: true`; `12/12` invalid lock, socket and legacy modes refused with `normal_exit: 0`; `exclusion_retained_after_parent_and_socket_close: true`; `released_after_native_exit: true` |

[Build procedure](../setup.md#explicit-native-stages) · [Native acceptance](../operations/native-acceptance.md)

### Bounded pre-`#1170` live CDDA smoke verification (`$0.6216617` broker-tracked)

Before re-freezing `#1170`, one bounded live CDDA smoke session (`smoke-pre-1170-s01`, session `fc0fc023e05240e3944a922fdd4530c0`, world/lineage `smoke-pre-1170`, `lineage_key: 532d467772d43a7f94b007d0eac0b8e7`, `manifest_sha256: fa7ff599e44fe13bc002be3bae4943a413b9bc2951937a0e3030ab04f84987fe`) ran on clean `ae32ad21` under a dedicated finite `spend-authorization/2` envelope (`auth-smoke-pre-1170`, id `6ec471dc94a7084fb00a0efa2e9fb570`, `$10.00` cap, `$1.00` finish reserve, zero rollover) authorized by the owner's 6 December pre-approval. To reach curator publication quickly within a short smoke, the smoke curator ran on `openai/gpt-6.1-terra` with `service_tier: "default"`, faster `12/18` cadence, and disabled hygiene (whereas `#1170` Stage 2 freezes `service_tier: "flex"`, `40/60` cadence, and enabled hygiene), and rolling Sleep was not invoked (`0` Sleep holds):

- **Pre-admission handshake (`#1211`):** Viewer (`spectator-view/9`), custodian `/api/status`, and curator runner first store poll all cleared cleanly before Actor 1 admission (`private/admission-release.json` released, `private/sleep-broker-url` published, `0`-byte stderr across `viewer-stderr.txt`, `custodian-stderr.txt`, `curator-runner-stderr.txt`, and `wake-stderr.txt`).
- **Live read-only browser spectator verification (`C-SPECTATOR`, `http://127.0.0.1:59934/`):** Host-verified browser check (`visited_origins: http://127.0.0.1:59934`, `blocked_origins: none`, `0` console errors, `0` uncaught page errors, `0` unexpected HTTP 4xx/5xx responses) confirmed:
  - live `#runpick` (`smoke-pre-1170-s01 · live`) and control strip (`computer-status/3`, `Running · session fc0fc023…`, `$0.32 *`, `40.6k tok 1 cut`, `v2 lag 20`, `ok · eval #60/60`);
  - live `<canvas id="feed">` (`960 × 640 · fit`) painting real advancing CDDA gameplay frames (shelter setup, LED flashlight activation, looting, stepping out the southern shelter door into daylight);
  - Pause safety dialog (`Pause run…` -> hold/Enter -> `"Pause permanently ends this run; it cannot be resumed."` -> `"Keep running"` cancel preserved live play);
  - Watch tab Working State (`player-working-state/1` `v4`, 3 applied reflections, Strategic Board commits, Continuity feed with live `#1118` context cut `60.4k -> 44.2k` and `Live delta v2`, zero `undefined`/`vundefined`/`null`/`NaN`);
  - Memory tab (`delivered-knowledge/6`, `initial` Opening Briefing + `v2` live delta with 10 added facts and frame thumbnails);
  - Curator tab (`curator-runner-status/3`, active live ingestion windows, `Sleep consolidation` section expanding cleanly to `"Summary missing."` without errors);
  - Diagnostics tab (non-zero provider-reported subtotal `$0.25` + `$0.06` curator = `$0.31` AND non-zero configured-rate estimate `$0.25`, `93.7%` player / `95.0%` reflection prompt-cache reuse).
- **Orderly finish-up, Quit-EOF closeout (`#1207`), curator drain, and Resume eligibility:** Operator `finish-up-request/1` (`222ee1fffdff62a51f691b108d269026`) closed Actor 1 cleanly via ordinary CDDA Save & Quit with `campaign-watch-terminal/5` `outcome: "orderly_stop"`, `campaign-receipt/10` (`receipt_sha256: e414396c7aed200d5e5774d534d2561fb319b9ba3be53843656012c086d4e05c`), `custody: {deciding_hosts_quiescent: true, input_authority_revoked: true, native_absence_verified: true, normal_native_exit_zero: true}`, `store_seal: {sealed: true, settled_through: 69, wal_bytes: 0}`, `save_evidence_ref: {file_count: 62, manifest_bytes: 8377}`, and `player-driver/10` verified `terminal_unacknowledged_input: {op_seq: 70, native_exit_zero: true, reason: "Native receive failed: Native channel EOF"}`. Live curator published `5` versions (`v1`–`v5`, `48` examined operations, `0` unconfirmed operations) before `drain.state: "deadline-reached"`. Read-only `tools.campaign_resume.prepare_resume` succeeded (`parent_checkpoint_sha256: 417f9c4a44292b450401224965922adb1e5344e3e4868ccceef2d9dfa26b38f1`).
- **Broker-tracked spend, accounting nuance, revocation, and cleanup:** Total broker-tracked spend across `119` holds (`117` settled, `2` zero-valued client-disconnect `missing_usage` rows — one reflection `request-70` interrupted by operator finish-up and one curator `request-7` aborted at drain deadline — `active_holds: "0"`) was **`$0.6216617`** (`$0.28784420` player across 73 holds + `$0.01621030` reflection across 4 holds = `$0.30405450`, matching `receipt.json` `spend.reported_usd: "0.3040545"` to 7 decimals; `$0.31760720` curator across 42 holds; `$0.0280099` drawn from finish-up reserve). Note that because the interrupted reflection left `receipt.json` `spend.unreported_attempts: 1`, this smoke receipt demonstrated Resume eligibility and reported-subtotal reconciliation, whereas under Stage 2's `tools.run_ledger totals` continuation gate any receipt with `unreported_attempts > 0` sets `accounting_complete: false` and holds continuation until resolved. `auth-smoke-pre-1170` was immediately revoked (`revoked: true`, `$9.3783383` unused, zero rollover), and all smoke runtime artifacts and `.runtime/user/` carryover were moved cleanly into `.runtime/archive/smoke-pre-1170-2026-12-06/`.

### Userdir state and archival

Verified clean on 6 December 2026 after archiving `smoke-pre-1170-s01`:

- `.runtime/user/save/` is empty (`0` entries).
- `.runtime/user/achievements/`, `.runtime/user/cache/`, and `.runtime/user/templates/` are empty (`0` entries); `.runtime/user/config/` retains only the four prepared baseline files (`base_colors.json`, `fonts.json`, `imgui_style.json`, `options.json`).
- `.runtime/computer-sessions/`, `.runtime/spend-authorizations/`, and `.runtime/lineages/` are empty (`0` entries).

Start an unseen world with default rules and the standard `S2` build (Evacuee / Shelter / Survivor, unmodified `8/8/8/8`, zero traits, zero extra skills, default `story_teller` pool). Use `continuous-play-validation-1170` as both `labels.world` and `labels.lineage` (`lineage_key = e4e994403a60315a6dacc35120068650`); the player chooses the survivor name and remaining setup. Start with empty `delivered-knowledge/6`, `player-source-index/2` and `player-working-state/1`, and a fresh lineage-specific `curator-knowledge/7` store whose `knowledge_root` is `.runtime/knowledge/continuous-play-validation-1170` (under which the runner writes the game repository at `.runtime/knowledge/continuous-play-validation-1170/cdda`). [Campaign procedure](../operations/campaign-run.md#freeze-delivered-knowledge)

## Active contracts and retired paths

Active on `ae32ad21`: `campaign-run/17`, `player-driver/10`, `campaign-receipt/10`, `campaign-watch-start/5`, `campaign-watch-terminal/5`, `finish-up-request/1`, `player-host/15` (`telemetry_version: 15`, `player-host-inputs/7`), `player-working-state/1`, `player-source-index/2`, `curator-knowledge/7` (`curator-fact/8`), `delivered-knowledge/6`, `curator-gate/3`, `curator-runner-config/4`, `curator-host/3`, `curator-runner-status/3`, `lineage-head/2`, `lineage-config/1`, `operational-notes-head/1`, `spend-authorization/2` (with supervisor-owned loopback broker `tools/spend_broker.py` holding dispatch until admission release), `operational-notes/2`, `sleep-consolidation/2`, `computer-session/2`, `computer-status/3`, `trace-projection/4`, `dev-run/4`, `run-metrics/2`, and `spectator-view/9` (all shared Python/JS schema strings generated from `harness/contracts.py`). No schema version changes in this freeze.

Retired and absent from this package:

- `player-driver/9`, `campaign-receipt/9`, and `spectator-view/8` (superseded by `#1207` and `#1209`);
- fake spectator browser fixtures (`tests/fixtures/spectator/{server,refresh,synthetic}.py`, `tests/fixtures/spectator/real_pass.cjs`, 18 static JSON snapshots, `tests/campaign_watch_browser_fixture.py`, `tests/spectator_lane*`; replaced in `tests/fixtures/spectator/` by the real-stack helper) and finished `#1083` `tools/program_spike/` (retired in `#1210` and `#1211`);
- per-admission mechanical ceilings (`max_actors`, `wall_seconds`, `limits.max_*`, `ending_reserve.inputs/requests/frames`, `65,536`-request bridge cap);
- per-admission spend slices and background sub-caps (`spend-authorization/1`, `spend_limit_usd`, `unpriced_request_usd`, `reflection.spend_cap_usd`, `curator.cap_usd`, `session_cap_usd`, `hygiene.pass_cap_usd`, `hygiene.max_spend_share`);
- retired `campaign-run/16` labels, retired proxy stop names (`proxy-revoked`, `proxy-unsettled`), and pre-`#1186` lineage/sleep/viewer contracts (`lineage-head/1`, `sleep-consolidation/1`, `operational-notes/1`, `spectator-view/6`) — all historical readers stay isolated in `harness/historical/`.

## Frozen Session 1 and continuation prompt

All sessions use the exact UTF-8 text below, including the final newline, retained byte for byte from `#1104`, `#1115`, `#1128`, `#1142`, `#1156`, and the 5 December freeze. Its SHA-256 is `5ecb1f95ecfbda8ab2d6a63e79eb895094f6229dcf3cc582fcef27acab8af03e`. Continuations preserve `prompt.txt` byte for byte. [Campaign procedure](../operations/campaign-run.md#clean-stop-resume)

```text
Your assignment is one fresh world with default world rules and a custom Survivor in Evacuee, starting at Shelter, using a standard character build: keep the default Survivor selection on the Points tab (in this CDDA build the default story-teller Points tab shows Survivor with no enforced numeric point limits, which is expected), keep baseline stats unmodified at 8/8/8/8, add no starting skills beyond the chosen scenario and profession, choose zero traits so the Summary build ratings stay average/underpowered (never overpowered), and do not use Freeform or an Overpowered build. Choose the survivor's name and all remaining setup options yourself. If you are the first actor on the opening admission of this fresh lineage, the operator has verified that it starts with no saved world or survivor. Observe the current screen and begin the assigned setup from the menu you see. On a resumed admission, observe the current screen and continue the same survivor from the saved checkpoint. If you have a sealed report from a predecessor in this session, observe first and use the report as fallible context to continue the same game or its unfinished setup. If the screen conflicts with the assignment and you cannot establish how to continue, stop and report what you see.

On the title screen, inspect the New Game submenu if it is already open. If you change menus or move a selection during title-screen setup, read the returned view before sending a confirmation. Confirm Custom Character only after a returned view visibly highlights it. During loading or an ambiguous transition, observe before entering another command. In the editor, keep the default Survivor selection on the Points tab, choose Evacuee, Survivor and Shelter, keep stats at 8/8/8/8, starting skills unchanged from the scenario and profession, and zero traits, and confirm the editor Summary ratings stay non-overpowered (not Freeform or Overpowered). Read back the accepted scenario, profession, location, stats, traits and Summary build rating in the editor before starting play. Inspect any confirmation view before accepting it. If an assigned choice remains unclear, observe again and stop if it cannot be verified. Once play opens, verify the displayed survivor name, starting setting and in-game clock using ordinary observations.

Establish a sustainable place to work and sleep. Make useful progress on survival, camp, replenishment or exploration needs and resume useful work after rest and waking (with or without an alarm) when feasible. You choose all actions, routes, objectives and timing. Let actual survival, observed needs and environmental constraints govern your schedule. When an earlier observation or curated memory item matters to a real choice, verify it against the current view and report its source, applicable condition, practical alternatives and observed result. Obtain a visible survivor name and in-game clock near a useful milestone when feasible. End when required by safety, lack of a feasible path or the host.

Before ending, capture the displayed survivor name, exact in-game clock and an unrelated persisted detail for Save. Use ordinary Save to title, then separately Quit the application normally. Report the world, survivor, starting build/rating, saved clock, observed progress, daily needs status, uncertainty and next useful objective. Keep Save, native exit and delivery acknowledgement distinct. Collect an uncertain operation on its original ID. Do not replay it.
```

## Frozen package, lineage policy, and routes

### Lineage configuration (`lineage-config/1`)

Immutable per-lineage configuration written under `.runtime/lineages/e4e994403a60315a6dacc35120068650/config.json` by `tools/campaign_package.freeze_manifest` and pinned by `lineage.config_sha256` on every session in the lineage (`curator.config_sha256` is the exact SHA-256 of the frozen `curator-runner-config/4` JSON below: `35176a9b48adf7e15fbf82145ba140de4179a6e98ef6dffe4ddba9ce89653f25`):

```json
{
  "schema": "lineage-config/1",
  "lineage_key": "e4e994403a60315a6dacc35120068650",
  "world": "continuous-play-validation-1170",
  "live_knowledge_updates": true,
  "reflection": {
    "every_decisions": 20,
    "max_requests": 12,
    "timeout_seconds": 60
  },
  "curator": {
    "config_sha256": "35176a9b48adf7e15fbf82145ba140de4179a6e98ef6dffe4ddba9ce89653f25",
    "drain_seconds": 180
  },
  "persistence": {},
  "storage": {
    "floor_bytes": 536870912,
    "finish_bytes": 1073741824,
    "recent_frame_seconds": 300,
    "pin_all_frames": false
  },
  "recovery": {
    "consecutive_failures": 5,
    "failures_per_hour": 30,
    "backoff_seconds": 10
  },
  "finish_up": {
    "grace_seconds": 600
  }
}
```

### Campaign manifest (`campaign-run/17`)

Each session directory under `.runtime/computer-sessions/` uses a descriptive bounded package name matching `^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$` (never `run`, e.g. `continuous-play-validation-1170-s01`, `continuous-play-validation-1170-s02`). Complete `manifest.json` via `tools.campaign_package.freeze_manifest` with the fresh 32-hex `session`, clean `launch_sha` `source_commit`, all 8 `files` digests, both `private_files` digests (`knowledge-full.json`, `units.json`), `initial_files` (including the prepared wrapper, `options.json`, frozen `curator-runner-config.json`, and for continuations `expected-save-manifest.jsonl`), `native`, `library`, `shared_lock`, `player_store`, `host.argv`, loopback `port`, `lineage` (`parent_checkpoint_sha256: null` on Session 1, parent checkpoint digest on continuations), and `authorization`: set `authorization.id` to the CLI alias `"auth-1170"` (the ledger directory name under `.runtime/spend-authorizations/auth-1170/`) and `authorization.policy_sha256` to the `policy_sha256` returned by `tools.spend_authorization create auth-1170 ...`. [Campaign package contract](../operations/campaign-run.md#construct-a-package)

```json
{
  "schema": "campaign-run/17",
  "labels": {
    "world": "continuous-play-validation-1170",
    "lineage": "continuous-play-validation-1170"
  },
  "context": {"ruleset": "standard"},
  "effort": "medium",
  "port": 8766,
  "operation_bounds": {},
  "recovery": {"consecutive_failures": 5, "failures_per_hour": 30, "backoff_seconds": 10},
  "storage": {"floor_bytes": 536870912, "finish_bytes": 1073741824, "recent_frame_seconds": 300, "pin_all_frames": false},
  "finish_up": {"grace_seconds": 600},
  "authorization": {"id": "auth-1170", "policy_sha256": "FROM_CREATE_JSON"},
  "experiment_overlay": null
}
```

### Player and asynchronous reflection (`player-host/15`)

The selected route uses `openai/gpt-6.1-terra` at `medium` effort on OpenRouter `default`, pinned `only`/`order`: `["openai", "azure"]`, `allow_fallbacks: false`, `require_parameters: true`, `max_context_images: 39`, `context_image_block: 20`, `context_cut: {"high_mark": 60000, "low_mark": 20000, "min_free": 10}`, `context_reserve_tokens: 32768`, `request_timeout_seconds: 60`, and `reflection: {"every_decisions": 20, "max_requests": 12, "timeout_seconds": 60}` (matching `lineage-config/1` identically). The rate card is `data/curator/openrouter-prices-2026-11-08.json` (SHA-256 `d3d6dcb898e9967fa7343272516e0f66403e21f9bfcf6fe509b9c7f9c5714a4e`); live OpenRouter catalog pricing checked on 6 December 2026 confirms base USD per million tokens remain `1 / 5 / 0.05 / 1.25` and the `272k+` tier remains `2 / 7.5 / 0.1 / 2.5`. At runtime, `tools/campaign_player.py` replaces the placeholder `broker_url` and `reflection_broker_url` capability URLs with distinct per-session supervisor-issued loopback broker capability URLs (`http://127.0.0.1:<port>/cap/<64-hex>`). [Current model decision](../decisions/owner-decisions.md#current-player-model-and-effort-stay) · [Default-tier decision](../decisions/owner-decisions.md#development-runs-use-current-default-route) · [Pi player host reference](../../tools/player_host/README.md)

```json
{
  "schema": "player-host/15",
  "broker_url": "http://127.0.0.1:49152/cap/0000000000000000000000000000000000000000000000000000000000000000",
  "reflection_broker_url": "http://127.0.0.1:49152/cap/1111111111111111111111111111111111111111111111111111111111111111",
  "request_timeout_seconds": 60,
  "service_tier": "default",
  "max_context_images": 39,
  "context_image_block": 20,
  "context_reserve_tokens": 32768,
  "endpoint_costs": {
    "openai": {"input": 1, "output": 5, "cacheRead": 0.05, "cacheWrite": 1.25},
    "azure": {"input": 1, "output": 5, "cacheRead": 0.05, "cacheWrite": 1.25}
  },
  "reflection": {
    "every_decisions": 20,
    "max_requests": 12,
    "timeout_seconds": 60
  },
  "context_cut": {
    "high_mark": 60000,
    "low_mark": 20000,
    "min_free": 10
  },
  "model": {
    "id": "openai/gpt-6.1-terra",
    "name": "GPT-6.1 Terra (OpenRouter)",
    "api": "openai-completions",
    "provider": "openrouter",
    "baseUrl": "https://openrouter.ai/api/v1",
    "reasoning": true,
    "thinkingLevelMap": {
      "off": null,
      "minimal": "minimal",
      "low": "low",
      "medium": "medium",
      "high": "high",
      "xhigh": "xhigh"
    },
    "input": ["text", "image"],
    "cost": {"input": 1, "output": 5, "cacheRead": 0.05, "cacheWrite": 1.25},
    "contextWindow": 1048576,
    "maxTokens": 16384,
    "compat": {
      "supportsReasoningEffort": true,
      "thinkingFormat": "openrouter",
      "openRouterRouting": {
        "only": ["openai", "azure"],
        "order": ["openai", "azure"],
        "allow_fallbacks": false,
        "require_parameters": true
      }
    }
  }
}
```

### Live curator and rolling Sleep (`curator-runner-config/4` and `sleep-consolidation/2`)

The `terra` arm selects `openai/gpt-6.1-terra` at `medium` effort with `service_tier: "flex"`, the `40/60` cadence, `#1068`/`#1136` tuned hygiene, and opt-in session-boundary `flex_escalation`. Notice `knowledge_root` omits the trailing `/cdda` segment because `harness/curator/knowledge.py` appends the game name (`cdda`), placing the published repository at `.runtime/knowledge/continuous-play-validation-1170/cdda` (the exact path Step 7 passes to `tools.knowledge_export`). Under `spend-authorization/2`, live curation and hygiene draw from the single shared rolling envelope with zero artificial sub-caps (validated SHA-256 `35176a9b48adf7e15fbf82145ba140de4179a6e98ef6dffe4ddba9ce89653f25`). [Curator route decision](../decisions/owner-decisions.md#curation-cost-cadence-and-non-realtime-tier-1027) · [Tracked arms](https://github.com/CVX-Hull/enactive/blob/db026f95/data/curator/shadow-arms.json) · [Runner configuration](../../tools/curator_host/live_runner.py)

```json
{
  "schema": "curator-runner-config/4",
  "knowledge_root": ".runtime/knowledge/continuous-play-validation-1170",
  "arm": "terra",
  "service_tier": "flex",
  "flex_escalation": {
    "after_deferrals": 3,
    "cooldown_windows": 2,
    "cooldown_seconds": 600
  },
  "trigger_steps": 40,
  "ceiling_steps": 60,
  "poll_seconds": 15,
  "watch_seconds": 5,
  "hygiene": {
    "enabled": true,
    "min_windows": 3,
    "max_unexamined_steps": 25,
    "max_requests": 8,
    "wall_seconds": 150,
    "max_consecutive_failures": 2
  }
}
```

Rolling Wake-segment Sleep consolidation (`sleep-consolidation/2`, `tools/curator_host/sleep.py`) runs against an active launch claim using the supervisor's scoped loopback broker capability published to `RUN/private/sleep-broker-url` (bound by `tools/campaign_supervision.py` to the `curator` route when a curator config is present, and removed on supervisor closeout). Passing `--model` and `--service-tier` matching the curator route is mandatory (omitting `--model` abstains immediately with `no_model_configured`):

```sh
.venv/bin/python -m tools.curator_host.sleep \
  --world continuous-play-validation-1170 \
  --lineage continuous-play-validation-1170 \
  --run RUN \
  --session SESSION \
  --broker-url "$(cat RUN/private/sleep-broker-url)" \
  --model openai/gpt-6.1-terra \
  --service-tier flex
```

`tools/campaign_supervision.py` automatically passes `--sleep-consolidation <lineage>/sleep/<SESSION>/sleep-summary.json` to `harness.viewer` (`#1209`), so `spectator-view/9` surfaces `sleep-consolidation/2` `spend_usd`, `tokens.rsi_tax_ratio`, and `tokens.rsi_tax_within_budget` live in Curator and Diagnostics as soon as Sleep writes `sleep-summary.json` (reporting `source_status: "missing"` before Sleep writes, `source_status: "available"` on `<SESSION>` once written, and `source_status: "other_run"` on any other session discovered via `--runs`). Sleep enforces:

- disjoint closed Wake segments `{session, op_seq_range, attempt_range}` strictly below the store's `settled_through` and the foreground attempt frontier, read in bounded pages (`OP_PAGE_LIMIT = 256`, `MAX_SEGMENT_OPS = 4096`) with no game or lineage lock held;
- a `< 5%` cumulative `RSI Tax = sleep_tokens / wake_tokens` pre-dispatch admission bound (`floor((W - 1) / 20)` Sleep tokens over foreground Wake tokens `W`): abstaining at `$0` when Wake usage is zero, unusable, or when the pre-dispatch token reservation (prompt bound plus maximum completion allowance) exceeds remaining budget, booking actual reported Sleep tokens after each response (or retaining the full reservation as incomplete accounting `tokens.incomplete_attempts > 0` if usage is absent), and halting/rejecting publication on any actual overrun (`tokens.rsi_tax_within_budget: false`, which scores Fail under Row 7);
- pinned 7-file `FROZEN_FILES` input manifest hash (`sleep-pinned-inputs/1`, bound to `(session, claim_id, manifest_sha256, parent_checkpoint_sha256)`);
- deterministic and paired regression gating (zero LLM self-grading, Wave 6 step-153 counterexample probe intact) and a bounded rejection ledger;
- atomic six-field `operational-notes-head/1` compare-and-swap publishing content-addressed private `operational-notes/2` revisions under `.runtime/lineages/e4e994403a60315a6dacc35120068650/operational-notes/<sha256>.json` (never mutating the claimed parent checkpoint in `lineage-head/2`; refused after closeout, successor launch, or Emergency Pause);
- `sleep-summary.json` spend and token accounting (`spend_usd`, `tokens.wake_foreground_tokens`, `tokens.wake_usage_complete`, `tokens.sleep_tokens`, `tokens.sleep_attempts`, `tokens.incomplete_attempts`, `tokens.rsi_tax_budget_tokens`, `tokens.rsi_tax_within_budget`, surfaced with `rsi_tax_ratio` in `spectator-view/9`).

[Curator hosts](../operations/curator-hosts.md) · [Curator component](../components/curator.md)

## Pricing and continuation

### Single-pool rolling spend model (`spend-authorization/2`)

Under the owner's settled 5 December 2026 decision ([`#continuous-play-boundary-contracts-1193-2026-12-05`](../decisions/owner-decisions.md#continuous-play-boundary-contracts-1193-2026-12-05)), one rolling SQLite WAL envelope (`spend-authorization/2`) backed by the supervisor-owned loopback broker (`tools/spend_broker.py`, holding upstream dispatch until pre-admission readiness passes) serves foreground play, asynchronous reflection, live curator/hygiene, and rolling Sleep with **zero per-admission slices and zero artificial background sub-caps**. `limit_usd` and `finish_reserve_usd` act as **local pre-dispatch admission bounds**: every ordinary (non-finish-up) upstream request takes a transient pre-dispatch estimated hold against `tracked_spend + active_holds + hold_usd + max(0, finish_reserve_usd - finish_spent_or_held) <= limit_usd` (`tools/spend_authorization.py`), and settles best-effort after the response arrives (booking actual provider-reported cost even if a single in-flight call settles slightly above its pre-dispatch hold, or token-estimated / `$0` diagnosed `missing_usage` row when usage is absent; crashed/abandoned holds recover diagnostically via `tools.spend_authorization recover` without wedging or revoking the envelope). Pre-dispatch holds on the `player` and `reflection` lanes are estimated from the route's base `model.cost` (`tools/campaign_supervision.py`, `1 / 5 / 0.05 / 1.25` per MTok; context cuts at `60k` tokens keep foreground prompts far below the `272k` long-prompt tier), whereas `curator` and `sleep` load `data/curator/openrouter-prices-2026-11-08.json` (which includes the `272k+` long-prompt overrides). Crossing the protected reserve boundary returns `spend-reserve-reached` to foreground `player` (triggering orderly finish-up) and `reserve-protected` to background lanes (`reflection`, `curator`, `sleep`). Only the finishing foreground may draw `finish_reserve_usd` (subject to `finish_spent_or_held + hold_usd <= finish_reserve_usd` and `tracked_spend + active_holds + hold_usd <= limit_usd`), and **the owner-managed external OpenRouter API key credit cap remains the ultimate upstream request-admission ceiling** (OpenRouter refuses new requests once the key limit is reached, though already in-flight requests can settle slightly above it).

### Empirical anchors

Sealed campaigns on the same model/route: `#1156` (`$1.499169450` provider-reported / `$1.646549450` conservative for 1 session), `#1142` (`$0.855637725` reported), `#1128` (`$4.787289000` reported across 3 sessions), `#1115` (`$4.08333385`), and `#1104` (`$4.663572650` reported). In addition, the bounded pre-`#1170` live smoke on `ae32ad21` recorded `$0.6216617` broker-tracked spend across 4.6 min of `openai/gpt-6.1-terra` play plus 5 curator publications (`$0.0280099` finish-up reserve drawn; curator ran on `default` tier at faster `12/18` cadence with hygiene disabled and `0` Sleep holds, plus `2` zero-valued client-disconnect `missing_usage` rows). Expected actual spend for 2–4 continuous sessions under the frozen `flex` / `40/60` route (including live curation, reflection, and rolling Sleep under `< 5%` RSI Tax) is **about `$2.50–$8.00`**.

### Option A: Wave-6-equivalent rolling envelope (recommended)

| Item | Value |
| --- | ---: |
| Single-pool rolling local admission limit (`--limit-usd`, `48 h` UTC expiry from first launch, zero rollover; external OpenRouter key credit cap is the ultimate upstream admission ceiling) | **$36.00** |
| Protected foreground finish-up reserve (`--finish-reserve-usd`, drawn only during finishing foreground) | **$2.00** |
| Initial single-pool ordinary working budget (`limit_usd - finish_reserve_usd`) | **$34.00** |
| Planned sessions (Session 1 opening + Session 2 clean Resume continuation) | `2` |
| Contingency continuations (only if a **required** scorecard row remains unexercised and both spend gates hold) | up to `2` (max `4` total) |
| Expected actual spend (2–4 sessions) | **$2.50–$8.00** |

- **Broker gate (`tools/spend_broker.py`):** every ordinary pre-dispatch hold enforces `tracked_spend + active_holds + hold_usd + max(0, $2.00 - finish_spent_or_held) <= $36.00`; every finishing-foreground pre-dispatch hold enforces `finish_spent_or_held + hold_usd <= $2.00` and `tracked_spend + active_holds + hold_usd <= $36.00`.
- **All-lane continuation gate (operator check before every continuation):**
  1. Inspect `.venv/bin/python -m tools.spend_authorization status auth-1170` and require `revoked: false`, `expired: false`, `active_holds == "0"`, remaining time well above `finish_up.grace_seconds`, **sufficient remaining finish-up reserve** (`$2.00 - finish_spent_or_held >= max($0.50, largest_prior_finish_spend)`, so the next session's planned finish-up calls will not be refused by an exhausted reserve), AND exact all-lane standing actual-spend headroom across all four lanes (`player`, `reflection`, `curator`, `sleep`): `tracked_spend + 2 × largest_all_lane_session_usd + max(0, $2.00 - finish_spent_or_held) <= $36.00` (each closed session's all-lane spend is the exact `Decimal` sum of `settled_usd` across every hold in `SETTLED_STATES = {"settled", "missing_usage"}` for that `session`). At expected `$1.65–$2.50`/session all-lane spend with `$0.03–$0.10` finish spend per session, both ordinary headroom (`>= $21.50`) and remaining finish reserve (`>= $1.70`) clear comfortably before Session 4.
  2. Run `.venv/bin/python -m tools.run_ledger --ledger STAGING_LEDGER totals --study 1170 --envelope 36` over the staging player+reflection receipt ledger (`dev-run/4`, initialized from `data/evaluation/runs.jsonl` inside a gitignored `.runtime/` directory so the checkout stays clean for successor preflight) and require `accounting_complete: true` and `admit: true` (any receipt with `unreported_attempts > 0` sets `accounting_complete: false` and `admit: false`, halting continuation until resolved).

### Option B: Tight two-session rolling envelope (no contingency)

| Item | Value |
| --- | ---: |
| Single-pool rolling local admission limit (`--limit-usd`, `48 h` UTC expiry from first launch, zero rollover; external OpenRouter key credit cap is the ultimate upstream admission ceiling) | **$18.00** |
| Protected foreground finish-up reserve (`--finish-reserve-usd`) | **$1.50** |
| Initial single-pool ordinary working budget (`limit_usd - finish_reserve_usd`) | **$16.50** |
| Planned sessions (Session 1 opening + Session 2 clean Resume continuation; zero contingency) | up to `2` |
| Expected actual spend (2 sessions) | **$2.50–$5.00** |

- **Tradeoff:** half the maximum ceiling, but zero contingency continuations if a required scorecard row happens to remain unexercised after Session 2. Before admitting Session 2 under Option B, the operator enforces the exact same broker checks as Option A (`revoked: false`, `expired: false`, `active_holds == "0"`, remaining time well above `finish_up.grace_seconds`, **remaining finish-up reserve** `$1.50 - finish_spent_or_held >= max($0.50, largest_prior_finish_spend)`, and `tracked_spend + 2 × largest_all_lane_session_usd + max(0, $1.50 - finish_spent_or_held) <= $18.00` — giving a spend-only Session 1 threshold of `<= $5.50` when the full `$1.50` finish reserve is intact), and `tools.run_ledger --ledger STAGING_LEDGER totals --study 1170 --envelope 18` separately requires `accounting_complete: true` and `admit: true`.

### Execution and continuation procedure

1. **Verify external key credit limit/reset policy and create the single-pool SQLite WAL envelope once before Session 1:** confirm the owner-managed OpenRouter API key's remaining credit limit and reset policy are active and bounded appropriately for the chosen option, then create `auth-1170` (recording the returned `policy_sha256` and using the CLI alias `"auth-1170"` as `manifest.authorization.id`):
   ```sh
   .venv/bin/python -m tools.spend_authorization create auth-1170 \
     --lineage-key e4e994403a60315a6dacc35120068650 \
     --limit-usd LIMIT --finish-reserve-usd RESERVE --expires-at UTC_48H
   ```
2. Prepare Session 1 package directory `RUN` (e.g. `.runtime/computer-sessions/continuous-play-validation-1170-s01`):
   - Export empty `delivered-knowledge/6`: `.venv/bin/python -m tools.knowledge_export --empty --package RUN --world continuous-play-validation-1170 --lineage continuous-play-validation-1170 --context ruleset=standard`.
   - Build `source-index.json` and empty `working-state.json`: `.venv/bin/python -m tools.source_index --package RUN --world continuous-play-validation-1170 --lineage continuous-play-validation-1170`.
   - Generate `mcp-template.json`: `.venv/bin/python -m tools.configure_player_tools --template --output RUN/mcp-template.json`.
   - Write `route.json`, `target.json`, `prompt.txt`, `context.txt`, and `curator-runner-config.json` (with `"knowledge_root": ".runtime/knowledge/continuous-play-validation-1170"`), freeze Session 1 via `tools.campaign_package.freeze_manifest`, and verify offline with `.venv/bin/python -m tools.campaign_package --run RUN`.
3. Launch supervised Session 1 (passing `--runs .runtime/computer-sessions` so the live watch gateway discovers sibling campaign sessions across continuations):
   ```sh
   .venv/bin/python -m tools.campaign_supervision --run RUN --runs .runtime/computer-sessions
   ```
   (The supervisor starts the loopback spend broker in pre-admission hold, acquires the two-phase launch claim `starting -> active`, starts `harness.viewer` (`spectator-view/9`) wired with `--runs .runtime/computer-sessions` and `--sleep-consolidation <lineage>/sleep/<SESSION>/sleep-summary.json`, starts the custodian and frozen curator runner, verifies bounded pre-admission readiness across viewer/custodian/curator before atomically releasing Actor 1 and publishing `RUN/private/sleep-broker-url`, and fails cleanly as `failed_pre_actor` at `$0` if any startup probe fails.)
4. Once `settled_through` advances over ordinary play (with `>= 3` runner-confirmed advancing ingestion windows, backlog within hygiene's threshold, at least one covered cut, a usable reflection, and at least one same-process actor rotation when naturally reached), invoke rolling Wake-segment Sleep over the settled Wake prefix while the claim is active:
   ```sh
   .venv/bin/python -m tools.curator_host.sleep \
     --world continuous-play-validation-1170 \
     --lineage continuous-play-validation-1170 \
     --run RUN --session SESSION \
     --broker-url "$(cat RUN/private/sleep-broker-url)" \
     --model openai/gpt-6.1-terra --service-tier flex
   ```
   Capture and save read-only live `spectator-view/9` probe evidence through the running supervised watch gateway (including `GET /`, `GET /api/status`, `POST /api/status -> 403`, `/api/view/run/<SESSION>/{summary,working-state,curator,telemetry}` — using `/telemetry` for Diagnostics and `/summary` + `/curator` to verify `source_status: "available"`, `spend_usd`, `tokens.rsi_tax_ratio`, and `tokens.rsi_tax_within_budget`) into a project-local staging capture directory (e.g. `$STAGING/viewer-probes/`) for sealing.
5. Request a planned orderly finish-up via `.venv/bin/python -m tools.campaign_resume request-finish-up --run RUN`, allowing bounded `finish_up.grace_seconds: 600` and `curator.drain_seconds: 180`, and verify clean supervised closeout (`outcome` in `{"completed", "orderly_stop"}`, `settled_closeout(driver, receipt)` satisfied — either `driver.operation_tail.op_seq == driver.settled_through` with `terminal_unacknowledged_input: null` or verified `player-driver/10` `terminal_unacknowledged_input` with `native_exit_zero: true` — `normal_native_exit_zero: true`, `native_absence_verified: true`, and automatic `lineage-head/2` advancement or `.venv/bin/python -m tools.campaign_resume advance --run RUN`).
6. Record and evaluate the closed session into a gitignored project-local staging directory (e.g. `STAGING=.runtime/computer-sessions/continuous-play-validation-1170-staging`, copying `data/evaluation/runs.jsonl` and `data/evaluation/run-metrics.jsonl` there once before Session 1 so the tracked checkout stays clean for successor `campaign_package` preflight):
   - Append the `dev-run/4` ledger row: `.venv/bin/python -m tools.run_ledger --ledger "$STAGING/runs.jsonl" record RUN --study 1170`.
   - Produce the Core 5 evaluation record and update the staging `run-metrics/2` snapshot: `.venv/bin/python -m tools.evaluate evaluate-run RUN --root .runtime/evaluations --binding cdda` followed by `.venv/bin/python -m tools.evaluate evaluate-table <RECORD_SQLITE3> --snapshot "$STAGING/run-metrics.jsonl"`.
   - Check both continuation spend gates: `.venv/bin/python -m tools.spend_authorization status auth-1170` (including remaining finish-up reserve and all-lane headroom) and `.venv/bin/python -m tools.run_ledger --ledger "$STAGING/runs.jsonl" totals --study 1170 --envelope LIMIT`.
7. Prepare and run Session 2 (clean Resume continuation, e.g. `SUCCESSOR=.runtime/computer-sessions/continuous-play-validation-1170-s02`):
   - Verify the predecessor and print the successor binding via `.venv/bin/python -m tools.campaign_resume resume --run RUN`.
   - Copy `RUN/save-manifest.jsonl` to `SUCCESSOR/expected-save-manifest.jsonl`.
   - Export latest confirmed `curator-knowledge/7` (`vN`) from the game repository written under `knowledge_root`: `.venv/bin/python -m tools.knowledge_export .runtime/knowledge/continuous-play-validation-1170/cdda --version vN --package SUCCESSOR --world continuous-play-validation-1170 --lineage continuous-play-validation-1170 --context ruleset=standard`.
   - Verify `.runtime/lineages/e4e994403a60315a6dacc35120068650/board-commits/<board_commit>.json` via `tools.player_working_state.read_board_commit`, serialize the bare Board via `serialize_working_state(...)`, and build `source-index.json` + `working-state.json` via `.venv/bin/python -m tools.source_index --package SUCCESSOR --world continuous-play-validation-1170 --lineage continuous-play-validation-1170 --extra-run RUN --prior-working-state <BARE_BOARD_FILE>`.
   - Freeze Session 2 via `freeze_manifest`, validate offline with `.venv/bin/python -m tools.campaign_package --run SUCCESSOR`, and launch with sibling discovery enabled: `.venv/bin/python -m tools.campaign_supervision --run SUCCESSOR --runs .runtime/computer-sessions`.
   - After Session 2 writes its own `sleep-summary.json` (via Step 4's `tools.curator_host.sleep` on `SUCCESSOR`), capture and save live `spectator-view/9` projections through the running gateway for BOTH the active `SUCCESSOR` session (`source_status: "available"`) AND the closed predecessor `RUN` session (`source_status: "other_run"`) into `$STAGING/viewer-probes/` for sealing.
8. Under Option A only, Sessions 3 and 4 are contingency continuations on the same living, cleanly closed lineage, used solely when a **required** scorecard row remains unexercised and both spend gates hold. On campaign completion or stop, revoke the envelope via `.venv/bin/python -m tools.spend_authorization revoke auth-1170` (zero rollover), seal every completed session package and the campaign bundle — explicitly including the saved live viewer probe captures (`$STAGING/viewer-probes/`), the lineage Sleep and operational-notes artifacts (`.runtime/lineages/e4e994403a60315a6dacc35120068650/{head.json,config.json,sleep/,operational-notes/,board-commits/}`), and the revoked spend broker ledger (`.runtime/spend-authorizations/auth-1170/`) — with `.venv/bin/python -m tools.evidence seal`, verify all seals with `.venv/bin/python -m tools.evidence verify --full`, and only then append every sealed session to tracked `data/evaluation/runs.jsonl` and `data/evaluation/run-metrics.jsonl` in the dated acceptance PR.

## Execution boundaries and stop rules

Stop Rules 1–5:

1. **Envelope, session-count, remaining finish-up reserve, or 48-hour expiry cap**, or a broker `spend-reserve-reached` / all-lane `tools.spend_authorization status` / `tools.run_ledger totals` refusal (including any `unreported_attempts > 0` receipt setting `accounting_complete: false` and `admit: false` until resolved). Unused dollars expire with zero rollover.
2. **Pre-admission failure (`failed_pre_actor`) or custody, accounting, save-manifest, `lineage-head/2`, or Resume closure fault.** Emergency Pause (`paused_terminal`) and any unresolved, partial, or non-Quit-EOF unsettled unknown delivery stay strictly terminal, and neither input replay nor in-lease recovery is permitted after unknown delivery. Under `tools/campaign_run.py` and `tools/campaign_resume.py` (`player-driver/10`, `campaign-receipt/10`), clean checkpoint advancement and Resume require a verified `completed` or `orderly_stop` terminal passing `settled_closeout(driver, receipt)`: either `driver.operation_tail.op_seq == driver.settled_through` (`terminal_unacknowledged_input: null`) or a store-verified `terminal_unacknowledged_input` where the sole unsettled final operation (`op_seq == settled_through + 1`) is the final actor's normal Quit input (`native_exit_zero: true`, `reason: "Native receive failed: Native channel EOF"`). Any other unsettled operation downgrades custodian `outcome` to `incomplete` and halts continuation under Stop Rule 2. In-lease pre-dispatch transport recovery is permitted only within `recovery` bounds (`consecutive_failures: 5`, `failures_per_hour: 30`, `backoff_seconds: 10`), with `0` unknown operations and an intact Board digest.
3. **Character death.** Stop this lineage and retain evidence and spend.
4. **Opening session without verified play and save.**
5. **Emergency Pause.** Strictly terminal kill (`paused_terminal`); neither checkpoint continuation nor prior-head rollback is permitted on an emergency-paused lineage.

## Prospective acceptance

After sealing every session and the campaign bundle (`tools.evidence verify --full`), commission independent clean-context cross-family read-only scoring over the sealed evidence, with the family, model, and effort chosen from [model routing](../operations/model-routing.md). A violated invariant is a **Fail**. Closing the `#387` and `#136` required core needs **Pass** on all eight **required** rows below, with zero unresolved **Fail** or **Unexercised** required rows.

| Check | Pass evidence | Fail evidence | Unexercised |
| --- | --- | --- | --- |
| 1. Cap-free continuous custody lease, pre-admission handshake, same-process actor rotation, `finish-up-request/1`, and planned-stop curator drain (`#1188`/`#1190`/`#1207`/`#1211`) *(required)* | One live game process per session under `campaign-run/17` with zero artificial `wall_seconds`/`max_actors`/`limits.max_*` caps and clean pre-admission readiness release before Actor 1 (`failed_pre_actor` never triggered; ADR 008 mid-run isolation intact). At least one verified same-process actor rotation inside one healthy lease (`lease_healthy()` held and `deliveries_settled()` true at rotation), proved by either **(a) natural `player_handoff`** (sealed `player-handoff-context/2`, predecessor quiescence, byte-identical `working-state-final.json` transfer) or **(b) clean pre-dispatch transport recovery** (intact Strategic Board transfer from latest verified commit or opening Board). Planned stop uses `finish-up-request/1`, runs `curator.drain_seconds: 180` inside its monotonic deadline with `curator-runner/status.json` recording `drain.examined_ops`, `drain.confirmed_covered_ops`, and terminal `drain.state` in `{"drained", "budget-reached", "deadline-reached", "provider-limited"}` (not `"interrupted"` or active), and closes with `outcome` in `{"completed", "orderly_stop"}`, `settled_closeout(driver, receipt)` true (`player-driver/10`, `campaign-receipt/10`: zero unsettled deliveries or store-verified final Quit-EOF `terminal_unacknowledged_input` with `native_exit_zero: true`), `normal_native_exit_zero: true`, `native_absence_verified: true`, and sealed `computer-session/2` store. | Any artificial cap enforcement, Actor 1 dispatch before readiness release, forced quit inside a healthy lease, lost/doubly held lease, non-Quit-EOF unsettled delivery at rotation or closure, custodian downgrade to `incomplete`, drain `drain.state: "interrupted"`, non-terminal drain state or deadline overrun, missing/conflated `drain.examined_ops` / `drain.confirmed_covered_ops`, or unsettled cleanup. | Zero actor rotations occurred across all leases, or planned-stop `curator_drain` was never exercised: mark Row 1 **Unexercised** (citing offline scale/runtime coverage honestly) and keep `#387`/`#136` core open (contingency-eligible under Option A). |
| 2. Live `curator-knowledge/7` (`vN > v0`), `curator-fact/8`, `curator-gate/3`, and clean-store live curator hygiene (`#1168`, `#1201`, `#1206`, 4 December rule) *(required)* | Linear `v0 -> vN` (`vN > v0`) with `0` `validate_snapshot` errors, `0` `stale_citations`, `0` missing citations, accurate transition-evidence alignment, consistent `ruleset: standard`; **and** hygiene satisfied by either a clean live pass within `max_requests: 8`, **or** a retained `curator-runner-poll/2` telemetry record showing `hygiene.state: "no-work"` with `hygiene.pending_count >= 3` (confirmed windows) and `unexamined_ops <= 25` plus `0` non-deferred hygiene failures derived from sealed hygiene end rows / viewer `hygiene_failed == 0` projection (`harness/viewer/curator_ops.py`), paired with deterministic offline exercised coverage under unchanged `#1068` thresholds (`HARD_STOP_REASONS` aligned to `broker-revoked`/`cleanup-unconfirmed`). | Store corruption, invalid snapshot, `no-read-lock` startup failure, unsupported temporal alignment, ungrounded synthesis `use_citations`, store left at `v0` after any runner-eligible window (`harness/curator/runner.py`: either reaching `trigger_steps` during play or a nonempty settled tail after its actor ends), `hygiene.state: "check-error"`, or any non-deferred hygiene failure (`hygiene_failed > 0` from hygiene end rows / viewer projection). **Fail** takes precedence. | Store remained at `v0` with zero runner-eligible windows (neither `trigger_steps` nor a nonempty post-actor settled tail), fewer than `3` confirmed windows (`hygiene.state: "min-windows"`), `>= 3` windows whose backlog stayed `> 25` (`hygiene.state: "backlog"`), or Flex deferral with `hygiene_failed == 0` and no completed pass or retained `no-work` poll proof: mark Row 2 **Unexercised** and keep `#387`/`#136` core open (contingency-eligible under Option A). |
| 3. Covered `#1118` context cuts on `player-host/15` *(required)* | At least one applied covered cut (`outcome: "cut"`, `uncovered_turns: 0`, valid `covered_through_operation_id`) after coverage advances, preserving active Board goals, `recent_intents`, and omitted `source_ids`; `submission: "none"` does not jam cuts; unknown delivery keeps its barrier. | A cut that stalls or fails when required, a `submission: "none"` jam, or a cut across an unknown-delivery barrier. | No cut pressure after coverage advances (keep `#387`/`#136` core open; contingency-eligible under Option A). |
| 4. Verified clean Resume through `lineage-head/2`, `lineage-config/1`, exact `0 s` reload, and `delivered-knowledge/6` premise transitions *(required)* | Atomic two-phase launch claims (`starting -> active`) under shared game lock + lineage lock + `supervisor-live.lock`, atomic `lineage-head/2` advancement, verified `save-manifest.jsonl` / `expected-save-manifest.jsonl` match, exact `0 s` boundary clock (`rewound: false`, `normal_native_exit_zero: true`), preserved survivor and details, and at least one evidenced `delivered-knowledge/6` premise transition (`ok`/`uncertain`/`stale`) across a Resume adopting `vN > v0`. | Failed or non-atomic head advance, claim reuse, save-manifest mismatch, replayed input, saved/reloaded mismatch, wrong closure framing, or inconsistent premise status. | No Resume occurred, or zero premise transitions across Resume (keep `#387`/`#136` core open; contingency-eligible under Option A). |
| 5. Strategic Board continuity (`player-working-state/1`) and async reflection (`player-host/15`) *(required)* | 100% independent byte-level SHA-256 verification of every `working-state-commits/v<N>.json` and `.runtime/lineages/<key>/board-commits/<sha>.json` (excluded from `trace-projection/4`); byte-identical Strategic Board transfer across inside-session actor rotation and clean Resume; Board-free `player-handoff-context/2`; at least one usable live reflection (`applied` or canonical `unchanged`) dispatched through distinct `reflection_broker_url` with `0` opaque rejections and zero artificial reflection sub-cap faults. | Missing/mismatched commit file, mutated state outside accepted transitions, Board leak into curator or handoff packet, mismatched rotation/Resume digest, zero usable reflections among completed forks, or opaque rejection. | No reflection trigger, or no inside-session actor rotation (aligned with Row 1; keep `#387`/`#136` core open). |
| 6. Single-pool `spend-authorization/2`, `tools/spend_broker.py`, accounting parity (`#1206`), and `dev-run/4` run-ledger / snapshot recording (`#1189`, `#1201`) *(required)* | Exact `Decimal` single-pool SQLite WAL broker ledger (`player`, `reflection`, `curator`, `sleep`) enforcing pre-dispatch ordinary admission (`tracked_spend + active_holds + hold_usd + max(0, finish_reserve_usd - finish_spent_or_held) <= limit_usd`, returning `spend-reserve-reached` to foreground `player` and `reserve-protected` to background lanes at the reserve boundary) and finishing-foreground admission (`finish_spent_or_held + hold_usd <= finish_reserve_usd` and `tracked_spend + active_holds + hold_usd <= limit_usd`) with zero per-admission slices and zero artificial background sub-caps; best-effort per-request settlement across all four lanes (any genuine upstream provider omission or aborted client-disconnect logged cleanly as `missing_usage` without wedging/revoking the envelope); on the player and reflection lanes (`receipt.json` and `tools.run_ledger` scope), every provider-reported numeric `usage.cost` preserved accurately in `receipt.json` `spend.reported_usd` and configured-rate `dollars` populated accurately (`#1206`), with `tools.run_ledger totals` halting continuation whenever `unreported_attempts > 0` (`accounting_complete: false`); on the background `curator` and `sleep` lanes, costs and any `missing_usage` omissions reconciled separately through the broker SQLite ledger (`tools.spend_authorization status auth-1170` `holds` rows) and lane artifacts (`curator-runner/` and `sleep-summary.json`); envelope revoked on closure; every closed session recorded cleanly via `tools.run_ledger record` (`dev-run/4`) and `tools.evaluate evaluate-table --snapshot` (`run-metrics/2`) with zero schema errors. | Pre-dispatch admission breach of local limit or finish reserve, unrevoked leaked credential to host, wedged broker on missing usage, dropped or misparsed **provider-reported** numeric `usage.cost` on any lane (parser regression), zeroed configured-rate `dollars`, continuation admitted despite player/reflection `unreported_attempts > 0` (`accounting_complete: false`), unreconciled broker vs lane spend, failed `tools.run_ledger record` or `evaluate-table --snapshot` on a real `campaign-run/17`/`campaign-receipt/10` package, or failed final `revoke`. | None expected (a genuine upstream omission / aborted-call `missing_usage` is classified explicitly as incomplete accounting — holding continuation via `run_ledger totals` when on player/reflection and audited via broker `holds` + lane artifacts when on curator/sleep — rather than a parser regression). |
| 7. Rolling Wake-segment `sleep-consolidation/2` and private `operational-notes/2` (`#1189`/`#1190`/`#1206`) *(required)* | Rolling Sleep runs during an active launch claim over a closed Wake segment strictly below `settled_through` through the supervisor's broker (`RUN/private/sleep-broker-url`, `--model openai/gpt-6.1-terra --service-tier flex`), writing `sleep-summary.json` with pinned 7-file `FROZEN_FILES` hash (`sleep-pinned-inputs/1`), non-null `spend_usd`, `tokens.wake_usage_complete: true` (`tokens.wake_foreground_tokens > 0`), `tokens.incomplete_attempts == 0`, `tokens.rsi_tax_within_budget: true` (`tokens.sleep_tokens <= floor((W - 1) / 20)`), plus disposition-specific proof: **(a) `disposition: "published"`:** `gate.passed: true` (deterministic/paired probes, zero LLM self-grading, Wave 6 step-153 probe intact), non-operator `authority_tier`, notes `<= 2,048` tokens, atomic six-field `operational-notes-head/1` CAS, verified fenced Wake-boundary rendering on a subsequent actor/session, and `trace-projection/4` exclusion + prose redaction of private Notes; **or (b) clean semantic `disposition: "abstained"`** (`no_op_unchanged` or `noisy_or_unresolved_evidence`) with zero fault within `< 5%` RSI Tax. | **Fail takes precedence:** frozen-manifest mismatch, actual post-response RSI overrun (`tokens.sleep_tokens > tokens.rsi_tax_budget_tokens` or `tokens.rsi_tax_within_budget: false`), incomplete Sleep (`tokens.incomplete_attempts > 0`) or incomplete/zero Wake usage on a completed priced Wake segment, `disposition: "failed"`, `no_model_configured`, LLM-graded gate, operator-tier note, notes `> 2,048` tokens, CAS mutation of parent checkpoint, unfenced notes render, or private Notes leak in `trace-projection/4`. | No Sleep run executed, clean gate rejection (`disposition: "rejected"` within RSI Tax), or clean zero-overrun budget abstention (`sleep_prompt_exceeds_rsi_budget` / `rsi_tax_budget_exhausted`) without a software defect: mark Row 7 **Unexercised** and keep `#387`/`#136` core open (contingency-eligible under Option A). |
| 8. Custody, independence, standard `S2` build, mandatory live `spectator-view/9` parity (`C-SPECTATOR`, `#1204`/`#1208`/`#1209`), and settled cleanup *(required)* | Pixel-verified standard `S2` build (`8/8/8/8`, zero traits, zero extra skills, non-overpowered ratings); 100% 1:1 input provenance; zero lead inputs or hints; sealed live read-only `spectator-view/9` probe captures through the supervised watch gateway launched with `--runs .runtime/computer-sessions` (`GET / -> 200`, `/api/status -> 200` `computer-status/3`, painted live `#feed` CDDA canvas, run-scoped endpoints including cursor-paged `/working-state` with `intermediate_commits_without_bytes: 0`, `curator-runner-status/3`, Core 5 metrics, distinct `#runpick` `campaign-run/17` lineage labels, non-zero Diagnostics provider-reported + configured-rate spend, intentional `POST /api/status -> 403` read-only check, and zero console errors or other unexpected HTTP 4xx/5xx responses); live Sleep projection captured through the supervisor-wired `--sleep-consolidation` path verifying `source_status: "available"`, matching `spend_usd`, `tokens.rsi_tax_ratio`, and `tokens.rsi_tax_within_budget` on the active Sleep session AND `source_status: "other_run"` on a closed sibling session exposed via `--runs`; and settled cleanup (`native_absence_verified: true`, `normal_native_exit_zero: true`). | Any standard-build, provenance, independence, closure, save-manifest, ADR 008 read-only/Pause, live stream failure, `C-SPECTATOR` live-parity regression, or `spectator-view/9` projection mismatch violation. | If no session produces a `sleep-summary.json` (aligned with Row 7) or no second session is launched with `--runs` to observe `other_run`, mark the live Sleep viewer projection portion of Row 8 **Unexercised** (keeping `#387`/`#136` core open; contingency-eligible under Option A). |
| Opt. `#1154` player-host stream-start retry and diagnostics *(optional if unexercised)* | Every classified SSE stream-start error emits structured `provider-refusal` (`stream_start_error: true`, `body_read: true`, no raw body leak); when all host retry-gate inputs (`tools/player_host/host.mjs`) are present in sealed telemetry, retries execute whenever the gate permits without supersession and never run when forbidden. | Unstructured/missing `provider-refusal`, skipped permitted retry, ineligible retry, or raw refusal body leak. | Zero upstream classified SSE stream-start errors encountered naturally. |
| Opt. `#1155`/`#1125` Flex backoff, retry, and escalation *(optional if unexercised)* | Non-blocking exponential Flex deferral backoff (`30->60->120->240->300 s`), at most one live-ingestion SSE `429` retry (`0` on hygiene), opt-in `flex -> default` escalation after 3 consecutive deferrals (`2` windows / `600 s` cooldown), and deferred hygiene excluded from `hygiene_failed`. | Permanent runner halt on short-burst deferrals, hygiene retry `> 0`, escalation exceeding cooldown bounds, or deferred hygiene counted as `hygiene_failed`. | Zero upstream Flex `429` deferrals encountered naturally. |
| Opt. `#1165` in-lease pre-dispatch transport recovery *(optional if unexercised)* | Triggered strictly on clean pre-dispatch transport/provider abort with `0` unknown mechanical operations, verified quiescence, intact Board digest transfer, and within `recovery` bounds (`consecutive_failures: 5`, `failures_per_hour: 30`, `backoff_seconds: 10`). | Recovery attempted after unknown delivery or Emergency Pause, Board digest mismatch, or exceeding recovery bounds. | Zero eligible pre-dispatch transport aborts encountered naturally. |
| Opt. `computer-session/2` disk-pressure oldest-unpinned frame eviction *(optional if unexercised)* | If free disk space minus WAL approaches `finish_bytes`, oldest unpinned frames outside `recent_frame_seconds` are marked `evicted` while active pins and latest view stay intact, issuing `finish-up-request/1` (`disk-pressure`) if eviction exhausts eligible frames. | Evicting an unsettled, recent, or pinned frame, or corrupting SQLite WAL/store integrity. | Local free space never triggered eviction pressure (covered deterministically offline by `.venv/bin/python tools/check.py --scale` / `ENACTIVE_RUN_SCALE=1 .venv/bin/python -m pytest tests/test_continuous_play_scale.py`). |
| Opt. Read-only `/curator/session/<id>` spectator probe & natural `history_*` reads *(optional if unexercised)* | Every probed live `GET /api/view/run/<run>/curator/session/<id>` returns `HTTP 200` matching sealed session artifacts with zero side effects; any natural `history_*` read or `derived_from_history` extraction cites verified lineage provenance. | Non-`200` on an eligible session ID, artifact mismatch, side effect, or ungrounded history citation. | Zero eligible probes or natural `history_*` reads occurred during the campaign. |

Never launch a contingency session solely to chase an optional naturally triggered row.

## Batched post-run checks

All run offline over the single sealed campaign at `$0` marginal cost:

- `#164`: live reflection latency and single-pool broker `spend-reserve-reached` / `reserve-protected` behavior (`tools/host_analysis.py` and `ledger.sqlite3`).
- `#1178`: offline Wake Error Token Density trigger check computed directly from sealed `actors/actor-*/host.jsonl` traces per the owner's [lineage, spend and sleep contracts decision](../decisions/owner-decisions.md#lineage-spend-sleep-contracts-1166-1178).
- `#384`: observational stated-intent audit (`tools/host_analysis.py` and `tools/memory_measure.py`) against `#384`'s reopen criterion.
- `#336`: multi-day `spectator-view/9` responsiveness and human-investigation observation (endpoint timings, `4 MiB` cap check, and whether investigating multi-day recorded runs causes material human navigation friction).
- `#290`: read-only trace audit of key tokens (attended human takeover stays out of `#1170`).
- Passive reopen-trigger checks: `#457`, `#177`/`#465`, and `#666`.

## Offline verification

At `$0`, against clean `main` (`ae32ad213e7ce9fda19512f0b2fa574e119e2583`):

- **Compiled SDL adapter:** `build.json` and the three serialized fixture qualifications (`qual-native`, `qual-pipeline`, `qual-lock`) all passed (`passed: true`); hashes and exact scopes are recorded under [Compiled SDL adapter on `ae32ad21`](#compiled-sdl-adapter-on-ae32ad21).
- **Exact-HEAD `$0` Live-Path Dress Rehearsal:** `ENACTIVE_REQUIRE_BROWSER=1 .venv/bin/python -m pytest tests/test_live_path_dress_rehearsal.py -v` — **`5 passed, 0 skipped` in `23.74 s`** across its five tests: `test_stand_in_streams_recorded_usage_with_numeric_cost` (OpenRouter stand-in numeric cost streaming), `test_transport_target_speaks_the_wire_and_quits_with_eof` (transport target Quit-EOF wire behavior), `test_live_path_dress_rehearsal_end_to_end` (full supervised live stack + real Chromium browser spectator parity + post-viewer-kill ADR 008 frame continuity), `test_macos_seatbelt_curator_dress_rehearsal` (macOS Seatbelt sandboxed curator), and `test_macos_seatbelt_and_compiled_sdl_dress_rehearsal` (macOS Seatbelt + exact-HEAD `ae32ad21` compiled SDL `fixture` and `bridge.dylib`). Hosted CI on PR `#1219` passed all 6 lanes (`browser` jobs `51–54 s`).
- **Pre-admission failure gates and ADR 008 isolation:** `.venv/bin/python -m pytest -q tests/test_campaign_supervision.py` — **`54 passed` in `22.36 s`**, covering `failed_pre_actor` viewer/custodian/curator startup timeouts and crashes at `$0`, pre-admission `paused_terminal` arbitration, broker `hold_until_admitted` release ordering, orphan native-group cleanup, and post-admission ADR 008 viewer crash non-interference.
- **Frozen configuration validation:**
  - Generated a project-local MCP template via `.venv/bin/python -m tools.configure_player_tools --template --output <tmp>/mcp-template.json` and validated the exact frozen `player-host/15` `route.json` with `node tools/player_host/run.mjs validate --config <tmp>/route.json --mcp-config <tmp>/mcp-template.json --model openai/gpt-6.1-terra --effort medium` (`exit 0`).
  - Validated the exact frozen `curator-runner-config/4` JSON via `tools.curator_host.live_runner.read_config` against `.runtime` (SHA-256 `35176a9b48adf7e15fbf82145ba140de4179a6e98ef6dffe4ddba9ce89653f25`, `knowledge_root: ".runtime/knowledge/continuous-play-validation-1170"`, `arm=terra`, `service_tier=flex`, `HygieneSettings(enabled=True, min_windows=3, max_unexamined_steps=25, max_requests=8, wall_seconds=150, max_consecutive_failures=2)`).
  - Validated the exact frozen `lineage-config/1` JSON via `tools.lineage_head.validate_lineage_config` (`lineage_key=e4e994403a60315a6dacc35120068650`) and `campaign-run/17` labels, context, and bounds via `tools.campaign_package.{labels,_bounds}` and `harness.trace.projection.valid_context`.
- **Bounded live CDDA smoke (`$0.6216617` broker-tracked, `auth-smoke-pre-1170` revoked):** Verified real live launch, pre-admission handshake, read-only browser spectator across all four tabs, live curator ingestion (`v1`–`v5`, `default` tier / `12/18` cadence / hygiene disabled; `0` Sleep holds), Quit-EOF `orderly_stop`, `prepare_resume` eligibility, and broker/receipt reported-subtotal reconciliation (`$0.30405450` vs `"0.3040545"`, with `unreported_attempts: 1` from the finish-up-interrupted reflection), with `.runtime/user/save/` restored empty.
- **Document, host-neutrality, attempts-ledger, and fast checks:** `.venv/bin/python -m tools.documents`, `.venv/bin/python -m pytest -q tests/test_documents.py tests/test_coding_agent_attempts.py tests/test_host_neutrality.py`, and `.venv/bin/python tools/check.py --fast` passed after regenerating `docs/acceptance/index.md`.
- **Deferred to launch time:** verifying the external OpenRouter API key cap and running full `tools.campaign_package` preflight and manifest hashing on the Session 1 package directory after this freeze PR merges, `launch_sha` is known, and the owner grants fresh finite `C-SPEND` approval for Stage 2.
