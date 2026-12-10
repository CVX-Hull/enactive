import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { item, plan } from './plan-fixture.mjs';
import { boardEvidence, boardSeeds, classifySourcePins, diffPremiseEvaluations, emptyWorkingState,
  evaluateWorkingState, parseWorkingState, prepareLifecycleWorkingState,
  serializeWorkingState, workingStateSha256 } from '../working-state.mjs';

test('fact_id and state_key pins seed retrieval and parked-recheck while source_id pins track active degradation only', () => {
  const source='a'.repeat(32)+'-1';
  const refs=[{kind:'fact_id',id:'claim'},{kind:'state_key',id:'supply',track:'existence'},{kind:'source_id',id:source}];
  const parkedState=plan([item(1,{refs})]);
  assert.deepEqual([...boardSeeds(parkedState).ids].sort(),['claim','supply']);

  const row=(id,fields={})=>({id,text:id,scope:{game:'example',world:null},citation_source_ids:[],...fields});
  const before=boardEvidence({facts:[row('claim'),row('reading',{state_key:'supply'})],history:{replaced:{}}},
    new Set([source]));
  const after=boardEvidence({facts:[],history:{replaced:{}}});
  const prior=evaluateWorkingState(parkedState,before), next=evaluateWorkingState(parkedState,after);
  assert.deepEqual(prior[0].refs.map(({status})=>status),['ok','ok','ok']);
  assert.deepEqual(next[0].refs.map(({status})=>status),['stale','stale','stale']);
  assert.deepEqual(diffPremiseEvaluations(prior,next).map(({kind,ref})=>[kind,ref.kind]),
    [['parked-recheck','fact_id'],['parked-recheck','state_key']]);

  const activeState=plan([item(1,{status:'active',recheck_when:null,refs:[{kind:'source_id',id:source}]})]);
  const activePrior=evaluateWorkingState(activeState,before), activeNext=evaluateWorkingState(activeState,after);
  assert.deepEqual(activePrior[0].refs.map(({status})=>status),['ok']);
  assert.deepEqual(activeNext[0].refs.map(({status})=>status),['stale']);
  assert.deepEqual(diffPremiseEvaluations(activePrior,activeNext).map(({kind,ref})=>[kind,ref.kind]),
    [['premise-degraded','source_id']]);
});

test('Python and JS serialize identical canonical working-state bytes, digests, validation and source tiers', () => {
  const session='a'.repeat(32), ancestor='b'.repeat(32);
  const ids=[session+'-1',session+'-2',ancestor+'-1',ancestor+'-2',ancestor+'-3'];
  const sourceKnowledge={facts:[{scope:{game:'example',world:null},branch_relation:'inherited',
    unverified_branch:false,citation_source_ids:[ids[2],ids[3]]}]};
  const options={session,issued:[ids[0]],indexed:ids.slice(2),available:[ids[0],ids[2],ids[4]],knowledge:sourceKnowledge};
  const pins=classifySourcePins(ids,{...options,issued:new Set(options.issued),
    indexed:new Set(options.indexed),available:new Set(options.available)});
  assert.deepEqual([...pins.provenance],[ids[0],ids[2],ids[3]]);
  assert.deepEqual([...pins.retrievable],[ids[0],ids[2]]);
  const value=plan([
    item(10,{text:'β\u2028😀\n',refs:[{kind:'source_id',id:ids[2]},{kind:'fact_id',id:'a'}]}),
    item(2,{text:'Two',stop_when:'On expiry',refs:[{kind:'state_key',id:'clock',track:'value',
      stamp:{readings:[{id:'a',digest:'a'.repeat(64)},{id:'z',digest:'b'.repeat(64)}]}}]})],
    {situation:'Éclair\t\u0000',revision:3,cut_count:2,recent_closed:[
      {id:'p8', text:'Latest', closed_as:'omitted', cut_age:0},
      {id:'p1', text:'Earlier', closed_as:'done', cut_age:1},
    ]});
  const reordered={...value, recent_closed:[...value.recent_closed].reverse(),
    items:[...value.items].reverse().map(item=>({...item, refs:[...item.refs].reverse().map(ref=>
      ref.stamp ? {...ref, stamp:{readings:[...ref.stamp.readings].reverse()}} : ref)}))};
  const malformed=[{...value,extra:true},{...value,items:[{...value.items[0],text:'\ud800'}]},
    {...value,items:[{...value.items[0],recheck_when:' '}]} ,
    {...value,items:[{...value.items[0],status:'active'}]},
    {...value,items:[{...value.items[0],refs:[...value.items[0].refs,...value.items[0].refs]}]}];
  const inputs=[emptyWorkingState(),reordered,...malformed];
  const python=process.env.ENACTIVE_TEST_PYTHON;
  assert.ok(python);
  const output=JSON.parse(execFileSync(python,['-c',`
import json, sys
from tools.player_working_state import classify_source_pins, serialize_working_state, working_state_sha256
data = json.load(sys.stdin)
rows = []
for value in data['inputs']:
    try:
        rows.append([serialize_working_state(value).decode(), working_state_sha256(value)])
    except ValueError:
        rows.append(None)
pins = classify_source_pins(data['ids'], **data['options'])
print(json.dumps(dict(rows=rows, pins={key:sorted(values) for key, values in pins.items()})))
`],{cwd:fileURLToPath(new URL('../../..',import.meta.url)),input:JSON.stringify({inputs,ids,options}),encoding:'utf8'}));
  assert.deepEqual(output.rows,inputs.map(state=>{
    try {return [serializeWorkingState(state),workingStateSha256(state)];}
    catch {return null;}
  }));
  assert.deepEqual(output.pins,Object.fromEntries(Object.entries(pins).map(([key,value])=>[key,[...value].sort()])));
  assert.deepEqual(parseWorkingState(Buffer.from(serializeWorkingState(value)+'\n')),value);
  assert.throws(()=>parseWorkingState(Buffer.from(' '+serializeWorkingState(value))),/invalid-working-state/);
});

test('lifecycle summary replacement at the state cap is deterministic and fails cleanly', () => {
  const stamped = (n, readings) => ({kind:'state_key', track:'value', id:`key-${n}-${'x'.repeat(50)}`,
    stamp:{readings:Array.from({length:readings}, (_, r) => ({id:`reading-${n}-${r}-${'y'.repeat(40)}`, digest:String(r).repeat(64).slice(0, 64)}))}});
  // The first `doubled` refs carry two readings; the rest carry one.
  const build = doubled => plan(Array.from({length:6}, (_, i) => item(i + 1,
    {refs:Array.from({length:6}, (_, j) => stamped(i * 6 + j, i * 6 + j < doubled ? 2 : 1))})));
  const roomy = build(0);
  let full = roomy;
  for (let doubled = 1; doubled <= 36; doubled += 1) {
    try { full = build(doubled); } catch (error) { assert.equal(error.reason, 'working-state-capacity'); break; }
  }
  assert.ok(Buffer.byteLength(serializeWorkingState(full)) > 16_384 - 1_200, 'the fullest plan leaves no room for a full summary');
  const fullBytes = Buffer.byteLength(serializeWorkingState(full));
  const emptySitBytes = Buffer.byteLength(serializeWorkingState(prepareLifecycleWorkingState(full, '')));
  const exactFitLen = 16_384 - emptySitBytes;
  assert.ok(exactFitLen > 0 && exactFitLen < 1_200, `exact fit ${exactFitLen} B lies inside the 1,200 B summary cap (base ${fullBytes} B)`);
  const summary = 'S'.repeat(1200);
  const roomyBefore = serializeWorkingState(roomy), fullBefore = serializeWorkingState(full);
  const replaced = prepareLifecycleWorkingState(roomy, summary);
  assert.equal(replaced.situation, summary);
  assert.equal(replaced.revision, roomy.revision + 1);
  const exactFit = prepareLifecycleWorkingState(full, 'S'.repeat(exactFitLen));
  assert.equal(Buffer.byteLength(serializeWorkingState(exactFit)), 16_384);
  assert.throws(() => prepareLifecycleWorkingState(full, 'S'.repeat(exactFitLen + 1)), {reason:'working-state-capacity'});
  for (let attempt = 0; attempt < 2; attempt += 1) {
    assert.throws(() => prepareLifecycleWorkingState(full, summary), {reason:'working-state-capacity'});
  }
  assert.equal(serializeWorkingState(prepareLifecycleWorkingState(full, 'short')).includes('"situation":"short"'), true);
  assert.throws(() => prepareLifecycleWorkingState(roomy, 'S'.repeat(1201)), {reason:'summary-too-long'});
  assert.equal(serializeWorkingState(roomy), roomyBefore, 'the prior state is never mutated');
  assert.equal(serializeWorkingState(full), fullBefore);
});
