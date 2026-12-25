---
owner: lead
status: historical
kind: study
date: '2026-12-25'
scope: 'Windowed startup, focus, background updates and Steam handoff on one Mac build for #1528'
---

# Can RimWorld keep a window beside other Mac work?

## At a glance

**Defer a native test on the working desktop.** Mac 1.7.5014 rev1195 has
a stronger way to request a window than the public notes suggested. A
valid size argument locks ordinary mode changes. But the game asks for
activation on first show. The Steam restart check precedes
the lock, though the installed App ID file makes a direct launch
plausible. Hiding the window leaves no proven way to regain control.

A menu visit with the owner idle could tolerate initial activation. It
would say little about a colony running alongside work. If Steam did
replace the process, the successor's arguments and window mode would be
uncertain before the owner could intervene. Reconsider
[an isolated guest](../design/game-local-control.md#decision-and-stopping-point)
before proposing a launch. A guest would still need windowed operation,
exact game ownership and a working renderer.

## Scope and method

The lead spent the [one-time approval](../decisions/owner-decisions-archive.md#rimworld-window-and-handoff)
on static reading only ($0). The local version and repeated SHA-256
checks matched the [inventory](2026-12-25-rimworld-mac-inventory.md#what-is-installed)
and [startup study](2026-12-25-rimworld-startup-writes.md#scope-and-method).
A temporary .NET 10 SDK 10.0.404 reader with no external packages used
`PEReader` and metadata to follow managed calls, offsets and branch targets.
No assembly was loaded for execution or copied. No personal settings,
logs, saves, Workshop data or account state were opened. No native library
behavior, actual focus, process, frame, network effect or file change was
observed. This study grants no further access.

References below use hexadecimal MethodDef rows, then hexadecimal
instruction offsets after a plus sign. R means RimWorld, W Waylith,
M Waylith.Windowing, A Assembly-CSharp and U UnityStubs. The reference
sweep also covered Waylith.UnityCompat. These locations apply to this
build only. Indirect calls and native behavior can change the outcome.

## How early can Steam intervene?

1. **Before display arguments.** After logger setup, R004c `Program.Main`
   at +45 constructs `ConfigDependentCommandLine`. Despite the name,
   R0040 +6 calls A3b0e `SteamManager.InitIfNeeded` without a settings check.
   Unless already initialized, it reaches the Steam restart check with
   the invalid App ID sentinel (+30) before ordinary initialization (+64).
   No concrete title ID is passed here. The result with that sentinel
   cannot be inferred from the generic API description alone.
   A true result or the handled library-load failure requests quit.
   A false result leads to initialization, with a warning and return on
   failure or Workshop and Steam Deck initialization on success.
2. **A quit request can return.** U05e8 `Application.Quit` checks permission
   to quit and can return at +38 without forwarding the request if there
   is no current runtime. The traced runtime creation is later, in R0021
   +22 and U0048 +3A. A0ec7 +5D can repeat the restart
   check if initialization has not succeeded. Do not assume a relaunch
   promptly removes the original.
3. **The file matters.** The name `steam_appid.txt` was present beside
   the executable. Its contents were outside scope.
   [Valve](https://partner.steamgames.com/doc/api/steam_api#SteamAPI_RestartAppIfNecessary)
   documents a false restart result when the file is present and a possible
   client start and library launch otherwise. Its [initialization guidance](https://partner.steamgames.com/doc/api/steam_api#SteamAPI_Init)
   describes working-directory lookup. A direct child with that directory
   is the strongest candidate. A filename alone does not establish lookup,
   successful initialization, or which executable and arguments would
   survive a handoff.

## What keeps the window small?

**Before showing it.** R004c +1A8–1B7 restricts exclusive fullscreen by
default. This leaves borderless fullscreen available. The early preference
reads at +231–24B select GPU information. W00be +11 applies engine switches.
W194d, W215b and W194f select the first matching argument and parse a
comma-separated integer pair. With a valid `WindowSize`, W1950 +1B4–1DB
sets the initial size and locks it. `WindowPos` separately locks position
(+1E1–20D). W015a starts in windowed mode. W00ab creates the window
with geometry and resizing disabled when size is locked. On the ordinary
path without placement or fullscreen options, M07b4 and M1895 +23E–25E
supply no fullscreen request. An unspecified position can also permit
Mac frame autosave (M2be0 +36A–3C1).

**At show.** W00c1 starts the host before subsequent frame updates.
W00c3 runs the initializer first. R0021 restores saved position through
R0080 and W0157, subject to the position lock, and sets up the entry
scene. On the visible graphics path W00c3 starts the render thread,
shows the window (+A5), then applies any pending mode (+B2). W00d7
queues pre-show requests. Show order alone cannot establish the first
presented frame.

**When the game applies preferences.** Entry startup (A0ece, A0ec6,
A0ec7) calls A39ae to load and adjust preferences. On the main thread
A39bc applies background behavior and monitor choice. A zero dimension
takes the native-resolution path, which requests fullscreen through
Abd2e and Abd26. Otherwise A3995 selects windowed, ordinary fullscreen
or exclusive. U1374, U1376 and U137d–137e route changes through W0158–0159,
which return early under the size lock. A0ec8 +85–9A reapplies preferences
once after frame three when startup work permits. The A39bd constructor leaves
dimensions and background execution at zero and false. If XML loading
and compatibility handling preserve those defaults, a fresh profile
requests native fullscreen and a visible game can idle after focus loss.
An explicit background preference in a future project profile could
address that idle condition. It cannot guarantee fresh frames.

**Limits.** The modified-key toggle in W07ad +4F goes through W00c4
+1CE–1E8 directly to W00d7, bypassing the lock. W00b5 also reflects
native window state. Neither native restoration nor a replacement's
first frame is established.

## Who gets focus and how could the owner take over?

- M2bfc `MacOSWindow.ShowCore` requests activation on first non-popup
  show (+5F). M2a9d +16 initially asks to
  [activate ignoring other apps](https://developer.apple.com/documentation/appkit/nsapplication/activate%28ignoringotherapps%3A%29).
  The normal unminimized path also requests
  [key and front ordering](https://developer.apple.com/documentation/appkit/nswindow/makekeyandorderfront%28_%3A%29)
  at +F0. Later inactive requests can ask for attention. A launcher's
  background preference cannot cancel these calls. The OS outcome is open.
- For a visible game the owner could select the same window, restore
  it if minimized, confirm input and exit through the game. M2c04–2c05
  provide restore and focus operations. Actual return remains untested.
  `NoWindow` skips show while keeping the render path, distinct from
  headless operation (W1950, W00c1, W00c3). On focus gain M2c72 can
  even order a live hidden window back out (M2c76). No reliable way
  to reveal that window for physical takeover was established.
- On failure W00be +13C and W1879–187a can show a blocking alert through
  W187f and M17aa +FF, or offer to open a report folder. R004c +201–206
  supplies the fallback. A qualifying Vulkan failure can query Steam
  for an older branch and offer a switch to 1.6. Applying it requires
  an affirmative response (R0050–0052).
  The external crash helper R0043 and driver advisory W11c1 both return
  early outside Windows. Suppressing the crash dialog would still leave
  ordinary activation and Steam.

## What keeps working without focus?

| Layer | Evidence and limit |
| --- | --- |
| Events | M2a8c runs the application event loop. M2c72 handles focus, held keys and pointer state. W07a3, W07a6, W07aa–07ab and W07ad–07ae handle focus, pointer and keys. W00c4 invokes pre-poll work before checking focus. R0026 calls R0067, which requires focus to activate text input. Event handling does not prove delivery to a background game or isolation of other apps' input. |
| Frame updates | W00c4 +1F3–2C3 idles before game update when unfocused, background execution is off and the window is not hidden. W015a starts with background execution on. A0ec6 temporarily requests it while loading. A39bc can reapply the configured value through U05e4 and U005e. A39bd has no explicit enable for that field. The effective preference is unknown. |
| Game time | W00c4 +5E8 can invoke the R0021 update callback R025e, which dispatches input and updates the runtime (U004e). A0ed2 can skip play during long events or after root destruction. A0dd8 reaches A0e9b, where pause and timing still govern ticks. |
| Pixels | M2c74 reports occlusion. M19b7 normally needs a nonzero, unoccluded surface to present. W00c4 +35C–3A4 also allows an explicit redraw with a usable surface. It can update and then skip rendering (+611). A covered game could advance without fresh pictures. |

These distinctions explain why the [earlier hidden-window results](../research-game-local-control.md#which-window-could-work)
cannot establish ordinary unfocused play on this build.

## Can one child be followed through exit?

A3b0f pumps Steam callbacks when initialized. Normal shutdown can reach
A3b10 through A0eca or the R002c +86 shutdown registration, U0052,
W00d1 and R002d. R004c +271 exits after the engine returns.

A separate restart path exists even if Steam keeps the original process.
Changed-mod and GPU callbacks (Af3fa, A14dca) can reach A37e0, which
requests restart before shutdown. After platform return W00be +B5 can
launch a replacement (W0182–0183) with the process path, working directory,
forwarded arguments and a predecessor PID. W0181 waits up to 15 seconds
and can proceed on timeout. Overlap is possible. No restart was observed.

Only an original, directly owned child with uninterrupted window identity
would meet the [custody requirement](../contracts/computer-control.md#computer-operations-and-custody).
A replacement, second window of uncertain ownership or unexplained exit
would end the attempt. Never adopt a process by name or treat a
predecessor's exit as clean game shutdown. The owner would need to
resolve any unowned window manually. Stopping then cannot undo an
earlier interruption. No attended test is proposed.
