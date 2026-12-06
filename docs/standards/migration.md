---
owner: maintainer
review_trigger: Changes to this standard, its controls or engineering constraints
status: active
---

# S-MIGRATION One current contract, coordinated migration

Three owner principles govern this standard
([owner decision](../decisions/owner-decisions.md#zero-legacy-drag-historical-only-versioning-2026-12-04),
[P-CHANGE](../charter.md#p-change-design-for-controlled-change)):

1. Versioning exists only because sealed historical data must stay readable. Every
   compatibility reader and script is limited to read-only inspection of older data.
2. Outside that reading there are no legacy considerations, no parallel paths and no
   versioning outside Git.
3. Every choice is judged purely on technical suitability, elegance and the actual
   requirements. Legacy continuity, size of change, diff size, schema-bump avoidance and
   archive churn are never requirements unless the owner explicitly asks for them.

**One current contract.** Each boundary in project-controlled code, configuration,
storage, tooling and documentation has one current format and behavior. Remove old
readers and writers, fallback paths, deprecated aliases, compatibility shims and
downgrade negotiation in the same change that replaces them. Do not keep an old path
behind a flag or as an optional adapter. Unless the owner explicitly asks for it
(Principle 3), do not reshape a design or avoid a schema change to keep a diff small or
an old artifact usable; never add an unversioned shape hack to bypass a contract
version.

**Coordinated change.** At architecture level, identify every affected producer,
consumer, dependency and persisted format before changing a contract. At
implementation level, migrate all callers, tests, fixtures, tools and current guidance
together, and reject unsupported versions rather than guessing a format. At delivery
level, stop affected writers, preserve evidence, then deploy the coordinated set.
Unresolved actions remain unresolved; a change must never replay an input, fabricate
missing authority or discard saves.

**Downstream spectator and shared-fixture parity.** A change to an upstream producer
contract (`computer-status/*`, `campaign-run/*`, `player-driver/*`, `campaign-receipt/*`,
`player-host/*`, `delivered-knowledge/*`, `curator-runner-*`, `sleep-consolidation/*`,
`evaluation-record`) audits and migrates `harness/viewer/`, `web/app/` and the spectator
and shared test fixtures in the same coordinated change. Never mask a stale fixture with
`page.setRequestInterception()` schema rewrites or synthetic legacy keys. Never rewrite a
shared golden fixture or invert a regression assertion to match an unintended behaviour
change; a deliberate change to expected behaviour is stated in the pull request's
`## Migration` section with its contract and review disposition (`C-SPECTATOR`).

**Historical-data readers.** A reader of older sealed data is read-only. It is
isolated from the live runtime, curation, Sleep, evaluation admission and play paths,
never admits or plays from the archive, never modifies it and only derives records for
inspection. It reads exactly the versions it registers; any other old version is an
error naming the file and version. Registering a reader needs a technical need to
inspect that data, not an owner decision per session. Read-only integrity checks on
sealed evidence stay. The [evaluation contract](../contracts/evaluation-record.md#implementation-rules)
states how absent fields in archived traces are marked.

**Existing data under a new contract.** Archiving the old artifact and starting fresh
is an equal and default option beside conversion. A one-off offline conversion needs an
explicit technical need, records its inputs, outputs and validation, is never a runtime
reader or supported API, and its tooling is removed once used. Going back means checking
out the earlier source and starting from fresh stores
([procedure](../operations/migration.md)); it never enables mixed versions. Historical
reports and archived source remain immutable evidence, not supported execution paths;
their content is never edited, but a link whose target moved or was removed may be
repointed to its new home or to a commit permalink of the old file
([ADR 010](../decisions/010-streamlined-delivery.md)). Upstream-owned game saves and
upstream internals remain CDDA's responsibility: pin the chosen engine and follow its
supported save procedures; do not edit saves or remove authentic engine behavior.

**Review.** Every affected PR identifies the old and new contracts, the migrated callers
and data, the removed paths and the rejection tests, or explains why no migration
applies. Review enforces the three principles above (`P-CHANGE`): it rejects any
justification from legacy continuity, change size, schema-bump avoidance or archive
churn unless the owner explicitly asked for it, any unversioned shape hack, and any
compatibility path outside isolated read-only historical-data reading (`C-REVIEW`,
`R-TECH-DEBT`). Existing version guards, schemas and negative tests enforce known
boundaries; no static control proves the absence of unlisted compatibility paths across
all code.

[Standards index](../engineering.md).
