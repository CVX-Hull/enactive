// Offline end-to-end player-host/14 + player-knowledge/5 rehearsal driven by tests/test_wave4c_combined_rehearsal.py.
// Kept under tests/fixtures/ (outside tools/player_host/test/) so bare `node --test` does not execute this CLI.
// Runs two real Node hosts (`actors/001` with actorId `33..33`, `actors/002` with actorId `44..44`) in place over
// the real Python MCP (`delivery-mcp.py`) against a real exported `delivered-knowledge/5` file, with zero post-hoc
// trace rewriting.
import { appendFile, readFile, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { deliveryScenario, listUpdate } from '../../tools/player_host/test/delivery-scenario.mjs';
import { emptyKnowledge, reply } from '../../tools/player_host/test/host-scenario.mjs';
import { board, node, versionIn } from '../../tools/player_host/test/board-fixture.mjs';
import { boardEvidence, boardProjection, emptyWorkingState, serializeWorkingState } from '../../tools/player_host/working-state.mjs';

import assert from 'node:assert/strict';
import { CUT_DELTA_CHARS, openingBriefing, cutBriefing, cutKnowledge, cutMarker, updateDelivery, validateKnowledge } from '../../tools/player_host/knowledge.mjs';
import { withPlacedNotices } from '../../tools/player_host/host.mjs';

const dataFrom = text => JSON.parse(text.split('\n')[1]);

function sealedBriefingReplay(schedule) {
  const metrics = {versions:schedule.length, countChecks:0, maxChars:0, byteStablePrefixes:0};
  let previous = emptyKnowledge();
  for (const [index, value] of schedule.entries()) {
    validateKnowledge(value);
    const pin = value.facts.find(fact => fact.state_key);
    const state = board(pin ? [node(1, {refs:[{kind:'fact_id', id:pin.id}]})] : []);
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
      // All omitted tactical rows can already be represented in World Situation overflow.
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

async function rehearse(dirArg, updateArg) {
  if (!dirArg || !updateArg) throw new Error('Usage: combined_rehearsal_replay.mjs DIRECTORY UPDATE_JSON');
  const usage = prompt => ({ prompt_tokens: prompt, completion_tokens: 40, total_tokens: prompt + 40 });
  const directory = resolve(dirArg);
  const knowledge = JSON.parse(await readFile(join(directory, 'delivered-knowledge.json'), 'utf8'));
  const updateKnowledge = JSON.parse(await readFile(resolve(updateArg), 'utf8'));
  const updatesFile = join(directory, 'actors', '001', 'knowledge-updates.jsonl');
  const session = 'a'.repeat(32);
  const actorId1 = '3'.repeat(32);
  const actorId2 = '4'.repeat(32);

  const playerPayloads = [];
  const workingState = board([
    node(1, { title:'Inspect the stove', refs:[{kind:'fact_id', id:'reserve-old'}] }),
    node(2, { title:'Check the containers', refs:[{kind:'fact_id', id:'crate-old'}] }),
  ]);
  await writeFile(join(directory, 'actors/001/working-state.json'), serializeWorkingState(workingState), {mode:0o600});
  await writeFile(join(directory, 'actors/002/working-state.json'), serializeWorkingState(emptyWorkingState()), {mode:0o600});
  let forkStarted;
  const fork = new Promise(resolve => {forkStarted = resolve;});
  let controlSent = false;
  const completedOps = [];
  const stopControlId1 = 'b'.repeat(32);

  const coverageLine = (operationId, version) => JSON.stringify({
    schema: 'coverage-update-entry/1', session, actor_id: actorId1, operation_id: operationId, version, restored: false,
  }) + '\n';

  const { result: result1, events: events1 } = await deliveryScenario(directory, {
    knowledge, workingState,
    actorDir: '001',
    actorId: actorId1,
    preserveKnowledgeFile: true,
    knowledgeUpdates: true,
    enabledTools: ['computer_input', 'computer_observe', 'player_knowledge_query', 'player_knowledge_read'],
    finishReserveUsd: '0.50',
    spendReserveWaitMs: 2000,
    configuration: {
      spend_limit_usd: '2.00',
      reflection: {every_decisions:1, max_requests:1, spend_cap_usd:'0.20', timeout_seconds:5},
      unpriced_request_usd: '0.20',
      context_cut: { high_mark: 6000, low_mark: 1, min_free: 2 },
    },
    reflectionFetch: (_payload, init) => {
      forkStarted();
      return new Promise((_, reject) => init.signal.addEventListener('abort', () => reject(init.signal.reason), {once:true}));
    },
    playerFetch: async (n, init) => {
      const payload = JSON.parse(init.body);
      playerPayloads.push(payload);
      if (n === 1) {
        return reply(null, [
          ['player_knowledge_query', { query: 'purifying waters', intent: 'Search purification knowledge' }],
          ['player_knowledge_read', { id_or_title: 'WATER PURIFICATION', intent: 'Read full water article' }],
          ['computer_input', { actions: [{ type: 'key', key: 'x', modifiers: [] }], intent: 'Inspect shelter supplies' }],
        ], { ...usage(2500), cost: 0.05 });
      }
      if (n === 2) {
        await fork;
        return reply(null, [
          ['computer_input', { actions: [{ type: 'key', key: 'y', modifiers: [] }], intent: 'Boil river water at stove' }],
        ], { ...usage(7000), cost: 0.60 });
      }
      if (n === 3) {
        const coveredOp = completedOps[1];
        if (!coveredOp) throw new Error('Expected two completed operations before request 3');
        await appendFile(updatesFile, coverageLine(coveredOp, knowledge.version));
        return reply(null, [
          ['computer_input', { actions: [{ type: 'key', key: 'z', modifiers: [] }], intent: 'Check clean water container' }],
        ], { ...usage(8000), cost: 0.05 });
      }
      if (n === 4) {
        await listUpdate(directory, updateKnowledge, { actorDir: '001' });
        return reply(null, [
          ['computer_input', { actions: [{ type: 'key', key: 'w', modifiers: [] }], intent: 'Adopt updated water knowledge' }],
        ], { ...usage(3200), cost: 0.05 });
      }
      if (n === 5) {
        return reply(null, [
          ['player_knowledge_read', {by:'history_id', id_or_title:'crate-old', intent:'Ochre crate history'}],
          ['player_knowledge_read', {by:'history_id', id_or_title:'crate-private-origin', intent:'Private crate history'}],
          ['computer_input', { actions: [{ type: 'key', key: 's', modifiers: [] }], intent: 'Prepare to save and close' }],
        ], { ...usage(3200), cost: 0.45 });
      }
      return reply(null, [
        ['player_finish', {
          board: {mode:'confirm', base_version:versionIn(payload)},
          summary: 'The stove has been checked.',
          disposition: 'external_stop_complete',
          control_id: stopControlId1,
          report: 'Completed rehearsal stop cleanly.',
          source_ids: [],
          intent: 'Close rehearsal cleanly',
        }],
      ], { ...usage(2000), cost: 0.02 });
    },
    onEvent: (event, control) => {
      if (event.type === 'tool-result' && event.tool === 'computer_input') {
        const opId = event.result?.structuredContent?.operation_id;
        if (opId) completedOps.push(opId);
      }
      if (event.type === 'spend-reserve-reached' && !controlSent) {
        controlSent = true;
        control.write(JSON.stringify({
          schema: 'player-control/1', id: stopControlId1, session, actor_id: actorId1, type: 'orderly_stop',
        }) + '\n');
      }
    },
  });

  // Second real actor (`actors/002`, real actorId `44..44`) runs in place with its own update log & files:
  // its groomed update is carried on request-2 when the upstream returns a non-retryable HTTP 500, producing a real
  // `knowledge-delivery` (`kind: "update"`, `outcome: "undelivered"`) and settling honestly as `provider-error`.
  const { result: result2, events: events2 } = await deliveryScenario(directory, {
    knowledge,
    actorDir: '002',
    actorId: actorId2,
    preserveKnowledgeFile: true,
    knowledgeUpdates: true,
    enabledTools: ['computer_input'],
    playerFetch: async n => {
      if (n === 1) {
        await listUpdate(directory, updateKnowledge, { actorDir: '002' });
        return reply(null, [['computer_input', { actions: [{ type: 'key', key: 'x', modifiers: [] }] }]], { ...usage(1200), cost: 0.01 });
      }
      return new Response(JSON.stringify({ error: { message: 'non-retryable stand-in error' } }),
        { status: 500, headers: { 'content-type': 'application/json' } });
    },
  });

  if (result1.ok) {
    await writeFile(join(directory, 'actors/001/working-state-final.json'), serializeWorkingState(result1.workingState), {mode:0o600});
  }
  const history = events1.filter(e => e.type === 'tool-result' && e.result?.history);
  const summary = {
    actor1: { ok: result1.ok, reason: result1.reason },
    actor2: { ok: result2.ok, reason: result2.reason },
    host1: events1.find(e => e.type === 'host-start'),
    host2: events2.find(e => e.type === 'host-start'),
    cuts: events1.filter(e => e.type === 'context-cut'),
    tail_notices: events1.filter(e => e.type === 'tail-notice'),
    spend_reserves: events1.filter(e => e.type === 'spend-reserve-reached'),
    actor1_updates: events1.filter(e => e.type === 'knowledge-delivery' && e.kind === 'update'),
    actor2_updates: events2.filter(e => e.type === 'knowledge-delivery' && e.kind === 'update'),
    finish: events1.find(e => e.type === 'player-finish'),
    history_read: history[0]?.result,
    unknown_history_read: history[1]?.result,
    history_body_reached_player: playerPayloads.some(p => JSON.stringify(p.messages).includes('An ochre crate was visible.')),
    premises: boardProjection(workingState, boardEvidence(updateKnowledge)).rows.map(row => row.premise),
    reflection: events1.filter(e => e.type === 'working-state-reflection' && e.request_id)
      .map(({outcome, reason}) => ({outcome, reason})),
    cut_prompt_has_recent_intents: playerPayloads.some(p => JSON.stringify(p.messages).includes('recent_intents')),
    cut_prompt_has_board: playerPayloads.some(p => JSON.stringify(p.messages).includes('strategic_board')),
  };
  await writeFile(join(directory, 'rehearsal-summary.json'), JSON.stringify(summary, null, 2) + '\n');
  console.log(JSON.stringify(summary));
}

const [mode, update] = process.argv.slice(2);
if (mode === '--sealed-briefings') {
  let input = '';
  for await (const chunk of process.stdin.setEncoding('utf8')) input += chunk;
  const schedules = JSON.parse(input);
  console.log(JSON.stringify(Object.fromEntries(Object.entries(schedules)
    .map(([id, schedule]) => [id, sealedBriefingReplay(schedule)]))));
} else {
  await rehearse(mode, update);
}
