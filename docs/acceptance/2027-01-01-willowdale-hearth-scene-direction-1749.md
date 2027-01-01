---
owner: lead
status: historical
kind: study
date: '2027-01-01'
scope: 'Willowdale hearth direction, seven initial generations, two H3 and two HappyWan takes, prior edits and a matched narration comparison (#1749)'
---

# Willowdale hearth — directing a continuous action

## At a glance

This study compares illustrated footage. The later [gameplay decision](../decisions/owner-decisions.md#willowdale-gameplay-led-edit-2027-01-01)
sets the direction for Willowdale. The selections below apply only to this experiment.

**For this scene, use take F.** Watch the hand that releases the club, then follow
the two pieces of wood from the floor to the fire. That movement explains why
the chair mattered. Take B has a stronger view of the impact, but the bundle changes
shape at the cut back to the room. The earlier five-shot edit skipped the transfer
entirely. The earlier recut restored the transfer but changed Gustavo's pose in the
middle of it.

This is a development comparison for [#1749](https://github.com/CVX-Hull/enactive/issues/1749).
It does not qualify the episode, select a permanent model or change the
[storytelling standard](../design/story-first-video-direction.md). The owner judges
watchability. Six read-only research assignments covered direction, nonfiction
writing, sound and accessibility, hosted models, local candidates and evaluation.
The lead checked sources, rendered and assessed the footage.

Local outputs are under `.runtime/evidence/m20-willowdale-continuity-1749/cinema-backbone-1749/scene_direction/`.
Keep the folder together. The player uses relative paths and makes no network requests.

| Open | What to watch |
| --- | --- |
| `review.html` | Play B and F muted together, swap sides, then try half speed around the pickup. Switch to any other pair or single view. Reveal names after choosing, including a possible tie. |
| `grid.mp4` | The first 15 seconds of A–G and the two older cuts H–I. The older edits have graphics, different artwork and different timings. They are editorial context only. |
| `hearth.mp4` | The 21.375-second edit. The narrator establishes the stalled batch. Terra decides. The audience sees the consequence and the inventory confirms it. |
| `narrated.mp4` | Identical picture with extra narration over the break, transfer, ignition and result. Both versions have optional English captions. |
| `freeze.json`, `receipts/`, `raw/`, `identity.json` | Exact requests without secrets or image bytes, output hashes, timing, native takes and the screening key. The frozen first image is `opening.png` (SHA-256 prefix `c4044bbd8f2c`). |

## What the game actually establishes

I checked the retained s01 source images in `.runtime/evidence/m16-terra-shelter-445-4ce0e9de-s01/sources/`,
prefix `6b0e9e4b3de24c6ba42110b2c77fedea-`, and the intent field in
`actors/actor-1/host.jsonl`. These are viewer-visible facts and contestant intent.
The previous [episode render](2026-12-31-willowdale-episode-two-v2-day-one-render-1749.md)
provided the recorded voices. The actual sequence matters more than a panel description.

| Retained capture | What the viewer can establish |
| --- | --- |
| 30488, 30824 | A 15-unit batch was selected. Loss of the nearby fire stops crafting at 10:31 in a bright rural house. The 0% line in the log refers to starting work. |
| 31071, 31167 | The log reports a smash, collection of splintered wood and an interrupted clean-water craft at 94%. The chair is visible at the dining table in the earlier room view. |
| 31418, 31684 | Wood is dropped on the fireplace, a fire is successfully lit and the game asks where to put 15 units of hot clean water. |
| 31761, 31765, 31766 | A container selection is followed by the inventory entry for the gallon jug holding 15 hot clean waters. The subsequent log reports completed crafting around 10:35. Capture 31765 is the direct proof of quantity and container. |

Terra's spoken instruction matches the recorded intent in request 730. A plan alone
would not establish the outcome. The illustration condenses several minutes and
moves the chair within reach. The club swing, number of slats, rekindling gesture,
clothing detail, sounds and facial performance are artistic reconstruction. The
game shows manual relighting. The automatic-looking flame in the footage elides
that step. The drawn jug already appears partly full. Its waterline cannot
demonstrate completion. The two time-stamped game crops separate the evidence
from the reconstruction. No captures or voices went to the video providers.

## Research applied to the edit

| Question | Evidence and direction for this scene |
| --- | --- |
| What makes the audience care? | [Sundance's documentary editors](https://www.sundance.org/blogs/the-visionaries-a-roundtable-of-documentary-editors-share-their-tips-and-tricks-3/) discuss finding structure and character in footage. Start with a concrete loss at 94%. Keep the decision that costs Gustavo a piece of domestic furniture. Let a viewer infer relief from the return of heat. |
| What should be spoken? | [New Doc Editing](https://newdocediting.com/when-to-use-documentary-narration/) treats narration as a way to supply missing information. Percent complete is invisible in the drawing. A blow and a pickup are legible. Preserve Terra's full line, introduce the water with a small title and test silence after the decision. An audio-only listener still needs the result, which is a reason to retain the descriptive version. |
| Where should the camera be? | [Adobe on continuity](https://www.adobe.com/creativecloud/video/hub/ideas/what-is-continuity-editing-in-film.html) and [BBC Academy on coverage](https://downloads.bbc.co.uk/academy/collegeofproduction/docs/five_essential_shots_ts.pdf) inform the eyeline and scale changes. Keep the chair left, performer near center and fireplace right. Start on his gaze, show its target, widen before the turn. Keep the crossing of the room readable. |
| What does animation have to establish? | [Toon Boom's principles](https://helpcentre.toonboom.com/hc/en-ca/articles/57087608774931-About-the-12-Principles-of-Animation) connect staging, anticipation and follow-through. The earlier image of airborne splinters started after the critical change. Begin with an intact chair, hands at rest and enough space for a lift. Check for force at contact, settling fragments and a released grip. |
| Where can an edit disappear? | [Smith and Henderson on visual attention](https://bop.unibe.ch/JEMR/article/view/2264/0) studied how viewers notice edits. The editorial hypothesis here is that looking toward the fire motivates the insert. A cut across a transfer attracts scrutiny if the object changes. Never assume a fast cut conceals a factual error. |
| How does the room stay present? | [Room tone](https://www.filmsound.org/terminology/roomtone.htm) and [overlapping sound and picture cuts](https://www.adobe.com/creativecloud/video/discover/j-cut-and-l-cut.html) informed the continuous cabin bed. Terra starts over the dying hearth just before the return to the wide. The chair crack sits left and the fire comes in on the right. The last part has sound but no speech in the preferred cut. |
| What is the role of text? | [W3C caption guidance](https://www.w3.org/WAI/WCAG22/Understanding/captions-prerecorded.html) covers dialogue, speaker identification and meaningful sound. Captions include the wood breaking. The quiet cut also cues the fire. Terra's voice has a separate animated label. Keep proof away from the face and hands, and inspect the actual lower caption area on a small screen before an episode release. |
| How should we prompt? | [Google's I2V advice](https://docs.cloud.google.com/gemini/platform/models/video/best-practice) and [LTX's workflow](https://docs.ltx.io/open-source-model/usage-guides/image-to-video) favor describing movement when an image supplies appearance. Establish a plausible starting pose and fixed props in the image. Use active verbs, handoffs and event order in the prompt. This experiment tests the shared direction, not each vendor's individually tuned optimum. |

## What was compared

The previous comparison used five independent first images and fixed trims. The
new one froze one illustrated starting image, one submission per cell and silent
generation. One direction asked for an uninterrupted 16-second scene. The other
asked for wide, closer impact and return with the moving wood. Kling used its native
three-part format at 5 seconds per shot. The same two Seedance seeds were requested
under both directions. A submission returned HTTP 402 for directed seed 1749
before a job ID was issued. No retries, held frames or substitutes were included.
Only seed 3077 yielded a pair. A matching seed does not guarantee identical latent
behavior under changed prompts.

[OpenRouter's video guide](https://openrouter.ai/docs/api_reference/videos) and the
[live catalog](https://openrouter.ai/api/v1/videos/models) informed duration,
frame support and audio controls. [Seedance 2.6 Flash](https://openrouter.ai/bytedance/seedance-2.6-flash)
and [Wan 3.0](https://openrouter.ai/alibaba/wan-3.0) fit the requested length.
[Veo 3.1 Fast](https://openrouter.ai/google/veo-3.1-fast) and the earlier short
Wan 2.2 calls would have required a different assembly. They were not represented
as comparable single takes. [Kling's endpoint](https://fal.ai/models/fal-ai/kling-video/v3/pro/image-to-video/api)
supports explicitly timed shots but stops at 15 seconds. [LTX 2.3 Fast](https://fal.ai/models/fal-ai/ltx-2.3/image-to-video/fast/api)
requires 1080p at 25 fps for long takes. [LTX 2.5 Fast](https://fal.ai/models/lightricks/ltx-2.5/image-to-video/fast/api)
accepted 720p at 25 fps. Both have published weights under Lightricks community
licenses per the [2.3](https://huggingface.co/Lightricks/LTX-2.3) and
[2.5](https://huggingface.co/Lightricks/LTX-2.5) cards. The [Apple Silicon guide](https://github.com/Lightricks/LTX-Desktop/blob/main/docs/hardware-compatibility.md)
is feasibility evidence only. Neither local speed nor parity with hosted variants
was measured. No model weights were downloaded.

## Screening observations

[VBench++](https://arxiv.org/abs/2411.13503) separates spatial and temporal
quality. [T2V-CompBench](https://arxiv.org/abs/2407.14505) highlights the difficulty
of binding actions to objects. [VideoPhy](https://arxiv.org/abs/2406.03520) separates
plausibility from prompt adherence. Those distinctions informed the rubric. No
benchmark suite was run. Random labels and reversible left/right order borrow
from [ITU paired viewing](https://www.itu.int/rec/T-REC-P.910/en).
The lead saw request status and technical metadata, so these are informed editorial
judgments, not blinded human-subject results.

The marks are 0 for a failure, 1 for a compromise and 2 for clear execution.
Columns cover action order, identity, drawing style, persistent objects, contact
physics, truth of the story beat and continuity across cuts. A dash means a
single take with no cut to judge. Truth here concerns the core sequence of
salvaging furniture, feeding a cold hearth and getting fire. Exact hand motion
and intermediate object counts are not game evidence. Scores are never summed.

| Take and route | Order | Person | Style | Props | Contact | Story | Cuts | Observation in source time |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A · LTX 2.5 Fast | 1 | 2 | 2 | 0 | 0 | 1 | — | Around 4.4 s the club separates oddly from his grip. At 10–13 s much of the chair back becomes a rack inside the hearth. |
| B · Seedance directed 3077 | 2 | 2 | 2 | 1 | 2 | 2 | 1 | Good cut into impact near 5 s. Around 9.5 s the ragged bundle becomes straight boards and the club is hard to trace. |
| C · Seedance master 1749 | 2 | 2 | 2 | 2 | 2 | 2 | — | Strike near 6.8 s, club set down around 8.5 s, two boards picked up, flame around 12.2 s. A viable second take. |
| D · Wan 3.0 | 2 | 2 | 2 | 2 | 1 | 2 | — | At 5.5–6 s the slats come apart under a short press with little windup. The transfer and fire read clearly. Useful smoke detail up front. |
| E · Kling V3 Pro | 2 | 2 | 2 | 1 | 1 | 2 | 1 | A conspicuous breath cloud around 1.5 s. At 5.6–6 s the broken back flickers back into a coherent section. The later pickup still makes sense. |
| F · Seedance master 3077 | 2 | 2 | 2 | 2 | 2 | 2 | — | Lift at 6.5 s, contact around 7 s, club laid aside at 8.6 s, boards carried through 10–12 s, firelight on the shirt near 13 s. Best readable chain. |
| G · LTX 2.3 Fast | 0 | 2 | 2 | 0 | 0 | 0 | — | Club becomes a plank near 4.5 s. Furniture is moved bodily and pale long boards appear by 9 s without a credible source. |

The opening geometry was favorable to the task. Success on two closely related
takes does not predict a walking scene, different light, a second actor or a
long episode. The display copies preserve native timing and scale to 1280×720.
Wan delivered 1278×720 and Kling 1916×1080. The player keeps each full tail.
The optional common track has the same ash narration, Terra line and room bed
for the first 15 seconds. It intentionally contains no model-specific impact cues.
The archived edits are recognizable by their different art and overlays.

## Editorial and audio comparison

The director edit uses 75 frames of F for the gaze, 128 frames of D for the
smoking hearth detail, then the remaining 310 frames of F for the action.
The close views are crops of moving footage. At 24 fps the wide starts at 8.458 s.
The close-up is softer and the smoke shape differs between sources. The central
action has no editorial splice. The composition briefly crops the raised club
at the top. The last game inventory crop provides the outcome, with some
small-screen readability risk.

In the quieter mix, the recorded t11 starts at 0.125 s and t12 at 8.25 s. The
impact at 12.375 s has room after Terra's last syllable. The full version adds
t13 from 12.215 s through the jug phrase. It explains the result for listeners
but masks some of the impact and repeats the visible action. I prefer the
quiet version when the screen is visible. Both versions use separately made
effects, including Sound-generated wood and fire, with no music or video-model
sound. I auditioned both mixes. No additional voice was synthesized.

FFmpeg decoded the seven native clips without errors. The two final video
streams have the same compressed-video SHA-256 prefix `94c55756d3a5`
(`ffmpeg -i FILE -map 0:v -c copy -f hash -`). FFmpeg's `ebur128=peak=true`
on decoded AAC measured −19.2 LUFS for the quiet edit and −18.8 LUFS for the
full edit. Both peaked at −2.0 dBTP. The first 8 s and following 4.2 s measured
−19.0 and −18.9 LUFS including the bed. These are short windows, not an episode
mix certification. [EBU's streaming supplement](https://tech.ebu.ch/docs/r/r128s2.pdf)
distinguishes distribution choices from broadcast loudness. The peak criterion
here is the project's −1.5 dBTP ceiling.

A project-local Puppeteer playback check exercised synchronized playback,
swapping, half speed, track selection, reveal, solo and seeking. The nine
viewing copies, grid and main edit reached their ends. The lead inspected
sampled frames, finer impact and handoff windows, and final frames. This
was not an uninterrupted human viewing, phone test or a full compiler audit.

## Spend and next decision

The [one-off approval](../decisions/owner-decisions-archive.md#willowdale-hearth-scene-bakeoff-2027-01-01)
covered up to $15. The frozen holds totaled $14 across eight submissions.
Four job receipts report $5.84565 in all (three at $1.62855 and one at $0.96).
Three fal responses omitted cost. Endpoint list rates for those clips suggest
$0.96, $1.44 and $1.68, respectively for LTX 2.3, LTX 2.5 and Kling.
The [fal overview](https://fal.ai/ltx-2.3) listed a lower starting rate than the
2.3 endpoint. The estimate uses the higher endpoint rate. The 402 has no
reported cost. **Approximately $9.93** combines known charges and estimates
for completed clips only. The exact bill is unknown. No balances were queried.

For a wider production decision, the next informative comparison would change
the blocking. A character crossing a threshold with a carried object tests
screen direction, changing light and helpful occlusion together. A two-person
exchange tests identity and eyelines. First see whether the action reads muted,
then whether the narrator supplies something the picture cannot. This study
does not authorize those runs.

## MiniMax H3 follow-up

The original shortlist omitted MiniMax H3. Neither the open-weight nor hosted
research summary mentioned it. The early target of roughly 17 seconds and
preference for a silent switch made it a less direct fit. The later inclusion
of 15-second Kling means duration alone cannot explain the omission. I did
not reconcile the shortlist with the full catalog. There was no earlier H3
failure or documented rejection.

The [OpenRouter catalog](https://openrouter.ai/api/v1/videos/models) listed
37 routes, 31 with first-frame input and 23 of those with a 15-second option.
Its base H3 entry, `minimax/hailuo-3`, listed 2K with an audio parameter but no
seed. The [fal endpoint](https://fal.ai/models/minimax/h3/image-to-video/api)
supports seeded native 768P, with soundtrack replacement instead of an
audio-off switch. [MiniMax's FAQ](https://design.minimax.io/h3) distinguishes
the globally available paid API from the open-weight license, which excludes
the US, EU, UK and South Korea. This test measures the hosted service only.

Under a [separate approval](../decisions/owner-decisions-archive.md#willowdale-hearth-h3-2027-01-01)
the follow-up used the same opening image and uninterrupted-shot prompt as
A, C and F. Both requests used base H3, 15 seconds, prompt expansion disabled,
and a 15-second mono WAV of digital silence for the replacement track. No
weights, gameplay material or voices were transferred. The two seeds repeat
the Seedance numbers for bookkeeping. They do not establish shared noise.
The experiment folder is `.runtime/evidence/m20-willowdale-continuity-1749/cinema-backbone-1749/hearth_h3/`.
It contains the request plan, receipts and `models.md` catalog summary.

Both submissions succeeded on the first attempt. J (3077) took 235 seconds
and K (1749) took 285 seconds from submission through download and probe.
They ran concurrently. The receipts omitted charges. At the endpoint list
rate of $0.06 per requested second, the estimate is $1.80 against $2 reserved.
These are hosted turnaround times and estimated charges. No device benchmark
or account reconciliation was performed.

| Take | Order | Person | Style | Props | Contact | Story | Cuts | Source-time observations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| J · H3 3077 | 1 | 2 | 2 | 1 | 2 | 2 | — | Contact at about 5.5 s. Club placed beside his knee. One-handed pickup at 8.5–9 s. Flame visible near 12.3 s with his fingers still on the fuel. |
| K · H3 1749 | 1 | 2 | 2 | 1 | 2 | 2 | — | Impact near 5.9 s. Club released around 7 s. Around 8.7–9.1 s his left hand takes the bundle from his right in view. The first flame appears near 11.6 s before he pulls clear. |

Both takes retain the broken chair, separate club, room layout and final
fire. Both turn the slats into a larger bundle of branch-like sticks. That
compromises prop fidelity, although the fuel visibly comes from the chair.
Both miss the requested withdrawal before ignition. K is my H3 choice for
the handoff. I still prefer F for the complete action, particularly the
recognizable boards, timing of the strike and order of release and flame.
The two H3 takes follow the action more clearly than A. These are editorial
judgments from sampled frames, consecutive impact frames and denser handoff
and ignition windows. Labels were shuffled between J and K, but I knew
the model and had seen the first result. No claim of blinded review.

Both raw clips have 362 frames at 1344×768, 24 fps. The decoded AAC samples
all measured zero. The video-only files J.mp4 and K.mp4 preserve the respective
compressed video hashes. The four-way `comparison.mp4` shows the first 15 s
of J, K, F and A without timing adjustments. The local `review.html` also
provides C and the other original options with their complete tails.

The optional `hearth-k.mp4` uses 72 frames of K in profile, 155 frames of
a slowed and interpolated crop of D so the smoke persists across the cut,
then 286 consecutive frames of K. Four tail frames are trimmed. The action
plays at original speed. The first chair contact falls around 12.375 s.
The 513-frame edit has the same compressed audio as the earlier quiet edit
(SHA-256 prefix `beda001221a1`). The secondary wood sounds were not individually
retimed. The flame still appears without a visible manual relight.

## HappyWan follow-up

The [owner approved two submissions](../decisions/owner-decisions-archive.md#willowdale-hearth-happywan-2027-01-01)
to test the same illustrated starting frame and uninterrupted action as F,
C, A, J and K. Both used standard HappyWan via [fal image-to-video](https://fal.ai/models/alibaba/happy-wan/image-to-video/api),
16 seconds at 720p, 16:9, with audio switched off. This route exposes no seed
option. Each request used the same prompt. No reference video, voice, game
capture or end frame went to the provider. No model weights were downloaded.
The test covers the same action as the earlier models. It does not test
HappyWan's longer durations, extension mode or Prime variant.

The local experiment folder is `.runtime/evidence/m20-willowdale-continuity-1749/cinema-backbone-1749/hearth_happywan/`.
It contains frozen requests and receipts. Published
pricing of $0.10 per requested second gives two $1.60 holds, $3.20 total.
Both completed on the first submission in about 357 seconds each including
polling, download and probe. The jobs ran concurrently. Neither receipt
specified a charge, so $3.20 is a list-price estimate.

| Take | Order | Person | Style | Props | Contact | Story | Cuts | Source-time observations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| L · HappyWan | 1 | 2 | 2 | 2 | 2 | 2 | — | The club hits at about 7.4 s, the back folds down and the club comes to rest beside his knee around 9 s. Two pale slats travel right around 10–12 s. Embers glow before his hand clears. The fire grows around 13 s. |
| M · HappyWan | 1 | 2 | 2 | 1 | 2 | 2 | — | The strike lands near 6.6 s. The club is down around 8 s. He lifts two boards, a third edge appears during the turn near 9.5 s and two distinct pieces reach the hearth. Glow begins at about 11.7 s with the hand still nearby. Visible flame grows as the hand clears around 12.2 s. |

M is my pick for timing and a clear release of the club. L keeps the number of
boards easier to follow. Both show more recognizable chair wood than H3.
The slats are unusually clean after the break. In both, his eyes seem to look
past the chair while his right arm swings and his left elbow stays on his knee.
F's two-handed windup and forward weight shift still sell the effort better.
The tiny glow before withdrawal departs from the requested order, although
the larger flame follows delivery. Neither shows the manual ignition.
The reviewer knew the model and checked sampled frames across both takes,
closer impact, pickup and release windows, and final frames.

Both native files contain 385 H.264 frames at 1280×720 and 24 fps with no
audio streams. L.mp4 and M.mp4 retain their compressed video hashes.
The player in `review.html` retains the full tails. The 15-second
`comparison.mp4` places L and M above F and K. The player controls and
playback through the end of both takes, grid and edited clip passed in
headless Chromium.

For `hearth-happywan.mp4`, the picture comes entirely from M apart from
the title, quote and evidence overlays. The edit uses 72 profile frames,
138 frames from a slowed, interpolated crop of the opening smoke, then
303 consecutive frames of the original wide view. The final ten frames
were trimmed. The impact falls within a frame of the 12.375-second sound
cue. The encoded audio is identical to the previous quiet cuts and secondary
effects were left in place. Only the edit uses retiming.
