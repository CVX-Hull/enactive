---
owner: lead
status: historical
kind: study
date: '2027-01-01'
scope: 'Willowdale Day One action framing, narration and hosted review of three complete cuts (#1749, #143)'
---

# Keeping the chair and the fire in sight

## At a glance

The [requested recut](../decisions/owner-decisions-archive.md#willowdale-day-one-sightlines-2027-01-01)
runs **5 min 38.03 s**. Watch `episode/release/render/episode.mp4` in the private
[Willowdale sightlines pack](../../data/evidence/m20-willowdale-sightlines-1749.sha256).
The two earlier attempts are in `comparison/` and `firelight/`. All build
on the [house edit](2027-01-01-willowdale-house-and-voice-1749.md) and the
[camera comparisons](2027-01-01-willowdale-av-review-1749.md).
The story sets the running time. [#1749](https://github.com/CVX-Hull/enactive/issues/1749)
remains open for the owner’s viewing verdict.

## What moved and what stayed still

The final film uses 167 game captures (165 unique image hashes) from the same two sessions,
plus ten other visual receipts. These are selected observations with gaps
between them. The episode contains 64 shots, including six illustrations.
The compositor classifies 74.3% of the running time as raw gameplay.
A moving camera does not mean that the underlying game changed.

| Film time | Decision and visible evidence |
| --- | --- |
| 0:33–0:46 | Kayleen asks for a holy symbol and suggests a church. Three dialogue views let Terra finish her reply over Gustavo’s choice. The surrounding menu text is small. |
| 1:04–1:17 | The contact list at s01 capture 11618 says the terrified parent is fleeing 50 tiles northeast. Narration places the parent in the distance. The tough zombie outside the bloody bedroom gets its own warning from 12546. |
| 1:30–1:51 | The unexplained sound interrupts travel. Terra decides to assess the woods. The question about stopping replaces a list that gave away the spiders. The illustration leads into the nearer spider’s speed warning. The sound’s cause remains unknown. |
| 2:01–2:30 | Follow the coffee pot to the toilet prompt (29001) and full bottle (29075), then back across the room. The first batch yields two portions. |
| 2:30–2:45 | The refrigerator pickup (30256), jug capacity (30392) and available water (30488) establish the larger batch. The exact pour into the jug is missing. The edit relies on the return trip and the game’s counts. |
| 2:45–3:21 | The camera compensates for a one-tile shift as the batch starts. The fire fails. A wide view keeps the dining area and fireplace together, then tightens for the relight. The 94% prompt (31492) and jug with 15 clean portions (31765) precede the fireside illustration. |
| 3:36–3:51 | Start close for the fuel reading. Open from 496 to 608 source pixels across to keep the car, sapling and stopping distance visible. Hold that relationship through Terra’s brake decision and the stop. |
| 4:22–5:05 | The line goes in during daylight. Darkness and the crescent moon establish elapsed time. The illustration shows a fish at 4:30, previewing the outcome. Only the game log around 4:43 identifies the fresh yellow perch. The supper illustration lasts 9.90 s from 4:54.63, including about 2.53 s after the narration ends. |
| 5:05–5:38 | Wake, make the reach weapon and return to Kayleen’s request. The last illustration holds through the final words and trailing ambience. |

The median minimum width of a gameplay camera view rose from 496 to 544
source pixels across 183 earlier and 155 current exposures respectively.
The edit retains close views for small details. It also limits the field
where a menu starts at x520 instead of x608. A check for dark side bands
flagged 17 possible overlaps in the old cut and none in the delivery.
I checked the seven ambiguous shelter edges separately. This heuristic
cannot count every flash. Intentional selection brackets and readable
insets remain. A reviewer mistook blue tiles by the bed for interface
spill. Capture 12507 puts them inside the room. Another misread the
direction of flight. The original contact row says NE.

## Three passes through the edit

The first 338.43 s encode and its notes are retained. The first hosted
reader caught the early spider reveal and distracting selections. Listening
across the jug transition exposed consecutive sentences beginning “This time.”
The next cut dropped an unnecessary dialogue change, removed brief inventory
selections, aligned the hearth, softened the return from the bright forest
illustration and replaced the entire interrupted-boil performance.

The intermediate movie in `firelight/` still showed a metal spearhead
at 5:15 and wood in the closing illustration. The first review’s closing
note led to a check of the actual recipe. In the delivery, s02 capture
33334 shows wood and 80 inches, then 33850 confirms the switch from
axe to stick. I also dropped distracting reticles on the
early search, departure and walks home. The two 338.03 s cuts share an
identical master WAV, AAC packet data and all 22 decoded audio windows.
I reviewed the nine changed picture sheets with sound again.

Across the builds the narrator recorded eight connected passages in the
established voice (1,323 submitted characters). All eight Terra recordings
and 17 narrator performances match the earlier house cut byte for byte.
The [speech allowance](../operator-permissions.md#project-speech) stayed
active. Available units moved from 206,006 to 205,425 across the snapshots.
The account change is not an itemized bill. No local model was installed
or run. No live game input, capture session or raw campaign upload was needed.

## What the hosted reviewer could see and hear

Google Antigravity CLI 1.6.7 used Gemini Helium High on the included
subscription. A fresh unrelated control paired all three sentences with
the right colors. It localized tones in blue and yellow and none in red.
It could not reliably distinguish the short pair from the longer sound.
It described speech as timestamped text. Do not rely on this route alone
to judge vocal phrasing.

Each cut had a separate conversation, without the script or prior
verdict. Each request named one file and asked for both frames and
audio. The 768 × 432 copies preserve the film’s 30 fps and stereo sound
at 48 kHz. The reader requested two pictures per second. The audit
checked movie and copy hashes, durations, prompt text, successful reads,
settings, continuity and replies. Every session included the last short
interval. The model can process a file in bursts. The release reader
sent no interval ahead of its end on the playback clock.

| Full film | Intervals read | Last response after start |
| --- | ---: | ---: |
| Initial recut | 22 of 22 | 747.36 s |
| Revised fire and dialogue | 22 of 22 | 789.79 s |
| Delivery with wooden stick | 22 of 22 | 807.26 s |

The final response arrived 469.22 s behind the film. There was no
reported context reset. The quota display moved from 99% weekly and
97% in the five-hour window before calibration to 98% and 96% after
delivery. These are account snapshots. Only the synthetic control and
edited review copies went to the hosted reviewer.

The last reader followed the retreat, the fire going out, the relight,
the meal and the reach weapon. It recognized the supper and dawn holds
as completing their thoughts. It still found some changes of position
abrupt, particularly going to the refrigerator, and some views long,
especially the dark lake. The refrigerator appears as the jug is found,
about two seconds after the first mention. The return from the lake cuts
indoors before the sentence about fog finishes. The stopped car and
night fishing depend on log changes. I kept these pauses so the decision
and consequence remain readable. The last image holds without an end card.

The model described one voice. The 25 narrator and eight Terra recordings
have two distinct voice IDs and sound different on direct listening.
How easily an audience can tell them apart remains open. A reported
camera jolt around 2:51 coincides with clearing the fire alert. The
adjoining views use the same source and crop at the cut. These checks
limit what can be inferred from the critique.

## Verification and private readback

The [review standard](../design/story-first-video-direction.md#review-picture-and-sound-together)
separates the hosted editorial pass from real-time model input. The
host supplied no independent continuous delivery clock. The local timing
check was muted AVFoundation playback. I listened separately in order to
all the stereo review windows with their sampled pictures. Listening
copies were compressed. The retained 48 kHz stereo WAVs match the
decoded movie sample for sample. This leaves real-time model input
unverified on this delivery.

The master is 1280 × 720 H.264 at 30 fps with stereo AAC. The 10,141
frames have matching stream durations. Preflight, strict postflight and
decode passed. The audio measures −16.14 LUFS, with no clipped samples.
The remaining brightness advisories concern levels, including the dim
shelter and lake. No unbridged brightness jump remains.

| File under `episode/release/` | Start frame | End frame, exclusive |
| --- | ---: | ---: |
| `render/episode.mp4` | 0 | 10141 |
| `contact.mp4` | 1676 | 2574 |
| `house.mp4` | 3337 | 6022 |
| `car.mp4` | 6472 | 6981 |
| `supper.mp4` | 8696 | 9136 |

The pack keeps failed plans and the interrupted registration preview,
all three cuts, production receipts, speech settings, quota snapshots,
native logs, stereo comparisons and hosted review traces. The final
plan and WAV reproduced byte for byte offline after staging removal.
See `episode/README.md` for the original workspace, fonts and external
asset requirements. The following checks use the repository root with
the compiler sources from `9aafe568` and the original sealed dependencies.
For clarity, the README’s compiler check has two parts. The Git comparison
below uses `compiler.txt` to identify the commit. The separate
`compare.py` check hashes the 19 Python sources against `render.sha256`.

```sh
export PYTHONPATH=.
study=.runtime/evidence/m20-willowdale-sightlines-1749
git diff --exit-code "$(cat "$study/episode/release/compiler.txt")" -- tools/story_video
for cut in comparison firelight episode
do
  .venv/bin/python -B "$study/$cut/report.py"
  .venv/bin/python -B "$study/$cut/verify-hosted.py"
done
.venv/bin/python -B "$study/episode/compare.py"
.venv/bin/python -B "$study/episode/excerpts.py"
.venv/bin/python -m tools.evidence verify --full
```

Delivery SHA-256 is
`b875d05a9fc3bd8864296673300276a58cfc23e9bd3afe99bec70f8f206c36e6`.
The editor’s sheets sample 492 frames across 64 shots, 160 base
exposures and 33 evidence insets. Native playback finished with zero
stalls. The review reports 25 brightness advisories.
