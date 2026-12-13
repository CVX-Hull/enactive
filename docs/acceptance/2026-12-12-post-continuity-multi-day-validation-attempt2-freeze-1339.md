---
owner: lead
status: historical
kind: measurement
date: '2026-12-12'
scope: 'Renewed $0.00 post-#1353 Attempt 2 pre-launch freeze for #1339 Stage 2 (parent #1312 / #445) on clean main 24c00a70 (PR #1355), verifying zero watched-path diff beyond #1353 (tools/lineage_head.py and harness/evaluation/core/sources.py), conforming 33-char label post-continuity-multi-day-1339-r2 (lineage_key 4aa42a6e04bfb0d6b7ac789cc21c2d30), clean .runtime/ userdir/transient state, 75 GiB free disk, 253/253 sealed evidence integrity, and unchanged Stage 1 Q1–Q5 scorecard, Stop Rules 1–6, and Option A $48.00 spend gates (auth-1339-r2; live Sleep OFF; zero live launches or spend during freeze)'
---

# Post-continuity multi-day live validation Attempt 2 renewed freeze (#1339)

## At a glance

- **Why renewed:** Stage 1 ([`474848da`, PR `#1350`](2026-12-12-post-continuity-multi-day-validation-stage1-freeze-1339.md)) requires a renewed and re-verified freeze after any code change before launch, and the [12 December 2026 Option A Attempt 2 owner decision](../decisions/owner-decisions-archive.md#approve-1339-attempt2-option-a-and-tooling-fix-2026-12-12) (`c768945b`, [PR `#1354`](https://github.com/CVX-Hull/enactive/pull/1354)) explicitly gates `#1339` Stage 2 Attempt 2 on `#1353` merging green, a renewed Attempt 2 freeze against the merged post-`#1353` launch SHA, and exact-HEAD native SDL re-qualification.
- **Strictly `$0.00` spent:** zero live CDDA launches, zero paid API calls, zero `spend-authorization/3` envelopes created, zero visual PNG reads (`0` frames viewed), and zero code/schema/prompt edits in this freeze PR.
- **Exact watched-path delta (`bd77b6f6` → `24c00a70`):** Only the two bounded `#1353` ([PR `#1355`](https://github.com/CVX-Hull/enactive/pull/1355)) files changed across all Stage 1 watched paths (`harness/`, `tools/`, `native/`, `schemas/`, `web/`, `data/curator/`, `docs/player-guide.md`, `docs/contracts/llm-surfaces.md`, `pyproject.toml`, `requirements*`, `package*.json`, `tools/player_host/package*.json`, `tools/curator_host/package*.json`): `tools/lineage_head.py` (`1–40` printable ASCII nonblank `WORLD_LABEL` enforcement) and `harness/evaluation/core/sources.py` (verified lock-free sealed-store read path when `store-read.lock` is absent and `store_seal.sealed: true` with non-negative integer `settled_through`). Every schema, prompt, guide, native source, player host, curator host, spectator, rate card, and dependency file is byte-identical to Stage 1 (`bd77b6f6`).
- **Conforming Attempt 2 lineage identity:** `labels.world` = `labels.lineage` = `post-continuity-multi-day-1339-r2` (`33` printable ASCII characters, validated under `tools/lineage_head.py` and `tools/campaign_package.py`), `lineage_key` = `4aa42a6e04bfb0d6b7ac789cc21c2d30`, persisted `lineage-config/2` `config.json` SHA-256 = `f7a9a182323e23347dd20af4c086717a33e8e016d0a5eb56405da0c29b83ab3b` (identical to Attempt 1 except for the conforming label and `lineage_key`).
- **Unchanged governance:** Stage 1's frozen `prompt.txt` (`701b0960...`, `4,445` bytes), `player-host/18` (`openai/gpt-6.1-terra`, `medium`, `59/20`, lossless WebP wire projection, `only`/`order`: `["openai", "azure"]`), `curator-runner-config/4` (`terra`, `flex`, `40/60`, `demand_steps: 20`, `72dedef5...`), `storage.pin_all_frames: true`, live Sleep OFF (`0` `sleep`-lane requests, `operational-notes-head/1` absent), disjoint Q1–Q5 scorecard, Stop Rules 1–6, 4-step Q4 sealing sequence, Option A `auth-1339-r2` envelope (`$48.00` local admission limit, `$3.00` finish-up reserve, `72 h` fixed UTC window from planned Session 1 launch, up to `12` sessions, `2` scheduled clean Resumes, zero rollover), and unseen-trace handoff to `#1323` before `#164`/`#1329` (only if Q5 passes) remain unchanged.

[Issue #1339](https://github.com/CVX-Hull/enactive/issues/1339) · [Closed blocker #1353 (`24c00a70`, PR `#1355`)](https://github.com/CVX-Hull/enactive/pull/1355) · [Option A Attempt 2 owner approval (`c768945b`, PR `#1354`)](../decisions/owner-decisions-archive.md#approve-1339-attempt2-option-a-and-tooling-fix-2026-12-12) · [Stage 1 freeze and pricing (`474848da`, PR `#1350`)](2026-12-12-post-continuity-multi-day-validation-stage1-freeze-1339.md) · [Attempt 1 record (`f6fa803c`, PR `#1352`)](2026-12-12-post-continuity-multi-day-validation-9264cf7f-1339.md)

## Verified post-`#1353` baseline (`24c00a70`)

Code baseline: clean `main` at `24c00a704cc05745ba43e86467c99f9d61a55d65` (`source_dirty: false`). Between this freeze PR's merge SHA (`launch_sha`) and `24c00a704cc05745ba43e86467c99f9d61a55d65`, the lead verifies **zero diff** across every Stage 1 watched path before launching Session 1.

| File | SHA-256 on `24c00a70` | Status vs Stage 1 (`bd77b6f6`) |
| --- | --- | --- |
| `tools/lineage_head.py` | `9561171febdb9ecce7829fc275f5d103fe8ea370806615ff696f184f16e5eab6` | Updated by `#1353` (`PR #1355`) |
| `harness/evaluation/core/sources.py` | `6fc9001520532404129be332d5886b29943d2d1c9a0be7c712dc167eba70bd86` | Updated by `#1353` (`PR #1355`) |
| `docs/player-guide.md` | `910e900425d4c519d79db0e346c20beda6e9e826268fd8969671fc6284029b68` | Unchanged |
| `docs/contracts/llm-surfaces.md` | `3522fbc7e27a32b87427b211cd38b544bde426f5073869d02410be5241cabae7` | Unchanged |
| `tools/curator_host/prompt.md` | `38f680895f8aa053428cb1382efcdef5657c1fccdcc39fe968c8f8f68c8c37f3` | Unchanged |
| `data/curator/openrouter-prices-2026-11-08.json` | `d3d6dcb898e9967fa7343272516e0f66403e21f9bfcf6fe509b9c7f9c5714a4e` | Unchanged |
| `harness/curator/check.py` | `651f9cad1f41947c30756354a49dfed6c7afee2263d0a93d817bb1c1665ef559` | Unchanged |
| `tools/build_computer.py` | `2e703ce93e70eea36cb00db04e90c41c5de4ab0b742744bddbae2c9aa613031b` | Unchanged |
| `harness/computer/native/bridge.mm` | `ca9626dabb0950585bae7500a2c2c0a290bc9840e6a1a84f9959df52f0fb502d` | Unchanged |
| `harness/computer/native/fixture.cpp` | `9ef59526df7ead548b44b7557cfed64b1b10ed1bf0cdf2bac103384969b388ca` | Unchanged |

## Clean runtime state and pre-launch gates

Verified clean on 12 December 2026 prior to native build and launch:

- Prepared windowed CDDA binary `.runtime/Cataclysm.app/Contents/Resources/cataclysm-tiles` (`CDDA 0.I-1`): SHA-256 `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8` (unchanged).
- `.runtime/user/config/` contains only the four prepared baseline files (`base_colors.json`, `fonts.json`, `imgui_style.json`, and `options.json` SHA-256 `132c5f3d4fd9cbcb9903bd6f547a8c9d654d7b5ff36c5d37be9db296f3d076d0`); Attempt 1's `debug.log`, `lastworld.json`, `achievements/`, `cache/`, and `templates/` entries were removed so `.runtime/user/{save,achievements,cache,templates,graveyard,memorial}/` are all empty (`0` entries).
- `.runtime/{computer-sessions,spend-authorizations,lineages,knowledge}/` are all empty (`0` entries).
- Workspace volume free space: `75 GiB` available (`>= 10 GiB` required for `storage.pin_all_frames: true`).
- `.runtime/evidence/` holds **`253/253`** sealed studies verified consistent via `.venv/bin/python -m tools.evidence verify --index-only` (and `253/253` full SHA-256 verification recorded in [PR `#1352`](2026-12-12-post-continuity-multi-day-validation-9264cf7f-1339.md)).
- Frozen Attempt 2 session package identity and configuration:
  - `labels.world` = `labels.lineage` = `post-continuity-multi-day-1339-r2` (`33` chars), `lineage_key` = `4aa42a6e04bfb0d6b7ac789cc21c2d30`, persisted `lineage-config/2` `config.json` SHA-256 = `f7a9a182323e23347dd20af4c086717a33e8e016d0a5eb56405da0c29b83ab3b`.
  - Carried-forward `prompt.txt` (`701b0960699064d9715e9c2e6729807c4401c1d50d05d48d140efae49463fa6e`, `4,445` bytes), `route.json` (`c06ce4b1206675be0a5981401cea3df90438b325831dcb957fbc2637da57dc5e`), and `curator-runner-config.json` (`72dedef50ca74ff415766ff40bb027aab8d2eb85ec829265cdfe480118d11b08`).
  - Session bundle naming (`<= 80` chars): `post-continuity-1339-<launch_sha8>-s01`, `s02`, …, and campaign bundle `post-continuity-1339-<launch_sha8>-campaign`.

Remaining pre-launch gates executed immediately after this freeze PR merges on green CI (strictly serialized away from `#290`):

1. Verify zero diff from `24c00a704cc05745ba43e86467c99f9d61a55d65` to clean `launch_sha` across all Stage 1 watched paths.
2. Build `.runtime/computer-builds/<launch_sha>/` at exact `launch_sha` (`build.json.source_commit == launch_sha`, `source_dirty: false`) and pass all three serialized macOS SDL fixture qualifications (`qual-native`, `qual-pipeline`, `qual-lock`, all `passed: true`) plus exact-HEAD `ENACTIVE_REQUIRE_BROWSER=1 .venv/bin/python -m pytest -v tests/test_live_path_dress_rehearsal.py` (`0 skipped`).
3. Re-verify clean `.runtime/` transient directories and `>= 10 GiB` free disk space on the workspace volume, verify an intact external OpenRouter API key credit cap, and save the pre-launch `/api/v1/key` usage snapshot.
4. Create `auth-1339-r2` (`spend-authorization/3`, `--lineage-key 4aa42a6e04bfb0d6b7ac789cc21c2d30`, `--limit-usd 48`, `--finish-reserve-usd 3`, fixed absolute UTC `--expires-at` = `planned_first_launch + 72 h`), freeze Session 1 (`post-continuity-1339-r2-s01`) via `tools.campaign_package.freeze_manifest` + `preflight` (binding the newly qualified `bridge.dylib` SHA-256 and verifying the selected `prompt.txt`, `route.json`, `curator-runner-config.json`, and persisted `config.json` hashes match the frozen digests above), and launch supervised windowed play.
