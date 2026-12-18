import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { reportedCostUsd } from '../host.mjs';
import { rateLimit, reply, route, scenario, usageRecord } from './host-scenario.mjs';

// The usage records and expected costs are shared with the curator and spend broker tests,
// because the three parsers cannot share code.
const vectors = JSON.parse(await readFile(new URL('../../../tests/fixtures/provider-usage-cost.json', import.meta.url), 'utf8'));

test('shared usage records give the reported cost the other parsers give', () => {
  assert.ok(vectors.cases.length >= 6);
  for (const {name, usage, player_host: expected} of vectors.cases) {
    assert.equal(reportedCostUsd([usage]), expected, name);
    assert.ok(expected === null || /^(0|[1-9][0-9]*)(\.[0-9]*[1-9])?$/.test(expected), name);
  }
});

test('provider usage retains exact canonical cost across records and BYOK fields', () => {
  assert.equal(reportedCostUsd([{cost:0.02}, {cost:0.001}]), '0.02');
  assert.equal(reportedCostUsd([{cost:0.02, cost_details:{upstream_inference_cost:0.0325}}]), '0.0325');
  assert.equal(reportedCostUsd([{cost:0.02, is_byok:true, cost_details:{upstream_inference_cost:0.0325}}]), '0.0525');
  assert.equal(reportedCostUsd([{cost:0.02}, {cost:0.010}]), '0.02');
  assert.equal(reportedCostUsd([{cost:0}]), '0');
  assert.equal(reportedCostUsd([{cost:0.02}, {cost:'0.01'}]), null);
});

test('exact reported USD is independent of configured rates and absent cost permits play', async t => {
  const {events, result} = await scenario(t, [
    reply(null, [['observe', {}]], {...usageRecord, cost:3.8e-23}),
    reply(null, [['observe', {}]], false),
    rateLimit(),
    reply('Finished', [], {...usageRecord, cost:0.01234}),
  ], {configuration:{...route(), schema:'player-host/20'}});
  assert.equal(result.ok, true);
  const start = events.find(event => event.type === 'host-start');
  assert.deepEqual([start.schema, start.telemetry_version], ['player-host/20', 20]);
  const attempts = events.filter(event => event.type === 'response-complete');
  assert.deepEqual(attempts.map(row => [row.request_id, row.reported_cost_usd, row.usage_available]), [
    ['request-1','0.000000000000000000000038',true], ['request-2',null,false],
    ['request-3',null,false], ['request-4','0.01234',true],
  ]);
  assert.equal(events.at(-1).spent_usd,'0.012340000000000000000038');
});
