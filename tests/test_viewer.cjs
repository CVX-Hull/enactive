// Viewer tabs against production routes, source files and SQLite projections.
const {test, before, after, afterEach} = require('node:test');
const assert = require('node:assert/strict');
const {CURATOR_RUNNER_STATUS, DELIVERED_KNOWLEDGE} = require('../web/app/contracts.js');
const S = require('./fixtures/spectator/support.cjs');

let fx, browser, page;
before(async () => { fx = await S.startFixture(); browser = await S.launch(); });
after(async () => {
  try { await browser?.close(); } finally { await fx?.stop(); }
});
afterEach(async () => {
  if (!page) return;
  const problems = page.problems;
  await page.close();
  page = null;
  assert.deepEqual(problems, []);
});

const open = async (options = {}) => {
  page = await S.open(browser, fx.url, options);
  await S.ready(page);
};
const text = selector => S.text(page, selector);
const go = (hash, selector) => S.go(page, hash, selector);
const disclosure = selector => page.$eval(selector, n => { n.open = true; });
const requests = async () => (await fx.state()).requests;

test('Watch replaces an opaque frame with same-size alpha-zero pixels over black', async () => {
  await open();
  const prefix = fx.sessions.live;
  const pixel = source => page.$eval(source, canvas => ({
    size: [canvas.width, canvas.height],
    rgba: Array.from(canvas.getContext('2d').getImageData(canvas.width - 1, canvas.height - 1, 1, 1).data),
  }));
  // The fixture's first capture is opaque red in the corner. The second has alpha zero there.
  await page.click('#story [data-jump="1"]');
  const first = `#feed[data-source-id="${prefix}-1"]`;
  await S.visible(page, first);
  const opaque = await pixel(first);
  assert.deepEqual(opaque.rgba, [255, 0, 0, 255]);

  await page.click('#backlive');
  const second = `#feed[data-source-id="${prefix}-4"]`;
  await S.visible(page, second);
  assert.deepEqual(await pixel(second), {size: opaque.size, rgba: [0, 0, 0, 255]});
});

test('Watch shows the verified flat plan with premises, recent closures and its commits', async () => {
  await open({width: 390, height: 800, mobile: true});
  const dock = '#working-state-dock';
  await S.visible(page, '#watch-plan-active');
  assert.match(await text('#watch-plan-active'), /active Fill the canteen at the stream\./);
  assert.match(await text('#watch-plan-commits'), /1 plan update · 1 cut/);
  await disclosure(`${dock} > details`);
  await S.visible(page, '[data-plan-sha]');
  assert.match(await text('[data-plan-progression]'), /r0 → r1 → r2/);
  assert.match(await text('[data-plan-sha]'), /^[a-f0-9]{64}$/);
  assert.equal(await text('[data-plan-aim]'), 'Establish clean water and shelter.');
  assert.equal(await text('.plan-situation'), 'Water is east of the trail.');
  assert.equal(await text('[data-plan-unchanged-cuts]'), '1');
  assert.equal(await text('[data-plan-item="p2"] [data-plan-abandon]'), 'The stream becomes inaccessible.');
  await disclosure('.plan-diff');
  assert.equal(await text('[data-plan-unchanged-cuts-before]'), '0');
  assert.equal(await text('[data-plan-unchanged-cuts-after]'), '1');
  assert.match(await text('[data-plan-item="p2"] [data-plan-progress]'), /3 decisions · 1 rewrite · 1 cut/);
  assert.match(await text('[data-plan-counts]'), /revision 2 · 2 items · 1 active · 1 parked · 1 recently closed · 1 cut/);
  // The active item comes first; its fact reference carries the premise the host's rules give it against v2.
  assert.deepEqual(await page.$$eval('[data-plan-item]', rows => rows.map(r => [r.dataset.planItem, r.dataset.status])),
    [['p2', 'active'], ['p3', 'parked']]);
  assert.equal(await text('[data-plan-ref="fact_id:fact-water"] [data-premise]'), 'ok');
  assert.match(await text('[data-plan-premise-basis]'), /knowledge v2 · 1 ok/);
  // Both rows show their readiness condition; the parked row shows how many cuts it has stayed parked.
  assert.equal(await text('[data-plan-item="p2"] [data-plan-ready]'), 'The stream is in reach.');
  assert.equal(await text('[data-plan-item="p3"] [data-plan-ready]'), 'The fog lifts.');
  assert.equal(await page.$eval('[data-plan-item="p3"] [data-plan-parked-cuts]', n => n.dataset.planParkedCuts), '1');
  assert.equal(await text('[data-plan-item="p3"] [data-plan-parked-cuts]'), '1 cut parked');
  assert.equal(await page.$('[data-plan-item="p2"] [data-plan-parked-cuts]'), null);
  assert.deepEqual(await page.$$('[data-plan-stop], [data-plan-recheck]'), []);
  assert.doesNotMatch(await text(dock), /Stop when|Recheck when|stop_when|recheck_when|parked_at_cut/);
  assert.match(await text('[data-plan-closed="p1"]'), /done Reach the trailhead\. p1 · before the last cut/);
  await page.select('[aria-label="Plan snapshot"]', '0');
  await S.visible(page, '[data-plan-source="opening"]');
  assert.equal(await text('.plan-situation'), 'At the trailhead.');

  await disclosure('#watch-plan-events');
  const history = '[data-plan-event="working-state-commit"]';
  await S.visible(page, history);
  assert.deepEqual(await page.$$eval(`${history} summary`, rows => rows.map(r => r.textContent.trim())),
    ['Plan commit · plan update r1', 'Plan commit · cut r2']);
  await disclosure(`${history}[data-cause="update_plan"]`);
  assert.match(await text(`${history}[data-cause="update_plan"]`), /Actor actor-1 Request ID request-2 Revision 1 Tool call call-plan/);
  for (const selector of [dock, '#story']) assert.doesNotMatch(await text(selector), /\b(?:undefined|NaN|null)\b|reflection|Board/i);
  const state = await fx.view('live', 'working-state');
  assert.deepEqual(state.commits.statuses.map(r => [r.revision, r.cause, r.status, r.included]),
    [[1, 'update_plan', 'verified', true], [2, 'cut', 'verified', true]]);
  assert.equal(await S.noOverflow(page), true);
  await S.shot(page, 'watch-plan-phone');
});

test('Watch catch-up distinguishes the recorded frame from the later plan without taking over live following', async () => {
  // R-REGRESSION: an update sharing the last picture can otherwise look like the action that produced it.
  await open({width: 390, height: 800, mobile: true});
  await S.visible(page, '#catch-up');
  await page.focus('#catch-up');
  await page.keyboard.press('Enter');
  await S.visible(page, '.return-review [data-change="1"]');
  const review = await text('.return-review');
  assert.match(review, /At the start · r0 \(1 item\).*r0 → r1.*p1 · marked done.*p2 · active.*Plan claim · Fact · fact-water.*p3 · parked.*#2 · r0.*Recorded inputs · #2.*Survey the trail/s);
  assert.match(await page.$eval('.return-review > details', n => n.textContent), /p1 · active Reach the trailhead/);
  assert.equal(await S.noOverflow(page), true);
  assert.equal(await page.evaluate(async () => (await import('/app/data.js')).followingLive()), true);
  await S.until(page, () => document.querySelector('.return-frame[data-step="2"] img')?.naturalWidth > 0);
  await page.click('.return-frame[data-step="2"]');
  await S.until(page, () => document.querySelector('#tl').getAttribute('aria-valuetext') === 'Step 2');
  await page.click('#backlive');
  await S.until(page, () => document.querySelector('#tl').getAttribute('aria-valuetext').includes('live'));
  await page.click('#catch-up');
  await S.visible(page, '#story');
  assert.equal(await page.$('.return-review'), null);
});

test('return comparisons withhold stale plans, ambiguous inputs and conflicting marks', async () => {
  // R-REGRESSION: exercise the joins using the already loaded fixture, with no extra session.
  await open();
  await S.visible(page, '#catch-up');
  await page.click('#catch-up');
  await S.visible(page, '.return-review [data-change="1"]');
  const checks = await page.evaluate(async () => {
    const {store, runPath, viewerGet} = await import('/app/data.js');
    const {changesOnPage} = await import('/app/catchup.js');
    const {carried, choices} = await import('/app/return.js');
    const state = await viewerGet(runPath(store.runId, 'working-state?commit_after=0'));
    const [change] = changesOnPage(state, store.feed);
    const {mark, anchor} = change;
    const changed = row => changesOnPage(state, [...store.feed, row]).find(c => c.mark.id === mark.id);
    const opening = state.snapshots.find(s => s.source === 'opening');
    const labels = {world:'world', lineage:'lineage'};
    const final = {event:'player-finish', wall_time:2, working_state_sha256:opening.working_state_sha256};
    const previous = {session:'earlier', state:'final', labels, started_wall:1, working_state:{final}};
    const current = {session:'later', state:'final', labels, started_wall:3, working_state:{initial:opening}};
    const prior = structuredClone(change.prior);
    const earlier = {...anchor, source_id:'earlier', seq:1, order:anchor.order - 1};
    prior.items.find(i => i.id === change.closed[0].id).refs = [{kind:'source_id', id:earlier.source_id}];
    const [group] = choices([{...change, prior}], [earlier, anchor]);
    const dup = {...mark, id: mark.id + 999999, order: mark.order + 1};
    const conflict = {...mark, id: mark.id + 999998, order: mark.order + 1, commit_sha256: 'f'.repeat(64)};
    return [group.rows.some(([row]) => row === earlier), group.rows.some(([row]) => row === anchor),
      !!anchor, !!changed({...anchor, tool:'computer_result'}).anchor, !!changed(conflict), !!changed(dup),
      !!carried(current, previous, opening), !!carried(current, {...previous, session:current.session}, opening),
      !!carried(current, {...previous, labels:{...labels, world:'other'}}, opening),
      !!carried({...current, started_wall:2}, previous, opening), !!carried(current, previous, {...opening, working_state_sha256:'other'})];
  });
  assert.deepEqual(checks, [true, true, true, false, false, true, true, false, false, false, false]);
});

test('planEpisode recovers contiguous active refs, reads, and pre-cut inputs without leaking pre-activation reads', async () => {
  await open();
  const result = await page.evaluate(async () => {
    const {planEpisode} = await import('/app/catchup.js');
    const actor = 'actor-1';
    const mk = (rev, cause, wall, order, sha, csha, items) => ({
      snap: {source: 'commit', actor, revision: rev, wall_time: wall, working_state_sha256: sha, commit: {cause}, items},
      status: {included: true, status: 'verified', actor, revision: rev, wall_time: wall, working_state_sha256: sha, commit_sha256: csha},
      mark: {id: rev, event: 'working-state-commit', actor, revision: rev, wall, order, working_state_sha256: sha, commit_sha256: csha},
    });
    const m99 = mk(99, 'cut', 90, 90, 's99', 'c99', [{id: 'p7', status: 'active', refs: []}]);
    const m100 = mk(100, 'update_plan', 100, 100, 's100', 'c100', [{id: 'p14', status: 'active', refs: [{kind: 'fact_id', id: 'F:125'}]}]);
    const m101 = mk(101, 'cut', 110, 110, 's101', 'c101', [{id: 'p14', status: 'active', refs: [{kind: 'fact_id', id: 'F:125'}]}]);
    const m102 = mk(102, 'update_plan', 120, 120, 's102', 'c102', [{id: 'p14', status: 'active', refs: [{kind: 'source_id', id: 'src-1'}]}]);
    const m103 = mk(103, 'cut', 130, 130, 's103', 'c103', [{id: 'p14', status: 'active', refs: [{kind: 'source_id', id: 'src-1'}]}]);
    const m104 = mk(104, 'update_plan', 140, 140, 's104', 'c104', [{id: 'p7', status: 'active', refs: []}]);
    const readPre = {id: 1, entry_kind: 'step', actor, tool: 'player_knowledge_read', status: 'ok', wall: 95, order: 95, seq: 490, exact_step: false, request_id: 'req-pre', arguments_preview: '{"id_or_title":"pre-p14"}'};
    const readIn = {id: 2, entry_kind: 'step', actor, tool: 'player_knowledge_read', status: 'refused', wall: 115, order: 115, seq: 495, exact_step: false, request_id: 'req-541', arguments_preview: '{"id_or_title":"F:125"}'};
    const input500 = {id: 3, entry_kind: 'step', actor, tool: 'computer_input', wall: 125, order: 125, seq: 500, exact_step: true, keys: ['ENTER']};
    const input501 = {id: 4, entry_kind: 'step', actor, tool: 'computer_input', wall: 135, order: 135, seq: 501, exact_step: true, keys: ['j']};
    const all = [m99, m100, m101, m102, m103, m104];
    const feed = [...all.map(m => m.mark), readPre, readIn, input500, input501].sort((a, b) => a.order - b.order);
    const ep = planEpisode({prior: m103.snap, mark: m104.mark, plan: m104.snap}, all.map(m => m.snap), all.map(m => m.status), feed, true);
    // Non-contiguous fact_id citation at r100 and r102 (absent at r101) must remain [100, 102], not merge to r100-r102.
    const gap101 = {...m101, snap: {...m101.snap, items: [{id: 'p14', status: 'active', refs: []}]}};
    const gap102 = {...m102, snap: {...m102.snap, items: [{id: 'p14', status: 'active', refs: [{kind: 'fact_id', id: 'F:125'}]}]}};
    const gapAll = [m99, m100, gap101, gap102, m103, m104];
    const epGap = planEpisode({prior: m103.snap, mark: m104.mark, plan: m104.snap}, gapAll.map(m => m.snap), gapAll.map(m => m.status), feed, true);
    // Conflicting digest mark on r101 must stop backward walk and mark boundaryKnown false.
    const conflict101 = {id: 999, event: 'working-state-commit', actor, revision: 101, wall: 110, order: 111, working_state_sha256: 'bad-sha', commit_sha256: 'bad-csha'};
    const epConflict = planEpisode({prior: m103.snap, mark: m104.mark, plan: m104.snap}, all.map(m => m.snap), all.map(m => m.status), [...feed, conflict101].sort((a, b) => a.order - b.order), true);
    // Late duplicate of prior mark after an input must not hide input500; knowledgeTarget must not cut placeholders.
    const {knowledgeTarget} = await import('/app/return.js');
    const clippedTarget = knowledgeTarget({tool: 'player_knowledge_read', arguments_preview: JSON.stringify({id_or_title: 'x'.repeat(115) + ' [path withheld]'})});
    return {
      start: ep.episodeStartRev,
      refs: ep.earlierRefs,
      reads: ep.earlierReads.map(r => r.row.request_id + '@' + r.range + ':' + r.row.status),
      preCut: ep.preCutInputs.map(r => r.row.seq),
      boundaryKnown: ep.boundaryKnown,
      gapRevs: epGap.earlierRefs.find(r => r.id === 'F:125')?.revs,
      conflictKnown: epConflict.boundaryKnown,
      conflictReads: epConflict.earlierReads.length,
      clippedTarget,
    };
  });
  assert.deepEqual(result, {
    start: 100,
    refs: [{kind: 'fact_id', id: 'F:125', revs: [100, 101]}],
    reads: ['req-541@r101→r102:refused'],
    preCut: [500],
    boundaryKnown: true,
    gapRevs: [100, 102],
    conflictKnown: false,
    conflictReads: 0,
    clippedTarget: 'x'.repeat(115) + '…',
  });
});

test('RecordedInput cancels queued obsolete work on unmount and retries after viewer recovery', async () => {
  await open();
  const seen = await page.evaluate(async () => {
    const origFetch = window.fetch;
    let started = [], failNext = true, holdDown = false, releaseBarriers = [];
    let bothStartedResolve;
    const bothStarted = new Promise(r => { bothStartedResolve = r; });
    const {SPECTATOR_VIEW} = await import('/app/contracts.js');
    const {store, set} = await import('/app/data.js');
    const prev = store.summary;
    const sid = prev.session;
    const matchBody = (src, seq, op, req, call) => JSON.stringify({
      schema: SPECTATOR_VIEW, session: sid, source_id: src, truncated: false,
      matches: [{step: {seq, actor: 'a1', operation_id: op, calls_truncated: false,
        calls: [{exact_step: true, actor: 'a1', request_id: req, tool_call_id: call, receipt_match: true}]}}],
    });
    window.fetch = async (url, opts) => {
      const s = String(url);
      if (s.includes('feed?source=')) {
        const src = new URL(s, location.origin).searchParams.get('source');
        started.push(src);
        if (releaseBarriers) {
          if (started.length === 2) bothStartedResolve();
          await new Promise(r => releaseBarriers.push(r));
          return new Response(matchBody(src, 1, 'op1', 'r1', 'c1'), {status: 200, headers: {'Content-Type': 'application/json'}});
        }
        if (failNext) {
          failNext = false;
          return new Response('{}', {status: 503, headers: {'Content-Type': 'application/json'}});
        }
        return new Response(matchBody(src, 9, 'op9', 'r9', 'c9'), {status: 200, headers: {'Content-Type': 'application/json'}});
      }
      if (holdDown && s.includes('/api/view/')) {
        return new Response('{}', {status: 503, headers: {'Content-Type': 'application/json'}});
      }
      return origFetch(url, opts);
    };
    store.summary = {...prev, state: 'final', evaluator_freshness: null};
    const {render, html} = await import('/app/ui.js');
    const {RecordedInputs} = await import('/app/return.js');
    const host = document.createElement('div');
    document.body.append(host);
    // Hold the first two requests on explicit barriers, observe that they started, unmount, then release them.
    render(html`<${RecordedInputs} inputs=${[1, 2, 3, 4].map(n => ({id: n, seq: n, actor: 'a1', operation_id: 'op' + n, source_id: `${sid}-${n}`, request_id: 'r' + n, tool_call_id: 'c' + n, keys: ['j'], intent: 'test'}))} startKnown=${true} />`, host);
    await bothStarted;
    render(null, host);
    // Flush Preact's passive useEffect unmount cleanup before releasing the in-flight barriers.
    await new Promise(r => setTimeout(r, 50));
    for (const fn of releaseBarriers) fn();
    releaseBarriers = null;
    await new Promise(r => setTimeout(r, 80));
    const afterUnmount = started.map(s => s.slice(sid.length + 1));
    // Mount 1 failing row while viewer stays down, assert Unverified text, then recover and assert receipt flips to Yes.
    started = []; failNext = true; holdDown = true;
    render(html`<${RecordedInputs} inputs=${[{id: 9, seq: 9, actor: 'a1', operation_id: 'op9', source_id: `${sid}-9`, request_id: 'r9', tool_call_id: 'c9', keys: ['j'], intent: 'retry'}]} startKnown=${true} />`, host);
    await new Promise(r => setTimeout(r, 80));
    const firstTries = started.length;
    const beforeText = host.textContent;
    holdDown = false;
    set({viewerOk: true, recoveryEpoch: store.recoveryEpoch + 1});
    await new Promise(r => setTimeout(r, 80));
    const secondTries = started.length;
    const afterText = host.textContent;
    // Also verify overlapping recovery: 503 followed immediately by recoveryEpoch++ before rejection handler settles.
    started = []; failNext = true; holdDown = false;
    const prevFetch = window.fetch;
    window.fetch = async (url, opts) => {
      if (String(url).includes(`feed?source=${encodeURIComponent(`${sid}-10`)}`)) {
        started.push(`${sid}-10`);
        if (failNext) {
          failNext = false;
          queueMicrotask(() => set({viewerOk: true, recoveryEpoch: store.recoveryEpoch + 1}));
          return new Response('{}', {status: 503, headers: {'Content-Type': 'application/json'}});
        }
        return new Response(matchBody(`${sid}-10`, 10, 'op10', 'r10', 'c10'), {status: 200, headers: {'Content-Type': 'application/json'}});
      }
      return prevFetch(url, opts);
    };
    render(html`<${RecordedInputs} inputs=${[{id: 10, seq: 10, actor: 'a1', operation_id: 'op10', source_id: `${sid}-10`, request_id: 'r10', tool_call_id: 'c10', keys: ['j'], intent: 'overlap'}]} startKnown=${true} />`, host);
    await new Promise(r => setTimeout(r, 100));
    const overlapTries = started.length;
    const overlapText = host.textContent;
    // Also verify Picture retries after a transient onError when recoveryEpoch advances (reusing a real served frame).
    const {Picture} = await import('/app/catchup.js');
    const realStep = store.steps.find(s => s.source_id && s.frame_availability === 'retained');
    let imgRemounted = false;
    const obs = new MutationObserver(() => { if (host.querySelector('img')) imgRemounted = true; });
    render(html`<${Picture} entry=${{seq: realStep.seq, source_id: realStep.source_id, intent: 'look', tool: 'observe'}} prior=${{revision: 1}} unit=${{id: 'p1'}} onStep=${() => {}} />`, host);
    await new Promise(r => setTimeout(r, 30));
    const img1 = host.querySelector('img');
    img1.dispatchEvent(new Event('error'));
    await new Promise(r => setTimeout(r, 20));
    const picDownText = host.textContent;
    obs.observe(host, {childList: true, subtree: true});
    set({viewerOk: true, recoveryEpoch: store.recoveryEpoch + 1});
    await new Promise(r => setTimeout(r, 30));
    const img2 = host.querySelector('img');
    // Simulate recovery completing BEFORE onError is delivered for the second in-flight image attempt.
    imgRemounted = false;
    set({viewerOk: true, recoveryEpoch: store.recoveryEpoch + 1});
    img2.dispatchEvent(new Event('error'));
    await new Promise(r => setTimeout(r, 30));
    obs.disconnect();
    const picRetried = imgRemounted && !host.textContent.includes('Image unavailable');
    host.remove();
    store.summary = prev;
    window.fetch = origFetch;
    return {afterUnmount, firstTries, secondTries, beforeText, afterText, overlapTries, overlapText, picDownText, picRetried};
  });
  assert.deepEqual(seen.afterUnmount, ['1', '2'], JSON.stringify(seen));
  assert.equal(seen.firstTries, 1, JSON.stringify(seen));
  assert.equal(seen.secondTries, 2, JSON.stringify(seen));
  assert.match(seen.beforeText, /Unverified/, JSON.stringify(seen));
  assert.match(seen.afterText, /Yes/, JSON.stringify(seen));
  assert.equal(seen.overlapTries, 2, JSON.stringify(seen));
  assert.match(seen.overlapText, /Yes/, JSON.stringify(seen));
  assert.match(seen.picDownText, /Image unavailable/, JSON.stringify(seen));
  assert.equal(seen.picRetried, true, JSON.stringify(seen));
});

test('changeInterval uses canonical marks and rejects same-revision conflicts', async () => {
  await open();
  const out = await page.evaluate(async () => {
    const {changeInterval} = await import('/app/catchup.js');
    const mkMark = (order, rev, sha, csha, wall, actor = 'a1') => ({
      id: order, order, event: 'working-state-commit', entry_kind: 'working_state',
      actor, revision: rev, working_state_sha256: sha, commit_sha256: csha, wall, cause: 'update_plan',
    });
    const mkSnap = (rev, sha, wall) => ({
      source: 'commit', actor: 'a1', revision: rev, working_state_sha256: sha, wall_time: wall,
      items: [{id: 'p1', status: 'active', text: 'do work', refs: []}],
    });
    const mkStatus = (rev, sha, csha, wall) => ({
      included: true, status: 'verified', actor: 'a1', revision: rev, working_state_sha256: sha, commit_sha256: csha, wall_time: wall,
    });
    const r1 = mkMark(1, 1, 's1', 'c1', 10);
    const r2 = mkMark(2, 2, 's2', 'c2', 20);
    const inp = {id: 3, order: 3, entry_kind: 'step', exact_step: true, seq: 30, actor: 'a1', tool: 'computer_input', wall: 25, source_id: 'f-30', operation_id: 'op30'};
    const dupR1 = mkMark(4, 1, 's1', 'c1', 10);
    const r3 = mkMark(5, 3, 's3', 'c3', 30);
    const statuses = [mkStatus(1, 's1', 'c1', 10), mkStatus(2, 's2', 'c2', 20), mkStatus(3, 's3', 'c3', 30)];
    const snaps = [mkSnap(1, 's1', 10), mkSnap(2, 's2', 20), mkSnap(3, 's3', 30)];
    const lateDup = changeInterval({mark: r3, anchor: inp, prior: snaps[1]}, snaps, statuses, [r1, r2, inp, dupR1, r3], true);
    const badR2 = mkMark(1, 2, 'bad', 'badc', 20);
    const conflict = changeInterval({mark: r3, anchor: inp, prior: snaps[1]}, snaps, statuses, [badR2, r2, inp, r3], true);
    const badR1a = mkMark(0, 1, 'bad1a', 'c1a', 10);
    const badR1b = mkMark(1, 1, 'bad1b', 'c1b', 10);
    const olderConflict = changeInterval({mark: r3, anchor: inp, prior: snaps[1]}, snaps, statuses, [badR1a, badR1b, r2, inp, r3], true);
    return {
      lateDupStart: lateDup.startKnown, lateDupPrev: lateDup.previous?.revision, lateDupFrame: lateDup.frame?.seq,
      conflictStart: conflict.startKnown, conflictFrame: conflict.frame?.seq ?? null,
      olderStart: olderConflict.startKnown, olderFrame: olderConflict.frame?.seq ?? null,
    };
  });
  assert.deepEqual(out, {
    lateDupStart: true, lateDupPrev: 2, lateDupFrame: 30,
    conflictStart: false, conflictFrame: null,
    olderStart: true, olderFrame: 30,
  });
});

test('RecordedInput bounds concurrent feed?source= fetches to two in flight', async () => {
  await open();
  const seen = await page.evaluate(async () => {
    const origFetch = window.fetch;
    let inFlight = 0, maxInFlight = 0, total = 0;
    window.fetch = async (url, opts) => {
      if (String(url).includes('feed?source=')) {
        inFlight++;
        total++;
        if (inFlight > maxInFlight) maxInFlight = inFlight;
        await new Promise(r => setTimeout(r, 40));
        inFlight--;
        return new Response(JSON.stringify({schema: (await import('/app/contracts.js')).SPECTATOR_VIEW, session: 's', source_id: 's-1', matches: [], truncated: false}), {status: 200, headers: {'Content-Type': 'application/json'}});
      }
      return origFetch(url, opts);
    };
    const {store} = await import('/app/data.js');
    const prev = store.summary;
    store.summary = {...prev, session: 's', state: 'final', evaluator_freshness: null};
    const {render, html} = await import('/app/ui.js');
    const {RecordedInputs} = await import('/app/return.js');
    const host = document.createElement('div');
    document.body.append(host);
    const rows = [1, 2, 3, 4].map(n => ({id: n, seq: n, actor: 'a1', operation_id: 'op' + n, source_id: `s-${n}`, request_id: 'r' + n, tool_call_id: 'c' + n, keys: ['j'], intent: 'test'}));
    render(html`<${RecordedInputs} inputs=${rows} startKnown=${true} />`, host);
    await new Promise(r => setTimeout(r, 260));
    host.remove();
    store.summary = prev;
    window.fetch = origFetch;
    return {maxInFlight, total};
  });
  assert.ok(seen.total >= 4, JSON.stringify(seen));
  assert.ok(seen.maxInFlight <= 2, JSON.stringify(seen));
});

test('recorded Watch keeps an earlier disposition above the fold and retains both input endpoints', {timeout: 30000}, async t => {
  // R-REGRESSION: a real recorded trace with more than one commit page and more inputs than fit the compact strip.
  const {spawn} = require('node:child_process');
  const {once} = require('node:events');
  const readline = require('node:readline');
  const path = require('node:path');
  const fs = require('node:fs');
  const localPython = path.join(__dirname, '..', '.venv', 'bin', 'python');
  const python = process.env.ENACTIVE_TEST_PYTHON || process.env.PYTHON || (fs.existsSync(localPython) ? localPython : 'python3');
  const child = spawn(python, ['-c', 'from tests.test_viewer_api import serve_watch_history_fixture; serve_watch_history_fixture()'],
    {cwd: path.join(__dirname, '..'), stdio: ['ignore', 'pipe', 'inherit']});
  const closed = once(child, 'close');
  t.after(async () => { child.kill(); await closed; });
  const lines = readline.createInterface({input: child.stdout});
  const [url] = await Promise.race([once(lines, 'line'), closed.then(([code]) => {
    throw new Error(`Watch history fixture exited before serving (${code})`);
  })]);
  lines.close();
  page = await S.open(browser, url, {width: 1440, height: 1000, strictConsole: true});
  await S.visible(page, '[data-compare="p9"]');
  assert.match(await text('[data-compare="p14"]'), /Plan claim · Fact · trail-water-fact.*No earlier picture cited/s);
  assert.match(await text('.return-outstanding'), /r49.*Plan claim · Fact · trail-water-fact/s);
  await page.click('[data-compare="p9"]');
  await S.visible(page, '.return-compare[open]');
  assert.match(await text('.return-compare'), /No earlier picture cited.*No verified frame link · opening refs are empty\. Earlier session action unverified\./s);
  assert.equal(await page.$('.return-compare img'), null);
  await page.keyboard.press('Escape');
  await S.visible(page, '[aria-label="Earlier recorded update"]');
  assert.match(await text('.return-navigation'), /Showing 24 of 49 commit snapshots · 25 omitted · 25 earlier/);
  const select = '[aria-label="Earlier recorded update"]';
  const target = await page.$$eval(select + ' option', rows => rows.find(row => row.textContent.startsWith('r25 ·')).value);
  const readPage = page.waitForResponse(r => new URL(r.url()).searchParams.has('before_wall'));
  await page.select(select, target);
  assert.equal((await readPage).status(), 200);
  const disposition = '[data-change="25"] [data-disposition]';
  await S.visible(page, disposition);
  assert.match(await text(disposition), /r24 → r25.*marked done.*Plan claim · Fact · trail-water-fact/s);
  assert.match(await page.$eval('.return-outstanding', n => n.textContent), /r49.*Plan claim · Fact · trail-water-fact/s);
  const fit = await page.evaluate(selector => {
    const card = document.querySelector(selector).getBoundingClientRect();
    const review = document.querySelector('.return-review').getBoundingClientRect();
    const evidence = document.querySelector('.return-moment .watch-evidence').getBoundingClientRect();
    const heading = document.querySelector('.storyhead h2').getBoundingClientRect();
    return heading.bottom <= card.top && card.bottom <= Math.min(review.bottom, innerHeight) && card.bottom <= evidence.top;
  }, disposition);
  assert.equal(fit, true);
  await S.visible(page, '[aria-label="Unit frame slot"] .return-frame[data-step="13"] img');
  const visibleInputs = () => page.$$eval('[data-recorded-input]', rows => rows.map(row => Number(row.dataset.recordedInput)));
  assert.deepEqual(await visibleInputs(), [2, 3, 12, 13]);
  await S.until(page, () => document.querySelector('[data-recorded-input="13"] td:last-child')?.textContent === 'Yes');
  assert.match(await text('[data-recorded-input="13"]'), /#13 j Check the outcome\. Yes/);
  assert.match(await text('[aria-label="Knowledge read references"]'), /Read target.*F:125/);
  await page.click('.watch-inputs button');
  assert.deepEqual(await visibleInputs(), [2, 3, 4, 5, 12, 13]);
  await page.click('#catch-up');
  await S.visible(page, '#story-search');
  await page.type('#story-search', 'F:125');
  await S.visible(page, '[data-knowledge-target]');
  assert.equal(await text('[data-knowledge-target]'), 'Target · F:125');
  await page.$eval('#story-search', node => {
    node.value = 'recheck the <trail>';
    node.dispatchEvent(new Event('input', {bubbles: true}));
  });
  await S.visible(page, '[data-notice-line]');
  assert.equal(await text('[data-notice-line]'), 'Recheck the <trail> now.');
  assert.equal(await page.$('[data-notice-line] trail'), null);
  assert.match((await fetch(url)).headers.get('content-security-policy'), /default-src 'self'/);
});

test('the same Watch change keeps its recorded plan and input when the live run seals', async t => {
  const pair = await S.startFixture();
  t.after(() => pair.stop());
  page = await S.open(browser, pair.url, {width: 1440, height: 1000});
  await S.ready(page);
  await page.click('#catch-up');
  const evidence = '.return-moment[data-change="1"]';
  await S.visible(page, evidence + ' .return-frame[data-step="2"] img');
  const readChange = async () => Promise.all(['[data-disposition]', '[aria-label="Unit frame slot"]', '[data-recorded-input="2"]']
    .map(selector => text(evidence + ' ' + selector)));
  const live = await readChange();
  page.expectClosedCustodian = true;
  assert.deepEqual(await pair.finalize(), {state: 'final'});
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await S.until(page, async () => (await import('/app/data.js')).store.feedFinalized === 'final');
  await S.visible(page, evidence + ' .return-frame[data-step="2"] img');
  assert.deepEqual(await readChange(), live);
});

test('a plan commit in the story opens its own plan, and the playhead shows the plan as of the painted frame', async () => {
  await open();
  const commit = '#story [aria-label="Open the plan of commit r1"]';
  await S.visible(page, commit);
  await S.visible(page, '#story [data-host-coverage="adopted"]');
  assert.match(await text('#story [data-kind="knowledge_coverage"]'), /Coverage adopted.*v1.*request-2.*3 uncovered operations/is);
  assert.match(await text('#story'), /Plan notice\s*parked recheck/);
  await page.click(commit);
  await S.visible(page, '[data-plan-focus]');
  assert.match(await text('[data-plan-focus]'), /Opened from the plan commit r1 in Continuity\./);
  assert.match(await text('[data-plan-counts]'), /revision 1 · 2 items/);
  // Parked at the current cut, the item still states its age explicitly: zero cuts.
  assert.equal(await page.$eval('[data-plan-item="p3"] [data-plan-parked-cuts]', n => n.dataset.planParkedCuts), '0');
  assert.equal(await text('[data-plan-item="p3"] [data-plan-parked-cuts]'), '0 cuts parked');
  await page.click('[data-plan-focus] button');
  await page.waitForFunction(() => !document.querySelector('[data-plan-focus]'));
  // The first recorded frame predates every commit: the dock and the reader both show the opening plan as of it.
  await page.evaluate(async () => (await import('/app/data.js')).setCursorSeq(1));
  await S.until(page, () => /as of step 1(?!\d)/.test(document.querySelector('#working-state-dock header')?.innerText || ''));
  await disclosure('#working-state-dock > details');
  await S.until(page, () => /Plan as of the frame at step 1(?!\d)/.test(document.querySelector('[data-plan-asof]')?.innerText || ''));
  assert.match(await text('#watch-plan-state'), /^revision 0 · 1 item · 1 active · 0 parked · 0 cuts$/);
  assert.match(await text('[data-plan-counts]'), /^revision 0 · 1 item · 1 active · 0 parked · 0 cuts$/);
  assert.match(await text('#watch-plan-active'), /active Reach the trailhead\./);
  assert.doesNotMatch(await text('#working-state-dock'), /\b(?:undefined|NaN|null)\b/);
});

test('Watch advances the painted plan across two steps sharing a capture, including after Hold', async () => {
  // R-REGRESSION: the real wire returns capture 2 again after two plan commits.
  await open();
  await S.visible(page, '#watch-plan-active');
  await page.click('#story [data-jump="2"]');
  await disclosure('#working-state-dock > details');
  const check = async (seq, revision, situation) => {
    await S.until(page, n => document.querySelector('[data-plan-asof]')?.textContent.includes('frame at step ' + n + ' ('), seq);
    assert.equal(await page.$eval('#feed', canvas => canvas.dataset.sourceId), fx.sessions.live + '-2');
    assert.match(await text('#feed-meta'), new RegExp('^step ' + seq + ' at '));
    assert.match(await text('#watch-plan-state'), new RegExp('^revision ' + revision + ' '));
    assert.equal(await text('[data-plan-situation]'), situation);
    return text('[data-plan-sha]');
  };
  const opening = await check(2, 0, 'At the trailhead.');
  await page.click('#feed-forward');
  const changed = await check(3, 2, 'Water is east of the trail.');
  assert.notEqual(changed, opening);
  await page.click('#feed-hold');
  await page.evaluate(async () => (await import('/app/data.js')).setCursorSeq(2));
  await S.visible(page, '#feed-retained');
  assert.equal(await text('[data-plan-sha]'), changed);
  await page.click('#feed-hold');
  assert.equal(await check(2, 0, 'At the trailhead.'), opening);
});

test('Step Inspector shows the real tool and its mechanical receipt and lazily loads Request Context', async () => {
  await open();
  await S.visible(page, '#story .card.step .inspect');
  await page.click('#story .card.step .inspect');
  await S.visible(page, '#inspector');
  const inspector = await text('#inspector');
  for (const expected of [/Survey the trail/, /(?:computer_input|computer_observe)/, /delivered/, /application effect is not certified/,
    /uncached input/i, /cache write/i, /\$0\.003/, /Fixture endpoint/, /request-\d/, /call-\d/]) assert.match(inspector, expected);
  assert.ok(await page.evaluate(() => {
    const drawer = document.getElementById('inspector').getBoundingClientRect();
    return drawer.top >= document.querySelector('header.ctl').getBoundingClientRect().bottom;
  }));
  const reads = async () => Object.entries(await requests()).filter(([key]) => key.includes('/context/')).reduce((n, [, hits]) => n + hits, 0);
  const before = await reads();
  assert.equal(await page.$('[data-context]'), null);
  await page.click('#load-context');
  await S.visible(page, '[data-context] .ctx-bar');
  assert.match(await text('[data-context]'), /reconstructed: frozen inputs plus recorded tool results/i);
  assert.equal(await reads(), before + 1);
  await page.keyboard.press('Escape');
  await S.until(page, () => !document.querySelector('#inspector'));
});

test('Memory links articles, facts, live citations and the host Usage & Claims reader', async () => {
  await open();
  await go('#memory?version=initial', '[data-reading="article-water"]');
  assert.match(await text('.browser > header'), new RegExp(DELIVERED_KNOWLEDGE + ' · current records'));
  assert.match(await text('[data-reading]'), /Finding water.*The stream is east of the trail/);
  assert.match(await text('#delivery-diff'), /briefing/i);
  await page.click('#kb-view-facts');
  await S.visible(page, '[data-reading="fact-water"]');
  const query = "!'()*";
  const searched = page.waitForResponse(r => {
    const url = new URL(r.url());
    return url.pathname.endsWith('/delivered-knowledge') && url.searchParams.get('q') === query;
  });
  await page.type('#kb-search', query);
  const response = await searched;
  assert.equal(response.status(), 200);
  const knowledge = await response.json();
  assert.equal(knowledge.knowledge_schema, DELIVERED_KNOWLEDGE);
  assert.deepEqual(knowledge.facts.items.map(f => f.id), ['fact-water']);
  await S.visible(page, '[data-reading="fact-water"]');
  assert.ok((await text('[data-reading="fact-water"]')).includes(query));
  await S.visible(page, '[data-jump-seq="1"]');
  await page.click('[data-jump-seq="1"]');
  await S.until(page, () => location.hash === '#watch' && /STEP #1 · HISTORY/.test(document.querySelector('.stagepill')?.textContent || ''));
  await go('#memory/usage', '#kb-usage [data-reader-actor]');
  await page.select('[data-reader-actor]', 'actor-1');
  await S.visible(page, '[data-reader-request]');
  await S.until(page, () => document.querySelector('.knowledge-reader')?.innerText.includes('briefing · delivered'));
  await disclosure('.knowledge-reader details');
  assert.match(await text('#kb-usage'), /Recorded knowledge and public reports.*briefing · delivered/);
  assert.match(await text('#kb-usage'), /Evaluator outcome.*\blost: no\b/is);
  assert.match(await text('#kb-usage'), /Delivered lead: Finding water \(article · fact_ids: fact-water\): The stream is east of the trail\./);
  assert.equal(await page.$eval('[data-hint-kind="question"]', row => row.dataset.hintAbout), '["water-location"]');
  assert.match(await text('[data-hint-resolution="incorporated"]'), /incorporated · v1 · fact-water/);
  assert.match(await text('#kb-usage'), /Delivered index: Stream location \(fact\): The stream is east of the trail\./);
});

test('Curator renders runner, session and gate records', async () => {
  await open();
  await go('#curator', '#cur-sessions tbody tr');
  assert.ok((await text('#cur-runner')).includes(CURATOR_RUNNER_STATUS));
  const data = await fx.view('live', 'curator');
  assert.equal(data.runner.status.status_schema, CURATOR_RUNNER_STATUS);
  await disclosure('#cur-wal');
  await S.visible(page, '[data-poll-decision]');
  assert.equal(await page.$eval('[data-poll-decision]', row => row.dataset.pollDecision),
    data.latest_poll.status.decision.disposition);
  assert.match(await page.$eval('[data-poll-decision]', row => row.textContent),
    new RegExp(`threshold ${data.latest_poll.status.decision.regular_threshold}\\b`));
  assert.equal(await page.$eval('[data-coverage-milestone="host_adopted_wall"]', row => Number(row.dataset.wall)),
    data.latest_poll.status.coverage_delivery.host_adopted_wall);
  await disclosure('#cur-hints');
  await S.visible(page, '[data-hint-resolution-row="cellar-lesson"]');
  const pending = data.hint_resolutions.items.find(row => row.hint_id === 'cellar-lesson');
  assert.deepEqual(await page.$eval('[data-hint-resolution-row="cellar-lesson"]', row =>
    [row.querySelector('q').textContent, row.dataset.world, JSON.parse(row.dataset.sourceIds)]),
  [pending.excerpt, pending.world, pending.source_ids]);
  const closeOut = await fx.get('/api/view/curator-sources/session?source=Sessions');
  assert.equal(closeOut.source_status, 'available');
  assert.equal(closeOut.header.id, 'curator-water');
  assert.equal(closeOut.items[0].status, 'published');
  assert.ok(!('sleep_consolidation' in data));
  assert.match(await text('#cur-sessions'), /water-session.*Window.*flex/i);
  await page.click('[data-session="curator-water"] button');
  await S.visible(page, '#cur-session-tokens');
  assert.match(await text('#cur-session-drawer'), /curator-water|water-session/);
  await page.keyboard.press('Escape');
  await S.until(page, () => !document.querySelector('#cur-session-drawer'));
  await disclosure('#cur-gates');
  await S.visible(page, '#cur-gates tbody tr');
  assert.match(await text('#cur-gates'), /published v1 curator-water.*water-draft/);
  assert.equal(await page.$('#cur-sleep'), null);
});

// R-REGRESSION: compare real live and recorded routes with the same runner snapshot.
// Each scenario owns a temporary stack so the normal runner fixture stays untouched.
for (const [runnerCase, state, windows, version] of [
  ['drained', 'ingestion-due', 13, null], ['reset', 'eligible', 0, 2],
  ['unavailable', 'unknown', 'unknown', 'unknown'],
  ['cooldown', 'cooldown', 1, null], ['half-open', 'half-open', 1, null],
]) {
  test(`Curator hygiene matches live and recorded status at 390px: ${runnerCase}`, async t => {
    const pair = await S.startFixture({runnerCase});
    t.after(() => pair.stop());
    page = await S.open(browser, pair.url, {width: 390, mobile: true});
    await S.ready(page);
    const facts = selector => page.$$eval(selector + ' dt', terms => Object.fromEntries(terms.map(term =>
      [term.innerText, term.nextElementSibling.innerText.replace(/\s+/g, ' ').trim()])));
    let liveStamp;
    for (const run of ['live', 'complete']) {
      if (run === 'complete') {
        await go('#watch', '#tl');
        await S.pick(page, pair, run);
      }
      await go('#curator', '#cur-hygiene');
      const route = `/api/view/run/${pair.sessions[run]}/curator`;
      assert.ok(page.diagnostics.responses.some(r => r.pathname === route && r.status === 200), route);
      const data = await pair.view(run, 'curator');
      assert.equal(data.runner.status.session, pair.sessions[run]);
      assert.deepEqual(data.runner.status.hygiene, {state, pending_count: windows, last_version: version});
      await disclosure('#cur-wal');
      await S.visible(page, '.runnerbox');
      await disclosure('.runnerbox');
      await S.visible(page, '[data-runner-facts]');
      const coverage = await facts('#cur-runner');
      const details = await facts('[data-runner-facts]');
      const stamp = new Date(data.runner.status.updated_wall * 1000).toISOString().replace('.000Z', 'Z');
      if (run === 'live') liveStamp = stamp;
      else assert.notEqual(stamp, liveStamp);
      assert.equal(details['Status written'].split(' · ')[0], stamp);
      for (const rows of [coverage, details]) {
        if (runnerCase === 'unavailable') {
          assert.match(rows.Drain, /^withheld/);
          assert.match(rows['Ingestion breaker'], /^withheld/);
        } else if (runnerCase === 'drained') assert.match(rows.Drain, /^drained .*25 confirmed covered of 25 examined/);
        else assert.equal(rows.Drain, 'none recorded');
      }
      for (const rows of [await facts('#cur-hygiene'), details]) {
        assert.equal(rows['Confirmed ingestion windows'],
          `${windows} Since the last completed hygiene attempt, or since session start if none has finished.`);
        assert.equal(rows['Last published hygiene version'], String(version ?? 'none'));
        if (runnerCase === 'drained') {
          assert.match(rows['Last hygiene decision'], /^ingestion-due .*drain.*earlier decision/i);
          assert.equal(coverage.Unexamined, '0 operations');
          assert.equal(coverage.Unconfirmed, '0 operations');
        } else if (state === 'cooldown') assert.match(rows['Hygiene breaker'], /^cooldown .*timer/);
        else if (state === 'half-open') assert.match(rows['Hygiene breaker'], /^half-open .*elapsed.*retry/);
        else assert.equal(rows['Last hygiene decision'], state);
      }
      assert.doesNotMatch(await text('[data-view="curator"]'), /windows pending/i);
      assert.equal(await S.noOverflow(page), true);
      if (runnerCase === 'drained') await S.shot(page, `curator-drained-${run}`);
    }
    assert.deepEqual(Object.keys((await pair.state()).requests).filter(key => !key.startsWith('GET ')), []);
  });
}

test('Diagnostics separates reported player and curator spend and the estimate', async () => {
  await open();
  await go('#diagnostics/requests', '#top-costliest tbody button');
  assert.match(await text('#kpi-spend'), /Loop spend.*Player.*provider-reported.*Curator total.*Configured-rate estimate/i);
  assert.deepEqual(await page.$$eval('#kpi-spend [data-exact]', terms => terms.map(n => n.dataset.exact)), ['0.012', '0.006']);
  assert.equal(await page.$('#spend-sleep'), null);
  const telemetry = await fx.view('live', 'telemetry');
  assert.equal(telemetry.top_costliest.length, 4);
  assert.ok(telemetry.top_costliest.every(r => r.reported_cost_usd === '0.003' && r.estimated_dollars === 0.007));
  assert.deepEqual(await page.$$eval('#top-costliest tbody button', buttons => buttons.map(b => b.textContent)),
    telemetry.top_costliest.map(r => r.request_id));
  await page.click('#load-context');
  await S.visible(page, '[data-context] .ctx-bar');
  await go('#diagnostics/calls', '#more-calls .calls tbody button');
  await page.select('[aria-label="Tool filter"]', 'computer_input');
  await S.until(page, () => document.querySelectorAll('#more-calls .calls tbody tr').length === 2);
  await page.click('#more-calls .calls tbody button');
  await S.until(page, () => document.querySelector('#more-calls img')?.naturalWidth > 0);
  await go('#diagnostics/metrics', '#more-metrics .metrics dt .pv');
  assert.match(await text('#more-metrics'), /Decisions.*Milestone ladder/i);
  await S.pick(page, fx, 'complete');
  await S.until(page, () => document.querySelector('#more-metrics')?.textContent.includes('bytes match'));
  assert.match(await text('#more-metrics'), /Last live delivery.*v15 → v17 · versions mismatch/is);
  assert.match(await text('#more-metrics'), /Confirmed publication.*v17 → v17 · bytes match/is);
  await go('#diagnostics/readers', '#more-readers tbody tr');
  assert.match(await text('#more-readers'), /clock.*mode|mode.*clock/);
});

test('Diagnostics distinguishes complete host, partial host, and receipt-only accounting', async () => {
  await open();
  await go('#diagnostics', '#kpi-spend');
  await S.pick(page, fx, 'complete');
  await S.until(page, () => document.querySelector('#kpi-spend [data-exact="0.1"]'));
  const complete = await fx.view('complete', 'summary');
  assert.equal(complete.host_telemetry.spend_complete, true);
  assert.equal(complete.host_telemetry.unpriced_requests, 0);
  assert.match(await text('#kpi-spend'), /host trace/);

  await S.pick(page, fx, 'partial');
  await S.until(page, () => document.querySelector('#kpi-spend [data-exact="0.025"]'));
  const partial = await fx.view('partial', 'summary');
  assert.equal(partial.host_telemetry.spend_complete, false);
  assert.ok(partial.host_telemetry.unpriced_requests > 0);
  assert.equal(partial.curator_spend.spend_complete, true);
  assert.equal(partial.curator_spend.spent_usd, '0.005');
  assert.match(await text('#kpi-spend'), /partial.*host trace.*unpriced.*Unpriced attempts/i);

  await S.pick(page, fx, 'receipt');
  await S.until(page, () => document.querySelector('#kpi-spend [data-exact="0.102442"]'));
  const receipt = await fx.view('receipt', 'summary');
  assert.equal(receipt.host_telemetry, null);
  assert.equal(receipt.custodian_receipt.accounting.unreported_attempts, 1);
  assert.match(await text('#kpi-spend'), /custodian receipt.*Unpriced attempts 1 player/i);
  assert.match(await text('#kpi-custody'), /Custodian receipt.*Normal native exit \(code 0\) Yes/i);
});

test('All runs groups the same lineage name by world and Compare and Explore requery the real catalog', async () => {
  await open();
  await go('#runs/lineage', '[data-world="Pine Valley"] .adm');
  assert.deepEqual(await page.$$eval('.progression[data-lineage]', groups => groups.map(g => [g.dataset.world, g.dataset.lineage, g.querySelectorAll('.adm').length]).sort()),
    [['Pine Valley', 'Trail survey', 3], ['River Valley', 'Trail survey', 4]]);
  await page.click('[data-world="Pine Valley"] .adm.final');
  await S.until(page, () => location.hash === '#watch' && /RECORDED/.test(document.querySelector('.stagepill')?.textContent || ''));

  await go('#runs/explore', '#cohorttable tbody tr');
  const before = await page.$$eval('#cohorttable tbody tr', rows => rows.length);
  const filtered = page.waitForResponse(r => r.url().includes('/api/view/explore?world=Pine%20Valley'));
  await page.select('#cohortf select[data-cf="world"]', 'Pine Valley');
  assert.equal((await filtered).status(), 200);
  await S.until(page, n => {
    const rows = [...document.querySelectorAll('#cohorttable tbody tr')];
    return rows.length > 0 && rows.length < n && rows.every(r => r.cells[1].textContent === 'Pine Valley');
  }, before);

  await go('#runs/compare', '[data-section="compare"] tbody tr');
  assert.match(await text('[data-section="compare"]'), /Survival by lineage.*not reached.*Are these runs comparable/i);
  const split = page.waitForResponse(r => r.url().endsWith('/api/view/compare?group=world'));
  await page.click('#strat');
  assert.equal((await split).status(), 200);
  await S.until(page, () => [...document.querySelectorAll('[data-section="compare"] tbody tr')].some(r => r.cells[0].textContent === 'Pine Valley'));

  await go('#runs/archive', '#archive-nav');
  const archive = await text('#archive-nav');
  assert.doesNotMatch(archive, /Forgetting episodes|Containers/);
  const retired = (await fetch(`${fx.origin}/api/view/archive/episodes`)).status;
  assert.equal(retired, 404);
});

test('hostile run, tool, finding and knowledge bytes are rendered as inert text', async () => {
  await open();
  await S.pick(page, fx, 'hostile');
  // Finished runs with opening work must be discoverable without opening the finish plan first.
  await S.visible(page, '.return-review [data-change="1"]');
  assert.ok((await text('.return-review')).includes(fx.hostile));
  await page.click('#catch-up');
  await S.visible(page, '#story');
  assert.ok((await page.$eval('#runpick option:checked', n => n.textContent)).includes(fx.hostile));
  await disclosure('#working-state-dock > details');
  await S.visible(page, '[data-plan-item="p1"] [data-plan-ready]');
  assert.ok((await text('[data-plan-item="p1"] [data-plan-ready]')).includes(fx.hostile));
  await disclosure('.plan-diff');
  assert.match(await text('.plan-diff'), /ready when.*parked at cut|parked at cut.*ready when/);
  const liveCSP = (await fetch(fx.url)).headers.get('content-security-policy');
  assert.match(liveCSP, /default-src 'self'/);
  await go('#diagnostics/calls', '#more-calls .calls tbody tr');
  await S.until(page, payload => [...document.querySelectorAll('#app table td .mono')]
    .some(n => n.textContent === payload), fx.hostile);
  assert.ok(await page.$$eval('#more-calls select[aria-label="Tool filter"] option',
    (options, payload) => options.some(option => option.value === payload), fx.hostile));
  await S.visible(page, '#findings li button');
  assert.ok((await text('#findings')).includes(fx.hostile));
  await go('#memory', '[data-reading="article-water"]');
  assert.ok((await text('[data-reading="article-water"]')).includes(fx.hostile));
  await page.click('#kb-view-facts');
  await S.visible(page, '[data-reading="fact-water"]');
  assert.ok((await text('[data-reading="fact-water"]')).includes(fx.hostile));
  assert.equal(await page.evaluate(() => window.__xss), undefined);
  assert.equal(await page.$('img[onerror]'), null);
});

async function lowContrast(page) {
  return page.evaluate(() => {
    const rootStyle = getComputedStyle(document.documentElement);
    const light = token => {
      const probe = document.createElement('i');
      probe.style.color = rootStyle.getPropertyValue(token);
      document.body.append(probe);
      const rgb = getComputedStyle(probe).color.match(/[\d.]+/g).slice(0, 3).map(Number);
      probe.remove();
      const [r, g, b] = rgb.map(x => x / 255).map(x => x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4);
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const pairs = [['--fg', '--bg'], ['--fg', '--surface'], ['--fg', '--raised'], ['--fg', '--accent-soft'],
      ...['bg', 'surface', 'sunk', 'accent-soft', 'teal-soft', 'violet-soft', 'watch-soft', 'alert-soft'].map(s => ['--muted', `--${s}`]),
      ['--quiet', '--surface'], ['--accent', '--surface'], ['--surface', '--violet'],
      ...['accent', 'watch', 'alert', 'ok', 'teal', 'violet', 'p-rec', 'p-read', 'p-calc', 'p-claim', 'p-human', 'p-ex'].map(s => [`--${s}`, `--${s}-soft`])];
    return pairs.map(([a, b]) => {
      const [hi, lo] = [light(a), light(b)].sort((x, y) => y - x);
      return {foreground: a, background: b, ratio: (hi + 0.05) / (lo + 0.05)};
    }).filter(p => p.ratio < 4.5);
  });
}

for (const [width, mobile] of [[1440, false], [1160, false], [390, true]]) {
  test(`all spectator workspaces fit at ${width}px in light and dark`, async () => {
    await open({width, mobile});
    await S.visible(page, '#pill-curator');
    assert.deepEqual(await page.$$eval('nav.jobs a', links => links.map(a => a.textContent)),
      ['Watch', 'Memory', 'Curator', 'Diagnostics']);
    if (!mobile) {
      const bar = await page.evaluate(() => {
        const items = ['#runpick', '#all-runs-btn', '#pill-spend', '#pill-context', '#pill-curator', '#viewer', '#pause', '#statusline']
          .map(s => document.querySelector(s).getBoundingClientRect());
        return {height: document.querySelector('header.ctl').offsetHeight,
          sameRow: Math.max(...items.map(r => r.top)) < Math.min(...items.map(r => r.bottom)),
          clipped: [...document.querySelectorAll('#viewer-facts > *')].some(n =>
            n.getBoundingClientRect().right > document.getElementById('viewer-facts').getBoundingClientRect().right + 1)};
      });
      assert.ok(bar.height <= 60 && bar.sameRow && !bar.clipped, JSON.stringify(bar));
    } else {
      assert.ok(await page.evaluate(() => document.querySelector('#pause').getBoundingClientRect().bottom <
        document.querySelector('#tl').getBoundingClientRect().top));
    }

    for (const scheme of ['light', 'dark']) {
      assert.deepEqual(await lowContrast(page), []);
      assert.equal(await S.noOverflow(page), true);
      for (const [hash, selector] of [['#memory', '[data-reading]'], ['#curator', '#cur-sessions tbody tr'],
        ['#diagnostics', '#kpi-spend'], ['#runs/lineage', '[data-lineage]'], ['#watch', '#tl']]) {
        await go(hash, selector);
        assert.equal(await S.noOverflow(page), true, `${hash} at ${width}px in ${scheme}`);
      }
      if (scheme === 'light') {
        await page.click('#theme');
        await S.until(page, () => document.documentElement.dataset.theme === 'dark');
      }
    }
    await S.shot(page, `watch-dark-${width}`);
    await page.click('#theme');
    await S.until(page, () => document.documentElement.dataset.theme === 'light');
  });
}

test('chart tooltips escape hostile names and every web/app module is reachable without inline styles', async () => {
  await open();
  const escaped = await page.evaluate(async () => {
    const {transitionsOption, dotsOption} = await import('/app/charts.js');
    const evil = '<img src=x onerror=alert(1)>';
    const trans = transitionsOption([{tool: evil, calls: 5}], [[evil, evil, 5]], x => x);
    const transHtml = trans.tooltip.formatter({value: [0, 0, 5]});
    const dots = dotsOption([{arm: 'a', runs: [{run: evil, target: 1.5}]}], null, 'hours');
    const dotsHtml = dots.tooltip.formatter({name: evil, value: [1.5, 0]});
    return {transHtml, dotsHtml};
  });
  assert.doesNotMatch(escaped.transHtml, /<img\b/i);
  assert.match(escaped.transHtml, /&lt;img/);
  assert.doesNotMatch(escaped.dotsHtml, /<img\b/i);
  assert.match(escaped.dotsHtml, /&lt;img/);

  const fs = require('node:fs');
  const path = require('node:path');
  const appDir = path.join(__dirname, '..', 'web', 'app');
  const all = new Set(fs.readdirSync(appDir).filter(f => f.endsWith('.js')));
  const seen = new Set();
  const walk = file => {
    if (seen.has(file) || !all.has(file)) return;
    seen.add(file);
    const src = fs.readFileSync(path.join(appDir, file), 'utf8');
    assert.doesNotMatch(src, /\sstyle=|setAttribute\(\s*['"]style/, `${file} writes an inline style attribute`);
    for (const match of src.matchAll(/from\s+['"]\.\/([^'"]+\.js)['"]/g)) walk(match[1]);
  };
  const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'index.html'), 'utf8');
  assert.doesNotMatch(html, /\sstyle=/, 'web/index.html writes an inline style attribute');
  for (const match of html.matchAll(/\/app\/([^"'?]+\.js)/g)) walk(match[1]);
  assert.deepEqual([...all].filter(f => !seen.has(f)), [], 'unreachable web/app modules');
  assert.deepEqual(page.problems, []);
});
