---
owner: maintainer
review_trigger: Goals, constraints, stakeholders or assumptions change
status: active
---

# Purpose, constraints and principles

The user owns product direction and constraints.

## Purpose and success

Let the user watch and direct understandable, authentic gameplay performed by an
agent across CDDA-class games, starting with Cataclysm: Dark Days Ahead.
Success includes trustworthy control, a maintainable
harness, reproducible setup, and a project the user can understand and steer.
The user reviews purpose, outcomes and tradeoffs; maintainers need clear contracts
and evidence; contributors need reproducible entry points; upstream compatibility
requires a small understood patch and preserved provenance.

Over the longer term, the project aims to turn authentic, self-directed gameplay
into compelling, evidence-bound **emergent-narrative videos** grounded in enacted
commitments, constraints, decisions, consequences, and discoveries—drawing on
cinema, serialized TV, anime, manga, and online visual-storytelling craft rather
than traditional text literature, and spanning both character-based and
non-character/systemic games (strategy, colony, management, logistics, and other
play processes)
([initial vision](decisions/owner-decisions.md#emergent-narrative-vision-customization-and-1424-two-start-2026-12-16),
[video storytelling pivot](decisions/owner-decisions.md#chronicle-1467-stage-b-video-storytelling-pivot-2026-12-20),
[Story-First redesign](decisions/owner-decisions.md#video-storyboard-1471-stage-a-rejection-and-story-first-redesign-2026-12-20)).
Narrative or video quality never enters the playing agent's objective, curated
knowledge, or gameplay rewards: authentic play stays primary (`P-TRUTH`), and any
future chronicle, director, or video renderer remains strictly read-only
downstream of recorded evidence
([ADR 008](decisions/008-evaluation-and-spectator.md)). The
[current design and execution constraints](#constraints-assumptions-and-decisions)
remain in force.

## Scope of use and what is guaranteed

Enactive is a local gameplay player. It runs a game on a personal computer that is
also used for other things. The user supplies the game and access to a model provider.

Inside that use the project handles what is its own:

- the game process it starts, and the saves and user directory it is given;
- the model service: the provider key, spend, route and service failures;
- the shared computer: files stay in the project, nothing global changes, and the game
  never opens fullscreen;
- what the repository publishes: identities, secrets and licences;
- the integrity of the evidence its claims rest on.

Nothing is guaranteed outside that use. There are no enterprise guarantees: the system
may be stopped or killed at any time, it does not defend against the person running it
or against other software on the same computer, and it keeps no records for an outside
auditor. The [risk register](risks.md) lists the failures that follow from this scope
and the ones excluded by it; a control exists only for a listed risk.

## Constraints, assumptions and decisions

Run windowed, preserve the global environment and keep new dependencies, data and
caches project-local or in explicitly recorded temporary builds. Use version control
and preserve authentic engine behavior: no hidden state or save editing to win a
demonstration.

Current product constraint: designs must apply across CDDA-class games, not depend
on this specific Cataclysm implementation. The product target is continuous
long-horizon play—with operator-initiated pause and resume carrying over game
knowledge and prior player goals, just as a person resumes a long game—rather than
play broken into separate admissions; finite admissions used in testing are bounded
evaluation and budget slices ([decision](decisions/owner-decisions.md#continuous-long-horizon-play-and-broader-pace-scope)).
The design and latency scope covers persistent, long-horizon games with graphical or
textual interfaces across turn-based, real-time-with-pause and faster-paced play,
while actual implementation and play stay CDDA-only until the owner names a second
game ([decision](decisions/owner-decisions.md#research-and-play-stay-cdda-only)).
Game observations, actions and optional shortcuts may differ; the class is not
defined by CDDA menu names, data formats or engine hooks. Record any narrower
assumption explicitly. Broader game genres beyond this scope are a future extension,
not a reason to build speculative infrastructure now. Only the user may relax this
constraint; record a later relaxation as a versioned decision.

Gameplay must be apparently responsive to the observer. Admit the whole
host/model/context/execution configuration on measured useful progress and
quality. A slower model is acceptable only where useful execution covers its
delay and the complete configuration still meets the declared cadence. Capability
alone does not justify stalls. Context cuts must be deterministic with zero
foreground compaction pauses, background services (curation, recall and any optional
reconciliation) must not block foreground play, and working-state updates must add
zero mandatory overhead on routine or urgent turns
([decision](decisions/owner-decisions.md#non-blocking-latency-contract-and-split-1026)).
Numerical budgets belong in the prospective evaluation, with loading and long
activities separately visible and bounded.

Selected architecture constraint: the harness exposes only basic computer
observation/control and mechanical custody, delivery, cancellation and resource
limits. The entire playing system owns game semantics, including menus,
inventory, activities, identity, save/load, progress and loops. A game-specific
classification cannot be a prerequisite for basic input.

Each run has one game target, one controller and one deciding player at a time.
Reassess scope before supporting concurrent games, unattended operation,
distribution or another platform. See [architecture](architecture.md) for the
deployment, [overview](overview.md#what-works-and-what-the-evidence-means) for
qualification and the [curator component](components/curator.md) for curated
memory and its limits.

## P-AUTHORITY Preserve user authority

The user can understand control ownership, stop subsequent remote dispatch, and
use native takeover. Visible limits on interrupting engine-owned activities are
part of the promise. Prefer control clarity over action throughput.

## P-TRUTH Preserve game truth

Only player-visible information informs ordinary play. Report engine observations
and verified outcomes with provenance. Distinguish a delivered input from a
successful objective; preserve failures as evidence.

## P-UNCERTAINTY Make uncertainty explicit

Staleness, lost acknowledgments, conflicting observations and unknown outcomes
must be represented. Stop and reconcile uncertain side effects before another
action. A fresh observation cannot retrospectively prove an old objective.

## P-ISOLATION Contain and reproduce the environment

Know what is installed, where it writes, how to rebuild it, and how to remove it.
Use pinned, verified inputs and project-scoped tooling. Clean setup and recovery
are product capabilities with maintenance obligations.

## P-CHANGE Design for controlled change

Choose architecture, tools and process by the value they add to the overall
objective: reliable independent play, useful learning and a reviewable experience.
Consider capabilities we can adopt or acquire across the existing ecosystem,
including the game engine, platforms, libraries, tools, frameworks and services.
Prefer the smallest effective integration and total delivery/operating cost over
custom ownership or completeness for its own sake. This governs avoiding unnecessary
custom infrastructure in favor of reuse; it never means minimizing diff size or
avoiding a needed schema or architecture change. Remove work that no longer
contributes; adopting a framework is not itself progress.
Value includes long-term capability and learning, not only immediate feature
delivery. Invest in accelerators and enablers when their expected repeated use,
future cost reduction, research value or new options justify the initial effort
and upkeep. Keep assumptions and a useful reassessment point explicit; lack of an
immediate payoff alone is not a reason to reject an investment.

Separate responsibilities around likely changes, explicit authority and testable
contracts. Select tools by capability and total maintenance cost. Keep alternatives
and reversal conditions for consequential decisions. Evaluate mature tools and
existing libraries before implementing generic infrastructure; record why custom
code is needed when reuse cannot satisfy the requirement. Avoid speculative frameworks.
Rely on documented, configured database, operating-system and library guarantees.
Add project logic for the requirements those contracts do not cover, with assurance
proportionate to this local game's actual deployment and consequences. Repeated
checks, recovery layers and abstraction frameworks need a concrete benefit; more
defensive code is not inherently more reliable or maintainable.
Maintain one current contract per boundary. Migrate the whole system together;
do not carry backward-compatibility paths or mixed-version operation.
Judge every design, schema, metric, definition, tooling and process choice purely on
technical suitability, elegance and the actual requirements. Legacy continuity, direct
historical comparability and size of change (diff size, schema bumps, archive churn) are
never requirements unless the owner explicitly asks for them; sealed history only needs
to remain readable via isolated read-only inspection, and fresh play data can always be
generated when needed
([4 December decision](decisions/owner-decisions.md#zero-legacy-drag-historical-only-versioning-2026-12-04),
[17 December decision](decisions/owner-decisions.md#post-1424-architecture-and-no-historical-comparability-constraint-2026-12-17),
[S-MIGRATION](standards/migration.md)).

Reduce uncertainty through meaningful working slices and real development play
before paying for comprehensive qualification. Match assurance to the claim and
consequence; preserve failures and strengthen acceptance once the behavior composes.

## P-GENERALITY Build the capacity to discover

Prefer interaction, search, learning and feedback mechanisms that remain useful
as tasks and interfaces change. Following the [Bitter Lesson cross-check](research.md#generality-and-the-bitter-lesson),
engineer the substrate for discovery; do not make our catalogue of game knowledge
the boundary of what the player can try. Domain shortcuts belong in the playing system as replaceable aids
with explicit scope and demonstrated value. The player must be able to reconsider
them using current observations and ordinary interface actions.

Keep shared player, memory, learning, orchestration and evidence responsibilities
separate from game-specific observation/input bindings and knowledge. Preserve
identity, provenance and uncertainty across that boundary. A CDDA-specific
integration may be necessary; requiring it throughout the shared design is not.

Changing labels, layouts, menu implementations or behavior over time should call
for player adaptation, not an engineer-authored handler for every variation.
This is a design preference and evaluation obligation, not a claim of universal
learning or permission to remove provenance, user control or finite limits.

As we apply Sutton's lesson, it concerns capability: what the player can do
should grow with search, learning and computation. We do not apply it to
evidence. Classical methods (statistics, measurement, causal identification,
control theory) verify claims, bound error and decide evaluations. They may
also supply structure inside the player when one game-independent procedure
fits it to each game from player-visible experience. Agents and learning
propose, search and iterate; classical checks with stated assumptions judge
claims about the result. Avoid the worst of both: hand-tuned pipelines that cap
what the player can try, and claims that nothing independent checks. A
classical component inside the player gives way when a general method matches
or beats it on the same pre-registered evaluation, including the declared
cadence and cost.

State each capability we design for the player through explicit mathematical
representations (for example as an optimization, estimation, decision or
control problem), each with its objective, signals and invariants, drawn from
whichever field fits, not only from LLM and agent work. No single
representation is assumed true: we look for the ones that open new approaches,
analyses or usable signals, as interdisciplinary breakthroughs do, and keep
alternatives while they suggest different approaches. Representations are
design analyses, not parallel implementations. A representation states what is
optimized and checked, not how the player searches or learns; classical
components inside the player still meet the conditions above. Each LLM or agent
call fills a defined role in a representation, meaning the part it proposes,
evaluates or estimates and what checks its output, and is justified against that
representation; the call does not replace it.

## P-KNOWLEDGE Maintain trustworthy knowledge and evidence

Facts have one authoritative home. Current guidance, proposals, historical
choices and observations have explicit status. Keep evidence sufficient to
assess claims, and improve or retire controls based on what they detect.
Separate durable evidence from the context needed for the next decision.
Retaining a complete record does not require repeatedly showing it to a model.
Preserve exact recall, unfinished obligations and uncertainty while keeping the
active working context sufficient and proportionate.

## P-REVIEW Make the project understandable and governable

Progressive detail lets the user review purpose, behavior, limitations and tradeoffs
without reconstructing code or chat history. Preserve consequential details in
high-level explanations. Cohesive changes and clear briefs protect user attention.

## Quality priorities and conflicts

User constraints and authentic behavior take precedence over speed. Within those
bounds, prioritize control clarity, recoverability, watchability, maintainability
and reproducibility. Measure efficiency separately from correctness or survival.
A tradeoff affecting the user's guarantees must be surfaced explicitly; the lead
may adjudicate ordinary implementation choices within authorized scope.
Internal exceptions cannot waive user constraints.

Translate principles into concrete scenarios and [standards](engineering.md).
Examples: stale input causes no dispatch; a timeout cannot trigger automatic
replay; a new contributor can follow setup; the user can find current limitations
and the next decision from the overview. Controls and their limits are in the
[controls page](controls.md). Principles themselves require reasoned review, not
an assertion that a syntax checker proves them.
