---
owner: lead
status: active
date: '2026-12-24'
review_trigger: A selected build, change of upstream revision or decision on UI-derived observations
scope: 'RimBridgeServer reuse, game-local input, player-visible observations and Mac session custody'
---

# Which parts of RimBridgeServer could support ordinary play?

## At a glance

- **Open question.** Which game-local input and observation mechanisms preserve normal game behavior, reliable evidence and Mac coexistence?
- **Evidence cutoff.** 24 December 2026 for the upstream review. Later Mac follow-ups are dated below.
- **Current rule or evidence.** [Proposed design](design/game-local-control.md) and [CDDA interface evidence](acceptance/2026-12-24-player-interface-observations.md).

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

**Keep the upstream test launcher out of the native proposal.** Even
with a separate profile it can affect the installation and Steam. The
[separate static inspection](acceptance/2026-12-25-rimworld-startup-writes.md)
answers the early logging question for the installed Mac build.
The [installed window study](acceptance/2026-12-25-rimworld-window-and-handoff.md)
goes beyond the public sources below on the size lock, first activation,
background updates and both restart paths.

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
| Restart and stop | The [4981 restart notes][restart] describe a replacement waiting up to 15 seconds for its predecessor. Separately, [Valve's optional restart API][steamrestart] can substitute the library executable. If the file `steam_appid.txt` remains present, Valve says this check returns false even on later launches. The public notes leave the call site open. The installed window study identifies it. [GABS built-in stop][stop] prefers a verified workload PID. If unavailable, stopped or unverifiable, a configured name can cause it to signal every match. The runner specifies `RimWorld`. Its initial process check cannot guarantee ownership later. |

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
  The [Mac 5014 frame paths](acceptance/2026-12-25-rimworld-window-and-handoff.md#what-keeps-working-without-focus)
  separate event handling, rendering and game time. Whether they keep
  working together remains open. A synthetic hold can mask physical
  input even while the pointer on the desktop stays still.

For either mode, only a separately approved native exercise could
demonstrate uninterrupted foreground work, fresh frames, input and
release across updates, independent stop, native takeover and clean
reload. The [design](design/game-local-control.md#decision-and-stopping-point)
separates a possible manual check from later automation tests.

## What would a second environment buy on one Mac?

For [#1526](https://github.com/CVX-Hull/enactive/issues/1526), the owner
[accepts losing existing RimWorld saves](decisions/owner-decisions.md#rimworld-for-the-player).
**Defer guest setup.** A guest would earn its cost by
keeping windows, input and application changes away from other Mac work.
Saving a second personal colony is no longer a reason to build one.

### What the public evidence establishes

Read on 25 December 2026. I rechecked the pinned launch notes, Valve's
Cloud and restart sections and the SteamDB file patterns above. The
[Mac 5014 study](acceptance/2026-12-25-rimworld-startup-writes.md)
is the build-specific source for game paths. No new device observation.

- **Native Mac.** Apple's AppKit references for [activation][activation],
  [new instances][instance] and [arguments][arguments] describe separate
  requests. Activation defaults on. A normal open can reuse a running
  copy. A sandboxed caller's launch arguments can be ignored. A launcher
  can request no activation, but that says nothing about subsequent game
  dialogs or Steam. Apple [warns against PID-only comparisons][pid].
  Opening a bundle does not establish the [owned subprocess](contracts/computer-control.md#computer-operations-and-custody)
  required for automated play.
- **Window mode.** The [earlier engine notes][launch] describe size
  and position, and a compatibility switch that disallows exclusive
  fullscreen. They do not establish a windowed first frame on 5014.
  An app can occupy the screen without exclusive display access. The
  [hidden results](#which-window-could-work) leave physical recovery open.
- **Separate login.** Apple's [Mac guide][switch] documents concurrent
  logins. Its [archived developer guide][sessions] (2013) describes
  processes continuing in a switched-out session without physical
  keyboard or mouse input. This is weak evidence for a current graphics
  workload. It does not demonstrate that this game will keep rendering.
- **macOS guest.** Apple's [WWDC22 virtual Mac demonstration][virtual]
  covers guest storage, Metal, a virtual display, input devices and
  optional shared folders on Apple silicon. That is a plausible way to
  give the game its own foreground. The [guest view][guestview] can forward keyboard
  and mouse events and [some system shortcuts][guestkeys]. Keep host
  shortcuts available and check how the owner enters and leaves the
  guest. Metal support alone does not establish
  that the [game's graphics stack](acceptance/2026-12-25-rimworld-mac-inventory.md#what-is-installed)
  works in a guest or at what speed.

### How the options compare

These are engineering estimates, with no timing or cost measurements.

| Option | What happens to files from startup through exit? | Who gets the screen and controls? | Cost and disposition |
| --- | --- | --- | --- |
| Dedicated native title with a project save folder | Keep saves, profile, selected caches and Enactive evidence local. Ordinary engine logs, legacy cleanup, crash output, other temporary files and installation-relative mod discovery remain possible. Keep file logging enabled. A future input mod needs a named location. | The host runs the game. Prefer a visible unfocused window for direct human return. Steam, alerts, a paused update loop or a process replacement can defeat coexistence. | Lowest additional setup. Deferred after the installed window study. Recheck the binding after game updates. |
| Separate Mac login | A different home separates home-relative logs and preferences. A shared installation still shares mods. Independent game files would require separate provisioning. Check temporary paths and Steam separately. | Switching away removes ordinary human input. Getting back to the game interrupts the owner's session. Background presentation and a cross-session spectator connection are unproven. | Another account, permissions and session management. Poor fit for rapid takeover. |
| Disposable macOS VM without shared host folders | Put the installation, mods, home, temporary storage and diagnostics on guest storage. Retain required evidence outside the disposable image before discarding it. | The game can be foreground inside the guest. Return control via the guest display. A game-local controller must own the exact game there. Owning the VM alone cannot prove game exit or safe input release. | Highest setup, storage, RAM, graphics contention and update burden. No matching graphics evidence yet. |

For all three, the [Steam account can still connect environments][cloud].
Even a clean guest can synchronize title files if the same account and
Cloud are used. Confirm the distribution, client startup, game-specific
sync behavior and possible relaunch before a trial. No change to account
settings or assumption of a separate entitlement. A game copy alone still
uses the same home. A save override, hidden window or late mod alone
cannot provide full isolation.

The alternative setups would need separate permission to create a
login or provision a guest OS image, install the game and mods there,
connect services and sign into Steam. No such setup is proposed now.

For automated play, keep capture and the single input writer inside the
chosen game boundary. Show only that game's pixels and receipts. A VM
would also need a responsive path for the spectator and independent
Emergency Pause across the guest boundary. Losing that path cannot
silently authorize continued input. Test host responsiveness under load
in either case. The [deployment deferral](decisions/owner-decisions.md#defer-rimworld-deployment)
leaves the [conditions for reconsideration](design/game-local-control.md#what-would-decide-feasibility)
open to new evidence.

### Can the virtual GPU run this build?

**Plausible through MoltenVK, unverified at device selection and
presentation.** Public material read on 25 December 2026 for
[#1530](https://github.com/CVX-Hull/enactive/issues/1530) narrows the
question beyond Metal support. I searched for Mac 5014 startup logs,
Waylith driver selection and virtual Mac successes and failures. I found
no matching guest run. No new local observation.

1. **What the game needs.** The [inventory](acceptance/2026-12-25-rimworld-mac-inventory.md#what-is-installed)
   identifies Steam 26793372, unstable 1.7.5014 rev1195. The launcher is
   universal but the bundled .NET host library is arm64. Assess the arm64
   Mac path. Waylith ships with Vulkan bindings and two possible
   translators. The [static 5014 startup analysis](acceptance/2026-12-25-rimworld-window-and-handoff.md)
   shows early GPU preferences, a Vulkan failure path and separate rules
   for presenting a window. Stop at an offer to change to 1.6. Do not accept it. Neither an Intel translation route nor a Linux or Windows
   virtual GPU answers this question.
2. **Which translator?** I read the Waylith headers and GraphicsDevice
   selections in two public, modded M2 Pro logs bracketing that revision.
   [5005.1082 on November 15](https://gist.github.com/HugsLibRecordKeeper/bdf6981b27ba6d374dd5d47e8acfd4d6)
   and [5028.893 on December 13](https://gist.github.com/HugsLibRecordKeeper/391cb6390f9e377a86501bc2e43d1726)
   both report arm64, MoltenVK 1.4.1 and effective Vulkan 1.2.0.
   These support a candidate path, neither a minimum API requirement
   nor the selection, library version or fallback order on 5014.
   [LunarG's KosmicKrisp overview](https://www.lunarg.com/products/kosmickrisp/)
   describes a different Vulkan driver using Metal 4 on Apple silicon
   with macOS 26 or newer. The bundled name establishes no such
   capabilities on the guest device or automatic substitution on failure.
3. **What Metal exposes.** In the [virtual Mac example][virtual], the
   app gets a virtual display and Metal acceleration backed by the host.
   The guest device's features matter. In [MoltenVK 1.4.1 device setup](https://github.com/KhronosGroup/MoltenVK/blob/db445ff2042d9ce348c439ad8451112f354b8d2a/MoltenVK/MoltenVK/GPUObjects/MVKDevice.mm#L2664-L2677)
   the OS, Metal 3 family and argument buffer tier determine whether
   encoders are needed. Below Tier 2 it also [disables Vulkan buffer device address](https://github.com/KhronosGroup/MoltenVK/blob/db445ff2042d9ce348c439ad8451112f354b8d2a/MoltenVK/MoltenVK/GPUObjects/MVKDevice.mm#L3516-L3520).
   These illustrate variation. I found no evidence that 5014 requires
   that extension or that its shaders and descriptor use fit the guest.
4. **Guest results depend on the workload and OS.** In [MoltenVK #2373](https://github.com/KhronosGroup/MoltenVK/issues/2373)
   (October 2024, report, stack and replies), descriptor pool creation
   crashed in an argument encoder on an arm64 Sonoma VM with SDK
   1.3.290.0 and 1.3.293.0. The reporter found no crash with 1.3.283.0
   and [confirmed a workaround](https://github.com/KhronosGroup/MoltenVK/issues/2373#issuecomment-2444958808)
   disabling Metal argument buffers. A [smaller reproduction](https://github.com/KhronosGroup/MoltenVK/issues/2373#issuecomment-2465862518)
   failed on a Sonoma guest but passed on Sequoia guests. It tested
   encoder creation alone. The [Godot 4.8 report](https://github.com/godotengine/godot/issues/126694)
   (December 19, system and reproduction notes) says MoltenVK ran
   in a macOS 27.2 guest on an M1 Max but had rendering problems of its
   own. Its virtual device reported Apple5.
   A fog scene failed on the separate direct Metal path using image atomics.
   Neither report predicts a particular Waylith result.

The missing link is a matching arm64 guest trace identifying the build,
guest OS, virtual device and translator, passing Waylith's device and
presentation queue selection, then showing fresh, correct windowed frames
through actual scene changes. A device list or menu screenshot stops
short. Even a positive trace would reopen only the deployment comparison.

### Can the owner keep working?

The cheapest credible alternative remains the dedicated native visible
window above. It avoids a second OS and display path. The [size lock](acceptance/2026-12-25-rimworld-window-and-handoff.md#what-keeps-the-window-small)
helps the original child but first show asks for activation. Focus loss
can affect text and updates, and occlusion can suppress presentation.
A hidden window has no proven way back. A guest could keep
the game frontmost internally while the host view is covered. Whether it
still supplies current frames and responds promptly is unknown. Budget
for the OS image, game, updates, guest memory and CPU, shared GPU load
and spectator transport. Compare host typing and pointer response under
load alongside input-to-visible-effect delay, frame age and simulation
progress. No resource sizing, latency result or paid product is assumed.

In either case keep synthetic holds inside the game. No desktop injection,
pointer grab, shortcut capture or forwarding unrelated typing. For a
guest, physical return means deliberately entering the [view][guestview],
having real input take precedence and [fence synthetic input](operations/pause-timeout.md)
permanently for that admission, then reliably returning the pointer and
keyboard to host work. Whether simply crossing the view can forward
unintended pointer events or trigger a false takeover remains open. Test that separately from
[Emergency Pause](contracts/computer-control.md#passive-spectator-reads-and-operator-pause).
The owner needs a stop independent of guest focus and the player, including
during a drag or stall. Fence automation permanently, release owned holds
where possible and distinguish a stop request from confirmed cessation.
A lost link leaves delivery uncertain. Suspending the VM proves neither
release nor game exit. Supervised cleanup may end the game, so Pause
cannot promise a playable window or saved progress.

Both options face Steam before the size lock and a possible later engine
restart. Require the original child and window throughout, inside the guest
if used. Stop on replacement, overlap or lost identity. Never follow a name
or assume a new Steam install yields the inventoried branch. Guest storage
can contain the [native writes](acceptance/2026-12-25-rimworld-startup-writes.md)
but offers no account or Cloud separation by itself. Preserve the campaign
and evidence independently of guest disposal. Personal save tolerance
does not cover them or unrelated host work.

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
[activation]: https://developer.apple.com/documentation/appkit/nsworkspace/openconfiguration/activates
[instance]: https://developer.apple.com/documentation/appkit/nsworkspace/openconfiguration/createsnewapplicationinstance
[arguments]: https://developer.apple.com/documentation/appkit/nsworkspace/openconfiguration/arguments
[pid]: https://developer.apple.com/documentation/appkit/nsrunningapplication/processidentifier
[switch]: https://support.apple.com/guide/mac-help/switch-quickly-between-users-mchlp2439/mac
[sessions]: https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPMultipleUsers/Concepts/FastUserSwitching.html
[virtual]: https://developer.apple.com/videos/play/wwdc2022/10002/
[guestview]: https://developer.apple.com/documentation/virtualization/vzvirtualmachineview
[guestkeys]: https://developer.apple.com/documentation/virtualization/vzvirtualmachineview/capturessystemkeys
