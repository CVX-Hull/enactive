#!/usr/bin/env node
import { link, lstat, mkdtemp, open, readFile, rm, writeFile } from 'node:fs/promises';
import { constants } from 'node:fs';
import { createHash } from 'node:crypto';
import { basename, dirname, join, resolve } from 'node:path';
import { MAX_SOURCE_IMAGE_BYTES } from '../host_shared/contracts.mjs';
import { parseBoardTip, parseWorkingState, persistWorkingStateCommit, readBoardTip, serializeWorkingState, WORKING_STATE_MAX_BYTES } from './working-state.mjs';
import { parseDeliveredKnowledgeJson } from './knowledge.mjs';
import { readOperationalNotes } from './operational-notes.mjs';
import { INPUT_LIMIT_BYTES, HOST_TELEMETRY, HostError, runHost, validateConfiguration, validateMcpConfiguration } from './host.mjs';

const PNG_SIGNATURE = Buffer.from('89504e470d0a1a0a', 'hex');

// player-host/20 modes: `run` hosts one actor, `validate` checks route and MCP
// table offline. Each required flag occurs exactly once and each optional flag at
// most once; values are non-empty. The flag set is closed.
function parseFlags(argv, required, optional = new Set()) {
  const args = {};
  for (let i=0; i<argv.length; i+=2) {
    const key = argv[i], value = argv[i+1];
    if ((!required.has(key) && !optional.has(key)) || args[key] !== undefined || !value) throw new HostError('invalid-arguments');
    args[key] = value;
  }
  if ([...required].some(key => args[key] === undefined)) throw new HostError('invalid-arguments');
  return args;
}
async function readBounded(path, signal, limit = INPUT_LIMIT_BYTES, raw = false) {
  const stat = await lstat(path);
  if (!stat.isFile() || stat.size > limit) throw new HostError('invalid-input-file');
  const file = await open(path, constants.O_RDONLY | constants.O_NOFOLLOW);
  try {
    const data = Buffer.alloc(limit + 1);
    let offset = 0;
    while (offset < data.length) {
      const {bytesRead} = await file.read(data, offset, data.length - offset, null);
      if (!bytesRead) break;
      offset += bytesRead;
      if (signal?.aborted) throw new HostError('cancelled');
    }
    if (offset > limit) throw new HostError('input-too-large');
    const bytes = data.subarray(0, offset);
    return raw ? bytes : bytes.toString('utf8');
  } finally { await file.close(); }
}
async function stageWorkingState(path, state) {
  const tmp = await mkdtemp(join(dirname(path), '.player-working-state-'));
  const file = join(tmp, 'pending.json');
  const discard = () => rm(tmp, {recursive:true, force:true});
  try {
    try {
      await lstat(path);
      throw new HostError('working-state-output-exists');
    } catch (error) {
      if (error.code !== 'ENOENT') throw error;
    }
    await writeFile(file, serializeWorkingState(state), {mode:0o600, flag:'wx'});
    return {
      async commit() {
        await link(file, path);
        await discard();
      },
      discard,
    };
  } catch (error) {
    await discard();
    throw error;
  }
}

async function pinSources(path, state, session, signal) {
  const ids = new Set(state.items.flatMap(item => item.refs.filter(ref => ref.kind === 'source_id').map(ref => ref.id)));
  const indexed = new Set(), available = new Set();
  const actors = dirname(dirname(resolve(path)));
  if (!ids.size || basename(actors) !== 'actors') return {indexed, available};
  const admission = dirname(actors);
  // The driver freezes the index. Check the indexed bytes for the plan badge.
  let index = null, indexFile;
  try {
    indexFile = await open(join(admission, 'source-index.json'), constants.O_RDONLY | constants.O_NOFOLLOW);
    if ((await indexFile.stat()).isFile()) index = JSON.parse(await indexFile.readFile('utf8'));
  } catch {
    // The pin remains in the plan with no current evidence of availability.
  } finally {
    await indexFile?.close();
  }
  const regular = async path => (await lstat(path).catch(() => null))?.isFile();
  const relative = value => typeof value === 'string' && value.split('/').every(part => part && part !== '.' && part !== '..');
  for (const id of ids) {
    if (id.startsWith(session + '-')) {
      if (await regular(join(admission, 'sources', id + '.png'))) { indexed.add(id); available.add(id); }
      continue;
    }
    const entry = index?.schema === 'player-source-index/2' ? index.sources?.[id] : null;
    const origin = entry && index.roots?.[entry.root];
    if (!origin?.path?.startsWith('.runtime/') || !relative(origin.path) || !relative(entry.relpath)
        || !id.startsWith(origin.session_id + '-')) continue;
    indexed.add(id);
    try {
      const parts = `${origin.path}/${entry.relpath}`.split('/');
      const filename = parts.pop();
      let parent = process.cwd();
      for (const part of parts) {
        parent = join(parent, part);
        if (!(await lstat(parent)).isDirectory()) throw new HostError('invalid-input-file');
      }
      const png = await readBounded(join(parent, filename), signal, MAX_SOURCE_IMAGE_BYTES, true);
      if (png.subarray(0, PNG_SIGNATURE.length).equals(PNG_SIGNATURE)
          && createHash('sha256').update(png).digest('hex') === entry.source?.sha256) available.add(id);
    } catch {
      // The retained pin renders stale when the indexed bytes cannot be verified.
    }
  }
  return {indexed, available};
}

async function validateMode(argv) {
  try {
    const args = parseFlags(argv, new Set(['--config', '--mcp-config', '--model', '--effort']));
    const [route, mcp] = await Promise.all([readBounded(args['--config']), readBounded(args['--mcp-config'])]);
    validateConfiguration(JSON.parse(route), args['--model'], args['--effort']);
    validateMcpConfiguration(JSON.parse(mcp));
    process.exitCode = 0;
  } catch (error) {
    process.stderr.write(`invalid: ${error instanceof HostError ? error.reason : 'invalid-input'}\n`);
    process.exitCode = 1;
  }
}
const mode = process.argv[2];
if (mode === 'validate') {
  await validateMode(process.argv.slice(3));
  process.exit(process.exitCode);
}

const output = event => {
  const start = performance.now(), line = JSON.stringify(event) + '\n';
  const encoded = performance.now(), accepted = process.stdout.write(line);
  const enqueued = performance.now();
  return {json_ms:encoded - start, enqueue_ms:enqueued - encoded,
    bytes:Buffer.byteLength(line), backpressure_signals:accepted ? 0 : 1};
};
const started = performance.now();
const controller = new AbortController();
const cancel = () => controller.abort();
process.on('SIGINT', cancel);
process.on('SIGTERM', cancel);
try {
  if (mode !== 'run') throw new HostError('invalid-arguments');
  const args = parseFlags(process.argv.slice(3), new Set(['--config', '--mcp-config', '--context', '--prompt',
    '--opening', '--session', '--actor-id', '--pending-control-id', '--delivered-knowledge', '--model', '--effort',
    '--working-state', '--working-state-out', '-o']),
    new Set(['--knowledge-updates', '--inputs-manifest', '--operational-notes', '--parent-board-tip']));
  const [route, mcp, context, prompt, opening, knowledge, stateBytes, operationalNotes] = await Promise.all([
    readBounded(args['--config'], controller.signal), readBounded(args['--mcp-config'], controller.signal),
    readBounded(args['--context'], controller.signal), readBounded(args['--prompt'], controller.signal),
    readBounded(args['--opening'], controller.signal),
    readFile(args['--delivered-knowledge'], {encoding:'utf8', signal:controller.signal}),
    readBounded(args['--working-state'], controller.signal, WORKING_STATE_MAX_BYTES + 1, true),
    readOperationalNotes(args, path => readBounded(path, controller.signal, INPUT_LIMIT_BYTES, true)),
  ]);
  let workingState;
  try { workingState = parseWorkingState(stateBytes); }
  catch { throw new HostError('invalid-working-state'); }
  const workingStateSources = await pinSources(args['--working-state'], workingState, args['--session'], controller.signal);
  const outputDir = dirname(resolve(args['--working-state-out']));
  const actorsDir = dirname(outputDir);
  const commitDir = join(basename(actorsDir) === 'actors' ? dirname(actorsDir) : outputDir, 'working-state-commits');
  let boardTip;
  try {
    const localTip = readBoardTip(commitDir, args['--session'], workingState);
    const parentTip = args['--parent-board-tip']
      ? parseBoardTip(await readBounded(args['--parent-board-tip'], controller.signal, 1024, true), workingState) : null;
    if (localTip && parentTip && localTip.commit_sha256 !== parentTip.commit_sha256) throw new HostError('invalid-board-tip');
    boardTip = localTip ?? parentTip;
  } catch (error) {
    if (error instanceof HostError && error.reason === 'cancelled') throw error;
    throw new HostError('invalid-board-tip');
  }
  let settlement;
  const result = await runHost({configuration:JSON.parse(route), mcpConfig:JSON.parse(mcp), context, prompt, opening,
    operationalNotes, workingState, workingStateSources, boardTip,
    persistWorkingStateCommit:(ordinal, bytes) => persistWorkingStateCommit(commitDir, ordinal, bytes),
    stageWorkingState:state => stageWorkingState(args['--working-state-out'], state),
    knowledge:parseDeliveredKnowledgeJson(knowledge), knowledgeUpdates:args['--knowledge-updates'] ?? null,
    session:args['--session'], actorId:args['--actor-id'],
    pendingControlId:args['--pending-control-id'] === 'none' ? null : args['--pending-control-id'],
    control:process.stdin, model:args['--model'], effort:args['--effort'], signal:controller.signal, onEvent:event => {
    if (event.type === 'settled') settlement = event;
    else return output(event);
  }});
  let writeFailed = false;
  if (result.ok && ['task_complete', 'cannot_continue', 'external_stop_complete'].includes(result.reason)) {
    try { await writeFile(args['-o'], result.finalText + '\n', {encoding:'utf8', signal:controller.signal}); }
    catch { writeFailed = true; }
  }
  output(settlement);
  process.exitCode = result.ok && !writeFailed ? 0 : 1;
} catch (error) {
  output({type:'settled', telemetry_version:HOST_TELEMETRY, wall_time:new Date().toISOString(), monotonic_ms:performance.now() - started, ok:false, reason:error instanceof HostError ? error.reason : error.message?.startsWith('invalid-delivered-knowledge') ? 'invalid-delivered-knowledge' : 'invalid-input-or-output', requests:0, player_requests:0,
    spent_usd:'0', board_tip:null, native_cleanup_claimed:false});
  process.exitCode=1;
} finally {
  process.off('SIGINT', cancel);
  process.off('SIGTERM', cancel);
}
