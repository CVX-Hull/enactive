// R-REGRESSION: replay the live renderer with published and synthetic snapshots to detect lost
// knowledge routes or a changed cache prefix offline, without provider requests.
import assert from 'node:assert/strict';
import { board, node } from './board-fixture.mjs';
import { fact, article, position, emptyKnowledge } from './host-scenario.mjs';
import { contest, knowledge } from './delivery-scenario.mjs';
import { withPlacedNotices } from '../host.mjs';
import { CUT_DELTA_CHARS, openingBriefing, cutBriefing, cutKnowledge, cutMarker, updateDelivery, validateKnowledge } from '../knowledge.mjs';

function synthetic(version, total) {
  const value = {...knowledge(version), articles:[], facts:[]};
  for (let n = 0; n < 80; n++) {
    value.articles.push(article(`article-${n}`, {
      lead:'Long lead with escaped quotes " and a useful note '.repeat(20), tags:['mechanics'],
      body:[{text:'Claim', facts:[`filed-${n}`]}], last_confirmed:position(n + 1),
    }));
    value.facts.push(fact(`filed-${n}`, {text:'Claim', tags:['support'], cited_by_articles:[`article-${n}`]}));
  }
  const bound = {scope:{game:'example', world:null}, branch_relation:'same'};
  value.facts.push(
    fact('world-clock', {...bound, statement_kind:'state', state_key:'clock', text:'Precisely known time.'}),
    fact('world-gear', {...bound, statement_kind:'state', state_key:'gear', text:'Observed working gear.'}),
    fact('world-disputed', {...bound, tags:['route'], needs_review:true, text:'Disputed route.'}),
    fact('world-other', {...bound, branch_relation:'unknown', unverified_branch:true, text:'Unverified route.'}),
  );
  contest(value, 'world-disputed', 'world-other');
  for (let n = 0; n < total - 164; n++) {
    value.facts.push(fact(`extra-${n}`, {
      ...(n % 13 === 0 ? bound : {}), tags:[`topic-${n % 17}`], seen:position(n + 1),
      text:'Long standalone fact with a literal backslash \\ and some \u{1f600} to clip '.repeat(22),
    }));
  }
  return value;
}

const user = content => ({role:'user', content});
const serialized = (tools, messages) => Buffer.from(JSON.stringify({tools, messages}));
const objective = 'Frozen replay objective.';
const payloadOf = text => JSON.parse(text.split('\n')[1]);
const counts = () => ({articles:0, standalone_facts:0, filed_facts:0});
const sum = values => Object.values(values).reduce((a, b) => a + b, 0);
const same = (a, b) => assert.deepEqual(a, b);

function verify(value, briefing, reserved, metrics, pressure, pinId) {
  const data = payloadOf(briefing.text);
  const {world_situation:world, memory_map:map, tactical_overflow:tactical} = data;
  const records = new Map([...value.articles, ...value.facts].map(row => [row.id, row]));
  const filed = new Set(value.articles.flatMap(row => row.body.flatMap(claim => claim.facts)));
  const classOf = id => records.get(id).body ? 'articles' : filed.has(id) ? 'filed_facts' : 'standalone_facts';
  const actual = [...world.rows, ...data.leads, ...data.index];
  const visible = new Set(actual.map(row => row.id));
  same(visible.size, actual.length);
  const omitted = counts();
  for (const id of records.keys()) if (!visible.has(id)) omitted[classOf(id)]++;
  same(map.unlisted, omitted);
  same(data.unlisted_entries, omitted.articles + omitted.standalone_facts);
  for (const scope of ['game_wide', 'world_bound']) {
    const topics = new Map();
    for (const row of records.values()) {
      if (Object.hasOwn(row.scope, 'world') !== (scope === 'world_bound')) continue;
      const tag = row.tags[0] ?? '(untagged)';
      topics.set(tag, (topics.get(tag) ?? 0) + 1);
    }
    for (const [topic, total] of Object.entries(map[scope].topics)) {
      same(topics.get(topic), total);
      topics.delete(topic);
    }
    same(map[scope].other_topics, topics.size);
    same(map[scope].other_records, sum([...topics.values()]));
  }

  const status = row => [
    row.lifecycle_state === 'contested' && 'contested',
    row.unverified_branch && 'unverified_branch',
    row.needs_review && 'needs_review',
  ].filter(Boolean);
  const worldIds = new Set(world.rows.map(row => row.id));
  const protectedRows = [...records.values()].filter(row => row.id === pinId || row.state_key
    || status(row).length || (Object.hasOwn(row.scope, 'world') && !filed.has(row.id)));
  const protectedIds = new Set(protectedRows.map(row => row.id));
  same(world.unlisted, protectedRows.filter(row => !visible.has(row.id)).length);
  same(tactical.unlisted, [...records.keys()].filter(id => !filed.has(id) && !visible.has(id)).length);
  assert.ok(world.rows.every(row => protectedIds.has(row.id)));
  for (const [overflow, eligible] of [[world, id => protectedIds.has(id)],
    [tactical, id => records.has(id) && !filed.has(id)]]) {
    assert.ok(overflow.read_ids.length <= 3 && new Set(overflow.read_ids).size === overflow.read_ids.length);
    assert.ok(overflow.read_ids.every(id => eligible(id) && !visible.has(id)));
    if (overflow.unlisted) assert.ok(overflow.read_ids.length > 0);
  }
  assert.ok(tactical.read_ids.every(id => !world.read_ids.includes(id)));
  for (const row of actual) same(row.status ?? [], status(records.get(row.id)));
  if (pinId) assert.ok(worldIds.has(pinId), pinId);

  const articles = [...visible].filter(id => classOf(id) === 'articles').length;
  same(articles, briefing.article_ids.length);
  assert.ok(articles <= 64);
  assert.ok([...visible].filter(id => classOf(id) === 'standalone_facts').length <= 24);
  const chars = briefing.text.length + reserved;
  assert.ok(chars <= 24_000, `${value.version}: ${chars}`);
  const clip = Math.max(0, ...actual.flatMap(row => [row.title?.length ?? 0, row.lead?.length ?? 0, row.index?.length ?? 0]));
  assert.ok(clip <= 240);
  const hasProse = row => Boolean(row.lead || row.index);
  const worldStates = world.rows.filter(row => row.state_key);
  if (!pressure) assert.ok(worldStates.every(hasProse), `${value.version}: World Situation state rows need prose`);
  metrics.countChecks++;
  metrics.visible += visible.size;
  metrics.unlisted += sum(omitted);
  metrics.maxChars = Math.max(metrics.maxChars, chars);
  metrics.maxArticles = Math.max(metrics.maxArticles, articles);
  metrics.maxRowText = Math.max(metrics.maxRowText, clip);
  if (pressure) {
    const states = protectedRows.filter(row => row.state_key);
    const flagged = protectedRows.filter(row => status(row).length);
    metrics.pressureWorld += world.rows.length;
    metrics.pressureWorldUnlisted += world.unlisted;
    metrics.pressureState += states.length;
    metrics.pressureStateVisible += states.filter(row => worldIds.has(row.id)).length;
    metrics.pressureFlags += flagged.length;
    metrics.pressureFlagsVisible += flagged.filter(row => worldIds.has(row.id)).length;
    metrics.pressureBoardPins += Number(Boolean(pinId));
  }
  return {version:value.version, chars, stateProse:actual.filter(row => records.get(row.id).state_key && hasProse(row)).length,
    worldStateProse:worldStates.filter(hasProse).length, worldIdOnly:world.rows.filter(row => !hasProse(row)).length};
}

function replay(schedule) {
  const metrics = {versions:schedule.length, countChecks:0, visible:0, unlisted:0, maxChars:0, maxArticles:0,
    maxRowText:0, pressureWorld:0, pressureWorldUnlisted:0, pressureState:0, pressureStateVisible:0,
    pressureFlags:0, pressureFlagsVisible:0, pressureBoardPins:0, byteStablePrefixes:0};
  let previous = emptyKnowledge();
  const system = {role:'system', content:'Replay system'};
  const tools = [{type:'function', function:{name:'player_knowledge_read'}}];
  for (const [i, value] of schedule.entries()) {
    validateKnowledge(value);
    const pinId = value.facts.find(row => row.id === 'world-clock')?.id
      ?? value.facts.find(row => row.state_key)?.id;
    const workingState = board(pinId ? [node(1,{title:'Check the current state',refs:[{kind:'fact_id',id:pinId}]})] : []);
    const ranking = {workingState, recentIntents:['Check working gear and route'], recentReadIds:value.articles.slice(0, 2).map(row => row.id)};
    const {briefing, changesSince, reservedChars} = cutKnowledge(previous, value, ranking);
    const opening = openingBriefing(value, {workingState});
    metrics.latestOpening = verify(value, opening, 0, metrics, false, pinId);
    verify(value, briefing, reservedChars, metrics, false, pinId);
    verify(value, cutBriefing(value, {...ranking, reservedChars:CUT_DELTA_CHARS}), CUT_DELTA_CHARS, metrics, true, pinId);
    const marker = cutMarker({removedTurns:1, coveredThroughOperationId:null, knowledgeVersion:value.version,
      sourceIds:[], changesSince});
    const folded = payloadOf(marker).changes_since;
    same(folded ? JSON.stringify({changes_since:folded}).length : 0, reservedChars);
    const later = schedule[i + 1] ?? value;
    const update = updateDelivery(value, later);
    for (const prefix of [[system, user(objective + '\n\n' + opening.text)],
      [system, user(objective + '\n\n' + briefing.text), user(marker)]]) {
      const append = {at:prefix.length, message:user(update?.text ?? 'Finish the replay segment.')};
      const extended = withPlacedNotices([...prefix, {role:'assistant', content:'Replay turn.'}], [append]);
      same(serialized(tools, extended.slice(0, prefix.length)), serialized(tools, prefix));
      metrics.byteStablePrefixes++;
    }
    previous = value;
  }
  return metrics;
}

let input = '';
for await (const chunk of process.stdin.setEncoding('utf8')) input += chunk;
const schedules = JSON.parse(input);
console.log(JSON.stringify(Object.fromEntries(Object.entries({
  ...schedules, v100:[synthetic('v100', 600)], v200:[synthetic('v200', 1200)],
}).map(([id, values]) => [id, replay(values)]))));
