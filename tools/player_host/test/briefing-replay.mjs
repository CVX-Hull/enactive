// R-REGRESSION: replay the live renderer with published and synthetic snapshots to detect lost
// knowledge routes or a changed cache prefix offline, without provider requests.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { plan, item } from './plan-fixture.mjs';
import { fact, article, position, emptyKnowledge } from './host-scenario.mjs';
import { contest, knowledge } from './delivery-scenario.mjs';
import { withPlacedNotices } from '../host.mjs';
import { CUT_DELTA_CHARS, openingBriefing, cutBriefing, cutKnowledge, cutMarker, statusOf, updateDelivery,
  validKnowledgeResult, validateKnowledge } from '../knowledge.mjs';
import { boardEvidence, boardSeeds, validIntent } from '../working-state.mjs';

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

function verify(value, briefing, reserved, metrics, pressure, pins) {
  const data = payloadOf(briefing.text);
  const {world_situation:world, memory_map:map, tactical_overflow:tactical} = data;
  const records = new Map([...value.articles, ...value.facts].map(row => [row.id, row]));
  const filed = new Set(value.articles.flatMap(row => row.body.flatMap(claim => claim.facts)));
  const classOf = id => records.get(id).body ? 'articles' : filed.has(id) ? 'filed_facts' : 'standalone_facts';
  const actual = [...world.rows, ...data.leads, ...data.index];
  const rowIds = actual.map(row => row.id);
  same(new Set(rowIds).size, actual.length);
  const staleIds = data.stale_premises.flatMap(group => group.dependent_ids);
  const visible = new Set([...rowIds, ...staleIds]);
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
  const grouped = new Set(staleIds);
  const promoted = new Set(data.stale_premises
    .flatMap(group => [...(group.superseded_by ?? []), ...(group.candidate_evidence ?? [])])
    .filter(id => records.has(id) && !records.get(id).body));
  const protectedRows = [...records.values()].filter(row => !grouped.has(row.id)
    && (pins.has(row.id) || row.state_key || status(row).length || promoted.has(row.id)
      || (Object.hasOwn(row.scope, 'world') && !filed.has(row.id))));
  const protectedIds = new Set(protectedRows.map(row => row.id));
  same(world.unlisted, protectedRows.filter(row => !visible.has(row.id)).length);
  same(tactical.unlisted, [...records.keys()].filter(id => !filed.has(id) && !grouped.has(id) && !visible.has(id)).length);
  assert.ok(world.rows.every(row => protectedIds.has(row.id)));
  for (const [overflow, eligible] of [[world, id => protectedIds.has(id)],
    [tactical, id => records.has(id) && !filed.has(id) && !grouped.has(id)]]) {
    assert.ok(overflow.read_ids.length <= 3 && new Set(overflow.read_ids).size === overflow.read_ids.length);
    assert.ok(overflow.read_ids.every(id => eligible(id) && !visible.has(id)));
    if (overflow.unlisted) assert.ok(overflow.read_ids.length > 0);
  }
  assert.ok(tactical.read_ids.every(id => !world.read_ids.includes(id)));
  for (const row of actual) same(row.status ?? [], status(records.get(row.id)));
  for (const id of pins) assert.ok(worldIds.has(id), id);

  const hasRowProse = row => Object.hasOwn(row, 'lead') || Object.hasOwn(row, 'index');
  same(briefing.printed.world, world.rows.filter(hasRowProse).map(row => row.id));
  same(briefing.printed.world_compact, world.rows.filter(row => !hasRowProse(row)).map(row => row.id));
  same(briefing.printed.leads, data.leads.map(row => row.id));
  same(briefing.printed.index, data.index.map(row => row.id));
  same(briefing.printed.handbook, data.handbook.map(hub => hub.id));
  same(briefing.printed.stale_premises, data.stale_premises.map(({premise_id, dependent_ids}) => ({premise_id, dependent_ids})));
  const articles = rowIds.filter(id => classOf(id) === 'articles').length;
  assert.ok(articles <= 64);
  assert.ok(rowIds.filter(id => classOf(id) === 'standalone_facts').length <= 24);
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
    metrics.pressureBoardPins += pins.size;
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
    const workingState = plan(pinId ? [item(1,{text:'Check the current state',refs:[{kind:'fact_id',id:pinId}]})] : []);
    const pins = new Set(pinId ? [pinId] : []);
    const ranking = {workingState, recentIntents:['Check working gear and route'], recentReadIds:value.articles.slice(0, 2).map(row => row.id)};
    const {briefing, changesSince, reservedChars} = cutKnowledge(previous, value, ranking);
    const opening = openingBriefing(value, {workingState});
    metrics.latestOpening = verify(value, opening, 0, metrics, false, pins);
    verify(value, briefing, reservedChars, metrics, false, pins);
    verify(value, cutBriefing(value, {...ranking, reservedChars:CUT_DELTA_CHARS}), CUT_DELTA_CHARS, metrics, true, pins);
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

const sealedAdmissions = [
  ['e0aadb65/s01', 'r2-e0aadb65-s01'],
  ['e0aadb65/s02', 'r2-e0aadb65-s02'],
  ['e0aadb65/s03', 'r2-e0aadb65-s03'],
  ['0774dcaa/s01', 'r3-0774dcaa-s01'],
];

const omissions = {
  'e0aadb65/s02': {
    v26:['blanket-bench-sleep-attempt'],
    v30:['shelter-locked-door-and-basement-route'],
    v34:['basement-bench-blanket-drop-action'],
  },
  '0774dcaa/s01': {
    v19:['a23-ground-floor-cupboard-rations-pickup'],
    v48:['a23-basement-bench-shoulder-check-salvage'],
    v53:['character-screen-and-overmap-controls','a23-south-zombie-club-engagement'],
    v57:['radio-tower-south-fence-climbed'],
    v58:['character-screen-and-overmap-controls'],
    v64:['cudgel-crafting-search-empty'],
    v65:['barn-ifak-pouch-empty-on-inspection'],
  },
};

const articleProbes = {
  '0774dcaa/s01:v19': {
    slug:'replay-pantry-cupboard', title:'A-23 pantry cupboard and ration pickup',
    lead:'Check the ground-floor cupboard one tile south at A-23. Expand the ration stack with > and select individual boxes.',
    claims:[
      ['a23-ground-floor-cupboard-rations-pickup','The ground-floor cupboard one tile south showed 20 boxed protein rations. > expanded the stack, and five rations were taken.'],
      ['a23-cupboard-five-more-rations','A later pickup from CUPBOARD 1S put another five protein rations in inventory.'],
    ],
  },
  '0774dcaa/s01:v64': {
    slug:'replay-cudgel-search', title:'Cudgel crafting search at A-23',
    lead:'The recorded cudgel search in very dark lighting at A-23 returned zero recipes. Availability under other conditions is unknown.',
    claims:[['cudgel-crafting-search-empty','The crafting search for cudgel at A-23 showed zero recipes in very dark lighting.']],
  },
  'e0aadb65/s02:v30': {
    slug:'replay-west-room-stairs', title:'B-19 west-room basement stairs',
    lead:'Descend from the west room. The room behind the smashed interior door refused descent.',
    claims:[
      ['shelter-locked-door-and-basement-route','At B-19 the room behind the smashed door refused descent. The room to the west led to the basement.'],
      ['shelter-west-window-to-basement-stairs','From the tested indoor window route, one additional west step reached the working descent tile.'],
    ],
  },
};

const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
const readJson = path => JSON.parse(readFileSync(path, 'utf8'));
const textOf = result => result?.content?.find(part => part.type === 'text')?.text;

function sealedReader(evidence, suffix) {
  const admission = `endurance-continuous-play-1267-${suffix}`;
  const seal = readFileSync(`data/evidence/${admission}.sha256`, 'utf8');
  same(sha256(seal), readJson('data/evidence/index.json').studies[admission].manifest_sha256);
  const hashes = new Map(seal.trimEnd().split('\n').map(line => [line.slice(66), line.slice(0, 64)]));
  return path => {
    const bytes = readFileSync(join(evidence, admission, path));
    assert.equal(sha256(bytes), hashes.get(path), `${admission}/${path}`);
    return bytes.toString('utf8');
  };
}

function remember(entries, value, limit) {
  entries.delete(value);
  entries.add(value);
  if (entries.size > limit) entries.delete(entries.values().next().value);
}

function* sealedEpochs(read) {
  const actor = 'actors/actor-1';
  const prompt = read(`${actor}/prompt.txt`);
  let workingState = JSON.parse(read(`${actor}/working-state.json`));
  let previous = null, epoch = 0;
  const intents = new Set(), reads = new Set(), calls = new Map(), cuts = new Map(), promptHashes = new Map();
  let manifest = [];
  const initial = JSON.parse(read(`${actor}/delivered-knowledge.json`));
  for (const line of read(`${actor}/host.jsonl`).trimEnd().split('\n')) {
    const event = JSON.parse(line);
    if (event.type === 'context-manifest') {
      manifest = [...manifest.slice(0, event.reused_prefix_parts), ...event.parts];
      promptHashes.set(event.request_id, manifest.find(part => part.role === 'user' && part.kind === 'text')?.sha256);
    }
    if (event.type === 'tool-start') calls.set(event.tool_call_id, event.arguments);
    if (event.type === 'tool-result') {
      const args = calls.get(event.tool_call_id);
      calls.delete(event.tool_call_id);
      const {tool, result} = event;
      const payload = result.structuredContent ?? JSON.parse(textOf(result) ?? 'null');
      if (result.isError || ['refused','rejected'].includes(payload?.status) || tool === 'player_handoff'
        || (tool === 'player_knowledge_read' && args?.by?.startsWith('history_'))) continue;
      if (validIntent(args?.intent)) remember(intents, args.intent, 5);
      if (!['player_knowledge_query','player_knowledge_read'].includes(tool)
        || !validKnowledgeResult(payload) || payload.resolution === 'history') continue;
      const rows = tool === 'player_knowledge_read' ? payload.records : payload.hits;
      for (const row of (rows ?? []).slice(0, tool === 'player_knowledge_read' ? 8 : 3).reverse())
        remember(reads, row.id, 8);
    }
    if (event.type === 'working-state-commit') {
      const record = read(`working-state-commits/v${event.ordinal}.json`);
      same(sha256(record), event.commit_sha256);
      workingState = JSON.parse(record).state;
    }
    if (event.type === 'context-cut' && event.outcome === 'cut') cuts.set(event.request_id, event);
    if (event.type !== 'knowledge-delivery' || event.kind !== 'briefing' || event.outcome !== 'delivered') continue;
    const value = epoch === 0 ? initial : JSON.parse(read(`${actor}/knowledge/${event.version}.json`));
    same(value.version, event.version);
    const sealed = payloadOf(event.text);
    const sources = new Set(workingState.items.flatMap(item => item.refs)
      .filter(ref => ref.kind === 'source_id').map(ref => ref.id));
    const ranking = {workingState, evidence:boardEvidence(value, sources),
      recentIntents:epoch ? [...intents] : [], recentReadIds:epoch ? [...reads] : []};
    const cut = cuts.get(event.receiving_player_request_id);
    same(Boolean(cut), Boolean(epoch));
    if (cut) same(workingState.revision, cut.working_state_revision);
    const promptHash = promptHashes.get(event.receiving_player_request_id);
    yield {value, previous, ranking, cut, prompt, promptHash, sealed, epoch, sources};
    previous = value;
    epoch++;
  }
}

function resolvedPins(value, workingState) {
  const {ids} = boardSeeds(workingState);
  return new Set(value.facts.filter(row => ids.has(row.id) || ids.has(row.state_key)
    || [...ids].some(id => value.history.replaced[id]?.by.includes(row.id))).map(row => row.id));
}

function probeArticle(value, {slug, title, lead, claims}) {
  const facts = claims.map(([id]) => value.facts.find(fact => fact.id === id));
  same(value.articles.length, 0);
  assert.ok(facts.every(row => row && !statusOf(row).length && row.branch_relation === 'same'
    && Object.hasOwn(row.scope, 'world') && !row.cited_by_articles.length));
  for (const row of facts) same(row.scope, facts[0].scope);
  const latest = facts.reduce((a, b) => {
    const difference = a.seen.order.map((part, index) => part - b.seen.order[index]).find(Boolean);
    return difference < 0 ? b : a;
  });
  const body = claims.map(([id, text]) => ({text, facts:[id]}));
  const tags = [...new Set(facts.flatMap(row => row.tags))];
  const submission = {op:'add_article', article:{schema:'curator-fact/8', record:'article',
    slug, title, lead, body, tags, links:[]}};
  const variant = {...value, articles:[article(slug, {revision:`${slug}@${value.version}`,
    title, lead, body, tags, scope:latest.scope, branch_relation:'same', last_confirmed:latest.seen})],
    facts:value.facts.map(row => facts.includes(row) ? {...row, cited_by_articles:[slug]} : row)};
  validateKnowledge(variant);
  return {variant, submission};
}

function placement(data, id) {
  const {world_situation:world, leads, index, tactical_overflow:tactical} = data;
  if (world.rows.some(row => row.id === id)) return 'world.rows';
  if (index.some(row => row.id === id)) return 'index';
  if (leads.some(row => row.fact_ids?.includes(id))) return 'lead citation';
  if (world.rows.some(row => row.fact_ids?.includes(id))) return 'world citation';
  if (world.read_ids.includes(id)) return 'world.read_ids';
  if (tactical.read_ids.includes(id)) return 'tactical.read_ids';
  return 'omitted';
}

async function knowledgeModule(source) {
  const path = new URL('../working-state.mjs', import.meta.url).href;
  return import(`data:text/javascript;base64,${Buffer.from(source.replace('./working-state.mjs', path)).toString('base64')}`);
}

async function baselineFromCommit(commit) {
  const dir = mkdtempSync(join(tmpdir(), 'enactive-baseline-'));
  mkdirSync(join(dir, 'tools', 'player_host'), {recursive:true});
  mkdirSync(join(dir, 'schemas'), {recursive:true});
  for (const rel of [
    'tools/player_host/knowledge.mjs',
    'tools/player_host/working-state.mjs',
    'schemas/player-working-state.schema.json',
    'schemas/delivered-knowledge.schema.json',
  ]) {
    writeFileSync(join(dir, rel), execFileSync('git', ['show', `${commit}:${rel}`], {encoding:'utf8'}));
  }
  const knowledge = await import(pathToFileURL(join(dir, 'tools', 'player_host', 'knowledge.mjs')).href);
  const workingState = await import(pathToFileURL(join(dir, 'tools', 'player_host', 'working-state.mjs')).href);
  return {knowledge, workingState, cleanup: () => rmSync(dir, {recursive:true, force:true})};
}

function upgradeKnowledgeToCurrent(value) {
  if (!value || value.schema === 'delivered-knowledge/7') return value;
  return {...value, schema:'delivered-knowledge/7',
    history:{...value.history, retirement_evidence_candidates:{}}};
}

function upgradeWorkingStateToCurrent(state) {
  if (!state || state.schema === 'player-working-state/5') return state;
  const items = state.items.map(row => {
    const {stop_when: _retired, ...rest} = row;
    const parked = row.status === 'parked';
    return {...rest,
      ready_when:row.ready_when ?? (parked ? 'Resume when ready.' : null),
      abandon_when:row.abandon_when ?? null,
      parked_at_cut:parked ? (row.parked_at_cut ?? state.cut_count) : null,
      progress:row.progress ?? {decisions:0, rewrites:0, cuts:0}};
  });
  return {schema:'player-working-state/5', cut_count:state.cut_count, active_unchanged_cuts:0,
    revision:state.revision, next_id:state.next_id, aim:state.aim ?? null, situation:state.situation,
    items, recent_closed:state.recent_closed};
}

const totals = () => ({briefings:0, pins:0, flags:0, byteStablePrefixes:0,
  baselineMatches:0, sealedPromptMatches:0, maxChars:0, maxStandalone:0, benchmark:0, displayed:0, maxActiveStates:0});

async function replaySealed(evidence, candidateCap) {
  const baselinePkg = await baselineFromCommit('fccde586');
  const baseline = baselinePkg.knowledge;
  const source = readFileSync(new URL('../knowledge.mjs', import.meta.url), 'utf8');
  let candidateSource = source;
  if (candidateCap !== undefined) {
    assert.match(source, /WORLD_STATE_STANDALONE_FACTS = [0-9]+/);
    candidateSource = source.replace(/WORLD_STATE_STANDALONE_FACTS = [0-9]+/,
      `WORLD_STATE_STANDALONE_FACTS = ${candidateCap}`);
    if (candidateCap !== '8') assert.notEqual(candidateSource, source);
  }
  const candidate = await knowledgeModule(candidateSource);
  const sessions = {}, benchmarks = [], matched = [];
  const render = (module, {value, previous, ranking, cut}) => cut ? module.cutKnowledge(previous, value, ranking)
    : {briefing:module.openingBriefing(value, ranking), reservedChars:0};
  const indexIdsOf = briefing => briefing.printed ? briefing.printed.index : briefing.index_ids;
  const standaloneCount = briefing => {
    const data = payloadOf(briefing.text);
    const worldFacts = data.world_situation.rows.filter(row => row.kind === 'fact').map(row => row.id);
    return indexIdsOf(briefing).length + worldFacts.length;
  };
  const standaloneIds = (briefing, filed) => {
    const data = payloadOf(briefing.text);
    return [...data.world_situation.rows.filter(row => row.kind === 'fact' && !filed.has(row.id)).map(row => row.id),
      ...indexIdsOf(briefing)];
  };
  const articleCount = briefing => {
    const data = payloadOf(briefing.text);
    return data.leads.length + data.world_situation.rows.filter(row => row.kind === 'article').length;
  };
  const describe = ({briefing, reservedChars}, target) => ({
    target:placement(payloadOf(briefing.text), target), chars:briefing.text.length, reservedChars,
    standalone:standaloneCount(briefing), tactical:payloadOf(briefing.text).index.length,
    articles:articleCount(briefing),
  });
  try {
  for (const [session, suffix] of sealedAdmissions) {
    const stats = sessions[session] = totals();
    for (const epoch of sealedEpochs(sealedReader(evidence, suffix))) {
      const {value, previous, ranking, cut, prompt, promptHash, sealed, sources} = epoch;
      const baselineRanking = {...ranking, evidence:baselinePkg.workingState.boardEvidence(value, sources)};
      const before = render(baseline, {...epoch, ranking:baselineRanking});
      const currentValue = upgradeKnowledgeToCurrent(value);
      const currentPrevious = previous ? upgradeKnowledgeToCurrent(previous) : null;
      const currentWorkingState = upgradeWorkingStateToCurrent(ranking.workingState);
      const currentRanking = {...ranking, workingState:currentWorkingState, evidence:boardEvidence(currentValue, sources)};
      const pins = resolvedPins(currentValue, currentWorkingState);
      const flags = currentValue.facts.filter(row => statusOf(row).length);
      const after = render(candidate, {...epoch, value:currentValue, previous:currentPrevious, ranking:currentRanking});
      const {briefing, reservedChars, changesSince} = after;
      same(before.reservedChars, reservedChars);
      const data = payloadOf(briefing.text);
      const baselineData = payloadOf(before.briefing.text);
      const worldIds = new Set(data.world_situation.rows.map(row => row.id));
      const key = `${session}:${currentValue.version}`;
      const verification = {countChecks:0,visible:0,unlisted:0,maxChars:0,maxArticles:0,maxRowText:0};
      verify(currentValue, briefing, reservedChars, verification, false, pins);
      for (const row of flags) assert.ok(worldIds.has(row.id), `${key}: flag ${row.id}`);
      const mandatory = data.world_situation.rows.filter(row => pins.has(row.id) || statusOf(
        currentValue.facts.find(fact => fact.id === row.id) ?? currentValue.articles.find(article => article.id === row.id)).length);
      assert.ok(worldIds.size <= Math.max(12, mandatory.length), key);
      const marker = cut && cutMarker({removedTurns:cut.cumulative_removed_turns,
        coveredThroughOperationId:cut.covered_through_operation_id, knowledgeVersion:currentValue.version,
        sourceIds:[], uncoveredTurns:cut.uncovered_turns, changesSince});
      const prefix = [{role:'system',content:'Replay system'}, user(prompt + '\n\n' + briefing.text)];
      if (marker) prefix.push(user(marker));
      const bytes = serialized([], prefix);
      const extended = withPlacedNotices([...prefix, {role:'assistant',content:'Replay turn'}],
        [{at:prefix.length, message:user('Later delivery')}]);
      same(serialized([], extended.slice(0, prefix.length)), bytes);
      stats.briefings++;
      stats.pins += pins.size;
      stats.flags += flags.length;
      stats.byteStablePrefixes++;
      const {working_state: _privateBoard, ...baselineTelemetry} = baselineData;
      same(baselineTelemetry, sealed);
      same(sha256(prompt + '\n\n' + before.briefing.text), promptHash);
      stats.baselineMatches++;
      stats.sealedPromptMatches++;
      stats.maxChars = Math.max(stats.maxChars, briefing.text.length + reservedChars);
      stats.maxStandalone = Math.max(stats.maxStandalone, standaloneIds(briefing, new Set(currentValue.articles.flatMap(a => a.body.flatMap(c => c.facts)))).length);
      stats.maxActiveStates = Math.max(stats.maxActiveStates, currentValue.facts.filter(row => row.state_key).length);
      for (const id of omissions[session]?.[currentValue.version] ?? []) {
        assert.ok(currentValue.facts.some(row => row.id === id), `${key}: probe fact ${id}`);
        const actual = placement(sealed, id);
        assert.ok(actual === 'omitted' || actual.endsWith('read_ids'), `${key}: ${id} in ${actual}`);
        const revised = placement(data, id);
        benchmarks.push({key, id, sealed:actual, baseline:placement(baselineData, id), revised});
        stats.benchmark++;
        stats.displayed += Number(revised === 'index' || revised === 'world.rows');
      }
      const probe = articleProbes[key];
      if (!probe) continue;
      const {variant, submission} = probeArticle(currentValue, probe);
      // Match the folded delta exactly. Only the view at this boundary contains the counterfactual article.
      const withArticle = {reservedChars, briefing:candidate.cutBriefing(variant,
        {...currentRanking, evidence:boardEvidence(variant, sources), reservedChars})};
      verify(variant, withArticle.briefing, reservedChars, verification, false, pins);
      const cited = new Set(probe.claims.map(([id]) => id));
      const afterFiled = new Set(currentValue.articles.flatMap(a => a.body.flatMap(c => c.facts)));
      const withFiled = new Set(variant.articles.flatMap(a => a.body.flatMap(c => c.facts)));
      const afterStandalone = standaloneIds(after.briefing, afterFiled);
      const withStandalone = standaloneIds(withArticle.briefing, withFiled);
      const displaced = afterStandalone.filter(id => !cited.has(id) && !withStandalone.includes(id));
      const added = withStandalone.filter(id => !afterStandalone.includes(id));
      const target = probe.claims[0][0];
      matched.push({key, epoch:epoch.epoch, target, baseline:describe(before, target), revised:describe(after, target),
        withArticle:describe(withArticle, target), companions:probe.claims.slice(1).map(([id]) => ({
          id, baseline:placement(baselineData, id), revised:placement(data, id),
          withArticle:placement(payloadOf(withArticle.briefing.text), id),
        })), displaced, added, submission});
    }
  }
  const cohort = [sessions['e0aadb65/s02'], sessions['0774dcaa/s01']];
  const combine = rows => Object.fromEntries(Object.keys(totals()).map(key =>
    [key, key.startsWith('max') ? Math.max(...rows.map(row => row[key])) : sum(rows.map(row => row[key]))]));
  const benchmarkCohort = combine(cohort);
  same(benchmarkCohort.briefings, 63);
  same(benchmarkCohort.pins, 72);
  same(benchmarkCohort.flags, 48);
  same(benchmarkCohort.benchmark, 11);
  same(matched.length, Object.keys(articleProbes).length);
  return {benchmarkCohort, all:combine(Object.values(sessions)), sessions, benchmarks, matched};
  } finally { baselinePkg.cleanup(); }
}

function verifyStatePressure() {
  const world = {scope:{game:'example', world:null}, branch_relation:'same'};
  const value = {...knowledge('v100'), articles:[], facts:[
    ...Array.from({length:34}, (_, n) => fact(`pressure-state-${n}`, {...world,
      statement_kind:'state', state_key:`pressure-key-${n}`, seen:position(n + 1), text:'A state reading.'})),
    ...Array.from({length:30}, (_, n) => fact(`pressure-routine-${n}`, {...world, text:'A routine entry.'})),
    fact('pressure-tactical', {text:'Quartz'}),
  ]};
  validateKnowledge(value);
  const briefing = cutBriefing(value, {recentIntents:['Quartz']});
  const data = payloadOf(briefing.text);
  assert.equal(data.world_situation.rows.filter(row => row.state_key).length, 8);
  assert.ok(data.index.length >= 12 && data.index.some(row => row.id === 'pressure-tactical'));
  same(briefing.printed.world.length + briefing.printed.world_compact.length + briefing.printed.index.length, 24);
}

verifyStatePressure();
if (process.argv[2] === '--sealed') {
  assert.ok(process.argv[3], 'Usage: briefing-replay.mjs --sealed EVIDENCE [8|10|12]');
  assert.ok(process.argv[4] === undefined || ['8','10','12'].includes(process.argv[4]));
  console.log(JSON.stringify(await replaySealed(process.argv[3], process.argv[4]), null, 2));
} else {
  let input = '';
  for await (const chunk of process.stdin.setEncoding('utf8')) input += chunk;
  const schedules = JSON.parse(input);
  console.log(JSON.stringify(Object.fromEntries(Object.entries({
    ...schedules, v100:[synthetic('v100', 600)], v200:[synthetic('v200', 1200)],
  }).map(([id, values]) => [id, replay(values)]))));
}
