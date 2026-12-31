---
owner: lead
status: active
date: '2026-12-24'
scope: 'Standing game-general Story-First Video Storytelling Standard (offline prototype; #143 UI parked)'
review_trigger: 'Offline video engine promotion (#1499), #143 reopening, or owner storytelling-standard revision'
---

# Story-First Video direction

## At a glance

- This page holds the standing game-general Story-First Video Storytelling Standard settled on 24 December 2026, when the owner accepted the offline Episode One at the Stage 3 viewing gate. [Owner decision](../decisions/owner-decisions.md#video-story-first-1475-stage3-acceptance-and-consolidated-standard-2026-12-24)
- The Chronicle/Video UI stays parked under [#143](https://github.com/CVX-Hull/enactive/issues/143). The tracked offline compiler lives in `tools/story_video/` ([#1499](https://github.com/CVX-Hull/enactive/issues/1499)), reading sealed current `campaign-run/20` sessions via `harness/evaluation/core/sources.py` and indexed legacy archive sessions via `harness/historical/`, compiling declarative `editorial_plan/1` JSON to `episode_direction/2` and `resolved_timeline/2`, planning turn-ID-keyed speech gains, and resolving synthesis credentials lazily through `tools/credentials.py`.
- The standard applies across games. The accepted episode provides CDDA evidence, and a second game is a future portability check. [#191](https://github.com/CVX-Hull/enactive/issues/191)

## Story-first genre framing and chronological openings

Match the format to the game and episode. Use a survival show for CDDA and keep other genres and formats available. Give the opening 0–25 seconds to gameplay stakes and establish them in chronological order. Keep unannounced spoilers, memory or notes demonstrations, moralizing and telemetry dumps out of the opening.

Present the playing system as one contestant, credited by its display name or show nickname. Highlight noteworthy AI capabilities and show their limits honestly. Use Earned Narrative Transitions. Introduce every consequential prop or setup before it matters, then pay it off, explicitly park it, or cut it. Draw recaps only from events the audience has witnessed.

## Three-tier truth and four portable visual modes

- **Tier 1, factual truth.** Hard-gate viewer-facing causality, quantities, chronology and verbatim attribution. Keep complete machine-readable provenance in the render manifest under [P-TRUTH](../charter.md#p-truth-preserve-game-truth).
- **Tier 2, cinematic treatment.** Use the full-bleed 16:9 frame, atmosphere and rhythm to serve the story.
- **Tier 3, game abstraction.** Use expressive visuals in the game's style. Preserve the Tier 1 facts those visuals communicate.

Use the following modes across game bindings.

1. **Illustrated panels.** Use full-bleed, game-style-analogous art and floating chapter ribbons. Require the six-field physical-plausibility brief in `entity_registry/2` before rendering an entity.
2. **Living Illustrated Terrain Maps.** Declare the map and its progression with the episode data and game theme.
3. **Contextual gameplay clips.** Use multiple frames, at least a 40% crop ratio and an aspect ratio of at most 2.4. Keep enough gameplay context to read the action and use translucent proof chips where needed.
4. **Icon workbenches.** Explain game abstractions with pixel-art icons. Exclude flat text-bullet slides.

Use a shared 12-column, 8 px HD Title-Safe composition. Give shots deliberate durations and avoid strobing. Keep persistent corner attestation labels out of finished frames. Compile the audio and visuals from one word-anchored timeline. The compiler uses `video-direction-bible/2`, `editorial_plan/1`, `audio-turns-freeze/2` (with turn paths relative to `FREEZE.json`'s parent directory), `episode_direction/2`, `entity_registry/2`, `theme_pack/2`, `resolved_timeline/2` and `render_manifest/2`.

## Music-free natural-flow two-voice soundscape

Use `natural-flow-v4/1` and `voice-casting-architecture/2`. Audition two distinct natural studio voices on the current production speech tier. The narrator and contestant should sound warm, pleasant and easy to listen to. Omit theatrical whisper or chuckle tags and narrowband EQ distortion. Match the voices within ±1.0 LU and keep true peaks at or below −1.50 dBTP.

Use six `IEZA+S` buses, `NARRATOR`, `GAME_VO`, `EFFECT`, `ZONE`, `AFFECT` and `INTERFACE`. Default to music-free `AFFECT = ABSENT`. Spot `ZONE` keynotes to locations, use restrained organic Foley and leave room for silence and *ma*. `INTERFACE` remains allocated silently until timed native game audio exists, entering through a one-way offline timed-audio ingest path.

## Balanced Two-Pillar Watchability + Truth Gate

- **Watchability.** Run a fast animatic or cinema review before full render. Use the 15-Second Mute Test to check whether the visuals carry the beat. Apply Murch's editing priorities, with emotion, story and rhythm ahead of spatial continuity.
- **Truth and delivery.** Run lean checks of causality, evidence, attribution and delivery alongside the watchability review. Verify the finished cut in uninterrupted native playback before owner viewing.

The [Stage 3 closeout](../acceptance/2026-12-24-stage2-full-retrospective-closeout-and-cleanup-1475.md) records the accepted cut and the evidence behind the standard.
