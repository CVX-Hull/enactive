---
owner: lead
status: historical
kind: measurement
date: '2026-12-12'
scope: 'Post-#1304 Attempt 4 (aa0683c3, e3ef8f8c) deep-dive root-cause audit, repository scaling-cliff measurements toward 20,000 articles, and initial coding-agent availability check for GPT-6.3 Astra (codex-cli 0.177.1). Read-only inspection across sealed Attempt 4 bundles (ac45f245, 0d9d75a3, d7e47890) and main source (e3ef8f8c) via eight delegated cross-family explorers (codex gpt-6.2-sol high, codex gpt-6.3-astra high, claude-opus-5-5 high, claude-sonnet-5-5 high); zero frames viewed visually (one explorer inspected raw RGBA alpha-channel byte counts on three sealed overmap PNGs programmatically), zero live gameplay, $0.00 provider spend.'
---

# Post-#1304 Attempt 4 deep-dive audit and corpus scaling cliffs (`#1304` / `#1312`)

## At a glance

- **Question.** What underlying defects, behavioral bottlenecks, and scaling cliffs were exposed by sealed `#1304` Attempt 4 (`aa0683c3`, `e3ef8f8c`), what breaks toward `20,000` curated articles, and how does newly released `GPT-6.3 Astra` (`codex-cli 0.177.1`) stand for coding-agent routing?
- **Answer.** Sealed Attempt 4 (`76.544 h`, `$44.07` locally settled per the [Attempt 4 run record](2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md)) exposed two live spectator bugs (`#1313`), an imminent `1 MiB` `source-index.json` preflight cliff plus `O(V^2)` `gate._history` reads (`#1314`), a permanent curator hygiene latch after request-8 budget exhaustion plus a bypassed hygiene cache key (`#1315`), a `420:4` stale-vs-completion exposure ratio (`#1317`), `$8.01` (`22.4%` of foreground spend) in observed cache-write charges on image-omission requests alongside `41.41 GB` of logged serialized foreground request bodies (`#1320`), narrow stall detection (`#1319`), and hard scaling ceilings (`#1321`) long before `20,000` articles. `gpt-6.3-astra` is live in `codex-cli 0.177.1` on included Codex quota (`2/2` consultations handed back) with `0` local calibration-suite rows yet (`#1322`).
- **Unknown.** End-to-end latency and memory at `20,000` articles (reported figures extrapolate isolated microbenchmarks); whether any actor or curator saw the five memorial vomiting messages or their causal link to raw rhizomes (`0` screenshots viewed visually); exact map geometry of the disputed house offset; and avoidable spend savings prior to matched offline replay.
- **Owner decision.** On 12 December 2026 ([owner decision log](../decisions/owner-decisions.md#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12)), the owner kept per-study sealed knowledge in force (parking `#1321` until `~400` articles or explicit cross-world approval), scoped `GPT-6.3 Astra` strictly to coding-agent engineering routing (`#1322`), confirmed player-owned decision-model inputs (`#1323`), and limited this change to `$0.00` tracking and persistence ([archived one-off approval](../decisions/owner-decisions-archive.md#used-post-1304-tracking-and-persistence-2026-12-12)).

[Parent outcome #445](https://github.com/CVX-Hull/enactive/issues/445) · [Post-#1304 outcome #1312](https://github.com/CVX-Hull/enactive/issues/1312) · [Attempt 4 adjudication](2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md) · [Proposed design](../design/post-1304-continuity-scaling-and-economics.md) · [H2-2026 research](../research-corpus-scaling-and-long-horizon-mechanisms.md)

---

## 1. Delegate audit inventory and methods (`e3ef8f8c`, `$0.00`)

All eight read-only explorations ran on clean `main` (`e3ef8f8c`) against sealed `.runtime/evidence/post-1285-multi-day-validation-1304-r4-aa0683c3-{s01,s02,s03,campaign}/` bundles (`ac45f245`, `0d9d75a3`, `d7e47890`) and are recorded in `data/evaluation/coding-agent-attempts.jsonl`. No person or model viewed any screenshot visually (`0` visual image reads); the `out-1-ui-bugs` explorer inspected raw RGBA pixel alpha channels programmatically via Python on three sealed overmap (`m`) PNGs.

| Track | Coding agent / version | Model & effort | Wall time | Scope |
| --- | --- | --- | --- | --- |
| Spectator UI & rendering defects (`#1313`) | Codex (`codex-cli 0.177.1`) | `gpt-6.2-sol` (`high`) | `411 s` | Overmap alpha-`0` compositing (`bridge.mm`, `watch.js`) and `"input"` intent degradation (`telemetry.py`) |
| Full gameplay trajectory & stalls (`#1312`) | Claude Code (`2.1.341`) | `claude-opus-5-5` (`high`) | `563 s` | `76.544 h` trajectory, `p26`/`p29` rewrites, ESC/interruption loops, memorial events |
| Memory, curator & post-`v71` hygiene (`#1312`) | Codex (`codex-cli 0.177.1`) | `gpt-6.2-sol` (`high`) | `582 s` | `v0..v189` publications, `v76`/`v79` request-8 exhaustion, permanent hygiene latch |
| Spend, cache, broker & context cuts (`#1312`) | Claude Code (`2.1.341`) | `claude-sonnet-5-5` (`high`) | `643 s` | `6,415` requests, cache writes, broker refusals, cut pressure |
| Architecture & `GPT-6.3 Astra` routing (`#1312`) | Codex (`codex-cli 0.177.1`) | `gpt-6.3-astra` (`high`) | `638 s` | Systemic tensions, live handbook, campaign horizon, `6.3` calibration plan |
| Cross-family architecture critique (`#1312`) | Claude Code (`2.1.341`) | `claude-opus-5-5` (`high`) | `285 s` | Independent critique of handbook, campaign horizon, and `6.3` routing |
| `20,000`-article scaling & mechanisms (`#1312`) | Codex (`codex-cli 0.177.1`) | `gpt-6.3-astra` (`high`) | `831 s` | Code-level scaling audit, Attempt 4 payload/cache/stale verification, mechanism design |
| Cross-family scaling & minimal design (`#1312`) | Claude Code (`2.1.341`) | `claude-opus-5-5` (`high`) | `359 s` | Independent scaling-cliff verification, per-study policy check, minimal staging |

### Reproducibility notes and extrapolation rules (`S-EVIDENCE`)

- **Admission duration and settled spend:** Authoritative headline totals (`76.544 h` in-game, `10.90` wall-hours, `$44.0749021` locally settled / `$44.138127` provider key delta) come from the [Attempt 4 run record](2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md) and sealed `auth-1304-r4/ledger.sqlite3`.
- **Foreground request bytes and cache-write grouping:** Computed across all five sealed `actors/*/host.jsonl` files (`6,415` logged foreground request records; `6,399` usage-bearing). Logged serialized request-body bytes sum `request_bytes` (`41,406,069,469 B` = `41.41 GB` decimal, including broker-refused attempts that never reached the provider); decoded image bytes equal `71.9%` of that serialized denominator while base64-encoded image payloads account for `~95.9%` of serialized body bytes. Cache-write spend groups usage-bearing requests into `applied cuts` (`135`), `increased image omissions` (`169`, `$8.01334125` observed), and `other` (`6,095`).
- **Stale vs. completion exposure (`420:4`):** Counted across all Attempt 4 actor-start and context-cut briefings reconstructed from sealed `host.jsonl` and `delivered-knowledge` snapshots: total appearances of mission-statement derivative claims after premise invalidation (`420`) vs. appearances of the superseding completion-outcome fact (`4`).
- **Scaling microbenchmarks and projections:** Executed on the local Apple Silicon host inside `.venv/bin/python` against a read-only clone of sealed `v189` (`38` articles, `760` facts, `2.50 MB` snapshot):
  - `gate._history`: one cold call on `v189` materialized all `190` tagged snapshots (`236–242 MB` per call = sum of tagged snapshot byte sizes, `94.6x` read amplification vs. the `2.50 MB` tip, `5.35 s` cold wall time, `829 MB` peak RSS). Extrapolating linear snapshot growth across `20,000` tags projects `~2 TB` of cumulative reads across a `20,000`-tag history (`O(V^2)` across publications; `O(V)` per call).
  - `Draft202012Validator` (`harness/curator/check.py:1505-1516`): isolated per-record timing on `v189` records measured `~472 µs per fact` and `~831 µs per article`; linear extrapolation to `100,000` facts + `20,000` articles yields `47.2 s + 16.6 s = 63.8 s` per full pass (exceeding the `60 s` workbench timeout).
  - `hygiene.py` all-pairs (`harness/curator/hygiene.py:464-558`): `N * (N - 1) / 2` active-fact pairs equals `4.99e9` pairs at `100,000` facts (`~24 min` projected predicate work) and `66.6e9` pairs at `365,000` facts.
  - Next-Resume `source-index.json` projection: S03 sealed `source-index.json` held `970,273 B` across `1,598` sources; reconstructing the full Attempt 4 lineage source set (`5,870` sources) yields `3,581,344 B` (`~3.58 MB`), exceeding `tools/campaign_package.py:187-195`'s `1,048,576 B` (`1 MiB`) cap.

---

## 2. Live spectator parity and curator hygiene defects

### Spectator rendering and telemetry (`#1313`)

- **Bug A (overmap alpha-`0` canvas ghosting):** Pinned CDDA's tiled overmap and look-around renderer clears background pixels with `SDL_Color()` = `(0, 0, 0, 0)`. `harness/computer/native/bridge.mm:236` reads back `RGBA32` before `SDL_RenderPresent` and encodes 8-bit RGBA PNGs (color type `6`). Programmatic RGBA channel byte inspection by `out-1-ui-bugs` across three sealed Attempt 4 `m` (overmap) PNGs measured **`239,731` to `300,684` alpha-`0` pixels** per `960 x 640` frame (all RGB `(0, 0, 0)`). `web/app/watch.js:86` (with dimension-only resize near `:69`) composites each decoded PNG onto a persistent `<canvas>` with default `source-over` blending, letting prior `960 x 640` frames bleed through every alpha-`0` pixel.
- **Bug B (`> 16 MiB` `host.jsonl` intent collapse to `"input"`):** `harness/viewer/telemetry.py:818-819` (inside `_read_json_lines` starting at `:805`) refuses to parse `host.jsonl` files exceeding `16 MiB`. In Attempt 4, S03 `actor-1` crossed `16 MiB` at `21:08:22 UTC` and reached **`29,699,911 B` (`28.32 MiB`)**. Once rejected, the viewer fell back to `evaluation_record` rows carrying `intent: null`, replacing every player intent label with `"input"`.

### Curator hygiene latch and resume/transport defects (`#1315`)

- **Atomic finish gap (`v76`, `v79`):** Both S03 hygiene passes passed `check.py` validation on request `8` of `8`, exhausted the `8`-request budget before calling `finish`, tripped `max_consecutive_failures: 2`, and latched hygiene permanently disabled for the remaining **`6 h 03 m` (`951` polls)** with no in-session recovery.
- **Bypassed hygiene cache:** `tools/curator_host/live_runner.py:476-478` omits the immutable publication cache key when calling `hygiene_trigger`, defeating the existing cache.
- **Transport and Resume polish:** Transient HTTP `520–524` errors lack uniform retry coverage, `403` refusals lack redacted refusal-class logging, and valid `source_id` provenance pins on Resume trigger `resume-degraded`.

---

## 3. Foreground visual economics, belief revision, and behavioral friction

### Independently reconstructed foreground transport and cache writes (`#1320`)

| Metric | Measured value | Boundary / source |
| --- | --- | --- |
| All logged foreground requests (`usage`-bearing) | `6,415` (`6,399`) | Sealed `S01`–`S03` `actors/*/host.jsonl` |
| Logged serialized request-body bytes | `41,406,069,469 B` (`41.41 GB` decimal; `6.45 MB` mean across `6,399` usage-bearing) | Includes broker-refused attempts; decoded image bytes = `71.9%` of serialized denominator, base64 image payloads = `~95.9%` (`tools/player_host/host.mjs:291-307`) |
| Time to first chunk (TTFB) | `4.55 s` mean, `4.02 s` median (`r = 0.649` with payload MB) | Correlational fit `TTFB ~ 1.289 + 0.506 * payload_MB` |
| Single-frame raw RGBA PNG size (S03 `actor-2`) | Up to `4.75 MB` (`98%` of request bytes) | Sealed S03 `actor-2/host.jsonl` |
| Applied cuts (`135`) vs. held-back cuts (`138`) | `135 / 135` involved image pressure; `0` uncovered turns lost | `tools/player_host/host.mjs:2057-2110` |
| Observed cache-write charge: other requests (`6,095`) | `$6.86` (`900` mean cache-write tokens) | Usage-bearing requests grouped by event |
| Observed cache-write charge: applied cuts (`135`) | `$3.96` (`23,458` mean cache-write tokens) | Usage-bearing requests grouped by event |
| Observed cache-write charge: increased image omissions (`169`) | **`$8.01`** (`$8.01334125`; `37,933` mean cache-write tokens; **`22.4%` of foreground spend**) | Observed group charge under `max_context_images: 39`, `evict: 20` vs. `trigger_steps: 40`; avoidable share requires matched offline replay |

### Belief revision, interaction loops, and delayed consequences (`#1317`, `#1319`)

- **Stale dependent exposure (`105:1`):** Across Attempt 4 briefings, stale mission-statement derivatives appeared **`420` times** versus **`4` completion-outcome exposures** (`#1317`).
- **Open-loop `player_hint` usage:** The player called `player_hint` **`20` times** (carried-bag discrepancy `S02/actors/actor-1/host.jsonl:4478,8243,8308,9780`; mission completion `:10741`; conflicting map positions `S03/actors/actor-1/host.jsonl:9638,11393`; follower-rule correction `:15964,16567`) with no structured target reference or curator disposition loop-back (`#1317`).
- **Delayed negative outcomes:** Sealed memorial `C/final-save/#TW9yZ2FuIEhhbGU=.log:1` records five `"Threw up."` entries after raw rhizome consumption (`K/facts.jsonl:133,144`; `S02/actors/actor-1/host.jsonl:1887,1900`), while zero vomiting facts appear in final curated memory. Causal attribution remains unproven without visual image inspection (`#1317`).
- **Interruption loops and narrow stall detection:** `891` `computer_input` calls began with `ESC` across `5,872` logged input starts (`15.2%`), including `290` interruption turns and two long interrupted crafting sequences (`33` decisions at `S03/actors/actor-1/host.jsonl:34009-34414` and `43` decisions at `:38535-39123`). `tools/player_host/host.mjs:1331-1340` emitted `stall-detected` only **`1x`** (`S03/actors/actor-1/host.jsonl:7804`), missing `p26` (`52` rewrites), `p29` (`61` rewrites), and both crafting loops (`#1319`).
- **Spatial and entity ambiguity:** `v189` held `217` anchored facts and `80` active state keys, yet conflicting relative house offsets (`K/facts.jsonl:200,381`) and Frances follower rules vs. live activity (`K/facts.jsonl:412-413,427-435,441,601`) lacked derived entity views separating reference frames and configured rules from live activity (`#1319`).

---

## 4. Measured repository scaling cliffs toward `20,000` articles

| Scale threshold | Code location | Measured baseline (`v189`) / projected cliff | Tracked leaf |
| --- | --- | --- | --- |
| **Next Resume (`38` articles)** | `tools/campaign_package.py:187-195` | `1 MiB` (`1,048,576` B) cap on `source-index.json`; S03 reached **`970,273` B** (`1,598` sources); S04 (`5,870` sources) projects to **`3,581,344` B (`~3.58 MB`)** and fails preflight | `#1314` |
| **`30–38` articles (already hit)** | `tools/player_host/knowledge.mjs:740-770` | `43` Attempt 4 briefings dropped articles under the `24,000` JavaScript-character cap (`docs/contracts/player-host.md:290`); `memory_map` shows only top `2` `tags[0]` topics; flagged/world-bound rows are unranked | `#1316` |
| **Publication history (`O(V)` per call, `O(V^2)` cumulative)** | `harness/curator/gate.py:192-252` | `gate._history` materializes every file of every tag per call: **`236–242 MB` (`94.6x` amplification vs. `2.50 MB` tip), `5.35 s` cold, `829 MB` peak RSS** at `v189`; projects to `~2 TB` cumulative reads across `20,000` publications | `#1314` |
| **`~480–1,800` articles** | `harness/evaluation/core/sources.py:44`, `harness/viewer/delivered.py:61-91` | Hard **`16 MiB`** `MAX_JSON_FILE_BYTES` cap breaks live spectator parity before the player rejects the store | `#1321` |
| **`~2,300–4,000` unfiled facts** | `harness/curator/session.py:240-262` | `_grooming_worklist` emits one unbounded row per unfiled fact (`38.3 KB` for `578` facts at `v189`), breaching the `262,144`-byte curator brief cap | `#1314` |
| **Quadratic export paths** | `tools/knowledge_export.py:98,303-314,453-547` | `O(A x F_cited)` `_draw_record` (starting at `:98`), `_anchor_display`, historical disclosure, and archive fixed-point deep-copy + giant regex | `#1314` |
| **`5,000–20,000` articles (`100k+` facts)** | `harness/curator/hygiene.py:464-558` | All-pairs `O(N^2)` article and active-fact comparisons (`4.99e9` pairs / `~24 min` projected predicate work at `100,000` facts; `66.6e9` pairs at `365,000`) | `#1321` |
| **`20,000` articles (`100k` facts)** | `harness/curator/check.py:1505-1516`, `session.py:265-287`, `harness/player/knowledge.py:650-677` | `Draft202012Validator` (`~472 µs per fact`, `~831 µs per article`) projects linearly to **`63.8 s`** (exceeding `60 s` workbench timeout); `120,000` staged JSON files per session; `185–700 MB` monolithic delivery copies (`~370 GB` over `1,000` pubs); `update-reader.mjs` base64 IPC over `2 s` timeout; `~3.4 GB` eager Python trigram sets | `#1321` |

---

## 5. `GPT-6.3 Astra` coding-agent baseline (`#987` / `#1322`)

- **Verified availability (11 December 2026):** `gpt-6.3-astra` is live in local `codex-cli 0.177.1` on the included Codex subscription pool (`2/2` high-effort architectural explorations handed back cleanly on `e3ef8f8c`: `638 s` and `831 s`).
- **Calibration status:** `0` local rows exist yet for hand-back verification (`9` packets), textual diagnosis (`8` incidents), code/document review recall (`16` defects), or matched worker leaves (`1–3` leaves). Per `docs/operations/model-routing.md`, all `.codex/agents/` native defaults and cheap passing tiers remain unchanged until `#1322` runs the `$0` included-quota calibration suites.
- **Scope boundary:** Per owner clarification on 12 December 2026, `GPT-6.3 Astra` is evaluated strictly for coding-agent engineering routing (`#987` / `#1322`), not runtime gameplay play or strategic counsel.
