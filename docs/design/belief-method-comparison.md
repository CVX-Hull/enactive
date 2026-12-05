---
owner: lead
status: active
date: '2026-11-28'
scope: 'Approved $0 CDDA belief-method replay protocol, #1060/#998 revision-and-conflict census, and feasibility stop deferring paid replay under #666'
review_trigger: 'A recurring curator failure survives provenance-hygiene, scope, and extraction fixes and an owner-named decision reopens #666 under C-STUDY and C-SPEND'
---

# Belief methods that earn their cost in CDDA

## At a glance

- **Question.** On the sealed `#1060` (`curator-knowledge/5`) and `#998` (`curator-knowledge/4`) corpora, can provenance-aware belief-method replay separate qualitative revision from numerical uncertainty (Subjective Logic, Beta, decay) in a way that informs `#457`?
- **Approved disposition ([28 November 2026 decision](../decisions/owner-decisions.md#belief-method-replay-scoping-and-feasibility-stop-677), narrowed [4 December 2026](../decisions/owner-decisions.md#grooming-pause-closeout-recurrence-and-horizon-2026-12-04)).**
  1. **Frozen `$0` replay protocol and feasibility stop.** Across both sealed worlds (`n = 2` already-inspected worlds in `1` scenario profile, `0` reserved unseen worlds, `0` independent label groups), `#1060` (`v0–v39`) contains **`0` genuine empirical revisions**, **`0` `contradicts` edges**, and **`0` `contested` states**; `#998` (`v0–v101`) also contains **`0` `contradicts` edges** and at most `1` state-conditioned control correction. Paid offline replay is **deferred** behind the sequenced `C-STUDY` / `C-SPEND` reopen gate for [#666](https://github.com/CVX-Hull/enactive/issues/666), and legacy `tools/recurrence_research/` is scheduled for deletion (any future replay reuses `harness/evaluation/core/`).
  2. **Production consequence for `#457`.** [No belief value in the fact store](../decisions/owner-decisions.md#no-belief-value-in-the-fact-store) stays in force: nothing in either world supports adding numerical belief fields (and absence of conflicting-origin cases does not claim numerical methods are useless — `R-FALSE-CLAIM`). The real failures exposed in `#1060` and `#998` — grooming link-repair churn, the erroneous `v38` `depends_on` retirement, entity/scope ambiguity, and end-of-run coverage cursor lag — are extraction, scope, and provenance-hygiene defects routed to existing `#387` / `#457` curator work, not a belief-calculus choice.
- **Parent policy.** Claims that delivered memory improves gameplay come only from campaign outcomes under [#136](https://github.com/CVX-Hull/enactive/issues/136) ([decision](../decisions/owner-decisions.md#memory-benefit-measured-in-campaigns)). Shared blinded-packet, `ordinary_exposure`, and `unknown`-label rules live in [assessing memory during CDDA play](delayed-memory-assessment.md).

## Sealed-corpus revision and conflict census (`#1060` and `#998`)

Direct inspection of every tagged `facts.jsonl` across `#1060` (`Marysville`, `curator-knowledge/5`, 40 commits `v0–v39`) and `#998` (`Francis Mills`, `curator-knowledge/4`, 102 commits `v0–v101`) plus selected sealed frames and host traces establishes the exact tag-derived census below:

| World & store | Store totals & edges | Exact tag-derived classification | Key boundary finding |
| --- | --- | --- | --- |
| **`#1060` (`Marysville`, `curator-knowledge/5`, `v0–v39`)** | `257` records (`243` facts + `14` article revisions): `140` active, `101` ended, `12` superseded (`7` facts + `5` additive-only article revisions), `4` retracted (`3` `corrected`, `1` `wrong`), **`0` contested**, **`0` `contradicts`** edges (`314` `depends_on`, `51` `see_also`). | `7` grooming link repairs (`3` `corrected` retractions + `4` `restated` supersessions: `6` byte-identical text — `3` of which also changed their citation lists — plus `1` `"still showed"` → `"showed"` edit); `100` keyed `superseded_reason: "changed"` records (`81` `state` readings + `19` `synthesis` rollups; `3` of the `81` were inspection refinements rather than world changes: white vehicle → Luxury Sedan, frozen-water sighting → restroom toilet, crawler re-sighting); `1` separately retired synthesis (`ended` on pot inspection `-13814`); `3` confirming live `restated` fact re-observations (`v30`, `v35`) + `5` additive article revisions; `1` erroneous retirement (`v38` `brazier-wait-wet-cold-outcome`); **`0` genuine empirical revisions**. | `v38` retired a valid historical outcome solely because an upstream mutable fire reading ended (`-15755` ashes). A03 curator coverage stopped at op `371`, before the fatal V6 heater frames at ops `376`, `381`, and `385`. *(Clarifies [`campaign-1060.md`](../acceptance/2026-11-28-fresh-world-continuous-memory-campaign-1060.md): `v23` miner/barn supersessions were identical-text link repairs, not revisits.)* |
| **`#998` (`Francis Mills`, `curator-knowledge/4`, `v0–v101`)** | `610` records (`341` facts + `269` article revisions across `17` slugs): `336` active facts, `3` ended, `1` superseded, `1` retracted, **`0` `contradicts`** edges (`2` `depends_on`, `602` `see_also`). | `3` temporal endings (pickup/inspection); `1` identical-text restatement (`v12–v13`); `1` retraction (`hauling-ground-oversized-tool` → `hauling-menu-stop-and-select`). | Raw frames `-22820` (not hauling: `\` = `"Haul everything"`, `h` = greyed `"Stop hauling"`) and `-23226` (hauling: `\` = `"Stop hauling"`, `h` = `"Haul everything"`) show key bindings swap by hauling state — giving at most `1` state-conditioned control correction and **`0` conflicting-origin source-reliability cases**. |

### Six-regime coverage across `#1060` and `#998`

| Required evidence regime | Coverage in `#1060` + `#998` | Directly verified counts and limits |
| --- | --- | --- |
| Repeated descriptions of one event | Abundant | `7` grooming link-repair copies re-citing earlier frames; `19` supply-summary rollups. |
| New re-observation | Confirming only (`0` contradicting) | `3/3` live confirming fact re-observations (bottle + tablets at `v30`, tablets at `v35`), `1/1` gap closure (`v32`), and `5/5` additive-only article revisions. |
| Visible counterevidence against an earlier stored claim (conflicting origins) | **Absent (`0` cases)** | Only standalone negative outcomes (`brazier-wait-wet-cold-outcome`, immediate chlorine refusal, uncrushable ice without tools) and `#998`'s state-conditioned hauling menu exist. Independent origins disagreeing on the same scoped proposition never occur. |
| Changed applicability | Present, sparse | Brazier lit → ashes → relit; stick on brazier; frozen water vs. rock crushing; `#998` hauling state. |
| Scope or identity uncertainty | Present, few | V6 Sports Sedan vs. eastern Luxury Sedan (both 2.8 L V6); frozen restroom stack vs. central-toilet liquid water; `#998` hauling state. |
| Later query needing an older distinction | Present, few | A03 requests `85–88` (sedan heater), `123` (toilet water), `420`/`422` (head injury). |

Across both inspected worlds, discovery audited `8` named candidate questions clustered into `6` dependence groups (`A01` brazier wait, `#998` hauling menu, `A03` Luxury Sedan warming, `A03` central-toilet liquid water, `A03` brazier burning and stick on return, `A02`/`A03` frozen-water pickup, and `A03` V6 fatal heater horizon); **`0/8`** contain conflicting independent origins that could separate numerical evidential fusion from provenance-aware qualitative revision.

## Primary foundations and what they support

Targeted primary-source checks cover **16 November 2026** (foundational methods below) and **28 November 2026** (`15` newly verified 2024–2026 formal and empirical sources, `S31–S45`, in [research on belief under conflict](../research-belief-under-conflict.md#2026-11-28-open-horizon-primary-literature-recheck)). The 2026-11-28 recheck surfaces four constraints inferred for `#677`: on tested agent-memory and extraction benchmarks, write-op, assembly, stale-competitor, and scope-contamination errors outweigh freshness-policy tweaks; correlated or relayed views break naive evidential and Noisy-OR fusion without provenance deduplication; state-dependent visiting biases longitudinal exposure-effect estimates (flagging a parallel risk for CDDA staleness fits); and raw small-`n` $L_1$ calibration summaries suffer upward bias.

| Source and read scope | Applicable idea | Limit in our system |
| --- | --- | --- |
| Jøsang, [Subjective Logic](https://www.openphilanthropy.org/wp-content/uploads/Josang2013.pdf), 18 February 2013 draft, §§3.1.1–3.1.3 and 4.7 | Explicit opinion/evidence parameters and fusion operators | Specify proposition, prior, observation likelihood, and dependence before treating weights as evidence; distinct citations do not establish the independence required for cumulative fusion. |
| Green et al., [Provenance Semirings](https://www.cs.ucdavis.edu/~green/papers/pods07.pdf), PODS 2007, §§2–4 | Track alternative and shared derivations | A small origin/dependency graph suffices to test duplicate resistance; lineage is neither truth nor numerical independence. |
| Gneiting and Raftery, [Proper Scoring Rules](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf), JASA 2007, §§1–3 | Score probabilistic predictions against realized outcomes | Lower loss does not establish calibration on unobserved situations or better gameplay decisions; label error and selection bias remain. |
| [NIST censoring guidance](https://www.itl.nist.gov/div898/handbook/apr/section1/apr131.htm), retrieved 16 November 2026, exact/readout/interval examples | Distinguish exact event times, intervals, and right censoring | Gameplay revisits are state-dependent (informative visiting), conditions can reverse, and staleness is not necessarily refutation. |
| Gelman, [Multilevel Modeling: What It Can and Cannot Do](https://www.stat.columbia.edu/~gelman/research/published/multi2.pdf), 2006, §§2–3 | Partially pool sparse groups | Pooling can transfer wrong assumptions; types or profiles do not become exchangeable merely because names look similar. |

### Subjective logic and Beta form one numerical arm under matched inputs

For a binary opinion `(b, d, u, a)` with `b + d + u = 1`, projected probability `b + a * u`, finite nonnegative evidence weights `r, s`, `W > 0`, and `0 < a < 1`:

```text
b = r / (r + s + W)    d = s / (r + s + W)    u = W / (r + s + W)
alpha = r + W * a      beta = s + W * (1 - a)
b + a * u = alpha / (alpha + beta)
```

At fixed `(a, W)`, the Beta parameters and finite opinion are interconvertible and produce identical expected probabilities. An experiment must treat matched Beta and Subjective Logic as **one equivalence-controlled numerical arm**, not two independent predictive methods. Unknown support and balanced substantial support/refutation share mean `a = 1/2` while differing in evidence strength, and low `u` does not resolve conflict. A changed fusion, source-reliability, or transition model is a separate numerical hypothesis; a changed display or abstention policy is a separate reader-presentation intervention. Unit Beta counts require identified Bernoulli trials for a common propensity, which repeated frames about one fixed CDDA fact do not supply.

## Frozen `$0` replay protocol and arm boundaries

If `#677` is reopened under `#666`, replay reuses the three-view blinded packet (`prefix-only replay view`, `blinded grading view` with opaque frame aliases, and `private attribution view`), `ordinary_exposure` strata, and `harness/evaluation/core/` seams defined in [assessing memory during CDDA play](delayed-memory-assessment.md#what-to-capture-and-when).

### Status of the `#735` mechanical baseline (`tools/recurrence_research/`)

- `tools/recurrence_research/belief.py`, `belief_replay.py`, and `data/recurrence-research/belief-replay-cases.json` ([case inventory](../acceptance/2026-11-17-belief-replay-case-inventory.md)) were the historical `#735` mechanical check of exact rational arithmetic, repeat-origin invariance, and retraction; `tools/recurrence_research/` is scheduled for deletion in `#1187` under the [4 December 2026 decision](../decisions/owner-decisions.md#grooming-pause-closeout-recurrence-and-horizon-2026-12-04) (Git retains its history).
- `belief-replay-fixture/1` cannot serve as `#677`'s blinded packet: it contains only `5` pre-`/5` fixtures (`#397`, `#711`; `0` cases from `#998` or `#1060`), hard-codes `W = 2, a = 1/2`, counts distinct origins `(r, s)` and derives verdicts from `bool(r), bool(s)` (producing identical qualitative and numerical readouts across all `12` checkpoints by construction), and exposes raw source IDs and pre-authored applicability lists.

### Extraction, attribution, and competing arms

1. **Frozen prefix-only extraction and anti-leakage rules:**
   - Freeze each proposition, entity/scope, action condition, cutoff request/operation, and finite observation horizon independently of method outputs.
   - Hold one common, versioned prefix-only extraction set fixed across all arms for the fixed-extraction comparison (reserving model-mediated extraction and joint updating as a separate audit).
   - Explicitly separate **link repairs** (inspecting both text and citation deltas — byte-identical text alone is insufficient), **temporal endings**, **erroneous retirements**, **repeated reports of one origin**, and **genuine empirical revisions**. Never use store lifecycle tags (`corrected`, `wrong`, `ended`) as ground-truth labels.
   - Pin article reads to the exact store revision read at cutoff (never join on final slug state, which leaks later outcomes), pass all frame/citation references in tool results, receipts, and article text through the same opaque aliasing boundary, and derive endpoint grading from sealed trace frames rather than end-of-run store snapshots (which miss frames past the curator coverage cursor).
2. **Competing arms (holding representation, extraction, packets, and reader fixed):**

| Arm | What changes | Control role |
| --- | --- | --- |
| **Source-linked prose with supersession** | Text claims plus recorded provenance and explicit `unknown`; no numerical belief layer. | Main practical comparator. |
| **Provenance-aware qualitative revision** | Tracks original observation IDs and two-strength `depends_on` (`curator-knowledge/5` semantics); distinguishes `supported`, `refuted`, `conflicting`, and `unknown` within scope without letting mutable-dependency expiry erase directly cited historical outcomes. | Tests duplicate resistance, dependency hygiene, and conflict preservation without numerical arithmetic. |
| **Equivalence-controlled numerical evidence model (Beta / Subjective Logic)** | Retains positive/negative origin-deduplicated evidence weights `(r, s)` and prior `(a, W)` under an externally specified observation and dependence model; Beta and binomial opinion act as one matched arm. | Tests whether specified numerical weights improve forecast or decision loss beyond qualitative revision. |
| **Optional staleness and partial-pooling controls** | Adds a development-fitted conditional applicability model (with aging-off comparator) or partial pooling across justified groups, evaluated prospectively on held-out lineages. | Tests temporal drift and sparse-group transfer while guarding against informative-visiting bias and negative transfer. |

3. **Separate reader-use comparison:** Hold evidence, belief model, and query/cost ceilings fixed while varying presentation (e.g., Beta vs. opinion fields or abstention thresholds) so a presentation gain is never misattributed to a superior posterior.

## Scoring and missing observations

Aligned with [assessing memory during CDDA play](delayed-memory-assessment.md#what-to-capture-and-when):

- **Computable cross-arm adoption comparison (qualitative vs. numerical):** Because the qualitative baseline emits discrete states (`supported`, `refuted`, `conflicting`, `unknown`) rather than raw probabilities, any adoption comparison between a numerical arm and the qualitative baseline must predeclare **either** (a) a frozen **common decision/answer loss** mapping every arm's output onto the same finite answer/abstention set with explicit wrong-answer and abstention penalties, **or** (b) a frozen, development-fitted **forecast readout** mapping every compared arm (including qualitative states) to probabilities before held-out scoring.
- **Primary probabilistic loss and common adjudicable set:** For probabilistic forecasts (numeric arms, or all arms under a frozen forecast readout), predeclare Brier loss as the primary strictly proper score on the **common adjudicable binary target set** defined solely by the frozen blinded frame-grading rules (independent of whether any arm answered, abstained, or retrieved); log loss may be secondary with frozen numerical clipping. Score both a frozen always-issued forecast and any separate abstention policy so abstaining cannot hide hard cases.
- **All-assigned coverage and paired unresolved-outcome bounds:** Keep every assigned packet in coverage and report **paired best- and worst-case loss differences** over **every unresolved binary endpoint — explicitly including both `unknown` and unresolved `conflicting` targets —** using the same possible binary outcome for both arms on each unresolved target. Qualitative `unknown` is never converted to `negative` or `p = 0.5`; an unresolved `conflicting` state supplies no binary label by itself.
- **Calibration and selection-bias limits:** Do not rely on raw small-`n` $L_1$ calibration summaries (ECE/ICI) on clustered CDDA lineages (which carry upward finite-sample bias); report reliability diagrams, per-lineage descriptives, proper-score decompositions, revision accuracy, unsupported confident answers, delayed correction, retrieval usefulness, and complete resource cost. Complete-case loss describes the selected set of visibly revisited endpoints, not an unbiased population rate or live gameplay benefit (`#136`). Do not score a posterior credible interval as if a single binary outcome revealed latent probability.

## Feasibility stop and sequenced reopen gate (`C-STUDY`, `C-SPEND`)

- **`$0` feasibility stop verdict (`R-STUDY-OVERRUN`, `R-CONTROL-BLOAT`):** `#677` stops at `$0` because the current corpus has `n = 2` already-inspected worlds in `1` scenario profile, `0` reserved unseen worlds, `0` independent blinded label groups, **`0` conflicting-origin cases**, no externally justified observation model `(r, s)`, and no pending `#457` production decision waiting on a replay score. Paying for additional outputs or labels on these two worlds would leave held-out world count at zero and settle no deployment choice.
- **Sequenced reopen gate for parent `#666` ([`C-STUDY`](../controls.md), [S-EVIDENCE](../standards/evidence.md)):**
  1. **Reopen planning:** only when a recurring, decision-relevant curator error survives provenance-hygiene, scope/entity, and extraction fixes and the owner names a concrete reader or representation choice, target population, minimum useful improvement, and latency/cost limit.
  2. **Pre-dispatch feasibility and spend gate (`C-STUDY`, `C-SPEND`):** before broader spend, complete an **affordable sample-size check** grounded in expected adjudicable yield across independent whole worlds (spanning more than one start profile, reserved *before* inspection), pass a **reviewed end-to-end pilot unit** exercising the three-view blinded packet, freeze **preset stop rules** and the complete price (world acquisition, failed/unadjudicable cases, extractor/reader/judge calls), and obtain explicit owner `C-SPEND` approval before dispatch.
  3. **Qualification and adoption gate:** require two independent blinded label groups scoring frozen packets before claiming qualification. A numerical candidate earns consideration only if its paired gain over the simpler qualitative baseline on the predeclared common decision loss (or frozen forecast readout) clears **both** the paired unresolved-outcome bounds **and** a predeclared **world-level sampling-uncertainty criterion** across independent worlds, after revision-pinned extraction and presentation controls. Any persisted store change still requires its own owner decision and coordinated `S-MIGRATION`.

[Structured recurrence proposal](structured-recurrence-research.md) · [Delayed-memory assessment (`#681`)](delayed-memory-assessment.md) · [Research on belief under conflict](../research-belief-under-conflict.md) · [Case inventory `#735`](../acceptance/2026-11-17-belief-replay-case-inventory.md) · [`#1060` deep dive](../acceptance/2026-11-28-continuous-memory-behavioral-deep-dive-1060.md)
