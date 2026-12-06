import assert from 'node:assert/strict';
import test from 'node:test';
import { brokerRefusal, reply, scenario } from './host-scenario.mjs';

for (const [status, code, dispatched] of [[413, 'body-size', false], [502, 'upstream-failed', true],
  [504, 'upstream-stall', true]]) {
  test(`HTTP ${status} records dispatch evidence without retrying a broker refusal`, async t => {
    const refused = brokerRefusal(code, status);
    refused.headers.set('X-Enactive-Broker-Dispatched', dispatched ? '1' : '0');
    refused.headers.set('x-should-retry', 'true');
    const {events, result, payloads} = await scenario(t, [refused, reply()]);
    assert.equal(payloads.length, 1);
    assert.equal(result.reason, code);
    assert.ok(!events.some(event => event.type === 'provider-retry'));
    const [response] = events.filter(event => event.type === 'response-complete');
    assert.deepEqual([response.upstream_dispatched, response.cost_source, response.reported_cost_usd,
      response.usage_available, response.spent_usd], dispatched ? [undefined, null, null, false, '0']
      : [false, 'pre-dispatch-refusal', '0', false, '0']);
  });
}

test('an unmarked HTTP 413 is terminal even when it advertises retry', async t => {
  const response = new Response('Payload Too Large', {status:413, headers:{'x-should-retry':'true'}});
  const {events, result, payloads} = await scenario(t, [response, reply()]);
  assert.equal(payloads.length, 1);
  assert.equal(result.reason, 'body-size');
  assert.ok(!events.some(event => event.type === 'provider-retry'));
  assert.equal(events.find(event => event.type === 'response-complete').reported_cost_usd, null);
});

test('an oversized serialized body stops before fetch or attempt accounting', async t => {
  const {events, result, payloads} = await scenario(t, [reply()], {maxPayloadBytes:1000, prompt:'é'.repeat(1000)});
  assert.equal(result.reason, 'body-size');
  assert.equal(result.requests, 0);
  assert.equal(payloads.length, 0);
  assert.ok(!events.some(event => ['request-start', 'response-complete', 'provider-retry'].includes(event.type)));
});

for (const [status, code] of [[429, 'broker-revoked'], [402, 'envelope-expired'],
  [402, 'envelope-exhausted'], [402, 'finish-reserve-exhausted']]) {
  test(`broker refusal ${code} on HTTP ${status} settles without upstream retry`, async t => {
    const {events, result} = await scenario(t, [brokerRefusal(code, status), reply()]);
    assert.equal(result.reason, code);
    assert.equal(result.requests, 1);
    const refusal = events.find(event => event.type === 'broker-refusal');
    const {type, wall_time, monotonic_ms, ...fields} = refusal;
    assert.deepEqual(fields, {request_id:'request-1', actor_id:'actor-3', purpose:'player', status, code,
      message:code === 'broker-revoked' ? 'The local spend broker refused the request.' : 'Fixture broker refused the request.'});
    assert.ok(!events.some(event => ['provider-refusal', 'provider-retry'].includes(event.type)));
  });
}

test('the protected reserve waits for driver control then starts a fresh logical finish-up request', async t => {
  const command = {schema:'player-control/1', type:'orderly_stop', id:'a'.repeat(32),
    session:'2'.repeat(32), actor_id:'actor-3'};
  let control;
  const refused = brokerRefusal('spend-reserve-reached');
  refused.headers.set('X-Enactive-Broker-Dispatched', '0');
  const {events, result, payloads} = await scenario(t, [
    refused,
    reply(null, [['player_finish', {control_id:command.id, disposition:'external_stop_complete', report:'Stopped', source_ids:[]}]]),
  ], {
    controlReady: input => { control = input; },
    onEvent: event => {
      if (event.type === 'broker-refusal') queueMicrotask(() => control.write(JSON.stringify(command) + '\n'));
    },
  });
  assert.deepEqual([result.ok, result.reason, result.control_id], [true, 'external_stop_complete', command.id]);
  assert.ok(JSON.stringify(payloads[1]).includes(command.id));
  assert.deepEqual(events.filter(event => event.type === 'request-start').map(event => event.logical_request_id),
    ['request-1', 'request-2']);
  const responses = events.filter(event => event.type === 'response-complete');
  assert.deepEqual(responses.map(event => [event.upstream_dispatched, event.cost_source, event.reported_cost_usd]),
    [[false, 'pre-dispatch-refusal', '0'], [undefined, 'configured-rates', '0.000038']]);
  assert.ok(!events.some(event => ['provider-refusal', 'provider-retry'].includes(event.type)));
});
