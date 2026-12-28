// Recorded Watch only. A citation identifies a picture, never a unique cause or a successful project.
import {html, useLayoutEffect, useRef, useState, keyText} from './ui.js';
import {store, selectedRun, framePath, runPath, useView} from './data.js';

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

function usePicture(run, source) {
  const path = run && source?.startsWith(run.session + '-') &&
    runPath(run.session, 'feed?source=' + encodeURIComponent(source));
  const {data, error} = useView(path || null, 0);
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
    <b>${item.id} · ${item.status}</b> ${item.text}<strong>${label} → Compare changes</strong></button>
    ${open ? html`<${Compare} ...${comparison} start=${{item, picture, label, checking}} close=${() => setOpen(false)} />` : null}`;
}

function Finish({plan}) {
  return html`<div class="return-outstanding"><b>At finish · player’s plan ${plan && 'r' + plan.revision}</b>
    ${plan ? plan.items.map(i => html`<p key=${i.id}>${itemText(i)}</p>`) : html`<p>Final plan unavailable.</p>`}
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

function Change({change}) {
  const {plan, prior, closed, update} = change;
  return html`<div class="return-result"><b>Player’s update · ${prior ? 'r' + prior.revision + ' → ' : ''}r${plan.revision}</b>
    ${closed.map(i => html`<p key=${i.id}>${i.id} · ${i.closed_as || 'removed'} · ${i.text}</p>`)}
    <p>${itemText(active(plan)) || 'No active item'}</p>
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
    : html`<${Evidence} key=${picture.source} picture=${picture} mark=${change.mark} selected=${row} />`}
    <${Change} change=${change} /></section>`;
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

function Compare({start, opening, finish, changes, partial, pages, close}) {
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
    <p><b>Opening plan · r${opening.revision}</b> · ${itemText(start.item)} · ${start.label}</p>
    <div class="return-pair">
      <div>${start.checking ? html`<p>Checking earlier evidence…</p>` : start.picture.matches ? html`<${Evidence} picture=${start.picture} />`
        : html`<p>Earlier session action unverified.</p>
          ${previous ? html`<b>Previous update on this page · same return</b>
            <${ReturnStep} choice=${{change:previous, row:previous.anchor}} />` : null}`}
        ${!choice ? html`<${Finish} plan=${finish} />` : null}
      </div>
      ${choice ? html`<${ReturnStep} choice=${choice} />` : html`<div>
        <h3>Choose a change on this return</h3>
        <p>Candidate pictures in plan order. Goals and IDs may change.</p>
        ${partial || pages.next != null || pages.previous != null ? 'Partial history · more may exist outside this page.' : null}
        ${!groups.length ? 'No matched updates available.' : null}
        ${groups.map(({change, rows, gap}, index) => html`<div class="return-options" key=${change.mark.id}>
          <b>r${change.plan.revision} · ${itemText(active(change.plan)) || change.title}</b>
          ${rows.map(([row, labels]) => html`<button key=${row.order} type="button" data-revision=${change.plan.revision} data-seq=${row.seq}
            onClick=${() => setChoice({change, row, index})}>#${row.seq} · ${labels.join(', ')} · ${row.intent || row.tool || 'Action unavailable'}${row.intent_omitted_characters ? ' [clipped]' : ''}</button>`)}
          ${gap || !rows.length ? 'Some citations unavailable or clipped' : null}</div>`)}
      </div>`}
    </div>
    ${choice ? html`${next ? html`<p><b>Next recorded update on this page · r${next.plan.revision}</b> · ${next.closed.map(i => i.id + ' ' + (i.closed_as || 'removed') + ' · ')}${itemText(active(next.plan))} · ${next.update?.intent}${next.update?.intent_omitted_characters ? ' [clipped]' : ''}</p><${LaterHints} change=${next} />` : null}
      <${Finish} plan=${finish} />` : null}
  </dialog>`;
}

export function ReturnComparison(props) {
  const {opening, finish} = props;
  return html`<h3>Opening plan · r${opening.revision}</h3>
    <p>Pick an item, then a change to check the player’s claims.</p>
    ${opening.items.map(item => {
      const refs = sources(item);
      return (refs.length ? refs : [null]).map(source => html`<${OpeningChoice} key=${item.id + source}
        comparison=${props} item=${item} source=${source} />`);
    })}
    <${Finish} plan=${finish} />`;
}
