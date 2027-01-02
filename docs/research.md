---
owner: maintainer
review_trigger: A research page is added or its question is settled; controller redesign, or a design that depends on a fast-moving finding below
status: active
---

# Evidence and design consequences

Recheck a fast-moving finding before a design depends on it, and re-check the external AI
and research frontier periodically at major milestone transitions or material model/pricing
shifts so the roadmap and specialized layers are re-planned or simplified as general
capabilities advance
([16 December 2026 decision](decisions/owner-decisions.md#short-mid-long-term-roadmap-chronicle-and-frontier-recheck-2026-12-16),
[roadmap & frontier study](acceptance/2026-12-16-strategic-roadmap-ai-velocity-and-emergent-narrative-research.md),
[18 December 2026 milestone re-check](acceptance/2026-12-18-post-1424-milestone-frontier-recheck-1456.md)).
The sources below distinguish observed findings from engineering inferences. Every new
research note uses **open-horizon discovery**: actively search for newer paradigms,
competing approaches and negative ablations outside the initial framing, verify every
external claim against its primary source (never trust search-snippet identifiers or
numbers), and state exact read scope honestly.

The generated [design index](design/index.md) lists design notes and proposals.

## Research pages

<!-- BEGIN GENERATED RESEARCH TABLES -->

### Current: the question is open

| Cutoff | Page | Status | Scope |
| --- | --- | --- | --- |
| 2026-12-28 | [Does earlier experience help a player make a better choice?](research-earned-experience.md) | active | Transferring experience, game expertise and user direction across long tasks |
| 2026-12-24 | [Which parts of RimBridgeServer could support ordinary play?](research-game-local-control.md) | active | RimBridgeServer reuse, game-local input, player-visible observations and Mac session custody |
| 2026-11-26 | [Research on long-horizon off-screen state, environmental tracking and non-gaming memory analogues](research-long-horizon-offscreen-memory.md) | active | Evidence from 29 works on off-screen state, environmental tracking, active sensing and errors carried across sessions |
| 2026-11-26 | [Research on what a player's memory should hold and who writes it](research-memory-statement-kinds.md) | active | Outside evidence from 79 works on what statements player memory can hold, who writes them, and how stale entries are found and retired |
| 2026-11-08 | [Research synthesis for ADR 009: memory, ontology and oversight](research-curated-memory.md) | active | Primary-source synthesis for ADR 009 on agent memory, concurrent consolidation, ontology induction and evaluation, and oversight interfaces |
| 2026-11-08 | [Curator sandbox](research-curator-sandbox.md) | active | ADR 009 research on project-local sandbox mechanisms on this Mac, session costs and residual risks |

### Historical: the question is settled

| Cutoff | Page | Status | Scope | Replaced by |
| --- | --- | --- | --- | --- |
| 2026-12-27 | [Can a returning observer tell whether earlier work paid off?](research-independent-projects.md) | historical | Self-chosen projects through interruption, time to useful effects and verification in recorded Watch |  |
| 2026-12-13 | [Strategic agency, bounded coding foresight, and parameterized control programs (H2 2026)](research-agency-foresight-and-nuanced-controls.md) | historical | Late-2026 research on plan termination, campaign compasses, bounded coding analysts, parameterized controls and visual reflexes | [Owner decision log](decisions/owner-decisions.md#post-attempt3-agency-foresight-controls-and-backlog-2026-12-13) |
| 2026-12-12 | [Corpus scaling, belief revision, and long-horizon agent mechanisms (H2 2026)](research-corpus-scaling-and-long-horizon-mechanisms.md) | historical | Corpus scaling, belief reconciliation, visual compaction and Decision API design evidence for the Continuity Cutover | [Owner decision log](decisions/owner-decisions.md#continuity-cutover-and-editorial-separation-1325-2026-12-12) |
| 2026-12-03 | [Continuous play, purposeful sessions and bounded self-improvement research](research-continuous-play-sessions-and-rsi.md) | historical | Seven-campaign boundary audit and primary-source review of continuous play, purposeful sessions and bounded self-improvement | [Owner decision log](decisions/owner-decisions.md#continuous-play-sessions-and-bounded-sleep-2026-12-03) |
| 2026-11-29 | [Curator hygiene and temporal semantics research](research-curator-hygiene-and-temporal-semantics.md) | historical | Sealed continuous-memory and post-wave validation histories, primary-source literature, and adversarial design critique for curator hygiene and temporal semantics in issue 1089 | [Curator hygiene and temporal semantics](design/curator-hygiene-and-temporal-semantics.md) |
| 2026-11-29 | [Strategic working memory research](research-strategic-working-memory.md) | historical | Sealed campaign evidence and primary-source discovery on player commitments, bounded briefing, asynchronous deliberation and sparse dependency representations for issue 1088 | [Strategic working memory](design/strategic-working-memory.md) |
| 2026-11-28 | [Research on belief under conflict](research-belief-under-conflict.md) | historical | Evidence for comparing belief representations on matched observations |  |
| 2026-11-28 | [Can a curator game the submission gate?](research-gate-gaming.md) | historical | Evidence on gaming visible tests and hypotheses for prospective curator gates |  |
| 2026-11-24 | [Player architecture, ergonomics, caching, recall and portability research](research-player-architecture.md) | historical | Offline baseline over 12 sealed #889 and #896 runs and ten-dimension architecture assessment for the approved #947 recommendations | [Player architecture, delivery ergonomics and runtime control: `player-host/12` and `player-knowledge/3`](design/player-architecture-contract.md) |
| 2026-11-23 | [Research note: game-neutral meta-ontology, scoped cross-referencing, and wiki/graph retrieval](research-knowledge-graph-scoping.md) | historical | Game-neutral ontology, scope maps, temporal invalidation and retrieval evidence underlying the Wave 3 design | [Scoped, traceable knowledge: `curator-knowledge/4` and `delivered-knowledge/3`](design/knowledge-graph-scoping-contract.md) |
| 2026-11-08 | [Programs, supervision, evaluation and study design: evidence for ADR 009](research-curated-programs.md) | historical | Primary-source synthesis for ADR 009 on program libraries, model slots, supervision, novelty, expectations, offline evaluation, practice environments and study design |  |
| 2026-10-30 | [Spatial grounding, visual inspection and working state](research-spatial-grounding.md) | historical | Focused research behind #300, whose spatial-grounding candidate was tested and rejected |  |
| 2026-10-28 | [Initial literature and reuse baseline](research-initial-literature-and-reuse-baseline.md) | historical | Initial agentic coding, embodied control, Bitter Lesson, CDDA source, and reuse-candidate baseline (October 2026) |  |
| 2026-10-26 | [Context, prompts and ergonomics for fast gameplay models](research-context-engineering.md) | historical | 2026-10-26 review that informed #251 (closed); its description of the player's context is pre-cutover |  |
| 2026-10-25 | [Engineering research and project consequences](research-engineering.md) | historical | Primary-source evidence behind the engineering standards, documentation, project workflow, review and test-selection pilot |  |
| 2026-10-24 | [Different decision horizons, fewer synchronous model calls](research-multirate-agents.md) | historical | 2026-10-24 literature synthesis behind the multi-level player direction, which was not adopted |  |
| 2026-10-23 | [Player-authored executable policies](research-executable-policies.md) | historical | Executable policy runtimes, program safety and evaluation for the October 2026 design |  |
| 2026-10-22 | [Responsive gameplay: context and control evidence](research-responsive-gameplay.md) | historical | 2026-10-22 targeted review for brief 060; its sources predate the #289 cutover |  |
| 2026-10-19 | [Memory and gameplay architecture assessment](research-memory-architecture.md) | historical | October 2026 memory architecture and integration evidence for the pre-cutover player |  |
| 2026-10-18 | [Gameplay memory and learning from experience](research-memory-learning.md) | historical | Initial evidence on player memory, learning and reusable procedures |  |
| 2026-10-18 | [Ways to represent memory and improvement](research-memory-representations.md) | historical | Comparison of player-memory representations and a bounded evaluation design |  |
| 2026-10-17 | [Evidence for outcome monitoring and escalation](research-outcome-monitoring.md) | historical | Research for the never-implemented monitor proposal; rationale only |  |
| 2026-10-17 | [Tiered gameplay: research and proposed design](research-tiered-gameplay.md) | historical | Evidence and design rationale for tiered gameplay control |  |

<!-- END GENERATED RESEARCH TABLES -->

### Recent agentic coding evidence
See the [October evidence matrix](research-initial-literature-and-reuse-baseline.md#recent-agentic-coding-evidence).

### Generality and the Bitter Lesson
See the [October cross-check](research-initial-literature-and-reuse-baseline.md#generality-and-the-bitter-lesson).

### Reuse candidates rechecked — 2026-10-17
See the [October reuse comparison](research-initial-literature-and-reuse-baseline.md#reuse-candidates-rechecked--2026-10-17).
