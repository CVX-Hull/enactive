---
owner: lead
status: historical
kind: study
date: '2026-12-25'
scope: 'Static inspection of logging, cache selection and mod loading on one Mac build for #1525'
---

# What can RimWorld change before a player mod takes control?

## At a glance

**Defer a launch against the ordinary installation.** On Mac 1.7.5014
rev1195, changing the save folder leaves early log rotation in the user's
Library. Even with file logging disabled, another startup routine can
delete two old Unity logs. Crash reports also have a separate write path.
Scanning installed mods can create a missing
`Mods` directory beside the game. A mod that loads later cannot protect
the owner from those earlier operations.

The [public comparison for #1522](../research-game-local-control.md#can-the-upstream-launch-run-beside-other-mac-work)
left Mac 5014 log placement open. The installed build confirms that
the early log resolver ignores the save override, as on Mac 4981.

These are possible effects read from code. No game code ran, no log or
preference was opened and no presence, deletion or success is inferred.
The [one-time approval](../decisions/owner-decisions-archive.md#rimworld-startup-writes)
is spent.

## Scope and method

The version and SHA-256 digests of `RimWorld.dll`, `Waylith.dll` and
`Assembly-CSharp.dll` matched the [inventory](2026-12-25-rimworld-mac-inventory.md#what-is-installed).
Two additional assemblies were checked for the path handoff.

| File | SHA-256 |
| --- | --- |
| UnityStubs.dll | `c41dd32121542064cc73a56316eb0e6fd34958082a08e333db28ee9bf6d3b7f2` |
| Waylith.UnityCompat.dll | `c9d236c888b78ab500c476b2c12039f1e16edb491273af765e7839bf39842023` |

The lead used a temporary .NET 10 SDK 10.0.404 reader built without
external packages. It opened the files read-only with `PEReader`,
resolved metadata references with `MetadataReader` and followed managed
instruction operands, branch targets and exception regions. It used no
assembly loading, game copies or runtime probes. A separate digest pass
agreed on all five files. No personal profile, Workshop, cloud or save
inspection. No persistent reader or extracted game code.

To check the reasoning on an authorized build, start at the named
methods below. Numbers in parentheses are the final four hexadecimal
digits of MethodDef tokens beginning `0600` on this build. Offsets are
hexadecimal bytes from the start of the named method's instructions.
These locations support checking the branches without relying on a
string match. Actual dispatch, native libraries, indirect calls, paths
after filesystem resolution and write permissions remain unverified.

## What happens to the logs?

1. **Early setup.** In RimWorld, `Program.Main` (004C) initializes logging
   at 2F. It sets the file logger's disabled flag from `-NoFileLog` at 9E,
   resolves the early root at A3 and requests the directory at A8. This
   precedes passing `Bootstrap.Initialize` to the engine at 25A–26B.
   `ResolveEarlyLogRoot` (0031) delegates to `ResolveLogDataRoot` (0032).
   Its Mac branch uses the user profile and
   `Library/Application Support/Ludeon Studios/RimWorld by Ludeon Studios`.
   The save override is absent from that branch.
2. **Rotation.** In Waylith, `FileLog.SetDirectory` (06CD) returns if
   disabled, started or shut down. Otherwise `StartLocked` (06D3) can
   create `Logs`. If `Player.log` exists, it deletes an existing
   `Player-prev.log` and moves the current log there before opening
   a new one (2A–4F). Failure can disable logging and report to standard
   error (06DE). Previous file operations need not be undone.
3. **Independent cleanup.** In RimWorld, `Bootstrap.Initialize` (0021)
   calls `ConfigureRuntime` (002C) at 3C. Immediately after configuring
   paths, offset FD calls `DeleteOldUnityLogs` (002F). On Mac it checks
   the same two filenames in a **different directory** under the user
   profile, `Library/Logs/Ludeon Studios/RimWorld by Ludeon Studios`.
   It attempts deletion of each existing file (BB–C4) and catches errors.
   Neither the call nor the cleanup checks the file logging flag.
4. **Failure and exit.** Waylith's engine error path (00BE at CC) and
   unhandled exception path (18EE at 5A) can request a crash report.
   `CrashReporter` (1884, 1885, 1887) can create a `Crashes` directory
   and write a report using the runtime log root, the logger's started
   root when the former is null, or the app base if the result is blank.
   This is independent of the Windows helper in the [public study](../research-game-local-control.md#what-can-change-outside-a-disposable-profile).
   After path configuration the runtime log root uses the Mac location
   in step 1. Its value during earlier failures and the actual destination
   of any report are unverified. The inspected report routines have no
   file-log disabled check. Suppressing the dialog does not redirect them.

Engine disposal (00CF) and a registered process exit callback (1C6F)
call `FileLog.Shutdown` (06D2), which attempts to flush and close a writer.
If logging never started and queued messages remain, it can instead
start a file via the runtime log path or app base (06DC, 06D2 at 30–35).
That branch has no fresh disabled check. Ordinary writes (06CE) do check
the flag. Whether a backlog exists with suppression is unknown. The
independent cleanup already rules out relying on suppression alone.

## What follows the save override?

For a nonblank `-savedatafolder`, RimWorld's
`ResolveCacheRootOverride` (002E) normalizes the cache path.
`ConfigureRuntime` (002C at DD–F8) supplies distinct paths through
UnityStubs `UnityRuntime.ConfigurePaths` (004A) to Waylith
`WaylithRuntime.ConfigurePaths` (0268). The last argument selects cache
storage, falling back to the persistent root. The separate Mac persistent
root (RimWorld 0030) is `Library/Application Support/ludeon.rimworld`
under the user profile. The log root is supplied separately again.

| Consumer | Path and possible effects |
| --- | --- |
| Game profile | Assembly-CSharp `GenFilePaths` (3820, 3825, 3840, 3830) can create the chosen save and configuration folders and addresses `Config/ModsConfig.xml` there. RimWorld `EarlyPrefs` (0046) also consults the save argument. |
| Shaders and layouts | RimWorld 002C at 102–12F chooses `ShaderCache` under the override or persistent root for a non-editor run. Waylith 0E63, 0E7D, 0E83 and 0EF8 cover cache setup, compiled entries, writes and layouts. |
| Device, mesh and texture | Waylith 07CE, 173E and 0BD5 derive `HardwareProfile`, `MeshCache` and `TextureCache` from cache data. The texture path can fall back to the system temporary directory. The texture sweep (07FF) can record installation information and delete entries. Waylith cache writes (021C) use a temporary file and move. |
| Audio and bundles | UnityStubs 01E6 and 0205 use cache data with a persistent fallback. Audio initialization can create a folder. Bundle storage (0208) can sweep temporary files and calls File.Move at 8A. |
| Temporary files | RimWorld 002C at ED passes the system temporary directory independently. Assembly-CSharp 3837 uses UnityStubs 05DF for the temporary path. A save override alone cannot guarantee that all temporary writes stay inside it. |

Waylith also defines `PlatformPaths.DeleteMovedCaches` (0261). A search
for direct calls across the five assemblies found none. Its presence
does not establish that startup removes old caches.

## Where does a mod come from?

On the traced Mac path, RimWorld 002C derives the game root by going up
three levels from the executable directory and appends `RimWorld_Data`.
With a current runtime, UnityStubs 05D4 and 0069 expose the data path
copied by Assembly-CSharp `UnityData.CopyUnityData` (065A). Without that
value the getter can use the working directory. The following tokens
are in Assembly-CSharp.

- `ModLister` initialization (1989) calls `RebuildModList` (198B).
  It scans official content, local mods and subscribed Workshop items.
  `GenFilePaths` (3824, 3823, 3849) constructs `Data` and `Mods` beside
  the runtime data directory in non-editor mode. Offset 3A of 3849
  attempts to create a missing directory. The previous inventory found
  no root `Mods` directory. Its presence was not checked again.
- `ModsConfig` initialization (1A0C) reads configuration at 73. A new
  expansion can be activated and recorded (2B8–2D6). Reset or save can
  occur at 46D or 477, before parsing and applying the command-line list
  at 47E–486. Reset (1A11) calls save. The save guard (1A20) for a
  command-line list applies once that flag is set.
- `ApplyCommandLineModList` (1A0E at A8–10F) looks up installed entries
  and filters the requested additions to local mod sources. The list
  chooses among discovered packages. It supplies no separate directory.
  `LoadedModManager` (191B, 191C) constructs content packs using resolved
  roots. `ModContentPack` (196F, 1975) handles load folders and file
  discovery. `ModAssemblyHandler.ReloadAll` (1943) enumerates assembly
  candidates and calls the assembly loader at 69.

The [upstream Mac 5014 observations](2026-12-25-rimworld-mac-inventory.md#what-transfers-from-upstream)
support the configuration risks. No project-owned external mod root
emerged from these paths. This is a bounded finding about the inspected
loader. It does not rule out another deployment or a future supported
interface.
