// Watch: the game screen, the continuity timeline, the player's working state and the story feed, on one shared step.
import {html, useEffect, useLayoutEffect, useMemo, useRef, useState, Panel, Pv, Segmented, Waiting, Disclosure, clockTime, keyText, kilo,
  label, mmss, count, plural, readingNote, secs, actorNumber} from './ui.js';
import {store, set, framePath, selectedRun, setCursorIndex, setCursorSeq, cursorIndex, goLive, isLive, runStart, setFeedWide,
  recordedPage, runPath, useView, memoryHref, windowAtHead, windowHasEarlier} from './data.js';
import {findingText, vitalBadges} from './supervise.js';
import {CatchUp} from './catchup.js';
import {knowledgeTarget} from './return.js';
import {Inspector} from './inspector.js';
import {CommitHistory, PlanReader, BriefingText, PrintedCounts, premiseCounts, snapshotAt} from './records.js';
import {isAlertEntry, isReadTool, isKnowledgeTool, toolLabel, cutTone, uncoveredCut, deliveryWord, deliveryTone, deltaChips,
  versionAt, actorNumbers, sourceReadText, hasWorkingState, workingStateAt, workingStateText,
  workingStateLabel, commitCauseText, commitCausesText, noticeKindsText} from './continuity.js';

export {isAlertEntry};

/* ---------------------------------------------------------------- the player */
const SCALE_KEY = 'feed-scale';
const SCALES = [['fit', 'Fit', 'Scaled smoothly to the space'], ['1', '1:1', 'Pixel for pixel'], ['2', '2×', 'Twice the pixels, still crisp'],
  ['3', '3×', 'Three times the pixels, still crisp']];
function savedScale() {
  try { const v = localStorage.getItem(SCALE_KEY); return SCALES.some(([s]) => s === v) ? v : 'fit'; } catch { return 'fit'; }
}
const keysText = step => (step && step.keys && step.keys.length ? step.keys.map(keyText).join(' ') : '(observe)');
/** The words under the frame: which decision it shows and what the player sent (#437). */
function caption(step, prefix = '') {
  return step ? `${prefix}decision ${step.decision} · ${(step.game_time_label ?? '—')} · ${label(step.mode || 'unknown')} · keys ${keysText(step)}` : '';
}
const SHORTCUTS = [['Space', 'hold or resume the view'], ['← / →', 'previous or next recorded frame'], ...(recordedPage ? [] : [['L', 'live']]),
  ['I', 'inspect the step'], ['T', 'wide player'], ['F', 'full screen'], ['0 1 2 3', 'Fit, 1:1, 2×, 3×']];
/** Shortcuts never take a key that the focused element itself uses. Fields, the timeline, the Pause button and the
 *  open Pause sheet keep every key; Space also stays with anything it activates (buttons, links, disclosure
 *  summaries, focusable elements), so letters and arrows still work after clicking a player button. */
function forPlayer(event) {
  if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return false;
  const sheet = document.getElementById('sheet');
  if (sheet && !sheet.hidden) return false;
  const target = event.target;
  if (!target || !target.closest) return true;
  if (target.closest('input, select, textarea, [contenteditable], #tl, #pause, form, [role="dialog"]')) return false;
  return !(event.key === ' ' && target.closest('button, a, summary, [tabindex]'));
}
let planFocusCount = 0;
/** The story entry of the step on screen. */
export const entryOfSeq = seq => store.feed.find(e => e.entry_kind === 'step' && e.seq === seq && e.exact_step) || store.feed.find(e => e.entry_kind === 'step' && e.seq === seq) || null;

/** The game feed (#435). Each frame is decoded before it replaces the last one, so the picture never blanks as frames
 *  arrive. Hold freezes this view only: it sends nothing to the run and is unrelated to the custody Pause. */
function FeedPlayer({run, step, onShown}) {
  const liveRunSelected = selectedRun()?.state === 'live';
  const following = store.cursor === null && liveRunSelected;
  // A step without a frame shows the newest earlier one, which the line under the stage names as that step's.
  const framed = following || !step ? null : step.source_id ? step : store.steps.slice(0, cursorIndex()).findLast(s => s.source_id) || null;
  // The live capture belongs to the control session; it paints only while that is the run on screen.
  const controlMatches = !!store.runId && store.control.status?.session === store.runId;
  // A frame whose pixels were reclaimed (`evicted`) or never stored (`missing`) is never requested: its step keeps
  // its metadata and SHA-256, and the stage says what happened instead of failing to decode.
  const [refused, setRefused] = useState(null);
  const recordedPath = framed ? framePath(run, framed.source_id) : null;
  const unavailable = following || !framed ? null
    : framed.frame_availability === 'evicted' || framed.frame_availability === 'missing' ? framed.frame_availability
    : refused && refused.path === recordedPath ? refused.state : null;
  const src = following ? (controlMatches ? store.control.frameUrl : null) : framed && !unavailable ? recordedPath : null;
  const canvas = useRef(null), shell = useRef(null);
  const held = store.held, setHeld = value => { if (store.held !== value) set({held: value}); };
  const [scale, setScale] = useState(savedScale);
  const [shown, setShown] = useState(null);
  const [failed, setFailed] = useState(null);
  useLayoutEffect(() => { onShown?.(shown); }, [shown, onShown]);
  useLayoutEffect(() => () => { onShown?.(null); }, [onShown]);
  // Two operations can share one capture across a plan commit. Cancel the old decode
  // on a step change even when the URL is unchanged, and publish only after paint.
  const recordedSession = following ? null : store.summary?.session ?? run;
  useLayoutEffect(() => {
    if (!src || held) return undefined;
    // What this frame is, fixed now: a newer frame arriving during the decode must not relabel it.
    const source = store.control.frameSource || null;
    const what = following
      ? {following: true, source, session: source && source.session, sourceId: source && source.source_id, latest: store.steps[store.steps.length - 1] || null}
      : {following: false, seq: framed.seq, wall: framed.wall, sourceId: framed.source_id, session: recordedSession};
    let cancelled = false;
    setFailed(null);
    const image = new Image();
    image.src = src;
    image.decode().then(() => {
      const target = canvas.current;
      if (cancelled || !target) return;
      if (target.width !== image.naturalWidth || target.height !== image.naturalHeight) {
        target.width = image.naturalWidth; target.height = image.naturalHeight;
      }
      const context = target.getContext('2d');
      // Native frames can have transparent pixels. Replace the background on every paint.
      context.fillStyle = '#000';
      context.fillRect(0, 0, target.width, target.height);
      context.drawImage(image, 0, 0);
      setShown({...what, width: image.naturalWidth, height: image.naturalHeight});
    }).catch(async () => {
      if (cancelled) return;
      // The route states why a recorded frame is absent: an eviction since the step loaded is shown as one.
      if (!what.following) {
        try {
          const response = await fetch(src, {cache: 'no-store', credentials: 'same-origin'});
          const body = response.status === 404 ? await response.json() : null;
          if (!cancelled && body && (body.error === 'frame_evicted' || body.error === 'frame_unavailable')) {
            setRefused({path: src, state: body.error === 'frame_evicted' ? 'evicted' : 'missing'});
            return;
          }
        } catch { /* fall through: a decode failure */ }
      }
      if (!cancelled) setFailed(src);   // a frame that fails to decode leaves the last good one in place, labelled as retained
    });
    return () => { cancelled = true; };
  }, [src, held, recordedSession, framed?.seq, framed?.wall, framed?.source_id]);
  // While this stage has painted the very capture the control strip shows, the strip's copy is a duplicate and steps aside
  // (main.js). While a newer capture is being decoded here, or fails to, or the status path itself is failing, the strip's is
  // the only one and stays in view.
  const ctrlSource = store.control.frameSource, ctrlStatus = store.control.status;
  const stageLive = following && !held && store.control.ok !== false && !!(shown && shown.following && ctrlSource && ctrlStatus
    && shown.session === ctrlStatus.session && shown.sourceId === ctrlSource.source_id);
  useLayoutEffect(() => {   // before the browser paints: the strip is never a frame late in returning
    if (store.stageLive !== stageLive) set({stageLive});
  }, [stageLive]);
  useEffect(() => () => { if (store.stageLive || store.held) set({stageLive: false, held: false}); }, []);
  // Integer scales size the canvas through the DOM style object (the page CSP forbids inline style attributes).
  useEffect(() => {
    const target = canvas.current;
    if (!target) return;
    const factor = Number(scale);
    target.style.width = shown && factor > 1 ? `${shown.width * factor}px` : '';
  }, [scale, shown && shown.width]);
  // Steps that arrived since the view was held while following the live run.
  const [heldAt, setHeldAt] = useState(null);
  const toggleHold = () => { setHeldAt(held ? null : store.steps.length); setHeld(!held); };
  // A once-a-second clock for the frame-age badge.
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { const timer = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(timer); }, []);
  const choose = value => { setScale(value); try { localStorage.setItem(SCALE_KEY, value); } catch { /* no storage */ } };
  const expand = () => {
    const el = shell.current;
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    else if (el && el.requestFullscreen) el.requestFullscreen().catch(() => {});
  };
  // Stepping always shows the step it moves to, so it releases a held view.
  const stepTo = target => { setHeld(false); setHeldAt(null); setCursorIndex(target); };
  const index = cursorIndex();
  const steps = store.steps;
  const actions = {
    hold: toggleHold,
    // Past an edge of the step window the neighbouring page is read (data.js), so the whole run stays reachable.
    back: () => { if (index > 0 || (index === 0 && windowHasEarlier())) stepTo(index - 1); },
    forward: () => { if (index >= 0 && (index < steps.length - 1 || !windowAtHead())) stepTo(index + 1); },
    live: () => { setHeld(false); setHeldAt(null); goLive(); },
    wide: () => setFeedWide(!store.feedWide),
    full: expand,
    inspect: () => { const entry = steps[index] && entryOfSeq(steps[index].seq); if (entry) set({inspect: entry.id}); },
  };
  const latest = useRef(actions);
  latest.current = actions;
  const scaleRef = useRef(choose);
  scaleRef.current = choose;
  useEffect(() => {
    const onKey = event => {
      if (event.key === 'Escape' && !event.defaultPrevented && store.inspect === null) {
        const sheet = document.getElementById('sheet');
        const openKeys = !(sheet && !sheet.hidden) && shell.current && shell.current.querySelector('details.keys[open]');
        if (openKeys) { event.preventDefault(); openKeys.open = false; return; }
      }
      if (!forPlayer(event)) return;
      const a = latest.current;
      const keyed = {' ': a.hold, ArrowLeft: a.back, ArrowRight: a.forward, l: a.live, L: a.live, t: a.wide, T: a.wide, f: a.full, F: a.full,
        i: a.inspect, I: a.inspect, 0: () => scaleRef.current('fit'), 1: () => scaleRef.current('1'), 2: () => scaleRef.current('2'), 3: () => scaleRef.current('3')}[event.key];
      if (!keyed) return;
      if (event.repeat && event.key === ' ') { event.preventDefault(); return; }   // holding Space toggles once
      event.preventDefault();
      keyed();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);
  const where = !shown ? (src && failed === src ? 'frame could not be decoded' : 'waiting for the first frame')
    : shown.following ? `live · control path${shown.source ? ` · capture ${shown.source.capture_id} at ${clockTime(shown.source.presented_ms)}` : ''}`
    : `${recordedPage ? 'recorded step' : 'step'} ${shown.seq}${typeof shown.wall === 'number' ? ` at ${clockTime(shown.wall * 1000)}` : ''} · viewer · original frame · sha-256 checked`;
  const missing = !following && step && !step.source_id ? ` · no frame at step ${step.seq}` : '';
  // The pixels on the canvas are the last frame that decoded. When they belong to another step than the one selected (still
  // decoding, failed to decode, or the step has no frame) the stage says so instead of presenting them as this step's.
  const retained = !unavailable && !following && step && shown && (shown.following || shown.seq !== step.seq)
    ? `Retained frame: the screen shows ${shown.following ? 'the live capture' : `step ${shown.seq}`}, not step ${step.seq}${failed === src && src ? ' (its frame could not be decoded)' : step.source_id ? ' (decoding)' : ' (no frame recorded at this step)'}.` : null;
  const absent = unavailable === 'evicted'
    ? `Frame evicted: step ${framed.seq}'s pixels were reclaimed to keep disk headroom. Its metadata and SHA-256 are kept; no other step's frame is shown in its place.`
    : unavailable === 'missing' ? `Frame missing: step ${framed.seq}'s pixels were never stored or no longer match their SHA-256.` : null;
  // The caption names the decision on screen: the step for a recorded frame, the newest step while following live.
  const shownStep = shown && !shown.following ? steps.find(s => s.seq === shown.seq) : null;
  const words = shown ? (shown.following ? caption(held ? shown.latest : steps[steps.length - 1], 'latest ') : caption(shownStep)) : '';
  // Liveness: the frame's age (amber when the Pause condition "feed alive" is met) and how far the view is behind.
  const feedStale = !!(store.summary && store.summary.pause && store.summary.pause.conditions
    && store.summary.pause.conditions.some(c => c.id === 'feed_alive' && c.met));
  const age = shown && shown.following && shown.source && typeof shown.source.received_wall === 'number'
    ? Math.max(0, Math.round(now / 1000 - shown.source.received_wall)) : null;
  const behind = !liveRunSelected ? 0 : held && following && heldAt !== null ? Math.max(0, steps.length - heldAt)
    : !following && index >= 0 ? steps.length - 1 - index
      + (store.stepsExtent && steps.length ? Math.max(0, (store.stepsExtent.last ?? 0) - steps[steps.length - 1].seq) : 0) : 0;
  const atLatest = following || index === steps.length - 1;
  const canExpand = typeof document !== 'undefined' && document.fullscreenEnabled;
  const wide = store.feedWide;
  const s = store.summary;
  const badges = s && s.game_state && step && s.game_state.seq === step.seq ? vitalBadges(s.game_state) : [];
  const pill = following
    ? html`<span class="stagepill ${held ? 'held' : 'live'}"><i></i>${held ? 'HELD' : 'LIVE'}</span>`
    : html`<span class="stagepill history">STEP #${step ? step.seq : '—'} · ${recordedPage || !liveRunSelected ? 'RECORDED' : 'HISTORY'}</span>`;
  return html`<div class="frame-col"><div class="player" ref=${shell} data-scale=${scale} data-held=${held ? 'yes' : 'no'} data-wide=${wide ? 'yes' : 'no'}>
    <div class="player-view">${absent ? html`<span class="frame-empty frame-${unavailable}" id="feed-unavailable" data-availability=${unavailable} role="status">${unavailable === 'evicted' ? 'Frame evicted' : 'Frame missing'}</span>`
      : src || shown ? null : html`<span class="frame-empty">No frame</span>`}
      <canvas ref=${canvas} id="feed" role="img" hidden=${!shown || !!absent} data-source-id=${shown?.sourceId}
        aria-label=${shown ? `Game screen, ${where}` : 'Game screen not yet shown'}></canvas></div>
    <div class="stagerow"><div class="stagetop">${pill}${atLatest ? null : html`<button type="button" class="stageback" id="backlive" onClick=${actions.live}>${liveRunSelected ? 'Return to live' : 'Latest step'}</button>`}</div>
      <div class="stagemeta" id="playinfo" role="status">${step ? html`<b>Step ${step.seq}${following ? ' (live)' : ''}${step.source_id ? '' : ' · No frame at this step'}</b><span>Decision ${step.decision ?? '—'}</span><span>${(step.game_time_label ?? '—')}</span><span>${label(step.mode || 'unknown')}</span>
      ${badges.map(b => html`<span class="vital ${b.critical ? 'critical' : ''}" title=${`read · ${readingNote(b.reading)}`}>${b.name}: ${b.text}</span>`)}
      ${step.source_id ? html`<span class="mono src" title=${step.source_id}>source ${step.source_id.split('-').pop()}</span>` : null}` : 'No steps yet.'}</div></div>
    ${retained ? html`<div class="player-retained badge stale" id="feed-retained" role="status">${retained}</div>` : null}
    ${absent ? html`<div class="player-retained badge" id="feed-evicted" data-availability=${unavailable} role="status">${absent}</div>` : null}
    ${words ? html`<div class="player-caption" id="feed-caption" title=${words}>${words}</div>` : null}
    <div class="player-bar" role="toolbar" aria-label=${recordedPage ? 'Recorded frame player' : 'Feed player (view only; never pauses the run)'}>
      <button type="button" id="feed-back" aria-label="Previous recorded frame" title="Previous recorded frame (←)" disabled=${index < 0 || (index === 0 && !windowHasEarlier())} onClick=${actions.back}>◀</button>
      <button type="button" id="feed-hold" aria-pressed=${held} title=${recordedPage ? 'Freeze this view (Space)' : 'Freeze this view; the run keeps going (Space)'} onClick=${actions.hold}>Hold view</button>
      <button type="button" id="feed-forward" aria-label="Next recorded frame" title="Next recorded frame (→)" disabled=${index < 0 || (index >= steps.length - 1 && windowAtHead())} onClick=${actions.forward}>▶</button>
      ${age !== null ? html`<span class="badge ${feedStale ? 'stale' : ''}" id="feed-age" title="Time since this frame reached the page">frame ${age} s old</span>` : null}
      ${behind > 0 ? html`<button type="button" class="badge behind" id="feed-behind" title="Jump to the live frame" onClick=${actions.live}>${plural(behind, 'step')} behind live</button>` : null}
      <span class="player-gap"></span>
      <${Segmented} label="Scale" value=${scale} onChange=${choose} options=${SCALES.map(([value, text, hint]) => ({value, text, id: `feed-scale-${value}`, title: `${hint} (${value === 'fit' ? '0' : value})`}))} />
      <button type="button" id="feed-wide" aria-pressed=${wide} title="Wide player across the page (T)" onClick=${actions.wide}>Wide</button>
      ${canExpand ? html`<button type="button" id="feed-expand" title="Full screen (F)" onClick=${expand}>Expand</button>` : null}
      <details class="keys"><summary aria-label="Keyboard shortcuts">?</summary><dl>${SHORTCUTS.map(([k, d]) => html`<dt>${k}</dt><dd>${d}</dd>`)}</dl></details>
    </div>
    <div class="player-meta" id="feed-meta" aria-live="off">${held ? 'held · ' : ''}${where}${shown ? ` · ${shown.width} × ${shown.height} · ${scale === 'fit' ? 'fit' : scale === '1' ? '1:1' : `${scale}×`}` : ''}${missing}</div>
  </div></div>`;
}

/* ---------------------------------------------------------------- timeline */
const TIMELINE_NAME = 'Timeline playhead';
/** Four lanes, so a mark is told by its place as well as its colour: who was acting, what happened to the context, what
 *  reached memory or was read from it, and what went wrong. */
const LANES = [['actor', 'Actors'], ['context', 'Context'], ['memory', 'Memory'], ['alert', 'Alerts']];
const VIEW_W = 1000, LANE_H = 10;

/** Where each mark of the feed falls on the steps: indexes, spans and the actor band. */
function useMarks(steps, feed, summary) {
  return useMemo(() => {
    const at = new Map(steps.map((s, i) => [s.seq, i]));
    const walls = steps.map(s => s.wall);
    const byWall = wall => {   // the last step at or before a time
      if (typeof wall !== 'number') return steps.length - 1;
      let lo = 0, hi = walls.length - 1, found = -1;
      while (lo <= hi) { const mid = (lo + hi) >> 1; if ((walls[mid] ?? Infinity) <= wall) { found = mid; lo = mid + 1; } else hi = mid - 1; }
      return Math.max(0, found);
    };
    const index = e => at.get(e.seq);
    const out = {covered: [], uncovered: [], waits: [], brief: [], quiet: [], reads: [], alerts: [], actors: [], handoffs: []};
    const actorOf = new Map();
    for (const e of feed) {
      const i = index(e);
      if (e.entry_kind === 'step' && e.actor && e.exact_step && e.seq !== null) actorOf.set(e.seq, e.actor);
      if (i === undefined) continue;
      if (e.entry_kind === 'context_cut') out[cutTone(e)].push(i);
      else if (e.entry_kind === 'coverage_wait') out.waits.push([i, e.active ? steps.length - 1 : Math.max(i, byWall(e.end_wall)), !!e.active]);
      else if (e.entry_kind === 'knowledge_delivery') {
        if (e.outcome === 'delivered') out.brief.push(i);
        else if (e.delivery_kind === 'empty_suppressed') out.quiet.push(i);
      } else if (e.entry_kind === 'step' && (isReadTool(e.tool))) out.reads.push(i);
      if (isAlertEntry(e)) out.alerts.push(i);
    }
    const reserve = summary && summary.host_telemetry && summary.host_telemetry.spend_reserve_reached;
    if (reserve && reserve.count && reserve.latest && steps.length) out.alerts.push(byWall(reserve.latest.wall_time));
    // The actor band: each step's actor, carried forward over steps no trace entry names.
    const numbers = actorNumbers(feed);
    let current = null, start = 0;
    steps.forEach((s, i) => {
      const actor = actorOf.get(s.seq) ?? current;
      if (actor !== current) {
        if (current !== null) { out.actors.push({actor: current, from: start, to: i}); out.handoffs.push(i); }
        current = actor; start = i;
      }
    });
    if (current !== null) out.actors.push({actor: current, from: start, to: steps.length - 1});
    out.actors.forEach(a => { a.name = numbers.get(a.actor) || actorNumber(0); });
    return out;
  }, [steps, feed, summary && summary.host_telemetry]);
}

function Timeline() {
  const steps = store.steps;
  const extent = store.stepsExtent;
  const index = cursorIndex();
  const step = steps[index];
  const last = Math.max(0, steps.length - 1);
  const followsLive = !recordedPage && selectedRun()?.state === 'live';
  const live = followsLive && isLive();
  const edge = followsLive ? 'the live edge' : 'the latest recorded step';
  const help = `Left and right arrows move one step. Hold Shift to move ten. Home goes to the first step. End goes to ${edge}.`;
  const place = i => (last ? i / last * VIEW_W : VIEW_W);
  const m = useMarks(steps, store.feed, store.summary);
  const onKeyDown = e => {
    const delta = e.shiftKey ? 10 : 1;
    if (e.key === 'ArrowLeft') { e.preventDefault(); setCursorIndex(index - delta); }
    else if (e.key === 'ArrowRight') { e.preventDefault(); setCursorIndex(index + delta); }
    else if (e.key === 'End') { e.preventDefault(); goLive(); }
    else if (e.key === 'Home') { e.preventDefault(); setCursorIndex(0); }
  };
  const move = event => {
    const box = event.currentTarget.getBoundingClientRect();
    if (!box.width || !steps.length) return;
    setCursorIndex(Math.round(Math.min(1, Math.max(0, (event.clientX - box.left) / box.width)) * last));
  };
  const head = useRef(null), fill = useRef(null), names = useRef(null);
  useEffect(() => {   // placed through the DOM style object: the page CSP forbids inline style attributes
    const share = `${(last ? Math.max(0, index) / last : 1) * 100}%`;
    if (head.current) head.current.style.left = share;
    if (fill.current) fill.current.style.width = share;
    for (const node of names.current ? names.current.children : []) node.style.left = `${Number(node.dataset.at) * 100}%`;
  });
  const tick = (i, lane, extra = '') => html`<line class=${extra} x1=${place(i)} x2=${place(i)} y1=${lane * LANE_H + 1} y2=${(lane + 1) * LANE_H - 1} vector-effect="non-scaling-stroke" />`;
  const dot = (i, lane) => html`<line class="dot" x1=${place(i)} x2=${place(i)} y1=${lane * LANE_H + 4} y2=${lane * LANE_H + 6} vector-effect="non-scaling-stroke" />`;
  const span = (from, to, lane, klass) => html`<rect class=${klass} x=${place(from)} y=${lane * LANE_H + 1} width=${Math.max(3, place(to) - place(from))} height=${LANE_H - 2} />`;
  const t0 = runStart();
  const counts = {actor: m.actors.length, context: m.covered.length + m.uncovered.length, memory: m.brief.length + m.quiet.length, alert: m.alerts.length};
  return html`<section class="timeline panel interp" aria-label="Timeline">
    <span id="timeline-help" hidden>${help}</span>
    <div class="tl" id="tl" tabindex="0" role="slider" aria-label=${TIMELINE_NAME} aria-describedby="timeline-help" aria-valuemin="0" aria-valuemax=${last}
      aria-valuenow=${Math.max(0, index)} aria-valuetext=${step ? `Step ${step.seq}${live ? ', live' : ''}` : 'no steps'} onKeyDown=${onKeyDown}
      onPointerDown=${e => { if (e.button) return; e.currentTarget.setPointerCapture(e.pointerId); move(e); }}
      onPointerMove=${e => { if (e.currentTarget.hasPointerCapture(e.pointerId)) move(e); }}>
      <svg class="tlmarks" viewBox=${`0 0 ${VIEW_W} ${LANE_H * LANES.length}`} preserveAspectRatio="none" aria-hidden="true">
        <g class="lane-bg">${LANES.map((_, lane) => html`<rect x="0" y=${lane * LANE_H + 1} width=${VIEW_W} height=${LANE_H - 2} />`)}</g>
        <g class="mark-actor">${m.actors.map((a, k) => span(a.from, a.to, 0, `actor-${k % 2 ? 'b' : 'a'}`))}${m.handoffs.map(i => tick(i, 0, 'handoff'))}</g>
        <g class="mark-context">${m.waits.map(([from, to, active]) => span(from, to, 1, `wait ${active ? 'active' : ''}`))}${m.covered.map(i => tick(i, 1, 'covered'))}${m.uncovered.map(i => tick(i, 1, 'uncovered'))}</g>
        <g class="mark-memory">${m.brief.map(i => tick(i, 2, 'brief'))}${m.quiet.map(i => tick(i, 2, 'quiet'))}${m.reads.map(i => dot(i, 2))}</g>
        <g class="mark-alert">${m.alerts.map(i => tick(i, 3))}</g></svg>
      <div class="tlactors" ref=${names} aria-hidden="true">${m.actors.map(a => html`<span data-at=${last ? a.from / last : 0}>${a.name}</span>`)}</div>
      <div class="tltrack"><div class="tlfill" ref=${fill}></div></div>
      <div class="tlhead" ref=${head}></div>
    </div>
    <div class="tlfoot"><span class="num">${step && typeof step.wall === 'number' ? mmss(step.wall - t0) : ''}</span>
      <span class="legend" id="tl-legend">
        <span class="lg-actor"><i></i>Actors <b class="num">${counts.actor}</b></span>
        <span class="lg-cut"><i></i>Cuts <b class="num">${counts.context}</b>${m.uncovered.length ? html` <span class="lg-uncovered">(${m.uncovered.length} uncovered)</span>` : null}</span>
        <span class="lg-wait"><i></i>Waits <b class="num">${m.waits.length}</b></span>
        <span class="lg-memory"><i></i>Memory <b class="num">${counts.memory}</b></span>
        <span class="lg-read"><i></i>Reads <b class="num">${m.reads.length}</b></span>
        <span class="lg-alert"><i></i>Alerts <b class="num">${counts.alert}</b></span></span>
      <span class="num" id="tl-position">${steps.length ? `${count(Math.max(0, index) + 1)} / ${count(steps.length)}` : 'no steps'}${extent && extent.total > steps.length
        ? ` · steps ${count(steps[0].seq)}–${count(steps[steps.length - 1].seq)} of ${count(extent.total)}` : ''}</span></div></section>`;
}

/* ---------------------------------------------------------------- working state */
function WorkingStateDock({displayed}) {
  const stepAt = store.steps[cursorIndex()];
  const liveRun = selectedRun()?.state === 'live';
  const following = store.cursor === null && liveRun && !store.held;
  // Both the dock header and the plan reader align to the frame actually painted on the canvas: when a step has no
  // frame, fails to decode, or Hold freezes the picture, the plan stays with the pixels on screen.
  const currentSession = store.summary?.session ?? store.runId;
  const paintedHistory = displayed && !displayed.following && displayed.session === currentSession;
  const paintedLive = !following && displayed?.following && (!displayed.session || displayed.session === currentSession);
  const liveStep = paintedLive && displayed.latest && displayed.latest.source_id === displayed.sourceId ? displayed.latest : null;
  const liveWall = paintedLive ? (liveStep ? liveStep.wall : displayed.source?.received_wall ?? displayed.latest?.wall ?? null) : null;
  const framed = following || !stepAt ? null : stepAt.source_id ? stepAt : store.steps.slice(0, cursorIndex()).findLast(s => s.source_id) || stepAt;
  const live = following && (!displayed || displayed.following);
  const frame = live ? null
    : paintedHistory ? {seq: displayed.seq, wall: displayed.wall}
    : paintedLive ? (liveStep ? {seq: liveStep.seq, wall: liveStep.wall} : liveWall !== null ? {seq: null, wall: liveWall} : null)
    : framed ? {seq: framed.seq, wall: framed.wall, unpainted: true} : null;
  const seq = live ? null : frame?.seq ?? null;
  // Keep the latest plan page mounted so scrubbing never collapses the dock; fetch an older `before_wall` page only
  // when the plan at the focused commit or painted frame may lie before the loaded page: commits of the shown actors
  // were omitted, or no timed loaded snapshot is at or before it while earlier actors were left out of the page or a
  // timed snapshot exists at all (untimed opening snapshots place nothing in time).
  const latestPlan = useView(runPath(store.runId, 'working-state'), store.summary?.live ? 5000 : 0);
  const wantWall = typeof store.planFocus?.wall === 'number' ? store.planFocus.wall
    : !live && typeof frame?.wall === 'number' ? frame.wall : null;
  const latestSnaps = latestPlan.data?.snapshots || [];
  const timed = latestSnaps.filter(s => typeof s.wall_time === 'number');
  const needEarlier = wantWall !== null && !!latestPlan.data?.available && (
    (latestPlan.data.commits?.omitted || 0) > 0
    || (!timed.some(s => s.wall_time <= wantWall) && ((latestPlan.data.actors?.omitted || 0) > 0 || timed.length > 0)));
  const earlierPlan = useView(needEarlier ? runPath(store.runId, `working-state?before_wall=${wantWall}`) : null, 0);
  const planView = needEarlier && earlierPlan.data ? earlierPlan : latestPlan;
  const {state, change} = workingStateAt(seq, store.feed, store.summary, null, frame?.wall);
  const version = versionAt(seq, store.feed, frame?.wall);
  const snapshots = planView.data?.snapshots || [];
  const covered = new Set(snapshots.map(item => item.working_state_sha256));
  const commitRow = change && (planView.data?.commits?.statuses || []).find(r => r.actor === change.actor
    && r.revision === change.revision && r.working_state_sha256 === change.working_state_sha256);
  const unverifiedTrace = !!(planView.data?.available && change && !covered.has(change.working_state_sha256)
    && (!commitRow || commitRow.status !== 'verified'));
  const alignedIdx = frame && typeof frame.wall === 'number' ? snapshotAt(snapshots, frame.wall) : snapshots.length - 1;
  const verifiedPlan = snapshots[alignedIdx] || null;
  const traceNote = unverifiedTrace
    ? ` · recorded trace metadata (bytes ${commitRow?.status || 'unverified'}${verifiedPlan ? `; verified plan r${verifiedPlan.revision}` : ''})`
    : '';
  const active = verifiedPlan?.items.find(item => item.status === 'active');
  const counts = premiseCounts(verifiedPlan);
  return html`<section class="dock panel interp" id="working-state-dock" aria-label="Working state">
    <header><h2>Working state</h2><span class="note num">${seq !== null ? `as of step ${seq}${frame.unpainted ? ' · picture not shown' : ''}` : live ? 'latest' : paintedLive ? 'as of live capture' : ''}</span><span class="gap"></span>
      ${version ? html`<a class="spill head" id="dock-version" href=${memoryHref(version)}>${version} → Memory</a>` : null}</header>
    <p class="num" id="watch-plan-state">${workingStateText(state)}${change ? ` · ${commitCauseText(change.cause)}` : ''}${traceNote}</p>
    ${verifiedPlan ? html`<p id="watch-plan-active">${active ? html`<span class="state clear">active</span> ${active.text}` : html`<span class="note">No active item.</span>`}
      ${counts.uncertain || counts.stale ? html` <span class="state watch" data-plan-degraded>${[counts.uncertain && `${counts.uncertain} uncertain`, counts.stale && `${counts.stale} stale`].filter(Boolean).join(' · ')}</span>` : null}</p>` : null}
    <p class="note" id="watch-plan-commits">Commits in this run · ${commitCausesText(store.summary?.working_state)}</p>
    <${PlanReader} run=${store.runId} key=${store.runId} focus=${store.planFocus} asOf=${frame} view=${planView} />
    <${Disclosure} title="Plan commits" id="watch-plan-events" key=${store.runId}>
      ${() => html`<${CommitHistory} run=${store.runId} />`}<//>
  </section>`;
}

function WorkingStateCard({entry}) {
  const sha = entry.working_state_sha256;
  const details = entry.event === 'working-state-commit' ? `revision ${entry.revision}`
    : entry.event === 'tail-notice' ? noticeKindsText(entry.kinds) : null;
  return html`<span class="mtitle">${workingStateLabel(entry)}</span>
    ${details ? html`<span class="num">${details}</span>` : null}
    ${entry.lines?.map((line, index) => html`<span class="intent watch-notice" key=${index} data-notice-line>${entry.lines.length > 1 ? `${noticeKindsText([line.kind])} · ` : ''}${line.text}</span>`)}
    ${sha ? html`<span class="meta mono wrapany" title=${sha}>SHA-256 ${sha.slice(0, 12)}</span>` : null}`;
}

/* ---------------------------------------------------------------- story feed */
const isContinuity = e => e.entry_kind === 'working_state' || (e.entry_kind === 'finding' && e.finding_kind === 'handoff')
  || (e.entry_kind === 'step' && (isReadTool(e.tool) || e.tool === 'player_handoff'));
const FILTERS = [['all', 'All', () => true], ['cuts', 'Cuts & Waits', e => e.entry_kind === 'context_cut' || e.entry_kind === 'coverage_wait'],
  ['memory', 'Memory', e => ['knowledge_delivery', 'knowledge_coverage'].includes(e.entry_kind)], ['working-state', 'Working State & Reads', isContinuity], ['alerts', 'Alerts', isAlertEntry]];
const WINDOW = 60, MORE = 120;

const searchText = e => [e.intent, e.tool, e.tool && toolLabel(e.tool), e.summary, e.knowledge_version, e.reason, e.cut_result, e.cut_result && label(e.cut_result),
  e.delivery_kind && deliveryWord(e.delivery_kind), e.op,
  e.entry_kind === 'working_state' && workingStateLabel(e), e.code, e.entry_kind === 'coverage_wait' && 'coverage wait', e.entry_kind === 'context_cut' && 'context cut',
  isKnowledgeTool(e.tool) && e.arguments_preview, e.lines?.map(line => line.text).join(' '),
  e.finding_kind && findingText({kind: e.finding_kind, payload: e.payload}), (e.keys || []).map(keyText).join(' '),
  e.seq === null ? '' : `#${e.seq}`].filter(Boolean).join(' ').toLowerCase();
export const usd = (value, digits = 4) => (value === null || value === undefined ? null : `$${Number(value).toFixed(digits)}`);

function StepCard({entry}) {
  const keys = (entry.keys || []).map(keyText).join(' ');
  const read = entry.source_read;
  const meta = [entry.seq === null ? null : `#${entry.seq}${entry.exact_step ? '' : ' (on screen)'}`, entry.latency_ms === null ? null : `${Math.round(entry.latency_ms)} ms`,
    entry.reported_provider, entry.applied_service_tier && entry.applied_service_tier !== 'default' ? entry.applied_service_tier : null, usd(entry.reported_cost_usd)].filter(Boolean).join(' · ');
  const kind = isKnowledgeTool(entry.tool) ? 'knowledge' : entry.tool === 'player_source' ? 'source' : entry.tool === 'player_handoff' ? 'handoff' : null;
  const target = kind === 'knowledge' ? knowledgeTarget(entry) : null;
  return html`${entry.intent ? html`<span class="intent">${entry.intent}</span>` : html`<span class="intent plain">${toolLabel(entry.tool)}${keys ? '' : ' · no input'}</span>`}
    <span class="cardrow">${entry.intent ? html`<${Pv} source="player_claim" />` : null}${kind ? html`<span class=${`toolchip ${kind}`}>${toolLabel(entry.tool)}</span>` : null}
      <span class="tool">${kind ? '' : toolLabel(entry.tool)}${keys ? html`${kind ? '' : ' · '}<b class="keys-sent">${keys}</b>` : null}</span>
      ${target ? html`<span class="tag quiet watch-ref" data-knowledge-target>Target · ${target}</span>`
        : kind === 'knowledge' && entry.arguments_omitted_characters ? html`<span class="tag quiet">Target preview clipped</span>` : null}
      ${read ? html`<span class="tag alias" data-alias=${read.player_alias || ''}>${sourceReadText(read)}</span>${read.non_clickable === true ? html`<span class="tag quiet" title="The player read this frame without click access; the operator sees the real one">non-clickable</span>` : read.non_clickable === false ? html`<span class="tag quiet" title="The player read this clickable current-session frame">clickable</span>` : null}` : null}
      ${entry.status === 'error' || entry.status === 'refused' ? html`<span class="state alert">${entry.status}</span>` : entry.status === 'pending' ? html`<span class="state clear">pending</span>` : null}</span>
    <span class="meta num">${meta}</span>`;
}
function CutCard({entry}) {
  const saved = entry.tokens_before !== null && entry.tokens_after !== null ? entry.tokens_before - entry.tokens_after : null;
  const b = entry.briefing;
  return html`<span class="mtitle">Context cut${entry.cut_result ? ` · ${label(entry.cut_result)}` : ''}${b && b.knowledge_version ? ` · ${b.knowledge_version}` : entry.knowledge_version ? ` · ${entry.knowledge_version}` : ''}</span>
    <span class="cardrow"><span class="num">${kilo(entry.tokens_before)} → ${kilo(entry.tokens_after)} tokens${saved === null ? '' : ` (−${kilo(saved)})`}</span>
      ${uncoveredCut(entry) ? html`<span class="state watch uncovered" title="Turns removed that no briefing covered (#1037)">${plural(entry.uncovered_turns, 'uncovered turn')} · #1037</span>` : null}</span>
    <span class="meta num">${entry.removed_turns ?? '—'} turns cut · ${entry.images_before ?? '—'} → ${entry.images_after ?? '—'} imgs${(entry.triggers || []).length ? ` · ${entry.triggers.map(label).join(', ')}` : ''}</span>
    ${entry.working_state_revision != null ? html`<span class="meta num">Plan revision ${entry.working_state_revision} · ${plural(entry.working_state_cut_count, 'cut')}</span>` : null}
    ${b ? html`<span class="joined"><span class="jtitle">Post-cut briefing</span><span class="num">${b.briefing_tokens === null ? 'tokens unrecorded' : `${kilo(b.briefing_tokens)} tok`} · ${b.source_ids_count == null ? 'source count unrecorded' : plural(b.source_ids_count, 'source')}${b.summary ? ` · ${b.summary}` : ''}</span></span>`
      : html`<span class="meta">No briefing joined to this cut.</span>`}`;
}

function CutBriefing({entry}) {
  const b = entry.briefing;
  const path = `knowledge?actor=${encodeURIComponent(entry.actor)}&request=${encodeURIComponent(b.request_id)}`;
  const {data, error} = useView(runPath(store.runId, path), 0);
  const delivery = data?.events.find(e => e.line === b.delivery_line && e.kind === 'briefing');
  return html`<section class="cut-briefing" id=${`briefing-${entry.id}`} aria-label="Post-cut briefing">
    <h3>Post-cut briefing${b.knowledge_version ? ` · ${b.knowledge_version}` : ''}</h3>
    ${!data ? html`<${Waiting} store=${store} what="the briefing" error=${error} />`
    : delivery?.printed_counts || delivery?.leads?.length || delivery?.index?.length ? html`<${BriefingText} delivery=${delivery} />
      ${delivery.leads_omitted || delivery.index_omitted ? html`<p class="note">${plural((delivery.leads_omitted || 0) + (delivery.index_omitted || 0), 'briefing row')} omitted.</p>` : null}`
    : html`<p class="note">${delivery?.leads || delivery?.index ? 'The recorded briefing contains no leads or index entries.' : 'No briefing text is recorded for this cut.'}</p>`}</section>`;
}
function WaitCard({entry}) {
  const ended = entry.active ? null : entry.ended_by === 'cut' ? 'closed by cut' : entry.ended_by === 'superseded' ? 'superseded' : label(entry.ended_by || 'ended');
  return html`<span class="mtitle">Coverage wait${entry.reason ? ` · ${label(entry.reason)}` : ''}</span>
    <span class="cardrow"><span class="num">${plural(entry.requests, 'request')} held · ${secs(entry.duration_seconds)} · peak ${kilo(entry.peak_tokens)} tok</span>
      ${entry.active ? html`<span class="waitbadge">WAITING</span>` : html`<span class="tag">${ended}</span>`}</span>
    ${entry.restore_possible ? html`<span class="meta">Open at the end of the trace: a restore may resume it.</span>` : null}`;
}
function DeliveryCard({entry}) {
  const chips = deltaChips(entry.delta_counts);
  const preview = entry.delta_preview || [];
  return html`<span class="mtitle"><span class=${`dkind ${deliveryTone(entry.delivery_kind)}`}>${deliveryWord(entry.delivery_kind)}</span>${entry.knowledge_version ? ` ${entry.knowledge_version}` : ''}${entry.previous_version ? html`<span class="note"> after ${entry.previous_version}</span>` : null}</span>
    ${!entry.printed_counts || entry.delivery_kind === 'refused' || entry.delivery_kind === 'undelivered'
      ? html`<span class="num">${entry.reason ? label(entry.reason) : entry.summary || 'What changed is unavailable.'}</span>` : null}
    ${entry.printed_counts ? html`<${PrintedCounts} counts=${entry.printed_counts} />` : null}
    ${chips.length ? html`<span class="chips">${chips.map(c => html`<span class="tag delta" data-bucket=${c.bucket}>${c.text}</span>`)}</span>` : null}
    ${preview.length ? html`<span class="meta">${preview.slice(0, 2).map(p => `${label(p.bucket)}: ${p.text || p.title || p.subject || p.id}`).join(' · ')}${preview.length > 2 ? ` · +${preview.length - 2}` : ''}</span>` : null}
    <span class="meta num">${entry.covered_step !== null && entry.covered_step !== undefined ? `covers through step ${entry.covered_step}` : 'coverage unrecorded'}</span>`;
}
function CoverageCard({entry}) {
  return html`<span class="mtitle" data-host-coverage=${entry.stage} data-coverage-version=${entry.version ?? ''} data-coverage-request=${entry.request_id ?? ''}>Coverage ${label(entry.stage)}${entry.version ? ` · ${entry.version}` : ''}</span>
    <span class="meta num">${entry.operation_id || ''}${entry.request_id ? ` · ${entry.request_id} · ${entry.ops_uncovered_at_request_start} uncovered operations` : ''}
      ${entry.reason ? label(entry.reason) : ''}</span>`;
}
const OPS = {upsert: 'Threads updated', set_status: 'Status changed', clear_completed: 'Completed threads cleared'};
function FindingCard({entry, numbers}) {
  const handoff = entry.finding_kind === 'handoff';
  return html`<span class="mtitle">${handoff && numbers ? `Handoff ${numbers.get(entry.payload && entry.payload.actor) || ''} → next actor` : findingText({kind: entry.finding_kind, payload: entry.payload})}</span>
    <span class="cardrow"><${Pv} source=${entry.source} /><span class="meta num">${entry.seq === null ? '' : `#${entry.seq}`}</span></span>`;
}
const CARDS = {step: StepCard, context_cut: CutCard, coverage_wait: WaitCard, knowledge_delivery: DeliveryCard, knowledge_coverage: CoverageCard, working_state: WorkingStateCard, finding: FindingCard};
const KLASS = e => (e.entry_kind === 'step' ? `step${isAlertEntry(e) ? ' bad' : ''}${isReadTool(e.tool) ? ' read' : ''}`
  : e.entry_kind === 'context_cut' ? `cut ${cutTone(e)}` : e.entry_kind === 'coverage_wait' ? `wait${e.active ? ' active' : ''}`
  : e.entry_kind === 'knowledge_delivery' ? `memory ${deliveryTone(e.delivery_kind)}` : e.entry_kind === 'knowledge_coverage' ? 'memory' : e.entry_kind === 'working_state' ? 'plan'
  : e.finding_kind === 'handoff' ? 'handoff' : `alert ${e.finding_kind === 'death' || e.finding_kind === 'custody_stop' ? 'severe' : ''}`);

function StoryFeed() {
  // Start at the carried work instead of the quit prompt's calls. A targeted step or
  // inspector still opens in its story. An explicit panel choice lasts for this run.
  const [open, setOpen] = useState(null);
  const returning = store.summary.state === 'final' && store.summary.working_state?.initial?.item_count > 0
    && store.cursor === null && store.inspect === null;
  const review = (open ?? returning) && hasWorkingState(store.summary);
  const [filter, setFilter] = useState('all');
  const [query, setQuery] = useState('');
  const [extra, setExtra] = useState({newer: 0, older: 0});
  const [briefing, setBriefing] = useState(null);
  const list = useRef(null);
  const index = cursorIndex();
  const step = store.steps[index];
  const seq = step ? step.seq : null;
  const needle = query.trim().toLowerCase();
  const counts = useMemo(() => Object.fromEntries(FILTERS.map(([key, , match]) => [key, store.feed.filter(match).length])), [store.feed]);
  const numbers = useMemo(() => actorNumbers(store.feed), [store.feed]);
  const rows = useMemo(() => {   // newest first
    const match = FILTERS.find(([key]) => key === filter)[2];
    return store.feed.filter(e => match(e) && (!needle || searchText(e).includes(needle))).reverse();
  }, [store.feed, filter, needle]);
  const reset = patch => { setExtra({newer: 0, older: 0}); setBriefing(null); patch(); };
  // The active entry, or the newest one at or before the playhead when the filter hides it.
  let active = rows.findIndex(e => e.seq === seq && e.entry_kind === 'step');
  if (active < 0) active = rows.findIndex(e => e.seq !== null && seq !== null && e.seq <= seq);
  const center = Math.max(0, active);
  const from = Math.max(0, center - WINDOW - extra.newer), to = Math.min(rows.length, center + WINDOW + extra.older);
  useEffect(() => { setExtra({newer: 0, older: 0}); setBriefing(null); }, [store.runId]);
  useEffect(() => {   // keep the active card in view inside the list, without moving the page
    const box = list.current, card = box && box.querySelector('[aria-current="true"]');
    if (!card) { if (box && isLive()) box.scrollTop = 0; return; }
    const top = card.offsetTop, bottom = top + card.offsetHeight;
    if (top < box.scrollTop || bottom > box.scrollTop + box.clientHeight) box.scrollTop = Math.max(0, top - box.clientHeight / 3);
  }, [seq, filter, needle, store.runId, rows.length === 0, review]);
  const storyBox = useRef(null);
  const inspectorOpen = store.inspect !== null && store.feed.some(e => e.id === store.inspect);
  useLayoutEffect(() => {
    if (storyBox.current) storyBox.current.inert = inspectorOpen;
  }, [inspectorOpen]);
  return html`<section class="story panel interp" ref=${storyBox} aria-label="Story feed" aria-hidden=${inspectorOpen ? 'true' : null}>
    <header class="storyhead"><h2>${review ? 'What changed' : 'Continuity'}</h2>
      ${hasWorkingState(store.summary) ? html`<button type="button" class="btn" id="catch-up" aria-pressed=${review}
        onClick=${() => setOpen(!review)}>${review ? 'Story feed' : 'Catch up'}</button>` : null}
      <span class="note num" id="story-count">${review ? 'Recorded changes' : needle ? `${count(rows.length)} found` : `${count(rows.length)} shown`}</span>
      ${review ? null : html`<${Segmented} label="Story filter" className="chipset" value=${filter} onChange=${v => reset(() => setFilter(v))}
        options=${FILTERS.map(([value, text]) => ({value, text, id: `story-${value}`, count: counts[value]}))} />
      <input type="search" id="story-search" placeholder="Search the story" aria-label="Search the story" value=${query} onInput=${e => { const v = e.currentTarget.value; reset(() => setQuery(v)); }} />`}</header>
    ${review ? html`<${CatchUp} key=${store.runId} run=${store.runId} onStep=${seq => { setOpen(true); set({held: false}); setCursorSeq(seq); }} />` : !store.feedMeta ? html`<${Waiting} store=${store} what="the story" />` : html`
      ${store.feedMeta.source === 'host_trace' ? null : html`<p class="note" id="story-source">No host trace is available for this run, so the story has no intents, costs, context cuts or memory deliveries.</p>`}
      <ol class="storylist" ref=${list} id="story">
        ${from > 0 ? html`<li class="more"><button type="button" class="btn" onClick=${() => setExtra({...extra, newer: extra.newer + MORE})}>${count(from)} newer</button></li>` : null}
        ${rows.slice(from, to).map(entry => {
          const Card = CARDS[entry.entry_kind];
          const here = entry.seq === seq && entry.entry_kind === 'step';
          const version = entry.entry_kind === 'knowledge_delivery' ? entry.knowledge_version : entry.entry_kind === 'context_cut' && entry.briefing ? entry.briefing.knowledge_version : null;
          const canReadBriefing = entry.entry_kind === 'context_cut' && entry.briefing?.request_id && entry.briefing?.delivery_line != null;
          const expanded = canReadBriefing && briefing === entry.id;
          return html`<li key=${entry.id} class="card ${KLASS(entry)} ${here ? 'here' : ''}" aria-current=${here ? 'true' : null} data-entry=${entry.id} data-kind=${entry.entry_kind}>
            <button type="button" class="cardmain" data-jump=${entry.seq} disabled=${entry.seq === null} onClick=${() => setCursorSeq(entry.seq)}><${Card} entry=${entry} numbers=${numbers} /></button>
            <div class="acts">${entry.entry_kind === 'step' ? html`<button type="button" class="inspect" aria-label=${`Inspect step ${entry.seq ?? ''}`} onClick=${() => { if (entry.seq !== null) setCursorSeq(entry.seq); set({inspect: entry.id}); }}>Inspect</button>` : null}
              ${canReadBriefing ? html`<button type="button" class="inspect" data-briefing=${entry.briefing.delivery_id} aria-expanded=${expanded}
                aria-controls=${expanded ? `briefing-${entry.id}` : null} onClick=${() => setBriefing(expanded ? null : entry.id)}>Briefing</button>` : null}
              ${entry.entry_kind === 'working_state' && entry.event === 'working-state-commit' ? html`<button type="button" class="inspect" data-plan-commit=${entry.id}
                aria-label=${`Open the plan of commit r${entry.revision}`} onClick=${() => { set({planFocus: {actor: entry.actor, revision: entry.revision, wall: entry.wall, sha: entry.working_state_sha256, nonce: ++planFocusCount}}); setTimeout(() => document.getElementById('working-state-dock')?.scrollIntoView({block: 'nearest'}), 0); }}>Open plan</button>` : null}
              ${version ? html`<a class="inspect" data-version=${version} href=${memoryHref(version)}>${version} → Memory</a>` : null}</div>
            ${expanded ? html`<${CutBriefing} entry=${entry} />` : null}</li>`;
        })}
        ${to < rows.length ? html`<li class="more"><button type="button" class="btn" onClick=${() => setExtra({...extra, older: extra.older + MORE})}>${count(rows.length - to)} older</button></li>` : null}
        ${rows.length ? null : html`<li class="more note" role="status">${needle ? 'No entry matches.' : 'Nothing of this kind in this run.'}</li>`}
      </ol>`}</section>`;
}

/* ---------------------------------------------------------------- the tab */
export function Watch() {
  const s = store.summary, run = store.runId;
  const [shown, setShown] = useState(null);
  if (!s) return html`<section class="watchgrid" data-view="watch" aria-label="Watch"><${Panel} title="Watch" span="s12"><${Waiting} store=${store} what="the run" /><//></section>`;
  const step = store.steps[cursorIndex()];
  return html`<section class="watchgrid" data-view="watch" data-wide=${store.feedWide ? 'yes' : 'no'} aria-label="Watch">
    <div class="watchleft"><${FeedPlayer} key=${run} run=${run} step=${step} onShown=${setShown} /><${Timeline} />${hasWorkingState(store.summary) ? html`<${WorkingStateDock} displayed=${shown} />` : null}</div>
    <div class="watchright"><${StoryFeed} key=${run} /><${Inspector} /></div></section>`;
}
