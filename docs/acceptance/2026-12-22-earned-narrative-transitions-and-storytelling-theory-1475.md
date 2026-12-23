---
owner: lead
status: historical
kind: study
date: '2026-12-22'
scope: '#1475 Earned Narrative Transitions continuity architecture (sparse per-beat dependency ledger extending entity-registry/1, advisory pre-synthesis report, editorial trust-grammar sheet) and cross-disciplinary literary, cinema, comics, cognitive-multimedia, and emergent-game-narrative theory synthesis for game-neutral gameplay-to-video storytelling'
---

# `#1475` Earned Narrative Transitions & Storytelling Theory Research (Cinema, Literary Narratology, Cognitive Multimedia & Game Narrative)

## At a glance

- **Date / Research Cutoff:** 2026-12-22
- **Issue:** [#1475](https://github.com/CVX-Hull/enactive/issues/1475) (child of [#143](https://github.com/CVX-Hull/enactive/issues/143), `Horizon: Now`, `In progress` / `Important`)
- **Baseline:** `main` at `7ff15915` (`PR #1486`, Stage 2 v3 Episode One prototype)
- **Owner Decision Acting Here:** [Earned Narrative Transitions & continuity ledger](../decisions/owner-decisions.md#video-story-first-1475-earned-narrative-transitions-and-continuity-ledger-2026-12-22)
- **Offline Specs Persisted:** `.runtime/evaluations/video-story-first-1475/narrative-continuity-spec.md` and `.runtime/evaluations/video-story-first-1475/trust-grammar-sheet.md`
- **Spend & Scope Invariants:** `$0.00` paid API spend, `0` TTS calls (`audio_v7/` stays frozen), `0` video re-renders, `0` live game launches, zero edits to live runtime / player host / curator host / `web/app/`. `#1475` stays OPEN / `In progress` at the Stage 3 Owner Video Viewing Gate; `#143` Chronicle/Video UI stays parked; `#1461` Stage 2 stays held at `$0.00`; `#191` live second-game selection stays deferred.
- **Provenance Discipline:** Classical books and journal articles cited below were verified for bibliographic accuracy and core theoretical claims via live scholarly web search on `2026-12-22` (labeled `foundational / summary-verified` or `current-sota / summary-verified` rather than claiming full-book PDF reads). Project mappings and concrete Episode One v3 diagnoses are clearly separated as engineering inferences, verified independently across two clean-context opposite-family explorers (`claude-code / claude-opus-5-5 / high` and `codex / gpt-6.3-astra / high`).

## 1. Approved Continuity Architecture: Earned Narrative Transitions

Following Stage 2 v3 delivery (`PR #1486`), the owner observed that when narration states Morgan crafted something from an ingredient, that ingredient should come from somewhere, be briefly introduced, or be handled cleanly without turning the video into an inventory log—and asked where this principle extends.

Synthesizing Lead analysis with parallel clean-context consultations (`claude-opus-5-5 / high`, `105 s`; `gpt-6.3-astra / high`, `78 s`), we generalize *zero teleportation* and *zero conjured props* into **Earned Narrative Transitions**: *whenever something materially changes what the contestant can do, what the audience believes, or what feels at stake, the viewer should understand how that change became possible; and every consequential introduction is used, parked, or cut.*

### Concrete Episode One v3 Continuity Gaps Diagnosed (Input to Future Cuts)
Both explorers independently flagged concrete continuity strains in frozen `morgan_radio_edit_v7.json` and `entity_registry.json`:
1. **Unintroduced / unlinked items:** `"Club in hand"` (`b02`), `"the fire dies"` never linked back to the opening `matchbook` (`b02`), `"tries the lighter"` (`b07`) after a matchbook opening (despite an electric-lighter receipt at `b05`), house fridge eggs (`b05`), wooden needle / socks / undershirt (`b08`), plank (`b09`), spear `"knife, cloth and string"` risking conflation of opening pocket knife with the house kitchen knife (`b10`), and `"a jug of water"` (`b12`).
2. **Unpaid setups (orphaned introductions):** **Bethann** named in `b02` while her accepted software request is withheld (`"not narrated in Episode One"`), the opening **sealed bottle of frozen water** (`b01`), and the **toolbox** (`b11`, neither used nor carried forward).
3. **Visual-vs-narrative & presentation splits:** Morgan's jacket changes to a **yellow raincoat** between `p02` and `p03` without explanation because narration omitted it while `entity_registry.json` locked it from raw captures; `entity_registry.json` notes club `"from 8:07 AM"` while `b02`'s visual note says `"8:32:32 AM"`; `b12`'s visual-direction card order reverses its spoken order and styles the contradicted report in the same cream card style + silence drop used for trusted plans and discoveries.

### Seven Continuity Dimensions & Approved Lean 3-Part Architecture
The approved standard spans seven game-neutral dimensions: (1) **entity/prop provenance & unpaid setups**, (2) **goals, motives & stakes**, (3) **rules, mechanics & vocabulary**, (4) **audience-witnessed vs. world truth** (future `"Previously on..."` recaps may cite only `audience_witnessed: true` threads—never withheld events like Bethann's request), (5) **distinct visual/audio trust grammar per epistemic class**, (6) **world-state, capabilities & quantities** (e.g., `35` tablets -> `3` used -> `32` carried forward), and (7) **multi-model & cross-episode show-bible scoping** (shared world-entity IDs with per-contestant state lanes and color/glyph signatures).

To avoid turning scripts into loot logs or building brittle free-text noun linters, the approved offline architecture stays minimal (`narrative-continuity-spec.md`, `trust-grammar-sheet.md`):
1. **Sparse per-beat narrative dependency ledger (`introduces[]`, `uses[]`, `transforms[]`, `parks[]`)** sharing one typed game-neutral ID space (`char:`, `veh:`, `loc:`, `item:`, `person:`, `goal:`, `term:`, `contestant:`) with `entity-registry/1`, classifying causal role dynamically per use (`payoff_bearing` / `enabling` / `incidental`) and checking state-variant `clock_range` against beat times.
2. **Advisory pre-synthesis continuity report** (plain set logic flagging unintroduced `uses`/`transforms.from`, unpaid `payoff_bearing` setups, and missing `audience_witnessed` flags before TTS/render; hard deterministic failures reserved for demonstrable contradictions such as impossible clock ranges or quarantined refs).
3. **One-page editorial visual/audio trust-grammar sheet** distinguishing `verified play` (dark obsidian/emerald), `contestant plan` (cream paper + soft EQ), `unverified note` (dashed amber parchment), `field guide` (forest-green book + page cue), `contradicted report` (slate-rose/coral frame + dry woodblock cue, never a discovery silence drop), and `big discovery` (full `DRAMATIZATION` -> `RAW CAPTURE` + true silence drop).

Craft techniques replacing loot-log enumeration: **location-kit licences** on arrival (`"settles at a log-walled rural house and raids it: eggs, spare clothes, a lighter"`), **planting the need before the object**, **2–4 word callbacks at use** (`"the matchbook from the kit"`), **visual-channel offloading** (proof frames or running kit strip with origin glyphs), **explicit retrospective reveals** (`"Earlier that morning..."`), and **format-scaled budgets** (`short_highlight` vs. `series_episode` vs. `long_in_depth`).

## 2. Cross-Disciplinary Storytelling, Cinema & Cognitive Multimedia Theory Research

The owner explicitly cautioned against treating `#1467`'s prose-centric literature as golden truth: prose walls masked storytelling weaknesses that become glaring in video. We conducted a two-track opposite-family synthesis (`claude-opus-5-5 / high`, `99 s`, cinema/literary/comics/sound; `gpt-6.3-astra / high`, `164 s`, cognitive psychology/visual grammar/emergent narrative) anchored by live scholarly verification (`2026-12-22`).

### Verified Source Corpus

| Area | Primary Source | Venue / Year / Identifier | Status | Core Transferable Concept |
| --- | --- | --- | --- | --- |
| **Cognitive Narrative & Film** | Zwaan, Langston & Graesser, *The Construction of Situation Models in Narrative Comprehension: An Event-Indexing Model* | *Psychological Science* (1995), [DOI `10.1111/j.1467-9280.1995.tb00513.x`](https://doi.org/10.1111/j.1467-9280.1995.tb00513.x) | `foundational` (summary-verified) | Viewers index narratives across 5 dimensions: **Time, Space, Protagonist, Causality, Intentionality**. |
| **Cognitive Film** | Magliano, Miller & Zwaan, *Indexing Space and Time in Film Understanding* | *Applied Cognitive Psychology* (2001), [DOI `10.1002/acp.724`](https://doi.org/10.1002/acp.724) | `foundational` (summary-verified) | Extends situation-model indexing directly to film cuts; simultaneous multi-dimension shifts trigger event boundaries. |
| **Continuity Editing** | Magliano & Zacks, *The Impact of Continuity Editing in Narrative Film on Event Segmentation* | *Cognitive Science* (2011), [DOI `10.1111/j.1551-6709.2011.01202.x`](https://doi.org/10.1111/j.1551-6709.2011.01202.x) | `foundational` (summary-verified) | Action discontinuities drive segmentation more strongly than space/time jumps alone; continuous action bridges cuts. |
| **Visual Attention in Film** | Tim J. Smith, *The Attentional Theory of Cinematic Continuity* (AToCC) | *Projections* 6(1), 1–27 (2012), [DOI `10.3167/proj.2012.060102`](https://doi.org/10.3167/proj.2012.060102) | `foundational` (summary-verified) | Eye-trace, motion vectors, and attentional synchrony hide cuts; competing animated graphics fracture attention. |
| **Multimedia Processing** | Richard E. Mayer, *Multimedia Learning* (3rd ed.) | Cambridge Univ. Press (2020), [DOI `10.1017/9781316941355`](https://doi.org/10.1017/9781316941355) | `current-sota` (summary-verified) | **Coherence, Redundancy, Modality, Signaling, Spatial & Temporal Contiguity** (qualified by caption benefits: Gernsbacher 2015, Adesope & Nesbit). |
| **Visual Grammar** | Neil Cohn, *Visual Narrative Structure* | *Cognitive Science* 37(3), 413–452 (2013), [DOI `10.1111/cogs.12016`](https://doi.org/10.1111/cogs.12016) | `foundational` (summary-verified) | Hierarchical **Establisher -> Initial -> Prolongation -> Peak -> Release** schema; only Peak is mandatory, but missing Establisher/Release hurts orientation & breathing room. |
| **Editing & Film Narration** | Walter Murch, *In the Blink of an Eye* (1995/2001); David Bordwell, *Narration in the Fiction Film* (1985); Bordwell & Thompson, *Film Art* (1979+) | Silman-James Press / Univ. of Wisconsin / McGraw-Hill | `foundational` (metadata/summary) | **Rule of Six** (Emotion 51% > Story 23% > Rhythm 10% > Eye-trace 7% > 2D 5% > 3D 4%); neoformalist *syuzhet* cueing viewer *fabula* construction. |
| **Documentary & Sound** | Bill Nichols, *Introduction to Documentary* (2001+); Michel Chion, *Audio-Vision* (1990/1994) | Indiana Univ. Press / Columbia Univ. Press | `foundational` (metadata/summary) | **6 Documentary Modes** (avoiding pure Expository "Voice of God" reports in favor of observational/reflexive grounding); **Synchresis & Added Value** (sound teaches viewers how to interpret an image). |
| **Narratology & Suspense** | Gérard Genette, *Narrative Discourse* (1972/1980); Meir Sternberg, *Expositional Modes* (1978) & *Universals of Narrative* (*Poetics Today*, 2003); Ely, Frankel & Kamenica, *Suspense and Surprise* | Cornell Univ. Press / *Poetics Today* / *JPE* (2015), [DOI `10.1086/677350`](https://www.journals.uchicago.edu/doi/10.1086/677350) | `foundational` (summary-verified) | **Order / Duration / Frequency / External Focalization** (we see Terra's notes, not Terra's mind); **Suspense** (anticipated belief shift), **Curiosity** (past gap), **Surprise** (retrospective restructuring). |
| **Comics & Non-Combat Structure** | Scott McCloud, *Understanding Comics* (1993); *Kishōtenketsu* (起承転結) in East Asian narrative & level design | HarperPerennial / Game design analyses | `foundational` (summary-verified) | **Closure & Gutter** (reader infers causation across gaps -> juxtaposition is a causal claim!), **Masking Effect** (iconic pixel Morgan over detailed world); *Ki-Shō-Ten-Ketsu* perspective-shift turning points for non-combat `#191` games. |
| **Emergent Game Narrative & Sifting** | Marie-Laure Ryan (2001); Henry Jenkins, *Game Design as Narrative Architecture* (2004); James Ryan, *Curating Simulated Storyworlds*; Kreminski, Wardrip-Fruin & Mateas, *Authoring for Story Sifters* (*Felt* 2019, *Winnow* 2021) | *Game Studies* / *First Person* / Springer (2022), [DOI `10.1007/978-3-031-05214-9_13`](https://doi.org/10.1007/978-3-031-05214-9_13) | `current-sota` (summary-verified) | Distinguishes playing from *tellability*; **story sifting** queries simulation logs for recurring dramatic patterns (repeated failure -> adaptation, deferred payoff, constraint reversal) as the Layer 2 -> Layer 3 bridge. |
| **Broadcast & 2025–2026 Video-AI SOTA** | He, Cohen & Salesin (1996); Kempe-Cook, Sher & Su (2019); *HIVE* (Wang et al., Jul 2025, EMNLP 2025 Industry); *Content-Based Video Narration of Gameplay* (Varghese, Aug 2026); *CineDirector* (Li et al., Dec 2026) | SIGGRAPH / CHI / EMNLP 2025 / arXiv 2025–2026 | `current-sota` (summary-verified) | Esports **play-by-play vs. color commentary** alternation; pixel-only zero-instrumentation gameplay narration; *CineDirector*'s observation-grounded **Narrative Memory** verifying shot outcomes before advancing continuity. |

### Key Cross-Cutting Insights & Anti-Patterns

1. **Juxtaposition Is a Causal Claim (`Kuleshov` + `McCloud`'s Gutter + `P-TRUTH`):** Placing two shots or panels side-by-side causes human viewers to infer causation across the cut/gutter automatically. Just as `verify_radio_edit.py` requires receipts for spoken `MOTIVE_BECAUSE`, visual cuts that imply causation must either carry receipts or be explicitly framed as non-causal (as `b11` already guards its morning flashback).
2. **External Focalization Only (`Genette`):** Keep strict *external focalization* on the AI contestant—show its written plans, queries, and actions, never invented inner emotions or free-indirect mind-reading.
3. **Coordinate Eye, Voice & Cards (`Smith AToCC` + `Mayer` + `Chion`):** Finish one visual animation (e.g., `b06` retreat vectors) before launching a second animated card; never reverse visual card order relative to spoken order (catching `b12`'s visual-note inversion); reserve distinct audio/visual signatures per trust class (`trust-grammar-sheet.md`) so sound reinforces—rather than contradicts—how viewers read a card.
4. **Six Anti-Patterns That Backfire When Copied Mechanically:**
   - *Hero's Journey / Save-the-Cat beat sheets:* force invented mentors/climaxes onto emergent survival runs.
   - *Pure Voice-of-God Expository mode:* turns gameplay into a dry technical report (`b06` abstract history-trim prose vs. `b09`'s concrete returning bandana page).
   - *Internal focalization / anthropomorphizing the model:* fabricates psychology for an LLM contestant.
   - *Rigid Chekhov's-gun obligation:* pressures authors to invent payoffs instead of cutting or cleanly parking unused setups.
   - *Unreceipted montage causation / Freytag climaxes:* fabricates drama the ledger does not attest.
   - *Literary prose density:* reads cleanly on a page (`#1467`) but overloads spoken narration and multimedia working memory (`b02` packing nine summary events into one beat instead of letting turning points play as scenes).

### Minimal Non-Bloated Pipeline Translation (`S-CODE`, `P-GENERALITY`)

| Framework | Editorial Guidance (Script & Direction) | Advisory Pre-Synthesis / Pre-Render Check | Never Hard-Gate |
| --- | --- | --- | --- |
| **Event Indexing** | Keep one situational anchor across cuts or deliberately reorient | Flag simultaneous unexplained shifts in space, time, goal, and gear | Fixed dimension-change cap |
| **AToCC & Chion** | One primary focal target per beat; distinct audio cues per epistemic class | Flag simultaneous independent animations or mismatched trust-class cues | Mandatory shot geometry |
| **Mayer (CTML)** | Spoken narration explains reasoning; visuals carry raw proof & concise labels | Flag verbatim card duplication, spoken-vs-visual order mismatch, developer IDs | Prohibiting captions (accessibility wins) |
| **Cohn (VNG) & Sternberg** | Decide Suspense vs. Curiosity vs. Surprise per reveal; give Establisher & Release | Flag missing orientation before payoff or missing aftermath hold | Mandatory 5-stage beat formula |
| **Story Sifting & *Kishōtenketsu*** | Sift logs for adaptation, deferred payoff, constraint reversal, perspective shifts | Flag unsupported causal juxtapositions or unpaid `payoff_bearing` setups | Mandatory pattern-library match |
| **Broadcast Practice** | Alternate play-by-play action with concise color commentary in lulls | Flag explanation obscuring action or ambiguous multi-model cuts | Fixed pause lengths or tension curves |

### Generalization Across Game Families (`#191`) & Multi-Model Series

| Pattern | Survival (CDDA) | Systemic / Logistics (`#191` Freight Rail / City) | Multi-Model Comparison Series |
| --- | --- | --- | --- |
| **Need before object** | Water constraint makes trunk tablets exciting | District bottleneck makes bypass track exciting | Shared scenario seed creates identical opening constraint |
| **Repeated failure -> adaptation** | Oven cargo won't light -> bare-dirt fire underneath | Junction saturates -> routing/signal redesign | Compare two models' divergent adaptations at the same stall |
| **Perspective twist (*Ten*)** | Empty first trunk despite `93 L` carried -> second trunk | High nominal throughput hides silent backlog | Model A gambles on the coupe while Model B parks it |
| **Honest open thread** | Refugee center parked (`16` reminders) | Expansion stays unfunded | Independent contestant histories, clocks & color badges |

### Critical Evidence Limitation (Honest Boundary)
Empirical film psychology (event segmentation, gaze synchrony, instructional retention) measures **comprehension and orientation**, not **entertainment, humor, or willingness to watch Episode Two**. Every theoretical transfer above remains an editorial hypothesis to be tested against real human viewing reactions at `#1475`'s Stage 3 Owner Video Viewing Gate—never treated as a substitute for human adjudication.
