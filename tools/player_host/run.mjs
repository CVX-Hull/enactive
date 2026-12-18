#!/usr/bin/env node
import { createHash } from 'node:crypto';
import { link, lstat, mkdtemp, open, readFile, rm, writeFile } from 'node:fs/promises';
import { constants } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { SOURCE_AVAILABILITY } from '../host_shared/contracts.mjs';
import { parseBoardTip, parseWorkingState, persistWorkingStateCommit, readBoardTip, serializeWorkingState, WORKING_STATE_MAX_BYTES } from './working-state.mjs';
import { parseDeliveredKnowledgeJson } from './knowledge.mjs';
import { INPUT_LIMIT_BYTES, HOST_TELEMETRY, HostError, runHost, validateConfiguration, validateMcpConfiguration } from './host.mjs';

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

/** The custodian's `player-source-availability/1` projection of the frozen Board's source pins: which are
 * indexed (current-session store rows or frozen index entries) and which still have verified pixels. The
 * bytes must be the ones the driver bound in `player-host-inputs/10` (`boundSha256`). */
function parseSourceAvailability(bytes, session, boundSha256) {
  if (!/^[0-9a-f]{64}$/.test(boundSha256) || createHash('sha256').update(bytes).digest('hex') !== boundSha256)
    throw new HostError('invalid-source-availability');
  let value;
  try { value = JSON.parse(bytes.toString('utf8')); } catch { throw new HostError('invalid-source-availability'); }
  const ids = list => Array.isArray(list) && list.length <= 4096
    && list.every(id => typeof id === 'string' && id.length > 0 && id.length <= 256) && new Set(list).size === list.length;
  if (!value || typeof value !== 'object' || Array.isArray(value)
      || Object.keys(value).sort().join() !== 'available,indexed,schema,session'
      || value.schema !== SOURCE_AVAILABILITY || value.session !== session || !ids(value.indexed) || !ids(value.available)
      || value.available.some(id => !value.indexed.includes(id))) throw new HostError('invalid-source-availability');
  return {indexed:new Set(value.indexed), available:new Set(value.available)};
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
    '--working-state', '--working-state-out', '--source-availability', '--source-availability-sha256', '-o']),
    new Set(['--knowledge-updates', '--parent-board-tip']));
  const [route, mcp, context, prompt, opening, knowledge, stateBytes, availability] = await Promise.all([
    readBounded(args['--config'], controller.signal), readBounded(args['--mcp-config'], controller.signal),
    readBounded(args['--context'], controller.signal), readBounded(args['--prompt'], controller.signal),
    readBounded(args['--opening'], controller.signal),
    readFile(args['--delivered-knowledge'], {encoding:'utf8', signal:controller.signal}),
    readBounded(args['--working-state'], controller.signal, WORKING_STATE_MAX_BYTES + 1, true),
    readBounded(args['--source-availability'], controller.signal, INPUT_LIMIT_BYTES, true),
  ]);
  let workingState;
  try { workingState = parseWorkingState(stateBytes); }
  catch { throw new HostError('invalid-working-state'); }
  const workingStateSources = parseSourceAvailability(availability, args['--session'],
    args['--source-availability-sha256']);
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
    workingState, workingStateSources, boardTip,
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
