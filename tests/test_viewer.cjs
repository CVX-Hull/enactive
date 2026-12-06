// Spectator page: the four run tabs and the All runs workspace render in light, dark, narrow and phone widths without
// console errors, failed requests or horizontal overflow, and each does its job. Browser behavior against the fixture
// server only: no game, no provider, and no claim about the real viewer's data.
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const contracts = require('../web/app/contracts.js');
const S = require('./fixtures/spectator/support.cjs');

const ROUTES = ['#watch', '#memory', '#memory?version=v2', '#memory/articles', '#memory/facts', '#memory/usage?version=v0', '#curator', '#curator?csess=session-h-002-1',
  '#diagnostics', '#diagnostics/metrics', '#diagnostics/readers', '#diagnostics/calls', '#diagnostics/requests',
  '#runs/lineage', '#runs/compare', '#runs/explore', '#runs/changes', '#runs/failures', '#runs/archive', '#runs/archive/containers'];
const CONFIGS = [['light', 1440, 'light', false], ['dark', 1440, 'dark', false], ['narrow', 900, 'light', false], ['phone', 390, 'light', true]];
let fx, browser;
before(async () => { fx = await S.startFixture(); browser = await S.launch(); });
after(async () => { if (browser) await browser.close(); if (fx) fx.stop(); });

const openPage = (url, options) => S.open(browser, url, options);

const go = async (page, hash) => { await page.evaluate(h => { location.hash = h; }, hash); await S.settle(page, 100); };
const text = (page, selector) => page.$eval(selector, node => node.innerText);
const click = (page, selector) => page.$eval(selector, node => node.click());
const flat = (page, selector) => page.$eval(selector, node => node.innerText.replace(/\s+/g, ' ').trim());
/** Put the shared playhead on a recorded step, as a click on the timeline would. */
const scrub = (page, seq) => page.evaluate(async s => { const {setCursorSeq} = await import('/app/data.js'); setCursorSeq(s); }, seq);

for (const [name, width, scheme, mobile] of CONFIGS) {
  test(`every view renders cleanly: ${name} (${width}px)`, {timeout: 240000}, async () => {
    const page = await openPage(`${fx.url}#watch`, {width, height: name === 'narrow' ? 760 : mobile ? 800 : 900, scheme, mobile});
    try {
      await S.ready(page);
      for (const route of ROUTES) {
        await go(page, route);
        await S.settle(page, 900);
        if (route === '#memory/usage?version=v0') {
          assert.equal(await page.$eval('#kb-view-usage', b => b.getAttribute('aria-pressed')), 'true');
          assert.match(await flat(page, '#versions [aria-current="true"]'), /^v0 Published only/);
          await page.select('[data-reader-actor]', 'actor-1');
          await S.until(page, () => document.querySelectorAll('[data-call="player_source"]').length === 2);
          await page.$$eval('.knowledge-reader details', rows => rows.forEach(d => { d.open = true; }));
          assert.match(await flat(page, '.knowledge-reader'), /Explicit history read · history id · version v6 · 1 record · ok/);
          assert.match(await flat(page, '.knowledge-reader'), /Replaces passage-before \(changed · premise uncertain\)/);
          assert.deepEqual(await page.$$eval('[data-source-read] .quiet', tags => tags.map(t => t.textContent)), ['non-clickable', 'clickable']);
          await S.until(page, () => document.querySelector('[data-carried-working-state]'));
          assert.equal(await page.$('.handoff-detail pre'), null);
          assert.match(await flat(page, '.knowledge-reader'), /135 calls not shown/);
          assert.doesNotMatch(await flat(page, '.knowledge-reader'), /calls_omitted/);
          assert.ok(await page.$eval('#kb-usage', el => {
            const width = el.clientWidth;
            return width >= el.closest('.browser').clientWidth - 30 &&
              [...el.children].every(p => Math.abs(p.getBoundingClientRect().width - width) < 2);
          }), 'usage panels span the reader width');
        }
        if (route === '#curator') {
          assert.equal(await page.$eval('#cur-wal', node => node.open), false);
          assert.match(await flat(page, '#cur-runner'), /Rate breaker closed · 0 failures Hygiene idle · 2 windows pending Drain none requested/);
        }
        if (route === '#diagnostics/requests') {
          await S.until(page, () => document.querySelector('.working-state-diagnostics [data-board-event="working-state-reflection-diagnostic"]'));
          assert.match(await flat(page, '.working-state-diagnostics'), /1 applied · 1 discarded · 1 skipped.*1 node changed.*wire_shape/);
          assert.match(await flat(page, '#kpi-spend'), /Player \+ reflection subtotal.*0 player · 1 reflection/);
          assert.match(await flat(page, '#top-costliest thead'), /Purpose/);
          assert.match(await flat(page, '#top-costliest tbody'), /reflection-50 reflection —/);
        }
        const body = await page.$eval('#app', node => node.innerText);
        const panels = await page.$$eval('#app .panel', nodes => nodes.length);
        assert.ok(panels > 0, `${route} rendered no panels`);
        assert.doesNotMatch(body, /undefined|NaN|\[object|Loading/, `${route} shows a broken value: ${body.match(/.{0,30}(undefined|NaN|\[object|Loading).{0,30}/)}`);
        assert.doesNotMatch(body, /not yet measured|arrives in|\bbelief\b|\bstaleness\b|\{"/i, `${route} shows a placeholder or raw JSON`);
        assert.equal(await S.overflow(page), 0, `${route} scrolls horizontally at ${width}px`);
        assert.equal(await page.$('.curator-records'), null, 'unconfigured curator sources remain hidden');
        assert.deepEqual(page.problems, [], `${route} had problems`);
        await S.shot(page, `${route.replace(/[#/?=]/g, '_')}-${name}`);
      }
      const active = await page.$eval('html', el => getComputedStyle(el).colorScheme);
      assert.match(active, scheme === 'dark' ? /dark/ : /light/);
    } finally { await page.close(); }
  });
}

for (const width of [1440, 1160]) {
  test(`the navigation is four run tabs, and the Mission Control bar is one slim row: ${width}px`, {timeout: 45000}, async () => {
    const page = await openPage(fx.url, {width, height: 860});
    try {
      await S.ready(page);
      assert.deepEqual(await page.$$eval('nav.jobs a', links => links.map(a => a.textContent)), ['Watch', 'Memory', 'Curator', 'Diagnostics']);
      assert.equal(await page.$eval('nav.jobs a[aria-current="page"]', a => a.dataset.nav), 'watch', 'Watch is the default');
      await S.until(page, () => document.documentElement.dataset.watchStage === 'ok' && document.getElementById('pill-curator') && document.querySelector('#pill-curator .num'));
      const bar = await page.evaluate(() => {
        const header = document.querySelector('header.ctl'), tops = ['#runpick', '#all-runs-btn', '#pill-spend', '#pill-context', '#pill-curator', '#viewer', '#pause', '#statusline']
          .map(s => document.querySelector(s).getBoundingClientRect());
        return {height: header.offsetHeight, rows: new Set(tops.map(r => Math.round(r.top + r.height / 2) >> 3)).size,
          clipped: [...document.querySelectorAll('#viewer-facts > *')].some(n => n.getBoundingClientRect().right > document.getElementById('viewer-facts').getBoundingClientRect().right + 1)};
      });
      assert.ok(bar.height <= 60, `one row: ${bar.height} px`);
      assert.ok(bar.rows <= 2, 'every item sits on one line');
      assert.equal(bar.clipped, false, 'no pill is cut off');
      assert.equal(await page.$eval('#runpick', s => getComputedStyle(s).whiteSpace), 'nowrap');
      assert.deepEqual(await page.$$eval('#runpick optgroup', g => g.map(x => x.label)), ['Lineage reflection-aid', 'Lineage ceiling-line']);
      assert.match(await page.$eval('#pill-spend', n => n.title), /^Loop spend \$\d\.\d\d \(partial\)\. Player \+ reflection \$\d\.\d\d of a \$5\.00 limit\. Player \+ reflection: \$\d\.\d\d · Curator ingestion: \$0\.98 · Interleaved hygiene: \$0\.25$/);
      assert.match(await flat(page, '#pill-context'), /^35\.0k tok 5 cuts WAIT \d+s$/);
      assert.equal(await page.$eval('#wait-badge', n => getComputedStyle(n).animationName), 'pulse', 'a held wait pulses');
      assert.equal(await flat(page, '#pill-curator').then(t => t.replace(/^Head /, '')), 'v6 lag 20');
      assert.match(await page.$eval('#pill-curator', a => a.getAttribute('href')), /^#memory\?run=[0-9a-f]+&version=v6$/);
      assert.match(await flat(page, '#viewer'), /^ok · eval #\d+\/\d+$/);
      // The bar follows the playhead: the latest prompt while live, the run's median in history and while the view is held.
      const prompt = words => S.until(page, w => document.getElementById('pill-context').innerText.replace(/\s+/g, ' ').startsWith(w), words);
      await page.click('#feed-hold'); await prompt('32.8k tok p50 · 5 cuts');
      await page.click('#feed-hold'); await prompt('35.0k tok 5 cuts');
      await click(page, '#feed-back'); await prompt('32.8k tok p50 · 5 cuts');
      await page.click('#backlive'); await prompt('35.0k tok 5 cuts');
      await page.click('[data-nav="memory"]'); await prompt('35.0k tok 5 cuts');
      for (const [tab, name] of [['memory', 'Memory'], ['curator', 'Curator'], ['diagnostics', 'Diagnostics'], ['watch', 'Watch']]) {
        await page.click(`[data-nav="${tab}"]`);
        await S.until(page, n => document.querySelector('#app section[data-view]')?.getAttribute('aria-label') === n, name);
      }
      // All runs is the workspace above any run: its button is the current page there, and no tab is.
      await click(page, '#all-runs-btn');   // the DOM click cannot land on an element a re-render or the sticky bar is moving
      await S.until(page, () => location.hash === '#runs/lineage' && document.getElementById('all-runs-btn').getAttribute('aria-current') === 'page' && !document.querySelector('nav.jobs a[aria-current="page"]'), null, 15000);   // two roots update the same hash change
      assert.equal(await page.$('nav.jobs a[aria-current="page"]'), null);
      assert.deepEqual(page.problems, []);
    } finally { await page.close(); }
  });
}

test('deep links: step, entry, version, curator session and the older #memory/<version>', {timeout: 45000}, async () => {
  const page = await openPage(`${fx.url}#watch?step=90`, {width: 1440});
  try {
    await S.until(page, () => /STEP #90 · HISTORY/.test(document.querySelector('.stagepill')?.textContent || ''), null, 15000);
    await go(page, `#watch?run=ceil09&step=40&entry=3950`);
    await S.until(page, () => document.getElementById('inspector') === null && /STEP #40/.test(document.querySelector('.stagepill').textContent));
    await go(page, '#watch?step=12&entry=1200');
    await S.until(page, () => /Step 12/.test(document.querySelector('#inspector h2')?.textContent || ''));
    await page.keyboard.press('Escape');
    await go(page, '#memory/v2');
    await S.until(page, () => document.querySelector('#versions [aria-current="true"] b')?.textContent === 'v2');
    await go(page, '#memory?version=v6');
    await S.until(page, () => document.querySelector('#versions [aria-current="true"] b')?.textContent === 'v6');
    await go(page, '#curator?csess=session-w-001-1-40');
    await S.until(page, () => /w-001-1-40/.test(document.querySelector('#cur-session-drawer h2')?.textContent || ''));
    await go(page, `#diagnostics?run=aidA1`);
    await S.until(page, session => document.getElementById('runpick').value === session, S.SESSIONS.aidA1);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('Pause is calm until a Pause condition is met; the badge beside Pause opens the conditions; the button never changes', {timeout: 30000}, async () => {
  const page = await openPage(`${fx.url}#watch`, {width: 1440});
  try {
    await S.ready(page);
    const look = () => page.$eval('#pause', b => [getComputedStyle(b).backgroundColor, b.disabled, b.firstChild.textContent]);
    const calm = await look();
    assert.equal(calm[0], 'rgba(0, 0, 0, 0)');
    assert.equal(await page.$('#pausealert'), null);
    await page.setRequestInterception(true);
    page.on('request', async request => {
      if (!/\/summary$/.test(new URL(request.url()).pathname)) return request.continue();
      const body = await (await fetch(request.url())).json();
      body.pause.conditions[0].met = true; body.pause.met = [body.pause.conditions[0].name]; body.pause.answer = 'yes';
      request.respond({status: 200, contentType: 'application/json', body: JSON.stringify(body)});
    });
    await S.until(page, () => document.documentElement.dataset.pauseAlert === 'yes' && document.getElementById('pausealert'));
    assert.ok(await page.$eval('#pausealert', n => !!n.closest('.ctl-right') && n.closest('header.ctl') === document.getElementById('pause').closest('header.ctl')), 'beside Pause in the bar');
    assert.ok(await page.$eval('header.ctl', h => h.offsetHeight) <= 60);
    const alert = await look();
    assert.notEqual(alert[0], calm[0]);
    assert.deepEqual(alert.slice(1), calm.slice(1));
    await click(page, '#pausealert');
    await S.until(page, () => location.hash === '#diagnostics/pause' && document.querySelectorAll('#conds li').length === 5);
    assert.match(await text(page, '#pauseanswer'), /^Yes: /);
    assert.equal(await page.$eval('[data-view="diagnostics"] > *', n => n.classList.contains('pausebox')), true, 'Pause conditions come first');
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('Continuity feed: steps, joined cut and briefing, the #1037 badge, coverage waits, deliveries, working state and reads', {timeout: 45000}, async () => {
  const page = await openPage(`${fx.url}#watch`, {width: 1440});
  try {
    await S.ready(page);
    const top = await text(page, '#story .card');
    assert.match(top, /look around before moving on\./);
    assert.match(top, /player claim/);
    assert.match(top, /#\d+ · \d+ ms · endpoint-a · \$0\.01\d\d/);
    assert.ok((await text(page, '#story')).includes('<img src=x onerror=window.storyExecuted=true>'), 'a hostile intent is text');
    assert.equal(await page.evaluate(() => window.storyExecuted), undefined);
    assert.deepEqual(await page.$$eval('.storyhead .seg button', b => b.map(x => x.id)), ['story-all', 'story-cuts', 'story-memory', 'story-working-state', 'story-alerts']);
    // Cuts & Waits: five applied cuts, each with its joined briefing where one was recorded, and two edge-computed waits.
    await page.click('#story-cuts');
    await S.until(page, () => document.querySelectorAll('#story .card').length === 7);
    assert.match(await flat(page, '#story-count'), /^7 shown$/);
    assert.equal(await page.$$eval('#story [data-kind="coverage_wait"]', n => n.length), 2);
    const rescue = await flat(page, '#story [data-kind="context_cut"].uncovered');
    assert.match(rescue, /Context cut · rescue · v2 61\.4k → 24\.8k tokens \(−36\.6k\) 6 uncovered turns · #1037 20 turns cut/);
    assert.match(rescue, /Post-cut briefing 2\.5k tok · 4 sources/);
    assert.equal(await page.$$eval('#story .card .uncovered', n => n.length), 1, 'only the uncovered cut carries the #1037 badge');
    assert.match(await flat(page, '#story [data-kind="context_cut"]:not(.uncovered)'), /Context cut · best effort · v6/);
    assert.match(await flat(page, '[data-kind="context_cut"][data-entry="11950"]'), /No briefing joined to this cut/);
    const open = await flat(page, '#story [data-kind="coverage_wait"].active');
    assert.match(open, /Coverage wait · uncovered \d+ requests held · \d+ s · peak 63\.2k tok WAITING Open at the end of the trace: a restore may resume it\./);
    assert.match(await flat(page, '#story [data-kind="coverage_wait"]:not(.active)'), /3 requests held · \d+ s · peak 63\.2k tok closed by cut/);
    assert.equal(await page.$('[data-entry="11950"] [data-briefing]'), null);
    // A cut's briefing expands in place, including the text of its specific delivery.
    await page.click('[data-entry="7950"] [data-briefing]');
    await S.until(page, () => document.querySelector('#briefing-7950')?.innerText.includes('Check the covered stream'));
    assert.equal(await page.$eval('[data-entry="7950"] [data-briefing]', b => b.getAttribute('aria-expanded')), 'true');
    assert.match(await flat(page, '#briefing-7950'), /Post-cut briefing · v2 Delivered lead: Finding water: Check the covered stream beside the east wall\. Delivered index/);
    await page.click('[data-entry="7950"] [data-briefing]');
    assert.equal(await page.$('#briefing-7950'), null);
    await page.click('[data-entry="15950"] [data-briefing]');
    await S.until(page, () => document.querySelector('#briefing-15950')?.innerText.includes('contains no leads or index entries'));
    // Memory: every delivery kind, each badged as itself; the version opens in Memory.
    await page.click('#story-memory');
    await S.until(page, () => document.querySelectorAll('#story .card').length === 10);
    assert.deepEqual(await page.$$eval('#story .card .dkind', n => [...new Set(n.map(x => x.textContent))].sort()),
      ['Adopted (empty-suppressed)', 'Live delta', 'Opening briefing', 'Post-cut briefing', 'Refused', 'Undelivered']);
    assert.match(await flat(page, '[data-entry="16960"]'), /Live delta v6 after v5 2 state changes · 1 flag changes · 2 added facts · 1 claim updates 2 state changes 1 flag changes 2 added facts 1 claim updates/i);
    await page.$eval('[data-entry="5960"] a[data-version="v2"]', a => a.click());
    await S.until(page, () => /^#memory\?run=[0-9a-f]+&version=v2$/.test(location.hash) && document.querySelector('#versions [aria-current="true"] b')?.textContent === 'v2');
    await page.click('[data-nav="watch"]');
    await S.until(page, () => document.querySelector('#story .card'));
    // Working State & Reads includes lifecycle metadata, knowledge and source reads, and the handoff.
    await page.click('#story-working-state');
    await S.until(page, () => document.querySelectorAll('#story [data-kind="working_state"]').length === 11);
    const continuity = await flat(page, '#story');
    assert.match(continuity, /Board commit · cut version 4 · 2 active · 3 cuts · 0 tombstones/);
    assert.match(continuity, /Reflection · skipped budget · cut pending/);
    assert.match(continuity, /Reflection rejection wire_shape/);
    assert.match(continuity, /Board sealed at handoff SHA-256/);
    const source = await flat(page, '#story [data-entry="3010"]');
    assert.match(source, /Look at the earlier frame again\. player claim source re-read player saw as s01 non-clickable/);
    assert.equal(await page.$('#story [data-entry="3010"] a[href*="frame"]'), null, 'the alias the player saw is no link');
    assert.ok(await page.$('#story [data-kind="finding"].handoff'), 'the handoff is in continuity');
    // Alerts: findings, a failed call and the refused and undelivered deliveries; a handoff is not one.
    await page.click('#story-alerts');
    await S.until(page, () => [...document.querySelectorAll('#story .card')].some(c => c.dataset.kind === 'step'));
    assert.equal(await page.$$eval('#story .card.bad .state.alert', n => n.length), 1, 'a failed call is an alert');
    assert.equal(await page.$('#story .card.handoff'), null);
    await page.click('#story-all');
    await page.type('#story-search', 'Read the sign');
    await S.until(page, () => document.querySelectorAll('#story .card').length === 1);
    assert.match(await text(page, '#story-count'), /1 found/);
    await page.$eval('#story-search', n => { n.value = ''; n.dispatchEvent(new Event('input', {bubbles: true})); });
    await S.until(page, () => document.querySelectorAll('#story .card').length > 20);
    await page.click('[data-entry="19950"] .cardmain');
    await S.until(page, () => /STEP #200 · HISTORY/.test(document.querySelector('.stagepill').textContent));
    assert.equal(await page.$eval('#story .card[aria-current="true"] .cardmain', b => b.dataset.jump), '200');
    const before = await page.$$eval('#story .card', n => n.length);
    await page.$eval('#story li.more:last-of-type button', b => b.click());
    await S.until(page, n => document.querySelectorAll('#story .card').length > n, before);
    await page.click('#backlive');
    await S.until(page, () => /LIVE/.test(document.querySelector('.stagepill').textContent));
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('the timeline has four lanes, and an alert is the same thing on the timeline and in the story', {timeout: 30000}, async () => {
  const page = await openPage(`${fx.url}#watch`, {width: 1440});
  try {
    await S.ready(page);
    await S.until(page, () => document.querySelectorAll('.mark-memory line.brief').length === 7);
    assert.deepEqual(await page.$$eval('.tlmarks > g', g => g.map(x => x.getAttribute('class'))), ['lane-bg', 'mark-actor', 'mark-context', 'mark-memory', 'mark-alert']);
    assert.equal(await page.$$eval('.mark-actor rect', n => n.length), 2, 'two actors');
    assert.equal(await page.$$eval('.mark-actor line.handoff', n => n.length), 1, 'one handoff divider');
    assert.deepEqual(await page.$$eval('.tlactors span', n => n.map(x => x.textContent)), ['001', '002']);
    assert.deepEqual(await page.$$eval('.mark-context line', n => n.map(x => x.getAttribute('class'))), ['covered', 'covered', 'covered', 'covered', 'uncovered']);
    assert.deepEqual(await page.$$eval('.mark-context rect.wait', n => n.map(x => x.classList.contains('active'))), [false, true]);
    assert.equal(await page.$$eval('.mark-memory line.quiet', n => n.length), 1, 'the empty-suppressed delivery is muted');
    assert.equal(await page.$$eval('.mark-memory line.dot', n => n.length), 3, 'source and knowledge reads are dots');
    assert.match(await flat(page, '#tl-legend'), /^Actors 2 Cuts 5 \(1 uncovered\) Waits 2 Memory 8 Reads 3 Alerts \d+$/);
    const shared = await page.evaluate(async () => {
      const {isAlertEntry} = await import('/app/continuity.js');
      const {store} = await import('/app/data.js');
      const found = store.feed.filter(isAlertEntry);
      return {total: found.length, failed: found.filter(e => e.entry_kind === 'step').map(e => e.seq),
        judged: [['step', 'error'], ['step', 'refused'], ['step', 'ok'], ['finding', null, 'stall'], ['finding', null, 'handoff'], ['context_cut'],
          ['knowledge_delivery', null, null, 'refused'], ['knowledge_delivery', null, null, 'update']]
          .map(([entry_kind, status, finding_kind, delivery_kind]) => isAlertEntry({entry_kind, status, finding_kind, delivery_kind}))};
    });
    assert.deepEqual(shared.failed, [12]);
    assert.deepEqual(shared.judged, [true, true, false, true, false, false, true, false]);
    const lane = await page.$$eval('.mark-alert line', n => n.length);
    assert.equal(lane, shared.total + 1, 'every alert of the story, and the spend reserve');
    assert.equal(Number(await page.$eval('#story-alerts .n', n => n.textContent)), shared.total);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('Working state follows the playhead and keeps the knowledge link', {timeout: 30000}, async () => {
  const page = await openPage(`${fx.url}#watch`, {width: 1160, height: 860});
  try {
    await S.ready(page);
    await S.until(page, () => /version 4/.test(document.getElementById('working-state-dock')?.innerText || ''));
    assert.ok(await page.$eval('#working-state-dock', n => n.getBoundingClientRect().top < innerHeight), 'the dock is above the fold');
    const dock = () => flat(page, '#working-state-dock');
    assert.match(await dock(), /v6 → Memory version 4 · 2 active · 3 cuts · 0 tombstones · cut · 0 nodes changed/);
    assert.match(await flat(page, '#watch-reflections'), /^Reflections in this run · 1 applied · 1 discarded · 1 skipped$/);
    await scrub(page, 10);
    await S.until(page, () => /No state recorded/.test(document.getElementById('working-state-dock').innerText));
    assert.match(await dock(), /as of step 10 v1 → Memory No state recorded/);
    await scrub(page, 60);
    await S.until(page, () => /version 2/.test(document.getElementById('working-state-dock').innerText));
    assert.match(await dock(), /v2 → Memory version 2 · 1 active · 1 cut · 1 tombstone · reflection · 1 node changed/);
    assert.equal(await page.$('#agenda-dock'), null);
    await page.click('#dock-version');
    await S.until(page, () => /^#memory\?run=[0-9a-f]+&version=v2$/.test(location.hash));
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('a scrubbed frame shows the Board recorded at or before it, and a frame before any snapshot shows none', {timeout: 45000}, async () => {
  const page = await openPage(`${fx.url}#watch`);
  try {
    await S.ready(page);
    await scrub(page, 25);
    await click(page, '#working-state-dock > .disclosure > summary');
    await S.until(page, () => /step 25/.test(document.querySelector('[data-board-asof]')?.innerText || ''));
    assert.match(await flat(page, '#working-state-dock'), /version 1 /);
    assert.equal(await page.$eval('[data-board-source]', node => node.getAttribute('data-board-source')), 'commit');
    assert.match(await flat(page, '[data-board-asof]'), /Board as of the frame at step 25/);
    assert.match(await flat(page, '.board-situation'), /Looking for water\./);
    // Step 75 has no frame of its own, so the canvas shows step 74: dock and Board both stay on step 74, not the step 75 handoff.
    await scrub(page, 75);
    await S.until(page, () => /as of step 74/.test(document.getElementById('working-state-dock')?.innerText || ''));
    assert.match(await flat(page, '[data-board-asof]'), /Board as of the frame at step 74/);
    assert.match(await flat(page, '#working-state-dock'), /recorded trace metadata \(bytes absent; verified Board v1\)/);
    await scrub(page, 95);
    await S.until(page, () => /Water is west of the trail; heading back\./.test(document.querySelector('.board-situation')?.innerText || ''));
    // Verify snapshotAt excludes untimed successor openings without hiding later timed commits, and returns -1 before any timed snapshot.
    const checked = await page.evaluate(async () => {
      const {snapshotAt} = await import('/app/records.js');
      const onlyLater = [{source: 'commit', version: 1, wall_time: 100}];
      const withUntimedSuccessor = [
        {source: 'opening', version: 0, wall_time: null},
        {source: 'actor-opening', actor_index: 1, version: 0, wall_time: null},
        {source: 'actor-opening', actor_index: 2, version: 1, wall_time: null},
      ];
      const withLaterTimed = [
        ...withUntimedSuccessor,
        {source: 'commit', actor_index: 2, version: 2, wall_time: 40},
        {source: 'commit', actor_index: 2, version: 3, wall_time: 80},
      ];
      const {versionAt} = await import('/app/continuity.js');
      const deliveries = [
        {entry_kind: 'knowledge_delivery', outcome: 'delivered', knowledge_version: 'v1', seq: 2, wall: 40},
        {entry_kind: 'knowledge_delivery', outcome: 'delivered', knowledge_version: 'v2', seq: 60, wall: 60},
      ];
      return {
        beforeAll: snapshotAt(onlyLater, 50),
        untimedSuccessor: snapshotAt(withUntimedSuccessor, 50),
        timedAfterUntimed: snapshotAt(withLaterTimed, 50),
        untimedExcludeLatest: snapshotAt(withLaterTimed, null, b => b.version === 3),
        versionAtWall: versionAt(null, deliveries, 50),
      };
    });
    assert.deepEqual(checked, {beforeAll: -1, untimedSuccessor: 1, timedAfterUntimed: 3, untimedExcludeLatest: 3, versionAtWall: 'v1'});
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }

  // A frame earlier than every verified snapshot renders the empty state cleanly with zero crash, an omitted
  // Continuity status row reports unknown verification, a conflicting digest for the same actor and version is
  // excluded even from automatic fallback, and a failed scrub decode keeps the retained live capture aligned.
  const emptyPage = await openPage(`${fx.url}#watch`);
  try {
    let failStep25 = true;
    const actor2 = '4a3a47da83ed45d08f527576f8cc40f4';
    const priorSha = 'b'.repeat(64);
    const conflictSha = 'a'.repeat(64);
    await emptyPage.setRequestInterception(true);
    emptyPage.on('request', req => {
      const pathname = new URL(req.url()).pathname;
      if (failStep25 && pathname.endsWith('/frame/c6c09be0b7d43fba2839147651a4f6a5-558')) {
        return req.respond({status: 200, contentType: 'image/png', body: Buffer.from('not-a-png')});
      }
      if (pathname.endsWith('/working-state')) {
        return req.respond({status: 200, contentType: 'application/json', body: JSON.stringify({
          schema: contracts.SPECTATOR_VIEW, available: true, snapshots_omitted: 1, intermediate_commits_without_bytes: 0,
          snapshots: [
            {source: 'commit', actor: actor2, actor_index: 2, sealed_at: 'cut', wall_time: 1793941100,
              schema: contracts.PLAYER_WORKING_STATE, version: 3, cut_count: 2, situation: 'Earlier non-conflicting Board.',
              nodes: [], tombstones: [], working_state_sha256: priorSha, diff_from_previous: null,
              commit: {version: 3, cause: 'cut', digest: priorSha, verification: 'verified', wall_time: 1793941100}},
            {source: 'commit', actor: actor2, actor_index: 2, sealed_at: 'cut', wall_time: 1793941480,
              schema: contracts.PLAYER_WORKING_STATE, version: 4, cut_count: 3, situation: 'Conflicting v4 digest.',
              nodes: [], tombstones: [], working_state_sha256: conflictSha, diff_from_previous: null,
              commit: {version: 4, cause: 'cut', digest: conflictSha, verification: 'verified', wall_time: 1793941480}},
          ],
          commits: {total: 405, shown: 2, omitted: 0, statuses: [], statuses_omitted: 5},
        })});
      }
      req.continue();
    });
    await emptyPage.reload();
    await S.ready(emptyPage);
    // Corrupting step 25's PNG retains the live capture on canvas: dock stays aligned to live capture, never step 25.
    await scrub(emptyPage, 25);
    await S.until(emptyPage, () => /as of live capture/.test(document.getElementById('working-state-dock')?.innerText || ''));
    assert.doesNotMatch(await flat(emptyPage, '#working-state-dock'), /as of step 25/);
    failStep25 = false;
    await scrub(emptyPage, 10);
    await click(emptyPage, '#working-state-dock > .disclosure > summary');
    await S.until(emptyPage, () => document.querySelector('[data-board-none]'));
    assert.match(await flat(emptyPage, '[data-board-none]'), /No verified Board snapshot at or before the frame at step 10/);
    assert.match(await flat(emptyPage, '[data-board-snapshots-omitted]'), /1 older lifecycle Board snapshot omitted for response size/);
    assert.equal(await emptyPage.$('[data-board-source]'), null);
    // Open Board on the newest Continuity commit (actor2 v4, different digest from conflictSha): reports unknown
    // verification and falls back past the conflicting v4 digest to priorSha — both timed and when wall is null.
    await emptyPage.click('#story-working-state');
    await S.until(emptyPage, () => document.querySelector('[data-board-commit]'));
    await emptyPage.click('[data-board-commit]');
    await S.until(emptyPage, () => document.querySelector('[data-board-focus]')?.innerText.includes('verification status is unknown'));
    assert.doesNotMatch(await flat(emptyPage, '[data-board-focus]'), /Opened from the Board commit/);
    assert.equal(await flat(emptyPage, '[data-board-sha]'), priorSha);
    // Untimed Continuity focus (wall: null) while live (asOf: null) also excludes the conflicting v4 digest.
    await emptyPage.evaluate(async a2 => {
      const {set, goLive} = await import('/app/data.js');
      goLive();
      set({boardFocus: {actor: a2, version: 4, wall: null, sha: 'c'.repeat(64), nonce: 999}});
    }, actor2);
    await S.until(emptyPage, sha => document.querySelector('[data-board-sha]')?.innerText === sha && !document.querySelector('[data-board-asof]'), priorSha);
    assert.equal(await flat(emptyPage, '[data-board-sha]'), priorSha);
    // Focus earlier than every verified snapshot leaves no Board: the focus note must not claim a nearest Board.
    await emptyPage.evaluate(async a2 => {
      const {set} = await import('/app/data.js');
      set({boardFocus: {actor: a2, version: 4, wall: 1, sha: 'c'.repeat(64), nonce: 1000}});
    }, actor2);
    await S.until(emptyPage, () => document.querySelector('[data-board-none]')?.innerText.includes('Continuity focus'));
    assert.equal(await emptyPage.$('[data-board-source]'), null);
    const noneFocus = await flat(emptyPage, '[data-board-focus]');
    assert.match(noneFocus, /verification status is unknown\./);
    assert.doesNotMatch(noneFocus, /showing the nearest verified Board/);
    assert.match(await flat(emptyPage, '[data-board-none]'), /No other verified Board snapshot is available for this Continuity focus\./);
    assert.deepEqual(emptyPage.problems, []);
  } finally { await emptyPage.close(); }
  // Conflict-only empty focus while following live: when every snapshot is excluded by conflict, no Board renders
  // and the Continuity focus note must not claim a nearest verified Board.
  const conflictOnlyPage = await openPage(`${fx.url}#watch`, {width: 1440, height: 900});
  try {
    const actor2 = '4a3a47da83ed45d08f527576f8cc40f4';
    const conflictSha = 'a'.repeat(64);
    await conflictOnlyPage.setRequestInterception(true);
    conflictOnlyPage.on('request', req => {
      if (new URL(req.url()).pathname.endsWith('/working-state')) {
        return req.respond({status: 200, contentType: 'application/json', body: JSON.stringify({
          schema: contracts.SPECTATOR_VIEW, available: true, snapshots_omitted: 0,
          intermediate_commits_without_bytes: 1,
          snapshots: [
            {source: 'commit', actor: actor2, actor_index: 2, sealed_at: 'cut', wall_time: 1793941480,
              schema: contracts.PLAYER_WORKING_STATE, version: 4, cut_count: 3, situation: 'Conflicting v4 digest.',
              nodes: [], tombstones: [], working_state_sha256: conflictSha, diff_from_previous: null,
              commit: {version: 4, cause: 'cut', digest: conflictSha, verification: 'verified', wall_time: 1793941480}},
          ],
          commits: {total: 2, shown: 1, omitted: 0, statuses: [
            {actor: actor2, actor_index: 2, version: 4, cause: 'cut', working_state_sha256: conflictSha, wall_time: 1793941480, status: 'verified', included: true},
            {actor: actor2, actor_index: 2, version: 4, cause: 'cut', working_state_sha256: 'c'.repeat(64), wall_time: null, status: 'rejected', included: false},
          ], statuses_omitted: 0},
        })});
      }
      req.continue();
    });
    await conflictOnlyPage.reload();
    await S.ready(conflictOnlyPage);
    await conflictOnlyPage.evaluate(async a2 => {
      const {set, goLive} = await import('/app/data.js');
      goLive();
      set({boardFocus: {actor: a2, version: 4, wall: null, sha: 'c'.repeat(64), nonce: 1001}});
    }, actor2);
    await S.until(conflictOnlyPage, () => document.querySelector('[data-board-none]'));
    assert.equal(await conflictOnlyPage.$('[data-board-source]'), null);
    const conflictFocus = await flat(conflictOnlyPage, '[data-board-focus]');
    assert.match(conflictFocus, /has no verified bytes\./);
    assert.doesNotMatch(conflictFocus, /showing the nearest verified Board/);
    assert.match(await flat(conflictOnlyPage, '[data-board-none]'), /No other verified Board snapshot is available for this Continuity focus\./);
    assert.equal(await flat(conflictOnlyPage, '.board-select option[value="-1"]'), 'No snapshot for this focus');
    assert.deepEqual(conflictOnlyPage.problems, []);
  } finally { await conflictOnlyPage.close(); }
  // Empty snapshot list with active Continuity focus keeps the focus note, Follow the playhead button, and selector placeholder.
  const zeroSnapshotsPage = await openPage(`${fx.url}#watch`, {width: 1440, height: 900});
  try {
    const actor2 = '4a3a47da83ed45d08f527576f8cc40f4';
    await zeroSnapshotsPage.setRequestInterception(true);
    zeroSnapshotsPage.on('request', req => {
      if (new URL(req.url()).pathname.endsWith('/working-state')) {
        return req.respond({status: 200, contentType: 'application/json', body: JSON.stringify({
          schema: contracts.SPECTATOR_VIEW, available: true, snapshots_omitted: 0,
          intermediate_commits_without_bytes: 1, snapshots: [],
          commits: {total: 1, shown: 0, omitted: 0, statuses: [
            {actor: actor2, actor_index: 2, version: 4, cause: 'cut', working_state_sha256: 'c'.repeat(64), wall_time: null, status: 'absent', included: false},
          ], statuses_omitted: 0},
        })});
      }
      req.continue();
    });
    await zeroSnapshotsPage.reload();
    await S.ready(zeroSnapshotsPage);
    await zeroSnapshotsPage.evaluate(async a2 => {
      const {set, goLive} = await import('/app/data.js');
      goLive();
      set({boardFocus: {actor: a2, version: 4, wall: null, sha: 'c'.repeat(64), nonce: 1002}});
    }, actor2);
    await S.until(zeroSnapshotsPage, () => document.querySelector('[data-board-focus]') && document.querySelector('[data-board-none]'));
    assert.equal(await zeroSnapshotsPage.$('[data-board-source]'), null);
    assert.equal(await zeroSnapshotsPage.$('[data-board-progression]'), null);
    const zeroFocus = await flat(zeroSnapshotsPage, '[data-board-focus]');
    assert.match(zeroFocus, /has no verified bytes\./);
    assert.doesNotMatch(zeroFocus, /showing the nearest verified Board/);
    assert.match(zeroFocus, /Follow the playhead/);
    assert.match(await flat(zeroSnapshotsPage, '[data-board-none]'), /No verified Board snapshot is available for this Continuity focus\./);
    assert.equal(await flat(zeroSnapshotsPage, '.board-select option[value="-1"]'), 'No snapshot for this focus');
    assert.deepEqual(zeroSnapshotsPage.problems, []);
  } finally { await zeroSnapshotsPage.close(); }
});

test('a scrubbed frame reads the Board from an earlier page when the newest page left the earlier actors out', {timeout: 45000}, async () => {
  // Pass 4 R3 #9: the newest Board page shows only the newest actor, whose opening is untimed and who has no commit, so
  // it omits no commit of its own; it states the earlier actors it left out. A scrubbed frame then reads the
  // `before_wall` page, whose snapshots carry `wall_time`, and shows the commit recorded at or before it.
  const page = await openPage(`${fx.url}#watch`);
  const earlier = [];
  try {
    const board = (fields) => ({schema: contracts.PLAYER_WORKING_STATE, cut_count: 0, nodes: [], tombstones: [], diff_from_previous: null,
      sealed_at: null, commit: null, ...fields});
    await page.setRequestInterception(true);
    page.on('request', req => {
      const url = new URL(req.url());
      if (!url.pathname.endsWith('/working-state')) return req.continue();
      const before = url.searchParams.get('before_wall');
      if (before !== null) earlier.push(Number(before));
      const sha = (before === null ? 'c' : 'd').repeat(64);
      const snapshots = before === null
        ? [board({source: 'actor-opening', actor: 'a3', actor_index: 3, wall_time: null, version: 7, situation: 'Newest actor opening.',
          working_state_sha256: sha})]
        : [board({source: 'commit', actor: 'a1', actor_index: 1, sealed_at: 'cut', wall_time: 1, version: 2, cut_count: 1,
          situation: 'Earlier actor Board.', working_state_sha256: sha,
          commit: {version: 2, cause: 'cut', digest: sha, verification: 'verified', wall_time: 1}})];
      return req.respond({status: 200, contentType: 'application/json', body: JSON.stringify({
        schema: contracts.SPECTATOR_VIEW, available: true, snapshots, snapshots_omitted: 0, intermediate_commits_without_bytes: 0,
        actors: before === null ? {total: 3, shown: 1, omitted: 2, previous: 2, next: null} : {total: 3, shown: 1, omitted: 0, previous: null, next: 1},
        commits: {total: before === null ? 0 : 2, shown: before === null ? 0 : 1, omitted: 0, statuses: [], statuses_omitted: 0,
          previous: null, next: null}})});
    });
    await page.reload();
    await S.ready(page);
    await scrub(page, 25);
    await click(page, '#working-state-dock > .disclosure > summary');
    // One predicate reads both nodes atomically so a live poll re-rendering the Board dock cannot split them.
    await S.until(page, () => /Earlier actor Board\./.test(document.querySelector('.board-situation')?.innerText || '')
      && document.querySelector('[data-board-source]')?.getAttribute('data-board-source') === 'commit');
    assert.ok(earlier.length > 0, 'the earlier page was read');
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('Strategic Board snapshots, reflection details and closed request context work on a phone', {timeout: 45000}, async () => {
  const page = await openPage(`${fx.url}#watch`, {width: 390, height: 800, mobile: true});
  const checkOverflow = async () => assert.equal(await S.overflow(page), 0);
  const dock = '#working-state-dock';
  const diagnostic = '[data-board-event="working-state-reflection-diagnostic"]';
  try {
    await S.ready(page);
    await click(page, `${dock} > .disclosure > summary`);
    await S.until(page, () => document.querySelector('[data-board-sha]'));
    assert.match(await flat(page, '[data-board-progression]'), /v0 → v1 → v2 → v3 → v4$/);
    assert.match(await flat(page, '[data-board-gap]'), /Mid-actor Board bytes are absent or failed verification for 2 commits/);
    assert.match(await flat(page, '.board-situation'), /The west trail is clear\. <img src=x onerror=window.boardExecuted=true>/);
    assert.equal(await page.evaluate(() => window.boardExecuted), undefined, 'Board text stays inert');
    assert.match(await flat(page, '[data-board-sha]'), /^[a-f0-9]{64}$/);
    await click(page, '[data-board-node="b1"] summary');
    assert.match(await flat(page, '[data-board-node="b1"]'), /Find drinking water.*blocked.*critical.*Stop when The crossing is unsafe.*Recheck when The water level falls.*fact-water/);
    assert.match(await flat(page, '[data-board-node="b3"]'), /Plan a route back.*Mark the trailhead/);
    assert.match(await flat(page, '.board-tombstones'), /b2 · Scout the trail · done · cut 2/);
    await click(page, '.board-diff summary');
    assert.match(await flat(page, '.board-diff'), /since Actor 2 cut commit · v3.*Added · 2.*Removed · 1.*Changed · 1.*Situation changed.*heading back/);
    await page.select('[aria-label="Board snapshot"]', '0');
    await S.until(page, () => document.querySelector('[data-board-source="opening"]'));
    assert.equal(await flat(page, '.board-situation'), 'At the trailhead.');
    await click(page, '#watch-board-events > summary');
    await S.until(page, selector => document.querySelector(`#watch-board-events ${selector}`), diagnostic);
    await click(page, `#watch-board-events ${diagnostic} summary`);
    assert.match(await flat(page, '#watch-board-events [open] > [data-reflection-detail]'),
      /Request ID reflection-55 Base version 2 Outcome discarded Reason invalid_batch Rejection code wire_shape/);
    await checkOverflow();

    await go(page, '#memory/usage?version=v0');
    await S.until(page, () => document.querySelector('.handoff-detail .disclosure summary'));
    await click(page, '.handoff-detail .disclosure summary');
    await S.until(page, () => document.querySelector('.handoff-detail [data-board-source="actor-final"]'));
    assert.equal(await flat(page, '.handoff-detail [data-board-sha]'), await flat(page, '[data-carried-working-state]'));
    assert.equal(await flat(page, '.handoff-detail .board-situation'), 'Water is west of the trail.');
    await checkOverflow();

    await go(page, '#diagnostics/requests');
    await S.until(page, selector => document.querySelector(`.working-state-diagnostics ${selector}`), diagnostic);
    assert.equal(await page.$$eval('[data-board-event="working-state-reflection"][data-outcome="discarded"]', rows => rows.length), 1);
    await click(page, `.working-state-diagnostics ${diagnostic} summary`);
    assert.match(await flat(page, '.working-state-diagnostics [open] > [data-reflection-detail]'), /Base version 2.*wire_shape/);
    await S.until(page, () => document.querySelector('#top-costliest tbody button'));
    await page.$$eval('#top-costliest tbody button', buttons => buttons.find(b => b.textContent === 'reflection-55').click());
    await click(page, '#load-context');
    await S.until(page, () => document.querySelector('.reflection-context'));
    assert.match(await flat(page, '.reflection-context'), /no foreground context-manifest.*redaction.*host\.jsonl.*reflection-55.*Prompt tokens 400.*Output tokens 10.*Base version 2.*Outcome discarded.*wire_shape/);
    await checkOverflow();
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('Step Inspector: opens by button or key, sits below the bar, shows working state at the request, loads the context on request', {timeout: 30000}, async () => {
  const page = await openPage(`${fx.url}#watch`, {width: 1440});
  try {
    await S.ready(page);
    assert.equal(await page.$('#inspector'), null);
    await page.click('#story .card.step .inspect');
    await S.until(page, () => document.activeElement?.classList.contains('drawerclose'));
    const body = await text(page, '#inspector');
    for (const value of ['player claim', 'computer_input', 'delivered', 'Operation completed; application effect is not certified', 'Uncached input', 'Cache read', 'Cache write', 'Output tokens', '$0.01', 'endpoint-', 'request-', 'call-', 'Source', 'Service tier'])
      assert.ok(body.toLowerCase().includes(value.toLowerCase()), value);
    assert.match(await flat(page, '#inspect-working-state'), /Working state at this request recorded host trace version 4 · 2 active/);
    assert.match(await text(page, '#inspect-arguments'), /"key": "ENTER"/);
    const asked = async () => (await fx.state()).view_requests.filter(r => /\/context\//.test(r)).length;
    const before = await asked();
    assert.equal(await page.$('[data-context]'), null, 'the context is fetched only on request');
    // The drawer covers the story only: the bar, Pause and the stage stay in view and usable.
    const clear = await page.evaluate(() => {
      const drawer = document.getElementById('inspector').getBoundingClientRect(), bar = document.querySelector('header.ctl').getBoundingClientRect(), stage = document.querySelector('.player').getBoundingClientRect();
      return drawer.top >= bar.bottom && drawer.left >= stage.right;
    });
    assert.ok(clear);
    await page.evaluate(() => scrollTo(0, 400));
    assert.ok(await page.evaluate(() => document.getElementById('inspector').getBoundingClientRect().top >= document.querySelector('header.ctl').getBoundingClientRect().bottom), 'still below the bar when scrolled');
    await page.click('#load-context');
    await S.until(page, () => document.querySelector('[data-context] .ctx-bar span'));
    assert.equal(await asked(), before + 1);
    assert.match(await text(page, '[data-context]'), /reconstructed|exact: replayed/);
    assert.ok(await page.$eval('[data-context] .ctx-bar span', n => n.style.width.endsWith('%')), 'widths set through the style object');
    await page.click('#inspector [aria-label="Previous entry"]');
    await S.until(page, () => !document.querySelector('[data-context]') && /HISTORY/.test(document.querySelector('.stagepill').textContent));
    await page.keyboard.press('Escape');
    await S.until(page, () => !document.getElementById('inspector'));
    await page.evaluate(() => document.activeElement && document.activeElement.blur());
    await page.keyboard.press('i');
    await S.until(page, () => document.getElementById('inspector'));
    await page.keyboard.press('Escape');
    await S.until(page, () => !document.getElementById('inspector'));
    // A source re-read names the real frame and the alias the player saw.
    await page.click('#story-working-state');
    await S.until(page, () => document.querySelector('[data-entry="3010"] .inspect'));
    await page.click('[data-entry="3010"] .inspect');
    await S.until(page, () => document.getElementById('inspect-source'));
    assert.match(await flat(page, '#inspect-source'), /Real frame 725598848e982c67bae7e80129b51f78-12 Player saw player saw as s01 Origin ancestor/);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('Memory: a facts-only head opens on World State, with the full version chain and the recorded delivery', {timeout: 45000}, async () => {
  const page = await openPage(`${fx.url}#memory`, {width: 1440});
  try {
    await S.ready(page);
    await S.until(page, () => document.querySelector('#kb-state .stategroup'));
    assert.equal(await page.$eval('#app section[data-view]', n => n.getAttribute('aria-label')), 'Memory');
    assert.equal(await page.$eval('#kb-view-state', b => b.getAttribute('aria-pressed')), 'true', 'never opens on an empty view');
    assert.match(await flat(page, '#kb-view-articles'), /^Articles 0$/);
    assert.equal(await page.$eval('#kb-view-articles', b => b.disabled), false, 'Articles (0) stays selectable');
    // The chain: every version, as the files, the publications and the trace say.
    assert.deepEqual(await page.$$eval('#versions .vpill', n => n.map(v => [v.querySelector('b').textContent, v.querySelector('.vstat').textContent])), [
      ['v0', 'Published only'], ['v1', 'Delivered #2 · opening briefing'], ['v2', 'Delivered #60 · live delta'], ['v3', 'Adopted (empty-suppressed)'], ['v4', 'Refused'],
      ['v5', 'Superseded'], ['v6', 'Delivered #170 · live delta'], ['v7', 'Exported (not delivered)'], ['v8', 'Published only']]);
    assert.equal(await page.$eval('#versions [aria-current="true"] b', n => n.textContent), 'v7', 'the latest exported version by default');
    assert.match(await flat(page, '#delivery-diff'), /^UNDELIVERED v7 undelivered after v6 Jump to step #215 Delivery did not reach the player/i);
    // World state by key, with the readings that replaced one another, and the anchors.
    assert.deepEqual(await page.$$eval('#kb-state .stategroup', n => n.map(g => g.dataset.stateKey)), ['water-course', 'shelter-door', 'food-cache']);
    const water = await flat(page, '[data-state-key="water-course"]');
    assert.match(water, /water-course 2 readings current The stream is frozen over\. state When: while it is below zero Frame #150 also A stream runs past the east wall\./);
    assert.match(water, /Replaced: fact-water2@v5 \(changed · premise stale\) → fact-water3/);
    assert.match(await flat(page, '#kb-anchors'), /Anchors East wall 3 facts water-course shelter-door Cellar 1 fact food-cache/);
    // A frame another admission recorded names that run and opens it at its step.
    assert.match(await flat(page, '[data-state-key="food-cache"] .fanchor.cross'), /ceil08 · step #12 Open in ceil08/);
    assert.ok(await page.$('[data-state-key="food-cache"] img.thumb'), 'a thumbnail of the cited frame');
    // Recorded quality, the statement kinds and a calm tag bar.
    assert.match(await flat(page, '#kb-quality'), /^8 facts · 3 state keys · when 25% · 0 stale · 0 contested · 0 unverified · 1 needs review$/);
    assert.deepEqual(await page.$$eval('[data-kind-pill]', b => b.map(x => x.textContent.replace(/\s+/g, ' ').trim())), ['state 4', 'observation 1', 'outcome 1', 'synthesis 1', 'inference 1']);
    assert.equal(await page.$$eval('#kb-tags > .factpill', n => n.length), 6);
    assert.match(await text(page, '#kb-tags .moretags summary'), /^\+3 tags$/);
    assert.ok(await page.$eval('#kb-tags', n => n.scrollHeight <= 32), 'the tag bar is one line');
    await page.click('[data-kind-pill="outcome"]');
    await S.until(page, () => document.querySelector('#kb-view-facts .n')?.textContent === '1');
    assert.ok((await fx.state()).view_requests.some(r => /delivered-knowledge\?.*&kind=outcome&/.test(r)), 'the kind is asked of the viewer');
    await page.click('[data-kind-pill="outcome"]');
    await page.click('#kb-scope-world');
    await S.until(page, () => document.querySelector('#kb-view-facts .n')?.textContent === '4');
    await page.click('#kb-scope-all');
    // The head delivery's recorded changes, never a diff made in the page.
    await go(page, '#memory?version=v6');
    await S.until(page, () => /Live delta/i.test(document.getElementById('delivery-diff')?.innerText || '') && document.querySelector('#delta-preview'));
    assert.match(await flat(page, '#delivery-diff'), /2 state changes · 1 flag changes · 2 added facts · 1 claim updates/);
    await page.$eval('#delta-preview', d => { d.open = true; });
    assert.match(await flat(page, '#delta-preview'), /state changes The stream is frozen over\. water-course added facts An earlier admission cached food in the cellar\./);
    await page.click('#delivery-jump');
    await S.until(page, () => location.hash === '#watch' && /STEP #170/.test(document.querySelector('.stagepill')?.textContent || ''));
    await go(page, '#memory?version=v3');
    await S.until(page, () => /Adopted \(empty-suppressed\)/i.test(document.getElementById('delivery-diff')?.innerText || ''));
    assert.match(await flat(page, '#delivery-diff'), /No substantive changes/);
    await go(page, '#memory?version=v5');
    await S.until(page, () => /superseded before it was delivered/.test(document.getElementById('delivery-diff')?.innerText || ''));
    // The ancestor's frame opens that admission at its step.
    await go(page, '#memory?version=v6');
    await S.until(page, () => document.querySelector('[data-state-key="food-cache"] [data-open-run]'));
    await page.click('[data-state-key="food-cache"] [data-open-run]');
    await S.until(page, session => document.getElementById('runpick').value === session && location.hash === '#watch'
      && /STEP #12 · RECORDED/.test(document.querySelector('.stagepill')?.textContent || ''), S.SESSIONS.ceil08, 20000);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('Memory: articles, facts, citations and a frame that opens Watch', {timeout: 45000}, async () => {
  const page = await openPage(`${fx.url}#memory?version=v2`, {width: 1440});
  try {
    await S.ready(page);
    await S.until(page, () => document.querySelector('#versions [aria-current="true"] b')?.textContent === 'v2' && document.querySelector('[data-reading]'));
    assert.ok((await text(page, '.browser > header .note')).includes(`${contracts.DELIVERED_KNOWLEDGE} · current records`));
    assert.equal(await page.$eval('#kb-view-articles', b => b.getAttribute('aria-pressed')), 'true', 'a version with articles opens on them');
    assert.match(await flat(page, '#delivery-diff'), /LIVE DELTA v2 delivered after v1 Jump to step #60 1 corrections · 2 state changes · 3 added facts · 4 article changes/i);
    assert.equal((await flat(page, '#delivery-diff')).match(/4 article changes/g).length, 1);
    assert.match(await text(page, '[data-reading="article-water"]'), /this world scope[\s\S]*#water[\s\S]*Finding water in one sentence\.[\s\S]*Last confirmed/);
    await page.$$eval('#kb-items .item', items => items[1].click());
    await S.until(page, () => document.querySelector('[data-reading="article-fire"] [data-links] .factpill'));
    await page.click('[data-reading="article-fire"] [data-links] .factpill');
    await S.until(page, () => document.activeElement?.dataset.reading === 'article-water');
    await page.$$eval('#kb-items .item', items => items[1].click());
    await S.until(page, () => document.querySelector('[data-reading="article-fire"] .refs .factpill'));
    await page.click('[data-reading="article-fire"] .refs .factpill');
    await S.until(page, () => document.activeElement?.dataset.reading === 'fact-fire');
    assert.ok((await text(page, '[data-reading]')).includes('<script>window.knowledgeExecuted=true</script>'));
    assert.equal(await page.evaluate(() => window.knowledgeExecuted), undefined);
    await page.click('#kb-view-facts');
    await S.until(page, () => document.querySelectorAll('#kb-items .item').length === 4);
    await page.$$eval('#kb-items .item', items => items[3].click());
    await S.until(page, () => document.querySelector('[data-reading="fact-old"]'));
    const old = await text(page, '[data-reading]');
    for (const pattern of [/contested/, /unverified branch/, /needs review/, /Contradicted by\s*fact-water/, /Stale citations: fact-gone/, /Frame unavailable/, /no cited frame of this run/,
      /When: while the passage is open/, /State key: shelter-state/, /Anchor: Stream/, /Replaces fact-shelter-before \(changed\)/, /08:45 \(2 steps earlier\)/])
      assert.match(old, pattern);
    await page.click('#kb-review');
    await S.until(page, () => document.querySelectorAll('#kb-items .item').length === 1);
    assert.equal(await page.$eval('#kb-review', b => b.getAttribute('aria-pressed')), 'true');
    assert.ok(await page.$('[data-reading="fact-old"]'));
    assert.ok((await fx.state()).view_requests.some(r => r.includes('needs_review=true')));
    await page.click('#kb-review');
    await S.until(page, () => document.querySelectorAll('#kb-items .item').length === 4);
    await page.click('#kb-search');
    await page.type('#kb-search', 'lighter');
    await S.until(page, () => document.querySelectorAll('#kb-items .item').length === 1);
    assert.equal(await page.evaluate(() => document.activeElement.id), 'kb-search');
    await S.until(page, () => document.querySelector('[data-reading="fact-fire"] [data-jump-seq]'));
    await page.click('[data-reading="fact-fire"] [data-jump-seq]');
    await S.until(page, () => location.hash === '#watch' && /STEP #90 · HISTORY/.test(document.querySelector('.stagepill')?.textContent || ''));
    await S.until(page, () => /^step 90 /.test(document.getElementById('feed-meta').textContent));
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('Memory: Usage & Claims stays selectable on a published-only version and shows the run records', {timeout: 30000}, async () => {
  const page = await openPage(`${fx.url}#memory?version=v0`, {width: 1440});
  try {
    await S.ready(page);
    await S.until(page, () => document.querySelector('.browser [role="status"]')?.innerText.includes('no export to browse'));
    await page.click('#kb-view-usage');
    await S.until(page, () => /^#memory\/usage\?run=[0-9a-f]+&version=v0$/.test(location.hash));
    await S.until(page, () => [...(document.querySelector('[data-reader-actor]')?.options || [])].some(o => o.value === 'actor-1'));
    await page.select('[data-reader-actor]', 'actor-1');
    await S.until(page, () => document.querySelector('[data-call="player_source"]'));
    await page.evaluate(() => { for (const d of document.querySelectorAll('.knowledge-reader details')) d.open = true; });
    const source = await flat(page, '[data-call="player_source"]');
    assert.match(source, /player_source \(source re-read\) · finished · request-30 · player saw as s01/);
    assert.match(source, /Source re-read: 725598848e982c67bae7e80129b51f78-12 · player saw as s01 non-clickable/);
    assert.match(source, /Original frame \(ceil08\)/, 'the anchor names the real run');
    assert.ok(await page.$('[data-call="player_knowledge_query"]') && await page.$('[data-call="player_knowledge_read"]'));
    assert.match(await flat(page, '.knowledge-reader'), /Player finish claims \(unverified\)/);
    await S.until(page, () => document.querySelector('.handoff-detail'));
    assert.equal(await page.$('[data-carried-agenda]'), null);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('a run without a trace is an honest blank in Memory and Curator, and its bar shows only what it has', {timeout: 30000}, async () => {
  const page = await openPage(`${fx.url}#memory`, {width: 900});
  try {
    await S.ready(page);
    await S.pick(page, 'aidA1');
    await S.until(page, () => document.getElementById('knowledge-empty'));
    assert.match(await text(page, '#knowledge-empty'), /^No delivered knowledge for this run\.$/);
    // The bar shows a run's figures once its own summary has arrived, which Memory does not wait for.
    await S.until(page, () => /\$1\.64/.test(document.getElementById('pill-spend')?.innerText || ''));
    assert.equal(await page.$('#pill-curator, #pill-context'), null);
    assert.match(await flat(page, '#pill-spend'), /^(Spend )?\$1\.64 \*$/, 'the receipt\'s player figure, partial without curator and Sleep consolidation');
    await page.click('[data-nav="curator"]');
    await S.until(page, () => document.getElementById('curator-empty'));
    assert.match(await text(page, '#curator-empty'), /^No curator data for this run\.$/);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('Curator identifies tier escalation and recorded broker refusals in the session drawer', {timeout: 30000}, async () => {
  const page = await openPage(`${fx.url}#watch`, {width: 1440});
  try {
    await S.ready(page);
    const escalated = 'session-w-001-1-40';
    const deferred = 'session-h-002-1';
    await page.setRequestInterception(true);
    page.on('request', async request => {
      const route = new URL(request.url()).pathname;
      if (!/\/curator(?:\/session\/[^/]+)?$/.test(route)) return request.continue();
      const body = await (await fetch(request.url())).json();
      const annotate = row => Object.assign(row, {requested_service_tier: 'default', applied_service_tiers: ['default'],
        escalation_reason: 'consecutive-flex-deferrals'});
      if (route.endsWith('/curator')) annotate(body.sessions.find(row => row.id === escalated));
      else if (body.session.id === escalated) annotate(body.session);
      return request.respond({status: 200, contentType: 'application/json', body: JSON.stringify(body)});
    });
    await go(page, '#curator');
    await S.until(page, id => document.querySelector(`[data-session="${id}"] [title="Consecutive Flex deferrals"]`), escalated);
    await page.click(`[data-session="${escalated}"] button`);
    await S.until(page, () => document.querySelector('#cur-session-drawer dl'));
    assert.match(await flat(page, '#cur-session-drawer'), /Requested tier default Applied tiers default Escalation reason Consecutive Flex deferrals/);
    await page.keyboard.press('Escape');
    await S.until(page, () => !document.querySelector('#cur-session-drawer'));
    await page.click(`[data-session="${deferred}"] button`);
    await S.until(page, () => document.querySelector('#cur-broker p'));
    assert.match(await flat(page, '#cur-broker'), /Broker refusals rate-breaker-open/);
    assert.match(await flat(page, '#cur-session-drawer'), /Response errors 429 \/ rate_limit_exceeded/);
    assert.equal(await page.$('#cur-ledger'), null, 'the retired proxy ledger is not shown');
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

/** An attached `sleep-consolidation/2` projection (`spectator-view/9`), as the viewer serves one for its own session. */
const SLEEP_V2 = {source_status: 'available', sleep_id: 'c'.repeat(32), disposition: 'published', reason: null,
  wake_segment: {segment_id: 'e'.repeat(32), session: 'a'.repeat(32), op_seq_range: [1, 11], attempt_range: [1, 12]},
  notes: {base_sha256: null, cursor_before: 0, published_sha256: '4'.repeat(64)}, pinned_inputs_sha256: '5'.repeat(64),
  tokens: {wake_foreground_tokens: 1000, wake_usage_complete: true, sleep_tokens: 40, sleep_attempts: 2, sleep_retries: 1, sleep_rejections: 0,
    sleep_usage_complete: true, rsi_tax_budget_tokens: 49, rsi_tax_limit_ratio: 0.05, rsi_tax_ratio: 0.04, rsi_tax_within_budget: true},
  spend_usd: '0.02', started_wall: 1, ended_wall: 2};

test('Curator: operations, sessions with a detail drawer, honest limits and run-filtered verdicts', {timeout: 45000}, async () => {
  const page = await openPage(`${fx.url}#curator`, {width: 1440});
  try {
    await S.ready(page);
    // The shared fixture server attaches its archived run's Sleep summary; serve it in the current `/2` projection.
    await page.setRequestInterception(true);
    page.on('request', async request => {
      if (!/\/curator$/.test(new URL(request.url()).pathname)) return request.continue();
      const body = await (await fetch(request.url())).json();
      if (body.sleep_consolidation?.source_status === 'available') body.sleep_consolidation = SLEEP_V2;
      request.respond({status: 200, contentType: 'application/json', body: JSON.stringify(body)});
    });
    await S.until(page, () => document.querySelectorAll('#cur-sessions tbody tr').length === 5);
    assert.equal(await page.$eval('#app section[data-view]', n => n.getAttribute('aria-label')), 'Curator');
    assert.match(await flat(page, '#cur-runner'), /Coverage & runner stopped for the rest of the admission curator-runner-status\/3 Examined 160 operations Unexamined 20 operations Latest version v7 → Memory Publications 7 Rate breaker closed · 0 failures/);
    assert.match(await flat(page, '#cur-spend'), /\$1\.23 host-reported · 4\/5 settled incomplete Ingestion \$0\.98 · 3 sessions Interleaved hygiene \$0\.25 · 2 sessions Hygiene share 20\.6% Tiers applied flex 4 · default 1 Flex 429 deferrals 1/);
    assert.equal(await page.$('#cur-limits'), null, 'the retired per-run and per-session caps are not shown');
    assert.match(await flat(page, '#cur-hygiene'), /2 passes 0 consecutive failures · 0 failed in all State idle Last version 6 Windows pending 2 Rate breaker closed/);
    // The sessions table is above the fold.
    assert.ok(await page.$eval('#cur-sessions', n => n.getBoundingClientRect().top < innerHeight));
    const deferred = await flat(page, '[data-session="session-h-002-1"]');
    assert.match(deferred, /h-002-1 Hygiene text only 56 s \$0\.13 default 1 deferral 429 · 200 1 unchanged none flex-capacity-deferred \(failed\)/);
    await page.click('[data-session="session-h-002-1"] button.link');
    await S.until(page, () => /^#curator\?run=[0-9a-f]+&csess=session-h-002-1$/.test(location.hash) && document.querySelector('#cur-broker'));
    const drawer = await flat(page, '#cur-session-drawer');
    for (const pattern of [/Tokens prompt 36,000/, /Tool calls Calls 14 Failed 1/, /knowledge query 6/, /Sandbox Stopped flex-capacity-deferred/, /HTTP 429 · 200/,
      /Broker refusals rate-breaker-open/, /Response errors 429 \/ rate_limit_exceeded/])
      assert.match(drawer, pattern);
    assert.ok(await page.evaluate(() => document.getElementById('cur-session-drawer').getBoundingClientRect().top >= document.querySelector('header.ctl').getBoundingClientRect().bottom), 'below the bar');
    await page.keyboard.press('Escape');
    await S.until(page, () => /^#curator(\?run=[0-9a-f]+)?$/.test(location.hash) && !document.getElementById('cur-session-drawer'));
    // The run's own verdicts and drafts, labelled as filtered from the lineage.
    if (!(await page.$eval('#cur-gates', d => d.open))) await page.click('#cur-gates > summary');
    await S.until(page, () => document.querySelector('#cur-gates .run-filtered'));
    assert.match(await flat(page, '#cur-gates'), /Gate verdicts Filtered to this run's sessions \(2 of 7 lineage total\)/);
    assert.match(await flat(page, '#cur-gates'), /Drafts Filtered to this run's sessions \(1 of 5 lineage total\)/);
    assert.equal(await page.$eval('#cur-gates a[href="#runs/archive"]', a => a.textContent), 'All runs → Archive');
    await page.click('#cur-wal > summary');
    await S.until(page, () => document.querySelector('#cur-wal .runnerbox'));
    assert.equal(await page.$('.snapshot-timings'), null, 'the retired snapshot timings are not shown');
    await click(page, '.runnerbox > summary');
    assert.match(await flat(page, '[data-runner-facts]'), /Covered prefix ends at actor-1 · operation 160 \(op-160\) of 180 settled Examined operations 160 Unconfirmed operations 0 Unexamined operations 20 Latest version v7 · 7 publications Baseline published no Rate breaker closed · 0 failures Hygiene idle · 2 windows pending Drain none requested/);
    await page.click('#cur-sleep > summary');
    await S.until(page, () => document.getElementById('cur-sleep-none'));
    // A recorded run shows its own ended status, and the Sleep consolidation receipt of that run.
    await S.pick(page, 'ceil08');
    await S.until(page, () => /ended/.test(document.getElementById('cur-runner')?.innerText || ''));
    assert.equal(await page.$('#cur-limits'), null);
    assert.match(await flat(page, '#cur-hygiene'), /State disabled Last version none Windows pending 0 Rate breaker closed/);
    await page.click('#cur-sleep > summary');
    await S.until(page, () => /Disposition published Wake segment operations 1–11 · attempts 1–12 Operational notes none → 444444444444… · cursor 0 .*Sleep tokens 40 · 2 attempts · 1 retry · 0 rejections RSI Tax observed 4\.00% of a 5\.00% limit · budget 49 tokens · within budget Sleep spend host-reported, shared envelope \$0\.02/.test(document.getElementById('cur-sleep')?.innerText.replace(/\s+/g, ' ') || ''));
    assert.equal(await flat(page, '#cur-hygiene-share'), '0 / 2 recorded sessions');
    assert.match(await flat(page, '#cur-gates > summary'), /1 verdict in session summaries · 1 draft created in sessions/);
    if (!(await page.$eval('#cur-gates', d => d.open))) await page.click('#cur-gates > summary');
    await S.until(page, () => document.querySelector('#cur-gates .run-filtered'));
    assert.match(await flat(page, '#cur-gates'), /Session summaries record 1 verdict.*Session summaries record 1 created/);
    await page.click('[data-session="session-w-001-1-40"] button');
    await S.until(page, () => document.querySelector('#cur-session-drawer a[href$="&version=v2"]'));
    assert.match(await flat(page, '#cur-session-drawer'), /published submission · draft-1 · v2 → Memory Drafts created · draft-water/);
    await page.keyboard.press('Escape');
    await S.until(page, () => !document.querySelector('#cur-session-drawer'));
    await page.click('[data-session="fixture:002-166-205-0123abcd"] button');
    await S.until(page, () => document.querySelector('#cur-broker'));
    assert.match(await flat(page, '[data-session="fixture:002-166-205-0123abcd"]'), /summary missing/, 'a stopped run without summary.json is not labelled window pending');
    assert.doesNotMatch(await flat(page, '[data-session="fixture:002-166-205-0123abcd"]'), /window pending/);
    assert.match(await flat(page, '#cur-session-drawer'), /Kind Window Window summary missing.*Cost — Settled no.*No broker refusal recorded/);
    assert.doesNotMatch(await flat(page, '#cur-session-drawer'), /0E-8|Proxy|ledger/i);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('Diagnostics: four cards, honest spend parts, the context chart, costliest requests and clean metrics', {timeout: 45000}, async () => {
  const page = await openPage(`${fx.url}#diagnostics`, {width: 1440});
  try {
    await S.ready(page);
    await S.until(page, () => document.querySelector('.ctxchart canvas') && document.querySelector('.spendchart canvas') && document.querySelectorAll('table.data tbody tr').length > 2);
    assert.equal(await page.$eval('#app section[data-view]', n => n.getAttribute('aria-label')), 'Diagnostics');
    assert.deepEqual(await page.$$eval('.kpi', n => n.map(x => x.id)), ['kpi-spend', 'kpi-context', 'kpi-routing', 'kpi-custody']);
    const spend = await flat(page, '#kpi-spend');
    assert.match(spend, /^Loop spend \$\d\.\d\d player \+ reflection \+ curator partial recorded host trace host open curator incomplete unpriced Player \+ reflection subtotal provider-reported \$\d\.\d\d of \$5\.00/);
    assert.match(spend, /Player priced subtotal \$\d\.\d\d Reflection priced subtotal \$0\.02 Unpriced or in flight 0 player · 1 reflection/);
    assert.match(spend, /Curator ingestion host-reported \$0\.98 Interleaved hygiene host-reported \$0\.25 Curator total \$1\.23 · 4\/5 settled Sleep consolidation host-reported · separate no summary attached Configured-rate estimate not provider-reported \$3\.98/);
    assert.doesNotMatch(spend, /recall|\$0\.00/i, 'no recall row on a run that made no recall request, and no silent zero');
    assert.match(await page.$eval('#kpi-spend [data-exact]', n => n.dataset.exact), /^\d\.\d{4}$/, 'the exact provider text is kept');
    assert.match(await flat(page, '#kpi-context'), /32\.8k tok p50 prompt · max 49\.9k · latest 35\.0k .*Player cache hit share 93\.1% Reflection cache hit share 75\.0% Applied cuts 5 · 4 covered · 1 uncovered · 1 rescue Held back 2 Coverage waits 2 · longest \d+ s · peak 63\.2k tok · 1 holding now Tail notices 2 Knowledge deliveries 11 · head v6/);
    assert.equal(await flat(page, '#reflection-endpoint'), 'reflection-endpoint');
    assert.equal(await flat(page, '#reflection-model'), 'fixture/reflection-model');
    assert.doesNotMatch(await flat(page, '#app'), /\(#1037\)/);
    assert.match(await flat(page, '#kpi-routing'), /endpoint-a most responses .*Player tier default \d+ · flex \d+ Curator tier flex 4 · default 1 Requests \d+ player · 2 reflection input latency p50 433 · p95 1698 ms/);
    assert.match(await flat(page, '#kpi-custody'), /2\.11 game h censored \(budget\) derived live The custodian writes its receipt when the run ends\. Evaluator core 4/);
    assert.match(await flat(page, '#ctx-legend'), /^5 applied cuts \(1 uncovered\) · 2 coverage waits · 1 handoff$/);
    // The sawtooth draws holds as bands, covered cuts teal, uncovered ones amber, and handoffs as dividers.
    const option = await page.evaluate(async () => {
      const {contextOption, spendOption} = await import('/app/charts.js');
      const requests = [0, 1, 2, 3].map(index => ({index, request_id: `r${index}`, seq: index + 1, wall: 100 + index, prompt_tokens: 1000 * (index + 1), cache_read: 400, reported_cost_usd: '0.5', estimated_dollars: 9}));
      const o = contextOption(requests, [{index: 1, tokens_before: 61400, tokens_after: 24800, removed_turns: 20, uncovered_turns: 0}, {index: 2, tokens_before: 61400, tokens_after: 24800, removed_turns: 20, uncovered_turns: 6}, {index: null}],
        [{start_index: 0, end_index: 2, requests: 3, active: false}, {start_index: 3, end_index: null, requests: 1, active: true}], [{index: 2}]);
      const s = spendOption(requests, 5, [{started_wall: 101.5, session_kind: 'hygiene', cost_usd: '0.1'}]);
      return [o.series.map(x => [x.name, x.data]), o.series[1].markLine.data.map(d => [d.xAxis, d.name]), o.series[0].markArea.data.map(([a, b]) => [a.xAxis, b.xAxis]),
        o.series[0].markLine.data, s.series[0].data.map(p => p[1]), s.series[0].markPoint.data.map(p => p.name), o.tooltip.formatter([{dataIndex: 2}])];
    });
    assert.deepEqual(option[0], [['Cache read', [400, 400, 400, 400]], ['Not cached', [600, 1600, 2600, 3600]]]);
    assert.deepEqual(option[1], [[1, 'covered'], [2, 'uncovered']]);
    assert.deepEqual(option[2], [[0, 2], [3, 3]], 'a coverage wait is a band, an open one to the last request');
    assert.deepEqual(option[3], [{xAxis: 2}], 'a handoff divider');
    assert.deepEqual(option[4], [0.5, 1, 1.5, 2], 'the provider figure, not the estimate');
    assert.deepEqual(option[5], ['total', 'curator hygiene']);
    assert.match(option[6], /uncovered cut: 61\.4k → 24\.8k \(20 turns, 6 uncovered\)[\s\S]*coverage wait: 3 requests held/);
    await page.$eval('.panel details', d => { d.open = true; });
    const results = await page.$eval('.panel details table.data', table => {
      const col = name => [...table.querySelectorAll('th')].findIndex(th => th.textContent === name);
      return [...table.querySelectorAll('tbody tr')].map(row => [row.cells[col('Result')].textContent, row.cells[col('Uncovered')].textContent]);
    });
    assert.deepEqual(results, [['target', '0'], ['rescue', '6'], ['target', '0'], ['target', '0'], ['best effort', '0']]);
    // The costliest requests come from the viewer's ranking over every request.
    await page.click('#more-requests > summary');
    await S.until(page, () => document.querySelector('#top-costliest tbody tr'));
    assert.match(await flat(page, '#top-costliest tbody tr:first-child'), /^request-100 player #100 .* \$0\.2500 recorded provider$/);
    assert.equal(await page.$$eval('#top-costliest tbody tr', n => n.length), 15);
    // Every metric reads as words: a recorded object is never raw JSON, and core=4 metrics are grouped.
    await page.click('#more-metrics > summary');
    await S.until(page, () => document.querySelector('#more-metrics .dbody'));
    const metrics = await flat(page, '#more-metrics');
    assert.doesNotMatch(metrics, /\{|\}|"excluded"|null/);
    const summary = await page.evaluate(async () => {
      const run = document.getElementById('runpick').value;
      return (await fetch(`/api/view/run/${run}/summary`)).json();
    });
    assert.ok(summary.metrics.some(row => row.name === 'knowledge.reads'));
    assert.ok(summary.metrics.every(row => !/^(agenda\.calls$|memory\.|programs\.)/.test(row.name)));
    for (const pattern of [/Knowledge deliveries/, /Context uncovered cuts/i, /Working state commits/i, /Source reads ancestor reads/i, /retry share .*none \(aborts 0|retry share[^·]*none/i])
      assert.match(metrics, pattern);
    const tools = await page.evaluate(async () => (await import('/app/continuity.js')).TOOL_LABELS);
    for (const tool of ['computer_input', 'computer_observe', 'computer_result', 'player_knowledge_query', 'player_knowledge_read', 'player_source', 'player_hint', 'player_handoff', 'player_finish'])
      assert.ok(tools[tool], `${tool} has a label`);
    await S.pick(page, 'aidA2');
    await S.until(page, () => /no host trace for this run/.test(document.getElementById('kpi-context')?.innerText || ''));
    assert.match(await flat(page, '#kpi-spend'), /— no provider-reported cost.*Player provider-reported Unavailable.*no session recorded.*no summary attached/i);
    assert.doesNotMatch(await text(page, '#kpi-spend'), /Spend reserve/);
    assert.match(await text(page, '#kpi-routing'), /answering endpoint not recorded/);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('Diagnostics: each part of the spend keeps its basis, and a combined figure is whole only when every part is closed', {timeout: 45000}, async () => {
  const page = await openPage(`${fx.url}#diagnostics`, {width: 1440});
  const closedPlayer = {reported_cost_usd: '3.6427473', spent_usd: '3.6427473', spend_complete: true, reflection_requests: 0,
    unpriced_requests: 0, unpriced_player_requests: 0, unpriced_reflection_requests: 0};
  const closedCurator = {sessions_total: 2, sessions_settled: 2, sessions_unsettled: 0, spent_usd: '1.5', spend_complete: true,
    ingestion_usd: '1.2', hygiene_usd: '0.3', hygiene_share: 0.2, ingestion_sessions: 1, hygiene_sessions: 1, applied_tiers: {flex: 2}, deferrals: 0};
  // A `sleep-consolidation/2` summary states its own host-reported amount: Sleep charges the shared envelope and is never a part of this figure.
  const groomed = SLEEP_V2;
  const absent = {source_status: 'not_configured', sleep_id: null, disposition: null, reason: null, wake_segment: null, notes: null,
    pinned_inputs_sha256: null, tokens: null, spend_usd: null, started_wall: null, ended_wall: null};
  let player, curator, sleep;
  try {
    await S.ready(page);
    await page.setRequestInterception(true);
    page.on('request', async request => {
      if (!/\/summary$/.test(new URL(request.url()).pathname)) return request.continue();
      const body = await (await fetch(request.url())).json();
      if (player !== undefined) Object.assign(body, {host_telemetry: player && {...body.host_telemetry, ...player}, curator_spend: curator, sleep_consolidation: sleep});
      request.respond({status: 200, contentType: 'application/json', body: JSON.stringify(body)});
    });
    const shows = async (p, c, g, big, partial, pattern) => {
      [player, curator, sleep] = [p, c, g];
      const want = {big, partial, pattern};
      await S.until(page, ({big, partial, pattern}) => document.querySelector('#kpi-spend .big').textContent === big && !!document.getElementById('spend-partial') === partial
        && new RegExp(pattern, 'i').test(document.getElementById('kpi-spend').innerText.replace(/\s+/g, ' ')), want);
    };
    await shows(closedPlayer, closedCurator, groomed, '$5.14', false, 'player \\+ curator .*Curator ingestion host-reported \\$1\\.20 Interleaved hygiene host-reported \\$0\\.30 .*Sleep consolidation host-reported · separate published · 40 tokens · \\$0\\.02 host-reported · RSI tax 4\\.0% within budget · shared envelope, not in the subtotal');
    await shows(closedPlayer, closedCurator, absent, '$5.14', false, 'Sleep consolidation host-reported · separate no summary attached');
    await shows(closedPlayer, closedCurator, {...absent, source_status: 'other_run'}, '$5.14', false, 'no summary attached');
    await shows(closedPlayer, closedCurator, {...absent, source_status: 'malformed'}, '$5.14', false, 'summary unreadable');
    await shows(closedPlayer, closedCurator, {...groomed, sleep_id: null, tokens: null, disposition: 'rejected', reason: 'claim_paused_terminal'}, '$5.14', false, 'Sleep consolidation host-reported · separate rejected · \\$0\\.02 host-reported · shared envelope, not in the subtotal');
    await shows(closedPlayer, {...closedCurator, spent_usd: null, ingestion_usd: null, hygiene_usd: null, spend_complete: false, sessions_settled: 0}, groomed, '$3.64', true, 'Curator ingestion host-reported Unavailable .*Curator total Unavailable · 0/2 settled');
    await shows(closedPlayer, {...closedCurator, hygiene_usd: null, hygiene_sessions: 0}, groomed, '$5.14', false, 'Interleaved hygiene host-reported none · no hygiene pass');
    await shows(closedPlayer, null, groomed, '$3.64', true, 'Curator ingestion host-reported no session recorded');
    await shows({...closedPlayer, spend_complete: false, unpriced_requests: 1, unpriced_player_requests: 1}, closedCurator, groomed, '$5.14', true, 'player open .*Player subtotal provider-reported \\$3\\.64 .*Unpriced or in flight 1 player');
    await shows({...closedPlayer, reported_cost_usd: null}, closedCurator, groomed, '—', true, 'no combined figure .*Player provider-reported Unavailable .*\\$1\\.50');
    assert.doesNotMatch(await text(page, '#kpi-spend'), /\$0\.00/);
    // The bar shows an unavailable curator figure as that, never as nothing spent.
    await shows(closedPlayer, {...closedCurator, spent_usd: null, spend_complete: false}, absent, '$3.64', true, 'Unavailable');
    assert.match(await page.$eval('#pill-spend', n => n.title), /Curator ingestion: \$1\.20/);
    assert.match(await flat(page, '#pill-spend'), /^Spend \$3\.64 \*/);
    player = {...closedPlayer, reflection_requests: 1, reflection_route: {endpoint: null, provider: 'fixture-router', model: 'fixture/reflection-model'}};
    await S.until(page, () => document.querySelector('#reflection-endpoint')?.innerText === 'not recorded (via fixture-router)');
    assert.equal(await flat(page, '#reflection-model'), 'fixture/reflection-model');
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

for (const [name, width, scheme, mobile] of [CONFIGS[0], CONFIGS[3]]) {
  test(`Diagnostics shows the selected recorded custodian receipt: ${name}`, {timeout: 30000}, async () => {
    const page = await openPage(`${fx.url}#diagnostics`, {width, scheme, mobile});
    try {
      await S.ready(page);
      await S.until(page, live => document.querySelector('#runpick')?.value === live && document.querySelector('#evaluation-note'), S.SESSIONS.ceil09);
      assert.equal(await text(page, '#evaluation-note'), 'live');
      assert.equal(await page.$('.custodian-receipt dl'), null);
      const pause = () => page.$eval('#pause', b => [b.textContent, b.disabled]);
      const before = await pause();
      await S.pick(page, 'aidA1');
      await S.until(page, () => document.querySelector('.custodian-receipt dl'));
      assert.equal(await text(page, '#evaluation-note'), 'final record');
      const facts = await page.$$eval('.custodian-receipt dd', rows => rows.map(row => row.textContent));
      assert.deepEqual(facts, ['Player reported external stop complete (unassessed)', 'Yes', 'Yes', 'Unavailable', 'No']);
      assert.equal(await S.overflow(page), 0);
      await S.shot(page, `custodian-receipt-${name}`);
      await S.pick(page, 'aidA2');
      await S.until(page, () => /Receipt unavailable for this run/.test(document.querySelector('.custodian-receipt')?.textContent || ''));
      assert.equal(await page.$eval('#runpick', el => el.value), S.SESSIONS.aidA2);
      assert.deepEqual(await pause(), before);
      assert.deepEqual(page.problems, []);
    } finally { await page.close(); }
  });
}

test('recorded Diagnostics shows exact provider cost, unpriced attempts and unavailable accounting', {timeout: 30000}, async () => {
  await fx.viewer('nolive');
  const page = await openPage(`${fx.url}recorded/#diagnostics`, {width: 390, mobile: true});
  try {
    const amount = name => page.$$eval('#kpi-spend .kv dt', (terms, name) => terms.find(term => term.firstChild.textContent.trim() === name)?.nextElementSibling.textContent.trim(), name);
    const waitFor = (name, value) => S.until(page, ([name, value]) => Array.from(document.querySelectorAll('#kpi-spend .kv dt')).some(term => term.firstChild.textContent.trim() === name
      && term.nextElementSibling.textContent.trim().startsWith(value)), [name, value]);
    await S.until(page, () => document.querySelector('#runpick')?.value);
    await S.pick(page, 'aidA1');
    await waitFor('Player subtotal', '$1.64');
    assert.equal(await page.$eval('#kpi-spend [data-exact]', n => n.dataset.exact), '1.64493095');
    assert.match(await text(page, '#kpi-spend'), /custodian receipt/);
    assert.equal(await amount('Unpriced attempts'), '1 player');
    assert.match(await amount('Configured-rate estimate'), /^\$\d/);
    await S.pick(page, 'aidA3');
    await waitFor('Player', '$0.00');
    assert.equal(await page.$eval('#kpi-spend [data-exact]', n => n.dataset.exact), '0');
    assert.equal(await amount('Unpriced attempts'), undefined);
    await S.pick(page, 'aidA4');
    await waitFor('Player', 'Unavailable');
    assert.ok(await page.$('.custodian-receipt dl'));
    assert.equal(await S.overflow(page), 0);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); await fx.viewer('up'); }
});

test('recorded viewer opens Watch and follows findings without a control path', {timeout: 30000}, async () => {
  await fx.viewer('stale-recorded');
  const page = await openPage('about:blank', {width: 390, mobile: true});
  const requests = [];
  page.on('request', request => requests.push([request.method(), new URL(request.url()).pathname]));
  try {
    await page.goto(`${fx.url}recorded/`, {waitUntil: 'load'});
    await S.until(page, () => document.querySelector('[data-view="watch"] #story .card') && document.querySelector('#feed:not([hidden])')?.width > 0);
    const first = await page.$eval('#runpick', el => el.value);
    assert.equal(first, S.SESSIONS.aidA1);
    assert.equal(await page.$('#pause, #sheet, #statusline, #frame, .ctl-frame, .ctl-left, #pausealert, #viewer-alert'), null);
    assert.match(await text(page, '.stagepill'), /^STEP #\d+ · RECORDED$/);
    assert.match(await text(page, '#feed-meta'), /^recorded step \d+ at .* · viewer · original frame · sha-256 checked/);
    assert.match(await text(page, '#story-source'), /No host trace is available for this run/);
    assert.ok(await page.$$eval('#story .card .pv.claim', n => n.length) === 0, 'no intent is invented');
    await go(page, '#diagnostics');
    await S.until(page, () => document.querySelector('#findings button[data-jump]') && document.querySelector('.custodian-receipt dl'));
    assert.equal(await text(page, '#evaluation-note'), 'evaluation unfinished');
    assert.equal(await page.$('#conds'), null, 'nothing to pause');
    const step = await page.$eval('#findings button[data-jump]', el => el.dataset.jump);
    await click(page, '#findings button[data-jump]');
    await S.until(page, seq => location.hash === '#watch' && document.querySelector('#playinfo')?.textContent.startsWith(`Step ${seq}`), step);
    assert.equal(await page.$eval('#runpick', el => el.value), first);
    assert.equal(await page.$eval('#backlive', el => el.textContent), 'Latest step');
    assert.equal(await S.overflow(page), 0);
    assert.deepEqual(page.problems, []);
    assert.ok(requests.some(([, p]) => p.startsWith(`/api/view/run/${S.SESSIONS.aidA1}/frame/`)));
    assert.deepEqual(requests.filter(([method, p]) => method !== 'GET' || /^\/api\/(?:status|source|pause)\b|\/app\/control\.js/.test(p)), []);
  } finally { await page.close(); await fx.viewer('up'); }
});

test('Watch and the Step Inspector recognize working-state telemetry without a summary board', {timeout: 30000}, async () => {
  const page = await openPage('about:blank', {width: 1440});
  try {
    await page.setRequestInterception(true);
    page.on('request', async request => {
      if (new URL(request.url()).pathname !== `/api/view/run/${S.SESSIONS.ceil09}/summary`) return request.continue();
      const body = await (await fetch(request.url())).json();
      body.working_state = null;
      body.host_telemetry.telemetry_version = 15;
      return request.respond({status: 200, contentType: 'application/json', body: JSON.stringify(body)});
    });
    await page.goto(`${fx.url}#watch?run=ceil09`, {waitUntil: 'load'});
    await S.ready(page);
    await click(page, '#story .card.step .inspect');
    await S.until(page, () => document.querySelector('#inspector h2'));
    const supported = await page.evaluate(async () => {
      const {hasWorkingState} = await import('/app/continuity.js');
      return [15, 14, 13, undefined, '15'].map(telemetry_version => hasWorkingState({host_telemetry: {telemetry_version}}));
    });
    assert.deepEqual(supported, [true, false, false, false, false]);
    assert.ok(await page.$('#working-state-dock'));
    assert.ok(await page.$('#inspect-working-state'));
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('All runs: current lineages group by world and lineage without fabricated order', {timeout: 30000}, async () => {
  const page = await openPage('about:blank', {width: 1440});
  try {
    const catalog = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/spectator/runs.json'), 'utf8'));
    const c9 = catalog.items.find(r => r.run === 'ceil09');
    const c7 = catalog.items.find(r => r.run === 'ceil07');
    const c8 = catalog.items.find(r => r.run === 'ceil08');
    const a1 = catalog.items.find(r => r.run === 'aidC1');
    const a2 = catalog.items.find(r => r.run === 'aidC2');
    catalog.items = [
      {...c9, run: 'canal', labels: {world: 'world-alpha', lineage: 'shared-line'}, versions: {...c9.versions, created_wall: 100}},
      {...c7, run: 'bridge', labels: {world: 'world-alpha', lineage: 'shared-line'}, versions: {...c7.versions, created_wall: 300}},
      {...c8, run: 'market', labels: {world: 'world-beta', lineage: 'shared-line'}, versions: {...c8.versions, created_wall: 200}},
      {...a1, run: 'ridge', labels: {world: 'north-east', lineage: 'two'}, versions: {...a1.versions, created_wall: 400}},
      {...a2, run: 'shore', labels: {world: 'north', lineage: 'east-two'}, versions: {...a2.versions, created_wall: 500}},
    ];
    await page.setRequestInterception(true);
    page.on('request', request => new URL(request.url()).pathname === '/api/view/runs'
      ? request.respond({status: 200, contentType: 'application/json', body: JSON.stringify(catalog)}) : request.continue());
    await page.goto(`${fx.url}#runs/lineage`, {waitUntil: 'load'});
    const alpha = '[data-lineage="shared-line"][data-world="world-alpha"]';
    const beta = '[data-lineage="shared-line"][data-world="world-beta"]';
    const northEast = '[data-lineage="two"][data-world="north-east"]';
    const north = '[data-lineage="east-two"][data-world="north"]';
    await S.until(page, selector => document.querySelector(selector), alpha);
    assert.ok(await page.$(beta), 'separate worlds with the same lineage name render separately');
    assert.ok(await page.$(northEast) && await page.$(north), 'hyphen-ambiguous world/lineage pairs render separately');
    const ids = await page.$$eval('.lineage details[id]', nodes => nodes.map(n => n.id));
    assert.equal(new Set(ids).size, 4, 'every distinct (world, lineage) group renders a unique disclosure ID');
    assert.equal(await flat(page, alpha), 'bridge canal');
    assert.equal(await flat(page, beta), 'market');
    assert.equal(await page.$$eval(`${alpha} .arrow`, arrows => arrows.length), 0);
    assert.match(await flat(page, `.lineage:has(${alpha})`), /Lineage shared-line world-alpha · 2 runs · one live .*Cumulative game hours 2\.72/);
    assert.match(await flat(page, `.lineage:has(${beta})`), /Lineage shared-line world-beta · 1 run/);
    const details = `.lineage:has(${alpha}) details`;
    await click(page, `${details} > summary`);
    await S.until(page, selector => document.querySelectorAll(`${selector} tbody button.link`).length === 2, details);
    assert.equal(await text(page, `${details} thead th:first-child`), 'Run');
    assert.deepEqual(await page.$$eval(`${details} tbody button.link`, buttons => buttons.map(b => b.textContent)),
      ['bridge', 'canal']);
    assert.deepEqual(await page.$$eval(`${details} tbody tr td:nth-child(4)`, cells => cells.map(c => c.textContent)),
      ['—', '—']);
    const mixedOrder = await page.evaluate(async () => {
      const {compareLineageRuns, disclosureId} = await import('/app/allruns.js');
      const a = {run: 'a', session: 's1', labels: {admission: 2}, versions: {created_wall: 100}};
      const b = {run: 'b', session: 's2', labels: {}, versions: {created_wall: 200}};
      const c = {run: 'c', session: 's3', labels: {admission: 1}, versions: {created_wall: 300}};
      const tieRuns = [
        {run: 'same', session: 's2', labels: {}, versions: {created_wall: 1}},
        {run: 'same', session: 's1', labels: {}, versions: {created_wall: 3}},
        {run: 'alpha', session: 's9', labels: {}, versions: {created_wall: 2}},
      ];
      const collidingIds = [
        disclosureId('north-east', 'two'), disclosureId('north', 'east-two'),
        disclosureId(null, 'w--north--east_2d_two'), disclosureId('a.b', 'c'), disclosureId('a_b', 'c'),
      ];
      return {
        orders: [[c, b, a], [a, c, b], [b, a, c]].map(list => [...list].sort(compareLineageRuns).map(r => r.run)),
        ties: [...tieRuns].sort(compareLineageRuns).map(r => `${r.run}:${r.session}`),
        uniqueIds: new Set(collidingIds).size === collidingIds.length,
      };
    });
    assert.deepEqual(mixedOrder.orders, [['c', 'a', 'b'], ['c', 'a', 'b'], ['c', 'a', 'b']]);
    assert.deepEqual(mixedOrder.ties, ['alpha:s9', 'same:s1', 'same:s2']);
    assert.equal(mixedOrder.uniqueIds, true);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('All runs: the lineage, its admissions read on request, and the stores the viewer skipped', {timeout: 45000}, async () => {
  const page = await openPage(`${fx.url}#runs/lineage`, {width: 1440});
  try {
    await S.ready(page);
    await S.until(page, () => document.querySelector('[data-lineage="ceiling-line"]'));
    assert.equal(await page.$eval('#app section[data-view]', n => n.getAttribute('aria-label')), 'All runs');
    assert.deepEqual(await page.$$eval('#runs-nav a', n => n.map(a => a.dataset.sub)), ['lineage', 'compare', 'explore', 'changes', 'failures', 'archive']);
    assert.match(await text(page, '#runs-skipped'), /^2 run stores from an older evaluator core are not listed\.$/);
    assert.equal(await flat(page, '[data-lineage="ceiling-line"]'), 'a01 → a02 → a03');
    assert.match(await flat(page, '.lineage:has([data-lineage="ceiling-line"])'), /Lineage ceiling-line 3 admissions · one live .*Cumulative game hours 2\.75/);
    assert.match(await flat(page, '.lineage:has([data-lineage="reflection-aid"])'), /a01 → a02 → a03 → a04 → a05 → a06/);
    const before = (await fx.state()).view_requests.filter(r => r.endsWith('/summary')).length;
    await page.click('#lineage-ceiling-line > summary');
    await S.until(page, () => document.querySelectorAll('#lineage-ceiling-line .lineage-table tbody tr').length === 3 && !/…/.test(document.querySelector('#lineage-ceiling-line').innerText));
    assert.ok((await fx.state()).view_requests.filter(r => r.endsWith('/summary')).length >= before + 3, 'each admission\'s summary is read once opened');
    const rows = await page.$$eval('#lineage-ceiling-line tbody tr', n => n.map(r => r.innerText.replace(/\s+/g, ' ').trim()));
    assert.match(rows[0], /^a01 · ceil07 final 0\.61 0\.61 ~\$\d\.\d\d est v0 —$/);
    assert.equal(await page.$eval('#lineage-ceiling-line tbody tr:first-child a', a => a.title), 'Latest recorded publication');
    assert.match(rows[2], /^a03 · ceil09 live 2\.11 2\.75 \$\d\.\d\d v6 version 4 · 2 active · 3 cuts · 0 tombstones$/);
    await page.click('#lineage-ceiling-line tbody tr:nth-child(2) button.link');
    await S.until(page, session => location.hash === '#watch' && document.getElementById('runpick').value === session, S.SESSIONS.ceil08);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('Run picker shows lineage IDs and scrolled navigation, lineage and step details stay below Mission Control', {timeout: 45000}, async () => {
  const page = await openPage(`${fx.url}#watch`, {width: 1440, height: 600});
  try {
    await S.ready(page);
    const catalog = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/spectator/runs.json'), 'utf8'));
    const lineages = {ceil07: 'wave2-validation-1104', ceil08: 'wave2-validation-1115', ceil09: 'wave2-validation-1128'};
    for (const run of catalog.items) {
      if (!lineages[run.run]) continue;
      Object.assign(run.labels, {lineage: lineages[run.run], arm: 'wave2-validation'});
      run.run = `${run.labels.lineage}-a0${run.labels.admission}`;
    }
    await page.setRequestInterception(true);
    page.on('request', req => new URL(req.url()).pathname === '/api/view/runs'
      ? req.respond({status: 200, contentType: 'application/json', body: JSON.stringify(catalog)}) : req.continue());
    await page.reload({waitUntil: 'load'});
    await S.ready(page);
    for (const run of ['ceil07', 'ceil08', 'ceil09']) {
      await S.pick(page, run);
      assert.ok(await page.$eval('#runpick', (select, lineage) => {
        const option = select.selectedOptions[0];
        const style = getComputedStyle(select);
        const ctx = document.createElement('canvas').getContext('2d');
        ctx.font = style.font;
        return option.text.startsWith(lineage + ' · a') && ctx.measureText(lineage + ' · a00').width < select.clientWidth - 25;
      }, lineages[run]));
    }
    await S.until(page, () => document.querySelector('#story [data-kind="step"]'));
    await scrub(page, 75);
    await S.until(page, () => document.querySelector('#playinfo b')?.innerText === 'Step 75 · No frame at this step');
    await S.until(page, () => document.querySelector('[data-kind="step"][aria-current="true"] .inspect'));
    await click(page, '[data-kind="step"][aria-current="true"] .inspect');
    await S.until(page, () => document.querySelector('#inspector'));
    await page.$eval('#inspector', el => el.scrollIntoView({block: 'start'}));
    assert.ok(await page.evaluate(() => document.querySelector('#inspector').getBoundingClientRect().top >=
      document.querySelector('nav.jobs').getBoundingClientRect().bottom));
    await go(page, '#runs/lineage');
    await S.until(page, () => document.querySelector('#lineage-wave2-validation-1128'));
    await page.$eval('#lineage-wave2-validation-1128', el => el.scrollIntoView({block: 'start'}));
    assert.ok(await page.evaluate(() => {
      const bottom = selector => document.querySelector(selector).getBoundingClientRect().bottom;
      const top = selector => document.querySelector(selector).getBoundingClientRect().top;
      return top('nav.jobs') >= bottom('header.ctl') && top('#runs-nav') >= bottom('nav.jobs')
        && top('#lineage-wave2-validation-1128') >= bottom('#runs-nav');
    }));
    assert.equal(await S.overflow(page), 0);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('Lineage runs without admission or arm stay distinct in the run picker', {timeout: 45000}, async () => {
  const page = await openPage(`${fx.url}#watch`);
  try {
    await S.ready(page);
    const catalog = await page.evaluate(async () => (await fetch('/api/view/runs')).json());
    const renames = {
      [S.SESSIONS.aidA1]: 'continuous-1170-run-one',
      [S.SESSIONS.aidA2]: 'continuous-1170-run-two',
      [S.SESSIONS.ceil07]: 'run-short',
    };
    for (const run of catalog.items) {
      if (!renames[run.session]) continue;
      run.labels = {world: 'cdda-main', lineage: 'continuous-1170'};
      run.run = renames[run.session];
    }
    await page.setRequestInterception(true);
    page.on('request', req => new URL(req.url()).pathname === '/api/view/runs'
      ? req.respond({status: 200, contentType: 'application/json', body: JSON.stringify(catalog)}) : req.continue());
    await page.reload({waitUntil: 'load'});
    await S.ready(page);
    const sessions = Object.keys(renames);
    const texts = await page.$$eval('#runpick option', (options, ids) => ids.map(id => options.find(o => o.value === id)?.text), sessions);
    assert.ok(texts.every(Boolean), `every ${contracts.CAMPAIGN_RUN} run appears in #runpick: ${JSON.stringify(texts)}`);
    assert.equal(new Set(texts).size, texts.length, `distinct labels even with shared >12-char prefix: ${JSON.stringify(texts)}`);
    for (const text of texts) assert.doesNotMatch(text, /no arm/);
    assert.ok(texts[0].startsWith('continuous-1170-run-one'), texts[0]);
    assert.ok(texts[1].startsWith('continuous-1170-run-two'), texts[1]);
    assert.ok(texts[2].startsWith('run-short'), texts[2]);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('an episode anchor opens Watch at its step, and a container opens its manifest', {timeout: 60000}, async () => {
  const page = await openPage(`${fx.url}#runs/archive/episodes`, {scheme: 'light'});
  try {
    await S.ready(page);
    await S.until(page, () => document.querySelector('[data-anchor="observed"] button.btn'));
    assert.match(await page.$eval('#app', n => n.innerText), /frame unavailable/i);   // the text-only anchor and the uncatalogued run
    await page.click('[data-anchor="observed"] button.btn');
    await S.until(page, () => location.hash === '#watch');
    await S.until(page, () => { const back = document.getElementById('feed-back'); return back && back.disabled; });   // the playhead is on the first step
    await go(page, '#runs/archive/containers');
    await S.until(page, () => document.querySelector('#app table.data button.link'));
    await click(page, '#app table.data button.link');
    await S.until(page, () => /container-manifest\/1/.test(document.getElementById('app').innerText));
    assert.equal(await S.overflow(page), 0);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('theme button switches tokens and keeps the page clean', {timeout: 30000}, async () => {
  const page = await openPage(`${fx.url}#watch`, {scheme: 'light'});
  try {
    await S.ready(page);
    const before = await page.$eval('body', el => getComputedStyle(el).backgroundColor);
    await page.click('#theme');
    await S.settle(page, 500);
    assert.notEqual(before, await page.$eval('body', el => getComputedStyle(el).backgroundColor));
    assert.equal(await page.$eval('html', el => el.dataset.theme), 'dark');
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

for (const scheme of ['light', 'dark']) {
  test(`text tokens keep at least 4.5:1 contrast on their surfaces: ${scheme}`, {timeout: 30000}, async () => {
    const page = await openPage(`${fx.url}#watch`, {scheme});
    try {
      const low = await page.evaluate(() => {
        const style = getComputedStyle(document.documentElement);
        const rgb = name => { const p = document.createElement('i'); p.style.color = style.getPropertyValue(name); document.body.append(p); const c = getComputedStyle(p).color.match(/[\d.]+/g).map(Number); p.remove(); return c; };
        const light = c => { const [r, g, b] = c.slice(0, 3).map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
        const ratio = (a, b) => { const [x, y] = [light(rgb(a)), light(rgb(b))].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
        const pairs = [['--fg', '--bg'], ['--fg', '--surface'], ['--fg', '--raised'], ['--fg', '--accent-soft'], ['--muted', '--bg'], ['--muted', '--surface'], ['--muted', '--sunk'], ['--muted', '--accent-soft'], ['--muted', '--teal-soft'], ['--muted', '--violet-soft'],
          ['--muted', '--watch-soft'], ['--muted', '--alert-soft'], ['--quiet', '--surface'], ['--accent', '--surface'], ['--accent', '--accent-soft'], ['--watch', '--watch-soft'], ['--alert', '--alert-soft'], ['--ok', '--ok-soft'], ['--teal', '--teal-soft'],
          ['--violet', '--violet-soft'], ['--surface', '--violet'], ...['rec', 'read', 'calc', 'claim', 'human', 'ex'].map(k => [`--p-${k}`, `--p-${k}-soft`])];
        return pairs.map(([a, b]) => [a, b, +ratio(a, b).toFixed(2)]).filter(r => r[2] < 4.5);
      });
      assert.deepEqual(low, []);
    } finally { await page.close(); }
  });
}

test('no network origin is used: every request stays on the page origin', {timeout: 30000}, async () => {
  const page = await browser.newPage();
  const foreign = [];
  page.on('request', r => { if (!r.url().startsWith(fx.origin) && !r.url().startsWith('blob:') && !r.url().startsWith('data:')) foreign.push(r.url()); });
  await page.goto(`${fx.url}#watch`, {waitUntil: 'load'});
  await S.settle(page, 1500);
  await page.close();
  assert.deepEqual(foreign, []);
});

test('every module under web/app is reachable from the page, and none writes an inline style attribute', () => {
  const root = path.join(__dirname, '../web/app');
  const entries = [...fs.readFileSync(path.join(__dirname, '../web/index.html'), 'utf8').matchAll(/src="\/app\/([\w.-]+\.js)"/g)].map(m => m[1]);
  const seen = new Set();
  const walk = name => {
    if (seen.has(name)) return;
    seen.add(name);
    for (const m of fs.readFileSync(path.join(root, name), 'utf8').matchAll(/from '\.\/([\w.-]+\.js)'/g)) walk(m[1]);
  };
  entries.forEach(walk);
  const modules = fs.readdirSync(root).filter(n => n.endsWith('.js')).sort();
  assert.deepEqual(modules, [...seen].sort());
  for (const name of modules) assert.doesNotMatch(fs.readFileSync(path.join(root, name), 'utf8'), /\sstyle=|setAttribute\(\s*['"]style/, `${name} writes a style attribute`);
  assert.doesNotMatch(fs.readFileSync(path.join(__dirname, '../web/index.html'), 'utf8'), /\sstyle=/);
});

test('current hints stay unverified text', {timeout: 30000}, async () => {
  const page = await openPage(`${fx.url}#watch`, {width: 390, height: 900, mobile: true});
  const hint = {id: 'hint-visible', actor_id: 'a'.repeat(32), text: '<script>window.hintExecuted=true</script> An uncertain report',
    intent: 'Report what needs checking', cites: ['fact-visible'], source_ids: ['source-unverified'], anchors: [{source_id: 'source-unverified', available: false}]};
  try {
    await S.ready(page);
    page.on('request', async request => {
      const url = new URL(request.url());
      if (!url.pathname.endsWith('/knowledge') || !url.searchParams.get('actor')) return request.continue();
      const value = await (await fetch(url)).json();
      value.hints = [hint];
      request.respond({status: 200, contentType: 'application/json', body: JSON.stringify(value)});
    });
    await page.setRequestInterception(true);
    await go(page, '#memory/usage');
    await S.until(page, () => [...(document.querySelector('[data-reader-actor]')?.options || [])].some(o => o.value === 'actor-1'));
    await page.select('[data-reader-actor]', 'actor-1');
    await S.until(page, () => document.getElementById('app').innerText.includes('An uncertain report'));
    const body = await page.$eval('#app', node => node.innerText);
    for (const value of ['Public hints (unverified)', hint.text, hint.intent, 'fact-visible', 'source-unverified']) assert.ok(body.includes(value), value);
    assert.doesNotMatch(body, /No memory records|0 written/);
    assert.equal(await page.evaluate(() => window.hintExecuted), undefined);
    assert.ok((await fx.state()).view_requests.length >= 0);
    await S.shot(page, 'current-hints-phone');
    assert.equal(await S.overflow(page), 0);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('recorded reader keeps delivery, reports, operation and outcome distinct on a phone', {timeout: 30000}, async () => {
  const page = await openPage(`${fx.url}#memory/usage`, {width: 390, height: 900, mobile: true});
  try {
    await S.ready(page);
    await S.until(page, () => [...(document.querySelector('[data-reader-actor]')?.options || [])].some(o => o.value === 'actor-1'));
    await page.select('[data-reader-actor]', 'actor-1');
    await S.until(page, () => document.getElementById('app').innerText.toLowerCase().includes('public hints (unverified)'));
    await page.select('[data-reader-request]', 'request-1');
    await S.until(page, () => document.querySelector('[data-reader-request]')?.value === 'request-1');
    await page.evaluate(() => { for (const d of document.querySelectorAll('.knowledge-reader details')) d.open = true; });
    let body = await page.$eval('.knowledge-reader', n => n.innerText);
    for (const expected of ['knowledge-delivery', 'Move carefully', 'fact-visible', 'The visible passage may be blocked',
      'Receipt disposition: delivered', 'I believe I am done', 'Evaluator outcome', 'Original frame']) assert.ok(body.toLowerCase().includes(expected.toLowerCase()), expected);
    const hits = await text(page, '.query-hits');
    assert.match(hits, /fact-visible · fact · The passage · state · fuzzy · needs review/);
    assert.match(hits, /State key: passage-state[\s\S]*Anchor: Entry[\s\S]*When: when the gate is open[\s\S]*Depiction: c6c09be0b7d43fba2839147651a4f6a5-2/);
    assert.match(hits, /<img src=x onerror=window\.hitExecuted=true>/);
    assert.equal(await page.$('.query-hits img'), null);
    assert.deepEqual(await page.$eval('.query-hits', list => [...list.querySelectorAll('li > button')].map(b => b.textContent)), ['fact-visible', 'article-passage']);
    assert.match(body, /resolution: state key/);
    await page.focus('.query-hits li > button');
    await page.keyboard.press('Enter');
    await S.until(page, () => document.getElementById('app').innerText.includes('Entry fact-visible'));
    await S.until(page, () => document.activeElement?.matches('[data-reader-entry] > summary'));
    assert.equal(await page.evaluate(() => window.readerExecuted), undefined);
    assert.equal(await page.evaluate(() => window.hitExecuted), undefined);
    assert.equal(await page.$eval('#pause', button => button.disabled), false);
    const entry = await text(page, '[data-reader-entry]');
    for (const expected of [/Kind: state · scope: world \(ruleset: standard\) · state: active · needs review · tags: passage/,
      /Links: see_also fact-other · cited frames: c6c09be0b7d43fba2839147651a4f6a5-2/, /Anchor: Entry/, /When: when the gate is open/,
      /Replaces passage-before \(changed · premise uncertain\)/, /09:20 \(1 step earlier\)/, /Depiction c6c09be0b7d43fba2839147651a4f6a5-2 · 09:20/])
      assert.match(entry, expected);
    assert.doesNotMatch(entry, /source IDs/, 'a current entry names its frames only as citations');
    assert.equal(await S.overflow(page), 0);
    await S.shot(page, 'recorded-reader-phone');
    await page.select('[data-reader-actor]', 'actor-2');
    await S.until(page, () => document.getElementById('app').innerText.includes('Public journal unavailable.'));
    body = await page.$eval('.knowledge-reader', n => n.innerText);
    assert.doesNotMatch(body, /Entry fact-visible/);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('recorded reader refreshes actors and public reports while staying on the page', {timeout: 30000}, async () => {
  const page = await openPage(`${fx.url}#memory/usage`, {width: 390, height: 900, mobile: true});
  const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/spectator/knowledge.json'), 'utf8'));
  let phase = 0, emptySeen = false;
  try {
    await page.setRequestInterception(true);
    page.on('request', r => {
      const url = new URL(r.url());
      if (!url.pathname.endsWith('/knowledge')) { r.continue(); return; }
      let body;
      if (!url.searchParams.get('actor')) {
        emptySeen ||= phase === 0;
        body = {schema: contracts.SPECTATOR_VIEW, actors: phase ? fixture.actors : [], actors_omitted: 0, actor: null, request_id: null};
      } else {
        body = structuredClone(fixture);
        if (phase === 2) { body.hints[0].text = 'A later public hint'; body.requests.push('request-2'); }
      }
      r.respond({status: 200, contentType: 'application/json', body: JSON.stringify(body)});
    });
    await page.reload({waitUntil: 'load'});
    await S.ready(page);
    await S.until(page, () => !!document.querySelector('[data-reader-actor]'));
    assert.equal(emptySeen, true);
    assert.deepEqual(await page.$$eval('[data-reader-actor] option', ns => ns.map(n => n.value)), ['']);
    phase = 1;
    await S.until(page, () => [...(document.querySelector('[data-reader-actor]')?.options || [])].some(o => o.value === 'actor-1'));
    await page.select('[data-reader-actor]', 'actor-1');
    await S.until(page, () => document.getElementById('app').innerText.includes('The visible passage may be blocked'));
    phase = 2;
    await S.until(page, () => document.getElementById('app').innerText.includes('A later public hint'));
    assert.ok(await page.$$eval('[data-reader-request] option', ns => ns.some(n => n.value === 'request-2')));
    assert.equal(await S.overflow(page), 0);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('All runs Archive opens configured draft manifests and gate results with the keyboard', {timeout: 30000}, async () => {
  const page = await S.open(browser, `${fx.url}#watch`, {width: 390, height: 900, mobile: true});
  const markup = '<img src=x onerror=window.curatorExecuted=true>';
  const active = {id: 'open-draft', bucket: 'active', state: 'open', untouched_sessions: 2,
    created_by_session: markup, last_touched_session: 'session-2', promoted_by_session: null,
    sessions: {items: ['session-1', 'session-2'], omitted: 0, values_omitted: 0}, max_bytes: 4096, retention_policy: 'retained'};
  const archived = {...active, id: 'promoted-draft', bucket: 'archived', state: 'promoted', promoted_by_session: 'session-3'};
  const gate = {index: 0, operation_id: 'b'.repeat(32), operation: 'submission', status: 'published', base_version: 'v1',
    restored_from: null, version: 'v2', submission: markup, session: 'session-3', from_drafts: [archived.id],
    from_drafts_omitted: 1, diagnostics: []};
  const schema = contracts.SPECTATOR_VIEW;
  const sources = {schema, items: [{label: 'fixture'}], total: 1, next: null, limit: 500};
  let digest = 'a'.repeat(64);
  const pages = [];
  try {
    await S.ready(page);
    await page.evaluate(() => { window.curatorPauseButton = document.getElementById('pause'); });
    await page.setRequestInterception(true);
    page.on('request', request => {
      const url = new URL(request.url());
      const route = url.pathname.split('/').at(-1);
      let body, status = 200;
      if (route === 'draft-sources' || route === 'result-sources') body = sources;
      if (route === 'drafts') {
        const after = +url.searchParams.get('after'), snapshot = url.searchParams.get('snapshot');
        pages.push({after, snapshot});
        if (snapshot && snapshot !== digest) {
          status = 409;
          body = {schema, error: 'source_changed', detail: ''};
        } else {
          body = {schema, source: 'fixture', source_status: 'available', snapshot: {sha256: digest, bytes: 300},
            items: [after ? archived : active], total: 26, next: after ? null : 25, limit: 25};
        }
      }
      if (route === 'results') body = {schema, source: 'fixture', source_status: 'available', snapshot: {sha256: digest, bytes: 100},
        items: [gate], total: 1, next: null, limit: 25};
      if (body) return request.respond({status, contentType: 'application/json', body: JSON.stringify(body)});
      return request.continue();
    });
    await page.click('#all-runs-btn');
    await go(page, '#runs/archive');
    const nav = '#archive-nav';
    const drafts = '[data-curator-draft-source]';
    const row = '.curator-source-view button.link';
    const press = async selector => { await page.focus(selector); await page.keyboard.press('Enter'); };
    const button = async name => {
      await page.evaluate(n => Array.from(document.querySelectorAll('.curator-source-view button')).find(b => b.textContent === n).focus(), name);
      await page.keyboard.press('Enter');
    };
    await page.waitForSelector(`${nav} a[href="#runs/archive/curator-drafts"]`);
    assert.match(await text(page, '.curator-records'), /Operator curator sources cover the whole lineage/);
    assert.equal(await page.$(`${nav} a[href="#runs/archive/sessions"]`), null, 'an unconfigured source stays hidden');
    await press(`${nav} a[href="#runs/archive/curator-drafts"]`);
    await page.waitForSelector(drafts);
    await S.until(page, () => Array.from(document.querySelector('[data-curator-draft-source]')?.options || []).some(o => o.value === 'fixture'));
    await page.focus(drafts);
    await page.keyboard.press('ArrowDown');
    await S.until(page, () => document.querySelector('[data-curator-draft-status]')?.textContent.includes('available'));
    await S.until(page, () => document.querySelector('.curator-source-view button.link'));
    await press(row);
    await S.until(page, () => document.activeElement?.hasAttribute('data-curator-draft-detail'));
    assert.match(await text(page, '.curator-source-view table'), /open-draft\s+Active\s+open\s+2/);
    assert.match(await text(page, '.curator-source-view'), /Snapshot SHA-256: a{64} · 300 manifest bytes/);
    const detail = await text(page, '[data-curator-draft-detail]');
    assert.ok(detail.includes(markup) && detail.includes('session-2') && detail.includes('session-1, session-2'));
    assert.equal(await page.$('[data-curator-draft-detail] img'), null);
    digest = 'c'.repeat(64);
    await button('Next drafts');
    await S.until(page, () => document.querySelector('[data-curator-draft-error]')?.textContent.includes('Source changed'));
    assert.deepEqual(pages.at(-1), {after: 25, snapshot: 'a'.repeat(64)});
    assert.equal(await page.$('.curator-source-view table'), null);
    await button('Refresh drafts');
    await S.until(page, () => document.querySelector('.curator-source-view table'));
    assert.equal(await page.$eval(drafts, n => document.activeElement === n), true);
    await button('Next drafts');
    await S.until(page, () => document.querySelector('.curator-source-view table')?.textContent.includes('promoted-draft'));
    assert.deepEqual(pages.at(-1), {after: 25, snapshot: digest});
    await press(row);
    assert.match(await text(page, '.curator-source-view table'), /promoted-draft\s+Archived\s+promoted/);
    assert.match(await text(page, '[data-curator-draft-detail]'), /Promoted by session\s+session-3/);
    await press(`${nav} a[href="#runs/archive/results"]`);
    await page.waitForSelector('[data-curator-source]');
    await page.select('[data-curator-source]', 'fixture');
    await S.until(page, () => document.querySelector('.curator-source-view button.link'));
    await press(row);
    await S.until(page, () => document.activeElement?.hasAttribute('data-curator-detail'));
    assert.match(await text(page, '[data-curator-detail]'), /From drafts\s+promoted-draft · 1 more omitted/);
    assert.equal(await page.$('[data-curator-detail] img'), null);
    assert.equal(await page.evaluate(() => window.curatorExecuted), undefined);
    assert.equal(await S.overflow(page), 0);
    assert.equal(await page.$eval('#pause', n => n === window.curatorPauseButton && !n.disabled), true);
    assert.equal(await page.$eval('#frame', n => !n.hidden && n.naturalWidth > 0), true);
    await press('#pause');
    await S.until(page, () => !document.getElementById('sheet').hidden);
    await press('#sheetcancel');
    await S.until(page, () => document.getElementById('sheet').hidden);
    assert.deepEqual(page.problems.filter(p => p !== 'http 409: /api/view/curator-sources/drafts'), []);
  } finally { await page.close(); }
});

test('curator results select and show escaped recorded detail on a phone', {timeout: 30000}, async () => {
  const page = await openPage(`${fx.url}#watch`, {width: 390, height: 900, mobile: true});
  const digest = 'a'.repeat(64);
  const row = {index: 0, operation_id: 'b'.repeat(32), operation: 'submission', status: 'unknown', base_version: 'v1',
    restored_from: null, version: null, submission: '<img src=x onerror=window.curatorExecuted=true>', session: 'session',
    diagnostics: ['<b>recorded diagnostic'], diagnostics_omitted: 0};
  try {
    await S.ready(page);
    await page.setRequestInterception(true);
    page.on('request', request => {
      const url = new URL(request.url());
      const body = url.pathname.endsWith('/curator-sources/result-sources') ? {schema: contracts.SPECTATOR_VIEW, items: [{label: 'fixture'}], total: 1, next: null, limit: 500}
        : url.pathname.endsWith('/curator-sources/results') ? {schema: contracts.SPECTATOR_VIEW, source: 'fixture', source_status: 'available', snapshot: {sha256: digest, bytes: 123}, items: [row], total: 1, next: null, limit: 25} : null;
      if (body) request.respond({status: 200, contentType: 'application/json', body: JSON.stringify(body)});
      else request.continue();
    });
    await go(page, '#runs/archive/results');
    await S.until(page, () => Array.from(document.querySelector('[data-curator-source]')?.options || []).some(o => o.value === 'fixture'));
    await page.select('[data-curator-source]', 'fixture');
    await S.until(page, () => document.querySelector('.curator-source-view table.data button.link'));
    await page.focus('.curator-source-view table.data button.link');
    await page.keyboard.press('Enter');
    await S.until(page, () => document.querySelector('[data-curator-detail]'));
    const body = await page.$eval('[data-curator-detail]', n => n.innerText);
    assert.match(body, /unknown/); assert.ok(body.includes(row.submission)); assert.ok(body.includes(row.diagnostics[0]));
    assert.equal(await page.evaluate(() => window.curatorExecuted), undefined);
    assert.equal(await S.overflow(page), 0);
    await S.until(page, () => document.activeElement?.hasAttribute('data-curator-detail'));
    await S.shot(page, 'curator-results-phone');
    await page.select('[data-curator-source]', '');
    await S.until(page, () => !document.querySelector('[data-curator-detail]'));
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('curator runner status shows a present, a missing and a partly written file as such', {timeout: 60000}, async () => {
  const page = await openPage(`${fx.url}#watch`, {width: 390, height: 900, mobile: true});
  const op = seq => ({actor_id: 'actor-a', op_seq: seq, operation: `op-${seq}`});
  const status = {session: 'run', state: 'polling', updated_wall: 1700000002, status_schema: contracts.CURATOR_RUNNER_STATUS,
    covered_prefix: {settled_through: 30, end: op(25), restore: {seq: 3, wall: 1700000001, target_version: 3}},
    examined_ops: 25, unconfirmed_ops: 'unknown', unexamined_ops: 5, latest_version: 3, publication_count: 3, baseline_published: false,
    drain: {state: 'draining', target_settled_through: 30, target_last_operation: op(30), deadline_wall: 1700000100, examined_ops: 25, confirmed_covered_ops: 20},
    hygiene: {state: 'waiting', last_version: null, pending_count: 1}, rate_breaker: {state: 'half_open', failures: 1, open_until_wall: null}};
  let state = 'available';
  const asked = [];
  try {
    await S.ready(page);
    await page.setRequestInterception(true);
    page.on('request', async request => {
      const url = new URL(request.url());
      if (!url.pathname.endsWith('/curator')) return request.continue();
      asked.push(url.pathname);
      const body = await (await fetch(request.url())).json();
      body.runner = {source_status: state, read_wall: 1700000003, snapshot: state === 'missing' ? null : {sha256: 'a'.repeat(64), bytes: state === 'available' ? 900 : 40},
        status: state === 'available' ? status : null};
      request.respond({status: 200, contentType: 'application/json', body: JSON.stringify(body)});
    });
    await go(page, '#curator');
    await S.until(page, () => /Coverage & runner/.test(document.getElementById('cur-runner')?.innerText || '') && /polling/.test(document.getElementById('cur-runner').innerText));
    assert.ok(asked.every(p => p === `/api/view/run/${S.SESSIONS.ceil09}/curator`), 'the selected run\'s own curator is asked for');
    assert.match(await flat(page, '#cur-runner'), /Examined 25 operations Unexamined 5 operations Latest version v3 → Memory Publications 3 Rate breaker half_open · 1 failures/);
    assert.equal(await page.$('#cur-limits-none'), null);
    await page.click('#cur-wal > summary');
    await S.until(page, () => document.querySelector('#cur-wal .runnerbox'));
    await page.$eval('#cur-wal .runnerbox', d => { d.open = true; });
    await S.until(page, () => document.querySelector('[data-runner-facts]'));
    const facts = await page.$$eval('[data-runner-facts] dt', dts => Object.fromEntries(dts.map(dt => [dt.textContent, dt.nextElementSibling.textContent])));
    assert.match(facts['Covered prefix ends at'], /actor-a · operation 25 \(op-25\) of 30 settled · restore 3 to v3 at 2023-11-14T22:13:21Z/);
    assert.equal(facts['Examined operations'], '25');
    assert.equal(facts['Unconfirmed operations'], 'unknown');
    assert.equal(facts['Unexamined operations'], '5');
    assert.equal(facts['Latest version'], 'v3 · 3 publications');
    assert.equal(facts['Baseline published'], 'no');
    assert.equal(facts['Drain'], 'draining · target 30 settled · 20 confirmed covered of 25 examined');
    assert.equal(facts['Rate breaker'], 'half_open · 1 failures');
    assert.equal(await S.overflow(page), 0);
    await S.shot(page, 'curator-runner-status-phone');
    // The card stays mounted; each later poll alone must clear the figures.
    await page.$eval('#cur-runner', n => { n.dataset.kept = 'yes'; });
    for (const [next, words] of [['missing', 'missing'], ['malformed', 'partly written']]) {
      state = next;
      await S.until(page, t => document.querySelector('#cur-runner [data-runner-status]')?.textContent.includes(t), words, 15000);
      assert.equal(await page.$eval('#cur-runner', n => n.dataset.kept), 'yes', 'the card was not remounted');
      assert.equal(await page.$('[data-runner-facts]'), null, `${next} shows no figures`);
      assert.doesNotMatch(await text(page, '#cur-runner'), /Unexamined|Latest version|Publications|Examined/);
      await S.shot(page, `curator-runner-status-${next}`);
    }
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('curator paging and refresh keep empty, changed and failed sources distinct', {timeout: 45000}, async () => {
  const page = await openPage(`${fx.url}#watch`);
  const rows = '.curator-source-view table.data';
  let digest = 'a'.repeat(64), fail = true, failedRequests = 0;
  const labels = ['first', 'empty', 'missing', 'malformed', 'failed', ...Array.from({length: 495}, (_, i) => `extra-${i}`)];
  const row = {index: 0, operation_id: 'b'.repeat(32), operation: 'restore', status: 'unchanged', base_version: 'v2',
    restored_from: 'v0', version: 'v2', submission: null, session: null, diagnostics: [], diagnostics_omitted: 0};
  try {
    await S.ready(page);
    page.on('request', request => {
      const url = new URL(request.url());
      let body, status = 200;
      if (url.pathname.endsWith('/curator-sources/result-sources')) {
        const later = url.searchParams.get('after') === '500';
        body = {schema: contracts.SPECTATOR_VIEW, items: (later ? ['last'] : labels).map(label => ({label})), total: 501, next: later ? null : 500, limit: 500};
      } else if (url.pathname.endsWith('/curator-sources/results')) {
        const source = url.searchParams.get('source'), old = url.searchParams.get('snapshot');
        if (source === 'failed' && fail) { failedRequests++; status = 503; body = {viewer: 'unavailable'}; }
        else if (old && old !== digest) { status = 409; body = {schema: contracts.SPECTATOR_VIEW, error: 'source_changed'}; }
        else {
          const state = ['empty', 'missing', 'malformed'].includes(source) ? source : 'available';
          body = {schema: contracts.SPECTATOR_VIEW, source, source_status: state, snapshot: ['missing'].includes(source) ? null : {sha256: digest, bytes: 123},
            items: state === 'available' ? [row] : [], total: state === 'available' ? 1 : 0, next: null, limit: 25};
        }
      }
      if (body) request.respond({status, contentType: 'application/json', body: JSON.stringify(body)});
      else request.continue();
    });
    await page.setRequestInterception(true);
    await go(page, '#runs/archive/results');
    await S.until(page, () => Array.from(document.querySelector('[data-curator-source]')?.options || []).some(o => o.value === 'first'));
    await page.select('[data-curator-source]', 'first');
    await S.until(page, s => document.querySelector(`${s} button.link`), rows);
    await click(page, `${rows} button.link`);
    await S.until(page, () => document.querySelector('[data-curator-detail]'));
    await S.shot(page, 'curator-results-desktop');
    digest = 'c'.repeat(64);
    await S.until(page, () => document.querySelector('[data-curator-error]')?.textContent.includes('Source changed'));
    assert.equal(await page.$('[data-curator-detail]'), null);
    assert.equal(await page.$(rows), null);
    const press = name => page.evaluate(n => Array.from(document.querySelectorAll('button')).find(b => b.textContent === n).click(), name);
    await press('Refresh results');
    await S.until(page, () => document.querySelector('[data-curator-status]')?.textContent.includes('available'));
    assert.equal(await page.$('[data-curator-detail]'), null);
    await page.select('[data-curator-source]', 'empty');
    await S.until(page, () => document.querySelector('[data-curator-status]')?.textContent.includes('contains no results'));
    for (const source of ['missing', 'malformed']) {
      await page.select('[data-curator-source]', source);
      await S.until(page, label => document.querySelector('[data-curator-status]')?.textContent.includes(label), source);
      assert.equal(await page.$(rows), null);
    }
    page.expect503 = true;
    await page.select('[data-curator-source]', 'failed');
    await S.until(page, () => document.querySelector('[data-curator-error]')?.textContent.includes('Viewer unavailable'));
    const before = failedRequests;
    fail = false;
    await press('Refresh results');
    await S.until(page, () => document.querySelector('[data-curator-status]')?.textContent.includes('available'), null, 2000);
    assert.equal(failedRequests, before);
    assert.equal(await page.evaluate(() => document.activeElement?.hasAttribute('data-curator-source')), true);
    page.expect503 = false;
    await page.select('[data-curator-source]', 'first');
    await S.until(page, s => document.querySelector(`${s} button.link`), rows);
    await click(page, `${rows} button.link`);
    await press('Next sources');
    await S.until(page, () => Array.from(document.querySelector('[data-curator-source]')?.options || []).some(o => o.value === 'last'));
    assert.equal(await page.$eval('[data-curator-source]', n => n.value), '');
    assert.equal(await page.$('[data-curator-detail]'), null);
    assert.equal(await page.$('[data-curator-status]'), null);
    assert.deepEqual(page.problems.filter(p => !p.startsWith('http 409: /api/view/curator-sources/results')), []);
  } finally { await page.close(); }
});

test('curator session selects a receipt and resets detail when its snapshot changes', {timeout: 30000}, async () => {
  const page = await openPage(`${fx.url}#watch`, {width: 390, height: 900, mobile: true});
  const digest = 'a'.repeat(64), rows = '.curator-source-view table.data';
  const row = {index: 0, operation_id: 'b'.repeat(32), operation: 'submission', status: 'unknown', base_version: 'v1',
    restored_from: null, version: null, submission: 's', session: 'session', diagnostics: [], diagnostics_omitted: 0};
  let changed = false;
  try {
    await S.ready(page);
    await page.setRequestInterception(true);
    page.on('request', request => {
      const url = new URL(request.url());
      if (url.pathname.endsWith('/curator-sources/session-sources')) return request.respond({status: 200, contentType: 'application/json', body: JSON.stringify({schema: contracts.SPECTATOR_VIEW, items: [{label: 'receipt'}], total: 1, next: null, limit: 500})});
      if (url.pathname.endsWith('/curator-sources/session')) {
        if (changed && url.searchParams.has('snapshot')) return request.respond({status: 409, contentType: 'application/json', body: JSON.stringify({schema: contracts.SPECTATOR_VIEW, error: 'source_changed'})});
        return request.respond({status: 200, contentType: 'application/json', body: JSON.stringify({schema: contracts.SPECTATOR_VIEW, source: 'receipt', source_status: 'available', snapshot: {sha256: digest, bytes: 20}, header: {id: 's1', inputs: {session_kind: 'admission'}, pinned: {}, budgets: {cap_usd: '2'}, lifecycle: {state: 'sealed'}, resources: {}, published_after: 'v1'}, drafts: null, items: [row], total: 1, next: null, limit: 25})});
      }
      request.continue();
    });
    await go(page, '#runs/archive/sessions');
    await S.until(page, () => Array.from(document.querySelector('[data-session-source]')?.options || []).some(o => o.value === 'receipt'));
    await page.select('[data-session-source]', 'receipt');
    await S.until(page, s => document.querySelector(`${s} button.link`), rows);
    await page.focus(`${rows} button.link`); await page.keyboard.press('Enter');
    await S.until(page, () => document.activeElement?.hasAttribute('data-session-detail'));
    assert.match(await page.$eval('#app', n => n.innerText), /No collection report recorded/);
    assert.equal(await S.overflow(page), 0);
    await S.shot(page, 'curator-session-phone');
    changed = true;
    await S.until(page, () => Array.from(document.querySelectorAll('[role=alert]')).some(n => n.textContent.includes('Source changed')), null, 8000);
    assert.equal(await page.$('[data-session-detail]'), null);
    assert.deepEqual(page.problems.filter(p => !p.startsWith('http 409: /api/view/curator-sources/session')), []);
  } finally { await page.close(); }
});

test('Watch Fit mode never crops a 960x640 canvas, keeps stage badge off canvas, closes keys on Escape, and inerts story behind inspector (#1064)', {timeout: 30000}, async () => {
  const page = await openPage(`${fx.url}#watch`, {width: 1280, height: 800});
  try {
    await S.ready(page);
    await S.until(page, () => document.getElementById('feed') && !document.getElementById('feed').hidden);
    // Simulate a real 960x640 CDDA frame on the canvas and verify Fit + Wide+Fit keep the canvas inside .player-view.
    const measure = () => page.evaluate(() => {
      const c = document.getElementById('feed'), v = document.querySelector('.player-view'), b = document.querySelector('.stagetop');
      c.width = 960; c.height = 640;
      const cr = c.getBoundingClientRect(), vr = v.getBoundingClientRect(), br = b.getBoundingClientRect();
      return {cw: cr.width, ch: cr.height, vw: vr.width, vh: vr.height, cTop: cr.top, cBottom: cr.bottom, vTop: vr.top, vBottom: vr.bottom, bTop: br.top, bBottom: br.bottom};
    });
    const fit = await measure();
    assert.ok(fit.ch <= fit.vh + 0.5 && fit.cw <= fit.vw + 0.5, `Fit canvas (${fit.cw}x${fit.ch}) must stay inside .player-view (${fit.vw}x${fit.vh})`);
    assert.ok(fit.cTop >= fit.vTop - 0.5 && fit.cBottom <= fit.vBottom + 0.5, 'Fit canvas must not crop vertically');
    assert.ok(fit.bTop >= fit.cBottom - 0.5, `.stagetop (top=${fit.bTop}) must not overlap canvas (bottom=${fit.cBottom})`);
    await page.click('#feed-wide');
    const wide = await measure();
    assert.ok(wide.ch <= wide.vh + 0.5 && wide.cw <= wide.vw + 0.5, `Wide+Fit canvas (${wide.cw}x${wide.ch}) must stay inside .player-view (${wide.vw}x${wide.vh})`);
    await page.click('#feed-wide');
    // Keyboard shortcuts popover closes on Escape.
    await page.click('details.keys > summary');
    await S.until(page, () => document.querySelector('details.keys')?.open === true);
    await page.keyboard.press('Escape');
    await S.until(page, () => document.querySelector('details.keys')?.open === false);
    // Opening Step Inspector inerts the underlying story list; closing restores it.
    await page.click('#story .inspect');
    await S.until(page, () => !!document.getElementById('inspector'));
    await S.until(page, () => document.querySelector('section.story')?.inert === true);
    await page.keyboard.press('Escape');
    await S.until(page, () => !document.getElementById('inspector'));
    await S.until(page, () => document.querySelector('section.story')?.inert === false);
    // Opening Source is a popover: the bar keeps its height, so .ctl never wraps onto a second line; Escape dismisses it.
    const barHeight = await page.evaluate(() => document.querySelector('header.ctl').getBoundingClientRect().height);
    await page.click('details.src-details > summary');
    await S.until(page, () => document.querySelector('details.src-details')?.open === true);
    const pillsOk = await page.evaluate(() => {
      const box = document.querySelector('#viewer-facts').getBoundingClientRect();
      return ['#pill-spend', '#pill-context', '#pill-curator'].every(sel => {
        const el = document.querySelector(sel);
        if (!el) return true;
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.left >= box.left - 1 && r.right <= box.right + 1 && r.right <= window.innerWidth + 1;
      });
    });
    assert.equal(pillsOk, true, 'live header pills must not clip when Source is open');
    assert.equal(await page.evaluate(() => document.querySelector('header.ctl').getBoundingClientRect().height), barHeight, 'Source must not wrap the bar');
    await page.keyboard.press('Escape');
    await S.until(page, () => document.querySelector('details.src-details')?.open === false);
    assert.equal(await S.overflow(page), 0);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('A poll that starts while a jump is pending never joins its tail page to the jumped window (#1191)', {timeout: 60000}, async () => {
  // Pass 4 R2 #7: the jump's page is held until a poll has started its tail read from the old window; the jump lands
  // first and the tail page second. The tail page belongs to the window the poll started from, so it is dropped.
  let total = 3000, holdJump = null, holdTail = null, releaseJump, releaseTail;
  const page = await openPage(`${fx.url}#watch`, {width: 1440});
  try {
    await S.ready(page);
    const session = await page.evaluate(async () => (await import('/app/data.js')).store.runId);
    const step = seq => ({seq, decision: seq, wall: 1793940000 + seq, kind: 'input', mode: 'in_play', game_time: null, source_id: null,
      frame_changed: null, dollars: 0, keys: ['key:j'], frame_availability: null});
    await page.setRequestInterception(true);
    page.on('request', async request => {
      const url = new URL(request.url());
      if (!url.pathname.startsWith(`/api/view/run/${session}/`)) return request.continue();
      const tail = url.pathname.slice(`/api/view/run/${session}/`.length), q = url.searchParams;
      if (tail === 'summary') {
        const body = await (await fetch(request.url())).json();
        return request.respond({status: 200, contentType: 'application/json', body: JSON.stringify({...body, latest_step_seq: total})});
      }
      if (tail !== 'steps') return request.continue();
      const limit = Number(q.get('limit') || 100);
      let first, last;
      if (q.get('before')) { last = Math.min(total, Number(q.get('before')) - 1); first = Math.max(1, last - limit + 1); }
      else { first = Number(q.get('after') || 0) + 1; last = Math.min(total, first + limit - 1); }
      if (holdJump && !q.get('before') && first < 1000) await holdJump;          // the jump's page
      if (holdTail && !q.get('before') && first > 3000) await holdTail;          // a poll's tail read from the old window
      const items = [];
      for (let seq = first; seq <= last; seq++) items.push(step(seq));
      return request.respond({status: 200, contentType: 'application/json', body: JSON.stringify({schema: contracts.SPECTATOR_VIEW, items, limit,
        next: last < total && items.length ? last : null, previous: first > 1 && items.length ? first : null,
        first_seq: 1, last_seq: total, total, amended_through: 0})});
    });
    await page.evaluate(async () => { const d = await import('/app/data.js'); d.set({steps: [], stepsExtent: null}); });
    await S.until(page, async () => { const {store} = await import('/app/data.js'); return store.steps.at(-1)?.seq === 3000; });
    holdJump = new Promise(resolve => { releaseJump = resolve; });
    holdTail = new Promise(resolve => { releaseTail = resolve; });
    total = 3100;
    await page.evaluate(async () => { (await import('/app/data.js')).setCursorSeq(60); });
    // Wait until a poll has asked for the tail of the old window, then let the jump land before the tail page.
    await S.until(page, async () => (await import('/app/data.js')).store.cursor === 60);
    await new Promise(resolve => setTimeout(resolve, 2500));
    releaseJump();
    await S.until(page, async () => { const {store} = await import('/app/data.js'); return store.steps[0]?.seq <= 60 && store.steps.at(-1)?.seq >= 60; });
    releaseTail();
    holdJump = holdTail = null;
    await new Promise(resolve => setTimeout(resolve, 2500));
    const seqs = await page.evaluate(async () => (await import('/app/data.js')).store.steps.map(s => s.seq));
    assert.ok(seqs.includes(60) && seqs.every((seq, i) => i === 0 || seq === seqs[i - 1] + 1), `a contiguous window around 60: ${seqs.slice(0, 3)}…${seqs.slice(-3)}`);
    assert.ok(seqs.at(-1) < 3000, `no tail page joined: ${seqs.at(-1)}`);
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

test('Watch holds a bounded step window of a long run, pages across its edges, and shows an evicted frame as evicted (#1191)', {timeout: 60000}, async () => {
  // A run of TOTAL steps (more than the window), served by sequence with the `spectator-view/9` step page: `after` or
  // `before`, the run's extent and `amended_through`. A frame evicted after its step loaded arrives as an amendment.
  const TOTAL = 9000, png = fs.readFileSync(path.join(__dirname, 'fixtures/spectator/frame.png'));
  let total = TOTAL, amended = 0, evictedSeq = null;
  const served = [], frames = [];
  const page = await openPage(`${fx.url}#watch`, {width: 1440});
  try {
    await S.ready(page);
    const session = await page.evaluate(async () => (await import('/app/data.js')).store.runId);
    const step = seq => ({seq, decision: seq, wall: 1793940000 + seq, kind: 'input', mode: 'in_play', game_time: null, source_id: `${session}-${seq}`,
      frame_changed: true, dollars: 0, keys: ['key:j'], frame_availability: seq === evictedSeq ? 'evicted' : 'retained'});
    await page.setRequestInterception(true);
    page.on('request', async request => {
      const url = new URL(request.url());
      if (!url.pathname.startsWith(`/api/view/run/${session}/`)) return request.continue();
      const tail = url.pathname.slice(`/api/view/run/${session}/`.length), q = url.searchParams;
      const reply = body => request.respond({status: 200, contentType: 'application/json', body: JSON.stringify({schema: contracts.SPECTATOR_VIEW, ...body})});
      if (tail === 'summary') {
        const body = await (await fetch(request.url())).json();
        return request.respond({status: 200, contentType: 'application/json', body: JSON.stringify({...body, latest_step_seq: total, started_wall: 1793940001})});
      }
      if (tail === 'steps') {
        const limit = Number(q.get('limit') || 100);
        let first, last;
        if (q.get('before')) { last = Math.min(total, Number(q.get('before')) - 1); first = Math.max(1, last - limit + 1); }
        else { first = Number(q.get('after') || 0) + 1; last = Math.min(total, first + limit - 1); }
        served.push([q.get('before') ? 'before' : 'after', first, last]);
        const items = [];
        for (let seq = first; seq <= last; seq++) items.push(step(seq));
        return reply({items, limit, next: last < total && items.length ? last : null, previous: first > 1 && items.length ? first : null,
          first_seq: 1, last_seq: total, total, amended_through: amended});
      }
      if (tail.startsWith('frame-amendments')) {
        const after = Number(q.get('after') || 0);
        return reply({items: amended > after ? [{amended, seq: evictedSeq, source_id: `${session}-${evictedSeq}`, frame_availability: 'evicted'}] : [],
          limit: 500, amended_through: amended, next: null});
      }
      const frame = /^frame\/(.+)$/.exec(tail);
      if (frame) {
        frames.push(decodeURIComponent(frame[1]));
        return request.respond({status: 200, contentType: 'image/png', body: png});
      }
      return request.continue();
    });
    const data = () => page.evaluate(async () => {
      const {store} = await import('/app/data.js');
      return {length: store.steps.length, first: store.steps[0]?.seq, last: store.steps.at(-1)?.seq, extent: store.stepsExtent, cursor: store.cursor};
    });
    // A new selection reads the newest page only: never the whole history.
    await page.evaluate(async () => { const d = await import('/app/data.js'); d.set({steps: [], stepsExtent: null}); });
    await S.until(page, async () => { const {store} = await import('/app/data.js'); return store.steps.at(-1)?.seq === 9000; });
    let held = await data();
    assert.ok(held.length <= 2000 && held.last === TOTAL && held.extent.total === TOTAL, JSON.stringify(held));
    assert.ok(!served.some(([kind, first]) => kind === 'after' && first === 1), 'the first page is never step 1 of a long run');
    // The run grows by far more than the window while followed: the window keeps the newest 2,000 steps.
    total = TOTAL + 3500;
    await S.until(page, async () => { const {store} = await import('/app/data.js'); return store.steps.at(-1)?.seq === 12500; }, null, 20000);
    held = await data();
    assert.equal(held.length, 2000);
    assert.equal(held.first, 12500 - 1999);
    // A jump into history reads the page around the step, and the window stays bounded.
    await scrub(page, 5000);
    await S.until(page, async () => { const {store} = await import('/app/data.js'); return store.steps[0]?.seq <= 5000 && store.steps.at(-1)?.seq >= 5000; });
    held = await data();
    assert.ok(held.length <= 2000 && held.cursor === 5000 && held.first > 1 && held.last < 12500, JSON.stringify(held));
    assert.match(await flat(page, '#tl-position'), /of 12,500$/);
    // Stepping back past the window's first step reads the page before it.
    await scrub(page, held.first);
    await S.until(page, first => new RegExp(`Step ${first}(?!\\d)`).test(document.getElementById("playinfo")?.innerText || ""), held.first);
    assert.equal(await page.$eval('#feed-back', b => b.disabled), false, 'the first step of the window is not the run\'s first');
    await click(page, '#feed-back');
    await S.until(page, first => new RegExp(`Step ${first - 1}(?!\\d)`).test(document.getElementById("playinfo")?.innerText || ""), held.first);
    const back = await data();
    assert.ok(back.first < held.first && back.length <= 2000 && back.cursor === held.first - 1, JSON.stringify(back));
    // The run kept growing meanwhile; a window in history stays where it is.
    assert.ok(back.last < 12500);
    // A frame on screen that is evicted after its step loaded is shown as evicted, and is never requested again.
    await scrub(page, 60);
    await S.until(page, () => /step 60 /.test(document.getElementById('feed-meta')?.innerText || ''));
    const before = frames.length;
    evictedSeq = 60; amended = 1;
    await S.until(page, () => document.getElementById('feed-unavailable')?.dataset.availability === 'evicted', null, 15000);
    assert.match(await flat(page, '#feed-evicted'), /^Frame evicted: step 60's pixels were reclaimed/);
    assert.equal(await page.$('#feed-retained'), null, 'an evicted frame is not a failed decode');
    assert.equal(await page.$eval('#feed', c => c.hidden), true, 'no other frame is shown in its place');
    await scrub(page, 61);
    await S.until(page, () => /step 61 /.test(document.getElementById('feed-meta')?.innerText || ''));
    await scrub(page, 60);
    await S.until(page, () => document.getElementById('feed-unavailable')?.dataset.availability === 'evicted');
    assert.ok(!frames.slice(before).includes(`${session}-60`), 'the evicted frame was not requested after its amendment');
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});

for (const finalized of [false, true]) test(finalized
  ? 'A delayed jump refetches its page after finalization resets the amendment watermark (#1191)'
  : 'A delayed jump page read before an applied eviction never shows that frame as retained again (#1191)', {timeout: 60000}, async () => {
  // Hold a navigation page with step 60's retained frame until a poll applies its eviction. In the finalized case
  // the new record already has the eviction in the step page and has no live amendments to return.
  const png = fs.readFileSync(path.join(__dirname, 'fixtures/spectator/frame.png'));
  const total = 3000;
  let amended = 0, evictedSeq = null, holdJump = null, releaseJump, jumpReads = 0;
  const page = await openPage(`${fx.url}#watch`, {width: 1440});
  try {
    await S.ready(page);
    const session = await page.evaluate(async () => (await import('/app/data.js')).store.runId);
    const step = seq => ({seq, decision: seq, wall: 1793940000 + seq, kind: 'input', mode: 'in_play', game_time: null, source_id: `${session}-${seq}`,
      frame_changed: true, dollars: 0, keys: ['key:j'], frame_availability: seq === evictedSeq ? 'evicted' : 'retained'});
    await page.setRequestInterception(true);
    page.on('request', async request => {
      const url = new URL(request.url());
      if (!url.pathname.startsWith(`/api/view/run/${session}/`)) return request.continue();
      const tail = url.pathname.slice(`/api/view/run/${session}/`.length), q = url.searchParams;
      const reply = body => request.respond({status: 200, contentType: 'application/json', body: JSON.stringify({schema: contracts.SPECTATOR_VIEW, ...body})});
      if (tail === 'summary') {
        const body = await (await fetch(request.url())).json();
        return request.respond({status: 200, contentType: 'application/json', body: JSON.stringify({...body, latest_step_seq: total, started_wall: 1793940001})});
      }
      if (tail === 'steps') {
        const limit = Number(q.get('limit') || 100);
        let first, last;
        if (q.get('before')) { last = Math.min(total, Number(q.get('before')) - 1); first = Math.max(1, last - limit + 1); }
        else { first = Number(q.get('after') || 0) + 1; last = Math.min(total, first + limit - 1); }
        const items = [];
        for (let seq = first; seq <= last; seq++) items.push(step(seq));
        const body = {items, limit, next: last < total && items.length ? last : null, previous: first > 1 && items.length ? first : null,
          first_seq: 1, last_seq: total, total, amended_through: amended};        // read now, answered later when held
        if (!q.get('before') && first < 1000 && limit === 500) {
          jumpReads++;
          if (holdJump) await holdJump;
        }
        return reply(body);
      }
      if (tail.startsWith('frame-amendments')) {
        const after = Number(q.get('after') || 0);
        return reply({items: amended > after ? [{amended, seq: evictedSeq, source_id: `${session}-${evictedSeq}`, frame_availability: 'evicted'}] : [],
          limit: 500, amended_through: amended, next: null});
      }
      if (/^frame\//.test(tail)) return request.respond({status: 200, contentType: 'image/png', body: png});
      return request.continue();
    });
    await page.evaluate(async () => { const d = await import('/app/data.js'); d.set({steps: [], stepsExtent: null}); });
    await S.until(page, async () => { const {store} = await import('/app/data.js'); return store.steps.at(-1)?.seq === 3000; });
    holdJump = new Promise(resolve => { releaseJump = resolve; });
    await page.evaluate(async () => { (await import('/app/data.js')).setCursorSeq(60); });
    for (let wait = 0; !jumpReads && wait < 100; wait++) await new Promise(resolve => setTimeout(resolve, 50));
    assert.equal(jumpReads, 1, 'the jump page was read before the eviction');
    evictedSeq = 60; amended = 1;
    await S.until(page, async () => (await import('/app/data.js')).store.amendedThrough === 1, null, 15000);
    if (finalized) amended = 0;
    releaseJump();
    holdJump = null;
    await S.until(page, async () => { const {store} = await import('/app/data.js'); return store.steps[0]?.seq <= 60 && store.steps.at(-1)?.seq >= 60; });
    const availability = () => page.evaluate(async () => (await import('/app/data.js')).store.steps.find(s => s.seq === 60)?.frame_availability);
    assert.equal(await availability(), 'evicted');
    assert.equal(jumpReads, finalized ? 2 : 1);
    assert.equal(await page.evaluate(async () => (await import('/app/data.js')).store.amendedThrough), finalized ? 0 : 1);
    await S.until(page, () => document.getElementById('feed-unavailable')?.dataset.availability === 'evicted', null, 15000);
    await new Promise(resolve => setTimeout(resolve, 2500));         // later polls keep it evicted
    assert.equal(await availability(), 'evicted');
    assert.deepEqual(page.problems, []);
  } finally { await page.close(); }
});
