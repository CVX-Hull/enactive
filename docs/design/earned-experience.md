---
owner: lead
status: proposed
review_trigger: A decision on transferring earned knowledge, a player aid, build freedom or owner direction
scope: 'What a fresh player can learn, choose and reconsider without taking orders from another campaign'
---

# Can a new survivor benefit from an earlier life?

## At a glance

**Try one earned procedure in isolation.** A new player should be able to
use a control learned previously, recognize when it no longer applies and
leave another survivor's unfinished business alone. Our [offline comparison](../acceptance/2026-12-28-learning-across-campaigns-1677.md)
found a useful key and a misleading load instruction in the same history.
[External studies](../research-earned-experience.md) give mixed results.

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
   target evidence. Compare an empty earlier history with one frozen
   history, empty working state on both, no updates in either arm.
   Include matching controls, a changed or unbound key, unrelated work
   and an urgent interruption. Include a later correction and a withdrawn
   premise. Balance order with separate readers. Score the first decision
   before showing outcomes. Preserve refusals, failed reads and timeouts.
   The already exposed examples here are development cases only.
3. **Require a useful difference.** An accurate lookup is the first step.
   Look for a correct next action or warranted verification, appropriate
   abstention on mismatch, no abandoned current obligation, and less
   rediscovery after charging briefing, tool and waiting cost. Withhold
   promotion for any stale action, loss of current context or improvement
   confined to prose. A picture exercise cannot establish the effect of
   an unplayed action. Without an eligible independent comparison, stop.
4. **Separate any later demonstration.** Only after new approval could
   fresh play establish use and a distinct visible consequence. Compare
   comparable opportunities, include adverse starts, and retain Watch's
   own discovery and Pause checks. A missing opportunity is inconclusive.
   Reuse of one lesson would still leave cumulative learning over many
   lives unproven.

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
