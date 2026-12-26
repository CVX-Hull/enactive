---
owner: lead
status: historical
kind: measurement
date: '2026-12-26'
scope: 'Read-only account qualification and broker search exclusion on the proposed Wilderness routes (#1595)'
---

# Can the workspace add a charge outside the hold?

## At a glance

**The inspected routes fit the existing holds with the broker search
override.** For this workspace the check found no eligible private or
customer-funded provider route and no additional request fee on the
selected paths. The old request omitted plugins, which left inherited
search uncertain. The workspace permits the broker to disable it.

This is a configuration result at $0. It establishes neither actual
service nor future prices. The [proposal](../design/multi-day-progress.md)
is unchanged. Keep #1589 on hold. Gameplay and funding each require a
separate explicit owner decision. No live package, model call, account
change, key change or credit purchase was made.

## Matching the account to both lanes

On 26 December between 19:23 and 19:28 UTC the lead checked the
[supervisor](../../tools/campaign_supervision.py), [player adapter](../../tools/curator_host/providers.py)
and [curator routes](../../tools/curator_host/live_runner.py) from
`e7a70f70`. Both lanes resolve `OPENROUTER_API_KEY` for the global
OpenRouter origin. The project [credential helper](../../tools/credentials.py)
resolved the existing key in memory. Read-only HTTPS GETs to
`https://openrouter.ai/api/v1` returned 200. No management key was used.

- [Current key](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-api-key)
  (`/key`) identified a non-management key with a workspace, global
  access and no organization. Two local checksums of its 36-character
  workspace ID matched the ID copied from signed-in Workspace Settings.
  The check used two rolling sums starting at 748153, multiplying by 31
  or 131 and adding each character code modulo 1000000007. This checks
  for a workspace mix-up. It is not an identity guarantee. No ID, key,
  balance, raw authenticated reply or screenshot is included.
- The filtered `/models/user` catalog included `openai/gpt-6.1-terra`.
  The [endpoint list](https://openrouter.ai/api/v1/models/openai/gpt-6.1-terra/endpoints)
  returned matching public and authenticated rows by tag, tier, full
  pricing object, context, prompt limit and completion limit. This
  comparison alone cannot identify effective workspace settings.
- In the matched [workspace](https://openrouter.ai/docs/guides/features/workspaces),
  the BYOK provider list showed OpenAI and Azure individually unconfigured.
  The BYOK-only switch was off. The first observation excludes these keys,
  including fallback keys. The switch alone would allow an optional key.
  [Private endpoints](https://openrouter.ai/docs/guides/routing/private-endpoints)
  require a provider key in the calling workspace even for a shared grant.
  The request's `only` also restricts private providers.
- The account showed pay-as-you-go billing and an upgrade offer for
  Business. The key allowed only global routing. This supports the
  [Standard plan](https://openrouter.ai/pricing) classification.
  [Custom routing overrides](https://openrouter.ai/docs/api/api-reference/provider-routing/list-provider-routing-configurations)
  and [shadow copies](https://openrouter.ai/docs/api/api-reference/shadow-routing/list-shadow-rules)
  are Enterprise features. The workspace routing view showed no such
  rules, allowed default and Flex and set no default tier. Account
  provider and author lists showed no exclusions of the selected paths.
  A filter or capacity failure can still leave no available endpoint.

## Which charges apply

The [price table and hold calculation](2026-12-26-wilderness-price-coverage-1593.md)
still apply. Decimal comparison against the [tracked rates](../../data/curator/openrouter-prices-2026-11-08.json)
matched all four token classes below and from 272,000 prompt tokens
on OpenAI and Azure standard and half those rates on OpenAI Flex.
Each had the same 1,050,000 context, 922,000 prompt and 128,000 output
limits. The player requests standard on OpenAI then Azure. The curator
requests Flex and can escalate separately to OpenAI standard. The
[explicit tiers](https://openrouter.ai/docs/guides/features/service-tiers)
and provider lists exclude the higher-priced priority and unrelated
provider rows. Neither a cache hit nor a Flex discount is required.

| Possible extra cost | Evidence and consequence |
| --- | --- |
| Credit purchase or recharge | [Standard purchase fees](https://openrouter.ai/docs/faq) apply to credit purchases. Card purchases add 5.5% with a $0.80 minimum. Crypto purchases add 5% without a minimum fee. Neither increases a request hold. |
| [BYOK](https://openrouter.ai/docs/guides/overview/auth/byok) | No applicable integration. Do not rely on the free allowance, an inferred provider price or the key limit to bound direct provider charges. |
| Search | The selected rows list $0.01 for web search, with no separate request charge listed. This is an optional service. The host cannot ask for the plugin, an online model suffix or a [server tool](https://openrouter.ai/docs/guides/features/server-tools). The broker also disables inherited search. |
| Other add-ons | No workspace classifiers, guardrails or trace destination were configured. Response healing and Pareto routing were off. The host sends no PDF, preset or [Alignment rules](https://openrouter.ai/docs/guides/features/plugins/alignment). The workspace showed no other auto-enabled billable plugin. Server tool permissions alone do not request tools. |

**The proposed $40 covers provider usage only.** Drawing down credits can
trigger an [automatic purchase](https://openrouter.ai/docs/faq#credit-and-billing-systems)
when the balance falls below a configured threshold. Its amount, fees,
any invoicing charge and applicable taxes can fall outside that ceiling.
The lead checked recharge status privately at 19:33 UTC. Keep billing
settings private. The owner controls recharge and must account for it
separately in any funding decision. No cash outlay is authorized here.

## Why the broker adds one field

[Plugin defaults](https://openrouter.ai/docs/guides/features/plugins)
can apply when a host omits the field. Web Search exposed engine defaults
and **Prevent overrides** off, without a definite enabled state. The
[Chat Completions schema](https://openrouter.ai/openapi.json) includes
`WebSearchPlugin.enabled`. The broker can therefore send an explicit
false after rejecting any host plugin field. This changes no model
messages or function declarations and needs no account edit.

The three loopback cases in [the broker tests](../../tests/test_curator_openrouter.py)
first failed on the missing field. After the change the player, Flex
curator and standard curator forwarded exactly the expected body.
Host plugin arrays, including the disabled form, produced no hold or
upstream call. Each accepted 16,384-output case held $2.74788 and
settled the synthetic $0.001. Hygiene shares the curator routes and
retains its $2.68644 hold at 8,192 output. These fixtures check the
wire and ledger only. No paid request tested vendor enforcement.

Repeat the [coverage check](../operations/player-host.md#campaign-price-coverage)
at freeze and before Resume. A changed key, workspace, override lock,
price, route or unexplained charge invalidates the affected conclusion.
Stop if coverage cannot be established.
