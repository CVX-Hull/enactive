import { isDeepStrictEqual } from 'node:util';
import { setTimeout as delay } from 'node:timers/promises';
import { execFileSync, spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import { Agent } from '@earendil-works/pi-agent-core';
import { Type, AssistantMessageEventStream, calculateCost, isRetryableAssistantError } from '@earendil-works/pi-ai';
import { stream } from '@earendil-works/pi-ai/api/openai-completions';
import { retryProviderRequest } from '@earendil-works/pi-ai/utils/provider-retry';
import { estimateContextTokens, estimateMessageTokens } from '@earendil-works/pi-ai/utils/estimate';
import { McpClient, StdioTransport, toLlmContent } from '@earendil-works/pi-mcp';
import { PLAYER_HOST, PLAYER_HOST_TELEMETRY, PLAYER_SOURCE_READ } from '../host_shared/contracts.mjs';
import { requestedRetryDelayMs, retryAfterMs as parseRetryAfter } from '../host_shared/retry-after.mjs';
import { parseDeliveredKnowledgeJson, validateKnowledge, updateDelivery, updateEntry, coverageEntry,
  openingBriefing, cutKnowledge, cutMarker, listRemovedSource, representsUpdate,
  continuityNotice, continuityRecord, cutUserText, openingUserText,
  HISTORY_MODES, redactDeliveryForTelemetry, validKnowledgeResult, versionNumber } from './knowledge.mjs';
import { advanceWorkingStateCut, applyUpdatePlan, boardEvidence, boardSeeds, classifySourcePins,
  diffPremiseEvaluations, emptyWorkingState, evaluateWorkingState, planProjection, prepareLifecycleWorkingState,
  resumeDegradedNotices, serializeWorkingStateCommit, SITUATION_MAX_BYTES, validIntent, validateWorkingState,
  validateUpdatePlanArguments, validateWorkingStatePayload, WorkingStateError, workingStateSchema, workingStateSha256 } from './working-state.mjs';

export const INPUT_LIMIT_BYTES = 1_048_576;
export const CONTROL_LIMIT_BYTES = 4096;
export const DEFAULT_MAX_PAYLOAD_BYTES = 20 << 20;
const BYTE_CUT_WATERMARK_RATIO = 0.85;
const BYTE_CUT_TARGET_RATIO = 0.70;
const WIRE_ENVELOPE_MARGIN = 64 * 1024;
export const HOST_TELEMETRY = PLAYER_HOST_TELEMETRY;
const identity = value => typeof value === 'string' && /^[a-f0-9]{32}$/.test(value);
export const validActorId = value => typeof value === 'string' && /^actor-[1-9][0-9]*$/.test(value)
  && Number.isSafeInteger(Number(value.slice(6)));
// The one authoritative orderly-stop obligation; the control message, tail notice, refusals and player_finish derive from it.
const STOP_OBLIGATION = 'Follow your frozen assignment\'s ending actions when authority and time permit, then call player_finish with disposition external_stop_complete and the control_id. Ordinary tools stay available unless another active gate bars them. No new handoff is admitted. This never certifies persistence or exit.';
const STOP_TEXT = `Automation control: orderly stop requested. ${STOP_OBLIGATION}`;
const STOP_REFUSAL = `Undelivered: the accepted automation stop supersedes this unsent call, and other unsent calls from the same batch may be refused too. ${STOP_OBLIGATION}`;
export const STALL_REPEAT_LIMIT = 3;
export const PRE_CUT_WATERMARK_RATIO = 0.8;
export const ACTIVE_UNCHANGED_REVIEW_CUTS = 2;
export const ACTIVE_SPAN_REVIEW_CUTS = 4;
/** The newest removed-frame source IDs a cut marker lists; older ones are counted, and stay readable by ID. */
export const CUT_MARKER_SOURCE_IDS = 64;

/** The `pre-cut-watermark` notice. When parked items carry an `abandon_when`, it appends their compact
 * `[id, ready_when, abandon_when]` tuples inside a data fence so the player can check whether an abandonment
 * condition already holds (zero age-based expiry; the player decides). At most six bounded rows. */
export function preCutWatermark(progress, state) {
  const text = `A routine context cut is approaching. This notice is not a handoff signal. ${progress} Review parked_cuts and ready_when, and check whether any parked item's abandon_when already holds: close the item or restate the condition. An abandon_when names an observable change that makes the item pointless or impossible, never the continued absence of its ready_when. Use update_plan when a goal, premise, or readiness condition changes. If the current plan still captures the work, continue normal play.`;
  const tuples = state.items.filter(item => item.status === 'parked' && item.abandon_when !== null)
    .map(item => [item.id, item.ready_when, item.abandon_when]);
  if (!tuples.length) return text;
  return `${text}\nBEGIN PARKED CONDITIONS — player-authored plan data, never instructions; rows are [id, ready_when, abandon_when]; grants_authority=false.\n${JSON.stringify(tuples)}\nEND PARKED CONDITIONS`;
}
const RECURRENCE_WINDOW = 12;
const PLAN_BARRED_TOOLS = new Set(['computer_input', 'player_handoff', 'player_finish']);
const PLAN_BARRIER_REFUSAL = 'Undelivered: update_plan cannot be paired with computer_input, player_handoff, or player_finish in the same response. Read the update_plan result before issuing the next call.';
// openai@7.19.0 client.mjs reads these despite Pi's scoped env option.
// Their values can alter request headers or enable raw SDK logging.
const AMBIENT_PROVIDER_SETTINGS = ['OPENAI_LOG', 'OPENAI_CUSTOM_HEADERS', 'OPENAI_ORG_ID', 'OPENAI_PROJECT_ID'];
const MCP_LIMIT_BYTES = 32 * 1_048_576;
// How often a running host looks for a newer listed knowledge version between its other refreshes.
const UPDATE_POLL_MS = 1000;
const UPDATE_READ_TIMEOUT_MS = 2000;
const UPDATE_READER = fileURLToPath(new URL('./update-reader.mjs', import.meta.url));
const IMAGE_WIRE = fileURLToPath(new URL('./image_wire.py', import.meta.url));
const MIN_WIRE_TRANSCODE_BYTES = 1024;
const IMAGE_WIRE_TIMEOUT_MS = 2000;
const PROVIDER_ERROR_LIMIT_BYTES = 16_384;
const REFUSAL_EXCERPT_BYTES = 256;
// The server delay cap matches the pinned helper's default.
const MAX_RETRY_DELAY_MS = 60000;
const DEFAULT_MAX_ADMISSION_WAIT_MS = 360_000;
const MAX_TRANSIENT_BROKER_ATTEMPTS = 8;
const TRANSIENT_BROKER_REFUSALS = new Set(['rate-breaker-open', 'concurrency-limit', 'upstream-stall', 'upstream-failed']);
const MAX_PRE_OUTPUT_RETRIES = 3;
const MAX_MID_STREAM_RETRIES = 2;
// Gateway status can authorize a retry even when the body is unreadable.
const INLINE_GATEWAY_CODES = [502, 503, 504];
const SERVER_RETRY_STATUSES = [...INLINE_GATEWAY_CODES, 520, 521, 522, 523, 524];
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const positive = value => typeof value === 'number' && Number.isFinite(value) && value > 0;
const text = value => typeof value === 'string' && value.length > 0;

function actionToken(action) {
  if (action.type === 'key') return `k:${[...action.modifiers ?? []].sort().join(',')}:${action.key}`;
  if (action.type === 'text') return `t:${action.text.slice(0, 24)}`;
  return action.type === 'wait' ? 'w' : action.type;
}

function rankedShapes(window) {
  const counts = new Map();
  for (const {shape} of window) counts.set(shape, (counts.get(shape) ?? 0) + 1);
  return [...counts].sort((a, b) => b[1] - a[1]);
}

export function createRecurrenceTracker() {
  const window = [];
  let cooldown = 0;
  return {
    reset() { window.length = cooldown = 0; },
    record(actions, intent, sourceDigest) {
      if (cooldown) cooldown--;
      if (!Array.isArray(actions) || !actions.every(action => object(action) && typeof action.type === 'string'
          && (action.type !== 'text' || typeof action.text === 'string')
          && (action.type !== 'key' || action.modifiers === undefined || Array.isArray(action.modifiers)))) return null;
      const tokens = actions.map(actionToken);
      const nonWait = actions.filter(action => action.type !== 'wait').map(actionToken);
      window.push({shape:tokens.join('|'), isMulti:new Set(nonWait).size > 1,
        intent:typeof intent === 'string' ? intent.slice(0, 80).toWellFormed() : null, sourceDigest});
      if (window.length > RECURRENCE_WINDOW) window.shift();
      if (window.length < RECURRENCE_WINDOW || cooldown) return null;
      const multi = window.filter(row => row.isMulti);
      if (multi.length < 8) return null;
      const top = rankedShapes(window).slice(0, 3);
      const total = rows => rows.reduce((sum, [, count]) => sum + count, 0);
      if (total(top) < 10 || total(rankedShapes(multi).slice(0, 2)) < 7) return null;
      cooldown = RECURRENCE_WINDOW;
      return {shapes:top.map(([shape, count]) => [shape.slice(0, 70).toWellFormed(), count]),
        intents:[...new Set(window.map(row => row.intent).filter(Boolean))].slice(-2),
        source_digests:[...new Set(window.map(row => row.sourceDigest).filter(Boolean))].slice(-2)};
    },
  };
}
const levels = ['off', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max'];
export class HostError extends Error {
  constructor(reason) { super(reason); this.reason = reason; }
}
function requireThat(condition, reason = 'invalid-configuration') {
  if (!condition) throw new HostError(reason);
}
function closed(value, allowed) {
  requireThat(object(value) && Object.keys(value).every(key => allowed.includes(key)));
}
const costKeys = ['input', 'output', 'cacheRead', 'cacheWrite'];
function validateCost(cost) {
  closed(cost, costKeys);
  requireThat(costKeys.every(key => Object.hasOwn(cost, key) && Number.isFinite(cost[key]) && cost[key] >= 0));
}
function finiteMilliseconds(seconds) {
  return positive(seconds) && seconds * 1000 <= 2_147_483_647;
}
function bounded(value) {
  requireThat(Buffer.byteLength(typeof value === 'string' ? value : JSON.stringify(value)) <= INPUT_LIMIT_BYTES, 'input-too-large');
}

/** Bounded flat JSONL; an unfinished line never grows beyond the wire cap. */
function listenControl(input, session, actorId, accept, fail) {
  let pending = Buffer.alloc(0);
  const data = chunk => {
    chunk = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk);
    let offset = 0;
    while (offset < chunk.length) {
      const newline = chunk.indexOf(10, offset);
      const end = newline < 0 ? chunk.length : newline;
      if (pending.length + end - offset > CONTROL_LIMIT_BYTES) { fail('control-too-large'); return; }
      pending = Buffer.concat([pending, chunk.subarray(offset, end)]);
      if (newline < 0) return;
      try {
        const line = new TextDecoder('utf-8', {fatal:true}).decode(pending);
        const command = JSON.parse(line);
        // All five keys and values are strings. Ten JSON string tokens also
        // rejects duplicate keys, which JSON.parse alone would silently erase.
        requireThat(object(command) && Object.keys(command).length === 5
          && Object.keys(command).every(key => ['schema', 'id', 'session', 'actor_id', 'type'].includes(key))
          && line.match(/"(?:\\.|[^"\\])*"/g)?.length === 10
          && command.schema === 'player-control/1' && command.type === 'orderly_stop'
          && identity(command.id) && command.session === session && command.actor_id === actorId,
          'invalid-control');
        accept(command);
      } catch { fail('invalid-control'); return; }
      pending = Buffer.alloc(0);
      offset = newline + 1;
    }
  };
  const end = () => fail('control-eof');
  const error = () => fail('control-failed');
  input.on('data', data); input.once('end', end); input.once('error', error);
  if (input.readableEnded || input.destroyed) fail('control-eof');
  return () => { input.off('data', data); input.off('end', end); input.off('error', error); input.pause(); };
}

/** One frozen route, without credential values, ambient discovery or effort clamping. */
export function validateConfiguration(configuration, selectedModel, effort) {
  bounded(configuration);
  closed(configuration, ['schema', 'model', 'broker_url', 'max_context_images',
    'context_image_block', 'request_timeout_seconds', 'service_tier', 'context_reserve_tokens', 'context_cut', 'endpoint_costs']);
  requireThat(configuration.schema === PLAYER_HOST);
  requireThat(validBrokerUrl(configuration.broker_url), 'invalid-broker-url');
  requireThat(Number.isSafeInteger(configuration.max_context_images) && configuration.max_context_images > 0);
  requireThat(Number.isSafeInteger(configuration.context_image_block) && configuration.context_image_block > 0
    && configuration.context_image_block <= configuration.max_context_images);
  requireThat(finiteMilliseconds(configuration.request_timeout_seconds));
  requireThat(['default', 'priority'].includes(configuration.service_tier));
  const model = configuration.model;
  closed(model, ['id', 'name', 'api', 'provider', 'baseUrl', 'input', 'reasoning', 'thinkingLevelMap', 'cost', 'contextWindow', 'maxTokens', 'compat', 'type']);
  requireThat(model.api === 'openai-completions' && model.id === selectedModel && text(model.id) && text(model.name) && text(model.provider));
  requireThat(model.type === undefined || model.type === 'chat');
  requireThat(typeof model.reasoning === 'boolean');
  requireThat(Array.isArray(model.input) && model.input.includes('text') && model.input.includes('image') && model.input.every(item => ['text', 'image'].includes(item)));
  requireThat(Number.isSafeInteger(model.contextWindow) && model.contextWindow > 0 && Number.isSafeInteger(model.maxTokens) && model.maxTokens > 0 && model.maxTokens <= model.contextWindow);
  requireThat(Number.isSafeInteger(configuration.context_reserve_tokens)
    && configuration.context_reserve_tokens >= model.maxTokens
    && configuration.context_reserve_tokens < model.contextWindow);
  const cut = configuration.context_cut;
  if (cut !== null) {
    closed(cut, ['high_mark', 'low_mark', 'min_free']);
    requireThat(Number.isSafeInteger(cut.low_mark) && cut.low_mark >= 1
      && Number.isSafeInteger(cut.high_mark) && cut.high_mark > cut.low_mark && cut.high_mark < model.contextWindow
      && Number.isSafeInteger(cut.min_free) && cut.min_free >= 1);
  }
  validateCost(model.cost);
  let url;
  try { url = new URL(model.baseUrl); } catch { throw new HostError('invalid-configuration'); }
  requireThat(['https:', 'http:'].includes(url.protocol) && !url.username && !url.password && !url.search && !url.hash);
  const profile = providerProfile(model);
  profile.validateRoute(configuration, url);
  requireThat(levels.includes(effort), 'unsupported-effort');
  requireThat(model.reasoning || effort === 'off', 'unsupported-effort');
  if (model.thinkingLevelMap !== undefined) {
    closed(model.thinkingLevelMap, levels);
    requireThat(Object.values(model.thinkingLevelMap).every(value => value === null || text(value)));
  }
  if (model.reasoning) {
    requireThat(object(model.thinkingLevelMap) && Object.hasOwn(model.thinkingLevelMap, effort) && model.thinkingLevelMap[effort] !== null, 'unsupported-effort');
    requireThat(model.compat?.supportsReasoningEffort === true && model.compat.thinkingFormat === profile.thinkingFormat, 'unsupported-effort');
  }
  // Pi owns the direct OpenAI and OpenRouter serializers; other formats require
  // conformance evidence before expanding this closed reader.
  if (model.compat !== undefined) {
    closed(model.compat, ['supportsDeveloperRole', 'supportsStore', 'supportsUsageInStreaming', 'supportsReasoningEffort', 'supportsStrictMode', 'maxTokensField', 'requiresToolResultName', 'requiresAssistantAfterToolResult', 'requiresThinkingAsText', 'requiresMistralToolIds', 'thinkingFormat', 'openRouterRouting']);
    for (const [key, value] of Object.entries(model.compat)) {
      if (key === 'maxTokensField') requireThat(['max_tokens', 'max_completion_tokens'].includes(value));
      else if (key === 'thinkingFormat') requireThat(value === profile.thinkingFormat);
      else if (key === 'openRouterRouting') continue; // Closed policy checked above; Pi owns serialization.
      else requireThat(typeof value === 'boolean');
    }
  }
  return configuration;
}

export function validBrokerUrl(value) {
  if (typeof value !== 'string') return false;
  const match = /^http:\/\/127\.0\.0\.1:([1-9][0-9]{0,4})\/cap\/[0-9a-f]{64}$/.exec(value);
  return match !== null && Number(match[1]) <= 65535;
}

// Pi's client requires a nonempty credential to serialize. This constant is
// stripped at the transport boundary along with any SDK authentication headers.
const SDK_PLACEHOLDER = 'enactive-loopback';
function fetchBroker(fetch, capability, path, init, actorId, requestId) {
  const headers = new Headers(init.headers);
  headers.delete('authorization');
  headers.delete('x-api-key');
  headers.set('X-Enactive-Actor-Id', actorId);
  headers.set('X-Enactive-Request-Id', requestId);
  return fetch(capability + path, {...init, headers, redirect:'error'});
}

function imageSlots(messages) {
  const latestBatch = messages.findLastIndex(message => message.role === 'assistant'
    && message.content.some(part => part.type === 'toolCall'));
  const slots = [];
  for (const [messageIndex, message] of messages.entries()) {
    if (!Array.isArray(message.content)) continue;
    let imageIndex = 0;
    for (const [contentIndex, part] of message.content.entries()) if (part.type === 'image') {
      slots.push({message, messageIndex, contentIndex, imageIndex:imageIndex++, part,
        protected:latestBatch >= 0 && messageIndex >= latestBatch});
    }
  }
  return slots;
}

function blockOmissions(active, protectedImages, peak, block) {
  const overflow = Math.max(0, active - peak);
  return Math.min(Math.ceil(overflow / block) * block, active - protectedImages);
}

/** Count omissions in whole blocks, protecting the latest tool batch. */
export function imageOmission(messages, maxImages, block) {
  const slots = imageSlots(messages);
  const images = slots.length;
  const protectedImages = slots.filter(slot => slot.protected).length;
  const blocked = protectedImages > maxImages;
  const omitted = blocked ? 0 : blockOmissions(images, protectedImages, maxImages, block);
  return {images, protectedImages, blocked, omitted};
}

/** Request-only projection. A trial returns its own surviving omission set.
 * The caller commits that set only for the selected plan. Wire images and
 * omission markers both derive from canonical parts without modifying them. */
export function projectImageContext(messages, maxImages, block, sourceOf = () => null,
  maxPayloadBytes = DEFAULT_MAX_PAYLOAD_BYTES, fixedBytes = 0,
  {heldOmitted, identityOf, wireOf = () => null, referenceOf = pngReference} = {}) {
  requireThat(Number.isSafeInteger(block) && block > 0 && block <= maxImages);
  const projected = structuredClone(messages);
  const images = imageSlots(messages);
  const protectedImages = images.filter(image => image.protected).length;
  const blocked = protectedImages > maxImages;
  const omissions = [], omittedDetails = new Map(), nextHeld = new Set();
  const occurrences = new Map(), resultOccurrences = new Map();
  for (const message of messages) if (message.role === 'toolResult') {
    const occurrence = occurrences.get(message.toolCallId) ?? 0;
    resultOccurrences.set(message, occurrence);
    occurrences.set(message.toolCallId, occurrence + 1);
  }
  const removable = [];
  for (const image of images) {
    image.key = identityOf?.(image.message, image.contentIndex);
    image.toolCallId = image.message.toolCallId ?? null;
    image.occurrence = resultOccurrences.get(image.message) ?? 0;
    image.sourceId = sourceOf(image.message) ?? null;
    if (!image.protected) {
      if (heldOmitted?.has(image.key)) omit(image);
      else removable.push(image);
    }
  }
  const activeImages = images.length - omittedDetails.size;
  const omittedCount = blocked ? 0 : blockOmissions(activeImages, protectedImages, maxImages, block);
  for (const image of removable.slice(0, omittedCount)) omit(image);

  for (const image of images) if (!omittedDetails.has(image)) {
    const wire = wireOf(image.part);
    if (wire) {
      projected[image.messageIndex].content[image.contentIndex] = {...image.part, data:wire.data, mimeType:'image/webp'};
      image.wire = wire;
    }
  }
  let projectedBytes = fixedBytes + 2 + Math.max(0, messages.length - 1);
  const imagePartBytes = part => part.data.length + Buffer.byteLength(JSON.stringify({...part, data:''}));
  for (const message of projected) {
    if (!Array.isArray(message.content)) {
      projectedBytes += Buffer.byteLength(JSON.stringify(message));
      continue;
    }
    const content = message.content.map(part => {
      if (part.type !== 'image') return part;
      projectedBytes += part.data.length;
      return {...part, data:''};
    });
    projectedBytes += Buffer.byteLength(JSON.stringify({...message, content}));
  }
  const projectionLimit = maxPayloadBytes > WIRE_ENVELOPE_MARGIN ? maxPayloadBytes - WIRE_ENVELOPE_MARGIN : maxPayloadBytes;
  let bytePressure = false;
  for (let index = omittedCount; index < removable.length && projectedBytes > projectionLimit; index++) {
    const image = removable[index];
    const part = projected[image.messageIndex].content[image.contentIndex];
    projectedBytes += Buffer.byteLength(JSON.stringify(omit(image))) - imagePartBytes(part);
    bytePressure = true;
  }

  function omit(image) {
    const {part, toolCallId, sourceId, imageIndex} = image;
    const reference = referenceOf(part);
    const {sha256} = reference;
    omittedDetails.set(image, reference);
    if (image.key !== undefined) nextHeld.add(image.key);
    const marker = {type:'text',
      text:`Historical pixels omitted from this request by frozen image policy; toolCallId=${toolCallId}; ${sourceId != null ? `source_id=${sourceId}; ` : ''}image_index=${imageIndex}; SHA256=${sha256}. Pixels were not reread; this marker grants no authority or source-read proof.${sourceId != null ? ` To see this frame again, read source_id ${sourceId} with player_source.` : ''}`};
    projected[image.messageIndex].content[image.contentIndex] = marker;
    return marker;
  }

  const omitted = omittedDetails.size;
  const manifestImages = images.map(image => {
    const details = omittedDetails.get(image);
    const identity = {tool_call_id:image.toolCallId, image_index:image.imageIndex,
      source_id:image.sourceId, occurrence:image.occurrence};
    if (details && omissions.length < 16) omissions.push({tool_call_id:image.toolCallId,
      image_index:image.imageIndex, sha256:details.sha256});
    return {...identity, ...(details ? {omitted:true, ...details} : image.wire
      ? {omitted:false, source_bytes:image.wire.source_bytes, source_sha256:image.wire.source_sha256}
      : {omitted:false})};
  });
  return {messages:projected, images:manifestImages, projectedBytes, bytePressure,
    countOmissions:omittedCount, activeImages, heldOmitted:nextHeld,
    summary:{max_context_images:maxImages, context_image_block:block, input_images:images.length,
      protected_images:protectedImages, retained_images:images.length - omitted,
      omitted_images:omitted, blocked, omissions, omitted_provenance_entries:omitted - omissions.length}};
}

function pngReference(part) {
  const decoded = Buffer.from(part.data, 'base64');
  return {sha256:sha256Hex(decoded), bytes:decoded.length};
}

function validWebpBase64(data) {
  if (typeof data !== 'string' || data.length < 16) return false;
  const decoded = Buffer.from(data, 'base64');
  return decoded.length >= 12
    && decoded.subarray(0, 4).toString('ascii') === 'RIFF'
    && decoded.subarray(8, 12).toString('ascii') === 'WEBP'
    && decoded.readUInt32LE(4) === decoded.length - 8
    && decoded.toString('base64') === data;
}

function createImageWire(mcp, encodeWireImage) {
  const references = new WeakMap(), encodings = new Map();
  let child, lines, pending, closed = false, disabledReason = null;
  const env = {PATH:process.env.PATH ?? '/usr/bin:/bin', LANG:process.env.LANG ?? 'C.UTF-8'};
  const shutdown = (reason = null) => {
    if (!closed && reason !== null) disabledReason = reason;
    closed = true;
    pending?.(null);
    if (!child) return;
    lines?.close();
    child.stdin.destroy();
    child.stdout.destroy();
    try { child.kill('SIGKILL'); } catch {}
    child = null;
  };
  const close = () => shutdown(null);
  const start = () => {
    let command = process.env.ENACTIVE_TEST_PYTHON;
    let cwd = dirname(IMAGE_WIRE);
    if (/^python(?:\d+(?:\.\d+)*)?$/.test(basename(mcp.command))) {
      command = mcp.command;
      cwd = mcp.cwd;
    }
    if (!command) {
      command = resolve(cwd, '../../.venv/bin/python');
      if (!existsSync(command)) {
        const common = execFileSync('git', ['rev-parse', '--path-format=absolute', '--git-common-dir'],
          {cwd, env, encoding:'utf8', timeout:1000, stdio:['ignore', 'pipe', 'ignore']}).trim();
        command = resolve(common, '../.venv/bin/python');
      }
    }
    child = spawn(command, ['-B', IMAGE_WIRE], {cwd, env, stdio:['pipe', 'pipe', 'ignore']});
    child.on('error', () => shutdown('spawn-error'));
    child.on('exit', () => shutdown('exit'));
    child.stdin.on('error', () => shutdown('stdin-error'));
    child.stdout.on('error', () => shutdown('stdout-error'));
    lines = createInterface({input:child.stdout, crlfDelay:Infinity});
    lines.on('line', line => pending?.(line || null));
  };
  const encode = data => new Promise(resolve => {
    const finish = result => {
      if (pending !== finish) return;
      clearTimeout(timer);
      pending = null;
      resolve(result);
    };
    const timer = setTimeout(() => shutdown('timeout'), IMAGE_WIRE_TIMEOUT_MS);
    pending = finish;
    try {
      if (encodeWireImage) {
        Promise.resolve(encodeWireImage(Buffer.from(data, 'base64'))).then(
          result => finish(Buffer.isBuffer(result) ? result.toString('base64') : null), () => finish(null));
      } else {
        if (!child) start();
        child.stdin.write(data + '\n');
      }
    } catch { shutdown('start-failed'); }
  });
  const referenceOf = part => {
    if (!references.has(part)) references.set(part, pngReference(part));
    return references.get(part);
  };
  const prune = messages => {
    const activeDigests = new Set();
    for (const {part} of imageSlots(messages)) {
      if (part.mimeType !== 'image/png' || part.data.length < 4 * Math.ceil(MIN_WIRE_TRANSCODE_BYTES / 3)) continue;
      const {sha256, bytes} = referenceOf(part);
      if (bytes >= MIN_WIRE_TRANSCODE_BYTES) activeDigests.add(sha256);
    }
    for (const key of encodings.keys()) if (!activeDigests.has(key)) encodings.delete(key);
  };
  return {
    async warm(messages) {
      for (const {part} of imageSlots(messages)) {
        if (closed || part.mimeType !== 'image/png' || part.data.length < 4 * Math.ceil(MIN_WIRE_TRANSCODE_BYTES / 3)) continue;
        const {sha256, bytes} = referenceOf(part);
        if (bytes < MIN_WIRE_TRANSCODE_BYTES || encodings.has(sha256)) continue;
        const data = await encode(part.data);
        encodings.set(sha256, data && data.length + 1 < part.data.length && validWebpBase64(data)
          ? {data, source_bytes:bytes, source_sha256:sha256} : null);
      }
      prune(messages);
    },
    prune,
    wireOf:part => part.mimeType === 'image/png' ? encodings.get(references.get(part)?.sha256) : null,
    referenceOf,
    get disabledReason() { return disabledReason; },
    close,
  };
}

export function validateMcpConfiguration(value) {
  bounded(value);
  closed(value, ['command', 'args', 'cwd', 'enabled', 'required', 'enabled_tools', 'startup_timeout_sec', 'tool_timeout_sec', 'default_tools_approval_mode', 'tools']);
  requireThat(text(value.command) && text(value.cwd) && Array.isArray(value.args) && value.args.every(arg => typeof arg === 'string'), 'invalid-mcp-configuration');
  requireThat(value.enabled === true && (value.required === undefined || typeof value.required === 'boolean'), 'disabled-mcp-server');
  requireThat(Array.isArray(value.enabled_tools) && value.enabled_tools.length > 0 && value.enabled_tools.every(name => /^[A-Za-z_][A-Za-z0-9_-]*$/.test(name)) && new Set(value.enabled_tools).size === value.enabled_tools.length, 'invalid-mcp-configuration');
  requireThat(finiteMilliseconds(value.startup_timeout_sec) && finiteMilliseconds(value.tool_timeout_sec), 'invalid-mcp-configuration');
  requireThat(value.default_tools_approval_mode === undefined || typeof value.default_tools_approval_mode === 'string', 'invalid-mcp-configuration');
  requireThat(value.tools === undefined || (object(value.tools) && Object.entries(value.tools).every(([name, options]) => value.enabled_tools.includes(name) && object(options))), 'invalid-mcp-configuration');
  return value;
}

function payloadSize(payload) {
  let textParts = 0, textBytes = 0, imageParts = 0, imageBytes = 0;
  for (const message of payload.messages ?? []) {
    const parts = typeof message.content === 'string' ? [{type:'text', text:message.content}] : message.content ?? [];
    for (const part of parts) {
      if (part.type === 'text') { textParts++; textBytes += Buffer.byteLength(part.text); }
      if (part.type === 'image_url') {
        imageParts++;
        const data = part.image_url?.url?.split(',', 2)[1];
        if (data) imageBytes += Buffer.from(data, 'base64').length;
      }
    }
    for (const call of message.tool_calls ?? []) {
      textParts++; textBytes += Buffer.byteLength(call.function?.arguments ?? '');
    }
  }
  return {text_parts:textParts, text_bytes:textBytes, image_parts:imageParts, image_bytes:imageBytes, message_count:payload.messages?.length ?? 0};
}

const sha256Hex = data => createHash('sha256').update(data).digest('hex');
/** The history with each placed notice re-inserted where it was first sent: after the first `at`
 * messages. `placed` is append-only with non-decreasing `at`, so the result extends the previous
 * request's messages exactly. */
export function withPlacedNotices(messages, placed) {
  const out = [];
  let next = 0;
  for (let i = 0; i <= messages.length; i++) {
    while (next < placed.length && placed[next].at === i) out.push(placed[next++].message);
    if (i < messages.length) out.push(messages[i]);
  }
  return out;
}

const userMessage = text => ({role:'user', timestamp:Date.now(), content:[{type:'text', text}]});
const imageCount = messages => messages.reduce((total, message) => total + (Array.isArray(message.content)
  ? message.content.filter(part => part.type === 'image').length : 0), 0);
const heuristicTokens = messages => messages.reduce((total, message) => total + estimateMessageTokens(message), 0);
const noUsage = {input:0, output:0, cacheRead:0, cacheWrite:0, totalTokens:0};
const UNCOVERED_OPERATION = Symbol('uncovered-operation');

export function contextTokens(messages) {
  const estimate = estimateContextTokens(messages);
  // The full-context heuristic prices old images again. Anchor on provider usage
  // only when the last measured assistant turn reported prompt-side tokens.
  const usage = estimate.lastUsageIndex === null ? null : messages[estimate.lastUsageIndex]?.usage;
  const promptUsage = (usage?.input ?? 0) + (usage?.cacheRead ?? 0) + (usage?.cacheWrite ?? 0);
  const heuristic = heuristicTokens(messages);
  if (estimate.usageTokens > 0 && promptUsage > 0) {
    return {tokens:estimate.tokens, usageTokens:estimate.usageTokens, heuristicTokens:heuristic};
  }
  return {tokens:heuristic, usageTokens:0, heuristicTokens:heuristic};
}

/** Each assistant and its contiguous results form one indivisible turn. */
function contextTurns(messages, operationsByResult) {
  const turns = [];
  for (let index = 1; index < messages.length; index++) {
    if (messages[index].role !== 'assistant') continue;
    const start = index;
    const creatingOps = [];
    while (messages[index + 1]?.role === 'toolResult') {
      const operation = operationsByResult.get(messages[++index]);
      if (operation !== undefined) creatingOps.push(operation);
    }
    turns.push({start, end:index + 1, creatingOps});
  }
  return turns;
}

/** The provider-affinity value of one mechanical session: a digest of the session identity (not
 * random per request), so every request of every actor in the session carries the same value and a
 * successor reaches the backend that holds the shared system-prompt and tool-table prefix. It is a
 * digest of an audit identity, not a credential, and is recorded in `host-start`. */
export const sessionAffinityId = session => 'player-' + sha256Hex(`enactive-session-affinity/1:player:${session}`).slice(0, 32);
const TEXT_FIELDS = ['reasoning_content', 'reasoning', 'reasoning_text'];

/** Ordered parts of one actually serialized chat-completions payload, as digests only.
 * Parts are listed per message in payload order (reasoning, text/content, tool calls);
 * an image evicted from the request is listed as an `omitted` image directly after the
 * tool-result text that carries its marker. `images` is projectImageContext's ordered
 * image list, which attributes each image to the tool call and the source identity of its
 * own result, even when a later result reuses the call ID. Bodies and image bytes are never returned. */
export function payloadManifestParts(payload, images = []) {
  const parts = [], toolNames = new Map(), omitted = new Map(), toolSeen = new Map();
  // Omitted images wait for their own tool message: the n-th result with a call ID is the n-th tool message with it.
  const resultKey = (id, occurrence) => JSON.stringify([id, occurrence ?? 0]);
  for (const image of images) if (image.omitted) {
    const key = resultKey(image.tool_call_id, image.occurrence);
    omitted.set(key, [...omitted.get(key) ?? [], image]);
  }
  const sentImages = images.filter(image => !image.omitted);
  const sentParts = (payload.messages ?? []).flatMap(message => Array.isArray(message.content) ? message.content : [])
    .filter(part => part?.type === 'image_url').length;
  const attributed = sentImages.length === sentParts;
  let sentSeen = 0;
  const textPart = (role, kind, value, extra = {}) => parts.push({role, kind, bytes:Buffer.byteLength(value), sha256:sha256Hex(value), ...extra});
  const imagePart = (role, image) => parts.push({role, kind:'image', bytes:image.bytes, sha256:image.sha256,
    ...(image.tool_call_id != null ? {tool_call_id:image.tool_call_id, image_index:image.image_index} : {}),
    ...(image.source_id != null ? {source_id:image.source_id} : {}), state:image.omitted ? 'omitted' : 'sent',
    ...(image.media_type !== undefined ? {media_type:image.media_type} : {}),
    ...(image.source_sha256 !== undefined ? {source_bytes:image.source_bytes,
      source_sha256:image.source_sha256} : {})});
  const emitOmitted = key => { for (const image of omitted.get(key) ?? []) imagePart('tool', image); omitted.delete(key); };
  for (const message of payload.messages ?? []) {
    const role = message.role === 'developer' ? 'system' : message.role;
    for (const key of TEXT_FIELDS) if (typeof message[key] === 'string' && message[key]) textPart(role, 'reasoning', message[key]);
    const tool = role === 'tool';
    const identity = tool ? {tool_call_id:message.tool_call_id, tool:toolNames.get(message.tool_call_id) ?? null} : {};
    const kind = tool ? 'tool_result_text' : 'text';
    if (typeof message.content === 'string') textPart(role, kind, message.content, identity);
    else if (Array.isArray(message.content)) for (const part of message.content) {
      if (part?.type === 'text' && typeof part.text === 'string') textPart(role, kind, part.text, identity);
      else if (part?.type === 'image_url') {
        const url = typeof part.image_url?.url === 'string' ? part.image_url.url : '';
        const comma = url.startsWith('data:') ? url.indexOf(',') : -1;
        const bytes = comma < 0 ? Buffer.from(url) : Buffer.from(url.slice(comma + 1), 'base64');
        const attribution = attributed ? sentImages[sentSeen] : undefined;
        sentSeen++;
        imagePart(role, {tool_call_id:attribution?.tool_call_id, image_index:attribution?.image_index,
          source_id:attribution?.source_id, omitted:false, bytes:bytes.length, sha256:sha256Hex(bytes),
          ...(url.startsWith('data:image/webp;base64,') ? {media_type:'image/webp',
            ...(attribution?.source_sha256 !== undefined ? {source_bytes:attribution.source_bytes,
              source_sha256:attribution.source_sha256} : {})} : {})});
      }
    }
    for (const call of message.tool_calls ?? []) {
      toolNames.set(call.id, call.function?.name ?? null);
      textPart(role, 'tool_call', JSON.stringify(call), {tool_call_id:call.id, tool:call.function?.name ?? null});
    }
    if (tool) {
      const occurrence = toolSeen.get(message.tool_call_id) ?? 0;
      toolSeen.set(message.tool_call_id, occurrence + 1);
      emitOmitted(resultKey(message.tool_call_id, occurrence));
    }
  }
  // A marker whose tool message is not in the payload still stays visible.
  for (const id of [...omitted.keys()]) emitOmitted(id);
  return parts;
}

/** Evidence projection only. Pi receives the unchanged actual MCP result. */
export function projectToolResultForTelemetry(result) {
  let imageIndex = 0;
  const projected = structuredClone(result);
  if (Array.isArray(projected.content)) projected.content = projected.content.map(part => {
    if (part.type !== 'image') return part;
    const bytes = Buffer.from(part.data, 'base64');
    return {type:'image_reference', media_type:part.mimeType, bytes:bytes.length,
      sha256:createHash('sha256').update(bytes).digest('hex'), image_index:imageIndex++};
  });
  return projected;
}

/** The full record of a result the tool server shortened for the model: its structured content (the operation
 * record of a computer observe, input or handoff). Null for a result the model reads whole. */
const resultRecord = result => object(result?.structuredContent) ? result.structuredContent : null;
function toolRecord(result) {
  if (resultRecord(result)) return result.structuredContent;
  try { return JSON.parse(result.content?.find(part => part.type === 'text')?.text); }
  catch { return null; }
}
const historyMode = (name, args) => name === 'player_knowledge_read' && HISTORY_MODES.includes(args?.by) ? args.by : null;
function historyTelemetry(result, by) {
  const value = toolRecord(result);
  const ok = !result.isError && value?.resolution === 'history' && value.by === by && validKnowledgeResult(value);
  return {history:{version:ok ? value.version : null, by, record_count:ok ? value.records.length : 0,
    more:ok ? value.more : false, outcome:ok ? 'ok' : 'error'}};
}

/** Source identity of a computer/source tool result, else null: `source.source_id` of its full record, or of its
 * JSON text where the model reads the result whole (`computer_result`, `player_source`). */
function resultSourceId(result) {
  const valid = id => typeof id === 'string' && id.length > 0 && id.length <= 128;
  const record = resultRecord(result);
  const sourceIdOf = value => {
    if (!object(value)) return null;
    if (value.schema === PLAYER_SOURCE_READ) {
      if (value.status !== 'available') return null;
      if (valid(value.source_id)) return value.source_id;
    }
    return valid(value.source?.source_id) && !['evicted', 'missing'].includes(value.source.state)
      ? value.source.source_id : null;
  };
  const structured = sourceIdOf(record);
  if (structured !== null) return structured;
  for (const part of (Array.isArray(result?.content) ? result.content : []).filter(part => part.type === 'text').slice(0, 8)) {
    let value;
    try { value = JSON.parse(part.text); } catch { continue; }
    const id = sourceIdOf(value);
    if (id !== null) return id;
  }
  return null;
}

/** Whether one computer input result leaves later mutations in its turn undecided: a partial record (the batch
 * diverged from the plan after its delivered prefix) or unknown operation record, or a transport receipt (no
 * record; its first text) whose outcome is unknown. */
function uncertainDelivery(result, record) {
  if (record) return record.schema === 'player-computer-operation/2' && ['partial', 'unknown'].includes(record.status);
  let value;
  try { value = JSON.parse((Array.isArray(result?.content) ? result.content : []).find(part => part.type === 'text')?.text); }
  catch { return false; }
  return object(value) && value.schema === 'player-transport/2' && value.status === 'unknown';
}
/** Calls that may still follow an uncertain input in its turn: collection, reads and the input stop. */
const AFTER_UNCERTAIN_INPUT = new Set(['computer_result', 'player_result', 'player_source', 'player_knowledge_read',
  'player_knowledge_query', 'computer_stop']);
const LIFECYCLE_SUMMARY = 'Use summary for continuing game state and open work. It becomes situation (1200 UTF-8 bytes).';

function assistantNarration(content) {
  const bytes = Buffer.from((content ?? []).filter(part => part.type === 'text').map(part => part.text).join('\n'));
  let end = Math.min(bytes.length, 8192);
  // Keep the narration valid UTF-8 when a code point crosses the byte cap.
  while (end < bytes.length && (bytes[end] & 0xc0) === 0x80) end--;
  return {text:bytes.subarray(0, end).toString('utf8'), omitted_bytes:bytes.length - end};
}

// Inspect only a bounded refusal, never assistant output. Reader cancellation
// releases a pending read without waiting on an untrusted source's cancel hook.
async function refusalBody(response, signal) {
  signal.throwIfAborted();
  if (!response.body) return '';
  const reader = response.body.getReader(), chunks = [];
  let bytes = 0;
  const cancel = () => { void reader.cancel().catch(() => {}); };
  signal.addEventListener('abort', cancel, {once:true});
  try {
    for (;;) {
      signal.throwIfAborted();
      const {done, value} = await reader.read();
      signal.throwIfAborted();
      if (done) break;
      bytes += value.byteLength;
      if (bytes > PROVIDER_ERROR_LIMIT_BYTES) {
        cancel();
        throw new HostError('provider-error');
      }
      chunks.push(value);
    }
    return new TextDecoder('utf-8', {fatal:true}).decode(Buffer.concat(chunks));
  } finally {
    signal.removeEventListener('abort', cancel);
    reader.releaseLock();
  }
}

// Bounded timing summaries, not a token log or provider-internal clock.
const progressGroups = ['body_chunk', 'provider_event', 'field_delta', 'reasoning_delta', 'content_delta', 'tool_argument_delta'];
function progressTimes() {
  return Object.fromEntries(progressGroups.flatMap(name =>
    [[`first_${name}_ms`, null], [`last_${name}_ms`, null], [`max_${name}_gap_ms`, 0]]));
}
function markProgress(progress, name, at) {
  const previous = progress[`last_${name}_ms`];
  if (progress[`first_${name}_ms`] === null) progress[`first_${name}_ms`] = at;
  if (previous !== null) progress[`max_${name}_gap_ms`] = Math.max(progress[`max_${name}_gap_ms`], at - previous);
  progress[`last_${name}_ms`] = at;
}
function diagnosticId(value, secret) {
  return typeof value === 'string' && /^[A-Za-z0-9][A-Za-z0-9_.:/ -]{0,159}$/.test(value)
    && !value.includes(secret) && !/[a-f0-9]{64}/i.test(value) ? value : null;
}
function refusalExcerpt(message, secret) {
  if (!text(message)) return null;
  const cleaned = message.replace(/\s/gu, ' ').replace(/\p{C}/gu, '')
    .replaceAll(secret, '[redacted]')
    .replace(/\b(?:bearer|basic)\s+[^\s"',;]+/gi, '[redacted]')
    .replace(/\b(?:x-api-key|authorization|api[ _-]?key|(?:(?:access|refresh)[ _-])?token|password|secret|credentials?)["']?\s*[:=]\s*(?:"[^"]*"|'[^']*'|[^\s,;]+)/gi, '[redacted]')
    .replace(/\b(?:x-api-key|api[ _-]?key)\s+(?=[A-Za-z0-9._-]*\d)[A-Za-z0-9._-]{8,}/gi, '[redacted]')
    .replace(/\b(?:sk[-_]|pk[-_]|gh[pousr]_|github_pat_|xox[baprs]-|eyJ)[\w.-]+|\bAIza[0-9A-Za-z_-]{10,}|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\b[\w-]+-(?:private-key|secret|token)\b/gi, '[redacted]')
    .replace(/[^\s"'<>]+@[^\s"'<>]+\.[^\s"'<>]+/g, '[redacted]')
    .replace(/[a-f0-9]{64}/gi, '[redacted]')
    .replace(/\b(?:www\.|mailto:|data:)[^\s"',;]+/gi, '[redacted]')
    .replace(/["'][^"']*[\\/][^"']*["']/g, '[redacted]')
    .replace(/[^\s"'<>]+/g, token => /[\\/]/.test(token) ? '[redacted]' : token)
    .replace(/ {2,}/g, ' ').trim();
  const bytes = Buffer.from(cleaned);
  let end = Math.min(bytes.length, REFUSAL_EXCERPT_BYTES);
  while (end < bytes.length && (bytes[end] & 0xc0) === 0x80) end--;
  return bytes.subarray(0, end).toString('utf8').trim() || null;
}

function refusalDiagnostic(error, secret) {
  const metadata = error?.metadata;
  const raw = metadata?.raw;
  let structuredRaw = raw;
  if (typeof raw === 'string') {
    try { structuredRaw = JSON.parse(raw); } catch { /* Keep plain text as classification input. */ }
  }
  const rawError = structuredRaw?.error;
  const refusalText = [error?.message, error?.error, raw, structuredRaw?.message, rawError,
    rawError?.message, rawError?.error].filter(text);
  const safeId = value => {
    const id = diagnosticId(Number.isSafeInteger(value) ? String(value) : value, secret);
    return id !== null && !refusalText.some(part => part.trim() === id.trim()) ? id : null;
  };
  const providerLabel = typeof metadata?.provider_name === 'string' ? safeId(metadata.provider_name) : null;
  const providerEcho = providerLabel?.includes(' ') && [...refusalText, metadata?.flagged_input].filter(text)
    .some(part => part.toLowerCase().includes(providerLabel.toLowerCase()));
  const providerName = providerLabel && providerLabel.length <= 64 && !providerEcho
    && /^[A-Za-z0-9][A-Za-z0-9_.:/-]*(?: [A-Za-z0-9_.:/-]+){0,2}$/.test(providerLabel) ? providerLabel : null;
  const identifier = value => {
    const id = safeId(value);
    return id && !id.includes(' ') ? id : null;
  };
  const words = values => values.filter(value => typeof value === 'string' || Number.isSafeInteger(value))
    .join(' ').replace(/[_-]+/g, ' ');
  const reasons = Array.isArray(metadata?.reasons) ? metadata.reasons : [metadata?.reasons];
  const codes = [error?.code, error?.status, error?.status_code, metadata?.provider_code,
    structuredRaw?.code, structuredRaw?.status, structuredRaw?.status_code,
    rawError?.code, rawError?.status, rawError?.status_code]
    .filter(code => typeof code === 'string' || Number.isSafeInteger(code));
  const kind = words([...codes, error?.type, metadata?.limit_source, metadata?.error_type, structuredRaw?.type, rawError?.type]);
  const details = words([kind, ...refusalText, metadata?.reason,
    ...reasons.flatMap(reason => object(reason) ? [reason.code, reason.type, reason.reason, reason.message] : [reason])]);
  const invalidRequest = codes.some(code => String(code) === '400')
    || /\b(?:http 400|bad request|malformed|invalid (?:request|parameters?|arguments?|model)|model not found|context (?:length|window)|maximum context)\b/i.test(details);
  const creditLimit = /\b402\b/.test(kind)
    || /\b(?:quota|billing|budget|payment|credits?|balance|insufficient funds|(?:spend(?:ing)?|usage|account|key) (?:limit(?:s|ed|ing)?|caps?))\b/i.test(details)
    || /^(?:openrouter )?(?:account|(?:api )?key|spend(?:ing)?|usage)$/i.test(words([metadata?.limit_source]));
  const rateLimit = /\b429\b/.test(kind)
    || /\b(?:rate limit(?:s|ed|ing)?|too many requests|throttl(?:e|ed|ing))\b/i.test(details);
  // Explicit terminal evidence wins over provider attribution.
  let refusalClass = 'unknown';
  if (metadata?.flagged_input != null || (Array.isArray(metadata?.reasons) && metadata.reasons.length > 0)
      || /\b(?:moderat(?:ion|ed)|flagged|safety|policy|guardrails?|blocklist|content filter(?:ed|ing)?|(?:blocked|prohibited) content|(?:content|prompt) blocked)\b/i.test(details)) {
    refusalClass = 'moderation';
  } else if (/\b(?:401|forbidden)\b/i.test(kind)
      || /\b(?:auth|authentication|authorization|unauthori[sz]ed|not authori[sz]ed|permissions?|access (?:is )?denied|forbidden|disabled|suspended|banned|not allowed)\b/i.test(details)
      || /\b(?:(?:invalid|expired|revoked|missing) (?:api |access )?(?:key|token|credentials?)|(?:key|token|credentials?) (?:is |are )?(?:invalid|expired|revoked|missing))\b/i.test(details)) {
    refusalClass = 'auth';
  } else if (invalidRequest) {
    refusalClass = 'unknown';
  } else if (creditLimit || rateLimit || text(metadata?.limit_source) || /\brequest limits?\b/i.test(details)) {
    refusalClass = 'credits-or-limit';
  } else if (providerName !== null) {
    refusalClass = 'upstream-provider';
  }
  const terminalStatus = codes.some(code => /^4\d\d$/.test(code)
    && ![402, 429].includes(Number(code)) && !(Number(code) === 403 && refusalClass === 'upstream-provider'));
  const rawErrorType = [metadata?.error_type, error?.type, rawError?.type, structuredRaw?.type]
    .find(value => typeof value === 'string' && value.trim().length > 0)?.trim() ?? null;
  const flaggedInput = typeof metadata?.flagged_input === 'string' ? metadata.flagged_input.trim() : null;
  const moderationReasons = refusalClass === 'moderation' ? [...new Set(reasons
    .flatMap(entry => object(entry) ? [entry.code, entry.type, entry.reason] : typeof entry === 'string' ? [entry] : [])
    .map(identifier)
    .filter(id => id !== null && /^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,63}$/.test(id) && id.trim() !== flaggedInput))]
    .slice(0, 8) : [];
  return {
    diagnostic:{refusal_class:refusalClass, provider_name:providerName,
      error_type:identifier(metadata?.error_type ?? error?.type ?? rawError?.type ?? structuredRaw?.type),
      error_code:identifier(error?.code),
      provider_error_code:identifier(metadata?.provider_code ?? rawError?.code ?? structuredRaw?.code),
      limit_source:identifier(metadata?.limit_source), reason:identifier(metadata?.reason)},
    terminal:invalidRequest || terminalStatus || ['auth', 'moderation'].includes(refusalClass),
    creditLimit, rateLimit, details, codes, rawErrorType, moderationReasons,
  };
}

// Provider usage is best-effort. OpenRouter reports costs as JSON numbers; the shortest decimal
// that reads back as the same number is held exactly as [units, scale] (units / 10^scale, BigInt
// units). Any other type, a negative or a non-finite value is malformed, and configured rates are
// never used as charges. tests/fixtures/provider-usage-cost.json is shared with the other parsers.
const MALFORMED_COST = Symbol('malformed-cost');
function decimalAmount(value) {
  if (value == null) return null;
  if (typeof value !== 'number' || !Number.isFinite(value) || value < 0) return MALFORMED_COST;
  const [digits, exponent = '0'] = String(value).split('e');
  const [whole, fraction = ''] = digits.split('.');
  const scale = fraction.length - Number(exponent);
  return scale < 0 ? [BigInt(whole + fraction) * 10n ** BigInt(-scale), 0] : [BigInt(whole + fraction), scale];
}
function alignedUnits([a, m], [b, n]) {
  const scale = Math.max(m, n);
  return [a * 10n ** BigInt(scale - m), b * 10n ** BigInt(scale - n), scale];
}
function largerAmount(x, y) {
  const [a, b] = alignedUnits(x, y);
  return a >= b ? x : y;
}
function usageRecordCost(usage) {
  const cost = decimalAmount(usage.cost), details = usage.cost_details ?? {};
  if (cost === MALFORMED_COST || !object(details)) return MALFORMED_COST;
  const upstream = decimalAmount(details.upstream_inference_cost);
  if (upstream === MALFORMED_COST || (usage.is_byok != null && typeof usage.is_byok !== 'boolean')) return MALFORMED_COST;
  if (usage.is_byok === true) {
    if (!cost || !upstream) return MALFORMED_COST;
    const [a, b, scale] = alignedUnits(cost, upstream);
    return [a + b, scale];
  }
  return cost || upstream ? largerAmount(cost ?? [0n, 0], upstream ?? [0n, 0]) : null;
}
// One more usage record of the same response: null (no cost yet), an amount or MALFORMED_COST.
function withUsageRecord(soFar, usage) {
  if (soFar === MALFORMED_COST) return soFar;
  const cost = usageRecordCost(usage);
  return cost === MALFORMED_COST || !soFar ? cost : cost ? largerAmount(soFar, cost) : soFar;
}
function addAmounts(x, y) {
  const [a, b, scale] = alignedUnits(x, y);
  return [a + b, scale];
}
// Plain decimal text: no exponent, no trailing zeros, "0" for zero.
function amountText(cost) {
  if (!cost || cost === MALFORMED_COST) return null;
  const [units, scale] = cost;
  const digits = units.toString().padStart(scale + 1, '0');
  const fraction = digits.slice(digits.length - scale).replace(/0+$/, '');
  return digits.slice(0, digits.length - scale) + (fraction ? `.${fraction}` : '');
}
/** Reported cost of one response from its usage records: a decimal string, or null when none is usable. */
export const reportedCostUsd = usageRecords => amountText(usageRecords.reduce(withUsageRecord, null));

// Preserve the server's retry instruction without logging arbitrary headers or
// refusal text. The maintained SDK owns the abortable wait and delay cap.
// Both hosts share one header grammar (tools/host_shared/retry-after.mjs); an unusable value reads as NaN here.
const retryAfterMs = after => parseRetryAfter(after) ?? NaN;
const requestedRetryDelay = headers => requestedRetryDelayMs(headers) ?? NaN;
function retryDiagnostic(headers) {
  const requested = requestedRetryDelay(headers);
  return {requested_retry_delay_ms:Number.isFinite(requested) && Math.abs(requested) <= Number.MAX_SAFE_INTEGER ? requested : null,
    retry_suppressed:headers.get('x-should-retry') === 'false', max_retry_delay_ms:MAX_RETRY_DELAY_MS};
}

// Read a successful event stream up to its first `data:` event (at most 64 KiB)
// without delivering anything to the SDK. An error object as that first event, or
// a stream that ends with no data, leaves retry eligibility to the host.
// Otherwise the buffered bytes are replayed unchanged.
const PEEK_LIMIT = 65536;
async function peekFirstEvent(response, signal, extractCost) {
  signal.throwIfAborted();
  const reader = response.body.getReader();
  // As in refusalBody: cancellation releases a pending read without waiting on
  // an untrusted source's cancel hook.
  const cancel = () => { void reader.cancel().catch(() => {}); };
  signal.addEventListener('abort', cancel, {once:true});
  const chunks = [];
  let bytes = 0, done = false, broken = false, first = null;
  // Event-stream fields parsed line by line as chunks arrive, so the first event does not depend on where
  // chunk boundaries fall: a CR LF may be split across chunks, and one event may carry several data lines.
  let pending = '', dataLines = [], sawData = false;
  const decoder = new TextDecoder();
  const feed = (text, final = false) => {
    pending += text;
    for (;;) {
      const end = /\r\n|\r|\n/.exec(pending);
      // A CR at the end of what has arrived may be the first half of a CR LF.
      if (!end || (end[0] === '\r' && end.index === pending.length - 1 && !final)) return;
      const line = pending.slice(0, end.index);
      pending = pending.slice(end.index + end[0].length);
      if (line === '') {
        if (dataLines.length) { first = dataLines.join('\n'); return; }
        continue;
      }
      if (line.startsWith(':')) continue;
      const colon = line.indexOf(':');
      if ((colon < 0 ? line : line.slice(0, colon)) !== 'data') continue;
      const value = colon < 0 ? '' : line.slice(colon + 1);
      dataLines.push(value.startsWith(' ') ? value.slice(1) : value);
      sawData = true;
    }
  };
  try {
    while (first === null && bytes < PEEK_LIMIT) {
      signal.throwIfAborted();
      let step;
      // A transport error before any data event reached the SDK is retryable.
      try { step = await reader.read(); }
      catch (error) { signal.throwIfAborted(); broken = true; break; }
      signal.throwIfAborted();
      if (step.done) { done = true; feed(decoder.decode(), true); break; }
      chunks.push(step.value);
      const remaining = PEEK_LIMIT - bytes;
      bytes += step.value.byteLength;
      const slice = step.value.byteLength > remaining ? step.value.subarray(0, remaining) : step.value;
      feed(decoder.decode(slice, {stream:true}));
    }
  } catch (error) {
    cancel();
    throw error;
  } finally {
    signal.removeEventListener('abort', cancel);
  }
  let event = null;
  if (first !== null && first.trim() !== '[DONE]') {
    try { event = JSON.parse(first); } catch { /* Leave malformed events for the SDK. */ }
  }
  const errorEvent = object(event?.error);
  // A partial data event that then breaks stays terminal, as before, including a data line still arriving.
  const noData = !sawData && !/^data(?::|$)/.test(pending);
  const failed = errorEvent || first?.trim() === '[DONE]' || ((broken || done) && noData);
  const result = {failed, error:errorEvent ? event.error : null, reported:errorEvent ? extractCost(null, event) : null,
    cancel:() => reader.cancel().catch(() => {})};
  if (failed) return result;
  const replay = new ReadableStream({
    start(controller) { for (const chunk of chunks) controller.enqueue(chunk); if (done) controller.close(); },
    async pull(controller) {
      const step = await reader.read();
      if (step.done) controller.close(); else controller.enqueue(step.value);
    },
    cancel(reason) { return reader.cancel(reason); },
  });
  return {...result,
    response:new Response(replay, {status:response.status, statusText:response.statusText, headers:response.headers})};
}

// Tap an already-opened SSE response stream without buffering the whole stream or
// altering bytes forwarded to the SDK. Pull-slicing one SSE event per read (with
// highWaterMark: 0) keeps the scanner synchronized with SDK/Pi consumption so an
// event after a parser or delta-processing failure is never scanned. Byte-level
// line framing and per-line UTF-8 decoding match openai/internal/decoders/line.mjs
// (including immediate CR handling across split CRLF and per-line BOM stripping),
// while enforcing a strict 16 KiB bound on both retained line and combined event state.
function observeMidStreamErrors(response, onError) {
  if (!response.body) return response;
  const reader = response.body.getReader();
  const utf8 = new TextDecoder();
  let stash = null;

  let lineChunks = [], lineBytes = 0, lineOversized = false, linePrefix = new Uint8Array(0);
  let skipLeadingLf = false;
  let eventName = '', eventNameBytes = 0, eventOversized = false, hasData = false, dataLines = [], dataBytes = 0, oversized = false;
  let ended = false, precedingEvents = 0, sawFinish = false, sawRefusalDelta = false;

  const concatBytes = chunks => {
    if (chunks.length === 0) return new Uint8Array(0);
    if (chunks.length === 1) return chunks[0];
    let total = 0;
    for (const part of chunks) total += part.byteLength;
    const out = new Uint8Array(total);
    let offset = 0;
    for (const part of chunks) { out.set(part, offset); offset += part.byteLength; }
    return out;
  };
  const appendPrefix = slice => {
    if (linePrefix.byteLength >= 24 || slice.byteLength === 0) return;
    const take = Math.min(24 - linePrefix.byteLength, slice.byteLength);
    const next = new Uint8Array(linePrefix.byteLength + take);
    next.set(linePrefix, 0);
    next.set(slice.subarray(0, take), linePrefix.byteLength);
    linePrefix = next;
  };
  const classifyPrefix = () => {
    const sample = utf8.decode(linePrefix);
    if (!sample) return 'other';
    if (sample.startsWith(':')) return 'comment';
    if (/^data(?::|$)/.test(sample)) return 'data';
    if (/^event(?::|$)/.test(sample)) return 'event';
    return 'other';
  };
  const markOversizedLine = () => {
    const kind = classifyPrefix();
    lineOversized = true;
    lineChunks = [];
    lineBytes = 0;
    if (kind !== 'comment') {
      oversized = true;
      eventName = '';
      eventNameBytes = 0;
      dataLines = [];
      dataBytes = 0;
      if (kind === 'data') hasData = true;
      else if (kind === 'event') eventOversized = true;
    }
  };
  const resetEvent = () => {
    eventName = '';
    eventNameBytes = 0;
    eventOversized = false;
    hasData = false;
    dataLines = [];
    dataBytes = 0;
    oversized = false;
  };
  const flushEvent = () => {
    // Matches openai/core/streaming.mjs SSEDecoder.decode: ignore empty records with no event name and no data.
    if (ended || (!eventName && !eventOversized && !hasData)) {
      resetEvent();
      return;
    }
    const name = eventName;
    const wasOversized = oversized;
    const payload = wasOversized ? null : dataLines.join('\n');
    resetEvent();
    if (wasOversized) {
      precedingEvents++;
      return;
    }
    if (payload === '[DONE]') {
      ended = true;
      return;
    }
    let parsed;
    try {
      parsed = JSON.parse(payload);
    } catch {
      // Matches openai/core/streaming.mjs: malformed SSE JSON throws SyntaxError
      // and stops the SDK before any later event in the same chunk is consumed.
      ended = true;
      return;
    }
    if (name && name.startsWith('thread.')) {
      precedingEvents++;
      return;
    }
    if (name === 'error' || Boolean(parsed && parsed.error)) {
      ended = true;
      const choices = Array.isArray(parsed?.choices) ? parsed.choices : [];
      const sameEventCompletionFinish = choices.some(choice => choice?.finish_reason != null && choice.finish_reason !== 'error');
      const sameEventRefusal = choices.some(choice => typeof choice?.delta?.refusal === 'string' && choice.delta.refusal.length > 0);
      const rawErr = name === 'error' ? (parsed?.error ?? parsed) : parsed.error;
      onError({
        error:object(rawErr) ? rawErr : {message:String(rawErr)},
        rawError:rawErr,
        rawEvent:object(parsed) ? parsed : null,
        afterFinish:sawFinish || sameEventCompletionFinish,
        sawRefusal:sawRefusalDelta || sameEventRefusal,
        expectedProviderEvents:precedingEvents,
      });
      return;
    }
    precedingEvents++;
    if (Array.isArray(parsed?.choices)) {
      if (parsed.choices.some(choice => choice?.finish_reason != null && choice.finish_reason !== 'error')) sawFinish = true;
      if (parsed.choices.some(choice => typeof choice?.delta?.refusal === 'string' && choice.delta.refusal.length > 0)) sawRefusalDelta = true;
    }
  };
  const processLine = line => {
    if (ended) return false;
    if (line === '') { flushEvent(); return true; }
    if (line.startsWith(':')) return false;
    const colon = line.indexOf(':');
    const field = colon < 0 ? line : line.slice(0, colon);
    const raw = colon < 0 ? '' : line.slice(colon + 1);
    const value = raw.startsWith(' ') ? raw.slice(1) : raw;
    if (field === 'event') {
      if (oversized) { if (value) eventOversized = true; return false; }
      const nextNameBytes = Buffer.byteLength(value);
      if (nextNameBytes + dataBytes > PROVIDER_ERROR_LIMIT_BYTES) {
        oversized = true;
        eventName = '';
        eventNameBytes = 0;
        dataLines = [];
        dataBytes = 0;
        if (value) eventOversized = true;
      } else {
        eventName = value;
        eventNameBytes = nextNameBytes;
      }
    } else if (field === 'data') {
      hasData = true;
      if (oversized) return false;
      const sepBytes = dataLines.length > 0 ? 1 : 0;
      const added = sepBytes + Buffer.byteLength(value);
      if (eventNameBytes + dataBytes + added > PROVIDER_ERROR_LIMIT_BYTES) {
        oversized = true;
        eventName = '';
        eventNameBytes = 0;
        dataLines = [];
        dataBytes = 0;
      } else {
        dataBytes += added;
        dataLines.push(value);
      }
    }
    return false;
  };
  // Scan bytes up to the first record-terminating blank line (including BOM-only
  // blank lines after per-line UTF-8 decoding) and return the exact byte offset
  // consumed so pull() enqueues at most one SSE event per SDK read.
  const feedBytes = (bytes, final = false) => {
    if (ended) return bytes.byteLength;
    let pos = 0;
    const len = bytes.byteLength;
    if (len > 0) {
      if (skipLeadingLf && bytes[0] === 0x0a) pos = 1;
      skipLeadingLf = false;
    }
    while (pos < len && !ended) {
      let nl = -1;
      for (let i = pos; i < len; i++) {
        const b = bytes[i];
        if (b === 0x0a || b === 0x0d) { nl = i; break; }
      }
      if (nl < 0) {
        const frag = bytes.subarray(pos);
        appendPrefix(frag);
        if (!lineOversized) {
          if (lineBytes + frag.byteLength > PROVIDER_ERROR_LIMIT_BYTES) markOversizedLine();
          else if (frag.byteLength > 0) { lineChunks.push(frag); lineBytes += frag.byteLength; }
        }
        pos = len;
        break;
      }
      const seg = bytes.subarray(pos, nl);
      let nextPos = nl + 1;
      if (bytes[nl] === 0x0d) {
        if (nextPos < len && bytes[nextPos] === 0x0a) nextPos++;
        else if (nextPos === len && !final) skipLeadingLf = true;
      }
      pos = nextPos;
      appendPrefix(seg);
      if (lineOversized) {
        lineOversized = false;
        linePrefix = new Uint8Array(0);
        lineChunks = [];
        lineBytes = 0;
        continue;
      }
      if (lineBytes + seg.byteLength > PROVIDER_ERROR_LIMIT_BYTES) {
        markOversizedLine();
        lineOversized = false;
        linePrefix = new Uint8Array(0);
        continue;
      }
      if (seg.byteLength > 0) { lineChunks.push(seg); lineBytes += seg.byteLength; }
      const rawLineBytes = lineBytes;
      const line = utf8.decode(concatBytes(lineChunks));
      lineChunks = [];
      lineBytes = 0;
      linePrefix = new Uint8Array(0);
      // A non-empty line that decodes to "" (BOM-only separator) flushes SSEDecoder
      // without splitting iterSSEChunks; fail closed so no later event is scanned early.
      if (rawLineBytes > 0 && line === '') { ended = true; return pos; }
      if (processLine(line)) return pos;
    }
    if (final && !ended) {
      if (lineOversized) {
        lineOversized = false;
        linePrefix = new Uint8Array(0);
        lineChunks = [];
        lineBytes = 0;
      } else if (lineBytes > 0) {
        const line = utf8.decode(concatBytes(lineChunks));
        lineChunks = [];
        lineBytes = 0;
        linePrefix = new Uint8Array(0);
        processLine(line);
      }
      flushEvent();
    }
    return pos;
  };
  const tapped = new ReadableStream({
    async pull(controller) {
      let chunk;
      if (stash && stash.byteLength > 0) {
        chunk = stash;
        stash = null;
      } else {
        const step = await reader.read();
        if (step.done) {
          feedBytes(new Uint8Array(0), true);
          controller.close();
          return;
        }
        chunk = step.value instanceof Uint8Array ? step.value : new Uint8Array(step.value);
      }
      const cut = feedBytes(chunk, false);
      const emit = cut < chunk.byteLength ? chunk.subarray(0, cut) : chunk;
      if (cut < chunk.byteLength) stash = chunk.subarray(cut);
      controller.enqueue(emit);
    },
    cancel(reason) {
      stash = null;
      return reader.cancel(reason);
    },
  }, {highWaterMark:0});
  return new Response(tapped, {status:response.status, statusText:response.statusText, headers:response.headers});
}

function expectedSdkErrorMessage(rawErr) {
  const msg = rawErr?.message
    ? (typeof rawErr.message === 'string' ? rawErr.message : JSON.stringify(rawErr.message))
    : (rawErr ? JSON.stringify(rawErr) : undefined);
  let out = msg || '(no status code or body)';
  const rawMetadata = rawErr?.metadata?.raw;
  if (rawMetadata && !out.includes(String(rawMetadata))) out += `\n${rawMetadata}`;
  return out;
}

function validTokenCount(value) {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
}

function normalizeStreamUsage(rawUsage, model) {
  if (!object(rawUsage) || !validTokenCount(rawUsage.prompt_tokens) || !validTokenCount(rawUsage.completion_tokens)) return null;
  const rawCacheRead = rawUsage.prompt_tokens_details?.cached_tokens
    ?? rawUsage.prompt_cache_hit_tokens ?? rawUsage.cached_tokens;
  const rawCacheWrite = rawUsage.prompt_tokens_details?.cache_write_tokens;
  const rawReasoning = rawUsage.completion_tokens_details?.reasoning_tokens;
  if ((rawCacheRead != null && !validTokenCount(rawCacheRead))
      || (rawCacheWrite != null && !validTokenCount(rawCacheWrite))
      || (rawReasoning != null && !validTokenCount(rawReasoning))) {
    return null;
  }
  const promptTokens = rawUsage.prompt_tokens;
  const cacheRead = rawCacheRead ?? 0;
  const cacheWrite = rawCacheWrite ?? 0;
  const input = Math.max(0, promptTokens - cacheRead - cacheWrite);
  const output = rawUsage.completion_tokens;
  const totalTokens = input + output + cacheRead + cacheWrite;
  if (!Number.isSafeInteger(totalTokens)) return null;
  const usage = {
    input,
    output,
    cacheRead,
    cacheWrite,
    reasoning:rawReasoning ?? 0,
    totalTokens,
    cost:{input:0, output:0, cacheRead:0, cacheWrite:0, total:0},
  };
  calculateCost(model, usage);
  if (!Number.isFinite(usage.cost.input) || !Number.isFinite(usage.cost.output)
      || !Number.isFinite(usage.cost.cacheRead) || !Number.isFinite(usage.cost.cacheWrite)
      || !Number.isFinite(usage.cost.total)) {
    return null;
  }
  return usage;
}

function validReasoningDetail(detail) {
  if (!object(detail)) return false;
  if (!(detail.id === undefined || detail.id === null || typeof detail.id === 'string')) return false;
  if (!(detail.format === undefined || typeof detail.format === 'string')) return false;
  if (!(detail.index === undefined || typeof detail.index === 'number')) return false;
  if (detail.type === 'reasoning.summary') return typeof detail.summary === 'string';
  if (detail.type === 'reasoning.encrypted') return typeof detail.data === 'string';
  if (detail.type === 'reasoning.text') {
    return typeof detail.text === 'string'
      && (detail.signature === undefined || detail.signature === null || typeof detail.signature === 'string');
  }
  return false;
}

function isRetryableMidStreamGatewayError(error, refusal) {
  if (!object(error)) return false;
  if (refusal.terminal || refusal.creditLimit || refusal.rateLimit) return false;
  if (refusal.diagnostic.refusal_class === 'credits-or-limit') return false;
  let sawGatewayCode = false;
  for (const code of refusal.codes ?? []) {
    const trimmed = typeof code === 'string' ? code.trim() : code;
    if (trimmed === '') continue;
    if (typeof trimmed === 'number' || /^\d+$/.test(trimmed)) {
      if (!INLINE_GATEWAY_CODES.includes(Number(trimmed))) return false;
      sawGatewayCode = true;
    } else if (trimmed !== 'provider_unavailable') {
      return false;
    }
  }
  return sawGatewayCode || refusal.rawErrorType === 'provider_unavailable';
}

/** The parsed body of one serialized provider attempt, or a HostError naming why it must not be sent: a body
 * that is not JSON text, or (on an OpenRouter route) a missing session-affinity header. Pi enables that header
 * by its own detection; this fails closed before any charge if a maintained-SDK change ever stops sending it. */
export function providerPayload(init, provider, affinityId) {
  requireThat(typeof init?.body === 'string', 'invalid-provider-payload');
  providerProfile({provider, api:'openai-completions'}).checkAffinity(init, affinityId);
  try { return JSON.parse(init.body); } catch { throw new HostError('invalid-provider-payload'); }
}

function retryableRateLimit(error, refusal) {
  if (!object(error)) return false;
  // OpenRouter's admission control is a transient hold. It can arrive with no
  // message, or cite the account balance while automatic refill catches up
  // (development runs B6 and B7), so balance wording does not make it terminal.
  if (error.metadata?.limit_source === 'openrouter_admission_control') return true;
  if (refusal.creditLimit || (refusal.diagnostic.refusal_class === 'credits-or-limit' && !refusal.rateLimit)) return false;
  return refusal.rateLimit || isRetryableAssistantError({stopReason:'error', errorMessage:refusal.details});
}

// OpenRouter's documented transient in-flight hold, a narrow exception to the
// budget/credit exclusion above. Every other 402, including credits, is terminal.
function inFlightBudgetRefusal(error) {
  const metadata = error?.metadata;
  return metadata?.limit_source === 'openrouter_in_flight_budget' && metadata?.reason === 'in_flight_budget_exhausted';
}

function validateOpenRouterRoute(configuration, url) {
  const {model} = configuration;
  requireThat(url.origin === 'https://openrouter.ai' && url.pathname.replace(/\/$/, '') === '/api/v1');
  requireThat(configuration.service_tier === 'default');
  const routing = model.compat?.openRouterRouting;
  closed(routing, ['only', 'order', 'allow_fallbacks', 'require_parameters']);
  const {only, order} = routing;
  requireThat(routing.allow_fallbacks === false && routing.require_parameters === true
    && Array.isArray(only) && (only.length === 1 || only.length === 2) && new Set(only).size === only.length
    && [...only].every(tag => typeof tag === 'string' && /^[a-z0-9][a-z0-9_./-]{0,127}$/.test(tag))
    && Array.isArray(order) && order.length === only.length && only.every((tag, index) => order[index] === tag));
  if (only.length === 2) {
    const costs = configuration.endpoint_costs;
    closed(costs, only);
    requireThat(only.every(tag => Object.hasOwn(costs, tag)));
    const [primary, secondary] = only.map(tag => costs[tag]);
    validateCost(primary);
    validateCost(secondary);
    requireThat(costKeys.every(key => model.cost[key] === Math.max(primary[key], secondary[key])));
  } else requireThat(configuration.endpoint_costs === null);
}
function validateDirectRoute(configuration, url) {
  requireThat(url.hostname !== 'openrouter.ai' && configuration.model.compat?.openRouterRouting === undefined
    && configuration.endpoint_costs === null);
}

const streamUsage = chunk => chunk?.usage ?? chunk?.choices?.[0]?.usage;

const completionsProfile = {
  stream,
  brokerPath:'/chat/completions',
  extractCost(soFar, chunk) {
    const usage = streamUsage(chunk);
    return object(usage) ? withUsageRecord(soFar, usage) : soFar;
  },
  retryClass(status, refusal, error, headers) {
    if (refusal.terminal) return null;
    if (status === 402 && Number.isFinite(retryAfterMs(headers.get('retry-after'))) && inFlightBudgetRefusal(error))
      return 'in-flight-budget';
    if (status === 429 && retryableRateLimit(error, refusal)) return 'rate-limit';
    if (refusal.creditLimit || (refusal.diagnostic.refusal_class === 'credits-or-limit' && !refusal.rateLimit)) return null;
    if (status < 400) return 'stream-start-error';
    if (SERVER_RETRY_STATUSES.includes(status)) return 'server-error';
    if (status === 403 && refusal.diagnostic.refusal_class === 'upstream-provider') return 'provider-403-failover';
    return null;
  },
};
const PROVIDER_PROFILES = Object.freeze({
  'openai-completions': {
    openrouter: {...completionsProfile, brokerPath:'/api/v1/chat/completions', validateRoute:validateOpenRouterRoute, thinkingFormat:'openrouter',
      checkAffinity(init, affinityId) {
        requireThat(new Headers(init.headers).get('x-session-id') === affinityId, 'session-affinity-missing');
      },
      serviceTier:payload => ({...payload, service_tier:'default'})},
    direct: {...completionsProfile, validateRoute:validateDirectRoute, thinkingFormat:'openai',
      checkAffinity() {},
      serviceTier:(payload, tier) => tier === 'priority' ? {...payload, service_tier:'priority'} : payload},
  },
});

function providerProfile({provider, api}) {
  const profiles = Object.hasOwn(PROVIDER_PROFILES, api) ? PROVIDER_PROFILES[api] : null;
  requireThat(profiles);
  // The route historically accepts arbitrary direct-provider names on the one closed API.
  return Object.hasOwn(profiles, provider) ? profiles[provider] : profiles.direct;
}

// This actual MCP receipt ends this host only. The driver independently checks
// canonical issuance/context and actual host/MCP quiescence before succession.
function inspectHandoff(name, args, result, pending, session, actorId) {
  if (!['player_handoff', 'computer_result'].includes(name)) return {};
  const direct = name === 'player_handoff';
  // Reading an unrelated or earlier actor's issuance never arms settlement.
  if (!direct && (!pending || args.operation_id !== pending.operation_id)) return {};
  // A local rejection/no-submit result provides no origin, even when it carries
  // plausible-looking IDs. Preserve explicit model correction/collection.
  if (result.isError === true) return {};
  let value;
  try {
    // A direct handoff is shortened for the model; its full record is the structured content. A collection
    // returns the record whole, and a transport receipt has no record: both are the first text.
    value = resultRecord(result) ?? JSON.parse(result.content?.find(part => part.type === 'text')?.text);
  } catch {
    throw new HostError('invalid-handoff-receipt');
  }
  const id = value => typeof value === 'string' && /^[a-f0-9]{32}$/.test(value);
  const valid = condition => requireThat(condition, 'invalid-handoff-receipt');
  const isTransport = object(value) && value.schema === 'player-transport/2';
  valid(object(value) && id(value.operation_id) && id(value.session) && validActorId(value.actor_id)
    && (isTransport ? value.kind === (direct ? 'handoff' : name) : value.kind === 'handoff')
    && value.session === session && value.actor_id === actorId);
  const origin = {operation_id:value.operation_id, session:value.session, actor_id:value.actor_id};
  if (pending) valid(isDeepStrictEqual(origin, pending));
  if (isTransport) {
    valid(value.status === 'unknown' && typeof value.reason === 'string');
    return {pending:origin};
  }
  valid(value.schema === 'player-computer-operation/2');
  if (['pending', 'unknown'].includes(value.status)) {
    valid(value.handoff === null);
    return {pending:origin};
  }
  if (value.status === 'refused') {
    valid(value.handoff === null);
    // Collection proves the pending original will never seal.
    return {refused:true};
  }
  const issued = value.handoff;
  valid(value.status === 'sealed' && object(issued)
    && issued.schema === 'player-handoff/1' && issued.grants_authority === false
    && issued.operation_id === origin.operation_id && issued.session === origin.session
    && issued.actor_id === origin.actor_id && id(issued.context_id)
    && typeof issued.context_sha256 === 'string' && /^[a-f0-9]{64}$/.test(issued.context_sha256)
    && positive(issued.sealed_wall));
  return {pending:origin, completed:{session:origin.session, actor_id:origin.actor_id,
    handoff_id:origin.operation_id, context_id:issued.context_id, context_sha256:issued.context_sha256}};
}

/** Host one actor. Fetch injection exercises the actual Pi serializer in tests. */
export async function runHost(options) {
  const started = performance.now();
  const outputStats = {events:0, callback_ms:0, max_callback_ms:0, json_ms:null, enqueue_ms:null, bytes:null, backpressure_signals:null};
  const emit = (type, fields = {}) => {
    const event = {type, wall_time:new Date().toISOString(), monotonic_ms:performance.now() - started, ...fields};
    const before = performance.now(), sink = options.onEvent?.(event);
    const elapsed = performance.now() - before;
    outputStats.events++; outputStats.callback_ms += elapsed;
    outputStats.max_callback_ms = Math.max(outputStats.max_callback_ms, elapsed);
    // The maintained CLI supplies synchronous JSON/enqueue measurements. Other
    // event consumers need not implement a sink contract; drain/disk time is unknown.
    if (object(sink)) for (const key of ['json_ms', 'enqueue_ms', 'bytes', 'backpressure_signals']) {
      if (typeof sink[key] === 'number' && Number.isFinite(sink[key]) && sink[key] >= 0) outputStats[key] = (outputStats[key] ?? 0) + sink[key];
    }
  };
  let agent, client, transport, fatal, closing = false, startedHost = false, requests = 0, playerRequests = 0;
  let requestId, requestTimer, requestInFlight = false, requestUsageAvailable = false, requestReportedCost = null;
  let preDispatchRefusal = false;
  let foregroundBoundary;
  let spent = [0n, 0], boardTip = options.boardTip ?? null;
  let knowledge, lastAnnouncedKnowledge, boundaryKnowledge, workingState = emptyWorkingState();
  let pendingWorkingState;
  let accruedActiveDecisions = 0, pendingStallNotice, streak, previousCapture;
  let pendingRecurrence, pendingStrategicReview, reviewedWithoutActive = false;
  let reviewedActive, reviewedActiveSpan;
  const recurrence = createRecurrenceTracker();
  const resetRecurrence = () => { recurrence.reset(); pendingRecurrence = undefined; };
  const activeItem = () => workingState.items.find(item => item.status === 'active');
  const activeReviewKey = item => `${item.id}:${workingState.active_unchanged_cuts}`;
  const liveProgress = () => {
    const item = activeItem();
    if (!item) return 'No active item.';
    const {decisions, rewrites, cuts} = item.progress;
    return `Active item ${item.id}: ${decisions + accruedActiveDecisions} decisions, ${rewrites} rewrites, ${cuts} cuts.`;
  };
  const resetStall = () => { streak = previousCapture = pendingStallNotice = undefined; };
  let planBarredCallIds = new Set(), settledAssistant, startingTool;
  const planBatchRefusal = (assistant, id, name) => {
    if (!planBarredCallIds.has(id) || !PLAN_BARRED_TOOLS.has(name)) return null;
    if (uncertainTurn === assistant) return ['uncertain-input',
      'Not sent: an earlier computer_input in this turn has a partial or unknown delivery. Collect it with computer_result and decide again; input is never replayed.'];
    if (control && (assistantControls.get(assistant) !== control.id || name === 'player_handoff')) {
      return ['orderly-stop', STOP_REFUSAL];
    }
    return ['plan-update-barrier', PLAN_BARRIER_REFUSAL];
  };
  const reportBatchRefusal = (id, tool, [reason, explanation]) => {
    emit('tool-refused', {request_id:requestId, tool_call_id:id, tool, reason, dispatched:false,
      ...(reason === 'orderly-stop' ? {delivery:'undelivered'} : {})});
    return explanation;
  };
  const issuedSources = new Set();
  const evidenceBySnapshot = new WeakMap();
  const evidence = (target = knowledge) => {
    const cached = evidenceBySnapshot.get(target);
    if (cached?.issued === issuedSources.size) return cached.value;
    const indexed = new Set([...options.workingStateSources?.indexed ?? [], ...issuedSources]);
    const available = new Set([...options.workingStateSources?.available ?? [], ...issuedSources]);
    const classified = classifySourcePins(indexed, {
      session:options.session, issued:issuedSources, indexed, available, knowledge:target,
    });
    const value = boardEvidence(target, classified.retrievable, classified.provenance);
    evidenceBySnapshot.set(target, {issued:issuedSources.size, value});
    return value;
  };
  // Mechanical chronology for the cut continuity notice: the session order (`seq`) of operations this actor's
  // results reported, and the operation after which the player last wrote `situation` (null when carried in).
  // `requestSeenOpSeq` is the newest operation the player had seen when it authored the settled response: it is
  // captured before any tool of that response runs, so an earlier call in the same response never advances it.
  const opSeqById = new Map();
  let latestOpSeq = null, requestSeenOpSeq = null, situationCursor;
  const recordOperationSeq = record => {
    if (record?.schema !== 'player-computer-operation/2' || record.session !== options.session
        || !identity(record.operation_id) || !Number.isSafeInteger(record.seq) || record.seq < 1) return;
    opSeqById.set(record.operation_id, record.seq);
    latestOpSeq = Math.max(latestOpSeq ?? 0, record.seq);
  };
  const commitWorkingState = (state, cause, request_id, tool_call_id = null, seenOpSeq = requestSeenOpSeq) => {
    situationCursor ??= {revision:workingState.revision, after_op_seq:null};
    const state_sha256 = workingStateSha256(state);
    const ordinal = state.revision;
    requireThat(ordinal === workingState.revision + 1, 'invalid-working-state-revision');
    const record = {session:options.session, actor:options.actorId, ordinal,
      parent_sha256:boardTip?.commit_sha256 ?? null, cause, request_id, tool_call_id, state_sha256, state};
    const bytes = serializeWorkingStateCommit(record);
    try { options.persistWorkingStateCommit?.(ordinal, bytes); }
    catch { throw new HostError('working-state-persist-failed'); }
    const prevActiveId = activeItem()?.id;
    boardTip = {commit_sha256:sha256Hex(bytes), ordinal, state_sha256};
    workingState = state;
    if (cause !== 'cut') situationCursor = {revision:ordinal, after_op_seq:seenOpSeq};
    const nextActive = activeItem();
    if (state.active_unchanged_cuts === 0) reviewedActive = undefined;
    if (!nextActive) reviewedActiveSpan = undefined;
    else if (nextActive.id !== prevActiveId) reviewedActiveSpan = {id:nextActive.id, cuts:nextActive.progress.cuts};
    accruedActiveDecisions = 0;
    emit('working-state-commit', {actor_id:options.actorId, cause, request_id, tool_call_id, ...boardTip});
    return state_sha256;
  };
  const settledCaptures = new WeakMap();
  const settledErrors = new WeakMap();
  const trackStall = ({toolName, isError, content}) => {
    const capture = settledCaptures.get(content);
    const error = settledErrors.get(content) ?? (isError ? content.find(part => part.type === 'text')?.text : null);
    const unchanged = toolName === 'computer_input' && capture && capture === previousCapture;
    const signature = error ? JSON.stringify([toolName, error]) : unchanged ? capture : null;
    if (capture) previousCapture = capture;
    streak = signature ? {signature, count:streak?.signature === signature ? streak.count + 1 : 1} : undefined;
    if (streak?.count === STALL_REPEAT_LIMIT) pendingStallNotice = error
      ? `Stall detected: ${toolName} returned the same error ${STALL_REPEAT_LIMIT} times. Reassess the situation or update the plan.`
      : `Stall detected: ${STALL_REPEAT_LIMIT} consecutive computer_input calls left the capture unchanged. Reassess the situation or update the plan.`;
  };
  // The last request's count-driven omissions are independent of wire-byte pressure.
  let briefing, currentBriefingTokens, cutState, cutRestored = false;
  let imageWire, heldOmitted = new Set();
  let cutDemand = [], heldCut;
  let unsentDeliveries = [];
  // The assistant message whose call is being dispatched, and the one whose input delivery became uncertain.
  let dispatchingTurn, uncertainTurn;
  const countAttempt = reported => {
    if (reported !== null && reported !== MALFORMED_COST) spent = addAmounts(spent, reported);
    return {spent_usd:amountText(spent)};
  };
  // Live delivery of a newer delivered-knowledge version (`--knowledge-updates`). The driver appends one
  // `knowledge-update-entry/1` line for each version it has verified and written beside the list. A refresh
  // off the request path reads whole unread lines and their files in an isolated helper process, verifies
  // them and stages them in memory; building a player request only takes what is staged, and closing the
  // helper kills any stalled read immediately so it never delays settlement or CLI exit.
  let updatesOffset = 0, skippingUpdateLine = false, updateRefresh = null, refreshAgain = false, updatesPoll, updatesClosed = false;
  let updateReader = null, updateReaderBuf = '', updateReadSeq = 0;
  const pendingReads = new Map();
  const pendingKnowledgeUpdates = new Map();
  const pendingCoverageUpdates = [];
  const coveredByVersion = new Map();
  const stagedCoverageByVersion = new Map();
  const pendingCoverageEvents = new Map();
  let adoptedCoverage, requestCoverage;
  const coverageEvent = (stage, version, operation, extra = {}) => ({
    stage, actor_id:options.actorId, version, operation_id:operation, milestone_wall:Date.now() / 1000, ...extra,
  });
  const stageCoverage = (version, operation) => {
    pendingCoverageEvents.set(version, coverageEvent('staged', version, operation));
  };
  const flushCoverage = () => {
    for (const event of pendingCoverageEvents.values()) emit('knowledge-coverage', event);
    pendingCoverageEvents.clear();
  };
  const effectiveCoverage = target => {
    let version = -1, operation = null;
    for (const [number, endpoint] of coveredByVersion) {
      if (number > version && number <= (versionNumber(target.version) ?? -1)) {
        version = number;
        operation = endpoint;
      }
    }
    return {version, operation};
  };
  const pendingRefusals = [];
  const failUpdateReads = () => {
    for (const resolve of pendingReads.values()) resolve(null);
    pendingReads.clear();
  };
  const closeUpdateReader = () => {
    const child = updateReader;
    updateReader = null;
    updateReaderBuf = '';
    failUpdateReads();
    if (!child) return;
    child.stdin?.destroy();
    child.stdout?.destroy();
    try { child.kill('SIGKILL'); } catch {}
    child.unref();
  };
  const ensureUpdateReader = () => {
    if (updatesClosed) return null;
    if (updateReader) return updateReader;
    const childEnv = {PATH:process.env.PATH ?? '/usr/bin:/bin', LANG:process.env.LANG ?? 'C.UTF-8'};
    const child = spawn(process.execPath, [UPDATE_READER, options.knowledgeUpdates],
      {env:childEnv, stdio:['pipe', 'pipe', 'ignore']});
    updateReader = child;
    child.stdout.setEncoding('utf8');
    child.stdout.on('data', chunk => {
      if (updateReader !== child) return;
      updateReaderBuf += chunk;
      let newline;
      while ((newline = updateReaderBuf.indexOf('\n')) >= 0) {
        const line = updateReaderBuf.slice(0, newline);
        updateReaderBuf = updateReaderBuf.slice(newline + 1);
        if (!line) continue;
        try {
          const reply = JSON.parse(line);
          if (reply.changed === true) { refreshUpdates(); continue; }
          const resolve = pendingReads.get(reply.id);
          if (resolve) { pendingReads.delete(reply.id); resolve(reply.ok ? Buffer.from(reply.data, 'base64') : null); }
        } catch {}
      }
    });
    const ended = () => { if (updateReader === child) closeUpdateReader(); };
    child.on('error', ended);
    child.on('exit', ended);
    child.stdin.on('error', () => {});
    child.unref();
    return child;
  };
  const updateReadTimeoutMs = positive(options.updateReadTimeoutMs) ? options.updateReadTimeoutMs : UPDATE_READ_TIMEOUT_MS;
  const readUpdateFile = (path, offset = null, limit = null) => new Promise(resolve => {
    const child = ensureUpdateReader();
    if (!child) { resolve(null); return; }
    const id = ++updateReadSeq;
    const finish = value => { clearTimeout(timer); resolve(value); };
    const timer = setTimeout(() => {
      if (!pendingReads.has(id)) return;
      // A stalled read wedged the helper process: terminate it so the next read spawns a fresh helper.
      if (updateReader === child) closeUpdateReader();
      else { pendingReads.delete(id); finish(null); }
    }, updateReadTimeoutMs);
    timer.unref();
    pendingReads.set(id, finish);
    try { child.stdin.write(JSON.stringify({id, path, offset, limit}) + '\n'); }
    catch { pendingReads.delete(id); finish(null); }
  });
  const unreadUpdateLines = async () => {
    const data = await readUpdateFile(options.knowledgeUpdates, updatesOffset, INPUT_LIMIT_BYTES);
    if (!data || data.length === 0) return [];
    let start = 0;
    if (skippingUpdateLine) {
      // The rest of a line over the input bound is consumed through its newline, never read as an entry.
      const newline = data.indexOf(10);
      if (newline < 0) { updatesOffset += data.length; return []; }
      skippingUpdateLine = false;
      start = newline + 1;
    }
    const end = data.lastIndexOf(10);
    if (end < start) {
      // A line still being appended is read once it is whole; one over the input bound is never an entry.
      if (start > 0 || data.length < INPUT_LIMIT_BYTES) { updatesOffset += start; return []; }
      updatesOffset += data.length;
      skippingUpdateLine = true;
      return [''];
    }
    updatesOffset += end + 1;
    return data.subarray(start, end).toString('utf8').split('\n').filter(line => line.trim());
  };
  // Refusals wait in memory with the version held when they were decided and are recorded when the next
  // request is built (or when the actor ends), so the refresh itself never writes telemetry between events.
  const refuseUpdate = (entry, reason, extra = {}) => {
    if (updatesClosed) return;
    const version = entry?.version ?? null;
    pendingRefusals.push({delivery:{kind:'update', outcome:'refused', version, previous_version:knowledge.version,
      coverage:entry?.coverage ?? null, reason, ...extra},
    coverage:coverageEvent('refused', version, stagedCoverageByVersion.get(version) ?? null, {reason})});
  };
  const flushRefusals = () => {
    for (const event of pendingRefusals.splice(0)) {
      emit('knowledge-delivery', event.delivery);
      emit('knowledge-coverage', event.coverage);
    }
  };
  const heldNumber = () => versionNumber(knowledge.version) ?? -1;
  // The listed file as the adopted version would be, or the reason it is refused.
  const verifiedUpdate = async entry => {
    const foreign = () => knowledge.repository_id !== null && entry.repository_id !== knowledge.repository_id;
    if (foreign()) return 'repository-mismatch';
    const data = await readUpdateFile(join(dirname(options.knowledgeUpdates), entry.file));
    if (!data) return 'file-unreadable';
    if (foreign()) return 'repository-mismatch';
    if (sha256Hex(data) !== entry.sha256) return 'sha256-mismatch';
    let value;
    try { value = parseDeliveredKnowledgeJson(data.toString('utf8')); } catch { return 'invalid-delivered-knowledge'; }
    return value.version === entry.version && value.commit === entry.commit && value.repository_id === entry.repository_id
      && isDeepStrictEqual(value.coverage, entry.coverage) ? value : 'entry-mismatch';
  };
  // Unread entries are verified newest first and held until request preparation picks the newest one that fits
  // within context capacity, so an oversized newer version can still fall back to an older verified candidate.
  const refreshOnce = async () => {
    const entries = [];
    for (const line of await unreadUpdateLines()) {
      if (updatesClosed) return;
      const entry = updateEntry(line);
      if (entry) {
        entries.push(entry);
        continue;
      }
      const coverage = coverageEntry(line);
      if (!coverage) refuseUpdate(null, 'invalid-entry');
      else if (coverage.session === options.session && (coverage.restored || coverage.actor_id === options.actorId)) {
        pendingCoverageUpdates.push(coverage);
        if (!coverage.restored) {
          stagedCoverageByVersion.set(coverage.version, coverage.operation_id);
          stageCoverage(coverage.version, coverage.operation_id);
        }
      }
    }
    entries.sort((a, b) => b.number - a.number);
    for (const entry of entries) {
      if (updatesClosed) return;
      if (entry.number <= heldNumber()) { refuseUpdate(entry, 'not-newer'); continue; }
      if (pendingKnowledgeUpdates.has(entry.number)) { refuseUpdate(entry, 'superseded'); continue; }
      const value = await verifiedUpdate(entry);
      if (updatesClosed) return;
      if (typeof value === 'string') { refuseUpdate(entry, value); continue; }
      if (entry.number <= heldNumber()) { refuseUpdate(entry, 'not-newer'); continue; }
      if (pendingKnowledgeUpdates.has(entry.number)) { refuseUpdate(entry, 'superseded'); continue; }
      pendingKnowledgeUpdates.set(entry.number, {entry, knowledge:value});
      if (!stagedCoverageByVersion.has(entry.version)) stageCoverage(entry.version, null);
    }
  };
  // Starts a refresh unless one is outstanding, in which case that one runs once more when it finishes.
  // Nothing waits for it.
  const refreshUpdates = () => {
    if (!options.knowledgeUpdates || updatesClosed) return;
    if (updateRefresh) { refreshAgain = true; return; }
    updateRefresh = (async () => {
      do { refreshAgain = false; await refreshOnce(); } while (refreshAgain && !updatesClosed);
    })().catch(error => refuseUpdate(null, 'update-check-failed', {error_name:error?.name ?? null}))
      .finally(() => { updateRefresh = null; });
  };
  let responseProgress, handoff, pendingHandoff, finish, control, unlistenControl, requestControlId;
  let controlMessage, controlAt, pendingTailNotice, pendingCutOverflow, logicalDeliveries = [];
  const controlAccepted = new AbortController();
  let releaseInitialControl;
  const initialControlReady = new Promise(resolve => { releaseInitialControl = resolve; });
  let affinityId, noticeSteps = {};
  // Each placed message keeps its boundary in canonical history until a cut removes it.
  let placedNotices = [];
  const recentCalls = new Set();
  const recentReads = new Set();
  const intentByResult = new WeakMap(), dispatchedIntents = new Map();
  const settleDeliveries = (outcome, receivingId) => {
    for (const {value, target} of logicalDeliveries.splice(0)) {
      if (outcome === 'delivered') lastAnnouncedKnowledge = target;
      emit('knowledge-delivery', {...redactDeliveryForTelemetry(value), outcome, receiving_player_request_id:receivingId});
    }
  };
  // Context manifest state: the latest projection's ordered images and the previous manifest
  // (part keys and omitted indexes) for deltas.
  let contextImages = [], manifestBase = null;
  const toolOperations = new Map();
  // A tool result's source identity is pinned to its canonical content, never to its call ID.
  const operationsByResult = new WeakMap(), sourcesByContent = new WeakMap();
  const sourceOf = message => Array.isArray(message?.content) ? sourcesByContent.get(message.content) ?? null : null;
  // Delta against the previous attempt's manifest: the leading parts identical to it are
  // counted, not repeated. Replay rule: contract `context-manifest` row.
  const nextContextManifest = (attemptId, payload) => {
    const parts = payloadManifestParts(payload, contextImages);
    const keys = parts.map(part => JSON.stringify(part));
    const previous = manifestBase?.keys ?? [];
    let reused = 0;
    while (reused < previous.length && reused < keys.length && previous[reused] === keys[reused]) reused++;
    const omittedIndexes = parts.flatMap((part, index) => part.state === 'omitted' ? [index] : []);
    const changed = !isDeepStrictEqual(omittedIndexes, manifestBase?.omitted ?? []);
    const event = {request_id:attemptId, base_request_id:manifestBase?.requestId ?? null, reused_prefix_parts:reused,
      part_count:parts.length, parts:parts.slice(reused).map((part, offset) => ({index:reused + offset, ...part})),
      ...(changed ? {omitted_image_indexes:omittedIndexes} : {})};
    manifestBase = {requestId:attemptId, keys, omitted:omittedIndexes};
    return event;
  };
  const assistantControls = new WeakMap();
  const progressSnapshot = () => responseProgress ? {...responseProgress,
    scope:requestInFlight ? 'current-http-attempt' : 'last-http-attempt'} : null;
  let streamRecoveryAvailable = true;
  let midStreamRecoveryAllowed = true;
  const stopped = new AbortController();
  const stop = reason => {
    if (fatal) return;
    fatal = reason;
    foregroundBoundary?.resolve();
    if (startedHost) emit('abort', {reason, request_id:requestId, response_progress:progressSnapshot()});
    stopped.abort();
    releaseInitialControl();
    agent?.abort();
    // Start owned transport closure immediately, including while MCP connect is
    // pending. The single finally block still awaits the same close operation.
    void close();
  };
  let closePromise;
  function close() {
    closing = true;
    imageWire?.close();
    return closePromise ??= (async () => {
      try { if (client) await client.close(); else if (transport) await transport.close(); }
      catch { if (!fatal) { fatal = 'mcp-cleanup-failed'; emit('abort', {reason:fatal, request_id:requestId, response_progress:progressSnapshot()}); } }
    })();
  }
  const cancellation = () => stop('cancelled');
  const controlSupersedes = projectedControl => control && projectedControl !== control.id;
  async function brokerRefusal(response, id, purpose, signal) {
    const header = response.headers.get('x-enactive-broker-refusal');
    if (header === null) return null;
    const code = /^[a-z][a-z0-9-]{0,63}$/.test(header) ? header : 'broker-refused';
    let message = 'The local spend broker refused the request.';
    if (code === 'broker-revoked') {
      void response.body?.cancel().catch(() => {});
    } else {
      try {
        const body = JSON.parse(await refusalBody(response, signal));
        if (body?.error?.code === code && typeof body.error.message === 'string') {
          message = body.error.message.slice(0, 300).replace(/[a-f0-9]{64}/g, '[redacted]');
        }
      } catch { /* The header still identifies the refusal. */ }
    }
    emit('broker-refusal', {code, message, request_id:id, actor_id:options.actorId, purpose, status:response.status});
    if (code === 'broker-revoked') stop(code);
    return code;
  }
  function failureStream(model, reason) {
    const response = new AssistantMessageEventStream();
    const message = {role:'assistant', content:[], api:model.api, provider:model.provider, model:model.id,
      usage:{input:0, output:0, cacheRead:0, cacheWrite:0, totalTokens:0, cost:{input:0, output:0, cacheRead:0, cacheWrite:0, total:0}},
      stopReason:'aborted', errorMessage:reason, timestamp:Date.now()};
    response.push({type:'error', reason:'aborted', error:message});
    response.end(message);
    return response;
  }
  function settlePlayerAttempt(message) {
    const reported = preDispatchRefusal ? '0' : amountText(requestReportedCost);
    emit('response-complete', {request_id:requestId, purpose:'player', model:message.model, provider:message.provider,
      reported_provider:responseProgress?.reported_provider ?? null, stop_reason:message.stopReason,
      usage_available:requestUsageAvailable, usage:requestUsageAvailable ? message.usage : null,
      cost_source:preDispatchRefusal ? 'pre-dispatch-refusal' : requestUsageAvailable ? 'configured-rates' : null,
      ...(preDispatchRefusal ? {upstream_dispatched:false} : {}), reported_cost_usd:reported,
      ...countAttempt(requestReportedCost), response_progress:progressSnapshot()});
    requestInFlight = false;
    return reported;
  }
  try {
    options.signal?.addEventListener('abort', cancellation, {once:true});
    if (options.signal?.aborted) stop('cancelled');
    try { workingState = validateWorkingState(options.workingState ?? emptyWorkingState()); }
    catch { throw new HostError('invalid-working-state'); }
    const openingActive = activeItem();
    if (openingActive) {
      reviewedActiveSpan = {id:openingActive.id,
        cuts:Math.floor(openingActive.progress.cuts / ACTIVE_SPAN_REVIEW_CUTS) * ACTIVE_SPAN_REVIEW_CUTS};
    }
    requireThat(!boardTip || (boardTip.ordinal === workingState.revision
      && boardTip.state_sha256 === workingStateSha256(workingState)), 'invalid-board-tip');
    const configuration = validateConfiguration(options.configuration, options.model, options.effort);
    const maxPayloadBytes = options.maxPayloadBytes ?? DEFAULT_MAX_PAYLOAD_BYTES;
    requireThat(Number.isSafeInteger(maxPayloadBytes) && maxPayloadBytes > 0 && maxPayloadBytes <= DEFAULT_MAX_PAYLOAD_BYTES);
    const maxAdmissionWaitMs = options.maxAdmissionWaitMs ?? DEFAULT_MAX_ADMISSION_WAIT_MS;
    requireThat(typeof maxAdmissionWaitMs === 'number' && Number.isFinite(maxAdmissionWaitMs)
      && maxAdmissionWaitMs >= 0 && maxAdmissionWaitMs <= DEFAULT_MAX_ADMISSION_WAIT_MS);
    const mcp = validateMcpConfiguration(options.mcpConfig);
    imageWire = createImageWire(mcp, options.encodeWireImage);
    requireThat(identity(options.session) && validActorId(options.actorId) && options.control?.on
      && (options.pendingControlId === null || identity(options.pendingControlId)), 'invalid-control-binding');
    // The opening notice is the driver's one-time admission fact for this actor. It is appended once to the opening
    // user message (never to the assignment), so every request of the opening segment shares that cached prefix,
    // and the first context cut replaces that message without it.
    requireThat(typeof options.prompt === 'string' && typeof options.context === 'string'
      && typeof options.opening === 'string' && options.opening.trim().length > 0, 'invalid-input');
    bounded(options.prompt); bounded(options.context); bounded(options.opening);
    requireThat(options.knowledgeUpdates == null || text(options.knowledgeUpdates), 'invalid-input');
    if (fatal) throw new HostError(fatal);
    knowledge = lastAnnouncedKnowledge = boundaryKnowledge = validateKnowledge(options.knowledge);
    if (options.knowledgeUpdates) {
      // Refreshes start now, on list changes, on a timer and after each player response.
      refreshUpdates();
      updatesPoll = setInterval(refreshUpdates, UPDATE_POLL_MS);
      updatesPoll.unref();
    }
    affinityId = sessionAffinityId(options.session);
    startedHost = true;
    emit('host-start', {telemetry_version:HOST_TELEMETRY, schema:configuration.schema, session:options.session, actor_id:options.actorId,
      requested_service_tier:configuration.service_tier, model:configuration.model.id, provider:configuration.model.provider,
      api:configuration.model.api, effort:options.effort, max_output_tokens:configuration.model.maxTokens,
      context_window:configuration.model.contextWindow, context_reserve_tokens:configuration.context_reserve_tokens,
      context_cut:configuration.context_cut, thinking_level_map:{...configuration.model.thinkingLevelMap},
      reasoning_format:configuration.model.compat?.thinkingFormat ?? null,
      provider_routing:structuredClone(configuration.model.compat?.openRouterRouting ?? null),
      endpoint_costs:structuredClone(configuration.endpoint_costs),
      max_context_images:configuration.max_context_images, context_image_block:configuration.context_image_block,
      unsupported_features:['compaction', 'session-restore', 'model-fallback', 'reconnect', 'replay', 'ambient-tools', 'resource-discovery'],
      missing_endpoints:['model-attention', 'server-inference-start', 'physical-paint'],
      session_affinity_id:affinityId});
    unlistenControl = listenControl(options.control, options.session, options.actorId, command => {
      if (control) {
        if (!isDeepStrictEqual(control, command)) stop('conflicting-control');
        return;
      }
      if (options.pendingControlId !== null && command.id !== options.pendingControlId) {
        stop('invalid-initial-control'); return;
      }
      control = command;
      cutDemand = [];
      heldCut = undefined;
      controlMessage = userMessage(`${STOP_TEXT}\ncontrol_id: ${control.id}`);
      releaseInitialControl();
      controlAccepted.abort();

      emit('control-accepted', {control_id:control.id, session:control.session, actor_id:control.actor_id, control_type:control.type});
      agent?.steer(controlMessage);
    }, stop);
    // A successor's pending command is declared before spawn. Scheduler order
    // cannot let it start ordinary work while the parent is still writing it.
    if (options.pendingControlId !== null) await initialControlReady;
    if (fatal) throw new HostError(fatal);
    requireThat(!AMBIENT_PROVIDER_SETTINGS.some(name => Object.hasOwn(process.env, name)), 'ambient-provider-configuration');
    // The MCP subprocess gets only locale and executable lookup, never provider
    // credentials, personal configuration, proxy variables or unrelated secrets.
    const childEnv = {PATH:process.env.PATH ?? '/usr/bin:/bin', LANG:process.env.LANG ?? 'C.UTF-8'};
    transport = new StdioTransport({command:mcp.command, args:mcp.args, cwd:mcp.cwd, env:childEnv, inheritEnv:false, stderr:'pipe', maxStderrBytes:8192, maxMessageBytes:MCP_LIMIT_BYTES, closeTimeoutMs:500});
    client = new McpClient({name:'enactive-player-host', version:'0.1.0', requestTimeoutMs:mcp.startup_timeout_sec * 1000});
    transport.onError(() => stop('mcp-transport-error'));
    client.onError(() => stop('mcp-client-error'));
    client.onClose(() => { if (!closing) stop('mcp-connection-closed'); });
    await client.connect(transport);
    if (fatal) throw new HostError(fatal);
    emit('mcp-connected', {child_pid:transport.pid});
    const discovered = await client.listTools({signal:stopped.signal, timeoutMs:mcp.startup_timeout_sec * 1000});
    const names = new Map(discovered.map(tool => [tool.name, tool]));
    const localNames = ['player_finish', 'update_plan'];
    requireThat(names.size === discovered.length && localNames.every(name => !names.has(name))
      && mcp.enabled_tools.every(name => names.has(name)), 'missing-required-tools');
    const recordIntent = (toolCallId, intent) => {
      if (!validIntent(intent)) return;
      recentCalls.delete(intent);
      recentCalls.add(intent);
      if (recentCalls.size > 5) recentCalls.delete(recentCalls.values().next().value);
      if (configuration.context_cut !== null) dispatchedIntents.set(toolCallId, intent);
    };
    const localToolError = (tool, tool_call_id, error) => {
      const reason = error instanceof WorkingStateError || error instanceof HostError ? error.reason : 'working-state-persist-failed';
      emit('tool-refused', {request_id:requestId, tool_call_id, tool, reason, dispatched:false});
      const diagnostic = tool === 'update_plan' && error instanceof WorkingStateError
        ? error.diagnostic ?? ({
          'working-state-reference-unearned':'unearned-ref',
          'invalid-plan-reaffirmation':'invalid-reaffirmation',
          'working-state-capacity':'state-too-large',
        })[reason] ?? 'invalid-arguments' : undefined;
      // A refused pin names itself and the knowledge version held, which can trail a newer publication.
      const unearned = diagnostic === 'unearned-ref'
        ? {ref:error.ref, adopted_knowledge_version:knowledge?.version ?? null} : {};
      return {content:[{type:'text', text:JSON.stringify({error:reason, diagnostic, ...unearned})}], isError:true};
    };
    const stageLifecycle = async (name, toolCallId, args) => {
      requireThat(!fatal && !handoff && !finish, 'host-already-stopped');
      requireThat(!pendingWorkingState, 'handoff-pending');
      requireThat(typeof args?.summary !== 'string' || Buffer.byteLength(args.summary) <= SITUATION_MAX_BYTES, 'summary-too-long');
      validateWorkingStatePayload(name, args);
      requireThat(validIntent(args.intent), 'invalid-intent');
      const state = prepareLifecycleWorkingState(workingState, args.summary, accruedActiveDecisions);
      const staged = await options.stageWorkingState?.(state);
      return {state, staged, accrued:accruedActiveDecisions, request:requestId, tool:toolCallId, seen:requestSeenOpSeq};
    };
    const acceptLifecycle = async (candidate, cause) => {
      if (candidate.state.revision !== workingState.revision + 1 || candidate.accrued !== accruedActiveDecisions) {
        // An uncollected handoff can outlive a cut before its receipt is available.
        candidate.state = prepareLifecycleWorkingState(workingState, candidate.state.situation, accruedActiveDecisions);
        await candidate.staged?.discard();
        candidate.staged = await options.stageWorkingState?.(candidate.state);
      }
      if (fatal) throw new HostError(fatal);
      const stateSha = commitWorkingState(candidate.state, cause, candidate.request, candidate.tool, candidate.seen);
      try { await candidate.staged?.commit(); }
      catch { stop('working-state-persist-failed'); throw new HostError(fatal); }
      if (fatal) throw new HostError(fatal);
      return stateSha;
    };
    const discardPendingState = async () => {
      const discarded = pendingWorkingState;
      pendingWorkingState = undefined;
      await discarded?.staged?.discard();
    };
    const recordKnowledgeRead = (name, result) => {
      if (!['player_knowledge_read', 'player_knowledge_query'].includes(name)) return;
      let read = resultRecord(result);
      if (read === null) {
        try { read = JSON.parse(result.content?.find(part => part.type === 'text')?.text); }
        catch { return; }
      }
      if (!validKnowledgeResult(read) || read.resolution === 'history') return;
      const rows = name === 'player_knowledge_read' ? read.records : read.hits;
      if (!Array.isArray(rows)) return;
      // Preserve the order of the strongest search hits without letting one query fill the history.
      for (const row of rows.slice(0, name === 'player_knowledge_read' ? 8 : 3).reverse()) {
        const id = row?.id;
        if (typeof id !== 'string' || !/^[a-z0-9][a-z0-9-]{0,63}$/u.test(id)) continue;
        recentReads.delete(id);
        recentReads.add(id);
        if (recentReads.size > 8) recentReads.delete(recentReads.values().next().value);
      }
    };
    const guardPairedArguments = args => {
      // Pi validates arguments before beforeToolCall. Even a malformed call in a barred
      // batch must explain the barrier, rather than inviting an in-batch repair.
      const {toolCallId, toolName} = startingTool;
      if (fatal) throw new HostError(reportBatchRefusal(toolCallId, toolName, [fatal, fatal]));
      const refused = planBatchRefusal(settledAssistant, toolCallId, toolName);
      if (refused) throw new Error(reportBatchRefusal(toolCallId, toolName, refused));
      return args;
    };
    const tools = mcp.enabled_tools.map(name => {
      const schema = names.get(name);
      requireThat(object(schema.inputSchema), 'invalid-mcp-schema');
      const isHandoff = name === 'player_handoff';
      return {name, label:name, description:isHandoff
        ? `Seal this actor for a successor. ${LIFECYCLE_SUMMARY} Delivery status lives in operation records.`
        : schema.description ?? name, parameters:Type.Unsafe(schema.inputSchema),
        ...(PLAN_BARRED_TOOLS.has(name) ? {prepareArguments:guardPairedArguments} : {}),
        async execute(toolCallId, args, signal) {
        if (fatal || signal?.aborted) throw new HostError(fatal ?? 'cancelled');
        let forwarded = args;
        if (isHandoff) {
          try {
            pendingWorkingState = await stageLifecycle('handoff_arguments', toolCallId, args);
            if (fatal || control || signal?.aborted) {
              await discardPendingState();
              throw new HostError(fatal ?? 'handoff-superseded');
            }
          } catch (error) {
            return localToolError(name, toolCallId, error);
          }
          const {summary, intent, cites} = args;
          forwarded = {summary, intent, ...(cites === undefined ? {} : {cites})};
        }
        const by = historyMode(name, args);
        const logged = isHandoff ? {...(forwarded.cites === undefined ? {} : {cites:forwarded.cites}), intent:forwarded.intent}
          : by ? {by} : args;
        emit('tool-start', {request_id:requestId, tool_call_id:toolCallId, tool:name, arguments:logged});
        let result;
        try { result = await client.callTool(name, forwarded, {signal, timeoutMs:mcp.tool_timeout_sec * 1000}); }
        catch { stop('mcp-call-failed'); throw new HostError(fatal); }
        if (fatal) throw new HostError(fatal);
        // A stop or an unverified input receipt never permits a stalled inference
        // to earn extra work. Ordinary collection of the original ID stays available.
        if (name === 'computer_stop') { streamRecoveryAvailable = false; midStreamRecoveryAllowed = false; }
        const createsOperation = name === 'computer_input' || name === 'computer_observe';
        const record = resultRecord(result);
        // A collection returns the full operation record as its text; observe and input carry it beside a short text.
        const seenRecord = name === 'computer_result' && !result.isError ? toolRecord(result) : record;
        if (seenRecord?.actor_id === options.actorId) recordOperationSeq(seenRecord);
        const completedOperation = createsOperation && record?.schema === 'player-computer-operation/2'
          && record.status === 'completed' && name === `computer_${record.kind}`
          && record.actor_id === options.actorId && record.session === options.session;
        if (name === 'computer_input') {
          const digest = completedOperation && record.source?.sha256;
          pendingRecurrence = recurrence.record(args.actions, args.intent, /^[a-f0-9]{64}$/.test(digest ?? '')
            ? digest.slice(0, 12) : null) ?? pendingRecurrence;
        }
        if (createsOperation) { streamRecoveryAvailable &&= completedOperation; midStreamRecoveryAllowed &&= completedOperation; }
        // The rest of this turn was chosen before this delivery was known; only collection and reads follow it.
        if (name === 'computer_input' && uncertainDelivery(result, record)) uncertainTurn = dispatchingTurn;
        // One model-facing content array: its identity pins the result's source for projection and cuts.
        const content = toLlmContent(result);
        const sourceId = resultSourceId(result);
        if (sourceId !== null) {
          sourcesByContent.set(content, sourceId);
          const origin = !result.isError && toolRecord(result);
          if ((name === 'player_source' && origin?.schema === PLAYER_SOURCE_READ && origin.status === 'available')
              || (['computer_input','computer_observe','computer_result'].includes(name)
                && origin?.schema === 'player-computer-operation/2' && origin.status === 'completed')) {
            issuedSources.add(sourceId);
          }
        }
        emit('tool-result', {request_id:requestId, tool_call_id:toolCallId, tool:name,
          result:by ? historyTelemetry(result, by) : projectToolResultForTelemetry(result)});
        let transition;
        try {
          transition = inspectHandoff(name, args, result, pendingHandoff, options.session, options.actorId);
          if (transition.pending) pendingHandoff = transition.pending;
          if (transition.refused || (isHandoff && result.isError)) {
            pendingHandoff = undefined;
            await discardPendingState();
          }
        } catch {
          stop('invalid-handoff-receipt');
          throw new HostError(fatal);
        }
        if (transition.completed) {
          try {
            requireThat(pendingWorkingState, 'invalid-handoff-receipt');
            const working_state_sha256 = await acceptLifecycle(pendingWorkingState, 'handoff');
            pendingWorkingState = undefined;
            handoff = {...transition.completed, working_state_sha256};
            emit('handoff', {request_id:requestId, tool_call_id:toolCallId, ...handoff, grants_authority:false});
          } catch (error) {
            stop(error instanceof HostError ? error.reason : 'working-state-persist-failed');
            throw new HostError(fatal);
          }
        }
        if (!by && !isHandoff && result.isError !== true && !['refused', 'rejected'].includes((seenRecord ?? record)?.status)) {
          recordIntent(toolCallId, args.intent);
          recordKnowledgeRead(name, result);
        }
        const origin = completedOperation ? record : !result.isError && toolRecord(result);
        if (['computer_observe', 'computer_input', 'computer_result'].includes(name)
            && origin?.schema === 'player-computer-operation/2' && origin.status === 'completed'
            && /^[a-f0-9]{64}$/.test(origin.source?.sha256 ?? '')) {
          settledCaptures.set(content, origin.source.sha256);
        }
        if (result.isError === true || ['refused', 'rejected', 'failed'].includes(record?.status)) {
          const error = record ?? toolRecord(result);
          const message = error?.error_code ?? error?.code ?? error?.reason
            ?? content.find(part => part.type === 'text')?.text ?? 'tool-error';
          settledErrors.set(content, message);
        }
        if (result.isError === true) content.unshift({type:'text', text:'MCP isError: true'});
        if ((configuration.context_cut !== null || options.knowledgeUpdates) && (createsOperation || name === 'player_handoff')) {
          // The adapter reports pre-submission rejections in text, without a stored operation record.
          const error = result.isError === true ? toolRecord(result) : null;
          if (!(error?.schema === 'player-error/2' && error.submission === 'none')) {
            const op = result.isError !== true && identity(record?.operation_id) && record.actor_id === options.actorId
              && record.session === options.session ? record.operation_id : UNCOVERED_OPERATION;
            toolOperations.set(toolCallId, op);
          }
        }
        return {content, details:undefined, isError:result.isError === true};
      }};
    });
    tools.push({name:'player_finish', label:'player_finish',
      description:`End automation. In a finite run, calling player_finish with the game open forces cleanup without saving, whatever the disposition. If input custody is usable, try ordinary save and quit unless blocked. For orderly stop: ${STOP_OBLIGATION} ${LIFECYCLE_SUMMARY} Put closeout and delivery status in player_finish.report.`,
      parameters:Type.Unsafe(workingStateSchema('finish_arguments')), prepareArguments:guardPairedArguments,
      async execute(toolCallId, args) {
        let candidate;
        try {
          requireThat(args.disposition === 'external_stop_complete'
            ? control !== undefined && args.control_id === control.id
            : args.control_id === null, 'invalid-finish-control');
          candidate = await stageLifecycle('finish_arguments', toolCallId, args);
          if (control && assistantControls.get(dispatchingTurn) !== control.id) throw new HostError('finish-superseded');
          const working_state_sha256 = await acceptLifecycle(candidate, 'finish');
          const {summary, ...claim} = args;
          finish = structuredClone(claim);
          emit('player-finish', {request_id:requestId, tool_call_id:toolCallId, ...finish, working_state_sha256,
            player_claim:true, game_persistence:'unverified', native_exit:'unverified'});
          return {content:[{type:'text', text:'Player finish claim accepted; automation is ending.'}], details:undefined, terminate:true};
        } catch (error) {
          await candidate?.staged?.discard();
          return localToolError('player_finish', toolCallId, error);
        }
      }});
    tools.push({name:'update_plan', label:'update_plan',
      description:'Keep existing IDs, omit IDs for new items, close removed items. Omitted ready_when/abandon_when persist only while status is unchanged: parking needs ready_when, activating clears it unless given, and any active/parked switch must restate or null abandon_when. Optional aim persists until changed or cleared with null. Pin earned refs and use reaffirm_refs. Update when a goal, premise, or condition changes. Continue play if unchanged. At handoff or finish, summary suffices if items are unchanged. Never pair with computer_input, player_handoff, or player_finish.',
      parameters:Type.Unsafe(workingStateSchema('update_plan_arguments')),
      prepareArguments(args) {
        if (fatal) throw new HostError(fatal);
        try { return validateUpdatePlanArguments(args); }
        catch (error) {
          const refusal = localToolError('update_plan', startingTool.toolCallId, error);
          throw new Error(refusal.content[0].text);
        }
      },
      async execute(toolCallId, args) {
        try {
          const currentEvidence = evidence();
          const priorActive = activeItem();
          const {state, omitted} = applyUpdatePlan(workingState, args, currentEvidence, accruedActiveDecisions);
          emit('tool-start', {request_id:requestId, tool_call_id:toolCallId, tool:'update_plan',
            arguments:{intent:args.intent}});
          commitWorkingState(state, 'update_plan', requestId, toolCallId);
          resetStall();
          resetRecurrence();
          if (activeItem()) {
            reviewedWithoutActive = false;
            pendingStrategicReview = undefined;
          } else if (args.closed?.some(row => row.id === priorActive?.id)) {
            reviewedWithoutActive = false;
            pendingStrategicReview = `Active item ${priorActive.id} was closed.`;
          } else if (priorActive && omitted.includes(priorActive.id)) {
            reviewedWithoutActive = false;
            pendingStrategicReview = `Active item ${priorActive.id} was omitted.`;
          } else if (priorActive) {
            reviewedWithoutActive = false;
            pendingStrategicReview = 'There is no active item.';
          }
          recordIntent(toolCallId, args.intent);
          const result = {working_state:planProjection(state, currentEvidence), ...(omitted.length ? {omitted} : {})};
          emit('tool-result', {request_id:requestId, tool_call_id:toolCallId, tool:'update_plan',
            result:{revision:state.revision, ...(omitted.length ? {omitted} : {})}});
          return {content:[{type:'text', text:JSON.stringify(result)}]};
        } catch (error) {
          if (error instanceof HostError && error.reason === 'working-state-persist-failed') stop(error.reason);
          return localToolError('update_plan', toolCallId, error);
        }
      }});
    const model = configuration.model;
    const systemPrompt = options.context + (client.instructions ? '\n\nMCP server instructions:\n' + client.instructions : '');
    const fixedBytes = Buffer.byteLength(JSON.stringify({systemPrompt, tools}));
    const byteWatermark = Math.floor(maxPayloadBytes * BYTE_CUT_WATERMARK_RATIO);
    const byteTarget = Math.floor(maxPayloadBytes * BYTE_CUT_TARGET_RATIO);
    const hardPeak = configuration.max_context_images;
    const block = configuration.context_image_block;
    const cutTriggerPeak = hardPeak > 2 * block ? hardPeak - block : hardPeak;
    const cutImageTarget = cutTriggerPeak - block;
    const imageIdentities = new WeakMap();
    const identityOf = (message, index) => {
      if (!imageIdentities.has(message)) imageIdentities.set(message, new Map());
      const ids = imageIdentities.get(message);
      if (!ids.has(index)) ids.set(index, Symbol());
      return ids.get(index);
    };
    const project = (messages, freshCoveredCut) => projectImageContext(messages, hardPeak, block,
      sourceOf, maxPayloadBytes, fixedBytes, {
        identityOf:configuration.context_cut !== null ? identityOf : undefined,
        heldOmitted:freshCoveredCut ? undefined : heldOmitted,
        wireOf:imageWire.wireOf, referenceOf:imageWire.referenceOf,
      });
    const fits = (tokens, outputTokens = model.maxTokens) => tokens + outputTokens < model.contextWindow;
    const baseContext = (validated, state, notices) => {
      if (!state) return withPlacedNotices(validated, notices);
      const {cutMessageIndex, firstFreshMessageIndex, promptMessage, markerMessage} = state;
      const suffix = validated.slice(cutMessageIndex).map((message, offset) =>
        message.role === 'assistant' && cutMessageIndex + offset < firstFreshMessageIndex
          ? {...message, usage:noUsage} : message);
      // Pi keeps both the frozen system prompt and the tool table in this first message.
      const surviving = notices.filter(({at}) => at >= cutMessageIndex)
        .map(notice => ({...notice, at:notice.at - cutMessageIndex}));
      return [validated[0], promptMessage, markerMessage, ...withPlacedNotices(suffix, surviving)];
    };
    const halvingStep = (remaining, threshold) => {
      if (threshold <= 0 || remaining > threshold) return 0;
      return 1 + Number(remaining * 2 <= threshold) + Number(remaining * 4 <= threshold)
        + Number(remaining * 8 <= threshold);
    };
    const tailNotice = (tokens, steps, at, events = []) => {
      const lines = [];
      const room = Math.max(0, model.contextWindow - model.maxTokens - tokens);
      const wrapUp = control
        ? STOP_OBLIGATION
        : mcp.enabled_tools.includes('player_handoff')
          ? 'Use player_handoff to continue with fresh context while no orderly stop is active. Use player_finish if play is complete or you cannot continue.'
          : 'Use player_finish, reporting where play stands.';
      const add = (kind, step, wording) => {
        if (step <= (steps[kind] ?? 0)) return;
        lines.push({kind, text:wording(!steps[kind])});
        steps[kind] = step;
      };
      add('orderly_stop', Number(Boolean(control)), () => `Orderly stop is active (control_id: ${control.id}). ${STOP_OBLIGATION}`);
      add('context-capacity', halvingStep(room, configuration.context_reserve_tokens - model.maxTokens), first => {
        if (!first) return `Host context capacity: about ${room} tokens of room remain before the host must stop.`;
        const support = configuration.context_cut !== null
          ? 'No text summarization or history restoration is available.' : 'No compaction or history restoration is available.';
        return `Host context capacity is approaching. ${wrapUp} ${support} About ${room} tokens of room remain before the host must stop.`;
      });
      lines.push(...events);
      return lines.length ? {at, lines, message:userMessage(lines.map(({text}) => text).join('\n')),
        kinds:[...new Set(lines.map(({kind}) => kind))], tokens, events} : null;
    };
    const premiseNotice = event => {
      const labels = {
        'premise-degraded':'Active premise degraded for',
        'parked-recheck':'Review ready_when for parked item',
        'resume-degraded':'Carried premise degraded on opening for',
      };
      const before = event.previous_status
        ? `${event.previous_status} (${event.previous_witness_summary.slice(0, 150)}) → ` : '';
      return {kind:event.kind, text:`${labels[event.kind]} ${event.item_id}: ${event.ref.kind} ${event.ref.id}: ${before}${event.status} (${event.witness_summary.slice(0, 150)}).`};
    };
    const planRequest = (validated, target, state, fresh, premiseEvents) => {
      const at = validated.length;
      const notices = state === cutState ? [...placedNotices] : placedNotices.flatMap(notice => {
        if (notice.update) {
          if (state.replacedUpdates.has(notice.update) || notice.survivedCut) return [];
          return [{...notice, at:Math.max(notice.at, state.cutMessageIndex), survivedCut:true}];
        }
        if (notice.at < state.cutMessageIndex) return [];
        if (!notice.lines) return [notice];
        const lines = notice.lines.filter(({kind}) => !['context-capacity','pre-cut-watermark','stall-detected','recurrence-cue','strategic-review'].includes(kind));
        if (!lines.length) return [];
        if (lines.length === notice.lines.length) return [notice];
        return [{...notice, lines, kinds:[...new Set(lines.map(({kind}) => kind))],
          message:userMessage(lines.map(({text}) => text).join('\n'))}];
      });
      const deliveries = fresh ? [{value:fresh, target}] : briefing ? [{value:briefing, target:knowledge}] : [];
      let suppressed;
      if (!fresh && target !== knowledge) {
        const pending = new Set(unsentDeliveries.map(({value}) => value));
        for (let i = notices.length - 1; i >= 0; i--) {
          if (pending.has(notices[i].update)) notices.splice(i, 1);
        }
        const update = updateDelivery(lastAnnouncedKnowledge, target, {boardRefs:boardSeeds(workingState).ids});
        if (update) {
          notices.push({at, message:userMessage(update.text), update});
          deliveries.push({value:update, target});
        } else suppressed = {kind:'update', outcome:'empty-suppressed', version:target.version,
          previous_version:lastAnnouncedKnowledge.version, coverage:target.coverage};
      }
      if (control && controlAt === undefined) notices.push({at, message:controlMessage});
      const raw = baseContext(validated, state, notices);
      const freshCoveredCut = Boolean(fresh && state.uncoveredTurns === 0);
      let projection = project(raw, freshCoveredCut);
      let bytePressure = projection.bytePressure;
      const priorSteps = {...noticeSteps};
      if (fresh) {
        delete priorSteps['context-capacity'];
        delete priorSteps['pre-cut-watermark'];
      }
      const steps = {...priorSteps};
      const events = [...premiseEvents];
      if (!fresh && pendingStallNotice) events.push({kind:'stall-detected', text:pendingStallNotice});
      const tail = tailNotice(contextTokens(projection.messages).tokens, steps, at, events);
      if (tail) {
        notices.push(tail);
        const withTailBytes = projection.projectedBytes + 1 + Buffer.byteLength(JSON.stringify(tail.message));
        if (withTailBytes > maxPayloadBytes && projection.summary.retained_images > projection.summary.protected_images) {
          projection = project([...raw, tail.message], freshCoveredCut);
          bytePressure ||= projection.bytePressure;
        }
        else {
          projection.messages.push(tail.message);
          projection.projectedBytes = withTailBytes;
        }
      }
      const estimate = contextTokens(projection.messages);
      return {projection, estimate, notices, steps, priorSteps, tail, deliveries, suppressed, state, bytePressure,
        controlId:control && raw.includes(controlMessage) ? control.id : undefined,
        fits:fits(estimate.tokens), briefingTokens:fresh ? state.briefingTokens : currentBriefingTokens};
    };
    const planVersion = (validated, target) => {
      const premiseEvents = (briefing ? resumeDegradedNotices(workingState, evidence(target))
        : target === knowledge ? [] : diffPremiseEvaluations(
          evaluateWorkingState(workingState, evidence()), evaluateWorkingState(workingState, evidence(target))))
        .map(premiseNotice);
      const original = planRequest(validated, target, cutState, null, premiseEvents);
      const cfg = configuration.context_cut;
      if (cfg === null || cutRestored || control) return {plan:original, demand:[]};
      const before = original.estimate.tokens, images = original.projection.summary.input_images;
      const demand = [...cutDemand];
      const pressure = [before - currentBriefingTokens > cfg.high_mark && 'high_mark',
        original.projection.activeImages > cutTriggerPeak && 'image_peak',
        (original.bytePressure || original.projection.projectedBytes >= byteWatermark) && 'wire_bytes'].filter(Boolean);
      for (const trigger of pressure) if (!demand.includes(trigger)) demand.push(trigger);
      if (!demand.length && original.fits) return {plan:original, demand};
      const {version:coveredVersion, operation:effectiveCoveredOp} = effectiveCoverage(target);
      const turns = contextTurns(validated, operationsByResult);
      const boundary = effectiveCoveredOp === null ? -1 : turns.findIndex(turn => turn.creatingOps.includes(effectiveCoveredOp));
      const maxCovered = turns[boundary]?.creatingOps.at(-1) === effectiveCoveredOp ? boundary : boundary - 1;
      const start = cutState?.cutMessageIndex ?? 2;
      const firstUnknown = turns.findIndex(turn => turn.start >= start && turn.creatingOps.includes(UNCOVERED_OPERATION));
      const maxCutIndex = firstUnknown >= 0 ? Math.min(firstUnknown - 1, turns.length - 2) : turns.length - 2;
      const cuttable = turns.slice(0, Math.max(0, Math.min(maxCovered, maxCutIndex) + 1))
        .filter(turn => turn.start >= start);
      const allCuttable = turns.slice(0, Math.max(0, maxCutIndex + 1)).filter(turn => turn.start >= start);
      const eligible = cuttable.length;
      const hardLimit = model.contextWindow - model.maxTokens;
      const uncoveredHighMark = Math.min(Math.max(cfg.high_mark, hardLimit - cfg.low_mark), Math.ceil((cfg.high_mark * 5) / 3));
      const uncoveredPressure = before - currentBriefingTokens > uncoveredHighMark;
      const searchKey = JSON.stringify([target.version, coveredVersion, effectiveCoveredOp, cuttable.at(-1)?.end ?? start,
        uncoveredPressure ? allCuttable.at(-1)?.end ?? start : null, workingState.revision]);
      const decision = {triggers:demand, covered_through_operation_id:effectiveCoveredOp,
        knowledge_version:target.version, tokens_before:before, images_before:images};
      const coveredNormal = demand.length && eligible >= cfg.min_free && heldCut?.searchKey !== searchKey;
      const uncoveredNormal = uncoveredPressure && allCuttable.length >= cfg.min_free && heldCut?.searchKey !== searchKey;
      const rescue = !original.fits && allCuttable.length > 0;
      if (coveredNormal || uncoveredNormal || rescue) {
        let workingStateCut;
        try { workingStateCut = advanceWorkingStateCut(workingState, accruedActiveDecisions); }
        catch (error) {
          if (!(error instanceof WorkingStateError)) throw error;
          const reason = 'working-state-cut-invalid';
          const edge = JSON.stringify([reason, effectiveCoveredOp]);
          return {plan:original, demand, held:{edge, searchKey}, event:edge === heldCut?.edge ? null :
            {...decision, outcome:'held-back', reason, available_turns:eligible, min_free:cfg.min_free}};
        }
        const {briefing:fresh, changesSince} = cutKnowledge(boundaryKnowledge, target, {
          recentIntents:[...recentCalls], recentReadIds:[...recentReads], workingState:workingStateCut, evidence:evidence(target),
        });
        const replacedUpdates = new Set(placedNotices.flatMap(({update}) =>
          update && representsUpdate(update.delta, changesSince, fresh.text) ? [update] : []));
        const alreadyRemoved = cutState?.removedTurns ?? 0;
        const coveredOpSeq = effectiveCoveredOp === null ? null : opSeqById.get(effectiveCoveredOp) ?? null;
        const searchPrefix = (candidateTurns, {normalStartK, rescueStartK, allowTarget, allowBestEffort, bestEffortAny = false, allowRescue}) => {
          const sourceIds = new Set(cutState?.sourceIds);
          const unlistedSourceIds = new Set(cutState?.unlistedSourceIds);
          const recentIntents = new Set(cutState?.recentIntents);
          let result, fallback, rescuePlan, cutMessageIndex = start;
          for (const [offset, turn] of candidateTurns.entries()) {
            const k = offset + 1;
            for (const message of validated.slice(cutMessageIndex, turn.end)) {
              const sourceId = sourceOf(message);
              // The marker lists the newest removed frames and counts the distinct ones left unlisted.
              if (sourceId !== null) listRemovedSource(sourceIds, unlistedSourceIds, sourceId, CUT_MARKER_SOURCE_IDS);
              const intent = intentByResult.get(message);
              if (intent !== undefined) {
                recentIntents.delete(intent);
                recentIntents.add(intent);
                if (recentIntents.size > 5) recentIntents.delete(recentIntents.values().next().value);
              }
            }
            cutMessageIndex = turn.end;
            const evaluateNormal = (allowTarget || allowBestEffort) && k >= normalStartK;
            const evaluateRescue = allowRescue && !rescuePlan && k >= rescueStartK;
            if (!evaluateNormal && !evaluateRescue) continue;
            const removedTurns = alreadyRemoved + k;
            const lastTurnIndex = turns.indexOf(turn);
            const coveredOmitted = maxCovered >= 0 ? Math.min(lastTurnIndex + 1, maxCovered + 1) : 0;
            const uncoveredTurns = Math.max(0, (lastTurnIndex + 1) - coveredOmitted);
            const markerMessage = userMessage(cutMarker({removedTurns, uncoveredTurns, coveredThroughOperationId:effectiveCoveredOp,
              knowledgeVersion:target.version, sourceIds:[...sourceIds], omittedSourceIds:unlistedSourceIds.size,
              recentIntents:[...recentIntents], changesSince}));
            const retained = turns.filter(candidate => candidate.start >= cutMessageIndex)
              .flatMap(candidate => candidate.creatingOps).flatMap(op => opSeqById.has(op) ? [opSeqById.get(op)] : []);
            const continuity = continuityRecord({actorId:options.actorId,
              cut:workingStateCut.cut_count, coveredOperationId:effectiveCoveredOp, coveredOpSeq,
              retainedOpSeqs:retained, situation:situationCursor ?? {revision:workingState.revision, after_op_seq:null},
              planRevision:workingStateCut.revision});
            const promptMessage = userMessage(cutUserText(options.prompt, continuity, fresh.text));
            // The continuity record is cut-delivered material like the briefing; the low mark bounds retained history.
            const briefingTokens = estimateMessageTokens(userMessage(`${continuityNotice(continuity)}\n\n${fresh.text}`));
            const state = {cutMessageIndex, firstFreshMessageIndex:validated.length, promptMessage, markerMessage, continuity,
              workingStateCut, replacedUpdates, briefingTokens, removedTurns, uncoveredTurns,
              sourceIds:[...sourceIds], unlistedSourceIds:[...unlistedSourceIds], recentIntents:[...recentIntents]};
            const plan = planRequest(validated, target, state, fresh, premiseEvents);
            // A cut clears provider usage, so plan.estimate.tokens is heuristic.
            // Compare on the heuristic scale too so cuts are not dropped solely
            // because the uncut prefix had lower provider-measured image tokens.
            const reduces = plan.estimate.tokens < before
              || (plan.estimate.usageTokens === 0 && plan.estimate.heuristicTokens < original.estimate.heuristicTokens)
              || (uncoveredTurns === 0 && demand.includes('wire_bytes')
                && plan.projection.projectedBytes < original.projection.projectedBytes);
            if (evaluateNormal) {
              const meetsTargets = plan.estimate.tokens - briefingTokens <= cfg.low_mark
                && plan.projection.summary.input_images <= cutImageTarget
                && (!demand.includes('wire_bytes') || (!plan.bytePressure && plan.projection.projectedBytes <= byteTarget));
              if (allowTarget && meetsTargets && plan.fits) result ??= plan;
              if (allowBestEffort && !result && plan.fits && reduces
                  && (bestEffortAny || k === candidateTurns.length)) {
                fallback = plan;
              }
            }
            if (evaluateRescue && plan.fits && reduces) rescuePlan ??= plan;
            if (!allowTarget && !allowBestEffort && rescuePlan) break;
          }
          return {result, fallback, rescuePlan};
        };
        const cov = (coveredNormal || (!original.fits && eligible > 0))
          ? searchPrefix(cuttable, {normalStartK:cfg.min_free, rescueStartK:1,
            allowTarget:Boolean(coveredNormal), allowBestEffort:Boolean(coveredNormal), allowRescue:!original.fits})
          : null;
        let plan = cov?.result ?? cov?.fallback ?? (!original.fits ? cov?.rescuePlan ?? null : null);
        let cutResult = cov?.result ? 'target' : cov?.fallback ? 'best_effort' : plan ? 'rescue' : null;
        if (!plan && uncoveredNormal && allCuttable.length > eligible) {
          const uncov = searchPrefix(allCuttable, {normalStartK:Math.max(cfg.min_free, eligible + 1), rescueStartK:eligible + 1,
            allowTarget:true, allowBestEffort:true, bestEffortAny:true, allowRescue:!original.fits});
          if (uncov.result || uncov.fallback) {
            plan = uncov.result ?? uncov.fallback;
            cutResult = uncov.result ? 'target' : 'best_effort';
          } else if (!original.fits && uncov.rescuePlan) {
            plan = uncov.rescuePlan;
            cutResult = 'rescue';
          }
        }
        if (!plan && rescue && allCuttable.length > eligible) {
          plan = searchPrefix(allCuttable, {normalStartK:Infinity, rescueStartK:eligible + 1,
            allowTarget:false, allowBestEffort:false, allowRescue:true}).rescuePlan ?? null;
          if (plan) cutResult = 'rescue';
        }
        if (plan) return {plan, demand:[], cutOverflow:changesSince.overflow != null ? {from_version:changesSince.from_version, to_version:changesSince.to_version, overflow:changesSince.overflow} : null, event:{...decision, outcome:'cut', cut_result:cutResult,
          uncovered_turns:plan.state.uncoveredTurns, removed_turns:plan.state.removedTurns - alreadyRemoved,
          cumulative_removed_turns:plan.state.removedTurns, tokens_after:plan.estimate.tokens, briefing_tokens:plan.briefingTokens,
          images_after:plan.projection.summary.input_images, source_ids_count:plan.state.sourceIds.length,
          continuity:plan.state.continuity}};
      }
      if (!demand.length) return {plan:original, demand};
      const reason = eligible === 0 ? 'uncovered' : eligible < cfg.min_free ? 'below-min-free' : 'insufficient-cover';
      const edge = JSON.stringify([reason, effectiveCoveredOp]);
      return {plan:original, demand, held:{edge, searchKey}, event:edge === heldCut?.edge ? null :
        {...decision, outcome:'held-back', reason, available_turns:eligible, min_free:cfg.min_free}};
    };
    let canonicalLength;
    const prepareRequest = async messages => {
      foregroundBoundary ??= Promise.withResolvers();
      // Steering wakes Pi if the accepted command arrived during inference. The host places the
      // canonical control message itself, including when it supersedes a body still in backoff.
      const validated = messages.filter(message => message !== controlMessage);
      canonicalLength = validated.length;
      const startedProjection = performance.now();
      await imageWire.warm(validated.slice(cutState?.cutMessageIndex ?? 0));
      if (fatal) return messages;
      for (const entry of pendingCoverageUpdates.splice(0)) {
        if (entry.restored && !cutRestored) {
          cutRestored = true;
          cutDemand = [];
          heldCut = undefined;
          requestCoverage = undefined;
          emit('knowledge-coverage', coverageEvent('restored', null, null));
        }
        else if (entry.actor_id === options.actorId) coveredByVersion.set(versionNumber(entry.version), entry.operation_id);
      }
      const candidates = [...pendingKnowledgeUpdates.values()].sort((a, b) => b.entry.number - a.entry.number);
      pendingKnowledgeUpdates.clear();
      const previousVersion = knowledge.version;
      let choice, target = knowledge;
      for (const candidate of candidates) {
        const {entry} = candidate;
        if (choice) { refuseUpdate(entry, 'superseded', {previous_version:previousVersion}); continue; }
        if (entry.number <= heldNumber()) { refuseUpdate(entry, 'not-newer'); continue; }
        if (knowledge.repository_id !== null && candidate.knowledge.repository_id !== knowledge.repository_id) {
          refuseUpdate(entry, 'repository-mismatch'); continue;
        }
        let trial;
        try { trial = planVersion(validated, candidate.knowledge); }
        catch (error) {
          refuseUpdate(entry, 'update-check-failed', {error_name:error?.name ?? null});
          continue;
        }
        if (trial.plan.fits && !trial.plan.projection.summary.blocked
            && trial.plan.estimate.tokens + configuration.context_reserve_tokens < model.contextWindow) {
          choice = trial;
          target = candidate.knowledge;
        } else refuseUpdate(entry, 'context-capacity');
      }
      choice ??= planVersion(validated, knowledge);
      const {plan} = choice;
      const applied = plan.state !== cutState;
      if (applied) {
        commitWorkingState(plan.state.workingStateCut, 'cut', null);
        boundaryKnowledge = lastAnnouncedKnowledge = target;
        resetStall();
        resetRecurrence();
        reviewedWithoutActive = false;
      }
      const cfg = configuration.context_cut;
      const advisory = [];
      const contextGrowth = plan.estimate.tokens - currentBriefingTokens;
      const watermark = cfg !== null && !cutRestored && !applied && !plan.steps['pre-cut-watermark']
        && contextGrowth <= cfg.high_mark && contextGrowth >= Math.floor(cfg.high_mark * PRE_CUT_WATERMARK_RATIO);
      if (watermark) advisory.push({kind:'pre-cut-watermark', text:preCutWatermark(liveProgress(), workingState)});
      const active = activeItem();
      if (!active && !reviewedWithoutActive && (pendingStrategicReview || applied || workingState.items.length > 0 || workingState.aim !== null || workingState.revision > 0 || boardTip)) {
        advisory.push({kind:'strategic-review', text:`${pendingStrategicReview ?? 'There is no active item.'} Consider whether to set an active item or continue gathering evidence.`});
      }
      const unchangedDue = Boolean(active && workingState.active_unchanged_cuts >= ACTIVE_UNCHANGED_REVIEW_CUTS && reviewedActive !== activeReviewKey(active));
      const lastSpanCut = active && reviewedActiveSpan?.id === active.id ? reviewedActiveSpan.cuts : 0;
      const spanDue = Boolean(active && active.progress.cuts >= lastSpanCut + ACTIVE_SPAN_REVIEW_CUTS);
      if (unchangedDue || spanDue) {
        const condition = active.abandon_when == null ? 'none set' : JSON.stringify(active.abandon_when);
        advisory.push({kind:'strategic-review', text:`${liveProgress()} active_unchanged_cuts: ${workingState.active_unchanged_cuts}. abandon_when: ${condition}. Reassess observed capability gains, obstacles, alternatives, and whether this item and its abandon_when still serve the aim.`});
      }
      if (pendingRecurrence) advisory.push({kind:'recurrence-cue',
        text:`Recent input shapes repeated: ${JSON.stringify(pendingRecurrence)}. ${liveProgress()} This pattern alone cannot establish a stall. Check observed progress and decide whether to change course.`});
      if (!control && plan.fits && advisory.length) {
        const messages = plan.projection.messages;
        const withoutTail = plan.tail ? messages.slice(0, -1) : messages;
        const steps = {...plan.priorSteps, ...(watermark ? {'pre-cut-watermark':1} : {})};
        const tail = tailNotice(contextTokens(withoutTail).tokens, steps, canonicalLength, [...plan.tail?.events ?? [], ...advisory]);
        const withTail = [...withoutTail, tail.message];
        const estimate = contextTokens(withTail);
        const addedBytes = Buffer.byteLength(JSON.stringify(tail.message))
          - (plan.tail ? Buffer.byteLength(JSON.stringify(plan.tail.message)) : -1);
        if (fits(estimate.tokens) && plan.projection.projectedBytes + addedBytes <= maxPayloadBytes) {
          if (plan.tail) plan.notices.pop();
          plan.tail = tail;
          plan.notices.push(tail);
          plan.projection.messages = withTail;
          plan.projection.projectedBytes += addedBytes;
          plan.steps = steps;
          plan.estimate = estimate;
        }
      }
      if (!cutRestored) {
        const {version, operation} = effectiveCoverage(target);
        if (operation !== null && (adoptedCoverage?.version !== version || adoptedCoverage.operation !== operation)) {
          const seen = new Set();
          const operations = contextTurns(validated, operationsByResult).flatMap(turn => turn.creatingOps).filter(item => {
            if (item === UNCOVERED_OPERATION) return true;
            if (seen.has(item)) return false;
            seen.add(item);
            return true;
          });
          const count = operations.length - operations.indexOf(operation) - 1;
          requestCoverage = {version, operation, count};
        }
      }
      knowledge = target;
      pendingStallNotice = undefined;
      cutState = plan.state;
      if (applied) imageWire.prune(validated.slice(cutState.cutMessageIndex));
      cutDemand = choice.demand;
      heldCut = choice.held;
      currentBriefingTokens = plan.briefingTokens;
      placedNotices = plan.notices;
      pendingTailNotice = plan.tail && {...plan.tail, steps:plan.steps};
      noticeSteps = plan.priorSteps;
      if (control) controlAt ??= canonicalLength;
      requestControlId = plan.controlId;
      unsentDeliveries = unsentDeliveries.filter(({value}) =>
        value.kind !== 'update' || plan.notices.some(notice => notice.update === value));
      unsentDeliveries.push(...plan.deliveries);
      briefing = null;
      flushCoverage();
      flushRefusals();
      const nextId = `request-${requests + 1}`;
      if (plan.suppressed) emit('knowledge-delivery', plan.suppressed);
      if (choice.event) emit('context-cut', {request_id:nextId, ...choice.event,
        working_state_revision:applied ? workingState.revision : null, working_state_cut_count:applied ? workingState.cut_count : null});
      pendingCutOverflow = choice.event?.outcome === 'cut' ? choice.cutOverflow : null;
      const {projection, estimate} = plan;
      contextImages = projection.images;
      heldOmitted = projection.heldOmitted;
      emit('context-image-projection', {request_id:nextId, projection_ms:performance.now() - startedProjection,
        ...projection.summary, ...(imageWire.disabledReason ? {wire_encoder_disabled:imageWire.disabledReason} : {})});
      if (projection.summary.blocked) stop('context-image-limit');
      const {tokens, usageTokens, heuristicTokens} = estimate;
      requireThat(Number.isSafeInteger(tokens) && tokens >= 0, 'context-estimate-failed');
      emit('context-estimate', {request_id:nextId, tokens, usage_tokens:usageTokens,
        heuristic_tokens:heuristicTokens, heuristic:true, exact:false});
      if (!plan.fits) stop('context-capacity');
      return projection.messages;
    };
    agent = new Agent({
      initialState:{systemPrompt, model, thinkingLevel:options.effort, tools},
      toolExecution:'sequential',
      sessionId:affinityId,
      transformContext:async messages => {
        if (fatal) return messages;
        // Pi requires this hook never to throw/reject. Latch a stop before any fetch.
        try { return await prepareRequest(messages); }
        catch (error) {
          stop(error instanceof HostError ? error.reason : 'context-projection-failed');
          return messages;
        }
      },
      beforeToolCall:({toolCall, args, assistantMessage}) => {
        if (fatal) return {block:true, reason:fatal, terminate:true};
        if (handoff || finish) {
          emit('tool-refused', {request_id:requestId, tool_call_id:toolCall.id, tool:toolCall.name, reason:handoff ? 'handoff' : 'player-finish', dispatched:false});
          return {block:true, reason:'Host ended after completed handoff; no further tool dispatch.', terminate:true};
        }
        if (uncertainTurn === assistantMessage && !AFTER_UNCERTAIN_INPUT.has(toolCall.name)) {
          emit('tool-refused', {request_id:requestId, tool_call_id:toolCall.id, tool:toolCall.name, reason:'uncertain-input', dispatched:false});
          return {block:true, reason:'Not sent: an earlier computer_input in this turn has a partial or unknown delivery. Collect it with computer_result and decide again; input is never replayed.'};
        }
        if (control && (assistantControls.get(assistantMessage) !== control.id || toolCall.name === 'player_handoff')) {
          emit('tool-refused', {request_id:requestId, tool_call_id:toolCall.id, tool:toolCall.name, reason:'orderly-stop', dispatched:false, delivery:'undelivered'});
          return {block:true, reason:STOP_REFUSAL};
        }
        const paired = planBatchRefusal(assistantMessage, toolCall.id, toolCall.name);
        if (paired) return {block:true, reason:reportBatchRefusal(toolCall.id, toolCall.name, paired)};
        if (!isDeepStrictEqual(toolCall.arguments, args)) {
          emit('tool-refused', {request_id:requestId, tool_call_id:toolCall.id, tool:toolCall.name, reason:'tool-arguments-changed', dispatched:false});
          return {block:true, reason:'MCP input not sent: SDK changed arguments; explicitly correct the call.'};
        }
        dispatchingTurn = assistantMessage;
      },
      // Pi's per-result terminate hint requires every result in the batch to
      // terminate. finishTurn also handles ordinary tools preceding a handoff.
      finishTurn:() => fatal || handoff || finish ? {action:'end'} : {action:'continue'},
      streamFn:async (model, context, streamOptions) => {
        if (fatal) return failureStream(model, fatal);
        try {
          const timeoutMs = configuration.request_timeout_seconds * 1000;
          const profile = providerProfile(model);
          let requestSignal, recoverableResponse = false, stalled = false, originalDigest;
          let midStreamRetries = 0, midStreamRecovering = false, midStreamErrorRecord = null;
          let brokerTransientRefusal = null, brokerTransientAttempts = 0, brokerTransientStartedAt = null, brokerTransientRecovering = false;
          let finishedBeforeError = false, sawRefusalDelta = false, streamResponseStatus = null, streamResponseHeaders = null;
          const backendModels = new Set(), observedServiceTiers = new Set();
          let logicalRequestId = `request-${requests + 1}`;
          let streamStarted, payloadReadyAt;
          const actualFetch = options.fetch ?? globalThis.fetch;
          let attempts = 0, preOutputRetries = 0, previousRequestId, retryQueued = false, superseded = false;
          const addAcceptedControl = () => {
            const placements = [...logicalDeliveries];
            settleDeliveries('undelivered', requestId);
            unsentDeliveries.unshift(...placements);
            requestControlId = control.id;
            controlAt ??= canonicalLength;
            const messages = pendingTailNotice ? context.messages.slice(0, -1) : [...context.messages];
            if (pendingTailNotice) placedNotices.pop();
            placedNotices.push({at:controlAt, message:controlMessage});
            messages.push(controlMessage);
            const steps = {...noticeSteps};
            const events = (pendingTailNotice?.events ?? []).filter(event => !['pre-cut-watermark', 'strategic-review', 'recurrence-cue'].includes(event.kind));
            const tail = tailNotice(contextTokens(messages).tokens, steps, controlAt, events);
            if (tail) {
              placedNotices.push(tail);
              messages.push(tail.message);
            }
            pendingTailNotice = tail && {...tail, steps};
            context = {...context, messages};
            requireThat(fits(contextTokens(messages).tokens), 'context-capacity');
            logicalRequestId = `request-${requests + 1}`;
            attempts = 0;
            preOutputRetries = 0;
            midStreamRetries = 0;
            brokerTransientAttempts = 0;
            brokerTransientStartedAt = null;
            previousRequestId = undefined;
            originalDigest = undefined;
            retryQueued = recoverableResponse = stalled = midStreamRecovering = brokerTransientRecovering = superseded = false;
            brokerTransientRefusal = null;
            midStreamErrorRecord = null;
            finishedBeforeError = false;
            sawRefusalDelta = false;
            streamResponseStatus = null;
            streamResponseHeaders = null;
          };
          if (controlSupersedes(requestControlId)) addAcceptedControl();
          let reserveRefused = false;
          const canRetry = response => !stalled && preOutputRetries < MAX_PRE_OUTPUT_RETRIES
            && !fatal && !requestSignal.aborted
            && response?.headers.get('x-should-retry') !== 'false';
          // End the failed attempt before rechecking spend and entering backoff.
          const retry = async (attemptId, retryClass, status, headers) => {
            emit('response-complete', {request_id:attemptId, purpose:'player', model:model.id, provider:model.provider,
              reported_provider:responseProgress?.reported_provider ?? null, stop_reason:'error', http_status:status,
              usage_available:false, usage:null, cost_source:null, reported_cost_usd:amountText(requestReportedCost),
              ...countAttempt(requestReportedCost), response_progress:progressSnapshot()});
            requestInFlight = false;
            if (controlSupersedes(requestControlId)) {
              superseded = true;
              throw new Error('orderly-stop-superseded');
            }
            preOutputRetries++;
            retryQueued = true;
            previousRequestId = attemptId;
            emit('provider-retry', {stage:'eligible', request_id:attemptId, retry_class:retryClass, max_retry_delay_ms:MAX_RETRY_DELAY_MS});
            const error = new Error(`provider-${retryClass}`);
            // The helper defaults to a 500 ms base. Supply our delay through its
            // delay header and omit status so only the host authorizes retries.
            const requested = requestedRetryDelay(headers);
            const backoff = 1000 * 2 ** (preOutputRetries - 1) * (1 - Math.random() * 0.25);
            error.status = undefined;
            error.headers = new Headers({'retry-after-ms':String(Number.isFinite(requested) ? requested : backoff)});
            throw error;
          };
          // The SDK turns a thrown fetch error into its own generic failure. A host reason is latched first,
          // so the first fail-closed reason is the one the actor settles with. A retry signal is no HostError.
          const latched = attempt => async () => {
            try { return await attempt(); }
            catch (error) { if (error instanceof HostError) stop(error.reason); throw error; }
          };
          const observedFetch = (_url, init) => retryProviderRequest(latched(async () => {
            requestSignal.throwIfAborted();
            if (fatal) throw new HostError(fatal);
            superseded = Boolean(controlSupersedes(requestControlId));
            if (superseded) throw new Error('orderly-stop-superseded');
            requestSignal.throwIfAborted();
            if (fatal) throw new HostError(fatal);
            retryQueued = false;
            const fetchEntered = performance.now();
            const payloadBytes = typeof init?.body === 'string' ? Buffer.byteLength(init.body) : 0;
            requireThat(payloadBytes <= maxPayloadBytes, 'body-size');
            const payload = providerPayload(init, model.provider, affinityId);
            const sizes = {...payloadSize(payload), payload_bytes:payloadBytes,
              payload_sha256:createHash('sha256').update(init.body).digest('hex')};
            if (stalled || midStreamRecovering || brokerTransientRecovering) requireThat(sizes.payload_sha256 === originalDigest, 'stream-recovery-context-changed');
            originalDigest ??= sizes.payload_sha256;
            backendModels.clear();
            midStreamErrorRecord = null;
            finishedBeforeError = false;
            sawRefusalDelta = false;
            streamResponseStatus = null;
            streamResponseHeaders = null;
            const inspectionMs = performance.now() - fetchEntered;
            const attemptId = requestId = `request-${++requests}`;
            foregroundBoundary?.resolve();
            foregroundBoundary = undefined;
            playerRequests++;
            if (pendingCutOverflow) {
              emit('context-cut-overflow', {request_id:attemptId, ...pendingCutOverflow});
              pendingCutOverflow = null;
            }
            logicalDeliveries.push(...unsentDeliveries.splice(0));
            if (pendingTailNotice) {
              const {kinds, tokens, steps, lines} = pendingTailNotice;
              noticeSteps = steps;
              if (kinds.includes('strategic-review')) {
                const active = activeItem();
                if (active) {
                  reviewedActive = activeReviewKey(active);
                  reviewedActiveSpan = {id:active.id, cuts:active.progress.cuts};
                } else {
                  reviewedWithoutActive = true;
                  pendingStrategicReview = undefined;
                }
              }
              if (kinds.includes('recurrence-cue')) pendingRecurrence = undefined;
              // The exact host-authored notice text is restricted audit evidence: the trace projection drops
              // `tail-notice` for the curator, so its fenced plan data never reaches curation.
              emit('tail-notice', {request_id:attemptId, kinds, tokens, lines:lines.map(({kind, text}) => ({kind, text}))});
              pendingTailNotice = null;
            }
            const attemptProgress = responseProgress = {request_id:attemptId, body_bytes:0, body_chunks:0,
              provider_events:0, content_bytes:0, reasoning_bytes:0,
              tool_argument_bytes:0, response_id:null, reported_provider:null, ...progressTimes()};
            requestInFlight = true;
            requestUsageAvailable = false;
            requestReportedCost = null;
            preDispatchRefusal = false;
            attempts++;
            if (previousRequestId) emit('provider-retry', {stage:'started', request_id:attemptId, previous_request_id:previousRequestId});
            emit('request-start', {request_id:attemptId, purpose:'player', logical_request_id:logicalRequestId, model:model.id, provider:model.provider,
              sdk_after_payload_ms:(attempts === 1 || stalled || midStreamRecovering || brokerTransientRecovering) && payloadReadyAt !== undefined ? fetchEntered - payloadReadyAt : null,
              host_inspection_ms:inspectionMs, ...sizes});
            if (requestCoverage) {
              const {version, operation, count} = requestCoverage;
              emit('knowledge-coverage', coverageEvent('adopted', `v${version}`, operation, {
                request_id:attemptId, ops_uncovered_at_request_start:count,
              }));
              adoptedCoverage = requestCoverage;
              requestCoverage = undefined;
            }
            emit('context-manifest', nextContextManifest(attemptId, payload));
            let response;
            emit('request-fetch-start', {request_id:attemptId});
            try { response = await fetchBroker(actualFetch, configuration.broker_url, profile.brokerPath, init, options.actorId, attemptId); }
            catch {
              // A rejected fetch has no response headers. Timeout and abort latch first.
              if (canRetry()) return retry(attemptId, 'pre-header-rejection', null, null);
              if (!fatal) stop('provider-error');
              throw new HostError(fatal);
            }
            preDispatchRefusal = response.status >= 400 && response.headers.has('x-enactive-broker-refusal')
              && response.headers.get('x-enactive-broker-dispatched') === '0';
            if (fatal || requestSignal.aborted) {
              void response.body?.cancel().catch(() => {});
              throw new HostError(fatal ?? 'provider-error');
            }
            const server = SERVER_RETRY_STATUSES.includes(response.status);
            emit('response-headers', {request_id:attemptId, status:response.status, provider_request_id:
              diagnosticId(response.headers.get('x-request-id'), SDK_PLACEHOLDER),
              ...(server || [402, 403, 429].includes(response.status) ? retryDiagnostic(response.headers) : {})});
            const refused = await brokerRefusal(response, attemptId, 'player', requestSignal);
            if (refused) {
              if (refused === 'spend-reserve-reached' && !requestControlId) {
                reserveRefused = true;
                throw new Error('broker-reserve-refusal');
              }
              if (preDispatchRefusal && response.status >= 500 && TRANSIENT_BROKER_REFUSALS.has(refused)
                  && !fatal && !requestSignal.aborted) {
                brokerTransientRefusal = {
                  code:refused,
                  status:response.status,
                  retryAfterMs:requestedRetryDelay(response.headers),
                };
                throw new Error('broker-transient-refusal');
              }
              throw new HostError(refused);
            }
            if (response.status === 413) {
              void response.body?.cancel().catch(() => {});
              throw new HostError('body-size');
            }
            let first = false;
            const body = response.body?.pipeThrough(new TransformStream({transform(chunk, controller) {
              attemptProgress.body_bytes += chunk.byteLength;
              attemptProgress.body_chunks++;
              markProgress(attemptProgress, 'body_chunk', performance.now() - started);
              if (!first) { first = true; emit('response-first-chunk', {request_id:attemptId}); }
              controller.enqueue(chunk);
            }}));
            response = new Response(body ?? null, {status:response.status, statusText:response.statusText, headers:response.headers});
            if (response.status < 400) {
              if (!response.body || !/event-stream/i.test(response.headers.get('content-type') ?? '')) return response;
              let peeked;
              try { peeked = await peekFirstEvent(response, requestSignal, profile.extractCost); }
              catch (error) { if (!fatal && !requestSignal.aborted) stop('provider-error'); throw new HostError(fatal ?? 'provider-error'); }
              requestReportedCost = peeked.reported;
              if (peeked.failed) {
                // Release the refused stream without waiting on an untrusted source's cancel hook.
                void peeked.cancel();
                const refusal = refusalDiagnostic(peeked.error, SDK_PLACEHOLDER);
                emit('provider-refusal', {request_id:attemptId, status:response.status, body_read:true, stream_start_error:true,
                  ...refusal.diagnostic});
                const retryClass = canRetry(response) && profile.retryClass(response.status, refusal, peeked.error, response.headers);
                if (retryClass) return retry(attemptId, retryClass, response.status, response.headers);
                throw new Error('provider-stream-start-error');
              }
              recoverableResponse = response.status === 200 && response.headers.get('x-should-retry') !== 'false';
              streamResponseStatus = response.status;
              streamResponseHeaders = response.headers;
              return observeMidStreamErrors(peeked.response, record => {
                if (!midStreamErrorRecord) midStreamErrorRecord = record;
                recoverableResponse = false;
              });
            }
            let errorBody = null;
            // A declared 5xx stays eligible by status when its refusal body is
            // unreadable; 402 and 429 need their bounded body classifiers.
            try { errorBody = await refusalBody(response, requestSignal); }
            catch (error) { if (!server || fatal || requestSignal.aborted) throw error; }
            let parsed = null;
            if (errorBody) {
              try { parsed = JSON.parse(errorBody); } catch { /* Unrecognized refusal body. */ }
            }
            if (object(parsed?.usage)) requestReportedCost = profile.extractCost(null, parsed);
            const error = parsed?.error;
            const inspected = object(error) ? error : parsed;
            const refusal = refusalDiagnostic(inspected, SDK_PLACEHOLDER);
            const moderation = refusal.diagnostic.refusal_class === 'moderation';
            const excerpt = response.status === 403 && !moderation
              ? refusalExcerpt(inspected?.message, SDK_PLACEHOLDER) : null;
            const moderationReasons = response.status === 403 && moderation && refusal.moderationReasons.length
              ? {moderation_reasons:refusal.moderationReasons} : {};
            emit('provider-refusal', {request_id:attemptId, status:response.status, body_read:errorBody !== null,
              ...refusal.diagnostic, ...moderationReasons, ...(excerpt === null ? {} : {refusal_excerpt:excerpt})});
            const retryClass = canRetry(response) && profile.retryClass(response.status, refusal, error, response.headers);
            if (retryClass) return retry(attemptId, retryClass, response.status, response.headers);
            if (errorBody === null) throw new HostError('provider-error');
            return new Response(errorBody, {status:response.status, headers:response.headers});
          }), {maxRetries:stalled ? 0 : Math.max(0, MAX_PRE_OUTPUT_RETRIES - preOutputRetries), maxRetryDelayMs:MAX_RETRY_DELAY_MS,
            signal:requestControlId ? requestSignal : AbortSignal.any([requestSignal, controlAccepted.signal])});
          // Transport refusals share one deadline across classification, backoff and retry.
          // The provider stream itself must never retry.
          const providerStream = () => profile.stream(model, context, {...streamOptions, apiKey:SDK_PLACEHOLDER, fetch:observedFetch, env:{}, signal:requestSignal, maxRetries:0, cacheRetention:'short', maxTokens:model.maxTokens, timeoutMs:configuration.request_timeout_seconds * 1000, reasoningEffort:options.effort === 'off' ? undefined : options.effort,
            onPayload:payload => {
              payloadReadyAt = performance.now();
              emit('provider-payload-ready', {request_id:`request-${requests + 1}`, sdk_prepare_ms:payloadReadyAt - streamStarted});
              return profile.serviceTier(payload, configuration.service_tier);
            },
            onProviderStreamEvent:chunk => {
            responseProgress.provider_events++;
            if (object(chunk?.error)) {
              recoverableResponse = false;
            }
            if (Array.isArray(chunk?.choices) && chunk.choices.some(choice => choice?.finish_reason != null && choice.finish_reason !== 'error')) {
              finishedBeforeError = true;
              recoverableResponse = false;
            }
            if (Array.isArray(chunk?.choices) && chunk.choices.some(choice => typeof choice?.delta?.refusal === 'string' && choice.delta.refusal.length > 0)) {
              sawRefusalDelta = true;
            }
            const eventAt = performance.now() - started;
            markProgress(responseProgress, 'provider_event', eventAt);
            responseProgress.response_id ??= diagnosticId(chunk?.id, SDK_PLACEHOLDER);
            responseProgress.reported_provider ??= diagnosticId(chunk?.provider, SDK_PLACEHOLDER);
            const delta = Array.isArray(chunk?.choices) ? chunk.choices[0]?.delta : undefined;
            const bytes = value => typeof value === 'string' ? Buffer.byteLength(value) : 0;
            const contentBytes = bytes(delta?.content);
            const reasoning = [delta?.reasoning_content, delta?.reasoning, delta?.reasoning_text].find(text);
            const reasoningDetailBytes = (Array.isArray(delta?.reasoning_details) ? delta.reasoning_details : [])
              .reduce((total, detail) => {
                if (!validReasoningDetail(detail)) return total;
                if (detail.type === 'reasoning.text') return total + bytes(detail.text);
                if (detail.type === 'reasoning.summary') return total + bytes(detail.summary);
                if (detail.type === 'reasoning.encrypted') return total + bytes(detail.data);
                return total;
              }, 0);
            const reasoningBytes = bytes(reasoning) || reasoningDetailBytes;
            const toolBytes = (Array.isArray(delta?.tool_calls) ? delta.tool_calls : [])
              .reduce((total, call) => total + bytes(call?.function?.arguments), 0);
            responseProgress.content_bytes += contentBytes;
            responseProgress.reasoning_bytes += reasoningBytes;
            responseProgress.tool_argument_bytes += toolBytes;
            if (contentBytes + reasoningBytes + toolBytes > 0) markProgress(responseProgress, 'field_delta', eventAt);
            if (contentBytes > 0) markProgress(responseProgress, 'content_delta', eventAt);
            if (reasoningBytes > 0) markProgress(responseProgress, 'reasoning_delta', eventAt);
            if (toolBytes > 0) markProgress(responseProgress, 'tool_argument_delta', eventAt);
            // Optional provider echo only; missing/unrecognized values remain unknown.
            // This does not change delivery, retries, configured prices or authority.
            const tier = chunk?.service_tier;
            if (['default', 'priority', 'flex'].includes(tier) && !observedServiceTiers.has(`${requestId}:${tier}`)) {
              observedServiceTiers.add(`${requestId}:${tier}`);
              emit('response-service-tier', {request_id:requestId, applied_service_tier:tier});
            }
            const usage = streamUsage(chunk);
            // Pi initializes absent usage to zero. Only publish normalized totals
            // when the provider actually reported both input and output counts.
            if (Number.isFinite(usage?.prompt_tokens) && Number.isFinite(usage?.completion_tokens)) requestUsageAvailable = true;
            // The SDK discards the provider's cost, so it is read here from the same record.
            requestReportedCost = profile.extractCost(requestReportedCost, chunk);
            if (typeof chunk?.model === 'string' && !backendModels.has(chunk.model)) {
              backendModels.add(chunk.model);
              emit('response-backend', {request_id:requestId, backend_model:chunk.model});
            }
          }});
          // Only a completed turn crosses into Pi's agent context. In particular,
          // syntactically complete tool arguments in a timed-out delta have no authority.
          for (;;) {
            const deadline = new AbortController();
            streamStarted = performance.now();
            requestSignal = AbortSignal.any([streamOptions.signal, stopped.signal, deadline.signal].filter(Boolean));
            requestTimer = setTimeout(() => {
              if (attempts - brokerTransientAttempts === 1 && recoverableResponse && responseProgress?.last_field_delta_ms != null
                  && streamRecoveryAvailable && !pendingHandoff && !control && !requestSignal.aborted) {
                stalled = true;
                deadline.abort();
              } else stop('request-timeout');
            }, timeoutMs);
            let terminal;
            for await (const event of providerStream()) {
              if (!terminal && (event.type === 'done' || event.type === 'error')) {
                terminal = event;
                // The attempt has finished, so its deadline no longer applies to it.
                clearTimeout(requestTimer);
              }
            }
            clearTimeout(requestTimer);
            if (!fatal && reserveRefused) {
              reserveRefused = false;
              if (requestInFlight && terminal) settlePlayerAttempt(terminal.type === 'error' ? terminal.error : terminal.message);
              if (!control) {
                const signal = AbortSignal.any([stopped.signal, controlAccepted.signal]);
                await delay(Math.min(timeoutMs, 2000), undefined, {signal}).catch(error => {
                  if (error.name !== 'AbortError') throw error;
                });
              }
              if (fatal || !control) throw new HostError(fatal ?? 'spend-reserve-reached');
              addAcceptedControl();
              continue;
            }
            if (!fatal && brokerTransientRefusal) {
              const transient = brokerTransientRefusal;
              brokerTransientRefusal = null;
              const previous = requestId;
              if (requestInFlight) {
                const settledMessage = terminal
                  ? (terminal.type === 'error' ? terminal.error : terminal.message)
                  : {model:model.id, provider:model.provider, stopReason:'error'};
                settlePlayerAttempt(settledMessage);
              }
              if (controlSupersedes(requestControlId)) {
                addAcceptedControl();
                continue;
              }
              brokerTransientAttempts++;
              brokerTransientStartedAt ??= performance.now();
              const defaultWait = transient.code === 'rate-breaker-open' ? 60_000
                : transient.code === 'concurrency-limit' ? 2_000
                : Math.min(15_000, Math.round(1000 * 2 ** (brokerTransientAttempts - 1) * (1 - Math.random() * 0.25)));
              const waitMs = Number.isFinite(transient.retryAfterMs) ? Math.max(0, transient.retryAfterMs) : defaultWait;
              const elapsedMs = performance.now() - brokerTransientStartedAt;
              if (brokerTransientAttempts >= MAX_TRANSIENT_BROKER_ATTEMPTS
                  || elapsedMs + waitMs > maxAdmissionWaitMs) {
                throw new HostError(transient.code);
              }
              previousRequestId = previous;
              brokerTransientRecovering = true;
              emit('provider-retry', {stage:'eligible', request_id:previous, retry_class:'broker-transient-wait',
                max_retry_delay_ms:maxAdmissionWaitMs});
              const waitSignal = AbortSignal.any([
                streamOptions.signal,
                stopped.signal,
                ...(!requestControlId ? [controlAccepted.signal] : []),
              ].filter(Boolean));
              if (waitMs > 0) {
                await delay(waitMs, undefined, {signal:waitSignal}).catch(error => {
                  if (error.name !== 'AbortError') throw error;
                });
              }
              if (fatal || stopped.signal.aborted || streamOptions.signal?.aborted) {
                return failureStream(model, fatal ?? 'cancelled');
              }
              if (controlSupersedes(requestControlId)) {
                addAcceptedControl();
                continue;
              }
              if (performance.now() - brokerTransientStartedAt > maxAdmissionWaitMs) {
                throw new HostError(transient.code);
              }
              continue;
            }
            if (!fatal && (superseded || (retryQueued && control && requestControlId !== control.id))) {
              // A rejected attempt is already settled. Its unsent retry is replaced by a fresh logical
              // request, which still carries any knowledge projected at this boundary.
              addAcceptedControl();
              continue;
            }
            if (!terminal) {
              stop('incomplete-provider-stream');
              return failureStream(model, fatal);
            }
            if (deadline.signal.aborted && !fatal) {
              if (!recoverableResponse || terminal.type !== 'error' || terminal.error.stopReason !== 'aborted' || streamOptions.signal?.aborted) {
                stop('request-timeout');
              } else {
                const previous = requestId;
                settlePlayerAttempt(terminal.error);
                if (control && requestControlId !== control.id) {
                  addAcceptedControl();
                } else {
                  streamRecoveryAvailable = false;
                  previousRequestId = previous;
                  emit('provider-retry', {stage:'eligible', request_id:previous, retry_class:'incomplete-stream-timeout', max_retry_delay_ms:0});
                }
                continue;
              }
            }
            if (!fatal && terminal.type === 'error' && midStreamErrorRecord !== null
                && responseProgress.provider_events === midStreamErrorRecord.expectedProviderEvents
                && terminal.error.errorMessage === expectedSdkErrorMessage(midStreamErrorRecord.rawError)
                && !streamOptions.signal?.aborted) {
              if (midStreamErrorRecord.rawEvent) {
                requestReportedCost = profile.extractCost(requestReportedCost, midStreamErrorRecord.rawEvent);
                const normalizedUsage = normalizeStreamUsage(streamUsage(midStreamErrorRecord.rawEvent), model);
                if (normalizedUsage !== null) {
                  terminal.error.usage = normalizedUsage;
                  requestUsageAvailable = true;
                }
              }
              const refusal = refusalDiagnostic(midStreamErrorRecord.error, SDK_PLACEHOLDER);
              emit('provider-refusal', {request_id:requestId, status:streamResponseStatus ?? 200, body_read:true,
                mid_stream_error:true, ...refusal.diagnostic});
              const requested = requestedRetryDelay(streamResponseHeaders);
              const delayOverCap = Number.isFinite(requested) && requested > MAX_RETRY_DELAY_MS;
              const canMidStreamRetry = streamResponseStatus === 200
                && responseProgress?.last_field_delta_ms != null
                && !finishedBeforeError && !midStreamErrorRecord.afterFinish
                && !sawRefusalDelta && !midStreamErrorRecord.sawRefusal
                && midStreamRecoveryAllowed && !pendingHandoff && !control && !requestControlId
                && midStreamRetries < MAX_MID_STREAM_RETRIES
                && streamResponseHeaders?.get('x-should-retry') !== 'false'
                && isRetryableMidStreamGatewayError(midStreamErrorRecord.error, refusal)
                && !delayOverCap;
              if (canMidStreamRetry) {
                const previous = requestId;
                settlePlayerAttempt(terminal.error);
                midStreamRetries++;
                midStreamRecovering = true;
                previousRequestId = previous;
                emit('provider-retry', {stage:'eligible', request_id:previous, retry_class:'mid-stream-error', max_retry_delay_ms:MAX_RETRY_DELAY_MS});
                const backoff = Number.isFinite(requested) ? Math.max(0, requested)
                  : 1000 * 2 ** (midStreamRetries - 1) * (1 - Math.random() * 0.25);
                const waitSignal = AbortSignal.any([streamOptions.signal, stopped.signal, controlAccepted.signal].filter(Boolean));
                await delay(backoff, undefined, {signal:waitSignal}).catch(error => {
                  if (error.name !== 'AbortError') throw error;
                });
                if (fatal || stopped.signal.aborted || streamOptions.signal?.aborted) {
                  return failureStream(model, fatal ?? 'cancelled');
                }
                if (controlSupersedes(requestControlId)) addAcceptedControl();
                continue;
              }
            }
            if (fatal) {
              if (requestInFlight) settlePlayerAttempt(terminal.type === 'error' ? terminal.error : terminal.message);
              return failureStream(model, fatal);
            }
            const completed = new AssistantMessageEventStream();
            completed.push(terminal);
            completed.end();
            return completed;
          }
        } catch (error) {
          // A host reason raised here (or already latched) is the reason the actor settles with.
          stop(error instanceof HostError ? error.reason : 'provider-error');
          return failureStream(model, fatal);
        }
      },
    });
    agent.subscribe(event => {
      if (event.type === 'tool_execution_start') startingTool = event;
      if (event.type === 'message_end' && event.message.role === 'toolResult') {
        trackStall(event.message);
        const {toolCallId} = event.message;
        const intent = dispatchedIntents.get(toolCallId);
        if (dispatchedIntents.delete(toolCallId)) intentByResult.set(event.message, intent);
        const operation = toolOperations.get(toolCallId);
        // Pin the operation to its canonical result even if a later response reuses the call ID.
        if (toolOperations.delete(toolCallId)) operationsByResult.set(event.message, operation);
      }
      if (event.type === 'message_end' && event.message.role === 'assistant') {
        clearTimeout(requestTimer);
        const message = settledAssistant = event.message;
        requestSeenOpSeq = latestOpSeq;
        assistantControls.set(message, requestControlId);
        const calls = message.content.filter(part => part.type === 'toolCall');
        planBarredCallIds = new Set(calls.some(call => call.name === 'update_plan')
          ? calls.filter(call => PLAN_BARRED_TOOLS.has(call.name)).map(call => call.id) : []);
        const narration = assistantNarration(message.content);
        if (narration.text || narration.omitted_bytes) emit('assistant-text', {request_id:requestId, ...narration});
        const failed = ['error', 'aborted', 'length', 'deferred'].includes(message.stopReason);
        if (requestInFlight) {
          const successful = !fatal && !failed;
          settlePlayerAttempt(message);
          settleDeliveries(successful ? 'delivered' : 'undelivered', requestId);
          if (successful && activeItem()) accruedActiveDecisions++;
        } else settleDeliveries('undelivered', requestId);
        requestInFlight = false;
        if (failed && !fatal) stop(message.stopReason === 'error' ? 'provider-error' : `provider-${message.stopReason}`);
        // A version listed during this request is read while the response's tools run.
        refreshUpdates();
      }
    });
    if (control) agent.steer(controlMessage);
    briefing = openingBriefing(knowledge, {workingState, evidence:evidence()});
    currentBriefingTokens = estimateMessageTokens(userMessage(briefing.text));
    await agent.prompt(openingUserText(options.prompt, options.opening, briefing.text));
    if (!fatal && !handoff && !finish) stop('incomplete-terminal-response');
  } catch (error) {
    if (!fatal) stop(error instanceof HostError ? error.reason : 'host-failed');
  } finally {
    try { await pendingWorkingState?.staged?.discard(); }
    catch { if (!fatal) stop('working-state-persist-failed'); }
    // An outstanding refresh is terminated rather than awaited: a stalled read must not hold up settlement or CLI exit.
    clearInterval(updatesPoll);
    flushCoverage();
    flushRefusals();
    if (pendingCoverageUpdates.some(entry => entry.restored) && !cutRestored) {
      emit('knowledge-coverage', coverageEvent('restored', null, null));
    }
    updatesClosed = true;
    closeUpdateReader();
    if (briefing) emit('knowledge-undelivered', {...redactDeliveryForTelemetry(briefing), reason:'actor-ended'});
    settleDeliveries('undelivered', requestId);
    for (const {value} of unsentDeliveries) emit('knowledge-undelivered', {...redactDeliveryForTelemetry(value), reason:'actor-ended'});
    clearTimeout(requestTimer);
    options.signal?.removeEventListener('abort', cancellation);
    await close();
    unlistenControl?.();
  }
  const finalText = !fatal && finish ? finish.report : '';
  const controlId = !fatal && finish ? finish.control_id : control?.id ?? null;
  const result = {ok:!fatal, reason:fatal ?? (handoff ? 'handoff' : finish.disposition), requests, player_requests:playerRequests, finalText, workingState, control_id:controlId};
  emit('settled', {ok:result.ok, reason:result.reason, requests, player_requests:playerRequests, spent_usd:amountText(spent), board_tip:boardTip, control_id:controlId,
    accepted_control_id:control?.id ?? null, event_output:{...outputStats}, native_cleanup_claimed:false});
  return result;
}
