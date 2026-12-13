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

These are distinct bottlenecks. Better execution of a stagnant strategy accelerates stagnation; more sophisticated calculation without strategic direction produces information the actor may ignore. Consequently, **strategic agency (`#1378`, `#1379`) and temporal grounding (`#1362`) sequence ahead of bounded coding foresight (`#1380`) and parameterized control studies (`#1381`)**.

---

## 2. H2 2026 primary literature matrix (verified `2026-12-13`)

### A. Strategic identity, behavioral anchors, and long-horizon commitment drift (`#1378`, `#1379`)

| Primary source / date | Evidence read and transfer limit | Consequence for Enactive |
| --- | --- | --- |
| [The Story Shapes the Agent: Narrative Priors in LLM Behavior](https://arxiv.org/abs/2607.18566) (`arXiv:2607.18566`), 20 Jul 2026 | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). Narrative framing drives more behavioral variance than abstract persona descriptions and degrades task success in `2/3` tested domains unless grounded; cross-narrative behavioral consistency comes from **concrete behavioral anchors** mapped directly onto actions (removing anchor words cuts consistency by `95%`). Non-CDDA domains. | Reject poetic character biographies as uncheckable theater. Trial `compass` in `#1379` as `2–3` concrete, player-authored **behavioral anchors** (conflict/risk posture, capability priority, hard lines) inside existing plan prose before adding any schema field. |
| [Prompting Against Persona Drift](https://arxiv.org/abs/2609.24532) (`arXiv:2609.24532`), 21 Sep 2026 | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). Across `1,200` 28-turn runs, static prompt reinjection reduces drift `35–38%`, reflective reminders `22–27%`, and **behavior-specific correction instructions `87%`**; monitoring matters most for *what* to correct rather than *when*. Shorter horizon than multi-day CDDA. | Pair `#1378`'s `>= 2` unchanged-active-cut `strategic-review` with observable termination criteria (`abandon_when`) and reassessment cues focused on concrete progress, alternatives, and stated anchors rather than generic reflection. |
| [Can LLM Agents Stick to the Script? (NCP-Bench)](https://arxiv.org/abs/2608.08160) (`arXiv:2608.08160`), 8 Aug 2026 | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). High linguistic coherence does not imply commitment preservation: strong models show `40–68%` fact-conflict rates and only `42%` commitment survival at `20` turns. Conversational benchmark rather than visual gameplay. | Never equate eloquent plan prose with actual commitment or progress; bind active items to observable `abandon_when` criteria (`#1378`), preserve abandoned aims/failures truthfully, and promote `compass` to a dedicated schema field only if live Authentic Campaign runs demonstrate cross-cut anchor drift. |

### B. Coding agents for analysis, world modeling, and foresight (`#1380`)

| Primary source / date | Evidence read and transfer limit | Consequence for Enactive |
| --- | --- | --- |
| [Compiled Agency: Coding Agents as Game AI Researchers — from a Roguelike to StarCraft II and Civilization](https://arxiv.org/abs/2609.18996) (`arXiv:2609.18996`), 17 Jul 2026 (Sep 2026 catalog) | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). Across `5,000+` frozen replays, coding agents synthesize zero-LLM controllers beating StarCraft II AIs and winning Civilization, **but** exhibit early plateaus, sparse validation of shipped code, and transcript-budget stops; refreshing external validation panels mid-session lifts shipped success `+12.4` percentage points across `9/9` pairs. Transfer limit: structured APIs and resettable practice, not single-life pixel-only `ADR 006`. | Grounded computation helps only when validated against observed outcomes. Require every `#1380` analytical job to separate `observed_inputs -> assumptions -> deterministic_script -> falsifiable_conclusion` and validate prospectively against subsequent visible observations rather than trusting unverified code outputs. |
| [Code as Worlds](https://arxiv.org/abs/2608.27549) (`arXiv:2608.27549`), 27 Aug 2026; [Code World Model: Coding Agent as World Brain](https://arxiv.org/abs/2608.25927) (`arXiv:2608.25927`), 26 Aug 2026 | Abstracts/metadata directly verified on `2026-12-13` (full PDFs not read). Abductive `propose -> execute -> verify -> refine` executable world representations support quantitative foresight when grounded in observable state transitions. Controlled reasoning benchmarks rather than partially observed permadeath CDDA. | Scope `#1380` to deterministic/classical calculations over cited player-visible evidence (accounting, feasibility, observed-graph routing, burn rates, pattern diagnostics) after `#1362` provides valid temporal gap semantics; reject pixel-parsing theater and hidden-dynamics simulation. |
| [Multi-agent coding agents beat Minecraft](https://arxiv.org/abs/2610.22319) (`arXiv:2610.22319`), 15 Oct 2026 | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). Four coding agents wrote `2,783` scripts via Mineflayer and defeated the Ender Dragon in `27h 14m` while **dying `605` times**. Transfer limit: structured game API + unlimited respawns vs. single-life permadeath pixel-only `ADR 006`. | Confirms why unconstrained live trial-and-error script synthesis cannot control permadeath play directly; keep `#1380` strictly read-only over immutable snapshots with zero input custody. |

### C. Parameterized control programs, fast visual reflexes, and single-life limits (`#1381`)

| Primary source / date | Evidence read and transfer limit | Consequence for Enactive |
| --- | --- | --- |
| [ViCoR: Acting by Intent, Reacting by Sight — Visual Conditioned Reflexes for Real-Time VLM Agents](https://arxiv.org/abs/2611.18723) (`arXiv:2611.18723`), 9 Nov 2026 | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). Fixed scripts misfire when scenes shift; pairing main-VLM situational rules with a `680 ms` no-thinking visual reflex branch over live local views offloads `67.8%` of reactions, cuts latency `2.6x` (`14.0 -> 5.4 s`), cuts tokens `36.9%`, lifts success `+11.8%` (`52.9% -> 64.7%`) across `17` games, and lets a low-effort planner beat high-effort deliberative baselines by `+8.1%` at `1/3` token cost. Transfer to turn-based/UI-heavy permadeath CDDA untested. | Directly informs `#1381` Sub-regime B: slow asynchronous VLM monitors (`3.15 s` p50 / `7.28 s` p95, `<= 2` batch slippage in `#1300`) cannot safely run danger-adjacent loops, whereas a fast local-view visual reflex paired with planner-emitted situational rules is a genuinely distinct architecture worth testing at `$0` offline alongside mechanical UI/logistics controllers. |
| [NetHack+: A Configurable Environment for Long-Horizon Agent Research](https://arxiv.org/abs/2612.06161) (`arXiv:2612.06161`), 3 Dec 2026 | Abstract/metadata directly verified on `2026-12-13` (full PDF not read). In single-life fog-of-war roguelike play, interface/harness tweaks alone yield modest `~1.5x` `BAL_min` gains; a frontier single-life baseline reaches `4.0%` `BAL_min` / `13.2%` `BAL_max`, while checkpoint-guided search (`PAE`) reaches `6.0%` / `30.9%`. Text/symbol roguelike rather than pixel-only CDDA. | Sets realistic expectations: mechanical control wrappers alone will not solve long-horizon survival or Era-1 stagnation without stronger strategic agency (`#1378`, `#1379`) and temporal/epistemic grounding (`#1362`, `#1380`). |

---

## 3. Cross-family architectural synthesis & resolved design tensions

Two independent clean-context architectural critiques surfaced four genuine tensions that the settled backlog resolves cleanly:

1. **Working-state cleanup & stopping (`#1378`):**
   - *Tension:* One critique favored a zero-schema cut-count notice first and retiring `episode` separately; the other favored retiring `episode` and adding both `abandon_when` and a fixed numeric decision `budget` in `player-working-state/5`.
   - *Settled middle path:* Consolidate `player-working-state/5` once — **retire unused `episode`** (`0/90` usage across Attempts 2–3, never repurpose into identity), add **optional bounded `abandon_when <= 160 B`** (observable options-framework termination `β`), upgrade **`strategic-review`** to fire on `>= 2` consecutive active-unchanged cuts (distinct from cumulative parked age `progress.cuts`), and **skip fixed numeric `budget` counters** (which risk artificial churn on legitimately slow tasks). Run a `$0` counterfactual check over Attempts 1–3 telemetry before deleting the entire `cut-demand.json` demand-acceleration path (since `40` images and `40` unexamined ops can diverge under token/byte pressure).
2. **Character customization, era progression, and `compass` (`#1379`):**
   - *Tension:* One critique prioritized a player-authored `compass` layer plus capability-expansion `aim` and split campaign assignments; the other rejected prose personas as uncheckable theater.
   - *Settled middle path:* Split frozen **Benchmark (`8/8/8/8`)** and **Authentic Campaign (visible non-Freeform creation)** assignment profiles over one runtime (`P-GENERALITY`). Ground `compass` as `2–3` concrete **behavioral anchors** (`arXiv:2607.18566`) paired with observable capability-expansion framing and `#1378`'s `abandon_when`, **trialed in existing plan prose first**; promote `compass` to a dedicated bounded schema field (excluded from automatic retrieval ranking) only upon demonstrated cross-cut prose drift.
3. **Placement of coding / foresight agency (`#1380`):**
   - *Tension:* Placing a sandboxed code tool inside live Curator (reusing gate/scoping/spectator contracts) vs. isolating coding jobs in a separate parallel Analyst lane.
   - *Settled path:* Protect live Curator's `44.2 s` median cut-unblocking critical path and exclusive repository lock. Keep coding foresight as **on-demand, bounded, read-only parallel Analyst jobs** over immutable evidence snapshots triggered via `player_hint(kind="question")`, publishing durable conclusions solely through Curator's existing `synthesis`/`inference` gate. Run a `$0` offline falsification study on `5–10` real Attempt 2/3 turning points **after `#1362`** before building any live lane.
4. **Parameterized controls & reflexes (`#1381`):**
   - *Agreement:* `#1083` falsified static exact-frame macro replay, not parameterized feedback policies, yet foreground already batches `~3.8` actions/decision (max `32`) and `#1300`'s `3–7 s` / `<= 2` batch slippage rules out slow async VLM combat monitors.
   - *Settled path:* Keep the `#177` production **No-Go** in force and run a `$0` offline audit on exposed fixtures `0774dcaa` and `e0aadb65` (leaving `#1323` unseen holdouts untouched), scoring **net displaced foreground decisions** (`>= 15%` bar) and **threat-adjacent false continuation** (`<= 1%` bar) separately for mechanical UI/logistics controllers and a `ViCoR`-style fast local-view visual reflex while preserving `#1299`/`#1300`'s S1A–S5A / C1A–C5A blueprint.

---

## 4. Tracked backlog sequence (`$0.00`, zero implementation started)

Recorded in [the owner decision log](decisions/owner-decisions.md#post-attempt3-agency-foresight-controls-and-backlog-2026-12-13):
1. **`#1378` (`Important`):** `player-working-state/5` (`abandon_when`, retire `episode`, active-unchanged `strategic-review`, reassessment cue, spectator parity) + `$0` `demand_steps` counterfactual check and conditional full removal.
2. **`#1362` (`Important`):** Indeterminate temporal gap semantics in Curator (unblocks long-horizon temporal soundness and `#1380`).
3. **`#1379` (`Important`):** Split Benchmark vs. Authentic Campaign assignment profiles + behavioral-anchor `compass` & capability-expansion framing (first Authentic Campaign runs after `#1378` + `#1362` + `#1379`, under separate finite `C-SPEND` approval).
4. **`#1367` (`Important`, sequenced behind `#1378`/`#1362` while current batch-tier route stays live):** Curator route pricing/config readiness.
5. **`#1380` (`Follow-up`, gated behind `#1362`):** `$0` offline grounded parallel Analyst feasibility study.
6. **`#1381` (`Follow-up`, parallel `$0` gate; `#177` production No-Go retained):** `$0` offline parameterized control & fast visual-reflex feasibility study.
