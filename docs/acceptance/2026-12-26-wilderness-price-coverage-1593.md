---
owner: lead
status: historical
kind: measurement
date: '2026-12-26'
scope: 'Public rate verification, offline hold replay and conditional finish capacity for one proposed start (#1593)'
---

# What can the finish reserve cover?

## At a glance

**Hold #1589.** The public rates cover the selected routes under the
assumptions below. The account's eligible routes remain unverified.
The [$0 decision](../decisions/owner-decisions-archive.md#check-wilderness-price-coverage)
covers no account access, live freeze, gameplay, spend or repeat.
Gameplay and funding each require explicit owner approval.

Keep the [one-start proposal](../design/multi-day-progress.md) at $40.
Protect **$9** for finishing, require **$6** remaining at Resume and
request finish-up at **$14** committed per sitting. One player hold
can occupy $2.74788. A missing charge can keep that amount committed.
The original $3 could then prevent the very next request. Two ordinary
overlapping holds could trigger the original $11 stop around minute 80
at the previous pace. A clean close and a second sitting remain conditional.

## Public prices and limits

On 26 December at 19:06 UTC an unauthenticated GET of the
[OpenRouter endpoint listing](https://openrouter.ai/api/v1/models/openai/gpt-6.1-terra/endpoints)
returned HTTP 200. Read `data.endpoints[]` for `openai/gpt-6.1-terra`.
Multiply `pricing` and each `overrides[]` entry by one million for
the four token fields. The only override starts at **272,000 prompt
tokens inclusive**. Values in dollars per million tokens are in input,
output, cache read, cache write order.

| Eligible public endpoint | Below 272,000 | From 272,000 |
| --- | --- | --- |
| `openai`, `azure` standard | 1 / 5 / 0.05 / 1.25 | 2 / 7.50 / 0.10 / 2.50 |
| `openai/flex` | 0.50 / 2.50 / 0.025 / 0.625 | 1 / 3.75 / 0.05 / 1.25 |

All three advertised 1,050,000 context, 922,000 max prompt and 128,000
max completion. Decimal comparison matched the [tracked standard rates](../../data/curator/openrouter-prices-2026-11-08.json)
and half those rates for Flex. This independently checks the prices
used for [#1588's historical stress case](2026-12-26-wilderness-benchmark-feasibility-1588.md).
It cannot establish future prices, actual tier, account eligibility or fees.

- **Player.** Inspect the sealed #1558 route and [serializer](../../tools/player_host/host.mjs).
  Explicit default, OpenAI then Azure, same model, matching `only` and
  `order`, parameters required and other public fallbacks disabled.
  The [tier rule](https://openrouter.ai/docs/guides/features/service-tiers)
  excludes priority. The Google endpoint is outside the list. A new HTTP
  attempt, including retry or recovery, requires another hold.
- **Curator.** [Route construction](../../tools/curator_host/live_runner.py)
  from the sealed config selects OpenAI Flex and a separate standard
  OpenAI route after two deferrals, with two windows and 600 seconds
  for cooldown. Hygiene is text-only with at most 8,192 output tokens.
  Both routes reserve at standard, including long inputs. No discount
  or cache hit is needed for fit.
- **Limits.** The [broker](../../tools/spend_broker.py) binds routing,
  model and output. The [adapter](../../tools/curator_host/providers.py)
  binds tier and price, allows function tools and excludes plugins,
  other models and [server search](https://openrouter.ai/docs/guides/features/server-tools/web-search).
  [Provider routing](https://openrouter.ai/docs/guides/routing/provider-selection)
  permits base-slug variants and describes private endpoint and
  bring-your-own-key exceptions. A public listing cannot exclude them.
  Require [freeze evidence](../operations/player-host.md#campaign-price-coverage)
  for every eligible path or stop. No key, account or inference request here.

## What a hold means

Apply [Price.reservation](../../harness/curator/proxy.py) to the whole
advertised context. Assume all billed prompt tokens including framing,
images and [cache tokens](https://openrouter.ai/docs/guides/guides/usage-accounting)
fit that context, with one input class per token. Allow the entire
completion limit including reasoning in addition. This deliberately
overstates the joint maximum. The narrower 922,000 figure would yield
$2.42788 but depends on its treatment of native prompt overhead. Neither
a 60k cut target nor a body length proves billed usage. A flat maximum
in host metadata alone would retain this size uncertainty and distort
short-input estimates.

For the proposed 16,384 output limit, H = (1,050,000 × 2.50 + 16,384 × 7.50)
÷ 1,000,000 = **$2.74788**. Hygiene at its limit holds $2.68644.
The broker uses the largest reported charge. Without one, the fallback
uses actual prompt tokens at the matching tier's worst input rate plus
completion tokens. At 271,999 and 272,000 with full output it gives
$0.42191875 and $0.80288. The host's flat estimate is separate.
A missing charge commits the larger of the estimate and hold, including
the full hold when usage is absent. Only verified pre-output capacity
deferrals and unsent releases contribute zero in the replay rules.
The broker settles an above-hold charge in full and flags it. The
[operator check](../operations/player-host.md#campaign-price-coverage)
blocks continuation until reconciled. Dispatch can continue before detection.

## Read-only replay

Using sealed inputs checked from `310a73e3`, `tools.evidence verify --full` passed. Read
`cdda-reload-1558-r1-5a3956be` admissions `s01` and `s02` and campaign
`auth-1558-reload-r1-ledger.sqlite3` (SHA-256
`f144ff301697f9ad12457b05cf780d09a1fba8c474ccff7e47a1f788384ef934`)
with SQLite `mode=ro&immutable=1`. Group `holds` by receipt session.
A one-off Decimal sweep added each hold at `created_wall` and replaced
it with `settled_usd` at `updated_wall`. Four S02 releases contributed
zero after release. All others settled. Timestamps were distinct but
cannot prove transaction order. Keep these times and charges fixed.
Compare observed holds, the #1588 byte-based player sensitivity with
original curator holds, and H on both lanes. No hygiene window occurred.

| Quantity in dollars unless marked | S01 | S02 |
| --- | ---: | ---: |
| Player / curator rows | 537 / 130 | 675 / 174 |
| All-lane settled | 3.104605875 | 4.149989525 |
| Peak simultaneous holds, original | 2.162905 | 2.36151375 |
| Peak session commitment, original | 4.7296615 | 5.70536615 |
| Peak commitment, player tier sensitivity | 5.976649 | 6.88010865 |
| Peak commitment, full context both lanes | 8.5506865 | 9.60475615 |
| Serial finish requests | 7 | 6 |
| Total finish charges | 0.03345165 | 0.02808090 |
| Peak finish commitment with H, within sitting | 2.77506405 | 2.77020620 |

Recomputing each available actor-1 `host.jsonl` response from uncached
input, cache reads, cache writes and output matched all 537 and 673
reported charges at base rates. Peak total prompts were 70,360 and
81,321. All reported OpenAI. The curator session summaries with reported
cost summed to $0.691708125 and $0.830567025. One S02 summary had no
reported cost and a 504. Its two ledger rows were released. No inference
about successful long-input billing follows.

The original $4.50 and $5.50 crossings matched the operator finish
timestamps. At H they would have occurred 2,606.841 and 3,227.245
seconds earlier. Neither short trace crosses $11 at H. A changed stop
would alter subsequent actions, so this is a sensitivity only.

## Trigger and closure

Commitment counts settled amounts, outstanding holds and uncovered
exposure in the current session across both lanes. A placement or
above-hold settlement can latch the first upward crossing even if
the hold later shrinks. A placement crossing from below T stays below
T + H for these requests. Later work, including drain, can add cost.
Three player holds can coexist ($8.24364). The ledger has no analogous
curator count limit. The observed pair ($5.49576 at H) is a scenario.

At the [receipt pace](../../data/evaluation/runs.jsonl) of $7.2545954
in 6,320 seconds, the linear two-hour projection is $8.26473.
With two full holds, $11 can trip at $5.50424 settled or exposed
(minute 79.9), $14 at $8.50424 (minute 123.5). With one, the respective
times are 119.8 and 163.4 minutes. Divide T minus active holds by dollars
per minute. Even the faster spending S02 projects to $8.49827 in two
hours, barely below the revised pair crossing. Missing usage, extra
overlap or a changed pace can still shorten play. In temporary test
ledgers, seed $5.50424 or $8.50424 of settlements, place H for the player
then H for the curator. The broker latched exactly $11 or $14 respectively,
once even after both releases. With no usage on sequential finish attempts,
the $3 reserve refused the second and $9 refused the fourth.

Keep the 120-minute, storage and game-clock stops in the proposal.
The operator's 1,200-second expiry margin precedes the supervisor's
600-second trigger. Allow 600 seconds grace, 420 drain and 20 background
quiescence. This leaves 160 seconds in the margin and 12,320 seconds
outside two such sittings and tails in eight hours. No extension or
promise of closure. Emergency Pause is terminal.

## Finish and one possible Resume

The [broker](../../tools/spend_broker.py) checks the durable finish
request before placing a player hold. A request can draw the reserve
before the host acknowledges the notice. Each must fit the unused
reserve and the overall ceiling. A normal settlement frees the difference.
The original $3 covers the replayed sequence even carrying S01's finish
spend into S02, but one fully exposed H alone leaves $0.25212.
Another H fails, as does the original $1 Resume minimum. Even a remaining
$2 could pass that minimum while failing the next hold.

Allow for one lost charge in each sitting plus one active full request,
assuming other turns settle cheaply. Four simultaneous or unrecovered
holds would need $10.99152. $6 with a $3 minimum
would leave only one full request guaranteed by that minimum. Prefer
$9 with a $6 minimum. Three H fit with $0.75636 left. After one fully
exposed H, $6.25212 remains, leaving $0.25212 for other opening finish
consumption before losing the $6 floor. Two lost charges before Resume
leave $3.50424 and block it. Multiple missing charges, costly retries or
a long save can prevent closure. No automatic top-up.

Checked [totals](../../tools/run_ledger.py) with temporary test ledgers
and a loopback stand-in. With $40, initial forecast $12 and reserve $3,
strict and conservative headroom are $16 and $13. With $14 forecast
(round up $8.26473 plus two H for stress) and $9 protected, they are
$12 and $3. These forecasts are not limits. For one prior sitting use
A = ordinary conservative cost O plus finish spend and exposure F.
Include all lanes and any higher player receipt floor. With R remaining,
margin is $40 − 3A − R, or $31 − 3O − 2F for the revised case while
F ≤ $9.

| Reserve / minimum | O | F | R | Conservative result |
| --- | ---: | ---: | ---: | --- |
| $3 / $1 | $12.33 / $12.34 | $0 | $3 | +$0.01 / −$0.02 |
| $9 / $6 | $10.33 / $10.34 | $0 | $9 | +$0.01 / −$0.02 |
| $9 / $6 | $8.50 / $8.51 | H | $6.25212 | +$0.00424 / −$0.02576 |
| $9 / $6 | $8 | 2H | $3.50424 | Reserve fails, null margin |

Require [all continuation gates](../contracts/run-ledger.md#conservative-continuation),
including no active holds, explicit admission, verified authorization
and lineage, more than 9,000 seconds left and R at least the greater
of $6 and the largest prior settled finish spend. Exactly 9,000 failed.
An incomplete receipt stays incomplete. Even favorable arithmetic
cannot resolve unknown billing, custody, reload or operational readiness.
