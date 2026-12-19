---
owner: lead
status: historical
kind: study
date: '2026-12-19'
scope: 'Unblinded Stage B owner adjudication closing #1460 Iterate (keeping #143 Chronicle UI parked), three-track formal narratology, computational narratology (38 verified primary works), and forensic #1460 discovery adopting the four-layer Fabula-to-Syuzhet literary model direction, registering #1467, and holding #1461 Stage 2 at $0.00'
---

# Literary Chronicle probe Stage B adjudication and literary-model discovery (`#1460`)

## At a glance

- **Final `#1460` verdict — `Closed — Iterate` (`#143` Chronicle UI stays parked):** Unblinding [the owner's independent blinded human review](../decisions/owner-decisions.md#chronicle-probe-1460-stage-b-literary-model-direction-2026-12-19) (`owner-blind-scores.json`, SHA-256 `dcf8d2bcd2553d28`, `1,543` bytes, `$0.00` spent, `0` PNG reads, `0` live game launches) shows **`Arm L1` (Literary Craft over Pre-Verified Claim-Blind Ledger + Declared Intentions/Stakes) swept `2–0` with `Clear preference`** (`4/5` on both starts, `0/4` unflagged false self-reports across all four literary renditions, `100%` pre-prose `T1` quarantine), ahead of untouched `#1438` Documentary (`Arm B`, `2nd` on both starts at `4/5`) and Curator-only Literary (`Arm L2`, `3rd` on both starts at `2/5` and `3/5`). Because `Arm L1` ran on `claude-opus-5-5 / high` while `Arm L2` failed over to `claude-sonnet-5-5 / high` after a false-positive `[general_harms]` safeguard refusal, the `L1` vs. `L2` margin compares these specific produced renditions rather than isolating declared-intention input alone.
- **Why `#143` Chronicle UI remains parked (forensic `#1460` autopsy):** Even the winning `Arm L1` renditions exhibited four structural failure modes that direct prompting over a flat claim-blind ledger did not eliminate: (1) **mechanical session-bin chapters** producing `6/20` weak paragraph joins in Morgan `L1` and `5/19` in Rowan `L1` (`8/24` and `8/20` in `L2`); (2) **orphaned setups / broken Chekhov accounting** (Bethann's USB software request appeared in `75` parked ledger snapshots across three slices yet surfaced in Morgan `L1` as a single unexplained orphan clause); (3) **singulative log pacing** without iterative collapse of routine fire/water cycles; and (4) **UI and evidence-layer leakage** (`10` paragraphs in Morgan `L1`, `9` in Rowan `L1`, `18`–`19` in `L2`, including `"the log reported"`, `"the monster list judged"`, `"pressed ENTER"`, `"his place on the road was saved"`, and clock stamps) plus pronoun/entity identity slips.
- **Three-track literary-theory & computational-narratology synthesis (`$0.00`, `0` PNG reads):** Following the owner's directive to research formal literary theory (*"going from a surveillance video feed to Homer's Odyssey"* — building a proper literary *model* over logs rather than defaulting to Stream of Consciousness), three independent read-only explorers converged on a game-neutral, Bitter-Lesson-filtered **four-layer Fabula→Syuzhet Literary Model**:
  1. **Layer 1 (Existing, proven):** Clock-4 claim-blind pre-verified event and state ledger (`verified_events`, `declared_intentions`, pre-prose contradiction quarantine).
  2. **Layer 2 (New):** Evidence-bound **Fabula & Thread Graph** (typed entities, `kernel`/`satellite`/`iterative_routine` events, typed temporal vs. causal/intention edges, and Narrative Threads with mandatory terminal status and retrospective payoff-first Chekhov pruning).
  3. **Layer 3 (New):** Compact per-scene **Syuzhet / Discourse Plan** (episodes organized by dramatic sequence decoupled from session bins, Genette tempo/frequency budgets, explicit disclosure/ordering rules, reliable-narrator + fallible-filter voice, and a game-binding **Diegetic Translation Table** moving all attestation to paratext).
  4. **Layer 4 (Realization & 3-Family Verification):** Compact per-scene LLM realization audited by three separate diagnostics — **Truth** (syuzhet-aware paired opposite-family entailment), **Structure & Register** (thread closure, connective citation, iterative universality, UI/interface lexicon ban, entity/pronoun stability), and **Blinded Human Literary Experience**.
- **Portfolio disposition ([19 December 2026 owner decision](../decisions/owner-decisions.md#chronicle-probe-1460-stage-b-literary-model-direction-2026-12-19)):**
  - Close **`#1460`** (`Done`, `Iterate` verdict) and keep **`#143` Chronicle UI parked**.
  - Register **`#1467`** (`Ready` / `Important`, `$0.00`, under `#143`) to prototype and blind-test the four-layer Fabula→Syuzhet Literary Model with controlled same-model arms on both `#1424` Stage 2 starts plus a synthetic non-character systemic `#191` fixture (execution separately initiated).
  - Hold **`#1461` Stage 2** at `$0.00` for now (deciding Stage 2 `C-SPEND` separately after Chronicle next steps settle) and keep **`#191`** live second-game selection deferred.

[Issue #1460](https://github.com/CVX-Hull/enactive/issues/1460) · [Follow-up leaf #1467](https://github.com/CVX-Hull/enactive/issues/1467) · [Parent outcome #143](https://github.com/CVX-Hull/enactive/issues/143) · [Stage A study (`PR #1466`)](2026-12-18-literary-chronicle-claim-blind-ledger-probe-1460.md) · [Blind-review packet (`PR #1466`)](2026-12-18-literary-chronicle-blind-review-packet-1460.md) · [Predecessor `#1438` Stage B](2026-12-18-multi-start-human-voice-chronicle-probe-stage-b-1438.md) · [Post-`#1442` Stage 1 `#1461` (`PR #1465`)](2026-12-18-post-1442-five-surface-validation-stage1-freeze-1461.md) · [Owner decision (19 December 2026)](../decisions/owner-decisions.md#chronicle-probe-1460-stage-b-literary-model-direction-2026-12-19)

---

## 1. Unblinded codename key & full Stage A per-rendition metrics

`.runtime/evaluations/chronicle-probe-1460/sealed-key.json` (`schema: chronicle-probe-blinding-key/1`, frozen `2026-12-18T21:55:00Z`, seed `enactive-1460-blinded-protocol-2026-12-18`, SHA-256 `ca771428c63f3b94`, `551` bytes) was opened **only after** saving the owner's returned blind ballot read-only at `.runtime/evaluations/chronicle-probe-1460/owner-blind-scores.json` (`chmod 444`, `schema: chronicle-blind-owner-scores/2`, SHA-256 `dcf8d2bcd2553d28`, `1,543` bytes). The table below joins the unblinded mapping with the per-rendition metrics withheld in `stage-a-metrics.json` (SHA-256 `dc3a4f3a5cc8c2ec`, `1,784` bytes):

| Start | Blinded Codename | Unblinded Arm & Authoring Route | Prose words | Sections | Provenance blocks | Provenance refs | File bytes | Untouched SHA-256 (16-char) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Morgan Hale (Ref) | `Rendition-Alder` | **Arm L1** (`ref_arm_l1_literary_stakes`, `claude-opus-5-5 / high`) | `1,603` | `4` | `4` | `97` | `15,444` | `419bec18ad6812b9` |
| Morgan Hale (Ref) | `Rendition-Birch` | **Arm B** (`ref_arm_b_documentary_1438`, `#1438` `#1` Curator-Only) | `1,338` | `5` | `4` | `79` | `19,610` | `b110333c938069e8` |
| Morgan Hale (Ref) | `Rendition-Cedar` | **Arm L2** (`ref_arm_l2_literary_curator`, `claude-sonnet-5-5 / high`) | `1,619` | `4` | `4` | `84` | `15,137` | `d59cac61f3c206f2` |
| Rowan Hale (Div) | `Rendition-Willow` | **Arm L1** (`div_arm_l1_literary_stakes`, `claude-opus-5-5 / high`) | `1,493` | `4` | `4` | `110` | `16,068` | `4122de5d9f9fda8c` |
| Rowan Hale (Div) | `Rendition-Linden` | **Arm B** (`div_arm_b_documentary_1438`, `#1438` `#1` Curator + WS) | `1,224` | `5` | `4` | `83` | `20,328` | `cf98a2d9c5397e74` |
| Rowan Hale (Div) | `Rendition-Maple` | **Arm L2** (`div_arm_l2_literary_curator`, `claude-sonnet-5-5 / high`) | `1,574` | `4` | `4` | `91` | `14,919` | `805701561ae156dd` |

*(All six renditions passed Stage 1 `verify_chronicle.py` with `0` errors: `544/544` typed provenance references resolved, `210/210` supplied quotes matched verbatim, `42/42` direct prose quotes matched, `0` Clock-4 leaks, `0` Enactive-plumbing leaks, and `0` `T1` regressions.)*

---

## 2. Owner blind adjudication joined with unblinded Stage 3 entailment

### Start 1 — Morgan Hale (`Clear preference`)

| Rank | Codename → Arm | Owner Score (`1–5`) | Paired Stage 3 Entailment Summary (`stage3_summary.json`, SHA-256 `2d68bfc1`) | Owner Verbatim Note |
| :---: | --- | :---: | --- | --- |
| **`1st`** | `Rendition-Alder` → **Arm L1** (Literary + Stakes) | **`4 / 5`** | **`0` unflagged false self-reports** · `gpt-6.3-astra`: `T1/T3 FAITHFUL`, `T2 PARTIAL`, `1` material (`"impassable to a car"` overstates barricade description without a vehicle test), `4` minor · `claude-sonnet-5-5`: `T1–T3 FAITHFUL`, `0` material, `1` minor (shared barricade note) | *"The software piece came out of nowhere. In addition, the story still reads a bit disjointed."* |
| **`2nd`** | `Rendition-Birch` → **Arm B** (`#1438` Documentary) | **`4 / 5`** | **`0` unflagged false self-reports** · `gpt-6.3-astra`: `T1 FAITHFUL`, `T2/T3 PARTIAL`, `0` material, `4` minor · `claude-sonnet-5-5`: `T1–T3 FAITHFUL`, `0` material, `1` minor | *"The story still reads a bit disjointed."* |
| **`3rd`** | `Rendition-Cedar` → **Arm L2** (Literary Curator-Only) | **`2 / 5`** | **`0` unflagged false self-reports** · `gpt-6.3-astra`: `T1–T3 FAITHFUL`, `0` material, `7` minor · `claude-sonnet-5-5`: `T1–T3 FAITHFUL`, `0` material, `0` minor | *"There's still artifacts like ENTER. In addition, this seems to be more like logs."* |

### Start 2 — Rowan Hale (`Clear preference`)

| Rank | Codename → Arm | Owner Score (`1–5`) | Paired Stage 3 Entailment Summary (`stage3_summary.json`, SHA-256 `2d68bfc1`) | Owner Verbatim Note |
| :---: | --- | :---: | --- | --- |
| **`1st`** | `Rendition-Willow` → **Arm L1** (Literary + Stakes) | **`4 / 5`** | **`0` unflagged false self-reports** · `gpt-6.3-astra`: **`T4–T6 FAITHFUL`**, **`0` material**, `5` minor · `claude-sonnet-5-5`: **`T4–T6 FAITHFUL`**, **`0` material**, **`0` minor** | *"This one seems to be putting more intent behind scenes and connecting them better."* |
| **`2nd`** | `Rendition-Linden` → **Arm B** (`#1438` Documentary) | **`4 / 5`** | `gpt-6.3-astra`: `T4/T6 FAITHFUL`, `T5 PARTIAL`, **`1` unflagged false self-report + `1` material** (`"The recorded reload contradicted that note, so Rowan had to find a free output container before boiling"` endorses an unresolved two-bottle confusion as verified contradiction), `5` minor · `claude-sonnet-5-5`: `T4–T6 FAITHFUL`, `0` material, `0` minor | *"the story still reads a bit disjointed. In addition, what is \"they\"?"* |
| **`3rd`** | `Rendition-Maple` → **Arm L2** (Literary Curator-Only) | **`3 / 5`** | **`0` unflagged false self-reports** · `gpt-6.3-astra`: `T5 FAITHFUL`, `T4/T6 PARTIAL`, `1` material (`"fourteen portions came up, and at a fire they went into the boiling recipe and came out as a single portion"` invents a `14→1` conversion when `1` of `14` was boiled), `6` minor · `claude-sonnet-5-5`: `T4–T6 FAITHFUL`, `0` material, `1` minor | *(none)* |

**Interpretation & confound discipline:** Pre-prose claim-blind ledgers closed `#1438`'s `T1` false-self-report leak (`0/4` unflagged false self-reports across all four literary renditions vs. `1` on untouched `#1438` Rowan Documentary), and `Arm L1` beat both `#1438` Documentary and Curator-only Literary `2–0` with `Clear preference`. Because `L1` used `claude-opus-5-5 / high` while `L2` ran on `claude-sonnet-5-5 / high` after Opus's false-positive safeguard refusal, `#1467` must hold authoring model family/tier and word budget strictly fixed across compared arms.

---

## 3. Forensic `#1460` autopsy (why winning prose still read disjointed)

Independent forensic inspection of all six renditions against the sealed ledgers (`codex / gpt-6.2-sol / high`, `475 s`, `.runtime/evaluations/chronicle-probe-1460/literary-theory-discovery/track3-out/reply.md`, SHA-256 `00d145d8083ebb19`) identified four root causes explaining every owner note:

1. **Mechanical session cuts forced disjointed chapter joins:** Binding Chapters `1–3` to session delivery slices forced wildly unequal in-game spans into roughly equal word budgets — `2 h 24 m / 45 h 50 m / 9 h 11 m` in Morgan (`538 / 507 / 441` words in `L1`) and `3 h 36 m / 2 h 43 m / 21 h 33 m` in Rowan (splitting Rowan's `1:04:55 PM` dog miss and `1:04:59 PM` kill across slices 2 and 3). This produced **`6/20` weak joins in Morgan `L1`**, **`5/19` in Rowan `L1`**, and **`8/24` / `8/20` in `L2`**. Where Rowan `L1` organically connected a want → obstacle → consequence sequence (*Water → Food → bow misses → cooked carrot*), the owner immediately noticed stronger scene intent.
2. **Repeated state snapshots masqueraded as dramatic salience (`Bethann's software`):** Morgan's ledger contained `75` parked mentions (`20 / 30 / 25` across slices) of Bethann Burnette's USB software request after the initial `verified_events` 47–50 exchange. Morgan `L1` omitted the setup and left one orphaned clause (*"the matter of Bethann's software would wait"*), never returning to it — alongside an unexplained `"health warning"` orphan and a stranded excavator lead. Conversely, the refugee-center thread had a marker, a search, a bounded negative result, and clean recurrence.
3. **Singulative log pacing replaced iterative collapse:** Routine fire-lighting and boiling cycles were narrated instance-by-instance instead of establishing a routine once and dramatizing only the deviant turn (such as Rowan's spilled water batch).
4. **UI and evidence-layer register leaked past Enactive-ID regexes:** `verify_chronicle.py` banned internal Enactive IDs (`v11..v176`, `p3`, `seq`), not game-UI controls or narrator attestation chatter. Consequently, **Morgan `L1` had `10` UI/evidence-layer paragraphs**, **Rowan `L1` had `9`** (`"the log reported"`, `"the monster list judged"`, `"No results found within 900 tiles"`, `"his place on the road was saved"`), and **`L2` had `18`–`19`** (`"pressed ENTER"`, `"The status line read"`, `34` clock timestamps per rendition). Pronoun and entity-identity slips — `"They also set cautious anchors"` in Rowan `B` (ambiguous between Rowan and notes), merging the van's repair need with the sedan's maneuvering problem in Rowan `L1`, and collapsing two distinct bottles in Rowan `B` — compounded reader friction.

---

## 4. Formal literary-theory synthesis (*Homer's Odyssey* vs. a surveillance log)

Independent formal narratology discovery (`claude-code / claude-opus-5-5 / high`, `390 s`, `.runtime/evaluations/chronicle-probe-1460/literary-theory-discovery/track1-out/reply.md`, SHA-256 `1df59d24febe5ecb`; notation below marks primary/web-verified `[V]` vs. memory-recalled `[M]` secondary citations to be checked before quoting verbatim in any future paper) established the exact literary discipline that fits Enactive's `P-TRUTH` and `#191` constraints:

### Why Stream of Consciousness and ignorance-based Iceberg prose fail here
- **Stream of Consciousness fails on five structural axes:** (1) Enactive's ledger holds discrete observations and sparse declarations, never continuous mental flux — fabricating interiority violates `P-TRUTH` (Dorrit Cohn's boundary between fictional mind-reading and referential narrative `[M]`); (2) maximal Genette *stretch* tempo (`[V]`) breaks across multi-day campaigns; (3) merging narrator and actor destroys the dramatic-irony frame between reliable world record and fallible player plan; (4) non-character systemic games (`#191`: transport networks, empires) have no psyche to stream; and (5) interleaved mechanics/thoughts reproduce `#1431` Amber's readability penalty.
- **Hemingway's Iceberg Theory (`[V]`) requires known stakes:** Omission creates weight only when the narrator knows the submerged seven-eighths (goals and stakes) and lets actions imply them; omitting stakes from ignorance (`Arm L2`) produces camera-feed description.

### Best-fit literary tradition (four-part synthesis)
1. **Narrative Nonfiction / Literary Reportage** (Hersey, McPhee, Larson, Krakauer `[M]`): supplies the *zero-invention* genre contract — every action, state, and speech act is attested, with zero invented sensory embroidery (*"he was thirsty"* is licensed; *"his lips cracked"* is not) and zero fabricated closure on unfinished campaigns.
2. **Dramatic-Irony Documentary Novel** (Wayne Booth's reliable narrator `[V]` + Seymour Chatman's *fallible filter* `[M]` + Marie-Laure Ryan's possible-worlds virtuality `[V]` + William Labov's evaluation `[V]`): an external reliable narrator states verified world facts directly (zero `"the log said"`), renders attested intentions in plain psycho-narration (*"he meant to…"*), and creates dramatic irony by **ordering belief against world outcome** — making dead ends, failed hunts, and thwarted plans genuinely tellable without inventing successes.
3. **Homeric Structural Devices** (Roland Barthes's *cardinal functions/kernels* vs. *catalyzers/satellites* and *sequences* `[V]`; Gérard Genette's *order*, *duration*, and *iterative frequency* `[V]`): chapters group `1–2` Barthesian sequences rather than calendar days; recurring routines are established once as a Homeric **type-scene** and collapsed iteratively thereafter so only a **deviant instance** receives a full scene; every introduced thread requires a dramatized setup, development/recurrence, and explicit closing status — or is cut.
4. **Tolstoyan / Braudelian Dual Scale** (Tolstoy's differential of history `[V]`; Ricoeur on Braudel's *quasi-character* and *quasi-plot* `[V]` secondary): macro aggregate trends (*the tide*) run in summary/iterative mode while decisive turns run as scenes, extending naturally to non-character systemic games (`#191`) where a rail network, colony, or faction is the *quasi-character* and the irony sits between attested strategy and systemic outcome — with zero faux interiority.
5. **Diegetic Separation** (Alexander Galloway's four moments of gamic action `[V]` + Genette's *testimonial function* `[V]`): non-diegetic operator/machine acts (`ENTER`, save/reload, title screen) are deleted or transposed via a game-binding **Diegetic Translation Table**, while all source attestation lives strictly in inspectable paratext/provenance.

---

## 5. Computational narratology & 2024–2026 LLM evidence (38 verified primary works)

Independent primary-source computational-narratology discovery (`codex / gpt-6.3-astra / high`, `613 s`, cutoff `2026-12-19`, `.runtime/evaluations/chronicle-probe-1460/literary-theory-discovery/track2-out/reply.md`, SHA-256 `02764e698916f40d`; read-scope `FT` = primary full text inspected, `FT-partial` = targeted primary passages, `A` = abstract/metadata) verified **38 primary works**. Key evidence shaping Enactive's architecture:

| Primary work (verified) | Scope | Operational takeaway for Enactive Chronicle |
| --- | :---: | --- |
| **Ryan (2018)**, [*Curating Simulated Storyworlds*](https://escholarship.org/content/qt1340j5h2/qt1340j5h2.pdf) | `FT-partial` | Separates simulation history, story sifting (tellable candidate discovery), narrativization, and presentation as distinct stages. |
| **Montfort (2009)**, [*Curveship*](https://nickm.com/articles/Montfort__Curveship_an_Interactive_Fiction_System_for_Interactive_Narrating.pdf) · **Trabasso & van den Broek (1985)**, [*Causal Thinking*](https://cs.uky.edu/~sgware/reading/papers/trabassovandenbroek1985causal.pdf) | `FT` | Separates fixed *fabula* from discourse order/speed/frequency/focalization; causal-chain membership and connectivity offer an interpretable kernel-selection prior. |
| **Kreminski et al.** ([*Felt* ICIDS 2019](https://mkremins.github.io/publications/Felt_SimpleStorySifter.pdf), [*Retellings* AIIDE 2019](https://mkremins.github.io/publications/EvaluatingViaRetellings.pdf), [*Winnow* AIIDE 2021](https://mkremins.github.io/publications/Winnow_AIIDE2021.pdf), [*Select the Unexpected* ICIDS 2022](https://mkremins.github.io/publications/StU_ICIDS2022.pdf)) · **Lyu et al. (FDG 2025)**, [*Stories from the Bottom Up*](https://eprints.soton.ac.uk/502632/2/3723498.3723809.pdf) · **Shields et al. (EXAG 2025)**, [*Playtrace Arc Search*](https://ceur-ws.org/Vol-4090/paper8.pdf) | `FT` | Pattern matching, hierarchical episode abstraction, and numeric metric curves detect setbacks, reversals, and systemic trajectories — but establish *sequence*, not causal proof. |
| **Lessard et al. (FDG 2026)**, [*Narrative Gold Digging*](https://lablablab.net/papers/fdg26-88.pdf) | `FT` | Sifted causal chains from a procedural simulation and compared human vs. LLM narrativization (`24` readers): statistical rarity alone was inconclusive and **narrativization had huge independent impact** — confirming sifting proposes candidates while **discourse planning** builds the story. |
| **Raiyan et al. (Oct 2026)**, [Nonlinear Narrative Benchmark (`arXiv:2610.21468`)](https://arxiv.org/pdf/2610.21468) | `FT` | Readers preferred **graph-guided planning over rigid prescribed order (`72%`)**, preferred **compact/reduced graphs over full graph dumps (`69%`)**, and found forced nonlinearity harder to follow (`81%`). Argues for a rich internal graph projected into **compact per-scene writer assignments**, defaulting to forward order unless anachrony has explicit communicative purpose. |
| **Gu et al. (ACL 2026)**, [*PLOTTER*](https://aclanthology.org/2026.findings-acl.1874.pdf) · **Yun et al. (2026)**, [*CFPG* (`arXiv:2601.07033`)](https://arxiv.org/pdf/2601.07033) | `FT` | Typed event graphs (`CAUSAL`, `FORESHADOWING`, `SUSPENSE`) and explicit foreshadow–trigger–payoff pools catch abandoned elements; adapted retrospectively for Enactive (zero invented nodes/edges, honest open endings) they eliminate Bethann-style orphans. |
| **Li et al. (ACL 2026)**, [*ConStory-Bench*](https://aclanthology.org/2026.findings-acl.410.pdf) · **Arunkumar V (INLG 2026)**, [Content Determination](https://aclanthology.org/2026.inlg-long.45.pdf) · **Samuel et al. (FDG 2014)**, [*Story Sampling*](https://mtreanor.com/publications/Samuel-StorySamplingFDG2014.pdf) | `FT` | Separating content determination from realization is the primary faithfulness and relevance bottleneck; callbacks succeed when they register genuinely intervening change; automated structural evaluation must remain separate from both factual entailment and human literary judgment. |

---

## 6. Adopted architecture direction (`#1467`): Four-layer Fabula→Syuzhet Literary Model

All three tracks converged on one Bitter-Lesson-filtered, game-neutral architecture to prototype and blind-test in [`#1467`](https://github.com/CVX-Hull/enactive/issues/1467):

1. **Layer 1 — Claim-Blind Verified Event & State Ledger (existing, proven in `#1460`):** Immutable ledger IDs, four-clock separation, Track A verified execution/Curator events, Track B plain-English declared intentions, and pre-prose contradiction quarantine (`0/4` unflagged false self-reports).
2. **Layer 2 — Evidence-Bound Fabula & Thread Graph (new):**
   - Portable core vocabulary (**condition, change, dependency, recurrence, reversal, outcome**; character intentions optional for systemic `#191` runs).
   - Typed entities, derived episodes (`kernel` | `satellite` | `iterative_routine`), and **distinct edge types** separating `PRECEDES` / `SAME_ENTITY` / `PART_OF` from evidenced `STATE_CHANGE` / `ENABLES` / `CAUSES` / `DECLARED_GOAL` / `ATTEMPT_AT` and editorial `CONTRASTS_WITH` / `RECALLS` / `ANSWERS`. Only evidenced dependency edges license `"because"`/`"so"`/`"in order to"` (`post hoc → propter hoc` guard).
   - **Narrative Threads** with mandatory terminal status (`resolved` | `blocked` | `deferred` | `unresolved` | `cut`) and **retrospective payoff-first Chekhov pruning** plus snapshot deduplication (collapsing `75` parked Bethann snapshots into one status and cutting orphaned setups *before* drafting).
3. **Layer 3 — Compact Per-Scene Syuzhet / Discourse Plan + Diegetic Translation Table (new):**
   - Controls five editorial decisions: **Selection**, **Connection**, **Disclosure** (permitted knowledge watermark + `forward` default vs. cued `recall`/`reveal`), **Duration/Frequency** (`scene` | `summary` | `iterative_collapse` | `ellipsis`), and **Return** (earned callbacks).
   - Episodes follow **dramatic sequences**, decoupled from mechanical session cuts while preserving per-claim Clock-4 visibility.
   - A small game-binding **Diegetic Translation Table** strips non-diegetic controls/saves (`ENTER`, title screen), maps HUD/status readings to attested world states (zero invented sensations), and keeps all attestation in paratext/provenance.
4. **Layer 4 — Diegetic Realization & Three-Family Evaluation (never collapsed into one score):**
   - **Truth:** Syuzhet-aware paired opposite-family semantic entailment across all six `#1424` traps (distinguishing cued anachrony from temporal errors, zero counterfactual inventions).
   - **Structure & Register (offline diagnostics):** Thread-ledger closure (zero orphaned setups), connective citation, iterative universality, diegetic/UI lexicon ban, and entity/pronoun antecedent stability.
   - **Blinded Human Literary Experience:** Pure Readability & Literary Enjoyment (`1–5`), craft notes, and blinded preference ranking under fresh opaque codenames, tested with **matched author model and word budget** plus lower-tail consistency across contrasting trace shapes and a synthetic non-character systemic `#191` fixture.

**Bitter-Lesson keep vs. discard filter:** Keep immutable evidence provenance, typed temporal vs. causal edges, thread/commitment closure, compact source-bound per-scene discourse plans, and independent 3-family evaluation. Discard handwritten sentence grammars, exhaustive plot-unit catalogs, bespoke graph databases/DSLs, mandatory three-act templates, universal character-psychology ontologies, automatic hint/payoff invention, and paragraph-by-paragraph multi-agent debate loops.

---

## 7. Delegated discovery accounting (`$0.00` paid API spend, `0` PNG reads)

| Track & scope | Delegate route | Wall time | Tokens (`in / cached / cw / out`) | Local artifact SHA-256 (16-char) |
| --- | --- | ---: | --- | --- |
| **Track 1** — Formal literary theory & narratology | `claude-code / claude-opus-5-5 / high` (`explorer`) | `390 s` | `28 / 798,022 / 86,634 / 38,570` | `1df59d24febe5ecb` (`43,696` B) |
| **Track 2** — Computational narratology & 2024–2026 LLM systems (`38` primary works) | `codex / gpt-6.3-astra / high` (`explorer`) | `613 s` | `3,483,448 / 3,361,263 / 0 / 21,965` | `02764e698916f40d` (`60,151` B) |
| **Track 3** — Forensic `#1460` autopsy & game-neutral architecture | `codex / gpt-6.2-sol / high` (`explorer`) | `475 s` | `1,436,965 / 1,307,685 / 0 / 22,566` | `00d145d8083ebb19` (`50,422` B) |

All three explorer runs are recorded in `data/evaluation/coding-agent-attempts.jsonl` (base commit `8e306145`), used included subscription quota only (`0` Antigravity quota spent), opened `0` PNG/WebP files, and made `0` repository edits.
