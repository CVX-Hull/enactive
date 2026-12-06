import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { item, plan } from './plan-fixture.mjs';
import { classifySourcePins, emptyWorkingState, parseWorkingState,
  serializeWorkingState, workingStateSha256 } from '../working-state.mjs';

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
