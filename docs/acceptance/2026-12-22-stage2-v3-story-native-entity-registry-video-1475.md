---
owner: lead
status: historical
kind: study
date: '2026-12-22'
scope: '#1475 Stage 2 v3 story-native GPT-6.1 Terra casting, reusable entity-registry/1 (4 canonical entity sheets, 6 SHA-256-locked CDDA pixel-art panels), frozen Bella v7 continuous narration (5 min 14.8 s), clean Episode One v3 MP4 (0 raw developer IDs on screen, 28 non-overlapping RAW CAPTURE proofs), native playback QA, and unanimous dual-family Stage 3 R2 SVHalluc + entity-consistency approval stopping at the Stage 3 Owner Video Viewing Gate'
---

# `#1475` Stage 2 v3 Prototype: Story-Native `GPT-6.1 Terra` Casting, Systematic `entity-registry/1`, and Clean Episode One Video

## At a glance

- **Date:** 2026-12-22
- **Issue:** [#1475](https://github.com/CVX-Hull/enactive/issues/1475) (child of [#143](https://github.com/CVX-Hull/enactive/issues/143), `Horizon: Now`, `In progress` / `Important`)
- **Baseline:** `main` at `ae7ac2de` (`PR #1485`, Stage 2 v2 pixel-art prototype)
- **Owner Decisions Acting Here:**
  - Durable rules: [story-native integration, model casting & entity registry](../decisions/owner-decisions-archive.md#video-story-first-1475-story-native-model-casting-and-entity-registry-2026-12-22)
  - Consumed one-off synthesis & render approval: [archived `v7` / Stage 2 v3 approval](../decisions/owner-decisions-archive.md#used-stage2-v3-v7-audio-and-entity-registry-render-1475-2026-12-22)
- **Spend & Scope Invariants:** `0` live game launches, `0` live spend envelopes, `$0.00` extra image API spend (built-in `image-generator`), `2,088` Creator subscription characters delta on the owner's Keychain ElevenLabs entry (`enactive-dev-elevenlabs`, `240,018 -> 237,930` remaining, single `v7` synthesis frozen in `audio_v7/FREEZE.json`), zero edits to live runtime / player host / curator host / `web/app/`, `#143` Chronicle/Video UI parked, `#1461` Stage 2 held at `$0.00`, `#191` live second-game selection deferred, and `#1471` `sealed-key.json` (`chmod 444`) unopened.
- **Adjudication Status:** Stopped cleanly at the **Stage 3 Owner Video Viewing Gate**. All agent reviews and `SVHalluc` audits recorded below are engineering evidence, not human approval.

## 1. What Changed from Stage 2 v2 (`ae7ac2de`)

Following owner viewing feedback on Stage 2 v2 (`morgan_hale_episode1_the_blocked_road_v2.mp4`), Stage 2 v3 implements three coordinated upgrades under the same offline evaluation workspace (`.runtime/evaluations/video-story-first-1475/`):

1. **Story-Native System Integration & Zero Raw Developer IDs on Screen:**
   - Replaced `v6`'s standalone `b05` architecture interlude and orphan `"111 times"` count with **four real, sealed `player_knowledge_query` lookups** mined from `#1424` `host.jsonl` (`morgan_v4_ground_truth.json`, `schema: "morgan-arc-ground-truth/4"`, `20` `system_receipts`), woven directly inside the exact gameplay moments they explain:
     - `host:s01:5286` (`2026-12-17T04:28:18.327Z`, `"driving vehicle accelerate controls"`) right after engine start and before the coupe moves (`b04`).
     - `host:s02:1856` (`2026-12-17T05:27:25.092Z`, `"wood stove rural house"`) right before identifying the utility-room appliance as a family-sized water heater (`b05`).
     - `host:s03:2670` (`2026-12-17T07:07:35.631Z`, `"cotton patches sheet disassembly"`) returning `bandana-from-cotton-sheet-and-thread@v49` from Day Two (`b08` -> `b09` closed visual loop without claiming the note taught cotton patches).
     - `host:s03:1181` (`2026-12-17T06:55:14.663Z`, `"luxury coupe parked rural house"`) narrated in past-perfect (`"Earlier that morning, two days and over a dozen history trims after parking it..."`, verified directly against sealed `host.jsonl`: `16` applied cuts in `s01` + `14` in `s02` + `13` in `s03` = `43`, with **`15` applied cuts** strictly between coupe parking at `05:08:28–05:08:41Z` and `host:s03:1181`, since `s01`'s final cut was at `05:06:35.219Z`) returning `luxury-coupe-southwest-unity@v29` (`b11`).
   - Moved the history-trim / written-plan explanation directly onto the `b06` scouting retreat map (`4` retained recent frames + `older turns folded away` + `43 HISTORY TRIMS OVER RUN` + `TERRA'S PLAN`), faithful to `docs/contracts/player-host.md` (`latest turn` and recent stretch survive alongside working state).
   - Stripped all raw developer/ledger identifiers (`ws:v*`, `op:s*`, `host:s*`, `fact:*`, `article:*`, `v67`/`v48`) from viewer-facing cards (`0` leaks across `417` pre-encode scanned strings: `381` screen strings + `36` QA contact-sheet labels) while keeping every exact receipt identifier inside `stage2_v3_visual_plan.json` for `SVHalluc` verification.

2. **Manifest Model-Name / Persona Casting (`GPT-6.1 Terra` -> `Terra`):**
   - Verified the `#1424` reference player model from sealed `s01/route.json` (`openai/gpt-6.1-terra`, receipt `sys:1424-ref-player-model`).
   - Introduced the contestant as **`GPT-6.1 Terra`** (`"we'll call it Terra"`) playing survivor **Morgan Hale** (`25`, purple twin tails), removing all generic `"the AI"`, `"the agent"`, `"player mind"`, `"wiped"`, and `"reset"` phrasing across narration and on-screen cards.

3. **Systematic Entity Consistency Engine (`entity-registry/1`):**
   - Built game-neutral `build_entity_registry.py` -> `entity_registry.json` (`SHA-256` `304249edb51e2259fe48dde65ab5cd3a6b7c8cc8f0d1743009fd2c9c41408b3c`) and `test_entity_registry.py` (`4 passed in 0.04s`: valid registry, rejects unknown `@variant`, rejects missing `canonical_sheets_injected`, rejects tampered SHA-256).
   - Generated and visually verified **4 isolated per-entity canonical reference sheets** under `stage2_v3_assets/entities/` (`char_morgan_hale.jpg` `bda3fd8a…`, `veh_luxury_coupe.jpg` `f767afde…`, `loc_rural_log_house.jpg` `f44ea918…`, `loc_unity_roadblock_excavator.jpg` `61f607b0…`) with temporal state variants (`char:morgan_hale@{early_day1,raincoat,day3_arm_guards}`, `veh:luxury_coupe@{closed_parked,open_trunk_loaded}`, `loc:rural_log_house@{foggy_dawn_oven_fire,day3_midday_clear,clear_late_afternoon_signoff}`, `loc:unity_roadblock@{intact_with_excavator,widened_gap}`).
   - Deterministically injected the required canonical sheets + real `#1424` gameplay screenshot into all **6 entity-locked panels** (`p01`–`p06`, `1344×756` each), locked all 6 SHA-256s in `entity_registry.json` (`verify_registry(reg, require_panels=True) == []`), and enforced registry verification at renderer startup.

## 2. Script Pre-Synthesis Audits & Frozen `audio_v7/` Master

- **Authoring:** `claude-code / claude-opus-5-5 / high` (`722 s`) drafted `morgan_radio_edit_v7.json` (`4` scenes, `12` beats, `806` words, `0` verifier violations).
- **Paired Two-Family Pre-Synthesis Audits (before any ElevenLabs call):**
  - `antigravity / gemini-helium / high` (`123 s`, `REVISE_BEFORE_TTS`, `3` Blocking/verification + `3` Important) and `codex / gpt-6.3-astra / medium` (`174 s`, `REVISE_BEFORE_TTS`, `4` Blocking + `5` Important/polish) caught: `b06` context-cut retention wording vs. `docs/contracts/player-host.md` (`images_after: 21`), `b11` per-session cut counts absent from `v4` ground truth and `"holds"` vs. `"is carrying"`, `b08`/`b09` exact clock phrasing (`1:01:47 PM` `"Just after one"`, `12:10:38 PM` `"around ten past noon"`), `b05` `"four-thirty in the morning"`, `b07` dropping unsupported `"Unfazed"`, `b08` `"poor-fitting undershirt"` & `"tailoring level one"`, `b09` sheet-to-patch bridge & `"make close fighting harder"`, `b12` anchoring `"resumed timeline"` to `"a session restart and a routine history trim"` + `ws:v74` `"second check"`, plus `b04` driving-controls lookup phrasing (accepted as-is per reviewer note) and `b06`/`b11`/`b12` transition tightening.
  - All confirmed factual/truth fixes were applied to the spoken narration of `morgan_radio_edit_v7.json` (`803` words, `PASS`, `0` violations; frozen non-spoken metadata `trim_count_basis` retains the earlier `16–17` estimate), and the exact `host.jsonl` lookup wall times and `16 + 14 + 13 = 43` (`15` intervening) applied context cuts were directly verified against sealed `s01`/`s02`/`s03` `host.jsonl` logs (`morgan_v4_ground_truth.json` retains the aggregate `43`-cut and lookup-day receipts). For pacing, the Lead revised `b06`, `b11`, and `b12` before TTS (final aligned durations: `b06` history-trim explanation `12.005 s`, `b11` coupe recall `9.531 s`, `b12` restart & spear correction `12.829 s`), leaving final subjective pacing feel for the Stage 3 owner viewing gate.
- **Single Continuous Synthesis & Freeze (`audio_v7/`):**
  - Synthesized once via `synthesize_radio_edit.py` (`Bella`, `hpp4J3VqNfWAUOO0d1Us`, `eleven_multilingual_v2`, `2,088` Creator subscription chars delta): `314.826 s` (`5 min 14.8 s`), `mp3_ebur128` integrated `-16.3 LUFS` (`loudnorm` pass-2 output `-16.02 LUFS`), LRA `3.5 LU`, true peak `-1.7 dBFS`, master WAV SHA-256 `8dc2c69453799c0a372ee570625d4422d0e12da55ee5fed2507b7116ff48950c`, master MP3 SHA-256 `eec3f6f5087a7308dbdd16fd4a1afa569b5559eda7b5bd9357614055c4ec510f`.
  - Listened end-to-end natively (`0:00–5:14.8`, clean pronunciation of `GPT-6.1 Terra` / `Terra` / `Morgan Hale` / `Evac Shelter A-23` / `Bethann Burnette`, zero glitches, crisp silence drops at `72.443 s`, `165.926 s`, `267.641 s`, `290.734 s`) and locked in `audio_v7/FREEZE.json` (`do_not_resynthesize_without_owner_feedback: true`).

## 3. Stage 2 v3 Render, Native Video QA & Paired Dual-Family Stage 3 `SVHalluc` Verification

- **Renderer Build:** `claude-code / claude-sonnet-5-6 / medium` (`443 s`) built `render_stage2_v3_video.py` locked to `audio_v7/` and `entity_registry.json`, with built-in self-checks (`entity-registry/1`, zero developer ID leaks, zero missing font glyphs, `0` overlay collisions, `0` proof overlaps, exact silence-drop alignment, `0` pre-reveal tablet spoilers).
- **Lead Direct Native Video Playback QA (`lead-video-qa-stage2-v3.md`):**
  - *Pass 1* (`seg1.mp4` `0:00–1:55`, `seg2.mp4` `1:50–3:45`, `seg3.mp4` `3:40–5:15` watched natively with audio and motion): caught 3 visual-timing polish improvements — holding `p03` until `90.3 s` (after barricades are moved), changing `b07`'s pill to `"Foggy dawn · the outdoor oven"`, and holding `p05` until `265.8 s` right on the loaded-trunk reveal instead of showing the open trunk early.
  - *Pass 2* (re-rendered and re-watched `seg_b04_check.mp4`, `seg_b07_check.mp4`, `seg_b11_check.mp4`): all 3 timing fixes passed cleanly.
- **Stage 3 v3 R1 Paired Dual-Family `SVHalluc` + Entity-Consistency Audits:**
  - `antigravity / gemini-helium / high` (`143 s`): `APPROVE_WITH_MINOR_NOTES` (`0` Blocking, `2` Important: add `fact:bethann-seen-west-in-evac-a23` to `bethann` proof; tile/hash-verify the 6 non-contact-sheet `sealed_source_cited_by_fact` screenshots).
  - `codex / gpt-6.3-astra / medium` (`245 s`): `REVISE` (`4` Blocking / `5` Important: `B1` `"Two zombies (E)"` -> `"Two zombies (E & SE)"` matching `8 E and 13 SE`; `B2` verbatim `ws:v26` quote `"another line and pits lie beyond"`; `B3` regenerate `p04` with fire burning directly underneath the outdoor stove-oven base on bare dirt; `B4` clarify literal `"35"` rule to distinguish Day 2 ankle-sock thread from Day 3 tablets; `I1` verify all 10 `sealed_source_cited_by_fact` PNG hashes on disk and fix `survival_kit` clock `1:42:24 PM` -> exact `1:42:27 PM` matching `9ab63ac88af04807abd379fad80e2b34-34008.png`; `I2` add dedicated `loc:rural_log_house@day3_midday_clear` variant for `p05`; `I4` version-pin `article:bandana-from-cotton-sheet-and-thread@v49`; `I5` `"After a session restart and a later history trim"`).
- **Fixes, Pass 3 Native Re-Watch & Stage 3 v3 R2 Unanimous Approval:**
  - Regenerated `p04` (`bf3a58b7…`) with the small splintered-wood fire directly underneath the outdoor oven base, applied every R1 fix, verified `10/10` sealed screenshot SHA-256 digests into `stage2_v3_proofs_sheet.png`, re-rendered `morgan_hale_episode1_terra_v3.mp4` (`60.5 s`), and re-watched `seg_b04_r2.mp4`, `seg_b06_r2.mp4`, `seg_p04_r2.mp4` natively (`PASS`).
  - **Stage 3 v3 R2 Paired Verification (Unanimous):**
    - `antigravity / gemini-helium / high` (`116 s`): **`APPROVE_WITH_MINOR_NOTES`** (`0` Blocking, `0` Important; all R1 fixes `PASS`; independently verified on-disk SHA-256s of `.mp4`, `.wav`, `6/6` panels, `10/10` sealed screenshots, and `ffprobe`).
    - `codex / gpt-6.3-astra / medium` (`141 s`): **`APPROVE_WITH_MINOR_NOTES`** (`0` Blocking, `0` Important; all `9/9` R1 fixes `PASS`, all `11/11` regression & media checks `PASS`; independently verified on-disk SHA-256s of `.mp4`, `6/6` panels, `10/10` sealed screenshots, and `ffprobe`).

## 4. Final Frozen Artifact Manifest (`.runtime/evaluations/video-story-first-1475/`)

| Artifact | Telemetry / Verification | SHA-256 |
| --- | --- | --- |
| `video_stage2_v3/morgan_hale_episode1_terra_v3.mp4` | `1280×720`, `30 fps`, H.264 `yuv420p` (`314.833 s`, `9,445` frames) + AAC `48 kHz` stereo (`314.826 s`), `av_drift_s: 0.0073 s`, `71,590,493` bytes | `05e1ecd62ac9f3640b9fab9340980f0219fefda4b23b5fc4333f297df2701d81` |
| `audio_v7/morgan_hale_the_blocked_road_v7_master.wav` | Frozen `Bella` v7 master (`314.826 s`, `48 kHz` stereo, `-16.3 LUFS` MP3 / `-16.02 LUFS` WAV pass-2) | `8dc2c69453799c0a372ee570625d4422d0e12da55ee5fed2507b7116ff48950c` |
| `stage2_v3_visual_plan.json` | `185` contiguous segments, `28` non-overlapping `RAW CAPTURE` proofs, `219` overlay pairs (`0` collisions), `0` dev-ID leaks (`417` pre-encode scanned strings: `381` screen + `36` QA contact-sheet labels), `4` silence drops (`<= 0.0327 s` first-frame delta), `spear_proof_end_s: 281.0 < water_subtitle_start_s: 281.022` | `6344988ca9441b20e3e9c5c7ff441a2efd54ff5d57e6f4e39c021cd9555c3943` |
| `entity_registry.json` | `entity-registry/1`: `4` canonical entities, `6` entity-locked panels (`p01` `3830eae3…`, `p02` `8aa06c26…`, `p03` `11253708…`, `p04` `bf3a58b7…`, `p05` `73081dad…`, `p06` `a008cdb4…`), `4/4` pytest | `304249edb51e2259fe48dde65ab5cd3a6b7c8cc8f0d1743009fd2c9c41408b3c` |
| `video_stage2_v3/stage2_v3_contact_sheet.png` | `36` labeled keyframes covering all `12` beats, `4` searches, `4` silence drops, and `6` panels | `dbdbf1454a0c36d3301436827ff46804d9d5426a0481c724135a6ca82b7dab20` |
| `render_stage2_v3_video.py` | Deterministic compositor + built-in pre-flight checks | `375a97edfe7e5c8042559443d7bf3f0ecf380b569795da127d5a3926c5897611` |

## 5. Next Gate (Owner Stage 3 Video Viewing)

`#1475` remains **OPEN / `In progress`** awaiting owner viewing and feedback on `video_stage2_v3/morgan_hale_episode1_terra_v3.mp4`. No further TTS synthesis, paid API spend, multi-format expansion, `#191` second-game render, or `#143` UI work starts without owner direction.
