// Curator: what the live curator did for this run. Its runner's cadence and coverage, what it spent by kind of session
// and tier, the health of its interleaved hygiene, every session it ran with a drawer for one, and the run's own gate
// verdicts and drafts. Limits are shown only where the runner recorded them: an archived status has none.
import {html, useEffect, useRef, useState, Panel, Pv, Waiting, Insufficient, Disclosure, Table, count, label, plural, pct, secs, usd2, bytes} from './ui.js';
import {store, runPath, useView} from './data.js';
import {RunnerDetail, RUNNER_STATES, RUNNER_STATUS, known} from './records.js';

const KINDS = {admission: 'Window', ingestion: 'Window', hygiene: 'Hygiene', grooming: 'Grooming'};
const isNumber = v => typeof v === 'number' && Number.isFinite(v);
const ms = v => (isNumber(v) ? `${Math.round(v * 1000)} ms` : known({v}, 'v'));
const wall = v => (isNumber(v) ? new Date(v * 1000).toISOString().replace('.000Z', 'Z') : 'unknown');
/** Links name their run, so one opened from another run's page or a pasted URL shows the run it describes. */
const runQuery = () => (store.runId ? `run=${encodeURIComponent(store.runId)}&` : '');
const versionLink = v => (v && v !== 'unknown' ? html`<a href=${`#memory?${runQuery()}version=${encodeURIComponent(v)}`}>${v} → Memory</a>` : html`<span>${v === null ? 'none' : 'unknown'}</span>`);

const digest = v => (v ? html`<span title=${v}>${v.slice(0, 12)}…</span>` : 'none');
const ratio = v => (isNumber(v) ? `${(v * 100).toFixed(2)}%` : 'none');

/** One Sleep consolidation receipt, read-only: the closed Wake range, its disposition, provenance, token totals, Wake error density and spend settlement. */
function SleepReceipt({sleep}) {
  if (sleep.source_status !== 'available') {
    return html`<p class="note" id="cur-sleep-none">${sleep.source_status === 'not_configured' || sleep.source_status === 'other_run' ? 'No receipt for this run is attached: Sleep consolidation is recorded outside the run.' : `Receipt ${label(sleep.source_status)}.`}</p>`;
  }
  const {wake_range: range, provenance: prov, tokens, wake_error_density: density, spend} = sleep;
  return html`<dl class="kv" id="cur-sleep-receipt">
    <dt>Disposition</dt><dd>${sleep.disposition}${sleep.reason ? ` · ${label(sleep.reason)}` : ''}</dd>
    <dt>Wake range</dt><dd>${plural(range.sessions.length, 'session')} · admissions ${range.admissions.join(', ')} · ${range.first_session}..${range.last_session} · ${range.non_overlapping ? 'non-overlapping' : 'overlapping'}</dd>
    <dt>Lineage head</dt><dd>${digest(prov.lineage_head_before_sha256)} → ${digest(prov.lineage_head_after_sha256)}</dd>
    <dt>Operational notes</dt><dd>${digest(prov.operational_notes_before_sha256)} → ${digest(prov.operational_notes_after_sha256)}</dd>
    <dt>Frozen manifest</dt><dd>${prov.frozen_manifest_unchanged ? 'unchanged' : 'changed or unchecked'} · ${digest(prov.frozen_manifest_before_sha256)}</dd>
    <dt>Wake tokens</dt><dd>foreground ${count(tokens.wake_foreground_tokens)}${tokens.wake_usage_complete ? '' : ' (incomplete)'} · reflection ${count(tokens.wake_reflection_tokens)}${tokens.wake_reflection_usage_complete ? '' : ' (incomplete)'} · curator ${count(tokens.wake_curator_tokens)}${tokens.wake_curator_usage_complete ? '' : ' (incomplete)'}</dd>
    <dt>Sleep tokens</dt><dd>${count(tokens.sleep_tokens)} · ${plural(tokens.sleep_attempts, 'attempt')} · ${plural(tokens.sleep_retries, 'retry')} · ${plural(tokens.sleep_rejections, 'rejection')}${tokens.sleep_usage_complete ? '' : ' · incomplete'}</dd>
    <dt>RSI Tax</dt><dd>${ratio(tokens.rsi_tax_ratio)} of a ${ratio(tokens.rsi_tax_limit_ratio)} limit · budget ${count(tokens.rsi_tax_budget_tokens)} tokens · ${tokens.rsi_tax_within_budget ? 'within budget' : 'not within budget'}</dd>
    <dt>Wake error-token density</dt><dd id="cur-sleep-density">${density.complete ? `${ratio(density.density_ratio)} · ${count(density.error_tokens)} / ${count(density.foreground_prompt_tokens)} tokens` : `incomplete · ${density.incomplete_reasons.join('; ') || 'no reason recorded'}`} · trigger ${ratio(density.trigger_threshold)} ${density.compaction_trigger_fired ? 'fired' : 'not fired'}</dd>
    <dt>Spend</dt><dd>${spend.spent_usd === null ? 'unrecorded' : usd2(spend.spent_usd)} · ${spend.settlement_state}${spend.spend_complete ? '' : ' · unsettled'}${spend.authorization_id ? ` · authorization ${spend.authorization_id}` : ''}${spend.reservation_key ? ` · envelope ${spend.reservation_key}` : ''}</dd></dl>`;
}

function Stat({name, children, id}) {
  return html`<div class="stat" id=${id}><span class="name">${name}</span><span class="val num">${children}</span></div>`;
}

/** Card 1: the runner's state and cadence, how far its coverage lags play, and the versions it has confirmed. */
function RunnerCard({runner}) {
  const s = runner.status;
  if (!s) return html`<section class="kpi panel interp" id="cur-runner" aria-label="Coverage and runner"><h3>Coverage & runner</h3><div class="big">—</div>
    <p class="note" data-runner-status>Status file: ${RUNNER_STATUS[runner.source_status] || 'state unknown.'}</p></section>`;
  const set = s.settings && s.settings !== 'unknown' ? s.settings : {};
  const latest = s.latest_version && s.latest_version !== 'unknown' ? s.latest_version.version : s.latest_version;
  const confirmed = s.last_confirmed === null ? null : s.last_confirmed && s.last_confirmed !== 'unknown' ? s.last_confirmed.version : 'unknown';
  return html`<section class="kpi panel interp" id="cur-runner" aria-label="Coverage and runner"><h3>Coverage & runner</h3>
    <div class="big">${RUNNER_STATES[s.state] || 'state unknown'}</div><div class="sub">${s.current && s.current !== 'unknown' ? (KINDS[s.current.session_kind] ? `in a ${KINDS[s.current.session_kind].toLowerCase()} session` : 'in a session') : s.status_schema}</div>
    <dl class="kv"><dt>Cadence</dt><dd>${known(set, 'trigger_steps')} / ${known(set, 'ceiling_steps')} steps</dd>
      <dt>Lag</dt><dd>${known(s, 'lag')} operations</dd><dt>Backlog</dt><dd>${known(s, 'backlog')} steps</dd>
      <dt>Latest version</dt><dd>${versionLink(latest)}</dd><dt>Confirmed</dt><dd>${versionLink(confirmed)}</dd>
      <${RunnerDetail} data=${runner} compact /></dl></section>`;
}

/** Card 2: ingestion against interleaved hygiene, the tiers sessions ran at, and flex deferrals; limits when recorded. */
function SpendCard({spend, runner}) {
  const limits = runner.status ? runner.status.limits : null;
  const tiers = spend ? Object.entries(spend.applied_tiers || {}) : [];
  return html`<section class="kpi panel interp" id="cur-spend" aria-label="Spend and tier"><h3>Spend & tier</h3>
    <div class="big num">${spend ? usd2(spend.spent_usd) : '—'}</div><div class="sub">${spend ? `proxy-accounted · ${spend.sessions_settled}/${spend.sessions_total} settled` : 'no curator session recorded'}</div>
    ${spend ? html`<div class="chips">${spend.spend_complete ? html`<${Pv} source="recorded" detail="proxy" />` : html`<span class="state watch">incomplete</span>`}</div>
    <dl class="kv"><dt>Ingestion</dt><dd>${usd2(spend.ingestion_usd)} · ${plural(spend.ingestion_sessions, 'session')}</dd>
      <dt>Interleaved hygiene</dt><dd>${usd2(spend.hygiene_usd)} · ${plural(spend.hygiene_sessions, 'session')}</dd>
      <dt>Hygiene share</dt><dd id="cur-hygiene-share">${spend.hygiene_share == null
        ? `${count(spend.hygiene_sessions)} / ${count(spend.sessions_total)} recorded sessions` : pct(spend.hygiene_share, 1)}</dd>
      <dt>Tiers applied</dt><dd>${tiers.length ? tiers.map(([t, n]) => `${t} ${n}`).join(' · ') : 'none recorded'}</dd>
      <dt>Flex 429 deferrals</dt><dd>${spend.deferrals === null || spend.deferrals === undefined ? 'unknown' : `${count(spend.deferrals)}${spend.deferrals_complete === false ? ' (partial)' : ''}`}</dd></dl>` : null}
    ${runner.status ? html`<dl class="kv" id="cur-flex"><dt>Runner Flex deferrals</dt><dd>${runner.status.failures && runner.status.failures !== 'unknown' ? known(runner.status.failures, 'flex_deferrals') : 'unknown'}</dd>
      <dt>Escalation and cooldown policy</dt><dd>not recorded</dd></dl>` : null}
    ${limits && limits !== 'unknown' ? html`<dl class="kv limits" id="cur-limits"><dt>Run cap</dt><dd>${usd2(limits.cap_usd)}</dd><dt>Session cap</dt><dd>${usd2(limits.session_cap_usd)}</dd>
      <dt>Service tier</dt><dd>${known(limits, 'service_tier')}</dd>
      ${limits.hygiene && limits.hygiene !== 'unknown' ? html`<dt>Hygiene share cap</dt><dd>${isNumber(Number(limits.hygiene.max_spend_share)) ? pct(Number(limits.hygiene.max_spend_share)) : 'unknown'}</dd>` : null}</dl>`
      : html`<p class="note" id="cur-limits-none">No configured limits recorded${runner.status ? ` (${runner.status.status_schema})` : ''}.</p>`}</section>`;
}

/** Card 3: interleaved hygiene passes, their failures, and their per-pass watch where the runner recorded one. */
function HygieneCard({spend, sessions, runner}) {
  const s = runner.status;
  const passes = sessions.filter(r => r.session_kind === 'hygiene');
  const failed = spend && typeof spend.hygiene_failed === 'number'
    ? spend.hygiene_failed
    : passes.filter(r => !r.flex_deferred && (r.host_end?.ok === false || r.session_state === 'failed')).length;
  const hygiene = s && s.limits && s.limits !== 'unknown' && s.limits.hygiene && s.limits.hygiene !== 'unknown' ? s.limits.hygiene : null;
  const failures = s && s.failures && s.failures !== 'unknown' ? s.failures : null;
  return html`<section class="kpi panel interp" id="cur-hygiene" aria-label="Hygiene health"><h3>Hygiene health</h3>
    <div class="big num" id="cur-hygiene-passes">${(n => `${count(n)} ${n === 1 ? 'pass' : 'passes'}`)(spend ? spend.hygiene_sessions : passes.length)}</div>
    <div class="sub">${failures && failures.hygiene !== null ? `${known(failures, 'hygiene')} consecutive failures` : 'consecutive failures not recorded'} · ${failed} failed in all</div>
    <dl class="kv">${hygiene ? html`<dt>Enabled</dt><dd>${hygiene.enabled === true ? 'yes' : hygiene.enabled === false ? 'no' : 'unknown'}</dd><dt>Host wall watch</dt><dd>${isNumber(hygiene.host_wall_seconds) ? secs(hygiene.host_wall_seconds) : 'unknown'}</dd>
        <dt>Pass cap</dt><dd>${usd2(hygiene.pass_cap_usd)}</dd><dt>Failure limit</dt><dd>${known(hygiene, 'max_consecutive_failures')}</dd>` : html`<dt>Watch</dt><dd>not recorded</dd>`}
      <dt>Session failures</dt><dd>${failures ? known(failures, 'sessions') : 'unknown'}</dd><dt>Snapshot failures</dt><dd>${failures ? known(failures, 'snapshots') : 'unknown'}</dd></dl></section>`;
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
    <tbody>${sessions.map(r => html`<tr class=${isSelected(r) ? 'sel' : ''} data-session=${r.id}>
      <td><button type="button" class="link" aria-pressed=${isSelected(r)} onClick=${() => open(r.id)}>${r.label || r.id}</button></td>
      <td><span class=${`kindbadge ${r.session_kind || 'unknown'}`}>${KINDS[r.session_kind] || 'unknown'}</span></td><td>${windowText(r, awaitSummary)}</td>
      <td class="num">${secs(r.wall_seconds)}</td><td class="num">${usd2(r.cost_usd)}${r.settled ? '' : html` <span class="state watch">open</span>`}</td>
      <td>${(r.applied_service_tiers || []).join(', ') || r.requested_service_tier || '—'}
        ${r.escalation_reason ? html` <span class="tag" title=${escalationText(r.escalation_reason)}>Escalated</span>` : null}
        ${r.deferrals ? html` <span class="tag defer">${plural(r.deferrals, 'deferral')}</span>` : null}</td>
      <td class="num">${statusText(r)}</td><td>${verdictText(r.verdicts_summary)}</td><td>${draftText(r.drafts_summary)}</td><td>${outcomeText(r)}</td></tr>`)}</tbody></table></div>
    ${omitted ? html`<p class="note">${count(omitted)} earlier sessions are not listed.</p>` : null}`;
}

const PROXY_COUNTS = [['entries', 'Ledger rows'], ['forwarded', 'Forwarded'], ['refusals', 'Refusals'],
  ['usage_missing', 'Missing usage'], ['unsettled_requests', 'Unsettled requests'], ['breaches', 'Cap breaches']];
const PROXY_AMOUNTS = [['charged_usd', 'Charged'], ['max_reserved_usd', 'Largest reservation'], ['pending_reserved_usd', 'Pending reservation']];
const PROXY_FLAGS = [['cap_refused', 'Cap refusal'], ['settled', 'Settled'], ['revoked', 'Revoked']];

function ProxyDetail({proxy}) {
  const http = Object.entries(proxy.http_responses || {});
  const figures = [...PROXY_COUNTS.map(([key, name]) => [key, name, count]),
    ...PROXY_AMOUNTS.map(([key, name]) => [key, name, usd2]),
    ...PROXY_FLAGS.map(([key, name]) => [key, name, value => value ? 'yes' : 'no'])]
    .filter(([key]) => proxy[key] != null);
  if (!http.length && !figures.length && !proxy.receipt_error && !proxy.refusal_reasons?.length) {
    return html`<p class="note">No proxy accounting recorded.</p>`;
  }
  return html`<dl class="kv wide">
    ${http.length ? html`<dt>HTTP responses</dt><dd>${http.map(([code, n]) => `${count(n)} × HTTP ${code}`).join(' · ')}</dd>` : null}
    ${figures.map(([key, name, format]) => html`<dt>${name}</dt><dd>${format(proxy[key])}</dd>`)}
    ${proxy.receipt_error ? html`<dt>Receipt error</dt><dd>${label(proxy.receipt_error)}</dd>` : null}
    ${proxy.refusal_reasons?.length ? html`<dt>Refusal reasons</dt><dd>${proxy.refusal_reasons.map(label).join(' · ')}</dd>` : null}</dl>`;
}

const DRAFT_ACTIONS = ['created', 'renewed', 'refused'];

/** One session's recorded figures and its bounded proxy ledger, fetched when it is opened. */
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
        <dt>Cost</dt><dd>${usd2(s.cost_usd)}${s.cap_usd ? ` of a ${usd2(s.cap_usd)} cap` : ''}</dd><dt>Settled</dt><dd>${s.settled ? 'yes' : `no · ${s.unsettled_requests} open`}</dd>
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
      <section id="cur-proxy"><h3>Proxy</h3><${ProxyDetail} proxy=${s.proxy} /></section>
      ${s.response_errors?.length ? html`<section><h3>Response errors</h3><ul class="plain">${s.response_errors.map(error => html`<li class="wrapany">${responseErrorText(error)}</li>`)}</ul></section>` : null}
      <section id="cur-ledger"><h3>Proxy ledger <${Pv} source="recorded" detail="proxy-ledger.jsonl" /></h3>
        <${Table} columns=${[{title: 'Model', render: r => r.model || 'not recorded'}, {title: 'HTTP', num: true, render: r => r.status ?? '—'},
          {title: 'Response error', wrap: true, render: r => r.response_error ? responseErrorText(r.response_error) : '—'},
          {title: 'Charged', num: true, render: r => r.status === 200 && r.provider_refused ? `${usd2(r.charged)} · released` : usd2(r.charged)},
          {title: 'Tier', render: r => r.applied_service_tier || r.service_tier || '—'}, {title: 'Latency (ms)', num: true, render: r => (isNumber(r.latency_ms) ? Math.round(r.latency_ms) : 'not recorded')}]} rows=${data.ledger} empty="No ledger rows recorded." />
        <p class="note">${count(data.ledger_total)} rows${data.ledger_omitted ? `, ${count(data.ledger_omitted)} not shown` : ''}.</p></section>`}</div></aside>`;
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
  const snapshot = status && status.snapshot && status.snapshot !== 'unknown' ? status.snapshot : null;
  const unexamined = status && status.unexamined && Array.isArray(status.unexamined.items) ? status.unexamined.items : null;
  const gates = data.gate_verdicts, drafts = data.drafts;
  const sessionVerdicts = data.session_verdicts;
  const sessionDrafts = data.session_drafts;
  const gateNote = `${plural(gates.source_status === 'not_configured' ? sessionVerdicts : gates.total, 'verdict')}
    ${gates.source_status === 'not_configured' ? 'in session summaries' : 'from configured sources'}`;
  const draftNote = drafts.source_status === 'not_configured' ? `${plural(sessionDrafts.created, 'draft')} created in sessions` : `${plural(drafts.total, 'draft')} from configured sources`;
  return html`<section class="grid" data-view="curator" aria-label="Curator">
    ${empty ? html`<${Panel} title="Curator" span="s12"><div class="insuf" id="curator-empty" role="status">No curator data for this run.</div><span hidden data-runner-status>${runner.source_status}</span><//>` : html`
    <div class="kpis three s12"><${RunnerCard} runner=${runner} /><${SpendCard} spend=${data.spend} runner=${runner} /><${HygieneCard} spend=${data.spend} sessions=${data.sessions} runner=${runner} /></div>
    <${Panel} title="Sessions" note=${`${plural(data.sessions.length, 'session')} · window, hygiene and grooming · open one for its ledger`} span="s12" className="sessions">
      <div class="sessionswrap"><${SessionsTable} sessions=${data.sessions} selected=${csess} open=${open} omitted=${data.sessions_omitted} awaitSummary=${awaitSummary} />
        ${csess ? html`<${SessionDrawer} run=${run} id=${csess} close=${close} awaitSummary=${awaitSummary} key=${csess} />` : null}</div><//>`}
    <${Disclosure} id="cur-wal" title="Snapshot timings and unexamined ranges" note="how long each WAL snapshot held the store">${() => html`<${Panel} span="s12">
      ${snapshot ? html`<dl class="kv snapshot-timings"><dt>Hold</dt><dd>${ms(snapshot.hold_seconds)}</dd><dt>Transaction</dt><dd>${ms(snapshot.transaction_seconds)}</dd><dt>Staging</dt><dd>${ms(snapshot.staging_seconds)}</dd>
        <dt>Read</dt><dd>${snapshot.read_wall && snapshot.read_wall !== 'unknown' ? wall(snapshot.read_wall.ended) : 'unknown'}</dd></dl>` : html`<p class="note">No snapshot timings recorded.</p>`}
      <h3>Left unexamined</h3>${unexamined === null ? html`<p class="note">Written only once the runner stops or ends.</p>` : unexamined.length ? html`<ul class="plain">${unexamined.map(r => html`<li>actor ${known(r, 'actor')} · steps ${known(r, 'first')}–${known(r, 'last')}</li>`)}</ul>` : html`<p class="note">None.</p>`}
      <details class="runnerbox"><summary>Every runner status figure</summary><${RunnerDetail} data=${runner} /></details><//>`}<//>
    <${Disclosure} id="cur-sleep" title="Sleep consolidation" note="after the Wake range closes, outside its packages">${() => html`<${Panel} span="s12"><${SleepReceipt} sleep=${data.sleep_consolidation} /><//>`}<//>
    <${Disclosure} id="cur-gates" title="Gate verdicts and drafts" note=${`${gateNote} · ${draftNote}`}>${() => html`<${GateRows} gates=${gates} drafts=${drafts} sessionVerdicts=${sessionVerdicts} sessionDrafts=${sessionDrafts} />`}<//></section>`;
}
