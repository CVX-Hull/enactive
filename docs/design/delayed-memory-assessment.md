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
- **Approved disposition ([28 November 2026 decision](../decisions/owner-decisions.md#visible-outcomes-scoping-and-feasibility-stop-681), narrowed [4 December 2026](../decisions/owner-decisions.md#grooming-pause-closeout-recurrence-and-horizon-2026-12-04)).**
  1. **Settled shared packet and visible-outcome contract and `$0` feasibility stop on formal qualification.** `#998` (`Francis Mills`, 4 admissions) and `#1060` (`Marysville`, 3 admissions; plus 1 aborted `Culebra` setup kept in campaign accounting) are recorded permanently as **development calibration** (`2` already-inspected worlds in `1` scenario profile, `0` reserved unseen worlds, `0` independent label groups). Formal qualification and paid unseen-world acquisition or annotation (`R-STUDY-OVERRUN`) stay **deferred** under [#666](https://github.com/CVX-Hull/enactive/issues/666), and legacy `tools/recurrence_research/` is scheduled for deletion in `#1187` (any future work reuses `harness/evaluation/core/`).
  2. **Shared conventions for `#677`.** Reuse `harness/evaluation/core/{sources,metrics,context}.py` (which already reads `campaign-run/14`, `player-host/13`, and `#998`'s indexed `/13` tuple) with one three-view blinded packet contract, four separate visible-outcome axes (`task_progress`, `alive`, `game_duration`, `censoring`), lineage-level identity continuity (replacing `#791`'s near-effect name rule), four explicit `ordinary_exposure` strata (`briefed-body`, `briefed-index`, `absent`, `unknown`), and strict exclusion of unobservable causal fields.
- **What is retired from the 18 November 2026 proposal.** The pre-cut 64k-token context packer, retired LLM recall accounting, old `#664` updater/reader readout, and full-history-vs.-added-memory matrix are removed from active `#681` scope; active play uses deterministic briefings, `context_cut` deltas, on-demand reads/queries, and the Strategic Board (`player-host/14`, `curator-knowledge/6`).
- **Parent policy.** Claims that delivered memory improves gameplay still come from campaign outcomes under [#136](https://github.com/CVX-Hull/enactive/issues/136) ([decision](../decisions/owner-decisions.md#memory-benefit-measured-in-campaigns)).

## Corpus and tooling calibration (`#998` and `#1060`)

Direct inspection of `main` and the sealed `#998` and `#1060` evidence records ([`#998` record](../acceptance/2026-11-26-multi-day-standard-build-campaign-998.md), [`#1060` record](../acceptance/2026-11-28-fresh-world-continuous-memory-campaign-1060.md), [`#1060` deep dive](../acceptance/2026-11-28-continuous-memory-behavioral-deep-dive-1060.md)) establishes four contract constraints:

1. **Legacy stand-in tooling vs. maintained evaluator.** `tools/recurrence_research/prepare.py` and `trial.py` remain pinned to `#397` (`Morgan Hale` / `sd1a2`), `data/recurrence-research/spec.json` still references `delivered-knowledge/1`, and `belief.py` / `belief_replay.py` test exact arithmetic on pre-extracted `belief-replay-fixture/1` cases. Meanwhile `harness/evaluation/core/{sources,metrics,context}.py` already reads `campaign-run/14`, `player-host/13`, `#998`'s indexed `/13` archive tuple, `request_context`, and `censor_reason`. Porting legacy stand-ins before a named consumer has a frozen target risks `R-CONTROL-BLOAT`.
2. **Calibration corpus coverage is `n = 2` inspected worlds in one profile.** The seven gameplay admissions — four in `#998` (`Francis Mills`, `72.05 h`, `curator-knowledge/4`, `$35.45`) and three in `#1060` Lineage 2 (`Marysville`, `68.75 h`, `curator-knowledge/5`, `$6.74` of `$6.78` campaign total; the remaining `$0.04` is the aborted `Culebra` L1 setup kept visible in campaign accounting) — all ran `Wilderness / Campground / Survivor` with the same survivor name (`Rowan Vale`). Both worlds were already opened during `#1019` and the `#1060` deep dive, leaving **zero reserved unseen worlds** and **zero independent qualification label groups**.
3. **Retrieval provenance limits.** In `#1060`, fact reads carried ancestor PNG IDs in `citation_source_ids` whereas article reads carried fact IDs and require resolving provenance against the exact article revision read (`9/22` cross-admission reads carried direct PNG IDs; `0` ancestor `player_source` calls and `0` optional action `cites` occurred).
4. **Why `#791`'s provisional near-effect name rule breaks on real play.** The ordinary CDDA HUD shows place, weather, and date/clock, not the survivor name (`@` opened only `11` times across `989` `#1060` decisions). Requiring a rendered survivor name within five completed visible operations of an effect turns ordinary visible results into `unknown` unless the mission brief cues `@` opens (which distorts play).

### Boundary lessons verified on sealed `#1060` frames

Detailed frame logs live in the [`#1060` deep dive](../acceptance/2026-11-28-continuous-memory-behavioral-deep-dive-1060.md). Six verified cases constrain the contract rules below:

| Case (`#1060` Lineage 2) | Verified boundary condition | Rule required in this contract |
| --- | --- | --- |
| **A01 brazier & A02 reload** (`-6151`, `-7140`, A02 `-238`) | `-6151` shows finished wait, `Very cold!`, and head pain; survivor name appears 14 ops later (`-7140`). A02 req 6 reads A01 facts; `-238` checks post-Load identity/clock. | Earlier branch visibly failed (`contradicted`); post-Load verification is not a new recovery effect. |
| **A02 route arrival** (req 190, `-8951`, `-9597`) | `-8951` already displays the route control before the req 190 read; `-9597` shows arrival at `3:29:27 PM` without a survivor name in the next 5 ops. | Classify already-rendered screens as `briefed-body` controls; move identity to lineage continuity. |
| **A03 restroom water** (req 23, `-1035`, `-1102`, `-1369`) | Req 23 cites A02 `-17075/-17903`; frames show restroom toilet-water collection and clean water, with no survivor name in the next 5 ops. | Scope target predicate to what frames prove (collection), not unverified recovery of exact earlier frozen stock. |
| **A03 morning heater** (reqs 85–88, A02 `-665` vs. A03 `-5724`, `-6249`, `-6283`) | Cross-admission fact reads indexed in the delivered `v26` cut briefing at request 68 (read at reqs 85 and 87); `-6249` shows `Comfortable` and `-6283` names Rowan 1 op later — **but A02 `-665` was a V6 Sports Sedan while A03 `-5724` was a Luxury Sedan**. | Keep `briefed-index` distinct from `absent`; require exact target identity match (`observed` for warming, not verified reuse of the earlier vehicle). |
| **A03 fatal sequence** (`-19770`, `-20179`, `-20444`) | V6 heater activation at `-19770`; 5 completed ops later `-20179` names living Rowan (`4:41:15 AM`, still very cold); 4 ops later `-20444` renders death (`4:44:58 AM`). | Keep `alive` and `censoring` separate from intermediate task activation, and fail the primary conjunction on verified death. |
| **Grooming link-repair artifacts** (`v38` `facts.jsonl:49`) | `6/7` grooming replacements kept identical text and `v38` erroneously retired `brazier-wait-wet-cold-outcome` over a `depends_on` link. | `#677` must distinguish link repairs, temporal endings, and erroneous retirements from empirical refutation. |

## Shared blinded packet, visible-outcome and `unknown` rules (`#681` and `#677`)

<a id="what-to-capture-and-when"></a>

Both `#681` (visible task outcomes) and `#677` (provenance-aware belief replay) share one blinded packet contract built on existing evaluator seams (`harness/evaluation/core/sources.py:read_operations`, `context.py:request_context`, `metrics.py:censor_reason`), with no second evaluation stack. One sealed packet exposes **three role-scoped views** so replay methods cannot see future frames and blinded graders cannot see treatment or session grouping:

| Packet view | Intended reader | Required content | Explicitly withheld |
| --- | --- | --- | --- |
| **Prefix-only replay view** | `#677` belief / replay methods | Opaque case ID, question version, cutoff request and operation, predeclared proposition or target, scope, finite observation horizon, ordered prefix frame aliases and hashes, pre-cutoff ordinary tool results and extractions, and pre-cutoff ordinary sent-context state. | All post-cutoff frames, executed branch, action outcomes, stop reason, private world/lineage grouping, and raw source/session IDs. Predictions must be frozen before any later view is opened. |
| **Blinded grading view** | Blinded effect and belief graders | Opaque case ID, question version, predeclared target or proposition, scope, finite horizon, **treatment-neutral executed action and delivery evidence** (operation sequence, normalized input/action receipts, and delivery status), ordered baseline and post-action frames under **opaque per-packet frame aliases**, and anonymized lineage-identity and HUD-clock reference aliases. | Query/read logs, store revisions, citation/exposure metadata, arm or method identity, raw source/session IDs (which leak session grouping), and any pre-populated outcome verdict or stop-reason label. Graders derive outcomes solely from the supplied frames and delivery evidence. |
| **Private attribution view** | Offline evaluator and analysis only | Split (`development`, `reserved-unseen`), whole-world/lineage and parent/copy grouping, scenario profile, source manifest digest, opaque-alias-to-raw-`source_id` map, recorded query/read with exact revision and `citation_source_ids` (resolving article reads against the read revision), public `intent` if present, `ordinary_exposure` stratum, and `metrics.censor_reason`. | Never shown to replay methods or blinded graders. |

### Visible-outcome axes, conjunction, and `unknown` rules

- **Four separate axes with frozen positive, negative, and `unknown` evidence:**
  1. `task_progress` (`observed`, `contradicted`, `unknown`):
     - `observed`: confirmed action delivery on the executed branch and post-action frames within the assigned finite window visibly satisfy the predeclared predicate on the declared target/entity (a preview, different resource/entity, or occluded view cannot satisfy it).
     - `contradicted`: the executed branch attempted the action (or reached the window horizon without interruption) and post-action frames visibly establish the negation or failure of the predeclared predicate on the declared target.
     - `unknown`: no relevant action occurred (including early stop or censoring before attempt), post-action frames are occluded or missing before resolution, target identity cannot be verified against the predeclared target, or lineage identity/clock continuity is missing or contradictory.
  2. `alive` (`alive`, `dead`, `unknown`):
     - `alive`: final in-window frame shows active play (non-death HUD/play state) with intact lineage continuity.
     - `dead`: visible death or memorial screen rendered on a player-visible frame (memorial files or save JSON are cross-checks only, never label sources).
     - `unknown`: terminal state is occluded, missing, or lineage continuity is missing or contradictory.
  3. `game_duration`: HUD clock delta in game time (`unknown` when either endpoint clock is occluded or non-monotonic/contradictory).
  4. `censoring`: `metrics.censor_reason` (`died`, `owner_pause`, `custody`, `infrastructure`, `budget`, `player_stop`, `operator_stop`, or `none` when `metrics.censor_reason` returns `None`).
- **Parent primary conjunction (`task_progress AND alive`):**
  - `pass` only when `task_progress == observed` AND `alive == alive`.
  - `fail` whenever **either** `task_progress == contradicted` **or** `alive == dead`. A verified death (`alive == dead`) fails the conjunction even when `task_progress` is `unknown`, while each independently supported axis remains recorded separately.
  - `unknown` only when neither axis fails and at least one axis is `unknown`.
- **Lineage-level identity continuity:** Replaces `#791`'s near-effect 5-op name check. Continuity comes from the world/save at Load, at least one visible survivor-name confirmation per admission (Load or `@` sheet), and a monotonic HUD clock — avoiding mission-brief cues that distort play. Missing or contradictory lineage anchors force `task_progress` and `alive` to `unknown` unless a visible death/memorial screen independently establishes `alive == dead`.
- **Four `ordinary_exposure` strata across all pre-cutoff ordinary carriers:** Evaluated over every ordinary carrier available to the actor at the pre-lookup cutoff — delivered briefing body/index, prior handoffs and `context_cut` deltas, working-plan/`player_agenda` state, prior ordinary tool results, and already-rendered screens:
  - `briefed-body`: the full fact or claim is already directly visible in any ordinary pre-cutoff carrier → **control**, not an actionable gap.
  - `briefed-index`: only a title, handle, or index pointer to the record appears in an ordinary pre-cutoff carrier (requiring an on-demand read to recover its body, as in the A03 `v26` request-68 cut briefing before requests 85/87) → **separate index-cued stratum** (neither silently pooled into `absent` nor discarded as full-body control).
  - `absent`: complete pre-cutoff ordinary carrier content is reconstructible (`request_context` exact and backing carrier text/frames persisted) and none of those carriers contain the claim or an index pointer to it → **gap candidate**.
  - `unknown`: pre-cutoff ordinary context cannot be reconstructed cleanly — either `request_context` marks inexact/missing parts **or** `request_context` supplies only privacy-bounded SHA-256 digests/metadata ([player-host telemetry](../contracts/player-host-telemetry.md)) without the persisted carrier content needed to rule out presence (missing content prevents a ruling of `absent`).
- **Attribution separation and dropped unobservable fields:** Enrolling only episodes with a read makes opportunity circular; assess opportunity/availability, justified verification vs. avoidable lookup, retrieval, intent/input, visible effect, and alive/censoring separately. **Drop unobservable fields:** `memory_caused_effect`, `would_have_acted_without_memory`, exact off-screen change time, and truth inferred from a store lifecycle tag.
- **Belief-label compatibility (`#677`) and scoring sets:** `#677` labels propositions as `supported`, `refuted`, `conflicting`, or `unknown` on a frozen scope, deduplicating repeated reports of one event and distinguishing temporal applicability changes (e.g., frozen water thawing), erroneous retirements, and store link-repairs from empirical refutation. Consistent with [belief-method comparison](belief-method-comparison.md#scoring-and-missing-observations), every assigned packet stays in the **coverage denominator** and **worst-/best-case bounds** over `unknown` assignments (`unknown` is never treated as `negative` or `p = 0.5`), while primary numeric Brier loss is evaluated on the **common adjudicable target set** defined solely by the frozen visible-label rules across all methods.

## Statistical feasibility and `$0` defer verdict

<a id="calibrate-on-retained-play-then-replay-paired-choices"></a>
<a id="acquire-through-two-wakes-in-one-continuous-world"></a>

> [!NOTE]
> The preserved anchors `#what-to-capture-and-when`, `#calibrate-on-retained-play-then-replay-paired-choices`, and `#acquire-through-two-wakes-in-one-continuous-world` remain for historical acceptance links (such as the [20 November 2026 paired-replay design](../acceptance/2026-11-20-malvern-trunk-paired-replay-design-824.md)). The retired 18 November 2026 two-samples-per-cell paired-replay and two-wake acquisition text is preserved in Git history at commit `df1eaccd`.

**2026-11-28 primary literature check (arXiv abstracts read directly):**
- *When Retrieval Is Not Enough: Obsolete Facts in Agent Memory* (arXiv `2610.36308`, Oct 2026, abstract): collapsing retrieval and downstream use hides stale-competitor failures even when the newest fact is retrieved in 100% of sets; supports separating retrieval, obsolete-competitor exposure, and observed effect.
- *A Hierarchical Statistical Framework for Evaluating Agent Reliability* (arXiv `2611.19614`, Nov 2026, abstract): propagates finite-sample uncertainty across a scenarios → instances → samples hierarchy; confirms nested reads inside 2 worlds cannot replace independent worlds.
- *On Randomness in Agentic Evals* (arXiv `2602.07150`, Mar 2026, abstract): single-run agent pass rates vary by 2.2–6.0 percentage points even at temperature 0 due to early-token trajectory cascades; small gains are noise without multi-run power planning.
- *Don't Use the CLT in LLM Evals With Fewer Than a Few Hundred Datapoints* (arXiv `2503.01747`, May 2025, abstract) and *Adding Error Bars to Evals* (arXiv `2411.00640`, Nov 2024, abstract): small-`n` binary evaluations cannot rely on normal/CLT intervals and need exact or Bayesian intervals over independent draws (`2503.01747`), while clustered evaluations require grouping correlated items rather than treating nested draws as independent (`2411.00640`).

**Feasibility stop (`R-STUDY-OVERRUN`) and sequenced reopen gate (`C-STUDY`, `C-SPEND`):**
- With **0 reserved unseen worlds**, **0 independent qualification label groups**, and **no pending representation, cadence, or deployment choice today** that a paid `#681` pilot would decide (`#387` already accepted `curator-knowledge/5` + `flex`), formal qualification stops at `$0`.
- *Illustrative scale only:* even a single binary correctness bound (> 90% one-sided exact 95% lower bound → `29/29` independently sampled, fully adjudicable unseen worlds) would cost roughly `$428–$707` in campaign spend alone at `#1056`'s `$14.76–$24.37` forecast before accounting for non-yield, blinded adjudication, or comparison arms.
- **Sequenced reopen and qualification gate under `#666`:**
  1. **Reopen planning:** only when the owner names a concrete engineering or representation decision that a qualified visible outcome would change, with a minimum useful threshold and target population.
  2. **Pre-dispatch feasibility and spend gate (`C-STUDY`, `C-SPEND`):** reserve unseen whole worlds (spanning more than one start profile) *before* inspection, and price world acquisition, expected yield/failure rates, and blinded adjudication for owner spend approval before dispatch.
  3. **Qualification claim gate:** before claiming a qualified visible outcome, two independent blinded label groups must score frozen packets from those reserved unseen worlds.

[Structured recurrence proposal](structured-recurrence-research.md) · [Belief-method comparison](belief-method-comparison.md) · [Retained review `#791`](../acceptance/2026-11-19-retained-memory-decision-791.md) · [`#1060` deep dive](../acceptance/2026-11-28-continuous-memory-behavioral-deep-dive-1060.md)
