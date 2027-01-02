---
owner: lead
status: historical
kind: measurement
date: '2027-01-01'
scope: 'External working files after the project storage cutover (#1749, #143)'
---

# Bringing external production files into the checkout

## At a glance

The Antigravity review clips already existed in the local evidence store.
The episode QA frames and browser outputs needed their own inventory.

## What left the external directories

After [moving the runtime](2027-01-01-runtime-migration-1749.md),
I used the main checkout’s workspace URI and its subdirectories to identify
Antigravity output. I checked both Antigravity workspaces and CLI records.
Only working directories with files in ten inactive sessions were selected.
Two session IDs had inconsistent idle status across the two indexes.
Neither had working files in the selected directories. I left session
history, internal logs and their embedded media, application databases,
settings and other workspaces alone.

| Working files | File count | Logical bytes |
| --- | ---: | ---: |
| Antigravity temporary clips, scratch frames and browser sandbox output | 172 | 201,931,557 |
| Three episode QA directories and four Enactive preview images under the system temporary root | 65 | 44,883,159 |

The three directories were `ep2_boxes_qa`, `ep2_maps_qa` and
`ep2_terra_qa`. The images used the `enactive-v10-` prefix. Their scene,
speaker and shot names identified the production. Files without a clear
project connection were outside the cleanup.

The [private inventory and ZIP](../../data/evidence/external-production-files-1749.sha256)
take 60,876,528 bytes. All 91 MP4s matched a sealed file in
`m20-willowdale-sightlines-1749` or `m20-willowdale-av-review-1749`.
The archive contains 139 distinct new files. Seven more names resolve
to the same archived bytes. The 237 source paths have 216 distinct hashes.
Keep both referenced studies.

I ran `.venv/bin/python -B -m tools.storage audit` after sealing and
checked each source and destination against the inventory’s SHA-256.
I checked for open files and rechecked each original’s identity, size and
digest before removing it. All 237 paths were absent on read-back.
Host-owned session directories remained in place.

To recover a file, read `history/inventory.json` under
`.runtime/evidence/external-production-files-1749/`.
Keys begin with `gemini/` for the former path relative to the host’s
`.gemini` directory or `tmp/` for a system temporary path. Values give
the digest, a path relative to `.runtime/evidence/` and, for ZIP content,
the exact member name. Verify the recovered bytes against the digest.

## Expired test data

I identified 34 abandoned pytest garbage directories and two old
numbered runs with dead lock owners. They held 154,395 regular files
totaling 6,894,188,215 bytes. Of 7,800 test directories, 7,675 matched the first pass
against current test names. I checked remaining name prefixes against
parameterized cases and earlier revisions. Four used the former
`test_page_scan_reads_only_tra` prefix removed in `ba5ae54b`.
The remaining fixture groups were schema, story-video and TLS scratch.
These are ownership inferences from grouped names and run context.
The inventory retained counts, without a per-case classification. Pytest can rename garbage directories between scans.
I tracked the directory identities across those renames, excluded live
owners and open files, isolated just those 36 trees and rechecked the
counts before removing them without following links. These were disposable
synthetic fixtures. They did not include the project’s retained evidence,
campaign data or production files.

Subtracting the new archive from the combined working files and expired
fixtures gives a net reduction of 6.59 GiB of logical payload. This
counts filenames, not physical allocation or a change in volume free space.
A path-length failure in the first storage report during removal traced to
the native sandbox test’s deliberately deep fixture. The checker and survey
changes address that case.
