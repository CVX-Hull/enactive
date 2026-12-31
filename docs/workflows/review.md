---
owner: lead
review_trigger: Changes to this delivery decision, ownership or review policy
status: active
---

# Review by decision and risk

Name the decision and uncertainty a review should resolve, then choose the smallest
useful set of perspectives and an inspectable artifact. A review should enable the
next safe experiment or expose a concrete blocker. Do not ask every role to review
every change, require consensus, or repeat a full review of unchanged material.

On a consequential contract, assertion or evidence-boundary change, follow the
[responsibility assurance map](../architecture.md#responsibility-assurance) through
the affected producer/consumer components. Check the actual representative
assertions and their limits; update those associations or identify an owned gap.
Native pytest registration checks metadata, not semantic fit. This is part of the
existing scoped review, not another approval stage or authority to reduce CI.

| Trigger / artifact | Useful review and timing |
| --- | --- |
| Small mapping/bug fix with unchanged boundaries | Lead inspection and relevant regressions; native qualification as applicable. Include it in coherent integration review; no automatic product/architecture swarm before development. |
| New input/ownership/persistence/schema/learning boundary | Independent architecture/risk review of the brief and alternatives before implementation commitment ([design discovery workflow](design-discovery.md)). Reversible isolated probes may inform that design within their declared controls. |
| New player capability or observer workflow | Product/player or observer perspective on goals, acceptance and a working flow, diagram or prototype. Validate actual usability later; an agent persona is not a real user study. |
| New memory/adaptation policy or consequential literature claim | Research/evidence perspective checks prior documents, primary support, transfer limits, conflicts and functional-versus-efficacy claims. No fresh full survey for each leaf fix. |
| Permissions, external access or isolation change | Focused security/operations review at that boundary. This is not gameplay strategy review or a critic/approval per key. |
| Integrated acceptance/publication | Independent outcome/evidence and maintainability review against original requirements, source/configuration and failure/unknown receipts. Appropriate protected CI profiles and required outcome evidence remain. |

A pull request that changes only the [owner decision log](../decisions/owner-decisions.md)
gets at most one independent review, a
clean-context one, and no further review from a second model family. Where a document
change gets its one independent review, that review may come from a second model
family in place of one from the lead's own. It is still the one clean-context review
(R-CONTROL-BLOAT). Cap docs-only reviews at 1–2 rounds: resolve factual errors in the
first round and escalate only genuine ambiguity instead of chasing prose polish. See the
decisions on the
[decision-log review limit](../decisions/owner-decisions.md#one-review-for-log-or-current-work),
[second-family document review](../decisions/owner-decisions.md#independent-document-review-may-use-second-family)
and [Milestone `#19` ceremony streamlining](../decisions/owner-decisions.md#milestone-19-governance-bridge-challenger-uptake-7day-2026-12-30).
Other changes get the review this page selects.

For maintainer-facing design review, lead with the user outcome, a small boundary
diagram when useful, important alternatives/tradeoffs, open decisions and evidence
limits. Link implementation detail rather than requiring the user to audit it.
Review the actual working flow again at integration when implementation reveals
new information; the earlier design review is not a promise that the design is right.

For consequential work, two or three clean-context reviewers may work in parallel
on distinct questions, such as product outcome, player/observer experience and
architecture/research. Use the named reviewer role with an explicit lens, source
paths, decisions already made, user constraints and acceptance questions. These
are proxy perspectives, not delegated product authority. The lead owns decisions
and verifies findings against evidence; the user decides actual product tradeoffs
when needed. Avoid identical prompts or a committee of overlapping approvals.

Each selected review uses a brief built from the
[brief template](../standards/agents.md#brief-template) that names relevant neighboring
consumers and one falsifiable cross-component question alongside the diff, without adding
extra review rounds or CI jobs.

Report concrete findings with source, impact, uncertainty and what would resolve
them. Adjudicate material findings before the affected commitment; track other
owned work without blocking unrelated exploration. Re-review changed boundaries
or new contrary evidence, not the entire project after each edit. Stop reviewing
when evidence is adequate for the next stage and material findings are resolved;
unresolved required checks remain explicit blockers, never a green badge.

Record the selection in the existing issue or pull request. For each review, record who
reviewed: the reviewer's coding agent, model and effort, or that a person did. Verify
that the pull request carries a complete `Models:` line attributing the lead and each
delegate. For each finding, record whether it is confirmed or rejected and its disposition: what was done
about it, or why it was rejected. The lead may review a tightly coupled change itself when delegating would
add little; independent acceptance remains separate.

**Controls and names.** Review rejects a new or widened control (a test, check,
guard, gate or procedure step) whose change does not name the
[risk](../risks.md) it serves, how it reduces that risk and what it costs
([control rule](../standards/authority.md#control-review)). It also rejects a name
that does not say what the thing is ([names](../standards/documentation.md#names)).

**Documents.** Review walks the seven steps of
[before writing or changing a document](../documentation.md#before-writing-or-changing-a-document)
for each changed page. In particular it rejects a current page that narrates how
something came to be instead of stating what is true, a dated record for a change whose
only evidence is its diff, an owner decision that has no row in the
[owner decision log](../decisions/owner-decisions.md), an issue description that was
appended to, and a settled design note or research page left current.

## Risk-based assurance

The lead selects the required assurance when scoping the issue, based on impact,
uncertainty, reversibility and dependency reach. Review the highest changed
architectural responsibility first, then the affected component/internal design,
contracts/state/callers and implementation. Unchanged ancestors need an impact
statement and link, not serial approvals. A change can touch several branches.
The same approach applies to workflow, documentation and controls themselves.

| Change or claim | Minimum relevant feedback | Review / expensive evidence trigger |
| --- | --- | --- |
| Editorial: correct text or links without behavior/requirement change | Document/metadata/link checks and diff inspection; preview changed visuals on GitHub | Lead checks meaning; no game/native build or full behavioral rerun solely for wording |
| Contained: behavior change within understood existing boundaries | Fast checks and focused positive/negative behavioral cases | Lead reviews implementation against design; consolidate independent review at the coherent integration checkpoint |
| Boundary: change ownership, input, persistence/schema, permission, dependency or native contract | Brief/alternatives, focused independent architecture/risk review before commitment; affected failure cases and coordinated migration | Review changed contracts against callers; matching native build/affected qualification when native support is claimed; security/product/research lens only when relevant |
| Outcome: integration, release, new support, performance or learning claim | Independently assessed outcome/evidence against original acceptance | Appropriate exact protected CI profile, full regression for broad source changes before merge, applicable native/usability/held-out lanes and unresolved finding dispositions; merge alone is insufficient |

Choose checks that could detect a plausible consequential error; state unrun lanes
and why they are inapplicable or pending. A high-consequence boundary is not made
low risk by a small diff. Passing fixtures do not replace actual required native
evidence, and an unexplained red check is not waived by a cheaper green one.
Authority/Pause/identity/delivery/migration/cleanup failures block affected inputs.
The required `controller` check and branch protection remain unchanged; the
[profile policy](ci-profiles.md#protected-ci-profiles) selects the executed portable scope.
Only the full profile establishes a full portable regression pass.

Use a larger **coherent outcome** with small inspectable implementation steps and
cheap feedback throughout. Integrate related components and pay for broad checks
when they answer a meaningful integration question. Do not batch unrelated work
into an unreviewable release or defer boundary review until after implementation.
Split a slice when uncertainty prevents focused tests/review, coordination exceeds
its benefit or the candidate cannot be understood as one outcome. Agile/Lean
feedback and limited WIP inform this policy; sprint rituals, fixed batch sizes and
more agents are not requirements. The [research basis](../research-engineering.md#recursive-architecture-and-assurance--2026-10-24)
distinguishes external guidance from this project's judgment.

**Real-run browser review.** Changes to `web/` layout or interaction or to
`harness/viewer/` UI payloads may receive one optional, scoped sweep by a browser
reviewer to catch real-data regressions that compact synthetic fixtures miss
(such as media containment or cropping on full-size frames, badge overlaps,
multi-admission payload aliasing, dense or degraded header clipping, horizontal
overflow, keyboard/Escape/focus-return leaks, console warnings, and unexpected
HTTP failures; `R-REGRESSION`). Default to compatible sealed admissions with real
frames and representative later-admission and curator records via the
[recorded browser entry](../operations/start-observe.md#recorded-browser-entry);
inspect an already-running supervised view only for live-only behavior (such as
freshness and frame handover), using GET-only inspection without activating Pause.
Within one scoped sweep (~5–10 minutes of browser time once data is mounted),
sample representative desktop and mobile viewports—including both sides of each
changed breakpoint—light and dark themes, and both dense and degraded header
states. Fix confirmed issues and promote each distinct missed failure mode into a
deterministic browser or API regression test. If you made fixes, recheck only the
fixed views once (leaving unresolved findings visible after that second pass), and
record the candidate revision and inspected admissions in the pull request. This
is optional guidance under [C-REVIEW](../controls.md), not a mandatory CI gate
(`R-CONTROL-BLOAT`; [owner activation](../decisions/owner-decisions-archive.md#activate-post-1060-zero-dollar-workstreams)).

## Milestone review and controls

Use the existing outcome review. Show the original baseline beside what the
user can now see or do under comparable conditions. State the size of the
gain, its cost in occupied time and authorized resources, remaining limitations
and whether the result justified the investment. Keep unknowns and adverse
results visible. Explain what will change next.

The lead verifies the integrated result and required evidence against the
milestone description. Mark **achieved** only when the core demonstration and
all required lanes pass. Otherwise keep it **open** while a feasible path
remains within the appetite. At the stop, record **stopped** and the reason,
including partial delivery or insufficient evidence. Reconcile unfinished
leaves and their triggers before closing a stopped milestone. Keep its original
target visible. A closed milestone or a full GitHub progress bar alone says
nothing about achievement.

State the verdict in the milestone description and link the evidence in the
Project update. Use existing issue time entries and review evidence. This
application of C-REVIEW limits false claims without a second report or gate.

The [controls page](../controls.md) states each control's risk, cost and limits, and
the [control rule](../standards/authority.md#control-review) says when one is
reconsidered. Main's protection is C-RELEASE on that page. Agent review is evidence
for the lead's adjudication; it is never reported as a human approval.

[Workflow index](../project-management.md).
