---
owner: lead
status: historical
kind: measurement
date: '2026-12-26'
scope: 'Time-valid search replay and two independent readings of 16 selected calls on exposed Wilderness and transfer evidence (#1581)'
---

# Did clipped search results hide a needed answer?

## At a glance

**Keep the current search.** Every nonempty call contained a shortened
snippet. In two selected calls, reading the full hit supplied a detail
both readers missed in the visible result. The player had already received
both details, once in an explicit read and once on the preceding screen.
Moving a later bowl recipe into an earlier search would leak future
knowledge. No clear, independently supported unmet need justified a
ranking or snippet contrast. No contrast was run.

This is a diagnosis of exposed examples. It cannot establish that every
answer was found, that the player remembered what it saw, or that another
ranking would change a decision. No play, inference service, new dependency,
sealed writes or live change. Campaign and evaluation spend was $0.

## Replaying the issued calls

At `20ba03b8` on macOS, reuse the [#1563 actor-1 sample](2026-12-26-briefing-retrieval-replay-1563.md#reproduction-and-coverage)
in admission and trace order. The sealed prefixes were
`cdda-reload-1558-r1-5a3956be` and `cdda-reload-1548-r1-0983be7a`.
The latter's S01 actor 2 has three other calls outside that sample.
The Python and JavaScript search modules matched both deployed revisions.

| Lineage | Calls / distinct requests / distinct query strings | Empty / ten hits | Hit appearances | Shortened snippets |
| --- | ---: | ---: | ---: | ---: |
| Wilderness #1558 | 53 / 44 / 49 | 2 / 39 | 433 | 286 |
| Transfer #1548 | 15 / 14 / 14 | 1 / 13 | 135 | 77 |

One-off local Python and Node reads reproduced all 68 ordered results,
including empties. To recompute:

1. Join `tool-start` and `tool-result` for `player_knowledge_query` in
   `actors/actor-1/host.jsonl` on tool call ID within session and actor,
   checking request ID. Compare arguments, version and ranked IDs with
   the retained #1563 call lists. Count requests within admission, exact
   query strings across each lineage. Every (query, version) pair was
   distinct within lineage. Even different strings can ask one question.
   Expand the actor's `context-manifest` deltas with
   [replay_manifests](../../harness/evaluation/core/context.py).
   All 68 result texts matched the tool call ID, UTF-8 byte count and
   SHA-256 in the next completed request.
2. Use each result's own version. Verify opening bytes against
   `frozen.json`, updates against `knowledge-updates.jsonl` digest,
   repository, commit and version, and equal bytes for shared runner
   exports. Every issued version was present on the actor side. Exclude
   shadowed rows. Use [Knowledge.query](../../harness/player/knowledge.py)
   for exact hit equality and [queryKnowledge](../../tools/player_host/knowledge.mjs)
   for ordered ID and match method. Count clipping when the fact text or
   selected article passage exceeds 240 characters. The ellipsis agreed
   each time. Choosing one article passage can also leave other claims out.
3. For each returned fact verify its citations by `sources.created_wall`
   no later than result time, retained PNG SHA-256 and, for inherited
   sources, matching `source-index.json` digest. Read SQLite with
   `mode=ro&immutable=1`. All 766 references for 369 fact appearances
   on #1558 and 240 for 104 on #1548 passed. This checks provenance,
   excluding articles. Only the cited examples below received targeted
   visual inspection.
4. For selected questions take the same positive one-hop scores in
   descending order with delivered-order ties, retaining ranks past ten
   for diagnosis. Also inspect eligible unranked bodies by subject and
   keyword. The three empty calls had no positive ranked hit and no
   qualifying fuzzy hit. No future version, archive or unseen record
   competes. The [benchmark](../../tools/knowledge_retrieval_benchmark.py)
   uses other questions and labels. Its scores do not transfer here.

## What two readers could recover

Before grading, freeze the key, case references, packet, candidate pool
and call inventory in that order (concatenated local SHA-256
`2700c1e64fb2ad03cdf2f6ec6b3d53bbc13b6636468b7184d774fd3f789c999c`).
Take all three empty calls, the six capped calls with no credited record
in [the prior grades](2026-12-26-briefing-retrieval-replay-1563.md#capped-retrieval),
the mask, three oil contexts and three movement controls. This intentional
selection covers 16 calls with 130 returned hits. Keep separate calls
within the same request. These are two exposed lineages, not 16 independent
trials.

Two clean-context Terra Medium engineering readers independently marked
each call before reconciliation. Both saw the query, stated intent,
ranked IDs, subjects or titles, snippets and corresponding full prose
together. The views were scored separately but were not blinded to each
other. Neither reader had the other's grades or later action sequence.
The candidate pool keyed each body to the cases where it was eligible.
Searches of that pool were keyword-assisted. They cannot prove semantic
absence. The lead knew the earlier findings and checked the original
records, prior deliveries and selected frames.

Each pair below scores **visible / full** over the same returned IDs.
Y requires at least one concrete observation, method, location or constraint
directly addressing the stated task, even partly. N means none identified.
Shared words alone earn nothing. U marks uncertain intent, linkage or
relevance. A visible snippet must establish the relevant connection
without borrowing omitted prose. Empties are N/N by construction.
Numbers are actor-1 request numbers. Where calls share a request, the
topic identifies the call.

| Lineage and session | Request · version · topic | Reader 1 | Reader 2 | Reconciled |
| --- | --- | --- | --- | --- |
| #1558 S01 | 386 · v11 · bowl | N/N | N/N | N/N |
| #1558 S02 | 13 · v17 · murky water | Y/Y | U/U | U/U |
| | 166 · v20 · fiber clothing | N/N | N/N | N/N |
| | 221 · v21 · mask | N/Y | N/Y | N/Y |
| | 295 · v25 · cooking fire | Y/Y | Y/Y | Y/Y |
| | 505 · v30 · campsite food | Y/Y | Y/Y | Y/Y |
| | 528 · v30 · oil recipes | N/Y | N/Y | N/Y |
| | 621 · v32 · safe rest | N/N | N/N | N/N |
| | 646 · v33 · leaf vitamins | N/N | N/N | N/N |
| | 664 · v33 · corpse | N/N | N/N | N/N |
| #1548 S01 | 282 · v9 · bleeding | N/N | N/N | N/N |
| #1548 S02 | 45 · v21 · movement | Y/Y | Y/Y | Y/Y |
| | 192 · v27 · movement | Y/Y | Y/Y | Y/Y |
| | 266 · v29 · movement | Y/Y | Y/Y | Y/Y |
| | 549 · v35 · adjacent pickup | Y/Y | Y/Y | U/U |
| | 844 · v42 · adjacent drop | N/N | N/N | N/N |

Pair disagreement was 1/10 on Wilderness and 0/6 on transfer (1/8 and
0/5 excluding empties). Counting each reconciled U as N then Y gives
2–3/10 visible and 4–5/10 full on Wilderness, 3–4/6 for either view on
transfer. These are sensitivity bounds on the selected calls only.
Counting the three movement variants as one question reduces transfer
to 1–2/4 for either view. The two clipping examples describe evidence
availability. Whether either omission mattered to the player stays unknown.

## Which evidence arrived when?

### Shortened, but already received

- **Mask, [window F](2026-12-26-visible-progress-1568.md#where-the-activity-and-its-timing-diverge).**
  Request 219 returned the complete v21 fact about the western basement
  pile. It named the unselected mask. The intent at 220 already mentioned
  it. The outgoing request at 221 still contained the exact 1,304-byte
  result from 219. The new rank one retained the pile but cut the list.
  Rank two described the stairs and layout. The location is useful with
  the prior read, even though the snippet alone does not link the mask
  to that pile. All ten ID/snippet pairs had appeared before the cut at
  200. No cut separated 219–225. At 222–223 the player recalled S01
  captures 5339 and 5346, showing the old list and position. Movement
  at 224 preceded a current list at 225 (7646) showing the mask. The
  later list establishes current presence only. Navigation, confirmation
  and simple repetition remain possible motives.
- **Oil, 528.** Rank two cut off the named recipe possibilities. The
  complete record gives examples including frybread and glazed carrot.
  The earlier oil panel (158, capture 5322) and the panel immediately
  before the query (527, capture 16415) displayed those examples.
  The manifests at 159 and 528 respectively mark the images as `sent`
  with matching source hashes.
  Rank three concerns a weapon. Item-panel suggestions do not establish
  which cooking recipes were checked or feasible. The clipped names
  supply leads, with no evidence they were missing from the player.

### Empty for different reasons

- **Bowl.** The player saw the wooden bowl recipes at 377–378
  (14303 and 14305), over 42 seconds before the empty result.
  Capture 14426 at 385 still showed a missing containing tool.
  The v11 search covered through step 325. The recipe appears in the
  later v13 export, with the [v12 publication distinction](2026-12-26-briefing-retrieval-replay-1563.md#cases-and-disposition).
  The second reader expanded the unranked candidates after rechecking
  the pool. An emptied can (already returned at 230 rank nine) and
  bottles used for water were available. Neither establishes the required
  containing quality. The recipe was observed but unavailable to search.
- **Corpse.** At 663 (23083, step 574) the item list showed the corpse,
  clothing and direction. The v33 export covered through 532. No matching
  record was found. The scene around it remains uncertain. The just-seen
  listing cannot establish that the requested surroundings were ever seen.
- **Bleeding.** The wound was visible at 279 (6966) and inventory at 281
  (7066). Neither showed a treatment control. Coverage ended at step 244,
  before those observations at 272–273. No earlier treatment procedure
  was established. Later wound-care evidence cannot answer 282. Treat
  this as no demonstrated prior observation of the requested control.
  A claim that it never appeared anywhere would require broader inspection.

### Ranking and contrary controls

- **Water and clothing.** At 13, nine snippets had already appeared at
  12. Ranks one and two describe unsafe water. Rank nine shows boiling
  water. Ranks 11–12 give generic recipe details. One reader credited
  partial constraints. The other questioned applicability to murky water.
  No explicit link settled that question. At 166 ranks one and two
  repeated fiber acquisition from 12 and 19. No clothing method followed
  from possession. Neither full body resolves it.
- **Fire, food and the jug.** At 295 rank four repeated successful
  ignition. The boiling record at 11 had been read in full at 85.
  At 505 the ring and heating constraint appeared at 3–4 and 10.
  The frozen soup refusal at 27 had appeared at 12. For
  [#1569](https://github.com/CVX-Hull/enactive/issues/1569), the same
  likely jug's pickup ranks 7, 9 and 1 at 295, 505 and 528. The older
  sightings at ranks 2 and 7 at 505 precede pickup. Keep one correlated
  sequence. A later pickup does not prove current contents or a conflict.
- **Rest and vitamins.** At 621 the layout repeated previous search
  material. Benches and a five-minute warm-up with a blanket at rank
  13 do not establish safe sleep. At 646 rank three records eating
  leaves. The original before/after menus (13856, 13859) show changing
  calories with unchanged displayed vitamin percentages. They cannot
  isolate the leaves' contribution. Aggregate nutrition is insufficient.
- **Movement, pickup and drop.** The run control was visible at ranks
  3, 3 and 7. The second call repeated all ten ID/snippet pairs after
  a cut. At 549 both readers credited pickup sequences at 3 and 6.
  Rank six had appeared at 527. The source frames (10309, 10352 and
  10247, 10249) show movement onto a table before pickup. They support
  reaching an adjacent object but leave pickup without moving unverified.
  Keep U for that distinction. At 844 rank two described ignition
  after dropping fuel, already read at 799 and 836. A stick later
  seen one tile away in an unranked road record does not identify the
  placement control. Frame 27587 warns about entering fire.

No repeated, independently supported case established a specific unmet
need recoverable inside the same ten hits and 240 characters per snippet.
Stop here. Reconsider only with time-valid evidence of a missing answer
and enough independent questions to check displaced support as well as
gains. Conflict feasibility belongs to #1569. A live intervention would
require separate [surface](../contracts/llm-surfaces.md) and
[spectator](../contracts/spectator-view.md) review.
