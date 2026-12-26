// R-KEY-LEAK and R-OVERSPEND: bounded, redacted classification and a shared retry budget.
import test from 'node:test';
import assert from 'node:assert/strict';
import {rateLimit, reply, route, scenario} from './host-scenario.mjs';

const privateMessage = 'private prompt from the request';
const privateRaw = 'private provider response content';
const privateExcerpt = 'private prompt';
const oversizedLabel = 'x'.repeat(65);
const response = (error, {nested = true, headers, usage, status = 403} = {}) => new Response(JSON.stringify({
  ...(nested ? {error} : error), usage,
}), {status, headers:{'content-type':'application/json', 'retry-after-ms':'0', ...headers}});
const upstream = () => ({code:403, message:`Upstream provider returned an error. ${privateMessage}`,
  metadata:{provider_name:'Fixture Endpoint', provider_code:'endpoint_refused', raw:privateRaw}});
const ofType = (events, type) => events.filter(event => event.type === type);

test('terminal HTTP 403 classes win over provider attribution and confine excerpts to local diagnostics', async t => {
  const cases = [
    ['credits-or-limit', {code:'insufficient_quota'}, true],
    ['credits-or-limit', {message:'API key spending limit exceeded'}, false],
    ['credits-or-limit', {metadata:{limit_source:'gateway_credits'}}, true],
    ['moderation', {metadata:{reasons:['content_filter']}}, false],
    ['moderation', {metadata:{reasons:['violence']}}, true],
    ['moderation', {metadata:{flagged_input:privateMessage}}, true],
    ['moderation', {message:'The prompt was flagged'}, true],
    ['moderation', {metadata:{raw:{error:{message:`Safety policy triggered. ${privateRaw}`}}}}, true],
    ['auth', {metadata:{error_type:'authentication_error'}}, true],
    ['auth', {metadata:{raw:'{"error":{"message":"Invalid API key"}}'}}, true],
    ['auth', {metadata:{raw:'{"error":{"type":"forbidden"}}'}}, true],
    ['auth', {metadata:{raw:'Account suspended'}}, true],
    ['auth', {message:'No permission to access this resource'}, false],
    ['unknown', {metadata:{provider_name:'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'}}, true],
    ['unknown', {metadata:{provider_name:'<untrusted provider>'}}, false],
    ['unknown', {metadata:{provider_name:privateMessage, reason:privateRaw}}, true],
    ['unknown', {metadata:{provider_name:privateExcerpt}}, true],
    ['unknown', {metadata:{provider_name:oversizedLabel}}, true],
  ];
  for (const [refusalClass, fields, nested] of cases) {
    const error = {message:privateMessage, ...fields,
      metadata:{provider_name:'Fixture Endpoint', raw:privateRaw, ...fields.metadata}};
    const {result, events} = await scenario(t, [response(error, {nested}), reply()]);
    const [refusal] = ofType(events, 'provider-refusal');
    assert.equal(refusal.refusal_class, refusalClass);
    assert.equal(refusal.provider_name, refusalClass === 'unknown' ? null : 'Fixture Endpoint');
    assert.equal(refusal.reason, null);
    assert.equal(result.reason, 'provider-error');
    assert.equal(result.requests, 1);
    assert.deepEqual(ofType(events, 'provider-retry'), []);
    const {refusal_excerpt, ...identifiers} = refusal;
    assert.equal(refusal_excerpt, refusalClass === 'moderation' ? undefined : error.message);
    assert.deepEqual(refusal.moderation_reasons, fields.metadata?.reasons);
    for (const value of ['aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', privateMessage, privateRaw, privateExcerpt, oversizedLabel, error.message]) {
      assert.ok(!JSON.stringify({result, identifiers, otherEvents:events.filter(event=>event !== refusal)}).includes(value));
    }
  }
});

test('OpenRouter moderation with provider attribution stops after one attempt', async t => {
  const {result, bodies, events} = await scenario(t, [response({code:403, message:'',
    metadata:{reasons:'violence', flagged_input:`${privateMessage} contains violence`, provider_name:'OpenAI'}}), reply()]);
  const [refusal] = ofType(events, 'provider-refusal');
  assert.deepEqual([refusal.refusal_class, refusal.provider_name], ['moderation', 'OpenAI']);
  assert.deepEqual(refusal.moderation_reasons, ['violence']);
  assert.equal(result.reason, 'provider-error');
  assert.equal(bodies.length, 1);
  assert.deepEqual(ofType(events, 'provider-retry'), []);
  assert.ok(!JSON.stringify({result, events}).includes(privateMessage));
});

test('moderation categories use bounded identifiers from structured reasons', async t => {
  const flaggedInput = 'echoed-input';
  const freeText = 'unsafe free text';
  const message = 'ignored-object-message';
  const hash = 'a'.repeat(64);
  const secret = 'prefix-enactive-loopback-suffix';
  const maxLabel = 'a'.repeat(63) + 'z';
  const reasons = [flaggedInput, freeText, hash, secret, oversizedLabel,
    {code:'safety/blocked', type:'policy.type', reason:'policy:reason', message},
    'safety/blocked', maxLabel, 'category-5', 'category-6', 'category-7', 'category-8', 'category-9'];
  const {events} = await scenario(t, [response({code:403, message:privateMessage,
    metadata:{reasons, flagged_input:` ${flaggedInput} `}})]);
  const [refusal] = ofType(events, 'provider-refusal');
  assert.deepEqual(refusal.moderation_reasons, ['safety/blocked', 'policy.type', 'policy:reason',
    maxLabel, 'category-5', 'category-6', 'category-7', 'category-8']);
  assert.equal(refusal.refusal_excerpt, undefined);
  for (const hidden of [flaggedInput, freeText, hash, secret, oversizedLabel, message, privateMessage, 'category-9']) {
    assert.ok(!JSON.stringify(refusal).includes(hidden), hidden);
  }
});

test('moderation categories are omitted when empty or when the HTTP status differs', async t => {
  for (const [status, reasons] of [[403, 'echoed-input'], [400, {code:'safety/blocked'}]]) {
    const {events} = await scenario(t, [response({code:status,
      metadata:{reasons, flagged_input:' echoed-input '}}, {status})]);
    const [refusal] = ofType(events, 'provider-refusal');
    assert.equal(refusal.status, status);
    assert.equal(refusal.refusal_class, 'moderation');
    assert.equal(refusal.moderation_reasons, undefined);
    assert.equal(refusal.refusal_excerpt, undefined);
  }
});

test('secret-bearing diagnostic fields are null even when surrounded by identifier characters', async t => {
  const {events} = await scenario(t, [response({type:'type-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', code:'prefix-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-suffix',
    message:`Invalid key aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa. ${privateMessage}`, metadata:{provider_name:'Endpoint aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
      provider_code:'error-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', limit_source:'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', reason:'reason-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', raw:privateRaw}})]);
  const [diagnostic] = ofType(events, 'provider-refusal');
  assert.equal(diagnostic.refusal_class, 'auth');
  for (const field of ['provider_name', 'error_type', 'error_code', 'provider_error_code', 'limit_source', 'reason']) {
    assert.equal(diagnostic[field], null, field);
  }
  assert.ok(!JSON.stringify(events).includes('aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'));
});

test('an upstream HTTP 403 retries with the identical body and separate cost records', async t => {
  const configuration = route();
  const {result, events, bodies} = await scenario(t, [response(upstream(), {usage:{cost:0.03}}), reply()],
    {configuration});
  assert.equal(result.ok, true);
  assert.equal(result.requests, 2);
  assert.equal(bodies[1], bodies[0]);
  const [refusal] = ofType(events, 'provider-refusal');
  assert.deepEqual([refusal.refusal_class, refusal.provider_name, refusal.error_code, refusal.provider_error_code],
    ['upstream-provider', 'Fixture Endpoint', '403', 'endpoint_refused']);
  assert.deepEqual(ofType(events, 'provider-retry').map(event => [event.stage, event.request_id, event.retry_class ?? event.previous_request_id]),
    [['eligible', 'request-1', 'provider-403-failover'], ['started', 'request-2', 'request-1']]);
  assert.deepEqual(ofType(events, 'response-complete').map(event => event.reported_cost_usd), ['0.03', '0.000038']);
  assert.equal(refusal.refusal_excerpt, upstream().message);
  assert.ok(!JSON.stringify(events).includes(privateRaw));
  assert.ok(!bodies.some(body=>body.includes(privateMessage)));
});

test('HTTP 403 excerpt redacts credentials, hashes, paths and controls before the UTF-8 byte cap', async t => {
  const secrets = [
    'enactive-loopback', 'sk-or-v1-AlphaKey', 'fixture-access-secret', 'literal-password',
    'Bearer opaque123', 'A'.repeat(64), 'https://user:pass@example.invalid/private',
    '/Users/private/file', 'C:\\Users\\private\\file', '../private/file', 'www.example.invalid',
    'alice@example.com', 'user:hunter2@internal.host', 'AIzaSyFixtureKey123', 'AKIAIOSFODNN7EXAMPLE',
    'abc.def.ghi', 'abcdef123456',
  ];
  const heading = 'Diagnostic café';
  const message = [heading + '\r\n\u0000\u001b\u202e',
    secrets[0], secrets[1], 'api_key=' + secrets[2], 'password="' + secrets[3] + '"',
    ...secrets.slice(4, 15), 'token: ' + secrets[15], 'X-Api-Key ' + secrets[16],
    '界'.repeat(200)].join(' ');
  const {events, bodies, result} = await scenario(t, [
    response({message, metadata:{provider_name:'Fixture Endpoint'}}), reply(),
  ]);
  const [event] = ofType(events, 'provider-refusal');
  const excerpt = event.refusal_excerpt;
  assert.equal(result.ok, true);
  assert.equal(event.body_read, true);
  assert.ok(excerpt.startsWith(heading));
  assert.ok(excerpt.includes('[redacted]'));
  assert.doesNotMatch(excerpt, /[\p{C}\uFFFD]/u);
  assert.ok(Buffer.byteLength(excerpt) >= 254 && Buffer.byteLength(excerpt) <= 256);
  for (const secret of secrets) assert.ok(!JSON.stringify(events).includes(secret), secret);
  assert.equal(bodies[0], bodies[1]);
  assert.ok(!bodies.some(body=>body.includes(heading)));
});

test('the HTTP 403 retry shares the attempt budget with other refusals', async t => {
  for (const [first, second, classes] of [
    [response(upstream()), response(upstream(), {nested:false}), ['provider-403-failover','provider-403-failover']],
    [response(upstream()), rateLimit(), ['provider-403-failover','rate-limit']],
    [rateLimit(), response(upstream()), ['rate-limit','provider-403-failover']],
  ]) {
    const {result, bodies, events} = await scenario(t, [first, second, rateLimit(), response(upstream()), reply()]);
    assert.equal(result.reason, 'provider-error');
    assert.equal(result.requests, 4);
    assert.ok(bodies.every(body => body === bodies[0]));
    assert.deepEqual(ofType(events, 'provider-retry').filter(event => event.stage === 'eligible').map(event => event.retry_class), [...classes,'rate-limit']);
  }
});

test('HTTP 403 failover respects retry suppression and the refusal body bound', async t => {
  const configuration = route();
  for (const [failure, reason] of [
    [response(upstream(), {headers:{'x-should-retry':'false'}}), 'provider-error'],
    [response({...upstream(), message:'x'.repeat(17_000)}), 'provider-error'],
    [new Response(`Unrecognized ${privateRaw}`, {status:403}), 'provider-error'],
  ]) {
    const {result, events} = await scenario(t, [failure, reply()], {configuration});
    assert.equal(result.reason, reason);
    assert.equal(result.requests, 1);
    assert.deepEqual(ofType(events, 'provider-retry'), []);
  }
});
