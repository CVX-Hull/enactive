// R-OVERSPEND and R-REGRESSION: early wrap-up guidance with an unchanged cached prefix.
import test from 'node:test';
import assert from 'node:assert/strict';
import {reply, route, scenario} from './host-scenario.mjs';

const look = cost => reply(null, [['observe', {}]], {cost});
const options = (spend_limit_usd, finishReserveUsd) => ({configuration:{...route(), spend_limit_usd, unpriced_request_usd:'0.001', max_context_images:20},
  finishReserveUsd, enabledTools:['observe', 'player_handoff']});
const notices = events => events.filter(event => event.type === 'tail-notice' && event.kinds.includes('spend-reserve-reached'));
const newestText = payload => payload.messages.at(-1).content[0].text;
const spendText = dollars => `Host spend allowance: about $${dollars} of work budget remains before the ending reserve.`;

test('the spend notice crosses the percentage threshold exactly and extends the cached prefix', async t => {
  // At $1.70 spent, the remaining $0.300000000000000001 exceeds 15% of $2.000000000000000001.
  // Spending another $0.000000000000000001 puts the remainder inside the warning band.
  const {result, events, payloads} = await scenario(t, [look(0.7), look(1), look(1e-18), look(0.1), look(0.05), look(0.08), look(0.04), look(0.01), reply()],
    options('2.500000000000000001', '0.5'));
  assert.equal(result.ok, true);
  assert.deepEqual(notices(events).map(event => event.request_id), ['request-4', 'request-6', 'request-7', 'request-8']);
  const first = newestText(payloads[3]);
  assert.ok(first.startsWith(spendText('0.3')));
  assert.match(first, /Wrap up with player_finish/);
  assert.match(first, /spend reserve is for ending this admission/);
  assert.doesNotMatch(first, /player_handoff/);
  assert.ok(newestText(payloads[5]).startsWith(spendText('0.15')));
  assert.ok(newestText(payloads[6]).startsWith(spendText('0.07')));
  assert.ok(newestText(payloads[7]).startsWith(spendText('0.03')));
  for (let index = 1; index < payloads.length; index++) {
    const earlier = payloads[index - 1].messages;
    assert.deepEqual(payloads[index].messages.slice(0, earlier.length), earlier);
  }
});

test('the quarter-dollar warning floor triggers at equality and the reserve stops ordinary work', async t => {
  const {result, events, payloads} = await scenario(t, [look(0.49), look(0.01), look(0.26)], {
    ...options('1', '0.25'), spendReserveWaitMs:5});
  assert.equal(result.reason, 'spend-reserve-timeout');
  assert.deepEqual(notices(events).map(event => event.request_id), ['request-3']);
  assert.ok(newestText(payloads[2]).startsWith(spendText('0.25')));
  assert.equal(events.filter(event => event.type === 'spend-reserve-reached').length, 1);
});

test('a tiny work budget warns on the first admitted request', async t => {
  const {result, events, payloads} = await scenario(t, [reply()], options('0.9', '0.75'));
  assert.equal(result.ok, true);
  assert.deepEqual(notices(events).map(event => [event.request_id, event.kinds]), [['request-1', ['spend-reserve-reached']]]);
  assert.ok(newestText(payloads[0]).startsWith(spendText('0.15')));
});

test('the first spend notice omits handoff advice when the tool is disabled', async t => {
  const {result, events, payloads} = await scenario(t, [reply()], {...options('0.9', '0.75'), enabledTools:['observe']});
  assert.equal(result.ok, true);
  assert.deepEqual(notices(events).map(event => event.request_id), ['request-1']);
  assert.ok(newestText(payloads[0]).startsWith(`${spendText('0.15')} The spend reserve is for ending this admission. Wrap up with player_finish.`));
});

test('host-timeout uses admission-ending wording when spend warning is active or handoff is disabled', async t => {
  t.mock.timers.enable({apis:['setTimeout']});
  let elapsed = 0;
  t.mock.method(performance, 'now', () => elapsed);
  // Active spend warning + host-timeout with player_handoff enabled -> no handoff offered.
  const advance = () => { elapsed = 2_703_400; return look(0.01); };
  const both = await scenario(t, [advance, reply()], {...options('0.9', '0.75'), timeoutSeconds:3000});
  assert.equal(both.result.ok, true);
  const bothText = newestText(both.payloads[1]);
  assert.match(bothText, /Host hard deadline:.*spend reserve is for ending this admission\. Wrap up with player_finish/);
  assert.doesNotMatch(bothText, /player_handoff/);
  // No spend warning, but player_handoff disabled -> admission-ending wording.
  elapsed = 0;
  const noHandoff = await scenario(t, [advance, reply()], {...options('2.0', '0.5'), timeoutSeconds:3000, enabledTools:['observe']});
  assert.equal(noHandoff.result.ok, true);
  const noHandoffText = newestText(noHandoff.payloads[1]);
  assert.match(noHandoffText, /Host hard deadline:.*This admission is ending and no successor actor is available\. Use player_finish/);
  assert.doesNotMatch(noHandoffText, /player_handoff/);
});
