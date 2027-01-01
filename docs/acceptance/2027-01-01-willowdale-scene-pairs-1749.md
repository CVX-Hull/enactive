---
owner: lead
status: historical
kind: study
date: '2027-01-01'
scope: 'Willowdale Day One west window and interrupted water matched edits (#1749, #143)'
---

# Willowdale Day One — two scenes told through play

## At a glance

**Keep the gameplay escape. Keep the hearth’s room geography, but give the
fuel and water results more time.** At the window, Gustavo’s way out is
visible before he needs it. At the table, the same chair is present and
then gone. Following the rest of the repair still takes a lot of reading.

These are editorial judgments on two short comparisons under the
[gameplay direction](../decisions/owner-decisions.md#willowdale-gameplay-led-edit-2027-01-01).
Only the owner can judge the full episode. [#1749](https://github.com/CVX-Hull/enactive/issues/1749)
tracks the edit under [#143](https://github.com/CVX-Hull/enactive/issues/143).

## Watch both versions

Open `.runtime/evidence/m20-willowdale-scene-pairs-1749/comparison/index.html`
locally. Watch each scene muted, then replay with sound. Switch to Gameplay
to read the insets at full size. The same folder holds `comparison.mp4`
([v2](2026-12-31-willowdale-episode-two-v2-day-one-render-1749.md) left,
gameplay right) and `gameplay.mp4` (new edits only). The second scene starts
at 23 seconds. The join skips intervening story.

| Scene | Day One frames, end excluded | Duration | Main screens | Longest single source under the camera |
| --- | --- | ---: | ---: | ---: |
| West window | 1623–2313, s08 through s11 | 23.00 s | 73 | 3.83 s |
| Interrupted water | 3485–4304, s17, s18, s19 and s21 | 27.30 s | 9 | 8.00 s |

The pairs share the original words, master mix and excerpt boundaries. The
baseline keeps its captions. The new edit regroups the words, marks Terra’s
turns and enlarges relevant game text. Muted viewing still includes text.
This compares two complete treatments and cannot isolate the effect of
changing the camera alone.

## What the pictures carry

Times below are relative to each scene. Numbers identify retained s01 screens.

**West window.** The map in v2 establishes the northeast route better.
Gameplay trades that overview for an uninterrupted sense of where Gustavo
is in relation to the house. At 5.8–6.2 seconds the empty west opening
(12469) leads into the bloodstained room (12473). At 10.6 the monster view
(12546) places a hostile tough zombie outside, 12 tiles northeast. It can
see Gustavo’s location. The illustration in v2 puts danger right at the
opening. In the game, the room returns (12576), Gustavo occupies the opening
(12608) and he is outside by 15.2 (12659). The view follows him away.

The earlier sighting (11618) reports a fleeing parent. The running path and
the specific line of sight through broken glass come from the narration.
The broken opening above the room and the west exit are different.
Terra’s route revision at 17.6 seconds (`intent:s01:request-337`) explains
the retreat after the crossing. The more direct voice and name cue make
the change of speaker easy to hear and see.

**Interrupted water.** The illustration in v2 shows a broken chair before
Terra chooses one. The new edit stays in the same room. A batch selection
(30488) accompanies the early fire (30719). The clock jumps from 09:15 to
10:31. At 4.8 seconds the fire is out and the log explains the interruption
(30824). Terra chooses fuel at 8.2 (`intent:s01:request-730`). The camera
moves to the upper-left dining chair. A smash prompt (30922) precedes the
empty spot, wood and sound log at 12.8 (31071). There is no intervening
captured swing. The cut also skips the walk to the table.

From 14.3 to 20.6 seconds, pickup (31114), wood on the fireplace (31335),
ignition (31377), resumed work (31492) and the pour prompt (31684) compete
with the subtitles. The jug inventory (31765) gets more time and confirms
15 portions of hot clean water. These are consequences. No continuous pour is visible
and the pickup alone cannot identify the origin of every piece of wood.
The final illustration in v2 conveys relief better than the long hold on
the lit room (31766).

The fixed narration gives 94% at about 2.8 seconds. The early fire screen
actually reports 6% outside the crop. The later 94% is visible in the game
log by 31167, after the chair decision. The edit shows it when work resumes
at 18.3. The voice anticipates the evidence. That timing is the clearest
reason to revise the script before using this scene in an episode.

## Evidence and limits

The comparison was fixed at `31b8c74e` before rendering. The local
`inputs.sha256` digest is
`efb443eaf727a6457d3abf923695a9509f269da72b7b44b9f70edd410e5938d3`.
The study folder contains the brief, inputs list, edit scripts, separate
paired clips, playback checks and earlier attempts. `window.json` and
`hearth.json` map every frame to its screen and crop. Each inset has its
own source rectangle and time span. An inset may recall an earlier sighting
or show a subsequent menu over the held room. It is not a single screen
recording.

The lead compared frames across both spans and listened to both soundtracks.
One independent reader per pair sampled both versions twice a second.
The window reader could not hear the audio. These are qualitative readings,
not an audience test. All 88 distinct source images matched the s01 manifest.
The joined pictures were checked against both cuts at reduced resolution.
The audio streams within each pair matched by hash.

The [earlier window test](2027-01-01-willowdale-gameplay-continuity-1749.md)
provided the terrain tracking and 73 main screens. This edit restores the
full v2 timing and voice. The hearth shows why camera travel cannot stand
in for changes in the game. Both edits ran outside the production compiler.
No game run, generation spend or change to the strict audit was involved.
