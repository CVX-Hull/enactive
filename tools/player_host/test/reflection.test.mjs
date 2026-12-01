import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdir, mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { add, board, node, versionIn } from './board-fixture.mjs';
import { scenario, reply, route, handoffArgs, handoffTools, realDelay } from './host-scenario.mjs';
import { deliveryScenario } from './delivery-scenario.mjs';
import { readKnowledge, validKnowledgeResult, validateKnowledge } from '../knowledge.mjs';

const lock = (id,rev) => ({id,rev});
const configs = (fields = {}, reflection = {}) => ({...route(), ...fields,
  reflection:{every_decisions:1,max_requests:2,spend_cap_usd:'1',timeout_seconds:5,...reflection}});
const batch = (ops, base_revs = [], base_version = 0, situation = null) =>
  ({schema:'player-working-state-reflection/1',base_version,base_revs,ops,situation});
const background = (value, usage = true) => {
  const text = JSON.stringify(value);
  const parts = [
    {id:'reflection-fixture',model:'fixture-backend',choices:[{index:0,delta:{role:'assistant',content:text},finish_reason:null}]},
    {id:'reflection-fixture',model:'fixture-backend',choices:[{index:0,delta:{},finish_reason:'stop'}],
      ...(usage ? {usage:usage === true ? {prompt_tokens:1,completion_tokens:2,cost:0.03} : usage} : {})},
  ];
  return new Response(parts.map(chunk=>'data: '+JSON.stringify(chunk)+'\n\n').join('')+'data: [DONE]\n\n',
    {headers:{'content-type':'text/event-stream'}});
};
const look = (tokens = 16) => reply(null,[['mutate',{mode:'ok'}]],{prompt_tokens:tokens-4,completion_tokens:4,cost:0});
const eventOf = (events,type) => events.filter(event=>event.type===type);
const isFork = payload => payload.response_format?.json_schema?.name === 'working_state_reflection';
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
  assert.ok(!payloads.find(isFork).tools?.length);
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

function versionFromFork(payload) {
  const message=payload.messages.at(-1).content;
  const text=typeof message==='string'?message:message[0].text;
  return JSON.parse(text.split('\n').find(line=>line.startsWith('Board: ')).slice(7)).version;
}

test('reserve declines strict shared equality and charges reported cost against the reflection sub-cap', async t => {
  const equality = await scenario(t,(_init,payload)=>{
    assert.equal(isFork(payload),false);
    return reply();
  },{configuration:configs({spend_limit_usd:'1.05',unpriced_request_usd:'0.4'},{spend_cap_usd:'0.4'}),finishReserveUsd:'0.25'});
  assert.equal(equality.result.ok,true);
  assert.deepEqual(eventOf(equality.events,'working-state-reflection').map(({outcome,reason,request_id,reserved_usd})=>
    [outcome,reason,request_id,reserved_usd]),[['skipped','budget',null,'0']]);
  let player=0, finishedFork=false, forks=0;
  const cap = await scenario(t,async (_init,payload)=>{
    if (isFork(payload)) {
      forks++;
      return background(batch([],[],0,{base_rev:0,text:''}),{prompt_tokens:1,completion_tokens:2,cost:0.41});
    }
    if (++player===1) return look();
    await waitFor(()=>finishedFork);
    return player===2?look():reply();
  },{configuration:configs({spend_limit_usd:'3',unpriced_request_usd:'0.4'},{spend_cap_usd:'0.4'}),
    finishReserveUsd:'0.25',onEvent:event=>{if(event.type==='working-state-reflection'&&event.request_id)finishedFork=true;}});
  assert.equal(cap.result.ok,true);
  assert.equal(forks,1);
  assert.ok(eventOf(cap.events,'working-state-reflection').some(row=>row.outcome==='skipped'&&row.reason==='budget'));
  assert.equal(cap.events.at(-1).spent_usd,'0.410038');
  expectClosed(cap.events);
});

test('a fenced HTTP attempt closes unpriced before settlement, with one foreground slot preserved for succession', async t => {
  let player=0, reflectionStarted=false, cancelled=false, released;
  const parked = new Promise(resolve=>{released=resolve;});
  const limit=1.050039;
  const {result,events}=await scenario(t,async (init,payload)=>{
    if (isFork(payload)) {
      reflectionStarted=true;
      init.signal.addEventListener('abort',()=>{cancelled=true;},{once:true});
      return parked;
    }
    if (++player===1) return look();
    await waitFor(()=>reflectionStarted);
    return reply(null,[['player_handoff',handoffArgs]]);
  },{configuration:configs({spend_limit_usd:String(limit),unpriced_request_usd:'0.4'},{spend_cap_usd:'0.4'}),
    enabledTools:handoffTools,finishReserveUsd:'0.25'});
  assert.equal(result.reason,'handoff');
  assert.equal(cancelled,true);
  const length=events.length;
  released(background(batch([add('t1',{title:'Late result'})])));
  await realDelay(10);
  assert.equal(events.length,length,'a late transport does not emit events after settled');
  const reflection=eventOf(events,'response-complete').find(row=>row.purpose==='reflection');
  assert.deepEqual([reflection.cost_counted_as,reflection.reported_cost_usd,reflection.counted_cost_usd],['unpriced',null,null]);
  assert.deepEqual(eventOf(events,'working-state-reflection').map(({reason,outcome})=>[reason,outcome]),[['fenced','discarded']]);
  const settled=events.at(-1);
  const successorAllowance=limit-0.4*settled.unpriced_requests-Number(settled.spent_usd);
  const next=await scenario(t,[reply(null,[['player_finish',{board:{mode:'confirm',base_version:result.workingState.version},
    disposition:'task_complete',report:'Successor finished',source_ids:[],control_id:null}]])], {
    configuration:{...route(),spend_limit_usd:successorAllowance.toFixed(6),unpriced_request_usd:'0.4'},
    workingState:result.workingState,finishReserveUsd:'0.25',
  });
  assert.equal(next.result.ok,true);
  expectClosed(events);
  expectClosed(next.events);
});

const fixtures=new URL('../../../tests/fixtures/',import.meta.url);
const fromFixture=async path=>JSON.parse(await readFile(new URL(path,fixtures)));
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
  let reflected=false;
  const {result,events,payloads}=await deliveryScenario(directory,{knowledge,
    configuration:configs({}, {every_decisions:3,max_requests:1}),enabledTools:['player_knowledge_read'],
    playerFetch:async count=>{
      if(count===1)return reply(null,[['player_knowledge_read',{id_or_title:'Malformed private history ID',by:'history_id',
        intent:privateIntent}]],true,undefined,'bad-history');
      if(count===2)return reply(null,[['player_knowledge_read',{id_or_title:'ended-reserve',by:'history_id',
        intent:privateIntent,cites:['private-history-cite']}]],true,undefined,'history');
      if(count===3)return reply(null,[['player_knowledge_read',{id_or_title:'west-tank',by:'id'}]],true,undefined,'ordinary');
      await waitFor(()=>reflected);
      return reply();
    },
    reflectionFetch:payload=>{
      reflected=true;
      const text=JSON.stringify(payload);
      assert.ok(!text.includes(privateBody));
      assert.ok(!text.includes(privateIntent));
      assert.ok(!text.includes('Malformed private history ID'));
      assert.ok(!text.includes('private-history-cite'));
      assert.ok(!text.includes('history_id'));
      return background(batch([],[],0,{base_rev:0,text:''}));
    },
  });
  assert.ok(result.ok);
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
