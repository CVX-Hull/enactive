// Recorded sources: what one request selected and received and the player's public reports (Memory's Usage & Claims),
// handoffs, and the archive behind All runs: forgetting episodes, the container inventory, and
// the operator's configured curator sources for the whole lineage.
// Read-only: every value comes from the viewer's routes; anchors open Watch or the original frame.
import {html, useState, useEffect, Panel, Pv, Waiting, Table, Insufficient, Callout, Disclosure, SubNav, bytes, fmtMoney, pct, shortId, trim, label, plural, clockTime} from './ui.js';
import {CONTAINER_MANIFEST, CURATOR_RUNNER_STATUS} from './contracts.js';
import {store, set, framePath, runPath, selectRun, sessionOf, setCursorSeq, stepOfSource, useStore, useView, API} from './data.js';
import {sourceReadText, toolLabel, workingStateLabel, commitCauseText, planCountsText, hasWorkingState} from './continuity.js';

const CURATOR_SOURCES = [['curator-drafts', 'Curator drafts'], ['results', 'Gate results'], ['sessions', 'Curator sessions']];
const ARCHIVE_SOURCES = [['episodes', 'Forgetting episodes'], ['containers', 'Containers']];

/* A slower poll for files the operator configures; the same outage marking and timeouts as every viewer read. */
export const useFrame = (path, every = 15000, refresh = 0) => useView(path, every, API, refresh);

/** The archive and the lineage's operator sources (`#runs/archive/<section>`); unconfigured sources stay hidden. */
export function Archive({section}) {
  const drafts = useFrame('curator-sources/draft-sources?limit=1', 0);
  const results = useFrame('curator-sources/result-sources?limit=1', 0);
  const sessions = useFrame('curator-sources/session-sources?limit=1', 0);
  const configured = {'curator-drafts': drafts.data, results: results.data, sessions: sessions.data};
  const operator = CURATOR_SOURCES.filter(([id]) => configured[id]?.total > 0);
  const tabs = [...ARCHIVE_SOURCES, ...operator];
  const current = tabs.some(([id]) => id === section) ? section : 'episodes';
  const body = {episodes: Episodes, containers: Containers, 'curator-drafts': CuratorDrafts, results: Curator, sessions: CuratorSession}[current];
  return html`<div class="s12"><${SubNav} id="archive-nav" tabs=${tabs} base="runs/archive" current=${current} label="Archive and operator sources" /></div>
    ${operator.length ? html`<p class="note s12 curator-records">Operator curator sources cover the whole lineage, not one run.</p>` : null}<${body} />`;
}

const planSource = plan => ({
  opening: 'Admission opening', 'actor-opening': `Actor ${plan.actor_index} opening`,
  'actor-final': `Actor ${plan.actor_index} final (${plan.sealed_at === 'handoff' ? 'handoff' : 'finish'})`,
  'admission-final': 'Admission final',
  commit: `Actor ${plan.actor_index} ${commitCauseText(plan.commit?.cause)} commit`,
})[plan.source];
const planLabel = plan => `${planSource(plan)} · r${plan.revision}`;
const PREMISE_TONES = {ok: 'ok', uncertain: 'watch', stale: 'alert'};

/** One typed reference: its premise as evaluated against the adopted knowledge, or provenance only for a source pin. */
function PremiseRef({reference}) {
  const premise = reference.premise;
  return html`<li data-plan-ref=${`${reference.kind}:${reference.id}`}>
    ${premise ? html`<span class=${`state ${PREMISE_TONES[premise] || 'watch'}`} data-premise=${premise}>${premise}</span>`
      : html`<span class="tag quiet" data-premise="unevaluated">${reference.kind === 'source_id' ? 'provenance pin' : 'not evaluated'}</span>`}
    ${' '}${label(reference.kind)} <code>${reference.id}</code>${reference.track ? ` · ${reference.track}` : ''}
    ${(reference.stamp?.readings || []).map(reading => html`<div class="note" key=${reading.id}>${reading.id} · <code>${reading.digest}</code></div>`)}
  </li>`;
}

const parkedCutsText = cuts => cuts === 1 ? '1 cut parked' : `${cuts} cuts parked`;

/** The flat plan: the active item first, then parked items with their observable readiness condition and how many
 *  context cuts each has stayed parked, shown on every parked item including those parked since the latest cut. */
function PlanItems({items}) {
  const ordered = [...items.filter(item => item.status === 'active'), ...items.filter(item => item.status !== 'active')];
  return html`<ul class="plan-items">${ordered.map(item => html`<li key=${item.id} data-plan-item=${item.id} data-status=${item.status}>
    <div class="plan-row"><span class=${`state ${item.status === 'active' ? 'clear' : 'quiet'}`}>${item.status}</span>
      <b class="plan-text">${item.text}</b> <span class="note">${item.id}</span>
      ${item.status === 'parked' ? html` <span class="tag quiet" data-plan-parked-cuts=${item.parked_cuts}>${parkedCutsText(item.parked_cuts)}</span>` : null}</div>
    <dl class="plan-fields">
      ${item.ready_when ? html`<dt>Ready when</dt><dd data-plan-ready>${item.ready_when}</dd>` : null}
      ${item.abandon_when ? html`<dt>Abandon when</dt><dd data-plan-abandon>${item.abandon_when}</dd>` : null}
      <dt>Progress</dt><dd class="num" data-plan-progress><span data-decisions>${item.progress.decisions}</span> ${item.progress.decisions === 1 ? 'decision' : 'decisions'} · <span data-rewrites>${item.progress.rewrites}</span> ${item.progress.rewrites === 1 ? 'rewrite' : 'rewrites'} · <span data-cuts>${item.progress.cuts}</span> ${item.progress.cuts === 1 ? 'cut' : 'cuts'}</dd>
      ${item.refs.length ? html`<dt>Premises</dt><dd><ul class="plan-refs">${item.refs.map(reference =>
        html`<${PremiseRef} key=${`${reference.kind}:${reference.id}`} reference=${reference} />`)}</ul></dd>` : null}
    </dl>
  </li>`)}</ul>`;
}

function RecentClosed({rows}) {
  return html`<ul class="plan-closed">${rows.map(row => html`<li key=${row.id} data-plan-closed=${row.id} data-closed-as=${row.closed_as}>
    <span class=${`state ${row.closed_as === 'done' ? 'ok' : row.closed_as === 'omitted' ? 'watch' : 'quiet'}`}>${row.closed_as}</span>
    ${' '}${row.text} <span class="note">${row.id} · ${row.cut_age === 0 ? 'since the last cut' : 'before the last cut'}</span></li>`)}</ul>`;
}

function PlanDiff({before, plan}) {
  const diff = plan.diff_from_previous;
  if (!diff || !before) return null;
  const changes = [['Added', diff.added], ['Removed', diff.removed], ['Changed', diff.changed], ['Newly closed', diff.closed]];
  return html`<details class="plan-diff"><summary>Changes since ${planLabel(before)}</summary>
    ${changes.map(([title, rows]) => html`<div key=${title}>
      <h4>${title} · ${rows.length}</h4>
      ${rows.length ? html`<ul>${rows.map(row => html`<li key=${row.id}>${row.id} · ${row.text}
        ${row.fields ? html`<span class="note"> · ${row.fields.map(label).join(', ')}</span>` : null}
        ${row.closed_as ? html`<span class="note"> · ${row.closed_as}</span>` : null}</li>`)}</ul>` : null}
    </div>`)}
    ${diff.aim_changed ? html`<h4 data-plan-aim-changed>Aim changed</h4><dl class="plan-fields">
      <dt>Before</dt><dd>${before.aim ?? '(empty)'}</dd><dt>After</dt><dd>${plan.aim ?? '(empty)'}</dd></dl>` : null}
    ${diff.active_unchanged_cuts_changed ? html`<h4 data-plan-unchanged-cuts-changed>Unchanged active cuts changed</h4><dl class="plan-fields">
      <dt>Before</dt><dd data-plan-unchanged-cuts-before>${before.active_unchanged_cuts}</dd>
      <dt>After</dt><dd data-plan-unchanged-cuts-after>${plan.active_unchanged_cuts}</dd></dl>` : null}
    ${diff.situation_changed ? html`<h4>Situation changed</h4><dl class="plan-fields"><dt>Before</dt><dd>${before.situation || '(empty)'}</dd>
      <dt>After</dt><dd>${plan.situation || '(empty)'}</dd></dl>` : html`<p class="note">Situation unchanged.</p>`}
  </details>`;
}

/** The newest snapshot recorded no later than the frame on screen: the list is in story order, so the first timed
 *  snapshot past the frame's time ends the search, while untimed successor openings are skipped rather than blocking
 *  later timed snapshots that predate the frame. */
export function snapshotAt(snapshots, wall, exclude = null) {
  if (typeof wall !== 'number') {
    for (let i = snapshots.length - 1; i >= 0; i -= 1) if (!exclude?.(snapshots[i])) return i;
    return -1;
  }
  let best = -1;
  for (let i = 0; i < snapshots.length; i += 1) {
    const plan = snapshots[i];
    if (exclude?.(plan)) continue;
    if (typeof plan.wall_time === 'number') {
      if (plan.wall_time > wall) break;
      best = i;
    } else if (plan.source === 'opening' || (plan.source === 'actor-opening' && (plan.actor_index ?? 0) <= 1)) {
      best = i;
    }
  }
  return best;
}

/** A snapshot's identity, stable when polling adds or omits other snapshots. */
const snapshotKey = item => [item.source, item.actor, item.actor_index, item.revision, item.commit?.revision, item.working_state_sha256].join('|');

/** How many of a snapshot's evaluated references hold each premise; source pins are provenance only. */
export function premiseCounts(plan) {
  const counts = {ok: 0, uncertain: 0, stale: 0};
  for (const item of plan?.items || []) for (const reference of item.refs) if (reference.premise in counts) counts[reference.premise] += 1;
  return counts;
}
const premiseText = counts => Object.entries(counts).filter(([, n]) => n).map(([premise, n]) => `${n} ${premise}`).join(' · ');

function PlanSnapshots({run, handoff, asOf = null, focus = null, view = null}) {
  const fetched = useView(view ? null : runPath(run, 'working-state'), store.summary?.live ? 5000 : 0);
  const {data, error} = view || fetched;
  // A manual choice holds only until the next explicit Continuity focus arrives.
  const [choice, setChoice] = useState(null);
  const pickedKey = choice && choice.nonce === (focus?.nonce ?? null) ? choice.key : null;
  if (!data) return html`<${Waiting} store=${store} what="plan snapshots" error=${error} />`;
  const snapshots = data.snapshots || [];
  const progression = snapshots.filter((plan, i) => plan.working_state_sha256 !== snapshots[i - 1]?.working_state_sha256);
  if (!snapshots.length && !focus) return html`<${Insufficient}>No verified plan snapshot is available.<//>`;
  const carried = handoff ? snapshots.findIndex(plan => plan.source === 'actor-final' && plan.sealed_at === 'handoff'
    && plan.actor === handoff.actor && plan.working_state_sha256 === handoff.working_state_sha256) : -1;
  // A commit opened from Continuity names its own plan, whatever frame the story placed it on; when its body is absent or
  // omitted, fall back to the nearest verified plan at the clicked commit's own time rather than an unrelated playhead.
  const focused = focus ? snapshots.findIndex(item => item.source === 'commit' && item.actor === focus.actor
    && item.commit?.revision === focus.revision && (!focus.sha || item.working_state_sha256 === focus.sha)) : -1;
  const isConflict = focus && focused < 0 && focus.sha
    ? item => item.source === 'commit' && item.actor === focus.actor
      && item.commit?.revision === focus.revision && item.working_state_sha256 !== focus.sha
    : null;
  const focusFallback = focus && focused < 0
    ? snapshotAt(snapshots, typeof focus.wall === 'number' ? focus.wall : asOf?.wall ?? null, isConflict)
    : null;
  // A frame earlier than every verified snapshot has no plan: -1 is kept, never clamped to the first snapshot.
  const aligned = asOf && typeof asOf.wall === 'number' ? snapshotAt(snapshots, asOf.wall) : null;
  const pickedIndex = pickedKey === null ? -1 : snapshots.findIndex(item => snapshotKey(item) === pickedKey);
  const index = pickedIndex >= 0 ? pickedIndex : focused >= 0 ? focused : focusFallback !== null ? focusFallback
    : carried >= 0 && !asOf ? carried : aligned ?? snapshots.length - 1;
  const plan = snapshots[index] || null;
  const later = plan && asOf && typeof asOf.wall === 'number' && typeof plan.wall_time === 'number' && plan.wall_time > asOf.wall;
  const newer = aligned !== null && pickedIndex < 0 && !focus && aligned < snapshots.length - 1 ? snapshots[aligned + 1] : null;
  const focusRow = focus ? (data.commits?.statuses || []).find(row => row.actor === focus.actor && row.revision === focus.revision
    && (!focus.sha || row.working_state_sha256 === focus.sha)) : null;
  const focusUnknown = !!(focus && focused < 0 && !focusRow && (data.commits?.statuses_omitted || 0) > 0);
  const frameLabel = asOf ? (asOf.seq !== null && asOf.seq !== undefined ? `the frame at step ${asOf.seq}` : 'the live capture') : '';
  const covered = new Set(snapshots.map(item => item.working_state_sha256));
  const withoutBytes = (data.commits?.statuses || []).filter(row => row.status !== 'verified' && !covered.has(row.working_state_sha256));
  const counts = premiseCounts(plan);
  return html`<section class="plan-reader s12" aria-label="Persisted plan snapshots">
    ${focus ? html`<p class="note" data-plan-focus>${focused >= 0 ? `Opened from the plan commit r${focus.revision} in Continuity.` : focusRow?.status === 'verified'
        ? `The verified plan commit r${focus.revision} body was omitted for response size${plan ? '; showing the nearest verified plan' : ''}.`
        : focusUnknown
        ? `The plan commit r${focus.revision} is outside the status window, so its verification status is unknown${plan ? '; showing the nearest verified plan' : ''}.`
        : `The plan commit r${focus.revision} has no verified bytes${plan ? '; showing the nearest verified plan' : ''}.`}
      <button type="button" class="btn" onClick=${() => { setChoice(null); set({planFocus: null}); }}>Follow the playhead</button></p>` : null}
    ${progression.length ? html`<p class="note" data-plan-progression>Persisted progression · ${progression.map(item => `r${item.revision}`).join(' → ')}</p>` : null}
    ${data.snapshots_omitted > 0 ? html`<p class="note" data-plan-snapshots-omitted>${plural(data.snapshots_omitted, 'older lifecycle plan snapshot')} omitted for response size.</p>` : null}
    ${data.intermediate_commits_without_bytes > 0 ? html`<p class="note" data-plan-gap>Mid-actor plan bytes are absent or failed verification for ${plural(data.intermediate_commits_without_bytes, 'commit')} (${withoutBytes.map(row => `r${row.revision} ${row.status}`).join(', ') || 'see the commit list'}). Those commits are not shown as snapshots.</p>` : null}
    ${data.commits?.omitted > 0 ? html`<p class="note" data-plan-omitted>${plural(data.commits.omitted, 'older verified commit')} had the body omitted for response size (the digests stay in the commit list); the newest ${data.commits.shown} are shown.</p>` : null}
    ${handoff?.working_state_sha256 && carried < 0 ? html`<p class="note">No verified snapshot matches this handoff digest.</p>` : null}
    ${plan && asOf && typeof asOf.wall === 'number' ? html`<p class="note num" data-plan-asof>${later
      ? `This plan was recorded at ${clockTime(plan.wall_time * 1000)}, after ${frameLabel} (${clockTime(asOf.wall * 1000)}).`
      : `Plan as of ${frameLabel} (${clockTime(asOf.wall * 1000)})${typeof plan.wall_time === 'number' ? ` · recorded ${clockTime(plan.wall_time * 1000)}` : ''}.`}
      ${newer ? ` A later ${planSource(newer).toLowerCase()} is not shown for this frame.` : ''}</p>` : null}
    ${plan ? null : html`<p class="note" data-plan-none>${focus
      ? (snapshots.length ? 'No other verified plan snapshot is available for this Continuity focus.' : 'No verified plan snapshot is available for this Continuity focus.')
      : `No verified plan snapshot at or before ${asOf ? frameLabel : 'this frame'}.`}${newer ? ` A later ${planSource(newer).toLowerCase()} is not shown for this frame.` : ''}</p>`}
    <label class="plan-select">Snapshot <select aria-label="Plan snapshot" value=${String(index)} onChange=${e => setChoice({key: snapshotKey(snapshots[Number(e.currentTarget.value)]), nonce: focus?.nonce ?? null})}>
      ${plan ? null : html`<option value="-1" disabled>${focus ? 'No snapshot for this focus' : 'No snapshot at this frame'}</option>`}
      ${snapshots.map((item, i) => html`<option key=${`${item.source}-${item.actor_index}-${item.revision}-${i}`} value=${String(i)}>${planLabel(item)}</option>`)}
    </select></label>
    ${plan ? html`<div class="plan-snapshot" data-plan-source=${plan.source}>
      <p class="note num" data-plan-counts>${planCountsText(plan)}</p>
      <p class="note wrapany">Verified SHA-256 <code data-plan-sha>${plan.working_state_sha256}</code></p>
      <p class="note" data-plan-premise-basis>${plan.premise_knowledge_version
        ? `Premises evaluated against knowledge ${plan.premise_knowledge_version}${premiseText(counts) ? ` · ${premiseText(counts)}` : ''}.`
        : 'Premises are not evaluated: the adopted knowledge is unavailable.'}</p>
      ${plan.aim != null ? html`<h3>Aim</h3><p class="plan-aim" data-plan-aim>${plan.aim}</p>` : null}
      <h3>Situation</h3><p class="plan-situation" data-plan-situation>${plan.situation || 'No situation recorded.'}</p>
      <dl class="plan-fields"><dt>Consecutive cuts with active item unchanged</dt>
        <dd data-plan-unchanged-cuts>${plan.active_unchanged_cuts}</dd></dl>
      <h3>Plan items</h3>
      ${plan.items.length ? html`<${PlanItems} items=${plan.items} />` : html`<p class="note" data-plan-empty>No plan items.</p>`}
      <h3>Recently closed</h3>
      ${plan.recent_closed.length ? html`<${RecentClosed} rows=${plan.recent_closed} />` : html`<p class="note">No recently closed items.</p>`}
      <${PlanDiff} key=${index} before=${snapshots[plan.diff_from_previous?.from_index]} plan=${plan} />
    </div>` : null}
  </section>`;
}

export function PlanReader({run, handoff, asOf = null, focus = null, view = null}) {
  return html`<${Disclosure} title="Inspect plan snapshots" open=${!!focus}>${() => html`
    <${PlanSnapshots} run=${run} handoff=${handoff} asOf=${asOf} focus=${focus} view=${view} />`}<//>`;
}

export function CommitHistory({run}) {
  const pageSize = 100;
  const [after, setAfter] = useState(0);
  const {data, error} = useView(runPath(run, `working-state/events?after=${after}&limit=${pageSize}`), store.summary?.live ? 5000 : 0);
  return html`<section class="plan-history s12" aria-label="Plan commits">
    ${!data ? html`<${Waiting} store=${store} what="plan commits" error=${error} />` : !data.items.length
      ? html`<p class="note">No plan commits recorded.</p>` : html`
      <div class="tall" role="region" aria-label="Recorded plan commits" tabindex="0">
        ${data.items.map(event => html`<details key=${`${event.actor}:${event.line}`} data-plan-event=${event.event} data-cause=${event.cause}>
          <summary>${workingStateLabel(event)} <span class="note">r${event.revision}</span></summary>
          <dl class="plan-fields">
            <dt>Actor</dt><dd>${event.actor}</dd><dt>Request ID</dt><dd>${event.request_id ?? 'Not recorded'}</dd>
            <dt>Revision</dt><dd>${event.revision}</dd><dt>Tool call</dt><dd>${event.tool_call_id ?? 'Not recorded'}</dd>
            <dt>State SHA-256</dt><dd><code>${event.working_state_sha256}</code></dd><dt>Commit SHA-256</dt><dd><code>${event.commit_sha256}</code></dd></dl>
        </details>`)}
      </div>
      ${after || data.next != null ? html`<div class="plan-pages">
        <button type="button" class="btn" disabled=${!after} onClick=${() => setAfter(Math.max(0, after - pageSize))}>Previous events</button>
        <span class="note">${after + 1}–${after + data.items.length} of ${data.total}</span>
        <button type="button" class="btn" disabled=${data.next == null} onClick=${() => setAfter(data.next)}>Next events</button>
      </div>` : null}`}
  </section>`;
}

/** Every handoff of the run: what carried over, the working state sealed by the actor, and how fast it resumed. */
export function Handoffs({run}) {
  const {data, error} = useView(runPath(run, 'handoffs'));
  const [sel, setSel] = useState(0);
  if (!data) return html`<${Panel} title="Handoffs" span="s12"><${Waiting} store=${store} what="handoffs" error=${error} /><//>`;
  const list = data.handoffs || [];
  const current = hasWorkingState(store.summary);
  if (!list.length) return html`<${Panel} title="Handoffs" span="s12"><${Insufficient}>No handoffs in this run.<//>
    ${current ? html`<${PlanReader} run=${run} key=${run} />` : null}<//>`;
  const h = list[Math.min(sel, list.length - 1)];
  return html`<${Panel} title=${`${list.length} handoff${list.length === 1 ? '' : 's'} in this run`} note="how much carried over and how fast the next actor resumed" span="s7">
      <${Table} columns=${[{title: 'At step', num: true, render: x => `#${x.seq}`}, {title: 'Actor', render: x => shortId(x.actor)}, {title: 'Decisions to resume', num: true, render: x => x.decisions_to_resume ?? '—'},
        {title: 'Carry ratio', num: true, render: x => (x.carry_ratio === null || x.carry_ratio === undefined ? '—' : pct(x.carry_ratio, 1))}, {title: 'Carry', num: true, render: x => bytes(x.carry_bytes)},
        {title: 'Working state', render: x => x.working_state_sha256 ? x.working_state_sha256.slice(0, 12) : '—'}]}
        rows=${list} onPick=${i => setSel(i)} selected=${sel} /><//>
    <${Panel} title=${`Handoff at step ${h.seq}`} span="s5" className="handoff-detail">
      ${h.working_state_sha256 ? html`<h3>Sealed working state <${Pv} source="recorded" detail="host trace" /></h3>
        <p class="mono wrapany" data-carried-working-state>${h.working_state_sha256}</p>` : null}
      ${current ? html`<${PlanReader} run=${run} handoff=${h} key=${`${run}/${h.index}`} />` : null}<//>`;
}

/* ---------------------------------------------------------------- configured curator sources */
const RESULT_STATUS = {available:'Recorded data available.', empty:'The source is readable and empty.', missing:'The configured file is missing.', unreadable:'The configured source cannot be read as a regular file.', too_large:'The source exceeds the 16 MiB input limit.', unsupported:'The source contains unsupported records.', malformed:'The source contains malformed records.'};

function ResultRows({data, after, pick, setPick, setAfter, detailAttribute}) {
  const selected = data.items.find(row => row.index === pick);
  useEffect(() => { if (selected) document.querySelector(`[${detailAttribute}]`)?.focus(); }, [pick, Boolean(selected)]);
  const value = (v, key) => v === null || v === undefined ? (selected?.omitted_characters?.[key] ? 'omitted' : 'null') : v;
  return html`<${Table} columns=${[{title:'Recorded order', render:r => r.index}, {title:'Operation', key:'operation'}, {title:'Status', key:'status'}, {title:'Operation ID', render:r => value(r.operation_id), wrap:true}]} rows=${data.items} selected=${data.items.findIndex(r => r.index === pick)} onPick=${(i, row) => setPick(row.index)} />
    <p><button type="button" disabled=${after === 0} onClick=${() => {setPick(null); setAfter(Math.max(0, after - 25));}}>Previous results</button> <button type="button" disabled=${data.next === null} onClick=${() => {setPick(null); setAfter(data.next);}}>Next results</button></p>
    ${selected ? html`<section data-curator-detail=${detailAttribute === 'data-curator-detail' ? '' : null} data-session-detail=${detailAttribute === 'data-session-detail' ? '' : null} tabIndex=${-1}><h3>Recorded result</h3><dl class="kv wide">${['operation_id','operation','status','base_version','restored_from','version','submission','session'].map(key => html`<dt>${key}</dt><dd class="mono wrapany">${value(selected[key], key)}</dd>`)}
      ${selected.from_drafts?.length ? html`<dt>From drafts</dt><dd class="mono wrapany">${selected.from_drafts.join(', ')}${selected.from_drafts_omitted ? ` · ${selected.from_drafts_omitted} more omitted` : ''}</dd>` : null}</dl><h4>Diagnostics</h4>${selected.diagnostics.length ? selected.diagnostics.map(d => html`<p class="wrapany">${d}</p>`) : html`<p>${selected.path_details_omitted ? 'No diagnostic text displayed; path-like details are withheld.' : 'None recorded.'}</p>`}<${Omissions} value=${selected} /></section>` : null}`;
}

function Metadata({title, data, labels}) {
  const display = (value, key) => {
    if (data?.omitted_characters?.[key]) return 'omitted (path-like or too long)';
    if (value === undefined || value === null) return 'unavailable';
    if (Array.isArray(value)) return value.length ? value.map(item => display(item, '')).join(', ') : 'none recorded';
    if (typeof value === 'object') {
      if ('items' in value) return `${value.items.length ? value.items.map(item => display(item, '')).join(', ') : 'none recorded'}${value.omitted ? `; ${value.omitted} more omitted` : ''}${value.values_omitted ? `; ${value.values_omitted} values omitted` : ''}`;
      const entries = Object.entries(value).filter(([name]) => name !== 'omitted_characters');
      return entries.length ? entries.map(([name, item]) => `${name}: ${value.omitted_characters?.[name] ? 'omitted' : display(item, name)}`).join(' · ') : 'full window';
    }
    return String(value);
  };
  return html`<h4>${title}</h4><dl class="kv wide">${labels.map(([key, label]) => html`<dt>${label}</dt><dd class="mono wrapany">${display(data?.[key], key)}</dd>`)}</dl><${Omissions} value=${data} />`;
}

/* ---------------------------------------------------------------- the curator runner's status
   What the curator has done since the version the player started with: the selected run's status file
   (curator-runner-status/3), read by the viewer at each request. Delivered versions are Memory's; the two
   are not merged. */
export const RUNNER_STATUS = {available:'read.', not_configured:'no curator runner status file is known for this run.',
  other_run:'belongs to another run: not used for this run.',
  missing:'missing: the runner has not written it, or no runner was started.', unreadable:'unreadable: it cannot be read as a regular file.',
  too_large:'unreadable: it exceeds the 16 MiB input limit.', empty:'unreadable: the file is empty.',
  malformed:'unreadable: it is not complete JSON (partly written); the next read tries again.',
  unsupported:`unreadable: it is not ${CURATOR_RUNNER_STATUS}.`};
export const RUNNER_STATES = {polling:'polling', 'in-session':'in a session', stopped:'stopped for the rest of the admission', ended:'ended'};

/* An absent or `unknown` value is unknown, never zero; a recorded null is none; a withheld string says so. */
export function known(obj, key, none = 'none') {
  if (obj === null) return none;
  if (!obj || obj === 'unknown') return 'unknown';
  if (obj.omitted_characters?.[key]) return 'withheld (path-like or too long)';
  const value = obj[key];
  return value === undefined || value === 'unknown' ? 'unknown' : value === null ? none : String(value);
}
/* A wall time in seconds; a number the browser cannot place as a date (non-finite, out of range) is unknown. */
function wallText(value) {
  if (value === null) return 'none';
  if (typeof value !== 'number' || !Number.isFinite(value)) return 'unknown';
  const date = new Date(value * 1000);
  return Number.isNaN(date.getTime()) ? 'unknown' : date.toISOString().replace('.000Z', 'Z');
}
/* One operation of the settled prefix, `{actor_id, op_seq, operation}`. */
function operationText(operation, none = 'none') {
  if (operation === null) return none;
  if (!operation || operation === 'unknown') return 'unknown';
  return `${known(operation, 'actor_id')} · operation ${known(operation, 'op_seq')} (${known(operation, 'operation')})`;
}
const versionNumber = value => (typeof value === 'number' ? `v${value}` : value === null || value === undefined ? 'none' : String(value));

/* The recorded end of the covered prefix and, after a restore, the restore the gate recorded. */
function prefixText(prefix) {
  if (!prefix || prefix === 'unknown') return 'unknown';
  const end = `${operationText(prefix.end, 'no operation covered yet')} of ${known(prefix, 'settled_through')} settled`;
  if (prefix.restore === 'unknown') return `${end} · whether a restore applies is unknown`;
  if (!prefix.restore) return end;
  return `${end} · restore ${known(prefix.restore, 'seq')} to ${versionNumber(prefix.restore.target_version)} at ${wallText(prefix.restore.wall)}`;
}

function drainText(drain) {
  if (drain === null) return 'none requested';
  if (!drain || drain === 'unknown') return 'unknown';
  return `${known(drain, 'state')} · target ${known(drain, 'target_settled_through')} settled · ${known(drain, 'confirmed_covered_ops')} confirmed covered of ${known(drain, 'examined_ops')} examined`;
}

function RunnerSignals({status}) {
  const hygiene = status.hygiene, breaker = status.rate_breaker;
  return html`<dt>Rate breaker</dt><dd>${known(breaker, 'state')} · ${known(breaker, 'failures')} failures</dd>
    <dt>Hygiene</dt><dd>${known(hygiene, 'state')} · ${known(hygiene, 'pending_count')} windows pending</dd>
    <dt>Drain</dt><dd class="wrapany">${drainText(status.drain)}</dd>`;
}

/** The status highlights in the card, and the full status below the snapshot timings. */
export function RunnerDetail({data, error, compact = false}) {
  const s = data?.status;
  if (compact) return s ? html`<${RunnerSignals} status=${s} />` : null;
  return html`<div class="runner-detail">
    <p class="note">What the curator has done during this run. Read from the curator runner's status file at each request, without a lock; nothing is sent to the curator. Every figure is a count of operations as of the runner's last successful read; operations settled after it are unknown.</p>
    ${!data ? html`<${Waiting} store=${store} what="the curator runner status" error=${error} />` : html`<p data-runner-status>Status file: ${RUNNER_STATUS[data.source_status] || 'state unknown.'}</p>
      ${s ? html`<dl class="kv wide" data-runner-facts>
        <dt>Runner</dt><dd>${RUNNER_STATES[s.state] || 'unknown'}</dd>
        <dt>Covered prefix ends at</dt><dd class="wrapany">${prefixText(s.covered_prefix)}</dd>
        <dt>Examined operations</dt><dd>${known(s, 'examined_ops')}</dd>
        <dt>Unconfirmed operations</dt><dd>${known(s, 'unconfirmed_ops')}</dd>
        <dt>Unexamined operations</dt><dd>${known(s, 'unexamined_ops')}</dd>
        <dt>Latest version</dt><dd>${s.latest_version === 'unknown' ? 'unknown' : versionNumber(s.latest_version)} · ${known(s, 'publication_count')} publications</dd>
        <dt>Baseline published</dt><dd>${s.baseline_published === true ? 'yes' : s.baseline_published === false ? 'no' : 'unknown'}</dd>
        <${RunnerSignals} status=${s} />
        <dt>Status written</dt><dd>${wallText(s.updated_wall)} · read by the viewer ${wallText(data.read_wall)}</dd></dl>
      <${Omissions} value=${s} />` : null}`}</div>`;
}

export function EditorialSummary({resolutions, delayed}) {
  return html`<section><h3>Hint resolutions</h3>
    ${resolutions?.source_status === 'available' ? html`
      <p>${Object.entries(resolutions.counts).map(([status, n]) => `${n} ${status}`).join(' · ')}</p>
      ${resolutions.items.map(row => html`<p class="wrapany" key=${row.hint_id}>${row.hint_id} · ${resolutionText(row)}</p>`)}
      ${resolutions.omitted ? html`<p class="note">${resolutions.omitted} rows omitted.</p>` : null}`
      : html`<p>No hint resolution record available.</p>`}
    <h3>Delayed outcomes</h3>
    ${delayed ? html`<p>${delayed.open_count} open · ${delayed.resolved_count} resolved ·
      ${delayed.dismissed_count} dismissed · ${delayed.expired_count} expired ·
      ${delayed.seeded_in_session} seeded and ${delayed.resolved_in_session} resolved in this session</p>`
      : html`<p>No delayed outcome summary available.</p>`}</section>`;
}

export function resolutionText(row) {
  return [row.outcome, row.publication_version, ...row.fact_ids].filter(Boolean).join(' · ');
}

function CuratorSession() {
  const [sourceAfter, setSourceAfter] = useState(0);
  const sources = useFrame(`curator-sources/session-sources?limit=500&after=${sourceAfter}`, 5000);
  const [source, setSource] = useState('');
  const [after, setAfter] = useState(0);
  const [snapshot, setSnapshot] = useState(null);
  const [pick, setPick] = useState(null);
  const [refresh, setRefresh] = useState(0);
  const path = source ? `curator-sources/session?source=${encodeURIComponent(source)}&after=${after}&limit=25${snapshot ? `&snapshot=${snapshot}` : ''}` : null;
  const result = useFrame(path, 5000, refresh);
  const data = result.error ? null : result.data;
  useEffect(() => { if (data?.snapshot && !snapshot) setSnapshot(data.snapshot.sha256); }, [data, snapshot]);
  const reset = () => { setAfter(0); setSnapshot(null); setPick(null); setRefresh(n => n + 1); };
  return html`<${Panel} title="Recorded curator session" span="s12" className="curator-source-view">
    <p class="note">Operator-supplied aliases identify configured receipts, not a verified fork or association with a run or result journal. These are historical records, not live custody. Wall time is not game time; the USD cap is a limit, not measured spend.</p>
    ${!sources.data ? html`<${Waiting} store=${store} what="session sources" error=${sources.error} />` : !sources.data.items.length ? html`<p>No curator session sources configured.</p>` : html`<label>Session receipt <select data-session-source value=${source} onChange=${e => {setSource(e.target.value); reset();}}><option value="">Choose a source</option>${sources.data.items.map(item => html`<option value=${item.label}>${item.label}</option>`)}</select></label>${sourceAfter || sources.data.next !== null ? html`<p><button type="button" disabled=${sourceAfter === 0} onClick=${() => {setSourceAfter(Math.max(0, sourceAfter - 500)); setSource(''); reset();}}>Previous sources</button> <button type="button" disabled=${sources.data.next === null} onClick=${() => {setSourceAfter(sources.data.next); setSource(''); reset();}}>Next sources</button></p>` : null}`}
    ${source && result.error ? html`<p role="alert">${result.error.message === 'source_changed' ? 'Source changed; refresh for a fresh snapshot.' : result.error.message}</p><button type="button" onClick=${() => {reset(); document.querySelector('[data-session-source]')?.focus();}}>Refresh session</button>` : null}
    ${source && !data && !result.error ? html`<${Waiting} store=${store} what="session receipt" />` : null}
    ${data ? html`<p data-session-status>Source ${data.source}: ${RESULT_STATUS[data.source_status] || 'Source state unavailable.'}</p>${data.snapshot ? html`<p class="mono wrapany">Snapshot SHA-256: ${data.snapshot.sha256} · ${data.snapshot.bytes} bytes</p>` : null}
      ${data.header ? html`<h3>Recorded session metadata</h3>
      <${Metadata} title="Identity" data=${data.header} labels=${[['id','Session ID'], ['published_after','Published after']]} />
      <${Metadata} title="Recorded inputs" data=${data.header.inputs} labels=${[['session_kind','Session kind'],['trace_sessions','Trace sessions'],['window','Window'],['coverage','Coverage'],['window_frames','Frame count'],['drafts','Input draft IDs']]} />
      <${Metadata} title="Pinned versions and digests" data=${data.header.pinned} labels=${[['knowledge_version','Knowledge version'],['trace_manifest_sha256','Trace digest'],['brief_sha256','Brief digest'],['grooming_sha256','Grooming digest']]} />
      <${Metadata} title="Configured limits" data=${data.header.budgets} labels=${[['wall_seconds','Wall seconds'],['memory_bytes','Memory bytes'],['disk_bytes','Disk bytes'],['cap_usd','USD cap']]} />
      <${Metadata} title="Terminal lifecycle" data=${data.header.lifecycle} labels=${[['state','State'],['started_wall','Started wall timestamp'],['ended_wall','Ended wall timestamp'],['stopped','Stop reason'],['returncode','Return code'],['survivor_count','Survivor count'],['errors','Errors'],['refused','Refusals']]} />
      <${Metadata} title="Recorded resources" data=${data.header.resources} labels=${[['seconds','Resource seconds'],['peak_memory_bytes','Peak memory bytes'],['peak_disk_bytes','Peak disk bytes']]} />
      <${EditorialSummary} resolutions=${data.header.hint_resolutions} delayed=${data.header.delayed_outcomes} />
      <h3>Historical draft collection events</h3>${data.drafts === null ? html`<p>No collection report recorded.</p>` : html`<${Metadata} title="Collection report" data=${data.drafts} labels=${[['created','Created'],['renewed','Renewed'],['aged','Aged'],['stale','Stale'],['abandoned','Abandoned'],['refused','Refused']]} />`}<p class="note">Collection events are not current draft states or a complete promotion history.</p>
      <h3>Recorded gate results</h3>${data.total === 0 ? html`<p>No results recorded; this does not establish publications or acceptance.</p>` : html`<${ResultRows} data=${data} after=${after} pick=${pick} setPick=${setPick} setAfter=${setAfter} detailAttribute="data-session-detail" />`}` : null}` : null}<//>`;
}

const DRAFT_STATUS = {available: 'Draft manifests available.', empty: 'The source is readable and contains no draft manifests.',
  missing: 'The configured directory is missing.', unreadable: 'The directory or a draft manifest cannot be read safely.',
  too_large: 'A manifest exceeds the 16 MiB input limit.', malformed: 'The source contains malformed manifests.', unsupported: 'The source contains unsupported draft manifests.'};
const DRAFT_COLUMNS = [{title: 'Draft ID', key: 'id', wrap: true}, {title: 'Bucket', render: row => row.bucket === 'active' ? 'Active' : 'Archived'},
  {title: 'State', key: 'state'}, {title: 'Untouched sessions', key: 'untouched_sessions', num: true}];

function CuratorDrafts() {
  const [sourceAfter, setSourceAfter] = useState(0);
  const sources = useFrame(`curator-sources/draft-sources?limit=500&after=${sourceAfter}`, 0);
  const [source, setSource] = useState('');
  const [after, setAfter] = useState(0);
  const [snapshot, setSnapshot] = useState(null);
  const [pick, setPick] = useState(null);
  const [refresh, setRefresh] = useState(0);
  const path = source ? `curator-sources/drafts?source=${encodeURIComponent(source)}&after=${after}&limit=25${snapshot ? `&snapshot=${snapshot}` : ''}` : null;
  const result = useFrame(path, 5000, refresh);
  const data = result.error ? null : result.data;
  const selected = data?.items[pick];
  useEffect(() => { if (data?.snapshot && !snapshot) setSnapshot(data.snapshot.sha256); }, [data, snapshot]);
  useEffect(() => { if (selected) document.querySelector('[data-curator-draft-detail]')?.focus(); }, [pick, Boolean(selected)]);
  const reset = () => { setAfter(0); setSnapshot(null); setPick(null); setRefresh(n => n + 1); };
  const sourcePage = index => { setSourceAfter(index); setSource(''); reset(); };
  const manifestPage = index => {
    setSnapshot(data.snapshot.sha256);
    setAfter(index);
    setPick(null);
    document.querySelector('[data-curator-draft-source]')?.focus();
  };
  return html`<${Panel} title="Curator drafts" span="s12" className="curator-source-view">
    ${!sources.data ? html`<${Waiting} store=${store} what="draft sources" error=${sources.error} />` : html`
      <label>Draft source <select data-curator-draft-source value=${source} onChange=${e => {setSource(e.target.value); reset();}}><option value="">Choose a source</option>${sources.data.items.map(item => html`<option value=${item.label}>${item.label}</option>`)}</select></label>
      ${sourceAfter || sources.data.next !== null ? html`<p><button type="button" disabled=${sourceAfter === 0} onClick=${() => sourcePage(Math.max(0, sourceAfter - 500))}>Previous sources</button> <button type="button" disabled=${sources.data.next === null} onClick=${() => sourcePage(sources.data.next)}>Next sources</button></p>` : null}`}
    ${source && result.error ? html`<p role="alert" data-curator-draft-error>${result.error.message === 'source_changed' ? 'Source changed; refresh to restart paging.' : result.error.message}</p>` : null}
    ${source ? html`<button type="button" onClick=${() => {reset(); document.querySelector('[data-curator-draft-source]')?.focus();}}>Refresh drafts</button>` : null}
    ${source && !data && !result.error ? html`<${Waiting} store=${store} what="curator drafts" />` : null}
    ${data ? html`<p data-curator-draft-status role="status">Source ${data.source}: ${DRAFT_STATUS[data.source_status] || 'Source state unavailable.'}</p>
      ${data.snapshot ? html`<p class="mono wrapany">Snapshot SHA-256: ${data.snapshot.sha256} · ${data.snapshot.bytes} manifest bytes</p>` : null}
      ${data.source_status === 'available' ? html`<${Table} columns=${DRAFT_COLUMNS} rows=${data.items} selected=${pick} onPick=${setPick} />
        <p><button type="button" disabled=${after === 0} onClick=${() => manifestPage(Math.max(0, after - 25))}>Previous drafts</button> <button type="button" disabled=${data.next === null} onClick=${() => manifestPage(data.next)}>Next drafts</button></p>
        ${selected ? html`<section data-curator-draft-detail tabIndex=${-1}><h3 class="wrapany">${selected.id}</h3><${Metadata} title="Draft manifest" data=${selected}
          labels=${[['created_by_session','Created by session'], ['last_touched_session','Last touched by session'], ['promoted_by_session','Promoted by session'], ['sessions','Recorded sessions'], ['max_bytes','Byte limit'], ['retention_policy','Retention policy']]} /></section>` : null}` : null}` : null}<//>`;
}

/* Recorded results belong to an operator-selected source, independent of any run. */
function Curator() {
  const [sourceAfter, setSourceAfter] = useState(0);
  const sources = useFrame(`curator-sources/result-sources?limit=500&after=${sourceAfter}`, 5000);
  const [source, setSource] = useState('');
  const [after, setAfter] = useState(0);
  const [snapshot, setSnapshot] = useState(null);
  const [pick, setPick] = useState(null);
  const [refresh, setRefresh] = useState(0);
  const path = source ? `curator-sources/results?source=${encodeURIComponent(source)}&after=${after}&limit=25${snapshot ? `&snapshot=${snapshot}` : ''}` : null;
  const result = useFrame(path, 5000, refresh);
  const data = result.error ? null : result.data;
  useEffect(() => { if (data && data.snapshot && !snapshot) setSnapshot(data.snapshot.sha256); }, [data, snapshot]);
  const reset = () => { setAfter(0); setSnapshot(null); setPick(null); setRefresh(n => n + 1); };
  const sourcePage = index => { setSourceAfter(index); setSource(''); reset(); };
  const messages = {available:'Recorded results available.', empty:'The source is readable and contains no results.', missing:'The configured result file is missing.', unreadable:'The configured source cannot be read as a regular file.', too_large:'The result source exceeds the 16 MiB input limit.', unsupported:'The source contains unsupported or mixed result records.', malformed:'The source contains malformed or incomplete records.'};
  return html`<${Panel} title="Curator results" span="s12" className="curator-source-view">
    <p class="note">Recorded publication reports in journal order. A source label does not establish a run association or the repository's current head.</p>
    ${!sources.data ? html`<${Waiting} store=${store} what="curator sources" error=${sources.error} />` : !sources.data.items.length ? html`<p>No curator result sources configured.</p>` : html`<label>Result source <select data-curator-source value=${source} onChange=${e => {setSource(e.target.value); reset();}}><option value="">Choose a source</option>${sources.data.items.map(item => html`<option value=${item.label}>${item.label}</option>`)}</select></label>${sourceAfter || sources.data.next !== null ? html`<p><button type="button" disabled=${sourceAfter === 0} onClick=${() => sourcePage(Math.max(0, sourceAfter - 500))}>Previous sources</button> <button type="button" disabled=${sources.data.next === null} onClick=${() => sourcePage(sources.data.next)}>Next sources</button></p>` : null}`}
    ${source && result.error ? html`<p role="alert" data-curator-error>${result.error.message === 'source_changed' ? 'Source changed; refresh to restart paging.' : result.error.message}</p><button type="button" onClick=${() => {reset(); document.querySelector('[data-curator-source]')?.focus();}}>Refresh results</button>` : null}
    ${source && !data && !result.error ? html`<${Waiting} store=${store} what="curator results" />` : null}
    ${data ? html`<p data-curator-status>Source ${data.source}: ${messages[data.source_status] || 'Source state unavailable.'}</p>${data.snapshot ? html`<p class="mono wrapany">Snapshot SHA-256: ${data.snapshot.sha256} · ${data.snapshot.bytes} bytes</p>` : null}
      ${data.source_status === 'available' ? html`<${ResultRows} data=${data} after=${after} pick=${pick} setPick=${setPick} setAfter=${setAfter} detailAttribute="data-curator-detail" />` : null}` : null}
    <p class="note">These are publication reports only: no submission text, draft contents or current draft states are read.</p><//>`;
}

/* ---------------------------------------------------------------- actor: the forgetting episodes */
const REASONS = {frame_evicted: 'Frame pixels were evicted',no_frame: 'no frame: stated in the actor\'s own text', run_not_in_catalog: 'its run is not in this viewer\'s catalog',
  unknown_frame: 'the run has no such frame', frame_unavailable: 'the frame file is missing', frame_digest_mismatch: 'the frame file fails its SHA-256 check',
  run_directory_unavailable: 'the run directory is not available', record_unavailable: 'the run\'s evaluation store cannot be read',
  ambiguous_run: 'two catalog runs share this run name; open it from the run list'};
const ANCHORS = [['observed', 'Observed'], ['needed', 'Needed'], ['acted_without', 'Acted without']];

/* One anchor opens at a time; navigating away or opening another cancels the pending one. */
let pending = null;

/** Select the run, wait for its steps to load, put the shared playhead on the step and open Watch there. */
export function openAnchor(anchor, setBusy, setFailed) {
  if (pending) pending.cancel();
  const from = location.hash;
  setBusy(anchor.source_id);
  setFailed(null);
  const session = (anchor.session && sessionOf(anchor.session)) || sessionOf(anchor.run);
  if (session === null) { setBusy(null); setFailed(anchor.source_id); return; }
  selectRun(session);
  const end = Date.now() + 90000;
  let asked = false;
  const timer = setInterval(() => {
    if (location.hash !== from) return finish();
    const step = store.runId === session ? store.steps.find(s => s.source_id === anchor.source_id) : null;
    if (!step && !asked && store.runId === session && store.steps.length) {
      // The page holds a window of the run; a frame outside it is found by its source, with the page around its step.
      asked = true;
      void stepOfSource(anchor.source_id).catch(() => {});
    }
    if (step) {
      finish();
      setCursorSeq(step.seq);
      location.hash = '#watch';
    } else if (Date.now() > end) {
      finish();
      setFailed(anchor.source_id);
    }
  }, 250);
  const finish = () => { clearInterval(timer); setBusy(null); if (pending && pending.timer === timer) pending = null; };
  pending = {timer, cancel: finish};
}

function Anchor({name, anchor, busy, setBusy, failed, setFailed}) {
  if (!anchor) return html`<div class="anchor"><b>${name}</b><span class="note">not recorded for this episode</span></div>`;
  const where = `${anchor.run || 'Unknown run'} · ${anchor.actor}`;
  return html`<div class="anchor" data-anchor=${name.toLowerCase()}><b>${name}</b><span class="mono wrapany">${where}</span>
    ${anchor.available ? html`<span class="acts">
        <button type="button" class="btn" disabled=${busy !== null} onClick=${() => openAnchor(anchor, setBusy, setFailed)}>${busy === anchor.source_id ? 'Opening…' : 'Open in Watch'}</button>
        <a href=${framePath(anchor.run, anchor.source_id)} target="_blank" rel="noopener">Original frame</a>
        <span class="note mono wrapany">${anchor.source_id}</span>
        ${failed === anchor.source_id ? html`<span class="state watch">the run's steps did not load in time; try again or open the original frame</span>` : null}</span>`
      : html`<span class="acts"><span class="state watch">frame unavailable</span><span class="note">${REASONS[anchor.reason] || label(anchor.reason || 'unknown')}</span></span>`}
    ${anchor.text ? html`<span class="note">${anchor.text}</span>` : null}</div>`;
}

function Episode({episode}) {
  const [busy, setBusy] = useState(null);
  const [failed, setFailed] = useState(null);
  return html`<${Panel} title=${episode.title} note=${`fact ${episode.fact}`} span="s6">
    <dl class="kv"><dt>Lost at</dt><dd>${episode.lost_at}</dd>
      <dt>Failing probe boundary</dt><dd>${episode.probe.boundary}</dd>
      <dt>Annotation layer</dt><dd>${episode.probe.annotation} <${Pv} source="human" /></dd></dl>
    <div class="anchors">${ANCHORS.map(([key, name]) => html`<${Anchor} name=${name} anchor=${episode[key]} busy=${busy} setBusy=${setBusy} failed=${failed} setFailed=${setFailed} />`)}</div><//>`;
}

function Omissions({value}) {
  const found = [];
  function visit(node, path = []) {
    if (!node || typeof node !== 'object') return;
    for (const [key, item] of Object.entries(node)) {
      const name = [...path, label(key)];
      const subject = label(key.replace(/_omitted$/, ''));
      if (key.endsWith('_omitted') && item) found.push(`${item} ${subject} not shown${path.length ? ` (${path.join(' · ')})` : ''}`);
      else if ((key === 'omitted_characters' || key === 'order_omitted_characters') && item) {
        for (const [field, n] of Object.entries(item)) found.push(`${plural(n, 'character')} omitted from ${label(field)}`);
      }
      else if (Array.isArray(item)) item.forEach((child, i) => visit(child, [...name, i + 1]));
      else if (item && typeof item === 'object') visit(item, name);
    }
  }
  visit(value);
  return found.length ? html`<p class="note wrapany">${found.join(' · ')}.</p>` : null;
}

export function PrintedCounts({counts}) {
  if (!counts) return null;
  const labels = {world:'World rows', world_compact:'Compact world rows', leads:'Leads', index:'Index entries',
    article_fact_ids:'Article facts', read_ids_world:'World read pointers', read_ids_tactical:'Tactical read pointers',
    handbook:'Handbook hubs', stale_premises:'Stale premises', stale_dependents:'Stale dependents'};
  return html`<span class="chips" data-printed-counts>${Object.entries(labels).map(([key, title]) =>
    html`<span key=${key} class="tag quiet" data-printed=${key} data-count=${counts[key]}>${title} ${counts[key]}</span>`)}</span>`;
}

export function BriefingText({delivery}) {
  const meta = v => {
    const parts = [];
    if (v.kind) parts.push(v.kind);
    if (v.fact_ids?.length) {
      parts.push(`fact_ids: ${v.fact_ids.join(', ')}${v.fact_ids_omitted ? ` (+${v.fact_ids_omitted} omitted)` : ''}`);
    } else if (v.fact_ids_omitted) {
      parts.push(`${v.fact_ids_omitted} fact_ids omitted`);
    }
    return parts.length ? ` (${parts.join(' · ')})` : '';
  };
  return html`<${PrintedCounts} counts=${delivery.printed_counts} />
    ${['leads', 'index'].flatMap(section => (delivery[section] || []).map(v => {
      const key = section === 'leads' ? 'lead' : 'index';
      const prefix = delivery.outcome === 'undelivered' ? 'Attempted' : 'Delivered';
      return html`<p class="wrapany" data-briefing-row="" data-briefing-section=${section} data-briefing-id=${v.id ?? ''}
        data-briefing-kind=${v.kind ?? ''} data-briefing-fact-ids=${JSON.stringify(v.fact_ids || [])}>${prefix} ${key}: ${v.title || v.id}${meta(v)}${v[key] ? `: ${v[key]}` : ''}</p>`;
    }))}`;
}

function SourceAnchors({anchors, clocks, depiction}) {
  return (anchors || []).map(anchor => html`<p class="note wrapany">${anchor.source_id === depiction ? 'Depiction' : 'Source'} ${anchor.source_id}${clocks?.[anchor.source_id] ? ` · ${clocks[anchor.source_id]}` : ''}: ${anchor.available
    ? html`<a href=${framePath(anchor.run, anchor.source_id)} target="_blank" rel="noopener">Original frame (${anchor.run})</a>`
    : `unavailable (${anchor.reason || 'unknown'})`}</p>`);
}

export function clockText(position) {
  const prior = position?.prior_clock;
  if (position?.clock_label) return ` · ${position.clock_label}`;
  return prior ? ` · ${prior.label} (${prior.step_offset} ${prior.step_offset === 1 ? 'step' : 'steps'} earlier)` : '';
}

export function conditionText(when) {
  return typeof when === 'string' ? when : '';
}

export const replacementText = row => `${label(row.reason || 'replaced')}${row.premise ? ` · premise ${row.premise}` : ''}`;

export function Replacements({history, id}) {
  const rows = Object.entries(history?.replaced || {}).filter(([, row]) => row.by.includes(id));
  return rows.length ? html`<p class="note wrapany">Replaces ${rows.map(([from, row]) => `${from} (${replacementText(row)})`).join(', ')}</p>` : null;
}

function RecordedMarker({value}) {
  if (!value) return 'unavailable';
  return html`<span>session ${value.session ?? 'unavailable'} · actor ${value.actor ?? 'unavailable'} · step ${value.step ?? value.last_step ?? 'unavailable'}${value.order?.length ? ` · order ${value.order.join(', ')}` : ''}${clockText(value)}</span>`;
}

function RecordedOutcome({value}) {
  if (!value) return 'Unavailable';
  const hours = typeof value.hours === 'number' ? `${value.hours.toFixed(2)} h` : 'unavailable';
  const death = value.died === true ? 'yes' : value.died === false ? 'no' : 'unavailable';
  return html`<span>Elapsed game time: ${hours} · death reading: ${death} · ending: ${label(value.outcome || 'unavailable')} · censor reason: ${label(value.censor_reason || 'unavailable')} · infrastructure loss: ${value.lost === true ? 'yes' : value.lost === false ? 'no' : 'unavailable'}</span>`;
}

// Fields recorded on the delivered entry.
function EntryState({item, choose}) {
  const link = (l, end) => (typeof l === 'string' ? l : `${l.rel} ${l[end]}`);
  const flags = ['needs_review', 'unverified_branch'].filter(name => item[name]);
  return html`<p class="wrapany" data-entry-state>Kind: ${label(item.statement_kind || item.kind)} · scope: ${item.scope || 'unrecorded'}${Object.entries(item.scope_axes || {}).map(([k, v]) => ` (${k}: ${v})`).join('')} · state: ${item.lifecycle_state || 'unrecorded'}${flags.length ? ` · ${flags.map(label).join(', ')}` : ''} · tags: ${(item.tags || []).join(', ') || 'none'}</p>
    <${FactDetails} item=${item} choose=${choose} showDepiction=${!item.anchors?.some(anchor => anchor.source_id === item.depiction_source_id)} />
    <p class="wrapany">Links: ${(item.links || []).map(l => link(l, 'target')).join(', ') || 'none'}${(item.backlinks || []).length ? ` · linked from: ${item.backlinks.map(l => link(l, 'source')).join(', ')}` : ''} · cited frames: ${(item.citation_source_ids || []).join(', ') || 'none recorded'}</p>`;
}

function FactDetails({item, choose, showDepiction = false}) {
  const when = conditionText(item.when);
  return html`${item.state_key ? html`<p class="note wrapany">State key: ${item.state_key}</p>` : null}
    ${item.anchor ? html`<p class="note wrapany">Anchor: <button type="button" onClick=${() => choose(item.anchor)}>${item.anchor_display || item.anchor}</button></p>` : null}
    ${when ? html`<p class="note wrapany">When: ${when}</p>` : null}
    ${showDepiction && item.depiction_source_id ? html`<p class="note wrapany">Depiction: ${item.depiction_source_id}</p>` : null}`;
}

function EntryButtons({ids, choose}) {
  return ids.length ? ids.map(id => html`<button type="button" class="wrapany" onClick=${() => choose(id)}>${id}</button>`) : 'none recorded';
}

function QueryHits({hits, choose}) {
  return html`<ul class="query-hits">${hits.map(h => {
    const metadata = [h.kind, h.title || h.subject, label(h.statement_kind || ''), h.via, ...(h.status || []).map(label)].filter(Boolean);
    return html`<li class="wrapany">${h.id ? html`<button type="button" class="wrapany" onClick=${() => choose(h.id)}>${h.id}</button>` : 'ID unavailable'}
      ${metadata.length ? ` · ${metadata.join(' · ')}` : ''}${h.snippet ? html`<p>${h.snippet}</p>` : null}
      <${FactDetails} item=${h} choose=${choose} showDepiction=${true} />
      ${h.cited_by_articles?.length ? html`<p>Cited by <${EntryButtons} ids=${h.cited_by_articles} choose=${choose} /></p>` : null}</li>`;
  })}</ul>`;
}

/** A `player_source` call names the real frame and the alias the player saw; the alias is never a link. */
function SourceRead({call}) {
  if (call.tool !== 'player_source') return null;
  return html`<p class="wrapany" data-source-read>Source re-read: ${call.source_id || 'frame unavailable'} · <span class="tag alias">${sourceReadText(call)}</span>
    ${typeof call.non_clickable === 'boolean' ? html` <span class="tag quiet">${call.non_clickable ? 'non-clickable' : 'clickable'}</span>` : null}</p>`;
}

export function RecordedKnowledge() {
  const {runId} = useStore();
  const [actor, setActor] = useState('');
  const [request, setRequest] = useState('');
  const [after, setAfter] = useState(0);
  const [entry, setEntry] = useState('');
  const [focusEntry, setFocusEntry] = useState(false);
  useEffect(() => { setActor(''); setRequest(''); setAfter(0); setEntry(''); }, [runId]);
  const path = runId ? runPath(runId, `knowledge?actor=${encodeURIComponent(actor)}&request=${encodeURIComponent(request)}&entry=${encodeURIComponent(entry)}&after=${after}&limit=25`) : null;
  const {data, error} = useView(path);
  const choose = id => {setEntry(id); setAfter(0); setFocusEntry(!!id);};
  const resolutions = new Map((data?.hint_resolutions || []).map(row => [row.hint_id, row]));
  useEffect(() => {
    if (focusEntry && data && data.snapshot && data.snapshot.entry_id === entry) {
      const target = document.querySelector('[data-reader-entry] > summary') || document.querySelector('[data-reader-snapshot]');
      if (target) target.focus();
      setFocusEntry(false);
    }
  }, [focusEntry, data, entry]);
  if (!runId) return html`<${Panel} title="Recorded knowledge" span="s12"><${Insufficient}>Select a run to inspect its records.<//><//>`;
  if (!data) return html`<${Panel} title="Recorded knowledge" span="s12"><${Waiting} store=${store} what="recorded knowledge" error=${error} /><//>`;
  return html`<${Panel} title="Recorded knowledge and public reports" note="Recorded data · reports are unverified" span="s12" className="knowledge-reader">
    <p class="note">Selection, delivery, explicit reads, public reports and game effects are separate records. An absent ID or link is unavailable; it does not establish attention, use or withholding.</p>
    <label>Actor <select data-reader-actor value=${actor} onChange=${e => {setActor(e.target.value); setRequest(''); setEntry(''); setAfter(0);}}><option value="">Choose an actor</option>${data.actors.map(a => html`<option value=${a}>${a}</option>`)}</select></label>
    ${actor ? html`<label> Request <select data-reader-request value=${request} onChange=${e => {setRequest(e.target.value); setAfter(0);}}><option value="">All recorded requests</option>${(data.requests || []).map(r => html`<option value=${r}>${r}</option>`)}</select></label>` : null}
    <${Omissions} value=${{actors_omitted:data.actors_omitted,requests_omitted:data.requests_omitted}} />
    ${actor ? html`<p class="note">Context: ${data.context ? (data.context.exact ? 'recorded manifest' : 'reconstructed or unavailable') : 'select a request'}.</p>
      <h3>Selection and delivery</h3>${data.events.length ? data.events.map(e => html`<details data-reader-event-line=${e.line}
        data-reader-event-type=${e.type} data-reader-event-kind=${e.kind || ''}><summary>${e.type} · ${e.kind || 'unknown'} · ${e.status || e.outcome || 'recorded'} · line ${e.line}</summary>
        <p class="wrapany">Request: ${e.request_id || 'unavailable'} · receiving request: ${e.receiving_player_request_id || 'unavailable'} · version: ${e.version || 'unavailable'}</p>
        ${e.kind === 'update' ? html`<p class="wrapany">Newer version during play · previous version: ${e.previous_version || 'none'} · coverage: <${RecordedMarker} value=${e.coverage} />${e.reason ? ` · reason: ${e.reason}` : ''}</p>` : null}
        ${e.delivery_text_unavailable ? html`<p>Delivered text unavailable.</p>` : null}
        <${BriefingText} delivery=${e} />
        ${(e.added || []).map(v => html`<p class="wrapany">Added: ${v.title || v.id}: ${v.lead}</p>`)}${(e.updated || []).map(v => html`<p class="wrapany">Updated: ${v.title || v.id}: ${v.lead}</p>`)}${(e.removed || []).map(v => html`<p class="wrapany">Removed: ${v.title || v.id}</p>`)}
        <p>Articles: <${EntryButtons} ids=${e.article_ids} choose=${choose} /><br />Facts: <${EntryButtons} ids=${e.fact_ids} choose=${choose} /><br />Index: <${EntryButtons} ids=${e.index_ids} choose=${choose} /></p><${Omissions} value=${e} /></details>`) : html`<p>No matching selection or delivery recorded.</p>`}<${Omissions} value=${{events_omitted:data.events_omitted}} />
      <h3 data-reader-snapshot tabIndex="-1">Frozen delivered snapshot</h3>${entry ? html`<p class="wrapany">Entry ${entry} <button type="button" onClick=${() => choose('')}>Show all entries</button></p>` : null}${data.snapshot ? html`<p class="wrapany">Digest verified · version: ${data.snapshot.version || 'unavailable'} · coverage: <${RecordedMarker} value=${data.snapshot.coverage} /> · ${data.snapshot.total} entries. Citation source and absolute age are unavailable unless recorded.</p>
        <${Omissions} value=${{coverage:data.snapshot.coverage,omitted_characters:data.snapshot.omitted_characters}} />
        ${entry && !data.snapshot.items.length ? html`<p>Entry unavailable in this snapshot.</p>` : null}${data.snapshot.items.map(item => html`<details data-reader-entry open=${!!entry}><summary class="wrapany">${item.kind}: ${item.title || item.subject || item.id || 'ID unavailable'}</summary><p class="mono wrapany">${item.id || 'ID unavailable'}</p><p class="wrapany">${item.lead || item.text || ''}</p>${item.body.map(part => html`<p class="wrapany">${part.text} · facts: ${part.facts.join(', ') || 'unavailable'}</p>`)}<${EntryState} item=${item} choose=${choose} /><${Replacements} history=${data.snapshot.history} id=${item.id} /><p class="wrapany">Seen: <${RecordedMarker} value=${item.seen} /> · last confirmed: <${RecordedMarker} value=${item.last_confirmed} />${item.source_ids.length ? ` · source IDs: ${item.source_ids.join(', ')}` : ''}</p><${SourceAnchors} anchors=${item.anchors} clocks=${data.snapshot.frame_clocks} depiction=${item.depiction_source_id} /><${Omissions} value=${item} /></details>`)}
        <p><button type="button" disabled=${after === 0} onClick=${() => setAfter(Math.max(0, after-25))}>Previous entries</button> <button type="button" disabled=${data.snapshot.next === null} onClick=${() => setAfter(data.snapshot.next)}>Next entries</button></p>` : html`<p>Frozen delivered snapshot unavailable (${data.snapshot_status || 'unavailable'}).</p>`}
      <h3>Recorded calls and results</h3>${data.calls.length ? data.calls.map(c => html`<details data-call=${c.tool}><summary class="wrapany">${c.tool} (${toolLabel(c.tool)}) · ${c.status} · ${c.request_id || 'request unavailable'}${c.player_alias ? ` · player saw as ${c.player_alias}` : ''}</summary>
        <${SourceRead} call=${c} />
        <p class="wrapany">Call: ${c.tool_call_id || 'unavailable'} · intent (unverified): ${c.intent || 'unavailable'} · cites: ${c.cites.join(', ') || 'none recorded'}</p>
        ${c.history ? html`<p class="wrapany">Explicit history read · ${label(c.history.by)} · version ${c.history.version ?? 'unavailable'} · ${plural(c.history.record_count, 'record')}${c.history.more ? ' · more available' : ''} · ${c.history.outcome}</p>` : html`
        <p class="wrapany">Query: ${c.query || 'unavailable'} · returned IDs: <${EntryButtons} ids=${c.returned_ids} choose=${choose} />${c.result.resolution ? ` · resolution: ${label(c.result.resolution)}${c.result.resolved_from ? ` (${c.result.resolved_from})` : ''}` : ''} · operation: ${c.operation_id || 'unavailable'}</p>`}
        ${c.returned_hits?.length ? html`<${QueryHits} hits=${c.returned_hits} choose=${choose} />` : null}
        <p class="wrapany">Tool result status: ${c.result.status || 'unavailable'} · reason: ${c.result.reason || 'unavailable'} · delivered: ${c.result.delivered ?? 'unavailable'}</p>
        <p class="wrapany">Operation status: ${c.operation ? c.operation.status : 'unavailable'} · reason: ${c.operation && c.operation.reason || 'unavailable'}</p>
        ${c.operation ? c.operation.receipts.map(r => html`<p class="wrapany">Receipt disposition: ${r.disposition || 'unavailable'} · status: ${r.status || 'unavailable'} · reason: ${r.reason || 'unavailable'}</p>`) : null}
        <${SourceAnchors} anchors=${c.anchors} /><${Omissions} value=${c} /></details>`) : html`<p>No matching calls recorded.</p>`}<${Omissions} value=${{calls_omitted:data.calls_omitted}} />
      <h3>Public hints (unverified)</h3><p class="note">Hints and finish claims cover this actor; they are not attributed to the selected request.</p>${!data.journal_available ? html`<p>Public journal unavailable.</p>` : data.hints.length ? data.hints.map(h => {
        const row = resolutions.get(h.id);
        return html`<div data-hint-kind=${h.kind ?? ''} data-hint-about=${JSON.stringify(h.about)}>
          <p class="wrapany">${h.text}${h.kind ? ` · ${h.kind}` : ''}${h.about.length ? ` · about ${h.about.join(', ')}` : ''} · intent: ${h.intent || 'unavailable'} · cites: ${h.cites.join(', ') || 'none recorded'}</p>
          ${row ? html`<p class="wrapany" data-hint-resolution=${row.outcome} data-publication-version=${row.publication_version ?? ''}
            data-fact-ids=${JSON.stringify(row.fact_ids)}>Editorial outcome · ${resolutionText(row)}</p>` : null}
          <${SourceAnchors} anchors=${h.anchors} /><${Omissions} value=${h} /></div>`;
      }) : html`<p>No public hints recorded.</p>`}<${Omissions} value=${{hints_omitted:data.hints_omitted}} />
      <h3>Player finish claims (unverified)</h3>${data.finishes.length ? data.finishes.map(f => html`<div><p class="wrapany">${f.disposition || 'unavailable'} · ${f.report || 'unavailable'} · cites: ${f.cites.join(', ') || 'none recorded'}</p>${f.working_state_sha256 ? html`<p class="mono wrapany">Working-state SHA-256 ${f.working_state_sha256}</p>` : null}<${SourceAnchors} anchors=${f.anchors} /><${Omissions} value=${f} /></div>`) : html`<p>No finish claim recorded.</p>`}<${Omissions} value=${{finishes_omitted:data.finishes_omitted}} /><h3>Evaluator outcome</h3><p class="wrapany"><${RecordedOutcome} value=${data.outcome} /></p>` : null}<//>`;
}

function Episodes() {
  const {data, error} = useFrame('archive/episodes');
  return html`${!data ? html`<${Panel} title="Forgetting episodes" span="s12"><${Waiting} store=${store} what="the forgetting episodes" error=${error} /><//>` :
      !data.lineages.length ? html`<${Panel} title="Forgetting episodes" span="s12"><${Insufficient}>No episodes are tracked.<//><//>` :
      data.lineages.map(lineage => html`<${Panel} title=${`Lineage ${lineage.lineage}`} note=${`study ${lineage.study}`} span="s12"><p class="note">${lineage.note}</p><//>${lineage.episodes.map(episode => html`<${Episode} episode=${episode} />`)}`)}`;
}

/* ---------------------------------------------------------------- containers */
const detailPath = id => `archive/containers/${id.split('/').map(encodeURIComponent).join('/')}`;

function ContainerDetail({id}) {
  const {data, error} = useFrame(detailPath(id), 0);
  if (!data) return html`<${Panel} title=${id} span="s12"><${Waiting} store=${store} what="the manifest" error=${error} /><//>`;
  const c = data.container;
  return html`<${Panel} title=${c.id} note=${`${c.kind} · ${c.lifecycle.state}`} span="s12" className="detail">
    <dl class="kv wide"><dt>Owner role</dt><dd>${c.owner_role}</dd><dt>Retention</dt><dd>${c.retention.policy}${c.retention.note ? ` · ${c.retention.note}` : ''}</dd>
      <dt>Evidence study</dt><dd>${c.provenance.evidence_study || '—'}</dd><dt>Path</dt><dd class="mono wrapany">${c.provenance.path || '—'}</dd>
      <dt>Session</dt><dd class="mono wrapany">${c.inputs.session_id || '—'}</dd>
      <dt>Source commit</dt><dd class="mono">${String(c.pinned.source_commit || '').slice(0, 12) || '—'}</dd></dl>
    <details><summary>Whole manifest (${CONTAINER_MANIFEST})</summary><pre>${JSON.stringify(c, null, 1)}</pre></details><//>`;
}

function Containers() {
  const {data, error} = useFrame('archive/containers?limit=500');
  const [pick, setPick] = useState(null);
  if (!data) return html`<${Panel} title="Containers" span="s12"><${Waiting} store=${store} what="the container inventory" error=${error} /><//>`;
  const kinds = Object.entries(data.kinds || {}).map(([k, n]) => `${n} ${k}`).join(' · ');
  const shown = data.next === null ? `${data.total} listed` : `first ${data.items.length} of ${data.total} listed`;
  return html`<${Panel} title="Containers" note=${`${shown}${kinds ? ` · ${kinds}` : ''}`} span="s12">
      <${Table} columns=${[{title: 'Container', render: c => c.id}, {title: 'Kind', key: 'kind'}, {title: 'Owner role', key: 'owner_role'}, {title: 'State', key: 'lifecycle_state'},
        {title: 'Retention', key: 'retention_policy'}, {title: 'Evidence study', render: c => c.evidence_study || '—'}]}
        rows=${data.items} onPick=${(i, row) => setPick(row.id)} selected=${data.items.findIndex(c => c.id === pick)} empty="No containers are indexed." />
      <p class="note">Sealed sessions are described by sidecar manifests beside their evidence; the evidence is never rewritten. Age is not shown: a sealed manifest records no creation time.</p><//>
    ${pick ? html`<${ContainerDetail} id=${pick} key=${pick} />` : null}`;
}
