// A review of the selected run. Only explicit step links move the shared Watch playhead.
import {html, useMemo, useState, Waiting, keyText, Pv} from './ui.js';
import {store, recordedPage, runPath, framePath, useView} from './data.js';
import {toolLabel, workingStateAt} from './continuity.js';
import {ReturnComparison} from './return.js';

const marked = item => ['done', 'dropped'].includes(item.closed_as);
const removal = item => marked(item) ? 'marked ' + item.closed_as
  : item.closed_as === 'omitted' ? 'omitted' : 'removed · reason unknown';

// Match a verified plan to its own trace mark, never to a nearby revision or the most recent card
// sharing its frame. The step predates the update. The player can issue other calls on that picture.
export function changesOnPage({snapshots, commits: page}, feed) {
  // A collection or another origin cannot replace the input, even on identical pixels.
  const unique = (map, key, row) => map.set(key, map.has(key) ? null : row);
  const commits = new Map(), actions = new Map(), notes = new Map();
  for (const row of feed) {
    if (row.event === 'working-state-commit') unique(commits, row.working_state_sha256, row);
    if (row.entry_kind !== 'step' || row.seq === null) continue;
    if (row.exact_step) unique(actions, row.seq, row);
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
    if (!mark || !Number.isFinite(mark.wall) || !page.statuses.some(s => s.included && s.status === 'verified'
      && s.actor === mark.actor && s.revision === mark.revision && s.wall_time === mark.wall
      && s.working_state_sha256 === mark.working_state_sha256 && s.commit_sha256 === mark.commit_sha256)
      || mark.actor !== plan.actor || mark.revision !== plan.revision || mark.wall !== plan.wall_time) continue;
    const step = actions.get(mark.seq);
    const anchor = step && step.actor === mark.actor && step.source_id && step.source_id === mark.source_id && step.order < mark.order ? step : null;
    const adjacent = prior && prior.revision === plan.revision - 1;
    const closed = adjacent ? diff.removed : [];
    const changed = adjacent ? diff.changed.filter(c => c.fields.includes('text') || c.fields.includes('status')) : [];
    const added = adjacent ? diff.added : [];
    const topic = closed[0] || changed[0] || added[0];
    const title = closed.length ? removal(closed[0])
      : changed.length ? 'Revised' : added.length ? 'Added' : 'Plan update';
    const related = anchor ? (notes.get(step.seq) || []).filter(row => row.source_id && row.source_id === step.source_id) : [];
    const updates = related.filter(row => row.tool === 'update_plan' && row.actor === mark.actor && row.order < mark.order
      && row.request_id === mark.request_id && row.tool_call_id === mark.tool_call_id);
    const update = updates.length === 1 ? updates[0] : null;
    const parked = plan.items.find(i => i.id === topic?.id && i.status === 'parked');
    const caption = [`r${plan.revision}`, anchor && '#' + anchor.seq, parked && parked.id + ' parked'].filter(Boolean).join(' · ');
    changes.push({caption, plan, prior: adjacent ? prior : null, mark, anchor, title, topic, closed,
      nearby: anchor ? [actions.get(step.seq - 1), step, actions.get(step.seq + 1)].filter(Boolean) : [],
      update, notes: related.filter(row => row !== update)});
  }
  return changes;
}

function Picture({entry, selected, snapshots, onStep}) {
  const [failed, setFailed] = useState(false);
  const step = store.steps.find(s => s.seq === entry.seq);
  const {state} = workingStateAt(entry.seq, store.feed, store.summary, null, step?.wall);
  const known = Number.isFinite(step?.wall) && step.source_id === entry.source_id
    && store.feed.length >= store.feedMeta.total && state && snapshots.find(s => s.working_state_sha256 === state.working_state_sha256);
  const missing = !entry.source_id || failed || ['evicted', 'missing'].includes(step?.frame_availability);
  return html`<button type="button" class="return-frame" data-step=${entry.seq} data-selected=${selected}
    title=${entry.intent || toolLabel(entry.tool)} onClick=${() => onStep(entry.seq)}>
    ${missing ? html`<span class="note">Image unavailable</span>`
      : html`<img src=${framePath(store.runId, entry.source_id)} alt=${'Recorded frame ' + entry.seq} onError=${() => setFailed(true)} />`}
    <span>#${entry.seq} · ${known ? `r${known.revision}` : 'plan unverified'}</span></button>`;
}

function Items({items}) {
  return items.map(item => html`<p key=${item.id}><b>${item.id} · ${item.status}</b> ${item.text}</p>`);
}

function Moment({change, snapshots, onStep}) {
  const {anchor, plan, prior, closed, notes, nearby, update} = change;
  const active = prior?.items.find(i => i.status === 'active');
  return html`<section class="return-moment" data-change=${plan.revision} aria-label="Selected plan change">
    ${anchor ? html`
      <div class="return-frames">${nearby.map(row => html`<${Picture} key=${row.id} entry=${row} snapshots=${snapshots} selected=${row === anchor} onStep=${onStep} />`)}</div>
      ${nearby[0] !== anchor && nearby[0].intent ? html`<p><b>#${nearby[0].seq} · ${(nearby[0].keys || []).map(keyText).join(' ') || toolLabel(nearby[0].tool)}</b> · ${nearby[0].intent}</p>` : null}
      <p><b>Step #${anchor.seq} · ${(anchor.keys || []).map(keyText).join(' ') || toolLabel(anchor.tool)}</b> · ${anchor.status}
        ${anchor.intent ? html`<br /><${Pv} source="player_claim" /> ${anchor.intent}` : null}</p>
    ` : html`<p class="note">No matching recorded step available for this update.</p>`}
    <div class="return-result">
      <b>Player’s plan ${prior ? `· r${prior.revision} → r${plan.revision}` : `· r${plan.revision}`}</b>
      ${!prior ? html`<p class="note">Previous revision unavailable on this page.</p>` : null}
      ${active && !closed.some(c => c.id === active.id) ? html`<p><b>Previously active</b> ${active.text}</p>` : null}
      ${closed.map(item => html`<p key=${item.id}><strong>${item.id} · ${removal(item)}</strong> ${item.text}</p>`)}
      ${update ? html`<p>${update.intent}</p>` : null}
      <${Items} items=${plan.items} />
    </div>
    ${notes.map(row => html`<p key=${row.id}><b>${toolLabel(row.tool)} · same picture</b> ${row.intent}</p>`)}
    <details><summary>Player’s situation at r${plan.revision}</summary><p>${plan.situation}</p></details>
  </section>`;
}

export function CatchUp({run, onStep}) {
  const [after, setAfter] = useState(0);
  const [choice, setChoice] = useState(null);
  const {data, error} = useView(runPath(run, 'working-state?commit_after=' + after), store.summary?.live ? 5000 : 0);
  const changes = useMemo(() => data ? changesOnPage(data, store.feed) : [], [data, store.feed]);
  if (error || !data || !store.feedMeta) return html`<${Waiting} store=${store} what="recorded changes" error=${error} />`;
  const opening = data.snapshots?.find(s => s.source === 'opening');
  const finish = store.summary.working_state?.final;
  const finalPlan = store.summary.state === 'final' && finish?.event === 'player-finish' ? data.snapshots.find(s => s.source === 'actor-final'
    && s.actor === finish.actor && s.working_state_sha256 === finish.working_state_sha256) : null;
  const compare = recordedPage && store.summary.state === 'final' && opening?.items.length > 0;
  const complete = store.feed.length >= store.feedMeta.total;
  const partial = data.actors?.omitted || data.intermediate_commits_without_bytes || data.snapshots_omitted
    || data.commits?.statuses_omitted || data.commits?.statuses.some(row => row.status === 'verified' && !row.included);
  const selected = choice !== null ? changes.find(c => c.mark.id === choice)
    : compare ? null : changes.find(c => c.closed.some(marked)) || changes[0];
  const next = changes.indexOf(selected) + 1;
  const turn = cursor => { setChoice(null); setAfter(cursor); };
  return html`<div class="return-review" aria-label="Recorded changes" role="region" tabindex="0">
    ${compare ? html`<${ReturnComparison} key=${after} opening=${opening} finish=${finalPlan} changes=${complete ? changes : []}
      partial=${!!partial} pages=${data.commits} />` : html`
      <p class="note">Player claims · Select a picture to inspect the recorded step and plan.</p>
      <h3>At the start${opening ? ' · r' + opening.revision : ''}</h3>
      ${opening?.items.length ? html`<div><${Items} items=${opening.items} /></div>` : html`<p>No opening items available.</p>`}
      ${finalPlan?.items.length ? html`<div class="return-outstanding"><b>Still on the plan at finish · r${finalPlan.revision}</b>
        <${Items} items=${finalPlan.items} /></div>` : null}
    `}
    ${!complete ? html`<p class="note">Waiting for the full story.</p>` : null}
    ${partial ? html`<p class="note">Partial history. Some plan snapshots are unavailable.</p>` : null}
    ${selected ? html`<${Moment} change=${selected} snapshots=${data.snapshots} onStep=${onStep} />`
      : compare && !choice ? null : html`<p class="note">No verified plan update selected on this page.</p>`}
    ${selected ? html`<div class="return-next">
      ${changes.slice(next, next + 2).map(c => html`
        <button type="button" key=${c.mark.id} data-next-change=${c.plan.revision} onClick=${() => setChoice(c.mark.id)}>
          <b>${c.caption}</b> ${c.update?.intent || c.topic?.text || c.title}</button>`)}
    </div>` : null}
    ${changes.length ? html`<details open=${!selected && !compare}><summary>All ${changes.length} updates on this page</summary>
      <div class="return-picks">${changes.map(c => html`<button type="button" key=${c.mark.id}
        aria-pressed=${c === selected} title=${c.topic?.text || c.plan.situation}
        onClick=${() => setChoice(c.mark.id)}>r${c.plan.revision} ${c.title} ${c.topic?.id}</button>`)}</div>
    </details>` : null}
    <div>${data.commits?.previous != null ? html`<button class="btn" onClick=${() => turn(data.commits.previous)}>Earlier changes</button>` : null}
      ${data.commits?.next != null ? html`<button class="btn" onClick=${() => turn(data.commits.next)}>Later changes</button>` : null}</div>
  </div>`;
}
