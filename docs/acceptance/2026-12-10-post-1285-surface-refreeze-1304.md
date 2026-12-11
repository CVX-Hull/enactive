---
owner: lead
status: historical
kind: measurement
date: '2026-12-10'
scope: 'Stage 1 $0.00 surface refreeze and contract-drift cleanup for #1304 Attempt 2 (revising docs/player-guide.md batching discipline under active threat and tools/curator_host/prompt.md answer-first standalone facts after Attempt 1 Stop Rule 3 death forensics, aligning docs/contracts/curator.md and docs/contracts/spectator-view.md with curator-runner-status/3 hygiene/rate_breaker fields, pinning renewed SHA-256 digests and fresh unseen lineage post-1285-multi-day-validation-1304-r2, preserving 20ab673f as untouched Attempt 1 baseline, zero code/schema/native/dependency edits, strictly $0.00 spent)'
---

# Post-`#1285` surface refreeze and runner-status drift fix (#1304, Attempt 2 prep)

## At a glance

- **Strictly `$0.00` spent:** zero paid API calls, zero live CDDA launches, zero `spend-authorization/3` envelopes created, and zero production code, schema, native, or dependency changes from `6efd0e16` / `20ab673f` / `9b48d5b4`.
- **Why this refreeze exists:** Forensic inspection of the sealed Attempt 1 logs (`eb66f9e287704f8b8eb4c4452ee43fca`, Stop Rule 3 character death at `2.308 h` / `409` turns, `$2.7303812` locally settled on revoked `auth-1304`, zero rollover) identified two `P-GENERALITY` LLM-surface improvements alongside the minor `curator-runner-status/3` contract drift surfaced during Attempt 1's independent audit:
  1. **`docs/player-guide.md` (`L37–L45`):** In `request-390`, with Safe Mode already instructed to ignore the pursuing Z-9 and crashes already heard outside the stationary sedan, Elias sent `20` consecutive `.` wait actions in one `computer_input` batch (`10:17:33 AM` → `10:17:53 AM`, jumping straight from `Mild pain` to `Distressing pain` + grab before receiving an intermediate frame; melee turns `request-391`–`396` also batched `3`–`5` `n` keys, typing `"nnn"` into the postmortem last-words prompt). Tightened the general batching rule to batch only while the next input remains the intended choice after plausible results of the previous one, and to send one consequential input and inspect its returned frame under active threat, fragile protection, rapid resource loss, or after dismissing a warning.
  2. **`tools/curator_host/prompt.md` (`L153–L156`):** In Attempt 1, `trailhead-road-sedan-condition-sighting` recorded `Acceleration: 0 mph/s` and `vehicle tank (60 L) marked draining` in sentences 2–3 while opening with a bare existence sentence (`"A sedan was on the road south of the trailhead cabin."`), so the briefing `index` preview omitted the vehicle's non-drivable condition (`request-386` wasted `^`). Extended the existing answer-first rule to standalone facts so sentence one carries the observed decision-changing condition, reading, or constraint while preserving uncertainty.
  3. **`docs/contracts/curator.md` (`L631–L662`) and `docs/contracts/spectator-view.md` (`L715–L724`):** Aligned both contracts with the implemented `curator-runner-status/3` and `curator-runner-poll/2` shapes (`harness/curator/runner.py:596-613`, `harness/viewer/curator_runner.py:51-61`, `web/app/{curator,records}.js`): shared `hygiene: {state, last_version, pending_count}` summary, `rate_breaker: {state, failures, open_until_wall}`, and `hygiene_trigger` (`digest`, `reasons`, `counts`) on `examined.jsonl` `session_kind: "hygiene"` `start` rows.
- **Baseline separation:** Clean `main` `20ab673f` remains the untouched historical baseline for `#1304` Attempt 1 ([Attempt 1 measurement](2026-12-10-post-1285-multi-day-validation-20ab673f-1304.md)). Any future `#1304` Attempt 2 on this merged commit is classified as a **revised surface** on fresh unseen lineage **`post-1285-multi-day-validation-1304-r2`** (`lineage_key = 3e18e517ea7dd2c11c06702af3de2f6a`) under a separate finite owner `C-SPEND` authorization (`auth-1304-r2`, zero rollover from revoked `auth-1304`).
- **Held strictly at `$0.00`:** No `auth-1304-r2` envelope and no live CDDA launch occur until this PR merges on green CI and the owner grants explicit fresh finite Attempt 2 `C-SPEND` approval.

[Issue #1304](https://github.com/CVX-Hull/enactive/issues/1304) · [Parent outcome #445](https://github.com/CVX-Hull/enactive/issues/445) · [Original Stage 1 freeze (`6efd0e16`)](2026-12-10-post-1285-multi-day-validation-freeze-and-price-1304.md) · [Attempt 1 measurement (`20ab673f`)](2026-12-10-post-1285-multi-day-validation-20ab673f-1304.md) · [LLM surfaces contract](../contracts/llm-surfaces.md) · [Curator contract](../contracts/curator.md#live-runner-status) · [Spectator view contract](../contracts/spectator-view.md#curator-runner-status)

## Renewed frozen digests and unchanged boundaries

All production runtime code, schemas, native adapter sources, rate card, prepared binary, continuous `prompt.txt`, preregistered Q1–Q4 criteria, Stop Rules 1–6, and dependencies remain byte-identical to the original Stage 1 freeze (`6efd0e16`) and Attempt 1 (`20ab673f`). Only the two LLM surfaces and two runner-status contract sections changed:

| File / artifact | Status vs. `6efd0e16` / `20ab673f` | Renewed SHA-256 |
| --- | --- | --- |
| `docs/player-guide.md` | **Updated** (batching discipline under hazard) | `7842c132d25cbda8cb0b1eae2e785fc0d2f0f60ef76a0ea4771eea9475252ca9` |
| `tools/curator_host/prompt.md` | **Updated** (answer-first standalone facts) | `2567aef0403085307a24190ebcaae12231664dac83dd396f1f0b76d6d179dbc3` |
| `docs/contracts/llm-surfaces.md` | Unchanged | `deba85be146fd460e03b636295601cec24da054aa8244820887c1ebae6c6642f` |
| `data/curator/openrouter-prices-2026-11-08.json` | Unchanged | `d3d6dcb898e9967fa7343272516e0f66403e21f9bfcf6fe509b9c7f9c5714a4e` |
| `docs/contracts/curator.md` | **Updated** (`curator-runner-status/3` drift fix) | `5d1ac88ae2fb4555953854998254eeddb22e39c8c0d6b1da324edae6023ad87e` |
| Frozen `prompt.txt` (`4,445` B) | Unchanged (carried forward verbatim) | `701b0960699064d9715e9c2e6729807c4401c1d50d05d48d140efae49463fa6e` |
| `.runtime/Cataclysm.app/.../cataclysm-tiles` | Unchanged (`CDDA 0.I-1`) | `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8` |
| Native inputs (`build_computer.py`, `bridge.mm`, `fixture.cpp`) | Unchanged | `2e703ce9...`, `ca9626da...`, `9ef59526...` |

## Fresh Attempt 2 lineage, pre-launch gate, and `C-SPEND` options

- **Fresh unseen lineage:** `post-1285-multi-day-validation-1304-r2` (`labels.world = labels.lineage = "post-1285-multi-day-validation-1304-r2"`, `lineage_key = 3e18e517ea7dd2c11c06702af3de2f6a`), starting with empty `delivered-knowledge/6`, `player-source-index/2`, `player-working-state/3`, and `.runtime/knowledge/post-1285-multi-day-validation-1304-r2`, with live Sleep held **OFF** (`player` + `curator` paid lanes only).
- **Pre-launch qualification before Attempt 2 Session 1:** Once this PR merges on green CI and fresh finite owner `C-SPEND` approval is granted, the lead verifies zero diff from these frozen digests on clean `launch_sha`, builds `.runtime/computer-builds/<launch_sha>/` and re-runs all three serialized macOS SDL fixture qualifications (`qual-native`, `qual-pipeline`, `qual-lock`), verifies clean `.runtime/` transient directories and `243/243` sealed evidence consistency, creates `auth-1304-r2` with a fixed UTC `--expires-at`, and during live play retains field-level `/working-state` `ready_when` and `/knowledge` `BriefingText` `kind`/`fact_ids` parity checks in `spectator-parity-check.json` (closing the verification gap noted in Attempt 1).
- **Finite Attempt 2 `C-SPEND` options (zero rollover from revoked `auth-1304`):**
  - **Option A — Fresh `$48.00` multi-day rolling envelope (recommended):** `finish_reserve_usd: "3"`, `72 h` UTC window, up to `12` sessions, scheduled intermediate finish-ups at `$8.00–$10.00` conservative spend for `2–3` clean Resumes; expected actual spend `$14.00–$28.00`.
  - **Option B — Fresh `$24.00` bounded medium rolling envelope:** `finish_reserve_usd: "2"`, `48 h` UTC window, up to `6` sessions, S01 finish-up at `<= $7.33` (`$5.00–$6.00` target) for `1` clean Resume; expected actual spend `$8.00–$18.00`.
  - **Option C — Hold at `$0.00`:** keep `#1304` open in `Ready` / `decision-needed` with zero new spend.

## Offline verification (`$0.00`)

- `pytest` (`tests/test_llm_surfaces.py`, `tests/test_host_neutrality.py`, `tests/test_curator_runner.py`, `tests/test_viewer_frame.py`): **`131 passed`** in `23.28 s`.
- Node `C-LLM-SURFACES` (`tools/player_host/test/llm-surfaces-matrix.test.mjs`, `tools/player_host/test/control-and-finish.test.mjs`, including `dump-payloads.mjs --dump`): **`48 passed, 0 failed`** in `18.95 s`.
- `tools/documents.py --write`, `tests/test_documents.py`, `tests/test_coding_agent_attempts.py`, and `tools/check.py --fast` run before commit and cross-family document review; because this PR modifies `docs/player-guide.md`, hosted CI routes to the full behavioral profile (`docs/contracts/llm-surfaces.md`).
