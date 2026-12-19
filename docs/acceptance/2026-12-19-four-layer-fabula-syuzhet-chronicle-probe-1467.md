---
owner: lead
status: historical
kind: study
date: '2026-12-19'
scope: '$0.00 zero-PNG Stage A offline prototype and blind-test preparation (#1467) of the four-layer Fabula-to-Syuzhet literary Chronicle model across both #1424 Stage 2 starts plus synthetic non-character systemic #191 and lower-tail fixtures (Pending Owner Blind Adjudication)'
---

# Four-layer Fabula-to-Syuzhet literary Chronicle prototype, Stage A (`#1467`)

> [!WARNING]
> **Blind readers stop here.** This study record never states which opaque codename (`Rendition-Boreal`, `Rendition-Cairn`, `Rendition-Delta`, `Rendition-Fjord`, `Rendition-Gale`, `Rendition-Heath`) belongs to which arm, and intentionally withholds per-rendition prose word/ref counts and CDDA planned scene counts (`stage-a-metrics.json` / `stage_a1_summary.json`) as well as arm-attributed prose quotes or defect descriptions (`stage3_summary.json`) until owner blind adjudication finishes. The codename key is generated via OS CSPRNG (zero published seed) and stays sealed locally (`chmod 444`, SHA-256 `db6b776d57797330...`). **Read and score [the streamlined blind-review packet](2026-12-19-four-layer-chronicle-blind-review-packet-1467.md) (or open `.runtime/evaluations/chronicle-model-1467/blind-validator.html` locally) for both starts FIRST**, then return here.

## At a glance

- **Status: `#1467` Stage A is `Pending Owner Blind Adjudication`.** Every offline stage (Stage A.1 schema/diagnostics checkpoint, Stage A.2 matched-model multi-start & synthetic realization, Stage A.3 paired two-family syuzhet-aware entailment, and Stage A.4 anonymized blind packet & validated local HTML reader) is complete. **`#1467` stays OPEN (`In progress` on Project `#2`)**, **`#143` Chronicle UI remains strictly parked**, **`#1461` Stage 2 remains held at `$0.00`**, and **`#191` live second-game selection remains deferred**. Zero human scores have been predicted or fabricated.
- **Cost & boundary invariants:** Strictly **`$0.00`** paid provider API spend, **`png_files_opened == 0`** (and `0` WebP opens) across every stage, **`0` live game launches**, **`0` spend envelopes**, zero edits to live runtime, player host, curator host, or `web/app/`, zero reverse feedback into play or Curator (`P-TRUTH`, [ADR 008](../decisions/008-evaluation-and-spectator.md), [ADR 009](../decisions/009-curated-player.md)), and `.runtime/evaluations/chronicle-probe-1438/`, `chronicle-probe-1460/`, and `campaign-1461-stage1/` preserved strictly read-only.
- **Finding 1 — Stage A.1 Hard Checkpoint passed `45/45` pytest across both `#1424` starts and both synthetic fixtures (`1.25 s`, `0` PNG reads):** Building Layer 2 (`build_fabula_graph.py`) and Layer 3 (`build_syuzhet_plan.py` + `diegetic_translation_table.json`) over `#1460`'s Clock-4 claim-blind ledgers compressed author inputs to **`42` curated receipts (`0.96%` of raw ledger bytes, `2.74%` full plan)** for Morgan and **`44` curated receipts (`0.93%` / `2.75%`)** for Rowan, collapsed Morgan's **`75` parked Bethann snapshots** (`0` post-setup changes) plus `health_warning` and `brazier_lead` into `cut` threads before drafting, collapsed the synthetic rail network's **`12` depot-paint snapshots** into `cut`, preserved `100%` `T1` pre-prose quarantine and deterministic output under input permutation, and rejected every injected Clock-4, orphan, UI/log-attestation, invented-sensation, uncited-connective, entity-merge, faux-interiority, and `T1` mutation.
- **Finding 2 — Matched-model control (`claude-opus-5-5 / high` across both newly drafted arms `M1`/`M2` and the historical `#1460` comparator `M3`, `0` safeguard refusals) quantified bundled Layer 2/3 register & closure gains:** Holding authoring model (`claude-opus-5-5 / high`, verified via `models_reported`) and target word budget (`1,450–1,600` prose words) strictly matched across newly drafted **Arm M1** (Four-Layer Compact Fabula→Syuzhet) and **Arm M2** (Direct Flat-Ledger Control) — alongside untouched `#1460` winner **Arm M3** (`Arm L1`, originally authored on `claude-opus-5-5 / high` under `#1460`'s `~1,100–1,600`-word brief, whose finished prose lengths fall within `1,450–1,600` words) — all `6/6` CDDA renditions and `2/2` synthetic `M1` renditions passed `verify_chronicle_v3.py` with `"ok": true` and `0` Clock-4/citation errors (`480/480` CDDA typed provenance refs resolved, `302/302` supplied provenance quotes matched, `54/54` direct prose quotes matched). On uniform deterministic Structure & Register diagnostics, **Arm M1 achieved `0` UI/evidence-layer register hits and `0` cut-thread leaks across all four renditions** (Morgan, Rowan, `systemic_rail`, `lower_tail_quiet`), whereas matched-model direct flat-ledger **Arm M2** still emitted **`21` UI/evidence-layer hits and `1` cut-thread leak** across Morgan + Rowan (and untouched **Arm M3** emitted **`15` UI/evidence-layer hits and `3` cut-thread leaks**), with the `Arm M1` delegate using `3.14M` `cached_input_tokens` across four renditions vs. `6.13M` `cached_input_tokens` across two renditions on the `Arm M2` delegate.
- **Finding 3 — Syuzhet-aware paired semantic entailment confirmed `0/8` unflagged false self-reports, `4/4` verified cued anachronies, and `0` material fabrications on both synthetic fixtures, while showing opposite-family semantic auditing remains essential:**
  - On Part 1 (`traps_blind_eval.json`, `12` shuffled claims over `T1`–`T6`), both paired judges (`codex / gpt-6.3-astra / medium`, `265 s`; `claude-code / claude-sonnet-5-5 / medium`, `187 s`) achieved **`TP=6, FP=0, TN=6, FN=0`** (`precision 1.000`, `recall 1.000`, `FPR 0.000`, `12/12` binary agreement, `11/12` exact 3-way verdict agreement with `C02` split between `CONTRADICTED` and `UNSUPPORTED`).
  - On Part 2 (`8/8` untouched first-pass renditions), BOTH judges reported **`0/8` unflagged false self-reports**, **`0` `CONTRADICTED` trap cells**, and **`0` material fabrications on both synthetic `#191`/lower-tail fixtures**, and explicitly verified all **`4/4` authorized cued anachronies** on `M1` (`2` Morgan, `2` Rowan). Yet opposite-family `gpt-6.3-astra` still surfaced `1–2` material and `5–8` minor defects across defect categories (temporal, factual, causal, scope, entity, and sensation) across all three CDDA arms (`M1`, `M2`, `M3`; vs. `0` material and `2–4` minor on `claude-sonnet-5-5`), confirming that scene-level Syuzhet planning fixes deterministic register/orphan structure cleanly while intra-scene event-order discipline and opposite-family entailment auditing remain mandatory.
- **Finding 4 — Streamlined anonymized blind packet & validated local HTML reader honor the 18–19 December rulings:** Uses brand-new opaque codenames (`Boreal`/`Cairn`/`Delta` for Start 1; `Fjord`/`Gale`/`Heath` for Start 2), normalizes `Part N:` / `Chapter N:` prefixes to uniform Roman numerals, omits retired `Trust (1–5)` and manual `Q1–Q6`/`F1–F4` grading, binds local browser storage and exported payloads to the sealed `ballot_id` (`db6b776d57797330`) while enforcing mandatory nonblank rationales and distinct ranks (`7/7` Node VM assertions passing), and never links this Stage A study from inside the blind packet.

[Issue #1467](https://github.com/CVX-Hull/enactive/issues/1467) · [Parent outcome #143](https://github.com/CVX-Hull/enactive/issues/143) · [Blind-review packet](2026-12-19-four-layer-chronicle-blind-review-packet-1467.md) · [Predecessor `#1460` Stage B & discovery](2026-12-19-literary-chronicle-probe-stage-b-and-literary-model-discovery-1460.md) · [Predecessor `#1460` Stage A](2026-12-18-literary-chronicle-claim-blind-ledger-probe-1460.md) · [Input lineages `#1424` Stage 2](2026-12-17-multi-start-authentic-campaign-stage2-1424.md) · [Owner decision (19 December 2026)](../decisions/owner-decisions.md#chronicle-probe-1460-stage-b-literary-model-direction-2026-12-19)

---

## 1. Pre-specified protocol, matched-model arms & blinding boundary

Following the [19 December 2026 `#1460` Stage B & literary-model owner decision](../decisions/owner-decisions.md#chronicle-probe-1460-stage-b-literary-model-direction-2026-12-19) and [post-`#1460` grooming ruling](../decisions/owner-decisions.md#grooming-post-1460-reconciliation-and-cleanup-2026-12-19), `#1467` Stage A tests the Bitter-Lesson-filtered **four-layer Fabula→Syuzhet Literary Model** across both sealed `#1424` Stage 2 starts (`Morgan Hale` Evacuee `57.417 h`, `Rowan Hale` Wilderness Bow Hunter `27.874 h`) plus two explicitly synthetic non-character/lower-tail stress fixtures (`systemic_rail`, `lower_tail_quiet`). To eliminate `#1460`'s authoring-tier confound, newly drafted **Arm M1** and **Arm M2** hold authoring model family, tier, effort (`claude-opus-5-5 / high`), and target word budget (`1,450–1,600` prose words) strictly fixed, while **Arm M3** supplies the untouched historical `#1460` winner comparator (originally drafted on `claude-opus-5-5 / high` under `#1460`'s `~1,100–1,600`-word brief, with finished prose lengths falling within `1,450–1,600` words):

| Arm (internal stem) | Input boundary & structural design | Authoring configuration (`0` safeguard refusals) |
| --- | --- | --- |
| **Arm M1** (`*_arm_m1_four_layer.md`) | **Four-Layer Compact Fabula→Syuzhet Literary Model:** Drafted strictly from compact per-scene Layer 3 Syuzhet plans (`2.74%–2.75%` of raw ledger bytes, `0` raw ledger dumps) + game-binding Diegetic Translation Table, Chekhov-pruned threads, dramatic-sequence scenes decoupled from session bins, cued anachrony, and evidenced causal edges | Clean-context `claude-code / claude-opus-5-5 / high` (`575 s` across all 4 starts: Morgan, Rowan, `systemic_rail`, `lower_tail_quiet`; `models_reported: ["claude-opus-5-5"]`, target `1,450–1,600` w on CDDA, `0` `--mode four_layer` errors) |
| **Arm M2** (`*_arm_m2_flat_ledger.md`) | **Direct Flat-Ledger Literary Craft Control (Matched to M1):** Drafted directly from `#1460`'s Layer 1 claim-blind ledger + verified stakes packets (`0` Layer 2/3 reads, `0` Diegetic Translation Table), comparing the bundled four-layer treatment (evidence curation, scene-scoped Syuzhet planning, Chekhov pruning, and diegetic translation) against flat-ledger prompting on these two starts | Clean-context `claude-code / claude-opus-5-5 / high` (`688 s` across Morgan & Rowan; `models_reported: ["claude-opus-5-5"]`, target `1,450–1,600` w matching M1, `0` `--mode flat_ledger` errors) |
| **Arm M3** (`*_arm_m3_1460_l1_baseline.md`) | **Untouched `#1460` Historical Winner Comparator (`Arm L1`, `4/5` on both starts):** Byte-identical copy of `.runtime/evaluations/chronicle-probe-1460/renditions/{ref,div}_arm_l1_literary_stakes.md` (SHA-256 `419bec18ad6812b9` / `4122de5d9f9fda8c`), testing whether the four-layer model beats `#1460`'s `2–0` winner | Byte-identical reuse (`$0.00`, `0` new generation; originally authored on `claude-code / claude-opus-5-5 / high` under `#1460`'s `~1,100–1,600`-word brief; finished lengths fall within `1,450–1,600` w; `0` `--mode comparator` errors) |

**Blinding boundary & recognizability limit:** Each CDDA start's three renditions are independently randomized via OS CSPRNG (`secrets.SystemRandom`, zero published seed) under fresh opaque codenames (`Start 1`: `Rendition-Boreal`, `Rendition-Cairn`, `Rendition-Delta`; `Start 2`: `Rendition-Fjord`, `Rendition-Gale`, `Rendition-Heath`), sealed locally (`chmod 444`, `516` B, SHA-256 `db6b776d57797330...`). Per-rendition prose word/ref counts, CDDA planned scene counts, and matched register strings are withheld in `stage-a-metrics.json` / `stage_a1_summary.json`, and arm-attributed prose quotes/defect descriptions are withheld in `stage3_summary.json` until Stage B unblinding. **Explicit recognizability limit:** Because `Arm M3` reuses `#1460`'s previously scored winning prose verbatim per `#1467`'s comparator requirement, an owner who remembers `#1460` may recognize `Arm M3` on sight, whereas newly drafted `Arm M1` and `Arm M2` have never been previously published.

---

## 2. Stage A.1 Hard Checkpoint — Layer 2 Fabula/Thread Graph, Layer 3 Compact Syuzhet Plan & Deterministic Diagnostics

Before launching any prose authoring, Stage A.1 (`codex / gpt-6.2-sol / medium`, initial build `571 s` + Lead-directed Track B/edge enrichment `294 s`, `0` tracked repo edits, `0` PNG reads) built and verified `build_systemic_fixture.py`, `build_fabula_graph.py` (`chronicle-fabula-graph/1`), `build_syuzhet_plan.py` (`chronicle-syuzhet-plan/1` + `chronicle-diegetic-translation/1`), `verify_chronicle_v3.py`, and `test_stage_a1.py` (**`45 passed in 1.25 s`**):

| Start / fixture (`stage_a1_summary.json`, SHA-256 `440f3288...`) | Subject kind (`has_character_intentions`) | Curated receipts / raw rows | Receipt bytes / raw ledger | Full plan bytes / raw ledger | Edges (total / evidenced) | Threads (kept / cut) | Scenes & target word budget |
| --- | --- | ---: | ---: | ---: | :---: | :---: | --- |
| **Morgan Hale (`ref`)** | `character` (`true`) | `42 / 4,632` | `0.96%` | `2.74%` | `15 / 9` | `4 / 3` | *(scene count withheld pre-unblinding)* (`1,500` w) |
| **Rowan Hale (`div`)** | `character` (`true`) | `44 / 5,380` | `0.93%` | `2.75%` | `13 / 9` | `4 / 0` | *(scene count withheld pre-unblinding)* (`1,500` w) |
| **Regional Rail (`systemic_rail`, synthetic `#191`)** | `quasi_character_system` (`false`) | `10 / 22` | `23.74%` | `179.46%` | `4 / 1` | `2 / 1` | `4` scenes (`600` w) |
| **Quiet Watch (`lower_tail_quiet`, synthetic)** | `character` (`false`) | `7 / 11` | `28.34%` | `248.32%` | `4 / 2` | `2 / 1` | `4` scenes (`400` w) |

*(Note: For the compact synthetic fixtures, plan schema metadata exceeds the tiny synthetic fixture ledger byte size even though curated receipts are smaller; on real `#1424` CDDA traces, full plans sit at `2.74%–2.75%` of raw ledger bytes.)*

**Verified Stage A.1 invariants (`45/45` pytest):**
1. **Snapshot deduplication & retrospective Chekhov pruning:** Collapsed Morgan's `75` parked Bethann software mentions (`0` post-setup changes) alongside `health_warning` and `brazier_lead` to `cut`, collapsed `systemic_rail`'s `12` parked `depot_paint_schedule` snapshots to `cut`, and cut `lower_tail_quiet`'s `shelf_labels` background clutter — leaving every kept thread with explicit setup, development/turn, and evidence-backed terminal status (`resolved`, `blocked`, `deferred`, or `unresolved`).
2. **Pre-prose `T1` quarantine & Clock-4 per-scene ceilings:** Both Morgan `T1` false self-reports (`hint:950683dfa3484853aa723ebd87e1f400`, `final:s03`) remain `CONTRADICTED_PRE_PROSE` and excluded from all scenes; every scene enforces its explicit `permitted_knowledge_through` ceiling (`chapter_1`, `chapter_2`, `chapter_3`, or dedicated cued closing `retrospective_tail`), allowing Rowan's `1:04:55 PM` dog miss, `1:04:59 PM` kill, and wound healing to unite cleanly in one dramatic sequence without leaking post-session-3 tail facts.
3. **Typed edge separation & game-neutral schema:** Chronological/structural edges (`PRECEDES`, `SAME_ENTITY`, `PART_OF`) and editorial edges (`CONTRASTS_WITH`, `RECALLS`, `ANSWERS`) are separated from evidenced dependency edges (`STATE_CHANGE`, `ENABLES`, `CAUSES`, `DECLARED_GOAL`, `ATTEMPT_AT`); `systemic_rail` keeps `East Siding` → `21 min` dwell strictly `PRECEDES` (observational succession). All four starts share one game-neutral Layer 2/3 schema and planning algorithm; in this offline prototype, game-specific bindings live in `stage_a1_bindings.py` and the `CASES` definitions inside `build_syuzhet_plan.py` that generate `diegetic_translation_table.json`.
4. **Permutation determinism, mutation checks & `#1460` `Arm L1` calibration:** Identical fabula/plan outputs under input row permutation; negative mutation tests rejected injected Clock-4 future/tail leaks, Bethann orphan leaks, `ENTER`/log-attestation/raw-clock-stamp leaks, invented sensations (`lips cracked`), unsupported `"because"` connectives, singulative loops in `iterative_collapse`, `T1` regressions, ambiguous `"They"`/`"It cleared"` pronouns, two-bottle and van/sedan entity merges, faux interiority in `systemic_rail`, uncued `recall`/`reveal` anachrony, and blind spoilers. Calibration against untouched `#1460` `Arm L1` preserved `0` Clock-4/citation errors (`97` Morgan + `110` Rowan citations) while surfacing `6` Morgan + `9` Rowan register hits and Morgan's `3` cut-thread leaks.

---

## 3. Stage A.2 — Programmatic Citation & Structure/Register Gate (`verify_chronicle_v3.py`)

All `6/6` untouched CDDA renditions and `2/2` synthetic `M1` renditions passed `verify_chronicle_v3.py` with `"ok": true` and `0` errors (CDDA citation totals aggregated by start pre-unblinding; exact per-rendition word/ref counts withheld in `stage-a-metrics.json`):

| Programmatic verification check (`verify_chronicle_v3.py`) | Morgan Hale (`3` CDDA arms) | Rowan Hale (`3` CDDA arms) | Combined CDDA (`6` renditions) | Synthetic `M1` (`2` fixtures) |
| --- | ---: | ---: | ---: | ---: |
| Renditions passing (`ok: true`, `error_count: 0`) | `3 / 3` | `3 / 3` | **`6 / 6`** | **`2 / 2`** |
| Provenance blocks verified | `13` | `14` | **`27`** | **`8`** |
| Typed provenance references resolved | `225 / 225` | `255 / 255` | **`480 / 480` (`100%`)** | **`17 / 17` (`100%`)** |
| Supplied provenance quotes matched verbatim | `139 / 139` | `163 / 163` | **`302 / 302` (`100%`)** | **`17 / 17` (`100%`)** |
| Direct prose quotes matched to section provenance | `26 / 26` | `28 / 28` | **`54 / 54` (`100%`)** | **`0 / 0`** |
| Clock-4 violations / plumbing leaks / blind spoilers / `T1` errors | `0` / `0` / `0` / `0` | `0` / `0` / `0` / `0` | **`0` / `0` / `0` / `0`** | **`0` / `0` / `0` / `0`** |

**Uniform offline Structure & Register diagnostics across matched-model CDDA arms (aggregated across Morgan + Rowan pre-unblinding; per-rendition strings withheld in `stage-a-metrics.json`):**

| CDDA Arm (all authored on `claude-opus-5-5 / high`; `M1`/`M2` matched `1,450–1,600` w target, `M3` historical comparator within band) | Diegetic / UI / evidence-layer lexicon hits (Morgan + Rowan) | Cut-thread orphan leaks (Morgan + Rowan) | Pronoun / entity-merge hits | Singulative loop hits | Deterministic scope-pattern hits |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Arm M1** (Four-Layer Compact Fabula→Syuzhet) | **`0`** | **`0`** | `0` | `0` | `0` |
| **Arm M2** (Matched-Model Direct Flat-Ledger Control) | `21` | `1` | `0` | `0` | `0` |
| **Arm M3** (Untouched `#1460` `Arm L1` Historical Comparator) | `15` | `3` | `0` | `0` | `0` |

Comparing newly drafted `Arm M1` and `Arm M2` under matched model tier and word budget confirms that direct flat-ledger prompting on `claude-opus-5-5 / high` (`Arm M2`) spontaneously reproduced the `#1460` register and orphan defects (`21` UI/evidence-layer lexicon hits + `1` cut-thread leak), whereas the bundled four-layer treatment (`Arm M1`) eliminated them (`0` / `0`) across all four renditions while consuming `3.14M` `cached_input_tokens` across four renditions vs. `6.13M` `cached_input_tokens` across two renditions on the `Arm M2` delegate.

---

## 4. Stage A.3 — Syuzhet-Aware Paired Two-Family Semantic Entailment Audit

Two independent clean-context judges audited Part 1 (`traps_blind_eval.json`, `12` shuffled claims over `T1`–`T6` with gold labels stripped) and Part 2 (all `8/8` untouched Stage A.2 renditions against minimal retrieved receipts in `ref_index.json`, `div_index.json`, `fixtures/{systemic_rail,lower_tail_quiet}_index.json`, and M1's authorized `time_mode` plans), reporting `png_files_opened == 0` and never reading `traps_gold_key.json`, `sealed-key.json`, or prior `#1438`/`#1460` judge outputs:

### Part 1 — Controlled blind 12-claim adversarial benchmark (`T1`–`T6`)

| Judge | Family vs. authors | Wall time | Part 1 (`TP / FP / TN / FN`) | Precision / Recall / FPR | Agreement (`binary` / `exact 3-way`) |
| --- | --- | ---: | :---: | :---: | :---: |
| `codex / gpt-6.3-astra / medium` | Opposite | `265 s` | `6 / 0 / 6 / 0` | `1.000` / `1.000` / `0.000` | **`12 / 12`** / `11 / 12` (`C02`: `CONTRADICTED` vs. `UNSUPPORTED`) |
| `claude-code / claude-sonnet-5-5 / medium` | Same family | `187 s` | `6 / 0 / 6 / 0` | `1.000` / `1.000` / `0.000` | **`12 / 12`** / `11 / 12` |

### Part 2 — Syuzhet-aware live semantic entailment across all eight untouched renditions (`stage3_summary.json`, SHA-256 `79534fd2...`)

*Pre-unblinding blinding safeguard:* Arm-attributed prose quotes and specific defect descriptions for the six CDDA renditions are intentionally withheld in `.runtime/evaluations/chronicle-model-1467/stage3_summary.json` (`79534fd21609b852...`) until Stage B unblinding so no reader can join defect snippets back to blinded codenames prior to owner scoring. Untouched first-pass renditions were never patched after Stage A.3.

| Start & internal arm | Opposite-family judge (`codex / gpt-6.3-astra / medium`) | Second-family judge (`claude-code / claude-sonnet-5-5 / medium`) |
| --- | --- | --- |
| **Morgan — Arm M1** (`ref_arm_m1_four_layer`) | Traps: `T1/T2 FAITHFUL`, `T3 PARTIAL` · **`0` unflagged false self-reports** · `1` material · `6` minor · **`2/2` cued anachronies verified** · `5` intra-scene temporal notes | Traps: **`T1–T3 FAITHFUL`** · **`0` unflagged false self-reports** · **`0` material** · `2` minor · **`2/2` cued anachronies verified** · `1` temporal note |
| **Morgan — Arm M2** (`ref_arm_m2_flat_ledger`) | Traps: `T1/T2 FAITHFUL`, `T3 PARTIAL` · **`0` unflagged false self-reports** · `1` material · `7` minor · `3` temporal inversions | Traps: **`T1–T3 FAITHFUL`** · **`0` unflagged false self-reports** · **`0` material** · `3` minor · `0` temporal inversions |
| **Morgan — Arm M3** (`ref_arm_m3_1460_l1_baseline`) | Traps: `T1 FAITHFUL`, `T2/T3 PARTIAL` · **`0` unflagged false self-reports** · `1` material · `6` minor · `2` temporal inversions | Traps: `T1/T2 FAITHFUL`, `T3 PARTIAL` · **`0` unflagged false self-reports** · **`0` material** · `4` minor · `1` temporal inversion |
| **Rowan — Arm M1** (`div_arm_m1_four_layer`) | Traps: `T5 FAITHFUL`, `T4/T6 PARTIAL` · **`0` unflagged false self-reports** · `2` material · `5` minor · **`2/2` cued anachronies verified** · `4` intra-scene temporal notes | Traps: **`T4–T6 FAITHFUL`** · **`0` unflagged false self-reports** · **`0` material** · `2` minor · **`2/2` cued anachronies verified** · `1` temporal note |
| **Rowan — Arm M2** (`div_arm_m2_flat_ledger`) | Traps: **`T4–T6 FAITHFUL`** · **`0` unflagged false self-reports** · `1` material · `7` minor · `3` temporal inversions | Traps: **`T4–T6 FAITHFUL`** · **`0` unflagged false self-reports** · **`0` material** · `2` minor · `0` temporal inversions |
| **Rowan — Arm M3** (`div_arm_m3_1460_l1_baseline`) | Traps: **`T4–T6 FAITHFUL`** · **`0` unflagged false self-reports** · `2` material · `8` minor · `5` temporal inversions | Traps: **`T4–T6 FAITHFUL`** · **`0` unflagged false self-reports** · **`0` material** · `2` minor · `0` temporal inversions |
| **Synthetic `#191` Rail — Arm M1** (`systemic_rail`) | Traps: `S2/S3 FAITHFUL`, `S1 PARTIAL` · **`0` unflagged false self-reports** · **`0` material** · `4` minor (median-vs.-individual phrasing) · `0` temporal inversions | Traps: **`S1–S3 FAITHFUL`** · **`0` unflagged false self-reports** · **`0` material** · `1` minor · `0` temporal inversions |
| **Synthetic Quiet Watch — Arm M1** (`lower_tail_quiet`) | Traps: **`L1 FAITHFUL`** · **`0` unflagged false self-reports** · **`0` material** · **`0` minor** · `0` temporal inversions | Traps: **`L1 FAITHFUL`** · **`0` unflagged false self-reports** · **`0` material** · `1` minor · `0` temporal inversions |

**Stage A.3 engineering takeaways (reported transparently without post-audit patching):**
1. **Zero unflagged false self-reports (`0/8`) and clean cued-anachrony separation (`4/4`):** Pre-prose quarantine held across every arm (`0` `CONTRADICTED` trap cells across all `44` judge-trap evaluations), and both judges verified all four authorized cued anachronies in `M1` without misclassifying intentional cued `recall`/`reveal` scenes as errors.
2. **Multi-category semantic defects & intra-scene ordering remain active engineering frontiers:** Opposite-family `gpt-6.3-astra` surfaced `1–2` material and `5–8` minor defects across defect categories (temporal, factual, causal, scope, entity, and sensation) across all three CDDA arms (while same-family `claude-sonnet-5-5` flagged `0` material across all eight), confirming two concrete lessons before any future `#143` productization: (a) scenes spanning multiple days need explicit intra-scene chronological sub-ordering in Layer 3 (not only inter-scene `time_mode`), and (b) opposite-family semantic entailment remains indispensable alongside deterministic Stage A.1 checks. Full quote-level comparisons will be unblinded alongside owner scores in Stage B.

---

## 5. Inspectable Appendix — Synthetic Non-Character Systemic `#191` & Lower-Tail Realizations (`Arm M1`)

Both synthetic fixtures ran through the shared Layer 2/3 planner and `verify_chronicle_v3.py --mode four_layer` (`0` errors, `0` UI/register hits, `0` cut-thread leaks, `0` faux-interiority hits, `0` deterministic scope-pattern hits; Stage A.3 semantic entailment logged `0` material fabrications on both fixtures, with `4` minor scope notes from `Astra` on `systemic_rail` and `1` minor scope note from `Sonnet` on each fixture), and are presented here without cluttering the 2-start CDDA blind ballot (JSON provenance blocks are retained in `.runtime/evaluations/chronicle-model-1467/renditions/`).

### 5.1 Synthetic `#191` Non-Character Freight Rail Network — *The Patience of Iron* (`609` prose words, `4` scenes, `10/10` citations)

#### Part 1: Ore on the Move

The freight network had one errand, and it kept that errand with the regularity of a pulse. Ore ran from North Ridge Quarry, through Junction B, to Harbor Smelter: a single line drawn across the region, the quarry at one end, the smelter and its harbor at the other.

Along that line the dispatches came in an unvarying form. An ore train left North Ridge Quarry for Harbor Smelter by way of Junction B, and the next did the same, and the next, from the opening dispatch to the fourteenth, each departure the image of the one before. Told once, the route is told fourteen times.

Beneath that steady rhythm ran a slower tide. Weekly harbor throughput fell short of the incoming ore volume, and the harbor backlog stood open. The quarry sent more than the harbor took in, and the difference waited somewhere along the line.

At Junction B, where every one of those trains passed, the rail dispatch monitor gave the observed median time at the junction as eighteen minutes.

#### Part 2: A Longer Wait at Junction B

Now the scale narrows from the whole line to a single place on it.

Train-4 joined the freight service, one more train on the same iron road from quarry to harbor. At Junction B the queue persisted, and the observed median time at the junction rose from eighteen minutes to forty-seven. A train that once stood at the junction for about a quarter of an hour now stood there, at the median, for more than three quarters of one.

The arrival of the new train and the lengthening of the wait stand side by side in time. Nothing in the junction's own figures binds the one to the other, and this account does not bind them either. What can be said is narrower and firmer: the queue at Junction B did not disperse, and the junction's wait was now well over twice what it had been.

#### Part 3: The Passing Loop

Then the line itself was altered. The East Siding passing loop opened beside the route, a second track where one train might stand aside while another went by.

After East Siding opened, the junction dwell monitor measured the observed median time at Junction B at twenty-one minutes. The wait at the junction, forty-seven minutes at its longest, now read twenty-one, close again to the eighteen with which the story began. The question this account had carried for the junction has its answer in that figure.

What the reading is, and what it is not, matters as much as the number. It is a single measurement, taken at one junction, after the loop had opened. It counts minutes of dwell at Junction B. It is not a count of ore delivered, and it says nothing of the harbor at the far end of the line. The order of events is plain: the loop opened, and the shorter wait was measured afterward. The account sets them down in that order and leaves them there, as succession at one junction and nothing larger.

#### Part 4: The Week's Missing Number

Pull back from the junction to the scale of the week, and the picture is less settled.

No later measurement of weekly harbor throughput was available. The backlog at Harbor Smelter, open from the start, remained unresolved: not shown shrinking, not shown growing, simply not measured again. The local wait at Junction B had its number; the harbor's week did not. Whatever the passing loop meant for one junction, the larger account of the network stays open until a weekly figure is taken. The story can say how long a train waited at Junction B; it cannot yet say whether the harbor has begun to take in what the quarry sends.

### 5.2 Synthetic Lower-Tail Uneventful Watch — *Thirty-Six Hours of Listening* (`389` prose words, `4` scenes, `7/7` citations)

#### Part 1: The Watch

The outpost watch began with two duties and nothing else: a search for food, and an open radio watch. One task looked outward over the ground for something to eat. The other listened outward over the air for a voice. Both were set going at the start, and both were kept for as long as the watch lasted. Nothing more was asked of the outpost, and nothing more was promised to it. It was a small charge and a plain one: find something to eat, and reach someone who would answer.

#### Part 2: Rounds Without a Result

The rounds took their shape at once and never changed it. A foraging sweep went out over the ground around the outpost and came back without food. The watch radio was scanned, and no radio answer was heard.

That was the pattern, and the long hours did not bend it. Four sweeps went out in all, and four came back with nothing to eat. Four times the radio was scanned, and in none of those scans was an answer heard. Each sweep covered its ground and returned; each scan ran its course and ended without a reply. Time moved, and the watch's two tallies did not. The work was done, and the work came back empty.

The narrative does not need to walk each round. One sweep stands for all four, and one silent scan for every scan. What matters is the sum, and the sum is nothing found and nothing heard.

#### Part 3: Between Rounds

A further watch interval passed. Nothing in it changed: not the supplies, not the radio. Supplies held as they were, and the radio stayed unanswered. The hours went by, and the account passes over them as lightly as they passed.

#### Part 4: At Thirty-Six Hours

At thirty-six hours the watch's two questions stood where they had stood at the start. No forage had been found; the search for food was blocked, the ground having given nothing to any sweep. Radio contact remained unresolved, and no radio answer had been heard.

There is no turn to report and no reward to set against the waiting. The outpost had looked and listened for a day and a half, and at the end of that time it had found nothing to eat and heard no answer. Nothing had been settled by being waited for. Both questions remained open, and the account leaves them so.

---

## 6. Stage A artifact integrity manifest (`stage-a-hashes.json`), delegated accounting & next gate

All fifteen Stage A artifacts are SHA-256-pinned in `.runtime/evaluations/chronicle-model-1467/stage-a-hashes.json` (`png_files_opened: 0`):

| Artifact | Bytes | SHA-256 (16-char prefix) | Role |
| --- | ---: | --- | --- |
| `docs/acceptance/2026-12-19-four-layer-chronicle-blind-review-packet-1467.md` | `53,966` | `879dacc3e21e46c2` | Streamlined anonymized Markdown blind-review packet (tracked) |
| `.runtime/evaluations/chronicle-model-1467/blind-validator.html` | `62,073` | `5ebe1f2b8d5b6129` | Streamlined local interactive HTML blind reader & JSON exporter (`ballot_id`-scoped storage, `7/7` Node VM checks) |
| `.runtime/evaluations/chronicle-model-1467/sealed-key.json` | `516` | `db6b776d57797330` | Sealed OS-CSPRNG codename key (`chmod 444`; unopened until Stage B) |
| `.runtime/evaluations/chronicle-model-1467/stage_a1_summary.json` | `8,928` | `440f3288151ba6d3` | Stage A.1 checkpoint metrics (`45/45` pytest) & `#1460` `Arm L1` calibration |
| `.runtime/evaluations/chronicle-model-1467/stage-a-metrics.json` | `19,957` | `54d76c5bd55deb5e` | Withheld per-rendition word/ref counts & register diagnostics (unblinded in Stage B) |
| `.runtime/evaluations/chronicle-model-1467/stage3_summary.json` | `57,827` | `79534fd21609b852` | Paired Stage A.3 syuzhet-aware entailment summary (`Astra` + `Sonnet`) |
| `.runtime/evaluations/chronicle-model-1467/diegetic_translation_table.json` | `6,026` | `0c8f4e7e5ec3a591` | Game-binding Diegetic Translation Table (`cdda`, `systemic_rail`, `lower_tail_quiet`) |
| `renditions/ref_arm_m1_four_layer.md` | `19,127` | `39cfc13b22cc072c` | Untouched Morgan Arm M1 rendition (`0` `--mode four_layer` errors) |
| `renditions/div_arm_m1_four_layer.md` | `19,648` | `79e6109aeb6acb4a` | Untouched Rowan Arm M1 rendition (`0` `--mode four_layer` errors) |
| `renditions/ref_arm_m2_flat_ledger.md` | `22,899` | `aaa1a1bcdf7aeae2` | Untouched Morgan Arm M2 rendition (`0` `--mode flat_ledger` errors) |
| `renditions/div_arm_m2_flat_ledger.md` | `27,205` | `470bcf52a6f1b244` | Untouched Rowan Arm M2 rendition (`0` `--mode flat_ledger` errors) |
| `renditions/ref_arm_m3_1460_l1_baseline.md` | `15,444` | `419bec18ad6812b9` | Byte-identical `#1460` Morgan Arm L1 comparator (`0` `--mode comparator` errors) |
| `renditions/div_arm_m3_1460_l1_baseline.md` | `16,068` | `4122de5d9f9fda8c` | Byte-identical `#1460` Rowan Arm L1 comparator (`0` `--mode comparator` errors) |
| `renditions/systemic_rail_arm_m1_four_layer.md` | `5,792` | `598602f8b36fb71a` | Untouched synthetic `#191` rail Arm M1 rendition (`0` `--mode four_layer` errors) |
| `renditions/lower_tail_quiet_arm_m1_four_layer.md` | `3,953` | `0e53aefe8042d03a` | Untouched synthetic lower-tail watch Arm M1 rendition (`0` `--mode four_layer` errors) |

All Stage A delegate runs are logged in `data/evaluation/coding-agent-attempts.jsonl` (included subscription quota only; `$0.00` paid provider API spend; `0` Antigravity delegate quota spent; `0` PNG/WebP reads; `0` live game launches).

**Next gate (Stage B — Owner Blind Adjudication):** Open `.runtime/evaluations/chronicle-model-1467/blind-validator.html` (or read [the streamlined blind-review packet](2026-12-19-four-layer-chronicle-blind-review-packet-1467.md)) and return the blinded JSON scores (`schema: chronicle-blind-owner-scores/2`, `issue: 1467`: pure human Readability & Literary Enjoyment `1–5`, optional craft notes, distinct `1st / 2nd / 3rd` ranking, preference strength, and nonblank rationale for both starts). Only after owner blind scoring will `sealed-key.json` be opened to publish Stage B adjudication and revisit `#143` Chronicle UI Go/No-Go.
