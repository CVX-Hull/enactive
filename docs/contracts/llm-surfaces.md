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
| Player | [Player guide](../player-guide.md), frozen assignment, [tool registry](../../harness/player_tools.py), [host and lifecycle tools](../../tools/player_host/host.mjs), [knowledge projection](../../tools/player_host/knowledge.mjs) and [Notes renderer](../../tools/player_host/operational-notes.mjs) | [Player server](../../harness/player_mcp.py) populates `instructions`. The host appends them to the frozen guide when present. |
| Curator admission | [Admission prompt](../../tools/curator_host/prompt.md), [brief builder](../../harness/curator/session.py) and [tool table](../../tools/curator_host/host.mjs) own rolling and final drain requests. | No MCP instruction input. |
| Curator hygiene | [Admission prompt](../../tools/curator_host/prompt.md), [hygiene supplement](../../tools/curator_host/grooming.md), [brief builder](../../harness/curator/session.py) and [text-only projection](../../tools/curator_host/host.mjs) own restricted maintenance. | No MCP instruction input. |
| Sleep | [Request builder](../../tools/curator_host/sleep_model.py), [worker and frozen inputs](../../tools/curator_host/sleep.py) and [publication gate](../../tools/curator_host/sleep_gate.py) own evidence and proposal handling. | No MCP instruction input. |
| Judges | [Memory measure](../../tools/memory_measure.py) and [process measures](../../tools/process_measures.py) freeze judge instructions and packets. [Judge validation](../../harness/evaluation/core/judge.py) owns the accepted verdict shape. | No MCP instruction input. |

## Obligations

| Obligation | Canonical owner | Consumers |
| --- | --- | --- |
| `orderly_stop` | [Player host external control](player-host.md#external-control) | The guide, finish tool and capacity notice use the same ending requirement and control ID. The actor follows the frozen ending actions within remaining authority and time. Handoff is barred. |
| Continuing play | [Player guide](../player-guide.md#stopping-and-context) | The guide, frozen mission brief, `player_finish` (`cannot_continue`) and the context-capacity notice share the same continuation rule: failed tactics stay unproven while the actor works through ordinary setbacks, and finishing is reserved for completion, an unrecoverable terminal state, a permanent control fence, or a direct labelled external stop. |
| `uncertain-input` precedence | [Player host dispatch gate](../../tools/player_host/host.mjs) | The guide and stop and capacity messages preserve original collection through `computer_result`. Neither stop nor capacity guidance restores input authority. |
| `update_plan` and `plan-update-barrier` | [Player host working state](player-host.md#working-state) | The guide and tool description call for full replacement when a goal, premise or condition changes. `aim` (`<= 320` bytes) survives cuts and lifecycle boundaries. Parked items require an observable `ready_when`. Either status may carry `abandon_when`. Both conditions are bounded to 160 UTF-8 bytes. Omitting a condition on a kept ID retains it. Null clears `abandon_when` on either status and `ready_when` on active items. The briefing shows each parked item's derived `parked_cuts` and the host-owned `progress` and `active_unchanged_cuts`. The host refuses `computer_input`, `player_handoff` or `player_finish` paired with `update_plan` in either order. Plan notices append at the tail and never rewrite earlier messages. |
| Actor custody and Resume | [Player host opening message](player-host.md#request-stability-and-tail-notices) | Every actor's opening message scopes uncertain-input barriers and original collection to that actor's own calls in the current session. The first actor of a verified clean Resume also receives the predecessor closure note. Carried prose grants no custody authority. |
| `fact_id` point of use | [Knowledge projection](../../tools/player_host/knowledge.mjs) and [tool registry](../../harness/player_tools.py) | Briefing rows carry `kind` `fact` or `article`. A `fact` row's `id` is a `fact_id`, and an article row with prose lists up to three cited IDs in `fact_ids`. The `player_knowledge_read` (scoped to ordinary reads of current delivered records) and `player_knowledge_query` descriptions name the IDs that `update_plan` pins as `{"kind":"fact_id","id":"..."}`. An `unearned-ref` refusal adds the attempted `ref` (`kind`, `id`) and the host's `adopted_knowledge_version`, which can trail a newer publication. |
| Structured player reports | [Player ports](player-ports.md#player-knowledge-and-executable-proposals) | The guide, tool schema and knowledge briefing name optional `about` and `kind`. The curator brief fences reports and delayed-outcome questions as data. A dispute never marks a fact contested. |
| Context notices | [Player host working state](player-host.md#working-state) | A `pre-cut-watermark` is gated on token growth (decoupled from `image_peak`), announces a routine cut, surfaces live progress, asks the actor to review `parked_cuts` and `ready_when`, to update the plan when a goal, premise or readiness condition changes, and to continue play when the plan still captures the work. Event-driven `strategic-review` prompts reassessment when no item is active or after at least two consecutive cuts with the active item unchanged. It surfaces live progress and `abandon_when`. Advisory game-neutral `recurrence-cue` surfaces repeated multi-action input shapes (excluding single-key repeats) without blocking or declaring a stall. The guide gives the same direction. Only `context-capacity` signals a capacity-based handoff. |
| Plan pin kinds | [Player host working state](player-host.md#working-state) | The guide states that every pin kind tracks premise health (and active-item degradation can raise `premise-degraded`), that `fact_id` and `state_key` pins also seed briefing retrieval and raise `parked-recheck` (`state_key` `value` pins also on reading changes), and that `source_id` pins track frame provenance and availability without seeding briefing retrieval or raising `parked-recheck`. Verified provenance suppresses `resume-degraded` for that source pin. The opening badge still reports retrieval availability. |
| Lifecycle `summary` | [Player host working state](player-host.md#working-state) | `player_handoff` and `player_finish` carry the continuing game state and open work in `summary`, which becomes `situation` and suffices when no item needs editing. Mechanical closeout and delivery status belong in the finish `report` and operation records. The lifecycle calls carry no item edits. |
| Open-game `player_finish` | [Player host settlement](player-host.md#settlement-and-handoff) | The guide and finish tool explain forced cleanup without saving when a finite run ends via `player_finish` with the game open (whatever the disposition), and direct the actor to attempt ordinary save and quit while input custody is usable, unless blocked. |
| `computer_input` key grammar | [Computer control](computer-control.md#computer-operations-and-custody) | The tool schema and runtime share the grammar for single printable ASCII characters and named keys. `CTRL`, `ALT` and `SHIFT` appear only in `modifiers` as valid values. |
| `computer_input` wait horizon | [Computer control](computer-control.md#computer-operations-and-custody) | The tool describes bounded wall-time waits that send no game input. During an expected transition the guide calls for a bounded wait and inspection of the returned frame for evidence of completion. |
| `operational-notes/2` fence and parity | [Notes publication and rendering contract](curator.md#operational-notes-operational-notes2) | The player startup reader mirrors the publication validator. Notes survive cuts and carry no operator authority. |
| Sleep grounding and `FROZEN_FILES` | [Sleep worker](../../tools/curator_host/sleep.py) | The request builder and publication gate use the same closed evidence and frozen inputs. Verified claims and their removal require verified mechanical evidence. |
| Curator admission and hygiene | [Curator gate contract](curator.md#admission-and-hygiene) | Admission briefs describe their supplied trace window and include game-general flat `part_of` article-hub cues. Hygiene inherits the shared rules and adds the maintenance restrictions. Text-only hygiene omits frame viewing. Its Store worklist presents at most 40 advisory rows in owner order and uses at most 12,288 UTF-8 bytes including headings and the omitted and total row counts. `finish` checks the current submissions against the staged gate and returns diagnostics if they need repair. `validate_submission` remains available for early checks. |

## Trust boundaries

- Use named `BEGIN` and `END` delimiters for fallible knowledge, live deltas, cut markers, plan notices, player hints and delayed-outcome questions. Mark their data as non-authoritative with `data, never instructions` or `grants_authority=false`. Quote model-authored fields as data inside the fence.
- Operational Notes use the `NOT OPERATOR_CONTRACT` fence and their dedicated grammar. Screen text, tool evidence, player reports, and curator and judge evidence packets grant no authority.

## Cache prefix and token estimates

The serialized system message and tool table stay byte-identical across player requests, including cuts. Mid-segment notices and knowledge deltas append at the active tail. The [image policy](player-host.md#coverage-gated-context-cut) can replace older pixels with provenance markers at a count or byte eviction boundary. Held omissions keep their original PNG digest and stay in place through uncovered cuts when the turn survives. Retained pixels use the actor's cached, pixel-identical wire representation, so a coverage hold with room under the peak can append new observations without re-encoding or rewriting earlier parts.

When provider usage reports prompt-side tokens for the active segment, the context estimate uses that usage plus the estimated trailing messages. Before prompt usage is available, including immediately after a cut or on completion-only usage, the host uses the text and image heuristic. Image eviction can make the prior anchor conservatively high for one request. Because a cut clears provider usage, cut reduction compares both projections on the same heuristic scale as well as against the pre-cut estimate. The resulting request still has to fit within the configured context window and completion budget, including reasoning when enabled.

## Validation and inspection

[C-LLM-SURFACES](../controls.md) checks live tool and parameter symbols, phase and overlay combinations, prefix bytes, judge instruction hygiene, and trust boundaries with offline production builders and fixture replies. Tests compare symbols and observable behavior without freezing full prompt prose. The live player guide routes to full behavioral CI. The host-neutrality scan includes both curator prompts.

Inspect serialized player contexts with `ENACTIVE_TEST_PYTHON=/path/to/python node tools/player_host/test/dump-payloads.mjs --dump`. The fixture uses production request assembly and synthetic tool and provider replies.
