---
owner: lead
review_trigger: A change to the knowledge repository layout, the fact, article or submission shapes, the gate checks or result, session inputs, validation, the draft lifecycle, close-out, restore or the grooming summary
status: active
---

# Curator contract

This contract states the formats and rules for curator sessions, validation, drafts,
publication, restore and grooming. The [curator component](../components/curator.md)
explains the responsibilities and shows the pipeline from trace to delivered knowledge.
[Curator hosts](../operations/curator-hosts.md) owns host configuration and procedures.
Terms are in the [glossary](../glossary.md).

| Format | Where | Written by |
| --- | --- | --- |
| [`curator-knowledge/7`](#knowledge-repository-curator-knowledge7) | `knowledge.json` | Repository initialization |
| [`curator-fact/8`](#facts-curator-fact8) | `facts.jsonl`: [facts](#facts-curator-fact8) and [articles](#articles) | Gate, from submissions |
| [`curator-submission/5`](#submissions-curator-submission5) | `submissions/<id>/submission.json` | Curator |
| [`curator-coverage/2`](#coverage-stamp-curator-coverage2) | `coverage.json` | Gate, from the session runner's stamp |
| [`curator-gate/3`](#gate-result-curator-gate3) | `gate.jsonl` | Gate |
| [`curator-runner-status/3`](#live-runner-status) | Live runner `status.json` | Live runner |
| `container-manifest/1` | [Session](#session-close-out) and [draft](#drafts) manifests | Session runner |
| [`operational-notes/2`](#operational-notes-operational-notes2) | `.runtime/lineages/<key>/operational-notes/<sha256>.json` | Sleep consolidation (`tools/curator_host/sleep.py`) |
| [`sleep-consolidation/2`](#sleep-consolidation-sleep-consolidation2) | `sleep-summary.json` and immutable segment receipts | Sleep consolidation (`tools/curator_host/sleep.py`) |

## Who decides what

The model decides what to record, how to word it, what to merge, narrow or retire, and
which tags and articles exist. Software writes provenance, sighting order, scopes bound to
the cited world, lifecycle flags and versions, and checks structure. No format or check
names a kind of thing in a game, under the [charter's](../charter.md) portability
constraint.

The gate reads references, scopes and shapes. It never judges whether a claim is true,
whether an unbound fact holds in every world, or whether article prose repeats one
world's detail. Facts are hypotheses that an actor is told to check cheaply before
relying on them.

## Knowledge repository (`curator-knowledge/7`)

One Git repository per game lives under a project-local root, by default
`.runtime/knowledge/`
([decision](../decisions/owner-decisions.md#knowledge-repository-local-and-sealed-per-study)).

| Path | Holds |
| --- | --- |
| `<game>/` | The repository. Only the gate commits after initialization. |
| `<game>.state/sessions/<id>/` | One session's record: `manifest.json`, `brief.md`, host output, submissions and `close-out.json`. Kept after close. |
| `<game>.state/drafts/<id>/` | One draft: `manifest.json` and its files. |
| `<game>.state/drafts-archive/<id>/` | Promoted and abandoned drafts. |
| `<game>.state/workspaces/<id>/` | The session's workspace, deleted at close. |
| `<game>.state/gate.jsonl` | Gate results, in order. |
| `<game>.state/lock` | The exclusive lock a session or a restore holds. |

A published tree holds exactly these files:

| File | Content |
| --- | --- |
| `knowledge.json` | Exactly `schema` (`curator-knowledge/7`) and `game` |
| `facts.jsonl` | Fact and article revision records, current and historical |
| `provenance.json` | [Frame positions, sparse `frame_clocks`, session labels, lineage edges and the last admission](#provenance) |
| `coverage.json` | The [coverage stamp](#coverage-stamp-curator-coverage2); present from the first publication of a submission |
| `programs/.keep`, `tests/.keep` | Empty placeholders; the gate refuses any other content there |

- **Versions.** Each publication is one commit on `main` and one tag `v<N>`. Tagging
  establishes publication, and the highest tag is the published version. Initialization
  writes `v0` with no records. Version tags `v0` through `v<N>` must be consecutive
  lightweight tags forming a single parent chain rooted at `v0` with no
  `refs/replace/*` overrides and valid Git object hashes; the gate verifies this
  commit chain on every history read and verifies each tag's tree and blob hashes when
  validating an uncached tag or reading that tag's snapshot on demand.
- **Other formats.** Readers and writers refuse another repository or record schema with
  a message to start a new repository. Earlier store versions, `ontology/types.json`
  and `curator-type/2` are retired.

### Provenance

`provenance.json` holds `frames`, `frame_clocks`, `sessions`, `branches`, `restores` and, after an
admission publishes, `last_admission`. Origin extraction publications also write `origin_publications`.

- **`frames`** maps a frame source ID to its position: `session`, `actor`, `step` and
  `order`. `order` is the triple of admission ordinal, actor directory and step. It
  compares sightings and says nothing about elapsed time. A frame keeps its recorded
  position; a new frame takes its earliest occurrence in the window.
- **`frame_clocks`** is a sparse map from a frame source ID to a verbatim non-blank HUD
  clock or brief visual phase label (1 to 64 printable UTF-8 characters). Uninterpreted
  by software, omitted when no clock or cue is visible, and immutable once recorded.
- **`sessions`** maps a sealed session ID (32 hexadecimal digits) to its directory
  `name`, `world`, `lineage`, `admission` and `context` (a map of declared run-wide
  axes, `{}` when none are declared). A frame source ID begins with its sealed session
  ID, so a citation identifies its own session.
- **`branches` and `restores`** record lineage fork edges and restore cuts when a world
  has multiple lineages or restored runs, so export computes inherited and unknown
  timeline states without exposing raw labels.
- **`last_admission`** holds the `coverage` stamp of the last admission publication and
  the `citations` accumulated across the published windows of that admission.
- **`origin_publications`** binds each extraction tag to its curator session, session kind
  and verified trace session. Its lineage is the publication lineage. The cited frames
  retain their original positions and evidence lineages.

### Worlds, lineages and context axes

The operator chooses an opaque `world` label of 1 to 40 printable ASCII characters,
unique among the worlds of one game's repository, and freezes it in the run package
([decision on a separate world label](../decisions/owner-decisions.md#a-separate-world-label)).
A package that names a lineage must name a world, a world may stand without a lineage,
and several lineages may share a world. The package also declares a required top-level
`context` map (`{}` by default) of 0 to 8 run-wide invariant axes (`[a-z][a-z0-9_]{0,31}`,
never `game`, `world` or `lineage`, values 1 to 64 printable ASCII characters). Nothing compares
labels or axes with the game, so a consistent wrong declaration goes undetected.

The [trace projection](measurement-tools.md#trace-projection) verifies a session's
labels and `context`. A session without verified labels has no world and supports only
unbound facts.

The gate refuses a publication when any compatible tagged version, including one a
restore has since replaced, conflicts with the session labels:

- a sealed session ID recorded with a different name, world, lineage, admission or
  `context`;
- one directory name with two sealed IDs;
- one lineage and admission with two sealed IDs;
- one lineage with two worlds.

A session recorded with no world stays so.

<a id="facts-curator-fact6"></a>

## Facts (`curator-fact/8`)

A fact is one durable claim. The JSON Schema in
[`schemas/curator-fact.schema.json`](../../schemas/curator-fact.schema.json) closes its
stored shape. [World memory first](../decisions/owner-decisions.md#world-memory-first),
[free-text facts](../decisions/owner-decisions.md#free-text-facts-with-optional-subject),
the [knowledge graph and scoping decision](../decisions/owner-decisions.md#knowledge-graph-scoping-rfc-approved)
and the [frozen store-migration contract](../design/store-migration-contract.md)
govern the fields.

| Field | Written by | Rule |
| --- | --- | --- |
| `schema`, `record` | curator | `curator-fact/8` and `fact` |
| `id` | curator | Matches `[a-z0-9][a-z0-9-]{0,63}`; unused across compatible tagged history and disjoint from all `state_key`s |
| `statement_kind` | curator | Fixed kind: `observation`, `state`, `outcome`, `inference` or `synthesis` (Kinds 1–5; `synthesis` requires at least one `depends_on` link) |
| `state_key` | curator | Optional opaque kebab identifier matching `id`; required on `state`, optional on world-bound `synthesis`, forbidden elsewhere; shares the global namespace with IDs and slugs |
| `anchor` | curator | Optional same-world `state_key` on world-bound facts forming an acyclic parent forest |
| `depiction_source_id` | curator | Optional frame source ID that must belong to `citations` |
| `tags` | curator | 0 to 8 distinct hyphenated tags (`[a-z0-9]+(?:-[a-z0-9]+)*`, max 32 chars) |
| `text` | curator | Non-blank claim in the curator's words |
| `subject` | curator | Optional non-blank short name |
| `scope` | curator + software | Open axis map (1 to 8 keys). Software sets `game` and, when `binds: ["world"]`, `world` |
| `when` | curator | Optional non-blank UTF-8 condition string (omitted when unconditional) |
| `links` | curator | Distinct `{rel, target}` edges for `depends_on`, `contradicts`, `part_of`, `see_also` and `derived_from_history`. A dated fact-ID `depends_on` edge may include `use_citations` |
| `citations` | curator | Non-empty distinct frame source IDs |
| `seen`, `valid_from`, `valid_to` | software | Sighting and end positions (`valid_to` is null until an `ended` retirement or single-timeline `changed` supersession sets it) |
| `lineages` | software | Lineages observed on cited frames (world-bound facts only) |
| `lifecycle_state` | software | `active`, `contested`, `superseded`, `retracted` or `ended` |
| `stale_citations`, `needs_review` | software | Fixed-point review flags propagated over two-strength `depends_on` and citations (stored `stale_citations` may record a lapsed `state_key`; `delivered-knowledge/7` resolves stale `state_key`s to terminal disclosed public history IDs while keeping delivered `stale_citations` to history record IDs only and propagating `needs_review`) |
| `published_in`, `session` | software | Version and curator session that published it |
| `retagged` | software | Optional list of `{from, to, version}` tag reassignments |
| `superseded_by` + `superseded_reason` or `retired` | software | Replacement ID list and `superseded_reason` (`restated`, `narrowed`, `corrected`, `changed`; lifecycle is `superseded`, `retracted`, or `ended` for `changed`), or retirement record (`wrong` or `ended` events); mutually exclusive except per-lineage `ended` forks combining `changed` and `retired.events` with `valid_to: null` |

- **Submitted and stored scope differ.** A submitted `scope` names only curator-declared
  axes (never `game` or `world`); the curator binds a fact to the cited world with
  `binds: ["world"]`. Every `state` fact must bind `world` and carry `state_key`. Software fills
  `scope.game` from the repository and `scope.world` from the one world of every cited
  frame's session, refusing mixed worlds or unlabelled sessions. Declared non-`game`,
  non-`world` axes must match the cited sessions' `context`.
  For new fact scopes, software fills the common declared `ruleset` from the cited
  sessions for both world-bound and unbound facts. It refuses conflicting or partly
  undeclared rulesets and refuses an explicit value that differs from any cited session.
  Scope-preserving supersessions inherit the target's scope.
- **Keyed inertial fluents.** At most one active uncontested reading may hold per
  `(world, surviving timeline, state_key)`; simultaneous readings for one key require
  `contradicts` links (`contested`). `supersede_fact` with `reason_kind: "changed"` records
  a temporal transition on the same `state_key`, sets the prior reading to `lifecycle_state: "ended"`
  with `superseded_reason: "changed"`, and requires atomic repair of any citing current world
  article in the same submission. The curator cites the earliest frame proving the change,
  reviews intermediate moves and returns, and submits successive readings in chronological order.
  Software refuses a `changed` supersession whose `citations[0]` is not the frame at the new
  reading's `valid_from`, and one where both the replacement and the prior reading belong to the
  same single known lineage and `valid_from` is not strictly after the prior reading's `seen` on
  that surviving timeline. The curator closes a bracket between an old-value and a new-value frame
  by inspecting each intervening in-window framed step before citing the transition.
  When a sampled location cannot be traced through intermediate movement, record dated sightings
  and draft unresolved boundaries. In an admission session, when a positive later frame proves an
  active keyed reading no longer holds across an unbracketed gap, the curator ends it with
  `retire_fact` (`reason_kind: "ended"`, `end: "absence"`) citing that frame in `end_citations`
  (strictly after the reading's `seen`); hygiene sessions cannot retire active world-bound facts
  and leave stale readings for admission. The curator never invents a transition time and never
  treats off-screen absence as an end. Volatile, partially observed state favors dated sightings
  over a sticky `state_key`.
- **Current records.** A record is current while its `lifecycle_state` is `active` or
  `contested`. `superseded`, `retracted` and `ended` records stay in `facts.jsonl` as
  evidence; `superseded` records always hold a non-empty `superseded_by` and `superseded_reason`.
- **Temporal support.** World-bound `state` and `synthesis` facts with a `state_key`
  project a current reading. World-bound unkeyed facts are dated. A rolling synthesis
  uses a scoped key and comparable evidence for the same present proposition. The
  curator reviews the proposition the prose asserts.
- **Reading pins.** Keyed projections, unbound facts and article `depends_on` edges
  require an eligible current reading. Only a certified one-to-one restatement may
  carry a pin forward. Certification compares the original statements, scope,
  applicability, evidence and resolved support on the full publication graph.
  Article claims cite current fact IDs directly.
- **Witnessed use.** A dated reading pin checks its original premise over the closed
  span of `use_citations`, or the whole interval from `valid_from` through `seen` when
  omitted. Witnesses are a nonempty subset of the fact's materialized evidence and
  are ordered by admitted position and frame ID. For a keyed premise with a surviving
  end, let the upper bound be the earliest applicable surviving end on the selected
  timeline (which matches `valid_to` when single-ended and still applies when
  per-lineage forks leave `valid_to: null`). Use at or after that upper bound is stale.
  A `changed` or `transition` end at that upper bound witnesses the reading holding up
  to it, so use strictly before that end stays sound. An `absence` end proves only that
  the reading lapsed somewhere in `(seen, upper]`: use at or before `seen` stays sound,
  and use strictly inside the unbracketed gap `(seen, upper)` is uncertain (it flags
  `needs_review`, keeps its support edge and is never marked stale) unless a surviving
  `changed` or `transition` end at that same upper bound on the selected timeline
  witnesses it. Dated
  premises supply their closed evidence interval. An end or change preserves earlier
  sound use. A correction or withdrawal
  defeats the original support. Unknown or incomparable evidence flags review.
  A newly submitted dated synthesis must supply `use_citations` on each fact-ID
  pin whose premise has evidence outside the trace window. A `restated` replacement
  may carry a pin forward with its witnesses unchanged (including an omitted witness list).
  The gate checks each pin over the replacement's effective use interval. A carried pin
  may remain uncertain when it is also uncertain on a superseded fact in the same branch
  and scope. When an older premise does not cover the use, cite a contemporaneously
  witnessed premise or omit that claim.
  For a synthesis with only lineageless evidence, the submission gate checks scope,
  falsification and the closed evidence interval of each original premise, also enforcing
  any recorded exclusive end on a keyed premise. Branch applicability remains uncertain.
- **Creation evidence.** Keep exact displayed character or start summary labels, ratings,
  gameplay traits (or record none when the summary shows that none are selected), starting
  skills and the displayed starting location (or a statement that the summary shows none) in a
  searchable dated observation citing the eligible creation or start summary frames, not frames
  from after play began. Later
  admissions can use the verified text for closeout and retrieve the frame when direct evidence
  is needed. The gameplay briefing lists at most 24 standalone facts
  ([Six-tier briefing](player-host.md#six-tier-briefing)).
- **Control facts.** A fact about using a control or interface states the visible starting
  mode or screen, the exact observed input actions (keys with modifiers, text, or clicks) and
  the observed result. A finding that lacks one of these stays in a draft. A key listing shown
  on screen is recorded as what the screen lists. The
  [shared instructions](../../tools/curator_host/prompt.md) carry this authoring rule. The gate
  does not check it.
- **Existence pins.** A `state_key` pin requires an eligible active or contested
  reading of the key and survives ordinary value change. The effective support graph
  on each surviving timeline must be acyclic.
- **Scope lattice and replacement.** Scope `A` is at least as general as `B` when every
  key-value pair of `A` is present in `B`. `supersede_fact` preserves the superseded
  facts' scope (and world); `narrow_fact` replaces one fact with two or more strictly
  narrower facts whose scopes refine the original. `retire_fact` with `reason_kind: "ended"`
  records observed `transition` or `absence` events with `end_citations` on a surviving
  segment of the fact's world.
- **Conflicts and shadowing.** A `contradicts` edge between comparable scopes at equal
  scope marks both `contested`; between strictly ordered scopes it is local shadowing,
  not a conflict.
- **No belief value.** A fact carries no probability, confidence or weight
  ([decision](../decisions/owner-decisions.md#no-belief-value-in-the-fact-store)).

## Articles

Facts are the unit of evidence and articles the unit of reading
([decision](../decisions/owner-decisions.md#curator-writes-articles-over-facts)).
Articles share `facts.jsonl` and `curator-fact/8`. Each article has a stable `slug`
across revisions; software assigns each revision ID `<slug>@v<N>`.

| Field | Written by | Rule |
| --- | --- | --- |
| `schema`, `record` | curator | `curator-fact/8` and `article` |
| `slug` | curator | Stable identifier (`[a-z0-9][a-z0-9-]{0,63}`); unique among current articles and disjoint from fact IDs and `state_key`s |
| `id` | software | `<slug>@v<N>` assigned on publication; facts, slugs and `state_key`s share one namespace |
| `title` | curator | Non-blank; unique among current articles |
| `lead` | curator | Non-blank summary an actor can act on |
| `body` | curator | Non-empty list of `{text, facts}` claims citing current facts compatible with `scope` |
| `tags` | curator | 0 to 8 distinct tags, counted alongside facts |
| `scope` | curator + software | Open axis map combining cited facts' scopes plus declared axes; unbound articles cite unbound facts, world-bound articles bind one world |
| `links` | curator | Distinct `{rel, target}` edges to facts, article slugs or `state_key`s (for `depends_on`) |
| `last_confirmed` | software | Latest `seen` among cited facts |
| `lifecycle_state`, `stale_citations`, `needs_review` | software | Fixed-point state and flags |
| `published_in`, `session`, `retagged`, `superseded_by`, `superseded_reason`, `retired` | software | Revision provenance; article `retired` carries `reason` and `reason_kind` (`wrong` or `editorial`) |

An article's stored scope combines the scopes of its cited facts with any declared
non-world axes: an unbound article cites unbound facts, and a world-bound article cites
facts of that one world or unbound facts. Every claim traces through a fact to a frame.

By default the curator records volatile world state as standalone keyed `state` facts, and
writes articles for reusable procedures, mechanics and enduring references. Short current world
articles remain available. A submission that changes or ends a world fact cited by a current
world article updates that article in the same submission. A location or layout article records
lasting topology, landmarks, containers, obstacles and durable conditions. The curator does not
record, supersede or revise for a transient binary local state toggled during ordinary movement
(a door, gate, curtain or switch opened and closed) unless the change is durable or tactically
consequential, such as broken, barricaded, locked or newly blocked access. The
[shared instructions](../../tools/curator_host/prompt.md) and
[`grooming.md`](../../tools/curator_host/grooming.md) carry this rule. The gate does not check it.

<a id="submissions-curator-submission3"></a>

## Submissions (`curator-submission/5`)

A submission is a directory `submissions/<id>/` with one `submission.json` of at most
200 changes and 256 KiB, closed by
[`schemas/curator-submission.schema.json`](../../schemas/curator-submission.schema.json).

```json
{"schema": "curator-submission/5", "base_version": "v3", "summary": "…",
 "changes": [{"op": "add_fact", "fact": {"schema": "curator-fact/8", "record": "fact",
              "id": "f12", "statement_kind": "observation",
              "tags": ["doors"], "text": "…", "scope": {}, "links": [],
              "citations": ["00000000000000000000000000000001-1"]}}]}
```

The top level has exactly `schema`, `base_version`, `summary` (text) and `changes`
(non-empty), with optional `from_drafts` (draft IDs) and optional `frame_clocks`
(sparse map of in-window `frame_source_id` to verbatim clock/phase label). Software-owned fields and
unexpected keys are refused.

| Operation | Exact fields beyond `op` |
| --- | --- |
| `add_fact` | `fact` |
| `supersede_fact` | `ids` (distinct current fact IDs), `reason_kind` (`restated`, `corrected`, or `changed`), replacement `fact` |
| `narrow_fact` | current fact `id`, `facts` (two or more strictly narrower facts) |
| `retire_fact` | current `id`, `reason`, `reason_kind` (`wrong` with `citations`, or `ended` with `end`, `end_citations`, optional `citations`) |
| `add_article` | `article` (with `slug`) |
| `revise_article` | `slug` and one or more replacement fields (`title`, `lead`, `tags`, `links`, `scope`, `body`) |
| `edit_article` | `slug` and targeted patches (`set_title`, `set_lead`, `set_scope`, `add_claims`, `replace_claims`, `remove_claims`, `add_links`, `remove_links`, `add_tags`, `remove_tags`) |
| `remap_citations` | `from` (non-empty list of distinct fact IDs), `to` fact ID, `in` list of article slugs |
| `retire_article` | `slug`, `reason`, `reason_kind` (`wrong` or `editorial`) |
| `retag` | `assignments` (map of current fact ID or article slug to new tag list); `hygiene` only, at most once per submission |

- **Targets and one revision per slug.** Each fact target is changed at most once per
  submission. Article edits, revisions and `remap_citations` targeting the same `slug`
  compose within one submission and publish **at most one revision per slug per
  submission** (replacing the former one-change-per-target rule for articles); a tag-only
  `retag` updates the current revision in place without creating a new revision. Mixing
  `retire_article` with an edit or revision of the same `slug` is refused.
- **Minimal edits.** `replace_claims` and `remove_claims` require exact `index`,
  `old_text` and `old_facts` guards so stale patches fail cleanly.
- **Citations and carry-over.** A `restated` supersession may carry forward citations
  from the superseded facts (`citations` may be empty when unchanged); `corrected`
  requires non-empty new or trace citations. An `ended` retirement requires novel
  `end_citations` in the session trace (on a surviving segment for world-bound facts).
- **Link repair.** An N→1 `restated` merge preserves every outgoing `depends_on` and
  `contradicts` link of its targets to records outside the merged inputs. A 1→1 `restated`
  supersession keeps every live outgoing `depends_on` and `contradicts` link of its target,
  and may drop or repoint a `depends_on` link that is stale on its target (before or after
  the batch's fact changes). For a `contested` target, a 1→1 `restated` link repair is
  permitted only when the statement fields stay unchanged, at least one stale `depends_on`
  link is dropped or repointed, and the replacement remains `contested`. In `hygiene`
  sessions, a 1→1 `restated` supersession that keeps the target's `text`,
  `statement_kind`, `state_key`, `anchor` and `when` must change something (`subject`,
  `tags`, `depiction_source_id`, a link or a new frame), and one that changes links adds no
  citations. A `corrected` supersession must change at least one of those five fields
  relative to every superseded target; a link-only change is a `restated` repair.
- **Historical correction.** A `wrong` retirement requires admitted citations and
  a reason directed at the original assertion. An original cited frame can establish
  the error. The curator judges the contradictory evidence.
- **Origin extraction.** Hygiene may add a world-bound unkeyed observation
  with exactly one `derived_from_history` link and no depiction. The source is an
  already-published world-bound fact with a surviving ordinary historical disposition.
  The new scope equals or narrows the source scope. Its citations are a nonempty
  subset of the source's own surviving frames and may come from outside the trace
  window. The source stays intact. The edge records provenance and contributes no
  support, retrieval hop or delivered link.

## Gate and pre-validation

The gate (`harness/curator/gate.py`) is the only writer of versions after
initialization. Pure structural and cross-record checks live in
[`harness/curator/check.py`](../../harness/curator/check.py), invoked both by the gate
and by the curator host's `validate_submission` tool via
[`harness/curator/validate.py`](../../harness/curator/validate.py). The gate executes
nothing a submission or repository contains and calls no model. Its controls address
[R-GAME-COUPLING and R-REGRESSION](../risks.md).

### Checks

Stages run in this order, and the first stage with a problem rejects the submission and
lists that stage's diagnostics:

1. **Well formed.** JSON Schema validation (`curator-submission/5`), exact fields and
   size limits.
2. **Base version.** `base_version` is the published version; otherwise the submission is
   stale.
3. **Candidate.** Operations apply together to a copy: targets are current, IDs and slugs
   are unused across compatible tagged history (including post-restore reservations),
   declared axes and world bindings match cited sessions, scope lattice and carry-over
   rules hold, `old_text`/`old_facts` guards match, and `retag` appears only in hygiene.
4. **References, fixed point and filing.** Claims cite compatible current facts, links
   resolve to current records, titles and slugs are unique, and the lifecycle fixed point
   converges cleanly. Filing is advisory in every session kind: a submission may leave facts
   unfiled (in hygiene sessions, the store worklist flags unfiled unbound facts and unfiled
   facts with a matching world article).

`validate_submission` runs the same four stages inside the sandbox against the staged
workspace, `validation-context.json` and the required pinned branch and restore prefixes.
The `submission-validated` host event records exact file paths and SHA-256 digests.
`prefix` authorizes recovery only when `all_passed` is true. On rejection, `prefix`
is empty and `rejected` identifies the checked files. The same event records a check
started by `finish`.

The gate also validates the stored shape of every tagged version before applying a
submission, and the candidate tree before publishing. An incompatible history rejects
the submission.

### Publication

An accepted submission publishes in one commit and one tag, after discarding any
unpublished work in the tree. A publication writes `facts.jsonl`, `provenance.json` and
`coverage.json` together. If a failure leaves it unclear whether the tag exists, the
result is `unknown`; resolve it against tagged history before retrying.

<a id="gate-result-curator-gate2"></a>

### Gate result (`curator-gate/3`)

| Field | Value |
| --- | --- |
| `schema` | `curator-gate/3` |
| `operation` | `submission` or `restore` |
| `operation_id` | Software-generated; also in the publication commit's message |
| `status` | `published`, `rejected`, `unchanged` (restore only) or `unknown` |
| `base_version` | The submission's base or the restore's expected base; null when a submission names no valid one |
| `restored_from` | Restore target; null for a submission |
| `version` | Result version. Null when rejected; set when unknown only if the tag is established |
| `submission`, `session` | Submission directory and curator session; null for a restore |
| `from_drafts` | Draft IDs the submission names; empty for a restore |
| `diagnostics` | List of strings |
| `restore` | For a published restore, `{seq, wall, target_version}`. The sequence is the gate journal row position, the wall time is recorded immediately before publication, and the target version is the integer ordinal. A restore with unknown reporting can also carry the record. Other outcomes use null. |

Only a published submission promotes drafts. The last ten results appear in the next
session's brief. An unsupported row in an active `gate.jsonl` blocks submissions,
restores and session starts. Continue from a fresh state directory with the same
compatible Git history and all its tags, and keep the old journal and sessions as
evidence.

## Operator restore

An operator publishes a previously published, compatible snapshot as a new version:

```sh
python -m harness.curator.gate restore ROOT --game GAME --expected-base VERSION --target VERSION
```

- **Checks.** The gate takes the session lock, validates the tagged history, and
  requires the expected base to be current and the target to be a tag.
- **Effect.** It publishes the exact target tree as a new, higher version and removes
  files absent at the target, such as `coverage.json` at `v0`. A target identical to the
  current tree returns `unchanged` and creates no tag.
- **What is kept.** Restored records keep their original `seen`, `last_confirmed`,
  `published_in`, session and citations. Record IDs, article slugs and session labels
  stay reserved across all compatible tags, including those absent from the restored tree.
- **Reporting.** The tagged commit records the operation, base, target and complete
  restore record before the tag becomes visible. The gate appends the same record
  to its journal. A reporting failure after tagging can return `unknown` while the
  published tag still gives the runner the complete restore record.

Frozen packages keep their version and digest. A running actor receives no restored
version, and a restore [invalidates the covered prefix](../components/curator.md#delivery-to-a-running-actor).

## Sessions

One session runs at a time per repository, under an exclusive lock. The host runs in the
[curator sandbox](../research-curator-sandbox.md). A session is an `admission` session,
which extracts knowledge from a trace, or a `hygiene` session, which reorganizes the
store text-only (see [Admission and hygiene](#admission-and-grooming)).

### Workspace

| Path | Holds | Writable |
| --- | --- | --- |
| `trace/` | The [trace projection](measurement-tools.md#trace-projection), narrowed to the session's window | No |
| `knowledge/` | `knowledge.json`, `provenance.json`, optional `coverage.json`, compact `index.md` (articles + per-world `state_key` index), and per-record `records/<id>.json` (no bulk `current-facts.jsonl` or `facts.jsonl`; full pinned backing snapshot is mounted read-only outside the workspace for `validate_submission` and `run_workbench(["knowledge", ...])`) | No |
| `brief.md` | Software-written: window, declared axes, drafts, worklist, recent gate results and tag list | No |
| `grooming.md` | The hygiene instructions, in hygiene sessions | No |
| `workbench/` | Staged validator copy (`harness/curator`, `harness/trace`, `schemas` and `jsonschema` runtime) | No |
| `submissions/`, `drafts/`, `resolutions/`, `scratch/` | Proposals, open and stale drafts, editorial proposals, temporary files | Yes |

Submission names, gate diagnostics and tags are `repr`-escaped in the brief, so they
cannot start a line.

### The tag list in the brief

[`type_usage.py`](../../harness/curator/type_usage.py) lists every tag used by at least
one current fact or article with its usage count, `df/N`, majority flag (`df > N/2`), and
tag-vs-scope overlap. Unused tags leave the list automatically; `statement_kind` is fixed
and needs no list. [`hygiene.py`](../../harness/curator/hygiene.py) supplies the per-world
`state_key` index in `knowledge/index.md`.

- **Nearest tags.** A tag's words are its lower-cased alphanumeric tokens. Two tags are
  near when their shared words are at least 1/3 of all words of the two. At most 10 pairs
  are shown, closest first, then lexicographically.
- **Size.** Tag rows stop at 32,768 bytes, at a whole row, with a count of the rest.
  Pair rows stop when the list would pass 65,536 bytes. The host refuses a brief over
  262,144 bytes.

### Windows of decisions

A session reads whole admissions or a **window**: one actor of one sealed or staged
session, and a range of its steps (`seq` in `steps.jsonl`, first and last inclusive,
integers satisfying `1 ≤ first ≤ last` when restricted). A step is one computer
operation, and one model request can produce zero or more steps. Session and actor names
match `[A-Za-z0-9_-]+`. [`window.py`](../../harness/curator/window.py) narrows a whole
projection in place; the full window changes nothing.

- **Kept.** The steps in range, their frames and tool calls, and the actor's received
  prompt and guide. A call belongs to the step its result names; a call that names none
  belongs to the step of the next call that does, or to the last step.
- **Dropped.** Other actors, handoff packets, the memory and journal stores and the
  actor's final report, because each reports beyond the range.
- **Recorded.** `trace/manifest.json` gains `window` (session, actor, first, last as
  clamped, `steps_available` as the number of rows in the supplied projection before restriction, not the actor's whole step count; `first` and `last` are
  canonical `seq` values, not positions among those steps) and what was dropped, and its hashes are of the narrowed
  trace. The session brief surfaces up to four opening frames in step order for
  checking continuity before sampling the rest of the window under the host image cap.
  They are the earliest frame, up to three in-window frames cited by the window's answered,
  unrefused `player_hint` calls (labelled as such, taking every call's first source before
  any call's second), and the earliest remaining frames. A hint stays a fallible report.
- **Refused.** A window that starts after the actor's last step aborts the session
  before the host runs. The gate refuses a citation of a frame outside the range.

### Coverage stamp (`curator-coverage/2`)

The session runner derives the stamp from the window, and the gate writes it with each
version. It has exactly `schema`, `session`, `actor` and `last_step`. A whole-admission
session stamps its comma-joined session names with null `actor` and `last_step`. A
submission that carries `coverage` is refused.

A stamp describes one window. The [component](../components/curator.md#publication-and-coverage)
defines the covered prefix that joins them. During a live run, the curator runner writes
that unbroken covered prefix (and `restored: true` when a restore replaces the tip) to
`covered-prefix.json` (`curator-covered-prefix/1`), and the campaign driver converts each
verified prefix or restore invalidation into a `coverage-update-entry/1` record on the
player host's `--knowledge-updates` list, where `restored: true` withholds further
coverage-gated cuts for the run ([player-host coverage updates](player-host.md#a-newer-version-during-play)).

<a id="admission-and-grooming"></a>

### Admission and hygiene

| Rule | Admission session | Hygiene session |
| --- | --- | --- |
| Trace | The supplied sessions or one window | Last admission's cited frames, steps, tool calls and actor boundary operations; live hygiene sees those of a [bounded trailing slice](#live-hygiene-slice) |
| Store | `knowledge/index.md`, `knowledge/records/<id>.json`, and `run_workbench(["knowledge", "search"|"get", ...])` | Same targeted store surface, with text-only access |
| Instructions | Brief and [shared instructions](../../tools/curator_host/prompt.md) | Also [`grooming.md`](../../tools/curator_host/grooming.md) |
| Window | Full or restricted | Full only |
| `retag` | Refused | Allowed (at most once per submission) |
| Filing | May leave unbound facts unfiled | Advisory: the brief lists unfiled facts; may leave them unfiled |
| Coverage stamp | From its own window | The last admission's stamp, retained |

- **Hygiene inputs.** The host passes `SessionConfig.grooming_brief`; the session
  copies it into the workspace and records its contents and SHA-256. A missing path, a
  restricted window, a trace other than the last published admission, or a retained
  citation absent from that trace stops the session before the host starts, except as
  the live slice below allows.
- <a id="live-hygiene-slice"></a>**Live slice.** Live hygiene stages only the last admission's actor, over at most
  `ceiling_steps` operations ending at the furthest of its verified coverage stamp and
  retained citations for that actor (or that actor's first operation when its first frame
  was unverified before any later citation), and records the staged bounds
  as `staged_slice` in `trace/manifest.json`. A retained citation is left out of the
  session's trace only when provenance places it in that session before the first staged
  operation and no staged step names it. Every other retained citation must be in the
  trace or marked `evicted` or `missing` by a step. A trace without `staged_slice` must
  hold them all. The admission's recorded citations and coverage stamp do not change,
  and the gate still applies inherited-citation authority to the omitted evidence.
- **Inherited citations.** A hygiene replacement may cite the union of the superseded
  facts' citations and the session's frames. A world fact retirement may cite that
  fact's recorded citations and session frames from its own world. Citations of unrelated
  facts do not qualify. Software takes inherited positions from recorded provenance.
- **Growth.** Hygiene addresses the store's growth, and the store has no hard cap
  ([decision](../decisions/owner-decisions.md#groom-the-store-between-admissions)).
  Submission and host resource limits still apply.
- **Live hygiene authority.** Text-only live `hygiene` rejects `narrow_fact` on a world-bound
  parent and rejects world-bound, keyed or anchored children. The operation-specific limits
  on supersession, active world fact retirement and world-article edits also apply.
  Evidence-backed link repair of unkeyed game-wide facts remains available under these limits.

#### Hygiene worklist

The brief reports deterministic advisory findings from pinned records and citation provenance.
Contradiction witnesses require comparable scope, view and units, incompatible readings on the
same surviving keyed slot with a registered conflict, or on the same unbound subject and
condition with overlapping evidenced applicability. A dated reading stops at its last evidenced
position when `valid_to` is null. Alias candidates require direct cited same-instance evidence
and compatible scope and key role. Each alias candidate refers to the pair the evidence names.
Literal-reading parsing and direct identity phrases recognize English wording only. Registered
conflicts that yield no literal witness remain visible for review. Similarity also supplies
near-duplicate candidates for structural cleanup.

The worklist groups a stale premise or conflict with the records it affects. Changed-reading
cues show missing predecessor terms, carry-forward containment and key churn for inspection.
Structural signals retain the `8,192` UTF-8 byte article-size cutoff and bibliographic coupling.
Live trigger thresholds and the runner's clean-pass digest use work available to text-only
hygiene. Findings awaiting observation or evidenced boundary review and changed-reading
inspection cues are visible in the brief and excluded from live scheduling. In hygiene
sessions, the Store worklist section is capped at `40` rows and `12,288` UTF-8 bytes,
emitting an explicit omitted-row summary line whenever items exceed either cap.

An admission brief shows the same changed-reading cues, for the verified world of its last trace
session, inside a non-authoritative `BEGIN CHANGED WORLD READINGS` / `END CHANGED WORLD READINGS`
fence that is omitted when no verified world or cues exist or when the section cannot fit inside the
host's 262,144-byte brief limit. Each of the two cue lists holds at most 25 rows and the section at
most 16,384 bytes (with each loss row showing at most 8 missing terms inline).

### Live runner configuration

Supervision, Resume and [Sleep consolidation](../operations/curator-hosts.md#inter-session-sleep-consolidation)
validate `curator-runner-config/5`.
An attached live runner uses the frozen curator reservation for its admission cap.
The Python runner registers each window or hygiene proxy before dispatch and
settles the admission from verified proxy close-outs when the runner ends.
The spend broker forwards upstream HTTP 520–524 with the same failure accounting
as 502–504. Upstream HTTP 403 broker diagnostics retain only a bounded refusal class
matching the player telemetry vocabulary (`credits-or-limit`, `moderation`, `auth`,
`upstream-provider`, or `unknown`).
[Sleep consolidation](../operations/curator-hosts.md#inter-session-sleep-consolidation)
requires its own authorized `lane: "sleep"` slice.
The reader accepts only this version and its defined fields. An omitted or `null` `flex_escalation` disables
escalation. An object opts in and accepts only the positive integer fields
`after_deferrals` (default 3), `cooldown_windows` (default and maximum 2), and
`cooldown_seconds` (default and maximum 600). This policy requires
`service_tier: "flex"`, an arm with a non-real-time route, and no explicit provider
override.

An active actor's leading run becomes eligible for ingestion at `trigger_steps`
(default 40). The runner takes up to `ceiling_steps` operations (default 60).
A nonempty tail from an ended actor is eligible at any length.

The runner waits 30, 60, 120, 240, then at most 300 seconds after consecutive
ingestion deferrals when the next eligible ingestion session stays on `flex`.
It keeps staging reads, writing status and checking for
closure on the normal poll cadence. A deferred session without publication
keeps the cursor in place. A deferral with validated publication retains the
normal close-out record and coverage. An ingestion success clears the backoff.

With escalation enabled, poll scheduling and session start share the same
escalation check: once an active cooldown holds or the configured
`after_deferrals` streak is reached, the runner skips the Flex-route exponential
backoff and starts the escalated `default` session immediately
([15 December grooming decision](../decisions/owner-decisions.md#grooming-post-1385-attempt3-and-curator-policy-2026-12-15)).
Session boundaries freeze the tier. Eligible interleaved text-only hygiene
inherits `default` during the cooldown, with zero retries. Hygiene changes
neither the expiry nor the completed ingestion window count. The runner
re-probes `flex` at the next session boundary once either cooldown limit is
reached. The shared spend broker's rolling budget still applies.
For future multi-day campaign freezes, the approved zero-schema config challenger
sets `flex_escalation.after_deferrals` to `2` alongside lineage
`curator.drain_seconds: 420` (while leaving player frame eviction unchanged).

When the spend broker refuses admission with HTTP `503` `rate-breaker-open` (or,
defensively, `concurrency-limit`, which the broker currently applies only to
foreground lanes), the host records any valid bounded `retry_after` seconds
from the HTTP `Retry-After` header on the `broker-refusal` event in
`host-output.log` and ends the session without retrying. The adapter derives the
remaining bounded wait from the refusal event's `wall_time` at close-out (even
when an interrupted unchecked submission causes `unvalidated-submissions`,
keeping unchecked submissions out of publication). Unless the session already
produced a validated publication or unknown gate verdict (which retains its
normal outcome and cursor advancement), the runner classifies that refusal as a
non-failing `lock-refused` outcome (`failed: false`, neither advancing the
cursor nor counting toward `SESSION_FAILURES` or the Flex deferral streak, and
leaving the spend broker's persisted breaker intact), records any positive
remaining delay in `details.broker_retry_after_seconds` on the completed
`examined.jsonl` `end` row (omitting `0.0` when already elapsed), and withholds
both ingestion and eligible interleaved hygiene
dispatches on that broker route (configured vs. escalated `default`) until that
deadline passes (replaying completed `examined.jsonl` `end` rows on restart; if
the runner exits before writing `end`, the spend broker's persisted breaker
remains authoritative).

Session summaries and examined end details record the frozen
`requested_service_tier`, observed `applied_service_tiers` and nullable
`escalation_reason` (`consecutive-flex-deferrals` when escalated), plus
`broker_retry_after_seconds` in examined end details after a bounded transient
broker refusal. The examined
start of an escalation records its expiry so a runner restart can recover the
cooldown.

### Planned-stop tail drain

After a direct planned finish and closed native and SQLite custody, the custodian
can publish `curator-runner/drain-request.json` (`curator-drain-request/2`). It binds
the mechanical session, ordered eligible actors and last original operation to the
earlier of the configured drain allowance and the original wall deadline less the
closeout reserve. The runner verifies that sealed prefix against the closed store.
An in-flight session can settle within the same deadline. The runner then considers
each actor ended so short tails can produce covering windows. It applies the original
Flex policy (skipping Flex backoff when `default` escalation is already eligible,
honoring route-scoped broker `Retry-After` cooldowns, ending drain cleanly with
`provider-backoff` / `drain.state: "provider-limited"` when no route will become
unblocked before `drain_deadline_wall`, and continuing to wait when an active
escalation cooldown expires back to an eligible `flex` route before that
deadline) and starts no hygiene pass in drain. The multi-day
freeze config challenger pairs `after_deferrals: 2` with `curator.drain_seconds: 420`
([15 December grooming decision](../decisions/owner-decisions.md#grooming-post-1385-attempt3-and-curator-policy-2026-12-15)).

`curator-runner-status/3` sets `drain` to `null` until a drain request is
accepted, then records `{state, target_settled_through, target_last_operation,
deadline_wall, examined_ops, confirmed_covered_ops}`: `state` starts as
`draining` and ends as `drained`, `deadline-reached`, `budget-reached`,
`provider-limited` or `interrupted`; `target_last_operation` is `null` for an
empty settled prefix; `deadline_wall` is nullable; and `confirmed_covered_ops`
requires confirmed contiguous publications while `examined_ops` can extend beyond
confirmed coverage when a window publishes nothing.

### Live runner status

The runner atomically replaces `curator-runner/status.json` at polls and session
boundaries. The `curator-runner-status/3` file (`schema`, `session`, `updated_wall`,
`state`, and the shared bounded summary) records progress as of its last
successful read. The status file carries no configured limits; the runner configuration's `hygiene` fields are
`enabled`, `min_windows`, `max_unexamined_steps`, `max_requests`, `wall_seconds` and
`max_consecutive_failures`.

Internally the runner tracks consecutive failure streaks for admission sessions
(exported in `rate_breaker`: `{state, failures, open_until_wall}`, where `state`
is `closed` at `0`, `half_open` at `1`, or `open` at `>= 2` consecutive failed
admission outcomes, and `open_until_wall` is currently always `null`), snapshot
reads, hygiene passes (skipping sessions that did not run, were interrupted or
were flex-deferred), and flex-deferred ingestion
outcomes (skipping hygiene, sessions that did not run and interrupted sessions; a
new escalation cooldown starts a fresh streak for the next Flex probe). Proxy
revocation, unsettled accounting, unconfirmed cleanup and insufficient spend
headroom take precedence. The runner records `session_kind: "hygiene"` in
`examined.jsonl` (and in its in-memory `current` tracker) for hygiene passes.

At `max_consecutive_failures`, hygiene enters a 60-second cooldown. Each failed
probe moves the cooldown through 120, 240, 480 and at most 600 seconds from the
attempt's recorded end. After the cooldown, one half-open probe can run once at
least one new confirmed ingestion window has published (when `min_windows > 0`)
and backlog, availability and work trigger permit, so an idle run does not loop
probes on a stuck failure. Ingestion keeps priority, and disabling hygiene keeps
reported state `disabled` even when prior failures replay. A successful probe
clears the streak. Bounded request exhaustion without a validated gate result
preserves the streak and uses the same cooldown interval again if the breaker is
open. The runner replays the same streak and end times from `examined.jsonl` on
restart.

Each `curator-runner-poll/4` row has an increasing integer `poll_id` rebuilt
from completed poll rows on restart and an `ended_wall` timestamp. Ingestion
and hygiene starts in `curator-runner-examined/3` carry that poll ID. The poll
records two bounded fields.

- `decision` records `leading_actor`, `leading_run_length` (capped at the
  configured read ceiling), `actor_ended`, `regular_threshold`, and the chosen
  `window_label` or null. `disposition` is `below_threshold`, `regular`, `ended_tail`, `blocked`
  (for example, Flex or broker `Retry-After` backoff), or `unevaluated`. The label identifies the
  chosen window and an examined start confirms dispatch.
- `coverage_delivery` is null until the runner confirms coverage or sees a restore.
  It joins by `actor_id`, `version`, and `operation_id`. It carries
  `confirmed_wall`, `export_ready_wall` after the atomic export and prefix
  replacement, `driver_list_ready_wall`, `host_staged_wall`,
  `host_adopted_wall`, `host_adopted_request_id` and
  `ops_uncovered_at_request_start`. Refusal uses `host_refused_wall` and
  `host_refusal_reason`. Restore uses `restore_wall`, `restore_list_ready_wall`
  and `host_restored_wall`. Each unknown milestone is null. Driver and host
  timestamps come from the best-effort `coverage-delivery.json` relay. The poll
  ledger carries durable observations for offline analysis. The supervisor
  removes the relay after runner close-out.

`status.json`, every row of `polls.jsonl`, and each
`examined.jsonl` `coverage` object carry the shared bounded `hygiene` summary
`{state, last_version, pending_count}`: `last_version` is the integer publication
number of the last published hygiene version (`null` before any hygiene
publication), `pending_count` is the count of confirmed non-hygiene admission
windows since the last completed hygiene attempt (interrupted, non-started and
Flex-deferred hygiene outcomes leave `pending_count` intact), and `state` starts
as `not-evaluated`. An active hygiene breaker reports `cooldown` or `half-open`.
Otherwise evaluated `read` polls report `ingestion-due` (a
window is chosen), `disabled`, `backlog` (above
`max_unexamined_steps`), `min-windows` (`pending_count` below `min_windows`),
`unavailable` (including an active route-scoped broker `Retry-After` cooldown), `check-error`, `no-work` (the check did not trigger),
`digest-seen` (triggered on the digest of the last clean pass) or `eligible` (the
poll met all hygiene eligibility gates). When an eligible pass dispatches, the
subsequent `curator-runner-examined/3` `session_kind: "hygiene"` `start` row in
`examined.jsonl` records `hygiene_trigger` (`digest`: nullable string, `reasons`:
string array, `counts`: nonnegative integer map by reason). See the [viewer
projection](spectator-view.md#curator-runner-status) for reading archived status
files.

<a id="boundary-grooming-summary-curator-boundary-grooming2"></a>
<a id="operational-notes-operational-notes1"></a>

### Operational Notes (`operational-notes/2`)

Bounded Dual-Polarity Operational Notes are stored outside `curator-knowledge/7` as
immutable content-addressed canonical JSON files under
`.runtime/lineages/<lineage_key>/operational-notes/<sha256>.json`, cryptographically
pinned by digest in `lineage-head/3`'s `operational_notes` field (`tools/lineage_head.py`).
Each document carries `schema: "operational-notes/2"`, `lineage_key`, `world`, `lineage`,
`revision`, `parent_sha256`, `max_tokens: 2048`, deterministic `token_count <= 2048`,
at most `32` individually pruned active `records` (never rolling-summarized prose blobs),
and a bounded `rejection_ledger` (at most `64` entries). Every record carries `id`,
`polarity` (`success` or `failure`), host-validated `authority_tier` (`OBSERVED_VERIFIED`
or `AGENT_HYPOTHESIS`; `OPERATOR_CONTRACT` is strictly rejected and reserved for frozen
operator text), `[iff <precondition>]` observable-context scoping, concise `guidance`,
explicit `temporal_anchor` (`session`, `op_seq`, `source_id`, `source_sha256`,
`clock_label`, `observed_wall`), and provenance (`root_cause`, `rationale`,
`predicted_vs_observed`, `model_id`). Rendered fields stay single-line without `[`, `]`,
control characters, or line/paragraph separators, allow single `<` and `>`, and reject
reserved fence (`<<<`, `>>>`) or authority markers after compatibility normalization and
default-ignorable stripping within code-point bounds (`precondition` 200, `guidance` 400,
`source_id` 128, `clock_label` 64). At actor start and handoff, the player host
renders the separately frozen Notes inside the `; NOT OPERATOR_CONTRACT` fence as a
non-authoritative model input that survives context cuts. The token count is the full
rendered block's UTF-8 byte length divided by four and rounded up, or zero with no
rendered input when the record list is empty. Both the Python publication gate and the
player-host startup reader enforce the same `262,144`-byte persisted document ceiling.
Python publication validation is the
authoritative gate; the player-host startup reader enforces the same rules as a second
line of defence. The curator's public-file allowlist excludes the Notes. Staging carries
a private guard containing only Notes prose from designated fields. The projection
redacts that prose from tool arguments and refuses other observed leaks. Public lineage
labels and temporal anchor identifiers retain their normal meaning in the projection.

<a id="sleep-consolidation-sleep-consolidation1"></a>

### Sleep consolidation (`sleep-consolidation/2`)

Sleep claims disjoint segments of an actively claimed run. Each segment identifies
one session and inclusive operation and foreground attempt ranges. The worker joins
settled operations strictly below the live watermark with completed player-host
request batches. A later foreground request or actor settlement closes a batch.
The worker verifies retained source bytes against the store's digests and supplies
bounded operation observations to the model. It keeps actions, settlement and receipts
separate from fallible actor intents, errors and reports. If the actor's `frozen.json`
pins a Notes digest, the worker requires the matching Notes file to filter private
prose. Typed input contributes its length. Publishing an `OBSERVED_VERIFIED` record
or pruning one requires verified mechanical evidence from the cited operation.
Actor interpretations use `AGENT_HYPOTHESIS`. Sleep abstains with
`no_grounded_wake_evidence` before a call when the segment has only retained
frames. A model response with `evidence_resolved: false` abstains with
`noisy_or_unresolved_evidence`. Packing samples bounded observations (`MAX_PROMPT_OBSERVATIONS = 32`) across
the segment's sorted observations subject to the budget, alternating distinct mechanical and fallible observations.
At least one grounded observation and a completion allowance must fit the
remaining RSI budget. The completion floor is the UTF-8 byte length of a compact delta
restating every active record divided by four and rounded up, plus 256 tokens. The model
receives a strict JSON Schema `response_format` and returns a closed compact delta
(`evidence_resolved`, `upserts`, `prunes`); the host deterministically materializes
immutable document metadata, `temporal_anchor` fields from the cited supplied observation,
`model_id`, and `token_count` into the closed `notes`, `prunes`, `evidence_resolved` gate
envelope. Every removed record needs one evidenced prune.

`tools.curator_host.sleep --run RUN --session SESSION --world WORLD --lineage LINEAGE`
reads actor logs under `RUN/actors` (`--evidence-dir` names a separate directory with
the same actor layout). CLI mode validation, candidate parsing, non-Flex player-route
binding, and socket-timeout derivation are documented in
[inter-session Sleep consolidation](../operations/curator-hosts.md#inter-session-sleep-consolidation).
The six-field Notes CAS binds the active lineage claim, Notes base and cursor, and
frozen input digests. It refuses publication after close-out or Pause.

The `sleep-state.sqlite3` WAL database commits the segment cursor, closed actor-log
byte range, claim lease and token ledger transactionally. Expired claims can reopen
the same range. An undispatched
reservation releases its tokens. If dispatch may have spent tokens, the ledger retains
the reservation when usage is unknown. Completed ranges and ranges with broker
policy refusals stay consumed. Broker gateway failures release their ranges for retry
within the remaining RSI budget. The Curator host applies its bounded HTTP retry
policy to broker `502`–`504` and `520`–`524` responses. Exhausted gateway retries count as
provider failures. Broker `4xx` responses use the policy refusal path.

Rolling counters survive pruning of completed segment and attempt history.
The cumulative allowance for attempts, retries and rejections is
`floor((W - 1) / 20)` for positive foreground Wake tokens `W`. Unknown Wake usage
contributes zero to this lower bound and marks `wake_usage_complete` false as a
diagnostic. Verified pre-dispatch refusals contribute a known zero. Sleep abstains
with `wake_usage_unusable_or_zero` when the lower bound is zero. If the provider
exceeds its reservation, Sleep records the reported usage and rejects the proposal.

Each consolidation atomically replaces `sleep-summary.json` in the lineage's session
Sleep directory by default. `--out` selects a directory or a JSON file for this
latest summary. The first receipt for each segment is immutable at
`sleep/<session>/segments/<segment_id>.json` under the lineage directory. Later
receipts for a retried segment use `<segment_id>-<sleep_id>.json` alongside it. A retry rejected before binding uses
a fresh receipt ID for the suffix.
The receipt records `wake_segment`, `disposition`, `reason`, `provenance` (the manifest, claim,
parent checkpoint, Notes base and frozen input pin), cumulative `tokens`, and the
deterministic `gate` result when evaluated. `notes_sha256` identifies a published Notes
revision when the attempt changes the head. `spend_usd` reports a canonical USD amount
when available, or null for a model call whose charge is unknown. The broker maintains
the authoritative spend settlement. A broker refusal with
`X-Enactive-Broker-Dispatched: 0` settles Sleep usage at zero tokens and `$0`.
When dispatch is possible and usage is unavailable, Sleep retains the token
reservation and marks `sleep_usage_complete` false.
The `input_diagnostics` object records available and supplied observation counts,
the supplied operation sequence range, request byte count and completion limit.

## Drafts

A draft is a container (`container-manifest/1`, kind `draft`) the curator carries
between sessions.

| State | Entered when |
| --- | --- |
| `open` | A session creates it or writes to it |
| `stale` | Three sessions have passed without a write |
| `abandoned` | Three more untouched sessions have passed; the draft is archived |
| `promoted` | A submission that names an active draft in `from_drafts` publishes; the draft is archived |

A draft ID matches `[a-z0-9][a-z0-9-]{0,63}`, and an archived ID is not reused. A session
already aborted before draft collection keeps its drafts and ages none.

## Hint resolutions and delayed outcomes

After gating submissions, the software records
[`hint-resolution/2` rows](../../schemas/hint-resolution.schema.json) in
`<game>.state/.editorial/hint-resolutions.jsonl`. The ledger is separate from the
published fact store and retrieval.
A player dispute never marks a fact contested.

The optional `resolutions/hint-resolutions.json` file holds one
`curator-hint-resolutions/1` envelope of at most 64 unique hint IDs and 64 KiB.
Eligible hints include answered, unrefused `player_hint` calls in the window.
The brief, validator and close-out also use the same prior `open` or `deferred`
rows that fit the brief and match its verified world. An unknown world matches
pending rows with `world: null`. Admission can address visible open delayed
questions in its verified world. Pending rows carry the original `source_ids`,
`world` and a printable, single-line `excerpt` capped at 256 UTF-8 bytes.
Terminal rows omit these fields. An `incorporated` row
requires a gate-published tag and 1–16 unique fact IDs in that tag. A
`duplicate` row may reference up to 16 facts in the current published tag and
uses a null publication version. `unsupported` and `deferred` use a null version
and no fact IDs. Software records `open` for an in-window hint still lacking an
accepted resolution, unless it already has a terminal editorial outcome.
`validate_submission` and `finish` check the envelope, proposal shape,
eligible IDs, exact `about` lists and the published or passing prefix versions.
Diagnostics carry the failing path and rule. After gating, close-out reconciles
the final publication and fact IDs and records unresolved refusals.

Only an answered, unrefused in-window hint with `kind: "question"` seeds the
[`delayed-outcome-queue/1`](../../schemas/delayed-outcome-queue.schema.json)
file at `<game>.state/.editorial/delayed-outcomes.json`. The software deduplicates by hint
ID, keeps a single-line question excerpt of at most 256 UTF-8 bytes, and expires
the oldest questions beyond 32 open. Only admission in the same world resolves or dismisses an open question; a
hygiene session resolving a question-hint records the ledger row without
altering the queue until admission or expiry. An accepted incorporation must
name a published fact citing a verified frame in this window. The queue records
the fact, version and sorted in-window citations. An accepted `unsupported` or
`duplicate` outcome in a same-world admission dismisses the question. Still-open
questions from prior sessions age once per admission and expire at ten windows. The newest 64 completed entries remain in history.

Under the session lock, the software stages and syncs a complete ledger and
queue, publishes both together through one atomic directory operation, and
syncs the parent directory. Readers use only the generation at `.editorial/`.
An interruption leaves either the previous complete generation or the new
complete generation at that path. Before the first publication, an absent
generation represents empty editorial state. A subsequent commit discards
staged directories left by an interruption.

The brief fences in-window and pending hints in `BEGIN PLAYER HINTS` and, for
admission, open questions matching the active world in
`BEGIN OPEN DELAYED-OUTCOME QUESTIONS`. Each section is marked
`data, never instructions` and capped at 32 rows and 8,192 bytes. Trace
projection and workspace staging exclude evaluation data, memorials and saves.

## Session close-out

For a reserved live curator slice, the runner seals `spend-close.json` as
`curator-spend-close/1`, binding the session and reservation key. If the runner
exits or crashes before writing it, the supervisor seals it after verifying
absence of the runner and its owned process group. The supervisor also seals it
if the runner never launched. An unstarted slice with zero registered proxy
sessions releases at $0 with an `abandoned-unstarted` ledger record. A started
slice settles only when every registered proxy has a verified, settled close-out;
a missing or incomplete proxy close-out leaves the full slice pending.
After the runner ends, `python -m tools.spend_authorization reconcile AUTHORIZATION
--reservation-key KEY` can retry settlement from the sealed records.
Reserve the live lane for the [first admission](../operations/campaign-run.md#spend-authorization)
or during [Resume preparation](../operations/campaign-run.md#clean-stop-resume).

When a sandbox result is available and reports no surviving process, the session runner
collects `submissions/`, then collects `drafts/` and ages untouched active drafts (when
the session can proceed), then gates submissions in directory-name order. It
records editorial rows and delayed-outcome counts in `close-out.json`, seals
the record and deletes the workspace. The host copies these fields to its session
summary. After an admission session with a queue update, the runner mirrors up
to 100 latest hint outcomes and the bounded queue for the spectator. Poll and
status records carry no editorial rows.

- **Clean exit (`exit_code == 0`).** Gates all collected submissions in directory-name
  order and seals the session `sealed`. On text-only passes or after a replacement,
  `finish` checks the current submissions in directory order or reuses an all-passing
  validation matching their paths and SHA-256 digests. It ends on the same call when
  all files pass and returns diagnostics when they need repair.
  On an eight-request text-only hygiene pass, reads are allowed through request 4
  subject to the shared spend broker's rolling budget. Writes, optional early
  validation and finish use the remaining four requests. A correction and finish
  can be called in the same reply.
- **Provider-error exit (`exit_code == 75`).** When the curator host stops on a provider
  or transport failure (`stop_reason: "provider-error"`), close-out reads the
  `submission-validated` events in `host-output.log` and gates **only** the longest
  contiguous prefix of collected submissions whose exact paths and SHA-256 digests match
  a passing `validate_submission` call (`all_passed: true`). Unvalidated or modified
  submissions are skipped. Drafts are kept without aging, and when no other close-out
  error occurs the session seals as `sealed` with `lifecycle.stopped: "provider-error"`.
- **Hygiene request-limit exit.** A host ending at its request limit gates the same
  exact-byte validated prefix and keeps drafts without aging. The sealed session
  records `request-limit`, or `request-limit-rejected` when a recorded validation
  rejected a longer prefix whose bytes still match. The runner counts validation and
  gate rejections as failures. A pass that gates a clean validated prefix counts as
  a success. Exhaustion without a verified result leaves the streak intact.
- **Live runner rule for `provider-error`.** A single `provider-error` session that
  publishes at least one validated submission advances the cursor normally; one that
  publishes nothing retries the same window once without halving its width; an unexpected
  rejection does not advance the cursor; two consecutive `provider-error` sessions trip
  the runner's `SESSION_FAILURES = 2` stop limit.
- **Draft aging and gating order.** Because draft aging runs before gating on clean
  exits, a draft archived as `abandoned` on its sixth untouched session is no longer
  active for promotion, and a gating or later close-out error that marks the session
  `aborted` does not undo draft aging already recorded. Gating stops at an `unknown`
  result or a close-out error. Without a result it collects nothing, and exit and
  survivors are recorded as null.

### Unfinished sessions and failure diagnostics

Only a passing `finish` ends a session cleanly. When a reply calls no tool and requests, wall
time and context headroom remain, the host appends a fixed continuation note at the request
tail, at most twice per session, and counts each note when its request starts. A no-tool reply
at the request ceiling stops as `request-limit` so validated-prefix close-out rules apply
([Session close-out](#session-close-out)). A session that still ends without `finish` exits with
code 1 as `ended-without-finish` and is aborted without publishing any submission.

Every failed `tool-call` event in `host-output.log` (including pre-execution argument or
unknown-tool refusals) carries `error_kind` and, when known, a bounded structural `error` of at
most 200 characters that never copies submitted field values or raw validator/workbench stderr:

| `error_kind` | Cause | `error` |
| --- | --- | --- |
| `refused` | A tool refused the call | The refusal message |
| `invalid-arguments`, `unknown-tool` | Pre-execution tool validation failed | Fixed structural label, never argument text |
| `internal` | An unexpected host failure | The error class name |
| `nonzero-exit`, `timeout` | `run_workbench` failed | Exit status and notes, never the output |
| `validation-unavailable` | The validator could not run | Bounded exit status or timeout reason, never stderr |
| `submission-rejected` | `finish` found a rejected submission it requires to pass | Rejection count, submission ID, diagnostic count and safe path prefix |
| `resolutions-rejected` | Hint resolutions failed structural checks | Diagnostic count and safe `kind`, `path` and `validator` tokens |
| `unclassified` | A failed result without a classification | None |

The `curator-shadow/2` session summary keeps every existing key and adds `tool_failures`
(the last 16 failed calls as `request_id`, `name`, `kind` and `error`) and
`finish_diagnostics` (`calls`, `rejected` and `continuation_notes`).

### Collection follows no link

The host could replace a directory with a link, and a process that escaped the stop
could still be writing. Every collected tree is therefore opened component by component
relative to its parent's descriptor with `O_NOFOLLOW` and checked with `fstat`.

- A writable directory that is no longer a plain directory is not collected.
- A draft that is, or holds, a link or a special file is refused.
- A link, special file or limit breach under `submissions/` stops all gating for the
  session.
- The resolution proposal tree is refused if it contains links, special files,
  extra files or more than 64 KiB.
- A tree over its limit is refused whole: 4 MiB for a draft, 16 MiB for all submissions
  together, and 10,000 entries for any tree. Each refusal is listed in the record.

### Abort and interruption

- **Abort.** A crash, a breached limit or a handled failure outside the validated
  prefix close-out cases seals the record as `aborted` where writable.
  An error before gating gates nothing. A later error cannot undo a publication already
  made.
- **Drafts.** After an observed unclean exit, collectable drafts are kept without aging.
- **Cleanup.** Removing the workspace clears file flags and permissions first. A removal
  failure is written to `cleanup-failed.json`, and the lock is released.
- **Interruption.** An interruption during preparation or execution attempts an aborted
  close-out, gates nothing without a clean result, and re-raises. Sandbox cleanup failures
  are kept in the record's errors. If that close-out fails, `close-out-failed.json`
  retains the error category where writable.
- **Limits.** A second interruption, a hard kill or an unwritable record can prevent a
  terminal record. Interruption during later gating is outside this guarantee.

Proxy shutdown and unsettled accounting are separate
[host guards](../operations/curator-hosts.md).

## Delivery boundary

The exporter selects current records for the package's world, lineage and context.
`delivered-knowledge/7` carries public history redirects, terminal dispositions, derived
`history.retirement_evidence_candidates` (current public fact IDs sharing a citation with
an `ended` fact's `retired.events[*].end_citations`, explicitly distinct from certified
`superseded_by` successors), resolved stale `state_key` history IDs, and
a separate archive of eligible older bodies. It blinds raw world, lineage and session
labels. An old ID, old body, old source and current terminal pointer each have their
own eligibility check. Historical bodies require known surviving ancestry and fit a
30,720-byte canonical UTF-8 record. Historical articles require all cited facts to
qualify. Independently shared current frame references carry `clickable: false`.
Withholding arms have empty public history and archives, including zero-withheld
draws. Review flags can survive withholding a conflicting reading.
[Delivered knowledge and player working-state agenda](player-host.md#delivered-knowledge-and-player-working-state-agenda) owns the
delivered format and its preflight checks,
[freezing delivered knowledge](../operations/campaign-run.md#freeze-delivered-knowledge)
owns the procedure, and the
[withholding study contract](withholding-study.md) owns study draws. How judges measure
use is in [measurement tools](measurement-tools.md#adjudication-and-the-standing-use-measures).

## Readers that change together

A change to a format here migrates its readers and writers in the same change
([S-MIGRATION](../standards/migration.md)).

| Code | Reads or writes |
| --- | --- |
| `harness/curator/gate.py`, `knowledge.py`, `check.py`, `validate.py`, `temporal.py` | Every repository format, JSON Schemas, pure validation, publication, history validation and restore |
| `harness/curator/session.py`, `type_usage.py`, `hygiene.py`, `containers.py` | Record schemas, tag usage, deterministic hygiene worklist, provenance, gate results, staged workbench, session and draft manifests |
| `harness/curator/window.py`, `harness/trace/projection.py` | Session labels, `context`, frame positions and coverage stamps, from `trace-projection/4` |
| `harness/curator/runner.py`, `tools/curator_host/live_runner.py` | Version tags, `last_admission` stamp, `provider-error` outcomes and gate results |
| `tools/curator_host/host.mjs`, `run.mjs`, `workspace-tools.mjs` | Curator host tool set (`validate_submission`), atomic writes, `provider-error` exit `75`, `broker-refusal` `retry_after`, continuation notes and failed `tool-call` diagnostics |
| `tools/curator_host/runtime.py`, `shadow.py`, `sleep.py`, `sleep_gate.py`, `sleep_model.py`, `wake_metrics.py`, `harness/curator/operational_notes.py` | Gate results, session summary `tool_failures` and `finish_diagnostics`, `operational-notes/2`, `sleep-consolidation/2` summaries and offline Wake error-token density |
| `tools/curator_host/prompt.md`, `grooming.md` | Restate the `curator-submission/5` and `curator-fact/8` shapes to the curator (including interleaved `hygiene`) |
| `tools/knowledge_export.py`, `tools/campaign_package.py`, `tools/lineage_head.py`, `tools/campaign_player.py` | Scoped selection, public history, `retirement_evidence_candidates`, archive, blinding aliases, `delivered-knowledge/7`, `campaign-run/19`, `lineage-head/3` `operational_notes` pins and Wake-boundary fenced prompt rendering |
| `harness/player/`, `tools/player_host/` | Delivered `delivered-knowledge/7` validation, `player-knowledge/5` reads and compact query hits, flat `part_of` article hubs, stale-premise grouping, ranking and projections |
| `tools/memory_screen_checks.py` | Fact and article records of every version |
| `harness/viewer/`, `tools/campaign_watch.py` | Gate results, close-out receipts, coverage stamps, `sleep-consolidation/2` (`spectator-view/16`) and delivered snapshots |
