---
owner: lead
status: historical
kind: study
date: '2026-12-18'
scope: '$0.00 post-#1424/#1442 milestone AI/research frontier re-check (#1456) on main 73c2b160: live primary-source pricing/model delta since 2026-12-16, passive #1367 OpenAI Flex check, verified emergent-narrative/entailment/systemic-agent literature delta, post-#1442 stack & Bitter-Lesson bespoke-layer reassessment, #191 second-game shortlist, and decision-ready options paired with #1438'
---

# Post-campaign-milestone AI and research frontier re-check (`2026-12-18`)

## At a glance

- **Baseline and cost.** `main` `73c2b160`, checked on `2026-12-18`. Spend `$0.00`: `0` provider API calls, `0` PNG reads, `0` game launches and `0` spend envelopes. Three read-only tracks ran in parallel: a vendor pricing and model check, an open-horizon literature search, and a repository and backlog audit. At synthesis, every external URL cited below was fetched again and returned HTTP 200. Every paper's title, authors, submission date and quoted figures were checked against its arXiv or ACL Anthology page.
- **Frontier delta in two days is small.** One release matters for routing: the Mistral 5 Flash and Nano public previews of `2026-12-17`, both with image input and function calling. Two Google pricing changes take effect on dates already announced before the baseline: Gemini 3.8 Flash doubles on `2027-01-01`, and Gemini 4 cache writes are billed from `2027-01-12`. Every other pricing, caching and computer-use page checked shows **no change as of `2026-12-18`**.
- **The Flex retirement trigger has not fired** ([Curator Flex retirement repricing #1367](https://github.com/CVX-Hull/enactive/issues/1367)). The Flex guide still names no retirement date. It also says Flex will not be added to future models, so any move of the Curator to a newer model retires the Flex path.
- **The literature gives the Chronicle verifier its design and leaves the reflex hold in place.** Five papers submitted on `2026-12-16` or `2026-12-17` and eleven 2026 gap-fill papers point to one design for the [multi-start human-voice Chronicle probe #1438](https://github.com/CVX-Hull/enactive/issues/1438):
  - lock claims before prose;
  - audit the trace without the player's own success claims;
  - return three-valued verdicts;
  - mutation-test the extractors;
  - check temporal order.

  New real-time evidence narrows when [curator programs and reflexes #177](https://github.com/CVX-Hull/enactive/issues/177) could reopen. It does not weaken the current No-Go.
- **Stack after the clean-slate refactor.** The refactor removed a net `22,577` lines ([clean-slate refactor #1442](https://github.com/CVX-Hull/enactive/issues/1442)). [#1447](https://github.com/CVX-Hull/enactive/issues/1447) resolved the hard-coded game-name seam. Four seams remain for [second-game portability #191](https://github.com/CVX-Hull/enactive/issues/191):
  - the single-survivor evaluation core;
  - the spectator survival panels;
  - the input vocabulary and injection;
  - the one-active-commitment cap.

  The parked-condition watermark tuples called for by the Stage 2 record are already on `main` (`#1445`). No live run has exercised them yet.
- **Owner options (no action taken).**
  - (a) Keep [spectator Chronicle UI #143](https://github.com/CVX-Hull/enactive/issues/143) at No-Go until `#1438` reports.
  - (b) Run the post-`#1442` live validation after `#1438` settles, on the documented route. Price route challengers separately.
  - (c) Run a `$0.00` local custody check on OpenTTD, Stellaris and RimWorld before selecting a second game for `#191`.

[Frontier re-check #1456](https://github.com/CVX-Hull/enactive/issues/1456) · [Active outcome #445](https://github.com/CVX-Hull/enactive/issues/445) · [Responsiveness #164](https://github.com/CVX-Hull/enactive/issues/164) · [16 December roadmap and frontier study](2026-12-16-strategic-roadmap-ai-velocity-and-emergent-narrative-research.md) · [Stage 2 campaign measurement](2026-12-17-multi-start-authentic-campaign-stage2-1424.md) · [Owner decisions](../decisions/owner-decisions.md#grooming-post-1442-stage-1438-and-frontier-recheck-1456-2026-12-18)

The [17 December no-historical-comparability ruling](../decisions/owner-decisions.md#post-1424-architecture-and-no-historical-comparability-constraint-2026-12-17) shapes every recommendation here: each is judged on technical cleanliness, actual requirements and current model capability. The [16 December anti-narrative-contamination rule](../decisions/owner-decisions.md#emergent-narrative-vision-customization-and-1424-two-start-2026-12-16) also applies throughout: any Chronicle stays read-only downstream of play (`P-TRUTH`, ADR 008, ADR 009).

---

## 2. Primary-source frontier delta since `2026-12-16` (checked `2026-12-18`)

### 2.1 Commercial models, API pricing, prompt caching and computer use

The pricing track fetched these pages between 15:40 and 15:44 UTC. Synthesis re-fetched every URL below and confirmed each quoted figure on the page text. The comparison baseline is the [16 December pricing snapshot](2026-12-16-strategic-roadmap-ai-velocity-and-emergent-narrative-research.md#22-live-vendor-api-pricing-snapshot-unmeasured-vendor-stated-figures-retrieved-2026-12-16). Prices are per million tokens, given as input / output / cached read.

| Primary pages fetched | Date shown | Status | Verified content |
| --- | --- | --- | --- |
| Mistral [launch post](https://mistral.ai/news/mistral-5/), [release note](https://docs.mistral.ai/fr/resources/release-notes/2026-12-17-mistral-5-nano-and-flash-public-preview), [Flash model page](https://docs.mistral.ai/models/mistral-5-flash); OpenRouter [Flash](https://openrouter.ai/mistralai/mistral-5-flash), [Nano](https://openrouter.ai/mistralai/mistral-5-nano) | `2026-12-17` | **Confirmed change after `2026-12-16`** | Both are public previews with image input, function calling and 1M context. On OpenRouter's Mistral endpoint, Flash lists `$0.21/$0.60/$0.025` at regular rates and `$0.105/$0.30/$0.0125` during a promotion. Nano lists `$0.105/$0.30/$0.0125` regular and `$0.0525/$0.15/$0.00625` during the promotion. The pricing track read the promotion's `2026-12-31` end date from an indexed OpenRouter banner; synthesis did not verify that date. |
| Google AI Studio [Gemini 3.8 Flash](https://aistudio.google.com/docs/models/gemini-3.8-flash), [caching](https://aistudio.google.com/docs/caching), [pricing](https://aistudio.google.com/docs/pricing) (via [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)), [computer use](https://aistudio.google.com/docs/computer-use) | Effective `2027-01-01` and `2027-01-12`. Announced before the baseline. | **Scheduled price change.** No other change verified as of `2026-12-18`. | Gemini 3.8 Flash costs `$0.75/$3.75/$0.075` through `2026-12-31` and `$1.50/$7.50/$0.15` from `2027-01-01`. From `2027-01-12`, Gemini 4 cache writes cost 1.25× the tier's input rate, with a 0.05× read rate. For Hydrogen this makes writes `$1.875` Standard and `$0.9375` Flex. Gemini 4 Standard rates are unchanged: Carbon `$4/$20/$0.20`, Neon `$3/$15/$0.15`, Hydrogen `$1.50/$7.50/$0.075`. How OpenRouter will bill January cache writes is unverified. |
| OpenAI [pricing](https://developers.openai.com/api/docs/pricing), [Flex guide](https://developers.openai.com/api/docs/guides/flex-processing), [deprecations](https://developers.openai.com/api/docs/deprecations), [Terra card](https://developers.openai.com/api/docs/models/gpt-6.1-terra), [prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching), [background mode](https://developers.openai.com/api/docs/guides/background) | No date shown | **No change verified as of `2026-12-18`** | Short-tier Standard rates are unchanged: Astra `$8/$40/$0.40`, Sol `$2/$10/$0.10`, Terra `$1/$5/$0.05`, Luna `$0.10/$0.50/$0.01`. Terra Flex lists `$0.50/$2.50/$0.025` short tier and `$1.00/$3.75/$0.05` above 272K. Background mode discounts are 30% for a 2-hour window and 40% for an 8-hour window. |
| Anthropic [pricing](https://platform.claude.com/docs/en/about-claude/pricing), [computer use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool), [release notes](https://platform.claude.com/docs/en/release-notes/overview) | Release note dated `2026-12-17` | **No change to pricing or computer use** | The only `2026-12-17` entry is an Enterprise Frontier Safeguards beta, which does not affect routing. Fable 5.2, Opus 5.5, Sonnet 5.5 and Haiku 5.5 rates and `computer_toolset_20260801` support are unchanged. |
| OpenRouter [Terra](https://openrouter.ai/openai/gpt-6.1-terra), [Sol](https://openrouter.ai/openai/gpt-6.2-sol), [Luna](https://openrouter.ai/openai/gpt-6-luna), [Hydrogen](https://openrouter.ai/google/gemini-4-hydrogen), [Opus 5.5](https://openrouter.ai/anthropic/claude-opus-5.5) | No change after the baseline | **No change verified as of `2026-12-18`** | Terra and Luna still list Flex endpoints. Sol has no Flex row. Hydrogen lists AI Studio Flex at half the Standard rate. |

The pricing track logged four URL variants that failed to fetch: OpenRouter's short changelog URL, AI Studio's service-tiers page, the English Mistral release note, and an earlier slug for one model card. Each fact is taken from a working primary page above. No other provider pages were checked, so this is not a complete market scan.

**Passive check of Curator Flex retirement repricing (#1367): not triggered.** The Flex guide reads: "We'll share the retirement date and migration guidance here once the date is confirmed." The guide also says Flex is unavailable on the Sol and Astra models and "we won't be adding it to future models". The Terra model card and pricing page still list Flex at half the Standard rate. On the Stage 2 side, Flex deferred work `58` times, escalated to Standard `47` times, and all six sessions drained fully ([Stage 2 curation telemetry](2026-12-17-multi-start-authentic-campaign-stage2-1424.md)). That counts as neither material degradation nor a retirement notice. Two things are unmeasured: account-level Flex capacity and billing. One consequence follows from the guide: a Curator model upgrade off Terra or Luna is itself a #1367 trigger.

### 2.2 Literature: emergent narrative, provenance and entailment, systemic and real-time game agents

**Selection and read scope.** The literature track could search the web but not fetch pages. Synthesis therefore fetched each paper's arXiv or ACL Anthology page directly on `2026-12-18`. It confirmed HTTP 200, exact title, authors and submission date, and checked every number quoted below against the abstract — with one targeted full-text exception: [ScreenPlay v2](https://arxiv.org/html/2612.22981v2#A7.SS1) (`Appendix G.1` and sections 4/6) was inspected directly for its `15` OpenTTD GUI tasks (the abstract gives `90` tasks across `6` games without naming OpenTTD). Read scope is **abstract only** for every other entry; no other full texts were read. None of these papers appears among the 36 in the 16 December study. Inferences for Enactive are marked *Inference*.

**Newly surfaced since the 16 December baseline.** Two papers were submitted on `2026-12-16` (the baseline date, which carried no UTC cutoff time), one revised v2 on `2026-12-16`, and three were deposited on `2026-12-17` (including `Ask Twice`, previously published at IJCNLP-AACL in November 2026).

| Paper (primary URL) | Submitted | Verified abstract finding | Consequence |
| --- | --- | --- | --- |
| [FaithProfile-Bench](https://arxiv.org/abs/2612.28814) (Chen, Wang, Li, Ma, Yin, Li; KDD 2027 Datasets and Benchmarks) | `2026-12-17` | `1,021` profiles from `10` LLMs, with claim-level evidence annotations and a taxonomy of static and temporal errors. Representative faithfulness evaluators transfer poorly, especially on temporal errors. Proposes Counterfactual Temporal Faithfulness, which compares outputs from a history and its time-reversed counterpart. | *Inference:* `#1438` needs an explicit order check on causal and sequence claims ("after X failed, Y"), beyond time-boundary filtering. |
| [Gettier strikes again](https://arxiv.org/abs/2612.28950) (Skow, Martin, Yates, Chellappa, Walden, Kriz) | `2026-12-17` | Over `1,000` event claims verified across multiple videos. In `8` vision-language models, false support for claims runs `74%–92%` even when the same models judge the matched observations correctly. Granting that the videos show the same event can flip a correct `NOT ESTABLISHED` to `SUPPORTED`. | *Inference:* before `#143` links claims to keyframes, it needs exact capture-ID binding. A resolvable reference is not entailment. |
| [Ask Twice](https://arxiv.org/abs/2612.29410) (Mantro, Barrett; prior conference paper [IJCNLP-AACL 2026](https://aclanthology.org/2026.aacl-long.24/), pp. 528–536) | Published November 2026; arXiv deposit `2026-12-17` | Bidirectional cross-encoder scoring for whether a claim is supported by its cited evidence. Lightweight, and reported competitive with LLM-based methods. | *Inference:* a candidate `$0` local text-only pre-filter for `#1438`. It does not replace the independent semantic check. |
| [ScreenPlay (Beyond Getting It Done)](https://arxiv.org/abs/2612.22981) (Si, Ma, Li, Han, Pan, Wen; [HTML Appendix G.1](https://arxiv.org/html/2612.22981v2#A7.SS1)) | v1 `2026-10-02`; revised v2 `2026-12-16` | Abstract reports `90` tasks across `6` games; targeted inspection of v2 HTML (`Appendix G.1`, sections 4/6) confirms `15` OpenTTD tasks under both a pure-GUI screenshot/keyboard-mouse condition and a separate text condition, scored via native game state. | Narrows the OpenTTD benchmark gap specifically to Enactive's multi-session persistent campaign and local custody/injection requirements rather than claiming zero GUI OpenTTD benchmarks exist. |
| [JevAgent](https://arxiv.org/abs/2612.26255) (Zhang et al., 13 authors) | `2026-12-16` | Replaces a vision-language model's vocabulary head with a linear decision head, so one forward pass selects an action, analogous to fast "System 1" decisions. Trained with fine-tuning plus task-level reinforcement learning. First in `4` of `6` BALROG games; beats leading mobile GUI agents on AndroidControl and AndroidWorld. | *Inference:* a trained fast-action option for a future real-time game. It needs task-specific training, so it does not change the frozen-weights baseline or `#177`'s No-Go. |
| [Claimed Fixed, Merged, but Verified?](https://arxiv.org/abs/2612.25697) (Selvanayagam, Lam; AAAI-27 agentic software engineering workshop) | `2026-12-16` | Across `74` agent-authored security-fix pull requests, merged code supported `15` of `55` fix claims as repairs. None of `22` fix replies cited a test or check. | Independent evidence that agent closure claims are not ground truth. Supports treating `player-working-state/5` closures as reported speech. |

**2026 gap-fill (new against the 16 December study).**

| Paper (primary URL) | Submitted | Verified abstract finding | Consequence |
| --- | --- | --- | --- |
| [Provenance Before Prose](https://arxiv.org/abs/2608.25336) (Fan, Li, Guo, Han, Zhang) | `2026-08-26`, v2 `2026-09-19` | A deterministic hybrid template still reproduces only `61.1%` of report-visible numbers across seeds. Claim-locked reporting fixes the source, numbers, direction and allowed strength of each claim before the LLM writes connective prose. It improves reproducibility by `37.4` and `20.5` points. | *Inference:* `#1438` should emit a deterministic claim ledger, holding counts and in-game durations, before any prose. This addresses `#1431`'s 6-versus-11 water conflation. |
| [Attributable by Construction (CAMS)](https://arxiv.org/abs/2606.23989) (Guan) | `2026-06-22`, v5 `2026-09-11` | Provenance resolves deterministically to token spans, and inter-source conflicts are flagged. The paper states: "provenance is an invariant holding for every emitted sentence independently of model accuracy, whereas faithfulness is an objective". | Matches the human-voice rule: claim IDs stay as hidden, inspectable metadata, and resolving them does not establish faithfulness. |
| [The Story Shapes the Agent](https://arxiv.org/abs/2607.18566) (Wang, Lester, Srivastava; COLM 2026) | `2026-07-20` | Across `1,890` sessions, narrative framing explains `5–31×` more behavioral variance than persona and is negatively associated with task success in `2` of `3` domains. | Direct support for keeping narrative objectives out of play (`P-TRUTH`, ADR 008, ADR 009), and for writing `#191` binding text around concrete actions. |
| [Who Verifies the Agent's Success Claim?](https://arxiv.org/abs/2610.29609) (Zhu, Yu, Li, Chen; ICSE 2027) | `2026-10-21` | Withholding the agent's self-report raises trace-only recall of dangerous misreports by `43.4` points with one model and `13.3` points with another. A structured auditor separates claim interpretation from claim-blind trace analysis. | *Inference:* `#1438` verifies world outcomes blind to the player's own closure claims, then detects declared-versus-observed conflicts. This targets the false double-spear-craft trap. |
| [Evidence-First Agentic Verification (Sauron)](https://arxiv.org/abs/2610.17724) (Sanayei et al.) | `2026-10-13` | Validates every claim against its source before using it. Bounded queries; each verdict carries a receipt. Across `2,586` human-labeled criteria it has the best F1 on all `8` backbones tested. It catches `97%` of injected failures and flags `2%` of clean controls. | Supports bounded-query verification over single-shot whole-trace judging. |
| [LOOMSUM](https://arxiv.org/abs/2609.00241) (Zhou, You, Yuan, Tian) | `2026-08-31`, v2 `2026-10-09` | Names *analytically unfaithful* output: supported numbers paired with the wrong statements. Its Table-Grounded Faithfulness metric scores Numeric Grounding, Analysis Support and Relation Consistency separately. | A ready taxonomy for `#1438`'s entailment checks, such as the trap where `17` stored portions are claimed against `23` boiled. |
| [ClaimReceipt](https://arxiv.org/abs/2609.01992) (Zhu, Chang; NeurIPS 2026 workshop submission) | `2026-09-02` | Separates sufficiency from coverage and returns `PASS`, `INVALID` or `INCONCLUSIVE` per claim. Returns the expected result on `11/11` semantic faults with `0/8` false positives. | *Inference:* `#1438` verdicts should be three-valued, so a claim with zero visual evidence reports `INCONCLUSIVE` rather than passing. |
| [Red-Teaming the Grader](https://arxiv.org/abs/2612.25276) (Jang; NeurIPS 2026 workshop, non-archival) | `2026-12-15` | Mutating stored reference trajectories exposed `527` candidate blind spots in the grader. Swapping only the scorer file turned `482` failures into passes and `412` passes into failures. | Mutation tests for Chronicle extractors would have caught `#1431`'s mixing of applied and held-back context cuts (`132` versus `65`). |
| [RSIGames-Play](https://arxiv.org/abs/2612.17004) (Wang, Jiang, Chen et al.) | `2026-12-10` | Separates choosing a bad action from believing an action happened when it did not. Learns across episodes only from receipt-backed evidence and keeps ambiguous outcomes `unknown`. | Matches the computer-control contract: delivered input does not certify an effect in the game. Narration must keep that distinction. |
| [The World Won't Wait](https://arxiv.org/abs/2610.20665) (Pan, Li, Shen, Ding, Tang, Zhang) | `2026-10-14` | On `180` tasks across `6` game types, a slower model beats a faster one when the game is paused and falls behind when it keeps running. A slow teacher writes instructions offline for a fast student, raising its score from `13.51` to `24.19`. | Pausing is a real advantage. The two-timescale result supports the existing split between Curator and player rather than `#177` reflexes. |
| [AutoPILOT](https://arxiv.org/abs/2611.28202) (Zhao et al.) | `2026-11-20`, v2 `2026-11-25` | The complete AutoPILOT harness (supporting primitive actions, macros and closed-loop controllers; `67.5%` without macros) reaches `68.6%` real-time success against `38.3%` for single-step play. On GameWorld it keeps `80.0%` in real time while the single-step method drops from `84.1%` to `42.9%`; separately, at matched VISTA success, it reports a fifth of the API cost. | The paused single-step result (`84.1%`) still beats real time. Preserve `#177`'s approved reopening trigger: measured real-time reaction-window failures that direct play and visible pause or speed controls cannot cover, followed by separate owner Go (comparing closed-loop control against reflexes). |

**Verified but not tabled.** These primary pages also returned HTTP 200 with titles matching the literature track:
- [ARC-AGI-3D](https://arxiv.org/abs/2612.28817), submitted `2026-12-17`; 3D robotics, tangential.
- [Forensic Answerability (Exhibit)](https://arxiv.org/abs/2612.02531), which overlaps ClaimReceipt.
- [FaithLens](https://aclanthology.org/2026.findings-acl.689/), Findings of ACL 2026. An 8B detector reported to beat larger models across `12` tasks; a candidate local screener.
- [RAG-PolicyJudge](https://arxiv.org/abs/2611.04073), which finds little benefit from GUI world models when tutorials are present.
- [MacArena](https://arxiv.org/abs/2606.06560), where model rankings invert between ported and macOS-native tasks, and [MacAgentBench](https://arxiv.org/abs/2606.22557).
- Seven further titles, checked by title only: [ChromaScribe](https://arxiv.org/abs/2612.07051), [Epistemic Pacing](https://arxiv.org/abs/2609.23043), [Gamer](https://arxiv.org/abs/2611.18397), [Eidolon](https://arxiv.org/abs/2612.21689), [Just-in-Time Worlds](https://arxiv.org/abs/2612.22951), [Factorio Learning Environment](https://arxiv.org/abs/2503.09617) and [Factoriax](https://arxiv.org/abs/2610.05569).

**Dropped for failing verification:** none. Every arXiv or ACL identifier from the literature track that synthesis re-fetched resolved, and its title matched. That includes [No Reader Left Behind](https://aclanthology.org/2026.acl-long.2/), which is not tabled. The literature track had already excluded `14` named papers and one study whose identifiers it could not tie to a primary URL, including CREDENCE, AtomEval, Orak and VideoGameBench. They stay excluded and were not re-searched.

**Search gaps.** The search found no `2026-12-18` submission: arXiv's Friday cutoff had not passed. It found no relevant narrative or provenance paper from `2026-12-16` or `2026-12-17`, and no 2026 story-sifting paper. Among the `#191` shortlist titles, ScreenPlay v2 (`arXiv:2612.22981`) provides `15` short-horizon pure-GUI OpenTTD tasks (screenshot + keyboard/mouse, scored via native state), while no pure-GUI agent benchmark was surfaced for RimWorld, Stellaris, Oxygen Not Included or Songs of Syx, and Factorio benchmarks rely on programmatic interfaces. *Inference:* multi-session persistent campaign play under local custody remains under-benchmarked ground across all five candidates.

---

## 3. Repository stack, Bitter-Lesson reassessment, portability seams and parked triggers (`main` `73c2b160`)

### 3.1 Inventory after the clean-slate refactor

- **Net size.** `git diff --shortstat db026f95 9b4794a3` reports `388` files changed, `10,138` insertions and `32,715` deletions: net `−22,577` lines. `73c2b160` adds one documentation commit on top of `9b4794a3`.
- **Live schemas (selected).**
  - Campaign and player host: `campaign-run/20`, `player-host/20`, `player-working-state/5`.
  - Spend and evaluation: `spend-authorization/4`, `evaluation-record/2`.
  - Spectator and Curator: `spectator-view/18`, `curator-knowledge/7`, `curator-fact/8`, `delivered-knowledge/7`.
  - Computer control: `computer-request/4`, `computer-operation/3`.

  Old versions appear only in offline benchmark tooling and in `harness/historical/`, the read-only reader for retired formats.
- **Non-test source lines by layer.** Counted over tracked `.py`, `.mjs`, `.js`, `.mm` and `.cpp` files, excluding tests.

  | Layer | Lines | Layer | Lines |
  | --- | ---: | --- | ---: |
  | `tools/*.py` (top level) | 18,590 | `tools/player_host/` | 5,501 |
  | `harness/curator/` | 8,476 | `harness/historical/` (read-only) | 3,531 |
  | `harness/viewer/` | 5,850 | `harness/computer/` | 2,527 |
  | `harness/evaluation/` | 5,524 | `tools/curator_host/` | 2,465 |
  | `web/app/` (`.js`) | 4,226 | `harness/trace/` · `harness/player/` | 2,260 · 1,438 |

  The largest single bespoke files are `tools/player_host/host.mjs` (3,268 lines), `tools/spend_broker.py` (1,476) and `harness/curator/hygiene.py` (996).
- **Stale docstring, noted and not edited.** `harness/viewer/__init__.py:1` still says it serves `spectator-view/9`. The live constant is `/18`.
- **Watermark tuples are already on `main`.** The [Stage 2 follow-on](2026-12-17-multi-start-authentic-campaign-stage2-1424.md) asked to register a zero-model watermark-presentation leaf for parked `abandon_when` rows. `#1445` landed it before this check, at `tools/player_host/host.mjs:47-56` (`preCutWatermark`). It appends up to six `[id, ready_when, abandon_when]` tuples inside a fence marked `grants_authority=false`. No live run has exercised it, so the stale-parked-row failure from the Reference start is not yet shown fixed.

### 3.2 Bitter-Lesson triage of the remaining bespoke layers

The test for each layer: would a stronger general model or cheaper context make it unnecessary? Each is judged on current models and the 17 December rule, not on continuity with past runs.

| Layer (paths) | Verdict | Reason and trigger |
| --- | --- | --- |
| Computer-control custody, the one-writer rule and the Pause boundary (`harness/computer/`) | **KEEP** | These guarantees do not depend on model strength. Only the injection mechanism is game-specific (see 3.3). |
| Spend authorization and broker (`tools/spend_broker.py`, `tools/spend_authorization.py`) | **KEEP** | An `R-OVERSPEND` control. Stage 2 reconciled to within `$0.0586`. Size is a review topic, not a reason to retire it. |
| `bm25_1hop` retrieval with keyed supersession (`harness/player/knowledge.py`, `tools/player_host/knowledge.mjs`) | **KEEP** | Python/JS parity is exact (`229/229`). The 16 December literature found plain BM25 ahead of the memory frameworks it compared. |
| Deterministic context cuts and source handles (`tools/player_host/host.mjs`) | **KEEP the mechanics; WATCH the gating** | Cuts are a hard cost and context limit. The covered-cut gating and fallback are the part that longer context or cheaper caching could shrink. Live cuts remain unablated. **Trigger:** a price or context change that makes cuts rare, tested by a paired ablation with and without reduced gating. |
| Working-state strictness: at most one active item, six items, 16 KiB (`tools/player_host/working-state.mjs:9-10,115,365-366`) | **WATCH / ABLATE** | Continuity across cuts and Resume is structural, but the caps are a bet on model capability. **Trigger:** once a live run confirms the `#1445` watermark, ablate to a looser schema or a free-form note. **Risk:** losing enforced `abandon_when` discipline. |
| Curator Hygiene (`harness/curator/hygiene.py`) | **WATCH** | `996` lines, and `0` live runs in Stage 2 (`158` and `223` no-work polls). Clean-store idle polls alone do not prove the maintenance checks (`hygiene.py:819`: stale citations, duplicate facts, overlapping articles) are unneeded; retire under S-MIGRATION only if evidence shows a simpler path handles those failure modes or that the project no longer requires them. |
| Curator briefing as a whole | **WATCH / ABLATE** | CivBench (16 December study) found a weaker briefing helper degraded one strong model. **Trigger:** a player model upgrade. Run a matched comparison of full briefing, keyed deltas and minimal push. |
| Curator Flex deferral and escalation (`tools/curator_host/live_runner.py`; `26` lines mention Flex) | **SIMPLIFY / RETIRE on trigger** | Provider-specific machinery. The Flex guide rules out Flex on future models. **Trigger:** #1367 fires, or the Curator model changes. Then remove the path and its schema fields under S-MIGRATION. |

### 3.3 Portability seams for second-game portability (#191) after #1447

Compared against the five seams recorded at `1c5b135b` in the [16 December study](2026-12-16-strategic-roadmap-ai-velocity-and-emergent-narrative-research.md#31-actual-portability-seams-inspected-on-1c5b135b):

| Seam at `1c5b135b` | Status at `73c2b160` | Current evidence |
| --- | --- | --- |
| Hard-coded `'cdda'` consumers | **Resolved** by `#1447` | `harness/evaluation/registry.py:4-5` defines `DEFAULT_BINDING` and `BINDINGS`. `tools/curator_host/live_runner.py:114-116` reads a registry-checked `binding_id`. `harness/viewer/` and `web/app/` contain no `cdda` string. The only remaining `'cdda'` literal in `tools/` is in the offline `knowledge_retrieval_benchmark.py`. |
| Single-survivor evaluation core | **Narrowed** (CDDA readers moved to `harness/evaluation/cdda/`) | `harness/evaluation/core/binding.py:13` still has the `dead` mode, and `:56-62` has the `vitals` and `death` fields. `harness/evaluation/core/lineage.py:1` describes "one survivor", and `:166-197` holds the 24-hour death check. `harness/evaluation/core/derive.py:43-51` carries `vitals` and `death`. `docs/architecture.md:225` lists this as open coupling. |
| Spectator survival panels | **Narrowed** | `harness/viewer/pause.py:4-6` excludes game state from Pause. Survival still shapes `harness/viewer/views.py:38,67` (the `survival.game_hours` headline) and `:187-189` (`vitals`, `threat`). It also shapes `web/app/crossrun.js:1,6,50` ("what precedes death", survival comparison) and `web/app/charts.js:143` (`survivalOption`). |
| Input vocabulary and injection | **Unchanged** | `harness/computer/protocol.py:36-39`: `14` named keys, with no F-keys, Pause or Command. `:173-201` (`validate_input`) accepts `key`, `text` and `click` with a `left`/`right` button only. There is no drag, hover, scroll, key-hold or modified click. `harness/computer/launch.py:111` injects through `DYLD_INSERT_LIBRARIES`. |
| One-active-commitment cap | **Unchanged** | `tools/player_host/working-state.mjs:115` fails validation when more than one item is active, and `:365-366` caps items at six. |

For a persistent, pausable systemic game, the remaining work is the survival-coupled core and panels, the input vocabulary, injection, and the commitment cap. Which of these binds depends on the title chosen (4(c)).

### 3.4 Parked-trigger status

Figures are from the [Stage 2 record](2026-12-17-multi-start-authentic-campaign-stage2-1424.md) and the issue descriptions. None was re-measured here.

| Issue | Trigger | Current evidence | Status |
| --- | --- | --- | --- |
| [SQLite/FTS5 read model #1321](https://github.com/CVX-Hull/enactive/issues/1321) | About `400` curated articles in one study, or an approved cross-world reuse | `32` and `34` articles | Parked; about ten times below the trigger |
| [Curator Flex retirement #1367](https://github.com/CVX-Hull/enactive/issues/1367) | Retirement notice, material degradation, or a Curator model change | 2.1: no retirement date. `58` deferrals and `47` escalations, all six sessions drained | **Not triggered**. A Curator model upgrade would trigger it. |
| [Curator programs and reflexes #177](https://github.com/CVX-Hull/enactive/issues/177) | Measured failure of real-time reaction windows in a latency-sensitive game | `#1083` No-Go stands. New evidence favours pausing (2.2). | Parked. The reopening test is sharpened in 2.2. |
| [Offline multimodal reader probe #1429](https://github.com/CVX-Hull/enactive/issues/1429) | Reader gaps that affect `#1424` or `#1438` results | Stage 2 recorded no reader-regime failure that compromised a verdict | Conditional, not triggered |
| [Spatial/social reference frames #1329](https://github.com/CVX-Hull/enactive/issues/1329) | A confirmed recurrence of spatial or social ambiguity | `0` in `316` and `0` in `361` facts | Parked |
| `#445` deterministic cut leaf | Mid-window rewrites above `20‰`, or warm premium above `15%` of tracked spend | `8.70‰` / `8.33%` (Reference) and `7.08‰` / `6.21%` (Diverse) | Deferred |
| [Real-host input boundaries #290](https://github.com/CVX-Hull/enactive/issues/290) | A consented, attended `$0.00` native-lane window outside campaigns | Pointer geometry, Unicode/IME, text-filter deletion and human takeover are not exercised | Waiting for scheduling. It would also exercise any input-vocabulary extension for `#191`. |

---

## 4. Decision-ready options for the owner (paired with #1438; no action taken)

### (a) Spectator Chronicle UI (#143): Go/No-Go framing

**Recommendation: keep `#143` Chronicle UI at No-Go until `#1438` reports.** Decide from two results, both required:
- the owner's blinded adjudication across both Stage 2 starts;
- the automated claim-entailment check catching all six Stage 2 truthfulness traps.

| `#1438` outcome (disjoint precedence: No-Go -> Go -> Iterate) | Option | What would follow |
| --- | --- | --- |
| Any false self-report (e.g., Morgan's double-spear-craft trap) gets past verification unflagged, OR both the human and entailment gates fail | **No-Go** *(takes strict precedence)* | Keep `#143` Chronicle UI parked; tighten claim-blind verification or re-check at the next milestone. |
| Full blinded human adjudication passes (comprehension, failure honesty, clarity, trust, and clear preference across both starts), AND entailment catches all six traps with no unflagged material fabrication | **Go, conditionally**. Productizing still needs separate owner approval. | Retrospective Chronicle first, inside the existing viewer and web app as `Watch` / `Chronicle` / `Inspect` layers. Sealed replay comes before any delayed or rolling live recap. Claim anchors open an inspect drawer. Verdicts show as `SUPPORTED`, `UNSUPPORTED` or `INCONCLUSIVE`. |
| Exactly one gate passes (with zero unflagged false self-reports) | **Iterate**, with a second `$0.00` probe | Tighten whichever layer failed: the claim ledger, the claim-blind audit, or the plain-language pass. Do not start UI work. |

The verifier design for `#1438` follows from section 2.2. The 17 December ruling frees it from keeping `#1431`'s formats:
1. **Lock claims before prose.** A deterministic ledger fixes quantities, entities and in-game durations before any LLM writes connective prose (Provenance Before Prose, LOOMSUM).
2. **Audit the trace blind.** Verify world outcomes without the player's closures or `player-final.txt`, then flag where declared and observed disagree (Who Verifies the Agent's Success Claim?, Claimed Fixed).
3. **Return three-valued verdicts** and require exact capture binding before any keyframe link (ClaimReceipt, Gettier).
4. **Mutation-test the extractors** with seeded defects: applied versus held-back cuts, `17` versus `23` portions, leaks of future versions (Red-Teaming the Grader).
5. **Check temporal order** on causal claims (FaithProfile-Bench).

A local text-only screener (Ask Twice, FaithLens) may pre-filter claims. It does not replace an independent reviewer from another model family. None of this output ever flows back into play or into the Curator.

### (b) Live validation after #1442: timing, routes and cost

**Timing.** The [18 December decision](../decisions/owner-decisions.md#grooming-post-1442-stage-1438-and-frontier-recheck-1456-2026-12-18) waits until `#1438` and `#1456` settle. After that, one paid live freeze has five concrete surfaces to verify on current `main`:
- the `campaign-run/20` and `player-host/20` cutover (including opening-vs-cut chronology);
- `spend-authorization/4` (`capacity_deferred`, per-tier breakers, `#1415` defaults);
- the `#1445` parked-condition watermark (`tools/player_host/host.mjs:47-56`), the open Stage 2 predicate;
- automated Q4 campaign evidence packaging (`tools/campaign_evidence.py`, added in `#1342` to address Stage 2's frozen `(f)` receipt-packaging omission);
- live `spectator-view/18` parity (`C-SPECTATOR`) alongside fresh `#164` cadence measurements under `evaluation-record/2` (`no_effect`, `loop`, `host.stall_notices`, `mode.out_of_play_run`).

**Recommendation: run that validation on the documented route** (Terra Standard player, Terra Flex Curator with Standard escalation). Changing route in the same run would confound verifying the code cutover. This is about attribution within a new experiment, not historical comparability. Treat route challengers as a separately priced, pre-registered comparison. Check the route candidates against the [player host requirements](../operations/player-host.md) on image count, tool handling and cache behaviour first.

**Fixed-workload price estimates** (pricing track). Published rate ratios are applied to Stage 2's observed spend of `$27.67` player plus `$9.02` Curator, `$36.69` over six sessions, and ranges use the lowest and highest per-component ratio. These hold token volume fixed. Image tokenization, cache hits, reasoning output and deferrals can push costs outside the ranges. No spend envelope is opened.

| Route pair (player + Curator) | Readiness & billing assumptions | Six-session estimate | Fit |
| --- | --- | ---: | --- |
| Terra Standard + Terra Flex with escalation (**documented**) | **Deployable now** (`data/curator/arms.json` registers Terra and Opus; OpenRouter pinned OpenAI Flex/Standard) | **`$36.69` observed** (about `$37`–`46` if the Curator runs Standard only) | Baseline for the validation run |
| Sol Standard + Terra Flex | **Prospective player route** (existing pinned OpenAI path; Terra Curator already registered) | **about `$64`** | The cleanest stronger-player candidate on the pinned provider path. Sol rates are double Terra's. |
| Gemini 4 Hydrogen Standard + Terra Flex | **Prospective player route** (OpenRouter Google AI Studio Standard endpoint; assumes OpenRouter passes through Google's `2027-01-12` `1.25×` cache-write billing — unverified) | **about `$42`–`51` before `2027-01-12`, about `$51` after** | First player candidate from another provider. Verify image count, WebP, tool use, and gateway write billing first. |
| Terra Standard + Hydrogen AI Studio Flex | **Prospective Curator route** (OpenRouter Google AI Studio Flex tier; requires new `data/curator/arms.json` entry & pricing config; `tools/curator_host/live_runner.py:120` rejects unregistered arms; assumes unverified gateway write pass-through) | about `$33`–`41` | Discounted live Curator candidate. Depends on arm wiring and draining within the `420 s` window. |
| Mistral 5 Flash Standard + Terra Flex | **Prospective player route** (public preview on OpenRouter Mistral Standard endpoint; `2026-12-31` promo end unverified) | about `$11`–`16` at promotional rates, about `$12`–`23` at regular rates | Budget player candidate. Public preview: screenshot reading and reliable multi-turn tool use are untested. |
| Terra Standard + Luna or Mistral 5 Nano Curator | **Prospective Curator routes** (OpenRouter OpenAI Standard for Luna; OpenRouter Mistral Standard regular rates for Nano; both require new `data/curator/arms.json` entries & pricing config; Luna also offers Flex, which shares OpenAI's wind-down) | about `$28`–`33` | Budget Curator candidates, judged on grounded extraction and drain time |
| Terra Standard + Opus 5.5 Curator (5-minute cache) | **Deployable Curator arm** (`data/curator/arms.json` registers Opus; assumes 5-minute Anthropic cache write tier) | about `$64`–`100` | Premium editorial Curator, only if `#1438` shows Curator quality is the bottleneck |

The January dates matter only for Gemini routes. Gemini 3.8 Flash doubles on `2027-01-01`, which makes Hydrogen's Standard input and output the same price as 3.8 Flash's new rate. Gemini 4 cache writes are billed from `2027-01-12`. The Mistral promotional rates rest on a promotion end date that synthesis did not verify. The `24-hour` Batch and the 2- and 8-hour background windows suit retrospective Chronicle runs and audits. They do not suit the live Curator, because they exceed the `420 s` drain.

### (c) Second game (#191): timing and shortlist

**Timing.** Selection waits for the [owner's choice of game](../decisions/owner-decisions.md#second-game-waits-for-owner-choice). The recommended order:
1. Finish `#1438` and the live validation from (b).
2. Run a `$0.00` local custody and adapter-interposition check on the top two or three titles: `codesign -dv --entitlements` (Hardened Runtime, `allow-dyld-environment-variables`), whether `DYLD_INSERT_LIBRARIES` survives launch, windowed launch with an isolated user directory, **and** whether the target links SDL2 or requires a Cocoa/alternative render & input bridge (`harness/computer/native/bridge.mm:507` interposes `SDL_RenderPresent` and `SDL_PollEvent` — launching with `DYLD_INSERT_LIBRARIES` alone does not prove frame capture or input delivery).
3. Select the title. The custody outcome determines engineering cost more than the price of the game does.

Purchases and installs need owner approval.

The shortlist is scored against the seams in 3.3. Vendor facts were verified at synthesis unless marked *unverified*.

| Title | macOS and custody fit | Input fit with `protocol.py` | Pause and orders while paused | What it would falsify |
| --- | --- | --- | --- | --- |
| **OpenTTD** ([downloads](https://www.openttd.org/downloads/openttd-releases/latest), [command line](https://wiki.openttd.org/en/Manual/Command%20line), [hotkeys](https://wiki.openttd.org/en/Manual/Hotkeys), [platforms](https://github.com/OpenTTD/OpenTTD#13-supported-platforms)) | **Strong build/signing control; adapter fit conditional.** Free and open source, with an official macOS build for Intel and Apple Silicon and `-c <file>` isolated config; can be built locally and signed like CDDA. **Key adapter caveat:** OpenTTD's stock macOS build uses Cocoa rather than SDL2, while `harness/computer/native/bridge.mm:507` interposes `SDL_RenderPresent`/`SDL_PollEvent`; confirm SDL2 buildability or Cocoa capture/input receipts before assigning a final custody rating. | **Moderate.** Pause is `F1`/`Pause`, neither in `NAMED_KEYS`. Track laying uses drag. Shift- and Ctrl-modified clicks are missing. | Pauses. A setting reported to allow all actions while paused is *unverified*. | No avatar, no vitals, many concurrent routes. It tests the survival core and the commitment cap directly. Its narrative is economic and logistical, not about characters. |
| **Stellaris** ([Steam](https://store.steampowered.com/app/281990/Stellaris/)) | **Moderate, unverified.** Commercial and closed-source. Steam lists macOS 13 at minimum. Native Apple Silicon and a DRM-free GOG installer are *unverified* claims from the literature track. Injection into a signed binary is *unverified*. | **Strongest of the commercial titles.** Mostly menu clicks, right-click orders and `Space` pause. Hover tooltips and scroll zoom are the gaps. | Real-time with pause (RTWP); orders while paused | Multiple subjects without characters. The 16 December study notes that `7/20` Stellaris after-action reports name no character. |
| **RimWorld** ([official site](https://rimworldgame.com)) | **Moderate, unverified.** The official site says DRM-free download for Windows, Mac and Linux. Native Apple Silicon in v1.6 and injection into a Unity binary are *unverified*. | **Weak without extension.** Zones, mining and selection depend on drag, scroll and hover. | RTWP with built-in auto-pause on events. The literature track's claim that orders are allowed while paused is *unverified*. | The richest emergent narrative across many characters. One colonist's death does not end the campaign, which tests the survival core hardest. |
| **Oxygen Not Included** ([Steam](https://store.steampowered.com/app/457140/Oxygen_Not_Included/)) | **Weak.** Steam lists macOS. No DRM-free build was found, and a Steam wrapper complicates owning the target process. | **Weak.** Drag for digging and piping, overlay hotkeys on F-keys, hover. | Pauses with planning | Hidden-state propagation (heat, gas). Moderate social narrative. |
| **Songs of Syx** ([official site](https://songsofsyx.com), [Steam](https://store.steampowered.com/app/1162750/Songs_of_Syx/)) | **Weak.** Free version on itch.io and Steam. Steam lists an *Intel-based Mac*, so Apple Silicon would run under translation. Java and OpenGL. | **Weak.** Painting rooms and blueprints needs drag, scroll and hover. | Pauses (*unverified* detail) | Civic systems at macro scale with no protagonist |

**Screened out:**
- **Dwarf Fortress.** [Bay 12](https://www.bay12games.com/dwarves/) offers the current Classic download (`53.18`, `2026-12-17`) for Windows and Linux only.
- **Factorio.** It has an [official macOS download](https://www.factorio.com/download), [`--config` and server parameters](https://wiki.factorio.com/Command_line_parameters), and the richest LLM benchmark ecosystem. The literature track reports that vanilla pause blocks building and that play needs key-holds for the avatar; neither was verified here. It fits a future `#177` control testbed better than `#191`.

**Synthesis (inference, not a selection):**
- **Strongest local build/signing control and cleanest non-character falsifier (conditional on SDL2 vs. Cocoa adapter receipt):** OpenTTD. It also needs F-key, drag and modified-click support.
- **Systemic storytelling without characters, with the smallest input change:** Stellaris, pending the signed-binary custody check.
- **The strongest test across many subjects:** RimWorld, if the owner accepts adding drag, scroll and hover to `protocol.py` once. Those additions would flow through the [computer-control contract](../contracts/computer-control.md) and be exercised by `#290`.

---

## 5. Verification limits and open uncertainties

- **Literature read scope is abstract only (with one disclosed targeted HTML check).** Except for [ScreenPlay v2](https://arxiv.org/html/2612.22981v2#A7.SS1) (`Appendix G.1` and sections 4/6 checked directly for its `15` OpenTTD GUI tasks), no full text, tables or appendices were read, and figures beyond the abstracts are not claimed. The literature track had search access only. Synthesis re-verified each cited identifier but did not run new open-horizon searches.
- **Vendor facts are stated terms, not measured billing.** Account-level Flex capacity, gateway billing for Gemini 4 cache writes from January, and the Mistral promotion end date are unverified. The Mistral previews are not production-stable.
- **The cost estimates hold the workload fixed.** They are not measurements. Image tokenization, cache-hit rates and how far reasoning output differs between models could move them by more than the ranges shown.
- **The repository figures are from static inspection.** No tests, replays or live runs were executed. Stage 2 figures are quoted from its record, not re-derived from sealed bundles. The audit did not inspect the internals of the single-fold evaluator.
- **Second-game facts are partial.** Native Apple Silicon for Stellaris and RimWorld, the GOG installers, OpenTTD's pause setting, Factorio's pause behaviour and every code-signing claim are unverified. None of the titles is installed locally.
- **The `#1445` watermark is unexercised.** Whether it fixes the stale-parked-row failure is open until the validation run in (b).
- **Out of scope for this study:**
  - runtime, prompt or schema code;
  - the stale docstring in `harness/viewer/__init__.py`;
  - a `docs/research.md` table row on the withholding contract, which the repository audit flagged for a decision because the `#996` design page still describes it.
