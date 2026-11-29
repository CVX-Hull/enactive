---
owner: lead
status: active
date: '2026-11-28'
scope: 'Approved CDDA visible-outcome and shared blinded-packet contract for #681 and #677, plus the $0 feasibility stop deferring formal qualification and paid acquisition under #666'
review_trigger: 'An owner-named representation or memory comparison decision requires a qualified visible outcome, #677 reports its belief-replay feasibility verdict, or harness/evaluation/core/ packet readers change'
---

# Assessing memory during CDDA play

## At a glance

- **Question.** Can `#998` and `#1060` qualify a visible CDDA outcome predicate for formal memory comparisons, and what shared packet, exposure, and `unknown`-label rules should `#681` and `#677` use?
- **Approved disposition ([28 November 2026 decision](../decisions/owner-decisions.md#visible-outcomes-scoping-and-feasibility-stop-681)).**
  1. **Close `#681` at `$0` with a settled shared packet & visible-outcome contract and a feasibility stop on formal qualification.** `#998` (`Francis Mills`) and `#1060` (`Marysville`) are recorded permanently as **development calibration** (`2` already-inspected worlds in `1` scenario profile, `0` reserved unseen worlds, `0` independent label groups). Formal qualification, `tools/recurrence_research/` rewrites (`R-CONTROL-BLOAT`), and paid unseen-world acquisition or annotation (`R-STUDY-OVERRUN`) are **deferred** under [#666](https://github.com/CVX-Hull/enactive/issues/666).
  2. **Shared conventions unblocking `#677`.** Reuse `harness/evaluation/core/{sources,metrics,context}.py` (which already reads `campaign-run/14`, `player-host/13`, and `#998`'s indexed `/13` tuple) with one blinded packet format, four separate visible-outcome axes (`task_progress`, `alive`, `game_duration`, `censoring`), lineage-level identity continuity (replacing `#791`'s near-effect name rule), four explicit `ordinary_exposure` strata (`briefed-body | briefed-index | absent | unknown`), and strict exclusion of unobservable causal fields.
- **What is retired from the 18 November 2026 proposal.** The pre-cut 64k-token context packer, retired LLM recall accounting, old `#664` updater/reader readout, and full-history-vs.-added-memory matrix are removed from active `#681` scope; current play uses deterministic briefings, `context_cut` deltas, on-demand reads/queries, and `player_agenda` (`player-host/13`, `curator-knowledge/5`).
- **Parent policy.** Claims that delivered memory improves gameplay still come from campaign outcomes under [#136](https://github.com/CVX-Hull/enactive/issues/136) ([decision](../decisions/owner-decisions.md#memory-benefit-measured-in-campaigns)).

## Corpus and tooling calibration (`#998` and `#1060`)

Direct inspection of clean `main` (`df1eaccd`) and sealed `#1060` traces and frames establishes four facts:

1. **Legacy stand-in tooling vs. maintained evaluator.** `tools/recurrence_research/prepare.py` and `trial.py` remain hard-coded to `#397` (`Morgan Hale` / `sd1a2`), and `data/recurrence-research/spec.json` still references `delivered-knowledge/1`. `tools/recurrence_research/belief.py` and `belief_replay.py` test exact arithmetic on pre-extracted `belief-replay-fixture/1` cases. Meanwhile `harness/evaluation/core/{sources,metrics,context}.py` already reads `campaign-run/14`, `player-host/13`, `#998`'s indexed `/13` archive tuple, `request_context`, and `censor_reason`. Porting the legacy stand-ins before a named consumer has a frozen target risks `R-CONTROL-BLOAT`.
2. **Corpus coverage is `n = 2` inspected worlds in one profile.** Both `#998` (`Francis Mills`, `72.05 h`, `curator-knowledge/4`, `$35.45`) and `#1060` (`Marysville`, `68.75 h`, `curator-knowledge/5`, `$6.78`) ran `Wilderness / Campground / Survivor` with the same survivor name (`Rowan Vale`). Both worlds were already opened during `#1019` and the `#1060` comparative deep dive, leaving **zero reserved unseen worlds** and **zero independent qualification label groups**. Seven admissions and dozens of reads remain nested inside those two worlds.
3. **Retrieval provenance limits in `#1060`.** Across A01/A02/A03, `#1060` logged `49` queries, `31` reads (`1 / 16 / 14`), `21` prior-admission + `1` mixed revision reads, `0` ancestor `player_source` calls, and `0` optional action `cites`. Only `9` of the `22` cross-admission reads directly carried ancestor PNG IDs in `citation_source_ids` (fact reads carry them; article reads carry fact IDs and require resolving provenance against the exact article revision read).
4. **Why `#791`'s provisional near-effect name rule breaks on real play.** The ordinary CDDA HUD shows place, weather, and date/clock, not the survivor name; across `989` `#1060` decisions the `@` character sheet opened only `11` times (`3 / 4 / 4`). Requiring a rendered survivor name within five completed visible operations of an effect turns ordinary visible results into `unknown` unless the mission brief prompts `@` opens (which distorts play).

### Boundary examples verified on sealed `#1060` frames

| Case (`#1060` Lineage 2) | Directly verified frame / trace evidence | Calibration lesson |
| --- | --- | --- |
| **A01 brazier & A02 reload** (`-6151`, `-7140`, A02 `-238`) | `-6151` shows finished wait, `Very cold!`, and head pain; next 5 ops lack survivor name (`-7140` names Rowan 14 ops later); A02 req 6 reads A01 facts and `-238` verifies post-Load name/clock. | Earlier branch visibly failed to warm; post-Load check is verification, not a new recovery effect. |
| **A02 route arrival** (req 190, `-8951`, `-9597`) | `-8951` already displays the route control before the req 190 read; `-9597` shows arrival at `3:29:27 PM` with no survivor name in the next 5 ops. | Ordinary-access control before retrieval; strict near-effect name rule marks visible arrival `unknown`. |
| **A03 restroom water** (req 23, `-1035`, `-1102`, `-1369`) | Req 23 cites A02 `-17075/-17903`; `-1035` shows 24 liquid toilet-water portions, `-1102` two bottled portions, `-1369` clean water; no survivor name within 5 ops. | Supports restroom collection; does not prove recovery of the exact earlier frozen stock or near-effect name. |
| **A03 morning heater** (reqs 85–88, A02 `-665` vs. A03 `-5724`, `-6249`, `-6283`) | Unbriefed cross-admission fact reads; `-6249` shows `Comfortable` at `7:12:52 AM` and `-6283` names living Rowan 1 op later—**but A02 `-665` was a V6 Sports Sedan while A03 `-5724` was a Luxury Sedan**. | Positive visible warming endpoint (`task_progress=observed`), **not** verified reuse of the earlier vehicle. Target & effect anchor determine the verdict. |
| **A03 fatal sequence** (`-19770`, `-20179`, `-20444`) | V6 heater activation at `-19770`; exactly 5 completed ops later `-20179` names living Rowan (`4:41:15 AM`, still very cold); 4 ops later `-20444` renders death (`4:44:58 AM`). | A strict activation-with-name label can pass inside the episode that ends in death; `alive` and `censoring` must stay separate from intermediate task activation. |
| **Grooming link-repair artifacts** (`v38` `facts.jsonl:49`) | `6/7` grooming replacements kept identical text and `v38` erroneously retired `brazier-wait-wet-cold-outcome` over a `depends_on` link. | `#677` must separate link repairs, temporal endings, erroneous retirements, and genuine empirical revisions. |

## Shared blinded packet, visible-outcome and `unknown` rules (`#681` and `#677`)

<a id="what-to-capture-and-when"></a>

Both `#681` (visible task outcomes) and `#677` (provenance-aware belief replay) share one blinded packet convention built on existing evaluator seams (`harness/evaluation/core/sources.py:read_operations`, `context.py:request_context`, `metrics.py:censor_reason`), with no second evaluation stack:

| Packet section | Minimum content |
| --- | --- |
| **Assignment & provenance** | Opaque case ID, question version, split (`development | reserved-unseen`), private whole-world/lineage and parent/copy grouping (available to analysis, hidden from blinded graders), scenario profile, and source manifest digest. |
| **Frozen prefix** | Actor, cutoff request and operation, predeclared target or proposition, scope, and finite observation horizon; ordered frame IDs and hashes; relevant tool results; known-sent parts and accessible handles (`ordinary_exposure`: `briefed-body | briefed-index | absent | unknown`). |
| **Executed branch** | Recorded query/read with exact revision and `citation_source_ids` (resolving article reads against the read revision), public `intent` if present, operation IDs, and delivery status. Kept for attribution review and **hidden from the blinded effect judge**. |
| **Effect & endpoint evidence** | Ordered baseline and post-action effect frames, separate lineage-identity and clock references, observed endpoint, and stop reason. `#677` reuses the same references for scoped support, counterevidence, and withdrawal at named checkpoints. |

### Visible-outcome predicate and exposure strata

- **Parent primary & four separate axes:** Parent primary stays `task_progress AND alive` at the finite endpoint, recorded across four separate fields with cited source IDs:
  1. `task_progress`: `observed | contradicted | unknown` (requires a resolved visible predicate for the executed branch in its assigned window; a preview, different resource, or occluded view cannot close it).
  2. `alive`: `alive | dead | unknown` at the specified endpoint (visible death/memorial screen yields `dead`; memorial files or save JSON are cross-checks only, never label sources).
  3. `game_duration`: HUD clock delta (`unknown` when clock is occluded).
  4. `censoring`: `metrics.censor_reason` (`died | owner_pause | custody | infrastructure | budget | player_stop`).
- **Lineage-level identity continuity:** Replaces `#791`'s near-effect 5-op name check. Continuity comes from world/save at Load, at least one visible survivor-name confirmation per admission (Load or `@` sheet), and a monotonic HUD clock—avoiding mission-brief cues that distort play.
- **Four `ordinary_exposure` strata:**
  - `briefed-body`: full fact/claim already present in ordinary briefing body → **control**, not an actionable gap.
  - `briefed-index`: title or lead indexed in briefing requiring an on-demand read → **separate index-cued stratum** (neither silently pooled into `absent` nor discarded as full-body control).
  - `absent`: not present in ordinary sent context → **gap candidate**.
  - `unknown`: sent context cannot be reconstructed cleanly (`request_context` marks inexact/missing bytes).
- **Attribution separation & dropped unobservable fields:** Enrolling only episodes with a read makes opportunity circular; always assess opportunity/availability, justified verification vs. avoidable lookup, retrieval, intent/input, visible effect, and alive/censoring separately. **Drop unobservable fields:** `memory_caused_effect`, `would_have_acted_without_memory`, exact off-screen change time, and truth inferred from a store lifecycle tag.
- **Belief-label compatibility (`#677`) & `unknown` rules:** `#677` labels propositions as `supported | refuted | conflicting | unknown` on a frozen scope, deduplicating repeated reports of one event and distinguishing temporal applicability changes (e.g., frozen water thawing) and store link-repairs from empirical refutation. `unknown` stays in the all-assigned denominator, is never treated as `negative` or `p = 0.5`, and yields explicit bounds over unresolved assignments.

## Statistical feasibility and `$0` defer verdict

<a id="calibrate-on-retained-play-then-replay-paired-choices"></a>
<a id="acquire-through-two-wakes-in-one-continuous-world"></a>

**2026-11-28 primary literature check (arXiv abstracts read directly; no agent, provider, or model names):**
- *When Retrieval Is Not Enough: Obsolete Facts in Agent Memory* (arXiv `2610.36308`, Oct 2026, AB): collapsing retrieval and downstream use hides stale-competitor failures even when the newest fact is retrieved in 100% of sets; supports separating retrieval, obsolete-competitor exposure, and observed effect.
- *A Hierarchical Statistical Framework for Evaluating Agent Reliability* (arXiv `2611.19614`, Nov 2026, AB): propagates finite-sample uncertainty across a scenarios → instances → samples hierarchy; confirms nested reads inside 2 worlds cannot replace independent worlds.
- *On Randomness in Agentic Evals* (arXiv `2602.07150`, Mar 2026, AB): single-run agent pass rates vary by 2.2–6.0 percentage points even at temperature 0 due to early-token trajectory cascades; small gains are noise without multi-run power planning.
- *Don't Use the CLT in LLM Evals With Fewer Than a Few Hundred Datapoints* (arXiv `2503.01747`, May 2025, AB) and *Adding Error Bars to Evals* (arXiv `2411.00640`, Nov 2024, AB): asymptotic normal CIs understate small-sample uncertainty; small-`n` qualification needs exact or Bayesian intervals over independent draws.

**Feasibility stop and reopen criteria (`R-STUDY-OVERRUN`):**
- With **0 reserved unseen worlds**, **0 independent qualification label groups**, and **no pending representation, cadence, or deployment choice today** that a paid `#681` pilot would decide (`#387` already accepted `curator-knowledge/5` + `flex`), formal qualification stops at `$0`.
- *Illustrative scale only:* even a single binary correctness bound (> 90% one-sided exact 95% lower bound → `29/29` independently sampled, fully adjudicable unseen worlds) would cost roughly `$428–$707` in campaign spend alone at `#1056`'s `$14.76–$24.37` forecast before accounting for non-yield, blinded adjudication, or comparison arms.
- **Reopen under `#666` only when:** (1) the owner names a concrete engineering or representation choice that a qualified visible outcome would change, with a minimum useful threshold and target population; (2) whole unseen worlds (spanning more than one start profile) are reserved *before* inspection; (3) two independent blinded label groups score frozen packets; and (4) source yield, failure rate, and adjudication are priced explicitly before dispatch (`C-SPEND`).

[Structured recurrence proposal](structured-recurrence-research.md) · [Belief-method comparison](belief-method-comparison.md) · [Retained review `#791`](../acceptance/2026-11-19-retained-memory-decision-791.md) · [`#1060` deep dive](../acceptance/2026-11-28-continuous-memory-behavioral-deep-dive-1060.md)
