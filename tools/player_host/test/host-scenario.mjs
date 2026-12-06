// Shared offline fixtures for the runHost test files in this directory: the frozen
// route, synthetic provider responses and `scenario`, which runs one host against
// an owned Python MCP child. Not a test file itself; `node --test` runs each
// `*.test.mjs` here in its own process, so nothing in this module is shared state.
import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { PassThrough } from 'node:stream';
import { createHash } from 'node:crypto';
import { runHost } from '../host.mjs';

const realSetTimeout = globalThis.setTimeout;
const realDelay = ms => new Promise(resolve=>realSetTimeout(resolve,ms));
const python = process.env.ENACTIVE_TEST_PYTHON;
const fixture = fileURLToPath(new URL('./lifecycle-mcp.py', import.meta.url));
const png = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j1ioAAAAASUVORK5CYII=';
const model = { id: 'fixture-model', name: 'Offline fixture', api: 'openai-completions', provider: 'fixture', baseUrl: 'https://fixture.invalid/v1', reasoning: false, input: ['text', 'image'], cost: {input:0, output:0, cacheRead:0, cacheWrite:0}, contextWindow: 100000, maxTokens: 1024, compat: { supportsDeveloperRole:false, supportsStore:false, supportsUsageInStreaming:true } };
const brokerUrl = `http://127.0.0.1:12345/cap/${'a'.repeat(64)}`;
const reflectionBrokerUrl = `http://127.0.0.1:12345/cap/${'b'.repeat(64)}`;
const route = () => ({schema:'player-host/15',reflection:null,endpoint_costs:null,context_cut:null,context_reserve_tokens:4096,service_tier:'default', model:structuredClone(model), broker_url:brokerUrl, max_context_images:4, context_image_block:1, request_timeout_seconds:2});
// The usage record a fixture response carries unless a test supplies its own: token counts and a reported cost.
const usageRecord = {prompt_tokens:11,completion_tokens:5,total_tokens:16,cost:'0.000038'};
function reply(content = 'finished', calls = [], withUsage = true, reasoning, callPrefix = 'call', provider) {
  if (!calls.length && content !== null) calls = [['player_finish',{disposition:'task_complete',report:content.slice(0,8192),source_ids:[],control_id:null}]];
  calls = calls.map(([name,args]) => {
    if (name === 'player_handoff' || name === 'player_finish') {
      const {mode, ...fields} = args;
      return [name, {summary:'', board:{mode:'confirm', base_version:0},
        intent:mode === undefined ? 'State the fixture action' : `Fixture handoff mode: ${mode}`, ...fields,
        ...(mode !== undefined ? {intent:`Fixture handoff mode: ${mode}`} : {})}];
    }
    if (['computer_observe','computer_input','computer_result','computer_stop','player_source','player_knowledge_read',
      'player_knowledge_query','player_hint','player_result'].includes(name)) return [name, {intent:'State the fixture action', ...args}];
    return [name, args];
  });
  const delta = {role:'assistant', ...(content === null ? {} : {content}), ...(reasoning ? {reasoning_content:reasoning} : {}), ...(calls.length ? {tool_calls:calls.map(([name,args],index)=>({index,id:`${callPrefix}-${index}`,type:'function',function:{name,arguments:JSON.stringify(args)}}))} : {})};
  const chunks = [{id:'fixture-response',model:'fixture-backend',provider,choices:[{index:0,delta,finish_reason:null}]},
    {id:'fixture-response',model:'fixture-backend',choices:[{index:0,delta:{},finish_reason:calls.length?'tool_calls':'stop'}],...(withUsage ? {usage:withUsage === true ? usageRecord : withUsage} : {})}];
  return new Response(chunks.map(chunk=>'data: '+JSON.stringify(chunk)+'\n\n').join('')+'data: [DONE]\n\n', {headers:{'content-type':'text/event-stream'}});
}
function rateLimit(error = {type:'rate_limit_error', message:'Rate limit exceeded'}, headers = {}) {
  return new Response(JSON.stringify({error}), {status:429,
    headers:{'content-type':'application/json', 'retry-after-ms':'0', ...headers}});
}
function brokerRefusal(code, status = 402) {
  return new Response(JSON.stringify({error:{type:'broker_refusal', code, message:'Fixture broker refused the request.'}}),
    {status, headers:{'x-enactive-broker-refusal':code, 'retry-after-ms':'0'}});
}
async function scenario(t, sequence, overrides = {}) {
  assert.ok(python, 'Set ENACTIVE_TEST_PYTHON to a Python with the official mcp package');
  const dir = await mkdtemp(join(tmpdir(),'pi-host-test-'));
  t.after(()=>rm(dir,{recursive:true,force:true}));
  const log = join(dir,'calls.jsonl'), pid = join(dir,'pid');
  const payloads = [], bodies = [], events = [], dispatches = [];
  let index = 0;
  const fetch = async (url, init) => {
    const headers = new Headers(init.headers);
    dispatches.push({url, actor:headers.get('x-enactive-actor-id'), id:headers.get('x-enactive-request-id')});
    assert.equal(headers.get('authorization'), null);
    assert.equal(init.redirect, 'error');
    bodies.push(init.body);
    const payload = JSON.parse(init.body);
    payloads.push(payload);
    const item = typeof sequence === 'function' ? sequence(init,payload) : sequence[index++];
    return typeof item === 'function' ? item(init) : item;
  };
  const mcpConfig = {command:resolve(python),args:[fixture,log,pid],cwd:dir,enabled:true,required:true,enabled_tools:['observe','mutate','integer'],startup_timeout_sec:5,tool_timeout_sec:2,default_tools_approval_mode:'never',tools:{}};
  const options = {knowledge:emptyKnowledge(),session:'2'.repeat(32),actorId:'actor-3',pendingControlId:null,control:new PassThrough(),configuration:route(), mcpConfig, context:'Frozen player guide', prompt:'Offline mission', model:model.id, effort:'off', fetch, ...overrides,
    onEvent:event=>{events.push(event);overrides.onEvent?.(event);}};
  if (overrides.fixtureStartupDelay !== undefined) mcpConfig.args.push(String(overrides.fixtureStartupDelay));
  if (overrides.enabledTools) mcpConfig.enabled_tools=overrides.enabledTools;
  if (overrides.fixtureToolTimeoutSeconds) mcpConfig.tool_timeout_sec=overrides.fixtureToolTimeoutSeconds;
  overrides.controlReady?.(options.control);
  const running = runHost(options);
  let settled=false;
  void running.then(()=>{settled=true;},()=>{settled=true;});
  const drainCleanupClock=async()=>{
    if(!overrides.advanceCleanupTimers)return;
    const until=Date.now()+5000;
    while(!settled && Date.now()<until) {
      await realDelay(10);
      if(!settled)overrides.advanceCleanupTimers();
    }
    assert.ok(settled,'mocked cleanup timers must settle within five real seconds');
  };
  try {
    await overrides.synchronize?.({log});
    if(overrides.advanceCleanupTimers) {
      // The original work tick must already have stopped the host. Pumping
      // cleanup afterward cannot conceal a renewed or missing work deadline.
      assert.equal(events.find(event=>event.type==='abort')?.reason,overrides.expectedAbort);
    }
  } catch (error) { await drainCleanupClock();await running;throw error; }
  await drainCleanupClock();
  const result = await running;
  let calls=[]; try { calls=(await readFile(log,'utf8')).trim().split('\n').filter(Boolean).map(JSON.parse); } catch {}
  const childPid = Number(await readFile(pid,'utf8'));
  assert.throws(()=>process.kill(childPid,0), {code:'ESRCH'}, 'owned MCP child must exit before settlement');
  assertRequestMetadata(events, bodies);
  assert.deepEqual(dispatches, events.filter(event => event.type === 'request-start').map(event => ({
    url:(event.purpose === 'reflection' ? options.configuration.reflection_broker_url : options.configuration.broker_url)
      + (options.configuration.model.provider === 'openrouter' ? '/api/v1/chat/completions' : '/chat/completions'),
    actor:options.actorId, id:event.request_id,
  })));
  return {result,payloads,bodies,events,calls:calls.filter(call=>!call.forwarded_handoff),
    forwardedHandoffs:calls.filter(call=>call.forwarded_handoff).map(call=>call.forwarded_handoff)};
}
function assertRequestMetadata(events, bodies) {
  const starts=events.filter(event=>event.type==='request-start');
  assert.equal(starts.length,bodies.length);
  for(const [index,event] of starts.entries()) {
    assert.equal(event.payload_sha256,createHash('sha256').update(bodies[index]).digest('hex'));
    assert.equal(event.payload_bytes,Buffer.byteLength(bodies[index]));
    assert.equal(event.message_count,JSON.parse(bodies[index]).messages.length);
    for(const key of ['payload','messages','prompt','history','reasoning','reasoning_content']) assert.equal(Object.hasOwn(event,key),false);
  }
}

function eventStream(text) {
  return new Response(text, {headers:{'content-type':'text/event-stream'}});
}

const handoffArgs = {intent:'Hand off the unfinished objective',summary:'Retain current context'};
const handoffTools = ['mutate','player_handoff','computer_result'];
const handoffId = '1'.repeat(32);
const sessionId = '2'.repeat(32);
const actorId = 'actor-3';
const collectArgs = {operation_id:handoffId};

// Closed `delivered-knowledge/6` forms for the fixtures: the empty file, a position on an aliased session (`s01`...)
// and plainly active, unbound records that a test changes with `fields`.
const emptyKnowledge = () => ({schema:'delivered-knowledge/6',version:null,commit:null,repository_id:null,coverage:null,
  frame_clocks:{},articles:[],facts:[],history:{replaced:{},ended:[],retracted:[]},archive:{records:[]}});
const position = (step, session = 1) => ({session:`s${String(session).padStart(2,'0')}`,actor:'actor-1',step,order:[session,1,step + 1]});
const shared = () => ({tags:[],scope:{game:'example'},branch_relation:null,lifecycle_state:'active',needs_review:false,
  stale_citations:[],unverified_branch:false,links:[],backlinks:[],shadowed_by:[],contradicted_by:[]});
const article = (id, fields = {}) => ({id,revision:`${id}@v1`,title:id,lead:`Lead of ${id}.`,
  body:[{text:`Claim of ${id}.`,facts:[]}],...shared(),last_confirmed:position(1),...fields});
const fact = (id, fields = {}) => ({id,statement_kind:'observation',text:`Claim of ${id}.`,...shared(),
  cited_by_articles:[],citation_source_ids:[`${'a'.repeat(32)}-1`],seen:position(1),...fields});

export { brokerUrl, reflectionBrokerUrl, realDelay, python, fixture, png, model, route, usageRecord, reply, rateLimit, brokerRefusal, scenario, assertRequestMetadata, eventStream,
  handoffArgs, handoffTools, handoffId, sessionId, actorId, collectArgs, emptyKnowledge, position, article, fact };
