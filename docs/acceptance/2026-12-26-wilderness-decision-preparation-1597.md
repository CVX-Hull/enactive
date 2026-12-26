---
owner: lead
status: historical
kind: measurement
date: '2026-12-26'
scope: 'Offline qualification of one proposed Wilderness Benchmark start for two owner decisions (#1597, #1589)'
---

# What can the owner decide before play?

## At a glance

**The [two choices](../design/multi-day-progress.md#two-decisions-for-1589)
are ready for review. Neither is approved.** The selected source passed
the offline checks below. The [preparation decision](../decisions/owner-decisions-archive.md#prepare-wilderness-decisions)
covered $0 work only. No game launch, live package, funding, inference,
account change or replication. No new gameplay evidence.

The financial decision concerns the entire allowance. Even the opening
requires $37 at the proposed settings. A projected $17 in charges cannot
establish affordability. The lead compared key headroom and available
credits above any automatic purchase threshold privately during preparation only.
[Billing remains with the owner](../decisions/owner-decisions.md#owner-manages-billing-lead-tracks-inference).
No balance, billing setting or key detail is published. Keep funding on
hold until the existing-credit condition is established for admission.

## Candidate checked

Clean source `e33203dba34fc6bbf37a1a84f6bbf060bd971f79`. The lead
retained the checks and separate input examples under local
`.runtime/decision-fit` and the build reports under
`.runtime/computer-builds/<commit>`. No launch manifest, grant, claim
or live directory was created for #1589. The selected campaign is
`campaign-run/20` under [supervision](../operations/campaign-supervision.md).
The deciding player is the supervised Pi host via Node
`tools/player_host/run.mjs`. The lead supervises without game input.

| Input | Selection and verification |
| --- | --- |
| Game | Prepared CDDA 0.I-1 at [the pin](../../native/upstream.json). Executable SHA-256 `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8`. Wrapper matched `wrapper_source`. Fullscreen off, mouse enabled. Prepared JSON listed zero-point Wilderness and Survivor. Combined visible compatibility and rating remain untested. |
| Initial files | Preserve the old userdir outside the active path before a future fresh start. Seed only base_colors, fonts, imgui_style and options JSON in config. SHA-256 prefixes in order were `68f1d347`, `733b161e`, `75305d88`, `132c5f3d`. Nothing was reset. |
| Player | OpenRouter `openai/gpt-6.1-terra` Medium, default, OpenAI then Azure only, 60 s timeout, 16,384 output. Route `29838460` with inert loopback placeholder, regenerated MCP template `1d4c451e`. Offline `run.mjs validate` accepted both. |
| Curator | Same model and effort, OpenAI Flex, OpenAI standard after two deferrals, two windows and 600 s cooldown. Keep 40/60 steps, hygiene, live publication and 420 s drain. [Runner](../../tools/curator_host/live_runner.py) accepted the configuration and resolved both tiers. |
| Fresh state | Use `wilderness-benchmark-1589` for both operator labels. New knowledge root under `.runtime/knowledge/` with that basename. Empty export `ab95c6fe`, empty plan `b867f2d0`, source index without ancestors `d33be8e9`. Never copy another survivor's state. |

For reproduction, take the [#1558 inputs](2026-12-25-cdda-wilderness-clean-reload-freeze-and-pricing-1558.md)
as templates. Change only the curator knowledge root, then world,
derived `lineage_key` and curator file digest in the lineage template.
Write sorted two-space JSON with final LF. SHA-256 prefixes were
`db05cb0d` for the curator and `96651e38` for lineage. The latter
passed `validate_lineage_config`. Its canonical bytes with LF hash to
`305fafd6`. Use the full canonical digest for binding. Regenerate
the empty inputs with `write_package_continuity` and the empty knowledge
export. These prefixes identify the preparation samples only. Require
full hashes, fresh identities, an unoccupied lineage, current inputs,
the exact clean source and the matching adapter at any approved freeze.

## Assignment and operator controls

Context was the unmodified guide (`0970cde8`). Joined the complete
Benchmark profile (`a61b7183`), the [assignment block](../design/multi-day-progress.md#player-assignment)
and the four unquoted paragraphs of clause 2 with one blank line
between parts and a final LF. The last part matched the prior exit
text. The 6,248 UTF-8 bytes hashed to
`911e7ac23fd5ea22d3405fa3b1838f6a5ba867f1056caa3a8e77968caaa923a8`.

Reused the [profile fixture](../../tools/player_host/test/llm-surfaces-matrix.test.mjs)
in a local copy with that preview as the Benchmark input. Checked
the full trimmed assignment in the first user message on all four
requests, including after the forced cut. The system and tool prefix
stayed identical across requests and profiles. The stale-plan reminder
and stop ID remained visible. The binding narrows optional traits to none,
expires at control and excludes fallback. The initial preview did not
explicitly forbid a restart after death. The revised text makes death
terminal and prohibits replacement. Both previews passed the wire check. The inherited reference to
carried anchors requires none. No scoring, target or spending instructions
enter the assignment. No shared prompt, tool, trust boundary or curator
change. These checks exercise serialization. Model compliance is open.

- Built with `tools/build_computer.py` against prepared Resources on macOS.
  Clean build, bridge `485f6b36`, fixture `021ed29b`. Sequential
  `tests.computer_native_check`, `tests.computer_pipeline_check` and
  `tests.computer_lock_check` each reported `passed: true`. Separate SDL
  fixture only. No real takeover or game inputs.
- All six `test_live_path_dress_rehearsal.py` cases passed with
  `ENACTIVE_REQUIRE_BROWSER=1`, including compiled SDL and Seatbelt
  for both lanes. The five Chromium spectator probe cases passed.
  Stand-ins also exercised independent Pause after viewer loss.
  These cannot establish a future live sample or uninterrupted visibility.
- 157 focused Python cases passed across that Pause case, OpenRouter
  and run ledger. Another 41 covered LLM surfaces and host neutrality.
  Nine Node matrix and serialization cases passed before the separate
  assignment check.
- About 94 GiB free by `df -k`. Pillow WebP available. Keep the
  [capacity assumptions](2026-12-26-wilderness-benchmark-feasibility-1588.md#capacity-and-price),
  59 images, block 20, 60k/20k cuts and 32,768 reserved tokens.
  Pin every frame. The 1 GiB finish threshold is separate from the
  10 GiB free-space check. Protected images can still exceed the wire
  limit. The [validator](../../tools/campaign_package.py) exempts the full
  source index from the ordinary 1 MiB limit. The host's projection is
  bounded separately. Recheck actual growth before Resume.

## Replaying the scorecard

Full evidence verification passed. Repeated the [sealed pair procedure](2026-12-26-wilderness-benchmark-feasibility-1588.md#what-replay-established)
against #1558 with fresh evaluator stores and ran
`tools.eviction_prefix_replay` on the same pair. Both complete-session
checks passed. Finalized records yielded 75,523 game seconds, no gap or
rewind, automatic identity unknown. Live closing v15 differed from opening
v17. Drained v17 matched frozen v17. The visible survivor comparison
remains essential. No prior verdict changed.

Read finalized `metrics` with immutable SQLite and exposure from
`endurance_eval`. Use [the seven measures](2026-12-26-visible-progress-1568.md#recomputing-the-seven-measures)
for the new evidence. The following whole-session checks include
closeout and do not establish useful work.

| Measure | Opening | Resume |
| --- | ---: | ---: |
| Changed frames, none excluded | 494/500 | 570/580 |
| No-effect runs meeting threshold / longest unchanged streak | 0 / 1 | 0 / 2 |
| Two-frame loops / longest | 0 / 0 | 0 / 0 |
| Stall notices | 0 | 0 |
| Outside-play runs, count and median / p95 / max | 93, 2 / 9 / 19 | 115, 2 / 11 / 15 |
| Completed decisions per receipt hour | 500 in 2,804.4 s (642/h) | 580 in 3,516.3 s (594/h) |

The seventh measure uses observed mid-window image eviction across
both sittings. One in 537 + 675 foreground attempts gives 0.83 per
thousand. There were 24 applied cuts and two missing foreground usage
records. For new evidence, report active spans and exclusions, inspect
the actual date transition and align the first eligible plan revision,
production, cut or Resume and later effect to visible frames.

## Funding boundary

Rechecked the [public endpoint rows](https://openrouter.ai/api/v1/models/openai/gpt-6.1-terra/endpoints)
against the tracked table (`d3d6dcb8`) for all three routes, both
prompt tiers, four token classes and context limits. Apply the
[workspace conditions](2026-12-26-wilderness-workspace-fees-1595.md),
including the broker's search exclusion. No assumption of a cache hit,
Flex discount or successful service.

Repeated the [reserve cases](2026-12-26-wilderness-price-coverage-1593.md#finish-and-one-possible-resume)
in temporary test ledgers with a loopback stand-in and the selected
inputs. The $14 stop latched once at $8.50424 settled plus two full
holds, even after release. Three full finish exposures fit. The fourth
was refused. All three routes
held $2.74788 each. Simulated usage settled separately. With one full
finish exposure, $8.50 ordinary spend passed by $0.00424 and $8.51
failed by $0.02576. Two left $3.50424 of reserve and failed. Exactly
9,000 seconds left failed. This verifies the proposed arithmetic at $0.
Only the real verified ledger could admit a successor.
