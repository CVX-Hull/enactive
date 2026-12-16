// One curator session on Pi agent-core: a frozen prompt, bounded workspace tools, the shared loopback spend
// broker's capability URL as the only endpoint. See docs/operations/curator-hosts.md. The host never sees an
// upstream key or sets a dollar cap; the broker owns the shared rolling budget. Telemetry never carries the URL.
import { Agent } from '@earendil-works/pi-agent-core';
import { Type, AssistantMessageEventStream } from '@earendil-works/pi-ai';
import { stream } from '@earendil-works/pi-ai/api/openai-completions';
import { retryProviderRequest } from '@earendil-works/pi-ai/utils/provider-retry';
import { READ_MAX_BYTES, ToolError, hasResolutionEntries, listDir, readFile, runWorkbench, submissionDigests, validateSubmission, viewFrame, writeFile } from './workspace-tools.mjs';

export const SCHEMA = 'curator-host/3';
/** run.mjs's exit code for a `provider-error` stop; harness/curator/session.py's PROVIDER_ERROR_EXIT_CODE. */
export const PROVIDER_ERROR_EXIT_CODE = 75;
export const FLEX_DEFERRED_EXIT_CODE = 76;
export const REQUEST_BODY_BUDGET_BYTES = 7_500_000;
export const CONFIG_LIMIT_BYTES = 65536;
const MAX_CONTEXT_IMAGES = 16;
const MAX_SUMMARY_CHARS = 2000;
const NARRATION_BYTES = 1024;
const MAX_SSE_EVENT_CHARS = 32 << 20; // the proxy caps the entire upstream response at 32 MiB
/** The longest `error` a failed `tool-call` event carries. */
export const TOOL_FAILURE_CHARS = 200;
/** How many times a reply that calls no tool is answered with `CONTINUATION_NOTE` before the session ends unfinished. */
export const MAX_CONTINUATION_NOTES = 2;
export const CONTINUATION_NOTE = 'Your reply called no tool, so the session is still open. If this session ends without a passing finish '
  + '(ended-without-finish), it is aborted and no submission is published. Call finish now. If finish returned diagnostics, repair each '
  + 'rejected submission with write_file (remove an irreparable operation when other valid operations remain, and keep that finding in a '
  + 'draft), then call finish again.';
/** The canonical wire form of a USD amount: no sign, exponent, padding or trailing newline (no `m` flag). */
export const USD_PATTERN = /^(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?$/;
export const validUsd = value => typeof value === 'string' && USD_PATTERN.test(value);
const CORRELATION = /^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}$/;
const REFUSAL_CODE = /^[a-z][a-z0-9-]{0,63}$/;
const SDK_PLACEHOLDER = 'enactive-loopback'; // Pi's client needs a nonempty credential; the transport strips it.
const RETRY_STATUSES = [502, 503, 504, 520, 521, 522, 523, 524];
const TRANSIENT_ADMISSION_REFUSALS = new Set(['rate-breaker-open', 'concurrency-limit']);
const MAX_RETRY_DELAY_MS = { default: 60_000, flex: 120_000 };
const MAX_BROKER_RETRY_AFTER_SECONDS = 3600;
const levels = ['off', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max'];
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const positive = value => Number.isSafeInteger(value) && value > 0;
const text = value => typeof value === 'string' && value.length > 0;

export class HostError extends Error {
  constructor(reason) { super(reason); this.reason = reason; }
}
function requireThat(condition, reason = 'invalid-configuration') {
  if (!condition) throw new HostError(reason);
}
function closed(value, allowed) {
  requireThat(object(value) && Object.keys(value).every(key => allowed.includes(key)));
}

function parseRetryAfterMs(response) {
  const after = response.headers.get('retry-after')?.trim();
  if (!after) return null;
  const seconds = /^\d+(?:\.\d+)?$/.test(after) ? Number(after) : NaN;
  if (Number.isFinite(seconds)) return seconds * 1000;
  const date = Date.parse(after);
  // Date.parse alone accepts incomplete dates such as "Wed, 1".
  if (Number.isFinite(date) && new Date(date).toUTCString() === after) return date - Date.now();
  return null;
}

function retryHeaders(response, maxRetryDelayMs) {
  if (RETRY_STATUSES.includes(response.status)) return new Headers({ 'retry-after': '1' });
  if (response.status !== 429 || response.headers.get('x-should-retry') === 'false') return null;
  const delay = parseRetryAfterMs(response);
  if (delay === null || delay > maxRetryDelayMs) return null;
  return new Headers({ 'retry-after': response.headers.get('retry-after').trim() });
}

/** The frozen configuration: model, effort, limits and the broker capability URL. It holds no upstream key. */
export function validateConfiguration(configuration) {
  requireThat(Buffer.byteLength(JSON.stringify(configuration ?? null)) <= CONFIG_LIMIT_BYTES, 'configuration-too-large');
  closed(configuration, ['schema', 'model', 'effort', 'max_requests', 'request_timeout_seconds', 'wall_seconds',
    'max_context_images', 'workbench_timeout_seconds', 'service_tier', 'text_only', 'broker_url', 'actor_id']);
  requireThat(configuration.schema === SCHEMA);
  requireThat(['default', 'flex'].includes(configuration.service_tier));
  requireThat(!Object.hasOwn(configuration, 'text_only') || typeof configuration.text_only === 'boolean');
  requireThat(validBrokerUrl(configuration.broker_url), 'invalid-broker-url');
  requireThat(!Object.hasOwn(configuration, 'actor_id') || (typeof configuration.actor_id === 'string' && CORRELATION.test(configuration.actor_id)),
    'invalid-actor-id');
  for (const key of ['max_requests', 'request_timeout_seconds', 'wall_seconds', 'workbench_timeout_seconds']) {
    requireThat(positive(configuration[key]));
  }
  requireThat(Number.isSafeInteger(configuration.max_context_images)
    && configuration.max_context_images >= (configuration.text_only ? 0 : 1)
    && configuration.max_context_images <= MAX_CONTEXT_IMAGES);
  requireThat(configuration.request_timeout_seconds <= 1800 && configuration.wall_seconds * 1000 <= 2_147_483_647);
  const model = configuration.model;
  closed(model, ['id', 'name', 'reasoning', 'input', 'cost', 'contextWindow', 'maxTokens', 'thinkingLevelMap', 'compat']);
  requireThat(/^[a-z0-9][a-z0-9_.-]{0,63}\/[a-z0-9][a-z0-9_.:-]{0,127}$/.test(model.id ?? '') && text(model.name));
  requireThat(typeof model.reasoning === 'boolean');
  requireThat(Array.isArray(model.input) && model.input.includes('text') && model.input.includes('image')
    && model.input.every(item => ['text', 'image'].includes(item)));
  requireThat(positive(model.contextWindow) && positive(model.maxTokens) && model.maxTokens <= model.contextWindow);
  closed(model.cost, ['input', 'output', 'cacheRead', 'cacheWrite']);
  requireThat(Object.values(model.cost).every(value => typeof value === 'number' && Number.isFinite(value) && value >= 0));
  requireThat(levels.includes(configuration.effort), 'unsupported-effort');
  requireThat(model.reasoning || configuration.effort === 'off', 'unsupported-effort');
  closed(model.thinkingLevelMap ?? {}, levels);
  if (model.reasoning) {
    requireThat(typeof model.thinkingLevelMap?.[configuration.effort] === 'string', 'unsupported-effort');
  }
  closed(model.compat, ['supportsDeveloperRole', 'supportsStore', 'supportsUsageInStreaming', 'supportsReasoningEffort',
    'supportsStrictMode', 'maxTokensField', 'thinkingFormat', 'openRouterRouting']);
  // The proxy forwards `max_completion_tokens` and refuses `max_tokens`.
  requireThat(model.compat.maxTokensField === 'max_completion_tokens' && model.compat.thinkingFormat === 'openrouter');
  requireThat(model.compat.supportsStore === false && model.compat.supportsUsageInStreaming === true);
  requireThat(model.compat.supportsReasoningEffort === model.reasoning);
  const routing = model.compat.openRouterRouting;
  closed(routing, ['only', 'order', 'allow_fallbacks', 'require_parameters']);
  requireThat(routing.allow_fallbacks === false && routing.require_parameters === true
    && Array.isArray(routing.only) && routing.only.length === 1 && /^[a-z0-9][a-z0-9_./-]{0,127}$/.test(routing.only[0])
    && Array.isArray(routing.order) && routing.order.length === 1 && routing.order[0] === routing.only[0]);
  return configuration;
}

/** Only the loopback spend broker's capability URL, `http://127.0.0.1:<port>/cap/<64 hex>`, is an endpoint. */
export function validBrokerUrl(value) {
  if (typeof value !== 'string') return false;
  const match = /^http:\/\/127\.0\.0\.1:([1-9][0-9]{0,4})\/cap\/[0-9a-f]{64}$/.exec(value);
  return match !== null && Number(match[1]) <= 65535;
}

/* Budget phases, as a share of the session's requests. */
export const WRITE_AT = 0.5;
export const FINISH_AT = 0.8;
const READING_TOOLS = new Set(['list_dir', 'read_file', 'view_frame', 'run_workbench']);

/** The history with each placed note re-inserted where it was first sent: after the first `at`
 * messages. `placed` is append-only with non-decreasing `at`, so the result extends the previous
 * request's messages exactly. */
export function withPlacedNotes(messages, placed) {
  const out = [];
  let next = 0;
  for (let i = 0; i <= messages.length; i++) {
    while (next < placed.length && placed[next].at === i) out.push(placed[next++].message);
    if (i < messages.length) out.push(messages[i]);
  }
  return out;
}

/** Whether reading tools are refused in reply to request number `request` (1-based). Text-only passes
 * keep their last four requests for writing, validating and finishing. */
export function readingClosedAt(request, maxRequests, textOnly = false) {
  return request / maxRequests >= FINISH_AT || (textOnly && request > Math.max(0, maxRequests - 4));
}

/** The text-only instructions: the shared prompt without the `view_frame` tool section and the frame
 * viewing cue (the tool is not offered), followed by `grooming.md` when the workspace has it, so the
 * session spends no request reading its own instructions. */
export function instructionsFor({ prompt, grooming, textOnly = false }) {
  if (!textOnly) return prompt;
  const withoutViewer = prompt.replace(/^- `view_frame\(.*?(?=^- `run_workbench\()/ms, '');
  return grooming ? `${withoutViewer.trimEnd()}\n\n# Session instructions (\`grooming.md\`)\n\n${grooming.trim()}\n` : withoutViewer;
}

/** The note that ends each request: the request budget used so far and what to do now. The reply to this
 * note is request `requests + 1`, so the note states the phase of that request. It stays in the history
 * where it was first sent (see `withPlacedNotes`), so later requests extend this one. Requests set
 * the phase (and so the refusal of reading tools); the wall-clock limit only warns, because the host
 * stops when it passes. */
export function budgetNote({ requests, maxRequests, elapsedSeconds = 0, wallSeconds = Infinity, textOnly = false }) {
  const share = requests / maxRequests;
  const readingClosed = readingClosedAt(requests + 1, maxRequests, textOnly);
  const time = Number.isFinite(wallSeconds) ? elapsedSeconds / wallSeconds : 0;
  const status = `Budget: ${requests} of ${maxRequests} requests used`
    + (Number.isFinite(wallSeconds) ? `; ${Math.floor(elapsedSeconds)} of ${wallSeconds} s of time used.` : '.');
  const clock = time >= FINISH_AT ? ' The time is nearly up: the host stops the session when it runs out. Write your submission or draft with write_file now and call finish.'
    : time >= WRITE_AT ? ' More than half the time is used. Start writing what you have found.' : '';
  if (readingClosed) return { share, readingClosed,
    text: `${status} ${(requests + 1) / maxRequests >= FINISH_AT ? 'The budget is nearly spent.' : 'The investigation budget is spent.'} Reading tools are now refused: write your submission or draft with write_file now and call finish. Use validate_submission for an early check. Pair a corrected write with finish in one reply.${clock}` };
  if (share >= WRITE_AT) return { share, readingClosed, text: `${status} More than half is spent. Start writing what you have found: a submission for changes you can support, a draft for the rest.${clock}` };
  return { share, readingClosed, text: status + clock };
}

const bounded = value => String(value).slice(0, TOOL_FAILURE_CHARS);
const SAFE_DIAGNOSTIC_PATH = /^[a-zA-Z0-9_.\[\]/-]{1,64}(?=:)/;
const SAFE_TOKEN = /^[a-zA-Z0-9_.\[\]/-]{1,64}$/;

/** Why a validation refused, for telemetry: bounded structural metadata only, never submitted
 * content or validator stderr. `submissionsRequired` says whether a rejected submission refuses
 * (`finish` after a replacement or in a text-only session) or only resolutions do. */
function validationFailure(validation, result, submissionsRequired) {
  if (!validation) return result.failure ?? { kind: 'validation-unavailable', error: 'validation could not run' };
  const rejected = validation.prefix.filter(row => row.status === 'rejected');
  if (submissionsRequired && rejected.length) {
    const first = rejected[0];
    const firstDiag = typeof first.diagnostics?.[0] === 'string' ? first.diagnostics[0] : '';
    const pathMatch = SAFE_DIAGNOSTIC_PATH.exec(firstDiag);
    const id = SAFE_TOKEN.test(first.id ?? '') ? first.id : 'submission';
    return { kind: 'submission-rejected', error: bounded(`${rejected.length} of ${validation.prefix.length} submissions rejected; `
      + `first ${id} (${first.diagnostics.length} diagnostics${pathMatch ? `, first at ${pathMatch[0]}` : ''})`) };
  }
  if (!validation.resolutions.ok) {
    const { diagnostics } = validation.resolutions;
    const first = diagnostics[0];
    return { kind: 'resolutions-rejected', error: bounded(`${diagnostics.length} hint resolution diagnostics`
      + (diagnostics.length ? `; first: ${first.kind} at ${first.path} (${first.validator})` : '')) };
  }
  return null;
}

function resultBytes(result) {
  let total = 0;
  for (const part of result.content ?? []) {
    total += part.type === 'text' ? Buffer.byteLength(part.text) : Buffer.from(part.data ?? '', 'base64').length;
  }
  return total;
}

function narration(content) {
  const bytes = Buffer.from((content ?? []).filter(part => part.type === 'text').map(part => part.text).join('\n'));
  let end = Math.min(bytes.length, NARRATION_BYTES);
  while (end < bytes.length && (bytes[end] & 0xc0) === 0x80) end--;
  return { text: bytes.subarray(0, end).toString('utf8'), omitted_bytes: bytes.length - end };
}

// OpenAI's SDK throws on an SSE error before Pi can observe the event. Inspect the
// framing before passing the original bytes through, retaining only the event position.
async function observeFlexStream(response, onRateLimit, inspectSignal) {
  const decoder = new TextDecoder();
  let pending = '', precedingEvents = 0, ended = false, skipLeadingLF = false, preOutputRateLimit = false;
  function observe(text) {
    if (ended || !text) return;
    const searchFrom = Math.max(0, pending.length - 1);
    if (skipLeadingLF && text.startsWith('\n')) text = text.slice(1);
    skipLeadingLF = text.endsWith('\r');
    pending += text.replace(/\r\n?/g, '\n');
    let start = 0, boundary = pending.indexOf('\n\n', searchFrom);
    while (!ended && boundary !== -1) {
      const frame = pending.slice(start, boundary);
      start = boundary + 2;
      boundary = pending.indexOf('\n\n', start);
      if (frame.length > MAX_SSE_EVENT_CHARS) { ended = true; break; }
      const lines = frame.split('\n');
      const name = lines.findLast(line => line === 'event' || line.startsWith('event:'))?.slice(6).replace(/^ /, '');
      const dataLines = lines.filter(line => line === 'data' || line.startsWith('data:'));
      if (!dataLines.length && !name) continue;
      const data = dataLines.map(line => line.slice(5).replace(/^ /, '')).join('\n');
      if (data === '[DONE]') { ended = true; break; }
      let event;
      try { event = JSON.parse(data); }
      catch { ended = true; break; }
      if (name === 'error' || (!name?.startsWith('thread.') && event?.error)) {
        const error = event?.error;
        if (object(error) && (error.code === 429 || error.metadata?.error_type === 'rate_limit_exceeded')) {
          onRateLimit(precedingEvents);
          preOutputRateLimit = precedingEvents === 0 &&
            !['choices', 'delta', 'content', 'tool_calls'].some(key => Object.hasOwn(event, key));
        }
        ended = true;
      } else precedingEvents++;
    }
    pending = ended ? '' : pending.slice(start);
    if (pending.length > MAX_SSE_EVENT_CHARS) { pending = ''; ended = true; }
  }
  const body = response.body.pipeThrough(new TransformStream({
    transform(chunk, controller) {
      if (!ended) observe(decoder.decode(chunk, { stream: true }));
      controller.enqueue(chunk);
    },
    flush() { observe(decoder.decode() + '\n\n'); },
  }));
  const wrapped = stream => new Response(stream, { status: response.status, statusText: response.statusText,
    headers: response.headers });
  if (!inspectSignal) return { response: wrapped(body), preOutputRateLimit: false };

  // Only the eligible retry path peeks. Read until the first data frame is classified,
  // keeping the untouched bytes queued for the SDK if this request should continue.
  const [peek, pass] = body.tee();
  const reader = peek.getReader();
  const cancel = () => { void reader.cancel().catch(() => {}); };
  inspectSignal.addEventListener('abort', cancel, { once: true });
  if (inspectSignal.aborted) cancel();
  try {
    while (!ended && precedingEvents === 0 && !(await reader.read()).done) { /* pull more data */ }
  } catch (error) {
    void pass.cancel().catch(() => {});
    throw error;
  } finally {
    inspectSignal.removeEventListener('abort', cancel);
    cancel();
  }
  return { response: wrapped(pass), preOutputRateLimit };
}

// These are diagnostic signatures from the pinned SDK, never authority to retry or accept a result.
// Do not emit the SDK's error text or guess a typed code from it.
function requestFailure(message, status, chunks, sawFinish, accountingComplete) {
  const failed = ['error', 'aborted', 'length'].includes(message.stopReason);
  if (!failed && accountingComplete) return undefined;
  const knownFinish = ['stop', 'tool_calls', 'function_call', 'length', 'content_filter', 'error', 'network_error'];
  const finish = knownFinish.includes(message.rawStopReason) ? message.rawStopReason : null;
  let kind = 'sdk-stream-error-unknown';
  if (!failed) kind = 'missing-usage';
  else if (message.stopReason === 'aborted') kind = 'aborted';
  else if (message.stopReason === 'length') kind = 'output-limit';
  else if (status >= 400) kind = 'http-error';
  else if (message.errorMessage === 'Error reading response: malformed server-sent event JSON.') kind = 'malformed-sse-json';
  else if (message.errorMessage === 'Stream ended without finish_reason') kind = 'missing-finish-reason';
  else if (['error', 'content_filter', 'network_error'].includes(finish)) kind = 'provider-finish-error';
  return { kind, phase: status == null ? 'before-headers' : status >= 400 ? 'http-error'
    : sawFinish ? 'after-finish' : chunks ? 'streaming' : 'before-first-chunk',
    chunks, finish_reason: finish, provider_error_type: null };
}

/** Run one session in `options.cwd`. `options.fetch` lets tests stand in for the proxy. */
export async function runCurator(options) {
  const configuration = validateConfiguration(options.configuration);
  const env = options.env ?? process.env;
  const root = options.cwd ?? process.cwd();
  const started = performance.now();
  const emit = (type, fields = {}) => options.onEvent?.({ type, wall_time: new Date().toISOString(),
    monotonic_ms: Math.round(performance.now() * 1000) / 1000, ...fields });
  const model = { ...configuration.model, api: 'openai-completions', provider: 'openrouter', baseUrl: `${configuration.broker_url}/api/v1` };
  const actorId = configuration.actor_id;
  const effort = configuration.effort;
  const textOnly = Boolean(configuration.text_only);
  const maxRetries = textOnly ? 0 : 1;
  const retryFlexSse = !textOnly && configuration.service_tier === 'flex' && env.CURATOR_LIVE_INGESTION === '1';
  // The workspace tools never see the capability URL: the broker call goes through this one function.
  const fetchBroker = (actualFetch, url, init, id) => {
    const headers = new Headers(init.headers);
    headers.delete('authorization');
    headers.delete('x-api-key');
    headers.set('X-Enactive-Request-Id', id);
    if (actorId !== undefined) headers.set('X-Enactive-Actor-Id', actorId);
    return actualFetch(url, { ...init, headers, redirect: 'error' });
  };
  const maxRetryDelayMs = MAX_RETRY_DELAY_MS[configuration.service_tier];
  let agent, fatal, finished, brokerRefused = null, flexDeferred = false, streamRateLimitAt;
  let usedFlexSseRetry = false;
  let requests = 0, toolCalls = 0, continuationNotes = 0, pendingContinuationNote = false, requestId, requestTimer, inFlight = false;
  const recordedToolCalls = new Set();
  const knownToolNames = new Set(['list_dir', 'read_file', 'write_file', 'validate_submission', 'run_workbench', 'finish',
    ...(textOnly ? [] : ['view_frame'])]);
  let appliedServiceTier, appendedImages = 0, lastRequestPayloadBytes = 0, pendingAppendedBytes = 0;
  const seenImageHashes = new Map();
  const validatedPrefixes = [];
  let submissionReplaced = false;
  const validate = async args => {
    const { validation, ...result } = await validateSubmission(root, args,
      { python, env: workbenchEnv, timeoutSeconds: configuration.workbench_timeout_seconds });
    if (validation?.prefix.length) {
      const checked = validation.prefix.map(({ path, sha256 }) => ({ path, sha256 }));
      const prefix = validation.all_passed ? checked : [];
      if (validation.all_passed) validatedPrefixes.push(prefix);
      emit('submission-validated', { submission: validation.submission, ok: validation.ok,
        all_passed: validation.all_passed, prefix, ...(validation.all_passed ? {} : { rejected: checked }) });
    }
    return { validation, result };
  };
  const matchesValidation = current => validatedPrefixes.some(prefix => prefix.length === current.size
    && prefix.every(({ path, sha256 }) => current.get(path) === sha256));
  const requireValidatedSubmissions = async (checkAtFinish = false) => {
    const requireAllPassed = textOnly || submissionReplaced;
    const editorial = checkAtFinish && await hasResolutionEntries(root);
    if (!requireAllPassed && !editorial) return null;
    const current = await submissionDigests(root);
    if (!editorial && (!current.size || matchesValidation(current))) return null;
    if (!checkAtFinish) {
      throw new ToolError('submissions are new, changed or rejected; run validate_submission on the last submission in directory order and fix every rejection before finish');
    }
    // UTF-8 byte order matches the validator's Unicode order for directory names.
    const names = [...current.keys()].map(path => path.split('/')[1]);
    const submission = names.sort((a, b) => Buffer.compare(Buffer.from(a), Buffer.from(b))).at(-1) ?? null;
    const { validation, result } = await validate({ submission });
    if (!validation || (requireAllPassed && !validation.all_passed) || !validation.resolutions.ok) {
      return { ...result, isError: true, failure: validationFailure(validation, result, requireAllPassed) };
    }
    if (requireAllPassed && current.size && !matchesValidation(await submissionDigests(root))) {
      throw new ToolError('submissions changed during validation; call finish again to check the current files');
    }
    return null;
  };
  let rawUsage, httpStatus, providerChunks = 0, sawFinish = false, lastPromptTokens = 0, contextWarning = false;
  // Notes sent so far, each with the number of history messages it followed (append-only).
  const placedNotes = [];
  const budget = () => budgetNote({ requests, maxRequests: configuration.max_requests,
    elapsedSeconds: (performance.now() - started) / 1000, wallSeconds: configuration.wall_seconds, textOnly });
  const stopped = new AbortController();
  const stop = reason => {
    if (fatal) return;
    fatal = reason;
    emit('abort', { reason, request_id: requestId ?? null });
    stopped.abort();
    agent?.abort();
  };
  const failureStream = (reasonModel, reason) => {
    inFlight = false;
    const response = new AssistantMessageEventStream();
    const message = { role: 'assistant', content: [], api: reasonModel.api, provider: reasonModel.provider, model: reasonModel.id,
      usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } },
      stopReason: 'aborted', errorMessage: reason, timestamp: Date.now() };
    response.push({ type: 'error', reason: 'aborted', error: message });
    response.end(message);
    return response;
  };

  const python = options.python ?? env.CURATOR_PYTHON;
  const workbenchEnv = { PATH: env.PATH ?? '/usr/bin:/bin', LANG: 'C.UTF-8', PYTHONDONTWRITEBYTECODE: '1',
    HOME: env.HOME ?? root, TMPDIR: env.TMPDIR ?? root,
    ...(env.PYTHONPATH ? { PYTHONPATH: env.PYTHONPATH } : {}),
    ...(env.CURATOR_KNOWLEDGE_BACKING !== undefined ? { CURATOR_KNOWLEDGE_BACKING: env.CURATOR_KNOWLEDGE_BACKING } : {}) };

  const tools = [
    { name: 'list_dir', label: 'list_dir', description: 'List a directory in the workspace (paths are relative to it). Shows each entry\'s kind and size.',
      parameters: Type.Object({ path: Type.Optional(Type.String({ maxLength: 512 })), offset: Type.Optional(Type.Integer({ minimum: 0 })),
        limit: Type.Optional(Type.Integer({ minimum: 1, maximum: 500 })) }),
      run: args => listDir(root, args) },
    { name: 'read_file', label: 'read_file', description: `Read a text file in the workspace, at most ${READ_MAX_BYTES} bytes per call (default 65536). Use offset to continue a truncated read.`,
      parameters: Type.Object({ path: Type.String({ maxLength: 512 }), offset: Type.Optional(Type.Integer({ minimum: 0 })),
        max_bytes: Type.Optional(Type.Integer({ minimum: 1, maximum: READ_MAX_BYTES })) }),
      run: args => readFile(root, args) },
    { name: 'view_frame', label: 'view_frame', description: 'Show one to four recorded frames as images in one call. Pass their source ids, as cited in steps and tool records. Choose frames first (steps, workbench diff/similar); every image costs budget.',
      parameters: Type.Object({ frames: Type.Array(Type.String({ maxLength: 160 }), { minItems: 1, maxItems: 4 }) }),
      run: async args => {
        if (!Array.isArray(args.frames) || args.frames.length < 1 || args.frames.length > 4) throw new ToolError('frames must list one to four source ids');
        const content = [], duplicateFrames = [], cappedFrames = [];
        // Commit this call's images together: a later invalid frame can still fail the whole call.
        const appended = new Map();
        let batchBytes = 0;
        for (const frame of args.frames) {
          const frameResult = await viewFrame(root, { frame });
          const { frameId, sha256, base64Bytes } = frameResult;
          const firstFrameId = seenImageHashes.get(sha256) ?? appended.get(sha256);
          if (firstFrameId !== undefined) {
            duplicateFrames.push(frameId);
            content.push({ type: 'text', text: `[frame ${frameId} is pixel-identical to earlier frame ${firstFrameId} (sha256 ${sha256.slice(0, 12)}); image not re-appended]` });
            continue;
          }
          const imageBytes = base64Bytes + 512;
          const estimatedNextBytes = lastRequestPayloadBytes + pendingAppendedBytes + batchBytes + imageBytes;
          const imageCount = appendedImages + appended.size;
          const reason = imageCount >= configuration.max_context_images ? 'image'
            : estimatedNextBytes > REQUEST_BODY_BUDGET_BYTES ? 'byte' : null;
          if (reason) {
            cappedFrames.push(frameId);
            content.push({ type: 'text', text: `[frame ${frameId} not appended: session ${reason} cap reached (${imageCount}/${configuration.max_context_images} images, ~${estimatedNextBytes} bytes); earlier images kept intact for cache stability]` });
            continue;
          }
          content.push(...frameResult.content);
          appended.set(sha256, frameId);
          batchBytes += imageBytes;
        }
        appendedImages += appended.size;
        pendingAppendedBytes += batchBytes;
        for (const [sha256, frameId] of appended) seenImageHashes.set(sha256, frameId);
        return { content, details: undefined, isError: false,
          appendedFrames: [...appended.values()], duplicateFrames, cappedFrames };
      } },
    { name: 'write_file', label: 'write_file', description: 'Write a text file, replacing it whole, under submissions/, drafts/, resolutions/ or scratch/ only. Parent directories are created.',
      parameters: Type.Object({ path: Type.String({ maxLength: 512 }), content: Type.String({ maxLength: 524288 }) }),
      run: args => writeFile(root, args) },
    { name: 'validate_submission', label: 'validate_submission', description: 'Check submissions/<submission>/submission.json and its preceding submissions against the gate without publishing. Also check any hint resolutions against eligible hints and published or passing candidate versions. Omit submission to check resolutions against existing publications alone. Allowed at any budget.',
      parameters: Type.Object({ submission: Type.Optional(Type.String({ maxLength: 255 })) }),
      run: async args => {
        const { validation, result } = await validate({ submission: args.submission ?? null });
        return result.isError ? { ...result, failure: validationFailure(validation, result, false) } : result;
      } },
    { name: 'run_workbench', label: 'run_workbench', description: 'Run trace analysis from workbench/ with these arguments. Use ["--help"] for trace commands, ["knowledge", "search", "<query>"] to find records, or ["knowledge", "get", "<id>"] to retrieve one.',
      parameters: Type.Object({ args: Type.Array(Type.String({ maxLength: 1000 }), { minItems: 1, maxItems: 40 }) }),
      run: args => runWorkbench(root, args, { python, env: workbenchEnv, timeoutSeconds: configuration.workbench_timeout_seconds }) },
    { name: 'finish', label: 'finish', description: 'End the session. With hint resolutions, finish checks their structure against eligible hints and the current submission prefix. In a text-only session or after a submission replacement, finish checks current submissions in directory-name order, reusing a passing validation of the exact files when there are no resolutions. A rejection returns diagnostics for repair. Publication and resolution against published facts happen after finish. Everything outside submissions/, drafts/ and resolutions/ is discarded.',
      parameters: Type.Object({ summary: Type.String({ maxLength: MAX_SUMMARY_CHARS }) }),
      run: async args => {
        const failure = await requireValidatedSubmissions(true);
        if (failure) return failure;
        finished = { summary: args.summary };
        return { content: [{ type: 'text', text: 'Session ending.' }], details: undefined, isError: false, terminate: true };
      } },
  ].filter(tool => !textOnly || tool.name !== 'view_frame').map(tool => ({
    name: tool.name, label: tool.label, description: tool.description, parameters: tool.parameters,
    async execute(toolCallId, args) {
      if (fatal) throw new HostError(fatal);
      const before = performance.now();
      let result;
      try {
        if (finished) throw new ToolError('the session has already finished');
        if (READING_TOOLS.has(tool.name) && readingClosedAt(requests, configuration.max_requests, textOnly)) {
          throw new ToolError('the budget is nearly spent; write your submission or draft with write_file and call finish');
        }
        result = await tool.run(args);
      }
      catch (error) {
        if (!(error instanceof ToolError)) {
          result = { content: [{ type: 'text', text: 'the tool failed' }], details: undefined, isError: true };
        } else result = { content: [{ type: 'text', text: `refused: ${error.message}` }], details: undefined, isError: true };
        result.failure = error instanceof ToolError ? { kind: 'refused', error: bounded(error.message) }
          : { kind: 'internal', error: bounded(error?.name ?? 'Error') };
      }
      recordedToolCalls.add(toolCallId);
      toolCalls++;
      const outBytes = resultBytes(result);
      if (tool.name !== 'view_frame') pendingAppendedBytes += outBytes + 256;
      const { appendedFrames, duplicateFrames, cappedFrames, failure: reported, submissionReplaced: replaced, ...toolResult } = result;
      // Every failed call says why: the tool's own classification, or `unclassified` for a result that gave none.
      const failure = result.isError === true ? (reported ?? { kind: 'unclassified' }) : null;
      submissionReplaced ||= replaced === true;
      const toolArguments = tool.name === 'read_file' ? { path: args.path,
        ...(args.offset !== undefined ? { offset: args.offset } : {}),
        ...(args.max_bytes !== undefined ? { max_bytes: args.max_bytes } : {}) }
        : tool.name === 'view_frame' ? { frames: args.frames, appended_frames: appendedFrames ?? [],
          duplicate_frames: duplicateFrames ?? [], capped_frames: cappedFrames ?? [] } : {};
      emit('tool-call', { request_id: requestId ?? null, tool_call_id: toolCallId, name: tool.name, ok: result.isError !== true,
        duration_ms: Math.round((performance.now() - before) * 1000) / 1000, bytes: outBytes,
        ...toolArguments, ...(failure ? { error_kind: failure.kind, ...(failure.error ? { error: failure.error } : {}) } : {}) });
      return toolResult;
    },
  }));

  try {
    requireThat(text(options.systemPrompt) && text(options.brief), 'invalid-input');
    emit('host-start', { schema: SCHEMA, model: model.id, effort, requested_service_tier: configuration.service_tier, text_only: textOnly,
      max_requests: configuration.max_requests,
      max_output_tokens: model.maxTokens, context_window: model.contextWindow, request_timeout_seconds: configuration.request_timeout_seconds,
      wall_seconds: configuration.wall_seconds, max_context_images: configuration.max_context_images,
      provider_routing: structuredClone(model.compat.openRouterRouting), tools: tools.map(tool => tool.name) });
    const wallMs = configuration.wall_seconds * 1000;
    const wallDeadline = started + wallMs;
    const wallExpired = () => performance.now() >= wallDeadline;
    const contextFull = () => lastPromptTokens + model.maxTokens >= model.contextWindow;
    const wallTimer = setTimeout(() => stop('host-timeout'), Math.max(0, wallDeadline - performance.now()));
    options.signal?.addEventListener('abort', () => stop('cancelled'), { once: true });
    if (options.signal?.aborted) stop('cancelled');
    try {
      agent = new Agent({
        initialState: { systemPrompt: options.systemPrompt, model, thinkingLevel: effort, tools },
        toolExecution: 'sequential',
        transformContext: async messages => {
          if (fatal) return messages;
          try {
            if (wallExpired()) { stop('host-timeout'); return messages; }
            if (contextFull()) { stop('context-capacity'); return messages; }
            // Each request's note stays in the history where it was first sent and is never rewritten, so
            // every request extends the previous one byte for byte (#489: the provider's cache reuses only
            // a request that a later one extends; a tail rewritten each request is never reused). A retry
            // resends the same body below this hook (the fetch wrapper), so it adds no note.
            const notes = [budget().text];
            // Once past the threshold the warning is in every new note (latched), so the host's capacity
            // stop never comes without notice.
            if (lastPromptTokens + model.maxTokens >= model.contextWindow * 0.75) contextWarning = true;
            if (contextWarning) {
              const room = Math.max(0, model.contextWindow - model.maxTokens - lastPromptTokens);
              notes.push(`The context window is nearly full: about ${room} tokens of room remain before the host stops the session. Write any submission or draft now and call finish.`);
            }
            placedNotes.push({ at: messages.length, message: { role: 'user', timestamp: Date.now(), content: [{ type: 'text', text: notes.join(' ') }] } });
            return withPlacedNotes(messages, placedNotes);
          } catch { stop('context-projection-failed'); return messages; }
        },
        finishTurn: turn => {
          if (fatal || finished || brokerRefused || flexDeferred) return { action: 'end' };
          if (wallExpired()) { stop('host-timeout'); return { action: 'end' }; }
          // A reply that calls no tool would end the loop without finish and abort the session's work, often
          // right after finish returned diagnostics. While requests, wall time and context remain, answer it
          // with a bounded note; at the request ceiling, end as request-limit so validated prefixes survive.
          if (turn.toolResults.length === 0 && turn.message.stopReason === 'stop') {
            if (requests >= configuration.max_requests) { stop('request-limit'); return { action: 'end' }; }
            if (contextFull()) { stop('context-capacity'); return { action: 'end' }; }
            if (continuationNotes < MAX_CONTINUATION_NOTES) {
              pendingContinuationNote = true;
              agent.followUp({ role: 'user', timestamp: Date.now(), content: [{ type: 'text', text: CONTINUATION_NOTE }] });
            }
          }
          return undefined;
        },
        streamFn: (streamModel, context, streamOptions) => {
          if (fatal) return failureStream(streamModel, fatal);
          if (wallExpired()) { stop('host-timeout'); return failureStream(streamModel, fatal); }
          if (requests >= configuration.max_requests) { stop('request-limit'); return failureStream(streamModel, fatal); }
          if (pendingContinuationNote) {
            pendingContinuationNote = false;
            continuationNotes++;
            emit('continuation-note', { request_id: `request-${requests + 1}`, count: continuationNotes });
          }
          try {
            rawUsage = undefined; httpStatus = undefined; providerChunks = 0; sawFinish = false; appliedServiceTier = undefined;
            streamRateLimitAt = undefined;
            let generationId;
            clearTimeout(requestTimer);
            const requestMs = configuration.request_timeout_seconds * 1000;
            const requestDeadline = performance.now() + requestMs;
            requestTimer = setTimeout(() => stop('request-timeout'), requestMs);
            const signal = AbortSignal.any([streamOptions?.signal, stopped.signal].filter(Boolean));
            const actualFetch = options.fetch ?? globalThis.fetch;
            const observedFetch = (url, init) => {
              let attempt = 0;
              // A retry resends the same body, whose note described the failed request's phase. When the
              // next request is the first to refuse reading tools, that note would contradict the refusal,
              // so the retry is skipped and the failure ends the request as a provider error.
              const retryCrossesReadCutoff = () => !readingClosedAt(requests, configuration.max_requests, textOnly)
                && readingClosedAt(requests + 1, configuration.max_requests, textOnly);
              const retry = (id, headers, failure = requestFailure({ stopReason: 'error' }, httpStatus, providerChunks, sawFinish, false)) => {
                if (requests >= configuration.max_requests) { stop('request-limit'); throw new HostError(fatal); }
                inFlight = false;
                emit('request-end', { request_id: id, status: httpStatus ?? null, stop_reason: 'error', retry: true,
                  applied_service_tier: appliedServiceTier ?? null,
                  failure });
                // Only host-selected classes reach the SDK's abortable wait.
                const error = new Error('retryable-provider');
                error.status = undefined;
                error.headers = headers;
                throw error;
              };
              return retryProviderRequest(async () => {
                signal.throwIfAborted();
                if (requests >= configuration.max_requests) { stop('request-limit'); throw new HostError(fatal); }
                attempt++;
                const payload = JSON.parse(init.body);
                const id = requestId = `request-${++requests}`;
                inFlight = true;
                httpStatus = undefined;
                lastRequestPayloadBytes = Buffer.byteLength(init.body);
                pendingAppendedBytes = 0;
                emit('request-start', { request_id: id, attempt, payload_bytes: lastRequestPayloadBytes,
                  message_count: payload.messages?.length ?? 0, image_parts: init.body.split('"type":"image_url"').length - 1 });
                let response;
                try { response = await fetchBroker(actualFetch, url, init, id); }
                catch (error) {
                  httpStatus = null;
                  if (attempt <= maxRetries && !signal.aborted && !fatal && !retryCrossesReadCutoff()) {
                    retry(id, new Headers({ 'retry-after': '1' }));
                  }
                  throw error;
                }
                httpStatus = response.status;
                // Policy and transient admission refusals end this window without blind 1 s retries.
                // Upstream gateway failures use the bounded HTTP retry path.
                const refusalHeader = response.headers.get('x-enactive-broker-refusal');
                if (refusalHeader !== null) {
                  const code = REFUSAL_CODE.test(refusalHeader) ? refusalHeader : 'broker-refused';
                  const retryAfterMs = parseRetryAfterMs(response);
                  const retryAfter = retryAfterMs === null ? null
                    : Math.max(0, Math.min(MAX_BROKER_RETRY_AFTER_SECONDS, Math.round(retryAfterMs) / 1000));
                  emit('broker-refusal', {
                    request_id: id, actor_id: actorId ?? null, code, status: httpStatus,
                    ...(retryAfter !== null ? { retry_after: retryAfter } : {}),
                  });
                  if ((httpStatus >= 400 && httpStatus < 500)
                      || (httpStatus === 503 && TRANSIENT_ADMISSION_REFUSALS.has(code))) {
                    void response.body?.cancel().catch(() => {});
                    if ((httpStatus === 402 || httpStatus === 503) && code !== 'broker-revoked') brokerRefused = code;
                    else stop(code === 'broker-revoked' ? 'broker-revoked' : 'broker-refusal');
                    return response;
                  }
                }
                const flexCapacity = httpStatus === 429 && configuration.service_tier === 'flex';
                if (httpStatus >= 400 && attempt <= maxRetries && !signal.aborted && !fatal && !retryCrossesReadCutoff()
                    && (!flexCapacity || requests < configuration.max_requests)) {
                  const headers = retryHeaders(response, maxRetryDelayMs);
                  if (headers) {
                    void response.body?.cancel().catch(() => {});
                    retry(id, headers);
                  }
                }
                if (flexCapacity) flexDeferred = true;
                if (httpStatus === 200 && configuration.service_tier === 'flex' && response.body
                    && /^text\/event-stream\s*(?:;|$)/i.test(response.headers.get('content-type') ?? '')) {
                  const canRetry = retryFlexSse && !usedFlexSseRetry && attempt <= maxRetries
                    && requests < configuration.max_requests && !retryCrossesReadCutoff()
                    && response.headers.get('x-should-retry') !== 'false';
                  const observed = await observeFlexStream(response, position => { streamRateLimitAt = position; },
                    canRetry ? signal : undefined);
                  if (canRetry && observed.preOutputRateLimit && !signal.aborted && !fatal) {
                    const delayMs = 5000 + Math.floor(Math.random() * 5001);
                    if (performance.now() + delayMs < Math.min(wallDeadline, requestDeadline)) {
                      usedFlexSseRetry = true;
                      streamRateLimitAt = undefined;
                      void observed.response.body.cancel().catch(() => {});
                      retry(id, new Headers({ 'retry-after-ms': String(delayMs) }),
                        { kind: 'flex-capacity-deferred', phase: 'stream-error' });
                    }
                  }
                  return observed.response;
                }
                return response;
              }, { maxRetries, maxRetryDelayMs, signal });
            };
            return stream(streamModel, context, { ...streamOptions, apiKey: SDK_PLACEHOLDER, fetch: observedFetch, env: {}, signal,
              maxRetries: 0, cacheRetention: 'short', maxTokens: model.maxTokens, timeoutMs: configuration.request_timeout_seconds * 1000,
              reasoningEffort: effort === 'off' ? undefined : effort,
              // Omission can inherit a workspace tier. Always send the frozen selection.
              onPayload: payload => ({ ...payload, service_tier: configuration.service_tier }),
              onProviderStreamEvent: chunk => {
                const tier = chunk?.service_tier ?? chunk?.response?.service_tier;
                if (typeof tier === 'string') appliedServiceTier = tier;
                // Keep the bounded lookup reference before a later stream failure can lose usage.
                // It supports read-only billing reconciliation; it is never a credential or content.
                if (!generationId && typeof chunk?.id === 'string' && /^gen-[A-Za-z0-9_-]{1,150}$/.test(chunk.id)) {
                  generationId = chunk.id;
                  emit('provider-generation', { request_id: requestId, generation_id: generationId });
                }
                providerChunks++;
                if (chunk?.choices?.[0]?.finish_reason) sawFinish = true;
                const usage = chunk?.usage ?? chunk?.choices?.[0]?.usage;
                if (object(usage)) rawUsage = usage;
              } });
          } catch {
            stop('provider-error');
            return failureStream(streamModel, fatal);
          }
        },
      });
      agent.subscribe(event => {
        if (event.type === 'tool_execution_end') {
          if (recordedToolCalls.has(event.toolCallId)) return;
          recordedToolCalls.add(event.toolCallId);
          toolCalls++;
          const outBytes = resultBytes(event.result ?? {});
          pendingAppendedBytes += outBytes + 256;
          const name = String(event.toolName ?? 'unknown').slice(0, 64);
          const known = knownToolNames.has(event.toolName);
          emit('tool-call', { request_id: requestId ?? null, tool_call_id: event.toolCallId, name, ok: false,
            duration_ms: 0, bytes: outBytes,
            error_kind: known ? 'invalid-arguments' : 'unknown-tool',
            error: known ? 'invalid tool arguments' : 'unknown tool' });
          return;
        }
        if (event.type !== 'message_end' || event.message.role !== 'assistant') return;
        clearTimeout(requestTimer);
        const message = event.message;
        const flexStreamError = message.stopReason === 'error' && streamRateLimitAt === providerChunks;
        if (flexStreamError) flexDeferred = true;
        pendingAppendedBytes += Buffer.byteLength(JSON.stringify(message));
        const text_ = narration(message.content);
        if (text_.text || text_.omitted_bytes) emit('assistant-text', { request_id: requestId ?? null, ...text_ });
        if (inFlight) {
          const usage = rawUsage ?? {};
          const number = value => (typeof value === 'number' && Number.isFinite(value) ? value : null);
          // A string amount is accepted only in the canonical wire form.
          const cost = typeof usage.cost === 'string' ? (validUsd(usage.cost) ? Number(usage.cost) : null) : number(usage.cost);
          const failure = brokerRefused ? { kind: 'broker-refusal', phase: 'http-error' }
            : flexDeferred ? { kind: 'flex-capacity-deferred', phase: flexStreamError ? 'stream-error' : 'http-error' }
              : requestFailure(message, httpStatus, providerChunks, sawFinish,
                number(usage.prompt_tokens) !== null && number(usage.completion_tokens) !== null && cost !== null);
          lastPromptTokens = number(usage.prompt_tokens) ?? lastPromptTokens;
          emit('request-end', { request_id: requestId, status: httpStatus ?? null, stop_reason: message.stopReason,
            applied_service_tier: appliedServiceTier ?? null,
            usage_reported: number(usage.prompt_tokens) !== null && number(usage.completion_tokens) !== null,
            prompt_tokens: number(usage.prompt_tokens), completion_tokens: number(usage.completion_tokens),
            cached_tokens: number(usage.prompt_tokens_details?.cached_tokens), cache_write_tokens: number(usage.prompt_tokens_details?.cache_write_tokens),
            reasoning_tokens: number(usage.completion_tokens_details?.reasoning_tokens), cost,
            ...(failure ? { failure } : {}) });
        }
        inFlight = false;
        if (['error', 'aborted', 'length'].includes(message.stopReason) && !fatal && !brokerRefused && !flexDeferred) {
          stop(message.stopReason === 'error' ? 'provider-error' : `provider-${message.stopReason}`);
        }
      });
      await agent.prompt(options.brief);
      if (brokerRefused && !fatal) {
        try { await requireValidatedSubmissions(); }
        catch { stop('unvalidated-submissions'); }
      }
      if (!fatal && !finished && !brokerRefused && !flexDeferred) stop('ended-without-finish');
    } finally {
      clearTimeout(requestTimer);
      clearTimeout(wallTimer);
    }
  } catch (error) {
    if (!fatal) fatal = error instanceof HostError ? error.reason : 'host-failed';
  }
  const reason = fatal ?? (flexDeferred ? 'flex-capacity-deferred' : brokerRefused ? 'broker-refusal' : 'finished');
  const result = { ok: !fatal && !flexDeferred && (finished !== undefined || brokerRefused !== null), reason, requests, tool_calls: toolCalls };
  emit('host-end', { ...result, summary_chars: finished ? finished.summary.length : 0, elapsed_ms: Math.round(performance.now() - started) });
  return result;
}
