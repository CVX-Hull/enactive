---
owner: lead
status: historical
kind: measurement
date: '2026-12-12'
scope: 'Issue #1328 offline scheduling replay and lossless wire transcoding on all three sealed #1304 Attempt 4 (aa0683c3) admissions. Five actors, no new game execution, $0.00 provider spend and zero visual image reads.'
---

# Attempt 4 visual compaction and transcoding benchmark (#1328)

## At a glance

- **Question.** How much cache-write charge could a fixed image stride aligned with confirmed curator coverage avoid in Attempt 4, and how much would pixel-identical wire transcoding shrink its recorded request bodies?
- **Answer.** Under fixed recorded cut timing, the 59-image cap and 20-image stride reduced mid-window image eviction rewrites from 169 to 30, giving an upper-bound projection of **4,409,423 fewer cache-write tokens ($5.51177875)** across the original omission-increase group and **4,346,313 fewer ($5.43289125)** across all foreground attempts. It recorded zero token-limit failures, zero `20 MiB` body-limit or `20 MiB - 64 KiB` projection-limit crossings, and zero uncovered turns lost at the 135 fixed recorded cuts; however, under PNG wire bytes it also crossed the host's 85% `wire_bytes` cut-pressure watermark on **37** requests (0 observed) and raised `above_high_mark` requests from 3,221 to 4,032 (+811), so live cut cadence would shift unless paired with wire-byte reduction or cut-trigger tuning. Lossless WebP preserved every pixel and reduced the projected original request profile from **41.41 GB to 26.12 GB (36.91%)**, while keeping original PNG bytes on palette fallback shrank projected bodies by only **2.51%**.
- **Not known.** Provider TTFB is unmeasured offline. Actual counterfactual billing, live cut-timing shifts when cut-pressure triggers fire earlier, response behavior, codec support on the serving route, end-to-end latency, and generalization beyond this development lineage remain unmeasured.
- **Owner decision needed.** None for this measurement. For [#1320](https://github.com/CVX-Hull/enactive/issues/1320), start with the 59/20 schedule paired with wire-byte verification (lossless WebP candidate on the selected route) before any separately authorized live use.

## Evidence and replay

The inputs were the three sealed admissions from source `aa0683c3d812dfed87e6ea73f9dc45acf080eb7d`. The [Attempt 4 record](2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md#launch-checkpoint-and-sealed-evidence-inventory) owns the evidence bundle identities and run ledger. The measurement used the branch based on `e51ded76`, macOS arm64 on an Apple M4 Max, and the main checkout's Python 3.14.10. The [#1326 baseline](2026-12-12-attempt-4-offline-baselines-1326.md#definitions-and-denominators) defines the omission-increase group.

The baseline replay exited 0 across **6,415** request manifests and **6,399** usage-bearing responses with **zero** usage mismatches. S03 actor-2 `request-1590` had a broker 402 refusal with no usage. `request-1591` appended an orderly-stop control and tail notice to its exact manifest prefix. The reader reused the prior image projection, checked the appended text, used the recorded tail estimate plus a text allowance for headroom, and counted all of the subsequent response's **1,604** cache-write tokens. The other missing-usage attempts also contributed zero tokens and were kept in the attempt count.

The coordinated arms replayed identical actor openings, requests, tool results, briefings, and all **135** recorded cuts with zero uncovered turns at each cut. A covered cut is the fixed boundary at which the schedule can reset the omissions. At that boundary the image projection uses the recorded 39-image cap and 20-image block. Between boundaries it keeps the previously omitted slots omitted, appends new images, and omits another fixed stride of the oldest eligible images only if the arm's cap would be exceeded. The latest tool batch stays protected. Coverage is the host's recorded applied-cut evidence. This matched comparison holds curator publication and cut timing fixed, including the 109 cuts triggered by image pressure alone.

The observed omission-increase group charged **6,410,673 tokens / $8.01334125** on 169 usage-bearing attempts. The entire foreground charged **15,064,120 tokens / $18.83015000** for cache writes. The replay compares the original and candidate on the *same* request IDs in each denominator. Savings are exact differences within the offline billing model. It uses the observed 7,043-token unchanged system-prefix floor after a rewrite (304/304 recorded breaks) and carries the candidate's cached usage across pure appends (6,082/6,082 observed when adjacent usage was available). Changed prompt length uses the measured medians of 737.245075 tokens per image and 3.760785 UTF-8 text bytes per token. Charge arithmetic uses the recorded endpoint rates. Fewer writes on the original group can be offset elsewhere by writing or reading the extra retained images.

| Matched policy | Mid-window evictions | All prefix rewrites | Saved tokens / USD in original omission group | Saved tokens / USD across foreground | Net input cost saved including cache reads |
| --- | ---: | ---: | ---: | ---: | ---: |
| Observed 39/20 | 169 | 304 | 0 / $0.00 | 0 / $0.00 | $0.00 |
| Covered cuts, 59/20 | 30 | 165 | 4,409,423 / $5.51177875 | 4,346,313 / $5.43289125 | $3.66197655 |
| Covered cuts, 79/40 | 4 | 139 | 5,829,730 / $7.28716250 | 5,754,003 / $7.19250375 | $5.19208800 |
| Covered cuts, 99/60 | 0 | 135 | 6,075,575 / $7.59446875 | 5,999,848 / $7.49981000 | $5.44035975 |

The 59/20 arm saves **68.78%** of the original group's write charge and **28.85%** of the campaign foreground write charge, conditional on fixed recorded cut timing. Because holding extra images increases estimated context size and payload bytes, live cut-pressure triggers would fire more often than observed, making these fixed-cut figures an upper bound on live savings. The existing 59/20 `cut-aligned` comparison gave the same totals on this fixture; `covered-cut-*` remains distinct because it holds previously omitted slots across requests between covered cuts and resets at each covered cut, which diverges from `cut-aligned` on multi-window sequences where mid-window evictions interact with covered cuts. The older stride and pinned-head arms remain in the command output. All three omitted images within the original 19-image recent band on at least one request.

| Policy | Peak retained images | Peak estimated input tokens | Max estimated PNG body, B | Token-limit failures | Body / projection limit crossings | Above 85% `wire_bytes` watermark | Above `high_mark` | Uncovered turns lost (fixed cuts) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Observed 39/20 | 39 | 100,625 | 16,356,701 | 0 | 0 / 0 | 0 | 3,221 | 0 |
| Covered cuts, 59/20 | 59 | 125,768 | 20,260,889 | 0 | 0 / 0 | 37 | 4,032 | 0 |
| Covered cuts, 79/40 | 79 | 150,199 | 21,474,146 | 0 | 5 / 5 | 63 | 4,032 | 0 |
| Covered cuts, 99/60 | 95 | 166,037 | 21,593,936 | 0 | 7 / 7 | 65 | 4,032 | 0 |

The token check uses Attempt 4's 1,032,192-token input ceiling and the existing replay's heuristic and usage estimates. The PNG body check adjusts the logged serialized body by exact per-image base64 deltas with padding for changed image wrappers and escaped omission text, then compares it against the `20 MiB` (`20,971,520 B`) hard body ceiling, the host's `20 MiB - 64 KiB` (`20,905,984 B`) image-projection ceiling, and the host's `85%` `wire_bytes` cut-pressure watermark (`17,825,792 B`). It does not reconstruct the SDK's entire candidate body or re-simulate shifted cut times. All coordinated arms preserved the latest batch and the original 19-image recent band. Turn-loss counts describe removed turns at the 135 frozen cuts (and are therefore zero for every policy by construction). Older images may still be replaced by provenance markers within an uncovered turn that remains in context.

For #1320, keep the recorded cut trigger at 39 images, the existing 60,000/20,000 token marks and 10-turn coverage minimum, and allow up to 59 sent images between covered cuts before evicting the oldest eligible 20 while retaining the existing byte guard and latest-batch protection. Because holding up to 59 raw PNGs arms the host's 85% `wire_bytes` watermark on 37 requests and adds 811 `above_high_mark` requests, keeping the observed cut cadence in live play requires either pairing 59/20 with wire-byte reduction (such as lossless WebP) or accounting for earlier cut-pressure triggers in #1320's design. The two larger caps cross both the hard body limit and the projection limit on this fixture. Any combined schedule and wire-codec policy needs its own body-limit and serving-route verification.

## Wire transcoding

Pillow 13.0.0 and libwebp 1.6.0 encoded **5,870** sealed PNG files. Each source was read in place and matched its tracked SHA-256. The baseline reused the original bytes. Both palette arms used exact straight RGBA tuples to assign indexes in lexicographic order for at most 256 colors (**1,311/5,870**, **22.33%** of files, shrinking those 1,311 files by **50.54%** from `52,054,197 B` to `25,745,059 B`). For the remaining **4,559/5,870 (77.67%)** files with more than 256 colors, `Palette PNG with Pillow fallback` re-encoded them through Pillow at `compress_level=6` (RGB when opaque, RGBA otherwise), which inflated those 4,559 files by **+56.55%** (`998,425,094 B` to `1,563,035,028 B`) because the original 8-bit RGBA PNGs use fast filter-0 compression that beats Pillow's adaptive filtering on this screen content. `Palette PNG or original PNG` keeps the original PNG bytes unchanged whenever a frame exceeds 256 colors. The WebP arm used `lossless=True, exact=True, method=0`. No crop or coordinate transform was applied. The sealed PNGs, their hashes, and their source IDs remain the authority for source reads and click coordinates. The encodings are wire projections.

| Encoding | Raw bytes, once per retained file | Base64 bytes, once per retained file | Compact JSON image-part bytes, once per retained file | Raw byte reduction | RGBA exact |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original PNG | 1,050,479,291 | 1,400,646,888 | 1,401,028,438 | 0.00% | 5,870/5,870 |
| Palette PNG with Pillow fallback | 1,588,780,087 | 2,118,381,232 | 2,118,762,782 | −51.24% | 5,870/5,870 |
| Palette PNG or original PNG | 1,024,170,153 | 1,365,567,888 | 1,365,949,438 | 2.50% | 5,870/5,870 |
| Lossless WebP | 648,460,180 | 864,621,480 | 865,008,900 | 38.27% | 5,870/5,870 |

The 6,415 logged request bodies contained **168,399** sent image occurrences and **29,777,224,135** base64-decoded PNG bytes. Every sent-image digest and length matched a sealed source. Summing base64 lengths per occurrence accounts for **39,703,191,340 B** of the **41,406,069,469 B** logged baseline. The full-body projection replaces only the base64 length and adjusts the MIME string length in the original profile. It includes logged refused attempts and counts only original image occurrences. It does not combine the schedule and transcoding arms.

| Encoding | Request-weighted raw image bytes | Request-weighted base64 bytes | Projected serialized body bytes | Body reduction |
| --- | ---: | ---: | ---: | ---: |
| Original PNG | 29,777,224,135 | 39,703,191,340 | 41,406,069,469 | 0.00% |
| Palette PNG with Pillow fallback | 44,866,682,030 | 59,822,465,232 | 61,525,343,361 | −48.59% |
| Palette PNG or original PNG | 28,997,936,840 | 38,664,135,988 | 40,367,014,117 | 2.51% |
| Lossless WebP | 18,314,696,870 | 24,419,822,152 | 26,122,868,680 | 36.91% |

| Encoding | Median ms/frame | p95 ms/frame | Total ms |
| --- | ---: | ---: | ---: |
| Original PNG | 0.553 | 0.931 | 3,543.795 |
| Palette PNG with Pillow fallback | 21.826 | 63.936 | 162,597.604 |
| Palette PNG or original PNG | 0.866 | 43.761 | 62,979.050 |
| Lossless WebP | 16.811 | 41.355 | 117,034.325 |

Times are one local pass over the file sample, including palette detection and pure-Python RGBA-to-index mapping (`encode_palette_png`, not a native quantizer) where applicable, encoding, base64 and compact JSON serialization of the image part. Initial reads, PNG decoding, verification and request weighting are outside the timer. p95 uses the nearest-rank order statistic. Timings depend on the machine and concurrent host load. The JSON output includes a deterministic digest sequence for the encoded files. **Provider TTFB was unmeasured offline.**

All four arms reproduced exact dimensions and 100% of the decoded RGBA bytes in all 5,870 files. This includes **772** files with **205,364,494** alpha-zero pixels. In the separate `m`-key cohort, all **140** retained results matched their source hashes and round-tripped pixel-for-pixel. **123** contained alpha-zero pixels, with **210,521–326,863** per frame. The fixture also tests nonzero RGB under alpha zero. Even with original PNG retained on fallback, palette indexing saves only **2.51%** of projected body bytes because 77.67% of frames exceed 256 colors. Lossless WebP at method 0 is the measured candidate for #1320, saving **36.91%** of projected body bytes subject to route compatibility and an end-to-end measurement.

## Reproduction

Run from the repository worktree. The tracked evidence manifests are in `data/evidence`. Commands read PNG bytes and pixel arrays only. Redirected outputs go to scratch.

```sh
ROOT="$(git rev-parse --git-common-dir)/.."
PY="$ROOT/.venv/bin/python"
P="$ROOT/.runtime/evidence/post-1285-multi-day-validation-1304-r4-aa0683c3"
D="$(mktemp -d)"
"$PY" -c 'from PIL import features; print(features.check("webp"), features.version("webp")); assert features.check("webp")'
"$PY" -m tools.eviction_prefix_replay "$P-s01" "$P-s02" "$P-s03" --details > "$D/baseline.json"
"$PY" -m tools.eviction_prefix_replay --coordinated --details "$P-s01" "$P-s02" "$P-s03" > "$D/replay.json"
"$PY" -m tools.eviction_prefix_replay --wire-transcoding "$P-s01" "$P-s02" "$P-s03" > "$D/wire.json"
jq '.total | {actors,foreground_attempts,observed,policies}' "$D/replay.json"
jq '.runs[] | {run,actors,foreground_attempts,policy:.policies["covered-cut-one-block"]}' "$D/replay.json"
jq . "$D/wire.json"
```

For the alpha-zero overmap check, select a retained result from each input whose last action was an unmodified `m` key. The action and alpha channel identify the cohort programmatically. This selection includes some opaque frames.

```sh
"$PY" - "$P-s01" "$P-s02" "$P-s03" > "$D/alpha.json" <<'PY'
import json
import sys
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from tools.eviction_prefix_replay import benchmark_frame

counts = []
for run in map(Path, sys.argv[1:]):
    for trace in sorted((run / 'actors').glob('actor-*/host.jsonl')):
        starts = set()
        with trace.open() as stream:
            for row in map(json.loads, stream):
                call = row.get('request_id'), row.get('tool_call_id')
                if row['type'] == 'tool-start' and row['tool'] == 'computer_input':
                    actions = row['arguments'].get('actions')
                    if actions and actions[-1] == {'type': 'key', 'key': 'm', 'modifiers': []}:
                        starts.add(call)
                if row['type'] == 'tool-result' and call in starts:
                    source = (row['result'].get('structuredContent') or {}).get('source')
                    if source is not None and source.get('state') == 'retained':
                        raw = (run / 'sources' / (source['source_id'] + '.png')).read_bytes()
                        assert sha256(raw).hexdigest() == source['sha256']
                        counts.append(benchmark_frame(raw, defaultdict(list))[1])
positive = [n for n in counts if n]
print(json.dumps(dict(frames=len(counts), alpha_zero_frames=len(positive),
                      alpha_zero_min=min(positive), alpha_zero_max=max(positive))))
PY
cat "$D/alpha.json"
```

## Control review

The offline reader's explicit reserve-refusal pattern and its positive and negative fixture address [R-FALSE-CLAIM and R-REGRESSION](../risks.md#development-risks) by preserving usage-bearing attempts and still rejecting unrelated missing telemetry. A fixture verifies the coverage boundary and the retained latest batch. The wire benchmark compares original SHA-256 hashes with the existing seal and decodes each output to compare dimensions and all RGBA bytes, including hidden RGB under alpha zero. That addresses [R-EVIDENCE-LOSS](../risks.md#operating-risks) and incorrect losslessness claims at the cost of one additional local decode per arm and the focused fixtures. The first wire invocation exited 1 because a palette flag shadowed the request-index function. The rerun used a renamed flag and exited 0.
