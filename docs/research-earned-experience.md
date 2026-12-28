---
owner: lead
status: active
date: '2026-12-28'
review_trigger: Transfer evidence, a change of player route, or a proposal to use prior experience or change a live objective
scope: 'Transferring experience, game expertise and user direction across long tasks'
---

# Does earlier experience help a player make a better choice?

## At a glance

**Test the value of a specific lesson when a decision recurs.** Shorter
search, better action and fewer mistakes can come apart. A useful lesson
can also come with an obsolete name or control. The [local comparison](acceptance/2026-12-28-learning-across-campaigns-1677.md)
found both a useful direction key and an old load target in the same
source. The [proposal](design/earned-experience.md) separates reuse from
new owner direction under [#445](https://github.com/CVX-Hull/enactive/issues/445).

The search through 28 December 2026 covered learning across episodes,
negative transfer, persistent environments, game knowledge, mixed
initiative and loss of control. We checked the primary preprints below.
Dates refer to the versions read. These are selected comparisons, with
no common effect size or independent replication here.

## How the evidence changes the comparison

| Primary source / date | Read scope | Transfer limit | Consequence |
| --- | --- | --- | --- |
| [Lowe and Keemink, SpireBench, 2610.12596v2](https://arxiv.org/html/2610.12596v2) · 1 Dec 2026 | Abstract, naming ablation and Appendix K.4–5, especially Table 40. Across 80 matched pairs on eight models, the model's own frozen memory averaged 17.4 floors versus 15.3 for the themed baseline. The supplied guide averaged 13.4. | Deck-building game, changed names and structured play. The own-memory difference has no significance mark in this table. The two additions differ in content and cost. | Separate earned experience, prior model familiarity and authored guidance. Include the extra reasoning cost. A handbook can hurt. |
| [Wang et al., EvoMemBench, 2605.18421v3](https://arxiv.org/html/2605.18421v3) · 30 Oct 2026 | Table 5 and discussion of Figures 3–4 in §5.2. Easy knowledge accuracy was 52.1% without memory and at most 50.0% with memory on the compared backbone. Cross-environment execution was less consistent on ALFWorld than in tool use. | Benchmark tasks and memory implementations differ from long graphical play. Easy tasks can already be within reach. | Include cases with an obvious current answer, a changed setup and no useful prior lesson. Count harm and unnecessary consultation. |
| [Ma et al., From Episodic to Continual Robot-Use Agents, 2612.31068v1](https://arxiv.org/html/2612.31068v1) · 18 Dec 2026 | Visual records in §3.4 and runtime ablation in Table 2. Adding memory raised mean completion from 91.7% to 99.2% and reduced travel from 218.46 to 139.29 metres. | Simulated persistent scenes. An earlier object location can remain useful there. An unrelated world breaks that assumption. | Compare continuing one history separately from a new survivor inheriting a procedure. Charge travel and check the end result. |
| [Pan et al., DuplexCUA-Bench, 2612.32416v2](https://arxiv.org/html/2612.32416v2) · 23 Dec 2026 | English Web goal changes, §4.2. Of 299 changes successfully made, 81 left another requirement unmet. | Scripted interjections during computer tasks. Primarily accessibility-tree observations. These numbers do not predict player compliance. | Check that the original constraints still hold after the player accepts new direction. Count the skipped and declined opportunities as well. |
| [Lv et al., RudderBench, 2612.09477v2](https://arxiv.org/html/2612.09477v2) · 14 Dec 2026 | Abstract and event comparisons in §5. Among 609 designated trajectories with writes after a stop, 412 reported stopping. Tool enforcement prevented effective violations in the comparison. | Selected synthetic business tasks with unequal repeated sampling. A mechanical stop and an in-game preference have different semantics. | Retain independent input revocation. Use effects and receipts when assessing an agent's account of compliance. |

## When is memory enough?

[The container cases](acceptance/2026-12-28-learning-from-predecessors-1685.md)
show the difference between knowing the requirements, remembering a
previous failure and making a different choice. A second search through
28 December 2026 covered procedural skill learning, memory revision,
interference and forgetting. The primary comparisons below favor a
plain account of the same evidence as an additional baseline. They also
give a reason to keep executable procedures as a separate question.

| Primary source / date | Read scope | Transfer limit | Consequence |
| --- | --- | --- | --- |
| [Wang et al., verified experience, 2612.07455v1](https://arxiv.org/html/2612.07455v1) · 4 Dec 2026 | §4.2, Tables 3–4. On 216 paired task and store combinations per budget, verified repairs gained 10.6 and 12.0 percentage points over no memory at 24 and 48 calls. Gains of 4.6 and 6.9 points over summaries were inconclusive. | Recurring coding and terminal tasks permit rerunning checks. A survivor may face a new situation only once. | Compare against the same source evidence in plain language. A result that beats an empty start need not justify added machinery. |
| [Zhang et al., MMSkills, 2605.13527v3](https://arxiv.org/html/2605.13527v3) · 1 Jun 2026 and [Liu et al., VisualAgentBench, 2408.06327v1](https://arxiv.org/html/2408.06327v1) · 12 Aug 2024 | MMSkills Table 2 and §3 discussion. On VAB-Minecraft, Gemini 3 Flash reached 67.24% success without skills, 68.96% with text and 73.28% with multimodal skills. VisualAgentBench Appendix B describes the available actions. | The game supplies crafting and smelting scripts and a low-level controller. The full method also changes the visual context. | Distinguish a helpful picture from the benefit of transferring procedural text or adding actions. |
| [Chen et al., Success Leaves Detours, 2609.22120v1](https://arxiv.org/html/2609.22120v1) · 20 Aug 2026 | §§3.1, 4.4, Figure 3. Holding procedure content and budgets fixed, executable representation cut actions per success from 29.4 to 17.8 in ScienceWorld and 42.7 to 21.9 in J-TTL. | Repeated attempts with deterministically parsed observations including admissible actions. No equivalent source of state is established here. | Memory may leave execution costs unresolved. Measure those costs independently before considering a different intervention. |
| [Huang et al., ReScopeBench, 2611.05450v2](https://arxiv.org/html/2611.05450v2) · 23 Nov 2026 | §3.3.2, Figure 4c and Appendix C. Across 487 previously correct cases, coverage of replacement information rose from 21.47% to 64.63% over four affected tasks. Coverage of still-valid information went from 89.05% to 91.07%. | Selected cases and judged memory contents. When a change is observable differs by task. | Test whether invalidated advice stops surfacing and still-useful knowledge survives. Then check actual use separately. |
| [Yang et al., PATH-Bench, 2608.01149v2](https://arxiv.org/html/2608.01149v2) · 21 Nov 2026 | §4.3, Table 2 and Appendix D. Filtering a retrieved bundle at use on 20 sequences reduced measured forgetting. For AutoSkill on negative-dominant WildToolBench histories, forgetting fell 3.76 points while average performance fell 0.09 points. | One additional model call to keep, abstract or ignore the bundle. The study does not test destructive deletion. | Measure distraction, cost and task outcomes independently of retention. Preserve the historical account when withdrawing advice. |

## What remains unknown

Will a player look for the lesson when it matters, spot a mismatch,
and do better after paying for the extra context? Prior work here on
[working memory](research-strategic-working-memory.md), [off-screen evidence](research-long-horizon-offscreen-memory.md)
and [conflicting beliefs](research-belief-under-conflict.md) distinguishes
having evidence from acting on it. A model can name a good response in a
short probe while behaving differently over a long pursuit. The
[failed reproduction](acceptance/2026-12-14-epistemic-subtraction-probe-stage2-1408.md)
limits the case for further tactical wording experiments. None of these
papers identifies a safe escape tactic for a CDDA survivor.
