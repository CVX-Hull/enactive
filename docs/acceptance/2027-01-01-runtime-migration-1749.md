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
and check the executable and user directory. No native rebuild or game
session was part of this measurement.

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
