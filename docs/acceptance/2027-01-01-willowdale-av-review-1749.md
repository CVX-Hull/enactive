---
owner: lead
status: historical
kind: study
date: '2027-01-01'
scope: 'End-to-end audiovisual model review of Willowdale Day One (#1749, #143)'
---

# Watching Day One on a playback clock

## At a glance

The [334.8 s Day One cut](2027-01-01-willowdale-house-and-voice-1749.md)
got two distinct reviews with sound. **Gemini Helium High** gave the
more specific editorial notes. **Gemma 4 12B** supplied the stronger
timing evidence. Neither establishes continuous 30 fps viewing with the
original stereo mix. The [standard](../design/story-first-video-direction.md#review-picture-and-sound-together)
now pairs a model review with direct checks against the encoded cut.
The owner’s viewing verdict remains open. The two framing comparisons
below leave the master untouched.

## Hosted review on the restored quota

[Antigravity CLI](https://antigravity.google/docs/cli/commands/usage/)
1.6.7 reported 100% of both Gemini limits available. This describes
the signed-in coding service. It says nothing about a Gemini Live API
project. The [owner delegated routine review](../operator-permissions.md#episode-review).
The earlier export question applied a general escalation rule too broadly.
The unrelated-data clause in `docs/operator-permissions.md` at `a88345b0`
did not impose an approval step for each edit.

Google Antigravity received synthetic controls and edited movie material
with narration on included quota. No raw campaign pack, paid API, new
model installation or game launch was used. Existing weights remained
in place. The [CLI supports video](https://antigravity.google/docs/cli/prompting/).
Its [headless interface](https://antigravity.google/docs/cli/headless/)
takes text messages. One persistent conversation requested the host’s
video reader with both the frames and audio layers.

- **Control.** With no captions Gemini matched three unrelated sentences
  to blue, yellow and red. It also located short beeps, a long tone and
  silence in the right order, but counted three short beeps where two
  played. The channels available to the model cannot be established from
  its self-description alone.
- **Failures.** The file tool rejected the 240.8 MiB original at a 100 MB
  limit. A 52.6 MiB copy preserved the decoded stereo audio digest,
  frame count, rate and duration. The host returned nominal success but the
  model reported both streams unavailable in three consecutive requests.
  The lead stopped that run. An isolated short excerpt worked.
- **Measured review.** The reader prepared 20 consecutive 16 s windows
  and a 14.8 s tail directly from the verified release, at 768 × 432,
  30 fps and 48 kHz stereo AAC. The review copies are lossy. Requests
  asked for two pictures per second and sound, after each interval’s
  deadline, waiting for the preceding reply. The transcript has one
  conversation, one completed read per window and a whole-film response.
  No other tool ran in that conversation. Plan mode offered additional
  tools. The prompt is not a sandbox. The measured reader used fixed
  route values. The shipped version takes those values as arguments,
  filters the delegate environment, limits a stalled turn and checks
  the exact read settings. Its checks replayed the recorded requests.
- **Timing.** The last window went out at 721.65 s. The CLI completed its
  final media read at 758.88 s and delivered its last answer at
  795.45 s for a film lasting 334.80 s.
  This is a chronological critique with real sound evidence. Replies
  slowed the session. A successful read cannot verify internal playback
  speed, exact sampling, recall or fidelity. Retain that distinction.

## How the camera changes the story

Play `framing/hearth.mp4` and `framing/sapling.mp4` in the private pack.
The current camera is on the left. The proposed camera is on the right.
The compositor uses identical gameplay, timing, captions and sound
on both sides. The initial proofs clipped speech at their boundaries,
so the retained viewing versions include the full spoken thoughts.

- **2:46–2:57.** The pan toward the chairs loses the hearth. A 608 × 342
  view registers the fireplace at the same location across four captures
  as Gustavo moves down and back. Now the empty hearth, table and wood
  can be read in relation to one another. Prefer the right view.
- **3:31–3:46.** Keep the close view for starting the engine and reading
  the fuel. The current shot then pushes from 560 to 464 pixels of world
  width on a single stationary capture and jumps back to 496. Hold the
  full 608-pixel width while the car approaches the sapling and stops.
  The tree stays clear of the voice caption. The changing distance should
  come from play. This does not add any missing frames of driving.
- **Other shots.** Establish the window and escape route before isolating
  the blood. Check each source first. At 2:12 the open game panel starts
  near x=520. A blanket 608-pixel crop would put it in the film. Keep the
  tighter view there. Use a proof inset for small text.

## What can actually watch on a clock?

The relevant question is whether the model receives both streams in order
as time passes. A service can analyze a complete MP4 without watching at
playback speed. And a long connection does not imply that the beginning
remains available to the model. These are the options investigated for
this film. Gemma and Antigravity were exercised. The other entries are research.

| Route | Documented capability and decision |
| --- | --- |
| [Gemma 4 12B](https://huggingface.co/google/gemma-4-12B-it) with [llama.cpp](https://github.com/ggml-org/llama.cpp/tree/master/tools/mtmd) | Local video as frames plus native audio. The model card describes 60 s of video at one frame per second and 30 s of audio. The worker uses short successive inputs and maintains a single context during the film. The longer session is an empirical result on this Mac, outside a single clip’s documented duration. |
| [Gemini Live Duplex 1](https://ai.google.dev/gemini-api/docs/live-api/duplex) | First hosted candidate for later validation. Continuous 200 ms audio frames and one image per second. Test response timing, interruptions and long-range recall with the same cues. Live API quota was not measured. [Quota is project-wide](https://ai.google.dev/gemini-api/docs/rate-limits). No key rotation or alternate billing route was attempted. |
| [Gemini Live session management](https://ai.google.dev/gemini-api/docs/live-session) | The older BidiGenerateContent path has a two-minute audiovisual limit without compression. Sliding context can discard history. Live Interactions uses a different lifecycle. Neither guarantees accurate recall. |
| [Qwen Omni Realtime](https://docs.qwencloud.com/developer-guides/speech/realtime-multimodal-speech) | Live video and audio, but the documented 240 s visual history of 3.8 Flash and 3.5 Plus is shorter than this film. A stream could finish after losing early images. |
| [OpenBMB MiniCPM-o](https://github.com/OpenBMB/llama.cpp-omni) | Local duplex with one-second audio blocks and individual video frames. Requires its own multimodal components and runtime. The [5.5 bundle](https://github.com/OpenBMB/CPM-o-Desktop/blob/main/docs/local-o55.md) is about 23 GiB. Excluded under the no-install decision. |
| [OpenAI Realtime](https://developers.openai.com/api/docs/models/gpt-realtime-2) | Audio and images can be sent separately. The model page lists video input as unsupported. A custom clock and alignment checks would still be needed. |
| [Gemini file analysis](https://ai.google.dev/gemini-api/docs/video-understanding), [Qwen3-Omni](https://github.com/QwenLM/Qwen3-Omni) and [TwelveLabs Pegasus](https://docs.twelvelabs.io/docs/concepts/models/pegasus/pegasus-1-6) | Possible second opinions on recorded content. Processing a file or using a recorded-media analysis endpoint alone does not demonstrate 1× ingestion. The local Qwen Omni stack was unavailable. |
| Paired stills and sound, or a native media player | Useful for revisiting cuts and checking playback. Neither by itself establishes a model session with sound on a playback clock. |

## What the local model received

The source is the 1280 × 720 H.264/AAC MP4 with SHA-256
`8e79fe06514d7ddf5b8b3f0d8d56d8fd128501d95177d8a0b521df0f91d93606`.
The reader verified its timeline and movie digests. It decoded the movie
before starting the clock, selected a 384 × 216 center frame per media
second and converted the entire soundtrack to mono. Each second’s picture
and sound became available at its endpoint. The last packet was 0.8 s.
The worker encoded sound every four seconds, with a 2.8 s tail. This
introduces buffering even on a fast machine.

The first run combined raw picture and sound. The assisted runs also
used the same model on 84 isolated audio blocks, cleared its state, then
sent each fallible listening note only alongside the matching raw sound.
The audiovisual session kept its state through all media and remarks.
The model saw no screenplay, correct answers, previous verdicts or source
timeline. The program measured synchronized inference, including extra
delay during interim comments. A timestamp on a queued packet alone
would have understated that delay. Generating the final answer is separate.

## Why a cue test matters

The first model often echoed the onscreen captions. In a separate control
it repeated a garden phrase three times over changing colors. On three
game excerpts with the captions cropped away and an unrelated voice, it
claimed the speaker described the cabin and forest. In reality the three
spoken sentences concerned a rabbit, a train and a cat. Audio token counts
alone were poor evidence that the model understood those sounds.
The same weights transcribed the sentences correctly without pictures.
An early unassisted Q6 check also struggled with combined inputs. This
motivated the extra listening step. Its results remain fallible.

## Q4 and Q6 on this Mac

Both Unsloth Gemma 4 12B IT files were already present. The Mac has
an M4 Max and 64 GiB of memory. These runs used the same F16 projector,
Metal, llama.cpp 1.1.0 (build 12774) and FFmpeg 9.1. The matched assisted Q4 and Q6 checks used the same native binary, movie,
control clips, instructions and questions. The later reader also computes
a gap list **after** the session.

| Attempt and reader | Largest evaluation lag | Last media processed | Final response |
| --- | ---: | ---: | ---: |
| UD-Q4_K_XL, joint only, `8046ab51` | 2.06 s | 336.06 s | 345.29 s |
| UD-Q4_K_XL, development, `bb67a169` | 3.84 s | 338.63 s | 347.76 s |
| UD-Q4_K_XL, quoted estimates, `8c4a8d73` | 5.43 s | 340.23 s | 349.41 s |
| Q6_K, quoted estimates, `e49b6608` | stopped at 19 s | incomplete | none |

Times start at the audiovisual clock, excluding decoding, loading and
the preliminary listening pass. Lag compares processing with the end
of each packet. Sound at the beginning of a group waits for the rest
of that group too. Each completed Q4 run retained 335 frame receipts and 84 sound
groups. The sampled source frames start at 15 and end at 10032.
The last Q4 session used 44,374 of 65,536 positions before its final answer. Its 20 interim notes and final answer completed without truncation.

### Changing the quantization

On two caption-free controls using unrelated synthesized speech, both
assisted models reproduced the rabbit, train and cat sentences in order.
Q4 recognized blue and yellow, then called red green. Q6 recognized
blue, then mistook yellow and red for grey and black. On the gameplay
control Q4 paired the first sentence with a fireplace and the second
with the woods. Q6 got the order of the vehicle, fire and map right,
but called the hatchback a truck. These are two short tests. A correct
quote could come from the listening note. Neither run proves reliable
sound and image association.

Q6 completed all 84 isolated listening blocks before the owner redirected
the work to hosted review. Against 888 lowercased alphanumeric words
from the script, Q6 needed 138 word edits and Q4 needed 162. This is
a rough alignment check. Script wording and chunk boundaries affect it.
The lead stopped Q6 audiovisual inference after 19 seconds. Its retained
interrupted pipe and partial notes cannot support a whole-film comparison.

### What fell between frames

The timed inputs intersected all 56 shots and all 23 proof insets.
They missed 53 of 186 scheduled gameplay views. Seventeen were in
the 1:20–1:36 retreat window. Only one was in the window with the
refrigerator and jug. The lead revisited all 21 companion sheets with
48 kHz stereo listening copies, including all 12 affected windows,
and checked selected extracts at two to four images per second.
The quick reverse crossing and retreat still read clearly in sequence.

The sealed `missed.json` lists the Q4 gaps computed after that session.
New completed local runs report them in `observations.json`. The same list matched
the sample locations on the earlier stereo sheets. Keep that inspection
even when a model says the pacing feels fine.

## Editorial checks against the film

- **1:04–1:09.** The narrator is still describing the fleeing parent
  as the picture moves to the window. Separate those two moments of
  attention on a future cut.
- **2:03–2:11.** The assisted Q4 run questioned the bottle and reported
  silence. A closer picture and sound check found the toilet water prompt
  and a cut to the hearth. The narrator audibly explains the bottle.
  The missing view of the fill is a real visual gap. The silence claim
  is false. Look for a clearer observed result if this passage is recut.
- **3:52.5.** The initial run alleged that a water line conflicted with
  a bathroom view. The actual screen and narration agree about crafting
  a fishing hook. Reject the suggestion.
- **4:52–5:02.** The supper illustration stays up through the meal
  and the pause before morning. Keep that hold.
- **Ending.** The initial run inferred a return to the shelter from the
  narrator’s final callback. Gustavo is still at the rural house. A verbal
  reference to an earlier place is not evidence of travel.

The assisted Q4 response correctly described the final doorway, but its
summary moved the discovery of a house to the ending. It repeatedly
described the voice as steady without identifying specific joins.
Gemini independently flagged the absent parent, the brief jug refill,
static time on the second batch and sidebar flashes near 3:50.5 and
4:46. It also inferred a flickering fire at 2:12. A single still of
the unlit hearth spans that interval. Reject the early-fire claim.
The car does appear during the hatchback line, as the next response
acknowledged. Recheck across window boundaries. Keep the meal hold
despite the suggestion to shorten it. The owner wanted time to see it.

Gemini’s closing response returned to the shelter opening, the water,
the car and the final doorway. It judged the long supper and dawn images
well matched to their lines despite the earlier reservation about supper.
Prioritize the sidebar flashes, the first-house line and the refill.
Check the chair and car comparisons before changing duration. The CLI
reported 99% remaining in both Gemini buckets after the review. A window
reset during the work, so the displayed difference is not a cost estimate.

## Reproduce the checks

Use the [private evidence manifest](../../data/evidence/m20-willowdale-av-review-1749.sha256)
and the episode pack linked above. The README identifies each attempt,
runtime, calibration clip and failure. For a fresh run use the standard’s
local command with the already installed model and matching projector.
Run these from the repository root. Set `PYTHONPATH=.` for the two
checks that import project code, including when following the sealed
README. The checks make no model calls.

```sh
pack=.runtime/evidence/m20-willowdale-av-review-1749/episode
.venv/bin/python -B "$pack/report.py"
.venv/bin/python -B "$pack/verify.py"
.venv/bin/python -B "$pack/verify.py" release
.venv/bin/python -B "$pack/verify.py" q6
PYTHONPATH=. .venv/bin/python -B "$pack/verify-hosted.py"
PYTHONPATH=. .venv/bin/python -B "$pack/check-gaps.py" release | cmp - "$pack/missed.json"
.venv/bin/python -m tools.evidence verify --full
```
