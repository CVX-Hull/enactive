---
owner: lead
status: historical
kind: study
date: '2026-12-31'
scope: 'Serialized Willowdale Episode Two v2 ("Day One: Out of the Dark", s01-s02) rebuilt through upgraded tools/story_video/ awaiting Stage 3 owner viewing (#1749, #143)'
---

# Willowdale Episode Two v2 — "Day One: Out of the Dark" (`#1749`)

## At a glance

**Status: Stage 2 v2 COMPLETE (`post_render_audit: passed`, `0` hard failures with `strict_cinema_gate: true`, independent `P-TRUTH` claim-entailment audit R3 `PASS`, `$0.00` LLM API spend, `5,269` authored TTS characters across Take 1 + 8-turn delta Take 2) — ready for owner playback at the Stage 3 Owner Viewing Gate. Chronicle/Video UI remains parked (`#143`).**

Following the owner's Stage 3 viewing critique of the initial narrator-only cut ([v1 render record](2026-12-31-willowdale-episode-two-stage2-render-1749.md)) and the [31 December serialization and cinema-upgrade decision](../decisions/owner-decisions.md#willowdale-ep2-serialization-and-cinema-upgrade-2026-12-31), this rebuild implements **Option B ("Day One: Out of the Dark")**: a serialized survival pilot covering strictly `s01` + `s02` (first 21 hours: Spring day 61, 8:00 AM → day 62, 5:02 AM, saving `s03`–`s06` for a dedicated Episode Three) through the upgraded `tools/story_video/` compiler ([PR `#1757`](https://github.com/CVX-Hull/enactive/pull/1757)) and 8-frame (`0.27 s`) sliding-window motion calibration.

## Before vs. After (Ep2 v1 → Ep2 v2)

| Dimension | Ep2 v1 (`13f3dc77…`, `s01`–`s06`) | Ep2 v2 (`2e5c70d5…`, `s01`–`s02`) |
| --- | --- | --- |
| Opening exposition (`0–25 s`) | `0` `intro_stage`, `0` panels, spoilers at `0:10`, contradictory `series_ep2+` | `series_ep2_new_world` 3-beat opening (`full_bleed_panel` → `intro_stage` portrait + 3 plain-language rules → spoiler-free `terrain_map`), `check_opening_exposition: PASS` |
| Named + generic entity continuity | `66` entities: `24` hard failures (`16` out-of-nowhere + `8` retroactive drops); `entity_registry` absent | Full `entity_registry/3` (`45` named + generic entities: `44` in-world + `1` `meta_frame` contestant; `5` named, `40` generic; ordered `depends_on_entities`, zero map spoilers): `check_narrative_entity_continuity: PASS` (`0` hard failures) |
| Contestant voice (`GAME_VO`) | `0` contestant turns (narrator-only) | `8` verbatim sealed-session contestant intents (`intent:s01:*`, `intent:s02:*`) verified directly via `historical_quote_sources`, speaker parity `0.865 LU` (`<= 1.0 LU` target) |
| Panel & proof separation | `81.2%` raw uncropped UI (`min_crop_ratio: 1.0`), `11/11` proofs overlapped viewport `93–95%`, `4/11` self-occluded ROI `61–100%` | `min_crop_ratio: 0.633` (dead sidebar removed), non-overlapping `7:5` `split_rail` + `dimmed_callout` with Gaussian drop shadows, ROI highlight boxes & leaders: `0` split-rail overlaps, `0` ROI self-occlusions |
| Motion & pacing | `20` shots (`15.45 s` ASL), `100%` `HOLD`, `max_static_hold_s: 20.17 s`, `0` panels, `0` icons, clips `0.37–0.74 fps` | `39` shots (`6.93 s` ASL), `2.56%` `HOLD`, `moving_frame_pct: 71.9%`, `max_static_hold_s: 4.03 s`, `11` illustrated panels, `7` bursts (`>= 2.93 fps`), `5` auto-fitted maps, `19` icons, `0` FFmpeg black/freeze/silence hits |

## Delivered media (sealed in `m20-willowdale-ep2-day1-1749`)

| Artifact | Value |
| --- | --- |
| MP4 path | `.runtime/evaluations/willowdale-ep2-1749/v2/build/render/episode.mp4` |
| MP4 SHA-256 | `2e5c70d52f23608a06c707c4b588eb66a3bdfd42444dd37af2c07d0d7a0b58fe` |
| Master WAV SHA-256 | `ee0b00031567d3f21902550fe289ecc44dcbd1b433800d84148b24c4b13ea01f` |
| Resolved timeline SHA-256 | `36958f1d78b723a4cd686b48d7f3922ad2fb6c3a9c8d1573fd39267f7a501b46` |
| Editorial plan / Entity registry SHA-256 | `4c72ea59b13ad0b2d990df53e894f8391f1adf5e4139e633ceadd12eac9f9a62` / `17aa8be072c0efabd75b7e91dcdc1a4415d47b6c37e496bbd47280eb528a5c92` |
| Duration & size | `270.33 s` (`4:30.3` min, `8,110` frames), `94,990,585` bytes (`2,811 kbps`) |
| Video stream | `h264` (High), `yuv420p` (`bt709`), `1280×720`, `30/1` fps; FFmpeg `blackdetect=0`, `freezedetect(>4.5s)=0` |
| Audio stream | `aac`, `48,000 Hz`, stereo (`256 kbps`); master WAV `-16.14` LUFS / `-1.80` dBTP, MP4 `-16.14` LUFS / `-1.65` dBTP, `speaker_short_term_delta_lu: 0.865 LU`, `AFFECT: ABSENT`, `INTERFACE: None`, `silencedetect(-55dB,>2s)=0` |
| Shot mix (`39` shots, `24` turns) | `11` bespoke illustrated `full_bleed_panel`s (`panel_brief/1` + `entity_registry/3` variants), `1` `intro_stage` (with portrait + 3 animated rule props), `3` `workbench` icon diagrams, `5` auto-fitted animated `terrain_map`s, `7` dense `frame_span` `gameplay_clip` bursts (`min 2.93 fps`), `11` `gameplay_spotlight`s (`8` `split_rail` + `3` `dimmed_callout`), `1` closing `diegetic_card` (`DAY ONE SURVIVED`), `0.0%` flat slides, `living_visual_pct: 70.28%`, `raw_gameplay_pct: 37.98%`, `max_consecutive_raw_gameplay_shots: 2` |

## Independent `P-TRUTH` claim-entailment audit & visual QA

An independent read-only claim-entailment auditor checked all `24` speech turns, all `8` verbatim contestant quotes, `entity_registry/3`, and all `editorial_plan.json` briefs/ROIs directly against `s01`/`s02` `actors/actor-1/host.jsonl`, all `108` `working-state-commits`, and sampled sealed PNGs across three rounds (`R1 FAIL → R2 ROI check → R3 PASS`):

- **R1 → R2 factual & chronological fixes (`8` turns delta-synthesized, `1,632` chars):**
  - `t06_first_house` + `p02_house` brief: corrected zombie position to outside the broken north window (`s01/12546.png`, `12 NE`) rather than inside the room.
  - `t13_hearth_win` + `entity_registry.json`: replaced `"chair wood"` / `item:chair_wood` with the real in-game item `"splintered wood"` / `item:splintered_wood` (`s01/31100.png`, `31418.png`).
  - `t18_pit_and_lake`: corrected murky pit orientation to **north of the road** (`s02/26248.png`, `26747.png`) and standing **in the shallows** (`s02/27417.png`, `27757.png`).
  - `t04` / `t05` / `t05b`: split Kayleen dialogue (`8:01 AM`), Terra's deferral quote (`8:01 AM`), and bench/plank/wooden-club craft (`8:07 AM`) into strictly monotonic order.
  - `t08_woods_spiders` + `s13_woods_burst` + `p03_woods`: clarified return past Shelter A-23 and ended burst/brief at `s01/22370.png` (matching the 2 observed faster spiders).
  - `t20_perch_catch` & `t21_fog_supper_rest` + `s36_spear_workbench`: `"comes into reach"` (in shallow water), `"curtainless south windows"`, exact `3:36 AM` wake → `knit cowl` → `5:00 AM` `80 in.` `long pointy stick` timeline, and neutral `"Cutting tool"` instead of unconfirmed `"pocket knife"`.
  - Plain-English labels: replaced `"HUD status"` → `"Equipped"`, `"Vehicle HUD"` → `"Car readout"`, and `"Next episode: The Road to Darien"` → `"Next episode: Days Two to Seven"`.
- **R2 → R3 pixel-row ROI fixes (`0` extra TTS chars):** Widened/re-centered `s07_club_wield_terra` (`[614, 300, 770, 340]`), `s25_hatchback_4mph_spotlight` (`[614, 348, 770, 386]`), `s35_rest_spotlight` (`[614, 460, 956, 562]`), and all message-log ROIs (`[614, 468, 956, 562]`) so first characters are unclipped and CDDA's bottom circular minimap is cleanly excluded. **R3 verdict: `PASS`** (`script.json`, `entity_registry.json`, and `editorial_plan.json` all verified).
- **Direct visual sheet QA:** Inspected `panels_v2_sheet.png` (`12/12` bespoke assets), `contact_sheet.png` (`39/39` shots), and `proofs_sheet.png` (`19` gameplay/card proofs), confirming cohesive graphic-novel styling, consistent character continuity (including the dawn knit cowl), crisp single-line headers/subtitles, and zero text overlap or ROI self-occlusion.

## Advisories, honest limits, and spend

- **Advisories (`22`, `0` hard failures):** Only `brightness_envelope` band advisories (`22` shots whose authentic dark interior/cropped gameplay luma sits slightly below the default `daylight` `[75, 225]` or `nocturne` `[12, 128]` band). Zero unbridged brightness jumps (`> 45` luma) across all `38` transitions; zero cinema, layout, audio, exposition, entity, or media hard failures.
- **Unverified / open limits:** Subjective watchability, rhythm, and voice feel remain strictly with the owner at the Stage 3 Owner Viewing Gate; `s03`–`s06` are intentionally deferred to a future Episode Three; the sliding-window motion detector (`8` frames / `0.27 s`, `MAD >= 0.22`) calibrates smooth Ken Burns and `3–5 fps` bursts accurately while continuing to catch frozen stills (`MAD = 0.0`).
- **Spend:** **`$0.00` LLM API spend** (all 12 bespoke illustrations generated via Antigravity `image-generator` / Nano Banana with zero LLM API spend; standing cumulative API spend remains `$81.358067430 / $200.00` with `$0.00` exposure). ElevenLabs speech synthesis (`eleven_v4`, `creator` tier) authored `3,637` chars in Take 1 + `1,632` chars in the 8-turn `P-TRUTH` delta Take 2 (`5,269` authored chars across v2; `tts_quota.json` recorded credential metadata without a pre-run integer snapshot, and the post-run `tts_subscription_post.json` snapshot shows `41,047 / 250,132` characters used, `209,085` remaining, noting eventual meter settlement delay).
