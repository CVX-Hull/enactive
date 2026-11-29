---
owner: lead
status: proposed
review_trigger: "The owner decides whether to take up the programs line, a program implementation leaf (#465-#470) begins, or the active curator, player-host, player-ports, or spectator-view contracts change."
---

# Bounded program interface brief

## At a glance

- **Question.** Before any program implementation leaf ([#465](https://github.com/CVX-Hull/enactive/issues/465)–[#470](https://github.com/CVX-Hull/enactive/issues/470)) begins, what exact artifact identity, multi-file layout, pre-qualification storage rule, revocation semantics, passive execution envelope, refused versions, and fact-store dependencies must be frozen?
- **Answer.** This brief freezes those boundaries for [ADR 009](../decisions/009-curated-player.md#interface-milestones-and-acceptance-ownership) and [programs and monitor](programs-and-monitor.md) with zero code or schema changes. Curator-submitted programs are immutable multi-file artifacts introduced via coordinated successor contracts (`curator-knowledge/6`, `curator-submission/4`, `curator-gate/3`, `delivered-knowledge/5`, and `campaign-run/15`), separated cleanly from retired `player-memory/2` hooks. Structural gate validation may store an artifact only as `stored_ineligible` (never exported or runnable in play); revocation is a monotonic gate record checked against authoritative state before every invocation (failing closed if unavailable) without silently mutating a pinned run or touching live custody.
- **Evidence standing.** Evidence that induced programs improve screenshot-only play is weak to absent, and external coding/web benchmarks show self-generated skills harming performance or incurring large regression taxes. **This brief claims no need to build programs** and authorizes no implementation, migration, or spend.
- **Unknown.** Whether routine-recurrence delegation beats direct actor play at a matched failure rate; which language/interpreter, semantic oracle, or belief representation (if any) would earn adoption.
- **Decision needed.** The [29 November 2026 `#465` decision](../decisions/owner-decisions.md#program-runtime-spike-libraries-and-developer-split-465) freezes the 3-layer library policy, pinned execution closure, and Curator / async Developer / Gate ownership split, keeps `main` on `campaign-run/14` through `#1084`, and authorizes the bounded `$0` offline runtime and `#1060`-fixture spike ([#1083](https://github.com/CVX-Hull/enactive/issues/1083)). Moving from a passing spike to the coordinated `campaign-run/15` cutover (`#465` + `#468` + `#469`), `/14` archive indexing, paid Developer orchestration, the integrated study, or a practice instance requires separate owner decisions.

## Scope, terms, and active-contract baseline

Terms follow the [glossary](../glossary.md). This brief refines the interface handoff named in [ADR 009](../decisions/009-curated-player.md#interface-milestones-and-acceptance-ownership) and [programs and monitor](programs-and-monitor.md) against the active contracts:

- [Computer-control contract](../contracts/computer-control.md) (`computer-request/3`, `computer-receipt/2`, one input sender, permanent Pause, and permanent input stop on partial or unknown delivery).
- [Player ports contract](../contracts/player-ports.md) (`player-journal/1`, `player-computer-result/2`, `player-knowledge/4`, `player-source-read/2`, required `intent`, optional `cites`, no hidden countdown exposure).
- [Player host contract](../contracts/player-host.md) (`player-host/13`, `delivered-knowledge/4`, `player-source-index/1`, pinned immutable run packages).
- [Curator contract](../contracts/curator.md) (`curator-knowledge/5`, `curator-fact/6`, `curator-submission/3`, `curator-gate/2`, `curator-coverage/2`).

Nothing in `curator-knowledge/5` accepts program or test files today: `harness/curator/gate.py` enforces that `programs/.keep` and `tests/.keep` are empty and refuses any other entry under `programs/` or `tests/`. Adopting this interface requires a coordinated `S-MIGRATION` across the closed formats that change together—the repository (`curator-knowledge/6`), submissions (`curator-submission/4`), gate records (`curator-gate/3`), delivered exports (`delivered-knowledge/5`), and run packages (`campaign-run/15`)—migrating every producer, gate check, exporter, admission preflight, spectator reader, and rejection test together.

## Program artifact identity, multi-file layout, manifest, and tests

### Identity and version pinning

Every curator-submitted program carries both a stable lineage slug and an immutable revision identity:

- **`slug`**: matches `[a-z0-9][a-z0-9-]{0,63}` (same character grammar as fact IDs and article slugs in `schemas/curator-fact.schema.json`). Program slugs share one reserved namespace across compatible tagged history, including tags superseded by an operator restore, so a retired or restored slug is never silently recycled.
- **`revision`**: software-assigned `<slug>@v<N>` on gate publication, where `v<N>` is the monotonic repository tag that published it (`published_in`).
- **`parent_revision`**: `null` for an initial program, or the highest revision `<slug>@v<K>` (`K < N`) across all compatible tagged history for `slug` (which must also be the current active revision at `base_version`). Revising a non-head ancestor—including a restored earlier revision when a later `<slug>@v<M>` (`M > K`) already exists in compatible tagged history—is rejected, enforcing a strictly linear revision chain per slug across the entire repository history and preventing sibling branches.
- **`root_artifact_id`**: software-assigned immutable lineage root identifier assigned on initial `add_program` publication and inherited unchanged across every `revise_program` child of that lineage so revisions share the lineage's `#996` cohort attempt limit (a candidate submitted as a new lineage receives a new root).
- **`artifact_sha256`**: software-computed lowercase 64-hex SHA-256 digest over the single canonical UTF-8 JSON encoding (`sort_keys=True`, `separators=(",", ":")`, `ensure_ascii=False`) of the exact submitted manifest object (`schema`, `slug`, `parent_revision`, `summary`, `scope`, `entrypoint`, `files`, `tests`, `declared_slots`, `declared_budgets`, `declared_risk_class`, `evidence_facts`, `host_capabilities`), where `files` and `tests` are sorted lexicographically by POSIX `path` and `manifest.json` is reserved outside both tables. All software-assigned fields (`root_artifact_id`, `revision`, `published_in`, `session`, `artifact_sha256`, `eligibility_state`, and revocation metadata) are excluded from the hash input, so the gate at submission time and any downstream verifier reading the published `manifest.json` reproduce the identical digest.
- **Package pin & execution closure**: any run package that enables a program pins the closed tuple `(repository_id, knowledge_version, commit, root_artifact_id, program_revision, artifact_sha256, runtime_build, host_capability_version)`. The gate matches qualification on `(repository_id, root_artifact_id, program_revision, artifact_sha256, runtime_build, host_capability_version)` and verifies that the frozen parent and referenced dependencies remain valid; the freeze records the submission `base_version`, while the package separately pins the admitted `knowledge_version` and `commit`. An interpreter, decoder, or host-capability change requires fresh qualification, and a run's program pin never changes silently on a base change, live knowledge update, or operator restore.

### Multi-file repository layout

Under the proposed successor repository schema (`curator-knowledge/6`), each published program revision lives in two fixed subtrees alongside `knowledge.json`, `facts.jsonl`, `provenance.json`, and `coverage.json`:

| Path | Content and gate rules |
| --- | --- |
| `programs/<slug>/manifest.json` | Closed manifest (`curator-program/1` proposed). Submitted fields: `schema`, `slug`, `parent_revision`, `summary`, `scope`, `entrypoint`, `files`, `tests`, `declared_slots`, `declared_budgets`, `declared_risk_class`, `evidence_facts`, `host_capabilities`. Software-assigned fields: `root_artifact_id`, `revision`, `published_in`, `session`, `artifact_sha256`, `eligibility_state`. Reserved outside `files` and `tests`. |
| `programs/<slug>/<relative-path>` | Multi-file program sources and static assets listed in `manifest.json` (`files`). Regular Git blobs (`100644`) only; safe relative POSIX paths; `manifest.json` forbidden here; no symlinks, submodules, `..`, or unlisted files. |
| `tests/<slug>/<relative-path>` | Curator-authored tests and recorded-frame fixtures listed in `manifest.json` (`tests`). Regular blobs (`100644`) only; safe relative POSIX paths; no unlisted files. |

- **Integrity and size bounds.** Every entry in `files` and `tests` carries `{path, sha256, bytes}` sorted lexicographically by `path`. The gate verifies exact file-set equality (excluding `programs/<slug>/manifest.json` from `files`), regular-blob mode, per-file and total byte limits, and exact SHA-256 digests before publication.
- **Scope.** Programs are game-level (`scope.game` matches the repository, plus optional declared run-wide axes that match the cited sessions' `context`). A world-bound program is refused unless a later design decision explicitly justifies world-scoped code.
- **Submission contract and test deletion rule.** Program mutations enter through the proposed `curator-submission/4` contract (extending `changes` with `add_program`, `revise_program`, and `revoke_program` operations). The Developer runs draft self-tests in its isolated sandbox using disclosed fixtures, and the Gate runs submitted self-tests in its own sandbox before storage—never in the custodian, publisher, or live player harness. In a `revise_program` change, deleting any test file present in `parent_revision` requires an explicit non-blank `deleted_tests` map (`path -> reason`) on that change object and is reported in gate diagnostics. Curator/Developer self-tests are self-checks, not an independent semantic oracle.
- **Base version.** Every submission carries `base_version` (`v<N>`); a stale base is rejected without mutation.

### Three-layer game-neutral library policy

Under the [29 November 2026 `#465` decision](../decisions/owner-decisions.md#program-runtime-spike-libraries-and-developer-split-465), program dependencies and shared code follow a strict three-layer game-neutral policy:

1. **Minimal bounded host capabilities (`host_capabilities`, pinned with runtime build).** The sandbox runtime may expose a small, versioned, read-only set of game-neutral image, pixel, array, and pattern-matching primitives (such as crop, downscale, pixel/color summary, connected components, template/patch matching, and deterministic hashing) declared in `manifest.json` (`host_capabilities`) and pinned via `host_capability_version` alongside `runtime_build` in every freeze record and package pin. Zero game-specific semantics, OCR dictionaries, or UI assumptions enter the host ABI, and upgrading either `runtime_build` or `host_capability_version` invalidates prior qualification for that execution closure.
2. **Vendored-by-hash shared helpers in `files` first.** Multi-file programs bundle shared helper modules directly inside `programs/<slug>/` (`files`), hashed into `artifact_sha256` with no cross-program import graph in the initial cut. A separate immutable, content-addressed shared-library subtree (`libs/<slug>@v<N>`) is deferred until `#469` demonstrates repeated cross-program helper reuse that justifies transitive dependency and revocation machinery (`R-CONTROL-BLOAT`).
3. **No arbitrary third-party packages.** Arbitrary external package installation or resolution (PyPI, npm, network fetches, or dynamic native shared libraries) is forbidden in both program execution and sandboxed self-tests.

## Pre-qualification storage and eligibility

[ADR 009](../decisions/009-curated-player.md#interface-milestones-and-acceptance-ownership) left open whether an artifact may be stored in the repository before it passes semantic qualification. This brief freezes a strict separation between **storage eligibility** and **use eligibility** through a software-owned `eligibility_state` field (never curator-submitted):

| `eligibility_state` | Meaning | Exported in `delivered-knowledge/5`? | May a run package pin or start it? |
| --- | --- | --- | --- |
| `stored_ineligible` | Passed deterministic structural, manifest, sandbox-isolation, and curator self-test checks at the gate, but has not passed gate-owned qualification. | No (absent from delivered `programs` catalog). | No; refused at package preflight and runner start. |
| `probationary` | Passed gate-owned `$0` passive pre-trial mechanical replay on an unexposed post-freeze cohort (claiming zero safety or utility; [prospective curator gate](prospective-curator-gate.md)) and awaits exercised `#467` receipts across an independent later admission or cohort (`#469`). | Yes, in `programs` marked `probationary`. | Only in explicitly supervised runs with matching package pin. |
| `eligible` | Met frozen failure, abort, monitor-stop, and regression-budget bounds on exercised `#467` runs across an independent later admission or cohort (`#469`). Hazard-dependent action risk classes (`#468`) remain independently governed. | Yes, in `programs` marked `eligible`. | Yes, with matching package pin. |
| `revoked` | Permanently disabled by a monotonic tagged gate revocation record (failed probation, retirement, or operator/curator revocation). | No from `programs`; recorded in `revoked_programs` history. | No; refused for new pins and new invocations. |

- **Drafts vs. stored artifacts.** Unfinished work stays outside the repository in managed `drafts/<id>/` containers (`harness/curator/containers.py`). An artifact enters the repository as `stored_ineligible` only after deterministic structural validation, sandboxed self-test execution, and non-regression of repository invariants pass (via a program-only submission separate from knowledge edits).
- **Qualification prerequisite.** Later-trace program qualification and syntactic risk-class verification are governed by the settled `#996` contract ([prospective curator gate](prospective-curator-gate.md)), implemented only in the coordinated `#465`+`#468`+`#469` cutover. Deterministic storage checks in `#465` alone establish `stored_ineligible` storage and isolated fixture execution—never `probationary` or `eligible` live qualification.

## Revocation semantics and effect on pinned runs

[ADR 009](../decisions/009-curated-player.md#interface-milestones-and-acceptance-ownership) left open what revoking a program does to a run that has already pinned it. Revocation, active input stop, and knowledge restore are three distinct mechanisms with non-overlapping effects:

1. **Eligibility revocation (`#457` gate operation).** Revocation targets an immutable `(program_revision, artifact_sha256)` pair and publishes a new monotonic repository tag `v<N+1>` recording the revocation reason and software provenance. Like reserved record IDs and session labels in `harness/curator/gate.py`, revocation is **monotonic across tagged history**: once a revision is revoked, no later tag or operator restore can un-revoke it.
2. **Effect on runs that already pinned the revoked revision.**
   - **No silent pin mutation.** A frozen package's `(program_revision, artifact_sha256)` pin never switches silently to another version.
   - **New runs / future admissions.** Package preflight refuses to freeze or launch a package pinning a revoked revision (`rejected: program_revoked`).
   - **Running admission, between invocations (authoritative pre-start check).** Enforcing revocation must not depend on optional live knowledge updates (`live_knowledge_updates` may be off, and under the [host contract](../contracts/player-host.md#a-newer-version-during-play) an actor may keep playing on an older adopted version). Before every `program_start`, the runner therefore checks the authoritative current revocation state from the configured repository revocation source independently of whether the actor adopted a newer knowledge update. If the target `program_revision` is revoked, the runner refuses `program_start` with `status: "rejected", reason: "program_revoked"`. Whenever the runner cannot establish current authoritative revocation state—including when the configured repository source is unreadable or when a disconnected run has only a frozen package snapshot—it fails closed and refuses `program_start` with `status: "rejected", reason: "revocation_state_unknown"`.
   - **Running admission, in-flight invocation.** Revocation is a knowledge-repository data event and holds no computer custody. Stopping an already executing program invocation requires the active supervision stop/preemption path (`#467`/`#468`), which waits up to the declared batch-receipt bound and permanently stops automated input if the bound expires or delivery is partial or unknown under the [computer-control contract](../contracts/computer-control.md#native-channel).
3. **Operator knowledge restore (`harness/curator/gate.py` `restore`).** When the target snapshot differs from the current tip, restoring an earlier tag republishes that snapshot as a new version and invalidates `covered-prefix.json` (`restored: true`); when the target snapshot is byte-identical to the current tip, the gate returns `status: "unchanged"` with the current version and publishes no tag (`harness/curator/gate.py:258-259`). In either case, a restore is never delivered to a running actor, never stops in-flight input, and never clears any revocation recorded in compatible tagged history.

## Passive execution envelope

A program is a passive, single-step policy executed in an isolated sandbox with no filesystem I/O, no network access, bounded memory, and a per-step wall-time limit. It never runs inside the custodian, the gate publisher, or the live player host process. Every step exchanges closed JSON data (plus full-resolution frame bytes) across the runner boundary:

### Step input envelope (proposed `program-step-input/1`)

| Field | Rule |
| --- | --- |
| `schema` | Exact literal `"program-step-input/1"`. |
| `program_pin` | Closed `{slug, revision, artifact_sha256}` of the running artifact. |
| `step_index` | Nonnegative integer step counter (`0` on invocation start). |
| `frame` | Full-resolution player-visible frame (`source_id`, `width`, `height`, original PNG/pixel bytes). Never a resampled thumbnail crop like the retired `program-view/4`. |
| `objective` | Frozen run objective text matching what the actor receives. |
| `delivered_knowledge` | Read-only view of the run's pinned or adopted delivered knowledge (`version`, `commit`, `repository_id`, blinded `articles`, `facts`, `history`). Contains no raw world/lineage labels and no evaluator data. |
| `last_result` | `null` on step `0`, or the prior step's projected result (`player-computer-result/2` or bounded `slot_result` data). |
| `budget_remaining` | Invocation-local remaining steps and wall-time ceiling only. Never exposes experiment-wide countdowns, remaining run dollars, or final-actor policy ([player ports](../contracts/player-ports.md#mcp-projection-and-envelopes)). |
| `state` | Bounded opaque JSON-serializable state returned by the previous step (`null` on step `0`), reset per invocation. |

### Step output envelope (proposed `program-step-output/1`)

Each step returns a closed tagged union with `schema: "program-step-output/1"` and exactly one `kind`:

- **`kind: "actions"` (basic computer input + emissions).**
  - `actions`: `1..32` basic actions matching `action_schema()` in `harness/computer/protocol.py` and `harness/player_tools.py` (key, text, click, wait only; clicks cite `source_id` and original full-image coordinates; zero game-specific verbs).
  - `source_id`: frame `source_id` or `null` (required when `actions` includes a click).
  - `declared_risks`: list of exact length `len(actions)` giving `"low"` or `"high"` for each action `actions[i]` (advisory only; the runner treats any action as `"high"` unless the gate verified its risk class on recorded cases). Before dispatching any batch to computer control, the **runner** checks every action in the batch and **withholds dispatch** whenever any action is high-risk without prior approval—pausing for actor approval or yielding `high_risk_approval_needed` rather than relying on the program to yield voluntarily.
  - `emissions`: closed object requiring `intent` (non-blank single line, at most 512 characters) and optional `cites` (at most 16 unique IDs), matching `harness/player_tools.py`. Additional proposal fields (`expectation`, `goal`, `confidence`, `flags`) join only with the consumer work that reads them ([intent decision](../decisions/owner-decisions.md#tool-intent-required-and-cites-optional)).
  - `state`: updated bounded opaque JSON state.
- **`kind: "slot_request"` (runner-mediated model call; `#466` consumer).**
  - `slot`: slot name listed in `manifest.json` (`declared_slots`) and bound in the run package.
  - `request`: closed structured payload (frame or region reference plus bounded prompt/options; exact slot schema is owned by `#466`).
  - `emissions`: required `intent` and optional `cites`.
  - `state`: updated bounded opaque JSON state.
  - In `#465` passive-only execution before `#466` exists, any `slot_request` fails cleanly with `reason_code: "slot_unavailable"`.
- **`kind: "yield"` (explicit return of control to the actor).**
  - `reason_code`: closed enum of `"completed"`, `"precondition_failed"`, `"unrecognized_screen"`, `"high_risk_approval_needed"`, `"budget_exhausted"`, `"slot_unavailable"`, or `"error"`.
  - `detail`: bounded non-blank explanation (fallible data, never authority).
  - `emissions`: required `intent` and optional `cites` (and optional future fields when adopted).
  - `summary`: optional bounded progress summary handed to the actor.

### Runner-enforced failure and custody rules

- **Sandbox or schema violation.** Per-step timeout, memory breach, illegal I/O attempt, extra/missing envelope keys, mismatched `declared_risks` length, or an unsupported schema version aborts the invocation immediately (`status: "aborted"`) and returns control to the actor without silent retry.
- **Computer delivery uncertainty.** A partial or unknown delivery receipt during a program's action batch permanently stops automated input under the [computer-control contract](../contracts/computer-control.md#native-channel). The runner never downgrades partial or unknown delivery into a resumable `yield` or retries the batch.

## Curator, async Developer, and Gate ownership split

Under the [29 November 2026 `#465` decision](../decisions/owner-decisions.md#program-runtime-spike-libraries-and-developer-split-465), program authoring and qualification separate three roles so live `40/60` knowledge curation never blocks on software engineering and qualification never leaks held-out traces:

| Role | Owned responsibilities | Hard boundaries |
| --- | --- | --- |
| **Curator** *(domain & requirements owner)* | Identifies recurring candidate procedures from observed play and writes a declarative development brief (preconditions, target observable outcome, non-goals, risk boundary, and explicitly disclosed trace fixtures) while continuing normal knowledge curation. | Never prescribes low-level algorithms or step-by-step code plans to the Developer; never blocks live `40/60` curation windows waiting on program compilation or testing. |
| **Async Developer** *(`session_kind="development"`)* | Runs asynchronously in an isolated managed `drafts/<id>/` workspace to author multi-file program code and self-tests, iterate locally with sandboxed `run_program_tests` on disclosed fixtures only, and emit a separate `curator-submission/4` program envelope (`add_program`, `revise_program`, or `cannot_satisfy`) inside a pre-reserved `C-SPEND` sub-cap. | Draft-only writes; zero direct repository publication; zero live game custody; zero access to held-out gate cohorts; zero gate-replay oracle tool. |
| **Gate** *(software qualification owner)* | Enforces structural and sandbox checks (`stored_ineligible`), `$0` unexposed passive pre-trial replay (`probationary`), exercised `#467` promotion (`eligible`), syntactic risk-class verification (`#468`), and monotonic tagged revocation (`revoked`). | Sole writer of `eligibility_state`, freeze records, and revocations; returns only terminal status and coarse reason codes. |

- **Unified exposure accounting.** Every frame or trace fixture offered to either the Curator or a `session_kind="development"` Developer is retained in projected trace manifests and counted as exposed on the branch under [prospective curator gate](prospective-curator-gate.md#evidence-identity-exposure-and-anti-gaming).
- **Staged rollout gate.** Paid Developer orchestration is deferred until `#1083`'s `$0` offline runtime and `#1060`-fixture spike passes, and any heterogeneous two-tier Curator/Developer deployment requires a budget-matched single-agent ablation before adoption.

## Refused versions and separation from dormant legacy `player-memory/2` hooks

Under [S-MIGRATION](../standards/migration.md), every reader and writer accepts an **exact allowlist of the one current schema version per format family** and refuses everything else—no compatibility shims, fallback loaders, or silent format upgrades. When `#465` migrates to `curator-knowledge/6`, `curator-submission/4`, `curator-gate/3`, `delivered-knowledge/5`, `campaign-run/15`, `curator-program/1`, `program-step-input/1`, and `program-step-output/1`:

- **Retired program and view families (all versions refused):** `player-program/*` (including `player-program/1` and `player-program/2`), `player-program-run/*`, and `program-view/*` (including `program-view/3` and `program-view/4`). `tests/test_player_view.py` already asserts that `actor_result` refuses `player-program/1` and `player-program-run/99` as `UnsupportedResult`.
- **Retired store, package, and knowledge families (all non-current versions refused, plus mixed package/export pairs):** `player-memory/*` (`player-memory/2`), `player-record/*` (`player-record/1`), `curator-type/*` (`curator-type/2`), `curator-knowledge/1` through `curator-knowledge/5`, `curator-fact/1` through `curator-fact/5`, `curator-submission/1` through `curator-submission/3`, `curator-gate/1` through `curator-gate/2`, `delivered-knowledge/1` through `delivered-knowledge/4`, `campaign-run/14` and earlier (except indexed closed-archive evaluation reads), and `player-knowledge/1` through `player-knowledge/3`. Admission preflight and spectator readers also explicitly refuse mixed package/export versions.
- **Active `curator-knowledge/5` guard (unchanged today):** Until that migration happens, `curator-knowledge/5` continues to reject any file under `programs/` or `tests/` beyond empty `.keep` placeholders (`harness/curator/gate.py:95,117-120`).

### Dormant legacy `player-memory/2` hooks in the current tree

Two read-only evidence paths still carry the word `programs` solely to read closed-archive `player-memory/2` runs (the viewer's `/api/view/run/<run>/programs` route was retired in `spectator-view/4`):

| Location | Current role | Frozen boundary rule |
| --- | --- | --- |
| `harness/trace/memory_reader.py` | Read-only sealed-store reader for historical `player-memory/2` SQLite files (including their legacy `programs` table). | Sealed-evidence reader only; confers no authoring, storage, or execution capability. |
| `harness/evaluation/core/sources.py:188` | `MemoryFacts.programs: dict[str, dict]` (`schema = 'player-memory/2'`) for closed-archive evaluation reads. | Never reused, overloaded, or extended to carry ADR 009 curator-submitted programs. |

## Active fact-store dependencies and the asserter-field rule

A future program artifact relies on these exact fields of the active [curator contract](../contracts/curator.md) (`curator-knowledge/5`, `curator-fact/6`, `schemas/curator-fact.schema.json`) and its blinded delivery projection (`delivered-knowledge/4`, `harness/player/knowledge.py`, carried forward into `delivered-knowledge/5`):

- **Repository and provenance fields (`curator-knowledge/5`):** `knowledge.json` (`schema`, `game`), tag `v<N>`, 40-hex tag `commit`, `repository_id` (`v0` commit), `provenance.json` (`frames`, `frame_clocks`, `sessions`, `branches`, `restores`, `last_admission`), and `coverage.json` (`curator-coverage/2`).
- **Fact and article fields (`curator-fact/6`):**
  - Identity and revision: `id`, article `slug` and revision `<slug>@v<N>`, optional `state_key`, `published_in`, `session`.
  - Epistemic indexing: `statement_kind` (`observation`, `state`, `outcome`, `inference`, `synthesis`), `tags`, `text`, optional `subject`, optional `when` string, optional `anchor`, optional `depiction_source_id`.
  - Scope and citations: `scope` (open axis map with software-owned `game` and optional `world`), `lineages` (world-bound), `citations` (frame source IDs), `seen`, `valid_from`, `valid_to`.
  - Lifecycle and graph flags: `lifecycle_state` (`active`, `contested`, `superseded`, `retracted`, `ended`), `stale_citations`, `needs_review`, `links` (`depends_on`, `contradicts`, `part_of`, `see_also`), `superseded_by`, `superseded_reason`, `retired`.
- **Delivered projection (`delivered-knowledge/4` -> `delivered-knowledge/5`):** Programs read delivered knowledge through the same blinded projection as the actor (`world: null`, `branch_relation`, `unverified_branch`, `shadowed_by`, `contradicted_by`, `frame_clocks`, and `history` maps), never receiving raw world or lineage labels.

**Asserter-field rule.** The active `curator-fact/6` table carries **no `asserter` field** because only one kind of asserter exists today: the curator (identified by `session`). That rule stays unchanged until a second kind of producer actually submits facts to the store under a distinct identity. Passive programs defined in this brief emit only actions, slot requests, and yields—never fact submissions—and a stop-only monitor need never assert a fact. Executing a program therefore does not by itself add an `asserter` field; if a later phase introduces a program or model-slot producer that asserts facts into the store alongside the curator, adding `asserter` belongs strictly to that coordinated migration, never speculatively ahead of it.

## Evidence standing: weak routine-recurrence evidence and no claim of need

Evidence for building induced programs remains weak across both external literature and local play records:

- **External benchmarks ([curated-programs research](../research-curated-programs.md)).** Self-generated skills scored below the no-skill baseline on all three configurations tested in SkillsBench (`-8.1` to `-11.5` percentage points); regressions cancelled `59%` of gross gains in The Regression Tax; only `15.6%` of induction turns passed execution verification in ASI, where a verified-text ablation outscored programs in memory. No read primary source tests induced program libraries on a real-time screenshot-only game.
- **Local play records.** In the sealed-trace sample recorded at ADR 009's evidence checkpoint, only one program existed (walking up 25 times, twice; [ADR 009](../decisions/009-curated-player.md#problem)). In subsequent live runs—including the [seven-day campaign (#896)](../acceptance/2026-11-22-seven-day-campaign-896.md) and the [bounded standard-build live validation (#963)](../acceptance/2026-11-25-wave3-wave4-live-validation-963.md) (`690` decisions, `$0.0051`/decision, `94.04%` prompt cache read share, `35 / 691` = `5.1%` of input batches containing any wait action)—direct actor play with curated articles and facts operated without programs, and no local measurement yet shows high-frequency, low-variance routine recurrence where program delegation would beat direct actor play at a matched failure rate.

**No claim of need.** This brief specifies the interface boundary only and authorizes no build, schema migration, or spend. It does not claim that the project needs programs now; it ensures that any future decision to test programs starts from a coherent, non-overlapping specification.

## Explicitly open choices (not decided here)

Following `#839`'s stop condition, these choices remain open and require their own design notes and owner decisions if the programs line is later opened:

- **Program language and sandboxed interpreter/runtime.** Side-by-side `$0` offline benchmarking of `CPython WASI` (`wasmtime-py`), `pydantic-monty`, and `QuickJS-in-Wasm` on macOS arm64 and Ubuntu x86_64 against `#1060` fixtures is scoped in [#1083](https://github.com/CVX-Hull/enactive/issues/1083), with a hard kill-switch before selecting a runtime or beginning any `campaign-run/15` cutover.
- **Shared library subtree (`libs/<slug>@v<N>`).** Deferred until `#469` demonstrates cross-program helper reuse beyond vendored-by-hash modules inside `programs/<slug>/` (`files`).
- **Optional semantic assessor beyond mechanical checks.** The settled `#996` contract ([prospective curator gate](prospective-curator-gate.md)) uses gate-owned mechanical checks (`confirm / reject / defer`), keeps hazard-dependent risk classes high-risk (`defer: semantic_unknown`), and requires exercised `#467` receipts across an independent later admission or cohort for `eligible`. Any future playing-system semantic assessor requires a separate owner decision and price approval.
- **Belief or uncertainty calculus.** Facts carry no belief value ([belief decision](../decisions/owner-decisions.md#no-belief-value-in-the-fact-store)); numerical belief comparison remains separate under `#677` ([belief-method comparison](belief-method-comparison.md)).
- **Capability slot taxonomy and binding calibration.** Exact slot signatures, caching keys, and two-binding escalation calibration belong to `#466`.
- **Asynchronous supervision preemption bounds and stop-only monitor anomaly rules.** Batch-boundary preemption latency bounds, frame-freshness cursors, and monitor anomaly calibration belong to `#467` and `#468`.
- **Practice-instance determinism and fork mechanics.** Remains deferred under the [practice decision](../decisions/owner-decisions.md#revisit-practice-for-program-trials-or-determinism) (`#472`).
