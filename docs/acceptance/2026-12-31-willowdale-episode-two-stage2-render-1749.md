---
owner: lead
status: historical
kind: study
date: '2026-12-31'
scope: 'Declarative Willowdale Episode Two render through tracked tools/story_video/ awaiting Stage 3 owner viewing (#1749, #143)'
---

# Willowdale Episode Two — Stage 2 render awaiting Stage 3 owner viewing (`#1749`)

## At a glance

**Status: Stage 2 COMPLETE (`post_render_audit: passed`, `0` hard failures, `$0.00` LLM API spend, `2,257` sealed immediate ElevenLabs chars across Take 1 + Take 2; `3,554` total in a delayed unsealed poll) — awaiting owner playback and judgment at the Stage 3 Owner Viewing Gate. Chronicle/Video UI remains deferred (`#143`).**

Built end-to-end through the tracked declarative compiler promoted in [PR `#1754`](https://github.com/CVX-Hull/enactive/pull/1754) (`tools/story_video/`, `editorial_plan/1`, `source_mode: "historical"`, read-only `harness.historical` / `harness.evaluation.core.sources` adapters, lazy `tools.credentials` key resolution, zero raw `security` shell-outs, zero Episode One art leaks). All `3,785` sealed `Willowdale` PNGs across `s01`–`s06` (`0` native game audio files) passed receipt verification on load.

## Delivered media (sealed in `m20-willowdale-ep2-1749`)

| Artifact | Value |
| --- | --- |
| MP4 path | `.runtime/evaluations/willowdale-ep2-1749/build/episode.mp4` |
| MP4 SHA-256 | `13f3dc77e1769ad05e11228f5e04a3176eeca84746886426ac959c6193b047a1` |
| Master WAV SHA-256 | `9804ac7bc3f08ef2e1dbd2b357746d3e3f401314b3a4af297408aaad183319af` |
| Duration & size | `308.93 s` (`5:08.9` min), `33,649,729` bytes (`871 kbps`) |
| Video stream | `h264`, `yuv420p`, `1280×720`, `30/1` fps |
| Audio stream | `aac`, `48,000 Hz`, stereo; master WAV `-16.25` LUFS, `-1.80` dBTP, `0` clipped samples, `AFFECT: ABSENT`, `speaker_short_term_delta_lu: 0.0`, `0` uncovered handoffs, `0` truncated streams |
| Voice & model | Narrator-only (`Genevieve`, `eleven_v4`, `stability: 0.58`, `similarity_boost: 0.75`, `audio_v16` polish filter) — keeps `PR #1754`'s strict fail-closed rejection of unverified historical contestant quotes intact |
| Shot mix (`20` shots, `16` turns) | `6` multi-frame `gameplay_clip`s, `2` living `terrain_map`s, `11` `gameplay_spotlight`s, `1` `diegetic_card` (`Record stops · unresolved`), `0.0%` flat slides, `min_crop_ratio: 1.0` |
| Reusable beds / Foley | Local `shelter_concrete_air_gain.wav` (`-44.88` LUFS; raw `shelter_concrete_air.mp3` was `-inf` gated silence), `rural_cabin_room_air.mp3`, `open_fields_air.mp3`, `asphalt_roadblock_air.mp3`, `foggy_dawn_air.mp3`, `soft_tactile_tick.mp3`, `paper_page_turn.mp3`, `muted_wood_tap.mp3` |

## Claim-entailment audit (`P-TRUTH`) and Take 1 → Take 2 fixes

An independent read-only claim-entailment audit inspected all `16` Take 1 narration turns against the Stage 1 `Willowdale` audit, `working-state-commits`, `host.jsonl`, `session.sqlite3`, and `18` sealed PNGs. It passed non-technical human voice (`0` internal IDs spoken), zero fabricated `s06` cliffhanger outcome, and zero Episode One leaks, while flagging `5` factual/chronology issues plus wording nits. Take 1 was superseded and re-synthesized as **Take 2** before sealing:

- **`t01`:** added `"Spring day sixty-one on the calendar"` (establishing calendar framing for `t16`); `"starts"` / `"carrying no weapon"` instead of `"wakes"` / `"empty-handed"`.
- **`t02`:** `"hears her out, parks the errand right away, and leaves it untouched"` (Kayleen dialogue `request-83/84` before parking `p2`).
- **`t03`:** replaced unentailed `"distant gunfire echoes"` and merged scene with `"a hostile zombie and a fleeing parent. Later in the woods come two oversized web-spinning spiders and an unexplained sharp blam that halts travel."`
- **`t04`:** `"splintered chair wood"` instead of `"logs"`.
- **`t06`:** `"fishes a wide forest shore for five straight hours until dark"` instead of passive `"waits"`.
- **`t07`:** corrected boiled eggs / *The Baker's Companion* unlock to **Day 1** (`Spring day 61`, `s02 v77–v78`), and noted morning scouting prior to reading on Day 2.
- **`t08`:** `"a jug, an ammo can, and smaller vessels"` (`60` boiled clean-water portions); accurately noted funnel rain was never seen landing there.
- **`t09`:** corrected Darien pantry cabin + `50` tablets to **Day 4** (`Spring day 64`, `s04 v164`), westward scouting (not `"on the road back"`), and **game** halting auto-travel (`"Hostile survivor spotted! Auto move canceled."`).
- **`t11`:** corrected northern cabin discovery to **Day 4** (`Spring day 64`, `s03 v156`), not Day 3.
- **`t12`:** corrected metadata `game_clock` to `D05 15:30:00` matching `s05 v205–v209`.
- **`t13`:** corrected net backpack crafting to **Day 5** (`Spring day 65`, `s05 v218`); water math intact (`60` boiled + `24` tablet-purified = `84` treated, `6` spent, `44` left in `s06/13397.png`).
- **`t14`:** `"seven-and-a-half-hour stone-adze build, after an hour of gathering and prep"` and `"knapped stone adze"` (no forge).
- **`t16`:** `"store it rather than spill it"` and `"day eight, Spring day sixty-eight"`, preserving the `15 s` `op_seq: 298` timeout honestly as unresolved (`Outcome unknown · Day 67, 7:45:51 PM`).

Visual sheet QA (`contact_sheet.png` + `proofs_sheet.png`) also verified three Take 2 framing fixes: `s01_dark_shelter_open` ROI widened to `[610, 0, 960, 180]` (`"Evac shelter A-23"` unclipped), `s06_hatchback_clip` ends on frame `5410` (silver hatchback rather than map notes), and `s14`/`s15` ROIs widened to `[608, 70, 960, 265]` (`"Impassable"`/`"Toilet"` unclipped).

## Advisories, honest limits, and spend

- **Advisories (`17`, `0` hard failures):** `living_visual_pct = 45.6%` (`< 70%` target because `gameplay_spotlight` is outside `LIVING_KINDS`), `max_static_hold_s = 20.17 s` (`> 8.0 s` target), `13` daylight shots with settled mean luma `35.96–65.18` against the `75–225` scene band (CDDA's right-hand black status sidebar lowers full-frame luma), and `2` nocturne shots (`s01_dark_shelter_open` `10.95`, `s02_gustavo_profile` `10.00`) below the `12–128` scene band.
- **Unverified / open limits:** Direct human viewing and subjective pacing judgment wait on the owner's Stage 3 playback; `s06 op_seq: 298` timeout root cause, save persistence, and native exit remain unknown; `3,767` of `3,785` PNGs were not visually inspected beyond the sampled frames and clip sequences; narrator-only presentation omits contestant voice turns until a sealed actor-quote reader is built.
- **Spend:** **`$0.00` LLM API spend**; **`2,257` sealed immediate ElevenLabs subscription characters** across Take 1 (`tts_quota_take1.json`: `35,176 → 36,359`, delta `1,183`) and Take 2 (`tts_quota.json`: `36,896 → 37,970`, delta `1,074`, `212,162` remaining at final sealed snapshot). ElevenLabs' meter is eventually consistent: `+537` deferred chars appeared between Take 1's immediate poll and Take 2's pre-poll (`36,359 → 36,896`), and a later unsealed post-run query showed `38,730` used / `211,402` remaining (`3,554` total since `35,176`, within Milestone `#20`'s `~1.7k–5.5k` TTS allowance).
