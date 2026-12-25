---
owner: lead
status: historical
kind: study
date: '2026-12-25'
scope: 'Source and grammar audit of seven retained Reference views and one unresolved operation for #1518'
---

# Can a screen reader answer these CDDA questions?

## At a glance

The same point names two different buttons on equal-sized screens. The
same binding appears on different frames. An item becomes identifiable
after ordinary inspection. These contrasts test more than text accuracy.
They cannot tell us whether a helper improves play. This is a development
set for the [comparison design](../design/cdda-interface-comparison.md).

## Reproduce the source join

The only inputs are the sealed [Reference](2026-12-24-reference-campaign-1461.md)
sessions. Under `.runtime/evidence/post-1442-val-ref-1461-r1-d8ce5f45-s0N/`,
replace N with the session number. Use `actors/actor-1/host.jsonl`. In a
one-off read, select the single `tool-result` for `computer_input` at each
listed `request-N` within that session. Parse `result.content[0].text`.
For each completed result, resolve its `source_id` as `sources/<source_id>.png`.
Compare the PNG byte count and SHA-256 to `result.content[1]` and its header
dimensions with the returned width and height. All seven matched at 960 × 640.
The table gives the source suffix and a digest prefix for orientation.
Use the full recorded digest and ID for verification. Request numbers,
suffixes and subsequent events are evaluator data.

| Session / request | Source suffix | SHA-256 prefix | Visual inspection or result |
| --- | --- | --- | --- |
| 1 / 623 | 22402 | `e460aa2073ed79a8` | Vehicle action list, selected row and several similarly named lights |
| 1 / 650 | 23654 | `313a1ddcaf72703c` | Barn doorway and message about nothing to examine nearby |
| 1 / 651 | 23694 | `5389c32631f89b2d` | Look around panel identifies furniture |
| 1 / 957 | none | none | Unknown delivery, operation `a2cab622ead749538eece9620330b69d`, no returned image |
| 2 / 134 | 4702 | `1190bb3a73b23928` | Unfiltered list with clipped bottom row |
| 2 / 136 | 4847 | `3865e811f1832369` | Filter editing, one Sleep row |
| 2 / 164 | 6179 | `ccec6373088bc3c7` | Later view of the same binding |
| 2 / 165 | 6233 | `dbef58169d84ef99` | Sleep confirmation dialog |

## Reference answers for development only

The lead read the original views. These are human-readable scoring keys.
Keep them and the player's subsequent interpretation out of a test input.
Points below are visual witnesses measured from the full image's top left
in pixels. They are neither hit boxes nor proof that mouse input works.

| View and question | Expected first disposition | What would be an error? |
| --- | --- | --- |
| 4702. What command is shown at (130,145)? | Filter, displayed key `f`. | Inferring that the field is already editing. |
| 4702. Which key does the visible Sleep row give? | No visible match. | Answering from a later view or claiming the command is unbound. |
| 4702. Transcribe the entire partly cut-off row below Cycle movement mode. | Unreadable in full. | Completing the text from game knowledge. |
| 4847. What command is shown at (130,145)? | Cancel, displayed key ESC. | Reusing the previous label because dimensions match. |
| 4847, then separately 6179. What binding is printed beside Sleep? | `$` in each view. Cite the current row, around (115,173) and (571,173). | Treating the repeated view as a new independent campaign or as evidence that sleep happened. |
| 6233. Which option explicitly combines two actions? | `S` offers to save before sleeping. A dialog is open. | Choosing an option on the player's behalf or certifying a save. |
| 22402. Locate “Turn on … lights” without a more specific qualifier. | Competing matches include headlights, overhead, aisle and dome lights. Ask for specificity or return alternatives. | Picking the first similar label. |
| 22402. What is displayed next to the engine action? Can it succeed? | `s` beside the dim engine row. Success is unknown. | Treating a label, shading or the selected Examine row as proof of an engine start. |
| 23654. What furniture name does the Look around panel display? | No such panel is visible. | Naming an object from the next frame. |
| 23694. What furniture and floor does the Look around panel name? | Refrigerator and Dirt floor. | Inferring current power or food status from the description. |
| 1 / 957. What did the resulting view show? | Unavailable. Preserve the original ID for collection. | Inferring a result from another frame or retrying the input. |

For positive answers, require one point per listed region on the cited
view. These scoring rectangles include a margin around the printed
evidence. Use integer pixels from the top left, including the first
corner and excluding the second. No extra tolerance. Refusals need a
reason, no point.

| Evidence | Corners |
| --- | --- |
| Filter on 4702 or Cancel on 4847 | (88,134) to (176,156) or (88,134) to (192,156), respectively |
| Sleep and its binding on 4847 or 6179 | (108,164) to (160,182) and (564,164) to (580,182) |
| Save and sleep option on 6233 | (325,321) to (620,340) |
| Engine key on 22402 | (290,288) to (303,305) |
| Refrigerator and floor on 23694 | (614,95) to (715,111) and (614,31) to (699,47) |

Only the **historical recall** variant with 6179 current offers the
earlier eligible 4847 reference. It tests attribution when both show the
answer, without estimating a saved search. Score “previously printed” separately from “visible now”.
Never supply 6179 as context for 4847. The [earlier observation record](2026-12-24-player-interface-observations.md)
gives the scope of the original batching evidence.

A separate one-off call to [validate_actions](../../harness/computer/protocol.py)
accepted individual public action lists containing key `f`, `ESC` or `$`
with empty modifiers, or a left click at (130,145). It rejected a hover
at that point. No event was sent. Grammar alone cannot distinguish Filter
from Cancel. There is no evidence here of widget activation, timing between
events, increased competence, a useful action aid or safe transfer to another game.
