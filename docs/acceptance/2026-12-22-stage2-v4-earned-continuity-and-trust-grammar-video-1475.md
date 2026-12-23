---
owner: lead
status: historical
kind: study
date: '2026-12-22'
scope: '#1475 Stage 2 v4 Earned Narrative Transitions continuity checker (23/23 pytest), 10-panel entity-registry/1 (p01-p10, 4/4 pytest), v8 Bella narration with full 6-class audio trust grammar (5 min 12.7 s, local zero-API remix), Episode One v4 MP4 (5a60fb8e..., 14/14 cues <= 18 ms, 5-boundary 9,381-frame spoiler gate), direct native playback QA, and unanimous dual-family Stage 3 R3 APPROVE stopping at the Stage 3 Owner Video Viewing Gate'
---

# `#1475` Stage 2 v4 Prototype: Earned Narrative Transitions, 10-Panel `entity-registry/1`, and Full Six-Class Visual/Audio Trust Grammar

## At a glance

- **Date:** 2026-12-22
- **Issue:** [#1475](https://github.com/CVX-Hull/enactive/issues/1475) (child of [#143](https://github.com/CVX-Hull/enactive/issues/143), `Horizon: Now`, `In progress` / `Important`)
- **Baseline:** `main` at `1e4abbb9` (`PR #1487`, Earned Narrative Transitions ruling & storytelling theory study; prior video cut: Stage 2 v3 `7ff15915`, `PR #1486`)
- **Owner Decisions Acting Here:**
  - Durable craft-first creative-iteration guidance: [craft-first audio & visual iteration](../decisions/owner-decisions.md#video-story-first-1475-craft-first-audio-and-visual-iteration-2026-12-22)
  - Durable continuity & trust-grammar standard: [Earned Narrative Transitions & continuity ledger](../decisions/owner-decisions.md#video-story-first-1475-earned-narrative-transitions-and-continuity-ledger-2026-12-22)
  - Consumed one-off `v8` / Stage 2 v4 approval: [archived `v8` & Stage 2 v4 render approval](../decisions/owner-decisions-archive.md#used-stage2-v4-v8-audio-and-continuity-render-1475-2026-12-22)
- **Spend & Scope Invariants:** `0` live game launches, `0` live spend envelopes, `$0.00` extra image API spend (built-in `image-generator` for `p07`–`p10` plus `p07` continuity fix), `2,073` Creator subscription characters delta on the owner's Keychain ElevenLabs entry (`enactive-dev-elevenlabs`, `12,202 -> 14,275` used, `235,857` remaining; subsequent trust-grammar audio remix performed locally from frozen `narration_raw.mp3` at `$0.00` / `0` extra chars), zero edits to live runtime / player host / curator host / `web/app/`, `#143` Chronicle/Video UI parked, `#1461` Stage 2 held at `$0.00`, `#191` live second-game selection deferred, and `#1471` `sealed-key.json` (`chmod 444`) unopened.
- **Adjudication Status:** Stopped cleanly at the **Stage 3 Owner Video Viewing Gate**. All agent reviews, continuity checks, and `SVHalluc` audits recorded below are engineering evidence, not human approval.

## 1. What Changed from Stage 2 v3 (`7ff15915`) and `PR #1487` (`1e4abbb9`)

Following the owner's confirmation that the Earned Narrative Transitions continuity discussion served as Stage 3 feedback on v3, selection of Option 1 (build the continuity checker and produce Episode One v4), and craft-first quality directive (*"No need to save on TTS or image generation. Let's do the best we can."*), Stage 2 v4 implements five coordinated upgrades under `.runtime/evaluations/video-story-first-1475/`:

1. **Game-Neutral Narrative Continuity Checker (`check_narrative_continuity.py` + `test_narrative_continuity.py`):**
   - Built by `codex / gpt-6.2-sol / medium` (`176 s`) implementing the sparse per-beat dependency ledger (`introduces[]`, `uses[]`, `transforms[]`, `parks[]`) over the unified typed ID space (`char:`, `veh:`, `loc:`, `item:`, `person:`, `goal:`, `term:`, `contestant:`) shared with `entity-registry/1`.
   - Deterministic test suite: **`23 passed in 0.42s`** covering valid graphs, `@variant` registry lookups, `CLOCK_RANGE_CONTRADICTION` hard errors, quarantined refs (`final:s03` / `op:s03:631`), `UNINTRODUCED_USE`, `UNINTRODUCED_TRANSFORM_INPUT`, `UNPAID_SETUP`, `MISSING_AUDIENCE_WITNESSED`, and `--strict-advisory`.
   - Extended `build_entity_registry.py` -> `entity_registry.json` with explicit `clock_range` bounds on every `loc:rural_log_house` variant and corrected `char:morgan_hale@early_day1` club possession chronology (`wielded 8:07:11 AM, dropped 8:11:00 AM, recovered 8:32:32 AM`).

2. **Expanded 10-Panel Entity-Locked CDDA Pixel Art (`entity-registry/1`, `p01`–`p10`):**
   - Honoring the owner's craft-first visual directive, generated **four additional entity-locked 32-bit CDDA Ultica pixel-art `DRAMATIZATION` panels** (`p07`–`p10`) strictly injecting the 4 canonical entity reference sheets (`stage2_v3_assets/entities/`) alongside real `#1424` reference screenshots:
     - `p07_shelter_club_and_fire_pixel.jpg` (`b02`, Day 1 8:32 AM Evac Shelter A-23 exterior pavement campfire, matchbook, steaming gallon jug, Pose 1 green jacket; regenerated during Stage 3 R1->R2 to remove the wooden club from the outdoor pavement so spatial continuity matches the indoor recovery at `8:32:32 AM`; final SHA-256 `350c453c...`).
     - `p08_rural_house_water_heater_pixel.jpg` (`b05`, Day 2 4:31 AM pre-dawn rural log house utility alcove cylindrical family-sized water heater tank + adjacent unlit kitchen counter, fridge, white 4-burner oven, Pose 2/3 yellow raincoat; SHA-256 `792eacdf...`).
     - `p09_tailoring_and_arm_guards_pixel.jpg` (`b09`, Day 3 12:10 PM sunlit rural log house dining room with Pose 4 Morgan tightening strapped wooden 2-by-arm guards beside table tailoring props; SHA-256 `fffb90c3...`).
     - `p10_woods_long_stick_pixel.jpg` (`b12`, Day 3 1:44 PM woodland clearing long-stick baton-pass — Pose 4 Morgan wielding the plain straight long stick with the rough wooden club dropped on the dirt beside the broken sapling; SHA-256 `ae8258da...`).
   - Updated `test_entity_registry.py` (`verify_registry(reg, require_panels=True) == []`, `4` canonical entities, `10` locked panels: **`4 passed`**, `27 passed` combined with continuity tests) and rebuilt `stage2_v3_assets/entity_consistency_sheet.png` displaying all 4 canonical sheets beside all 10 panels.

3. **Zero-Conjured-Props `v8` Script & Six-Class Audio Trust Grammar (`audio_v8/`):**
   - **Authoring & Quota Failover:** Initial `claude-code / claude-opus-5-5 / high` launches hit an active 5-hour usage limit (`3 s`, `0` tokens, HTTP `429`, twice — logged transparently in `data/evaluation/coding-agent-attempts.jsonl`); failed over cleanly to `codex / gpt-6.3-astra / high` (`383 s`), which drafted `morgan_radio_edit_v8.json` with full per-beat continuity ledgers and `audience_witnessed` metadata (withholding Bethann Burnette cleanly with `audience_witnessed: false` so Episode Two cannot falsely recap her).
   - **Opposite-Family Pre-Synthesis Audit:** `antigravity / gemini-helium / high` (`116 s`, `REVISE_BEFORE_TTS`, `3` Blocking + `4` Important) caught unattested Day 1 `"spare clothes"` in `b04` house stock, inferred pocket-knife carving & bench-splinter claims in `b02`, `"kitchen knife from the house"` -> `"a large kitchen knife"` in `b10`, `"The house has a spare plank"` -> `"A spare plank is ready"` in `b09`, `"Terra relights"` -> `"Morgan relights"` in `b02`, staccato phrasing in `b02`/`b04`/`b10`/`b12`, and `b12` restart/trim anchoring. All confirmed findings were fixed before synthesis (`788` words, `PASS (radio-edit-script/2): 0 violations`; `check_narrative_continuity.py --strict-advisory`: `0` hard errors, `0` advisories in `v8_continuity_report.json`).
   - **Continuous Narration & Full Six-Class Audio Mix (`audio_v8/`):**
     - Synthesized once via `synthesize_radio_edit.py` (`Bella`, `hpp4J3VqNfWAUOO0d1Us`, `eleven_multilingual_v2`, `+2,073` Creator chars delta, `narration_raw_sha256: e71b5813...`).
     - Following Stage 3 R1 audio feedback (Helium Important #1 & Astra I5), upgraded `synthesize_radio_edit.py` and remixed `audio_v8/` locally from frozen `narration_raw.mp3` at `$0.00` / `0` extra ElevenLabs characters: restricted warm paper quote EQ strictly to `kind == "agent_note"` (`["agent_note", "agent_note"]`, zero paper EQ on `contradicted_report` or `game_output` per `trust-grammar-sheet.md`), preserved all `3` discovery silence drops (`67.799 s`, `164.382 s`, `267.652 s`) and the distinct dry pause + muted low woodblock contradiction cue (`185/305 Hz` at `290.658 s`, bed remaining audible), and added `5` gentle two-note field-guide chimes (`523/659 Hz`) + `5` warm percussive confirmation ticks (`780/1180 Hz`) aligned to visual card onsets.
     - Final frozen master (`audio_v8/FREEZE.json`): `312.689 s` (`5 min 12.7 s`), `-16.3 LUFS`, LRA `3.8 LU`, true peak `-1.7 dBFS`, WAV SHA-256 `c0b2a22d7a3b75bf1ab54cbfa7ef5b01d9eddc5e04153a4864d6242f4e3bdba9`, MP3 SHA-256 `05e9a368370896b077abc346974d50faf58de04e9b89299cccd4505669e9d800`.

4. **Full Six-Class Visual Trust Grammar & Cinema/Cognitive-Multimedia Upgrades (`render_stage2_v4_video.py`):**
   - Built by `codex / gpt-6.2-sol / medium` (`462 s` initial build + `220 s` R1->R2 polish pass; final 1-line `12:18:54 PM` clock fix re-rendered in `23 s` in the main checkout).
   - Implements every epistemic signature from `trust-grammar-sheet.md`:
     - **Verified World Fact / Recorded Play:** Dark obsidian `#14191F` + emerald `#34D399` accent bar, exact game clock header, `RAW CAPTURE` or `LEDGER DIAGRAM`.
     - **Contestant Plan (`TERRA'S PLAN`):** Warm lined cream `#F5F0E1`, dark ink `#1E2226`, `T · TERRA` badge.
     - **Contestant Unverified Note (`TERRA'S NOTES`, `b04`):** Muted parchment `#EDE4CF` with dashed amber border `#D97706` and explicit footer `"reported in notes · not confirmed terrain"` (zero second barricade line drawn on the map).
     - **Knowledge / Field Guide (`FIELD GUIDE SEARCH`, `SAVED NOTE`, `DAY TWO NOTE RETURNS`, `DAY ONE NOTE RETURNS`):** Forest-green `#1F513F` header + gold bookmark ribbon, matching dog-eared corner motif linking `b08` -> `b09`, road-bend thumbnail linking `b04` -> `b11`, and explicit `EARLIER THAT MORNING · ~10 AM` vs `AFTERNOON · 1:42 PM` separation.
     - **Contradicted Self-Report (`TERRA'S REPORT`, `b12`):** Unmistakable muted slate-rose `#3B1F24` header + coral `#F87171` strike bar on dark slate (never cream plan style), synced to the `290.658 s` woodblock cue (`8.7 ms` offset) and paired immediately below with emerald `#34D399` `RECORDED PLAY · ONE SPEAR (1:45 PM → 4:49 PM)` (`Session start 8:13 AM | Later history trim`, zero unverified cause claim).
     - **Big Discoveries (`b03`, `b07`, `b11`):** Full-bleed entity-locked `DRAMATIZATION` (`p02`, `p04`, `p05`) synced to true silence drops (`1.0 ms`, `18.0 ms`, `14.7 ms`) followed immediately by `RAW CAPTURE` proof.
   - **Cinema & Continuity Upgrades:**
     - **AToCC single-focus sequencing in `b06`:** Western-branch (`Two zombies`) and southern-road (`Hostiles · south road`) retreat trajectories finish drawing and settle (`146.100 s`) before `CONVERSATION` (`43 trims over the run`) fold-away strip animates (`147.194–152.850 s`) and before `TERRA'S PLAN` appears (`152.850–159.070 s`).
     - **Visual-channel provenance offloading & continuity bridges:** Subtle origin pills (`Starting Kit`, `Shelter A-23`, `Rural House`, `Coupe Trunk`) plus verified bridge cards `FIREWOOD · DINING CHAIR` (`b05`), `WOODEN NEEDLE · RECIPE & LOAD` (`b08`, `Day 62 · 11:57:22 AM → 12:18:54 PM`), `SIMPLE KNIFE SPEAR · RECIPE` (`b10`), `SIMPLE KNIFE SPEAR · READY` (`b12`, `Day 63 · 1:45:27 PM`, 4 green checks), and `WATER PURIFYING` (`3 tablets used → 32 remaining`).
     - **Deterministic 5-boundary 9,381-frame subtitle spoiler gate:** Verifies zero premature subtitle text before `b03` excavator shutdown (`67.799 s`), `b04` unverified note (`85.823 s`), `b07` oven punchline (`164.382 s`), `b11` 35 tablets (`267.652 s`), and `b12` `T1` disputed spear claim (`290.667 s`), alongside `0` `RAW_ID` developer-ID leaks, `0` missing font glyphs, `0` `bethann` captures, `0` `op:s03:631` captures, and `0` overlay overlaps.

## 2. Direct Native Video QA & Paired Dual-Family Stage 3 Verification Trail (`R1 -> R2 -> R3`)

| Pass | Artifact / Scope | Verifier(s) | Verdict & Key Findings |
| --- | --- | --- | --- |
| **Lead Native QA (R1)** | `morgan_hale_episode1_terra_v4.mp4` (`fa57340c…`, `seg1`–`seg3` watched end-to-end with audio + motion) | Lead (`lead-video-qa-stage2-v4.md`) | `PASS` (`0` visual/audio/sync defects observed; logged clean `00:00–05:13` playback) |
| **Stage 3 R1 Audits** | Full 13-artifact `SVHalluc` + continuity + trust-grammar + frame-sampling audit | `antigravity / gemini-helium / high` (`165 s`) + `codex / gpt-6.3-astra / medium` (`167 s`) | Helium: `APPROVE_WITH_MINOR_NOTES` (`0` Blocking, `1` Important: `contradicted_report` received shared paper quote EQ despite `"no paper EQ"` rule). Astra: `REVISE` (`3` Blocking: `B1` `T1` subtitle 600 ms early, `B2` `b03` excavator subtitle 1.1 s early, `B3` `b08` bandana `"worn"` vs `"crafted"` at `1:01:46 PM`; `5` Important: `I1` `p07` outdoor pavement club, `I2`–`I4` missing wooden-needle / dining-chair / 4-check spear-ready bridges, `I5` unverified field-guide/confirmation audio cues; plus offscreen map label clipping & `b04` subtitle alignment). **All 12 findings confirmed & fixed** via club-free `p07` regeneration, `$0.00` local `audio_v8` remix, and `render_stage2_v4_video.py` polish. |
| **Lead Native QA (R2)** | Remixed audio cue clips + `morgan_hale_episode1_terra_v4.mp4` (`716eedc5…`, `r2_b02_b03_b04`, `r2_b05_b08`, `r2_b12_spear_t1`) | Lead (`lead-video-qa-stage2-v4.md`) | `PASS` — verified all 14 audio cues (`<= 18 ms`), clean natural voice on `T1`, club-free `p07`, all 5 reveal subtitle splits, `"Bandana crafted"`, and 3 new continuity bridge cards. |
| **Stage 3 R2 Audits** | Independent verification of all R1 fixes & sampled encoded frames | `antigravity / gemini-helium / high` (`155 s`) + `codex / gpt-6.3-astra / medium` (`83 s`) | Both: `REVISE` (`0` Blocking; `11/12` R1 items **RESOLVED** with zero regressions; both independently caught the exact same 1-line Important clock defect on the new `WOODEN NEEDLE · RECIPE & LOAD` card: end clock `12:12:41 PM` predated the `12:18:54 PM` cotton-sheet recovery). Fixed line 801 to `12:18:54 PM`, re-rendered in main checkout (`23 s`, canonical `ffprobe` path, final SHA-256 `5a60fb8e…`), and visually verified `frame_181s_fixed.png`. |
| **Stage 3 R3 Sign-Off** | Final canonical `.mp4` (`5a60fb8e…`), `frame_181s_fixed.png` (`181.000 s`), manifest & QA log | `antigravity / gemini-helium / high` (`27 s`) + `codex / gpt-6.3-astra / medium` (`27 s`) | **Unanimous dual-family `APPROVE`** (`0` Blocking, `0` Important, `0` regressions). |

## 3. Final Canonical Stage 2 v4 Telemetry (`5a60fb8e…`)

- **Video file:** `.runtime/evaluations/video-story-first-1475/video_stage2_v4/morgan_hale_episode1_terra_v4.mp4` (`38,731,688` bytes, SHA-256 `5a60fb8e453269b0056371ec44a4f60b102cc2e215866545a3ad72faf07a443b`)
- **Stream telemetry (`ffprobe`):** `1280×720` `30 fps` H.264 (`yuv420p`, `9,381` frames, `312.700 s`) + AAC stereo (`48 kHz`, `192 kbps`, `14,659` frames, `312.689 s`; `0.011 s` audio/video delta)
- **Automated gates (`stage2_v4_render_manifest.json`):** `raw_id_violations: 0`, `missing_glyph_violations: 0`, `bethann_captures: 0`, `op_s03_631_captures: 0`, `pre_drop_tablet_spoilers: 0`, `spoiler_gate_checks_passed: true` (`all_spoiler_boundaries_verified: 5` across `9,381` frames), `overlap_checks_passed: true`, `continuity_check: {hard_errors: 0, advisories: 0}`, `panels_used: 10/10` (`p01`–`p10`), `captures_used: 19`, and `14/14` audio-visual cue sync deltas `<= 18.0 ms` (`max = 0.018 s` on `p04`).
- **Proof artifacts:** `video_stage2_v4/stage2_v4_contact_sheet.png` (`24` full-episode frames), `video_stage2_v4/stage2_v4_proofs_sheet.png` (`27` trust-grammar & continuity bridge views), `stage2_v3_assets/entity_consistency_sheet.png` (`4` canonical sheets + `10` locked panels).

## 4. Next Gate

`#1475` remains **OPEN (`In progress`)** at the **Stage 3 Owner Video Viewing Gate** awaiting direct owner viewing and feedback on `morgan_hale_episode1_terra_v4.mp4`. `#143` Chronicle/Video UI remains parked, `#1461` Stage 2 remains held at `$0.00`, and `#191` live second-game selection remains deferred.
