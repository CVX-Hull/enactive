---
owner: lead
status: historical
kind: review
date: '2026-12-26'
scope: 'Project history from d709f46b through 5549865e, engineering attempts and model catalog, public tests and their limits for long-horizon play (#1565)'
---

# What carried across campaigns and which engineering routes earned their place

## At a glance

The strongest advance was making it possible to stop, inspect and continue the same
game without handing tactics to an engineer. The hardest open question is what the
player does differently on the next day because of what happened on the first.
Reload, fact delivery, high retrieval scores and changing pixels each measure a
different part of that story. None alone answers it.

For engineering, small checked changes and blind comparisons still support the
existing worker defaults. The [task breakdown](#what-the-delegates-actually-did)
corrects stale denominators. The [catalog and public comparison](#catalog-and-public-comparison)
show where alternative starts are worth trying and why they do not establish local
review quality. [Model routing](../operations/model-routing.md) owns current advice.

## How the evidence changed the design

| Period and decision | Evidence that mattered | What follows |
| --- | --- | --- |
| October, who plays | The initial graphical harness (88dd8036), [mission integration](https://github.com/CVX-Hull/enactive/pull/158) and [executable procedures](https://github.com/CVX-Hull/enactive/pull/180) enabled longer attempts. [Fresh024](2026-10-24-independent-seven-day-twenty-fourth-attempt.md) reused procedures but lost observation and never reached its intended reload or ending. | Keep stops, missing observations and unsuccessful attempts visible. A later repair cannot complete the original attempt. |
| October to November, where interpretation lives | [PR #289](https://github.com/CVX-Hull/enactive/pull/289) removed semantic menu and phase eligibility. [Production play](2026-10-29-computer-control.md) demonstrated ordinary input, useful stock and separate save, reload and exit evidence. The [first layered alternative](https://github.com/CVX-Hull/enactive/pull/355) ended with the existing player retained. | Keep interpretation in the playing system. Neither another UI workaround in the harness nor a more elaborate player architecture follows from one tactical miss. |
| November, what memory buys | [Curator comparison](2026-11-12-p1-descriptive-completion-178.md) retained its cap failure. Recovery found fewer outdated or contradicted items alongside lower recall. [Withholding](2026-11-14-withholding-study.md) gave a null primary (+0.021, one-sided p 0.329). The narrower positive secondary changed both codebook and judges. [Six retained cases](2026-11-19-retained-memory-decision-791.md) lacked a scored actionable gap. [One trunk cue](2026-11-20-malvern-trunk-paired-replay-829.md) changed all four prompted proposals against zero of four controls. | Distinguish acquisition, timely availability, correct use and changed outcome. Count harm when an older claim competes with a correction. A proposal is evidence about choice only. |
| November, sustained play | [#896](2026-11-22-seven-day-campaign-896.md) crossed seven days with live curation, context cuts and handoffs on one customized character. [#998](2026-11-26-multi-day-standard-build-campaign-998.md) and [#1060](2026-11-28-fresh-world-continuous-memory-campaign-1060.md) tested standard builds. The latter includes a death during severe cold exposure. | General survival, resilience to an unfamiliar start and a causal memory effect remain separate questions. Pooling these attempts would hide different builds, policies and stopping rules. |
| December, what continues | [#1109](https://github.com/CVX-Hull/enactive/pull/1109), [#1198](https://github.com/CVX-Hull/enactive/pull/1198) and [#1340](https://github.com/CVX-Hull/enactive/pull/1340) changed planning, temporal evidence, spend and custody. [#1128](2026-12-01-wave2-live-validation-1128.md) separated structural success from failed hygiene alignment. [#1385](2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md) demonstrated repeated clean continuation. [#1424](2026-12-17-multi-start-authentic-campaign-stage2-1424.md) retained two overall failures despite survival. | Judge persistence independently of planning quality. For a self-chosen goal, later reuse, justified revision and deliberate abandonment can each be appropriate. Preserve contrary evidence. |
| December, when to remove complexity | [Ranked retrieval](2026-11-23-knowledge-retrieval-ablation-924.md) recovered two real misses. [Held-out retrieval](2026-12-15-multi-lineage-heldout-hybrid-mlx-colbert-retrieval-pilot-1423.md) did not justify a semantic dependency. [Sleep simulation](2026-12-15-aborted-actor-sleep-packet-inclusion-and-episode-sampler-simulation-1418.md) and [program screening](2026-12-15-unexposed-program-screening-a09e8060-1323.md) gave no-go decisions. [Tactical text probes](2026-12-14-epistemic-subtraction-probe-stage2-1408.md) could not reproduce the live failure. | Retain the negative controls and the stopping decisions. Neither more prompt tuning on the same text nor extra generated memory follows from these results. The [cleanup](https://github.com/CVX-Hull/enactive/pull/1451) removed spent study infrastructure. |
| December, what an observer can trust | Shared producer contracts, a real browser stack and admission rehearsal ([#1215](https://github.com/CVX-Hull/enactive/pull/1215), [#1218](https://github.com/CVX-Hull/enactive/pull/1218), [#1219](https://github.com/CVX-Hull/enactive/pull/1219)) addressed live drift. [#1461](2026-12-24-reference-campaign-1461.md) failed closeout and the frozen probe version. [#1548](2026-12-25-cdda-wilderness-clean-reload-campaign-1548.md) failed setup autonomy and evidence packaging. [#1558](2026-12-26-cdda-wilderness-clean-reload-campaign-1558.md) passed all four surfaces. | The [erratum](2026-12-26-wilderness-clean-reload-diagnosis-445.md) found retries despite no recovery, incomplete clock fallback and a last-delivery comparison at the wrong time for drained carry. A brief probe samples a window. In tools/spectator_probe.cjs, inspectRenderedBriefingText checks memory usage against the API, while a diagnostics screenshot alone establishes no value parity. |
| December, who judges the story | In the [prose comparison](2026-12-20-four-layer-chronicle-stage-b-and-video-storytelling-pivot-1467.md), a direct account could compete with a layered one. The owner [rejected the storyboard](2026-12-20-video-storyboard-stage-b-rejection-and-story-first-redesign-1471.md) and [accepted Episode One v13](2026-12-24-stage2-full-retrospective-closeout-and-cleanup-1475.md). | Measure owner watchability and source fidelity separately. Rebuilding a single accepted episode, transferring its compiler to a different visual grammar and shipping a viewer are different claims. Narrative quality stays downstream of play. |

### Organization and the cost of supervision

The October [workflow](2026-10-17-public-workflow.md) and [proportional CI](2026-10-24-proportional-ci.md)
exposed real host and fixture failures. After the [standards audit](https://github.com/CVX-Hull/enactive/issues/400),
[ADR 010 delivery](2026-11-08-streamlined-delivery-010.md) removed a generated control registry
and calendar checks. Successful full PR medians moved from 397 s (29) to 283 s (7).
The sample and task mix changed. A structural main check cannot be compared as a
full rerun. [One protected job](https://github.com/CVX-Hull/enactive/pull/1502)
subsequently allowed reuse of complete matching local validation.

The same principle applies to reading. The overview appeared in 184 log entries,
the decision log in 249 and the attempts ledger in 398. Churn alone says little about
value. The actionable example was an assertion of zero 5.6 reviews beside a summary
of eleven in the same routing guide. Keep measured counts in a dated snapshot, choices
in the route table, and host limitations with the launch instructions. For a new
agent the shortest path is task → route → exception or evidence if needed. For an
operator it is outcome → acceptance → original observation. The [work page retirement](https://github.com/CVX-Hull/enactive/pull/853)
and [tracker revision](https://github.com/CVX-Hull/enactive/pull/1553) already supply
the latter path. Another checklist, tracker or mandatory reviewer would add cost
without addressing that contradiction.

## What the delegates actually did

At 5549865e, 2,792 attempts over 282 issue numbers yielded 2,621 replies, 57 empty
replies, 55 timeouts, 39 runs recorded as `failed`, 19 refusals and
one unavailable route. The [configuration breakdown](assets/engineering-attempts-through-5549865e.csv)
contains all 216 observed combinations of task, role, host, requested model and effort.
It includes negative outcomes, aliases and retired routes. Each row in the
[original ledger](../../data/evaluation/coding-agent-attempts.jsonl) supplies the
specific issue, reason and disposition.

“Accepted” below gives passed / failed / unrecorded. “Clean” counts recorded passes
with zero repairs. Use includes merged work. The columns overlap. A timed-out
worker can leave a usable diff. Reviewers and explorers generally have no worker
acceptance field populated.

| Work across all roles | Replies / attempts | Timeouts | Accepted | Clean | Used | False reports |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Acceptance and design records | 15/15 | 0 | 13/0/2 | 11 | 15 | 0 |
| Bounded implementation from a written brief | 233/254 | 14 | 226/8/20 | 174 | 237 | 0 |
| Exploration that needs synthesis across files | 328/342 | 7 | 0/0/342 | 0 | 324 | 2 |
| Hard change across harness, protocol and bridge that must merge | 56/70 | 13 | 52/7/11 | 32 | 58 | 0 |
| Locating files and mechanical sweeps | 48/49 | 1 | 0/0/49 | 0 | 46 | 0 |
| Reading retained game frames | 24/25 | 0 | 0/0/25 | 0 | 22 | 0 |
| Reading run ledgers, logs and tables | 244/277 | 3 | 3/0/274 | 2 | 243 | 3 |
| Research on outside systems | 139/143 | 1 | 0/0/143 | 0 | 138 | 0 |
| Review of code | 421/457 | 7 | 0/0/457 | 0 | 418 | 0 |
| Review of documents | 1084/1130 | 9 | 0/0/1130 | 0 | 1000 | 7 |
| Shell, checks and Python tooling | 10/10 | 0 | 6/0/4 | 5 | 10 | 0 |
| Standards and pull-request prose | 19/20 | 0 | 17/2/1 | 13 | 18 | 1 |

### Where the averages mislead

- **Workers.** Bounded GPT-6.2 Sol Low passed cleanly 9/9 times. Medium returned
  97/97 with 88 passes, 5 failures, 4 unknown and 74 clean. Claude Sonnet 5.5 Medium
  returned 42/49 with 44 passes and 34 clean. Two of its seven timeouts passed.
  For hard work Sol High returned 43/44 with 31 passes and 10 unknown. Claude
  Opus 5.5 High returned 9/20 but passed 17, with 11 timeouts. Five expired at 2,400–2,401 s (rows 1892, 2227, 2399,
  2400, 2403). Four of those five passed. Inspect artifacts
  and rerun acceptance before discarding or trusting them. No randomized assignment
  separates scope and selection from model effects.
- **Matched work.** All eight attempts passed. Fable 5.2 won the blind prose choice
  (#811), Sol the bounded comparison (#834) and Sol High both hard changes
  (#1315 against 6.3 Astra, #1327 against Opus 5.5). Each is a single leaf per
  pairing. The [matched method](../operations/matched-runs.md) gives no estimate
  of general superiority from this sample.
- **Reviews.** Of 1,130 document rows, 414 were explorers. Issues #993 and #994
  alone contributed 497 rows. Across the full ledger 4,149 confirmed and 26 rejected
  findings measure adjudicated output, with no denominator of missed defects.
  [Recall replay](2026-11-25-reviewer-recall-replay.md) and [Astra calibration](2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md)
  measure detection on fixed commits. Repeated episode judgments in #1475 cannot
  expand that reference set. December reviewer timeouts comprised five at 420–600 s
  and a Sol ledger review at 901 s (#1339, row 2240). A 900 s limit is a starting
  allowance, never a completion guarantee.
- **Reliability.** Thirteen rows carry a false report. Six were the same retired
  route on #993. Of the five after row 2214, three came from #445. Sonnet 5.5
  Medium misread batch frequency and spend (2671 and 2673). Opus 5.5 Medium
  overstated knowledge carry (2674). Terra Medium missed stale issue text
  (2677) and Opus 5.5 High missed a phrase (2740).
  Verify time boundaries, cited text and arithmetic even after a confident reply.
  The [diagnosis set](2026-11-26-diagnosis-and-frame-reading-across-model-tiers.md)
  measures a different skill from finding a file.
- **Outside research and judging.** #1024 contributes 86 of 143 research rows.
  A returned answer is insufficient without the cited primary text. [Judge agreement](2026-11-26-judging-across-model-tiers.md)
  and [verification](2026-11-26-hand-back-verification-across-model-tiers.md)
  support economical checks against a fixed key. Neither substitutes for new labels,
  a lead decision or owner viewing.

### Which task needs which check

For a new change, a useful distinction is whether someone can independently
observe the promised outcome. [#1032](https://github.com/CVX-Hull/enactive/issues/1032)
put cheap starts behind checks. A lookup has an exact file location. A patch that
passes parsing might still measure the wrong event. A live diagnosis can involve
two clocks and a late publication. A video can meet mechanical thresholds yet
fail the owner viewing. These distinctions explain why an identical model does
not belong at the front of every row.

Specific failure modes also constrain the brief. In #1089 movement of the shared
checkout contaminated read-only results. In #1475 some usable work survived a
quota stop. In #445 a costs review assigned cumulative spend to failed attempts.
The [host guide](../operations/coding-agents.md#starting-a-delegate-on-any-coding-agent)
already covers checkout stability, timeout inspection and usage differences.
For cross-session work the highest-value brief detail is the exact object and
time being compared, such as “last confirmed publication before sealing” versus
“last version displayed during play.”

### Playing, curating and reading evidence

These roles have distinct inputs, budgets and consequences. A model name shared
with a coding agent does not transfer its score.

- **Player.** [Luna Low](2026-10-23-luna-responsiveness-seventeenth-attempt.md)
  wielded a knife and completed six one-tile moves under an earlier interface
  with software binding the targets. [DeepSeek V4.1 Flash through Pi](2026-10-25-pi-configuration-pilot.md)
  passed four compatibility requests, then exhausted a 20-request pilot with
  sequencing and runtime recovery failures. Neither ranks today's players.
  The [Terra check](2026-11-25-player-host-12-model-check-950.md) retained a
  failed fixture and two synthetic passes. Use the [player host](../operations/player-host.md)
  for the pinned Medium route. The [December alternatives](2026-12-18-post-1424-milestone-frontier-recheck-1456.md)
  are a dated screen. A comparison after [memory and context settle](../decisions/owner-decisions.md#route-changes-wait-for-memory-and-context)
  would keep curation fixed and measure safe, useful play per dollar and hour.
- **Curator.** The [arm definitions](../../data/curator/arms.json) distinguish
  Terra and Opus 5.5. The [Flex probe](2026-11-27-flex-tier-probe-1047.md)
  verified 20 of 20 Terra requests on two windows at half the corresponding
  default rates. The larger historical cost drop included a different workspace
  and token mix. The [owner decision](../decisions/owner-decisions.md#curation-cost-cadence-and-non-realtime-tier-1027)
  specifies quality, yield, savings and latency criteria for any successor
  shadow replay. That comparison remains deferred.
- **Evidence reader.** The [six-surface assessment](2026-12-15-decision-models-six-surface-assessment-1429.md)
  found no positive deaths among 240 validation examples. Disagreement can
  identify cases for human inspection. It cannot establish sensitivity without
  positive labels or justify moving a classifier into live control.

## Catalog and public comparison

Read 26 December 2026. These are account-visible choices at inspection time.
A picker entry cannot verify service, quota, wrapper compatibility or the model
ultimately used. The local CSV preserves requested names exactly.

| Host and source | Inventory | Local coverage and gaps |
| --- | --- | --- |
| Codex CLI 0.178.0, listed model cache and agent selector | GPT-6.3 Astra, 6.2 Astra and Sol, 6.1 Terra and Sol, 6 Astra, Sol and Luna, 5.6 Luna. All nine expose Low through Max. Non-Luna models also list Ultra, and 6.3 Astra lists Persistent. | The ledger covers 6.3 Astra, 6.2 Astra and Sol, 6.1 Terra and 6 Luna. The other four have no local rows. Hidden reserve, internal review and hidden 5.6 Sol/Terra entries are outside the picker. No extrapolation to Ultra or Persistent. |
| Claude Code 2.1.358, expanded interactive `/model` | Opus 5.6, 5.5, 5, 4.8, 4.7, 4.6. Sonnet 5.6, 5.5, 5. Fable 5.2, 5.1, 5. Haiku 5.5, 4.5. Default duplicates Opus 5.6. | Fourteen distinct choices. Only Opus and Sonnet 5.5/5.6, Fable 5.2 and Haiku 5.5 have exact-name rows. The alias `haiku` resolved to Sonnet in the [start probe](2026-11-25-delegate-start-probes.md). Opus 5.6 has only a locator smoke. Sonnet 5.6 has one smoke, three compositor workers and eleven episode reviews. |
| Antigravity CLI 1.6.4, `agy models` | Gemini 4 Neon, Hydrogen and Gemini Helium each Low/Medium/High/XHigh. Gemini 4 Carbon and Claude Opus/Sonnet 5.5 each Low/Medium/High. Orchestrator (Neon and Carbon). | 23 selectors. Orchestrators have no exact-name attempts. Keep tiered names and native aliases distinct. Argon, 3.8 Flash and GPT-OSS are historical. Helium High secondary review returned 12/12 on video, with no local worker result. A Claude start here has different quota and tools from Claude Code. |

The [22 December probes](2026-12-22-claude-56-guardrails-and-routing-update-987.md)
verified served names for the two locator calls. The [#1475 review](2026-12-24-stage2-full-retrospective-closeout-and-cleanup-1475.md)
found limited explicit attribution. Neither 2/3 worker replies (all three passed) nor
10/11 review replies establish general 5.6 calibration. A requested selector is
insufficient when the host can fall back. The new inspection used no paid API trial.

### Public work on the same hosts

[Artificial Analysis Coding Agent Index v2.1](https://artificialanalysis.ai/agents/coding-agents)
combines patch, terminal and codebase questions. The following is a grouped
calculation from its embedded data, restricted to 49 matching configurations
on 18 visible models on their own hosts. Efforts, scores and mean minutes
per task correspond left to right. Claude rows with default fallback describe
that complete route. Unlisted options have no matching result in this extraction.
The underlying agent builds can differ from this checkout's installed versions.

| Model | Effort | Index points | Mean minutes |
| --- | --- | --- | --- |
| Claude Fable 5.1 | max | 52.5 | 36.3 |
| Claude Fable 5.2 | low / medium / high / xhigh / max | 48.0 / 53.0 / 58.2 / 58.5 / 55.7 | 13.4 / 15.1 / 31.3 / 53.3 / 129.5 |
| Claude Haiku 5.5 | max | 29.6 | 77.4 |
| Claude Opus 5.5 | medium / max | 46.8 / 58.2 | 17.4 / 65.3 |
| Claude Opus 5.6 | low / medium / high / xhigh / max | 57.5 / 57.6 / 58.7 / 59.7 / 59.8 | 13.4 / 14.9 / 18.2 / 24.3 / 65.2 |
| Claude Sonnet 5.5 | medium / max | 29.5 / 56.3 | 11.1 / 86.8 |
| Claude Sonnet 5.6 | low / medium / high / xhigh / max | 48.5 / 50.2 / 53.6 / 57.2 / 57.3 | 12.9 / 15.4 / 17.6 / 24.1 / 42.1 |
| GPT-6 Astra | max | 53.1 | 26.0 |
| GPT-6 Luna | max | 25.9 | 23.5 |
| GPT-6.1 Sol | max | 52.2 | 21.9 |
| GPT-6.1 Terra | max | 48.6 | 28.1 |
| GPT-6.2 Astra | low / medium / high / xhigh / max | 35.6 / 49.1 / 52.3 / 53.1 / 53.5 | 7.8 / 11.6 / 15.8 / 16.5 / 25.1 |
| GPT-6.2 Sol | low / medium / high / xhigh / max | 37.2 / 45.4 / 47.5 / 49.8 / 48.6 | 7.2 / 8.4 / 10.6 / 12.6 / 17.5 |
| GPT-6.3 Astra | low / medium / high / xhigh / max | 34.4 / 50.0 / 53.6 / 53.6 / 55.3 | 6.1 / 8.1 / 10.5 / 14.4 / 22.7 |
| Gemini 4 Carbon | high | 55.5 | 33.6 |
| Gemini 4 Hydrogen | high / xhigh | 50.4 / 52.3 | 19.0 / 32.0 |
| Gemini 4 Neon | high / xhigh | 55.2 / 58.8 | 23.3 / 30.5 |
| Gemini Helium | low / medium / high / xhigh | 13.8 / 33.8 / 46.9 / 50.1 | 3.9 / 8.3 / 13.8 / 15.7 |

The [Codex summary](https://artificialanalysis.ai/agents/coding-agents/codex)
rounds Astra 6.3 Max to 55. The same snapshot puts High and Extra-high within
rounding distance for this index. The latter takes longer. Opus 5.6 Extra-high
and Max also nearly tie with widely different mean times. The Sonnet Medium gap
concerns coding tasks. The [vendor’s visual claims](2026-12-22-claude-56-guardrails-and-routing-update-987.md)
motivate a separate layout comparison on actual rendered output. Helium's
Low score cautions against generalizing from successful locator probes.
The [November snapshot](2026-11-26-coding-agent-model-evidence-reread.md)
remains evidence about the earlier configurations only.

Vendor checks on the same date help interpret the differences.

- [OpenAI's 6.2 comparison](https://openai.com/index/introducing-gpt-6-2-astra-sol/)
  reports Sol within half a point of Astra on FrontierCode at Max at about one
  fifth the task cost. [Astra 6.3](https://openai.com/index/introducing-gpt-6-3-astra/)
  reports 67.3% on Terminal-Bench 4.1. Neither setup measures detecting a stale
  acceptance predicate in a PR.
- [Anthropic's 5.6 comparison](https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6)
  gives 57.6% and 52.1% for Opus and Sonnet at Extra-high on FrontierCode Main.
  These differ from the independent host results. The [Fable comparison](https://www.anthropic.com/claude-fable-and-mythos-5-2)
  also shows effort matters. Do not splice release numbers into the index.
- [DeepMind's Helium card](https://deepmind.google/models/model-cards/gemini-helium/)
  reports 86.8 vs 58.5 F1 on long GraphWalks for Helium and Hydrogen, yet
  60.0 vs 59.7 on adjusted Terminal-Bench 4.1. Graph traversal cannot settle
  choice of a shell worker. The [Carbon card](https://deepmind.google/models/model-cards/gemini-4-carbon/)
  reports an older terminal version, another reason to keep the setups separate.
- Engineering availability cannot authorize a campaign route. [Flex guidance](https://developers.openai.com/api/docs/guides/flex-processing)
  describes wind-down without a confirmed retirement date there. An offline
  intervention with different background latency would need joint player and
  curator accounting. The two overlapping TLS deadlines in the Wilderness
  diagnosis are evidence of pre-dispatch delays, insufficient to attribute a tier failure.

## Research implications for authentic play

These are design inferences from the linked research read on 26 December, not
results on this game. The [Wilderness diagnosis](2026-12-26-wilderness-clean-reload-diagnosis-445.md)
is the local comparison point. Its 22 full briefings out of 26 occurred with
substantial character headroom. Two useful contrasts are the late bowl
publication and the earlier sighting ranked above a later pickup. More capacity
cannot recover evidence not yet published.

- **Separate availability, order and truth.** [MERIT](https://arxiv.org/abs/2609.05441)
  reports stale actions with both values present and a same-content ordering
  intervention. [Memory Trust Gap](https://arxiv.org/abs/2609.01852) finds recency
  can also favor stale advice. Test unchanged evidence reordered separately from
  a change in membership. A jug picked up later can coexist with a true earlier
  sighting. A refrigerator misidentified as a vehicle asks a different question.
  Static prompt interventions and synthetic tool tasks cannot prove play benefit.
- **Look for an action that actually needs the evidence.** [MINTEval](https://arxiv.org/abs/2605.18565)
  separates single-item recall from aggregation under updates. [Multimodal
  filesystem memory](https://arxiv.org/abs/2610.22686) reports gains with access
  to original observations and other changes together. For Enactive, isolate
  source recall from magnification and exclude answers already visible. The
  [local fixture assessment](../design/cdda-interface-comparison.md#is-a-pilot-worth-funding)
  found too little independent evidence for a discriminating comparison.
- **Test progress and cost together.** [NetHack+](https://arxiv.org/abs/2612.06161)
  balances two dimensions to avoid rewarding descent alone. Its checkpoint search
  changes the number of attempts. [LiveCraft](https://arxiv.org/abs/2611.40397)
  separates real-time screen play, pausing and higher-level tools, with a separate
  world-state verifier. Those mechanics and privileged scoring do not transfer.
  Compare elapsed time, visible consequences, recovery and later reuse of
  player-chosen capabilities. A safe wait may advance a commitment. Repeated
  opening of menus may simply undo an earlier action. Keep uncertain effects
  unscored and reaction-window evidence separate from turn-based timing.
- **Respect the deployment boundary.** [Guest graphics research](../research-game-local-control.md)
  leaves a working desktop and an unverified graphics stack as different constraints.
  A synthetic scene can expose hard-coded geometry cheaply. It cannot qualify
  custody, input isolation, a real title or human takeover.

## Scope and reproduction

The cutoff is 5549865e before this review. A one-off read of the following exports
grouped by state, state reason, number, date, changed files and text. The range
1–1564 was contiguous. The full inventories were scanned programmatically.
Close reading sampled turning points, negative decisions, high-comment threads
(including #164, #178, #319 and #329), large migrations, agent failures and recent
campaigns. This was neither a line-by-line review of every diff nor a new game,
image, provider or benchmark run.

```sh
git rev-list --count 5549865e
git log 5549865e --format= --name-only | sort | uniq -c | sort -rn
gh issue list --state all --limit 3000 --json number,title,body,labels,createdAt,closedAt,state,stateReason,url
gh pr list --state all --limit 2000 --json number,title,body,createdAt,mergedAt,closedAt,state,additions,deletions,changedFiles
gh api --paginate 'repos/CVX-Hull/enactive/issues/comments?per_page=100'
git show 5549865e:data/evaluation/coding-agent-attempts.jsonl
```

There were 874 commits, 708 issues (597 completed, 91 not planned, one duplicate,
19 open), 856 PRs (848 merged) and 1,320 issue-thread comments in the export.
The eight unmerged PRs were candidate #332 and probes #568 and #576–581.
The December PR cohort by UTC creation month contained 278 bodies with a
`Models:` substring out of 278. Presence does not establish correct attribution.
GitHub descriptions and dispositions are editable. Filter by number for the
historical population, and expect later changes to the texts and counts.

For the CSV, group the JSON lines by its first five columns without pooling
different hosts, effort names or aliases. Count hand_back, acceptance and outcome
literally, sum repairs and findings, count nonempty false_report, and take the
median of positive wall_seconds among handed_back rows. Repeated starts within
one row stay one attempt. Reaggregate counts over rows for task totals. The
snapshot excludes the attempts serving this review. The published matrix excludes credentials, subscription balances, frames and private transcripts.

For the public table a one-off reader concatenated the public page's JSON
script payloads, deduplicated agent rows by id, filtered to listed own-host
models, grouped by release and ordered by displayed effort. Values are
`100 * indexScore` and `mean.agentWallTimeSec / 60`, rounded to one decimal.
Raw page SHA-256 was
`371f5322766e89b7f8dd85d1afd793547dcad60197838740735a31fbdf925723`.
The page changes over time. The table preserves the readings, not the page.
Research inspection covered the cited release tables, model cards, guide and
paper abstracts, with selected full-text checks on MERIT, NetHack+ and LiveCraft.
No independent replication or confidence interval for model ordering is claimed.
