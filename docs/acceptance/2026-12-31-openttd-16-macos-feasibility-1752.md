---
owner: lead
status: historical
kind: study
date: '2026-12-31'
scope: 'Read-only static, renderer, input-primitive, and custody feasibility check of official macOS OpenTTD 16.0 (#1752, #191)'
---

# Can official macOS OpenTTD 16.0 run as a second target under Enactive?

## At a glance

**Recommendation: `PREREQUISITE` (No-Go on the official Cocoa binary as-is; conditional Go only after explicit owner approval to resolve four prerequisites).**

Official macOS OpenTTD `16.0` (universal `x86_64` + `arm64`, released `2026-12-19T12:22:00Z`, downloaded project-locally into `.runtime/downloads/`, zero global install, zero launches, `$0.00` API spend) **clears signing and injection-entitlement custody, and isolates configured write paths and filtered searches (subject to OpenTTD's upstream `DetermineBasePaths()` Atari install-path read in Application Support before `-X` runs)**, yet **cannot attach to the current SDL-based native bridge (`harness/computer/native/bridge.mm`)** because it links pure Cocoa/AppKit/OpenGL (`cocoa-opengl`, `cocoa`, `dedicated`, `null`) with zero SDL symbols.

Four concrete prerequisites block a live `#191` integration trial (in order):

1. **Non-SDL renderer & event bridge:** Either build OpenTTD from source project-locally against SDL2 (if macOS SDL video driver builds cleanly; official release README lists SDL for Linux and Cocoa for macOS) OR add a Cocoa/OpenGL capture and `NSEvent` input adapter inside `harness/computer/native/` (zero game semantics under `ADR 006`).
2. **Free base graphics set:** The official macOS bundle ships no usable graphics set (`original_dos` and `original_windows` report `5 missing files`); project-local OpenGFX (and optionally `NoSound` / `NoMusic` flags) is required before any windowed launch.
3. **Input-primitive expansion (`docs/contracts/computer-control.md`):** `harness/computer/protocol.py` supports unmodified left/right clicks, basic keys (`CTRL`/`ALT`/`SHIFT` modifiers), text, and wait — lacking pointer **hover**, **scroll-wheel**, **click-and-drag** (track/road laying, terraforming, window resizing/panning), and **modified clicks** (Ctrl/Shift clone/shared orders).
4. **Repository coupling cleanup:** Decouple hardcoded CDDA paths/wrappers in `harness/prepared_app.py`, `tools/setup.py`, and `tools/prepare_game.py`; register a second binding in `harness/evaluation/registry.py`; and generalize survivor-centric assumptions in `harness/evaluation/core/` (`lineage.py`, `metrics.py`, `survival.py`, `live_timeline.py`, `records.py` — `same_identity`, `deaths`, `vitals`, `game_day_seconds`).

RimWorld deployment remains deferred under [`#defer-rimworld-deployment`](../decisions/owner-decisions.md#defer-rimworld-deployment).

## Artifact identity and custody inspection

Downloaded exclusively into `.runtime/downloads/` (no `/Applications` install, no DMG mount, no host-environment changes):

| Field | Verified value |
| --- | --- |
| Source URL | `https://cdn.openttd.org/openttd-releases/16.0/openttd-16.0-macos-universal.zip` |
| Official checksum URL | `https://cdn.openttd.org/openttd-releases/16.0/openttd-16.0-macos-universal.zip.sha256sum` |
| Archive size | `16,171,587` bytes (`15M` zip; `47M` extracted `OpenTTD.app`) |
| Archive SHA-256 | `214bf240a501008261d76172aabfbadff2b766635a5b114ed5646d2309a02d40` (exact match with upstream `.sha256sum`) |
| Executable | `.runtime/downloads/openttd-16.0/OpenTTD.app/Contents/MacOS/openttd` (`32,692,688` bytes) |
| Executable SHA-256 | `ef3a19e3c1db0a8470d1a60d7368f606b15adc5060c26166c7d264a43dbc69e5` |
| Bundle ID & version | `org.openttd.openttd` (`16.0`, `LSMinimumSystemVersion: 10.13.0`, `NSHighResolutionCapable: True`) |
| Architectures (`file` / `lipo`) | Mach-O universal binary: `x86_64` and `arm64` |
| Code signature (`codesign -dvvv`) | `Developer ID Application: OpenTTD Distribution Ltd (475CDUM4UL)`, Hardened Runtime (`flags=0x10000(runtime)`), stapled notarization ticket, CDHash `8fc8cf2099e4632d3409c4ec1b344e5023d025ab` |
| Hardened Runtime entitlements (`codesign -d --entitlements -`) | `com.apple.security.cs.allow-dyld-environment-variables = true`, `com.apple.security.cs.disable-library-validation = true` |

**Custody verdict:** **Compatible with `DYLD_INSERT_LIBRARIES` injection policy** (unlike hardened apps that omit these entitlements). Configured write paths and filtered game-data searches isolate project-locally via `-c config_file -x -X -QQ -S NoSound -M NoMusic`, with one upstream startup exception: OpenTTD `16.0` reads the Atari install-path file from macOS Application Support in `DetermineBasePaths()` (`src/fileio.cpp:877-935`) before `-X` filters game-data search paths. Still unverified dynamically: whether injection actually survives macOS launch, window focus suppression (no `SDL_MAC_BACKGROUND_APP` equivalent verified), exact child-process absence, and normal exit behavior.

## Renderer, libraries, and CLI flags (`-h` only, zero GUI launch)

- **Linked frameworks (`otool -L`, both `x86_64` and `arm64`):** `CoreFoundation`, `OpenGL`, `AudioToolbox`, `AudioUnit`, `Cocoa`, `QuartzCore`, `AppKit`, `ApplicationServices`, `CoreGraphics`, `CoreText`, `Foundation`, plus system `libcurl.4.dylib`, `libiconv.2.dylib`, `libc++.1.dylib`, `libSystem.B.dylib`, `libobjc.A.dylib`. **Zero SDL framework/dylib links.**
- **Key symbols (`nm -u`):** `_OBJC_CLASS_$_CAOpenGLLayer`, `_OBJC_CLASS_$_NSApplication`, `_OBJC_CLASS_$_NSWindow`, `_CGDisplayCopyDisplayMode`, `_CGDisplayModeGetRefreshRate`, `_CGDisplayModeRelease`.
- **Built-in drivers (`openttd -h`):**
  - Video: `cocoa-opengl`, `cocoa`, `dedicated`, `null` (**no `sdl`**)
  - Sound: `cocoa`, `null` (bundled sets: `NoSound`; `original_dos` unusable: 1 missing file)
  - Music: `cocoa`, `extmidi`, `null` (bundled sets: `NoMusic`; `original_tto`/`original_dos`/`original_windows` unusable)
  - Blitters: `32bpp-anim`, `32bpp-optimized`, `32bpp-simple`, `40bpp-anim`, `8bpp-optimized`, `8bpp-simple`, `null`
- **Isolation & reproducibility CLI flags (`openttd -h`):**
  - `-c config_file`: alternate config instead of `openttd.cfg`
  - `-x`: never save configuration changes to disk
  - `-X`: do not use global folders to search for files (note `docs/directory_structure.md` also documents macOS default `~/Documents/OpenTTD`, `/Library/Application Support/OpenTTD`, and Atari TTD detection — `-X` suppresses global game-data searches, though `DetermineBasePaths()` in `src/fileio.cpp:877-935` still attempts the Atari install-path read in Application Support before `-X` filters search paths)
  - `-g [savegame|scenario|heightmap]` + `-G seed` + `-t year` + `-r res`: deterministic startup, seeded map, explicit window resolution
  - `-I graphics_set -S NoSound -M NoMusic -QQ`: explicit base sets, disable NewGRF scanning/loading
  - `-q savegame`: inspect savegame metadata and exit (`docs/savegame_format.md` confirms outer container `OTTD`/`OTTN`/`OTTZ`/`OTTX` + version header; upstream `README.md` commits to backward savegame loading, except for corrupted saves)
- **Bundled pause/save strings:** `Commands::Pause`, `CmdPause`, `construction.command_pause_level`, `WID_TN_PAUSE`, `WID_GO_AUTOSAVE_DROPDOWN`, `hotkeys.cfg`, `save/autosave/`. Official bundled `README.md` §1.3 explicitly confirms supported platforms are Linux (SDL), macOS (universal, Cocoa), and Windows (Win32 GDI / OpenGL).

## Gap inventory against Enactive contracts and code

| Surface | Already game-agnostic | Exact gap for OpenTTD `16.0` |
| --- | --- | --- |
| `harness/computer/launch.py` & `native/bridge.mm` | `0` CDDA hits; `DYLD_INSERT_LIBRARIES` launcher matches OpenTTD entitlements; socket/lock/custody/Pause/staging-log design is game-neutral | `bridge.mm` hooks `SDL_RenderPresent`, `SDL_GetRendererOutputSize`, `SDL_CreateRGBSurfaceWithFormatFrom`, `IMG_SavePNG_RW`, `SDL_PollEvent`, `SDL_Event` (`SDL_KEYDOWN`/`TEXTINPUT`/`MOUSEMOTION`/`MOUSEBUTTONDOWN`). Zero match with Cocoa/AppKit/`CAOpenGLLayer`. |
| `docs/contracts/computer-control.md` & `harness/computer/protocol.py` | Basic `key` (printable ASCII + named keys + `CTRL`/`ALT`/`SHIFT` modifiers), `text`, `click` (`left`/`right` unmodified), `wait`, geometry validation, Pause, custody | Missing pointer **hover** (tooltips/station catchment), **scroll** (zoom/lists), **drag** (tracks/roads/signals/terraforming/window pan), and **modified clicks** (Ctrl/Shift orders & station joins). Note: `click` does not currently carry `modifiers` (unlike `key`). |
| `harness/prepared_app.py`, `tools/setup.py`, `tools/prepare_game.py` | Shared `game_lock()` and pinned SHA-256 download/extract/manifest helpers | Hardcoded `.runtime/Cataclysm.app/Contents/Resources/cataclysm-tiles`, `--userdir`, `SDL_MAC_BACKGROUND_APP=1`, `SDL_WINDOW_NO_ACTIVATION_WHEN_SHOWN=1`, FreeType `install_name_tool` fixup, `cdda-player-build-` / `.cdda-player-owner`. |
| `harness/evaluation/registry.py` | Registry abstraction exists (`load_binding(name)`) | `BINDINGS` contains only `'cdda': ('harness.evaluation.cdda', 'CddaBinding')`. |
| `harness/evaluation/core/` (`lineage.py`, `metrics.py`, `survival.py`, `live_timeline.py`, `records.py`) | Core reader/writer plumbing, `continuity` gap math, `publication_carry`, `knowledge_carry`, `long_activity` | Single-survivor framing (`same_identity`, `deaths`, `vitals`, `survival.game_hours`, `game_day_seconds` single-day vital check). OpenTTD has multi-company/vehicle/route continuity, cashflow/profit/cargo delivery metrics, calendar dates, and pause-level rules (`command_pause_level`). |
| `tools/story_video/` & spectator | Game-neutral layout/timeline/binding architecture | CDDA-specific icon atlas/map drawers live in binding; OpenTTD would need its own binding and evaluation projections. |

## What was not checked (unknowns)

- No GUI window was launched (`-h` only); runtime `DYLD_INSERT_LIBRARIES` survival, unfocused rendering/background pause behavior, Cocoa window capture geometry (`NSHighResolutionCapable` Retina 2× scaling), and normal exit code are **unverified**.
- No OpenGFX download or OpenTTD source build was attempted (outside `#1752`'s `$0` read-only archive scope).
- No live check of whether OpenTTD's upstream CMake supports an SDL2 macOS backend without modifying upstream code.

## Decision needed to go further

Keep `#191` implementation parked unless the owner authorizes a separate Milestone with explicit scope for: (1) choosing **Cocoa/OpenGL bridge backend** vs. **project-local SDL2 OpenTTD source build**, (2) **project-local OpenGFX download**, (3) extending `computer-request/4` for `hover`/`scroll`/`drag`/modified-click (or testing keyboard-heavy UI limits first), and (4) decoupling `prepared_app.py`, `registry.py`, and `lineage.py`.
