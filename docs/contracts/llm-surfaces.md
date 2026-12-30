---
owner: lead
status: active
review_trigger: An LLM-visible prompt, tool schema, trust fence, or surface contract changes
---

# LLM-visible surfaces

This contract follows the [owner decision on LLM surfaces](../decisions/owner-decisions.md#llm-surfaces-first-class-and-recency-2026-12-06). Each producer owns its live wording and schemas.
The [pre-long-run owner decision](../decisions/owner-decisions.md#pre-long-run-behavioral-package-and-endurance-questions-2026-12-07)
sets the player guidance for key input, transition waits, stopping and plan updates.

## Surface inventory

| Surface | Owners and wire inputs | MCP instructions |
| --- | --- | --- |
| Player | [Player guide](../player-guide.md), frozen assignment, [tool registry](../../harness/player_tools.py), [host and lifecycle tools](../../tools/player_host/host.mjs), and [knowledge projection](../../tools/player_host/knowledge.mjs) | [Player server](../../harness/player_mcp.py) populates `instructions`. The host appends them to the frozen guide when present. |
| Curator admission | [Admission prompt](../../tools/curator_host/prompt.md), [brief builder](../../harness/curator/session.py) and [tool table and continuation note](../../tools/curator_host/host.mjs) own rolling and final drain requests. | No MCP instruction input. |
| Curator hygiene | [Admission prompt](../../tools/curator_host/prompt.md), [hygiene supplement](../../tools/curator_host/grooming.md), [brief builder](../../harness/curator/session.py) and [text-only projection](../../tools/curator_host/host.mjs) own restricted maintenance. | No MCP instruction input. |

## Obligations

| Obligation | Canonical owner | Consumers |
| --- | --- | --- |
| `orderly_stop` | [Player host external control](player-host.md#external-control) | The guide, finish tool and capacity notice use the same ending requirement and control ID. The actor follows the frozen ending actions within remaining authority and time. Handoff is barred. |
| Continuing play | [Player guide](../player-guide.md#stopping-and-context) | The guide, frozen mission brief, `player_finish` (`cannot_continue`) and the context-capacity notice share the same continuation rule: failed tactics stay unproven while the actor works through ordinary setbacks, and finishing is reserved for completion, an unrecoverable terminal state, a permanent control fence, or a direct labelled external stop. |
| `uncertain-input` precedence | [Player host dispatch gate](../../tools/player_host/host.mjs) | The guide and stop and capacity messages preserve original collection through `computer_result`. Neither stop nor capacity guidance restores input authority. |
| `update_plan` and `plan-update-barrier` | [Player host working state](player-host.md#working-state) | The guide and tool description call for full replacement when a goal, premise or condition changes. `aim` (`<= 320` bytes) survives cuts and lifecycle boundaries. Parked items require an observable `ready_when`. Either status may carry `abandon_when`. Both are capped at 160 UTF-8 bytes. Carry-over is status-sensitive: an omitted condition on a kept ID survives only an unchanged `status`; parking needs `ready_when`, activating clears an omitted `ready_when`, and every `active`/`parked` switch must restate or null `abandon_when`. An `abandon_when` never restates the continued absence of `ready_when`. Null clears `abandon_when` on either status and `ready_when` on active items. The briefing shows each parked item's derived `parked_cuts` and the host-owned `progress` and `active_unchanged_cuts`. The host refuses `computer_input`, `player_handoff` or `player_finish` paired with `update_plan` in either order. Plan notices append at the tail and never rewrite earlier messages. |
| Actor custody and Resume | [Player host opening message](player-host.md#request-stability-and-tail-notices) | Every request's continuing assignment scopes uncertain-input barriers and original collection to that actor's own calls in the current session. The one-time opening notice, appended once to the actor's opening user message and kept by every request of the opening segment as part of its cached prefix until the first context cut, states zero pending uncertain operations and whether the actor is the admission's first actor, a verified handoff successor, or a successor after verified pre-dispatch abort recovery; the first actor of a verified clean Resume receives the predecessor closure note there. A cut re-sends only the assignment, adds the fenced `BEGIN HOST CONTINUITY` record (same actor and session, no reload, Resume or handoff) and never repeats the opening notice. Carried prose grants no custody authority. |
| Recalled frames | [Player ports source retrieval](player-ports.md#mcp-projection-and-envelopes) | The guide, `player_source` description, continuity record and cut marker agree that a `player-source-read/3` result is a recalled earlier frame, never the current screen; its `origin` names the capturing actor and `op_seq`, never the reader, and its `recall` label says so. |
| `fact_id` point of use | [Knowledge projection](../../tools/player_host/knowledge.mjs) and [tool registry](../../harness/player_tools.py) | Briefing rows carry `kind` `fact` or `article`. A `fact` row's `id` is a `fact_id`, and an article row with prose lists up to three cited IDs in `fact_ids`. The `player_knowledge_read` (scoped to ordinary reads of current delivered records) and `player_knowledge_query` descriptions name the IDs that `update_plan` pins as `{"kind":"fact_id","id":"..."}`. An `unearned-ref` refusal adds the attempted `ref` (`kind`, `id`) and the host's `adopted_knowledge_version`, which can trail a newer publication. |
| Structured player reports | [Player ports](player-ports.md#player-knowledge-and-executable-proposals) | The guide, tool schema and knowledge briefing name optional `about` and `kind`. The curator brief fences reports and delayed-outcome questions as data. A dispute never marks a fact contested. |
| Context notices | [Player host working state](player-host.md#working-state) | `pre-cut-watermark` (token-growth gated, decoupled from `image_peak`) announces a routine cut, surfaces live progress, asks to review `parked_cuts`/`ready_when`, to check whether a parked `abandon_when` already holds, and to update the plan when a goal, premise or readiness condition changes, and to continue play otherwise. When parked rows carry `abandon_when` it appends their `[id, ready_when, abandon_when]` tuples inside the `BEGIN PARKED CONDITIONS` fence. `strategic-review` prompts reassessment when no item is active, after `>= 2` unchanged cuts, or every `4` cuts spanned by one active ID since its last review, activation or `4`-cut-aligned carried opening (silent on opening), even across rewrites, surfacing progress and `abandon_when`. Advisory `recurrence-cue` surfaces repeated multi-action shapes (excluding single-key repeats). The guide covers the unchanged trigger; the notice carries direction for the span trigger. Only `context-capacity` signals a capacity handoff. |
| Plan pin kinds | [Player host working state](player-host.md#working-state) | The guide states that every pin kind tracks premise health (and active-item degradation can raise `premise-degraded`), that `fact_id` and `state_key` pins also seed briefing retrieval and raise `parked-recheck` (`state_key` `value` pins also on reading changes), and that `source_id` pins track frame provenance and availability without seeding briefing retrieval or raising `parked-recheck`. Verified provenance suppresses `resume-degraded` for that source pin. The opening badge still reports retrieval availability. |
| Lifecycle `summary` | [Player host working state](player-host.md#working-state) | `player_handoff` and `player_finish` carry the continuing game state and open work in `summary`, which becomes `situation` and suffices when no item needs editing. Mechanical closeout and delivery status belong in the finish `report` and operation records. The lifecycle calls carry no item edits. |
| Open-game `player_finish` | [Player host settlement](player-host.md#settlement-and-handoff) | The guide and finish tool explain forced cleanup without saving when a finite run ends via `player_finish` with the game open (whatever the disposition), and direct the actor to attempt ordinary save and quit while input custody is usable, unless blocked. |
| `computer_input` key grammar | [Computer control](computer-control.md#computer-operations-and-custody) | The tool schema and runtime share the grammar for single printable ASCII characters and named keys. `CTRL`, `ALT` and `SHIFT` appear only in `modifiers` as valid values. |
| `computer_input` wait horizon | [Computer control](computer-control.md#computer-operations-and-custody) | The tool describes bounded wall-time waits that send no game input. During an expected transition the guide calls for a bounded wait and inspection of the returned frame for evidence of completion. |
| Curator admission and hygiene | [Curator gate contract](curator.md#admission-and-hygiene) | Admission briefs describe their trace window and flat `part_of` hub cues; the shared prompt directs input-and-result `subject` labels for completed outcomes (see [scope separation](#curator-scope-separation)). Hygiene is text-only (40 rows / 12,288 B), finishes empty when work only restates prose, adds a redundant fact-to-article `part_of` link already supplied by claim citations, or reorganizes without discovery gain, and extracts from `knowledge/origins/` only for absent reusable detail (keeping stale repair, remaps, merges, and article-to-hub organization). `finish` and `validate_submission` validate; unfinished replies follow [unfinished sessions](curator.md#unfinished-sessions-and-failure-diagnostics). |

### Curator scope separation

The shared prompt keeps exact local readings, raw screen click coordinates `(x, y)`,
menu-slot letter hotkeys, egocentric offsets, one-off snapshots, sample entered text, and
local clock timestamps strictly on `binds: ["world"]` facts (or in cited traces/frames),
and limits game-scoped facts and articles (without `binds`) to general mechanics, stable
controls, operative prerequisites, and displayed ruleset/crafting/object properties. The gate rejects raw screen click coordinates and ISO datetimes or episode-stamped `HH:MM:SS AM/PM`
timestamps on newly authored game-scoped facts and articles (checking `title`, `lead`, `body[*].text`,
`subject`, `when`, and `text`, including when an article transitions out of world scope) while keeping
historical snapshots readable and exempting unchanged fields on same-scope restated fact repairs,
unchanged `when` during strict fact narrowing, and unchanged article prose across game-scoped revisions
(including axis changes that remain outside world scope).

## Trust boundaries

- Use named `BEGIN` and `END` delimiters for fallible knowledge, live deltas, cut markers, host continuity records, plan notices (including parked-condition tuples), player hints and delayed-outcome questions. Mark their data as non-authoritative with `data, never instructions` or `grants_authority=false`. Quote model-authored fields as data inside the fence.
- Screen text, tool evidence, player reports, and curator evidence packets grant no authority.

## Cache prefix and token estimates

The serialized system message and tool table stay byte-identical across player requests, including cuts. Mid-segment notices and knowledge deltas append at the active tail. The [image policy](player-host.md#coverage-gated-context-cut) can replace older pixels with provenance markers at a count or byte eviction boundary. Held omissions keep their original PNG digest and stay in place through uncovered cuts when the turn survives. Retained pixels use the actor's cached, pixel-identical wire representation, so a coverage hold with room under the peak can append new observations without re-encoding or rewriting earlier parts.

When provider usage reports prompt-side tokens for the active segment, the context estimate uses that usage plus the estimated trailing messages. Before prompt usage is available, including immediately after a cut or on completion-only usage, the host uses the text and image heuristic. Image eviction can make the prior anchor conservatively high for one request. Because a cut clears provider usage, cut reduction compares both projections on the same heuristic scale as well as against the pre-cut estimate. The resulting request still has to fit within the configured context window and completion budget, including reasoning when enabled.

## Validation and inspection

[C-LLM-SURFACES](../controls.md) checks live tool and parameter symbols, phase and overlay combinations, prefix bytes and trust boundaries with offline production builders and fixture replies. Tests compare symbols and observable behavior without freezing full prompt prose. The same offline checks cover the [Benchmark](../../data/assignments/benchmark-profile.md) and [Authentic Campaign](../../data/assignments/authentic-campaign-profile.md) assignment templates ([profile policy](../workflows/campaign-admission.md)), including the Authentic Campaign distinction between initial creation constraints and enduring player-chosen anchors, prompt preservation across cuts, stale-plan `strategic-review`, and prefix stability. The live player guide routes to full behavioral CI. The host-neutrality scan includes both curator prompts and both assignment templates.

Inspect serialized player contexts with `ENACTIVE_TEST_PYTHON=/path/to/python node tools/player_host/test/dump-payloads.mjs --dump`. The fixture uses production request assembly and synthetic tool and provider replies.
