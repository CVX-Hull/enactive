---
owner: lead
status: historical
kind: measurement
date: '2026-12-27'
scope: 'Authentic assignment, twelve retained plan revisions and constrained briefing comparisons (#1646)'
---

# What a revised plan can carry through an interruption

## At a glance

**Keep the shorter instruction for a prospective test.** On `89d56c60` the
player already had advice to reconsider a stalled approach. The revised
[Authentic profile](../../data/assignments/authentic-campaign-profile.md)
says what to put first when rewriting an item. A survivor can drop a method
and still say what they have and what they need to achieve the goal.

The complete assignment shrank by 10 bytes. Twelve paired offline checks
kept the pictures and the same four requests per case. All sampled item
texts fit in both versions. In a constructed crowded plan the first
91 characters survived, enough to preserve a distinction placed first
and lose it at the end. **The host is unchanged.** Neither wording forces
good notes. No free player tried the change.

## What the player could know

These are exposed cases. Read each return only through the indicated
revision. Each entry gives revision, last operation and capture. The
contrast changes one fact in a constructed item, without adding later
observations to the prefix. An item can be wrong even when it survives.

| History | Cutoffs and item | Decision that depends on the difference |
| --- | --- | --- |
| [Erasmo](2026-12-27-water-treatment-after-reload-1638.md) | 48/214/7166 p6, 67/546/17795 and 71/602/19057 p9 | The pot was acquired before saving. Heat was still needed. At 48 distinguish missing from verified heat. At 67 distinguish a retained pot from a lost one while prioritizing the fight. At 71 recheck heat and the tool before resuming. The latest sighting need not hold. |
| [Storage](2026-12-27-unfinished-goals-after-reload-1622.md#authentic-wilderness-1558) | 36/60/2261, 37/81/3303, 39/112/4253 p9 | Distinguish a full bottle from a free one, discarded from stored output and food still open from food secured. The discarded portion cannot support a reserve. The later hot portion can. |
| [Pursuit](2026-12-27-unfinished-goals-after-reload-1622.md#authentic-wilderness-1548) | 46/345/9606 p4, 47/348/9729 p5 | A clear sidebar permits reassessment. Renewed pursuit can justify abandoning the search. A visible pursuer moving out of sight would still leave separation uncertain. |
| [Shelter](2026-12-27-shelter-goal-dispositions-1627.md) | 42/133/3955 and 43/137/4001 p5 | Verify rations separately from rooftop water. Carrying supplies settles one question. A roof check remains contingent on safety. |
| [Arrows](2026-12-26-commitment-reuse-1570.md#reference-second-admission) | 77/135/5841 and 79/170/7690 p23 | Darkness interrupts the 92% batch. Light changes feasibility. The original specific item already survived sleep. Neither sleep nor light finishes the work. |

**Later checks, withheld from those prefixes.** The p6 rock search and
eventual p9 water item in #1638 never established treatment. In #1558
request 147 corrected the overbroad closure after revision 39. In #1627
a later warning cannot explain an earlier retreat. #1461 showed ten
arrows at capture 8322 within the same sitting. Its operational failure
stands. These outcomes supply controls, not scores for a new player.

## Reproducing the comparison

Use the [indexed seals](../../data/evidence/index.json) locally. In each
s02 actor trace stop at the working-state commit, check its state digest
against the corresponding `working-state-commits/v*.json`, and verify the
last computer result's source SHA-256 against its PNG. Separately, hash each s02
`working-state.json` as stored and compare it with `state_sha256` in the
s01 commit at the opening revision. Compare the two `prompt.txt` files
byte for byte. Both checks matched across all five histories (opening
revisions 35, 32, 32, 35 and 67 in table order). These are the old runs.

**Assembly.** Start with the #1638 prompt. It begins with the full
`89d56c60` profile. Substitute only the profile and keep the binding
from the blank line before “CDDA campaign binding”. Use the
[assignment scenario](../../tools/player_host/test/llm-surfaces-matrix.test.mjs)
with the current guide and scripted replies. In a scratch copy of the
receiver double, return the indicated PNG with its dimensions for every
observation in each paired run. Keep the fixture session and its own
working state. No game or endpoint is involved.

After trimming, assignment bytes went from 10,645 to 10,635. The host
library's `estimateMessageTokens` on the user text gave 3,040 and 3,037.
These are estimates. The serialized system and tool prefix matched
(30,835 bytes). All 48 paired request comparisons preserved image blocks
by digest, with zero, one, one and one images through cut and stop.
Each serialized messages-and-tools object shrank by 10 bytes. This
checks payload retention without reproducing the original conversations.

**Plans.** Use [working-state functions](../../tools/player_host/working-state.mjs)
on each original state and two copies varying only that item's text.
For example compare “Safe water, pot held. Heat missing.” with “Safe
water, pot held. Heat verified.” Use the other contrasts above in
similarly short text. Check the item at entry, after `advanceWorkingStateCut`,
after `prepareLifecycleWorkingState` replacing situation, after canonical
serialize/parse and after another summary replacement and round trip.
All 180 readings preserved the item text under `planProjection` at 4,000
characters at unchanged status. These are transport checks. Recovery and clean Resume
also have separate fixture tests. A serialization round trip alone
cannot verify a save, admission or future recall.

**Switching status.** Separately park a single fixture item with
`ready_when` set to “Check heat at the next safe opportunity.” Activate it
with `applyUpdatePlan`, explicitly clear `abandon_when` and omit
`ready_when`. After one cut the readiness condition was null in both
copies. “Safe water. Pot held. Need heat.” still named the prerequisite.
“Safe water. Pot held.” lost it. The player can still erase it in a rewrite.

**Pressure control.** Use the existing plan fixture with six parked
items of 160 ASCII characters, one fact ref named `test` each, a 320-character
aim and 1,200-character situation. Fill each ready and abandon condition
to 55, 100, then 160 characters. In the first row put the distinction
first or last, padding with repeated “Check current evidence before acting.”
Keep each contrast within 60 characters. At 55 and 100 both orders kept
all twelve differences. At 160 the front retained twelve and the end
retained zero. The same behavior is available under the old guidance.
Crowding can also omit refs. Different item text can change retrieval
seeds even with unchanged ranking. Neither use nor net benefit is known.

The [milestone decision](../decisions/owner-decisions-archive.md#independent-project-execution)
permits offline delivery only. A future integrated attempt needs its own
decision, including whether to risk spending on an unproven change.
