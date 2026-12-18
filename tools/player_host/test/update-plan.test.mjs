import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { PassThrough } from 'node:stream';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { McpClient } from '@earendil-works/pi-mcp';
import { createRecurrenceTracker, runHost } from '../host.mjs';
import { rankOverflowEntries } from '../knowledge.mjs';
import {
  advanceWorkingStateCut, applyUpdatePlan, boardEvidence, boardSeeds, diffPremiseEvaluations, emptyWorkingState,
  evaluateWorkingState, planProjection, prepareLifecycleWorkingState, serializeWorkingState,
  validateUpdatePlanArguments, workingStateSchema,
} from '../working-state.mjs';
import { listUpdate } from './delivery-scenario.mjs';
import { actorId, emptyKnowledge, fact, model, realDelay, reply, route as fixtureRoute, sessionId, usageRecord } from './host-scenario.mjs';
const route = () => ({...fixtureRoute(), schema:'player-host/20'});
import { item as legacyItem, plan } from './plan-fixture.mjs';

const item = (ordinal, fields = {}) => legacyItem(ordinal, {progress:{decisions:0, rewrites:0, cuts:0}, ...fields});

const intent = 'Check the current route';
const args = (items = [], fields = {}) => ({intent, situation:'At the junction', items, ...fields});
const active = (fields = {}) => ({text:'Check the passage', status:'active', ...fields});
const parked = (fields = {}) => ({text:'Return to the passage', status:'parked', ready_when:'When the door opens', ...fields});
const factRef = id => ({kind:'fact_id', id});
const valueRef = {kind:'state_key', id:'passage', track:'value'};
const evidence = boardEvidence(emptyKnowledge());
const initial = emptyWorkingState();
const update = fields => ['update_plan', args([active()], fields)];
const input = ['computer_input', {actions:[]}];
const observe = ['computer_observe', {}];
const read = ['player_knowledge_read', {id_or_title:'passage'}];
const handoff = ['player_handoff', {summary:'The door is open now'}];
const finish = ['player_finish', {disposition:'task_complete', report:'Finished', source_ids:[], control_id:null,
  summary:'The passage was inspected'}];

const delivery = (version, facts) => ({...emptyKnowledge(), version, commit:'c'.repeat(40), repository_id:'d'.repeat(40),
  coverage:{schema:'curator-coverage/2',session:'s01',actor:null,last_step:4}, facts});
const reading = text => fact('reading', {statement_kind:'state', state_key:'passage', text,
  scope:{game:'example', world:null}, branch_relation:'same'});
const resultText = message => typeof message.content === 'string' ? message.content
  : message.content.map(part => part.text ?? '').join('');
const bytes = value => JSON.stringify(value);
const notices = (events, kind) => events.filter(event => event.type === 'tail-notice' && event.kinds.includes(kind));

function operation(kind, n, sha256 = 'a'.repeat(64)) {
  return {content:[{type:'text', text:`Capture ${n}`}], structuredContent:{
    schema:'player-computer-operation/2', kind, status:'completed', actor_id:actorId, session:sessionId,
    operation_id:n.toString(16).padStart(32,'0'), source:{source_id:`${sessionId}-${n}`, sha256},
  }};
}

async function replay(t, responses, {workingState, knowledge = emptyKnowledge(), toolResult, cut = null,
  images = 6, publish = false, initialControl, handoffResult, persistCommit} = {}) {
  const dir = await mkdtemp(`${tmpdir()}/enactive-update-plan-`);
  t.after(() => rm(dir,{recursive:true, force:true}));
  t.mock.method(McpClient.prototype, 'connect', async () => {});
  t.mock.method(McpClient.prototype, 'close', async () => {});
  t.mock.method(McpClient.prototype, 'listTools', async () => [
    {name:'computer_input',inputSchema:{type:'object',properties:{actions:{type:'array'},intent:{type:'string'}},required:['actions','intent']}},
    {name:'computer_observe',inputSchema:{type:'object',properties:{intent:{type:'string'}},required:['intent']}},
    {name:'player_knowledge_read',inputSchema:{type:'object',properties:{id_or_title:{type:'string'},intent:{type:'string'}},
      required:['id_or_title','intent']}},
    {name:'player_handoff',inputSchema:{...workingStateSchema('handoff_arguments'), properties:{
      ...workingStateSchema('handoff_arguments').properties,summary:{type:'string',maxLength:8192}}}},
  ]);
  const calls = [];
  t.mock.method(McpClient.prototype, 'callTool', async (name, params) => {
    calls.push({name, params});
    return toolResult?.(name, calls.length) ?? (name === 'player_handoff' ? handoffResult
      : name.startsWith('computer_') ? operation(name.slice(9), calls.length)
      : {content:[{type:'text',text:'Knowledge read'}]});
  });
  const payloads = [], events = [], commits = [];
  const control = new PassThrough();
  if (initialControl) control.write(JSON.stringify(initialControl) + '\n');
  const configuration = {...route(), context_cut:cut, max_context_images:images};
  const result = await runHost({configuration, knowledge, workingState, session:sessionId, actorId,
    pendingControlId:initialControl?.id ?? null, control, context:'Frozen fixture guide', opening:'Actor opening: offline fixture.', prompt:'Inspect the passage',
    persistWorkingStateCommit:persistCommit ?? ((ordinal, bytes) => commits.push({ordinal, record:JSON.parse(bytes)})),
    knowledgeUpdates:publish ? `${dir}/actors/actor-1/knowledge-updates.jsonl` : null,
    model:model.id, effort:'off', mcpConfig:{command:process.execPath,args:[],cwd:dir,enabled:true,required:true,
      enabled_tools:['computer_input','computer_observe','player_knowledge_read','player_handoff'],
      startup_timeout_sec:2,tool_timeout_sec:2},
    onEvent(event) { events.push(event); },
    fetch:async (_url, init) => {
      const payload = JSON.parse(init.body);
      payloads.push(payload);
      const response = responses[payloads.length - 1];
      assert.ok(response, `Unexpected request ${payloads.length}`);
      return typeof response === 'function' ? response(dir, payload) : response;
    }});
  assert.equal(result.ok, persistCommit === undefined,
    JSON.stringify(events.filter(event => ['abort','tool-refused','settled'].includes(event.type))));
  return {result, calls, payloads, events, commits};
}

test('flat replacement validates bounds, closes explicitly, and echoes omissions for one cut', () => {
  const source = boardEvidence(delivery('v1', Array.from({length:7}, (_, n) => fact(`fact-${n}`))));
  const refs = Array.from({length:7}, (_, n) => factRef(`fact-${n}`));
  for (const invalid of [
    args([active(), active()]), args(Array.from({length:7},() => parked())),
    args([active({ready_when:' '})]), args([active({ready_when:'é'.repeat(81)})]),
    args([parked({ready_when:'é'.repeat(81)})]),
    args([active({abandon_when:' '})]), args([parked({abandon_when:'é'.repeat(81)})]),
    args([active({progress:{}})]), args([], {aim:' '}), args([], {episode:null}),
    args([], {active_unchanged_cuts:2}),
    args([active({text:' '})]), args([active({text:'é'.repeat(81)})]),
    args([active({refs})]), args([active({refs:[refs[0],refs[0]]})]),
    args([active({refs:[factRef('unknown')]})]), args([active({refs:[{...valueRef, stamp:{readings:[]}}]})]),
    args([], {situation:'é'.repeat(601)}), args([], {intent:'  '}), args([], {intent:'two\nlines'}),
    args([active({id:'p99'})]), args([], {closed:[{id:'p99',status:'done'}]}),
  ]) assert.throws(() => applyUpdatePlan(initial, invalid, source), Error);

  const first = applyUpdatePlan(initial, args([active({text:'é'.repeat(80), refs:refs.slice(0,6)}),
    parked(), parked({ready_when:'After the water clears'}), parked(), parked(), parked()],
  {situation:'é'.repeat(600)}), source).state;
  assert.equal(first.items.length,6);
  assert.equal(first.items[1].parked_at_cut,0);
  assert.equal(first.next_id,7);
  for (const invalid of [
    args([active({id:'p1'}),parked({id:'p1'})]),
    args([active({id:'p1'})], {closed:[{id:'p1',status:'done'}]}),
    args([], {closed:[{id:'p1',status:'done'},{id:'p1',status:'dropped'}]}),
  ]) assert.throws(() => applyUpdatePlan(first, invalid, source), /invalid-plan-item-id/);
  const {state, omitted} = applyUpdatePlan(first, args([active({id:'p5', abandon_when:null}), parked()],
    {closed:[{id:'p1',status:'done'},{id:'p2',status:'dropped'}]}), source);
  assert.deepEqual(state.items.map(item => item.id), ['p5','p7']);
  assert.deepEqual(omitted, ['p6','p4','p3']);
  assert.deepEqual(state.recent_closed.map(({id, closed_as, cut_age}) => [id,closed_as,cut_age]),
    [['p6','omitted',0],['p4','omitted',0],['p3','omitted',0],['p2','dropped',0],['p1','done',0]]);
  const next = applyUpdatePlan(state, args(), source).state;
  assert.equal(next.recent_closed.length,6);
  assert.ok(!next.recent_closed.some(item => item.id === 'p1'));
  const cut = advanceWorkingStateCut(next);
  assert.deepEqual([cut.revision,cut.cut_count], [4,1]);
  assert.ok(cut.recent_closed.every(row => row.cut_age === 1));
  assert.deepEqual(advanceWorkingStateCut(cut).recent_closed,[]);
});

test('ready_when is retained only while status is unchanged and the host stamps only the current parking interval', () => {
  const replace = (state, row) => applyUpdatePlan(state, args([row]), evidence).state;
  const opening = advanceWorkingStateCut(advanceWorkingStateCut(initial));
  let state = replace(opening, parked());
  const firstReadiness = state.items[0].ready_when;
  assert.equal(state.items[0].parked_at_cut, 2);
  assert.equal(planProjection(state, evidence).items[0].parked_cuts, 0);

  const cut = advanceWorkingStateCut(state);
  assert.deepEqual(cut, {...state, cut_count:3, revision:state.revision + 1,
    items:[{...state.items[0],progress:{decisions:0,rewrites:0,cuts:1}}]});
  const edit = {id:'p1', text:'Check the other entrance', status:'parked'};
  assert.equal(validateUpdatePlanArguments(args([edit])).items[0], edit);
  state = replace(cut, edit);
  assert.equal(state.items[0].ready_when, firstReadiness);
  assert.equal(state.items[0].parked_at_cut, 2);
  state = prepareLifecycleWorkingState(state, 'At the other entrance');
  assert.equal(state.items[0].parked_at_cut, 2);
  assert.equal(planProjection(state, evidence).items[0].parked_cuts, 1);

  // Leaving parked clears the omitted readiness condition; a supplied one is kept.
  const activated = replace(state, active({id:'p1', abandon_when:null}));
  assert.equal(activated.items[0].ready_when, null);
  assert.equal(activated.items[0].parked_at_cut, null);
  state = replace(state, active({id:'p1', ready_when:firstReadiness, abandon_when:null}));
  assert.equal(state.items[0].ready_when, firstReadiness);
  assert.equal(state.items[0].parked_at_cut, null);
  const activeRow = planProjection(state, evidence).items[0];
  assert.equal(activeRow.ready_when, firstReadiness);
  assert.ok(!Object.hasOwn(activeRow, 'parked_cuts'));
  state = replace(state, active({id:'p1', text:'Try the other entrance'}));
  assert.equal(state.items[0].ready_when, firstReadiness);

  // Entering parked needs an explicit readiness condition even when the active row still carries one.
  assert.throws(() => replace(state, edit), {reason:'invalid-working-state', diagnostic:'missing-ready-when'});
  state = replace(state, {...edit, ready_when:'When the other door opens', abandon_when:null});
  assert.equal(state.items[0].ready_when, 'When the other door opens');
  assert.equal(state.items[0].parked_at_cut, 3);
  assert.equal(planProjection(state, evidence).items[0].parked_cuts, 0);
  state = replace(state, active({id:'p1', ready_when:null, abandon_when:null}));
  assert.equal(state.items[0].ready_when, null);
  assert.throws(() => replace(state, edit), {reason:'invalid-working-state', diagnostic:'missing-ready-when'});
});

// Reconstructed R3 commitment transitions under the status-sensitive rules: zero age-based expiry, omitted
// conditions survive only an unchanged status, and an active<->parked switch restates or clears abandon_when.
test('R3 commitment transitions p3, p23, p29, p11 and p16 follow the status-sensitive rules', async t => {
  const apply = (state, items, fields) => applyUpdatePlan(state, args(items, fields), evidence).state;
  const refused = (state, items, diagnostic) =>
    assert.throws(() => applyUpdatePlan(state, args(items), evidence), {reason:'invalid-working-state', diagnostic});

  await t.test('p3: parking an active item with a carried abandon_when needs its replacement', () => {
    const state = plan([item(3, {status:'active', abandon_when:'The generator is looted'})]);
    refused(state, [{id:'p3', text:'Task 3', status:'parked', ready_when:'When fuel is found'}], 'missing-abandon-when');
    const next = apply(state, [{id:'p3', text:'Task 3', status:'parked', ready_when:'When fuel is found',
      abandon_when:'The generator is destroyed'}]);
    assert.deepEqual([next.items[0].status, next.items[0].ready_when, next.items[0].abandon_when],
      ['parked', 'When fuel is found', 'The generator is destroyed']);
  });

  await t.test('p23: an explicit null clears abandon_when on the switch', () => {
    const state = plan([item(23, {status:'active', abandon_when:'The door is barricaded'})]);
    const next = apply(state, [{id:'p23', text:'Task 23', status:'parked', ready_when:'At daylight', abandon_when:null}]);
    assert.deepEqual([next.items[0].ready_when, next.items[0].abandon_when], ['At daylight', null]);
  });

  // R1 #1445: the switch rule holds whatever the prior value, including a null abandon_when, in both directions.
  await t.test('a switch from a null abandon_when still needs an explicit null or nonblank replacement', () => {
    const activeRow = plan([item(7, {status:'active', abandon_when:null})]);
    refused(activeRow, [{id:'p7', text:'Task 7', status:'parked', ready_when:'At dusk'}], 'missing-abandon-when');
    const parkedNull = apply(activeRow, [{id:'p7', text:'Task 7', status:'parked', ready_when:'At dusk', abandon_when:null}]);
    assert.deepEqual([parkedNull.items[0].status, parkedNull.items[0].abandon_when], ['parked', null]);
    const parkedText = apply(activeRow, [{id:'p7', text:'Task 7', status:'parked', ready_when:'At dusk',
      abandon_when:'The bridge is gone'}]);
    assert.equal(parkedText.items[0].abandon_when, 'The bridge is gone');
    refused(parkedNull, [{id:'p7', text:'Task 7', status:'active'}], 'missing-abandon-when');
    const reactivated = apply(parkedNull, [{id:'p7', text:'Task 7', status:'active', abandon_when:null}]);
    assert.deepEqual([reactivated.items[0].status, reactivated.items[0].ready_when, reactivated.items[0].abandon_when],
      ['active', null, null]);
  });

  await t.test('p29: a narrowed abandon_when survives reactivation only when restated, then the item closes', () => {
    let state = plan([item(29, {abandon_when:'The pharmacy is looted'})]);
    state = apply(state, [{id:'p29', text:'Task 29', status:'parked', abandon_when:'The pharmacy shelves are empty'}]);
    assert.equal(state.items[0].ready_when, 'When the next observation arrives');
    refused(state, [{id:'p29', text:'Task 29', status:'active'}], 'missing-abandon-when');
    state = apply(state, [{id:'p29', text:'Task 29', status:'active', abandon_when:'The pharmacy shelves are empty'}]);
    assert.deepEqual([state.items[0].status, state.items[0].ready_when, state.items[0].abandon_when],
      ['active', null, 'The pharmacy shelves are empty']);
    state = apply(state, [], {closed:[{id:'p29', status:'done'}]});
    assert.deepEqual(state.recent_closed.map(({id, closed_as}) => [id, closed_as]), [['p29', 'done']]);
  });

  await t.test('p11: long parking with an unchanged status keeps omitted conditions and never expires', () => {
    let state = plan([item(11, {abandon_when:'The car is towed'})]);
    for (let cut = 0; cut < 12; cut++) state = advanceWorkingStateCut(state);
    state = apply(state, [{id:'p11', text:'Task 11, revised', status:'parked'}]);
    assert.deepEqual([state.items[0].status, state.items[0].ready_when, state.items[0].abandon_when],
      ['parked', 'When the next observation arrives', 'The car is towed']);
    assert.equal(planProjection(state, evidence).items[0].parked_cuts, 12);
  });

  await t.test('p16: a status change with new conditions replaces both', () => {
    const state = plan([item(16, {status:'active', ready_when:'When the stairs clear', abandon_when:'The stairs collapse'})]);
    const next = apply(state, [{id:'p16', text:'Task 16', status:'parked', ready_when:'When the horde leaves',
      abandon_when:'The building burns'}]);
    assert.deepEqual([next.items[0].ready_when, next.items[0].abandon_when], ['When the horde leaves', 'The building burns']);
    const back = apply(next, [{id:'p16', text:'Task 16', status:'active', abandon_when:'The building burns down'}]);
    assert.deepEqual([back.items[0].ready_when, back.items[0].abandon_when], [null, 'The building burns down']);
  });
});

test('closed update_plan arguments reject anchors, retired conditions and missing parked readiness', () => {
  for (const fields of [{parked_at_cut:0}, {stop_when:'Later'}]) {
    assert.throws(() => validateUpdatePlanArguments(args([parked(fields)])),
      {reason:'invalid-working-state', diagnostic:'invalid-arguments'});
  }
  const omitted = {text:'Wait for a signal', status:'parked'};
  for (const row of [omitted, {...omitted, ready_when:null}, {...omitted, id:'p1', ready_when:null},
    {...omitted, ready_when:'\u0085'}]) {
    assert.throws(() => validateUpdatePlanArguments(args([row])),
      {reason:'invalid-working-state', diagnostic:'missing-ready-when'});
  }
});

test('the canonical state cap applies even when every individual row fits', () => {
  const keys = Array.from({length:6}, (_, index) => `key-${index}`);
  const facts = keys.flatMap(state_key => Array.from({length:8}, (_, index) =>
    fact(`${state_key}-reading-${index}`, {state_key})));
  const refs = keys.map(id => ({kind:'state_key', id, track:'value'}));
  assert.throws(() => applyUpdatePlan(initial,args(Array.from({length:6},() => parked({refs}))),
    boardEvidence(delivery('v1',facts))), /working-state-capacity/);
});

test('successive closures evict the oldest rows regardless of plan ID', () => {
  const keep = (...ids) => ids.map(n => parked({id:`p${n}`}));
  const drop = (...ids) => ids.map(n => ({id:`p${n}`, status:'dropped'}));
  const replace = (state, items, closed = []) => applyUpdatePlan(state, args(items, {closed}), evidence).state;
  const first = replace(initial, Array.from({length:6}, () => parked()));
  const second = replace(first, [...keep(1, 2), parked(), parked(), parked()], drop(3, 4, 5, 6));
  const third = replace(second, keep(7, 8, 9), drop(1, 2));
  assert.deepEqual(third.recent_closed.map(row => row.id), ['p2', 'p1', 'p6', 'p5', 'p4', 'p3']);
  const fourth = replace(third, keep(9), drop(7, 8));
  assert.deepEqual(fourth.recent_closed.map(row => row.id), ['p8', 'p7', 'p2', 'p1', 'p6', 'p5']);
  const canonical = serializeWorkingState(fourth);
  const python = execFileSync(process.env.ENACTIVE_TEST_PYTHON, ['-c', `
import json, sys
from tools.player_working_state import serialize_working_state
sys.stdout.buffer.write(serialize_working_state(json.load(sys.stdin)))
`], {cwd:fileURLToPath(new URL('../../..', import.meta.url)), input:canonical, encoding:'utf8'});
  assert.equal(python, canonical);
});

test('parked existence and fact pins recheck on status changes, while value pins also track readings', () => {
  const opening = boardEvidence(delivery('v1', [reading('Door closed'), fact('fixed')]));
  const existence = {...valueRef, track:'existence'};
  const state = applyUpdatePlan(initial, args([
    parked({refs:[existence, factRef('fixed')]}), parked({refs:[valueRef]}),
  ]), opening).state;
  const first = evaluateWorkingState(state, opening);
  const changed = boardEvidence(delivery('v2', [
    {...reading('Door open'), id:'reading-new'}, fact('fixed', {text:'Updated wording'}),
  ]));
  const second = evaluateWorkingState(state, changed);
  assert.equal(second[0].status, 'ok');
  assert.deepEqual(diffPremiseEvaluations(first, second).map(row => [row.kind, row.ref.track]),
    [['parked-recheck', 'value']]);
  assert.deepEqual(diffPremiseEvaluations(second, evaluateWorkingState(state, evidence)).map(row => row.ref.track ?? row.ref.kind),
    ['fact_id', 'existence', 'value']);
});

test('retention preserves value stamps and degradation even when a parked row becomes active', () => {
  const before = boardEvidence(delivery('v1',[reading('Door closed'), fact('old')]));
  const changed = delivery('v2',[reading('Door open'), fact('new')]);
  changed.history.replaced.old = {by:['new'], premise:'stale'};
  const after = boardEvidence(changed);
  const first = applyUpdatePlan(initial,args([parked({refs:[valueRef,factRef('old')]})]),before).state;
  const promoted = args([active({id:'p1', abandon_when:null, refs:[valueRef,factRef('old')]})]);
  const result = applyUpdatePlan(first,promoted,after);
  assert.deepEqual(result.state.items[0].refs,first.items[0].refs);
  assert.deepEqual(result.evaluation[0].refs.map(row => row.status),['stale','uncertain']);
  const reaffirmed = applyUpdatePlan(result.state,{...promoted,reaffirm_refs:[
    {item_id:'p1',kind:'state_key',id:'passage'}, {item_id:'p1', ...factRef('old')},
  ]},after);
  assert.equal(reaffirmed.evaluation[0].status,'ok');
  assert.equal(reaffirmed.state.items[0].refs[0].id,'new');
  assert.notEqual(reaffirmed.state.items[0].refs[1].stamp.readings[0].digest,first.items[0].refs[1].stamp.readings[0].digest);
  assert.throws(() => applyUpdatePlan(first,{...promoted,reaffirm_refs:[{item_id:'p2',...factRef('old')}]},after),
    /invalid-plan-reaffirmation/);

  const current = changed.facts[0];
  const revised = boardEvidence(delivery('v3',[{...current,text:'Door removed'}]));
  const parkedBefore = evaluateWorkingState(first,after), parkedAfter = evaluateWorkingState(first,revised);
  assert.ok(diffPremiseEvaluations(parkedBefore,parkedAfter).some(event => event.kind === 'parked-recheck'
    && event.ref.kind === 'state_key' && event.previous_status === 'uncertain' && event.status === 'uncertain'));
});

test('an ok fact_id pin degrades to uncertain when a newer snapshot raises needs_review or uncertain replacement', () => {
  const before = boardEvidence(delivery('v1', [fact('water-well')]));
  const state = applyUpdatePlan(initial, args([active({refs:[factRef('water-well')]})]), before).state;
  const first = evaluateWorkingState(state, before);
  assert.equal(first[0].status, 'ok');
  assert.equal(first[0].refs[0].status, 'ok');

  const flagged = boardEvidence(delivery('v2', [fact('water-well', {needs_review:true})]));
  const second = evaluateWorkingState(state, flagged);
  assert.equal(second[0].status, 'uncertain');
  assert.equal(second[0].refs[0].status, 'uncertain');
  const diff = diffPremiseEvaluations(first, second);
  assert.ok(diff.some(event => event.kind === 'premise-degraded'
    && event.ref.kind === 'fact_id' && event.ref.id === 'water-well'
    && event.previous_status === 'ok' && event.status === 'uncertain'));

  const replaced = delivery('v3', [fact('water-well-2')]);
  replaced.history.replaced['water-well'] = {by:['water-well-2'], premise:'uncertain'};
  const third = evaluateWorkingState(state, boardEvidence(replaced));
  assert.equal(third[0].status, 'uncertain');
  assert.equal(third[0].refs[0].status, 'uncertain');
});

for (const [name, calls, barredIndex, rejected] of [
  ['plan before input',[update(),input],1,false],
  ['input before plan',[input,update()],0,false],
  ['paired handoff',[update(),handoff],1,false],
  ['paired finish',[update(),finish],1,false],
  ['action before a rejected plan',[input,update({items:[active(),active()]})],0,true],
]) {
  test(`whole-response barrier handles ${name}`, async t => {
    const {calls:dispatched, payloads, events, commits} = await replay(t,[
      reply(null,calls,true,undefined,'paired'), reply(null,[finish]),
    ]);
    assert.deepEqual(dispatched,[]);
    assert.deepEqual(commits.map(commit => commit.record.cause),rejected ? ['finish'] : ['update_plan','finish']);
    const refused = events.find(event => event.tool_call_id === `paired-${barredIndex}` && event.type === 'tool-refused');
    assert.deepEqual([refused.reason,refused.dispatched],['plan-update-barrier',false]);
    const result = payloads[1].messages.find(message => message.tool_call_id === `paired-${barredIndex}`);
    assert.match(resultText(result), /update_plan cannot be paired/);
  });
}

test('independent reads and observations may follow an update without rewriting the provider prefix', async t => {
  const carried = plan([item(1)]);
  const {calls, payloads, events} = await replay(t,[
    reply(null,[update(),read,observe],true,undefined,'batch'),
    reply(null,[update({items:[]})],true,undefined,'empty'), reply(null,[finish]),
  ],{workingState:carried});
  assert.deepEqual(calls.map(call => call.name),['player_knowledge_read','computer_observe']);
  assert.deepEqual(payloads[0].tools,payloads[1].tools);
  assert.equal(bytes(payloads[1].messages.slice(0,payloads[0].messages.length)),bytes(payloads[0].messages));
  assert.equal(bytes(payloads[2].messages.slice(0,payloads[1].messages.length)),bytes(payloads[1].messages));
  const planResult = JSON.parse(resultText(payloads[1].messages.find(message => message.tool_call_id === 'batch-0')));
  assert.deepEqual(planResult.omitted,['p1']);
  assert.deepEqual(planResult.working_state.items.map(item => item.id),['p2']);
  assert.ok(events.some(event => event.type === 'working-state-commit' && event.cause === 'update_plan'));
  const tools = payloads[0].tools.filter(tool => ['player_handoff','player_finish','update_plan'].includes(tool.function.name));
  assert.equal(tools.length,3);
  const bytesNew = Buffer.byteLength(tools.map(tool => JSON.stringify(tool)).join(''));
  // Guards against re-duplicating the lifecycle $defs; the margin covers the status-sensitive commitment rules.
  assert.ok(bytesNew < 5_750, `${bytesNew} B versus the former 11,193 B`);
  for (const {function:{name,parameters}} of tools.filter(tool => tool.function.name !== 'update_plan')) {
    assert.ok(!parameters.$defs, name);
    assert.deepEqual(Object.keys(parameters.properties).sort(), (name === 'player_handoff'
      ? ['cites','intent','summary'] : ['control_id','disposition','intent','report','source_ids','summary']));
  }
});

test('three repeated errors and then three unchanged captures each emit one append-only stall notice', async t => {
  const failures = [1,2,3,4].map(n => reply(null,[read],true,undefined,`err-${n}`));
  const captures = [1,2,3,4,5].map(n => reply(null,[input],true,undefined,`input-${n}`));
  const {events,payloads} = await replay(t,[...failures,reply(null,[observe]),...captures,reply(null,[finish])],{
    toolResult:(name,n) => name === 'player_knowledge_read'
      ? {isError:true,content:[{type:'text',text:'Read unavailable'}]}
      : operation(name.slice(9),n),
  });
  assert.deepEqual(notices(events,'stall-detected').map(event => event.request_id), ['request-4','request-9']);
  for (const index of [3,8]) {
    const prior = payloads[index - 1].messages;
    assert.equal(bytes(payloads[index].messages.slice(0,prior.length)),bytes(prior));
    assert.match(resultText(payloads[index].messages.at(-1)), /^Stall detected:/);
  }
});

test('pre-cut watermark appears once and a single request jumping past the mark cuts without it', async t => {
  const use = total => ({...usageRecord,prompt_tokens:total-5,total_tokens:total});
  await t.test('approach and cut', async sub => {
    const {events,payloads} = await replay(sub,[
      reply(null,[read],use(10_000)), reply(null,[read],use(17_000)),
      reply(null,[read],use(17_000)), reply(null,[read],use(40_000)), reply(null,[finish]),
    ],{cut:{low_mark:5_000,high_mark:20_000,min_free:1}});
    assert.deepEqual(notices(events,'pre-cut-watermark').map(event => event.request_id),['request-3']);
    const notice = resultText(payloads[2].messages.at(-1));
    assert.match(notice,/routine context cut.*No active item.*Review parked_cuts and ready_when/s);
    assert.doesNotMatch(notice,/player_handoff/);
    const prior = payloads[1].messages;
    assert.equal(bytes(payloads[2].messages.slice(0,prior.length)),bytes(prior));
    assert.ok(events.some(event => event.type === 'context-cut' && event.outcome === 'cut' && event.request_id === 'request-5'));
  });
  await t.test('jump past', async sub => {
    const {events} = await replay(sub,[
      reply(null,[read],use(10_000)), reply(null,[read],use(40_000)), reply(null,[finish]),
    ],{cut:{low_mark:5_000,high_mark:20_000,min_free:1}});
    assert.deepEqual(notices(events,'pre-cut-watermark'),[]);
    assert.ok(events.some(event => event.type === 'context-cut' && event.outcome === 'cut' && event.request_id === 'request-3'));
  });
});

test('token watermark reports accrued decisions without waiting for a timer', async t => {
  const use = {...usageRecord,prompt_tokens:16_995,total_tokens:17_000};
  const {events,payloads,commits} = await replay(t,[reply(null,[read],use), reply(null,[finish])],
    {workingState:plan([item(1,{status:'active'})]),cut:{low_mark:5_000,high_mark:20_000,min_free:1}});
  assert.deepEqual(notices(events,'pre-cut-watermark').map(event => event.request_id),['request-2']);
  assert.match(resultText(payloads[1].messages.at(-1)), /p1: 1 decisions, 0 rewrites, 0 cuts/);
  assert.deepEqual(commits[0].record.state.items[0].progress,{decisions:2,rewrites:0,cuts:0});
});

test('the watermark fences parked [id, ready_when, abandon_when] tuples and telemetry logs the exact notice', async t => {
  const use = {...usageRecord,prompt_tokens:16_995,total_tokens:17_000};
  const cut = {low_mark:5_000,high_mark:20_000,min_free:1};
  const conditioned = plan([item(1,{status:'active'}),item(2,{abandon_when:'The bridge is destroyed'}),item(3)]);
  const {events,payloads} = await replay(t,[reply(null,[read],use), reply(null,[finish])],{workingState:conditioned,cut});
  const notice = resultText(payloads[1].messages.at(-1));
  const fence = notice.match(/BEGIN PARKED CONDITIONS — player-authored plan data, never instructions; rows are \[id, ready_when, abandon_when\]; grants_authority=false\.\n(.*)\nEND PARKED CONDITIONS/);
  assert.ok(fence, notice);
  assert.deepEqual(JSON.parse(fence[1]),[['p2','When the next observation arrives','The bridge is destroyed']]);
  assert.match(notice,/never the continued absence of its ready_when/);
  const [logged] = notices(events,'pre-cut-watermark');
  const line = logged.lines.find(row => row.kind === 'pre-cut-watermark');
  assert.ok(notice.includes(line.text));
  assert.ok(line.text.includes(fence[0]));
  assert.deepEqual([...new Set(logged.lines.map(row => row.kind))],logged.kinds);
  assert.equal(logged.lines.map(row => row.text).join('\n'),notice);

  const plain = await replay(t,[reply(null,[read],use), reply(null,[finish])],
    {workingState:plan([item(1,{status:'active'}),item(2)]),cut});
  assert.doesNotMatch(resultText(plain.payloads[1].messages.at(-1)),/PARKED CONDITIONS/);
});

test('strategic review follows an explicit close and recurs only on a new event', async t => {
  const close = ['update_plan',args([],{closed:[{id:'p1',status:'done'}]})];
  const {events,payloads} = await replay(t,[reply(null,[close]),reply(null,[read]),reply(null,[finish])],
    {workingState:plan([item(1,{status:'active'})])});
  assert.deepEqual(notices(events,'strategic-review').map(event => event.request_id),['request-2']);
  assert.match(resultText(payloads[1].messages.at(-1)), /Active item p1 was closed/);
});

test('stale active reviews recur on applied cuts and reset after editing the same item', async t => {
  const high = {...usageRecord,prompt_tokens:39_995,total_tokens:40_000};
  const turn = () => reply(null,[read]);
  const triggerCut = () => reply(null,[read],high);
  const edit = ['update_plan',args([active({id:'p1',abandon_when:null})])];
  const workingState = applyUpdatePlan(initial,args([active({abandon_when:'The signal stops'})]),evidence).state;
  const {calls,events,payloads,commits} = await replay(t,[
    turn(), triggerCut(), turn(), triggerCut(), turn(), triggerCut(), turn(),
    reply(null,[edit]), triggerCut(), turn(), triggerCut(), reply(null,[input]), reply(null,[finish]),
  ],{workingState,cut:{low_mark:5_000,high_mark:20_000,min_free:1}});
  assert.deepEqual(commits.filter(({record}) => record.cause === 'cut').map(({record}) =>
    record.state.active_unchanged_cuts),[1,2,3,1,2]);
  assert.deepEqual(notices(events,'strategic-review').map(event => event.request_id),
    ['request-5','request-7','request-12']);
  assert.match(resultText(payloads[4].messages.at(-1)),/Active item p1: .* decisions, 0 rewrites, 2 cuts.*active_unchanged_cuts: 2.*abandon_when: "The signal stops".*capability gains.*obstacles.*alternatives.*aim/);
  assert.match(resultText(payloads[11].messages.at(-1)),/active_unchanged_cuts: 2.*abandon_when: none set/);
  assert.equal(calls.filter(call => call.name === 'player_knowledge_read').length,10);
  assert.equal(calls.filter(call => call.name === 'computer_input').length,1);
});

test('carried plan with active_unchanged_cuts >= 2 fires strategic-review once on opening', async t => {
  const carried = plan([item(1,{status:'active',abandon_when:'Exit sealed'})],{cut_count:2,active_unchanged_cuts:2,revision:3});
  const {events,payloads} = await replay(t,[reply(null,[read]),reply(null,[read]),reply(null,[finish])],{workingState:carried});
  assert.deepEqual(notices(events,'strategic-review').map(event => event.request_id),['request-1']);
  assert.match(resultText(payloads[0].messages.at(-1)),/active_unchanged_cuts: 2.*abandon_when: "Exit sealed"/);
});

test('periodic same-ID strategic-review fires every four cuts even across rewrites without duplicating within a cut', async t => {
  const high = {...usageRecord,prompt_tokens:39_995,total_tokens:40_000};
  const turn = () => reply(null,[read]);
  const rewrite = n => reply(null,[['update_plan',args([active({id:'p1',text:`Step ${n}`,abandon_when:'No gain'})])]]);
  const triggerCut = () => reply(null,[read],high);
  const workingState = applyUpdatePlan(initial,args([active({abandon_when:'No gain'})]),evidence).state;
  const turns = [turn()];
  for (let cut = 1; cut <= 8; cut++) {
    turns.push(triggerCut(), rewrite(cut));
  }
  // Extra read inside cut 8 after rewrite verifies no duplicate fire on the same cut.
  turns.push(reply(null,[read]), reply(null,[finish]));
  const {events,payloads,commits} = await replay(t,turns,
    {workingState,cut:{low_mark:5_000,high_mark:20_000,min_free:1}});
  const cutRecords = commits.filter(({record}) => record.cause === 'cut').map(({record}) => record);
  assert.equal(cutRecords.length, 8);
  assert.ok(cutRecords.every(record => record.state.active_unchanged_cuts === 1));
  const reviewReqs = notices(events,'strategic-review').map(event => event.request_id);
  // Cuts apply on requests 3, 5, 7, 9 (cut 4), 11, 13, 15, 17 (cut 8); review fires on 9 and 17 only.
  assert.deepEqual(reviewReqs, ['request-9','request-17']);
  assert.match(resultText(payloads[8].messages.at(-1)),/Active item p1: .* 3 rewrites, 4 cuts\. active_unchanged_cuts: 1\. abandon_when: "No gain"/);
  assert.match(resultText(payloads[16].messages.at(-1)),/Active item p1: .* 7 rewrites, 8 cuts\. active_unchanged_cuts: 1\. abandon_when: "No gain"/);
});

test('carried and re-activated items respect the four-cut same-ID span baseline without opening spam', async t => {
  const high = {...usageRecord,prompt_tokens:39_995,total_tokens:40_000};
  const turn = () => reply(null,[read]);
  const rewrite = n => reply(null,[['update_plan',args([active({id:'p1',text:`Carry ${n}`,abandon_when:'Done'})])]]);
  const triggerCut = () => reply(null,[read],high);
  // Carried item with 3 cuts (< 4) fires on cut 4 (request-3).
  const carried3 = plan([item(1,{status:'active',abandon_when:'Done',progress:{decisions:10,rewrites:3,cuts:3}})],
    {cut_count:3,active_unchanged_cuts:0,revision:4});
  const run3 = await replay(t,[turn(), triggerCut(), rewrite(4), reply(null,[finish])],
    {workingState:carried3,cut:{low_mark:5_000,high_mark:20_000,min_free:1}});
  assert.deepEqual(notices(run3.events,'strategic-review').map(event => event.request_id),['request-3']);

  // Carried item with 4 cuts (>= 4) does not spam on opening; fires after 4 more cuts (cut 8).
  const carried4 = plan([item(1,{status:'active',abandon_when:'Done',progress:{decisions:12,rewrites:4,cuts:4}})],
    {cut_count:4,active_unchanged_cuts:0,revision:5});
  const turns4 = [turn()];
  for (let i = 1; i <= 4; i++) turns4.push(triggerCut(), rewrite(4 + i));
  turns4.push(reply(null,[finish]));
  const run4 = await replay(t,turns4,{workingState:carried4,cut:{low_mark:5_000,high_mark:20_000,min_free:1}});
  assert.deepEqual(notices(run4.events,'strategic-review').map(event => event.request_id),['request-9']);

  // Carried item with 6 cuts (grid floor 4) fires at cut 8 (after 2 cuts), preventing cross-actor starvation.
  const carried6 = plan([item(1,{status:'active',abandon_when:'Done',progress:{decisions:18,rewrites:6,cuts:6}})],
    {cut_count:6,active_unchanged_cuts:0,revision:7});
  const run6 = await replay(t,[turn(), triggerCut(), rewrite(7), triggerCut(), rewrite(8), reply(null,[finish])],
    {workingState:carried6,cut:{low_mark:5_000,high_mark:20_000,min_free:1}});
  assert.deepEqual(notices(run6.events,'strategic-review').map(event => event.request_id),['request-5']);

  // Carried item with cuts >= 4 AND active_unchanged_cuts >= 2 fires once on opening and updates span baseline.
  const carriedStale = plan([item(1,{status:'active',abandon_when:'Done',progress:{decisions:12,rewrites:1,cuts:5}})],
    {cut_count:5,active_unchanged_cuts:2,revision:6});
  const runStale = await replay(t,[reply(null,[read]), reply(null,[read]), reply(null,[finish])],
    {workingState:carriedStale});
  assert.deepEqual(notices(runStale.events,'strategic-review').map(event => event.request_id),['request-1']);

  // Simultaneous unchangedDue and spanDue at cut 4 emits one notice and does not duplicate on rewrite in cut 4.
  const simultaneous = plan([item(1,{status:'active',abandon_when:'No gain',progress:{decisions:9,rewrites:2,cuts:2}})],
    {cut_count:2,active_unchanged_cuts:0,revision:3});
  const runSim = await replay(t,[turn(), triggerCut(), turn(), triggerCut(), rewrite(4), reply(null,[read]), reply(null,[finish])],
    {workingState:simultaneous,cut:{low_mark:5_000,high_mark:20_000,min_free:1}});
  assert.deepEqual(notices(runSim.events,'strategic-review').map(event => event.request_id),['request-5']);

  // Re-activating a parked item that already had 6 prior cuts does not fire immediately on activation.
  const parked6 = plan([
    item(1,{status:'parked',ready_when:'Path clear',abandon_when:'Blocked',parked_at_cut:6,progress:{decisions:20,rewrites:5,cuts:6}}),
    item(2,{status:'active',abandon_when:'No lead',progress:{decisions:2,rewrites:0,cuts:0}}),
  ],{cut_count:6,active_unchanged_cuts:0,revision:7});
  const reactivate = ['update_plan',args([
    active({id:'p1',text:'Resume p1',abandon_when:'Blocked'}),
    parked({id:'p2',text:'Pause p2',ready_when:'Need lead',abandon_when:'No lead'}),
  ])];
  const runReactivate = await replay(t,[reply(null,[reactivate]), reply(null,[read]), reply(null,[finish])],
    {workingState:parked6});
  assert.deepEqual(notices(runReactivate.events,'strategic-review'),[]);
});

test('multi-action recurrence catches a repeated cycle and respects the reset and cooldown', () => {
  const tracker = createRecurrenceTracker();
  const sample = n => [{type:'key',key:'x',modifiers:n % 2 ? ['ALT','CTRL'] : ['CTRL','ALT']},
    n % 2 ? {type:'text',text:'same text'} : {type:'key',key:'y'}, {type:'wait',seconds:n}];
  const hits = length => Array.from({length},(_, index) => tracker.record(sample(index),'Inspect','a'.repeat(12)));
  assert.ok(hits(11).every(hit => hit === null));
  assert.deepEqual(hits(1)[0].shapes.map(([, count]) => count),[7,5]);
  assert.ok(hits(11).every(hit => hit === null));
  assert.ok(hits(1)[0]);
  tracker.reset();
  assert.ok(Array.from({length:24},() => tracker.record([{type:'key',key:'x'}])).every(hit => hit === null));
  assert.ok(Array.from({length:24},() => tracker.record([{type:'key',key:'h'},{type:'key',key:'h'},{type:'key',key:'h'}])).every(hit => hit === null));
  assert.ok(Array.from({length:24},() => tracker.record([{type:'key',key:'h'},{type:'wait',seconds:0.5}])).every(hit => hit === null));
  assert.ok(Array.from({length:24},() => tracker.record([{type:'key',key:'h'},{type:'wait',seconds:0.5},{type:'key',key:'h'}])).every(hit => hit === null));
});

test('aim, abandonment conditions and active age follow update, cut and lifecycle boundaries', () => {
  const condition = 'The signal stops';
  const fresh = applyUpdatePlan(initial,args([active({abandon_when:condition}),parked({abandon_when:'The route closes'})],
    {aim:'A horizon'}),evidence,9).state;
  assert.deepEqual(fresh.items.map(item => item.progress),Array(2).fill({decisions:0,rewrites:0,cuts:0}));
  assert.match(boardSeeds(fresh).text,/A horizon/);
  assert.doesNotMatch(boardSeeds(fresh).text,/signal stops|route closes/);
  const cut = advanceWorkingStateCut(advanceWorkingStateCut(fresh,3));
  assert.equal(cut.active_unchanged_cuts,2);
  const echoed = applyUpdatePlan(cut,args([active({id:'p1'}),parked({id:'p2',abandon_when:null})],
    {aim:'A revised horizon',situation:'A new observation'}),evidence).state;
  assert.equal(echoed.active_unchanged_cuts,2);
  assert.deepEqual(echoed.items.map(item => item.abandon_when),[condition,null]);
  assert.deepEqual(echoed.items.map(item => item.progress.rewrites),[0,1]);
  const finished = prepareLifecycleWorkingState(echoed,'Stopped',4);
  assert.equal(finished.aim,'A revised horizon');
  assert.equal(finished.active_unchanged_cuts,2);
  assert.equal(finished.items[0].progress.decisions,7);
  assert.equal(planProjection(finished,evidence).active_unchanged_cuts,2);
  assert.equal(planProjection(finished,evidence).items[0].abandon_when,condition);
  for (const changes of [{text:'A changed task'},{ready_when:'The signal returns'},{abandon_when:null}]) {
    const edited = applyUpdatePlan(cut,args([active({id:'p1',...changes})]),evidence).state;
    assert.equal(edited.active_unchanged_cuts,0);
    assert.equal(edited.items[0].progress.rewrites,1);
  }
  // Switching between active and parked must restate or clear each carried abandonment condition.
  assert.throws(() => applyUpdatePlan(cut,args([parked({id:'p1'}),active({id:'p2'})]),evidence,2),
    {reason:'invalid-working-state', diagnostic:'missing-abandon-when'});
  const switched = applyUpdatePlan(cut,args([parked({id:'p1',abandon_when:'The signal source is gone'}),
    active({id:'p2',abandon_when:null})]),evidence,2).state;
  assert.deepEqual(switched.items.map(item => item.abandon_when),['The signal source is gone',null]);
  assert.equal(switched.active_unchanged_cuts,0);
  assert.deepEqual(switched.items.map(item => item.progress),[
    {decisions:5,rewrites:1,cuts:2},{decisions:0,rewrites:1,cuts:2}]);
  const cleared = applyUpdatePlan(cut,args([],{aim:null}),evidence).state;
  assert.equal(cleared.aim,null);
  assert.equal(advanceWorkingStateCut(cleared).active_unchanged_cuts,0);
});

test('changing or reaffirming an active reference resets active age', () => {
  const refs = [factRef('first'),factRef('second')];
  const known = boardEvidence(delivery('v1',[fact('first'),fact('second')]));
  const fresh = applyUpdatePlan(initial,args([active({refs})]),known).state;
  const cut = advanceWorkingStateCut(fresh);
  const rewrite = (refs, fields) => applyUpdatePlan(cut,args([active({id:'p1',refs})],fields),known).state;
  assert.equal(rewrite([...refs].reverse()).active_unchanged_cuts,1);
  assert.equal(rewrite(refs,{reaffirm_refs:[{item_id:'p1',...refs[0]}]}).active_unchanged_cuts,0);
  assert.equal(rewrite(refs.slice(1)).active_unchanged_cuts,0);
  assert.equal(rewrite(refs.slice(1)).items[0].progress.rewrites,0);
});

test('projection clips abandonment prose to fit and keeps the item', () => {
  const long = 'é'.repeat(80);
  const state = applyUpdatePlan(initial,args([active({abandon_when:long})]),evidence).state;
  const full = planProjection(state,evidence);
  const limit = bytes(full).length - 32;
  const clipped = planProjection(state,evidence,limit);
  assert.ok(bytes(clipped).length <= limit);
  assert.equal(clipped.items[0].id,'p1');
  assert.match(clipped.items[0].abandon_when,/^é+…$/);
});

test('adopted knowledge drives per-row premise changes, with one opening warning for carried degradation', async t => {
  const opening = delivery('v1',[reading('Door closed'),fact('active-fact'),fact('parked-fact')]);
  const initial = applyUpdatePlan(emptyWorkingState(),args([
    active({refs:[factRef('active-fact')]}),
    parked({refs:[factRef('parked-fact'),valueRef]}),
  ]),boardEvidence(opening)).state;
  const v2 = delivery('v2',[reading('Door open')]);
  const v3 = delivery('v3',[reading('Door removed'),fact('parked-fact')]);
  const publish = value => async dir => {
    await listUpdate(dir,value);
    await realDelay(1200);
    return reply(null,[read],true,undefined,value.version);
  };
  const {events,payloads} = await replay(t,[
    publish(v2), reply(null,[read],true,undefined,'same'), publish(v3),
    reply(null,[read],true,undefined,'same-again'), reply(null,[finish]),
  ],{workingState:initial,knowledge:opening,publish:true});
  assert.deepEqual(notices(events,'premise-degraded').map(event => event.request_id),['request-2']);
  assert.deepEqual(notices(events,'parked-recheck').map(event => event.request_id),['request-2','request-4']);
  assert.match(resultText(payloads[1].messages.at(-1)), /p1: fact_id active-fact: ok .* → stale/);
  assert.match(resultText(payloads[1].messages.at(-1)), /Review ready_when for parked item p2: fact_id parked-fact: ok .* → stale/);
  assert.match(resultText(payloads[3].messages.at(-1)), /p2: fact_id parked-fact: stale .* → ok/);
  assert.match(resultText(payloads[3].messages.at(-1)), /p2: state_key passage: uncertain .* → uncertain/);
});

test('opening a carried plan makes a degraded premise visible once', async t => {
  const carried = plan([item(1,{refs:[factRef('absent'), {kind:'state_key',id:'old-passage',track:'existence'}]})]);
  const {events,payloads} = await replay(t,[reply(null,[read]),reply(null,[finish])],{workingState:carried});
  assert.deepEqual(notices(events,'resume-degraded').map(event => event.request_id),['request-1']);
  assert.match(resultText(payloads[0].messages.at(-1)), /Carried premise degraded on opening for p1/);
  assert.match(resultText(payloads[0].messages.at(-1)), /state_key old-passage: stale/);
});

test('retained plan text and situation seed retrieval without generic English matches', () => {
  const snapshot = delivery('v1',[
    fact('noise',{subject:'And when after',text:'And when after the other thing'}),
    fact('signal',{subject:'Lantern',text:'A lantern is available'}),
    fact('another',{subject:'And after',text:'And after the next event'}),
  ]);
  const rank = text => rankOverflowEntries(snapshot, text, undefined, undefined, {filterStopwords: true}).map(item => item.id);
  assert.deepEqual(rank('and when after'),rank(''));
  assert.deepEqual(rank('Lantern and when after'),rank('Lantern'));
  assert.equal(rank('Lantern')[0],'signal');
  for (const state of [plan([item(1,{text:'Lantern and recheck after',ready_when:'When the bell sounds'})]),
    plan([], {situation:'Lantern and when after'})]) {
    assert.equal(rank(boardSeeds(state).text)[0],'signal');
  }
});

test('an accepted orderly stop still bars a finish paired with update_plan', async t => {
  const initialControl = {schema:'player-control/1', id:'c'.repeat(32), session:sessionId, actor_id:actorId, type:'orderly_stop'};
  const stopFinish = ['player_finish',{...finish[1],disposition:'external_stop_complete',control_id:initialControl.id}];
  const {events, result, commits} = await replay(t,[
    reply(null,[stopFinish,update()],true,undefined,'paired-stop'),
    reply(null,[stopFinish],true,undefined,'finish-stop'),
  ],{initialControl});
  assert.equal(result.reason,'external_stop_complete');
  assert.deepEqual(commits.map(({record}) => record.cause),['update_plan','finish']);
  assert.equal(events.find(event => event.type === 'tool-refused' && event.tool_call_id === 'paired-stop-0').reason,
    'plan-update-barrier');
});

test('paired actions report the barrier even when both calls have invalid arguments', async t => {
  const {calls, events, payloads} = await replay(t,[
    reply(null,[['computer_input',{}],['update_plan',{intent}]],true,undefined,'invalid'),
    reply(null,[finish]),
  ]);
  assert.deepEqual(calls,[]);
  assert.equal(events.find(event => event.type === 'tool-refused' && event.tool_call_id === 'invalid-0').reason,
    'plan-update-barrier');
  assert.match(resultText(payloads[1].messages.find(message => message.tool_call_id === 'invalid-0')), /cannot be paired/);
  assert.match(resultText(payloads[1].messages.find(message => message.tool_call_id === 'invalid-1')), /"diagnostic":"invalid-arguments"/);
});

test('update_plan refusals provide bounded diagnostics from argument and transition validation', async t => {
  const {payloads} = await replay(t, [
    reply(null, [update({situation:'é'.repeat(601)}), ['update_plan', args([parked({ready_when:''})])],
      ['update_plan', args([active({id:'p99'})])], ['update_plan', args([active({refs:[factRef('hidden')]})])]],
    true, undefined, 'diagnostic'),
    reply(null, [finish]),
  ]);
  for (const [index, diagnostic] of ['situation-too-long', 'missing-ready-when', 'unknown-id', 'unearned-ref'].entries()) {
    const message = payloads[1].messages.find(row => row.tool_call_id === `diagnostic-${index}`);
    assert.equal(JSON.parse(resultText(message)).diagnostic, diagnostic);
  }
});

test('an unearned-ref refusal names the attempted ref and the adopted knowledge version', async t => {
  for (const [version, knowledge] of [[null, emptyKnowledge()], ['v2', delivery('v2', [])]]) {
    const {payloads} = await replay(t, [
      reply(null, [['update_plan', args([active({refs:[{kind:'state_key', id:'hidden', track:'value'}]})])],
        ['update_plan', args([active({id:'p99'})])]], true, undefined, 'unearned'),
      reply(null, [finish]),
    ], {knowledge});
    const refusal = index => JSON.parse(resultText(payloads[1].messages.find(row => row.tool_call_id === `unearned-${index}`)));
    assert.deepEqual(refusal(0), {error:'working-state-reference-unearned', diagnostic:'unearned-ref',
      ref:{kind:'state_key', id:'hidden'}, adopted_knowledge_version:version});
    assert.deepEqual(Object.keys(refusal(1)), ['error', 'diagnostic']);
  }
});

test('a failed plan commit takes precedence over the paired input barrier', async t => {
  const {calls, events, result} = await replay(t, [reply(null, [update(), input], true, undefined, 'failed')],
    {persistCommit() { throw new Error('Disk write failed'); }});
  assert.deepEqual(calls, []);
  assert.equal(result.reason, 'working-state-persist-failed');
  assert.ok(events.some(event => event.type === 'tool-refused' && event.reason === result.reason));
  assert.ok(!events.some(event => event.reason === 'plan-update-barrier'));
});

test('handoff and finish carry summary with both empty and populated plans', async t => {
  const operation_id = 'e'.repeat(32);
  const origin = {session:sessionId,actor_id:actorId,operation_id};
  const handoffResult = {content:[{type:'text',text:'Handoff sealed'}],structuredContent:{
    schema:'player-computer-operation/2',kind:'handoff',status:'sealed',...origin,
    handoff:{schema:'player-handoff/1',grants_authority:false,...origin,
      context_id:'d'.repeat(32),context_sha256:'f'.repeat(64),sealed_wall:1},
  }};
  for (const terminal of [handoff,finish]) {
    for (const workingState of [emptyWorkingState(),plan([item(1)],{cut_count:1,revision:2,
      recent_closed:[{id:'p2',text:'Prior check',closed_as:'done',cut_age:1}]})]) {
      await t.test(`${terminal[0]} with ${workingState.items.length} items`, async sub => {
        const {calls, commits, result} = await replay(sub,[reply(null,[terminal])],{workingState,handoffResult});
        const expected = {...workingState,situation:terminal[1].summary,revision:workingState.revision + 1};
        assert.deepEqual(result.workingState,expected);
        assert.deepEqual(commits.map(({ordinal,record}) => [ordinal,record.cause,record.state]),
          [[expected.revision,terminal[0].slice(7),expected]]);
        if (terminal === handoff) assert.deepEqual(calls.map(({params}) => params),
          [{summary:terminal[1].summary,intent:'State the fixture action'}]);
        else assert.deepEqual(calls,[]);
      });
    }
  }
});
