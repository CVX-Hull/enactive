---
owner: lead
status: active
date: 2026-12-28
review_trigger: A decision on transferring earned knowledge, a player aid, build freedom or owner direction
scope: 'Proposed continuous learning through game memory, independent player choice and the evidence needed for transfer'
---

# Can a new survivor benefit from an earlier life?

## At a glance

**Start with game-specific memory.** The [owner's direction](../decisions/owner-decisions.md#experience-as-game-expertise)
is to find out how far that alone can take the player. This is a living
design proposal. No independent-world transfer is enabled by this work.

The [first replay](../acceptance/2026-12-28-learning-across-campaigns-1677.md)
exposed both a useful key and the wrong save target. The [water cases](../acceptance/2026-12-28-learning-from-predecessors-1685.md)
show why a lesson can be delivered yet leave the next decision open.
[External comparisons](../research-earned-experience.md) favor testing
verification and correction alongside reuse.

**Where to resume.** The Milestone `#20` [eligibility audit](../acceptance/2026-12-31-unexposed-memory-moments-audit-1750.md) (`#1750`) stopped at `$0` after finding `5 < 6` unique unexposed mechanics (`3/6` zero-caveat) across sealed runs, while `m16 v81` retained `65/158` stylistic bleed. Resume paired offline replay only once clean play supplies at least six qualifying independent moments **and** an unedited earlier publication passes the whole-publication eligibility review below (rejecting candidates with disqualifying setup or bleed material), unless the owner amends the protocol — never relaxing source verification or fabricating exposed cases. The [comparison below](#how-to-compare-experience-fairly)
describes what a new decision would have to fund.

This proposal for [#445](https://github.com/CVX-Hull/enactive/issues/445)
and [#191](https://github.com/CVX-Hull/enactive/issues/191) changes no
authority. Keep [per-study knowledge](../decisions/owner-decisions.md#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12),
[ordinary creation](../workflows/campaign-admission.md#binding-the-ordinary-starting-build),
[expiring setup](../decisions/owner-decisions.md#expiring-campaign-setting)
and [no lead gameplay hints](../decisions/owner-decisions.md#no-lead-gameplay-hints)
in force. No new gameplay, model call, direction channel or knowledge
import is authorized here.

## What could travel?

| Earlier evidence | Proposed use in a later session | Reason to withhold or recheck |
| --- | --- | --- |
| Same survivor, verified clean Resume | Carry working state, goal dispositions and eligible published history as today. Recheck the live situation. | New observations, changed prerequisites or incompatible branch. A completed job stays completed absent new evidence. |
| Different survivor in the same world | Consider only verified shared world history with valid ancestry and time. Start with an empty plan. | A name or world label alone establishes neither continuity nor possession. Keep personal obligations, relationships and inventory local. |
| Different world, compatible game | Consider a demonstrated procedure with its source, environment, prerequisites, attempted inputs and observed result. | Unknown compatibility, altered bindings, setup-specific side effects or any embedded local identity. A local key assignment is a past event. |
| Earlier failure or strategy | Retain the expectation, observed failure and uncertainty as a hypothesis to test. | Do not infer that the opposite choice works. Separate a warning that was seen from an available remedy. |
| Different title or unverified rules | Reuse the way of checking a prediction. Withhold the game's facts and commands. | A capability that has not transferred remains unqualified. |

An earlier lesson can be true, irrelevant and expensive at once. Separate
what was learned in ordinary play from authored assistance, a mission
constraint and a player's own revisable preference. None of those sources
can turn a screenshot into an instruction from the owner.

## How could learning continue after a character dies?

The shared player still decides what to try and what would count as
success. The [curator](../contracts/curator.md) already maintains cited
knowledge. The proposed extension separates a particular event from a
revisable claim about a game. It would operate between sessions, without
adding model work to every input.

**When can a lesson return?** Boxes below are proposed uses of evidence.
Arrows show changes in eligibility, independent of process layout.
Publication could inform a decision. Only the player can choose the action.

```mermaid
flowchart TD
  accTitle: When an observation could become reusable experience
  accDescr: A local event stays in its original history. A supported lesson can be offered in a compatible situation. A new observation can narrow or withdraw it without changing what an earlier player saw.
  Local["Local attempt and visible result"] -->|Evidence| Claim["Proposed lesson with prerequisites"]
  Claim -->|Supported and compatible| Offer["Eligible for a later player"]
  Claim -->|Unclear scope| Hold["Keep local or suspend reuse"]
  Offer -->|Player chooses| Check["Check current conditions and result"]
  Check -->|Further support| Claim
  Check -->|Contradiction or mismatch| Hold
  Hold -->|New evidence| Claim
```

| What to learn | What would support reuse | What should remain local |
| --- | --- | --- |
| Procedures and mechanics | An observable prerequisite, an attempted input, its effect and how to check it again | A particular key assignment, current location, possession or unfinished job |
| Strategies and builds | The objective, options available, tradeoff, actual use and cost | A single death as proof of a better tactic or a single successful profession as the best one |
| Failure and recovery | The expectation, contradictory result, changed conditions and independently checked recovery | A speculative cause or the assumption that reversing a failed action works |
| The player's own tendencies | Comparable opportunities, including successes, for the same player configuration | A permanent trait inferred from selected failures or another model's behavior |
| Uncertainty and exceptions | Evidence for when to abstain, recheck, narrow or withdraw a claim | An owner preference disguised as learned game knowledge |

For example, a recipe can establish prerequisites. An output selector
can establish an offer. A later inventory can establish retention.
A lesson about the gap between these observations needs its own source
and conditions. Repeating a summary, citing its own earlier copy or
reading the same event on Resume adds no independent support.

**Who revises the lesson?** The player can report a failed prediction or
a surprising success. A later curator could propose a narrower claim,
linking each assertion to the underlying attempts. Preserve both the
earlier evidence and the disputed conditions. A mismatch in one world
can defeat a universal claim without invalidating what happened in the
first world. Suspend the affected claim and its dependents from future
advice until the conflict is resolved. A historical read must still
explain why an earlier player acted. Recheck an unaffected lesson too.

Keep this separate from [the earlier executable procedure work](procedure-learning.md).
[Learning009](../acceptance/2026-10-23-discovery-learning-ninth-attempt.md)
showed narrow movement reuse under a retired interface, with inadequate
cadence. It established neither new-world learning nor a reason to
restore those permissions.

## What belongs in a game-specific player module?

Consider a player looking for diagonal movement. The existing
[game-local binding](game-local-control.md) delivers the screen and ordinary
input. The shared player can search published experience. A removable
CDDA aid could associate a visible direction row with the keys actually
printed on that row, or return uncertainty. The player checks the present
context and chooses what to do. A recorded keypress only establishes an
attempt. A later observation can show displacement.

| Responsibility | Keep shared | May differ by game |
| --- | --- | --- |
| Authority | One input writer, custody, limits, receipts, independent Pause | Game-local launch, capture, mechanical gestures and availability |
| Interpretation | Player chooses questions, priorities and actions. It can ignore an aid. | Visible labels, units, ambiguous layouts, meanings of displayed attributes |
| Experience | Curator publication, scope, query, correction and provenance | Earned procedures, compatibility evidence and exceptions |
| Evaluation | Trace the decision through the next visible effect, including uncertainty | What establishes a change for a survivor, roster or settlement |

Start with data through the existing query and read paths. A requested
visual aid earns a separate comparison only if earlier experience cannot
answer the question and a fresh picture can. A clipped or ambiguous row
must remain unresolved.

Keep the exchange above the controller. The player names a picture it
can see and asks a question. The reader returns the observed relation
with its source or says what remains unresolved. Swap the CDDA direction
and printed keys for a colony game's worker, column heading and cell
after sorting. A row number alone cannot prove identity. The player
chooses any input in both cases. This tests the design on paper, with
no second game selected. A new tool would require coordinated changes
to the [model-facing trust boundary](../contracts/llm-surfaces.md),
host, receipts, viewer and Watch. Treat displayed text as evidence
even when it resembles an order.

**Alternatives.** A shared policy could offer the same advice every turn
but would consume context even on irrelevant screens. A controller macro
would own interpretation and conceal intermediate decisions, contrary to
[ADR 006](../decisions/006-computer-control-boundary.md). A plugin service
would add discovery, trust and lifecycle costs without a demonstrated
need. Keep the shared system useful with all optional aids absent.
No extra model, blocking lookup on every action or second writer.

## How to compare experience fairly

1. **Establish eligibility before measuring utility.** Freeze one earlier
   publication and its citations before the target decision. Review the
   entire projected surface, including IDs, article text, old bodies,
   redirects, dependencies, coverage and automatic previews. Exclude
   setup, local entities, unresolved contradictions and unsupported
   configuration assumptions. Reject the whole candidate if any remain.
   No editing an existing package or cherry-picking an old version because
   it gives the desired answer. An independently scoped publication would
   need its own provenance and validation.
2. **Compare matched evidence.** On a new offline set, fix the visible
   prefix, question opportunity, allowed actions, model, limits and
   target evidence. Use the same initial working state with no live
   updates in any arm. Compare correction at separate frozen checkpoints.
   Balance order with independent readers. Score the first decision
   before showing outcomes. Preserve refusals, failed reads and timeouts.
   The already exposed examples here are development cases only.
3. **Require a useful difference.** Compare the first consequential
   choice and the cost of reaching it. A picture exercise cannot establish
   the effect of an unplayed action. Without an eligible independent
   comparison, stop. A fresh demonstration needs separate approval.

### What would count as a better decision?

For a possible demonstration, ask **can a new survivor keep a useful
result because of something another survivor learned?** This remains
a question under [#445](https://github.com/CVX-Hull/enactive/issues/445).
The examples below are scoring examples, never instructions for play.

- **Decide eligibility in advance.** The source must predate the target
  and be derived without the later answer. Select opportunities by visible
  prerequisites before the treatment can change what the player seeks.
  Include all assigned cases, even if the player never searches. Count
  branches where the opportunity disappears and explain why.
- **Use three comparisons if the evidence permits.** Keep current history
  identical. Compare no inherited lesson, a plain account of the same
  earlier evidence and a scoped lesson derived from it. First compare
  against no inheritance. If a plain account works as well, prefer it.
  Give each arm the same presentation opportunity and limits. Count real
  context, deliberation, calls, elapsed time and distraction separately.
- **Choose a discriminating outcome.** Agree before evaluation which
  next actions protect the goal and which are unsafe, costly or equally
  reasonable. A deliberate low-cost test may be valid. If alternatives
  are indistinguishable, the case cannot show improvement. Use a blind
  assessment of the first commitment and a separate assessment of the
  visible consequence. Report paired wins, losses, ties and unresolved
  cases. A better explanation alone earns no win.
- **Check both directions.** Include matching conditions, a change
  that invalidates the old method, an unaffected lesson and an irrelevant
  case. After correction, check the original failure and a subsequent
  opportunity. Reject a candidate that trades progress for stale actions,
  lost obligations or indiscriminate checking.

The [withholding study](../acceptance/2026-11-14-withholding-study.md)
did not confirm its primary result. Counting only consulted records can
select different opportunities in each arm. The [trunk replay](../acceptance/2026-11-20-malvern-trunk-paired-replay-829.md)
changed proposals without showing which action was better. In the
[note comparison](../acceptance/2026-12-27-when-a-note-changes-the-next-choice-1668.md)
a plausible rescoring erased an apparent advantage. These are reasons
to require genuinely different consequences.

### What could someone watching verify?

For any separately approved demonstration, preserve the originating
attempt and result, the eligible publication and exactly what reached
the new player before commitment. Look for a player-initiated check or
choice grounded in that lesson and a later picture showing an advantage,
such as usable output retained. An unaided observer should be able to
identify the earlier discovery and later benefit from Watch and tell
which claims remain uncertain. Retain the two-interaction discovery
comparison and independent Pause. Current evidence links cannot be
assumed to resolve across unrelated histories.

If only the later success is visible, report success with attribution
unresolved. If the comparison also succeeds at similar cost, there is
no demonstrated advantage. One transfer still falls short of continuous
learning. A later cycle must show correction or refinement and useful
reuse without losing still-valid knowledge.

### Why a frozen snapshot comes first

A shared writable store accumulates corrections but can spread errors and
contaminate the comparison. A frozen source costs storage and can go stale,
but permits reconstruction. Keep each origin's repository, publication,
record identity and citations together. Inspect later corrections before
selecting a source. If a premise is retired, withhold its dependents until
reviewed and regenerate any future snapshot. A later correction must not
rewrite what a previous player actually saw.

The [current package](../../tools/campaign_package.py) requires an empty
fresh board and consistent public and private content. The
[briefing](../../tools/player_host/knowledge.mjs) can surface experience
without a request. This comparison measures all that exposure. A strictly
on-demand variant must exclude imported material from automatic previews
and ranking as well. The [driver](../../tools/campaign_player.py) requires
successive live updates to share the held repository identity once set.
An independent prior store cannot transparently accept another store's
updates. Never reuse an identity to defeat this check.

If a separate origin proves worthwhile, address source resolution,
correction and expiry across publication, package, host tools, current
plan references, telemetry, evaluation and both spectator paths together.
Use [one current contract](../standards/migration.md), preserving
historical evidence read-only. An additional ranking engine does not
solve incorrect applicability.

**When to reconsider memory alone.** If the needed observation was
never published, examine what the player or curator captured. If it
was published but absent from the relevant view, inspect selection and
competition. If visible evidence is repeatedly misread, compare the
requested reader above. If the player understood a lesson but an input
failed, investigate the binding. If the player understood and acted yet
the outcome disappointed, revisit the prediction. None of these findings
alone warrants a second executor or an autonomous tactical policy.

## What should the owner be able to choose?

**First compare two real professions within the same starting conditions.**
Keep the current four eights and automatic benefits. Inspect two compatible
details if offered. Let the player choose either, including the default,
and identify a useful capability and the opportunity cost. Check the
summary, count setup effort, then look for a consequential use. Two
names in a list or a different biography would not demonstrate optimization.
If no second eligible option is available, record that limitation.

For a later comparison, fix the scenario and creation opportunity, vary
only whether comparison is requested and separate that effect from having
prior experience. Keep Benchmark fixed. A broader Authentic build needs
a separately agreed budget, stat and trait bounds, treatment of drawbacks
and automatic benefits, and a visible way to verify compliance. If the
game does not show enough to check the budget, keep the narrower choice.
A declared challenge belongs in a separate comparison.

| Direction | Proposed behavior and evidence |
| --- | --- |
| Starting setting | Follow the existing expiring setup. An interrupted creation resumes from the observed stage. First playable control consumes the instruction. |
| Strategic objective | Agree the desired outcome before creation. Leave means and sequencing to the player. A material change ends comparability with the original objective. |
| Optional preference | If approved later, offer one broad interest at an eligible planning review after the first verified Resume. The player may decline, adapt or ignore it. No interruption during danger. |
| Engagement policy | Distinguish a revisable posture toward risk from an owner's binding restriction. Specify who can initiate contact, what counts as evidence of hostility, uncertainty, exceptions for self-defence and protection, duration and how a breach is recorded. |
| Hard constraint | Fix terms, precedence, exceptions, impossibility and failure before play. Keep terms through successor admissions. A conflicting new objective requires new agreement and a fresh comparison. |
| Emergency stop | Use independent Pause. A preference, acknowledgement or request to finish cannot substitute for revoking input. |

For example, an interest in mobility can lapse. A rule against initiating
hostilities could persist even if mobility becomes expensive. A voluntary
preference can yield to danger. A binding challenge can only use its
agreed exceptions. An unintended breach remains visible even if the
character survives. A semantic rule is assessed from play and may be
violated. Mechanical limits belong to the host.

The [earlier direction design](campaign-start-choices.md) explains the
gap in today's delivery. If reconsidered, keep an attributable record of
who requested what, eligibility, presentation, uncertainty, disposition
and expiry outside player-authored prose. One presentation consumes the
offer. No repeat on ambiguous delivery, handoff or a later admission.
Carry any independently adopted goal through normal plan revision. Check
that a still-binding objective and restrictions survived. Show the
distinction to Watch. Do not change the frozen mission behind the player
or allow tactical rescue, audience input or narrative rewards.

## When would changing course count as progress?

A player's purpose can remain valid while a method fails. Compare the
predicted benefit of the next action with the latest observed effect,
remaining capacity, viable alternatives and cost of another check.
The player can keep going if a change would be worse.

For CDDA, an observed speed comparison belongs with movement mode,
terrain, sight and time. A shrinking gap while trying to gain distance,
or repeated contact at minimum distance while reserves fall, challenges
the current method. Neither prescribes fighting, stopping or a fixed
stamina threshold. Avoidance before exposure, handling contact and
recovery after apparent separation are different decisions.

For a future assessment use real sequences with the outcome hidden.
Include closing distance, repeated adjacency, a temporary disappearance,
useful continued flight and recovery. At each decision ask what is known,
what can change and what would show improvement. Judge a warning,
a plan update, a changed input, an effect and survival separately. A
candidate that merely requests more checks, spends the last safe interval
checking, or invents a route fails. If the baseline already responds,
or the available evidence cannot distinguish a safer choice, end the
comparison without a tactical recommendation.
