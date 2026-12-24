---
owner: lead
status: historical
kind: study
date: '2026-12-22'
scope: '#1475 Stage 2 v2 balanced-AI v6 audio + game-grounded CDDA Ultica pixel-art Episode One video prototype (5 min 12.8 s) with screenshot-grounded character/world visual bible, CDDA-harmonized Living Spatial Canvas, 17 verified RAW CAPTURE receipts, 6 pixel-art DRAMATIZATION panels, full native playback QA, and unanimous dual-family Stage 3 R2 SVHalluc APPROVE stopping at the Stage 3 Owner Video Viewing Gate'
---

# Stage 2 v2 Balanced-AI & Game-Analogous Pixel-Art Video Prototype (`#1475`)

## At a glance

- **Date:** `2026-12-22`
- **Issue:** `#1475` (*Prototype Story-First Radio-Edit, Living Spatial Canvas, and Illustrated Video Pipeline*, native child of `#143`)
- **Base commit:** `00fd6061fdedbaa21dbd6e2c737096ed6936f1fe` (`PR #1484`)
- **Owner Feedback Acting Upon ([22 December balanced-AI & game-analogous visuals decision](../decisions/owner-decisions-archive.md#video-story-first-1475-balanced-ai-and-game-analogous-visuals-2026-12-22)):**
  1. Present **interesting, noteworthy AI capabilities** (disciplined zero-death threat avoidance, carried written-plan rules across `43` short-term history resets, `111` live field-guide lookups, adaptive problem-solving, and multi-step tool chains) balanced honestly alongside brief limits rather than purely failures.
  2. Ground generated visuals in **maximum verified game state and physical descriptions** (Morgan Hale's exact attested character sheet: `25`-year-old stocky/Overweight bronze-skinned clean-shaven male with **purple twin-tail hair**, green jacket progressing to **bright yellow hooded raincoat** and wooden **2-by-arm guards**; **blue `POLICE` sawhorse barricades**, **gray/silver excavator** and **silver Luxury Coupe**, **horizontal log-wall rural cabin**, exact **Sunny / Fog / Clear** weather, and exact **small plastic bottle** of 35 purification tablets) and render both panels and the Living Spatial Canvas in a visual style **analogous to CDDA's Ultica pixel-art tileset** — zero generic AI slop.
- **Standing:** **Stage 2 v2 rendered (`5 min 12.8 s`), Lead end-to-end native `.mp4` playback QA `PASS`, and Stage 3 v2 R2 paired two-family `SVHalluc` audits returned unanimous `APPROVE` (`0` Blocking, `0` Important, `0` regressions across both families). STOPPED at the Stage 3 Owner Video Viewing Gate.**
- **Spend & Custody Guardrails:** One continuous Creator-subscription TTS synthesis (`audio_v6/`, `2,064` subscription-delta chars, `240,018` chars remaining, Keychain `enactive-dev-elevenlabs`, frozen once listening-verified), **`$0.00`** extra paid image API spend (built-in `image-generator` referencing actual `#1424` screenshots), `0` live game launches, `0` edits to live runtime/player/curator/`web/app/`. `#143` Chronicle/Video UI remains parked, `#1461` Stage 2 remains held at `$0.00`, `#191` live second-game selection remains deferred, and `#1471` `sealed-key.json` remains unopened (`chmod 444`).

## 1. Delivered Stage 2 v2 Artifacts & Cryptographic Custody

All offline Stage 2 v2 production artifacts live under git-ignored `.runtime/evaluations/video-story-first-1475/`:

| Artifact | Specs / Role | SHA-256 |
| --- | --- | --- |
| `video_stage2_v2/morgan_hale_episode1_the_blocked_road_v2.mp4` | Final frozen Episode One v2 (`1280×720`, `30.0 fps`, `h264` `yuv420p` `bt709`, `aac` `48000 Hz` stereo `192 kbps`, `83,516,851 bytes`, `video_duration_s: 312.8`, `audio_duration_s: 312.782`, `av_drift_s: 0.018 s`, `203/203` overlay pairs `0` collisions, `4/4` silence drops `0.000 s` delta) | `63efff637e062a72c6248ff101ac7a6ccb4027e91a6cdf626cf51ce443253cf4` |
| `morgan_radio_edit_v6.json` | Balanced-AI `series_episode` script (`radio-edit-script/2`, `4` scenes, `10` beats, `802` words, `0` verifier violations) | `dd78e5a9dc6a792dc3ab777723e5d21add5128cfce84b4c173d0cd5fe689fead` |
| `audio_v6/morgan_hale_the_blocked_road_v6_master.wav` | Frozen continuous `Bella` v6 broadcast master (`312.782 s`, `loudnorm` pass-2 output `-16.01 LUFS`, `LRA 4.0 LU`, `TP -1.5 dBTP`; fresh WAV pass `-16.03 LUFS`, `LRA 3.90 LU`, `TP -1.48 dBTP`; `802/802` aligned words) | `43a5d2efe4bf73440c15f955fcb339a169233ddacbbbc75aca0d162e4728b72b` |
| `audio_v6/morgan_hale_the_blocked_road_v6_master.mp3` | Broadcast MP3 (`-16.3 LUFS`, `LRA 4.0 LU`, `TP -1.7 dBFS`) | `ee6c5c2cedf5948d4bf82f9ab6bcfc4ec4bc535ead60d977746618223f43e04e` |
| `render_stage2_v2_video.py` | Deterministic CDDA-harmonized Pillow + numpy + FFmpeg compositor (`37.0 s` full render wall time) | `15654c0a621f171b206d23fc44ad85de072c23933e12f93bfe55db3269b08240` |
| `stage2_v2_visual_plan.json` | Frame-locked visual plan with explicit `overlay_texts` and `receipt_visibility` (`17` unique verified `RAW CAPTURE` receipts, `6` pixel-art panels, `105` balanced curly-quote subtitle cues) | `23337902c5d26936d3e1d8e02d566c325de6872416f967c3644fc71079fa62e9` |
| `video_stage2_v2/stage2_v2_contact_sheet.png` | 24-tile labeled verification sheet | `50e2a5af04f38968ff839645a53592606d8bbcf7b187dc64a5eb0eef1837969d` |
| `stage2_v2_assets/panels/style_sheet_morgan_pixel.jpg` | Locked 32-bit CDDA Ultica pixel-art character & world style sheet | `ed91f72167f0e298a8a1d587af7529633b859f17a6d4c636e2986f55d32d8d3f` |
| `stage2_v2_assets/panels/p01_shelter_pixel_opening.jpg` | Pixel-art Panel 1 (`00:00–00:32.6`): dim Evac Shelter A-23 opening | `9fc76e51c3c48b3471cf8ff879dc406b1a59bf0dd0581f7c4eb393ea646960f4` |
| `stage2_v2_assets/panels/p02_excavator_roadblock_pixel.jpg` | Pixel-art Panel 2 (`01:10.5–01:28.2`): Sunny blue `POLICE` barricades & silver excavator | `0b44f9924ddbeb6e0232e438a94020fe9f82c5d5fd7d84aaf2325ad60f9d7971` |
| `stage2_v2_assets/panels/p03_coupe_barricades_pixel.jpg` | Pixel-art Panel 3 (`01:36.2–01:49.8`): Sunny silver Luxury Coupe, yellow-raincoat Morgan & single foreground blue barricade gap | `09e8888d0b27706cdbc4fd19e294d5ff503827839e5a771347d7243acc93bafb` |
| `stage2_v2_assets/panels/p04_log_cabin_oven_fire_pixel.jpg` | Pixel-art Panel 4 (`02:56.8–03:10.8`): Foggy dawn horizontal log-wall rural house & outdoor white 4-burner oven over bare-dirt fire | `220455142ed951fcd5bac3d635d398033a6aa49a1c6af9d10a4aab39d311e97e` |
| `stage2_v2_assets/panels/p05_coupe_loaded_trunk_pixel.jpg` | Pixel-art Panel 5 (`04:12.8–04:19.3` nominal midpoint, blend starts `252.525 s` after `Trunk #1` exit `252.2 s`): Sunny silver coupe open rear trunk with small plastic tablet bottle & 2-by-arm-guard Morgan | `771480dd8de2d52e3c997b055634b19e0beda236da459aaadb9a2806b0a3266c` |
| `stage2_v2_assets/panels/p06_log_cabin_signoff_pixel.jpg` | Pixel-art Panel 6 (`04:58.8–05:07.5`): Clear golden-hour log cabin quiet sign-off (`DRAMATIZATION`) | `14ce9501872cfe42bc7ca9ffa4f98e2345c1d71b8dca1401f0bc2157786b9b3d` |

## 2. Pre-Synthesis `v6` Script Audits & Audio QA

- **Authoring:** `morgan_radio_edit_v6.json` drafted by `claude-code / claude-opus-5-5 / high` (`516 s`, `793` words initial draft, `0` verifier violations; note: an initial launch 33 s before the 5-hour quota reset exited in `3 s` with `0` tokens before the full run succeeded). Added dedicated beat `b05_how_morgans_mind_works` (`43` history resets carrying core survival rules forward), reframed AI coverage around concrete adaptations and strengths (`ADAPTIVE FIX`, `STRATEGIC CALL`, `WRITTEN PLAN`, `ADAPTIVE PIVOT`, `111 live lookups · 32 current entries`, `3 days · 0 deaths`, `REACH-WEAPON PLAN`), and balanced the finale with brief honest limits (`Not everything is tidy` replacing `"Now, two small AI quirks"`).
- **Pre-synthesis paired two-family truth audits (before calling ElevenLabs):**
  - **Judge 1 (`codex / gpt-6.3-astra / medium`, `117 s`):** Returned `NEEDS_FIX` (`2` Blocking: restore exact `ws:v121` qualifier `"never knowingly commit to a fight without an escape route"` across all `43` sealed cuts, and fix `b06` retreat chronology `"Morgan backs away both times, then heads home"`; `1` Important: replace `"execution ledger"` with `"recorded actions"` in `b10`; `1` Minor: mark `p06` illustrative).
  - **Judge 2 (`antigravity / gemini-helium / high`, `150 s`, no-shell):** Returned `NEEDS_FIX` (`0` Blocking, `2` Important: converging independently on `b06` retreat sequence and `b05` anchor/history-reset precision; `7` Minor: drop extraneous `ws:v100` from `b04`, `"more hostiles on the road south"`, `"first hands-on tailoring"`, `"checks the field guide"`, `"own stop rule"`, `"recorded actions"`, and `2` reference-frame notes in `stage2_v2_visual_bible.json`).
  - **Resolution:** All Blocking items (`b05` exact combat-anchor qualifier, `b06` retreat sequence) and all other Important and Minor items were resolved cleanly **before** synthesis (`802` words, `verify_radio_edit.py` `PASS`, `0` violations). One residual precision nuance from Judge 2's `b05` finding remains in the frozen `audio_v6` narration pending owner adjudication: `b05` says `"its short-term history is cleared"` rather than explicitly noting that the latest turn survives a context cut (`docs/contracts/player-host.md`).
- **Audio synthesis & direct listening QA:** Single continuous `Bella` `v6` call (`audio_v6/morgan_hale_the_blocked_road_v6_master.mp3`, `312.782 s`), directly listened to end-to-end via multimodal audio inspection (`0` glitches, `0` mispronunciations, all `4` silence drops cleanly timed) and frozen.

## 3. Stage 2 v2 Render & Stage 3 v2 Paired `SVHalluc` Verification

- **Compositor build:** `render_stage2_v2_video.py` built and rendered by `claude-code / claude-sonnet-5-6 / medium` (`353 s`, `exit_code: 0`, `models_reported: ["claude-sonnet-5-6"]`, `203/203` co-occurring bounds pairs `0` collisions, `4/4` silence drops locked at `0.000 s` delta). Harmonized the `2560×1440` schematic Living Spatial Canvas to CDDA Ultica's tile-grid meadow, yellow-dashed asphalt roads, blue police barricade icons, silver coupe, warm log-wall cabin icons, and yellow/purple Morgan marker.
- **Stage 3 v2 R1 direct native playback QA + paired two-family `SVHalluc` audits (`9b73da23...`):**
  - **Lead direct native playback (`00:00–05:13` across 3 overlapping segments):** Verified seamless visual coherence between Ultica map, 32-bit pixel-art panels, and `17` verified `RAW CAPTURE` frames (`15` full dimmed-surround spotlights with zoomed sidebar loupes, `1` undimmed `excavator` inset keeping global `DRAMATIZATION`, `1` `refugee_search` wide-search spotlight), and spotted `"Zombies · south road"` vs spoken `"hostiles"`.
  - **Judge 1 (`codex / gpt-6.3-astra / medium`, `125 s`):** Returned `NEEDS_FIX` with `1` Blocking (`spear_complete_tail` ended at `271.8 s`, overlapping the water subtitle at `271.362 s` by `438 ms`), `2` Important (`Hostiles · south road` neutral marker; split subtitle at `256.292 s` before `"thirty-five"` so tablets are not revealed `1.841 s` early), and `1` Minor (`"111 live lookups · 32 current entries"`).
  - **Judge 2 (`antigravity / gemini-helium / high`, `134 s`, no-shell):** Returned `APPROVE` (`0` Blocking, `0` Important, `4` Minor including `Hostiles · south road` and `Two zombies (E)` `y`-offset slightly north of east).
- **Fixes & Stage 3 v2 R2 Unanimous Dual-Family `APPROVE` (`63efff63...`):**
  - Applied all `5` fixes (`spear_complete_tail` & `spear_timeline` end at `271.35 s` -> `water_purify` `271.45 s`; `Hostiles · south road` with `!` glyph; `Two zombies (E)` offset `(+165, +12)`; subtitle split right at `256.292 s` before `"thirty-five"`; `"111 live lookups · 32 current entries"`), re-rendered in `37.0 s`, and re-watched updated `seg2` and `seg3` natively (`lead-video-qa-stage2-v2.md`, `PASS`).
  - **R2 Judge 1 (`codex / gpt-6.3-astra / medium`, `89 s`, decoded all 7 target MP4 frames + SHA-256 recomputation):** **`APPROVE`** — `11/11` checks **PASS** (`0` Blocking, `0` Important, `0` Minor regressions).
  - **R2 Judge 2 (`antigravity / gemini-helium / high`, `75 s`, no-shell):** **`APPROVE`** — `6/6` verification checks **PASS** (`0` Blocking, `0` Important, `0` Minor regressions).

## 4. Stage 3 Owner Video Viewing Gate (Stop Condition)

- **Owner playback command (v2):** `open "/Users/shilongdai/Developer/CDDA Player/.runtime/evaluations/video-story-first-1475/video_stage2_v2/morgan_hale_episode1_the_blocked_road_v2.mp4"`
- **24-tile contact sheet (v2):** `.runtime/evaluations/video-story-first-1475/video_stage2_v2/stage2_v2_contact_sheet.png`
- **Lead timestamped playback QA notes:** `.runtime/evaluations/video-story-first-1475/lead-video-qa-stage2-v2.md`
- **Game-grounded visual bible:** `.runtime/evaluations/video-story-first-1475/stage2_v2_visual_bible.json`
- **Next step:** Stop cleanly here for owner viewing adjudication of Episode One v2 before deciding next steps (`#143` Chronicle/Video UI remains parked; `#1461` Stage 2 remains held at `$0.00`; `#191` live second-game selection remains deferred).
