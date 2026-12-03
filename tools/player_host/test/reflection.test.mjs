import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdir, mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { add, board, node, versionIn } from './board-fixture.mjs';
import { scenario, reply, route, handoffArgs, handoffTools, realDelay, emptyKnowledge, fact } from './host-scenario.mjs';
import { deliveryScenario } from './delivery-scenario.mjs';
import { sessionAffinityId } from '../host.mjs';
import { readKnowledge, reflectionKnowledgeIndex, validKnowledgeResult, validateKnowledge } from '../knowledge.mjs';
import { advanceWorkingStateCut, applyReflectionBatch, boardEvidence, serializeWorkingState } from '../working-state.mjs';

const lock = (id,rev) => ({id,rev});
const configs = (fields = {}, reflection = {}) => ({...route(), ...fields,
  reflection:{every_decisions:1,max_requests:2,spend_cap_usd:'1',timeout_seconds:5,...reflection}});
// Same limits and maximum rates as #1128; every response below is local.
const waveTwoRates = {input:1, cacheRead:0.05, cacheWrite:1.25, output:5};
const waveTwoRoute = {model:{...route().model, contextWindow:262_144, maxTokens:16_384,
  cost:waveTwoRates, compat:{...route().model.compat,maxTokensField:'max_tokens'}},
  context_reserve_tokens:16_384, unpriced_request_usd:'0.4096'};
const waveTwoBound = '0.34816';
const batch = (ops, base_revs = [], base_version = 0, situation = null) =>
  ({schema:'player-working-state-reflection/1',base_version,base_revs,ops,situation});
const background = (value, usage = true, {raw = false, stop = 'stop', delta = {}, message, error} = {}) => {
  const text = raw ? value : JSON.stringify(value);
  const parts = [
    {id:'reflection-fixture',model:'fixture-backend',choices:[{index:0,
      delta:{role:'assistant',content:text,...delta},finish_reason:null}]},
    error ? {error} : {id:'reflection-fixture',model:'fixture-backend',
      choices:[{index:0,delta:{},message,finish_reason:stop}],
      ...(usage ? {usage:usage === true ? {prompt_tokens:1,completion_tokens:2,cost:0.03} : usage} : {})},
  ];
  return new Response(parts.map(chunk=>'data: '+JSON.stringify(chunk)+'\n\n').join('')+'data: [DONE]\n\n',
    {headers:{'content-type':'text/event-stream'}});
};
const look = (tokens = 16) => reply(null,[['mutate',{mode:'ok'}]],{prompt_tokens:tokens-4,completion_tokens:4,cost:0});
const eventOf = (events,type) => events.filter(event=>event.type===type);
const isFork = payload => payload.tool_choice === 'none';
function expectReferenceEligibility(knowledge, index) {
  const evidence = boardEvidence(knowledge);
  const facts = new Set([...index.facts.map(row=>row.id),...Object.keys(index.replacements)]);
  const keys = new Set(index.facts.flatMap(row=>row.state_key ? [row.state_key] : []));
  const {history} = knowledge;
  for (const id of new Set([...facts,...knowledge.facts.map(row=>row.id),...Object.keys(history.replaced),
    ...history.ended,...history.retracted,...knowledge.articles.map(row=>row.id)])) {
    const pin = () => evidence.pin({kind:'fact_id',id});
    if (facts.has(id)) assert.doesNotThrow(pin,id);
    else assert.throws(pin,{reason:'board-reference-unearned'},id);
  }
  assert.deepEqual(keys,new Set(knowledge.facts.flatMap(row=>row.state_key ? [row.state_key] : [])));
  for (const id of keys) {
    for (const track of ['existence','value']) assert.doesNotThrow(()=>evidence.pin({kind:'state_key',id,track}),id);
  }
}

const waitFor = async predicate => {
  for (let index=0; index<100; index++) {
    if (predicate()) return;
    await realDelay(5);
  }
  assert.fail('fixture barrier not reached');
};

function expectClosed(events) {
  assert.equal(events.at(-1).type,'settled');
  const starts=eventOf(events,'request-start'), completions=eventOf(events,'response-complete');
  assert.deepEqual(starts.map(({request_id})=>request_id),starts.map((_,i)=>`request-${i+1}`));
  for (const {request_id,purpose} of starts) {
    const outcomes=completions.filter(event=>event.request_id===request_id);
    assert.equal(outcomes.length,1);
    assert.equal(outcomes[0].purpose,purpose);
  }
  assert.ok([...starts,...completions].every(event=>!Object.hasOwn(event,'request_role')));
  assert.equal(events.at(-1).requests,starts.length);
  assert.equal(events.at(-1).player_requests,starts.filter(event=>event.purpose==='player').length);
}

const diagnosticType = 'working-state-reflection-diagnostic';
function expectDiagnostic(events, outcome, code) {
  const rows = eventOf(events,diagnosticType);
  assert.equal(rows.length,1);
  const [row] = rows;
  assert.deepEqual(Object.keys(row).sort(),['code','monotonic_ms','request_id','type','wall_time']);
  assert.deepEqual([row.request_id,row.code],[outcome.request_id,code]);
  assert.ok(Number.isFinite(row.monotonic_ms) && row.monotonic_ms >= outcome.monotonic_ms);
  assert.ok(Number.isFinite(Date.parse(row.wall_time)));
  assert.ok(events.indexOf(outcome) < events.indexOf(row));
}

async function singleFork(t, state, response, overrides = {}) {
  let decisions = 0, resolved = false;
  const sessionHeaders = [];
  const run = await scenario(t,async (init,payload)=>{
    sessionHeaders.push(new Headers(init.headers).get('x-session-id'));
    if (isFork(payload)) return response;
    if (++decisions <= 2) return look();
    await waitFor(()=>resolved);
    return reply(null,[['player_finish',{summary:state.situation,board:{mode:'confirm',base_version:versionIn(payload)},
      disposition:'task_complete',report:'Done',source_ids:[],control_id:null}]]);
  },{workingState:state,configuration:configs({}, {every_decisions:2,max_requests:1}),enabledTools:['mutate'],
    ...overrides,
    onEvent:event=>{if (event.type === 'working-state-reflection' && event.request_id) resolved = true;}});
  return {...run,sessionHeaders};
}

// R-REGRESSION and R-OVERSPEND: exercise the cache prefix with the same local
// wire fixture used to verify canonical output, at the cost of one offline fork.
test('the serialized OpenRouter fork preserves the foreground cache prefix and accepts the canonical no-op', async t => {
  const state = board();
  const knowledge = validateKnowledge(await fromFixture('delivered-knowledge-5/valid/wave2-full-delivery.json'));
  const configuration = configs({}, {every_decisions:2,max_requests:1});
  const model = configuration.model;
  configuration.model = {...model, provider:'openrouter', baseUrl:'https://openrouter.ai/api/v1',
    compat:{...model.compat, openRouterRouting:{only:['openai'], order:['openai'], allow_fallbacks:false, require_parameters:true}}};
  const {result,events,bodies,sessionHeaders} = await singleFork(t,state,background(batch([])),{
    configuration, knowledge, enabledTools:['mutate','observe','integer'],
  });
  const payloads = bodies.map(body => JSON.parse(body));
  const forkIndex = payloads.findIndex(isFork);
  const foregroundIndex = payloads.findIndex(payload => !isFork(payload) && payload.messages.some(message => message.role === 'tool'));
  const foreground = payloads[foregroundIndex], fork = payloads[forkIndex];
  assert.deepEqual(foreground.tools.map(tool => tool.function.name),['mutate','observe','integer','player_finish']);
  assert.equal(JSON.stringify(fork.tools),JSON.stringify(foreground.tools));
  assert.equal(foreground.messages[0].role,'system');
  assert.equal(JSON.stringify(fork.messages.slice(0,-1)),JSON.stringify(foreground.messages));
  assert.equal(fork.messages.at(-1).role,'user');
  assert.equal(fork.tool_choice,'none');
  assert.equal(fork.response_format,undefined);
  assert.equal(fork.max_tokens ?? fork.max_completion_tokens,model.maxTokens);
  assert.equal(fork.service_tier,foreground.service_tier);
  assert.equal(fork.service_tier,'default');
  assert.equal(sessionHeaders[forkIndex],sessionHeaders[foregroundIndex]);
  assert.equal(sessionHeaders[forkIndex],sessionAffinityId('2'.repeat(32)));
  const instruction = forkText(fork).split('\nBoard: ')[0];
  assert.match(instruction,/Return only one raw JSON object matching player-working-state-reflection\/1, with no Markdown fences or commentary/);
  assert.ok(instruction.split('\n').includes('{"schema":"player-working-state-reflection/1","base_version":0,"base_revs":[],"ops":[],"situation":null}'));
  assert.match(instruction,/Return that JSON if .*node structure, status, blocker and refs.*material.*posture or constraint/);
  assert.match(instruction,/Change situation only.*routine turns or incremental movement/);
  assert.match(instruction,/Decompose.*subgoals.*3 levels.*24 active nodes.*after/);
  assert.match(instruction,/verified failure.*blocked.*stop_when.*recheck_when/);
  assert.match(instruction,/Current knowledge reference index.*state_key.*fact_id.*existing.*v0.*refs: \[\]/);
  assert.match(instruction,/existence.*any current reading.*value.*exact current reading changes/);
  assert.match(instruction,/Board seeds.*briefing.*ok.*uncertain.*stale.*premise_degraded.*critical or committed/);
  // R-OVERSPEND: bound fixed fork instructions separately from the Board and knowledge payloads.
  assert.ok(Buffer.byteLength(instruction) <= 3500);
  // R-GAME-COUPLING: catch known game-specific terms from the motivating play evidence.
  assert.doesNotMatch(instruction,/\b(?:CDDA|Cataclysm|fire ring|digging 1|starting location)\b/i);
  const finish = foreground.tools.find(tool => tool.function.name === 'player_finish');
  assert.match(finish.function.description,/after.*blocked.*stop_when.*recheck_when.*state_key.*existence\/value.*fact_id/);
  const indexLabel = 'Current knowledge reference index: ';
  const index = JSON.parse(forkText(fork).split('\n').find(line=>line.startsWith(indexLabel)).slice(indexLabel.length));
  assert.deepEqual(index,reflectionKnowledgeIndex(knowledge));
  const {history,archive,...oldTail} = knowledge;
  assert.ok(Buffer.byteLength(JSON.stringify(index)) < Buffer.byteLength(JSON.stringify(oldTail)) / 2);
  expectReferenceEligibility(knowledge,index);
  const [row] = eventOf(events,'working-state-reflection');
  assert.deepEqual([row.outcome,row.reason],['unchanged',null]);
  assert.equal(eventOf(events,diagnosticType).length,0);
  assert.ok(result.ok);
  assert.equal(serializeWorkingState(result.workingState),serializeWorkingState(state));
  expectClosed(events);
});

// R-REGRESSION and R-UNREADABLE-DOCS: keep player guidance discoverable without another model request.
test('the compact player guide covers Board steering and list-filter recovery', async () => {
  const guide = await readFile(new URL('../../../docs/player-guide.md',import.meta.url),'utf8');
  const play = guide.split('## Play from observed effects\n')[1].split('\n## ')[0];
  const workingState = guide.split('## Delivered knowledge and working state\n')[1].split('\n## ')[0];
  assert.match(play,/text or a number.*filter[\s\S]*clear or cancel the filter before re-entering/);
  assert.match(workingState,/subgoals[\s\S]*`after`[\s\S]*`blocked`[\s\S]*`stop_when`[\s\S]*`recheck_when`/);
  assert.match(workingState,/`fact_id`[\s\S]*`state_key`[\s\S]*`existence`[\s\S]*`value`[\s\S]*`v0`/);
  assert.match(workingState,/prioritize.*briefing[\s\S]*`ok`.*`uncertain`.*`stale`[\s\S]*`premise_degraded`/);
  assert.ok(Buffer.byteLength(guide) <= 13_000);
  assert.doesNotMatch(guide,/\b(?:CDDA|Cataclysm|fire ring|digging 1|starting location)\b/i);
});

test('a reflection uses the opening briefing when the complete reference index cannot fit', async t => {
  const knowledge = {...emptyKnowledge(),version:'v1',commit:'a'.repeat(40),repository_id:'b'.repeat(40),
    facts:Array.from({length:360},(_,i)=>fact(`fact-${i}`,{text:'A long fact label. '.repeat(9)}))};
  const configuration = configs({model:{...route().model,contextWindow:11_000}},
    {every_decisions:2,max_requests:1});
  const {result,payloads} = await singleFork(t,board(),background(batch([])),{knowledge,configuration});
  assert.equal(result.ok,true);
  const tail = forkText(payloads.find(isFork));
  assert.match(tail,/FALLIBLE KNOWLEDGE/);
  assert.doesNotMatch(tail,/^Current knowledge reference index: /m);
});

test('canonical no-op ignores a concurrent situation change but an echo requires its revision', () => {
  const base = board([node(1)],{version:2,situation_rev:1,situation:'Original situation'});
  const echo = batch([],[],base.version,{base_rev:base.situation_rev,text:base.situation});
  const unchanged = applyReflectionBatch(base,base,echo);
  assert.deepEqual(unchanged,{state:base,changedNodes:0});
  const next = applyReflectionBatch(base,base,batch([],[],base.version,{base_rev:1,text:'Newer situation'})).state;
  assert.deepEqual([next.version,next.situation_rev],[3,2]);
  const noOp = batch([],[],base.version);
  assert.deepEqual(applyReflectionBatch(next,base,noOp),{state:next,changedNodes:0});
  assert.throws(()=>applyReflectionBatch(next,base,echo),{reason:'board-stale'});
  assert.throws(()=>applyReflectionBatch(next,base,batch([],[lock('b1',1)],base.version)),
    {diagnostic:'base_revs_footprint'});
});

test('reflection situation limits count UTF-8 bytes', () => {
  const base = board();
  const text = '🙂'.repeat(512);
  const change = applyReflectionBatch(base,base,batch([],[],0,{base_rev:0,text}));
  assert.equal(change.state.situation,text);
  assert.equal(change.state.situation_rev,1);
  assert.throws(()=>applyReflectionBatch(base,base,batch([],[],0,{base_rev:0,text:text + 'x'})),
    {diagnostic:'wire_shape'});
});

test('a cut compacting a terminal dependent does not shrink the fork footprint', () => {
  const base = board([node(1),node(2,{after:['b1'],status:'done',terminal_cut:0})],{cut_count:1,version:1});
  const current = advanceWorkingStateCut(base).state;
  assert.deepEqual(current.nodes,[base.nodes[0]]);
  const before = serializeWorkingState(current);
  const drop = [{op:'drop',id:'b1'}];
  assert.throws(()=>applyReflectionBatch(current,base,batch(drop,[lock('b1',1)],base.version)),
    {reason:'board-stale',diagnostic:'base_revs_footprint'});
  const complete = batch(drop,[lock('b1',1),lock('b2',1)],base.version);
  assert.equal(applyReflectionBatch(base,base,complete).state.nodes[0].status,'dropped');
  assert.throws(()=>applyReflectionBatch(current,base,complete), error =>
    error.reason === 'board-stale' && error.diagnostic === undefined);
  assert.equal(serializeWorkingState(current),before);
});

test('batch-local parents resolve through their temporary IDs', () => {
  const base = board();
  const before = serializeWorkingState(base);
  const root = add('t1',{join:'and',status:null});
  assert.throws(()=>applyReflectionBatch(base,base,batch([root,add('t2',{parent:'b1'})])),
    {reason:'board-reference-unknown'});
  assert.equal(serializeWorkingState(base),before);
  const {state} = applyReflectionBatch(base,base,batch([root,add('t2',{parent:'t1'})]));
  assert.deepEqual(state.nodes.map(({id,parent})=>[id,parent]),[['b1',null],['b2','b1']]);
});

test('an explicit SSE error after reflection content fails as a provider error', async t => {
  const state = board();
  const response = background(batch([add('t1')]),false,{error:{message:'Fixture upstream failure'}});
  const {result,events} = await singleFork(t,state,response);
  assert.ok(result.ok);
  assert.deepEqual(result.workingState,state);
  assert.deepEqual(eventOf(events,'working-state-reflection').map(({outcome,reason})=>[outcome,reason]),
    [['failed','provider']]);
  assert.equal(eventOf(events,diagnosticType).length,0);
  assert.ok(!eventOf(events,'working-state-commit').some(row=>row.cause === 'reflection'));
  expectClosed(events);
});

test('reflection closes a transient refusal without retrying', async t => {
  // R-PROVIDER-FAILURE: the foreground retry budget cannot extend a fork.
  for (const response of [
    new Response('{"error":{"code":503}}',{status:503,headers:{'retry-after':'0'}}),
    new Response('data: {"error":{"code":503}}\n\n',{headers:{'content-type':'text/event-stream'}}),
  ]) {
    const {result,events,payloads} = await singleFork(t,board(),response);
    assert.ok(result.ok);
    assert.equal(payloads.filter(isFork).length,1);
    assert.equal(eventOf(events,'provider-retry').length,0);
    assert.deepEqual(eventOf(events,'working-state-reflection').map(({outcome,reason})=>[outcome,reason]),
      [['failed','provider']]);
    expectClosed(events);
  }
});

test('a provider error or transport failure after a content_filter frame fails as a provider error', async t => {
  const state = board();
  const chunk1 = {id:'reflection-fixture',model:'fixture-backend',choices:[{index:0,delta:{role:'assistant',content:JSON.stringify(batch([add('t1')]))},finish_reason:null}]};
  const chunk2 = {id:'reflection-fixture',model:'fixture-backend',choices:[{index:0,delta:{},finish_reason:'content_filter'}]};
  const sseAfterFilter = new Response(
    [chunk1, chunk2, {error:{message:'Fixture upstream failure after filter'}}].map(c => `data: ${JSON.stringify(c)}\n\n`).join('') + 'data: [DONE]\n\n',
    {headers:{'content-type':'text/event-stream'}},
  );
  let pulls = 0;
  const transportAfterFilter = new Response(new ReadableStream({
    pull(controller) {
      if (pulls++ === 0) {
        controller.enqueue(new TextEncoder().encode(`data: ${JSON.stringify(chunk1)}\n\ndata: ${JSON.stringify(chunk2)}\n\n`));
        return;
      }
      controller.error(new Error('Fixture stream transport disconnect'));
    },
  }, {highWaterMark:0}), {headers:{'content-type':'text/event-stream'}});
  for (const response of [sseAfterFilter, transportAfterFilter]) {
    const {result,events} = await singleFork(t,state,response);
    assert.ok(result.ok);
    assert.deepEqual(result.workingState,state);
    assert.deepEqual(eventOf(events,'working-state-reflection').map(({outcome,reason})=>[outcome,reason]),
      [['failed','provider']]);
    assert.equal(eventOf(events,diagnosticType).length,0);
    assert.ok(!eventOf(events,'working-state-commit').some(row=>row.cause === 'reflection'));
    expectClosed(events);
  }
  assert.equal(pulls, 2);
});

test('a non-empty Board accepts a numerically sorted footprint with existing parent and prerequisite endpoints', async t => {
  const state = board([node(1,{join:'and',status:null}),node(2,{parent:'b1'}),node(10),node(11)],{version:2});
  const update = {op:'update',id:'b2',patch:{title:'Revised work with "quotes": {detail}'}};
  const newChild = add('t1',{parent:'b1',after:['b10']});
  const value = batch([update,newChild],[lock('b1',1),lock('b2',1),lock('b10',1)],state.version);
  const {result,events,payloads} = await singleFork(t,state,background(value));
  const fork = payloads.find(isFork);
  assert.equal(versionFromFork(fork),state.version);
  assert.ok(forkText(fork).split('\n').includes(JSON.stringify(batch([],[],state.version))));
  assert.ok(result.ok);
  assert.equal(result.workingState.nodes.find(row=>row.id === 'b2').title,update.patch.title);
  assert.deepEqual(result.workingState.nodes.at(-1).after,['b10']);
  assert.deepEqual(eventOf(events,'working-state-reflection').map(({outcome,reason})=>[outcome,reason]),[['applied',null]]);
  assert.equal(eventOf(events,'working-state-commit').filter(row=>row.cause === 'reflection').length,1);
  assert.equal(eventOf(events,diagnosticType).length,0);
  expectClosed(events);
});

test('each rejected fork is charged once and discards its whole batch with one bounded diagnostic', async t => {
  const state = board([node(1,{join:'and',status:null}),node(2,{parent:'b1'}),node(10,{after:['b2']}),node(11)]);
  const secret = 'private-reflection-sentinel';
  const revise = {op:'update',id:'b2',patch:{title:secret}};
  const child = add('t1',{parent:'b1',after:['b10']});
  const valid = batch([revise,child],[lock('b1',1),lock('b2',1),lock('b10',1)]);
  const withLocks = (...ids) => ({...valid,base_revs:ids.map(id=>lock(id,1))});
  const withRef = ref => batch([revise,add('t1',{refs:[ref]})],[lock('b2',1)]);
  const exact = JSON.stringify(valid);
  const functionCall = {name:'mutate',arguments:JSON.stringify({secret})};
  const toolCalls = [{index:0,id:'private-call',type:'function',function:functionCall}];
  const cases = [
    ['tool output','tool_output',background(valid,true,{stop:'tool_calls',delta:{tool_calls:toolCalls}})],
    ['tool calls with stop','tool_output',background(valid,true,{delta:{tool_calls:toolCalls}})],
    ['legacy function delta with stop','tool_output',background(valid,true,{delta:{function_call:functionCall}})],
    ['legacy function message with stop','tool_output',background(valid,true,{message:{function_call:functionCall}})],
    ['tool call message with stop','tool_output',background(valid,true,{message:{tool_calls:toolCalls}})],
    ['oversized UTF-8 output','oversized_output',background('é'.repeat(16_385),true,{raw:true})],
    ['length','incomplete_stop',background(valid,true,{stop:'length'})],
    ['content filter','incomplete_stop',background(valid,true,{stop:'content_filter'})],
    ['tool-call stop without a call','incomplete_stop',background(valid,true,{stop:'tool_calls'})],
    ['missing stop','incomplete_stop',background(valid,true,{stop:null})],
    ['normalized stop alias','incomplete_stop',background(valid,true,{stop:'end'})],
    ['malformed JSON','json_syntax',background(exact.slice(0,-1),true,{raw:true})],
    ['Markdown-fenced JSON','json_syntax',background('```json\n' + exact + '\n```',true,{raw:true})],
    ['duplicate JSON key','json_syntax',background(exact.replace('"ops":','"ops":[],"ops":'),true,{raw:true})],
    ['duplicate escaped nested key','json_syntax',
      background(exact.replace('"title":','"titl\\u0065":"Other title","title":'),true,{raw:true})],
    ['wire shape','wire_shape',background({...valid,extra:secret})],
    ['situation byte limit','wire_shape',background({...valid,situation:{base_rev:0,text:'é'.repeat(1025)}})],
    ['extra node','base_revs_footprint',background(withLocks('b1','b2','b10','b11')),'stale'],
    ['missing parent','base_revs_footprint',background(withLocks('b2','b10')),'stale'],
    ['missing prerequisite','base_revs_footprint',background(withLocks('b1','b2')),'stale'],
    ['wrong order','base_revs_footprint',background(withLocks('b1','b10','b2')),'stale'],
    ['duplicate footprint ID','base_revs_footprint',background(withLocks('b1','b2','b2','b10'))],
    ['duplicate footprint ID with another revision','base_revs_footprint',
      background({...valid,base_revs:[...valid.base_revs,lock('b2',2)]}),'stale'],
    ['unearned reference','unearned_ref',background(withRef({kind:'fact_id',id:secret}))],
    ['copied host stamp','wire_shape',
      background(withRef({kind:'state_key',id:secret,track:'value',stamp:{readings:[{id:secret,digest:'a'.repeat(64)}]}}))],
    ['stale snapshot version','board_stale',background({...valid,base_version:1}),'stale'],
    ['stale node revision','board_stale',background({...valid,base_revs:[lock('b1',1),lock('b2',2),lock('b10',1)]}),'stale'],
    ['stale situation revision','board_stale',background({...valid,situation:{base_rev:1,text:secret}}),'stale'],
    ['graph cycle','invalid_board',background(batch([
      {...revise,patch:{...revise.patch,after:['b10']}},
    ],[lock('b2',1),lock('b10',1)]))],
    ['unknown endpoint','other_semantic',background(batch([revise,add('t1',{parent:'b99'})],[lock('b2',1)]))],
  ];
  for (const [name,code,response,reason = 'invalid_batch'] of cases) await t.test(name,async t => {
    const before = serializeWorkingState(state);
    const {result,events} = await singleFork(t,state,response);
    assert.ok(result.ok);
    assert.equal(serializeWorkingState(result.workingState),before);
    assert.equal(serializeWorkingState(state),before);
    assert.ok(!eventOf(events,'working-state-commit').some(row=>row.cause === 'reflection'));
    const [row,...rest] = eventOf(events,'working-state-reflection');
    assert.deepEqual(rest,[]);
    assert.deepEqual([row.outcome,row.reason],['discarded',reason]);
    assert.deepEqual(Object.keys(row).sort(),[
      'actor_id','base_version','monotonic_ms','outcome','reason','request_id','reserved_usd','triggers','type','wall_time',
    ]);
    expectDiagnostic(events,row,code);
    assert.doesNotMatch(JSON.stringify(events),/private-reflection-sentinel|private-call|duplicate JSON key|board-reference-unknown|board-cycle/);
    const [completion] = eventOf(events,'response-complete').filter(row=>row.purpose === 'reflection');
    assert.deepEqual([completion.reported_cost_usd,completion.counted_cost_usd],['0.03','0.03']);
    expectClosed(events);
  });
});

test('foreground handoff wins a reflection race and retains disjoint reflected additions', async t => {
  const state = board([node(1),node(2)]);
  let player=0, reflected=false, dispatched=false;
  const {result,events,payloads,forwardedHandoffs}=await scenario(t,async (_init,payload)=>{
    if (isFork(payload)) {
      dispatched=true;
      return background(batch([
        {op:'update',id:'b1',patch:{title:'Background-only proposal'}},
        add('t1',{title:'Independent reflected work'}),
      ],[lock('b1',1)]));
    }
    if (++player===1) return look();
    await waitFor(()=>reflected);
    assert.equal(versionIn(payload),0);
    return reply(null,[['player_handoff',{...handoffArgs,board:{
      mode:'edit',base_version:0,base_revs:[lock('b1',1)],
      ops:[{op:'update',id:'b1',patch:{title:'Foreground title'}},add('t1',{title:'Foreground addition'})],
    }}]]);
  },{workingState:state,configuration:configs({}, {max_requests:1}),enabledTools:handoffTools,
    onEvent:event=>{if (event.type==='working-state-reflection'&&event.outcome==='applied') reflected=true;}});
  assert.ok(dispatched);
  assert.equal(result.reason,'handoff');
  assert.deepEqual(result.workingState.nodes.map(({id,title})=>[id,title]),[
    ['b1','Foreground title'],['b2','Work 2'],['b3','Independent reflected work'],['b4','Foreground addition']]);
  assert.deepEqual(forwardedHandoffs,[handoffArgs]);
  assert.equal(payloads.filter(isFork).length,1);
  assert.deepEqual(payloads.find(isFork).tools,payloads.find(payload => !isFork(payload)).tools);
  assert.ok(!eventOf(events,'context-manifest').some(event=>event.request_id==='request-2'),
    'fork has no player context manifest');
  assert.doesNotMatch(JSON.stringify(events),/Foreground title|Independent reflected work|Background-only proposal|Foreground addition/);
  expectClosed(events);
});

test('reflection coalesces cut and interval triggers behind one in-flight request', async t => {
  let player=0, forks=0, firstDone=false, pendingSignal, releaseFirst;
  const first = new Promise(resolve=>{releaseFirst=resolve;});
  const configuration = configs({context_cut:{high_mark:6000,low_mark:4500,min_free:1}},
    {every_decisions:1,max_requests:2});
  const {result,events}=await scenario(t,async (init,payload)=>{
    if (isFork(payload)) {
      forks++;
      if (forks===1) {pendingSignal=init.signal; return first;}
      assert.ok(firstDone);
      return background(batch([],[],versionFromFork(payload),{base_rev:0,text:''}));
    }
    player++;
    if (player===1) return look();
    if (player===2 || player===3) {
      await waitFor(()=>Boolean(pendingSignal));
      assert.equal(forks,1);
      assert.equal(pendingSignal.aborted,false);
      return look(14_000);
    }
    if (player===4) {
      releaseFirst(background(batch([],[],0,{base_rev:0,text:''})));
      await waitFor(()=>firstDone);
      return look();
    }
    return reply(null,[['player_finish',{summary:'End',board:{mode:'confirm',base_version:versionIn(payload)},
      disposition:'task_complete',report:'Done',source_ids:[],control_id:null}]]);
  },{configuration,onEvent:event=>{if(event.type==='working-state-reflection'&&event.request_id==='request-2')firstDone=true;}});
  assert.equal(result.ok,true);
  assert.equal(forks,2);
  const rows=eventOf(events,'working-state-reflection').filter(row=>row.request_id);
  assert.deepEqual(rows.map(row=>row.triggers),[['decision_interval'],['cut_pending','decision_interval']]);
  assert.ok(eventOf(events,'context-cut').some(row=>row.outcome==='cut'));
  expectClosed(events);
});

function forkText(payload) {
  const message=payload.messages.at(-1).content;
  return typeof message==='string'?message:message[0].text;
}

function versionFromFork(payload) {
  return JSON.parse(forkText(payload).split('\n').find(line=>line.startsWith('Board: ')).slice(7)).version;
}

test('a cut starts a fresh decision interval, while a cut skipped at max_requests leaves it intact', async t => {
  for (const exhaust of [false,true]) {
    let player = 0;
    const highAt = exhaust ? 12 : 5;
    const last = exhaust ? 17 : 19;
    const {result,events} = await scenario(t,(_init,payload)=>{
      if (isFork(payload)) return background(batch([],[],versionFromFork(payload)));
      player++;
      return player === last ? reply('Done',[['player_finish',{board:{mode:'confirm',base_version:versionIn(payload)},
        disposition:'task_complete',report:'Done',source_ids:[],control_id:null}]]) : look(player === highAt ? 14_000 : 16);
    },{configuration:configs({context_cut:{high_mark:6000,low_mark:4500,min_free:1}},
      {every_decisions:exhaust ? 8 : 10,max_requests:exhaust ? 1 : 2})});
    assert.equal(result.ok,true);
    const cadence = [];
    let decisions = 0;
    for (const row of events) {
      if (row.type === 'response-complete' && row.purpose === 'player') decisions++;
      if (row.type === 'request-start' && row.purpose === 'reflection') cadence.push([row.request_id,decisions]);
      if (row.type === 'working-state-reflection' && !row.request_id) cadence.push([row.triggers[0],decisions]);
    }
    const outcomes = eventOf(events,'working-state-reflection');
    assert.deepEqual(cadence,exhaust ? [['request-9',8],['cut_pending',13],['decision_interval',16]]
      : [['request-7',6],['request-18',16]]);
    assert.deepEqual(outcomes.map(({triggers,outcome,reason})=>[triggers,outcome,reason]),exhaust
      ? [[['decision_interval'],'unchanged',null],[['cut_pending'],'skipped','budget'],[['decision_interval'],'skipped','budget']]
      : [[['cut_pending'],'unchanged',null],[['decision_interval'],'unchanged',null]]);
    expectClosed(events);
  }
});

test('the shared budget declines an exact equality including the next foreground request and ending reserve', async t => {
  const {result,events} = await scenario(t,(_init,payload)=>{
    assert.equal(isFork(payload),false);
    return reply('Done',[],{prompt_tokens:11,completion_tokens:5,cost:0});
  },{configuration:configs({...waveTwoRoute,spend_limit_usd:'1.00776'},{spend_cap_usd:'0.75'}),finishReserveUsd:'0.25'});
  assert.equal(result.ok,true);
  assert.deepEqual(eventOf(events,'working-state-reflection').map(({outcome,reason,request_id,reserved_usd})=>
    [outcome,reason,request_id,reserved_usd]),[['skipped','budget',null,'0']]);
});

test('a $0.75 reflection cap admits twelve calls at the #1128 A02 mean charge', async t => {
  let settledForks = 0, sent = 0, player = 0;
  const {result,events} = await scenario(t,async (_init,payload)=>{
    if (isFork(payload)) {
      sent++;
      assert.equal(payload.max_tokens,4096);
      return background(batch([]),{prompt_tokens:28_000,completion_tokens:180,
        prompt_tokens_details:{cache_write_tokens:28_000},cost:0.0359});
    }
    assert.equal(payload.max_tokens,16_384);
    const previous = player++;
    if (previous >= 2) await waitFor(()=>settledForks === Math.floor(previous / 2));
    return previous === 24 ? reply('Done',[],{prompt_tokens:11,completion_tokens:5,cost:0}) : look();
  },{configuration:configs({...waveTwoRoute,spend_limit_usd:'5.50'},
    {every_decisions:2,max_requests:12,spend_cap_usd:'0.75'}),finishReserveUsd:'1.25',enabledTools:['mutate'],
    onEvent:event=>{if(event.type==='working-state-reflection') settledForks++;}});
  assert.equal(result.ok,true);
  assert.equal(sent,12);
  const outcomes = eventOf(events,'working-state-reflection');
  assert.equal(outcomes.length,12);
  assert.ok(outcomes.every(row=>row.outcome==='unchanged' && row.reserved_usd===waveTwoBound));
  const completions = eventOf(events,'response-complete').filter(row=>row.purpose==='reflection');
  assert.deepEqual(completions.map(row=>row.request_id),outcomes.map(row=>row.request_id));
  assert.ok(completions.every(row=>row.counted_cost_usd==='0.0359' && row.cost_counted_as==='provider-reported'));
  assert.deepEqual([events.at(-1).spent_usd,events.at(-1).unpriced_requests],['0.4308',0]);
  expectClosed(events);
});

test('unpriced and worst-case reflections consume the reservation under both budget limits', async t => {
  for (const [limit,maximum] of [['2',2],['1.1',1]]) {
    let player = 0, outcomes = 0, forks = 0;
    const {result,events} = await scenario(t,async (_init,payload)=>{
      if (isFork(payload)) {
        assert.equal(payload.max_tokens,4096);
        const usage = forks++ === 0 ? false : {prompt_tokens:262_144,completion_tokens:4096,
          prompt_tokens_details:{cache_write_tokens:262_144},cost:Number(waveTwoBound)};
        return background(batch([]),usage);
      }
      if (player > 0) await waitFor(()=>outcomes === player);
      return ++player === 4 ? reply('Done',[],{prompt_tokens:11,completion_tokens:5,cost:0}) : look();
    },{configuration:configs({...waveTwoRoute,spend_limit_usd:limit},{spend_cap_usd:'0.75',max_requests:4}),
      finishReserveUsd:'0.25',onEvent:event=>{if(event.type==='working-state-reflection') outcomes++;}});
    assert.equal(result.ok,true);
    assert.equal(forks,maximum);
    const rows = eventOf(events,'working-state-reflection');
    assert.deepEqual(rows.map(({outcome,reason,reserved_usd})=>[outcome,reason,reserved_usd]),[
      ...Array.from({length:maximum},()=>['unchanged',null,waveTwoBound]),
      ...Array.from({length:4-maximum},()=>['skipped','budget','0']),
    ]);
    assert.equal(events.at(-1).unpriced_requests,1);
    assert.equal(events.at(-1).spent_usd,maximum === 1 ? '0' : waveTwoBound);
    expectClosed(events);
  }
});

// R-OVERSPEND: one local fork per case tests that fallback exposure fits both limits.
test('reflections on zero-rate and mismatched-rate routes reserve the configured unpriced bound', async t => {
  const zeroRateModel = {...waveTwoRoute.model,cost:route().model.cost};
  const mismatchedModel = {...waveTwoRoute.model,cost:{...waveTwoRates,input:10}};
  for (const [name,model,limit,subcap,priced] of [
    ['zero rates at the reflection sub-cap',zeroRateModel,'2','0.25',false],
    ['zero rates at the shared limit',zeroRateModel,'1','0.75',false],
    ['rates above the configured bound',mismatchedModel,'1','0.25',true],
  ]) {
    await t.test(name,async t=>{
      let player = 0, outcomes = 0;
      const {result,events,payloads} = await scenario(t,async (_init,payload)=>{
        if (isFork(payload)) return background(batch([]),priced && {prompt_tokens:1,completion_tokens:2,cost:0.25});
        if (player > 0) await waitFor(()=>outcomes === player);
        return ++player === 3 ? reply('Done',[],{prompt_tokens:11,completion_tokens:5,cost:0}) : look();
      },{configuration:configs({...waveTwoRoute,model,unpriced_request_usd:'0.25',spend_limit_usd:limit},
        {spend_cap_usd:subcap,max_requests:4}),finishReserveUsd:'0.25',
        onEvent:event=>{if(event.type==='working-state-reflection') outcomes++;}});
      assert.equal(result.ok,true);
      assert.equal(payloads.filter(isFork).length,1);
      const rows = eventOf(events,'working-state-reflection');
      assert.deepEqual(rows.map(({outcome,reason,reserved_usd})=>[outcome,reason,reserved_usd]),[
        ['unchanged',null,'0.25'],['skipped','budget','0'],['skipped','budget','0'],
      ]);
      assert.ok(rows[0].request_id);
      assert.deepEqual([events.at(-1).spent_usd,events.at(-1).unpriced_requests],priced ? ['0.25',0] : ['0',1]);
      expectClosed(events);
    });
  }
});

test('a fenced HTTP attempt closes unpriced before settlement, with one foreground slot preserved for succession', async t => {
  let player=0, reflectionStarted=false, cancelled=false, released;
  const parked = new Promise(resolve=>{released=resolve;});
  const limit=1.069239;
  const {result,events}=await scenario(t,async (init,payload)=>{
    if (isFork(payload)) {
      reflectionStarted=true;
      init.signal.addEventListener('abort',()=>{cancelled=true;},{once:true});
      return parked;
    }
    if (++player===1) return look();
    await waitFor(()=>reflectionStarted);
    return reply(null,[['player_handoff',handoffArgs]]);
  },{configuration:configs({...waveTwoRoute,spend_limit_usd:String(limit)},{spend_cap_usd:'0.75'}),
    enabledTools:handoffTools,finishReserveUsd:'0.25'});
  assert.equal(result.reason,'handoff');
  assert.equal(cancelled,true);
  const length=events.length;
  released(background(batch([add('t1',{title:'Late result'})])));
  await realDelay(10);
  assert.equal(events.length,length,'a late transport does not emit events after settled');
  const reflection=eventOf(events,'response-complete').find(row=>row.purpose==='reflection');
  assert.deepEqual([reflection.cost_counted_as,reflection.reported_cost_usd,reflection.counted_cost_usd],['unpriced',null,null]);
  const rows = eventOf(events,'working-state-reflection');
  assert.deepEqual(rows.map(({reason,outcome})=>[reason,outcome]),[['fenced','discarded']]);
  expectDiagnostic(events,rows[0],'fenced');
  assert.ok(!eventOf(events,'working-state-commit').some(row=>row.cause==='reflection'));
  assert.ok(!result.workingState.nodes.some(row=>row.title==='Late result'));
  const settled=events.at(-1);
  assert.equal(rows[0].reserved_usd,waveTwoBound);
  const successorAllowance=limit-0.4096*settled.unpriced_requests-Number(settled.spent_usd);
  const next=await scenario(t,[reply(null,[['player_finish',{board:{mode:'confirm',base_version:result.workingState.version},
    disposition:'task_complete',report:'Successor finished',source_ids:[],control_id:null}]])], {
    configuration:{...route(),...waveTwoRoute,spend_limit_usd:successorAllowance.toFixed(6)},
    workingState:result.workingState,finishReserveUsd:'0.25',
  });
  assert.equal(next.result.ok,true);
  expectClosed(events);
  expectClosed(next.events);
});

const fixtures=new URL('../../../tests/fixtures/',import.meta.url);
const fromFixture=async path=>JSON.parse(await readFile(new URL(path,fixtures)));
// R-REGRESSION: one fixture checks the index against Board pins across revisions and readings.
test('the reflection index mirrors Board reference eligibility for the full graph and history', async () => {
  const knowledge = validateKnowledge(await fromFixture('delivered-knowledge-5/valid/full-graph-and-history.json'));
  const index = reflectionKnowledgeIndex(knowledge);
  expectReferenceEligibility(knowledge,index);
  assert.deepEqual(index.facts.find(row=>row.id==='tank-full').status,['contested','unverified_branch','needs_review']);
  const pin = boardEvidence(knowledge).pin({kind:'state_key',id:'shelter-tank',track:'value'});
  assert.deepEqual(pin.stamp.readings.map(row=>row.id),['tank-full','tank-empty']);
});

test('all explicit and ordinary Wave 2 read vectors and the public result goldens match the JS reader', async () => {
  const prefix='delivered-knowledge-5/';
  const knowledge=validateKnowledge(await fromFixture(prefix+'valid/wave2-full-delivery.json'));
  const vectors=await fromFixture('player-knowledge-5/wave2-read-vectors.json');
  for (const vector of vectors) {
    const path=vector.delivery??(vector.case==='withheld'?'valid/wave2-seeded-withholding.json':null);
    const snapshot=path?validateKnowledge(await fromFixture(prefix+path)):knowledge;
    const actual=readKnowledge(snapshot,vector.args.id_or_title,vector.args.by);
    assert.deepEqual(actual,vector.response,vector.case);
    if (actual.schema==='player-knowledge/5') assert.equal(validKnowledgeResult(actual),true,vector.case);
    if (vector.unfiltered_delivery) {
      const invalid=await fromFixture(prefix+vector.unfiltered_delivery);
      assert.throws(()=>validateKnowledge(invalid),/invalid-delivered-knowledge/);
    }
  }
  const full=validateKnowledge(await fromFixture(prefix+'valid/full-graph-and-history.json'));
  const read=await fromFixture('player-knowledge-5/read-state-key.json');
  assert.deepEqual(readKnowledge(full,read.identity),read);
  assert.equal(validKnowledgeResult(read),true);
  assert.equal(validKnowledgeResult(await fromFixture('player-knowledge-5/query-compact-hits.json')),true);
  assert.deepEqual(readKnowledge(knowledge,'!!!','history_topic').records,[]);
});

test('history body and arguments reach only the foreground and are excluded from fork input and telemetry', async t => {
  const directory=await mkdtemp(join(tmpdir(),'wave-two-history-'));
  t.after(()=>rm(directory,{recursive:true,force:true}));
  await mkdir(join(directory,'actors','001'),{recursive:true});
  const knowledge=await fromFixture('delivered-knowledge-5/valid/wave2-full-delivery.json');
  const privateBody='The portable tank held two litres.';
  const privateIntent='Archive history safety check only';
  let reflectionSettled=false;
  const {result,events,payloads}=await deliveryScenario(directory,{knowledge,
    configuration:configs({}, {every_decisions:4,max_requests:1}),enabledTools:['player_knowledge_read'],
    playerFetch:async count=>{
      if(count===1)return reply(null,[['player_knowledge_read',{id_or_title:'Malformed private history ID',by:'history_id',
        intent:privateIntent}]],true,undefined,'bad-history');
      if(count===2)return reply(null,[['player_knowledge_read',{id_or_title:'ended-reserve',by:'history_id',
        intent:privateIntent,cites:['private-history-cite']}]],true,undefined,'history');
      if(count===3)return reply(null,[['player_knowledge_read',{id_or_title:'west-tank',by:'id'}]],true,undefined,'ordinary');
      if(count===4)return reply(null,[['player_knowledge_read',{id_or_title:'west-tank',by:'id'}]],true,undefined,'ordinary-after');
      await waitFor(()=>reflectionSettled);
      return reply();
    },
    reflectionFetch:()=>background(batch([],[],0,{base_rev:0,text:''})),
    onEvent:event=>{if(event.type==='working-state-reflection')reflectionSettled=true;},
  });
  assert.ok(result.ok);
  const forks=payloads.filter(isFork);
  assert.equal(forks.length,1);
  const [fork]=forks;
  const text=JSON.stringify(fork);
  for(const privateText of [privateBody,privateIntent,'Malformed private history ID','private-history-cite']) {
    assert.ok(!text.includes(privateText),`Reflection leaked ${privateText}`);
  }
  assert.ok(!JSON.stringify(fork.messages).includes('history_id'));
  const precedingCallIds=new Set();
  const resultIds=[];
  for(const message of fork.messages) {
    if(message.role==='assistant') {
      for(const call of message.tool_calls??[])precedingCallIds.add(call.id);
    } else if(message.role==='tool') {
      assert.ok(!['bad-history-0','history-0'].includes(message.tool_call_id));
      assert.ok(precedingCallIds.has(message.tool_call_id),`Missing assistant call for ${message.tool_call_id}`);
      resultIds.push(message.tool_call_id);
    }
  }
  assert.ok(resultIds.includes('ordinary-0'));
  assert.equal(eventOf(events,'working-state-reflection')[0].outcome,'unchanged');
  assert.ok(payloads.filter(payload=>!isFork(payload)).some(payload=>JSON.stringify(payload).includes(privateBody)));
  const start=eventOf(events,'tool-start').find(row=>row.tool_call_id==='history-0');
  const outcome=eventOf(events,'tool-result').find(row=>row.tool_call_id==='history-0');
  assert.deepEqual(start.arguments,{by:'history_id'});
  assert.deepEqual(outcome.result,{history:{version:'v31',by:'history_id',record_count:1,more:false,outcome:'ok'}});
  assert.deepEqual(eventOf(events,'tool-result').find(row=>row.tool_call_id==='bad-history-0').result,
    {history:{version:null,by:'history_id',record_count:0,more:false,outcome:'error'}});
  assert.doesNotMatch(JSON.stringify(events), /Archive history safety check only|private-history-cite|The portable tank held two litres/);
  expectClosed(events);
});
