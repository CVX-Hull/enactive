---
owner: lead
status: historical
kind: review
date: '2026-12-28'
scope: 'Fresh-world knowledge selection from six histories, profession choice and pursuit decisions at 822e7abb (#1677–#1681)'
---

# What a fresh survivor could inherit

## At a glance

**The earlier player learned the missing key. The same history could
send a new survivor to the wrong save.** In a local replay of the
knowledge software, Chas's question about diagonal movement found the
southeast key in another player's records. That player's name and world
also appeared in the opening briefing, inside a fact ID. Reading an older
save instruction by ID returned its revision with the specific load steps.
No agent played with this material.

Keep the stores separate. [The proposal](../design/earned-experience.md)
sets out how to test a narrower transfer. It also separates choosing a
profession, revising a strategy and following an owner's instructions.
[Prior work](../research-earned-experience.md) gives reasons to measure
harms as well as gains. The stopped campaigns and the
[later-date no-go](2026-12-27-later-date-reuse-feasibility-1619.md) stand.

## Which memories crossed the boundary?

We replayed each history independently. A cell counts active facts /
articles. Opening and Resume are the actual frozen packages. Close is
the named final delivered version examined. Fresh is a local projection
of that version for an unrelated world and lineage with an empty plan.
No player received it. The last column measures the default opening text
including the common envelope, in JavaScript string units before any
model call. The empty #1461 projection measured 1,737.

| History | Opening | Resume | Close | Fresh | Opening length |
| --- | ---: | ---: | ---: | ---: | ---: |
| #1461 v54, standard ruleset | 0 / 0 | 149 / 13 | 258 / 22 | 70 / 12 | 12,841 |
| #1558 v35 | 0 / 0 | 104 / 6 | 210 / 10 | 72 / 6 | 10,376 |
| #1589 v82 | 0 / 0 | 156 / 13 | 349 / 27 | 114 / 16 | 13,079 |
| #1627 v36 | 0 / 0 | 89 / 4 | 174 / 5 | 57 / 3 | 7,918 |
| #1638 v41 | 0 / 0 | 82 / 10 | 165 / 13 | 42 / 10 | 10,517 |
| #1648 v28 | 0 / 0 | 121 / 12 | 139 / 14 | 36 / 6 | 8,986 |

Three distinctions affect the decision.

1. **Matching a rule requires a recorded rule.** For #1461 both omitting
   the ruleset and supplying an unrelated one yielded zero records.
   In the other five, an unrelated ruleset gave exactly the same projection
   as no ruleset. Those eligible facts had only game scope. A new
   declaration cannot retroactively narrow a broad observation.
2. **Instance details survived in ordinary records.** No fresh fact was
   a state fact or had a world value. The new source index was empty.
   Yet #1648's communication-menu snippet named Jarred. In #1638 the
   briefing listed `tillar-load-erasmo-returns-to-house`. Its full text
   describes a particular character and house. The #1648 setup brief even
   treats knowledge describing an existing survivor as a reason to skip
   creation. This is a plausible conflict, with no observed wrong load.
   The [gate](../contracts/curator.md) checks structure and scope.
   It cannot determine whether a sentence applies everywhere.
3. **Identity and correction are local.** Nine distinct IDs recurred
   among the six projections. Five independent repositories used
   `clean-water-boiling-recipe` with five distinct citation lists.
   This proves neither five independent experiments nor a contradiction.
   Looking up #1638's save article at v20 in the v41 view returned the
   v21 revision through a redirect. The earlier archive body said a
   reload had yet to be observed. The new account names Tillar and
   Erasmo. Every projected replacement was a restatement. There were no
   projected ends or retractions to establish safe withdrawal across
   repositories. The two movement queries below established no independent
   ranking conflict for #1569.

The largest close contained 27 active **articles**. Adding unlike stores
would overcount repeated knowledge and would not establish the scale
trigger in [#1321](https://github.com/CVX-Hull/enactive/issues/1321).
The first four fresh briefings in the table filled all 24 standalone
fact slots. Their contents can affect attention even before a query.
No timing, token saving or displaced decision was measured.

## Would an earlier lesson have answered the real question?

A and B denote opening and return operations. q identifies actor one's
request. We took the exact two query strings from [Chas's return](2026-12-28-when-to-change-course-1672.md)
and looked them up in earlier #1638 publications alone. The comparison
changes both the store and its size. Adding records to Chas's own store
could change the ordering.

| Query | Response in play | Earlier experience in isolation |
| --- | --- | --- |
| q146, `run movement mode` | At v24 the first result concerned nearby threats and safe mode. B127–138 inspected controls, assigned Ctrl+R locally and switched to running. | At #1638 v41 the first hit described movement controls. The third snippet included the local assignment sequence. #1589 separately reported a local binding. Neither establishes a default. |
| q222, `diagonal movement` | At v26 nine hits. The player read the first at q223. Neither the snippets nor the read supplied the key. | At #1638 v41 the first snippet pointed to the binding screen. The third included southeast on `n` or `3`. A reader who looked only at the first article could still miss it. |

The #1638 source A194/5451 shows the row. A193/5421 shows the preceding
field. Across v1–41, both the eight-way listing and local assignment
first appeared at v8. The direction fact ranked second then. At v21 the
old load target entered the same selection. Taking an early whole version
would still include unrelated material, including an observed water stack
of 24 portions. Selecting a convenient version after seeing the answers
cannot demonstrate benefit.

Even the movement article alone combines two different lessons. Its
first paragraph records that `?` opened the keybinding screen from the
map. Its second describes assigning a local run key. The cited direction
fact distinguishes keys listed from moves tested. A future comparison
could ask whether the player finds and checks the current binding without
assuming a prior assignment still works. This article is development
evidence for that question.

In #1648, B127 already showed the southeast key. Chas used it at B143
and again at B204. At B142 his stated purpose was to widen the gap. The
moose was still adjacent after the turn at B143. The 72.413 real seconds
between B126 and B138 include looking up controls, plan changes, setup and
responses. They are not a savings estimate or a measure of game time.
Finding a key and escaping are separate claims.

## Which character choices were real?

[Five earlier openings](2026-12-24-player-interface-observations.md#creation-choices)
converged on Evacuee, Survivor and four eights. We checked two different
briefs and their actions against the numbered pictures.

- **#1648.** The brief fixed Evacuee, four eights and automatic benefits
  only. The Survivor points option left profession open. A11/180 showed
  Survivor highlighted, no profession skills, a pocket knife and two
  portions of clean water. Other names were visible. A12 switched tabs.
  There was no observed inspection of a competing profession's details.
  Later automatic skills do not contradict the profession screen.
- **#1424 Diverse.** The Wilderness brief asked for a comparison.
  A11/187 showed Park Ranger with survival, health care and vehicles at
  five, fabrication and marksmanship at three. At A16/342 Bow Hunter
  showed marksmanship and archery at four, survival at three. Both
  displayed athletics at two. A17 chose Bow Hunter. The lists extended
  below the view. A description about a pickup cannot verify access to
  a vehicle. Filter attempts also cost actions. Six profession screens
  do not establish six meaningful options.

The second player could compare visible benefits before accepting.
Neither the best character nor a survival advantage follows. World,
brief, scenario and equipment also changed. Preserve the
[creation stop](2026-12-27-survivor-creation-investigation-1629.md) and
[original verdicts](2026-12-17-multi-start-authentic-campaign-stage2-1424.md).

## When could a response change?

[Four earlier deaths](2026-12-14-pursuit-exhaustion-spiral-forensic-audit-1408.md)
included three exhaustion sequences and one shoreline entrapment. They
were selected for failure. We knew the outcomes. We checked which signs
were visible at each decision and how the players responded.

| Visible evidence | What happened next | Limit on the inference |
| --- | --- | --- |
| #1385 attempt two B85/2303, B98/2694 and B108/2992 showed a hostile feral with sight, faster, at 21, 16 and 11 west. B93/2587 showed walking and a temporarily clear list. | At B98 the player already checked the reappearance. After B108, B109/2994 opened movement mode, still showing walk. B110/3053 showed running. | Two successive losses of distance were actionable as a comparison. The player did respond. A clear sidebar between sightings was weak evidence of escape. Later death cannot show which response would have worked. |
| #1339 attempt three A599/23745 showed running, depleted stamina, a feral cop and a slow-terrain message. | A600 continued the sprint. The later A643/24831 inventory view came under worse conditions. | No numeric separation at A599. A rule requiring repeated measured distances could miss this case. |
| #1648 B122 listed a moose during travel. A wait preceded cancellation. At B126 a faster hostile was already adjacent. | After the early turn at B143, Chas struck once at B173, resumed running at B174 and continued even after B190 showed loss of dodging. | A distance that stays at one can be just as serious as shrinking separation. The earlier opportunity to avoid exposure and any safe substitute remain unknown. |
| #1589 B891 showed a faster mi-go with sight 26 north. By B901 stamina was low with no pursuer displayed. | B902 switched to walking. Later rest was interrupted by sound. B940 showed replenishment. | A recovery under different conditions. Low stamina alone cannot select the next move. |

A reminder to reconsider could arrive **after** an actual reassessment.
A disappearing threat can reappear. No fixed trigger here identifies
a safe tactic. The [earlier text experiment](2026-12-14-epistemic-subtraction-probe-stage2-1408.md)
reproduced zero continued failing retreats in nine deteriorating baseline
trials. Keep that inconclusive stop. The selected examples cannot supply
an independent test of new wording.

## Reproduction and limits

[Private manifest](../../data/evidence/earned-experience-1677.sha256).
Use a separate writable copy of its `record` directory. From a checkout
of 822e7abb with the original sealed histories, run `bash PATH/replay.sh`
with PATH replaced by that copy's path. It restores six private Git
bundles locally including v0. Compare `results`, `tags` and `screens`
byte for byte. No game process or model is needed.

- `compare.py` checks each final publication commit against the sealed
  return. It calls [published](../../tools/knowledge_export.py) with
  unused labels and [openingBriefing](../../tools/player_host/knowledge.mjs)
  with default options. It checks the query result IDs and match types
  against [Python](../../harness/player/knowledge.py). Opening text here
  excludes the assignment, the live host's evidence and model attention.
- `contrast.py` verifies the empty unrelated source index, follows each
  #1638 version and prints original #1648 results and reconstructed
  snippets. `screens.py` joins 177 selected pictured results to tool calls
  by ID and checks the PNG hashes. Only the discussed examples were read
  visually. Reported times use host monotonic result timestamps.
- Early checks mistook frame-clock strings for source objects and assumed
  knowledge replies used the picture payload. The first restoration
  omitted the initialization tag and failed history validation. The
  corrected checks used text replies and the complete chain. We did
  not load these projections into a campaign, pool histories, modify
  original stores, access a holdout or send gameplay material to a provider.
