// What the story feed says about the player's continuity: actors and handoffs, context cuts and coverage waits, memory
// deliveries, the working plan and its reads. Pure functions over the feed, the summary and the handoffs; shared by
// Watch, the Step Inspector, Memory and Diagnostics so that each names a thing the same way.
import {label, actorNumber, plural} from './ui.js';

export const TOOL_LABELS = {computer_input: 'input', computer_observe: 'observe', computer_result: 'collect result',
  player_knowledge_query: 'knowledge query', player_knowledge_read: 'knowledge read', player_source: 'source re-read',
  player_hint: 'hint', player_handoff: 'handoff', player_finish: 'finish', update_plan: 'plan update'};
export const toolLabel = tool => TOOL_LABELS[tool] || label(tool || 'recorded step');
export const isKnowledgeTool = tool => tool === 'player_knowledge_query' || tool === 'player_knowledge_read';
export const isReadTool = tool => isKnowledgeTool(tool) || tool === 'player_source';

/** The buckets a delivery states its changes in, in the host's order; an older trace states only the first three. */
export const DELTA_BUCKETS = ['corrections', 'state_changes', 'flag_changes', 'added_facts', 'claim_updates', 'article_changes'];
export const LEGACY_BUCKETS = ['added', 'updated', 'removed'];
export const DELIVERY_KINDS = {opening_briefing: ['Opening briefing', 'brief'], post_cut_briefing: ['Post-cut briefing', 'brief'],
  update: ['Live delta', 'delta'], empty_suppressed: ['Adopted (empty-suppressed)', 'quiet'], refused: ['Refused', 'bad'],
  undelivered: ['Undelivered', 'bad']};
export const deliveryWord = kind => (DELIVERY_KINDS[kind] || [label(kind || 'delivery')])[0];
export const deliveryTone = kind => (DELIVERY_KINDS[kind] || [null, 'quiet'])[1];
/** A version's place in the chain, as the viewer states it from the files, the publications and the trace. */
export const CHAIN_STATUS = {delivered: 'Delivered', empty_suppressed: 'Adopted (empty-suppressed)', refused: 'Refused',
  undelivered: 'Undelivered', exported_not_delivered: 'Exported (not delivered)', superseded: 'Superseded',
  published_only: 'Published only', trace_only: 'Recorded in trace only'};

/** A cut that left turns no briefing covered (#1037), or a rescue cut, is a cut the curator did not keep up with. */
export const uncoveredCut = e => (e.uncovered_turns || 0) > 0;
export const rescueCut = e => e.cut_result === 'rescue';
export const cutTone = e => (uncoveredCut(e) || rescueCut(e) ? 'uncovered' : 'covered');

/** What counts as an alert, on the timeline and in the story alike: a finding other than a handoff, a call that failed or
 *  was refused, and a delivery that was refused or never reached the player. */
export const isAlertEntry = e => (e.entry_kind === 'finding' && e.finding_kind !== 'handoff')
  || (e.entry_kind === 'step' && (e.status === 'error' || e.status === 'refused'))
  || (e.entry_kind === 'knowledge_delivery' && (e.delivery_kind === 'refused' || e.delivery_kind === 'undelivered'));

/** Actors in the order they first act: actor ID -> `001`, `002`. */
export function actorNumbers(feed, handoffs = []) {
  const out = new Map();
  for (const h of handoffs) if (h.actor && !out.has(h.actor)) out.set(h.actor, actorNumber(out.size));
  for (const e of feed) if (e.entry_kind === 'step' && e.actor && !out.has(e.actor)) out.set(e.actor, actorNumber(out.size));
  return out;
}

const before = (e, seq) => e.seq === null || e.seq === undefined || seq === null || e.seq <= seq;

export function hasWorkingState(summary) {
  return !!summary?.working_state;
}

/** Latest recorded commit up to the selected step or story entry; a frame's `wall` also excludes a commit recorded after
 *  that frame, the same rule the plan reader applies to its snapshots, so the dock and the reader never disagree. */
export function workingStateAt(seq, feed, summary, order = null, wall = null) {
  let state = summary?.working_state?.initial ?? null;
  let change = null;
  for (const entry of feed) {
    if (entry.event === 'working-state-commit' && before(entry, seq) && (order === null || entry.order <= order)
        && (typeof wall !== 'number' || typeof entry.wall !== 'number' || entry.wall <= wall)) {
      state = entry;
      change = entry;
    }
  }
  return {state, change};
}

/** A plan's lifecycle metadata (`revision` and, when recorded, its item counts) or a commit mark (`revision` only). */
export function workingStateText(state) {
  if (!state) return 'No state recorded';
  const parts = [`revision ${state.revision}`];
  if (state.item_count != null) {
    parts.push(plural(state.item_count, 'item'));
    if (state.item_count) parts.push(`${state.active_count} active · ${state.parked_count} parked`);
  }
  if (state.recent_closed_count) parts.push(`${state.recent_closed_count} recently closed`);
  if (state.cut_count != null) parts.push(plural(state.cut_count, 'cut'));
  return parts.join(' · ');
}

/** A snapshot's items and cuts, as the plan reader states them. */
export function planCountsText(plan) {
  const active = plan.items.filter(item => item.status === 'active').length;
  return [`revision ${plan.revision}`, plural(plan.items.length, 'item'),
    plan.items.length ? `${active} active · ${plan.items.length - active} parked` : null,
    plan.recent_closed.length ? `${plan.recent_closed.length} recently closed` : null,
    plural(plan.cut_count, 'cut')].filter(Boolean).join(' · ');
}

export const COMMIT_CAUSES = {update_plan: 'plan update', cut: 'cut', handoff: 'handoff', finish: 'finish'};
export const commitCauseText = cause => COMMIT_CAUSES[cause] || label(cause || 'commit');

/** The run's commits by cause, in the host's order; causes never recorded are left out. */
export function commitCausesText(summary) {
  const counts = summary?.commits_by_cause || {};
  const parts = Object.keys(COMMIT_CAUSES).filter(cause => counts[cause]).map(cause => `${counts[cause]} ${commitCauseText(cause)}`);
  return parts.length ? parts.join(' · ') : 'No commits recorded';
}

export const noticeKindsText = kinds => (kinds || []).map(kind => kind.replaceAll('-', ' ')).join(', ');

export function workingStateLabel(entry) {
  return ({
    'working-state-commit': `Plan commit · ${commitCauseText(entry.cause)}`,
    'tail-notice': 'Plan notice',
    'handoff': 'Plan sealed at handoff',
    'player-finish': 'Plan sealed at finish',
  })[entry.event] || 'Working state';
}

/** The newest delivered knowledge version at a step (and no later than `wall` when given), or null. */
export function versionAt(seq, feed, wall = null) {
  let version = null;
  for (const e of feed) {
    if (e.entry_kind === 'knowledge_delivery' && e.outcome === 'delivered' && e.knowledge_version && before(e, seq)
        && (typeof wall !== 'number' || typeof e.wall !== 'number' || e.wall <= wall)) {
      version = e.knowledge_version;
    }
  }
  return version;
}
export const cutsUpTo = (seq, feed) => feed.filter(e => e.entry_kind === 'context_cut' && before(e, seq)).length;

/** The non-zero buckets of a delivery's recorded counts, in the host's order. */
export function deltaChips(counts) {
  if (!counts) return [];
  const order = [...DELTA_BUCKETS, ...LEGACY_BUCKETS];
  return Object.entries(counts).filter(([, n]) => n).sort((a, b) => order.indexOf(a[0]) - order.indexOf(b[0])).map(([bucket, n]) => ({bucket, n, text: `${n} ${label(bucket)}`}));
}

/** A `player_source` read as the operator sees it: a recall of an earlier frame, attributed to the actor whose
 * operation captured it and that operation's session order (`player-source-read/3`), else the alias it was read
 * under. */
export function sourceReadText(read) {
  if (!read) return null;
  if (read.available === false) {
    return read.player_alias ? `unavailable source (${read.player_alias})` : 'unavailable source';
  }
  if (read.captured_by && read.captured_op_seq) {
    const scope = read.origin === 'current' ? 'this session' : read.origin === 'ancestor' ? 'an earlier session' : 'unrecorded scope';
    return `${read.recalled ? 'recalled frame' : 'frame'} captured by ${read.captured_by} at op ${read.captured_op_seq} (${scope})`;
  }
  return read.player_alias ? `player saw as ${read.player_alias}` : read.origin === 'current' ? 'player saw this admission' : 'provenance unrecorded';
}
