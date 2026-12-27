---
owner: lead
status: historical
kind: measurement
date: '2026-12-27'
scope: 'Lossless request sizes and encoding time on sealed Wilderness images (#1615, #164)'
---

# Keep the current lossless encoder for Wilderness

## At a glance

Could higher WebP effort shrink player requests cheaply enough to pursue?
**No-go for methods 1 and 3.** On large late images, even the smaller
median penalty exceeded 41 ms per new encode. The limit was 10 ms.
One request shrank by 47%, while another grew under method 1.

Keep method 0 and the original PNG fallback. No implementation or owner
decision is needed. Both methods failed the timing screen. It cannot
tell us the overall size saving, whether play would speed up, or whether
the same history would survive live context cuts.

## What changed on the largest requests

[Travel after the interruption](2026-12-27-wilderness-travel-and-response-1612.md)
accounted for unusually large requests. The three largest recorded late
bodies had similar sizes. They responded very differently to more effort.

| Resume request | Sent images | Recorded bytes | Method 1 projected bytes (change) | Method 3 projected bytes (change) |
| --- | ---: | ---: | ---: | ---: |
| 1247 | 48 | 16,143,580 | 16,213,507 (+0.43%) | 14,594,697 (−9.59%) |
| 1083 | 51 | 15,900,973 | 10,675,486 (−32.86%) | 10,084,409 (−36.58%) |
| 1034 | 45 | 15,847,771 | 8,569,544 (−45.93%) | 8,335,691 (−47.40%) |

All three method-0 reconstructions matched. No tested projection exceeded
20 MiB. For each sent slot, change only its URL length in the logged
`request-start.payload_bytes`. A file of *n* bytes needs
`4 × ceil(n / 3)` base64 characters plus 22 for PNG or 23 for WebP.
The rest of the serialized body stays fixed. We did not independently
serialize or transmit a candidate request. The host counts the serialized
body it sends to the broker. This includes three pre-dispatch refusals
(opening 353 and 801, Resume 603). A sent slot here means inclusion
in that body. Its size alone says nothing about provider receipt or traffic.

The [helper](../../tools/player_host/image_wire.py) compares each WebP
with the original PNG. A fallback can therefore cost more than the
current WebP. Across the union of the stress set and the three bodies
(161 distinct PNG digests), methods 0, 1 and 3 returned PNG 0, 44 and 7
times respectively. Methods 1 and 3 grew 51 and 44 individual URLs
relative to method 0. The helper returns no reason for fallback.

## The foreground cost on large images

The 48 largest distinct images sent late were 270,096–300,274 bytes
each under method 0. They appeared 1,530 times, with 48 inferred cache
misses. Each row reports **median / p95 milliseconds per encode**.
The last two columns use paired differences on the same input.

| Pass | Method 0 | Method 1 | Method 3 | Added by 1 | Added by 3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rotating | 32.52 / 36.40 | 74.93 / 175.87 | 91.22 / 99.16 | 42.44 / 142.40 | 58.04 / 69.05 |
| Reversed | 30.41 / 33.66 | 72.46 / 176.52 | 87.37 / 99.58 | 41.60 / 145.92 | 57.16 / 67.37 |

Every paired increase exceeded even the 25 ms tail allowance. Method 3
had individual increases above 250 ms in both passes. Neither method
qualified for the whole-window size test. The three bodies alone cannot
decide its 10% threshold. Other effort levels and adaptive choices remain
untested.

We used `perf_counter_ns` around the production Python function including
PNG validation, decoding, encoding, size comparison and its own WebP
decode and equality check when smaller. The second independent decode
and pixel comparison ran outside the timer. The two passes show local
variation on one machine. The stress set concentrates large frames and
does not estimate typical play. The [earlier study](2026-12-12-attempt-4-visual-compaction-and-transcoding-benchmark-1328.md#wire-transcoding)
timed a different operation against a PNG baseline.

## What the sealed requests contained

Use the [Wilderness Benchmark](2026-12-27-wilderness-benchmark-1589.md#reproduction-and-evidence)
windows. Resume request 911 includes the warning at operation 822.
Image bytes count the selected files before base64.
A miss means a fresh local encoding attempt, including fallback.

| Requests inclusive | Bodies | Sent slots | Image bytes | Recorded body bytes | Misses | Cuts | Retries |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Opening 19–1052 | 1,034 | 32,174 | 3,512,187,413 | 4,934,067,906 | 943 | 23 | 3 |
| Resume 8–911 | 904 | 30,501 | 2,228,313,273 | 3,237,461,983 | 779 | 19 | 1 |
| Resume 912–1367 | 456 | 12,793 | 2,678,663,664 | 3,671,695,816 | 433 | 11 | 0 |

Across 2,394 attempts, 8,419,164,350 image bytes became 11,225,652,660
base64 bytes and 11,227,386,635 URL bytes within 11,843,225,705 recorded
body bytes. By interval, 96.91%, 97.50% and 96.61% of image bytes matched
a wire digest in the preceding attempt. Extra copies within a body were
1.66%, 5.53% and 0.99%. These overlapping measures reproduce #1612.

The [host](../../tools/player_host/host.mjs) warms the actor cache before
a cut and prunes it to surviving canonical history. Count eligible PNG
hashes absent from the preceding active set, retaining omitted slots
and seeding from the unscored prefix. The newest batch survives.
This gives one miss on 2,155 attempts and none on 239, including request 1034.
These are inferred from history. No provider cache behavior is assumed.
There were 500 omitted slot occurrences, including 420 carried over.
At opening 629 and Resume 69, 114 and 158, each new omission block
took 60 images down to 40 under the 59-image limit and 20-image stride.
No recorded cut event in either window listed `wire_bytes` as a trigger.
Each of the four retries kept its preceding body hash and had zero
inferred misses.

All 2,242 referenced source files matched their seals and attribution.
Method 0 reproduced all 2,166 distinct wire hashes, file lengths and
formats, including 46 PNG fallbacks. Dimensions and all RGBA bytes matched
for every chosen output. The baseline had 304 distinct images with
zero-alpha pixels. Seven of the 161 comparison images had them, none
in the timed 48. The existing fixture separately checked nonzero RGB
under zero alpha.

## What would require a new decision

A different codec or evidence that clears the budgets could reopen #164's
encoding question. A future integration would have to compare actual
ordered observations and markers under the [dynamic cut rules](../contracts/player-host.md#coverage-gated-context-cut).
A new byte-driven omission or a host projection reaching 85% of the
body ceiling arms byte pressure.
The byte target is at most 70% with no byte eviction. A covered cut
resets holds. An uncovered cut keeps holds on surviving slots. Smaller
URLs can therefore change what the player sees even with identical pixels.
Check the host's projection margin and serialized cap, cache pruning,
fallback, original source recall and live spectator parity together.
Nothing here changes the host or establishes a transport bottleneck.

## Reproduction

On Apple M4 Max, macOS 27.2.1 arm64, Python 3.14.10, Pillow 13.0.0,
libwebp 1.6.0, use the [private study manifest](../../data/evidence/wilderness-lossless-1615.sha256).
The original four #1589 studies passed full verification. The derived
study contains the one-off scripts, input joins and measurements.
Run `.venv/bin/python .runtime/evidence/wilderness-lossless-1615/summary.py`
from the repository root to check the tables without re-encoding.

- To reproduce from source, copy the three measurement scripts
  `replay.py`, `baseline.py`, `compare.py` into empty project scratch.
  Run in that order with `PYTHONPATH=.` and the project Python.
  Use [read_run_traces and decode_projection](../../tools/eviction_prefix_replay.py)
  with the [manifest delta reader](../../harness/evaluation/core/context.py).
  Re-render each attributed batch and compare positions, held markers,
  sent counts and bytes against the logical projection and attempt.
  The initial reader stopped on a missing structured result before
  producing a replay. Four Resume source reads use JSON in text instead.
  Correcting that join produced the single shared replay.
- `baseline.jsonl` pairs original digest and zero-alpha count.
  `measured.jsonl` holds source digest, method, block, elapsed ns, output
  digest, file bytes and WebP flag. Blocks −1, 0, 1 and 2 are warm-up,
  rotating, reversed and additional body inputs respectively. Only 0 and
  1 decide time. The in-memory function copies change only `method=0`.
  Synthetic boundary, null and over-limit cases passed. Existing host
  context-cut and context-projection suites passed 86 tests. No live
  provider, game, native timing or billing check ran.

## Frozen decision rule

Committed before comparison in `9fb4f647`. SHA-256 of the text below
including the final newline is
`7a7dae14faf701a91641792254bed8cd1ba5b70bbb7a4896bfa622f9c2de6f98`.

```text
Offline decision for #1615, 27 December 2026
Base a84eac755956da45a77374d0de04e618cdfba227. One development lineage,
no holdout or population inference. Use the tracked #1589 seals at base,
actor-1 opening 19–1052 and Resume 8–911, 912–1367, inclusive. Verify
the seals and replay each manifest chain from its origin once. Require
part, attribution, omission, image count and length agreement, original
source hashes and exact method-0 wire reproduction. Preserve every attempt,
action, marker, cut and non-image byte. Stop on unresolved disagreement.

Vary only Pillow lossless exact WebP method from 0 to 1 (adjacent effort)
or 3 (middle effort). Use the installed production helper with the same
smaller-URL test, decoded RGBA verification and original PNG fallback.
Independently check returned dimensions and every RGBA byte including hidden
RGB. Fail on drift or a projected body over 20 MiB. Replace each sent
data URL length including MIME and padded base64 in recorded payload_bytes.
Repeated sends count in full. Charge helper time only on actor PNG digest
misses, including fallback, with active history pruning. Keep timing apart
from file reads, independent checks, process, IPC and SDK costs.

Screen the 48 distinct original digests with the largest sent file sizes
in late Resume (tie by ascending digest). This deliberately stresses the
slow end of foreground work. Also project the three largest late bodies
(tie by earlier attempt). Warm the codec, then time the whole helper on
each stress input twice, rotating order 0,1,3 by input and reversing for
the second block. Use monotonic elapsed time and paired candidate minus
0 per input. Require median <=10 ms and nearest-rank p95 <=25 ms in
BOTH blocks. Relative to #164's aspirational two seconds, reserve at most
0.5% typical and 1.25% tail per fresh image for extra local work. Multiple
misses can compound. These are engineering budgets, not predicted savings.
Drop failing methods. If none remain, stop after this screen and full
baseline checks.

For survivors, extend projections and one paired timing pass to remaining
digests. Require the same time bounds on misses in each interval (use
first stress pass where repeated). Require >=10% reduction in total body
bytes overall AND late, and no interval total growth. A tenth removes
roughly 0.8 MB at #1612's typical late scale, large enough to investigate
given unmeasured transport benefit and the risk of changing cut timing.
Show paired regressions and peaks. Prefer lower worst p95 if both pass.
Check decision arithmetic on null, boundary and failing synthetic cases.
A pass warrants separate integration testing only. No changes to play.
```
