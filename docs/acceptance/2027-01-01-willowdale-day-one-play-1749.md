---
owner: lead
status: historical
kind: study
date: '2027-01-01'
scope: 'Willowdale Day One gameplay edit, voice pickups and full production checks (#1749, #143)'
---

# Willowdale Day One — Out of the Dark through play

## At a glance

**The complete 4 min 39 s episode is ready for owner viewing.** The hearth
runs from 1:58.83 to 2:35.50. The camera follows Gustavo down to the table
and back to the fireplace. The chair disappears between observations.
Terra names the plan, and the narrator leaves room to see what changed.
The last game screen in the sequence gives the amount of clean water.

The [owner chose the full edit](../decisions/owner-decisions-archive.md#willowdale-full-day-one-2027-01-01)
after the [matched scenes](2027-01-01-willowdale-scene-pairs-1749.md).
[#1749](https://github.com/CVX-Hull/enactive/issues/1749) stays open for
the owner’s judgment of continuity and storytelling. No live recording,
new gameplay, video generation, new illustration or music was used.

## What to watch

| Episode time | What changed | What the observations establish |
| --- | --- | --- |
| 1:02–1:21 | The map leads into the west window. The shot holds the wall and window before retreating across the field. | s01 12507 and 12546 show the bloodied room and the threat. The precise sight line remains unknown. |
| 1:59–2:36 | Two portions come first. The next 15 stall. Three enlarged readings punctuate the repair, followed by an illustrated pause. | s01 30144 shows two hot portions. 30824 reports the lost fire. 31377 shows ignition. 31492 offers to resume at 94%. 31765 shows the 15 portions in the jug. The percentage at extinction is unknown. |
| 3:05–3:54 | The hook comes before the curtains. At the lake, Terra calls for an interruption and the narrator explains why it comes too late. | s02 24563 lists the hook before the curtain. 27427 and 27757 bracket about five hours of fishing. The latter reports completion. 27893 records drinking and picking up a fresh perch. |
| 4:16–4:39 | The weapon decision, a look outside and a quiet return to Kayleen’s request close the day. | s02 33850 records the axe drop and weapon change. 36902 shows the stick and the 5:01 AM clock. The final image interprets the dawn. |

The hearth excerpt contains frames [3565, 4665) at 30 fps, including the
illustrated release. It lasts 36.67 s. The earlier 27.3 s comparison used
the previous mix and different cut boundaries. There is no observed
continuous swing, pour or reconstruction of a missing input. Insets may
show a nearby observation over the held room. For example, the resume
menu comes from 31492 over 31418 and the inventory from 31765 over 31766.
The edit preserves full-size UI text selectively. Several fast sections
still reveal menu edges. Tiny lettering may require a larger display.

## Production and review

Source was the retained s01–s02 campaign and Day One artwork and speech.
Production used the [Story-First compiler](../design/story-first-video-direction.md#gameplay-and-continuity)
at `42e758a6` on Apple silicon, macOS 27.2.1, Python 3.14.10 and FFmpeg 9.1.
The preflight and post-render checks were repeated at `eaaa4686` after a
review found that caption backgrounds could extend beyond the text bounds.
The final layout audit reserves that lower area for captions and ribbons.
The timing tests also exposed short stills and captures concealed under a
transition. Both now count against the limits unless enough distinct views
remain visible.

- The 1280 × 720 H.264 master contains 8,361 frames, 46 shots, 17 gameplay
  clips and 14 gameplay spotlights. Gameplay covers 61.69% of runtime with
  six shots in the longest run. The portion subject to the sparse footage
  limits covers 28.07% with a longest run of three. The minimum distinct
  file rate across clips was 2.1/s. Moving frames measured 86.67% and the
  longest static hold was 3.47 s. Crops and menus can contribute to motion.
- The [speech delegation](../decisions/owner-decisions.md#project-speech-quota-2027-01-01)
  covered 12 initial narrator requests and six pickups within checked
  available capacity. Authored text totaled 2,617 plus 1,251 characters.
  These are text lengths. No invoice or provider debit was measured.
  The master retains all eight Terra recordings and three narrator recordings
  from v2. The remaining 13 narrator recordings are new.
- The 48 kHz AAC track measured −16.19 LUFS integrated and −1.77 dBTP
  with no clipped samples. The maximum reported speaker difference was
  0.82 LU. Preflight and post-render passed. All 16 advisories concern
  settled brightness outside scene targets. None flagged an abrupt jump.
  The darker interface and night scenes retain their original contrast.
- Retained unsuccessful drafts include early entity introductions, unreadable
  onset timing, an inventory hold that lasted too long and a mix that met
  the handoff target while individual lines failed loudness limits. Gain
  changes corrected those lines. The video stream hashes before and after
  that repair match. The folder named `final` is that failed mix. Use
  `master` for both viewing files.
- Independent readers checked opening, escape, water, travel, fishing
  and dawn claims. A separate reader sampled the corrected picture and
  excerpt before the last mix change. The lead checked the actual frames
  and listened to the delivered episode in successive sections. These were
  qualitative readings, with no audience study or mobile viewing verdict.

## Evidence and replay

The [tracked manifest](../../data/evidence/m20-willowdale-day-one-play-1749.sha256)
identifies a private local pack. Keep it and the referenced s01, s02,
v2 and paired-scene packs under the [evidence policy](../operations/evidence-cleanup.md).
The public repository alone cannot play or rebuild the episode.

Open `master/render/episode.mp4` or `master/hearth.mp4` under the directory
below. Run the readers from the project root to repeat the measurements.

```sh
episode=.runtime/evidence/m20-willowdale-day-one-play-1749/episode
.venv/bin/python -B "$episode/report.py"
.venv/bin/python -B "$episode/check_excerpt.py"
.venv/bin/python -m tools.evidence verify --full
```

The reader checks 405 image receipts and recording digests. The excerpt
comparison uses all 1,100 frames at 240 × 135 grayscale and 1,760,000
aligned mono samples. Mean absolute luma difference was 0.39 on an
eight-bit scale. Audio correlation was 0.99998 after separate AAC
encoding. Both complete files decoded with FFmpeg using `-xerror`.
The pack’s README explains offline reconstruction from the relative
plan and frozen recordings. No synthesis is needed. The original compiled
timeline refers to the production machine’s staging paths.

A muted AVPlayer run on macOS reached the end at normal speed without
a reported stall. The player sampled decoded buffers. Sound was reviewed
separately. This was offline media playback, with no game build or live run.
