// A synthetic actor decision stream with real Notes input and Board persistence.
import assert from 'node:assert/strict';
import {createHash, randomUUID} from 'node:crypto';
import {readFile, writeFile} from 'node:fs/promises';
import {dirname, join} from 'node:path';
import {createInterface} from 'node:readline';
import {readOperationalNotes} from '../../tools/player_host/operational-notes.mjs';
import {persistBoardCommit, readBoardTip, parseWorkingState, serializeWorkingState,
  serializeBoardCommit, workingStateSha256} from '../../tools/player_host/working-state.mjs';

const [mode, ...argv] = process.argv.slice(2);
assert.equal(mode, 'run');
const flags = Object.fromEntries(argv.filter((_, i) => i % 2 === 0).map((key, i) => [key, argv[2 * i + 1]]));
const actor = flags['--actor-id'];
const session = flags['--session'];
const actorDir = dirname(flags['--prompt']);
const run = dirname(dirname(actorDir));
const [settings, config, custody, boardBytes, notes] = await Promise.all([
  readFile(join(run, 'fixture-rehearsal.json'), 'utf8').then(JSON.parse),
  readFile(flags['--config'], 'utf8').then(JSON.parse),
  readFile(join(actorDir, 'actor.json'), 'utf8').then(JSON.parse),
  readFile(flags['--working-state']),
  readOperationalNotes(flags, readFile),
]);
const emit = (type, fields) => console.log(JSON.stringify({type, actor_id:actor, session, telemetry_version:15,
  wall_time:new Date().toISOString(), monotonic_ms:performance.now(), ...fields}));
const sha = data => createHash('sha256').update(data).digest('hex');

await writeFile(join(actorDir, 'notes-proof.json'), JSON.stringify({rendered_sha256:notes === null ? null : sha(notes)}));
emit('host-start', {schema:'player-host/15', reflection:config.reflection});
let board = parseWorkingState(boardBytes);
const commits = join(run, 'working-state-commits');
let tip = readBoardTip(commits, session, board);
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
  board = {...board, situation:summary, situation_rev:board.version + 1, version:board.version + 1};
  // Canonical state order is the host's serialized order.
  board = JSON.parse(serializeWorkingState(board));
  const record = {session, actor, ordinal:board.version, parent_sha256:tip?.commit_sha256 ?? null,
    cause:'handoff', request_id:'request-1', tool_call_id:'fixture-handoff',
    state_sha256:workingStateSha256(board), state:board};
  const bytes = serializeBoardCommit(record);
  persistBoardCommit(commits, board.version, bytes);
  tip = {ordinal:board.version, state_sha256:record.state_sha256, commit_sha256:sha(bytes)};
  emit('working-state-commit', {cause:record.cause, request_id:record.request_id, tool_call_id:record.tool_call_id, ...tip});
  emit('handoff', {...result.value.handoff, handoff_id:op, working_state_sha256:record.state_sha256, grants_authority:false});
}
await writeFile(flags['--working-state-out'], serializeWorkingState(board));
const disposition = controlId ? 'external_stop_complete' : 'task_complete';
if (!handoff) {
  emit('player-finish', {disposition, control_id:controlId, report:'Synthetic completion',
    working_state_sha256:workingStateSha256(board)});
}
emit('settled', {ok:true, reason:handoff ? 'handoff' : disposition, requests:1, player_requests:1,
  spent_usd:'0', board_tip:tip, control_id:controlId});
