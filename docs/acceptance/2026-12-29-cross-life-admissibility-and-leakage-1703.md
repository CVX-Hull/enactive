---
owner: lead
status: historical
kind: study
date: '2026-12-29'
scope: 'Complete v50 unrelated-world projection, #1695 cross-life admissibility, and #1704 deterministic guard evaluation (#1703, #445, #1690)'
---

# No-Go for deterministic #1704 guard; zero #1695 candidates survive projection for #1690

## At a glance

**No-Go for [`#1704`](https://github.com/CVX-Hull/enactive/issues/1704) on unchanged `main` (return to parked Backlog) and keep [`#1690`](https://github.com/CVX-Hull/enactive/issues/1690) deferred.** Running the production `tools/knowledge_export.py` `published()` projection across the entire sealed `#1695` `v50` repository (`53f6234b79bd6d5499d23e28157cbf0e61fbd048`) to an unrelated world (`unrelated-world-test`) retained all `123` game-only records and excluded all `192` world-bound records — yet `F:105` leaked `"Yorkana (1)"` in both full facts and `v17 -> v18` updates, and clean-prose `F:106` / `F:11` cited PNGs visibly containing `Yorkana` / `A-23` / `Kurt`.

1. **Why `#1704` fails:** neither `harness/curator/check.py` nor `tools/knowledge_export.py` receives an authoritative mapping from `labels.world` (`sequential-shelter-1695`) to in-game displayed world or character names (`Yorkana`, `Irvin Darby`). World-ID-token matching produced severe false positives (`60/103` facts, including clean controls `F:107–108`, `F:116`, `F:125–126`); matching `\b[A-Z][a-z]+ \(\d+\)` overfit this single exposed example and fails `P-GENERALITY` and `R-CONTROL-BLOAT`.
2. **Zero strictly admissible `#1690` candidates (`0/4`):** frozen-water rock-crushing (`F:78–79`) and locker recheck (`F:55`, `F:59`) are published solely as world-bound episodes and vanish completely under unrelated-world projection. Murky water (`v19`: `F:107–109`, `F:116`) proves the curator *can* separate game mechanics from local interpretation, without showing a completed treatment repair.
3. **Milestone 14 direction:** if earned experience stays selected, scope an **admission-time scope-separation** design investigation (preserving independently supported mechanics separately from local episodes within the existing curator window) rather than building speculative regex guards or live transfer infrastructure.

**Not shown.** This offline projection audit does not perform a live transfer, classify all `135` distinct projected citation PNGs visually, or estimate future false-positive rates beyond the `v50` corpus. API spend was `$0`, with zero edits to repository code or curator prompts.

## Complete `v50` unrelated-world projection

Executed read-only via `tools.knowledge_export.published(repo, "v50", world="unrelated-world-test")` (`delivered-knowledge/7`, validated by `tools/player_host/knowledge.mjs` `validateKnowledge()`). Git history verification across tagged snapshots `v0`–`v50` confirmed zero subsequent row edits after initial publication on all audited records (and confirmed `F:79` published alongside `F:78` in `v13`, making hint `06a8b507` a `duplicate` with `publication_version: null`).

| Record class | Game-only | World-bound | Total `v50` | Projected unrelated world |
| --- | ---: | ---: | ---: | ---: |
| Active facts | `103` | `182` | `285` | `103` |
| Ended facts | `0` | `1` | `1` | `0` |
| Active articles | `13` | `7` | `20` | `13` |
| Superseded article revisions | `7` | `2` | `9` | `7` (archived) |
| **Total** | **`123`** | **`192`** | **`315`** | **`123`** |

**Named-entity and briefing scan (`123` projected records + `openingBriefing` / `cutBriefing` / `updateDelivery`):**
- `Yorkana`: **`1` hit** (`F:105` `uppercase-save-and-quit-to-title`, `facts[96].text`: `"The subsequent title screen showed Yorkana (1)."`). Absent from default `v50` `openingBriefing` (`12,699` chars); snippet-truncated without `Yorkana` in ranked cut index; **full text including `Yorkana (1)` delivered in simulated `v17 -> v18` `updateDelivery()` and `cutKnowledge().changesSince`**.
- `Irvin`, `Darby`, `Kurt`, `Henson`, `Rupert`, `A-23`, `sequential-shelter`, `1695`, `31cbfa68`, `Denmark`, `South Burlington`: **`0` hits** in projected text. (`Best` matched `4` times in `F:41–42` strictly as weapon damage stats.)
- **Non-name portability caveat (separate from identity leakage):** absence of a proper name does not make a record portable across worlds or starts. The projection also retained game-scoped character-creation setup content such as `F:3` (`"pressing 3 selected Shelter - Open Floorplan"`), plus episode-relative descriptions (`F:25`, `F:26`, `F:32`, `F:110`, `F:121–126`, `F:219`, `F:312`).
- **Evidence-level PNG exposure (distinct from JSON delivery):** PNGs are not embedded in `delivered-knowledge/7`, and `tools/source_index.py:64–71,292–302` blocks cross-world/lineage pixel lookups today (returning an empty index when world or lineage is absent). However, `41/135` distinct projected citation source IDs are shared with world-bound facts; `F:106` (`title-lowercase-q-quit-confirmation`, clean prose) cites `19083`/`19084` displaying `Yorkana (1)`, and `F:11` (`smartphone-action-menu-options`) cites `631` showing `evac shelter A-23` and `Kurt 'Best' Henson`.

## Candidate audit and deterministic guard matrix

| Case | Scope & projection survival | Confound / note |
| --- | --- | --- |
| Frozen-water rock-crushing (`e57da9ee`, `06a8b507`, `F:78–79`) | World-bound (`v13`); **disappears completely** (`0/9` sources survive) | Failed `186`-portion stack vs. crushed `67`-portion stack on different recess tiles; strongest development example for admission-time extraction |
| Locker recheck (`057f2f8b`, `F:51–55`, `F:59`) | World-bound (`v7`); **disappears completely** | Position, lighting (`cloudy` -> `bright`), and club strike changed together |
| Murky water (`299cfc6e`, `F:107–109`, `F:116`) | `F:107–108` + `F:116` game-only (**survive**); `F:109` world-bound (excluded) | Proves scope separation works, though no treatment attempt succeeded |
| `F:105` save-and-quit | Game-only (`v18`); **leaks `"Yorkana (1)"`** (plus `F:106` PNGs) | Same-life delivered (`s02/delivered-knowledge.json:4543`, `s03/delivered-knowledge.json:9402`) |
| `2e67d79d` (`"Irvin"` in raw hint) | Reverse control: `F:193`/`F:198` clean game-only survive; `F:240`/`242`/`252` excluded | Raw hint names do not predict publication leakage |

**Why no deterministic `#1704` guard ships without new contract metadata:**

| Diagnostic matcher on `123` projected records | Observed result | Assessment |
| --- | --- | --- |
| Production `_unsafe_strings` (recorded private labels) | `0` hits (misses `F:105`) | Demonstrated false negative |
| Supply `Yorkana` + `Irvin Darby` explicitly | `F:105` only | Requires an authoritative alias source that does not exist in contract (`save-manifest.jsonl` paths lie outside contract) |
| Individual tokens incl. `Best` | `F:41`, `F:42`, `F:105` | False positives on damage statistics |
| Literal `(1)` / any `(\d+)` | `8` / `16` records (`21` hits) | `7` / `15` false positives |
| `title screen` | `F:105`, `F:106` | Rejects clean quit description |
| `\b[A-Z][a-z]+ \(\d+\)` | `F:105` only | Brittle exposed-example overfitting; fails `P-GENERALITY` and `R-CONTROL-BLOAT` |
| Capitalized world-ID tokens (`>= 3` chars) | `60/103` facts, `8/13` active / `6/7` archived articles | Flags clean controls `F:107`, `F:108`, `F:116`, `F:125`, `F:126` |

## Disposition and evidence

- **`#1704`:** **No-Go** — return to parked `Backlog` (`Follow-up`) with zero code edits. Revisit only if an independently trustworthy, player-visible, typed alias source is added at publication time.
- **`#1690`:** **Deferred** — `0/4` strictly admissible candidates and `0` independent fresh-world opportunities on unchanged `main`. Scope admission-time mechanics extraction as a Milestone 14 design question if earned experience remains selected.

Sealed pack: `cross-life-admissibility-1703` in [the evidence index](../../data/evidence/index.json) (full `audit-reply.md`, `brief.txt`, and `audit-result.json`; private pack metadata retains local workspace paths and uses origin `post-1695-offline-wave/1703@a6162eb0`). Explorer delegate (`codex / gpt-6.3-astra / high`, `437 s`, `used`) is logged in [`data/evaluation/coding-agent-attempts.jsonl`](../../data/evaluation/coding-agent-attempts.jsonl). API spend: `$0`.
