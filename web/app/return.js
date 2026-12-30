// Watch evidence and recorded returns. A picture citation identifies a frame. Attribution is a separate check.
import {html, useEffect, useLayoutEffect, useRef, useState, keyText} from './ui.js';
import {store, selectedRun, framePath, runPath, viewerGet, useView, subscribeStore, RouteError} from './data.js';

// Bound concurrent immutable `feed?source=` lookups per page so Watch limits pressure on the gateway's 8 forwarding slots.
const MAX_SOURCE_FETCHES = 2;
const SOURCE_CACHE_LIMIT = 200;
const PATH_PLACEHOLDER = '[path withheld]';
const sourceCache = new Map();
const sourceInflight = new Map();
const sourceQueue = [];
let activeSourceFetches = 0;

function pumpSourceQueue() {
  while (activeSourceFetches < MAX_SOURCE_FETCHES && sourceQueue.length) {
    const job = sourceQueue.shift();
    if (!job.waiters) {
      sourceInflight.delete(job.path);
      continue;
    }
    job.started = true;
    activeSourceFetches++;
    viewerGet(job.path).then(data => {
      if (sourceCache.size >= SOURCE_CACHE_LIMIT) sourceCache.delete(sourceCache.keys().next().value);
      sourceCache.set(job.path, data);
      sourceInflight.delete(job.path);
      job.resolve(data);
    }, error => {
      // Retire the failed job before notifying waiters so an immediate recovery retry never re-attaches to it.
      if (sourceInflight.get(job.path) === job) sourceInflight.delete(job.path);
      job.reject(error);
    }).finally(() => {
      activeSourceFetches--;
      if (sourceInflight.get(job.path) === job) sourceInflight.delete(job.path);
      pumpSourceQueue();
    });
  }
}

function acquireSourceQueued(path) {
  if (sourceCache.has(path)) {
    const hit = sourceCache.get(path);
    sourceCache.delete(path);
    sourceCache.set(path, hit);
    return {promise: Promise.resolve(hit), cancel: () => {}};
  }
  let job = sourceInflight.get(path);
  if (!job) {
    let resolve, reject;
    const promise = new Promise((res, rej) => { resolve = res; reject = rej; });
    job = {path, promise, resolve, reject, waiters: 0, started: false};
    sourceInflight.set(path, job);
    sourceQueue.push(job);
  }
  job.waiters++;
  let released = false;
  pumpSourceQueue();
  const cancel = () => {
    if (released) return;
    released = true;
    job.waiters--;
    if (!job.started && job.waiters === 0) {
      const idx = sourceQueue.indexOf(job);
      if (idx !== -1) sourceQueue.splice(idx, 1);
      sourceInflight.delete(path);
    }
  };
  return {promise: job.promise, cancel};
}

function useQueuedSourceView(path) {
  const [state, setState] = useState({path: null, data: null, error: null});
  useEffect(() => {
    if (!path) return undefined;
    let dead = false, failed = false, failedEpoch = store.recoveryEpoch, active = null;
    const start = () => {
      if (sourceCache.has(path)) {
        failed = false;
        setState({path, data: sourceCache.get(path), error: null});
        return;
      }
      const startEpoch = store.recoveryEpoch;
      failed = false;
      active = acquireSourceQueued(path);
      active.promise.then(
        data => { if (!dead) { failed = false; setState({path, data, error: null}); } },
        error => {
          if (!dead) {
            failed = true;
            failedEpoch = startEpoch;
            if (!(error instanceof RouteError) && store.recoveryEpoch > startEpoch) {
              start();
              return;
            }
            setState({path, data: null, error});
          }
        },
      );
    };
    const unsubscribe = subscribeStore(() => {
      if (failed && !dead && store.recoveryEpoch > failedEpoch) start();
    });
    start();
    return () => {
      dead = true;
      active?.cancel();
      unsubscribe();
    };
  }, [path]);
  return state.path === path ? state : {path, data: null, error: null};
}

const sources = item => [...new Set((item?.refs || []).filter(r => r.kind === 'source_id').map(r => r.id))];
const active = plan => plan.items.find(i => i.status === 'active');
const itemText = item => item && item.id + ' · ' + item.status + ' · ' + item.text;
const numbers = rows => rows.map(row => '#' + row.seq).join(', ');
const sameWorld = (run, labels) => labels?.world && labels.lineage && run?.state === 'final'
  && run.labels?.world === labels.world && run.labels.lineage === labels.lineage;

export function carried(current, earlier, opening) {
  const end = earlier?.working_state?.final;
  return sameWorld(earlier, current.labels) && earlier.session !== current.session
    && Number.isFinite(earlier.started_wall) && Number.isFinite(current.started_wall)
    && end?.event === 'player-finish' && Number.isFinite(end.wall_time)
    && earlier.started_wall < end.wall_time && end.wall_time < current.started_wall
    && !!end.working_state_sha256 && end.working_state_sha256 === opening.working_state_sha256
    && end.working_state_sha256 === current.working_state?.initial?.working_state_sha256;
}

export function PlanRefs({item}) {
  return (item?.refs || []).filter(ref => ref.kind !== 'source_id').map(ref =>
    html`<span class="tag quiet watch-ref" key=${ref.kind + ':' + ref.id} data-plan-ref=${ref.kind}>Plan claim · ${ref.kind === 'fact_id' ? 'Fact' : ref.kind === 'state_key' ? 'State key' : ref.kind} · ${ref.id}</span>`);
}

function clipTarget(value, limit = 120) {
  if (value.length <= limit) return value;
  const clipped = value.slice(0, limit);
  const tail = clipped.lastIndexOf('[');
  if (tail !== -1 && tail + PATH_PLACEHOLDER.length > clipped.length && value.startsWith(PATH_PLACEHOLDER, tail)) {
    return clipped.slice(0, tail).trimEnd() + '…';
  }
  return clipped + '…';
}

export function knowledgeTarget(entry) {
  const field = entry.tool === 'player_knowledge_read' ? 'id_or_title' : 'query';
  try {
    const value = JSON.parse(entry.arguments_preview)?.[field];
    if (typeof value === 'string' && value.trim()) return clipTarget(value, 120);
  } catch {
    // A bounded arguments preview can end inside the JSON.
  }
  return null;
}

function usePicture(run, source) {
  const path = run && source?.startsWith(run.session + '-') &&
    runPath(run.session, 'feed?source=' + encodeURIComponent(source));
  const {data, error} = useQueuedSourceView(path || null);
  if (!path || error) return {gap: 'Picture evidence unavailable'};
  if (!data) return {gap: 'Checking picture…', pending: true};
  // An interrupted return can still have a verified update. Only carried evidence
  // requires a finish. ReturnStep separately checks the selected step against its update.
  const end = run.working_state?.final?.wall_time;
  const openEnd = run.session === store.runId && end == null;
  if (data.session !== run.session || data.source_id !== source || !data.matches.length
      || !data.matches.every(({step}) => step.source_id === source && Number.isFinite(step.wall)
        && Number.isFinite(run.started_wall) && run.started_wall <= step.wall
        && (openEnd || (Number.isFinite(end) && step.wall < end)))) {
    return {gap: 'Source or timing unverified'};
  }
  return {run, source, matches: data.matches, truncated: data.truncated};
}

function OpeningChoice({item, source, comparison}) {
  const [open, setOpen] = useState(false);
  const {opening} = comparison;
  const {summary, runs, runId} = store;
  const session = source?.split('-')[0];
  const catalog = runs?.find(r => r.session === session && session !== runId && sameWorld(r, summary.labels));
  const {data, error} = useView(catalog ? runPath(session, 'summary') : null, 0);
  const linked = catalog && data?.session === session && carried(summary, data, opening)
    && summary.session === runId && sameWorld(selectedRun(), summary.labels);
  const picture = usePicture(linked && data, source);
  const checking = (catalog && !data && !error) || picture.pending;
  const label = !source ? 'No earlier picture cited' : !linked ? catalog && !data && !error
    ? 'Checking earlier plan…' : 'Earlier plan unverified'
    : picture.gap || 'Earlier ' + numbers(picture.matches.map(m => m.step)) + (picture.truncated ? ' + more' : '');
  return html`<button type="button" data-compare=${item.id} onClick=${() => setOpen(true)}>
    <b>${item.id} · ${item.status}</b> ${item.text}<${PlanRefs} item=${item} /><strong>${label} → Compare changes</strong></button>
    ${open ? html`<${Compare} ...${comparison} start=${{item, picture, label, checking}} close=${() => setOpen(false)} />` : null}`;
}

function Finish({plan}) {
  return html`<div class="return-outstanding"><b>At finish · player’s plan ${plan && 'r' + plan.revision}</b>
    ${plan ? plan.items.map(i => html`<p key=${i.id}>${itemText(i)} <${PlanRefs} item=${i} /></p>`) : html`<p>Final plan unavailable.</p>`}
    ${plan && !plan.items.length ? 'No outstanding items.' : null}</div>`;
}

// The key list is bounded separately from the argument and intent previews.
// A collection, missing trace or second origin leaves attribution open.
function Operation({step, mark, selected}) {
  const {plan, calls, seq} = step;
  return html`<div class="return-step">
    <b>#${seq} · ${step.kind} · ${plan ? 'plan r' + plan.revision : 'plan unverified'}</b>
    ${plan ? plan.active || 'No active item' : null}
    ${!calls.length || step.calls_truncated ? html`<p>Calls missing or clipped · attribution unverified</p>` : null}
    ${calls.map(call => {
      const clipped = call.intent_omitted_characters || call.arguments_omitted_characters || call.result?.receipts_omitted
        || call.keys.some(k => k.length >= 128);
      const ordered = !selected || selected.seq !== seq || selected.order === call.order;
      const linked = ordered && call.exact_step && call.operation_id && call.operation_id === step.operation_id
        && call.seq === seq && call.actor === step.actor && call.source_id === step.source_id
        && call.result?.source_id === step.source_id && Number.isFinite(call.wall) && call.wall <= step.wall;
      const later = mark && step.wall >= mark.wall;
      const delivered = (!mark || later || call.order < mark.order) && calls.length === 1 && !step.calls_truncated && !clipped && linked && call.receipt_match;
      return html`<p key=${call.order}><b>${call.keys.includes('click') ? call.arguments_preview : call.keys.map(keyText).join(' → ') || call.tool}</b> ${later ? 'After update · ' : ''}
        ${delivered ? 'Input delivered · capture matched' : step.kind === 'observe' && linked ? 'Observation' : 'Attribution unverified'}
        ${clipped ? ' · clipped evidence' : ''}${call.intent ? ' · Intent · ' + call.intent : ''}</p>`;
    })}
  </div>`;
}

function Evidence({picture, mark, selected}) {
  const [failed, setFailed] = useState(false);
  if (picture.gap) return html`<p>${picture.gap}</p>`;
  const {run, source, matches, truncated} = picture;
  const steps = matches.map(m => m.step);
  const [only] = matches;
  const missing = failed || steps.some(s => s.frame_availability !== 'retained');
  return html`<div class="return-proof">
    <h3>${run.run} · ${numbers(steps)}${truncated ? ' + more' : ''}</h3>
    ${missing ? html`<p>Picture unavailable. Effect unverified.</p>`
      : html`<img src=${framePath(run.session, source)} alt=${'Recorded picture ' + numbers(steps)} onError=${() => setFailed(true)} />`}
    ${truncated || steps.length > 1 ? html`<strong>Shared picture${truncated ? ' · list clipped' : ''} · no unique attribution</strong>` : null}
    ${steps.map(step => html`<${Operation} key=${step.seq} step=${step} mark=${mark} selected=${selected} />`)}
    ${steps.length === 1 ? html`<p class="note">Adjacent steps · ${[only.before, only.after].map(s =>
      s ? '#' + s.seq + ' ' + s.kind : 'unavailable').join(' / ')}</p>` : null}
  </div>`;
}

// Later hints can correct a closure. They say nothing about the input's original purpose.
function LaterHints({change}) {
  return change.notes.filter(n => n.tool === 'player_hint' && n.order > change.mark.order).map(n =>
    html`<p key=${n.order}><b>Later player note on #${n.seq}</b> · ${n.intent}${n.intent_omitted_characters ? ' [clipped]' : ''}</p>`);
}

function RecordedInput({row}) {
  const run = store.summary;
  const final = run?.state === 'final' && !run.evaluator_freshness;
  const path = final && row.operation_id && row.source_id?.startsWith(run.session + '-')
    ? runPath(run.session, 'feed?source=' + encodeURIComponent(row.source_id)) : null;
  const {data} = useQueuedSourceView(path);
  const step = data?.session === run?.session && data?.source_id === row.source_id
    ? data.matches.find(({step}) => step.seq === row.seq && step.actor === row.actor
        && step.operation_id === row.operation_id)?.step : null;
  const calls = !step?.calls_truncated && row.request_id && row.tool_call_id
    ? step?.calls.filter(c => c.exact_step && c.actor === row.actor
        && c.request_id === row.request_id && c.tool_call_id === row.tool_call_id)
    : null;
  const match = calls?.length === 1 ? calls[0].receipt_match : null;
  return html`<tr data-recorded-input=${row.seq}><th scope="row">#${row.seq}</th>
    <td>${row.keys.map(keyText).join(' · ') || 'Unavailable'}</td>
    <td>${row.intent || 'Unavailable'}${row.intent_omitted_characters ? ' [clipped]' : ''}</td>
    <td>${match === true ? 'Yes' : match === false ? 'No' : 'Unverified'}</td></tr>`;
}

const INPUT_SLICE = 2;

export function RecordedInputs({inputs, startKnown}) {
  const [offset, setOffset] = useState(null);
  if (!inputs.length) return html`<p class="note">No recorded inputs in this selection.</p>`;
  const more = Math.max(0, inputs.length - 2 * INPUT_SLICE);
  const activeOffset = more && offset !== null ? Math.min(offset, Math.max(0, more - 1)) : null;
  const hidden = more && activeOffset === null;
  const end = activeOffset === null ? 0 : Math.min(more, activeOffset + INPUT_SLICE);
  return html`<section class="watch-evidence" aria-label="Recorded inputs">
    <h3>Recorded inputs · #${inputs[0].seq}${inputs.length > 1 ? '–#' + inputs.at(-1).seq : ''}</h3>
    ${!startKnown ? html`<p class="note">Earlier interval boundary unverified.</p>` : null}
    <table class="watch-inputs">
      <thead><tr><th scope="col">Seq</th><th scope="col">Keys</th><th scope="col">Intent · player claim</th><th scope="col">Receipt match</th></tr></thead>
      <tbody>
        ${inputs.slice(0, INPUT_SLICE).map(row => html`<${RecordedInput} key=${row.id} row=${row} />`)}
        ${more ? html`<tr><td colSpan="4">${hidden
          ? html`<button type="button" class="btn" onClick=${() => setOffset(0)}>${more} intermediate ${more === 1 ? 'step' : 'steps'} hidden · Show</button>`
          : html`<button type="button" class="btn" onClick=${() => setOffset(null)}>Hide intermediate steps</button>
            <span> ${activeOffset + 1}–${end} of ${more} </span>
            <button type="button" class="btn" disabled=${activeOffset === 0} onClick=${() => setOffset(Math.max(0, activeOffset - INPUT_SLICE))}>Previous</button>
            <button type="button" class="btn" disabled=${end === more} onClick=${() => setOffset(end)}>Next</button>`}</td></tr>` : null}
        ${activeOffset !== null ? inputs.slice(INPUT_SLICE + activeOffset, INPUT_SLICE + end)
          .map(row => html`<${RecordedInput} key=${row.id} row=${row} />`) : null}
        ${inputs.slice(Math.max(INPUT_SLICE, inputs.length - INPUT_SLICE))
          .map(row => html`<${RecordedInput} key=${row.id} row=${row} />`)}
      </tbody>
    </table>
  </section>`;
}

export function EarlierReadRefs({reads}) {
  if (!reads.length) return null;
  return html`<section class="watch-evidence" aria-label="Earlier active-plan reads">
    <h3>Earlier reads in active plan</h3>
    <div>${reads.slice(0, 8).map(({row, range}) => html`<span class="tag quiet watch-ref" key=${row.id} data-earlier-read=${range}>
      ${range}${row.request_id ? ' · ' + row.request_id : ''}${row.status && row.status !== 'ok' ? ' · attempt (' + row.status + ')' : ''} · ${knowledgeTarget(row) || 'Unavailable in preview'}</span>`)}</div>
    ${reads.length > 8 ? html`<p class="note">${reads.length - 8} more earlier reads in Continuity.</p>` : null}
  </section>`;
}

function formatRevRanges(revs) {
  const sorted = [...new Set(revs)].sort((a, b) => a - b);
  const ranges = [];
  for (const rev of sorted) {
    const last = ranges.at(-1);
    if (last && rev === last[1] + 1) last[1] = rev;
    else ranges.push([rev, rev]);
  }
  return ranges.map(([a, b]) => (a === b ? 'r' + a : `r${a}–r${b}`)).join(', ');
}

export function EarlierPlanRefs({refs}) {
  if (!refs.length) return null;
  return html`<section class="watch-evidence" aria-label="Earlier active-plan refs">
    <h3>Earlier active-plan refs</h3>
    <div>${refs.slice(0, 8).map(ref => html`<span class="tag quiet watch-ref" key=${ref.kind + ':' + ref.id} data-earlier-plan-ref=${ref.kind}>
      ${formatRevRanges(ref.revs)} · Plan claim · ${ref.kind === 'fact_id' ? 'Fact' : ref.kind === 'state_key' ? 'State key' : ref.kind} · ${ref.id}</span>`)}</div>
  </section>`;
}

export function ReadRefs({rows}) {
  const reads = rows.filter(row => row.tool === 'player_knowledge_read');
  if (!reads.length) return null;
  return html`<section class="watch-evidence" aria-label="Knowledge read references">
    <h3>Knowledge read references</h3>
    <div>${reads.slice(0, 8).map(row => html`<span class="tag quiet watch-ref" key=${row.id}>
      Read target${row.request_id ? ' · ' + row.request_id : ''} · ${knowledgeTarget(row) || 'Unavailable in preview'}</span>`)}</div>
    ${reads.length > 8 ? html`<p class="note">${reads.length - 8} more reads in Continuity.</p>` : null}
  </section>`;
}

function Change({change}) {
  const {plan, prior, closed, update} = change;
  return html`<div class="return-result" data-disposition><b>Player’s plan · ${prior ? 'r' + prior.revision + ' → ' : ''}r${plan.revision}</b>
    ${closed.map(i => html`<p key=${i.id}>${i.id} · ${i.closed_as || 'removed'} · ${i.text} <${PlanRefs} item=${prior?.items.find(p => p.id === i.id)} /></p>`)}
    ${plan.items.length ? plan.items.map(i => html`<p key=${i.id}>${itemText(i)} <${PlanRefs} item=${i} /></p>`) : html`<p>No active item</p>`}
    ${update ? html`<p>${update.intent}${update.intent_omitted_characters ? ' [clipped]' : ''}</p>` : null}
    <${LaterHints} change=${change} />
  </div>`;
}

function ReturnStep({choice}) {
  const {change, row} = choice;
  const picture = usePicture(store.summary, row?.source_id);
  const match = picture.matches?.some(({step}) => step.seq === row.seq && step.operation_id === row.operation_id
    && step.actor === row.actor && step.wall < change.mark.wall);
  return html`<section>${picture.gap || !match ? html`<p>${picture.gap || (picture.truncated ? 'Picture matches clipped · selected step unverified' : 'Step and update unverified')}</p>`
    : html`<${Evidence} key=${picture.source} picture=${picture} mark=${change.mark} selected=${row} />`}</section>`;
}

// Offer each cited action alongside the update's context. An earlier ID need not survive.
export function choices(changes, feed) {
  const bySource = new Map();
  for (const row of feed) {
    if (!row.exact_step || !row.source_id) continue;
    if (!bySource.has(row.source_id)) bySource.set(row.source_id, []);
    const rows = bySource.get(row.source_id);
    if (rows.length < 5) rows.push(row); // four visible and one to signal overflow
  }
  return changes.map(change => {
    const {plan, prior, closed, anchor, mark} = change;
    const diff = prior && plan.diff_from_previous;
    const changed = new Set(diff ? [...closed, ...diff.added, ...diff.changed].map(i => i.id) : []);
    const candidates = new Map();
    let gap = false;
    for (const snapshot of [plan, prior]) {
      for (const item of snapshot?.items || []) {
        if (!changed.has(item.id) && !(snapshot === plan && item.status === 'active')) continue;
        for (const id of sources(item)) {
          const rows = (bySource.get(id) || []).filter(row => row.order < mark.order);
          if (!rows.length || rows.length > 4) gap = true;
          for (const row of rows.slice(0, 4)) {
            if (!candidates.has(row)) candidates.set(row, []);
            candidates.get(row).push(item.id + ' r' + snapshot.revision);
          }
        }
      }
    }
    if (anchor && !candidates.has(anchor)) candidates.set(anchor, ['context']);
    return {change, rows: [...candidates], gap};
  });
}

function Compare({start, opening, finish, changes, partial, pages, close, evidence}) {
  const dialog = useRef(null);
  const [choice, setChoice] = useState(null);
  useLayoutEffect(() => { dialog.current.showModal(); }, []);
  useLayoutEffect(() => { dialog.current.scrollTop = 0; }, [choice]);
  const groups = choices(changes, store.feed);
  const previous = choice && groups[choice.index - 1]?.change;
  const next = choice && changes[choice.index + 1];
  return html`<dialog class="return-compare" role="dialog" aria-label="Compare recorded evidence" ref=${dialog} onClose=${close}>
    <header><h2>Compare recorded evidence</h2>
      <span>Check the pictures. Delivery alone cannot establish an effect.</span>
      ${choice ? html`<button class="btn" onClick=${() => setChoice(null)}>Other changes</button>` : null}
      <button class="btn" onClick=${() => dialog.current.close()}>Close</button></header>
    <p><b>Opening plan · r${opening.revision}</b> · ${itemText(start.item)} · ${start.label} <${PlanRefs} item=${start.item} /></p>
    ${choice ? html`<${Change} change=${choice.change} />` : null}
    <div class="return-pair">
      <div>
        <h3>Opening frame · ${start.item.id}</h3>
        ${start.checking ? html`<p>Checking earlier evidence…</p>` : start.picture.matches ? html`<${Evidence} picture=${start.picture} />`
          : html`<p>No verified frame link${start.item.refs?.length ? '.' : ' · opening refs are empty.'}</p>
            <p>Earlier session action unverified.</p>`}
        ${previous ? html`<p>Previous update on this page · r${previous.plan.revision}</p>` : null}
        ${!choice ? html`<${Finish} plan=${finish} />` : null}
      </div>
      ${choice ? html`<div>${choice.cited ? html`<${ReturnStep} choice=${choice} />` : null}${evidence(choice.change)}</div>` : html`<div>
        <h3>Choose a change on this return</h3>
        <p>Candidate pictures in plan order. Goals and IDs may change.</p>
        ${partial || pages.next != null || pages.previous != null ? 'Partial history · more may exist outside this page.' : null}
        ${!groups.length ? 'No matched updates available.' : null}
        ${groups.map(({change, rows, gap}, index) => html`<div class="return-options" key=${change.mark.id}>
          <b>r${change.plan.revision} · ${itemText(active(change.plan)) || change.title}</b>
          ${rows.map(([row, labels]) => html`<button key=${row.order} type="button" data-revision=${change.plan.revision} data-seq=${row.seq}
            onClick=${() => setChoice({change, row, index, cited: labels[0] !== 'context'})}>#${row.seq} · ${labels.join(', ')} · ${row.intent || row.tool || 'Action unavailable'}${row.intent_omitted_characters ? ' [clipped]' : ''}</button>`)}
          ${gap || !rows.length ? 'Some citations unavailable or clipped' : null}</div>`)}
      </div>`}
    </div>
    ${choice ? html`${next ? html`<p><b>Next recorded update on this page · r${next.plan.revision}</b> · ${next.closed.map(i => i.id + ' ' + (i.closed_as || 'removed') + ' · ')}${itemText(active(next.plan))} · ${next.update?.intent}${next.update?.intent_omitted_characters ? ' [clipped]' : ''}</p><${LaterHints} change=${next} />` : null}
      <${Finish} plan=${finish} />` : null}
  </dialog>`;
}

export function ReturnComparison(props) {
  const {opening, finish, compact} = props;
  const items = html`<div class="return-opening">
    <p>Pick an item, then a change to check the player’s claims.</p>
    ${opening.items.map(item => {
      const refs = sources(item);
      return (refs.length ? refs : [null]).map(source => html`<${OpeningChoice} key=${item.id + source}
        comparison=${props} item=${item} source=${source} />`);
    })}
    <${Finish} plan=${finish} /></div>`;
  return compact ? html`<details><summary>Opening plan · r${opening.revision}</summary>${items}</details>`
    : html`<h3>Opening plan · r${opening.revision}</h3>${items}`;
}
