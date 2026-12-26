---
owner: lead
review_trigger: Changes to this delivery decision, ownership or review policy
status: active
---

# Protected CI profiles

Every pull request to main gets one required `controller` job. The lead can supply
a complete local result for the candidate. Otherwise the job runs the selected
profile. The controller always checks the pull request's nonempty `Models:` line.

```mermaid
flowchart TB
  accTitle: One portable result per pull request candidate
  accDescr: The controller checks the Models line and selects a profile from the complete diff. It accepts matching owner evidence or runs the profile on the runner. Only a passing result permits protected squash merge. The lead compares the merged tree with the tested tree.
  A["Pull request to main"] --> B["Check Models line and select profile"]
  B --> C{"Matching owner status for this tree and scope?"}
  C -- Yes --> D["Reuse complete local result"]
  C -- No --> E["Run profile on hosted runner"]
  D --> F["Passing controller"]
  E -- Pass --> F
  F --> G["Protected squash merge"]
  G --> H["Compare merged and reviewed trees"]
```

The arrows follow a successful delivery. A failed check blocks merge.
Native, gameplay and human usability evidence remain separate.

## Jobs of the check

**Choose one place to run final validation.** On the maintainer's configured
checkout, fetch and integrate main, inspect the committed candidate, push the
reviewed branch, then run this once before opening the PR:

```sh
.venv/bin/python tools/ci.py --publish-local
```

The command selects the profile from `origin/main` and the complete head diff,
runs [the checker](../../tools/check.py) with the selected scale setting,
and requires the same clean checkout before and after. It posts a successful
`enactive/local-profile` commit status via the authenticated GitHub CLI. Only
the base commit, tree, profile and scale flag go in the description. Keep
the output for the PR. A failed check blocks delivery until resolved.

Use the project lockfiles and [setup](../setup.md). The result is the
maintainer's assertion about a trusted checkout. GitHub authenticates the
reporter and binds the status to the head, but cannot inspect local packages,
ignored files or the machine. A local pass establishes scope on that host.
Workflow and dependency lock changes always run on the hosted runner to exercise
the installation. Full and viewer publication requires the player-host packages
in the main checkout for the scale fixture.
Leave execution to the hosted runner when a Linux-specific result is needed,
for forks or when the local prerequisites are missing. Pushes to an open PR
trigger checks immediately, so let the runner own that update unless the
status already exists. Avoid a parallel local profile.

[The workflow](../../.github/workflows/check.yml) handles opening, reopening,
synchronization and edits, cancelling superseded runs. It checks out GitHub's
merge candidate with full history and a read-only token. [The selector](../../tools/ci.py)
accepts only a same-repository head whose tree equals the checkout's, with
the latest [commit status](https://docs.github.com/en/rest/commits/statuses)
in this context successful, posted by the repository owner and matching
the base, tree, profile and scale flag. Missing, unreadable or mismatched
evidence selects hosted execution. An incomplete diff selects full with scale.
A failed selector or test fails the controller. The summary identifies the
scope and execution location. A PR description or a focused test cannot
authorize reuse.

**Merge.** Main requires the up-to-date `controller` check and squash merge.
The lead pins the reviewed head and [confirms tree equality](development.md#minimum-checks-and-escalation)
after merge. Main pushes schedule no checks. Revisit reuse if those protections change.

## Validation scope

Every profile checks generated contracts, source syntax, import boundaries,
document structure and links, evidence manifests, run ledgers, generated
tables and whitespace. Local `--fast` covers only that structural work.
Full and viewer run pytest alongside the four browser suites. Full collects
the adapter and the Chromium-required dress rehearsal once in pytest.
A crashed worker or failed command fails the profile.

| Profile | Runs on | Additional checks | Supported claim |
| --- | --- | --- | --- |
| Full (also the default local command) | A pull request with any change outside the other profiles | Portable pytest suite (up to eight xdist workers) and every suite in `BROWSER_SUITES`. The synthetic 72-hour soak runs for scale-sensitive paths and when the selector cannot establish the change set. | Full portable regression; native build and gameplay remain separate |
| Editorial | A pull request changing only eligible documents | None | Document and structural validation only |
| Records | A pull request confined to the records allowlist and eligible documents | Run ledger, retained evidence, document and record-index checks, delegation and host-neutrality tests, and viewer API catalog coverage | Record and consumer validation |
| Viewer | A pull request confined to viewer paths, optionally with eligible documents and the coding-agent attempts ledger | Viewer API, frames, campaign watch, routine scale viewer projection, isolation, runtime purge, attempts ledger and boundary tests, plus every suite in `BROWSER_SUITES` | Contained viewer and boundary regression |

**Editorial eligibility.** A complete nonempty Git diff from the pull request's merge
base, with `--no-renames` and NUL-separated paths. Both sides of renames and deletions
count, and every changed object must be regular. The five root documents and all
`docs/**/*.md` qualify under the path rules in `tools/ci.py`, as do acceptance
assets and JSON, and `docs/assets/` images. Two Markdown pages are exceptions.
The player host sends [the player guide](../player-guide.md) as its live system prompt,
so a change to that page runs the full profile even when it is the only change, as
`tests/test_ci.py` verifies. The records profile covers `docs/operations/model-routing.md`
within its allowlist because `tests/test_coding_agent_attempts.py` parses it for ledger
kinds and wrapper defaults. Other Markdown, executable assets, configuration
and schemas do not qualify for editorial. Structural checks cannot prove prose or prompt
semantics: review compares changed guidance with contracts and source and selects any
needed native or player evidence.

**Records eligibility.** A regular diff may include the coding-agent attempts ledger,
model routing, the current runs and run-metrics ledgers, the evidence index and
top-level checksum manifests, and role Markdown directly under `.agents/roles/`
or the two host-specific agent directories listed in the
[workflow](../../.github/workflows/check.yml). It may also include eligible editorial
paths. Executable delegation configuration and host settings require full.

**Viewer eligibility.** A regular diff may include `web/`, `harness/viewer/`,
`harness/spectator_assets.py`, and the listed browser tests and spectator fixtures.
Eligible editorial paths and the coding-agent attempts ledger can accompany those
viewer changes. Other source or test helpers, state, persistence,
authority, native code, schemas, dependencies, validation machinery or unknown paths
select full. Do not infer transitive impact or use labels to widen an allowlist;
extending one needs reviewed consumer coverage and measured benefit. Browser layout
changes keep proportionate rendered review; a synthetic DOM cannot qualify them.

**Hosted dependencies.** The fallback installs hash-pinned Python packages and
the anchor workspace once. Full and viewer also install the two hosts and
Puppeteer with sandboxed Chrome on the disposable runner. Reuse skips all
installations. There is no shared dependency cache.

**Scale tests.** A pull request touching `harness/computer/store.py`,
`harness/trace/snapshot.py` or `harness/curator/runner.py` enables the 72-hour
synthetic soak in the full profile. The normal Python suite for other full
pull requests retains the small-store query-plan, eviction, WAL and
amendment pagination assertions. Use [the local scale command](../testing.md#select-checks-from-the-changed-responsibility)
to run the soak on demand.

[Workflow index](../project-management.md).
