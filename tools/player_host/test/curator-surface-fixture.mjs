// Capture the live curator instructions and tool declarations with one offline
// response per mode. The Python test supplies briefs from the real builder.
import assert from 'node:assert/strict';
import { mkdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { budgetNote, FINISH_AT, instructionsFor, runCurator, SCHEMA } from '../../curator_host/host.mjs';
import { reply } from './host-scenario.mjs';

const [directory] = process.argv.slice(2);
const prompt = await readFile(new URL('../../curator_host/prompt.md',import.meta.url),'utf8');
const grooming = await readFile(new URL('../../curator_host/grooming.md',import.meta.url),'utf8');
const briefs = JSON.parse(await readFile(join(directory,'briefs.json'),'utf8'));
await mkdir(join(directory,'submissions'));
const maxRequests = 10;
const configuration = {schema:SCHEMA,service_tier:'default',effort:'off',max_requests:maxRequests,
  request_timeout_seconds:2,wall_seconds:10,max_context_images:4,workbench_timeout_seconds:2,
  broker_url:`http://127.0.0.1:12345/cap/${'a'.repeat(64)}`,
  model:{id:'fixture/curator', name:'Fixture', reasoning:false, input:['text','image'],
    cost:{input:0,output:0,cacheRead:0,cacheWrite:0}, contextWindow:100_000,maxTokens:1024,
    compat:{maxTokensField:'max_completion_tokens',thinkingFormat:'openrouter',supportsStore:false,
      supportsUsageInStreaming:true,supportsReasoningEffort:false,
      openRouterRouting:{only:['fixture'],order:['fixture'],allow_fallbacks:false,require_parameters:true}}}};
const output = {};
for (const [mode,brief] of Object.entries(briefs)) {
  const textOnly = mode === 'hygiene';
  let payload;
  const result = await runCurator({
    configuration:{...configuration,text_only:textOnly},
    systemPrompt:instructionsFor({prompt,grooming,textOnly}),brief,
    cwd:directory,env:{},fetch:async (_url,init) => {
      assert.equal(payload,undefined);
      payload = JSON.parse(init.body);
      return reply(null,[['finish',{summary:'Fixture complete'}]]);
    },
  });
  assert.equal(result.ok,true);
  output[mode] = payload;
}
output.budgets = [0, Math.ceil(maxRequests * FINISH_AT) - 1].map(requests => budgetNote({requests,maxRequests}));
process.stdout.write(JSON.stringify(output) + '\n');
