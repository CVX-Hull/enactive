import test from 'node:test';
import assert from 'node:assert/strict';
import { advanceWorkingStateCut, emptyWorkingState, workingStateSha256 } from '../working-state.mjs';
import { McpClient } from '@earendil-works/pi-mcp';
import { board, node } from './board-fixture.mjs';
import { reply, route, scenario, handoffArgs, handoffTools, handoffId, sessionId, actorId, collectArgs, usageRecord } from './host-scenario.mjs';

test('completed handoff fences later batch inputs and ends even after an earlier ordinary tool',async t=>{
  const {result,payloads,calls,events,forwardedHandoffs}=await scenario(t,[reply('not a final gameplay report',[
    ['mutate',{mode:'ok',index:1}],['player_handoff',handoffArgs],['mutate',{mode:'ok',index:2}]
  ])],{enabledTools:handoffTools});
  assert.deepEqual(result,{ok:true,reason:'handoff',requests:1,player_requests:1,finalText:'',control_id:null,workingState:{...emptyWorkingState(), version:1, situation_rev:1, situation:handoffArgs.summary}});
  assert.equal(payloads.length,1);
  assert.deepEqual(forwardedHandoffs,[handoffArgs]);
  assert.doesNotMatch(JSON.stringify(events), /Retain current context|base_version.{0,8}confirm/);
  assert.deepEqual(calls.filter(c=>c.tool==='mutate').map(c=>[c.phase,c.index]),[['start',1],['end',1]]);
  assert.equal(events.filter(e=>e.type==='handoff').length,1);
  const receipt=events.find(e=>e.type==='tool-result'&&e.tool==='player_handoff').result;
  assert.equal(receipt.structuredContent.handoff.operation_id,handoffId);
  assert.deepEqual(events.filter(e=>e.type==='tool-refused').map(e=>[e.tool,e.reason,e.dispatched]),[['mutate','handoff',false]]);
});
test('direct handoff settles without another model turn',async t=>{
  const {result,calls}=await scenario(t,[reply(null,[['player_handoff',handoffArgs]])],{enabledTools:handoffTools});
  assert.equal(result.reason,'handoff');assert.equal(result.ok,true);assert.equal(result.requests,1);
  assert.deepEqual(calls.map(c=>c.tool),['player_handoff']);
});
test('oversized UTF-8 summaries and Board footprint diagnostics reach the actor as bounded errors', async t => {
  const oversized = 'é'.repeat(1025);
  const initial = board([node(1)],{version:1});
  const confirm = {mode:'confirm',base_version:1};
  const finish = {disposition:'task_complete',report:'Done',source_ids:[],control_id:null};
  const {result,payloads,events,calls} = await scenario(t,[
    reply(null,[['player_handoff',{summary:oversized,board:confirm}]],true,undefined,'long'),
    reply(null,[['player_finish',{...finish,summary:oversized,board:confirm}]],true,undefined,'long-finish'),
    reply(null,[['player_handoff',{summary:'',board:{mode:'edit',base_version:1,base_revs:[],
      ops:[{op:'update',id:'b1',patch:{title:'Changed'}}]}}]],true,undefined,'footprint'),
    reply(null,[['player_finish',{...finish,summary:'é'.repeat(1024),board:confirm}]]),
  ],{enabledTools:handoffTools,workingState:initial});
  assert.equal(result.ok,true);
  assert.equal(Buffer.byteLength(result.workingState.situation),2048);
  const refusals = events.filter(event => event.type === 'tool-refused');
  assert.deepEqual(refusals.map(({reason,dispatched})=>[reason,dispatched]),
    [['summary-too-long',false],['summary-too-long',false],['board-stale',false]]);
  for (const [id,expected] of [['long-0',{error:'summary-too-long'}],['long-finish-0',{error:'summary-too-long'}],
    ['footprint-0',{error:'board-stale',diagnostic:'base_revs_footprint'}]]) {
    const {content} = payloads.at(-1).messages.find(message => message.tool_call_id === id);
    assert.ok(content.includes(JSON.stringify(expected)),content);
  }
  assert.equal(calls.length,0);
});
test('only this host pending or uncertain handoff can settle through collection',async t=>{
  for(const mode of ['pending','transport-uncertain']) await t.test(mode,async sub=>{
    const {result,calls,forwardedHandoffs,events}=await scenario(sub,[
      reply(null,[['player_handoff',{...handoffArgs,mode}]]),
      reply(null,[['computer_result',collectArgs]])
    ],{enabledTools:handoffTools});
    assert.equal(result.reason,'handoff');assert.equal(result.ok,true);assert.equal(result.requests,2);
    assert.deepEqual(calls.map(c=>c.tool),['player_handoff','computer_result']);
    assert.deepEqual(forwardedHandoffs,[{summary:handoffArgs.summary,intent:`Fixture handoff mode: ${mode}`}]);
    const commit = events.find(e=>e.type==='working-state-commit');
    assert.equal(commit.request_id,'request-1');
    assert.equal(commit.state_sha256,workingStateSha256(result.workingState));
  });
});
const lifecycleBoards = {
  confirm:{mode:'confirm', base_version:4},
  reopen:{mode:'edit', base_version:4, base_revs:[{id:'b1', rev:4}],
    ops:[{op:'update', id:'b1', patch:{status:'open'}}]},
};
for (const [choice, lifecycleBoard] of Object.entries(lifecycleBoards)) {
  test(`collecting a pending handoff keeps an intervening cut with a ${choice} lifecycle Board`, async t => {
    const initial = board([node(1, {rev:4, status:'done', terminal_cut:0}), node(2, {after:['b1']})],
      {version:4, cut_count:1});
    const staged = [], discarded = [], persisted = [];
    const {result, events} = await scenario(t, [
      reply(null, [['mutate', {mode:'ok', index:1}]], true, undefined, 'earlier'),
      reply(null, [['player_handoff', {...handoffArgs, mode:'pending', board:lifecycleBoard}]],
        {...usageRecord, prompt_tokens:40_000, total_tokens:40_005}, undefined, 'pending'),
      reply(null, [['computer_result', collectArgs]], true, undefined, 'collect'),
    ], {enabledTools:handoffTools, workingState:initial,
      configuration:{...route(), context_cut:{high_mark:20_000, low_mark:5_000, min_free:1}},
      stageWorkingState:async state => {
        staged.push(state);
        return {discard:async () => discarded.push(state), commit:async () => persisted.push(state)};
      }});
    assert.equal(result.reason, 'handoff');
    const cut = events.find(event => event.type === 'context-cut' && event.outcome === 'cut');
    assert.equal(cut?.request_id, 'request-3');
    assert.equal(cut.working_state_cut_count, 2);
    assert.equal(result.workingState.cut_count, 2);
    assert.equal(result.workingState.version, cut.working_state_version + 1);
    assert.equal(result.workingState.situation, handoffArgs.summary);
    assert.equal(staged.length, 2);
    assert.deepEqual(discarded, [staged[0]]);
    assert.deepEqual(persisted, [result.workingState]);
    const compacted = advanceWorkingStateCut(initial).state;
    const cutCommit = events.find(event => event.type === 'working-state-commit' && event.cause === 'cut');
    assert.equal(cutCommit?.state_sha256, workingStateSha256(compacted));
    assert.deepEqual(compacted.nodes.map(node => node.id), ['b2']);
    if (choice === 'reopen') {
      assert.deepEqual(result.workingState.nodes.map(node => node.id), ['b1', 'b2']);
      const [reopened] = persisted[0].nodes;
      assert.equal(staged[0].nodes[0].rev, 5);
      assert.equal(reopened.rev, 5);
      assert.equal(reopened.status, 'open');
      assert.equal(reopened.terminal_cut, null);
    } else {
      const [remaining] = result.workingState.nodes;
      assert.deepEqual(result.workingState.nodes.map(node => node.id), ['b2']);
      assert.deepEqual(remaining.after, []);
      assert.deepEqual(remaining.retained_after, [{id:'b1', status:'done'}]);
    }
    assert.equal(events.find(event => event.type === 'handoff').working_state_sha256, workingStateSha256(persisted[0]));
  });
}

test('a fresh successor can inspect issuance without ending its host',async t=>{
  const {result,events}=await scenario(t,[
    reply(null,[['computer_result',collectArgs]]),reply()
  ],{enabledTools:handoffTools});
  assert.equal(result.reason,'task_complete');assert.equal(result.requests,2);
  assert.equal(events.filter(e=>e.type==='handoff').length,0);
});
test('proven nonadmission cannot arm settlement of another issuance',async t=>{
  const {result,events}=await scenario(t,[reply(null,[['player_handoff',{...handoffArgs,mode:'not-admitted'}]]),
    reply(null,[['computer_result',collectArgs]]),reply()],{enabledTools:handoffTools});
  assert.equal(result.reason,'task_complete');assert.equal(result.requests,3);
  assert.equal(events.filter(e=>e.type==='handoff').length,0);
});
test('ordinary plain-text collection errors preserve explicit correction',async t=>{
  const {result}=await scenario(t,[
    reply(null,[['player_handoff',{...handoffArgs,mode:'pending'}]]),
    reply(null,[['computer_result',{...collectArgs,mode:'plain-error'}]]),
    reply(null,[['computer_result',collectArgs]])
  ],{enabledTools:handoffTools});
  assert.equal(result.reason,'handoff');assert.equal(result.requests,3);
});
test('refused and failed handoffs allow a new explicit model decision',async t=>{
  for(const mode of ['refused','error']) await t.test(mode,async sub=>{
    const {result,events}=await scenario(sub,[reply(null,[['player_handoff',{...handoffArgs,mode}]]),reply()],{enabledTools:handoffTools});
    assert.equal(result.reason,'task_complete');assert.equal(result.requests,2);
    assert.equal(events.filter(e=>e.type==='handoff').length,0);
  });
});
test('a pending handoff refuses player_finish until a definitive refusal collection clears it',async t=>{
  // R-REGRESSION (#946): a finish beside an unresolved handoff could settle an actor whose handoff later seals,
  // and a refused collection left the actor holding a pending origin that nothing could resolve.
  for(const mode of ['pending','transport-uncertain']) await t.test(mode,async sub=>{
    const {result,events,payloads}=await scenario(sub,[
      reply(null,[['player_handoff',{...handoffArgs,mode}]]),
      reply(),
      reply(null,[['computer_result',{...collectArgs,mode:'refused'}]]),
      reply()
    ],{enabledTools:handoffTools});
    assert.equal(result.ok,true);assert.equal(result.reason,'task_complete');assert.equal(result.requests,4);
    const refusedFinish=payloads[2].messages.filter(m=>m.role==='tool').at(-1).content;
    assert.match(typeof refusedFinish==='string'?refusedFinish:JSON.stringify(refusedFinish),/handoff-pending/);
    assert.equal(events.filter(e=>e.type==='player-finish').length,1,'only the finish after the refusal is accepted');
    assert.equal(events.filter(e=>e.type==='handoff').length,0);
  });
});
test('incoherent claimed handoffs stop before another input or provider request',async t=>{
  for(const mode of ['foreign','old','legacy','context','actor','operation','session','authority','sealed-wall','malformed']) await t.test(mode,async sub=>{
    const {result,calls,payloads}=await scenario(sub,[reply(null,[['player_handoff',{...handoffArgs,mode}],['mutate',{mode:'ok'}]])],{enabledTools:handoffTools});
    assert.equal(result.ok,false);assert.equal(result.reason,'invalid-handoff-receipt');
    assert.equal(payloads.length,1);assert.deepEqual(calls.map(c=>c.tool),['player_handoff']);
  });
});
test('reading a different operation cannot settle this host pending handoff',async t=>{
  for(const args of [{operation_id:'4'.repeat(32)},{operation_id:'unrelated'}]) await t.test(args.operation_id,async sub=>{
    // The unrelated read leaves the original pending, so finishing waits for its own refused collection.
    const {result,events}=await scenario(sub,[reply(null,[['player_handoff',{...handoffArgs,mode:'pending'}]]),
      reply(null,[['computer_result',args]]),reply(null,[['computer_result',{...collectArgs,mode:'refused'}]]),reply()],
      {enabledTools:handoffTools});
    assert.equal(result.ok,true);assert.equal(result.reason,'task_complete');assert.equal(result.requests,4);
    assert.equal(events.filter(e=>e.type==='handoff').length,0);
  });
});
test('cancellation dominates an otherwise coherent handoff',async t=>{
  const controller=new AbortController();
  const {result,events}=await scenario(t,[reply(null,[['player_handoff',handoffArgs]])],{
    enabledTools:handoffTools,signal:controller.signal,onEvent:e=>{if(e.type==='handoff')controller.abort();}});
  assert.equal(events.filter(e=>e.type==='handoff').length,1);
  assert.equal(result.ok,false);assert.equal(result.reason,'cancelled');assert.equal(result.finalText,'');
});
test('owned cleanup failure dominates handoff settlement',async t=>{
  const original=McpClient.prototype.close;
  McpClient.prototype.close=async function(){await original.call(this);throw new Error('fixture cleanup failure');};
  try {
    const {result}=await scenario(t,[reply(null,[['player_handoff',handoffArgs]])],{enabledTools:handoffTools});
    assert.equal(result.ok,false);assert.equal(result.reason,'mcp-cleanup-failed');assert.equal(result.finalText,'');
  } finally {McpClient.prototype.close=original;}
});

test('handoff event contains only immutable actor context bindings and no authority',async t=>{
  const {result,events}=await scenario(t,[reply(null,[['player_handoff',handoffArgs]])],{enabledTools:handoffTools});
  const {type,wall_time,monotonic_ms,request_id,tool_call_id,...event}=events.find(e=>e.type==='handoff');
  assert.deepEqual(event,{session:sessionId,actor_id:actorId,handoff_id:handoffId,
    context_id:'4'.repeat(32),context_sha256:'5'.repeat(64),working_state_sha256:workingStateSha256(result.workingState),grants_authority:false});
});
test('matching original collection rejects different session actor or nested operation bindings',async t=>{
  for(const mode of ['session','actor','operation','foreign','old','legacy']) await t.test(mode,async sub=>{
    const {result,calls,payloads}=await scenario(sub,[
      reply(null,[['player_handoff',{mode:'pending'}]]),
      reply(null,[['computer_result',{...collectArgs,mode}],['mutate',{mode:'ok'}]])
    ],{enabledTools:handoffTools});
    assert.equal(result.reason,'invalid-handoff-receipt');assert.equal(payloads.length,2);
    assert.deepEqual(calls.map(c=>c.tool),['player_handoff','computer_result']);
  });
});
test('one pending original handoff cannot be replaced by another direct receipt',async t=>{
  const {result,calls,payloads}=await scenario(t,[reply(null,[['player_handoff',{mode:'pending'}]]),
    reply(null,[['player_handoff',{mode:'another-pending'}]]),reply(null,[['computer_result',collectArgs]])],{enabledTools:handoffTools});
  assert.equal(result.reason,'handoff');assert.equal(payloads.length,3);
  assert.match(JSON.stringify(payloads[2]), /handoff-pending/);
  assert.deepEqual(calls.map(c=>c.tool),['player_handoff','computer_result']);
});
test('isError handoff cannot establish a pending origin even when it carries a sealed receipt',async t=>{
  const {result,events}=await scenario(t,[reply(null,[['player_handoff',{mode:'error'}]]),
    reply(null,[['computer_result',collectArgs]]),reply()],{enabledTools:handoffTools});
  assert.equal(result.reason,'task_complete');assert.equal(result.requests,3);
  assert.equal(events.filter(e=>e.type==='handoff').length,0);
});
test('the full record owns a direct handoff receipt even when extra text follows the short result',async t=>{
  const {result}=await scenario(t,[reply(null,[['player_handoff',{mode:'extra-text'}]])],{enabledTools:handoffTools});
  assert.equal(result.reason,'handoff');assert.equal(result.requests,1);
});
test('the model reads the short handoff result and the trace holds the full record beside it',async t=>{
  const {events,payloads}=await scenario(t,[reply(null,[['player_handoff',{...handoffArgs,mode:'pending'}]]),reply()],{enabledTools:handoffTools});
  const result=events.find(e=>e.type==='tool-result'&&e.tool==='player_handoff').result;
  assert.equal(result.structuredContent.schema,'player-computer-operation/2');
  assert.equal(result.structuredContent.operation_id,handoffId);
  const sent=payloads[1].messages.find(m=>m.role==='tool').content;
  const text=typeof sent==='string'?sent:sent.map(part=>part.text).join('');
  assert.equal(JSON.parse(text.replace(/^MCP isError: true/,'')).schema,'player-computer-result/2');
  assert.ok(!text.includes('actor_id')&&!text.includes('session')&&!text.includes('receipts'));
});
test('the retired result name is not a handoff receipt',async t=>{
  const {result,payloads}=await scenario(t,[reply(null,[['player_handoff',{...handoffArgs,mode:'retired-result'}],['mutate',{mode:'ok'}]])],{enabledTools:handoffTools});
  assert.equal(result.ok,false);assert.equal(result.reason,'invalid-handoff-receipt');assert.equal(payloads.length,1);
});
test('a lost computer_result transport reply preserves a pending handoff for retry collection',async t=>{
  const {result,calls}=await scenario(t,[
    reply(null,[['player_handoff',{...handoffArgs,mode:'pending'}]]),
    reply(null,[['computer_result',{...collectArgs,mode:'collect-transport-uncertain'}]]),
    reply(null,[['computer_result',collectArgs]]),
  ],{enabledTools:handoffTools});
  assert.equal(result.ok,true);assert.equal(result.reason,'handoff');assert.equal(result.requests,3);
  assert.deepEqual(calls.map(c=>c.tool),['player_handoff','computer_result','computer_result']);
});
