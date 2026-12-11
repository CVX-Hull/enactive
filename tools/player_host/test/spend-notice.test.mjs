import assert from 'node:assert/strict';
import test from 'node:test';
import { brokerRefusal, reply, route, scenario } from './host-scenario.mjs';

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

test('pre-dispatch 503 rate-breaker-open waits outside request_timeout_seconds and recovers in the same warm actor', async t => {
  const refused = brokerRefusal('rate-breaker-open', 503);
  refused.headers.set('X-Enactive-Broker-Dispatched', '0');
  refused.headers.set('retry-after-ms', '180');
  const {events, result, bodies} = await scenario(t, [refused, reply()], {
    configuration: route({request_timeout_seconds: 0.1}),
    maxAdmissionWaitMs: 1000,
  });
  assert.deepEqual([result.ok, result.reason, result.requests], [true, 'task_complete', 2]);
  assert.equal(bodies.length, 2);
  assert.equal(bodies[0], bodies[1]);
  assert.deepEqual(events.filter(event => event.type === 'request-start').map(event => event.logical_request_id),
    ['request-1', 'request-1']);
  const retries = events.filter(event => event.type === 'provider-retry');
  assert.deepEqual(retries.map(event => [event.stage, event.retry_class ?? event.previous_request_id]),
    [['eligible', 'broker-transient-wait'], ['started', 'request-1']]);
  const responses = events.filter(event => event.type === 'response-complete');
  assert.deepEqual(responses.map(event => [event.upstream_dispatched, event.cost_source, event.reported_cost_usd]),
    [[false, 'pre-dispatch-refusal', '0'], [undefined, 'configured-rates', '0.000038']]);
});

for (const [status, code] of [[503, 'concurrency-limit'], [504, 'upstream-stall'], [502, 'upstream-failed']]) {
  test(`pre-dispatch ${status} ${code} recovers inside the same warm actor`, async t => {
    const refused = brokerRefusal(code, status);
    refused.headers.set('X-Enactive-Broker-Dispatched', '0');
    refused.headers.set('retry-after-ms', '10');
    const {events, result, bodies} = await scenario(t, [refused, reply()], {maxAdmissionWaitMs: 1000});
    assert.deepEqual([result.ok, result.reason, result.requests], [true, 'task_complete', 2]);
    assert.equal(bodies[0], bodies[1]);
    assert.ok(events.some(event => event.type === 'provider-retry' && event.retry_class === 'broker-transient-wait'));
  });
}

test('orderly stop arriving during transient broker admission wait wakes immediately into finish-up', async t => {
  const command = {schema:'player-control/1', type:'orderly_stop', id:'b'.repeat(32),
    session:'2'.repeat(32), actor_id:'actor-3'};
  let control;
  const refused = brokerRefusal('rate-breaker-open', 503);
  refused.headers.delete('retry-after-ms');
  refused.headers.set('X-Enactive-Broker-Dispatched', '0');
  refused.headers.set('retry-after', '60');
  const started = performance.now();
  const {events, result, payloads} = await scenario(t, [
    refused,
    reply(null, [['player_finish', {control_id:command.id, disposition:'external_stop_complete', report:'Stopped', source_ids:[]}]]),
  ], {
    maxAdmissionWaitMs: 120_000,
    controlReady: input => { control = input; },
    onEvent: event => {
      if (event.type === 'provider-retry' && event.stage === 'eligible') {
        queueMicrotask(() => control.write(JSON.stringify(command) + '\n'));
      }
    },
  });
  assert.ok(performance.now() - started < 5000);
  assert.deepEqual([result.ok, result.reason, result.control_id], [true, 'external_stop_complete', command.id]);
  assert.ok(JSON.stringify(payloads[1]).includes(command.id));
  assert.deepEqual(events.filter(event => event.type === 'request-start').map(event => event.logical_request_id),
    ['request-1', 'request-2']);
});

test('cancellation during transient broker admission wait aborts immediately', async t => {
  const controller = new AbortController();
  const refused = brokerRefusal('rate-breaker-open', 503);
  refused.headers.delete('retry-after-ms');
  refused.headers.set('X-Enactive-Broker-Dispatched', '0');
  refused.headers.set('retry-after', '60');
  const started = performance.now();
  const {result, payloads} = await scenario(t, [refused, reply()], {
    signal: controller.signal,
    maxAdmissionWaitMs: 120_000,
    onEvent: event => {
      if (event.type === 'provider-retry' && event.stage === 'eligible') {
        queueMicrotask(() => controller.abort());
      }
    },
  });
  assert.ok(performance.now() - started < 5000);
  assert.deepEqual([result.ok, result.reason, payloads.length], [false, 'cancelled', 1]);
});

test('exhausting maxAdmissionWaitMs on persistent 503 rate-breaker-open settles honestly at zero spend', async t => {
  const refused = brokerRefusal('rate-breaker-open', 503);
  refused.headers.delete('retry-after-ms');
  refused.headers.set('X-Enactive-Broker-Dispatched', '0');
  refused.headers.set('retry-after', '60');
  const {events, result, payloads} = await scenario(t, [refused, reply()], {maxAdmissionWaitMs: 5000});
  assert.deepEqual([result.ok, result.reason, payloads.length], [false, 'rate-breaker-open', 1]);
  assert.ok(!events.some(event => event.type === 'provider-retry'));
  const [response] = events.filter(event => event.type === 'response-complete');
  assert.deepEqual([response.upstream_dispatched, response.cost_source, response.reported_cost_usd],
    [false, 'pre-dispatch-refusal', '0']);
});

test('503 rate-breaker-open with dispatched=1 is never treated as a free admission wait', async t => {
  const refused = brokerRefusal('rate-breaker-open', 503);
  refused.headers.set('X-Enactive-Broker-Dispatched', '1');
  refused.headers.set('retry-after-ms', '10');
  const {events, result, payloads} = await scenario(t, [refused, reply()], {maxAdmissionWaitMs: 1000});
  assert.deepEqual([result.ok, result.reason, payloads.length], [false, 'rate-breaker-open', 1]);
  assert.ok(!events.some(event => event.type === 'provider-retry'));
});

test('pre-dispatch 503 rate-breaker-open preserves incomplete-stream recovery for the first dispatched stream', async t => {
  const refused = brokerRefusal('rate-breaker-open', 503);
  refused.headers.set('X-Enactive-Broker-Dispatched', '0');
  refused.headers.set('retry-after-ms', '10');
  const stalledStream = init => new Response(new ReadableStream({
    start(controller) {
      const encoder = new TextEncoder();
      controller.enqueue(encoder.encode('data: {"id":"gen-1","model":"x","choices":[{"index":0,"delta":{"content":"partial"}}]}\n\n'));
      init.signal.addEventListener('abort', () => {
        try { controller.error(new DOMException('aborted', 'AbortError')); } catch {}
      }, {once:true});
    },
  }), {status:200, headers:{'content-type':'text/event-stream'}});
  const {events, result, bodies} = await scenario(t, [refused, stalledStream, reply()], {
    configuration: route({request_timeout_seconds: 0.12}),
    maxAdmissionWaitMs: 1000,
  });
  assert.deepEqual([result.ok, result.reason, result.requests], [true, 'task_complete', 3]);
  assert.equal(bodies.length, 3);
  assert.equal(bodies[0], bodies[1]);
  assert.equal(bodies[1], bodies[2]);
  assert.deepEqual(
    events.filter(event => event.type === 'provider-retry' && event.stage === 'eligible').map(event => event.retry_class),
    ['broker-transient-wait', 'incomplete-stream-timeout'],
  );
});

test('zero-delay pre-dispatch 503 refusals stop at exactly 8 pre-dispatch attempts (7 retries)', async t => {
  const makeRefusal = () => {
    const response = brokerRefusal('rate-breaker-open', 503);
    response.headers.set('X-Enactive-Broker-Dispatched', '0');
    response.headers.set('retry-after-ms', '0');
    return response;
  };
  const {events, result, payloads} = await scenario(t, Array.from({length: 12}, makeRefusal), {
    maxAdmissionWaitMs: 10_000,
  });
  assert.deepEqual([result.ok, result.reason, result.requests, payloads.length], [false, 'rate-breaker-open', 8, 8]);
  assert.equal(events.filter(event => event.type === 'provider-retry' && event.stage === 'eligible').length, 7);
});
