// What the viewer reads off the game and says about pausing: Pause conditions, game readings and finding text.
// Shared by Watch and Diagnostics. The only place on the page that names the game's own vitals.
import {html, Panel, Pv, ReadChip, fmtMoney, label, pct, trim} from './ui.js';

const CONDITION_TEXT = {
  feed_alive: v => (v === null ? 'no operation recorded yet' : `${trim(v)} s since the last operation`),
  custody_healthy: v => `${v.uncertain_receipts} uncertain receipts · ${v.custody_stops} custody stops`,
  not_looping: v => `out-of-play streak ${v.decisions_out_of_play}, game time ${v.game_time_advancing ? 'advancing' : 'not advancing'}`,
  spend_inside_allowance: v => `${fmtMoney(v.spent)} estimated from configured rates, on pace for ${fmtMoney(v.projected_one_hour)} in an hour${v.ceiling === null ? ', no limit declared' : ` (declared limit ${fmtMoney(v.ceiling)}, enforced on provider-reported cost, not this estimate)`}`,
  not_dead_and_spending: v => (v.died ? `death read, ${v.requests_after_death} requests since` : 'no death read'),
};
export const conditionText = c => (CONDITION_TEXT[c.id] ? CONDITION_TEXT[c.id](c.value) : String(c.value));
export const pauseMet = summary => !!(summary && summary.pause && summary.pause.met.length);

/** Shown only for the run the viewer evaluates live; nothing else can be paused. */
export function PauseConditions({summary}) {
  const pause = summary.pause;
  if (!pause) return null;
  const answer = pause.met.length
    ? `Yes: ${pause.met.map(n => n.toLowerCase()).join('; ')}.`
    : `No. Waiting costs about ${fmtMoney(pause.dollars_per_minute)} a minute, which is the run working as intended.`;
  return html`<${Panel} title="Pause?" note="only conditions where continuing wastes money or invalidates evidence" span="s7" className="pausebox">
    <p class="answer" id="pauseanswer">${answer}</p>
    <ul class="conds" id="conds">${pause.conditions.map(c => html`<li class=${c.met ? 'met' : ''}>
      <span>${c.name}</span><span class="val">${conditionText(c)} · ${c.threshold} <${Pv} source="derived" /></span>
      ${c.met ? html`<span class="state alert">Pause</span>` : html`<span class="state clear">clear</span>`}</li>`)}</ul>
    <p class="note">Game danger is never on this list: survival is the player's job, and pausing at a dangerous moment would bias survival data.</p><//>`;
}

export const readingRows = state => state?.reading_rows || [];
export const vitalBadges = state => state?.vital_badges || [];

export function GameState({summary, span = 's5'}) {
  const state = summary.game_state;
  const v = summary.versions || {};
  const rows = state ? readingRows(state) : [];
  return html`<${Panel} title="Game state" note=${`information only · binding ${v.binding_id || '?'} ${v.binding_version ?? ''}${state ? ` · as of step ${state.seq}` : ''}`} span=${span}>
    ${rows.length ? html`<div class="state-grid" id="gamestate">${rows.map(r => html`<div><span>${r.name}</span>${
      r.abstain ? html`<span class="note">abstained: ${r.abstain}</span>` : html`<span>${r.text} <${ReadChip} reading=${r.reading} /></span>`}</div>`)}</div>`
      : html`<div class="insuf" id="gamestate">No frame has been read yet.</div>`}<//>`;
}

/** One line of text for a recorded finding. */
export function findingText(f) {
  const p = f.payload || {};
  switch (f.kind) {
    case 'no_effect': return `Unchanged frames for ${p.decisions} decisions`;
    case 'loop': return `Recurring frames across ${p.decisions} decisions`;
    case 'long_activity': return `Long activity: ${(p.seconds / 3600).toFixed(2)} game h in ${p.decisions} decisions`;
    case 'ineffective_repeat': return `Repeated movement with low map change: ${p.key} × ${p.inputs}`;
    case 'handoff': return 'Handoff to the next actor';
    case 'death': return `Death read (cause ${p.cause || 'unknown'})`;
    case 'run_end': return `Run ended: ${label(p.reason || 'unknown')}`;
    case 'custody_stop': return `Custody stop: ${p.reason || label(p.cause || 'unknown')}`;
    case 'tool_refused': return `Tool refused: ${p.tool} (${p.reason})`;
    case 'context_eviction': return `Images evicted: ${p.omitted_images} omitted, ${p.retained_images} kept`;
    default: return label(f.kind);
  }
}
