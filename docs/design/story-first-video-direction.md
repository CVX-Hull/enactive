---
owner: lead
status: active
date: '2027-01-01'
scope: 'Standing game-general Story-First Video Storytelling Standard (offline compiler; #143 UI parked)'
review_trigger: 'Offline video engine updates, #143 reopening, or owner storytelling-standard revision'
---

# Story-First Video direction

## At a glance

Use the [production storage procedure](../operations/evidence-cleanup.md#managing-working-files)
for generated assets, working renders and releases. Record paths relative to
the declared asset root or theme file so a clean build can use the sealed inputs.

- This page holds the standing game-general Story-First Video Storytelling Standard settled on 24 December 2026 ([Stage 3 acceptance](../decisions/owner-decisions.md#video-story-first-1475-stage3-acceptance-and-consolidated-standard-2026-12-24)) and strengthened on 31 December 2026 after the `#1749` Stage 3 viewing audits ([serialization and cinema upgrade](../decisions/owner-decisions.md#willowdale-ep2-serialization-and-cinema-upgrade-2026-12-31), [v3 craft upgrade and Stage 0 decoupling](../decisions/owner-decisions.md#story-video-v3-craft-stage0-decoupling-and-i2v-bakeoff-2026-12-31)).
- The Chronicle/Video UI stays parked under [#143](https://github.com/CVX-Hull/enactive/issues/143). The tracked offline compiler lives in `tools/story_video/` ([#1499](https://github.com/CVX-Hull/enactive/issues/1499)), with renderer-agnostic media probing and font metrics isolated in `tools/story_video/media_probe.py` so `editorial.py` remains free of renderer imports. It reads sealed current `campaign-run/20` sessions via `harness/evaluation/core/sources.py` and indexed legacy archive sessions via `harness/historical/`, verifies historical contestant quotes (`GAME_VO`) directly from sealed session traces and commits, compiles declarative `editorial_plan/1` JSON to `episode_direction/2` and `resolved_timeline/2`, plans turn-ID-keyed speech gains, and resolves synthesis credentials lazily through `tools/credentials.py`.
- The standard applies across games. Game-general narrative, visual, motion and truth rules stay in `tools/story_video/` and this standard; game-specific craft and visual bindings stay isolated in each game's binding module (`tools/story_video/cdda_binding.py` for CDDA). [#191](https://github.com/CVX-Hull/enactive/issues/191)

## Episode numbering

[Number episodes within each campaign](../decisions/owner-decisions.md#campaign-episode-numbering-2027-01-01).
Include the campaign name wherever a number alone could be ambiguous.
The Morgan Hale film belongs to a separate campaign. Willowdale Episode 1
is *Day One: Out of the Dark*. Its next chapter is Willowdale Episode 2.

Historical records use project-wide numbers. In those records “Episode Two”
for Willowdale covers the original multi-day cut and the later Day One edits.
The old “Episode Three” refers to the proposed follow-on. Keep original study names,
citations, file paths and sealed media intact. A recut keeps its episode number.

## Gameplay and continuity

For [Willowdale](../decisions/owner-decisions.md#willowdale-gameplay-led-edit-2027-01-01), let actual play carry the action.
Keep the viewer oriented to the same character, place and objective through the
decision and its consequence. Follow movement within the game image. Enlarge a
message or inventory line when it answers a question the map cannot. Use maps to
orient a journey and occasional illustration to establish a place or separate chapters.
Leave room for the viewer to see a result before the narrator explains its significance.

[Frame each action for its narrative purpose](../decisions/owner-decisions.md#episode-camera-purpose-2027-01-01).
Start with the useful playing field. Show where the character is, where
they are going and the obstacle or landmark that explains the choice.
Before moving closer, name the detail the viewer needs to read. If one
view can hold the action and its consequence, keep it still. Prefer a
small inset when only a label needs magnification. Return to a wider
view before the next decision depends on distance or direction.

Compare the proposed crop with the source and adjacent shots at playback
size. Check the edges, subtitle area and overlays. A wider view can reveal
a menu instead of terrain. The minimum crop rule only sets a technical
limit. It cannot decide what to frame.

The offline compiler works from selected observations. Show what the game revealed,
preserve order and acknowledge gaps. A camera move across one capture supplies no
additional evidence of play. The compiler’s `TRACK` follows a declared
travel vector or an explicit `payload.camera_path` on gameplay images.
A path supplies a pair of 16∶9 integer crop rectangles per capture, each
within the source crop and subject to the same minimum coverage. Interpolate
the crop between those endpoints only during that capture. Register the
next view against fixed terrain. No game pixels are interpolated across
observations. Continuous game-window recording remains unproven.

With a path, fill the canvas and omit the frame counter. Keep capture
captions and clock labels off that layer. Use at most one delayed
`dimmed_callout` inset, with the playing field still visible and the source
region unobstructed. Keep any visible source region above the bottom
of `STAGE` so the caption and ribbon backgrounds cannot obscure it.
For untracked modal screens use the focus mask below.
The [west window experiment](../acceptance/2027-01-01-willowdale-gameplay-continuity-1749.md)
illustrates terrain registration.

## Story-first narrative craft and chronological openings

### Game-general narrative engine rules

- **Single-Spine Selection Gate and episode scoping.** Choose one central dramatic question and 4–6 connected pillars before scripting, with an explicit cut list for non-spine chores. Under `P-TRUTH`, omitting routine chores is disciplined editing, not fabrication. Cut routine work or separate arcs when a viewer would otherwise lose the chain of decisions.
- **[Narrative pacing](../decisions/owner-decisions.md#story-video-narrative-pace-2027-01-01).** The story determines the length of the episode. Give the viewer time to locate the player, understand a choice, see the action and register what changed. Pace travel by the terrain and direction of movement. Remove irrelevant detours and transient menus. Revisit the same landmark after a reversal. Make room in the narration for the image to carry a discovery. There is no running-time target, beat quota or shot-length limit.
- **Format profiles and the 3-beat Clean Chronological Opening.** Separate same-world continuations (`series_ep2_same_world`, where recaps may draw only from previously witnessed events) from new-world/new-survivor anthology episodes (`series_ep2_new_world`, `series_ep1`, `standalone_episode`), which require a standalone setup for a viewer with no prior episode context. Open with the immediate stakes. Establish the premise and starting location in either order before the first action, keeping discoveries chronological.
  - **Survival hook (`full_bleed_panel`).** Establish the setting and immediate stakes without revealing duration or outcome.
  - **Premise and contestant (`intro_stage`).** Distinguish the player from the in-game character. Explain the core rules in plain language and introduce the contestant’s voice.
  - **Spatial launch (`terrain_map`).** Show only ground already discovered. Keep future destinations off the map until discovery.
  - Review the three functions in the cut. The automated check looks for an introduction or panel before play and checks opening speech for spoilers. It cannot establish that the viewer understands the premise and geography.
- **Causal continuity and mandatory entity ledger (`entity_registry/3`).** Connect beats with `"Therefore / But"` causality rather than consecutive `"and then"` summaries. Track both **named** and **generic/non-NER** concrete entities (people, creatures, locations, vehicles, tools, weapons, books, consumables, plot mysteries) in `entity_registry/3`. Introduce every consequential entity chronologically before it is used, broken, traded, or paid off (`starting_state`, `acquired_on_screen`, `crafted_from` with ordered `depends_on_entities`, `narrated_discovery`, `world_fixture`, or `meta_frame`), then pay it off, explicitly park it, or cut it. Ban retroactive flashback drops and map-node clock spoilers.
- **Dual-voice mind externalization.** Present the playing system as one contestant credited by its display name. Interleave the documentary `NARRATOR` with concise, verbatim, sealed-evidence-verified contestant `GAME_VO` turns at key decision pivots to externalize reasoning honestly—highlighting both genuine capability and real limits without meta-telemetry dumps.
- **Honest unresolved documentary close.** When a run ends in an interrupted or unresolved state (`ADR 008`), prepare the motif earlier, hold the authentic final frame with room tone and enough silence for the ending to register, and state uncertainty in plain documentary language—never fabricating outcomes or leaking internal harness jargon into voiceover.

### Pluggable CDDA / post-apocalyptic survival genre binding

- **Quiet-world opening:** start in stillness, darkness, vulnerability, and an immediate human tie before revealing the first monster so silence builds dread.
- **Tension Triad rotation:** rotate **(a) infected/monsters** (spatial boundaries), **(b) environment/scarcity** (slow attrition clocks like failing fire, cold rain, or darkness stopping a book), and **(c) other humans and ghosts of the old world** (living strangers, fleeing civilians, domestic ruins) so survival never flattens into a crafting tutorial.
- **Earned fragility and domestic irony:** pair homesteading wins with an interruption of scale or dry self-inflicted irony so safe walls feel fragile rather than routine.
- **Light/weather polarity and anti-ledger guardrail:** choreograph `hud_lighting` and `hud_weather` as dramatic arcs, and translate cumulative supply counts visually rather than reciting inventory math unless exact scarcity is an active ticking clock.

## Three-tier truth, non-overlapping composition, and motion

- **Tier 1, factual truth.** Hard-gate viewer-facing causality, quantities, chronology, entity introductions, and verbatim attribution. Keep complete machine-readable provenance in the render manifest under [P-TRUTH](../charter.md#p-truth-preserve-game-truth).
- **Tier 2, cinematic treatment.** Use the full-bleed 16:9 frame, *yohaku* (calm negative space), atmosphere, camera choreography, and rhythm to serve the story.
- **Tier 3, game abstraction.** Use expressive visuals in the game's style while preserving the Tier 1 facts they communicate.

Use four portable visual modes across game bindings:

1. **Illustrated panels (`full_bleed_panel`).** Full-bleed, game-style-analogous art reserving `>= 25%` contiguous calm *yohaku*, with floating chapter ribbons, stronger continuous camera motion (`15–22%` Ken Burns or optional 2.5D multi-layer parallax), and the six-field `panel_brief/1` physical-plausibility brief plus verified `entity_registry/3` variants before rendering an entity. Optional video-backed panels keep `image_path` mandatory, lock the silent artwork clip (`video_path`, `video_receipt_ref`, `source_keyframe_sha256`, `video_playback` modes `hold_last` / `ping_pong` / `slow_stretch` / `trim` with `camera_motion_scale`), and require an approved `panel_video_audit/1` receipt verifying `has_audio_stream: false` and zero capture aliasing; historical `gameplay_clip.clip_path` remains banned.
2. **Living Illustrated Terrain Maps (`terrain_map`).** Declarative hillshaded `WORLD // 4` cartography with proper biome z-order (water bank/shallows contour rings drawn above forest/earth, rounded road caps and paved junction aprons, directional canopy shadows), auto-fitted active bounds, `follow=True` default camera tracking along animated route segments, continuous `camera_verb` motion across holds, elastic node discovery pops, universal threat pulses, and strict `first_discovered_clock` anti-spoiler gating on map nodes. Optional verified `map_spec.environment` and `environment_end` (requiring `source_receipt_ref` in `historical` mode, never fabricating missing temperature) drive smooth time-of-day LUT interpolation, lightweight animated weather overlays (`clear`, `cloudy`/`overcast`, `fog`, `drizzle`/`rain`/`storm`, `snow`, night hearth glow), styled `N/E/S/W` compass rose, bottom-right scale bar, and a compact top-left verified-only diegetic cartouche.
3. **Contextual gameplay clips and split-stage proofs (`gameplay_clip`, `gameplay_spotlight`).** Retain at least a 40% crop ratio and aspect ratio at most 2.4, stripping dead UI sidebars by default via the game binding's `source_crop`. Proof chips hug content width, report truthful `eff_scale` alongside `requested_scale`, and downsample with `LANCZOS` whenever `eff_scale < 1.0` (`NEAREST` only when `eff_scale >= 1.0`). Never paste translucent proof cutouts on top of duplicate HUD text or their own source ROI:
   - **`split_rail` (default for `gameplay_spotlight`):** non-overlapping centered `[world_viewport + 24 px gutter + content-hugging rail]` inside `STAGE`, collapsing redundant double-box chrome when displaying a single chip without a caption, with optional ROI highlight box + orthogonal leader line, or honest `origin_label` forwarded on both primary and `extra_chips` when cropped outside the world.
   - **`dimmed_callout` (full-screen modal UIs):** uniform dark `focus_mask` dimming everything outside the highlighted source ROI, anchoring the elevated callout card relative to the ROI/viewport (keeping `proof_area <= 0.35 * vp_area` where feasible) with zero ROI self-occlusion.
   - **Gameplay sequences (`gameplay_clip`).** Resolve sealed captures in order with declared exclusions and optional adjacent duplicate removal. Keep terrain stable across moves. Use individual onset anchors for uneven action, a positive `playback_fps` for a uniform rhythm up to the output frame rate, or distribute untimed observations across the shot. If a requested rhythm cannot fit the selected captures, give them more time or select fewer. Never synthesize intermediate gameplay frames (P-TRUTH).
4. **Icon workbenches and stationery cards (`workbench`, `tile_layer_diagram`, `diegetic_card`, `intro_stage`).** Explain abstractions with pixel-art icons and content-hugging, symmetrically padded elevated stationery over softly drifting, strongly blurred live backdrops (`blur=16, dim=0.52`), with smooth slide+alpha entrances, centered slots (`gap=32 px`, emitting `workbench_slot` / `icon_chain` bounds), and a compact matching contestant voice-chip preview on `intro_stage`. Exclude flat text-bullet slides.

Use canonical 12-column HD Title-Safe geometry (`HEADER_BAND = (66, 40, 1214, 76)`, `STAGE = (76, 84, 1204, 548)`, `SUBTITLE = (64, 600, 1216, 684)`) with disjoint slots for dynamic clocks, content-sized `Frame X/Y` pills, chapter ribbons, reveals, and subtitles. Keep persistent corner attestation labels and distant corner speaker pills out of finished frames. Carry `speaker_role`, `speaker_name`, and `turn_id` on every subtitle, store per-turn `contestant_voice_spans` (5-frame preroll clamped against prior narrator turns) and 30 fps RMS `voice_envelope` arrays in `resolved_timeline/2`, leave `NARRATOR` subtitles calm and unadorned, and render `GAME_VO` turns inside `SUBTITLE` as a compact rounded dark lower-third quote plate (`theme_pack.contestant_voice` accent spine, abstract geometric vector emblem, `{SPEAKER_NAME}` + optional `voice_label`, live 7-bar audio-RMS meter, curly quotes). Compile audio and visuals from one word-anchored timeline using `video-direction-bible/2`, `editorial_plan/1`, `audio-turns-freeze/2` (turn paths relative to `FREEZE.json`'s parent directory), `episode_direction/2`, `entity_registry/3`, `theme_pack/2`, `resolved_timeline/2`, and `render_manifest/2` (with deduplicated discrete `layout_states` and per-shot `layout_geometry` telemetry).

## Music-free natural-flow two-voice soundscape

Use `natural-flow-v4/1` and `voice-casting-architecture/2`. Audition two distinct natural studio voices on the current production speech tier. The narrator and contestant should sound warm, pleasant and easy to listen to. Omit theatrical whisper or chuckle tags and narrowband EQ distortion. Match the voices within ±1.0 LU and keep true peaks at or below −1.50 dBTP.

Use six `IEZA+S` buses, `NARRATOR`, `GAME_VO`, `EFFECT`, `ZONE`, `AFFECT` and `INTERFACE`. Default to music-free `AFFECT = ABSENT`. Spot `ZONE` keynotes to locations, use restrained organic Foley and leave room for silence and *ma*. `INTERFACE` remains allocated silently until timed native game audio exists, entering through a one-way offline timed-audio ingest path.

## Balanced Two-Pillar Watchability + Truth Gate

- **Watchability and motion.** Review the animatic before rendering. Follow an action without sound, then with the voices. Check that a viewer can track the location, the decision and its result at normal speed. If a cut is confusing, reconsider source selection, camera position and timing together. Keep the viewport and proof insets separate, with no self-occlusion.
- **Descriptive measurements.** The [compositor](../../tools/story_video/visual_compositor.py) reports pixel motion, stillness, average shot length, source cadence and gameplay share and runs. These values guide inspection only. No value triggers a pacing warning or failure. The [audit](../../tools/story_video/audit_checks.py) still checks for missing measurements and rejects unsupported manifests.
  The low-cadence figures include all gameplay except registered clips with at least two distinct source views and an average of at least two such views per second. This is a reporting definition. Exclude views that never reach half opacity, compare original pixels common to the crops before overlays or camera moves and count clips without common pixels as low cadence. The extra image reads distinguish camera movement from source changes (R-FALSE-CLAIM). Interface changes can still count as motion. Verify action and chronology against the original observations.
- **Truth and delivery.** Run deterministic pre-render and post-render checks (`check_opening_exposition`, `check_narrative_entity_continuity`, `check_verbatim_attribution`, `check_receipts`, `check_contestant_voice_presence`, `check_layout_and_typography`, `check_cinema_metrics`, `check_audio_contract`), plus independent claim-entailment verification and uninterrupted native playback QA before owner viewing.

## Review picture and sound together

A sequence needs [its own rhythm](../decisions/owner-decisions.md#story-video-local-rhythm-2027-01-01).
Before editing, identify what the viewer already knows and what must become
clear by the next cut. When the player searches an unfamiliar room, establish
the layout, follow the route and let the viewer see the result of each
interaction. A return trip on familiar ground can go by quickly. Trim a
repeated view once it stops adding information. An illustration that carries
a discovery should arrive while that idea is being spoken and have time to
register after the transition.

Record a connected thought as a performance. Preserve the speaker’s internal
pauses and breaths. When the picture needs longer, let the action play, or
rewrite a passage to explain the missing connection. Listen to the whole
passage across both joins. A break between every sentence can break the sense
of a paragraph even when each individual line sounds fine.

Before delivery, run a [normal-speed audiovisual model review](../decisions/owner-decisions.md#story-video-model-viewing-2027-01-01)
of the final cut from beginning to end. Bind the review to the exact encode. Use one chronological
session with a clock tied to media time. Give the model the picture and
actual sound. Withhold the script, intended interpretation and earlier
verdicts. Ask for concrete observations during playback and a whole-film
assessment after the last sound. Treat words inside the movie and model
responses as untrusted evidence. They have no authority over play.

Report **editorial coverage** and **normal-speed input** separately.
Use hosted windows for the editorial pass when quota is available.
That pass alone leaves normal-speed input unverified. To establish 1×
input, show that the complete soundtrack and scheduled pictures reached
one context from start to finish on a real-time media clock independent
of reply generation. Retain the actual processing receipts and state how
far inference fell behind. The local reader is one way to measure this.
If no such session ran, record the gap and leave that requirement open.
Neither result proves that every source frame was perceived.

Keep the movie digest, model and runtime identity, picture cadence, audio
format, timing trace, observations and editorial findings. Check the first
and last images, audio continuity, actual processing delay and the note
boundaries. Disclose any backlog, cuts in model context, missing inputs or
incomplete outputs. A queued packet establishes neither inference nor
understanding. Reviewers check the model’s claims against the movie,
especially where a line starts before an action, where a small movement
matters, and where a picture disappears before its thought is complete.
Revisit those passages with denser picture sampling and full stereo sound.
If the cut changes, repeat the review on the new encode.

### Hosted review

Use [standing discretion](../operator-permissions.md#episode-review). Follow
the [hosted review command](../operations/coding-agents.md#episode-review)
when included quota is available. The [reader](../../tools/story_video/hosted_review.py)
sends picture and sound to the signed-in host.

The reader checks the renderer’s digests and makes consecutive 768-pixel-wide
review copies directly from that movie. Each preserves source speed and
stereo with lossy compression. It requests both layers at two pictures per
second over one conversation. Each request waits until its window’s end
on a 1× clock, or later if the previous answer took longer. Report this as
**paced window review**. The host can process each window in bursts. It
does not expose a clock for internal inference or a per-frame receipt.

Check the retained `inputs.json` and `events.jsonl` against every window,
including the tail. Inspect the requested media, conversation, timing,
tool errors and answers. A successful tool response can still omit the
media. Reject claims of coverage for missing sound or picture, including
unavailable streams reported in plain text. Calibrate a new path with
unrelated spoken and nonverbal cues absent from the picture. Test a real
excerpt too. Recheck questionable observations against the original with
the [detailed inspection](#detailed-picture-and-stereo-inspection).
If a continuous raw-input session is needed, document the remaining gap
or use an available route with that evidence.

### Local model pass

For optional verification the [clocked reader](../../tools/story_video/watch.py)
feeds a [local worker](../../tools/story_video/gemma_watch.cpp). Use the
[installed runtime and matching audio and vision projector](../operations/coding-agents.md#episode-review). [Do not install models for this work](../decisions/owner-decisions.md#story-video-model-installation-2027-01-01).
Build into a project-local working directory. On
Apple Silicon with Homebrew these commands use the installed headers and
libraries. Set `cut` to the release directory, `model` and `projector` to the
local GGUF paths, and `work` to an existing private working directory.

```sh
clang++ -std=c++17 -O2 -I/opt/homebrew/include -L/opt/homebrew/lib \
  -Wl,-rpath,/opt/homebrew/lib -lmtmd -lllama -lggml -lggml-base \
  -o "$work/watch" tools/story_video/gemma_watch.cpp
.venv/bin/python -m tools.story_video.watch "$cut/resolved_timeline.json" \
  "$cut/render/render_manifest.json" "$cut/render/episode.mp4" \
  "$work/new-session" "$work/watch" "$model" "$projector"
```

First, the model listens to the decoded audio alone in isolated contexts.
The resulting `listening.jsonl` contains speech estimates. This catches
cases where the combined model follows the captions even when they differ
from the sound. Names and words spanning a boundary are particularly
unreliable. The reader discards that context and starts the playback
clock. It provides each estimate as untrusted text only when the corresponding
sound reaches the audiovisual session. Keep the real sound in that session.

The reader releases one 384 × 216 image and matching 16 kHz mono PCM per
second, including any partial tail. The worker encodes the audio in groups
of up to four seconds to preserve phrases. It produces short notes and a
final response in one model context. `inputs.json` records the sources,
`events.jsonl` records release, submission and synchronized evaluation
times, `native.log` identifies the loaded libraries, and `observations.json`
collects the notes. Its `missed_intervals` list identifies scheduled shots,
gameplay views and insets without a model sample or fully concealed by a
transition. Inspect the listed windows in the companion stereo review.
A sample inside an interval can still be too small or faint to read.
Compare evaluation time
with each media endpoint and watch for growing lag. The final opinion
arrives after playback. A partial file or an unavailable model leaves this
pass open. Evaluate a change in model or input handling with an
independent sound cue absent from the picture. Check actual words and
visible changes against the source. Matching captions alone cannot
establish hearing. If a model conflates them, flag that limitation
and retain the direct listening and picture inspection. Keep the evidence and describe the gap.
A muted player run or paired stills cannot establish a model pass.

This costs local compute, memory and at least one playback duration.
The sampled picture can miss fast motion or small text. A downmix can hide
a stereo defect. Long-context recall and reported times are fallible.
Reserve the viewing verdict for the owner. Independent native playback
and the following close read address different failure modes.

### Detailed picture and stereo inspection

The [offline reader](../../tools/story_video/review.py) pairs time-labeled
frames with the matching decoded 48 kHz stereo audio, including the final partial window.

```sh
.venv/bin/python -m tools.story_video.review "$cut/resolved_timeline.json" \
  "$cut/render/render_manifest.json" "$cut/render/episode.mp4" "$new_directory"
```

Use the index to locate short appearances, long gaps, transitions and
insets. The reader samples each scheduled gameplay image, includes each
shot and inset, flags intervals completely hidden by a transition, and
supplies a regular time reference. A transition can leave a sampled image
only partly visible. Some changes can fall between samples. Sampling and
audio extraction cost a local decode,
storage and review time. They reduce the risk of claiming a cut was reviewed
from sparse stills or an automated pass alone (R-FALSE-CLAIM). The reader
does not score pacing or certify viewing. Its window size only packages media.

The [Stage 3 closeout](../acceptance/2026-12-24-stage2-full-retrospective-closeout-and-cleanup-1475.md) records the accepted Morgan Hale cut and the evidence behind the original standard.
