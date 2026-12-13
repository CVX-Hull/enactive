---
owner: lead
review_trigger: Changes to this delivery decision, ownership or review policy
status: active
---

# Protected CI profiles

```mermaid
flowchart TB
  accTitle: Proportional checks on pull requests, structural checks on main
  accDescr: Main-targeting pull requests first check for a non-empty Models: line, then use documentation consistency, records or viewer consumer tests, or full portable regression from the complete diff. The selected profile runs as lane jobs, and the required controller job passes only if every one of them succeeded, so a failure blocks protected merge. Main's ruleset requires the pull request to be up to date with main, so a squash merge gives main the tree the pull request's run tested, and a push to main runs the structural checks only. Native and gameplay acceptance remain separate.
  P["Main-targeting PR<br/>complete original comparison"] --> MCheck{"Non-empty Models: line?"}
  MCheck -- No --> MFail["Fail lane job<br/>blocks merge"]
  MCheck -- Yes --> E{"Eligible editorial paths?"}
  E -- Yes --> D["Strict structure and documents"]
  E -- No --> B{"One explicit records or viewer boundary?"}
  B -- Yes --> T["Records or viewer checks<br/>with scoped consumer tests"]
  B -- No or unknown --> F["Strict full regression<br/>and viewer tests"]
  D --> C["Required controller job<br/>any lane job not succeeding blocks merge"]
  F --> C
  T --> C
  C --> M["Protected squash merge<br/>head up to date with main"]
  M --> S["Main push: structural checks<br/>on the tree already tested"]
  S --> V["Done only for verified scope<br/>report executed and unrun lanes"]
  V -. "Separate evidence" .-> N["Native behavior and gameplay<br/>require their own acceptance"]
```

The diagram answers "which checks does a change get, and what does a merge then rely
on?" Boxes are decisions and checks; arrows mean "leads to".

A pull request runs the narrowest closed profile its complete diff qualifies for; a
push to main runs the structural checks. Native and gameplay outcomes stay separate.

## Jobs of the check

```mermaid
flowchart LR
  accTitle: Jobs of the hosted check
  accDescr: The structure-and-python job, the adapter job and one browser job per suite run in parallel. Each job chooses the profile for itself and reports that it has nothing to do when the profile does not use it. A final controller job always runs and passes only if every lane job succeeded. Only the controller job is required by main's ruleset.
  S["structure-and-python<br/>structural checks, then Python tests<br/>without the adapter suite"] --> C["controller<br/>required by main's ruleset"]
  A["adapter<br/>player-host Node suite"] --> C
  B["browser<br/>one job per suite"] --> C
```

The diagram answers "which jobs run, and which one does the ruleset require?" Boxes
are jobs; arrows mean "must finish before".

**Every lane job always runs.** Each one checks out the commit, runs `tools/ci.py` to
choose the profile from Git facts, installs only what its part of that profile needs
and runs `tools/check.py --profile P --lane L`. When the profile does not use the
lane, that command prints that it has nothing to do and succeeds. No lane job carries
a condition, so a skipped lane is never legitimate. Missing or ambiguous eligibility
selects full, and a checker or execution failure fails its job.

| Lane job | What it runs | Profiles in which it does work |
| --- | --- | --- |
| `structure-and-python` | The structural checks, then the profile's Python tests: in the full profile the complete pytest collection except `tests/test_player_host_adapter.py`, in the viewer and records profiles their selected tests | All. Tests in full, viewer and records |
| `adapter` | `tests/test_player_host_adapter.py`, which runs the player-host Node suite | Full |
| `browser` | One job per suite in `BROWSER_SUITES` | Full, viewer |

**`controller` is the only job main's ruleset requires**: pull requests to main only,
strict up-to-date status checks, squash merges and no bypass actors. It needs every
lane job, runs under `always()` and passes only if the recorded result of every lane
job is `success`. A failed, cancelled, timed-out or skipped lane job therefore fails
the check. GitHub counts a skipped job as passing a required check, and skips a job
when one it needs fails; `always()` is what keeps `controller` from being skipped,
and so green, in that case. `controller` checks out nothing and trusts each job's
recorded result.

There are no workflow path filters, manual labels or ignored failures, and no job
carries a condition other than `controller`'s `always()`. Superseded pull request
runs are cancelled. [`tools/ci.py`](../../tools/ci.py) defines `PROFILE_LANES` and
`BROWSER_SUITES`, and the browser job matrix follows that suite list. `tests/test_ci.py`
pins the workflow's shape: the job set, the `controller` rule, the absence of job
conditions, a timeout on every job, the installs each lane needs, and the browser matrix
against `BROWSER_SUITES`.

The lanes run as separate jobs because that roughly halved a full run in a
[measurement](../acceptance/2026-11-12-parallel-check-jobs.md).

Every hosted profile runs selected Ruff (including parse errors), import contracts, JavaScript
syntax, document links and checks (`tools/documents.py`), the run ledger, evidence
index and manifest verification, generated run tables and whitespace. On `pull_request` events (`opened`,
`synchronize`, `reopened` and `edited`, so description edits immediately re-evaluate the
check), `tools/ci.py` also verifies that the pull request description carries a non-empty
`Models:` line (presence only; never restricts the model chosen) before selecting the
profile. Local `--fast` runs the same structural checks and nothing else; it is not a
hosted profile.

| Profile | Runs on | Additional checks | Supported claim |
| --- | --- | --- | --- |
| Full (also the default local command) | A pull request with any change outside the other profiles | Portable pytest suite (four xdist workers in hosted CI; up to eight locally) and every suite in `BROWSER_SUITES`. The 72-hour soak runs on its storage, projection and curator runner paths. | Full portable regression; native build and gameplay remain separate |
| Editorial | A pull request changing only eligible documents | None | Document and structural validation only |
| Records | A pull request confined to the records allowlist and eligible documents | Run ledger, retained evidence, document and record-index checks, delegation and host-neutrality tests, and viewer API catalog coverage | Record and consumer validation |
| Viewer | A pull request confined to viewer paths, optionally with eligible documents and the coding-agent attempts ledger | Viewer API, frames, campaign watch, routine scale viewer projection, isolation, runtime purge, attempts ledger and boundary tests, plus every suite in `BROWSER_SUITES` | Contained viewer and boundary regression |
| Main | Every push to main | None; tests already ran on this tree | The tree main received is the pull request head whose run passed |

The [testing guide](../testing.md) maps test responsibilities, overlap and upkeep.
`tools/ci.py` defines the path rules and test targets used by the checker. The workflow
supplies the host-specific role directories. Worker crashes fail the run without
restart or silent serial fallback.

**The local command.** `tools/check.py` without `--lane` runs a whole profile on one
machine, and only that is a full local pass. In the full and viewer profiles it runs
pytest and the suites in `BROWSER_SUITES` concurrently. It waits for every command, prints each
command's output together, and fails if any command fails. Interrupting the checker
kills active lane commands. The records profile runs its Python tests. With `--lane`
it runs one lane job's part of the profile (the browser lane takes `--suite` for one
suite) and reports that lane only.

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

**Hosted dependencies.** The structural lane installs the Markdown anchor workspace
from the root lockfile. In full and viewer profiles the browser jobs install Puppeteer
from that lockfile and the hash-pinned Python dependencies into `.venv` for the real
spectator fixture. Each job uses sandboxed Chrome with an executable-specific AppArmor
profile on the disposable runner. The Python and browser lanes cache their
virtual environment and pip downloads by Python version and lockfile. npm and
Chrome caches use the applicable package lockfiles.

**Scale tests.** A pull request touching `harness/computer/store.py`,
`harness/trace/snapshot.py` or `harness/curator/runner.py` enables the 72-hour
synthetic soak in the full Python lane. The normal Python suite for other full
pull requests retains the small-store query-plan, eviction, WAL, Sleep and
amendment pagination assertions. Use [the local scale command](../testing.md#select-checks-from-the-changed-responsibility)
to run the soak on demand.

**Main pushes.** Strict up-to-date protection makes every pull request head contain
main's tip before it can merge, and serializes merges; a squash merge then gives main
exactly the tree the pull request's required run tested. So a push to main reruns no
tests, and its summary says so: the `structure-and-python` job runs the structural
checks and the other lane jobs report that they have nothing to do. The ruleset is the
guarantee: changing it, the
required check or the merge method requires this page and the selector to change
with it. Broad source changes receive full regression before merge, on the pull
request. A reduced profile never establishes full regression, native support or
gameplay acceptance.

Each lane job prints the selected profile and reason in its log and the Actions summary.

[Workflow index](../project-management.md).
