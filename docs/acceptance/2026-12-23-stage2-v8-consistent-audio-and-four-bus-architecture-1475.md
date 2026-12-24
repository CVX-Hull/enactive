---
owner: lead
status: historical
kind: study
date: 2026-12-23
scope: "Issue #1475 Stage 2 v8 consistent non-pumping background audio, real Foley cues, and portable 4-bus future-game audio architecture"
---

# Issue `#1475` Stage 2 v8 — Consistent Non-Pumping Background Audio, Real Foley Cues, and 4-Bus Future-Game Audio Architecture

## At a glance

- **Date:** 2026-12-23
- **Issue:** [#1475](https://github.com/CVX-Hull/enactive/issues/1475) (native child of [#143](https://github.com/CVX-Hull/enactive/issues/143), `In progress` / `Important`)
- **Baseline:** `main` at `dfd4976f` (`PR #1491`, Stage 2 v7)
- **Standing:** Offline audio remix and bit-identical H.264 video remux completed, listened natively across the raw underscore/Foley stems and three documented playback intervals (`Act 1`, `Act 2–3`, `Act 4`, covering `00:00`–`05:15`), and verified by opposite-family Stage 3 audits (`codex / gpt-6.3-astra / medium` R1 → R2: `0` Blocking, `0` Important; `claude-code` hit its 5-hour quota limit on R1 and is logged honestly as a failed attempt; agent evidence, not human approval). Stopped at the **Stage 3 Owner Video Viewing Gate**.
- **Scope & spend:** Zero narration TTS re-synthesis (`$0.00` TTS, reusing frozen `audio_v10` raw Bella narration `9360c6c5…`), zero visual re-render (`-c:v copy` bit-identical `v7` H.264 video stream `SHA256=678fb568…`), `$0.00` extra image API spend, one continuous `318.12 s` instrumental underscore (`ElevenLabs Music` `music_v2_5`, `force_instrumental: true`) plus four real Foley stems (`ElevenLabs Sound Effects`: `paper_page_turn`, `muted_wood_tap`, `soft_tactile_tick`, `rural_cabin_room_air`) via the owner's existing Keychain Creator subscription (`231,664` subscription chars reported before/after), `0` live game launches, `0` spend envelopes, zero edits to live runtime, player host, curator host, or `web/app/`. `#143` Chronicle/Video UI remains parked, `#1461` Stage 2 remains held at `$0.00`, `#191` live second-game selection remains deferred, and `#1471`'s `sealed-key.json` (`chmod 444`) remains unopened.

## 1. Owner Feedback on Stage 2 v7 & Implemented Audio Architecture

Direct owner viewing of Stage 2 v7 (`bd262308…`, `PR #1491`) confirmed the visuals, sync, and unified framing and isolated background audio as the remaining gap, recorded in [the owner decision log](../decisions/owner-decisions-archive.md#video-story-first-1475-consistent-background-audio-and-four-bus-architecture-2026-12-23):

1. **Root causes diagnosed in `audio_v10` (`synthesize_radio_edit.py`):**
   - A synthetic 5-sine-wave `aevalsrc` organ drone (`-18 dB`) clashed with the warm CDDA visual theme.
   - Aggressive `ratio=7` sidechain compression (`threshold=0.018`, `release=700 ms`) pumped loudly (`+10–12 dB`) in every pause between sentences.
   - Abrupt `-36 dB` (`0.015`) silence-drop cliffs and loud `-15 dB` pure-sine notification pings (`523 → 659 Hz` / `780 Hz`) pulled attention away from the narration.
2. **Consistent, non-distracting Stage 2 v8 broadcast mix (`mix_stage2_v8_audio.py`, `audio_v11/`):**
   - **Real theme-matched instrumental underscore:** Composed one `318.12 s` minimalist felt-piano & fingerpicked muted acoustic guitar instrumental (`cdda_survival_underscore_raw.mp3`, `d3da2b3d…`, zero vocals, zero percussion), macro-leveled smoothly (`8 s` RMS window + `4 s` smoothing) and carved with a vocal pocket (`95 Hz` HPF, `6.5 kHz` LPF, `-3.5 dB` at `1.8 kHz`, `-2.0 dB` at `3.2 kHz`).
   - **Invisible slow glue ducking (zero pumping):** Applied `sidechaincompress=threshold=0.09:ratio=1.45:attack=200:release=2400:makeup=1`, achieving **`0.98 dB`** 10-second bed spread across the 5-minute body (`26` windows) and **`0.96 dB`** pause-vs.-speech delta across `23` qualifying inter-sentence pauses.
   - **Gentle dramatic breaths over real room air:** Replaced `-36 dB` dead-air cliffs with cosine-smoothed `-8 dB` breaths on the 3 discovery reveals (`p02`, `p04_unlit`, `p05`) and a `-5 dB` dip on the contradiction (`terra_report`), riding above seamlessly crossfaded real ElevenLabs rural cabin air (`rural_cabin_room_air.mp3`, `12511c79…`).
   - **Whisper-soft real Foley cues:** Replaced all synthetic sine beeps with trimmed, band-limited ElevenLabs Sound Effects stems — `paper_page_turn.mp3` (`f9252bbd…`) on the `5` field-guide events, `muted_wood_tap.mp3` (`6f41fa6a…`) on the `1` contradiction, and `soft_tactile_tick.mp3` (`ac8e4973…`) on the `5` world confirmations.
3. **Portable 4-Bus Future-Game Audio Interaction Architecture (`audio-mix-and-bus-architecture-spec.md`, `#191`):**
   - Defines Priority 1 **VO** (`-16 LUFS` anchor), Priority 2 **Native Game Audio** (enforcing the **No-Dual-OST Rule**: prefer SFX/ambience-only capture with in-game OST muted so episode score bridges time skips cleanly, or equal-power crossfade `600–900 ms` out of episode score when game OST is baked/iconic; duck game audio `-10` to `-14 dB` with a `250–3500 Hz` vocal pocket under speech, swelling native SFX during intentional narrator pauses; bridge edited clip seams with `150–300 ms` J/L-cut crossfades over continuous room tone; use Speech-to-Text timestamps for dialogue-collision avoidance and Audio Isolation where baked stems need cleaning), Priority 3 **Game-Themed Underscore** (`-29` to `-33 LUFS`, `<= 2.5 dB` non-pumping glue, yielding to baked game music), and Priority 4 **Editorial Foley Cues** (automatically suppressed whenever native game audio already supplies authentic diegetic SFX for that beat).

## 2. Verification Record

- **Final artifact:** `.runtime/evaluations/video-story-first-1475/video_stage2_v8/morgan_hale_episode1_terra_v8.mp4`
- **MP4 SHA-256:** `61ede2fdabda88dd08d1332ab6e25d2afe02859ec639b9dbd71fe456c4bb2276` (`64,664,175` bytes)
- **Bit-identical video stream:** `SHA256=678fb5683332aa775e912f55e756ab6b6f87cf930bfa5531a3c6bce75df49dc2` (`v7` == `v8`, identical PTS/DTS/duration packet hashes, `1280 × 720`, `30 fps`, `9,441` frames, `314.700 s`, `moov` before `mdat`, full error-free `-xerror` decode).
- **Audio master (`audio_v11/FREEZE.json`):** WAV `a415ae55021b548cb6850d8669ebd4a716e927b743d2403acc7bdea41927cae3`, `v8` MP4 EBU R128 **`-16.0 LUFS` / `LRA 3.8 LU` / `-1.5 dBFS`** (`v11` MP3 `-16.2 LUFS` / `LRA 3.8 LU` / `-1.7 dBFS`), isolated pre-norm VO vs. bed `-20.3` / `-36.6 LUFS` (**`16.3 dB` isolated separation**; scaled `-16.05` / `-32.35 LUFS`), `bed_10s_spread_db: 0.98 dB`, `pause_vs_speech_pumping_delta_db: 0.96 dB`, `0` clipping (premix peak `0.65004`), millisecond-rounded duration parity `314.686 s` (`15,104,947` vs. `15,104,928` samples at `48 kHz`, `+0.396 ms` master-duration difference), and zero speech lag across all `117/117` local `v7`/`v8` cross-correlations (`0.99845` speech-band envelope Pearson correlation).
- **Direct Lead native listening QA (`.runtime/evaluations/video-story-first-1475/lead-audio-qa-stage2-v8.md`):** Listened natively to the raw underscore (`00:00`–`00:35`, `02:20`–`02:55`, `04:35`–`05:15`) and all four Foley stems prior to mixing, plus three mixed playback intervals (`Act 1` `00:00`–`01:25`, `Act 2–3` `02:35`–`03:35`, and `Act 4` `04:20`–`05:15`, `PASS`).
- **Opposite-family Stage 3 verification (`codex / gpt-6.3-astra / medium`):**
  - **R1 (`112 s`, `REQUEST_CHANGES` on `8de2d058…`):** Confirmed bit-identical video stream + PTS/DTS parity, zero lag across all `117` speech cross-correlations (`0.99845` correlation), `0.98 dB` spread, `0.96 dB` pumping, `0` clipping, and all `10` asset hashes; flagged `2` Important items (measure isolated VO vs. bed LUFS directly instead of master-vs.-bed; align spec sidechain/HPF parameters to implementation) and `1` Minor item (note millisecond-rounded `19`-sample duration difference). Parallel `claude-code / claude-sonnet-5-6 / high` attempt failed immediately on 5-hour quota (`usage_limit_reached`, `3 s`, logged in `coding-agent-attempts.jsonl`).
  - **R2 (`52 s` on `61ede2fd…`):** Confirmed both Important findings resolved (`-20.3 / -36.6 LUFS` = `16.3 dB` isolated separation across all three manifests, exact sidechain/EQ alignment, all regenerated hashes matching, `0` Blocking, `0` Important) and noted `2` minor doc alignments (Bus 3 range `-29` to `-33 LUFS` in spec §2 and millisecond-rounded duration phrasing), both applied prior to PR review.

## 3. Next Gate

`#1475` remains **OPEN (`In progress`)** stopped cleanly at the **Stage 3 Owner Video Viewing Gate** for owner playback and feedback on `.runtime/evaluations/video-story-first-1475/video_stage2_v8/morgan_hale_episode1_terra_v8.mp4`.
