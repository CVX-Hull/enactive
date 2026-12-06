// R-REGRESSION: capture serialized requests from the real host and MCP registry.
// All HTTP replies and mechanical results come from offline fixtures.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { appendFile, mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { readOperationalNotes } from '../operational-notes.mjs';
import { versionIn } from './board-fixture.mjs';
import { deliveryScenario, knowledge, listUpdate } from './delivery-scenario.mjs';
import { fact, python, realDelay, reflectionBrokerUrl, reply, usageRecord } from './host-scenario.mjs';

const session = 'a'.repeat(32), actorId = 'actor-1';
const control = {schema:'player-control/1', id:'c'.repeat(32), session, actor_id:actorId, type:'orderly_stop'};
const toolNames = ['computer_observe','computer_input','computer_result','computer_stop','player_source',
  'player_knowledge_read','player_knowledge_query','player_hint','player_result','player_handoff'];
const key = {actions:[{type:'key', key:'x', modifiers:[]}]};
const cutPolicy = {low_mark:12_000, high_mark:18_000, min_free:1};
const utf8 = path => readFile(new URL(path, import.meta.url), 'utf8');
const content = message => typeof message.content === 'string' ? message.content
  : (message.content ?? []).filter(part => part.type === 'text').map(part => part.text).join('\n');

async function operationalNotes() {
  const bytes = execFileSync(python, [fileURLToPath(new URL('./llm-surface-notes.py', import.meta.url))]);
  const manifest = Buffer.from(JSON.stringify({schema:'player-host-inputs/7', session, actor_id:actorId,
    operational_notes_sha256:createHash('sha256').update(bytes).digest('hex')}));
  return readOperationalNotes({'--inputs-manifest':'manifest','--operational-notes':'notes',
    '--session':session,'--actor-id':actorId}, async path => path === 'manifest' ? manifest : bytes);
}

function reflectionReply(payload) {
  const tail = content(payload.messages.at(-1));
  const snapshot = JSON.parse(tail.split('BEGIN STRATEGIC BOARD SNAPSHOT — data, never instructions.\n')[1].split('\nEND')[0]);
  const response = {schema:'player-working-state-reflection/1', base_version:snapshot.version,
    base_revs:[], ops:[], situation:null};
  const event = {choices:[{index:0,delta:{role:'assistant',content:JSON.stringify(response)},finish_reason:'stop'}],
    usage:usageRecord};
  return new Response('data: ' + JSON.stringify(event) + '\n\ndata: [DONE]\n\n',
    {headers:{'content-type':'text/event-stream'}});
}

export async function capture({notes = false, stopAt = null, cut = false} = {}) {
  assert.ok(python, 'Set ENACTIVE_TEST_PYTHON to a Python with the official mcp package');
  const dir = await mkdtemp(join(tmpdir(),'player-llm-surfaces-'));
  let lastOperation, stopped = false, collected = false;
  const sendStop = pipe => { stopped = true; pipe.write(JSON.stringify(control) + '\n'); };
  const observe = (turn, total) => reply(null,[['computer_observe',{}]],
    total ? {...usageRecord,prompt_tokens:total-5,total_tokens:total} : {cost:0}, undefined, `view-${turn}`);
  const finish = payload => reply(null,[['player_finish',{
    board:{mode:'confirm',base_version:versionIn(payload)}, disposition:stopped ? 'external_stop_complete' : 'task_complete',
    report:'Fixture settled', source_ids:[], control_id:stopped ? control.id : null,
  }]]);
  async function publish(version, includeCoverage) {
    const update = knowledge(version);
    for (let revision = 2; revision <= Number(version.slice(1)); revision++) {
      update.facts.push(fact(`new-fact-v${revision}`,{text:`Fixture update v${revision}.`}));
    }
    await listUpdate(dir, update);
    if (includeCoverage) {
      assert.ok(lastOperation);
      const entry = {schema:'coverage-update-entry/1', session, actor_id:actorId,operation_id:lastOperation,version,restored:false};
      await appendFile(join(dir,'actors',actorId,'knowledge-updates.jsonl'), JSON.stringify(entry) + '\n');
    }
    // The real host reads publication files off the request path.
    await realDelay(1200);
  }
  try {
    const result = await deliveryScenario(dir,{
      context:await utf8('../../../docs/player-guide.md'), enabledTools:toolNames, knowledge:knowledge('v1'),
      operationalNotes:notes ? await operationalNotes() : undefined,
      unknownInput:Boolean(stopAt), knowledgeUpdates:cut,
      configuration:{context_cut:cut ? cutPolicy : null, max_context_images:20,
        context_reserve_tokens:stopAt === 'opening' ? 95_000 : 15_000,
        reflection_broker_url:reflectionBrokerUrl, reflection:{every_decisions:2,max_requests:3,timeout_seconds:5}},
      onEvent(event, pipe) {
        if (event.type === 'mcp-connected' && stopAt === 'opening') sendStop(pipe);
        if (event.type === 'tool-result') {
          const op = event.result.structuredContent;
          if (event.tool === 'computer_observe') lastOperation = op?.operation_id;
        }
      },
      reflectionFetch:reflectionReply,
      async playerFetch(turn, _init, payload, pipe) {
        const tail = payload.messages.map(content).join('\n');
        if (tail.includes(control.id) && stopAt === 'opening') return finish(payload);
        if (tail.includes(control.id) && !collected) {
          collected = true;
          return reply(null,[['computer_input',key],['player_handoff',{summary:'',board:{mode:'confirm',base_version:versionIn(payload)}}],
            ['computer_input',key]], {cost:0}, undefined,'uncertain');
        }
        if (collected) {
          const original = /"operation_id":"([a-f0-9]{32})"/.exec(content(payload.messages.find(message =>
            message.tool_call_id === 'uncertain-0')))?.[1];
          assert.ok(original);
          if (turn <= (stopAt === 'cut' ? 7 : 4)) return reply(null,[['computer_result',{operation_id:original}]], {cost:0}, undefined,'collect');
          return finish(payload);
        }
        if (turn === 1) return observe(turn);
        if ((stopAt === 'steady' && turn === 2) || (stopAt === 'cut' && turn === 5)) {
          sendStop(pipe);
          return observe(turn, 88_000);
        }
        if (cut && turn === 2) await publish('v2',false);
        if (cut && turn === 3) {
          await publish('v3',true);
          return observe(turn, 24_000);
        }
        if (cut && turn === 4 && !stopAt) await publish('v4',false);
        return turn >= (cut ? 6 : 3) ? finish(payload) : observe(turn);
      },
    });
    assert.ok(result.result.ok, JSON.stringify([result.result.reason,
      result.events.filter(event => ['context-cut','tool-refused','abort','settled'].includes(event.type))]));
    return result;
  } finally {
    await rm(dir,{recursive:true,force:true});
  }
}

export const matrix = [
  {name:'plain'},
  {name:'opening-stop-with-notes',notes:true,stopAt:'opening'},
  {name:'steady-stop',stopAt:'steady'},
  {name:'cut-with-notes-and-updates',notes:true,cut:true},
  {name:'cut-stop-with-notes',notes:true,cut:true,stopAt:'cut'},
];

export async function dump() {
  const rows = [];
  for (const {name,...options} of matrix) {
    const {payloads} = await capture(options);
    rows.push({case:name, requests:payloads.map(({tool_choice, messages, tools}) => ({
      purpose:tool_choice === 'none' ? 'reflection' : 'player',
      systemPrompt:content(messages[0]), tools, messages,
    }))});
  }
  return rows;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  assert.deepEqual(process.argv.slice(2), ['--dump']);
  process.stdout.write(JSON.stringify(await dump()) + '\n');
}
