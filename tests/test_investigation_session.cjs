// Supervised gateway and custodian controls with a real viewer that can be taken offline.
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const {setTimeout: delay} = require('node:timers/promises');
const {COMPUTER_PAUSE, COMPUTER_SOURCE, COMPUTER_STATUS, SPECTATOR_VIEW} = require('../web/app/contracts.js');
const S = require('./fixtures/spectator/support.cjs');

let fx, browser, page;
before(async () => {
  fx = await S.startFixture();
  browser = await S.launch();
  page = await S.open(browser, fx.url);
  await S.ready(page);
});
after(async () => {
  try { await browser?.close(); } finally { await fx?.stop(); }
});

const text = selector => S.text(page, selector);
const opened = () => S.visible(page, '#sheet');
const closed = () => S.until(page, () => document.getElementById('sheet').hidden);
const enterPause = async () => {
  await page.focus('#pause');
  await page.keyboard.press('Enter');
  await opened();
};

test('the real control strip reports custody, storage, a decoded PNG and the gateway policy', async () => {
  const session = fx.sessions.live;
  const status = await fx.get('/api/status');
  assert.equal(status.schema, COMPUTER_STATUS);
  assert.equal(status.session, session);
  assert.equal(status.latest_source.schema, COMPUTER_SOURCE);
  assert.equal(status.seq, 4);
  assert.equal(status.settled_through, status.seq);
  assert.deepEqual(status.actors, [{actor_id: 'actor-1', stage: 'active'}]);
  assert.deepEqual([status.last_operation.kind, status.last_operation.status, status.last_operation.seq],
    ['input', 'completed', status.seq]);
  for (const key of ['evicted_count', 'available_bytes', 'wal_bytes']) {
    assert.ok(Number.isSafeInteger(status.storage[key]) && status.storage[key] >= 0, key);
  }
  assert.ok(status.storage.available_bytes > 0);

  const summary = await fx.get(`/api/view/run/${session}/summary`);
  assert.equal(summary.schema, SPECTATOR_VIEW);
  assert.ok(summary.metrics.some(row => row.name === 'no_effect.count'));
  assert.ok(summary.metrics.some(row => row.name === 'host.stall_notices'));
  const html = await fetch(fx.url);
  assert.equal(html.headers.get('content-security-policy'), "default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'");
  const source = await fetch(`${fx.origin}/api/source/${status.latest_source.source_id}`);
  assert.equal(source.headers.get('content-type'), 'image/png');
  assert.equal(Buffer.from(await source.arrayBuffer()).subarray(0, 8).toString('hex'), '89504e470d0a1a0a');
  assert.equal(await page.$eval('#current-session-full', n => n.textContent), session);
  assert.match(await text('#control-freshness'), /^Last status received \S+;/);
  assert.match(await page.$eval('#statussub', n => n.textContent.replace(/\s+/g, ' ')), /actor-1 active.*last input completed.*seq 4 · settled through 4.*0 frames evicted/);
  assert.match(await page.$eval('#allowance-list', n => n.textContent), /Sequence4 · settled through 4Frames evicted0Free disk\d/);
  assert.equal(status.storage.finish_up_id, null);
  await page.click('.src-details > summary');
  await page.click('#allowances > summary');
  assert.match(await text('#allowance-list'), /Finish-up Unknown from storage/);
  await page.click('.src-details > summary');
  assert.deepEqual(await page.$eval('#frame', img => [img.complete, img.naturalWidth, img.naturalHeight, img.hidden]),
    [true, 640, 360, false]);
  assert.match(await page.$eval('#source-details', n => n.textContent), /Capture: 4\nSHA-256: [a-f\d]{64}/);
  assert.deepEqual(page.problems, []);
});

test('pointer hold opens Pause around 800 ms, and Escape or Keep running cancels without a POST', async () => {
  const button = await page.$('#pause');
  const box = await button.boundingBox();
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await delay(130);  // A real pointer press deliberately shorter than the hold threshold.
  await page.mouse.up();
  // Wait past the 800 ms hold threshold after release to prove the timer was cancelled.
  await delay(900);
  assert.equal(await page.$eval('#sheet', n => n.hidden), true);
  const started = performance.now();
  await page.mouse.down();
  await opened();
  const held = performance.now() - started;
  assert.ok(held >= 720 && held <= 1500, `sheet opened after ${Math.round(held)} ms`);
  await page.mouse.up();
  assert.match(await text('#sheetfacts'), /^Session aaaaaaaa…\. Decision \d+, \$0\.01 spent \(provider-reported\)/);
  await page.keyboard.press('Escape');
  await closed();
  assert.equal(await page.evaluate(() => document.activeElement?.id), 'pause');
  await enterPause();
  await page.click('#sheetcancel');
  await closed();
  const state = await fx.state();
  assert.equal(state.requests['POST /api/pause'] ?? 0, 0);
  assert.deepEqual([state.paused, state.reason, state.channel_stopped], [false, null, false]);
});

test('first load while the viewer is down keeps the control strip complete and reports viewer unavailable', async () => {
  page.expect503 = true;
  await fx.viewer('down');
  const downPage = await S.open(browser, fx.url, {expect503: true});
  try {
    await S.until(downPage, () => document.querySelector('#connection[data-state="ok"]')
      && document.querySelector('#frame:not([hidden])')?.naturalWidth === 640
      && /viewer unavailable/i.test(document.getElementById('viewer')?.textContent || ''));
    assert.equal(await downPage.$eval('#pause', b => b.disabled), false);
    assert.deepEqual(downPage.problems, []);
  } finally {
    await downPage.close();
    await fx.viewer('up');
  }
  await S.until(page, () => document.documentElement.dataset.watchStage === 'ok'
    && !document.querySelector('#app .banner.down'));
  page.expect503 = false;
});

test('a Pause that the control path rejects leaves the sheet open with an error and Pause available', async () => {
  page.expectPause503 = true;
  await fx.pauseMode('reject');
  try {
    await enterPause();
    assert.equal(await page.evaluate(() => document.activeElement?.name), 'why');
    await page.keyboard.press('ArrowDown');
    const refused = page.waitForResponse(r => r.url() === fx.origin + '/api/pause' && r.request().method() === 'POST');
    await page.keyboard.press('Enter');
    assert.equal((await refused).status(), 503);
    await S.visible(page, '#sheet-error');
    assert.equal(await page.$eval('#sheet', n => n.hidden), false);
    await page.click('#sheetcancel');
    await closed();
    assert.equal(await page.$eval('#pause', b => b.disabled), false);
    const state = await fx.state();
    assert.equal(state.paused, false);
    assert.equal(state.channel_stopped, false);
    assert.deepEqual(page.problems, []);
  } finally {
    await fx.pauseMode('normal');
    page.expectPause503 = false;
  }
});

test('stopping and restarting the viewer greys only interpretation while the custodian keeps serving', async () => {
  const summary = `${fx.origin}/api/view/run/${fx.sessions.live}/summary`;
  page.expect503 = true;
  await fx.viewer('down');
  try {
    assert.equal((await fetch(summary)).status, 503);
    await S.visible(page, '#app .banner.down');
    assert.match(await text('#viewer'), /viewer unavailable/i);
    assert.equal(await page.$eval('#app .interp', n => Number(getComputedStyle(n).opacity) < 1), true);
    assert.equal(await text('#connection'), 'Status received');
    const {seq} = await fx.advance(1);
    const status = await fx.get('/api/status');
    assert.equal(status.seq, seq);
    const png = await fetch(`${fx.origin}/api/source/${status.latest_source.source_id}`);
    assert.equal(png.status, 200);
    assert.equal(png.headers.get('content-type'), 'image/png');
    await S.until(page, capture => document.getElementById('source-details').textContent.includes(`Capture: ${capture}\n`) &&
      document.getElementById('frame').naturalWidth === 640, status.latest_source.capture_id);
    await enterPause();
    assert.match(await text('#sheetfacts'), /Pause permanently ends this run/);
    await page.click('#sheetcancel');
    await closed();
  } finally {
    await fx.viewer('up');
  }
  await S.until(page, () => document.documentElement.dataset.watchStage === 'ok' &&
    !document.querySelector('#app .banner.down'));
  page.expect503 = false;
  assert.equal((await fetch(summary)).status, 200);
  assert.equal(await page.$eval('#app .interp', n => getComputedStyle(n).opacity), '1');
  assert.deepEqual(page.problems, []);
});

test('keyboard-confirmed Pause sends the reason through the gateway to the arbiter and private native fence', async () => {
  const beforePauseCount = (await fx.state()).requests['POST /api/pause'] ?? 0;
  await enterPause();
  assert.equal(await page.evaluate(() => document.activeElement?.name), 'why');
  await page.keyboard.press('Enter');
  await S.visible(page, '#sheet-error');
  assert.equal((await fx.state()).requests['POST /api/pause'] ?? 0, beforePauseCount);
  // Leave the viewer offline during the actual stop.
  page.expect503 = true;
  await fx.viewer('down');
  const response = page.waitForResponse(r => r.url() === fx.origin + '/api/pause' && r.request().method() === 'POST');
  await page.focus('input[name="why"][value="loop"]');
  await page.keyboard.press('ArrowDown');
  assert.equal(await page.evaluate(() => document.querySelector('input[name="why"]:checked')?.value), 'fault');
  await page.keyboard.press('Enter');
  const paused = await response;
  assert.equal(paused.status(), 200);
  assert.deepEqual(await paused.json(), {schema: COMPUTER_PAUSE, session: fx.sessions.live, stop: {stop_requested: true}});
  await closed();
  assert.match(await text('#pause-result'), /Pause requested/);
  await S.waitFor(async () => (await fx.state()).channel_stopped, 'native receiver heard Pause');
  const state = await fx.state();
  assert.equal(state.requests['POST /api/pause'], beforePauseCount + 1);
  assert.deepEqual([state.paused, state.reason, state.channel_stopped], [true, 'fault', true]);
  const status = await fx.get('/api/status');
  assert.equal(status.stop.stop_requested, true);
  await S.until(page, () => document.getElementById('pause').disabled);
  assert.deepEqual(page.problems, []);
});

test('a partial input shows its delivered prefix on the control strip and fences input', async () => {
  // A real two-key input whose second key the target rejects over the native wire.
  const fresh = await S.startFixture();
  const p = await S.open(browser, fresh.url);
  try {
    await S.ready(p);
    assert.equal((await fresh.partialInput()).status, 'partial');
    const status = await fresh.get('/api/status');
    assert.deepEqual([status.last_operation.status, status.last_operation.delivery.delivered,
      status.last_operation.delivery.remaining, status.stop.stop_requested], ['partial', 1, 'refused', true]);
    await S.until(p, () => /last input partial/.test(document.getElementById('statussub').textContent));
    assert.match(await p.$eval('#statussub', n => n.textContent.replace(/\s+/g, ' ')),
      /last input partial · 1 of 2 actions delivered, rest refused/);
    assert.deepEqual(p.problems, []);
  } finally {
    await p.close();
    await fresh.stop();
  }
});

test('control status failing shows the error line and keeps Pause available', async () => {
  const fresh = await S.startFixture();
  const p = await S.open(browser, fresh.url);
  try {
    await S.ready(p);
    p.expectClosedCustodian = true;
    await fresh.custodianDown();
    await S.until(p, () => document.querySelector('#connection[data-state="error"]')
      && !document.getElementById('status-error').hidden);
    assert.equal(await p.$eval('#pause', b => b.disabled), false);
    await p.focus('#pause');
    await p.keyboard.press('Enter');
    await S.visible(p, '#sheet');
    assert.deepEqual(p.problems, []);
  } finally {
    await p.close();
    await fresh.stop();
  }
});
