---
owner: lead
status: historical
kind: measurement
date: '2026-12-26'
scope: 'Issued briefing and retrieval replay on exposed Wilderness #1558 and transfer #1548 for #1563'
---

# What reached the player before each decision

## At a glance

**Decision for [#1563](https://github.com/CVX-Hull/enactive/issues/1563) — retain the deployed selection.**
Moving an expired setup summary down the list promoted ten Wilderness facts, all
already offered as read IDs. Only three clearly addressed the active task under
the narrow rubric below. The same change displaced a useful warning on transfer.
Reordering observations of one jug helped find the latest sighting earlier but
did not add evidence. Neither intervention can fix an unpublished observation.

## Reproduction and coverage

Used the sealed S01 and S02 actor-1 bundles for
`cdda-reload-1558-r1-5a3956be` and `cdda-reload-1548-r1-0983be7a`.
The ranking modules match both deployed commits. Offline analysis used Python and Node on the tree merged as `43378d5f`.
The one-off analysis scripts were local. The method and grades below are
the durable record. There was no generation or native execution and $0 in
campaign charges. No writes to source evidence. Counts are appearances unless
marked distinct. These are two exposed lineages, each with repeated decisions.

| Lineage | Opening + cut briefings by session | At 24 standalone facts | Queries by session | Nonempty | At ten | Returned hits |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| #1558 | 12 + 14 | 22/26 | 4 + 49 | 51 | 39 | 433 |
| #1548 | 8 + 20 | 23/28 | 1 + 14 | 14 | 13 | 135 |

- Join delivered briefing events in `actors/actor-1/host.jsonl` by receiving
  request to the opening or applied cut and its context manifest. Check the
  opening digest in `frozen.json` and each adopted file's digest, commit,
  repository and version in `knowledge-updates.jsonl`. Require byte agreement
  where a runner export and actor copy share a version.
- Use the reconstruction loop in [eviction prefix replay](../../tools/eviction_prefix_replay.py)
  with the actor's frozen `source-availability.json` sets for opening pins.
  The first attempt to rederive those sets from relocated files missed #1548
  S02's opening. Replay issued sources, recent intents and read IDs in order,
  the opening Board or committed cut revision, boundary, delta reservation
  and recorded continuity through [the host renderer](../../tools/player_host/knowledge.mjs).
  All 54 printed structures and user message lengths and SHA-256 digests matched
  after using the frozen sets. The maximum #1558 briefing was 17,026 JS string
  units before removing private Board content, 14,895 in redacted telemetry.
- Join each query by actor and tool call to its arguments and result. Use the
  result's own version in `curator-runner/delivered` or the frozen opening,
  independently of the last briefing. Replay [Knowledge.query](../../harness/player/knowledge.py).
  All 68 ordered lists of (ID, via) matched including empties. No unmatched
  request, missing version or substituted latest snapshot in either sample.
- At request start for briefings and result time for queries, check direct
  fact rows in world, compact and index sections and direct fact hits. Join
  each citation to retained `session.sqlite3` sources created by that time,
  hash the corresponding PNG and check the inherited index digest for ancestor
  IDs. Every such fact had citations. For #1558, 721 row and 369 hit
  appearances yielded 1,253 + 766 references (260 distinct, 541 + 533
  inherited). For #1548, 899 and 104 yielded 1,780 + 240 (310 distinct,
  733 + 158 inherited). Zero missing, late or mismatched in either. This
  measures retained source support, not independent verification of every
  assertion, a successful tool read or availability of uncited material.
  Article bodies and pointer-only entries are outside this count.

## One change per replay

Keep the original request inputs fixed, including Board, recent history and
the 24,000-character budget less the actual cut reservation. Keep the 64
article and 24 standalone caps, world and tactical allocation and fitting
logic. Recompute the layout from scratch for each variant. The maximum
briefing plus reservation across variants was 21,045 on #1558 and 23,987 on
#1548. No simulated choice feeds a later request.

1. **Expired setup.** Both creation summaries described completed setup by
   their first appearance (`antoine-andrew-live-start` or
   `minh-wilderness-start-opened` was already present). Treat the summary as
   low priority for play, without asserting all its attributes expired.
   Stable-partition these two IDs last among ordinary unfiled fact positions
   in the protected world order at priority 4 and again in tactical order
   before fitting. Leave Board references, status, state keys and article
   positions alone. This manual label is an offline diagnostic only.
2. **Recency within scope.** Within those same eligible positions reorder
   just the three campsite oil observations below by descending seen order,
   using only members in that request. For queries sort the same family's
   occupied hit positions without changing membership. This is a hand-linked
   sensitivity check. It assumes the jug is the same object.
3. **Order alone.** Reverse just the fitted tactical index, leaving its
   contents and read IDs intact. Separately reverse existing query results as
   a negative control. This tests sensitivity to position without implying a
   player preference.

| Outcome | #1558 | #1548 |
| --- | --- | --- |
| Setup row / pointer appearances, baseline → demotion | 13 / 10 → 3 / 1 | 8 / 0 → 4 / 1 |
| Briefings with changed row membership after demotion | 10 | 4 |
| Promoted rows / lost rows | 10 / 10 | 5 / 5 |
| Clearly relevant gains / losses under the rubric | 3 / 0 | 3 / 1 |
| Recency changed row order / pointer lists / row membership | 1 / 2 / 0 | 0 / 0 / 0 |
| Reversal changed first three index positions as a group / row membership | 25 / 0 | 27 / 0 |

A helpful row supplies an observed resource, constraint or method for the
then-active Board task. Count only direct support under one analyst's reading.
Generic proximity, a plausible later project or a later read earns no credit.
No active item in the affected requests called for creation ratings or
initial settings, so no setup loss earned direct credit. The row changes
follow. Every promoted row was
already a pointer. Every lost row was setup except the interruption below.

- #1558 S01 credited dirty frozen soup at request 267, completed boiling at
  401 and freeing the can at 446. Uncredited were past soup pickup (191),
  pavement ignition (224), bathroom position (311) and a failed water
  transfer (355). S02 added spear crafting (1), a filter search (295) and a
  food menu (491). The menu provides a list of carried food, with uncertain
  value for the active cooking choice. These seven borderline gains bound
  sensitivity to a broader definition. No setup row was an explicit query hit.
- #1548 S01 credited slowing terrain during escape (218), weapon inputs and
  dog range (256). At 256 the changed fit also removed
  `pointy-stick-craft-stopped-by-dog`, a direct interruption warning. The two
  appearances of a generic safe-mode message (306 and S02 opening) might
  help but do not identify a current threat. No generalization from one loss.

**Pointer effects.** Each overflow list holds only three IDs. Demotion
therefore nearly removed setup from view. Counting rows and pointers
together, it disappeared from 19/23 previously exposed briefings in #1558
and 3/8 in #1548. The underlying record remained searchable. Pointers
carry no prose, so the direct-support scores above exclude pointer-only
changes.

- #1558 lost 20 pointers (ten promoted to rows and ten setup pointers)
  and gained 20 (one setup demotion and 19 previously unlisted IDs).
  New exposures in S01 request order were mission failure, bathroom
  supplies twice, soup pickup, nearby water and flint, flashlight and
  burdock. S02 added starch recipe, cycles, fodder recipe, basement
  supplies, boiled water, campsite food menu twice, bathroom water,
  bowl craft, toilet refill, post-craft supplies and dampness.
- #1548 lost five pointers to promotion and gained five. Setup and
  the interrupted craft moved from rows to pointers. The three newly
  listed entries were world settings, dog sightings and weapon inputs.
  In particular, the displaced warning was still retrievable by ID.
- Recency alone swapped two #1558 frozen-oil pointers for the later
  label at S02 request 72 and pickup at 532. No transfer pointer changed.

## Capped retrieval

Score the returned **record** against the contemporaneous stated intent. Give
one point for a concrete answer, relevant constraint, prior outcome, or
location that helps resolve that question. A shared noun, unrelated nearby
object or generic traversal detail alone scores zero. Read the referenced
record at the issued version, including details clipped from a snippet.
This is a single analyst's descriptive judgment. Precision of the displayed
snippet alone and recall over all possible answers remain unknown.

| Campaign | Relevant in first ten | No credited hit | First three, baseline / recency / reversal |
| --- | ---: | ---: | --- |
| #1558 | 113/390 (29.0%) | 4/39 | 50 / 51 / 19 of 117 |
| #1548 | 29/130 (22.3%) | 2/13 | 13 / 13 / 8 of 39 |

Demotion changes only the briefing. Neither ordering changes precision at ten.
At #1558 S02 request 505, the pickup bears directly on whether the campsite
still offers the jug. Counting its two older location hits as topical also
would raise the total to 115 and baseline first-three credits to 51. The
stricter grades exclude both. At 295 none of the jug sightings answers how
to cook. One changed grade per capped query would move that estimate by ten percentage
points. The following one-based credited ranks allow rescoring. Take capped
calls in host order across S01 then S02, including separate calls on the
same request. `X` means rank ten and `-` means none.

```text
#1558 S01  156789 12345 12346789
#1558 S02  1234567 79X - 2345 2356 35 14 3456 346 139 - 4689 1 2 1 458X 12
           2378 234 2589 1 1 34 2345678X 9X 1 1234567 3 37 23 1 - - 23456X 123 3
#1548 S02  59 68 25 2 129 123 123457X 12 - 89 X - 3458
```

## Cases and disposition

The following cases are from #1558. The single empty query on transfer
(#1548 S01 request 282, bleeding at v9) remains unclassified.

- **Unavailable then.** S01 request 386 returned no bowl hit at v11
  (coverage through step 325). The two sources for the step-360 recipe
  existed 47.29 and 42.78 seconds before the result. The runner first saw
  v12 and v13 in the same polling interval, 65.16–67.35 seconds after it.
  The retained repository's v12 fact log contains
  `wooden-bowls-plank-containing-quality`. The next sealed export is v13,
  through step 365. There is no v12 delivery receipt here. Exclude from
  ranking conflicts. The other empty query, S02 request 664, is unclassified.
- **Available and useful.** S02 request 219 already read the full basement
  emergency-supplies fact. Request 221 ranked it first at v21. The snippet
  gave the western pile location but clipped the unselected mask detail.
  Source calls followed at 222–223. Keep as a positive location and clipping
  control. Later recovery cannot identify the effect of that query.
- **Changing state.** At S01 step 37 the jug was labeled frozen, at S02 step
  14 the label lacked that qualifier and at step 136 the jug was picked up.
  Absence of the label alone cannot prove thawing. One older briefing row
  persisted under recency, but the newer observation came first at S02
  request 153. Seven older query hits across four calls remained. Older
  evidence preceded the latest member in two calls, then zero with recency.
  Pickup moved 7→3 at 295 and 9→2 at 505, staying first at 528. None of
  these movements proves a current location, remaining quantity or harm.

Pass the oil order contrast to [#457](https://github.com/CVX-Hull/enactive/issues/457)
and [#1569](https://github.com/CVX-Hull/enactive/issues/1569) as one correlated
sequence, separate from a mistaken identity or a missing fact. Keep the mask,
bowl and interruption as controls. The sample cannot support a benefit claim.
Before reconsidering selection, require independent cases with time-valid
labels, improvement in direct support with no lost actionable warning and
the same budgets. Any implementation needs owner review, C-LLM-SURFACES
checks of rendered order, clipping and trust boundaries, and C-SPECTATOR
parity from delivered IDs and pointers through the viewer and browser.
No new dependency, prompt, projection or policy is proposed.
