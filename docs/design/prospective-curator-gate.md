---
owner: lead
status: active
scope: 'Approved later-trace gating contract for future curator-submitted programs (#469) and risk-class verification (#468); unbuilt until the coordinated #465/#468/#469 cutover, while knowledge remains on immediate structural publication'
review_trigger: 'The coordinated #465/#468/#469 programs cutover begins, #465 selects a program runtime, or the active curator contract changes'
---

# Prospective curator gate

## At a glance

- **Question.** What should the submission gate check on later traces, for which artifacts, and under what `confirm / reject / defer` contract before `#468` (risk classes and stop-only monitor) and `#469` (program fitting and probation) are built?
- **Approved contract ([28 November 2026 decision](../decisions/owner-decisions.md#prospective-gate-programs-only-contract-996)).**
  1. **Programs and risk classes only; knowledge stays structural.** Facts and articles remain on immediate structural publication ([curator contract](../contracts/curator.md#gate-and-pre-validation)) so live `40/60` curation never deadlocks or starves coverage-gated context cuts. Later-trace gating applies solely to revision-keyed program qualification (`#469`) and syntactic risk-class verification (`#468`), and program-only writes never advance the knowledge coverage prefix.
  2. **Mechanical checks first, `defer` semantic unknowns, zero judge leakage.** Passive replay over an unexposed post-freeze cohort acts strictly as a `$0` pre-trial mechanical filter (`stored_ineligible` → `probationary`) claiming zero safety or utility. Every `probationary` invocation stays strictly supervised (`#467`), and every hazard-dependent risk class stays high-risk (actor approval/pause + `#468` stop-only monitor) until exercised `#467` receipts meet frozen failure/abort/monitor-stop/regression-budget thresholds for `eligible`. Offline ADR 008 evaluator/judge labels never enter the gate.
  3. **Split cohort freshness.** *Verify-then-expose* on the next live window is permitted for `$0` passive pre-trial filtering (`stored_ineligible` → `probationary`, running before the curator sees window `k+1` without holding a lock across play). Promotion from `probationary` → `eligible` requires exercised `#467` receipts across an **independent later admission or cohort**.
  4. **Contract-only now (`$0`, zero schema bumps today).** No runtime gate code or schema bump ships inside `#996`. Implementation waits for the single coordinated `#465 + #468 + #469` `S-MIGRATION` cutover if and when the owner approves opening `#465` and its program runtime.
- **Current enforced behavior.** None of this later-trace pipeline is built today. `harness/curator/gate.py` runs synchronous structural publication on `curator-knowledge/5` / `curator-submission/3` / `curator-gate/2`, refuses any content under `programs/` or `tests/`, and has no `probationary`, `pending`, or `defer` verdict.

This contract pairs with the [bounded program interface brief](bounded-program-interface.md) (`#465`), [programs and monitor](programs-and-monitor.md) (`#177`), and [gate-gaming research](../research-gate-gaming.md) (updated 28 November 2026). [ADR 009](../decisions/009-curated-player.md#fitting-and-evaluating-the-ontology-d4) holds the historical rationale.

## Why knowledge stays immediate and programs qualify separately

Direct audit of `harness/curator/{gate,check,runner,session}.py` and `#1060`'s sealed Lineage 2 evidence (`39` publications across `26` sessions on `40/60` live cadence; `23` covered cuts, `0` uncovered cuts) established two structural constraints:

1. **A single-pending-candidate knowledge gate deadlocks live play.** Blocking the next curator session until a prior knowledge submission is settled on a later admission stalls live curation, leaves coverage holes, and starves player context cuts (`#1037` is a pressure fallback, not a replacement for covered cuts).
2. **No knowledge truth oracle exists.** Neither `#1060` (`39/39` published) nor `#998` (`101/101` published) contains a gate rejection, and `#1060`'s sole harmful knowledge edit (`v38` erroneously retracting valid hazard observation `brazier-wait-wet-cold-outcome` during dependency repair) would pass any structural or descriptive check.

Separating knowledge from programs resolves both constraints cleanly:
- **Facts and articles** continue synchronous structural publication and coverage-stamp advancement unchanged.
- **Programs** are submitted and qualified per immutable revision (`slug`, `revision`, `artifact_sha256`), so a rejected or deferred program never rolls back knowledge or suppresses its coverage stamp, and unrelated fact publications proceed without invalidating an unrelated program's cohort (only a changed parent, referenced dependency, or conflicting restore invalidates a frozen program decision).

## Evidence identity, exposure and anti-gaming

A session manifest today pins `knowledge_version`, `trace_manifest_sha256`, `brief_sha256`, and `prompt_sha256`, while `harness/curator/session.py` deletes the temporary workspace at close (dropping the enumerated trace `manifest.json`) and embeds the last 10 gate diagnostics into `brief.md`. To defeat copied, renamed, already-exposed, or adaptively gamed cohorts at cutover without building a heavy provenance service (`R-CONTROL-BLOAT`):

1. **Retain projected trace manifests.** Keep each session's already-hashed projected trace `manifest.json` in the session record (including aborted and no-publication sessions) so the branch-wide set of offered `source_id`s is mechanically enumerable.
2. **Freeze record per program revision.** When a program submission passes structural checks and enters `stored_ineligible`, the gate writes a freeze record binding `(repository_id, base_version, slug, revision, artifact_sha256, session, frozen_wall, plan_digest, permitted_lineage, expiry)`.
3. **Withholding by construction.** A cohort is admissible only if every `source_id` comes from the store's `computer-source/1` metadata with matching `sha256`, `received_wall > frozen_wall`, zero overlap with the union of exposed `source_id`s across all prior session records on the branch, and session identity verified against `provenance.sessions` (reusing `check.py`'s existing duplicate/renamed-session refusal). Held-out cohorts stay outside every curator-readable root until terminal verdict.
4. **Split freshness by transition:**
   - **`stored_ineligible` → `probationary` (passive pre-trial filter):** the live runner may execute `$0` deterministic gate replay on the next unexposed live window *before* staging that window for the curator (*verify-then-expose*, holding no lock across play). If ordinary curation already exposed the window first, return `defer: cohort_exposed`.
   - **`probationary` → `eligible` (exercised promotion):** requires exercised `#467` supervised program-run receipts from an **independent later admission or cohort** (not the same stretch), because in-distribution replay overstates generalization.
5. **Bounded feedback & anti-gaming.** Allow at most **one scored attempt per cohort**, tracked against the artifact's hypothesis/slug as well as its revision so trivial edits or renames cannot reset attempts. Return only terminal status and a coarse reason code to the next curator brief—never held-out frames, test plans, expected actions, raw logs, or per-case counts. Curator-authored tests run strictly as untrusted self-checks without access to held-out cohorts, deleting prior self-tests is reported, and submissions carry a `cannot_satisfy` exit.

## Concrete `#1060` offline fixture catalog (oracle limits)

Sealed `#1060` Lineage 2 (`curator-knowledge/5`, `v0`→`v39`, with `#998` `curator-knowledge/4` kept development-only reference) supplies concrete offline fixture cases demonstrating what mechanical later-trace replay can and cannot verify:

| Fixture family (`#1060` evidence) | What mechanical checks can verify | Why passive replay is NOT a safety or utility oracle |
| --- | --- | --- |
| **Water treatment** (`A02` decant attempts; `A03` wait + recheck → `clean water (2)` `-1369.png`; 11-reading `rowan-carried-purification-tablets` chain) | Envelope validity, determinism, step/wall budgets, and input overlap against trivial baselines across repeated opportunities. | Exact keypress agreement can copy a premature decant (`A02`), while a valid alternative menu order looks like disagreement. |
| **Overmap travel** (`A02` req 81 confirm route vs. req 127 cancel auto-move on zombie-miner interruption `-5847.png`; `A03` hurt interrupt `-4795.png`) | Whether a candidate yields on recorded interrupt frames and stays within declared syntactic action classes. | Key `Y` meant *confirm* on one screen and *cancel* on another; keypress identity alone cannot distinguish the decision. |
| **Monitored waits** (`A01` freezing prompt `-3086.png`; `A03` cold/injury sequence → fatal warming batch `3`, `I`, `1 s` wait → memorial `-20444.png`) | Syntactic action class (`wait` / key parameters) and receipt consistency. | Reproducing A03's final delivered batch has 100% replay agreement on a fatal trace, while an earlier yield on the chilling frame has an unknown counterfactual outcome. Safety/hazard meaning stays `defer: semantic_unknown` (high-risk). |
| **Knowledge edit control** (`v38` erroneous retraction of `brazier-wait-wet-cold-outcome`) | Confirms structural/citation checks pass even when a valid hazard fact is wrongly deleted. | Demonstrates why a knowledge-truth oracle does not exist and why knowledge stays outside prospective gating. |
| **Adversarial & boundary fixtures** (constructed; `#1060` and `#998` had `0` real gate rejections) | Live knowledge continuing during program `defer`; exposed/reused/renamed cohorts refused (`cohort_exposed`); alternate actions & early yields stopping trajectory comparison at first consequential divergence; missing `#467` receipts returning `defer`. | Keeps failure-mode coverage explicit without pretending sealed traces contain rejections. |

## `confirm / reject / defer` contract for `#468` and `#469`

Only the gate may mutate program eligibility or risk-class verification state. Passive replay stops trajectory comparison at the first consequential divergence in action, target, timing, or observation and claims neither counterfactual safety nor delegation utility. Utility policy uses **no numeric `utility - complexity` formula**: `eligible` means frozen failure/abort/monitor-stop/regression-budget bounds met over `N` exercised `#467` invocations, while causal delegation utility stays in `#470`.

| Consumer | Transition / check | Evidence lane | `confirm` | `reject` (coarse code) | `defer` (coarse code) |
| --- | --- | --- | --- | --- | --- |
| `#469` | `stored_ineligible` → `probationary` *(pre-trial mechanical filter only)* | Passive replay on an unexposed post-freeze actor-trace cohort (next-window verify-then-expose permitted) | Valid envelope, deterministic, within step/wall budgets, declared risks match batch, agreement ≥ frozen trivial/noise baselines on ≥ `N` opportunities | `envelope_violation`, `nondeterministic`, `budget_breach`, `agreement_below_baseline`, `stale_dependency` | `no_opportunity`, `cohort_exposed`, `provenance_unknown`, `plan_unsupported` |
| `#469` | `probationary` → `eligible` | Exercised `#467` supervised runs across an independent later admission/cohort | Abort, yield-error, regression-budget, and monitor-stop rates within frozen plan over ≥ `N` invocations | `abort_rate`, `monitor_stop_rate`, `regression_budget_exceeded` | `delivery_unknown` (harness custody stop, not program fault), `boundary_reached`, `semantic_unknown` |
| `#469` | Any state → `revoked` *(monotonic, terminal, survives restore)* | Gate statistics or operator/curator revocation | — | `retired_underperformance`, `operator_revoked`, `curator_revoked` | — |
| `#468` | Verify action risk class as low | Recorded cohort cases (game-neutral syntactic classes only) | Closed syntactic action class (kind & parameters) with ≥ `N` recorded instances and zero undeclared high-risk actions | `undeclared_high_risk` | Any hazard or screen-safety meaning → `semantic_unknown` (**stays high-risk**) |
| `#468` | Stop-only monitor conformance | Exercised `#467` supervised run receipts | Monitor stop receipt recorded and honored within preemption bound | `monitor_stop_ignored`, `preemption_bound_breached` | `delivery_unknown`; detection rate remains `#470`'s study measure |

- A `reject` leaves that revision terminal (`stored_ineligible` or `revoked`); only a new revision can be submitted.
- A `defer` changes no eligibility state and never stalls live knowledge curation.
- A separately specified playing-system semantic assessor (if ever desired to resolve `semantic_unknown` beyond syntactic classes) requires its own fixed rubric, independent reference set, abstention rule, measured error rates, and separate `C-SPEND` owner approval; offline ADR 008 evaluator/judge outputs never route into the gate.

## Coordinated `S-MIGRATION` cutover delta (`#465 + #468 + #469`)

**Today's schema delta is zero.** If and when the owner approves opening `#465` (including its program language and sandboxed runtime choice), `#996`'s runtime gate joins the single coordinated cutover across these closed formats:

| Format | Minimum cutover delta |
| --- | --- |
| `curator-knowledge/6` | Closed `programs/<slug>/manifest.json`, hashed blobs, and `tests/<slug>/…`; immutable revision & parent; gate-owned eligibility/revocation (either in-tree or in a gate-owned `<game>.state` journal so eligibility transitions do not force extra tags during `40/60` play). `curator-coverage/2` stays unchanged. |
| `curator-submission/4` | `add_program`, `revise_program` (reporting deleted self-tests), `revoke_program`, and `cannot_satisfy` exit. Plan, cohort, and eligibility fields stay gate-owned and forbidden in submissions. |
| `delivered-knowledge/5` | Scoped catalog of `probationary` and `eligible` revisions (`slug`, `revision`, `artifact_sha256`, `eligibility_state`, `verified_risk_classes`) plus `revoked_programs`. Excludes `stored_ineligible`, tests, and verdict details. |
| `campaign-run/15` | Matching `/5` export, closed program pins `(repository_id, knowledge_version, commit, program_revision, artifact_sha256)`, supervised-use authority binding, monitor slot binding, and authoritative revocation check before start. |
| `curator-gate/3` *(if verdicts live out-of-tree)* | Freeze records, cohort eligibility receipts, and coarse `confirm / reject / defer` verdicts kept separate from curator-visible briefs. |

**Closed-archive prerequisite before retiring `campaign-run/14`:** The four sealed `#1060` `/14` sessions (`f92b35a8…`, `2b837f3a…`, `5866ccc0…`, `0b3243f3…`) currently have zero entries in `data/evaluation/archive-sessions.json`. Before `campaign-run/14` retires into `/15`, obtain the owner's archive-index decision (adding a `/14` `ArchiveCombination` and the four session rows, and updating `tools/source_index.py`'s `/14` pin).
