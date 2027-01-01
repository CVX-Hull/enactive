---
owner: lead
status: historical
kind: study
date: '2027-01-01'
scope: 'Willowdale Day One house search, narration and matched audiovisual review (#1749, #143)'
---

# Willowdale Day One — following the water

## At a glance

**The new cut runs 5 min 34.8 s.** The house search through collecting
a jug of untreated water takes 44.63 s, up from 18.40 s in the [previous cut](2027-01-01-willowdale-narrative-pace-1749.md).
The supper illustration now lasts 9.90 s. The episode still uses selected
game observations. [#1749](https://github.com/CVX-Hull/enactive/issues/1749)
remains open for the owner to judge the whole episode.

## Why the problems survived review

The previous edit had removed the runtime limits. It still put 14 game
views into the 8.17 s before the first batch result, including a change
of room and several different tasks. Averages for the whole film concealed
that concentration. Splitting 24 recordings into 67 pieces introduced 43
extra boundaries. Pauses added for the picture competed with the speaker’s
own phrasing. The supper illustration appeared at 5:24.43, after the meal
line ended, and lasted 1.77 s including its transition. Sampled images,
separate listening and a muted playback check missed the combined effect.

The [owner’s direction](../decisions/owner-decisions.md#story-video-local-rhythm-2027-01-01)
led to two changes. Follow each action through its visible result, then
vary the speed according to what the viewer already knows. Record connected
thoughts and let pauses fall within those performances. The first choice
draws on [Magliano and Zacks on perceived event boundaries](https://bpb-us-e2.wpmucdn.com/sites.wustl.edu/dist/e/952/files/2017/09/maglianoandzacks2011-22vhbrv.pdf),
who found action discontinuities particularly salient. The second draws on
[research on speech planning and pauses](https://pmc.ncbi.nlm.nih.gov/articles/PMC4240964/).
The cuts and timings here are editorial judgments.

## What changed on screen

| Time | Picture and speech |
| --- | --- |
| 1:52–2:09 | Establish the adjacent kitchen and bathroom. Show the coffee pot pickup, then the toilet water prompt. |
| 2:09–2:27 | Carry the bottle back, break the table, add a plank and show the first two clean portions. The table change is small. Narration helps identify it. |
| 2:27–2:37 | Reveal the jug in the refrigerator. Return more quickly through the familiar bathroom. |
| 2:37–3:16 | The fire dies during the larger batch. Separate Terra’s instruction, the chair, the relit hearth, the 94 percent progress display and the filled jug. |
| 3:40–3:51 | Preserve the brake decision and stopped speed. Shorten the return on foot. The cut back to the house is still brisk. |
| 4:51.37–5:01.27 | Bring the supper illustration in during the meal description. Allow the dip to finish and leave about 2.5 s after the voice before morning. |

The [speech allowance](../operator-permissions.md#project-speech) covered
18 narrator recordings, 3,129 submitted characters. The account had 207,383
characters available at the initial check. The later counter movement does
not establish the final charge. Six previous narrator recordings and all
eight Terra recordings were reused. All 32 turns play as whole performances.
The footage stayed local. No live game, new recording system or generated
video was involved.

## What was reviewed

I inspected the final MP4 [in sequence with sound](../design/story-first-video-direction.md#review-picture-and-sound-together).
The first reader produced 21 adjacent windows with the complete soundtrack
in 16 kHz mono and 514 time-labeled images. The images cover 56 shots,
186 scheduled gameplay exposures and 23 insets. I followed the soundtrack
through the final 14.8 s window. I revisited the fire, jug, car exit and
supper at four samples per second. The file `review.md` records the
findings window by window. This sampled review cannot establish the
impression of uninterrupted moving picture and stereo sound at normal speed.

The first reader trial on the previous film hit an FFmpeg expression
limit. Independent review of the working reader found further risks
with long commands, transitions, optional image layers and mono sound.
The revised reader streams thumbnails and keeps 48 kHz stereo. It reproduced
all 21 sheets byte for byte. No scheduled exposure was entirely hidden
by a transition. All 16,070,400 stereo sample frames matched a separate
decode of the MP4. Native AVPlayer playback ran separately at normal speed
with sound muted. It reached the end without a stall.

## Reproduce the measurements

The [local evidence manifest](../../data/evidence/m20-willowdale-house-and-voice-1749.sha256)
identifies the private pack. Its README describes offline reconstruction
with the compiler at `af103594`. The draft and release mixes differed after
the picture changes. The release was frozen, measured and reviewed separately.

Readback uses the sealed pack and the original evidence store. To render
again, use the original Mac workspace and restore the inputs at the paths
in the README. Keep the theme’s Georgia, Georgia Bold, Arial and Menlo fonts
and the separately retained icon atlas at
`.runtime/evaluations/video-story-first-1475/stage2_v3_assets/craft_icons_4x4_pixel.jpg`.
I restored the inputs, ran the plan, preview and mix offline, and reproduced
the resolved timeline and master WAV byte for byte. I checked readback
again with the staging directory absent. The replay check stopped before
a second video encode.

```sh
episode=.runtime/evidence/m20-willowdale-house-and-voice-1749/episode
.venv/bin/python -B "$episode/report.py"
.venv/bin/python -B "$episode/excerpts.py"
.venv/bin/python -m tools.evidence verify --full
```

| File in `release/` | Frame interval, end excluded |
| --- | --- |
| `render/episode.mp4` | 0 to 10044 |
| `house.mp4` | 3250 to 5882 |
| `supper.mp4` | 8598 to 9038 |

The 1280 × 720, 30 fps H.264 master has SHA-256
`8e79fe06514d7ddf5b8b3f0d8d56d8fd128501d95177d8a0b521df0f91d93606`.
Preflight, strict postflight and FFmpeg decode passed. The 20 brightness
advisories concerned scene levels. None flagged a jump. The encoded AAC
measured −16.16 LUFS and −1.74 dBTP with zero clipped samples. The
speaker difference was 0.39 LU. Readback verified 202 receipts including
192 game references. Each excerpt matched the expected length with a maximum
frame mean absolute grayscale difference under 0.90 out of 255 at 96 × 54
and sound correlation above 0.99997 against its master WAV interval.
