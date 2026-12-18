"""evaluation-record/2 storage (docs/contracts/evaluation-record.md).

One SQLite file per run and version pair. Raw rows (steps, binding readings, the
core's own `frame` and `input` readings) are appended once; an eviction amends only a
step's frame availability. Derived rows (guarded game time, events and metrics) are made
equal to the pass's derivation in one transaction, writing only the rows that differ, so
a live run can be evaluated incrementally and a finished run deterministically. A live
record also keeps each actor's decoded host-trace prefix, so a live pass reads only
appended trace bytes. Hand-recorded `human` events are never touched by a pass.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import os
from pathlib import Path
import sqlite3
from typing import Any, ClassVar, Iterable, Sequence

from harness.jsonio import canonical, strict_loads

SCHEMA = 'evaluation-record/2'
#: The SQLite layout of the current record: steps carry frame availability and its amendment, the metadata keeps
#: the steps' extent (`step_extent`), and a live record keeps each actor's decoded host-trace prefix (`host_traces`,
#: `host_events`, `host_purposes`), so a live pass reads only appended trace bytes. A record of any other layout is
#: refused, never migrated; it is re-scored.
STORAGE_VERSION = 5
#: The `step_extent` of a record without steps.
EMPTY_EXTENT = dict(first_seq=None, last_seq=None, total=0)
CORE_VERSION = 6
EVENT_SOURCES = ('harness', 'reader', 'derived', 'player_claim', 'human')
EVENT_KINDS = ('mode_change', 'long_activity', 'no_effect', 'loop', 'ineffective_repeat', 'vital_change', 'threat_change',
    'milestone', 'death', 'handoff', 'memory_read',
    'custody_stop', 'continuity', 'context_eviction', 'tool_refused', 'episode', 'run_end')
#: Events a pass never rewrites: hand-recorded rows and lineage continuity.
PRESERVED = "source = 'human' OR kind = 'continuity'"


class EvaluationError(Exception):
    """An input or record that cannot be read as the current contract; never guessed around."""


class RecordIncompatible(EvaluationError):
    """An existing record file that is not a current evaluation record (another version, or not one at all), so no
    pass can continue it; unlike a failure to read it just now, which says nothing about its contents."""


def dumps(value: object) -> str:
    return canonical(value, sort_keys=True)


def loads(text: str | bytes | None, where: str = 'evaluation record') -> Any:
    """The one JSON decoder of the evaluation side. A malformed document, a duplicate key or a
    non-finite number is an `EvaluationError` naming `where`; `None` (a nullable column) stays `None`."""
    if text is None:
        return None
    try:
        return strict_loads(text)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise EvaluationError(f'{where}: malformed JSON ({exc})') from exc


@dataclass(frozen=True)
class StepRow:
    seq: int
    operation_id: str
    actor: str
    kind: str
    wall: float
    decision: int | None
    tokens: int | None
    dollars: float | None
    game_time: int | None
    mode: str
    source_id: str | None
    frame_sha256: str | None
    frame_changed: bool | None
    #: The frame's pixel availability: `retained`, `evicted` or `missing`, or None for a step without a frame. An
    #: `evict_source` change read after the step amends it to `evicted` (see `RecordWriter.amend_evicted`).
    frame_state: str | None = None


FRAME_STATES = ('retained', 'evicted', 'missing')


@dataclass(frozen=True)
class ReadingRow:
    seq: int
    reader: str
    reader_version: int
    value: object | None
    confidence: float | None
    abstain: str | None


@dataclass(frozen=True)
class EventRow:
    kinds: ClassVar[tuple[str, ...]] = EVENT_KINDS
    seq_start: int
    seq_end: int
    kind: str
    source: str
    confidence: float | None
    payload: dict

    def __post_init__(self) -> None:
        if self.kind not in self.kinds:
            raise ValueError(f'unknown event kind {self.kind!r}')
        if self.source not in EVENT_SOURCES:
            raise ValueError(f'unknown event source {self.source!r}')
        if self.confidence is not None and not 0.0 <= self.confidence <= 1.0:
            raise ValueError('event confidence must be within 0..1')

    def sort_key(self) -> tuple:
        return (self.seq_start, self.seq_end, self.kind, dumps(self.payload))


@dataclass(frozen=True)
class MetricRow:
    """`count` and `denominator` are stored for every metric; `denominator` is NULL only where
    the contract's table gives none ("—"). `key` names the member of a multi-valued metric (a reader,
    a percentile, a status, a handoff index) and is the empty string for a single-valued one."""

    name: str
    version: int
    value: object | None
    count: int | None
    denominator: float | None
    missing: str | None
    key: str = ''


TOOL_STATUSES = ('ok', 'error', 'refused')


@dataclass(frozen=True)
class ToolCallRow:
    """One tool call from host `tool-start`, `tool-result` and `tool-refused`. `operation_id` names the
    computer operation the call created, where the result carries one."""

    request_id: str
    tool_call_id: str
    actor: str
    decision: int | None
    tool: str
    status: str
    latency_ms: float | None
    result_bytes: int | None
    wall: float | None
    operation_id: str | None = None


@dataclass(frozen=True)
class RequestRow:
    """One HTTP attempt. `attempt` counts attempts of one logical request from 1; `retry_class` is set on
    an attempt the host judged retryable; `manifest` is `exact` when a context-manifest event exists."""

    request_id: str
    actor: str
    wall: float | None
    attempt: int
    input_tokens: int | None
    cache_read: int | None
    cache_write: int | None
    output_tokens: int | None
    dollars: float | None
    retry_class: str | None
    omitted_images: int | None
    manifest: str


def number(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def record_path(root: Path, session: str, binding_id: str, binding_version: int) -> Path:
    return Path(root) / session / f'{CORE_VERSION}-{binding_id}-{binding_version}.sqlite3'


def _ddl(event_kinds: Sequence[str]) -> str:
    return f'''
CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE steps(seq INTEGER PRIMARY KEY, operation_id TEXT NOT NULL UNIQUE, actor TEXT NOT NULL,
    kind TEXT NOT NULL, wall REAL NOT NULL, decision INTEGER, tokens INTEGER, dollars REAL, game_time INTEGER,
    mode TEXT NOT NULL, source_id TEXT, frame_sha256 TEXT, frame_changed INTEGER,
    frame_state TEXT CHECK(frame_state IS NULL OR frame_state IN ({','.join(repr(s) for s in FRAME_STATES)})),
    frame_amended INTEGER);
CREATE INDEX steps_source ON steps(source_id);
CREATE INDEX steps_amended ON steps(frame_amended) WHERE frame_amended IS NOT NULL;
CREATE INDEX steps_wall ON steps(wall, seq);
CREATE INDEX steps_last_capture ON steps(seq) WHERE source_id IS NOT NULL;
CREATE TABLE host_traces(directory TEXT PRIMARY KEY, actor TEXT, offset INTEGER NOT NULL, line INTEGER NOT NULL,
    count INTEGER NOT NULL, closed INTEGER NOT NULL DEFAULT 0);
CREATE INDEX host_traces_open ON host_traces(directory) WHERE closed=0;
CREATE TABLE host_events(actor TEXT NOT NULL, offset INTEGER NOT NULL, line INTEGER NOT NULL, type TEXT NOT NULL,
    wall REAL, monotonic_ms REAL, fields TEXT NOT NULL, PRIMARY KEY(actor, offset));
CREATE INDEX host_events_by_wall ON host_events(wall);
CREATE TABLE host_purposes(directory TEXT NOT NULL, request_id TEXT NOT NULL, purpose TEXT NOT NULL,
    PRIMARY KEY(directory, request_id));
CREATE TABLE readings(seq INTEGER NOT NULL REFERENCES steps(seq), reader TEXT NOT NULL,
    reader_version INTEGER NOT NULL, value TEXT, confidence REAL, abstain TEXT,
    PRIMARY KEY(seq, reader), CHECK(abstain IS NULL OR value IS NULL));
CREATE TABLE events(id INTEGER PRIMARY KEY AUTOINCREMENT, seq_start INTEGER NOT NULL, seq_end INTEGER NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ({','.join(repr(k) for k in event_kinds)})),
    source TEXT NOT NULL CHECK(source IN ({','.join(repr(s) for s in EVENT_SOURCES)})),
    confidence REAL CHECK(confidence IS NULL OR confidence BETWEEN 0 AND 1), payload TEXT NOT NULL);
CREATE INDEX events_by_seq ON events(seq_start, kind);
CREATE INDEX human_milestones ON events(id) WHERE source='human' AND kind='milestone';
CREATE TABLE live_state(domain TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, PRIMARY KEY(domain, key));
CREATE TABLE live_host_starts(actor TEXT NOT NULL, wall REAL NOT NULL, line INTEGER NOT NULL, decision INTEGER NOT NULL,
    PRIMARY KEY(actor, wall, line));
CREATE TABLE live_event_walls(event_id INTEGER PRIMARY KEY REFERENCES events(id), wall REAL);
CREATE INDEX live_event_by_wall ON live_event_walls(wall);
CREATE TABLE live_samples(series TEXT NOT NULL, prefix BLOB NOT NULL, histogram TEXT NOT NULL,
    PRIMARY KEY(series, prefix));
CREATE TABLE live_clock_alternatives(candidate INTEGER NOT NULL, seq INTEGER NOT NULL, delta TEXT NOT NULL,
    PRIMARY KEY(candidate, seq));
CREATE TABLE live_episode_alternatives(candidate INTEGER NOT NULL, seq INTEGER NOT NULL, payload TEXT,
    PRIMARY KEY(candidate, seq));
CREATE TABLE live_handoffs(ordinal INTEGER PRIMARY KEY, actor TEXT NOT NULL, rank INTEGER NOT NULL, resumed INTEGER, ratio REAL);
CREATE INDEX live_handoffs_pending ON live_handoffs(ordinal, rank) WHERE resumed IS NULL;
CREATE INDEX live_handoffs_actor ON live_handoffs(actor);
CREATE TABLE metrics(name TEXT NOT NULL, key TEXT NOT NULL DEFAULT '', version INTEGER NOT NULL, value TEXT,
    count INTEGER, denominator REAL, missing TEXT, PRIMARY KEY(name, key));
CREATE TABLE run_facts(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE tool_calls(request_id TEXT NOT NULL, tool_call_id TEXT NOT NULL, actor TEXT NOT NULL, decision INTEGER,
    tool TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ({','.join(repr(s) for s in TOOL_STATUSES)})),
    latency_ms REAL, result_bytes INTEGER, wall REAL, operation_id TEXT, PRIMARY KEY(actor, request_id, tool_call_id));
CREATE INDEX tool_calls_by_wall ON tool_calls(wall);
CREATE TABLE requests(request_id TEXT NOT NULL, actor TEXT NOT NULL, wall REAL, attempt INTEGER NOT NULL,
    input_tokens INTEGER, cache_read INTEGER, cache_write INTEGER, output_tokens INTEGER, dollars REAL,
    retry_class TEXT, omitted_images INTEGER, manifest TEXT NOT NULL CHECK(manifest IN ('exact','absent')),
    PRIMARY KEY(actor, request_id));
CREATE INDEX requests_by_wall ON requests(wall);
PRAGMA user_version={STORAGE_VERSION};
'''


class RecordWriter:
    """Create or reopen one record. All writes of one pass share a transaction."""

    def __init__(self, path: Path, connection: sqlite3.Connection) -> None:
        self.path = path
        self.connection = connection

    @classmethod
    def create(cls, path: Path, metadata: dict[str, object], *, replace: bool = False,
               event_kinds: Sequence[str] = EVENT_KINDS) -> 'RecordWriter':
        path = Path(path)
        if path.exists():
            if not replace:
                raise EvaluationError(f'{path}: an evaluation record for these versions exists; pass replace=True to rewrite it')
            for suffix in ('', '-wal', '-shm'):
                Path(str(path) + suffix).unlink(missing_ok=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path, timeout=1, isolation_level=None)
        connection.execute('PRAGMA journal_mode=WAL')
        connection.execute('PRAGMA foreign_keys=ON')
        writer = cls(path, connection)
        connection.execute('BEGIN IMMEDIATE')
        try:
            for statement in _ddl(event_kinds).split(';\n'):
                if statement.strip():
                    connection.execute(statement)
            writer.set_metadata({'schema': SCHEMA, **metadata})
            connection.execute('COMMIT')
        except BaseException:
            connection.execute('ROLLBACK')
            connection.close()
            raise
        return writer

    @classmethod
    def open(cls, path: Path) -> 'RecordWriter':
        path = Path(path)
        if not path.is_file():
            raise EvaluationError(f'{path}: no evaluation record to append to')
        connection = sqlite3.connect(path, timeout=1, isolation_level=None)
        _check_record(connection, path)
        connection.execute('PRAGMA foreign_keys=ON')
        return cls(path, connection)

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> 'RecordWriter':
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def transaction(self) -> '_Transaction':
        return _Transaction(self.connection)

    def set_metadata(self, values: dict[str, object]) -> None:
        self.connection.executemany('INSERT INTO metadata VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value '
            'WHERE metadata.value IS NOT excluded.value', [(key, dumps(value)) for key, value in values.items()])

    def metadata(self) -> dict[str, Any]:
        return {key: loads(value) for key, value in self.connection.execute('SELECT key,value FROM metadata')}

    def append_steps(self, steps: Iterable[StepRow], readings: Iterable[ReadingRow]) -> None:
        """Insert steps and their readings, and advance the record's `step_extent` (`first_seq`, `last_seq`,
        `total`) in the same transaction, so a page states the extent without counting the steps table."""
        steps = list(steps)
        self.connection.executemany('INSERT INTO steps VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)', [
            (s.seq, s.operation_id, s.actor, s.kind, s.wall, s.decision, s.tokens, s.dollars, s.game_time, s.mode,
             s.source_id, s.frame_sha256, None if s.frame_changed is None else int(s.frame_changed), s.frame_state)
            for s in steps])
        if steps:
            extent = self.metadata_value('step_extent') or EMPTY_EXTENT
            seqs = [s.seq for s in steps]
            first = min(seqs) if extent['first_seq'] is None else min(extent['first_seq'], *seqs)
            last = max(seqs) if extent['last_seq'] is None else max(extent['last_seq'], *seqs)
            self.set_metadata(dict(step_extent=dict(first_seq=first, last_seq=last, total=extent['total'] + len(seqs))))
        self.connection.executemany('INSERT INTO readings VALUES(?,?,?,?,?,?)', [
            (r.seq, r.reader, r.reader_version, None if r.value is None else dumps(r.value), r.confidence, r.abstain)
            for r in readings])

    def amend_evicted(self, sources: Iterable[str]) -> int:
        """Mark the recorded steps of each evicted source `evicted`, stamped with this pass's amendment number, and
        return how many steps changed. Only the frame's availability changes: every reading was taken from verified
        pixels before they were reclaimed and stays as recorded, so no derived row depends on an eviction."""
        sources = sorted(set(sources))
        if not sources:
            return 0
        amendment = int(self.metadata_value('frame_amended_through', 0)) + 1
        changed = 0
        for source in sources:
            changed += self.connection.execute(
                "UPDATE steps SET frame_state='evicted', frame_amended=? WHERE source_id=? "
                "AND frame_state IS NOT 'evicted'", (amendment, source)).rowcount
        if changed:
            self.set_metadata(dict(frame_amended_through=amendment))
        return changed

    def metadata_value(self, key: str, default: object = None) -> Any:
        row = self.connection.execute('SELECT value FROM metadata WHERE key=?', (key,)).fetchone()
        return default if row is None else loads(row[0])

    def last_step(self, *, with_frame: bool = False) -> StepRow | None:
        """The last recorded step (with a frame, when asked), read by the primary key, never by a scan of the record."""
        where = 'WHERE source_id IS NOT NULL ' if with_frame else ''
        rows = read_steps(self.connection, f'{where}ORDER BY seq DESC LIMIT 1')
        return rows[0] if rows else None

    def replace_readings(self, reader: str, readings: Sequence[ReadingRow]) -> None:
        """Make `reader`'s rows exactly `readings`, writing only the rows that differ."""
        new = {r.seq: (r.reader_version, None if r.value is None else dumps(r.value), r.confidence, r.abstain) for r in readings}
        old = {row[0]: tuple(row[1:]) for row in self.connection.execute(
            'SELECT seq, reader_version, value, confidence, abstain FROM readings WHERE reader=?', (reader,))}
        self.connection.executemany('DELETE FROM readings WHERE seq=? AND reader=?',
                                    [(seq, reader) for seq in old.keys() - new.keys()])
        self.connection.executemany('INSERT OR REPLACE INTO readings VALUES(?,?,?,?,?,?)',
                                    [(seq, reader, *row) for seq, row in new.items() if old.get(seq) != row])

    def set_game_times(self, times: Sequence[tuple[int, int | None]]) -> None:
        old = dict(self.connection.execute('SELECT seq, game_time FROM steps'))
        self.connection.executemany('UPDATE steps SET game_time=? WHERE seq=?',
                                    [(t, seq) for seq, t in times if seq in old and old[seq] != t])

    def replace_events(self, events: Sequence[EventRow]) -> None:
        """Make the derived events exactly `events`, numbered in order after every preserved event.

        The result is the same as deleting them all and inserting them again; only the rows after the longest
        unchanged prefix are written, so a pass that appends at the end of a run touches the end of the table."""
        ordered = [(e.seq_start, e.seq_end, e.kind, e.source, e.confidence, dumps(e.payload))
                   for e in sorted(events, key=EventRow.sort_key)]
        preserved = self.connection.execute(f'SELECT COALESCE(MAX(id),0) FROM events WHERE {PRESERVED}').fetchone()[0]
        old = self.connection.execute(f'SELECT id, seq_start, seq_end, kind, source, confidence, payload FROM events '
                                      f'WHERE NOT ({PRESERVED}) ORDER BY id').fetchall()
        start = preserved + 1
        if any(row[0] != start + index for index, row in enumerate(old)):
            self.connection.execute(f'DELETE FROM events WHERE NOT ({PRESERVED})')
            start = (self.connection.execute('SELECT COALESCE(MAX(id),0) FROM events').fetchone()[0]) + 1
            old, same = [], 0
        else:
            same = 0
            while same < min(len(old), len(ordered)) and tuple(old[same][1:]) == ordered[same]:
                same += 1
            self.connection.execute(f'DELETE FROM events WHERE NOT ({PRESERVED}) AND id >= ?', (start + same,))
        self.connection.executemany('INSERT INTO events VALUES(?,?,?,?,?,?,?)',
                                    [(start + index, *row) for index, row in enumerate(ordered) if index >= same])

    def replace_continuity(self, events: Sequence[EventRow]) -> None:
        self.connection.execute("DELETE FROM events WHERE kind='continuity'")
        start = (self.connection.execute('SELECT COALESCE(MAX(id),0) FROM events').fetchone()[0]) + 1
        self.connection.executemany('INSERT INTO events VALUES(?,?,?,?,?,?,?)', [
            (start + index, e.seq_start, e.seq_end, e.kind, e.source, e.confidence, dumps(e.payload))
            for index, e in enumerate(sorted(events, key=EventRow.sort_key))])

    @staticmethod
    def _metric_values(metrics: Sequence[MetricRow]) -> list[tuple]:
        return [(m.name, m.key, m.version, None if m.value is None else dumps(m.value), m.count, m.denominator, m.missing)
            for m in metrics]

    def replace_metrics(self, metrics: Sequence[MetricRow], *, keep: Sequence[str] = ()) -> None:
        """Make the metrics exactly `metrics` plus the kept names' rows, writing only the rows that differ."""
        new = {(row[0], row[1]): row for row in self._metric_values(metrics)}
        old = {(row[0], row[1]): row for row in self.connection.execute(
            'SELECT name, key, version, value, count, denominator, missing FROM metrics')}
        self.connection.executemany('DELETE FROM metrics WHERE name=? AND key=?',
                                    [k for k in old.keys() - new.keys() if k[0] not in keep])
        self.connection.executemany('INSERT OR REPLACE INTO metrics VALUES(?,?,?,?,?,?,?)',
                                    [row for k, row in new.items() if old.get(k) != row])

    def upsert_metrics(self, metrics: Sequence[MetricRow], *, replace: bool = True) -> None:
        verb = 'REPLACE' if replace else 'IGNORE'
        self.connection.executemany(f'INSERT OR {verb} INTO metrics VALUES(?,?,?,?,?,?,?)', self._metric_values(metrics))

    def update_metrics(self, metrics: Sequence[MetricRow]) -> None:
        self.connection.executemany(
            'INSERT INTO metrics VALUES(?,?,?,?,?,?,?) ON CONFLICT(name,key) DO UPDATE SET version=excluded.version, '
            'value=excluded.value,count=excluded.count,denominator=excluded.denominator,missing=excluded.missing '
            'WHERE (metrics.version,metrics.value,metrics.count,metrics.denominator,metrics.missing) IS NOT '
            '(excluded.version,excluded.value,excluded.count,excluded.denominator,excluded.missing)',
            self._metric_values(metrics))

    def replace_run_facts(self, facts: dict[str, object]) -> None:
        new = {k: dumps(v) for k, v in facts.items()}
        old = dict(self.connection.execute('SELECT key, value FROM run_facts'))
        self.connection.executemany('DELETE FROM run_facts WHERE key=?', [(k,) for k in old.keys() - new.keys()])
        self.connection.executemany('INSERT OR REPLACE INTO run_facts VALUES(?,?)',
                                    [(k, v) for k, v in sorted(new.items()) if old.get(k) != v])

    def _replace_keyed(self, table: str, columns: Sequence[str], width: int, rows: Sequence[tuple]) -> None:
        """Make `table` exactly `rows` (keyed by their first `width` columns): a changed row is updated in place and a
        new one appended, so the insertion order a full rewrite would give is kept and unchanged rows are not written."""
        key = columns[:width]
        where = ' AND '.join(f'{c}=?' for c in key)
        old = {row[:width]: row for row in self.connection.execute(f'SELECT {",".join(columns)} FROM {table}')}
        new = {row[:width]: row for row in rows}
        self.connection.executemany(f'DELETE FROM {table} WHERE {where}', list(old.keys() - new.keys()))
        self.connection.executemany(f'UPDATE {table} SET {",".join(f"{c}=?" for c in columns[width:])} WHERE {where}',
                                    [(*row[width:], *k) for k, row in new.items() if k in old and old[k] != row])
        self.connection.executemany(f'INSERT INTO {table}({",".join(columns)}) VALUES({",".join("?" * len(columns))})',
                                    [row for k, row in new.items() if k not in old])

    def replace_host_rows(self, calls: Sequence[ToolCallRow], requests: Sequence[RequestRow]) -> None:
        """The host-derived `tool_calls` and `requests` tables, exactly as derived from the whole trace on this pass."""
        self._replace_keyed('tool_calls', ('actor', 'request_id', 'tool_call_id', 'decision', 'tool', 'status',
                                           'latency_ms', 'result_bytes', 'wall', 'operation_id'), 3,
            [(c.actor, c.request_id, c.tool_call_id, c.decision, c.tool, c.status, c.latency_ms, c.result_bytes, c.wall,
              c.operation_id) for c in calls])
        self._replace_keyed('requests', ('actor', 'request_id', 'wall', 'attempt', 'input_tokens', 'cache_read',
                                         'cache_write', 'output_tokens', 'dollars', 'retry_class', 'omitted_images',
                                         'manifest'), 2,
            [(r.actor, r.request_id, r.wall, r.attempt, r.input_tokens, r.cache_read, r.cache_write, r.output_tokens,
              r.dollars, r.retry_class, r.omitted_images, r.manifest) for r in requests])

    # A live record's decoded host-trace prefix --------------------------------------------------

    def open_host_cursors(self):
        from .sources import HostCursor

        return {name: HostCursor(*row) for name, *row in self.connection.execute(
            'SELECT directory, offset, line, count, actor FROM host_traces WHERE closed=0')}

    def append_host(self, directory: str, actor: str | None, offset: int, line: int, count: int,
                    events: Sequence[tuple], *, closed: bool = False) -> None:
        """Record one trace's new decoded events at their original byte positions and save its cursor."""
        self.connection.executemany('INSERT INTO host_events VALUES(?,?,?,?,?,?,?)',
                                    [(actor, byte, line_, kind, wall, ms, dumps(fields))
                                     for byte, line_, kind, wall, ms, fields in events])
        self.connection.execute('INSERT OR REPLACE INTO host_traces VALUES(?,?,?,?,?,?)',
                                (directory, actor, offset, line, count, closed))

    def purposes(self, directory: str) -> 'PurposeIndex':
        return PurposeIndex(self.connection, directory)

    # Reads over the stored record ----------------------------------------------------------

    def steps(self) -> list[StepRow]:
        return read_steps(self.connection)

    def readings(self) -> list[ReadingRow]:
        return read_readings(self.connection)

    def events(self) -> list[dict]:
        return read_events(self.connection)


class _Transaction:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def __enter__(self) -> None:
        self.connection.execute('BEGIN IMMEDIATE')

    def __exit__(self, exc_type: object, *_: object) -> None:
        self.connection.execute('ROLLBACK' if exc_type else 'COMMIT')


class PurposeIndex:
    """The persisted `request_id -> purpose` index of one live trace, read and written one request at a time."""

    def __init__(self, connection: sqlite3.Connection, directory: str) -> None:
        self.connection, self.directory = connection, directory

    def get(self, key: str) -> str | None:
        row = self.connection.execute('SELECT purpose FROM host_purposes WHERE directory=? AND request_id=?',
                                      (self.directory, key)).fetchone()
        return None if row is None else row[0]

    def __setitem__(self, key: str, purpose: str) -> None:
        self.connection.execute('INSERT OR REPLACE INTO host_purposes VALUES(?,?,?)', (self.directory, key, purpose))


def read_steps(connection: sqlite3.Connection, clause: str = 'ORDER BY seq') -> list[StepRow]:
    return [StepRow(*row[:12], None if row[12] is None else bool(row[12]), row[13]) for row in connection.execute(
        'SELECT seq,operation_id,actor,kind,wall,decision,tokens,dollars,game_time,mode,source_id,frame_sha256,'
        f'frame_changed,frame_state FROM steps {clause}')]


def read_readings(connection: sqlite3.Connection) -> list[ReadingRow]:
    return [ReadingRow(r[0], r[1], r[2], loads(r[3]), r[4], r[5]) for r in connection.execute(
        'SELECT seq,reader,reader_version,value,confidence,abstain FROM readings ORDER BY seq, reader')]


def read_events(connection: sqlite3.Connection) -> list[dict]:
    return [dict(id=r[0], seq_start=r[1], seq_end=r[2], kind=r[3], source=r[4], confidence=r[5], payload=loads(r[6]))
        for r in connection.execute('SELECT id,seq_start,seq_end,kind,source,confidence,payload FROM events ORDER BY id')]


def connect_readonly(path: Path, timeout: float) -> sqlite3.Connection:
    """A read-only SQLite connection that writes nothing beside `path`.

    A writable store (a live run, or a record a live pass is still updating) opens with `mode=ro`, so
    rows in its write-ahead log stay visible. A sealed store, whose file or directory is not writable,
    cannot open a write-ahead-log database with `mode=ro`; it opens with `immutable=1`, which ignores
    the log, so a sealed store whose `-wal` is not empty is refused, never read incomplete (the rule of
    `harness.trace.stores.sealed`). A symlinked `path` is judged by its target, whose directory holds
    the sidecars SQLite uses."""
    target = Path(path).resolve()
    uri = target.as_uri() + '?mode=ro'
    if not (os.access(target, os.W_OK) and os.access(target.parent, os.W_OK)):
        wal = Path(f'{target}-wal')
        if wal.is_file() and wal.stat().st_size > 0:
            raise EvaluationError(f'{path}: sealed read-only store with an un-checkpointed write-ahead log '
                f'({wal}, {wal.stat().st_size} bytes); it would read incomplete')
        uri += '&immutable=1'
    return sqlite3.connect(uri, uri=True, timeout=timeout)


def open_readonly(path: Path) -> sqlite3.Connection:
    """Read-only access to a finished, sealed or live record for comparison and views (see `connect_readonly`)."""
    path = Path(path)
    if not path.is_file():
        raise EvaluationError(f'{path}: missing evaluation record')
    connection = connect_readonly(path, 1)
    _check_record(connection, path)
    return connection


#: SQLite failures that say nothing about the file's contents: it is busy, locked or could not be read just now.
TRANSIENT_SQLITE = ('SQLITE_BUSY', 'SQLITE_LOCKED', 'SQLITE_CANTOPEN', 'SQLITE_NOMEM', 'SQLITE_INTERRUPT', 'SQLITE_PROTOCOL')


def _check_record(connection: sqlite3.Connection, path: Path) -> None:
    """Close the connection and raise unless this is a current evaluation-record/2 file: `RecordIncompatible` when
    the file is another schema version or not an evaluation record at all, a plain `EvaluationError` when it could
    not be read just now (busy, locked or an I/O error)."""
    try:
        version = connection.execute('PRAGMA user_version').fetchone()[0]
        row = connection.execute("SELECT value FROM metadata WHERE key='schema'").fetchone()
    except sqlite3.Error as exc:
        connection.close()
        name = getattr(exc, 'sqlite_errorname', '') or ''
        transient = name in TRANSIENT_SQLITE or name.startswith('SQLITE_IOERR')
        raise (EvaluationError if transient else RecordIncompatible)(f'{path}: not an evaluation record ({exc})') from exc
    found = loads(row[0]) if row else None
    if version != STORAGE_VERSION or found != SCHEMA:
        connection.close()
        raise RecordIncompatible(f'{path}: unsupported evaluation record version {found!r} (user_version {version}); '
            f'current is {SCHEMA}')


def read_metadata(connection: sqlite3.Connection) -> dict[str, Any]:
    return {key: loads(value) for key, value in connection.execute('SELECT key,value FROM metadata')}


def read_metrics(connection: sqlite3.Connection) -> dict[tuple[str, str], MetricRow]:
    """Every metric row keyed by (name, key); a single-valued metric has the empty key."""
    return {(r[0], r[1]): MetricRow(r[0], r[2], loads(r[3]), r[4], r[5], r[6], r[1])
        for r in connection.execute('SELECT name,key,version,value,count,denominator,missing FROM metrics ORDER BY name,key')}


def read_run_facts(connection: sqlite3.Connection) -> dict[str, Any]:
    return {key: loads(value) for key, value in connection.execute('SELECT key,value FROM run_facts ORDER BY key')}


def read_tool_calls(connection: sqlite3.Connection) -> list[ToolCallRow]:
    return [ToolCallRow(*row) for row in connection.execute(
        'SELECT request_id,tool_call_id,actor,decision,tool,status,latency_ms,result_bytes,wall,operation_id '
        'FROM tool_calls ORDER BY wall, rowid')]


def read_requests(connection: sqlite3.Connection) -> list[RequestRow]:
    return [RequestRow(*row) for row in connection.execute(
        'SELECT request_id,actor,wall,attempt,input_tokens,cache_read,cache_write,output_tokens,dollars,retry_class,'
        'omitted_images,manifest FROM requests ORDER BY wall, rowid')]
