---
owner: lead
status: historical
kind: measurement
date: '2027-01-01'
scope: 'Local storage and asset dependencies after Willowdale Day One (#1749, #143)'
---

# What a Day One replay needs to keep

## At a glance

A 454,481-byte icon sheet outside the evidence store matters more to
replay than hundreds of megabytes of repeated media inside it. The
[delivered movie](2027-01-01-willowdale-sightlines-1749.md) plays on
its own. Rebuilding the pictures depends on assets outside the delivery
pack. None of the four working directories checked below was a complete
duplicate. This measurement moved or removed no assets.

## What occupies space

At `7ece5caa`, the [index](../../data/evidence/index.json) listed
103 present studies. `.venv/bin/python -B -m tools.evidence verify --full`
passed. One-off Python scripts measured the main checkout on 1 January
before the documentation commit. Sizes use 1 MiB = 1,048,576 bytes.
For each row below, sum
regular file sizes in the named scope and count each SHA-256 only once
to get the distinct bytes. The last column is total minus distinct.
The scopes overlap. Repeated content does not establish that separate
disk blocks are allocated or that any file may be removed.

| Scope | Files | Distinct hashes | Total MiB | Repeated MiB |
| --- | ---: | ---: | ---: | ---: |
| All present studies | 34,559 | 30,902 | 14,036.66 | 1,653.69 |
| Nine present studies starting with `m20-willowdale-` | 2,643 | 1,797 | 8,682.59 | 1,270.63 |
| [Three complete cuts](../../data/evidence/m20-willowdale-sightlines-1749.sha256) | 710 | 412 | 1,905.79 | 474.80 |

Applying the same hash grouping to WAV files alone gave 373.47 MiB of
repeated audio inside the three-cut study.
The earlier two cuts also contained 226.35 MiB of excerpts alongside
their full movies. I summed the sizes of `contact.mp4`, `house.mp4`,
`car.mp4` and `supper.mp4` directly under `comparison/release/` and
`firelight/release/`, excluding the review windows.
The excerpts are different encodes. These figures
describe different kinds of overlap and should not be added together.
The study preserves all three movies and the corresponding
reviews, including the reasons for the later edits.

## Working copies

I compared regular files under the main checkout’s two working roots
with the union of all present manifest hashes. I skipped links and
counted file lengths, including multiple occurrences of the same hash.
An absent size ruled out a match before hashing. A match anywhere is
weaker than a match at the recorded source’s relative path.

| Working root | MiB matching a sealed hash | MiB without a match |
| --- | ---: | ---: |
| `.runtime/evaluations/` | 1,979.32 | 770.76 |
| `.runtime/check-logs/` | 683.01 | 378.70 |

Files under the five directories named `module-cache` in check
logs totaled 321.28 MiB. These directories sit beside logs, playback checks and reconstructed
inputs. A cache name alone says nothing about the adjacent files.

For a stricter check I used the source mappings for the
[continuity](../../data/evidence/m20-willowdale-continuity-1749.sha256)
and [Day One v2](../../data/evidence/m20-willowdale-ep2-day1-1749.sha256)
studies. For v2 I separated the commit suffix from the recorded path.
For each source file I compared SHA-256 with the corresponding file
under its mapped study subdirectory. No same-path pair differed in
content. Each root had additional files.

| Source under `.runtime/evaluations/` | Matching files | Matching MiB | Files absent at mapped path |
| --- | ---: | ---: | ---: |
| `cinema-backbone-1749/` | 298 | 1,202.87 | 566 |
| `i2v-bakeoff-1749/` | 58 | 209.45 | 125 |
| `renderer-spike-1749/` | 6 | 22.41 | 36 |
| `willowdale-ep2-1749/v2/` | 67 | 223.31 | 108 |

The 429 matches are a subset of the broader comparison. For example,
all 35 files in `cinema-backbone-1749/director_stage_b/trimmed/` matched
at their mapped paths. This comparison did not test whether another
consumer still opens a working path. The
[retention procedure](../operations/evidence-cleanup.md) governs any removal.
The working counts are a live snapshot. Check logs in particular grow
during verification. Recompute at decision time.

## The asset that a directory cleanup would miss

The final `episode/release/theme_pack.json` uses an absolute atlas path
ending in `.runtime/evaluations/video-story-first-1475/stage2_v3_assets/craft_icons_4x4_pixel.jpg`.
The same path suffix occurs in JSON across five present studies.
The file’s SHA-256 was
`878d717aa69a34db7169636ef544f06072f4a1bbd4b5344a00bfcfe365164b40`.
No present study manifest contained that hash. The
[house edit’s replay instructions](2027-01-01-willowdale-house-and-voice-1749.md#reproduce-the-measurements)
already identify this separate requirement. The previous successful
offline replay used the original workspace. It did not establish that
the episode could be rebuilt on a machine with only the latest pack.
