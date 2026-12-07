// The read-only live spectator observer against the real fixture stack.
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const S = require('./fixtures/spectator/support.cjs');
const {PROBE_SCHEMA} = require('../tools/spectator_probe.cjs');

let fx, out;
before(async () => {
  fx = await S.startFixture();
  out = fs.mkdtempSync(path.join(os.tmpdir(), 'spectator-probe-'));
});
after(async () => {
  try { await fx?.stop(); } finally { if (out) fs.rmSync(out, {recursive: true, force: true}); }
});

test('the probe observes the live run read-only and records a passing probe.json', () => {
  const sha = 'a'.repeat(64), claim = '1'.repeat(32), commit = 'b'.repeat(40);
  const run = spawnSync(process.execPath, [path.join(__dirname, '..', 'tools', 'spectator_probe.cjs'),
    '--url', fx.url, '--out', out, '--session', fx.sessions.live, '--sibling-session', fx.sessions.complete,
    '--claim-id', claim, '--manifest-sha256', sha, '--source-commit', commit], {encoding: 'utf8', timeout: 120000});
  const probe = JSON.parse(fs.readFileSync(path.join(out, 'probe.json'), 'utf8'));
  assert.equal(run.status, 0, `${run.stdout}${run.stderr}\n${JSON.stringify(probe, null, 1)}`);
  assert.equal(probe.schema, PROBE_SCHEMA);
  assert.equal(probe.ok, true);
  assert.equal(probe.session, fx.sessions.live);
  assert.equal(probe.claim_id, claim);
  assert.equal(probe.manifest_sha256, sha);
  assert.equal(probe.source_commit, commit);
  assert.equal(probe.post_status_http, 403);
  assert.equal(probe.feed.drawn_pixels_verified, true);
  assert.equal(probe.session_matched, true);
  assert.equal(probe.sibling.sleep_source_status, 'other_run');
  assert.equal(probe.curator.sleep_consolidation.source_status, 'available');
  assert.deepEqual([probe.console_errors, probe.page_errors, probe.request_failed, probe.problems, probe.unexpected_http_errors],
    [[], [], [], [], []]);
  assert.ok(probe.response_count > 0);
  assert.ok(probe.runpick.some(o => o.value === fx.sessions.live && o.selected));
  for (const shot of ['watch.png', 'curator.png', 'diagnostics.png']) assert.ok(fs.statSync(path.join(out, shot)).size > 0, shot);
});

test('the probe fails honestly and still writes probe.json when the session does not match', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'spectator-probe-bad-'));
  try {
    const run = spawnSync(process.execPath, [path.join(__dirname, '..', 'tools', 'spectator_probe.cjs'),
      '--url', fx.url, '--out', dir, '--session', '0'.repeat(32)], {encoding: 'utf8', timeout: 120000});
    assert.equal(run.status, 1);
    const probe = JSON.parse(fs.readFileSync(path.join(dir, 'probe.json'), 'utf8'));
    assert.equal(probe.ok, false);
    assert.equal(probe.session_matched, false);
  } finally { fs.rmSync(dir, {recursive: true, force: true}); }
});
