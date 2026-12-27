// A review of the selected run. Only explicit step links move the shared Watch playhead.
import {html, useMemo, useState, Waiting, keyText, label, Pv} from './ui.js';
import {store, set, runPath, framePath, useView, setCursorSeq} from './data.js';
import {toolLabel, workingStateAt} from './continuity.js';

// Match a verified plan to its own trace mark, never to a nearby revision or the most recent card
// sharing its frame. The step predates the update. The player can issue other calls on that picture.
function changesOnPage(snapshots, feed) {
  const commits = new Map(), actions = new Map(), notes = new Map();
  for (const row of feed) {
    if (row.event === 'working-state-commit') commits.set(row.working_state_sha256, row);
    if (row.entry_kind !== 'step' || row.seq === null) continue;
    if (row.exact_step) actions.set(row.seq, row);
    else if (row.intent) {
      if (!notes.has(row.seq)) notes.set(row.seq, []);
      notes.get(row.seq).push(row);
    }
  }
  const changes = [];
  for (const plan of snapshots) {
    if (plan.source !== 'commit' || plan.commit.cause !== 'update_plan') continue;
    const diff = plan.diff_from_previous;
    const prior = snapshots[diff?.from_index];
    const mark = commits.get(plan.working_state_sha256);
    if (!mark || mark.actor !== plan.actor || mark.revision !== plan.revision || mark.wall !== plan.wall_time) continue;
    const step = actions.get(mark.seq);
    const anchor = step && step.source_id === mark.source_id && step.order < mark.order ? step : null;
    const adjacent = prior && prior.revision === plan.revision - 1;
    const closed = adjacent ? diff.removed : [];
    const changed = adjacent ? diff.changed.filter(c => c.fields.includes('text') || c.fields.includes('status')) : [];
    const added = adjacent ? diff.added : [];
    const topic = closed[0] || changed[0] || added[0];
    const title = closed.length ? (closed[0].closed_as ? 'Marked ' + label(closed[0].closed_as) : 'Removed')
      : changed.length ? 'Revised' : added.length ? 'Added' : 'Plan update';
    const related = anchor ? (notes.get(step.seq) || []).filter(row => row.source_id && row.source_id === step.source_id) : [];
    const update = related.find(row => row.tool === 'update_plan' && row.actor === mark.actor
      && row.request_id === mark.request_id && row.tool_call_id === mark.tool_call_id);
    const parked = plan.items.find(i => i.id === topic?.id && i.status === 'parked');
    const caption = [`r${plan.revision}`, anchor && '#' + anchor.seq, parked && parked.id + ' parked'].filter(Boolean).join(' · ');
    changes.push({caption, plan, prior: adjacent ? prior : null, mark, anchor, title, topic, closed,
      nearby: anchor ? [actions.get(step.seq - 1), step, actions.get(step.seq + 1)].filter(Boolean) : [],
      update, notes: related.filter(row => row !== update)});
  }
  return changes;
}

function Picture({entry, selected, snapshots}) {
  const [failed, setFailed] = useState(false);
  const step = store.steps.find(s => s.seq === entry.seq);
  const {state} = workingStateAt(entry.seq, store.feed, store.summary, null, step?.wall ?? entry.wall);
  const known = store.feed.length >= store.feedMeta.total && state && snapshots.find(s => s.working_state_sha256 === state.working_state_sha256);
  const missing = !entry.source_id || failed || ['evicted', 'missing'].includes(step?.frame_availability);
  return html`<button type="button" class="return-frame" data-step=${entry.seq} data-selected=${selected}
    title=${entry.intent || toolLabel(entry.tool)} onClick=${() => { set({held: false}); setCursorSeq(entry.seq); }}>
    ${missing ? html`<span class="note">Image unavailable</span>`
      : html`<img src=${framePath(store.runId, entry.source_id)} alt=${'Recorded frame ' + entry.seq} onError=${() => setFailed(true)} />`}
    <span>#${entry.seq} · ${known ? `r${known.revision}` : 'plan unverified'}</span></button>`;
}

function Items({items}) {
  return items.map(item => html`<p key=${item.id}><b>${item.id} · ${item.status}</b> ${item.text}</p>`);
}

function Moment({change, snapshots}) {
  const {anchor, plan, prior, closed, notes, nearby, update} = change;
  const active = prior?.items.find(i => i.status === 'active');
  return html`<section class="return-moment" data-change=${plan.revision} aria-label="Selected plan change">
    ${anchor ? html`
      <div class="return-frames">${nearby.map(row => html`<${Picture} key=${row.id} entry=${row} snapshots=${snapshots} selected=${row === anchor} />`)}</div>
      <p><b>Step #${anchor.seq} · ${(anchor.keys || []).map(keyText).join(' ') || toolLabel(anchor.tool)}</b> · ${anchor.status}
        ${anchor.intent ? html`<br /><${Pv} source="player_claim" /> ${anchor.intent}` : null}</p>
    ` : html`<p class="note">No matching recorded step available for this update.</p>`}
    <div class="return-result">
      <b>Player’s plan ${prior ? `· r${prior.revision} → r${plan.revision}` : `· r${plan.revision}`}</b>
      ${!prior ? html`<p class="note">Previous revision unavailable on this page.</p>` : null}
      ${active && !closed.some(c => c.id === active.id) ? html`<p><b>Previously active</b> ${active.text}</p>` : null}
      ${closed.map(item => html`<p key=${item.id}><strong>${item.id} · marked ${item.closed_as || 'removed'}</strong> ${item.text}</p>`)}
      ${update ? html`<p>${update.intent}</p>` : null}
      <${Items} items=${plan.items} />
    </div>
    ${notes.map(row => html`<p key=${row.id}><b>${toolLabel(row.tool)} · same picture</b> ${row.intent}</p>`)}
    <details><summary>Player’s situation at r${plan.revision}</summary><p>${plan.situation}</p></details>
  </section>`;
}

export function CatchUp({run}) {
  const [after, setAfter] = useState(0);
  const [choice, setChoice] = useState(null);
  const {data, error} = useView(runPath(run, 'working-state?commit_after=' + after), store.summary?.live ? 5000 : 0);
  const changes = useMemo(() => changesOnPage(data?.snapshots || [], store.feed), [data, store.feed]);
  if (error || !data || !store.feedMeta) return html`<${Waiting} store=${store} what="recorded changes" error=${error} />`;
  const opening = data.snapshots?.find(s => s.source === 'opening');
  const selected = choice !== null ? changes.find(c => c.mark.id === choice)
    : changes.find(c => c.closed.length) || changes[0];
  const next = changes.indexOf(selected) + 1;
  const turn = cursor => { setChoice(null); setAfter(cursor); };
  return html`<div class="return-review" aria-label="Recorded changes" role="region" tabindex="0">
    <p class="note">Player claims · Select a picture to inspect the recorded step and plan.</p>
    ${opening ? html`<div><h3>At the start · r${opening.revision}</h3>
      ${opening.items.length ? html`<${Items} items=${opening.items} />` : html`<p>No opening items.</p>`}</div>`
      : html`<p class="note">Opening plan unavailable.</p>`}
    ${store.feed.length < store.feedMeta.total ? html`<p class="note">Waiting for the full story.</p>` : null}
    ${!!(data.actors?.omitted || data.intermediate_commits_without_bytes || data.snapshots_omitted)
      ? html`<p class="note">Partial history. Some plan snapshots are unavailable.</p>` : null}
    ${selected ? html`<${Moment} change=${selected} snapshots=${data.snapshots} />` : html`<p class="note">${choice ? 'Choose an available update.' : 'No verified plan updates matched the story on this page.'}</p>`}
    ${selected ? html`<div class="return-next">
      ${changes.slice(next, next + 2).map(c => html`
        <button type="button" key=${c.mark.id} data-next-change=${c.plan.revision} onClick=${() => setChoice(c.mark.id)}>
          <b>${c.caption}</b> ${c.update?.intent || c.topic?.text || c.title}</button>`)}
    </div>` : null}
    ${changes.length ? html`<details open=${!selected}><summary>All ${changes.length} updates on this page</summary>
      <div class="return-picks">${changes.map(c => html`<button type="button" key=${c.mark.id}
        aria-pressed=${c === selected} title=${c.topic?.text || c.plan.situation}
        onClick=${() => setChoice(c.mark.id)}>r${c.plan.revision} ${c.title} ${c.topic?.id}</button>`)}</div>
    </details>` : null}
    <div>${data.commits?.previous != null ? html`<button class="btn" onClick=${() => turn(data.commits.previous)}>Earlier changes</button>` : null}
      ${data.commits?.next != null ? html`<button class="btn" onClick=${() => turn(data.commits.next)}>Later changes</button>` : null}</div>
  </div>`;
}
