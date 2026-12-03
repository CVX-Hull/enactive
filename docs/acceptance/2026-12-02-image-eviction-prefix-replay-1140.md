---
owner: lead
status: historical
kind: measurement
date: '2026-12-02'
scope: '$0 offline replay of sealed #1128 and #1084 foreground manifests, observed eviction charges, and fixed-cut image projection estimates for #1140'
---

# Image eviction and cached-prefix replay (#1140)

## At a glance

- **#1128:** 19 image-eviction responses wrote 657,473 cache tokens and incurred $0.82184125 in configured cache-write charges. The 16 responses above 30,000 cache-write tokens account for $0.71883250, matching the [Wave 2 comparative deep dive](2026-12-02-wave2-behavioral-comparative-deep-dive.md#large-rewrite-cachewrite-30000-association).
- **#1084:** 18 image-eviction responses wrote 616,635 cache tokens and incurred $0.77079375 in configured cache-write charges. The 14 responses above 30,000 tokens account for $0.63566000.
- **Prefix break:** The first change in all 37 requests was a `tool_result_text` part whose image-omission marker added 425–433 bytes. The earliest break was at zero-based part 3. All 37 requests converted 20 previously sent images to omission markers.
- **No-Go. Close #1140 with no projection change.** The 25-image stride projected 9.66% and 5.97% savings at the recorded cut boundaries, respectively. It also dropped images from the newest 19 on 61 and 72 requests and changed which covered cuts met the image target. The fixed-cut replay could not establish the net effect of those two changes together.

[Issue #1140](https://github.com/CVX-Hull/enactive/issues/1140) · [Parent #387](https://github.com/CVX-Hull/enactive/issues/387) · [Player-host telemetry](../contracts/player-host-telemetry.md#context-manifest)

## Reproduction

Both commands ran from the worktree and emitted JSON to stdout. The run-level summaries
supply the admission rows, the pooled summaries supply the campaign rows, and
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
eight actors. The host tool-result events provided the text and image placement
needed to reproduce the serialization of changed tool results. The replay read the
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

The replay rendered each alternative sequence and compared consecutive manifests.
It estimated prompt-size and reusable-prefix deltas with the host's 4,800
characters per image and 3.5 characters per token, using manifest UTF-8 text
sizes. It shifted each response's recorded total input and cache-read frontier by
those deltas, retained its uncached count where possible, and assigned the
remaining fresh input to cache write. Each bucket was priced at the route's rate.
Percent savings use actual player-plus-reflection spend as the denominator. The
figures are deterministic estimates for the replayed tape. Provider tokenization,
cache granularity, cache lifetime, and alternative live outcomes were unmeasured.

| Campaign | Policy (peak / block / pinned oldest) | Eviction rewrites | Estimated write tokens saved | Estimated USD saved | Share of spend saved | Mean retained / min with omissions / peak | Requests missing part of newest 19 (frame occurrences) |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: |
| #1128 | Baseline (39 / 20 / 0) | 19 | 0 | $0.00000000 | 0.00% | 25.911 / 20 / 39 | 0 (0) |
| #1128 | Modest stride (39 / 25 / 0) | 14 | 266,400 | $0.38259060 | 9.66% | 24.351 / 15 / 39 | 61 (147) |
| #1128 | Larger stride (39 / 39 / 0) | 13 | 527,787 | $0.91324060 | 23.06% | 18.970 / 1 / 39 | 223 (2,199) |
| #1128 | Cut-aligned (59 / 20 / 0) | 7 | 158,490 | −$0.14825350 | −3.74% | 34.304 / 40 / 59 | 0 (0) |
| #1128 | Head-pinned (39 / 20 / 5) | 19 | 148,213 | $0.17784560 | 4.49% | 25.911 / 20 / 39 | 69 (183) |
| #1084 | Baseline (39 / 20 / 0) | 18 | 0 | $0.00000000 | 0.00% | 24.363 / 20 / 39 | 0 (0) |
| #1084 | Modest stride (39 / 25 / 0) | 17 | 147,089 | $0.25262650 | 5.97% | 22.978 / 15 / 39 | 72 (181) |
| #1084 | Larger stride (39 / 39 / 0) | 17 | 446,116 | $0.83161780 | 19.66% | 18.974 / 1 / 39 | 246 (2,778) |
| #1084 | Cut-aligned (59 / 20 / 0) | 1 | 541,980 | $0.33586845 | 7.94% | 30.084 / 40 / 59 | 0 (0) |
| #1084 | Head-pinned (39 / 20 / 5) | 18 | 148,234 | $0.17787265 | 4.20% | 24.363 / 20 / 39 | 74 (188) |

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
target was the policy peak minus its stride. All fixed cuts remained above the
low mark after discounting the briefing. This was consistent with their observed
best-effort outcome. The pressure counts are estimates on the sent context minus
its briefing, including the post-cut projection at cut boundaries. The host decides
before sending and uses its pre-cut projection for that decision. The replay
applied the host's strict input fit threshold of 245,760 tokens (262,144 context
minus 16,384 output). No replayed attempt reached it. The fit estimate shifted
the host's heuristic by the current projection's size change and allowed the
usage-based branch to carry over the preceding request's size change.

- **Larger stride:** A parameter change alone can batch omissions. The 39-image
  stride sometimes left only one image and set the covered-cut image target to
  zero. The modest 25-image stride raised the retained floor to 15 but tightened
  the cut target from 19 to 14, with more fixed cuts missing that target in both
  campaigns.
- **Cut-aligned:** Raising the peak by one block delayed eviction toward covered
  cuts where those cuts occurred. It exceeded the recorded 39-image limit on
  269 #1128 and 250 #1084 requests, so it requires a route limit change. Carrying
  extra pixels increased cache-read cost enough to make #1128 more expensive
  despite fewer writes. Deferral still evicted seven times in #1128. In
  particular, #1128 A01/002 had no applied covered cut to absorb its rewrites.
- **Head-pinned:** Preserving five oldest images moved the break deeper without
  reducing rewrite frequency. It kept the count and capacity profile, displaced
  recent frames, and requires a different selection rule and renewed tests for
  provenance and latest-batch handling.

## Disposition and controls

**No-Go. Close #1140 with the current 39-image peak and 20-image stride.** The
largest modeled gains depended on too small a visual window. The smaller stride
change still tightened the covered-cut target and reduced recent visual continuity.
The higher peak produced mixed economics and exceeded the frozen image bound. The
head-pinned rule gave the smallest savings among the options that reduced spend
in both campaigns, while adding a selection rule and displacing recent frames.
There is no follow-up implementation leaf in this recommendation. The
[design-discovery workflow](../workflows/design-discovery.md) does not apply to
this measurement and no-change close.

| Risk | Control used here | Cost |
| --- | --- | --- |
| `R-OVERSPEND`, `R-EVIDENCE-LOSS` | Local read-only replay of sealed actor logs and routes kept provider spend at $0 and the source evidence in place. | Local parsing and projection compute. |
| `R-FALSE-CLAIM`, `R-PROVIDER-FAILURE` | Exact baseline part, provenance, and settlement checks anchor the comparison. The report labels fixed-cut estimates and adds synthetic cases for coincident reflection and cut activity. | Fixture maintenance and a replay limited to the supported trace and serialization shape. |
| `R-REGRESSION`, `R-UNCOVERED-CONTEXT-LOSS` | The replay measures protected-batch loss, recent-image loss, and cut-target misses before recommending a change to projection. | Frozen coverage and tool decisions leave live adaptation and lag effects uncertain. |
| `R-TECH-DEBT`, `R-GAME-COUPLING` | The measurement reuses the manifest parser and existing estimator constants. Candidates operate on image order and tool-batch boundaries independently of game semantics. | One offline script and synthetic suite to maintain or retire with the evidence workflow. |

[Risk register](../risks.md) · [Coverage-gated cut contract](../contracts/player-host.md#coverage-gated-context-cut)
