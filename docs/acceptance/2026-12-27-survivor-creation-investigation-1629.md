---
owner: lead
status: historical
kind: measurement
date: '2026-12-27'
scope: 'Seven exposed CDDA openings, the Survivor choice and the first plan change (#1629)'
---

# Why did the player leave the same menu that earlier players passed?

## At a glance

**The assignment demanded a combination the game did not offer.**
Every player saw the same single Survivor option. The six earlier
starts kept the default. In [#1625](2026-12-27-shelter-creation-stop-1625.md)
the player checked for another option and honored the prohibition on
unlimited points. The stop happened before any choice of shelter.
Earlier progress through the menu cannot establish that a limited pool
existed.

The [revised binding](../workflows/campaign-admission.md#binding-the-ordinary-starting-build)
resolves that conflict. Two details matter for [#1627](https://github.com/CVX-Hull/enactive/issues/1627).
The game supplies skills even when the profession supplies none. And a
player can replace unfinished work while keeping the same plan ID.
Use the visible starting selections and the meaning of each commitment
to judge those cases. Keep #1627 in the backlog until the next
separately authorized fresh Authentic campaign. Share that start for
both questions. No fresh start or live validation took place.

## Same screen, different decisions

Each pair is **operation / capture** in the first sitting. The middle
column follows the inputs from Points through the first different
screen. The last two columns identify observations, without awarding
credit for an accepted build. The cases are exposed and selected for
diagnosis. There is no pooled performance estimate.

| Authentic opening | Points → next screen | Summary | Playable view |
| --- | --- | --- | --- |
| #1424 Reference | 8/164 Tab → 9/166 | 21/585 Evacuee, Survivor | 24/657 evac shelter |
| #1424 Diverse | 7/177 Tab → 8/179 | 27/741 Wilderness, Bow Hunter | 29/805 campground |
| #1461 | 7/182 Tab → 8/184 | 16/193 Evacuee, Survivor | 19/263 evac shelter |
| #1548 | 7/161 Enter 8/162 Tab → 9/164 | 18/175 Wilderness, Survivor | 21/235 campground |
| #1558 | 7/162 Enter 8/163 Tab → 9/165 | 19/234 Wilderness, Survivor | 22/297 field campsite |
| #1625 | 7/163 Down 8/164 Esc → 9/165 return prompt | None | None |

**Benchmark #1589** separately shows Points 6/162, Enter 7/163,
Tab to Scenario 8/165, Wilderness and Survivor at 15/175 and a forest
at 18/241.

- All eleven Points captures have the same PNG digest. Across 13 requests
  with Points as the latest image, that image was sent with the same
  WebP digest. Two players updated the plan before moving on. All six
  Tab paths reached byte-identical Scenario captures. The intervening
  unchanged frames alone tell us little about delivery.
- The [default](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/src/options.cpp#L2821-L2825)
  is `story_teller`. Creation [initializes Freeform](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/src/newcharacter.cpp#L768-L778).
  [Survivor is its sole row](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/src/newcharacter.cpp#L1191-L1216).
  [Confirm sets the pool and stays on the tab](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/src/newcharacter.cpp#L1287-L1299).
  Down has no second row to reveal. Tab can advance without Enter.
- Every frozen mission requested a non-Freeform default. The earlier
  Authentic missions also named `story_teller`. #1625 omitted that clue
  and required reporting an unverifiable choice. But #1589 also omitted
  the alias and required a stop on failed verification. Its first plan
  explicitly recorded the no-limit warning and it proceeded. The alias
  and stop language cannot by themselves predict the choice.
- The executable, relevant configuration, player model and reported
  provider agree at this fork. The complete messages and histories
  differ. This comparison rules out a missing image or a different
  visible menu here. It cannot establish attention, isolate a prompt
  effect or predict how the same player would handle the correction.

## What the summary can establish

**Build.** All six summaries show four eights and six backgrounds.
The input sequences traverse backgrounds, stats, traits and skills
without manual allocation. In #1461 at 10/186 the backgrounds are
already selected. Driving License shows vehicle and mechanics benefits.
The [Survivor profession](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/data/json/professions.json#L705-L733)
has no skills field. The five Survivor summaries nevertheless show
Vehicles at 2 and eight skills at 1.

[Custom creation](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/src/newcharacter.cpp#L768-L810)
initializes cosmetics and [applies](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/src/newcharacter.cpp#L5031-L5040)
a [default group](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/data/json/profession_groups.json#L1-L15)
unless exempt. Its [six entries](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/data/json/hobbies.json#L12-L67)
explain the entire skill pattern. The [summary](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/src/newcharacter.cpp#L4266-L4314)
combines manual, profession and background contributions. [Scenario reset](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/src/newcharacter.cpp#L5120-L5144)
reapplies eligible defaults and clears mutations. The Evacuee
summaries show cosmetic traits while the Wilderness summaries show
none. The [Bow Hunter](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/data/json/professions.json#L3172-L3199)
also starts with Archery 4. Its powerful Knowledge rating alone cannot
show discretionary spending.

The new instruction bars *adding* optional backgrounds. Its reference
to scenario and profession leaves these other defaults implicit.
For a future brief, make clear that automatic selections stay in place.
Compare visible selections after scenario and profession choice with
the subsequent inputs and summary. Equal stats alone cannot settle
that comparison. Preserve uncertainty if a selection cannot be seen.

**Shelter.** #1461 shows Evac Shelter with three locations and four
variants at 8/184, Random at summary and an evac shelter in play.
#1424 Reference shows the full list at 20/546, then a clipped shelter
label at summary. The clipping is already in the source PNG. At the
frozen 120 columns, the [location window](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/src/newcharacter.cpp#L4076-L4092)
starts at column 90 (zero-based) and spans 28 cells. The
[English label and space](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/src/newcharacter.cpp#L3970-L3984)
use 19. All three names start with the same nine characters,
`Shelter -`. The same calculation predicts `Campgroun` in #1424 Diverse.

The pinned [Evacuee list](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/data/json/scenarios.json#L1-L11)
and [locations](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/data/json/start_locations.json#L8-L42)
agree with the visible alternatives. Open Floorplan and Central Pillar
have one variant each, Compartmentalized has two. If any ordinary
shelter suffices, a complete visible list containing only shelters can
establish the class before play even if the specific layout remains
unknown. A clipped label alone cannot. The first playable view checks
the actual setting. Source code is retrospective explanation only.
The [earlier uncertainty](2026-12-17-multi-start-authentic-campaign-stage2-1424.md)
stands.

## The first plan change can hide unfinished work

In the first two working-state commits of each earlier start, `p1`
remains active with changed text and no recent closure. Authentic
request pairs are #1424 Reference 9→27, Diverse 28→37, #1461 8→22,
#1548 2→23 and #1558 24→54. Only #1558 first planned in the playable
world. The other four initial items combine setup and an in-world
commitment. Separately, Benchmark #1589 at 16→25 also mixes the two
and then redirects work around a visible threat.

For example, #1461 moves from creating a character and establishing
shelter and supplies to surveying the shelter, checking supplies and
finding water and tools. Entry alone cannot establish the supplies
clause. Yet treating every edit as closure would also count a
refinement as a completed task. For #1627, follow the in-world clauses
even if written before entry. Ignore setup alone. Compare old and new
scope at each revision, including the first update after entry. Work
still pursued stays open. For each part retired or materially
replaced, check the result or stated reason against evidence available
then. A silent loss needs accounting even if the ID persists. These
are selection examples, without rescoring the earlier plans.

## Exit and Watch

The #1625 viewer-root 404 at port 52004 came from the operator using
`watch-start.json`. That probe ended at 06:31:27 UTC before the Points
view. The printed gateway at 52006 was sampled from 06:31:40.574 to
06:31:46.504, after Down at 39.409 and across Esc at 42.510 and the
return confirmation at 44.649 (tool starts). It passed during that
interval. The player had the menu image on both decisions. Nothing
here connects the failed spectator read to the stop.

Recorded steps 7–11 match the five source frames and empty board.
At 11 the selected collection card fails a naive intent comparison.
The exact step card says Quit. The confirmation and collection cards
refer to the same **on-screen** frame. Operation 12 had unknown
delivery and request 13 collected the same ID. The process exit was
normal but delivery remains unknown. The sole commit at request 14
was a finish with no item. No in-world decision, continuous parity or
human comprehension can be inferred.

## Reproduction and limits

Use the [index](../../data/evidence/index.json) and full
`tools.evidence.verify` on the seven corresponding `-s01` studies
(both #1424 branches) and `authentic-shelter-1625-65165fd8-review`.
All eight passed. Compare manifest executable (`0a5649cf`), options,
professions, scenarios and start locations by full hash. These match
across runs. The installed five JSON files linked above also matched
the public pin byte for byte. The group and hobby files are supporting
source checks, without separate historical file attestations here.

1. Match each frozen prompt inside actor 1's prompt. Reassemble the
   opening with the host's `openingBriefing`, empty board evidence and
   the actor's delivered knowledge. #1424 uses the prompt and briefing
   separated by two newlines at `984932c4`. The other runs use
   `openingUserText` with the actor opening notice. In `host.jsonl`,
   keep each context manifest's reused prefix and append its parts.
   The opening user digest matched on requests 1–10 in every run.
2. Join tool results to source PNGs by ID and hash. Compare the latest
   sent image by source ID and digest through the first different
   screen. SHA-256 prefixes are `1d6cfe136f94` for Points PNG,
   `5bd92f34372e` for its WebP and `e07be7fdbd58` for Scenario PNG.
   All comparisons used full digests. Check route, effort and completed
   responses at the fork (Terra Medium, reported OpenAI).
3. Read the indicated frames, intervening actions and
   `working-state-commits`. For the stop compare the receipt with
   `review/s01.supervision`, both probe results, `recorded.out` and
   `inspect.out`. In `review/checks`, the offline fixtures serialized
   the two profiles with the binding. They omitted the full mission
   and exit instructions. Review the complete frozen wording at the
   next separately authorized start, especially any old pool exclusion
   or invitation to change stats. The binding alone does not describe
   exit. #1625 distinguished leaving creation without saving from
   saving a live survivor before quitting. Preserve that distinction
   alongside the [stopping rules](../player-guide.md#stopping-and-context).

The spent authorization stays closed. All prior verdicts, including
the five #1589 findings and #1619 no-go for the 36-hour Benchmark,
stand. No change to the player, Watch or the deferred #1607 follows.
