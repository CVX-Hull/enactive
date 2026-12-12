---
owner: lead
status: historical
kind: measurement
date: '2026-12-12'
scope: 'Stage 1 $0.00 post-continuity multi-day live validation pre-freeze offline verification, fresh-world campaign package freeze, Attempt 4 Q1/Q2/Q4 scorecard alignment, unseen-trace handoff discipline feeding #1323, and finite Stage 2 C-SPEND pricing (#1339, parent #1312 / #445) on clean post-#1348 main bd77b6f6 (player-host/18 with 59/20 visual compaction and lossless WebP wire projection, player-working-state/4, delivered-knowledge/7, player-journal/3, player-hint/2, hint-resolution/1, delayed-outcome-queue/1, curator-runner-config/4 with demand_steps 20, storage pin_all_frames true, spectator-view/13, live Sleep held OFF; zero live game launches, zero API spend, Options A $48 / B $24 / C $0 awaiting owner C-SPEND approval)'
---

# Post-continuity multi-day live validation Stage 1 freeze and pricing (#1339)

## At a glance

- **Strictly `$0.00` spent:** zero paid API calls, zero live CDDA launches, zero `spend-authorization/3` envelopes created, zero visual PNG reads (`0` frames viewed), and zero edits to production code, contracts, prompts, schemas, or `SCALE_PATHS`. On clean post-`#1348` `main` (`bd77b6f6534f3ba0c237555892548065b25ce8ef`, `source_dirty: false`), Stage 1 verified full `tools/check.py` (`3,751 passed, 9 skipped, 514 subtests passed` in `171.03 s`, including all four headless Chromium spectator suites and `C-LLM-SURFACES`), `ENACTIVE_RUN_SCALE=1` scale tests (`39 passed` in `93.33 s`), `.runtime/evidence/` integrity (`251/251` sealed studies consistent under both `--index-only` and `verify`), all five `$0.00` offline baseline/replay/evaluation tools on sealed Attempt 4 (`r4-aa0683c3`) and `#1267` (`r3-0774dcaa`), and standalone dry-run validation of the frozen `#1339` route, curator, lineage, and working-state configurations (`libwebp 1.6.0` verified locally).
- **Post-Attempt-4 Waves 1–4B stack under test on `bd77b6f6`:**
  - **Waves 1–2 (`#1313`–`#1315`, `#1322`, `#1325`, `#1326`, `#1328`; PRs `#1331`–`#1338`):** viewer alpha-`0` canvas clearing and `> 16 MiB` streaming traces (`#1313`), lazy `PinnedHistory` gate reads and inverted-index export (`#1314`), atomic curator hygiene with half-open cooldown breaker, bounded worklist, HTTP `520–524` retries, redacted `403` diagnostics, and verified-provenance `source_id` exclusion from `resume-degraded` (`#1315`), plus Attempt 4 offline baselines (`#1326`) and visual-compaction/lossless-WebP benchmarks (`#1328`).
  - **Wave 3 Continuity Cutover (`#1316`–`#1319`; [PR `#1340`](https://github.com/CVX-Hull/enactive/pull/1340), `3399ae4e`; active-doc reconciliation `#1341`, PR `#1345` `c647a79e`):** `delivered-knowledge/7` (stale `state_key` resolution to terminal public history IDs + advisory `retirement_evidence_candidates` from `end_citations`, distinct from `superseded_by`), 1-level flat `part_of` `handbook` hubs (`<= 8`), wider ranked `memory_map` (`<= 12` topics/scope), `stale_premises` grouping, typed `printed` delivery telemetry (`player-host/18`, `telemetry_version: 18`), `player-working-state/4` (single optional `aim <= 320 B`, 1-cut auto-expiring `episode <= 320 B`, host-owned `progress: {decisions, rewrites, cuts}`), event-driven advisory `strategic-review` and multi-action `recurrence-cue` notices, and isolated historical readers for Attempt 4.
  - **Wave 4A Foreground Visual Economics (`#1320`; [PR `#1346`](https://github.com/CVX-Hull/enactive/pull/1346), `26c0849f`):** coordinated `59/20` visual compaction (`max_context_images: 59`, `context_image_block: 20`, arming compaction above `39` active images and resetting to `19` at covered cuts, alongside the separate `20 MiB - 64 KiB` wire-byte guard), curator cut-demand coupling (`curator-runner-config/4` optional `demand_steps: 20` driven by atomic `cut-demand.json`), and deterministic lossless WebP wire projection (`data:image/webp;base64,...`, keeping canonical PNGs, SHA-256 hashes, and click coordinates authoritative on disk per `ADR 006`, settled at `$0.00` per the [12 December 2026 Wave 4A decision](../decisions/owner-decisions.md#visual-compaction-webp-route-verification-1320-2026-12-12)).
  - **Wave 4B Editorial Separation & Probe Parity (`#1327` + `#979` `2/2` + residual `#143`; [PR `#1347`](https://github.com/CVX-Hull/enactive/pull/1347), `fb07fe2a`):** `player-journal/3` (`user_version=3`), `player-hint/2` (`about`/`kind`), separate `hint-resolution/1` + `curator-hint-resolutions/1` editorial ledger strictly outside untouched `curator-fact/8` ([no-belief-value rule](../decisions/owner-decisions.md#no-belief-value-in-the-fact-store)), bounded in-window-only `delayed-outcome-queue/1`, `spectator-view/13` parity, and upgraded `tools/spectator_probe.cjs` persisting rendered DOM assertions for `BriefingText` `kind`/`fact_ids` and `data-plan-parked-cuts`.
  - **Adapter test stabilization (`#1348`; [PR `#1349`](https://github.com/CVX-Hull/enactive/pull/1349), `bd77b6f6`):** deterministic event-synchronized stalled-reader restart test in `tools/player_host/test/live-knowledge-update.test.mjs`.
- **Attempt 4 follow-ups Q1, Q2, and Q4 locked prospectively:**
  - **Q2 resolved:** scorecard wording explicitly uses the **`standalone`-fact cap** in [`docs/contracts/player-host.md`](../contracts/player-host.md#six-tier-briefing) (`<= 8` additional unpinned **standalone** `state_key` rows in World Situation, leaving `12` of the `24` standalone slots for Tactical Working Set; filed article-cited keyed facts are excluded from the standalone cap), counts real pressure on eligible Tier-4 standalone candidates, and tests combined briefing + folded `changes_since` against `<= 24,000` JS chars.
  - **Q1 locked:** scores parked-row review discipline using observable opportunity/review criteria while keeping PR `#1340`'s concise `pre-cut-watermark` wording untouched per the [12 December 2026 Wave 4A owner decision](../decisions/owner-decisions.md#visual-compaction-webp-route-verification-1320-2026-12-12).
  - **Q4 locked:** seals all `#1339` session bundles first (`post-continuity-1339-<sha8>-sNN`, `<= 80` chars), runs **`tools.evidence verify --full`** and **`trace-projection/4`** directly against those sealed sessions, seals both receipts into the campaign bundle (`post-continuity-1339-<sha8>-campaign`), and runs final store-wide `verify --full` afterward (recorded outside the sealed campaign bundle) prior to `#1299` `S3A` Stage 1 preregistration (`#1323`).
  - **Unseen-trace handoff discipline locked:** Stage 2 sealed traces MUST pass directly to `#1323`'s `$0.00` read-only `S3A` Stage 1 screen **before** any `#164` or `#1329` qualitative deep-dive inspects them.
- **Frozen runtime posture:** fresh unseen lineage `post-continuity-multi-day-validation-1339` (`lineage_key = 088ea7204ab71434e6a9f6fd31b8e789`), carried-forward `prompt.txt` (`701b0960...`, `4,445` bytes: pinned CDDA standard `8/8/8/8` Evacuee / Shelter / Survivor + `P-GENERALITY` ongoing continuous play with no fixed endpoint), **`storage.pin_all_frames: true`** (guaranteeing `evicted_count == 0` for Q5 / `#1323` with `64 GiB` currently free on volume and `>= 10 GiB` pre-launch disk check), **live Sleep held OFF** (`player` + `curator` paid lanes only), and serialized native-lane separation from `#290`.
- **Single remaining owner `C-SPEND` decision:** choose the finite Stage 2 single-pool `spend-authorization/3` local admission envelope (`auth-1339`, zero rollover, active lanes `player` + `curator`, live Sleep OFF; the owner-managed external OpenRouter API key credit cap remains the ultimate upstream ceiling since post-dispatch settlement can modestly exceed a local admission limit):
  - **Option A — `$48.00` multi-day rolling local admission limit (recommended):** `finish_reserve_usd: "3"`, `72 h` fixed UTC window from planned Session 1 launch, up to `12` sessions (`2` scheduled clean Resumes targeting `$8.00–$9.00` closed-session conservative spend per opening/intermediate session, with any 3rd Resume conditional on `tools.run_ledger totals` `admit: true`), expected actual spend **`$14.00–$30.00`** across `1,500–3,500` hands-on decisions; or
  - **Option B — `$24.00` bounded medium rolling local admission limit:** `finish_reserve_usd: "2"`, `48 h` fixed UTC window from planned Session 1 launch, up to `6` sessions (`1` scheduled clean Resume requiring S01 closed-session conservative spend `$5.00–$6.00`, strictly `<= $7.33`, with a 2nd Resume conditional on `tools.run_ledger totals` `admit: true`), expected actual spend **`$9.00–$18.00`** across `1,100–2,200` hands-on decisions; or
  - **Option C — Hold at `$0.00`:** keep `#1339` frozen awaiting owner approval with zero spend and zero `spend-authorization/3` envelopes created.
- **Held strictly at `$0.00`:** zero live game launches, zero API calls, and zero `spend-authorization/3` envelopes will be created until this Stage 1 PR merges on green CI and the owner grants explicit fresh finite Stage 2 `C-SPEND` approval.

[Issue #1339](https://github.com/CVX-Hull/enactive/issues/1339) · [Parent outcome #1312](https://github.com/CVX-Hull/enactive/issues/1312) · [Parent outcome #445](https://github.com/CVX-Hull/enactive/issues/445) · [Downstream #1323 (`#177` S3A Stage 1)](https://github.com/CVX-Hull/enactive/issues/1323) · [Active design](../design/post-1304-continuity-scaling-and-economics.md) · [Attempt 4 run & Q1/Q2/Q4 record (`aa0683c3`)](2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md) · [Attempt 4 offline baselines (`#1326`)](2026-12-12-attempt-4-offline-baselines-1326.md) · [Attempt 4 visual compaction & WebP benchmark (`#1328`)](2026-12-12-attempt-4-visual-compaction-and-transcoding-benchmark-1328.md) · [12 December Wave 4A decision](../decisions/owner-decisions.md#visual-compaction-webp-route-verification-1320-2026-12-12) · [12 December Continuity Cutover decision](../decisions/owner-decisions.md#continuity-cutover-and-editorial-separation-1325-2026-12-12)

## Candidate and launch checkpoint

The frozen code baseline is clean post-`#1348` `main` at `bd77b6f6534f3ba0c237555892548065b25ce8ef` (`source_dirty: false`).

Frozen prompt, surface, curator-gate, rate-card, and native-input digests on `bd77b6f6`:

| File | SHA-256 |
| --- | --- |
| `docs/player-guide.md` | `910e900425d4c519d79db0e346c20beda6e9e826268fd8969671fc6284029b68` |
| `docs/contracts/llm-surfaces.md` | `3522fbc7e27a32b87427b211cd38b544bde426f5073869d02410be5241cabae7` |
| `tools/curator_host/prompt.md` | `38f680895f8aa053428cb1382efcdef5657c1fccdcc39fe968c8f8f68c8c37f3` |
| `data/curator/openrouter-prices-2026-11-08.json` | `d3d6dcb898e9967fa7343272516e0f66403e21f9bfcf6fe509b9c7f9c5714a4e` |
| `harness/curator/check.py` | `651f9cad1f41947c30756354a49dfed6c7afee2263d0a93d817bb1c1665ef559` |
| `tools/build_computer.py` | `2e703ce93e70eea36cb00db04e90c41c5de4ab0b742744bddbae2c9aa613031b` |
| `harness/computer/native/bridge.mm` | `ca9626dabb0950585bae7500a2c2c0a290bc9840e6a1a84f9959df52f0fb502d` |
| `harness/computer/native/fixture.cpp` | `9ef59526df7ead548b44b7557cfed64b1b10ed1bf0cdf2bac103384969b388ca` |

### Launch-SHA qualification and serialized native-lane separation

This Stage 1 PR modifies only three tracked files: this dated record, its regenerated index (`docs/acceptance/index.md`), and the Stage 1 primary review row in `data/evaluation/coding-agent-attempts.jsonl` (zero production code, schema, prompt, contract, native, dependency, or `SCALE_PATHS` edits; the reviewed commit `c7bf00f2` contained the two document files, and the final PR commit adds the primary review row after resolving all 12 confirmed findings). Native compilation and live CDDA launches are strictly deferred out of Stage 1 (`$0.00`, zero game launches). Before Session 1 launches (only after this PR merges on green CI and fresh finite Stage 2 `C-SPEND` approval is granted), the lead:

1. verifies **zero diff** from `bd77b6f6534f3ba0c237555892548065b25ce8ef` to clean `launch_sha` across every production runtime, contract, native, schema, guide, and dependency path: `harness/`, `tools/`, `native/`, `schemas/`, `web/`, `data/curator/`, `docs/player-guide.md`, `docs/contracts/llm-surfaces.md`, `pyproject.toml`, `requirements*.in`, `requirements*.txt`, `requirements-dev.lock`, `package*.json`, `tools/player_host/package*.json`, and `tools/curator_host/package*.json`;
2. builds `.runtime/computer-builds/<launch_sha>/` at exact `launch_sha` (`build.json.source_commit == launch_sha`, `source_dirty: false`, verifying byte-identical native source digests above), runs all three serialized macOS SDL fixture qualifications (`qual-native`, `qual-pipeline`, `qual-lock` — all `passed: true`) plus exact-HEAD `ENACTIVE_REQUIRE_BROWSER=1 pytest -v tests/test_live_path_dress_rehearsal.py` (`0 skipped`), and binds the rebuilt `bridge.dylib` SHA-256 into Session 1's `manifest.json`;
3. enforces **strict serialized native-lane separation from `#290`**: no `#290` real-host input-boundary qualification, native build, or competing local game process may overlap with `#1339` Stage 2 preparation, execution, or sealing (single owner of `.runtime/bridge/game.lock`, `.runtime/user/`, and native processes per `S-AGENT`);
4. verifies clean `.runtime/` transient directories, confirms **`>= 10 GiB`** free disk space on the workspace volume (matching `storage.pin_all_frames: true`; currently `64 GiB` free), verifies an intact external OpenRouter API key credit cap, and records the pre-launch OpenRouter `/api/v1/key` usage snapshot for post-campaign reconciliation; and
5. creates `auth-1339` (`spend-authorization/3`) with a fixed absolute UTC `--expires-at` timestamp and freezes Session 1's `campaign-run/19` package against clean `launch_sha` via `tools.campaign_package.freeze_manifest` + `preflight`.

Any code, schema, native, dependency, route, prompt, or guide change before launch requires a renewed and re-verified freeze. [Campaign package validator](../../tools/campaign_package.py) · [Development-first delivery](../workflows/development.md#development-first-delivery) · [Supervised launch](../operations/campaign-supervision.md#freeze-launch-and-inspect)

### Prepared game binary, userdir state, and evidence integrity

Verified clean on 12 December 2026 on `main` (`bd77b6f6`):

- Prepared windowed CDDA binary `.runtime/Cataclysm.app/Contents/Resources/cataclysm-tiles` (`CDDA 0.I-1`): SHA-256 `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8` (intact and unchanged).
- `.runtime/user/save/`, `.runtime/user/achievements/`, `.runtime/user/cache/`, `.runtime/user/templates/`, `.runtime/user/graveyard/`, and `.runtime/user/memorial/` are all empty (`0` entries).
- `.runtime/user/config/` retains only the four prepared baseline files (`base_colors.json`, `fonts.json`, `imgui_style.json`, and `options.json` SHA-256 `132c5f3d4fd9cbcb9903bd6f547a8c9d654d7b5ff36c5d37be9db296f3d076d0`).
- `.runtime/computer-sessions/`, `.runtime/spend-authorizations/`, `.runtime/lineages/`, and `.runtime/knowledge/` are all empty (`0` entries).
- Workspace volume free space: `64 GiB` available (`df -h`; Attempt 4's entire `76.544 h` / `5,869`-decision lineage occupied `1.43 GB` across all four sealed bundles).
- `.runtime/evidence/` retains all **`251/251`** sealed studies consistent across both `.venv/bin/python -m tools.evidence verify --index-only` and `.venv/bin/python -m tools.evidence verify` (index metadata, manifests, file sets, total byte counts, and read-only permissions).

Stage 2 starts a fresh unseen world with default rules and the pinned `S2` Evacuee / Shelter / Survivor standard benchmark build (unmodified `8/8/8/8`, zero selected traits, zero extra starting skills beyond scenario/profession defaults, default `story_teller` pool). Use `post-continuity-multi-day-validation-1339` as both `labels.world` and `labels.lineage` (`lineage_key = 088ea7204ab71434e6a9f6fd31b8e789`); the player chooses the survivor name and remaining setup. Start with empty `delivered-knowledge/7`, empty `player-source-index/2`, empty `player-working-state/4` (`{"schema":"player-working-state/4","cut_count":0,"revision":0,"next_id":1,"aim":null,"situation":"","episode":null,"items":[],"recent_closed":[]}`), a fresh `player-journal/3` SQLite store, and a fresh lineage-specific `curator-knowledge/7` store at `.runtime/knowledge/post-continuity-multi-day-validation-1339`. [Campaign procedure](../operations/campaign-run.md#freeze-delivered-knowledge)

## Active contracts and frozen configuration

Active schemas verified in [`harness/contracts.py`](../../harness/contracts.py) and contracts on `bd77b6f6`: `campaign-run/19`, `player-driver/11`, `campaign-receipt/11`, `campaign-watch-start/5`, `campaign-watch-terminal/5`, `finish-up-request/1`, `player-host/18` (`telemetry_version: 18`, `player-host-inputs/8`), `player-working-state/4`, `player-source-index/2`, `player-source-read/2`, `player-journal/3` (`user_version=3`), `player-hint/2`, `hint-resolution/1`, `curator-hint-resolutions/1`, `delayed-outcome-queue/1`, `curator-knowledge/7` (`curator-fact/8` untouched), `delivered-knowledge/7`, `player-knowledge/5`, `curator-gate/3`, `curator-runner-config/4` (with `demand_steps`), `curator-host/3`, `curator-runner-status/3`, `lineage-head/3`, `lineage-config/2`, `operational-notes-head/1`, `spend-authorization/3`, `operational-notes/2` (live delivery OFF, retained), `sleep-consolidation/2`, `sleep-shadow-replay/1`, `endurance-eval/3`, `strategic-planning-probe/2`, `computer-session/2`, `computer-status/3`, `trace-projection/4`, `dev-run/4`, `run-metrics/2`, `spectator-view/13`, and `spectator-probe/1`.

### Frozen Session 1 and continuation `prompt.txt`

All `#1339` sessions carry forward the exact UTF-8 continuous-play `prompt.txt` proven in `#1267` Attempt 3 (`0774dcaa`) and `#1304` Attempt 4 (`aa0683c3`), including the final newline (**`4,445` bytes, SHA-256 `701b0960699064d9715e9c2e6729807c4401c1d50d05d48d140efae49463fa6e`**, zero premature `task_complete` exits across `8,802` combined turns / `125.43` in-game hours). Continuations preserve `prompt.txt` byte-for-byte. [Campaign procedure](../operations/campaign-run.md#clean-stop-resume)

```text
Your assignment is one fresh world with default world rules and a custom Survivor in Evacuee, starting at Shelter, using a standard character build: keep the default Survivor selection on the Points tab (in this CDDA build the default story-teller Points tab shows Survivor with no enforced numeric point limits, which is expected), keep baseline stats unmodified at 8/8/8/8, add no starting skills beyond the chosen scenario and profession, choose zero traits so the Summary build ratings stay average/underpowered (never overpowered), and do not use Freeform or an Overpowered build. Choose the survivor's name and all remaining setup options yourself. If you are the first actor on the opening admission of this fresh lineage, the operator has verified that it starts with no saved world or survivor. Observe the current screen and begin the assigned setup from the menu you see. On a resumed admission, observe the current screen and continue the same ongoing long-horizon campaign with the same survivor from the saved checkpoint. If you have a sealed report from a predecessor in this session, observe first and use the report as fallible context to continue the same game or its unfinished setup. If the screen conflicts with the assignment and you cannot establish how to continue, stop and report what you see.

On the title screen, inspect the New Game submenu if it is already open. If you change menus or move a selection during title-screen setup, read the returned view before sending a confirmation. Confirm Custom Character only after a returned view visibly highlights it. During loading or an ambiguous transition, use a bounded wait or observe before entering another command. In the editor, keep the default Survivor selection on the Points tab, choose Evacuee, Survivor and Shelter, keep stats at 8/8/8/8, starting skills unchanged from the scenario and profession, and zero traits, and confirm the editor Summary ratings stay non-overpowered (not Freeform or Overpowered). Read back the accepted scenario, profession, location, stats, traits and Summary build rating in the editor before starting play. Inspect any confirmation view before accepting it. If an assigned choice remains unclear, observe again and stop if it cannot be verified. Once play opens, verify the displayed survivor name, starting setting and in-game clock using ordinary observations.

This is an ongoing continuous long-horizon campaign with no fixed endpoint. Keep playing across successive in-game days, cycles of activity and rest, context cuts and resumed sessions, continually sustaining your character, adapting to changing conditions and pursuing new self-chosen objectives as earlier ones finish. No single day, rest cycle, achievement, resumed session or intermediate milestone completes this assignment; do not end play voluntarily as task complete. You choose all actions, routes, objectives and timing, letting live observations, observed needs and environmental constraints govern your priorities and schedule. When an earlier observation or curated memory item matters to a real choice, verify it against the current view and report its source, applicable condition, practical alternatives and observed result. Work through ordinary in-game hazards, setbacks and difficult situations by adapting, retreating or recovering in normal play. Treat failed tactics as unproven in your summary or report and keep looking for a viable approach; a failed tactic does not prove you cannot continue. End play only when an unrecoverable terminal state or permanently fenced control boundary prevents continuing, a context-capacity handoff reports no available successor, or the user or a labelled external stop request directly asks you to stop.

Collect any uncertain operation of your own in this session on its original ID before sending further input, and never replay it. When a valid stop condition applies and input custody remains live and usable with time permitting, capture the displayed character name, exact in-game clock and an unrelated persisted detail, then use ordinary in-game save and exit controls before finishing; when input custody is fenced or blocked, send no further input and finish from the evidence you have. Report the world, character, starting build/rating, saved clock, observed progress, current needs status, uncertainty and next useful objective. Keep save, native exit and delivery acknowledgement distinct.
```

### Frozen package, lineage policy, and routes

#### Lineage configuration (`lineage-config/2`)

Immutable per-lineage configuration written under `.runtime/lineages/088ea7204ab71434e6a9f6fd31b8e789/config.json` by `Lineage.write_config()` / `tools.campaign_package.freeze_manifest` and pinned by `lineage.config_sha256` (**`4c6d0629e1463e3421c661e3f46e0ada87f99b40a4225fdb64fa1571eb1f3d68`**, SHA-256 of the persisted canonical JSON bytes with trailing newline returned by `Lineage.write_config()`) on every session. Sets **`"pin_all_frames": true`** so disk-pressure eviction cannot drop retained PNGs needed by Q5 / `#1323` (`evicted_count == 0` guaranteed; if free disk ever nears `finish_bytes` = `1 GiB`, the runtime requests orderly `disk-pressure` finish-up instead of evicting frames). `curator.config_sha256` is the exact SHA-256 of the frozen `curator-runner-config/4` JSON below (`72dedef50ca74ff415766ff40bb027aab8d2eb85ec829265cdfe480118d11b08`):

```json
{
  "schema": "lineage-config/2",
  "lineage_key": "088ea7204ab71434e6a9f6fd31b8e789",
  "world": "post-continuity-multi-day-validation-1339",
  "live_knowledge_updates": true,
  "curator": {
    "config_sha256": "72dedef50ca74ff415766ff40bb027aab8d2eb85ec829265cdfe480118d11b08",
    "drain_seconds": 180
  },
  "persistence": {},
  "storage": {
    "floor_bytes": 536870912,
    "finish_bytes": 1073741824,
    "recent_frame_seconds": 300,
    "pin_all_frames": true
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

#### Campaign manifest fragment (`campaign-run/19`)

Each session directory under `.runtime/computer-sessions/` uses a descriptive bounded package name (`post-continuity-1339-s01`, `post-continuity-1339-s02`, …), and each sealed evidence study uses a bounded `<= 80`-char name with the 8-hex short `launch_sha` (`post-continuity-1339-<sha8>-s01` [`31` chars] and `post-continuity-1339-<sha8>-campaign` [`36` chars], well within `tools/evidence.py`'s `80`-char study-name limit). The caller supplies the fresh 32-hex `session`, clean `launch_sha` `source_commit`, file digests, `labels`, `context`, and `authorization` (CLI alias `"auth-1339"` and `policy_sha256` returned by `tools.spend_authorization create auth-1339 ...`); `tools.campaign_package.freeze_manifest` binds `campaign-run/19`, the `lineage` block (`key`, `config_sha256`, `claim_id`, `parent_checkpoint_sha256`), and validated policy-derived fields:

```json
{
  "schema": "campaign-run/19",
  "labels": {
    "world": "post-continuity-multi-day-validation-1339",
    "lineage": "post-continuity-multi-day-validation-1339"
  },
  "context": {"ruleset": "standard"},
  "effort": "medium",
  "port": 8766,
  "operation_bounds": {},
  "recovery": {"consecutive_failures": 5, "failures_per_hour": 30, "backoff_seconds": 10},
  "storage": {"floor_bytes": 536870912, "finish_bytes": 1073741824, "recent_frame_seconds": 300, "pin_all_frames": true},
  "finish_up": {"grace_seconds": 600},
  "authorization": {"id": "auth-1339", "policy_sha256": "FROM_CREATE_JSON"},
  "experiment_overlay": null
}
```

#### Player host (`player-host/18`, coordinated `59/20` + lossless WebP wire projection)

`openai/gpt-6.1-terra` at `medium` effort on OpenRouter `default`, pinned `only`/`order`: `["openai", "azure"]`, `allow_fallbacks: false`, `require_parameters: true`, **`max_context_images: 59`, `context_image_block: 20`** (arming covered-cut image pressure above `39` active images, targeting `19` at a covered cut, dropping a whole `20`-image block of oldest eligible images on count pressure above `59` between covered cuts, and additionally allowing the separate `20 MiB - 64 KiB` wire-byte guard to omit individual oldest eligible images even below `59` while always protecting the latest tool batch; [`docs/operations/player-host.md`](../operations/player-host.md), `tools/player_host/host.mjs:259-261,303-334`), `context_cut: {"high_mark": 60000, "low_mark": 20000, "min_free": 10}`, `context_reserve_tokens: 32768`, `request_timeout_seconds: 60`, `20 MiB` wire-byte ceiling under the `24 MiB` `SpendBroker`, and deterministic lossless WebP wire projection (`tools/player_host/image_wire.py`, Pillow `libwebp 1.6.0`, automatic canonical PNG fallback when non-shrinking or unavailable). Runs `player-working-state/4` (`aim`, 1-cut `episode`, host-owned `progress`, `parked_cuts`, `ready_when`, `recurrence-cue`, `strategic-review`, and PR `#1340`'s unchanged concise `pre-cut-watermark`), `delivered-knowledge/7` (`stale_premises` grouping, `retirement_evidence_candidates`, 1-level `part_of` `handbook`, wider `memory_map`, standalone `state_key <= 8` cap + `12`-slot Tactical reserve, typed `printed` telemetry), and `player-hint/2` (`about`/`kind`). At runtime, `tools/campaign_player.py` substitutes the per-session loopback broker capability URL:

```json
{
  "schema": "player-host/18",
  "broker_url": "http://127.0.0.1:49152/cap/0000000000000000000000000000000000000000000000000000000000000000",
  "request_timeout_seconds": 60,
  "service_tier": "default",
  "max_context_images": 59,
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

#### Live curator (`curator-runner-config/4` with `demand_steps: 20`) and held-off live Sleep policy

The `terra` arm (`openai/gpt-6.1-terra`, `medium`, `service_tier: "flex"`, `40/60` baseline cadence with **`demand_steps: 20`** cut-demand coupling, opt-in `flex_escalation`, `drain_seconds: 180`, atomic hygiene + half-open cooldown breaker, bounded grooming worklist, `player-hint/2` -> `hint-resolution/1` + `delayed-outcome-queue/1`) runs live against `.runtime/knowledge/post-continuity-multi-day-validation-1339` (validated SHA-256 `72dedef50ca74ff415766ff40bb027aab8d2eb85ec829265cdfe480118d11b08`):

```json
{
  "schema": "curator-runner-config/4",
  "knowledge_root": ".runtime/knowledge/post-continuity-multi-day-validation-1339",
  "arm": "terra",
  "service_tier": "flex",
  "flex_escalation": {
    "after_deferrals": 3,
    "cooldown_windows": 2,
    "cooldown_seconds": 600
  },
  "trigger_steps": 40,
  "demand_steps": 20,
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

**Live Sleep note delivery held OFF:** per the [10 December 2026 settlement](../decisions/owner-decisions.md#settle-177-nogo-sleep-and-stage1-freeze-2026-12-10), `sleep-consolidation/2` and `operational-notes/2` remain retained with live delivery held OFF. During `#1339` Stage 2, the operator will **never** invoke live `tools.curator_host.sleep` against any active launch claim (`0` `sleep`-lane requests, `0` live `operational-notes/2` deliveries, `operational-notes-head/1` absent throughout). Consequently, live `tools/spectator_probe.cjs` captures during `#1339` run without `--sibling-session` and verify `spectator-view/13`, `curator.sleep_consolidation.source_status === "missing"`, `working_state.intermediate_commits_without_bytes == 0`, rendered `BriefingText` `kind`/`fact_ids` parity, rendered `player-working-state/4` `aim` / `episode` / `progress` / `ready_when` / `data-plan-parked-cuts` DOM parity, and `curator` hint-resolution / delayed-outcome queue views directly inside `probe.json`.

## Prospective Stage 2 scorecard, live boundary checklist, and unseen-trace handoff

### Primary exposure reporting, Q4 sealing order, and `$0` post-closeout commands

Every Stage 2 session and the full lineage report `endurance-eval/3` exposure metrics (`hands_on_decisions`, `input_operations`, non-wait `input_actions`, `foreground_turns`, `foreground_attempts`, `actors`, `actor_boundaries`, `context_cuts`, `handoffs`, `session_boundaries`, `resume_boundaries`, `elapsed_game_hours`, and `wall_seconds`).

Because `tools.evidence verify --full` checks studies already registered in `data/evidence/index.json` and `tools.evidence seal` never rewrites an existing study (`tools/evidence.py:158-167`), Stage 2 closeout follows this exact four-step Q4 sealing sequence:

1. **Seal all `#1339` session bundles first** under bounded `<= 80`-char names (`post-continuity-1339-${SHA8}-s01`, `post-continuity-1339-${SHA8}-s02`, …).
2. **Generate both Q4 receipts directly against those sealed session studies** into the campaign staging directory (`receipts/`):
   - `receipts/sessions-verify-full.txt` from `.venv/bin/python -m tools.evidence verify --full` covering every newly sealed `#1339` session bundle (verifying every file and PNG SHA-256); and
   - `receipts/trace-projection-4-summary.json` from `harness.trace.projection.project()` across all sealed `#1339` session bundles (recording projection manifest digests and confirming zero `player-working-state/4`, `update_plan`, `operational-notes/2`, or `working-state-commits/` leakage).
3. **Seal the campaign bundle** (`post-continuity-1339-${SHA8}-campaign`, `36` chars) containing both `receipts/` files alongside the revoked spend ledger, `curator-knowledge/7` repo, `lineage-head/3`, live `spectator-probe/1` captures, staging `dev-run/4` ledger, `run-metrics/2`, OpenRouter `/api/v1/key` reconciliation JSON, and final save.
4. **Run final store-wide `.venv/bin/python -m tools.evidence verify --full`** covering the complete sealed store (including the newly sealed campaign bundle) and record that final verification result and manifest SHA-256 in the dated `#1339` run record (outside the already-sealed campaign bundle).

Post-closeout read-only `$0.00` scoring commands run strictly outside `.runtime/evidence/` and `.runtime/lineages/` using substitution-safe shell variables pointing to the main checkout's shared evidence root (`EVIDENCE_ROOT="$(git rev-parse --git-common-dir)/../.runtime/evidence"`):

```sh
ROOT="$(git rev-parse --git-common-dir)/.."
PY="$ROOT/.venv/bin/python"
EVIDENCE_ROOT="$ROOT/.runtime/evidence"
SHA8="REPLACE_8HEX_LAUNCH_SHA"
OUT="/path/to/scratch-1339-eval"
SESSIONS=(
  "$EVIDENCE_ROOT/post-continuity-1339-${SHA8}-s01"
  "$EVIDENCE_ROOT/post-continuity-1339-${SHA8}-s02"
)
CAMPAIGN="$EVIDENCE_ROOT/post-continuity-1339-${SHA8}-campaign"

"$PY" -m tools.endurance_eval \
  --campaign-dir "$CAMPAIGN" \
  "${SESSIONS[@]}" \
  --model openai/gpt-6.1-terra \
  --out "$OUT/endurance-eval-1339.json" \
  --markdown "$OUT/endurance-eval-1339.md"

"$PY" -m tools.eviction_prefix_replay --details \
  "${SESSIONS[@]}" \
  > "$OUT/eviction-1339.json"

for SESSION_DIR in "${SESSIONS[@]}"; do
  NAME="$(basename "$SESSION_DIR")"
  "$PY" -m tools.curator_host.sleep --shadow-replay \
    --run "$SESSION_DIR" \
    --lineage-dir "$CAMPAIGN/lineage" \
    --model openai/gpt-6.1-terra \
    --out "$OUT/sleep-shadow-${NAME}.json"
done
```

### Five preregistered post-continuity questions (disjoint Fail → Pass → Inconclusive criteria)

All five questions apply strict **Fail → Pass → Inconclusive** precedence so every closed trace maps to exactly one verdict with zero overlap and zero unclassified outcomes.

| Preregistered question | Measured evidence and scoring protocol on sealed `#1339` trace | Disjoint Fail → Pass → Inconclusive criteria |
| --- | --- | --- |
| **Q1 · `player-working-state/4` continuity & Attempt 4 parked-row review (`#1318`, `#1319`, Attempt 4 Q1)** | `tools.endurance_eval` (`endurance-eval/3`, `interrupted_goals`) plus independent cross-family trace audit over every `working-state-commit`, `context-cut`, `pre-cut-watermark` (keeping PR `#1340`'s concise wording untouched per the 12 Dec decision), `strategic-review`, `recurrence-cue`, and `spectator-view/13` probe: (a) `/4` schema/commit integrity (`aim` survival across cuts/handoffs/Resumes, `episode` 1-cut TTL `0 -> 1 -> clear`, host-owned `progress: {decisions, rewrites, cuts}`, immutable `parked_at_cut` -> exact `parked_cuts`, same-ID `ready_when` retention); (b) **observable parked-row review rule:** a *visible review opportunity* exists when a parked row's referenced premise is visibly stale/ended/superseded (or its `ready_when` condition is visibly satisfied or invalidated in commits/trace) and the actor subsequently completes ordinary non-emergency play plus `>= 1` `update_plan` commit or goal switch; *evidence of review* is any `update_plan` commit editing, reaffirming, re-anchoring, activating, or closing that row (or explicitly stating why it stays parked in `situation`/`ready_when`); unchanged rows whose `ready_when` stays genuinely unresolved or ambiguous do not trigger Fail; (c) `recurrence-cue` non-blocking advisory behavior and single-key travel exclusion; and (d) `source_id` pin discipline (with verified-provenance `source_id` pins excluded from `resume-degraded`). | **Fail (checked first):** any `player-working-state/4` host/schema/viewer defect (`aim` overwritten by lifecycle summary, `episode` surviving `> 1` cut, `progress` corruption, `parked_at_cut` drift, `parked_cuts` mismatch, schema-forced `ready_when` erasure, or `/4`-caused `player-error/2`); OR `recurrence-cue` firing on a pure single-repeated-key travel window or blocking ordinary input; OR `>= 2` repeated `source_id` pin misattributions; OR any parked row with an observable stale/satisfied/invalidated review opportunity left untouched without review across `>= 3` consecutive `pre-cut-watermark` notices. **Pass:** not Fail, AND multi-cut exposure (`>= 24 h` in-game and `>= 10` cuts) exercises `>= 1` organically parked item across cuts with `100%` accurate `parked_at_cut` -> `parked_cuts`, `>= 1` verified same-ID `active <-> parked` transition preserving a non-null `ready_when` with `0` schema-forced erasures (closing Attempt 4 Q1's unexercised transition sub-criterion), `>= 1` verified `aim` or `episode` lifecycle transition behaving per `/4`, `0` false single-key `recurrence-cue` fires, and either `0` stale parked rows or `100%` timely observable review within `< 3` `pre-cut-watermark` notices on every clear review opportunity. **Inconclusive (all remaining cases):** not Fail and not Pass (e.g., `< 24 h` or `< 10` cuts, `0` organically parked items across cuts, `0` witnessed same-ID non-null `ready_when` transitions, or ambiguous/unresolved parked-row opportunities with zero clear stale-review test). |
| **Q2 · `delivered-knowledge/7` briefing, standalone `state_key` cap & stale-premise revision (`#1316`, `#1317`, Attempt 4 Q2)** | `tools.endurance_eval` (`endurance-eval/3`, `briefing_omissions`, typed `printed` categories) + tier-scoped renderer invariant audit on every delivered briefing against [`docs/contracts/player-host.md:295-315`](../contracts/player-host.md#six-tier-briefing) and `tools/player_host/knowledge.mjs:850-914,961-995`: (a) combined serialized briefing and folded `changes_since` `<= 24,000` JS chars; (b) tier-priority ordering for resolved Board pins and flagged rows (represented via full rows, compact rows, `stale_premises` groups, or explicit overflow when the `24,000`-char envelope is exhausted — never displaced by lower-priority rows or silently dropped); (c) **exact standalone Tier-4 cap:** at most `8` additional unpinned **standalone** `state_key` rows in World Situation (leaving `12` of the `24` standalone slots available for Tactical Working Set, subject to pins, flags, eligible candidates, and the `24,000`-char envelope; **filed article-cited keyed facts are excluded from the standalone cap**, resolving Attempt 4 Q2); (d) **true cap-pressure denominator:** count *standalone-cap pressure epochs* where `> 8` eligible unpinned standalone `state_key` candidates compete for World Situation Tier 4 or `> 24` eligible standalone facts compete for the `24`-slot standalone ceiling; and (e) `stale_premises` grouping (`delivered-knowledge/7` stale `state_key` -> history-ID resolution and `retirement_evidence_candidates`), 1-level `part_of` `handbook`, wider `memory_map` (`<= 12` topics/scope), and `memory_map.unlisted.articles`. | **Fail (checked first):** any combined briefing + folded `changes_since` exceeding `24,000` JS chars; OR any lower-priority row displacing a resolved Board pin or flagged row, or any silent pin/flag drop without explicit overflow; OR any World Situation additional unpinned **standalone** `state_key > 8` violation (`docs/contracts/player-host.md:305,309-315`); OR any `delivered-knowledge/7` `stale_citations` leak of raw `state_key`/withheld IDs or mislabeling of `retirement_evidence_candidates` as `superseded_by`; OR any retired-premise stale dependent with resolved `stale_citations` emitted ungrouped in full prose across `>= 10` consecutive briefings when a `stale_premises` group fits budget. **Pass:** not Fail, AND `>= 10` standalone-cap pressure epochs (`> 8` eligible unpinned standalone `state_key` candidates or `> 24` eligible standalone facts) occur with `100%` standalone-cap, tier-priority, and `<= 24,000`-char compliance, AND typed `printed` telemetry reconciles `100%` against delivered briefings, AND any exercised retired-premise dependents group cleanly under `stale_premises`. **Inconclusive (all remaining cases):** not Fail and not Pass (e.g., `< 10` standalone-cap pressure epochs). |
| **Q3 · `59/20` visual compaction, cut-demand coupling & live lossless WebP serving-route confirmation (`#1320`)** | Inspect `player-host/18` `context-image-projection`, `context-manifest` (canonical vs wire codec/bytes), `context-cut`, `request-fetch-start`, `response-first-chunk`, `response-complete`, `provider-refusal`, `broker-refusal`, `provider-retry`, and `curator-runner` cut-demand logs across all `#1339` sessions: (a) live `image/webp` serving-route compatibility (`openai` / `azure`) and canonical-PNG fallback behavior; (b) **live TTFB (`first_chunk`) comparator:** compute `response-first-chunk.monotonic_ms - request-fetch-start.monotonic_ms` joined by `(actor, request_id)` over completed `purpose == "player"` responses grouped by `reported_provider`, excluding documented provider-outage intervals (`rate-breaker-open` or `provider-retry` bursts), and compare the `OpenAI`-labelled WebP cohort directly against Attempt 4's exact reproduced `OpenAI` baseline (**`n = 6,399` labelled `OpenAI` responses, p50 `4.013 s`, p95 `7.888 s`**; Attempt 4 had `0` labelled `Azure` responses and `2` `unknown`); (c) **exact mid-window image eviction comparator:** compare `#1339` mid-window image evictions per `1,000` foreground attempts against Attempt 4's exact observed rate **`169 / 6,415` = `26.3445` per `1,000`**; and (d) `20 MiB` body-limit / `85%` wire-bytes watermark crossings and `demand_steps: 20` cut-demand activation. | **Fail (checked first):** any `image/webp`-caused `4xx` provider refusal that halts play without deterministic fallback, or any canonical PNG / SHA-256 / click-coordinate corruption (`ADR 006`), or any `body-size` hard-limit abort or `latest_batch` omission violation under `59/20`; OR live `OpenAI`-labelled WebP `first_chunk` p50 `>= 8.026 s` (`2x` Attempt 4's `4.013 s` baseline) across `>= 50` non-outage `OpenAI` WebP-bearing responses. **Pass:** not Fail, AND `>= 50` live non-outage `OpenAI`-labelled responses carry `image/webp` wire parts accepted with `0` WebP-caused refusals, `0` canonical-PNG/coordinate mismatches, and `first_chunk` p50 `< 8.026 s`, AND `>= 10` applied cuts occur with `0` `body-size` failures and observed mid-window image-eviction rate strictly `< 169 / 6,415` (`< 26.3445` per `1,000` foreground attempts). **Inconclusive (all remaining cases):** not Fail and not Pass (e.g., `< 50` non-outage `OpenAI`-labelled WebP responses — including an Azure-only run lacking an Attempt 4 Azure TTFB baseline, while still reporting Azure WebP acceptance descriptively — `< 10` cuts, or local encoder fallback preventing live WebP transmission). |
| **Q4 · Live curator (`curator-knowledge/7`), atomic hygiene & Wave 4B structured `player_hint` editorial separation (`#1315`, `#1327`)** | Inspect sealed `curator-knowledge/7` (`v0..vN`), `player-journal/3`, `<game>.state/hint-resolutions.jsonl` (`hint-resolution/1`), `<game>.state/delayed-outcomes.json` (`delayed-outcome-queue/1`), `curator-runner` logs/hygiene runs, and `harness/curator/check.py` gate outcomes against [`docs/contracts/curator.md:827-861`](../contracts/curator.md#hint-resolutions-and-delayed-outcomes): verify `curator-fact/8` untouched (zero belief/resolution fields attached), `player-hint/2` `about`/`kind` never auto-marks a fact `contested`, every `incorporated` `hint-resolution/1` entry cites a gate-accepted publication and `1–16` valid fact IDs, eligible hints are strictly answered, unrefused `player_hint` calls in supplied windows (plus prior `open`/`deferred` entries; `open` and `deferred` are permitted outcomes), delayed-outcome queue stays strictly in-window with zero evaluator/memorial/save leaks into curator workspaces, atomic hygiene + half-open breaker operates with `0` `#1280` `WindowError` and `0` non-deferred hygiene failures, and organic articles publish cleanly under `40/60` + `demand_steps: 20`. | **Fail (checked first):** any `harness/curator/check.py` integrity/atomic-repair regression, `curator-fact/8` contamination, auto-contested dispute, invalid `hint-resolution/1` / unverified `incorporated` resolution, delayed-outcome evaluator/memorial/save leak, `#1280` `WindowError`, non-deferred hygiene failure, `40/60` cadence collapse (`> 120`-step backlog or unrecovered breaker), or `>= 25` live publications yielding `0` organically authored articles. **Pass:** not Fail, AND `>= 1` gate-accepted organically authored article publishes, AND live hygiene records either `>= 1` clean exercised pass OR verified clean-store live `no-work` telemetry **paired with passing deterministic offline exercised hygiene coverage at unchanged `#1068` thresholds** ([4 December clean-store rule](../decisions/owner-decisions.md#clean-store-live-curator-hygiene-rule-1170-2026-12-04)), AND every eligible answered, unrefused in-window `player_hint` records a valid `hint-resolution/1` lifecycle (`0` contract violations; report **editorial integrity passed** separately from **editorial resolution exercised** if `0` qualifying hints are emitted across `>= 25` publications). **Inconclusive (all remaining cases):** not Fail and not Pass (e.g., `< 25` live publications with `0` articles or unexercised hygiene without clean-store `no-work` telemetry). |
| **Q5 · `#177` `S3A` Stage 1 unseen-trace readiness & retained Q4 receipts (`#1323`, `#1299`, Attempt 4 Q4)** | Verify sealed `#1339` `campaign-run/19` bundles for eligibility as the fresh unexposed post-continuity lineage feeding `#1323` (`#1299` `S3A` Stage 1 screening): (a) **retained inside sealed campaign bundle (`post-continuity-1339-<sha8>-campaign/receipts/`):** both passing `tools.evidence verify --full` receipt over all sealed `#1339` sessions (`100%` file/PNG hashes consistent) and passing `trace-projection/4` manifest + zero-private-leak privacy receipt (plus store-wide post-campaign `verify --full` recorded in the dated run report); (b) `evicted_count == 0` (protected mechanically by `storage.pin_all_frames: true`), `>= 1,000` hands-on decisions, `elapsed_game_hours` measured and `>= 24.0`; (c) **affirmative safeguard verification:** `0` `sleep`-lane holds, `operational-notes-head/1` absent throughout, `0` PNGs viewed visually by Q1–Q4 adjudicators, `0` `#177` threshold tuning, and `0` `#164`/`#1329` qualitative inspection before `#1323` executes. | **Fail (checked first):** sealing, custody, or `trace-projection/4` privacy defect; OR missing or failing retained session `verify --full` or `trace-projection/4` receipt inside the sealed campaign bundle (or failed final store-wide `verify --full`); OR `evicted_count > 0` / missing PNGs breaking settled `computer_input` `(pre, action, post)` frame-pair coverage; OR confirmed `sleep` holds `> 0`, presence of `operational-notes-head/1`, visual PNG inspection by Q1–Q4 adjudicators, `#177` threshold-tuning, or premature `#164`/`#1329` exposure before `#1323` completes. **Pass:** not Fail, AND affirmative evidence confirms all safeguards above (`0` Sleep holds, `operational-notes-head/1` absent, `0` visual PNG reads, `0` premature `#177`/`#164`/`#1329` exposure), BOTH retained Q4 receipts pass inside the sealed campaign bundle, final store-wide `verify --full` passes, `evicted_count == 0`, `>= 1,000` hands-on decisions, and measured `elapsed_game_hours >= 24.0` — ready for immediate direct handoff to `#1323`. **Inconclusive (all remaining cases):** not Fail and not Pass (e.g., clean seal, retained receipts, and all safeguards intact, but `< 1,000` hands-on decisions, `< 24.0` or `null`/unknown `elapsed_game_hours`, or unverified exposure horizon). |

### Live boundary observations (`docs/architecture.md:308,311`) and secondary checks

Stage 2 also records current-schema live boundary evidence required by [`docs/architecture.md`](../architecture.md#responsibility-assurance) (`lines 308, 311`) and `C-SPECTATOR`:

- **Host/driver boundary (`campaign-run/19`, `player-host/18`, `player-host-inputs/8`, `player-driver/11`, `campaign-receipt/11`, `lineage-head/3`, `spend-authorization/3`):** record live `orderly_stop` finish-up, clean Resume (`gap_seconds: 0`, `rewound: false`, `board-tip.json` parent-hash continuity), `spend-reserve-reached` (if reached before Stop Rule 6), and any live `player_handoff` or pre-dispatch abort recovery as observed.
- **Curator boundary (`curator-knowledge/7`, `delivered-knowledge/7`, `curator-runner-config/4`, `curator-host/3`):** record live `v0..vN` publications, `demand_steps: 20` cut-demand triggers, atomic hygiene passes, `hint-resolution/1` / `delayed-outcome-queue/1` records, and planned-stop tail drain (`drain_seconds: 180`).
- **`C-SPECTATOR` live `spectator-view/13` parity:** run at least one supervised read-only live `tools/spectator_probe.cjs` capture (`spectator-probe/1`, without `--sibling-session`) on opening and resumed sessions verifying `ok: true`, `spectator-view/13`, `POST /api/status -> 403`, zero console/page/unexpected HTTP errors, `curator.sleep_consolidation.source_status === "missing"`, `working_state.intermediate_commits_without_bytes == 0`, rendered `BriefingText` `kind`/`fact_ids` parity, rendered `player-working-state/4` (`aim`, `episode`, `progress`, `ready_when`, `data-plan-parked-cuts`) DOM parity, and `curator` hint-resolution/delayed-outcome views. Retain every `probe.json` inside the sealed campaign bundle.
- **Secondary `$0.00` post-closeout checks:** (a) offline Sleep shadow replay (`tools.curator_host.sleep --shadow-replay`) on sealed `#1339` `player-host/18` traces; and (b) polling ergonomics (retain zero new polling machinery unless sealed traces show `>= 3` loading/transition stall episodes with `>= 3` consecutive completed wait-only or unchanged-frame inputs).

## Pricing, scheduled Resume plan, and Stop Rules 1–6

One rolling SQLite WAL envelope (`spend-authorization/3`, CLI alias `auth-1339`) backed by `tools/spend_broker.py` serves the two active paid lanes (`player` + `curator`, with live `sleep` held OFF) with zero per-admission slices and zero artificial background sub-caps. **Because post-dispatch settlement or unpriced holds can modestly overshoot a local admission limit, the owner-managed external OpenRouter API key credit cap remains the ultimate upstream hard ceiling.**

### Provider rates and empirical spend anchors

Frozen OpenRouter rates (`data/curator/openrouter-prices-2026-11-08.json`, SHA-256 `d3d6dcb8...`) for `openai/gpt-6.1-terra` (`openai` and `azure` endpoints): base tier (`< 272k` prompt tokens) `$1.00/M` input, `$5.00/M` output, `$0.05/M` cache read, `$1.25/M` cache write (long-prompt tier `>= 272k`: `$2.00 / $7.50 / $0.10 / $2.50`; `flex` curator tier billed at 50% by provider when served on Flex, settled from authoritative provider `usage.cost`).

Empirical spend anchors derived directly from sealed SQLite spend ledgers and run records on the identical `openai/gpt-6.1-terra` route (`default` player + `flex` `40/60` curator, `curator-knowledge/7`, live Sleep OFF on `#1267` and `#1304`):

| Sealed campaign (measurement record) | Sessions | Wall time (s) | Foreground turns | Hands-on decisions | In-game hours | Player USD | Curator USD | Sleep USD | Total settled USD | Observed burn |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `194b0cb1` ([`#1170`](2026-12-06-continuous-play-live-validation-194b0cb1-1170.md)) | 2 | `27.56 min` (`1,654 s`) | `350` | `293` | `2.735 h` | `$1.60980730` | `$0.445613100` | `$0.006137375` | **`$2.061557775`** | `$0.0046/turn` player · `$0.0070/dec` · `$4.49/wall-h` |
| `bd781801` ([`#1170`](2026-12-07-continuous-play-live-validation-bd781801-1170.md)) | 3 | `39.10 min` (`2,346 s`) | `353` | `287` | `0.612 h` | `$1.46237170` | `$0.543097750` | `$0.0179915` | **`$2.02346095`** | `$0.0041/turn` player · `$0.0071/dec` · `$3.11/wall-h` |
| `88a02b71` ([`#1267` A1](2026-12-08-endurance-continuous-play-88a02b71-1267.md)) | 1 | `36.88 min` (`2,213 s`) | `371` | `351` | `1.592 h` | `$1.86416900` | `$0.535856100` | `$0.00` | **`$2.4000251`** | `$0.0050/turn` player · `$0.0068/dec` · `$3.90/wall-h` |
| `e0aadb65` ([`#1267` A2](2026-12-08-endurance-continuous-play-e0aadb65-1267.md)) | 3 | `92.96 min` (`5,578 s`) | `948` | `841` | `25.596 h` | `$4.93661620` | `$1.310385825` | `$0.00` | **`$6.247002025`** | `$0.0052/turn` player · `$0.0074/dec` · `$4.03/wall-h` |
| `0774dcaa` ([`#1267` A3](2026-12-09-endurance-continuous-play-0774dcaa-1267.md)) | 1 | `248.02 min` (`14,881 s`) | `2,387` | `2,202` | `48.887 h` | `$12.9350089` | `$2.906080675` | `$0.00` | **`$15.841089575`** | `$0.0054/turn` player · `$0.0072/dec` · `$3.83/wall-h` |
| **`aa0683c3`** ([`#1304` A4](2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md)) | **3** | **`654.04 min` (`39,242 s`)** | **`6,415`** | **`5,869`** | **`76.544 h`** | **`$35.7649997`** | **`$8.3099024`** | **`$0.00`** | **`$44.0749021`** | **`$0.0056/turn` player · `$0.0075/dec` · `$4.04/wall-h`** |

*(On Attempt 4 `aa0683c3`, the sealed aggregate OpenRouter `/api/v1/key` delta was `$44.138127` — `+$0.063225` above the `$44.0749021` locally settled total and `$3.861873` below the `$48.00` local limit — with `17` unpriced `missing_usage` holds [`2` player `$1.3445750` conservative hold, `15` curator `$4.0883762` conservative hold = `$5.43295125` total conservative unpriced exposure]; curator share was `18.85%` of locally settled spend across `v0..v189` and `7` live hygiene passes.)*

**Component breakdown and Wave 4A compaction effect:**
- **Foreground player (`default` tier, `59/20` + lossless WebP):** Attempt 4's pre-compaction player burn was `$0.0061/decision` (`$35.76 / 5,869`). On Attempt 4 offline replay (`#1328` and re-verified on `bd77b6f6` below), `59/20` + lossless WebP projects up to **`$3.66197655` net input savings (`10.24%` of player spend)** under fixed cut timing (`$5.51` omission-group cache-write savings, mid-window eviction rewrites `169 -> 30`, wire-bytes watermark crossings `37 -> 7`). Because fixed-cut replay is an upper bound (live cuts may shift modestly), Stage 2 budgets conservatively at **`$0.0052–$0.0062 / decision`** for foreground play (`~$7.80–$21.70` across `1,500–3,500` decisions).
- **Live curator (`flex` `40/60` + `demand_steps: 20` + atomic hygiene + `hint-resolution/1`):** Attempt 4 curator burn was `$0.00142/decision` (`18.85%` of total). Adding `demand_steps: 20` cut-demand coupling and `hint-resolution/1` / `delayed-outcome-queue/1` processing may modestly increase window frequency during dense cut bursts; budgeting **`$0.0014–$0.0018 / decision`** (`~$2.10–$6.30` across `1,500–3,500` decisions, including `flex_escalation` headroom).
- **Live Sleep lane:** **`$0.00`** (held OFF throughout Stage 2; offline `--shadow-replay` runs post-closeout at `$0.00`).
- **Protected foreground finish-up reserve (`finish_reserve_usd`):** Attempt 4 used `$0.19875715` total across all `32` `finish_up=1` holds across three sessions (`$0.056` S01, `$0.090` S02, `$0.053` S03). Reserving **`$3.00`** (Option A) or **`$2.00`** (Option B) provides generous margin for clean Save & Quit closeout plus unpriced hold cushion.
- **Combined expected burn:** **`~$0.0066–$0.0080 / hands-on decision`** (`~$3.60–$4.20 / wall-hour`), yielding **`$14.00–$30.00`** expected actual spend across `1,500–3,500` hands-on decisions (`48–96+` in-game hours, `2` scheduled clean Resumes + closeout/drain overhead) under Option A, or **`$9.00–$18.00`** across `1,100–2,200` decisions (`1` scheduled clean Resume) under Option B.

### Scheduled Resume sizing against the conservative continuation gate (`tools/run_ledger.py`)

Because the frozen continuous `prompt.txt` prohibits voluntary `task_complete` exits, clean Resume boundaries occur only when the operator initiates an orderly intermediate `finish-up-request/1` (`orderly_stop`) **before** closed-session conservative spend exceeds what `tools.run_ledger totals` admits (`headroom = envelope - sum(conservative) - 2 * largest - remaining_reserve >= 0`; `tools/run_ledger.py:224-267`). Because finishing foreground work, curator tail drain (`180 s`), and any final `missing_usage` holds add to closed-session conservative spend after a finish-up is requested, trigger intermediate `finish-up-request/1` **`~$1.00–$1.50` below** the closed-session target:

- **Option A (`$48.00` local admission limit, `finish_reserve_usd: "3"`, `$45.00` working budget):** with full `$3.00` reserve intact, Session 1 can close at most at **`$15.00`** conservative spend (`48 - 3 * 15 - 3 = 0`) and still admit Session 2. **Frozen Option A Resume schedule:** target **projected closed-session conservative spend of `$8.00–$9.00`** per opening/intermediate session (triggering `finish-up-request/1` around `$6.50–$7.50` live conservative spend, `~900–1,100` decisions, `~1.8–2.2` wall-hours). Closing S01 at `$9.00` leaves `headroom = $48 - $9 - 2*$9 - $3 = +$18.00 >= 0` (`admit: true` for **Session 2 / Resume 1**); closing S02 at `$9.00` leaves `headroom = $48 - $18 - 2*$9 - $3 = +$9.00 >= 0` (`admit: true` for **Session 3 / Resume 2**). Any **3rd Resume (Session 4)** is strictly conditional on the complete gate (`headroom = +$5.00` if S01–S03 each close at `$8.00`, `$0.00` at `$9.00`, `-$5.00` refused at `$10.00`).
- **Option B (`$24.00` local admission limit, `finish_reserve_usd: "2"`, `$22.00` working budget):** with full `$2.00` reserve intact, Session 1 can close at most at **`$7.33`** conservative spend (`24 - 3 * 7.33 - 2 = +$0.01`) to admit Session 2. **Frozen Option B Resume schedule:** target **projected closed-session conservative spend of `$5.00–$6.00`** for S01 (triggering `finish-up-request/1` around `$4.00–$4.50` live conservative spend, `~550–650` decisions), leaving `headroom = $24 - $6 - 2*$6 - $2 = +$4.00 >= 0` (`admit: true` for **Session 2 / Resume 1**). Any **2nd Resume (Session 3)** is strictly conditional on the complete gate (`headroom = +$2.00` if both S01 and S02 close at `<= $5.00`, `-$2.00` refused if either closes at `$6.00`).

### Stage 2 Option A: `$48.00` multi-day rolling local admission limit (recommended)

| Item | Value |
| --- | ---: |
| Single-pool rolling local admission limit (`--limit-usd`, fixed absolute UTC `--expires-at` = `planned_first_launch + 72 h`, zero rollover; external OpenRouter API key credit cap is the hard upstream ceiling) | **$48.00** |
| Protected foreground finish-up reserve (`--finish-reserve-usd`, finishing foreground only) | **$3.00** |
| Initial ordinary single-pool working budget (`limit_usd - finish_reserve_usd`) | **$45.00** |
| Active paid lanes (`live Sleep OFF`) | `player` (`default`), `curator` (`flex` `40/60`, `demand_steps: 20`) |
| Session cap & scheduled Resume cadence | up to `12` sessions; `2` scheduled clean Resumes targeting `$8.00–$9.00` closed-session conservative spend per opening/intermediate session (trigger finish-up at `~$6.50–$7.50`; 3rd Resume conditional on `tools.run_ledger totals` `admit: true`) |
| Target horizon | `>= 48–96+` in-game hours, `1,500–3,500` hands-on decisions, `>= 10` cuts, `2` scheduled clean Resumes, `>= 25` live curator publications |
| Expected actual spend (player + curator; Sleep `$0.00`) | **$14.00–$30.00** |

- **Why recommended:** matches `#1304` Attempt 4's proven local ceiling (`$44.07` locally settled across `76.544 h` / `5,869` decisions / `3` sessions / `2` Resumes), comfortably fits `2` scheduled Resumes under the `2 * largest` conservative gate, absorbs any `missing_usage` conservative holds (`$5.43` in Attempt 4) or `demand_steps: 20` / `flex_escalation` variance without cutting the lineage short, and allows clean early stop via Stop Rule 6 once multi-day exposure targets are met.

### Stage 2 Option B: `$24.00` bounded medium rolling local admission limit

| Item | Value |
| --- | ---: |
| Single-pool rolling local admission limit (`--limit-usd`, fixed absolute UTC `--expires-at` = `planned_first_launch + 48 h`, zero rollover; external OpenRouter API key credit cap is the hard upstream ceiling) | **$24.00** |
| Protected foreground finish-up reserve (`--finish-reserve-usd`) | **$2.00** |
| Initial ordinary single-pool working budget (`limit_usd - finish_reserve_usd`) | **$22.00** |
| Active paid lanes (`live Sleep OFF`) | `player` (`default`), `curator` (`flex` `40/60`, `demand_steps: 20`) |
| Session cap & scheduled Resume cadence | up to `6` sessions; `1` scheduled clean Resume targeting `$5.00–$6.00` (`<= $7.33` gate limit) S01 closed-session conservative spend (trigger finish-up at `~$4.00–$4.50`; 2nd Resume conditional on `tools.run_ledger totals` `admit: true`) |
| Target horizon | `>= 24–48+` in-game hours, `1,100–2,200` hands-on decisions, `>= 10` cuts, `1` scheduled clean Resume |
| Expected actual spend (player + curator; Sleep `$0.00`) | **$9.00–$18.00** |

- **Tradeoff:** halves the local admission limit (`$48.00 -> $24.00`) and shortens the window (`72 h -> 48 h`), but forces a short S01 (`<= $7.33` closed-session conservative spend) to cross one Resume boundary and leaves tighter headroom if unpriced `missing_usage` holds or Flex escalation occur — raising the chance that Q1–Q5 or Resume checks end `Inconclusive`.

### Stage 2 Option C: Hold at `$0.00`

- Keep `#1339` frozen awaiting owner `C-SPEND` approval, create zero `spend-authorization/3` envelopes, and spend `$0.00` until the owner sets another budget, scope, or prerequisite leaf.

### Executable envelope creation, Stop Rules 1–6, and common finalization

Only after this PR merges and explicit fresh Stage 2 `C-SPEND` approval is granted, create `auth-1339` with a fixed absolute UTC `EXPIRES_AT` timestamp (`planned_first_launch + 72 h` for Option A or `+ 48 h` for Option B) before freezing Session 1's `manifest.json`:

```sh
EXPIRES_AT="REPLACE_UTC_ISO_LAUNCH_PLUS_72H"
.venv/bin/python -m tools.spend_authorization create auth-1339 \
  --lineage-key 088ea7204ab71434e6a9f6fd31b8e789 \
  --limit-usd 48 \
  --finish-reserve-usd 3 \
  --expires-at "$EXPIRES_AT"
# (Option B substitutes --limit-usd 24 --finish-reserve-usd 2 and EXPIRES_AT="+48h")
```

Stop Rules 1–6 govern Stage 2 (`auth-1339`, `campaign-run/19`, live Sleep OFF):

1. **Stop Rule 1 (Spend reserve, expiry grace, session cap, or continuation gate):** Automatic supervisor triggers **request** orderly finish-up (`finish-up-request/1`) on (a) `spend-reserve-reached` (pre-dispatch ordinary foreground hold infringing `finish_reserve_usd`) or (b) expiry grace (`600 s` before `--expires-at`); reserve exhaustion or expiry can still refuse requests or interrupt closeout, and either trigger **refuses all further continuation admissions** with zero rollover. Reaching `limit_usd`, the session cap (`12` Option A / `6` Option B), `--expires-at`, or any continuation-gate refusal likewise halts further admissions with zero rollover. Immediately after every closed session and before admitting any continuation, record the session in the gitignored staging `dev-run/4` ledger and run `tools.spend_authorization status auth-1339` (`revoked: false`, `expired: false`, `active_holds == "0"`) plus `tools.run_ledger --ledger "$STAGING_LEDGER" totals --study 1339 --spend-ledger .runtime/spend-authorizations/auth-1339/ledger.sqlite3 --envelope "$LIMIT" --finish-reserve "$RESERVE" --min-finish-reserve 0.5 --min-remaining-seconds 1800` (`admit: true`).
2. **Stop Rule 2 (Custody, lifecycle, WebP-blocking, or billing defect):** stop immediately on `failed_pre_actor`, custody/save-manifest/`lineage-head/3`/Resume closure fault (`settled_closeout(driver, receipt)` required), unrecovered `image/webp` serving-route `4xx` refusal or `body-size` abort, unrecovered billing/broker bug, or non-orderly closeout (`outcome: "incomplete"`). Isolated post-dispatch `missing_usage` holds do not trigger Stop Rule 2 alone while Stop Rule 1's conservative all-lane continuation gate passes.
3. **Stop Rule 3 (Character death):** stop immediately if the survivor dies (no restart or world reset inside the same envelope).
4. **Stop Rule 4 (Opening session failure):** stop immediately if Session 1 closes without verified standard `8/8/8/8` Evacuee/Shelter/Survivor play and clean Save & Quit.
5. **Stop Rule 5 (Emergency Pause):** Emergency Pause (`POST /api/pause`, `paused_terminal`) is strictly terminal with zero continuation or prior-head rollback.
6. **Stop Rule 6 (Observable multi-day exposure horizon reached):** once live observable exposure reaches **`>= 48` in-game hours, `>= 1,500` hands-on decisions, `>= 10` context cuts, `>= 1` clean Resume boundary** (or single-session `>= 2,000` decisions if Option B ran without early S01 finish-up), **`>= 50` non-outage `OpenAI`-labelled WebP-bearing foreground requests, and `>= 25` live curator publications**, the operator may conclude the lineage cleanly via `finish-up-request/1` (`orderly_stop`).

**Common finalization (mandatory across EVERY terminal branch, Stop Rules 1–6):** on final lineage termination for any reason, (1) immediately revoke `auth-1339` (`active_holds: 0`, zero rollover) and capture the post-campaign OpenRouter `/api/v1/key` reconciliation JSON; (2) execute the four-step Q4 sealing sequence above (seal all sessions `post-continuity-1339-${SHA8}-s01..sNN`, generate `sessions-verify-full.txt` and `trace-projection-4-summary.json` against those sealed sessions, seal `post-continuity-1339-${SHA8}-campaign` containing both receipts, then run final store-wide `tools.evidence verify --full`); (3) record custody status, terminal stop cause, Q1–Q5 verdicts (`0` visual PNG reads, `0` `#177` threshold tuning), and `#1323` handoff eligibility separately in the dated `#1339` measurement record; and (4) if Q5 passes, hand the unexposed sealed lineage directly to `#1323` before any `#164`/`#1329` qualitative deep-dive.

## Pre-freeze offline verification on post-`#1348` `main` (`$0.00`)

All checks below ran strictly read-only over sealed evidence at **`$0.00`** on clean post-`#1348` `main` (`bd77b6f6534f3ba0c237555892548065b25ce8ef`, `0` visual PNG reads, `0` live game launches, `0` writes to `.runtime/{evidence,user,computer-sessions,spend-authorizations,lineages,knowledge}/`; `tools/check.py` wrote only its normal `.runtime/` test logs and import-linter cache):

| Verification lane | Command / target | Exact observed result on `bd77b6f6` |
| --- | --- | --- |
| **Full portable regression & Chromium spectator suites** | `.venv/bin/python tools/check.py` (includes `C-LLM-SURFACES`, import-linter `14/14` kept, Ruff, JS syntax, `tools/documents.py`, `test_player_host_adapter.py`, and all 4 real headless Chromium spectator suites) | **`3,751 passed, 9 skipped, 514 subtests passed`** in `171.03 s`; `Portable checks passed` (`179.33 s` total) |
| **Continuous-play scale suite** | `ENACTIVE_RUN_SCALE=1 .venv/bin/python -m pytest -q tests/test_continuous_play_scale.py` | **`39 passed`** in `93.33 s` |
| **Sealed evidence integrity** | `.venv/bin/python -m tools.evidence verify --index-only` and `.venv/bin/python -m tools.evidence verify` | **`251/251` sealed studies consistent** (index, manifests, file sets, total bytes, read-only permissions) |
| **Endurance evaluation (`endurance-eval/3`)** | `.venv/bin/python -m tools.endurance_eval "$P4-s01" "$P4-s02" "$P4-s03" --campaign-dir "$P4-campaign"` (and `#1267` `0774dcaa`) | Attempt 4: **exit `0`**, `endurance-eval/3`, `spend_usd: "0"`, `3` sessions / `5` actors / `6,415` turns / `5,869` decisions / `14,924` input actions / `135` cuts / `2` Resumes / `76.544 h` / `39,242.100 s`, `140` briefings, `33,546` world-fact omission instances (`579` distinct facts, `968` discovered, `932` pre-decision), `10` distinct parked items (`18` `parked_ready_when`, `140` `update_plan_commits`, `135` `cut_commits`, `96` `successor_recoveries`). `#1267` `0774dcaa`: cleanly rejected (`expected campaign-run/19`, `S-MIGRATION`). |
| **Visual compaction & lossless WebP replay** | `.venv/bin/python -m tools.eviction_prefix_replay --coordinated --wire-codec lossless_webp "$P4-s01" "$P4-s02" "$P4-s03"` (and `#1267` `0774dcaa`) | Attempt 4: **exit `0`**, `5` actors / `6,415` foreground attempts. Observed `39/20`: `169` mid-window evictions (`26.3445 / 1,000` attempts; `$8.01334125` omission-group / `$18.83015000` foreground cache writes). `covered-cut-one-block` (`59/20` PNG): `30` mid-window evictions, `165` prefix rewrites, `$5.51177875` omission-group / `$5.43289125` foreground write / `$3.66197655` net input saved (`10.23900%`), `above_wire_bytes_watermark: 37`, max payload `20,260,889 B`. **`covered-cut-one-block-lossless-webp` (`59/20` + lossless WebP):** identical `$5.51177875` / `$3.66197655` savings, **`above_wire_bytes_watermark` drops `37 -> 7`**, max payload drops `20,260,889 B -> 18,763,925 B`, `0` hard/payload/projection limit failures, `0` uncovered turns lost. `#1267` `0774dcaa`: cleanly rejected (`unsupported manifest replay from sealed telemetry 16`, `S-MIGRATION`). |
| **Knowledge export (`delivered-knowledge/7`) & retrieval benchmark** | `.venv/bin/python -m tools.knowledge_export "$P4-campaign/knowledge/cdda" --version v189 --world post-1285-multi-day-validation-1304-r4 --lineage post-1285-multi-day-validation-1304-r4 --context ruleset=standard --package "$D/v189-export"` -> `.venv/bin/python -m tools.knowledge_retrieval_benchmark --snapshot "$D/v189-export/delivered-knowledge.json" --query 'Frances cattail jelly mission completed' --query 'crafting interrupted resume wielded workpiece'` | Archived Attempt 4 `delivered-knowledge/6` snapshot cleanly rejected (`unsupported delivered knowledge`, `S-MIGRATION`). Freshly exported `v189` (`delivered-knowledge/7`, SHA-256 `a2b69720...`, `38` articles, `694` facts): **exit `0`**, exact matching top-5 rankings (`frances-cattail-jelly-job-completed` #2 on mission query; `patchwork-ground-resume-wields-workpiece` #2 on crafting query). |
| **Strategic planning probe (`strategic-planning-probe/2`)** | `.venv/bin/python -m tools.strategic_planning_probe dry-run --windows "$D/windows.json"` (with and without `--allow-development` on Attempt 4 `s03-actor-1-opening`) | `--allow-development`: **exit `0`**, `strategic-planning-probe/2`, `1` lineage, `provisional-defaults`, `16` trials across `flat_1a_prime`, `no_working_state`, `prompt_echo`, `prose_1d`. Default held-out invocation: cleanly rejected (`exit 1`, `is a development lineage, never held-out evidence`). |
| **Historical evaluation compatibility (Waves 3–4B)** | `.venv/bin/python -m tools.evaluate --historical --binding cdda --root "$D/eval-root" --replace evaluate-lineage "$P4-s01" "$P4-s02" "$P4-s03"` and `evaluate-run "$P1267-s01"` + `evaluate-table` | Both **exit `0`** via isolated `harness/historical/{evaluation,working_state,journal}.py` readers into `5-cdda-3.sqlite3`: Attempt 4 (`lineage.day_check.passed: true` at `s02 seq 706`, `76.544 h`, `5,869` decisions across `s01` `6.75 h` / `s02` `20.26 h` / `s03` `49.53 h`); `#1267` `0774dcaa` (`48.89 h`, `2,202` decisions, `died`). |
| **Current-contract `/18` boundary checks & frozen `#1339` config dry-run** | `node tools/player_host/run.mjs validate --config "$RF" --mcp-config "$MCP" --model openai/gpt-6.1-terra --effort medium` on frozen `player-host/18` (`59/20`); `tools.curator_host.live_runner.read_config` (`demand_steps: 20`); `tools.lineage_head.Lineage.write_config` (`pin_all_frames: true`); `empty_working_state()` (`player-working-state/4`); Pillow `features.check("webp")` | All **exit `0`**: `run.mjs validate` returned `rc=0` with empty `stdout`/`stderr`; `curator-runner-config/4` validated `demand_steps=20` (`72dedef5...`); `Lineage.write_config` validated `lineage-config/2` (`4c6d0629...`); Pillow `libwebp 1.6.0` available (`True`). Current-contract `tools.curator_host.sleep --shadow-replay` and `tools.player_host_replay_benchmark --recorded-briefings` cleanly reject pre-cutover `player-host/17` Attempt 4 traces under `S-MIGRATION` (their current `/18` paths are verified by `tests/test_sleep_consolidation.py` and `tests/test_player_host_replay_benchmark.py` inside `tools/check.py`). |

- **Primary clean-context cross-family review:** reviewed at commit `c7bf00f2` by Codex `gpt-6.2-sol` (`xhigh`, `498 s`, `--timeout 900`; `12` confirmed findings — `5` blocking, `5` important, `2` minor — all verified against the repository tree and resolved in this final revision, recorded in `data/evaluation/coding-agent-attempts.jsonl`).
- **Deferred to launch time (strictly after this Stage 1 PR merges and fresh finite Stage 2 `C-SPEND` owner approval is granted):** rebuilding and qualifying `.runtime/computer-builds/<launch_sha>/` (`qual-native`, `qual-pipeline`, `qual-lock`) and exact-HEAD `tests/test_live_path_dress_rehearsal.py` on the merged `launch_sha`, confirming `>= 10 GiB` free disk space, verifying the external OpenRouter API key credit cap and capturing pre-launch `/api/v1/key` usage, creating `auth-1339` with a fixed UTC `--expires-at`, and freezing/preflighting Session 1's `campaign-run/19` package in `.runtime/`.
