import { createHash } from 'node:crypto';
import { closeSync, constants, fsyncSync, linkSync, lstatSync, mkdirSync, mkdtempSync,
  openSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { statusOf, transparentReplacement } from './knowledge.mjs';

const defs = JSON.parse(readFileSync(new URL('../../schemas/player-working-state.schema.json', import.meta.url))).$defs;
export const WORKING_STATE_SCHEMA = 'player-working-state/1';
export const WORKING_STATE_MAX_BYTES = 32_768;
export const WORKING_STATE_AUTHORED_BYTES = 32_000;
export const SITUATION_MAX_BYTES = 2048;
export const BANDS = ['critical', 'committed', 'opportunistic', 'deferred'];
const PREMISES = ['ok', 'uncertain', 'stale'];
const TERMINAL = ['done', 'dropped'];
const ordinal = id => Number(id.slice(1));
const byOrdinal = (a, b) => ordinal(a) - ordinal(b);
const compare = (a, b) => a < b ? -1 : a > b ? 1 : 0;
const size = value => Buffer.byteLength(JSON.stringify(value));
const sha = value => createHash('sha256').update(value).digest('hex');
const plainObject = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const nonblank = text => /[^\p{White_Space}\x1c-\x1f]/u.test(text);
const unique = list => new Set(list).size === list.length;
const has = (object, key) => Object.hasOwn(object, key);
const fail = (reason = 'invalid-board', diagnostic) => { throw new BoardError(reason, diagnostic); };
export class BoardError extends Error {
  constructor(reason, diagnostic) { super(reason); this.reason = reason; this.diagnostic = diagnostic; }
}

/** The frozen schema uses this bounded subset of JSON Schema. Keep it as the source of wire field names. */
function shape(rule, value) {
  if (rule.$ref) return shape(defs[rule.$ref.split('/').at(-1)], value);
  if (has(rule, 'const') && value !== rule.const) return false;
  if (rule.enum && !rule.enum.includes(value)) return false;
  if (rule.oneOf && rule.oneOf.filter(part => shape(part, value)).length !== 1) return false;
  if (rule.allOf && !rule.allOf.every(part => shape(part, value))) return false;
  if (rule.if && shape(rule.if, value) && !shape(rule.then, value)) return false;
  if (rule.type === 'null') return value === null;
  if (rule.type === 'integer') return Number.isSafeInteger(value) && value >= rule.minimum && value <= rule.maximum;
  if (rule.type === 'string') {
    if (typeof value !== 'string' || !value.isWellFormed()) return false;
    const length = [...value].length;
    return length >= (rule.minLength ?? 0) && length <= (rule.maxLength ?? Infinity)
      && (!rule.pattern || new RegExp(rule.pattern, 'u').test(value));
  }
  if (rule.type === 'array') return Array.isArray(value)
    && value.length >= (rule.minItems ?? 0) && value.length <= (rule.maxItems ?? Infinity)
    && value.every(item => shape(rule.items, item))
    && (!rule.uniqueItems || unique(value.map(item => JSON.stringify(sortedKeys(item)))));
  if (rule.type === 'object' && !plainObject(value)) return false;
  if (rule.properties) return plainObject(value)
    && (rule.required ?? []).every(key => has(value, key))
    && Object.keys(value).length >= (rule.minProperties ?? 0)
    && Object.keys(value).every(key => has(rule.properties, key) ? shape(rule.properties[key], value[key])
      : rule.additionalProperties !== false);
  return true;
}

function sortedKeys(value) {
  if (Array.isArray(value)) return value.map(sortedKeys);
  if (plainObject(value)) return Object.fromEntries(Object.keys(value).sort().map(key => [key, sortedKeys(value[key])]));
  return value;
}

function schemaOrder(rule, value) {
  if (rule.$ref) return schemaOrder(defs[rule.$ref.split('/').at(-1)], value);
  if (rule.oneOf) return schemaOrder(rule.oneOf.find(option => shape(option, value)), value);
  if (rule.properties) return Object.fromEntries(Object.keys(rule.properties).filter(key => has(value, key))
    .map(key => [key, schemaOrder(rule.properties[key], value[key])]));
  if (rule.items) return value.map(item => schemaOrder(rule.items, item));
  return value;
}

export function workingStateSchema(name) {
  const root = defs[name], used = {};
  function collect(rule) {
    if (rule.$ref) {
      const target = rule.$ref.split('/').at(-1);
      if (!has(used, target)) {
        used[target] = defs[target];
        collect(defs[target]);
      }
    }
    for (const child of Object.values(rule)) if (plainObject(child) || Array.isArray(child)) collect(child);
  }
  collect(root);
  return {...root, $defs:used};
}
export function validateWorkingStatePayload(name, value) {
  if (!shape(defs[name], value)) fail();
  return value;
}
export const emptyWorkingState = () => ({
  schema:WORKING_STATE_SCHEMA, cut_count:0, version:0, next_id:1, situation:'', situation_rev:0, nodes:[], tombstones:[],
});

function ordered(state) {
  state.nodes.sort((a, b) => byOrdinal(a.id, b.id));
  state.tombstones.sort((a, b) => b.terminal_cut - a.terminal_cut || byOrdinal(a.id, b.id));
  for (const node of state.nodes) {
    node.after.sort(byOrdinal);
    for (const edges of [node.retained_after, node.retained_children]) edges.sort((a, b) => byOrdinal(a.id, b.id));
    node.refs.sort((a, b) => compare(a.kind, b.kind) || compare(a.id, b.id));
    for (const ref of node.refs) ref.stamp?.readings.sort((a, b) => compare(a.id, b.id));
  }
  return schemaOrder(defs.state, state);
}

function topology(state) {
  const byId = new Map(state.nodes.map((node, index) => [node.id, index]));
  if (byId.size !== state.nodes.length) fail();
  const children = state.nodes.map(() => []);
  const dependents = state.nodes.map(() => []);
  const outgoing = state.nodes.flatMap(() => [[], []]);
  const incoming = new Int16Array(outgoing.length);
  const connect = (from, to) => { outgoing[from].push(to); incoming[to]++; };
  for (const [i, node] of state.nodes.entries()) {
    connect(2 * i, 2 * i + 1);
    if (node.parent !== null) {
      const parent = byId.get(node.parent);
      if (parent === undefined) fail();
      children[parent].push(i);
      connect(2 * parent, 2 * i);
      connect(2 * i + 1, 2 * parent + 1);
    }
    for (const id of node.after) {
      const previous = byId.get(id);
      if (previous === undefined) fail();
      dependents[previous].push(i);
      connect(2 * previous + 1, 2 * i);
    }
  }
  const queue = [];
  incoming.forEach((degree, i) => { if (!degree) queue.push(i); });
  for (let i = 0; i < queue.length; i++) for (const next of outgoing[queue[i]]) {
    if (--incoming[next] === 0) queue.push(next);
  }
  if (queue.length !== outgoing.length) fail('board-cycle');
  return {byId, children, dependents, outgoing, queue};
}

function rollup(state, graph, own = () => 0) {
  const status = [], support = [], refs = [];
  for (const event of graph.queue) {
    if (event % 2 === 0) continue;
    const index = (event - 1) / 2, node = state.nodes[index];
    refs[index] = own(node);
    const contributions = [...graph.children[index].map(child => [status[child], support[child]]),
      ...node.retained_children.map(edge => [edge.status, edge.status === 'done' ? 0 : 2])];
    const nondropped = contributions.filter(([child]) => child !== 'dropped');
    const done = node.join === 'and' ? contributions.every(([child]) => child === 'done')
      : nondropped.some(([child]) => child === 'done');
    status[index] = node.status ?? (done ? 'done' : 'open');
    const childSupport = node.join === 'and' ? Math.max(0, ...contributions.map(([, label]) => label))
      : node.join === 'or' ? Math.min(2, ...nondropped.map(([, label]) => label)) : 0;
    support[index] = status[index] === 'done' ? 0 : status[index] === 'dropped' ? 2 : Math.max(refs[index], childSupport);
  }
  return {status, support, refs};
}

function validateSemantics(state, graph, roll) {
  const isAllocated = id => Number.isSafeInteger(ordinal(id)) && ordinal(id) < state.next_id;
  if (Buffer.byteLength(state.situation) > SITUATION_MAX_BYTES || state.situation_rev > state.version || state.cut_count > state.version) fail();
  let active = 0;
  const depth = [];
  for (const event of graph.queue) {
    if (event % 2) continue;
    const i = event / 2, n = state.nodes[i];
    const parent = graph.byId.get(n.parent);
    depth[i] = parent === undefined ? 1 : depth[parent] + 1;
    const branch = n.join !== null;
    if (!isAllocated(n.id) || depth[i] > 3 || !nonblank(n.title)
        || (n.group !== null && (n.parent !== null || !nonblank(n.group)))
        || (branch ? n.status !== null && n.status !== 'dropped' : n.status === null)
        || branch !== Boolean(graph.children[i].length || n.retained_children.length)
        || (n.blocker !== null && (branch || TERMINAL.includes(n.status)
          || !nonblank(n.blocker.stop_when) || !nonblank(n.blocker.recheck_when)))
        || (n.status === 'blocked' && n.blocker === null)
        || n.after.length + n.retained_after.length > 8
        || graph.children[i].length + n.retained_children.length > 24) fail();
    for (const edges of [n.retained_after, n.retained_children]) {
      if (!unique(edges.map(edge => edge.id)) || edges.some(edge => !isAllocated(edge.id) || graph.byId.has(edge.id))) fail();
    }
    if (!unique(n.refs.map(ref => `${ref.kind} ${ref.id}`))
        || n.refs.some(ref => ref.stamp && !unique(ref.stamp.readings.map(reading => reading.id)))) fail();
    if (TERMINAL.includes(roll.status[i])) {
      if (n.terminal_cut === null || n.terminal_cut > state.cut_count) fail();
    } else {
      active++;
      if (n.terminal_cut !== null) fail();
    }
    if (n.status === 'dropped' && graph.children[i].some(child => !TERMINAL.includes(roll.status[child]))) fail();
  }
  if (active > 24 || !unique(state.tombstones.map(tombstone => tombstone.id))) fail();
  for (const tombstone of state.tombstones) {
    const i = graph.byId.get(tombstone.id), node = state.nodes[i];
    if (!isAllocated(tombstone.id) || tombstone.terminal_cut > state.cut_count || !nonblank(tombstone.title)
        || (node && (tombstone.rev !== node.rev || tombstone.title !== node.title
          || tombstone.status !== roll.status[i] || tombstone.terminal_cut !== node.terminal_cut))) fail();
  }
}

export function validateWorkingState(value) {
  validateWorkingStatePayload('state', value);
  const state = ordered(structuredClone(value));
  const graph = topology(state);
  validateSemantics(state, graph, rollup(state, graph));
  if (size(state) > WORKING_STATE_MAX_BYTES) fail('board-capacity');
  return state;
}

export const serializeWorkingState = state => JSON.stringify(validateWorkingState(state));
export const workingStateSha256 = state => sha(serializeWorkingState(state));

export const serializeBoardCommit = commit => JSON.stringify(commit);
const commitPath = (directory, ordinal) => join(directory, `v${ordinal}.json`);

function syncDirectory(directory) {
  const fd = openSync(directory, constants.O_RDONLY | constants.O_DIRECTORY | constants.O_NOFOLLOW);
  try { fsyncSync(fd); } finally { closeSync(fd); }
}

/** Publish a complete immutable commit and sync its directory before returning its pointer. */
export function persistBoardCommit(directory, ordinal, bytes) {
  if (!lstatSync(dirname(directory)).isDirectory()) fail('working-state-persist-failed');
  try {
    mkdirSync(directory, {mode:0o700});
    syncDirectory(dirname(directory));
  } catch (error) {
    if (error.code !== 'EEXIST' || !lstatSync(directory).isDirectory()) throw error;
  }
  const tmp = mkdtempSync(join(directory, '.pending-'));
  try {
    const file = join(tmp, 'commit.json');
    const fd = openSync(file, 'wx', 0o600);
    try {
      writeFileSync(fd, bytes);
      fsyncSync(fd);
    } finally { closeSync(fd); }
    linkSync(file, commitPath(directory, ordinal));
    syncDirectory(directory);
  } finally { rmSync(tmp, {recursive:true, force:true}); }
}

/** Successors locate their predecessor at the version of the frozen Board. */
export function readBoardTip(directory, session, state) {
  let bytes;
  let fd;
  try {
    fd = openSync(commitPath(directory, state.version), constants.O_RDONLY | constants.O_NOFOLLOW);
    bytes = readFileSync(fd);
  } catch (error) {
    if (error.code === 'ENOENT') return null;
    throw error;
  } finally {
    if (fd !== undefined) closeSync(fd);
  }
  syncDirectory(directory);
  const record = JSON.parse(bytes);
  if (record.session !== session || record.ordinal !== state.version
      || record.state_sha256 !== workingStateSha256(state)
      || record.state_sha256 !== workingStateSha256(record.state)) fail('invalid-board-tip');
  return {ordinal:record.ordinal, state_sha256:record.state_sha256, commit_sha256:sha(bytes)};
}
export function parseWorkingState(bytes) {
  if (bytes.length > WORKING_STATE_MAX_BYTES + 1) fail('board-capacity');
  const text = new TextDecoder('utf-8', {fatal:true, ignoreBOM:true}).decode(bytes);
  const state = validateWorkingState(JSON.parse(text));
  const canonical = JSON.stringify(state);
  if (text !== canonical && text !== canonical + '\n') fail();
  return state;
}

export function classifySourcePins(ids, {session, issued = new Set(), indexed = new Set(), available = indexed, knowledge} = {}) {
  const cited = new Set((knowledge?.facts ?? []).filter(row => Object.hasOwn(row.scope, 'world')
    && ['same','inherited'].includes(row.branch_relation) && !row.unverified_branch).flatMap(row => row.citation_source_ids));
  const retained = new Set(ids), provenance = new Set(), retrievable = new Set();
  for (const id of retained) {
    if (!(id.startsWith(session + '-') ? issued.has(id) || indexed.has(id) : indexed.has(id) && cited.has(id))) continue;
    provenance.add(id);
    if (available.has(id)) retrievable.add(id);
  }
  return {retained, provenance, retrievable};
}

export function valueDigest(fact) {
  const fields = ['statement_kind','text','subject','when','state_key','anchor','scope','citation_source_ids'];
  const payload = Object.fromEntries(fields.map(key => [key, fact[key] ?? null]));
  payload.citation_source_ids = [...fact.citation_source_ids].sort();
  return sha(JSON.stringify(sortedKeys(payload)));
}

export function boardEvidence(knowledge, sources = new Set()) {
  const facts = new Map(knowledge.facts.map(row => [row.id, row]));
  const keys = new Map(), digests = new Map(), keyFlags = new Map();
  const flags = fact => statusOf(fact).length ? 1 : 0;
  for (const fact of facts.values()) {
    if (!fact.state_key) continue;
    if (!keys.has(fact.state_key)) keys.set(fact.state_key, new Map());
    keys.get(fact.state_key).set(fact.id, fact);
    if (flags(fact)) keyFlags.set(fact.state_key, 1);
  }
  const digest = fact => {
    if (!digests.has(fact.id)) digests.set(fact.id, valueDigest(fact));
    return digests.get(fact.id);
  };
  const replacement = id => has(knowledge.history.replaced, id) ? knowledge.history.replaced[id] : null;
  function premise(ref) {
    if (ref.kind === 'source_id') return sources.has(ref.id) ? 0 : 2;
    if (ref.kind === 'fact_id') {
      if (facts.has(ref.id)) return flags(facts.get(ref.id));
      const change = replacement(ref.id);
      return change ? change.by.reduce((label, id) => Math.max(label, facts.has(id) ? flags(facts.get(id)) : 2),
        PREMISES.indexOf(change.premise)) : 2;
    }
    const readings = keys.get(ref.id);
    if (!readings?.size) return 2;
    const current = keyFlags.get(ref.id) ?? 0;
    if (ref.track === 'existence') return current;
    let label = Math.max(current, Number(readings.size !== ref.stamp.readings.length));
    const matched = new Set();
    for (const reading of ref.stamp.readings) {
      const change = replacement(reading.id);
      const endpoints = readings.has(reading.id) ? [reading.id] : change?.by.filter(id => readings.has(id)) ?? [];
      if (!endpoints.length || change?.premise === 'stale') return 2;
      const id = endpoints[0];
      if ((id !== reading.id && !transparentReplacement(change)) || digest(readings.get(id)) !== reading.digest || matched.has(id)) {
        label = Math.max(label, 1);
      } else matched.add(id);
    }
    return label;
  }
  function pin(input, prior) {
    if (prior && (input.kind !== 'state_key' || input.track === 'existence' && prior.track === input.track)) return prior;
    if (input.kind === 'source_id' && sources.has(input.id)) return input;
    if (input.kind === 'fact_id' && (facts.has(input.id) || replacement(input.id)?.by.some(id => facts.has(id)))) return input;
    if (input.kind === 'state_key' && keys.has(input.id)) {
      if (input.track === 'existence') return input;
      const readings = [...keys.get(input.id).values()];
      if (readings.length <= 8) return {...input, stamp:{readings:readings.map(row => ({id:row.id, digest:digest(row)}))}};
    }
    if (prior && input.track === prior.track) return prior;
    fail('board-reference-unearned');
  }
  return {premise, pin};
}

export function evaluateBoard(state, evidence) {
  const graph = topology(state);
  const refs = state.nodes.map(node => node.refs.map(ref => evidence?.premise(ref) ?? 2));
  const roll = rollup(state, graph, node => Math.max(0, ...refs[graph.byId.get(node.id)]));
  const bands = state.nodes.map(node => BANDS.indexOf(node.band));
  const ready = [], moot = [], blockers = [];
  for (const event of graph.queue) {
    if (event % 2) continue;
    const i = event / 2, node = state.nodes[i], parent = graph.byId.get(node.parent);
    moot[i] = parent !== undefined && (moot[parent] || TERMINAL.includes(roll.status[parent]));
    const waiting = node.after.filter(id => roll.status[graph.byId.get(id)] !== 'done');
    const dropped = [...node.retained_after.filter(edge => edge.status === 'dropped').map(edge => edge.id),
      ...waiting.filter(id => roll.status[graph.byId.get(id)] === 'dropped')];
    const requiredDrop = node.join === 'and' ? [
      ...graph.children[i].filter(child => roll.status[child] === 'dropped').map(child => state.nodes[child].id),
      ...node.retained_children.filter(edge => edge.status === 'dropped').map(edge => edge.id),
    ] : [];
    blockers[i] = {
      ...(parent !== undefined && !ready[parent] && !moot[i] ? {parent:node.parent} : {}),
      ...(waiting.length ? {waiting} : {}),
      ...(dropped.length ? {dropped_after:dropped} : {}),
      ...(requiredDrop.length ? {dropped_children:requiredDrop} : {}),
      ...(node.blocker ? {cue:node.blocker} : {}),
    };
    ready[i] = !moot[i] && !TERMINAL.includes(roll.status[i]) && node.status !== 'blocked'
      && !waiting.length && !dropped.length && !requiredDrop.length && (parent === undefined || ready[parent]);
  }

  // Each incident edge is processed at most once per effective band.
  for (let band = 0; band < BANDS.length; band++) {
    const queue = bands.flatMap((value, index) => value === band ? [index] : []);
    for (let at = 0; at < queue.length; at++) {
      const i = queue[at];
      for (const next of [...graph.children[i], ...state.nodes[i].after.map(id => graph.byId.get(id))]) {
        if (TERMINAL.includes(roll.status[next]) || bands[next] <= band) continue;
        bands[next] = band;
        queue.push(next);
      }
    }
  }
  const degrees = new Int16Array(graph.outgoing.length);
  for (const edges of graph.outgoing) for (const edge of edges) degrees[edge]++;
  const slots = degrees.map((_, i) => i);
  const bits = [...slots].map(i => 1n << BigInt(i)), indices = new Map(bits.map((bit, i) => [bit, i]));
  const queues = BANDS.map(() => 0n);
  const enqueue = i => { queues[bands[i >> 1]] |= bits[i]; };
  degrees.forEach((degree, i) => { if (!degree) enqueue(i); });
  const rows = [];
  for (let band = queues.findIndex(Boolean); band !== -1; band = queues.findIndex(Boolean)) {
    const bit = queues[band] & -queues[band];
    queues[band] ^= bit;
    const event = indices.get(bit), i = event >> 1, node = state.nodes[i];
    if (event % 2 === 0) rows.push({
      node, status:roll.status[i], premise:PREMISES[roll.support[i]], band:BANDS[bands[i]],
      ready:ready[i], moot:moot[i], blockers:blockers[i],
      ref_premises:refs[i].map(label => PREMISES[label]),
    });
    for (const next of graph.outgoing[event]) if (--degrees[next] === 0) enqueue(next);
  }
  return {rows, frontier:rows.filter(row => row.ready && row.node.join === null),
    activeCount:roll.status.filter(status => !TERMINAL.includes(status)).length};
}

const clipped = (value, limit) => [...value].length <= limit ? value : [...value].slice(0, limit - 1).join('') + '…';

export function boardProjection(state, evidence, maxChars = 4000) {
  const evaluated = evaluateBoard(state, evidence);
  const visible = evaluated.rows.filter(row => !row.moot && !TERMINAL.includes(row.status));
  const frontier = new Set(evaluated.frontier.map(row => row.node.id));
  const view = {version:state.version, situation_rev:state.situation_rev, cut_count:state.cut_count,
    editable:state.nodes.map(node => [node.id, node.rev]), situation:clipped(state.situation, 600),
    rows:[], unlisted:visible.length, recent_terminal:[], unlisted_terminal:state.tombstones.length};
  while (JSON.stringify(view).length > maxChars && view.situation) view.situation = view.situation.slice(0, -40).toWellFormed();
  for (const row of visible) {
    const {node, blockers} = row;
    const item = {id:node.id, title:clipped(node.title, 96), parent:node.parent,
      ...(node.group ? {group:node.group} : {}), ...(node.join ? {join:node.join} : {}),
      status:row.status, band:row.band, premise:row.premise, ...(frontier.has(node.id) ? {frontier:true} : {}),
      ...(Object.keys(blockers).length ? {blockers:{...blockers,
        ...(blockers.cue ? {cue:{stop_when:clipped(blockers.cue.stop_when, 80), recheck_when:clipped(blockers.cue.recheck_when, 80)}} : {}),
      }} : {}),
      ...(node.refs.length ? {refs:node.refs.map((ref, index) => ({kind:ref.kind, id:ref.id,
        ...(ref.track ? {track:ref.track} : {}), premise:row.ref_premises[index],
        ...(ref.kind === 'source_id' ? {clickable:false} : {}),
      }))} : {}),
    };
    view.rows.push(item);
    if (JSON.stringify(view).length > maxChars) {
      const {id, parent, status, band, premise, frontier} = item;
      view.rows[view.rows.length - 1] = {id, parent, status, band, premise, ...(frontier ? {frontier} : {})};
    }
    if (JSON.stringify(view).length > maxChars) view.rows.pop();
    else view.unlisted--;
  }
  for (const row of state.tombstones) {
    view.recent_terminal.push({...row, title:clipped(row.title, 60)});
    if (JSON.stringify(view).length > maxChars) view.recent_terminal.pop();
    else view.unlisted_terminal--;
  }
  return view;
}

export function boardSeeds(state, evidence) {
  const {rows, frontier} = evaluateBoard(state, evidence);
  const ids = new Set(rows.filter(row => !TERMINAL.includes(row.status)).flatMap(row => row.node.refs
    .filter(ref => ref.kind !== 'source_id').map(ref => ref.id)));
  const text = [...frontier.map(row => row.node.title), ...rows.filter(row => !row.moot && !TERMINAL.includes(row.status))
    .flatMap(({node}) => node.blocker ? [node.blocker.stop_when, node.blocker.recheck_when] : [])].join(' ');
  return {ids, text};
}

const stored = ({rev, ...fields}) => fields;
const equal = (a, b) => JSON.stringify(sortedKeys(a)) === JSON.stringify(sortedKeys(b));
const parentLinks = nodes => {
  const links = new Map(nodes.map(node => [node.id, []]));
  for (const node of nodes) if (node.parent !== null) links.get(node.parent)?.push(node.id);
  return links;
};
function reconcile(state, previous, {cut = false, authored = false} = {}) {
  const graph = topology(state);
  const roll = rollup(state, graph);
  const old = new Map(previous.nodes.map(node => [node.id, node]));
  const oldChildren = parentLinks(previous.nodes), newChildren = parentLinks(state.nodes);
  const oldTombstones = new Map(previous.tombstones.map(row => [row.id, row]));
  const tombstones = new Map(state.tombstones.map(row => [row.id, row]));
  let changed = previous.nodes.filter(node => !graph.byId.has(node.id)).length;
  for (const [i, node] of state.nodes.entries()) {
    const prior = old.get(node.id);
    const terminal = TERMINAL.includes(roll.status[i]);
    node.terminal_cut = terminal ? node.terminal_cut ?? state.cut_count : null;
    const modified = !prior || !equal(stored(prior), stored(node))
      || !equal(oldChildren.get(node.id), newChildren.get(node.id));
    if (modified) changed++;
    node.rev = prior ? prior.rev + Number(modified) : node.rev;
    if (!terminal) tombstones.delete(node.id);
    else if (node.terminal_cut === state.cut_count || oldTombstones.has(node.id) || tombstones.has(node.id)) {
      tombstones.set(node.id, {id:node.id, rev:node.rev, title:node.title, status:roll.status[i], terminal_cut:node.terminal_cut});
    }
  }
  state.tombstones = [...tombstones.values()]
    .filter(row => state.cut_count - row.terminal_cut < 2)
    .sort((a,b) => b.terminal_cut - a.terminal_cut || byOrdinal(a.id,b.id)).slice(0, 24);
  const situationChanged = state.situation !== previous.situation;
  state.situation_rev = previous.situation_rev + Number(situationChanged);
  state.version = previous.version + Number(cut || situationChanged || changed > 0);
  const normalized = validateWorkingState(state);
  if (authored && normalized.version !== previous.version) {
    if (size(normalized) > WORKING_STATE_AUTHORED_BYTES) fail('board-capacity');
    // Dense after graphs can create many retained edges in the same cut. Verify
    // both imminent compactions while the author's whole batch can still fail atomically.
    if (normalized.nodes.some(node => node.terminal_cut !== null)
        && normalized.cut_count <= Number.MAX_SAFE_INTEGER - 2 && normalized.version <= Number.MAX_SAFE_INTEGER - 2) {
      advanceWorkingStateCut(advanceWorkingStateCut(normalized).state);
    }
  }
  return {state:normalized, changedNodes:changed};
}

export function advanceWorkingStateCut(previous) {
  const state = structuredClone(previous);
  state.cut_count++;
  const graph = topology(state), {status} = rollup(state, graph);
  const expired = new Set();
  for (const event of graph.queue) {
    if (event % 2 === 0) continue;
    const i = event >> 1, node = state.nodes[i];
    if (node.terminal_cut === null || state.cut_count - node.terminal_cut < 2
        || graph.children[i].some(child => !expired.has(state.nodes[child].id))) continue;
    expired.add(node.id);
    const contribution = {id:node.id, status:status[i]};
    if (node.parent !== null) state.nodes[graph.byId.get(node.parent)].retained_children.push(contribution);
    for (const dependent of graph.dependents[i]) {
      const target = state.nodes[dependent];
      target.after = target.after.filter(id => id !== node.id);
      target.retained_after.push(contribution);
    }
  }
  state.nodes = state.nodes.filter(node => !expired.has(node.id));
  return reconcile(state, previous, {cut:true});
}

function mutate(base, ops, baseRevs, evidence, nextId = base.next_id) {
  const state = structuredClone(base);
  const graph = topology(state), {status} = rollup(state, graph);
  const nodes = new Map(state.nodes.map(node => [node.id, node]));
  const original = new Map(base.nodes.map(node => [node.id, node]));
  const aliases = new Map(), touches = new Set(), authored = new Set();
  const touch = id => { if (original.has(id)) touches.add(id); };
  const resolve = (id, retained = []) => {
    if (id === null) return null;
    if (aliases.has(id)) return aliases.get(id);
    if (!original.has(id) && !retained.some(edge => edge.id === id)) fail('board-reference-unknown');
    touch(id);
    return id;
  };
  const refs = (inputs, prior = []) => inputs.map(input => evidence.pin(input,
    prior.find(ref => ref.kind === input.kind && ref.id === input.id)));
  const setAfter = (node, values) => {
    node.after.forEach(touch);
    const requested = values.map(id => resolve(id, node.retained_after));
    if (!unique(requested)) fail();
    node.after = requested.filter(id => nodes.has(id));
    node.retained_after = node.retained_after.filter(edge => requested.includes(edge.id));
  };
  const markTerminal = (node, terminal) => {
    node.status = terminal;
    node.blocker = null;
    node.terminal_cut = state.cut_count;
    touch(node.parent);
  };
  const drop = node => {
    const descendants = [node.id];
    const seen = new Set(descendants);
    for (let at = 0; at < descendants.length; at++) {
      for (const child of nodes.values()) if (child.parent === descendants[at]) {
        if (seen.has(child.id)) fail('board-cycle');
        seen.add(child.id);
        descendants.push(child.id);
      }
    }
    for (const id of descendants) {
      if (id !== node.id && TERMINAL.includes(status[graph.byId.get(id)])) continue;
      if (id !== node.id && authored.has(id)) fail('board-overlapping-operations');
      if (id !== node.id) authored.add(id);
      touch(id);
      markTerminal(nodes.get(id), 'dropped');
      for (const dependent of graph.dependents[graph.byId.get(id)] ?? []) touch(state.nodes[dependent].id);
    }
  };
  state.next_id = nextId;
  for (const edit of ops) {
    if (edit.op === 'add') {
      const {op, temp, parent, after, refs:inputs, ...fields} = edit;
      if (aliases.has(temp)) fail();
      const id = `b${state.next_id++}`;
      const node = {id, rev:1, ...fields, parent:resolve(parent), after:[], refs:refs(inputs),
        retained_after:[], retained_children:[], terminal_cut:null};
      setAfter(node, after);
      aliases.set(temp, id);
      state.nodes.push(node);
      nodes.set(id, node);
      continue;
    }
    const node = nodes.get(edit.id);
    const index = graph.byId.get(edit.id);
    if (!original.has(edit.id) || authored.has(edit.id)) fail('board-overlapping-operations');
    authored.add(edit.id);
    touch(edit.id);
    if (edit.op === 'update') {
      const {after, refs:inputs, forget_children:forget, ...fields} = edit.patch;
      if (has(fields, 'status')) {
        if (fields.status === null && (fields.join ?? node.join) === null) fail();
        if (TERMINAL.includes(status[index])) touch(node.parent);
        node.terminal_cut = null;
      }
      Object.assign(node, fields);
      if (after) setAfter(node, after);
      if (inputs) node.refs = refs(inputs, node.refs);
      if (forget) {
        if (!forget.every(id => node.retained_children.some(edge => edge.id === id))) fail();
        node.retained_children = node.retained_children.filter(edge => !forget.includes(edge.id));
      }
    } else if (edit.op === 'reparent') {
      touch(node.parent);
      node.parent = resolve(edit.parent);
    } else if (edit.op === 're-band') node.band = edit.band;
    else {
      if (TERMINAL.includes(status[index])) fail('board-already-terminal');
      if (edit.op === 'drop') drop(node);
      else {
        if (node.join !== null) fail();
        markTerminal(node, 'done');
      }
    }
  }
  const requiredIds = [...touches].sort(byOrdinal);
  if (!equal(baseRevs.map(({id}) => id), requiredIds)) fail('board-stale', 'base_revs_footprint');
  if (baseRevs.some(({id, rev}) => original.get(id).rev !== rev)) fail('board-stale');
  return {state, touches, authored};
}

export function applyReflectionBatch(current, base, batch, evidence) {
  if (!shape(defs.reflection_batch, batch)) {
    // Identical revision rows also violate the schema's uniqueItems.
    const revisions = batch?.base_revs;
    if (Array.isArray(revisions) && revisions.length <= defs.base_revs.maxItems
        && revisions.every(row => shape(defs.base_revs.items, row))
        && !unique(revisions.map(row => row.id))) fail('invalid-board', 'base_revs_footprint');
    fail('invalid-board', 'wire_shape');
  }
  if (batch.situation && Buffer.byteLength(batch.situation.text) > SITUATION_MAX_BYTES) fail('invalid-board', 'wire_shape');
  if (size(batch) > WORKING_STATE_MAX_BYTES) fail('invalid-board', 'oversized_output');
  if (batch.base_version !== base.version) fail('board-stale');
  if (!batch.ops.length && batch.base_revs.length) fail('board-stale', 'base_revs_footprint');
  // A cut can erase a dependent that was part of the fork's edit footprint.
  const snapshotEdit = batch.ops.length ? mutate(base, batch.ops, batch.base_revs, evidence) : null;
  const currentNodes = new Map(current.nodes.map(node => [node.id, node]));
  if (batch.base_revs.some(({id, rev}) => currentNodes.get(id)?.rev !== rev)
      || (batch.situation && (batch.situation.base_rev !== current.situation_rev || batch.situation.base_rev !== base.situation_rev))) fail('board-stale');
  if (!batch.ops.length && (batch.situation === null || batch.situation.text === current.situation)) {
    return {state:current, changedNodes:0};
  }
  const {state} = current === base && snapshotEdit ? snapshotEdit : mutate(current, batch.ops, batch.base_revs, evidence);
  if (batch.situation) state.situation = batch.situation.text;
  return reconcile(state, current, {authored:true});
}

export function prepareLifecycleBoard(current, base, board, summary, evidence, reflectionCommits = []) {
  validateWorkingStatePayload('lifecycle', board);
  validateWorkingStatePayload('situation', summary);
  if (Buffer.byteLength(summary) > SITUATION_MAX_BYTES || size(board) > WORKING_STATE_MAX_BYTES) fail();
  if (!base || board.base_version !== base.version) fail('board-stale');
  const edit = board.mode === 'confirm'
    ? {state:{...structuredClone(base), next_id:current.next_id}, authored:[], touches:[]}
    : mutate(base, board.ops, board.base_revs, evidence, current.next_id);
  edit.state.situation = summary;
  const validated = reconcile(edit.state, base, {authored:true}).state;
  if (current.version === base.version) return reconcile(validated, current, {authored:true});

  const byId = nodes => new Map(nodes.map(node => [node.id, node]));
  const baseNodes = byId(base.nodes), currentNodes = byId(current.nodes), edited = byId(validated.nodes);
  const directlyEdited = new Set([...edit.authored, ...validated.nodes.filter(node => !baseNodes.has(node.id)).map(node => node.id)]);
  const merged = structuredClone(current);
  merged.next_id = validated.next_id;
  merged.situation = summary;
  const rows = byId(merged.nodes);
  const touched = new Set(edit.touches);
  for (const id of directlyEdited) {
    const node = structuredClone(edited.get(id));
    if (node.terminal_cut !== null && node.terminal_cut === base.cut_count) node.terminal_cut = current.cut_count;
    if (current.cut_count !== base.cut_count) {
      // Preserve mechanical compaction of surviving endpoints and its retained contributions.
      const observed = currentNodes.get(id);
      if (!observed && baseNodes.has(id)) fail('board-stale');
      if (observed) {
        const oldAfter = new Set(node.after);
        node.after = node.after.filter(target => currentNodes.has(target) || directlyEdited.has(target));
        node.retained_after = [...node.retained_after,
          ...observed.retained_after.filter(edge => oldAfter.has(edge.id) && !node.retained_after.some(prior => prior.id === edge.id))];
        node.retained_children = [...node.retained_children, ...observed.retained_children
          .filter(edge => !baseNodes.get(id).retained_children.some(prior => prior.id === edge.id))];
      }
    }
    rows.set(id, node);
  }
  for (const id of touched) {
    if (directlyEdited.has(id) || !currentNodes.has(id) || current.cut_count !== base.cut_count) continue;
    rows.set(id, structuredClone(baseNodes.get(id)));
  }
  // An unseen reflected child or dependency cannot change the meaning of a displayed structural edit.
  for (const [id, node] of rows) {
    if (baseNodes.has(id) || directlyEdited.has(id)) continue;
    if (touched.has(node.parent) || node.after.some(target => touched.has(target))) rows.delete(id);
  }
  const fit = candidates => reconcile(structuredClone({...merged, nodes:[...candidates.values()],
    tombstones:merged.tombstones.filter(row => candidates.has(row.id) || !currentNodes.has(row.id))}), current, {authored:true});
  try {
    return fit(rows);
  } catch (error) {
    if (!(error instanceof BoardError)) throw error;
    // Restore the validated lifecycle graph, then replay independent reflected components in stored order.
    const safe = byId(advanceToCut(validated, current.cut_count).nodes);
    const background = new Map([...rows].filter(([id, node]) => !touched.has(id) && !directlyEdited.has(id)
      && !equal(baseNodes.get(id), node)));
    const reflectedAt = new Map();
    for (const {version, ids} of reflectionCommits) {
      if (version <= base.version) continue;
      for (const id of ids) if (!reflectedAt.has(id)) reflectedAt.set(id, version);
    }
    const orderedIds = [...background.keys()].sort((a, b) =>
      (reflectedAt.get(a) ?? Infinity) - (reflectedAt.get(b) ?? Infinity) || byOrdinal(a, b));
    const neighbors = new Map([...background.keys()].map(id => [id, new Set()]));
    for (const [id, node] of background) for (const end of [node.parent, ...node.after, baseNodes.get(id)?.parent]) {
      if (!neighbors.has(end)) continue;
      neighbors.get(id).add(end);
      neighbors.get(end).add(id);
    }
    let result = fit(safe);
    const visited = new Set();
    for (const id of orderedIds) {
      if (visited.has(id)) continue;
      const component = [id];
      visited.add(id);
      const candidate = new Map(safe);
      for (let index = 0; index < component.length; index++) {
        const currentId = component[index];
        candidate.set(currentId, background.get(currentId));
        for (const peer of neighbors.get(currentId)) {
          if (visited.has(peer)) continue;
          visited.add(peer);
          component.push(peer);
        }
      }
      try { result = fit(candidate); }
      catch (error) {
        if (!(error instanceof BoardError)) throw error;
        continue;
      }
      for (const key of component) safe.set(key, candidate.get(key));
    }
    return result;
  }
}

function advanceToCut(state, cutCount) {
  while (state.cut_count < cutCount) state = advanceWorkingStateCut(state).state;
  return state;
}

export function reconcilePendingLifecycleBoard(candidate, current) {
  // Age the staged graph through intervening cuts. A reopened node can survive only in the staged graph.
  return reconcile(advanceToCut(candidate, current.cut_count), current);
}
