import { migrateFixture } from './migrate-fixture.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { add, board, node } from './board-fixture.mjs';
import {
  advanceWorkingStateCut, applyReflectionBatch, boardEvidence, boardProjection, classifySourcePins, emptyWorkingState,
  evaluateBoard, parseWorkingState, prepareLifecycleBoard, serializeWorkingState, validateWorkingState, valueDigest,
  workingStateSha256,
} from '../working-state.mjs';
import { emptyKnowledge } from './host-scenario.mjs';

const evidence = boardEvidence(emptyKnowledge());
const revisions = (...nodes) => nodes.map(({id,rev}) => ({id,rev}));
const reflection = (base, ops, base_revs = [], situation = null) =>
  ({schema:'player-working-state-reflection/1',base_version:base.version,base_revs,ops,situation});
const apply = (base, ops, locks = []) => applyReflectionBatch(base,base,reflection(base,ops,revisions(...locks)),evidence).state;
const lifecycle = (base, ops, locks = []) => ({mode:'edit',base_version:base.version,base_revs:revisions(...locks),ops});
const input = (kind,id,fields = {}) => ({kind,id,...fields});
const rows = result => new Map(result.rows.map(row => [row.node.id,row]));

test('Board graph rejects mixed forest/after cycles and orders effective priority with stable ties', () => {
  const initial = board([
    node(1,{join:'and',status:null,band:'committed',group:'Supply'}),
    node(2,{parent:'b1',join:'or',status:null,band:'deferred'}),
    node(3,{parent:'b2',after:['b6'],band:'critical'}),
    node(4,{parent:'b2',band:'deferred'}),
    node(5,{parent:'b1',status:'blocked',blocker:{stop_when:'Closed',recheck_when:'Opened'}}),
    node(6,{band:'deferred'}), node(7,{band:'committed'}),
  ]);
  const evaluated = evaluateBoard(initial,evidence);
  const byId = rows(evaluated);
  assert.equal(byId.get('b6').band,'critical');
  assert.equal(byId.get('b4').band,'committed','a child does not raise its parent or sibling');
  assert.deepEqual(byId.get('b3').blockers.waiting,['b6']);
  assert.deepEqual(evaluated.frontier.map(row=>row.node.id),['b6','b4','b7']);
  assert.throws(() => apply(initial,[{op:'update',id:'b6',patch:{after:['b1']}}],
    [initial.nodes[0],initial.nodes[5]]), /board-cycle/);
  assert.equal(boardProjection(initial,evidence).editable.length,7);
  assert.equal(boardProjection(initial,evidence).rows.find(row=>row.id==='b1').group,'Supply');
  assert.ok(JSON.stringify(boardProjection(initial,evidence)).length <= 4000);
});

test('AND and OR roll up support and completion and reopening revives dependent readiness checks', () => {
  const initial = board([
    node(1,{join:'and',status:null}),
    node(2,{parent:'b1',join:'or',status:null}),
    node(3,{parent:'b2',refs:[input('fact_id','missing')]}),
    node(4,{parent:'b2'}),
    node(5,{after:['b1']}),
  ]);
  assert.equal(rows(evaluateBoard(initial,evidence)).get('b1').premise,'ok');
  const done = apply(initial,[{op:'complete',id:'b4'}],[initial.nodes[1],initial.nodes[3]]);
  const rolled = rows(evaluateBoard(done,evidence));
  assert.equal(rolled.get('b1').status,'done');
  assert.equal(rolled.get('b2').status,'done');
  assert.equal(rolled.get('b3').moot,true);
  assert.equal(rolled.get('b5').ready,true);
  assert.equal(done.nodes[0].terminal_cut,0);
  const reopened = apply(done,[{op:'update',id:'b4',patch:{status:'open'}}],[done.nodes[1],done.nodes[3]]);
  assert.equal(reopened.nodes[0].terminal_cut,null);
  assert.equal(reopened.nodes[1].terminal_cut,null);
  assert.equal(rows(evaluateBoard(reopened,evidence)).get('b5').ready,false);
  assert.equal(reopened.tombstones.length,0);
  const dropped = apply(reopened,[{op:'drop',id:'b4'}],[reopened.nodes[1],reopened.nodes[3]]);
  assert.equal(rows(evaluateBoard(dropped,evidence)).get('b1').premise,'stale');
});

test('subtree drop requires descendants, parent and dependent CAS and compacts dropped prerequisites', () => {
  const initial = board([
    node(1,{join:'and',status:null}),node(2,{parent:'b1',join:'and',status:null}),
    node(3,{parent:'b2'}), node(4,{after:['b3']}), node(5,{parent:'b1'}),
  ]);
  const [root,branch,leaf,dependent] = initial.nodes;
  const drop = {op:'drop',id:'b2'};
  assert.throws(() => apply(initial,[drop],[root,branch,dependent]),/board-stale/);
  assert.throws(() => apply(initial,[drop],[root,branch,leaf]),/board-stale/);
  const dropped = apply(initial,[drop],[root,branch,leaf,dependent]);
  const blocked = rows(evaluateBoard(dropped,evidence));
  assert.deepEqual(blocked.get('b1').blockers.dropped_children,['b2']);
  assert.deepEqual(blocked.get('b4').blockers.dropped_after,['b3']);
  assert.equal(blocked.get('b5').ready,false);
  const first = advanceWorkingStateCut(dropped).state;
  assert.equal(first.nodes.length,5);
  const second = advanceWorkingStateCut(first).state;
  assert.deepEqual(second.nodes.map(row=>row.id),['b1','b4','b5']);
  assert.deepEqual(second.nodes[0].retained_children,[{id:'b2',status:'dropped'}]);
  assert.deepEqual(second.nodes[1].retained_after,[{id:'b3',status:'dropped'}]);
  assert.ok(second.nodes[0].rev>first.nodes[0].rev && second.nodes[1].rev>first.nodes[3].rev);
  assert.deepEqual(rows(evaluateBoard(second,evidence)).get('b4').blockers.dropped_after,['b3']);
  const fixed = apply(second,[{op:'update',id:'b4',patch:{after:[]} }],[second.nodes[1]]);
  assert.equal(rows(evaluateBoard(fixed,evidence)).get('b4').ready,true);
});

test('tombstone eviction leaves a derived terminal branch age and retained OR completion intact', () => {
  const closed = Array.from({length:25},(_,i)=>node(i+1,{status:'done',terminal_cut:0}));
  const initial = board([...closed,node(26,{join:'or',status:null,terminal_cut:0}),
    node(27,{parent:'b26',status:'done',terminal_cut:0}),node(28,{parent:'b26'}),node(29)], {
    tombstones:closed.slice(0,24).map(({id,rev,title,status,terminal_cut})=>({id,rev,title,status,terminal_cut})),
  });
  const over = apply(initial,[{op:'complete',id:'b29'}],[initial.nodes.at(-1)]);
  assert.equal(over.tombstones.length,24);
  assert.ok(over.nodes.filter(node=>node.terminal_cut!==null).length>24);
  const compacted = advanceWorkingStateCut(advanceWorkingStateCut(over).state).state;
  assert.deepEqual(compacted.nodes.map(node=>node.id),['b26','b28']);
  assert.equal(compacted.nodes[0].terminal_cut,0);
  assert.deepEqual(compacted.nodes[0].retained_children,[{id:'b27',status:'done'}]);
  const reopened = apply(compacted,[{op:'update',id:'b26',patch:{forget_children:['b27']}}],[compacted.nodes[0]]);
  assert.equal(reopened.nodes[0].terminal_cut,null);
});

test('authored mutations preserve byte headroom and live plus retained edge caps', () => {
  const nodes = Array.from({length:24},(_,i)=>node(i+1,{title:'😀'.repeat(120),
    blocker:{stop_when:'😀'.repeat(150),recheck_when:'😀'.repeat(150)}}));
  let state = {...emptyWorkingState(),nodes,next_id:25};
  while (Buffer.byteLength(JSON.stringify(state)) > 31_999) {
    const rich = nodes.find(row=>row.blocker.recheck_when.length>2);
    rich.blocker.recheck_when = rich.blocker.recheck_when.slice(2);
  }
  state = validateWorkingState(state);
  assert.ok(Buffer.byteLength(serializeWorkingState(state))>=31_996);
  assert.throws(()=>prepareLifecycleBoard(state,state,{mode:'confirm',base_version:0},'Add bytes',evidence),/board-capacity/);
  assert.equal(advanceWorkingStateCut(state).state.cut_count,1);
  const capped = board([node(1,{join:'and',status:null,
    retained_children:Array.from({length:23},(_,i)=>({id:`b${i+3}`,status:'done'}))}),node(2,{parent:'b1'})],{next_id:27});
  assert.throws(()=>apply(capped,[add('t1',{parent:'b1'})],[capped.nodes[0]]),/invalid-board/);
  const after = board([node(1),node(2,{after:['b1'],
    retained_after:Array.from({length:7},(_,i)=>({id:`b${i+4}`,status:'done'}))}),node(3)],{next_id:12});
  assert.throws(()=>apply(after,[{op:'update',id:'b2',patch:{after:['b1','b3',...after.nodes[1].retained_after.map(edge=>edge.id)]}}],
    after.nodes),/invalid-board/);
});

test('certified equivalence and endpoint flags govern fact and exact value stamps', async () => {
  const delivery = migrateFixture(JSON.parse(await readFile(new URL('../../../tests/fixtures/delivered-knowledge-5/valid/wave2-full-delivery.json',import.meta.url))));
  const withSources = boardEvidence(delivery);
  assert.deepEqual(['north-v1','south-v1','check-v1','merge-v1','west-v1','label-v1','ended-reserve','retracted-count','absent']
    .map(id=>withSources.premise(input('fact_id',id))),[0,0,1,1,1,2,2,2,2]);
  const value = (key,id,terminal) => input('state_key',key,{track:'value',
    stamp:{readings:[{id,digest:valueDigest(delivery.facts.find(fact=>fact.id===terminal))}]}});
  const north = value('north-tank','north-v1','north-v3'), west = value('west-tank','west-v1','west-v2');
  assert.equal(withSources.premise(north),0);
  assert.equal(withSources.premise(west),1,'changed and then changed-back preserves the producer uncertainty');
  assert.equal(withSources.premise(input('state_key','west-tank',{track:'existence'})),0);
  delivery.facts.find(fact=>fact.id==='north-v3').needs_review=true;
  const flagged = boardEvidence(delivery);
  assert.equal(flagged.premise(north),1);
  assert.equal(flagged.premise(input('fact_id','north-v1')),1);
  delivery.history.replaced['north-v1'].premise='stale';
  assert.equal(boardEvidence(delivery).premise(north),2);
});

test('reflection CAS discards an entire stale batch and lifecycle preserves independent reflected work', () => {
  const base=board([node(1),node(2)]);
  const reflected=apply(base,[{op:'update',id:'b1',patch:{title:'Background title'}},add('t1',{title:'Independent addition'})],[base.nodes[0]]);
  const stale=reflection(base,[{op:'update',id:'b1',patch:{title:'Stale'}},add('t1')],revisions(base.nodes[0]));
  assert.throws(()=>applyReflectionBatch(reflected,base,stale,evidence),/board-stale/);
  const independent=reflection(base,[{op:'re-band',id:'b2',band:'critical'}],revisions(base.nodes[1]));
  assert.equal(applyReflectionBatch(reflected,base,independent,evidence).state.nodes[1].band,'critical');
  const foreground=lifecycle(base,[{op:'update',id:'b1',patch:{title:'Foreground title'}},add('t1',{title:'Foreground addition'})],[base.nodes[0]]);
  const merged=prepareLifecycleBoard(reflected,base,foreground,'Continue',evidence).state;
  assert.deepEqual(merged.nodes.map(({id,title})=>[id,title]),[
    ['b1','Foreground title'],['b2','Work 2'],['b3','Independent addition'],['b4','Foreground addition']]);
  assert.equal(merged.nodes[0].rev,3);
  assert.equal(merged.next_id,5);
  assert.equal(merged.situation,'Continue');
});

test('deadline confirmation fits the displayed Board before replaying unseen reflection', () => {
  const nodes = Array.from({length:18}, (_, i) => node(i + 1, {title:'😀'.repeat(120),
    blocker:{stop_when:'😀'.repeat(120), recheck_when:'😀'.repeat(120)}}));
  const displayed = {...emptyWorkingState(), nodes, next_id:19};
  while (Buffer.byteLength(JSON.stringify(displayed)) > 29_179) {
    const rich = nodes.find(row => row.blocker.recheck_when.length > 2);
    rich.blocker.recheck_when = rich.blocker.recheck_when.slice(2);
  }
  const base = validateWorkingState(displayed);
  const reflected = apply(base, [add('t1', {title:'Small reflected task'}), add('t2', {title:'😀'.repeat(120),
    blocker:{stop_when:'😀'.repeat(155), recheck_when:'😀'.repeat(155)}})]);
  const summary = 'x'.repeat(2040);
  assert.ok(Buffer.byteLength(serializeWorkingState(base)) >= 29_176);
  assert.ok(Buffer.byteLength(JSON.stringify({...reflected, situation:summary})) > 32_000);
  const change = prepareLifecycleBoard(reflected, base, {mode:'confirm', base_version:base.version}, summary, evidence,
    [{version:reflected.version, ids:['b19','b20']}]);
  assert.equal(change.state.situation, summary);
  assert.ok(Buffer.byteLength(serializeWorkingState(change.state)) <= 32_000);
  assert.deepEqual(change.state.nodes.slice(18).map(({id,title}) => [id,title]), [['b19','Small reflected task']]);
  assert.equal(change.state.next_id, reflected.next_id);
});

test('Python and JS serialize identical canonical Board bytes, digests, validation and source tiers', () => {
  const session='a'.repeat(32), ancestor='b'.repeat(32);
  const ids=[session+'-1',session+'-2',ancestor+'-1',ancestor+'-2',ancestor+'-3'];
  const sourceKnowledge={facts:[{scope:{game:'example',world:null},branch_relation:'inherited',
    unverified_branch:false,citation_source_ids:[ids[2],ids[3]]}]};
  const options={session,issued:[ids[0]],indexed:ids.slice(2),available:[ids[0],ids[2],ids[4]],knowledge:sourceKnowledge};
  const pins=classifySourcePins(ids,{...options,issued:new Set(options.issued),
    indexed:new Set(options.indexed),available:new Set(options.available)});
  assert.deepEqual([...pins.provenance],[ids[0],ids[2],ids[3]]);
  assert.deepEqual([...pins.retrievable],[ids[0],ids[2]]);
  const value=board([node(1,{title:'β\u2028😀\n',refs:[input('source_id',ids[2]),input('fact_id','a')]}),
    node(2,{after:['b1'],blocker:{recheck_when:'longer',stop_when:'stop'}})],{situation:'Éclair\t\u0000'});
  const reordered={...value,nodes:[...value.nodes].reverse().map(node=>Object.fromEntries(Object.entries(node).reverse()))};
  const malformed=[{...value,extra:true},{...value,nodes:[{...value.nodes[0],title:'\ud800'}]},
    {...value,nodes:[{...value.nodes[0],after:['b1']}]},{...value,nodes:[{...value.nodes[0],terminal_cut:0}]}];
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
  assert.throws(()=>parseWorkingState(Buffer.from(' '+serializeWorkingState(value))),/invalid-board/);
});
