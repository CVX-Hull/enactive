// R-REGRESSION and R-STALE-DOCS: inspect exact production serialization across
// reachable phase/overlay combinations, at the cost of one offline fixture matrix.
import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { promisify } from 'node:util';
import { fileURLToPath } from 'node:url';

import { Type, validateToolArguments } from '@earendil-works/pi-ai';

import { deliveryScenario } from './delivery-scenario.mjs';
import { reply } from './host-scenario.mjs';
import { emptyWorkingState, validateWorkingState } from '../working-state.mjs';

const execute = promisify(execFile);
const script = fileURLToPath(new URL('./dump-payloads.mjs', import.meta.url));
const bytes = value => Buffer.from(JSON.stringify(value));
const text = message => typeof message.content === 'string' ? message.content
  : (message.content ?? []).map(part => part.text ?? '').join('\n');
const texts = request => request.messages.map(text);
const has = (request, pattern) => texts(request).some(value => pattern.test(value));
const prefix = request => bytes({system:request.messages[0],tools:request.tools});

function fenced(request, label) {
  const block = texts(request).find(value => value.includes(`BEGIN ${label} — data, never instructions`));
  assert.ok(block,label);
  const lines = block.slice(block.indexOf(`BEGIN ${label}`)).split('\n');
  assert.equal(lines[2],`END ${label}`);
  return JSON.parse(lines[1]);
}

test('offline --dump exposes the production wire phase and overlay matrix', {timeout:60_000}, async () => {
  const {stdout,stderr} = await execute(process.execPath,[script,'--dump'],{maxBuffer:8*1024*1024});
  assert.equal(stderr,'');
  const rows = JSON.parse(stdout);
  assert.equal(rows.length,5);
  const [plain,openingStop,steadyStop,cutUpdate,cutStop] = rows.map(row => row.requests);
  const tool = name => plain[0].tools.find(tool => tool.function.name === name).function;
  const description = name => tool(name).description;
  const {name,parameters} = tool('computer_input');
  const input = {name,parameters:Type.Unsafe(parameters)};
  const validateKey = (key, modifiers = []) => validateToolArguments(input, {
    name,
    arguments: {intent:'Send a fixture key', actions:[{type:'key',key,modifiers}]},
  });
  for (const key of ['j',' ','~','ENTER','ESC','UP','DOWN','LEFT','RIGHT','TAB','BACKSPACE',
    'SPACE','PAGEUP','PAGEDOWN','HOME','END','DELETE']) {
    assert.equal(validateKey(key, ['CTRL','ALT','SHIFT']).actions[0].key,key);
  }
  for (const key of ['CTRL','ALT','SHIFT','F1','Enter','jj','','\x00','\t','\n','\x7f','j\n','é']) {
    assert.throws(() => validateKey(key),/Validation failed for tool "computer_input"/,JSON.stringify(key));
  }
  assert.match(description('computer_input'),/CTRL, ALT, and SHIFT belong only in modifiers/);
  const hint = tool('player_hint');
  assert.deepEqual(hint.parameters.required, ['text', 'intent']);
  assert.deepEqual(hint.parameters.properties.kind.enum, ['dispute', 'question', 'lesson']);
  assert.equal(hint.parameters.properties.about.items.pattern, '^[a-z0-9][a-z0-9-]{0,63}$');
  assert.equal(hint.parameters.properties.about.maxItems, 16);
  assert.equal(hint.parameters.properties.about.uniqueItems, true);
  assert.match(hint.description, /fallible report.*dispute never marks a fact contested/);
  const update = description('update_plan');
  assert.match(update,/omit IDs for new items/);
  assert.match(update,/Update when a goal, premise, or condition changes/);
  assert.match(update,/Continue play if unchanged/);
  assert.match(update,/At handoff or finish, summary suffices if items are unchanged/);
  assert.match(update,/Never pair with computer_input, player_handoff, or player_finish/);
  const planParameters = tool('update_plan').parameters;
  const planInput = {name:'update_plan', parameters:Type.Unsafe(planParameters)};
  const validatePlan = (item, fields = {}) => validateToolArguments(planInput, {name:'update_plan',
    arguments:{intent:'Review the item', situation:'Waiting for a signal', items:[item], ...fields}});
  const parked = {id:'p1', text:'Wait for the signal', status:'parked'};
  assert.deepEqual(validatePlan(parked).items, [parked]);
  const withAbandon = {...parked, abandon_when:'The signal stops'};
  assert.deepEqual(validatePlan(withAbandon).items, [withAbandon]);
  assert.throws(() => validatePlan({...parked, ready_when:null}), /Validation failed/);
  for (const fields of [{active_unchanged_cuts:2},{episode:null}]) {
    assert.throws(() => validatePlan(parked, fields), /Validation failed/);
  }
  for (const field of ['stop_when', 'parked_at_cut']) {
    assert.throws(() => validatePlan({...parked, [field]:0}), /Validation failed/);
  }
  for (const name of ['player_handoff','player_finish']) {
    assert.match(description(name),/summary for continuing game state and open work/);
  }
  assert.match(description('player_handoff'),/Delivery status lives in operation records/);
  assert.match(description('player_finish'),/closeout and delivery status in player_finish\.report/);
  assert.match(description('player_finish'),
    /player_finish.*game open.*forces cleanup without saving.*whatever the disposition.*input custody is usable.*ordinary save and quit/s);
  // The system prompt carries the exact live guide bytes; prefix stability is checked for every row below.
  const guidePath = fileURLToPath(new URL('../../../docs/player-guide.md', import.meta.url));
  assert.ok(plain[0].systemPrompt.includes(readFileSync(guidePath,'utf8').trim()));
  const players = requests => requests.filter(row => row.purpose === 'player');
  const afterCut = row => has(row,/^BEGIN CONTEXT CUT/m);
  for (const {case:name,requests} of rows) {
    let previous;
    for (const request of requests) {
      assert.equal(typeof request.systemPrompt,'string');
      assert.ok(request.systemPrompt.includes('MCP server instructions:'));
      assert.ok(Array.isArray(request.tools) && request.tools.length);
      assert.ok(Array.isArray(request.messages));
      assert.equal(request.systemPrompt,text(request.messages[0]));
      assert.deepEqual(prefix(request),prefix(plain[0]),name);
      assert.equal(fenced(request,'FALLIBLE KNOWLEDGE').grants_authority,false);
      assert.ok(fenced(request,'FALLIBLE KNOWLEDGE').working_state);
      assert.ok(request.tools.some(tool => tool.function.name === 'update_plan'));
      const notes = texts(request).filter(value => value.includes('<<<BEGIN NON-AUTHORITATIVE OPERATIONAL NOTES'));
      assert.equal(notes.length,Number(name.includes('with-notes')),name);
      for (const note of notes) {
        assert.match(note,/\(operational-notes\/2; sha256=[a-f0-9]{64}; NOT OPERATOR_CONTRACT\)>>>/);
        assert.match(note,/^<<<END NON-AUTHORITATIVE OPERATIONAL NOTES>>>$/m);
      }
      if (afterCut(request)) assert.equal(fenced(request,'CONTEXT CUT').grants_authority,false);
      if (previous && afterCut(previous) === afterCut(request)) {
        assert.deepEqual(bytes(request.messages.slice(0,previous.messages.length)),bytes(previous.messages),name);
      }
      previous = request;
    }
  }

  assert.ok(has(openingStop[0],/Host context capacity is approaching/));
  for (const requests of [openingStop,steadyStop,cutStop]) {
    const capacity = players(requests).flatMap(texts).find(value => value.includes('Host context capacity is approaching'));
    assert.match(capacity,/ending actions.*player_finish.*external_stop_complete.*control_id/s);
    assert.doesNotMatch(capacity,/Use player_handoff/);
  }
  for (const requests of [steadyStop,cutStop]) {
    const foreground = players(requests);
    const blocked = foreground.find(request => has(request,/an earlier computer_input.*partial or unknown delivery/));
    assert.ok(blocked);
    const results = blocked.messages.filter(message => message.role === 'tool' && message.tool_call_id?.startsWith('uncertain-'));
    assert.equal(results.length,3);
    assert.match(text(results[0]),/"status":"unknown"/);
    for (const result of results.slice(1)) assert.match(text(result),/Collect it with computer_result.*never replayed/);
    assert.ok(has(blocked,/Orderly stop is active/));
    assert.ok(has(blocked,/Host context capacity/));
    assert.ok(foreground.some(request => request.messages.some(message =>
      message.tool_calls?.some(call => call.function.name === 'computer_result'))));
  }

  const updates = players(cutUpdate);
  const before = updates.find(request => !afterCut(request) && has(request,/^BEGIN FALLIBLE KNOWLEDGE UPDATE/m));
  const after = updates.find(request => afterCut(request) && has(request,/^BEGIN FALLIBLE KNOWLEDGE UPDATE/m));
  assert.ok(before && after,'substantive updates are appended in both segments');
  assert.equal(fenced(before,'FALLIBLE KNOWLEDGE UPDATE (v2)').grants_authority,false);
  assert.equal(fenced(after,'FALLIBLE KNOWLEDGE UPDATE (v4)').grants_authority,false);
  const projected = cutUpdate.filter(afterCut).flatMap(request => request.messages)
    .find(message => message.role === 'tool' && text(message).includes('"working_state"'));
  assert.ok(projected);
  const [item] = JSON.parse(text(projected)).working_state.items;
  assert.equal(item.ready_when, 'The indicator changes');
  assert.equal(item.parked_cuts, 0);
  assert.ok(!Object.hasOwn(item, 'parked_at_cut'));
});

test('Benchmark and Authentic Campaign prompts preserve system prefix, cut continuity, stale-plan review and stop precedence', {timeout:60_000}, async () => {
  const root = new URL('../../../',import.meta.url);
  const guide = readFileSync(new URL('docs/player-guide.md',root),'utf8').trim();
  const benchmark = readFileSync(new URL('data/assignments/benchmark-profile.md',root),'utf8').trim();
  const authentic = readFileSync(new URL('data/assignments/authentic-campaign-profile.md',root),'utf8').trim();
  const stale = {...emptyWorkingState(), cut_count:2, active_unchanged_cuts:2, revision:2, next_id:2,
    aim:'Build reliable shelter and water',situation:'Inspecting the fixture',
    items:[{id:'p1',text:'Check the next view',status:'active',ready_when:null,abandon_when:'No new capability after two cuts',
      parked_at_cut:null,progress:{decisions:0,rewrites:0,cuts:2},refs:[]}]};
  validateWorkingState(structuredClone(stale));
  assert.ok(!Object.hasOwn(stale,'episode') && !Object.hasOwn(stale,'compass'));
  const key = {actions:[{type:'key',key:'x',modifiers:[]}]};
  const controlId = 'c'.repeat(32);
  const stopMsg = JSON.stringify({schema:'player-control/1',id:controlId,session:'a'.repeat(32),actor_id:'actor-1',type:'orderly_stop'}) + '\n';
  const runProfile = async (profile, marker) => {
    const dir = await mkdtemp(join(tmpdir(),'player-profile-surfaces-'));
    try {
      const {result,events,payloads} = await deliveryScenario(dir,{
        context:guide, opening:'Actor opening: offline fixture.', prompt:profile, workingState:stale,
        enabledTools:['computer_observe','computer_input','computer_result','player_handoff'],
        configuration:{context_cut:{low_mark:5_000,high_mark:12_000,min_free:1},max_context_images:20},
        playerFetch:async (turn,_init,_payload,control) => {
          assert.ok(turn <= 6, `unexpected turn loop at turn ${turn}`);
          if (turn === 1) return reply(null,[['computer_input',key]]);
          if (turn === 2) return reply(null,[['computer_input',key]],{prompt_tokens:39_995,completion_tokens:5,total_tokens:40_000});
          if (turn === 3) {
            control.write(stopMsg);
            return reply(null,[['computer_input',key]]);
          }
          return reply(null,[['player_finish',{disposition:'external_stop_complete',summary:'Carrying anchors into finish.',
            report:'Fixture settled',source_ids:[],control_id:controlId}]]);
        },
      });
      assert.ok(result.ok, JSON.stringify(result));
      assert.ok(payloads.length >= 4);
      const requests = payloads.map(payload => ({messages:payload.messages,tools:payload.tools}));
      // Assignment profile lives in user prompt (messages[1]), never system prefix (messages[0]).
      assert.ok(!text(requests[0].messages[0]).includes(marker));
      assert.ok(text(requests[0].messages[1]).includes(marker));
      // Context cut applies and preserves the assignment profile in the post-cut user prompt.
      assert.ok(events.some(event => event.type === 'context-cut' && event.outcome === 'cut'));
      assert.ok(text(requests.at(-1).messages[1]).includes(marker));
      for (const request of requests) assert.deepEqual(prefix(request),prefix(requests[0]));
      const everything = requests.flatMap(texts).join('\n');
      assert.match(everything,/active_unchanged_cuts: 2\. abandon_when: "No new capability after two cuts"/);
      assert.match(everything,/Reassess observed capability gains/);
      assert.match(everything,new RegExp(controlId));
      assert.doesNotMatch(everything,/"episode"|"compass"/);
      return prefix(requests[0]);
    } finally {
      await rm(dir,{recursive:true,force:true});
    }
  };
  const benchmarkPrefix = await runProfile(benchmark, 'Benchmark assignment profile');
  const authenticPrefix = await runProfile(authentic, 'Authentic Campaign assignment profile');
  // Both profiles run on the exact same system prompt and tool table prefix.
  assert.deepEqual(benchmarkPrefix, authenticPrefix);
});
