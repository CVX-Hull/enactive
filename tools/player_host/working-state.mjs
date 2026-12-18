import { createHash } from 'node:crypto';
import { closeSync, constants, fsyncSync, linkSync, lstatSync, mkdirSync, mkdtempSync,
  openSync, readFileSync, readSync, fstatSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { statusOf, transparentReplacement } from './knowledge.mjs';

const defs = JSON.parse(readFileSync(new URL('../../schemas/player-working-state.schema.json', import.meta.url))).$defs;
export const WORKING_STATE_SCHEMA = defs.state.properties.schema.const;
export const WORKING_STATE_MAX_BYTES = 16_384;
export const SITUATION_MAX_BYTES = 1200;
const PREMISES = ['ok', 'uncertain', 'stale'];
const ordinal = id => Number(id.slice(1));
const byOrdinal = (a, b) => ordinal(a.id) - ordinal(b.id);
const compare = (a, b) => a < b ? -1 : a > b ? 1 : 0;
const byRef = (a, b) => compare(a.kind, b.kind) || compare(a.id, b.id);
const size = value => Buffer.byteLength(JSON.stringify(value));
const sha = value => createHash('sha256').update(value).digest('hex');
const plainObject = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const nonblank = text => /[^\p{White_Space}\x1c-\x1f]/u.test(text);
const boundedText = text => nonblank(text) && Buffer.byteLength(text) <= 160;
const boundedAim = text => text == null || Buffer.byteLength(text) <= 320;
const unique = list => new Set(list).size === list.length;
const has = (object, key) => Object.hasOwn(object, key);
const refKey = ref => `${ref.kind}:${ref.id}`;
const fail = (reason = 'invalid-working-state', diagnostic) => { throw new WorkingStateError(reason, diagnostic); };
export class WorkingStateError extends Error {
  constructor(reason, diagnostic) {
    super(reason);
    this.reason = reason;
    this.diagnostic = diagnostic;
  }
}

/** The frozen schema uses this bounded subset of JSON Schema. Keep it as the source of wire field names. */
function shape(rule, value) {
  if (rule.$ref) return shape(defs[rule.$ref.split('/').at(-1)], value);
  if (has(rule, 'const') && value !== rule.const) return false;
  if (rule.enum && !rule.enum.includes(value)) return false;
  if (rule.oneOf && rule.oneOf.filter(part => shape(part, value)).length !== 1) return false;
  if (rule.if) {
    const branch = shape(rule.if, value) ? rule.then : rule.else;
    if (branch && !shape(branch, value)) return false;
  }
  if (rule.type === 'null') return value === null;
  if (rule.type === 'integer') return Number.isSafeInteger(value) && value >= (rule.minimum ?? -Infinity) && value <= (rule.maximum ?? Infinity);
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
  if (rule.required && (!plainObject(value) || !rule.required.every(key => has(value, key)))) return false;
  if (rule.properties) return plainObject(value)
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
  return Object.keys(used).length ? {...root, $defs:used} : root;
}
export function validateWorkingStatePayload(name, value) {
  if (!shape(defs[name], value)) fail();
  return value;
}
export const validIntent = value => shape(defs.intent, value) && nonblank(value);

export const emptyWorkingState = () => ({
  schema:WORKING_STATE_SCHEMA, cut_count:0, active_unchanged_cuts:0, revision:0, next_id:1, aim:null, situation:'',
  items:[], recent_closed:[],
});

export function validateWorkingState(value) {
  validateWorkingStatePayload('state', value);
  const state = schemaOrder(defs.state, value);
  const rows = [...state.items, ...state.recent_closed];
  const active = state.items.filter(item => item.status === 'active').length;
  if (!unique(rows.map(row => row.id)) || rows.some(row => ordinal(row.id) >= state.next_id || !boundedText(row.text))
      || state.cut_count > state.revision || Buffer.byteLength(state.situation) > SITUATION_MAX_BYTES
      || !boundedAim(state.aim) || state.active_unchanged_cuts > state.cut_count
      || (!active && state.active_unchanged_cuts !== 0)
      || state.recent_closed.some((row, index) => index && row.cut_age < state.recent_closed[index - 1].cut_age)
      || active > 1) fail();
  state.items.sort(byOrdinal);
  for (const item of state.items) {
    if ((item.ready_when !== null && !boundedText(item.ready_when))
        || (item.abandon_when != null && !boundedText(item.abandon_when))
        || (item.status === 'parked'
          ? item.ready_when === null || !Number.isSafeInteger(item.parked_at_cut)
            || item.parked_at_cut < 0 || item.parked_at_cut > state.cut_count
          : item.parked_at_cut !== null)
        || !unique(item.refs.map(refKey))) fail();
    item.refs.sort(byRef);
    for (const ref of item.refs) {
      if (!ref.stamp) continue;
      if (!unique(ref.stamp.readings.map(reading => reading.id))) fail();
      ref.stamp.readings.sort((a, b) => compare(a.id, b.id));
    }
  }
  if (size(state) > WORKING_STATE_MAX_BYTES) fail('working-state-capacity');
  return state;
}

export const serializeWorkingState = state => JSON.stringify(validateWorkingState(state));
export const workingStateSha256 = state => sha(serializeWorkingState(state));

export function serializeWorkingStateCommit(commit) {
  validateWorkingStatePayload('commit', commit);
  if (commit.ordinal !== commit.state.revision || commit.state_sha256 !== workingStateSha256(commit.state)) fail();
  const bytes = JSON.stringify(schemaOrder(defs.commit, commit));
  if (Buffer.byteLength(bytes) > WORKING_STATE_MAX_BYTES + 4096) fail('working-state-capacity');
  return bytes;
}
const commitPath = (directory, ordinal) => join(directory, `v${ordinal}.json`);

function syncDirectory(directory) {
  const fd = openSync(directory, constants.O_RDONLY | constants.O_DIRECTORY | constants.O_NOFOLLOW);
  try { fsyncSync(fd); } finally { closeSync(fd); }
}

/** Publish a complete immutable commit and sync its directory before returning its pointer. */
export function persistWorkingStateCommit(directory, ordinal, bytes) {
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

/** Successors locate their predecessor at the revision of the frozen plan. */
export function readBoardTip(directory, session, state) {
  let bytes;
  let fd;
  try {
    fd = openSync(commitPath(directory, state.revision), constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK);
    if (!fstatSync(fd).isFile()) fail('invalid-board-tip');
    const buffer = Buffer.alloc(WORKING_STATE_MAX_BYTES + 4097);
    let offset = 0;
    while (offset < buffer.length) {
      const read = readSync(fd, buffer, offset, buffer.length - offset);
      if (!read) break;
      offset += read;
    }
    if (offset === buffer.length) fail('invalid-board-tip');
    bytes = buffer.subarray(0, offset);
  } catch (error) {
    if (error.code === 'ENOENT') return null;
    throw error;
  } finally {
    if (fd !== undefined) closeSync(fd);
  }
  syncDirectory(directory);
  const record = JSON.parse(new TextDecoder('utf-8', {fatal:true}).decode(bytes));
  validateWorkingStatePayload('commit', record);
  if (record.session !== session || record.ordinal !== state.revision
      || record.state_sha256 !== workingStateSha256(state)
      || record.state_sha256 !== workingStateSha256(record.state)) fail('invalid-board-tip');
  return {ordinal:record.ordinal, state_sha256:record.state_sha256, commit_sha256:sha(bytes)};
}

export function parseBoardTip(bytes, state) {
  let tip;
  try { tip = JSON.parse(new TextDecoder('utf-8', {fatal:true}).decode(bytes)); }
  catch { fail('invalid-board-tip'); }
  if (!plainObject(tip) || Object.keys(tip).length !== 3
      || !Number.isSafeInteger(tip.ordinal) || tip.ordinal < 1 || tip.ordinal !== state.revision
      || ![tip.commit_sha256, tip.state_sha256].every(value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value))
      || tip.state_sha256 !== workingStateSha256(state)) fail('invalid-board-tip');
  return tip;
}

export function parseWorkingState(bytes) {
  if (bytes.length > WORKING_STATE_MAX_BYTES + 1) fail('working-state-capacity');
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

export function boardEvidence(knowledge, sources = new Set(), provenance = sources) {
  const facts = new Map(knowledge.facts.map(row => [row.id, row]));
  const keys = new Map(), digests = new Map();
  for (const fact of facts.values()) {
    if (!fact.state_key) continue;
    if (!keys.has(fact.state_key)) keys.set(fact.state_key, new Map());
    keys.get(fact.state_key).set(fact.id, fact);
  }
  const digest = fact => {
    if (!digests.has(fact.id)) digests.set(fact.id, valueDigest(fact));
    return digests.get(fact.id);
  };
  const replacement = id => has(knowledge.history.replaced, id) ? knowledge.history.replaced[id] : null;
  const readingsFor = facts => [...facts.values()].sort((a, b) => compare(a.id, b.id));
  const stampReadings = facts => readingsFor(facts).map(fact => ({id:fact.id, digest:digest(fact)}));
  const flags = fact => statusOf(fact).length ? 1 : 0;
  function witness(label, key, summary) {
    return {status:PREMISES[label], witness_key:JSON.stringify(key), witness_summary:summary};
  }
  function factWitness(id) {
    const change = facts.has(id) ? null : replacement(id);
    const endpoints = change?.by ?? [id];
    const label = endpoints.reduce((prior, endpoint) => Math.max(prior, facts.has(endpoint) ? flags(facts.get(endpoint)) : 2),
      change ? PREMISES.indexOf(change.premise) : 0);
    const resolved = [...endpoints].sort().map(endpoint => facts.get(endpoint)).filter(Boolean);
    const descriptions = resolved.map(fact => [fact.id, statusOf(fact), digest(fact)]);
    const summary = descriptions.map(([id, status, hash]) => `${id} ${hash.slice(0, 8)} (${status.join(', ') || 'current'})`).join(', ');
    return witness(label, [change?.premise, descriptions], summary || 'fact unavailable');
  }
  function evaluate(ref) {
    if (ref.kind === 'source_id') {
      const available = sources.has(ref.id);
      return witness(available ? 0 : 2, available, available ? 'source available' : 'source unavailable');
    }
    if (ref.kind === 'fact_id') return factWitness(ref.id);
    const readings = keys.get(ref.id);
    if (!readings?.size) return witness(2, [], 'no adopted readings');
    let label = Math.max(...[...readings.values()].map(flags));
    if (ref.track === 'existence') {
      const ids = [...readings.keys()].sort();
      return witness(label, ids, ids.join(', '));
    }

    label = Math.max(label, Number(readings.size !== ref.stamp.readings.length));
    const matched = new Set();
    for (const reading of ref.stamp.readings) {
      const change = replacement(reading.id);
      const endpoints = readings.has(reading.id) ? [reading.id] : change?.by.filter(id => readings.has(id)) ?? [];
      if (!endpoints.length || change?.premise === 'stale') { label = 2; break; }
      const id = endpoints[0];
      if ((id !== reading.id && !transparentReplacement(change)) || digest(readings.get(id)) !== reading.digest || matched.has(id)) {
        label = Math.max(label, 1);
      } else matched.add(id);
    }
    const current = stampReadings(readings);
    return witness(label, current, current.map(reading => `${reading.id} ${reading.digest.slice(0, 8)}`).join(', '));
  }
  function pin(input, reaffirm = false) {
    if (input.kind === 'source_id' && sources.has(input.id)) return input;
    if (input.kind === 'fact_id') {
      if (facts.has(input.id)) return input;
      const current = replacement(input.id)?.by.filter(id => facts.has(id)) ?? [];
      if (!reaffirm && current.length) return input;
      if (reaffirm && current.length === 1) return {...input, id:current[0]};
    }
    if (input.kind === 'state_key' && keys.has(input.id)) {
      if (input.track === 'existence') return input;
      const readings = keys.get(input.id);
      if (readings.size <= 8) return {...input, stamp:{readings:stampReadings(readings)}};
    }
    const error = new WorkingStateError('working-state-reference-unearned');
    error.ref = {kind:input.kind, id:input.id};
    throw error;
  }
  return {evaluate, pin, hasSourceProvenance: id => provenance.has(id)};
}

export function evaluateWorkingState(state, evidence) {
  return state.items.map(item => {
    const refs = item.refs.map(ref => {
      const {stamp, ...reference} = ref;
      return {item_id:item.id, item_status:item.status, ref:reference,
        ...(evidence?.evaluate(ref) ?? {status:'stale', witness_key:'null', witness_summary:'no adopted evidence'})};
    });
    return {item_id:item.id, item_status:item.status,
      status:PREMISES[Math.max(0, ...refs.map(ref => PREMISES.indexOf(ref.status)))], refs};
  });
}

const evaluationKey = row => `${row.item_id}:${refKey(row.ref)}:${row.ref.track ?? ''}`;
export function diffPremiseEvaluations(previous, next) {
  const priorByRef = new Map(previous.flatMap(item => item.refs).map(row => [evaluationKey(row), row]));
  return next.flatMap(item => item.refs.flatMap(current => {
    const prior = priorByRef.get(evaluationKey(current));
    if (!prior) return [];
    const degraded = PREMISES.indexOf(current.status) > PREMISES.indexOf(prior.status);
    const parkedChanged = item.item_status === 'parked' && current.ref.kind !== 'source_id'
      && (current.status !== prior.status || (current.ref.track === 'value' && current.witness_key !== prior.witness_key));
    const kind = item.item_status === 'active' && degraded ? 'premise-degraded'
      : parkedChanged ? 'parked-recheck' : null;
    if (!kind) return [];
    return [{kind, ...current, previous_status:prior.status, previous_witness_key:prior.witness_key,
      previous_witness_summary:prior.witness_summary}];
  }));
}

export function resumeDegradedNotices(state, evidence) {
  return evaluateWorkingState(state, evidence).flatMap(item => item.refs
    .filter(({ref, status}) => status !== 'ok'
      && !(ref.kind === 'source_id' && evidence?.hasSourceProvenance?.(ref.id)))
    .map(ref => ({kind:'resume-degraded', ...ref})));
}

export function validateUpdatePlanArguments(args) {
  if (!plainObject(args)) fail('invalid-working-state', 'invalid-arguments');
  if (!validIntent(args.intent)) fail('invalid-intent', 'invalid-intent');
  if (typeof args.situation === 'string' && Buffer.byteLength(args.situation) > SITUATION_MAX_BYTES) {
    fail('invalid-working-state', 'situation-too-long');
  }
  if (Array.isArray(args.items)) {
    if (args.items.length > 6) fail('invalid-working-state', 'too-many-items');
    if (args.items.filter(item => item?.status === 'active').length > 1) fail('invalid-working-state', 'too-many-active');
    for (const item of args.items) {
      if (item?.status === 'parked' && (has(item, 'ready_when') || item.id === undefined)
          && (typeof item.ready_when !== 'string' || !nonblank(item.ready_when))) {
        fail('invalid-working-state', 'missing-ready-when');
      }
      for (const text of [item?.text, item?.ready_when, item?.abandon_when]) {
        if (typeof text !== 'string') continue;
        if (!nonblank(text)) fail('invalid-working-state', 'blank-text');
        if (Buffer.byteLength(text) > 160) fail('invalid-working-state', 'text-too-long');
      }
      if (Array.isArray(item?.refs)) {
        if (item.refs.length > 6) fail('invalid-working-state', 'too-many-refs');
        if (!unique(item.refs.filter(plainObject).map(refKey))) fail('invalid-working-state', 'duplicate-ref');
      }
    }
  }
  if (!shape(defs.update_plan_arguments, args)) fail('invalid-working-state', 'invalid-arguments');
  if (!boundedAim(args.aim)) fail('invalid-working-state', 'text-too-long');
  return args;
}

/** Status-sensitive condition carry-over for one `update_plan` row
 * ([17 December 2026 decision](../../docs/decisions/owner-decisions.md#post-1424-architecture-and-no-historical-comparability-constraint-2026-12-17)).
 * An omitted condition is kept only while the row keeps its status. Entering `parked` needs an explicit nonblank
 * `ready_when`; leaving `parked` clears `ready_when` unless one is supplied; and an `active <-> parked` change
 * of a row that carries an `abandon_when` must restate it or clear it with null. New rows default both to null. */
export function transitionConditions(prior, item) {
  const supplied = key => has(item, key);
  const parked = item.status === 'parked';
  let ready_when, abandon_when;
  if (!prior || prior.status === item.status) {
    ready_when = supplied('ready_when') ? item.ready_when : prior?.ready_when ?? null;
    abandon_when = supplied('abandon_when') ? item.abandon_when : prior?.abandon_when ?? null;
  } else {
    if (parked && !supplied('ready_when')) fail('invalid-working-state', 'missing-ready-when');
    ready_when = supplied('ready_when') ? item.ready_when : null;
    if (prior.abandon_when !== null && !supplied('abandon_when')) fail('invalid-working-state', 'missing-abandon-when');
    abandon_when = supplied('abandon_when') ? item.abandon_when : null;
  }
  if (parked && (typeof ready_when !== 'string' || !nonblank(ready_when))) {
    fail('invalid-working-state', 'missing-ready-when');
  }
  return {ready_when, abandon_when};
}

const activeDecisions = (item, accrued) => item.progress.decisions + (item.status === 'active' ? accrued : 0);
const rewritesItem = (prior, item) => item.text !== prior.text || item.status !== prior.status
  || item.ready_when !== prior.ready_when || item.abandon_when !== prior.abandon_when;

export function applyUpdatePlan(current, args, evidence, accruedActiveDecisions = 0) {
  validateUpdatePlanArguments(args);
  const priorById = new Map(current.items.map(item => [item.id, item]));
  const kept = args.items.flatMap(item => item.id === undefined ? [] : [item.id]);
  const closures = args.closed ?? [];
  const classified = [...kept, ...closures.map(row => row.id)];
  if (!unique(classified)) fail('invalid-plan-item-id', 'duplicate-id');
  if (classified.some(id => !priorById.has(id))) fail('invalid-plan-item-id', 'unknown-id');

  const reaffirmed = (args.reaffirm_refs ?? []).map(ref => `${ref.item_id}:${refKey(ref)}`);
  if (!unique(reaffirmed)) fail('invalid-plan-reaffirmation');
  const remaining = new Set(reaffirmed);
  let next_id = current.next_id;
  const items = args.items.map(item => {
    const prior = item.id !== undefined ? priorById.get(item.id) : undefined;
    const {ready_when, abandon_when} = transitionConditions(prior, item);
    const parked = item.status === 'parked';
    const parked_at_cut = parked ? prior?.parked_at_cut ?? current.cut_count : null;
    const id = item.id ?? `p${next_id++}`;
    const priorRefs = new Map((prior?.refs ?? []).map(ref => [refKey(ref), ref]));
    const refs = (item.refs ?? []).map(ref => {
      const prior = priorRefs.get(refKey(ref));
      const retained = prior && prior.track === ref.track;
      const reaffirm = retained && remaining.delete(`${id}:${refKey(ref)}`);
      return retained && !reaffirm ? prior : evidence.pin(ref, reaffirm);
    }).sort(byRef);
    const row = {...item, id, ready_when, abandon_when, parked_at_cut, refs};
    const progress = prior ? {
      decisions:activeDecisions(prior, accruedActiveDecisions),
      rewrites:prior.progress.rewrites + Number(rewritesItem(prior, row)),
      cuts:prior.progress.cuts,
    } : {decisions:0, rewrites:0, cuts:0};
    return {...row, progress};
  });
  if (remaining.size) fail('invalid-plan-reaffirmation');

  const explicit = new Map(closures.map(row => [row.id, row.status]));
  const keptIds = new Set(kept);
  const closed = current.items.filter(item => !keptIds.has(item.id)).map(({id, text}) =>
    ({id, text, closed_as:explicit.get(id) ?? 'omitted', cut_age:0})).sort((a, b) => byOrdinal(b, a));
  const omitted = closed.filter(item => item.closed_as === 'omitted').map(item => item.id);
  const recent_closed = [...closed, ...current.recent_closed].slice(0, 6);
  const priorActive = current.items.find(item => item.status === 'active');
  const active = items.find(item => item.status === 'active');
  // Kept references reuse their persisted objects. Explicit reaffirmation counts even if the stamp is identical.
  const unchanged = active && priorActive?.id === active.id && !rewritesItem(priorActive, active)
    && !args.reaffirm_refs?.some(ref => ref.item_id === active.id)
    && priorActive.refs.length === active.refs.length && active.refs.every((ref, index) => ref === priorActive.refs[index]);
  const active_unchanged_cuts = unchanged ? current.active_unchanged_cuts : 0;
  const aim = has(args, 'aim') ? args.aim : current.aim;
  const state = validateWorkingState({...current, aim, situation:args.situation, active_unchanged_cuts, items, recent_closed,
    next_id, revision:current.revision + 1});
  return {state, omitted, evaluation:evaluateWorkingState(state, evidence)};
}

export function advanceWorkingStateCut(current, accruedActiveDecisions = 0) {
  const recent_closed = current.recent_closed.filter(row => row.cut_age === 0).map(row => ({...row, cut_age:1}));
  const active_unchanged_cuts = current.items.some(item => item.status === 'active') ? current.active_unchanged_cuts + 1 : 0;
  const items = current.items.map(item => ({...item, progress:{...item.progress,
    decisions:activeDecisions(item, accruedActiveDecisions), cuts:item.progress.cuts + 1}}));
  return validateWorkingState({...current, active_unchanged_cuts, items, recent_closed,
    cut_count:current.cut_count + 1, revision:current.revision + 1});
}

export function prepareLifecycleWorkingState(current, summary, accruedActiveDecisions = 0) {
  if (!shape(defs.situation, summary) || Buffer.byteLength(summary) > SITUATION_MAX_BYTES) fail('summary-too-long');
  const items = current.items.map(item => ({...item, progress:{...item.progress,
    decisions:activeDecisions(item, accruedActiveDecisions)}}));
  return validateWorkingState({...current, situation:summary, items, revision:current.revision + 1});
}

export function planProjection(state, evidence, maxChars = Infinity) {
  const evaluation = evaluateWorkingState(state, evidence);
  const view = {revision:state.revision, cut_count:state.cut_count, active_unchanged_cuts:state.active_unchanged_cuts,
    aim:state.aim, situation:state.situation,
    items:state.items.map(({parked_at_cut, ...item}, index) => ({...item,
      progress:{...item.progress},
      ...(item.status === 'parked' ? {parked_cuts:state.cut_count - parked_at_cut} : {}),
      premise:evaluation[index].status,
      refs:evaluation[index].refs.map(({ref, status}) => ({...ref, premise:status,
        ...(ref.kind === 'source_id' ? {clickable:false} : {})}))})),
    recent_closed:state.recent_closed.map(row => ({...row}))};
  if (JSON.stringify(view).length <= maxChars) return view;

  // Preserve each row and closure echo. Fit prose first, then fill the remaining space with references.
  const originalRefs = view.items.map(item => item.refs);
  for (const item of view.items) {
    if (item.refs.length) item.unlisted_refs = item.refs.length;
    item.refs = [];
  }
  const prose = [[view, 'aim'], [view, 'situation'],
    ...view.items.map(item => [item, 'text']),
    ...view.recent_closed.map(row => [row, 'text'])];
  const encodedLength = ([row, field]) => JSON.stringify(row[field]).length;
  const shrinkable = ([row, field]) => typeof row[field] === 'string' && row[field].length > 4;
  const conditions = view.items.flatMap(item => [[item, 'ready_when'], [item, 'abandon_when']]);
  while (JSON.stringify(view).length > maxChars) {
    const candidates = prose.filter(shrinkable);
    const [row, field] = (candidates.length ? candidates : conditions.filter(shrinkable))
      .sort((a, b) => encodedLength(b) - encodedLength(a))[0] ?? [];
    if (!row) break;
    const value = row[field];
    row[field] = value.slice(0, Math.floor(value.length * 0.75)).toWellFormed() + '…';
  }
  for (const [index, item] of view.items.entries()) {
    for (const ref of originalRefs[index]) {
      const remaining = item.unlisted_refs - 1;
      if (remaining) item.unlisted_refs = remaining;
      else delete item.unlisted_refs;
      item.refs.push(ref);
      if (JSON.stringify(view).length > maxChars) {
        item.refs.pop();
        item.unlisted_refs = remaining + 1;
      }
    }
  }
  return view;
}

export function boardSeeds(state) {
  const items = [...state.items.filter(item => item.status === 'active'),
    ...state.items.filter(item => item.status === 'parked')];
  const ids = new Set(items.flatMap(item => item.refs.filter(ref => ref.kind !== 'source_id').map(ref => ref.id)));
  const text = [...items.flatMap(item => item.status === 'parked' ? [item.text, item.ready_when] : [item.text]),
    state.aim].filter(Boolean).join(' ') || state.situation;
  return {ids, text};
}
