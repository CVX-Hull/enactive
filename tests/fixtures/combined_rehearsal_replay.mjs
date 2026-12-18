// A synthetic actor decision stream with real Notes input and working-state persistence,
// plus `--sealed-briefings` replay for `tools/player_host_replay_benchmark.py`.
import assert from 'node:assert/strict';
import {createHash, randomUUID} from 'node:crypto';
import {readFile, writeFile} from 'node:fs/promises';
import {dirname, join} from 'node:path';
import {createInterface} from 'node:readline';
import {CONTRACTS} from '../../web/app/contracts.js';
import {readOperationalNotes} from '../../tools/player_host/operational-notes.mjs';
import {persistWorkingStateCommit, readBoardTip, parseWorkingState, prepareLifecycleWorkingState, serializeWorkingState,
  serializeWorkingStateCommit, workingStateSha256} from '../../tools/player_host/working-state.mjs';
import {emptyKnowledge} from '../../tools/player_host/test/host-scenario.mjs';
import {item as planItem, plan as planFixture} from '../../tools/player_host/test/plan-fixture.mjs';
import {CUT_DELTA_CHARS, openingBriefing, cutBriefing, cutKnowledge, cutMarker, updateDelivery, validateKnowledge} from '../../tools/player_host/knowledge.mjs';
import {withPlacedNotices} from '../../tools/player_host/host.mjs';

const dataFrom = text => JSON.parse(text.split('\n')[1]);

function sealedBriefingReplay(schedule) {
  const metrics = {versions:schedule.length, countChecks:0, maxChars:0, byteStablePrefixes:0};
  let previous = emptyKnowledge();
  for (const [index, value] of schedule.entries()) {
    validateKnowledge(value);
    const pin = value.facts.find(fact => fact.state_key);
    const state = planFixture(pin ? [planItem(1, {status:'active', ready_when:null, refs:[{kind:'fact_id', id:pin.id}]})] : []);
    const ranking = {workingState:state, recentIntents:['Verify the current situation'],
      recentReadIds:value.articles.slice(0, 2).map(row => row.id)};
    const opening = openingBriefing(value, {workingState:state});
    const {briefing, changesSince, reservedChars} = cutKnowledge(previous, value, ranking);
    const pressure = cutBriefing(value, {...ranking, reservedChars:CUT_DELTA_CHARS});
    const filed = new Set(value.articles.flatMap(article => article.body.flatMap(claim => claim.facts)));
    for (const [rendered, reserved] of [[opening, 0], [briefing, reservedChars], [pressure, CUT_DELTA_CHARS]]) {
      const {world_situation:world, memory_map:map, tactical_overflow:tactical, leads, index:rows} = dataFrom(rendered.text);
      const visible = new Set([...world.rows, ...leads, ...rows].map(row => row.id));
      assert.equal(visible.size, world.rows.length + leads.length + rows.length);
      const omitted = {articles:0, standalone_facts:0, filed_facts:0};
      for (const article of value.articles) if (!visible.has(article.id)) omitted.articles++;
      for (const fact of value.facts) if (!visible.has(fact.id)) omitted[filed.has(fact.id) ? 'filed_facts' : 'standalone_facts']++;
      assert.deepEqual(map.unlisted, omitted);
      assert.equal(tactical.unlisted, omitted.articles + omitted.standalone_facts);
      assert.ok(rendered.article_ids.length <= 64);
      assert.ok(value.facts.filter(fact => visible.has(fact.id) && !filed.has(fact.id)).length <= 24);
      const chosen = [...world.read_ids, ...tactical.read_ids];
      assert.ok(new Set(chosen).size === chosen.length && chosen.every(id => !visible.has(id)));
      if (tactical.unlisted > world.read_ids.length) assert.ok(tactical.read_ids.length);
      const chars = rendered.text.length + reserved;
      assert.ok(chars <= 24_000);
      metrics.maxChars = Math.max(metrics.maxChars, chars);
      metrics.countChecks++;
    }
    const world = dataFrom(opening.text).world_situation;
    metrics.latestOpening = {version:value.version,
      worldStateProse:world.rows.filter(row => row.state_key && (row.lead || row.index)).length,
      worldIdOnly:world.rows.filter(row => !row.lead && !row.index).length};
    const marker = cutMarker({removedTurns:1, coveredThroughOperationId:null, knowledgeVersion:value.version,
      sourceIds:[], changesSince});
    const folded = dataFrom(marker).changes_since;
    assert.equal(folded ? JSON.stringify({changes_since:folded}).length : 0, reservedChars);
    const update = updateDelivery(value, schedule[index + 1] ?? value);
    const user = content => ({role:'user', content});
    const mission = 'Frozen replay objective.\n\n';
    const system = {role:'system', content:'Replay system'};
    for (const prefix of [[system, user(mission + opening.text)],
      [system, user(mission + briefing.text), user(marker)]]) {
      const extended = withPlacedNotices([...prefix, {role:'assistant', content:'Replay turn.'}],
        [{at:prefix.length, message:user(update?.text ?? 'Finish the replay segment.')}]);
      assert.equal(JSON.stringify(extended.slice(0, prefix.length)), JSON.stringify(prefix));
      metrics.byteStablePrefixes++;
    }
    previous = value;
  }
  return metrics;
}

const [mode, ...argv] = process.argv.slice(2);
if (mode === '--sealed-briefings') {
  const chunks = [];
  for await (const chunk of process.stdin) chunks.push(chunk);
  const schedules = JSON.parse(Buffer.concat(chunks).toString('utf8'));
  const output = Object.fromEntries(Object.entries(schedules).map(([name, schedule]) => [name, sealedBriefingReplay(schedule)]));
  console.log(JSON.stringify(output));
  process.exit(0);
}
assert.equal(mode, 'run');
const flags = Object.fromEntries(argv.filter((_, i) => i % 2 === 0).map((key, i) => [key, argv[2 * i + 1]]));
const actor = flags['--actor-id'];
const session = flags['--session'];
const actorDir = dirname(flags['--prompt']);
const run = dirname(dirname(actorDir));
const [settings, , custody, stateBytes, notes] = await Promise.all([
  readFile(join(run, 'fixture-rehearsal.json'), 'utf8').then(JSON.parse),
  readFile(flags['--config'], 'utf8').then(JSON.parse),
  readFile(join(actorDir, 'actor.json'), 'utf8').then(JSON.parse),
  readFile(flags['--working-state']),
  readOperationalNotes(flags, readFile),
]);
const telemetryVersion = Number(CONTRACTS.PLAYER_HOST.split('/')[1]);
const emit = (type, fields) => console.log(JSON.stringify({type, actor_id:actor, session, telemetry_version:telemetryVersion,
  wall_time:new Date().toISOString(), monotonic_ms:performance.now(), ...fields}));
const sha = data => createHash('sha256').update(data).digest('hex');

await writeFile(join(actorDir, 'notes-proof.json'), JSON.stringify({rendered_sha256:notes === null ? null : sha(notes)}));
emit('host-start', {schema:CONTRACTS.PLAYER_HOST});
let state = parseWorkingState(stateBytes);
const commits = join(run, 'working-state-commits');
let tip = readBoardTip(commits, session, state);
const ordinal = Number(actor.slice('actor-'.length));
const fail = settings.failActors?.includes(ordinal);
const handoff = !fail && ordinal < settings.actors;
const summary = `Continue from synthetic actor ${ordinal}`;
emit('request-start', {request_id:'request-1', purpose:'player'});
emit('response-complete', {request_id:'request-1', purpose:'player', reported_cost_usd:fail ? null : '0',
  spent_usd:'0', usage_available:!fail, usage:fail ? null : {input:500, output:30}});
if (fail) {
  emit('settled', {ok:false, reason:'provider-error', requests:1, player_requests:1, spent_usd:'0', board_tip:tip});
  process.exit(1);
}

let controlId = null;
if (flags['--pending-control-id'] !== 'none') {
  const rl = createInterface({input:process.stdin});
  for await (const line of rl) {
    const control = JSON.parse(line);
    assert.equal(control.type, 'orderly_stop');
    assert.equal(control.actor_id, actor);
    assert.equal(control.session, session);
    assert.equal(control.id, flags['--pending-control-id']);
    controlId = control.id;
    break;
  }
  rl.close();
}
function commitLifecycle(cause) {
  state = prepareLifecycleWorkingState(state, summary);
  const record = {session, actor, ordinal:state.revision, parent_sha256:tip?.commit_sha256 ?? null,
    cause, request_id:'request-1', tool_call_id:`fixture-${cause}`,
    state_sha256:workingStateSha256(state), state};
  const bytes = serializeWorkingStateCommit(record);
  persistWorkingStateCommit(commits, state.revision, bytes);
  tip = {ordinal:state.revision, state_sha256:record.state_sha256, commit_sha256:sha(bytes)};
  emit('working-state-commit', {cause, request_id:record.request_id, tool_call_id:record.tool_call_id, ...tip});
}

if (handoff) {
  const op = randomUUID().replaceAll('-', '');
  const response = await fetch(custody.base_url + '/api/tool', {
    method:'POST',
    headers:{'Content-Type':'application/json', Authorization:`Bearer ${custody.token}`},
    body:JSON.stringify({operation_id:op, tool:'player_handoff', arguments:{summary, intent:'Hand custody to the next fixture actor'}}),
  });
  const result = await response.json();
  assert.equal(response.status, 200, JSON.stringify(result));
  assert.equal(result.value.operation_id, op);
  commitLifecycle('handoff');
  emit('handoff', {...result.value.handoff, handoff_id:op, working_state_sha256:tip.state_sha256, grants_authority:false});
} else {
  commitLifecycle('finish');
}
await writeFile(flags['--working-state-out'], serializeWorkingState(state));
const disposition = controlId ? 'external_stop_complete' : 'task_complete';
if (!handoff) {
  emit('player-finish', {request_id:'request-1', tool_call_id:'fixture-finish', disposition, control_id:controlId,
    report:'Synthetic completion', working_state_sha256:tip.state_sha256});
}
emit('settled', {ok:true, reason:handoff ? 'handoff' : disposition, requests:1, player_requests:1,
  spent_usd:'0', board_tip:tip, control_id:controlId, accepted_control_id:controlId});
