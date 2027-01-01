---
owner: lead
status: historical
kind: study
date: '2027-01-01'
scope: 'Hosted-only and local-capable video models across 64 retained Willowdale clips, including Mac feasibility and costs (#1749)'
---

# Willowdale video models by production use

## At a glance

This study compares illustrated footage. The later [gameplay decision](../decisions/owner-decisions.md#willowdale-gameplay-led-edit-2027-01-01)
sets the direction for Willowdale. The selections below apply only to this experiment.

For [Willowdale Episode Two](https://github.com/CVX-Hull/enactive/issues/1749),
**Seedance 2.6 Flash** is my hosted choice for physical action. Both of its
uninterrupted takes show the chair breaking, the club being put down and wood
moving into the fireplace. F conveys weight through both shoulders. At the
same price, the directed three-shot version B changes the bundle across a cut.
Direct the whole physical action first. Add close-ups before or after it.

**MiniMax H3** is my first local-capable choice for action where licensed,
especially K for the change of hands. **LTX 2.5** is my first choice for
quick local drafts and simple details. I would keep the actual chair break
out of its assignment. **HappyWan** is the strongest hosted alternative for
a longer scene. M made a complete edit from a single source take. Length
beyond 16 seconds remains untested here. For a lower hosted price, **Wan 3.0**
can carry a simple action or supply a good detail shot.

These are editorial recommendations, not an episode sign-off. All generated
samples came from hosted providers. The comparison used existing results
only. There was no new inference, spending or weight download.

### How to see the differences

Open `.runtime/evidence/m20-willowdale-continuity-1749/cinema-backbone-1749/model_evaluation/index.html`
from this checkout. Keep it beside the other sealed folders. The
offline player pairs any two clips from the same test. The local
`evidence.csv` lists all 68 job records, source paths, returns, audio streams,
timing and charges where reported. The [hearth study](2027-01-01-willowdale-hearth-scene-direction-1749.md)
owns the prompt design, game evidence, individual scores and edit details.

| Compare | Where to look | What it decides |
| --- | --- | --- |
| Hearth F against K | 6–13 s. Follow the club, then the fuel and the first flame. | F sells the blow. K shows a particularly legible transfer between hands. K turns chair boards into a bundle of sticks and lights them before the hand clears. |
| M against L, then F | 6–13 s. Watch the eyes, free arm and pale slats. | HappyWan holds the room and tools well. L keeps two slats clearer. M times the action better, with a briefly ambiguous extra edge. Both swings look casual. |
| F against B | 9–10 s. Same Seedance seed and opening image. | The closer view helps impact, but the next cut changes the wood. This is the only completed paired direction test. |
| Lake, Runway against Veo Fast | Follow the fish relative to the shore. | Runway's fish grows and travels into the foreground. The camera direction called for staying in place. Attractive motion can be wrong. |
| Narrated edits | Play F, K or M with one audio track enabled. | The edits share the same encoded audio. F and K use a Wan 3.0 insert. M uses only its own source picture. The raw takes are a fairer model comparison. |

## How to read the results

“Hosted only” means no downloadable checkpoint for that exact variant was
verified in this review. “Local-capable” means published weights and an
identified local implementation for the family. The hosted Fast configuration,
quantization and speed can differ from a Mac installation. **H3 Max is a
separate hosted variant**, as [fal explains](https://blog.fal.ai/introducing-h3-max-by-fal/).
Its three earlier shots say nothing definitive about base H3 on this Mac.

The first question was whether a viewer can follow the cause and effect
without narration. Then came object persistence, credible contact and acting,
drawing consistency, control of sound, and cost and turnaround. A beautiful
frame cannot make up for a missing action. A price advantage matters between
usable options. No aggregate score rewards a short atmospheric clip for
avoiding the harder test. The prior [story direction](../design/story-first-video-direction.md)
and [game evidence](2027-01-01-willowdale-hearth-scene-direction-1749.md#what-the-game-actually-establishes)
also matter. None of the leading locked-camera takes clearly depicts the
manual relight. They compress that step. The inventory capture establishes
the finished water.

The tables count **the retained source clips in the four tests below** for each model. The length,
cost and wait refer only to the indicated example or test, per generation.
An asterisk marks an estimate. Times are hosted wall times rounded to seconds,
including provider and polling delays. More takes of one model do not
increase its rating. Two similar seeds on one composition are weak evidence
about a different room or a second actor.

## Hosted-only options

| Model | Clips | Relevant test · requested length | USD each | Hosted wait | Decision |
| --- | ---: | --- | ---: | ---: | --- |
| [Seedance 2.6 Flash](https://openrouter.ai/bytedance/seedance-2.6-flash) | 12 | C, F uninterrupted · 16 s | 1.63 | 108–118 s | **Lead for action.** Convincing force, grip and release. Raised club briefly leaves frame. The second directed submission returned 402, separate from these two takes. |
| [HappyWan](https://fal.ai/models/alibaba/happy-wan/image-to-video/api) | 2 | L, M uninterrupted · 16 s | 1.60* | 357 s | **Long-scene candidate.** Very stable geometry. Modest body effort. The [45-second ceiling](https://openrouter.ai/alibaba/happywan) is a capability, not a tested duration. |
| [Wan 3.0](https://openrouter.ai/alibaba/wan-3.0) | 5 | D uninterrupted · 16 s | 0.96 | 191 s | **Value choice.** The carry and fire read well. The chair breaks under a short press. Used for the smoke detail in two edits. |
| [Kling V3 Pro](https://fal.ai/models/fal-ai/kling-video/v3/pro/image-to-video/api) | 1 | E three timed shots · 15 s | 1.68* | 347 s | Useful shot control. Visible breath and the chair briefly reforming undermine this take. No uninterrupted sample. |
| [Veo 3.1 Fast](https://openrouter.ai/google/veo-3.1-fast) | 10 | Woods, lake, supper · 6 s | 0.48 | 58–59 s | Short inserts. Controlled lake framing. Earlier two-part hearth took two 8 s calls at $0.80 each. |
| [Veo 3.1 Lite](https://openrouter.ai/google/veo-3.1-lite) | 5 | Same three scenes · 6 s | 0.18 | 53–59 s | Low-cost sketch. Lake gained sky speckles. Earlier two-part hearth cost $0.40 per 8 s half. |
| [Grok Imagine 1.5 Lite](https://openrouter.ai/x-ai/grok-imagine-video-1.5-lite) | 3 | Same three scenes · 5 s | 0.16 | 26–27 s | Cheapest sampled short shot. Distinct fire and steam. Check the lake line and fish movement. No hearth action test. |
| [H3 Max](https://openrouter.ai/minimax/hailuo-3-max) | 3 | Same three scenes · 5 s | 0.40 | 18–19 s | Fastest sampled short turnaround. Restrained cabin motion. All three raw files contain audio, so unsuitable under strict silent generation. |
| [Runway Gen-4.5](https://openrouter.ai/runway/gen-4.5) | 3 | Same three scenes · 5 s | 0.60 | 83 s | Expressive motion. The lake fish changes scale and the woods framing drifts. Avoid when object size is evidence. |
| [Seedance 2.6 full](https://openrouter.ai/bytedance/seedance-2.6) | 3 | Same three scenes · 5 s | 1.27 | 184–223 s | Stable atmosphere. No comparable hearth action take to justify paying the premium over Flash. |

For one 16-second action attempt the gap between Flash and HappyWan is
about three cents. The sampled wait was roughly three times longer for
HappyWan. At three attempts per shot, the simple hosted arithmetic is
$4.89 for Flash, $4.80 for HappyWan and $2.88 for Wan 3.0. Three 15-second
hosted base H3 requests would be about $2.70. These are planning examples,
not measured success rates or permission to submit work.

## Local-capable options

| Model family | Clips | Hosted evidence · price and wait per clip | Production use on a Mac |
| --- | ---: | --- | --- |
| [MiniMax H3](https://huggingface.co/MiniMaxAI/MiniMax-H3) | 2 | J, K · 15 s · [$0.90*](https://fal.ai/models/minimax/h3/image-to-video/api) · 235–285 s | **Best action candidate.** Visible club release and carry in both. Stick shape and early flame are compromises. Test local audio behavior before production. |
| [LTX 2.5](https://huggingface.co/Lightricks/LTX-2.5) | 6 | A · 16 s · [$1.44*](https://fal.ai/models/lightricks/ltx-2.5/image-to-video/fast/api) · 43 s | **Best draft candidate.** Attractive linework. The Fast take loses the grip and moves most of the chair back into the fire. Five independent short shots do not fix that missing transfer. |
| [Wan 2.2 TI2V-5B](https://github.com/Wan-Video/Wan2.2) | 4 | Separate shots · 81 frames · $0.20* · 25–82 s | Smaller silent candidate. Returned only 3.375 s per clip at 24 fps. Three of four available shots needed some end padding in the fixed edit. No strike footage. |
| [Wan 2.2 I2V-A14B](https://github.com/Wan-Video/Wan2.2) | 4 | Separate shots · about 5 s · $0.40* · 50–117 s | More duration headroom for those shots. No retained strike, no complete one-take proof and no verified speed for this Mac. |
| [LTX 2.3](https://huggingface.co/Lightricks/LTX-2.3) | 1 | G · 16 s · [$0.96*](https://fal.ai/models/fal-ai/ltx-2.3/image-to-video/fast/api) · 34 s | Deprioritize for action. Club becomes a board and pale planks appear without a convincing break. This 1080p sample and 2.5's 720p sample do not isolate model version. |

### What the M4 Max can realistically do

The inspected machine has a 40-core M4 Max GPU and 64 GiB unified memory.
These are external measurements. [Phosphene's M4 Max 64 GB table](https://phosphene.video/benchmarks/m4-max-64gb/)
reports these medians and middle 50% ranges for its rolling 90-day window
ending 1 January 2027. Runtime, conditioning,
resolution, memory pressure and settings all matter. The H3 measurements
include dialogue, and the 576p example is smaller than the 768p hosted take.
There is no verified timing here for this exact silent image-to-video job.

| Mac preset | Output | Median | Middle half |
| --- | --- | ---: | ---: |
| H3 Draft Fast | 15 s · 640×384 | 11m 10s | 9m 10s–13m 20s |
| H3 Standard Fast | 15 s · 768×448 | 15m 50s | 12m 40s–18m 40s |
| H3 High Fast | 15 s · 1024×576 | 30m 30s | 25m–35m 30s |
| LTX 2.5 Standard | 5 s · 720p preset | 4m 10s | 3m 30s–4m 50s |
| LTX 2.5 Standard | 10 s · 720p preset | 9m 10s | 8m–11m 50s |

Three sequential H3 tries at those 15-second medians would occupy roughly
34, 48 or 92 minutes depending on preset. Three 10-second LTX drafts at the
listed setting would take about 28 minutes. There is no assumed linear
extrapolation to a 16-second render. Shorter drafts are useful for deciding
framing, not evidence about whether the complete handoff will work.

- **H3.** [Phosphene on MLX](https://phosphene.video/docs/hailuo-h3/) documents image input, timed keyframes and extension. The compact and full engines report about 21 and 42 GB peak respectively. Start with compact if authorized. Those figures do not guarantee headroom for every combination. The tested fal route replaced the soundtrack with supplied digital silence. Both returned tracks decoded to zero and were stripped. Local generation with audio disabled remains unverified.
- **LTX.** The [MLX implementation](https://github.com/dgrauet/ltx-2-mlx) supports multiple image anchors and both versions. A [2.3 benchmark on a 128 GB M4 Max](https://github.com/creaitivcompany/LTX-Video-MLX-Blueprint) reports about 160 seconds and 48 GB at 960×576 for 145 frames. Its 1280×704 result peaks around 64 GB, leaving no practical margin on this machine. Do not use that timing as a 64 GB forecast.
- **Wan 2.2.** [MLX-Video](https://github.com/Blaizzy/mlx-video) lists both image-conditioned variants. A [different 64 GB Mac, an M3 Max](https://www.rotecodefraktion.de/en/blog/lokale-ki-video-wan-mac/), reached 56.4 GB peak on the 5B workflow. Model size alone does not establish speed. The A14B implementation has not been shown here to fit comfortably at the target duration.
- **Terms.** The [H3 community license](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE) excludes the US, EU, UK and South Korea and addresses use of outputs there. [MiniMax's FAQ](https://design.minimax.io/h3) separately describes worldwide paid API availability. Check the grant covering the deployment and distribution. No user location or separate grant was assumed. [LTX 2.3](https://github.com/Lightricks/LTX-2/blob/main/LICENSE-2) and [2.5](https://github.com/Lightricks/LTX-2/blob/main/LICENSE-2_x) have distinct community terms with a $10 million revenue threshold for commercial licensing. [Wan 2.2](https://github.com/Wan-Video/Wan2.2) publishes Apache 2.0 weights.

## What remains unranked

The separate [OpenRouter catalog](https://openrouter.ai/api/v1/videos/models)
snapshot under `hearth_h3/models.md` lists 31 first-frame routes, including 23
advertising a 15-second option. That is a discovery list. It contains multiple
tiers of the same family, with no evidence that all are good at object handling.

| Deployment | Option | What would make it worth testing |
| --- | --- | --- |
| Hosted only in this review | [HappyWan Prime](https://openrouter.ai/alibaba/happywan-prime), [Wan 3.0 Prime](https://openrouter.ai/alibaba/wan-3.0-prime) | Measure whether the speed premium reduces turnaround while preserving props. Neither inherits the base model's results. |
| Hosted only in this review | [FLUX 3.1 Video](https://openrouter.ai/black-forest-labs/flux-3-1-video), [Seedance 2.5](https://openrouter.ai/bytedance/seedance-2.5) | Multi-reference and longer-shot options if a door crossing or a second person exposes identity drift. No retained footage. |
| Local research candidates | [SkyReels V2](https://github.com/SkyworkAI/SkyReels-V2), [LongCat-Video](https://github.com/meituan-longcat/LongCat-Video) | Long-shot generation and continuation. SkyReels documents 377 frames for about 15 s. LongCat's [Mac discussion](https://github.com/meituan-longcat/LongCat-Video/issues/52) distinguishes the avatar port. Neither has a verified general-action workflow here on this Mac. |
| Local research candidates | [FramePack](https://github.com/lllyasviel/FramePack), [HunyuanVideo 1.5](https://github.com/Tencent-Hunyuan/HunyuanVideo-1.5), [Lance](https://github.com/bytedance/Lance) | The first two official paths target NVIDIA. FramePack had one recorded submission and no retained clip. Hunyuan has [regional limits](https://github.com/Tencent-Hunyuan/HunyuanVideo-1.5/blob/main/LICENSE). Lance lists at most 121 frames, about 10 s at its 12 fps training rate. No Mac performance claim. |

## Evidence and limits

I checked the recorded hashes of all 64 source videos against the local files,
probed streams and examined sampled frames. A separate reader checked frame
sheets without the previous verdict. This was an editorial review, not a
blinded audience study. No continuous human screening of every frame is
claimed. The Mac, licensing, hosted catalog, ledger and alternative-model
reviews were independent research assignments.

| Test | Retained / recorded | What it can establish |
| --- | ---: | --- |
| Woods, dark lake, fog supper | 24 / 24 | Eight variants on three illustrations, plus separate camera-motion controls excluded from the count. Normalized five-second samples for comparisons, full sources in the player. H3 Max alone returned audio in this set. |
| Earlier hearth | 6 / 6 | Two single generations and two Veo pairs, with native audio and different art. Matching an end frame or chaining clips changes the task. |
| Five-shot staging | 23 / 26 | Independently animated starting images. Both Wan 2.2 strikes and the FramePack request were last recorded in queue. The assembly substitutes a still at 7.77–10.80 s in both Wan cuts. No inference about moderation or final billing follows. |
| Matched hearth and follow-ups | 11 / 12 | Nine uninterrupted requests with footage, two directed takes and one rejected submission. This is the strongest evidence for the target scene. No claims about longer episodes or a general model win rate. |

Of the 64 completed requests, 44 reported $27.51123 combined. For the other
20 the stored short-shot estimates and long-shot list rates add about $13.98.
Together that is **about $41.49 across completed video generations**, excluding
unresolved submissions, art, narration, effects, subscriptions and local
compute. The three queued submissions carry a further $0.78 in estimates
($0.18, $0.20 and $0.40). Their final status and charges are unknown. The earlier short-shot holds are rough estimates. This is not a
reconciled bill. No new charges were incurred in this review.

Within this comparison, the missing test is a new spatial challenge. A person carrying a
recognizable object through a doorway into different light tests identity,
occlusion and screen direction at once. If producing the next scene now,
start with Flash, keep HappyWan as the longer hosted alternative, and use
H3 for the local comparison wherever permitted. Compare one continuous
action at a common duration before paying for a longer shot.
