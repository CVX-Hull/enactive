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

### What remains unknown

Will a player look for the lesson when it matters, spot a mismatch,
and do better after paying for the extra context? Prior work here on
[working memory](research-strategic-working-memory.md), [off-screen evidence](research-long-horizon-offscreen-memory.md)
and [conflicting beliefs](research-belief-under-conflict.md) distinguishes
having evidence from acting on it. A model can name a good response in a
short probe while behaving differently over a long pursuit. The
[failed reproduction](acceptance/2026-12-14-epistemic-subtraction-probe-stage2-1408.md)
limits the case for further tactical wording experiments. None of these
papers identifies a safe escape tactic for a CDDA survivor.
