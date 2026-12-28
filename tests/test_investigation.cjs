// Live evaluation, bounded history, and the viewer's run and polling lifecycle.
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const {SPECTATOR_VIEW} = require('../web/app/contracts.js');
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

const scrub = seq => page.evaluate(async n => (await import('/app/data.js')).setCursorSeq(n), seq);
const count = async key => (await fx.state()).requests[key] ?? 0;
const path = (run, route) => `GET /api/view/run/${fx.sessions[run]}/${route}`;
const windowState = () => page.evaluate(async () => {
  const {store} = await import('/app/data.js');
  return {first: store.steps[0]?.seq, last: store.steps.at(-1)?.seq, count: store.steps.length,
    cursor: store.cursor, extent: store.stepsExtent, amendments: store.amendedThrough};
});
const at = seq => S.until(page, async n => (await import('/app/data.js')).cursorStep()?.seq === n, seq);

test('Watch follows newly persisted operations with incremental step and continuity reads', async () => {
  const before = await windowState();
  const prior = await count(path('live', `steps?after=${before.last}&limit=500`));
  const {seq} = await fx.advance(4);
  await S.until(page, n => document.querySelector('#tl')?.getAttribute('aria-valuetext') === `Step ${n}, live`, seq);
  await S.until(page, n => [...document.querySelectorAll('#story .step .cardmain')].some(b => Number(b.dataset.jump) === n), seq);
  assert.ok(await count(path('live', `steps?after=${before.last}&limit=500`)) > prior);
  assert.ok((await fx.get('/api/status')).settled_through >= seq);
  const current = await fx.get(`/api/view/run/${fx.sessions.live}/steps?after=${seq - 1}`);
  assert.equal(current.schema, SPECTATOR_VIEW);
  assert.ok(Object.hasOwn(current.items[0], 'game_time_label'));
  assert.deepEqual(await page.$$eval('.tlmarks > g', g => g.map(n => n.getAttribute('class'))),
    ['lane-bg', 'mark-actor', 'mark-context', 'mark-memory', 'mark-alert']);
  assert.equal(await page.$$eval('.mark-actor rect', n => n.length), 1);
  assert.ok(await page.$('.mark-context line.covered'));
  assert.ok(await page.$('.mark-memory line.brief'));
  const ids = await page.$$eval('#story .card', entries => entries.map(n => n.dataset.entry));
  assert.equal(ids.length, new Set(ids).size);
  assert.match(await S.text(page, '#playinfo'), /\(live\)/);
});

test('a live eviction arrives on the amendment cursor and replaces a retained historical frame', async () => {
  await scrub(2);
  await at(2);
  await S.until(page, () => /^step 2\b/.test(document.querySelector('#feed-meta')?.textContent || ''));
  const {amendments} = await windowState();
  assert.equal((await fx.amendEviction(2)).changed, 2);  // Steps 2 and 3 share the same capture.
  // A visibility refresh starts the normal viewer poll without waiting for its timer.
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await S.visible(page, '#feed-unavailable[data-availability="evicted"]');
  assert.equal(await S.text(page, '#feed-unavailable'), 'Frame evicted');
  await page.click('#feed-forward');
  await at(3);
  await S.until(page, () => document.querySelector('#feed-evicted')?.textContent.includes("step 3's pixels"));
  assert.ok(await count(path('live', `frame-amendments?after=${amendments}&limit=500`)) > 0);
  assert.ok((await windowState()).amendments > amendments);
  assert.equal(await page.$eval('#frame', n => n.naturalWidth), 640);
  await page.click('#backlive');
});

test('a delayed live jump catches up to evictions committed after its page was read', async () => {
  await S.until(page, async () => !(await import('/app/data.js')).pollState().inFlight);
  const start = await windowState();
  await page.evaluate(() => {
    const original = Response.prototype.json;
    window.restoreViewerBody = () => { Response.prototype.json = original; };
    window.releaseViewerBody = {};
    Response.prototype.json = async function () {
      const data = await original.call(this);
      const url = new URL(this.url, location.origin);
      const gate = url.pathname.endsWith('/summary') ? 'poll'
        : url.pathname.endsWith('/steps') && url.searchParams.has('source') ? 'jump' : null;
      if (gate && !window.releaseViewerBody[gate]) {
        await new Promise(resolve => { window.releaseViewerBody[gate] = resolve; });
      }
      return data;
    };
    document.dispatchEvent(new Event('visibilitychange'));
  });
  try {
    await S.until(page, () => !!window.releaseViewerBody.poll);
    const {seq} = await fx.advance(2);
    const source = (await fx.get('/api/status')).latest_source.source_id;
    await S.waitFor(async () => {
      const data = await fx.view('live', `steps?after=${start.last}&limit=10`);
      return data.items.some(step => step.seq === seq && step.frame_availability === 'retained');
    }, 'viewer evaluated the new jump target');
    await page.evaluate(async id => {
      const data = await import('/app/data.js');
      void data.stepOfSource(id).then(step => {
        if (step) data.setCursorSeq(step.seq);
        window.jumpResult = step;
      });
    }, source);
    await S.until(page, () => !!window.releaseViewerBody.jump);
    const eviction = await fx.amendEviction(seq);
    assert.equal(eviction.changed, 1);
    await page.evaluate(() => window.releaseViewerBody.poll());
    await S.waitFor(async () => (await windowState()).amendments === eviction.amended_through, 'poll applies eviction before the delayed jump');
    const amended = path('live', `frame-amendments?after=${start.amendments}&limit=500`);
    const beforeRelease = await count(amended);
    await page.evaluate(() => window.releaseViewerBody.jump());
    await S.until(page, () => window.jumpResult?.frame_availability === 'evicted');
    await at(seq);
    await S.visible(page, '#feed-unavailable[data-availability="evicted"]');
    assert.equal(await count(amended), beforeRelease + 1);
  } finally {
    await page.evaluate(() => {
      window.restoreViewerBody();
      Object.values(window.releaseViewerBody).forEach(resolve => resolve());
    });
  }
});

test('long recorded history pages both ways and an obsolete jump cannot replace a newer window', async () => {
  await S.pick(page, fx, 'scale');
  await S.waitFor(async () => (await windowState()).last === 9000, 'latest page of the scale run');
  const initial = await windowState();
  assert.deepEqual(initial.extent, {first: 1, last: 9000, total: 9000});
  assert.ok(initial.first > 1 && initial.count <= 2000);
  assert.ok(await count(path('scale', 'steps?before=9001&limit=500')) > 0);
  assert.equal(await count(path('scale', 'steps?after=0&limit=500')), 0);

  // Wait on the real JSON response for one navigation. Its bytes come from the gateway.
  await page.evaluate(() => {
    const original = Response.prototype.json;
    Response.prototype.json = async function () {
      const value = await original.call(this);
      if (new URL(this.url, location.origin).searchParams.get('after') === '3949' && value.total === 9000) {
        await new Promise(resolve => { window.releaseStepPage = resolve; });
        Response.prototype.json = original;
        window.releasedStepPage = true;
      }
      return value;
    };
  });
  await scrub(4200);
  await S.until(page, () => typeof window.releaseStepPage === 'function');
  await scrub(6500);
  await at(6500);
  const chosen = await windowState();
  await page.evaluate(() => window.releaseStepPage());
  await S.until(page, () => window.releasedStepPage);
  assert.deepEqual(await windowState(), chosen);

  await scrub(chosen.first);
  await at(chosen.first);
  await page.click('#feed-back');
  await at(chosen.first - 1);
  assert.ok(await count(path('scale', `steps?before=${chosen.first}&limit=500`)) > 0);
  const left = await windowState();
  await scrub(left.last);
  await at(left.last);
  await page.click('#feed-forward');
  await at(left.last + 1);
  assert.ok(await count(path('scale', `steps?after=${left.last}&limit=500`)) > 0);
  assert.ok((await windowState()).count <= 2000);

  await scrub(4200);
  await at(4200);
  await S.visible(page, '#feed-unavailable[data-availability="evicted"]');
  assert.match(await S.text(page, '#tl-position'), /of 9,000$/);
  const amendments = await fx.view('scale', 'frame-amendments?after=0&limit=500');
  assert.equal(amendments.schema, SPECTATOR_VIEW);
  assert.deepEqual(amendments.items.map(r => [r.seq, r.frame_availability]), [[2, 'evicted'], [4200, 'evicted'], [8999, 'evicted']]);
  assert.equal(Object.keys((await fx.state()).requests).filter(r => r === path('scale', `frame/${fx.sessions.scale}-4200`)).length, 0);
});

test('an unfinished store is labelled and stops polling, then the live run seals and stops polling', async () => {
  await S.pick(page, fx, 'unfinished');
  assert.match(await page.$eval('#runpick option:checked', o => o.textContent), /unfinished/i);
  assert.equal((await fx.view('unfinished', 'summary')).live, false);
  await S.until(page, async () => {
    const d = await import('/app/data.js');
    return d.store.feedFinalized === 'live' && !d.pollState().inFlight;
  });
  assert.doesNotMatch(await S.text(page, '.stagepill'), /\bLIVE\b/);
  assert.equal(await page.$('#backlive'), null);
  const staleSummary = path('unfinished', 'summary');
  const staleReads = await count(staleSummary);
  const heartbeats = await count('GET /api/status');
  await S.waitFor(async () => await count('GET /api/status') >= heartbeats + 3, 'three control polls');
  assert.equal(await count(staleSummary), staleReads);

  await S.pick(page, fx, 'live');
  await S.until(page, async () => {
    const d = await import('/app/data.js');
    return d.store.summary?.live && d.store.steps.at(-1)?.seq === d.store.summary.latest_step_seq && !d.pollState().inFlight;
  });
  const feed = path('live', 'feed?after=0&limit=500');
  const beforeFinal = await count(feed);
  page.expectClosedCustodian = true;
  assert.deepEqual(await fx.finalize(), {state: 'final'});
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await S.until(page, async () => {
    const d = await import('/app/data.js');
    return d.store.summary?.state === 'final' && d.store.feedFinalized === 'final' && !d.pollState().inFlight;
  });
  assert.equal(await count(feed), beforeFinal + 1);
  const liveSummary = path('live', 'summary');
  const sealedReads = await count(liveSummary);
  const statuses = await count('GET /api/status');
  await S.waitFor(async () => await count('GET /api/status') >= statuses + 3, 'control still polls after clean stop');
  assert.equal(await count(liveSummary), sealedReads);
  assert.equal(await count(feed), beforeFinal + 1);
  assert.equal((await fetch(fx.origin + '/api/status')).status, 503);
  assert.equal((await fx.view('live', 'summary')).custodian_receipt.outcome, 'orderly_stop');
  assert.deepEqual(page.problems, []);
});

test('visibilitychange bursts never start a second poll chain on a live run', async () => {
  const fresh = await S.startFixture();
  const p = await S.open(browser, fresh.url);
  try {
    await S.ready(p);
    const key = `GET /api/view/run/${fresh.sessions.live}/summary`;
    const reads = async () => (await fresh.state()).requests[key] ?? 0;
    await p.evaluate(async () => {
      Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => 'visible'});
      for (let i = 0; i < 8; i++) {
        document.dispatchEvent(new Event('visibilitychange'));
        await new Promise(r => setTimeout(r, 30));
      }
    });
    const before = await reads();
    await new Promise(r => setTimeout(r, 4200));
    const delta = await reads() - before;
    // One 2 s poll chain produces 1-3 requests over 4.2 s; duplicated chains would multiply this.
    assert.ok(delta >= 1 && delta <= 3, `unexpected summary poll count ${delta}`);
    assert.equal(await p.evaluate(async () => typeof (await import('/app/data.js')).pollState().inFlight), 'boolean');
    assert.deepEqual(p.problems, []);
  } finally {
    await p.close();
    await fresh.stop();
  }
});
