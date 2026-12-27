---
owner: lead
status: historical
kind: run
date: '2026-12-27'
scope: 'One Authentic CDDA creation stop, evidence and offline correction (#1625, #1626)'
---

# The only starting option conflicted with the assignment

## At a glance

**Setup failed. Goal closure was unobserved.** The player left creation
after inspecting the only points option. There was no survivor, no
in-world commitment, no effect to time and no clean Resume. The player
had a defensible reason to stop under the frozen instructions. This
cannot count as either a justified goal revision or a dropped task.

The [one-start approval](../decisions/owner-decisions-archive.md#shelter-campaign)
is spent. No retry. Keep the [earlier reload findings](2026-12-27-unfinished-goals-after-reload-1622.md),
all five #1589 verdicts, earlier failures and the #1619 no-go for the
36-hour Benchmark. This Authentic development attempt tests a different
question and adds no evidence about later-date reuse.

## What the player saw

On 27 December at 06:31 UTC, actor 1 opened ordinary creation and
confirmed the default world. Operations 4–6 show loading. At 7 the
Points tab offered **Survivor** and explicitly disclaimed point
limits. Moving down at 8 left the same pixels. Captures 163 and 164
have identical PNG hashes. Capture 165 shows the return prompt, 195
the title and 196 the Quit confirmation. No scenario, profession,
shelter or accepted build was established. The displayed preliminary
rating was underpowered for lifestyle and average for knowledge,
offense, defense and social.

The profile barred Freeform. The mission required the ordinary default
non-Freeform pool and stopped on an unverifiable choice. Neither the
player nor the tools needed hidden state to see the ambiguity. After
shutdown we checked the pinned [creation menu](https://github.com/CleverRaven/Cataclysm-DDA/blob/7b2efa5cea38e4d4d97dd0e63b28b9148623da59/src/newcharacter.cpp#L1191-L1216)
against the frozen options hash and the prepared configuration.
`CHARACTER_POINT_POOLS=story_teller` supplies only the entry implemented
as `pool_type::FREEFORM`. The same label can also occur on the
profession tab. The earlier [Benchmark](2026-12-27-wilderness-benchmark-1589.md#admission-and-custody)
observed the same points wording and proceeded. Its observation of no
mode switch does not establish an enforced budget.

## The question we froze

The local issue snapshot `review/1625` has SHA-256
`f4d5377ca0f2fb533ab30156ab074d7f80d5c80ccb294d9c44b074a0a1907eab`.
The authorization and manifest bind that digest before dispatch. Take
the first disposition of a previously active in-world item per sitting,
including replacement, removal, parking and abandonment. Break ties by
revision then original order. Require visible resolution of every part
or a grounded explicit revision accounting for what remains. Keep
missing observations unknown and later recovery separate. Two qualifying
decisions were needed. The starting board and sole finish commit have
no items or aim. No first plan, anchor, memory conflict, meaningful
repeat or carried work could be assessed.

## Custody and cost

- Clean `65165fd81ff51fa01138b8473e0e978454e86082`, prepared windowed
  wrapper, live curator, empty continuity, fresh default world. The
  earlier user directory is intact in `.runtime/archive/prior-to-authentic-shelter-1625`.
  Only four pinned configuration files seeded the new one. The runtime
  and adapter inputs matched #1589. Reused that verified bridge and
  native, pipeline, lock and rehearsal checks. No new native build.
- The Pi player used Terra Medium via OpenRouter. The frozen standard
  route listed OpenAI then Azure. All 14 player responses reported
  OpenAI. The curator selected OpenAI Flex with the existing
  escalation. The browser was signed out. The [owner confirmed continuity](../decisions/owner-decisions-archive.md#shelter-workspace)
  with the [inspected workspace](2026-12-26-wilderness-workspace-fees-1595.md).
  Fresh authenticated access, catalog and endpoint comparisons matched
  the reviewed paths, token limits and normal and long prices. No fresh
  dashboard inspection or billing lookup.
- Both lanes shared $30 with $6 protected for finish, enough for two
  $2.74788 holds. The $11 opening forecast left $2 conservative
  headroom. The supervisor had an $11 commitment trigger. The operator
  planned finish at 55 minutes within each 75-minute sitting. The
  player finished first with `cannot_continue`.
- The terminal says `completed` for custody. Quit confirmation 12 has
  unknown delivery. Request 13 collected that operation without a
  retry. The receipt confirms normal native exit zero, input revocation
  and quiescence. All 11 settled operations drained. All ten settled
  inputs have both frames. Save files alone establish no survivor.
- See the #1625 setup row in the [run ledger](../../data/evaluation/runs.jsonl)
  for foreground accounting. Group `review/settled` by lane. Five curator
  requests added $0.026132125, bringing 19 returned charges to
  **$0.066526375**. No missing charge, above-hold diagnostic, active
  hold or unresolved exposure. Revoked at close. No carryover.

## Responsiveness and Watch

There is no playable interval. For a **setup diagnostic only**, take
requests 1–11 from first request start through the last framed tool
return. Exclude the unacknowledged input, its collection and finish.
The [seven measures](2026-12-26-visible-progress-1568.md#recomputing-the-seven-measures)
give 10 completed inputs in 34.265 s (1,050.63/h), 9/10 changed
(no exclusions), zero unchanged runs of three or more (longest one),
zero two-frame loops, one outside-play run (median, p95 and max all
10), zero stall notices and zero mid-window eviction rewrites in 11
requests. Response intervals occupied 23.650 s. All 14 requests had
zero rewrites. The unchanged check of the next option took 3.592 s
through tool return. It tested availability. No gameplay rate follows.

**The first live sample failed.** I used the upstream viewer port from
`watch-start.json` and got HTTP 404 at the root. That sample has no
status or parity result. A separate read on the printed gateway URL at
06:31:40 UTC passed during setup. Probe /2 matched the session, status,
picker, ten intents and empty plan. Claim, manifest digest and commit
match the package. The independent viewer-loss Pause fixture passed.
Neither sample establishes continuous parity or human comprehension.

Recorded Watch at steps 7–11 matched all five source IDs, composited
pixel hashes and empty revision-zero plans. At 11 the first highlighted
card was collection. The two later actions share the frame with an
“on screen” qualifier. The exact #11 card shows the request to quit.
All five exact intents match. Keep that distinction when reading a
terminal frame with unknown delivery.

## Retrospective and reproduction

**Fix the brief and the operator instructions.** #1626 separates the
[ordinary option and build limits](../workflows/campaign-admission.md#binding-the-ordinary-starting-build)
and identifies the [gateway](../operations/campaign-supervision.md#freeze-launch-and-inspect).
On both identical frames the new binding permits proceeding to inspect
the scenario. It gives no permission to select a legacy pool, raise
a stat or start again on Resume. The offline fixture delivered each
profile plus that binding across a context cut with unchanged system
and tool prefixes. Live compliance remains untested. A future approved
start can share creation review, the first disposition, timing and
Watch. No change to memory, input, rendering or routing follows.

The [evidence index](../../data/evidence/index.json) lists
`authentic-shelter-1625-65165fd8-{s01,campaign,review}`. Verify full
hashes. In the session read the manifest, actor trace, source PNGs,
driver, receipt and drain status. In the review use `qualification/`
for the preflight replay of both sealed #1589 sittings (run, lineage,
endurance and eviction), `opening.gate`, both probe directories,
`observed/` for the Core 6 CDDA record and `checks/` for the offline
profile fixtures. To reproduce the timing join use the sealed #1589
`review/cadence.py` with `setup 1 11 7 8 9 10 11`, S pointing to the
sealed session and D to a writable review copy with the record path
in `setup-eval` redirected to that copy. Compare recorded reads with
[the same pixel and exact-card method](2026-12-27-unfinished-goals-after-reload-1622.md)
and inspect every highlighted card at step 11.
