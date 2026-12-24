---
owner: lead
status: historical
kind: study
date: 2026-12-24
scope: "#1475 Stage 2 v11 story-first cinematic modes, Three-Tier Truth vs. Art Contract, and Great-Works Reset"
---

# Stage 2 v11: Story-First Cinematic Modes, Three-Tier Truth vs. Art Contract, and Great-Works Reset (`#1475`)

## At a glance

- **Date:** 2026-12-24
- **Issue:** [#1475](https://github.com/CVX-Hull/enactive/issues/1475) (native child of [#143](https://github.com/CVX-Hull/enactive/issues/143); `#143` Chronicle/Video UI remains parked, `#1461` Stage 2 remains held at `\$0.00`, `#191` live second-game selection remains deferred, and `#1471` `sealed-key.json` remains unopened).
- **Baseline:** `2bd9d666` (`PR #1494`, Stage 2 v10).
- **Governing Offline Contract:** `.runtime/evaluations/video-story-first-1475/video-direction-bible.md` (`video-direction-bible/2`), upgrading `video-direction-bible/1` with the Three-Tier Truth vs. Art Contract, Option A Premise-First Oriented Opening, four `#191`-portable cinematic visual modes, and Balanced Two-Pillar Quality Gate.
- **Rendered Artifact:** `.runtime/evaluations/video-story-first-1475/video_stage2_v11/morgan_hale_episode1_terra_v11.mp4` (byte-identical copy of `episode.mp4`; `1280 × 720`, `30 fps`, H.264 `yuv420p` + AAC `48 kHz` stereo, `336.467 s` / `5:36.467`, `10,094` frames, `73,970,710` bytes, SHA-256 `14d6939ce3581e92a6df64ea1df915267799d068af49a272083597a37a13fd7a`).
- **Compiled Timeline & Audio Master:** `resolved_timeline.json` (SHA-256 `ceda24d945546eee44a3394615afe46514a2fa619b601bb19cfc5301920fd748`), `morgan_hale_episode1_terra_v11_master.wav` (SHA-256 `480689b880187def94683154c25f0855ad880e5dee9c8d4fde9fddbf3da19451`).
- **Incremental Spend:** `\$0.00` extra image API spend (reused all 16 verified isometric pixel panels and 17 pixel-art icons + procedural eggs); synthesized 4 Option A opening turns (`t01a..t01d`, `30.14 s` speech) on the owner's Keychain ElevenLabs Creator subscription while reusing frozen `t03..t32` verbatim (`audio_v14/`, `34` turns total, `223,732` characters reported before and after synthesis, observed delta `0`; finalized incremental narration subscription billing is unconfirmed without a later attributable receipt; `0` live game launches, `0` spend envelopes).

## 1. Four-Track Great-Works Litmus Test & v9-vs.-v10 Post-Mortem

Owner viewing of Stage 2 v10 (`PR #1494`) identified four core filmmaking failures: an unoriented intro that confused instead of hooking the viewer, narrow horizontal gameplay slits, an unintuitive static map, and literalist anti-cinematic over-correction that dropped icons, clips, and living art in favor of PowerPoint-like flat slides. Four parallel offline tracks diagnosed the root causes before any v11 code was written:

1. **Track 1 — Great-Works Litmus Test** (`codex / gpt-6.2-sol / xhigh`, `234 s`, `swarm_track1_great_works_sol_xhigh/reply.md`): Applied the v10 process to *War and Peace*, *The Odyssey*, *Kruggsmash*, *Alone*, and *Apollo 11*, proving that strict factual audits must protect causal truth without prohibiting atmospheric composition, visual metaphor, and expressive abstraction — establishing the **Three-Tier Truth vs. Art Contract** (Tier 1 Sacred Causal Truth hard gate; Tier 2 protected Plausible Artistic Realization freedom; Tier 3 Visualized Game Abstraction via custom pixel icons, diagrams, and living maps).
2. **Track 2 — Cinema, Literature & Documentary Craft Synthesis** (`research` subagent `cb146c57`): Synthesized Herzog's critique of literalist "accountant's truth", Grierson's documentary craft, Murch's Rule of Six (`51%` Emotion + `23%` Story + `10%` Rhythm vs. `4%` 3D continuity), Homer's proem, Mayer's Redundancy Principle, Tufte, *Kruggsmash*, *Summoning Salt*, *Lemmino*, and the **15-Second Mute Test**.
3. **Track 3 — Quantitative v9-vs.-v10 Visual Post-Mortem** (`codex / gpt-6.3-astra / high`, `332 s`, `swarm_track3_v9_vs_v10_astra/reply.md`): Measured the exact v9 → v10 regressions: `73.8%` (`245.97 s`) of v10 runtime sat on unbacked flat cards, time slates, or raw captures (`45/58` shots, `backdrop_ref: None` on `58/58`), `82.1%` used static `HOLD`, `0 s` of multi-frame gameplay clips remained (down from `8` clips / `43` frames), `0` pixel icons remained (down from `17` atlas icons + `eggs` + `2` workbenches), `shelter-flashlight` and `fire-dies-at-89` sliced captures into `648 × 32 px` (`2.25%` of screen area) horizontal slits, and a 3-dot schematic replaced v9's `2560 × 1440` Living Terrain Map.
4. **Track 4 — Modular Four-Mode Engine & Opening Architecture** (`explorer` subagent `c8b6ed7f`): Designed the game-neutral `#191`-portable four-module visual extension (`map_renderer.py`, `icon_library.py`, `surface_cards.py`, `gameplay_view.py`), Option A vs. B openings, and the fast Two-Pillar Animatic Gate before full rendering.

The owner approved **Option A** (Premise-First Atmospheric Hook) and the full `video-direction-bible/2` upgrade (`docs/decisions/owner-decisions-archive.md#video-story-first-1475-great-works-artistic-license-and-cinematic-modes-2026-12-24`).

## 2. Upgraded `#191`-Portable Engine (`video-direction-bible/2`)

`codex / gpt-6.2-sol / medium` upgraded `.runtime/evaluations/video-story-first-1475/engine/` (`episode_direction/2`, `theme_pack/2`, `resolved_timeline/2`, `render_manifest/2`) while preserving v10's 6-bus music-free two-voice `audio_mixer.py` intact:

- **9 Strictly Game-Neutral Shared Modules:** `schema.py`, `timeline_compiler.py`, `audio_mixer.py`, `map_renderer.py`, `icon_library.py`, `surface_cards.py`, `gameplay_view.py`, `visual_compositor.py`, and `audit_checks.py` (`check_game_neutrality()` confirms `0` episode-specific tokens across all 9 shared modules), with CDDA palette/icons/drawers isolated inside `cdda_binding.py` (`CDDA_THEME_PACK_V2`).
- **4 Cinematic Visual Modes & Hard Floors:**
  1. Edge-to-edge full-bleed `1280 × 720` animated panels (`full_bleed_panel`, optional display title overlay, pixel `icon_chain` badges, feathered lower-third subtitles, floating lower-left `chapter_ribbons` replacing blank time slates).
  2. Declarative 6-layer `2560 × 1440` Living Illustrated Terrain Map (`map_renderer.py`: biome noise, scatter trees/rocks, curved road splines, moving survivor/vehicle pawns, growing trails, directional retreat arrowheads, pulsing threat markers, compass-rose label exclusion).
  3. Zero-slit contextual gameplay clips and spotlights (`gameplay_view.py`: hard `crop_sanity` `>= 40%` width/height and aspect `<= 2.4`, `Frame i/N` step counter, independently sourced magnified translucent proof chips with matching pixel-art icon badges).
  4. Expressive pixel-art icon library, animated workbenches, `tile_layer_diagram` (fuel transfer + external ignition badge + dynamic quote clearing), drifting-page `metaphor_stage`, portrait `intro_stage`, and world-grounded tactile stationery (`surface_cards.py`: `0%` unbacked flat slides).
- **Tightened Verification Suite:** `68/68` unit and negative-mutation tests pass in `engine/test_engine.py`, including hard `crop_sanity`, live-backdrop checks, strict 5-mode Bible living-runtime (`>= 70%`) and max-static-hold (`<= 8.0 s`) gates, and designated panel-artwork receipt binding (requiring an artwork-designated receipt distinct from `op_refs` and rejecting missing/null `image_receipt_ref`, wrong paths, non-canonical relative `..` capture paths, and omitted `primary_capture` substitutions).

## 3. Animatic Gate, Full Render, Lead Playback QA & Multi-Family Stage 3 Reviews

1. **Two-Pillar Animatic Gate (`--animatic-only`):** Before full MP4 encoding, `build_episode1_v11.py --animatic-only` generated intermediate pre-render contact sheets (`animatic_contact_sheet.png` and `animatic_360px_sheet.png`, later superseded when `--full` rebuilt `video_stage2_v11/`, `0` pre-render hard failures). Lead visual inspection caught and fixed four visual defects prior to full render: cropping `char_morgan_hale.jpg` into a single-figure portrait (`stage2_v11_assets/morgan_portrait_single.jpg`), elevating `"THE BLOCKED ROAD"` to a `64 px` upper-right display title over `p01`'s dark rafters, tightening unlabeled `icon_chain` pills with framed cells, switching menu-screen clips (`cordage-and-patches`, `trunk-audit`) to full `960 × 640` width, and removing overlapping mid-frame reveals.
2. **Stage 3 R1 Paired Reviews (`45cfb4bf…`):**
   - **Opposite-family Cinema & Storytelling Review** (`reviewer` / Gemini Pro `11f1d18e`): Watched all four `0:00–5:36.4` preview chunks with audio (`0.5 FPS`, plus `1.0 FPS` spot-checks) and `proofs_sheet.png`; returned `CHANGES REQUESTED` (`0` Blocking, `5` Important: `intro_stage` `3→1→2` card pop-in + portrait badge headroom, map bowtie loop + compass-rose collision + post-arrival `1.10 s` drive flash, 3 proof-chip top-edge line clips, `10.63 s` Day-2 `p11` reuse during Day-3 field-guide search, and lighter-inside-oven-storage diagram semantics).
   - **Forensic & Truth Review** (`codex / gpt-6.3-astra / high`, `530 s`): Returned `CHANGES REQUESTED` (`5` Blocking, `5` Important, `3` Minor), catching genuine Tier-1 causal/chronology/mechanics errors: `"0 mph · wedged"` contradicting untested excavator mobility (`ws:v19`), premature Day-3 purification tablets on the Day-1 rural house shelf, wrong simple knife spear workbench recipe vs. `op:s03:605`, end-of-run `"43 CONTEXT RESETS"` + afternoon clock/backdrop on Day-3 morning's 15-trim search (`ws:v89`), lighter moved as cargo in `storage-to-ground`, inflated 6-mode living runtime (`68.19%` true 5-mode), reversed shelter/house map bearings vs. `op:s01:611`, backdrop/shot discovery-clock mismatches, premature `4 mph` coupe motion proof before Terra's accelerate-controls query, and an audit gap accepting swapped panel images.
3. **Stage 3 R2 Remediation & Verification (`131c0229…`):** `codex / gpt-6.2-sol / medium` (`714 s`) attempted remediation of all R1 findings across `engine/` and `build_episode1_v11.py` (including replacing the Day-3 `p11` reuse with the animated `FIELD GUIDE · BANDANA vs. PATCHES` workbench and tightening `LIVING_KINDS` to the exact 5 Bible modes at `72.35%`).
   - **Opposite-family Cinema R2 (`reviewer` / Gemini Pro `11f1d18e`):** Re-watched all modified segments and returned **`APPROVE WITH MINOR FIXES`** (`0` Blocking, `0` Important; all 5 R1 cinema defects confirmed resolved).
   - **Forensic R2 (`codex / gpt-6.3-astra / high`, `283 s`):** Confirmed `8/13` resolved (`5` open: `B4` trim-causality wording on the reset card, `I2` western-branch vs. northeast second-house identity per `ref_index.json:25420`/`127311`, `I5` panel-vs-raw receipt separation, `M1` opening timing, and `M2` badges on all 11 proof chips, plus two minor regressions: premature `"fire catches"` caption before ignition and Day-1 supply-shelf clock `5221767`).
4. **Stage 3 R3 Final Render & Audit Hardening (`14d6939c…`):**
   - Applied all R2 visual/truth/clock/badge fixes and re-rendered `14d6939ce3581e92a6df64ea1df915267799d068af49a272083597a37a13fd7a` (`0` hard failures, `0` advisories).
   - **Forensic R3 (`codex / gpt-6.3-astra / high`, `141 s`):** Confirmed `B4`, `I2`, `M1` (explicit editorial exception for `26.4 s` map launch under frozen `30.14 s` opening narration + `2.2 s` onset floor), `M2` (`11/11` badged proof chips), ignition caption, supply-shelf clock (`5221767`), `23/23` correct panel artwork bindings, `70/70` supporting capture bindings, `0` slits/Bethann bleed, and full media/audio parity on `14d6939c…` — leaving only `I5` in-memory audit bypasses in `engine/audit_checks.py`.
   - **PR R1 & Final `I5` Hardening (`codex / gpt-6.3-astra / high`, `267 s`):** Caught two further `I5` bypasses (non-canonical `..` relative paths and omitted `primary_capture`), finalized-billing wording, two missing failed delegate rows, and three minor doc items. Hardened `engine/audit_checks.py` to require a designated artwork receipt (`panel:*` / `kind="artwork"`) distinct from `op_refs` plus `os.path.normpath` capture normalization, verified all five `I5` mutations fail `check_receipts`, confirmed `68/68` tests pass in `engine/test_engine.py`, and re-verified `pre_render_audit.json` + `post_render_audit.json` (`0` hard failures, `0` advisories) on the unchanged `14d6939c…` MP4.
5. **Lead Native Playback QA (`lead-video-audio-qa-stage2-v11.md`):** Watched all four sequential `640 × 360` preview chunks end-to-end on R1 (`0.5 FPS` frames + continuous `100%` audio), re-watched all modified segments on R2 (`1.0 FPS` opening/map/drive, `0.5 FPS` Act 2/3), and spot-watched all three final R3 visual edits on `14d6939c…` (`1.0 FPS` `two-retreats-before-breakfast` and `storage-to-ground` → `advanced-inventory-and-ground-fire`, `0.5 FPS` `15 TRIMS SINCE PARKING`). Uninterrupted `30 FPS` real-time audience viewing remains with the owner at the Stage 3 Owner Video Viewing Gate.

## 4. Final Verified Delivery Metrics (`14d6939c…`)

| Metric | Target (`video-direction-bible/2`) | Measured (`14d6939c…`) | Status |
| --- | --- | --- | --- |
| Format & duration | `1280×720`, `30 fps`, H.264/AAC `48 kHz` | `336.467 s` (`10,094` frames, `73,970,710` B) | Pass |
| 5-mode living visual runtime | `>= 70%` | `72.35%` (`7,303 / 10,094` frames) | Pass |
| Flat unbacked slides | `0%` | `0.0%` | Pass |
| Max static hold | `<= 8.0 s` | `7.933 s` | Pass |
| Min gameplay capture crop ratio | `>= 40%` w/h, aspect `<= 2.4` | `63.33%` w / `100%` h, max aspect `1.50` | Pass |
| Visual variety (`55` shots) | All 4 cinematic modes | `23` panel shots (`16` unique), `7` clips (`38` frames), `6` maps, `49` icon uses | Pass |
| WAV integrated / true peak | `-16.0 ± 0.5 LUFS` / `<= -1.50 dBTP` | `-16.02 LUFS` / `-1.800 dBTP` (`0` clipped) | Pass |
| MP4 integrated / true peak | `-16.0 ± 0.5 LUFS` / `<= -1.50 dBTP` | `-16.02 LUFS` / `-1.772 dBTP` (`0` clipped) | Pass |
| Two-voice speaker parity (`AFFECT`) | `<= 1.0 LU` (`ABSENT`) | `0.974 LU` (`ABSENT`, `0` uncovered handoffs) | Pass |
| Engine suite & game neutrality | `100%` pass, `0` hits across 9 shared modules | `68/68` passed, `0` hits, `5/5` `I5` mutations rejected | Pass |

## 5. Next Gate

- **Stage 3 Owner Video Viewing Gate (`#1475` remains OPEN / `In progress`):** Owner watches `.runtime/evaluations/video-story-first-1475/video_stage2_v11/morgan_hale_episode1_terra_v11.mp4` natively (`open ".runtime/evaluations/video-story-first-1475/video_stage2_v11/morgan_hale_episode1_terra_v11.mp4"`). All parked boundaries (`#143` Chronicle/Video UI, `#1461` Stage 2 `\$0.00` hold, `#191` live second-game selection, `#1471` `sealed-key.json`) remain untouched.
