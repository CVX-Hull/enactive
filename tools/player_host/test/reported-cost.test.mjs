import assert from 'node:assert/strict';
import test from 'node:test';
import { reportedCostUsd } from '../host.mjs';
import { rateLimit, reply, scenario, usageRecord } from './host-scenario.mjs';

test('provider usage retains exact canonical cost across records and BYOK fields', () => {
  assert.equal(reportedCostUsd([{cost:'0.02'}, {cost:'0.001'}]), '0.02');
  assert.equal(reportedCostUsd([{cost:'0.02', cost_details:{upstream_inference_cost:'0.0325'}}]), '0.0325');
  assert.equal(reportedCostUsd([{cost:'0.02', is_byok:true, cost_details:{upstream_inference_cost:'0.0325'}}]), '0.0525');
  assert.equal(reportedCostUsd([{cost:'0.02'}, {cost:'0.010'}]), null);
  assert.equal(reportedCostUsd([{cost:'0'}]), '0');
});

test('exact reported USD is independent of configured rates and absent cost permits play', async t => {
  const {events, result} = await scenario(t, [
    reply(null, [['observe', {}]], {...usageRecord, cost:'0.000000000000000000000038'}),
    reply(null, [['observe', {}]], false),
    rateLimit(),
    reply('Finished', [], {...usageRecord, cost:'0.01234'}),
  ]);
  assert.equal(result.ok, true);
  const start = events.find(event => event.type === 'host-start');
  assert.deepEqual([start.schema, start.telemetry_version], ['player-host/15', 15]);
  const attempts = events.filter(event => event.type === 'response-complete');
  assert.deepEqual(attempts.map(row => [row.request_id, row.reported_cost_usd, row.usage_available]), [
    ['request-1','0.000000000000000000000038',true], ['request-2',null,false],
    ['request-3',null,false], ['request-4','0.01234',true],
  ]);
  assert.equal(events.at(-1).spent_usd,'0.012340000000000000000038');
});
