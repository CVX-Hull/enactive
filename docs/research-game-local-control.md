---
owner: lead
status: active
date: '2026-12-25'
review_trigger: A selected build, change of upstream revision or decision on UI-derived observations
---

# Which parts of RimBridgeServer could support ordinary play?

**Study its in-game input mechanics first. Keep Enactive's own controller.**
The most promising reuse is a narrow subset of the pointer and event work.
A wrapper that hid most tools would still run patches and startup code inside
the game. Even some tools described as clicks change what the UI does.
The [design](design/game-local-control.md) separates those choices.

## Evidence and limits

Read on 24 December 2026. This is a static review of
[RimBridgeServer at a62e1f0c](https://github.com/pardeike/RimBridgeServer/tree/a62e1f0c698ba13568510da3967f4f3a129d34c1)
(23 December commit). Links below pin that revision. I read relevant source
paths and upstream notes. I did not inspect a local game, execute upstream
code, test dependencies or verify a distribution. [Ludeon's release](https://ludeon.com/blog/2026/12/update-1-7-is-out-now/)
describes the switch to Waylith. A [public Mac startup log](https://gist.github.com/HugsLibRecordKeeper/31bfed54ad2cfaa052f772203870e291)
shows its Mac window backend and MoltenVK on one modded installation.
Unity-named compatibility types in the mod do not establish an SDL path.

- **Inspected upstream.** The [launch inventory][launch] for 1.7.4981
  distinguishes `-NoWindow`, which retains rendering and bypasses ordinary
  unfocused pause, from `-Headless`, which lacks an ordinary framebuffer.
  [Screenshot notes][shots] describe capture including dialogs. A hidden
  window still consumes graphics resources. No evidence here establishes
  continuous fresh frames, input exclusivity or takeover on the owner's Mac.
  In the inspected Mac build the save directory override leaves the engine
  log outside that directory. The inventory establishes no log redirect.
  `-NoFileLog` disables the engine log and sacrifices that evidence.
  Treat log containment as unresolved until the selected build supports an
  owned location or a verified way to disable it with sufficient evidence.
- **Run upstream.** The [source notes][sources] describe Mac mod loading on
  1.7.5014. Configuration can be read or changed before a command-line list
  applies. A bad folder identifier led to a reset. The reported run with
  a log left in the default folder was on Windows.
- **Reported to upstream.** The same notes attribute combined windowless
  input and capture to a user report. A successful load establishes much
  less than a reliable session. See the build comparison below.

## Can the upstream launch run beside other Mac work?

**Defer a native proposal.** A separate save folder is useful, but the
test launcher can still affect the installation and Steam. The first
question is whether the Mac engine can send its first log write,
rotation and failure output to an owned directory. A negative answer
would rule out the proposed launch with file logging intact.

On 25 December 2026 I checked the [Mac inventory](acceptance/2026-12-25-rimworld-mac-inventory.md)
against the sources below. This was a public text review only. For
RimBridgeServer I read the launch notes and proof runner at the December
23 revision. I also read selected launch, Steam and stop paths in
[GABS at aac5e66c](https://github.com/pardeike/GABS/tree/aac5e66ce1240dc4d470770578ae945b894086cd)
(November 29). The two source snapshots describe a possible combination.
They do not identify the binaries used for earlier tests.

### What can change outside a disposable profile?

| Boundary | Evidence and remaining uncertainty |
| --- | --- |
| Logs and caches | The [October 17 Mac 4981 inspection][roots] separates the save, cache and log roots. The override covers saves and the shader cache. The log resolver ignores it. Startup may rotate an existing log before a mod can intervene. [Cold boot][launch] can bypass shader cache reads. Neither establishes where all writes go. Suppressing the file log loses evidence. The documented external crash helper is Windows-specific. I found no matching Mac 5014 account of log, cache and failure paths through exit. |
| Profile, mods and expansions | The [November 22 Mac 5014 check][sources] matches the game assembly. A missing known expansion was activated and persisted. A bad mod entry caused a profile reset. The comparison of unchanged default settings files was on Windows. The [proof runner][proof] creates separate preferences and mod configuration while staging files under the installation's `BridgeTools` and `Mods` and expecting Workshop Harmony. Cleanup after stopping cannot make those writes project-local. |
| Steam client and bundle | The runner selects `SteamManaged`. On [Mac startup][macstart], a [readiness check][ready] can [open Steam][open]. Before spawning the resolved executable the [controller][controller] calls [EnsureAppIDFile][appid]. For a [Mac bundle][bundle] that can write `Contents/MacOS/steam_appid.txt` when absent or blank. A matching ID is left alone and a conflicting nonempty ID fails. Both the installed file's state and cleanup after exit are unknown. |
| Cloud | [SteamDB's public app metadata][ufs] shows recursive save and scenario patterns (`*.rws`, `*.rsc`) and a Mac override under `~/Library/Application Support/RimWorld`. Avoid nesting a trial there. [Valve's Auto-Cloud documentation][cloud] explains why a separate directory elsewhere still leaves a question. The client can synchronize the ordinary tree at launch and exit independently of game code. App metadata cannot establish the owner's settings, branch behavior or exclusion of other cloud writes. |
| Restart and stop | The [4981 restart notes][restart] describe a replacement waiting up to 15 seconds for its predecessor. Separately, [Valve's optional restart API][steamrestart] can substitute the library executable. If the file `steam_appid.txt` remains present, Valve says this check returns false even on later launches. No evidence here establishes whether Mac 5014 invokes that API. [GABS built-in stop][stop] prefers a verified workload PID. If unavailable, stopped or unverifiable, a configured name can cause it to signal every match. The runner specifies `RimWorld`. Its initial process check cannot guarantee ownership later. |

Replacing the launcher still leaves **where to load a mod**. On 5014
[the command-line list][launch] accepts local Mods entries only. A
separate configuration can select Workshop packages but still depends
on installed content. The [Mac report][sources] mentions an APFS clone
for the configuration test. It does not establish an independent launch
from a project-owned copy or a way to load our own code entirely from
a project directory.

### Which window could work?

The [October 17 Mac 4981 results][hidden] show changing pixels under
hidden rendering. Graphics-free headless mode timed out on capture despite a
readiness signal. After reload, simulated Space failed to unpause in
the hidden test. The [runner][space] records the result without
requiring success. That result cannot distinguish key delivery, game
state or timing.

- **Hidden rendering** avoids a visible game surface. The [4981 code
  inspection][launch] indicates a bypass of the usual focus pause.
  The runner steps the simulation explicitly during its reload check.
  That does not demonstrate autonomous progress while unfocused.
  No verified path here reveals that same window for human takeover.
  A hidden game also says nothing about
  focus changes from Steam or an error dialog.
- **Visible and unfocused** gives the owner a window to return to.
  [Bridge startup][startup] requests background execution under GABS.
  I found no matching evidence that Mac 5014 keeps polling, rendering
  and advancing when intended. A synthetic hold can mask physical
  input even while the pointer on the desktop stays still.

For either mode, only a separately approved native exercise could
demonstrate uninterrupted foreground work, fresh frames, input and
release across updates, independent stop, native takeover and clean
reload. The [inventory](acceptance/2026-12-25-rimworld-mac-inventory.md#smallest-next-evidence)
defines that scope. No local check or launch followed this review.

## Reuse at the level of individual operations

| Component read | Useful mechanism | Reason to adapt or exclude |
| --- | --- | --- |
| [Pointer][pointer] and [Waylith conversion][mouse] | A scoped virtual position, paired with held and edge button state. Temporarily set the GUI backend's mouse field and restore it. | It uses reflected internals. A synthetic state can mask another physical button. Clearing a hover cannot guarantee priority for a human. Check event and polled positions against actual returned pixels at each scale. |
| [Synthetic keys][keys] and [map gestures][map] | Deliver ordinary down, drag and up phases across updates. Exercise root input, dialogs and text entry separately. | The surface-specific route chooses the recipient. The map route projects cell centers and can remove an open menu. Take screen positions only. An order should be allowed to miss. |
| [Workbench controls][controls] and [activation patch][patch] | Study how rendered controls and their rectangles are associated. | A postfix can turn a false result into a press. [Layout targets][layout] can include scrolled-out content. A visibility flag alone cannot prove occlusion, clipping or same-frame correspondence. Reject direct activation and privileged reads. |
| [Screenshot path][capture] | Use the ordinary rendered view with overlays as the reference. Consider [clip arithmetic][clip] only after checking origin and scale. | Capture can collect target metadata, delete an existing same-name file, request a non-Steam screenshot and poll for nonzero length. This is insufficient for exact frame identity, complete decoding, safe storage or event ordering. Avoid target-guided crops and camera changes. |
| [Dispatcher][dispatch] | Keep UI work on the game thread and bound the work queued. | A caller may time out after work starts. Cancellation of pending work and proof of no input differ. Never retry a gesture on a timeout. |
| [Constructor][ctor], [startup][startup] and [project][build] | Reuse the build and initialization observations when estimating integration cost. | Startup applies patches. A managed launch can set background execution and a tick overlay. Keep the server, discovery, extensions, logs, debug actions, scripts, state queries, exact stepping and direct save/load outside the binding. |

The [event injector][inject] substitutes GUI events as well as pointer state.
A field write alone cannot establish that a game input pass occurred.
The [completion logic][complete] can finish on an open menu. A success
message from that path cannot establish that every intended event reached
the input loop.

The upstream [license file][lic] names MIT and specifies notice retention.
Before any code adoption, compare maintaining a small attributed subset
with implementing the needed event behavior directly. Inventory the exact
references, patches, transitive dependencies, notices and update burden
separately. The project references game-specific assemblies, Harmony and
other packages. This review grants no redistribution or integration decision.
Prefer a clean implementation if useful mechanics cannot be separated from
game decisions, startup mutations or unstable private fields. Recheck on an
engine update. Enactive would own any adopted adaptation.

## What the interface experiments tell us

Read on 24 December 2026. These are research leads. The reported magnitudes
do not predict CDDA or RimWorld performance.

- [LiveCraft v1, 30 November 2026, sections 4.2–4.3 and Figure 7](https://arxiv.org/html/2611.40397v1).
  Under the turn-based clock in Minecraft, adding explicit state to images
  improved all four systems' stage means by 2.3–17.4 points. Replacing
  actions while retaining screenshots cost one system 5.8 points and helped
  the other three by 0.2–8.8. The state included position and inventory.
  This supports separating perception from action in a comparison. It
  supplies no estimate for a visible-only reader.
- [GameWorld v1, 8 April 2026, interface definitions and action atomicity](https://arxiv.org/html/2604.07429v1).
  Deterministic translations into low-level events can keep a single
  interaction distinct from a chain of decisions. The browser benchmark
  compares different model/interface pairings. A translator may still
  choose a target that the player would have had to discover.
- [UI-Zoomer v1, 15 April 2026, abstract only](https://arxiv.org/abs/2604.14113v1).
  Selective magnification is a competing approach for dense screens.
  Its confidence mechanism uses multiple candidates and token-level
  signals. A simple crop does not reproduce those results. Test whether
  existing source recall or magnification suffices before adding extraction.

## When should the player decline a target?

These abstracts were read on 25 December 2026 for the
[CDDA comparison](design/cdda-interface-comparison.md). They motivate
separate failure cases. None measures an Enactive player.

- [ClickWise, 8 December revision](https://arxiv.org/abs/2612.11116v2)
  distinguishes absent targets from blocked or disabled ones. Record what
  the pixels establish and allow an unknown effect even for a legible row.
- [Confidently Wrong, 4 December](https://arxiv.org/abs/2612.07265)
  reports that plausible incorrect clicks can fool verifiers. Include a
  changed view where the old point still lies on a real control.
- [IGG, 23 October](https://arxiv.org/abs/2610.32536) treats finding a
  target through interaction separately from locating it in a static
  view. A frame pair cannot measure the cost of discovering the second view.

[Research index](research.md) · [Local observations](acceptance/2026-12-24-player-interface-observations.md)

[launch]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/skills/rimworld-17/references/launch-arguments.md
[shots]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/skills/rimworld-17/references/screenshots.md
[sources]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/skills/rimworld-17/references/sources.md#build-5014-mod-list-check
[pointer]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Source/RimBridgeVirtualPointer.cs#L393-L422
[mouse]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Source/WaylithPhysicalMouse.cs#L8-L58
[keys]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Source/RimWorldSyntheticInput.cs#L6-L36
[map]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Source/RimBridgeMapClickInjector.cs#L395-L417
[controls]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Source/RimBridgeUiWorkbench.cs#L1731-L1750
[patch]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Source/RimBridgeUiWorkbench.cs#L3194-L3199
[layout]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/docs/tool-reference.md#rimworldget_ui_layout
[capture]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Source/ViewCapabilityModule.cs#L654-L843
[clip]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Source/RimBridgeServer.Core/ScreenshotClipMath.cs
[dispatch]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Source/RimBridgeRuntime.cs#L150-L271
[ctor]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Source/Mod.cs#L8-L25
[startup]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Source/RimBridgeStartup.cs#L88-L160
[build]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Source/RimBridgeServer.csproj
[lic]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/LICENSE
[inject]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Source/RimBridgeMapClickInjector.cs#L191-L300
[complete]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Source/RimBridgeMapClickInjector.cs#L315-L355
[proof]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Tests/RimBridgeServer.LiveSmoke/WaylithProof.cs#L72-L115
[hidden]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/skills/rimworld-17/references/autonomous-development.md#repeat-the-proofs
[space]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/Tests/RimBridgeServer.LiveSmoke/WaylithProof.cs#L119-L136
[restart]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/skills/rimworld-17/references/launch-arguments.md#L67-L71
[ready]: https://github.com/pardeike/GABS/blob/aac5e66ce1240dc4d470770578ae945b894086cd/internal/steam/readiness.go#L176-L222
[open]: https://github.com/pardeike/GABS/blob/aac5e66ce1240dc4d470770578ae945b894086cd/internal/steam/steam.go#L573-L579
[controller]: https://github.com/pardeike/GABS/blob/aac5e66ce1240dc4d470770578ae945b894086cd/internal/process/controller.go#L171-L202
[appid]: https://github.com/pardeike/GABS/blob/aac5e66ce1240dc4d470770578ae945b894086cd/internal/steam/steam.go#L166-L188
[bundle]: https://github.com/pardeike/GABS/blob/aac5e66ce1240dc4d470770578ae945b894086cd/internal/steam/steam.go#L387-L436
[stop]: https://github.com/pardeike/GABS/blob/aac5e66ce1240dc4d470770578ae945b894086cd/internal/process/stop_gate.go#L600-L665
[ufs]: https://steamdb.info/app/294100/ufs/
[cloud]: https://partner.steamgames.com/doc/features/cloud
[steamrestart]: https://partner.steamgames.com/doc/api/steam_api#SteamAPI_RestartAppIfNecessary
[roots]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/skills/rimworld-17/references/engine-features.md#L129-L146
[macstart]: https://github.com/pardeike/GABS/blob/aac5e66ce1240dc4d470770578ae945b894086cd/internal/lifecycle/start.go#L301-L354
