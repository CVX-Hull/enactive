---
owner: maintainer
review_trigger: Changes to this standard, its controls or engineering constraints
status: active
---

# S-WORK Reviewable and proportionate changes

Judge progress by a demonstrable change in what the player or operator can
do. Follow the [owner’s decision](../decisions/owner-decisions.md#outcome-milestones)
and [outcome-focused iterations](../workflows/work-items.md#outcome-focused-iterations).
Keep one integration queue and at most one active product milestone.
[Between demonstrations](../decisions/owner-decisions.md#milestone-continuity),
work can continue directly under a strategic outcome. A milestone can
serve several strategic outcomes. Give it a baseline, an observable improvement,
an effort appetite and a stopping decision. Keep the result stable while adapting
the means. Include research, integration, review, evidence, delivery and cleanup
in that appetite.

Use small, independently useful changes. An experiment can rule out a solution
and a run can expose a failure. Close the corresponding work honestly and
keep the capability gap visible. Neither result earns delivery credit by itself.
Keep safety, quality and evidence requirements intact when reducing scope.

For gameplay, authentic useful development play is the primary behavioral feedback
loop. Use focused offline checks to isolate observed failures and protect changed
boundaries; follow the [gameplay feedback policy](../workflows/development.md#gameplay-as-the-primary-feedback-loop)
instead of adding publication/readiness gates before each ordinary attempt.
At the existing boundary/outcome review, revisit applicable earlier violations
and trace the constraint to its maintained mechanism, regression or explicit
owned evidence gap. Retired gates need a new justified decision before returning;
do not quietly inherit them from old run scripts or chat summaries.
Before assigning implementation, record the outcome and highest changed boundary,
then affected components, interfaces/state/callers, code/tests and operating docs.
Review from that boundary down, using the [risk-based assurance policy](../workflows/review.md#risk-based-assurance).
The existing Issue/PR is sufficient for a contained change; a consequential change
links its brief. This impact record is not a second plan or clause-by-clause matrix.
Each piece of work has one accountable issue, kept current; its fields, stages,
parking, cancellation and where review state lives are in
[work items](../workflows/work-items.md#status-fields-and-dates). Reconcile the Project
when selecting work ([capacity](../workflows/work-items.md#ready-brief-and-execution-capacity)).
At meaningful discussion, research, review and delivery checkpoints, reconcile
actionable findings into the existing Issues/Project. Record an accountable owner,
next action, acceptance and dependencies; disposition duplicates or deferrals.
Update affected principles, standards, controls and authoritative guidance when
the finding changes their meaning or implementation. A chat promise or proposal
is not a delivered control. C-REVIEW checks this reconciliation; no separate action
tracker or automatic semantic-completeness claim is added.
Prospective campaign forecasts include automatic record expansion and storage/
context limits as well as visible input/frame/time allowances. Check rates and
units against real retained counts; packet output bounds do not bound retrieval
work. A contradicted capacity lane needs an owned repair or an explicit incomplete
outcome before admission, rather than a hidden limit increase during play.
Before publishing commits, verify the intended public author/committer identity
and full messages, including co-author trailers. Use explicit repository-local Git
configuration as described in [setup](../setup.md#choose-an-explicit-git-identity);
never substitute an inferred OS account name or local email for the maintainer's
public identity. Review all new commits, not only the eventual squash commit.
Update the issue and Project only after actual validation.
Before a significant change, write a short review brief in its issue or PR covering problem, visible behavior, alternatives, maintenance/reversibility,
evidence/uncertainty and decision needed. Routine fixes need only a cohesive diff
and relevant checks. New boundary/guarantee/dependency changes need design review;
changes to user constraints or substantial new commitments require user input.
Do not invent approval gates for routine authorized work.

At [milestone review](../workflows/review.md#milestone-review-and-controls),
compare the delivered experience to the original promise. Only verified gains
meeting the required criteria count as achieved. Preserve failed attempts and
distinguish a stopped milestone from a delivered one. Use the development-first
checkpoint table for proportionate review and avoid indefinite polish.

[Standards index](../engineering.md).
