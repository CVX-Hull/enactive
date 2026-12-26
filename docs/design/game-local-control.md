---
owner: lead
status: proposed
review_trigger: A title or build is selected, the observation boundary changes, or a player aid has comparative evidence
scope: 'Game-local input, player-visible observations, assistance and controller boundaries'
---

# Game-local control and optional assistance

## At a glance

**Can a capable player manage a colony while the owner keeps working on
the same Mac?** Defer both a shared-desktop RimWorld launch and guest setup.
The virtual GPU remains an open question for Mac 5014.
Keep CDDA's working SDL route.
Choose how to deliver input separately from how to help the player read
a screen. A mod could support ordinary play without a single colony command.

The [owner direction](../decisions/owner-decisions.md#game-local-control-and-assistance)
puts desktop control last. This proposal selects no game for deployment.
It changes neither [current responsibilities](../architecture.md#scope-and-responsibilities)
nor [ADR 006](../decisions/006-computer-control-boundary.md). The earlier
[shortlist](second-game-feasibility.md) compared different technical risks.
RimWorld now offers a concrete [game-local candidate](../research-game-local-control.md)
and a test of decisions across people and time. Cohabiting with other Mac
work and handling a pointer are the decisive uncertainties.

## What varies by game?

Keep one player and one authorized input path. At preparation, select one
binding for a specific build. A binding is the game's launch procedure,
capture and input implementation and declared capabilities. A separate
choice specifies which optional readings the player can request.
Freeze both choices for comparison. An unavailable gesture stays unavailable.
Never switch to desktop control in response to a failed operation.

| Responsibility | CDDA | RimWorld proposal |
| --- | --- | --- |
| Launch and lifetime | Prepared project wrapper and owned user directory | Identify the exact child, distribution, window behavior, approved mod source, settings and write locations. Refuse unclear ownership. |
| Pixels and ordinary input | SDL renderer, events and queried pointer state | Rendered game view including dialogs. Use game-local virtual keys and pointer state. Preserve ordinary misses, disabled buttons and unexpected menus. |
| Optional player aid | Find a row and its displayed binding in an eligible image | Read a Work table cell with its visible row and column headings. Return ambiguity when either heading is unclear. |
| Memory | A binding learned in a particular configuration may change. | A remembered name or row position may refer to the wrong person after sorting, absence or death. |
| Evaluation | Existing single-survivor interpretation | Verify colony continuity separately from each person, using observed changes and unresolved identities. A founder-only trial cannot establish roster transfer. |

Keep session ownership, the serialized writer, original receipts,
revocation, limits, player planning, retrieval, curator, spectator and
evidence rules shared. The [launch code](../../harness/computer/launch.py)
currently selects injected SDL transport. Separate that choice when the
second backend actually needs it. Keep title-specific setup outside the
computer package and game interpretation in the player. Do not generalize
a survivor into a compulsory universal entity or add a plugin service.
The [existing coupling inventory](../architecture.md#game-family-portability)
shows why swapping transport alone cannot qualify another game.

## What help should the player get?

| Option | Example | Disposition |
| --- | --- | --- |
| Ordinary controls | Move, hover, scroll or drag between player-chosen image points | First resolve demonstrated input gaps. Keep a held gesture bounded in one operation. |
| Visual reading | Magnify a region or associate visible text with a row on a returned image | First assistance candidate. Use a read-only operation in the playing system, independently removable. |
| Widget metadata | Return the label and bounds recorded by the game as it drew a widget | Research separately. Same visible outcome does not establish equal information. Requires an explicit observation decision before use. |
| Direct orders or inspection | Query every pawn, set a priority, force a button to accept or pause until a raid | Exclude. These give access or decisions beyond basic control. A title with only a semantic interface would require a new owner decision. |

A **visible** reading covers what is actually legible in the given frame.
Content a player could find by opening a panel, scrolling or hovering
requires that interaction first. Exclude clipped text completion, underlying
modal content, invisible enabled flags, hidden tooltips, object IDs and
off-screen rows. Before considering a widget reader, compare its output
against simultaneous pixels with overlays, truncation, duplicate labels,
localization, UI scaling and changed sort order. If correspondence is
uncertain, omit the reading. Preserve raw access even on an unfamiliar screen.

## What one decision would feel like

1. The player opens the Work tab and sees the returned image. It chooses
   whether to inspect further. A reader could take that issued source and
   a region or visible label. Return a small set of literal matches, their
   original image rectangles and header associations. Distinguish no visible
   match, competing matches, unreadable pixels and an unavailable source.
   No widget handles, recommended action or second full-screen image by default.
2. Suppose two rows read “Alex”. Keep both candidates. The player can
   inspect the portraits, change the view or abandon the choice. It decides
   which person should cook and whether to change anything. A reader error
   never blocks Escape. [Earlier CDDA evidence](../acceptance/2026-10-22-independent-seven-day-sixth-attempt.md)
   explains the risk of giving a menu interpreter control over input.
3. The player uses ordinary coordinates on its chosen view. A changed
   panel can invalidate its interpretation even with identical geometry.
   Refresh if in doubt. A click receipt establishes delivery only. Inspect
   the displayed priority, then separately look for work after advancing
   time. The player decides when to use simulation pause.
4. In CDDA, a [repeated sleep-key search](../acceptance/2026-12-24-player-interface-observations.md#a-lookup-that-recurred)
   suggests a cheaper first comparison. Retrieve the earlier displayed
   answer with existing source recall. A reader cannot see a binding
   absent from the current list. Neither recall nor a reader should choose
   whether to sleep or save.

Use existing [source eligibility](../contracts/player-ports.md#mcp-projection-and-envelopes).
A historical read grants no new click authority. A crop retains its parent
and transform. Coordinates always refer to that full image. Treat all
recognized text as untrusted game content under the
[LLM surface contract](../contracts/llm-surfaces.md). Preserve the source,
method, limitations and actual reading the player saw. Carry forward cited,
revisable lessons with game, version and lineage scope. Never promote a
transient rectangle or a guessed identity into a durable command.

Pay for help only when requested. Try recall and scoped magnification
before a text reader. One extra model round trip can erase the value of a
correct reading. Avoid per-turn extraction, a large command catalogue and
a second deciding agent. Batch predictable events. Split at a consequential
choice or a surprising view. Keep emergency and routine paths free of a
mandatory helper. The [player guide](../player-guide.md) already describes
batching and recovery. This is a proposed interaction, not a live tool.

## What must remain true during use?

| Situation | Required distinction for a viable candidate |
| --- | --- |
| A paused colony looks unchanged | Distinguish unchanged content from stale capture. Associate actual pixels, geometry and presentation time with each returned source. No hidden game clock. |
| The game stops polling during a gesture | For the proposed backend, count each event only at handoff to a real game input pass, or a polled state only when sampled. Pair press and release in their observed order across updates. A queued request or field assignment alone cannot establish delivery. Preserve a known incomplete sequence as partial and unresolved handoff as unknown. Neither proves a game effect. |
| A press reaches the game before cancellation | Preserve partial or unknown delivery, neutralize only owned presses and collect the original operation without replay. A completed input with unclear game effect instead calls for visible inspection. |
| The owner types in another app | No focus theft, desktop pointer motion, interception of unrelated input or routing to another window. Test startup, dialogs, drags, focus changes and exit. A separate computer is outside this proposal. |
| The owner wants control back | Independent Emergency Pause permanently fences automation. Require a demonstrated way to regain the actual game window and controls. A hidden session without that path cannot qualify. A visible unfocused alternative would need approval and evidence that the game keeps polling and advancing when intended. |
| The player leaves the map | Distinguish save, menu, normal application exit, owned cleanup and verified reload. Emergency Pause is no checkpoint. Keep the [closeout and budget findings](../acceptance/2026-12-24-reference-closeout-and-checkpoints.md) intact. |
| An aid is unavailable | Keep raw control and uncertainty visible. Preserve the original frame alongside any annotation in the trace and spectator. A viewer failure has no effect on custody. |

A future change would migrate affected native delivery, store, tool
declarations, player projection, host, journal, curator, evaluation and
both [spectator surfaces](../contracts/spectator-view.md) together, including
fixtures and startup parity. Preserve the [current control guarantees](../contracts/computer-control.md).
No compatibility aliases, parallel writers, alternate live schemas or
silent downgrade. A narrower experiment can remain an isolated prototype.

## How would we know it helped?

Compare ordinary views, reading help alone, gesture help alone and both
on tasks possible in all conditions. Report unsupported gestures separately.
Keep the deciding model, settings, difficulty and resources comparable.
Use retained examples for development, then fresh or held-out lineages for
claims. Freeze the question, primary measure, error costs and decision rule
before evaluation under the [evidence standard](../standards/evidence.md).
Include incorrect or missing readings and an unfamiliar screen. Measure
whether the player notices and recovers without coaching.

Separate correct localization, event delivery, successful game effects
and strategic progress. Include failed attempts, context cost, helper
delay, high-percentile time to useful action, time paused, simulation
progress and human interventions. A faster wrong order loses. Prefer no
aid if recall suffices, cost outweighs useful progress or recovery suffers.
A later comparison with competent humans needs comparable UI, objectives
and time conditions. Keep assisted results separate from the
[unassisted goal](../decisions/owner-decisions.md#seven-day-campaign-without-engineering-help).

The [campaign setup decision](../decisions/owner-decisions.md#expiring-campaign-setting)
is independent of the interface. The [design rationale](campaign-start-choices.md)
explains why later direction and binding challenges remain deferred.

## Decision and stopping point

**[Defer guest setup and native launch on the working Mac](../decisions/owner-decisions.md#defer-rimworld-deployment).**
The
[window and handoff study](../acceptance/2026-12-25-rimworld-window-and-handoff.md)
found a plausible windowed start for the original process. The game
itself requests activation. A Steam relaunch could lose both the window
arguments and control of the child. Hidden operation leaves the owner
without a proven way back into the game.

The [owner accepts losing existing RimWorld saves](../decisions/owner-decisions.md#rimworld-for-the-player).
We can stop designing around a second personal save history. That
concession does not make loss of the player's active campaign a success.
Preserve checkpoint, reload, failure and evidence requirements. Keep
unrelated applications, files and account settings outside the trial.

For any later native proposal, use a fresh project profile for
reproducibility. The [Mac 5014 inspection](../acceptance/2026-12-25-rimworld-startup-writes.md)
identifies effects outside it. Account for log rotation, old-log cleanup,
crash and temporary files, mod directory creation and potential profile
or expansion changes. Before running, scope any exception to the
[project-local rule](../charter.md#constraints-assumptions-and-decisions)
to the named title paths and trial. Ask specifically about native profile
and log effects, creation of the installation's `Mods` directory, Steam
client startup and possible Cloud synchronization. Keep app bundle edits
such as adding `steam_appid.txt`, Steam settings changes and mod installation
out of the initial proposal. Each would need separate permission. Require
exact process ownership and avoid the [upstream launcher's name fallback](../research-game-local-control.md#what-can-change-outside-a-disposable-profile).

### What would decide feasibility?

1. **Wait for [matching guest graphics evidence](../research-game-local-control.md#can-the-virtual-gpu-run-this-build).**
   MoltenVK is plausible on arm64. Other games and nearby RimWorld
   revisions leave this build's device selection and presentation open.
   Keep setup deferred unless a matching report shows changing windowed
   scenes. Even then, decide only whether isolation merits the cost of
   a separately scoped proposal. A failure rules out that configuration.
   Revisit native use if build-specific evidence
   shows direct startup preserves the original child and window arguments,
   and either activation can be avoided or the owner accepts a dedicated
   startup interval. A matching App ID file alone cannot prove this.
2. **Only with a credible route and separate approval**, start with one
   attended, unmodified windowed session and no model or bridge. Observe
   focus and process identity from startup through normal exit. Switch deliberately
   to ordinary manual play, then work in a disposable
   foreground task while the colony runs. Check focus, pointer, input
   destination, host responsiveness and visible progress. Return to
   the same window and exit normally. Stop on interference, uncertain
   ownership or unexpected writes. Do not chase a replacement process.
3. **Only a later input study** could establish game-local key and pointer
   delivery, fresh frames, spectator parity, Pause during a hold, physical
   takeover and clean save, exit and reload. A stationary image or a failed
   background run needs diagnosis before deciding that a mod or VM helps.

The remaining steps are possibilities only. No inspection, launch, installation,
external contact or spend is granted. The [CDDA comparison](cdda-interface-comparison.md)
remains independent. Desktop control stays a last resort.
