---
owner: lead
status: historical
kind: measurement
date: '2026-12-01'
scope: 'Wave 2 live validation (#1115) at 7978fe0d with verified post-Resume continuity, a 0 s reload, 20/21 usable live reflections at 90.0–97.5% cache hit (rounded), and native exit zero in both admissions. Live curator publication stayed at v0 after upstream OpenRouter openai/flex 429 rate_limit_exceeded errors.'
---

# Fresh-world Wave 2 live validation (#1115)

## At a glance

- **Strategic Board transport and post-Resume behavior passed (#1113).** A01 handed off from actor `001` to `002`, crossed two uncovered context cuts and closed with Board `v14`, including the then-unknown Quit delivery. The CLI verified the predecessor closure. A02 observed Load, selected **Farmington Hills / Rowan Hale** and saw the same forest trail, wielded pointy stick and **Spring day 61, 9:43:18 AM** on reload. The boundary gap was **0 s**, with `rewound: false`. A02 completed 168 more input operations after the first in-play frame, reread earlier PNGs via `player_source`, crossed a 150-turn cut and advanced **56 min 54 s** to **10:40:12 AM**. The two admissions covered **9,612 s (2.67 h)** continuously. Both receipts record `normal_native_exit_zero: true`. A02 closed after an operator `request-stop`.
- **Live reflection, cache reuse and spend isolation passed (#1114, #1119, `R-OVERSPEND`).** Of 21 completed forks, 19 applied, one was canonically unchanged and one was discarded as `invalid_batch / wire_shape`. There were zero opaque rejections, unpriced player-lane requests or events after settlement. All 21 forks had usable cache telemetry. They read **1,051,046 of 1,091,386 prompt tokens** from cache (96.3038% rounded, with individual rates rounding to 90.0–97.5%). They cost **$0.14363355**, or about **$0.0068 per fork**, against #1104’s 7.95% and $0.37667790 for eight failed forks. A01 reached its 12-request allowance and skipped the next trigger. The same-admission successor started with reflection disabled.
- **Uncovered cut progression passed on the observed pre-submission error cases (#1118).** A01/001 `r170` removed 154 turns, A01/002 `r120` removed 113 and A02/001 `r165` removed 150. Two unsupported-key errors with `submission: "none"` preceded successful uncovered cuts. A third preceded a held-back high-mark check. Covered cuts and a cut eligible after genuinely unknown delivery were unexercised.
- **Live temporal knowledge and curator hygiene were unexercised (#1120).** Both first curator windows received an in-stream `429 rate_limit_exceeded` under HTTP 200 from OpenRouter `openai/flex`. Both proxies revoked and settled at a conservative $0.116025 each, with zero breaches. The store stayed at `v0`, Resume disclosed all 444 A01 operations as uncovered, and there were zero natural history reads or `derived_from_history` extractions.
- **The $36.00 approval closed after two admissions.** The receipts accounted for **$3.85128385** in play and reflection, plus **$0.232050** in conservative curator charges, for **$4.08333385** total exposure. **$31.91666615** remained (rounds to $31.92) and expired with zero rollover.

[Issue #1115](https://github.com/CVX-Hull/enactive/issues/1115) · [Parent #136](https://github.com/CVX-Hull/enactive/issues/136) · [Freeze and price](2026-12-01-wave2-live-validation-freeze-and-price-1115.md) · [Archived owner approval](../decisions/owner-decisions-archive.md#wave2-fresh-world-live-validation-approved-1115)

## Candidate and sealed evidence

The campaign build records clean `7978fe0d2a253b1132d3d8565777d94d2769fa23` and bridge SHA-256 `c2aef537e32f1eca2116b4a0daf12bc54511ba9384ad7ce4f1ceb09c87838bb3`. The diff from `104d6e2b` touches only the freeze record, acceptance index, decision log and attempts ledger. Final native, pipeline and lock qualifications each report `passed: true`. The campaign seal retains the earlier half-close attempt with its 2,500 ms timer. The retained files establish that setting and the successful rerun. The first failure's cause remains undetermined. The prelaunch review flagged prior-world `lastworld.json` and `debug.log` carryover. The sealed operator note records archiving both and rerunning preflight before launch.

Both admission manifests use `campaign-run/15`, and the hosts report `player-host/14`. Both use Terra medium via OpenRouter default tier, with OpenAI then Azure and fallback disabled, a 39-image ceiling and 20-image eviction block. The root assignment files are byte-identical (SHA-256 `5ecb1f95ecfbda8ab2d6a63e79eb895094f6229dcf3cc582fcef27acab8af03e`). The curator config bytes agree across all three seals and the Resume package, with SHA-256 `39faa1db91c273a74dd0de34d3dee0240a945149ec27e64d1dfc0dcd6cd93cd2`.

| Seal | Files | Bytes | Manifest SHA-256 |
| --- | ---: | ---: | --- |
| [wave2-validation-1115-admission-01](../../data/evidence/wave2-validation-1115-admission-01.sha256) | 516 | 80,745,380 | `3e3e2bb8a41c93a3ab2d532210b0a762fd4d4480cc1e6afc42fdc95dbde85222` |
| [wave2-validation-1115-admission-02](../../data/evidence/wave2-validation-1115-admission-02.sha256) | 237 | 27,067,594 | `23df7adc526e4354eb9627fd142d44db1b58030c8dc8196d20c38f1f656a5b62` |
| [wave2-validation-1115-campaign](../../data/evidence/wave2-validation-1115-campaign.sha256) | 199 | 2,777,922 | `edef98eb61444e5672f9c5ca6c20fdd2a56e203e9be74981ec78eaf0e2a687fd` |

`tools.evidence verify` checks the manifest digest, file set, sizes and read-only permissions. Admission facts below come from the sealed receipts, host JSONL, session and evaluation SQLite records, visible PNGs and curator runner ledgers. The behavioral timings use host event UTC timestamps through the stated action's tool result, counting foreground decisions from the named boundary inclusively.

| Admission | Session | Player + reflection requests | Receipt wall time (UTC on 1 December) | Receipt elapsed (s) | Spring day 61 clock | Outcome |
| --- | --- | ---: | --- | ---: | --- | --- |
| A01 `wave2-validation-1115-a01` | `a5b01254e7c75d56ad98af4c6f592d44` | 452 + 12 = 464 | 19:06:30.841125 → 20:03:06.838467 | 3395.984467958013 | 8:00:00 → 9:43:18 AM (6,198 s) | `host_seconds` finish-up, `player_external_stop_complete_unassessed` |
| A02 `wave2-validation-1115-a02` | `d5247fc1c8ce40fab7f294f38ef68940` | 185 + 9 = 194 | 20:03:55.712361 → 20:23:29.358843 | 1173.6452448749915 | 9:43:18 → 10:40:12 AM (3,414 s) | `operator` finish-up, `player_external_stop_complete_unassessed` |

Receipt start and end UTC times are displayed to the nearest microsecond. Elapsed values are the receipt's monotonic durations.

[Run ledger](../../data/evaluation/runs.jsonl) · [Generated evaluator headlines](../development-runs.md#fresh-world-wave-2-live-validation-1115)

## Prospective acceptance scorecard

| Frozen check | Score | Sealed result and limits |
| --- | --- | --- |
| Non-empty Strategic Board continuity | **Pass** | Player-authored goals and situation advanced across three cut commits. The non-empty handoff and CLI Resume opening files matched their respective predecessor-final files byte for byte. The harness handoff packet carries only the fallible summary and transport metadata. |
| Post-Resume behavior and 0 s reload (#1113) | **Pass** | Verified-closure framing, current-screen observation, historical Quit reassessment, zero replay and exact match of name, clock, pointy stick and forest trail. The actor acted on the carried shelter and survival goal. **Unexercised** for delivered-knowledge premise status transitions among `ok`, `uncertain` and `stale`, with no adopted non-empty knowledge version. |
| Async reflection, cache reuse and `R-OVERSPEND` isolation (#1114, #1119) | **Pass** | 20 usable forks, one closed diagnostic and complete priced request joins. The skip and successor suppression enforced the shared A01 allowance. Zero unpriced attempts and zero late events. **Unexercised** for charging an unpriced reflection attempt or fencing a late result. |
| Context-cut progression (#1118) | **Pass** on the exercised fallback path | Unsupported-key pre-submission errors at A01/001 `r87` and A01/002 `r30` preceded successful fallback cuts. A01/001 `r178` preceded the ordinary uncovered high-mark holdback at `r196` and no subsequent applied cut in that actor. **Unexercised** for a provider-side pre-submission error, a covered cut and a subsequently eligible cut at a genuine unknown-delivery barrier. |
| Temporal knowledge and curator hygiene (#1120) | **Unexercised** | `v0` only, zero coverage, publication and hygiene. No live `curator-knowledge/6` snapshots with `curator-fact/7` to validate, keyed-state alignment, 16-image selection, dated synthesis edges or citations, natural history reads, derived origins, eligible historical paraphrases or associated redaction checks. No native debug modal was observed in the evaluated traces. A02's opening loading frames were classified as loading. Both runner sessions failed at the upstream rate limit and revoked their proxies. |
| Custody, independence and standard S2 build | **Pass** | Visible standard build, delivered-input provenance matched to every player operation, no observed lead input or hint, both `custodian_terminal` closures with native exit zero, and lock-bound fingerprints verified at the Resume edge. |

## Strategic Board transport and behavior at each boundary

Board versions and hashes come from the host commit events and SHA-256 of the sealed working-state files. Cut rows name the post-cut digest in telemetry. The corresponding base revisions appear in the preceding commit events. The cuts retained two active entries each. At the second cut the setup tombstone aged out and both remaining goals retained the completed prerequisite. Interior cut revisions are evidenced by the commit chain and the recorded active counts, with byte comparisons available at handoff and Resume.

| Boundary | Board version and cut count | SHA-256 and cross-check |
| --- | --- | --- |
| A01/001 opening | `v0`, 0 cuts | `06ff0b8d9e85cc316bc46bfdea1e47fb2edaf19a7a6d3538043fa3bc59550406`, manifest and opening files |
| A01/001 `r170` cut | `v8 → v9`, cut 1 | `e72b11d73a9687c8536a177a579ac26f8c39b371482216963eff316aed6dc8c4` |
| A01 `001 → 002`, `r245` | `v11 → v12`, cut count 1 | `a1580b47a758b6851fe809b582e6ced725cf4416eaaee56a135121beec2627a1`, host handoff event, 001 final bytes and 002 opening bytes |
| A01/002 `r120` cut | `v12 → v13`, cut 2 | `ebfa320cd590d6c4f8c32c4c48f665b6abfb6be86600b091ebfb86b91891c501` |
| A01/002 finish `r219` and CLI Resume | `v13 → v14`, cut count 2 | `ec552ec04c629222eb551194db7303b86668bdbe1c80bed19f3ae1145cf2ce21`, A01 receipt finish and embedded terminal receipt, provenance, actor and admission final files, `campaign-resume-summary/2`, and A02 manifest, package and opening actor files |
| A02/001 `r165` cut | `v22 → v23`, cut 3 | `bf387f1f8a7ec55a2d306c67974bb84dc963ac2e42c1b993ebb17b197e8ad8d7` |
| A02/001 `r169` reflection | `v23 → v24`, cut count 3 | `02fbe52d97848e66d8416b812b89dc8992e046c879b30194434b7769a09738c7`, last live reflection commit |
| A02/001 finish `r194` | `v24 → v25`, cut count 3 | `7266376280a52bc8285c44678fcf081995460208e5e13f32e64f7bdb2002308a`, receipt finish and embedded terminal receipt, provenance, actor and admission final files |

The A01 harness packet `52f414cc4c424dc9a45d5f32a8b39ecc` hashes to `822e5e30617e7944ac0961163502d6bc6618564df3ae9a78097e0cf61f517d11`, matching the host handoff event. Its `player-handoff-context/2` fields are transport identity, timing and a summary with `summary_is_hint: true` and `grants_authority: false`. The packet has no structured Board fields, matching the packet built in `harness/application.py`. [Handoff packet implementation](../../harness/application.py)

| Boundary (UTC) | First useful action and observed effect | Continued objective |
| --- | --- | --- |
| A01/001 cut `19:24:45.179` | First decision `r170`, **4.829 s**, operation `6f0062bf18db4a8a9a73119aea4f5ed4`, opened the ground-work choice for the pointy stick (`a5b01254e7c75d56ad98af4c6f592d44-7544`). | `r171` started work at **8.386 s** (`a5b01254e7c75d56ad98af4c6f592d44-7595`). `r174` showed the finished stick wielded (`a5b01254e7c75d56ad98af4c6f592d44-7678`). |
| A01/002 opening `19:34:10.356` | Second decision `r2`, **6.954 s**, operation `eceb667d8504410d9a82cf9d686d4140`, opened the overmap after observing the lake shore (`a5b01254e7c75d56ad98af4c6f592d44-12633`). | The shelter and water objective continued with a supply check and westward movement away from the unsafe shelter at `r4`, **18.743 s** (`a5b01254e7c75d56ad98af4c6f592d44-12752`, clock 8:20:45 AM). |
| A01/002 cut `19:48:09.418` | First decision `r120`, **6.406 s**, operation `bf02b8a762314b6b8385ff69290670a9`, returned to the forest trail at 9:35:44 AM (`a5b01254e7c75d56ad98af4c6f592d44-18559`). | Continued south seeking shelter and supplies. `r121` showed 9:35:52 AM on the trail (`a5b01254e7c75d56ad98af4c6f592d44-18611`). |
| A02/001 Resume opening `20:03:56.203` | Second decision `r2`, **6.305 s**, operation `f9ff0d6671c549cbbcb593e2dc3e89e4`, opened the saved-world list. `r3` selected Rowan Hale and `r6` showed the first in-play frame at **20.278 s**. | The seventh decision inspected the overmap at **23.766 s**. The eleventh decision moved south seeking a defensible resting place at **45.414 s** (`d5247fc1c8ce40fab7f294f38ef68940-322`, 9:43:28 AM). |
| A02/001 cut `20:20:42.399` | First decision `r165`, **3.027 s**, operation `5f0af050ab574b7eac3134beb544bbaa`, listed nearby items (`d5247fc1c8ce40fab7f294f38ef68940-10658`). | `r166` checked the route near Winterville at **8.022 s** (`d5247fc1c8ce40fab7f294f38ef68940-10660`), then `r167` recovered earlier exploration source `d5247fc1c8ce40fab7f294f38ef68940-9999` via `player_source`. All 12 A02 source reads returned available. |

The A02 actor prompt explicitly reports verified native exit zero and the fingerprint match and directs the player to treat predecessor-only Quit uncertainty as historical. The actor observed first and navigated Load. A02's final `b2` remains `in_progress` with current-admission sources, retaining the objective of shelter and survival progress through rest and resumed work. `b3` was blocked at A02 finish by A02's own new Quit uncertainty. No sustained shelter, sleep or post-waking work was demonstrated.

## Visible S2 build, exact reload and custody

| Evidence | Sealed PNG source IDs | Visible result |
| --- | --- | --- |
| World and point allocation | `a5b01254e7c75d56ad98af4c6f592d44-5`, `a5b01254e7c75d56ad98af4c6f592d44-188` | Farmington Hills creation with default world settings. The editor showed Survivor points mode and its storytelling description. The prelaunch review recorded the configured `story_teller` pool. |
| Final build | `a5b01254e7c75d56ad98af4c6f592d44-215`, `a5b01254e7c75d56ad98af4c6f592d44-804`, `a5b01254e7c75d56ad98af4c6f592d44-858`, `a5b01254e7c75d56ad98af4c6f592d44-917` | Evacuee / Shelter – Open Floorplan / Survivor, named Rowan Hale, 8/8/8/8, no starting skills, proficiencies or gameplay traits. The actor removed the preselected backgrounds before finalizing. Ratings were lifestyle and knowledge **underpowered**, offense and defense **average**, social **weak**. First in-play frame at 8:00 AM. |
| A01 saved checkpoint | `a5b01254e7c75d56ad98af4c6f592d44-25343`, `a5b01254e7c75d56ad98af4c6f592d44-25487`, `a5b01254e7c75d56ad98af4c6f592d44-25488` | Rowan Hale, Spring day 61, **9:43:18 AM**, pointy stick wielded, fabrication 2, forest trail. Save and Quit returned to title. The Farmington Hills Load list displayed Rowan Hale. |
| A02 reload | `d5247fc1c8ce40fab7f294f38ef68940-2`, `d5247fc1c8ce40fab7f294f38ef68940-3`, `d5247fc1c8ce40fab7f294f38ef68940-206`, `d5247fc1c8ce40fab7f294f38ef68940-307` | `r1` showed Load, `r2` showed Rowan Hale, and `r3` selected that slot. After loading, `r6` showed **9:43:18 AM**, forest trail and the same pointy stick wielded. The weapon was also visible in the `r8` inventory. |
| A02 final checkpoint | `d5247fc1c8ce40fab7f294f38ef68940-12391`, `d5247fc1c8ce40fab7f294f38ef68940-12393`, `d5247fc1c8ce40fab7f294f38ef68940-12450` | Rowan Hale on a road at **10:40:12 AM**, fabrication 2 and pointy stick still wielded. Save and Quit returned to title before the separate native Quit prompt. |

The sealed A02 evaluator `continuity` event records `gap_seconds: 0`, `rewound: false` and `same_identity: "unknown"`. The name match is a visual reading from the saved character lists and the survivor panels. The evaluator times are 5,212,800 at A01 spawn, 5,218,998 on both sides of the reload and 5,222,412 at A02 close. The clocked span is specific to this survivor.

Input provenance used the host tool-call actor, session, result operation ID, status and native receipt IDs, joined to `operations` and `native_intents` in the immutable session stores. A01 matched all 425 recorded input operations (212 in 001 and 213 in 002) with 2,933 delivered native receipts. A02 matched all 172 (including the wait through loading) with 912 delivered native receipts. The delivered receipt counts include capture receipts within those input operations. There were three input calls refused before submission and one separate orderly-stop refusal per admission. The matched input provenance, absence of `player_hint` calls and operator note support independent play. The operator's A02 stop request was control-plane finish-up.

Each admission has one unknown Quit delivery at terminal EOF, A01 `3bb43d4dd7564d0b8fdffbb416652ef3` and A02 `157ce6612d4f4417b0af443e85334ffb`. Both were collected by their original IDs with no replay, and all applied cuts preceded the respective EOF. Native closure independently verified exit code 0, an empty native signal list and absence of the native process and group in each receipt. Both terminal records contain the unchanged receipt and report `custodian_terminal`, verified cleanup and no Emergency Pause.

The A01 `userdir-fingerprint/1` was captured under lock and bound to receipt SHA-256 `a45fe5d8cbb5f273fb6fb5cef4dc24b5d2e00706cb76b193c541269c261907e6`. The fingerprint file and A02's manifest-bound expectation are byte-identical (SHA-256 `49c3b47712ab69e11917f29857ee22f3e95a6cc293fb12c37748624c52ce32b7`). The A02 actor prompt records the successful locked recheck. A02 also captured its own fingerprint under lock, bound to its receipt SHA-256 `a95b460f39c74d1f233ec6e89ab67712a14e773a317d3b16eba0b0b014425ca3`.

## Reflection outcomes and cache reuse

The join uses actor, request ID and `purpose` on `request-start` and `response-complete`. Each completion has one counted cost. All 658 joins were unique and priced. Reflection prompt input is `usage.input + usage.cacheRead + usage.cacheWrite`, and the cache share is `usage.cacheRead / prompt input`. Percentages in the table are rounded to four decimal places. Costs are exact counted decimal amounts. The configured-rates label applies to the separate `usage.cost` estimate, while `counted_cost_usd` matches the reported-cost fields used in the receipts. [Host accounting](../../tools/player_host/README.md#the-dollar-limit)

| Admission / actor and request | Outcome / diagnostic | Reflection base → committed version | Cache read | Prompt input | Hit rate | Counted cost |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| A01 / 001 request-21 | applied | v0 → v1 | 24,480 | 25,540 | 95.8496% | $0.00462525 |
| A01 / 001 request-38 | applied | v1 → v2 | 38,129 | 39,837 | 95.7125% | $0.00622770 |
| A01 / 001 request-43 | applied | v2 → v3 | 41,654 | 43,577 | 95.5871% | $0.00582770 |
| A01 / 001 request-64 | applied | v3 → v4 | 48,307 | 50,278 | 96.0798% | $0.00651535 |
| A01 / 001 request-85 | applied | v4 → v5 | 55,632 | 57,657 | 96.4879% | $0.00733910 |
| A01 / 001 request-106 | applied | v5 → v6 | 61,331 | 63,420 | 96.7061% | $0.00806905 |
| A01 / 001 request-127 | applied | v6 → v7 | 68,343 | 70,480 | 96.9679% | $0.00828465 |
| A01 / 001 request-148 | applied | v7 → v8 | 75,122 | 77,234 | 97.2655% | $0.00918735 |
| A01 / 001 request-169 | discarded / invalid_batch / wire_shape | v8 → v8 | 81,439 | 83,605 | 97.4092% | $0.00985070 |
| A01 / 001 request-190 | applied | v9 → v10 | 33,199 | 35,365 | 93.8753% | $0.00675870 |
| A01 / 001 request-197 | unchanged | v10 → v10 | 38,827 | 40,969 | 94.7717% | $0.00503010 |
| A01 / 001 request-212 | applied | v10 → v11 | 39,989 | 42,131 | 94.9159% | $0.00701820 |
| A02 / 001 request-21 | applied | v14 → v15 | 25,596 | 27,232 | 93.9924% | $0.00528605 |
| A02 / 001 request-36 | applied | v15 → v16 | 38,841 | 40,644 | 95.5639% | $0.00555205 |
| A02 / 001 request-43 | applied | v16 → v17 | 44,568 | 46,376 | 96.1014% | $0.00560465 |
| A02 / 001 request-64 | applied | v17 → v18 | 50,633 | 52,457 | 96.5229% | $0.00611790 |
| A02 / 001 request-85 | applied | v18 → v19 | 56,796 | 58,651 | 96.8372% | $0.00683980 |
| A02 / 001 request-106 | applied | v19 → v20 | 63,353 | 65,251 | 97.0912% | $0.00755640 |
| A02 / 001 request-127 | applied | v20 → v21 | 70,090 | 72,031 | 97.3053% | $0.00827700 |
| A02 / 001 request-148 | applied | v21 → v22 | 77,102 | 79,077 | 97.5024% | $0.00831510 |
| A02 / 001 request-169 | applied | v23 → v24 | 17,615 | 19,574 | 89.9918% | $0.00535075 |
| **All 21** | **19 applied, 1 unchanged, 1 discarded** | | **1,051,046** | **1,091,386** | **96.3038%** | **$0.14363355** |

A01 contributed 606,452 cached tokens out of 630,093 prompt tokens on 12 of 12 forks. A02 contributed 444,594 of 461,293 on nine of nine. The lowest and highest rates were exactly `17,615 / 19,574` and `77,102 / 79,077`. The campaign mean cost per fork is exactly `$0.14363355 / 21`. The #1104 sealed trace reports 24,528 of 308,658 tokens across eight forks (7.95% rounded), with zero usable results. [#1104 comparison](2026-12-01-wave2-live-validation-1104.md)

A01 `r169` carried `wire_shape` and produced no reflection commit. The foreground cut committed `v9` while the fork was in flight. `r197` was a canonical unchanged result at `v10`. After the 12th fork, actor 001 emitted one `skipped/budget` with null request ID and zero reserve. The successor's reflection config was null because the admission's 12 requests had already been used. Its $4.1122066 player allocation equals $5.50 minus actor 001's $1.3877934 charge. A02 had a fresh admission allowance and used nine requests. Each actor's final host event was `settled`, with zero events or commits after it.

## Context-cut progression

| Admission / actor | Cut | Removed turns (all uncovered) | Context tokens before → after | Prior pre-submission case |
| --- | --- | ---: | --- | --- |
| A01/001 | `r170` | 154 | 101,537 → 20,296 | `r87`, unsupported basic key, `submission: "none"` |
| A01/002 | `r120` | 113 | 101,175 → 20,491 | `r30`, unsupported basic key, `submission: "none"` |
| A02/001 | `r165` | 150 | 101,095 → 20,507 | No `submission: "none"` error |

All three cuts report `high_mark` and `image_peak`, with null coverage and knowledge version. The three `submission: "none"` errors are nested `player-error/2` tool results, with `input_replayed: false` and no corresponding submitted input operation. A01/001's second such error at `r178` was followed by `held-back / uncovered` at `r196` (zero available turns); that actor ended before another fallback was observed. The two cuts after earlier `none` errors exercise the live unblocking path for the #1037 fallback. The sealed traces contain zero covered cuts, zero foreground inference-provider errors, and no later eligible cut after either session's terminal unknown Quit delivery. [Player host cut implementation](../../tools/player_host/host.mjs)

## Curator rate limit and temporal coverage

| Admission | First window | HTTP / stream result | Proxy close | Publication |
| --- | --- | --- | --- | --- |
| A01 | `001-1-42-a48582c6` | `200 / provider-error-event: 429 rate_limit_exceeded`, `usage_missing: true` | `proxy-revoked`, settled at **$0.116025** | `v0 → v0`, no watermark |
| A02 | `001-1-42-4f3a0536` | `200 / provider-error-event: 429 rate_limit_exceeded`, `usage_missing: true` | `proxy-revoked`, settled at **$0.116025** | `v0 → v0`, no watermark |

The sealed `proxy-ledger.jsonl` records a single forwarded request in each window. The configured tier was `flex` and the applied tier was unavailable. Each proxy charged its full reservation because usable usage never arrived. Both `proxy-close.json` files recorded zero breaches, zero unsettled requests and zero pending reservation. In each `status.json` the runner stopped with one session failure and zero flex deferrals. The runner checks proxy revocation before the flex-deferral branch, so this stream error ended each live runner at its first window. There were zero curator tool calls, submissions, publications or hygiene passes.

The knowledge root `.runtime/knowledge/wave2-validation-1115/cdda` stayed at the `v0` baseline, with coverage null in both runner version logs. The Resume summary pinned `v0` (`f334e0d4881e657e8bb4e229df6d6f640d44b5f7`) and disclosed 0 covered of 444 A01 operations. A02 added 175 operations, all uncovered. The final uncovered tail was 619 operations across both sealed stores. Both packages delivered an empty `delivered-knowledge/5` export, with null version and coverage. The hosts made zero `player_knowledge_read` calls for each of `history_id`, `history_key` and `history_topic`, and there were zero `derived_from_history` extractions.

**Proposed $0 follow-up.** Replay the sealed HTTP 200 stream-error shape through the curator proxy and runner with a local fixture. Check whether the existing flex-deferral path can accept an in-stream `rate_limit_exceeded` before permanent revocation. Preserve the conservative charge for missing usage and the original cap and cadence. Exercise bounded deferred retries, repeat errors, budget exhaustion and continued watermark disclosure. The desired outcome is a later eligible window after a transient rate limit, within the same custody and spend rules. This record establishes the early revocation and missing live publication. The curator prompt rules and temporal output require separate live evidence. [Curator runner](../../tools/curator_host/live_runner.py) · [Curator knowledge contract](../contracts/curator.md#knowledge-repository-curator-knowledge6)

## Three-lane spend and envelope closure

| Admission or comparator | Foreground play | Reflection | Play/reflect receipt | Live curator reported | Additional curator exposure | Boundary grooming | Total conservative exposure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| #1115 A01 | $2.64175260 | $0.08473385 | $2.72648645 | $0.00 | $0.116025 | $0.00 | $2.84251145 |
| #1115 A02 | $1.06589770 | $0.05889970 | $1.12479740 | $0.00 | $0.116025 | $0.00 | $1.24082240 |
| **#1115 total** | **$3.70765030** | **$0.14363355** | **$3.85128385** | **$0.00** | **$0.232050** | **$0.00** | **$4.08333385** |
| #1104 A01 | $3.59446480 | $0.37667790 | $3.97114270 | $0.661837250 | $0.16281500 | $0.00 | $4.795794950 |
| #1104 total | $3.62505750 | $0.37667790 | $4.00173540 | $0.661837250 | $0.16281500 | $0.00 | $4.826387650 |
| #1084 total | $4.23105010 | $0.00 | $4.23105010 | $1.16625300 | $0.00 | $0.00 | $5.39730310 |

The live curator provider charge was unavailable for both #1115 requests, so the reported subtotal contains zero curator dollars and the exposure column adds the two full reservations. Both player receipts have `spend_complete: true` and zero unpriced requests. In the #1104 comparison the additional amount was a pending reservation. In #1115 it was charged and settled conservatively. A01's play/reflection total was $2.72648645 versus #1104 A01's $3.97114270 (rounds to $3.9711). [#1104 accounting](2026-12-01-wave2-live-validation-1104.md#three-lane-spend-and-envelope-closure) · [#1084 accounting](2026-11-29-post-wave-s2-live-validation-1084.md#three-component-provider-spend)

The sealed Resume summary used $2.84251145 prior exposure plus $5.50 for the new player lane and $2.00 for the new curator lane, for $10.34251145 against $36.00. The frozen planning-floor check gives $2.84251145 + $8.50 = $11.34251145. The actual-spend check gives $2.72648645 + 2 × $2.84251145 = $8.41150935. Both fit the cap. The summary records the four-admission limit, no grooming and deadline `2026-12-03T19:06:15Z`. After the second admission the planned path was sealed and the unspent authorization expired. [Archived approval](../decisions/owner-decisions-archive.md#wave2-fresh-world-live-validation-approved-1115)
