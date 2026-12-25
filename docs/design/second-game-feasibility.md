---
owner: lead
status: historical
date: '2026-12-24'
scope: 'Offline comparison before the owner prioritized game-local control research'
---

# Which second game should Enactive investigate first?

## At a glance

This records the original comparison. The [new direction](../decisions/owner-decisions.md#game-local-control-and-assistance)
puts [game-local RimWorld research](game-local-control.md) first. The Unity
assumption below predates verification of the Waylith transition.

**Original recommendation for a read-only check — OpenTTD.** Managing several
routes without a protagonist would expose assumptions about a single survivor
and a single active goal. Source availability makes the first technical
question unusually tractable. The main risk is that the Mac build uses Cocoa
and the existing bridge depends on specific SDL calls. Even a compatible
renderer would leave input gaps.

The smallest [owner decision](https://github.com/CVX-Hull/enactive/issues/191)
is whether to allow inspection of **one owner-identified OpenTTD build** for
$0, without launching it. If none is available, defer. No title has been
selected. This proposal grants no installation, build, gameplay or spending.

## What would change the recommendation

This comparison for [#1510](https://github.com/CVX-Hull/enactive/issues/1510)
uses the host and control evidence in the [18 December shortlist, section 4(c)](../acceptance/2026-12-18-post-1424-milestone-frontier-recheck-1456.md).
Those are the support claims at that review date. Ownership, local availability,
host compatibility, isolated windowed launch, capture and safe exit are
unverified for every candidate. The last column gives questions to test,
not claims about save modes.

| Candidate and contrast | Prior Mac evidence and likely obstacle | What the player must be able to do at a checkpoint |
| --- | --- | --- |
| **OpenTTD** — concurrent routes and companies | Open source, official Intel and Apple Silicon builds, configurable settings file. Cocoa may bypass SDL. F1/Pause, track dragging and modified clicks exceed the port. | Find a reachable pause, establish which orders are legal while paused, save the intended network and distinguish leaving the map from quitting. Check whether the same routes and dates return. |
| **Stellaris** — empire and fleets | Commercial Mac listing. Space and ordinary clicks fit best, hover and zoom do not. Signed process ownership and any launcher remain open. | Use pause to queue orders. Check the selected mode's manual save restrictions, autosave age and whether the owned game exits independently of its launcher. |
| **RimWorld** — many colonists, loss of one need not end play | Direct DRM-free Mac distribution reported. Unity capture, zone dragging, scroll and hover unresolved. Character survival still dominates. | Check orders and saving during event pauses, whether the mode constrains reload, and continuity of the colony across losses. |
| **Oxygen Not Included** — linked heat, gas and work systems | Mac store listing. Wrapper custody, digging and piping gestures, overlay keys and tooltips are obstacles. | Verify a stable pause through planning and saving. Check how far simulation and pending work roll back on reload. |
| **Songs of Syx** — population and civic systems | Intel Mac listing, translation and Java/OpenGL path uncertain. Painting, hover and scrolling exceed current input. | Establish pause behavior first, then test save opportunities and how to recognize the same city and projects after restart. |

Prefer Stellaris if minimizing new gestures becomes decisive **and** independent
custody evidence exists. RimWorld offers a stronger test of subject turnover
but a weaker break from character survival. The other two add input and
runtime uncertainty without a clearer first test of non-character continuity.
The prior synthetic rail story supplies no native evidence.

## How the two offline decisions constrain a trial

The [closeout and checkpoint study](../acceptance/2026-12-24-reference-closeout-and-checkpoints.md)
supports a continuous sitting for endurance. For a portability claim about
persistence, plan one early, deliberate clean reload. Add a second only to
test repeated continuity. A manual save within play need not end a sitting.
An autosave can be stale. Neither substitutes for normal application exit,
verified custody, checkpoint identity and visible continuity after reload.
A failed closeout can lock the lineage even with funds left. CDDA's unresolved
player choice at the title screen makes reliance on wording alone risky.

At the study reserve, $30 and $60 **forecasts** need ceilings of $62.50 and
$122.50. Equal actual sittings of those sizes would need about $92.48 and
$182.48 for one Resume or $122.45 and $242.45 for two under the study's
illustrative reserve balances. A $30 or $60 **total ceiling** instead leaves
roughly $9 or $19 for a first sitting if a second must be affordable, before
allowing slack. None is a candidate price or authorization. Re-estimate both
lanes, held amounts, time to a safe save, drain, expiry and disk growth for
the actual route. If the world advances during inference or saving is
restricted, begin earlier or defer the reload claim. No host rule should
decide what a safe game position looks like.

## Smallest feasibility check and where to stop

1. **Only with permission**, inspect the named build's architecture, launcher,
   linked renderer and input libraries, signature, hardened runtime and
   entitlements relevant to the [launcher's](../../harness/computer/launch.py)
   `DYLD_INSERT_LIBRARIES` path. Compare its documented options
   for isolated settings, saves and windowed use. Return build identity,
   supporting observations and unknowns. Stop after that inventory. Absence,
   unclear isolation, a protected launch path or incompatible graphics calls
   are reasons to report a blocker. Do not alter signing, protections or
   configuration, search other titles or obtain another build. Expect a
   Cocoa-only path to rule out this bridge for that binary. That leaves open
   a separate decision about reviewing the source for macOS SDL build options
   versus investigating Stellaris. Even a plausible match cannot show that
   injection survives launch.
2. **A separate later decision** would cover design discovery and any bounded
   native exercise. A library name cannot show that the
   [bridge](../../harness/computer/native/bridge.mm) sees `SDL_RenderPresent`
   and `SDL_PollEvent`. A future windowed check would need owned process and
   user directory, current pixels and scaled geometry, one writer, a visible
   effect from ordinary input, exact collection, revocation and normal exit.
   Stop on ambiguous ownership, input uncertainty, unexpected writes or
   failure to fence. Preserve unknown delivery without replay. Never use
   Emergency Pause as a resumable checkpoint.
3. **Qualification remains separate.** Keep real game interpretation in the
   player and game-specific evaluation behind the [binding registry](../../harness/evaluation/registry.py).
   The [current port](../../harness/computer/protocol.py) has basic keys,
   text and unmodified left/right clicks, without hover, scroll or drag.
   Test whether the visible UI suffices before proposing extensions.
   The [survivor-based evaluator and panels](../architecture.md#game-family-portability)
   and [one active item among six](../../tools/player_host/working-state.mjs)
   warrant scrutiny if multiple routes compete. No privileged state, new
   adapter or change to [#177's No-Go](https://github.com/CVX-Hull/enactive/issues/177)
   follows from this comparison.

[Attended checks #290](https://github.com/CVX-Hull/enactive/issues/290) remain
independent. Reuse matching CDDA pipeline, lock and rehearsal evidence for
the shared paths only. Coordinate scaled pointer checks, Unicode/IME,
deletion and human takeover in a consented window. CDDA evidence cannot
certify another renderer or its widgets.

For [#164](https://github.com/CVX-Hull/enactive/issues/164), reuse the
[Reference measures](../acceptance/2026-12-24-reference-campaign-1461.md#reference-cadence-for-164)
where definitions transfer. Separate foreground latency and useful visible
orders per wall hour from background animation, simulation time while waiting
and time paused. For [#143](https://github.com/CVX-Hull/enactive/issues/143)
first ask whether stills and event receipts preserve causal order across
routes. Consider separate read-only capture only for demonstrated gaps.
The CDDA video result does not qualify another game or reopen video UI work.
