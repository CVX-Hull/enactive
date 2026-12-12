"""Payload builders for the per-run `spectator-view/9` routes. Pure reads over one evaluation store.

Each builder takes the catalog, the run's `RunInfo` and an open read-only connection and returns a plain
JSON-able dict (the app adds the schema field and bounds the size). Values keep their provenance:
`recorded` (a mechanical fact), `read` (a game reader), `derived` (computed from other records) or `human`.
"""
from __future__ import annotations

from collections import OrderedDict
from contextlib import contextmanager
from harness.money import is_canonical_usd
import os
from pathlib import Path
import re
import sqlite3
import time
import stat
import threading

from harness.evaluation.core import context as ctx
from harness.evaluation.core.metrics import nearest_rank
from harness.evaluation.core.records import EMPTY_EXTENT, EvaluationError, loads
from harness.evaluation.core.sources import RECEIPT_SCHEMA, read_host, read_manifest, read_player_store

from .catalog import MAX_RESPONSE_BYTES, Catalog, RunInfo, ViewError
from .curator import FILE, component, opened_directory, read_rooted, rooted_status
from .telemetry import read as read_telemetry
from . import pause

SOURCE_ID = re.compile(r'^[A-Za-z0-9._-]{1,128}$')
FINDING_KINDS = ('stall', 'long_activity', 'ineffective_repeat', 'handoff', 'death', 'episode', 'run_end', 'custody_stop',
    'tool_refused', 'context_eviction')
PROVENANCE = {'survival': 'derived', 'pace': 'derived', 'stall': 'derived', 'lineage': 'derived', 'handoff': 'derived',
    'run': 'derived', 'mode': 'read', 'needs': 'read', 'ladder': 'read', 'reader': 'read'}
DERIVED_NAMES = ('knowledge.reads', 'knowledge.deliveries',
    'context.uncovered_cuts', 'source.ancestor_reads')
HEADLINE = ('survival.game_hours', 'stall.longest', 'stall.count', 'mode.out_of_play_share', 'mode.ui_share',
    'mode.interruption_share', 'pace.routine_seconds_per_decision', 'host.dollars_per_decision', 'host.large_rewrite_share',
    'run.infrastructure_loss')


def provenance(name: str) -> str:
    if name in DERIVED_NAMES:
        return 'derived'
    return PROVENANCE.get(name.split('.')[0], 'recorded')


def scalar(value: object) -> float | None:
    """One comparable number from a stored metric value."""
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, dict):
        for key in ('hours', 'value', 'count'):
            if isinstance(value.get(key), (int, float)) and not isinstance(value.get(key), bool):
                return float(value[key])
    return None


# The validated readers each metric is derived from. A metric is `validated` only when every one of them has `pass: true`
# in data/evaluation/reader-validation.json; a missing entry or `pass: null` (unmeasured) is unvalidated. Metrics that
# read no frame reader (host, tool, custody, memory and handoff facts) are `null`. The split of out-of-play
# decisions into game screens and interruptions depends on `mode_ui`, the mode reader's ui-versus-prompt boundary,
# which is validated apart from the in-play boundary.
NEEDS_READERS = ('hunger', 'thirst', 'weariness', 'pain')
METRIC_READERS = {'survival.game_hours': ('clock', 'mode', 'death'), 'pace.routine_seconds_per_decision': ('clock', 'mode'),
    'pace.long_activities': ('clock',), 'pace.dollars_per_game_hour': ('clock', 'mode'), 'mode.out_of_play_share': ('mode',),
    'mode.ui_share': ('mode', 'mode_ui'), 'mode.interruption_share': ('mode', 'mode_ui'),
    'stall.longest': ('mode',), 'stall.count': ('mode',), 'needs.severe_share': ('mode', *NEEDS_READERS),
    'ladder.reached': ('clock', 'mode', *NEEDS_READERS), 'lineage.continuity': ('clock', 'identity'),
    'run.infrastructure_loss': ('death',), 'run.provider_loss': ('death',)}


def validated(name: str, validation: dict | None) -> bool | None:
    """`true` when every reader the metric depends on passed held-out validation, `false` when any did not (or none
    is recorded), `null` when the metric depends on no reader."""
    readers = METRIC_READERS.get(name)
    if readers is None:
        return None
    return all((validation or {}).get(reader, {}).get('pass') is True for reader in readers)


def metric_json(row, validation: dict | None = None) -> dict:
    return dict(name=row.name, key=row.key, value=row.value, count=row.count, denominator=row.denominator,
        missing=row.missing, source=provenance(row.name), validated=validated(row.name, validation))


def outcome(info: RunInfo) -> dict:
    value = info.survival
    return dict(hours=None if value is None else value['hours'], died=None if value is None else value['outcome'] == 'died',
        outcome=None if value is None else value['outcome'], censor_reason=None if value is None else value.get('censor_reason'),
        episodes=None if value is None else value.get('episodes'), lost=info.lost)


RECEIPT_FLAGS = ('normal_native_exit_zero', 'native_absence_verified', 'deciding_hosts_quiescent',
    'input_authority_revoked')
def receipt_accounting(value: object) -> dict | None:
    if not isinstance(value, dict) or not is_canonical_usd(value.get('reported_usd')):
        return None
    observed, unreported, complete = (value.get(key) for key in ('observed_attempts', 'unreported_attempts', 'complete'))
    if type(observed) is not int or type(unreported) is not int or not 0 <= unreported <= observed or type(complete) is not bool:
        return None
    return dict(reported_usd=value['reported_usd'], observed_attempts=observed,
                unreported_attempts=unreported, complete=complete)


def custodian_receipt(info: RunInfo) -> dict | None:
    """Project the receipt bound by the durable terminal and frozen package."""
    from harness.evaluation.core.sources import read_terminal

    if info.run_dir is None:
        return None
    try:
        manifest = read_manifest(info.run_dir)
        if manifest.get('session') != info.session:
            return None
        terminal, receipt = read_terminal(info.run_dir, manifest)
    except (OSError, EvaluationError):
        return None
    if terminal is None:
        return None
    receipt = receipt or {}
    custody = receipt.get('custody')
    custody = custody if isinstance(custody, dict) else {}
    return dict(outcome=terminal['outcome'], reason=terminal['reason'], pause_requested=terminal['pause_requested'],
                accounting=receipt_accounting(receipt.get('spend')),
                **{key: custody[key] if type(custody.get(key)) is bool else None for key in RECEIPT_FLAGS})


def headline(info: RunInfo) -> dict:
    return {name: scalar(info.metric(name)) for name in HEADLINE}


def versions(info: RunInfo) -> dict:
    return dict(core_version=info.meta.get('core_version'), binding_id=info.meta.get('binding_id'),
        binding_version=info.meta.get('binding_version'), state=info.state, created_wall=info.meta.get('created_wall'))


def run_state(info: RunInfo, live_session: str | None) -> str:
    """`live` only for the run this viewer evaluates. A `live` store of any other run was never finalized (#435)."""
    if info.state != 'live':
        return info.state
    return 'live' if info.session == live_session else 'unfinished'


def run_row(info: RunInfo, live_session: str | None) -> dict:
    facts = info.facts
    return dict(run=info.run, session=info.session, state=run_state(info, live_session), labels=info.labels, outcome=outcome(info),
        decisions=info.decisions, dollars=info.dollars, source_commit=facts.get('source_commit'), model=facts.get('model'),
        effort=facts.get('effort'), headline=headline(info), versions=versions(info))


# Pagination -----------------------------------------------------------------------------------------

def page(rows: list, limit: int, key) -> dict:
    """The first `limit` rows and the cursor to continue from (None at the end). `rows` holds up to limit+1."""
    more = len(rows) > limit
    rows = rows[:limit]
    return dict(items=rows, next=key(rows[-1]) if more and rows else None, limit=limit)


# Summary --------------------------------------------------------------------------------------------

def validation_key(reader: str) -> str:
    if reader == 'game_time':
        return 'clock'
    return reader.split('.', 1)[1] if reader.startswith('vital.') and not reader.startswith('vital.limb') else reader


def reading_validation_key(reader: str, version: object, value: object, validation: dict) -> str:
    """The validation entry for one reading. A `ui` or `prompt` mode reading from a mode reader newer than the
    version the `mode` entry validated is checked against `mode_ui`, the ui-versus-prompt boundary, which is
    validated apart; earlier readings keep the `mode` entry's held-out result."""
    key = validation_key(reader)
    if key == 'mode' and value in ('ui', 'prompt'):
        checked = (validation.get('mode') or {}).get('version')
        if isinstance(version, int) and (not isinstance(checked, int) or version > checked):
            return 'mode_ui'
    return key


def game_state(connection: sqlite3.Connection, validation: dict) -> dict | None:
    row = connection.execute("SELECT seq, decision, wall, source_id, frame_sha256 FROM steps WHERE source_id IS NOT NULL "
        "ORDER BY seq DESC LIMIT 1").fetchone()
    if row is None:
        return None
    seq, decision, wall, source_id, sha = row
    readings = {}
    for reader, version, value, confidence, abstain in connection.execute(
            'SELECT reader, reader_version, value, confidence, abstain FROM readings WHERE seq=? ORDER BY reader', (seq,)):
        if reader.startswith('core.'):
            continue
        decoded = loads(value)
        check = validation.get(reading_validation_key(reader, version, decoded, validation))
        readings[reader] = dict(value=decoded, confidence=confidence, abstain=abstain, version=version,
            validation=None if check is None else {'pass': check.get('pass'), 'accuracy': check.get('accuracy'),
                'n': check.get('n'), 'floor': check.get('floor')})
    frame = connection.execute("SELECT value FROM readings WHERE seq=? AND reader='core.frame'", (seq,)).fetchone()
    summary = loads(frame[0]) if frame and frame[0] else {}
    return dict(provenance='read', seq=seq, decision=decision, wall=wall, source_id=source_id, frame_sha256=sha,
        mode=summary.get('mode'), game_time=summary.get('game_time'), identity=summary.get('identity'),
        vitals=summary.get('vitals'), threat=summary.get('threat'), threat_count=summary.get('threat_count'), readings=readings)


# Image evictions happen every few requests; they are listed on the requests route, and never crowd
# rarer findings (handoffs, memory writes, stalls) out of the summary window.
ROUTINE_FINDINGS = ('context_eviction',)


def findings(connection: sqlite3.Connection, limit: int = 100) -> list[dict]:
    kinds = [kind for kind in FINDING_KINDS if kind not in ROUTINE_FINDINGS]
    marks = ','.join('?' * len(kinds))
    rows = connection.execute(
        f'SELECT e.id, e.seq_start, e.seq_end, e.kind, e.source, e.confidence, e.payload, s.decision, s.wall FROM events e '
        f'LEFT JOIN steps s ON s.seq=e.seq_start WHERE e.kind IN ({marks}) ORDER BY e.seq_start DESC, e.id DESC LIMIT ?',
        (*kinds, limit)).fetchall()
    return [dict(id=i, seq_start=a, seq_end=b, kind=k, source=src, confidence=c, payload=loads(p), decision=d, wall=w)
        for i, a, b, k, src, c, p, d, w in rows]


def reader_coverage(info: RunInfo, validation: dict) -> list[dict]:
    rows = []
    for (name, key), row in sorted(info.metrics.items()):
        if name != 'reader.coverage':
            continue
        check = validation.get(validation_key(key))
        rows.append(dict(reader=key, coverage=row.value, count=row.count, denominator=row.denominator, missing=row.missing,
            validation=check))
    return rows


def summary(catalog: Catalog, info: RunInfo, connection: sqlite3.Connection, live: bool, evaluator: dict | None,
            now: float | None = None) -> dict:
    validation = catalog.validation()
    ladder = info.metric('ladder.reached')
    started = connection.execute('SELECT MIN(wall) FROM steps').fetchone()[0]
    routine = connection.execute(f"SELECT COUNT(*) FROM events WHERE kind IN ({','.join('?' * len(ROUTINE_FINDINGS))})",
        ROUTINE_FINDINGS).fetchone()[0]
    return dict(run=info.run, session=info.session, state=info.state, facts=info.facts, labels=info.labels,
        started_wall=started, routine_findings=dict(context_eviction=routine), outcome=outcome(info), decisions=info.decisions, dollars=info.dollars, versions=versions(info), live=live,
        evaluator=evaluator, evaluator_freshness=None if evaluator is None else {
            key: evaluator.get(key) for key in ('running', 'passes', 'last_seq', 'last_pass_wall', 'error', 'finished')},
        latest_step_seq=connection.execute('SELECT MAX(seq) FROM steps').fetchone()[0],
        settled_through=info.meta.get('settled_through'), finish_up=info.meta.get('finish_up'),
        custodian_receipt=custodian_receipt(info),
        pause=pause.conditions(connection, info.facts, time.time() if now is None else now) if live else None,
        game_state=game_state(connection, validation), findings=findings(connection), ladder=ladder,
        metrics=[metric_json(row, validation) for _, row in sorted(info.metrics.items())],
        reader_coverage=reader_coverage(info, validation))


# Steps, frames --------------------------------------------------------------------------------------

STEP_COLUMNS = ("s.seq, s.decision, s.wall, s.kind, s.mode, s.game_time, s.source_id, s.frame_changed, s.dollars, "
                "s.frame_state, r.value FROM steps s LEFT JOIN readings r ON r.seq=s.seq AND r.reader='core.input'")


def _step(row) -> dict:
    seq, decision, wall, kind, mode, game_time, source_id, changed, dollars, state, keys = row
    return dict(seq=seq, decision=decision, wall=wall, kind=kind, mode=mode, game_time=game_time, source_id=source_id,
        frame_changed=None if changed is None else bool(changed), dollars=dollars,
        frame_availability=None if source_id is None else state, keys=loads(keys) or [])


@contextmanager
def read_snapshot(connection: sqlite3.Connection):
    """Every read inside one SQLite read transaction, so they see one committed state of the record: a live pass that
    commits steps or an eviction amendment between two of them is seen by all of them or by none."""
    if connection.in_transaction:
        yield
        return
    connection.execute('BEGIN')
    try:
        yield
    finally:
        connection.execute('ROLLBACK')


def _extent(connection: sqlite3.Connection) -> dict:
    """The record's `step_extent` metadata, kept by each pass that appends steps: no count of the steps table."""
    row = connection.execute("SELECT value FROM metadata WHERE key='step_extent'").fetchone()
    return EMPTY_EXTENT if row is None else loads(row[0])


def steps(connection: sqlite3.Connection, after: int, limit: int, before: int | None = None) -> dict:
    """One page of steps by sequence: after `after` (ascending), or the `limit` steps just before `before`. Each step
    states its frame's availability (`retained`, `evicted` or `missing`; null without a frame). The page carries the
    record's extent (`first_seq`, `last_seq`, `total`), the `previous` cursor of the page before it (a `before` value),
    and `amended_through`, from which `frame_amendments` reports later evictions of steps already read. The rows, the
    extent and `amended_through` are read from one snapshot of the record, so no eviction between them is missed."""
    with read_snapshot(connection):
        extent = _extent(connection)
        first, last = extent['first_seq'], extent['last_seq']
        if before is None:
            rows = connection.execute(f'SELECT {STEP_COLUMNS} WHERE s.seq > ? ORDER BY s.seq LIMIT ?', (after, limit + 1)).fetchall()
            result = page([_step(row) for row in rows], limit, lambda item: item['seq'])
        else:
            rows = connection.execute(f'SELECT {STEP_COLUMNS} WHERE s.seq < ? ORDER BY s.seq DESC LIMIT ?',
                                      (before, limit)).fetchall()[::-1]
            items = [_step(row) for row in rows]
            result = dict(items=items, next=items[-1]['seq'] if items and items[-1]['seq'] != last else None, limit=limit)
        items = result['items']
        return dict(result, first_seq=first, last_seq=last, total=extent['total'],
                    previous=items[0]['seq'] if items and items[0]['seq'] != first else None,
                    amended_through=_amended_through(connection))


def seq_of_source(connection: sqlite3.Connection, source_id: str) -> int:
    if not SOURCE_ID.fullmatch(source_id):
        raise ViewError(400, 'bad_source_id')
    row = connection.execute('SELECT MIN(seq) FROM steps WHERE source_id=?', (source_id,)).fetchone()
    if row[0] is None:
        raise ViewError(404, 'unknown_frame', source_id)
    return row[0]


def _amended_through(connection: sqlite3.Connection) -> int:
    row = connection.execute("SELECT value FROM metadata WHERE key='frame_amended_through'").fetchone()
    return 0 if row is None else int(loads(row[0]))


def frame_amendments(connection: sqlite3.Connection, after: int, limit: int) -> dict:
    """Steps whose frame availability an `evict_source` change amended after amendment `after`, oldest first; a
    page already holding those steps replaces their availability, so a frame evicted after it was loaded is shown
    as evicted rather than as a broken image. The page, its `next` cursor and `amended_through` are read from one
    snapshot of the record, so an amendment committed while the page is read is in all of them or in none."""
    with read_snapshot(connection):
        amended_through = _amended_through(connection)
        # A page ends on a whole amendment, so the `next` cursor (an amendment number) never splits one.
        cut = connection.execute('SELECT frame_amended FROM steps WHERE frame_amended > ? ORDER BY frame_amended '
                                 'LIMIT 1 OFFSET ?', (after, limit - 1)).fetchone()
        through = amended_through if cut is None else cut[0]
        rows = connection.execute('SELECT frame_amended, seq, source_id, frame_state FROM steps WHERE frame_amended > ? '
                                  'AND frame_amended <= ? ORDER BY frame_amended, seq', (after, through)).fetchall()
        items = [dict(amended=a, seq=b, source_id=c, frame_availability=d) for a, b, c, d in rows]
        more = connection.execute('SELECT 1 FROM steps WHERE frame_amended > ? LIMIT 1', (through,)).fetchone() is not None
        return dict(items=items, limit=limit, amended_through=amended_through, next=through if more else None)


_verified_frames: OrderedDict[tuple, str | None] = OrderedDict()
_frame_lock = threading.Lock()
MAX_VERIFIED_FRAMES = 4096


def frame_digest(connection: sqlite3.Connection, source_id: str) -> str:
    if not SOURCE_ID.fullmatch(source_id):
        raise ViewError(400, 'bad_source_id')
    row = connection.execute('SELECT frame_sha256 FROM steps WHERE source_id=? LIMIT 1', (source_id,)).fetchone()
    if row is None or row[0] is None:
        raise ViewError(404, 'unknown_frame', source_id)
    return row[0]


def checked_frame(run_dir: Path, source_id: str, digest: str) -> bytes:
    state, snapshot, data = read_rooted(run_dir, 'sources', f'{source_id}.png')
    if state != 'available':
        from .frame import frame_absence
        raise ViewError(404, frame_absence(run_dir, source_id), source_id)
    if snapshot['sha256'] != digest:
        raise ViewError(409, 'frame_digest_mismatch', source_id)
    if len(data) > MAX_RESPONSE_BYTES:
        raise ViewError(413, 'response_too_large', f'{len(data)} bytes')
    return data


def frame(catalog: Catalog, info: RunInfo, connection: sqlite3.Connection, source_id: str) -> bytes:
    digest = frame_digest(connection, source_id)
    return checked_frame(catalog.need_run_dir(info), source_id, digest)


def _frame_stamp(status):
    return (status.st_dev, status.st_ino, status.st_mtime_ns, status.st_ctime_ns, status.st_size)


def frame_available(catalog: Catalog, info: RunInfo, connection: sqlite3.Connection, source_id: str) -> str | None:
    """Return the frame route's refusal code, or None for verified bytes at this file state."""
    try:
        digest = frame_digest(connection, source_id)
        run_dir = catalog.need_run_dir(info)
    except ViewError as error:
        return error.code
    parts = ('sources', f'{source_id}.png')
    status = rooted_status(run_dir, *parts)
    if status is None or not stat.S_ISREG(status.st_mode):
        from .frame import frame_absence
        return frame_absence(run_dir, source_id)
    stamp = _frame_stamp(status)
    key = (run_dir, source_id, stamp, digest)
    with _frame_lock:
        if key in _verified_frames:
            _verified_frames.move_to_end(key)
            return _verified_frames[key]
        reason = None
        try:
            checked_frame(run_dir, source_id, digest)
        except ViewError as error:
            reason = error.code
        after = rooted_status(run_dir, *parts)
        if reason != 'frame_unavailable' and after is not None and _frame_stamp(after) == stamp:
            _verified_frames[key] = reason
            if len(_verified_frames) > MAX_VERIFIED_FRAMES:
                _verified_frames.popitem(last=False)
        return reason


# Tools, calls, requests ----------------------------------------------------------------------------

def tools(connection: sqlite3.Connection) -> dict:
    per: dict[str, dict] = {}
    transitions: dict[tuple[str, str], int] = {}
    previous: dict[str, str] = {}
    for actor, tool, status, latency, size in connection.execute(
            'SELECT actor, tool, status, latency_ms, result_bytes FROM tool_calls ORDER BY wall, rowid'):
        entry = per.setdefault(tool, dict(tool=tool, calls=0, refused=0, errors=0, result_bytes=0, latencies=[]))
        entry['calls'] += 1
        entry['refused'] += status == 'refused'
        entry['errors'] += status == 'error'
        entry['result_bytes'] += size or 0
        if latency is not None:
            entry['latencies'].append(latency)
        if actor in previous:
            transitions[(previous[actor], tool)] = transitions.get((previous[actor], tool), 0) + 1
        previous[actor] = tool
    rows = []
    for tool, entry in sorted(per.items(), key=lambda kv: -kv[1]['calls']):
        latencies = entry.pop('latencies')
        rows.append(dict(entry, p50_ms=nearest_rank(latencies, .5), p95_ms=nearest_rank(latencies, .95)))
    return dict(tools=rows, transitions=[[a, b, n] for (a, b), n in sorted(transitions.items())])


def calls(connection: sqlite3.Connection, tool: str | None, status: str | None, after: int, limit: int) -> dict:
    where, arguments = ['c.rowid > ?'], [after]
    if tool:
        where.append('c.tool = ?')
        arguments.append(tool)
    if status:
        where.append('c.status = ?')
        arguments.append(status)
    rows = connection.execute(
        'SELECT c.rowid, c.request_id, c.tool_call_id, c.actor, c.decision, c.tool, c.status, c.latency_ms, c.result_bytes, '
        'c.wall, c.operation_id, s.seq, s.source_id FROM tool_calls c LEFT JOIN steps s ON s.operation_id = c.operation_id '
        f'WHERE {" AND ".join(where)} ORDER BY c.rowid LIMIT ?', (*arguments, limit + 1)).fetchall()
    items = [dict(id=a, request_id=b, tool_call_id=c, actor=d, decision=e, tool=f, status=g, latency_ms=h, result_bytes=i, wall=j,
        operation_id=k, step=None if l is None else dict(seq=l, source_id=m)) for a, b, c, d, e, f, g, h, i, j, k, l, m in rows]
    return page(items, limit, lambda item: item['id'])


def requests(connection: sqlite3.Connection, after: int, limit: int) -> dict:
    rows = connection.execute('SELECT rowid, request_id, actor, wall, attempt, input_tokens, cache_read, cache_write, '
        'output_tokens, dollars, retry_class, omitted_images, manifest FROM requests WHERE rowid > ? ORDER BY rowid LIMIT ?',
        (after, limit + 1)).fetchall()
    items = [dict(id=a, request_id=b, actor=c, wall=d, attempt=e, input_tokens=f, cache_read=g, cache_write=h,
        output_tokens=i, dollars=j, retry_class=k, omitted_images=l, manifest=m) for a, b, c, d, e, f, g, h, i, j, k, l, m in rows]
    result = page(items, limit, lambda item: item['id'])
    markers = [dict(kind=kind, seq=seq, wall=wall, payload=loads(payload)) for kind, seq, wall, payload in connection.execute(
        "SELECT e.kind, e.seq_start, s.wall, e.payload FROM events e LEFT JOIN steps s ON s.seq=e.seq_start "
        "WHERE e.kind IN ('context_eviction','handoff') ORDER BY e.seq_start LIMIT 500")]
    return dict(result, markers=markers)


class _RootedStream:
    """File-like wrapper for an already-opened rooted file descriptor, streaming without loading whole."""

    def __init__(self, label: str, stream):
        self._label = label
        self._stream = stream

    def __str__(self) -> str:
        return self._label

    @contextmanager
    def open(self, mode: str = 'rb'):
        if mode != 'rb':
            raise ValueError(f'unsupported mode {mode!r}')
        yield self._stream


def host_events(catalog: Catalog, info: RunInfo, actor: str):
    run_dir = catalog.need_run_dir(info)
    directory = ctx._actor_directory(run_dir, actor)
    if directory is None:
        raise ViewError(404, 'unknown_actor', actor)
    try:
        with opened_directory(run_dir, 'actors', directory.name) as dir_fd:
            fd = os.open(component('host.jsonl'), FILE, dir_fd=dir_fd)
    except FileNotFoundError:
        raise ViewError(404, 'unknown_actor', actor) from None
    except OSError:
        raise ViewError(404, 'host_unavailable', f'{actor}: unreadable') from None
    with os.fdopen(fd, 'rb') as stream:
        try:
            st = os.fstat(stream.fileno())
        except OSError:
            raise ViewError(404, 'host_unavailable', f'{actor}: unreadable') from None
        if not stat.S_ISREG(st.st_mode):
            raise ViewError(404, 'host_unavailable', f'{actor}: unreadable')
        if st.st_size == 0:
            raise ViewError(404, 'host_unavailable', f'{actor}: empty')
        source = _RootedStream(f'actors/{directory.name}/host.jsonl', stream)
        try:
            return read_host(source, directory.name, session=info.session)[1]
        except EvaluationError as exc:
            raise ViewError(409, 'unsupported_host_trace', str(exc)) from exc


def context(catalog: Catalog, info: RunInfo, connection: sqlite3.Connection, request_id: str, actor: str | None) -> dict:
    owners = [a for (a,) in connection.execute('SELECT actor FROM requests WHERE request_id=? ORDER BY rowid', (request_id,))]
    if actor is not None:
        owners = [a for a in owners if a == actor]
    if not owners:
        raise ViewError(404, 'unknown_request', request_id)
    if len(owners) > 1:
        raise ViewError(409, 'ambiguous_request', ','.join(owners))
    events = host_events(catalog, info, owners[0])
    value = ctx.request_context(catalog.need_run_dir(info), owners[0], events, request_id)
    kinds: dict[str, int] = {}
    for part in value['parts']:
        kinds[part['kind']] = kinds.get(part['kind'], 0) + (part.get('bytes') or 0)
    return dict(value, bytes_by_kind=kinds)


# Journal and handoffs ------------------------------------------------------------------------

def memory_store(catalog: Catalog, info: RunInfo):
    try:
        manifest = read_manifest(catalog.need_run_dir(info))
    except EvaluationError as exc:
        raise ViewError(500, 'bad_manifest', str(exc)) from exc
    path = info.meta.get('memory_store') or manifest.get('player_store')
    if not path or not Path(path).is_file():
        return None
    return read_player_store(Path(path))


def handoffs(catalog: Catalog, info: RunInfo, connection: sqlite3.Connection) -> dict:
    rows = connection.execute("SELECT e.seq_start, e.payload, s.decision, s.wall FROM events e LEFT JOIN steps s ON s.seq=e.seq_start "
        "WHERE e.kind='handoff' ORDER BY e.seq_start").fetchall()
    items = []
    run_dir = info.run_dir
    host = read_telemetry(info)
    state_digests = {(mark.actor, mark.fields.get('context_id')): mark.fields['working_state_sha256']
                     for mark in host.working_state_events if mark.fields['event'] == 'handoff'} if host else {}
    for index, (seq, payload, decision, wall) in enumerate(rows):
        value = loads(payload)
        carry = None
        context_id = value.get('context_id')
        if run_dir is not None and isinstance(context_id, str) and SOURCE_ID.fullmatch(context_id):
            state, snapshot, data = read_rooted(run_dir, 'contexts', f'{context_id}.json')
            try:
                carry = snapshot['bytes'] if state == 'available' else None
            except (OSError, EvaluationError):
                pass
        resume = info.metrics.get(('handoff.decisions_to_resume', str(index)))
        ratio = info.metrics.get(('handoff.carry_ratio', str(index)))
        items.append(dict(index=index, seq=seq, decision=decision, wall=wall, actor=value.get('actor'), context_id=context_id,
            context_sha256=value.get('context_sha256'), working_state_sha256=state_digests.get((value.get('actor'), context_id)),
            decisions_to_resume=None if resume is None else resume.value,
            carry_ratio=None if ratio is None else ratio.value, carry_bytes=carry))
    return dict(handoffs=items)
