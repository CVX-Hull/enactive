#!/usr/bin/env node
// Read-only live spectator observer: drive the gateway page in sandboxed Chrome, record what a human sees.
// It never clicks Pause or any other control, and aborts any unexpected non-GET/HEAD request before transmission.
// Its only permitted non-GET request is one intentional `POST /api/status` (redirect: 'manual'), which the gateway
// must refuse with HTTP 403. Writes <out>/probe.json after valid CLI arguments, even on observation failure.
//   node tools/spectator_probe.cjs --url http://127.0.0.1:PORT/ --out DIR [--session HEX32] [--sibling-session HEX32]
//        [--claim-id HEX32] [--manifest-sha256 HEX64] [--source-commit HEX40]
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {isDeepStrictEqual} = require('node:util');
const S = require('../tests/fixtures/spectator/support.cjs');

const PROBE_SCHEMA = 'spectator-probe/1';
const FETCH_TIMEOUT_MS = 10000;
const RETAINED_RESPONSES = 100;
const SESSION_RE = /^[0-9a-f]{32}$/;

const FLAGS = {
  url: null, out: null, session: SESSION_RE, 'sibling-session': SESSION_RE,
  'claim-id': SESSION_RE, 'manifest-sha256': /^[0-9a-f]{64}$/, 'source-commit': /^[0-9a-f]{40}$/,
};

function parse(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i += 2) {
    const flag = argv[i];
    const value = argv[i + 1];
    const name = flag?.replace(/^--/, '');
    if (!flag?.startsWith('--') || !(name in FLAGS) || value === undefined || value === '' || value.startsWith('--')) {
      throw new Error(`Unknown or incomplete argument: ${flag}`);
    }
    if (FLAGS[name] && !FLAGS[name].test(value)) throw new Error(`--${name} has the wrong form`);
    args[name] = value;
  }
  if (!args.url || !args.out) throw new Error('--url and --out are required');
  const {protocol, hostname} = new URL(args.url);
  if (protocol !== 'http:' || !['127.0.0.1', 'localhost', '[::1]'].includes(hostname)) {
    throw new Error('--url must be a loopback http URL');
  }
  return args;
}

const loadContracts = () => import(pathToFileURL(path.join(__dirname, '..', 'web', 'app', 'contracts.js')).href);

const getJson = (page, route) => page.evaluate(async (r, timeoutMs) => {
  const response = await fetch(r, {cache: 'no-store', signal: AbortSignal.timeout(timeoutMs)});
  let body = null;
  try { body = await response.json(); } catch { /* non-JSON body is recorded as null */ }
  return {status: response.status, body};
}, route, FETCH_TIMEOUT_MS);

const drawnPixels = page => page.evaluate(async () => {
  const {store} = await import('/app/data.js');
  const canvas = document.getElementById('feed');
  const frame = document.getElementById('frame');
  const {width, height} = canvas;
  if (canvas.hidden || !width || !height || frame.naturalWidth !== width || frame.naturalHeight !== height
      || canvas.dataset.sourceId !== store.control.frameSource?.source_id || frame.src !== store.control.frameUrl) {
    return {verified: false, compositing_verified: false, width, height};
  }
  const {data} = canvas.getContext('2d').getImageData(0, 0, width, height);
  const source = new OffscreenCanvas(width, height).getContext('2d');
  source.drawImage(frame, 0, 0);
  const original = source.getImageData(0, 0, width, height).data;
  const seen = new Set();
  let nonOpaque = 0, transparent = 0, bleed = 0;
  for (let i = 0; i < data.length; i += 4) {
    if (data[i + 3] !== 255) nonOpaque++;
    const color = (data[i] << 16) | (data[i + 1] << 8) | data[i + 2];
    if (original[i + 3] === 0) {
      transparent++;
      if (color !== 0) bleed++;
    }
    if (i % 28 === 0 && seen.size < 64) seen.add(color);
  }
  return {verified: seen.size > 1, compositing_verified: nonOpaque === 0 && bleed === 0,
    width, height, distinct_colors_sampled: seen.size, non_opaque_pixels: nonOpaque,
    transparent_source_pixels: transparent, bleed_pixels: bleed};
});

const options = page => page.$$eval('#runpick option', os => os.map(o => ({
  value: o.value, label: o.textContent.trim(),
  optgroup: o.parentElement.tagName === 'OPTGROUP' ? o.parentElement.label : null, selected: o.selected,
})));

async function inspectRenderedSleep(page) {
  await S.visible(page, '#cur-sleep');
  await page.evaluate(() => {
    const details = document.getElementById('cur-sleep');
    if (details && details.tagName === 'DETAILS' && !details.open) details.open = true;
  });
  await S.until(page, () => document.querySelector('#cur-sleep-receipt, #cur-sleep-none'));
  return page.evaluate(() => {
    const receipt = document.getElementById('cur-sleep-receipt');
    const none = document.getElementById('cur-sleep-none');
    const tax = document.getElementById('cur-sleep-tax');
    const spend = document.getElementById('cur-sleep-spend');
    const segment = document.getElementById('cur-sleep-segment');
    return {
      open: Boolean(document.getElementById('cur-sleep')?.open),
      mode: receipt ? 'receipt' : (none ? 'none' : 'missing'),
      none_text: none ? none.innerText.replace(/\s+/g, ' ').trim() : null,
      segment_text: segment ? segment.innerText.replace(/\s+/g, ' ').trim() : null,
      tax_text: tax ? tax.innerText.replace(/\s+/g, ' ').trim() : null,
      spend_text: spend ? spend.innerText.replace(/\s+/g, ' ').trim() : null,
      spend_title: spend ? (spend.getAttribute('title') ?? null) : null,
    };
  });
}

function sleepMatchesRendered(apiSleep, rendered) {
  if (!apiSleep || !rendered || !rendered.open) return false;
  if (apiSleep.source_status !== 'available') {
    if (rendered.mode !== 'none' || !rendered.none_text) return false;
    if (apiSleep.source_status === 'not_configured' || apiSleep.source_status === 'other_run') {
      return rendered.none_text.includes('No summary for this run is attached');
    }
    return rendered.none_text.startsWith('Summary ');
  }
  if (rendered.mode !== 'receipt' || !rendered.segment_text) return false;
  const expectedTitle = apiSleep.spend_usd == null ? '' : String(apiSleep.spend_usd);
  if (rendered.spend_title !== expectedTitle) return false;
  if (apiSleep.tokens) {
    if (!rendered.tax_text) return false;
    const budgetText = apiSleep.tokens.rsi_tax_within_budget ? 'within budget' : 'over budget';
    if (!rendered.tax_text.includes(budgetText)) return false;
  }
  return true;
}

async function inspectRenderedWorkingState(page, summary, workingState, events) {
  const plan = workingState.snapshots.at(-1);
  const parkedItems = (plan?.items ?? []).filter(item => item.status === 'parked');
  const parkedCountsValid = parkedItems.every(item => Number.isSafeInteger(item.parked_cuts) && item.parked_cuts >= 0);
  const expectedItems = (plan?.items ?? []).map(item => [item.id, item.status, item.text, item.ready_when || null,
    item.abandon_when ?? null,
    ...['decisions', 'rewrites', 'cuts'].map(key => String(item.progress[key])),
    item.status === 'parked' ? [String(item.parked_cuts),
      `${item.parked_cuts} ${item.parked_cuts === 1 ? 'cut' : 'cuts'} parked`] : null]);
  expectedItems.sort((a, b) => Number(b[1] === 'active') - Number(a[1] === 'active'));
  const expectedEvents = events.items.map(event => [event.event, event.cause, event.actor,
    event.request_id ?? 'Not recorded', String(event.revision), event.tool_call_id ?? 'Not recorded',
    event.working_state_sha256, event.commit_sha256]);
  if (summary.working_state) {
    await page.$eval('#working-state-dock', dock => {
      for (const details of dock.querySelectorAll('details')) details.open = true;
    });
    await S.visible(page, plan ? '.plan-reader' : '#working-state-dock > details .insuf');
    await S.visible(page, expectedEvents.length ? '.plan-history [data-plan-event]' : '.plan-history > p');
  }
  const rendered = await page.evaluate(() => {
    const dock = document.getElementById('working-state-dock');
    const text = selector => dock?.querySelector(selector)?.textContent ?? null;
    return {
      dock: Boolean(dock),
      active: text('#watch-plan-active')?.trim() ?? null,
      degraded: text('[data-plan-degraded]')?.trim() ?? null,
      sha: text('[data-plan-sha]'),
      aim: text('[data-plan-aim]'),
      situation: text('[data-plan-situation]'),
      active_unchanged_cuts: text('[data-plan-unchanged-cuts]'),
      aim_changed: Boolean(dock?.querySelector('[data-plan-aim-changed]')),
      unchanged_cuts_diff: [text('[data-plan-unchanged-cuts-before]'), text('[data-plan-unchanged-cuts-after]')],
      items: [...(dock?.querySelectorAll('[data-plan-item]') ?? [])].map(row => {
        const parked = row.querySelector('[data-plan-parked-cuts]');
        return [
          row.dataset.planItem, row.dataset.status, row.querySelector('.plan-text')?.textContent,
          row.querySelector('[data-plan-ready]')?.textContent ?? null,
          row.querySelector('[data-plan-abandon]')?.textContent ?? null,
          ...['decisions', 'rewrites', 'cuts'].map(key => row.querySelector(`[data-plan-progress] [data-${key}]`)?.textContent),
          parked ? [parked.dataset.planParkedCuts, parked.textContent] : null,
        ];
      }),
      events: [...(dock?.querySelectorAll('[data-plan-event]') ?? [])].map(row => [
        row.dataset.planEvent, row.dataset.cause, ...Array.from(row.querySelectorAll('dd'), cell => cell.textContent),
      ]),
    };
  });
  const activeItem = plan?.items.find(item => item.status === 'active');
  const expectedActive = plan ? (activeItem ? `active ${activeItem.text}` : 'No active item.') : null;
  const active = rendered.degraded ? rendered.active.slice(0, -rendered.degraded.length).trimEnd() : rendered.active;
  const before = workingState.snapshots[plan?.diff_from_previous?.from_index];
  const hasDiff = Boolean(before);
  const unchangedCutsChanged = hasDiff && plan.diff_from_previous.active_unchanged_cuts_changed;
  return {
    dock_matches_api: rendered.dock === Boolean(summary.working_state) && active === expectedActive,
    snapshot_matches_api: rendered.sha === (plan?.working_state_sha256 ?? null)
      && rendered.situation === (plan ? plan.situation || 'No situation recorded.' : null)
      && rendered.aim === (plan?.aim ?? null)
      && rendered.active_unchanged_cuts === (plan ? String(plan.active_unchanged_cuts) : null)
      && rendered.aim_changed === (hasDiff && Boolean(plan.diff_from_previous.aim_changed))
      && isDeepStrictEqual(rendered.unchanged_cuts_diff, unchangedCutsChanged
        ? [String(before.active_unchanged_cuts), String(plan.active_unchanged_cuts)] : [null, null])
      && parkedCountsValid && isDeepStrictEqual(rendered.items, expectedItems),
    commits_match_api: isDeepStrictEqual(rendered.events, expectedEvents),
    plan_items_checked: rendered.items.length,
    parked_cuts_checked: rendered.items.filter(item => item.at(-1) !== null).length,
    commits_checked: rendered.events.length,
    aim_changed_checked: rendered.aim_changed,
    active_unchanged_cuts_changed_checked: unchangedCutsChanged,
  };
}

async function inspectRenderedIntents(page, prefix, summary, schema) {
  await S.visible(page, '#story');
  const rendered = await page.$$eval('#story [data-kind="step"]', rows => rows.map(row => [
    row.dataset.entry, row.querySelector('.intent:not(.plain)')?.textContent ?? null,
  ]));
  const renderedDeliveries = await page.$$eval('#story [data-kind="knowledge_delivery"]', rows => rows.map(row => {
    const chips = [...row.querySelectorAll('[data-printed-counts] [data-printed]')];
    return [row.dataset.entry, chips.length
      ? Object.fromEntries(chips.map(chip => [chip.dataset.printed, Number(chip.dataset.count)]))
      : null];
  }));
  const renderedCoverage = await page.$$eval('#story [data-kind="knowledge_coverage"]', rows => rows.map(row => {
    const title = row.querySelector('[data-host-coverage]');
    return [row.dataset.entry, title ? {
      stage: title.dataset.hostCoverage || null,
      version: title.dataset.coverageVersion || null,
      request_id: title.dataset.coverageRequest || null,
    } : null];
  }));
  const remaining = new Map(rendered);
  const remainingDeliveries = new Map(renderedDeliveries);
  const remainingCoverage = new Map(renderedCoverage);
  const numericIds = [...rendered, ...renderedDeliveries, ...renderedCoverage].map(([id]) => Number(id)).filter(Number.isSafeInteger);
  let after = numericIds.length ? Math.max(0, Math.min(...numericIds) - 1) : 0;
  let intents = 0, printedChecked = 0, coverageChecked = 0, matches = Boolean(summary.host_telemetry),
    printedMatches = Boolean(summary.host_telemetry), coverageMatches = Boolean(summary.host_telemetry), source = null;
  // Match the visible window by stable entry ID starting at its earliest visible order, so long runs stay bounded.
  for (let i = 0; i < 40; i++) {
    const {status, body} = await getJson(page, `${prefix}/feed?after=${after}&limit=500`);
    source = body?.source ?? source;
    if (status !== 200 || body?.schema !== schema || body.source !== 'host_trace') {
      matches = false;
      printedMatches = false;
      coverageMatches = false;
      break;
    }
    for (const row of body.items) {
      const id = String(row.id);
      if (remaining.has(id)) {
        if (row.intent) intents++;
        matches = matches && remaining.get(id) === (row.intent || null);
        remaining.delete(id);
      }
      if (remainingDeliveries.has(id)) {
        if (row.printed_counts) printedChecked++;
        printedMatches = printedMatches && isDeepStrictEqual(remainingDeliveries.get(id), row.printed_counts ?? null);
        remainingDeliveries.delete(id);
      }
      if (remainingCoverage.has(id)) {
        coverageChecked++;
        coverageMatches = coverageMatches && isDeepStrictEqual(remainingCoverage.get(id), {
          stage: row.stage ?? null,
          version: row.version ?? null,
          request_id: row.request_id ?? null,
        });
        remainingCoverage.delete(id);
      }
    }
    if (!remaining.size && !remainingDeliveries.size && !remainingCoverage.size || body.next == null) {
      // A visible window with no step/delivery/coverage rows cannot certify an API page already carrying them.
      if (!rendered.length && body.items.some(row => row.intent)) matches = false;
      if (!renderedDeliveries.length && body.items.some(row => row.printed_counts)) printedMatches = false;
      if (!renderedCoverage.length && body.items.some(row => row.entry_kind === 'knowledge_coverage')) coverageMatches = false;
      break;
    }
    after = body.next;
  }
  return {source,
    matches_api: matches && remaining.size === 0 && printedMatches && remainingDeliveries.size === 0
      && coverageMatches && remainingCoverage.size === 0,
    rows_checked: rendered.length - remaining.size,
    intents_checked: intents,
    printed_deliveries_checked: printedChecked,
    printed_counts_match_api: printedMatches && remainingDeliveries.size === 0,
    coverage_cards_checked: coverageChecked,
    coverage_matches_api: coverageMatches && remainingCoverage.size === 0};
}

async function inspectRenderedBriefingText(page, prefix, schema) {
  const failure = {matches_api: false, rows_checked: 0, fact_ids_checked: 0};
  const actors = await getJson(page, `${prefix}/knowledge`);
  if (actors.status !== 200 || actors.body?.schema !== schema || !Array.isArray(actors.body.actors)) return failure;
  const selector = '.knowledge-reader [data-reader-actor]';
  await S.go(page, '#memory/usage', selector);
  const actor = actors.body.actors[0];
  if (actor === undefined) {
    const choices = await page.$$eval(`${selector} option`, rows => rows.map(row => row.value).filter(Boolean));
    return {...failure, matches_api: choices.length === 0 && !await page.$('.knowledge-reader [data-briefing-row]')};
  }
  await S.until(page, value => Array.from(document.querySelectorAll('.knowledge-reader [data-reader-actor] option'))
    .some(option => option.value === value), actor);
  await page.select(selector, actor);
  await S.visible(page, '.knowledge-reader [data-reader-request]');
  const response = await getJson(page, `${prefix}/knowledge?actor=${encodeURIComponent(actor)}`);
  if (response.status !== 200 || response.body?.schema !== schema || response.body.actor !== actor
      || !Array.isArray(response.body.events)) return failure;
  const expected = response.body.events.flatMap(event => ['leads', 'index'].flatMap(section =>
    (event[section] || []).map(row => {
      const key = section === 'leads' ? 'lead' : 'index';
      const factIds = row.fact_ids || [];
      const omitted = row.fact_ids_omitted;
      const facts = factIds.length ? `fact_ids: ${factIds.join(', ')}${omitted ? ` (+${omitted} omitted)` : ''}`
        : omitted ? `${omitted} fact_ids omitted` : '';
      const meta = [row.kind, facts].filter(Boolean).join(' · ');
      const prefix = event.outcome === 'undelivered' ? 'Attempted' : 'Delivered';
      return [section, row.id ?? '', row.kind ?? '', JSON.stringify(factIds),
        `${prefix} ${key}: ${row.title || row.id}${meta ? ` (${meta})` : ''}${row[key] ? `: ${row[key]}` : ''}`];
    })));
  const deliveries = response.body.events.filter(event => event.kind === 'briefing' && event.type === 'knowledge-delivery')
    .map(event => String(event.line));
  let rendered = {rows: [], deliveries: []};
  let matches = false;
  await S.waitFor(async () => {
    rendered = await page.evaluate(() => {
      for (const section of document.querySelectorAll('.knowledge-reader details')) section.open = true;
      return {
        rows: Array.from(document.querySelectorAll('.knowledge-reader [data-briefing-row]'), row => [
          row.dataset.briefingSection, row.dataset.briefingId, row.dataset.briefingKind,
          row.dataset.briefingFactIds, row.textContent,
        ]),
        deliveries: Array.from(document.querySelectorAll('.knowledge-reader [data-reader-event-kind="briefing"][data-reader-event-type="knowledge-delivery"]'),
          row => row.dataset.readerEventLine),
      };
    });
    matches = isDeepStrictEqual(rendered.rows, expected) && isDeepStrictEqual(rendered.deliveries, deliveries);
    return matches;
  }, 'rendered briefing row parity').catch(() => {});
  const factIds = expected.reduce((n, row) => n + JSON.parse(row[3]).length, 0);
  return {matches_api: matches, rows_checked: rendered.rows.length, fact_ids_checked: matches ? factIds : 0};
}

async function inspectRenderedEditorial(page, api) {
  const resolutions = api?.hint_resolutions, queue = api?.delayed_outcomes;
  if (!resolutions || !queue) return false;
  await S.visible(page, '#cur-hints');
  await page.$eval('#cur-hints', panel => { panel.open = true; });
  await S.visible(page, '#cur-hints [data-delayed-outcome-source]');
  const rendered = await page.$eval('#cur-hints', panel => {
    const data = (selector, key) => panel.querySelector(selector)?.dataset[key];
    const rows = (selector, keys) => Array.from(panel.querySelectorAll(selector), row => [
      ...keys.map(key => row.dataset[key]), row.querySelector('q')?.textContent ?? row.textContent,
    ]);
    return {
      sources: [data('[data-hint-resolution-source]', 'hintResolutionSource'),
        data('[data-delayed-outcome-source]', 'delayedOutcomeSource')],
      resolution_counts: rows('[data-hint-outcome-count]', ['hintOutcomeCount']),
      queue_counts: rows('[data-delayed-outcome-count]', ['delayedOutcomeCount']),
      resolutions: rows('[data-hint-resolution-row]', ['hintResolutionRow', 'outcome', 'version', 'factIds', 'about', 'excerpt', 'world', 'sourceIds']),
      questions: rows('[data-delayed-outcome-row]', ['delayedOutcomeRow', 'hintId', 'status', 'age', 'factId', 'version', 'citations']),
    };
  });
  return isDeepStrictEqual(rendered.sources, [resolutions.source_status, queue.source_status])
    && isDeepStrictEqual(Object.fromEntries(rendered.resolution_counts),
      Object.fromEntries(Object.entries(resolutions.counts).map(([key, n]) => [key, `${n} ${key}`])))
    && isDeepStrictEqual(rendered.queue_counts, ['open', 'resolved', 'dismissed', 'expired']
      .map(status => [status, `${queue[`${status}_count`] ?? '—'} ${status}`]))
    && isDeepStrictEqual(rendered.resolutions, resolutions.items.map(row => [
      row.hint_id, row.outcome, row.publication_version ?? '', JSON.stringify(row.fact_ids), JSON.stringify(row.about),
      row.excerpt ?? '', row.world ?? '', JSON.stringify(row.source_ids ?? []),
      row.excerpt ?? [row.hint_id, row.outcome, row.publication_version, ...row.fact_ids,
        row.about.length ? `about ${row.about.join(', ')}` : null].filter(Boolean).join(' · '),
    ]))
    && isDeepStrictEqual(rendered.questions, queue.items.map(row => [
      row.question_id, row.hint_id, row.status, String(row.windows_elapsed), row.resolved_by_fact_id ?? '',
      row.resolved_in_version ?? '', JSON.stringify(row.resolved_citations),
      [row.question_text, row.status, `${row.windows_elapsed} window${row.windows_elapsed === 1 ? '' : 's'}`,
        ...(row.resolved_by_fact_id ? [row.resolved_by_fact_id, row.resolved_in_version, row.resolved_citations.join(', ')] : [])].join(' · '),
    ]));
}

async function inspectRenderedPoll(page, api, schema) {
  if (!api) return false;
  const poll = api.status;
  if (poll && poll.status_schema !== schema) return false;
  await S.visible(page, '#cur-wal');
  await page.$eval('#cur-wal', panel => { panel.open = true; });
  await S.visible(page, '#cur-wal [data-poll-id], #cur-wal [data-poll-status]');
  const rendered = await page.$eval('#cur-wal', panel => {
    const row = panel.querySelector('[data-poll-id]');
    if (!row) return {status:panel.querySelector('[data-poll-status]')?.dataset.pollStatus};
    return {id:Number(row.dataset.pollId), decision:row.querySelector('[data-poll-decision]')?.dataset.pollDecision,
      endpoint:row.querySelector('[data-poll-endpoint]')?.dataset.pollEndpoint,
      walls:Object.fromEntries(Array.from(row.querySelectorAll('[data-coverage-milestone]'), node =>
        [node.dataset.coverageMilestone, Number(node.dataset.wall)]))};
  });
  if (!poll) return rendered.status === api.source_status;
  const delivery = poll.coverage_delivery;
  const hasDelivery = Boolean(delivery && delivery !== 'unknown' && typeof delivery === 'object');
  const walls = Object.fromEntries(Object.entries(hasDelivery ? delivery : {}).filter(([key, value]) => key.endsWith('_wall') && Number.isFinite(value)));
  return isDeepStrictEqual(rendered, {id:poll.poll_id, decision:poll.decision.disposition,
    ...(hasDelivery ? {endpoint:delivery.operation_id || ''} : {}), walls});
}

async function observe(page, args, record, contracts) {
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
  record.runpick_selected = record.runpick.find(o => o.selected)?.value ?? null;
  await page.screenshot({path: path.join(args.out, 'watch.png')});

  const status = await getJson(page, '/api/status');
  record.status = {http: status.status, session: status.body?.session ?? null, schema: status.body?.schema ?? null};
  const session = args.session || (SESSION_RE.test(status.body?.session || '') ? status.body.session : null);
  record.resolved_session = session;
  record.session_matched = args.session ? status.body?.session === args.session : Boolean(session);

  const runs = await getJson(page, '/api/view/runs');
  record.runs_http = runs.status;
  record.runs_schema = runs.body?.schema ?? null;

  const reads = {};
  const bodies = {};
  let apiSleep = null;
  if (session) {
    const prefix = `/api/view/run/${session}`;
    for (const name of ['summary', 'working-state', 'working-state/events', 'curator']) {
      const {status: http, body} = await getJson(page, `${prefix}/${name}`);
      reads[name] = {http, schema: body?.schema ?? null};
      bodies[name] = body;
      if (name === 'working-state') {
        record.working_state = {
          available: body?.available ?? null,
          intermediate_commits_without_bytes: body?.intermediate_commits_without_bytes ?? null,
        };
      }
      if (name === 'curator') {
        apiSleep = body?.sleep_consolidation ?? null;
        record.curator = {
          sleep_consolidation: apiSleep && {
            sleep_id: apiSleep.sleep_id ?? null,
            source_status: apiSleep.source_status ?? null,
            spend_usd: apiSleep.spend_usd ?? null,
            tokens: apiSleep.tokens ?? null,
            wake_segment: apiSleep.wake_segment ?? null,
          },
          rendered_sleep: null,
          rendered_sleep_matches_api: false,
          rendered_hints_matches_api: false,
          rendered_poll_matches_api: false,
        };
      }
    }
    if (record.session_matched && record.runpick_selected === session
        && ['summary', 'working-state', 'working-state/events'].every(name =>
          reads[name].http === 200 && reads[name].schema === contracts.SPECTATOR_VIEW)) {
      let currentBodies = bodies;
      await S.waitFor(async () => {
        const checked = await inspectRenderedWorkingState(page, currentBodies.summary,
          currentBodies['working-state'], currentBodies['working-state/events']);
        record.rendered_working_state = checked;
        if (checked.dock_matches_api && checked.snapshot_matches_api && checked.commits_match_api) return true;
        const fresh = {};
        for (const name of ['summary', 'working-state', 'working-state/events']) {
          const {status: http, body} = await getJson(page, `${prefix}/${name}`);
          if (http !== 200 || body?.schema !== contracts.SPECTATOR_VIEW) return false;
          fresh[name] = body;
        }
        currentBodies = fresh;
        return false;
      }, 'rendered working-state parity', 9000).catch(() => {});
      record.rendered_intents = await inspectRenderedIntents(page, prefix, currentBodies.summary, contracts.SPECTATOR_VIEW);
      record.rendered_briefing_text = await inspectRenderedBriefingText(page, prefix, contracts.SPECTATOR_VIEW);
    }
  }
  record.reads = reads;

  // The one intentional mutation-shaped request: the gateway must refuse it with HTTP 403 without redirect.
  page.allowProbePostStatus = true;
  try {
    record.post_status_http = await page.evaluate(async timeoutMs => {
      const response = await fetch('/api/status', {
        method: 'POST', body: '{}', redirect: 'manual', signal: AbortSignal.timeout(timeoutMs),
      });
      return response.status;
    }, FETCH_TIMEOUT_MS);
  } finally { page.allowProbePostStatus = false; }

  await S.go(page, '#curator', '#cur-sleep');
  const renderedSleep = await inspectRenderedSleep(page);
  if (record.curator) {
    record.curator.rendered_sleep = renderedSleep;
    record.curator.rendered_sleep_matches_api = sleepMatchesRendered(apiSleep, renderedSleep);
    await S.waitFor(async () => {
      const {status, body} = await getJson(page, `/api/view/run/${session}/curator`);
      record.curator.rendered_hints_matches_api = status === 200 && body?.schema === contracts.SPECTATOR_VIEW
        && await inspectRenderedEditorial(page, body);
      record.curator.rendered_poll_matches_api = status === 200 && body?.schema === contracts.SPECTATOR_VIEW
        && await inspectRenderedPoll(page, body.latest_poll, contracts.CURATOR_RUNNER_POLL);
      return record.curator.rendered_hints_matches_api && record.curator.rendered_poll_matches_api;
    }, 'rendered curator editorial parity').catch(() => {});
  }
  await page.screenshot({path: path.join(args.out, 'curator.png'), fullPage: true});

  await S.go(page, '#diagnostics', '#app');
  await new Promise(r => setTimeout(r, 400));
  await page.screenshot({path: path.join(args.out, 'diagnostics.png'), fullPage: true});

  if (args['sibling-session']) {
    const sibling = args['sibling-session'];
    await S.pickSession(page, sibling);
    const {status: sibHttp, body: sibBody} = await getJson(page, `/api/view/run/${sibling}/curator`);
    const sibSleep = sibBody?.sleep_consolidation ?? null;
    await S.go(page, '#curator', '#cur-sleep');
    const sibRendered = await inspectRenderedSleep(page);
    record.sibling = {
      session: sibling,
      http: sibHttp,
      schema: sibBody?.schema ?? null,
      sleep_source_status: sibSleep?.source_status ?? null,
      rendered_sleep: sibRendered,
      rendered_sleep_matches_api: sleepMatchesRendered(sibSleep, sibRendered),
    };
    if (session) await S.pickSession(page, session);
  }
  await S.go(page, '#watch', '#feed');
  record.final_hash = await page.evaluate(() => location.hash);
  record.contracts_expected = {status: contracts.COMPUTER_STATUS, view: contracts.SPECTATOR_VIEW};
}

async function installReadOnlyGuard(page, origin) {
  await page.setRequestInterception(true);
  page.on('request', request => {
    const target = new URL(request.url());
    const method = request.method();
    if (target.origin !== origin) {
      page.problems.push(`external request: ${request.url()}`);
      return void request.abort('blockedbyclient').catch(() => {});
    }
    const isSafeRead = method === 'GET' || method === 'HEAD';
    const isAllowedProbe = method === 'POST' && target.pathname === '/api/status' && page.allowProbePostStatus === true;
    if (!isSafeRead && !isAllowedProbe) {
      page.problems.push(`blocked mutation: ${method} ${target.pathname}`);
      if (page.diagnostics.blocked_mutations.length < 500) {
        page.diagnostics.blocked_mutations.push({method, pathname: target.pathname});
      }
      return void request.abort('blockedbyclient').catch(() => {});
    }
    return void request.continue().catch(() => {});
  });
}

function openReadOnlyPage(browser, url, diagnosticsOut = null) {
  return S.open(browser, url, {strictConsole: true, diagnosticsOut, beforeNavigate: installReadOnlyGuard});
}

async function main() {
  const args = parse(process.argv.slice(2));
  const contracts = await loadContracts();
  fs.mkdirSync(args.out, {recursive: true});
  const record = {
    schema: PROBE_SCHEMA, captured_started_at: new Date().toISOString(), captured_ended_at: null,
    url: args.url, session: args.session ?? null, claim_id: args['claim-id'] ?? null,
    manifest_sha256: args['manifest-sha256'] ?? null, source_commit: args['source-commit'] ?? null,
    ok: false, error: null,
  };
  const diagBox = {};
  let browser, page;
  try {
    browser = await S.launch();
    page = await openReadOnlyPage(browser, args.url, diagBox);
    await observe(page, args, record, contracts);
  } catch (error) {
    record.error = String(error.message || error).slice(0, 2000);
  } finally {
    try {
      await page?.close().catch(() => {});
    } finally {
      await browser?.close().catch(() => {});
    }
  }
  const d = page?.diagnostics ?? diagBox.diagnostics;
  const problems = page?.problems ?? diagBox.problems ?? [];
  const allResponses = d?.responses ?? [];
  const retained = allResponses.slice(0, RETAINED_RESPONSES);
  const responseTotal = d?.response_total ?? allResponses.length;
  record.console_errors = d?.console_errors ?? [];
  record.page_errors = d?.page_errors ?? [];
  record.request_failed = d?.request_failed ?? [];
  record.blocked_mutations = d?.blocked_mutations ?? [];
  record.allowed_probe_403 = d?.allowed_probe_403 ?? null;
  record.unexpected_http_errors = problems.filter(p => p.startsWith('http '));
  record.http_errors_seen = allResponses.filter(r => r.status >= 400).length;
  record.response_total = responseTotal;
  record.response_count = responseTotal;
  record.responses_retained = retained.length;
  record.responses_truncated = Math.max(0, responseTotal - retained.length);
  record.responses = retained;
  record.problems = problems;

  const requiredReads = ['summary', 'working-state', 'working-state/events', 'curator'];
  const readsOk = requiredReads.every(name =>
    record.reads?.[name]?.http === 200 && record.reads?.[name]?.schema === contracts.SPECTATOR_VIEW);
  const statusOk = record.status?.http === 200 && record.status?.schema === contracts.COMPUTER_STATUS
    && Boolean(record.resolved_session);
  const runsOk = record.runs_http === 200 && record.runs_schema === contracts.SPECTATOR_VIEW;
  const pickerOk = Boolean(record.resolved_session) && record.runpick_selected === record.resolved_session;
  const workingStateOk = record.working_state?.intermediate_commits_without_bytes === 0;
  const renderedState = record.rendered_working_state;
  const renderedStateOk = renderedState?.dock_matches_api && renderedState.snapshot_matches_api && renderedState.commits_match_api;
  const sleepOk = record.curator?.rendered_sleep_matches_api === true;
  const siblingOk = !args['sibling-session'] || (
    record.sibling?.http === 200
    && record.sibling?.schema === contracts.SPECTATOR_VIEW
    && record.sibling?.sleep_source_status === 'other_run'
    && record.sibling?.rendered_sleep_matches_api === true
  );
  record.ok = !record.error
    && record.problems.length === 0
    && record.blocked_mutations.length === 0
    && record.post_status_http === 403
    && record.allowed_probe_403 !== null
    && record.feed?.drawn_pixels_verified === true
    && record.feed.pixels.compositing_verified === true
    && statusOk
    && record.session_matched === true
    && pickerOk
    && runsOk
    && readsOk
    && workingStateOk
    && renderedStateOk
    && record.rendered_intents?.matches_api === true
    && record.rendered_briefing_text?.matches_api === true
    && record.curator?.rendered_hints_matches_api === true
    && record.curator?.rendered_poll_matches_api === true
    && sleepOk
    && siblingOk;
  record.captured_ended_at = new Date().toISOString();
  fs.writeFileSync(path.join(args.out, 'probe.json'), JSON.stringify(record, null, 2) + '\n');
  console.log(JSON.stringify({ok: record.ok, out: path.join(args.out, 'probe.json')}));
  process.exitCode = record.ok ? 0 : 1;
}

if (require.main === module) main().catch(error => { console.error(error.message); process.exitCode = 2; });
module.exports = {PROBE_SCHEMA, parse, sleepMatchesRendered, openReadOnlyPage, inspectRenderedPoll};
