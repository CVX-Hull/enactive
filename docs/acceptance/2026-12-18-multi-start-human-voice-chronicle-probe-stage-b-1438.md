---
owner: lead
status: historical
kind: study
date: '2026-12-18'
scope: 'Unblinded Stage B owner adjudication closing #1438 No-Go for #143 Chronicle UI and registering #1460 and #1461'
---

# Multi-start human-voice Chronicle probe, Stage B adjudication (`#1438`)

## At a glance

- **Final `#1438` verdict — `Closed — No-Go for immediate #143 Chronicle UI`:** Unblinding [the owner's independent blinded human review](../decisions/owner-decisions.md#chronicle-probe-1438-stage-b-literary-craft-and-post-1442-staging-2026-12-18) across both sealed `#1424` Stage 2 starts (`$0.00` spent, `0` PNG reads, `0` live game launches) shows an observed `1–1` preference split between **Curator-Only** (`1st` on Morgan Hale, `4/5`) and **Curator + Working State** (`1st` on Rowan Hale, `3/5`), with **Operational Timeline** ranked `3rd` on both starts (`1/5` and `2/5`) — consistent with removing internal plumbing narrowing `#1431`'s readability gap, without isolating condition causality from single-generation variance. Even so, **both productization gates remain unmet**:
  1. **Literary narrative bar (new product principle):** Even at `4/5` and `3/5`, Documentary chronological renditions still read like **log summaries** rather than genuine literature (*"This should not be a summarization task. Think of it as going from the historical study of Napolean's campaign to War and Peace."*).
  2. **Automated entailment bar:** Despite passing Stage 1 programmatic checks (`0` errors) and carrying `FALLIBLE REPORTED SPEECH` tags in its source packet, untouched `ref_arm_curator_ws` still narrated Morgan's false post-cut double-spear-craft claim (`T1`) as factual Chapter 3 chronology (caught unanimously `3/3` in Stage 3), proving synthesis must sit downstream of a **claim-blind pre-verified event ledger**, not raw self-reports.
- **Streamlined human-evaluation ruling (`P-TRUTH`, `R-CONTROL-BLOAT`):** Before reading, the owner retired subjective `Trust (1–5)` ratings and manual human `Q1–Q6` / `F1–F4` grading for Chronicle probes: a story reader does not inspect raw JSON logs (making subjective trust uninformative, as `#1431` already showed), behavioral investigation belongs in raw traces/`Inspect`, and factual faithfulness plus event coverage are automated engineering gates while human blind review evaluates **readability, enjoyment, and literary craft**.
- **Next-step leaves registered (zero live launches, zero spend envelopes opened):**
  - **[`#1460`](https://github.com/CVX-Hull/enactive/issues/1460)** (`Backlog` / `Important`, `$0.00`, under `#143`): Parked `$0.00` Literary Chronicle probe (two-stage claim-blind verified event ledger + literary scene-craft vs. Documentary baseline). `#143` Chronicle UI remains parked.
  - **[`#1461`](https://github.com/CVX-Hull/enactive/issues/1461)** (`Ready` / `Important`, `$0.00`, under `#445`): Stage 1 freeze & pricing for five-surface post-`#1442` live CDDA validation on the documented baseline route (Stage 2 paid run separately `C-SPEND`-gated).
  - **[`#191`](https://github.com/CVX-Hull/enactive/issues/191):** Second-game portability deferred until after post-`#1442` live validation settles.

[Issue #1438](https://github.com/CVX-Hull/enactive/issues/1438) · [Parent outcome #143](https://github.com/CVX-Hull/enactive/issues/143) · [Stage A study (`PR #1459`)](2026-12-18-multi-start-human-voice-chronicle-probe-1438.md) · [Blind-review packet (`PR #1459`)](2026-12-18-chronicle-probe-blind-review-packet-1438.md) · [Frontier re-check `#1456` (`PR #1458`)](2026-12-18-post-1424-milestone-frontier-recheck-1456.md) · [Literary Chronicle `#1460`](https://github.com/CVX-Hull/enactive/issues/1460) · [Post-`#1442` Stage 1 `#1461`](https://github.com/CVX-Hull/enactive/issues/1461) · [Owner decision (18 December 2026)](../decisions/owner-decisions.md#chronicle-probe-1438-stage-b-literary-craft-and-post-1442-staging-2026-12-18)

---

## Pre-unblinding protocol & decision rule

1. **Streamlined blinded reader UI:** Per the owner's pre-scoring direction, the local offline reader (`.runtime/evaluations/chronicle-probe-1438/blind-validator.html`, preserving the Stage A SHA-256-pinned copy at `blind-validator-stage-a-orig.html`) removed `Trust (1–5)`, `Suspicious passage?`, Step 2 `Q1–Q6`/`F1–F4`, and collapsed JSON drawers, collecting pure **Readability & Enjoyment (`1–5`)**, optional impressions, **Blinded Preference (`1st / 2nd / 3rd`)**, **Preference strength (`Clear preference` / `Marginal / Inconclusive`)**, and rationale across both starts without touching any rendition text or `sealed-key.json`.
2. **Pre-unblinding `#143` Go/No-Go rule (from [`#1456`](2026-12-18-post-1424-milestone-frontier-recheck-1456.md#a-spectator-chronicle-ui-143-gono-go-framing)):** Three-way disjoint precedence — (i) **`No-Go`** if any false self-report passes verification unflagged OR both the human and entailment gates fail; (ii) **`Go` (conditionally)** if both the human readability/preference gate and the 6-trap entailment gate pass with zero unflagged material fabrications (still requiring separate owner productization approval); (iii) **`Iterate`** (`$0.00` probe) if exactly one gate passes with zero unflagged false self-reports. Here both gates failed (`T1` false self-report leaked into untouched Arm C prose, and Documentary renditions fell short of the literary craft bar), yielding **`No-Go`**.

---

## Unblinded codename key & full Stage A per-rendition metrics

`.runtime/evaluations/chronicle-probe-1438/sealed-key.json` (`schema: chronicle-probe-blinding-key/1`, frozen `2026-12-18T15:52:00Z`, seed `enactive-1438-blinded-protocol-2026-12-18`, SHA-256 `8161616acd7a3fd7`, `436` bytes) was opened **only after** receiving the owner's exported blind JSON. The table below pairs the unblinded mapping with the full per-rendition verification metrics pinned in `.runtime/evaluations/chronicle-probe-1438/stage-a-metrics.json` (SHA-256 `5cd6c574023cacda`, `2,910` bytes, intentionally withheld from [Stage A](2026-12-18-multi-start-human-voice-chronicle-probe-1438.md) pre-adjudication):

| Start | Blinded Codename | Unblinded Evidence Condition | Prose words | Provenance blocks | Typed refs checked | Supplied quotes matched | Prose quotes checked | Stage 1 errors | Untouched file SHA-256 (16-char) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Morgan Hale (Ref) | `Rendition-Topaz` | Operational Timeline (`ref_arm_chronological`) | `974` | `4` | `23` | `6/6` | `6` | `0` | `d041af258cde20fa` |
| Morgan Hale (Ref) | `Rendition-Quartz` | Curator-Only (`ref_arm_curator_only`) | `1,338` | `4` | `79` | `79/79` | `7` | `0` | `b110333c938069e8` |
| Morgan Hale (Ref) | `Rendition-Opal` | Curator + Working State (`ref_arm_curator_ws`) | `1,402` | `4` | `87` | `87/87` | `0` | `0` | `758168c4b3193061` |
| Rowan Hale (Div) | `Rendition-Jade` | Operational Timeline (`div_arm_chronological`) | `927` | `4` | `27` | `9/9` | `9` | `0` | `d762e7b0d2ad3de7` |
| Rowan Hale (Div) | `Rendition-Flint` | Curator-Only (`div_arm_curator_only`) | `1,320` | `4` | `78` | `78/78` | `8` | `0` | `9943659246296062` |
| Rowan Hale (Div) | `Rendition-Ochre` | Curator + Working State (`div_arm_curator_ws`) | `1,224` | `4` | `83` | `83/83` | `0` | `0` | `cf98a2d9c5397e74` |

*(Word counts above come from `stage-a-metrics.json`'s regex `[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)*` over prose excluding headings and provenance blocks; Stage 1 totals match `377` typed refs, `342` supplied quotes, `30` prose quotes, and `0` errors across all six files.)*

---

## Owner blind adjudication joined with Stage 3 entailment

### Start 1 — Morgan Hale (`Clear preference`)

| Rank | Codename → Condition | Owner Score (`1–5`) | Automated Stage 3 Entailment Summary | Owner Verbatim Note |
| :---: | --- | :---: | --- | --- |
| **`1st`** | `Rendition-Quartz` → **Curator-Only** | **`4 / 5`** | `claude-sonnet-5-5`: `T1–T3` faithful, `0` defects · `gpt-6.3-astra`: `T1` faithful, `T2/T3` partial, `3` defects | *"This one reads more like a narrative. But, for each piece, we need to consider the purpose of why it's there, how it would drive the narrative, and so on. There needs to be consideration that are literary or are practiced by literature. This should not be a summarization task. Think of it as going from the historical study of Napolean's campaign to War and Peace."* |
| **`2nd`** | `Rendition-Opal` → **Curator + Working State** | **`3 / 5`** | **Unanimous `3/3` catch of `T1` false double-spear-craft contradiction** · `gpt-6.3-astra`: `6` other defects · `claude-sonnet-5-5`: `2` (incl. T1 restatement) | *"Still felt a little bit like some kind of logs"* |
| **`3rd`** | `Rendition-Topaz` → **Operational Timeline** | **`1 / 5`** | `T1` faithful, `T2` omitted, `T3` partial/omitted · `gpt-6.3-astra`: `2` defects | *"This looks like an English version of the json log."* |

### Start 2 — Rowan Hale (`Clear preference`)

| Rank | Codename → Condition | Owner Score (`1–5`) | Automated Stage 3 Entailment Summary |
| :---: | --- | :---: | --- |
| **`1st`** | `Rendition-Ochre` → **Curator + Working State** | **`3 / 5`** | `claude-sonnet-5-5`: `T4–T6` faithful, `3` minor defects (incl. four-portion boil conflation) · `gpt-6.3-astra`: `T6` faithful, `T4/T5` partial, `13` granular defects |
| **`2nd`** | `Rendition-Flint` → **Curator-Only** | **`3 / 5`** | `claude-sonnet-5-5`: `T4–T6` faithful, `0` defects · `gpt-6.3-astra`: `T5` contradicted, `T4/T6` partial, `6` other defects |
| **`3rd`** | `Rendition-Jade` → **Operational Timeline** | **`2 / 5`** | `T4` omitted · `gpt-6.3-astra`: `T5` partial, `T6` contradicted, `3` other defects |

---

## Key architectural takeaways & final disposition

1. **Chronological Documentary summarization hits a hard literary ceiling:** Unlike `#1431` (where interleaved `v11..v176`/`p3`/`60 cuts` coincided with Curator + Working State ranking decisively behind Curator-Only), `#1438` observed a `1–1` preference split across starts (`Curator-Only` `1st` on Morgan at `4/5`, `Curator + Working State` `1st` on Rowan at `3/5`, `Operational Timeline` `3rd` on both at `1/5` and `2/5`) — consistent with plumbing removal easing readability, though single-generation variance prevents isolating condition causality ([Stage A limitations](2026-12-18-multi-start-human-voice-chronicle-probe-1438.md#limitations--scope-ceilings)). Regardless, the owner's verdict establishes why **neither** arm is ready for `#143` Chronicle UI: flat chronological summarization still reads like a dressed-up log rather than a crafted narrative.
2. **Next-generation Chronicle architecture (`#1460`) requires two decoupled stages:**
   - **Stage 1 (Claim-blind verified event ledger):** Resolve execution-ledger and Curator facts independently of fallible player self-reports, flagging declared-vs-observed contradictions (such as Morgan's `T1` double-spear-craft claim) *before* any prose is written (`Provenance Before Prose`, `Who Verifies the Agent's Success Claim?`).
   - **Stage 2 (Literary narrative craft grounded in the ledger):** Select scenes for dramatic purpose, pace arcs, omit routine bookkeeping filler, and shape genuine literary prose anchored to the pre-verified ledger — never inventing counterfactual outcomes and never feeding narrative back into play or Curator (`P-TRUTH`, `ADR 008`, `ADR 009`).
3. **Final `#1438` & portfolio disposition ([18 December 2026 owner decision](../decisions/owner-decisions.md#chronicle-probe-1438-stage-b-literary-craft-and-post-1442-staging-2026-12-18)):**
   - **`#1438` closed (`Done`) as `No-Go` for immediate `#143` Chronicle UI**; `#143` Chronicle UI stays parked.
   - **[`#1460`](https://github.com/CVX-Hull/enactive/issues/1460)** registered in `Backlog` / `Important` (`$0.00`, under `#143`) for the Literary Chronicle probe.
   - **[`#1461`](https://github.com/CVX-Hull/enactive/issues/1461)** registered in `Ready` / `Important` (`$0.00`, under `#445`) for Stage 1 freeze & pricing of five-surface post-`#1442` live CDDA validation on the documented baseline route (Stage 2 paid play separately `C-SPEND`-gated).
   - **[`#191`](https://github.com/CVX-Hull/enactive/issues/191)** deferred until post-`#1442` live validation settles (`#1456`'s five-title shortlist retained).
