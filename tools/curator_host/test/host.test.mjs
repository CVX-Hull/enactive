import test from 'node:test';
import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { chmod, copyFile, link, mkdir, mkdtemp, readdir, readFile, rm, symlink, writeFile as writeNodeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, isAbsolute, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { setTimeout as realDelay } from 'node:timers/promises';
import { CONTINUATION_NOTE, FLEX_DEFERRED_EXIT_CODE, MAX_CONTINUATION_NOTES, PROVIDER_ERROR_EXIT_CODE, REQUEST_BODY_BUDGET_BYTES, SCHEMA, TOOL_FAILURE_CHARS, USD_PATTERN, budgetNote, instructionsFor, readingClosedAt, runCurator, validBrokerUrl, validUsd, validateConfiguration } from '../host.mjs';
import { WRITABLE_DIRECTORIES, listDir, readFile as readTool, validateSubmission, viewFrame, writeFile as writeTool } from '../workspace-tools.mjs';

// The repository root, whose harness/curator validator and schemas the validation tests stage into workbench/.
const REPOSITORY = fileURLToPath(new URL('../../..', import.meta.url));

/** The absolute path of the first interpreter that imports jsonschema: CURATOR_PYTHON, the main checkout's .venv
 * (beside the git common directory, or three levels above a worktree under .runtime/worktrees/), then python3. */
function resolvePython() {
  const commonDirectory = spawnSync('git', ['rev-parse', '--path-format=absolute', '--git-common-dir'],
    { cwd: REPOSITORY, encoding: 'utf8' });
  const candidates = [process.env.CURATOR_PYTHON, join(REPOSITORY, '.venv/bin/python'), join(REPOSITORY, '../../../.venv/bin/python'),
    commonDirectory.status === 0 ? join(dirname(commonDirectory.stdout.trim()), '.venv/bin/python') : undefined, 'python3'];
  for (const candidate of candidates.filter(Boolean)) {
    const probe = spawnSync(candidate, ['-c', 'import jsonschema, sys; print(sys.executable)'], { encoding: 'utf8' });
    const executable = probe.status === 0 ? probe.stdout.trim() : '';
    if (isAbsolute(executable)) return executable;
  }
  return undefined;
}
const PYTHON = resolvePython();
const requirePythonForValidator = () => assert.ok(PYTHON,
  'no interpreter that imports jsonschema: set CURATOR_PYTHON or create the project .venv (the real-validator tests never skip)');

/** Stage the validator and its schemas into workbench/ as harness/curator/session.py does. */
async function stageWorkbench(root) {
  const curator = join(root, 'workbench/harness/curator'), schemas = join(root, 'workbench/schemas');
  await mkdir(curator, { recursive: true });
  await mkdir(schemas, { recursive: true });
  await writeNodeFile(join(root, 'workbench/harness/__init__.py'), '');
  await writeNodeFile(join(curator, '__init__.py'), '');
  for (const name of ['check.py', 'validate.py', 'temporal.py', 'containers.py', 'hint_resolutions.py']) await copyFile(join(REPOSITORY, 'harness/curator', name), join(curator, name));
  for (const name of ['contracts.py', 'jsonio.py', 'watch_terminal.py', 'finish_up.py']) {
    await copyFile(join(REPOSITORY, 'harness', name), join(root, 'workbench/harness', name));
  }
  for (const name of ['curator-fact.schema.json', 'curator-submission.schema.json', 'hint-resolution.schema.json']) {
    await copyFile(join(REPOSITORY, 'schemas', name), join(schemas, name));
  }
}

const TOKEN = 'a1'.repeat(32);
const BROKER_URL = `http://127.0.0.1:41999/cap/${TOKEN}`;
const ACTOR_ID = 'actor-3';
// The real gate staged into workbench/ still names its own schema versions (harness/curator is not this host's);
// the fixtures that exercise it follow the gate, and the prompt tests below pin the live /5, /8 and /7 names.
const gateSource = name => readFileSync(join(REPOSITORY, 'harness/curator', name), 'utf8');
const GATE = { submission: /SUBMISSION = '([^']+)'/.exec(gateSource('check.py'))[1], fact: /FACT = '([^']+)'/.exec(gateSource('check.py'))[1],
  knowledge: /expected (curator-knowledge\/\d+)/.exec(gateSource('validate.py'))[1] };
const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j1ioAAAAASUVORK5CYII=', 'base64');
export const configuration = () => ({
  schema: 'curator-host/3', service_tier: 'default', effort: 'medium', max_requests: 6, request_timeout_seconds: 10, wall_seconds: 60,
  max_context_images: 16, workbench_timeout_seconds: 5, broker_url: BROKER_URL, actor_id: ACTOR_ID,
  model: { id: 'openai/gpt-6.1-terra', name: 'Terra', reasoning: true, input: ['text', 'image'],
    cost: { input: 1, output: 5, cacheRead: 0.05, cacheWrite: 1.25 }, contextWindow: 262144, maxTokens: 4096,
    thinkingLevelMap: { medium: 'medium' },
    compat: { supportsDeveloperRole: false, supportsStore: false, supportsUsageInStreaming: true, supportsReasoningEffort: true,
      supportsStrictMode: false, maxTokensField: 'max_completion_tokens', thinkingFormat: 'openrouter',
      openRouterRouting: { only: ['openai'], order: ['openai'], allow_fallbacks: false, require_parameters: true } } },
});

function sse(calls, usage = { prompt_tokens: 120, completion_tokens: 15, total_tokens: 135, cost: 0.0002,
  prompt_tokens_details: { cached_tokens: 100 }, completion_tokens_details: { reasoning_tokens: 4 } }, prefix = 'call', metadata = {}) {
  const delta = { role: 'assistant', ...(calls.length ? { tool_calls: calls.map(([name, args], index) => ({
    index, id: `${prefix}-${name}-${index}`, type: 'function', function: { name, arguments: JSON.stringify(args) } })) } : { content: 'done' }) };
  const chunks = [{ id: 'g', model: 'backend', choices: [{ index: 0, delta, finish_reason: null }] },
    { id: 'g', model: 'backend', choices: [{ index: 0, delta: {}, finish_reason: calls.length ? 'tool_calls' : 'stop' }] },
    { id: 'g', model: 'backend', choices: [], usage, ...metadata }];
  return new Response(chunks.map(chunk => 'data: ' + JSON.stringify(chunk) + '\n\n').join('') + 'data: [DONE]\n\n',
    { headers: { 'content-type': 'text/event-stream' } });
}

async function workspace(t) {
  const root = await mkdtemp(join(tmpdir(), 'curator-host-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  for (const name of ['trace/frames', 'knowledge', 'submissions', 'drafts', 'resolutions', 'scratch', 'workbench']) await mkdir(join(root, name), { recursive: true });
  await writeNodeFile(join(root, 'trace/frames/s-2.png'), png);
  await writeNodeFile(join(root, 'brief.md'), '# Session brief');
  return root;
}

// A minimal backing snapshot at v0 and a validation context outside workspace/.
const SEALED = '0123456789abcdef0123456789abcdef';
const FRAME = `${SEALED}-1`;
async function knowledge(root, t = null) {
  await stageWorkbench(root);
  const backing = `${root}.backing`;
  if (t) t.after(() => rm(backing, { recursive: true, force: true }));
  await mkdir(backing, { recursive: true });
  await writeNodeFile(join(backing, 'facts.jsonl'), '');
  await writeNodeFile(join(backing, 'knowledge.json'), JSON.stringify({ schema: GATE.knowledge, game: 'g' }));
  await writeNodeFile(join(backing, 'provenance.json'), JSON.stringify({ frames: {}, frame_clocks: {}, sessions: {}, branches: {}, restores: [] }));
  await writeNodeFile(join(backing, 'validation-context.json'), JSON.stringify({
    base_version: 'v0', session_id: 'session', eligible_hints: {}, published_hint_versions: ['v0'], reserved_ids: [], reserved_state_keys: [], reserved_sessions: { sessions: {}, branches: {}, restores: [] },
    session_kind: 'admission', window_frames: { [FRAME]: { session: 's1', actor: 'actor-1', step: 1, order: [1, 1, 1] } },
    session_labels: { [SEALED]: { name: 's1', world: null, lineage: null, parent_checkpoint_sha256: null, session_ordinal: 1, context: {} } }, declared_axes: [] }));
  return backing;
}
const addFact = (id, base) => JSON.stringify({ schema: GATE.submission, base_version: base, summary: `add ${id}`,
  changes: [{ op: 'add_fact', fact: { schema: GATE.fact, record: 'fact', id, statement_kind: 'observation',
    tags: [], text: 'An observed rule.', scope: {}, links: [], citations: [FRAME] } }] });
const sha256 = async path => createHash('sha256').update(await readFile(path)).digest('hex');
const validatorOptions = backing => ({ python: PYTHON, env: { PATH: '/usr/bin:/bin', PYTHONDONTWRITEBYTECODE: '1', CURATOR_KNOWLEDGE_BACKING: backing }, timeoutSeconds: 60 });

async function session(t, replies, overrides = {}, prepare = undefined) {
  const root = await workspace(t);
  const backing = await prepare?.(root, t);
  const events = [], payloads = [];
  let index = 0;
  const fetch = async (url, init) => {
    payloads.push({ url, headers: init.headers, raw_body: init.body, body: JSON.parse(init.body) });
    const next = replies[index++];
    return typeof next === 'function' ? next(init) : next;
  };
  const baseEnv = { PATH: '/usr/bin:/bin' };
  const resolvedEnv = overrides.env ? { ...overrides.env } : baseEnv;
  if (backing && !Object.hasOwn(resolvedEnv, 'CURATOR_KNOWLEDGE_BACKING')) resolvedEnv.CURATOR_KNOWLEDGE_BACKING = backing;
  const result = await runCurator({ configuration: configuration(), systemPrompt: 'frozen prompt', brief: '# Session brief', cwd: root,
    ...overrides, env: resolvedEnv, fetch,
    onEvent: event => { events.push(event); overrides.onEvent?.(event); } });
  return { root, events, payloads, result };
}

test('the configuration is closed and matches what the proxy forwards', () => {
  assert.doesNotThrow(() => validateConfiguration(configuration()));
  assert.doesNotThrow(() => validateConfiguration({ ...configuration(), text_only: false, max_context_images: 1 }));
  assert.doesNotThrow(() => validateConfiguration({ ...configuration(), text_only: true, max_context_images: 0,
    service_tier: 'flex', request_timeout_seconds: 1800 }));
  const mutate = change => { const value = configuration(); change(value); return value; };
  for (const bad of [
    mutate(c => { c.model.compat.maxTokensField = 'max_tokens'; }),
    mutate(c => { c.model.compat.openRouterRouting.allow_fallbacks = true; }),
    mutate(c => { c.model.compat.openRouterRouting.only = ['openai', 'other']; }),
    mutate(c => { c.model.baseUrl = 'https://openrouter.ai/api/v1'; }),
    mutate(c => { c.api_key = 'secret'; }),
    mutate(c => { c.effort = 'high'; }),
    mutate(c => { c.model.id = 'no-vendor'; }),
    mutate(c => { c.context_image_block = 9; }),
    mutate(c => { c.schema = 'curator-host/1'; }),
    mutate(c => { c.schema = 'curator-host/2'; }),
    mutate(c => { c.budget_usd = 1; }),
    mutate(c => { c.max_spend_usd = '1'; }),
    mutate(c => { delete c.broker_url; }),
    mutate(c => { c.actor_id = 'actor 3'; }),
    mutate(c => { c.actor_id = 3; }),
    mutate(c => { c.broker_url = `http://localhost:41999/cap/${TOKEN}`; }),
    mutate(c => { delete c.service_tier; }),
    mutate(c => { c.service_tier = 'auto'; }),
    mutate(c => { c.service_tier = 1; }),
    mutate(c => { c.text_only = 'false'; }),
    mutate(c => { c.text_only = undefined; }),
    mutate(c => { c.max_context_images = 0; }),
    mutate(c => { c.text_only = false; c.max_context_images = 0; }),
    mutate(c => { c.text_only = true; c.max_context_images = -1; }),
    mutate(c => { c.max_context_images = 0.5; }),
    mutate(c => { c.max_context_images = 17; }),
    mutate(c => { c.request_timeout_seconds = 1801; }),
  ]) assert.throws(() => validateConfiguration(bad));
});

test('only the spend broker capability URL on loopback is an endpoint', () => {
  assert.equal(SCHEMA, 'curator-host/3');
  assert.ok(validBrokerUrl(`http://127.0.0.1:5000/cap/${TOKEN}`));
  assert.ok(validBrokerUrl(`http://127.0.0.1:65535/cap/${TOKEN}`));
  for (const url of ['https://openrouter.ai', `http://localhost:5000/cap/${TOKEN}`, `https://127.0.0.1:5000/cap/${TOKEN}`,
    'http://127.0.0.1:5000', 'http://127.0.0.1:5000/x', `http://127.0.0.1:5000/cap/${TOKEN}/`, `http://127.0.0.1:5000/cap/${TOKEN}\n`,
    `http://127.0.0.1:5000/cap/${TOKEN}?x=1`, `http://user@127.0.0.1:5000/cap/${TOKEN}`, `http://127.0.0.1:65536/cap/${TOKEN}`,
    `http://127.0.0.1:05000/cap/${TOKEN}`, `http://127.0.0.1:5000/cap/${TOKEN.slice(1)}`, `http://127.0.0.1:5000/cap/${TOKEN.toUpperCase()}`,
    'http://evil.example:80', undefined, 5000]) {
    assert.equal(validBrokerUrl(url), false, String(url));
  }
});

test('a wire USD amount is canonical: exact decimal text with no m flag', () => {
  assert.equal(USD_PATTERN.source, '^(?:0|[1-9][0-9]*)(?:\\.[0-9]*[1-9])?$');
  assert.equal(USD_PATTERN.flags, '');
  for (const good of ['0', '1', '10', '0.5', '12.034', '0.000001']) assert.equal(validUsd(good), true, good);
  for (const bad of ['0\n', '1\n', '01', '1.0', '1.', '.5', '+1', '-1', '1e-3', '0x1', ' 1', '1 ', '', '1.50', 1, 0.5, null, undefined]) {
    assert.equal(validUsd(bad), false, JSON.stringify(bad));
  }
});

test('a scripted session lists, writes a submission and a draft, views a frame and finishes', async t => {
  requirePythonForValidator();
  const submission = JSON.parse(addFact('f1', 'v0'));
  const { root, events, payloads, result } = await session(t, [
    sse([['list_dir', { path: 'trace/frames' }], ['view_frame', { frames: ['s-2'] }]]),
    sse([['write_file', { path: 'submissions/s1/submission.json', content: JSON.stringify(submission) }],
      ['write_file', { path: 'drafts/idea/notes.md', content: 'unfinished' }], ['read_file', { path: '../secret' }]]),
    sse([['validate_submission', { submission: 's1' }], ['finish', { summary: 'wrote one submission' }],
      ['write_file', { path: 'submissions/s1/submission.json', content: addFact('after-finish', 'v0') }]]),
  ], { python: PYTHON }, knowledge);
  assert.deepEqual(result, { ok: true, reason: 'finished', requests: 3, tool_calls: 8 });
  assert.equal(JSON.parse(await readFile(join(root, 'submissions/s1/submission.json'), 'utf8')).base_version, 'v0');
  assert.equal(await readFile(join(root, 'drafts/idea/notes.md'), 'utf8'), 'unfinished');
  // The request the broker sees: allowed fields only, correlation headers and no credential, explicit default tier.
  const body = payloads[0].body;
  assert.equal(payloads[0].url, `${BROKER_URL}/api/v1/chat/completions`);
  const requestIds = payloads.map(payload => new Headers(payload.headers).get('x-enactive-request-id'));
  assert.deepEqual(requestIds, ['request-1', 'request-2', 'request-3']);
  for (const { headers } of payloads) {
    const seen = new Headers(headers);
    assert.equal(seen.get('x-enactive-actor-id'), ACTOR_ID);
    assert.equal(seen.get('authorization'), null);
    assert.equal(seen.get('x-api-key'), null);
  }
  assert.equal(body.max_completion_tokens, 4096);
  for (const forbidden of ['max_tokens', 'prompt_cache_key', 'user', 'plugins', 'models']) assert.equal(body[forbidden], undefined);
  assert.ok(payloads.every(payload => payload.body.service_tier === 'default'));
  assert.deepEqual(body.reasoning, { effort: 'medium' });
  assert.deepEqual(body.provider, configuration().model.compat.openRouterRouting);
  assert.deepEqual(body.tools.map(tool => tool.function.name),
    ['list_dir', 'read_file', 'view_frame', 'write_file', 'validate_submission', 'run_workbench', 'finish']);
  assert.ok(payloads[1].body.messages.some(m => JSON.stringify(m).includes('data:image/png;base64,')));
  // Telemetry: tokens, cost and tool outcomes; never the token.
  const ends = events.filter(event => event.type === 'request-end');
  assert.equal(ends.length, 3);
  assert.deepEqual([ends[0].prompt_tokens, ends[0].completion_tokens, ends[0].cached_tokens, ends[0].reasoning_tokens, ends[0].cost], [120, 15, 100, 4, 0.0002]);
  const calls = events.filter(event => event.type === 'tool-call');
  assert.deepEqual(calls.map(call => [call.name, call.ok]), [['list_dir', true], ['view_frame', true], ['write_file', true],
    ['write_file', true], ['read_file', false], ['validate_submission', true], ['finish', true], ['write_file', false]]);
  assert.ok(calls.every(call => call.bytes > 0 && call.duration_ms >= 0));
  assert.equal(events[0].type, 'host-start');
  assert.equal(events[0].requested_service_tier, 'default');
  assert.equal(events.at(-1).type, 'host-end');
  assert.ok(!JSON.stringify(events).includes(TOKEN));
  assert.ok(!JSON.stringify(payloads.map(p => p.body)).includes(TOKEN));
  assert.ok(!JSON.stringify(payloads.map(p => [...new Headers(p.headers)])).includes(TOKEN));
});

test('the actor header is omitted when the configuration names no actor', async t => {
  const config = configuration();
  delete config.actor_id;
  const { payloads, result } = await session(t, [finishReply()], { configuration: config });
  assert.equal(result.ok, true);
  assert.equal(new Headers(payloads[0].headers).get('x-enactive-actor-id'), null);
  assert.equal(new Headers(payloads[0].headers).get('x-enactive-request-id'), 'request-1');
});

// The broker's refusal: a distinct status and header, never an upstream 429 (tools/spend_broker.py `refuse`).
const brokerRefusal = (code = 'spend-reserve-reached', status = 402, headers = {}) => new Response(
  JSON.stringify({ error: { type: 'broker_refusal', code, message: 'refused' } }),
  { status, headers: { 'content-type': 'application/json', 'x-enactive-broker-refusal': code, ...headers } });

test('a broker refusal ends cleanly and retains submitted work without a retry', async t => {
  requirePythonForValidator();
  const content = addFact('f1', 'v0');
  const { root, events, result, payloads } = await session(t, [
    sse([['write_file', { path: 'submissions/s1/submission.json', content }],
      ['validate_submission', { submission: 's1' }]]),
    brokerRefusal(),
  ], { python: PYTHON }, knowledge);
  assert.deepEqual(result, { ok: true, reason: 'broker-refusal', requests: 2, tool_calls: 2 });
  assert.equal(payloads.length, 2);
  assert.equal(await readFile(join(root, 'submissions/s1/submission.json'), 'utf8'), content);
  const refusal = events.filter(event => event.type === 'request-end').at(-1);
  assert.equal(refusal.status, 402);
  assert.equal(refusal.failure.kind, 'broker-refusal');
  assert.deepEqual(events.filter(event => event.type === 'broker-refusal').map(({ type, request_id, actor_id, code, status }) =>
    ({ type, request_id, actor_id, code, status })),
  [{ type: 'broker-refusal', request_id: 'request-2', actor_id: ACTOR_ID, code: 'spend-reserve-reached', status: 402 }]);
  assert.ok(events.every(event => event.type !== 'abort'));
});

test('a policy refusal is classified before upstream retry logic even with Retry-After', async t => {
  for (const [name, reply] of [
    ['402 with Retry-After', () => brokerRefusal('spend-reserve-reached', 402, { 'retry-after': '1' })],
    ['402 on a 5xx-looking code', () => brokerRefusal('upstream-unavailable', 402)],
    ['402 shaped like a 429 body', () => new Response(JSON.stringify({ error: { code: 429 } }),
      { status: 402, headers: { 'x-enactive-broker-refusal': 'rate-limited', 'retry-after': '0', 'x-should-retry': 'true' } })],
  ]) await t.test(name, async sub => {
    const { result, payloads, events } = await session(sub, [reply, finishReply()]);
    assert.equal(result.reason, 'broker-refusal');
    assert.equal(result.ok, true);
    assert.equal(payloads.length, 1);
    assert.equal(events.filter(event => event.type === 'request-end' && event.retry).length, 0);
    assert.equal(events.filter(event => event.type === 'broker-refusal').length, 1);
  });
});

test('a revoked capability or a non-402 broker refusal stops the session', async t => {
  for (const [code, status, reason] of [['broker-revoked', 402, 'broker-revoked'], ['unknown-capability', 401, 'broker-refusal'],
    ['bad-correlation', 400, 'broker-refusal']]) await t.test(`${status} ${code}`, async sub => {
    const { result, payloads, events } = await session(sub, [brokerRefusal(code, status), finishReply()]);
    assert.deepEqual(result, { ok: false, reason, requests: 1, tool_calls: 0 });
    assert.equal(payloads.length, 1);
    assert.equal(events.find(event => event.type === 'broker-refusal').code, code);
  });
});

test('a broker refusal aborts when required submission validation is missing', async t => {
  requirePythonForValidator();
  const path = 'submissions/01/submission.json';
  const replacement = addFact('unchecked', 'v0');
  const refusal = () => brokerRefusal();
  await t.test('text-only submission', async t => {
    const config = { ...configuration(), text_only: true, max_context_images: 0 };
    const { result, payloads } = await session(t, [sse([['write_file', { path, content: replacement }]]), refusal],
      { python: PYTHON, configuration: config }, knowledge);
    assert.deepEqual(result, { ok: false, reason: 'unvalidated-submissions', requests: 2, tool_calls: 1 });
    assert.equal(payloads.length, 2);
  });
  await t.test('replacement of a validated file', async t => {
    const { result, payloads } = await session(t, [
      sse([['write_file', { path, content: addFact('initial', 'v0') }], ['validate_submission', { submission: '01' }]]),
      sse([['write_file', { path, content: replacement }]]),
      refusal,
    ], { python: PYTHON }, knowledge);
    assert.deepEqual(result, { ok: false, reason: 'unvalidated-submissions', requests: 3, tool_calls: 3 });
    assert.equal(payloads.length, 3);
  });
});

test('write_file refuses everything outside the writable directories', async t => {
  const root = await workspace(t);
  await symlink(tmpdir(), join(root, 'drafts/out'));
  await symlink(join(root, 'brief.md'), join(root, 'scratch/link'));
  for (const path of ['../x', 'submissions/../knowledge/x', '/tmp/x', 'knowledge/facts.jsonl', 'trace/x', 'brief.md', 'workbench/x',
    'submissions', 'submissions/', 'drafts/out/x', 'scratch/link', 'scratch/a\\b', '', 'submissions/\0x']) {
    await assert.rejects(writeTool(root, { path, content: 'x' }), { name: 'ToolError' }, path);
  }
  await assert.rejects(writeTool(root, { path: 'scratch/big', content: 'x'.repeat(524289) }), { name: 'ToolError' });
  assert.equal(await readFile(join(root, 'brief.md'), 'utf8'), '# Session brief');
  await writeTool(root, { path: 'scratch/deep/er/file.txt', content: 'ok' });
  assert.equal(await readFile(join(root, 'scratch/deep/er/file.txt'), 'utf8'), 'ok');
});

test('write_file requires a valid draft ID directory and a file beneath it', async t => {
  const root = await workspace(t);
  for (const path of ['drafts/idea.md', 'drafts/idea/', 'drafts/idea/.', 'drafts/idea.md/notes.md',
    'drafts/Idea/notes.md', 'drafts/-idea/notes.md', `drafts/${'a'.repeat(65)}/notes.md`]) {
    await assert.rejects(writeTool(root, { path, content: 'x' }),
      { name: 'ToolError', message: /drafts\/<draft-id>\/<file>/ }, path);
  }
  for (const name of ['manifest.json', 'MANIFEST.JSON', 'Manifest.Json', 'Manifest.Json/notes.md']) {
    await assert.rejects(writeTool(root, { path: `drafts/1-idea/${name}`, content: '{}' }),
      { name: 'ToolError', message: /manifest\.json is reserved/ }, name);
  }
  assert.deepEqual(await readdir(join(root, 'drafts')), []);
  const path = 'drafts/1-idea/research/notes.md';
  assert.equal((await writeTool(root, { path, content: 'notes' })).isError, false);
  assert.equal(await readFile(join(root, path), 'utf8'), 'notes');
});

test('write_file replaces a file by renaming a whole new one into its path', async t => {
  const root = await workspace(t);
  await writeTool(root, { path: 'submissions/01/submission.json', content: 'first' });
  // A second name for the old file keeps the old bytes: the write made a new file, never truncated the old one.
  await link(join(root, 'submissions/01/submission.json'), join(root, 'scratch/old'));
  await writeTool(root, { path: 'submissions/01/submission.json', content: 'second, longer' });
  assert.equal(await readFile(join(root, 'submissions/01/submission.json'), 'utf8'), 'second, longer');
  assert.equal(await readFile(join(root, 'scratch/old'), 'utf8'), 'first');
  assert.deepEqual(await readdir(join(root, 'submissions/01')), ['submission.json'], 'no temporary file is left');
  // A failed write leaves neither a partial file nor a temporary one.
  await mkdir(join(root, 'scratch/folder'));
  await assert.rejects(writeTool(root, { path: 'scratch/folder', content: 'x' }), { name: 'ToolError' });
  const draft = join(root, 'drafts/idea');
  await mkdir(draft);
  await chmod(draft, 0o555);
  try {
    await assert.rejects(writeTool(root, { path: 'drafts/idea/new.md', content: 'x' }), { name: 'ToolError' });
  } finally { await chmod(draft, 0o755); }
  assert.deepEqual((await readdir(join(root, 'scratch'))).sort(), ['folder', 'old']);
  assert.deepEqual(await readdir(draft), []);
});

test('write_file writes a destination name near the file-system limit, since the temporary name is short', async t => {
  const root = await workspace(t);
  for (const length of [240, 255]) {
    const name = 'n'.repeat(length);
    assert.equal((await writeTool(root, { path: `drafts/idea/${name}`, content: `long ${length}` })).isError, false);
    assert.equal(await readFile(join(root, 'drafts/idea', name), 'utf8'), `long ${length}`);
  }
  assert.deepEqual((await readdir(join(root, 'drafts/idea'))).map(name => name.length).sort(), [240, 255], 'no temporary file is left');
});

test('validate_submission refuses names and files outside one submission directory', async t => {
  const root = await workspace(t);
  await mkdir(join(root, 'submissions/folder/submission.json'), { recursive: true });
  await mkdir(join(root, 'submissions/linked'));
  await symlink(join(root, 'brief.md'), join(root, 'submissions/linked/submission.json'));
  await symlink(join(root, 'submissions/folder'), join(root, 'submissions/alias'));
  for (const submission of ['', '.', '..', '../x', 'a/b', 'a\\b', 'a\nb', 'a\0b', 'x'.repeat(256), 'missing', 'folder', 'linked', 'alias', 7]) {
    await assert.rejects(validateSubmission(root, { submission }, { python: '/bin/sh', env: {}, timeoutSeconds: 5 }),
      { name: 'ToolError' }, String(submission));
  }
});

test('validate_submission reports a validator that cannot run without leaking its output', async t => {
  const root = await workspace(t);
  await writeTool(root, { path: 'submissions/01/submission.json', content: '{}' });
  const fake = join(root, 'scratch/python');
  for (const [script, expected] of [
    ['echo not json; echo noise >&2', /the validator returned an unexpected result/],
    ['echo "error: expected curator-knowledge/6" >&2; exit 2', /could not run: error: expected curator-knowledge\/6/],
    ['echo \'{"ok":true,"all_passed":true,"submission":"02","prefix":[],"diagnostics":[],"scope_changes":[]}\'', /unexpected result/],
  ]) {
    await writeNodeFile(fake, `#!/bin/sh\n${script}\n`);
    await chmod(fake, 0o755);
    const result = await validateSubmission(root, { submission: '01' }, { python: fake, env: { PATH: '/usr/bin:/bin' }, timeoutSeconds: 5 });
    assert.equal(result.isError, true);
    assert.equal(result.validation, null);
    assert.match(result.content[0].text, expected);
  }
});

test('validate_submission runs the real validator over the ordered prefix', async t => {
  requirePythonForValidator();
  const root = await workspace(t);
  const backing = await knowledge(root, t);
  await writeTool(root, { path: 'submissions/01/submission.json', content: addFact('f1', 'v7') });
  await writeTool(root, { path: 'submissions/02/submission.json', content: addFact('f2', 'v0') });
  await writeTool(root, { path: 'submissions/03/submission.json', content: addFact('f3', 'v1') });
  const rejectedFirst = await validateSubmission(root, { submission: '02' }, validatorOptions(backing));
  assert.equal(rejectedFirst.isError, false);
  assert.deepEqual([rejectedFirst.validation.ok, rejectedFirst.validation.all_passed], [true, false]);
  assert.deepEqual(rejectedFirst.validation.prefix.map(row => row.status), ['rejected', 'passed']);
  const text = rejectedFirst.content[0].text;
  assert.match(text, /^submission 02: passes \(nothing was published\)/);
  assert.match(text, /Not every submission up to it passes/);
  assert.match(text, /- 01: rejected, v0 -> \(no new version\)\n {2}diagnostic: .*based on v7 but the published version is v0/);
  assert.match(text, /- 02: passed, v0 -> v1/);
  // A rejected earlier submission does not advance the version, so 03 (expecting v1) passes after 02.
  const third = await validateSubmission(root, { submission: '03' }, validatorOptions(backing));
  assert.deepEqual(third.validation.prefix.map(row => [row.id, row.status, row.candidate_version]),
    [['01', 'rejected', null], ['02', 'passed', 'v1'], ['03', 'passed', 'v2']]);
});

test('finish returns structural hint diagnostics and accepts a repaired proposal without retaining rejected content', async t => {
  requirePythonForValidator();
  const original = {hint_id:'water', about:['water-location'], outcome:'incorporated',
    publication_version:'v1', fact_ids:['f1']};
  const proposal = row => ['write_file', {path:'resolutions/hint-resolutions.json',
    content:JSON.stringify({schema:'curator-hint-resolutions/1', resolutions:[row]})}];
  const finish = ['finish', {summary:'done'}];
  const {events, payloads, result} = await session(t, [
    sse([['write_file', {path:'submissions/01/submission.json', content:addFact('f1', 'v0')}],
      proposal({...original, about:['private-rejected-text']}), finish]),
    sse([proposal(original), finish]),
  ], {python:PYTHON}, async (root, t) => {
    const backing = await knowledge(root, t);
    const path = join(backing, 'validation-context.json');
    const context = JSON.parse(await readFile(path));
    context.eligible_hints.water = ['water-location'];
    await writeNodeFile(path, JSON.stringify(context));
    return backing;
  });
  assert.equal(result.ok, true);
  const finishes = events.filter(event => event.type === 'tool-call' && event.name === 'finish');
  assert.deepEqual(finishes.map(event => event.ok), [false, true]);
  assert.equal(finishes[0].error_kind, 'resolutions-rejected');
  assert.equal(finishes[0].error, '1 hint resolution diagnostics; first: about must match the player hint at resolutions[0].about (const)');
  const diagnostics = payloads[1].body.messages.filter(message => message.role === 'tool').at(-1).content;
  assert.match(JSON.stringify(diagnostics), /about must match the player hint/);
  assert.doesNotMatch(JSON.stringify(events), /private-rejected-text/);
});

test('ordinary admission with a rejected submission still finishes when editorial proposals are valid', async t => {
  requirePythonForValidator();
  const deferred = {hint_id:'water', about:['water-location'], outcome:'deferred',
    publication_version:null, fact_ids:[]};
  const {events, result} = await session(t, [
    sse([
      ['write_file', {path:'submissions/01/submission.json', content:addFact('f1', 'v9')}],
      ['write_file', {path:'resolutions/hint-resolutions.json',
        content:JSON.stringify({schema:'curator-hint-resolutions/1', resolutions:[deferred]})}],
      ['finish', {summary:'deferred pending hint despite rejected draft submission'}],
    ]),
  ], {python:PYTHON}, async (root, t) => {
    const backing = await knowledge(root, t);
    const path = join(backing, 'validation-context.json');
    const context = JSON.parse(await readFile(path));
    context.eligible_hints.water = ['water-location'];
    await writeNodeFile(path, JSON.stringify(context));
    return backing;
  });
  assert.equal(result.ok, true);
  assert.deepEqual(events.filter(event => event.type === 'tool-call' && event.name === 'finish').map(event => event.ok), [true]);
  const [validated] = events.filter(event => event.type === 'submission-validated');
  assert.equal(validated.all_passed, false);
});
test('validate_submission passes a submission directory name that starts with "-" as a value', async t => {
  requirePythonForValidator();
  const root = await workspace(t);
  const backing = await knowledge(root, t);
  await writeTool(root, { path: 'submissions/-repair/submission.json', content: addFact('f1', 'v0') });
  const result = await validateSubmission(root, { submission: '-repair' }, validatorOptions(backing));
  assert.equal(result.isError, false, result.content[0].text);
  assert.deepEqual([result.validation.submission, result.validation.ok, result.validation.all_passed], ['-repair', true, true]);
  assert.deepEqual(result.validation.prefix.map(row => [row.id, row.status]), [['-repair', 'passed']]);
});

test('validate_submission works past four fifths of the budget and records only an all-passing prefix', async t => {
  requirePythonForValidator();
  const env = { PATH: '/usr/bin:/bin' };
  const replies = [
    () => sse([['write_file', { path: 'submissions/01/submission.json', content: addFact('f1', 'v0') }],
      ['write_file', { path: 'submissions/02/submission.json', content: addFact('f1', 'v1') }]]),
    ...Array.from({ length: 3 }, () => () => sse([['list_dir', {}]])),
    // The fifth request uses 5/6 of the budget: reading is refused, validation is not.
    () => sse([['list_dir', {}], ['validate_submission', { submission: '01' }], ['validate_submission', { submission: '02' }],
      ['validate_submission', { submission: '../01' }]]),
    () => sse([['finish', { summary: 'validated' }]]),
  ];
  const { root, events, payloads, result } = await session(t, replies, { env, python: PYTHON }, knowledge);
  assert.equal(result.ok, true);
  const calls = events.filter(event => event.type === 'tool-call').slice(-5);
  assert.deepEqual(calls.map(call => [call.name, call.ok]), [['list_dir', false], ['validate_submission', true],
    ['validate_submission', true], ['validate_submission', false], ['finish', true]]);
  assert.match(calls[0].error, /budget is nearly spent/);
  const validated = events.filter(event => event.type === 'submission-validated');
  assert.equal(validated.length, 2, 'a refused call records nothing');
  assert.deepEqual(validated.map(({ type, submission, ok, all_passed, prefix }) => ({ type, submission, ok, all_passed, prefix })), [
    { type: 'submission-validated', submission: '01', ok: true, all_passed: true,
      prefix: [{ path: 'submissions/01/submission.json', sha256: await sha256(join(root, 'submissions/01/submission.json')) }] },
    // 02 repeats f1, so it is rejected and nothing is authorized for a provider-error close-out.
    { type: 'submission-validated', submission: '02', ok: false, all_passed: false, prefix: [] },
  ]);
  assert.ok(validated.every(event => typeof event.wall_time === 'string' && typeof event.monotonic_ms === 'number'));
  // The model sees each verdict and the rejection's diagnostic.
  const shown = JSON.stringify(payloads.at(-1).body.messages);
  assert.match(shown, /submission 01: passes/);
  assert.match(shown, /submission 02: rejected/);
  assert.match(shown, /f1/);
});

test('eight-request hygiene reads four times, repairs a rejection, revalidates and finishes', async t => {
  requirePythonForValidator();
  const config = { ...configuration(), max_requests: 8, text_only: true, max_context_images: 0 };
  const list = ['list_dir', {}];
  const write = base => ['write_file', { path: 'submissions/01/submission.json', content: addFact('f1', base) }];
  const validate = ['validate_submission', { submission: '01' }];
  const replies = [...Array.from({ length: 4 }, () => sse([list])),
    sse([list, write('v7')]), sse([validate]), sse([write('v0'), validate]), sse([['finish', { summary: 'repaired' }]])];
  const { result, events, payloads, root } = await session(t, replies, { python: PYTHON, configuration: config }, knowledge);
  assert.deepEqual(result, { ok: true, reason: 'finished', requests: 8, tool_calls: 10 });
  assert.match(JSON.stringify(payloads[4].body.messages), /Reading tools are now refused/);
  assert.doesNotMatch(JSON.stringify(payloads[3].body.messages.at(-1)), /refused/);
  assert.match(JSON.stringify(payloads[6].body.messages), /based on v7 but the published version is v0/);
  assert.deepEqual(events.filter(event => event.type === 'tool-call').map(({ name, ok }) => [name, ok]), [
    ['list_dir', true], ['list_dir', true], ['list_dir', true], ['list_dir', true], ['list_dir', false],
    ['write_file', true], ['validate_submission', true], ['write_file', true], ['validate_submission', true], ['finish', true],
  ]);
  const verdicts = events.filter(event => event.type === 'submission-validated');
  assert.deepEqual(verdicts.map(({ ok, all_passed }) => [ok, all_passed]), [[false, false], [true, true]]);
  assert.equal(verdicts[1].prefix[0].sha256, await sha256(join(root, 'submissions/01/submission.json')));
});

test('a text-only budget below four requests refuses reading from the first request', () => {
  const limits = { maxRequests: 3, textOnly: true };
  const first = budgetNote({ ...limits, requests: 0 });
  assert.equal(first.readingClosed, true);
  assert.match(first.text, /Reading tools are now refused/);
});

test('each note states whether the reply it asks for may still read', () => {
  // Eight text-only requests read through request 4: the note before request 5 is the first to refuse.
  const notes = Array.from({ length: 8 }, (_, used) => budgetNote({ requests: used, maxRequests: 8, textOnly: true }));
  assert.deepEqual(notes.map(note => note.readingClosed), [false, false, false, false, true, true, true, true]);
  assert.deepEqual(notes.map((_, used) => readingClosedAt(used + 1, 8, true)), notes.map(note => note.readingClosed));
  // Six requests of a full session: reading closes at 5/6 >= 0.8, the fifth request.
  const full = Array.from({ length: 6 }, (_, used) => budgetNote({ requests: used, maxRequests: 6 }).readingClosed);
  assert.deepEqual(full, [false, false, false, false, true, true]);
});

test('finish checks a replacement against its current bytes, and a reply without a tool call after its rejection is answered', async t => {
  // The #1402 path: finish rejects a replaced submission, the model replies without a tool call, and the
  // host answers with a continuation note instead of ending the session unfinished.
  requirePythonForValidator();
  const config = { ...configuration(), max_requests: 8 };
  const path = 'submissions/01/submission.json';
  const initial = addFact('first', 'v0');
  const replacement = addFact('replacement', 'v7');
  const replies = [
    sse([['write_file', { path, content: initial }], ['validate_submission', { submission: '01' }]]),
    sse([['write_file', { path, content: replacement }], ['finish', { summary: 'replacement' }]]),
    sse([]),
    sse([['write_file', { path, content: addFact('repaired', 'v0') }], ['finish', { summary: 'repaired' }]]),
  ];
  const { root, result, events, payloads } = await session(t, replies, { python: PYTHON, configuration: config }, knowledge);
  assert.deepEqual(result, { ok: true, reason: 'finished', requests: 4, tool_calls: 6 });
  const finishes = events.filter(event => event.type === 'tool-call' && event.name === 'finish');
  assert.deepEqual(finishes.map(event => event.ok), [false, true]);
  assert.equal(finishes[0].error_kind, 'submission-rejected');
  assert.match(finishes[0].error, /^1 of 1 submissions rejected; first 01 \(\d+ diagnostics/);
  assert.ok(finishes[0].error.length <= TOOL_FAILURE_CHARS);
  assert.ok(!('error_kind' in finishes[1]) && !('error' in finishes[1]));
  assert.match(JSON.stringify(payloads[2].body.messages), /based on v7 but the published version is v0/);
  assert.deepEqual(events.filter(event => event.type === 'continuation-note').map(({ request_id, count }) => [request_id, count]),
    [['request-4', 1]]);
  assert.ok(payloads[3].body.messages.some(message => bodyText(message) === CONTINUATION_NOTE));
  const [passed, rejected, repaired] = events.filter(event => event.type === 'submission-validated');
  assert.notEqual(passed.prefix[0].sha256, rejected.rejected[0].sha256);
  assert.deepEqual(rejected.rejected.map(row => row.path), [path]);
  assert.deepEqual(repaired.prefix, [{ path, sha256: await sha256(join(root, path)) }]);
});

test('a failed tool call records a bounded classification and reason, never its output', async t => {
  requirePythonForValidator();
  // A workbench that prints and exits 3; no validator is staged, so validation cannot run.
  const { events, result } = await session(t, [
    sse([['read_file', { path: 'missing.txt' }], ['run_workbench', { args: ['steps'] }],
      ['write_file', { path: 'submissions/01/submission.json', content: addFact('f1', 'v0') }],
      ['validate_submission', { submission: '01' }], ['list_dir', {}]]),
    sse([['finish', { summary: 'done' }]]),
  ], { python: PYTHON }, async root => {
    await mkdir(join(root, 'workbench/harness/trace'), { recursive: true });
    for (const name of ['harness/__init__.py', 'harness/trace/__init__.py']) await writeNodeFile(join(root, 'workbench', name), '');
    await writeNodeFile(join(root, 'workbench/harness/trace/workbench.py'),
      'import sys\nprint("workbench-output-" * 20)\nprint("workbench-output-", file=sys.stderr)\nsys.exit(3)\n');
  });
  assert.equal(result.ok, true);
  const calls = events.filter(event => event.type === 'tool-call');
  assert.deepEqual(calls.map(({ name, ok, error_kind }) => [name, ok, error_kind]), [
    ['read_file', false, 'refused'], ['run_workbench', false, 'nonzero-exit'], ['write_file', true, undefined],
    ['validate_submission', false, 'validation-unavailable'], ['list_dir', true, undefined], ['finish', true, undefined]]);
  assert.equal(calls[0].error, 'no such file: missing.txt');
  assert.equal(calls[1].error, 'exit code 3');
  assert.match(calls[3].error, /^validator exit code /);
  assert.ok(calls.every(call => call.error === undefined || call.error.length <= TOOL_FAILURE_CHARS));
  assert.doesNotMatch(JSON.stringify(events), /workbench-output-/);
});

test('validation telemetry omits submitted values, and SDK-rejected calls are accounted once', async t => {
  requirePythonForValidator();
  const secret = 'SECRET_MARKER_VALUE_12345';
  const badSubmission = JSON.stringify({
    schema: 'curator-submission/5', base_version: 'v0',
    operations: [{ op: 'add_fact', fact: { schema: 'curator-fact/8', record: 'fact', id: secret, statement_kind: secret } }],
  });
  const { result, events } = await session(t, [
    sse([['write_file', { path: 'submissions/01/submission.json', content: addFact('ok', 'v0') }]]),
    sse([['write_file', { path: 'submissions/01/submission.json', content: badSubmission }], ['finish', { summary: 'bad' }]]),
    sse([['finish', {}], ['no_such_tool', { secret }]]),
    sse([['write_file', { path: 'submissions/01/submission.json', content: addFact('fixed', 'v0') }], ['finish', { summary: 'fixed' }]]),
  ], { python: PYTHON, configuration: { ...configuration(), max_requests: 8 } }, knowledge);
  assert.equal(result.ok, true);
  const calls = events.filter(event => event.type === 'tool-call');
  const rejectedFinish = calls.find(call => call.name === 'finish' && call.error_kind === 'submission-rejected');
  assert.ok(rejectedFinish);
  assert.doesNotMatch(JSON.stringify(events), new RegExp(secret));
  const invalidFinish = calls.filter(call => call.name === 'finish' && call.error_kind === 'invalid-arguments');
  const unknownTool = calls.filter(call => call.name === 'no_such_tool' && call.error_kind === 'unknown-tool');
  assert.equal(invalidFinish.length, 1);
  assert.equal(unknownTool.length, 1);
  assert.equal(result.tool_calls, calls.length);
});

async function runHost(t, respond, args, config = configuration(), prepare = undefined) {
  const root = await workspace(t);
  await prepare?.(root);
  const server = createServer(async (request, response) => {
    for await (const _chunk of request) { /* drain */ }
    const reply = await respond();
    response.writeHead(reply.status, Object.fromEntries(reply.headers));
    response.end(await reply.text());
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => server.close(resolve)));
  const brokerUrl = `http://127.0.0.1:${server.address().port}/cap/${TOKEN}`;
  await writeNodeFile(join(root, 'scratch/config.json'), JSON.stringify({ ...config, broker_url: brokerUrl }));
  const child = spawn(process.execPath, [fileURLToPath(new URL('../run.mjs', import.meta.url)), ...(args ?? ['--config', 'scratch/config.json'])], {
    cwd: root, stdio: ['ignore', 'pipe', 'pipe'],
    env: { PATH: '/usr/bin:/bin' },
  });
  let stdout = '';
  child.stdout.on('data', chunk => { stdout += chunk; });
  const code = await new Promise(resolve => child.on('close', resolve));
  const events = stdout.trim().split('\n').map(line => JSON.parse(line));
  return { code, end: events.at(-1), events };
}

test('run.mjs distinguishes Flex deferral, provider errors and other failures', async t => {
  assert.equal(PROVIDER_ERROR_EXIT_CODE, 75);
  assert.equal(FLEX_DEFERRED_EXIT_CODE, 76);
  const deferred = await runHost(t, () => rateLimit({}), undefined, { ...configuration(), service_tier: 'flex' });
  assert.deepEqual([deferred.code, deferred.end.reason], [76, 'flex-capacity-deferred']);
  const refused = await runHost(t, () => new Response(JSON.stringify({ error: { message: 'refused' } }), { status: 400 }));
  assert.deepEqual([refused.code, refused.end.type, refused.end.reason], [75, 'host-end', 'provider-error']);
  const unfinished = await runHost(t, () => sse([]));
  assert.deepEqual([unfinished.code, unfinished.end.reason], [1, 'ended-without-finish']);
  const invalid = await runHost(t, () => sse([]), ['--wrong']);
  assert.deepEqual([invalid.code, invalid.end.reason], [1, 'invalid-arguments']);
  const finished = await runHost(t, () => sse([['finish', { summary: 'ok' }]]));
  assert.deepEqual([finished.code, finished.end.reason], [0, 'finished']);
});

test('a direct text-only launch fails closed on a missing or symlinked grooming.md before any provider request', async t => {
  const hygiene = { ...configuration(), text_only: true, max_context_images: 0 };
  let requested = 0;
  const respond = () => { requested++; return sse([['finish', { summary: 'ok' }]]); };
  const missing = await runHost(t, respond, undefined, hygiene);
  assert.deepEqual([missing.code, missing.end.reason], [1, 'invalid-grooming']);
  const symlinked = await runHost(t, respond, undefined, hygiene, async root => {
    await writeNodeFile(join(root, 'real-grooming.md'), '# Hygiene instructions');
    await symlink(join(root, 'real-grooming.md'), join(root, 'grooming.md'));
  });
  assert.deepEqual([symlinked.code, symlinked.end.reason], [1, 'invalid-grooming']);
  const present = await runHost(t, respond, undefined, hygiene, root => writeNodeFile(join(root, 'grooming.md'), '# Hygiene instructions'));
  assert.deepEqual([present.code, present.end.reason], [0, 'finished']);
  assert.equal(requested, 1);
});

test('run.mjs defers only typed Flex rate limits carried by HTTP 200 SSE', async t => {
  const metadata = { error_type: 'rate_limit_exceeded' };
  const cases = [
    ['flex', { code: 429, metadata }, {}, true],
    ['flex', { code: 429 }, {}, true],
    ['flex', { metadata }, {}, true],
    ['default', { code: 429, metadata }, {}, false],
    ['flex', { code: 502 }, {}, false],
  ];
  for (const [service_tier, error, headers, deferred] of cases) {
    const body = ': OPENROUTER PROCESSING\n\nevent: error\ndata: ' +
      JSON.stringify({ error: { message: 'SECRET rate_limit_exceeded 429', ...error }, usage: null }) + '\n\n';
    const { code, end, events } = await runHost(t,
      () => new Response(body, { headers: { 'content-type': 'text/event-stream', ...headers } }),
      undefined, { ...configuration(), service_tier });
    assert.equal(code, deferred ? FLEX_DEFERRED_EXIT_CODE : PROVIDER_ERROR_EXIT_CODE);
    assert.equal(end.reason, deferred ? 'flex-capacity-deferred' : 'provider-error');
    assert.equal(end.requests, 1);
    const request = events.find(event => event.type === 'request-end');
    assert.equal(request.status, 200);
    assert.equal(request.usage_reported, false);
    assert.deepEqual([request.failure.kind, request.failure.phase], deferred
      ? ['flex-capacity-deferred', 'stream-error'] : ['sdk-stream-error-unknown', 'before-first-chunk']);
    assert.ok(!JSON.stringify(events).includes('SECRET'));
  }
});

test('Flex observes an error after a normal chunk across response boundaries', async t => {
  const chunks = [
    'data: {"id":"gen-test","choices":[]}\r\n\r',
    '\nevent: error\r\ndata: {"error":{"co',
    'de":429}}\r\n\r',
    '\n',
  ];
  const encoder = new TextEncoder();
  const body = new ReadableStream({ start(controller) {
    for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
    controller.close();
  } });
  const { result, events } = await session(t, [new Response(body, { headers: { 'content-type': 'text/event-stream' } })],
    { configuration: { ...configuration(), service_tier: 'flex' } });
  assert.equal(result.reason, 'flex-capacity-deferred');
  assert.equal(events.find(event => event.type === 'provider-generation').generation_id, 'gen-test');
  assert.deepEqual(events.find(event => event.type === 'request-end').failure,
    { kind: 'flex-capacity-deferred', phase: 'stream-error' });
});

const liveEnv = { CURATOR_LIVE_INGESTION: '1' };
const flexConfiguration = () => ({ ...configuration(), service_tier: 'flex', request_timeout_seconds: 20 });

function streamRateLimit({ before = '', headers = {}, fields = {} } = {}) {
  const error = { message: 'capacity briefly unavailable', code: 429, metadata: { error_type: 'rate_limit_exceeded' } };
  return new Response(before + ': queued\n\ndata: ' + JSON.stringify({ error, ...fields }) + '\n\ndata: [DONE]\n\n',
    { headers: { 'content-type': 'text/event-stream', ...headers } });
}

test('live Flex ingestion retries one byte-identical pre-output SSE request after 5–10 seconds of jitter', async t => {
  for (const [draw, delay] of [[0, 5000], [0.99999, 10000]]) await t.test(`jitter selects ${delay} ms`, async sub => {
    sub.mock.method(Math, 'random', () => draw);
    const wait = [];
    const schedule = globalThis.setTimeout;
    sub.mock.method(globalThis, 'setTimeout', (callback, ms, ...args) => {
      if (ms === delay) { wait.push(ms); return schedule(callback, 0, ...args); }
      return schedule(callback, ms, ...args);
    });
    const { result, events, payloads } = await session(sub, [streamRateLimit(), sse([['finish', { summary: 'ok' }]])],
      { configuration: flexConfiguration(), env: liveEnv });
    assert.deepEqual(wait, [delay]);
    assert.deepEqual([result.reason, result.requests], ['finished', 2]);
    assert.equal(payloads[0].raw_body, payloads[1].raw_body);
    const [retried, finished] = events.filter(e => e.type === 'request-end');
    assert.deepEqual([retried.status, retried.retry, retried.failure], [200, true,
      { kind: 'flex-capacity-deferred', phase: 'stream-error' }]);
    assert.equal(finished.retry, undefined);
  });
});

test('live Flex permits just one SSE retry across the session and still diagnoses the last 429', async t => {
  t.mock.method(Math, 'random', () => 0);
  const schedule = globalThis.setTimeout;
  const waits = [];
  t.mock.method(globalThis, 'setTimeout', (callback, ms, ...args) => {
    if (ms === 5000) { waits.push(ms); return schedule(callback, 0, ...args); }
    return schedule(callback, ms, ...args);
  });
  for (const replies of [
    [streamRateLimit(), streamRateLimit()],
    [streamRateLimit(), sse([['list_dir', {}]]), streamRateLimit()],
  ]) {
    const { result, events } = await session(t, replies, { configuration: flexConfiguration(), env: liveEnv });
    assert.deepEqual([result.reason, result.requests], ['flex-capacity-deferred', replies.length]);
    const ends = events.filter(e => e.type === 'request-end');
    assert.equal(ends.filter(e => e.retry).length, 1);
    assert.deepEqual(ends.at(-1).failure, { kind: 'flex-capacity-deferred', phase: 'stream-error' });
  }
  assert.deepEqual(waits, [5000, 5000]);
});

test('ineligible SSE requests finish with no retry wait', async t => {
  const cases = [
    ['hygiene', { text_only: true, max_context_images: 0 }, {}, liveEnv],
    ['non-live session', {}, {}, undefined],
    ['veto header', {}, { headers: { 'x-should-retry': 'false' } }, liveEnv],
    ['output before the error', {}, { before: 'data: {"id":"gen-test","choices":[{"index":0,"delta":{"content":"already streamed"}}]}\n\n' }, liveEnv],
    ['delta in the error event', {}, { fields: { delta: { content: 'already generated' } } }, liveEnv],
    ['no request slot', { max_requests: 1 }, {}, liveEnv],
    ['wall deadline', { wall_seconds: 4 }, {}, liveEnv],
    ['request deadline', { request_timeout_seconds: 4 }, {}, liveEnv],
  ];
  for (const [name, config, response, env] of cases) await t.test(name, async sub => {
    const { result, events } = await session(sub, [streamRateLimit(response)],
      { configuration: { ...flexConfiguration(), ...config }, env });
    assert.deepEqual([result.reason, result.requests], ['flex-capacity-deferred', 1]);
    assert.ok(events.every(e => !e.retry));
    assert.deepEqual(events.find(e => e.type === 'request-end').failure,
      { kind: 'flex-capacity-deferred', phase: 'stream-error' });
  });
});

test('cancelling during live Flex SSE backoff prevents the second request', async t => {
  const controller = new AbortController();
  const schedule = globalThis.setTimeout;
  t.mock.method(Math, 'random', () => 0);
  let waiting = false;
  t.mock.method(globalThis, 'setTimeout', (callback, ms, ...args) => {
    if (ms === 5000) { waiting = true; queueMicrotask(() => controller.abort()); }
    return schedule(callback, ms, ...args);
  });
  const { result, events } = await session(t, [streamRateLimit()], {
    configuration: flexConfiguration(), env: liveEnv, signal: controller.signal,
  });
  assert.ok(waiting);
  assert.deepEqual([result.reason, result.requests], ['cancelled', 1]);
  assert.equal(events.filter(e => e.retry).length, 1);
});

test('read tools stay inside the workspace, refuse links and binary files', async t => {
  const root = await workspace(t);
  const outside = await mkdtemp(join(tmpdir(), 'curator-outside-'));
  t.after(() => rm(outside, { recursive: true, force: true }));
  await writeNodeFile(join(outside, 'secret'), 'planted secret');
  await symlink(join(outside, 'secret'), join(root, 'scratch/leak'));
  await symlink(outside, join(root, 'scratch/leakdir'));
  for (const path of ['../secret', `${outside}/secret`, 'scratch/leak', 'scratch/leakdir/secret', 'trace/frames/s-2.png', 'nope']) {
    await assert.rejects(readTool(root, { path }), { name: 'ToolError' }, path);
  }
  await assert.rejects(listDir(root, { path: '..' }), { name: 'ToolError' });
  await assert.rejects(listDir(root, { path: 'scratch/leakdir' }), { name: 'ToolError' });
  await assert.rejects(viewFrame(root, { frame: '../brief' }), { name: 'ToolError' });
  await assert.rejects(viewFrame(root, { frame: 'missing' }), { name: 'ToolError' });
  assert.match((await readTool(root, { path: 'brief.md' })).content[0].text, /Session brief/);
  const bounded = await readTool(root, { path: 'brief.md', max_bytes: 4 });
  assert.match(bounded.content[0].text, /^# Se\n\[truncated: 11 more bytes; use offset=4\]/);
  const listing = (await listDir(root, { path: 'scratch' })).content[0].text;
  assert.match(listing, /link\t-\tleak/);
});

test('every request ends with a budget note, and past four fifths reading tools are refused', async t => {
  // Five requests of a budget of six: the fifth reply asks to read, after 4/6 > 0.5 and 5/6 > 0.8.
  const replies = [...Array.from({ length: 5 }, () => () => sse([['list_dir', {}]])), () => sse([['finish', { summary: 'done' }]])];
  const { events, payloads } = await session(t, replies);
  const notes = payloads.map(payload => payload.body.messages.at(-1));
  assert.ok(notes.every(note => note.role === 'user' && /^Budget: \d+ of 6 requests used/.test(String(note.content?.[0]?.text ?? note.content))));
  assert.match(String(notes[3].content?.[0]?.text ?? notes[3].content), /More than half is spent/);
  assert.match(String(notes[5].content?.[0]?.text ?? notes[5].content), /Reading tools are now refused/);
  const lists = events.filter(event => event.type === 'tool-call' && event.name === 'list_dir');
  assert.equal(lists.at(-1).ok, false);
  assert.match(lists.at(-1).error, /budget is nearly spent/);
  // Every earlier note stays in the history, unchanged, where it was first sent (#489's cache finding).
  const kept = payloads.at(-1).body.messages.filter(m => /^Budget:/.test(String(m.content?.[0]?.text ?? m.content ?? '')));
  assert.deepEqual(kept.map(m => JSON.stringify(m)), notes.map(m => JSON.stringify(m)));
});

test('only the request count moves the phase; the note shows no dollars', async () => {
  const { budgetNote } = await import('../host.mjs');
  assert.match(budgetNote({ requests: 60, maxRequests: 100 }).text, /a submission for changes you can support/);
  assert.match(budgetNote({ requests: 85, maxRequests: 100 }).text, /refused/);
  assert.doesNotMatch(budgetNote({ requests: 10, maxRequests: 100 }).text, /half|refused/);
  assert.doesNotMatch(budgetNote({ requests: 60, maxRequests: 100, spent: 5, budget: 1 }).text, /\$/);
  assert.doesNotMatch(budgetNote({ requests: 10, maxRequests: 100, spent: 5, budget: 1 }).text, /half|refused|\$/);
});

test('the request limit stops the host and telemetry says why', async t => {
  const replies = Array.from({ length: 8 }, () => () => sse([['list_dir', {}]]));
  const { result, events } = await session(t, replies, { configuration: { ...configuration(), max_requests: 2 } });
  assert.equal(result.ok, false);
  assert.equal(result.reason, 'request-limit');
  assert.equal(events.filter(event => event.type === 'request-start').length, 2);
});

test('a provider refusal ends the session with the status, not a retry loop', async t => {
  const refusal = () => new Response(JSON.stringify({ error: { message: 'fields not allowed: x' } }), { status: 400 });
  const { result, events, payloads } = await session(t, [refusal, refusal]);
  assert.equal(result.reason, 'provider-error');
  assert.equal(payloads.length, 1);
  const end = events.find(event => event.type === 'request-end');
  assert.equal(end.status, 400);
  assert.equal(end.failure.kind, 'http-error');
  assert.equal(end.failure.phase, 'http-error');
  assert.ok(!JSON.stringify(events).includes('fields not allowed'));
});

test('stream failures have bounded diagnostics without provider error text or new retries', async t => {
  const data = value => `data: ${JSON.stringify(value)}\n\n`;
  const chunk = { id: 'g', choices: [{ index: 0, delta: {}, finish_reason: null }] };
  const cases = [
    ['error-event', data({ error: { message: 'SECRET provider detail', metadata: { error_type: 'SECRET-type' } } }), 'sdk-stream-error-unknown', 'before-first-chunk'],
    ['malformed', 'data: {SECRET malformed\n\n', 'malformed-sse-json', 'before-first-chunk'],
    ['malformed-before-rate-limit', 'data:\n\n' + data({ error: { code: 429 } }), 'malformed-sse-json', 'before-first-chunk'],
    ['eof', data(chunk), 'missing-finish-reason', 'streaming'],
    ['unknown-finish', data({ id: 'g', choices: [{ index: 0, delta: {}, finish_reason: 'SECRET' }] }) + 'data: [DONE]\n\n', 'sdk-stream-error-unknown', 'after-finish'],
  ];
  for (const [name, body, kind, phase] of cases) await t.test(name, async child => {
    const { result, events, payloads } = await session(child,
      [new Response(body, { headers: { 'content-type': 'text/event-stream' } })],
      { configuration: { ...configuration(), service_tier: 'flex' } });
    assert.equal(result.reason, 'provider-error');
    assert.equal(payloads.length, 1);
    const end = events.find(event => event.type === 'request-end');
    assert.equal(end.status, 200);
    assert.equal(end.failure.kind, kind);
    assert.equal(end.failure.phase, phase);
    assert.equal(end.failure.provider_error_type, null);
    assert.equal(end.usage_reported, false);
    assert.ok(!JSON.stringify(events).includes('SECRET'));
  });
});

test('a body failure after a valid finish stays an unknown stream failure', async t => {
  let pulls = 0;
  const body = new ReadableStream({ pull(controller) {
    if (pulls++ === 0) controller.enqueue(new TextEncoder().encode('data: ' + JSON.stringify({
      id: 'g', choices: [{ index: 0, delta: {}, finish_reason: 'stop' }],
    }) + '\n\n'));
    else controller.error(new Error('SECRET body failure'));
  } });
  const { events, result, payloads } = await session(t, [new Response(body, { headers: { 'content-type': 'text/event-stream' } })]);
  assert.equal(result.reason, 'provider-error');
  assert.equal(payloads.length, 1);
  const end = events.find(event => event.type === 'request-end');
  assert.equal(end.failure.kind, 'sdk-stream-error-unknown');
  assert.equal(end.failure.phase, 'after-finish');
  assert.equal(end.failure.finish_reason, 'stop');
  assert.ok(!JSON.stringify(events).includes('SECRET'));
});

test('a generation lookup reference survives a later stream failure without exposing error content', async t => {
  for (const id of ['gen-fixture_123', 'SECRET not an id', 'gen-' + 'x'.repeat(151)]) await t.test(id.slice(0, 24), async child => {
    const chunk = { id, choices: [{ index: 0, delta: { role: 'assistant' }, finish_reason: null }] };
    const data = value => 'data: ' + JSON.stringify(value) + '\n\n';
    const body = data(chunk) + data(chunk) + data({ error: { message: 'SECRET provider error' } });
    const { result, events } = await session(child, [new Response(body, { headers: { 'content-type': 'text/event-stream' } })]);
    assert.equal(result.reason, 'provider-error');
    const refs = events.filter(event => event.type === 'provider-generation');
    assert.deepEqual(refs.map(({ request_id, generation_id }) => ({ request_id, generation_id })),
      id === 'gen-fixture_123' ? [{ request_id: 'request-1', generation_id: id }] : []);
    assert.ok(!JSON.stringify(events).includes('SECRET'));
  });
});

test('a completed response without accounting is explicit without manufacturing usage', async t => {
  const { events, payloads } = await session(t, [sse([['finish', { summary: 'ok' }]], {})]);
  assert.equal(payloads.length, 1);
  const end = events.find(event => event.type === 'request-end');
  assert.equal(end.failure.kind, 'missing-usage');
  assert.equal(end.failure.phase, 'after-finish');
  assert.equal(end.prompt_tokens, null);
  assert.equal(end.cost, null);
});

test('one retry follows a gateway error, counted as a request', async t => {
  for (const status of [502, 520, 521, 522, 523, 524]) await t.test(String(status), async sub => {
    const gateway = () => new Response('bad gateway', { status, headers: {'retry-after-ms': '0'} });
    const { result, events } = await session(sub, [gateway, sse([['finish', { summary: 'ok' }]])]);
    assert.equal(result.ok, true);
    assert.equal(result.requests, 2);
    assert.deepEqual(events.filter(event => event.type === 'request-end' && event.retry).map(event => event.status), [status]);
  });
});

test('broker gateway refusals use transient retries and report exhaustion as a provider error', async t => {
  for (const [status, code] of [[502, 'upstream-failed'], [503, 'upstream-unavailable'], [504, 'upstream-stall']]) {
    await t.test(String(status), async sub => {
      const { result, events } = await session(sub, [
        () => brokerRefusal(code, status), sse([['finish', { summary: 'ok' }]]),
      ]);
      assert.deepEqual([result.ok, result.requests], [true, 2]);
      assert.equal(events.find(event => event.type === 'broker-refusal').status, status);
      assert.equal(events.filter(event => event.type === 'request-end' && event.retry).length, 1);
    });
  }
  await t.test('exhausted', async sub => {
    const refusal = () => brokerRefusal('upstream-stall', 504);
    const { result } = await session(sub, [refusal, refusal]);
    assert.deepEqual([result.ok, result.reason, result.requests], [false, 'provider-error', 2]);
  });
});

test('503 transient admission refusals and 402 broker-closing end the window cleanly without blind 1 s retries', async t => {
  for (const [status, code] of [[503, 'rate-breaker-open'], [503, 'concurrency-limit'], [402, 'broker-closing']]) {
    await t.test(`${status} ${code}`, async sub => {
      const { result, events } = await session(sub, [
        () => new Response(JSON.stringify({ error: { type: 'broker_refusal', code, message: 'refused' } }), {
          status,
          headers: { 'x-enactive-broker-refusal': code, 'x-enactive-broker-dispatched': '0', 'retry-after': '60' },
        }),
        sse([['finish', { summary: 'unreachable' }]]),
      ]);
      assert.deepEqual([result.ok, result.reason, result.requests], [true, 'broker-refusal', 1]);
      const refusal = events.find(event => event.type === 'broker-refusal');
      assert.deepEqual([refusal.code, refusal.status, refusal.retry_after], [code, status, 60]);
      assert.equal(events.filter(event => event.type === 'request-end' && event.retry).length, 0);
    });
  }
});

test('a gateway error on the last request that may read is not retried into a note that would contradict the refusal', async t => {
  const gateway = () => new Response('bad gateway', { status: 503 });
  assert.equal(readingClosedAt(4, 6), false);
  assert.equal(readingClosedAt(5, 6), true);
  const list = sse([['list_dir', {}]]);
  const { result, events, payloads } = await session(t, [() => sse([['list_dir', {}]]), () => sse([['list_dir', {}]]),
    () => sse([['list_dir', {}]]), gateway, list]);
  assert.deepEqual([result.ok, result.reason, result.requests], [false, 'provider-error', 4]);
  assert.equal(payloads.length, 4);
  assert.equal(events.filter(event => event.type === 'request-end' && event.retry).length, 0);
  assert.doesNotMatch(JSON.stringify(payloads[3].body.messages.at(-1)), /refused/);
});

const rateLimit = headers => new Response(JSON.stringify({ error: { code: 429,
  message: 'credit verification timed out', metadata: { limit_source: 'openrouter_admission_control' } } }),
{ status: 429, headers });
async function waitFor(predicate) {
  const end = performance.now() + 5000;
  while (!predicate() && performance.now() < end) await realDelay(5);
  assert.ok(predicate(), 'reach the actual retry stage before advancing its timer');
  // Let the SDK install its retry timer after the eligible event.
  await realDelay(5);
}

test('429 honors Retry-After seconds and dates before resending identical bytes', async t => {
  for (const date of [false, true]) await t.test(String(date), async sub => {
    sub.mock.timers.enable({ apis: ['setTimeout'] });
    sub.mock.method(Date, 'now', () => 1_800_000_000_000);
    const controller = new AbortController();
    const after = date ? new Date(Date.now() + 10000).toUTCString() : '10';
    let eligible = false, second = false;
    const pending = session(sub, [rateLimit({ 'retry-after': after }), () => {
      second = true; return sse([['finish', { summary: 'ok' }]]);
    }], { configuration: { ...configuration(), request_timeout_seconds: 20 }, signal: controller.signal,
      onEvent: e => { if (e.type === 'request-end' && e.retry) eligible = true; } });
    try {
      await waitFor(() => eligible);
      sub.mock.timers.tick(9999); await realDelay(10);
      assert.equal(second, false);
      sub.mock.timers.tick(1);
      const { result, payloads, events } = await pending;
      assert.equal(result.ok, true); assert.equal(result.requests, 2);
      assert.equal(payloads[0].raw_body, payloads[1].raw_body);
      assert.ok(payloads.every(payload => payload.body.service_tier === 'default'));
      assert.equal(events.filter(e => e.type === 'request-end' && e.retry).length, 1);
    } finally { controller.abort(); }
  });
});

test('429 without an admissible server delay stays terminal and a repeated 429 gets no third attempt', async t => {
  for (const headers of [{}, { 'retry-after': '' }, { 'retry-after': 'soon' }, { 'retry-after': '-1' },
    { 'retry-after': 'Wed, 1' }, { 'retry-after': 'Wed, 1 Jan 2001' },
    { 'retry-after': 'Wed, 31 Feb 2027 00:00:00 GMT' },
    { 'retry-after': '61' }, { 'retry-after': '0', 'x-should-retry': 'false' }]) await t.test(JSON.stringify(headers), async sub => {
    const { result, payloads } = await session(sub, [rateLimit(headers)]);
    assert.equal(result.reason, 'provider-error'); assert.equal(payloads.length, 1);
  });
  const { result, payloads, events } = await session(t, [rateLimit({ 'retry-after': '0' }), rateLimit({ 'retry-after': '0' })]);
  assert.equal(result.reason, 'provider-error'); assert.equal(result.requests, 2); assert.equal(payloads.length, 2);
  assert.equal(payloads[0].raw_body, payloads[1].raw_body);
  assert.equal(events.filter(e => e.type === 'request-end' && e.retry).length, 1);
});

test('retry backoff retains request, host and cancellation ceilings', async t => {
  for (const kind of ['request-limit', 'request-timeout', 'host-timeout', 'cancelled']) await t.test(kind, async sub => {
    sub.mock.timers.enable({ apis: ['setTimeout'] });
    const controller = new AbortController();
    let eligible = false;
    const limits = { ...configuration(), request_timeout_seconds: 20 };
    if (kind === 'request-limit') limits.max_requests = 1;
    if (kind === 'request-timeout') limits.request_timeout_seconds = 1;
    if (kind === 'host-timeout') limits.wall_seconds = 1;
    const pending = session(sub, [rateLimit({ 'retry-after': '10' })], { configuration: limits, signal: controller.signal,
      onEvent: e => { if (e.type === 'request-end' && e.retry) eligible = true; } });
    try {
      if (kind !== 'request-limit') {
        await waitFor(() => eligible);
        if (kind === 'cancelled') controller.abort();
        else sub.mock.timers.tick(1000);
      }
      const { result, payloads, events } = await pending;
      assert.equal(result.reason, kind); assert.equal(result.requests, 1); assert.equal(payloads.length, 1);
      assert.equal(events.filter(event => event.type === 'request-end').length, 1);
    } finally { controller.abort(); }
  });
});

test('the original request deadline also covers the second attempt', async t => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const controller = new AbortController();
  let eligible = false, second = false;
  const pending = session(t, [rateLimit({ 'retry-after': '0.6' }), init => {
    second = true;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => resolve(sse([['finish', { summary: 'too late' }]])), 600);
      init.signal.addEventListener('abort', () => { clearTimeout(timer); reject(new Error('aborted')); }, { once: true });
    });
  }], { configuration: { ...configuration(), request_timeout_seconds: 1 }, signal: controller.signal,
    onEvent: e => { if (e.type === 'request-end' && e.retry) eligible = true; } });
  try {
    await waitFor(() => eligible);
    t.mock.timers.tick(600); await waitFor(() => second);
    t.mock.timers.tick(400);
    const { result, payloads } = await pending;
    assert.equal(result.reason, 'request-timeout'); assert.equal(result.requests, 2);
    assert.equal(payloads[0].raw_body, payloads[1].raw_body);
  } finally { controller.abort(); }
});

test('ending without finish is a failure after a bounded number of continuation notes', async t => {
  const { result, events, payloads } = await session(t, [sse([]), sse([]), sse([])]);
  assert.deepEqual(result, { ok: false, reason: 'ended-without-finish', requests: 3, tool_calls: 0 });
  assert.deepEqual(events.filter(event => event.type === 'continuation-note').map(event => event.count),
    Array.from({ length: MAX_CONTINUATION_NOTES }, (_, index) => index + 1));
  // Each note is appended at the tail: every request extends the one before it.
  for (const [previous, next] of [[0, 1], [1, 2]]) {
    const earlier = payloads[previous].body.messages;
    assert.equal(JSON.stringify(payloads[next].body.messages.slice(0, earlier.length)), JSON.stringify(earlier));
  }
  assert.equal(payloads[2].body.messages.filter(message => bodyText(message) === CONTINUATION_NOTE).length, 2);
  assert.doesNotMatch(CONTINUATION_NOTE, /`|\b(?:CDDA|Cataclysm)\b/);

  // No note is sent once the request budget is spent: a no-tool reply at the request ceiling stops as request-limit.
  const limited = await session(t, [sse([]), sse([])], { configuration: { ...configuration(), max_requests: 2 } });
  assert.deepEqual(limited.result, { ok: false, reason: 'request-limit', requests: 2, tool_calls: 0 });
  assert.equal(limited.events.filter(event => event.type === 'continuation-note').length, 1);

  // Hygiene exhaustion classifies as request-limit whether the 8th reply calls a tool or not.
  const hygieneConfig = { ...configuration(), text_only: true, max_requests: 8 };
  const hygieneNoTool = await session(t, [
    sse([['list_dir', {}]]), sse([['list_dir', {}]]), sse([['list_dir', {}]]), sse([['list_dir', {}]]),
    sse([['write_file', { path: 'drafts/a.txt', content: 'a' }]]), sse([['write_file', { path: 'drafts/b.txt', content: 'b' }]]),
    sse([['write_file', { path: 'drafts/c.txt', content: 'c' }]]), sse([]),
  ], { configuration: hygieneConfig });
  assert.deepEqual(hygieneNoTool.result, { ok: false, reason: 'request-limit', requests: 8, tool_calls: 7 });
  assert.equal(hygieneNoTool.events.filter(event => event.type === 'continuation-note').length, 0);

  // Context capacity stops before emitting or counting a continuation note.
  const fullConfig = configuration();
  const fullUsage = { prompt_tokens: fullConfig.model.contextWindow - fullConfig.model.maxTokens, completion_tokens: 10, total_tokens: fullConfig.model.contextWindow, cost: 0.0001 };
  const atCapacity = await session(t, [sse([], fullUsage), sse([])], { configuration: fullConfig });
  assert.deepEqual(atCapacity.result, { ok: false, reason: 'context-capacity', requests: 1, tool_calls: 0 });
  assert.equal(atCapacity.events.filter(event => event.type === 'continuation-note').length, 0);

  // An expired monotonic wall deadline prevents queuing or dispatching a continuation note.
  const expired = await session(t, [() => {
    const until = performance.now() + 1050;
    while (performance.now() < until) { /* hold loop past 1 s wall deadline */ }
    return sse([]);
  }, sse([])], { configuration: { ...configuration(), wall_seconds: 1 } });
  assert.deepEqual(expired.result, { ok: false, reason: 'host-timeout', requests: 1, tool_calls: 0 });
  assert.equal(expired.events.filter(event => event.type === 'continuation-note').length, 0);
});

const noteOf = body => body.messages.at(-1);
const bodyText = message => typeof message.content === 'string' ? message.content : (message.content ?? []).map(part => part.text ?? '').join('');

function assertStable(payloads) {
  for (const [index, { body }] of payloads.entries()) {
    assert.equal(JSON.stringify({ ...body, messages: undefined }), JSON.stringify({ ...payloads[0].body, messages: undefined }), `request ${index + 1}: tools and fields are stable`);
    assert.equal(JSON.stringify(body.messages[0]), JSON.stringify(payloads[0].body.messages[0]), 'system prompt is stable');
    assert.equal(noteOf(body).role, 'user');
    assert.match(bodyText(noteOf(body)), /^Budget: /, 'the transient note is the tail');
    if (index === 0) continue;
    const previous = payloads[index - 1].body.messages;
    assert.equal(JSON.stringify(body.messages.slice(0, previous.length)), JSON.stringify(previous),
      `request ${index + 1}: previous messages are a byte-identical prefix`);
  }
}

test('serialization: the context notice persists once passed and precedes the capacity stop', async t => {
  const usage = tokens => ({ prompt_tokens: tokens, completion_tokens: 10, total_tokens: tokens + 10, cost: 0.0001 });
  const list = tokens => () => sse([['list_dir', {}]], usage(tokens));
  // Below the line, then past three quarters of the window, then within one output of the end.
  const { result, payloads } = await session(t, [list(10_000), list(200_000), list(230_000), list(258_100), list(100)]);
  assert.equal(result.reason, 'context-capacity');
  assert.equal(payloads.length, 4, 'the stopped request is never sent');
  const warned = payloads.map(payload => /nearly full/.test(bodyText(noteOf(payload.body))));
  assert.deepEqual(warned, [false, false, true, true]);
  assert.match(bodyText(noteOf(payloads[3].body)), /about \d+ tokens of room remain before the host stops the session/);
  assertStable(payloads);
});

test('the context stop uses prior usage, so a legal tool result can enter a higher price tier', async t => {
  const root = await workspace(t);
  await writeNodeFile(join(root, 'scratch/large'), 'x'.repeat(112_004));
  const usage = tokens => ({ prompt_tokens: tokens, completion_tokens: 10, total_tokens: tokens + 10, cost: 0.0001 });
  const config = configuration();
  config.model.maxTokens = 16_384;
  const { result, payloads } = await session(t, [
    sse([['read_file', { path: 'scratch/large', max_bytes: 112_004 }]], usage(244_000)),
    sse([['list_dir', {}]], usage(272_001)),
  ], { cwd: root, configuration: config });
  assert.equal(result.reason, 'context-capacity');
  assert.equal(payloads.length, 2, 'the appended tool result is sent before its usage can trigger the stop');
  assert.ok(JSON.stringify(payloads[1].body.messages).includes('x'.repeat(112_004)));
});

test('serialization: the wall-clock limit warns before the stop but never moves the phase', async () => {
  const { budgetNote, FINISH_AT } = await import('../host.mjs');
  const half = budgetNote({ requests: 1, maxRequests: 100, elapsedSeconds: 50, wallSeconds: 100 });
  assert.match(half.text, /50 of 100 s of time used\. More than half the time is used/);
  const late = budgetNote({ requests: 1, maxRequests: 100, elapsedSeconds: 90, wallSeconds: 100 });
  assert.match(late.text, /The time is nearly up: the host stops the session/);
  // Only requests refuse reading tools; time alone does not.
  assert.ok(late.share < FINISH_AT);
  assert.doesNotMatch(late.text, /refused/);
  assert.doesNotMatch(budgetNote({ requests: 1, maxRequests: 100 }).text, /time used/);
});

test('serialization: a host never sets an affinity header; the proxy owns it', async t => {
  const { payloads } = await session(t, [sse([['list_dir', {}]]), sse([['finish', { summary: 'ok' }]])]);
  for (const payload of payloads) {
    const headers = new Headers(payload.headers);
    for (const name of ['x-session-id', 'x-session-affinity', 'x-client-request-id', 'session_id']) assert.equal(headers.has(name), false, name);
  }
});

// Stand-in PNG bytes with a preserved signature and distinct raw hashes. The proxy fixture
// records request bodies and does not decode the images.
function frameBytes(tag, size = png.length + 1) {
  return Buffer.concat([png, Buffer.alloc(size - png.length, tag)]);
}

const finishReply = () => sse([['finish', { summary: 'done' }]]);
const imageCounts = events => events.filter(event => event.type === 'request-start').map(event => event.image_parts);
const frameCalls = events => events.filter(event => event.type === 'tool-call' && event.name === 'view_frame')
  .map(({ frames, appended_frames, duplicate_frames, capped_frames }) => [frames, appended_frames, duplicate_frames, capped_frames]);
const shownText = payload => payload.body.messages.map(bodyText).join('\n');

test('curator-host/3 transport', async t => {
  await t.test('the 16-image cap takes effect mid-batch and preserves the whole serialized prefix', async sub => {
    const ids = Array.from({ length: 18 }, (_, index) => `frame-${index + 1}`);
    const batches = [ids.slice(0, 3), ids.slice(3, 7), ids.slice(7, 11), ids.slice(11, 15),
      [ids[15], ids[16], 'copy-1', ids[17]]];
    const replies = batches.map((frames, index) => sse([['view_frame', { frames }]], undefined, `batch-${index}`));
    replies.splice(4, 0, new Response('bad gateway', { status: 502 }));
    const { result, events, payloads } = await session(sub, [...replies, finishReply()],
      { configuration: { ...configuration(), max_requests: 10 } }, async root => {
        await Promise.all(ids.map((id, index) => writeNodeFile(join(root, 'trace/frames', `${id}.png`), frameBytes(index))));
        await writeNodeFile(join(root, 'trace/frames/copy-1.png'), frameBytes(0));
      });
    assert.equal(result.ok, true);
    assert.deepEqual(imageCounts(events), [0, 3, 7, 11, 15, 15, 16]);
    assert.equal(payloads[4].raw_body, payloads[5].raw_body);
    assertStable(payloads);
    assert.deepEqual(frameCalls(events).at(-1), [batches.at(-1), ['frame-16'], ['copy-1'], ['frame-17', 'frame-18']]);
    const hash = createHash('sha256').update(frameBytes(0)).digest('hex').slice(0, 12);
    const text = shownText(payloads.at(-1));
    assert.ok(text.includes(`[frame copy-1 is pixel-identical to earlier frame frame-1 (sha256 ${hash}); image not re-appended]`));
    assert.match(text, /frame frame-17 not appended: session image cap reached \(16\/16 images, ~\d+ bytes\)/);
  });

  await t.test('duplicate hashes within one call use the first frame and leave slots for distinct images', async sub => {
    const frames = ['s-2', 'trace/frames/duplicate.png', 'different'];
    const { result, events, payloads, root } = await session(sub, [
      sse([['view_frame', { frames }], ['read_file', { path: 'brief.md', offset: 2, max_bytes: 4 }]]), finishReply(),
    ], { configuration: { ...configuration(), max_context_images: 2 } }, async root => {
      await writeNodeFile(join(root, 'trace/frames/duplicate.png'), png);
      await writeNodeFile(join(root, 'trace/frames/different.png'), frameBytes(10));
    });
    assert.equal(result.ok, true);
    assert.deepEqual(imageCounts(events), [0, 2]);
    assert.deepEqual(frameCalls(events), [[frames, ['s-2', 'different'], ['duplicate'], []]]);
    const { path, offset, max_bytes } = events.find(event => event.name === 'read_file');
    assert.deepEqual({ path, offset, max_bytes }, { path: 'brief.md', offset: 2, max_bytes: 4 });
    assert.match(shownText(payloads[1]), /frame duplicate is pixel-identical to earlier frame s-2/);
    const { sha256, rawBytes, base64Bytes, frameId } = await viewFrame(root, { frame: 'trace/frames/duplicate.png' });
    assert.equal(sha256, createHash('sha256').update(png).digest('hex'));
    assert.deepEqual({ rawBytes, base64Bytes, frameId }, { rawBytes: png.length, base64Bytes: png.toString('base64').length,
      frameId: 'duplicate' });
  });

  await t.test('the byte guard accounts for the whole batch, other calls and the last actual body', async sub => {
    const sizes = { first: 2_800_000, second: 2_900_000, third: 1_000_000,
      fourth: 2_000_000, fifth: 1_000_000, sixth: 1_000_000 };
    const view = (...frames) => ['view_frame', { frames }];
    const replies = [sse([view('first', 'second', 'third'), view('fourth')]), sse([view('fifth', 'sixth')]), finishReply()];
    const { result, events, payloads } = await session(sub, replies, {}, async root => {
      await Promise.all(Object.entries(sizes).map(([id, size], index) =>
        writeNodeFile(join(root, 'trace/frames', `${id}.png`), frameBytes(index, size))));
    });
    assert.equal(result.ok, true);
    assert.equal(REQUEST_BODY_BUDGET_BYTES, 7_500_000);
    assert.deepEqual(imageCounts(events), [0, 2, 3]);
    assert.deepEqual(frameCalls(events), [
      [['first', 'second', 'third'], ['first', 'third'], [], ['second']],
      [['fourth'], [], [], ['fourth']],
      [['fifth', 'sixth'], ['fifth'], [], ['sixth']],
    ]);
    for (const id of ['second', 'fourth', 'sixth']) {
      const match = new RegExp(`frame ${id} not appended: session byte cap reached .*~(\\d+) bytes`).exec(shownText(payloads.at(-1)));
      assert.ok(match, id);
      assert.ok(Number(match[1]) > REQUEST_BODY_BUDGET_BYTES && Number(match[1]) < 8 * 1024 * 1024);
    }
    assert.ok(payloads.every(payload => Buffer.byteLength(payload.raw_body) < REQUEST_BODY_BUDGET_BYTES));
    assertStable(payloads);
  });

  await t.test('Flex is explicit and request-end reports each applied tier or null', async sub => {
    const list = [['list_dir', {}]];
    const { result, events, payloads } = await session(sub, [
      sse(list, undefined, 'first', { service_tier: 'flex' }),
      sse(list, undefined, 'second', { response: { service_tier: 'default' } }),
      finishReply(),
    ], { configuration: { ...configuration(), service_tier: 'flex' } });
    assert.equal(result.ok, true);
    assert.equal(events[0].requested_service_tier, 'flex');
    assert.equal(events[0].text_only, false);
    assert.ok(payloads.every(payload => payload.body.service_tier === 'flex'));
    assert.deepEqual(events.filter(event => event.type === 'request-end').map(event => event.applied_service_tier),
      ['flex', 'default', null]);
  });

  for (const [name, headers, textOnly, reason] of [
    ['Flex capacity without Retry-After', {}, false, 'flex-capacity-deferred'],
    ['Flex capacity above the delay ceiling', { 'retry-after': '121' }, false, 'flex-capacity-deferred'],
    ['text-only Flex capacity even with Retry-After', { 'retry-after': '0' }, true, 'flex-capacity-deferred'],
    ['broker refusal on the Flex route', { 'retry-after': '0' }, false, 'broker-refusal'],
  ]) await t.test(name, async sub => {
    const { result, events, payloads } = await session(sub, [reason === 'broker-refusal' ? brokerRefusal('spend-reserve-reached', 402, headers) : rateLimit(headers)], {
      configuration: { ...configuration(), service_tier: 'flex', text_only: textOnly, max_context_images: textOnly ? 0 : 16 },
    });
    assert.equal(result.ok, reason === 'broker-refusal');
    assert.equal(result.reason, reason);
    assert.equal(payloads.length, 1);
    assert.equal(events[0].text_only, textOnly);
    assert.equal(events[0].tools.includes('view_frame'), !textOnly);
    assert.equal(payloads[0].body.tools.some(tool => tool.function.name === 'view_frame'), !textOnly);
    assert.deepEqual(events.find(event => event.type === 'request-end').failure, { kind: reason, phase: 'http-error' });
    assert.ok(events.every(event => event.type !== 'abort'));
  });

  await t.test('Flex waits up to 120 seconds and a repeated 429 defers the window', async sub => {
    sub.mock.timers.enable({ apis: ['setTimeout'] });
    const controller = new AbortController();
    let eligible = false, second = false;
    const pending = session(sub, [rateLimit({ 'retry-after': '120' }), () => {
      second = true;
      return rateLimit({ 'retry-after': '1' });
    }], { configuration: { ...configuration(), service_tier: 'flex', request_timeout_seconds: 1800, wall_seconds: 1900 },
      signal: controller.signal, onEvent: event => { if (event.type === 'request-end' && event.retry) eligible = true; } });
    try {
      await waitFor(() => eligible);
      sub.mock.timers.tick(119_999);
      await realDelay(10);
      assert.equal(second, false);
      sub.mock.timers.tick(1);
      const { result, events, payloads } = await pending;
      assert.deepEqual([result.ok, result.reason, result.requests], [false, 'flex-capacity-deferred', 2]);
      assert.equal(payloads[0].raw_body, payloads[1].raw_body);
      const ends = events.filter(event => event.type === 'request-end');
      assert.deepEqual(ends.map(event => [event.status, event.retry, event.applied_service_tier]), [[429, true, null], [429, undefined, null]]);
      assert.deepEqual(ends[1].failure, { kind: 'flex-capacity-deferred', phase: 'http-error' });
    } finally { controller.abort(); }
  });

  await t.test('Flex defers when the request budget has no second attempt', async sub => {
    const { result, events } = await session(sub, [rateLimit({ 'retry-after': '0' })], {
      configuration: { ...configuration(), service_tier: 'flex', max_requests: 1 },
    });
    assert.deepEqual([result.ok, result.reason, result.requests], [false, 'flex-capacity-deferred', 1]);
    assert.deepEqual(events.find(event => event.type === 'request-end').failure,
      { kind: 'flex-capacity-deferred', phase: 'http-error' });
  });

  for (const [name, reply] of [
    ['gateway', () => new Response('bad gateway', { status: 502 })],
    ['network', () => { throw new Error('network failure'); }],
  ]) await t.test(`text-only sessions get zero ${name} retries`, async sub => {
    const { result, events, payloads } = await session(sub, [reply], {
      configuration: { ...configuration(), text_only: true, max_context_images: 0 },
    });
    assert.equal(result.reason, 'provider-error');
    assert.equal(payloads.length, 1);
    assert.ok(events.every(event => !event.retry));
  });

  await t.test('knowledge search and get dispatch with the backing path, while trace commands keep their module', async sub => {
    const root = await workspace(sub);
    const python = join(root, 'workbench/interpreter');
    await writeNodeFile(python, '#!/bin/sh\nprintf "%s\\n" "$CURATOR_KNOWLEDGE_BACKING" "$@"\n', { mode: 0o700 });
    const backing = join(root, 'private/knowledge');
    const commands = [['knowledge', 'search', 'state reading'], ['knowledge', 'get', 'fact-1'], ['steps', '../trace']];
    const { result, events, payloads } = await session(sub, [
      sse(commands.map(args => ['run_workbench', { args }])), finishReply(),
    ], { cwd: root, python, env: { CURATOR_KNOWLEDGE_BACKING: backing } });
    assert.equal(result.ok, true);
    assert.deepEqual(events.filter(event => event.name === 'run_workbench').map(event => event.ok), [true, true, true]);
    const text = shownText(payloads[1]);
    for (const args of [
      ['harness.curator.search', 'search', 'state reading'], ['harness.curator.search', 'get', 'fact-1'],
      ['harness.trace.workbench', 'steps', '../trace'],
    ]) assert.ok(text.includes([backing, '-m', ...args].join('\n')), args.join(' '));
  });
});

test('the live instructions name only the current curator contracts', () => {
  const read = name => readFileSync(fileURLToPath(new URL(`../${name}`, import.meta.url)), 'utf8');
  const prompt = read('prompt.md'), grooming = read('grooming.md');
  for (const name of ['curator-submission/5', 'curator-fact/8', 'curator-knowledge/7']) assert.ok(prompt.includes(name), name);
  assert.ok(grooming.includes('curator-submission/5') && grooming.includes('curator-fact/8'));
  for (const retired of ['curator-submission/4', 'curator-fact/7', 'curator-knowledge/6', 'admission citations']) {
    assert.ok(!prompt.includes(retired) && !grooming.includes(retired), retired);
  }
  assert.match(prompt, /\[session_ordinal, actor_ordinal, op_seq\]/);
});

// ---------------------------------------------------------------- production instructions, state matrix

const REAL_PROMPT = readFileSync(new URL('../prompt.md', import.meta.url), 'utf8');
const REAL_GROOMING = readFileSync(new URL('../grooming.md', import.meta.url), 'utf8');

test('the shared prompt teaches only admission and hygiene, real files and no fake commands', () => {
  for (const [name, content] of [['prompt.md', REAL_PROMPT], ['grooming.md', REAL_GROOMING]]) {
    assert.doesNotMatch(content, /`grooming`|boundary grooming|dollars|trace\/memory\.json|python -m harness/, name);
    assert.doesNotMatch(content, /\b(?:Claude|Anthropic|OpenAI|GPT|Gemini|Codex)\b/, name);
  }
  assert.match(REAL_PROMPT, /`admission` or `hygiene`/);
  // final.txt belongs to a whole-admission trace only; a rolling window removes it.
  assert.match(REAL_PROMPT, /final\.txt.*only in a whole-admission trace, never in a window/);
});

test('the shared prompt keeps its inspection and authoring rules game-general', () => {
  const prompt = REAL_PROMPT.replace(/\s+/g, ' ');
  assert.doesNotMatch(prompt, /\b(?:combat|injur\w*|healing|character-status)\b/i);
  assert.match(prompt, /visible starting mode or screen, the exact observed input actions .*? observed result/);
  assert.match(prompt, /volatile world state as standalone keyed facts/);
  assert.match(prompt, /MUST update the affected citing world-article claim block/);
});

test('the submission example records an observed shifted character and its modifiers', () => {
  const [, json] = REAL_PROMPT.match(/Example submission \(state transition[^\n]*:\n\n```json\n([\s\S]*?)\n```/);
  const example = JSON.parse(json);
  const observation = example.changes.find(change => change.op === 'add_fact').fact;
  assert.match(observation.text, /exclamation-mark key.*command list.*shifted character.*empty modifiers/);
  assert.doesNotMatch(json, /Spring, day 61|key \?/);
  assert.match(example.frame_clocks[observation.citations[0]], /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$/);
});

test('a text-only hygiene prompt holds grooming.md and no view_frame text; admission keeps the viewer', () => {
  const textOnly = instructionsFor({ prompt: REAL_PROMPT, grooming: REAL_GROOMING, textOnly: true });
  assert.doesNotMatch(textOnly, /view_frame/);
  assert.ok(textOnly.includes('# Hygiene instructions'));
  assert.match(textOnly, /- `run_workbench\(args\)`/);
  assert.match(textOnly, /- `list_dir\(path, offset, limit\)`/);
  assert.equal(instructionsFor({ prompt: REAL_PROMPT, grooming: REAL_GROOMING, textOnly: false }), REAL_PROMPT);
  assert.match(REAL_PROMPT, /- `view_frame\(frames\)`/);
  assert.equal(instructionsFor({ prompt: REAL_PROMPT, textOnly: true }).includes('Hygiene instructions'), false);
});

test('a real text-only hygiene pass: instructions up front, no viewer, exact notes through the read cutoff, validated finish', async t => {
  requirePythonForValidator();
  const config = { ...configuration(), max_requests: 8, text_only: true, max_context_images: 0 };
  const systemPrompt = instructionsFor({ prompt: REAL_PROMPT, grooming: REAL_GROOMING, textOnly: true });
  const list = ['list_dir', {}];
  const write = ['write_file', { path: 'submissions/01/submission.json', content: addFact('f1', 'v0') }];
  const replies = [sse([list]), sse([list]), sse([list]), sse([list]), sse([write]),
    sse([['validate_submission', { submission: '01' }]]), sse([['finish', { summary: 'validated' }]])];
  const { result, events, payloads } = await session(t, replies, { python: PYTHON, configuration: config, systemPrompt }, knowledge);
  assert.deepEqual(result, { ok: true, reason: 'finished', requests: 7, tool_calls: 7 });
  const first = payloads[0].body;
  assert.ok(first.messages[0].content.includes('Hygiene instructions'));
  assert.ok(!JSON.stringify(first).includes('view_frame'));
  assert.deepEqual(first.tools.map(tool => tool.function.name).sort(), ['finish', 'list_dir', 'read_file', 'run_workbench', 'validate_submission', 'write_file']);
  const note = index => payloads[index].body.messages.at(-1).content[0].text;
  assert.match(note(0), /^Budget: 0 of 8 requests used/);
  assert.doesNotMatch(note(3), /refused/);          // request 4 may still read
  assert.match(note(4), /^Budget: 4 of 8 requests used.*Reading tools are now refused/); // request 5 may not
  assert.deepEqual(events.filter(event => event.type === 'tool-call').map(({ name, ok }) => [name, ok]), [
    ['list_dir', true], ['list_dir', true], ['list_dir', true], ['list_dir', true],
    ['write_file', true], ['validate_submission', true], ['finish', true]]);
});

test('one hygiene request writes and finishes the entire unvalidated prefix in directory order', async t => {
  requirePythonForValidator();
  const config = { ...configuration(), max_requests: 1, text_only: true, max_context_images: 0 };
  const first = 'submissions/a/submission.json';
  const last = 'submissions/a-/submission.json';
  const replies = [sse([
    ['write_file', { path: last, content: addFact('f2', 'v1') }],
    ['write_file', { path: first, content: addFact('f1', 'v0') }],
    ['finish', { summary: 'checked and finished' }],
  ])];
  const { result, events, root } = await session(t, replies, { python: PYTHON, configuration: config }, knowledge);
  assert.deepEqual(result, {ok: true, reason: 'finished', requests: 1, tool_calls: 3});
  assert.deepEqual(events.filter(event => event.type === 'tool-call').map(({ name, ok }) => [name, ok]), [
    ['write_file', true], ['write_file', true], ['finish', true]]);
  const [event] = events.filter(event => event.type === 'submission-validated');
  assert.equal(event.submission, 'a-');
  assert.equal(event.all_passed, true);
  assert.deepEqual(event.prefix, [
    {path: first, sha256: await sha256(join(root, first))},
    {path: last, sha256: await sha256(join(root, last))},
  ]);
});

test('write_file and finish tool descriptions match WRITABLE_DIRECTORIES including resolutions/', async t => {
  const replies = [sse([['finish', { summary: 'done' }]])];
  const { payloads } = await session(t, replies);
  const tools = Object.fromEntries(payloads[0].body.tools.map(tool => [tool.function.name, tool.function.description]));
  for (const directory of WRITABLE_DIRECTORIES) {
    assert.ok(tools.write_file.includes(`${directory}/`), `write_file description missing ${directory}/`);
  }
  for (const retained of WRITABLE_DIRECTORIES.filter(name => name !== 'scratch')) {
    assert.ok(tools.finish.includes(`${retained}/`), `finish description missing ${retained}/`);
  }
});

test('broker-refusal parses numeric and HTTP-date Retry-After, bounds extreme delays, and omits invalid values', async t => {
  t.mock.method(Date, 'now', () => 1_800_000_000_000);
  const futureDate = new Date(Date.now() + 45_000).toUTCString();
  const pastDate = new Date(Date.now() - 5_000).toUTCString();
  for (const [label, headers, expected] of [
    ['integer seconds', { 'retry-after': '60' }, 60],
    ['zero seconds', { 'retry-after': '0' }, 0],
    ['fractional seconds', { 'retry-after': '1.5' }, 1.5],
    ['HTTP-date', { 'retry-after': futureDate }, 45],
    ['past HTTP-date', { 'retry-after': pastDate }, 0],
    ['bounded ceiling', { 'retry-after': '99999' }, 3600],
    ['missing header', {}, undefined],
    ['empty header', { 'retry-after': '   ' }, undefined],
    ['negative seconds', { 'retry-after': '-5' }, undefined],
    ['non-numeric text', { 'retry-after': 'soon' }, undefined],
    ['incomplete HTTP-date', { 'retry-after': 'Wed, 1' }, undefined],
    ['invalid calendar date', { 'retry-after': 'Wed, 31 Feb 2027 00:00:00 GMT' }, undefined],
    ['overflowing digits', { 'retry-after': '9'.repeat(400) }, undefined],
  ]) await t.test(label, async sub => {
    const { result, events } = await session(sub, [
      () => brokerRefusal('rate-breaker-open', 503, headers),
      sse([['finish', { summary: 'unreachable' }]]),
    ]);
    assert.deepEqual([result.ok, result.reason, result.requests], [true, 'broker-refusal', 1]);
    const refusal = events.find(event => event.type === 'broker-refusal');
    assert.equal(refusal.retry_after, expected);
    if (expected === undefined) assert.equal(Object.hasOwn(refusal, 'retry_after'), false);
  });
});
