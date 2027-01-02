---
owner: lead
status: active
review_trigger: Launcher, provider delegation, permission or actor-custody changes
---

# Gameplay permissions and player ownership

Routine admitted gameplay uses the [player host and route](operations/player-host.md)
frozen in the package. The owner's standing permission covers gameplay API spending
within the approved scope, sending player-visible observations and mission context to
the selected provider, and applicable source, evidence and tracker publication to
GitHub. That permission covers basic actions and clean actor succession within the
original limits. Input custody and permanent Pause follow the
[computer-control contract](contracts/computer-control.md#computer-operations-and-custody).

The owner also allows bounded endpoint tests with selected retained gameplay images,
the current player guide and tool declarations. Freeze destinations, context and
finite allowances before testing. Run eligibility probes without game tools and
record refusals and missing usage. The [episode review permission](#episode-review)
covers edited media. Keep unrelated engineering and personal data out of these tests.

## Finite gameplay budget delegation

The owner manages the account balance, auto-recharge and
[provider key credit limit](decisions/owner-decisions.md#key-credit-limit-is-the-overall-cap).
That external hard cap grants no study funding. The owner approves the
study scope and its total dollar allowance (the study envelope).
Unused funds expire when that scope ends. Under the
[standing `$200` cumulative spend authorization](decisions/owner-decisions.md#standing-200-cumulative-spend-authorization-2026-12-29)
(starting 29 December 2026, after `#1695`),
the lead may fund authorized probes, screens, and bounded campaigns ([Milestone `#17`](decisions/owner-decisions-archive.md#milestone-17-willowdale-7day-and-player-host-deps-2026-12-30), [Milestone `#18`](decisions/owner-decisions-archive.md#milestone-18-transfer-feasibility-and-40h-review-2026-12-30), and [Milestone `#19`](decisions/owner-decisions-archive.md#milestone-19-governance-bridge-challenger-uptake-7day-2026-12-30) are archived; [Milestone `#20`](decisions/owner-decisions.md#next-40h-allocation-milestone-20-video-memory-openttd-2026-12-31) is closed; [Milestone `#21`](decisions/owner-decisions.md#milestone-21-dual-track-wave-and-broad-screen-2027-01-01) ran inside the remaining `1,595 m` of the `#1748` 40-hour cycle with up to `$5.00` settled offline challenger screening authorized. Cumulative gameplay/replay spend after Milestone `#19` was `$80.060789930 / $200.00`, after Milestone `#20` (`#1751` `$1.2972775`, `$0.00` gameplay/replay spend on `#1748`/`#1499`/`#1749`/`#1750`/`#1752`) was `$81.358067430 / $200.00`, and after `#1776` (`$0.664229228` across four live offline challenger screens, `$0.00` gameplay/replay spend on `#1775`/`#1777`/`#1771`) is **`$82.022296658 / $200.00`** (`$117.977703342` remaining, `$0.00` broker exposure). The separate one-time `#1749` video-generation comparisons — `$27.51123` provider-reported across `44` completed clips, `$13.98` estimated across `20` completed clips, and `3` unresolved `IN_QUEUE` submissions carrying `$0.78` in estimates with unknown final status and charges — sit outside this `$200.00` gameplay/replay ceiling per [owner decision](decisions/owner-decisions.md#video-generation-spend-outside-gameplay-cap-2027-01-01)) without per-step spending re-approval while cumulative gameplay/replay spend from that 29 December authorization stays strictly below `$200`
(keeping per-run broker envelopes, `C-SPEND` holds, `C-STUDY` stop rules, and honest ledger accounting intact).

For campaigns the [rolling-pool decision](decisions/owner-decisions.md#continuous-play-boundary-contracts-1193-2026-12-05)
clarifies how the earlier [run limit](decisions/owner-decisions.md#run-limit-uses-provider-reported-cost)
applies. Each approved start begins a lineage with a finite limit within the
study allowance. The opening admission and any authorized clean Resumes
share that lineage's rolling envelope. Each run has a frozen package that
references the limit without receiving a separate allocation.
The lead checks the scope and
[frozen authorization](operations/campaign-run.md#spend-envelope) at each admission.
A balance left on one start does not authorize another start or a retry.

**[Best-effort cost reporting](decisions/owner-decisions.md#best-effort-cost-reporting).**
For all inference, accept the charges returned with requests. Report their
subtotal and count attempts without a usable charge as unknown. Stop there.
Do not query generation records, account usage or invoices, request a
before-and-after balance comparison, or reconstruct charges from tokens. Leave billing
to the owner. Reconcile local receipts and holds across lanes. Keep estimates
and reserves separate from reported cost. Apply the frozen price coverage,
limits and stop rules even when the total is unknown.

**Actual-spend admission.** Within the approved scope, the lead may admit runs
[without separate approval](decisions/owner-decisions.md#lead-admits-runs-within-study-envelope)
only while the study's actual provider subtotal plus twice its largest admission
so far fits the study allowance. The [campaign procedure](operations/campaign-run.md#start-and-close)
distinguishes strict receipt accounting from conservative continuation, which
also accounts for all lanes, unresolved exposure and the remaining finish-up
reserve. A failed admission check stops further admissions. At the envelope
limit the lead stops and asks the owner. Any change of scope or limit needs
owner approval.

**Real-model checks before merge.** A change to how a model is prompted or how its reply
is parsed may spend up to \$1 of provider credit before merge without a separate
approval ([owner decision](decisions/owner-decisions.md#one-dollar-for-prompt-and-parser-checks)). On routes whose worst-case full-context hold fits within \$1, the lead may run a
short campaign package on the pinned route with its
[broker authorization](operations/campaign-run.md#spend-authorization) covering
the check within that \$1, including the reserve and in-flight exposure. On statically bounded routes whose single-request full-context hold exceeds \$1 (for example the frozen player route's `\$2.74788` hold, which supervised preflight enforces as the minimum `finish_reserve_usd`), use an offline/endpoint replay or a bounded-prompt-ceiling check so the check stays strictly inside the \$1 authority.
The lead records the check in the pull request. The spend counts against the key's
credit limit and opens no study envelope. Anything larger is asked with its price.

See the [in-force owner decisions](decisions/owner-decisions.md#in-force) for
specific spending approvals and their conditions. Record other spend outside a
study in the dated record for that work.

## Episode review

Under the [owner’s delegation](decisions/owner-decisions.md#episode-review-discretion-2027-01-01),
the lead chooses the review service and sends finished project cuts,
narration, excerpts, smaller copies and calibration media to existing
hosted reviewers within available included quota. Exercise that discretion
without asking again for each file, format, model, review or repeat.
Record the destination, material, quota and outcome with the review.
Raw campaign archives, unrelated data, publication, new accounts and paid
overages stay outside this permission.

## Project speech

Under the [standing speech decision](decisions/owner-decisions.md#project-speech-quota-2027-01-01),
the lead may synthesize and revise project speech with the configured speech synthesis service at their
discretion while it fits within the available quota. Check remaining capacity
for admission and record the scope and actual submissions with the work.
Send only the intended lines and synthesis settings. No separate character
approval is needed. Stop before overage if capacity runs out or cannot be
established. Paid top-ups, subscription changes and unrelated exports remain
outside this permission. This is separate from gameplay spending.

## Engineering decision and merge delegation

The lead may design within the charter, [delegate under S-AGENT](standards/agents.md),
create branches, commit, open pull requests and merge without routine owner approval.
Merge only the commit named in review, once
[formal acceptance](workflows/development.md#development-first-delivery) holds,
including a passed required [`controller` check](workflows/ci-profiles.md#jobs-of-the-check).
When only that check is pending, the lead may queue
`gh pr merge --auto --squash --match-head-commit SHA` using the commit named in review.
Once the required check passes, the pinned REST squash merge in the
[merge and wait procedure](workflows/development.md#minimum-checks-and-escalation)
is an equivalent option under the
[GitHub REST decision](decisions/owner-decisions.md#github-rest-always-an-option).
Follow the [merge and wait procedure](workflows/development.md#minimum-checks-and-escalation)
and the [host's CI wait instructions](operations/coding-agents.md#waiting-on-ci).
Agent review is evidence, not human approval; say so in the pull request rather
than waiting for one.

Escalate to the owner only for exceptional situations:

- Irreversible or destructive actions beyond normal history: force-push or deletion
  on `main`, rewriting published history, or deleting retained evidence, saves or
  user data.
- Changes to repository protection, access, secrets or credentials, or new external
  accounts and services.
- Spending or data export beyond the standing permissions and applicable owner decisions.
- A suspected vulnerability, or a licensing or legal question.
- A change to the charter's purpose, to this delegation or to other owner-held authority.
- A failed required check or unresolved review disagreement that could only proceed
  by being waived rather than fixed.

### Requesting owner approval

Ask only when an owner decision is required. Put the exact decision and the
rule that requires it up front. Give the viable options, their tradeoffs and a
recommendation with its reason. Use plain language. If a project term is needed,
define it in the request, even if it appeared earlier in the discussion.

Give a concrete example of what the options would do differently. State what
agreement authorizes, the maximum cost (including $0), any relevant stop condition,
and how a positive, negative or inconclusive result would affect the next decision.
Distinguish agreement on a design from permission to implement or run it when
those are separate decisions.

For example, an owner-held measurement decision could be phrased this way.

> Should we check for an injury in the first screenshot or anywhere in the
> episode? This changes the predicate, meaning the claim we check against the
> recorded screenshots. I recommend the first screenshot if the purpose is to
> see whether two models can apply the same rule to the same image. An injury
> that appears halfway through would only count under the whole-episode rule,
> where missing frames can leave the answer unknown. Agreement settles the
> wording at $0. A paid replay is a separate decision.

Ask once per decision and continue independent authorized work. Put every
approval request through the host's structured question tool where the host has
one, not only in prose, with the recommended option first
([coding-agent hosts](operations/coding-agents.md#owner-approvals) names the tool per
host). Record the agreement and its scope as a row in the
[owner decision log](decisions/owner-decisions.md), and note it on the owning issue or
pull request. Respect host or tool
permission refusals and report the exact action and stated reason.

## Dedicated gameplay context

The deciding actor gets the [player guide](player-guide.md), frozen task context
and current tools. Its authority is limited to player-visible observations and
actor tools: no engineering source, hidden game state, raw credentials, shell,
arbitrary process tools or save editing. The [player host procedure](operations/player-host.md) owns context
and credential isolation.

### Preflight for every campaign

Before real input, follow the [campaign procedure](operations/campaign-run.md#frozen-data)
and resolve any permission refusal. [S-AGENT](standards/agents.md#delegated-campaign-operation)
governs who may operate the run and who retains authority.

### Scoped verification

Use the relevant evidence lane under the [testing guide](testing.md) and retain
failed observations and unknown causes in the [dated records](acceptance/index.md).

### Constructing player requests

Use the explicit per-actor tool profile and follow the
[custody contract](contracts/computer-control.md#computer-operations-and-custody)
for requests, unknown delivery and handoff.
