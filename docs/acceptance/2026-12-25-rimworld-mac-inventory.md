---
owner: lead
status: historical
kind: study
date: '2026-12-25'
scope: 'Read-only inventory of one installed Steam Mac build and limits of upstream evidence for #1517'
---

# Can this RimWorld build run beside other Mac work?

## At a glance

**Keep the game-local option. Stop before launch.** The installed game
assembly exactly matches the one upstream examined for Mac mod loading.
The engine is different from the one used for the published window and log
inventory. The first unresolved boundary is where this build writes its
engine log. Cache coverage, Steam synchronization, process continuity and
a way to regain a hidden window also remain open.

The [one-time inspection](../decisions/owner-decisions-archive.md#rimworld-mac-inventory)
ended here. No game files were copied, no assembly loaded, no signing,
profile or permission changed and no game, mod or provider trial run.
The conclusions are static. There is no new qualification.

## What is installed?

The lead read the RimWorld entry at its standard Steam location and the
single associated install root. The table gives the readers and selected
fields. No inventory of other titles, Workshop library, personal saves,
preferences, logs or cloud settings was needed.

| Reader | Result and limit |
| --- | --- |
| Steam manifest for app 294100, fields `buildid`, `BetaKey`, `installdir`, and the game's `Version.txt` | Steam build 26793372, unstable branch, RimWorld 1.7.5014 rev1195. Use the file and hashes below in preference to the generic bundle version 1.0. |
| `plutil -p` on the bundle Info.plist, `uname -m`, `file` and `otool -L` on the named executable | On this arm64 Mac the candidate is `RimWorld.app/Contents/MacOS/RimWorld`, a universal arm64/x86_64 host linked to the system and C++ libraries. The bundled `libhostfxr.dylib` is arm64. The host alone cannot establish the runtime architecture options or whether Steam or a restart replaces the child. |
| `codesign -dvvv` and `codesign -d --entitlements -` on the bundle | Displayed signature is ad hoc, flags `0x2`, no team or runtime flag, no entitlement payload returned. This describes the inspected host, without certifying nested code, injection or launch. |
| Bundle file names and `RimWorld.runtimeconfig.json` | .NET 10 with Waylith runtime, Unity stub redirects, Waylith windowing, Vulkan bindings, MoltenVK, KosmicKrisp and Steam API libraries. No SDL renderer or event dependency on the host link list. Neither renderer choice nor virtual key, pointer or modifier behavior is established. |
| Install root and `Data` directory names | No root `Mods` directory at inspection. Core, Biotech, Royalty, Ideology and Odyssey directories are present. File presence establishes neither entitlement nor active content. No claim about other mod locations. |

One-off `shasum -a 256` on the files in the named bundle's `Contents/MacOS`
produced these identifiers. Recheck identity before relying on evidence
after a Steam update. No full-install fingerprint is implied.

| File | SHA-256 |
| --- | --- |
| RimWorld | `7c8239f5c52ec0945cff834997f91f67fd81192982a44e18ee2ddee48e054cbe` |
| RimWorld.dll | `381bfbb3dacab2fbf58dd4a6155e42cc120e0e80149745670d200223a3fdf92c` |
| Assembly-CSharp.dll | `aed36980a0a6a0469432d2cd062e0917102b0019d07afc832b2c959c362273bb` |
| Waylith.dll | `d5afbc0a4fb098a9f2b8f3aad63a35abe7292aee716faa976130f1ec31b46c99` |
| Waylith.Windowing.dll | `715f7a69ef08650fe2590d46acb70753a950b2561dc1f99de3427351bb4341fe` |

## What transfers from upstream?

Read the pinned [build evidence][build], [launch inventory][launch] and
[screenshot notes][shots] on 25 December. Compare the named assemblies,
not the version string alone.

- **Mod loading is plausible.** The Mac 5014 game assembly hash matches.
  In a Mac APFS clone, the isolated configuration resolved Harmony. A
  separate command-line test loaded the bridge and Multiplayer with a
  local copy of Harmony. The command-line mod list accepted local mods only. A separate, isolated
  `Config/ModsConfig.xml` with package IDs is the more promising route.
  The list can be reset despite a running bridge. Omitting an installed
  expansion from `knownExpansions` can activate it and save the profile.
  A handshake alone cannot establish the actual active set. No use of the
  owner's normal profile or installed mod directory is proposed.
- **Containment is unproven.** The shipped Readme suggests a user-library
  default and a save override. It may predate the engine change.
  Upstream's Mac 4981 inspection reports that
  `-savedatafolder` covers saves, settings and a cache root but leaves the
  engine log elsewhere. Both RimWorld.dll and Waylith.dll hashes differ.
  The reported 5014 log
  observation was on Windows. An option to suppress logging would lose
  evidence and is no proof of a redirect. A save override also cannot
  establish cloud exclusion. [Valve's Steam Cloud overview][cloud] describes
  synchronization of configured files around a session. This game's active
  configuration and the owner's settings remain unknown.
- **Control remains a hypothesis.** Upstream distinguishes rendering under
  `-NoWindow` from graphics-free `-Headless` on the earlier engine. Its
  combined windowless control claim is a user report. The matched assembly
  does not establish this launch mode, fresh frames or a route back to the
  owner's window. The [source audit](../research-game-local-control.md)
  explains why a complete debugging server would change the experiment.

## Smallest next evidence

First seek build-specific evidence for the log and cache destinations from
startup through failure and exit, the mod list and DLC writes, cloud exclusion
and any process replacement. Prefer documented behavior. Any further local
inspection needs separate scope. Without a credible project-local plan for
each write, sufficient evidence and a way back to native human control,
defer. Do not experiment on the ordinary installation or change global
Steam settings.

Only after those questions are resolved and a separate native decision,
use a disposable, isolated profile and one owned windowed process. Prefer
a visible unfocused window if a hidden one cannot be recovered, only
if separately approved. Unfocused play may pause on the earlier engine.
Behavior on this build is unknown. The minimal exercise has independent
questions.

1. From startup through a modal dialog, verify exact child ownership,
   actual mod and expansion set, confined writes, fresh game-only frames
   and [live spectator parity](../contracts/spectator-view.md). Keep typing
   and moving the pointer in an unrelated disposable foreground task.
   Check focus, pointer, input destination and responsiveness without
   collecting the owner's desktop. Stop on interference or a new child.
2. On a visibly paused disposable map, hover, scroll and drag at a known
   scale. Pair each press and release across game updates with actual
   event handoff or sampled state. Observe the designation, advance time
   and inspect its effect separately. Save, leave the map, verify normal
   application exit before cleanup and verify the intended state after
   [clean reload](2026-12-24-reference-closeout-and-checkpoints.md).
3. Use a separate terminal case for each interruption that permanently
   ends automation. Exercise independent Emergency Pause mid-gesture
   and consenting physical takeover. Check native control returns to
   the owner, only synthetic holds are neutralized, and no further
   dispatch occurs. Preserve partial or unknown delivery without replay
   under the [control contract](../contracts/computer-control.md).

This would test mechanics only. [#290](https://github.com/CVX-Hull/enactive/issues/290)
remains independent. No enrollment in gameplay or automatic desktop fallback follows.

[build]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/skills/rimworld-17/references/sources.md#build-5014-mod-list-check
[launch]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/skills/rimworld-17/references/launch-arguments.md
[shots]: https://github.com/pardeike/RimBridgeServer/blob/a62e1f0c698ba13568510da3967f4f3a129d34c1/skills/rimworld-17/references/screenshots.md
[cloud]: https://partner.steamgames.com/doc/features/cloud
