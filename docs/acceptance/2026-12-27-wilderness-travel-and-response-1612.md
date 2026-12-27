---
owner: lead
status: historical
kind: measurement
date: '2026-12-27'
scope: 'Travel, request size and independent substep readings in the sealed Wilderness Benchmark (#1612, #164)'
---

# Why the last stretch of travel took so long

## At a glance

After a warning interrupted auto-move, the last **43 min 20 s** of
scored Resume play advanced the game clock by **23 min 38 s**. Almost
every input changed the picture. The survivor had reasons to change
course, but checking one tile at a time also meant waiting for another
response. Foreground requests took 90.1% of that stretch.

Investigate the bytes in those requests first. After all 53 context
cuts the next three responses had a lower median duration than the
previous three. Most of the difference appeared before the first
response chunk. Neither the cause nor a safe saving is established.
The five opening map waits together occupied less than half a percent
of the combined observation window. They cannot explain the shortfall.

Keep the [five verdicts and seven cadence measures](2026-12-27-wilderness-benchmark-1589.md#cadence-and-timing)
from #1589. No new play, timing probe, billing lookup or paid comparison.
The observed action batches still do not qualify a useful-decision rate.

## Following the return trip

The split is retrospective. Resume operation 822 (capture 44912) shows
a hostile-detection announcement and asks whether to cancel auto-move.
The message log also records a prior interruption and sounds to the
northeast. The player stopped at 823, replotted west and cancelled again
at 828 before moving manually. The warning gives a reason to reassess.
It does not identify a shooter, establish an optimal detour or explain
every later step. The later interval includes road travel too.

| Resume interval | Through warning | After warning |
| --- | ---: | ---: |
| Operations · requests | 7–822 · 8–911 | 823–1261 · 912–1367 |
| Wall seconds · response seconds | 4,568.501 · 3,920.527 | 2,599.509 · 2,342.329 |
| Readable endpoint clock change | 6 h 07 min 39 s | 23 min 38 s |
| Changed captures / input batches | 791/816 | 435/439 |
| Batches starting with unmodified `x` | 13 | 68 |
| Requested wait seconds inside inputs | 208.5 | 2.8 |
| Median image parts · median request MB | 34 · 3.48 | 28 · 7.92 |

The split leaves 46 ms between requests. Use the clock at 7, 822 and
1261. The late stretch accounts for 36.3% of Resume wall time but 6.0%
of its game time. The 68 batches starting with the look command took
389.287 s from request to return, including 358.828 s in response.
That is 15.0% of the late stretch. This counts the whole batch, including
other keys, and misses inspections begun differently. Every one ended
in a UI observation. It measures exposure, without pricing the value
of the information or assuming those checks could be deleted.

- At 1152–1156 the player examined different tiles. The birch blocked
  passage, the rubble showed move cost 400 (57758), and a subsequent
  obstacle was a hickory (57800), despite the next intent naming a pine.
  The player moved around them. Operation 1154 returned a movement
  observation after 4.165 s, presented at 3.756 s from request start.
- The firefighter zombie was 55 tiles north at 1210. Safe mode stopped
  the first retreat attempt. At 1215 (60324) the range was 57, it was
  slower and could not see the survivor. Rechecking after moving gave
  new information. The next four batches already included 46 Down
  presses in 31.618 s. The captures cannot certify each individual step.
  A blanket instruction to move farther per decision would ignore both
  the existing batching and the interruptions.
- The opposite extreme was opening 531–533. Making the quarterstaff
  spanned 5,151 game seconds in 11.763 s between tool returns. Across
  both sittings just 19 adjacent readable clock pairs jumping at least
  300 game seconds covered 16,943 of 34,924 game seconds (48.5%) in
  146.686 s between returns. Intervening unreadable frames belong to
  that interval. These are clock jumps, not an activity classifier.
  Extrapolating a travel speed or optimizing for game time alone would
  reward long crafts and obscure survival decisions.

## Where the response time went

The selected windows reproduce the [original timing](2026-12-27-wilderness-benchmark-1589.md#cadence-and-timing).
Each row partitions wall seconds. The first three columns together
measure foreground response time. The first chunk may contain no usable
answer. There is no independent upload, queue or inference clock.

| Sitting | To first chunk | Rest of stream through completion | No chunk | Tool execution | Other |
| --- | ---: | ---: | ---: | ---: | ---: |
| Opening | 3,774.539 | 1,014.993 | 20.040 | 591.798 | 46.679 |
| Resume | 4,942.575 | 1,310.254 | 10.027 | 845.017 | 60.183 |

Time to first chunk alone took 69.1% of combined wall time. Keep all
attempts. Opening 353 and 801 and Resume 603 had no chunk. Opening
429 failed after a chunk. The longest response was 20.248 s at Resume
1187. The two adjacent responses took 5.957 and 5.866 s, despite
similar bodies (9.76, 10.09 and 10.42 MB in order). Bytes alone are
insufficient to predict an individual delay.

### What changed across a cut

At each applied cut compare three attempts immediately before it with
three starting at its request. Take each side's median, then the median
of the paired changes. Reductions below are positive. The windows were
chosen after inspection. Cuts follow context pressure and change the
information available to the player. These are repeated observations
within one run, with no randomized intervention.

| Sitting | Cuts | Request MB removed | Image MB removed | Response reduction | To first chunk reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| Opening | 23 | 5.21 | 3.75 | 2.220 s | 2.191 s |
| Resume | 30 | 3.91 | 2.76 | 2.341 s | 1.913 s |

All 53 comparisons went down for each of these four quantities.
Medians of components need not add. Check the interpretation three ways.

- One request per side and five per side each gave 52/53 response
  reductions. Resume 124 went up 325 ms in the single-request comparison.
- Restrict to seven successive computer-input requests (three before,
  three after and the preceding input to measure spacing). All 36 pairs
  had shorter median responses and 35 had shorter median intervals
  between tool returns. This includes work between requests.
- Move the three-per-side boundary ten attempts earlier. Excluding one
  window containing an error leaves 20/52 faster, with median response
  increases of 270 and 251 ms. This comparison samples growing contexts.

Fewer pictures need not mean a smaller body. Among Resume computer
inputs carrying 30–39 image parts, median request size rose from
3.49 MB before the split (199) to 10.25 MB after (110). Median time to
first chunk rose from 3.002 to 5.209 s. The same direction held for
10–19, 20–29 and 40–49 parts. Scene detail, encoding, context content,
cache state, task and service conditions can all vary. Nothing here
measures a network throughput limit or justifies cutting earlier.

### Repeated across requests or duplicated inside one?

The [manifest reader](../../harness/evaluation/core/context.py) distinguishes
two very different opportunities. During late travel, **96.61%** of
image bytes matched an image in the immediately preceding request.
Only **0.99%** were second or subsequent copies inside a single request.
The historical view is sent again as the player takes another step.
Removing identical pictures inside one body would touch little of this
stretch, even if their place in the action history could be preserved.

| Requests | Image bytes, MB | Also in preceding request | Extra copies within request | Median bytes per image absent from preceding request |
| --- | ---: | ---: | ---: | ---: |
| Opening 19–1052 | 3,512.19 | 96.91% | 1.66% | 96,184 |
| Resume 8–911 | 2,228.31 | 97.50% | 5.53% | 72,962 |
| Resume 912–1367 | 2,678.66 | 96.61% | 0.99% | 242,872 |

The two percentages overlap. An image can recur after an absence, or
two sources can have identical bytes. This counts neither unique game
states nor provider cache misses. Even at the 11 late cut requests
87.47% of image bytes matched the preceding request. A cut shortens
the history while retaining many familiar frames.

## What two readers could reproduce

Two independent clean Codex Terra Medium readers saw the same five
selected sequences. Each saw one preceding PNG plus the actions, intent
and returned PNG for every batch. Both received all 38 images, including
unchanged ones. No elapsed telemetry, prior labels or diagnoses were
supplied. The waits in the actions and clocks on screen were visible.
Intervening plan calls were absent from the packet but included in timing.
The readers share a model. Agreement can include shared mistakes.

Before either read, assign one label per batch. P means visible advance
including an intermediate step, I a distinct check, C correction of an
obstacle or mistake, R avoidable repetition only when the answer was
already visible, the need unchanged and no changed state or pending
process plausible. Use U for mixed or unresolved evidence. Prefer C
for restoring course. Intent is a claim. Equal pixels alone cannot settle
the label. This applies the [earlier activity distinction](2026-12-26-visible-progress-1568.md)
at a smaller unit.

| Selection | Operations | Reader A | Reader B | Wall s | Response s |
| --- | --- | --- | --- | ---: | ---: |
| Forest | Resume 1152–1156 | IICIC | IICIC | 20.157 | 17.291 |
| Item filter | Resume 64–71 | UICICUUU | UICICUCU | 42.061 | 33.328 |
| Map | Opening 306–314 | UUUUUUUUI | UUUUUUUUI | 84.163 | 47.758 |
| Retreat | Resume 1210–1216 | IUCPPIP | IUCPPIP | 50.526 | 46.787 |
| Water | Resume 395–398 | PUPP | PUPP | 15.676 | 11.392 |

Of 33 batches, both gave 6 P, 8 I, 5 C and 13 U in common. Keep
Resume 70 unresolved (U versus C). Neither identified R. Agreement
on 32/33, much of it uncertainty, does not test recognition of an
avoidable repeat. No useful decisions per hour or latency target follows.

**Map.** The original loop spans 305–313. The paired window starts one
later to include recovery. The two pictures at 305 and 306 recur through
313. Five wait batches (309–313) requested 33 s and took 58.512 s,
including 23.667 s in response and 34.744 s in tools. The 33 s are
inside that total. No visible route completion. At 314 the cursor moved
onto a road (14023). The clocks at 302 and 315 were identical, then
advanced two seconds by 316. A stall notice and an actor's claim that
route calculation was busy cannot establish engine activity. The cursor
test worked when tried. Its earlier safety and benefit remain unknown.

**Filter.** Opening the filter at Resume 65 shows `potot` (1992).
The dialog advertises Ctrl+U to clear. Operation 66 sent it and text
`pot`. Reopening at 67 shows `pototpot` (2167). Five Backspaces at 68
and a wait at 69 returned the same PNG as 67. The zero-result lists
alone hide this failure. The receipts at 66 and 68 report emitted
events, including four for Ctrl+U and two per Backspace. The
[delivery contract](../contracts/computer-control.md) leaves application
effect unknown. Preserve this concrete mismatch without assigning it to
the player, adapter or game. At 70 the list is empty again. Applying the
edit and visibly correcting the filter are different claims.

**Water and continuity.** At 397 the player dropped the staff and
reached 18% crafting. At 398 a two-second wait ended at six hot clean
water portions (17191), presented at 4.968 s and returned at 5.358 s
from request start. The earlier opening water checks also occurred as
time advanced. At 946 the bottle still said it would be ready soon.
The opening final working state and Resume initial state match byte
for byte at revision 59. Revision 60 retained the house survey and
two parked items. At 61 the actor closed the survey and opened the
water project. This supports continuity of intent. It neither proves
a memory benefit nor exposes an independently actionable search failure.

## Reproduction and decision

One-off Python on macOS at `51be709e`, using the [sealed studies](2026-12-27-wilderness-benchmark-1589.md#reproduction-and-evidence)
only. Use the original two request ranges. Match the review joins to
actor-1 host results, immutable evaluator steps and retained source PNGs
by operation, sequence and digest. All 2,225 selected inputs matched.
Read the last working state from actor-1 and the subsequent updates
from Resume working-state commits. No raw media in Git.

- Pair request and completion by attempt ID, tool start and result by
  call ID. Include every call in opening 927 and Resume 827, 866 and
  867. Keeping only the last call undercounted tool time by 3 and
  14 ms respectively in the first calculation. Round wall endpoints
  to milliseconds before subtraction.
  Intervals were disjoint. Other is the residual. For each named span
  use the first input's request start through the last input's tool
  return. A single action latency starts at its own request. A presented
  timestamp describes the observation, not the first engine effect.
  Sum wait arguments separately. No selected input ended in evaluator
  loading or menu mode. UI and prompt observations still include menus.
- Within each sitting use consecutive non-null evaluator game times in
  sequence order. For the 300 s threshold, sum differences of endpoint
  clocks and of corresponding tool returns. The threshold describes
  large jumps only. Exclude setup, reload, straddling and finish as in
  #1589. Count the two sittings once.
- Use the [host](../../tools/player_host/host.mjs) events
  `request-start`, `response-first-chunk`, `response-complete` and
  `context-cut` with outcome `cut`. The cut precedes its request.
  Use `payload_bytes` for serialized body size, `image_bytes` for
  decoded image file bytes before base64, and decimal MB. These sizes
  count repeated context on each request. They do not measure traffic
  on the network. For the three-attempt timing comparisons require all
  six responses with a first chunk and no error. Varying width uses
  all attempts for total response duration.
- Run `replay_manifests` on each actor's `read_host` events from the
  beginning. Count sent image parts, excluding omitted indices. Check
  both count and bytes against every selected request. Weight each
  occurrence by its recorded bytes. Test membership of its wire SHA-256
  in the previous attempt, including across the selection boundaries
  within a sitting. Separately count every occurrence after the first
  of each hash within a body. Divide summed bytes by total image bytes.
  The last column takes the median over individual nonmatching parts.
- Recreate each letter sequence from the table, using the immediately
  preceding operation for context and the host's computer input
  arguments in order. The strings retain both readings without a
  forced consensus. No random sampling or independent ground truth.

Next, check the large late images against the
[current lossless encoding](../contracts/player-host.md) offline.
Measure remaining byte reduction against encode time and verify exact
pixel equality before proposing a live comparison. If little remains,
investigate whether the approved route can reuse an unchanged prefix
without changing the model's view. Preserve the exact
observations and action history for any equivalence claim. A smaller
body alone cannot demonstrate faster or better play. Keep #1607 deferred.
