"""Run-scoped, read-only views of curator sessions, accounting and lineage records."""
from __future__ import annotations

from collections import Counter, OrderedDict
from dataclasses import dataclass
from decimal import Decimal
import json
import math
from pathlib import Path
import re
import stat
import threading

from harness.contracts import CURATOR_RUNNER_EXAMINED
from harness.jsonio import strict_loads

from . import curator, curator_runner, telemetry
from .catalog import ID_LIMIT, LIST_LIMIT, RunInfo, ViewError
from .curator import read_rooted, rooted_entries, rooted_status, tail_jsonl
from .frame import FrameSources
from .telemetry import count, usd, usd_sum, usd_text

SESSIONS = ('curator-runner', 'sessions')
MAX_SESSIONS = 500
CACHED_RUNS = 8
SESSION_FILES = ('summary.json',)
TIERS = ('default', 'priority', 'flex')
# Recorded curator lifecycle values. The viewer does not import the curator.
FLEX_DEFERRED = 'flex-capacity-deferred'
FLEX_DEFERRED_EXIT_CODE = 76


def _safe(value):
    return curator._safe(value) if isinstance(value, str) and value else None


def _object(value):
    return value if isinstance(value, dict) else {}


def _list(value):
    return value if isinstance(value, list) else []


def _scalar(value):
    if isinstance(value, str):
        return _safe(value)
    if type(value) is bool:
        return value
    if type(value) in (int, float) and 0 <= value <= 2**53 - 1 and math.isfinite(value):
        return value
    return None


def _fields(value, names):
    value = _object(value)
    return {key: _scalar(value.get(key)) for key in names}


def _strings(value, limit=LIST_LIMIT):
    return [item for raw in _list(value)[:limit] if (item := _safe(raw)) is not None]


def _stamp(root, *parts):
    status = rooted_status(root, *parts)
    return None if status is None else (status.st_mode, status.st_ino, status.st_mtime_ns, status.st_ctime_ns, status.st_size)


def _entries(root, *parts):
    try:
        return rooted_entries(root, *parts), False
    except FileNotFoundError:
        return [], False
    except OSError:
        return [], True


def _json(root, *parts):
    state, _, data = read_rooted(root, *parts)
    if state == 'available':
        try:
            return _object(json.loads(data))
        except (ValueError, RecursionError):
            pass
    return {}


def _recorded_error(value):
    """Read an error from a retained JSON envelope or a data line of a recorded SSE payload."""
    documents = (value,) if value.lstrip().startswith('{') else (
        line[5:].strip() for line in value.splitlines() if line.startswith('data:'))
    for document in documents:
        if document == '[DONE]':
            break
        try:
            error = _response_error(_object(_object(json.loads(document)).get('error')))
        except (ValueError, RecursionError):
            break
        if error is not None:
            return error
    return None


def _response_error(value):
    """Project only the code and type from a recorded error."""
    if isinstance(value, str):
        return _recorded_error(value)
    if not isinstance(value, dict):
        return None
    error = _object(value.get('error')) or value
    code = error.get('error_code')
    if code is None:
        code = error.get('code')
    kind = (error.get('error_type') or _object(error.get('metadata')).get('error_type') or error.get('type'))
    if isinstance(code, str) and re.fullmatch(r'[1-5][0-9]{2}', code):
        code = int(code)
    code = code if type(code) is int and 100 <= code <= 599 else None
    kind = kind if isinstance(kind, str) and re.fullmatch(r'[a-z][a-z0-9_]{0,63}', kind) else None
    return dict(code=code, type=kind) if code is not None or kind is not None else None


def _kind(summary, label):
    value = summary.get('session_kind')
    if 'session_kind' in summary:
        return value if value in ('admission', 'hygiene') else None
    if re.fullmatch(r'hygiene-[0-9a-f]{8}', label):
        return 'hygiene'
    if re.fullmatch(r'[0-9]+-[1-9][0-9]*-[1-9][0-9]*-[0-9a-f]{8}', label):
        return 'admission'
    return None


def _outcomes(summary):
    verdicts = _list(summary.get('verdicts'))
    totals = Counter(row.get('status') for row in verdicts if isinstance(row, dict)
                     and row.get('status') in ('published', 'rejected', 'unchanged'))
    return dict(published=totals['published'], rejected=totals['rejected'], unchanged=totals['unchanged'],
                total=len(verdicts))


def _drafts_summary(summary):
    drafts = _object(summary.get('drafts'))
    return {key: len(_list(drafts.get(key))) for key in ('created', 'renewed', 'refused')}


def settlement(summary: dict) -> tuple[Decimal | None, bool]:
    """`(amount, settled)` for one session from the summary the curator host writes when it ends
    (`tools/curator_host/runtime.py`). A session that started no request spent a measured zero.
    Settlement requires explicit complete attempt pricing and a host end or zero started requests."""
    amount = usd(summary.get('host_reported_cost_usd'))
    started = summary.get('requests')
    idle = type(started) is int and started == 0
    if amount is None and idle:
        amount = Decimal(0)
    complete = summary.get('host_cost_complete') is True
    return amount, amount is not None and complete and (isinstance(summary.get('host_end'), dict) or idle)


def _compact(run_dir, group, label):
    parts = (*SESSIONS, group, label)
    summary = _json(run_dir, *parts, 'summary.json')
    amount, settled = settlement(summary)
    session_id = _safe(summary.get('session_id'))
    tiers = {tier for tier in _list(summary.get('applied_service_tiers')) if tier in TIERS}
    host_end = _fields(summary['host_end'], ('reason', 'ok')) if isinstance(summary.get('host_end'), dict) else None
    deferrals = count(summary.get('deferrals'))
    sandbox = _object(summary.get('sandbox'))
    deferred = (sandbox.get('stopped') == FLEX_DEFERRED or sandbox.get('returncode') == FLEX_DEFERRED_EXIT_CODE
                or host_end is not None and host_end['reason'] == FLEX_DEFERRED)
    raw_statuses = _list(summary.get('model_status'))
    statuses = [v for x in raw_statuses[:12] if (v := _scalar(x)) is not None]
    saw_429 = any(v == 429 and type(v) is int for v in raw_statuses)
    if deferrals is None and deferred:
        deferrals = 1
    elif deferrals is None and host_end is not None and host_end['reason'] is not None and not saw_429:
        deferrals = 0
    row = dict(id=session_id or _safe(f'{group}:{label}') or label, group=group, label=label, session_id=session_id,
        key=f'{group}:{label}', summary_present=bool(summary),
        session_kind=_kind(summary, label), window=_fields(summary['window'], ('session', 'actor', 'first', 'last'))
        if isinstance(summary.get('window'), dict) else None,
        coverage=_fields(summary['coverage'], ('session', 'actor', 'last_step'))
        if isinstance(summary.get('coverage'), dict) else None,
        **_fields(summary, ('started_wall', 'wall_seconds', 'run_state', 'session_state', 'stopped_by_cap',
                            'requested_service_tier', 'escalation_reason', 'requests', 'published_before', 'published_after')),
        cost_usd=None if amount is None else usd_text(amount),
        settled=settled, applied_service_tiers=sorted(tiers), deferrals=deferrals,
        model_status=statuses, flex_deferred=deferred and not any(
            _object(v).get('status') in ('published', 'unknown') for v in _list(summary.get('verdicts'))),
        verdicts_summary=_outcomes(summary), drafts_summary=_drafts_summary(summary), host_end=host_end)
    return row


@dataclass(frozen=True)
class SessionIndex:
    rows: list[dict]
    groups: list[str]
    spend: dict | None


_lock = threading.Lock()
_cache: OrderedDict[Path, tuple[tuple, SessionIndex]] = OrderedDict()


def _session_failed(row: dict, summary: dict) -> bool:
    """Match runner terminal failure classification across aborted, error, failed host end, and rejected verdicts."""
    if row['flex_deferred']:
        return False
    if row['session_state'] in ('aborted', 'failed'):
        return True
    if isinstance(row['run_state'], str) and row['run_state'].startswith('error:'):
        return True
    if any(_object(v).get('status') in ('rejected', 'unknown') for v in _list(summary.get('verdicts'))):
        return True
    if row['session_state'] == 'sealed' and _object(summary.get('sandbox')).get('stopped') == 'request-limit':
        return False
    if row['host_end'] and row['host_end'].get('ok') is False:
        return True
    return False


def _spend(rows, unread, hygiene_failed):
    if not rows:
        return None
    settled = sum(r['settled'] for r in rows)
    amounts = [n for r in rows if (n := usd(r['cost_usd'])) is not None]
    spent = usd_sum(amounts)
    hygiene = [r for r in rows if r['session_kind'] == 'hygiene']
    ingestion = [r for r in rows if r['session_kind'] == 'admission']
    hyg_amounts = [n for r in hygiene if (n := usd(r['cost_usd'])) is not None]
    ing_amounts = [n for r in ingestion if (n := usd(r['cost_usd'])) is not None]
    hyg = usd_sum(hyg_amounts)
    ing = usd_sum(ing_amounts)
    hygiene_all_priced = len(hyg_amounts) == len(hygiene)
    all_priced = len(amounts) == len(rows)
    spend_complete = settled == len(rows) and not unread
    tiers = Counter(tier for r in rows for tier in r['applied_service_tiers'])
    known_deferrals = [r['deferrals'] for r in rows if type(r['deferrals']) is int]
    return dict(sessions_total=len(rows), sessions_settled=settled, sessions_unsettled=len(rows) - settled,
        spent_usd=usd_text(spent) if amounts else None,
        spend_complete=spend_complete,
        ingestion_usd=usd_text(ing) if ing_amounts else None,
        hygiene_usd=usd_text(hyg) if hyg_amounts else None,
        hygiene_share=float(hyg / spent) if spent and spend_complete and all_priced and hygiene_all_priced
        and (hygiene or len(ingestion) == len(rows)) else None,
        ingestion_sessions=len(ingestion), hygiene_sessions=len(hygiene), hygiene_failed=hygiene_failed,
        applied_tiers=dict(tiers),
        deferrals=sum(known_deferrals) if known_deferrals else None,
        deferrals_complete=len(known_deferrals) == len(rows))


def index(info: RunInfo) -> SessionIndex:
    run_dir = info.run_dir
    if run_dir is None:
        return SessionIndex([], [], None)
    with _lock:
        entries, unread = _entries(run_dir, *SESSIONS)
        members, groups = [], []
        for group, status in entries:
            if not (_safe(group) and stat.S_ISDIR(status.st_mode)):
                unread |= stat.S_ISLNK(status.st_mode)
                continue
            groups.append(group)
            found, failed = _entries(run_dir, *SESSIONS, group)
            unread |= failed
            members.extend((group, label) for label, entry in found if _safe(label)
                           and (stat.S_ISDIR(entry.st_mode) or stat.S_ISLNK(entry.st_mode)))
        stamp = (tuple(groups), unread, tuple((group, label, *(_stamp(run_dir, *SESSIONS, group, label, name)
                  for name in SESSION_FILES)) for group, label in members))
        cached = _cache.get(run_dir)
        if cached is not None and cached[0] == stamp:
            _cache.move_to_end(run_dir)
            return cached[1]
        rows, hygiene_failed = [], 0
        for group, label in members:
            row = _compact(run_dir, group, label)
            rows.append(row)
            if row['session_kind'] == 'hygiene':
                hygiene_failed += _session_failed(row, _json(run_dir, *SESSIONS, group, label, 'summary.json'))
        rows.sort(key=lambda row: (row['started_wall'] is None, row['started_wall'] or 0, row['group'], row['label']))
        result = SessionIndex(rows, groups, _spend(rows, unread, hygiene_failed))
        _cache[run_dir] = stamp, result
        _cache.move_to_end(run_dir)
        if len(_cache) > CACHED_RUNS:
            _cache.popitem(last=False)
        return result


def curator_spend(info: RunInfo) -> dict | None:
    return index(info).spend


def _filtered(sources, ids, *, drafts):
    matched, statuses, total, total_lineage = [], [], 0, 0

    def select(row, sessions):
        return not ids.isdisjoint(sessions) or any(row[key] in ids
            for key in ('created_by_session', 'last_touched_session', 'promoted_by_session'))

    for _, path in sources:
        room = LIST_LIMIT - len(matched)
        if drafts:
            try:
                with curator.opened_directory(path) as root:
                    state, _, rows, count_rows, lineage = curator.read_drafts(root, 0, room, select=select)
            except FileNotFoundError:
                state, rows, count_rows, lineage = 'missing', [], 0, 0
            except OSError:
                state, rows, count_rows, lineage = 'unreadable', [], 0, 0
        else:
            state, _, all_rows = curator.read(path)
            lineage = len(all_rows)
            own = [row for row in all_rows if row['session'] in ids]
            rows, count_rows = own[:room], len(own)
            # The external source route owns full diagnostics. Keep the run list compact.
            rows = [{**row, 'diagnostics': row['diagnostics'][:3],
                     'diagnostics_omitted': row['diagnostics_omitted'] + max(0, len(row['diagnostics']) - 3)} for row in rows]
        statuses.append(state)
        matched.extend(rows)
        total += count_rows
        total_lineage += lineage
    state = 'available' if 'available' in statuses else next((s for s in statuses if s != 'empty'),
                                                             'empty' if statuses else 'not_configured')
    return dict(source_status=state, filtered_to_run=True, total_lineage=total_lineage,
                items=matched, total=total, omitted=total - len(matched))


def _editorial_record(summary):
    resolutions, delayed = None, None
    try:
        resolutions = curator.resolution_rows(summary.get('hint_resolutions'), session_id=summary.get('session_id'))
    except (ValueError, RecursionError):
        pass
    try:
        delayed = curator.delayed_summary(summary.get('delayed_outcomes'))
    except ValueError:
        pass
    return resolutions, delayed


def editorial(info: RunInfo, *, hint_ids=None, sessions=None):
    """Read the mirrors, with an explicitly bounded run-summary fallback."""
    root = info.run_dir
    runner = 'curator-runner'
    configured = root is not None and rooted_status(root, runner) is not None
    absent = 'missing' if configured else 'not_configured'
    hint_status = queue_status = absent
    rows, queue = [], None
    if configured:
        hint_status, _, payload = read_rooted(root, runner, 'hint-resolutions.jsonl', maximum=256 << 10)
        if hint_status in ('empty', 'available'):
            try:
                data = payload or b''
                rows = curator.resolution_rows([strict_loads(line) for line in data.split(b'\n')[:-1]], ledger=True)
                hint_status = 'available'
            except (ValueError, RecursionError):
                hint_status = 'invalid'
        if hint_ids is None:
            queue_status, _, payload = read_rooted(root, runner, 'delayed-outcomes.json', maximum=2 << 20)
            if queue_status == 'available':
                try:
                    queue = curator.delayed_queue(strict_loads(payload))
                except (ValueError, RecursionError):
                    queue_status = 'invalid'
    if configured and (hint_status == 'missing' or hint_ids is not None or queue_status == 'missing'):
        sessions = index(info).rows if sessions is None else sessions
        latest = {row['hint_id']: row for row in rows if row['hint_id'] is not None}
        if hint_ids is not None and hint_ids <= latest.keys():
            return curator.resolution_summary([row for row in rows if row['hint_id'] in hint_ids], hint_status), None
        fallback = {}
        for session in sessions[-MAX_SESSIONS:]:
            summary = _json(root, *SESSIONS, session['group'], session['label'], 'summary.json')
            resolutions, delayed = _editorial_record(summary)
            if resolutions is not None and (hint_status in ('missing', 'session_summaries') or hint_ids is not None):
                for row in resolutions:
                    key = row['hint_id']
                    if key is not None and (hint_ids is None or key in hint_ids):
                        if key not in latest or row['recorded_wall'] > latest[key]['recorded_wall']:
                            fallback[key] = row
                if hint_status == 'missing':
                    hint_status = 'session_summaries'
            if hint_ids is None and queue_status in ('missing', 'session_summaries') and delayed is not None:
                queue_status = 'session_summaries'
                queue = curator.queue_summary(queue_status, delayed)
        rows = [row for row in rows if row['hint_id'] not in fallback] + list(fallback.values())
    if hint_ids is not None:
        return curator.resolution_summary([row for row in rows if row['hint_id'] in hint_ids], hint_status), None
    return curator.resolution_summary(rows, hint_status), queue or curator.queue_summary(queue_status)



def examined_starts(run_dir: Path) -> dict:
    try:
        starts = {}
        for line in tail_jsonl(run_dir, 'curator-runner', 'examined.jsonl', maximum=2 << 20):
            row = strict_loads(line)
            if not isinstance(row, dict) or row.get('schema') != CURATOR_RUNNER_EXAMINED:
                return {}
            label = _safe(row.get('label'))
            if row.get('event') == 'start' and label and (poll_id := count(row.get('poll_id'))):
                starts[label] = poll_id
        return starts
    except (OSError, ValueError, RecursionError):
        return {}

def run_curator(info: RunInfo, sources: FrameSources, now: float, is_live: bool) -> dict:
    found = index(info)
    ids = {r['session_id'] for r in found.rows if r['session_id'] is not None}
    runner = (curator_runner.run_status(info.run_dir, now) if info.run_dir is not None else
              dict(source_status='missing', snapshot=None, read_wall=now, status=None))
    if is_live and runner['source_status'] == 'missing':
        expected = {info.session, info.run, *found.groups}
        runner = curator_runner.status(sources.curator_runner_status, now, expected_sessions=expected)
    resolutions, delayed = editorial(info, sessions=found.rows)
    poll_ids = examined_starts(info.run_dir) if info.run_dir is not None else {}
    latest_poll = curator_runner.latest_poll(info.run_dir, info.session)
    sessions = [dict(row, poll_id=poll_ids.get(row['label'])) for row in found.rows[-MAX_SESSIONS:]]
    return dict(runner=runner, latest_poll=latest_poll, spend=found.spend, hint_resolutions=resolutions, delayed_outcomes=delayed, sessions=sessions,
                sessions_omitted=max(0, len(found.rows) - MAX_SESSIONS),
                sleep_consolidation=telemetry.sleep_consolidation(info, sources.sleep_consolidation),
                session_verdicts=sum(row['verdicts_summary']['total'] for row in found.rows),
                session_drafts={key: sum(row['drafts_summary'][key] for row in found.rows)
                                for key in ('created', 'renewed', 'refused')},
                gate_verdicts=_filtered(sources.curator_results, ids, drafts=False),
                drafts=_filtered(sources.curator_drafts, ids, drafts=True))


def _detail(summary):
    tokens = _fields(summary.get('tokens'), ('prompt', 'completion', 'cached', 'cache_write', 'reasoning'))
    tools = _fields(summary.get('tool_calls'), ('count', 'failed', 'bytes'))
    tools['by_name'] = {name: n for name, raw in list(_object(_object(summary.get('tool_calls')).get('by_name')).items())[:LIST_LIMIT]
                        if _safe(name) and (n := count(raw)) is not None}
    sandbox = _fields(summary.get('sandbox'), ('stopped', 'seconds', 'peak_memory_bytes'))
    lifecycle = _object(summary.get('sandbox'))
    code = lifecycle.get('returncode')
    sandbox['returncode'] = code if type(code) is int and abs(code) < 2**31 else None
    survivors = lifecycle.get('survivors')
    sandbox['survivors'] = ([pid for raw in survivors[:LIST_LIMIT] if (pid := count(raw)) is not None]
                            if isinstance(survivors, list) else None)
    verdicts = [dict(_fields(v, ('operation', 'status', 'submission', 'version')),
                     diagnostics=_strings(v.get('diagnostics'), 12))
                for v in _list(summary.get('verdicts'))[:LIST_LIMIT] if isinstance(v, dict)]
    drafts = _object(summary.get('drafts'))
    errors = _list(summary.get('errors'))[:LIST_LIMIT]
    rows, delayed = _editorial_record(summary)
    return dict(tokens=tokens, tool_calls=tools, sandbox=sandbox,
                hint_resolutions=curator.resolution_summary(rows or [], 'available' if rows is not None else 'missing'),
                delayed_outcomes=delayed,
                errors=_strings([value for value in errors if isinstance(value, str)
                                 and not value.lstrip().startswith(('{', 'data:', 'event:', ':'))]),
                response_errors=[error for value in errors if (error := _response_error(value)) is not None],
                refused=_strings(summary.get('refused')), verdicts=verdicts,
                drafts={k: [_fields(v, ('id', 'draft_id', 'reason')) if isinstance(v, dict) else _safe(v)
                            for v in _list(drafts.get(k))[:LIST_LIMIT]] for k in ('created', 'renewed', 'refused')},
                broker_refusals=_strings(summary.get('broker_refusals')))


def run_curator_session(info: RunInfo, session_id: str) -> dict:
    if not _safe(session_id) or len(session_id) > ID_LIMIT:
        raise ViewError(400, 'bad_session_id')
    rows = index(info).rows
    found = next((r for r in rows if session_id in (r['session_id'], f"{r['group']}:{r['label']}")), None)
    if found is None:
        found = next((r for r in rows if session_id == r['label']), None)
    if found is None:
        raise ViewError(404, 'unknown_curator_session')
    parts = (*SESSIONS, found['group'], found['label'])
    return dict(session=dict(found, poll_id=examined_starts(info.run_dir).get(found['label']), **_detail(_json(info.run_dir, *parts, 'summary.json'))))
