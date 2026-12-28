---
owner: lead
status: historical
date: '2026-12-27'
scope: 'Self-chosen projects through interruption, time to useful effects and verification in recorded Watch'
---

# Can a returning observer tell whether earlier work paid off?

## At a glance

**Historical.** The [integrated result](acceptance/2026-12-27-cooking-and-the-lost-commitment-1648.md) records the stopped outcome and the limits of these proposals.

[Milestone 13](https://github.com/CVX-Hull/enactive/milestone/13) joins
[autonomy](https://github.com/CVX-Hull/enactive/issues/445) and
[Watch](https://github.com/CVX-Hull/enactive/issues/143) in one experience.
A survivor independently invests before saving, uses the investment after reload
and completes something that visibly improves their situation. A returning
observer can verify the same story in two interactions.
[Response time](https://github.com/CVX-Hull/enactive/issues/164) is a separate result.

**Recommendation.** Fix recorded step accuracy first. Test whether revised
planning guidance can better preserve an unmet condition when changing course.
Give the observer the numbered actions and pictures needed to challenge the player's account.
Keep the current flat plan and retrieval system. Leave speed optimization parked.

These are design proposals from [discovery](https://github.com/CVX-Hull/enactive/issues/1645).
The [owner decision](decisions/owner-decisions-archive.md#independent-project-outcome)
covers offline work. No new play, expenditure or change in runtime behavior follows
from this research. The [previous attempt](acceptance/2026-12-27-water-treatment-after-reload-1638.md)
remains unsuccessful.

## What survived the interruption?

The useful distinction is between **purpose**, **means still needed** and
**benefit earned**. A player can correctly preserve one while losing another.
The cases below are exposed histories. A and B denote opening and return.
An r number is a revision. A later citation does not date a decision to the picture.

| History | Evidence available at the time | What a good explanation must preserve |
| --- | --- | --- |
| [Erasmo, #1638](acceptance/2026-12-27-water-treatment-after-reload-1638.md#what-the-pot-made-possible) | A615 shows the pot pickup. At B24 the recipe recognizes a tool, with heat and water missing. B81 offers the pot. At B103 there is water, a pot and pre-existing frozen clean water. | A usable tool is progress. The origin of the bottled water is uncertain. No proof of boiling or a new safe supply. |
| Same return under threat | r49 repurposes p6 for rocks and p8 carries the alternative heat search. By r67 p8 concerns combat and p9 parks water until safe. r68 closes combat. At r71 one active item combines stamina recovery and water. | The broad purpose survived a defensible diversion. The pot and missing heat are absent from p9 and the r72 summary. The search could have become infeasible. Neither permanent abandonment nor retrieval failure is established. |
| [Container failure, #1558](acceptance/2026-12-27-unfinished-goals-after-reload-1622.md) | B78 lacks a container. B81 follows a decision to pour the result away. r37 cites B81. B112 shows an additional hot clean portion in a bottle. r39 cites B112. Request 147 corrects an overbroad closure. | Credit actual storage and later reassessment. Keep the discarded portion, replacement of earlier contents and unresolved food and shelter separate. No claim that the opening investment earned this gain. |
| [Shelter, #1627](acceptance/2026-12-27-shelter-goal-dispositions-1627.md) | r41 cites entry at B129. r43 cites the carried rations at B136. A clang interrupts the survey. The later zombie warning cannot explain the earlier retreat. | Credit supplies without completing the separate rooftop inquiry. |
| [Pursuit, #1548](acceptance/2026-12-27-unfinished-goals-after-reload-1622.md) | B345 has a clear sidebar. The switch to water appears at B346. r47 returns to retreat under a different ID. B350 shows the soldier. | A reasonable local decision can be superseded. Do not infer lasting safety or require persistence through danger. |
| [Arrows, #1461 via #1570](acceptance/2026-12-26-commitment-reuse-1570.md) | r77 parks an unfinished batch for sleep. r79 returns to a specific 92% workpiece. Request 205, capture 8322, shows ten arrows. | Specificity can survive interruption with today's representation. This sequence is within one sitting. Preserve the failed operational verdict. |

**How to check.** At `89d56c60`, use the linked records' admission and frame
joins. In each retained return, read the sealed session database immutably.
Group every operation sequence by `final_json.source.source_id`, compare the
retained PNG digest with `source.sha256` and inspect the picture. Compare each
working-state commit's item text, status, conditions and source refs with the
preceding revision and lifecycle summary. Join the plan in force by session,
step time and verified commit, separately from a subsequent explanation.
For example r42 cites B103, while the r71 citation matches **both** B602 and
B603. In UTC, B602 is an input at 23:16:52.917, the r71 update returns
at 23:17:00.902 and B603 is an observation at 23:17:14.580. Only B602
precedes that update. Cuts, plan edits and input steps have different clocks. No new play,
unseen sample, causal estimate or change to the original scoring.

## What to change in the playing system

The [existing assignment](../data/assignments/authentic-campaign-profile.md)
already invites a durable aim. The [guide](player-guide.md) permits an empty plan,
one active item among six, observable readiness, abandonment and optional refs.
The [strategic review](../tools/player_host/host.mjs) introduced in
[#1388](https://github.com/CVX-Hull/enactive/pull/1388) already addresses
unchanged work and long spans. On the #1638 return, actor one's tail notices
included strategic review at requests 60, 232, 398 and 582. Presence does not
show that the player used the advice. More reminders have no demonstrated target.

**Test a replacement for existing guidance at a substantive update.** For example,

> When changing course, keep what you were trying to improve, what you already
> have and what still stands in the way together in the plan. Say what would
> make returning worthwhile or rule it out. Recheck the situation before acting.
> Leave unfinished parts open or explain why you dropped them.

Put the useful distinction early in the item's own text. Use the existing
conditions when parking or changing status. Keep the overarching aim independent
of the current tactic. A player may abandon the method, the project or both.
Immediate danger takes precedence. No requirement to add items, annotate each
input or pursue a preselected task. An extra update competes with an action for
a response. Preserve the existing call pattern.

**Offline comparison.** Assemble the entire unchanged and proposed player
surfaces. Use the same observed prefixes, stopping before the outcome. Compare
a carried tool with and without evidence of its missing prerequisite, and a safe
return with a renewed threat. Label constructed contrasts explicitly. Trace
which distinction remains visible after a cut, tight briefing, handoff, recovery
and clean reload. The [projection](../tools/player_host/working-state.mjs)
can shorten prose and omit refs. A source pin cannot promise recall. Check
prompt size and any loss of observations, safety instructions or alternatives.
Reject wording that merely repeats the current advice, needs extra calls or
displaces more useful information. A hand-written improved plan demonstrates
representability only. Whether a free player writes it and acts better stays open.

**Why defer structure?** Both independent critiques favored trying existing
fields. A goal tree with explicit succession could help competing branches and
detect silent loss. Its hardest case here is the same purpose under different
items while an old ID changes meaning. A typed edge still expresses an assertion.
Reconsider it if independent cases repeatedly lose a necessary relationship
despite adequate prose and delivery, and paired examples show which decision
an explicit link would change. A new representation then needs one coordinated
migration through persistence, briefing and spectator views. Reopen memory work
only for an actionable conflict. Keep game semantics out of computer control.

## What a returning observer should see

**Accuracy before selection.** In [Watch](../web/app/watch.js) the paint effect
captures the recorded sequence and wall time but depends on the image URL and
Hold. Step 603 reuses 602's picture. Advancing can leave the painted plan at
r70 although a fresh 603 shows r71. Bind the recorded presentation to session,
sequence, frame and time. Only advance the displayed identity with the matching
paint or verified reuse. Compare Next, back, links and direct loads. Retain
Hold, cancellation, unavailable images, failed decode, live following and
independent Pause. Correct intent alone missed this error.

**A two-interaction proposal.** The [current return view](../web/app/catchup.js)
from [#1642](https://github.com/CVX-Hull/enactive/pull/1642) can surface an
incidental closure first. Its prior link takes the last matching citation across
items to another tab. Its intersection of opening and final IDs misses p9.
Try the following on the same page, without selecting the winning project for
the observer or sending anything back to the player.

1. Default to the earlier commitments beside the latest outstanding work,
   including new IDs. Show which earlier items have numbered support. Selecting
   one reveals its evidence and a short chronological choice of changes, with
   earlier and later item wording visible. Prefer direct supporting steps over
   unrelated closures. Label uncertain connections as candidates.
2. Selecting a change shows both numbered pictures, sessions, available
   inputs and intents, the plan then in force, the later claim or correction
   and remaining work together. Allow a reader to conclude that nothing was gained. Keep a
   missing earlier receipt visible even when later evidence is strong.

Require the earlier session and finish digest match and time ordering. Resolve
each item's own citations separately. The [viewer](../harness/viewer/views.py)
can return the minimum sequence and the [browser](../web/app/data.js) can take
the first local match. Neither proves a unique action. For action credit,
require the exact numbered operation and its receipt, matching source, ordered trace and a visible result
supporting the specific claim. The [feed](../harness/viewer/feed.py) bounds
keys, arguments, receipts and intent. Show omissions and unknown completeness.
If a decisive part is unavailable or several actions still fit, show the
candidates without assigning unique credit.
Distinguish other calls on the same picture. Preserve multiple candidates,
stale catalog entries, page gaps, missing sources and unknowns. Use bounded
reads around the candidate. A page-local miss cannot prove absence. If the
existing views cannot support the association, stop and identify the missing
fact before considering a producer change.

**What would disprove the design?** Compare with unchanged `89d56c60` at
1440 × 1000 on identical histories. Use fresh unaided readers per condition
before showing routes or expected answers. Start at default latest Resume,
count every interaction including scrolling and session changes. Ask what
changed, what supports it and what remains. Score the earlier investment,
decisive step, numbered evidence, revision, consequence and residue separately.
Require fewer interactions or a specific ambiguity resolved without accuracy
loss. Treating p6's rock survey as the same work solely by ID, losing p9,
claiming payoff on #1638, missing real storage on #1558 or relabeling a
later note as an earlier intention defeats the design. Neither case establishes
the whole outcome. An agent reading cannot establish human comprehension.

## Where the time went

The [timing joins](acceptance/2026-12-27-water-treatment-after-reload-1638.md#time-to-visible-effects)
put 89.4% of selected time in responses, including transport. One concrete
upper bound helps decide whether to optimize the filter loop. In the return
actor's monotonic milliseconds, subtract request 176 start (766792.256) from
183 tool result (811550.451) for steps 163–170. Even deleting **all 44.758 s**
would remove only 1.52% of 2,952.364 s in that window with everything else fixed.
That includes useful work and cancellation. It is neither an achievable saving
nor a bound on a matched subtask median.

Keep the [wilderness correction](acceptance/2026-12-27-wilderness-benchmark-1589.md)
and shelter warning as controls. Do not extend batches blindly. Select speed
work only with a consequential avoidable delay and credible comparison. Freeze
a common visible opportunity, completion, timeout and attribution signature.
Use consecutive matched cases, at least five per side, retain failures and
test the result under equal reference waits. Require a 20% lower median time
to the same effect without worse completion, cost, safety or stalls. No
speed credit from service variation. Missing coverage cannot veto the project.

## Primary research and limits

Search through 27 December 2026 covered long-horizon games, goal management,
memory ablations, error recovery, action timing, interruption, stream catch-up
and verification. The table identifies the parts read directly, including
negative results. Dates for preprints refer to the versions used. These studies
motivate discriminating comparisons. None establishes an Enactive effect.

| Primary source / date | Read scope | Transfer limit | Consequence |
| --- | --- | --- | --- |
| [Voyager](https://arxiv.org/html/2305.16291v2), 19 Oct 2023 | §3 and Appendix B.3, automatic, fixed and random curricula | Privileged game API and executable skills | Keep opportunity selection distinct from ability to execute. Do not assign the winning task. |
| [AgentOdyssey](https://arxiv.org/html/2606.24893v3), 23 Nov 2026 | Figure 5 and failure examples, repeated invalid moves despite feedback | Text worlds and fixed step budgets | Look for changed prerequisites and real recovery even when actions repeat. |
| [GameStation](https://arxiv.org/html/2612.05164v1), 3 Dec 2026 | §5.5, Table 7. Removing agent-directed memory reduces compositional progress from 47.5 to 29.6 | Bundled memory, paused games and assigned goals | Keep player-owned continuity. The comparison cannot select a new retrieval mechanism. |
| [Yimao](https://arxiv.org/html/2612.19732v1), 12 Dec 2026 | Goal management and Table 5. Removing the goal layer costs 30.9 percentage points on strict AppWorld scenario completion | A tree with oversight and verification. No isolated link effect | Strongest case for structure. Test whether an unresolved branch actually needs an explicit relationship. |
| [DC-Bench](https://arxiv.org/html/2612.01503v1), 1 Dec 2026 | §5.5, Table 4. Adding an event log shifts recovery from 51.0 to 67.7 and action accuracy from 35.0 to 36.0 | Paired serialized histories and distinct readouts | Vary a single decision-relevant fact. Score availability separately from action. |
| [When to Intervene?](https://arxiv.org/html/2610.36471v1), 27 Oct 2026 | Event coding and RQ1, lag between recognition and recovery | Different task populations and step costs | Check the next result after acknowledgement. No universal timeout. |
| [cua-speedrun](https://arxiv.org/html/2609.40284v1), 30 Sep 2026 | Figures 3–4 and Appendix K.3, reasoning time versus steps | Trade-off changes with configuration and task mix | Compare total wall time through the outcome and retain failures. |
| [One Step, Four Clocks](https://arxiv.org/html/2611.31522v1), 23 Nov 2026 | §§3.1–3.2, asynchronous events, observation, commitment and delivery | Controlled dynamic tasks | Keep dispatch, receipt and visible effect distinct. |
| [Trafton et al.](https://gregtrafton.com/papers/trafton.hfes05_0.pdf), Sep 2005 | Results and Figure 4, salient cues helped resumption | Actors resuming their own tasks | Expose the relevant work immediately and check the observer independently. |
| [Proxy Tasks](https://www.eecs.harvard.edu/~kgajos/papers/2020/bucinca20proxy.pdf), Mar 2020 | pp. 9–10, preference versus performance | Decision support in another domain | Include plausible incorrect claims and score error detection. |
| [CatchLive](https://kixlab.github.io/website-files/2022/chi2022-CatchLive-paper.pdf), Apr 2022 | pp. 13–15, no significant comprehension or recall advantage | Separately recruited livestream groups | Finding a highlight does not demonstrate understanding. |
| [AgentLens](https://arxiv.org/html/2402.08995), 14 Feb 2024 | §VII and Figures 9–10, task time and accuracy | Trained analysis with several bundled views | Test navigation separately from correctness. |
| [Mobile AgentLens](https://arxiv.org/html/2604.20279v3), 7 Sep 2026 | Figure 4 and participant accounts of obstruction | Mobile preferences and screen constraints | Verify legibility with both pictures in the actual viewport. |
| [HANSEL](https://arxiv.org/html/2606.18671v2), 9 Nov 2026 | §§7.1–7.2 and discussion. Faster verification, no significant accuracy difference | Fourteen people inspecting web evidence | Show checkable sources directly and preserve contradictions. Measure both speed and correctness. |

## Decision after offline work

Spend the [approved effort](https://github.com/CVX-Hull/enactive/milestone/13)
once across shared cases. Stop weak directions early. If either the player
proposal offers no credible advantage or the observer cannot verify the
evidence, revisit feasibility before seeking a campaign. Do not reopen the
[later-date no-go](acceptance/2026-12-27-later-date-reuse-feasibility-1619.md).

Only a separately authorized integrated attempt could answer the open question.
Freeze eligibility and the order of commitments, trace, item and clause for ties
before dispatch. Lock the first eligible project before Resume and follow it
across mixed work, rewrites and changes of ID. Require observed use of that
investment to finish the project and a distinct material gain from finishing
it. Exclude pre-existing benefits and incidental gains. Require survival,
reliable control, verified exits, custody and settlement, plus the
unaided reading on that same evidence. No opportunity is inconclusive. A missed
opportunity cannot pass. Never substitute a later success or buy a retry.
