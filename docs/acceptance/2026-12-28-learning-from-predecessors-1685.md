---
owner: lead
status: historical
kind: review
date: '2026-12-28'
scope: 'Replay of 208 searches, container failures in two lives and controlled corrections at 346f1e35 (#1685–#1689)'
---

# What could an earlier survivor teach about keeping the water?

## At a glance

**The recipe travelled more easily than the experience of losing its
output.** Five independent histories recorded the same recipe ID.
The records of failed and successful storage belonged to specific worlds.
In one life the host delivered both examples immediately before a
similar failure. The player then filled a bag on the bank with untreated
water. We cannot tell whether the earlier lesson helped, was missed or
made a cheap experiment worth trying.

Keep the stores separate. The [proposed comparison](../design/earned-experience.md#how-to-compare-experience-fairly)
needs an independently earned lesson and a fresh decision with a
consequence we can distinguish. Neither is ready for a demonstration.
No policy change, new run or claim of improved play follows.

## The strongest counterexample came from one life

A and B denote opening and return. The numbers after the slash are
picture suffixes. We checked original pictures, tool receipts and actual
host deliveries. These are exposed development cases selected with the
outcome known.

| Evidence | What the player could observe | What it establishes |
| --- | --- | --- |
| [Antoine, #1558](2026-12-27-unfinished-goals-after-reload-1622.md) B77/3001 to B81/3303 | A hot portion was ready. The container choice failed at B78/3054. The player chose to pour it out. The game still reported crafting. | Completion text alone cannot prove the player kept the product. |
| B84–88 and B111/4246 to B112/4253 | The player investigated freeing storage. Later the selector offered a plastic bottle and a can. Inventory showed a second bottle with hot clean water alongside two clean portions. | Evidence of successful retention on a later attempt. The pictures alone cannot isolate which preparation made it possible. |
| [Chas, #1648](2026-12-27-cooking-and-the-lost-commitment-1648.md) A503–518 | A503 explicitly set out to test production and storage. A506/19585 offered three zipper bags with 4.50 L displayed. At A507/19586 one could not expand. A512/20053 showed bags dropped on dirt. A515/20174 again showed 4.50 L. A518/20259 showed one hot portion in a bag on dirt. | Matching capacity displays accompanied different outcomes. We cannot infer a universal capacity rule, guaranteed remedy or identical individual bag. |
| A624/24962 to A634/25100 | A pond selector offered two bags with 4.50 L displayed. Enter at A625/24963 produced another expansion failure. A626 aimed to move an empty bag outside restrictive pockets. A630 canceled an unintended selection. After dropping bags on the bank the player filled a bag with 12 water. | A similar obstacle recurred with untreated water. That is a different task. No evidence that avoiding one attempt would have saved more than checking first. |
| [Erasmo, #1638](2026-12-27-water-treatment-after-reload-1638.md) B24/491 | The recipe showed a qualifying boiling tool. Heat and water were still missing. | No demonstrated production or opportunity to diagnose output storage here. |

### Did the earlier experience reach Chas?

Yes, in part. The #1648 opening's delivered v16, v19 and v20 briefings
contained the bag expansion failure and the successful ground-level
storage. The host recorded v20 as delivered to request 664, the request
that inspected the available containers at A624. Request 665 attempted
the pour. The two earlier facts appeared separately among other entries.
Neither specified that a different pour at a pond would fail. Delivery
does not show attention, a prediction, the reason for trying, or what
the player would have done without those entries.

In the final #1558 v35 and #1648 v28 publications, the cited incidents
carried world scope. The unrelated projections excluded those facts.
That is appropriate for a particular bag or campsite. A possible
generalization is that a listed container and a completed craft leave
retention unresolved until the result is checked. **That sentence is
our interpretation.** Giving it to the next player would test authored
guidance. The evidence does not show an autonomous publisher deriving
and validating it across worlds.

### Can a reader recover the distinction from the pictures?

After finding these cases we fixed three different picture sets and
one question about what could transfer. Three independent engineering
agents each received one ordered set with gaps, without the other cases
or the later pond result. All 14 supplied images matched their source
hashes. We checked every supplied picture.

- The #1558 reader identified the failed pour and later bottled water,
  leaving the availability of the bottle unexplained.
- The #1648 reader identified the expansion failure and apparent later
  storage. The reader left the intervening method and generality open.
- The #1638 recipe reader described listed requirements and conditional
  feasibility. No claim of actual output or a container failure.

The pictures can support cautious observations. Neither of the first two
readings supplies a verified repeatable procedure. This was one reading
per selected set, with unequal information and no player decision or
estimate of reader reliability.

## What would the ordinary searches find?

We reused the [six pinned histories](2026-12-28-learning-across-campaigns-1677.md).
All 208 explicit knowledge queries across both sittings had replies,
including 11 empty hit lists. There were 188 distinct strings. We kept
each call, including several in the same request. The earliest history
had 54 calls and no predecessor in this set.

For each of the remaining 154 calls, we sent the same text separately
to every earlier final projection in issue order. We never combined
stores. Each comparison changes the available corpus and its size.
Python and JavaScript agreed on ordered hit IDs and match types for
all 347 pairs. Sixty-five pairs returned no hits.

The target was the previously identified, most recurrent exact fact ID,
`clean-water-boiling-recipe`. A hit says that the ID was in the reply.
It does not establish a relevant answer or identical content across
origins.

| Earlier source | Later calls | ID in replay | First | In replay only | In actual reply only |
| --- | ---: | ---: | ---: | ---: | ---: |
| #1461 with standard rules | 154 | 32 | 6 | 23 | 1 |
| #1558 | 101 | 19 | 0 | 14 | 1 |
| #1589 | 45 | 7 | 1 | 4 | 0 |
| #1627 | 32 | 0 | 0 | 0 | 3 |
| #1638 | 15 | 6 | 0 | 4 | 0 |
| **Total pairs** | **347** | **64** | **7** | **45** | **5** |

- **Overlap.** Of the 154 calls, 37 found the target in at least one
  earlier store. For 27 it was absent from the actual hits. The 45
  replay-only pairs include repeated comparisons of those same calls.
  These are opportunities to see a record, with no estimate of benefit.
- **Applicability.** We supplied standard rules for #1461 as in the
  earlier replay. We did not establish that every later start matched.
  Removing that source leaves 193 pairs with 32 hits, 22 in replay only
  and four in the actual reply only. One ranked first. These remaining
  projections have game-only eligibility, which cannot establish
  configuration compatibility.
- **False leads.** The seven first places came from three searches for
  `fire` and one each for `fire starter`, `fire containment`,
  `fire ring campsite` and `cabin kitchen cooking stove`. None names
  water. A fire can still be relevant. For Chas's return request 48,
  `resume in progress clean water craft`, the actual result ranked the
  recipe eighth. Four prior stores ranked it higher. A recipe alone
  cannot tell a player how to resume an interrupted job.
- **Identifier limits.** The exact ID appeared in five default opening
  texts, including #1648, the last source with no later calls. #1627
  instead named `clean-water-boiling-recipe-requirements`. A substring
  test would count all six. Even in one source, a fact ID in the text
  need not expose the full claim.

## What happens when experience competes or becomes wrong?

We built synthetic tagged repositories with the existing
[fixture builder](../../tests/synthetic_knowledge_repo.py). We used
[published and export](../../tools/knowledge_export.py), the actual
[Python lookup](../../harness/player/knowledge.py) and the
[JavaScript briefing and lookup](../../tools/player_host/knowledge.mjs).
The invented levers are a controlled diagnostic. No player received them.

| Condition | Observed result |
| --- | --- |
| Empty, then one scoped fact | No initial result. The matching fresh world got a blue lever in its briefing and explicit search. A different ruleset received zero units. |
| One fact plus a pouch, a dependent gauge and 28 unrelated fixtures | The 24-entry opening index omitted the old lever and the briefing lost its text. Searching for the spout still returned it first. The unrelated `quartz` query stayed empty. |
| Correct the spout to green and retract the pouch | The old ID redirected to the green record. Ordinary pouch ID lookup returned a retraction with no record. Searching for `pouch opening` still returned the green spout. A nonempty search is a poor test for survival of a specific claim. |
| Ask about the dependent gauge | Its blue-lever text remained searchable with `needs_review`. Its current record named the obsolete premise under `stale_citations`. A warning is distinct from suppressing reuse. |
| Read history, reopen the pinned version, then inspect another repository | Historical ID reads retained both old records. The original snapshot reproduced unchanged. The other repository's independent copy still said blue. |

These results rule out relying on either automatic previews or a
correction in one origin to handle all future reuse. The fixture author
declared the scope, dependency and correction. It does not test whether
a curator will recognize a mistake or whether a player will heed a flag.

## Reconstruction

[Private manifest](../../data/evidence/learning-loop-1685.sha256).
At 346f1e35, with the original seals and project dependencies, copy
the sealed `record` to a writable study directory. From the main root
run `bash PATH/replay.sh` with PATH replaced by that directory. Compare
`history`, `receipts`, `constructed` and `stats` byte for byte.
The recorded reader answers are fixed. No original store is modified.

- The one-off `history.py` joins query calls by tool call ID, restores
  the prior bundles and verifies all six projection digests.
  `summarize.py` counts pairs and distinct calls separately.
  `receipts.py` checks the image hashes and joins actions, host
  deliveries and selected published records. `construct.py` checks
  scope, export, pin stability, lookup and historical reads.
- The frozen diagnostics have SHA-256
  `3e64ee1b6264fc966243dbd1dac3edd4d9765c83fc2113e9b943ca5ecb02203b`.
  The first restoration failed because the temporary directory name
  was interpreted as the game. We restored under `cdda`, then included
  call IDs to distinguish queries within one request. The breakdown excluding
  #1461 and detailed incident readings were exploratory.
- The later picture exercise was fixed separately before dispatch,
  SHA-256 `3c7fc2c4fb2f233f249321462bb126435675eeef65490d41d6cd15fdc5424cba`.
  No holdout, live play, changed package, paid inference or external
  evidence transfer was involved.
