// A review of the selected run. Only explicit step links move the shared Watch playhead.
import {html, useEffect, useMemo, useState, Waiting, keyText, Pv} from './ui.js';
import {store, recordedPage, runPath, framePath, useView, subscribeStore} from './data.js';
import {toolLabel} from './continuity.js';
import {PlanRefs, EarlierPlanRefs, EarlierReadRefs, ReadRefs, RecordedInputs, ReturnComparison} from './return.js';

const marked = item => ['done', 'dropped'].includes(item.closed_as);
const removal = item => marked(item) ? 'marked ' + item.closed_as
  : item.closed_as === 'omitted' ? 'omitted' : 'removed · reason unknown';

const commitMarkKey = mark => [mark.actor, mark.revision, mark.working_state_sha256, mark.commit_sha256].join(':');

const verifiedMark = (statuses, mark) => statuses.some(s => s.included && s.status === 'verified'
  && s.actor === mark.actor && s.revision === mark.revision && s.wall_time === mark.wall
  && s.working_state_sha256 === mark.working_state_sha256 && s.commit_sha256 === mark.commit_sha256);

// Collapse identical duplicate marks sharing identity and wall (keeping earliest order);
// reject conflicting digests or walls for the same working_state_sha256.
function indexCommitMarks(feed) {
  const bySha = new Map();
  for (const row of feed) {
    if (row.event !== 'working-state-commit') continue;
    const prev = bySha.get(row.working_state_sha256);
    if (prev === undefined) {
      bySha.set(row.working_state_sha256, row);
    } else if (prev === null || commitMarkKey(prev) !== commitMarkKey(row) || prev.wall !== row.wall) {
      bySha.set(row.working_state_sha256, null);
    } else if (row.order < prev.order) {
      bySha.set(row.working_state_sha256, row);
    }
  }
  return bySha;
}

function indexMarksByActorRev(feed) {
  const byActorRev = new Map();
  for (const row of feed) {
    if (row.event !== 'working-state-commit') continue;
    const key = `${row.actor}:${row.revision}`;
    if (!byActorRev.has(key)) byActorRev.set(key, []);
    byActorRev.get(key).push(row);
  }
  return byActorRev;
}

const hasRevConflict = (byActorRev, actor, rev, canonical) => (byActorRev.get(`${actor}:${rev}`) || [])
  .some(r => !sameCommitMark(r, canonical));

const sameCommitMark = (a, b) => commitMarkKey(a) === commitMarkKey(b) && a.wall === b.wall;

function globalExactSteps(feed) {
  const globalSeen = new Map();
  for (const row of feed) {
    if (row.entry_kind !== 'step' || !row.exact_step || row.seq === null) continue;
    globalSeen.set(row.seq, globalSeen.has(row.seq) ? null : row);
  }
  return globalSeen;
}

// Match a verified plan to its own trace mark, never to a nearby revision or the most recent card
// sharing its frame. The step predates the update. The player can issue other calls on that picture.
export function changesOnPage({snapshots, commits: page}, feed) {
  // A collection or another origin cannot replace the input, even on identical pixels.
  const unique = (map, key, row) => map.set(key, map.has(key) ? null : row);
  const commits = indexCommitMarks(feed);
  const actions = new Map(), notes = new Map();
  for (const row of feed) {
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

export function Picture({entry, prior, unit, onStep}) {
  const [imgState, setImgState] = useState({attempt: 0, startEpoch: store.recoveryEpoch, failed: false});
  useEffect(() => {
    if (!imgState.failed) return undefined;
    if (store.recoveryEpoch > imgState.startEpoch) {
      setImgState({attempt: imgState.attempt + 1, startEpoch: store.recoveryEpoch, failed: false});
      return undefined;
    }
    return subscribeStore(() => {
      if (store.recoveryEpoch > imgState.startEpoch) {
        setImgState(s => ({attempt: s.attempt + 1, startEpoch: store.recoveryEpoch, failed: false}));
      }
    });
  }, [imgState.failed, imgState.startEpoch, imgState.attempt]);
  const step = store.steps.find(s => s.seq === entry.seq);
  const missing = imgState.failed || ['evicted', 'missing'].includes(step?.frame_availability);
  return html`<button type="button" class="return-frame" data-step=${entry.seq}
    title=${entry.intent || toolLabel(entry.tool)} onClick=${() => onStep(entry.seq)}>
    ${missing ? html`<span class="note">Image unavailable</span>`
      : html`<img key=${imgState.attempt} src=${framePath(store.runId, entry.source_id)} alt=${'Recorded frame ' + entry.seq} onError=${() => setImgState(s => ({...s, failed: true}))} />`}
    <span>#${entry.seq} · r${prior.revision} · ${unit.id}</span></button>`;
}

function Items({items}) {
  return items.map(item => html`<p key=${item.id}><b>${item.id} · ${item.status}</b> ${item.text} <${PlanRefs} item=${item} /></p>`);
}

export function changeInterval(change, snapshots, statuses, feed, complete) {
  const {mark, anchor, prior} = change;
  const bySha = indexCommitMarks(feed);
  const byActorRev = indexMarksByActorRev(feed);
  const before = row => row.actor === mark.actor && row.order < mark.order;
  const priorRaw = feed.filter(row => before(row) && row.event === 'working-state-commit' && !sameCommitMark(row, mark));
  // Resolve the predecessor from canonical earliest marks so late duplicates or older conflicts never hide verified inputs.
  const seenPrev = new Set();
  let previous = null;
  for (const row of priorRaw) {
    if (seenPrev.has(row.working_state_sha256)) continue;
    seenPrev.add(row.working_state_sha256);
    const canonical = bySha.get(row.working_state_sha256);
    if (!canonical) continue;
    if (!previous || canonical.order > previous.order) previous = canonical;
  }
  const prevConflict = hasRevConflict(byActorRev, mark.actor, mark.revision, mark)
    || (previous
      ? hasRevConflict(byActorRev, previous.actor, previous.revision, previous)
        || priorRaw.some(row => bySha.get(row.working_state_sha256) === null && row.order >= previous.order)
      : priorRaw.some(row => bySha.get(row.working_state_sha256) === null));
  // A trace mark can delimit the interval only when the immediately preceding plan was verified.
  const opening = snapshots.find(s => s.source === 'actor-opening' && s.actor === mark.actor);
  const startKnown = !!(complete && prior && !prevConflict && (previous
    ? prior.source === 'commit' && prior.actor === previous.actor && prior.revision === previous.revision
      && prior.working_state_sha256 === previous.working_state_sha256 && prior.wall_time === previous.wall
      && Number.isFinite(previous.wall) && previous.wall < mark.wall && verifiedMark(statuses, previous)
    : !priorRaw.length && opening?.working_state_sha256 === prior.working_state_sha256));
  const wall = previous?.wall ?? opening?.wall_time ?? -Infinity;
  const rows = startKnown ? feed.filter(row => before(row) && row.entry_kind === 'step'
    && (!previous || row.order > previous.order) && Number.isFinite(row.wall) && wall <= row.wall && row.wall < mark.wall) : [];
  // Match changesOnPage's global exact-step dedup so a collision elsewhere in the feed cannot slip into inputs.
  const globalSeen = globalExactSteps(feed);
  const exact = rows.filter(row => row.exact_step && globalSeen.get(row.seq) === row);
  const inputSet = new Set((startKnown ? exact : []).filter(row => row.tool === 'computer_input'));
  if (anchor && anchor.tool === 'computer_input' && globalSeen.get(anchor.seq) === anchor) inputSet.add(anchor);
  const inputs = [...inputSet].sort((a, b) => a.seq - b.seq);
  const unit = prior?.items.find(i => i.status === 'active');
  const frame = unit && anchor && exact.includes(anchor) && anchor.operation_id ? anchor : null;
  const frameCited = !!(unit && frame && (unit.refs || []).some(r => r.kind === 'source_id' && r.id === frame.source_id));
  return {startKnown, inputs, unit, frame, frameCited, rows, previous};
}

// Non-heuristically walk backward across contiguous verified commits of the same actor while the exact same
// active item ID remained active, surfacing earlier fact/state refs, reads, and pre-cut inputs without guessing.
export function planEpisode(change, snapshots, statuses, feed, complete) {
  const empty = {episodeStartRev: null, earlierRefs: [], earlierReads: [], preCutInputs: [], olderInputs: [], boundaryKnown: true};
  if (!complete || !change.prior) return {...empty, boundaryKnown: false};
  const unit = change.prior.items.find(i => i.status === 'active');
  if (!unit) return empty;
  const bySha = indexCommitMarks(feed);
  const marksByActorRev = indexMarksByActorRev(feed);
  const globalSeen = globalExactSteps(feed);
  const commitsByRev = new Map();
  for (const snap of snapshots) {
    if (snap.source === 'commit' && snap.actor === change.mark.actor) commitsByRev.set(snap.revision, snap);
  }
  const currentRefKeys = new Set((unit.refs || []).filter(r => r.kind !== 'source_id').map(r => `${r.kind}:${r.id}`));
  const refMap = new Map();
  const earlierReads = [];
  const preCutInputs = [];
  const olderInputs = [];
  let episodeStartRev = change.prior.revision;
  let boundaryKnown = true;
  let cur = change.prior;
  let stepBack = 0;

  while (cur && cur.source === 'commit') {
    const curMark = bySha.get(cur.working_state_sha256);
    if (!curMark || !verifiedMark(statuses, curMark) || curMark.actor !== cur.actor
        || curMark.revision !== cur.revision || curMark.wall !== cur.wall_time || !Number.isFinite(curMark.wall)
        || hasRevConflict(marksByActorRev, cur.actor, cur.revision, curMark)) {
      boundaryKnown = false;
      break;
    }
    const prevRev = cur.revision - 1;
    const prevSnap = commitsByRev.get(prevRev);
    if (!prevSnap) {
      // Stop cleanly if the immediately preceding commit is off-page or absent.
      if (prevRev >= 1) boundaryKnown = false;
      break;
    }
    const prevItem = prevSnap.items.find(i => i.id === unit.id && i.status === 'active');
    if (!prevItem) break;
    const prevMark = bySha.get(prevSnap.working_state_sha256);
    if (!prevMark || !verifiedMark(statuses, prevMark) || prevMark.actor !== prevSnap.actor
        || prevMark.revision !== prevSnap.revision || prevMark.wall !== prevSnap.wall_time
        || !Number.isFinite(prevMark.wall) || !(prevMark.wall < curMark.wall)
        || hasRevConflict(marksByActorRev, prevSnap.actor, prevRev, prevMark)) {
      boundaryKnown = false;
      break;
    }
    episodeStartRev = prevRev;
    for (const ref of prevItem.refs || []) {
      if (ref.kind === 'source_id') continue;
      const key = `${ref.kind}:${ref.id}`;
      if (currentRefKeys.has(key)) continue;
      const existing = refMap.get(key);
      if (existing) existing.revs.push(prevRev);
      else refMap.set(key, {kind: ref.kind, id: ref.id, revs: [prevRev]});
    }
    const segRows = feed.filter(row => row.actor === curMark.actor && row.entry_kind === 'step'
      && row.order > prevMark.order && row.order < curMark.order
      && Number.isFinite(row.wall) && prevMark.wall <= row.wall && row.wall < curMark.wall);
    const range = `r${prevRev}→r${cur.revision}`;
    for (const row of segRows) {
      if (row.tool === 'player_knowledge_read') earlierReads.push({row, range});
      if (row.tool === 'computer_input' && row.exact_step && globalSeen.get(row.seq) === row) {
        if (stepBack === 0 && cur.commit?.cause === 'cut') preCutInputs.push({row, range});
        else olderInputs.push({row, range});
      }
    }
    stepBack++;
    cur = prevSnap;
  }
  const bySeqAsc = (a, b) => a.row.seq - b.row.seq;
  return {
    episodeStartRev,
    earlierRefs: [...refMap.values()].map(r => ({...r, revs: [...new Set(r.revs)].sort((a, b) => a - b)}))
      .sort((a, b) => a.revs[0] - b.revs[0] || a.id.localeCompare(b.id)),
    earlierReads: earlierReads.reverse(),
    preCutInputs: preCutInputs.sort(bySeqAsc),
    olderInputs: olderInputs.sort(bySeqAsc),
    boundaryKnown,
  };
}

function ChangeEvidence({change, snapshots, statuses, onStep}) {
  const {mark, prior, plan} = change;
  const complete = store.feed.length >= store.feedMeta.total;
  const {startKnown, inputs, unit, frame, frameCited, rows, previous} = changeInterval(change, snapshots, statuses, store.feed, complete);
  const episode = planEpisode(change, snapshots, statuses, store.feed, complete);
  return html`<div class="watch-evidence">
    <section aria-label="Unit frame slot">
      <h3>Unit frame · ${unit?.id || change.topic?.id || plan.items.find(i => i.status === 'active')?.id || 'plan update'}</h3>
      ${frame ? html`<${Picture} key=${frame.id} entry=${frame} prior=${prior} unit=${unit} onStep=${onStep} />
        ${frameCited ? null : html`<p class="note">Interval frame during active plan · not cited in item refs.</p>`}`
        : html`<p class="note">No verified frame link to this item at the recorded step.</p>`}
    </section>
    <${RecordedInputs} key=${mark.id} inputs=${inputs} startKnown=${startKnown} />
    ${episode.preCutInputs.length ? html`<section class="watch-evidence watch-earlier-inputs" aria-label="Pre-cut active-plan inputs">
      <h3>Before cut r${previous?.revision} (${episode.preCutInputs[0].range}) · #${episode.preCutInputs[0].row.seq}${episode.preCutInputs.length > 1 ? '–#' + episode.preCutInputs.at(-1).row.seq : ''}</h3>
      <${RecordedInputs} key=${mark.id + ':precut'} inputs=${episode.preCutInputs.slice(-4).map(x => x.row)} startKnown=${episode.boundaryKnown} />
      ${episode.preCutInputs.length > 4 ? html`<details><summary>All ${episode.preCutInputs.length} inputs in ${episode.preCutInputs[0].range}</summary>
        <${RecordedInputs} key=${mark.id + ':precut-all'} inputs=${episode.preCutInputs.map(x => x.row)} startKnown=${episode.boundaryKnown} /></details>` : null}
    </section>` : null}
    <${ReadRefs} rows=${rows} />
    <${EarlierPlanRefs} refs=${episode.earlierRefs} />
    <${EarlierReadRefs} reads=${episode.earlierReads} />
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
  const actorScope = jump
    ? (jump.actorAfter != null ? {actorAfter: jump.actorAfter, actorLimit: 1} : null)
    : (after?.actorAfter != null ? {actorAfter: after.actorAfter, actorLimit: after.actorLimit} : null);
  const query = jump
    ? (jump.actorAfter != null ? `?actor_after=${jump.actorAfter}&actor_limit=1&commit_after=${jump.commitAfter}`
      : jump.commitAfter != null ? '?commit_after=' + jump.commitAfter : '?before_wall=' + jump.wall)
    : after === null ? ''
      : after.actorAfter != null ? `?actor_after=${after.actorAfter}&actor_limit=${after.actorLimit}&commit_after=${after.commitAfter}`
        : '?commit_after=' + after.commitAfter;
  // Keep the latest page mounted so `before_wall` jumps still retain opening and final plans without weakening temporal paging.
  const latest = useView(runPath(run, 'working-state'), store.summary?.live ? 5000 : 0);
  const paged = useView(query ? runPath(run, 'working-state' + query) : null, 0);
  const data = query ? paged.data : latest.data;
  const error = query ? paged.error : latest.error;
  const changes = useMemo(() => data ? changesOnPage(data, store.feed) : [], [data, store.feed]);
  const updateMarks = useMemo(() => {
    const bySha = indexCommitMarks(store.feed);
    return [...bySha.values()].filter(row => row && row.cause === 'update_plan'
      && Number.isFinite(row.wall) && row.wall >= 0).sort((a, b) => a.order - b.order);
  }, [store.feed]);
  if (error || !data || !latest.data || !store.feedMeta) return html`<${Waiting} store=${store} what="recorded changes" error=${error || latest.error} />`;
  const opening = latest.data.snapshots?.find(s => s.source === 'opening') || data.snapshots?.find(s => s.source === 'opening');
  const finish = store.summary.working_state?.final;
  const finalPlan = store.summary.state === 'final' && finish?.event === 'player-finish'
    ? (latest.data.snapshots?.find(s => s.source === 'actor-final' && s.actor === finish.actor && s.working_state_sha256 === finish.working_state_sha256)
      || data.snapshots?.find(s => s.source === 'actor-final' && s.actor === finish.actor && s.working_state_sha256 === finish.working_state_sha256))
    : null;
  const compare = recordedPage && store.summary.state === 'final' && opening?.items.length > 0;
  const complete = store.feed.length >= store.feedMeta.total;
  const partial = data.actors?.omitted || data.intermediate_commits_without_bytes || data.snapshots_omitted
    || data.commits?.statuses_omitted || data.commits?.statuses.some(row => row.status === 'verified' && !row.included);
  const selectedId = choice ?? jump?.id;
  const selected = selectedId != null ? changes.find(c => c.mark.id === selectedId)
    : compare ? null : changes.find(c => c.closed.some(marked)) || changes[0];
  const next = changes.indexOf(selected) + 1;
  const turn = cursor => { setChoice(null); setJump(null); setAfter(actorScope ? {commitAfter: cursor, ...actorScope} : {commitAfter: cursor}); };
  const reset = () => { setChoice(null); setJump(null); setAfter(null); };
  const page = data.commits;
  const first = page.statuses.length ? page.statuses[0].wall_time ?? Infinity : -Infinity;
  const shownKeys = new Set(page.statuses.filter(row => row.included && row.status === 'verified')
    .map(row => [row.actor, row.revision, row.working_state_sha256, row.commit_sha256].join(':')));
  const earlier = updateMarks.filter(row => !shownKeys.has(commitMarkKey(row)) && row.wall <= first);
  const otherClosed = changes.filter(c => c !== selected && c.closed.some(marked));
  const evidence = change => html`<${ChangeEvidence} change=${change} snapshots=${data.snapshots} statuses=${page.statuses} onStep=${onStep} />`;
  const navigation = page.total ? html`<div class="return-navigation">
      <p class="note">Showing ${page.shown} of ${page.total} commit snapshots · ${page.omitted} omitted${page.start ? ` · ${page.start} earlier commit marks` : ''}.</p>
      ${partial ? html`<p class="note">Partial history. Some plan snapshots are unavailable.</p>` : null}
      ${earlier.length ? html`<label>Jump to an earlier recorded update
        <select aria-label="Earlier recorded update" value="" onChange=${e => {
          const target = earlier.find(row => String(row.id) === e.currentTarget.value);
          if (target) {
            setChoice(null);
            // Resolve the target's exact commit offset in its own actor window when outside the newest window,
            // or across the newest actor window otherwise, switching to `commit_after` only when a tie group would
            // push the target or its predecessor off the `before_wall` slice.
            const latestActors = new Set((latest.data.snapshots || []).filter(s => s.actor).map(s => s.actor));
            const omittedActor = !!(latest.data.actors?.omitted && !latestActors.has(target.actor));
            const actorMatch = /^actor-([1-9][0-9]*)$/.exec(target.actor);
            const useActorScope = !!(actorMatch && (omittedActor || store.feed.some(row => row.event === 'working-state-commit'
              && !latestActors.has(row.actor) && row.wall === target.wall)));
            const dedup = new Map();
            for (const row of store.feed) {
              if (row.event !== 'working-state-commit') continue;
              if (useActorScope ? row.actor !== target.actor : latest.data.actors?.omitted && !latestActors.has(row.actor)) continue;
              const key = `${row.actor}:${row.revision}:${row.commit_sha256}`;
              const seen = dedup.get(key);
              if (!seen || row.order < seen.order) dedup.set(key, row);
            }
            const ordered = [...dedup.values()].sort((a, b) => (a.wall == null) - (b.wall == null)
              || (a.wall ?? 0) - (b.wall ?? 0) || a.order - b.order);
            const targetKey = `${target.actor}:${target.revision}:${target.commit_sha256}`;
            const pos = ordered.findIndex(r => `${r.actor}:${r.revision}:${r.commit_sha256}` === targetKey);
            const commitLimit = 24;
            if (pos >= 0 && (useActorScope || ordered.length === latest.data.commits?.total)) {
              const needPos = Math.max(0, pos - 1);
              if (useActorScope) {
                // Always pin actor scope when crossing omitted-actor boundaries so cross-actor ties cannot shift the window.
                setJump({...target, actorAfter: Number(actorMatch[1]) - 1, commitAfter: needPos});
              } else {
                const end = ordered.findLastIndex(r => Number.isFinite(r.wall) && r.wall <= target.wall) + 1;
                const defaultStart = Math.max(0, end - commitLimit);
                setJump(needPos < defaultStart ? {...target, commitAfter: needPos} : target);
              }
            } else {
              const tiedBefore = page.previous != null && Number.isFinite(first) && target.wall === first;
              setJump(tiedBefore ? {...target, commitAfter: page.previous} : target);
            }
          }
        }}><option value="">Choose update</option>${earlier.map(row => html`<option key=${row.id} value=${row.id}>r${row.revision} · ${row.actor}${row.seq === null ? '' : ' · #' + row.seq}</option>`)}</select></label>` : null}
      ${jump || after !== null ? html`<button class="btn" onClick=${reset}>Newest changes</button>` : null}
      ${page.previous != null ? html`<button class="btn" onClick=${() => turn(page.previous)}>Earlier changes</button>` : null}
      ${page.next != null ? html`<button class="btn" onClick=${() => turn(page.next)}>Later changes</button>` : null}
    </div>` : null;
  const openingBlock = opening?.items.length ? html`<div><${Items} items=${opening.items} /></div>` : html`<p>No opening items available.</p>`;
  return html`<div class="return-review" aria-label="Recorded changes" role="region" tabindex="0">
    ${compare ? html`<${ReturnComparison} key=${query} opening=${opening} finish=${finalPlan} changes=${complete ? changes : []}
      partial=${!!partial} pages=${page} evidence=${evidence} compact=${!!selected} />` : html`
      <p class="note">Player claims · Select a picture to inspect the recorded step and plan.</p>
      ${selected ? html`<details><summary>At the start${opening ? ' · r' + opening.revision : ''}${opening?.items.length ? ` (${opening.items.length} ${opening.items.length === 1 ? 'item' : 'items'})` : ''}</summary>${openingBlock}</details>`
        : html`<h3>At the start${opening ? ' · r' + opening.revision : ''}</h3>${openingBlock}`}
    `}
    ${!complete ? html`<p class="note">Waiting for the full story.</p>` : null}
    ${selected ? html`<${Moment} change=${selected} evidence=${evidence} navigation=${navigation} />`
      : compare && selectedId == null ? null : html`<p class="note">No verified plan update selected on this page.</p>`}
    ${!selected ? navigation : null}
    ${!compare && finalPlan?.items.length ? html`<div class="return-outstanding"><b>Still on the plan at finish · r${finalPlan.revision}</b>
      <${Items} items=${finalPlan.items} /></div>` : null}
    ${otherClosed.length ? html`<div class="return-picks watch-closed-picks" aria-label="Other closed or dropped updates">
      <span class="note">Other closed/dropped:</span>
      ${otherClosed.map(c => html`<button type="button" key=${c.mark.id} data-closed-pick=${c.plan.revision} onClick=${() => setChoice(c.mark.id)}>
        ${c.closed.map(i => `${i.id} ${i.closed_as}`).join(', ')} · r${c.plan.revision}</button>`)}
    </div>` : null}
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
