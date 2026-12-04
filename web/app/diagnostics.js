// Diagnostics: one run, strictly. Pause conditions first, then its money, context, routing and custody, then the
// sections that drill into them.
import {html, useState, useEffect, useMemo, useRef, Panel, Pv, Unvalidated, Waiting, Table, Insufficient, Disclosure, fmtH, fmtMoney, pct, trim, bytes,
  kilo, count, plural, mmss, shortId, scalar, label, plainValue, secs, usd2} from './ui.js';
import {store, useView, runPath, framePath, runStart, jumpToSeq, memoryHref} from './data.js';
import {Chart, contextOption, spendOption, transitionsOption} from './charts.js';
import {PauseConditions, GameState, findingText} from './supervise.js';
import {RequestContext} from './inspector.js';
import {toolLabel, reflectionsText} from './continuity.js';
import {BoardHistory, BoardReader} from './records.js';

export {toolLabel};

/* ---------------------------------------------------------------- cards */
function Card({id, title, big, sub, chips, children}) {
  return html`<section class="kpi panel interp" id=${id} aria-label=${title}><h3>${title}</h3><div class="big num">${big}</div>${sub ? html`<div class="sub num">${sub}</div>` : null}
    ${chips ? html`<div class="chips">${chips}</div>` : null}${children}</section>`;
}

/* Sleep consolidation runs after a Wake range closes and writes outside every run package, so only a receipt the operator attached states its spend. */
const SLEEP = {not_configured: 'recorded outside admission', other_run: 'recorded outside admission', missing: 'receipt missing', unreadable: 'receipt unreadable',
  too_large: 'receipt unreadable', empty: 'receipt unreadable', malformed: 'receipt unreadable', unsupported: 'receipt unsupported'};

/** The parts of the loop's spend, each on the basis it was counted: what the provider reported for the player,
 *  reflection and archived recall, and what the curator's proxy charged for ingestion windows, interleaved hygiene
 *  and Sleep consolidation. A part that states no amount is never zero, and their sum is a partial one unless every part is
 *  there and closed. */
export function spendParts(s) {
  const host = s.host_telemetry, curator = s.curator_spend, sleep = s.sleep_consolidation, receipt = s.custodian_receipt && s.custodian_receipt.accounting;
  const traced = !!host && host.reported_cost_usd !== null;
  const counted = host && host.unpriced_requests !== null ? host : receipt;
  const unpriced = {player: counted?.unpriced_player_requests ?? counted?.unpriced_requests ?? 0,
    reflection: host?.unpriced_reflection_requests ?? 0, recall: counted?.unpriced_recall_requests ?? 0};
  const open = (counted?.unpriced_requests ?? 0) + unpriced.recall;
  const settled = host && host.spend_complete !== null ? host.spend_complete : receipt ? true : null;
  const recallRequests = host ? host.recall_requests || 0 : receipt ? (receipt.unpriced_recall_requests || 0) : 0;
  const reflectionRequests = host?.reflection_requests ?? 0;
  const player = {usd: traced ? host.reported_cost_usd : receipt ? receipt.reported_usd : null, closed: settled === true && !open};
  const live = {usd: curator ? curator.spent_usd : null, closed: !!curator && curator.spend_complete};
  const ingestion = {usd: curator ? curator.ingestion_usd ?? null : null};
  const hygiene = {usd: curator ? curator.hygiene_usd ?? null : null};
  const sleepSpend = sleep?.spend ?? null;
  const sleepClosed = sleepSpend?.spend_complete === true && (sleepSpend.settlement_state === 'settled' || sleepSpend.settlement_state === 'not_charged');
  const sleepPart = {usd: sleepSpend?.spent_usd ?? null, closed: sleepClosed};
  const parts = [player, live, sleepPart];
  const present = parts.filter(p => p.usd !== null);
  return {player, live, ingestion, hygiene, sleep: sleepPart, unpriced, open, settled, reflectionRequests,
    playerName: ['Player', reflectionRequests > 0 && 'reflection', recallRequests > 0 && 'recall'].filter(Boolean).join(' + '),
    source: traced ? 'host trace' : 'custodian receipt',
    // Without the player's part the rest is not a spend of the loop; each part then stands alone.
    sum: player.usd === null ? null : present.reduce((a, p) => a + Number(p.usd), 0),
    partial: parts.some(p => p.usd === null || !p.closed), any: present.length > 0};
}

function SpendCard({s}) {
  const p = spendParts(s), curator = s.curator_spend, sleep = s.sleep_consolidation;
  const host = s.host_telemetry, reserve = host?.spend_reserve_reached;
  const limit = s.facts && typeof s.facts.spend_allowance_usd === 'number' ? s.facts.spend_allowance_usd : null;
  const reported = p.player.usd, curated = p.live.usd;
  const included = [reported !== null && p.playerName.toLowerCase(), curated !== null && 'curator', p.sleep.usd !== null && 'sleep consolidation'].filter(Boolean).join(' + ');
  const identity = [sleep?.spend?.authorization_id && `authorization ${sleep.spend.authorization_id}`, sleep?.spend?.reservation_key && `envelope ${sleep.spend.reservation_key}`].filter(Boolean).join(' · ');
  const slept = p.sleep.usd !== null ? `${usd2(p.sleep.usd)} · ${sleep.disposition} · ${sleep.spend.settlement_state}${p.sleep.closed ? '' : ' · unsettled'}${identity ? ` · ${identity}` : ''}`
    : sleep && sleep.source_status === 'available' ? `unavailable · ${sleep.disposition} · ${sleep.spend.settlement_state}${identity ? ` · ${identity}` : ''}` : SLEEP[sleep ? sleep.source_status : 'not_configured'] || 'unavailable';
  const curatorPart = (part, name) => (!curator ? 'no session recorded' : part.usd === null ? (curated === null ? 'Unavailable' : `none · ${name}`) : usd2(part.usd));
  return html`<${Card} id="kpi-spend" title="Loop spend" big=${p.sum === null ? '—' : `$${p.sum.toFixed(2)}`} sub=${p.sum === null ? 'no provider-reported cost, so no combined figure' : included}
    chips=${html`${p.any && p.partial ? html`<span class="state watch" id="spend-partial" title="Not the whole loop: a part below is unavailable, not attached or not closed">partial</span>` : null}
      ${reported === null ? null : html`<${Pv} source="recorded" detail=${p.source} />`}
      ${p.settled === false ? html`<span class="state watch" title="An actor has not settled or has no trace, its settlement differs from the events read, or a request has no provider price">${p.reflectionRequests ? 'host open' : 'player open'}</span>` : null}
      ${curator && !curator.spend_complete ? html`<span class="state watch">curator incomplete</span>` : null}
      ${p.open ? html`<span class="state watch">unpriced</span>` : null}`}>
    <dl class="kv"><dt>${p.open ? `${p.playerName} subtotal` : p.playerName} <small>provider-reported</small></dt><dd title=${reported === null ? '' : `$${reported}`} data-exact=${reported}>${reported === null ? 'Unavailable' : usd2(reported)}${reported !== null && limit !== null ? ` of ${fmtMoney(limit)}` : ''}</dd></dl>
    ${reported !== null && limit ? html`<progress class="meterbar" max=${limit} value=${Number(reported)} aria-label="Player spend against its limit"></progress>` : null}
    <dl class="kv">${p.reflectionRequests ? html`
        <dt>Player priced subtotal</dt><dd>${usd2(host.player_reported_cost_usd)}</dd>
        <dt>Reflection priced subtotal</dt><dd>${usd2(host.reflection_reported_cost_usd)}</dd>` : null}
      ${p.open ? html`<dt>${s.live ? 'Unpriced or in flight' : 'Unpriced attempts'}</dt><dd>${p.unpriced.player} player${p.reflectionRequests ? ` · ${p.unpriced.reflection} reflection` : ''}${!p.reflectionRequests || p.unpriced.recall ? ` · ${p.unpriced.recall} recall` : ''}
        ${p.open > p.unpriced.player + p.unpriced.reflection + p.unpriced.recall ? ` · ${p.open - p.unpriced.player - p.unpriced.reflection - p.unpriced.recall} unattributed` : ''}</dd>` : null}
      ${reserve?.count > 0 ? html`<dt>Spend reserve</dt><dd>Reached ${plural(reserve.count, 'time')}${reserve.latest ? ` · latest ${usd2(reserve.latest.spent_usd)} spent of ${usd2(reserve.latest.spend_limit_usd)} · ${usd2(reserve.latest.finish_reserve_usd)} finish reserve` : ''}</dd>` : null}
      <dt>Curator ingestion <small>proxy-accounted</small></dt><dd id="spend-ingestion">${curatorPart(p.ingestion, 'no window session')}</dd>
      <dt>Interleaved hygiene <small>proxy-accounted</small></dt><dd id="spend-hygiene">${curatorPart(p.hygiene, 'no hygiene pass')}</dd>
      <dt>Curator total</dt><dd title=${curated === null ? '' : `$${curated}; a charge is the reservation where the actual cost is unknown`} data-exact=${curated}>${!curator ? 'no session recorded' : `${curated === null ? 'Unavailable' : usd2(curated)} · ${curator.sessions_settled}/${curator.sessions_total} settled`}</dd>
      <dt>Sleep consolidation <small>proxy-accounted</small></dt><dd id="spend-sleep" title=${p.sleep.usd === null ? '' : `$${p.sleep.usd}`} data-exact=${p.sleep.usd}>${slept}</dd>
      <dt>Configured-rate estimate</dt><dd>${fmtMoney(s.dollars)}</dd></dl><//>`;
}

function ContextCard({s}) {
  const host = s.host_telemetry;
  if (!host) return html`<${Card} id="kpi-context" title="Context and cuts" big="—" sub="no host trace for this run" />`;
  const t = host.token_summary, cuts = host.context_cuts, waits = host.coverage_waits, d = host.knowledge_deliveries;
  const rescue = (cuts.by_result || {}).rescue || 0;
  const head = d ? d.latest_version : host.knowledge_updates.latest_version;
  return html`<${Card} id="kpi-context" title="Context and cuts" big=${`${kilo(t.p50_prompt_tokens)} tok`} sub=${`p50 prompt · max ${kilo(t.max_prompt_tokens)} · latest ${kilo(t.latest_prompt_tokens)}`} chips=${html`<${Pv} source="recorded" detail="host trace" />`}>
    <dl class="kv">${host.reflection_requests ? html`<dt>Player cache hit share</dt><dd>${pct(t.player_cache_hit_share, 1)}</dd>
      <dt>Reflection cache hit share</dt><dd>${pct(t.reflection_cache_hit_share, 1)}</dd>` : html`<dt>Cache hit share</dt><dd>${pct(t.cache_hit_share, 1)}</dd>`}
      <dt>Applied cuts</dt><dd id="ctx-cuts">${cuts.applied} · ${cuts.applied - (cuts.uncovered_cuts || 0)} covered · ${cuts.uncovered_cuts || 0} uncovered${rescue ? ` · ${rescue} rescue` : ''}</dd>
      ${cuts.held_back ? html`<dt>Held back</dt><dd>${count(cuts.held_back)}</dd>` : null}
      <dt>Coverage waits</dt><dd id="ctx-waits">${waits ? `${count(waits.count)}${waits.count ? ` · longest ${secs(waits.longest_seconds)} · peak ${kilo(waits.peak_tokens)} tok` : ''}${waits.active_count ? ` · ${waits.active_count} holding now` : ''}` : '—'}</dd>
      ${host.tail_notices?.count > 0 ? html`<dt>Tail notices</dt><dd>${count(host.tail_notices.count)}</dd>` : null}
      <dt>Knowledge deliveries</dt><dd id="ctx-deliveries">${d ? count(d.total) : count(host.knowledge_updates.count)}${head ? html` · <a href=${memoryHref(head)}>head ${head}</a>` : null}</dd></dl><//>`;
}

function tierText(counts) {
  const rows = Object.entries(counts || {});
  return rows.length ? rows.map(([tier, n]) => `${tier} ${count(n)}`).join(' · ') : 'none recorded';
}
function RoutingCard({s, tools}) {
  const host = s.host_telemetry, facts = s.facts || {};
  const ends = host ? Object.entries(host.response_by_endpoint) : [];
  const total = ends.reduce((a, e) => a + e[1], 0);
  const input = tools && (tools.tools.find(t => t.tool === 'computer_input') || tools.tools[0]);
  const player = host && host.service_tiers ? host.service_tiers.player : {};
  const curator = s.curator_spend ? s.curator_spend.applied_tiers : null;
  const reflection = host?.reflection_route;
  return html`<${Card} id="kpi-routing" title="Routing and latency" big=${ends.length ? ends[0][0] : facts.provider || '—'}
    sub=${ends.length ? `most responses · ${plural(total, 'response')} · ${plural(ends.length, 'endpoint')}` : 'answering endpoint not recorded'}
    chips=${ends.map(([name, n]) => html`<span class="tag endpoint">${name}: <b class="num">${count(n)}</b></span>`)}>
    <dl class="kv"><dt>Model · effort</dt><dd class="wrapany">${facts.model || '—'} · ${facts.effort || '—'}</dd>
      ${host?.reflection_requests ? html`<dt>Reflection endpoint</dt><dd id="reflection-endpoint">${reflection?.endpoint || 'not recorded'}${!reflection?.endpoint && reflection?.provider ? ` (via ${reflection.provider})` : ''}</dd>
        <dt>Reflection model</dt><dd id="reflection-model">${reflection?.model || 'not recorded'}</dd>` : null}
      <dt>Player tier</dt><dd id="tier-player">${tierText(player)}</dd><dt>Curator tier</dt><dd id="tier-curator">${curator ? tierText(curator) : 'no session recorded'}</dd>
      <dt>Requests</dt><dd>${host ? `${count(host.player_requests)} player${host.recall_requests ? ` · ${count(host.recall_requests)} recall` : ''}${host.reflection_requests ? ` · ${count(host.reflection_requests)} reflection` : ''}` : '—'}</dd>
      <dt>${input ? `${toolLabel(input.tool)} latency` : 'Tool latency'}</dt><dd>${input ? `p50 ${input.p50_ms === null ? '—' : Math.round(input.p50_ms)} · p95 ${input.p95_ms === null ? '—' : Math.round(input.p95_ms)} ms` : '—'}</dd></dl><//>`;
}

const RECEIPT_DISPOSITIONS = {
  incomplete: 'Incomplete', interrupted: 'Interrupted', player_task_complete_unassessed: 'Player reported task complete (unassessed)',
  player_cannot_continue_unassessed: 'Player reported unable to continue (unassessed)',
  player_external_stop_complete_unassessed: 'Player reported external stop complete (unassessed)'
};
const RECEIPT_FIELDS = [['normal_native_exit_zero', 'Normal native exit (code 0)'], ['native_absence_verified', 'Native absence verified'],
  ['deciding_hosts_quiescent', 'Deciding hosts quiescent'], ['input_authority_revoked', 'Input authority revoked']];
const yesNo = v => (v === true ? 'Yes' : v === false ? 'No' : 'Unavailable');
const evaluationNote = s => (s.state === 'final' ? 'final record' : s.live ? 'live' : 'evaluation unfinished');

function CustodyCard({s}) {
  const out = s.outcome || {}, receipt = s.custodian_receipt;
  const verdict = out.lost ? 'lost' : out.died ? 'died' : out.censor_reason ? `censored (${label(out.censor_reason)})` : s.live ? 'running' : 'ended';
  return html`<${Card} id="kpi-custody" title="Custody and outcome" big=${`${fmtH(out.hours)} game h`} sub=${verdict} chips=${html`<${Pv} source="derived" /><span class="tag" id="evaluation-note">${evaluationNote(s)}</span>`}>
    <div class="custodian-receipt">${receipt ? html`<dl class="kv"><dt>Custodian receipt</dt><dd>${RECEIPT_DISPOSITIONS[receipt.outcome] ?? 'Unavailable'}</dd>
      ${RECEIPT_FIELDS.map(([key, text]) => html`<dt>${text}</dt><dd>${yesNo(receipt[key])}</dd>`)}</dl>`
      : html`<p class="note">${s.live ? 'The custodian writes its receipt when the run ends.' : 'Receipt unavailable for this run.'}</p>`}</div>
    <dl class="kv"><dt>Evaluator</dt><dd>core ${s.versions?.core_version ?? '—'} · ${out.outcome ? label(out.outcome) : 'no outcome yet'}${out.episodes ? ` · ${plural(out.episodes, 'episode')}` : ''}</dd></dl><//>`;
}

/* ---------------------------------------------------------------- charts */
function ContextChart({data}) {
  const player = useMemo(() => data.requests.filter(r => (r.purpose === undefined ? !r.is_recall : r.purpose === 'player') && r.prompt_tokens !== null), [data]);
  const cuts = data.cuts.filter(c => c.outcome === 'applied');
  const option = useMemo(() => (player.length ? contextOption(player, cuts, data.coverage_waits || [], data.handoffs || []) : null), [data, store.themeEpoch]);
  const latest = useRef(player);
  latest.current = player;   // the chart outlives a live poll; its click reads the newest requests
  const pick = chart => chart.getZr().on('click', e => {
    const point = chart.convertFromPixel({gridIndex: 0}, [e.offsetX, e.offsetY]);
    if (!point || !latest.current.length) return;
    const row = latest.current[Math.max(0, Math.min(latest.current.length - 1, Math.round(point[0])))];
    if (row.seq !== null) jumpToSeq(row.seq);
  });
  const uncovered = cuts.filter(c => (c.uncovered_turns || 0) > 0 || c.cut_result === 'rescue').length;
  return html`<${Panel} title="Context tokens, coverage holds & cuts" note="per player request · teal: covered cut · amber: uncovered cut · shaded: coverage wait · click to open Watch" span="s7">
    ${option ? html`<${Chart} option=${option} epoch=${`${store.themeEpoch}-${store.runId}`} onReady=${pick} label="Prompt tokens per player request, cached and uncached, with coverage waits, context cuts and handoffs" className="ctxchart" />` : html`<${Insufficient}>No request in this run carries usage.<//>`}
    <p class="note num" id="ctx-legend">${plural(cuts.length, 'applied cut')} (${uncovered} uncovered) · ${plural((data.coverage_waits || []).length, 'coverage wait')} · ${plural((data.handoffs || []).length, 'handoff')}</p>
    ${cuts.length ? html`<details><summary class="note">Context cuts as a table</summary><div class="tall"><${Table} columns=${[{title: 'Step', render: c => (c.seq === null ? '—' : html`#${c.seq}`)}, {title: 'Tokens', num: true, render: c => `${kilo(c.tokens_before)} → ${kilo(c.tokens_after)}`},
      {title: 'Turns cut', num: true, render: c => c.removed_turns ?? '—'}, {title: 'Uncovered', num: true, render: c => c.uncovered_turns ?? '—'}, {title: 'Result', render: c => (c.cut_result ? label(c.cut_result) : '—')}, {title: 'Briefing', num: true, render: c => (c.briefing_tokens === null || c.briefing_tokens === undefined ? '—' : kilo(c.briefing_tokens))}, {title: 'Version', render: c => c.knowledge_version || '—'}]}
      rows=${cuts} onPick=${(i, c) => { if (c.seq !== null) jumpToSeq(c.seq); }} /></div></details>` : null}
    ${data.requests_omitted ? html`<p class="note">${count(data.requests_omitted)} of ${count(data.requests_total)} requests are not drawn.</p>` : null}<//>`;
}

function SpendChart({data}) {
  const option = useMemo(() => (data.requests.length ? spendOption(data.requests, data.spend.spend_limit_usd, data.curator_sessions || []) : null), [data, store.themeEpoch]);
  const reported = data.requests.some(r => r.reported_cost_usd !== null);
  const unpriced = data.requests.filter(r => (reported ? r.reported_cost_usd : r.estimated_dollars) === null).length;
  return html`<${Panel} title="Cumulative spend" note=${reported ? 'provider-reported host requests · curator sessions marked' : 'configured-rate estimate: no provider cost is recorded'} span="s5">
    ${option && !data.requests_omitted ? html`<${Chart} option=${option} epoch=${`${store.themeEpoch}-${store.runId}`} label="Cumulative spend by request, with curator sessions" className="spendchart" />`
      : html`<${Insufficient}>${data.requests_omitted ? 'Not drawn: this run has more requests than the view carries, so a sum would be partial.' : 'No requests recorded.'}<//>`}
    ${unpriced ? html`<p class="note" id="spend-unpriced">${plural(unpriced, 'request')} with no ${reported ? 'provider price' : 'estimate'} ${unpriced === 1 ? 'is' : 'are'} not in this line, so it is a subtotal.</p>` : null}
    ${(data.curator_sessions || []).length ? html`<p class="note">${plural(data.curator_sessions.length, 'curator session')} marked where it started; its cost is in the Loop spend card.</p>` : html`<p class="note">No curator session was recorded for this run.</p>`}<//>`;
}

/** Provider refusals and context-cut overflows the host recorded: classes, codes and counts only, never a message body. */
function HostDiagnostics({data}) {
  const rows = data.host_diagnostics || [];
  if (!rows.length) return null;
  return html`<${Panel} title="Provider refusals & cut overflows" note="recorded by the host; bodies and messages are withheld" span="s12" className="host-diagnostics">
    <${Table} columns=${[{title: 'Step', render: r => (r.seq === null ? '—' : html`#${r.seq}`)},
      {title: 'Event', render: r => (r.event === 'provider-refusal' ? 'Provider refusal' : 'Context cut overflow')}, {title: 'Request', render: r => html`<span class="mono">${r.request_id}</span>`},
      {title: 'Detail', wrap: true, render: r => (r.event === 'provider-refusal'
        ? [r.status === null ? null : `HTTP ${r.status}`, r.refusal_class && label(r.refusal_class), r.provider_name, r.error_code || r.provider_error_code, r.limit_source && `limit ${r.limit_source}`, r.reason && label(r.reason),
          r.stream_start_error ? 'stream start' : null].filter(Boolean).join(' · ') || 'no detail recorded'
        : `${r.from_version ?? '?'} → ${r.to_version ?? '?'} · ${r.omitted_count === null ? 'omitted count unrecorded' : `${count(r.omitted_count)} omitted`}${r.read_id_count === null ? '' : ` · ${plural(r.read_id_count, 'read ID')}`}`)}]}
      rows=${rows} onPick=${(i, r) => { if (r.seq !== null) jumpToSeq(r.seq); }} />
    ${data.host_diagnostics_omitted ? html`<p class="note">${count(data.host_diagnostics_omitted)} earlier events are not listed.</p>` : null}<//>`;
}

function WorkingStateDiagnostics({board, run}) {
  return html`<${Panel} className="working-state-diagnostics" title="Working state" span="s12">
    <dl class="kv"><dt>Reflections in this run</dt><dd>${reflectionsText(board)}</dd></dl>
    <${BoardHistory} run=${run} />
    <${BoardReader} run=${run} /><//>`;
}

function ToolTable({tools}) {
  return html`<${Panel} title="Tool usage" note="volume, speed and failures" span="s12"><${Table} columns=${[{title: 'Tool', render: t => html`${toolLabel(t.tool)} <span class="note mono">${t.tool}</span>`}, {title: 'Calls', num: true, render: t => count(t.calls)},
    {title: 'p50 ms', num: true, render: t => (t.p50_ms === null ? '—' : Math.round(t.p50_ms))}, {title: 'p95 ms', num: true, render: t => (t.p95_ms === null ? '—' : Math.round(t.p95_ms))},
    {title: 'Errors', num: true, key: 'errors'}, {title: 'Refused', num: true, key: 'refused'}, {title: 'Result text', num: true, render: t => bytes(t.result_bytes)}]} rows=${tools.tools} empty="No tool call recorded." /><//>`;
}

/* ---------------------------------------------------------------- findings, readers, metrics */
function Findings({s}) {
  const t0 = runStart();
  // Image evictions are many and routine; they are not findings a person follows.
  const findings = (s.findings || []).filter(f => f.kind !== 'context_eviction' && f.wall !== null);
  return html`<${Panel} title="Findings" note="newest first, up to 100 · open one in Watch" span="s7">
    ${findings.length ? html`<ul class="feed tall" id="findings">${findings.map(f => html`<li><button type="button" data-jump=${f.seq_start} onClick=${() => jumpToSeq(f.seq_start)}>
      <span class="t">${mmss(Math.max(0, f.wall - t0))}</span><span>${findingText(f)}</span><${Pv} source=${f.source} detail=${f.confidence ? pct(f.confidence) : ''} /></button>
      ${f.seq_start === null || f.seq_start === undefined ? null : html`<a class="note" data-finding-route=${f.seq_start} href=${`#watch?run=${encodeURIComponent(store.runId)}&step=${f.seq_start}`}>Open step ${f.seq_start} in Watch</a>`}</li>`)}</ul>` : html`<div class="insuf" id="findings">No findings recorded for this run.</div>`}<//>`;
}

function ReaderCoverage({s}) {
  return html`<${Panel} title="Reader coverage" note="how often each reader produced a value, and its held-out validation" span="s12">
    <${Table} columns=${[{title: 'Reader', key: 'reader'}, {title: 'Coverage', num: true, render: r => pct(r.coverage, 1)}, {title: 'Frames', num: true, render: r => `${trim(r.count)}/${trim(r.denominator)}`},
      {title: 'Held-out', num: true, render: r => (r.validation ? `${pct(r.validation.accuracy, 1)} of ${r.validation.n} · floor ${pct(r.validation.floor, 1)}` : '—')},
      {title: 'Status', render: r => (r.validation ? html`<span class="state ${r.validation.pass === true ? 'clear' : 'watch'}">${r.validation.pass === true ? 'passes' : r.validation.pass === false ? 'below floor' : 'unmeasured'}</span>` : html`<span class="note">not validated</span>`)}]} rows=${s.reader_coverage || []} empty="No reader coverage recorded." /><//>`;
}

const GROUPS = {survival: 'Survival', custody: 'Custody', pace: 'Pace and game time', stall: 'Stalls', mode: 'Mode', host: 'Host and spend', input: 'Input',
  knowledge: 'Knowledge', context: 'Context', agenda: 'Agenda (archived)', working_state: 'Working state', source: 'Source reads', memory: 'Memory (archived)', handoff: 'Handoffs',
  programs: 'Programs (archived)', tools: 'Tool calls', needs: 'Needs', lineage: 'Lineage', run: 'Run losses'};
/** One metric's value as words. A recorded object is read for its value, never shown as JSON. */
export function metricText(m) {
  const v = m.value;
  if (v && typeof v === 'object' && !Array.isArray(v)) {
    if (typeof v.calls === 'number') return `${v.calls} calls, ${v.refused} refused, ${v.errors} errors`;
    if ('value' in v) {
      const rest = Object.entries(v).filter(([k, x]) => k !== 'value' && x !== null && x !== 0 && x !== undefined);
      const main = v.value === null ? 'none' : typeof v.value === 'number' ? metricNumber(v.value) : plainValue(v.value);
      return rest.length ? `${main} (${rest.map(([k, x]) => `${label(k)} ${plainValue(x)}`).join(', ')})` : main;
    }
    if (typeof v.hours === 'number') return `${metricNumber(v.hours)} h · ${label(v.outcome || 'outcome unrecorded')}`;
  }
  const n = scalar(v);
  if (n === null) return plainValue(v);
  return typeof v === 'boolean' ? (v ? 'yes' : 'no') : metricNumber(n);
}
const metricNumber = n => (Math.abs(n) >= 100 ? count(Math.round(n)) : trim(+n.toFixed(3)));
const metricNote = m => [m.count !== null && m.count !== undefined ? `n ${trim(m.count)}${m.denominator ? `/${trim(m.denominator)}` : ''}` : '', m.missing ? (typeof m.missing === 'number' ? `${trim(m.missing)} missing` : (/missing/i.test(label(m.missing)) ? label(m.missing) : `missing: ${label(m.missing)}`)) : ''].filter(Boolean).join(' · ');

function Metrics({s}) {
  const labels = s.labels || {}, facts = s.facts || {};
  const groups = new Map();
  for (const m of s.metrics || []) {
    if (m.name === 'reader.coverage' || m.name === 'ladder.reached') continue;
    const title = GROUPS[m.name.split('.')[0]] || label(m.name.split('.')[0]);
    if (!groups.has(title)) groups.set(title, []);
    groups.get(title).push(m);
  }
  return html`<${Panel} title="Run facts" note=${evaluationNote(s)} span="s4"><dl class="kv"><dt>Run</dt><dd>${shortId(s.run)}</dd><dt>Decisions</dt><dd>${s.decisions ?? '—'} <${Pv} source="recorded" /></dd><dt>Episodes</dt><dd>${(s.outcome || {}).episodes ?? '—'}</dd>
      <dt>Arm · start</dt><dd>${labels.arm || '—'} · ${labels.start || '—'}</dd><dt>Scenario</dt><dd>${labels.scenario || '—'}</dd><dt>Source commit</dt><dd>${String(facts.source_commit || '').slice(0, 7) || '—'}</dd>
      <dt>Evaluator</dt><dd>core ${s.versions?.core_version} · ${s.versions?.binding_id} ${s.versions?.binding_version}</dd></dl><//>
    ${[...groups.entries()].map(([name, list]) => html`<${Panel} title=${name} span="s4"><dl class="kv metrics">${list.map(m => html`<dt>${label(m.name.split('.').slice(1).join('.'))}${m.key ? ` · ${label(m.key)}` : ''} <${Pv} source=${m.source} /><${Unvalidated} metric=${m} /></dt>
      <dd title=${metricNote(m)}>${metricText(m)} <span class="note sub">${metricNote(m)}</span></dd>`)}</dl><//>`)}
    <${Panel} title="Milestone ladder" note=${s.ladder ? `highest reached: ${label(s.ladder.highest || 'none')}` : ''} span="s12">
      <${Table} columns=${[{title: 'Milestone', render: r => label(r.id)}, {title: 'Status', render: r => label(r.status)}, {title: 'Evidence', render: r => html`<${Pv} source=${r.evidence} />`},
        {title: 'At decision', num: true, render: r => (r.clocks ? r.clocks.decision : '—')}, {title: '$', num: true, render: r => (r.clocks ? fmtMoney(r.clocks.dollars) : '—')}]}
        rows=${s.ladder ? s.ladder.rungs || [] : []} empty="No ladder recorded." /><//>`;
}

/* ---------------------------------------------------------------- calls and requests */
const PAGE = 50;
function Calls({run, tools}) {
  const [tool, setTool] = useState('');
  const [status, setStatus] = useState('');
  const [after, setAfter] = useState(0);
  const [pick, setPick] = useState(null);
  const calls = useView(`${runPath(run, 'calls')}?tool=${encodeURIComponent(tool)}&status=${encodeURIComponent(status)}&after=${after}&limit=${PAGE}`);
  const option = useMemo(() => transitionsOption(tools.tools || [], tools.transitions || [], toolLabel), [tools, store.themeEpoch]);
  const list = calls.data ? calls.data.items || [] : [];
  const chosen = pick === null ? null : list[pick];
  const refilter = f => { f(); setAfter(0); setPick(null); };
  return html`<${Panel} title="Calls" note=${`${PAGE} a page · open a call to see the frame it produced`} span="s7">
      <div class="filters"><label>Tool <select aria-label="Tool filter" value=${tool} onChange=${e => refilter(() => setTool(e.target.value))}><option value="">all</option>${tools.tools.map(t => html`<option value=${t.tool}>${toolLabel(t.tool)}</option>`)}</select></label>
        <label>Status <select aria-label="Status filter" value=${status} onChange=${e => refilter(() => setStatus(e.target.value))}><option value="">all</option><option value="ok">ok</option><option value="error">error</option><option value="refused">refused</option></select></label></div>
      ${calls.data ? html`<div class="tall calls"><${Table} columns=${[{title: 'Decision', num: true, key: 'decision'}, {title: 'Tool', render: c => toolLabel(c.tool)}, {title: 'Status', key: 'status'}, {title: 'ms', num: true, render: c => (c.latency_ms === null ? '—' : Math.round(c.latency_ms))}, {title: 'Result', num: true, render: c => bytes(c.result_bytes)}]}
        rows=${list} onPick=${i => setPick(i)} selected=${pick} empty="No calls match." /></div>
        <p class="pager" id="calls-pager"><button type="button" class="btn" disabled=${after === 0} onClick=${() => { setPick(null); setAfter(Math.max(0, after - PAGE)); }}>Previous</button>
          <span class="note num">from ${count(after + 1)}</span><button type="button" class="btn" disabled=${calls.data.next === null || calls.data.next === undefined} onClick=${() => { setPick(null); setAfter(calls.data.next); }}>Next</button></p>` : html`<${Waiting} store=${store} what="calls" error=${calls.error} />`}
      ${chosen && chosen.step && chosen.step.source_id ? html`<div class="frame small"><img src=${framePath(run, chosen.step.source_id)} alt=${`Frame produced by decision ${chosen.decision}`} /><span class="src">step ${chosen.step.seq} · viewer frame</span></div>
        <p><button type="button" class="btn" onClick=${() => jumpToSeq(chosen.step.seq)}>Open step ${chosen.step.seq} in Watch</button></p>` : chosen ? html`<${Insufficient}>This call produced no step.<//>` : null}<//>
    <${Panel} title="What follows what" note="tool transitions within each actor · diagonal = repeats" span="s5">
      ${(tools.transitions || []).length ? html`<${Chart} option=${option} epoch=${store.themeEpoch} label="Tool transition matrix" className="trans" />` : html`<${Insufficient}>No transitions recorded.<//>`}<//>`;
}

/** The costliest requests, ranked by the viewer over every request before any thinning for the charts. */
function Requests({run, data}) {
  const [sel, setSel] = useState(null);
  const cost = r => (r.reported_cost_usd !== null ? Number(r.reported_cost_usd) : r.estimated_dollars);
  const top = data.top_costliest || [];
  const row = top.find(r => r.index === sel) || top[0];
  if (!row) return html`<${Panel} title="Top costliest requests" span="s12"><${Insufficient}>No priced request recorded.<//><//>`;
  return html`<${Panel} title="Top costliest requests" note=${`ranked over all ${count(data.requests_total)} requests · select one to inspect its context`} span="s6">
      <div id="top-costliest"><${Table} columns=${[{title: 'Request', render: r => r.request_id}, {title: 'Purpose', render: r => r.purpose ? label(r.purpose) : '—'}, {title: 'Step', num: true, render: r => (r.seq === null ? '—' : `#${r.seq}`)}, {title: 'Prompt', num: true, render: r => kilo(r.prompt_tokens)}, {title: 'Cache write', num: true, render: r => kilo(r.cache_write)},
        {title: 'Cost', num: true, render: r => `$${cost(r).toFixed(4)}`}, {title: 'Basis', render: r => html`<${Pv} source="recorded" detail=${r.reported_cost_usd !== null ? 'provider' : 'configured rate'} />`}]}
        rows=${top} onPick=${(i, r) => setSel(r.index)} selected=${top.findIndex(r => r.index === row.index)} /></div><//>
    <${Panel} title=${`Context of ${row.request_id}`} note=${`actor ${shortId(row.actor)}`} span="s6"><${RequestContext} key=${`${row.actor}-${row.request_id}`} run=${run} requestId=${row.request_id} actor=${row.actor} /><//>`;
}

/* ---------------------------------------------------------------- the tab */
export function Diagnostics({section}) {
  const run = store.runId, s = store.summary;
  const live = !!(s && s.live);
  const telemetry = useView(run ? runPath(run, 'telemetry') : null, live ? 5000 : 0);
  const tools = useView(run ? runPath(run, 'tools') : null, live ? 10000 : 0);
  const ready = !!s;
  useEffect(() => {   // the Pause badge in the bar links here
    const box = section === 'pause' && document.querySelector('.pausebox');
    if (box) box.scrollIntoView({block: 'center'});
  }, [section, ready]);
  if (!run || !s) return html`<section class="grid" data-view="diagnostics" aria-label="Diagnostics"><${Panel} title="Diagnostics" span="s12"><${Waiting} store=${store} what="the run summary" /><//></section>`;
  return html`<section class="grid" data-view="diagnostics" aria-label="Diagnostics">
    <${PauseConditions} summary=${s} />
    <div class="kpis s12"><${SpendCard} s=${s} /><${ContextCard} s=${s} /><${RoutingCard} s=${s} tools=${tools.data} /><${CustodyCard} s=${s} /></div>
    ${telemetry.data ? html`<${ContextChart} data=${telemetry.data} /><${SpendChart} data=${telemetry.data} /><${HostDiagnostics} data=${telemetry.data} />` : html`<${Panel} title="Telemetry" span="s12"><${Waiting} store=${store} what="request telemetry" error=${telemetry.error} /><//>`}
    ${tools.data ? html`<${ToolTable} tools=${tools.data} />` : html`<${Panel} title="Tool usage" span="s12"><${Waiting} store=${store} what="tool statistics" error=${tools.error} /><//>`}
    <${GameState} summary=${s} span="s5" /><${Findings} s=${s} />
    ${s.working_state ? html`<${WorkingStateDiagnostics} board=${s.working_state} run=${run} key=${run} />` : null}
    <${Disclosure} id="more-requests" title="Top costliest requests and their context" open=${section === 'requests'}>${() => (telemetry.data ? html`<${Requests} run=${run} data=${telemetry.data} key=${run} />` : html`<${Waiting} store=${store} what="requests" error=${telemetry.error} />`)}<//>
    <${Disclosure} id="more-calls" title="Tool calls and transitions" open=${section === 'calls'}>${() => (tools.data ? html`<${Calls} run=${run} tools=${tools.data} key=${run} />` : html`<${Waiting} store=${store} what="tool calls" error=${tools.error} />`)}<//>
    <${Disclosure} id="more-metrics" title="All metrics and the milestone ladder" note="with their provenance, n and missing data" open=${section === 'metrics'}>${() => html`<${Metrics} s=${s} />`}<//>
    <${Disclosure} id="more-readers" title="Reader coverage and validation" note="values from a reader below its floor are provisional" open=${section === 'readers'}>${() => html`<${ReaderCoverage} s=${s} />`}<//></section>`;
}
