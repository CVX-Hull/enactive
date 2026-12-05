import assert from 'node:assert/strict';
import test from 'node:test';
import { brokerRefusal, reply, scenario } from './host-scenario.mjs';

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
  const {events, result, payloads} = await scenario(t, [
    brokerRefusal('spend-reserve-reached'),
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
  assert.ok(!events.some(event => ['provider-refusal', 'provider-retry'].includes(event.type)));
});
