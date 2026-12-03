---
owner: lead
status: historical
kind: measurement
date: '2026-12-02'
scope: '$0 offline replay of sealed #1128 and #1084 foreground manifests, observed prefix-break cache behavior, and trace-calibrated fixed-cut billing for #1140'
---

# Image eviction and cached-prefix replay (#1140)

## At a glance

- **#1128:** 19 image-eviction responses wrote 657,473 cache tokens and incurred $0.82184125 in configured cache-write charges. The 16 responses above 30,000 cache-write tokens account for $0.71883250, matching the [Wave 2 comparative deep dive](2026-12-02-wave2-behavioral-comparative-deep-dive.md#large-rewrite-cachewrite-30000-association).
- **#1084:** 18 image-eviction responses wrote 616,635 cache tokens and incurred $0.77079375 in configured cache-write charges. The 14 responses above 30,000 tokens account for $0.63566000.
- **Prefix break:** The first change in all 37 requests was a `tool_result_text` part whose image-omission marker added 425–433 bytes. The earliest break was at zero-based part 3. All 37 requests converted 20 previously sent images to omission markers.
- **Cache behavior.** On all 62 sealed prefix breaks, including eight evictions that reused 64–129 parts, cache reads fell to the system-prompt floor of 7,223 tokens in #1128 and 5,210 in #1084. All 1,445 pure appends read exactly the preceding request's cache reads plus cache writes within the same actor. Moving an eviction break deeper with head pinning saved $0.00 to the cent in both campaigns.
- **No-Go. Keep the 39-image cap and 20-image stride.** Cut-aligned saved 3.64192% and 11.08265% in the fixed-cut replay and exceeded the frozen cap on 269 and 250 requests. The 25-image and 39-image strides saved spend within the cap while reducing recent-frame retention and tightening the covered-cut image target.

[Issue #1140](https://github.com/CVX-Hull/enactive/issues/1140) · [Parent #387](https://github.com/CVX-Hull/enactive/issues/387) · [Player-host telemetry](../contracts/player-host-telemetry.md#context-manifest)

## Reproduction

Both commands ran from the worktree and emitted JSON to stdout. The run-level summaries
supply the admission rows, the pooled summaries supply the campaign rows, and
`billing_calibrations` supplies the fitted rates and cache-law counts.
`actor_breakdown.*.requests` supplies the per-request counts, prefix details, and
reflection and cut joins. Historical parser admission for player-host/13 uses the
repository's sealed-session index.

```bash
evidence="$(git rev-parse --path-format=absolute --git-common-dir)/../.runtime/evidence"
project_python="$(git rev-parse --path-format=absolute --git-common-dir)/../.venv/bin/python"
"$project_python" tools/eviction_prefix_replay.py --details "$evidence"/wave2-validation-1128-admission-{01,02,03}/run
"$project_python" tools/eviction_prefix_replay.py --details "$evidence"/post-wave-s2-validation-1084-admission-{01,02}/run
```

The source inputs were each actor's `host.jsonl` and frozen route. The replay used
the manifest delta chain and checked image counts, image bytes, and omission
provenance against the recorded projection and request-start rows. It matched the
recorded order and digest of every manifest part for 1,515 foreground attempts across
eight actors. The baseline matched `cacheRead`, `cacheWrite`, and uncached `input`
on every attempt, with $0.00000000 in savings in each campaign. The host tool-result
events provided the text and image placement needed to reproduce the serialization
of changed tool results. The replay read the
seals in place and spent $0.

[#1128 seals A01](../../data/evidence/wave2-validation-1128-admission-01.sha256) · [A02](../../data/evidence/wave2-validation-1128-admission-02.sha256) · [A03](../../data/evidence/wave2-validation-1128-admission-03.sha256) · [#1084 seals A01](../../data/evidence/post-wave-s2-validation-1084-admission-01.sha256) · [A02](../../data/evidence/post-wave-s2-validation-1084-admission-02.sha256) · [Replay tool](../../tools/eviction_prefix_replay.py)

## Sealed observations

An eviction is a new omission in the manifest, checked against the previous manifest's
sent and omitted image identities. An applied cut changes the message prefix and
usually removes images from the manifest entirely. A held cut leaves those parts in
place. Applied cuts, intervening reflection commits, reflection traffic, and delivered
knowledge updates are recorded separately. A retry carries forward the same parts
under a new attempt ID.

| Campaign / admission | Foreground attempts | Evictions | Applied cuts | Cache-write tokens on evictions | Uncached input on evictions | Cache-write charge | Reported eviction-response spend | Settled player + reflection |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| #1128 A01 | 403 | 14 | 6 | 480,279 | 42 | $0.60034875 | $0.61698185 | $2.37752260 |
| #1128 A02 | 195 | 5 | 3 | 177,194 | 15 | $0.22149250 | $0.22796825 | $1.38329010 |
| #1128 A03 | 43 | 0 | 0 | 0 | 0 | $0.00000000 | $0.00000000 | $0.20025265 |
| **#1128 total** | **641** | **19** | **9** | **657,473** | **57** | **$0.82184125** | **$0.84495010** | **$3.96106535** |
| #1084 A01 | 347 | 8 | 6 | 252,350 | 24 | $0.31543750 | $0.32066050 | $1.59959205 |
| #1084 A02 | 527 | 10 | 10 | 364,285 | 30 | $0.45535625 | $0.46543125 | $2.63145805 |
| **#1084 total** | **874** | **18** | **16** | **616,635** | **54** | **$0.77079375** | **$0.78609175** | **$4.23105010** |

A01 of #1128 includes 11 evictions in actor 001 and three in actor 002. A02 of
#1084 includes six in actor 001 and four in actor 002. Both campaigns had full usage
on foreground attempts and zero unpriced responses. Per-response reported charges
reconciled against cumulative `spent_usd` and actor settlement.

The deep dive's threshold excludes three #1128 and four #1084 eviction responses.
The 16 large #1128 player rewrites wrote 575,066 tokens and accounted for
$0.73937390 in reported response spend. The separate 30,381-token A03 reflection
adds $0.04175905, reproducing the deep dive's $0.78113295 for all 17 large
responses. The 14 large #1084 player rewrites wrote 508,528 tokens and accounted
for $0.64852400 in reported response spend.

### First changed part and timing

| Campaign | First changed part index (count) | Previous-role and kind |
| --- | --- | --- |
| #1128 | 3 (3), 4 (9), 64 (4), 66 (1), 68 (1), 129 (1) | `tool` / `tool_result_text` |
| #1084 | 3 (3), 4 (12), 5 (1), 8 (1), 66 (1) | `tool` / `tool_result_text` |

At #1128 A01/001 `request-44`, the first three of the previous 158 parts were
reused. Part 3 grew from 132 to 557 bytes. The 20 changed frames represented
917,790 decoded bytes. At #1084 A01/001 `request-41`, the same part broke after
three of 158 parts, also from 132 to 557 bytes, with 1,413,654 decoded bytes
evicted. At #1128 A01/002 `request-86`, eviction started at part 129 of 291
because the first two blocks already carried their omission markers.

All 28 prefix breaks in #1128 (19 evictions, nine cuts) read 7,223 cached tokens.
All 34 in #1084 (18 evictions, 16 cuts) read 5,210. This held at each of the eight
multi-block eviction boundaries at parts 64, 66, 68, and 129. The unchanged
conversation parts before those boundaries contributed zero cache-read tokens.

No eviction coincided with an applied or held cut, intervening reflection commit,
or delivered knowledge update in either campaign. Three #1128 eviction requests
went out with a reflection still in flight. Their manifest breaks came from the
image projection. Shared-provider cache effects from concurrent reflection traffic
could contribute to billing. The 25 applied cuts were covered best-effort cuts
with both `high_mark` and `image_peak` armed. For example, #1128 A02/001
evicted images at `request-165` and applied a cut at `request-166`.

### Dollar attribution

Both routes recorded $1.25 per million cache-write tokens, $1.00 per million
uncached input tokens, and $0.05 per million cache-read tokens, with matching
rates on both endpoints. The table's cache-write charge uses the actual
`cacheWrite` token count and the configured rate. With the same tokens priced at
the cache-read rate, the incremental input premium was $0.78902175 on 657,530
fresh prompt tokens for #1128 and $0.74001330 on 616,689 for #1084. This comparison
prices every fresh token, including normal new-tail tokens.

The replay also priced the excess fresh tokens against the most recent same-actor,
same-endpoint append with a cache hit and the same protected image count. This
comparison removes the warm request's write and uncached-input premium. All 37
evictions had a warm reference. The resulting estimates were 640,009 excess fresh
tokens and $0.76801080 for #1128, and 597,847 tokens and $0.71741640 for #1084.
Those differences follow exactly from the recorded counts and rates. The provider
reports aggregate buckets, so the causal token count at the precise part boundary
and the price of a never-sent identical request without eviction remain unknown.

## Counterfactual projections

The baseline capped sent images at 39 and omitted the oldest images in blocks of
20. The newest tool batch was protected. All variants kept that protection and
the recorded foreground outcomes, reflection spend, coverage deliveries, and
applied cuts. A changed policy could change when the host arms a cut, whether
coverage can meet the targets, when a reflection starts, or how the player acts.

The replay pooled priced foreground attempts with the same frozen model and
system prompt in each command. Text bytes per token is the median ratio of
additional manifest UTF-8 text bytes to additional billed prompt tokens on
zero-image appends. Tokens per image is the median of the one-image append token
delta after subtracting the fitted text cost. Each rate is rounded to six decimal
places. The system-prompt cache floor comes from the recorded prefix breaks.

| Campaign | Tokens per image (one-image appends) | Text bytes per token (zero-image appends) | System-prompt cache floor (matching breaks) | Appends matching cache rule |
| --- | ---: | ---: | ---: | ---: |
| #1128 | 740.045517 (551) | 3.695594 (58) | 7,223 (28/28) | 609/609 |
| #1084 | 739.749127 (759) | 3.769063 (76) | 5,210 (34/34) | 836/836 |

For each variant, the replay applied the fitted image and text deltas to the
recorded total prompt tokens, rounded the combined delta once, and kept the
estimate at or above the system-prompt floor. Each actor's opening request used
the recorded cache reads. Subsequent appends reused the candidate's previous
cache reads plus writes, capped at its estimated prompt size. Prefix breaks
read the system-prompt floor. The replay kept the recorded uncached count where
it fit and allocated the remaining tokens to cache writes. It priced each
bucket at the recorded route rate. Percent savings use actual player-plus-reflection
spend. The fitted rates approximate provider tokenization on the fixed tape.

| Campaign | Policy (peak / block / pinned oldest) | Eviction rewrites | Estimated write tokens saved | Estimated USD saved | Share of spend saved | Mean retained / min with omissions / peak | Requests missing part of newest 19 (frame occurrences) |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: |
| #1128 | Baseline (39 / 20 / 0) | 19 | 0 | $0.00000000 | 0.00000% | 25.911 / 20 / 39 | 0 (0) |
| #1128 | Modest stride (39 / 25 / 0) | 14 | 215,202 | $0.28988300 | 7.31831% | 24.351 / 15 / 39 | 61 (147) |
| #1128 | Larger stride (39 / 39 / 0) | 13 | 373,644 | $0.58915120 | 14.87355% | 18.970 / 1 / 39 | 223 (2,199) |
| #1128 | Cut-aligned (59 / 20 / 0) | 7 | 262,086 | $0.14425870 | 3.64192% | 34.304 / 40 / 59 | 0 (0) |
| #1128 | Head-pinned (39 / 20 / 5) | 19 | −13 | −$0.00002560 | −0.00065% | 25.911 / 20 / 39 | 69 (183) |
| #1084 | Baseline (39 / 20 / 0) | 18 | 0 | $0.00000000 | 0.00000% | 24.363 / 20 / 39 | 0 (0) |
| #1084 | Modest stride (39 / 25 / 0) | 17 | 94,168 | $0.15139330 | 3.57815% | 22.978 / 15 / 39 | 72 (181) |
| #1084 | Larger stride (39 / 39 / 0) | 17 | 245,180 | $0.44363850 | 10.48530% | 18.974 / 1 / 39 | 246 (2,778) |
| #1084 | Cut-aligned (59 / 20 / 0) | 1 | 522,973 | $0.46891230 | 11.08265% | 30.084 / 40 / 59 | 0 (0) |
| #1084 | Head-pinned (39 / 20 / 5) | 18 | −19 | −$0.00003035 | −0.00072% | 24.363 / 20 / 39 | 74 (188) |

The recent window is the newest `39 - 20 = 19` images in the surviving
pre-projection history. Frame occurrences count the same missing frame again if it
stayed in that window on a subsequent request. All variants sent every image in
the protected latest tool batch.

| Policy | #1128 / #1084 requests above 60k high mark | #1128 / #1084 recorded cuts above policy image target | #1128 / #1084 peak estimated input tokens |
| --- | --- | --- | --- |
| Baseline | 305 / 315 | 4 / 0 | 94,380 / 84,435 |
| Modest stride | 270 / 258 | 9 / 4 | 97,162 / 83,130 |
| Larger stride | 163 / 176 | 9 / 16 | 92,869 / 83,130 |
| Cut-aligned | 395 / 424 | 0 / 0 | 119,534 / 109,601 |
| Head-pinned | 305 / 315 | 4 / 0 | 94,380 / 84,435 |

The route's `low_mark` was 20,000, `min_free` was 10 turns, and the image
target was the policy peak minus its stride. All fixed cuts (nine in #1128 and
16 in #1084) remained above the low mark after discounting the briefing,
consistent with their observed best-effort outcome. The pressure counts are estimates on the sent context minus
its briefing, including the post-cut projection at cut boundaries. The host decides
before sending and uses its pre-cut projection for that decision. The replay
applied the host's strict input fit threshold of 245,760 tokens (262,144 context
minus 16,384 output). No replayed attempt reached it. The fit and cut-pressure
estimates use the host's conservative 4,800 characters per image and 3.5
characters per token. The fit estimate shifts the heuristic by the current
projection's size change and carries the preceding request's size change into
the usage-based branch.

- **Modest stride** retained at least 15 images after omissions and missed parts
  of the newest 19 on 61 and 72 requests. It tightened the cut target from 19 to
  14 and increased the number of fixed cuts above that target in both campaigns.
- **Larger stride** sometimes retained a single image after omissions and set the
  covered-cut image target to zero. It reduced rewrites and carried the greatest
  recent-frame loss of the tested policies.
- **Cut-aligned** delayed rewrites and saved spend in both campaigns while
  retaining the recent window. Its 59-image peak requires a route limit change.
  Requests above the high mark rose from 305 to 395 in #1128 and from 315 to
  424 in #1084. Deferral still evicted seven times in #1128. In particular,
  #1128 A01/002 had no applied covered cut to absorb its rewrites.
- **Head-pinned** kept the baseline rewrite count and image-count profile. Every
  prefix break read the same system-prompt floor regardless of its position.
  Differences in omission-marker text account for the sub-cent cost increases.
  Preserving the five oldest images displaced recent frames on 69 and 74 requests.

## Disposition and controls

**No-Go. Close #1140 with the current 39-image peak and 20-image stride.**
The in-cap stride increases reduced recent visual continuity and made the
covered-cut image targets harder to meet. Cut-aligned's savings required a
higher image limit and came with more requests above the token high mark.
Head pinning displaced recent frames and gained zero cache reuse by moving the break.
There is no follow-up implementation leaf in this recommendation. The
[design-discovery workflow](../workflows/design-discovery.md) does not apply to
this measurement and no-change close.

| Risk | Control used here | Cost |
| --- | --- | --- |
| `R-OVERSPEND`, `R-EVIDENCE-LOSS` | Local read-only replay of sealed actor logs and routes kept provider spend at $0 and the source evidence in place. | Local parsing and projection compute. |
| `R-FALSE-CLAIM`, `R-PROVIDER-FAILURE` | Exact baseline part, usage, provenance, and settlement comparisons anchor the estimates. Synthetic cases test a multi-block eviction against earlier-breaking and appending candidates, fitted billing, and coincident reflection and cut activity. | Fixture maintenance and a replay limited to the supported trace and serialization shape. |
| `R-REGRESSION`, `R-UNCOVERED-CONTEXT-LOSS` | The replay measures protected-batch loss, recent-image loss, and cut-target misses before recommending a change to projection. | Frozen coverage and tool decisions leave live adaptation and lag effects uncertain. |
| `R-TECH-DEBT`, `R-GAME-COUPLING` | The measurement reuses the manifest parser and existing capacity heuristic. Candidates operate on image order and tool-batch boundaries independently of game semantics. | One offline script and synthetic suite to maintain or retire with the evidence workflow. |

[Risk register](../risks.md) · [Coverage-gated cut contract](../contracts/player-host.md#coverage-gated-context-cut)
