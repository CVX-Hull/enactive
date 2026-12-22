---
owner: lead
status: historical
kind: study
date: '2026-12-22'
scope: '#1475 Stage 0 & Stage 1 full retrospective and persistence audit across #1471 -> #1475 (PR #1474 through PR #1481): three-track independent audit of active-doc/tracker drift, 45-row attempts-ledger telemetry and model-routing calibration, offline custody/SHA-256 verification, promotion of Bilibili native-viewing visual grammar to tracked docs, session-transcript forensics (645e28c5), and Stage 2 open design questions'
---

# `#1475` Stage 0 & Stage 1 full retrospective and persistence audit (`#1471` → `#1475` v1–v5)

## At a glance

- **Stage 1 v5 Audio Gate cleared; Stage 2 held for next-steps discussion:** After listening to Stage 1 v5 (`PR #1481`, `e25d2bc2`, `Bella`, `4 min 45.2 s`, `series_episode`), the owner gave positive sign-off (*“This sounds good to me now.”*) and directed a **full retrospective and persistence check** — explicitly including review of our own conversation/session log — **before** discussing Stage 2 next steps ([archived Stage 1 v5 & D1–D3 ruling](../decisions/owner-decisions-archive.md#used-stage1-v5-audio-gate-and-d1-d3-rulings-1475-2026-12-22)). Frozen `morgan_radio_edit_v5.json` (`c81dec805cd403c0`) and `audio_v5/morgan_hale_the_blocked_road_v5_master.mp3` (`929eec52e1e3ce9f`) remain locked (`do_not_resynthesize_without_owner_feedback: true`), and Stage 2 visual rendering remains on hold pending that discussion.
- **Three-track parallel read-only audit:**
  1. **Track A (`codex / gpt-6.2-sol / medium`, `135 s`):** Audited active docs, contracts, decision logs, and GitHub trackers (`#143`, `#1471`, `#1475`, `#1461`, `#191`). Found and reconciled stale Stage 0/1 evidence in `docs/overview.md`, missing forward link in `docs/charter.md`, `C-SECRETS` offline-tool wording in `docs/controls.md`, missing `setup.md` route in `docs/documentation.md`, missing archived ruling for `D1–D3` + v5 Audio Gate clearance, and stale `#1471` references across `#143`, `#1461`, `#191`, and closed `#1471`.
  2. **Track B (`claude-code / claude-sonnet-5-5 / medium`, `94 s`):** Audited all `45` `#1471` + `#1475` rows in `data/evaluation/coding-agent-attempts.jsonl` (`rows 2466–2510`, `11,655 s` wall time, `245` confirmed / `5` rejected findings, `0` repairs), verified `8/8` `v5_artifacts` SHA-256 hashes, `18/18` offline pytest, zero leaked secrets, `sealed-key.json` (`chmod 444`, unopened), exact `audio_v5` word-timestamp lock (`730` words, `+1.5 s` master offset), and surfaced that Bilibili visual timing details lived only in git-ignored `.runtime/` (promoted below).
  3. **Track C (`codex / gpt-6.3-astra / medium`, `122 s`) + Lead `transcript_full.jsonl` verification:** Audited the full session transcript (`645e28c5`, `1,317` JSONL entries when the digest was captured, `20` verbatim `USER_INPUT` turns, `3` compactions at entries `336`, `797`, and `1203`, `30` non-zero tool/command events) and authenticated both structured `ask_question` exchanges verbatim (`lines 272–273` and `736–737` of `transcript_full.jsonl`). Caught and restored the omitted second half of Turn `905` (high-level AI objectives, system behavior, interesting memory, strategic context, viewer orientation, and prohibition on stream-of-consciousness/event-log storytelling) plus native viewing for reference-video research in `docs/decisions/owner-decisions.md`.

[Issue #1475](https://github.com/CVX-Hull/enactive/issues/1475) · [Parent outcome #143](https://github.com/CVX-Hull/enactive/issues/143) · [Archived Stage 1 v5 clearance](../decisions/owner-decisions-archive.md#used-stage1-v5-audio-gate-and-d1-d3-rulings-1475-2026-12-22) · [Stage 1 v5 study](2026-12-22-multi-format-series-episode-audio-gate-1475.md)

---

## 1. Iteration arc & durable storytelling principles (`#1471` → `#1475` Stage 1 v1–v5)

Each Stage 1 iteration resolved a concrete viewer failure mode rather than cosmetic churn:

| Stage / PR | Trigger from owner viewing / listening | Durable principle settled |
| --- | --- | --- |
| **`#1471` Stage A → B (`PR #1474`, `PR #1476`)** | Six ~`90 s` shot-first `.mp4`s felt like disconnected screenshots and sentences with a teleporting car; earlier text literature was no golden source. | **Story-First Continuous Radio Edit + Hard Human Audio Gate** before video rendering; persistent oriented **Living Spatial Canvas** with dimmed-surround spotlighted `raw_capture` insets; real consistent illustrated panels; shared Keychain credentials (`Stage 0`, `tools/credentials.py`, `PR #1477`); mandatory direct playback QA. |
| **Stage 1 v1 → v2 (`PR #1477` → `PR #1478`)** | Pure in-world `George` audio was much better, but omitted the AI-playing & system-behavior dimension; owner pointed to Bilibili `UID 3747560994900534` and mandated native video watching. | **Dual-layer storytelling** pairing enacted survival action with verifiable AI/system behavior (`G1–G4` guarded `T1` contradiction + archival-quote acoustic framing + hard silence drops) and **native viewing for reference research**. |
| **Stage 1 v2 → v3 (`PR #1479`)** | Needed a warmer, more personal presentation, a good female voice (`Bella` selected from 7 native auditions), and higher-level orientation (AI objectives, systems, memory, strategy — not a stream of consciousness or event log). | **Warm personal female narrator (`Bella`)** + **higher-level viewer orientation** anchored to verified campaign ground truth (`morgan_v3_ground_truth.json`). |
| **Stage 1 v3 → v4 (`PR #1480`)** | High-level telemetry swung into unmotivated technical reporting (`2,028` decisions, `43` resets) and an elevating closing moral. | **Genre-fit over technical reporting** (CDDA = grounded **survival show** starring an AI contestant; other `#191` games adopt their own natural genre), **intentional story-motivated AI details only**, and **zero moralizing or elevation**. |
| **Stage 1 v4 → v5 (`PR #1481`)** | Premise and opening felt rushed (`28 s`); videos should not be forced into one short length. | **Unhurried premise & opening** (`b01` `31.6 s` + `b02` `37.6 s`) and **multi-format support** (`7` game-neutral `FORMAT_PROFILES` in `verify_radio_edit.py` as an extensible engineering taxonomy — not an exhaustive owner-imposed cap). |

**Owner rulings vs. engineering choices (kept explicit for Stage 2):** Owner rulings mandate continuous audio before visuals, warm personal female voice, selective high-level orientation, survival-show genre-fit for CDDA (adapting per `#191` game), zero moralizing, unhurried opening, flexible multi-format support, native playback for both rendered outputs and reference research, universal selective editing, and consistent Keychain credential management. Specific engineering choices — the exact `7` named `FORMAT_PROFILES` bounds, `Bella` voice selection, exact `70% / 26%` canvas ratios, toggleable provenance rail, and `Plan vs. Reality` stamps — remain adjustable during Stage 2 design so they serve viewer understanding without recreating a technical report.

---

## 2. Quantitative attempts-ledger & model-routing retrospective (`rows 2466–2510`)

Across `#1471` (`13` runs, `5,626 s`) and `#1475` Stage 0 + Stage 1 v1–v5 (`32` runs, `6,029 s`), `45` delegated runs totaled `11,655 s` (`~194 min`), `21.6 M` input, `44.7 M` cached, `1.50 M` cache-write, and `0.91 M` output tokens (`5` `merged`, `38` `used`, `2` `not_used` — `hand_back: failed` quota limit at `3 s` row `2475` and `hand_back: timed_out` at `901 s` row `2477`, `0` `repairs`, `0` `false_report`):

| `(Coding agent, model, effort, role)` | Runs | Wall s | Input / cached / output | Confirmed / rejected | Empirical takeaway |
| --- | ---: | ---: | --- | ---: | --- |
| `Codex / gpt-6.3-astra / high` reviewer | `11` | `1,601` | `9.5 M / 8.7 M / 58.9 k` | `42 / 0` | Fast, zero-fabrication opposite-family primary R1/R2 doc reviewer (`77–137 s` on v4–v5). |
| `Codex / gpt-6.3-astra / medium` reviewer | `7` | `952` | `3.5 M / 3.1 M / 36.6 k` | `104 / 0` | Highest-ROI pre-synthesis truth judge (`0` rejections; includes `46` `#1471` findings in row `2469`; caught both v4 Blocking defects before ElevenLabs spend). |
| `Codex / gpt-6.3-astra / high` explorer | `1` | `901` | `0 / 0 / 0` | `0 / 0` | Timed out at the `900 s` cap with no final reply (`row 2477`, `not_used`), confirming timeout budgeting guidance. |
| `Claude Code / claude-sonnet-5-5 / medium` reviewer | `6` | `1,137` | `186 / 6.18 M / 137.9 k` | `84 / 5` | Strong paired second-family register/chronology judge (`5` minor/stylistic rejections; matches routing tier below Astra/Sol). |
| `Claude Code / claude-opus-5-5 / high` explorer/worker/reviewer | `8` | `3,372` | `340 / 17.22 M / 403.8 k` | `15 / 0` | Reliable flagship creative script author (`3/3` clean v3–v5 drafts) and strong opposite-family reviewer when Codex authored code. |
| `Codex / gpt-6.2-sol / medium` worker & `high` explorer | `6` | `2,191` | `7.91 M / 7.43 M / 95.1 k` | `0 / 0` | Dependable check-backed Python/HTML implementation (`0` repairs) and trace forensics. |
| `Antigravity / gemini-4-neon` (`xhigh`) & `gemini-helium`/`gemini-4-hydrogen` explorers | `6` | `1,501` | `688 k / 2.09 M / 178.6 k` | `0 / 0` | Effective for native multimodal video research (`rows 2491–2493` provide the first local `gemini-helium` data points). |

- **Highest-ROI practice:** Running paired opposite-family truth audits (`gpt-6.3-astra / medium` + `claude-sonnet-5-5 / medium`) caught `98` confirmed script/chronology/receipt defects **before** calling ElevenLabs across Stage 1 v1–v5 at `$0.00` TTS rework cost (plus `6` post-synthesis findings in Stage 1 v1, row `2483`, including v4's two Blocking defects before synthesis). **Known gap carried into Stage 2:** neither v4 nor v5 ran a post-edit R2 truth-judge pass before synthesis; Stage 2's final audiovisual audit must verify the actual frozen delivered cut end-to-end.

---

## 3. Promoted Bilibili native-viewing visual grammar (for Stage 2)

Promoted from `.runtime/evaluations/video-story-first-1475/bilibili-study/SYNTHESIS_NOTES.md` (natively watched across `BV1JkWH64ESy` `5.46M`, `BV1D3Hx6jEzy` `502K`, and `BV13jC1z3Efb` `750K` on `UID 3747560994900534`) so Stage 2 design does not depend on an untracked file:

1. **Persistent low-noise oriented spatial canvas (`Diplomacy`):** Keep a persistent spatial map/layout canvas (~`70%` frame working reference) + compact top day/phase strip so viewers never lose spatial orientation; treat any optional provenance rail (~`25–28%` reference) selectively so it clarifies motives/contradictions without turning the survival show into a technical report.
2. **Plan-vs.-Reality visual stamps (`Diplomacy mid 02:32–02:55`):** Briefly pin a compact stated AI expectation beside the action and stamp green `✓ Observed` vs. red `✗ Actual` only on high-payoff comedic or strategic collisions (e.g., excavator stationary start-stop, `169.75 lb` oven cargo slot, empty-vs.-loaded trunk, `T1` double-spear contradiction).
3. **Guided `raw_capture` spotlights & brief 2-second process reversals (`Bridge climax 01:30–04:44`, `Single-AI open 02:17–03:37`):** Mount every raw gameplay PNG inside the host design system with a dimmed surround, focal spotlight, and pointer; anchor Curator/memory beats with tiny PiP gameplay insets and crisp visual timeline reversals rather than raw log dumps.
4. **Audio-locked visual punctuation (`Bridge open 00:21`, `mid 00:47`, `Single-AI open 00:59`):** Lock visual beats, camera travel, J/L-cuts, and stamp reveals directly to v5's four hard silence drops (`88.0–90.1 s`, `163.9–166.0 s`, `217.0–220.0 s`, `260.2–263.2 s`) and four archival-quote EQ windows (`82.9–85.1 s`, `139.9–142.4 s`, `164.3–165.7 s`, `260.6–264.5 s`).

---

## 4. Session-transcript forensics (`645e28c5`) & Stage 2 operational guardrails

Auditing `transcript.jsonl` (`1,317` lines when the digest was captured, `20` `USER_INPUT` turns, `3` context compactions at entries `336`, `797`, and `1203`) plus `transcript_full.jsonl` (`lines 272–273` and `736–737` authenticating both `ask_question` payloads verbatim) surfaced four concrete workflow lessons for Stage 2:

1. **Native viewing applies to BOTH rendered outputs and reference research:** The owner intervened five times (`turns 231, 642, 676, 677, 682`) to enforce actual video playback and permission to download reference clips. Every Stage 2/3 research or playback brief must report exact watched coverage and timestamped observations (and disclose any unwatched clips).
2. **Orchestrator discipline & thread focus:** At `turn 676` (resubmitted `9 s` later at `turn 677`), the owner intervened directly: *“remember your orchestrator role and keep this thread focused. I killed the tasks earlier so we can restart cleanly.”* Keep the Lead focused on decisions, bounded briefs, integration, and verification; reconcile interrupted tasks before restarting.
3. **Explicit milestone separation across compactions:** Separate *owner qualitative feedback*, *gate clearance*, and *execution authorization* in `STATE.md`/`state.json` and GitHub issues at every handoff so compactions never invent execution approval or drop requirements (as occurred with the second half of Turn `905`, now restored in `docs/decisions/owner-decisions.md`).
4. **Eliminate avoidable shell/script churn (`13/30` apparent inline-Python quoting errors):** `13` of `30` non-zero tool/command events (`43%`) were apparent Python inline `python3 -c` quoting / escaped f-string (`\"`) syntax errors recurring across all three compaction boundaries (plus `5` word-count retries and `2` delegate CLI flag typos). Avoid `\"` inside inline Python f-strings (use small script files or clean concatenation) and verify CLI flags/schemas before invoking commands.

---

## 5. Offline custody, Stage 2 reproducibility & non-destructive disk inventory

- **Verified Stage 2 lock (zero audio re-synthesis needed):**
  - `8/8` `v5_artifacts` SHA-256 digests in `state.json` match disk byte-for-byte; `test_stage1_radio_edit.py` passes `18/18` (`0.04 s`).
  - Exact v5 timing inputs ready for Stage 2: `audio_v5/morgan_hale_the_blocked_road_v5_word_timestamps.json` (`730` aligned words with `start_s`/`end_s` and `+1.5 s` offset `master_start_s`/`master_end_s` ending at `281.951 s`), `..._v5_beat_timestamps.json` (`9` beats), `..._v5_alignment.json`, `..._v5_audio_manifest.json` (`mix_telemetry` silence/EQ windows), and `..._v5_master.{mp3,wav}`.
- **Security & custody checks:** Zero `sk_`-prefixed tokens or raw key values found across `.runtime/evaluations/video-story-first-1475/` (excluding `.venv-dl`); `.runtime/evaluations/video-storyboard-1471/sealed-key.json` verified intact at `-r--r--r--` (`chmod 444`, unopened); `4` stale merged `origin/docs/*-1475` remote-tracking refs pruned cleanly.
- **Local disk inventory (zero files deleted — awaiting owner preference):**
  - `.runtime/evaluations/video-story-first-1475/` (`578 MB`): `bilibili-study/` (`299 MB`, including `229 MB` downloaded reference videos, `37 MB` slices, `39 MB` recreatable `.venv-dl`), `audio_v5/` (`63 MB` — **KEEP**), superseded `audio/` + `audio_v2`–`v4` (`~206 MB`, mostly uncompressed `.wav` masters), `ai-aspect-research/` (`4.5 MB` dead scratch from killed pre-restart run).
  - `.runtime/evaluations/video-storyboard-1471/` (`496 MB`, including `398 MB` rejected `/usr/bin/say` takes + `sealed-key.json` and `stage-a-hashes.json` which must stay intact).

---

## 6. Open Stage 2 design questions (ready for owner discussion)

1. **Stage 2 render scope:** Render the full approved **`4 min 45.2 s` Morgan Hale Episode One (`series_episode`)** as our Stage 2 `.mp4` first, or also render a short second-format or synthetic `#191` rail visual cut in the same stage?
2. **Visual canvas & provenance rail presentation:** Given the survival-show genre-fit ruling, should the default `.mp4` keep a **clean full-frame Living Spatial Canvas + occasional compact lined-paper AI-note / `Plan vs. Reality` overlays** (minimalist, broadcast-clean) rather than a permanent 26% side rail — or should we test a dedicated side rail / dual export?
3. **Illustrated dramatization panels (`DRAMATIZATION`) cadence & backend:** Use the built-in image generator (`$0.00` extra API spend) for ~`5–7` signature story-beat character/scene panels (with consistent Morgan Hale style-reference sheet) interleaved with the Living Spatial Canvas and dimmed-surround `raw_capture` spotlights, or keep a specific target panel count / external image option?
4. **Stage 3 acceptance & local cleanup:** Keep Stage 3 evaluation streamlined (mandatory end-to-end native playback QA + paired two-family `SVHalluc` audio-visual truth audit on the frozen delivered `.mp4` + direct owner viewing), and optionally prune pure scratch (`ai-aspect-research/`, `bilibili-study/.venv-dl`, superseded `v1–v4` `.wav` intermediates) while keeping `audio_v5/`, `audio_v1–v4` `.mp3`s (for the comparison player), and `sealed-key.json` intact?

---

## 7. Delegated retrospective accounting

All four `#1475` retrospective delegated attempts (`codex / gpt-6.2-sol / medium` Track A doc/tracker drift audit `135 s`, `claude-code / claude-sonnet-5-5 / medium` Track B custody/ledger/routing audit `94 s`, `codex / gpt-6.3-astra / medium` Track C session-transcript audit `122 s`, and clean-context opposite-family R1 document review `claude-code / claude-opus-5-5 / high`, `357 s`, **`APPROVE`**: `0` Blocking, `0` Important, `9` Minor — all `9/9` confirmed and applied prior to merge) are recorded in [the coding-agent attempts ledger](../../data/evaluation/coding-agent-attempts.jsonl).
