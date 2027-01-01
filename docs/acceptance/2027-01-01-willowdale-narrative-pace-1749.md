---
owner: lead
status: historical
kind: study
date: '2027-01-01'
scope: 'Gameplay timing and narration in the revised Willowdale Day One episode (#1749, #143)'
---

# Willowdale Day One — time to follow the action

## At a glance

**The recut runs 6 min 8.3 s.** Almost all the added time goes to gameplay.
The [previous cut](2027-01-01-willowdale-day-one-play-1749.md) gave the
viewer nine frames to see Gustavo entering through the window and six to
see him crossing back. The new edit gives those views 74 and 79 frames.
The bloody room, the threat outside and the way back out now have separate
pauses. The [owner’s direction](../decisions/owner-decisions.md#story-video-narrative-pace-2027-01-01)
leaves length to the story. [#1749](https://github.com/CVX-Hull/enactive/issues/1749)
stays open for a viewing verdict.

## Where to look

| Episode time | Change | Source of the comparison |
| --- | --- | --- |
| 1:07–1:43 | Enter at the west wall, read the room, see the threat and cross the same window again. Trim the run through empty fields. | s01 12473 and 12608. The view inside at 12507 lasts 4.97 s. The hostile readout at 12546 establishes detection, without showing the exact sight line. |
| 2:22–3:17 | Separate the first two portions from the later jug. Follow the chair, fuel, relight, resumed work and inventory. | s01 30144 and 30256 establish the order. The seven views from the chair decision through the hearth remain in order. Ignition at 31377 lasts 2.30 s, up from 1.30 s. The swing and pour remain unseen. |
| 3:22–4:05 | Show the axe, car and fuel level separately. Keep the moving state under Terra’s instruction. Show zero speed before cutting away to the walk home. | s02 4935, 5856, 5972 and 6034. The last of these lasts 2.57 s, up from 0.17 s. The speed is a game readout. |
| 4:41–5:11 | Allow daylight on the water before the jump to night. The narration accounts for roughly five hours in the game. | s02 27427, the cast, lasts 3.23 s, up from 0.47 s. 27757 records completion and 27893 the fresh perch. |
| 5:21–6:08 | Show the meal and morning separately. Give the weapon and the dawn exterior time before returning to Kayleen’s request. | s02 29671, 30883, 33850 and 36902. The dawn walk uses 14 observations instead of 16. |

## How the comparison was made

| Both timelines at 30 frames per second | Earlier | Recut |
| --- | ---: | ---: |
| Total runtime | 278.70 s | 368.30 s |
| Time in clips and spotlights | 171.93 s | 259.23 s |
| Scheduled gameplay image uses | 391 | 212 |
| Median interval before the next view or cut | 0.30 s | 0.63 s |
| Intervals shorter than a third of a second | 210 | 0 |

The private reader counts each scheduled base image once per use, including
single-image spotlights. Intervals include transitions. It excludes inset
images and camera moves. A third of a second describes the earlier edit’s
cluster of brief views. It sets no requirement for future episodes.
The figures measure the edit. They cannot measure comprehension, restore
missing action or determine elapsed wall time in the original campaign.

The edit retains all 24 original performances, including eight Terra
recordings. Splitting narrator turns at low-energy gaps produced 67 speech
segments. Rejoining each recording before mixing reproduces the original
PCM byte for byte. The complete spoken text matches. Pauses, gain, fades
and cue placements changed. No time stretching, new speech, video
generation, gameplay, music or provider spend was involved.

Independent readers checked the original frames and the timing. Two
insert captions warranted a wider source check. The hook pickup alone
does not identify the ingredient. The recipe in s02 24262 shows six nails
available and the craft completes at 24318. The meal log says hot cooked
fish. The earlier pickup view at 29222 separately lists a fillet and a
scrap. These are selected observations with gaps, not continuous capture.

## Verification and replay

The offline build used the [compiler at 585e275f](https://github.com/CVX-Hull/enactive/tree/585e275fbeb3046e8781770a6d2b3ad266adbcae/tools/story_video)
and the sealed earlier MP4 beginning `fe7dada8`. It retained the first
plan failures, a short inset that disappeared too soon, an incorrect
dependency on the later jug, early map labeling and intermediate mixes.
A first listening pass caught a consonant separated from “Five hours pass.”
Moving 16 audio boundaries preserved all shot, gameplay and inset onsets.
A dissolve into the weapon view addresses a brightness jump in the prior
export. The final picture contains 19 gameplay clips, 21 spotlights, six
illustrations, five maps, three workbenches and an introduction.

The [registered evidence](../../data/evidence/m20-willowdale-narrative-pace-1749.sha256)
identifies a private local pack. Use `release/render/episode.mp4` under
the folder below. The other full renders are earlier passes. Keep the
referenced s01, s02, v2 and prior gameplay-led packs for the checks and
offline reconstruction described in its README. The public repository
alone cannot play the video.

```sh
episode=.runtime/evidence/m20-willowdale-narrative-pace-1749/episode
.venv/bin/python -B "$episode/compare.py"
.venv/bin/python -B "$episode/report.py"
.venv/bin/python -B "$episode/excerpts.py"
.venv/bin/python -m tools.evidence verify --full
```

| Under `release/` | Frame interval, end excluded | Duration |
| --- | --- | ---: |
| `window.mp4` | 2000 to 3084 | 36.13 s |
| `hearth.mp4` | 4577 to 5909 | 44.40 s |
| `car.mp4` | 6071 to 7359 | 42.93 s |

The 1280 × 720 H.264 episode has 11,049 frames, a 48 kHz AAC track
and SHA-256 `dd467e7da71686188430dd9deac5ec3d6fc96c6353aa675eba64ed8ce13d06a8`.
Preflight and strict post-render passed. The encoded track measured
−16.13 LUFS integrated and −1.74 dBTP with zero clipped samples. The
speaker difference was 0.37 LU. The 18 remaining advisories concerned
settled brightness outside the scene targets. None flagged a jump.
The reader verified 226 image receipts, including 216 game references.

FFmpeg decoded the episode with `-xerror`. Each excerpt was compared with
the corresponding interval of the episode and its master sound. The
maximum frame mean absolute grayscale difference was below 0.92 on a
0–255 scale at 96 × 54. Mono waveform correlation exceeded 0.99996 in
each excerpt. The encoded sound was reviewed in sections and the
picture sampled across the action. No live game or native build was run.

Muted AVPlayer playback at normal speed on macOS reached 368.3 s with
1,469 sampled buffers, zero reported stalls and no player error. This
checks continuous playback separately from editorial judgment.
