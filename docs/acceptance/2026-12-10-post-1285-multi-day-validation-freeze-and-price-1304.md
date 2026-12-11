---
owner: lead
status: historical
kind: measurement
date: '2026-12-10'
scope: 'Stage 1 $0.00 offline post-#1285 multi-day validation freeze, qualification, and pricing (#1304, parent #445) on clean main 6efd0e16 (working-state/3, briefing state_key cap + BM25 tactical reserve, curator article worked examples, live Sleep held OFF, exact-HEAD SDL qual-native/pipeline/lock + Dress Rehearsal 6/6, offline contract dry-runs, four preregistered questions, scheduled Resume plan, and finite Stage 2 C-SPEND options $48/$24/$0)'
---

# Post-`#1285` multi-day validation Stage 1 freeze and pricing (#1304)

## At a glance

- **Strictly `$0.00` spent:** zero paid API calls, zero live CDDA launches, zero `spend-authorization/3` envelopes created, and zero code, schema, or `SCALE_PATHS` edits. On clean `main` (`6efd0e1665a122de270ff5338d5339553a600653`, `source_dirty: false`), Stage 1 verified the compiled macOS SDL adapter (`qual-native`, `qual-pipeline`, `qual-lock` all `passed: true`), the exact-HEAD `$0` Live-Path Dress Rehearsal (`6 passed, 0 skipped` in `29.38 s`), offline dry-runs of `endurance-eval/3`, `strategic-planning-probe/2`, `sleep-shadow-replay/1`, and `campaign_package` (`freeze_manifest` + `preflight` against `campaign-run/19`, `lineage-config/2`, `player-host/17`, `curator-runner-config/4`), and `tools.evidence verify` across all `241/241` sealed studies.
- **Post-`#1267` stack under test on `6efd0e16`:**
  - `#1281` ([PR `#1282`](https://github.com/CVX-Hull/enactive/pull/1282), `5d113e0c`: single-actor cut carries & retained `source_id` premises) and `#1280` ([PR `#1283`](https://github.com/CVX-Hull/enactive/pull/1283), `a2f2a0ad`: live curator hygiene omits pre-slice citations, resolving the `0774dcaa` `v28`/`v32` `WindowError` aborts).
  - Outcome `#1285` Wave 1: `#1288` ([PR `#1293`](https://github.com/CVX-Hull/enactive/pull/1293), `0e592d81`: `C-LLM-SURFACES` `source_id` provenance-only wording + `pre-cut-watermark` parked-row review), `#1286` ([PR `#1294`](https://github.com/CVX-Hull/enactive/pull/1294), `2c342fe2`: World Situation additional unpinned `state_key` cap of `8` + `12`-slot Tactical reserve), `#1289` ([PR `#1295`](https://github.com/CVX-Hull/enactive/pull/1295), `b8140d72`: strategic planning boundary design), and `#1287` ([PR `#1296`](https://github.com/CVX-Hull/enactive/pull/1296), `2266ec3c`: durable procedure-article worked example in `tools/curator_host/prompt.md`).
  - Outcome `#1285` Wave 2: `#1291` ([PR `#1297`](https://github.com/CVX-Hull/enactive/pull/1297), `a59eb947`: targeted current world-article composition cue and worked example alongside `harness/curator/check.py` atomic repair) and `#1290` ([PR `#1298`](https://github.com/CVX-Hull/enactive/pull/1298), `991fbe69`: coordinated cutover to `player-working-state/3` [`parked_at_cut` → `parked_cuts`, status-neutral `ready_when` with same-ID retention, `stop_when` removed], `player-host/17`, `campaign-run/19`, `endurance-eval/3`, `strategic-planning-probe/2`, and `spectator-view/11`).
  - Parallel `#177` discoveries `#1299` ([PR `#1302`](https://github.com/CVX-Hull/enactive/pull/1302), `e3ade879`) and `#1300` ([PR `#1303`](https://github.com/CVX-Hull/enactive/pull/1303), `7076088e`) closed at `$0.00`, settled on 10 December 2026 ([PR `#1305`](https://github.com/CVX-Hull/enactive/pull/1305), `6efd0e16`: maintain `#177` No-Go pending `#1299` `S3A`, retain Sleep with live delivery OFF, authorize this `$0.00` `#1304` Stage 1 freeze).
- **Frozen runtime posture:** fresh unseen lineage `post-1285-multi-day-validation-1304` (`lineage_key = 91e746247e6ed5cb3db6cd508f9fb3de`) using the carried-forward `prompt.txt` (`701b0960...`, `4,445` bytes: pinned CDDA Evacuee/Shelter/Survivor setup + player-directed `P-GENERALITY` continuous play with no fixed endpoint), **live Sleep held OFF** (`player` + `curator` paid lanes only), and a scheduled intermediate operator `finish-up-request/1` priced to pass the conservative continuation gate so clean Resume is explicitly exercised.
- **Single remaining owner `C-SPEND` decision:** choose the finite Stage 2 single-pool `spend-authorization/3` envelope (`auth-1304`, zero rollover, active lanes `player` + `curator`, live Sleep OFF):
  - **Option A — `$48.00` multi-day rolling envelope (recommended):** `finish_reserve_usd: "3"`, `72 h` UTC window from planned Session 1 launch, up to `12` sessions (scheduled intermediate finish-ups at `$8.00–$10.00` conservative spend so `2–3` clean Resumes pass `tools.run_ledger totals`), expected actual spend **`$14.00–$28.00`**; or
  - **Option B — `$24.00` bounded medium rolling envelope:** `finish_reserve_usd: "2"`, `48 h` UTC window from planned Session 1 launch, up to `6` sessions (requires Session 1 finish-up at `<= $7.33` — target `$5.00–$6.00` — to pass the conservative gate for `1` clean Resume; otherwise single-session only), expected actual spend **`$8.00–$18.00`**; or
  - **Option C — Hold at `$0.00`:** keep `#1304` frozen in `Ready` / `decision-needed` with zero spend.
- **Held strictly at `$0.00`:** no live launch and no `spend-authorization/3` envelope will be created until this Stage 1 PR merges on green CI and the owner grants explicit fresh finite Stage 2 `C-SPEND` approval.

[Issue #1304](https://github.com/CVX-Hull/enactive/issues/1304) · [Parent outcome #445](https://github.com/CVX-Hull/enactive/issues/445) · [10 December 2026 settlement](../decisions/owner-decisions.md#settle-177-nogo-sleep-and-stage1-freeze-2026-12-10) · [Post-`#1267` grooming & `#1285` wave plan](../decisions/owner-decisions.md#post-1267-grooming-1285-wave-plan-and-177-next-2026-12-09) · [`#1267` Attempt 3 measurement (`0774dcaa`)](2026-12-09-endurance-continuous-play-0774dcaa-1267.md) · [`#1286` briefing cap & world-article replay](2026-12-09-briefing-ranking-state-key-cap-and-world-article-replay-1286.md) · [`#1299` capability-slots & `S3A` boundary note](../design/program-capability-slots-and-catalog-boundary.md) · [Measurement tools contract](../contracts/measurement-tools.md#endurance-evaluation-endurance-eval3) · [Run-ledger contract](../contracts/run-ledger.md#conservative-continuation)

## Candidate and launch checkpoint

The frozen code baseline is clean `main` at `6efd0e1665a122de270ff5338d5339553a600653` (`source_dirty: false`).

Frozen prompt, surface, and rate-card digests on `6efd0e16`:

| File | SHA-256 |
| --- | --- |
| `docs/player-guide.md` | `43f697a59d5fdfa7fc4aff3572b65ebe00148b4a34ad950d94ef06bcd81c6be1` |
| `docs/contracts/llm-surfaces.md` | `deba85be146fd460e03b636295601cec24da054aa8244820887c1ebae6c6642f` |
| `tools/curator_host/prompt.md` | `1099d629e6227639bd3a2e978425362ef71e36f602fae8cbd30f892ee1d8358e` |
| `data/curator/openrouter-prices-2026-11-08.json` | `d3d6dcb898e9967fa7343272516e0f66403e21f9bfcf6fe509b9c7f9c5714a4e` |

### Launch-SHA qualification

This Stage 1 PR touches only this dated record, its regenerated index (`docs/acceptance/index.md`), and the Stage 1 primary document review row in `data/evaluation/coding-agent-attempts.jsonl` (zero code, schema, prompt, contract, dependency, or `SCALE_PATHS` edits). Before Session 1 launches (only after this PR merges on green CI and fresh finite Stage 2 `C-SPEND` approval is granted), the lead:

1. verifies **zero diff** from `6efd0e1665a122de270ff5338d5339553a600653` to clean `launch_sha` across every production runtime, contract, native, schema, guide, and dependency input: `harness/`, `tools/`, `native/`, `schemas/`, `web/`, `data/curator/`, `docs/player-guide.md`, `docs/contracts/llm-surfaces.md`, `pyproject.toml`, `requirements*.in`, `requirements*.txt`, `requirements-dev.lock`, `package*.json`, `tools/player_host/package*.json`, and `tools/curator_host/package*.json`;
2. builds `.runtime/computer-builds/<launch_sha>/` at exact `launch_sha` (verifying byte-identical native inputs and `build.json.source_commit == launch_sha`), **re-runs all three serialized SDL fixture qualifications (`qual-native`, `qual-pipeline`, `qual-lock`) against the rebuilt `<launch_sha>` binaries** (because `bridge.dylib` embeds its SHA-specific output path as its Mach-O install name, observed via `otool -D`), and binds the rebuilt `bridge.dylib` SHA-256 into the Session 1 launch package;
3. verifies clean `.runtime/` transient directories and an intact external OpenRouter API key credit cap; and
4. creates `auth-1304` with a fixed absolute UTC `--expires-at` timestamp and freezes the Session 1 `campaign-run/19` package against clean `launch_sha` via `tools.campaign_package.freeze_manifest` + `preflight`.

Any code, schema, native, dependency, route, prompt, or guide change before launch requires a renewed and re-verified freeze. [Campaign package validator](../../tools/campaign_package.py) · [Development-first delivery](../workflows/development.md#development-first-delivery) · [Supervised launch](../operations/campaign-supervision.md#freeze-launch-and-inspect)

### Prepared game binary and compiled SDL adapter on `6efd0e16`

The prepared windowed CDDA binary `.runtime/Cataclysm.app/Contents/Resources/cataclysm-tiles` (`CDDA 0.I-1`) has SHA-256 `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8` (intact and unchanged).

The macOS SDL adapter built cleanly at `.runtime/computer-builds/6efd0e1665a122de270ff5338d5339553a600653/` (`build.json` `schema: "computer-build/1"`, `source_dirty: false`, SHA-256 `853e2f1b1d78fa9f70501f15da203dc483fdcc9c222a48ef6203e30050b39901`). All three native inputs remain byte-identical to `9cc4a55f` / `f84be8d6` (`tools/build_computer.py` `2e703ce93e70eea36cb00db04e90c41c5de4ab0b742744bddbae2c9aa613031b`, `harness/computer/native/bridge.mm` `ca9626dabb0950585bae7500a2c2c0a290bc9840e6a1a84f9959df52f0fb502d`, `harness/computer/native/fixture.cpp` `9ef59526df7ead548b44b7557cfed64b1b10ed1bf0cdf2bac103384969b388ca`), and all three serialized macOS SDL fixture qualifications passed on exact `6efd0e16`:

| Artifact | SHA-256 | Scope and result |
| --- | --- | --- |
| `build.json` | `853e2f1b1d78fa9f70501f15da203dc483fdcc9c222a48ef6203e30050b39901` | `computer-build/1`, clean `6efd0e1665a122de270ff5338d5339553a600653`, `source_dirty: false` |
| `bridge.dylib` | `d10cd29fe8ffb83a102e1046d9eb3a635df4d1a708000960e33da85b36633d4a` | Compiled macOS SDL2 adapter |
| `fixture` | `bd1ad2e6a9928a84123378b9d88b76a98fa79a2598ab35d8e85ca7beece57877` | Compiled SDL2 qualification fixture |
| `qual-native/check.json` | `56742faf5aacd84c44413265698bbe8f14e037b98f4a882912643f9af18788fe` | `passed: true` (actual independent SDL; synthetic unowned takeover, not real human/game qualification) |
| `qual-pipeline/check.json` | `61f5e1f8c1c1c11e9262cd1977e8adfa9df4a7107ac5b7a6ae556a3680dc2ba8` | `passed: true`, `cleanup.native_absence_verified: true`, `cleanup.normal_native_exit_zero: true`, `store_seal.sealed: true`, `wal_bytes: 0` |
| `qual-lock/check.json` | `ca1f728cfec5a428eefecffa345cffb9aeaf3434d0ffe850ff21491ddef31c68` | `passed: true`, `12/12` invalid lock/socket/legacy modes refused (`normal_exit: 0`), `exclusion_retained_after_parent_and_socket_close: true`, `released_after_native_exit: true` |

[Build procedure](../setup.md#explicit-native-stages) · [Native acceptance](../operations/native-acceptance.md)

### Userdir state and evidence integrity

Verified clean on 10 December 2026 on `main` (`6efd0e16`):

- `.runtime/user/save/`, `.runtime/user/achievements/`, `.runtime/user/cache/`, `.runtime/user/templates/`, `.runtime/user/graveyard/`, and `.runtime/user/memorial/` are all empty (`0` entries).
- `.runtime/user/config/` retains only the four prepared baseline files (`base_colors.json`, `fonts.json`, `imgui_style.json`, `options.json`).
- `.runtime/computer-sessions/`, `.runtime/spend-authorizations/`, `.runtime/lineages/`, and `.runtime/knowledge/` are all empty (`0` entries).
- `.runtime/evidence/` retains all `241/241` sealed studies consistent across both `.venv/bin/python -m tools.evidence verify --index-only` (index metadata, manifests, and study-directory presence) and `.venv/bin/python -m tools.evidence verify` (per-study file sets, total byte counts, and read-only permissions).

Start a fresh unseen world with default rules and the pinned Evacuee / Shelter / Survivor benchmark build (carrying forward `#1170`/`#1267`'s pinned `S2` start: fixed Evacuee / Shelter / Survivor, unmodified `8/8/8/8`, zero selected gameplay traits, zero extra skills beyond scenario/profession defaults, default `story_teller` pool — distinct from `docs/development-runs.md`'s player-chosen-scenario `S2` label). Use `post-1285-multi-day-validation-1304` as both `labels.world` and `labels.lineage` (`lineage_key = 91e746247e6ed5cb3db6cd508f9fb3de`); the player chooses the survivor name and remaining setup. Start with empty `delivered-knowledge/6`, `player-source-index/2`, and `player-working-state/3` (`{"schema": "player-working-state/3", "cut_count": 0, "revision": 0, "next_id": 1, "situation": "", "items": [], "recent_closed": []}`), and a fresh lineage-specific `curator-knowledge/7` store whose `knowledge_root` is `.runtime/knowledge/post-1285-multi-day-validation-1304`. [Campaign procedure](../operations/campaign-run.md#freeze-delivered-knowledge)

## Active contracts and frozen configuration

Active schemas on `6efd0e16`: `campaign-run/19`, `player-driver/11`, `campaign-receipt/11`, `campaign-watch-start/5`, `campaign-watch-terminal/5`, `finish-up-request/1`, `player-host/17` (`telemetry_version: 17`, `player-host-inputs/8`), `player-working-state/3`, `player-source-index/2`, `curator-knowledge/7` (`curator-fact/8`), `delivered-knowledge/6`, `curator-gate/3`, `curator-runner-config/4`, `curator-host/3`, `curator-runner-status/3`, `lineage-head/3`, `lineage-config/2`, `operational-notes-head/1`, `spend-authorization/3`, `operational-notes/2`, `sleep-consolidation/2`, `sleep-shadow-replay/1`, `endurance-eval/3`, `strategic-planning-probe/2`, `computer-session/2`, `computer-status/3`, `trace-projection/4`, `dev-run/4`, `run-metrics/2`, `spectator-view/11`, and `spectator-probe/1`.

### Frozen Session 1 and continuation `prompt.txt`

All `#1304` sessions carry forward `#1267` Attempt 3's exact UTF-8 text below, including the final newline (**`4,445` bytes, SHA-256 `701b0960699064d9715e9c2e6729807c4401c1d50d05d48d140efae49463fa6e`**): Paragraphs 1–2 specify the CDDA-specific standard Evacuee / Shelter / Survivor setup verification, while Paragraphs 3–4 specify strictly game-general (`P-GENERALITY`), player-directed ongoing continuous play with no fixed endpoint, no voluntary `task_complete` exit, and custody-gated save/exit closeout (verified in `0774dcaa` with `0` premature `task_complete` exits across `48.887` in-game hours / `2,387` foreground turns). Continuations preserve `prompt.txt` byte-for-byte. [Campaign procedure](../operations/campaign-run.md#clean-stop-resume)

```text
Your assignment is one fresh world with default world rules and a custom Survivor in Evacuee, starting at Shelter, using a standard character build: keep the default Survivor selection on the Points tab (in this CDDA build the default story-teller Points tab shows Survivor with no enforced numeric point limits, which is expected), keep baseline stats unmodified at 8/8/8/8, add no starting skills beyond the chosen scenario and profession, choose zero traits so the Summary build ratings stay average/underpowered (never overpowered), and do not use Freeform or an Overpowered build. Choose the survivor's name and all remaining setup options yourself. If you are the first actor on the opening admission of this fresh lineage, the operator has verified that it starts with no saved world or survivor. Observe the current screen and begin the assigned setup from the menu you see. On a resumed admission, observe the current screen and continue the same ongoing long-horizon campaign with the same survivor from the saved checkpoint. If you have a sealed report from a predecessor in this session, observe first and use the report as fallible context to continue the same game or its unfinished setup. If the screen conflicts with the assignment and you cannot establish how to continue, stop and report what you see.

On the title screen, inspect the New Game submenu if it is already open. If you change menus or move a selection during title-screen setup, read the returned view before sending a confirmation. Confirm Custom Character only after a returned view visibly highlights it. During loading or an ambiguous transition, use a bounded wait or observe before entering another command. In the editor, keep the default Survivor selection on the Points tab, choose Evacuee, Survivor and Shelter, keep stats at 8/8/8/8, starting skills unchanged from the scenario and profession, and zero traits, and confirm the editor Summary ratings stay non-overpowered (not Freeform or Overpowered). Read back the accepted scenario, profession, location, stats, traits and Summary build rating in the editor before starting play. Inspect any confirmation view before accepting it. If an assigned choice remains unclear, observe again and stop if it cannot be verified. Once play opens, verify the displayed survivor name, starting setting and in-game clock using ordinary observations.

This is an ongoing continuous long-horizon campaign with no fixed endpoint. Keep playing across successive in-game days, cycles of activity and rest, context cuts and resumed sessions, continually sustaining your character, adapting to changing conditions and pursuing new self-chosen objectives as earlier ones finish. No single day, rest cycle, achievement, resumed session or intermediate milestone completes this assignment; do not end play voluntarily as task complete. You choose all actions, routes, objectives and timing, letting live observations, observed needs and environmental constraints govern your priorities and schedule. When an earlier observation or curated memory item matters to a real choice, verify it against the current view and report its source, applicable condition, practical alternatives and observed result. Work through ordinary in-game hazards, setbacks and difficult situations by adapting, retreating or recovering in normal play. Treat failed tactics as unproven in your summary or report and keep looking for a viable approach; a failed tactic does not prove you cannot continue. End play only when an unrecoverable terminal state or permanently fenced control boundary prevents continuing, a context-capacity handoff reports no available successor, or the user or a labelled external stop request directly asks you to stop.

Collect any uncertain operation of your own in this session on its original ID before sending further input, and never replay it. When a valid stop condition applies and input custody remains live and usable with time permitting, capture the displayed character name, exact in-game clock and an unrelated persisted detail, then use ordinary in-game save and exit controls before finishing; when input custody is fenced or blocked, send no further input and finish from the evidence you have. Report the world, character, starting build/rating, saved clock, observed progress, current needs status, uncertainty and next useful objective. Keep save, native exit and delivery acknowledgement distinct.
```

### Frozen package, lineage policy, and routes

#### Lineage configuration (`lineage-config/2`)

Immutable per-lineage configuration written under `.runtime/lineages/91e746247e6ed5cb3db6cd508f9fb3de/config.json` by `tools.campaign_package.freeze_manifest` and pinned by `lineage.config_sha256` (`1ed9bdebb117b5d1f12210bb15daa746198ddcfa3c8cc1ac55e30131e5a2b84d`) on every session (`curator.config_sha256` is the exact SHA-256 of the frozen `curator-runner-config/4` JSON below: `0ccc7cdf30ca23b971f2a9bd309ae5ec302cd6a5ad6811a212415abfd1889385`):

```json
{
  "schema": "lineage-config/2",
  "lineage_key": "91e746247e6ed5cb3db6cd508f9fb3de",
  "world": "post-1285-multi-day-validation-1304",
  "live_knowledge_updates": true,
  "curator": {
    "config_sha256": "0ccc7cdf30ca23b971f2a9bd309ae5ec302cd6a5ad6811a212415abfd1889385",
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

#### Campaign manifest fragment (`campaign-run/19`)

Each session directory under `.runtime/computer-sessions/` uses a descriptive bounded package name (`post-1285-multi-day-validation-1304-s01`, `post-1285-multi-day-validation-1304-s02`, …). The caller supplies the fresh 32-hex `session`, clean `launch_sha` `source_commit`, file digests, `labels`, `context`, and `authorization` (CLI alias `"auth-1304"` and `policy_sha256` returned by `tools.spend_authorization create auth-1304 ...`); `tools.campaign_package.freeze_manifest` binds `campaign-run/19`, the `lineage` block (`key`, `config_sha256`, `claim_id`, `parent_checkpoint_sha256`), and validated policy-derived fields:

```json
{
  "schema": "campaign-run/19",
  "labels": {
    "world": "post-1285-multi-day-validation-1304",
    "lineage": "post-1285-multi-day-validation-1304"
  },
  "context": {"ruleset": "standard"},
  "effort": "medium",
  "port": 8766,
  "operation_bounds": {},
  "recovery": {"consecutive_failures": 5, "failures_per_hour": 30, "backoff_seconds": 10},
  "storage": {"floor_bytes": 536870912, "finish_bytes": 1073741824, "recent_frame_seconds": 300, "pin_all_frames": false},
  "finish_up": {"grace_seconds": 600},
  "authorization": {"id": "auth-1304", "policy_sha256": "FROM_CREATE_JSON"},
  "experiment_overlay": null
}
```

#### Player host (`player-host/17`)

`openai/gpt-6.1-terra` at `medium` effort on OpenRouter `default`, pinned `only`/`order`: `["openai", "azure"]`, `allow_fallbacks: false`, `require_parameters: true`, `max_context_images: 39`, `context_image_block: 20`, `context_cut: {"high_mark": 60000, "low_mark": 20000, "min_free": 10}`, `context_reserve_tokens: 32768`, `request_timeout_seconds: 60`, and `20 MiB` wire-byte budget under the `24 MiB` `SpendBroker`. Runs `player-working-state/3` (`parked_at_cut` → `parked_cuts`, status-neutral `ready_when` with same-ID preservation, `stop_when` removed), `#1286`'s World Situation additional unpinned `state_key` cap (`8`) + `12`-slot Tactical reserve, and `#1288`'s `pre-cut-watermark` parked-row review wording. At runtime, `tools/campaign_player.py` substitutes the per-session supervisor loopback broker capability URL:

```json
{
  "schema": "player-host/17",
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

#### Live curator (`curator-runner-config/4`) and held-off live Sleep policy

The `terra` arm (`openai/gpt-6.1-terra`, `medium`, `service_tier: "flex"`, `40/60` cadence, tuned hygiene including `#1280`'s pre-slice citation omission fix, opt-in `flex_escalation`, `drain_seconds: 180`) runs live against `.runtime/knowledge/post-1285-multi-day-validation-1304` with `#1287`/`#1291`'s worked durable procedure-article and targeted current world-article examples in `tools/curator_host/prompt.md` (`1099d629...`) alongside `harness/curator/check.py` atomic world-article repair (validated SHA-256 `0ccc7cdf30ca23b971f2a9bd309ae5ec302cd6a5ad6811a212415abfd1889385`):

```json
{
  "schema": "curator-runner-config/4",
  "knowledge_root": ".runtime/knowledge/post-1285-multi-day-validation-1304",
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

**Live Sleep note delivery held OFF:** per the [10 December 2026 settlement](../decisions/owner-decisions.md#settle-177-nogo-sleep-and-stage1-freeze-2026-12-10), `sleep-consolidation/2` and `operational-notes/2` remain retained with live delivery held OFF. During `#1304` Stage 2, the operator will **never** invoke live `tools.curator_host.sleep` against any active launch claim (`0` `sleep`-lane requests, `0` live `operational-notes/2` deliveries, `operational-notes-head/1` absent throughout). Consequently, live `tools/spectator_probe.cjs` captures during `#1304` run without `--sibling-session` and are paired with explicit read-only parity checks confirming `spectator-view/11`, `curator.sleep_consolidation.source_status === "missing"`, `working_state.intermediate_commits_without_bytes == 0`, rendered `BriefingText` `kind`/`fact_ids` parity against `/api/view/run/<session>/knowledge` and host `knowledge-delivery` events, and rendered `player-working-state/3` `parked_cuts`/`ready_when` parity against `/api/view/run/<session>/working-state` and `/api/view/run/<session>/working-state/events` matched to committed bytes and `working-state-commit` events.

## Preregistered post-`#1285` evaluation questions, metrics, and decision criteria

### Primary exposure reporting and `$0` offline scoring commands

Every session and the full lineage report `endurance-eval/3` exposure metrics (`hands_on_decisions`, `input_operations`, non-wait `input_actions`, `foreground_turns`, `foreground_attempts`, `actors`, `actor_boundaries`, `context_cuts`, `handoffs`, `session_boundaries`, `resume_boundaries`, `elapsed_game_hours`, and `wall_seconds`). After sealing every `#1304` session and campaign bundle (`tools.evidence verify --full`), run read-only `$0` analysis strictly outside `.runtime/evidence/` and `.runtime/lineages/`:

```sh
.venv/bin/python -m tools.endurance_eval \
  --campaign-dir .runtime/evidence/post-1285-multi-day-validation-1304-<sha>-campaign \
  .runtime/evidence/post-1285-multi-day-validation-1304-<sha>-s01 ... \
  --model openai/gpt-6.1-terra \
  --out /path/to/endurance-eval-1304.json \
  --markdown /path/to/endurance-eval-1304.md

.venv/bin/python -m tools.curator_host.sleep --shadow-replay \
  --run .runtime/evidence/post-1285-multi-day-validation-1304-<sha>-sNN \
  --lineage-dir .runtime/evidence/post-1285-multi-day-validation-1304-<sha>-campaign/lineage \
  --model openai/gpt-6.1-terra \
  --out /path/to/sleep-shadow-sNN.json
```

### Four preregistered post-`#1285` questions and disjoint Pass / Fail / Inconclusive criteria

All four questions apply strict **Fail → Pass → Inconclusive** precedence so every closed trace maps to exactly one verdict with zero overlap and zero unclassified outcomes.

| Preregistered question | Measured evidence and scoring protocol on sealed `#1304` trace | Disjoint Fail → Pass → Inconclusive criteria |
| --- | --- | --- |
| **1. `player-working-state/3` continuity (`#1288` / `#1290`)** | `tools.endurance_eval` (`endurance-eval/3`, `interrupted_goals`) plus independent cross-family trace audit over every `working-state-commit` snapshot, `context-cut`, `pre-cut-watermark`, and `spectator-view/11` projection: (a) host-stamped `parked_at_cut` immutability across cuts/Resumes and exact derived `parked_cuts` (`cut_count - parked_at_cut`); (b) status-neutral `ready_when` retention on same-ID `active↔parked` transitions (`0` schema-forced erasures); (c) `source_id` pin discipline (provenance/availability only, using `fact_id`/`state_key` for volatile or retrieval-relevant premises); and (d) parked-row review at `pre-cut-watermark` / cuts. | **Fail (checked first):** any `player-working-state/3` host/schema/viewer defect (`parked_at_cut` drift, `parked_cuts` mismatch, unintended `ready_when` erasure on same-ID status change, or `/3`-caused `player-error/2`); OR `>= 2` repeated `source_id` pin misattributions (attempting retrieval/wake where `docs/player-guide.md` directs `state_key`/`fact_id` pins); OR stale parked rows accumulating past `>= 3` consecutive `pre-cut-watermark` notices without review despite genuine opportunities. **Pass:** not Fail, AND multi-cut exposure (`>= 24 h` in-game and `>= 10` cuts) exercises `>= 1` organically parked item across cuts with `100%` accurate `parked_at_cut` → `parked_cuts`, `>= 1` verified same-ID `active↔parked` transition preserving `ready_when` with `0` schema-forced erasures, and `<= 1` isolated non-repeating `source_id` misunderstanding. **Inconclusive (all remaining cases):** not Fail and not Pass (e.g., `< 24 h` or `< 10` cuts, `0` organically parked items across cuts, or `0` same-ID `active↔parked` transitions — retain `/3` unchanged and inspect cause). |
| **2. Briefing ranking & omission lift (`#1286`)** | `tools.endurance_eval` (`endurance-eval/3`, `briefing_omissions`) + tier-scoped renderer invariant audit on every `> 24`-active-world-fact delivery (`100%` preservation of resolved Board pins and flagged rows; additional unpinned `state_key` rows in **World Situation** capped at `<= 8`, leaving up to `12` reserved Tactical standalone slots subject to pins, flags, eligible candidates, and the `24,000`-char budget, recognizing Tactical itself may surface keyed facts) + **matched offline replay** comparing `#1286`'s capped renderer against the uncapped `state_key` baseline on the identical sealed `#1304` snapshots (isolating ranking lift from concurrent `#1287`/`#1291` articles and `/3` working-state changes) + independent cross-family adjudication of verified decision opportunities where an omitted world fact was relevant (`D_omit` denominator = total adjudicated decision-relevant omission opportunities, split into pre-decision recoveries vs. undiscovered decision losses `L_undisc`). | **Fail (checked first):** any resolved Board pin drop, flagged-row drop, or World Situation additional unpinned `state_key > 8` violation; OR across `>= 10` overflow epochs, matched offline replay shows net regression in surfaced decision-relevant facts (uncapped baseline surfaces more than `#1286`); OR `L_undisc >= 3` verified undiscovered decision losses with `0` net positive matched-replay surfacing lift over the uncapped baseline. **Pass:** not Fail, AND `>= 10` overflow epochs (`> 24` active world facts) occur, AND either (a) matched offline replay on `#1304` snapshots demonstrates strict net positive surfacing lift (`>= 1` additional decision-relevant fact surfaced by `#1286` vs. uncapped baseline with `0` regressions on surfaced decision-relevant facts), OR (b) `D_omit >= 1` verified decision-relevant omission opportunity occurs with undiscovered decision-loss rate `L_undisc / (hands_on_decisions / 1000) <= 0.50` per `1,000` decisions (strictly below `#1267`'s `0.91` on `0774dcaa` and `1.19` on `e0aadb65`) and `0` matched-replay regression. **Inconclusive (all remaining cases):** `< 10` overflow epochs, OR `D_omit == 0` AND matched replay shows `0` delta between capped and uncapped rankings. |
| **3. Organic curator articles (`#1287` / `#1291`)** | Inspect sealed `curator-knowledge/7` across all live publications (`v0..vN`), `curator-runner` logs/hygiene runs, and `harness/curator/check.py` gate outcomes: count organically authored gate-accepted durable procedure articles and current world articles (reported as an empirical observation on this lineage vs. `#1267`'s `0/121` prior publications), check `check.py` atomic-repair/gate integrity, check `40/60` curation cadence, and check `#1280` live hygiene behavior (exercised pass or clean-store live no-work telemetry per the [4 December clean-store hygiene rule](../decisions/owner-decisions.md#clean-store-live-curator-hygiene-rule-1170-2026-12-04)). | **Fail (checked first):** any `harness/curator/check.py` integrity/atomic-repair regression; OR any `#1280`-class pre-slice hygiene `WindowError` abort; OR `40/60` cadence collapse (unrecovered failure-breaker open or `> 120`-step unexamined backlog); OR `>= 25` live publications yielding `0` organically authored gate-accepted articles. **Pass:** not Fail, AND `>= 1` gate-accepted organically authored article (durable procedure or current world article) is published across the lineage, AND live hygiene records either `>= 1` clean exercised pass or verified clean-store live `no-work` telemetry. **Inconclusive (all remaining cases):** not Fail and not Pass (e.g., `< 25` live publications with `0` articles and healthy cadence/hygiene, or `>= 1` accepted article where hygiene never reached eligibility and recorded no clean-store `no-work` telemetry). |
| **4. `#177` `S3A` Stage 1 unseen-trace readiness (`#1299`)** | Verify sealed `#1304` `campaign-run/19` bundles (`tools.evidence verify --full`, `trace-projection/4` privacy parity, `computer-session/2` SQLite + retained PNG integrity, `player-host/17` traces, and `endurance-eval/3` exposure) for trace eligibility as the fresh unseen post-freeze lineage for `#1299` `S3A` Stage 1 screening (plus read-only `#457`/`#666`/`#384`/`#336` checks). **Holdout access & pre-freeze rule:** Stage 2 Q1–Q3 adjudicators inspect only what Q1–Q3 require; `#177` screening analysts do **not** inspect or tune thresholds on `#1304` frames before freezing per-binding `S3A` thresholds in a separate preregistration. Because `"pin_all_frames": false` permits eviction below `1 GiB` free disk, check `evicted_count == 0` (`100%` retained pre/post frame-pair coverage across settled `computer_input` operations). Passing `S3A` Stage 1 later authorizes **only** a separately approved bounded exercised trial against a matched direct-play control — never an immediate `#177` cutover. | **Fail (checked first):** sealing, custody, or `trace-projection/4` privacy defect; OR `evicted_count > 0` / missing PNGs breaking settled `computer_input` `(pre, action, post)` frame-pair coverage; OR confirmed `#177` threshold-tuning contamination before `S3A` Stage 1 preregistration. **Pass:** not Fail, AND sealed trace passes `tools.evidence verify --full` with `>= 1,000` hands-on decisions, `elapsed_game_hours` available and `>= 24.0`, `evicted_count == 0` (`100%` retained input frame-pair coverage), and zero `#177` threshold-tuning exposure (trace is ready for a separate pre-frozen-threshold `S3A` Stage 1 screening pass). **Inconclusive (all remaining cases):** clean seal with `evicted_count == 0` and zero contamination, but stops below `1,000` hands-on decisions or `< 24.0` available/measured `elapsed_game_hours` (e.g., early Stop Rule 3 death). |

In parallel, carry forward two `$0` secondary checks on the sealed `#1304` trace: (a) **offline Sleep shadow replay** (`tools.curator_host.sleep --shadow-replay` + `endurance-eval/3` `difficulty_recurrence`), which becomes eligible to supply prior-epoch shadow packets across sessions if a matching recurrence and a fitting earlier closed Wake segment occur after a clean Resume boundary; and (b) **polling ergonomics** (retain zero new polling machinery unless sealed traces show `>= 3` loading/transition stall episodes with `>= 3` consecutive completed wait-only or unchanged-frame inputs).

## Pricing, scheduled Resume plan, and continuation

One rolling SQLite WAL envelope (`spend-authorization/3`, CLI alias `auth-1304`) backed by `tools/spend_broker.py` serves the two active paid lanes (`player` + `curator`, with live `sleep` held OFF) with zero per-admission slices and zero artificial background sub-caps. **The owner-managed external OpenRouter API key credit cap remains the ultimate upstream request-admission ceiling.**

### Empirical spend anchors

Derived directly from sealed SQLite spend ledgers (`auth-*.sqlite3`) and `run-metrics/2` / `receipt.json` bundles on the exact same `openai/gpt-6.1-terra` route (`default` player + `flex` `40/60` curator, `curator-knowledge/7`):

| Sealed campaign (measurement record) | Sessions | Wall time (s) | Foreground turns | Hands-on decisions | In-game hours | Player USD | Curator USD | Sleep USD | Total settled USD | Observed burn |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `194b0cb1` ([`#1170`](2026-12-06-continuous-play-live-validation-194b0cb1-1170.md)) | 2 | `27.56 min` (`1,654 s`) | `350` | `293` | `2.735 h` | `$1.60980730` | `$0.445613100` | `$0.006137375` | **`$2.061557775`** | `$0.0046/turn` player · `$0.0070/dec` · `$4.49/wall-h` |
| `bd781801` ([`#1170`](2026-12-07-continuous-play-live-validation-bd781801-1170.md)) | 3 | `39.10 min` (`2,346 s`) | `353` | `287` | `0.612 h` | `$1.46237170` | `$0.543097750` | `$0.0179915` | **`$2.02346095`** | `$0.0041/turn` player · `$0.0071/dec` · `$3.11/wall-h` |
| `88a02b71` ([`#1267` A1](2026-12-08-endurance-continuous-play-88a02b71-1267.md)) | 1 | `36.88 min` (`2,213 s`) | `371` | `351` | `1.592 h` | `$1.86416900` | `$0.535856100` | `$0.00` | **`$2.4000251`** | `$0.0050/turn` player · `$0.0068/dec` · `$3.90/wall-h` |
| `e0aadb65` ([`#1267` A2](2026-12-08-endurance-continuous-play-e0aadb65-1267.md)) | 3 | `92.96 min` (`5,578 s`) | `948` | `841` | `25.596 h` | `$4.93661620` | `$1.310385825` | `$0.00` | **`$6.247002025`** | `$0.0052/turn` player · `$0.0074/dec` · `$4.03/wall-h` |
| **`0774dcaa`** ([`#1267` A3](2026-12-09-endurance-continuous-play-0774dcaa-1267.md)) | **1** | **`248.02 min` (`14,881 s`)** | **`2,387`** | **`2,202`** | **`48.887 h`** | **`$12.9350089`** | **`$2.906080675`** | **`$0.00`** | **`$15.841089575`** | **`$0.0054/turn` player · `$0.0072/dec` · `$3.83/wall-h`** |

*(Each wall-hour rate is `total_settled_usd / (wall_seconds / 3600)`: e.g., `bd781801` = `$2.02346095 / (2346 / 3600) = $3.1051 -> $3.11/wall-h`. On `0774dcaa`, conservative broker exposure was `$16.196457075` due to two background curator `missing_usage` holds totaling `$0.3553675`.)*

Anchored on `0774dcaa` (`$0.0054/turn` player, `$0.0072/decision` all-in Sleep-OFF, `$15.84` locally settled over `48.887 h` / `2,387` turns / `2,202` decisions) and the full Sleep-OFF range (`$0.0068–$0.0074/decision`), a multi-day lineage targeting `1,500–3,500` hands-on decisions (`48–96+` in-game hours across cuts and scheduled clean Resumes, including modest headroom for `#1280` live hygiene passes and possible Flex-to-default curator escalation) has an expected actual spend of **`$14.00–$28.00`** under Option A (or **`$8.00–$18.00`** across `1,100–2,200` decisions under Option B).

### Scheduled Resume sizing against the conservative continuation gate (`tools/run_ledger.py`)

Because the frozen continuous `prompt.txt` prohibits voluntary `task_complete` exits, clean Resume boundaries occur only when the operator initiates an orderly intermediate `finish-up-request/1` (`orderly_stop`; [operator finish-up procedure](../operations/campaign-run.md#finish-up-and-external-stop)) **before** single-session conservative spend exceeds what `tools.run_ledger totals` allows (`headroom = envelope - sum(conservative) - 2 * largest - remaining_reserve >= 0`; `tools/run_ledger.py:257`):

- **Under Option A (`$48.00`, `finish_reserve_usd: "3"`, `$45.00` working budget):** with full reserve intact (`$3.00`), Session 1 can carry at most **`$15.00`** conservative spend (`48 - 3 * 15 - 3 = 0`) and still admit Session 2. **Frozen Option A Resume schedule:** the operator initiates an orderly intermediate `finish-up-request/1` during **Session 1** at **`$8.00–$10.00` conservative spend** (`~1,100–1,400` decisions, `~2.0–2.5` wall-hours) once Session 1 has established standard play and crossed multiple cuts; after S01 closes at `<= $10.00`, `headroom = $48 - $10 - 2*$10 - $3 = +$15.00 >= 0` (`admit: true`), admitting **Session 2 (Resume 1)** cleanly. Scheduling S02 at `$8.00–$10.00` likewise leaves `headroom = +$5.00 >= 0` for **Session 3 (Resume 2)** (`~$24.00–$30.00` total across 3 sessions / 2 clean Resumes; or up to 4 sessions / 3 Resumes at `$8.00` each).
- **Under Option B (`$24.00`, `finish_reserve_usd: "2"`, `$22.00` working budget):** with full reserve intact (`$2.00`), Session 1 can carry at most **`$7.33`** conservative spend (`24 - 3 * 7.33 - 2 = +$0.01`) and still admit Session 2. **Frozen Option B Resume schedule:** the operator initiates an orderly intermediate `finish-up-request/1` during **Session 1** at **`$5.00–$6.00` conservative spend** (`~700–850` decisions, `~1.3–1.6` wall-hours), leaving `headroom = $24 - $6 - 2*$6 - $2 = +$4.00 >= 0` (`admit: true`) to admit **Session 2 (Resume 1)** cleanly (`~$12.00–$18.00` combined across 2 sessions / 1 Resume; Session 3 is then refused by the conservative gate). If Session 1 is instead allowed to run past `$7.33`, Option B becomes single-session (`0` Resumes), leaving Resume-dependent secondary checks (multi-session Sleep shadow prior-epoch packets) inconclusive while Q1–Q4 can still be scored on single-session multi-cut exposure.

### Stage 2 Option A: `$48.00` multi-day rolling envelope (recommended)

| Item | Value |
| --- | ---: |
| Single-pool rolling local admission limit (`--limit-usd`, fixed absolute UTC `--expires-at` set to `planned_first_launch + 72 h` at `create`, zero rollover; external OpenRouter key credit cap is the ultimate ceiling) | **$48.00** |
| Protected foreground finish-up reserve (`--finish-reserve-usd`, drawn only during finishing foreground) | **$3.00** |
| Initial single-pool ordinary working budget (`limit_usd - finish_reserve_usd`) | **$45.00** |
| Active paid lanes (`live Sleep OFF`) | `player`, `curator` |
| Session cap & scheduled Resume cadence | up to `12` sessions; intermediate `finish-up-request/1` at `$8.00–$10.00` conservative spend per opening/intermediate session (`2–3` clean Resumes within conservative gate) |
| Target horizon | `>= 48–96+` in-game hours, `1,500–3,500` hands-on decisions, `>= 10` cuts, `>= 1–2` clean Resumes, `>= 25` live curator publications |
| Expected actual spend | **$14.00–$28.00** |

- **Why recommended:** matches the proven `#1267` Option A ceiling where Attempt 3 settled `$15.84` over `48.887 h`, comfortably accommodates scheduled intermediate finish-ups (`$8.00–$10.00`/session) under the conservative `2 * largest` continuation gate so both multi-cut and multi-session Resume behavior are exercised, and provides headroom for `#1280` live hygiene passes and `>= 25` live curator publications before stopping early via Stop Rule 6.

### Stage 2 Option B: `$24.00` bounded medium rolling envelope

| Item | Value |
| --- | ---: |
| Single-pool rolling local admission limit (`--limit-usd`, fixed absolute UTC `--expires-at` set to `planned_first_launch + 48 h` at `create`, zero rollover) | **$24.00** |
| Protected foreground finish-up reserve (`--finish-reserve-usd`) | **$2.00** |
| Initial single-pool ordinary working budget (`limit_usd - finish_reserve_usd`) | **$22.00** |
| Active paid lanes (`live Sleep OFF`) | `player`, `curator` |
| Session cap & Resume cadence | up to `6` sessions; requires S01 intermediate finish-up at `$5.00–$6.00` (`<= $7.33` conservative gate limit) for `1` clean Resume (otherwise `0` Resumes) |
| Target horizon | `>= 24–48+` in-game hours, `1,100–2,200` hands-on decisions, `>= 10` cuts, `0–1` clean Resume |
| Expected actual spend | **$8.00–$18.00** |

- **Tradeoff:** halves maximum local spend exposure (`$48.00 -> $24.00`) and shortens the UTC window (`72 h -> 48 h`), but forces a short S01 (`<= $7.33`) to cross even one Resume boundary under the conservative gate and leaves tighter headroom if `#1280` live hygiene passes, denser late-campaign knowledge windows, or Flex-to-default curator escalation push burn upward — increasing the risk that Q1–Q4 or Resume-dependent checks end Inconclusive.

### Stage 2 Option C: Hold at `$0.00`

- Keep `#1304` frozen in `Ready` with `decision-needed`, create zero `spend-authorization/3` envelopes, and spend `$0.00` until the owner sets another budget, scope, or prerequisite leaf.

### Executable envelope creation, continuation gate, and Stop Rules 1–6

Only after this PR merges and explicit Stage 2 `C-SPEND` approval is granted, create `auth-1304` with a fixed absolute UTC `--expires-at` timestamp (`planned_first_launch + 72 h` for Option A or `+ 48 h` for Option B) before freezing Session 1's `manifest.json`:

```sh
.venv/bin/python -m tools.spend_authorization create auth-1304 \
  --lineage-key 91e746247e6ed5cb3db6cd508f9fb3de \
  --limit-usd 48 \
  --finish-reserve-usd 3 \
  --expires-at <UTC_ISO_LAUNCH_PLUS_72H>
# (Option B substitutes --limit-usd 24 --finish-reserve-usd 2 --expires-at <UTC_ISO_LAUNCH_PLUS_48H>)
```

Stop Rules 1–6 govern Stage 2 (`auth-1304`, `campaign-run/19`, live Sleep OFF):

1. **Stop Rule 1 (Spend reserve, expiry grace, session cap, or continuation gate):** Two automatic supervisor triggers request orderly finish-up (`finish-up-request/1`): (a) **`spend-reserve-reached`**, raised as soon as an ordinary foreground request's **pre-dispatch hold** would infringe `finish_reserve_usd` (which can occur before settled spend reaches `limit_usd - finish_reserve_usd`), and (b) **expiry grace**, raised `finish_up.grace_seconds` (`600 s`) before the fixed `--expires-at` UTC deadline. Either trigger finishes the active session cleanly (drawing only `finish_reserve_usd` for finishing foreground) and **refuses all further continuation admissions** with zero rollover. Reaching `limit_usd`, the session cap (`12` under Option A, `6` under Option B), `--expires-at`, or any continuation-gate refusal likewise halts further admissions with zero rollover. **Immediately after every closed session and before admitting any continuation**, record the closed session into the gitignored staging `dev-run/4` ledger, verify every completed `#1304` admission has a row, and run both checks:
   ```sh
   .venv/bin/python -m tools.run_ledger --ledger STAGING_LEDGER record \
     --study 1304 --label post-1285-multi-day-validation-1304-sNN \
     .runtime/computer-sessions/post-1285-multi-day-validation-1304-sNN

   .venv/bin/python -m tools.spend_authorization status auth-1304
   # Requires: revoked: false, expired: false, active_holds == "0"

   .venv/bin/python -m tools.run_ledger --ledger STAGING_LEDGER totals \
     --study 1304 \
     --spend-ledger .runtime/spend-authorizations/auth-1304/ledger.sqlite3 \
     --envelope LIMIT --finish-reserve RESERVE \
     --min-finish-reserve 0.5 --min-remaining-seconds 1800
   # Requires: admit: true
   ```
2. **Stop Rule 2 (Custody, lifecycle, or billing defect):** stop immediately on `failed_pre_actor`, custody/save-manifest/`lineage-head/3`/Resume closure fault (`settled_closeout(driver, receipt)` required), unrecovered billing/broker bug, or non-orderly closeout (`outcome: "incomplete"`). Player-lane post-dispatch `missing_usage` holds keep player receipt `spend.complete: false` / `accounting_complete: false` honestly, whereas background curator-only `missing_usage` holds increase conservative all-lane broker exposure while player `accounting_complete` remains `true`; neither triggers Stop Rule 2 by itself as long as Stop Rule 1's conservative all-lane continuation gate (`tools.run_ledger totals --spend-ledger`) passes.
3. **Stop Rule 3 (Character death):** stop immediately if the survivor dies (no restart or world reset inside the same envelope).
4. **Stop Rule 4 (Opening session failure):** stop immediately if Session 1 closes without verified standard play and clean Save & Quit.
5. **Stop Rule 5 (Emergency Pause):** Emergency Pause (`POST /api/pause`, `paused_terminal`) is strictly terminal with zero continuation or prior-head rollback.
6. **Stop Rule 6 (Observable multi-day exposure horizon reached):** once **live observable exposure thresholds** (read during play from live status, viewer, and broker telemetry — never waiting on post-closeout sealing or adjudication) reach **`>= 48` in-game hours, `>= 1,500` hands-on decisions, `>= 10` context cuts, `>= 1` clean Resume boundary** (or single-session `>= 2,000` decisions if Option B ran without early S01 finish-up), **and `>= 25` live curator publications**, the operator may conclude the lineage cleanly via `finish-up-request/1` (`orderly_stop`) rather than burning remaining headroom needlessly. Sealing, `tools.evidence verify --full`, `trace-projection/4`, matched offline replay, and scoring of Questions 1–4 execute strictly **after** closeout.

### Operational hygiene during Stage 2

- Run at least one supervised read-only live `tools/spectator_probe.cjs` capture (`spectator-probe/1`, without `--sibling-session` since live Sleep is OFF) during active play on opening and resumed sessions (verifying `ok: true`, `spectator-view/11`, `POST /api/status -> 403`, zero browser/HTTP/mutation errors, `working_state.intermediate_commits_without_bytes == 0`, and `#cur-sleep` UI/API agreement), paired with explicit read-only parity checks confirming:
  - `curator.sleep_consolidation.source_status === "missing"` in the captured probe JSON;
  - rendered `BriefingText` `kind`/`fact_ids` parity against `/api/view/run/<session>/knowledge` and host `knowledge-delivery` events; and
  - rendered `player-working-state/3` `parked_cuts` / `ready_when` parity against `/api/view/run/<session>/working-state` and `/api/view/run/<session>/working-state/events` matched to committed Board bytes and `working-state-commit` events.
  Retain all probe outputs in the sealed campaign bundle.
- Record each closed session into the staging `dev-run/4` ledger immediately on closeout. After the final session closes, immediately revoke `auth-1304` (`active_holds: 0`, zero rollover), materialize the final `run-metrics/2` snapshot across all sessions, seal every session plus the campaign bundle (including the complete staging ledger) into `.runtime/evidence/` (`tools.evidence verify --full`), run read-only `tools.endurance_eval` (`endurance-eval/3`), matched offline briefing replay, and `tools.curator_host.sleep --shadow-replay` (`sleep-shadow-replay/1`), commission independent clean-context cross-family adjudication over the sealed evidence (preserving `#177` `S3A` holdout discipline), and publish the dated `#1304` measurement record.

## Offline verification (`$0.00`)

Strictly at **`$0.00`**, against clean `main` (`6efd0e1665a122de270ff5338d5339553a600653`, `source_dirty: false`):

- **Compiled macOS SDL adapter on exact `6efd0e16`:** `.venv/bin/python tools/build_computer.py --resources "$PWD/.runtime/Cataclysm.app/Contents/Resources" --output "$PWD/.runtime/computer-builds/6efd0e1665a122de270ff5338d5339553a600653"` produced `build.json` (`source_dirty: false`), `bridge.dylib`, and `fixture`, and all three serialized fixture qualifications (`tests.computer_native_check`, `tests.computer_pipeline_check`, `tests.computer_lock_check`) passed (`passed: true`).
- **Exact-HEAD `$0` Two-Session Realistic-PNG Live-Path Dress Rehearsal:** `PUPPETEER_CACHE_DIR="$PWD/.cache/puppeteer" ENACTIVE_REQUIRE_BROWSER=1 .venv/bin/python -m pytest -v tests/test_live_path_dress_rehearsal.py` — **`6 passed, 0 skipped` in `29.38 s`**, exercising realistic PNGs, `campaign-run/19`, `player-host/17`, `player-working-state/3`, `spectator-view/11`, live `tools/spectator_probe.cjs`, macOS Seatbelt curator rehearsal, and exact-HEAD compiled SDL rehearsal.
- **Offline dry-run verification of evaluation, probe, Sleep shadow, and packaging contracts (`$0`):**
  - Focused contract suites: `.venv/bin/python -m pytest -q tests/test_strategic_planning_probe.py tests/test_endurance_eval.py tests/test_campaign_package.py` (`49 passed` in `10.29 s`) and `.venv/bin/python -m pytest -q tests/test_sleep_consolidation.py` (`113 passed` in `10.94 s`).
  - Standalone `#1304` frozen-config and CLI dry-run in an isolated scratch directory (zero writes to `.runtime/`): verified `prompt.txt` UTF-8 digest (`701b0960...`, `4,445` bytes), `lineage_key` (`91e746247e6ed5cb3db6cd508f9fb3de`), `curator-runner-config/4` via `tools.curator_host.live_runner.read_config` (`0ccc7cdf...`), `lineage-config/2` via `tools.lineage_head.validate_lineage_config` (`1ed9bdeb...`), `player-host/17` via `tools/player_host/host.mjs:validateConfiguration` (`openai/gpt-6.1-terra`, `medium`), full `tools.campaign_package.freeze_manifest` + `preflight` dry-run against `campaign-run/19` (`claim_unconsumed: true`), `tools.endurance_eval` (`endurance-eval/3`) and `tools.curator_host.sleep --shadow-replay` (`sleep-shadow-replay/1`) on a synthetic closed `campaign-run/19` + `player-working-state/3` session (including `S-MIGRATION` rejection of historical `campaign-run/18` `0774dcaa`), and `tools.strategic_planning_probe` (`strategic-planning-probe/2`) `dry-run` + `score` on `player-working-state/3` windows.
- **Evidence & workspace cleanliness:** both `.venv/bin/python -m tools.evidence verify --index-only` and `.venv/bin/python -m tools.evidence verify` passed across all `241/241` sealed studies (index metadata, manifests, file sets, total bytes, and read-only permissions); `.runtime/user/{save,achievements,cache,templates,graveyard,memorial}/`, `.runtime/computer-sessions/`, `.runtime/spend-authorizations/`, `.runtime/lineages/`, and `.runtime/knowledge/` all verified empty (`0` entries); `.runtime/user/config/` retains only the four prepared baseline files.
- **Primary clean-context cross-family review & checks:** reviewed at commit `1e974544` by Codex `gpt-6.2-sol` (`high`, `503 s`; `10` confirmed findings — `2` blocking, `5` important, `3` minor — all resolved in this revision and recorded in `data/evaluation/coding-agent-attempts.jsonl`); regenerated `docs/acceptance/index.md` via `.venv/bin/python tools/documents.py --write`, verified verbatim embedded-block SHA-256 digests, and passed `.venv/bin/python -m pytest -q tests/test_documents.py tests/test_coding_agent_attempts.py tests/test_host_neutrality.py` and `.venv/bin/python tools/check.py --fast` (hosted CI verifies the full check matrix).
- **Deferred to launch time:** verifying the external OpenRouter API key credit cap, rebuilding and re-qualifying (`qual-native`, `qual-pipeline`, `qual-lock`) `.runtime/computer-builds/<launch_sha>/` on the merged `launch_sha`, creating `auth-1304` with a fixed UTC `--expires-at`, and running full `tools.campaign_package` preflight and manifest hashing on Session 1 in `.runtime/` after this freeze PR merges and the owner grants fresh finite Stage 2 `C-SPEND` approval.
