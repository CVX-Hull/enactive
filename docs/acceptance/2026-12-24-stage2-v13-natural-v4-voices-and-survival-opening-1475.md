---
owner: lead
status: historical
kind: study
date: 2026-12-24
scope: "#1475 Stage 2 v13 survival-stakes opening, natural-flow eleven_v4 voices, and R2 cut-timing polish"
---

# Stage 2 v13: Survival-Stakes Opening and Natural-Flow `eleven_v4` Voices (`#1475`)

## At a glance

- **Date:** 2026-12-24
- **Issue:** [#1475](https://github.com/CVX-Hull/enactive/issues/1475) (native child of [#143](https://github.com/CVX-Hull/enactive/issues/143); `#143` Chronicle/Video UI remains parked, `#1461` Stage 2 remains held at `\$0.00`, `#191` live second-game selection remains deferred, and `#1471` `sealed-key.json` remains unopened).
- **Baseline:** `4ec4ab00` (`PR #1496`, Stage 2 v12).
- **Governing Offline Contract:** `.runtime/evaluations/video-story-first-1475/video-direction-bible.md` (`video-direction-bible/2`, updated with §2.2 Survival-Stakes Launch, §3.2 `natural-flow-v4/1`, and §3.4 `voice-casting-architecture/2`).
- **Rendered Artifact (R2 Final):** `.runtime/evaluations/video-story-first-1475/video_stage2_v13/morgan_hale_episode1_terra_v13.mp4` (byte-identical copy of `episode.mp4`; `1280 × 720`, `30 fps`, H.264 `yuv420p` + AAC `48 kHz` stereo, `348.967 s` / `5:48.967`, `10,469` frames, `74,676,833` bytes, SHA-256 `ea795df9e4aa9d09fcdb35c7ab4ae9f2190eaa5a2b3ef3b09603788111118d3f`).
- **Compiled Timeline & Audio Master:** `resolved_timeline.json` (SHA-256 `4d8c62bbcca6a3f36fbb9da556b05a9db3b85cc56742a4419b399ea30dcb66b1`), `morgan_hale_episode1_terra_v13_master.wav` (SHA-256 `f639ed42c17e88b137b6ac286449bc60ba9e11d85f7ca64484f66c7b6cd99f95`).
- **Incremental Spend:** `\$0.00` extra image API spend (all 17 verified panels including `p16_v12.jpg` reused unchanged); all 33 turns (`27` narrator + `6` verbatim contestant, `776` words) synthesized natively on **`eleven_v4`** (`audio_v16/FREEZE.json`, Keychain ElevenLabs Creator subscription remaining characters `217,007 -> 215,287`, observed delta `1,720`; prior clean-slate auditions and showcases consumed `3,804` observed subscription characters across `audition_v13_voices`, `showcase_v4_acting`, `showcase_v4_natural`, and `audition_v4_fresh`, with all 9 unselected audition library voices deleted from the account; `0` live game launches, `0` spend envelopes).

## 1. Owner Findings After Stage 2 v12, `eleven_v4` Research & Clean-Slate Voice Casting

Owner viewing of Stage 2 v12 (`PR #1496`) surfaced two core storytelling and vocal craft upgrades:

1. **Survival-Stakes Opening (`t01b` + `t01d`):** v12's map-launch line (*"Watch where those notes save Morgan, and where they miss."*) shifted the episode's framing from a survival story into an *"observe how the curator/notes work"* test. Auditing all 33 turns confirmed the framing issue was isolated to the opening: we softened `t01b` (*"Meet GPT-6.1 Terra, an AI playing Cataclysm one decision at a time, keeping track of long runs with a written plan and a field guide."*, updating the first setup pill label from `Memory Resets` to `Long Runs`) and reframed `t01d` purely on survival stakes (*"Three days. One road out. Every move between here and dark is up to Terra."*).
2. **Pleasant, Natural-Flow `eleven_v4` Voices (`natural-flow-v4/1` & `voice-casting-architecture/2`):**
   - A live read-only `/v1/models` probe plus two parallel research tracks (`1706dd6c` ElevenLabs 2026 API & model controls; `c008dd51` voice acting & directing craft) revealed that the owner's account already serves flagship **`eleven_v4`** (`1.0×` credit cost, up to 100k chars, `/with-timestamps`, `previous_request_ids` request stitching, `/v1/text-to-dialogue/with-timestamps`, and `eleven_ttv_v4`), while our earlier pipeline had stayed on legacy `eleven_multilingual_v2` with dry documentary presets.
   - An initial directed `eleven_v4` showcase using inline acting tags (`[softly, close-mic intrigue]`, `[lightly amused]`) confirmed `eleven_v4` timestamp alignment works cleanly, but the owner correctly rejected the theatrical whispers and chuckles as *"trying too hard"* — establishing our durable **`natural-flow-v4/1`** restraint rule: aim for effortless, non-robotic conversational flow that serves the story unobtrusively, prohibiting theatrical whisper/chuckle/drama tags.
   - Starting fresh on **`eleven_v4`** (discarding all legacy `v2` voice comparisons), we auditioned studio-recorded Professional Voice Clones (PVCs) and clean cute companion voices natively on `eleven_v4` (`stability 0.58`, `similarity_boost 0.75`, zero drama tags, clean de-essing), filtering out two candidates with acoustic defects (`Amelia` room echo; `Ayla` sharp inhale). The owner selected **`V4 — Genevieve`** (`QQdwP5hk1JyyWIo7BGvS`, real studio American PVC — bright, sweet, warm, natural) paired with **`C3 — T1`** (`iD9toRjBXdHU2VTdeWfC`, `Enactive - Terra T1 (Sweet Gentle-Cute)`).
   - We deleted all 9 unselected audition library voices from the owner's account, synthesized all 33 turns natively on `eleven_v4` into `audio_v16/` (`previous_request_ids` rolling window of up to 3 chronological narrator turns for host continuity + `previous_text` narrator lead-in conditioning on contestant turns; zero bracketed acting tags; transparent `80 Hz` HPF + `-1.0 dB` `300 Hz` trim + gentle pre-loudnorm de-essing; `0.000–0.041 s` leading-silence trim retaining `~0.06 s`), and spot-listened to hero and short turns (`t01a/b/d`, `t06`, `t14`, `t17`, `t19`, `t29`, `t30`, `t32`) before video rendering.

## 2. Build, Lead Native Playback QA & Cross-Family Stage 3 Reviews

1. **Initial v13 Build (`9e0ac846…`):** `codex / gpt-6.2-sol / medium` (`378 s`, `0` repairs) created `build_episode1_v13.py` wired to `episode1_script_v13.json` and `audio_v16/FREEZE.json`, retimed word anchors for the new `eleven_v4` durations (removing v12's `t22` trim and adding clean measured `+0.20 dB` `t05`, `+0.52 dB` `t15`, `+0.26 dB` `t31` trims to bring raw `1.485 LU` handoff parity down to `0.974 LU`), kept the shared `engine/` completely untouched (`68/68` tests, `0` neutrality hits), passed `--animatic-only` and `--full` (`0` hard failures, `0` advisories, `72.72%` living visuals), and verified `compile_edit()` frozen-build reuse.
2. **Stage 3 Paired Reviews (`9e0ac846…`):**
   - **Opposite-family Cinema & Voice Review (`reviewer` / Gemini Pro `6bef45a3`):** Natively watched and listened to all four sequential `640 × 360` preview chunks (`0:00–5:48.97`) plus `1–2 FPS` spot-checks and returned **`APPROVE WITH MINOR FIXES`** (`0` Blocking), passing the natural-flow `Genevieve` + `T1` `eleven_v4` voices (zero try-hard drama, zero mispronunciations, clean volume parity across all 12 handoffs) and survival-stakes opening while flagging four word-anchor cut-timing polishes (`rural-house-arrival` `0.97 s` flash, `the-road-north-tomorrow` cutting during `"the fog rolls in."`, `terra-closing-report` `4.24 s` card lag, and `shelter-launch` entering slightly late on `"road"`).
   - **Forensic & Truth Review (`codex / gpt-6.3-astra / high`, `245 s`):** Independently verified `19/19` truth, audio, encoding, mastering (reproducing all `100,502,400` master PCM bytes bit-for-bit), frozen-reuse, visual continuity, and engine checks (`68/68`, `0` neutrality hits), returning `CHANGES REQUESTED` strictly for one governing-doc discrepancy (`I1`: `video-direction-bible.md` §3.2 did not yet explicitly distinguish narrator `previous_request_ids` stitching from contestant `previous_text` conditioning) plus two minor text items (`M1`: stale `"4-beat Oriented Hook"` in bible §2.3; `M2`: stale `'Anchors: avoid ...'` wording in `episode1_script_v13.json` editorial note).
3. **Stage 3 R2 Remediation & Final Render (`ea795df9…`):**
   - Resolved all three Forensic items (`I1`, `M1`, `M2`) in `video-direction-bible.md` and `episode1_script_v13.json`.
   - Applied all four zero-TTS Cinema cut-timing polishes in `build_episode1_v13.py` (`shelter-launch` anchored earlier on `"one"` with `2.83 s` `Field Guide` reading time; `rural-house-arrival` anchored on `"to a"` for a `2.33 s` rendered map beat (`2.32 s` word-anchor interval); `terra-closing-report` anchored on `"had"` at `1.20 s` giving `9.77 s` card time; `the-road-north-tomorrow` anchored on `"the water"` so the foggy cabin holds cleanly through `"Outside, the fog rolls in."`), re-ran `--animatic-only` and `--full` (`0` hard failures, `0` advisories, bit-identical master WAV `f639ed42…`, final MP4 `ea795df9…`, `compile_edit()` frozen reuse verified).
4. **Lead Native Playback QA (`lead-video-audio-qa-stage2-v13.md`):** Natively watched and listened end-to-end across all four sequential `640 × 360` preview chunks on R1 (`0:00–5:48.97`, `0.5 FPS` frames + continuous `100%` audio) and `1.0 FPS` spot-watched all four modified R2 cuts on `ea795df9…`. Continuous uninterrupted `30 FPS` real-time viewing and physical desktop/phone speaker audition remain with the owner at the Stage 3 Owner Video Viewing Gate.

## 3. Final Verified Delivery Metrics (`ea795df9…`)

| Metric | Target (`video-direction-bible/2`) | Measured (`ea795df9…`) | Status |
| --- | --- | --- | --- |
| Format & duration | `1280×720`, `30 fps`, H.264/AAC `48 kHz` | `348.967 s` (`10,469` frames, `74,676,833` B) | Pass |
| 5-mode living visual runtime | `>= 70%` | `71.93%` (`7,530 / 10,469` frames) | Pass |
| Flat unbacked slides | `0%` | `0.0%` | Pass |
| Max static hold | `<= 8.0 s` | `7.633 s` | Pass |
| Min gameplay capture crop ratio | `>= 40%` w/h, aspect `<= 2.4` | `63.33%` w / `100%` h, max aspect `1.50` | Pass |
| Visual variety (`54` shots) | All 4 cinematic modes | `22` panel shots (`17` unique incl. `p16`), `7` clips (`38` frames), `6` maps, `49` icon uses, `11/11` badged proof chips | Pass |
| WAV integrated / true peak | `-16.0 ± 0.5 LUFS` / `<= -1.50 dBTP` | `-16.16 LUFS` / `-1.800 dBTP` (`0` clipped) | Pass |
| MP4 integrated / true peak | `-16.0 ± 0.5 LUFS` / `<= -1.50 dBTP` | `-16.16 LUFS` / `-1.767 dBTP` (`0` clipped) | Pass |
| Two-voice speaker parity (`AFFECT`) | `<= 1.0 LU` (`ABSENT`) | **`0.974 LU`** (`ABSENT`, `0` uncovered handoffs, uniform speaker badges on `6/6` Terra turns) | Pass |
| Engine suite & provenance | `100%` pass, `0` hits across 9 modules | `68/68` passed, `0` hits, `6/6` sealed refs + `1` corroborated derived ledger ref verified, `33/33` `audio_v16` WAV hashes valid | Pass |

## 4. Next Gate

- **Stage 3 Owner Video Viewing Gate (`#1475` remains OPEN / `In progress`):** Owner watches `.runtime/evaluations/video-story-first-1475/video_stage2_v13/morgan_hale_episode1_terra_v13.mp4` natively (`open ".runtime/evaluations/video-story-first-1475/video_stage2_v13/morgan_hale_episode1_terra_v13.mp4"`). All parked boundaries (`#143` Chronicle/Video UI, `#1461` Stage 2 `\$0.00` hold, `#191` live second-game selection, `#1471` `sealed-key.json`) remain untouched.
