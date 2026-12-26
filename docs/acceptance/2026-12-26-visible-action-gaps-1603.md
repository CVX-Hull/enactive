---
owner: lead
status: historical
kind: measurement
date: '2026-12-26'
scope: 'Foreground response and tool time between successive input captures in both exposed #1558 sittings (#1603)'
---

# Where time went between visible actions

## At a glance

Foreground responses occupied **85.7%** of the time between input captures.
The longest gap was 34.178 seconds, including two failed attempts. The next
longest involved five responses around memory and planning. Removing those
turns would risk losing information. Neither gap establishes a safe model
speedup.

A smaller delay is worth isolating. The native observation at the end of
each completed input took a median 389 ms from send to receipt. The bridge
queues the image after its normal send opportunity. Test sending the queued
receipt earlier on a fixture before changing live behavior. Even eliminating
the **entire** observation exchange would touch only 8.2% of measured gap
time. The avoidable part is unknown.

## Two ways to count the same time

[Wilderness clean reload](2026-12-26-cdda-wilderness-clean-reload-campaign-1558.md#4-sealed-private-evidence-manifests)
supplies both sessions. A one-off script used millisecond wall times and
[run ledger](../../data/evaluation/runs.jsonl) admissions. The first
two rows cover the whole admission, including startup and exit. The next
two start and end at the first and last completed input captures in each
sitting. Never add the two sets.

| Scope | Attempts or gaps | Elapsed | Response | Tools | Other |
| --- | ---: | ---: | ---: | ---: | ---: |
| S01 receipt | 537 attempts | 2,804.403 | 2,363.284 | 417.507 | 23.612 |
| S02 receipt | 675 attempts | 3,516.252 | 3,049.173 | 436.309 | 30.770 |
| S01 captures | 499 gaps | 2,782.173 | 2,344.512 | 416.365 | 21.296 |
| S02 captures | 579 gaps | 3,496.381 | 3,033.432 | 435.365 | 27.584 |
| Captures combined | 1,078 gaps | 6,278.554 | 5,377.944 | 851.730 | 48.880 |

The median gap was 5.1625 s and nearest-rank p95 was 10.603 s. The 69 gaps
of at least 10 s held 877.455 s of response wait in 958.958 s. Across
the eight [selected examples](2026-12-26-visible-progress-1568.md#where-the-activity-and-its-timing-diverge)
from these sittings (B, D, E, F, H, K, M, N), the original first-request
to last-return window gives 197.561 s of wait in 219.643 s. Those examples
overlap the admissions and select activities. They cannot estimate prevalence.

## What happened inside individual gaps

Requests run from the one producing the earlier input to the one producing
the next. Time in seconds. Observe is the portion of Tools spent in the
native observation exchange. It often belongs to the *earlier* input because
its image was already presented when the receipt was sent.

| Sitting and case | Input sequence | Capture IDs | Requests | Gap | Response | Tools | Of which observe | Other |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| S02 longest | 285–286 | 10361–10367 | 324–328 | 34.178 | 30.925 | 0.466 | 0.328 | 2.787 |
| S02 planning | 457–458 | 16415–16876 | 527–532 | 29.415 | 28.784 | 0.426 | 0.334 | 0.205 |
| S01 longest tool time | 189–190 | 6849–6902 | 197–198 | 12.448 | 3.157 | 9.281 | 0.366 | 0.010 |
| S02 lower median | 280–281 | 10118–10161 | 319–320 | 5.162 | 4.501 | 0.617 | 0.376 | 0.044 |
| S01 fuel placement (E) | 74–75 | 1534–1539 | 77–78 | 3.935 | 3.456 | 0.448 | 0.345 | 0.031 |

- S02 request 325 took 6.630 s before a knowledge read. Attempts 326
  and 327 ended in broker refusals after 10.029 and 10.027 s.
  [TLS deadlines before dispatch](2026-12-26-wilderness-clean-reload-diagnosis-445.md)
  explain those waits. Neither request reached the model. Request 328 took
  4.239 s. The remaining 2.787 s outside tools and responses includes
  retry delays. The longest individual response interval was elsewhere,
  S02 request 165 at 11.651 s (S01 maximum 9.136 s at 339).
- S02 requests 528–532 involved four queries, a read, a plan update and
  an input. The trace cannot show that any intervening answer was dispensable.
- S01 operation 190 spent 8.885 s between sending its first input and
  receiving that receipt. No explicit wait was requested there. Native
  polling, game work and transport cannot be separated. Requested waits
  across both sittings totalled 90.5 s. These are instructions inside tools,
  not an additional measured duration.

## Reproduction and limits

On source `f55fe147`, check the files used against the tracked SHA-256 lists
for the two sittings and evaluators. Read SQLite with `immutable=1`. In each
actor-1 `host.jsonl`, pair request-start with response-complete by attempt
and tool-start with tool-result by request and call ID. All pairs closed.
There were 537 and 673 logical requests. Count both extra S02 attempts.
Keep server, reasoning and transport together. Clip intervals to each window,
count their union once (no observed overlaps), and assign the remainder to
Other. Round epoch endpoints to milliseconds before subtraction. Wall minus
host monotonic time varied by under 10 ms per sitting. Never subtract
monotonic clocks from separate processes.

Join completed computer inputs by session, sequence, operation ID, actor,
kind, source and PNG digest to evaluator steps and retained images. All
500 and 580 matched. Exclude opening observations and the two unknown
final inputs (S01 request 535 and S02 request 673). Their host intervals
remain in receipt totals. Use `source.presented_ms` in sequence order,
without crossing sessions. Five captures predated their own tool start,
including two reused captures (S01 18416 and S02 2452) with zero gaps.
Keep those zeros. A presentation can reflect earlier pixels. This measures
spacing of returned observations, not display latency or useful progress.

Join `session.sqlite3` native intents to those operations by sequence,
operation and receipt ID. Match observation source IDs. For all 1,080
observations the send-start to receipt-received intervals were disjoint.
Clipping them to the capture windows yields 248.320 and 267.269 s within
tools. The median uses the full intervals. They include polling, encoding,
queueing and transfer. None of those parts is separately timed.

## What to test

In the [bridge](../../harness/computer/native/bridge.mm), `poll` pumps
before the observe branch, then `finish` queues the captured PNG and
returns. A later pump sends it. Compare the current fixture against one
bounded nonblocking send opportunity after queueing, preserving receive-first
Pause priority and the shared 256 KiB and eight incoming packet bounds
per pump. Do not reset either budget to enable an extra send. Replay
identical frames and inputs with a blocked reader. Also inject Pause
or EOF during encoding before the first image byte. Witness the native
fence at that boundary. Require identical PNG bytes, original presentation
timestamps, geometry, source association, receipt order and custody outcomes.
Reject on information loss, delayed fencing or no repeatable latency reduction.
The 0.376 s median-case exposure includes unavoidable work. A fixture gain
alone would establish neither live benefit nor permission to change play.
