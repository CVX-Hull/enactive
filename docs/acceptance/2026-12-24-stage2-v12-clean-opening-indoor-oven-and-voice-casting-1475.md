---
owner: lead
status: historical
kind: study
date: 2026-12-24
scope: "#1475 Stage 2 v12 clean chronological opening, indoor kitchen oven panel, and cross-family AI voice casting"
---

# Stage 2 v12: Clean Chronological Opening, Indoor Kitchen Oven Panel, and Cross-Family AI Voice Casting (`#1475`)

## At a glance

- **Date:** 2026-12-24
- **Issue:** [#1475](https://github.com/CVX-Hull/enactive/issues/1475) (native child of [#143](https://github.com/CVX-Hull/enactive/issues/143); `#143` Chronicle/Video UI remains parked, `#1461` Stage 2 remains held at `\$0.00`, `#191` live second-game selection remains deferred, and `#1471` `sealed-key.json` remains unopened).
- **Baseline:** `6168f39a` (`PR #1495`, Stage 2 v11).
- **Governing Offline Contract:** `.runtime/evaluations/video-story-first-1475/video-direction-bible.md` (`video-direction-bible/2`, updated with §2.2 Clean Chronological Opening and §3.4 Cross-Family & Tier AI Model Voice Casting Architecture `voice-casting-architecture/1`).
- **Rendered Artifact:** `.runtime/evaluations/video-story-first-1475/video_stage2_v12/morgan_hale_episode1_terra_v12.mp4` (byte-identical copy of `episode.mp4`; `1280 × 720`, `30 fps`, H.264 `yuv420p` + AAC `48 kHz` stereo, `329.367 s` / `5:29.367`, `9,881` frames, `71,325,961` bytes, SHA-256 `41d99c088336457751efac048d6898d5233ee207b769e3f9e026ab5513383779`).
- **Compiled Timeline & Audio Master:** `resolved_timeline.json` (SHA-256 `94657763fc0eaee69c2b309a0f6d884691a5a28c6724a105f84fb44602befc48`), `morgan_hale_episode1_terra_v12_master.wav` (SHA-256 `a8737f0157b72cb24a8eca512f7d19503f5003f37814a2eb8bd0a0af29c45341`).
- **Incremental Spend:** `\$0.00` extra image API spend (1 new verified indoor kitchen oven panel `p16_v12.jpg` generated via built-in image generator, SHA-256 `1278ceca33eeebc341d45568db42718131308c452158fdf17db00dfe94bcea99`); 6-candidate voice audition + 6 bespoke Terra turns (`t06`, `t09`, `t14`, `t17`, `t22`, `t30`, `111` words) synthesized on the owner's Keychain ElevenLabs Creator subscription while reusing all 27 frozen Bella narrator turns byte-for-byte (`audio_v15/FREEZE.json` reported `222,958` characters before and after turn synthesis, observed delta `0`; finalized incremental subscription billing is unconfirmed without a later attributable receipt; `0` live game launches, `0` spend envelopes).

## 1. Three Owner Findings After Stage 2 v11 & Grounded Research

Owner viewing of Stage 2 v11 (`PR #1495`) identified three targeted improvements:

1. **Abrupt Opening Roadblock (`t01c`):** Jumping without a temporal bridge from the pitch-dark `08:00 AM` shelter setup (`t01b`) onto a bright sunny `08:50 AM` highway excavator (`t01c`) and back to `08:00 AM` (`t01d`) broke orientation. Removing `t01c` (`Option 1A`) restores a clean chronological 3-beat opening (`0–25.33 s`) flowing directly into `Evac Shelter A-23`, letting the excavator pay off once cleanly in Act 1 (`54.83–65.67 s`).
2. **Indoor Oven Beat Showing the Water Heater (`t13`–`t14`):** v11 reused `p08_v10.jpg` (dark utility-room water heater) during the indoor oven inspection and written plan. Grounded in `op:s02:205–207` (`10371`/`10411`/`10414`, `fact:oven-look-description-grid-ups-and-fire`, `day2_kitchen_bright_oven`, `Spring Day 62 04:54:57 AM` = `5288097`), we generated one bright log-walled indoor kitchen oven panel (`p16_v12.jpg`) matching `p04_unlit_v10.jpg`'s white 4-burner oven, isolating `p08` strictly to `t11` (`water-heater-in-the-dark`).
3. **GPT-Family & Tier-Sized Voice Casting (`voice-casting-architecture/1`):** A dedicated vocal-bioacoustics and ensemble-casting research pass (`research` subagent `b5d6c1a0`, drawing on Ohala's *Frequency Code*, Fitch/Pisanski vocal-tract-length formants, Gussenhoven's *Effort* & *Production* codes, Roger K. Moore's *Appropriate Voices for Artefacts*, Bregman/Darwin talker segregation, Anderson et al. vocal-fry competence penalty, Torre et al. smiling-voice over-trust bias, and Kinsui's *yakuwarigo*) established that `Alice` (middle-aged British educator) projected flagship/professorial authority onto `GPT-6.1 Terra` — which [model-routing.md](../operations/model-routing.md) places in the compact lower-mid workhorse tier (an estimated `35–285` messages per five hours vs. flagship `Sol` at `17–180` and forensic `GPT-6.2 Astra` at `6–50`, above tiny `Luna` at `350–3,000`) — while occupying the British/literary register better reserved for the Claude family.

Under the persisted **Cross-Family & Tier Vocal Casting Architecture**, one shared warm Standard American host (`Bella`) anchors episodes while model families separate by subtle accent/prosodic posture (plain dry-crisp North American for pragmatic GPT operators; softly literary British/Commonwealth for reflective Claude archivists; lively fluid registers for exploratory Gemini models) and size/tier within each family scales via vocal weight, brightness, and cadence without cartoon pitch caricature, vocal fry, breathy softness, or perky assistant polish.

We auditioned six loudness-matched candidates interleaved back-to-back with `Bella` (`Bella → Candidate → Bella`: four Shared Library voices + two bespoke ElevenLabs Voice Design previews) and natively listened to all six. Bespoke preview #1 (`Enactive - GPT-6.1 Terra`, saved permanently as `qOOxNSTNS6wklV5xSyvk`, `stability 0.66`, `similarity_boost 0.80`, `style 0.04`, `speed 1.04`) delivered perceived immediate stream separation from `Bella` during native Lead audition playback (targeting `<200 ms` talker segregation pending physical desktop/phone verification) with an earnest, dry-crisp, mid-20s compact-workhorse timbre and zero vocal fry or commercial gloss. Synthesized all 6 verbatim Terra turns into `audio_v15/` and trimmed leading synthesis silence (`0.11–1.21 s` removed per turn from `0.17–1.27 s` original leading silence, retaining `~0.06 s`) so speaker handoffs remain crisp (`0.850 LU` parity).

## 2. Build, Lead Native Playback QA & Cross-Family Stage 3 Reviews

1. **Initial v12 Build (`3da8f31f…`):** `codex / gpt-6.2-sol / medium` (`569 s`) built `build_episode1_v12.py`, passed `68/68` engine tests and `--animatic-only`, and rendered `3da8f31f…` (`0` hard failures, `0` advisories, `73.05%` living runtime, `0.850 LU` parity, `"Evac Shelter A-23"` visible across all `477` forest-pan frames).
2. **Stage 3 R1 Paired Reviews (`3da8f31f…`):**
   - **Opposite-family Cinema & Voice Review (`reviewer` / Gemini Pro `425bb2b8`):** Natively watched and listened to all four chunks (`0:00–5:29.37`) and returned **`APPROVE WITH MINOR FIXES`** (`0` Blocking), passing all three v12 upgrades while flagging Day-2 `"05:41 · Two zombies"` marker/label overlap, inconsistent `GPT-6.1 Terra` badge coverage across the 6 Terra turns + delayed `t17` card onset, stale `Alice` text in `video-direction-bible.md` §3.2, a single-word `"approach."` orphan subtitle on `t06`, and `"TERRA"` widow wrapping on the portrait badge.
   - **Forensic & Truth Review (`codex / gpt-6.3-astra / high`, `421 s`):** Confirmed all three owner-requested v12 changes individually and returned `CHANGES REQUESTED`, catching a Blocking Day-2 retreat-map bug (`B1`: eastward withdrawal `(785,935) → (880,917)` through the zombies instead of westward withdrawal per `ref_index.json:25750`), plus `I1` (pre-oven `p13` yard on `t17` after oven installation), `I2` (`Standing Rule` `ws:v1` rendered in green `field_guide` style instead of lined `written_plan`), `I3` (7 unresolved `host:`/`sys:` narrative refs), `M1` (v10/bible-v1 metadata in registry/briefs), and `M2` (measured `140.5 wpm` Terra cadence vs. bible §3.4's initial `162–172 wpm` note).
3. **Stage 3 R2 Remediation & Verification (`41d99c08…`):**
   - Fixed `B1` (westward withdrawal `(785,935) → (700,950)` strictly away from eastern zombies at `(880,893)` + southern detour clear of the hostile marker), `I1` (`p04_unlit` post-install yard on `t17`), `I2` (`written_plan` card style for `ws:v1` arriving promptly at `172.900 s`), uniform non-overlapping top-left `GPT-6.1 Terra` speaker badges across all 6 Terra turns (`engine/timeline_compiler.py`, `engine/visual_compositor.py`), 2-line portrait badge, orphan-free `t06` subtitle wrapping, and updated `video-direction-bible.md` §§3.2 & 3.4, then re-rendered `41d99c08…` (`0` hard failures, `0` advisories).
   - **Forensic R2 (`codex / gpt-6.3-astra / high`, `181 s`):** Confirmed `B1`, `I1`, `I2`, `M2`, all cinema polish items, `68/68` engine tests, `0` neutrality hits, `5/5` `I5` mutations, `71.78%` living runtime, `-16.02 LUFS / -1.777 dBTP` MP4, `0.850 LU` parity, and byte-identical `41d99c08…` MP4s — leaving only two non-rendering metadata items (`I3`: 2 `sys:` paths pointing to a nonexistent `campaign/manifest.json` instead of `s01/route.json:29` and `s01/actors/actor-1/context.txt:59,62`; `M1`: populating empty `appearance_refs` arrays directly in `entity_registry_v12.json` and `"entity_registry/2"` in `panel_briefs_v12.json` so `validate_entity_registry` passes without normalization).
   - **PR R1 Document Review (`codex / gpt-6.3-astra / high`, `304 s`):** Verified `M1` direct registry validation closed and independently reproduced all `41d99c08…` delivery hashes, audio metrics, engine checks, and ledger rows, flagging 3 Important and 3 Minor non-rendering items (`I1`: `sys:1424-ref-player-model` cited 1-line `actors/actor-1/route.json:29` instead of session-level `s01/route.json:29` and did not distinguish derived `ref_ledger.json` from its 16 corroborating sealed working-state commits; `I2`: premature archive wording before PR closure; `I3`: unmeasured `<200 ms` voice-separation wording; `M1`: tuple-vs.-list equality in `build_episode1_v12.py:746` frozen reuse; `M2`: model-cost ratio attribution; `M3`: silence-trim range phrasing). Remediated all six items cleanly without altering `resolved_timeline.json` (`94657763…`) or the `41d99c08…` MP4.
4. **Lead Native Playback QA (`lead-video-audio-qa-stage2-v12.md`):** Natively watched and listened end-to-end across all four `640 × 360` preview chunks on R1 (`0:00–5:29.37`, `0.5 FPS` frames + continuous `100%` audio) and spot-watched all modified R2 segments at `1.0 FPS` on `41d99c08…`. Continuous uninterrupted `30 FPS` real-time audience viewing and physical speaker audition remain with the owner at the Stage 3 Owner Video Viewing Gate.

## 3. Final Verified Delivery Metrics (`41d99c08…`)

| Metric | Target (`video-direction-bible/2`) | Measured (`41d99c08…`) | Status |
| --- | --- | --- | --- |
| Format & duration | `1280×720`, `30 fps`, H.264/AAC `48 kHz` | `329.367 s` (`9,881` frames, `71,325,961` B) | Pass |
| 5-mode living visual runtime | `>= 70%` | `71.78%` (`7,093 / 9,881` frames) | Pass |
| Flat unbacked slides | `0%` | `0.0%` | Pass |
| Max static hold | `<= 8.0 s` | `7.933 s` | Pass |
| Min gameplay capture crop ratio | `>= 40%` w/h, aspect `<= 2.4` | `63.33%` w / `100%` h, max aspect `1.50` | Pass |
| Visual variety (`54` shots) | All 4 cinematic modes | `22` panel shots (`17` unique incl. `p16`), `7` clips (`38` frames), `6` maps, `49` icon uses, `11/11` badged proof chips | Pass |
| WAV integrated / true peak | `-16.0 ± 0.5 LUFS` / `<= -1.50 dBTP` | `-16.02 LUFS` / `-1.800 dBTP` (`0` clipped) | Pass |
| MP4 integrated / true peak | `-16.0 ± 0.5 LUFS` / `<= -1.50 dBTP` | `-16.02 LUFS` / `-1.777 dBTP` (`0` clipped) | Pass |
| Two-voice speaker parity (`AFFECT`) | `<= 1.0 LU` (`ABSENT`) | **`0.850 LU`** (`ABSENT`, `0` uncovered handoffs, uniform speaker badges on `6/6` Terra turns) | Pass |
| Engine suite & provenance | `100%` pass, `0` hits across 9 modules | `68/68` passed, `0` hits, `5/5` `I5` mutations rejected, `6/6` sealed refs + `1` derived ledger ref (corroborated by `16` sealed working-state commits) verified, direct `entity_registry/2` valid | Pass |

## 4. Next Gate

- **Stage 3 Owner Video Viewing Gate (`#1475` remains OPEN / `In progress`):** Owner watches `.runtime/evaluations/video-story-first-1475/video_stage2_v12/morgan_hale_episode1_terra_v12.mp4` natively (`open ".runtime/evaluations/video-story-first-1475/video_stage2_v12/morgan_hale_episode1_terra_v12.mp4"`). All parked boundaries (`#143` Chronicle/Video UI, `#1461` Stage 2 `\$0.00` hold, `#191` live second-game selection, `#1471` `sealed-key.json`) remain untouched.
