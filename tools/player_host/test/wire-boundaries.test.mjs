import assert from 'node:assert/strict';
import test from 'node:test';
import { parseDeliveredKnowledgeJson, compareSightingOrder } from '../knowledge.mjs';
import { reportedCostUsd, validateConfiguration } from '../host.mjs';
import { emptyKnowledge } from './delivery-scenario.mjs';
import { fact, model, route } from './host-scenario.mjs';

test('capability URLs require an explicit loopback port and exact capability path', () => {
  const token = 'a'.repeat(64);
  const broker_url = `http://127.0.0.1:80/cap/${token}`;
  assert.doesNotThrow(() => validateConfiguration({...route(), broker_url}, model.id, 'off'));
  for (const url of [`https://127.0.0.1:80/cap/${token}`, `http://localhost:80/cap/${token}`,
    `http://127.0.0.1/cap/${token}`, 'http://127.0.0.1:80', `${broker_url}?`, `${broker_url}#`,
    `http://user@127.0.0.1:80/cap/${token}`, `${broker_url}\n`]) {
    assert.throws(() => validateConfiguration({...route(), broker_url:url}, model.id, 'off'));
  }
  assert.throws(() => validateConfiguration({...route(), broker_url, api_key_env:'KEY'}, model.id, 'off'));
});

test('reported USD accepts finite non-negative JSON numbers only and writes plain decimal text', () => {
  for (const cost of ['0.25', '0', '1e-3', -0.25, Infinity, NaN, true, {}, []]) {
    assert.equal(reportedCostUsd([{cost}]), null, String(cost));
  }
  assert.equal(reportedCostUsd([{cost:2.3e-19}]), '0.00000000000000000023');
  assert.equal(reportedCostUsd([{cost:3.8e-05}]), '0.000038');
  assert.equal(reportedCostUsd([{cost:0}]), '0');
  assert.equal(reportedCostUsd([{cost:2}]), '2');
});

test('sighting order is numeric and rejects fractional, exponent and unsafe JSON literals', () => {
  assert.ok(compareSightingOrder([1, 10, 1], [1, 2, 999]) > 0);
  const value = {...emptyKnowledge(), version:'v1',
    commit:'a'.repeat(40), repository_id:'b'.repeat(40), facts:[fact('fact-a', {
      seen:{session:'s01', actor:'actor-10', step:1, order:[1, 10, 1]},
    })]};
  const json = JSON.stringify(value);
  assert.deepEqual(parseDeliveredKnowledgeJson(json), value);
  for (const literal of ['1.0','1.0000000000000001','1e2','9007199254740992','0','-1']) {
    assert.throws(() => parseDeliveredKnowledgeJson(json.replace('[1,10,1]', `[${literal},10,1]`)),
      /invalid-delivered-knowledge.*order/);
  }
});
