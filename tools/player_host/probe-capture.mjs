// Adapter-side capture. The only HTTP listener here is a private fixture bridge
// to the stdio MCP child. All inference traffic goes through the caller's pipe.
import {createServer} from 'node:http';
import {createInterface} from 'node:readline';
import {PassThrough} from 'node:stream';
import {fileURLToPath} from 'node:url';
import {runHost} from './host.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const input = createInterface({input:process.stdin, crlfDelay:Infinity});
const lines = input[Symbol.asyncIterator]();
const send = value => process.stdout.write(JSON.stringify(value) + '\n');
async function receive() {
  const {value, done} = await lines.next();
  if (done) throw new Error('Capture pipe closed');
  return JSON.parse(value);
}
async function exchange(value) {
  send(value);
  return receive();
}

const events = new Set(['tool-start', 'tool-refused', 'tool-result', 'response-complete', 'context-cut', 'tail-notice']);
const session = 'a'.repeat(32);
const actorId = 'actor-1';

function rewriteReviewText(text, before, after) {
  let changed = false;
  const rewritten = text.split('\n').map(line => {
    if (line.includes('active_unchanged_cuts:') && line.includes('abandon_when:') && line.endsWith(before)) {
      changed = true;
      return line.slice(0, -before.length) + after;
    }
    return line;
  }).join('\n');
  return changed ? rewritten : null;
}

function rewriteStrategicReview(body, replacement) {
  if (!replacement) return body;
  const [before, after] = replacement;
  const payload = JSON.parse(body);
  let changed = false;
  for (const message of payload.messages.slice(2)) {
    if (message.role !== 'user') continue;
    if (typeof message.content === 'string') {
      const next = rewriteReviewText(message.content, before, after);
      if (next !== null) {
        message.content = next;
        changed = true;
      }
    } else if (Array.isArray(message.content)) {
      for (const part of message.content) {
        if (part.type !== 'text') continue;
        const next = rewriteReviewText(part.text, before, after);
        if (next !== null) {
          part.text = next;
          changed = true;
        }
      }
    }
  }
  return changed ? JSON.stringify(payload) : body;
}

async function capture(settings) {
  const {configuration, guide, prompt, working_state, knowledge, source_ids, enabled_tools, effort} = settings;
  const python = process.env.ENACTIVE_TEST_PYTHON;
  if (!python) throw new Error('Set ENACTIVE_TEST_PYTHON to the project Python');
  const stop = new AbortController();
  let turn = -1;
  let bridgeError;
  const bridge = createServer(async (request, response) => {
    try {
      if (request.method !== 'POST' || request.url !== '/script') throw new Error('Invalid fixture request');
      const chunks = [];
      for await (const chunk of request) chunks.push(chunk);
      const call = JSON.parse(Buffer.concat(chunks));
      const result = await exchange({type:'tool', turn, ...call});
      response.end(JSON.stringify({...result, session, actorId}));
    } catch (error) {
      bridgeError = error;
      response.writeHead(500).end();
      stop.abort();
    }
  });
  await new Promise(resolve => bridge.listen(0, '127.0.0.1', resolve));
  try {
    const control = new PassThrough();
    const result = await runHost({configuration, context:guide, prompt, workingState:working_state,
      knowledge, effort, model:configuration.model.id, session, actorId, pendingControlId:null,
      workingStateSources:{indexed:source_ids, available:source_ids},
      signal:stop.signal, control,
      mcpConfig:{command:python, args:['-m', 'tools.strategic_planning_probe',
        '_tactical-stdio', String(bridge.address().port)], cwd:root,
        enabled:true, required:true, enabled_tools, startup_timeout_sec:8, tool_timeout_sec:5},
      fetch:async (url, init) => {
        turn++;
        const headers = Object.fromEntries(new Headers(init.headers));
        if (headers.authorization || headers['x-api-key'] || !url.startsWith(configuration.broker_url + '/'))
          throw new Error('Unexpected capture transport');
        const answer = await exchange({type:'request', turn, path:url.slice(configuration.broker_url.length),
          body:rewriteStrategicReview(init.body, settings.strategic_review_replace), headers});
        if (answer.stop) {
          stop.abort();
          return new Response(null, {status:400});
        }
        return new Response(answer.body, {status:answer.status, headers:answer.headers});
      },
      persistWorkingStateCommit:(_ordinal, bytes) => {
        const commit = JSON.parse(bytes);
        send({type:'commit', turn, commit});
      },
      onEvent:event => {
        if (events.has(event.type)) {
          const {wall_time, monotonic_ms, response_progress, ...details} = event;
          send({type:'event', turn, event:details});
        }
      }});
    control.destroy();
    if (bridgeError) throw bridgeError;
    send({type:'done', result:{ok:result.ok, reason:result.reason, working_state:result.workingState}});
  } finally {
    bridge.closeAllConnections();
    await new Promise(resolve => bridge.close(resolve));
  }
}

try {
  await capture(await receive());
} catch (error) {
  send({type:'error', reason:error.message});
  process.exitCode = 1;
} finally {
  input.close();
}
