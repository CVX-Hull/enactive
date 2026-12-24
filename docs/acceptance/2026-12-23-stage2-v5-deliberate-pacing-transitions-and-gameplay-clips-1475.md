---
owner: lead
status: historical
kind: study
date: 2026-12-23
scope: "Issue #1475 Stage 2 v5 deliberate shot durations, zero-flash transitions, panel p11, and real multi-frame gameplay clips"
---

# Issue `#1475` Stage 2 v5 — Deliberate Shot Durations, Zero-Flash Transitions, Panel `p11`, and Real Multi-Frame Gameplay Clips

## At a glance

- **Date:** 2026-12-23
- **Issue:** [#1475](https://github.com/CVX-Hull/enactive/issues/1475) (native child of [#143](https://github.com/CVX-Hull/enactive/issues/143), `In progress` / `Important`)
- **Baseline:** `main` at `87a0da09` (`PR #1488`, Stage 2 v4)
- **Standing:** Offline prototype rendered, natively watched end-to-end (`00:00`–`05:13`), and approved unanimously across paired dual-family Stage 3 audits (`codex / gpt-6.3-astra / medium` R3 `APPROVE` + `claude-code / claude-sonnet-5-6 / high` R4 `APPROVE`; agent evidence, not human approval). Stopped at the **Stage 3 Owner Video Viewing Gate**.
- **Scope & spend:** Strictly `$0.00` incremental TTS spend (reusing frozen `audio_v8` broadcast master `c0b2a22d7a3b75bf1ab54cbfa7ef5b01d9eddc5e04153a4864d6242f4e3bdba9`), `$0.00` extra image API spend (built-in image generation for `p11`), `0` live game launches, `0` spend envelopes, zero edits to live runtime, player host, curator host, or `web/app/`. `#143` Chronicle/Video UI remains parked, `#1461` Stage 2 remains held at `$0.00`, `#191` live second-game selection remains deferred, and `#1471`'s `sealed-key.json` (`chmod 444`) remains unopened.

## 1. Owner Viewing Feedback on Stage 2 v4 & Root-Cause Timing Audit

Direct owner viewing of Stage 2 v4 (`5a60fb8e…`, `PR #1488`) identified three core craft issues:

1. Rapid frame switches / brief visual flashes between shots.
2. Unintentional, uneven object screen durations (requiring every object's screen time to be deliberate).
3. Evaluating whether deliberate durations opened concrete opportunities for additional real gameplay footage or targeted generated illustrations.

A frame-by-frame timing audit of `render_stage2_v4_video.py` exposed the exact mechanical causes:

- **15 unintentional visible map-fallback gaps under `2.50 s`** (`13` at `<= 1.20 s`, including **six literal `1`–`5`-frame strobes** of `1, 2, 1, 5, 1, 1` frames, such as the single-frame strobe at frame `795` between `flashlight` and `board`) caused by hard-cutting with an implicit `else: map` fallback whenever adjacent events did not meet seamlessly.
- **11 sub-`1.8 s` flash events** (most visibly `p09` held for only `0.93 s`).
- **Static holds**, including a `16.7 s` static opening title card (`0.00`–`16.74 s`) and map windows holding still past `3.5 s`.

Following the owner's direction to persist these pacing/transition rules and execute the proposed improvements, we codified `.runtime/evaluations/video-story-first-1475/shot-duration-and-transition-spec.md` and recorded the durable rule in [the owner decision log](../decisions/owner-decisions-archive.md#video-story-first-1475-deliberate-pacing-transitions-and-gameplay-clips-2026-12-23).

## 2. Implemented Stage 2 v5 Upgrades

### 2.1 Deliberate Shot-Duration & Zero-Flash Transition Grammar
- **Contiguous zero-gap timeline:** Replaced the implicit `else: map` fallback with an explicit `63`-shot contiguous schedule (`0.00 s` → `312.69 s`, `contiguous_timeline_gaps: 0`).
- **Enforced duration floors & reading-time formula:** Verified every panel (`min: 2.50 s`, floor `>= 2.50 s`), capture/clip (`min: 2.55 s`, floor `>= 2.50 s`), map (`min: 5.00 s`, floor `>= 2.50 s`), and card (`min: 2.825 s`, enforcing `>= max(2.2, 1.4 + 0.14 * total_card_words)` across all `26` word-counted cards with `0` failures).
- **Intentional transition grammar:** `58` smooth `0.25 s` crossfades on non-punctuation joins paired with motivated hard cuts strictly on the `4` designated dramatic punctuation cues (`p02` Silence Drop #1, `p04` Silence Drop #2, `p05` Silence Drop #3, and `terra_report` contradiction cue).
- **Split unhurried opening:** Replaced the `16.7 s` static title card with `title` (`THE BLOCKED ROAD`, `5.20 s`) crossfading into a dedicated **Contestant & Survivor Intro Card** (`11.54 s`, featuring `GPT-6.1 TERRA`, Pose 1 Morgan Hale portrait from `char_morgan_hale.jpg`, and the forest-green `Field Guide · Searchable memory` icon) before `p01` enters with the top-left contestant badge.
- **Active rolling-window map motion:** Verified all `6` Living Spatial Canvas map sequences over sliding `3.5 s` windows sampled every `0.5 s` (`static_map_holds_over_3_5s: 0`; minimum rolling `3.5 s` mean absolute pixel delta `2.654` on `north_road_retreat` and `9.022` on actively panning `southern_settlement_retreat`).
- **Sub-reveal hold hygiene & water-heater alignment:** Combined `p08` with the water-heater gameplay crop inset so `chair_firewood` arrives right on `"Outside, Morgan lights splintered wood"` (`114.05 s`); held `"Cotton patches ready"` on `cotton_sheets_prep` for `2.825 s` (removing the premature arm-guard row), removed the flashing `"5 Clean Water"` row from `p07`, and ensured `"Relit"` (`1.817 s`) and `"Tools"` (`1.825 s`) each hold `>= 1.8 s`.

### 2.2 Targeted Panel `p11` (`entity-registry/1` Expanded to 11 Locked Panels)
- Generated and locked `.runtime/evaluations/video-story-first-1475/stage2_v3_assets/panels/p11_tailoring_socks_and_cordage_pixel.jpg` (`SHA-256: a83ea0dd1a023de291773eea0c84fdfcbbf2eecaa4da359d957d720d2df0ae41`, `$0.00` extra image API spend) filling the Day 2 midday sock-unraveling/tailoring gap (`loc:rural_log_house@day2_midday_interior`, `Spring Day 62, 11:55 AM - 1:15 PM`) and establishing a visual before-and-after pairing with Day 3's `p09` in the identical rural log cabin dining room.
- Following the Stage 3 R1 prop-spoiler catch (`B2`), regenerated `p11` strictly spoiler-free: bare yellow raincoat sleeves (zero wooden arm guards), gray ankle socks unraveling into loose thread, carved wooden needle, and closed pocket knife on a bare wooden dining table (zero bandana, zero cut cotton patches).
- Rebuilt `entity_registry.json` (`4` canonical sheets + `11` locked panels `p01`–`p11`) and `stage2_v3_assets/entity_consistency_sheet.png`; `pytest` (`test_entity_registry.py` + `test_narrative_continuity.py`) passes **`27 passed`**.

### 2.3 Six Real Multi-Frame `#1424` Gameplay Clips (`36` Unique Sealed Frames)
- Curated and SHA-256-pinned `.runtime/evaluations/video-story-first-1475/gameplay_clips_manifest.json` (`SHA-256: 61083014507e246660d6fa0ae34e55bc91a31f9cafd2e562f76fb0475aeaff97`) containing **`36` strictly unique, monotonic, per-frame-clock-tagged sealed `#1424` PNGs** badged `RAW CAPTURE · GAMEPLAY CLIP` with zero generative in-betweening, zero `op:s03:631` frames, zero `Bethann Burnette` frames, and zero pre-drop `34008.png` tablets:

| Clip ID | Beat | Verified Frames | Clock Span | Key `source_id`-Keyed Visual Proof |
| --- | --- | ---: | --- | --- |
| `clip_barricade_drag` | `b04` | `9` | `Day 61 · 9:09:29 AM → 9:10:23 AM` | Grabbing, moving, and releasing police barricades to widen the roadblock gap |
| `clip_coupe_drive` | `b04` | `9` | `Day 61 · 10:17:18 AM → 10:22:58 AM` | Starting at `4 mph`, driving southwest of Unity (`270°`/`225°`), and taking the bend to the rural house |
| `clip_oven_haul` | `b05` | `6` | `Day 62 · 5:24:58 AM → 5:26:36 AM` | Hauling the `169.75 lb` kitchen oven across floor and stoop onto bare dirt outdoors |
| `clip_sapling_1` | `b10` | `5` | `Day 63 · 12:42:16 PM → 12:42:21 PM` | Inspecting and smashing the first young tree, ending on `20156.png` (`handful of leaves [10]`, `twig [7]`) |
| `clip_trunk_audit` | `b11` | `3` | `Day 63 · 1:42:15 PM → 1:42:27 PM` | `33740` (`0.00 L EMPTY`, displayed at minute precision `1:42 PM`) held until `"tries another compartment"` (`264.279 s`) → `33747` (`87.76 L LOADED`) → `33999` (`survival kit box, toolbox, jerrycan, spare wheel`, `1.93 s` hold before `p05`) |
| `clip_sapling_2_stick` | `b12` | `4` | `Day 63 · 1:44:28 PM → 1:44:45 PM` | Smashing second young tree → drop-club menu (`37566`) → `"Club down · Long stick wielded"` starting on `37817` (`37834` payoff) |

### 2.4 Shelter Capture Crops & Trust-Clean Cue Reporting
- To eliminate visible withheld-NPC (`Bethann Burnette`) sidebar/mission-log text on Day 1 shelter screenshots without modifying or redacting raw pixels (`P-TRUTH`), `flashlight` (`997.png`), `origin` (`1645.png`), and `pavement_fire` (`7503.png`) are presented as unmodified gameplay viewport + top status + clean bottom log sub-crops badged `RAW CAPTURE · GAMEPLAY CROP`, visually verified on `stage2_v5_proofs_sheet.png` (`a5adde9ec241e0075eec167986129d12b5f3c7f765770fead877f2c4e84fe5da`) with `bethann_mission_captures: 0` and `bethann_sidebar_text_visible: 0`.
- All `14/14` audio-visual cues are verified `spoiler_safe: true`: `12/14` achieve perceptible visible onset within `<= 18 ms` (via exact hard cuts, centered dissolves at `>= 50%` opacity where spoiler-safe, or in-shot confirmations), while the two frozen `audio_v8` confirmation ticks whose visual captures must remain delayed are honestly recorded without misleading overlay pills over dramatizations/cards (`pavement_fire` as `audio_lead_reading_hold` preserving `p07`'s `>= 1.8 s` `"Relit"` hold; `bandana` as `audio_lead_spoiler_gated` preserving the spoken bandana boundary).

## 3. Verification Record & Multi-Round Dual-Family Audit Trail

- **Final artifact:** `.runtime/evaluations/video-story-first-1475/video_stage2_v5/morgan_hale_episode1_terra_v5.mp4`
- **MP4 SHA-256:** `882af0a5349177a26549fc3aedaf41fb47c0a30c189988848772d21331e2f16c` (`49,410,547` bytes)
- **`ffprobe` telemetry:** `1280 × 720`, `30 fps`, H.264 `yuv420p` (`312.700 s`, `9,381` frames) + AAC stereo `48 kHz` (`312.689 s`; decoded correlation `0.999992` on mono `8 kHz` FFmpeg decode and `0.999953` on native stereo `48 kHz` against frozen `audio_v8` WAV `c0b2a22d…`)
- **Automated manifest checks (`stage2_v5_render_manifest.json`):** `63` contiguous events (`0` gaps), `0` card word-count failures, `0` static map holds over `3.5 s`, `5/5` visual proof spoiler gates + `9/9` subtitle spoiler gates verified across `9,381` frames, `721` layout boxes checked (`0` overlaps), `0` raw ID violations, `0` missing glyphs, `0` `op:s03:631` captures, `0` pre-drop tablet spoilers, `continuity_check: {hard_errors: 0, advisories: 0}`.
- **Direct Lead native playback QA (`.runtime/evaluations/video-story-first-1475/lead-video-qa-stage2-v5.md`):** Watched all three overlapping segments (`seg1_000_110.mp4`, `seg2_105_215.mp4`, `seg3_210_313.mp4`) with `frames` + `audio` across `00:00`–`05:13`, plus targeted re-watches of every R2 and R3 fix window.

| Round | Artifact SHA-256 | Reviewers & Verdicts | Confirmed Findings & Resolution |
| --- | --- | --- | --- |
| **R1** | `46e83307…` | `codex / gpt-6.3-astra / medium` (`REQUEST_CHANGES`, `203 s`) + `claude-code / claude-sonnet-5-6 / high` (`REQUEST_CHANGES`, `336 s`) | Confirmed `4` Blocking (`B1` trunk clip contradiction/duplicate SHA-256, `B2` `p11` bandana & cotton-patch prop spoiler, `B3` `0.15 s` `cotton_sheets_prep` row flash, `B4` visible `Bethann Burnette` sidebar/mission text in 3 shelter captures), `8` Important (`I1` coupe/sapling clip captions & `20156.png`, `I2` `p07` `"5 Clean Water"` flash, `I3` card word-count floor, `I4` rolling `3.5 s` map motion check, `I5` dissolve cue perceptible onset, `I6` water-heater narration lag, `I7` live per-frame clip clocks, `I8` complete manifest + real overlap/spoiler checks), plus `2` accepted Minor observations (`Tools` `1.0 s` hold and `N1` QA log wording). Regenerated `p11` (`a83ea0dd…`), updated `gameplay_clips_manifest.json` (`36` unique frames), and re-rendered via `codex / gpt-6.2-sol / medium`. |
| **R2** | `a5e8f444…` | `codex / gpt-6.3-astra / medium` (`APPROVE`, `155 s`) + `claude-code / claude-sonnet-5-6 / high` (`REQUEST_CHANGES`, `294 s`) | All `4` Blocking R1 findings confirmed resolved. Claude raised `3` Important items (`N-1` coupe `"south"` caption vs. `270°`/`225°` azimuth, `N-2` `"gas cans"` vs. `33999.png` inventory list, `N-3` `"RECEIPT CONFIRMED"` pill over `p07` dramatization and `wooden_needle` card) plus `3` accepted Minor observations (`>= 1.0 s` trunk payoff hold, stripped live clip clocks, and exact 63-event QA log chronology; Astra also flagged QA log chronology). Applied all surgical fixes and re-rendered. |
| **R3** | `882af0a5…` | `codex / gpt-6.3-astra / medium` (`APPROVE`, `112 s`) + `claude-code / claude-sonnet-5-6 / high` (`REQUEST_CHANGES`, `176 s`) | All video fixes (`N-1`, `N-2`, `N-3`, `1.93 s` trunk hold, clean clip clocks, exact QA chronology) confirmed resolved with `0` regressions. Claude caught `1` Important manifest omission (re-run omitted `--reviewed-shelter-sheet-sha256`, leaving Bethann review fields `null`) + `1` Minor (`pavement_fire` cue label should be `audio_lead_reading_hold`, not `audio_lead_spoiler_gated`). Visually verified `stage2_v5_proofs_sheet.png` (`a5adde9e…`), updated cue label, and re-ran with `--reviewed-shelter-sheet-sha256` (bit-for-bit identical MP4 `882af0a5…`). |
| **R4** | `882af0a5…` | `claude-code / claude-sonnet-5-6 / high` (`APPROVE`, `55 s`, joining Astra R3 `APPROVE`) | Confirmed `bethann_mission_captures: 0`, `bethann_sidebar_text_visible: 0`, `shelter_crop_visual_review_sheet_sha256: a5adde9e…`, `pavement_fire: audio_lead_reading_hold`, `bandana: audio_lead_spoiler_gated`, and unchanged MP4 SHA-256 `882af0a5…` (`0` Blocking, `0` Important; minor R3-history wording update applied to `lead-video-qa-stage2-v5.md`). **Unanimous dual-family `APPROVE`.** |

## 4. Next Gate

`#1475` remains **OPEN (`In progress`)** stopped cleanly at the **Stage 3 Owner Video Viewing Gate** for owner playback and feedback on `.runtime/evaluations/video-story-first-1475/video_stage2_v5/morgan_hale_episode1_terra_v5.mp4`.
