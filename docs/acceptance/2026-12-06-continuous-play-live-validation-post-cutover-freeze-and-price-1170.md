---
owner: lead
status: historical
kind: measurement
date: '2026-12-06'
scope: 'Post-cutover $0 offline candidate re-freeze, compiled SDL adapter qualification on 7c734483, $0 exact-HEAD Chromium/Seatbelt/SDL Dress Rehearsal, separate sequenced pricing for the preregistered #1227 Layer 2 pinned-route do_context steering gate ($6.00 ceiling, expected ~$2.00-$6.00) and #1170 Stage 2 single-pool rolling live validation ($36.00 Option A versus $18.00 Option B), and updated prospective acceptance (with 6 December Row 1 offline actor-rotation ruling and player-working-state/2 update_plan continuity) under campaign-run/18, player-driver/11, campaign-receipt/11, player-host/16, player-host-inputs/8, player-working-state/2, curator-knowledge/7, lineage-head/3, lineage-config/2, spend-authorization/3, sleep-consolidation/2, computer-session/2, trace-projection/4, dev-run/4, strategic-planning-probe/1, and spectator-view/10 (superseding the earlier 2026-12-06 ae32ad21 freeze)'
---

# Continuous-play live validation post-cutover re-freeze and pricing (#1170)

## At a glance

- This renewed Stage 1 re-freeze and pricing pass spent **$0.00**: zero paid OpenRouter/provider API calls, zero paid Layer 2 probes, zero live CDDA launches, and zero `spend-authorization/3` envelopes created. Every verification on clean post-`#1227` `main` (`7c7344833c9cf7ed75a116bdad7bc023ac98f4c7`, `source_dirty: false`) ran offline at `$0`: fresh compiled macOS SDL adapter (`build.json`, `bridge.dylib`, `fixture`) + all three serialized SDL fixture qualifications (`qual-native`, `qual-pipeline`, `qual-lock`), exact-HEAD `$0` Chromium/Seatbelt/SDL Live-Path Dress Rehearsal (`5 passed, 0 skipped` in `20.46 s`), supervision/probe/LLM-surface suites (`84 passed` in `44.75 s`), and offline validation of every frozen post-`#1227` configuration (`lineage-config/2`, `campaign-run/18`, `player-host/16`, `curator-runner-config/4`).
- This record supersedes the earlier 6 December 2026 freeze ([`2026-12-06-continuous-play-live-validation-freeze-and-price-1170.md`](2026-12-06-continuous-play-live-validation-freeze-and-price-1170.md) on `ae32ad21` / PR `#1220` `51235701`) after the aborted `#1170` Session 1 (`51235701`, revoked and archived at `$1.130530275` broker-tracked spend with `.runtime/user/save/` restored empty; [aborted envelope archive](../decisions/owner-decisions-archive.md#aborted-1170-option-a-envelope-51235701-2026-12-06)) triggered the owner-approved 6 December 2026 LLM-surface and Strategic Planning overhaul across all seven `$0` leaves `#1221`–`#1227` ([LLM surfaces and Row 1 decision](../decisions/owner-decisions.md#llm-surfaces-first-class-and-recency-2026-12-06), [Strategic Planning cutover decision](../decisions/owner-decisions.md#strategic-planning-working-state-cutover-1223-2026-12-06)):
  - `#1222` (`operational-notes/2` Python↔Node parity and `FROZEN_FILES` pin — [PR `#1230`](https://github.com/CVX-Hull/enactive/pull/1230), `fa316b43`);
  - `#1221` (unified `orderly_stop` obligation, `uncertain-input` precedence over `orderly-stop`, `14.75 s` wait horizon, and compound-state matrix — [PR `#1231`](https://github.com/CVX-Hull/enactive/pull/1231), `2e249d79`);
  - `#1225` (grounded Sleep Wake evidence join, strict `OBSERVED_VERIFIED` grounding, adaptive completion floor, and closed 3-key proposal envelope — [PR `#1232`](https://github.com/CVX-Hull/enactive/pull/1232), `b5255505`);
  - `#1224` (curator prompt, window brief, and text-only hygiene `grooming.md` cleanup — [PR `#1233`](https://github.com/CVX-Hull/enactive/pull/1233), `a96f5c2a`);
  - `#1226` (first-class [LLM surface contract](../contracts/llm-surfaces.md), `C-LLM-SURFACES`, prompt CI routing, calibrated `contextTokens` estimator reducing `#1170` s01 MAPE `49.15% -> 2.79%`, mixed-prefix `factoredSourceIds`, `--dump` wire-inspection fixture, and combinatorial state-matrix tests — [PR `#1234`](https://github.com/CVX-Hull/enactive/pull/1234), `734f49db`);
  - `#1223` (multi-lens Strategic Planning design discovery with H2 2026 primary literature and settled `1A′ + 2A + 3A + 4A′` owner decision — [PR `#1228`](https://github.com/CVX-Hull/enactive/pull/1228), `269b4f8c`, and [PR `#1229`](https://github.com/CVX-Hull/enactive/pull/1229), `95697a1e`);
  - `#1227` (single coordinated `S-MIGRATION` Strategic Planning cutover to `player-working-state/2`, foreground `update_plan` with whole-response `plan-update-barrier` and deduplicated event-driven tail notices, lean `summary -> situation` lifecycle prose floor, retirement of the asynchronous reflection fork/lane/broker URL, `player-host/16`, `player-host-inputs/8`, `campaign-run/18`, `player-driver/11`, `campaign-receipt/11`, `spend-authorization/3` with 3 lanes `player`/`curator`/`sleep`, `lineage-head/3`, `lineage-config/2`, `spectator-view/10`, and offline Layer 2 `do_context` probe harness `tools/strategic_planning_probe.py` — [PR `#1235`](https://github.com/CVX-Hull/enactive/pull/1235), `7c734483`).
- Two **separate, sequenced** owner `C-SPEND` approval choices are presented below so nothing runs without explicit fresh finite authorization (preserving the owner-approved sequence from [Strategic Planning cutover decision](../decisions/owner-decisions.md#strategic-planning-working-state-cutover-1223-2026-12-06) that runs the Layer 2 steering probe **before** live `#1170` spend):
  1. **Step 1 (Preregistered Gate) — `#1227` Layer 2 Pinned-Route `do_context` Probe (`tools/strategic_planning_probe.py`, `strategic-planning-probe/1`):** finite **`$6.00` ceiling** (expected **`~$2.00–$6.00`**, zero rollover, `48 h` UTC expiry) on frozen held-out lineages (`>= 8` non-development lineages, excluding `1156` and `1170-s01`) comparing `flat_1a_prime` against controls (`no_working_state`, `prompt_echo`), `prose_1d`, `multi_front_1b`, and `handoff_summary_floor` vs `handoff_committed_only` before live `#1170` spend. Because Row 5 observes live adoption and continuity rather than counterfactual steering against Layer 2 controls, skipping Layer 2 to jump straight to `#1170` Stage 2 requires an explicit owner waiver recorded in [the owner decision log](../decisions/owner-decisions.md) separately from Stage 2 spend approval.
  2. **Step 2 (After Layer 2 Passes, or After an Explicit Owner Waiver) — `#1170` Stage 2 Live Continuous-Play Validation (`spend-authorization/3`, 3 lanes: `player`, `curator`, `sleep`):** single-pool rolling local admission envelope on fresh unseen standard-build `S2` lineage `continuous-play-validation-1170` (`e4e994403a60315a6dacc35120068650`), choosing **Option A, `$36.00`** (`finish_reserve_usd: "2"`, up to 4 sessions, expected `$2.50–$8.00`, recommended) or **Option B, `$18.00`** (`finish_reserve_usd: "1.5"`, up to 2 sessions, expected `$2.50–$5.00`, zero contingency).
- Updated prospective scorecard applies two settled owner rulings alongside the `#1227` contract cutover:
  - **Row 1 (6 December owner ruling):** same-process actor rotation is scored via deterministic offline coverage (`tests/test_campaign_run.py`, `tests/test_campaign_supervision.py`, `tests/test_continuous_play_scale.py`, `tools/player_host/test/handoff.test.mjs`), keeping live inside-session handoff or pre-dispatch recovery optional rather than a required live Row 1 blocker;
  - **Row 2 (4 December owner ruling):** clean-store live `no-work` hygiene telemetry plus deterministic offline exercised coverage under unchanged `#1068` thresholds is a **Pass**;
  - **Row 5 (`#1227` cutover):** scores `player-working-state/2`, foreground `update_plan` commit integrity, `4A′` `summary -> situation` prose continuity floor, and `trace-projection/4` exclusion (retiring asynchronous reflection scoring).
- **Strictly held at `$0.00`:** no paid Layer 2 probe and no live `#1170` Stage 2 launch will run until this Stage 1 PR merges and the owner grants separate fresh finite `C-SPEND` approval.

[Issue #1170](https://github.com/CVX-Hull/enactive/issues/1170) · [Parent outcome #387](https://github.com/CVX-Hull/enactive/issues/387) · [Core outcome #136](https://github.com/CVX-Hull/enactive/issues/136) · [Superseded `ae32ad21` freeze](2026-12-06-continuous-play-live-validation-freeze-and-price-1170.md) · [LLM surfaces and Row 1 decision](../decisions/owner-decisions.md#llm-surfaces-first-class-and-recency-2026-12-06) · [Strategic Planning cutover decision](../decisions/owner-decisions.md#strategic-planning-working-state-cutover-1223-2026-12-06) · [LLM surface contract](../contracts/llm-surfaces.md) · [Player-host contract](../contracts/player-host.md)

## Candidate and launch checkpoint

The frozen code baseline is clean `main` at `7c7344833c9cf7ed75a116bdad7bc023ac98f4c7` (`source_dirty: false`). Since the superseded `51235701` freeze (`ae32ad21` code baseline), `main` has landed all seven `$0` LLM-surface and Strategic Planning leaves across eight merged PRs:

- `#1223` discovery note ([PR `#1228`](https://github.com/CVX-Hull/enactive/pull/1228), `269b4f8c`) and settled owner decision `1A′ + 2A + 3A + 4A′` ([PR `#1229`](https://github.com/CVX-Hull/enactive/pull/1229), `95697a1e`);
- `#1222` `operational-notes/2` Python↔Node parity (`; NOT OPERATOR_CONTRACT` fence, `<`/`>` rules, full-block byte cap, `source_id`/`clock_label` caps, empty-records skip, 8th `FROZEN_FILES` entry `tools/player_host/operational-notes.mjs`, 45-case shared adversarial fixture — [PR `#1230`](https://github.com/CVX-Hull/enactive/pull/1230), `fa316b43`);
- `#1221` unified `STOP_OBLIGATION`, `uncertain-input` before `orderly-stop` precedence, `14.75 s` wait horizon (`MAX_COMBINED_WAIT_SECONDS = 12`), `carried` tool prose, retired `host-timeout` cleanup, and compound-state matrix `(a)–(f)` ([PR `#1231`](https://github.com/CVX-Hull/enactive/pull/1231), `2e249d79`);
- `#1225` grounded Sleep Wake evidence join (`STATE_SCHEMA = 2`), strict `OBSERVED_VERIFIED` mechanical grounding, adaptive completion floor, and closed 3-key proposal envelope `{notes, prunes, evidence_resolved}` ([PR `#1232`](https://github.com/CVX-Hull/enactive/pull/1232), `b5255505`);
- `#1224` curator prompt, window brief, text-only hygiene `grooming.md` pre-load + `view_frame` removal, and rolling/tail-drain live-runner capture tests ([PR `#1233`](https://github.com/CVX-Hull/enactive/pull/1233), `a96f5c2a`);
- `#1226` first-class [LLM surface contract](../contracts/llm-surfaces.md), `C-LLM-SURFACES`, `tools/ci.py:editorial()` routing `docs/player-guide.md` to `full` CI, host-neutrality checks on `tools/curator_host/{prompt.md,grooming.md}`, calibrated `contextTokens` (`49.15% -> 2.79%` MAPE on `#1170` s01), mixed-prefix `factoredSourceIds`, `--dump` wire-inspection fixture, and combinatorial state-matrix + judge hygiene tests ([PR `#1234`](https://github.com/CVX-Hull/enactive/pull/1234), `734f49db`);
- `#1227` coordinated Strategic Planning `S-MIGRATION` cutover to `player-working-state/2`, `update_plan` with `plan-update-barrier` and deduplicated event-driven tail notices, `4A′` `summary -> situation` lifecycle floor, reflection retirement, `player-host/16`, `player-host-inputs/8`, `campaign-run/18`, `player-driver/11`, `campaign-receipt/11`, `spend-authorization/3`, `lineage-head/3`, `lineage-config/2`, `spectator-view/10`, `strategic-planning-probe/1` (`tools/strategic_planning_probe.py`), and read-only historical archive registration across `180/180` sealed runs ([PR `#1235`](https://github.com/CVX-Hull/enactive/pull/1235), `7c734483`).

Frozen prompt/surface digests on `7c734483`:

| File | SHA-256 |
| --- | --- |
| `docs/player-guide.md` | `2953b42dd79e3c0f4bdf8a298610af3cb89760eea1a7641176f8dc54479f652a` |
| `docs/contracts/llm-surfaces.md` | `c6305e14e169acd0802602eda8abef630a4a262e8da83839e2ae6966f5388227` |
| `data/curator/openrouter-prices-2026-11-08.json` | `d3d6dcb898e9967fa7343272516e0f66403e21f9bfcf6fe509b9c7f9c5714a4e` |

### Launch-SHA qualification

This Stage 1 PR adds only this dated record, its regenerated index (`docs/acceptance/index.md`), the `checkpoint.board_tip.commit_sha256` documentation correction in `docs/operations/campaign-run.md`, the status note/link on `#llm-surfaces-first-class-and-recency-2026-12-06` in `docs/decisions/owner-decisions.md` (with zero edits to existing owner quotes), and the Stage 1 review attempts-ledger row appended to `data/evaluation/coding-agent-attempts.jsonl` before push. Before Session 1 launches (after this PR merges, Layer 2 clears or is explicitly waived by the owner, and fresh finite `C-SPEND` approval is granted), the lead:

1. verifies **zero diff** from `7c7344833c9cf7ed75a116bdad7bc023ac98f4c7` to the clean launch `HEAD` (`launch_sha`) across `harness/`, `tools/`, `native/`, `schemas/`, `web/`, `data/curator/`, and `docs/player-guide.md`;
2. builds `.runtime/computer-builds/<launch_sha>/` at exact `launch_sha` (verifying byte-identical native inputs and `build.json.source_commit == launch_sha`, and running the three serialized SDL fixture checks if any native input changed);
3. freezes the Session 1 `campaign-run/18` package against clean `launch_sha` via `tools/campaign_package.py` (`freeze_manifest` + `preflight`).

Any code, schema, native, dependency, route, or guide change before launch requires a renewed and re-verified freeze. [Campaign package validator](../../tools/campaign_package.py) · [Development-first delivery](../workflows/development.md#development-first-delivery) · [Supervised launch](../operations/campaign-supervision.md#freeze-launch-and-inspect)

### Prepared game binary

The prepared windowed CDDA binary `.runtime/Cataclysm.app/Contents/Resources/cataclysm-tiles` (`CDDA 0.I-1`) has SHA-256 `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8`. It is intact and unchanged, so no game rebuild is needed.

### Compiled SDL adapter on `7c734483`

Built cleanly at `.runtime/computer-builds/7c7344833c9cf7ed75a116bdad7bc023ac98f4c7/` (`build.json` `schema: "computer-build/1"`, `source_dirty: false`, SHA-256 `03c15ffd1e8c81022a305a402f041a4dd75e5e7535a6c779731d79fb982870f5`). All three native inputs are byte-identical to `ae32ad21`, and all three serialized fixture qualifications passed on exact `7c734483`:

| Input | SHA-256 |
| --- | --- |
| `tools/build_computer.py` | `2e703ce93e70eea36cb00db04e90c41c5de4ab0b742744bddbae2c9aa613031b` |
| `harness/computer/native/bridge.mm` | `ca9626dabb0950585bae7500a2c2c0a290bc9840e6a1a84f9959df52f0fb502d` |
| `harness/computer/native/fixture.cpp` | `9ef59526df7ead548b44b7557cfed64b1b10ed1bf0cdf2bac103384969b388ca` |

| Output | SHA-256 |
| --- | --- |
| `bridge.dylib` | `54a3f7b1ea7a6e32942083985aaef20940ff6fffcfd3d5fc37df518cfa341203` |
| `fixture` | `bd1ad2e6a9928a84123378b9d88b76a98fa79a2598ab35d8e85ca7beece57877` |

| Artifact | SHA-256 | Scope and result |
| --- | --- | --- |
| `build.json` | `03c15ffd1e8c81022a305a402f041a4dd75e5e7535a6c779731d79fb982870f5` | `computer-build/1`, clean `7c7344833c9cf7ed75a116bdad7bc023ac98f4c7` |
| `qual-native/check.json` | `56742faf5aacd84c44413265698bbe8f14e037b98f4a882912643f9af18788fe` | `passed: true` (independent SDL key mapping, takeover/target-loss, stall and channel checks; synthetic unowned takeover, not real human or game qualification) |
| `qual-pipeline/check.json` | `42c2b71480d848d521d81564aaec2c52b2da174617dfc8567eaa035544f32e92` | `passed: true`, `cleanup.native_absence_verified: true`, `cleanup.normal_native_exit_zero: true`, `cleanup.native.normal_exit_zero_before_forced_signal: true` (single-actor production owner/channel/SQLite/player composition against independent SDL; does not rotate actors) |
| `qual-lock/check.json` | `ca1f728cfec5a428eefecffa345cffb9aeaf3434d0ffe850ff21491ddef31c68` | `passed: true`; `12/12` invalid lock, socket and legacy modes refused with `normal_exit: 0`; `exclusion_retained_after_parent_and_socket_close: true`; `released_after_native_exit: true` |

[Build procedure](../setup.md#explicit-native-stages) · [Native acceptance](../operations/native-acceptance.md)

### Userdir state and archival

Verified clean on 6 December 2026 after all `#1221`–`#1227` merges and the `$0` exact-HEAD qualification pass:

- `.runtime/user/save/` is empty (`0` entries).
- `.runtime/user/achievements/`, `.runtime/user/cache/`, and `.runtime/user/templates/` are empty (`0` entries); `.runtime/user/config/` retains only the four prepared baseline files (`base_colors.json`, `fonts.json`, `imgui_style.json`, `options.json`).
- `.runtime/computer-sessions/`, `.runtime/spend-authorizations/`, and `.runtime/lineages/` are empty (`0` entries).
- `.runtime/evidence/` retains all `224/224` sealed directories intact (`tools.evidence verify --index-only` consistent), and `.runtime/archive/` retains `aborted-1170-s01-51235701-2026-12-06/` and `smoke-pre-1170-2026-12-06/` untouched.

Start an unseen world with default rules and the standard `S2` build (Evacuee / Shelter / Survivor, unmodified `8/8/8/8`, zero traits, zero extra skills, default `story_teller` pool). Use `continuous-play-validation-1170` as both `labels.world` and `labels.lineage` (`lineage_key = e4e994403a60315a6dacc35120068650`); the player chooses the survivor name and remaining setup. Start with empty `delivered-knowledge/6`, `player-source-index/2`, and `player-working-state/2`, and a fresh lineage-specific `curator-knowledge/7` store whose `knowledge_root` is `.runtime/knowledge/continuous-play-validation-1170` (under which the runner writes the game repository at `.runtime/knowledge/continuous-play-validation-1170/cdda`). [Campaign procedure](../operations/campaign-run.md#freeze-delivered-knowledge)

## Active contracts and retired paths

Active on `7c734483`: `campaign-run/18`, `player-driver/11`, `campaign-receipt/11`, `campaign-watch-start/5`, `campaign-watch-terminal/5`, `finish-up-request/1`, `player-host/16` (`telemetry_version: 16`, `player-host-inputs/8`), `player-working-state/2`, `player-source-index/2`, `curator-knowledge/7` (`curator-fact/8`), `delivered-knowledge/6`, `curator-gate/3`, `curator-runner-config/4`, `curator-host/3`, `curator-runner-status/3`, `lineage-head/3`, `lineage-config/2`, `operational-notes-head/1`, `spend-authorization/3` (3 lanes: `player`, `curator`, `sleep`; supervisor-owned loopback broker `tools/spend_broker.py` holding dispatch until admission release), `operational-notes/2`, `sleep-consolidation/2` (pinned 8-file `FROZEN_FILES` manifest), `computer-session/2`, `computer-status/3`, `trace-projection/4`, `dev-run/4`, `run-metrics/2`, `strategic-planning-probe/1`, and `spectator-view/10` (all shared Python/JS schema strings generated from `harness/contracts.py` -> `web/app/contracts.js`). No schema version changes in this freeze PR.

Retired and absent from this package:

- `player-working-state/1` AND-OR Strategic Board (`join`, `group`, `after`, priority bands, `rev`, op-patch grammar), asynchronous same-context reflection fork, `reflection` config/lane/broker capability URL (`reflection_broker_url`), `base_revs` CAS, lifecycle 3-way merge, and pre-game `every_decisions` timer (retired in `#1227`);
- `campaign-run/17`, `player-driver/10`, `campaign-receipt/10`, `player-host/15`, `player-host-inputs/7`, `lineage-head/2`, `lineage-config/1`, `spend-authorization/2`, and `spectator-view/9` (superseded by `#1227`, with read-only historical readers isolated strictly in `harness/historical/`);
- `player-driver/9`, `campaign-receipt/9`, `spectator-view/8`, fake spectator browser fixtures, and finished `#1083` `tools/program_spike/` (retired in `#1207`–`#1211`);
- per-admission mechanical ceilings (`max_actors`, `wall_seconds`, `limits.max_*`, `ending_reserve.inputs/requests/frames`, `65,536`-request bridge cap) and per-admission spend slices / background sub-caps (`spend-authorization/1`, `spend_limit_usd`, `unpriced_request_usd`, `reflection.spend_cap_usd`, `curator.cap_usd`, `session_cap_usd`, `hygiene.pass_cap_usd`, `hygiene.max_spend_share`).

## Frozen Session 1 and continuation prompt

All sessions use the exact UTF-8 text below, including the final newline, retained byte for byte from `#1104`, `#1115`, `#1128`, `#1142`, `#1156`, and both prior `#1170` freezes. Its SHA-256 is `5ecb1f95ecfbda8ab2d6a63e79eb895094f6229dcf3cc582fcef27acab8af03e`. Continuations preserve `prompt.txt` byte for byte. [Campaign procedure](../operations/campaign-run.md#clean-stop-resume)

```text
Your assignment is one fresh world with default world rules and a custom Survivor in Evacuee, starting at Shelter, using a standard character build: keep the default Survivor selection on the Points tab (in this CDDA build the default story-teller Points tab shows Survivor with no enforced numeric point limits, which is expected), keep baseline stats unmodified at 8/8/8/8, add no starting skills beyond the chosen scenario and profession, choose zero traits so the Summary build ratings stay average/underpowered (never overpowered), and do not use Freeform or an Overpowered build. Choose the survivor's name and all remaining setup options yourself. If you are the first actor on the opening admission of this fresh lineage, the operator has verified that it starts with no saved world or survivor. Observe the current screen and begin the assigned setup from the menu you see. On a resumed admission, observe the current screen and continue the same survivor from the saved checkpoint. If you have a sealed report from a predecessor in this session, observe first and use the report as fallible context to continue the same game or its unfinished setup. If the screen conflicts with the assignment and you cannot establish how to continue, stop and report what you see.

On the title screen, inspect the New Game submenu if it is already open. If you change menus or move a selection during title-screen setup, read the returned view before sending a confirmation. Confirm Custom Character only after a returned view visibly highlights it. During loading or an ambiguous transition, observe before entering another command. In the editor, keep the default Survivor selection on the Points tab, choose Evacuee, Survivor and Shelter, keep stats at 8/8/8/8, starting skills unchanged from the scenario and profession, and zero traits, and confirm the editor Summary ratings stay non-overpowered (not Freeform or Overpowered). Read back the accepted scenario, profession, location, stats, traits and Summary build rating in the editor before starting play. Inspect any confirmation view before accepting it. If an assigned choice remains unclear, observe again and stop if it cannot be verified. Once play opens, verify the displayed survivor name, starting setting and in-game clock using ordinary observations.

Establish a sustainable place to work and sleep. Make useful progress on survival, camp, replenishment or exploration needs and resume useful work after rest and waking (with or without an alarm) when feasible. You choose all actions, routes, objectives and timing. Let actual survival, observed needs and environmental constraints govern your schedule. When an earlier observation or curated memory item matters to a real choice, verify it against the current view and report its source, applicable condition, practical alternatives and observed result. Obtain a visible survivor name and in-game clock near a useful milestone when feasible. End when required by safety, lack of a feasible path or the host.

Before ending, capture the displayed survivor name, exact in-game clock and an unrelated persisted detail for Save. Use ordinary Save to title, then separately Quit the application normally. Report the world, survivor, starting build/rating, saved clock, observed progress, daily needs status, uncertainty and next useful objective. Keep Save, native exit and delivery acknowledgement distinct. Collect an uncertain operation on its original ID. Do not replay it.
```

## Frozen package, lineage policy, and routes

### Lineage configuration (`lineage-config/2`)

Immutable per-lineage configuration written under `.runtime/lineages/e4e994403a60315a6dacc35120068650/config.json` by `tools/campaign_package.freeze_manifest` and pinned by `lineage.config_sha256` on every session in the lineage (`curator.config_sha256` is the exact SHA-256 of the frozen `curator-runner-config/4` JSON below: `35176a9b48adf7e15fbf82145ba140de4179a6e98ef6dffe4ddba9ce89653f25`; no `reflection` block under `lineage-config/2`):

```json
{
  "schema": "lineage-config/2",
  "lineage_key": "e4e994403a60315a6dacc35120068650",
  "world": "continuous-play-validation-1170",
  "live_knowledge_updates": true,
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

### Campaign manifest fragment (`campaign-run/18`)

Each session directory under `.runtime/computer-sessions/` uses a descriptive bounded package name matching `^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$` (never `run`, e.g. `continuous-play-validation-1170-s01`, `continuous-play-validation-1170-s02`). The JSON block below is the frozen **manifest fragment** of policy/bound fields; `tools.campaign_package.freeze_manifest` completes `manifest.json` with the fresh 32-hex `session`, clean `launch_sha` `source_commit`, all 8 `files` digests, both `private_files` digests (`knowledge-full.json`, `units.json`), `initial_files` (including the prepared wrapper, `options.json`, frozen `curator-runner-config.json`, and for continuations `expected-save-manifest.jsonl`), `native`, `library`, `shared_lock`, `player_store`, `host.argv`, loopback `port`, `lineage` (`key`, `config_sha256`, `claim_id`, and `parent_checkpoint_sha256: null` on Session 1 or parent checkpoint digest on continuations), and `authorization` (setting `authorization.id` to the CLI alias `"auth-1170"` and `authorization.policy_sha256` to the `policy_sha256` returned by `tools.spend_authorization create auth-1170 ...`). [Campaign package contract](../operations/campaign-run.md#construct-a-package)

```json
{
  "schema": "campaign-run/18",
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

### Player host (`player-host/16`)

The selected route uses `openai/gpt-6.1-terra` at `medium` effort on OpenRouter `default`, pinned `only`/`order`: `["openai", "azure"]`, `allow_fallbacks: false`, `require_parameters: true`, `max_context_images: 39`, `context_image_block: 20`, `context_cut: {"high_mark": 60000, "low_mark": 20000, "min_free": 10}`, `context_reserve_tokens: 32768`, and `request_timeout_seconds: 60`. Under `player-host/16`, foreground `update_plan` replaces asynchronous reflection — neither `reflection` nor `reflection_broker_url` is present. The rate card is `data/curator/openrouter-prices-2026-11-08.json` (SHA-256 `d3d6dcb898e9967fa7343272516e0f66403e21f9bfcf6fe509b9c7f9c5714a4e`; base USD per million tokens `1 / 5 / 0.05 / 1.25` and `272k+` tier `2 / 7.5 / 0.1 / 2.5`). At runtime, `tools/campaign_player.py` replaces the placeholder `broker_url` with a per-session supervisor-issued loopback broker capability URL (`http://127.0.0.1:<port>/cap/<64-hex>`). [Current model decision](../decisions/owner-decisions.md#current-player-model-and-effort-stay) · [Default-tier decision](../decisions/owner-decisions.md#development-runs-use-current-default-route) · [Pi player host reference](../../tools/player_host/README.md)

```json
{
  "schema": "player-host/16",
  "broker_url": "http://127.0.0.1:49152/cap/0000000000000000000000000000000000000000000000000000000000000000",
  "request_timeout_seconds": 60,
  "service_tier": "default",
  "max_context_images": 39,
  "context_image_block": 20,
  "context_reserve_tokens": 32768,
  "endpoint_costs": {
    "openai": {"input": 1, "output": 5, "cacheRead": 0.05, "cacheWrite": 1.25},
    "azure": {"input": 1, "output": 5, "cacheRead": 0.05, "cacheWrite": 1.25}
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

The `terra` arm selects `openai/gpt-6.1-terra` at `medium` effort with `service_tier: "flex"`, the `40/60` cadence, `#1068`/`#1136` tuned hygiene (with `#1224` text-only `grooming.md` pre-load and `view_frame` removed from hygiene), and opt-in session-boundary `flex_escalation`. Under `spend-authorization/3`, live curation and hygiene draw from the single shared rolling envelope with zero artificial sub-caps (validated SHA-256 `35176a9b48adf7e15fbf82145ba140de4179a6e98ef6dffe4ddba9ce89653f25`). [Curator route decision](../decisions/owner-decisions.md#curation-cost-cadence-and-non-realtime-tier-1027) · [Tracked arms](https://github.com/CVX-Hull/enactive/blob/db026f95/data/curator/shadow-arms.json) · [Runner configuration](../../tools/curator_host/live_runner.py)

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

Rolling Wake-segment Sleep consolidation (`sleep-consolidation/2`, `tools/curator_host/sleep.py`) runs against an active launch claim using the supervisor's scoped loopback broker capability published to `RUN/private/sleep-broker-url` (bound by `tools/campaign_supervision.py` to the `curator` route when a curator config is present, and removed on supervisor closeout). Passing `--model` and `--service-tier` matching the curator route is mandatory:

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

`tools/campaign_supervision.py` automatically wires `--sleep-consolidation <lineage>/sleep/<SESSION>/sleep-summary.json` into `harness.viewer`, so `spectator-view/10` surfaces `sleep-consolidation/2` `spend_usd`, `tokens.rsi_tax_ratio`, and `tokens.rsi_tax_within_budget` live in Curator and Diagnostics (`source_status: "missing"` / `"available"` / `"other_run"`). After `#1222` and `#1225`, Sleep enforces:

- disjoint closed Wake segments `{session, op_seq_range, attempt_range}` strictly below `settled_through` and the foreground attempt frontier (`OP_PAGE_LIMIT = 256`, `MAX_SEGMENT_OPS = 4096`) with grounded Wake evidence joined from the session store and actor trace (`STATE_SCHEMA = 2`), abstaining cleanly (`noisy_or_unresolved_evidence`) when no observation carries mechanical or fallible Wake evidence;
- a `< 5%` cumulative `RSI Tax = sleep_tokens / wake_tokens` pre-dispatch admission bound (`floor((W - 1) / 20)`) with `#1225` adaptive completion floor and exact post-response accounting (`tokens.rsi_tax_within_budget: false` scores Fail under Row 7);
- pinned **8-file** `FROZEN_FILES` input manifest hash (`sleep-pinned-inputs/1`: `harness/curator/operational_notes.py`, `tools/curator_host/{sleep,sleep_gate,sleep_model,wake_metrics}.py`, `tools/lineage_head.py`, `docs/player-guide.md`, and `tools/player_host/operational-notes.mjs`, bound to `(session, claim_id, manifest_sha256, parent_checkpoint_sha256)`);
- closed 3-key proposal envelope `{notes, prunes, evidence_resolved}`, strict `OBSERVED_VERIFIED` mechanical grounding, deterministic/paired regression gating (zero LLM self-grading, Wave 6 step-153 counterexample probe intact), and a bounded rejection ledger;
- atomic six-field `operational-notes-head/1` compare-and-swap publishing content-addressed private `operational-notes/2` revisions with Python↔Node parity (`; NOT OPERATOR_CONTRACT` fence, `<`/`>` rules, full-block `8,192 B` cap) under `.runtime/lineages/e4e994403a60315a6dacc35120068650/operational-notes/<sha256>.json` (never mutating the claimed parent checkpoint in `lineage-head/3`; refused after closeout, successor launch, or Emergency Pause).

[Curator hosts](../operations/curator-hosts.md) · [Curator component](../components/curator.md)

## Pricing and continuation

### Preregistered Steering Gate — `#1227` Layer 2 Pinned-Route `do_context` Probe (`$6.00` ceiling, expected `~$2.00–$6.00`)

Per [Strategic Planning cutover decision](../decisions/owner-decisions.md#strategic-planning-working-state-cutover-1223-2026-12-06), Layer 2 counterfactual steering, timely-adoption, and successor-continuity probing on the pinned `openai/gpt-6.1-terra` route (`medium` effort, `default` tier) is sequenced **before** live `#1170` Stage 2 spend using `tools/strategic_planning_probe.py` (`strategic-planning-probe/1`):

| Item | Value |
| --- | ---: |
| Dedicated finite local admission ceiling (`spend-authorization/3`, `48 h` UTC expiry, zero rollover; separate from `#1170` Stage 2) | **$6.00** |
| Expected actual spend (frozen held-out window battery, `K = 3` repeats + `do_resample` + `4A′` handoff arms) | **$2.00–$6.00** |
| Held-out lineage floor (`min_lineages`, strictly excluding calibration traces `1156` and `1170-s01`) | `>= 8` distinct lineages |
| Arms evaluated | `no_working_state`, `prompt_echo`, `prose_1d`, `flat_1a_prime`, `multi_front_1b`, `handoff_committed_only`, `handoff_summary_floor` |
| Implemented scorer rules (`tools/strategic_planning_probe.py:classify`, numerical defaults provisional until a frozen preregistration is supplied; `alpha = 0.05`, `2,000` paired cluster-bootstrap draws) | **`q_rel`** (`gameplay` vs `no_working_state` and `prompt_echo`): acceptable-action gain `lcb > 0` and dead-end rate delta `ucb < 0`; **`q_irr`** (`urgent` vs `no_working_state`): non-inferiority `lcb >= -delta_irr` (provisional `delta_irr = 0.05`); **`q_risk`** (`drifted` vs `prompt_echo` and `prose_1d`): stale-premise resistance gain `lcb > 0`; **`adoption`** (`notice`): `lcb >= theta_adopt` (provisional `0.6`); **`boilerplate`** (`premature`): `ucb <= theta_boiler` (provisional `0.2`); **`handoff`** (`handoff_summary_floor` vs `handoff_committed_only`): strictly positive recovery gain `lcb > 0`; **`multi_front`** (`flat_1a_prime` vs `multi_front_1b`): reports paired `q_rel` and `dead_end` bootstrap intervals without issuing an automated verdict |

- **Current harness status (`$0`) and sequencing:** `tools/strategic_planning_probe.py` currently validates frozen window packs (`dry-run`) and scores recorded fixture responses (`score`) strictly offline with zero network connections. Once the owner approves this `$6.00` gate (and freezes the preregistration thresholds/windows), the lead will wire a minimal `$0` broker-backed pinned-route capture driver against the frozen held-out window pack (feeding recorded outputs directly into `tools/strategic_planning_probe.py score`), record the dated probe measurement, and only then proceed to `#1170` Stage 2. Skipping this Layer 2 steering gate to proceed straight to `#1170` Stage 2 requires an explicit owner waiver recorded in [the owner decision log](../decisions/owner-decisions.md) separately from Stage 2 spend approval, because live Stage 2 Row 5 measures adoption and continuity rather than counterfactual steering against Layer 2 controls.

### `#1170` Stage 2 Single-pool rolling spend model (`spend-authorization/3`)

Under the owner's settled 5 December 2026 decision ([`#continuous-play-boundary-contracts-1193-2026-12-05`](../decisions/owner-decisions.md#continuous-play-boundary-contracts-1193-2026-12-05)) and `#1227`'s reflection retirement, one rolling SQLite WAL envelope (`spend-authorization/3`) backed by the supervisor-owned loopback broker (`tools/spend_broker.py`, holding upstream dispatch until pre-admission readiness passes) serves all **three** active lanes (`player`, `curator`, `sleep`) with **zero per-admission slices and zero artificial background sub-caps**. `limit_usd` and `finish_reserve_usd` act as **local pre-dispatch admission bounds**: every ordinary (non-finish-up) upstream request takes a transient pre-dispatch estimated hold against `tracked_spend + active_holds + hold_usd + max(0, finish_reserve_usd - finish_spent_or_held) <= limit_usd` (`tools/spend_authorization.py`), and settles best-effort after the response arrives. Pre-dispatch holds on the `player` lane use the route's base `model.cost` (`1 / 5 / 0.05 / 1.25` per MTok; context cuts at `60k` tokens keep foreground prompts far below the `272k` long-prompt tier), whereas `curator` and `sleep` load `data/curator/openrouter-prices-2026-11-08.json`. Crossing the protected reserve boundary returns `spend-reserve-reached` to foreground `player` (triggering orderly finish-up) and `reserve-protected` to background lanes (`curator`, `sleep`). Only the finishing foreground may draw `finish_reserve_usd`, and **the owner-managed external OpenRouter API key credit cap remains the ultimate upstream request-admission ceiling**.

### Empirical anchors

Sealed campaigns on the same model/route: `#1156` (`$1.499169450` provider-reported / `$1.646549450` conservative for 1 session), `#1142` (`$0.855637725` reported), `#1128` (`$4.787289000` reported across 3 sessions), `#1115` (`$4.08333385`), and `#1104` (`$4.663572650` reported), plus the archived 6 December pre-`#1170` live smoke (`$0.6216617`) and aborted `#1170` Session 1 on `51235701` (`$1.130530275` across 1 session: `$0.84799870` player + `$0.07303975` now-retired reflection + `$0.206277200` Flex curator + `$0.003214625` Sleep). Retiring asynchronous reflection removes the reflection spend lane completely (`~$0.07/session`), while foreground `update_plan` adds only small occasional plan turns. Expected actual spend for 2–4 continuous sessions under the frozen `flex` / `40/60` route (including live curation and rolling Sleep under `< 5%` RSI Tax) remains **about `$2.50–$8.00`**.

### Stage 2 Option A: Wave-6-equivalent rolling envelope (recommended)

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
  1. Inspect `.venv/bin/python -m tools.spend_authorization status auth-1170` and require `revoked: false`, `expired: false`, `active_holds == "0"`, remaining time well above `finish_up.grace_seconds`, **sufficient remaining finish-up reserve** (`$2.00 - finish_spent_or_held >= max($0.50, largest_prior_finish_spend)`), AND **broker-tracked all-lane headroom** across all three active lanes (`player`, `curator`, `sleep`): `tracked_spend + 2 × largest_all_lane_session_usd + max(0, $2.00 - finish_spent_or_held) <= $36.00` (each closed session's broker-tracked all-lane spend is the `Decimal` sum of `settled_usd` across every hold in `SETTLED_STATES = {"settled", "missing_usage"}` for that `session`; because `missing_usage` rows can contribute a token estimate or `$0` for an unknown charge, this check is always paired with the separate `run_ledger` accounting gate below and the owner's external OpenRouter API key cap).
  2. Run `.venv/bin/python -m tools.run_ledger --ledger STAGING_LEDGER totals --study 1170 --envelope 36` over the staging player receipt ledger (`dev-run/4`, initialized from `data/evaluation/runs.jsonl` inside a gitignored `.runtime/` directory so the checkout stays clean for successor preflight) and require `accounting_complete: true` and `admit: true` (any receipt with `unreported_attempts > 0` sets `accounting_complete: false` and `admit: false`, halting continuation until resolved).

### Stage 2 Option B: Tight two-session rolling envelope (no contingency)

| Item | Value |
| --- | ---: |
| Single-pool rolling local admission limit (`--limit-usd`, `48 h` UTC expiry from first launch, zero rollover; external OpenRouter key credit cap is the ultimate upstream admission ceiling) | **$18.00** |
| Protected foreground finish-up reserve (`--finish-reserve-usd`) | **$1.50** |
| Initial single-pool ordinary working budget (`limit_usd - finish_reserve_usd`) | **$16.50** |
| Planned sessions (Session 1 opening + Session 2 clean Resume continuation; zero contingency) | up to `2` |
| Expected actual spend (2 sessions) | **$2.50–$5.00** |

- **Tradeoff:** half the maximum ceiling, but zero contingency continuations if a required scorecard row remains unexercised after Session 2. Before admitting Session 2 under Option B, the operator enforces the exact same broker checks (`revoked: false`, `expired: false`, `active_holds == "0"`, remaining time well above `finish_up.grace_seconds`, remaining finish-up reserve `$1.50 - finish_spent_or_held >= max($0.50, largest_prior_finish_spend)`, and `tracked_spend + 2 × largest_all_lane_session_usd + max(0, $1.50 - finish_spent_or_held) <= $18.00`), and `tools.run_ledger --ledger STAGING_LEDGER totals --study 1170 --envelope 18` separately requires `accounting_complete: true` and `admit: true`.

### Execution and continuation procedure

1. **Verify external key credit limit/reset policy and create the single-pool SQLite WAL envelope (`spend-authorization/3`) once before Session 1:**
   ```sh
   .venv/bin/python -m tools.spend_authorization create auth-1170 \
     --lineage-key e4e994403a60315a6dacc35120068650 \
     --limit-usd LIMIT --finish-reserve-usd RESERVE --expires-at UTC_48H
   ```
2. Prepare Session 1 package directory `RUN` (e.g. `.runtime/computer-sessions/continuous-play-validation-1170-s01`):
   - Export empty `delivered-knowledge/6`: `.venv/bin/python -m tools.knowledge_export --empty --package RUN --world continuous-play-validation-1170 --lineage continuous-play-validation-1170 --context ruleset=standard`.
   - Build `source-index.json` (`player-source-index/2`) and empty `working-state.json` (`player-working-state/2`): `.venv/bin/python -m tools.source_index --package RUN --world continuous-play-validation-1170 --lineage continuous-play-validation-1170`.
   - Generate `mcp-template.json`: `.venv/bin/python -m tools.configure_player_tools --template --output RUN/mcp-template.json`.
   - Write `route.json` (`player-host/16`), `target.json`, `prompt.txt`, `context.txt`, and `curator-runner-config.json` (`curator-runner-config/4`), freeze Session 1 via `tools.campaign_package.freeze_manifest`, and verify offline with `.venv/bin/python -m tools.campaign_package --run RUN`.
3. Launch supervised Session 1 with sibling session discovery enabled:
   ```sh
   .venv/bin/python -m tools.campaign_supervision --run RUN --runs .runtime/computer-sessions
   ```
   (The supervisor starts the loopback spend broker in pre-admission hold, acquires the two-phase `lineage-head/3` launch claim `starting -> active`, starts `harness.viewer` (`spectator-view/10`) wired with `--runs .runtime/computer-sessions` and `--sleep-consolidation <lineage>/sleep/<SESSION>/sleep-summary.json`, starts the custodian and frozen curator runner, verifies bounded pre-admission readiness before atomically releasing Actor 1 and publishing `RUN/private/sleep-broker-url`, and fails cleanly as `failed_pre_actor` at `$0` if any startup probe fails.)
4. Once `settled_through` advances over ordinary play (with `>= 3` runner-confirmed advancing ingestion windows, backlog within hygiene's threshold, at least one covered cut, and live `update_plan` commits), invoke rolling Wake-segment Sleep over the settled Wake prefix while the claim is active:
   ```sh
   .venv/bin/python -m tools.curator_host.sleep \
     --world continuous-play-validation-1170 \
     --lineage continuous-play-validation-1170 \
     --run RUN --session SESSION \
     --broker-url "$(cat RUN/private/sleep-broker-url)" \
     --model openai/gpt-6.1-terra --service-tier flex
   ```
   Capture and save read-only live `spectator-view/10` probe evidence through the running supervised watch gateway (`GET /`, `GET /api/status`, `POST /api/status -> 403`, `/api/view/run/<SESSION>/{summary,working-state,working-state/events,curator,telemetry}` verifying `source_status: "available"`, `spend_usd`, `tokens.rsi_tax_ratio`, and `tokens.rsi_tax_within_budget`) into a project-local staging directory (e.g. `$STAGING/viewer-probes/`) for sealing.
5. Request a planned orderly finish-up via `.venv/bin/python -m tools.campaign_resume request-finish-up --run RUN`, allowing bounded `finish_up.grace_seconds: 600` and `curator.drain_seconds: 180`, and verify clean supervised closeout (`outcome` in `{"completed", "orderly_stop"}`, `settled_closeout(driver, receipt)` satisfied under `player-driver/11` and `campaign-receipt/11`, `normal_native_exit_zero: true`, `native_absence_verified: true`, and automatic `lineage-head/3` advancement or `.venv/bin/python -m tools.campaign_resume advance --run RUN`).
6. Record and evaluate the closed session into a gitignored project-local staging directory (e.g. `STAGING=.runtime/computer-sessions/continuous-play-validation-1170-staging`):
   - `.venv/bin/python -m tools.run_ledger --ledger "$STAGING/runs.jsonl" record RUN --study 1170`
   - `.venv/bin/python -m tools.evaluate evaluate-run RUN --root .runtime/evaluations --binding cdda` followed by `.venv/bin/python -m tools.evaluate evaluate-table <RECORD_SQLITE3> --snapshot "$STAGING/run-metrics.jsonl"`
   - Check both continuation spend gates: `.venv/bin/python -m tools.spend_authorization status auth-1170` and `.venv/bin/python -m tools.run_ledger --ledger "$STAGING/runs.jsonl" totals --study 1170 --envelope LIMIT`.
7. Prepare and run Session 2 (clean Resume continuation, e.g. `SUCCESSOR=.runtime/computer-sessions/continuous-play-validation-1170-s02`):
   - Verify the predecessor and print the successor binding via `.venv/bin/python -m tools.campaign_resume resume --run RUN`.
   - Copy `RUN/save-manifest.jsonl` to `SUCCESSOR/expected-save-manifest.jsonl`.
   - Export latest confirmed `curator-knowledge/7` (`vN`): `.venv/bin/python -m tools.knowledge_export .runtime/knowledge/continuous-play-validation-1170/cdda --version vN --package SUCCESSOR --world continuous-play-validation-1170 --lineage continuous-play-validation-1170 --context ruleset=standard`.
   - If the parent checkpoint's `board_tip` (`head['checkpoint']['board_tip']`) is non-null, verify `.runtime/lineages/e4e994403a60315a6dacc35120068650/board-commits/<board_tip.commit_sha256>.json` via `tools.player_working_state.read_board_commit(path, session=envelope['session'], tip=board_tip)`, serialize the bare `player-working-state/2` JSON via `serialize_working_state(...)`, and build `source-index.json` + `working-state.json` via `.venv/bin/python -m tools.source_index --package SUCCESSOR --world continuous-play-validation-1170 --lineage continuous-play-validation-1170 --extra-run RUN --prior-working-state <BARE_STATE_FILE>`; if `board_tip` is `null`, omit `--prior-working-state` so `tools.source_index` writes an empty `player-working-state/2`.
   - Freeze Session 2 via `freeze_manifest`, validate offline with `.venv/bin/python -m tools.campaign_package --run SUCCESSOR`, and launch with `.venv/bin/python -m tools.campaign_supervision --run SUCCESSOR --runs .runtime/computer-sessions`.
   - After Session 2 writes its own `sleep-summary.json`, capture and save live `spectator-view/10` projections through the running gateway for BOTH the active `SUCCESSOR` session (`source_status: "available"`) AND the closed predecessor `RUN` session (`source_status: "other_run"`) into `$STAGING/viewer-probes/` for sealing.
8. Under Option A only, Sessions 3 and 4 are contingency continuations on the same living, cleanly closed lineage, used solely when a **required** scorecard row remains unexercised and both spend gates hold. On campaign completion or stop, revoke `auth-1170` via `.venv/bin/python -m tools.spend_authorization revoke auth-1170` (zero rollover), seal every completed session package and the campaign bundle — including `$STAGING/viewer-probes/`, `.runtime/lineages/e4e994403a60315a6dacc35120068650/{head.json,config.json,sleep/,operational-notes/,board-commits/}`, and `.runtime/spend-authorizations/auth-1170/` — with `.venv/bin/python -m tools.evidence seal`, verify all seals with `.venv/bin/python -m tools.evidence verify --full`, and only then append every sealed session to tracked `data/evaluation/runs.jsonl` and `data/evaluation/run-metrics.jsonl` in the dated acceptance PR.

## Execution boundaries and stop rules

Stop Rules 1–5:

1. **Envelope, session-count, remaining finish-up reserve, or 48-hour expiry cap**, or a broker `spend-reserve-reached` / all-lane `tools.spend_authorization status` / `tools.run_ledger totals` refusal (including any `unreported_attempts > 0` receipt setting `accounting_complete: false` and `admit: false` until resolved). Unused dollars expire with zero rollover.
2. **Pre-admission failure (`failed_pre_actor`) or custody, accounting, save-manifest, `lineage-head/3`, or Resume closure fault.** Emergency Pause (`paused_terminal`) and any unresolved, partial, or non-Quit-EOF unsettled unknown delivery stay strictly terminal, and neither input replay nor in-lease recovery is permitted after unknown delivery. Under `tools/campaign_run.py` and `tools/campaign_resume.py` (`player-driver/11`, `campaign-receipt/11`), clean checkpoint advancement and Resume require a verified `completed` or `orderly_stop` terminal passing `settled_closeout(driver, receipt)`: either `driver.operation_tail.op_seq == driver.settled_through` (`terminal_unacknowledged_input: null`) or a store-verified `terminal_unacknowledged_input` where the sole unsettled final operation (`op_seq == settled_through + 1`) is the final actor's normal Quit input (`native_exit_zero: true`, `reason: "Native receive failed: Native channel EOF"`). Any other unsettled operation downgrades custodian `outcome` to `incomplete` and halts continuation under Stop Rule 2. In-lease pre-dispatch transport recovery is permitted only within `recovery` bounds (`consecutive_failures: 5`, `failures_per_hour: 30`, `backoff_seconds: 10`), with `0` unknown operations and an intact working-state digest.
3. **Character death.** Stop this lineage and retain evidence and spend.
4. **Opening session without verified play and save.**
5. **Emergency Pause.** Strictly terminal kill (`paused_terminal`); neither checkpoint continuation nor prior-head rollback is permitted on an emergency-paused lineage.

## Prospective acceptance

After sealing every session and the campaign bundle (`tools.evidence verify --full`), commission independent clean-context cross-family read-only scoring over the sealed evidence, with the family, model, and effort chosen from [model routing](../operations/model-routing.md). A violated invariant is a **Fail**. Closing the `#387` and `#136` required core needs **Pass** on all eight **required** rows below, with zero unresolved **Fail** or **Unexercised** required rows.

| Check | Pass evidence | Fail evidence | Unexercised |
| --- | --- | --- | --- |
| 1. Cap-free continuous custody lease, pre-admission handshake, offline-scored same-process actor rotation (6 December ruling), `finish-up-request/1`, and planned-stop curator drain (`#1188`/`#1190`/`#1207`/`#1211`/`#1221`) *(required)* | One live game process per session under `campaign-run/18` with zero artificial `wall_seconds`/`max_actors`/`limits.max_*` caps and clean pre-admission readiness release before Actor 1 (`failed_pre_actor` never triggered; ADR 008 mid-run isolation intact). Planned stop uses `finish-up-request/1`, honors unified `orderly_stop` Save & Quit closeout (`#1221`), runs `curator.drain_seconds: 180` inside its monotonic deadline with `curator-runner/status.json` recording `drain.examined_ops`, `drain.confirmed_covered_ops`, and terminal `drain.state` in `{"drained", "budget-reached", "deadline-reached", "provider-limited"}` (not `"interrupted"` or active), and closes with `outcome` in `{"completed", "orderly_stop"}`, `settled_closeout(driver, receipt)` true (`player-driver/11`, `campaign-receipt/11`), `normal_native_exit_zero: true`, `native_absence_verified: true`, and sealed `computer-session/2` store. Per the [6 December owner ruling](../decisions/owner-decisions.md#llm-surfaces-first-class-and-recency-2026-12-06), **same-process actor rotation is scored via deterministic offline coverage** (`tests/test_campaign_run.py`, `tests/test_campaign_supervision.py`, `tests/test_continuous_play_scale.py`, `tools/player_host/test/handoff.test.mjs`); if live handoff or pre-dispatch transport recovery occurs naturally inside a healthy lease, it must preserve `lease_healthy()`, `deliveries_settled()`, predecessor quiescence, and byte-identical `working-state-final.json` / commit transfer. | Any artificial cap enforcement, Actor 1 dispatch before readiness release, forced quit inside a healthy lease, lost/doubly held lease, `orderly_stop` closeout skipping Save & Quit (`normal_native_exit_zero: false`), non-Quit-EOF unsettled delivery at rotation or closure, custodian downgrade to `incomplete`, drain `drain.state: "interrupted"`, non-terminal drain state or deadline overrun, missing/conflated `drain.examined_ops` / `drain.confirmed_covered_ops`, broken live handoff/recovery if one occurs, or unsettled cleanup. | Planned-stop `curator_drain` was never exercised: mark Row 1 **Unexercised** and keep `#387`/`#136` core open (contingency-eligible under Option A). Zero natural live actor rotations is **not** Unexercised under the 6 December ruling. |
| 2. Live `curator-knowledge/7` (`vN > v0`), `curator-fact/8`, `curator-gate/3`, and clean-store live curator hygiene (`#1168`, `#1201`, `#1206`, `#1224`, 4 December rule) *(required)* | Linear `v0 -> vN` (`vN > v0`) with `0` `validate_snapshot` errors, `0` `stale_citations`, `0` missing citations, accurate transition-evidence alignment, consistent `ruleset: standard`; **and** hygiene satisfied by either a clean live pass within `max_requests: 8` (text-only `grooming.md` pre-load, zero `view_frame` calls), **or** a retained `curator-runner-poll/2` telemetry record showing `hygiene.state: "no-work"` with `hygiene.pending_count >= 3` (confirmed windows) and `unexamined_ops <= 25` plus `0` non-deferred hygiene failures derived from sealed hygiene end rows / viewer `hygiene_failed == 0` projection (`harness/viewer/curator_ops.py`), paired with deterministic offline exercised coverage under unchanged `#1068` thresholds. | Store corruption, invalid snapshot, `no-read-lock` startup failure, unsupported temporal alignment, ungrounded synthesis `use_citations`, store left at `v0` after any runner-eligible window, `hygiene.state: "check-error"`, or any non-deferred hygiene failure (`hygiene_failed > 0`). **Fail** takes precedence. | Store remained at `v0` with zero runner-eligible windows, fewer than `3` confirmed windows (`hygiene.state: "min-windows"`), `>= 3` windows whose backlog stayed `> 25` (`hygiene.state: "backlog"`), or Flex deferral with `hygiene_failed == 0` and no completed pass or retained `no-work` poll proof: mark Row 2 **Unexercised** and keep `#387`/`#136` core open (contingency-eligible under Option A). |
| 3. Covered `#1118` context cuts on `player-host/16` with calibrated token estimator (`#1226`) *(required)* | At least one applied covered cut (`outcome: "cut"`, `uncovered_turns: 0`, valid `covered_through_operation_id`) after coverage advances, preserving `player-working-state/2` (`situation`, `items`, `recent_closed` cut aging), `recent_intents`, and omitted `source_ids`; calibrated `contextTokens` telemetry matches provider prompt usage accurately without premature heuristic-cut thrash; `submission: "none"` does not jam cuts; unknown delivery keeps its barrier. | A cut that stalls or fails when required, a `submission: "none"` jam, a cut across an unknown-delivery barrier, or broken `player-working-state/2` preservation across a cut. | No cut pressure after coverage advances (keep `#387`/`#136` core open; contingency-eligible under Option A). |
| 4. Verified clean Resume through `lineage-head/3`, `lineage-config/2`, exact `0 s` reload, and `delivered-knowledge/6` premise transitions *(required)* | Atomic two-phase launch claims (`starting -> active`) under shared game lock + lineage lock + `supervisor-live.lock`, atomic `lineage-head/3` advancement, verified `save-manifest.jsonl` / `expected-save-manifest.jsonl` match, exact `0 s` boundary clock (`rewound: false`, `normal_native_exit_zero: true`), preserved survivor and details, and at least one evidenced `delivered-knowledge/6` premise transition (`ok`/`uncertain`/`stale`) across a Resume adopting `vN > v0`. | Failed or non-atomic head advance, claim reuse, save-manifest mismatch, replayed input, saved/reloaded mismatch, wrong closure framing, or inconsistent premise status. | No Resume occurred, or zero premise transitions across Resume (keep `#387`/`#136` core open; contingency-eligible under Option A). |
| 5. Strategic Planning continuity (`player-working-state/2`, `update_plan`, `4A′` `summary -> situation` floor) (`#1223`/`#1227`) *(required)* | 100% independent byte-level SHA-256 verification of every `working-state-commits/v<N>.json` and `.runtime/lineages/<key>/board-commits/<sha>.json` (strictly excluded from `trace-projection/4`, including `update_plan` calls/results and `working_state_revision`); byte-identical `player-working-state/2` transfer across clean Resume (and any natural inside-session rotation if one occurs); working-state-free `player-handoff-context/2`; valid `4A′` `summary -> situation` continuity on lifecycle closeout; at least one accepted foreground `update_plan` commit during live play with zero `plan-update-barrier` bypasses (paired `computer_input`/`player_handoff`/`player_finish` in either order refused cleanly) and zero stale reflection artifacts/lanes. | Missing/mismatched commit file, mutated state outside accepted `update_plan`/lifecycle transitions, working-state or `update_plan` leak into `trace-projection/4` or handoff packet, mismatched Resume/rotation digest, `plan-update-barrier` bypass, or unexpected reflection artifacts. | Zero accepted `update_plan` commits across the campaign despite qualifying plan-triggering play (triggers `#1223`/`#1227` timely-adoption evaluation; keep `#387`/`#136` core open; contingency-eligible under Option A). |
| 6. Single-pool `spend-authorization/3` (3 lanes: `player`, `curator`, `sleep`), `tools/spend_broker.py`, accounting parity (`#1206`), and `dev-run/4` run-ledger / snapshot recording (`#1189`, `#1201`, `#1227`) *(required)* | Exact `Decimal` single-pool SQLite WAL broker ledger across the three active lanes (`player`, `curator`, `sleep`; zero retired `reflection` lane rows) enforcing pre-dispatch ordinary admission and finishing-foreground reserve admission with zero per-admission slices and zero artificial background sub-caps; best-effort per-request settlement across all three lanes; on the `player` lane (`receipt.json` and `tools.run_ledger` scope), every provider-reported numeric `usage.cost` preserved accurately in `receipt.json` `spend.reported_usd` and configured-rate `dollars` populated accurately (`#1206`), with `tools.run_ledger totals` halting continuation whenever `unreported_attempts > 0` (`accounting_complete: false`); on `curator` and `sleep`, costs and any `missing_usage` omissions reconciled through the broker SQLite ledger (`tools.spend_authorization status auth-1170` `holds` rows) and lane artifacts (`curator-runner/` and `sleep-summary.json`); envelope revoked on closure; every closed session recorded cleanly via `tools.run_ledger record` (`dev-run/4`) and `tools.evaluate evaluate-table --snapshot` (`run-metrics/2`) with zero schema errors. | Pre-dispatch admission breach of local limit or finish reserve, unrevoked leaked credential to host, wedged broker on missing usage, dropped or misparsed provider-reported numeric `usage.cost` on any lane, zeroed configured-rate `dollars`, continuation admitted despite `player` `unreported_attempts > 0` (`accounting_complete: false`), unreconciled broker vs lane spend, failed `tools.run_ledger record` or `evaluate-table --snapshot` on a real `campaign-run/18`/`campaign-receipt/11` package, or failed final `revoke`. | None expected (genuine upstream omission / aborted-call `missing_usage` is classified explicitly as incomplete accounting rather than a parser regression). |
| 7. Rolling Wake-segment `sleep-consolidation/2` and private `operational-notes/2` (`#1189`/`#1190`/`#1206`/`#1222`/`#1225`) *(required)* | Rolling Sleep runs during an active launch claim over a closed Wake segment strictly below `settled_through` through `RUN/private/sleep-broker-url` (`--model openai/gpt-6.1-terra --service-tier flex`), writing `sleep-summary.json` with pinned **8-file** `FROZEN_FILES` hash (`sleep-pinned-inputs/1`), non-null `spend_usd`, `tokens.wake_usage_complete: true` (`tokens.wake_foreground_tokens > 0`), `tokens.incomplete_attempts == 0`, `tokens.rsi_tax_within_budget: true` (`tokens.sleep_tokens <= floor((W - 1) / 20)`), plus disposition-specific proof: **(a) `disposition: "published"`:** `gate.passed: true` (closed 3-key envelope, grounded Wake evidence, strict `OBSERVED_VERIFIED` mechanical grounding, deterministic/paired probes, zero LLM self-grading, Wave 6 step-153 probe intact), non-operator `authority_tier`, notes `<= 2,048` tokens / `8,192 B` full block, atomic six-field `operational-notes-head/1` CAS, verified Python↔Node fenced Wake-boundary rendering (`; NOT OPERATOR_CONTRACT`) on a subsequent actor/session, and `trace-projection/4` exclusion + prose redaction of private Notes; **or (b) clean semantic `disposition: "abstained"`** (`no_op_unchanged` or `noisy_or_unresolved_evidence`) with zero fault within `< 5%` RSI Tax. | **Fail takes precedence:** frozen-manifest mismatch, actual post-response RSI overrun (`tokens.sleep_tokens > tokens.rsi_tax_budget_tokens` or `tokens.rsi_tax_within_budget: false`), incomplete Sleep (`tokens.incomplete_attempts > 0`) or incomplete/zero Wake usage on a completed priced Wake segment, `disposition: "failed"`, `no_model_configured`, LLM-graded gate, operator-tier note, notes `> 2,048` tokens or `> 8,192 B` block, CAS mutation of parent checkpoint, unfenced notes render or Python↔Node parity mismatch, or private Notes leak in `trace-projection/4`. | No Sleep run executed, clean gate rejection (`disposition: "rejected"` within RSI Tax), or clean zero-overrun budget abstention (`sleep_prompt_exceeds_rsi_budget` / `rsi_tax_budget_exhausted`) without a software defect: mark Row 7 **Unexercised** and keep `#387`/`#136` core open (contingency-eligible under Option A). |
| 8. Custody, independence, standard `S2` build, mandatory live `spectator-view/10` parity (`C-SPECTATOR`, `#1204`/`#1208`/`#1209`/`#1227`), and settled cleanup *(required)* | Pixel-verified standard `S2` build (`8/8/8/8`, zero traits, zero extra skills, non-overpowered ratings); 100% 1:1 input provenance; zero lead inputs or hints; sealed live read-only `spectator-view/10` probe captures through the supervised watch gateway launched with `--runs .runtime/computer-sessions` (`GET / -> 200`, `/api/status -> 200` `computer-status/3`, painted live `#feed` CDDA canvas, run-scoped endpoints including `/working-state` and `/working-state/events` with `intermediate_commits_without_bytes: 0` rendering `player-working-state/2` active/parked/closed items and `situation`, `curator-runner-status/3`, Core 5 metrics, distinct `#runpick` `campaign-run/18` lineage labels, non-zero Diagnostics provider-reported + configured-rate spend, intentional `POST /api/status -> 403` read-only check, and zero console errors or other unexpected HTTP 4xx/5xx responses); live Sleep projection captured through the supervisor-wired `--sleep-consolidation` path verifying `source_status: "available"`, matching `spend_usd`, `tokens.rsi_tax_ratio`, and `tokens.rsi_tax_within_budget` on the active Sleep session AND `source_status: "other_run"` on a closed sibling session exposed via `--runs`; and settled cleanup (`native_absence_verified: true`, `normal_native_exit_zero: true`). | Any standard-build, provenance, independence, closure, save-manifest, ADR 008 read-only/Pause, live stream failure, `C-SPECTATOR` live-parity regression, or `spectator-view/10` projection mismatch violation. | If no session produces a `sleep-summary.json` (aligned with Row 7) or no second session is launched with `--runs` to observe `other_run`, mark the live Sleep viewer projection portion of Row 8 **Unexercised** (keeping `#387`/`#136` core open; contingency-eligible under Option A). |
| Opt. `#1154` player-host stream-start retry and diagnostics *(optional if unexercised)* | Every classified SSE stream-start error emits structured `provider-refusal` (`stream_start_error: true`, `body_read: true`, no raw body leak); when all host retry-gate inputs (`tools/player_host/host.mjs`) are present in sealed telemetry, retries execute whenever the gate permits without supersession and never run when forbidden. | Unstructured/missing `provider-refusal`, skipped permitted retry, ineligible retry, or raw refusal body leak. | Zero upstream classified SSE stream-start errors encountered naturally. |
| Opt. `#1155`/`#1125` Flex backoff, retry, and escalation *(optional if unexercised)* | Non-blocking exponential Flex deferral backoff (`30->60->120->240->300 s`), at most one live-ingestion SSE `429` retry (`0` on hygiene), opt-in `flex -> default` escalation after 3 consecutive deferrals (`2` windows / `600 s` cooldown), and deferred hygiene excluded from `hygiene_failed`. | Permanent runner halt on short-burst deferrals, hygiene retry `> 0`, escalation exceeding cooldown bounds, or deferred hygiene counted as `hygiene_failed`. | Zero upstream Flex `429` deferrals encountered naturally. |
| Opt. `#1165` in-lease pre-dispatch transport recovery *(optional if unexercised)* | Triggered strictly on clean pre-dispatch transport/provider abort with `0` unknown mechanical operations, verified quiescence, intact working-state digest transfer, and within `recovery` bounds (`consecutive_failures: 5`, `failures_per_hour: 30`, `backoff_seconds: 10`). | Recovery attempted after unknown delivery or Emergency Pause, working-state digest mismatch, or exceeding recovery bounds. | Zero eligible pre-dispatch transport aborts encountered naturally. |
| Opt. `computer-session/2` disk-pressure oldest-unpinned frame eviction *(optional if unexercised)* | If free disk space minus WAL approaches `finish_bytes`, oldest unpinned frames outside `recent_frame_seconds` are marked `evicted` while active pins and latest view stay intact, issuing `finish-up-request/1` (`disk-pressure`) if eviction exhausts eligible frames. | Evicting an unsettled, recent, or pinned frame, or corrupting SQLite WAL/store integrity. | Local free space never triggered eviction pressure (covered deterministically offline by `.venv/bin/python tools/check.py --scale` / `ENACTIVE_RUN_SCALE=1 .venv/bin/python -m pytest tests/test_continuous_play_scale.py`). |
| Opt. Read-only `/curator/session/<id>` spectator probe & natural `history_*` reads *(optional if unexercised)* | Every probed live `GET /api/view/run/<run>/curator/session/<id>` returns `HTTP 200` matching sealed session artifacts with zero side effects; any natural `history_*` read or `derived_from_history` extraction cites verified lineage provenance. | Non-`200` on an eligible session ID, artifact mismatch, side effect, or ungrounded history citation. | Zero eligible probes or natural `history_*` reads occurred during the campaign. |

Never launch a contingency session solely to chase an optional naturally triggered row.

## Batched post-run checks

All run offline over the single sealed campaign at `$0` marginal cost:

- `#164`: single-pool broker `spend-reserve-reached` / `reserve-protected` behavior and foreground latency profile (`tools/host_analysis.py` and `ledger.sqlite3`).
- `#1178`: offline Wake Error Token Density trigger check computed directly from sealed `actors/actor-*/host.jsonl` traces per the owner's [lineage, spend and sleep contracts decision](../decisions/owner-decisions.md#lineage-spend-sleep-contracts-1166-1178).
- `#384`: observational stated-intent audit (`tools/host_analysis.py` and `tools/memory_measure.py`) against `#384`'s reopen criterion.
- `#336`: multi-day `spectator-view/10` responsiveness and human-investigation observation (endpoint timings, `4 MiB` cap check, and whether investigating multi-day recorded runs causes material human navigation friction).
- `#290`: read-only trace audit of key tokens (attended human takeover stays out of `#1170`).
- Passive reopen-trigger checks: `#457`, `#177`/`#465`, and `#666`.

## Offline verification

Strictly at **`$0.00`**, against clean `main` (`7c7344833c9cf7ed75a116bdad7bc023ac98f4c7`, `source_dirty: false`):

- **Hosted CI full regression on `7c734483` (PR `#1235`):** `6/6` required CI lanes passed, including `structure-and-python` (with `ENACTIVE_RUN_SCALE=1` `@SCALE_ONLY` tests enabled after `harness/trace/snapshot.py` cutover), `adapter` (`500` player-host Node tests + `110` curator-host Node tests), and all three Chromium `browser` suites (`test_viewer`, `test_investigation`, `test_investigation_session`) plus hosted `test_live_path_dress_rehearsal_end_to_end`.
- **Compiled SDL adapter on exact `7c734483`:** `build.json` (`source_dirty: false`) and all three serialized fixture qualifications (`qual-native`, `qual-pipeline`, `qual-lock`) passed (`passed: true`); hashes and exact scopes are recorded under [Compiled SDL adapter on `7c734483`](#compiled-sdl-adapter-on-7c734483).
- **Exact-HEAD `$0` Live-Path Dress Rehearsal:** `ENACTIVE_REQUIRE_BROWSER=1 .venv/bin/python -m pytest tests/test_live_path_dress_rehearsal.py -v` — **`5 passed, 0 skipped` in `20.46 s`** across all five tests: `test_stand_in_streams_recorded_usage_with_numeric_cost`, `test_transport_target_speaks_the_wire_and_quits_with_eof`, `test_live_path_dress_rehearsal_end_to_end` (full supervised live stack + real Chromium `spectator-view/10` browser parity + post-viewer-kill ADR 008 frame continuity), `test_macos_seatbelt_curator_dress_rehearsal` (macOS Seatbelt sandboxed curator), and `test_macos_seatbelt_and_compiled_sdl_dress_rehearsal` (macOS Seatbelt + exact-HEAD `7c734483` compiled SDL `fixture` and `bridge.dylib`).
- **Pre-admission supervision gates, offline Layer 2 probe harness, and LLM-surface tests:** `.venv/bin/python -m pytest -q tests/test_campaign_supervision.py tests/test_strategic_planning_probe.py tests/test_llm_surfaces.py` — **`84 passed` in `44.75 s`**.
- **Frozen post-`#1227` configuration validation:**
  - Generated a project-local MCP template via `.venv/bin/python -m tools.configure_player_tools --template --output <tmp>/mcp-template.json` and validated the exact frozen `player-host/16` `route.json` with `node tools/player_host/run.mjs validate --config <tmp>/route.json --mcp-config <tmp>/mcp-template.json --model openai/gpt-6.1-terra --effort medium` (`exit 0`).
  - Validated the exact frozen `curator-runner-config/4` JSON via `tools.curator_host.live_runner.read_config` against `.runtime` (SHA-256 `35176a9b48adf7e15fbf82145ba140de4179a6e98ef6dffe4ddba9ce89653f25`).
  - Validated the exact frozen `lineage-config/2` JSON via `tools.lineage_head.validate_lineage_config`, validated the frozen `campaign-run/18` labels and `context` via `tools.campaign_package.labels` and `harness.trace.projection.valid_context`, and validated the manifest fragment's bounds via `tools.campaign_package._bounds` after supplying synthetic freeze-time `lineage` (`key: "e4e994403a60315a6dacc35120068650"`, `config_sha256: "a"*64`, `parent_checkpoint_sha256: null`, `claim_id: "c"*32`) and `authorization` (`id: "auth-1170"`, `policy_sha256: "b"*64`) bindings.
- **Evidence & workspace cleanliness:** `.venv/bin/python -m tools.evidence verify --index-only` passed (`224/224` `.runtime/evidence/` directories intact); `.runtime/user/save/`, `.runtime/computer-sessions/`, `.runtime/spend-authorizations/`, and `.runtime/lineages/` all verified empty (`0` entries).
- **Document, host-neutrality, attempts-ledger, and fast checks:** `.venv/bin/python -m tools.documents`, `.venv/bin/python -m pytest -q tests/test_documents.py tests/test_coding_agent_attempts.py tests/test_host_neutrality.py`, and `.venv/bin/python tools/check.py --fast` passed after regenerating `docs/acceptance/index.md`.
- **Deferred to launch time:** verifying the external OpenRouter API key cap and running full `tools.campaign_package` preflight and manifest hashing on the Session 1 package directory after this freeze PR merges, `launch_sha` is known, and the owner grants fresh finite `C-SPEND` approval.
