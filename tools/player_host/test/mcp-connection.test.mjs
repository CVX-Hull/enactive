import test from 'node:test';
import assert from 'node:assert/strict';
import { join, resolve } from 'node:path';
import { mkdtemp, rm, readdir, mkdir } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { deliveryScenario } from './delivery-scenario.mjs';
import { fileURLToPath } from 'node:url';
import { PassThrough } from 'node:stream';
import { createHash } from 'node:crypto';
import { emptyWorkingState, workingStateSchema } from '../working-state.mjs';
import { runHost, validateMcpConfiguration, INPUT_LIMIT_BYTES } from '../host.mjs';
import { python, model, route, reply, scenario, assertRequestMetadata, emptyKnowledge } from './host-scenario.mjs';

test('frozen MCP config rejects disabled and malformed fields', ()=>{
  const valid={command:'python',args:[],cwd:'/',enabled:true,enabled_tools:['observe'],startup_timeout_sec:1,tool_timeout_sec:1};
  assert.doesNotThrow(()=>validateMcpConfiguration(valid));
  for (const change of [{enabled:false},{required:'yes'},{args:'bad'},{enabled_tools:['observe','observe']},{tool_timeout_sec:NaN},{tools:{observe:false}},{ambient:1}]) {
    assert.throws(()=>validateMcpConfiguration({...valid,...change}));
  }
});

const root=fileURLToPath(new URL('../../../',import.meta.url));
const productionRoot=process.env.ENACTIVE_TEST_PRODUCTION_ROOT ?? root;
async function fixtureWorkspace(t) {
  const workspace=await mkdtemp(join(tmpdir(),'enactive-player-fixture-'));
  t.after(async()=>{
    await rm(workspace,{recursive:true,force:true});
    await assert.rejects(readdir(workspace),{code:'ENOENT'});
  });
  return workspace;
}
function productionMcp(workspace, enabled_tools, actorId) {
  return {command:resolve(python),args:[fileURLToPath(new URL('./delivery-mcp.py',import.meta.url)), join(productionRoot,'tests/fixtures/delivered-knowledge-5/valid/empty.json'),'--stdio','--workspace',workspace,...(actorId ? ['--actor-id',actorId] : [])],
    cwd:productionRoot,enabled:true,enabled_tools,startup_timeout_sec:5,tool_timeout_sec:2};
}
test('real production MCP discovery forwards all exact current actor-only tool schemas', async t=>{
  const workspace=await fixtureWorkspace(t);
  const { execFile } = await import('node:child_process');
  const { promisify } = await import('node:util');
  const {stdout}=await promisify(execFile)(python,['-c','import json; from harness.player_tools import tool_specs; print(json.dumps({name:{"schema":schema,"description":description} for name,(description,schema) in tool_specs().items()}))'],{cwd:productionRoot,maxBuffer:INPUT_LIMIT_BYTES});
  const expected=JSON.parse(stdout), payloads=[], bodies=[], events=[];
  const chosen=Object.keys(expected);
  assert.equal(chosen.length,10);
  assert.ok(chosen.includes('player_hint'));
  assert.ok(chosen.every(name=>!name.startsWith('player_memory_')&&!name.startsWith('player_program_')));
  const result=await runHost({knowledge:emptyKnowledge(),finishReserveUsd:'0',session:'2'.repeat(32),actorId:'3'.repeat(32),pendingControlId:null,control:new PassThrough(),configuration:route(),mcpConfig:productionMcp(workspace,chosen),
    context:'Frozen current player guide',prompt:'Do not call tools.',model:model.id,effort:'off',
    timeoutSeconds:10,env:{OFFLINE_TEST_KEY:'fixture-key'},
    fetch:async(_url,init)=>{bodies.push(init.body);payloads.push(JSON.parse(init.body));return reply();},onEvent:e=>events.push(e)});
  assert.equal(result.ok,true);
  assertRequestMetadata(events,bodies);
  assert.deepEqual(payloads[0].tools.map(tool=>tool.function.name),[...chosen,'player_finish']);
  for(const tool of payloads[0].tools.filter(tool=>!['player_finish','player_handoff'].includes(tool.function.name))) {
    assert.deepEqual(tool.function.parameters,expected[tool.function.name].schema);
    assert.equal(tool.function.description,expected[tool.function.name].description);
    for(const key of ['actor_id','session','token']) assert.equal(Object.hasOwn(tool.function.parameters.properties,key),false);
  }
  const handoff=payloads[0].tools.find(tool=>tool.function.name==='player_handoff').function;
  assert.deepEqual(handoff.parameters,workingStateSchema('handoff_arguments'));
  assert.ok(chosen.includes('computer_result')&&chosen.includes('player_result'));
  assert.ok(chosen.every(name=>!name.startsWith('enactive_')));
  assert.ok(payloads[0].messages[0].content.includes('Only basic computer control is authoritative'));
  assert.throws(()=>process.kill(events.find(e=>e.type==='mcp-connected').child_pid,0),{code:'ESRCH'});
});

test('transport onError latches immediately before any pending-call rejection',async t=>{
  const {result,calls,payloads}=await scenario(t,[reply(null,[['mutate',{mode:'malformed',index:1}],['mutate',{mode:'ok',index:2}]]),reply()]);
  assert.equal(result.ok,false);assert.equal(result.reason,'mcp-transport-error');
  assert.deepEqual(calls.map(call=>call.index),[1]);assert.equal(payloads.length,1);
});
test('host deadline covers stalled MCP initialization and closes child',async t=>{
  const {result,payloads}=await scenario(t,[reply()],{timeoutSeconds:1,fixtureStartupDelay:30});
  assert.equal(result.ok,false);assert.equal(result.reason,'host-timeout');assert.equal(payloads.length,0);
});
test('the lifecycle MCP fixture publishes identity and consumes the startup delay before importing MCP',async t=>{
  // R-REGRESSION: inspect the import boundary directly so CI scheduling
  // cannot hide a late PID publication or a duplicated delay.
  const workspace=await fixtureWorkspace(t);
  const {execFile}=await import('node:child_process');
  const {promisify}=await import('node:util');
  await promisify(execFile)(python,['-c',`
import builtins, json, os, runpy, sys, time
from pathlib import Path

sys.argv = sys.argv[1:]
pid_file = Path(sys.argv[2])
delays = []
time.sleep = delays.append
real_import = builtins.__import__
def check_import(name, globals=None, locals=None, fromlist=(), level=0):
    if name == "mcp.server.mcpserver" and globals["__name__"] == "__main__":
        assert pid_file.read_text() == str(os.getpid())
        assert json.loads(pid_file.with_suffix(".env").read_text()) == dict(os.environ)
        assert delays == [30]
        if Path(globals["__file__"]).name == "player_host_mcp.py":
            raise SystemExit(0)
    return real_import(name, globals, locals, fromlist, level)
builtins.__import__ = check_import
runpy.run_path(sys.argv[0], run_name="__main__")
raise AssertionError("shared fixture did not reach its import boundary")
`,fileURLToPath(new URL('./lifecycle-mcp.py',import.meta.url)),join(workspace,'calls.jsonl'),join(workspace,'pid'),'30'],
  {timeout:10000});
});
test('missing allowlisted tool fails before provider call and closes child',async t=>{
  const {result,payloads}=await scenario(t,[reply()],{enabledTools:['missing_tool']});
  assert.equal(result.ok,false);assert.equal(result.reason,'missing-required-tools');assert.equal(payloads.length,0);
});

test('production MCP preserves actual source JSON and PNG through Pi while event images are references',async t=>{
  const workspace=await fixtureWorkspace(t);
  const payloads=[],bodies=[],events=[];
  const result=await runHost({knowledge:emptyKnowledge(),finishReserveUsd:'0',session:'2'.repeat(32),actorId:'3'.repeat(32),pendingControlId:null,control:new PassThrough(),configuration:route(),mcpConfig:productionMcp(workspace,['computer_observe','player_source']),
    context:'Offline current pixel fixture',prompt:'Read actual source pixels.',model:model.id,
    effort:'off',timeoutSeconds:10,env:{OFFLINE_TEST_KEY:'fixture-key'},
    fetch:async(_url,init)=>{
      bodies.push(init.body);payloads.push(JSON.parse(init.body));
      if(payloads.length===1)return reply(null,[['computer_observe',{}]]);
      if(payloads.length===2) {
        const shown=JSON.parse(events.find(e=>e.type==='tool-result').result.content[0].text);
        return reply(null,[['player_source',{source_id:shown.source_id}]],true,undefined,'read');
      }
      return reply();
    },onEvent:e=>events.push(e)});
  assert.equal(result.ok,true);assert.equal(payloads.length,3);
  assertRequestMetadata(events,bodies);
  const observed=events.find(e=>e.type==='tool-result');
  // The model reads the short result; the trace holds the full operation record beside it.
  const original=observed.result.structuredContent;
  assert.deepEqual(JSON.parse(observed.result.content[0].text),{schema:'player-computer-result/2',status:'completed',
    source_id:original.source.source_id,width:4,height:4});
  const toolMessage=payloads[1].messages.find(message=>message.role==='tool');
  const sentText=typeof toolMessage.content==='string'?toolMessage.content:toolMessage.content.filter(part=>part.type==='text').map(part=>part.text).join('');
  assert.equal(sentText,observed.result.content[0].text);
  assert.ok(!sentText.includes('receipts')&&!sentText.includes('actor_id'));
  assert.equal(original.schema,'player-computer-operation/1');assert.equal(original.status,'completed');
  assert.ok(original.receipts.length>0&&original.receipts[0].schema==='computer-receipt/2');
  assert.equal(original.source.schema,'computer-source/1');
  assert.equal(original.source.width,4);assert.equal(original.source.height,4);
  const images=payloads[2].messages.flatMap(message=>Array.isArray(message.content)?message.content:[])
    .filter(part=>part.type==='image_url');
  assert.equal(images.length,2);
  assert.equal(images[0].image_url.url,images[1].image_url.url);
  const pngBytes=Buffer.from(images[0].image_url.url.split(',')[1],'base64');
  assert.equal(createHash('sha256').update(pngBytes).digest('hex'),original.source.sha256);
  const references=events.filter(e=>e.type==='tool-result').flatMap(e=>e.result.content)
    .filter(part=>part.type==='image_reference');
  assert.equal(references.length,2);
  assert.ok(references.every(part=>part.bytes===pngBytes.length&&part.sha256===original.source.sha256));
  assert.ok(!JSON.stringify(events).includes(pngBytes.toString('base64')));
  assert.throws(()=>process.kill(events.find(e=>e.type==='mcp-connected').child_pid,0),{code:'ESRCH'});
});
test('production MCP sealed handoff settles after earlier ordinary tool without followup inference or dispatch',async t=>{
  const workspace=await fixtureWorkspace(t);
  const payloads=[],bodies=[],events=[];
  const result=await runHost({knowledge:emptyKnowledge(),finishReserveUsd:'0',session:'a'.repeat(32),actorId:'3'.repeat(32),pendingControlId:null,control:new PassThrough(),configuration:route(),mcpConfig:productionMcp(workspace,['computer_observe','player_handoff'],'3'.repeat(32)),
    context:'Offline current actor handoff fixture',prompt:'Retain unfinished context and hand off.',
    model:model.id,effort:'off',timeoutSeconds:10,env:{OFFLINE_TEST_KEY:'fixture-key'},
    fetch:async(_url,init)=>{
      bodies.push(init.body);payloads.push(JSON.parse(init.body));
      return reply(null,[['computer_observe',{}],['player_handoff',{summary:'synthetic unfinished work'}],['computer_observe',{}]]);
    },onEvent:e=>events.push(e)});
  assert.deepEqual(result,{ok:true,reason:'handoff',requests:1,player_requests:1,finalText:'',control_id:null,workingState:{...emptyWorkingState(), version:1, situation_rev:1, situation:'synthetic unfinished work'}});
  assertRequestMetadata(events,bodies);
  assert.deepEqual(events.filter(e=>e.type==='tool-start').map(e=>e.tool),['computer_observe','player_handoff']);
  const sealed=events.find(e=>e.type==='tool-result'&&e.tool==='player_handoff').result;
  assert.deepEqual(JSON.parse(sealed.content[0].text),{schema:'player-computer-result/2',status:'sealed'});
  const value=sealed.structuredContent;
  assert.equal(value.schema,'player-computer-operation/1');assert.equal(value.status,'sealed');
  assert.equal(value.handoff.schema,'player-handoff/1');assert.equal(value.handoff.grants_authority,false);
  const event=events.find(e=>e.type==='handoff');
  assert.equal(event.handoff_id,value.operation_id);assert.equal(event.session,value.session);
  assert.equal(event.actor_id,value.actor_id);assert.equal(event.context_id,value.handoff.context_id);
  assert.equal(event.context_sha256,value.handoff.context_sha256);assert.equal(event.grants_authority,false);
  assert.deepEqual(events.filter(e=>e.type==='tool-refused').map(e=>[e.tool,e.reason,e.dispatched]),[['computer_observe','handoff',false]]);
  assert.throws(()=>process.kill(events.find(e=>e.type==='mcp-connected').child_pid,0),{code:'ESRCH'});
});

test('production MCP foreign actor handoff cannot settle or dispatch later input',async t=>{
  const workspace=await fixtureWorkspace(t);
  const events=[];
  const result=await runHost({knowledge:emptyKnowledge(),finishReserveUsd:'0',session:'a'.repeat(32),actorId:'2'.repeat(32),pendingControlId:null,control:new PassThrough(),configuration:route(),
    mcpConfig:productionMcp(workspace,['computer_observe','player_handoff'],'3'.repeat(32)),context:'Offline foreign actor fixture',
    prompt:'Retain unfinished context.',model:model.id,effort:'off',timeoutSeconds:10,env:{OFFLINE_TEST_KEY:'fixture-key'},
    fetch:async()=>reply(null,[['player_handoff',{summary:'Foreign actor'}],['computer_observe',{}]]),onEvent:event=>events.push(event)});
  assert.equal(result.ok,false);assert.equal(result.reason,'invalid-handoff-receipt');assert.equal(result.requests,1);
  assert.deepEqual(events.filter(event=>event.type==='tool-start').map(event=>event.tool),['player_handoff']);
  assert.equal(events.filter(event=>event.type==='handoff').length,0);
  assert.throws(()=>process.kill(events.find(event=>event.type==='mcp-connected').child_pid,0),{code:'ESRCH'});
});

// The caller owns the workspace even when the child cannot run Python teardown.
test('fixture workspace is removed after a terminated MCP child',async t=>{
  let workspace;
  await t.test('terminate child',async child=>{
    workspace=await fixtureWorkspace(child);
    let childPid;
    const result=await runHost({knowledge:emptyKnowledge(),
      finishReserveUsd:'0',session:'2'.repeat(32),actorId:'3'.repeat(32),pendingControlId:null,control:new PassThrough(),
      configuration:route(),mcpConfig:productionMcp(workspace,['computer_observe']),context:'Fixture',prompt:'Observe.',
      model:model.id,effort:'off',timeoutSeconds:10,env:{OFFLINE_TEST_KEY:'fixture-key'},
      fetch:async()=>reply(null,[['computer_observe',{}]]),
      onEvent:event=>{if(event.type==='mcp-connected') {childPid=event.child_pid;process.kill(childPid,'SIGKILL');}}});
    assert.equal(result.ok,false);
    assert.ok(childPid);
    assert.throws(()=>process.kill(childPid,0),{code:'ESRCH'});
  });
  await assert.rejects(readdir(workspace),{code:'ENOENT'});
});

test('delivery fixture removes its nested workspace on success and failure',async t=>{
  const directory=await mkdtemp(join(tmpdir(),'enactive-delivery-test-'));
  t.after(()=>rm(directory,{recursive:true,force:true}));
  const check=async()=>assert.deepEqual((await readdir(directory)).filter(name=>name.startsWith('enactive-player-fixture-')),[]);
  const {result}=await deliveryScenario(directory);
  assert.equal(result.ok,true);
  await check();
  await rm(join(directory,'actors','001','host.jsonl'));
  await mkdir(join(directory,'actors','001','host.jsonl'));
  await assert.rejects(deliveryScenario(directory),{code:'EISDIR'});
  await check();
});
