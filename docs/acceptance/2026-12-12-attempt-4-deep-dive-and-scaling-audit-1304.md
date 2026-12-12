---
owner: lead
status: historical
kind: measurement
date: '2026-12-12'
scope: 'Post-#1304 Attempt 4 (aa0683c3, e3ef8f8c) deep-dive root-cause audit, repository scaling-cliff measurements toward 20,000 articles, and initial coding-agent availability check for GPT-6.3 Astra (codex-cli 0.177.1). Read-only inspection across sealed Attempt 4 bundles (ac45f245, 0d9d75a3, d7e47890) and main source (e3ef8f8c) via eight delegated cross-family explorers (codex gpt-6.2-sol high, codex gpt-6.3-astra high, claude-opus-5-5 high, claude-sonnet-5-5 high); zero PNGs opened, zero live gameplay, $0.00 provider spend.'
---

# Post-#1304 Attempt 4 deep-dive audit and corpus scaling cliffs (`#1304` / `#1312`)

## At a glance

- **Question.** What underlying defects, behavioral bottlenecks, and scaling cliffs were exposed by the sealed `76.544`-hour `#1304` Attempt 4 multi-day lineage (`aa0683c3`, `e3ef8f8c`), what breaks if the curated corpus scales toward `20,000` articles, and where does newly released `GPT-6.3 Astra` (`codex-cli 0.177.1`) fit in coding-agent engineering routing?
- **Answer (independently verified measurements on `e3ef8f8c` and sealed `aa0683c3` bundles):**
  1. **Two live spectator parity defects (`#1313`):** (a) CDDA overmap and look-around renders clear to `(0, 0, 0, 0)` alpha, producing `239,731` to `300,684` alpha-`0` pixels per `960 x 640` RGBA PNG in `harness/computer/native/bridge.mm:236`, which `web/app/watch.js:69` composites onto a persistent `<canvas>` without clearing; (b) `harness/viewer/telemetry.py:805` rejects `host.jsonl` above `16 MiB` (S03 `actor-1` crossed `16 MiB` at `21:08:22 UTC` and reached `29.7 MiB`), falling back to `evaluation_record` (`intent: null`) so intent text degrades to `"input"`.
  2. **Imminent scaling cliff on the very next Resume (`#1314`) plus quadratic history/export/hygiene bottlenecks:** `tools/campaign_package.py:187-195` enforces a `1 MiB` (`1,048,576` B) cap on `source-index.json`, which already reached `970,273` B (`1,598` sources) in S03 and projects to `~3.58 MB` in an S04 continuation. Meanwhile, `harness/curator/gate.py:192-252` (`gate._history`) already reads `236–242 MB` (`94.6x` amplification, `5.35 s` cold, `829 MB` peak RSS) for a `2.50 MB` snapshot at `v189`, and monolithic delivery, `O(N^2)` hygiene all-pairs, and `63.8 s` schema validation break long before `20,000` articles.
  3. **Curator hygiene latch & missed cache key (`#1315`):** S03 hygiene passes `v76` and `v79` both passed `check.py` on request `8` of `8` and ran out of request budget before calling `finish`, permanently latching `max_consecutive_failures: 2` and disabling hygiene for the remaining `6 h 03 m` (`951` polls). Separately, `harness/curator/live_runner.py:476-478` omits the cache key when invoking `hygiene_trigger`.
  4. **Four systemic gameplay & economics tensions (`#1316`–`#1320`):** (a) **`420` stale mission-statement exposures vs. `4` completion-outcome exposures** (`105:1`); (b) uncoordinated compaction (`39`-image eviction vs. `40`-op curator trigger) caused `169` image-omission events costing **`$8.01` (`22.4%` of foreground spend)** in cache writes alongside `41.41 GB` of uploaded foreground payloads (`6.45 MB` mean, `71.9%` image bytes, `4.55 s` mean TTFB, `r = 0.649`); (c) `stall-detected` fired only `1x` across `5,869` decisions, missing `p26` (`52` rewrites), `p29` (`61` rewrites), and `33`-/`43`-decision interrupted-craft loops (`891` ESC starts = `15.2%`); (d) five `"Threw up."` memorial entries followed raw rhizome consumption with zero vomiting facts in curated memory (causal link unproven without PNG inspection).
  5. **Engineering model routing (`#987` / `#1322`):** `gpt-6.3-astra` is startable in local `codex-cli 0.177.1` on the included Codex subscription pool and completed two high-effort architectural consultations (`638 s` and `831 s`, both `handed_back`), with zero local calibration-suite rows yet; per owner direction (12 December 2026), evaluation is scoped strictly to coding-agent engineering routing, not runtime gameplay.
- **Evidence standing & unknowns.** All file-line references, byte counts, request aggregates, Git-history timings, and JSONL/SQLite reconstructions were verified directly against `main` (`e3ef8f8c`) and sealed Attempt 4 bundles (`ac45f245`, `0d9d75a3`, `d7e47890`) by eight read-only cross-family delegate runs (four initial explorers + four architectural/scaling consultants; `0` PNGs opened). Projections at `20,000` articles (`100k` facts) are extrapolated from isolated microbenchmarks and structural complexity analysis, not an end-to-end `20,000`-article run. Whether the player or curator saw the five vomiting messages in selected frames, the causal link to raw rhizomes, and the exact map geometry of the disputed house offset remain unverified without image inspection.
- **Owner decisions settled.** On 12 December 2026 ([owner decision log](../decisions/owner-decisions.md#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12)), the owner retained per-study sealed knowledge (parking the `20,000`-article SQLite/FTS5 engine `#1321` in `Backlog`), authorized `$0.00` tracking and documentation persistence without starting implementation yet, and scoped `GPT-6.3 Astra` strictly to coding-agent engineering routing (`#1322`).

[Parent outcome #445](https://github.com/CVX-Hull/enactive/issues/445) · [Post-#1304 outcome #1312](https://github.com/CVX-Hull/enactive/issues/1312) · [Attempt 4 adjudication](2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md) · [Proposed design](../design/post-1304-continuity-scaling-and-economics.md) · [H2-2026 research](../research-corpus-scaling-and-long-horizon-mechanisms.md)

---

## 1. Delegate audit inventory (`e3ef8f8c`, `$0.00`, zero PNGs opened)

All eight read-only explorations ran on clean `main` (`e3ef8f8c`) and are appended to `data/evaluation/coding-agent-attempts.jsonl`:

| Track | Coding agent / version | Model & effort | Wall time | Scope |
| --- | --- | --- | --- | --- |
| Spectator UI & rendering defects | Codex (`codex-cli 0.177.1`) | `gpt-6.2-sol` (`high`) | `411 s` | Overmap alpha-`0` compositing (`bridge.mm`, `watch.js`) and `"input"` intent degradation (`telemetry.py`) |
| Full gameplay trajectory & stalls | Claude Code (`2.1.341`) | `claude-opus-5-5` (`high`) | `563 s` | `76.544 h` trajectory, `p26`/`p29` rewrites, ESC/interruption loops, memorial events |
| Memory, curator & post-`v71` hygiene | Codex (`codex-cli 0.177.1`) | `gpt-6.2-sol` (`high`) | `582 s` | `v0..v189` publications, `v76`/`v79` request-8 exhaustion, permanent hygiene latch |
| Spend, cache, broker & context cuts | Claude Code (`2.1.341`) | `claude-sonnet-5-5` (`high`) | `643 s` | `6,415` requests, cache writes, broker refusals, cut pressure |
| Architecture & `GPT-6.3 Astra` routing | Codex (`codex-cli 0.177.1`) | `gpt-6.3-astra` (`high`) | `638 s` | Systemic tensions, live handbook, campaign horizon, `6.3` calibration plan |
| Cross-family architecture critique | Claude Code (`2.1.341`) | `claude-opus-5-5` (`high`) | `285 s` | Independent critique of handbook, campaign horizon, and `6.3` routing |
| `20,000`-article scaling & mechanisms | Codex (`codex-cli 0.177.1`) | `gpt-6.3-astra` (`high`) | `831 s` | Code-level scaling audit, Attempt 4 payload/cache/stale verification, mechanism design |
| Cross-family scaling & minimal design | Claude Code (`2.1.341`) | `claude-opus-5-5` (`high`) | `359 s` | Independent scaling-cliff verification, per-study policy check, minimal staging |

---

## 2. Live spectator parity and curator hygiene defects

### Spectator rendering and telemetry (`#1313`)

- **Bug A (overmap alpha-`0` canvas ghosting):** Pinned CDDA's tiled overmap and look-around renderer clears background pixels with `SDL_Color()` = `(0, 0, 0, 0)`. `harness/computer/native/bridge.mm:236` reads back `RGBA32` before `SDL_RenderPresent` and encodes 8-bit RGBA PNGs (color type `6`). Programmatic byte/channel inspection of three sealed Attempt 4 `m` (overmap) PNGs measured **`239,731` to `300,684` alpha-`0` pixels** per `960 x 640` frame (all RGB `(0, 0, 0)`). `web/app/watch.js:69` composites each decoded PNG onto a persistent `<canvas>` with default `source-over` blending and clears only when canvas dimensions change, letting prior `960 x 640` frames bleed through every alpha-`0` pixel.
- **Bug B (`> 16 MiB` `host.jsonl` intent collapse to `"input"`):** `harness/viewer/telemetry.py:805` refuses to parse `host.jsonl` files exceeding `16 MiB`. In Attempt 4, S03 `actor-1` crossed `16 MiB` at `21:08:22 UTC` and reached **`29.7 MiB`**. Once rejected, the viewer fell back to `evaluation_record` rows carrying `intent: null`, replacing every player intent label with `"input"`.

### Curator hygiene latch and resume/transport defects (`#1315`)

- **Atomic finish gap (`v76`, `v79`):** Both S03 hygiene passes passed `check.py` validation on request `8` of `8`, exhausted the `8`-request budget before calling `finish`, tripped `max_consecutive_failures: 2`, and latched hygiene permanently disabled for the remaining **`6 h 03 m` (`951` polls)** with no in-session recovery.
- **Bypassed hygiene cache:** `harness/curator/live_runner.py:476-478` omits the immutable publication cache key when calling `hygiene_trigger`, defeating the existing cache.
- **Transport and Resume polish:** Transient HTTP `520–524` errors lack uniform retry coverage, `403` refusals lack redacted refusal-class logging, and valid `source_id` provenance pins on Resume trigger `resume-degraded`.

---

## 3. Foreground visual economics, belief revision, and behavioral friction

### Independently reconstructed foreground transport and cache writes (`#1320`)

Reconstructed from all five foreground `host.jsonl` files in sealed Attempt 4 (`ac45f245`, `0d9d75a3`, `d7e47890`):

| Metric | Measured value | Source / location |
| --- | --- | --- |
| All foreground requests (`usage`-bearing) | `6,415` (`6,399`) | Sealed `S01`–`S03` `actors/*/host.jsonl` |
| Total uploaded payload volume | `41.41 GB` (`6.45 MB` mean, `71.9%` image bytes) | `tools/player_host/host.mjs:291-307` |
| Time to first chunk (TTFB) | `4.55 s` mean, `4.02 s` median (`r = 0.649` with payload MB) | `TTFB ~ 1.289 + 0.506 * payload_MB` |
| Single-frame raw RGBA PNG size (S03 `actor-2`) | Up to `4.75 MB` (`98%` of request bytes) | Sealed S03 `actor-2/host.jsonl` |
| Applied cuts (`135`) vs. held-back cuts (`138`) | `135 / 135` involved image pressure; `0` uncovered turns lost | `tools/player_host/host.mjs:2057-2110` |
| Cache-write spend: other requests (`6,095`) | `$6.86` (`900` mean cache-write tokens) | Usage-bearing requests grouped by event |
| Cache-write spend: applied cuts (`135`) | `$3.96` (`23,458` mean cache-write tokens) | Usage-bearing requests grouped by event |
| Cache-write spend: increased image omissions (`169`) | **`$8.01`** (`37,933` mean cache-write tokens, **`22.4%` of foreground spend**) | `max_context_images: 39`, `evict: 20` vs. `trigger_steps: 40` |

Because `max_context_images: 39` (retaining `~14` images after a cut -> `~26` ops runway) is shorter than `trigger_steps: 40` plus `76 s` median curator latency, image eviction routinely rewrites the provider prefix shortly before curator coverage unlocks a context cut that rewrites the prefix a second time.

### Belief revision, interaction loops, and delayed consequences (`#1317`, `#1319`)

- **Stale dependent exposure (`105:1`):** Across Attempt 4 briefings, stale mission-statement derivatives were exposed **`420` times** versus **`4` completion-outcome exposures** (`#1317`).
- **Open-loop `player_hint` usage:** The player called `player_hint` **`20` times** (carried-bag discrepancy `S02/actors/actor-1/host.jsonl:4478,8243,8308,9780`; mission completion `:10741`; conflicting map positions `S03/actors/actor-1/host.jsonl:9638,11393`; follower-rule correction `:15964,16567`) with no structured target reference or curator disposition loop-back (`#1317`).
- **Delayed negative outcomes:** Sealed memorial `C/final-save/#TW9yZ2FuIEhhbGU=.log:1` records five `"Threw up."` entries after raw rhizome consumption (`K/facts.jsonl:133,144`; `S02/actors/actor-1/host.jsonl:1887,1900`), while zero vomiting facts appear in final curated memory. Causal attribution remains unproven without image inspection (`#1317`).
- **Interruption loops and narrow stall detection:** `891` `computer_input` calls began with `ESC` across `5,872` logged input starts (`15.2%`), including `290` interruption turns and two long interrupted crafting sequences (`33` decisions at `S03/actors/actor-1/host.jsonl:34009-34414` and `43` decisions at `:38535-39123`). `tools/player_host/host.mjs:1331-1340` emitted `stall-detected` only **`1x`** (`S03/actors/actor-1/host.jsonl:7804`), missing `p26` (`52` rewrites), `p29` (`61` rewrites), and both crafting loops (`#1319`).
- **Spatial and entity ambiguity:** `v189` held `217` anchored facts and `80` active state keys, yet conflicting relative house offsets (`K/facts.jsonl:200,381`) and Frances follower rules vs. live activity (`K/facts.jsonl:412-413,427-435,441,601`) lacked derived entity views separating reference frames and configured rules from live activity (`#1319`).

---

## 4. Measured repository scaling cliffs toward `20,000` articles

Independent code inspection and isolated microbenchmarks against `e3ef8f8c` and sealed `v189` (`38` articles, `760` facts, `2.50 MB` snapshot) established that Enactive hits hard cliffs long before `20,000` articles because small updates currently trigger full-corpus or full-history work:

| Scale threshold | Code location | Measured baseline (`v189`) / projected cliff | Tracked leaf |
| --- | --- | --- | --- |
| **Next Resume (`38` articles)** | `tools/campaign_package.py:187-195` | `1 MiB` (`1,048,576` B) cap on `source-index.json`; S03 reached **`970,273` B** (`1,598` sources), S04 (`5,870` sources) projects to **`~3.58 MB`** and fails preflight | `#1314` |
| **`30–38` articles (already hit)** | `tools/player_host/knowledge.mjs:740-770` | `43` Attempt 4 briefings dropped articles under the `24k`-char cap; `memory_map` shows only top `2` `tags[0]` topics; flagged/world-bound rows are unranked | `#1316` |
| **Publication history `O(V^2)` (already hurting)** | `harness/curator/gate.py:192-252` | `gate._history` materializes every file of every tag on every start/submission: **`236–242 MB` (`94.6x` read amplification), `5.35 s` cold, `829 MB` peak RSS** at `v189`; projects to `~2 TB` logical reads at `20,000` publications | `#1314` |
| **`~480–1,800` articles** | `harness/evaluation/core/sources.py:44`, `harness/viewer/delivered.py:61-91` | Hard **`16 MiB`** `MAX_JSON_FILE_BYTES` cap breaks live spectator parity before the player rejects the store | `#1321` |
| **`~2,300–4,000` unfiled facts** | `harness/curator/session.py:240-262` | `_grooming_worklist` emits one unbounded row per unfiled fact (`38.3 KB` for `578` facts at `v189`), breaching the `262,144`-byte curator brief cap | `#1314` |
| **Quadratic export paths** | `tools/knowledge_export.py:71-83,303-314,453-547` | `O(A x F_cited)` `_draw_record`, `_anchor_display`, historical disclosure, and archive fixed-point deep-copy + giant regex | `#1314` |
| **`5,000–20,000` articles (`100k+` facts)** | `harness/curator/hygiene.py:464-558` | All-pairs `O(N^2)` article and active-fact comparisons (`4.99B` pairs / `~24 min` predicate work at `100k` facts; `66.6B` at `365k`) | `#1321` |
| **`20,000` articles (`100k` facts)** | `harness/curator/check.py:1505-1516`, `session.py:265-287`, `harness/player/knowledge.py:650-677` | `Draft202012Validator` (`~472 us`/fact, `~831 us`/article) projects to **`63.8 s`** (exceeding `60 s` workbench timeout); `120,000` staged JSON files per session; `185–700 MB` monolithic delivery copies (`~370 GB` over `1,000` pubs); `update-reader.mjs` base64 IPC over `2 s` timeout; `~3.4 GB` eager Python trigram sets | `#1321` |

---

## 5. `GPT-6.3 Astra` coding-agent baseline (`#987` / `#1322`)

- **Verified availability (11 December 2026):** `gpt-6.3-astra` is live in local `codex-cli 0.177.1` on the included Codex subscription pool (`2/2` high-effort architectural explorations handed back cleanly on `e3ef8f8c`: `638 s` and `831 s`).
- **Calibration status:** `0` local rows exist yet for hand-back verification (`9` packets), textual diagnosis (`8` incidents), code/document review recall (`16` defects), or matched worker leaves (`1–3` leaves). Per `docs/operations/model-routing.md`, all `.codex/agents/` native defaults and cheap passing tiers remain unchanged until `#1322` runs the `$0` included-quota calibration suites.
- **Scope boundary:** Per owner clarification on 12 December 2026, `GPT-6.3 Astra` is evaluated strictly for coding-agent engineering routing (`#987` / `#1322`), not runtime gameplay play or strategic counsel.
