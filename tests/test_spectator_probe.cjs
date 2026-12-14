// The read-only live spectator observer against the real fixture stack.
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const S = require('./fixtures/spectator/support.cjs');
const {PROBE_SCHEMA, openReadOnlyPage, inspectRenderedPoll} = require('../tools/spectator_probe.cjs');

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
  assert.equal(probe.resolved_session, fx.sessions.live);
  assert.equal(probe.claim_id, claim);
  assert.equal(probe.manifest_sha256, sha);
  assert.equal(probe.source_commit, commit);
  assert.equal(probe.post_status_http, 403);
  assert.deepEqual(probe.allowed_probe_403, {method: 'POST', pathname: '/api/status', status: 403});
  assert.equal(probe.feed.drawn_pixels_verified, true);
  assert.equal(probe.feed.pixels.compositing_verified, true);
  assert.equal(probe.feed.pixels.non_opaque_pixels, 0);
  assert.equal(probe.feed.pixels.transparent_source_pixels, 64);
  assert.equal(probe.feed.pixels.bleed_pixels, 0);
  assert.equal(probe.session_matched, true);
  assert.equal(probe.runpick_selected, fx.sessions.live);
  assert.equal(probe.working_state.intermediate_commits_without_bytes, 0);
  assert.deepEqual(probe.rendered_working_state, {
    dock_matches_api: true, snapshot_matches_api: true, commits_match_api: true,
    plan_items_checked: 2, parked_cuts_checked: 1, commits_checked: 2,
    aim_changed_checked: false, active_unchanged_cuts_changed_checked: true,
  });
  assert.deepEqual(probe.rendered_intents, {
    source: 'host_trace', matches_api: true, rows_checked: 4, intents_checked: 4,
    printed_deliveries_checked: 1, printed_counts_match_api: true,
    coverage_cards_checked: 1, coverage_matches_api: true,
  });
  assert.equal(probe.curator.sleep_consolidation.source_status, 'available');
  assert.equal(probe.curator.rendered_sleep.open, true);
  assert.deepEqual(probe.rendered_briefing_text, {matches_api: true, rows_checked: 2, fact_ids_checked: 1});
  assert.equal(probe.curator.rendered_hints_matches_api, true);
  assert.equal(probe.curator.rendered_poll_matches_api, true);
  assert.equal(probe.curator.rendered_sleep_matches_api, true);
  assert.equal(probe.sibling.sleep_source_status, 'other_run');
  assert.equal(probe.sibling.rendered_sleep_matches_api, true);
  assert.deepEqual(
    [probe.console_errors, probe.page_errors, probe.request_failed, probe.blocked_mutations, probe.problems, probe.unexpected_http_errors],
    [[], [], [], [], [], []],
  );
  assert.ok(probe.response_total > 0);
  assert.equal(probe.response_count, probe.response_total);
  assert.equal(probe.responses_retained + probe.responses_truncated, probe.response_total);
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

test('the probe rejects flag-shaped argument values before writing files', () => {
  const run = spawnSync(process.execPath, [path.join(__dirname, '..', 'tools', 'spectator_probe.cjs'),
    '--url', fx.url, '--out', '--session'], {encoding: 'utf8', timeout: 30000});
  assert.equal(run.status, 2);
  assert.match(run.stderr, /incomplete argument/i);
});

test('readOnlyGuard aborts unexpected same-origin mutations before transmission', async () => {
  const browser = await S.launch();
  const diagBox = {};
  try {
    const page = await openReadOnlyPage(browser, fx.url, diagBox);
    try {
      const outcome = await page.evaluate(async () => {
        try {
          await fetch('/api/pause', {method: 'POST', body: JSON.stringify({reason: 'other'})});
          return 'sent';
        } catch (err) {
          return String(err.name || err.message);
        }
      });
      assert.notEqual(outcome, 'sent');
      assert.ok(diagBox.diagnostics.blocked_mutations.some(m => m.method === 'POST' && m.pathname === '/api/pause'));
      assert.ok(diagBox.problems.some(p => p.includes('blocked mutation: POST /api/pause')));
      const state = await fx.state();
      assert.equal(state.paused, false);
    } finally { await page.close().catch(() => {}); }
  } finally { await browser.close().catch(() => {}); }
});


test('the rendered poll omits absent or unknown delivery and compares present endpoints exactly', async () => {
  const browser = await S.launch();
  try {
    const page = await browser.newPage();
    const schema = 'fixture-poll-schema';
    const poll = {status_schema: schema, poll_id: 19, decision: {disposition: 'defer'}, coverage_delivery: null};
    // Markup mirrors web/app/curator.js LatestPoll when coverage_delivery is null or 'unknown'.
    await page.setContent(`<details id="cur-wal"><summary>Latest poll</summary>
      <dl data-poll-id="19"><dt>Decision</dt><dd data-poll-decision="defer">Defer</dd></dl>
    </details>`);
    assert.equal(await inspectRenderedPoll(page, {status: poll}, schema), true);

    poll.coverage_delivery = 'unknown';
    assert.equal(await inspectRenderedPoll(page, {status: poll}, schema), true);

    poll.coverage_delivery = {operation_id: 'abc', confirmed_wall: 42};
    assert.equal(await inspectRenderedPoll(page, {status: poll}, schema), false);
    await page.$eval('[data-poll-id]', row => {
      row.insertAdjacentHTML('beforeend', '<dt>Coverage endpoint</dt><dd data-poll-endpoint="abc">abc</dd>'
        + '<dt>Confirmation</dt><dd data-coverage-milestone="confirmed_wall" data-wall="42">42</dd>');
    });
    assert.equal(await inspectRenderedPoll(page, {status: poll}, schema), true);
    poll.coverage_delivery.operation_id = 'different';
    assert.equal(await inspectRenderedPoll(page, {status: poll}, schema), false);
  } finally { await browser.close(); }
});
