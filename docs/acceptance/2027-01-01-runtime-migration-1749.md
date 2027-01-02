---
owner: lead
status: historical
kind: measurement
date: '2027-01-01'
scope: 'Runtime storage migration and offline Willowdale verification (#1749, #143)'
---

# Moving the Willowdale production files

## At a glance

The [delivered episode](2027-01-01-willowdale-sightlines-1749.md) rebuilt
offline with identical movie and master audio bytes after sealing the missing
icon sheet and rebinding the plan to evidence. The migration preserved the
original studies and consolidated working media and check outputs.

## What moved

Starting at `318eeaee`, `.venv/bin/python -B -m tools.evidence verify --full`
passed for the 103 present studies. With no live sessions, under the existing
game lock, a one-time script renamed the state and cache trees on this
volume. It checked relative names and SHA-256 of every regular file and
each symbolic link's literal target before and after each move. That
included 60 files under the user directory, 2,399 archived entries, 5,929
knowledge files, 81 lineage files and 54 spend files. The three private
image-cap replay trees went to `.runtime/state/replays/` separately.
The lock retained its inode. Only after comparing the prepared app did I
regenerate its launch script from `harness.prepared_app.wrapper_source`
and check the executable and user directory. I did not rebuild or launch the game.

## What the working files cost

The [earlier inventory](2027-01-01-day-one-asset-retention-1749.md) measured
the pre-migration layout. For this cutover I first sealed the
[recipe and atlas](../../data/evidence/willowdale-production-inputs-1749.sha256),
then inventoried the remaining production and check trees by relative path
and SHA-256. The [private archive](../../data/evidence/production-working-files-1749.sha256)
stores the path map and one compressed copy per new hash. Names and file
bytes are recoverable. The inventory does not preserve empty directories
or filesystem metadata.

| Where each original resolves | Files | Original bytes |
| --- | ---: | ---: |
| Already sealed, including the atlas | 1,034 | 2,761,501,097 |
| First occurrence in the ZIP | 1,857 | 976,351,794 |
| Another path to a ZIP member | 744 | 228,311,369 |

The ZIP and inventory total 679,044,504 bytes. The recipe adds 637,940
bytes. Subtract both from the three rows for a reduction of 3.06 GiB of
logical payload. Volume free space also depends on concurrent work and
shared filesystem blocks.

Full store verification passed before removing the originals. For each
of the 3,635 paths I checked the original and its mapped destination
against the same digest, covering 2,598 distinct destinations. Removal
stopped at read-only reconstructed mix folders. After restoring owner write
access on four working directories, I verified every destination again
and rechecked each remaining source before unlinking. No sealed directory
permissions changed. Keep all studies referenced by this inventory.

To recover one file in a separate working directory, open
`.runtime/evidence/production-working-files-1749/history/inventory.json`.
Look up the former path relative to `.runtime/`. Its value is a SHA-256
and a locator. For `zip:`, read the suffix as a member of the adjacent
`originals.zip`. Otherwise read the locator below `.runtime/evidence/`.
Verify the bytes against that SHA-256. These are historical inputs only.

## Rebuild the delivery

Run from the main macOS checkout with the local store, project dependencies,
ffmpeg and the system fonts named in the theme. The recipe points to the
sealed script, registry and speech freeze and uses a sibling atlas.
Older study files retain their recorded paths. No speech or review service
is needed.

```sh
py=.venv/bin/python
recipe=.runtime/evidence/willowdale-production-inputs-1749/recipe
"$py" -B -m tools.storage audit
PYTHONPATH=. "$py" -B -m tools.storage run day-one -- "$py" -B "$recipe/rebuild.py"
```

I ran a complete render before retiring the original paths and repeated
it with the command above after both old roots were absent. Both passed
the post-render audit. The first audit recorded the same 25 advisories
as the delivered cut. During the second render, `gc --dry-run` reported
the job active. Success removed its scratch directory. The audio master matched
`467c8c4bc5a61f22802281af0574a7e243452171d7b6548e3f08c12f03bb0fe5`
and the movie matched
`b875d05a9fc3bd8864296673300276a58cfc23e9bd3afe99bec70f8f206c36e6`.
Encoding on another toolchain may differ. This tests reconstruction, without
adding a new viewing verdict.

The main checkout exposes `assets/icons/craft.jpg` below `.runtime/`
for the recipe's `craft_icons_4x4_pixel.jpg`. The selection in
`releases/willowdale/day-one/` is the [sightlines study](../../data/evidence/m20-willowdale-sightlines-1749.sha256)
under `episode/release/`, with `render/episode.mp4` named `episode.mp4`
and `contact.mp4`, `house.mp4`, `car.mp4` and `supper.mp4` alongside it.

I also published the 12 `panels_v2` pictures named in the editorial plan
and the 33 speech WAVs in its freeze under
`.runtime/assets/willowdale/day-one/{illustrations,speech}/`. The plan’s
three foley clips and five ambience files are under
`.runtime/assets/audio/{foley,ambience}/`. These links use each source’s
filename. Together with the atlas and releases, all 59 links resolved to
the intended sealed files and passed digest verification.

## Live state and native paths

The 15 saved lineage heads include 14 checkpoints. Three claims still say
`active`. No live session directory was present to supply a Resume
predecessor. I left the heads and claims untouched. This preserves the
original records and does not demonstrate Resume, clear a claim or rebind
a sealed campaign to a new target.

A review found that the previously compiled adapter from `678d4765` still
named the old app path in its Mach-O runpath. Its three files and the old
game build manifest whose temporary workspace was absent are preserved
under `.runtime/state/archive/builds-before-storage-migration/`. A future game
build needs fresh extraction. The installed game binary stayed in place
inside its relocated app. The generated wrapper and windowed setting matched.

At clean commit `6ec71ebe` (tree `c322938b00182b36ea5eeaddfbceeb22c8d62315`),
I ran the [adapter build](../setup.md) using the relocated app resources
and the full commit as the build directory name. Both binaries’ Mach-O
runpaths pointed to those resources. The [native receipts](../../data/evidence/runtime-storage-adapter-1749.sha256)
include the build commands, input and output hashes, and the three passing
fixture checks. To repeat each check with that build and a fresh output
path, set `check` to `native`, `lock` or `pipeline`.

```sh
build=.runtime/cache/computer-builds/6ec71ebec6a9bbe0c9cd60386cf699a8b67abdf4
resources=.runtime/cache/Cataclysm.app/Contents/Resources
.venv/bin/python -B -m "tests.computer_${check}_check" \
  --fixture "$build/fixture" --library "$build/bridge.dylib" \
  --resources "$resources" --output ".runtime/ephemeral/checks/adapter-$check"
```

The independent SDL fixture exercised the mechanical adapter, lock lifetime
and production pipeline. It did not launch CDDA, reload a real save or
establish new gameplay acceptance.
