---
owner: lead
status: active
review_trigger: "The post-#1304 continuity/scaling leaves (#1312) settle their design, per-study sealed knowledge policy changes, or H2-2026 memory/CUA/Decision-API evidence is superseded by newer primary findings."
---

# Corpus scaling, belief revision, and long-horizon agent mechanisms (H2 2026)

**Research cutoff:** `2026-12-12`. Per owner direction on recency ([owner decision log](decisions/owner-decisions.md#llm-surfaces-first-class-and-recency-2026-12-06)), this page anchors external evidence in **H2 2026 (July–December 2026)** primary literature and late-2026 production systems, labeling two earlier 2026 foundations (February and late June) explicitly as background feeding H2-2026 practice.

Every external source below names its exact read scope (`abstract/metadata and grounded search extraction` or `primary product documentation`) and transfer limits; none replaces local offline replay or live CDDA measurement.

---

## 1. H2 2026 primary literature synthesis

### A. Large-scale curated memory: Git/filesystem + lexical search + non-lossy pruning

| Primary source / date | Evidence read and transfer limit | Consequence for Enactive |
| --- | --- | --- |
| [Letta Context Repositories](https://www.letta.com/blog/context-repositories/), 12 Feb 2026 (background feeding H2 2026 MemFS practice) | Primary launch post; production architecture shift replacing flat vector-DB CRUD with Git-backed Markdown/YAML files queried via lexical primitives (`grep`, `find`). No controlled CDDA benchmark. | Confirms Git as sole immutable authority (`S-MIGRATION`) with atomic rollback and lexical-first navigation rather than premature vector infrastructure. |
| [Anthropic, The Components of Agent Memory](https://www.anthropic.com/research/components-of-agent-memory) (Lance Martin, Nov 2026) | Grounded summary of primary research article; formalizes `Transcripts -> Notes -> Representations (wikis) -> Curated Injected Context` plus async offline consolidation; notes failure-only logging reduced the benefit of memory in the tested setup. | Reinforces separating raw logs, facts, synthesized articles, and bounded live briefings; motivates disciplined hygiene and selective promotion over raw failure dumping. |
| [AutoMem](https://arxiv.org/abs/2607.01224) (`arXiv:2607.01224`), Jul 2026 | Abstract/metadata and grounded search extraction; evaluated on Crafter, MiniHack, and NetHack by promoting filesystem actions (`read/write/search/append`) and evolving structured coordinate-keyed maps, lifting a 32B open model `2x–4x`. Transfer to screenshot-only CDDA untested. | Strong domain-adjacent evidence for structured spatial/entity maps built organically over episodic traces (`#1319`) while preserving `P-GENERALITY`. |
| [Selective Forgetting](https://arxiv.org/abs/2608.28978) (`arXiv:2608.28978`), Aug 2026 | Abstract/metadata and grounded search extraction; compares its graph-extraction pipeline with a flat vector baseline (did not test FTS5) and shows naive entity-relation extraction loses surface-form precision relative to retaining raw text alongside composite graph pruning. | Keep canonical text/facts intact and avoid lossy KG-only extraction or naive rolling summaries of summaries; add derived indexes (`#1321`) without replacing canonical text. |

### B. Truth maintenance, belief lifecycle, and failure attribution

| Primary source / date | Evidence read and transfer limit | Consequence for Enactive |
| --- | --- | --- |
| [LatticeMind](https://arxiv.org/abs/2608.08236) (`arXiv:2608.08236`) and [TEPA](https://arxiv.org/abs/2608.07429) (`arXiv:2608.07429`), Aug 2026 | Abstracts/metadata and grounded search extraction; replace blind overwrites with write-time checks and explicit belief states (`proposed -> contested -> superseded / revoked`) with audit trails. Non-CDDA benchmarks. | Directly supports grouping stale dependent claims under their failed premise alongside superseding evidence (`#1317`) instead of repeating stale derivatives independently (`420:4` in Attempt 4). |
| [Environment-Probing Curation](https://arxiv.org/abs/2609.11060) (`arXiv:2609.11060`), Sep 2026 | Abstract/metadata and grounded search extraction; equips asynchronous curators with read-only verification cues before committing ambiguous claims. Enactive's curator cannot drive the live game (`ADR 006`). | Motivates bounded bidirectional evidence questions via structured `player_hint` (`#1317`): the curator flags missing observations without ever assigning gameplay tasks. |
| [REALM](https://arxiv.org/abs/2609.16053) (`arXiv:2609.16053`), Sep 2026 | Abstract/metadata and grounded search extraction; uses retrieval feedback to reorganize cognitive graphs so co-needed records surface together. | Supports tracking actual briefing/search exposure (`#1313`, `#1316`) so retrieval structure adapts to demonstrated decision utility. |
| [RoMem](https://arxiv.org/abs/2604.11544) (`arXiv:2604.11544`, EMNLP 2026) | Abstract/metadata and grounded search extraction; separates fast-changing volatile state from durable rules via continuous phase decay. Learned weight mechanism does not transfer directly to zero-training text stores. | Reinforces keeping mutable world-state keys distinct from durable rules without auto-expiring world facts by wall age alone. |
| [Memory Reward Inflation](https://arxiv.org/abs/2608.00017) (`arXiv:2608.00017`, submitted 29 Jun 2026; background feeding H2 2026 gating) | Abstract/metadata and grounded search extraction; proves LLM self-scoring on label-free trajectories systematically over-scores confident errors ("Echo Gap"), requiring decorrelated external verification signals. | Prohibits actor self-graded memory promotion; curator evidence remains anchored to raw observed frames and tool outcomes. |
| [CUADebug](https://arxiv.org/abs/2608.02643) (`arXiv:2608.02643`), Aug 2026 | Abstract/metadata and grounded search extraction; performs multimodal causal root-cause analysis over paired before/after screenshots and action traces. Desktop GUI tasks. | Motivates cross-window unresolved delayed-outcome tracking (`#1317`) to capture adverse outcomes with explicit uncertainty rather than losing them between `40–60` op curator windows. |

### C. Prefix-stable visual history, progress monitoring, and skill-harm evidence

| Primary source / date | Evidence read and transfer limit | Consequence for Enactive |
| --- | --- | --- |
| [Qwen-CUA](https://arxiv.org/abs/2608.02352) (`arXiv:2608.02352`), Aug 2026; [GUIFlow](https://arxiv.org/abs/2610.34959) (`arXiv:2610.34959`), Oct 2026; [SKILL.state](https://arxiv.org/abs/2608.26263) (`arXiv:2608.26263`), Aug 2026 | Abstracts/metadata and grounded search extraction; blockwise folding of older screenshots preserves KV/prompt cache prefixes; incremental visual inference skips unchanged patches; mutable state replaces raw append-only reasoning traces. | Aligns directly with `#1320`: coordinate image compaction with curator coverage at fixed boundaries so prompt prefixes stay byte-stable between cuts. |
| [Progress Mirage](https://arxiv.org/abs/2607.25152) (`arXiv:2607.25152`), Jul 2026; [ProSPECT](https://arxiv.org/abs/2612.12854) (`arXiv:2612.12854`), Dec 2026; [LoopRoute](https://arxiv.org/abs/2611.25363) (`arXiv:2611.25363`), Nov 2026 | Abstracts/metadata and grounded search extraction; long-running LLM loops narrate stagnation as progress; decoupled progress-state consistency and loop-triggered escalation catch stalls missed by pixel-equality checks. | Motivates `#1319`'s lightweight pre-cut watermark (per-commitment decision/rewrite counters and recurring action/intent shapes) as a fallible cue while keeping stall judgment in the player. |
| [VeriCUA](https://arxiv.org/abs/2610.26469) (`arXiv:2610.26469`), Oct 2026; [Interactive Reward Agent](https://arxiv.org/abs/2607.25904) (`arXiv:2607.25904`), Jul 2026 | Abstracts/metadata and grounded search extraction; in VeriCUA's evaluated setups, prompted passive post-hoc judges plateaued near `68–70%` agreement, whereas proactive verification probing improved verification accuracy. Transfer to CDDA monitors untested. | Warns against assuming passive post-hoc pixel judges achieve high recall and supports `#1319`'s choice to avoid mandatory per-turn passive critic models. |
| [Agent Skills Can Be Harmful](https://arxiv.org/abs/2608.11888) (`arXiv:2608.11888`), Aug 2026; [EvoSkillQA](https://arxiv.org/abs/2612.13341) (`arXiv:2612.13341`), Dec 2026; [Vigil](https://arxiv.org/abs/2612.08860) (`arXiv:2612.08860`), Dec 2026 | Abstracts/metadata and grounded search extraction; unverified reusable skills induce functional and efficiency regressions; failure-driven regression-gated promotion and millisecond EFSM shielding mitigate harm. | Independently reinforces maintaining `#1083`'s No-Go on `#177` autonomous program execution while improving descriptive procedure articles under direct player control. |

---

## 2. Multi-scale curated corpus architecture (`10` to `20,000` articles)

Enactive's deep-dive audit ([Attempt 4 scaling audit](acceptance/2026-12-12-attempt-4-deep-dive-and-scaling-audit-1304.md#4-measured-repository-scaling-cliffs-toward-20000-articles)) established that scaling fails long before `20,000` articles whenever small updates perform work proportional to the full corpus or full publication history.

### Keeping live briefing output `O(1)` (`<= 24,000` JavaScript characters) at any corpus size

1. **Three-level `part_of` Hub hierarchy (progressive disclosure):** The `part_of` article relation already exists in `tools/player_host/knowledge.mjs:21`. With branching factor `25..30`, a three-level tree (`Root Map -> Domain Hubs -> Topic Hubs -> Leaf Articles`) reaches `15,000..27,000` leaves in `2..3` hops while keeping the serialized briefing output capped at `<= 24,000` JavaScript characters ([player host contract](contracts/player-host.md#six-tier-briefing)) (`#1316`). Note that `#1316` bounds serialized briefing output size, whereas avoiding corpus-wide assembly scans requires the indexed builder in `#1321`.
2. **Lexical + 1-hop graph search before embeddings:** On Enactive's judged `#924` offline replay, `bm25_1hop` tied Personalized PageRank at `1.000 Hit@5`. Separately, Attempt 4 player searches returned `234/236` non-empty responses (availability only; relevance and recall require labeled evaluation). In external literature, *Selective Forgetting* (`arXiv:2608.28978`) demonstrated that naive entity-relation extraction loses surface-form precision compared with keeping raw text alongside flat retrieval, and Letta's Context Repositories favor Git-backed lexical search over vector-only stores. Together, these justify deferring embeddings until labeled retrieval failures appear.

### Storage, gate, and delivery scaling (`O(Delta)` vs. `O(V^2)` / `O(N^2)`)

- **Immediate scale (`38..400` articles, `#1314` + `#1316`):** Fix the `1 MiB` `source-index.json` preflight cap, switch `gate._history` to lazy tag reads, bound `_grooming_worklist`, index `tools/knowledge_export.py`, and enable `part_of` Hub navigation with wider `memory_map` coverage.
- **Multi-thousand-article scale (`#1321`, trigger-gated):** Keep Git as the sole immutable version authority (`S-MIGRATION`) and add a **derived local SQLite + FTS5 read model** (following `harness/trace/snapshot.py` precedent) shared across player retrieval, curator search, neighborhood-bounded hygiene candidate generation (replacing `O(N^2)` all-pairs), and spectator reads, paired with **transitive incremental closure validation `C(Delta)`** (matching full validation across full dependency chains, acyclicity, key, scope, and branch changes, with full-validation fallback whenever the affected set cannot be established) and **compact publication descriptors** replacing monolithic `delivered-knowledge.json` copies (`16 MiB` spectator cap removed).
- **Policy boundary:** Single-world play should not accumulate `20,000` unpruned articles (`~5,700` wall-hours at Attempt 4's rate). Reaching `20,000` articles implies a cross-world reusable library split from world-instance state; [the 12 December 2026 owner decision](decisions/owner-decisions.md#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12) keeps per-study sealed knowledge in force and holds `#1321` until a single study approaches `~400` articles or cross-world reuse is separately approved.

---

## 3. Decision APIs and player-owned decision inputs (`#177` / `#1323`)

Primary product documentation reviewed on `2026-12-11` identified a class of single-prefill, zero-output-token closed-set classification APIs ("System One" decision endpoints):

| Primary source / date | Evidence read and transfer limit | Consequence for `#177` (`#466` / `#468`) |
| --- | --- | --- |
| [OpenAI Decisions API](https://developers.openai.com/api/docs/guides/decisions) (`POST /v1/decisions`, GA, 2026) | Primary API guide; up to `400` parallel `predicate`/`choice`/`score` queries, zero output tokens, prompt caching, and image inputs inside question instructions. Cannot generate novel actions, coordinates, or open-ended plans. | Fits live repeated-prefix `#468` stop-only yield monitors and `#466` closed-set capability slots (GA + prompt caching) if `#177` ever reopens; actual per-call price depends on image token count. |
| [Google Gemini Decisions API](https://aistudio.google.com/docs/decisions-api) (`POST /v1beta/decisions`, 2026) | Primary API guide (`v1beta`); up to `1,000` parallel queries over text, images, and short video clips with free-tier hosted access, but no context caching. | Useful for free-tier hosted prototyping and short multi-frame clip checks if `#177` Stage 2 is ever authorized; lacks caching for live repeated prefixes. |

**Architectural boundary ([owner decision](decisions/owner-decisions.md#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12)):** Regardless of endpoint, **the playing system—never the harness—must choose which observations, predicates, or candidate options enter any decision model** (`ADR 006`, `P-GENERALITY`). Hardcoding game predicates or feature extractors inside the harness violates computer-control portability. `#1083`'s No-Go stays in force pending `#1323`'s `$0` read-only screening of sealed Attempt 4 under `#1299`'s two-stage reopening screen (`S3A` Stage 1).

---

## 4. Seductive traps rejected by evidence

1. **Dumping the full corpus into a million-token prompt:** Grows cost/latency linearly and lets stale or contradictory context outvote current evidence.
2. **Premature embeddings / vector DBs or global PageRank:** Attempt 4's core observed failure is applying superseding evidence (`420:4` stale exposure) while `234/236` lexical queries returned non-empty results and `#924` showed `bm25_1hop` tying PPR at `1.000 Hit@5` on judged replay.
3. **Auto-merging similar facts or auto-expiring world facts by age:** Enactive's own hygiene study observed `0/51` confirmed contradictions and `0/18` confirmed aliases from similarity heuristics (`docs/design/curator-hygiene-and-temporal-semantics.md:21-25`), and age never proves an off-screen condition changed.
4. **Autonomous executable skills or modal-dialog handlers in the harness:** Contradicts `ADR 006`, `#1083`'s No-Go, and H2-2026 skill-harm findings (`arXiv:2608.11888`).
5. **Mandatory per-turn critic/perception models or async strategist forks:** Adds latency, spend, and split agency.
6. **Naive LLM rolling summaries of summaries or dual version authority outside Git:** Loses provenance and breaks `S-MIGRATION` reproducibility.
