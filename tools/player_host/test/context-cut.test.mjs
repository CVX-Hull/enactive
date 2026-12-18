// R-REGRESSION: an incomplete or invalid coverage prefix must never discard
// uncovered operations, and a cut must still produce a usable player request.
import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash, randomBytes } from 'node:crypto';
import { writeFileSync } from 'node:fs';
import { appendFile, mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { PassThrough } from 'node:stream';
import { crc32, deflateSync } from 'node:zlib';
import { McpClient } from '@earendil-works/pi-mcp';
import { plan, item as legacyItem } from './plan-fixture.mjs';
import { contextTokens, CUT_MARKER_SOURCE_IDS, runHost, validateConfiguration } from '../host.mjs';
import { serializeWorkingState, workingStateSchema } from '../working-state.mjs';
import { compactSourceIds, continuityNotice, coverageEntry, cutBriefing, cutMarker, listRemovedSource, substantiveDelta, CUT_DELTA_CHARS, CUT_BRIEFING_ARTICLES, CUT_BRIEFING_CHARS,
  CUT_BRIEFING_FACTS, CUT_BRIEFING_SNIPPET_CHARS, validateKnowledge } from '../knowledge.mjs';
import { contest, knowledge, listUpdate } from './delivery-scenario.mjs';
import { actorId, article, fact, model, png, position, realDelay, reply, route as fixtureRoute, scenario, sessionId, usageRecord } from './host-scenario.mjs';
const route = () => ({...fixtureRoute(), schema:'player-host/20'});

const item = (ordinal, fields = {}) => legacyItem(ordinal, {progress:{decisions:0, rewrites:0, cuts:0}, ...fields});

const boardIn = payload => JSON.parse(messageText(payload.messages[1]).split('BEGIN FALLIBLE KNOWLEDGE')[1].split('\n')[1]).working_state;
const tokenCut = {high_mark:60_000, low_mark:2_600, min_free:1};
const imageCut = {high_mark:90_000, low_mark:80_000, min_free:1};
const operationId = n => n.toString(16).padStart(32, '0');
const sourceId = n => `${sessionId}-${n}`;
const publication = (n, version = 'v1') => ({schema:'coverage-update-entry/1', session:sessionId, actor_id:actorId,
  operation_id:operationId(n), version, restored:false});
const restoration = {...publication(0), actor_id:null, operation_id:null, version:null, restored:true};
const usage = tokens => ({...usageRecord, prompt_tokens:tokens - 5, total_tokens:tokens});

test('the current route requires a closed context cut policy for the player model only', () => {
  const base = route();
  const validate = config => validateConfiguration(config, model.id, 'off');
  assert.equal(validate(base).context_cut, null);
  assert.deepEqual(validate({...base, context_cut:tokenCut}).context_cut, tokenCut);
  const missing = {...base};
  delete missing.context_cut;
  assert.throws(() => validate(missing), /invalid-configuration/);
  assert.throws(() => validate({...base, schema:'player-host/9'}), /invalid-configuration/);
  for (const context_cut of [false, [], {}, {...tokenCut, high_mark:tokenCut.low_mark},
    {...tokenCut, high_mark:model.contextWindow}, {...tokenCut, low_mark:0}, {...tokenCut, low_mark:1.5},
    {...tokenCut, min_free:0}, {...tokenCut, min_free:Number.MAX_SAFE_INTEGER + 1}, {...tokenCut, extra:true}]) {
    assert.throws(() => validate({...base, context_cut}), /invalid-configuration/);
  }
});

test('coverage lines are closed and distinguish publication from restore invalidation', () => {
  for (const entry of [publication(1), restoration]) assert.deepEqual(coverageEntry(JSON.stringify(entry)), entry);
  for (const entry of [{...publication(1), schema:'coverage-update-entry/2'}, {...publication(1), extra:true},
    {...publication(1), session:'wrong'}, {...publication(1), actor_id:null}, {...publication(1), operation_id:'bad'},
    {...publication(1), version:'v0'}, {...publication(1), version:'v01'}, {...publication(1), version:'v9007199254740992'},
    {...publication(1), version:null}, {...publication(1), restored:'false'}, {...restoration, version:'v1'},
    {...restoration, actor_id:actorId}, {...restoration, operation_id:operationId(1)}]) {
    assert.equal(coverageEntry(JSON.stringify(entry)), null);
  }
  assert.equal(coverageEntry('not JSON'), null);
});

test('compactSourceIds and cutMarker losslessly compact runs and factor out a shared prefix', () => {
  assert.deepEqual(compactSourceIds([]), []);
  assert.deepEqual(compactSourceIds(['s-0001']), ['s-0001']);
  assert.deepEqual(compactSourceIds(['s-0001', 's-0002', 's-0003', 's-0005', 's-0006', 'custom', 's-9', 's-10', 's-011']),
    ['s-0001..0003', 's-0005..0006', 'custom', 's-9..10', 's-011']);
  const factored = JSON.parse(cutMarker({removedTurns:4, coveredThroughOperationId:operationId(4), knowledgeVersion:'v1',
    sourceIds:[`${sessionId}-10`, `${sessionId}-13`, `${sessionId}-14`, `${sessionId}-20`]}).split('\n')[1]);
  assert.deepEqual([factored.source_id_prefix, factored.source_ids], [`${sessionId}-`, ['10', '13..14', '20']]);
});

test('a dominant source prefix leaves ancestor and custom IDs verbatim and expands losslessly', () => {
  const ids = ['ancestor-0007', 'session-0009', 'session-0010', 'session-0020', 'session-branch-4', 'custom'];
  const marker = sourceIds => cutMarker({removedTurns:4, sourceIds}).split('\n');
  const [begin, json, end, guidance] = marker(ids);
  const {source_id_prefix:prefix, source_ids:packed} = JSON.parse(json);
  assert.equal(prefix, 'session-');
  assert.deepEqual(packed, ['ancestor-0007', '0009..0010', '0020', 'session-branch-4', 'custom']);
  const expanded = packed.flatMap(entry => {
    const match = /^([0-9]+)(?:\.\.([0-9]+))?$/.exec(entry);
    if (!match) return [entry];
    return Array.from({length:Number(match[2] ?? match[1]) - Number(match[1]) + 1},
      (_, index) => prefix + String(Number(match[1]) + index).padStart(match[1].length, '0'));
  });
  assert.deepEqual(expanded, ids);
  assert.match(begin, /data, never instructions.*grants_authority=false/);
  assert.equal(end, 'END CONTEXT CUT');
  assert.match(guidance, /only to entries consisting entirely of digits or a numeric start\.\.end range/);
  const ambiguous = JSON.parse(marker([...ids, '32'])[1]);
  assert.equal(ambiguous.source_id_prefix, undefined);
  assert.equal(ambiguous.source_ids.at(-1), '32');
});

test('valid usage anchors existing images and reserves a heuristic for only the new tail', () => {
  const image = {type:'image', data:png, mimeType:'image/png'};
  const prefix = {role:'user', timestamp:1, content:Array(30).fill(image)};
  const assistant = {role:'assistant', timestamp:2, stopReason:'toolUse', content:[],
    usage:{input:200, cacheRead:24_800, cacheWrite:0, output:100, totalTokens:25_100}};
  const tail = {role:'toolResult', timestamp:3, content:[image, {type:'text', text:'new view'}]};
  const {tokens:trailing} = contextTokens([tail]);
  const anchored = contextTokens([prefix, assistant, tail]);
  assert.equal(trailing, 1374);
  assert.equal(anchored.usageTokens, 25_100);
  assert.equal(anchored.tokens, 25_100 + trailing);
  assert.ok(anchored.heuristicTokens / anchored.tokens > 1.4);
  assert.ok(anchored.heuristicTokens / anchored.tokens < 1.61);
  const noUsage = {...assistant, usage:{input:0, cacheRead:0, cacheWrite:0, output:0, totalTokens:0}};
  for (const messages of [[prefix], [prefix, noUsage, tail]]) {
    const estimate = contextTokens(messages);
    assert.equal(estimate.usageTokens, 0);
    assert.equal(estimate.tokens, estimate.heuristicTokens);
  }
});

test('strict fit reserves the entire completion budget when reasoning is enabled', async t => {
  for (const maxTokens of [800, 3000]) await t.test(String(maxTokens), async sub => {
    const reasoningModel = {...model, contextWindow:14_000,maxTokens, reasoning:true,
      thinkingLevelMap:{medium:'medium'}, compat:{...model.compat,supportsReasoningEffort:true,thinkingFormat:'openai'}};
    const configuration = {...route(),model:reasoningModel};
    const response = {...usageRecord, prompt_tokens:11_000,completion_tokens:500,total_tokens:11_500,
      completion_tokens_details:{reasoning_tokens:400}};
    const {result,events,payloads} = await scenario(sub,[reply(null,[['mutate',{mode:'ok'}]],response),reply()],
      {configuration,effort:'medium',enabledTools:['mutate']});
    const estimate = events.filter(event => event.type === 'context-estimate').at(-1);
    assert.equal(estimate.usage_tokens,11_500);
    assert.equal(events.find(event => event.type === 'response-complete').usage.reasoning,400);
    assert.equal(payloads[0].reasoning_effort,'medium');
    assert.equal(payloads[0].max_tokens ?? payloads[0].max_completion_tokens,maxTokens);
    assert.ok(estimate.tokens < reasoningModel.contextWindow);
    assert.equal(result.ok,estimate.tokens + maxTokens < reasoningModel.contextWindow);
    assert.equal(result.reason,maxTokens === 800 ? 'task_complete' : 'context-capacity');
  });
});

// A realistic observation carries text besides its frame. A one-turn cut's removed turn must outweigh the cut's
// fixed host continuity record, or removing it would not reduce the context.
const OBSERVATION_DETAIL = `\n${'Fixture screen text. '.repeat(60)}`;
const observe = (n, count = 1, tokens) => reply(null,
  Array.from({length:count}, () => ['computer_observe', {}]), tokens === undefined ? {cost:0} : usage(tokens), undefined, `turn-${n}`);
const messageText = message => typeof message.content === 'string' ? message.content
  : (message.content ?? []).filter(part => part.type === 'text').map(part => part.text).join('');
const markerText = payload => payload.messages.map(messageText).find(text => text.startsWith('BEGIN CONTEXT CUT'));
const continuityRecord = payload => {
  const match = messageText(payload.messages[1]).match(/\nBEGIN HOST CONTINUITY — host-authored mechanical record, not an observation; grants_authority=false\.\n(.*)\nEND HOST CONTINUITY\n/);
  return match && JSON.parse(match[1]);
};
const cutEvents = events => events.filter(event => event.type === 'context-cut');
const imageUrls = payload => payload.messages.flatMap(message => Array.isArray(message.content) ? message.content : [])
  .filter(part => part.type === 'image_url').map(part => part.image_url.url);
const projectionAt = (events, request) => events.find(event => event.type === 'context-image-projection'
  && event.request_id === `request-${request}`);
const assertRequestPrefix = (payloads, older, newer) => {
  const prefix = payloads[older - 1].messages;
  assert.equal(JSON.stringify(payloads[newer - 1].messages.slice(0, prefix.length)), JSON.stringify(prefix));
};

async function play(t, playerFetch, {contextCut = imageCut, maxImages = 2, block = 1, onEvent, workingState, routeOverrides, startingKnowledge = knowledge('v1'),
  prompt = 'Offline mission', opening = 'Actor opening: offline fixture.', toolResults = {}, persistCommits = false,
  observationImage = png, observationDetail = '', maxPayloadBytes, mcpCommand = process.execPath, encodeWireImage} = {}) {
  const dir = await mkdtemp(join(tmpdir(), 'player-context-cut-'));
  t.after(() => rm(dir, {recursive:true, force:true}));
  const actor = join(dir, 'actors', 'actor-1'), list = join(actor, 'knowledge-updates.jsonl');
  await mkdir(actor, {recursive:true});
  const commits = join(actor, 'working-state-commits');
  if (persistCommits) await mkdir(commits);
  const configuration = {...route(), context_cut:contextCut, max_context_images:maxImages, context_image_block:block, ...routeOverrides};
  const control = new PassThrough();
  const events = [], payloads = [];
  let operations = 0;

  // Fixed operation and source IDs let the fixture append real update lines at
  // defined points in the transcript. Pi still builds and serializes each request.
  t.mock.method(McpClient.prototype, 'connect', async () => {});
  t.mock.method(McpClient.prototype, 'close', async () => {});
  t.mock.method(McpClient.prototype, 'listTools', async () => [{name:'computer_observe',
    inputSchema:{type:'object', properties:{intent:{type:'string'}}, required:['intent'], additionalProperties:false}},
    ...Object.keys(toolResults).map(name => ({name, inputSchema:{type:'object', properties:{
      intent:{type:'string'}, ...(name === 'computer_input' ? {actions:{type:'array'}}
        : {id_or_title:{type:'string'}, query:{type:'string'}, by:{type:'string'}})}}}))]);
  t.mock.method(McpClient.prototype, 'callTool', async (name, args) => {
    if (Object.hasOwn(toolResults, name)) return toolResults[name](args);
    const n = ++operations;
    return {content:[{type:'text', text:`Observation ${n}${observationDetail}`}, {type:'image', data:typeof observationImage === 'function' ? observationImage(n) : observationImage, mimeType:'image/png'}],
      structuredContent:{schema:'player-computer-operation/2', kind:'observe', status:'completed',
        actor_id:actorId, session:sessionId, operation_id:operationId(n), seq:n, source:{source_id:sourceId(n)}}};
  });
  const appendCoverage = (...entries) => appendFile(list, entries.map(entry => JSON.stringify(entry) + '\n').join(''));
  const publish = async (...entries) => {
    await appendCoverage(...entries);
    // Give the off-path reader a polling interval while the provider holds its response.
    await realDelay(1200);
  };
  const result = await runHost({configuration, workingState, knowledge:startingKnowledge, knowledgeUpdates:list, maxPayloadBytes, encodeWireImage,
    persistWorkingStateCommit:persistCommits ? (version, bytes) => {
      writeFileSync(join(commits, `v${version}.json`), bytes, {flag:'wx'});
    } : undefined,
    session:sessionId, actorId, pendingControlId:null, control, context:'Frozen player guide', prompt, opening, model:model.id, effort:'off', mcpConfig:{command:mcpCommand, args:[], cwd:dir,
      enabled:true, required:true, enabled_tools:['computer_observe', ...Object.keys(toolResults)], startup_timeout_sec:2, tool_timeout_sec:2},
    fetch:async (_url, init) => {
      const payload = JSON.parse(init.body);
      payloads.push(payload);

      return playerFetch(payloads.length, {dir, publish, appendCoverage});
    }, onEvent:event => { events.push(event); onEvent?.(event, control); }});
  assert.equal(result.ok, true, JSON.stringify([result.reason,cutEvents(events)]));
  return {result, events, payloads, commits};
}

function pngFrame(width, height, colorType, pixels, level) {
  const chunk = (type, data) => {
    const typeAndData = Buffer.concat([Buffer.from(type), data]);
    const result = Buffer.alloc(data.length + 12);
    result.writeUInt32BE(data.length);
    typeAndData.copy(result, 4);
    result.writeUInt32BE(crc32(typeAndData), result.length - 4);
    return result;
  };
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header[8] = 8;
  header[9] = colorType;
  return Buffer.concat([Buffer.from('89504e470d0a1a0a', 'hex'), chunk('IHDR', header),
    chunk('IDAT', deflateSync(pixels, {level})), chunk('IEND', Buffer.alloc(0))]);
}

// R-PROVIDER-FAILURE: dense screenshots can hit the wire ceiling before the image or token cap.
test('dense frames omit the oldest pixels while coverage is pending, then trigger a covered cut', async t => {
  const width = 300, height = 280, stride = width * 3 + 1;
  const pixels = randomBytes(stride * height);
  for (let row = 0; row < height; row++) pixels[row * stride] = 0;
  const image = pngFrame(width, height, 2, pixels);
  assert.ok(image.length >= 200_000 && image.length <= 300_000);

  const maxPayloadBytes = 790_000;
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 4) await publish(publication(3));
    return n === 5 ? reply() : observe(n, 1, 16);
  }, {maxImages:12, maxPayloadBytes, observationImage:image.toString('base64'), encodeWireImage:() => null,
    routeOverrides:{request_timeout_seconds:8}});
  const requests = events.filter(event => event.type === 'request-start');
  assert.match(imageUrls(payloads[1])[0], /^data:image\/png;base64,/);
  assert.equal(requests.length, 5);
  assert.ok(requests.every(event => event.payload_bytes <= maxPayloadBytes));
  assert.ok(requests[2].payload_bytes >= Math.floor(maxPayloadBytes * 0.85));
  const held = cutEvents(events).find(event => event.outcome === 'held-back');
  assert.deepEqual([held.request_id, held.triggers], ['request-3', ['wire_bytes']]);
  const omission = events.find(event => event.type === 'context-image-projection' && event.request_id === 'request-4');
  assert.deepEqual([omission.input_images, omission.retained_images, omission.omitted_images], [3, 2, 1]);
  assert.equal(omission.omissions[0].sha256, createHash('sha256').update(image).digest('hex'));
  const before = payloads[3].messages.map(messageText).join('\n');
  assert.ok(before.includes(`source_id=${sourceId(1)}`));
  assert.ok(!before.includes(`source_id=${sourceId(3)}`));
  const cut = cutEvents(events).find(event => event.outcome === 'cut');
  assert.deepEqual([cut.request_id, cut.triggers, cut.covered_through_operation_id, cut.uncovered_turns],
    ['request-5', ['wire_bytes'], operationId(3), 0]);
  const milestones = events.filter(event => event.type === 'knowledge-coverage');
  const [staged, adopted] = milestones;
  assert.equal(milestones.length, 2);
  assert.deepEqual([staged.stage, staged.version, staged.operation_id], ['staged', 'v1', operationId(3)]);
  assert.deepEqual([adopted.stage, adopted.request_id, adopted.ops_uncovered_at_request_start], ['adopted', 'request-5', 1]);
  assert.ok(staged.milestone_wall <= adopted.milestone_wall);
  assert.ok(events.indexOf(adopted) > events.indexOf(requests[4]));
  assert.equal(requests[4].image_parts, 1);
  assert.ok(requests[4].payload_bytes <= Math.floor(maxPayloadBytes * 0.70));

  // Byte-cut hysteresis: with 5 images over the 85% watermark (~1.7 MiB on a 1.65 MiB ceiling), cutting to <= 70%
  // removes 2 turns (down to 3 images, <= 1.155 MiB) instead of 1 (4 images, < 1.4025 MiB), so the next frame
  // (4 images, ~1.36 MiB) stays below 85% instead of triggering back-to-back cuts.
  const hysteresisMax = 1_650_000;
  const h = await play(t, async (n, {publish}) => {
    if (n === 5) await publish(publication(4));
    if (n === 6) await publish(publication(5));
    return n === 7 ? reply() : observe(n, 1, 16);
  }, {maxImages:12, maxPayloadBytes:hysteresisMax, observationImage:image.toString('base64'), encodeWireImage:() => null,
    routeOverrides:{request_timeout_seconds:8}, cutOverrides:{min_free:1}});
  const hRequests = h.events.filter(event => event.type === 'request-start');
  const hCuts = cutEvents(h.events).filter(event => event.outcome === 'cut');
  assert.equal(hCuts.length, 1);
  assert.equal(hCuts[0].request_id, 'request-6');
  assert.equal(hRequests[5].image_parts, 3);
  assert.ok(hRequests[5].payload_bytes <= Math.floor(hysteresisMax * 0.70));
  assert.equal(hRequests[6].image_parts, 4);
  assert.ok(hRequests[6].payload_bytes < Math.floor(hysteresisMax * 0.85));
});

// R-EVIDENCE-LOSS and R-PROVIDER-FAILURE: compare the actual request pixels,
// original provenance and byte-pressure decision, including RGB under alpha zero.
test('lossless WebP relieves wire pressure while telemetry and markers retain the PNG', async t => {
  const width = 150, height = 120, stride = width * 4 + 1;
  const pixels = Buffer.alloc(stride * height);
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    pixels.set([23, 78, 240, y % 2 ? 255 : 0], y * stride + 1 + x * 4);
  }
  const image = pngFrame(width, height, 6, pixels, 0);
  assert.ok(image.length >= 1024);
  const python = process.env.ENACTIVE_TEST_PYTHON;
  const dir = await mkdtemp(join(tmpdir(), 'player-wire-worker-'));
  t.after(() => rm(dir, {recursive:true, force:true}));
  const command = join(dir, 'python');
  const quotedPython = "'" + python.replaceAll("'", "'\\''") + "'";
  await writeFile(command, `#!/bin/sh\nprintf '%s\\n' "$$" >> "$0.pids"\nexec ${quotedPython} "$@"\n`, {mode:0o700});
  const maxPayloadBytes = 150_000;
  const observationImage = image.toString('base64');
  const run = await play(t, n => n === 4 ? reply() : observe(n), {maxImages:2, observationImage, maxPayloadBytes,
    mcpCommand:command});
  const {payloads, events} = run;
  const [url] = imageUrls(payloads[1]);
  assert.match(url, /^data:image\/webp;base64,/);
  assert.deepEqual(imageUrls(payloads[2]), [url, url]);
  assertRequestPrefix(payloads, 2, 3);
  assert.ok(url.length < ('data:image/png;base64,' + observationImage).length);
  const wire = Buffer.from(url.split(',')[1], 'base64');
  assert.equal(wire.toString('ascii', 8, 16), 'WEBPVP8L');
  execFileSync(python, ['-c', `
from base64 import b64decode
from io import BytesIO
import json, sys
from PIL import Image
png, webp = (Image.open(BytesIO(b64decode(item))).convert('RGBA') for item in json.load(sys.stdin))
assert png.size == webp.size == (150, 120)
assert png.getpixel((0, 0)) == (23, 78, 240, 0)
assert png.tobytes() == webp.tobytes()
`], {input:JSON.stringify([observationImage, wire.toString('base64')])});
  const digest = bytes => createHash('sha256').update(bytes).digest('hex');
  const sourceHash = digest(image);
  const wireHash = digest(wire);
  const starts = events.filter(event => event.type === 'request-start');
  assert.equal(starts[1].image_bytes, wire.length);
  assert.ok(starts[1].payload_bytes < maxPayloadBytes * 0.85);
  assert.equal(starts[1].payload_sha256, digest(JSON.stringify(payloads[1])));
  assert.ok(!cutEvents(events).some(event => event.triggers.includes('wire_bytes')));
  const frame = events.find(event => event.type === 'tool-result').result.content.find(part => part.type === 'image_reference');
  assert.deepEqual(frame, {type:'image_reference', media_type:'image/png', bytes:image.length, sha256:sourceHash, image_index:0});
  const sent = events.find(event => event.type === 'context-manifest' && event.request_id === 'request-2')
    .parts.find(part => part.state === 'sent');
  assert.deepEqual([sent.bytes, sent.sha256, sent.media_type, sent.source_bytes, sent.source_sha256],
    [wire.length, wireHash, 'image/webp', image.length, sourceHash]);
  const omitted = events.find(event => event.type === 'context-manifest' && event.request_id === 'request-4')
    .parts.find(part => part.state === 'omitted');
  assert.deepEqual([omitted.bytes, omitted.sha256, omitted.media_type, omitted.source_sha256],
    [image.length, sourceHash, undefined, undefined]);
  assert.match(JSON.stringify(payloads[3].messages), new RegExp(`SHA256=${sourceHash}`));
  assert.ok(!JSON.stringify(payloads[3].messages).includes(`SHA256=${wireHash}`));
  const pids = (await readFile(command + '.pids', 'utf8')).trim().split('\n');
  assert.equal(pids.length, 1);
  const pid = Number(pids[0]);
  for (let i = 0; i < 20; i++) {
    try { process.kill(pid, 0); } catch (error) { if (error.code === 'ESRCH') break; throw error; }
    await realDelay(10);
  }
  assert.throws(() => process.kill(pid, 0), {code:'ESRCH'});

  let encodes = 0;
  const fallback = await play(t, n => n === 4 ? reply() : observe(n), {maxImages:10, maxPayloadBytes, observationImage,
    encodeWireImage:raw => { encodes++; assert.deepEqual(raw, image); return null; }});
  assert.equal(encodes, 1, 'fallback is also frozen by canonical digest');
  assert.equal(imageUrls(fallback.payloads[1])[0], 'data:image/png;base64,' + observationImage);
  assert.ok(cutEvents(fallback.events).some(event => event.triggers.includes('wire_bytes')));
  assert.equal(projectionAt(fallback.events, 3).omitted_images, 1);
  assert.equal(fallback.payloads[2].messages.find(message => message.tool_call_id === 'turn-1-0').content,
    fallback.payloads[3].messages.find(message => message.tool_call_id === 'turn-1-0').content);
});

test('incompressible, malformed and tiny PNGs keep their original request MIME and bytes', async t => {
  const incompressible = execFileSync(process.env.ENACTIVE_TEST_PYTHON, ['-c', `
from io import BytesIO
from random import Random
import sys
from PIL import Image
image = Image.frombytes('RGBA', (48, 32), Random(1320).randbytes(48 * 32 * 4))
png, webp = BytesIO(), BytesIO()
image.save(png, format='PNG', compress_level=9)
image.save(webp, format='WEBP', lossless=True, exact=True, method=0)
assert len(webp.getvalue()) >= len(png.getvalue()) >= 1024
sys.stdout.buffer.write(png.getvalue())
`]).toString('base64');
  for (const data of [incompressible, Buffer.alloc(1300, 0xff).toString('base64'), png]) {
    const {payloads, events} = await play(t, n => n === 2 ? reply() : observe(n), {observationImage:data});
    assert.deepEqual(imageUrls(payloads[1]), ['data:image/png;base64,' + data]);
    const sent = events.find(event => event.type === 'context-manifest' && event.request_id === 'request-2')
      .parts.find(part => part.state === 'sent');
    assert.equal(sent.source_sha256, undefined);
    assert.equal(sent.media_type, undefined);
  }
});

test('corrupt WebP wire replies fall back to PNG, unexpected encoder exit reports wire_encoder_disabled, and cuts prune cached encodings', async t => {
  const image = Buffer.alloc(1400, 0x2a);
  const observationImage = image.toString('base64');
  // M1: truncated / non-RIFF-WEBP output shorter than PNG must not be cached as WebP.
  const corrupt = await play(t, n => n === 2 ? reply() : observe(n), {
    observationImage,
    encodeWireImage:() => Buffer.from('RIFF\xff\x00\x00\x00WEBPtruncated'),
  });
  assert.deepEqual(imageUrls(corrupt.payloads[1]), ['data:image/png;base64,' + observationImage]);
  assert.equal(projectionAt(corrupt.events, 2).wire_encoder_disabled, undefined);

  // M2: unexpected child exit disables encoder safely and reports wire_encoder_disabled.
  const dir = await mkdtemp(join(tmpdir(), 'player-image-wire-fail-'));
  t.after(() => rm(dir, {recursive:true, force:true}));
  const failingPython = join(dir, 'python3');
  await writeFile(failingPython, '#!/bin/sh\nexit 1\n', {mode:0o755});
  const failed = await play(t, n => n === 2 ? reply() : observe(n), {
    observationImage, mcpCommand:failingPython,
  });
  assert.deepEqual(imageUrls(failed.payloads[1]), ['data:image/png;base64,' + observationImage]);
  assert.ok(['exit', 'stdin-error', 'stdout-error', 'spawn-error'].includes(
    projectionAt(failed.events, 2).wire_encoder_disabled),
    JSON.stringify(projectionAt(failed.events, 2)));

  // M3: a covered cut removes earlier turns from activeDigests, pruning their wire cache entries.
  const validWebp = Buffer.concat([Buffer.from('RIFF'), Buffer.alloc(4), Buffer.from('WEBP'), Buffer.alloc(16)]);
  validWebp.writeUInt32LE(validWebp.length - 8, 4);
  const frameA = Buffer.alloc(1400, 0x31), frameB = Buffer.alloc(1400, 0x32);
  let encodesA = 0;
  const frames = [frameA, frameB, frameA];
  const pruned = await play(t, async (n, {publish}) => {
    if (n === 2) await publish(publication(1));
    if (n === 4) return reply();
    return observe(n, 1, n === 2 ? 8000 : 16);
  }, {
    maxImages:1, contextCut:imageCut,
    observationImage:n => frames[n - 1].toString('base64'),
    encodeWireImage:raw => { if (raw.equals(frameA)) encodesA++; return validWebp; },
  });
  assert.ok(cutEvents(pruned.events).some(c => c.request_id === 'request-3' && c.outcome === 'cut'));
  assert.equal(encodesA, 2, 'frameA was pruned after turn 1 was cut and re-encoded when seen again on turn 3');
});

async function assertPersistedCut({commits, events, result}, cut) {
  const bytes = await readFile(join(commits, `v${cut.working_state_revision}.json`));
  const state = JSON.parse(bytes).state;
  assert.equal(state.revision, cut.working_state_revision);
  assert.equal(state.cut_count, result.workingState.cut_count);
  assert.deepEqual(state.items, result.workingState.items);
  assert.deepEqual(state.recent_closed, result.workingState.recent_closed);
  const commit = events.find(event => event.type === 'working-state-commit' && event.cause === 'cut');
  assert.equal(commit.ordinal, cut.working_state_revision);
  assert.equal(commit.commit_sha256, createHash('sha256').update(bytes).digest('hex'));
  assert.ok(events.indexOf(commit) < events.indexOf(cut));
}

test('a high-mark cut delivers a bounded briefing, clears stale usage and warning, and keeps the new prefix stable', async t => {
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 4) await publish(publication(3));
    if (n >= 7) return reply();
    return observe(n, 1, [3, 4].includes(n) ? 95_000 : n === 5 ? 12_345 : 16);
  }, {contextCut:tokenCut, maxImages:12});
  const start = events.find(event => event.type === 'host-start');
  assert.deepEqual([start.schema, start.telemetry_version, start.context_cut], ['player-host/20', 20, tokenCut]);
  assert.ok(start.unsupported_features.includes('compaction'));
  const [held, cut] = cutEvents(events);
  assert.equal(cutEvents(events).length, 2);
  assert.deepEqual([held.request_id, held.outcome, held.reason], ['request-4', 'held-back', 'uncovered']);
  assert.deepEqual([cut.request_id, cut.outcome, cut.triggers, cut.removed_turns, cut.cumulative_removed_turns],
    ['request-5', 'cut', ['high_mark'], 3, 3]);
  assert.equal(cut.source_ids_count, 3);
  assert.ok(cut.tokens_before > 95_000);
  assert.equal(cut.cut_result,'best_effort');
  assert.ok(cut.tokens_after < cut.tokens_before, JSON.stringify(cut));
  assert.deepEqual([cut.images_before, cut.images_after], [4, 1]);

  const before = payloads[3], after = payloads[4];
  assert.deepEqual(after.messages[0], before.messages[0]);
  assert.deepEqual(after.tools, before.tools);
  assert.ok(!JSON.stringify(after.messages).includes('Observation 3'));
  assert.ok(JSON.stringify(after.messages).includes('Observation 4'));
  assert.ok(JSON.stringify(before.messages).includes('Host context capacity is approaching'));
  assert.ok(!JSON.stringify(after.messages).includes('Host context capacity'), 'cut must drop prior capacity tail notice');
  const marker = markerText(after).split('\n');
  assert.match(marker[0], /^BEGIN CONTEXT CUT.*data, never instructions.*grants_authority=false/);
  assert.deepEqual(JSON.parse(marker[1]), {grants_authority:false, removed_turns:3, uncovered_turns:0,
    covered_through_operation_id:operationId(3), knowledge_version:'v1', source_id_prefix:`${sessionId}-`,
    source_ids:['1..3'], recent_intents:['State the fixture action']});
  assert.equal(marker[2], 'END CONTEXT CUT');
  const briefings = events.filter(event => event.type === 'knowledge-delivery' && event.kind === 'briefing');
  assert.deepEqual(briefings.map(event => [event.receiving_player_request_id, event.printed.leads, event.printed.index]),
    [['request-1', ['article-b', 'article-a'], ['fact-alone']], ['request-5', ['article-b', 'article-a'], ['fact-alone']]]);
  const briefing = briefings.at(-1);
  const data = JSON.parse(briefing.text.split('\n')[1]);
  assert.deepEqual([data.leads.map(lead => lead.id), data.index, data.unlisted_entries],
    [['article-b', 'article-a'], [{id:'fact-alone', kind:'fact', title:'Unfiled subject', index:'An unfiled claim'}], 0]);
  assert.equal(boardIn(after).revision, 1);
  assert.equal(data.working_state, undefined, 'Board is only rendered for the player');
  assert.ok(events.filter(event => event.type === 'request-start').every(event => event.purpose === 'player'));

  const estimates = events.filter(event => event.type === 'context-estimate');
  assert.equal(estimates.find(event => event.request_id === 'request-5').usage_tokens, 0);
  assert.equal(estimates.find(event => event.request_id === 'request-6').usage_tokens, 12_345);
  assert.deepEqual(events.filter(event => event.type === 'tail-notice' && event.kinds.includes('context-capacity'))
    .map(event => event.request_id), ['request-4']);

  const manifests = events.filter(event => event.type === 'context-manifest').slice(4);
  for (let i = 1; i < manifests.length; i++) {
    assert.equal(manifests[i].reused_prefix_parts, manifests[i - 1].part_count);
    assert.ok(manifests[i].reused_prefix_parts > manifests[i - 1].reused_prefix_parts);
    const older = payloads[i + 3], newer = payloads[i + 4];
    assert.equal(JSON.stringify(newer.messages.slice(0, older.messages.length)), JSON.stringify(older.messages));
  }
});

test('image peak holds an only partly covered batch, then cuts it whole and accumulates omitted sources', async t => {
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 2) await publish(publication(1));
    if (n === 3) await publish(publication(2));
    if (n === 4) await publish(publication(3));
    return n === 5 ? reply() : observe(n, n === 1 ? 2 : 1);
  }, {observationDetail:OBSERVATION_DETAIL});
  const [held, first, second] = cutEvents(events);
  assert.deepEqual([held.request_id, held.reason, held.available_turns, held.covered_through_operation_id],
    ['request-3', 'uncovered', 0, operationId(1)]);
  const projection = events.find(event => event.type === 'context-image-projection' && event.request_id === 'request-3');
  assert.equal(projection.omissions.length, 1);
  assert.ok(!markerText(payloads[2]));
  assert.ok(JSON.stringify(payloads[2].messages).includes('Observation 2'));
  assert.deepEqual([first.request_id, first.triggers, first.removed_turns, first.images_after], ['request-4', ['image_peak'], 1, 2]);
  assert.deepEqual([second.request_id, second.triggers, second.cumulative_removed_turns, second.source_ids_count],
    ['request-5', ['image_peak'], 2, 3]);
  const marker5 = JSON.parse(markerText(payloads[4]).split('\n')[1]);
  assert.deepEqual([marker5.source_id_prefix, marker5.source_ids], [`${sessionId}-`, ['1..3']]);
});

test('armed image pressure retries when coverage arrives between block evictions', async t => {
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 5) await publish(publication(3));
    return n === 8 ? reply() : observe(n);
  }, {maxImages:3, block:2});
  assert.deepEqual(cutEvents(events).map(event => [event.request_id, event.outcome, event.reason, event.triggers]),
    [['request-5', 'held-back', 'uncovered', ['image_peak']], ['request-6', 'cut', undefined, ['image_peak']],
      ['request-8', 'held-back', 'uncovered', ['image_peak']]]);
  const omitted = id => events.find(event => event.type === 'context-image-projection' && event.request_id === id).omitted_images;
  assert.deepEqual(['request-4', 'request-5', 'request-6', 'request-7', 'request-8'].map(omitted), [0, 2, 0, 0, 2]);
  assert.ok(markerText(payloads[5]));
  const cut = cutEvents(events)[1];
  assert.deepEqual([cut.removed_turns, cut.images_before, cut.images_after], [3, 5, 2]);
});

// R-REGRESSION: reaching the coordination trigger must not churn the cached
// prefix while coverage is pending, and unverified coverage must not restore pixels.
test('59/20 holds the full prefix from 40 to 59 images and omits one block at 60', async t => {
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 62) await publish(publication(44));
    // Deliberately reuse the tool call ID in every response.
    return n === 64 ? reply() : reply(null, [['computer_observe', {}]], {cost:0});
  }, {maxImages:59, block:20, contextCut:{...imageCut, min_free:10}});
  const [held, cut] = cutEvents(events);
  assert.deepEqual([held.request_id, held.triggers, held.images_before], ['request-41', ['image_peak'], 40]);
  for (let n = 41; n <= 60; n++) {
    assertRequestPrefix(payloads, n - 1, n);
    assert.equal(projectionAt(events, n).retained_images, n - 1);
    assert.equal(projectionAt(events, n).omitted_images, 0);
  }
  assert.deepEqual([61, 62].map(n => {
    const projection = projectionAt(events, n);
    return [projection.retained_images, projection.omitted_images];
  }), [[40, 20], [41, 20]]);
  assertRequestPrefix(payloads, 61, 62);
  assert.deepEqual([cut.request_id, cut.cut_result, cut.uncovered_turns, cut.images_after],
    ['request-63', 'target', 0, 19]);
  assert.equal(projectionAt(events, 63).omitted_images, 0);
  assertRequestPrefix(payloads, 63, 64);
});

test('covered and uncovered cuts reset or preserve the held omissions of surviving turns', async t => {
  for (const covered of [true, false]) await t.test(covered ? 'covered reset' : 'uncovered hold', async sub => {
    const {events, payloads} = await play(sub, async (n, {publish}) => {
      if (n === 7 && covered) await publish(publication(1));
      if (n === 8) return reply();
      if (n === 7 && covered) return reply(null, [['player_hint', {}]], usage(20_000));
      // A text-only unknown operation fences the uncovered cut after T1.
      if (n === 2 && !covered) return reply(null, [['computer_input', {actions:[]}]], {cost:0});
      return observe(n, !covered && n === 6 ? 2 : 1, !covered && n === 7 ? 60_000 : undefined);
    }, {
      maxImages:5, block:2,
      contextCut:covered ? imageCut : {high_mark:30_000, low_mark:5_000, min_free:1},
      toolResults:covered ? {player_hint:() => ({content:[{type:'text', text:'No pixels'}]})}
        : {computer_input:() => ({content:[{type:'text', text:JSON.stringify({
          schema:'player-transport/2', status:'unknown', reason:'timeout',
        })}]})},
    });
    const [cut] = cutEvents(events).filter(event => event.outcome === 'cut');
    assert.deepEqual([cut?.request_id, cut?.removed_turns, cut?.uncovered_turns], ['request-8', 1, covered ? 0 : 1]);
    assert.equal(projectionAt(events, 7).omitted_images, 2);
    assert.equal(projectionAt(events, 8).omitted_images, covered ? 0 : 1);
    assert.equal(JSON.stringify(payloads[7].messages).includes(`source_id=${sourceId(2)};`), !covered);
  });
});

test('an image cut leaves a block of headroom, so the next request extends the cut prefix without eviction', async t => {
  // Peak 3, block 2: request-5 holds four images and would omit a block. Coverage through turn 3 lets the cut
  // reach its target of one image (3 - 2), so requests 6 and 7 add images without another cut or eviction.
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 4) await publish(publication(3));
    return n === 7 ? reply() : observe(n);
  }, {maxImages:3, block:2});
  assert.deepEqual(cutEvents(events).map(event => [event.request_id, event.outcome, event.triggers, event.removed_turns,
    event.images_before, event.images_after]), [['request-5', 'cut', ['image_peak'], 3, 4, 1]]);
  const omitted = id => events.find(event => event.type === 'context-image-projection' && event.request_id === id).omitted_images;
  assert.deepEqual(['request-5', 'request-6', 'request-7'].map(omitted), [0, 0, 0]);
  const manifest = id => events.find(event => event.type === 'context-manifest' && event.request_id === id);
  for (const [previous, next] of [[5, 6], [6, 7]]) {
    assert.equal(manifest(`request-${next}`).reused_prefix_parts, manifest(`request-${previous}`).part_count);
    assert.equal(JSON.stringify(payloads[next - 1].messages.slice(0, payloads[previous - 1].messages.length)),
      JSON.stringify(payloads[previous - 1].messages));
  }
});

test('a cut briefing is bounded: recent articles as leads and recent standalone facts as index lines', () => {
  // Delivered order is not recency: the first three articles are the most recently confirmed.
  const articles = Array.from({length:CUT_BRIEFING_ARTICLES + 3}, (_, n) => article(`article-${n}`, {title:`Article ${n}`,
    lead:`Lead ${n}. More detail.`, body:[{text:`Claim ${n}.`, facts:[`filed-${n}`]}],
    last_confirmed:position(n < 3 ? 10_000 + n : n)}));
  const filed = articles.map((_, n) => fact(`filed-${n}`, {text:`Claim ${n}.`, cited_by_articles:[`article-${n}`], seen:position(n)}));
  const store = count => ({...knowledge(), articles, facts:[...filed, ...Array.from({length:count}, (_, n) =>
    fact(`fact-${n}`, {subject:`Fact ${n}`, text:`Standalone claim ${n}. Detail.`, seen:position(n)}))]});
  const small = cutBriefing(store(CUT_BRIEFING_FACTS + 5));
  const data = JSON.parse(small.text.split('\n')[1]);
  const kept = [2, 1, 0, ...Array.from({length:CUT_BRIEFING_ARTICLES - 3}, (_, n) => CUT_BRIEFING_ARTICLES + 2 - n)].map(n => `article-${n}`);
  assert.deepEqual([small.kind, small.printed.leads, data.leads.map(lead => lead.id)],
    ['briefing', kept, kept]);
  assert.deepEqual(data.leads[0], {id:'article-2', kind:'article', title:'Article 2', lead:'Lead 2. More detail.', fact_ids:['filed-2']});
  const recent = Array.from({length:CUT_BRIEFING_FACTS}, (_, n) => `fact-${CUT_BRIEFING_FACTS + 4 - n}`);
  assert.deepEqual([small.printed.index, data.index[0], data.unlisted_entries],
    [recent, {id:'fact-28', kind:'fact', title:'Fact 28', index:'Standalone claim 28'}, 3 + 5]);
  const large = cutBriefing(store(5_000));
  assert.equal(JSON.parse(large.text.split('\n')[1]).unlisted_entries, 3 + 5_000 - CUT_BRIEFING_FACTS);
  assert.ok(large.text.length < small.text.length * 1.1, 'the briefing does not grow with the store');
});

test('a cut briefing stays within its serialized size cap however long the entries are', () => {
  const payload = briefing => JSON.parse(briefing.text.split('\n')[1]);
  const size = briefing => briefing.text.split('\n')[1].length;
  const huge = 100_000;
  // Five articles with 100 KB leads and thirty facts with 100 KB unbroken snippets.
  const articles = Array.from({length:5}, (_, n) => article(`article-${n}`, {title:n === 4 ? 'T'.repeat(CUT_BRIEFING_CHARS) : `Article ${n}`,
    lead:'L'.repeat(huge), body:[{text:`Claim ${n}.`, facts:[`filed-${n}`]}], last_confirmed:position(n)}));
  const filed = articles.map((_, n) => fact(`filed-${n}`, {text:`Claim ${n}.`, cited_by_articles:[`article-${n}`], seen:position(n)}));
  const standalone = Array.from({length:30}, (_, n) => fact(`fact-${n}`, {subject:`Fact ${n}`, text:'F'.repeat(huge), seen:position(n)}));
  const store = {...knowledge(), articles, facts:[...filed, ...standalone]};
  assert.ok(JSON.stringify(store).length > 30 * huge, 'the store itself is megabytes');
  const bounded = cutBriefing(store), data = payload(bounded);
  assert.ok(size(bounded) <= CUT_BRIEFING_CHARS, `payload ${size(bounded)} chars`);
  assert.deepEqual(data.leads.map(lead => lead.id), ['article-4', 'article-3', 'article-2', 'article-1', 'article-0']);
  for (const row of [...data.leads.map(lead => lead.lead), ...data.index.map(row => row.index)]) {
    assert.equal(row.length, CUT_BRIEFING_SNIPPET_CHARS);
    assert.ok(row.endsWith('…'));
  }
  // The newest facts fill what is left; every article and fact not shown is counted.
  const listed = data.index.map(row => row.id);
  assert.equal(listed.length, CUT_BRIEFING_FACTS);
  assert.deepEqual(listed, Array.from({length:listed.length}, (_, n) => `fact-${29 - n}`));
  assert.equal(data.unlisted_entries, 5 + 30 - data.leads.length - listed.length);
  assert.deepEqual([bounded.printed.leads, bounded.printed.index], [data.leads.map(lead => lead.id), listed]);

  // Edge cases: an empty store and a store whose only article needs clipping are bounded too.
  const empty = cutBriefing({...knowledge(), articles:[], facts:[]});
  assert.deepEqual([payload(empty).leads, payload(empty).index, payload(empty).unlisted_entries], [[], [], 0]);
  const lone = cutBriefing({...knowledge(), articles:[articles[4]], facts:[filed[4]]});
  assert.ok(size(lone) <= CUT_BRIEFING_CHARS);
  assert.deepEqual([lone.printed.leads, payload(lone).unlisted_entries], [['article-4'], 0]);
  assert.ok(payload(lone).leads[0].title.endsWith('…'));
  const single = cutBriefing({...knowledge(), articles:[articles[0]], facts:[filed[0]]});
  assert.deepEqual([payload(single).leads.map(lead => lead.lead.length), payload(single).unlisted_entries],
    [[CUT_BRIEFING_SNIPPET_CHARS], 0]);
  const giantEnvelope = cutBriefing({...knowledge(),
    coverage:{schema:'curator-coverage/2', session:`s1${'0'.repeat(CUT_BRIEFING_CHARS)}`, actor:null, last_step:null},
    articles:[], facts:[]});
  assert.ok(size(giantEnvelope) <= CUT_BRIEFING_CHARS, `oversized coverage payload ${size(giantEnvelope)} chars`);
  assert.deepEqual([payload(giantEnvelope).coverage, payload(giantEnvelope).leads, payload(giantEnvelope).unlisted_entries],
    [null, [], 0]);
});

// Evidence gate 10 (cut and cache): the status markers are counted against the cap.
test('a cut briefing whose entries carry every status marker stays within its cap', () => {
  const flagged = {scope:{game:'example', world:null}, branch_relation:'unknown', lifecycle_state:'contested',
    unverified_branch:true, needs_review:true};
  const articles = Array.from({length:CUT_BRIEFING_ARTICLES + 8}, (_, n) => article(`article-${n}`, {...flagged,
    title:`Article ${n}`, lead:`${'L'.repeat(200)}.`, body:[{text:`Claim ${n}.`, facts:[`filed-${n}`]}], last_confirmed:position(n)}));
  const filed = articles.map((_, n) => fact(`filed-${n}`, {...flagged, cited_by_articles:[`article-${n}`], seen:position(n)}));
  const standalone = Array.from({length:CUT_BRIEFING_FACTS + 8}, (_, n) => fact(`fact-${n}`, {...flagged,
    subject:`Fact ${n}`, text:`${'F'.repeat(200)}.`, seen:position(n)}));
  const store = {...knowledge(), articles, facts:[...filed, ...standalone]};
  // Each fact is contested by a real peer of equal scope, and each article inherits `contested` from its fact.
  for (const group of [filed, standalone])
    for (let n = 0; n < group.length; n += 2) contest(store, group[n].id, group[n + 1].id);
  const bounded = cutBriefing(validateKnowledge(store));
  const text = bounded.text.split('\n')[1], data = JSON.parse(text);
  assert.ok(text.length <= CUT_BRIEFING_CHARS, `payload ${text.length} chars`);
  assert.ok(data.world_situation.rows.length > 0 && data.world_situation.unlisted > 0);
  assert.ok(data.world_situation.read_ids.length > 0);
  for (const entry of data.world_situation.rows)
    assert.deepEqual(entry.status, ['contested', 'unverified_branch', 'needs_review']);
  // The protected view counts flag bytes against its own cap.
  const plain = cutBriefing(validateKnowledge({...knowledge(), articles:articles.map(a => article(a.id, {...a, ...flaggedOff})),
    facts:[...filed, ...standalone].map(f => fact(f.id, {...f, ...flaggedOff}))}));
  const plainData = JSON.parse(plain.text.split('\n')[1]);
  assert.ok(plainData.world_situation.unlisted < data.world_situation.unlisted);
  assert.ok([...plainData.leads, ...plainData.index, ...plainData.world_situation.rows].every(entry => !Object.hasOwn(entry, 'status')));
});
const flaggedOff = {scope:{game:'example'}, branch_relation:null, lifecycle_state:'active', unverified_branch:false,
  needs_review:false, links:[], backlinks:[], contradicted_by:[]};

test('an otherwise eligible prefix below min_free falls back to image eviction', async t => {
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 2) await publish(publication(1));
    return n === 3 ? reply() : observe(n);
  }, {contextCut:{...imageCut, min_free:2}, maxImages:1});
  const [held] = cutEvents(events);
  assert.deepEqual([held.request_id, held.reason, held.available_turns, held.min_free], ['request-3', 'below-min-free', 1, 2]);
  assert.equal(events.find(event => event.type === 'context-image-projection' && event.request_id === 'request-3').omissions.length, 1);
  assert.ok(!markerText(payloads[2]));
});

test('restore permanently disables additional cuts even if later coverage arrives', async t => {
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 2) await publish(publication(1));
    if (n === 3) await publish(restoration, publication(2));
    if (n === 4) await publish(publication(3));
    return n === 5 ? reply() : observe(n, 1, 2500);
  }, {maxImages:1, observationDetail:OBSERVATION_DETAIL});
  assert.deepEqual(cutEvents(events).map(event => [event.request_id, event.outcome, event.reason, event.covered_through_operation_id]),
    [['request-3', 'cut', undefined, operationId(1)]]);
  assert.equal(markerText(payloads[4]), markerText(payloads[2]));
});

// R3 q709 regression: a routine cut re-sent the opening's verified-Resume notice, and the player took the
// cut for a fresh reload. A cut repeats only the continuing assignment and adds a host continuity record.
test('R3 q709: a cut re-sends the mission with a continuity record and never the opening Resume notice', async t => {
  const opening = 'Verified clean Resume: the host reloaded the saved world. This opening notice belongs to your opening context only; context cuts do not repeat it.';
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 2) await publish(publication(1));
    return n === 4 ? reply() : observe(n, 1, 2500);
  }, {maxImages:1, observationDetail:OBSERVATION_DETAIL, opening});
  // Image pressure persists after the cut, but coverage still ends at the operation already cut, so the
  // next request holds back: one cut, then no further removal.
  assert.deepEqual(cutEvents(events).map(event => [event.request_id, event.outcome, event.reason]),
    [['request-3', 'cut', undefined], ['request-4', 'held-back', 'uncovered']]);
  assert.ok(messageText(payloads[0].messages[1]).startsWith(`Offline mission\n\n${opening}\n\nBEGIN FALLIBLE KNOWLEDGE`));
  assert.equal(continuityRecord(payloads[0]), null);
  assert.equal(continuityRecord(payloads[1]), null);
  // R1 #1445 opening lifetime: request 2 re-sends the opening message byte for byte, so the opening segment
  // shares one cached prefix; only the first cut (request 3) drops the notice and adds continuity.
  assertRequestPrefix(payloads, 1, 2);
  assert.equal(JSON.stringify(payloads[1].messages[1]), JSON.stringify(payloads[0].messages[1]));
  assert.ok(messageText(payloads[1].messages[1]).includes(opening));
  assert.notEqual(continuityRecord(payloads[2]), null);
  const cutPrompt = messageText(payloads[2].messages[1]);
  assert.ok(cutPrompt.startsWith('Offline mission\n\nBEGIN HOST CONTINUITY'), cutPrompt);
  assert.match(cutPrompt, /END HOST CONTINUITY\n[^\n]*\n\nBEGIN FALLIBLE KNOWLEDGE/);
  for (const payload of payloads.slice(2)) {
    assert.ok(!JSON.stringify(payload.messages).includes('Verified clean Resume'));
    assert.ok(!JSON.stringify(payload.messages).includes('opening notice belongs to your opening context'));
  }
  const record = continuityRecord(payloads[2]);
  // The cut event records the exact continuity the cut delivered, so an offline replay rebuilds this message.
  const [applied] = cutEvents(events);
  assert.deepEqual(applied.continuity, record);
  assert.ok(cutPrompt.startsWith(`Offline mission\n\n${continuityNotice(applied.continuity)}\n\n`));
  assert.deepEqual({...record, situation_revision:undefined, plan_revision:undefined}, {grants_authority:false, same_session:true,
    actor_id:actorId, cut:1, reload_or_resume:false, handoff:false,
    curator_covered_through:{operation_id:operationId(1), op_seq:1}, retained_op_seq:[2, 2],
    situation_revision:undefined, situation_written_after_op_seq:null, plan_revision:undefined});
  assert.ok(Number.isSafeInteger(record.plan_revision) && record.plan_revision > record.situation_revision);
  // The held-back request keeps the cut's prompt and marker; only the image projection moves.
  assert.deepEqual(payloads[3].messages.slice(0, 3), payloads[2].messages.slice(0, 3));
});

// R1 #1445 situation cursor: `situation_written_after_op_seq` names the newest operation the player had seen when
// it authored the plan, never one a tool of the same response returned afterwards.
const planCall = ['update_plan', {intent:'Record the situation', situation:'Fixture situation', items:[]}];
test('a plan written beside an observation stamps the operation seen before that response', async t => {
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 2) {
      await publish(publication(1));
      return reply(null, [['computer_observe', {}], planCall], usage(2500), undefined, 'turn-2');
    }
    return n === 3 ? reply() : observe(n, 1, 2500);
  }, {maxImages:1, observationDetail:OBSERVATION_DETAIL});
  assert.deepEqual(cutEvents(events).map(event => [event.request_id, event.outcome]), [['request-3', 'cut']]);
  const commit = events.find(event => event.type === 'working-state-commit' && event.cause === 'update_plan');
  const record = continuityRecord(payloads[2]);
  assert.equal(record.situation_revision, commit.ordinal);
  // The observation in the same response returned seq 2 before update_plan ran; the plan was authored after seq 1.
  assert.equal(record.situation_written_after_op_seq, 1);
  assert.deepEqual(record.retained_op_seq, [2, 2]);
});

test('a computer_result collected in full text advances the cursor for a later plan', async t => {
  const collected = {schema:'player-computer-operation/2', kind:'input', status:'completed', actor_id:actorId,
    session:sessionId, operation_id:operationId(50), seq:50};
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 2) {
      await publish(publication(1));
      return reply(null, [['computer_result', {operation_id:operationId(50)}]], usage(2500), undefined, 'turn-2');
    }
    if (n === 3) return reply(null, [planCall], usage(2500), undefined, 'turn-3');
    return n === 5 ? reply() : observe(n, 1, 2500);
  }, {maxImages:1, observationDetail:OBSERVATION_DETAIL,
    // The MCP server returns a collection's full record as its only text and no structured content.
    toolResults:{computer_result:() => ({content:[{type:'text', text:JSON.stringify(collected)}]})}});
  const [cut] = cutEvents(events).filter(event => event.outcome === 'cut');
  assert.equal(cut.request_id, 'request-5');
  const record = continuityRecord(payloads[4]);
  assert.equal(record.situation_revision,
    events.find(event => event.type === 'working-state-commit' && event.cause === 'update_plan').ordinal);
  assert.equal(record.situation_written_after_op_seq, 50);
});

test('the cut marker lists at most the newest bounded source IDs and counts older ones', () => {
  const ids = Array.from({length:CUT_MARKER_SOURCE_IDS}, (_, n) => `${sessionId}-${n + 9}`);
  const text = cutMarker({removedTurns:70, uncoveredTurns:0, coveredThroughOperationId:operationId(70),
    knowledgeVersion:'v1', sourceIds:ids, omittedSourceIds:8, recentIntents:[], changesSince:null});
  const data = JSON.parse(text.split('\n')[1]);
  assert.equal(data.older_source_ids_unlisted, 8);
  assert.deepEqual(data.source_ids, [`9..${CUT_MARKER_SOURCE_IDS + 8}`]);
  assert.match(text, /older_source_ids_unlisted counts distinct earlier removed frames not listed; player_source can read one by its source_id while that frame is still retained\.$/);
  const bounded = JSON.parse(cutMarker({removedTurns:1, uncoveredTurns:0, coveredThroughOperationId:operationId(1),
    knowledgeVersion:'v1', sourceIds:ids.slice(0, 1), omittedSourceIds:0, recentIntents:[], changesSince:null}).split('\n')[1]);
  assert.ok(!Object.hasOwn(bounded, 'older_source_ids_unlisted'));
});

// R1 #1445 M1: the unlisted count is distinct IDs currently outside the list, not a count of evictions.
test('a removed source ID that re-enters the marker list stops counting as unlisted', () => {
  const listed = new Set(), unlisted = new Set();
  for (const n of [1, 2, 3, 4]) listRemovedSource(listed, unlisted, sourceId(n), 3);
  assert.deepEqual([[...listed], [...unlisted]], [[2, 3, 4].map(sourceId), [sourceId(1)]]);
  // Frame 1 is recalled and trimmed again: it re-enters the list and pushes frame 2 out.
  listRemovedSource(listed, unlisted, sourceId(1), 3);
  assert.deepEqual([[...listed], [...unlisted]], [[3, 4, 1].map(sourceId), [sourceId(2)]]);
  // Repeated churn of the same IDs never inflates the count: 2 re-enters and pushes 3 out, then 1 and 2 reorder.
  for (const n of [2, 1, 2, 1]) listRemovedSource(listed, unlisted, sourceId(n), 3);
  assert.deepEqual([[...listed], [...unlisted]], [[4, 2, 1].map(sourceId), [sourceId(3)]]);
  // The marker reports exactly that distinct count.
  const data = JSON.parse(cutMarker({removedTurns:6, uncoveredTurns:0, coveredThroughOperationId:operationId(6),
    knowledgeVersion:'v1', sourceIds:[...listed], omittedSourceIds:unlisted.size, recentIntents:[], changesSince:null}).split('\n')[1]);
  assert.equal(data.older_source_ids_unlisted, 1);
});

test('a clipped update can join a cut and use the verified coverage for the adopted version', async t => {
  const run = await play(t, async (n, {dir, publish}) => {
    if (n === 3) {
      const huge = knowledge();
      huge.articles[0].lead = 'x'.repeat(600_000);
      await listUpdate(dir, huge);
      await publish(publication(1), publication(2, 'v2'), {...publication(2), session:'f'.repeat(32)},
        {...publication(2), actor_id:'actor-10'});
    }
    return n === 4 ? reply() : observe(n, 1, 9000);
  }, {persistCommits:true});
  const {events, payloads} = run;
  assert.ok(!events.some(event => event.type === 'knowledge-delivery' && event.reason === 'invalid-entry'));
  const [cut] = cutEvents(events);
  assert.deepEqual([cut.request_id, cut.outcome, cut.knowledge_version, cut.covered_through_operation_id, cut.removed_turns],
    ['request-4', 'cut', 'v2', operationId(2), 2]);
  const marker = JSON.parse(markerText(payloads[3]).split('\n')[1]);
  assert.equal(marker.changes_since.article_changes[0].id, 'article-a');
  assert.ok(marker.changes_since.article_changes[0].lead.endsWith('…'));
  assert.equal(marker.uncovered_turns, 0);
  assert.equal(cut.uncovered_turns, 0);
  await assertPersistedCut(run, cut);
});

test('cut markers diff from the previous briefing even after mid-segment delivery, and carry the committed Board', async t => {
  const workingState = plan([
    item(1,{text:'Carry evidence',refs:[{kind:'fact_id',id:'fact-alone'}]}),
  ], {recent_closed:[{id:'p2',text:'Earlier work',closed_as:'done',cut_age:0}]});
  const v2 = knowledge('v2'), v3 = knowledge('v3');
  for (const value of [v2, v3]) {
    value.facts.pop();
    value.history.ended.push('fact-alone');
  }
  v3.articles[0].body[0].text = 'Changed claim under the same lead.';
  const {result, events, payloads} = await play(t, async (n, {dir, publish}) => {
    if (n === 1) { await listUpdate(dir, v2); await realDelay(1200); }
    if (n === 2) await publish(publication(1, 'v2'));
    if (n === 3) { await listUpdate(dir, v3); await publish(publication(2, 'v3')); }
    return n === 4 ? reply() : observe(n, 1, 4000);
  }, {workingState, maxImages:1});
  assert.deepEqual(events.filter(event => event.type === 'knowledge-delivery' && event.kind === 'update')
    .map(event => [event.outcome, event.previous_version, event.version]), [['delivered', 'v1', 'v2']]);
  const first = JSON.parse(markerText(payloads[2]).split('\n')[1]);
  const second = JSON.parse(markerText(payloads[3]).split('\n')[1]);
  assert.deepEqual([first.changes_since.from_version, first.changes_since.to_version], ['v1', 'v2']);
  assert.deepEqual(first.changes_since.corrections, [{old_id:'fact-alone', reason:'ended', by:[], affects_board:true}]);
  assert.deepEqual([boardIn(payloads[2]).cut_count, boardIn(payloads[2]).recent_closed.length], [1, 1]);
  assert.deepEqual([second.changes_since.from_version, second.changes_since.to_version], ['v2', 'v3']);
  assert.equal(second.changes_since.claim_updates[0].text, 'Changed claim under the same lead.');
  assert.equal(second.changes_since.corrections, undefined);
  assert.deepEqual([boardIn(payloads[3]).cut_count, boardIn(payloads[3]).recent_closed], [2, []]);
  assert.deepEqual([0, 2, 3].map(index => boardIn(payloads[index]).items[0].parked_cuts), [0, 1, 2]);
  assert.deepEqual(result.workingState.items.map(node=>node.id), ['p1']);
  assert.equal(result.workingState.items[0].parked_at_cut, 0);
  assert.ok(!payloads[2].messages.some(message => messageText(message).startsWith('BEGIN FALLIBLE KNOWLEDGE UPDATE')));
  assert.deepEqual(cutEvents(events).map(event => event.uncovered_turns), [0, 0]);
  assert.equal(events.filter(event => event.type === 'context-cut-overflow').length, 0);
});

test('Board-linked changes survive cut delta overflow and sent cuts emit context-cut-overflow', async t => {
  const workingState = plan([item(1,{text:'Verify baseline and target',refs:[{kind:'fact_id',id:'fact-a'}]})]);
  const v2 = knowledge('v2');
  for (let n = 0; n < 25; n++) v2.facts.push(fact(`extra-fact-${n}`, {text:'Extra material. '.repeat(64)}));
  const claim = 'Updated procedure for the working plan. '.repeat(25);
  v2.articles[0].body.push({text:claim, facts:['fact-a']});
  const maxChars = CUT_DELTA_CHARS;
  const routine = substantiveDelta(knowledge('v1'), v2, {maxChars});
  assert.equal(routine.claim_updates, undefined);
  assert.ok(routine.overflow.read_ids.includes('article-a'));
  const {result, events, payloads} = await play(t, async (n, {dir, publish}) => {
    if (n === 2) await publish(publication(1));
    if (n === 4) { await listUpdate(dir, v2); await publish(publication(3, 'v2')); }
    return n === 5 ? reply() : observe(n, 1, n === 4 ? 64_000 : 4000);
  }, {workingState,maxImages:1});
  assert.equal(boardIn(payloads[0]).items[0].text, 'Verify baseline and target');
  const marker = JSON.parse(markerText(payloads[4]).split('\n')[1]);
  assert.equal(boardIn(payloads[4]).items[0].text, 'Verify baseline and target');
  assert.equal(result.workingState.items[0].id, 'p1');
  assert.deepEqual(marker.changes_since.claim_updates,
    [{id:'article-a', text:claim, supporting_statuses:[[]]}]);
  const cutBriefing = events.find(event => event.kind === 'briefing' && event.receiving_player_request_id === 'request-5');
  const foldedChars = JSON.stringify({changes_since:marker.changes_since}).length;
  assert.ok(foldedChars <= maxChars);
  assert.ok(cutBriefing.text.length + foldedChars <= CUT_BRIEFING_CHARS);
  assert.ok(JSON.parse(cutBriefing.text.split('\n')[1]).world_situation.rows.some(row => row.id === 'fact-a'));
  assert.ok(marker.changes_since.overflow.omitted_count > 0);
  const cuts = cutEvents(events).filter(event => event.outcome === 'cut');
  assert.deepEqual(cuts.map(event => event.request_id), ['request-3', 'request-5']);
  assert.ok(cuts.every(event => !Object.hasOwn(event, 'overflow')));
  const overflows = events.filter(event => event.type === 'context-cut-overflow');
  assert.deepEqual(overflows.map(event => [event.request_id, event.overflow]),
    [['request-5', marker.changes_since.overflow]]);
  assert.doesNotMatch(JSON.stringify([...cuts, ...overflows]), /Verify baseline and target|affects_board|"working_state":/);
});

test('cut leaves an earlier Board-related ending visible when the replacement omits it, then retires it on the next cut', async t => {
  const workingState = plan([item(1,{text:'Carry evidence',refs:[{kind:'fact_id',id:'fact-alone'}]})]);
  const v2 = knowledge('v2'), v3 = knowledge('v3'), v4 = knowledge('v4');
  v2.facts.pop();
  v2.history.ended = ['fact-alone'];
  v4.articles[0].lead = 'Updated lead for cut two.';
  const {payloads} = await play(t, async (n, {dir, publish}) => {
    if (n === 1) { await listUpdate(dir, v2); await realDelay(1200); }
    if (n === 2) { await listUpdate(dir, v3); await publish(publication(1, 'v3')); }
    if (n === 3) { await listUpdate(dir, v4); await publish(publication(2, 'v4')); }
    return n === 4 ? reply() : observe(n, 1, 4000);
  }, {workingState, maxImages:1});
  const marker1 = JSON.parse(markerText(payloads[2]).split('\n')[1]);
  assert.equal(marker1.changes_since, undefined);
  assert.ok(payloads[2].messages.some(message => messageText(message).startsWith('BEGIN FALLIBLE KNOWLEDGE UPDATE (v2)')));
  assert.ok(!payloads[3].messages.some(message => messageText(message).startsWith('BEGIN FALLIBLE KNOWLEDGE UPDATE (v2)')));
});

test('strict-fit rescue advances the Board cut clock at the hard context limit', async t => {
  const workingState = plan([item(1,{text:'Continue the bounded plan'})], {revision:9,cut_count:9});
  const run = await play(t, async (n, {publish}) => {
    if (n === 2) await publish(publication(1));
    return n === 3 ? reply() : observe(n, 1, n === 2 ? 98_500 : 16);
  }, {workingState, maxImages:12, contextCut:{low_mark:95_000, high_mark:99_900, min_free:10}, persistCommits:true});
  const {result, events, payloads} = run;
  const cuts = cutEvents(events);
  assert.deepEqual(cuts.map(event => [event.outcome, event.cut_result]), [['cut', 'rescue']]);
  assert.equal(result.workingState.cut_count, 10);
  assert.ok(markerText(payloads[2]));
  await assertPersistedCut(run, cuts[0]);
});

test('an accepted orderly stop fences new cuts and remains visible after an earlier cut', async t => {
  const command = {schema:'player-control/1', type:'orderly_stop', id:'c'.repeat(32), session:sessionId, actor_id:actorId};
  const {events, payloads, result} = await play(t, async (n, {publish}) => {
    if (n === 2) await publish(publication(1));
    if (n === 3) await publish(publication(2));
    return n === 4 ? reply(null, [['player_finish', {disposition:'external_stop_complete', report:'Stopped',
      source_ids:[], control_id:command.id}]]) : observe(n, 1, 2500);
  }, {maxImages:1, observationDetail:OBSERVATION_DETAIL, onEvent:(event, control) => {
    if (event.type === 'tool-result' && event.request_id === 'request-3') control.write(JSON.stringify(command) + '\n');
  }});
  assert.equal(result.reason, 'external_stop_complete');
  assert.deepEqual(cutEvents(events).map(event => [event.request_id, event.outcome]), [['request-3', 'cut']]);
  assert.ok(events.some(event => event.type === 'control-accepted' && event.control_id === command.id));
  assert.equal(markerText(payloads[3]), markerText(payloads[2]));
  assert.ok(payloads[3].messages.some(message => messageText(message).startsWith('Automation control: orderly stop requested.')
    && messageText(message).endsWith(`control_id: ${command.id}`)));
});

test('a second capacity warning after a cut re-emits the full wrap-up instruction', async t => {
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 4) await publish(publication(3));
    if (n === 6) return reply();
    return observe(n, 1, [3, 4, 5].includes(n) ? 95_000 : 16);
  }, {contextCut:tokenCut, maxImages:12});
  assert.deepEqual(events.filter(event => event.type === 'tail-notice' && event.kinds.includes('context-capacity'))
    .map(event => event.request_id), ['request-4', 'request-6']);
  assert.ok(!JSON.stringify(payloads[4].messages).includes('Host context capacity'));
  assert.ok(JSON.stringify(payloads[5].messages).includes('Host context capacity is approaching'));
  assert.ok(JSON.stringify(payloads[5].messages).includes('No text summarization or history restoration is available.'));
});

test('an unknown player-transport/2 operation in a batch prevents cutting that batch', async t => {
  const dir = await mkdtemp(join(tmpdir(), 'player-context-cut-transport-'));
  t.after(() => rm(dir, {recursive:true, force:true}));
  const actor = join(dir, 'actors', 'actor-1'), list = join(actor, 'knowledge-updates.jsonl');
  await mkdir(actor, {recursive:true});
  const configuration = {...route(), context_cut:imageCut, max_context_images:2};
  let calls = 0;
  t.mock.method(McpClient.prototype, 'connect', async () => {});
  t.mock.method(McpClient.prototype, 'close', async () => {});
  t.mock.method(McpClient.prototype, 'listTools', async () => [{name:'computer_observe',
    inputSchema:{type:'object', properties:{intent:{type:'string'}}, required:['intent'], additionalProperties:false}}]);
  t.mock.method(McpClient.prototype, 'callTool', async () => {
    calls++;
    if (calls === 2) {
      return {content:[{type:'text', text:JSON.stringify({schema:'player-transport/2', status:'unknown', reason:'timeout'})}]};
    }
    return {content:[{type:'text', text:`Observation ${calls}`}, {type:'image', data:png, mimeType:'image/png'}],
      structuredContent:{schema:'player-computer-operation/2', kind:'observe', status:'completed',
        actor_id:actorId, session:sessionId, operation_id:operationId(calls), source:{source_id:sourceId(calls)}}};
  });
  const events = [], payloads = [];
  const result = await runHost({configuration, knowledge:knowledge('v1'), knowledgeUpdates:list,
    session:sessionId, actorId, pendingControlId:null, control:new PassThrough(), context:'Frozen player guide', opening:'Actor opening: offline fixture.', prompt:'Offline mission', model:model.id, effort:'off', mcpConfig:{command:process.execPath, args:[], cwd:dir,
      enabled:true, required:true, enabled_tools:['computer_observe'], startup_timeout_sec:2, tool_timeout_sec:2},
    fetch:async (_url, init) => {
      const payload = JSON.parse(init.body);
      payloads.push(payload);

      const n = payloads.length;
      if (n === 2) { await appendFile(list, JSON.stringify(publication(1)) + '\n'); await realDelay(1200); }
      return n === 4 ? reply() : observe(n, n === 1 ? 2 : 1);
    }, onEvent:event => events.push(event)});
  assert.equal(result.ok, true, result.reason);
  const cuts = cutEvents(events);
  assert.ok(cuts.length >= 1 && cuts.every(c => c.outcome === 'held-back' && c.reason === 'uncovered'));
});

test('min_free 10 holds back 9 covered turns and cuts at 10 covered turns', async t => {
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 10) await publish(publication(9));
    if (n === 11) await publish(publication(10));
    if (n === 12) return reply();
    return observe(n);
  }, {contextCut:{high_mark:90_000, low_mark:80_000, min_free:10}, maxImages:1});
  const cuts = cutEvents(events).filter(c => ['request-11', 'request-12'].includes(c.request_id));
  assert.deepEqual(cuts.map(c => [c.request_id, c.outcome, c.reason ?? null, c.removed_turns ?? c.available_turns]),
    [['request-11', 'held-back', 'below-min-free', 9], ['request-12', 'cut', null, 10]]);
  const marker12 = JSON.parse(markerText(payloads[11]).split('\n')[1]);
  assert.deepEqual([marker12.source_id_prefix, marker12.source_ids], [`${sessionId}-`, ['1..10']]);
});

test('handoff succeeds after a cut with a fresh situation summary', async t => {
  const dir = await mkdtemp(join(tmpdir(), 'player-context-cut-handoff-'));
  t.after(() => rm(dir, {recursive:true, force:true}));
  const actor = join(dir, 'actors', 'actor-1'), list = join(actor, 'knowledge-updates.jsonl');
  await mkdir(actor, {recursive:true});
  const configuration = {...route(), context_cut:imageCut, max_context_images:1};
  let operations = 0;
  const handoffOp = operationId(99), contextId = 'd'.repeat(32), contextSha = 'e'.repeat(64);
  t.mock.method(McpClient.prototype, 'connect', async () => {});
  t.mock.method(McpClient.prototype, 'close', async () => {});
  t.mock.method(McpClient.prototype, 'listTools', async () => [
    {name:'computer_observe', inputSchema:{type:'object', properties:{intent:{type:'string'}}, required:['intent'], additionalProperties:false}},
    {name:'player_handoff', inputSchema:workingStateSchema('handoff_arguments')},
  ]);
  t.mock.method(McpClient.prototype, 'callTool', async name => {
    if (name === 'player_handoff') {
      return {content:[{type:'text', text:'Handoff sealed'}],
        structuredContent:{schema:'player-computer-operation/2', kind:'handoff', status:'sealed',
          actor_id:actorId, session:sessionId, operation_id:handoffOp,
          handoff:{schema:'player-handoff/1', grants_authority:false, operation_id:handoffOp, session:sessionId,
            actor_id:actorId, context_id:contextId, context_sha256:contextSha, sealed_wall:1.5}}};
    }
    const n = ++operations;
    return {content:[{type:'text', text:`Observation ${n}`}, {type:'image', data:png, mimeType:'image/png'}],
      structuredContent:{schema:'player-computer-operation/2', kind:'observe', status:'completed',
        actor_id:actorId, session:sessionId, operation_id:operationId(n), seq:n, source:{source_id:sourceId(n)}}};
  });
  const events = [];
  let reqs = 0;
  const result = await runHost({configuration, knowledge:knowledge('v1'), knowledgeUpdates:list,
    session:sessionId, actorId, pendingControlId:null, control:new PassThrough(), context:'Frozen player guide', opening:'Actor opening: offline fixture.', prompt:'Offline mission', model:model.id, effort:'off', mcpConfig:{command:process.execPath, args:[], cwd:dir,
      enabled:true, required:true, enabled_tools:['computer_observe', 'player_handoff'], startup_timeout_sec:2, tool_timeout_sec:2},
    fetch:async (_url, init) => {
      const payload = JSON.parse(init.body);
      reqs++;
      if (reqs === 2) { await appendFile(list, JSON.stringify(publication(1)) + '\n'); await realDelay(1200); }

      assert.ok(reqs <= 3);
      return reqs === 3 ? reply(null, [['player_handoff', {summary:'Carry the latest view'}]]) : observe(reqs, 1, 8000);
    }, onEvent:event => events.push(event)});
  assert.deepEqual([result.ok, result.reason], [true, 'handoff']);
  assert.deepEqual(cutEvents(events).map(c => [c.request_id, c.outcome]), [['request-3', 'cut']]);
  assert.ok(events.some(e => e.type === 'handoff' && e.handoff_id === handoffOp));
  assert.equal(result.workingState.situation, 'Carry the latest view');
});

test('strict-fit rescue cuts a covered turn below min_free and independent of high_mark', async t => {
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 2) await publish(publication(1));
    return n === 3 ? reply() : observe(n, 1, n === 2 ? 98_000 : 16);
  }, {maxImages:12, contextCut:{low_mark:95_000, high_mark:99_900, min_free:10}});
  const [cut] = cutEvents(events);
  assert.deepEqual([cut.request_id, cut.outcome, cut.cut_result, cut.triggers, cut.removed_turns],
    ['request-3', 'cut', 'rescue', [], 1]);
  assert.ok(cut.tokens_before + model.maxTokens >= model.contextWindow);
  assert.ok(cut.tokens_after + model.maxTokens < model.contextWindow && cut.tokens_after < cut.tokens_before);
  assert.ok(markerText(payloads[2]));
});

test('best effort cuts the largest fit prefix when no prefix reaches the low mark', async t => {
  const {events} = await play(t, async (n, {publish}) => {
    if (n === 4) await publish(publication(3));
    return n === 5 ? reply() : observe(n, 1, n >= 3 ? 8000 : 16);
  }, {maxImages:12, contextCut:{low_mark:1, high_mark:7000, min_free:2}});
  assert.deepEqual(cutEvents(events).map(event => [event.outcome, event.cut_result, event.removed_turns, event.covered_through_operation_id]),
    [['held-back', undefined, undefined, null], ['cut', 'best_effort', 3, operationId(3)]]);
  const cut = cutEvents(events).at(-1);
  assert.ok(cut.tokens_after - cut.briefing_tokens > 1);
  assert.ok(cut.tokens_after < cut.tokens_before);
});

test('cut markers accumulate distinct committed intents with the most recent occurrence last', async t => {
  const clipped = 'x'.repeat(158) + '😀' + 'tail';
  const intents = ['inspect', 'collect', 'inspect', clipped, 'plan', 'confirm', 'route', 'inspect'];
  const {payloads} = await play(t, async (n, {publish}) => {
    if (n === 5) await publish(publication(8));
    if (n === 9) await publish(publication(16));
    if (n === 10) return reply();
    const intent = intents[n - 1] ?? 'latest protected';
    return reply(null, [['computer_observe', {intent}], ['computer_observe', {intent:'malformed\nintent'}]],
      usage([5, 9].includes(n) ? 13_000 : 16), undefined, `turn-${n}`);
  }, {maxImages:30, contextCut:{low_mark:1, high_mark:12_000, min_free:2}});
  const markers = [payloads[5], payloads[9]].map(payload => JSON.parse(markerText(payload).split('\n')[1]));
  assert.deepEqual(markers.map(marker => marker.recent_intents), [
    ['collect', 'inspect', 'x'.repeat(158) + '…'],
    ['x'.repeat(158) + '…', 'plan', 'confirm', 'route', 'inspect'],
  ]);
});

test('tiered uncovered-cut fallback holds between high_mark and uncovered ceiling, cuts uncovered above ceiling, and heals when coverage catches up', async t => {
  // high_mark=20_000 -> uncoveredHighMark=ceil(20_000 * 5 / 3)=33_334.
  const workingState = plan([item(1,{text:'Keep playing',refs:[{kind:'fact_id',id:'fact-alone'}]})]);
  const {events, payloads} = await play(t, async (n, {publish}) => {
    if (n === 6) await publish(publication(5));
    if (n === 7) return reply();
    // n=3 (request-4): 25_000 > high_mark but <= 33_334 -> holds back uncovered!
    // n=4 (request-5): 40_000 > 33_334 with 0 coverage -> tiered uncovered cut!
    // n=6 (request-7): coverage catches up through op 5, pressure 40_000 -> covered cut heals uncovered_turns to 0!
    const tok = n === 3 ? 25_000 : n === 4 ? 40_000 : n === 6 ? 40_000 : 16;
    return reply(null, [['computer_observe', {intent:`step-${n}`}]], usage(tok), undefined, `turn-${n}`);
  }, {workingState, maxImages:12, contextCut:{high_mark:20_000, low_mark:5_000, min_free:2}});
  const cuts = cutEvents(events);
  assert.deepEqual(cuts.map(c => [c.request_id, c.outcome, c.reason ?? c.cut_result, c.covered_through_operation_id, c.uncovered_turns]), [
    ['request-4', 'held-back', 'uncovered', null, undefined],
    ['request-5', 'cut', 'target', null, 2],
    ['request-7', 'cut', 'target', operationId(5), 0],
  ]);
  const uncovBanner = markerText(payloads[4]).split('\n');
  assert.ok(uncovBanner[0].includes('(some not yet curator-covered)'));
  const uncovData = JSON.parse(uncovBanner[1]);
  assert.deepEqual([uncovData.removed_turns, uncovData.uncovered_turns, uncovData.covered_through_operation_id,
    uncovData.source_id_prefix, uncovData.source_ids, uncovData.recent_intents, boardIn(payloads[4]).items.map(({id})=>id)],
    [2, 2, null, `${sessionId}-`, ['1..2'], ['step-1', 'step-2'], ['p1']]);
  const healedBanner = markerText(payloads[6]).split('\n');
  assert.ok(healedBanner[0].includes('older curator-covered turns omitted'));
  assert.equal(JSON.parse(healedBanner[1]).uncovered_turns, 0);
  // The uncovered cut names no curator coverage; the healed cut names the covered operation's session order.
  const [uncovered, healed] = [continuityRecord(payloads[4]), continuityRecord(payloads[6])];
  assert.deepEqual([uncovered.curator_covered_through, uncovered.retained_op_seq, uncovered.reload_or_resume, uncovered.same_session],
    [null, [3, 4], false, true]);
  assert.deepEqual([healed.curator_covered_through, healed.cut], [{operation_id:operationId(5), op_seq:5}, uncovered.cut + 1]);
});

test('hard-fit rescue drops uncovered turns when zero coverage exists instead of stopping on context-capacity', async t => {
  const {result, events, payloads} = await play(t, async n => {
    if (n === 3) return reply();
    return observe(n, 1, n === 2 ? 98_500 : 16);
  }, {maxImages:12, contextCut:{low_mark:95_000, high_mark:99_000, min_free:10}});
  assert.equal(result.ok, true);
  const [cut] = cutEvents(events);
  assert.deepEqual([cut.request_id, cut.outcome, cut.cut_result, cut.covered_through_operation_id, cut.removed_turns, cut.uncovered_turns],
    ['request-3', 'cut', 'rescue', null, 1, 1]);
  const marker = JSON.parse(markerText(payloads[2]).split('\n')[1]);
  assert.deepEqual([marker.removed_turns, marker.uncovered_turns, marker.covered_through_operation_id, marker.source_ids],
    [1, 1, null, [`${sessionId}-1`]]);
});

// #1104 A01 Actor 001 r45 emitted this error as MCP text, without structured content.
const rejectedInput = {actions:[{type:'text', text:'\b'.repeat(8)}, {type:'wait', seconds:0.5}],
  intent:'Try erasing the filter via text-input backspaces.'};
const preSubmission = {schema:'player-error/2', error:'request_error', reason:'Text must be 1..31 UTF8 bytes without controls',
  operation_id:'c821d3d65c824e738e2db88873c55361', submission:'none', input_replayed:false};
const toolError = value => ({isError:true, content:[{type:'text', text:JSON.stringify(value)}]});

// R-REGRESSION and R-UNCOVERED-CONTEXT-LOSS: exercise both cut lanes around
// an already-cut prefix with the recorded wire shape and two local coverage updates.
test('#1104 r45 pre-submission input rejection after a cut permits later covered and uncovered cuts', async t => {
  for (const covered of [true, false]) await t.test(covered ? 'covered prefix' : '#1037 uncovered fallback', async t => {
    const {events,payloads} = await play(t, async (n, {publish}) => {
      if (n === 4) await publish(publication(3));
      if (n === 5) return reply(null, [['computer_input', rejectedInput]], usage(16), undefined, 'r45');
      if (n === 7 && covered) await publish(publication(5));
      if (n === 8) return reply();
      return observe(n, 1, n === 4 || (n === 7 && covered) ? 25_000 : n === 7 ? 60_000 : 16);
    }, {contextCut:{high_mark:20_000, low_mark:5_000, min_free:3}, maxImages:12,
      toolResults:{computer_input:args => {
        assert.deepEqual(args,rejectedInput);
        return toolError(preSubmission);
      }}});
    assert.ok(JSON.stringify(payloads[5].messages).includes(preSubmission.operation_id));
    assert.ok(!JSON.stringify(payloads[7].messages).includes(preSubmission.operation_id));
    assert.deepEqual(cutEvents(events).map(row => [row.request_id,row.outcome,row.covered_through_operation_id,row.removed_turns,row.uncovered_turns]), [
      ['request-5','cut',operationId(3),3,0],
      ['request-8','cut',operationId(covered ? 5 : 3),3,covered ? 0 : 3],
    ]);
  });
});

test('only an explicit pre-submission MCP error bypasses the covered and uncovered cut barriers', async t => {
  const operation = {schema:'player-computer-operation/2', kind:'input', status:'completed',
    actor_id:actorId, session:sessionId, operation_id:operationId(99)};
  const operationResult = structuredContent => ({content:[{type:'text', text:'Input result'}],structuredContent});
  const cases = [
    ['unknown submission', toolError({...preSubmission, submission:'unknown'})],
    ['missing submission', toolError({...preSubmission, submission:undefined})],
    ['another error schema', toolError({...preSubmission, schema:'player-error/1'})],
    ['unparseable error text', {isError:true, content:[{type:'text', text:'not JSON'}]}],
    ['missing error payload', {isError:true, content:[]}],
    ['error with operation identity', {...operationResult(operation), isError:true}],
    ['missing operation ID', operationResult({...operation, operation_id:undefined})],
    ['mismatched actor', operationResult({...operation, actor_id:'actor-0'})],
    ['mismatched session', operationResult({...operation, session:'0'.repeat(32)})],
    ['no MCP error flag', {...toolError(preSubmission), isError:false}],
    ['handoff error without submission', toolError({schema:'player-error/2',error:'service_error',
      reason:'Unsupported player result',input_replayed:false}), 'player_handoff'],
    ['handoff with submission none', toolError({...preSubmission, reason:'Unsettled input cannot become a handoff'}), 'player_handoff', true],
  ];
  for (const [name,result,tool = 'computer_input',cut = false] of cases) await t.test(name, async t => {
    const {events} = await play(t, async (n, {publish}) => {
      if (n === 1) return reply(null, [[tool, tool === 'computer_input' ? rejectedInput : {}]], usage(16), undefined, 'first');
      if (n === 3) await publish(publication(1));
      if (n === 4) return reply();
      return observe(n, 1, n === 3 ? 60_000 : 16);
    }, {contextCut:{high_mark:20_000, low_mark:5_000, min_free:1}, maxImages:12, toolResults:{[tool]:() => result}});
    assert.ok(events.some(event => event.type === 'tool-result' && event.tool === tool && event.request_id === 'request-1'));
    assert.deepEqual(cutEvents(events).map(row => [row.request_id,row.outcome,row.covered_through_operation_id,row.reason]),
      [['request-4',cut ? 'cut' : 'held-back',operationId(1),cut ? undefined : 'uncovered']]);
  });
});

test('restore invalidation and orderly_stop still fence uncovered-cut fallback', async t => {
  const {events} = await play(t, async (n, {publish}) => {
    if (n === 2) await publish(restoration);
    if (n === 5) return reply();
    return observe(n, 1, n >= 3 ? 60_000 : 16);
  }, {maxImages:12, contextCut:{high_mark:20_000, low_mark:5_000, min_free:2}});
  assert.equal(cutEvents(events).length, 0);

  const command = {schema:'player-control/1', type:'orderly_stop', id:'c'.repeat(32), session:sessionId, actor_id:actorId};
  const {events:stopEvents, result} = await play(t, async n => {
    if (n === 4) return reply(null, [['player_finish', {disposition:'external_stop_complete', report:'Stopped',
      source_ids:[], control_id:command.id}]]);
    return observe(n, 1, n >= 3 ? 60_000 : 16);
  }, {maxImages:12, contextCut:{high_mark:20_000, low_mark:5_000, min_free:2}, onEvent:(event, control) => {
    if (event.type === 'tool-result' && event.request_id === 'request-2') control.write(JSON.stringify(command) + '\n');
  }});
  assert.equal(result.reason, 'external_stop_complete');
  assert.equal(cutEvents(stopEvents).length, 0);
});

test('covered hard-fit rescue below min_free wins over uncovered fallback even above the Tier-2 ceiling', async t => {
  // high_mark=20_000 -> uncoveredHighMark=33_334; min_free=2; turn 1 is covered, turn 2 is uncovered.
  // At request-4 (after turn 3), usage=99_500 exceeds hard limit (99_000) AND uncoveredHighMark.
  // Covered rescue (k=1) must win over cutting uncovered turns (k=2)!
  const {result, events} = await play(t, async (n, {publish}) => {
    if (n === 3) await publish(publication(1));
    if (n === 4) return reply();
    return observe(n, 1, n === 3 ? 99_500 : 16);
  }, {maxImages:12, contextCut:{high_mark:20_000, low_mark:5_000, min_free:2}});
  assert.equal(result.ok, true);
  const [cut] = cutEvents(events);
  assert.deepEqual([cut.request_id, cut.outcome, cut.cut_result, cut.removed_turns, cut.uncovered_turns, cut.covered_through_operation_id],
    ['request-4', 'cut', 'rescue', 1, 0, operationId(1)]);
});

test('unknown player-transport/2 op fences BOTH covered and uncovered cuts even above the Tier-2 ceiling', async t => {
  const dir = await mkdtemp(join(tmpdir(), 'player-context-cut-unknown-tier2-'));
  t.after(() => rm(dir, {recursive:true, force:true}));
  const actor = join(dir, 'actors', 'actor-1'), list = join(actor, 'knowledge-updates.jsonl');
  await mkdir(actor, {recursive:true});
  const configuration = {...route(), context_cut:{high_mark:20_000, low_mark:5_000, min_free:1}, max_context_images:12};
  let calls = 0;
  t.mock.method(McpClient.prototype, 'connect', async () => {});
  t.mock.method(McpClient.prototype, 'close', async () => {});
  t.mock.method(McpClient.prototype, 'listTools', async () => [{name:'computer_observe',
    inputSchema:{type:'object', properties:{intent:{type:'string'}}, required:['intent'], additionalProperties:false}}]);
  t.mock.method(McpClient.prototype, 'callTool', async () => {
    calls++;
    if (calls === 1) {
      return {content:[{type:'text', text:JSON.stringify({schema:'player-transport/2', status:'unknown', reason:'timeout'})}]};
    }
    return {content:[{type:'text', text:`Observation ${calls}`}, {type:'image', data:png, mimeType:'image/png'}],
      structuredContent:{schema:'player-computer-operation/2', kind:'observe', status:'completed',
        actor_id:actorId, session:sessionId, operation_id:operationId(calls), source:{source_id:sourceId(calls)}}};
  });
  const events = [];
  let reqs = 0;
  const result = await runHost({configuration, knowledge:knowledge('v1'), knowledgeUpdates:list,
    session:sessionId, actorId, pendingControlId:null, control:new PassThrough(), context:'Frozen player guide', opening:'Actor opening: offline fixture.', prompt:'Offline mission', model:model.id, effort:'off', mcpConfig:{command:process.execPath, args:[], cwd:dir,
      enabled:true, required:true, enabled_tools:['computer_observe'], startup_timeout_sec:2, tool_timeout_sec:2},
    fetch:async (_url, init) => {
      reqs++;

      // Even with verified coverage on turn 2 (op 2) AND tokens 60_000 > uncoveredHighMark (33_334),
      // turn 1 has an unknown transport op, so neither covered nor uncovered cuts may cross it.
      if (reqs === 2) { await appendFile(list, JSON.stringify(publication(2)) + '\n'); await realDelay(1200); }
      return reqs === 4 ? reply() : observe(reqs, 1, reqs >= 3 ? 60_000 : 16);
    }, onEvent:event => events.push(event)});
  assert.equal(result.ok, true, result.reason);
  const cuts = cutEvents(events);
  assert.ok(cuts.length >= 1 && cuts.every(c => c.outcome === 'held-back'));
});

test('repeated uncovered cuts track partial then full catch-up including read-only turns', async t => {
  const dir = await mkdtemp(join(tmpdir(), 'player-context-cut-partial-'));
  t.after(() => rm(dir, {recursive:true, force:true}));
  const actor = join(dir, 'actors', 'actor-1'), list = join(actor, 'knowledge-updates.jsonl');
  await mkdir(actor, {recursive:true});
  const configuration = {...route(), context_cut:{high_mark:20_000, low_mark:5_000, min_free:1}, max_context_images:12};
  let ops = 0;
  t.mock.method(McpClient.prototype, 'connect', async () => {});
  t.mock.method(McpClient.prototype, 'close', async () => {});
  t.mock.method(McpClient.prototype, 'listTools', async () => [
    {name:'computer_observe', inputSchema:{type:'object', properties:{intent:{type:'string'}}, required:['intent'], additionalProperties:false}},
    {name:'player_knowledge_read', inputSchema:{type:'object', properties:{intent:{type:'string'}}, required:['intent'], additionalProperties:false}},
  ]);
  t.mock.method(McpClient.prototype, 'callTool', async name => {
    if (name === 'player_knowledge_read') return {content:[{type:'text', text:'read-only'}]};
    const n = ++ops;
    return {content:[{type:'text', text:`Observation ${n}`}, {type:'image', data:png, mimeType:'image/png'}],
      structuredContent:{schema:'player-computer-operation/2', kind:'observe', status:'completed',
        actor_id:actorId, session:sessionId, operation_id:operationId(n), seq:n, source:{source_id:sourceId(n)}}};
  });
  const events = [];
  let reqs = 0;
  const result = await runHost({configuration, knowledge:knowledge('v1'), knowledgeUpdates:list,
    session:sessionId, actorId, pendingControlId:null, control:new PassThrough(), context:'Frozen player guide', opening:'Actor opening: offline fixture.', prompt:'Offline mission', model:model.id, effort:'off', mcpConfig:{command:process.execPath, args:[], cwd:dir,
      enabled:true, required:true, enabled_tools:['computer_observe', 'player_knowledge_read'], startup_timeout_sec:2, tool_timeout_sec:2},
    fetch:async (_url, init) => {
      reqs++;

      // Turn 1: op 1; Turn 2: read-only (no op); Turn 3: op 2 -> request-4 cuts 1 uncovered (uncovered_turns=1)
      // Turn 4: op 3 -> request-5 cuts 1 more uncovered (cumulative 2, uncovered_turns=2)
      // Coverage arrives for op 1 (turn 1 only) before request-6 -> request-6 cuts turn 3 (cumulative 3, uncovered_turns=2)
      // Coverage arrives for op 3 (turns 1..4) before request-7 -> request-7 cuts turn 4 (cumulative 4, uncovered_turns=0!)
      if (reqs === 5) { await appendFile(list, JSON.stringify(publication(1)) + '\n'); await realDelay(1200); }
      if (reqs === 6) { await appendFile(list, JSON.stringify(publication(3)) + '\n'); await realDelay(1200); }
      if (reqs === 7) return reply();
      if (reqs === 2) return reply(null, [['player_knowledge_read', {intent:'read'}]], usage(16), undefined, 'turn-2');
      const tok = reqs >= 3 ? 45_000 : 16;
      return reply(null, [['computer_observe', {intent:`obs-${reqs}`}]], usage(tok), undefined, `turn-${reqs}`);
    }, onEvent:event => events.push(event)});
  assert.equal(result.ok, true, result.reason);
  const applied = cutEvents(events).filter(c => c.outcome === 'cut');
  assert.deepEqual(applied.map(c => [c.cumulative_removed_turns, c.uncovered_turns, c.covered_through_operation_id]), [
    [1, 1, null],
    [2, 2, null],
    [3, 2, operationId(1)],
    [4, 0, operationId(3)],
  ]);
});

test('uncovered best-effort takes the largest fitting reducing prefix with earlier omissions held', async t => {
  // With maxImages=3, block=3, T1=1 img, T2=1 img, T3=2 imgs + unknown op (fencing allCuttable to [T1, T2]),
  // T4=1 img (protected=1): at request-5, the two omissions from request-4 are held.
  // Removing T1 leaves T2 omitted, so k=1 and k=2 both send 3 images. The longer prefix reduces tokens.
  const dir = await mkdtemp(join(tmpdir(), 'player-context-cut-nonmono-'));
  t.after(() => rm(dir, {recursive:true, force:true}));
  const actor = join(dir, 'actors', 'actor-1'), list = join(actor, 'knowledge-updates.jsonl');
  await mkdir(actor, {recursive:true});
  // Observations carry screen text, so removing two image-omitted turns outweighs the cut's continuity record.
  const configuration = {...route(), context_cut:{high_mark:4_000, low_mark:1, min_free:1}, max_context_images:3, context_image_block:3};
  let calls = 0;
  t.mock.method(McpClient.prototype, 'connect', async () => {});
  t.mock.method(McpClient.prototype, 'close', async () => {});
  t.mock.method(McpClient.prototype, 'listTools', async () => [{name:'computer_observe',
    inputSchema:{type:'object', properties:{intent:{type:'string'}}, required:['intent'], additionalProperties:false}}]);
  t.mock.method(McpClient.prototype, 'callTool', async () => {
    calls++;
    if (calls === 5) {
      return {content:[{type:'text', text:JSON.stringify({schema:'player-transport/2', status:'unknown', reason:'timeout'})}]};
    }
    return {content:[{type:'text', text:`Observation ${calls}${OBSERVATION_DETAIL}`}, {type:'image', data:png, mimeType:'image/png'}],
      structuredContent:{schema:'player-computer-operation/2', kind:'observe', status:'completed',
        actor_id:actorId, session:sessionId, operation_id:operationId(calls), source:{source_id:sourceId(calls)}}};
  });
  const events = [];
  let reqs = 0;
  const result = await runHost({configuration, knowledge:knowledge('v1'), knowledgeUpdates:list,
    session:sessionId, actorId, pendingControlId:null, control:new PassThrough(), context:'Frozen player guide', opening:'Actor opening: offline fixture.', prompt:'Offline mission', model:model.id, effort:'off', mcpConfig:{command:process.execPath, args:[], cwd:dir,
      enabled:true, required:true, enabled_tools:['computer_observe'], startup_timeout_sec:2, tool_timeout_sec:2},
    fetch:async (_url, init) => {
      reqs++;

      if (reqs === 5) return reply();
      return observe(reqs, reqs === 3 ? 3 : 1);
    }, onEvent:event => events.push(event)});
  assert.equal(result.ok, true, result.reason);
  const applied = cutEvents(events).filter(c => c.outcome === 'cut');
  assert.ok(applied.some(c => c.request_id === 'request-5' && c.cut_result === 'best_effort'
    && c.removed_turns === 2 && c.uncovered_turns === 2), JSON.stringify(events.filter(event=>['context-cut','context-estimate','context-image-projection'].includes(event.type))));
});

test('covered hard-fit rescue evaluates k < min_free even when coveredNormal is armed with eligible >= min_free', async t => {
  // Exact B1 condition: coveredNormal is armed (eligible = 2 >= min_free = 2), uncut exceeds hardLimit,
  // k=2 restores omitted images and STILL exceeds hardLimit, while k=1 fits strictly below hardLimit!
  const smallModel = {...model, contextWindow:6_300, maxTokens:1_000}; // Includes the lifecycle tool schemas.
  const hardLimit = smallModel.contextWindow - smallModel.maxTokens;
  const contextCut = {high_mark:2_990, low_mark:1, min_free:2};
  const {result, events} = await play(t, async (n, {publish}) => {
    if (n === 4) await publish(publication(2));
    if (n === 5) return reply();
    return observe(n, n === 3 ? 2 : 1, n === 4 ? 5500 : undefined);
  }, {
    maxImages:3, block:3,
    contextCut,
    routeOverrides:{model:smallModel, context_reserve_tokens:1_000},
  });
  assert.equal(result.ok, true);
  const estimate = events.find(event => event.type === 'context-estimate' && event.request_id === 'request-4');
  assert.ok(estimate.tokens < hardLimit, `request-4 used ${estimate.tokens} of ${hardLimit} tokens`);
  const [cut] = cutEvents(events).filter(c => c.outcome === 'cut');
  assert.ok(cut, JSON.stringify(events.filter(event=>['context-cut','context-estimate','context-image-projection'].includes(event.type))));
  assert.deepEqual([cut.request_id, cut.cut_result, cut.removed_turns, cut.uncovered_turns, cut.covered_through_operation_id],
    ['request-5', 'rescue', 1, 0, operationId(2)]);
  assert.ok(cut.tokens_before >= hardLimit && cut.tokens_after < hardLimit);
  assert.ok(cut.removed_turns < contextCut.min_free);
});

test('the host ranks overflow from tool intents, read and query IDs, and the Board while freezing each prefix', async t => {
  const startingKnowledge = knowledge('v1');
  startingKnowledge.facts.push(
    fact('mission-only', {subject:'Missionmagnet'}),
    fact('intent-only', {subject:'Intentmagnet'}),
    fact('board-only', {subject:'Boardmagnet'}),
    fact('history-only', {subject:'Historymagnet'}),
    fact('read-only'), fact('search-only'),
    ...Array.from({length:26}, (_, n) => fact(`routine-${n}`, {seen:position(n + 10)})),
  );
  startingKnowledge.history.replaced['old-rank'] = {reason:'restated',by:['history-only'],premise:'uncertain'};
  const old = {id:'old-rank',kind:'fact',scope:{game:'example'},branch_relation:null,tags:[],
    observed:position(1),disposition:'restated',successor_ids:['history-only'],sources:[],
    statement_kind:'observation',text:'Original history text'};
  startingKnowledge.archive.records.push(old);
  const records = startingKnowledge.facts.filter(item => item.id === 'read-only');
  const readResult = data => ({content:[{type:'text', text:JSON.stringify({
    schema:'player-knowledge/5', grants_authority:false, version:'v1', identity:'read-only', resolved_from:null,
    resolution:'current', ...data,
  })}]});
  const prompt = 'The objective contains Missionmagnet. '.repeat(150);
  const {payloads, events} = await play(t, async (n, {publish}) => {
    if (n === 1) return reply(null, [
      ['player_knowledge_read', {id_or_title:'An unrelated lookup title'}],
      ['player_knowledge_read', {id_or_title:'old-rank',by:'history_id',intent:'Historymagnet'}],
      ['player_knowledge_query', {query:'An unrelated search'}],
      ['computer_observe', {intent:'Intentmagnet'}],
    ], usage(4000), undefined, 'seed');
    if (n === 2) {
      await publish(publication(1));
      return observe(n);
    }
    if (n === 3) return reply(null, [['player_knowledge_query', {query:'An unrelated search'}]], usage(4000), undefined, 'tail');
    return reply();
  }, {workingState:plan([item(1,{text:'Boardmagnet',refs:[{kind:'fact_id',id:'fact-a'}]})]), startingKnowledge, prompt, maxImages:1, toolResults:{
    player_knowledge_read:({by}) => by === 'history_id'
      ? readResult({resolution:'history',identity:'old-rank',by,more:false,records:[old]})
      : readResult({records}),
    player_knowledge_query:() => readResult({resolution:'query',hits:[{id:'search-only',kind:'fact',subject:null,
      statement_kind:'observation',scope:{game:'example'},cited_by_articles:[],snippet:'Search match',via:'match'}]}),
  }});
  const briefings = events.filter(event => event.type === 'knowledge-delivery' && event.kind === 'briefing');
  assert.equal(briefings.length, 2);
  const opening = JSON.parse(briefings[0].text.split('\n')[1]);
  const cut = JSON.parse(briefings[1].text.split('\n')[1]);
  const ids = view => view.index.map(row => row.id);
  assert.ok(!ids(opening).includes('mission-only'));
  assert.ok(!ids(cut).includes('mission-only'));
  assert.ok(!ids(cut).includes('history-only'));
  assert.ok(ids(opening).includes('board-only'));
  assert.ok(ids(cut).includes('board-only'));
  for (const id of ['intent-only', 'read-only', 'search-only']) {
    assert.ok(!ids(opening).includes(id), id);
    assert.ok(ids(cut).includes(id), id);
  }
  assert.ok(cut.world_situation.rows.some(row => row.id === 'fact-a'));
  assert.ok(messageText(payloads[0].messages[1]).startsWith(prompt));
  assert.ok(messageText(payloads[2].messages[1]).startsWith(prompt));
  for (const [start, later, count] of [[0, 1, 2], [2, 3, 3]]) {
    const prefix = payload => Buffer.from(JSON.stringify({tools:payload.tools, messages:payload.messages.slice(0, count)}));
    assert.deepEqual(prefix(payloads[start]), prefix(payloads[later]));
  }
});

test('a high_mark-only best-effort cut compares heuristic scales when provider image usage is lower than heuristic', async t => {
  const highMarkOnly = {high_mark:3_800, low_mark:500, min_free:1};
  const {events} = await play(t, async (n, {publish}) => {
    if (n <= 4) return observe(n, 1, 2_800 + n * 400);
    if (n === 5) {
      await publish(publication(1));
      return observe(n, 1, 4_500);
    }
    return reply();
  }, {contextCut:highMarkOnly, maxImages:12});
  const cuts = cutEvents(events).filter(event => event.outcome === 'cut');
  assert.equal(cuts.length, 1, JSON.stringify(cutEvents(events)));
  assert.deepEqual(cuts[0].triggers, ['high_mark']);
  assert.equal(cuts[0].cut_result, 'best_effort');
  assert.equal(cuts[0].removed_turns, 1);
  assert.ok(cuts[0].tokens_after > cuts[0].tokens_before,
    'best-effort cut succeeds on like-for-like heuristic reduction even when post-cut heuristic exceeds pre-cut provider usage');
});
