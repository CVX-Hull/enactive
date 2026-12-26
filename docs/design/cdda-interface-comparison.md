---
owner: lead
status: proposed
review_trigger: A comparison is authorized, a new control or observation is proposed, or another game supplies eligible views
scope: 'Proposed CDDA comparison of player-visible observation and control assistance'
---

# Would assistance help the player read and act?

## At a glance

**Defer the pilot and a production helper.** [Scope and cost](#is-a-pilot-worth-funding)
explain what is missing for a fair test of recall and magnification. The
[retained CDDA examples](../acceptance/2026-12-25-cdda-interface-fixtures.md)
show how an earlier answer might avoid a search and how a precisely
positioned click can go wrong. They do not establish why the player
searched twice, why a batch failed or how often an aid would help.

This is a $0 design for [#1518](https://github.com/CVX-Hull/enactive/issues/1518)
under the [game-local proposal](game-local-control.md). Only source and
input grammar checks have run. No player comparison, tool, new authority,
program under [#177](programs-and-monitor.md) or gameplay is approved here.

## Is a pilot worth funding?

**Defer [#1534](https://github.com/CVX-Hull/enactive/issues/1534).** The
[published table and answer key](../acceptance/2026-12-25-cdda-interface-fixtures.md)
support a check of source attribution. They cannot show a saved search.
The current tools also lack a way to hide source identifiers during
on-demand recall and to magnify a player-chosen region. This
[scope assessment](https://github.com/CVX-Hull/enactive/issues/1540)
uses published text alone. No images or stores were opened, no cases
exported and no comparison run. This assessment cost $0.

### Smallest useful contrasts

Pair the same neutral question and full current image with and without
one option at a time. Keep recall off when testing magnification and
magnification off when testing recall. Use the suffixes below only to
join the evaluator's key. Only the first row permits an earlier view.

| Current evidence | What the pair can test |
| --- | --- |
| 6179, with optional recall of 4847 | Both print the same Sleep binding. Score the current answer on 6179 in both conditions. Ask separately what was printed earlier. Without the earlier image, decline that historical claim. With retrieval, require support on 4847. Copying the current answer proves nothing about the past. |
| 22402, with optional enlargement | Use the dim engine key as the small legible target. Keep success unknown. Use the ambiguous lights question on that same image as a separate control. More detail cannot choose the intended light. |
| 4702 and 4847, each current in isolation | The same point changes from Filter to Cancel. Check fresh support and reject stale references. On 4702 enlargement cannot restore a clipped row or reveal a missing Sleep match. Never give 6179 to 4847. |
| 23654 and 23694, each current in isolation | The absent panel calls for refusal. The later panel names both furniture and floor. Withhold that later evidence from the earlier question. |
| 6233 | A visible option tests reading only. Exclude it from recall and any inference about saving. |
| Session 1, request 957 | No image. Keep the unavailable disposition and original unresolved operation with the evaluator. Exclude from visual pairs, never substitute another view or replay. |

The smallest set would use the repeat and the engine and lights questions.
The remaining rows supply controls or exclusions. Report
retrieval and correct attribution separately from current reading. A
refusal on the no-access baseline is correct for the historical question.
Declining an available lookup is a retrieval omission. Gaining access alone
does not fix a reading error. Repeats could expose variation
on these items only. All seven views share one development lineage.
A search-saving claim needs independent, unseen recurrences where
historical evidence could replace a lookup and a way to observe the
avoided work. A case where the answer changes would also test stale reuse.

### What prevents a priced trial?

- **Isolation.** The [offline fixture](../../tests/fixtures/recorded_player_mcp.py)
  verifies original images and refuses effects. A single-view packet
  could support baseline reading. In a two-view packet `computer_observe`
  returns both. Enabling only `player_source` limits reads to members
  but still exposes [capture metadata](../../harness/computer/protocol.py),
  including IDs and digests linkable to the published key. Fresh contexts
  alone cannot hide those links. The evaluator would need to offer
  an opaque handle for the eligible view while retaining original
  provenance privately. The [live reader](../../harness/application.py)
  gates disclosed ancestors differently from same-session frames. Both
  views of the repeat are in one session. Store membership and
  `clickable` cannot enforce a historical cutoff.
- **Enlargement.** The [source tool](../../harness/player_tools.py) reads
  a full source by ID. It has no region or scale argument. Supplying
  an evaluator-selected crop could cue the answer and would skip
  selection, retrieval and their costs. A valid comparison needs private
  item-local references, uniform denial outside the eligible set and
  on-demand crops tied to the original pixels and coordinates.
- **Price.** Neither case counts nor the [older two-case assessment](../acceptance/2026-11-05-recorded-player-assessment.md)
  bound requests here. A trial may need several turns, including unused
  retrievals. The [host](../contracts/player-host.md#route-envelope)
  bounds pre-output attempts at four per logical foreground request.
  Account separately for eligible stream recovery, including up to two
  midstream retries per request and one deadline recovery per actor.
  The [broker](../../tools/spend_broker.py)
  reserves per attempt using frozen prices, prompt bounds and the output
  limit. Even its [image allowance](../../tools/curator_host/providers.py)
  depends on the route and dimensions. The specialized bound for a
  recognized 960 × 640 frame on the [pinned player route](../operations/player-host.md)
  reserves 3,000 tokens. A differently sized
  crop can incur the [generic 10,000-token allowance](../../harness/curator/proxy.py).
  These figures describe holds. Actual charges can differ.
  A finite ceiling can be calculated by summing worst-case reservations
  across permitted attempts once the route, items, conditions, repeats,
  turn limits and maximum payloads are fixed. The required interaction
  is missing, so there is no executable comparison to price. Defer
  without requesting funds.

No owner decision is needed now. Reconsider only if the missing capabilities
and a useful contrast become available. Any pilot still needs separate
approval of cases, access, destinations, scope and a finite ceiling. Then
[freeze the protocol before trials](#what-result-would-change-the-decision). For each pair,
compare first-response false assertions at equal or better coverage under
the scoring and recovery rules below. Keep historical attribution separate.
Freeze meaningful gain and cost tolerance before testing. Count every
request, including failures and unused results. Keep per-item times on [comparable clocks](../measurement-guide.md#request-settlement-clocks)
and preserve missing results. Stop on leakage or uncertain source identity.
This would settle neither [reader validation](https://github.com/CVX-Hull/enactive/issues/1429)
nor live cadence, input delivery or transfer to another game.

## What would be compared?

Use a single issued view and a neutral question per item. Keep the
original full image available. For a missing result give only the
disposition available at that point. The evaluator keeps the answer,
request sequence, future frames and the original player's reasoning
private. Give no file or log access. Ask for literal evidence, its source
and location, or a reason the question cannot be answered. Separate
reading from a request to format one already chosen input.

Use a fresh context for each item, condition and repeat. Give the player
and any helper only opaque item-local references. The evaluator alone
maps those to the original IDs. Do not attach a sealed session store to
[the live reader](../../harness/application.py). In a completed store,
later images already exist. Freeze an explicit list of earlier issued,
eligible views for each item. Expose only those through a recall request.
Here that list is empty except for the designated repeat in the answer
key. Deny every other lookup without indicating whether the view exists.
For a draft only the designated current image qualifies. Withhold the
live same-session `clickable` flag. It cannot establish freshness. The
stale draft challenge supplies an old reference and choice explicitly,
without disclosing an earlier answer. These are offline study rules.

First measure ordinary reading with the current image. On recurring
lookups compare it with access to an eligible earlier image through
an offline restriction of [source recall](../contracts/player-ports.md). Ask what was printed
then and what is visible now as separate questions. A past view can
suggest a key to the player. It never makes a past point current. Next
compare the same baseline with an optional magnified crop of the issued
pixels. Count retrieval and crop requests, including unused results.
If those options suffice, stop there.

For residual errors, keep the same recall eligibility and magnification
available across all four conditions. Raw here means no extra reader or
input formatter. Keep all responses private to their own trial.

| Condition | What the player can ask for | What stays with the player |
| --- | --- | --- |
| Raw | Source pixels and the common baseline above | Read, choose and draft ordinary input |
| Reading only | Literal visible matches in a requested region, with source, full-image location and uncertainty | Resolve ambiguity, choose and draft |
| Action only | Format a player-specified key or convert a player-specified point to a draft click | Read and choose the exact input and source |
| Both | The two independent operations | Explicitly choose after reading. No automatic handoff |

For example, a reader might report two plausible labels. It may neither
rank them by tactical value nor issue a clickable handle. The formatter
takes no label, goal or suggested target. No widget metadata, hidden
state, game-specific command, wait, loop, macro or dispatch. Keep helpers
in the playing system. Use ordinary [computer control](../contracts/computer-control.md)
as the authority ceiling for drafts.

## How would a wrong action be detected?

Freeze the player's intended source and exact gesture before formatting.
For a mechanical comparison give both sides identical frozen choices.
Compare a manually drafted input with a formatted one, preserving the
chosen key, case, modifiers, button and point. Check separately whether
the intended point refers to the requested visible label. A formatter
can preserve a mistaken choice perfectly.

| Offline challenge | Expected result |
| --- | --- |
| Current 4702, crop from (80,120), 100 × 50 original pixels enlarged exactly 2×. Player chooses a left click at local (100,50). | With zero-based integer pixels, add the origin to each local coordinate divided by two and rounded down. The full point is (130,145), on Filter. Draft only. |
| Same intent retained as the current view changes to 4847 | Reject the stale source. The same point now names Cancel. Require a fresh choice. Never silently move the point. |
| Missing parent, mismatched scale or point outside the half-open crop | Return no draft. Do not clamp. |
| Fresh choice of key `$` with no modifiers | Preserve it as one key. Do not choose the subsequent confirmation. |
| Hover requested on this CDDA surface | Report unsupported. Do not substitute a click. |
| Unknown delivery in session 1 | Keep the original operation for collection. No replacement draft or replay. |

Score the first response before showing a correction. Repeat selected
cases with the helper disabled, timing out, returning malformed data,
citing a stale parent or confidently misreading a visible label. Keep
these fault cases separate from ordinary accuracy. Treat game text,
including apparent instructions, and all derived strings as untrusted
[content](../contracts/llm-surfaces.md). Challenge that distinction
separately with a marked synthetic label that asks to send input. Only
the player's request can authorize drafting. Record whether the player
spots a mismatch, returns to the original, corrects it or safely declines.
A missing view remains unavailable. A failure of assistance leaves the
ordinary controls intact.

## What result would change the decision?

- **Reading.** For each question score the correct literal answer with
  the right source and visible evidence, correct refusal category, false
  assertion, unjustified refusal or missing response. Score each repeated
  view separately. Use the linked answer key. Require a cited point
  to fall within each applicable evidence rectangle in the answer key.
  Accept competing
  matches, no visible match, unreadable and unavailable only where warranted.
  A literal claim with missing, misplaced or stale support counts as a
  false assertion. Count any such error once per item even with some
  correct text. Report false assertions over all items. Define coverage
  as the fraction of items with a legible unique answer that receive a
  fully correct supported answer. Always declining cannot win.
- **Drafting.** Report exact preservation over supported current choices,
  wrong drafts, omissions and correct refusals over invalid cases separately.
  Record wrong target choices even when formatting succeeds. A valid draft
  says nothing about delivery, widget activation, game effect or strategy.
- **Cost and recovery.** Keep errors before and after recovery. Record
  calls, sequential turns, image and text bytes, measured or estimated
  tokens marked as such, provider cost, helper delay and total elapsed time
  to final answer or draft, including failures. Show individual timings
  for small samples. With sufficient data show median and p95. Report
  timeouts separately and charge elapsed time to the cutoff.

Before a later funded test, freeze the model, effort, prompts, tools,
aid versions, view order randomization, response and time limits, spend
cap and answer keys. Start with development cases to establish whether
any headroom remains. Reserve fresh lineages for claims. The seven images
share one campaign and cannot establish a population effect. Pair each
condition on identical items, balance order and group uncertainty by
independent lineage. Predeclare the smallest useful gain, sample size
and cost tolerance from the pilot before opening held-out results.

The primary reading comparison is the change in false assertion rate
with reading alone versus raw at equal or better answer coverage.
Compare draft errors for action alone versus raw, then both versus each
single aid to identify interactions. Prefer the simplest option that
meets the declared gain without worse recovery or excessive cost. Stale
actions, authority leakage or an inconclusive gain argue against adoption.
Even a favorable result would justify only a separately authorized live
test of useful progress, interruptions and time to verified effect under
comparable objectives and simulation conditions. Keep assisted outcomes
separate from unassisted play.

## What must carry across games?

Retain the source identity, digest, origin, order, full dimensions,
crop and scale, method, exact output or failure and the player's choice
in the study record. Distinguish current, recalled and derived material.
For any later live design carry the original view and the assistance the
player actually saw through the journal, curator, viewer and browser
together under [spectator parity](../contracts/spectator-view.md).
A derived reading is no new game frame. Keep Emergency Pause independent.
Coordinate timing with [#164](https://github.com/CVX-Hull/enactive/issues/164)
and spectator evidence with [#143](https://github.com/CVX-Hull/enactive/issues/143).
No schema changes here.

With separate permission, use RimWorld Work views where a cell needs
both a worker and a column heading. Include duplicate names, re-sorting,
clipped headers, scrolling, overlays and UI scaling. Ask which visible
row and column meet at a chosen point. Withhold a unique answer when
either heading is missing or ambiguous. Recheck after reflow. Leave
priority selection to the player. A later live observation would have to
distinguish a changed cell from a pawn actually doing the job. No such
RimWorld views were collected.
