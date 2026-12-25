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

## Research pages

### Proposed investigation

[Structured recurrence and representation search](design/structured-recurrence-research.md)
asks whether generic memory and update/read mechanisms improve play across diverse
CDDA starts. It specifies competing representations, whole-world/lineage splits,
prefix replay, actual CDDA continuations and gameplaying player/curator/retrieval roles.
The first delivery inventories real sources and prepares no-model packets, scoring and
a priced pilot. Other games and unforeseen cross-game problems are deferred to future
versions. Paid studies and runtime adoption require their own decisions; the proposal
is not an experimental result or a change to the current memory contract.

The [belief-method comparison](design/belief-method-comparison.md) freezes the `$0`
CDDA replay protocol across provenance, qualitative revision, equivalence-controlled
Beta/Subjective Logic, staleness, and partial pooling, records the `#1060`/`#998`
conflict census (`0` conflicting-origin cases), and defers paid replay under `#666`
until a recurring post-hygiene decision error reopens it (`C-STUDY`, `C-SPEND`). Its
**2026-11-16** and **2026-11-28** primary-source rechecks live there and in
[belief under conflict](research-belief-under-conflict.md).

### Current: the question is open

The pages below cover open research questions. The historical
[curated-player research agenda](decisions/009-curated-player.md#research-agenda)
records their rationale. Current owner decisions are in the
[decision log](decisions/owner-decisions.md).

| Page | Subject | Open question | Current rule or evidence |
| --- | --- | --- | --- |
| [Game-local control and assistance](research-game-local-control.md) | RimBridgeServer reuse, perception and action interfaces | Which mechanisms preserve evidence, ordinary input and other work on the Mac? | [Proposed design](design/game-local-control.md) and [CDDA evidence](acceptance/2026-12-24-player-interface-observations.md) |
| [Memory, ontology and oversight](research-curated-memory.md) | Write and retrieval policies, concurrent consolidation, ontology evaluation and oversight interfaces | Which delivery, ontology grooming and spectator methods help play or supervision? | The [curator](components/curator.md) writes the knowledge store |
| [Strategic agency, bounded coding foresight, and parameterized control programs](research-agency-foresight-and-nuanced-controls.md) | H2 2026 primary literature and cross-family synthesis on observable plan termination (`abandon_when`), behavioral-anchor campaign compasses, bounded parallel coding analysts, and parameterized controls / fast visual reflexes | How should Enactive advance beyond Era-1 stagnation, add grounded quantitative foresight without slowing live curation, and test whether parameterized controls or fast reflexes clear `$0` offline gates? | Cutoff `2026-12-13`; [13 December direction](decisions/owner-decisions.md#post-attempt3-agency-foresight-controls-and-backlog-2026-12-13); `#1378`/`#1379`/`#1384`/`#1396` landed; [`#1380`](acceptance/2026-12-13-offline-coding-analyst-feasibility-study-1380.md) & [`#1381`](acceptance/2026-12-13-offline-parameterized-controls-and-reflex-study-1381.md) closed No-Go (`#177` No-Go retained); `#1385` [Attempt 1](acceptance/2026-12-13-first-authentic-campaign-7b12c3b3-1385.md) & [Attempt 2](acceptance/2026-12-13-first-authentic-campaign-attempt2-64907c94-1385.md) passed (b)/(c) (`0` cross-cut/Resume anchor drift; `compass` not triggered) and ended Inconclusive on Q5 (Stop Rule 3 deaths) |
| [Corpus scaling, belief revision, and long-horizon mechanisms](research-corpus-scaling-and-long-horizon-mechanisms.md) | H2 2026 primary literature on Git/lexical memory scaling toward `20,000` articles, belief reconciliation, prefix-stable visual compaction, stall/progress detection, skill-harm risks, and player-owned Decision-API inputs | How should Enactive scale curated navigation (`<= 24,000` JavaScript-character briefing cap) and convert multi-day continuity into cumulative progress and lower spend? | Cutoff `2026-12-12`; [per-study sealed knowledge kept in force](decisions/owner-decisions.md#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12); `#1321` trigger-gated on scale or cross-world reuse |
| [Post-#1304 player continuity, corpus scaling, and foreground economics](design/post-1304-continuity-scaling-and-economics.md) | Staged architecture across `#1312`–`#1321`: imminent cliffs, `part_of` Hub directory, stale-premise supersession, bidirectional `player_hint`, campaign horizon, progress/episode cues, coordinated visual compaction, and trigger-gated SQLite/FTS5 substrate | Which post-`#1304` continuity, scaling, and visual-economics contracts move from proposal to implementation? | Active (`#1312`, grounded in [Attempt 4 deep-dive & scaling audit](acceptance/2026-12-12-attempt-4-deep-dive-and-scaling-audit-1304.md)); Continuity Cutover (`#1316`–`#1319`, PR `#1340`), Wave 4A (`#1320`, PR `#1346`), and Wave 4B (`#1327`) landed; `#1329` and trigger-gated `#1321` await their own work |
| [What memory should hold and who writes it](research-memory-statement-kinds.md) | Observations, state, lessons, procedures and plans in memory; separate writers and planners; stale entries | How do extended-play memory grounding, precedence, findability, delivery and curation cost/cadence perform in live play? | Current schema uses `curator-fact/8`; approved policy covers [Kinds 1–5](decisions/owner-decisions.md#curator-records-statement-kinds-one-to-five), [strategist](decisions/owner-decisions.md#separate-strategist-deferred-1024), [Strategic Board](decisions/owner-decisions-archive.md#strategic-working-memory-and-board-1088), [state](decisions/owner-decisions.md#keyed-inertial-world-state-and-live-repair-1020), [anchors](decisions/owner-decisions.md#kinematic-anchors-frame-clock-and-on-demand-depictions-1021), [kinds & `when`](decisions/owner-decisions.md#statement-kinds-grounded-when-two-strength-deps-and-precedence-1022), [findability](decisions/owner-decisions.md#findability-typed-incidence-hygiene-safe-merges-and-retrieval-1023), [delivery](decisions/owner-decisions.md#post-cut-deltas-retire-recall-and-lineage-source-index-1025) and [curation cost & cadence](decisions/owner-decisions.md#curation-cost-cadence-and-non-realtime-tier-1027) |
| [Long-horizon off-screen state and environmental tracking](research-long-horizon-offscreen-memory.md) | Non-gaming analogues (software maintenance, scientific discovery, operations, active sensing), built-in/environmental tracking vs. external memory, human-factors failure modes | How should a player divide tracking across built-in game tools, external memory and active re-observation across continuous play? | Companion page; approved policy covers [Kinds 1–5](decisions/owner-decisions.md#curator-records-statement-kinds-one-to-five), [Board](decisions/owner-decisions-archive.md#strategic-working-memory-and-board-1088), [state](decisions/owner-decisions.md#keyed-inertial-world-state-and-live-repair-1020), [zero-model](decisions/owner-decisions.md#zero-model-lexical-index-embeddings-deferred-1020), [anchors](decisions/owner-decisions.md#kinematic-anchors-frame-clock-and-on-demand-depictions-1021), [kinds](decisions/owner-decisions.md#statement-kinds-grounded-when-two-strength-deps-and-precedence-1022), [findability](decisions/owner-decisions.md#findability-typed-incidence-hygiene-safe-merges-and-retrieval-1023), [delivery](decisions/owner-decisions.md#post-cut-deltas-retire-recall-and-lineage-source-index-1025), [grooming](decisions/owner-decisions.md#interleaved-hygiene-only-live-grooming-1027) and [curation cost](decisions/owner-decisions.md#curation-cost-cadence-and-non-realtime-tier-1027) |
| [Belief under conflicting observations](research-belief-under-conflict.md) | Revision, reliability, staleness and calibration | How do qualitative and numerical representations perform on matched evidence? | [`#677` settled at `$0` feasibility stop](decisions/owner-decisions.md#belief-method-replay-scoping-and-feasibility-stop-677); [no belief value in the fact store](decisions/owner-decisions.md#no-belief-value-in-the-fact-store) remains in force |
| [Programs, supervision, evaluation and study design](research-curated-programs.md) | Program libraries, model slots, supervision, novelty, expectations, offline evaluation, practice environments and study design | Do programs and monitoring help in play, and can practice instances support valid trials? | [Curator memory study](acceptance/2026-11-12-p1-descriptive-completion-178.md) |
| [Program capability slots, replay cache, Sleep non-interference, and catalog bounds](design/program-capability-slots-and-catalog-boundary.md) | `#466` capability-slot broker routing, exact-keyed replay caching, `$0` slot benchmarks across `3,046` sealed `#1267` attempted input operations, Sleep-to-Programs non-interference, and catalog bounds | Do recurring routines justify lifting `#1083`'s No-Go, and which `#466` boundaries freeze before a coordinated `#177` cutover? | Proposed (`#1299`, cutoff `2026-12-09`; `#1083` No-Go still holds on `0774dcaa`/`e0aadb65` evidence; settled by the [10 December 2026 `#177` No-Go](decisions/owner-decisions.md#settle-177-nogo-sleep-and-stage1-freeze-2026-12-10); frozen as the blueprint for a future coordinated cutover) |
| [Supervised async program custody, preemption, monitor split, and receipt boundary](design/supervised-program-custody-and-monitor-boundary.md) | `#467`/`#468`/`#469`/`#471` generation-bound input custody, bounded preemption and `delivery_unknown` fencing, `capture_id` stale-frame refusal, deterministic vs. stop-only monitor raw-pixel latency, evidence-only halt privacy, and unified receipts | Which `#467`/`#468` custody, preemption, monitor-slippage, privacy, and receipt contracts freeze before a coordinated `#177` cutover? | Proposed (`#1300`, cutoff `2026-12-09`; settled by the [10 December 2026 `#177` No-Go](decisions/owner-decisions.md#settle-177-nogo-sleep-and-stage1-freeze-2026-12-10); frozen as the blueprint for a future coordinated cutover) |
| [Curator sandbox](research-curator-sandbox.md) | Isolation mechanisms, host checks, session costs and residual risks | Do the residual risks of the adopted mechanism still hold after a host update or a change to the isolation boundary? | [Curator isolation](components/curator.md) and [host checks](operations/curator-hosts.md#claude-code-and-codex-cli-curator-host-rules) |
| [Gate gaming](research-gate-gaming.md) | Visible tests, feedback and held-out evidence | How well does the settled `#996` withholding contract resist gaming once live program qualification runs? | [Prospective gate contract](design/prospective-curator-gate.md) (`#996` settled; live transfer untested until programs run) |

### Historical: the question is settled

These pages are dated evidence, not current guidance. The last column names where
the conclusion the project acts on is stated.

| Page | Research cutoff | What it informed | Where the conclusion lives |
| --- | --- | --- | --- |
| [Long-horizon strategic planning and Programs boundary](design/long-horizon-strategic-planning-and-programs-boundary.md) | 2026-12-09 | Multi-day `player-working-state/2` audit of `0774dcaa` and `e0aadb65` (parked-row age, readiness erasure on activation, `stop_when` use), H2-2026 compaction, constraint and skill ablations, and the four-layer boundary with Sleep and `#177` Programs: `player-working-state/3` with host-written `parked_at_cut` and derived `parked_cuts`, status-neutral `ready_when`, and `stop_when` removed | [Player host working state](contracts/player-host.md#working-state) and the [Wave 2 owner decision](decisions/owner-decisions.md#wave2-1285-working-state-v3-world-articles-and-177-2026-12-09) |
| [Continuous play, purposeful sessions and bounded self-improvement](research-continuous-play-sessions-and-rsi.md) | 2026-12-03 | Five-primitive continuous-play target model, in-lease pre-dispatch transport recovery, budgeted inter-session consolidation guardrails, and anytime-valid experiment overlays | [Owner decision](decisions/owner-decisions.md#continuous-play-sessions-and-bounded-sleep-2026-12-03) and `#1164`, `#1165`, `#1166` |
| [Curator hygiene and temporal semantics](research-curator-hygiene-and-temporal-semantics.md) | 2026-11-29 | Temporal support, durable origins and explicit historical recall, view-scoped keys, witness-based hygiene, and certified Strategic Board premises | [Curator hygiene and temporal semantics design](design/curator-hygiene-and-temporal-semantics.md) and [owner decision](decisions/owner-decisions.md#curator-temporal-support-historical-read-and-hygiene-1089) |
| [Strategic Planning architecture](design/strategic-planning-architecture.md) | 2026-12-06 | Five-campaign Strategic Board audit (`#1128`, `#1142`, `#1156`, `smoke-pre-1170`, discarded `#1170` Session 1), 2026 primary literature and cross-family critique for [`#1223`](https://github.com/CVX-Hull/enactive/issues/1223): the flat `update_plan` working state, whole-response gate, event-driven tail notices and lean lifecycle `summary -> situation` floor | [Player host working state](contracts/player-host.md#working-state) and [owner decision](decisions/owner-decisions.md#strategic-planning-working-state-cutover-1223-2026-12-06); the preregistered Layer 2 probe was `tools/strategic_planning_probe.py`, removed once its study closed ([last version](https://github.com/CVX-Hull/enactive/blob/db026f95/tools/strategic_planning_probe.py)) |
| [Strategic working memory](research-strategic-working-memory.md) | 2026-11-29 | Player-owned goal and blocker continuity, same-context reflection, and bounded briefing with protected world state | [Strategic working memory design](design/strategic-working-memory.md) and [owner decision](decisions/owner-decisions-archive.md#strategic-working-memory-and-board-1088) |
| [Player architecture, ergonomics, caching, recall and portability](research-player-architecture.md) | 2026-11-24 | Bounded actor-start briefing, `already_in_context` recall dedup, `context_cut` hysteresis, halving `tail-notice`, `spend-reserve-reached`, `player-knowledge/3` compact hits, conditional `snowballstemmer` and 14 `#946` bugs | [Player architecture RFC](design/player-architecture-contract.md) and [owner decision](decisions/owner-decisions.md#player-architecture-rfc-approved) |
| [Meta-ontology, scoping and wiki/graph retrieval](research-knowledge-graph-scoping.md) | 2026-11-23 | Game-neutral epistemic core, keyed scope maps, bi-temporal fork/restore invalidation, wiki/graph retrieval (`bm25_1hop`) and `$0` offline ablation | [Scoped, traceable knowledge](design/knowledge-graph-scoping-contract.md) and [owner decision](decisions/owner-decisions.md#knowledge-graph-scoping-rfc-approved) |
| [Engineering research](research-engineering.md) | 2026-10-17 to 2026-10-25 | Principles, standards, controls, documentation, project management, review and the test-selection pilot | The [standards](engineering.md) ([research basis](standards/authority.md)), [project management](project-management.md), [risk-based assurance](workflows/review.md#risk-based-assurance) and [testing](testing.md) |
| [Spatial grounding](research-spatial-grounding.md) | 2026-10-30 | The spatial-grounding candidate | [Test and decision](acceptance/2026-10-30-spatial-grounding.md) |
| [Context, prompt and ergonomics](research-context-engineering.md) | 2026-10-26 | Faster player models, checked against small-model and tool studies, memory and compaction counterexamples, provider contracts and player-host context growth | Useful apparent speed needs measured effects in play. See the [cadence assessment](design/cadence-plan.md) |
| [Multi-rate agents](research-multirate-agents.md) | 2026-10-24 | The multi-level player direction | Not adopted; it prescribed no additional model tiers and established no responsiveness or learning benefit |
| [Executable policies](research-executable-policies.md) | 2026-10-23 | Player-authored scripts, branching strategies and online revision, against procedure memory | The [memory component](components/player-interface.md#journal-and-knowledge) describes the current journal and knowledge boundary |
| [Responsive gameplay](research-responsive-gameplay.md) | 2026-10-22 | Brief 060: roguelike skills, asynchronous control, context and memory, and tool ergonomics against closed host traces | Its linked proposal is not implemented behavior or a passing responsiveness qualification |
| [Memory architecture](research-memory-architecture.md) | 2026-10-19 | The implemented memory paths, checked against the seven-day run and recent memory evidence | A proposal; it changed no execution authority |
| [Memory representations](research-memory-representations.md) | 2026-10-18 | Mathematical, database, control and statistical views of memory, with a reviewed [simulation protocol](design/memory-study-protocol.md) | The [results](acceptance/2026-10-18-memory-representations.md) support a simple replay and query design basis and a bounded visible-trace benchmark; they select no live memory architecture |
| [Memory and continuous learning](research-memory-learning.md) | 2026-10-18 | Episode memory, revisable beliefs, retrieval, forgetting and evaluated improvement | A discussion proposal; the protocol defines current task memory and action authority |
| [Tiered gameplay](research-tiered-gameplay.md) | 2026-10-17 | Hierarchical execution, routing, memory and recovery | A discussion proposal, not current runtime behavior |
| [Outcome monitoring](research-outcome-monitoring.md) | 2026-10-17 | Read-only monitoring and prediction of action outcomes | [Expectations and prediction error](research-curated-programs.md#expectations-and-prediction-error) |

## Recent agentic coding evidence

| Primary source / date | Evidence read and limitation | Control adopted |
| --- | --- | --- |
| [Where Do AI Coding Agents Fail?](https://arxiv.org/html/2601.15195v1), Jan 2026 | Full text; observational PR mining plus rejected-PR analysis. Acceptance is not correctness; correlations do not establish that size causes rejection. Preprint metadata is not proof of venue acceptance. | Bounded briefs, small diffs, dependency review, inspect actual APIs and CI |
| [EvilGenie](https://arxiv.org/html/2511.21654v2), Nov 2025 / May 2026 revision | Full text; deliberately exploitable benchmark tasks. Does not estimate everyday cheating prevalence. | Never change tests merely to pass; independent outcome evidence; tests and real gameplay distinct |
| [Professional Developers Don't Vibe, They Control](https://arxiv.org/html/2512.14012v1), Dec 2025 | Full text; small observed sample plus survey, self-selection limits generalization | Lead owns decomposition, review and acceptance; generated claims require verification |
| [METR experienced developer study](https://metr.org/Early_2025_AI_Experienced_OS_Devs_Study-paper.pdf), July 2025 | Explorer paper review; small randomized study of experienced maintainers using early-2025 tools | Measure total task outcomes and review cost; do not extrapolate old tool performance to current models |

Practical failure taxonomy: invented interfaces; expanding scope; losing an
earlier constraint; duplicated docs; optimistic success reports; tests tailored
to implementation; silent retries of side effects; stale observations; tool
output mistaken for authority. Controls are concrete contracts, file ownership,
source citations, dependency pins, bounded requests, journals, independent
review and live acceptance. These are risk controls, not a claim that prompt
instructions eliminate model failures.

Additional discovery leads (not used as quantitative evidence): Agentic
Refactoring arXiv:2511.04824, When AI Code Doesn't Stick
doi:10.1145/3793302.3793587, DORA 2025 report. Revisit when they answer a concrete
maintenance question rather than expanding bibliography for its own sake.

## Embodied control / VLA

The [28 October serving and retained-latency analysis](acceptance/2026-10-28-latency-diagnostics.md#current-endpoint-evidence)
checks the pinned player route against its endpoint measurements and routing,
cache and effort contracts. It combines this with retained host/outcome evidence;
fast token benchmarks shortlist candidates but cannot qualify useful gameplay.
The [follow-through comparison](acceptance/2026-10-28-endpoint-gameplay.md) tests
fixed provider endpoints through actual play, distinguishes cache/stream clocks
from useful effects, and exposes routine and outcome-accounting failures.

### Generality and the Bitter Lesson

Targeted cross-check on 2026-10-21: Richard Sutton's 2019
[The Bitter Lesson](http://www.incompleteideas.net/IncIdeas/BitterLesson.html),
both pages read from the [university-hosted copy](https://www.cs.utexas.edu/~eunsol/courses/data/bitter_lesson.pdf)
after the original site failed to load. Sutton argues from historical AI examples
for methods that benefit from growing computation, especially search and learning,
and cautions against substituting researchers' domain knowledge for discovery.
This is an influential argument, not a CDDA experiment, a current model benchmark
or proof that any proposed memory architecture learns effectively.

Our application is P-GENERALITY, enforced through S-ARCH/S-CODE and the existing
C-REVIEW/C-PORTABLE lanes. Preserve ordinary visible input as the foundation;
semantic shortcuts and procedure memory remain scoped, revisable aids. A new or
changed menu should not require adding a handler merely to let the player try a
key. Separate transport/ownership/delivery invariants from fallible interpretations
of game behavior. Evaluate unseen interface variants and behavior that changes
after earlier success, without changing the player substrate for each variant.
Retain attempts, current observations and explicit uncertainty automatically so
the player and advisory path can revise their hypotheses. No additional model,
training service or framework follows automatically from the essay.

The [organic-discovery crosswalk](design/organic-discovery.md#cross-check-against-prior-work),
[mixed-input design](design/mixed-input.md) and
[procedure/reflection boundary](design/procedure-learning.md) apply this reasoning.
The [second independent seven-day attempt](acceptance/2026-10-21-independent-seven-day-second-attempt.md)
records a gap between the design and execution. When layouts, labels or behavior
change, observe again before acting on old coordinates. The
[computer-control contract](contracts/computer-control.md) governs uncertain input.
Perturbation tests and campaign results support claims within their tested conditions.
The [18 December 2026 milestone re-check](acceptance/2026-12-18-post-1424-milestone-frontier-recheck-1456.md#32-bitter-lesson-triage-of-the-remaining-bespoke-layers)
reassesses selected bespoke layers as keep, watch and ablate, or simplify on a
named trigger.

### Embodied-control sources

| Primary source / date | Evidence and transfer limit | Consequence |
| --- | --- | --- |
| [Leave No Observation Behind (A2C2)](https://arxiv.org/html/2509.23224v1), Sept 2025 | Full text; robot action-chunk correction. Results are task/hardware dependent. | Fresh observations within bounded routines; interrupts override stale plans |
| [SmolVLA](https://arxiv.org/html/2506.01844v1), June 2025 | Full text; trained robotic policy and asynchronous execution. Robot weights do not directly solve CDDA. | Separate planning latency from responsive low-level controls; reuse deterministic skills |
| [FASTER](https://arxiv.org/html/2603.19199v3), May 2026 revision | Full methods, experiments and limitations read. Horizon-aware sampling and streaming reduce reaction delay on tested robots/GPUs; long-horizon simulation accuracy can decline. Timing model and hardware limit transfer. | Measure first-action latency separately from throughput; prefer short verified near-term actions. CDDA can wait between turns, so no diffusion policy or continuous-motion machinery is needed |
| [Acting While Understanding](https://arxiv.org/html/2606.15285v1), June 2026 | Full text reviewed. Separates semantic computation from action generation; naive stale semantic reuse hurts LIBERO-Long, mitigated by history and delay training. Mostly single-arm manipulation and assumes a reusable model interface. | Keep goals separate from immediate guarded control, refresh on scene changes, retain action history. This inspires the hierarchy; it does not validate a CDDA policy |
| [Hi Robot](https://arxiv.org/abs/2502.19417), Feb 2025 | Abstract/metadata only; hierarchical reasoning lead | Supports a research direction, not quantitative evidence here |
| [FindingDory](https://arxiv.org/abs/2506.15635), June 2025 | Abstract only; long-horizon memory lead | Provenance-aware memory is a design hypothesis to test, not an established CDDA improvement |

Recent discovery leads eMEM (2606.03374) and MeMoREval (2610.12561) need further
paper/benchmark verification before importing their results. eMEM's accessible
text also contains an incomplete-ablation placeholder, so its numerical claims
are not used here. The player selects discrete inputs and the game determines their
effects. The separation of planning from immediate control is an engineering
inference from the literature. Model-call reduction, responsiveness and survival
are separate metrics.

## CDDA and integration evidence

Pinned source: [CleverRaven/Cataclysm-DDA 0.I-1](https://github.com/CleverRaven/Cataclysm-DDA/tree/0.I-1),
release commit short 7b2efa5. Official asset and checksums are pinned in
[`native/upstream.json`](../native/upstream.json). Local source inspection is primary evidence for the following:

- src/input_context.cpp handle_input: nested input categories and action binding
  resolution. Hooking game::handle_action alone misses menus.
- src/sdltiles.cpp input_manager::get_input_event: SDL event pumping and rendered
  input boundary; save_screenshot reads the actual framebuffer.
- src/game.cpp print_all_tile_info: visibility-gated UI content. Any structured
  scene export must be at least as restrictive, not simply read the map array.
- src/options.cpp FULLSCREEN permits no; default is borderless. Explicit project
  options are required before launch, not after a fullscreen first run.
- src/main.cpp / path_info.cpp: --userdir permits isolated config and saves.
- Makefile and build-scripts contain native macOS and Emscripten support.

## Reuse candidates rechecked — 2026-10-17

The comparison names public repositories at exact revisions, so what was inspected is
identifiable. Commit dates below come from GitHub commit metadata.

| Candidate / inspected revision | Primary evidence read | Consequence and limit |
| --- | --- | --- |
| [rekon307/CDDAi, 8561510](https://github.com/rekon307/CDDAi/tree/85615103d7b43fec5d04a33ac01828c1bc97dba2), 2026-01-04 | [Terminal controller](https://github.com/rekon307/CDDAi/blob/85615103d7b43fec5d04a33ac01828c1bc97dba2/src/cddai/execution/terminal_controller.py) uses pexpect, a 24×80 terminal and key sequences. [JSON reader](https://github.com/rekon307/CDDAi/blob/85615103d7b43fec5d04a33ac01828c1bc97dba2/src/cddai/perception/json_reader.py) parses save JSON and chooses the newest matching save; missing fields receive defaults. | These are concrete terminal/save dependencies, not measured failure rates. Adopting this perception path would conflict with our rendered, player-visible observation contract. It is a design reference, not a ready replacement. |
| [yellowgg2/cdda-web, 7c7444b](https://github.com/yellowgg2/cdda-web/tree/7c7444bb004b58f9078b13a818ad3221f4c0c3bd), 2022-12-13 | Pinned README describes an Emscripten/WebAssembly port based on 0.F-3 and its build commands. | Establishes historical browser feasibility; does not establish compatibility or maintenance for our pinned 0.I-1 engine. |
| [nornagon/play-cdda, 706f481](https://github.com/nornagon/play-cdda/tree/706f481ffa81141766e1c039bf2085ead889d85d), 2026-10-09 | Pinned README describes stable/prerelease/experimental channels, immutable bundles, atomic channel updates, Emscripten 6.0.8, SDL2-era stable patches and SDL3 experimental builds. | A recently updated browser-delivery candidate; it must not be called abandoned. The README documents publishing, not our observation/command-authority API. No local browser build or comparative benchmark was executed. |

Reassessment: native remains the implemented choice for a single visible local
game with validated input/observation/recovery boundaries. Browser delivery is a
credible alternative, not an obsolete curiosity. Revisit it for browser-first
sharing, multi-host deployment or excessive native patch cost, and directly test
input authority, persistence, setup, rendering and upgrade burden before choosing.
This is a requirements and integration-cost inference, not measured native speed
superiority. The [platform decision](decisions/001-native-platform.md) records the
broader alternatives. Reusing official Tiles/SDL and established controls avoids
building a new renderer or general policy engine; our bounded bridge fills the
verified integration gap, without claiming no reusable API exists anywhere.
