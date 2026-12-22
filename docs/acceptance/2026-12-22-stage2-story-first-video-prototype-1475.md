---
owner: lead
status: historical
kind: study
date: '2026-12-22'
scope: '#1475 Stage 2 story-first video prototype (4 min 45.2 s Morgan Hale Episode One locked to frozen Stage 1 v5 audio master with zero re-synthesis, Living Spatial Canvas, 17 spotlighted RAW CAPTURE receipts, 6 consistent DRAMATIZATION panels, and selective transient AI-note overlays) plus Stage 3 direct native playback QA and paired two-family SVHalluc verification stopping cleanly at the Stage 3 Owner Video Viewing Gate'
---

# Stage 2 Story-First Video Prototype & Automated Stage 3 Playback / `SVHalluc` QA (`#1475`)

## At a glance

- **Date:** `2026-12-22`
- **Issue:** `#1475` (*Prototype Story-First Radio-Edit, Living Spatial Canvas, and Illustrated Video Pipeline*, native child of `#143`)
- **Base commit:** `b1d91088cb7c84aba8a5dc3162858f29d8154e2f` (`PR #1483`)
- **Standing:** **Stage 2 rendered and Stage 3 final-render verification completed with `0` Blocking and `0` Important defects** (Lead direct native playback QA `PASS`; Stage 3 R2 paired two-family `SVHalluc` audit: Judge 1 `codex / gpt-6.3-astra / medium` returned literal `NEEDS_FIX` solely on `2` residual Minor items with `0` Blocking / `0` Important, Judge 2 `antigravity / gemini-helium / high` no-shell returned `APPROVE` with `0` Blocking / `0` Important and the same `2` residual Minor deferrals; Lead explicitly accepted both optional Minor deferrals without re-rendering). **STOPPED at the Stage 3 Owner Video Viewing Gate.**
- **Scope & Spend Guardrails:** Strictly **`$0.00`** paid provider API spend in Stage 2 (`0` ElevenLabs calls — locked strictly to frozen Stage 1 v5 `audio_v5/` master; `0` paid image API calls — all panels generated via built-in `image-generator`; `0` live game launches; `0` edits to live runtime, player host, curator host, or `web/app/`). `#143` Chronicle/Video UI remains parked, `#1461` Stage 2 remains held at `$0.00`, `#191` second-game selection remains deferred, and `.runtime/evaluations/video-storyboard-1471/sealed-key.json` remains unopened (`chmod 444`).

## 1. Delivered Artifact Summary & Cryptographic Custody

All Stage 2 production files remain offline under git-ignored `.runtime/evaluations/video-story-first-1475/`:

| Artifact | Purpose / Specs | SHA-256 |
| --- | --- | --- |
| `video_stage2/morgan_hale_episode1_the_blocked_road.mp4` | Final frozen `series_episode` Episode One (`1280×720`, `30.0 fps`, `h264` `yuv420p` `bt709`, `aac` `48000 Hz` stereo `192 kbps`, `90,168,658 bytes`, `video_duration_s: 285.166667`, `audio_duration_s: 285.151`, `av_drift_s: 0.0157 s`) | `29de8a8001f5cc63b92ad61a6f030937ea082da21d2f7bcfae9a7e8f6ea7d77e` |
| `audio_v5/morgan_hale_the_blocked_road_v5_master.wav` | Frozen Stage 1 v5 `Bella` master (**unchanged; zero audio re-synthesis**) | `0f1f2cdf175329d89453ffe21d64f2dbb3919ed3b70418a1f9d1f9e6dcecbaba` |
| `render_stage2_video.py` | Deterministic Pillow + numpy + FFmpeg compositor (`36.2 s` full render wall time) | `1bfab2658bb5a87fc03c017e614886ccad7fabc69e4bdcf5ed7ddc9095fd8666` |
| `stage2_visual_plan.json` | Machine-verifiable frame-locked visual plan (`schema: stage2-visual-plan/1`, `94` balanced subtitle cues, `17` distinct verified `RAW CAPTURE` receipts, `6` `DRAMATIZATION` panels) | `7d5e04e599ce273b2b369834284ec980f879e7ba6b46325874deaa56d2d3354c` |
| `stage2_assets/panels/style_sheet_morgan_hale.jpg` | Locked Morgan Hale character & world style-reference sheet | `0613ab0330f2ec5e09df5e771e80223ef5b7466999a669819b0bab4757f73a47` |
| `stage2_assets/panels/p01_dark_shelter_opening.jpg` | `DRAMATIZATION` Panel 1 (`00:00–00:33.3`): dark Evac Shelter A-23 opening | `8e50cd7af759304412da13a0928bde72b9ba3ea2291b68dce56997f9396930d2` |
| `stage2_assets/panels/p02_excavator_roadblock.jpg` | `DRAMATIZATION` Panel 2 (`01:15.5–01:32.0`): Unity roadblock & silent excavator | `03e560f27cbf1abe607f91ff8c1e3550a26755429810a21c9c962f42c9ad882b` |
| `stage2_assets/panels/p03_luxury_coupe_barricades.jpg` | `DRAMATIZATION` Panel 3 (`01:43.0–01:55.5`): Luxury Coupe stopped short of barricades | `572fd018f44c390874374542b1817877b77ffb6d3ee9f107a78bc8ebefdad003` |
| `stage2_assets/panels/p04_outdoor_oven_dirt_fire.jpg` | `DRAMATIZATION` Panel 4 (`02:37.2–02:53.0`): outdoor oven beside bare-dirt fire | `35214e3a689c961bc17fa707d13ec0ff7a7b52a24de4e7ca171a99912134835a` |
| `stage2_assets/panels/p05_coupe_other_trunk.jpg` | `DRAMATIZATION` Panel 5 (`03:34.4–03:40.2`): second coupe trunk with toolbox & survival kit | `dc58bb0023e55889e48d4bed0d57e8bb6a236345d18683553b3988a88a1f2d94` |
| `stage2_assets/panels/p06_rural_house_signoff.jpg` | `DRAMATIZATION` Panel 6 (`04:30.0–04:39.5`): calm twilight rural house porch sign-off | `aa68a537c56b66fbad6cb2f654e9f682936b0f2e8ef03609c0a4e503f428c44d` |

## 2. Visual Architecture Implemented (Per Owner Stage 2 Ruling)

1. **Full-frame survival-show visual grammar (no permanent side rail):** A continuous `2560 × 1440` north-up topographic **Living Spatial Canvas** renders a continuous schematic reconstruction of Morgan Hale's evidenced route across Evac Shelter A-23, North Road, Unity Roadblock, Roadside Coupe, Rural House, Western-Branch House, and the northern approach field above Southern Settlement using `coords_hint` and interpolated Bézier curves (`MOVES` animation-endpoint continuity assertion `< 3 px`), animated foot/car/retreat trails, pulsing directional threat pins, and eased camera pans.
2. **Spotlighted `RAW CAPTURE` proof frames (`17` unique verified receipts):** Every raw game screenshot (`media_receipt_index.json`, SHA-256 checked at render time with zero quarantined refs) appears with its amber `RAW CAPTURE` header, exact in-game clock, highlighted focus box, and concise diegetic caption across three layouts: `15` full dimmed-surround spotlights (`0.55` background dim) with zoomed sidebar loupes (`14` message-log crops plus `coupe_turn` vehicle status), `1` undimmed `excavator` corner thumbnail inset (`79.0–82.8 s`, no loupe, global badge remains `DRAMATIZATION`), and `1` `refugee_search` wide-search spotlight (`241.0–259.5 s`, `0.25` background dim, no loupe).
3. **Selective transient AI/system cards & silence-drop timing:** Cream lined-paper note cards (`LIVE PLAYER MIND` / `BACKGROUND FIELD GUIDE`, `AGENT NOTE · ws:v18`, `AGENT NOTE · ws:v26 (UNVERIFIED TERRAIN)`, `AGENT NOTE · ws:v52`, `FIELD GUIDE NOTE · v48`, `CONTRADICTED REPORT`) and dark `PLAN vs. REALITY` / `EXECUTION LEDGER` cards enter selectively on high-payoff moments and exit cleanly. All four silence drops align within `<= 47 ms` of frozen `audio_v5` telemetry:
   - Excavator shutdown (`b03`): audio `88.025 s`, visual `88.000 s` (`-25 ms`)
   - Outdoor oven `"There’s nothing to light there."` (`b06`): audio `163.908 s`, visual `163.900 s` (`-8 ms`)
   - Second coupe trunk tablets (`b08`): audio `216.977 s`, visual `217.000 s` (`+23 ms`)
   - Guarded `T1` contradicted spear report (`b09`): audio `260.247 s`, visual `260.200 s` (`-47 ms`)
4. **Explicit `P-TRUTH` attestation & quarantine discipline:** Global bottom-right attestation pill accurately reflects `DRAMATIZATION`, `LEDGER MAP`, or `RAW CAPTURE` on every frame. Quarantined `final:s03` is absent everywhere; quarantined `T1` (`hint:950683dfa3484853aa723ebd87e1f400`) appears solely as verbatim quoted text inside `CONTRADICTED REPORT`, paired with `EXECUTION LEDGER · op:s03:607` (`1 simple knife spear crafted (4:49:05 PM)`). The unlocated refugee center uses floating `?` cards with zero geographic map pin, and Episode One ends quietly with zero summary stats and zero closing moral.

## 3. Stage 3 Automated Verification: First-Pass Findings, Fixes & Re-Verification

Stage 3 verification combined (a) Lead end-to-end native `.mp4` playback watching (`00:00–04:45.2` across three overlapping `480p` H.264/AAC QA segments with full motion and audio, logged in `.runtime/evaluations/video-story-first-1475/lead-video-qa-stage2.md`) and (b) paired two-family `SVHalluc` audio-visual truth audits on the first-pass frozen render (`SHA-256` `b8e9afdeb66e460af90e985424c502e03c3d51d7c393431faf2c5ed6388ed066`), built initially by `claude-code / claude-sonnet-5-6 / medium` (`314 s`; note: Claude Code hit its 5-hour usage limit on the final wrap-up message after completing all 5 artifacts and full render — `models_reported: ["claude-sonnet-5-6"]`, `safety_stops: 0`, `fallback_credit: null`).

### First-Pass Findings Caught & Resolved Before Final Freeze

| ID | Source | Severity | Defect Found in First-Pass `.mp4` (`b8e9afde...`) | Fix Applied in Final `.mp4` (`29de8a80...`) | R2 Verification (`gpt-6.3-astra`) |
| --- | --- | --- | --- | --- | --- |
| `J1-B1` | Judge 1 (`codex / gpt-6.3-astra / medium`) | **Blocking** | `p05_coupe_other_trunk.jpg` opened at `207.0 s`, showing the loaded toolbox/tablets during the empty-trunk beat (`Trunk #1: 0.00 / 200 L (empty)`). | Held zoomed `LEDGER MAP` through `214.1 s` while `Trunk #1` displays and fades out; transitioned to `p05` at nominal midpoint `214.4 s` (cross-dissolve `XF = 0.55 s` begins blending at `214.125 s`, after `Trunk #1` has exited) on `"Another is loaded:"` and landed centered `Trunk #2 (87.76 / 200 L): Toolbox + survival kit · 35 tablets` on Silence Drop #3 (`217.0 s`). | **PASS** |
| `J1-B2` + `J1-I1` | Judge 1 + Lead direct watch | **Blocking** + **Important** | `water_tablets_tail` (`op:s03:631`, `5:25:02 PM`) magnified `"Now reading Sew What? Clothing! / It's too dark to read!"` rather than water treatment, and `spear_complete_tail` overlapped water narration by `2.622 s`. | Ended `spear_complete_tail` and `spear_timeline` cleanly at `231.85 s` (before `231.878 s`), removed `water_tablets_tail` from `CAPTURES` (`17` verified `RAW CAPTURE` stills), and added a separate `LEDGER MAP` card `EXECUTION LEDGER · 4:49:40 PM` (`10 water in gallon jug · 3 purification tablets / Status at 5:25:02 PM: still purifying`). | **PASS** |
| `J1-I2` | Judge 1 | **Important** | Southern settlement route reached the `Southern Settlement` node and placed `Zombie · 60 S` northeast of Morgan. | Stopped `T_SETTLE_FIELD` in the field north of `Southern Settlement`, with `Zombie · 60 S` placed strictly south of Morgan's endpoint. | **PASS** |
| `J1-I3` + `J2-M3` | Judge 1 + Judge 2 (`antigravity / gemini-helium / high`, no-shell) | **Important** + **Minor** | Persistent top chyron stayed `DAY THREE · Rural House` over the Day Two `6:49:47 AM` Refugee Center flashback (`241.0–259.5 s`), and `end_unknown` overlapped `"North Road"` / `"Evac Shelter A-23"`. | Switched top-bar chyron to `FLASHBACK · DAY TWO · 6:49 AM · Rural House` (`240.8–259.8 s`) and moved `end_unknown` to clear upper-left forest `(48, 62)`. | **PASS** |
| `J2-I1` | Judge 2 | **Important** | Global attestation pill flipped to `RAW CAPTURE` during the `11%` `excavator` inset over un-dimmed `p02` (`79.0–82.8 s`). | Kept global attestation pill `DRAMATIZATION` for thumbnail insets (inset box already displays its own `RAW CAPTURE` header + clock). | **PASS** |
| `J2-I2` | Judge 2 | **Important** | `quote_v26` `p_truth_notes` claimed `"not shown as observed terrain"` while `p03` dramatized a distant second barricade line. | Updated card header to `AGENT NOTE · ws:v26 (UNVERIFIED TERRAIN)` and `p_truth_notes` to `"dramatization of reported agent note ws:v26; not verified terrain"`. | **PASS** |
| `J1-M1` / `J1-M2` / `J2-M1` / Lead QA | Judge 1 + Judge 2 + Lead direct watch | **Minor / Polish** | Western-branch threat bearing & `"Western-Branch House"` left-edge clipping; `Oven · 169.75 lb` overlap on `Rural House`; `pavement_fire`, `coupe_turn`, `arm_guards` loupe crops and `sapling` caption alignment; `00:25` corner-map/kit pill fade overlap; straight subtitle quotes; opening/closing title scrim contrast; `stamp_oven` (`Containment unverified`) & Refugee Center (`re-parked (v75)` / `give-up rule met`) chips. | Fixed all crops, bearings, label margins, card placements, chip copy, matched curly quotes across `94` subtitle cues, corner-map fade-out (`24.6 s`), and `0.62` opening/closing scrims; re-rendered full `.mp4` (`36.2 s`) and re-watched `00:00–04:45.2` end-to-end natively (`PASS`). | **PASS** |

### Paired Two-Family Stage 3 R2 Verification & Intentional Minor Dispositions

Both independent model families audited the final frozen render (`29de8a80...`), confirming **`0` Blocking and `0` Important defects** (`17/17` receipt hashes/clocks, `6/6` panel hashes, unchanged `audio_master` `0f1f2cdf...`, `0.0157 s` AV drift, `94` balanced curly-quote subtitles, guarded `T1` only):
- **R2 Judge 1 (`codex / gpt-6.3-astra / medium`, `76 s`, shell frame-decoding + SHA-256 verification):** Returned literal **`NEEDS_FIX`** strictly because the R2 brief asked for zero outstanding findings including Minor, marking every Blocking/Important/geographic/crop/subtitle/integrity check **PASS** and failing only the `2` optional Minor items (`J2-M2`, `J2-M6`) below.
- **R2 Judge 2 (`antigravity / gemini-helium / high`, `77 s`, no-shell read-only verification):** Returned literal **`APPROVE`** (`0` Blocking, `0` Important), confirming resolution of both R1 Important findings (`J2-I1`, `J2-I2`), Judge 1's Blocking/Important findings, `J2-M1`, `J2-M3`, and JSON-to-JSON hash consistency while noting the same `2` optional Minor deferrals (`M2`, `M6`) and `2` guardrail-compliant `DRAMATIZATION` observations (`M4`, `M5`).

**Lead disposition of the `2` residual Minor items (distinct from universal reviewer `APPROVE`, accepted by Lead without churn):**
- **`J2-M2` (optional visual director notes):** Kept the `202–207 s` `LEDGER MAP` walk back to the coupe uncluttered (omitting an extra fire-loss icon montage) and kept `EXECUTION LEDGER · op:s03:607` focused on the single spear craft (`4:49:05 PM`) without duplicating a `host:s03:9317` strip — zero false claims introduced.
- **`J2-M6` (plan metadata convenience):** Full overlay display text is hashed via `render_stage2_video.py` (`1bfab2658bb5a87f`), and `media:morgan:spear_complete_tail`'s `visibility: "retrospective_tail"` is pinned in `media_receipt_index.json`.

## 4. Stage 3 Owner Video Viewing Gate (Stop Condition)

- **Owner playback command:** `open "/Users/shilongdai/Developer/CDDA Player/.runtime/evaluations/video-story-first-1475/video_stage2/morgan_hale_episode1_the_blocked_road.mp4"`
- **Contact sheet (24 labeled frames):** `.runtime/evaluations/video-story-first-1475/video_stage2/stage2_contact_sheet.png`
- **Lead timestamped playback QA notes:** `.runtime/evaluations/video-story-first-1475/lead-video-qa-stage2.md`
- **Next step:** Stop here for owner viewing and adjudication of Episode One before deciding whether to refine Stage 2, render additional format profiles (`short_clip`, `deep_dive`), generalize to a second game under `#191`, or discuss `#143` Chronicle/Video UI.
