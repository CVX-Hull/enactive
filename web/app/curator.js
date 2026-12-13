// Curator: what the live curator did for this run. Its runner's coverage, what it spent by kind of session
// and tier, the health of its interleaved hygiene, every session it ran with a drawer for one, and the run's own gate
// verdicts and drafts.
import {html, useEffect, useRef, useState, Panel, Pv, Waiting, Insufficient, Disclosure, Table, count, label, plural, pct, secs, usd2, bytes} from './ui.js';
import {store, runPath, useView} from './data.js';
import {EditorialSummary, resolutionText, RunnerDetail, RUNNER_STATES, RUNNER_STATUS, known} from './records.js';

const KINDS = {admission: 'Window', hygiene: 'Hygiene'};
const isNumber = v => typeof v === 'number' && Number.isFinite(v);
/** Links name their run, so one opened from another run's page or a pasted URL shows the run it describes. */
const runQuery = () => (store.runId ? `run=${encodeURIComponent(store.runId)}&` : '');
const versionLink = v => (v && v !== 'unknown' ? html`<a href=${`#memory?${runQuery()}version=${encodeURIComponent(v)}`}>${v} → Memory</a>` : html`<span>${v === null ? 'none' : 'unknown'}</span>`);

const digest = v => (v ? html`<span title=${v}>${v.slice(0, 12)}…</span>` : 'none');
const wall = v => (isNumber(v) ? new Date(v * 1000).toISOString().replace('.000Z', 'Z') : 'unknown');
const ratio = v => (isNumber(v) ? `${(v * 100).toFixed(2)}%` : 'none');

/** One rolling Sleep summary (`sleep-consolidation/2`), read-only: the closed Wake segment it consolidated, its
 *  disposition, the operational-notes compare-and-swap and its token totals. A summary refused before Sleep began
 *  carries no Sleep identity and no token totals. Sleep spend is the host-reported amount, charged to the shared envelope and never part of a run's player + curator subtotal. */
function SleepReceipt({sleep}) {
  if (sleep.source_status !== 'available') {
    return html`<p class="note" id="cur-sleep-none">${sleep.source_status === 'not_configured' || sleep.source_status === 'other_run' ? 'No summary for this run is attached: Sleep consolidation is recorded outside the run.' : `Summary ${label(sleep.source_status)}.`}</p>`;
  }
  const {wake_segment: segment, notes, tokens} = sleep;
  const [first, last] = segment.op_seq_range, [from, to] = segment.attempt_range;
  return html`<dl class="kv" id="cur-sleep-receipt">
    <dt>Disposition</dt><dd>${sleep.disposition}${sleep.reason ? ` · ${label(sleep.reason)}` : ''}</dd>
    <dt>Wake segment</dt><dd id="cur-sleep-segment">operations ${first}–${last} · ${to < from ? 'no foreground attempt' : `attempts ${from}–${to}`}</dd>
    <dt>Operational notes</dt><dd>${digest(notes.base_sha256)} → ${digest(notes.published_sha256)}${notes.cursor_before === null ? '' : ` · cursor ${notes.cursor_before}`}</dd>
    <dt>Pinned inputs</dt><dd>${digest(sleep.pinned_inputs_sha256)}</dd>
    ${tokens ? html`<dt>Wake tokens</dt><dd>foreground ${count(tokens.wake_foreground_tokens)}${tokens.wake_usage_complete ? '' : ' (incomplete)'}</dd>
    <dt>Sleep tokens</dt><dd>${count(tokens.sleep_tokens)} · ${plural(tokens.sleep_attempts, 'attempt')} · ${plural(tokens.sleep_retries, 'retry')} · ${plural(tokens.sleep_rejections, 'rejection')}${tokens.sleep_usage_complete ? '' : ' · incomplete'}</dd>
    <dt>RSI Tax</dt><dd id="cur-sleep-tax">${tokens.rsi_tax_ratio === null || tokens.rsi_tax_ratio === undefined ? 'observed unavailable' : `observed ${ratio(tokens.rsi_tax_ratio)}`} of a ${ratio(tokens.rsi_tax_limit_ratio)} limit · budget ${count(tokens.rsi_tax_budget_tokens)} tokens · ${tokens.rsi_tax_within_budget ? 'within budget' : 'over budget'}</dd>`
      : html`<dt>Tokens</dt><dd>none: refused before Sleep began</dd>`}
    <dt>Sleep spend <small>host-reported, shared envelope</small></dt><dd id="cur-sleep-spend" title=${sleep.spend_usd ?? ''}>${sleep.spend_usd == null ? 'unavailable' : usd2(sleep.spend_usd)}</dd>
    <dt>Ran</dt><dd>${wall(sleep.started_wall)} → ${wall(sleep.ended_wall)}</dd></dl>`;
}

function Stat({name, children, id}) {
  return html`<div class="stat" id=${id}><span class="name">${name}</span><span class="val num">${children}</span></div>`;
}

/** Card 1: the runner's state, how far its coverage trails the settled prefix, and the versions it has published. */
function RunnerCard({runner}) {
  const s = runner.status;
  if (!s) return html`<section class="kpi panel interp" id="cur-runner" aria-label="Coverage and runner"><h3>Coverage & runner</h3><div class="big">—</div>
    <p class="note" data-runner-status>Status file: ${RUNNER_STATUS[runner.source_status] || 'state unknown.'}</p></section>`;
  const latest = typeof s.latest_version === 'number' ? `v${s.latest_version}` : s.latest_version;
  return html`<section class="kpi panel interp" id="cur-runner" aria-label="Coverage and runner"><h3>Coverage & runner</h3>
    <div class="big">${RUNNER_STATES[s.state] || 'state unknown'}</div><div class="sub">${s.status_schema}</div>
    <dl class="kv"><dt>Examined</dt><dd>${known(s, 'examined_ops')} operations</dd><dt>Unexamined</dt><dd>${known(s, 'unexamined_ops')} operations</dd>
      <dt>Latest version</dt><dd>${versionLink(latest)}</dd><dt>Publications</dt><dd>${known(s, 'publication_count')}</dd>
      <${RunnerDetail} data=${runner} compact /></dl></section>`;
}

function LatestPoll({read}) {
  const poll = read.status;
  if (!poll) return html`<p class="note" data-poll-status=${read.source_status}>Poll ${label(read.source_status)}.</p>`;
  const {decision, demand, coverage_delivery: delivery} = poll;
  const stages = [
    ['confirmed_wall', 'Runner confirmation'], ['export_ready_wall', 'Export ready'],
    ['driver_list_ready_wall', 'Driver list ready'], ['host_staged_wall', 'Host staged'],
    ['host_adopted_wall', 'Host adopted'], ['host_refused_wall', 'Host refused'],
    ['restore_wall', 'Runner restore'], ['restore_list_ready_wall', 'Restore list ready'], ['host_restored_wall', 'Host restored'],
  ];
  return html`<dl class="kv" data-poll-id=${poll.poll_id}>
    <dt>Decision</dt><dd data-poll-decision=${decision.disposition}>${label(decision.disposition)}
      ${decision.leading_actor ? ` · ${decision.leading_actor} · ${decision.leading_run_length} operations` : ''}
      ${` · thresholds ${decision.regular_threshold} regular / ${decision.demand_threshold} demand`}
      ${decision.actor_ended === true ? ' · actor ended' : ''}${decision.window_label ? ` · ${decision.window_label}` : ''}</dd>
    <dt>Cut demand</dt><dd data-poll-demand=${demand.disposition}>${label(demand.disposition)}
      ${demand.actor && demand.actor !== 'unknown' ? ` · ${demand.actor} · ${demand.request_id} · generation ${demand.demand_generation}` : ''}
      ${isNumber(demand.armed_wall) ? ` · armed ${wall(demand.armed_wall)} · first published ${wall(demand.first_published_wall)} · refreshed ${wall(demand.refreshed_wall)}` : ''}</dd>
    ${delivery && delivery !== 'unknown' ? html`
      <dt>Coverage endpoint</dt><dd data-poll-endpoint=${delivery.operation_id || ''}>${[delivery.actor_id, delivery.version, delivery.operation_id].filter(Boolean).join(' · ') || 'unavailable'}</dd>
      ${stages.filter(([key]) => isNumber(delivery[key])).map(([key, name]) => html`<dt>${name}</dt><dd data-coverage-milestone=${key} data-wall=${delivery[key]}>${wall(delivery[key])}
        ${key === 'host_adopted_wall' && delivery.host_adopted_request_id ? ` · ${delivery.host_adopted_request_id} · ${delivery.ops_uncovered_at_request_start} uncovered operations` : ''}
        ${key === 'host_refused_wall' && delivery.host_refusal_reason ? ` · ${label(delivery.host_refusal_reason)}` : ''}</dd>`)}` : null}
  </dl>`;
}

/** Card 2: ingestion against interleaved hygiene, the tiers sessions ran at, and flex deferrals; limits when recorded. */
function SpendCard({spend}) {
  const tiers = spend ? Object.entries(spend.applied_tiers || {}) : [];
  return html`<section class="kpi panel interp" id="cur-spend" aria-label="Spend and tier"><h3>Spend & tier</h3>
    <div class="big num">${spend ? usd2(spend.spent_usd) : '—'}</div><div class="sub">${spend ? `host-reported · ${spend.sessions_settled}/${spend.sessions_total} settled` : 'no curator session recorded'}</div>
    ${spend ? html`<div class="chips">${spend.spend_complete ? html`<${Pv} source="recorded" detail="session summaries" />` : html`<span class="state watch">incomplete</span>`}</div>
    <dl class="kv"><dt>Ingestion</dt><dd>${usd2(spend.ingestion_usd)} · ${plural(spend.ingestion_sessions, 'session')}</dd>
      <dt>Interleaved hygiene</dt><dd>${usd2(spend.hygiene_usd)} · ${plural(spend.hygiene_sessions, 'session')}</dd>
      <dt>Hygiene share</dt><dd id="cur-hygiene-share">${spend.hygiene_share == null
        ? `${count(spend.hygiene_sessions)} / ${count(spend.sessions_total)} recorded sessions` : pct(spend.hygiene_share, 1)}</dd>
      <dt>Tiers applied</dt><dd>${tiers.length ? tiers.map(([t, n]) => `${t} ${n}`).join(' · ') : 'none recorded'}</dd>
      <dt>Flex 429 deferrals</dt><dd>${spend.deferrals === null || spend.deferrals === undefined ? 'unknown' : `${count(spend.deferrals)}${spend.deferrals_complete === false ? ' (partial)' : ''}`}</dd></dl>` : null}
  </section>`;
}

/** Card 3: interleaved hygiene passes, their failures, and their per-pass watch where the runner recorded one. */
function HygieneCard({spend, sessions, runner}) {
  const s = runner.status;
  const passes = sessions.filter(r => r.session_kind === 'hygiene');
  const failed = spend && typeof spend.hygiene_failed === 'number'
    ? spend.hygiene_failed
    : passes.filter(r => !r.flex_deferred && (r.session_state === 'failed' || r.session_state === 'aborted'
      || (r.host_end?.ok === false && !(r.session_state === 'sealed' && r.host_end?.reason === 'request-limit')))).length;
  const hygiene = s && s.hygiene && s.hygiene !== 'unknown' ? s.hygiene : null;
  const breaker = s && s.rate_breaker && s.rate_breaker !== 'unknown' ? s.rate_breaker : null;
  return html`<section class="kpi panel interp" id="cur-hygiene" aria-label="Hygiene health"><h3>Hygiene health</h3>
    <div class="big num" id="cur-hygiene-passes">${(n => `${count(n)} ${n === 1 ? 'pass' : 'passes'}`)(spend ? spend.hygiene_sessions : passes.length)}</div>
    <div class="sub">${failed} hygiene failed in all</div>
    <dl class="kv">${hygiene ? html`<dt>State</dt><dd>${known(hygiene, 'state')}</dd><dt>Last version</dt><dd>${hygiene.last_version === null ? 'none' : known(hygiene, 'last_version')}</dd>
        <dt>Windows pending</dt><dd>${known(hygiene, 'pending_count')}</dd>` : html`<dt>Watch</dt><dd>not recorded</dd>`}
      <dt>Rate breaker</dt><dd>${breaker ? `${known(breaker, 'state')} · ${known(breaker, 'failures')} consecutive ingestion failures` : 'unknown'}</dd></dl></section>`;
}

// A missing summary can still arrive only while the run is live and the curator runner has not stopped or ended.
const runnerActive = runner => !['stopped', 'ended', 'failed', 'error'].includes(runner?.status?.state);
const canAwaitSummary = (live, runner) => Boolean(live) && runnerActive(runner);
const windowText = (r, awaitSummary = false) => (r.window && r.window !== 'unknown'
  ? `actor ${String(r.window.actor || '—').slice(0, 8)} · steps ${r.window.first ?? '—'}–${r.window.last ?? '—'}`
  : r.summary_present === false ? (awaitSummary && !r.settled ? 'window pending' : 'summary missing')
  : r.settled === false ? (awaitSummary ? 'window pending' : 'window unrecorded')
  : 'text only');
const verdictText = v => (v && v.total ? [v.published && `${v.published} published`, v.rejected && `${v.rejected} rejected`, v.unchanged && `${v.unchanged} unchanged`].filter(Boolean).join(' · ') : 'none');
const draftText = d => (d ? [d.created && `${d.created} new`, d.renewed && `${d.renewed} renewed`, d.refused && `${d.refused} refused`].filter(Boolean).join(' · ') || 'none' : '—');
const outcomeText = r => (r.host_end ? `${label(r.host_end.reason || 'ended')}${r.host_end.ok === false ? ' (failed)' : ''}` : r.session_state ? label(r.session_state) : '—');
const statusText = r => (r.model_status || []).length ? [...new Set(r.model_status)].join(' · ') : '—';
const escalationText = reason => reason === 'consecutive-flex-deferrals' ? 'Consecutive Flex deferrals' : label(reason);

function SessionsTable({sessions, selected, open, omitted, awaitSummary}) {
  // A session keeps its place when its summary arrives and its row ID changes from `group:label` to the sealed session ID.
  const isSelected = r => selected !== null && selected !== undefined && (selected === r.id || selected === r.key);
  if (!sessions.length) return html`<${Insufficient}>No curator session was recorded for this run.<//>`;
  return html`<div class="scroll"><table class="data" id="cur-sessions"><thead><tr><th>Session</th><th>Kind</th><th>Window</th><th class="num">Duration</th><th class="num">Cost</th><th>Tier</th><th>HTTP</th><th>Verdicts</th><th>Drafts</th><th>Outcome</th></tr></thead>
    <tbody>${sessions.map(r => html`<tr class=${isSelected(r) ? 'sel' : ''} data-session=${r.id} data-session-poll=${r.poll_id}>
      <td><button type="button" class="link" aria-pressed=${isSelected(r)} onClick=${() => open(r.id)}>${r.label || r.id}</button>${r.poll_id ? html` <small>Poll ${r.poll_id}</small>` : null}</td>
      <td><span class=${`kindbadge ${r.session_kind || 'unknown'}`}>${KINDS[r.session_kind] || 'unknown'}</span></td><td>${windowText(r, awaitSummary)}</td>
      <td class="num">${secs(r.wall_seconds)}</td><td class="num">${usd2(r.cost_usd)}${r.settled ? '' : html` <span class="state watch">open</span>`}</td>
      <td>${(r.applied_service_tiers || []).join(', ') || r.requested_service_tier || '—'}
        ${r.escalation_reason ? html` <span class="tag" title=${escalationText(r.escalation_reason)}>Escalated</span>` : null}
        ${r.deferrals ? html` <span class="tag defer">${plural(r.deferrals, 'deferral')}</span>` : null}</td>
      <td class="num">${statusText(r)}</td><td>${verdictText(r.verdicts_summary)}</td><td>${draftText(r.drafts_summary)}</td><td>${outcomeText(r)}</td></tr>`)}</tbody></table></div>
    ${omitted ? html`<p class="note">${count(omitted)} earlier sessions are not listed.</p>` : null}`;
}

const DRAFT_ACTIONS = ['created', 'renewed', 'refused'];

/** One session's recorded figures from its curator-host summary, fetched when it is opened. */
function SessionDrawer({run, id, close, awaitSummary}) {
  const box = useRef(null);
  // Polled only while the run and curator runner can still write updates for this session; a stopped run or settled
  // session with a stopped runner is read once.
  const [pending, setPending] = useState(false);
  const pollMs = awaitSummary && pending ? 5000 : 0;
  const {data, error} = useView(runPath(run, `curator/session/${encodeURIComponent(id)}`), pollMs);
  useEffect(() => {
    const s = data && data.session;
    setPending(!!(s && awaitSummary && (s.settled === false || s.summary_present === false)));
  }, [data, awaitSummary]);
  useEffect(() => { if (box.current) box.current.querySelector('.drawerclose').focus(); }, [id]);
  useEffect(() => {
    const onKey = event => { const sheet = document.getElementById('sheet'); if (event.key === 'Escape' && !event.defaultPrevented && !(sheet && !sheet.hidden)) { event.preventDefault(); close(); } };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [close]);
  const s = data && data.session;
  return html`<aside class="drawer curdrawer" id="cur-session-drawer" ref=${box} role="dialog" aria-modal="false" aria-label="Curator session">
    <header><h2>${s ? s.label || s.id : id}</h2><span class="note">${s ? KINDS[s.session_kind] || 'session' : ''}</span><span class="gap"></span>
      <button type="button" class="btn drawerclose" aria-label="Close the session" onClick=${close}>Close</button></header>
    <div class="drawerbody">${!s ? html`<${Waiting} store=${store} what="the session" error=${error} />` : html`
      <section><h3>Session <${Pv} source="recorded" /></h3><dl class="kv wide"><dt>Session ID</dt><dd class="mono wrapany">${s.session_id || '—'}</dd>
        <dt>Kind</dt><dd>${KINDS[s.session_kind] || 'not recorded'}</dd><dt>Window</dt><dd>${windowText(s, awaitSummary)}</dd><dt>Started</dt><dd>${wall(s.started_wall)}</dd><dt>Duration</dt><dd>${secs(s.wall_seconds)}</dd>
        <dt>Cost</dt><dd>${usd2(s.cost_usd)}</dd><dt>Settled</dt><dd>${s.settled ? 'yes' : 'no'}</dd>
        ${s.requested_service_tier ? html`<dt>Requested tier</dt><dd>${s.requested_service_tier}</dd>` : null}
        ${s.applied_service_tiers?.length ? html`<dt>Applied tiers</dt><dd>${s.applied_service_tiers.join(', ')}</dd>` : null}
        ${s.escalation_reason ? html`<dt>Escalation reason</dt><dd>${escalationText(s.escalation_reason)}</dd>` : null}
        <dt>Published</dt><dd>${s.published_before || '—'} → ${s.published_after ? versionLink(s.published_after) : '—'}</dd><dt>HTTP</dt><dd>${statusText(s)}</dd><dt>Outcome</dt><dd>${outcomeText(s)}</dd></dl></section>
      <section id="cur-session-tokens"><h3>Tokens</h3><dl class="kv">${Object.entries(s.tokens || {}).map(([k, v]) => html`<dt>${label(k)}</dt><dd>${count(v)}</dd>`)}</dl></section>
      <section><h3>Tool calls</h3><dl class="kv"><dt>Calls</dt><dd>${count(s.tool_calls.count)}</dd><dt>Failed</dt><dd>${count(s.tool_calls.failed)}</dd><dt>Result bytes</dt><dd>${bytes(s.tool_calls.bytes)}</dd>
        ${Object.entries(s.tool_calls.by_name || {}).map(([n, c]) => html`<dt>${label(n)}</dt><dd>${count(c)}</dd>`)}</dl></section>
      <section><h3>Sandbox</h3><dl class="kv"><dt>Stopped</dt><dd>${label(s.sandbox.stopped || 'unrecorded')}</dd><dt>Seconds</dt><dd>${secs(s.sandbox.seconds)}</dd>
        <dt>Peak memory</dt><dd>${bytes(s.sandbox.peak_memory_bytes)}</dd><dt>Return code</dt><dd>${s.sandbox.returncode ?? '—'}</dd><dt>Survivors</dt><dd>${s.sandbox.survivors ? s.sandbox.survivors.length : '—'}</dd></dl></section>
      <section><h3>Verdicts</h3>${s.verdicts.length ? html`<ul class="plain">${s.verdicts.map(v => html`<li class="wrapany"><b>${label(v.status || 'unknown')}</b> ${label(v.operation || '')}
        ${v.submission ? ` · ${v.submission}` : ''}${v.version ? html` · ${v.status === 'published' ? versionLink(v.version) : v.version}` : null}
        ${v.diagnostics.length ? html`<p class="note">${v.diagnostics.join(' · ')}</p>` : null}</li>`)}</ul>` : html`<p class="note">No verdicts recorded.</p>`}</section>
      <section><h3>Drafts</h3>${DRAFT_ACTIONS.some(k => s.drafts[k]?.length)
        ? html`<ul class="plain">${DRAFT_ACTIONS.flatMap(k => (s.drafts[k] || []).map(d => html`<li class="wrapany"><b>${label(k)}</b>
          ${` · ${typeof d === 'string' ? d : d?.id || d?.draft_id || 'Draft ID not recorded'}`}${d?.reason ? ` · ${label(d.reason)}` : ''}</li>`))}</ul>`
        : html`<p class="note">No draft activity recorded.</p>`}</section>
      <${EditorialSummary} resolutions=${s.hint_resolutions} delayed=${s.delayed_outcomes} />
      <section id="cur-broker"><h3>Broker refusals</h3>${s.broker_refusals?.length
        ? html`<p class="wrapany">${s.broker_refusals.map(label).join(' · ')}</p>` : html`<p class="note">No broker refusal recorded.</p>`}</section>
      ${s.response_errors?.length ? html`<section><h3>Response errors</h3><ul class="plain">${s.response_errors.map(error => html`<li class="wrapany">${responseErrorText(error)}</li>`)}</ul></section>` : null}`}</div></aside>`;
}

const responseErrorText = error => [error.code, error.type].filter(value => value != null).join(' / ');

function GateRows({gates, drafts, sessionVerdicts, sessionDrafts}) {
  const counts = sources => `Filtered to this run's sessions (${count(sources.total)} of ${count(sources.total_lineage)} lineage total)`;
  return html`<${Panel} title="Gate verdicts" note=${gates.source_status === 'not_configured' ? null : counts(gates)} span="s7" className="run-filtered">
      ${gates.items.length ? html`<${Table} columns=${[{title: 'Operation', key: 'operation'}, {title: 'Status', key: 'status'}, {title: 'Version', render: r => r.version || '—'}, {title: 'Session', render: r => r.session || '—'}]} rows=${gates.items} />`
        : html`<${Insufficient}>${gates.source_status === 'not_configured'
          ? `Session summaries record ${plural(sessionVerdicts, 'verdict')}. Open a session for its verdicts.`
          : 'No configured gate verdict names a session of this run.'}<//>`}
      ${gates.source_status === 'not_configured' ? null : html`<p class="note">The full lineage's operator sources are in <a href="#runs/archive">All runs → Archive</a>.</p>`}<//>
    <${Panel} title="Drafts" note=${drafts.source_status === 'not_configured' ? null : counts(drafts)} span="s5" className="run-filtered">
      ${drafts.items.length ? html`<${Table} columns=${[{title: 'Draft', key: 'id', wrap: true}, {title: 'State', key: 'state'}, {title: 'Bucket', key: 'bucket'}]} rows=${drafts.items} />`
        : html`<${Insufficient}>${drafts.source_status === 'not_configured'
          ? `Session summaries record ${DRAFT_ACTIONS.map(k => `${count(sessionDrafts[k])} ${k}`).join(', ')}. Open a session for its drafts.`
          : 'No configured draft names a session of this run.'}<//>`}<//>`;
}

function EditorialPanel({resolutions, queue}) {
  const statuses = ['open', 'resolved', 'dismissed', 'expired'];
  return html`<${Panel} span="s12">
    <section data-hint-resolution-source=${resolutions.source_status}>
      <h3>Hint resolutions</h3>
      <p>${Object.entries(resolutions.counts).map(([status, n]) => html`<span data-hint-outcome-count=${status}>${n} ${status}</span> `)}</p>
      ${resolutions.items.map(row => html`<p class="wrapany" data-hint-resolution-row=${row.hint_id} data-outcome=${row.outcome}
        data-excerpt=${row.excerpt ?? ''} data-world=${row.world ?? ''} data-source-ids=${JSON.stringify(row.source_ids ?? [])}
        data-version=${row.publication_version ?? ''} data-fact-ids=${JSON.stringify(row.fact_ids)} data-about=${JSON.stringify(row.about)}>${row.hint_id} · ${resolutionText(row)}${row.about.length ? ` · about ${row.about.join(', ')}` : ''}${row.excerpt !== undefined ? html`<br /><q>${row.excerpt}</q> · ${row.world ?? 'world unknown'}
          ${row.source_ids.length ? ` · sources ${row.source_ids.join(', ')}` : ''}` : null}</p>`)}
      ${resolutions.omitted ? html`<p class="note">${resolutions.omitted} rows omitted.</p>` : null}
      ${resolutions.source_status === 'available' || resolutions.source_status === 'session_summaries' ? null : html`<p>No hint resolution record available.</p>`}
    </section>
    <section data-delayed-outcome-source=${queue.source_status}>
      <h3>Delayed outcomes</h3>
      <p>${statuses.map(status => html`<span data-delayed-outcome-count=${status}>${queue[`${status}_count`] ?? '—'} ${status}</span> `)}</p>
      ${queue.items.map(row => html`<p class="wrapany" data-delayed-outcome-row=${row.question_id} data-hint-id=${row.hint_id}
        data-status=${row.status} data-age=${row.windows_elapsed} data-fact-id=${row.resolved_by_fact_id ?? ''}
        data-version=${row.resolved_in_version ?? ''} data-citations=${JSON.stringify(row.resolved_citations)}>${row.question_text} · ${row.status} · ${plural(row.windows_elapsed, 'window')}${row.resolved_by_fact_id ? ` · ${row.resolved_by_fact_id} · ${row.resolved_in_version} · ${row.resolved_citations.join(', ')}` : ''}</p>`)}
      ${queue.omitted ? html`<p class="note">${queue.omitted} rows omitted.</p>` : null}
      ${queue.source_status === 'available' || queue.source_status === 'session_summaries' ? null : html`<p>No delayed outcome queue available.</p>`}
    </section><//>`;
}

export function CuratorTab({csess}) {
  const run = store.runId, s = store.summary;
  const live = !!(s && s.live);
  const {data, error} = useView(run ? runPath(run, 'curator') : null, live ? 5000 : 0);
  const open = id => { location.hash = `#curator?${runQuery()}csess=${encodeURIComponent(id)}`; };
  const close = () => { location.hash = `#curator${run ? `?run=${encodeURIComponent(run)}` : ''}`; };
  if (!run || !data) return html`<section class="grid" data-view="curator" aria-label="Curator"><${Panel} title="Curator" span="s12"><${Waiting} store=${store} what="the curator" error=${error} /><//></section>`;
  const runner = data.runner, status = runner.status;
  const awaitSummary = canAwaitSummary(live, runner);
  const empty = !data.sessions.length && !status;
  const gates = data.gate_verdicts, drafts = data.drafts;
  const sessionVerdicts = data.session_verdicts;
  const sessionDrafts = data.session_drafts;
  const gateNote = `${plural(gates.source_status === 'not_configured' ? sessionVerdicts : gates.total, 'verdict')}
    ${gates.source_status === 'not_configured' ? 'in session summaries' : 'from configured sources'}`;
  const draftNote = drafts.source_status === 'not_configured' ? `${plural(sessionDrafts.created, 'draft')} created in sessions` : `${plural(drafts.total, 'draft')} from configured sources`;
  return html`<section class="grid" data-view="curator" aria-label="Curator">
    ${empty ? html`<${Panel} title="Curator" span="s12"><div class="insuf" id="curator-empty" role="status">No curator data for this run.</div><span hidden data-runner-status>${runner.source_status}</span><//>` : html`
    <div class="kpis three s12"><${RunnerCard} runner=${runner} /><${SpendCard} spend=${data.spend} /><${HygieneCard} spend=${data.spend} sessions=${data.sessions} runner=${runner} /></div>
    <${Panel} title="Sessions" note=${`${plural(data.sessions.length, 'session')} · window and hygiene · open one for its detail`} span="s12" className="sessions">
      <div class="sessionswrap"><${SessionsTable} sessions=${data.sessions} selected=${csess} open=${open} omitted=${data.sessions_omitted} awaitSummary=${awaitSummary} />
        ${csess ? html`<${SessionDrawer} run=${run} id=${csess} close=${close} awaitSummary=${awaitSummary} key=${csess} />` : null}</div><//>`}
    <${Disclosure} id="cur-gates" title="Gate verdicts and drafts" note=${`${gateNote} · ${draftNote}`}>${() => html`<${GateRows} gates=${gates} drafts=${drafts} sessionVerdicts=${sessionVerdicts} sessionDrafts=${sessionDrafts} />`}<//>
    <${Disclosure} id="cur-wal" title="Runner status" note="the curator runner's bounded status, read without a lock">${() => html`<${Panel} span="s12">
      <h3>Latest poll</h3><${LatestPoll} read=${data.latest_poll} /><details class="runnerbox"><summary>Every runner status figure</summary><${RunnerDetail} data=${runner} /></details><//>`}<//>
    <${Disclosure} id="cur-sleep" title="Sleep consolidation" note="after the Wake range closes, outside its packages">${() => html`<${Panel} span="s12"><${SleepReceipt} sleep=${data.sleep_consolidation} /><//>`}<//>
    <${Disclosure} id="cur-hints" title="Hint resolutions & delayed outcomes">${() => html`<${EditorialPanel} resolutions=${data.hint_resolutions} queue=${data.delayed_outcomes} />`}<//>
    </section>`;
}
