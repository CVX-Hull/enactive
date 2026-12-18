"""Fresh mechanical evidence and one serialized SQLite writer."""
from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
import fcntl
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import threading
import time
from typing import Any

from harness.finish_up import CAUSE_DISK_PRESSURE, read_finish_up_request, request_finish_up, sync_directory

from .protocol import (
    DEFAULT_STORAGE_POLICY, MAX_FRAME_BYTES, OPERATION_SCHEMA, SESSION_SCHEMA, ControlError,
    actor_id_ordinal, canonical, decode_json, source, validate_native_id, validate_storage_policy,
)

STORE_SCHEMA = SESSION_SCHEMA
STORE_USER_VERSION = 3
STORE_READ_LOCK = 'store-read.lock'
STORE_CLOSING_MARKER = 'store-closing.json'
WAL_JOURNAL_SIZE_LIMIT = 64 * 1024 * 1024
BUSY_TIMEOUT_MS = 250
#: Why an operation the custodian never finalized has no settled delivery or observation.
CUSTODY_ENDED_REASON = 'Custodian ended before the operation was finalized'


def durable_progress(kind: str, actions: object, intents: list[tuple[str, int | None, dict | None]]
                     ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """The delivery and observation facts an operation's durable native rows establish by themselves.

    `intents` are `(request_kind, action_index, receipt or None)`. Every native request is durable
    before any byte is published, so an action with no intent was never attempted; an intent with no
    receipt is unresolved. A wait counts as delivered only when a later request proves it elapsed.
    Read-only: this never fabricates a receipt or changes the stored final record."""
    if kind not in ('input', 'observe'):
        return None, None
    delivery = None
    if kind == 'input':
        actions = actions if isinstance(actions, list) else []
        inputs = {index: receipt for request, index, receipt in intents if request == 'input'}
        later = max([index for index in inputs] + ([len(actions)] if any(
            request == 'observe' for request, _, _ in intents) else []), default=-1)
        delivered, remaining, reason = 0, 'none', None
        for index, action in enumerate(actions):
            if isinstance(action, dict) and action.get('type') == 'wait':
                if index < later:
                    delivered += 1
                    continue
                remaining, reason = 'not_attempted', CUSTODY_ENDED_REASON
                break
            if index not in inputs:
                remaining, reason = 'not_attempted', CUSTODY_ENDED_REASON
                break
            receipt = inputs[index]
            if receipt is None:
                remaining, reason = 'unresolved', CUSTODY_ENDED_REASON
                break
            if receipt.get('disposition') != 'delivered':
                remaining = 'unresolved' if receipt.get('disposition') in ('partial', 'unknown') else 'refused'
                reason = receipt.get('reason') if isinstance(receipt.get('reason'), str) else CUSTODY_ENDED_REASON
                break
            delivered += 1
        delivery = dict(actions=len(actions), delivered=delivered, remaining=remaining, reason=reason)
        if remaining != 'none':
            return delivery, dict(status='skipped', reason='Delivery ended before observation')
    return delivery, _durable_observation(intents)


def _durable_observation(intents: list[tuple[str, int | None, dict | None]]) -> dict[str, Any]:
    observed = [receipt for request, _, receipt in intents if request == 'observe']
    if not observed:
        return dict(status='skipped', reason=CUSTODY_ENDED_REASON)
    receipt = observed[-1]
    if receipt is None:
        return dict(status='unresolved', reason=CUSTODY_ENDED_REASON)
    if receipt.get('frame') is not None:
        return dict(status='captured', reason=None)
    reason = receipt.get('reason') if isinstance(receipt.get('reason'), str) else CUSTODY_ENDED_REASON
    return dict(status='unresolved' if receipt.get('disposition') in ('partial', 'unknown') else 'refused',
                reason=reason)


class SessionStore:
    """One current store, never a route to reconstruct live custody."""

    def __init__(self, directory: Path, session: str, storage: dict[str, Any] | None = None) -> None:
        self.directory = directory
        self.session = session
        self.storage = validate_storage_policy(DEFAULT_STORAGE_POLICY if storage is None else storage)
        self.path = directory / 'session.sqlite3'
        if self.path.exists():
            raise ControlError('Session store exists; no authority restoration')
        self.lock = threading.RLock()
        self._seal: dict[str, Any] | None = None
        # Only this writer tombstones rows. Track its interrupted unlinks so a
        # retention pass need not re-scan every historical eviction.
        self._pending_unlinks: set[str] = set()
        # Publish the read lock before opening SQLite so a concurrent reader never observes
        # session.sqlite3 without store-read.lock during startup (#1206).
        (directory / STORE_READ_LOCK).touch(mode=0o600, exist_ok=True)
        self.connection = sqlite3.connect(self.path, timeout=BUSY_TIMEOUT_MS / 1000, check_same_thread=False)
        self.connection.execute('PRAGMA foreign_keys=ON')
        self.connection.execute('PRAGMA journal_mode=WAL')
        self.connection.execute('PRAGMA synchronous=FULL')
        self.connection.execute(f'PRAGMA journal_size_limit={WAL_JOURNAL_SIZE_LIMIT}')
        self.connection.execute('PRAGMA wal_autocheckpoint=1000')
        self.connection.execute(f'PRAGMA busy_timeout={BUSY_TIMEOUT_MS}')
        self.connection.executescript(f'''
            CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE session_state(singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                session TEXT NOT NULL, settled_through INTEGER NOT NULL DEFAULT 0,
                sealed INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE actors(id TEXT PRIMARY KEY,ordinal INTEGER NOT NULL UNIQUE,
                token_hash TEXT NOT NULL UNIQUE,
                stage TEXT NOT NULL CHECK(stage IN ('active','sealed','quiescent')));
            CREATE UNIQUE INDEX sole_active_actor ON actors(stage) WHERE stage='active';
            CREATE TABLE operations(seq INTEGER PRIMARY KEY AUTOINCREMENT,
                id TEXT NOT NULL UNIQUE, actor TEXT NOT NULL REFERENCES actors(id),
                kind TEXT NOT NULL CHECK(kind IN ('input','observe','handoff')),
                created_wall REAL NOT NULL,deadline REAL NOT NULL,input_json TEXT NOT NULL,
                final_json TEXT, status TEXT NOT NULL DEFAULT 'pending', settled INTEGER NOT NULL DEFAULT 0);
            CREATE INDEX idx_operations_unsettled ON operations(seq) WHERE settled=0;
            CREATE TABLE sources(id TEXT PRIMARY KEY,op_seq INTEGER REFERENCES operations(seq),
                created_wall REAL NOT NULL, metadata TEXT NOT NULL,bytes INTEGER NOT NULL,
                state TEXT NOT NULL DEFAULT 'retained' CHECK(state IN ('retained','evicted')));
            CREATE INDEX idx_sources_op_seq ON sources(op_seq);
            CREATE INDEX idx_sources_state_op_seq ON sources(state,op_seq);
            CREATE TABLE native_intents(id TEXT PRIMARY KEY,operation TEXT NOT NULL REFERENCES operations(id),
                op_seq INTEGER NOT NULL REFERENCES operations(seq),
                request_kind TEXT NOT NULL CHECK(request_kind IN ('input','observe')),
                action_index INTEGER CHECK((request_kind='input')=(action_index IS NOT NULL AND action_index>=0)),
                receipt TEXT,source TEXT REFERENCES sources(id),timing TEXT NOT NULL);
            CREATE INDEX idx_native_intents_op_seq ON native_intents(op_seq);
            CREATE INDEX idx_native_intents_unreceipted ON native_intents(op_seq) WHERE receipt IS NULL;
            CREATE TABLE issued_sources(actor TEXT NOT NULL REFERENCES actors(id),
                source TEXT NOT NULL REFERENCES sources(id),PRIMARY KEY(actor,source));
            CREATE TABLE collections(native_id TEXT PRIMARY KEY REFERENCES native_intents(id),
                receipt TEXT NOT NULL,source TEXT REFERENCES sources(id));
            CREATE TABLE frame_pins(owner_kind TEXT NOT NULL,owner_id TEXT NOT NULL,
                source_id TEXT NOT NULL REFERENCES sources(id),expires_at REAL,
                PRIMARY KEY(owner_kind,owner_id,source_id));
            CREATE INDEX idx_frame_pins_source ON frame_pins(source_id,expires_at);
            CREATE TABLE changes(seq INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL CHECK(kind IN ('evict_source')),source_id TEXT NOT NULL REFERENCES sources(id),
                op_seq INTEGER NOT NULL REFERENCES operations(seq), changed_wall REAL NOT NULL,detail_json TEXT NOT NULL);
            PRAGMA user_version={STORE_USER_VERSION};
        ''')
        with self.connection:
            self.connection.executemany('INSERT INTO metadata VALUES(?,?)', [
                ('schema', canonical(STORE_SCHEMA)), ('session', canonical(session)),
                ('storage', canonical(self.storage))])
            self.connection.execute('INSERT INTO session_state(singleton,session) VALUES(1,?)', (session,))
        (directory / 'sources').mkdir(mode=0o700)

    @contextmanager
    def _immediate(self) -> Iterator[None]:
        with self.lock, self.connection:
            self.connection.execute('BEGIN IMMEDIATE')
            yield

    def wal_bytes(self) -> int:
        try:
            return self.path.with_name(self.path.name + '-wal').stat().st_size
        except FileNotFoundError:
            return 0

    def checkpoint_wal(self) -> tuple[int, int, int] | None:
        """Try TRUNCATE without waiting on readers; restore the writer's busy budget."""
        with self.lock:
            self.connection.execute('PRAGMA busy_timeout=0')
            try:
                return self.connection.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()
            except sqlite3.OperationalError as exc:
                if (getattr(exc, 'sqlite_errorcode', 0) & 0xff) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                    return None
                raise
            finally:
                self.connection.execute(f'PRAGMA busy_timeout={BUSY_TIMEOUT_MS}')

    def seal_and_close(self) -> dict[str, Any]:
        """Ask live readers to drop shared locks, then seal under exclusive flock.

        Readers check the closing marker before/after taking LOCK_SH and close
        their SQLite connection before releasing it. The marker is removed after
        WAL truncation and writer close, with LOCK_EX still held. Offline readers
        can then open the DB normally and find the durable sealed bit.
        """
        with self.lock:
            if self._seal is not None:
                return self._seal.copy()
            marker = self.directory / STORE_CLOSING_MARKER
            with tempfile.NamedTemporaryFile(dir=self.directory, prefix='.store-closing-', delete=False) as stream:
                staging = Path(stream.name)
                try:
                    stream.write((canonical(dict(schema='computer-store-closing/1', session=self.session)) + '\n').encode())
                    stream.flush()
                    os.fsync(stream.fileno())
                    os.replace(staging, marker)
                    sync_directory(self.directory)
                finally:
                    staging.unlink(missing_ok=True)
            with (self.directory / STORE_READ_LOCK).open('rb') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                with self.connection:
                    self.connection.execute('UPDATE session_state SET sealed=1 WHERE singleton=1')
                checkpoint = self.checkpoint_wal()
                if checkpoint is None or checkpoint[0] or self.wal_bytes() != 0:
                    raise ControlError('Session WAL could not be truncated under the exclusive read lock')
                self._seal = dict(session=self.session, sealed=True, settled_through=self.settled_through(), wal_bytes=0)
                self.connection.close()
                marker.unlink()
                sync_directory(self.directory)
            return self._seal.copy()

    def close(self) -> dict[str, Any]:
        return self.seal_and_close()

    def add_actor(self, identity: str, token_hash: str) -> None:
        with self.lock, self.connection:
            self.connection.execute('INSERT INTO actors VALUES(?,?,?,?)',
                                    (identity, actor_id_ordinal(identity), token_hash, 'active'))

    def actor_stage(self, identity: str) -> str | None:
        with self.lock:
            row = self.connection.execute('SELECT stage FROM actors WHERE id=?', (identity,)).fetchone()
            return row[0] if row else None

    def set_actor_stage(self, identity: str, stage: str) -> None:
        with self.lock, self.connection:
            self.connection.execute('UPDATE actors SET stage=? WHERE id=?', (stage, identity))
            if stage == 'quiescent':
                self._release_pin('latest_view', identity, None)

    def deliveries_settled(self, actor_id: str | None = None) -> bool:
        """A later settled operation cannot conceal an unresolved original."""
        with self.lock:
            if actor_id is None:
                return self.connection.execute('SELECT 1 FROM operations WHERE settled=0 LIMIT 1').fetchone() is None
            return self.connection.execute(
                'SELECT 1 FROM operations WHERE settled=0 AND actor=? LIMIT 1', (actor_id,)).fetchone() is None

    def begin(self, operation: dict[str, Any], actions: object, *, deadline: float,
              source_id: str | None = None) -> int | None:
        """Return the insertion sequence, or None for a duplicate (collect only)."""
        with self._immediate():
            if self.operation_exists(operation['operation_id']):
                return None
            cursor = self.connection.execute(
                'INSERT INTO operations(id,actor,kind,created_wall,deadline,input_json) VALUES(?,?,?,?,?,?)',
                (operation['operation_id'], operation['actor_id'], operation['kind'],
                 operation['created_wall'], deadline, canonical(actions)))
            if source_id is not None:
                row = self.connection.execute('SELECT state FROM sources WHERE id=?', (source_id,)).fetchone()
                if row != ('retained',):
                    raise ControlError('Pointer needs retained pixels for its original source')
                self._pin('in_flight', str(cursor.lastrowid), source_id)
            return cursor.lastrowid

    def operation_seq(self, operation_id: str) -> int:
        with self.lock:
            row = self.connection.execute('SELECT seq FROM operations WHERE id=?', (operation_id,)).fetchone()
            if row is None:
                raise ControlError('Unknown original operation')
            return row[0]

    def settled_through(self) -> int:
        with self.lock:
            return self.connection.execute('SELECT settled_through FROM session_state WHERE singleton=1').fetchone()[0]

    def recompute_settled_through(self) -> int:
        """Advance from the settled flags inside the caller's write transaction."""
        first = self.connection.execute('SELECT MIN(seq) FROM operations WHERE settled=0').fetchone()[0]
        if first is None:
            new = self.connection.execute('SELECT COALESCE(MAX(seq),0) FROM operations').fetchone()[0]
        else:
            new = self.connection.execute('SELECT COALESCE(MAX(seq),0) FROM operations WHERE seq<?', (first,)).fetchone()[0]
        return self.connection.execute(
            'UPDATE session_state SET settled_through=MAX(settled_through,?) WHERE singleton=1 RETURNING settled_through',
            (new,)).fetchone()[0]

    def _settle(self, seq: int) -> int:
        changed = self.connection.execute('''
            UPDATE operations SET settled=1 WHERE seq=? AND settled=0
                AND status IN ('completed','partial','refused','sealed') AND final_json IS NOT NULL
                AND NOT EXISTS (SELECT 1 FROM native_intents WHERE op_seq=? AND receipt IS NULL)
        ''', (seq, seq)).rowcount
        if changed:
            self._release_pin('in_flight', str(seq), None)
            return self.recompute_settled_through()
        return self.settled_through()

    def native_intent(self, operation_id: str, native_id: str, request_kind: str, action_index: int | None) -> None:
        """Record one native request, its kind and (for input) the action ordinal, before dispatch."""
        validate_native_id(native_id)
        if request_kind not in ('input', 'observe') or (request_kind == 'input') != (
                type(action_index) is int and action_index >= 0):
            raise ControlError('Native intent needs its request kind and input action ordinal')
        with self.lock, self.connection:
            cursor = self.connection.execute('''
                INSERT INTO native_intents(id,operation,op_seq,request_kind,action_index,timing)
                SELECT ?,id,seq,?,?,? FROM operations WHERE id=? AND status='pending'
            ''', (native_id, request_kind, action_index,
                  canonical(dict(intent_wall=time.time(), intent_monotonic=time.monotonic())), operation_id))
            if cursor.rowcount != 1:
                raise ControlError('Native intent needs an original pending operation')

    def _save_receipt(self, native_id: str, value: dict[str, Any], source_id: str | None,
                      timing: dict[str, float] | None, *, collection: bool) -> None:
        row = self.connection.execute(
            'SELECT op_seq,receipt,source,timing FROM native_intents WHERE id=?', (native_id,)).fetchone()
        if row is None or value['id'] != native_id or value['session'] != self.session:
            raise ControlError('Native receipt needs its original intent')
        seq, prior, prior_source, stamps = row
        encoded = canonical(value)
        if prior is not None:
            if collection and (prior, prior_source) == (encoded, source_id):
                return
            raise ControlError('Original native receipt cannot be replaced')
        if (value.get('frame') is None) != (source_id is None):
            raise ControlError('A native frame receipt requires its durable source')
        if source_id is not None and source_id != f"{self.session}-{value['frame']['capture_id']}":
            raise ControlError('Native receipt frame differs from its durable source')
        stamps = dict(decode_json(stamps), **(timing or {}))
        # An unknown report is preserved in final_json, but cannot satisfy
        # the durable native receipt predicate or advance the prefix.
        if value['disposition'] == 'unknown':
            self.connection.execute('UPDATE native_intents SET timing=? WHERE id=?', (canonical(stamps), native_id))
            return
        if collection:
            self.connection.execute('INSERT INTO collections VALUES(?,?,?)', (native_id, encoded, source_id))
        self.connection.execute('UPDATE native_intents SET receipt=?,source=?,timing=? WHERE id=?',
                                (encoded, source_id, canonical(stamps), native_id))
        self._settle(seq)

    def native_result(self, native_id: str, value: dict[str, Any], source_id: str | None,
                      timing: dict[str, float] | None = None) -> None:
        with self.lock, self.connection:
            self._save_receipt(native_id, value, source_id, timing, collection=False)

    def record_collection(self, native_id: str, value: dict[str, Any], source_id: str | None,
                          timing: dict[str, float] | None = None) -> None:
        """Merge an original late receipt and advance its durable prefix in one commit."""
        with self.lock, self.connection:
            self._save_receipt(native_id, value, source_id, timing, collection=True)

    def finish(self, result: dict[str, Any], *, seal_actor: bool = False) -> int:
        with self.lock, self.connection:
            cursor = self.connection.execute(
                'UPDATE operations SET final_json=?,status=? WHERE id=? AND final_json IS NULL RETURNING seq',
                (canonical(result), result['status'], result['operation_id']))
            row = cursor.fetchone()
            cursor.close()
            if row is None:
                raise ControlError('Original terminal operation cannot be replaced')
            if seal_actor:
                self.connection.execute("UPDATE actors SET stage='sealed' WHERE id=? AND stage='active'",
                                        (result['actor_id'],))
            seq = row[0]
            settled = self._settle(seq)
            self.connection.execute("UPDATE operations SET final_json=json_set(final_json,'$.seq',?,'$.settled_through',?) "
                                    'WHERE seq=?', (seq, settled, seq))
            return settled

    def operation(self, identity: str, actor: str | None = None) -> dict[str, Any]:
        with self.lock:
            row = self.connection.execute(
                'SELECT seq,actor,kind,created_wall,final_json,input_json FROM operations WHERE id=?',
                (identity,)).fetchone()
            if row is None or actor is not None and row[1] != actor:
                raise ControlError('Unknown original operation for this actor')
            seq, actor_id, kind, created_wall, final, actions = row
            intents = [(request, index, decode_json(receipt) if receipt is not None else None)
                       for request, index, receipt in self.connection.execute(
                           'SELECT request_kind,action_index,receipt FROM native_intents WHERE op_seq=? ORDER BY rowid',
                           (seq,))]
            if final is not None:
                result = decode_json(final, 262144)
                # The final record stays the original outcome; a receipt collected after it resolves only
                # the observation the operation left unresolved, read from the durable collection row.
                if (result.get('observation') or {}).get('status') == 'unresolved':
                    effective = _durable_observation(intents)
                    if effective['status'] != 'unresolved':
                        result['observation'] = effective
            else:
                # The custodian never finalized it: the durable native rows alone establish what was delivered.
                delivery, observation = durable_progress(kind, decode_json(actions), intents)
                result = dict(schema=OPERATION_SCHEMA, operation_id=identity, session=self.session,
                              actor_id=actor_id, kind=kind, status='pending', created_wall=created_wall,
                              receipts=[], source=None, storage=self.storage.copy(),
                              reason='Original intent retained; delivery not settled', handoff=None,
                              delivery=delivery, observation=observation)
            result.update(seq=seq, settled_through=self.settled_through())
            original = self.connection.execute(
                'SELECT receipt,source FROM native_intents WHERE op_seq=? AND receipt IS NOT NULL ORDER BY id', (seq,))
            for receipt, source_id in original:
                receipt = decode_json(receipt)
                if receipt not in result['receipts']:
                    result['receipts'].append(receipt)
                if source_id is not None:
                    status = self.source_status(source_id)
                    result['source'] = dict(status['metadata'], state=status['state'])
            return result

    def operation_exists(self, identity: str, actor: str | None = None) -> bool:
        with self.lock:
            row = self.connection.execute('SELECT actor FROM operations WHERE id=?', (identity,)).fetchone()
            return row is not None and (actor is None or row[0] == actor)

    def native_records(self, operation_id: str) -> list[tuple[str, dict | None]]:
        with self.lock:
            return [(r[0], decode_json(r[1]) if r[1] is not None else None) for r in self.connection.execute(
                'SELECT id,receipt FROM native_intents WHERE op_seq=? ORDER BY id', (self.operation_seq(operation_id),))]

    def _source_path(self, identity: str) -> Path:
        return self.directory / 'sources' / (identity + '.png')

    def has_source(self, source_id: str, actor_id: str | None = None) -> bool:
        with self.lock:
            if actor_id is None:
                return self.connection.execute('SELECT 1 FROM sources WHERE id=?', (source_id,)).fetchone() is not None
            return self.connection.execute('SELECT 1 FROM issued_sources WHERE actor=? AND source=?',
                                           (actor_id, source_id)).fetchone() is not None

    def _pin(self, owner_kind: str, owner_id: str, source_id: str, expires_at: float | None = None) -> None:
        self.connection.execute('INSERT OR REPLACE INTO frame_pins VALUES(?,?,?,?)',
                                (owner_kind, owner_id, source_id, expires_at))

    def acquire_pin(self, owner_kind: str, owner_id: str, source_id: str, expires_at: float | None = None) -> str:
        with self._immediate():
            row = self.connection.execute('SELECT state FROM sources WHERE id=?', (source_id,)).fetchone()
            if row is None:
                raise ControlError('Cannot pin an unknown source')
            if row[0] == 'retained':
                self._pin(owner_kind, owner_id, source_id, expires_at)
            return row[0]

    def _release_pin(self, owner_kind: str, owner_id: str, source_id: str | None) -> int:
        parameters = (owner_kind, owner_id)
        query = 'DELETE FROM frame_pins WHERE owner_kind=? AND owner_id=?'
        if source_id is not None:
            query += ' AND source_id=?'
            parameters += (source_id,)
        return self.connection.execute(query, parameters).rowcount

    def release_pin(self, owner_kind: str, owner_id: str, source_id: str | None = None) -> int:
        with self._immediate():
            return self._release_pin(owner_kind, owner_id, source_id)

    def _issue_source(self, actor_id: str, source_id: str) -> None:
        self.connection.execute('INSERT OR IGNORE INTO issued_sources VALUES(?,?)', (actor_id, source_id))
        if self.actor_stage(actor_id) != 'quiescent':
            self._release_pin('latest_view', actor_id, None)
            self._pin('latest_view', actor_id, source_id)

    def issue_source(self, actor_id: str, source_id: str) -> str:
        with self._immediate():
            row = self.connection.execute('SELECT state FROM sources WHERE id=?', (source_id,)).fetchone()
            if row is None:
                return 'missing'
            if row[0] == 'retained':
                self._issue_source(actor_id, source_id)
            return row[0]

    def put_source(self, metadata: dict[str, Any], png: bytes, actor_id: str, op_seq: int) -> dict[str, Any]:
        source(metadata)
        identity = metadata['source_id']
        if metadata['session'] != self.session or len(png) > MAX_FRAME_BYTES:
            raise ControlError('Source outside the session or frame bound')
        if hashlib.sha256(png).hexdigest() != metadata['sha256']:
            raise ControlError('Source pixels differ from their original digest')
        with self.lock:
            status = self.source_status(identity)
            stable = status['metadata']
            if stable is not None and stable != dict(metadata, received_wall=stable['received_wall']):
                raise ControlError('Immutable source identity changed')
            if status['state'] == 'evicted':
                return dict(stable, state='evicted')
            if stable is None:
                path = self._source_path(identity)
                if path.is_symlink():
                    raise ControlError('Unindexed source path is a symbolic link')
                if path.exists():
                    if path.read_bytes() != png:
                        raise ControlError('Unindexed original source differs')
                else:
                    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.frame-', delete=False) as stream:
                        staging = Path(stream.name)
                        try:
                            stream.write(png)
                            stream.flush()
                            os.fsync(stream.fileno())
                            os.replace(staging, path)
                        finally:
                            staging.unlink(missing_ok=True)
                sync_directory(path.parent)
            else:
                state, _, _ = self.read_source_bytes(identity)
                if state != 'retained':
                    raise ControlError('Previously retained source pixels are missing')
            with self._immediate():
                if stable is None:
                    stable = metadata
                    self.connection.execute(
                        'INSERT INTO sources(id,op_seq,created_wall,metadata,bytes) VALUES(?,?,?,?,?)',
                        (identity, op_seq, metadata['received_wall'], canonical(metadata), len(png)))
                    if self.storage['pin_all_frames']:
                        self._pin('study_pin_all', 'session', identity)
                elif self.connection.execute('SELECT state FROM sources WHERE id=?', (identity,)).fetchone() == ('evicted',):
                    return dict(stable, state='evicted')
                if self.connection.execute('SELECT settled FROM operations WHERE seq=?', (op_seq,)).fetchone() == (0,):
                    self._pin('in_flight', str(op_seq), identity)
                self._issue_source(actor_id, identity)
            return dict(stable, state='retained')

    def source_status(self, source_id: str) -> dict[str, Any]:
        with self.lock:
            row = self.connection.execute('SELECT state,metadata FROM sources WHERE id=?', (source_id,)).fetchone()
        if row is None:
            return dict(state='missing', metadata=None, path=None)
        state, metadata = row[0], source(decode_json(row[1]))
        if metadata['source_id'] != source_id or metadata['session'] != self.session:
            raise ControlError('Source index identity differs')
        return dict(state=state, metadata=metadata, path=self._source_path(source_id) if state == 'retained' else None)

    def read_source_bytes(self, source_id: str) -> tuple[str, dict[str, Any] | None, bytes | None]:
        status = self.source_status(source_id)
        path, metadata = status['path'], status['metadata']
        if path is None:
            return status['state'], metadata, None
        if path.is_symlink():
            raise ControlError('Retained source path is a symbolic link')
        try:
            with path.open('rb') as stream:
                png = stream.read(MAX_FRAME_BYTES + 1)
        except FileNotFoundError:
            # A tombstone commits before unlink. Re-read outside the original
            # snapshot so normal retention can be distinguished from lost data.
            state = self.source_status(source_id)['state']
            return ('evicted' if state == 'evicted' else 'missing'), metadata, None
        if len(png) > MAX_FRAME_BYTES or hashlib.sha256(png).hexdigest() != metadata['sha256']:
            raise ControlError('Retained source integrity failed')
        return 'retained', metadata, png

    def _retry_unlinks(self) -> None:
        for identity in tuple(self._pending_unlinks):
            try:
                self._source_path(identity).unlink(missing_ok=True)
            except OSError:
                # The committed tombstone still governs readers.
                continue
            self._pending_unlinks.remove(identity)

    def evict_oldest_unpinned(self, now: float | None = None, *, needed_bytes: int = 0, max_batch: int = 32,
                              free_bytes_fn: Callable[[Path], int] | None = None) -> dict[str, Any]:
        now = time.time() if now is None else now
        if type(max_batch) is not int or max_batch < 1 or type(needed_bytes) is not int or needed_bytes < 0:
            raise ControlError('Eviction batch and byte reservation must be non-negative integers, with a positive batch')
        cutoff = now - self.storage['recent_frame_seconds']
        target = self.storage['finish_bytes']
        eligible = '''state='retained'
            AND op_seq <= (SELECT settled_through FROM session_state WHERE singleton=1)
            AND created_wall < ?
            AND NOT EXISTS (SELECT 1 FROM frame_pins p WHERE p.source_id=sources.id
                            AND (p.expires_at IS NULL OR p.expires_at > ?))'''
        measure = free_bytes_fn if free_bytes_fn is not None else lambda path: shutil.disk_usage(path).free
        evicted = 0
        with self.lock:
            self._retry_unlinks()
            wal = self.wal_bytes()
            available = measure(self.directory) - wal - needed_bytes
            while available < target:
                batch = []
                projected = available
                with self._immediate():
                    candidates = self.connection.execute(
                        f'SELECT id,op_seq,bytes FROM sources WHERE {eligible} ORDER BY op_seq,created_wall,id LIMIT ?',
                        (cutoff, now, max_batch)).fetchall()
                    for identity, seq, size in candidates:
                        if self.connection.execute(
                            f"UPDATE sources SET state='evicted' WHERE id=? AND {eligible}",
                            (identity, cutoff, now)).rowcount:
                            self.connection.execute('''
                                INSERT INTO changes(kind,source_id,op_seq,changed_wall,detail_json)
                                VALUES('evict_source',?,?,?,?)
                            ''', (identity, seq, now, canonical(dict(bytes=size))))
                            batch.append(identity)
                            projected += size
                            if projected >= target:
                                break
                if not batch:
                    break
                evicted += len(batch)
                self._pending_unlinks.update(batch)
                self._retry_unlinks()
                wal = self.wal_bytes()
                available = measure(self.directory) - wal - needed_bytes
            finish_id = None
            if available < target:
                # Eviction has exhausted every eligible frame; ask for finish-up once.
                existing = read_finish_up_request(self.directory, self.session)
                finish_id = existing['finish_up_id'] if existing is not None else request_finish_up(
                    self.directory, self.session, CAUSE_DISK_PRESSURE, now, None,
                    reason='Available disk space below storage finish threshold')
            return dict(self.storage, available_bytes=available, wal_bytes=wal, evicted_count=evicted,
                        finish_up_id=finish_id)
