// All runs: the workspace above any one run. Lineages and their runs, the cross-run comparisons, change records,
// failure modes, and the archive with the lineage's operator sources.
import {html, Panel, Pv, Waiting, Disclosure, SubNav, Insufficient, fmtH, count, plural, label, runName, usd2} from './ui.js';
import {store, useStore, useView, runPath, selectRun, memoryHref} from './data.js';
import {workingStateText} from './continuity.js';
import {spendParts} from './diagnostics.js';
import {Explore, Compare} from './crossrun.js';
import {Changes, Failures, Components} from './improve.js';
import {Archive} from './records.js';

export const RUNS_SECTIONS = [['lineage', 'Lineage'], ['compare', 'Compare'], ['explore', 'Explore'], ['changes', 'Changes'], ['failures', 'Failures'], ['archive', 'Archive']];

const admissionOf = r => (r.labels && typeof r.labels.admission === 'number' ? r.labels.admission : null);
const admissionText = n => `a${String(n).padStart(2, '0')}`;
const openRun = r => { selectRun(r.session); location.hash = '#watch'; };
const escapeIdPart = s => String(s).replace(/[^a-zA-Z0-9]/g, c => `_${c.charCodeAt(0).toString(16)}_`);
export const disclosureId = (world, name) => (world !== null
  ? `lineage-w--${escapeIdPart(world)}--${escapeIdPart(name)}`
  : /^(?:w|n)--/.test(name) || /[^a-zA-Z0-9_-]/.test(name) ? `lineage-n--${escapeIdPart(name)}` : `lineage-${name}`);
const cmpText = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

/** Strict total order: historical numbered admissions first, then full run name and session ID (never evaluator record timestamps). */
export function compareLineageRuns(a, b) {
  const first = admissionOf(a) ?? Infinity;
  const second = admissionOf(b) ?? Infinity;
  if (first !== second) return first - second;
  return cmpText(String(a.run || ''), String(b.run || ''))
    || cmpText(String(a.session || ''), String(b.session || ''));
}

/** One run, with the loop spend, head version and last working state from its own summary. */
function LineageRow({run, previous}) {
  const {data, error} = useView(runPath(run.session, 'summary'), run.state === 'live' ? 10000 : 0);
  const p = data ? spendParts(data) : null;
  const host = data && data.host_telemetry;
  const delivered = host?.knowledge_deliveries?.latest_version || host?.knowledge_updates?.latest_version;
  const head = delivered || data?.published_knowledge_head;
  const board = data?.working_state?.latest || data?.working_state?.initial;
  const admission = admissionOf(run);
  const name = runName(run);
  return html`<tr data-run-session=${run.session}><td><button type="button" class="link" onClick=${() => openRun(run)}>${admission === null ? name : `${admissionText(admission)} · ${name}`}</button></td>
    <td>${run.state === 'live' ? html`<span class="state clear">live</span>` : label(run.state)}${run.outcome.lost ? html` <span class="state alert">lost</span>` : null}</td>
    <td class="num">${fmtH(run.outcome.hours)}</td><td class="num">${previous === null ? '—' : fmtH(previous)}</td>
    <td class="num">${!data ? (error ? 'unavailable' : '…') : p.sum !== null ? usd2(p.sum) : `~${usd2(data.dollars)} est`}</td>
    <td>${head ? html`<a href=${memoryHref(head, run.session)} title=${delivered ? 'Recorded player version' : 'Latest recorded publication'} onClick=${() => selectRun(run.session)}>${head}</a>` : '—'}</td>
    <td>${board ? workingStateText(board) : '—'}</td></tr>`;
}

function LineageTable({runs, itemLabel, ordered}) {
  let hours = 0;
  const rows = runs.map(r => {
    hours += r.outcome.hours || 0;
    return {r, cumulative: ordered ? hours : null};
  });
  return html`<div class="scroll s12"><table class="data lineage-table"><thead><tr><th>${itemLabel}</th><th>State</th><th class="num">Game h</th><th class="num">Cumulative h</th><th class="num">Loop spend</th><th>Head version</th><th>Working state</th></tr></thead>
    <tbody>${rows.map(({r, cumulative}) => html`<${LineageRow} run=${r} previous=${cumulative} key=${r.session} />`)}</tbody></table></div>`;
}

function Lineage() {
  useStore();
  const runs = store.runs;
  if (!runs) return html`<${Panel} title="Lineages" span="s12"><${Waiting} store=${store} what="the run list" /><//>`;
  const lineages = new Map();
  for (const r of runs) {
    const name = r.labels && r.labels.lineage;
    if (!name) continue;
    const world = (r.labels && r.labels.world) || null;
    const key = JSON.stringify([world, name]);
    if (!lineages.has(key)) lineages.set(key, {world, name, runs: []});
    lineages.get(key).runs.push(r);
  }
  const single = runs.filter(r => !(r.labels && r.labels.lineage));
  const skipped = store.skippedNonCurrent;
  return html`<section class="grid s12" data-section="lineage" aria-label="Lineage">
    ${skipped ? html`<p class="note s12" id="runs-skipped">${plural(skipped, 'run store')} from an older evaluator core ${skipped === 1 ? 'is' : 'are'} not listed.</p>` : null}
    ${lineages.size ? [...lineages.values()].map(({world, name, runs: list}) => {
      const sorted = [...list].sort(compareLineageRuns);
      const numbered = sorted.every(r => admissionOf(r) !== null);
      const item = numbered ? 'admission' : 'run';
      const itemLabel = numbered ? 'Admission' : 'Run';
      const hours = sorted.reduce((a, r) => a + (r.outcome.hours || 0), 0);
      const estimate = sorted.reduce((a, r) => a + (r.dollars || 0), 0);
      const live = sorted.some(r => r.state === 'live');
      const note = `${world ? `${world} · ` : ''}${plural(sorted.length, item)}${live ? ' · one live' : ''}`;
      return html`<${Panel} title=${`Lineage ${name}`} note=${note} span="s12" className="lineage">
        <p class="progression" data-lineage=${name} data-world=${world || ''}>${sorted.map((r, i) => {
          const admission = admissionOf(r);
          return html`${numbered && i ? html`<span class="arrow" aria-hidden="true">→</span>` : null}<button type="button" class=${`adm ${r.state}`} title=${`${runName(r)} · ${r.state}`} onClick=${() => openRun(r)}>${admission === null ? runName(r) : admissionText(admission)}</button>`;
        })}</p>
        <dl class="kv lineage-facts"><dt>Cumulative game hours</dt><dd>${fmtH(hours)} <${Pv} source="derived" /></dd><dt>Configured-rate estimate</dt><dd>${usd2(estimate)}</dd></dl>
        <${Disclosure} id=${disclosureId(world, name)} title=${`${itemLabel}s`} note=${`loop spend, head knowledge version and last working state, read from each ${item}'s summary`}>${() => html`<${LineageTable} runs=${sorted} itemLabel=${itemLabel} ordered=${numbered} />`}<//><//>`;
    }) : html`<${Panel} title="Lineages" span="s12"><${Insufficient}>No run in this catalog belongs to a lineage.<//><//>`}
    ${single.length ? html`<${Panel} title="Runs outside a lineage" note=${plural(single.length, 'run')} span="s12"><p class="chips" id="single-runs">${single.map(r => html`<button type="button" class="factpill" onClick=${() => openRun(r)}>${runName(r)}${r.state === 'live' ? ' · live' : ''}</button>`)}</p><//>` : null}
    <p class="note s12">${count(store.runsTotal || runs.length)} runs listed by the viewer.</p></section>`;
}

function CompareAll() {
  return html`<${Compare} /><div class="grid s12"><${Components} /></div>`;
}

export function AllRuns({section, sub}) {
  const current = RUNS_SECTIONS.some(([id]) => id === section) ? section : 'lineage';
  const body = {lineage: Lineage, compare: CompareAll, explore: Explore, changes: Changes, failures: Failures, archive: Archive}[current];
  return html`<section class="grid" data-view="runs" aria-label="All runs">
    <div class="s12 runs-nav"><${SubNav} id="runs-nav" tabs=${RUNS_SECTIONS} base="runs" current=${current} label="All runs" /></div>
    <${body} section=${sub || ''} /></section>`;
}
