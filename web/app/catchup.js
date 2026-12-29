// A review of the selected run. Only explicit step links move the shared Watch playhead.
import {html, useMemo, useState, Waiting, keyText, Pv} from './ui.js';
import {store, recordedPage, runPath, framePath, useView} from './data.js';
import {toolLabel} from './continuity.js';
import {PlanRefs, ReadRefs, RecordedInputs, ReturnComparison} from './return.js';

const marked = item => ['done', 'dropped'].includes(item.closed_as);
const removal = item => marked(item) ? 'marked ' + item.closed_as
  : item.closed_as === 'omitted' ? 'omitted' : 'removed · reason unknown';

const verifiedMark = (statuses, mark) => statuses.some(s => s.included && s.status === 'verified'
  && s.actor === mark.actor && s.revision === mark.revision && s.wall_time === mark.wall
  && s.working_state_sha256 === mark.working_state_sha256 && s.commit_sha256 === mark.commit_sha256);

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
    if (!mark || !Number.isFinite(mark.wall) || !verifiedMark(page.statuses, mark)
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
    const related = anchor ? (notes.get(step.seq) || []).filter(row => row.actor === mark.actor && row.source_id === step.source_id) : [];
    const updates = related.filter(row => row.tool === 'update_plan' && row.actor === mark.actor && row.order < mark.order
      && row.request_id === mark.request_id && row.tool_call_id === mark.tool_call_id);
    const update = updates.length === 1 ? updates[0] : null;
    const parked = plan.items.find(i => i.id === topic?.id && i.status === 'parked');
    const caption = [`r${plan.revision}`, anchor && '#' + anchor.seq, parked && parked.id + ' parked'].filter(Boolean).join(' · ');
    changes.push({caption, plan, prior: adjacent ? prior : null, mark, anchor, title, topic, closed,
      update, notes: related.filter(row => row !== update)});
  }
  return changes;
}

function Picture({entry, prior, unit, onStep}) {
  const [failed, setFailed] = useState(false);
  const step = store.steps.find(s => s.seq === entry.seq);
  const missing = failed || ['evicted', 'missing'].includes(step?.frame_availability);
  return html`<button type="button" class="return-frame" data-step=${entry.seq}
    title=${entry.intent || toolLabel(entry.tool)} onClick=${() => onStep(entry.seq)}>
    ${missing ? html`<span class="note">Image unavailable</span>`
      : html`<img src=${framePath(store.runId, entry.source_id)} alt=${'Recorded frame ' + entry.seq} onError=${() => setFailed(true)} />`}
    <span>#${entry.seq} · r${prior.revision} · ${unit.id}</span></button>`;
}

function Items({items}) {
  return items.map(item => html`<p key=${item.id}><b>${item.id} · ${item.status}</b> ${item.text} <${PlanRefs} item=${item} /></p>`);
}

function changeInterval(change, snapshots, statuses, feed, complete) {
  const {mark, anchor, prior} = change;
  const before = row => row.actor === mark.actor && row.order < mark.order;
  const previous = feed.findLast(row => before(row) && row.event === 'working-state-commit');
  // A trace mark can delimit the interval only when the immediately preceding plan was verified.
  const opening = snapshots.find(s => s.source === 'actor-opening' && s.actor === mark.actor);
  const startKnown = !!(complete && prior && (previous
    ? prior.source === 'commit' && prior.actor === previous.actor && prior.revision === previous.revision
      && prior.working_state_sha256 === previous.working_state_sha256 && prior.wall_time === previous.wall
      && Number.isFinite(previous.wall) && previous.wall < mark.wall && verifiedMark(statuses, previous)
    : opening?.working_state_sha256 === prior.working_state_sha256));
  const wall = previous?.wall ?? opening?.wall_time ?? -Infinity;
  const rows = startKnown ? feed.filter(row => before(row) && row.entry_kind === 'step'
    && (!previous || row.order > previous.order) && Number.isFinite(row.wall) && wall <= row.wall && row.wall < mark.wall) : [];
  // Match changesOnPage's global exact-step dedup so a collision elsewhere in the feed cannot slip into inputs.
  const globalSeen = new Map();
  for (const row of feed) {
    if (row.entry_kind !== 'step' || !row.exact_step || row.seq === null) continue;
    globalSeen.set(row.seq, globalSeen.has(row.seq) ? null : row);
  }
  const exact = rows.filter(row => row.exact_step && globalSeen.get(row.seq) === row);
  const inputSet = new Set((startKnown ? exact : []).filter(row => row.tool === 'computer_input'));
  if (anchor && anchor.tool === 'computer_input' && globalSeen.get(anchor.seq) === anchor) inputSet.add(anchor);
  const inputs = [...inputSet].sort((a, b) => a.seq - b.seq);
  const unit = prior?.items.find(i => i.status === 'active');
  const frame = unit && anchor && exact.includes(anchor) && anchor.operation_id ? anchor : null;
  const frameCited = !!(unit && frame && (unit.refs || []).some(r => r.kind === 'source_id' && r.id === frame.source_id));
  return {startKnown, inputs, unit, frame, frameCited, rows};
}

function ChangeEvidence({change, snapshots, statuses, onStep}) {
  const {mark, prior, plan} = change;
  const complete = store.feed.length >= store.feedMeta.total;
  const {startKnown, inputs, unit, frame, frameCited, rows} = changeInterval(change, snapshots, statuses, store.feed, complete);
  return html`<div class="watch-evidence">
    <section aria-label="Unit frame slot">
      <h3>Unit frame · ${unit?.id || change.topic?.id || plan.items.find(i => i.status === 'active')?.id || 'plan update'}</h3>
      ${frame ? html`<${Picture} key=${frame.id} entry=${frame} prior=${prior} unit=${unit} onStep=${onStep} />
        ${frameCited ? null : html`<p class="note">Interval frame during active plan · not cited in item refs.</p>`}`
        : html`<p class="note">No verified frame link to this item at the recorded step.</p>`}
    </section>
    <${RecordedInputs} key=${mark.id} inputs=${inputs} startKnown=${startKnown} />
    <${ReadRefs} rows=${rows} />
  </div>`;
}

function Moment({change, evidence, navigation}) {
  const {anchor, plan, prior, closed, notes, update} = change;
  const active = prior?.items.find(i => i.status === 'active');
  return html`<section class="return-moment" data-change=${plan.revision} aria-label="Selected plan change">
    <div class="return-result" data-disposition>
      <b>Player’s plan ${prior ? `· r${prior.revision} → r${plan.revision}` : `· r${plan.revision}`}</b>
      ${!prior ? html`<p class="note">Previous revision unavailable on this page.</p>` : null}
      ${active && !closed.some(c => c.id === active.id) ? html`<p><b>Previously active</b> ${active.text} <${PlanRefs} item=${active} /></p>` : null}
      ${closed.map(item => html`<p key=${item.id}><strong>${item.id} · ${removal(item)}</strong> ${item.text} <${PlanRefs} item=${prior?.items.find(i => i.id === item.id)} /></p>`)}
      ${update ? html`<p>${update.intent}</p>` : null}
      <${Items} items=${plan.items} />
    </div>
    ${navigation}
    ${evidence(change)}
    ${anchor ? html`<p><b>Step #${anchor.seq} · ${(anchor.keys || []).map(keyText).join(' ') || toolLabel(anchor.tool)}</b> · ${anchor.status}
      ${anchor.intent ? html`<br /><${Pv} source="player_claim" /> ${anchor.intent}` : null}</p>`
      : html`<p class="note">No matching recorded step available for this update.</p>`}
    ${notes.map(row => html`<p key=${row.id}><b>${toolLabel(row.tool)} · same picture</b> ${row.intent}</p>`)}
    <details><summary>Player’s situation at r${plan.revision}</summary><p>${plan.situation}</p></details>
  </section>`;
}

export function CatchUp({run, onStep}) {
  const [after, setAfter] = useState(null);
  const [choice, setChoice] = useState(null);
  const [jump, setJump] = useState(null);
  const query = jump ? '?before_wall=' + jump.wall : after === null ? '' : '?commit_after=' + after;
  const {data, error} = useView(runPath(run, 'working-state' + query), store.summary?.live ? 5000 : 0);
  const changes = useMemo(() => data ? changesOnPage(data, store.feed) : [], [data, store.feed]);
  const updateMarks = useMemo(() => store.feed.filter(row => row.event === 'working-state-commit'
    && row.cause === 'update_plan' && Number.isFinite(row.wall) && row.wall >= 0), [store.feed]);
  if (error || !data || !store.feedMeta) return html`<${Waiting} store=${store} what="recorded changes" error=${error} />`;
  const opening = data.snapshots?.find(s => s.source === 'opening');
  const finish = store.summary.working_state?.final;
  const finalPlan = store.summary.state === 'final' && finish?.event === 'player-finish' ? data.snapshots.find(s => s.source === 'actor-final'
    && s.actor === finish.actor && s.working_state_sha256 === finish.working_state_sha256) : null;
  const compare = recordedPage && store.summary.state === 'final' && opening?.items.length > 0;
  const complete = store.feed.length >= store.feedMeta.total;
  const partial = data.actors?.omitted || data.intermediate_commits_without_bytes || data.snapshots_omitted
    || data.commits?.statuses_omitted || data.commits?.statuses.some(row => row.status === 'verified' && !row.included);
  const selectedId = choice ?? jump?.id;
  const selected = selectedId != null ? changes.find(c => c.mark.id === selectedId)
    : compare ? null : changes.find(c => c.closed.some(marked)) || changes[0];
  const next = changes.indexOf(selected) + 1;
  const turn = cursor => { setChoice(null); setJump(null); setAfter(cursor); };
  const page = data.commits;
  const first = page.statuses.length ? page.statuses[0].wall_time ?? Infinity : -Infinity;
  const earlier = updateMarks.filter(row => row.wall < first);
  const evidence = change => html`<${ChangeEvidence} change=${change} snapshots=${data.snapshots} statuses=${page.statuses} onStep=${onStep} />`;
  const navigation = page.total ? html`<div class="return-navigation">
      <p class="note">Showing ${page.shown} of ${page.total} commit snapshots · ${page.omitted} omitted${page.start ? ` · ${page.start} earlier commit marks` : ''}.</p>
      ${partial ? html`<p class="note">Partial history. Some plan snapshots are unavailable.</p>` : null}
      ${earlier.length ? html`<label>Jump to an earlier recorded update
        <select aria-label="Earlier recorded update" value="" onChange=${e => {
          const target = earlier.find(row => String(row.id) === e.currentTarget.value);
          if (target) { setChoice(null); setJump(target); }
        }}><option value="">Choose update</option>${earlier.map(row => html`<option key=${row.id} value=${row.id}>r${row.revision} · ${row.actor}${row.seq === null ? '' : ' · #' + row.seq}</option>`)}</select></label>` : null}
      ${jump || after !== null ? html`<button class="btn" onClick=${() => turn(null)}>Newest changes</button>` : null}
      ${page.previous != null ? html`<button class="btn" onClick=${() => turn(page.previous)}>Earlier changes</button>` : null}
      ${page.next != null ? html`<button class="btn" onClick=${() => turn(page.next)}>Later changes</button>` : null}
    </div>` : null;
  return html`<div class="return-review" aria-label="Recorded changes" role="region" tabindex="0">
    ${compare ? html`<${ReturnComparison} key=${query} opening=${opening} finish=${finalPlan} changes=${complete ? changes : []}
      partial=${!!partial} pages=${page} evidence=${evidence} compact=${!!selected} />` : html`
      <p class="note">Player claims · Select a picture to inspect the recorded step and plan.</p>
      <h3>At the start${opening ? ' · r' + opening.revision : ''}</h3>
      ${opening?.items.length ? html`<div><${Items} items=${opening.items} /></div>` : html`<p>No opening items available.</p>`}
    `}
    ${!complete ? html`<p class="note">Waiting for the full story.</p>` : null}
    ${selected ? html`<${Moment} change=${selected} evidence=${evidence} navigation=${navigation} />`
      : compare && selectedId == null ? null : html`<p class="note">No verified plan update selected on this page.</p>`}
    ${!selected ? navigation : null}
    ${!compare && finalPlan?.items.length ? html`<div class="return-outstanding"><b>Still on the plan at finish · r${finalPlan.revision}</b>
      <${Items} items=${finalPlan.items} /></div>` : null}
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
  </div>`;
}
