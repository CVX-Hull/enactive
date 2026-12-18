---
owner: lead
status: historical
kind: measurement
date: '2026-12-05'
scope: '$0 offline candidate re-freeze, compiled SDL adapter qualification on 9f53f7d0, single-pool rolling pricing options ($36.00 Option A versus $18.00 Option B) and prospective acceptance for continuous play and clean lineage continuation in live CDDA (#1170) under campaign-run/17, player-host/15, curator-knowledge/7, lineage-head/2, lineage-config/1, spend-authorization/2, sleep-consolidation/2, computer-session/2, trace-projection/4, dev-run/4 and spectator-view/8 (superseding the pre-#1186 2026-12-04 freeze)'
---

# Continuous-play live validation re-freeze and pricing (#1170)

## At a glance

- This Stage 1 re-freeze and pricing pass spent **$0**. It launched CDDA zero times, sent zero provider requests and made zero changes to `.runtime/user/`. The only executed native work is the compiled macOS SDL adapter build and its three fixture qualifications (`qual-native`, `qual-pipeline`, `qual-lock`) on clean `main` (`9f53f7d09434d20e789d8b371727fe85ffa075e7`), which require neither the game nor a provider.
- This record supersedes the historical pre-`#1186` freeze ([`2026-12-04-continuous-play-live-validation-freeze-and-price-1170.md`](2026-12-04-continuous-play-live-validation-freeze-and-price-1170.md) on `76563dcc`), aligning `#1170` to the cap-free continuous-play cutover (`#1186`, [PR `#1198`](https://github.com/CVX-Hull/enactive/pull/1198)), post-`#1186` controls/docs/viewer sync (`#1199`, [PR `#1200`](https://github.com/CVX-Hull/enactive/pull/1200)), and pre-qualification run-ledger, curator hygiene revocation-stop, and viewer run-picker fixes (`#1201`, [PR `#1202`](https://github.com/CVX-Hull/enactive/pull/1202)).
- The planned live campaign is one fresh unseen standard-build `S2` lineage (`continuous-play-validation-1170`, key `e4e994403a60315a6dacc35120068650`) played under `campaign-run/17`: cap-free continuous custody lease with same-process actor rotation (zero artificial `wall_seconds`, `max_actors` or `limits.max_*` ceilings), `finish-up-request/1` planned stop with `curator.drain_seconds: 180`, rolling Wake-segment Sleep consolidation (`sleep-consolidation/2`, private `operational-notes/2` via `operational-notes-head/1` compare-and-swap), and verified clean Resume through `lineage-head/2`. Two sessions (opening play plus clean Resume continuation) are planned; up to two contingency continuations are allowed under Option A only if a **required** scorecard row remains unexercised.
- The owner's `C-SPEND` pricing choice is between two finite **single-pool rolling** `spend-authorization/2` envelopes (zero per-admission slices and zero artificial background sub-caps, governed by the supervisor-owned loopback broker `tools/spend_broker.py`): **Option A, `$36.00`** (`finish_reserve_usd: "2"`, up to 4 sessions, recommended) and **Option B, `$18.00`** (`finish_reserve_usd: "1.5"`, up to 2 sessions, no contingency). Expected actual spend for 2–4 sessions is **about `$2.50–$8.00`**. Paid Stage 2 live execution remains strictly held at `$0` pending separate owner `C-SPEND` approval of one option after this freeze merges. [Stage 1 authorization](../decisions/owner-decisions-archive.md#stage1-freeze-authorization-1170-2026-12-05)
- Live curator hygiene is scored under the carried-forward 4 December 2026 owner rule: verified clean-store live `no-work` telemetry plus deterministic offline exercised coverage under unchanged `#1068` thresholds is a **Pass** for that row. [Clean-store hygiene rule](../decisions/owner-decisions.md#clean-store-live-curator-hygiene-rule-1170-2026-12-04)

[Issue #1170](https://github.com/CVX-Hull/enactive/issues/1170) · [Parent outcome #387](https://github.com/CVX-Hull/enactive/issues/387) · [Core outcome #136](https://github.com/CVX-Hull/enactive/issues/136) · [Superseded pre-`#1186` freeze](2026-12-04-continuous-play-live-validation-freeze-and-price-1170.md) · [Continuous-play boundary contracts](../design/continuous-play-boundary-contracts.md) · [5 December boundary decision](../decisions/owner-decisions.md#continuous-play-boundary-contracts-1193-2026-12-05)

## Candidate and launch checkpoint

The frozen code baseline is clean `main` at `9f53f7d09434d20e789d8b371727fe85ffa075e7` (`source_dirty: false`). Since the superseded `76563dcc` freeze, `main` has landed:

- `#1186` Phase A: `#1187` historical isolation ([PR `#1195`](https://github.com/CVX-Hull/enactive/pull/1195), `4617f60b`) and `#1193` boundary contract discovery ([PR `#1196`](https://github.com/CVX-Hull/enactive/pull/1196), `80865b11`);
- `#1186` Phase B: `#1188`, `#1189`, `#1190`, `#1191`, and `#1197` cap-free continuous-play cutover ([PR `#1198`](https://github.com/CVX-Hull/enactive/pull/1198), `dd06634c`);
- `#1199` post-`#1186` controls, runbooks, viewer telemetry/lineage, routing counts, and decision-log sync ([PR `#1200`](https://github.com/CVX-Hull/enactive/pull/1200), `0995e55e`);
- `#1201` pre-qualification fixes for `dev-run/4` `tools.run_ledger` + `tools.evaluate` snapshots on `campaign-run/17`/`campaign-receipt/9`, curator hygiene `broker-revoked` hard stops, viewer `#runpick` lineage labels, and `tests/test_viewer.cjs` live-poll stability ([PR `#1202`](https://github.com/CVX-Hull/enactive/pull/1202), `9f53f7d0`).

`docs/player-guide.md` on disk has SHA-256 `9cc8e992e9b2588714187c499e94300b58d8ec6200b40a5618e4ba9e842e9ad7`.

### Launch-SHA qualification

This Stage 1 PR adds only this dated record, its regenerated index (`docs/acceptance/index.md`), the owner-decision archive/status note rows, and the Stage 1 review attempts-ledger entries appended to `data/evaluation/coding-agent-attempts.jsonl` before push. Before Session 1 launches (after this PR merges and fresh finite `C-SPEND` approval is granted), the lead:

1. verifies **zero diff** from `9f53f7d09434d20e789d8b371727fe85ffa075e7` to the clean launch `HEAD` (`launch_sha`) across `harness/`, `tools/`, `native/`, `schemas/`, `web/`, `data/curator/` and `docs/player-guide.md`;
2. builds `.runtime/computer-builds/<launch_sha>/` at exact `launch_sha` (verifying byte-identical native inputs and `build.json.source_commit == launch_sha`, and running the three serialized SDL fixture checks if any native input changed);
3. freezes the Session 1 `campaign-run/17` package against clean `launch_sha` via `tools/campaign_package.py` (`freeze_manifest` + `preflight`).

Any code, schema, native, dependency, route or guide change before launch requires a renewed and re-verified freeze. [Campaign package validator](../../tools/campaign_package.py) · [Development-first delivery](../workflows/development.md#development-first-delivery) · [Supervised launch](../operations/campaign-supervision.md#freeze-launch-and-inspect)

### Prepared game binary

The prepared windowed CDDA binary `.runtime/Cataclysm.app/Contents/Resources/cataclysm-tiles` (`CDDA 0.I-1`) has SHA-256 `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8`. It is intact and unchanged, so no game rebuild is needed.

### Compiled SDL adapter on `9f53f7d0`

Built cleanly at `.runtime/computer-builds/9f53f7d09434d20e789d8b371727fe85ffa075e7/` (`build.json` `schema: "computer-build/1"`, `source_dirty: false`, SHA-256 `99388ad0481739b96062038b5b7961dd95e8d47c23e9dfde7c9f8e633f9d11cf`), carrying `#1186`'s cap-free `bridge.mm` (with the retired `65,536`-request ceiling removed).

| Input | SHA-256 |
| --- | --- |
| `tools/build_computer.py` | `2e703ce93e70eea36cb00db04e90c41c5de4ab0b742744bddbae2c9aa613031b` |
| `harness/computer/native/bridge.mm` | `ca9626dabb0950585bae7500a2c2c0a290bc9840e6a1a84f9959df52f0fb502d` |
| `harness/computer/native/fixture.cpp` | `9ef59526df7ead548b44b7557cfed64b1b10ed1bf0cdf2bac103384969b388ca` |

| Output | SHA-256 |
| --- | --- |
| `bridge.dylib` | `8dfc88b68cc3f86003e97f94e931319e99c77d76a4349a165732a47ffd1e11a7` |
| `fixture` | `bd1ad2e6a9928a84123378b9d88b76a98fa79a2598ab35d8e85ca7beece57877` |

| Artifact | SHA-256 | Scope and result |
| --- | --- | --- |
| `build.json` | `99388ad0481739b96062038b5b7961dd95e8d47c23e9dfde7c9f8e633f9d11cf` | `computer-build/1`, clean `9f53f7d09434d20e789d8b371727fe85ffa075e7` |
| `qual-native/check.json` | `56742faf5aacd84c44413265698bbe8f14e037b98f4a882912643f9af18788fe` | `passed: true` (independent SDL key mapping, takeover/target-loss, stall and channel checks; synthetic unowned takeover, not real human or game qualification) |
| `qual-pipeline/check.json` | `539f99fa03d0d88b275194c2601ef73e4294a9d82373c7511e29f7982634d57c` | `passed: true`, `cleanup.native_absence_verified: true`, `cleanup.normal_native_exit_zero: true`, `normal_exit_zero_before_forced_signal: true` (single-actor production owner/channel/SQLite/player composition against independent SDL; does not rotate actors) |
| `qual-lock/check.json` | `ca1f728cfec5a428eefecffa345cffb9aeaf3434d0ffe850ff21491ddef31c68` | `passed: true`; `12/12` invalid lock, socket and legacy modes refused with `normal_exit: 0`; `exclusion_retained_after_parent_and_socket_close: true`; `released_after_native_exit: true` |

Cap-free multi-actor lease succession, 72-hour synthetic multi-day scale (`262,144` operations, `131,072` native publications, `1,024` actors), single-pool loopback spend brokering, and rolling Wake-segment Sleep consolidation are verified deterministically offline (see [Offline verification](#offline-verification)), not by the single-actor native pipeline fixture.

[Build procedure](../setup.md#explicit-native-stages) · [Native acceptance](../operations/native-acceptance.md)

### Userdir state and archival

Read-only inspection on 5 December 2026 (zero changes in this freeze):

- `.runtime/user/save/` is empty (`0` entries). The `#1156` world `Waucousta` remains archived under `.runtime/archive/save-Waucousta-1156/` alongside earlier saved worlds.
- `#1156` carryover files remain in `.runtime/user/`: `achievements/Morgan Hale-20261203231445768466000-1.json`, `config/lastworld.json`, `config/debug.log`, and `templates/Last Character.template` (plus any cache entries).

Before Session 1 launches, the lead optionally captures a read-only backup copy via `Starts.archive_userdir()`, then moves the carryover files out of `.runtime/user/` to `.runtime/archive/userdir-carryover-before-1170/` while preserving prepared `config/options.json`, `base_colors.json`, `fonts.json`, and `imgui_style.json`, and verifies that `.runtime/user/save/` is empty.

Start an unseen world with default rules and the standard `S2` build (Evacuee / Shelter / Survivor, unmodified `8/8/8/8`, zero traits, zero extra skills, default `story_teller` pool). Use `continuous-play-validation-1170` as both `labels.world` and `labels.lineage` (`lineage_key = e4e994403a60315a6dacc35120068650`); the player chooses the survivor name and remaining setup. Start with empty `delivered-knowledge/6`, `player-source-index/2` and `player-working-state/1`, and a fresh lineage-specific `curator-knowledge/7` store under `.runtime/knowledge/continuous-play-validation-1170/cdda`. [Campaign procedure](../operations/campaign-run.md#freeze-delivered-knowledge)

## Active contracts and retired paths

Active on `9f53f7d0`: `campaign-run/17`, `player-driver/9`, `campaign-receipt/9`, `campaign-watch-start/5`, `campaign-watch-terminal/5`, `finish-up-request/1`, `player-host/15` (`telemetry_version: 15`, `player-host-inputs/7`), `player-working-state/1`, `player-source-index/2`, `curator-knowledge/7` (`curator-fact/8`), `delivered-knowledge/6`, `curator-gate/3`, `curator-runner-config/4`, `curator-host/3`, `curator-runner-status/3`, `lineage-head/2`, `lineage-config/1`, `operational-notes-head/1`, `spend-authorization/2` (with supervisor-owned loopback broker `tools/spend_broker.py`), `operational-notes/2`, `sleep-consolidation/2`, `computer-session/2`, `trace-projection/4`, `dev-run/4`, `run-metrics/2`, and `spectator-view/8`. No schema version changes in this freeze.

Retired and absent from this package:

- per-admission mechanical ceilings (`max_actors`, `wall_seconds`, `limits.max_*`, `ending_reserve.inputs/requests/frames`, `65,536`-request bridge cap);
- per-admission spend slices and background sub-caps (`spend-authorization/1` `reserve-package`/`reconcile`/`close`, `spend_limit_usd`, `unpriced_request_usd`, `reflection.spend_cap_usd`, `curator.cap_usd`, `session_cap_usd`, `hygiene.pass_cap_usd`, `hygiene.max_spend_share`);
- retired `campaign-run/16` package labels (`labels.arm`, `labels.start`, `labels.scenario`, `labels.admission` — current `campaign-run/17` enforces closed `{"world", "lineage"}`);
- retired proxy stop names (`proxy-revoked`, `proxy-unsettled` — replaced by `broker-revoked` in both ingestion and hygiene `HARD_STOP_REASONS`);
- pre-`#1186` lineage/sleep/viewer contracts (`lineage-head/1`, `sleep-consolidation/1`, `operational-notes/1`, `spectator-view/6`) — all historical readers stay isolated in `harness/historical/`.

## Frozen Session 1 and continuation prompt

All sessions use the exact UTF-8 text below, including the final newline, retained byte for byte from `#1104`, `#1115`, `#1128`, `#1142`, and `#1156`. Its SHA-256 is `5ecb1f95ecfbda8ab2d6a63e79eb895094f6229dcf3cc582fcef27acab8af03e`. Continuations preserve `prompt.txt` byte for byte. [Campaign procedure](../operations/campaign-run.md#clean-stop-resume)

```text
Your assignment is one fresh world with default world rules and a custom Survivor in Evacuee, starting at Shelter, using a standard character build: keep the default Survivor selection on the Points tab (in this CDDA build the default story-teller Points tab shows Survivor with no enforced numeric point limits, which is expected), keep baseline stats unmodified at 8/8/8/8, add no starting skills beyond the chosen scenario and profession, choose zero traits so the Summary build ratings stay average/underpowered (never overpowered), and do not use Freeform or an Overpowered build. Choose the survivor's name and all remaining setup options yourself. If you are the first actor on the opening admission of this fresh lineage, the operator has verified that it starts with no saved world or survivor. Observe the current screen and begin the assigned setup from the menu you see. On a resumed admission, observe the current screen and continue the same survivor from the saved checkpoint. If you have a sealed report from a predecessor in this session, observe first and use the report as fallible context to continue the same game or its unfinished setup. If the screen conflicts with the assignment and you cannot establish how to continue, stop and report what you see.

On the title screen, inspect the New Game submenu if it is already open. If you change menus or move a selection during title-screen setup, read the returned view before sending a confirmation. Confirm Custom Character only after a returned view visibly highlights it. During loading or an ambiguous transition, observe before entering another command. In the editor, keep the default Survivor selection on the Points tab, choose Evacuee, Survivor and Shelter, keep stats at 8/8/8/8, starting skills unchanged from the scenario and profession, and zero traits, and confirm the editor Summary ratings stay non-overpowered (not Freeform or Overpowered). Read back the accepted scenario, profession, location, stats, traits and Summary build rating in the editor before starting play. Inspect any confirmation view before accepting it. If an assigned choice remains unclear, observe again and stop if it cannot be verified. Once play opens, verify the displayed survivor name, starting setting and in-game clock using ordinary observations.

Establish a sustainable place to work and sleep. Make useful progress on survival, camp, replenishment or exploration needs and resume useful work after rest and waking (with or without an alarm) when feasible. You choose all actions, routes, objectives and timing. Let actual survival, observed needs and environmental constraints govern your schedule. When an earlier observation or curated memory item matters to a real choice, verify it against the current view and report its source, applicable condition, practical alternatives and observed result. Obtain a visible survivor name and in-game clock near a useful milestone when feasible. End when required by safety, lack of a feasible path or the host.

Before ending, capture the displayed survivor name, exact in-game clock and an unrelated persisted detail for Save. Use ordinary Save to title, then separately Quit the application normally. Report the world, survivor, starting build/rating, saved clock, observed progress, daily needs status, uncertainty and next useful objective. Keep Save, native exit and delivery acknowledgement distinct. Collect an uncertain operation on its original ID. Do not replay it.
```

## Frozen package, lineage policy, and routes

### Lineage configuration (`lineage-config/1`)

Immutable per-lineage configuration written under `.runtime/lineages/e4e994403a60315a6dacc35120068650/config.json` by `tools/campaign_package.freeze_manifest` and pinned by `lineage.config_sha256` on every session in the lineage (`curator.config_sha256` is the exact SHA-256 of the frozen `curator-runner-config/4` JSON below: `9d4d91b9de62532dd139f98aa922262d83b504f4b3ef2102fa196a20d734ea9a`):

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
    "config_sha256": "9d4d91b9de62532dd139f98aa922262d83b504f4b3ef2102fa196a20d734ea9a",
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

Each session directory under `.runtime/computer-sessions/` uses a descriptive bounded package name matching `^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$` (never `run`, e.g. `continuous-play-validation-1170-s01`, `continuous-play-validation-1170-s02`). Complete `manifest.json` via `tools.campaign_package.freeze_manifest` with the fresh 32-hex `session`, clean `launch_sha` `source_commit`, all 8 `files` digests, both `private_files` digests (`knowledge-full.json`, `units.json`), `initial_files` (including the prepared wrapper, `options.json`, frozen `curator-runner-config.json`, and for continuations `expected-save-manifest.jsonl`), `native`, `library`, `shared_lock`, `player_store`, `host.argv`, loopback `port`, `lineage` (`parent_checkpoint_sha256: null` on Session 1, parent checkpoint digest on continuations), and `authorization`: set `authorization.id` to the CLI alias `"auth-1170"` (the ledger directory name under `.runtime/spend-authorizations/auth-1170/`, which `tools/campaign_supervision.py` opens — not the internal hex `id` printed in the `create` JSON) and `authorization.policy_sha256` to the `policy_sha256` returned by `tools.spend_authorization create auth-1170 ...`. [Campaign package contract](../operations/campaign-run.md#construct-a-package)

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

The selected route uses `openai/gpt-6.1-terra` at `medium` effort on OpenRouter `default`, pinned `only`/`order`: `["openai", "azure"]`, `allow_fallbacks: false`, `require_parameters: true`, `max_context_images: 39`, `context_image_block: 20`, `context_cut: {"high_mark": 60000, "low_mark": 20000, "min_free": 10}`, `context_reserve_tokens: 32768`, `request_timeout_seconds: 60`, and `reflection: {"every_decisions": 20, "max_requests": 12, "timeout_seconds": 60}` (matching `lineage-config/1` identically). The rate card is `data/curator/openrouter-prices-2026-11-08.json` (SHA-256 `d3d6dcb898e9967fa7343272516e0f66403e21f9bfcf6fe509b9c7f9c5714a4e`); base USD per million tokens are `1 / 5 / 0.05 / 1.25`, and the `272k+` tier is `2 / 7.5 / 0.1 / 2.5`. At runtime, `tools/campaign_player.py` replaces the placeholder `broker_url` and `reflection_broker_url` capability URLs with distinct per-session supervisor-issued loopback broker capability URLs (`http://127.0.0.1:<port>/cap/<64-hex>`). [Current model decision](../decisions/owner-decisions.md#current-player-model-and-effort-stay) · [Default-tier decision](../decisions/owner-decisions.md#development-runs-use-current-default-route) · [Pi player host reference](../../tools/player_host/README.md)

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

The `terra` arm selects `openai/gpt-6.1-terra` at `medium` effort with `service_tier: "flex"`, the `40/60` cadence, `#1068`/`#1136` tuned hygiene, and opt-in session-boundary `flex_escalation`. Under `spend-authorization/2`, live curation and hygiene draw from the single shared rolling envelope with zero artificial sub-caps (validated SHA-256 `9d4d91b9de62532dd139f98aa922262d83b504f4b3ef2102fa196a20d734ea9a`). [Curator route decision](../decisions/owner-decisions.md#curation-cost-cadence-and-non-realtime-tier-1027) · [Tracked arms](https://github.com/CVX-Hull/enactive/blob/db026f95/data/curator/shadow-arms.json) · [Runner configuration](../../tools/curator_host/live_runner.py)

```json
{
  "schema": "curator-runner-config/4",
  "knowledge_root": ".runtime/knowledge/continuous-play-validation-1170/cdda",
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

It enforces:

- disjoint closed Wake segments `{session, op_seq_range, attempt_range}` strictly below the store's `settled_through` and the foreground attempt frontier, read in bounded pages (`OP_PAGE_LIMIT = 256`, `MAX_SEGMENT_OPS = 4096`) with no game or lineage lock held;
- a strict `< 5%` cumulative `RSI Tax = sleep_tokens / wake_tokens` (`floor((W - 1) / 20)` Sleep tokens over foreground Wake tokens `W`), abstaining at `$0` when Wake usage is zero, unusable, or exhausted;
- pinned 7-file `FROZEN_FILES` input manifest hash (`sleep-pinned-inputs/1`, bound to `(session, claim_id, manifest_sha256, parent_checkpoint_sha256)`);
- deterministic and paired regression gating (zero LLM self-grading, Wave 6 step-153 counterexample probe intact) and a bounded rejection ledger;
- atomic six-field `operational-notes-head/1` compare-and-swap publishing content-addressed private `operational-notes/2` revisions under `.runtime/lineages/e4e994403a60315a6dacc35120068650/operational-notes/<sha256>.json` (never mutating the claimed parent checkpoint in `lineage-head/2`; refused after closeout, successor launch, or Emergency Pause);
- `sleep-summary.json` token accounting (`tokens.wake_foreground_tokens`, `tokens.wake_usage_complete`, `tokens.sleep_tokens`, `tokens.sleep_attempts`, `tokens.incomplete_attempts`, `tokens.rsi_tax_budget_tokens`, `tokens.rsi_tax_within_budget`). (`sleep-consolidation/2` does not emit `wake_error_density` in `sleep-summary.json`; offline Wake Error Token Density is measured separately from sealed `actors/actor-*/host.jsonl` traces in the batched post-run checks.)

[Curator hosts](../operations/curator-hosts.md) · [Curator component](../components/curator.md)

## Pricing and continuation

### Single-pool rolling spend model (`spend-authorization/2`)

Under the owner's settled 5 December 2026 decision ([`#continuous-play-boundary-contracts-1193-2026-12-05`](../decisions/owner-decisions.md#continuous-play-boundary-contracts-1193-2026-12-05)), one rolling SQLite WAL envelope (`spend-authorization/2`) backed by the supervisor-owned loopback broker (`tools/spend_broker.py`) serves foreground play, asynchronous reflection, live curator/hygiene, and rolling Sleep with **zero per-admission slices and zero artificial background sub-caps**. Every ordinary (non-finish-up) upstream request takes a transient worst-case hold before dispatch against `tracked_spend + active_holds + hold_usd + max(0, finish_reserve_usd - finish_spent_or_held) <= limit_usd` (`tools/spend_authorization.py`), and settles best-effort (exact provider cost when reported, token-estimated or `$0` diagnosed `missing_usage` row when usage is absent; crashed/abandoned holds recover diagnostically via `tools.spend_authorization recover` without wedging or revoking the envelope). When an ordinary hold would cross the protected reserve boundary, foreground `player` requests receive `spend-reserve-reached` (triggering orderly finish-up) while background lanes (`reflection`, `curator`, `sleep`) receive `reserve-protected`. Only the finishing foreground may draw `finish_reserve_usd` (subject to `finish_spent_or_held + hold_usd <= finish_reserve_usd` and `tracked_spend + active_holds + hold_usd <= limit_usd`), and the external provider key cap remains the ultimate hard ceiling.

### Empirical anchors

Sealed campaigns on the same model/route: `#1156` (`$1.499169450` provider-reported / `$1.646549450` conservative for 1 session: `$1.20798105` foreground, `$0.08225595` reflection, `$0.208932450` reported curator), `#1142` (`$0.855637725` reported), `#1128` (`$4.787289000` reported across 3 sessions), `#1115` (`$4.08333385`), and `#1104` (`$4.663572650` reported). Expected actual spend for 2–4 continuous sessions (including live curation, reflection, and rolling Sleep under `< 5%` RSI Tax) is **about `$2.50–$8.00`**.

### Option A: Wave-6-equivalent rolling envelope (recommended)

| Item | Value |
| --- | ---: |
| Hard single-pool rolling limit (`--limit-usd`, `48 h` UTC expiry from first launch, zero rollover) | **$36.00** |
| Protected foreground finish-up reserve (`--finish-reserve-usd`, drawn only during finishing foreground) | **$2.00** |
| Initial single-pool ordinary working budget (`limit_usd - finish_reserve_usd`) | **$34.00** |
| Planned sessions (Session 1 opening + Session 2 clean Resume continuation) | `2` |
| Contingency continuations (only if a **required** scorecard row remains unexercised and both spend gates hold) | up to `2` (max `4` total) |
| Expected actual spend (2–4 sessions) | **$2.50–$8.00** |

- **Broker gate (`tools/spend_broker.py`):** every ordinary hold enforces `tracked_spend + active_holds + hold_usd + max(0, $2.00 - finish_spent_or_held) <= $36.00`. Crossing that boundary returns `spend-reserve-reached` to foreground `player` (triggering orderly `finish-up-request/1`) and `reserve-protected` to background lanes (`reflection`, `curator`, `sleep`); only the finishing foreground may draw the remaining finish-up reserve.
- **All-lane continuation gate (operator check before every continuation):**
  1. Inspect `.venv/bin/python -m tools.spend_authorization status auth-1170` and require `revoked: false`, `expired: false`, `active_holds == "0"`, remaining time well above `finish_up.grace_seconds`, and exact all-lane standing actual-spend headroom computed directly from the broker's `holds` rows across all four lanes (`player`, `reflection`, `curator`, `sleep`): `tracked_spend + 2 × largest_all_lane_session_usd + max(0, $2.00 - finish_spent_or_held) <= $36.00` (where each closed session's all-lane spend is the exact `Decimal` sum of `settled_usd` across every hold in `SETTLED_STATES = {"settled", "missing_usage"}` for that `session` across all four lanes, matching `tools/spend_authorization.py`'s `tracked_spend`). At expected `$1.65–$2.50`/session all-lane spend, headroom before Session 4 is `>= $21.50` (`3 × $2.50 + 2 × $2.50 + $2.00 = $14.50 <= $36.00`).
  2. Run `.venv/bin/python -m tools.run_ledger --ledger STAGING_LEDGER totals --study 1170 --envelope 36` over the staging player+reflection receipt ledger (`dev-run/4`, initialized from `data/evaluation/runs.jsonl` inside a gitignored `.runtime/` directory so the checkout stays clean for successor preflight) and require `accounting_complete: true` and `admit: true` (incomplete or `unaccounted` receipts automatically set `admit: false` and `headroom_usd: null`, halting continuation until resolved).

### Option B: Tight two-session rolling envelope (no contingency)

| Item | Value |
| --- | ---: |
| Hard single-pool rolling limit (`--limit-usd`, `48 h` UTC expiry from first launch, zero rollover) | **$18.00** |
| Protected foreground finish-up reserve (`--finish-reserve-usd`) | **$1.50** |
| Initial single-pool ordinary working budget (`limit_usd - finish_reserve_usd`) | **$16.50** |
| Planned sessions (Session 1 opening + Session 2 clean Resume continuation; zero contingency) | up to `2` |
| Expected actual spend (2 sessions) | **$2.50–$5.00** |

- **Tradeoff:** half the maximum ceiling, but zero contingency continuations if a required scorecard row (e.g. same-process actor rotation, covered cut, or premise transition across Resume) happens to remain unexercised after Session 2. Under the all-lane continuation gate (`tracked_spend + 2 × largest_all_lane_session_usd + max(0, $1.50 - finish_spent_or_held) <= $18.00`), Session 2 is admitted while Session 1 all-lane spend (`settled` + `missing_usage` `settled_usd`) is `<= $5.50` (`$5.50 + 2 × $5.50 + $1.50 = $18.00` with unused reserve), and `tools.run_ledger --ledger STAGING_LEDGER totals --study 1170 --envelope 18` separately requires `accounting_complete: true` and `admit: true` (player+reflection spend `<= $6.00`).

### Execution and continuation procedure

1. Create the single-pool SQLite WAL envelope once before Session 1 (recording the returned `policy_sha256` and using the CLI alias `"auth-1170"` as `manifest.authorization.id`):
   ```sh
   .venv/bin/python -m tools.spend_authorization create auth-1170 \
     --lineage-key e4e994403a60315a6dacc35120068650 \
     --limit-usd LIMIT --finish-reserve-usd RESERVE --expires-at UTC_48H
   ```
2. Prepare Session 1 package directory `RUN` (e.g. `.runtime/computer-sessions/continuous-play-validation-1170-s01`):
   - Export empty `delivered-knowledge/6`: `.venv/bin/python -m tools.knowledge_export --empty --package RUN --world continuous-play-validation-1170 --lineage continuous-play-validation-1170 --context ruleset=standard`.
   - Build `source-index.json` and empty `working-state.json`: `.venv/bin/python -m tools.source_index --package RUN --world continuous-play-validation-1170 --lineage continuous-play-validation-1170`.
   - Generate `mcp-template.json`: `.venv/bin/python -m tools.configure_player_tools --template --output RUN/mcp-template.json`.
   - Write `route.json`, `target.json`, `prompt.txt`, `context.txt`, and `curator-runner-config.json`, freeze Session 1 via `tools.campaign_package.freeze_manifest` (which writes `lineage-config/1` and initial `lineage-head/2` without acquiring a launch claim), and verify offline with `.venv/bin/python -m tools.campaign_package --run RUN`.
3. Launch supervised Session 1:
   ```sh
   .venv/bin/python -m tools.campaign_supervision --run RUN
   ```
   (The supervisor starts the loopback spend broker, acquires the two-phase launch claim `starting -> active`, publishes `RUN/private/sleep-broker-url`, launches the frozen curator runner automatically because `lineage-config/1` names `curator`, and exposes read-only `spectator-view/8`.)
4. Once `settled_through` advances over ordinary play (with `>= 3` runner-confirmed advancing ingestion windows, backlog within hygiene's threshold, at least one covered cut, a usable reflection, and at least one same-process actor rotation when naturally reached), invoke rolling Wake-segment Sleep over the settled Wake prefix while the claim is active:
   ```sh
   .venv/bin/python -m tools.curator_host.sleep \
     --world continuous-play-validation-1170 \
     --lineage continuous-play-validation-1170 \
     --run RUN --session SESSION \
     --broker-url "$(cat RUN/private/sleep-broker-url)" \
     --model openai/gpt-6.1-terra --service-tier flex
   ```
5. Request a planned orderly finish-up via `.venv/bin/python -m tools.campaign_resume request-finish-up --run RUN`, allowing bounded `finish_up.grace_seconds: 600` and `curator.drain_seconds: 180`, and verify clean supervised closeout (`outcome` in `{"completed", "orderly_stop"}`, `driver.operation_tail.op_seq == driver.settled_through`, `normal_native_exit_zero: true`, `native_absence_verified: true`, automatic `lineage-head/2` advancement or `.venv/bin/python -m tools.campaign_resume advance --run RUN`).
6. Record and evaluate the closed session into a gitignored project-local staging directory (e.g. `STAGING=.runtime/computer-sessions/continuous-play-validation-1170-staging`, copying `data/evaluation/runs.jsonl` and `data/evaluation/run-metrics.jsonl` there once before Session 1 so the tracked checkout stays clean for successor `campaign_package` preflight):
   - Append the `dev-run/4` ledger row to the staging ledger: `.venv/bin/python -m tools.run_ledger --ledger "$STAGING/runs.jsonl" record RUN --study 1170`.
   - Produce the Core 4 evaluation record and update the staging `run-metrics/2` snapshot: `.venv/bin/python -m tools.evaluate evaluate-run RUN --root .runtime/evaluations --binding cdda` followed by `.venv/bin/python -m tools.evaluate evaluate-table <RECORD_SQLITE3> --snapshot "$STAGING/run-metrics.jsonl"`.
   - When Sleep produced `.runtime/lineages/e4e994403a60315a6dacc35120068650/sleep/<SESSION>/sleep-summary.json` for `<SESSION>`, run the `$0` post-Sleep read-only viewer verification with that summary explicitly configured: `.venv/bin/python -m harness.viewer --root .runtime/evaluations --runs .runtime/computer-sessions --sleep-consolidation .runtime/lineages/e4e994403a60315a6dacc35120068650/sleep/<SESSION>/sleep-summary.json --port <PORT>` and verify `source_status: "available"` on `<SESSION>` (and `other_run` on any other session).
   - Check both continuation spend gates: `.venv/bin/python -m tools.spend_authorization status auth-1170` (all-lane rule over `settled` + `missing_usage` holds above) and `.venv/bin/python -m tools.run_ledger --ledger "$STAGING/runs.jsonl" totals --study 1170 --envelope LIMIT`.
7. Prepare Session 2 (clean Resume continuation, e.g. `SUCCESSOR=.runtime/computer-sessions/continuous-play-validation-1170-s02`):
   - Verify the predecessor and print the successor binding via `.venv/bin/python -m tools.campaign_resume resume --run RUN`.
   - Copy `RUN/save-manifest.jsonl` to `SUCCESSOR/expected-save-manifest.jsonl`.
   - Export latest confirmed `curator-knowledge/7` (`vN`): `.venv/bin/python -m tools.knowledge_export .runtime/knowledge/continuous-play-validation-1170/cdda --version vN --package SUCCESSOR --world continuous-play-validation-1170 --lineage continuous-play-validation-1170 --context ruleset=standard`.
   - Verify `.runtime/lineages/e4e994403a60315a6dacc35120068650/board-commits/<board_commit>.json` via `tools.player_working_state.read_board_commit`, serialize the bare Board via `serialize_working_state(...)`, and build `source-index.json` + `working-state.json` via `.venv/bin/python -m tools.source_index --package SUCCESSOR --world continuous-play-validation-1170 --lineage continuous-play-validation-1170 --extra-run RUN --prior-working-state <BARE_BOARD_FILE>`.
   - Freeze Session 2 via `freeze_manifest`, validate offline with `.venv/bin/python -m tools.campaign_package --run SUCCESSOR`, and launch via `.venv/bin/python -m tools.campaign_supervision --run SUCCESSOR`.
8. Under Option A only, Sessions 3 and 4 are contingency continuations on the same living, cleanly closed lineage, used solely when a **required** scorecard row remains unexercised and both spend gates hold. Never launch a contingency session to chase an optional naturally triggered row. On campaign completion or stop, revoke the envelope via `.venv/bin/python -m tools.spend_authorization revoke auth-1170` (zero rollover), seal every completed session and the campaign bundle with `.venv/bin/python -m tools.evidence seal`, verify all seals with `.venv/bin/python -m tools.evidence verify --full`, and only then append every sealed session to tracked `data/evaluation/runs.jsonl` and `data/evaluation/run-metrics.jsonl` (via `tools.run_ledger record` and `tools.evaluate evaluate-table --snapshot`) in the dated acceptance PR.

## Execution boundaries and stop rules

Stop Rules 1–5:

1. **Envelope, session-count, or 48-hour expiry cap**, or a broker `spend-reserve-reached` / all-lane `tools.spend_authorization status` / `tools.run_ledger totals` refusal. Unused dollars expire with zero rollover.
2. **Custody, accounting, save-manifest, `lineage-head/2`, or Resume closure fault.** Emergency Pause (`paused_terminal`) and any unresolved, partial, or unsettled unknown delivery stay strictly terminal, and neither input replay nor in-lease recovery is permitted after unknown delivery. Under `tools/campaign_run.py`, clean checkpoint advancement and Resume require a verified `completed` or `orderly_stop` terminal with `driver.operation_tail.op_seq == driver.settled_through` (zero unsettled operations, including no unsettled final native-channel EOF; any unsettled operation downgrades custodian `outcome` to `incomplete`, which halts continuation under Stop Rule 2; the evaluator's final-EOF exception in `harness/evaluation/core/derive.py` applies only to offline scoring, not to Resume eligibility). In-lease pre-dispatch transport recovery is permitted only within `recovery` bounds (`consecutive_failures: 5`, `failures_per_hour: 30`, `backoff_seconds: 10`), with `0` unknown operations and an intact Board digest.
3. **Character death.** Stop this lineage and retain evidence and spend.
4. **Opening session without verified play and save.**
5. **Emergency Pause.** Strictly terminal kill (`paused_terminal`); neither checkpoint continuation nor prior-head rollback is permitted on an emergency-paused lineage.

## Prospective acceptance

After sealing every session and the campaign bundle (`tools.evidence verify --full`), commission independent clean-context cross-family read-only scoring over the sealed evidence, with the family, model, and effort chosen from [model routing](../operations/model-routing.md). A violated invariant is a **Fail**. Closing the `#387` and `#136` required core needs **Pass** on all eight **required** rows below, with zero unresolved **Fail** or **Unexercised** required rows.

| Check | Pass evidence | Fail evidence | Unexercised |
| --- | --- | --- | --- |
| 1. Cap-free continuous custody lease, same-process actor rotation, `finish-up-request/1`, and planned-stop curator drain (`#1188`/`#1190`) *(required)* | One live game process per session under `campaign-run/17` with zero artificial `wall_seconds`/`max_actors`/`limits.max_*` caps. At least one verified same-process actor rotation inside one healthy lease (`lease_healthy()` held and `deliveries_settled()` true at rotation), proved by either **(a) natural `player_handoff`** (sealed `player-handoff-context/2`, predecessor quiescence, byte-identical `working-state-final.json` transfer) or **(b) clean pre-dispatch transport recovery** (intact Strategic Board transfer from latest verified commit or opening Board). Planned stop uses `finish-up-request/1`, runs `curator.drain_seconds: 180` inside its monotonic deadline with `curator-runner/status.json` recording `drain.examined_ops`, `drain.confirmed_covered_ops`, and terminal `drain.state` in `{"drained", "budget-reached", "deadline-reached", "provider-limited"}` (not `"interrupted"` or active), and closes with `outcome` in `{"completed", "orderly_stop"}`, `driver.operation_tail.op_seq == driver.settled_through` (zero unsettled deliveries), `normal_native_exit_zero: true`, `native_absence_verified: true`, and sealed `computer-session/2` store. | Any artificial cap enforcement, forced quit inside a healthy lease, lost/doubly held lease, unsettled delivery at rotation or closure, custodian downgrade to `incomplete`, drain `drain.state: "interrupted"`, non-terminal drain state or deadline overrun, missing/conflated `drain.examined_ops` / `drain.confirmed_covered_ops`, or unsettled cleanup. | Zero actor rotations occurred across all leases, or planned-stop `curator_drain` was never exercised: mark Row 1 **Unexercised** (citing offline scale/runtime coverage honestly) and keep `#387`/`#136` core open (contingency-eligible under Option A). |
| 2. Live `curator-knowledge/7` (`vN > v0`), `curator-fact/8`, `curator-gate/3`, and clean-store live curator hygiene (`#1168`, `#1201`, 4 December rule) *(required)* | Linear `v0 -> vN` (`vN > v0`) with `0` `validate_snapshot` errors, `0` `stale_citations`, `0` missing citations, accurate transition-evidence alignment, consistent `ruleset: standard`; **and** hygiene satisfied by either a clean live pass within `max_requests: 8`, **or** explicit live runner `hygiene.state: "no-work"` in `curator-runner/status.json` (after `>= 3` confirmed windows and backlog `<= 25` steps, with `hygiene_failed == 0`) paired with deterministic offline exercised coverage under unchanged `#1068` thresholds (`HARD_STOP_REASONS` aligned to `broker-revoked`/`cleanup-unconfirmed`). | Store corruption, invalid snapshot, unsupported temporal alignment, ungrounded synthesis `use_citations`, store left at `v0` across eligible play, `hygiene.state: "check-error"`, or any non-deferred hygiene failure (`hygiene_failed > 0`). **Fail** takes precedence. | No `vN > v0` publication, fewer than `3` confirmed windows (`hygiene.state: "min-windows"`), `>= 3` windows whose backlog stayed `> 25` (`hygiene.state: "backlog"`), or Flex deferral with `hygiene_failed == 0` and no completed pass/`no-work` proof: mark Row 2 **Unexercised** and keep `#387`/`#136` core open (contingency-eligible under Option A). |
| 3. Covered `#1118` context cuts on `player-host/15` *(required)* | At least one applied covered cut (`outcome: "cut"`, `uncovered_turns: 0`, valid `covered_through_operation_id`) after coverage advances, preserving active Board goals, `recent_intents`, and omitted `source_ids`; `submission: "none"` does not jam cuts; unknown delivery keeps its barrier. | A cut that stalls or fails when required, a `submission: "none"` jam, or a cut across an unknown-delivery barrier. | No cut pressure after coverage advances (keep `#387`/`#136` core open; contingency-eligible under Option A). |
| 4. Verified clean Resume through `lineage-head/2`, `lineage-config/1`, exact `0 s` reload, and `delivered-knowledge/6` premise transitions *(required)* | Atomic two-phase launch claims (`starting -> active`) under shared game lock + lineage lock + `supervisor-live.lock`, atomic `lineage-head/2` advancement, verified `save-manifest.jsonl` / `expected-save-manifest.jsonl` match, exact `0 s` boundary clock (`rewound: false`, `normal_native_exit_zero: true`), preserved survivor and details, and at least one evidenced `delivered-knowledge/6` premise transition (`ok`/`uncertain`/`stale`) across a Resume adopting `vN > v0`. | Failed or non-atomic head advance, claim reuse, save-manifest mismatch, replayed input, saved/reloaded mismatch, wrong closure framing, or inconsistent premise status. | No Resume occurred, or zero premise transitions across Resume (keep `#387`/`#136` core open; contingency-eligible under Option A). |
| 5. Strategic Board continuity (`player-working-state/1`) and async reflection (`player-host/15`) *(required)* | 100% independent byte-level SHA-256 verification of every `working-state-commits/v<N>.json` and `.runtime/lineages/<key>/board-commits/<sha>.json` (excluded from `trace-projection/4`); byte-identical Strategic Board transfer across inside-session actor rotation and clean Resume; Board-free `player-handoff-context/2`; at least one usable live reflection (`applied` or canonical `unchanged`) dispatched through distinct `reflection_broker_url` with `0` opaque rejections and zero artificial reflection sub-cap faults. | Missing/mismatched commit file, mutated state outside accepted transitions, Board leak into curator or handoff packet, mismatched rotation/Resume digest, zero usable reflections among completed forks, or opaque rejection. | No reflection trigger, or no inside-session actor rotation (aligned with Row 1; keep `#387`/`#136` core open). |
| 6. Single-pool `spend-authorization/2`, `tools/spend_broker.py`, and `dev-run/4` run-ledger / snapshot recording (`#1189`, `#1201`) *(required)* | Exact `Decimal` single-pool SQLite WAL broker ledger (`player`, `reflection`, `curator`, `sleep`) honoring `tracked_spend + active_holds + hold_usd + max(0, finish_reserve_usd - finish_spent_or_held) <= limit_usd` for ordinary holds (returning `spend-reserve-reached` to foreground `player` and `reserve-protected` to background lanes at the reserve boundary, and honoring `finish_spent_or_held + hold_usd <= finish_reserve_usd` for finishing foreground) with zero per-admission slices and zero artificial background sub-caps; best-effort per-request settlement (any `missing_usage` rows logged diagnostically without wedging/revoking the envelope); `tools.spend_authorization status auth-1170` reconciled cleanly and envelope revoked on closure; every closed session recorded cleanly via `tools.run_ledger record` (`dev-run/4`) and `tools.evaluate evaluate-table --snapshot` (`run-metrics/2`) with zero schema/accounting errors. | Hard envelope or finish-reserve breach, unrevoked leaked credential to host, wedged broker on missing usage, failed `tools.run_ledger record` or `evaluate-table --snapshot` on a real `campaign-run/17`/`campaign-receipt/9` package, or failed final `revoke`. | None expected. |
| 7. Rolling Wake-segment `sleep-consolidation/2` and private `operational-notes/2` (`#1189`/`#1190`) *(required)* | Rolling Sleep runs during an active launch claim over a closed Wake segment strictly below `settled_through` through the supervisor's broker (`RUN/private/sleep-broker-url`, `--model openai/gpt-6.1-terra --service-tier flex`), writing `sleep-summary.json` with pinned 7-file `FROZEN_FILES` hash (`sleep-pinned-inputs/1`), `tokens.wake_usage_complete: true` (`tokens.wake_foreground_tokens > 0`), `tokens.incomplete_attempts == 0`, `tokens.rsi_tax_within_budget: true` (`tokens.sleep_tokens <= floor((W - 1) / 20)`), plus disposition-specific proof: **(a) `disposition: "published"`:** `gate.passed: true` (deterministic/paired probes, zero LLM self-grading, Wave 6 step-153 probe intact), non-operator `authority_tier`, notes `<= 2,048` tokens, atomic six-field `operational-notes-head/1` CAS, verified fenced Wake-boundary rendering on a subsequent actor/session, and `trace-projection/4` exclusion + prose redaction of private Notes; **or (b) clean semantic `disposition: "abstained"`** (`no_op_unchanged` or `noisy_or_unresolved_evidence`) with zero fault within `< 5%` RSI Tax. | **Fail takes precedence:** frozen-manifest mismatch, actual RSI overrun (`tokens.sleep_tokens > tokens.rsi_tax_budget_tokens`), incomplete Sleep (`tokens.incomplete_attempts > 0`) or incomplete/zero Wake usage on a completed priced Wake segment, `disposition: "failed"`, `no_model_configured`, LLM-graded gate, operator-tier note, notes `> 2,048` tokens, CAS mutation of parent checkpoint, unfenced notes render, or private Notes leak in `trace-projection/4`. | No Sleep run executed, clean gate rejection (`disposition: "rejected"` within RSI Tax), or clean zero-overrun budget abstention (`sleep_prompt_exceeds_rsi_budget` / `rsi_tax_budget_exhausted`) without a software defect: mark Row 7 **Unexercised** and keep `#387`/`#136` core open (contingency-eligible under Option A). |
| 8. Custody, independence, standard `S2` build, `spectator-view/8` (`#1191`/`#1199`/`#1201`), and settled cleanup *(required)* | Pixel-verified standard `S2` build (`8/8/8/8`, zero traits, zero extra skills, non-overpowered ratings); 100% 1:1 input provenance; zero lead inputs or hints; live read-only `spectator-view/8` observation during play (`GET / -> 200`, `/api/status -> 200`, run-scoped endpoints including cursor-paged `/working-state` with `intermediate_commits_without_bytes: 0`, `curator-runner-status/3`, Core 4 metrics, distinct `#runpick` `campaign-run/17` lineage labels, and `POST /api/status -> 403`; noting supervised viewer launches without `--sleep-consolidation FILE` so live Sleep summary reports `source_status: "not_configured"`); separate `$0` post-Sleep read-only viewer check launched with `.venv/bin/python -m harness.viewer --root .runtime/evaluations --runs .runtime/computer-sessions --sleep-consolidation .runtime/lineages/e4e994403a60315a6dacc35120068650/sleep/<SESSION>/sleep-summary.json --port <PORT>` verifying `source_status: "available"` and matching projected `sleep-consolidation/2` fields on `<SESSION>` (and `other_run` on any other session); and settled cleanup (`native_absence_verified: true`, `normal_native_exit_zero: true`). | Any standard-build, provenance, independence, closure, save-manifest, ADR 008 read-only/Pause, or `spectator-view/8` projection mismatch violation. | If no session produces a `sleep-summary.json` (aligned with Row 7), mark the post-Sleep viewer projection portion of Row 8 **Unexercised** (keeping `#387`/`#136` core open; contingency-eligible under Option A). |
| Opt. `#1154` player-host stream-start retry and diagnostics *(optional if unexercised)* | Every classified SSE stream-start error emits structured `provider-refusal` (`stream_start_error: true`, `body_read: true`, no raw body leak); when all host retry-gate inputs (`tools/player_host/host.mjs`: classifier, `x-should-retry`, remaining retry budget, `60 s` request deadline, and finish-up/stop state) are present in sealed telemetry, retries execute whenever the gate permits without supersession and never run when forbidden (scoring refusal diagnostics independently of retry eligibility). | Unstructured/missing `provider-refusal` on a classified SSE start error, a skipped retry when sealed telemetry establishes all gate inputs permitted retry without finish-up/stop supersession, an ineligible retry outside those bounds, or raw refusal body leak. | Zero upstream classified SSE stream-start errors encountered naturally; if an HTTP 200 SSE refusal omits a gate input such as `x-should-retry` from sealed telemetry, mark retry eligibility **Unverified** while still scoring the refusal diagnostic independently. |
| Opt. `#1155`/`#1125` Flex backoff, retry, and escalation *(optional if unexercised)* | Non-blocking exponential Flex deferral backoff (`30->60->120->240->300 s`), at most one live-ingestion SSE `429` retry (`0` on hygiene), opt-in `flex -> default` escalation after 3 consecutive deferrals (`2` windows / `600 s` cooldown), and deferred hygiene excluded from `hygiene_failed`. | Permanent runner halt on short-burst deferrals, hygiene retry `> 0`, escalation exceeding cooldown bounds, or deferred hygiene counted as `hygiene_failed`. | Zero upstream Flex `429` deferrals encountered naturally. |
| Opt. `#1165` in-lease pre-dispatch transport recovery *(optional if unexercised)* | Triggered strictly on clean pre-dispatch transport/provider abort with `0` unknown mechanical operations, verified quiescence, intact Board digest transfer, and within `recovery` bounds (`consecutive_failures: 5`, `failures_per_hour: 30`, `backoff_seconds: 10`). | Recovery attempted after unknown delivery or Emergency Pause, Board digest mismatch, or exceeding recovery bounds. | Zero eligible pre-dispatch transport aborts encountered naturally. |
| Opt. `computer-session/2` disk-pressure oldest-unpinned frame eviction *(optional if unexercised)* | If free disk space minus WAL approaches `finish_bytes`, oldest unpinned frames outside `recent_frame_seconds` are marked `evicted` while active pins and latest view stay intact, issuing `finish-up-request/1` (`disk-pressure`) if eviction exhausts eligible frames. | Evicting an unsettled, recent, or pinned frame, or corrupting SQLite WAL/store integrity. | Local free space never triggered eviction pressure (covered deterministically offline by `tests/test_continuous_play_scale.py`). |
| Opt. Read-only `/curator/session/<id>` spectator probe & natural `history_*` reads *(optional if unexercised)* | Every probed live `GET /api/view/run/<run>/curator/session/<id>` returns `HTTP 200` matching sealed session artifacts with zero side effects; any natural `history_*` read or `derived_from_history` extraction cites verified lineage provenance. | Non-`200` on an eligible session ID, artifact mismatch, side effect, or ungrounded history citation. | Zero eligible probes or natural `history_*` reads occurred during the campaign. |

Never launch a contingency session solely to chase an optional naturally triggered row.

## Batched post-run checks

All run offline over the single sealed campaign at `$0` marginal cost:

- `#164`: live reflection latency and single-pool broker `spend-reserve-reached` / `reserve-protected` behavior (`tools/host_analysis.py` and `ledger.sqlite3`).
- `#1178`: offline Wake Error Token Density trigger check computed directly from sealed `actors/actor-*/host.jsonl` traces per the owner's [lineage, spend and sleep contracts decision](../decisions/owner-decisions.md#lineage-spend-sleep-contracts-1166-1178) (unique `context-manifest` to tool-result join, exact `error_tokens * 20 >= foreground_prompt_tokens` `>= 5%` threshold, and incomplete-evidence suppression whenever any manifest is missing, join is ambiguous, or denominator is unusable/zero; `sleep-consolidation/2` no longer emits `wake_error_density` inside `sleep-summary.json`).
- `#384`: observational stated-intent audit (`tools/host_analysis.py` and `tools/memory_measure.py` over `intent` and optional `cites` tool-call coverage) against `#384`'s reopen criterion.
- `#336`: multi-day `spectator-view/8` responsiveness and human-investigation observation (endpoint timings, `4 MiB` cap check, and whether investigating multi-day recorded runs causes material human navigation friction).
- `#290`: read-only trace audit of key tokens (attended human takeover stays out of `#1170`).
- Passive reopen-trigger checks: `#457` (store-representation or entity-graph defect surviving `#1168`/`#1186`; mid-lineage rewind remains on separate restore-study approval), `#177`/`#465` (recurring routine stretches surviving `#1139` steering and `operational-notes/2`), and `#666` (recurring curator or memory-representation failure surviving `#1168`/`#1186`/`#457`).

## Offline verification

At `$0`, against clean `main` (`9f53f7d09434d20e789d8b371727fe85ffa075e7`):

- **Compiled SDL adapter:** `build.json` and the three serialized fixture qualifications (`qual-native`, `qual-pipeline`, `qual-lock`) all passed (`passed: true`); hashes and exact scopes are recorded under [Compiled SDL adapter on `9f53f7d0`](#compiled-sdl-adapter-on-9f53f7d0).
- **Cap-free continuous-play, 72-hour scale, spend broker, and rolling Sleep offline suites:** `.venv/bin/python -m pytest -q tests/test_continuous_play_scale.py tests/test_computer_runtime.py tests/test_campaign_player.py tests/test_spend_authorization.py tests/test_spend_broker.py tests/test_sleep_consolidation.py` — **`275 passed` in `108.79 s`**, covering the 72-hour synthetic multi-day scale fixture (`262,144` operations, `131,072` native publications, `1,024` actors), `computer-session/2` oldest-unpinned frame eviction, same-process actor rotation and handoff, single-pool `spend-authorization/2` + `tools/spend_broker.py` best-effort settlement, and rolling Wake-segment `sleep-consolidation/2` with six-field `operational-notes-head/1` CAS.
- **Frozen configuration validation:**
  - Generated a project-local MCP template via `.venv/bin/python -m tools.configure_player_tools --template --output <tmp>/mcp-template.json` and validated the exact frozen `player-host/15` `route.json` with `node tools/player_host/run.mjs validate --config <tmp>/route.json --mcp-config <tmp>/mcp-template.json --model openai/gpt-6.1-terra --effort medium` (`exit 0`).
  - Validated the exact frozen `curator-runner-config/4` JSON via `tools.curator_host.live_runner.read_config` against `.runtime` (SHA-256 `9d4d91b9de62532dd139f98aa922262d83b504f4b3ef2102fa196a20d734ea9a`, `arm=terra`, `service_tier=flex`, `HygieneSettings(enabled=True, min_windows=3, max_unexamined_steps=25, max_requests=8, wall_seconds=150, max_consecutive_failures=2)`).
  - Validated the exact frozen `lineage-config/1` JSON via `tools.lineage_head.validate_lineage_config` (`lineage_key=e4e994403a60315a6dacc35120068650`) and `campaign-run/17` labels, context, and bounds via `tools.campaign_package.{labels,_bounds}` and `harness.trace.projection.valid_context`.
- **Document, host-neutrality, attempts-ledger, and fast checks:** `.venv/bin/python -m tools.documents`, `.venv/bin/python -m pytest -q tests/test_documents.py tests/test_coding_agent_attempts.py tests/test_host_neutrality.py`, and `.venv/bin/python tools/check.py --fast` passed after regenerating `docs/acceptance/index.md`.
- **Deferred to launch time:** full `tools.campaign_package` preflight and manifest hashing on the Session 1 package directory run after this freeze PR merges, `launch_sha` is known, and the owner grants fresh finite `C-SPEND` approval for Stage 2.
