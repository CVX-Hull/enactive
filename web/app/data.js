// Viewer data: a tiny store, the only place that fetches /api/view/*, and the pollers.
// Any 503, timeout or network error from a viewer route means "viewer unavailable":
// interpretive panels grey out and the strip says so. Nothing here touches the control
// strip or Pause (those live in control.js).
import {useState, useEffect} from './ui.js';
import {SPECTATOR_VIEW as API} from './contracts.js';

export {API};
export const recordedPage = location.pathname === '/recorded/';
const VIEW_TIMEOUT_MS = 4000;
export const SUMMARY_MS = 2000;
export const RUNS_MS = 10000;
export const LIMIT = 500;
/** The most steps the page holds: a window of the run around the playhead, paged by sequence, never the whole run. */
export const STEP_WINDOW = 2000;
/** A live feed re-reads this many of its newest entries: pending calls settle and findings may be added late. */
const FEED_OVERLAP = 60;
/** Every this many polls a live feed is read whole, for a finding placed further back than the overlap. */
const FEED_WHOLE = 30;

/* ---------------------------------------------------------------- store */
const subscribers = new Set();
/** `feedFinalized` is the recorded state ('final', or 'live' for a run never finalized) in which a run that is no longer
 *  live had its whole feed read; null while it is live, so the last passes' findings are read once more when it ends. */
const EMPTY_RUN = {summary: null, steps: [], stepsExtent: null, amendedThrough: 0, feed: [], feedMeta: null, feedFinalized: null, feedFinalCursor: null, cursor: null, inspect: null, held: false, planFocus: null};
export const store = {
  viewerOk: true, viewerSeen: false, lastOk: null, recoveryEpoch: 0,
  runs: null, runId: null, // runId: the selected run's session, the only name two runs never share
  runsTotal: 0, skippedNonCurrent: 0,   // older-core stores the viewer did not list
  ...EMPTY_RUN,            // cursor: null = following live; otherwise a step seq. inspect: a feed entry ID. held: the view is frozen
  control: {ok: null, status: null, frameUrl: null},
  stageLive: false,        // the Watch stage is showing the live control-path frame
  themeEpoch: 0,
  feedWide: savedFlag('feed-wide'),   // the player spans the page (#437); a per-browser view choice
};
function savedFlag(key) {
  try { return localStorage.getItem(key) === 'yes'; } catch { return false; }
}
export function setFeedWide(wide) {
  try { localStorage.setItem('feed-wide', wide ? 'yes' : 'no'); } catch { /* no storage */ }
  set({feedWide: wide});
}
export function set(patch) {
  Object.assign(store, patch);
  for (const f of subscribers) f();
}
export function subscribeStore(listener) {
  subscribers.add(listener);
  return () => { subscribers.delete(listener); };
}
export function useStore() {
  const [, force] = useState(0);
  useEffect(() => {
    const f = () => force(n => n + 1);
    subscribers.add(f);
    f();   // a change between the first render and this effect would otherwise be missed
    return () => subscribers.delete(f);
  }, []);
  return store;
}

/* ---------------------------------------------------------------- fetching */
export class ViewerDown extends Error {}
/** A route that answered, but with nothing for this question (a 404 or 409): it greys nothing else. */
export class RouteError extends Error {
  constructor(message, status) { super(message); this.status = status; }
}

export async function viewerGet(path, schema = API) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), VIEW_TIMEOUT_MS);
  let response;
  try {
    response = await fetch(`/api/view/${path}`, {signal: controller.signal, cache: 'no-store', credentials: 'same-origin'});
  } catch {
    markViewer(false);
    throw new ViewerDown('Viewer unavailable');
  } finally { clearTimeout(timer); }
  if (response.status === 503) { markViewer(false); throw new ViewerDown('Viewer unavailable'); }
  let body = null;
  try { body = await response.json(); } catch { /* not JSON */ }
  if (!response.ok) {
    if (response.status >= 500) { markViewer(false); throw new ViewerDown('Viewer unavailable'); }
    markViewer(true);
    if (response.status === 413) throw new RouteError('Response too large (HTTP 413); select a request or fewer entries.', 413);
    throw new RouteError(body && body.error ? String(body.error) : `The viewer has nothing here (HTTP ${response.status})`, response.status);
  }
  if (!body || body.schema !== schema) {
    markViewer(false);
    throw new ViewerDown('Unsupported viewer response');
  }
  markViewer(true);
  return body;
}
function markViewer(ok) {
  if (ok) {
    if (!store.viewerOk || !store.viewerSeen) {
      const recovered = !store.viewerOk;
      set({viewerOk: true, viewerSeen: true, lastOk: Date.now(), recoveryEpoch: recovered ? store.recoveryEpoch + 1 : store.recoveryEpoch});
      announce();
    } else store.lastOk = Date.now();
  } else {
    outageSinceSettle = true;
    if (store.viewerOk || !store.viewerSeen) { set({viewerOk: false, viewerSeen: true}); announce(); }
  }
}

export const runPath = (run, tail) => `run/${encodeURIComponent(run)}/${tail}`;
export const framePath = (run, sourceId) => `/api/view/${runPath(run, `frame/${encodeURIComponent(sourceId)}`)}`;

/** Fetch one viewer route into component state, again on an interval if it has one. A one-shot read (`every` 0) that
 *  failed is repeated when the viewer returns; one that succeeded is of something that does not change, and is kept.
 *  The error stays with this route: a 404 or 409 here is a calm notice in its own panel and greys nothing else. */
export function useView(path, every = 5000, schema = API, refresh = 0) {
  const [state, setState] = useState({path: null, data: null, error: null});
  useEffect(() => {
    if (!path) return undefined;
    let dead = false, timer, failed = false, failedEpoch = store.recoveryEpoch;
    const run = async () => {
      const startEpoch = store.recoveryEpoch;
      failed = false;
      try {
        const data = await viewerGet(path, schema);
        if (!dead) setState({path, data, error: null});
      } catch (error) {
        if (!dead) {
          failed = true;
          failedEpoch = startEpoch;
          if (!every && !(error instanceof RouteError) && store.recoveryEpoch > startEpoch) {
            void run();
            return;
          }
          setState(s => ({path, data: s.path === path && !(error instanceof RouteError) ? s.data : null, error}));
        }
      }
      if (!dead && every) timer = setTimeout(run, every);
    };
    const onChange = () => {
      if (failed && !every && !dead && store.recoveryEpoch > failedEpoch) void run();
    };
    subscribers.add(onChange);
    void run();
    return () => { dead = true; clearTimeout(timer); subscribers.delete(onChange); };
  }, [path, every, schema, refresh]);
  return state.path === path ? state : {path, data: null, error: null};
}

/* ---------------------------------------------------------------- run polling */
let generation = 0;
let windowGen = 0;
/** Pages of a list route (`items`, `next`), continuing from the known cursor until it ends. */
async function pages(path, after, token, most = 40) {
  let items = [], last = null, next = after, done = false;
  for (let page = 0; page < most; page++) {
    const body = await viewerGet(`${path}${path.includes('?') ? '&' : '?'}after=${next}&limit=${LIMIT}`);
    if (token !== generation) return null;
    items = items.concat(body.items || []);
    last = body;
    if (body.next === null || body.next === undefined) { done = true; next = null; break; }
    next = body.next;
  }
  return {items, last, next, done};
}

/* The step window (#1191). The page holds at most STEP_WINDOW steps of the run, paged by sequence: the newest ones while
 * the window reaches the run's last step (it then follows the run, dropping its oldest steps), or a stretch of history
 * around the playhead. Moving past either edge, or jumping to a step outside it, reads the neighbouring page. */
const lastSeq = () => (store.steps.length ? store.steps[store.steps.length - 1].seq : 0);
const firstSeq = () => (store.steps.length ? store.steps[0].seq : 0);
/** The run's extent as the newest step page stated it; null until a page states one. */
function extentOf(body) {
  return body && Number.isInteger(body.total) ? {first: body.first_seq, last: body.last_seq, total: body.total} : store.stepsExtent;
}
/** Whether the window holds the run's newest step, so new steps belong at its end. */
export const windowAtHead = () => !store.stepsExtent || !store.steps.length || lastSeq() >= (store.stepsExtent.last ?? 0);
/** Whether older steps exist before the window. */
export const windowHasEarlier = () => !!store.stepsExtent && store.steps.length > 0 && store.stepsExtent.first !== null && firstSeq() > store.stepsExtent.first;
/** Keep the window within bounds: the steps nearest the playhead, or the newest ones while following. */
function bounded(steps, keepTail) {
  if (steps.length <= STEP_WINDOW) return steps;
  if (keepTail) return steps.slice(steps.length - STEP_WINDOW);
  const at = store.cursor === null ? steps.length - 1 : Math.max(0, steps.findIndex(s => s.seq >= store.cursor));
  const start = Math.max(0, Math.min(steps.length - STEP_WINDOW, at - STEP_WINDOW / 2));
  return steps.slice(start, start + STEP_WINDOW);
}
/** A navigation intent (a move, a jump, following live, another run): it supersedes every window read already in
 *  flight, which then drops its page instead of joining it to a window it was not read for. */
const navigate = () => ++windowGen;
/** Read the run's new steps into the window; returns the record's amendment number the page stated (or null). A poll
 *  joins its page only to the window it started from: the same generation and the same first and last step. */
async function pollSteps(run, token) {
  const wg = windowGen, first = firstSeq(), last = lastSeq();
  const current = () => token === generation && wg === windowGen && firstSeq() === first && lastSeq() === last;
  if (!store.steps.length) {
    // First read of a run: when it fits in one page, start at the beginning (`after=0`); otherwise jump to the newest page.
    const latest = store.summary && Number.isInteger(store.summary.latest_step_seq) ? store.summary.latest_step_seq : null;
    const body = await viewerGet(runPath(run, latest === null || latest <= LIMIT ? `steps?after=0&limit=${LIMIT}` : `steps?before=${latest + 1}&limit=${LIMIT}`));
    if (!current() || store.steps.length) return {amended: null, done: false};
    set({steps: bounded(body.items || [], true), stepsExtent: extentOf(body), amendedThrough: body.amended_through ?? 0});
    return {amended: null, done: true};
  }
  if (store.cursor !== null && !windowAtHead()) {
    // A window in history stays where the owner put it; only the run's extent is refreshed. A followed window catches
    // up with the run a few pages per poll.
    const body = await viewerGet(runPath(run, `steps?after=${last}&limit=1`));
    if (!current()) return {amended: null, done: false};
    set({stepsExtent: extentOf(body)});
    return {amended: body.amended_through ?? null, done: true};
  }
  const found = await pages(runPath(run, 'steps'), last, token, Math.ceil(STEP_WINDOW / LIMIT));
  if (!found || !current()) return {amended: null, done: false};
  set({steps: found.items.length ? bounded(store.steps.concat(found.items), store.cursor === null) : store.steps, stepsExtent: extentOf(found.last)});
  return {amended: found.last ? found.last.amended_through ?? null : null, done: Boolean(found.done)};
}
/** Evictions settled after steps were read, read only when a step page states a newer amendment than the page holds:
 *  a frame evicted after its step loaded then shows as evicted, never as a broken image. */
async function pollAmendments(run, token, target) {
  let after = store.amendedThrough;
  if (!Number.isInteger(target) || target <= after) return true;
  for (let page = 0; page < 8; page++) {
    const body = await viewerGet(runPath(run, `frame-amendments?after=${after}&limit=${LIMIT}`));
    if (token !== generation) return false;
    const changed = new Map((body.items || []).map(item => [item.seq, item.frame_availability]));
    const steps = changed.size ? store.steps.map(s => (changed.has(s.seq) ? {...s, frame_availability: changed.get(s.seq)} : s)) : store.steps;
    after = body.next ?? body.amended_through ?? after;
    set({steps, amendedThrough: after});
    if (body.next === null || body.next === undefined) return true;
  }
  return after >= target;
}
/** Bring a navigation page up to the window's amendment number before installing it. The final record may have
 *  folded live amendments into its step rows and reset the watermark. If catch-up stalls, refetch the same page once.
 *  Install in the same turn as the check that the navigation and run are still current. */
async function installAmended(run, token, wg, path, install) {
  const current = () => token === generation && wg === windowGen;
  let body = await viewerGet(path);
  if (!current() || !body.items?.length) return;
  let items = body.items, after = body.amended_through ?? 0, resetThrough;
  while (after < store.amendedThrough) {
    const amendments = await viewerGet(runPath(run, `frame-amendments?after=${after}&limit=${LIMIT}`));
    if (!current()) return;
    const changed = new Map((amendments.items || []).map(item => [item.seq, item.frame_availability]));
    const next = amendments.next ?? amendments.amended_through ?? after;
    if (!changed.size || !(next > after)) {
      const applied = store.amendedThrough;
      body = await viewerGet(path);
      if (!current() || !body.items?.length) return;
      const fresh = body.amended_through ?? 0;
      // A poll may have applied newer amendments while the replacement page was in flight.
      if (fresh < store.amendedThrough && store.amendedThrough !== applied) return;
      items = body.items;
      resetThrough = Math.min(fresh, store.amendedThrough);
      break;
    }
    items = items.map(s => (changed.has(s.seq) ? {...s, frame_availability: changed.get(s.seq)} : s));
    after = next;
  }
  install(items, {stepsExtent: extentOf(body), amendedThrough: resetThrough ?? store.amendedThrough});
}
/** Read the page before or after the window, keeping at most STEP_WINDOW steps. Returns whether any step was added. */
export async function extendWindow(direction) {
  const run = store.runId, token = generation, wg = navigate();
  if (!run || !store.steps.length) return false;
  const path = runPath(run, direction < 0 ? `steps?before=${firstSeq()}&limit=${LIMIT}` : `steps?after=${lastSeq()}&limit=${LIMIT}`);
  let added = false;
  await installAmended(run, token, wg, path, (items, page) => {
    const known = new Set(store.steps.map(s => s.seq));
    const fresh = items.filter(s => !known.has(s.seq));
    if (!fresh.length) return;
    const joined = direction < 0 ? fresh.concat(store.steps) : store.steps.concat(fresh);
    const trimmed = joined.length <= STEP_WINDOW ? joined : direction < 0 ? joined.slice(0, STEP_WINDOW) : joined.slice(joined.length - STEP_WINDOW);
    set({steps: trimmed, ...page});
    added = true;
  });
  return added;
}
/** Make the window hold `seq` (a jump into history), reading the page around it when it is outside. */
async function ensureSeq(seq) {
  const run = store.runId, token = generation;
  if (!run || (store.steps.length && seq >= firstSeq() && seq <= lastSeq())) return;
  const wg = navigate();
  const path = runPath(run, `steps?after=${Math.max(0, seq - LIMIT / 2 - 1)}&limit=${LIMIT}`);
  await installAmended(run, token, wg, path, (items, page) => set({steps: items, ...page}));
}
/** Make the window hold the step that recorded `sourceId`, and return that step (null when the record has none). */
export async function stepOfSource(sourceId) {
  const run = store.runId, token = generation;
  const held = store.steps.find(s => s.source_id === sourceId);
  if (held || !run) return held || null;
  const wg = navigate();
  const path = runPath(run, `steps?source=${encodeURIComponent(sourceId)}&limit=${LIMIT}`);
  let found = null;
  try {
    await installAmended(run, token, wg, path, (items, page) => {
      found = items.find(s => s.source_id === sourceId) || null;
      set({steps: items, ...page});
    });
  } catch (error) {
    if (error instanceof RouteError) return null;
    throw error;
  }
  return found;
}

/** Resolves true once the selected run is not live and everything it has is held, so polling it can stop. */
async function pollRunOnce(run, token) {
  const prevState = store.summary ? store.summary.state : null;
  const summary = await viewerGet(runPath(run, 'summary'));
  if (token !== generation) return false;
  const becameFinal = prevState !== null && prevState !== 'final' && summary.state === 'final';
  if (becameFinal) {
    // Finalization replaces the evaluation record, folds live evictions into step rows and resets the amendment
    // watermark; reload the held step window around the playhead and restart feed pagination from scratch.
    set({summary, feedFinalCursor: null, feedFinalized: null});
    const wg = navigate();
    const anchor = store.cursor !== null && !windowAtHead() ? store.cursor : null;
    const latest = Number.isInteger(summary.latest_step_seq) ? summary.latest_step_seq : null;
    const path = anchor !== null
      ? runPath(run, `steps?after=${Math.max(0, anchor - LIMIT / 2 - 1)}&limit=${LIMIT}`)
      : runPath(run, latest === null || latest <= LIMIT ? `steps?after=0&limit=${LIMIT}` : `steps?before=${latest + 1}&limit=${LIMIT}`);
    const body = await viewerGet(path);
    if (token !== generation || wg !== windowGen) return false;
    set({steps: bounded(body.items || [], anchor === null), stepsExtent: extentOf(body), amendedThrough: body.amended_through ?? 0});
    announce();
    await pollFeed(run, token, summary);
    const parked = store.cursor !== null && !windowAtHead();
    const stepsCaughtUp = parked || latest === null || latest === 0 || lastSeq() >= latest;
    return token === generation && summary.live === false && store.feedFinalized === summary.state && stepsCaughtUp;
  }
  set({summary});
  const stepResult = await pollSteps(run, token);
  if (token !== generation) return false;
  const amendmentsDone = await pollAmendments(run, token, stepResult.amended);
  if (token !== generation) return false;
  announce();
  await pollFeed(run, token, summary);
  const parked = store.cursor !== null && !windowAtHead();
  const latest = Number.isInteger(summary.latest_step_seq) ? summary.latest_step_seq : null;
  const stepsCaughtUp = stepResult.done && (parked || latest === null || latest === 0 || lastSeq() >= latest);
  // A run the viewer reports as not live (final or unfinished) stops polling only once its followed step window,
  // frame amendments, and whole feed are all caught up.
  return token === generation && summary.live === false && store.feedFinalized === summary.state && stepsCaughtUp && amendmentsDone;
}

let feedPolls = 0;
/** The feed's recent part replaces what was held from the same point on, so an entry that moved or settled is not kept
 *  twice. A run that is no longer live has its feed read whole (continuing past 40 pages until `next` is null), after
 *  which it does not change. */
async function pollFeed(run, token, {live, state}) {
  if (!live && store.feedFinalized === state) return;
  const continuingFinal = !live && store.feedFinalCursor !== null;
  const whole = !continuingFinal && (!live || !store.feedMeta || feedPolls++ % FEED_WHOLE === FEED_WHOLE - 1);
  const keep = continuingFinal ? store.feed.length : whole ? 0 : Math.max(0, store.feed.length - FEED_OVERLAP);
  const cursor = continuingFinal ? store.feedFinalCursor : keep ? store.feed[keep - 1].order : 0;
  const found = await pages(runPath(run, 'feed'), cursor, token);
  if (!found || token !== generation) return;
  const {source, total, counts} = found.last;
  const read = new Set(found.items.map(e => e.id));
  set({
    feed: store.feed.slice(0, keep).filter(e => !read.has(e.id)).concat(found.items),
    feedMeta: {source, total, counts},
    feedFinalized: !live && found.done ? state : null,
    feedFinalCursor: !live && !found.done ? found.next : null,
  });
}

// Until the owner picks a run, the page follows the live run, including one listed after the first load.
let ownerPicked = false;
export function selectRun(session) {
  ownerPicked = true;
  if (session === store.runId) return;
  generation++;
  navigate();
  set({runId: session, ...EMPTY_RUN});
  announce();
  // The new run's data is wanted now, not at the next tick of the old run's poll.
  if (!loopInFlight) { clearTimeout(runTimer); void loop(); }
}
/** The session of a run named by its session or by its run name, as the viewer's own routes resolve one. */
export function sessionOf(name) {
  const runs = store.runs || [];
  const found = runs.find(r => r.session === name) || runs.find(r => r.run === name);
  return found ? found.session : null;
}

let runsTimer = null, runTimer = null;
/** True while one poll of the selected run is running: there is never a second chain of polls beside it. */
let loopInFlight = false;
/** True once the selected run is settled: its poll is not rescheduled until `loadRuns` finds a reason to resume it. */
let loopSettled = false;
/** Set whenever any viewer route sees an outage; cleared when `loop` refreshes the selected run. */
let outageSinceSettle = false;
/** Map a summary's `(live, state)` onto the catalog's `runs[].state` vocabulary (`live` / `final` / `unfinished`). */
const summaryCatalogState = s => (s.live ? 'live' : s.state === 'final' ? 'final' : 'unfinished');
async function loadRuns() {
  const wasOk = store.viewerOk;
  try {
    const listing = await pages('runs', 0, generation);
    const runs = listing ? listing.items : store.runs || [];
    const recovered = !wasOk || outageSinceSettle;
    const patch = {runs};
    if (listing) Object.assign(patch, {runsTotal: listing.last.total ?? runs.length, skippedNonCurrent: listing.last.skipped_non_current || 0});
    const live = runs.find(r => r.state === 'live');
    const shown = runs.some(r => r.session === store.runId);
    if (!store.runId || !shown || (!ownerPicked && live && live.session !== store.runId)) {
      const pick = live || runs[0];
      if (pick) { generation++; Object.assign(patch, {runId: pick.session, ...EMPTY_RUN}); }
    }
    set(patch);
    announce();
    // A stopped poll of a settled run resumes when another run is chosen, the catalog reports a different liveness
    // state than the held summary, or the viewer comes back from an outage.
    const entry = runs.find(r => r.session === store.runId);
    if (loopSettled && !loopInFlight && (patch.runId !== undefined || recovered
        || (entry && store.summary && entry.state !== summaryCatalogState(store.summary)))) {
      clearTimeout(runTimer); void loop();
    }
  } catch { /* viewerGet marked the outage */ }
  runsTimer = setTimeout(loadRuns, store.viewerOk ? RUNS_MS : 3000);
}
async function loop() {
  if (loopInFlight) return;
  loopInFlight = true;
  loopSettled = false;
  outageSinceSettle = false;
  clearTimeout(runTimer);
  try {
    if (store.runId) {
      const token = generation;
      try { loopSettled = await pollRunOnce(store.runId, token); } catch { /* outage or missing run: keep what we have, greyed */ }
    }
  } finally {
    loopInFlight = false;
    clearTimeout(runTimer);
    if (!loopSettled) runTimer = setTimeout(loop, SUMMARY_MS);
  }
}
/** A page that becomes visible polls at once, unless a poll is already running; either way one chain continues. */
function onVisible() {
  if (document.visibilityState !== 'visible' || loopInFlight || loopSettled) return;
  clearTimeout(runTimer);
  void loop();
}
export function startPolling() {
  clearTimeout(runsTimer); clearTimeout(runTimer);
  void loadRuns().then(() => { void loop(); });
  document.addEventListener('visibilitychange', onVisible);
}
/** For the browser tests: whether a poll of the selected run is running now. */
export const pollState = () => ({inFlight: loopInFlight});

/* ---------------------------------------------------------------- playhead */
/** Epoch seconds of the run's first step (the summary states it; the window may start later in the run). */
export const runStart = () => (store.summary && typeof store.summary.started_wall === 'number' ? store.summary.started_wall
  : store.steps[0] && typeof store.steps[0].wall === 'number' ? store.steps[0].wall : 0);
export const liveRun = () => (store.runs || []).find(r => r.state === 'live') || null;
export const selectedRun = () => (store.runs || []).find(r => r.session === store.runId) || null;
/** False only while the owner has moved the playhead into history; an unavailable viewer counts as live. */
export function isLive() {
  if (!store.viewerOk) return true;
  return store.cursor === null;
}
/** The playhead follows the live run now: neither moved into history nor held, and the selected run is the live one. */
export const followingLive = () => selectedRun()?.state === 'live' && isLive() && !store.held;
/** The index of the step at or after `seq`, else the last one; -1 without steps. */
export function indexOfSeq(seq) {
  const i = store.steps.findIndex(s => s.seq >= seq);
  return i < 0 ? store.steps.length - 1 : i;
}
export function cursorIndex() {
  if (!store.steps.length) return -1;
  return store.cursor === null ? store.steps.length - 1 : indexOfSeq(store.cursor);
}
/** The step the playhead is on, or null. */
export const cursorStep = () => store.steps[cursorIndex()] || null;
export function setCursorIndex(index) {
  const steps = store.steps;
  if (!steps.length) return;
  navigate();
  // Past an edge of the window: read the neighbouring page first, then move onto its nearest step.
  if (index < 0 && windowHasEarlier()) {
    const edge = steps[0].seq;
    void extendWindow(-1).then(added => { if (added) setCursorIndex(store.steps.findIndex(s => s.seq >= edge) - 1); }).catch(() => {});
    return;
  }
  if (index > steps.length - 1 && !windowAtHead()) {
    const edge = steps[steps.length - 1].seq;
    void extendWindow(1).then(added => { if (added) setCursorIndex(store.steps.findIndex(s => s.seq > edge)); }).catch(() => {});
    return;
  }
  const i = Math.max(0, Math.min(steps.length - 1, index));
  const run = selectedRun();
  const atEdge = i === steps.length - 1 && windowAtHead();
  set({cursor: atEdge && run && run.state === 'live' ? null : steps[i].seq});
  announce();
}
/** Put the playhead on a recorded step; unlike a move, this never falls back to following live. A step outside the
 *  window is read with the page around it. */
export function setCursorSeq(seq) { navigate(); set({cursor: seq}); announce(); void ensureSeq(seq).catch(() => {}); }
/** Open Watch at one step of the selected run. */
export function jumpToSeq(seq) {
  setCursorSeq(seq);
  if (location.hash !== '#watch') location.hash = '#watch';
}
export function goLive() {
  // Following live needs the run's newest steps: a window left in history is replaced by the newest page.
  navigate();
  set({cursor: null, ...(windowAtHead() ? {} : {steps: [], stepsExtent: null})});
  announce();
  if (!store.steps.length && !loopInFlight) { clearTimeout(runTimer); void loop(); }
}

/** The facts the Pause sheet repeats: those of the run that Pause would end, or none. Another run's are never given. */
export function announce() {
  const status = store.control.status;
  const s = store.summary && status && store.summary.session === status.session ? store.summary : null;
  const reported = s && s.host_telemetry ? s.host_telemetry.reported_cost_usd : null;
  const money = reported !== null && reported !== undefined ? `$${Number(reported).toFixed(2)} spent (provider-reported)` : s ? `$${Number(s.dollars ?? 0).toFixed(2)} spent (estimated)` : '';
  const facts = s ? `Decision ${s.decisions ?? '?'}, ${money}.` : '';
  document.dispatchEvent(new CustomEvent('enactive:facts', {detail: {text: store.viewerOk ? facts : ''}}));
}

/* ---------------------------------------------------------------- control events (from control.js) */
document.addEventListener('enactive:control', event => {
  const before = store.control;
  const changed = before.status?.session !== event.detail.status?.session;
  // A frame captured for another control session is never kept as this one's; each session's own newest frame is remembered
  // so that returning to it shows it again.
  const own = frameBySession.get(event.detail.status?.session) || null;
  store.control = {...before, ok: event.detail.ok, status: event.detail.status,
    ...(changed ? {frameUrl: own && own.url, frameSource: own && own.source} : {})};
  if (before.ok !== event.detail.ok || before.status?.session !== event.detail.status?.session) { set({}); announce(); }
});
const frameBySession = new Map();
document.addEventListener('enactive:frame', event => {
  const session = event.detail.source?.session;
  if (session) frameBySession.set(session, event.detail);
  // A frame of another session than the control status names is remembered, not shown.
  const current = store.control.status?.session;
  if (session && current && session !== current) return;
  set({control: {...store.control, frameUrl: event.detail.url, frameSource: event.detail.source}});
});
document.addEventListener('enactive:theme', () => set({themeEpoch: store.themeEpoch + 1}));
document.dispatchEvent(new CustomEvent('enactive:hello'));

/** A link to a knowledge version that names its run, so it opens the run it describes from any page or pasted URL. */
export const memoryHref = (version, run = store.runId) => `#memory?${run ? `run=${encodeURIComponent(run)}&` : ''}version=${encodeURIComponent(version)}`;
