"""Durable public call and hint journal, without control authority."""
from __future__ import annotations
from collections.abc import Callable
from contextlib import contextmanager
import hashlib
from pathlib import Path
import sqlite3
import time
from harness.computer.protocol import MAX_FRAME_BYTES, source as validate_source
from harness.contracts import PLAYER_HINT, PLAYER_HINT_FIELDS, PLAYER_JOURNAL, PLAYER_SERVICE_RESULT
from harness.watch_terminal import actor_id_ordinal
from .contracts import PlayerError, canonical, hint_about, hint_kind, identity, json_object, references


SourceLookup = Callable[[str], tuple[str, dict | None, bytes | None]]


class Journal:
    def __init__(self, path: str | Path) -> None:
        self._db = sqlite3.connect(path, timeout=1, check_same_thread=False)
        try:
            self._db.execute('PRAGMA foreign_keys=ON')
            tables = {r[0] for r in self._db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            version = self._db.execute('PRAGMA user_version').fetchone()[0]
            if not tables and version == 0:
                with self._transaction():
                    self._db.execute('CREATE TABLE metadata (schema TEXT NOT NULL)')
                    self._db.execute('INSERT INTO metadata VALUES (?)', (PLAYER_JOURNAL,))
                    self._db.execute('CREATE TABLE sources (source_id TEXT PRIMARY KEY, sha256 TEXT NOT NULL)')
                    self._db.execute('CREATE TABLE calls (id TEXT PRIMARY KEY, actor TEXT NOT NULL, tool TEXT NOT NULL, args TEXT NOT NULL)')
                    self._db.execute('CREATE TABLE hints (id TEXT PRIMARY KEY REFERENCES calls(id), document TEXT NOT NULL)')
                    self._db.execute('PRAGMA user_version=3')
            elif version != 3 or tables != {'metadata', 'sources', 'calls', 'hints'}:
                raise PlayerError(f'Unsupported player store; select a current {PLAYER_JOURNAL} store')
            if self._db.execute('SELECT schema FROM metadata').fetchall() != [(PLAYER_JOURNAL,)]:
                raise PlayerError('Unsupported player store version')
        except (sqlite3.Error, PlayerError) as exc:
            self.close()
            raise PlayerError(f'Cannot open current player journal: {exc}') from exc

    @contextmanager
    def _transaction(self):
        try:
            with self._db:
                self._db.execute('BEGIN IMMEDIATE')
                yield
        except sqlite3.Error as exc:
            raise PlayerError(f'Cannot write journal: {exc}') from exc

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        self._db.close()

    def _source_digest(self, source_id: str) -> str | None:
        row = self._db.execute('SELECT sha256 FROM sources WHERE source_id=?', (source_id,)).fetchone()
        return None if row is None else row[0]

    @staticmethod
    def _resolve(source_id: str, lookup: SourceLookup) -> tuple[str, dict | None, bytes | None]:
        state, metadata, png = lookup(source_id)
        if metadata is not None:
            validate_source(metadata)
            if metadata['source_id'] != source_id:
                raise PlayerError(f'Source identity differs: {source_id}')
        if state in ('evicted', 'missing'):
            return state, metadata, None
        if (state != 'retained' or metadata is None or type(png) is not bytes
                or len(png) > MAX_FRAME_BYTES or not png.startswith(b'\x89PNG\r\n\x1a\n')
                or hashlib.sha256(png).hexdigest() != metadata['sha256']):
            raise PlayerError(f'Source integrity could not be verified: {source_id}')
        return state, metadata, png

    def register_source(self, source_id: str, lookup: SourceLookup) -> None:
        identity(source_id)
        state, metadata, _ = self._resolve(source_id, lookup)
        if state != 'retained':
            raise PlayerError(f'Source pixels are {state}: {source_id}')
        with self._transaction():
            prior = self._source_digest(source_id)
            if prior is not None and prior != metadata['sha256']:
                raise PlayerError('Immutable source registration differs')
            self._db.execute('INSERT OR IGNORE INTO sources VALUES (?,?)', (source_id, metadata['sha256']))

    def read_source(self, source_id: str, lookup: SourceLookup) -> tuple[str, dict | None, bytes | None]:
        identity(source_id)
        try:
            digest = self._source_digest(source_id)
            if digest is None:
                return 'missing', None, None
            state, metadata, png = self._resolve(source_id, lookup)
            if metadata is not None and metadata['sha256'] != digest:
                raise PlayerError(f'Source SHA differs: {source_id}')
            return state, metadata, png
        except (sqlite3.Error, OSError, ValueError, TypeError) as exc:
            raise PlayerError(f'Cannot read source: {exc}') from exc

    def record_call(self, request_id, actor_id, tool, args):
        identity(request_id)
        actor_id_ordinal(actor_id, error=PlayerError)
        encoded = canonical(args)
        with self._transaction():
            row = self._db.execute('SELECT actor,tool,args FROM calls WHERE id=?', (request_id,)).fetchone()
            if row:
                if row != (actor_id, tool, encoded):
                    raise PlayerError('Original public call identity conflicts')
                return False
            self._db.execute('INSERT INTO calls VALUES (?,?,?,?)', (request_id, actor_id, tool, encoded))
        return True

    def calls(self):
        return [dict(id=i, actor_id=a, tool=t, arguments=json_object(v)) for i,a,t,v in
                self._db.execute('SELECT id,actor,tool,args FROM calls ORDER BY rowid')]

    @staticmethod
    def _hint_document(document):
        value = json_object(document)
        if set(value) != set(PLAYER_HINT_FIELDS) or value['schema'] != PLAYER_HINT:
            raise PlayerError('Unsupported hint document')
        hint_about(value['about'])
        if value['kind'] is not None:
            hint_kind(value['kind'])
        return value

    def hints(self):
        return [self._hint_document(row[0]) for row in self._db.execute('SELECT document FROM hints ORDER BY rowid')]

    def hint_exists(self, request_id, actor_id):
        return self._db.execute('SELECT 1 FROM hints JOIN calls USING(id) WHERE id=? AND actor=?',
                                (request_id,actor_id)).fetchone() is not None

    def hint(self, request_id, actor_id, text, source_ids, intent, cites, *, about=(), kind=None):
        if type(text) is not str or not 1 <= len(text) <= 8192:
            raise PlayerError('Hint text must be 1..8192 characters')
        references(source_ids)
        about = hint_about([] if type(about) is tuple and not about else about)
        if kind is not None:
            hint_kind(kind)
        with self._transaction():
            row = self._db.execute('SELECT document FROM hints WHERE id=?', (request_id,)).fetchone()
            if row:
                return self._hint_document(row[0])
            for ref in source_ids:
                if self._source_digest(ref) is None:
                    raise PlayerError(f'Missing sources reference: {ref}')
            value = dict(schema=PLAYER_HINT, id=request_id, actor_id=actor_id,
                         created_wall=time.time(), text=text, source_ids=source_ids, about=about, kind=kind,
                         intent=intent, cites=cites)
            self._db.execute('INSERT INTO hints VALUES (?,?)', (request_id, canonical(value)))
            return value

    def service_result(self, request_id, actor_id):
        identity(request_id)
        row = self._db.execute('SELECT document FROM hints JOIN calls USING(id) WHERE id=? AND actor=?',
                               (request_id,actor_id)).fetchone()
        if row is None:
            raise PlayerError('Unknown original player-service operation')
        return dict(schema=PLAYER_SERVICE_RESULT, operation_id=request_id, actor_id=actor_id,
                    kind='player_hint', status='completed', value=self._hint_document(row[0]), grants_authority=False)
