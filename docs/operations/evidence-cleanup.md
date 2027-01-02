---
owner: maintainer
review_trigger: Changes to this operating task, supported setup or recovery behavior
status: active
---

# Evidence retention and cleanup

Track small reports/manifests, source pins and checks in Git. Keep user saves,
large media, journals, credentials and downloads out of Git. Use Git commit/tree,
diff and PR for source identity. A manifest records external artifacts' relative
paths, byte counts, hashes, source/candidate and limitations. Snapshot
journals before indexing them: a live journal can append even during normal shutdown.
Keep the full live journal, label the snapshot/cutoff, and verify its bytes/hash; do
not truncate a journal or overwrite a historical hash to hide later events. A hash
identifies bytes; it does not prove the depicted behavior without inspection.

**Sealed evidence store.** Raw run evidence that a
dated record cites (packages, frames, traces, evaluator records, memory stores,
userdirs) is sealed read-only under `.runtime/evidence/<study>/` before the worktree or
directory that holds it is removed. `python -m tools.evidence seal STUDY --from
SUBDIR=PATH@ORIGIN --cited-by RECORD --note TEXT` copies it in once and checks every copy
by hash. It then writes the tracked manifest `data/evidence/<study>.sha256` (one
`shasum -a 256` line per file, so stock tools verify it) and the study's
`evidence-index/1` entry in `data/evidence/index.json`: citing records, each part's
origin (repository-relative path, with the commit where it is a checkout), file count,
total bytes, manifest hash, visibility, availability and a note on what stayed
elsewhere. It skips and reports the names `Cataclysm.app`, `credentials.json`, `.env`,
`.venv`, `__pycache__`, `node_modules`, `.DS_Store`, `*.lock`, `*-shm` and empty
`*-wal` SQLite sidecars; refuses links, nonempty or linked `*-wal` files (checkpoint
and close SQLite stores before sealing), names a manifest line cannot hold and two
different origins for one subdir; leaves
nothing behind if it fails; and only removes write permission. A sealed study is never
rewritten; removing one is an owner decision, recorded by setting its `availability` to
`removed` and its `removed` field to the date and reason. `tools/evidence.py verify --index-only` runs in routine local checks and the pre-commit hook
(tracked index, citations, manifest hashes, counts and study directory presence); full
file-set, byte-count, read-only and SHA-256 verification (`tools/evidence.py verify --full`
or `tools/check.py --verify-evidence-full`) runs explicitly on seal, acceptance and pre-cleanup checks. The store lives in
the main checkout and every worktree reads it there. A sealed study missing from a
present store is an error. Once a clone has held the store, its local Git configuration
records `enactive.evidenceStore=expected`, and a missing store is an error too; a fresh
clone or CI without the store reports each study as not present. The store holds the only
copy, with no off-machine backup or publication of raw evidence, under the owner's decisions
of 7 November 2026 and 8 November 2026 ([decision log](../decisions/owner-decisions.md)).
Restic to object storage is the researched option if a backup is chosen. A source checkout inside
a sealed folder is reproducible from the commit the study's note names, so only its
`.runtime` evidence is copied; symbolic links are never copied.

**Removing an original.** Once every file of an original has been found, by path and
hash, in a sealed study and `verify --full` passes, the original is a second copy and is
removed; the study's `sources` and note stay its tracked provenance. The
[evidence index](../../data/evidence/index.json) and [environment page](../environment.md)
show what remains, and the removal's pull request states what was removed and which checks
ran. Use a dated `measurement` record only when the removal has evidence a diff cannot
hold, such as an inventory or hash verification of local material. Removing anything that
is not held elsewhere requires an owner decision recorded in the [decision log](../decisions/owner-decisions.md).

Retain curated acceptance artifacts and failure evidence until superseded by
reviewed equivalent evidence or explicitly selected for removal. On removal,
record availability as removed in the evidence index for a sealed study. For unsealed
evidence, use a dated `measurement` only when the diff cannot hold the evidence.
Keep unresolved-incident journals until resolved. Routine unreferenced journals/frames
can be pruned after 30 days, only with sessions stopped and after checking references/ownership.
Checker logs under `.runtime/ephemeral/checks/` and spectator-suite screenshots under
`.runtime/ephemeral/spectator-shots/` are routine local output and can be pruned
whenever no check is running; a record that relies on one quotes the relevant lines
or seals the log with `tools.evidence seal`.
`python -m tools.campaign_evidence package STUDY --session SESSION_STUDY [--session ...] --cited-by RECORD --note TEXT`
layers a campaign's Q4 receipts above `tools.evidence seal`: from session bundles already sealed in
the evidence store it writes `campaign/receipts/sessions-verify-full.txt` (`tools.evidence verify --full`
over the named session studies), `frame-pair-reconciliation.json` (`frame-pair-reconciliation/1`) and
`trace-projection-4-summary.json` (`trace-projection-4-receipt/1`), then seals them as one new study
through the campaign-agnostic `seal`. Each named session study must be indexed as present, contained in the
evidence store without links, and a complete closed `campaign-run/20` session: its watch terminal binds the
closed receipt, the receipt binds the driver record and a store seal equal to the sealed store, the driver's
operation tail is the store's latest operation, and every actor's directory, host trace and bound frozen
inputs (including `source-availability.json`) are present. A present secret-guard input that is not a
readable regular file fails the projection. The receipts are trial-sealed and fully verified in staging
before the real seal. Any missing, unverifiable or leaking input refuses the whole
package; nothing is sealed and the staging directory is removed.

Evidence retirement is manual. There is no scheduled deletion. Current captured
PNGs are immutable custodian-owned sources charged to the original frame/byte
capacities. Do not rotate or delete them during a live session.

Never delete saves as routine cleanup. For user-directed stale-world cleanup,
stop the owned game/controller first, identify closed test/failed worlds and
preserve accepted campaign saves and current reusable checkpoints. Prefer an
ordinary project-local archive outside `.runtime/state/user/save/`; verify its contents
before removing the selected active directories. Record the archive location and
retained worlds in a dated `measurement` only when the diff cannot hold that evidence.
Keep campaign evidence separately. Retiring a save does not renew a failed mission
or establish a normal ending.
Preserve manifests before removing owned build directories/downloads. Identify
the exact path from the build manifest and verify its checkout ownership marker;
never use broad /tmp or global-cache cleanup.

Use the app's artifact inventory and archive operation for managed worktrees.
A Git bundle preserves source; it does not establish checkout ownership or preserve
ignored dependencies and runtime evidence. If the app is unavailable, or reports
a checkout as primary or owned by another task, retain it rather than forcing a
Git/filesystem removal. Resume cleanup when ownership can be verified. Keep the
canonical runtime owner and needed local evidence available throughout cleanup.

For a lost temporary build, re-extract using setup. For an unreadable archive,
remove only the named corrupt cache entry after preserving diagnostics.

Fresh source checkouts contain selected public evidence, not complete private run media.
Maintainers must distinguish unavailable evidence from a newly failed probe.

[Operations index](../runbook.md).

## Managing working files

Run `.venv/bin/python -m tools.storage status` in the checkout for logical
sizes and free volume space. Add `--json` for byte counts and unclassified
top-level entries. Links count once without their targets. As on the neighboring
SS-AI project, watch space below 75 GiB, treat less than 50 GiB as low and
less than 25 GiB as critical. These are advisory. At low space, inspect retained
scratch before another large render. No pressure reading authorizes deletion.

### Making a film

1. Write new work under the [project root](../environment.md#owned-resources).
   Use a named directory in `.runtime/ephemeral/` for unsealed takes.
   When a generator delivers to a host-managed location such as `.gemini`,
   copy only the selected project files into the checkout and verify the
   copy. Record origin, permissions and generation settings alongside
   each selected input. For [external cleanup](../decisions/owner-decisions.md#external-working-files-2027-01-01),
   identify project ownership from the workspace and production records.
   Follow the original-removal rule above before retiring a closed working
   copy. Preserve host conversations, their logs and shared state.
2. Seal the reusable inputs together with their record using `tools.evidence`.
   Use the existing study and member for unchanged inputs. Keep recorded speech,
   illustrations, atlases, the recipe and non-reproducible outputs. Write down
   required system fonts and tools. For a new edit, reference unchanged media
   by relative path instead of packing another set of identical takes. Retain
   required failure evidence. Regenerate optional previews and excerpts on demand.
3. Publish a convenient name with
   `python -m tools.storage publish assets icons/craft.jpg STUDY recipe/craft.jpg`
   (substitute the actual study and member). For a finished export use
   `publish releases SERIES/EPISODE/episode.mp4 STUDY release/episode.mp4`.
   These commands check the indexed digest and install a relative symlink in
   the main checkout, using that checkout’s index even from a worktree.
An occupied name must already point to the same file.
   To change a selection, check the destination and remove just that named link
   before publishing again. Keep the selection in the delivery record.
4. Run `python -m tools.storage verify-links` to check existing links or
   `python -m tools.storage audit` to hash the main evidence store too.
   A fresh clone needs the local store for an audit. The dated record identifies
   the intended selections. Link checks alone cannot detect a missing name
   or a switch to another valid sealed file. Prove an offline replay before
   retiring a production workspace. See the [Day One example](../acceptance/2027-01-01-runtime-migration-1749.md).

### Disposable commands

Use `python -m tools.storage run NAME -- COMMAND ...` for a foreground
command whose children finish with it. It inherits the current directory.
Write disposable output to the supplied `ENACTIVE_JOB_DIR` or `TMPDIR`.
Keep final outputs outside scratch. Success removes scratch immediately.
Failure or interruption leaves the job for diagnosis. For an inspection
window use `run --keep-success NAME -- COMMAND ...`.

`python -m tools.storage gc --dry-run` lists the decisions and
`python -m tools.storage gc` collects only inactive managed successes.
An exclusive lock protects each active job. A missing, malformed or
mismatched result keeps the directory. If a read-only copy blocks deletion,
cleanup retries after restoring write access on owner-held directories
within that scratch tree. Other permission errors are reported and the
remaining job stays for inspection. Other working directories, unknown
entries, assets, worktrees, caches, game state and evidence are outside GC.
