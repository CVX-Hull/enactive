// R-REGRESSION fixture (not a test file): run the real player host offline through one covered context cut and
// write the actor's sealed artifacts the way a live run lays them out, so the Python eviction-prefix replay can
// rebuild the opening and cut user messages and check them against the provider-bound context manifests.
// Usage: node tools/player_host/test/sealed-cut-run.mjs OUTPUT_DIRECTORY
// Writes OUTPUT_DIRECTORY/run/actors/actor-3/{prompt.txt, opening.txt, delivered-knowledge.json, working-state.json,
// host.jsonl} and OUTPUT_DIRECTORY/run/working-state-commits/v<N>.json. No provider, MCP server or game is used.
import { appendFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { PassThrough } from 'node:stream';
import { McpClient } from '@earendil-works/pi-mcp';
import { runHost } from '../host.mjs';
import { emptyWorkingState, serializeWorkingState } from '../working-state.mjs';
import { knowledge } from './delivery-scenario.mjs';
import { actorId, model, png, realDelay, reply, route, sessionId, usageRecord } from './host-scenario.mjs';

const output = process.argv[2];
if (!output) throw new Error('Usage: sealed-cut-run.mjs OUTPUT_DIRECTORY');
const run = join(output, 'run'), actor = join(run, 'actors', actorId), commits = join(run, 'working-state-commits');
mkdirSync(actor, {recursive:true});
mkdirSync(commits);
const prompt = 'Offline mission', opening = 'Actor opening: offline replay fixture. This notice belongs to the opening.';
const delivered = knowledge('v1'), workingState = emptyWorkingState();
writeFileSync(join(actor, 'prompt.txt'), prompt);
writeFileSync(join(actor, 'opening.txt'), opening);
writeFileSync(join(actor, 'delivered-knowledge.json'), JSON.stringify(delivered));
writeFileSync(join(actor, 'working-state.json'), serializeWorkingState(workingState));
const updates = join(actor, 'knowledge-updates.jsonl');
writeFileSync(updates, '');

const operationId = n => n.toString(16).padStart(32, '0');
const detail = `\n${'Fixture screen text. '.repeat(60)}`;
let operations = 0;
McpClient.prototype.connect = async () => {};
McpClient.prototype.close = async () => {};
McpClient.prototype.listTools = async () => [{name:'computer_observe',
  inputSchema:{type:'object', properties:{intent:{type:'string'}}, required:['intent'], additionalProperties:false}}];
McpClient.prototype.callTool = async () => {
  const n = ++operations;
  return {content:[{type:'text', text:`Observation ${n}${detail}`}, {type:'image', data:png, mimeType:'image/png'}],
    structuredContent:{schema:'player-computer-operation/2', kind:'observe', status:'completed', actor_id:actorId,
      session:sessionId, operation_id:operationId(n), seq:n, source:{source_id:`${sessionId}-${n}`}}};
};
const usage = tokens => ({...usageRecord, prompt_tokens:tokens - 5, total_tokens:tokens});
const plan = ['update_plan', {intent:'Record the situation', situation:'Fixture situation', items:[]}];
const lines = [];
let requests = 0;
const result = await runHost({configuration:{...route(), model:{...model}, context_cut:{high_mark:90_000, low_mark:80_000, min_free:1},
    max_context_images:1, context_image_block:1}, workingState, knowledge:delivered, knowledgeUpdates:updates,
  persistWorkingStateCommit:(version, bytes) => writeFileSync(join(commits, `v${version}.json`), bytes, {flag:'wx'}),
  session:sessionId, actorId, pendingControlId:null, control:new PassThrough(), context:'Frozen player guide', prompt, opening,
  model:model.id, effort:'off', mcpConfig:{command:process.execPath, args:[], cwd:output, enabled:true, required:true,
    enabled_tools:['computer_observe'], startup_timeout_sec:2, tool_timeout_sec:2},
  fetch:async () => {
    const n = ++requests;
    if (n === 2) {
      appendFileSync(updates, JSON.stringify({schema:'coverage-update-entry/1', session:sessionId, actor_id:actorId,
        operation_id:operationId(1), version:'v1', restored:false}) + '\n');
      await realDelay(1200);
      return reply(null, [['computer_observe', {intent:'Look again'}], plan], usage(2500), undefined, 'turn-2');
    }
    return n >= 4 ? reply() : reply(null, [['computer_observe', {intent:'Look'}]], usage(2500), undefined, `turn-${n}`);
  }, onEvent:event => lines.push(JSON.stringify(event))});
writeFileSync(join(actor, 'host.jsonl'), lines.join('\n') + '\n');
if (!result.ok) throw new Error(`fixture host failed: ${result.reason}`);
