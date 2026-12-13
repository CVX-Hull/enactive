---
owner: lead
status: historical
kind: study
date: '2026-12-13'
scope: '$0.00 read-only offline feasibility study for parameterized control programs (Sub-regime A) and ViCoR-style fast local-view visual reflexes (Sub-regime B) over already-exposed fixtures 0774dcaa and e0aadb65 (#1381; #177 No-Go strictly retained)'
---

# Offline feasibility study: parameterized control programs and fast visual reflexes (#1381)

## At a glance

- **Verdict — Sub-regime A (Mechanical-only control programs): No-Go.** Mechanical-only control fails the `>= 15%` optimistic net displaced foreground decisions bar under `#1381`'s required launch + collection + recovery overhead (`8.64%` even under a hindsight `32`-batch broad oracle; `8.15%` at `8` batches; `-20.90%` under a deterministic mechanical witness; `-5.69%` under a restricted `32`-batch perfect chooser) and exceeds the `<= 1%` threat-adjacent false-continuation bar under the modeled one-batch-late stress scenario (`>= 3.33%` per delegated decision / `10.00%` per invocation; `>= 1.71%` / `1.82%` even on the narrower deterministic witness).
- **Verdict — Sub-regime B (`ViCoR`-style fast local-view visual reflex, `arXiv:2611.18723`): No-Go for advancement on this evidence.** Even granting a modeled perfect synchronous local-view visual guard, the study fails to clear both gates on sound evidence: (1) the sole scenario exceeding `>= 15%` net displacement after launch + collection + recovery overhead (`16.83%`, `512 / 3,043`) requires a hindsight `32`-batch broad oracle that merges inspection and logistics across `233` family transitions (dropping to `13.24%` at an `8`-batch horizon and `-106` net decisions under a restricted chooser); (2) both partitions leave the same `3` unobservable residual events (`0774dcaa` `op 575` growling, `e0aadb65-s01` `op 409` bang, `e0aadb65-s02` `op 109` delayed leg bleeding), yielding exact `95%` Clopper-Pearson upper bounds of `2.63%` (`3 / 330` ordinary) and `3.05%` (`3 / 285` combined) — neither can certify `<= 1%` under `S-EVIDENCE` conservative bounds; and (3) actual visual recognition accuracy on CDDA frames remains completely unmeasured. The `ViCoR`-style hypothesis remains open only for future separately authorized evaluation, not immediate advancement.
- **`#177` production No-Go stays strictly in force:** `#1083`'s production No-Go is unchanged; `#465`–`#471` remain parked in `Backlog` (`Horizon: Later`); zero live `#177` code, schema, or `SCALE_PATHS` edits are authorized; and `#1381` does **not** trigger `#1323` (whose future unseen holdout lineage remains completely untouched).
- **Strictly `$0.00` spent (read-only offline study):** zero live gameplay, zero provider API calls, zero PNG/WebP file reads, strictly confined to already-exposed textual development fixtures `0774dcaa` and `e0aadb65` on clean `main` (`7b12c3b38753cdabcece67b5a1c493b7aa28cd35`). Pinned one-off scratch analysis scripts (`extract.py` `ac0b62ca...`, `labels.py` `2d855d84...`, `study.py` `eb76e46d...`, `verify.py` `5e7e6a92...`; `summary.json` `b1ea0f4b...`) were kept outside the repository under the Lead's scratch directory per `#1381`'s zero-repo-edit scope; Lead re-ran `verify.py` (confirming independent SQL/host-log consistency and exact re-aggregation of stored per-run scores), and clean-context primary review independently recomputed corpus denominators and the combined partition from `trace.json` and `labels.py`.

[Issue #1381](https://github.com/CVX-Hull/enactive/issues/1381) · [Parent outcome #177](https://github.com/CVX-Hull/enactive/issues/177) · [Grandparent #445](https://github.com/CVX-Hull/enactive/issues/445) · [Unseen screening #1323](https://github.com/CVX-Hull/enactive/issues/1323) · [S1A–S5A blueprint (`#1299`)](../design/program-capability-slots-and-catalog-boundary.md) · [C1A–C5A blueprint (`#1300`)](../design/supervised-program-custody-and-monitor-boundary.md) · [H2-2026 research](../research-agency-foresight-and-nuanced-controls.md) · [13 December owner decision](../decisions/owner-decisions-archive.md#approve-1385-option-a-and-ready-1380-1381-2026-12-13) · [Exposed fixture record (`0774dcaa`)](2026-12-09-endurance-continuous-play-0774dcaa-1267.md)

## Corpus denominators, reproduction provenance, and existing foreground batching

Read-only textual/JSON/SQLite inspection covered exclusively the six already-exposed `#1267` development bundles (`0` PNG/WebP opens; zero inspection of `#1339`, `#1385`, `aa0683c3`, or any unseen holdout):

- `.runtime/evidence/endurance-continuous-play-1267-r3-0774dcaa-{s01,campaign}`
- `.runtime/evidence/endurance-continuous-play-1267-r2-e0aadb65-{s01,s02,s03,campaign}`

**Pinned analysis artifacts (stored outside the repository in the Lead's conversation scratch workspace to preserve zero runtime/code edits on `FREEZE_SHA = 880bdfa1`; reproduced via `.venv/bin/python -B extract.py && .venv/bin/python -B study.py && .venv/bin/python -B verify.py`):**

- `extract.py`: `ac0b62caaa61b4f710a05bbf9b5d970f5c7fa019926fd859c70b918bbedb990c`
- `labels.py`: `2d855d846c12cdb89d551b2a8316ebe968d2e729a8ee68c998bad5a9c68e0294`
- `study.py`: `eb76e46dfaedf75a17e6286f42bf0e81e3d22e76fb6d0ecbc4cb31e89c99db0d`
- `verify.py`: `5e7e6a9299f18c532cf670310f7184c956f6110decff7fe6b3e6a5b526f9ad27` (verifies independent SQL/host-log corpus aggregates and re-adds stored per-run scores; does not independently re-derive `labels.py`'s hindsight ranges)
- `summary.json`: `b1ea0f4b162b10a4c880e8f9e1e81c46512e5c5fc5ce0b22bff9c5acd75d8b16`

| Fixture | Foreground turns | Attempted inputs | Completed decisions | Actions incl. waits | Non-wait actions | Mean / Median / P90 / Max batch | Single / Multi-action share |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `0774dcaa` `s01` | 2,387 | 2,202 | 2,202 | 13,332 | 12,153 | `6.05` / `3` / `16` / `32` | `14.26%` / `85.74%` |
| `e0aadb65` `s01` | 498 | 461 | 460 | 2,173 | 2,144 | `4.72` / `3` / `11` / `23` | `22.83%` / `77.17%` |
| `e0aadb65` `s02` | 423 | 366 | 365 | 1,757 | 1,706 | `4.81` / `3` / `11` / `23` | `19.45%` / `80.55%` |
| `e0aadb65` `s03` | 27 | 17 | 16 | 32 | 28 | `2.00` / `1.5` / `5` / `6` | `50.00%` / `50.00%` |
| **`e0aadb65` combined** | **948** | **844** | **841** | **3,962** | **3,878** | **`4.71` / `3` / `11` / `23`** | **`21.88%` / `78.12%`** |
| **Pooled** | **3,335** | **3,046** | **3,043** | **17,294** | **16,031** | **`5.68` / `3` / `13` / `32`** | **`16.37%` / `83.63%`** |

- Three terminal Quit operations in `e0aadb65` (`s01` `op 462`, `s02` `op 368`, `s03` `op 18`) had unknown delivery (`17,299` total requested actions across `3,046` attempted inputs) and receive zero displacement credit.
- Foreground already batches **`83.63%`** (`2,545 / 3,043`) of completed decisions into multi-action batches (mean **`5.68`** actions/decision including waits, **`5.27`** excluding waits; `1,243` wait-bearing and `46` wait-only batches; max `32`). This directly reconciles against `0774dcaa` and `#1299` denominators and supersedes the approximate `~3.8` actions/decision figure previously cited in the research synthesis for these fixtures.

## Task-family segmentation and optimistic net foreground displacement

Because host traces store reasoning byte counts without raw assistant reasoning text, all `3,043` completed decisions were partitioned using single-annotator, agent-written hindsight rules and session-local operation ranges (`labels.py`) over public intents and action sequences:

- **Eligible candidate families:** Inspection / menu checks / status (`538`), Logistics / inventory / crafting / management (`459`), Navigation / exploration (`485`).
- **Excluded non-delegable families:** Ongoing danger & hazard management (`1,196`), Recovery (`138`), Setup / administration / other (`133`), Active combat (`77`), Unexpected UI / progress exceptions (`17`).

Requiring `>= 2` consecutive completed decisions within one family, session, and context cut yields **`330` candidate invocations covering `1,071` existing decisions**. Replay scoring stops strictly at **first action divergence** (zero credit for partial batches or post-divergence steps; no suffix restart). Per-invocation overhead is evaluated across launch-only (`-1` decision/run), `#1381`'s required realistic launch + collection/reorientation (`-2` decisions/run), and `+1` recovery decision whenever an invocation terminates on divergence, unexpected interruption, or unchanged-screen termination. Clearing the **`>= 15%`** screening bar requires **`>= 457`** net displaced completed decisions (`>= 501` against all `3,335` foreground turns). Primary rows below report the **`32`-batch horizon** (`broad32`, `grammar32`), with the **`8`-batch horizon** (`broad8`, `grammar8`) and **launch-only + recovery** variants shown explicitly for sensitivity.

### Ordinary single-family partition (per-family `32`-batch hindsight broad oracle `broad32`)

| Family | Invocations | Candidate decisions | Matched | Launch only (`-1`) | Launch + collect (`-2`) | Recovery charges | Net after recovery (`-2` + rec) | Share of `3,043` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Inspection | 126 | 351 | 335 | 209 | 83 | 11 | 72 | `2.37%` |
| Logistics | 108 | 341 | 338 | 230 | 122 | 15 | 107 | `3.52%` |
| Navigation | 96 | 379 | 317 | 221 | 125 | 41 | 84 | `2.76%` |
| **Pooled (`broad32`)** | **330** | **1,071** | **990** | **660** | **330** | **67** | **263** | **`8.64%`** |

Even granting all `1,071` candidate decisions with zero stopping loss, two-decision launch + collection overhead leaves only `411` decisions (`13.51% < 15%`). Per-fixture `broad32` net displacement after launch + collection + recovery is consistent across both fixtures: `0774dcaa` `187 / 2,202` (**`8.49%`**) and `e0aadb65` `76 / 841` (**`9.04%`**: `s01` `40` [`8.70%`], `s02` `36` [`9.86%`], `s03` `0` [`0.00%`]).

### Action-selection, horizon (`32`-batch vs. `8`-batch), overhead, and combined-partition sensitivity

| Scenario (pooled over `3,043` completed decisions) | Invocations | Matched | Launch + rec (`-1` + rec) | Launch + collect (`-2`) | Net after recovery (`-2` + rec) | Share (`-2` + rec) | Clears `>= 15%` (`-2` + rec)? |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **Mechanical witness** (single deterministic parameterized proposal) | 330 | 350 | `-306` (`-10.06%`) | `-310` | **`-636`** | **`-20.90%`** | No |
| **Restricted perfect chooser (`grammar32`, `32`-batch)** | 330 | 699 | `157` (`5.16%`) | `39` | **`-173`** | **`-5.69%`** | No |
| **Restricted perfect chooser (`grammar8`, `8`-batch)** | 330 | 689 | `151` (`4.96%`) | `29` | **`-179`** | **`-5.88%`** | No |
| **Broad oracle, ordinary partition (`broad8`, `8`-batch)** | 330 | 971 | `578` (`18.99%`) | `311` | **`248`** | **`8.15%`** | No |
| **Broad oracle, ordinary partition (`broad32`, `32`-batch)** | 330 | 990 | `593` (`19.49%`)* | `330` | **`263`** | **`8.64%`** | No |
| **Broad oracle (`broad32`), hindsight-profitable runs only** | <= 330 | — | — | — | **`304`** | **`9.99%`** | No |
| **Combined UI+logistics + 96 navigation (`grammar32`)** | 285 | 655 | `179` (`5.88%`) | `85` | **`-106`** | **`-3.48%`** | No |
| **Combined UI+logistics + 96 navigation (`grammar8`)** | 285 | 645 | `173` (`5.69%`) | `75` | **`-112`** | **`-3.68%`** | No |
| **Combined UI+logistics + 96 navigation (`broad8`, `8`-batch)** | 285 | 1,042 | `688` (`22.61%`) | `472` | **`403`** | **`13.24%`** | No |
| **Combined UI+logistics + 96 navigation (`broad32`, `32`-batch; `189` merged UI+logistics runs = `428` net [`14.07%`], `106` mixed runs, `233` transitions)** | 285 | 1,157 | `797` (`26.19%`) | `587` | **`512`** | **`16.83%`** (`0774`: `15.35%`, `e0aa`: `20.69%`) | **Yes (`broad32` oracle only)** |

\*Note on overhead assumption: under an ultra-optimistic launch-only + recovery model (`-1` + rec, omitting collection/reorientation), `broad32` reaches `593` (`19.49%`) and `broad8` reaches `578` (`18.99%`), whereas `#1381`'s explicit acceptance bar requires subtracting launch, collection, and recovery overhead (`-2` + rec). Under `grammar32`, inspection (`-106`) and logistics (`-119`) are net negative and standalone navigation yields only `+52` decisions (`1.71%`), rejecting all three families under that vocabulary. An audited four-batch bindle cycle (`0774dcaa` `r486–496` / `op 443–453`) illustrates how existing batching erodes savings: six matching decisions before action-4 divergence at `op 453` leave only `3` net decisions after overhead and recovery. Conversely, the combined `broad32` oracle (`512` net, `16.83%`) prevents a categorical claim that no controller can ever reach `15%`, yet drops below `15%` at an `8`-batch cap (`13.24%`) and collapses to `-106` under `grammar32`.

## Sub-regime A vs. Sub-regime B threat-adjacent false-continuation risk (`<= 1%` bar)

All figures below are **exact conditional exposure calculations** on direct-play traces (actual live false-continuation rates cannot be measured without an exercised controller). The primary threat definition counts reported hostile appearances (`T`), acute contact (`C`), unlocalized sound interruptions (`S`), and delayed injury (`D`), excluding ordinary thirst (`op 1313`) and tracking unexpected UI modals (`M`) and progress exceptions (`P`) separately. Under `#1300` `C3A`, synchronous deterministic safeguards have zero slippage while the asynchronous VLM monitor bounds `admitted_index - verdict_index <= 2`: an event observed in batch `i`'s post-frame can expose batch `i+1` while the completed verdict remains at `i-1`, and prevents admitting `i+2` **provided verdict `i` detects the event**. For undetected classes (such as unlocalized sound or delayed injury), further batches remain exposed until the run ends or another stop fires; accordingly, **per-invocation rates** count invocations with `>= 1` false continuation, while **per-delegated-decision rates** are **lower bounds** for undetected classes (and timely abstention gives a `0` lower bound).

### Sub-regime A — Mechanical-only stop predicates & `#1300` `C3A` asynchronous monitor slip stress (`broad32`)

| Broad-oracle exposure slice (`broad32`) | Primary threat edges | Delegated decisions | Invocations | Per delegated decision (lower bound) | Per invocation (`>= 1` slip) | Clears `<= 1%`? |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Inspection | 1 | 335 | 126 | `>= 0.30%` | `0.79%` | Standalone only (fails displacement at `2.37%`) |
| Logistics | 9 | 338 | 108 | `>= 2.66%` | `8.33%` | No |
| Navigation | 23 | 317 | 96 | `>= 7.26%` | `23.96%` | No |
| `0774dcaa` | 30 | 677 | 217 | `>= 4.43%` | `13.82%` | No |
| `e0aadb65` | 3 | 313 | 113 | `>= 0.96%` | `2.65%` | No (fails per-invocation) |
| **Pooled (ordinary partition)** | **33** | **990** | **330** | **`>= 3.33%`** | **`10.00%`** | **No** |
| **Pooled (combined UI+logistics + 96 nav)** | **36** | **1,157** | **285** | **`>= 3.11%`** | **`12.63%`** | **No** |
| **Pooled (deterministic mechanical witness)** | **6** | **350** | **330** | **`>= 1.71%`** | **`1.82%`** | **No** |

Using all `1,071` originally eligible candidate decisions still yields `>= 3.08%` pooled exposure. Mechanical-only stopping without game-specific harness rules (`ADR 006`) cannot establish which hostile transitions it would detect; combined with the displacement failure, **Sub-regime A is No-Go**.

### Sub-regime B — `ViCoR`-style fast local-view visual reflex (`arXiv:2611.18723`)

Granting a synchronous, player-owned local-view visual reflex **perfect** recognition of visible threats (`T`), acute contact (`C`), and unexpected modals (`M`) — while leaving unlocalized sound (`S`), delayed injury (`D`), and uncertain progress (`P`) unresolved — captures **`34 / 43` (`79.07%`)** reached interruptions and **`30 / 33` (`90.91%`)** primary threat edges under `broad32`, leaving **`3`** identical residual unobservable events in both partitions (`0774dcaa` `op 575` [`r638`, "Stop reading on growling"], `e0aadb65-s01` `op 409` [`r433`, nearby bang], `e0aadb65-s02` `op 109` [`r122`, right-leg bleeding]). Against the mechanical witness, `broad32` extends `313 / 330` (`94.85%`) of runs for `+640` matched decisions before overhead (while `grammar32` extends `196 / 330` [`59.39%`] for `+349`):

| Sub-regime B scenario (`broad32`) | Residual primary threats | Per delegated decision (lower bound) | Per invocation (`>= 1` slip) | Exact `95%` Clopper-Pearson upper bound (per inv.) | Paired displacement (`-2` + rec) | Clears both bars? |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `0774dcaa`, ordinary, perfect local guard | 1 | `>= 0.15%` | `0.46%` | `2.54%` | `8.49%` | No (displacement & bound) |
| `e0aadb65`, ordinary, perfect local guard | 2 | `>= 0.64%` | `1.77%` | `6.25%` | `9.04%` | No |
| **Pooled, ordinary, perfect local guard** | **3** | **`>= 0.30%`** | **`0.91%`** (`3 / 330`) | **`2.63%`** | **`8.64%`** | **No (displacement & `95%` bound)** |
| Pooled, ordinary, `+1` single missed guard | 4 | `>= 0.40%` | `1.21%` (`4 / 330`) | `3.07%` | `8.64%` | No |
| Pooled, ordinary, missed/late local guards | 33 | `>= 3.33%` | `10.00%` | `13.76%` | `8.64%` | No |
| **Pooled, combined UI+logistics + 96 nav, perfect local guard** | **3** | **`>= 0.26%`** | **`1.05%`** (`3 / 285`) | **`3.05%`** | **`16.83%`** (`broad32` only) | **No (`95%` bound & hindsight oracle only)** |

Note that the `0.91%` (`3 / 330`) vs. `1.05%` (`3 / 285`) invocation-rate difference is purely an invocation-denominator effect over the exact same `3` residual events (per delegated decision, the combined partition is lower: `0.26%` vs. `0.30%`). The real grounds for **Sub-regime B — No-Go for advancement on this evidence** are fourfold: (1) clearing `>= 15%` displacement after required overhead relies exclusively on a hindsight `32`-batch cross-family oracle (`16.83%`), collapsing to `13.24%` at `8` batches and `-106` under `grammar32`; (2) `3` residual unobservable events cannot certify `<= 1%` under `S-EVIDENCE` conservative bounds in either partition (`2.63%` and `3.05%` `95%` upper bounds); (3) a synchronous local view cannot undo damage incurred inside an already-admitted multi-action batch; and (4) actual visual recognition accuracy on off-screen cues, small HUD indicators, sounds, delayed injury, and ambiguous modals (`0774dcaa` `r1255`/`op 1154` accidental pickup filter; `r1994`/`op 1834` shore diving prompt) remains unmeasured. No published `ViCoR` performance numbers were transferred into these CDDA estimates.

## Blueprint alignment, limits, and disposition

- **Preserved boundaries:** strictly preserves `ADR 006` / `P-GENERALITY` (all semantic labels stay offline; zero game semantics in harness), `#1299` (`S1A`–`S5A`), and `#1300` (`C1A`–`C5A` / `C2A-2`, including exclusive generation-bound custody, strictly terminal Pause, capture-watermarked recovery, and low-risk stop-only monitoring).
- **Limits:** `labels.py` encodes single-annotator, agent-written hindsight ranges over public intents (without raw reasoning text); broad-oracle ceilings use hindsight; recovery overhead is modeled; and **free uncharged boundaries** exist where runs stop without a risk charge at context cuts (`2` uncharged post-cut threat edges: `0774dcaa` `op 1160`/`r1262` and `op 1179`/`r1283`) and hindsight family transitions into danger/recovery with no event marker (`6` into danger: `0774dcaa` `op 1380`, `2041`, `e0aadb65-s01` `op 59`, `65`, `e0aadb65-s02` `op 196`, `211`; `1` into recovery: `op 606`), which a live mechanical controller has no way to detect. Live visual-reflex accuracy, monitor timing, displacement, and gameplay failure rates remain unmeasured.
- **Final disposition:** **Sub-regime A — No-Go**; **Sub-regime B — No-Go for advancement on this evidence**. **`#1083`'s production No-Go on `#177` remains strictly in force**; `#465`–`#471` stay parked in `Backlog` (`Horizon: Later`). Because `#1381` fails its screening bar, **`#1381` does not trigger `#1323`**; `#1323`'s unseen holdout remains preserved until `#1385` seals a Q5-passing lineage and a concrete, non-oracle candidate architecture (demonstrating multi-decision displacement under realistic overhead and conservative `<= 1%` risk bounds) justifies spending the holdout under separate owner authorization.

- **Read-only study explorer:** `codex` `gpt-6.3-astra` (`high`, `585 s`, `--timeout 1200`, `0` PNG reads, `0` unexpected edits; `verify.py` re-executed by Lead); **Primary document review:** `claude-code` `claude-opus-5-5` (`high`, `420 s`, `--timeout 900`, `12` confirmed / `0` rejected findings resolved before PR), both logged in `data/evaluation/coding-agent-attempts.jsonl`.
