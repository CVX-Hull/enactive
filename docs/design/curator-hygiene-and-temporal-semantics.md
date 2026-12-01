---
owner: lead
status: historical
replacement: docs/contracts/curator.md
date: '2026-11-30'
scope: Curator temporal support, historical reads, origin extraction, and hygiene
---

# Curator hygiene and temporal semantics

This completed design records the decisions leading to the temporal support migration. The [curator contract](../contracts/curator.md) describes the implemented behavior.

## At a glance

- **Runtime at design time.** The store used `curator-fact/6` and `curator-knowledge/5`. Its current-support checks could flag dated claims when a premise later changed. `delivered-knowledge/4` and `player-knowledge/4` could redirect a superseded ID without returning its original body.
- **Approved target for curator hygiene and temporal semantics (`#1089`).** Dated claims retain support from the evidenced use of a premise. Keyed projections require eligible current support. The player can explicitly recall eligible historical records. The hygiene worklist groups actionable findings by their evidence. [owner decision](../decisions/owner-decisions.md#curator-temporal-support-historical-read-and-hygiene-1089)
- **Delivery order.** Improve the current worklist, live-hygiene guard and authoring rules first on `curator-fact/6` (zero schema bumps), then land the temporal-type store, pre-projection certified delivery wire, historical read archive and origin extraction in one coordinated fresh-world `S-MIGRATION` cutover aligned with `#1094` (`campaign-run/15`, `player-host/14`, `delivered-knowledge/5`, `player-knowledge/5`, `curator-fact/7`, `curator-knowledge/6`, `curator-submission/4`). [curator hygiene and temporal semantics research](../research-curator-hygiene-and-temporal-semantics.md)

## Evidence for the target

The sealed-history audit found that all 16 stale `depends_on` edges, four in the `#1060` continuous-memory campaign and 12 in the `#1084` post-wave live validation, pinned keyed `state` readings from unkeyed dated `outcome` or `synthesis` records. Fifteen premises later `changed` and one `ended`. The audit found zero `restated` cases and zero keyed fluents with expired support. In `#1060` at `v38`, grooming wrongly retired `brazier-wait-wet-cold-outcome` to clear a stale flag. The `#1084` audit reported full citation-span containment for 10 of 12 edges. The independent critique and a direct check of the sealed `v30` endpoints found nine of 12, with a third multi-frame owner starting before one premise. Both readers found all 12 premises valid at the owner's `seen`. The claim's latest sighting alone cannot identify its use of each premise. [Sealed store history](../research-curator-hygiene-and-temporal-semantics.md#sealed-store-history-and-temporal-support)

The sealed audit ranked `rowan-starting-skills-and-proficiencies` → `rowan-fabrication-two` and `morgan-vale-initial-condition` → `morgan-fabrication-two` first for lost content in their respective campaigns. In `#1084`, the second-ranked transition replaced a full inventory with a partial view at predecessor containment `0.280`. The audit replayed all ten `#1084` build-origin queries. Each returned ten hits and missed the actual creation ratings. `history.replaced` carried a successor but omitted the old body. [Origin retrieval replay](../research-curator-hygiene-and-temporal-semantics.md#origin-retrieval-replay)

The sealed worklist audit confirmed zero of 51 emitted contradictions (11 and 40 by campaign) and zero of 18 emitted aliases (four and 14). The four `#1084` live hygiene passes published articles only and cost `$0.1066` rounded, across 30 HTTP 200 `flex` requests. Consecutive-edge Jaccard scoring missed the `a23-locker-area-supplies` area-to-locker shift at the tested cutoff and falsely flagged Rowan's water bottle as its contents changed. The campaigns establish false discoveries among emitted pairs. Positive empirical recall remains unmeasured. [Worklist and live hygiene audit](../research-curator-hygiene-and-temporal-semantics.md#worklist-signal-quality)

## How published evidence reaches the worklist and player

Boxes show logical responsibilities. Arrows show how evidence and decisions flow within the curator and delivery boundaries. The [curator contract](../contracts/curator.md#delivery-boundary) owns the implemented publication interface during the transition.

```mermaid
flowchart TB
  accTitle: Curator temporal support and delivered history
  accDescr: Tagged records retain dated claims, keyed projections and original provenance. A branch-aware resolver checks their supports. The worklist groups unresolved witnesses for review. The exporter certifies equivalence before visibility projection and delivers current knowledge and an archive for explicit lookup. Eligible store history on the surviving branch can supply provenance for new origin observations through the gate.
  store["Temporal-type store<br/>Dated claims and keyed projections"]
  support["Branch-aware support resolver"]
  worklist["Hygiene worklist<br/>Witnesses and affected dependents"]
  gate["Curator publication gate"]
  subgraph delivery["Delivered and player-read boundary"]
    certify["Certify equivalence on full lineage"]
    project["Project eligibility for the adopted cut"]
    current["Current reads, briefings and Strategic Board"]
    archive["Scoped archive for explicit historical reads"]
  end
  store -->|"Records and provenance"| support
  store -->|"One eligible historical record for origin extraction"| gate
  support -->|"Review findings"| worklist
  worklist -->|"Actionable proposals"| gate
  gate -->|"Accepted publication"| store
  support -->|"Eligible support and transitions"| certify
  certify -->|"Certified transition results"| project
  project -->|"Current records and qualified history metadata"| current
  project -->|"Eligible original bodies and disposition"| archive
```

## Temporal types and live hygiene authority

In the target `curator-fact/7` and `curator-knowledge/6` store, a keyed `state` or keyed `synthesis` is a current projection with an open lifetime on its surviving timeline until evidenced termination. A witnessed change boundary is exclusive for the old reading on that branch. A reading pin from a current projection requires current eligible support. A rolling reserve synthesis requires a `state_key` and evidence for the common current assertion. A compilation of sightings at different times is a dated claim when the evidence establishes only those sightings.

An unkeyed world-bound `observation`, `outcome`, `synthesis` or `inference` is a dated claim. For a reading pin $f \to g$, the evidenced use of $g$ by $f$ must fall within $g$'s admitted applicability on the same surviving timeline. In `curator-fact/7` and `curator-submission/4`, each `depends_on` link on a dated world-bound record carries an optional `use_citations` array naming a non-empty subset of the owner's own `citations` (gate-checked for membership in `f.citations`). When `use_citations` is omitted, the resolver evaluates conservatively against the owner's full citation span `[valid_from, seen]`—which equals the exact single frame for single-citation records and flags multi-frame records whose premise began mid-span unless `use_citations` pins the specific supporting frame(s). Positions order observations within the admitted timeline. Game time and continuous applicability need their own evidence. Ordinary later `changed` or `ended` preserves a sound past use. `corrected`, `retracted`, or an unknown or incomparable branch defeats certification of that use and flags `needs_review`. Surface uncertainty where timing or a restore cut is unknown. A null `valid_to` alone does not establish an open lifetime on a given branch.

An existence-only `state_key` pin still checks current eligible existence. A dated assertion about past existence cites a historical witness. Use a shared branch-aware support resolver for the gate's stored review flags and the export. Replace the historical retirement guard for the belief-method and retirement work (`#677`) once temporal review and explicit correction are in place. A historical retirement as wrong requires evidence against the original assertion. [Current historical retirement contract](../contracts/curator.md#submissions-curator-submission3)

Close the live-hygiene world-bound guard gap in [`narrow_fact`](../../harness/curator/check.py#L1086) alongside the existing operation-specific limits. General text-only live world-bound link repair is rejected; existing explicit evidence-backed link repair during operator-initiated boundary grooming ([curator submission contract](../contracts/curator.md#submissions-curator-submission3)) remains available for genuinely unsupported current projections once `curator-fact/7` removes false stale flags on dated claims. A certified one-to-one equivalence resolves lazily, preserving original support without rewriting pins. Dropping a conjunct can invent a justification. Repointing across `changed`, `corrected` or `ended` can make a different value or source appear to have supported the claim. Even a unique narrower successor establishes at most scope compatibility. When an unsupported current claim needs a fresh observation, carry the original pin and its reason for review.

## Durable origins and explicit historical reads

Author durable origin details as dated `observation` records and completed milestones as `observation` or `outcome` as appropriate. Keep those facts out of mutable `state` values. Corrections can withdraw or replace an interpretation while preserving the original published record.

At the adopted publication, `delivered-knowledge/5` and `player-knowledge/5` make eligible superseded and ended bodies available in a scoped archive. Historical mode supports exact old-ID lookup and bounded explicit key or topic history. Results return the original text, observed position or evidenced time, disposition such as `changed`, `ended`, `corrected` or `retracted`, and a separate eligible successor pointer when available. Withdrawn claims carry their disposition. A history query returns recorded observations, with gaps where intervening state is unknown.

Apply branch, restore, scope, withholding and source-disclosure eligibility to lookup, indexing, hit counts, pointers and citation metadata. Historical citations visible to the player confer no authority to click a source. A historical read leaves current premise status unchanged. Keep archive bodies out of default search, briefings, routine deltas and handoff state. The archive adds storage and indexing cost. A bounded explicit result enters the tool tail on demand and adds no bodies to the cached key-value (KV) prefix.

In `curator-fact/7` and `curator-submission/4`, live or boundary hygiene may extract a durable origin fact as a new dated `observation` from one eligible historical record in the store's own surviving-branch history (governed by curator branch and lineage eligibility, not the player-facing withheld delivery archive). Attach a dedicated source-record provenance link (added in `curator-fact/7` / `curator-submission/4` so it neither violates closed link enums nor creates a stale `depends_on` edge) and inherit only a subset of that source record's cited frames with their recorded positions, bypassing the current-window frame check strictly for that declared subset. Limit the text to what that record supports. Stronger claims need separate eligible evidence. The extraction leaves the original historical record intact.

## View-scoped keys and cross-view evidence

Give each replaceable proposition one `state_key` for its observation domain. Anchor related keys under the entity key for discovery. A recurring carried-inventory count and an accessible-consumables count can change independently and have different meanings for omissions. Record one-off partial sightings as dated `observation` records. Page and window numbers alone do not earn keys.

Cross-view invalidation requires explicit player-visible evidence against the named old reading, such as witnessed consumption from an identified carried stack. End the reading when evidence establishes the change, or flag it for recheck when the available evidence leaves the change unresolved. Preserve the last full inspection in the historical archive. A `complete` flag authored by a model grants no destructive supersession authority. Completeness of one domain would still leave its overlap with another domain to be evidenced. [Outside evidence and adversarial cases](../research-curator-hygiene-and-temporal-semantics.md#cross-game-counterexamples)

## Witness-based hygiene worklist

The deterministic advisory worklist in [`hygiene.py`](../../harness/curator/hygiene.py) ships first on `curator-fact/6`. It consumes the pinned record index and eligible evidence. Its findings guide inspection and proposals through the gate.

| Signal | Required evidence and handling |
| --- | --- |
| Contradiction | Use a conditional functional dependency (CFD) witness. Require the same exclusive `(world, timeline, state_key, when)` slot, or the same unbound `(subject, when)` slot, plus comparable scope, views and units and incompatible values. Compare supported overlapping valid-time intervals where applicable. Dated claims use closed evidenced spans, even when stored `valid_to` is null. Unknown co-validity yields no contradiction diagnosis. Because the gate already refuses co-live same-key disagreement without an explicit conflict link, keyed slots only surface already-registered contests (which remain a single witness) while unbound slots catch unlinked prose conflicts. |
| Alias | Require evidence of same-instance identity with compatible scope and key role. Suppress same-anchor sibling templates that only share a class or label. Similar wording or a shared frame alone supplies no identity witness. Candidate pairs create no transitive union-find closure. |
| Content loss and churn | On `changed`, use predecessor content missing in the successor and current facts, key churn and carry-forward containment as advisory inspection cues. A missing creation detail or full-view component merits inspection. A frequently refilled bottle can legitimately produce many low-containment changes. Consecutive-edge token Jaccard is rejected as a referent-drift detector. |
| Unresolved review | Emit one item per unresolved witness with affected dependents attached. Reconsider it when relevant evidence or scope changes. Awaiting-observation items cease to trigger repeated text-only passes. |

## Strategic Board premise equivalence and key refinement

The Strategic Board settlement (`#1088`) owns premise labels and propagation. Current [export history](../../tools/knowledge_export.py#L522) compresses transitions into `{reason, by}` and can call a many-to-one merge `restated`. A single successor pointer or a count of visible predecessors cannot distinguish the merge after projection or withholding. The [current gate](../../harness/curator/check.py#L993) also permits one-to-one `restated` edits to text, evidence or support. A raw reason string therefore cannot certify Board `ok`. [Strategic Board premise evaluation](strategic-working-memory.md#premise-evaluation)

Compute certification against the full transition graph before export projection. Require a verified one-to-one transition preserving admitted premise content, applicability and resolved support. Export the eligible equivalence result without revealing hidden predecessor IDs. A certified transition contributes `ok`. A merge or uncertified one-to-one edit contributes `uncertain` for value-tracking pins. Correction, retraction, or loss of an eligible premise applies the Board's `stale` rules. Current uncertainty and eligibility still apply at the endpoint. Combine a chain using the Board's monoid homomorphism $h(pq) = \max(h(p), h(q))$ over `ok < uncertain < stale`. Thus `A → B → A` stays `uncertain` for the old value stamp even if the final text matches. The latest adopted snapshot is authoritative after cuts, resume and delta overflow.

Defer first-class `split_key` morphisms. When decomposing a coarse fluent, keep a source-backed current identity reading on the existing entity key and publish properties with their own support on anchored child keys. Publish together where atomicity is needed. The entity reading keeps existence pins live. The old composite value stamp becomes `uncertain` through `changed`, and the player can rebind to the child proposition used. If eligible identity continuity fails and the key has no current reading, existence is `stale`. A surviving child supplies no automatic evidence of parent continuity.

## Offline delivery and cutover

### Worklist, authoring, and hygiene guard fixes

Keep `curator-fact/6`, `curator-knowledge/5`, `delivered-knowledge/4`, `player-knowledge/4`, `player-host/13`, and `campaign-run/14` unchanged (zero schema bumps, stored support semantics preserved). Update `harness/curator/hygiene.py` with the witness-based worklist, close the `narrow_fact` world-bound live-hygiene guard gap in `harness/curator/check.py`, and adopt view-scoped key and durable-origin authoring rules in curator prompts/briefs. Update the worklist and live-hygiene sections in [the curator contract](../contracts/curator.md) and [the curator component](../components/curator.md). Replay the sealed `#1060` and `#1084` histories offline to verify false discoveries, lost-content cues and repeat triggers. Use synthetic adversarial conflicts and aliases to measure positive recall separately and check abstention when evidence is insufficient. The replay addresses `R-REGRESSION` by checking that tighter triggers still surface actionable cases and `R-FALSE-CLAIM` by keeping synthetic recall separate from sealed evidence. Its cost is maintained offline fixtures and replay time. [Risk register](../risks.md#development-risks)

### Coordinated temporal-type store, certified delivery wire, and historical read archive cutover

Because `campaign-run/14` and `player-host/13` pin `delivered-knowledge/4` and `player-knowledge/4`, and because origin extraction and per-edge `use_citations` require `curator-fact/7` and `curator-submission/4`, land the store and delivery/read upgrades together in one coordinated fresh-world `S-MIGRATION` cutover aligned with `#1094` (`campaign-run/15`, `player-host/14`, `delivered-knowledge/5`, `player-knowledge/5`, `curator-fact/7`, `curator-knowledge/6`, `curator-submission/4`), avoiding any intermediate throwaway `campaign-run` version bump:

- **Store and gate (`curator-fact/7`, `curator-knowledge/6`, `curator-submission/4`):** Introduce temporal-type support semantics with per-link `use_citations` (defaulting conservatively to `[valid_from, seen]`), require keyed rolling reserve syntheses, unify the shared branch-aware support resolver across gate and export, add narrow surviving-branch store-history origin extraction with its dedicated provenance link, and replace the `#677` retirement guard in the same change. Provision fresh under [S-MIGRATION](../standards/migration.md) because tagged snapshots validate recomputed stored flags.
- **Delivery and player-read boundary (`delivered-knowledge/5`, `player-knowledge/5`):** Ship pre-projection certified restatement equivalence for `#1088`/`#1094` Strategic Board readiness and non-destructive explicit historical reads (exact old-ID lookup and bounded key/topic history excluded from default search, briefings, routine deltas, and handoff state).
- **Coordinated callers, fixtures, and pages:** Migrate every live reader, writer, schema, and fixture together with zero compatibility shims (rejecting unsupported live versions while keeping sealed historical archives readable at their frozen versions): `schemas/curator-{fact,submission}.schema.json`, `harness/curator/`, `tools/knowledge_export.py`, `harness/player/knowledge.py`, `tools/player_host/knowledge.mjs`, `tools/memory_measure.py`, `tools/curator_host/live_runner.py`, `tools/recurrence_research/trial.py`, campaign packaging/opening/resume and spectator projections, and updated `delivered-knowledge-5` / `player-knowledge-5` fixtures. Synchronize [the curator contract](../contracts/curator.md#delivery-boundary), [the curator component](../components/curator.md), [the player-host contract](../contracts/player-host.md), [the player ports contract](../contracts/player-ports.md), [the player guide](../player-guide.md), [the overview](../overview.md), and [the architecture](../architecture.md).

Both stages use `$0` offline development and verification. Paid live validation requires separate priced [C-SPEND approval](../controls.md).
