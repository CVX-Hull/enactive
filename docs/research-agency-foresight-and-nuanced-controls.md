---
owner: lead
status: active
date: '2026-12-13'
scope: 'H2-2026 primary literature synthesis and cross-family architectural analysis for strategic agency, bounded parallel coding foresight, and parameterized control programs (#1378, #1379, #1380, #1381)'
review_trigger: 'Completion of #1378, #1379, #1380 or #1381, or new primary evidence changing a recommendation'
---

# Strategic agency, bounded coding foresight, and parameterized control programs (H2 2026)

**Research cutoff:** `2026-12-13`. Following the [recency rule](decisions/owner-decisions.md#llm-surfaces-first-class-and-recency-2026-12-06), external evidence below is anchored in **H2 2026 (July–December 2026)** primary literature. Every cited `arXiv` paper had its identifier, submission date, title, and abstract verified directly against `arxiv.org/abs/<id>` on `2026-12-13` (read scope: `abstract/metadata verified directly; full PDF not yet read`). External evidence informs hypotheses and design boundaries; none replaces local `$0` offline replay or live CDDA measurement.

---

## 1. Core framing: three distinct capabilities

Following `#1339` Stage 2 Attempt 3 (`c1fc460a`, [Attempt 3 measurement](acceptance/2026-12-13-post-continuity-multi-day-validation-c1fc460a-1339.md)), independent cross-family architectural critique surfaced a foundational separation:

1. **Strategic agency (`#1378`, `#1379`):** What does the player want to accomplish, why, and what observed condition causes it to commit, pivot, or abandon a stagnant approach?
2. **Epistemic / computational capability (`#1380`):** What can the player establish, calculate, and forecast over player-visible evidence using bounded scripts?
3. **Execution capability (`#1381`):** How reliably and cheaply can the player convert an intent into controlled action via parameterized policies or fast reflexes?

These are distinct bottlenecks. Better execution of a stagnant strategy accelerates stagnation; more sophisticated calculation without strategic direction produces information the actor may ignore. Consequently, strategic agency (`#1378`, `#1379`) and temporal grounding (`#1362`) are evaluated ahead of bounded coding foresight (`#1380`) and parameterized control studies (`#1381`).

---

## 2. H2 2026 primary literature matrix (verified `2026-12-13`)

### A. Strategic identity, behavioral anchors, and long-horizon commitment drift (`#1378`, `#1379`)

| Primary source / date | Evidence read and transfer limit | Consequence for Enactive |
| --- | --- | --- |
| [The Story Shapes the Agent: Narrative Priors in LLM Behavior](https://arxiv.org/abs/2607.18566) (`arXiv:2607.18566`), 20 Jul 2026 | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). Narrative framing is associated with larger behavioral variance than abstract persona descriptions and with lower task success in `2/3` tested domains; separately, measured cross-narrative behavioral consistency depends on **concrete behavioral anchors** mapped directly onto actions (removing anchor words cuts measured consistency by `95%`, a consistency result rather than a causal task-success proof). Non-CDDA domains. | Reject poetic character biographies as uncheckable theater. Trial `compass` in `#1379` as `2–3` concrete, player-authored **behavioral anchors** (conflict/risk posture, capability priority, hard lines) inside existing plan prose before adding any schema field. |
| [Prompting Against Persona Drift](https://arxiv.org/abs/2609.24532) (`arXiv:2609.24532`), 21 Sep 2026 | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). Across `1,200` 28-turn runs, static prompt reinjection reduces drift `35–38%`, reflective reminders `22–27%`, and **behavior-specific correction instructions `87%`**; monitoring matters most for *what* to correct rather than *when*. Shorter horizon than multi-day CDDA. | Pair `#1378`'s `>= 2` unchanged-active-cut `strategic-review` with observable termination criteria (`abandon_when`) and reassessment cues focused on concrete progress, alternatives, and stated anchors rather than generic reflection. |
| [Can LLM Agents Stick to the Script? (NCP-Bench)](https://arxiv.org/abs/2608.08160) (`arXiv:2608.08160`), 8 Aug 2026 | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). High linguistic coherence does not imply commitment preservation: strong models show `40–68%` fact-conflict rates and only `42%` commitment survival at `20` turns. Conversational benchmark rather than visual gameplay. | Never equate eloquent plan prose with actual commitment or progress; bind active items to observable `abandon_when` criteria (`#1378`), preserve abandoned aims/failures truthfully, and promote `compass` to a dedicated schema field only if live Authentic Campaign runs demonstrate cross-cut anchor drift. |

### B. Coding agents for analysis, world modeling, and foresight (`#1380`)

| Primary source / date | Evidence read and transfer limit | Consequence for Enactive |
| --- | --- | --- |
| [Compiled Agency: Coding Agents as Game AI Researchers — from a Roguelike to StarCraft II and Civilization](https://arxiv.org/abs/2609.18996) (`arXiv:2609.18996`), 17 Jul 2026 (Sep 2026 catalog) | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). Across `5,000+` frozen replays, coding agents synthesize zero-LLM controllers beating StarCraft II AIs and winning Civilization, **but** exhibit early plateaus, sparse validation of shipped code, and transcript-budget stops; refreshing external validation panels mid-session lifts shipped success `+12.4` percentage points across `9/9` pairs. Transfer limit: structured APIs and resettable practice, not single-life pixel-only `ADR 006`. | Grounded computation helps only when validated against observed outcomes. Require every `#1380` analytical job to separate `observed_inputs -> assumptions -> deterministic_script -> falsifiable_conclusion` and validate prospectively against subsequent visible observations rather than trusting unverified code outputs. |
| [Code as Worlds](https://arxiv.org/abs/2608.27549) (`arXiv:2608.27549`), 27 Aug 2026 | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). Studies abductive `propose -> execute -> verify -> refine` executable world representations for physical reasoning. Controlled reasoning benchmarks rather than partially observed permadeath CDDA. | Scope `#1380` to deterministic/classical calculations over cited player-visible evidence (accounting, feasibility, observed-graph routing, burn rates, pattern diagnostics) after `#1362` provides valid temporal gap semantics; reject pixel-parsing theater and hidden-dynamics simulation. |
| [Code World Model: Coding Agent as World Brain](https://arxiv.org/abs/2608.25927) (`arXiv:2608.25927`), 26 Aug 2026 | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). Studies executable code-driven state evolution paired with video rendering. Requires controlled synthetic/rendered dynamics absent from single-life pixel-only CDDA. | Reinforces using code for structured state accounting over observed facts rather than attempting rendered world simulation over hidden game rules. |
| [Multi-agent coding agents beat Minecraft](https://arxiv.org/abs/2610.22319) (`arXiv:2610.22319`), 15 Oct 2026 | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). Four coding agents wrote `2,783` scripts via Mineflayer and defeated the Ender Dragon in `27h 14m` while **dying `605` times**. Transfer limit: structured game API + unlimited respawns vs. single-life permadeath pixel-only `ADR 006`. | Confirms why unconstrained live trial-and-error script synthesis cannot control permadeath play directly; keep `#1380` strictly read-only over immutable snapshots with zero input custody. |

### C. Parameterized control programs, fast visual reflexes, and single-life limits (`#1381`)

| Primary source / date | Evidence read and transfer limit | Consequence for Enactive |
| --- | --- | --- |
| [ViCoR: Acting by Intent, Reacting by Sight — Visual Conditioned Reflexes for Real-Time VLM Agents](https://arxiv.org/abs/2611.18723) (`arXiv:2611.18723`), 9 Nov 2026 | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). Fixed scripts misfire when scenes shift; pairing main-VLM situational rules with a `680 ms` no-thinking visual reflex branch over live local views offloads `67.8%` of reactions, cuts latency `2.6x` (`14.0 -> 5.4 s`), cuts tokens `36.9%`, lifts success `+11.8%` (`52.9% -> 64.7%`) across `17` games, and lets a low-effort planner beat high-effort deliberative baselines by `+8.1%` at `1/3` token cost. Transfer to turn-based/UI-heavy permadeath CDDA untested. | Directly informs `#1381` Sub-regime B: because `#1300` restricts its proposed stop-only monitor (`admitted_index - verdict_index <= 2`) to low-risk stretches rather than active combat, a fast local-view visual reflex paired with planner-emitted situational rules is a genuinely distinct candidate architecture worth testing at `$0` offline alongside mechanical UI/logistics controllers. |
| [NetHack+: A Configurable Environment for Long-Horizon Agent Research](https://arxiv.org/abs/2612.06161) (`arXiv:2612.06161`), 3 Dec 2026 | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). Reports two distinct findings: interface/harness changes alone yield modest `~1.5x` `BAL_min` gains in single-life play, and in a separate fog-of-war checkpointing evaluation a single-life frontier baseline reaches `4.0%` `BAL_min` / `13.2%` `BAL_max` versus `6.0%` / `30.9%` with checkpoint-guided search (`PAE`). Text/symbol roguelike rather than pixel-only CDDA. | Sets realistic expectations: mechanical control wrappers alone will not solve long-horizon survival or Era-1 stagnation without stronger strategic agency (`#1378`, `#1379`) and temporal/epistemic grounding (`#1362`, `#1380`). |

---

## 3. Cross-family architectural synthesis & resolved design tensions

Two independent clean-context architectural critiques surfaced four genuine tensions reflected in the [13 December post-Attempt-3 owner decision](decisions/owner-decisions.md#post-attempt3-agency-foresight-controls-and-backlog-2026-12-13):

1. **Working-state cleanup & stopping (`#1378`):**
   - *Tension:* One critique favored a zero-schema cut-count notice first and retiring `episode` separately; the other favored retiring `episode` and adding both `abandon_when` and a fixed numeric decision `budget` in `player-working-state/5`.
   - *Resolved direction:* Consolidate `player-working-state/5` once — **retire unused `episode`** (`0/90` non-null across Attempts 1–3: `15 + 41 + 34` sealed revisions, never repurpose into identity), add **optional bounded `abandon_when <= 160 B`** (observable options-framework termination `β`), upgrade **`strategic-review`** to fire on `>= 2` consecutive active-unchanged cuts (distinct from `progress.cuts`, which counts applied cuts for every surviving row, and `parked_cuts`, derived from `cut_count - parked_at_cut`), and **skip fixed numeric `budget` counters** (which risk artificial churn on legitimately slow tasks). Run a `$0` counterfactual check over Attempts 1–3 telemetry before deleting the entire `cut-demand.json` demand-acceleration path (since `40` images and `40` unexamined ops can diverge under token/byte pressure).
2. **Character customization, era progression, and `compass` (`#1379`):**
   - *Tension:* One critique prioritized a player-authored `compass` layer plus capability-expansion `aim` and split campaign assignments; the other rejected prose personas as uncheckable theater.
   - *Resolved direction:* Split frozen **Benchmark (`8/8/8/8`)** and **Authentic Campaign (visible non-Freeform creation)** assignment profiles over one runtime (`P-GENERALITY`). Ground `compass` as `2–3` concrete **behavioral anchors** (`arXiv:2607.18566`) paired with observable capability-expansion framing and `#1378`'s `abandon_when`, **trialed in existing plan prose first**; promote `compass` to a dedicated bounded schema field (excluded from automatic retrieval ranking) only upon demonstrated cross-cut prose drift.
3. **Placement of coding / foresight agency (`#1380`):**
   - *Tension:* Placing a sandboxed code tool inside live Curator (reusing gate/scoping/spectator contracts) vs. isolating coding jobs in a separate parallel Analyst lane.
   - *Resolved direction:* Protect live Curator's exclusive repository lock and fast Attempt 3 timing (`44.2 s` median curator start-to-confirmation, `47.9 s` first hold to publication, `52.9 s` end-to-end cut hold). Keep coding foresight as **on-demand, bounded, read-only parallel Analyst jobs** over immutable evidence snapshots triggered via `player_hint(kind="question")`, publishing durable conclusions solely through Curator's existing `synthesis`/`inference` gate. Run a `$0` offline falsification study on `5–10` real Attempt 2/3 turning points after `#1362` before building any live lane.
4. **Parameterized controls & reflexes (`#1381`):**
   - *Agreement:* `#1083` falsified exact-hash and sliding-template replay (`+1` useful-action proxy decision over exact-hash), not parameterized goal-directed feedback policies, yet foreground already batches `~3.8` actions per hands-on decision (max `32`) and [the `#1300` custody/monitor blueprint](design/supervised-program-custody-and-monitor-boundary.md) restricts its proposed two-batch-slippage (`admitted_index - verdict_index <= 2`) stop-only monitor to low-risk stretches rather than active danger.
   - *Resolved direction:* Keep the `#177` production **No-Go** in force and run a `$0` offline screening audit on exposed fixtures `0774dcaa` and `e0aadb65` (leaving `#1323` unseen holdouts untouched), estimating optimistic **net displaced foreground decisions** (`>= 15%` screening bar) and **threat-adjacent false continuation** (`<= 1%` bar) separately for mechanical UI/logistics controllers and a `ViCoR`-style fast local-view visual reflex while preserving the settled [S1A–S5A (`#1299`)](design/program-capability-slots-and-catalog-boundary.md) and [C1A–C5A / `C2A-2` (`#1300`)](design/supervised-program-custody-and-monitor-boundary.md) blueprints; measured displacement, recovery cost, and failure rates remain reserved for an exercised `S3A` trial.

---

## 4. Authoritative decision and live tracking

The settled direction is recorded in [the owner decision log](decisions/owner-decisions.md#post-attempt3-agency-foresight-controls-and-backlog-2026-12-13). Live status, priorities, and dependencies live solely on [Project `#2`](https://github.com/users/CVX-Hull/projects/2) and the linked issues: [#1378](https://github.com/CVX-Hull/enactive/issues/1378), [#1362](https://github.com/CVX-Hull/enactive/issues/1362), [#1379](https://github.com/CVX-Hull/enactive/issues/1379), [#1367](https://github.com/CVX-Hull/enactive/issues/1367), [#1380](https://github.com/CVX-Hull/enactive/issues/1380), and [#1381](https://github.com/CVX-Hull/enactive/issues/1381).
