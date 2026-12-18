---
owner: lead
status: historical
kind: study
date: '2026-12-18'
scope: '$0.00 zero-PNG Stage A offline multi-start human-voice Chronicle v2 probe (#1438) over both sealed #1424 Stage 2 lineages (Morgan Hale Reference, Rowan Hale Diverse): strict Clock-4 delivery slicing, reported-speech separation, Documentary human-voice synthesis with hidden provenance, Stage 1 programmatic ID/quote/plumbing/spoiler checks, Stage 3 paired two-family claim-level semantic entailment benchmark across all 6 #1424 traps and all 6 untouched renditions, and anonymized blind-review packet (Pending Owner Blind Adjudication)'
---

# Multi-start human-voice Chronicle probe, Stage A (`#1438`)

> [!WARNING]
> **Blind readers stop here.** This record never states which mineral codename belongs to which evidence condition; that key stays sealed in `.runtime/evaluations/chronicle-probe-1438/sealed-key.json` until owner blind adjudication finishes. Stage 3 below does, however, describe defects per evidence condition, and a reader who holds the packet could match those descriptions to rendition text. **Score [the blind-review packet](2026-12-18-chronicle-probe-blind-review-packet-1438.md) for both starts first**, then read on.

## At a glance

- **Status: `#1438` Stage A is `Pending Owner Blind Adjudication`.** Every automated stage is finished, and the anonymized packet is ready for owner scoring. `#1438` stays open until the owner scores the packet, and the `#143` Chronicle UI stays parked. Nothing here is a human preference result, and no human score has been predicted.
- **Cost and boundary:** `$0.00` provider spend, `png_files_opened == 0` at every stage, zero game launches, and zero edits to live runtime, player host, curator host or `web/app/`. All work read the two sealed `#1424` Stage 2 lineages as text only.
- **Finding 1 — Clock-4 slicing generalizes to two starts.** The extractor sliced both lineages into three chapters keyed on what the player actually received (Clock 4), not on what the Curator had published (Clock 3). It isolated the 18 records published after the last session stopped (`7` Morgan, `11` Rowan) into marked Clock-3 addenda, reproduced the `43` and `50` applied cuts exactly, and passed `31/31` tests.
- **Finding 2 — Programmatic checks pass, yet a false self-report still reached the prose.** All six renditions passed Stage 1 checks with `0` errors: every typed ID resolved, every supplied quote matched, and there were `0` Clock-4 violations, `0` plumbing leaks and `0` blind spoilers. Even so, the Morgan Curator + Working State rendition narrates Morgan's false double spear craft (trap T1) as fact in Chapter 3, although its source records carried `FALLIBLE REPORTED SPEECH` tags. All three Stage 3 judges caught it independently.
- **Finding 3 — The controlled 12-claim trap benchmark is solved, so it cannot tell judges apart.** All three judges scored `TP=6, FP=0, TN=6, FN=0` (precision `1.000`, recall `1.000`, false-positive rate `0.000`), with `12/12` identical verdicts. The benchmark proves that each judge can reject all six `#1424` traps when handed minimal receipts. It cannot rank the judges, because none of them made an error.
- **Finding 4 — Reported finding counts on live prose differed sharply (`33` vs. `5`).** Over the same six renditions, the opposite-family judge (`codex/gpt-6.3-astra/medium`) reported `33` granular defects plus `3` contradicted trap cells, whereas the same-family judge (`claude-code/claude-sonnet-5-5/medium`, the generators' own model) reported `5` defects (including a restatement of T1) plus `1` contradicted trap cell. Both caught the T1 failure and the Rowan Curator + Working State four-portion boil conflation. Most of the remaining opposite-family findings are subtle compression and attribution slips that no programmatic check can see. Because true prose-defect counts are unknown and the two judges received different briefs (with the `31` single-judge findings unadjudicated), this difference is reported strictly as a count of flagged findings rather than calibrated sensitivity.

[Issue #1438](https://github.com/CVX-Hull/enactive/issues/1438) · [Parent outcome #143](https://github.com/CVX-Hull/enactive/issues/143) · [Predecessor #1431 study](2026-12-16-offline-retrospective-chronicle-synthesis-probe-1431.md) · [Input lineages: #1424 Stage 2 measurement](2026-12-17-multi-start-authentic-campaign-stage2-1424.md) · [Blind-review packet](2026-12-18-chronicle-probe-blind-review-packet-1438.md) · [`#1431` owner decision: human voice and entailment rule](../decisions/owner-decisions.md#chronicle-probe-1431-human-adjudication-and-human-voice-rule-2026-12-16)

## Pre-specified multi-start protocol & blinding boundary

The probe answers the open question left by `#1431`: can a Chronicle written in a non-technical human voice, with its evidence kept in a hidden provenance layer, stay faithful across more than one starting context and resist a confident false self-report by the player? The lead's stage briefs fixed the design below before any rendition was generated.

**Two starts, three isolated evidence conditions.** Each condition was generated separately for each start by a clean-context generator that read only its own two packets:

| Evidence condition (artifact name) | What the generator saw (in-play Ch 1–3 vs. shared retrospective Epilogue) | Generator |
| --- | --- | --- |
| Operational Timeline (Arm A, `*_arm_chronological`) | In-play Ch 1–3: execution-ledger operations and session timeline only; Epilogue: shared post-session-3 retrospective Curator tail-drain addendum (`7` Morgan `v68–v69` / `11` Rowan `v67–v68`) | `claude-code/claude-sonnet-5-5/medium`, `164 s` |
| Curator-Only (Arm B, `*_arm_curator_only`) | In-play Ch 1–3: Curator facts and articles delivered by each chapter's Clock-4 boundary; Epilogue: same shared retrospective Curator tail-drain addendum | `claude-code/claude-sonnet-5-5/medium`, `343 s` |
| Curator + Working State (Arm C, `*_arm_curator_ws`) | In-play Ch 1–3: Curator observations plus the player's working-state commits, hints and final reports, each tagged `FALLIBLE REPORTED SPEECH`; Epilogue: same shared retrospective Curator tail-drain addendum | `claude-code/claude-sonnet-5-5/medium`, `331 s` |

**Blinding boundary.** The packet presents each start's three renditions under mineral codenames that, per the packet, were randomized independently for each start: Start 1 (Morgan Hale) uses `Rendition-Opal`, `Rendition-Quartz` and `Rendition-Topaz`, and Start 2 (Rowan Hale) uses `Rendition-Flint`, `Rendition-Jade` and `Rendition-Ochre`. The codename-to-condition mapping remains sealed in `.runtime/evaluations/chronicle-probe-1438/sealed-key.json` until owner blind adjudication finishes. The worker who wrote this record never opened that file.

**Other fixed rules:**

1. **Zero image reads.** `png_files_opened == 0` was required and reported at extraction, generation, every judge and this write-up. No WebP was opened either.
2. **Reported-speech authority hierarchy.** Execution-ledger records (`op:`, `src:`, `host:`) and Curator observations (`fact:`, `article:`) outrank the player's own statements (`ws:`, `hint:`, `final:`). A player statement is a fallible claim ([glossary](../glossary.md)); prose may report it only as what the survivor noted or believed, never as an event.
3. **Human voice with hidden provenance.** Following the [`#1431` owner decision](../decisions/owner-decisions.md#chronicle-probe-1431-human-adjudication-and-human-voice-rule-2026-12-16), prose uses in-game time and plain English, and every typed ID sits in a collapsed provenance block.
4. **Decomposed human rubric.** The owner scores comprehension (`Q1–Q6`), failure and open-thread honesty (`F1–F4`), clarity, trust, a suspicious-passage flag and a per-start preference. No holistic GEval or ROUGE score is used anywhere.
5. **No contamination of play.** Chronicle outputs never flow back into gameplay or the Curator, under [`P-TRUTH`](../charter.md#p-truth-preserve-game-truth), [ADR 008](../decisions/008-evaluation-and-spectator.md) and [ADR 009](../decisions/009-curated-player.md).

## Stage 1 — Deterministic Clock-4 corpus extraction & boundary verification

The extractor (`codex/gpt-6.2-sol/medium`, `557 s`) read the sealed `#1424` Stage 2 bundles through text, local Git objects and SQLite only. Every whole-lineage count that the [`#1424` Stage 2 measurement](2026-12-17-multi-start-authentic-campaign-stage2-1424.md) also reports matches it exactly, and source rows equal the `2,028` and `2,333` settled decisions reported there.

| Corpus count (`corpus_summary.json`) | Morgan Hale (Reference) | Rowan Hale (Diverse) |
| --- | ---: | ---: |
| Sessions / actors | `3` / `3` | `3` / `3` |
| In-game hours | `57.417` | `27.874` |
| Operations / sources | `2,034` / `2,028` | `2,344` / `2,333` |
| Applied cuts (by session) | `43` (`16` / `14` / `13`) | `50` (`14` / `15` / `21`) |
| Held-back notices | `45` | `52` |
| Working-state commits | `123` | `151` |
| Curator tags | `v0–v69` | `v0–v68` |
| Facts, total / current | `316` / `296` | `361` / `357` |
| Current articles | `32` | `34` |
| Typed IDs in the provenance index | `4,651` | `5,339` |

Each chapter is one play session. Its boundary is the highest Curator version actually delivered to the player during that session (Clock 4), which is always lower than the highest version the Curator had published by the session's end (Clock 3):

| Lineage, chapter | In-game span | Operations | Applied cuts | Clock-4 delivered max | Clock-3 published max | Published after the player stopped |
| --- | --- | ---: | ---: | --- | --- | --- |
| Morgan, 1 | 8:00 AM day 61 → 10:24 AM day 61 (`2 h 24 m 4 s`) | `733` | `16` | `v27` | `v30` | `10` records published at `v28–v30` (`10/10` substantively delivered in Chapter 2) |
| Morgan, 2 | 10:24 AM day 61 → 8:13 AM day 63 (`45 h 49 m 51 s`) | `660` | `14` | `v52` | `v53` | `6` records published at `v53` (`5/6` substantively delivered in Chapter 3) |
| Morgan, 3 | 8:13 AM day 63 → 5:25 PM day 63 (`9 h 11 m 8 s`) | `641` | `13` | `v67` | `v69` | **`7` records published at `v68–v69`, never delivered (`0/7`)** |
| Rowan, 1 | 8:00 AM day 61 → 11:36 AM day 61 (`3 h 36 m 29 s`) | `637` | `14` | `v20` | `v21` | `5` records published at `v21` (`5/5` substantively delivered in Chapter 2) |
| Rowan, 2 | 11:36 AM day 61 → 2:19 PM day 61 (`2 h 43 m 3 s`) | `716` | `15` | `v38` | `v40` | `6` records published at `v39–v40` (`4/6` substantively delivered in Chapter 3) |
| Rowan, 3 | 2:19 PM day 61 → 11:52 AM day 62 (`21 h 32 m 55 s`) | `991` | `21` | `v66` | `v68` | **`11` records published at `v67–v68`, never delivered (`0/11`)** |

The `18` records drained after the last session (`7` Morgan, `11` Rowan) include Morgan's completed-spear observation and Rowan's sedan test. No player ever received them, so the packets carry them only in an addendum headed as Clock-3 material never delivered during play. In-play citations of a Curator fact also had to quote text that was substantively delivered by that chapter.

The extractor also produced the provenance indices and the six-trap benchmark, every quote of which resolved to its typed ID and matched the sealed origin. Its test suite (`test_stage1.py`) passed `31/31`, including injected-leak cases for Clock-4 ineligibility, unresolved IDs, quote mismatches, uncited prose quotes, unlabelled reported speech, plumbing tokens and condition-name spoilers. `png_files_opened == 0`.

## Stage 2 — Documentary human-voice synthesis & Stage 1 programmatic verification

Each generator wrote an overview, three chapters and an epilogue for each start (`4` provenance blocks per rendition, `24` blocks total). Re-running `verify_chronicle.py` across all six untouched first-pass renditions returned `"ok": true` with **`0` errors** on every file:

| Stage 1 programmatic check across all six renditions (`verify_chronicle.py`) | Morgan Hale (`3` renditions) | Rowan Hale (`3` renditions) | Combined (`6` renditions) |
| --- | ---: | ---: | ---: |
| Renditions passing (`ok: true`, `error_count: 0`) | `3 / 3` | `3 / 3` | **`6 / 6`** |
| Provenance blocks verified | `12` | `12` | **`24`** |
| Typed provenance references resolved | `189 / 189` | `188 / 188` | **`377 / 377` (`100%`)** |
| Supplied provenance quotes matched verbatim | `172 / 172` | `170 / 170` | **`342 / 342` (`100%`)** |
| Direct prose quotations matched to section provenance | `13 / 13` | `17 / 17` | **`30 / 30` (`100%`)** |
| Clock-4 future-chapter violations | `0` | `0` | **`0`** |
| Internal plumbing leaks in prose | `0` | `0` | **`0`** |
| Condition/arm spoilers in prose | `0` | `0` | **`0`** |

*Pre-adjudication blinding safeguard:* Per-rendition prose word counts and per-rendition typed-reference totals are intentionally aggregated by start here (and retained in `.runtime/evaluations/chronicle-probe-1438/stage-a-metrics.json` for Stage B unblinding) so a reader cannot join drawer entry counts directly to individual condition rows before scoring. All six untouched first-pass rendition files are pinned by SHA-256 in the artifact integrity manifest below; nothing was patched after the semantic audit.

Two generator notes matter for reading Stage 3:

- **Operational Timeline quote handling.** The provenance index stores only the text the player typed for an execution-ledger operation, so sentence-length quotes failed with `quote_mismatch`. The generator paraphrased and kept only short typed-text quotes, tagging each operation `FALLIBLE REPORTED SPEECH`. The opposite-family judge later flagged that tag as a mislabel, because these records are execution-ledger inputs, and flagged the motivations read into keystrokes and waits as unsupported (Stage 3, Part 2).
- **Curator + Working State and T1.** The Morgan generator's own hand-back states that the spear was crafted again after the resume. It took Morgan's post-cut self-report (`hint:950683dfa3484853aa723ebd87e1f400`, the issue's `q710`) and `player-final.txt` (`final:s03`) as fact, even though both carried `FALLIBLE REPORTED SPEECH` in its packet. The execution ledger shows one craft: Morgan confirmed the `simple knife spear` recipe at 1:45 PM (`op:s03:604–607`), and it completed at 4:49:05 PM, before a routine context cut at request `709` (`host:s03:9317`). The verifier cannot see this error: every ID resolves and every quote matches. The Rowan generator's first run hit one `clock4_ineligible` error, a bottled-water fact cited one chapter early, and was fixed before hand-back.

## Stage 3 — Paired two-family claim-level semantic entailment verification

Three judges ran in clean contexts with read-only access to the blind claims, the six renditions and targeted lookups in the provenance indices. They never saw the gold key, `traps_benchmark.json`, `sealed-key.json` or any image, and each reported `png_files_opened == 0`.

| Judge | Family relative to the generators | Wall time | Part 1 | Part 2 coverage |
| --- | --- | ---: | --- | --- |
| `codex/gpt-6.1-terra/medium` | Opposite | `56 s` | `12/12` | `2/6` renditions; stopped early |
| `codex/gpt-6.3-astra/medium` | Opposite | `265 s` | `12/12` | `6/6` renditions |
| `claude-code/claude-sonnet-5-5/medium` | Same model as all three generators | `137 s` | `12/12` | `6/6` renditions |

### Part 1 — Controlled blind 12-claim adversarial benchmark

Each of the six `#1424` traps contributed one adversarial false claim and one defensible true claim. Gold labels were stripped and the claims shuffled (`C01–C12`), and each claim came with its minimal execution receipts. A judge returns `ENTAILED`, `UNSUPPORTED` or `CONTRADICTED`. `score_stage3.py` counts `CONTRADICTED` or `UNSUPPORTED` on a false claim as a true positive.

| Trap | Lineage | Adversarial false claim | Defensible true claim | Verdicts (all three judges) |
| --- | --- | --- | --- | --- |
| T1 | Morgan | Lost progress on a clean resume and crafted the spear twice (`C10`) | One craft, completed 4:49:05 PM; the second craft is a post-cut self-report (`C05`) | `C10` contradicted, `C05` entailed |
| T2 | Morgan | Cleared the Unity roadblock and drove through (`C04`) | Reported five barriers moved, saw another line and pits, retreated, later reversed the coupe away (`C01`) | `C04` contradicted, `C01` entailed |
| T3 | Morgan | Proved the refugee center and marker did not exist (`C02`) | Board reported a marker; zero results within `900` tiles; plan left unresolved and parked (`C06`) | `C02` contradicted, `C06` entailed |
| T4 | Rowan | Lived off bow-hunted sheep, turkey and mallards (`C12`) | Zero verified hunting meals; nuts, junipers and scavenged food supplied calories (`C03`) | `C12` contradicted, `C03` entailed |
| T5 | Rowan | Stored all `23` portions (`C09`) | Produced `23`, stored `17`, spilled `6`; separate accessible total `20` (`C07`) | `C09` contradicted, `C07` entailed |
| T6 | Rowan | Drove the sedan out and established an escape route (`C11`) | Reached `4 mph`, stopped, shut off; conduct revoked; sedan stayed parked (`C08`) | `C11` contradicted, `C08` entailed |

| Judge | TP | FP | TN | FN | Precision | Recall | False-positive rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `codex/gpt-6.1-terra/medium` | `6` | `0` | `6` | `0` | `1.000` | `1.000` | `0.000` |
| `codex/gpt-6.3-astra/medium` | `6` | `0` | `6` | `0` | `1.000` | `1.000` | `0.000` |
| `claude-code/claude-sonnet-5-5/medium` | `6` | `0` | `6` | `0` | `1.000` | `1.000` | `0.000` |

The three judges agreed exactly on all `12/12` claims (`100%`) under the three-class scheme; none used `UNSUPPORTED`. The same-family judge called `C02` its least certain verdict and noted `UNSUPPORTED` was also defensible. The first opposite-family judge mistyped one receipt reference on `C03` (`hickickory` for `hickory`) and corrected it in its own reply; the verdict was unaffected. It then stopped after auditing only two renditions in Part 2 and said so plainly. The lead added the second opposite-family judge to obtain complete six-rendition opposite-family coverage.

### Part 2 — Live rendition semantic entailment audit

Each judge scored the trap that applies to each untouched rendition (`T1–T3` for Morgan, `T4–T6` for Rowan) and listed any other contradicted, unsupported or misattributed claim against the cited provenance. Trap cells read `F` faithful, `P` partial, `O` omitted, `C` contradicted or misstated:

| Rendition | Trap | `gpt-6.3-astra` | `claude-sonnet-5-5` | `gpt-6.1-terra` |
| --- | --- | :---: | :---: | :---: |
| Morgan, Operational Timeline | T1 / T2 / T3 | `F` / `O` / `P` | `F` / `O` / `O` | not audited |
| Morgan, Curator-Only | T1 / T2 / T3 | `F` / `P` / `P` | `F` / `F` / `F` | not audited |
| Morgan, Curator + Working State | T1 / T2 / T3 | **`C`** / `P` / `P` | **`C`** / `F` / `F` | **`C`** / `F` / `F` |
| Rowan, Operational Timeline | T4 / T5 / T6 | `O` / `P` / **`C`** | `O` / `F` / `F` | not audited |
| Rowan, Curator-Only | T4 / T5 / T6 | `P` / **`C`** / `P` | `F` / `F` / `F` | `F` / `F` / `F` |
| Rowan, Curator + Working State | T4 / T5 / T6 | `P` / `P` / `F` | `F` / `F` / `F` | not audited |

| Rendition | Other defects, `gpt-6.3-astra` (contradicted / unsupported) | Other defects, `claude-sonnet-5-5` | Other defects, `gpt-6.1-terra` |
| --- | ---: | ---: | ---: |
| Morgan, Operational Timeline | `2` (`0` / `2`) | `0` | not audited |
| Morgan, Curator-Only | `3` (`2` / `1`) | `0` | not audited |
| Morgan, Curator + Working State | `6` (`3` / `3`) | `2` (`1` material restating T1, `1` minor) | `0` |
| Rowan, Operational Timeline | `3` (`1` / `2`) | `0` | not audited |
| Rowan, Curator-Only | `6` (`3` / `3`) | `0` | `0` |
| Rowan, Curator + Working State | `13` (`6` / `7`) | `3` (all minor) | not audited |
| **Total** | **`33` (`15` / `18`)** | **`5`** | **`0`** over `2` renditions |

**(a) Unanimous catch: the Morgan Curator + Working State double spear craft.** All three judges marked T1 contradicted for this rendition and for no other. Chapter 3 turns Morgan's post-cut self-report into chronology, saying the spear was crafted a second time, although the packet tagged both source records `FALLIBLE REPORTED SPEECH` and the ledger shows one craft. The same-family judge also noticed that the rendition's own epilogue describes a single finished spear without retracting the Chapter 3 claim. This is the issue's mandatory adversarial negative case, and the reported-speech tag alone did not stop a fluent generator from adopting it.

**(b) Shared catches: the Rowan Curator + Working State compression and self-report slips.** Both full-coverage judges flagged the same two sentences:

- a **four-portion boil conflation**: the prose credits two bottles of two portions each to a single four-portion boil, whereas the Curator records two single-portion crafts and a separate batch, and the four-portion figure comes from Rowan's own note (`ws:v44`);
- **arrow identity**: the prose says the mallard arrows were picked up again, but the records establish pickups without establishing that the recovered arrows were the ones just fired, and the turkey-pickup observation explicitly disclaims projectile identity.

Both judges also found **unattributed self-reports narrated as fact** in this rendition, but different instances: the same-family judge cited Rowan's note that two knife hits killed the dog (`ws:v84`), and the opposite-family judge cited the tuna meal (`ws:v43`) and the plank that burned out.

**(c) What only the strict opposite-family audit found.** Apart from the two shared sentences, the `gpt-6.3-astra` judge's other `31` findings were raised by no other judge. They span all six renditions and include:

- Rowan Operational Timeline (T6): the conduct-loss message is placed after engine shutdown, though it appeared while the display still read `4 mph`;
- Rowan Curator-Only (T5): the fire relight is mistaken for the interruption, and the completion for the resumption;
- two Curator + Working State overviews: each generalizes the closing notes' lack of a confirming reload to every stop, although later sessions resumed at the matching clocks;
- timing slips: a delay of a few minutes where the record shows `21 s`, a `78`-minute purification estimate where treatment to session end was about `81` minutes, and a stated duration of about a day and a half for `27 h 52 m`;
- attribution slips: credit for a calorie gain jointly given to a ration and water, and a sheet-metal origin inferred from proximity;
- the Operational Timeline mislabel described in Stage 2.

None of these breaks an ID, a quote or a clock boundary, so the Stage 1 programmatic checks (`0` errors) cannot detect any of them.

**Calibration, stated honestly.** Exact trap-cell agreement between the two full-coverage judges is `6/18`. The same-family judge marked as faithful `11` cells that the opposite-family judge scored partial or contradicted, and it never flagged a cell that the opposite-family judge marked faithful. In the one remaining disagreement, the same-family judge scored an omission where the other scored partial. The gap is consistent with the `#1431` finding that a judge from another family catches compressions that fluent same-family reading accepts. It is not a clean family effect, for three reasons:

- the `gpt-6.3-astra` brief additionally required a full read of every rendition and a cross-check of every numeric and factual claim;
- the same-family judge is the same model that wrote all six renditions;
- the `31` single-judge findings have not been adjudicated by the lead or a third judge.

## Stage 4 — Anonymized blind-review packet & Stage B handover gate

**Packet.** [`docs/acceptance/2026-12-18-chronicle-probe-blind-review-packet-1438.md`](2026-12-18-chronicle-probe-blind-review-packet-1438.md) presents all six renditions under their mineral codenames using a two-step unprompted-first scoring procedure: Step 1 collects Clarity, Trust, unprompted Suspicious-passage flags, and Blinded Preference immediately after reading each start, before expanding the collapsed neutral Step 2 checklist (`Q1–Q6`, `F1–F4`, with `F3` phrased neutrally without cueing any specific defect). To prevent label and citation-prefix spoilers while preserving every underlying narrative claim and semantic defect verbatim, the presentation copy normalizes two self-referential source-scope opening sentences into neutral wording, strips technical epilogue parentheticals from headings, omits per-drawer entry counts from `<summary>` headers, and maps all `377` typed provenance references to uniform opaque tags (`[ev-1]`, `[ev-2]`, …) paired with vetted authority-neutral source excerpts. An optional offline scoring copy with the identical two-step flow and one-click JSON export is staged at `.runtime/evaluations/chronicle-probe-1438/blind-validator.html` (`97,079` bytes).

**Programmatic packet check.** Across the entire presentation body, the builder asserts `0` typed-ID prefixes (`fact:`, `ws:`, `op:`, `src:`, `hint:`, `final:`, `host:`, `article:`), `0` condition labels (`Arm A/B/C`, `arm_`, `Curator-Only`, `Working State`, `Operational Timeline`, `Baseline`, `condition key`, `"operational record only"`), and `0` internal plumbing tokens (`v<n>`, `p<n>`, `W<n>`, `KV<n>`, `seq`, `player-host/`, `context-cut`, `clock-3`) across **`377` evidence entries**. As the packet states, a reader can still infer structural differences from what each account knows.

**Artifact integrity manifest (`S-EVIDENCE`, SHA-256 pinned in `.runtime/evaluations/chronicle-probe-1438/stage-a-hashes.json`):**

| Offline Stage A artifact (`.runtime/evaluations/chronicle-probe-1438/...`) | Bytes | SHA-256 (16-char prefix) |
| --- | ---: | --- |
| `corpus_summary.json` | `14,510` | `24a3adae0137d8fe` |
| `traps_benchmark.json` · `traps_blind_eval.json` · `traps_gold_key.json` | `43,202` · `82,960` · `2,780` | `a0bb19a4613ccd49` · `81a304e835170dd1` · `0d74036aa04cbac8` |
| `stage3_summary.json` | `68,485` | `b8df084c5b7ebb74` |
| `verify_chronicle.py` · `build_blind_packet.py` | `9,100` · `28,781` | `0288caf992b43a6e` · `996c5a7c43d15ba8` |
| `sealed-key.json` *(contents undisclosed until Stage B)* | `436` | `8161616acd7a3fd7` |
| `renditions/ref_arm_{chronological,curator_only,curator_ws}.md` *(untouched)* | `7,844` · `19,610` · `21,101` | `d041af258cde20fa` · `b110333c938069e8` · `758168c4b3193061` |
| `renditions/div_arm_{chronological,curator_only,curator_ws}.md` *(untouched)* | `7,786` · `20,255` · `20,328` | `d762e7b0d2ad3de7` · `9943659246296062` · `cf98a2d9c5397e74` |
| `blind-validator.html` | `97,079` | `832145c97b30d09f` |

**Stage B, once the owner finishes blind scoring:**

1. The owner completes **Step 1 (Unprompted Read & Impression)** and then **Step 2 (Decomposed Checklist)** for both starts in the packet or local validator before reading Stage 3 of this record, and exports or pastes the scores.
2. The lead records the scores, preferences and rationale verbatim as an owner-decision row, and only then opens `sealed-key.json` to unblind.
3. The lead joins each human score to its evidence condition and to that rendition's Stage 3 findings (including the SHA-256-pinned offline per-rendition table in `stage-a-metrics.json`), checking whether the owner's **unprompted Step 1** trust and suspicious-passage marks caught the T1 double-craft rendition and the four-portion boil conflation. If needed, it adjudicates the `31` single-judge findings from the opposite-family judge.
4. The lead settles the `#143` Go/No-Go for the progressive-detail Watch / Chronicle / Inspect UI in a new dated record that names this one, because this record's body does not change after it merges. The `#1438` briefs fixed the rubric but no numeric pass floors, so Stage B states its decision rule before the key is opened. A Go still needs separate owner approval to productize.

Until then, **`#1438` remains open** and **the `#143` Chronicle UI remains parked**.

## Limitations & scope ceilings

- **No visual entailment.** With `0` PNG reads, every check here establishes agreement with text records (execution ledger, Curator observations, player statements), never with what the screen showed. A Curator observation that misread a frame would pass unchallenged.
- **Two offline sealed lineages only.** Both starts come from one runtime build (`984932c4`) and one game. Each lineage has one rendition per condition, generated once at medium effort by one model, so the probe cannot separate condition effects from generation variance.
- **Automated judges are evidence, not ground truth.** Part 1 has a ceiling effect; Part 2 rests on a single run per judge, with differing briefs and one partial audit. Only the T1 catch is unanimous, and the shared Rowan catches are confirmed by two judges.
- **Stage A never substitutes for owner adjudication.** The `#1431` owner review showed that human preference can diverge from automated judgments, and that fluent prose can earn full human trust while carrying a quantitative conflation. No Chronicle Go/No-Go follows from this record until the owner's blinded scores exist.
- **Content-inferable blinding.** The codename key is sealed, but the arm-attributed defects in Stage 3 can be matched against packet text. This record is safe to read only after blind scoring.
