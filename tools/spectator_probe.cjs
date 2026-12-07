#!/usr/bin/env node
// Read-only live spectator observer: drive the gateway page in sandboxed Chrome, record what a human sees.
// It never clicks Pause or any other control. Its only non-GET request is one intentional `POST /api/status`,
// which the gateway must refuse with HTTP 403. Always writes <out>/probe.json, even on failure.
//   node tools/spectator_probe.cjs --url http://127.0.0.1:PORT/ --out DIR [--session HEX32] [--sibling-session HEX32]
//        [--claim-id HEX32] [--manifest-sha256 HEX64] [--source-commit HEX40]
const fs = require('node:fs');
const path = require('node:path');
const S = require('../tests/fixtures/spectator/support.cjs');

const PROBE_SCHEMA = 'spectator-probe/1';

const FLAGS = {
  url: null, out: null, session: /^[0-9a-f]{32}$/, 'sibling-session': /^[0-9a-f]{32}$/,
  'claim-id': /^[0-9a-f]{32}$/, 'manifest-sha256': /^[0-9a-f]{64}$/, 'source-commit': /^[0-9a-f]{40}$/,
};

function parse(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i += 2) {
    const name = argv[i]?.replace(/^--/, '');
    if (!(name in FLAGS) || !argv[i].startsWith('--') || argv[i + 1] === undefined) throw new Error(`Unknown or incomplete argument: ${argv[i]}`);
    if (FLAGS[name] && !FLAGS[name].test(argv[i + 1])) throw new Error(`--${name} has the wrong form`);
    args[name] = argv[i + 1];
  }
  if (!args.url || !args.out) throw new Error('--url and --out are required');
  const {protocol, hostname} = new URL(args.url);
  if (protocol !== 'http:' || !['127.0.0.1', 'localhost', '[::1]'].includes(hostname)) throw new Error('--url must be a loopback http URL');
  return args;
}

const getJson = (page, route) => page.evaluate(async r => {
  const response = await fetch(r, {cache: 'no-store'});
  let body = null;
  try { body = await response.json(); } catch { /* non-JSON body is recorded as null */ }
  return {status: response.status, body};
}, route);

const drawnPixels = page => page.evaluate(() => {
  const canvas = document.getElementById('feed');
  if (!canvas || canvas.hidden || !canvas.width || !canvas.height) return {verified: false, width: canvas?.width ?? 0, height: canvas?.height ?? 0};
  const {data} = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height);
  const seen = new Set();
  for (let i = 0; i < data.length && seen.size < 64; i += 4 * 7) seen.add((data[i] << 16) | (data[i + 1] << 8) | data[i + 2]);
  return {verified: seen.size > 1, width: canvas.width, height: canvas.height, distinct_colors_sampled: seen.size};
});

const options = page => page.$$eval('#runpick option', os => os.map(o => ({
  value: o.value, label: o.textContent.trim(), optgroup: o.parentElement.tagName === 'OPTGROUP' ? o.parentElement.label : null, selected: o.selected})));

async function observe(page, args, record) {
  await S.until(page, () => document.querySelector('#connection[data-state="ok"]'));
  await S.visible(page, '#feed');
  await S.until(page, () => {
    const c = document.getElementById('feed');
    return c && !c.hidden && c.width > 0 && c.height > 0;
  });
  record.feed = await page.$eval('#feed', n => {
    const box = n.getBoundingClientRect();
    return {width: n.width, height: n.height, box_height: box.height};
  });
  await S.waitFor(async () => (record.feed.pixels = await drawnPixels(page)).verified, 'feed drawn pixels', 9000).catch(() => {});
  record.feed.drawn_pixels_verified = Boolean(record.feed.pixels?.verified) && record.feed.width > 0 && record.feed.height > 0 && record.feed.box_height > 0;
  record.connection_ok = true;
  record.runpick = await options(page);
  await page.screenshot({path: path.join(args.out, 'watch.png')});

  const status = await getJson(page, '/api/status');
  record.status = {http: status.status, session: status.body?.session ?? null, schema: status.body?.schema ?? null};
  const session = args.session || status.body?.session;
  record.session_matched = args.session ? status.body?.session === args.session : null;
  const runs = await getJson(page, '/api/view/runs');
  record.runs_http = runs.status;
  const prefix = `/api/view/run/${session}`;
  const reads = {};
  for (const name of ['summary', 'working-state', 'working-state/events', 'curator']) {
    const {status: http, body} = await getJson(page, `${prefix}/${name}`);
    reads[name] = {http, schema: body?.schema ?? null};
    if (name === 'curator') {
      const sleep = body?.sleep_consolidation ?? null;
      record.curator = {
        intermediate_commits_without_bytes: body?.intermediate_commits_without_bytes ?? null,
        sleep_consolidation: sleep && {sleep_id: sleep.sleep_id ?? null, source_status: sleep.source_status ?? null,
          spend_usd: sleep.spend_usd ?? null, tokens: sleep.tokens ?? null, wake_segment: sleep.wake_segment ?? null},
      };
    }
  }
  record.reads = reads;

  // The one intentional mutation-shaped request: the gateway must refuse it.
  page.allowProbePostStatus = true;
  try {
    record.post_status_http = (await page.evaluate(async () => (await fetch('/api/status', {method: 'POST', body: '{}'})).status));
  } finally { page.allowProbePostStatus = false; }

  await S.go(page, '#curator', '#cur-sleep, #curator-empty, #cur-runner');
  await page.screenshot({path: path.join(args.out, 'curator.png'), fullPage: true});
  await S.go(page, '#diagnostics', '#app');
  await new Promise(r => setTimeout(r, 400));
  await page.screenshot({path: path.join(args.out, 'diagnostics.png'), fullPage: true});

  if (args['sibling-session']) {
    const sibling = args['sibling-session'];
    await S.pickSession(page, sibling);
    const {body} = await getJson(page, `/api/view/run/${sibling}/curator`);
    record.sibling = {session: sibling, sleep_source_status: body?.sleep_consolidation?.source_status ?? null};
    await S.pickSession(page, session);
  }
  await S.go(page, '#watch', '#feed');
  record.final_hash = await page.evaluate(() => location.hash);
}

async function main() {
  const args = parse(process.argv.slice(2));
  fs.mkdirSync(args.out, {recursive: true});
  const record = {schema: PROBE_SCHEMA, captured_started_at: new Date().toISOString(), captured_ended_at: null,
    url: args.url, session: args.session ?? null, claim_id: args['claim-id'] ?? null,
    manifest_sha256: args['manifest-sha256'] ?? null, source_commit: args['source-commit'] ?? null, ok: false, error: null};
  let browser, page;
  try {
    browser = await S.launch();
    page = await S.open(browser, args.url);
    await observe(page, args, record);
  } catch (error) {
    record.error = String(error.message || error).slice(0, 2000);
  } finally {
    const d = page?.diagnostics;
    const unexpected = (d?.responses ?? []).filter(r => r.status >= 400);
    record.console_errors = d?.console_errors ?? [];
    record.page_errors = d?.page_errors ?? [];
    record.request_failed = d?.request_failed ?? [];
    record.allowed_probe_403 = d?.allowed_probe_403 ?? null;
    record.unexpected_http_errors = (page?.problems ?? []).filter(p => p.startsWith('http '));
    record.http_errors_seen = unexpected.length;
    record.response_count = d?.responses.length ?? 0;
    record.responses = (d?.responses ?? []).slice(0, 100);
    record.problems = page?.problems ?? [];
    record.ok = !record.error && record.problems.length === 0 && record.post_status_http === 403
      && record.feed?.drawn_pixels_verified === true && record.session_matched !== false
      && (!args['sibling-session'] || record.sibling?.sleep_source_status === 'other_run');
    record.captured_ended_at = new Date().toISOString();
    fs.writeFileSync(path.join(args.out, 'probe.json'), JSON.stringify(record, null, 2) + '\n');
    await page?.close().catch(() => {});
    await browser?.close().catch(() => {});
  }
  console.log(JSON.stringify({ok: record.ok, out: path.join(args.out, 'probe.json')}));
  process.exitCode = record.ok ? 0 : 1;
}

if (require.main === module) main().catch(error => { console.error(error.message); process.exitCode = 2; });
module.exports = {PROBE_SCHEMA};
