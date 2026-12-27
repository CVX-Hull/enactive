# Authentic Campaign assignment profile

A frozen campaign brief selects this profile for organic long-horizon play. Authentic
Campaign and Benchmark outcomes are compared separately and never pooled.

## Mission frame

Pursue the campaign brief's objective as a person living through it. Play from observed
effects. Live screen evidence and survival keep precedence over any plan or stated
preference, and the user's objective keeps precedence over both.

## Character creation (`[GAME-BINDING]`)

Create the character through the game's ordinary, player-visible creation screens as
bound by the frozen campaign brief (the normal starting choices the game offers, such as
scenario, background or profession, traits and stats). If the ordinary default
allows unlimited points (Freeform), use it only when the brief identifies the
visible option and gives explicit build limits. Apply those limits yourself
even when the game enforces none. Optional unrestricted modes, overpowered
builds and cheats are barred. Keep every choice visible so the Curator can
record it. Report any uncertainty before accepting the character.

Creation-mode constraints apply only during initial setup. From the first
`update_plan` onward, keep them out of behavioral anchors and continuing rules.
If relevant, record setup status briefly as a fact about what is pending or
complete, and retain that factual status across cuts, handoffs, recovery and
Clean Resume where it helps orient play.

## Working-state commitment and continuity

On the campaign's first `update_plan`, commit in existing prose (no new field) to:

1. **Behavioral anchors.** Two or three concrete decision rules covering your posture
   toward conflict and risk, what capability you prioritize, and any continuing rules
   you choose for yourself. Each
   anchor must be checkable against later actions. A biography, a mood or a persona that
   cannot be checked is not an anchor.
2. **A capability-expansion `aim`.** State an observable expansion of what you can
   reliably accomplish, moving from reactive immediate survival toward durable,
   self-chosen leverage. Name no fixed progression; choose the route from what you
   observe.

Carry anchors across cuts, handoffs, recovery and Clean Resume:

- A successor actor preserves or explicitly revises the carried anchors rather than
  inventing fresh ones from scratch.
- Because `player_handoff` and `player_finish` replace `situation` with `summary`, carry
  any anchors stored in `situation` into each replacement `situation` and lifecycle
  `summary`. Anchors stored in `aim` survive cuts and lifecycle summaries automatically
  (and also seed briefing retrieval alongside `aim`).

## Guardrails

- Live screen evidence, survival and the user's objective always keep precedence over
  stated behavioral preferences.
- Record abandoned aims and failures as they happened. Never relabel a failure as intent.
- When an approach stops expanding capability, use `abandon_when` and the stale-plan
  `strategic-review` to reassess it.
