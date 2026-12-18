import test from 'node:test';
import assert from 'node:assert/strict';
import { tmpdir } from 'node:os';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { PassThrough } from 'node:stream';
import { McpClient } from '@earendil-works/pi-mcp';
import { runHost } from '../host.mjs';
import { emptyWorkingState } from '../working-state.mjs';
import { realDelay, python, fixture, model, route, usageRecord, reply, scenario, handoffArgs, handoffTools, emptyKnowledge, png } from './host-scenario.mjs';
import { knowledge } from './delivery-scenario.mjs';
import { appendFile, mkdir, mkdtemp, rm } from 'node:fs/promises';
import { join } from 'node:path';

const stopCommand = {schema:'player-control/1',id:'a'.repeat(32),session:'2'.repeat(32),actor_id:'actor-3',type:'orderly_stop'};

test('declared inherited control gates startup until its bound command arrives',async t=>{
  let connections=0,fetches=0,dispatches=0;
  t.mock.method(McpClient.prototype,'connect',async()=>{connections++;});
  t.mock.method(McpClient.prototype,'listTools',async()=>[{name:'observe',inputSchema:{type:'object',properties:{},additionalProperties:false}}]);
  t.mock.method(McpClient.prototype,'callTool',async()=>{dispatches++;throw Error('No ordinary action is permitted');});
  t.mock.method(McpClient.prototype,'close',async()=>{});
  const control=new PassThrough();
  const running=runHost({knowledge:emptyKnowledge(),session:stopCommand.session,actorId:stopCommand.actor_id,pendingControlId:stopCommand.id,control,
    configuration:route(),mcpConfig:{command:resolve(python),args:[fixture],cwd:tmpdir(),enabled:true,required:true,enabled_tools:['observe'],startup_timeout_sec:2,tool_timeout_sec:2},
    context:'Frozen player guide',opening:'Actor opening: offline fixture.', prompt:'Ongoing task',model:model.id,effort:'off',fetch:async()=>{fetches++;return reply(null,[['player_finish',{disposition:'external_stop_complete',report:'Stopped',source_ids:[],control_id:stopCommand.id}]]);}});
  await realDelay(30);
  assert.deepEqual([connections,fetches,dispatches],[0,0,0],'parent scheduling delay cannot permit successor work');
  control.write(JSON.stringify(stopCommand)+'\n');
  const result=await running;
  assert.equal(result.reason,'external_stop_complete');assert.equal(result.ok,true);
  assert.deepEqual([connections,fetches,dispatches],[1,1,0]);
});

for(const ending of ['eof','wrong-id']) test(`pending startup control ${ending} fails before MCP or provider`,async t=>{
  let connections=0,fetches=0;
  t.mock.method(McpClient.prototype,'connect',async()=>{connections++;});
  const control=new PassThrough();
  const running=runHost({knowledge:emptyKnowledge(),session:stopCommand.session,actorId:stopCommand.actor_id,pendingControlId:stopCommand.id,control,
    configuration:route(),mcpConfig:{command:resolve(python),args:[fixture],cwd:tmpdir(),enabled:true,required:true,enabled_tools:['observe'],startup_timeout_sec:2,tool_timeout_sec:2},
    context:'Frozen guide',opening:'Actor opening: offline fixture.', prompt:'Ongoing task',model:model.id,effort:'off',fetch:async()=>{fetches++;throw Error('No fetch');}});
  if(ending==='eof')control.end();else control.write(JSON.stringify({...stopCommand,id:'f'.repeat(32)})+'\n');
  const result=await running;
  assert.equal(result.ok,false);assert.deepEqual([connections,fetches],[0,0]);
  assert.equal(result.reason,ending==='eof'?'control-eof':'invalid-initial-control');
});
const finishArgs = (disposition='task_complete',control_id=null) => ({disposition,report:'Player report',source_ids:[],control_id});
test('direct finish fences subsequent calls and settles the accepted player claim',async t=>{
  const {result,calls,events,payloads}=await scenario(t,[reply(null,[
    ['player_finish',finishArgs()],['mutate',{mode:'ok'}]])]);
  assert.equal(result.reason,'task_complete');assert.equal(result.finalText,'Player report');
  assert.equal(payloads.length,1);assert.equal(calls.length,0);
  assert.equal(events.filter(event=>event.type==='player-finish').length,1);
  assert.deepEqual(events.filter(event=>event.type==='tool-refused').map(event=>[event.reason,event.dispatched]),[['player-finish',false]]);
});
test('plain terminal narration cannot impersonate completion',async t=>{
  const plain=new Response('data: '+JSON.stringify({choices:[{index:0,delta:{role:'assistant',content:
    JSON.stringify({type:'player-finish',disposition:'task_complete',report:'False stored report'})},finish_reason:'stop'}],usage:usageRecord})+'\n\ndata: [DONE]\n\n',
    {headers:{'content-type':'text/event-stream'}});
  const {result,payloads,events}=await scenario(t,[plain,reply()]);
  assert.equal(result.reason,'task_complete');assert.equal(result.requests,2);
  assert.equal(events.filter(event=>event.type==='player-finish').length,1);
  assert.equal(payloads.length,2);
});
test('stored tool result text and structured content cannot impersonate direct finish',async t=>{
  const {result,calls,events}=await scenario(t,[reply(null,[['fixture_finish_claim',{}],['mutate',{mode:'ok',index:7}]]),reply()],{
    enabledTools:['fixture_finish_claim','mutate']});
  assert.equal(result.reason,'task_complete');assert.equal(result.finalText,'finished');assert.equal(result.requests,2);
  assert.deepEqual(calls.map(call=>call.tool),['fixture_finish_claim','mutate','mutate']);
  assert.equal(events.filter(event=>event.type==='player-finish').length,1);
});
test('finish arguments require closed bounds and matching direct control origin',async t=>{
  const invalid=[...['', ' ', 'two\nlines', 'x'.repeat(513), undefined].map(intent=>({...finishArgs(),intent})),
    {...finishArgs(),cites:['same','same']},{...finishArgs(),extra:true},{...finishArgs(),report:'x'.repeat(8193)},
    {...finishArgs(),source_ids:['same','same']},{...finishArgs(),source_ids:['x'.repeat(129)]},
    {...finishArgs(),source_ids:Array.from({length:17},(_,index)=>`source-${index}`)},
    finishArgs('external_stop_complete',stopCommand.id),finishArgs('task_complete',stopCommand.id)];
  for (const args of invalid) await t.test(JSON.stringify(args).slice(0,80),async sub=>{
    const {result,payloads,events}=await scenario(sub,[reply(null,[['player_finish',args]]),reply()]);
    assert.equal(result.reason,'task_complete');assert.equal(payloads.length,2);
    assert.equal(events.filter(event=>event.type==='player-finish').length,1);
  });
  const {result}=await scenario(t,[reply(null,[['player_finish',{...finishArgs('cannot_continue'),source_ids:['2'.repeat(32)+'-'+'f'.repeat(32),'fallible source reference']} ]])]);
  assert.equal(result.reason,'cannot_continue');
});
test('partial control lines and duplicate identical commands latch once before Agent construction',async t=>{
  const line=JSON.stringify(stopCommand)+'\n';
  const {result,events,payloads}=await scenario(t,[reply(null,[['player_finish',finishArgs('external_stop_complete',stopCommand.id)]])],{
    controlReady:control=>{control.write(line.slice(0,17));control.write(line.slice(17));control.write(line);}});
  assert.equal(result.ok,true);assert.equal(result.reason,'external_stop_complete');assert.equal(result.control_id,stopCommand.id);
  assert.equal(events.filter(event=>event.type==='control-accepted').length,1);
  const text=JSON.stringify(payloads[0]);assert.ok(text.includes('Automation control: orderly stop requested'));
  assert.ok(text.includes(stopCommand.id));assert.ok(!text.includes('Save/Quit'));
});
test('accepted stop overrides handoff advice in a context-capacity notice', async t => {
  const configuration = {...route(), model:{...model, contextWindow:6000}, context_reserve_tokens:5800};
  const {result, payloads} = await scenario(t,
    [reply(null, [['player_finish', finishArgs('external_stop_complete', stopCommand.id)]])], {
      configuration, enabledTools:handoffTools,
      controlReady:control => control.write(JSON.stringify(stopCommand) + '\n'),
    });
  assert.equal(result.reason, 'external_stop_complete');
  const notice = payloads[0].messages.at(-1).content[0].text;
  assert.match(notice, /Host context capacity.*Follow your frozen assignment's ending actions/);
  assert.doesNotMatch(notice, /player_handoff/);
});
test('pending control supersedes the unsent pre-control batch without cancelling a dispatched call',async t=>{
  let control;
  const {result,calls,events,payloads}=await scenario(t,[reply(null,[['mutate',{mode:'ok',index:1}],['mutate',{mode:'ok',index:2}]]),
    reply(null,[['player_handoff',handoffArgs]]),reply(null,[['player_finish',finishArgs('external_stop_complete',stopCommand.id)]])],{
    enabledTools:handoffTools,controlReady:value=>{control=value;},onEvent:event=>{
      if(event.type==='tool-start'&&event.tool==='mutate') control.write(JSON.stringify(stopCommand)+'\n');
    }});
  assert.equal(result.reason,'external_stop_complete');assert.equal(payloads.length,3);
  assert.deepEqual(calls.map(call=>[call.tool,call.phase,call.index]),[['mutate','start',1],['mutate','end',1]]);
  assert.deepEqual(events.filter(event=>event.type==='tool-refused').map(event=>[event.tool,event.delivery,event.dispatched]),
    [['mutate','undelivered',false],['player_handoff','undelivered',false]]);
});
test('orderly stop fences a pre-control response and leaves budget for finishing input',async t=>{
  let control;
  const configuration=route();
  const {result,calls,events,payloads}=await scenario(t,[
    reply(null,[['mutate',{mode:'ok',index:1}]]),
    reply(null,[['mutate',{mode:'ok',index:2}]]),
    reply(null,[['player_finish',finishArgs('external_stop_complete',stopCommand.id)]]),
  ],{
    configuration,
    controlReady:value=>{control=value;},
    onEvent:event=>{
      if(event.type==='response-headers'&&event.request_id==='request-1') {
        control.write(JSON.stringify(stopCommand)+'\n');
      }
    }});
  assert.equal(result.reason,'external_stop_complete');
  assert.equal(payloads.length,3);
  assert.equal(events.find(event=>event.type==='tool-refused').delivery,'undelivered');
  assert.deepEqual(calls.map(call=>[call.phase,call.index]),[['start',2],['end',2]]);
  assert.equal(events.find(event=>event.type==='settled').spent_usd,'0.000114');
});
test('an already dispatched sealed handoff can settle with the accepted control identity',async t=>{
  let control;
  const {result,calls,events}=await scenario(t,[reply(null,[['player_handoff',handoffArgs],['mutate',{mode:'ok'}]])],{
    enabledTools:handoffTools,controlReady:value=>{control=value;},onEvent:event=>{
      if(event.type==='tool-start'&&event.tool==='player_handoff') control.write(JSON.stringify(stopCommand)+'\n');
    }});
  assert.equal(result.reason,'handoff');assert.equal(result.control_id,stopCommand.id);assert.equal(result.requests,1);
  assert.deepEqual(calls.map(call=>call.tool),['player_handoff']);
  assert.equal(events.filter(event=>event.type==='handoff').length,1);
});
test('control EOF, malformed, oversized, wrong binding and conflicts fail closed',async t=>{
  const cases=[['control-eof',control=>control.end()],['control-too-large',control=>control.write('x'.repeat(4097))],
    ['invalid-control',control=>control.write('{\n')],['invalid-control',control=>control.write(Buffer.from([255,10]))],
    ['invalid-control',control=>control.write(JSON.stringify({...stopCommand,session:'f'.repeat(32)})+'\n')],
    ['invalid-control',control=>control.write(JSON.stringify({...stopCommand,actor_id:'f'.repeat(32)})+'\n')],
    ['invalid-control',control=>control.write(JSON.stringify({...stopCommand,schema:'player-control/0'})+'\n')],
    ['invalid-control',control=>control.write(JSON.stringify({...stopCommand,extra:true})+'\n')],
    ['invalid-control',control=>control.write(JSON.stringify(stopCommand).replace('"id":','"id":"a","id":')+'\n')],
    ['conflicting-control',control=>{control.write(JSON.stringify(stopCommand)+'\n');control.write(JSON.stringify({...stopCommand,id:'b'.repeat(32)})+'\n');}]];
  for(const [reason,send] of cases) await t.test(reason,async sub=>{
    let control;
    const {result,payloads}=await scenario(sub,[reply()],{controlReady:value=>{control=value;},onEvent:event=>{
      if(event.type==='mcp-connected') send(control);
    }});
    assert.equal(result.ok,false);assert.equal(result.reason,reason);assert.equal(payloads.length,0);
  });
});
test('cancellation still dominates a directly accepted finish claim',async t=>{
  const controller=new AbortController();
  const {result,events}=await scenario(t,[reply()],{signal:controller.signal,onEvent:event=>{
    if(event.type==='player-finish') controller.abort();
  }});
  assert.equal(events.filter(event=>event.type==='player-finish').length,1);
  assert.equal(result.reason,'cancelled');assert.equal(result.finalText,'');
});

test('control during transport backoff supersedes only the unsent retry', async t => {
  let pipe;
  const {result, events, payloads} = await scenario(t, [
    new Response('{}', {status:503, headers:{'retry-after-ms':'5000'}}),
    reply(null, [['player_finish', finishArgs('external_stop_complete', stopCommand.id)]]),
  ], {controlReady:control => { pipe = control; }, onEvent:event => {
    if (event.type === 'provider-retry' && event.stage === 'eligible') {
      setImmediate(() => pipe.write(JSON.stringify(stopCommand) + '\n'));
    }
  }});
  assert.equal(result.reason, 'external_stop_complete');
  assert.equal(payloads.length, 2);
  assert.ok(!JSON.stringify(payloads[0].messages).includes(stopCommand.id));
  assert.match(JSON.stringify(payloads[1].messages), new RegExp(`control_id: ${stopCommand.id}`));
  assert.deepEqual(events.filter(event => event.type === 'request-start').map(event => event.logical_request_id),
    ['request-1', 'request-2']);
  assert.deepEqual(events.filter(event => event.type === 'response-complete').map(event => event.request_id),
    ['request-1', 'request-2']);
  assert.equal(events.some(event => event.type === 'provider-retry' && event.stage === 'started'), false);
});

// Production-capture compound-state matrix: the real player guide and the real tool schemas (dumped from
// harness/player_tools.py) drive the host; only the MCP transport and the provider are stubbed.
const repoRoot = fileURLToPath(new URL('../../..', import.meta.url));
const realTools = () => Object.entries(JSON.parse(execFileSync(resolve(python),['-c',
  'import json;from harness.player_tools import tool_specs as t;print(json.dumps({k:[v[0],v[1]] for k,v in t().items()}))'],
  {cwd:repoRoot,encoding:'utf8'}))).map(([name,[description,inputSchema]])=>({name,description,inputSchema}));
const uncertainInput = {content:[{type:'text',text:'partial'}],structuredContent:{schema:'player-computer-operation/2',kind:'input',
  status:'partial',actor_id:stopCommand.actor_id,session:stopCommand.session,operation_id:'1'.repeat(32)}};
const retired = /host-timeout|final actor|Save & Quit|Save\/Quit|spend-reserve-reached/;
const completedInput = {content:[{type:'text',text:'input done'}],structuredContent:{schema:'player-computer-operation/2',kind:'input',
  status:'completed',actor_id:stopCommand.actor_id,session:stopCommand.session,operation_id:'2'.repeat(32)}};
async function production(t,sequence,{configuration=route(),onEvent,onStart,pendingControlId=null,inputResult=uncertainInput,observations=false,knowledgeUpdates,beforeFetch,workingState}={}) {
  const defs=realTools(),dispatched=[];let observed=0;
  t.mock.method(McpClient.prototype,'connect',async()=>{});
  t.mock.method(McpClient.prototype,'close',async()=>{});
  t.mock.method(McpClient.prototype,'listTools',async()=>defs);
  t.mock.method(McpClient.prototype,'callTool',async name=>{
    dispatched.push(name);
    if(name==='computer_input')return inputResult;
    if(name==='computer_observe'&&observations){
      const n=++observed;
      // Screen text makes each removed turn outweigh a cut's fixed continuity record and marker.
      return {content:[{type:'text',text:`Observation ${n}\n${'Fixture screen text. '.repeat(60)}`},{type:'image',data:png,mimeType:'image/png'}],
        structuredContent:{schema:'player-computer-operation/2',kind:'observe',status:'completed',actor_id:stopCommand.actor_id,
          session:stopCommand.session,operation_id:n.toString(16).padStart(32,'0'),seq:n,source:{source_id:`${stopCommand.session}-${n}`}}};
    }
    return {content:[{type:'text',text:`${name} ok`}]};
  });
  const control=new PassThrough(),events=[],payloads=[];let index=0;
  onStart?.(control,events,payloads);
  const result=await runHost({knowledge:knowledgeUpdates?knowledge('v1'):emptyKnowledge(),knowledgeUpdates,session:stopCommand.session,actorId:stopCommand.actor_id,pendingControlId,control,
    configuration,workingState,context:await readFile(resolve(repoRoot,'docs/player-guide.md'),'utf8'),opening:'Actor opening: offline fixture.', prompt:'Offline mission',model:model.id,effort:'off',
    mcpConfig:{command:resolve(python),args:[],cwd:tmpdir(),enabled:true,required:true,enabled_tools:defs.map(def=>def.name),startup_timeout_sec:2,tool_timeout_sec:2},
    fetch:async(_url,init)=>{payloads.push(JSON.parse(init.body));await beforeFetch?.(payloads.length);return sequence[index++];},
    onEvent:event=>{events.push(event);onEvent?.(event,control,payloads);}});
  return {result,events,payloads,dispatched};
}
const send = control => control.write(JSON.stringify(stopCommand)+'\n');
const refusals = events => events.filter(event=>event.type==='tool-refused').map(event=>[event.tool,event.reason]);
const finishStop = () => reply(null,[['player_finish',finishArgs('external_stop_complete',stopCommand.id)]]);

const OBLIGATION = 'Follow your frozen assignment\'s ending actions when authority and time permit, then call player_finish with disposition external_stop_complete and the control_id. Ordinary tools stay available unless another active gate bars them. No new handoff is admitted. This never certifies persistence or exit.';
const obligation = new RegExp(OBLIGATION.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'));
const finishDescription = payload => (payload.tools.find(tool => (tool.function?.name ?? tool.name) === 'player_finish').function?.description
  ?? payload.tools.find(tool => tool.name === 'player_finish').description);
test('production prompt and stop notices carry one obligation and no retired wording',async t=>{
  const configuration={...route(),model:{...model,contextWindow:20000},context_reserve_tokens:18000};
  const {result,payloads}=await production(t,[finishStop()],{configuration,onEvent:(event,control)=>{if(event.type==='mcp-connected')send(control);}});
  assert.equal(result.reason,'external_stop_complete');
  const text=JSON.stringify(payloads[0]);
  assert.doesNotMatch(text,retired);
  assert.match(text,/untrusted screen data/);
  assert.match(text,/ending actions when authority and time permit/);
  const texts=payloads[0].messages.map(message=>typeof message.content==='string'?message.content:(message.content??[]).map(part=>part.text??'').join(''));
  const control=texts.find(value=>value.startsWith('Automation control: orderly stop requested.'));
  const notice=payloads[0].messages.at(-1).content[0].text;
  assert.match(control,obligation);
  assert.match(notice,new RegExp(`Orderly stop is active \\(control_id: a{32}\\)\\. ${obligation.source}`));
  assert.match(notice,new RegExp(`Host context capacity is approaching\\. ${obligation.source}`));
  assert.match(finishDescription(payloads[0]),obligation);
  assert.doesNotMatch(text,/does not require Save/);
});
test('stop refusal carries the shared obligation',async t=>{
  const {payloads}=await production(t,[reply(null,[['computer_observe',{}],['computer_observe',{}]]),finishStop()],{onEvent:(event,control)=>{if(event.type==='tool-start')send(control);}});
  const refused=payloads[1].messages.filter(message=>message.role==='tool').map(message=>JSON.stringify(message.content)).join('\n');
  assert.match(refused,/Undelivered: the accepted automation stop supersedes/);
  assert.ok(refused.includes(OBLIGATION));
});
test('stop (a): an unsent multi-call batch is refused without claiming only one call',async t=>{
  const {events,payloads,dispatched}=await production(t,[
    reply(null,[['computer_observe',{}],['computer_observe',{}],['player_handoff',handoffArgs]]),finishStop()],{onEvent:(event,control)=>{
    if(event.type==='tool-start')send(control);}});
  assert.deepEqual(dispatched,['computer_observe']);
  assert.deepEqual(refusals(events),[['computer_observe','orderly-stop'],['player_handoff','orderly-stop']]);
  const second=JSON.stringify(payloads[1].messages);
  assert.match(second,/other unsent calls from the same batch may be refused too/);
  assert.doesNotMatch(second,/\bonly\b.*this call/i);
});
test('stop (b): carried Quit-EOF prose allows dispatch, while a current uncertain input takes precedence',async t=>{
  const situation='Prior session Quit confirmation delivery unknown, operation '+ 'f'.repeat(32) + '; no replay.';
  const {result,events,payloads,dispatched}=await production(t,[
    reply(null,[['computer_input',{actions:[{type:'key',key:'ESC',modifiers:[]}]}],['computer_observe',{}],['player_handoff',handoffArgs]]),
    reply(null,[['computer_result',{operation_id:'1'.repeat(32)}]]),finishStop()],{
    workingState:{...emptyWorkingState(),situation},onEvent:(event,control)=>{
    if(event.type==='tool-result'&&event.tool==='computer_input')send(control);}});
  assert.ok(JSON.stringify(payloads[0].messages).includes(situation));
  assert.deepEqual(dispatched,['computer_input','computer_result']);
  assert.deepEqual(refusals(events),[['computer_observe','uncertain-input'],['player_handoff','uncertain-input']]);
  assert.equal(result.reason,'external_stop_complete');
  assert.equal(result.control_id,stopCommand.id);
  assert.equal(events.find(event=>event.type==='player-finish').control_id,stopCommand.id);
  const refused=payloads[1].messages.filter(message=>message.role==='tool').slice(1).map(message=>JSON.stringify(message.content));
  assert.equal(refused.length,2);
  for(const text of refused){
    assert.match(text,/Not sent: an earlier computer_input in this turn has a partial or unknown delivery\. Collect it with computer_result/);
    assert.doesNotMatch(text,/Ordinary tools (?:remain|stay) available/);
  }
});
test('pre-cut watermark calls for changed plan items only and continued play without a handoff',async t=>{
  const observe=(promptTokens=11)=>reply(null,[['computer_observe',{}]],{prompt_tokens:promptTokens,completion_tokens:5,total_tokens:promptTokens+5,cost:0.000038});
  const configuration={...route(),context_cut:{high_mark:90_000,low_mark:80_000,min_free:1},max_context_images:5};
  const {result,payloads}=await production(t,[observe(80_000),reply()],{
    configuration,observations:true});
  assert.equal(result.reason,'task_complete');
  const notice=payloads.at(-1).messages.at(-1).content[0].text;
  assert.match(notice,/routine context cut.*not a handoff signal.*update_plan when a goal, premise, or readiness condition changes/s);
  assert.match(notice,/If the current plan still captures the work, continue normal play/);
  assert.doesNotMatch(notice,/Host context capacity|player_handoff/);
});
test('stop (c): context-capacity notice defers to the stop and omits handoff advice',async t=>{
  const configuration={...route(),model:{...model,contextWindow:20000},context_reserve_tokens:18000};
  const {payloads}=await production(t,[finishStop()],{configuration,onEvent:(event,control)=>{if(event.type==='mcp-connected')send(control);}});
  const notice=payloads[0].messages.at(-1).content[0].text;
  assert.match(notice,/Orderly stop is active \(control_id: a{32}\)/);
  assert.match(notice,obligation);
  assert.doesNotMatch(notice,/player_handoff|host-timeout/);
});
test('stop (c2): an earlier capacity warning qualifies handoff advice and never contradicts the later stop',async t=>{
  const configuration={...route(),model:{...model,contextWindow:20000},context_reserve_tokens:18000};
  const {result,payloads}=await production(t,[reply(null,[['computer_observe',{}]]),finishStop()],{configuration,onEvent:(event,control)=>{
    if(event.type==='tool-result'&&event.tool==='computer_observe')send(control);}});
  assert.equal(result.reason,'external_stop_complete');
  const all=JSON.stringify(payloads[1].messages);
  assert.match(all,/Use player_handoff to continue with fresh context while no orderly stop is active/);
  assert.match(all,/Orderly stop is active/);
  const last=payloads[1].messages.at(-1).content[0].text;
  assert.doesNotMatch(last,/player_handoff/);
  assert.match(last,obligation);
});
test('stop (d): a demonstrably due context cut is fenced while the stop is visible',async t=>{
  const coverage=n=>({schema:'coverage-update-entry/1',session:stopCommand.session,actor_id:stopCommand.actor_id,
    operation_id:n.toString(16).padStart(32,'0'),version:'v1',restored:false});
  const run=async stop=>{
    const dir=await mkdtemp(join(tmpdir(),'player-stop-cut-'));t.after(()=>rm(dir,{recursive:true,force:true}));
    const list=join(dir,'knowledge-updates.jsonl');await mkdir(dir,{recursive:true});await appendFile(list,'');
    const publish=async n=>{await appendFile(list,JSON.stringify(coverage(n))+'\n');await realDelay(1200);};
    const observe=()=>reply(null,[['computer_observe',{}]],{cost:0});
    const sequence=[observe(),observe(),observe(),observe(),finishStop()];
    const configuration={...route(),context_cut:{high_mark:90_000,low_mark:80_000,min_free:1},max_context_images:1};
    return production(t,sequence,{configuration,observations:true,knowledgeUpdates:list,beforeFetch:n=>n===2||n===3?publish(n-1):undefined,
      // Baseline triggers its first due cut on request-3 (once removed turns outweigh the cut's continuity record and marker); send the stop at the preceding tool result.
      onEvent:(event,control)=>{if(stop&&event.type==='tool-result'&&event.request_id==='request-2')send(control);}});
  };
  const baseline=await run(false);
  const cuts=value=>value.events.filter(event=>event.type==='context-cut'&&event.outcome==='cut');
  assert.ok(cuts(baseline).length>=1,'cut is due without the stop '+JSON.stringify(baseline.events.filter(event=>/cut|knowledge/.test(event.type))));
  assert.equal(cuts(baseline)[0].request_id,'request-3');
  const stopped=await run(true);
  assert.equal(cuts(stopped).length,0);
  assert.ok(stopped.payloads.at(-1).messages.some(message=>JSON.stringify(message).includes('Automation control: orderly stop requested')));
  assert.ok(!stopped.payloads.some(payload=>payload.messages.some(message=>JSON.stringify(message.content).startsWith('"BEGIN CONTEXT CUT')||JSON.stringify(message.content).startsWith('[{"type":"text","text":"BEGIN CONTEXT CUT'))));
});
test('stop (e)(f): an inherited stop gates startup, refuses a new handoff, then eligible input leads to the finish',async t=>{
  let sentAt=null;
  const {result,events,dispatched,payloads}=await production(t,[
    reply(null,[['player_handoff',handoffArgs]]),reply(null,[['computer_input',{actions:[{type:'key',key:'ESC',modifiers:[]}]}]]),finishStop()],{
    pendingControlId:stopCommand.id,inputResult:completedInput,onStart:(control,seenEvents,seenPayloads)=>{
      setTimeout(()=>{sentAt={events:seenEvents.map(event=>event.type),payloads:seenPayloads.length};send(control);},40);}});
  assert.deepEqual(sentAt,{events:['host-start'],payloads:0});
  assert.equal(result.reason,'external_stop_complete');assert.equal(result.control_id,stopCommand.id);
  assert.deepEqual(refusals(events),[['player_handoff','orderly-stop']]);
  assert.deepEqual(dispatched,['computer_input']);
  assert.ok(events.some(event=>event.type==='tool-result'&&event.tool==='computer_input'));
  assert.equal(payloads.length,3);
});
