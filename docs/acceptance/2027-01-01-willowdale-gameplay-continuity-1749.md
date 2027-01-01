---
owner: lead
status: historical
kind: review
date: '2027-01-01'
scope: 'Willowdale Episode Two feedback, changes, scene comparisons and the 21-second west window gameplay trial (#1749)'
---

# Willowdale Episode Two — following the action

## At a glance

In the west window edit, Gustavo crosses the grass, enters a bloodstained
room, sees a threat and retreats through the same opening. A viewer can
follow the route back out. That is the useful test of continuity. A moving
camera on its own can pass a pixel-change test while the story still jumps.

The owner [selected gameplay as the primary picture](../decisions/owner-decisions.md#willowdale-gameplay-led-edit-2027-01-01).
The 21-second experiment uses real observations at edited speed. It establishes
neither continuous recording nor acceptance of a complete episode. The
[episode issue](https://github.com/CVX-Hull/enactive/issues/1749) owns the next
comparison and the [outcome](https://github.com/CVX-Hull/enactive/issues/143)
owns the viewing decision.

## What prompted each change

This review draws on the owner log, the earlier project handoff and its craft
audits, merged changes, local studies and the owner’s follow-up. The diagnoses
and comparisons are editorial judgments. Only the owner can accept a cut.

| Feedback or question | Change and evidence | What the next edit should retain |
| --- | --- | --- |
| The first storyboard was hard to follow. The opening needed context, intuitive geography, natural voices and a reason to care about survival. | [Storyboard rejection](2026-12-20-video-storyboard-stage-b-rejection-and-story-first-redesign-1471.md) through [Episode One v13 acceptance](2026-12-24-stage2-full-retrospective-closeout-and-cleanup-1475.md). [PR #1754](https://github.com/CVX-Hull/enactive/pull/1754) brought the compiler into Git under the amended parity decision. | Establish the survivor, the contestant and the rules without spoiling the outcome. Episode One’s acceptance belongs to that episode. |
| Willowdale needed exposition, introductions before payoff, readable evidence, movement and a survival story. | [First cut](2026-12-31-willowdale-episode-two-stage2-render-1749.md), [PR #1756](https://github.com/CVX-Hull/enactive/pull/1756). Six sessions in 20 shots and 308.93 seconds, one narrator, long holds and overlays obscuring evidence. | Start with one day. Make water the reason for entering a dangerous house. Give each detour a consequence. |
| The owner chose the serialized Day One version. | [PR #1757](https://github.com/CVX-Hull/enactive/pull/1757) added chronological setup, entity and voice checks, separated evidence and motion controls. [PR #1758](https://github.com/CVX-Hull/enactive/pull/1758) sealed [v2](2026-12-31-willowdale-episode-two-v2-day-one-render-1749.md), 270.33 seconds, 39 shots, 11 panels and eight verified Terra turns. The audit corrected the location of the zombie, the wood, the pit and the order of the shelter actions. | Keep sessions s01–s02 and the distinct voices. Save s03–s06 for the later story. Preserve factual corrections when recutting. |
| v2 still felt static. The speaker label was easy to miss, boxes dominated the frame and maps needed life. | [PR #1759](https://github.com/CVX-Hull/enactive/pull/1759) separated media probing, moved attribution beside speech, tightened layouts and added environment-aware maps and optional silent artwork clips. A separate four-shot browser rendering trial tested presentation and throughput. | Keep attribution close to the words and use the map when the route matters. The renderer changes did not produce an accepted third cut. |
| The pieces still looked stitched together. Could direction, narration or a different model fix it? | The handoff identified changing rooms, clothes and furniture. The [hearth study](2027-01-01-willowdale-hearth-scene-direction-1749.md) compared staged shots, recuts, sustained action and two narration treatments. One edit omitted the transfer from broken chair to fire. Another changed the actor’s pose. | Keep the same object in view through the consequential action. Let Terra explain a choice and the narrator explain stakes. Give visible action room to play. |
| What could run locally, why was H3 missed, and how did HappyWan compare? | [Hosted and local-capable comparison](2027-01-01-willowdale-video-model-comparison-1749.md) checked 68 submissions, including follow-ups after the first shortlist. All 64 retained generated sources came from hosted runs. Three queued jobs and a rejected submission remain visible. | Separate deployment feasibility from measured results. There is no local generation benchmark here. An agent’s preferred take does not select a production model. |
| Could actual play carry the episode? | The west window pair below replaces generated action with the player’s visible game screens. | Stay with the route, reveal the danger where the game shows it and let the escape answer the question. |

## The west window pair

From the private seal below, open `cinema-backbone-1749/gameplay/willowdale-cut.mp4`
and `willowdale-ui.mp4` in that directory. The second export retains the full
interface. Both have the same source selection, timing, sound and optional
English subtitles. Compare the approach, the threat at about eight seconds
and the retreat at twelve. The threat is outside. The enlarged monster
readout comes from capture 12546.

- **Source.** Session `m16-terra-shelter-445-4ce0e9de-s01` retained 821
  observations over 82.77 minutes between receipts. The edit uses 73
  distinct screens in order from 11573 to 15486, spanning 625.70 seconds
  of wall time. Menus, waits and intervening observations were omitted.
- **Picture.** Both exports decode to 504 frames at 24 fps over 21 seconds.
  The 1440×810 version tracks the background using 32-pixel tile matches
  and a smoothed crop. The 960×640 version shows the same steps without
  tracking. Each output frame uses one game screen. Camera motion adds
  no game events. Tile steps and some jumps remain.
- **Sound.** The narrator’s v2 turn `t06` drops the parent clause to keep
  the action on the threat. Terra’s `t07` is the recorded decision from
  `intent:s01:request-337`. Wind and steps are editorial effects.
  There was no native game soundtrack.
- **Limits.** The cut was assembled outside the tracked compiler.
  `cut.json` maps rendered frames to local source metadata and crop offsets.
  Source IDs and hashes can be checked against the sealed session even
  if absolute working paths change. The trial never passed through the
  compiler’s episode checks. The game bridge replaces its latest buffer
  on presentation. It cannot recover frames already lost.

**Playback verification.** Both soundtracks and pictures decoded. The two
extracted subtitle tracks matched the supplied captions. Across all 504
frames per edit, sampled brightness in the tracked picture’s central band
and throughout the full-interface picture matched the mapped source to
within 1.43 mean absolute levels per frame on a 0–255 scale. This spot
check of spatial correspondence allows for encoding loss and excludes
the tracked edit’s labels. It cannot verify the truth of the narration.

## Why the current production check blocks a gameplay majority

Day One v2 enabled strict cinema checks. Its sealed render manifest reports
37.98% gameplay and at most two consecutive gameplay shots. At `beab6aab`
I called `check_cinema_metrics` in strict mode using in-memory copies of
those metrics. The original passed. Changing just the share and run length
to 45% and three also passed. At 46% and three the share failed. At 45%
and four the run length failed. These are boundary probes, not new renders.

The checks count both gameplay clips and spotlights regardless of camera
motion. The current `TRACK` moves along a supplied vector. It does not register
terrain across captures. The west window trial thus leaves two questions
open for production, how to judge sustained play and how to follow it
through the tracked compiler.

## What the scene cannot settle

Travel offers many visible steps. Crafting often offers a menu, a pause
and a changed inventory. The harder example is the interrupted water
batch. Follow the stopped fire, the decision, the splintered wood, the
relight and the filled jug. The [capture list](2027-01-01-willowdale-hearth-scene-direction-1749.md#what-the-game-actually-establishes)
distinguishes visible consequences from an inferred swing or handoff.
When action is missing, a legible log or an explicit time cut can carry
the explanation. Recording a future run would require separate examination
of missed frames, storage, input latency and spectator parity.

## Evidence and limits of the handoff

The private study `m20-willowdale-continuity-1749` is under
`.runtime/evidence/`. Its [manifest](../../data/evidence/m20-willowdale-continuity-1749.sha256)
covers the renderer comparison, earlier and matched generations, controls,
receipts, failed or unresolved requests, the offline comparison players and
the gameplay pair. The original episode seals remain separate. The
[model review](2027-01-01-willowdale-video-model-comparison-1749.md#evidence-and-limits)
owns the cost calculation. Historical script ceilings alone cannot establish
owner authorization or settlement for the earlier long and staged hearth tests.
No new provider request was made for this retrospective.

The earlier handoff identifies contributors in the linked pull requests.
The recovered first review attempt for #1757 at `4c7f99dd` ended in a
refusal with no review text. Its attempt is recorded separately from the
merged change. The available drafts do not establish a complete historical
delegate census or a substitute approval. This review does not certify
past review coverage.
