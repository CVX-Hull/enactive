"""Construct historical SQL evidence fixtures, never an active player or custodian writer."""
import json
from pathlib import Path
import sqlite3


def _canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


class LegacySessionStore:
    """A sealed `computer-session/1` store as the historical reader decodes it: rowid order, no settled prefix.

    The method names follow the live `SessionStore` so one fixture builder can write either; `begin` returns the
    row number the historical reader reports as `seq`."""

    def __init__(self, directory: Path, session: str, storage=None) -> None:
        self.directory = directory
        self.connection = sqlite3.connect(directory/'session.sqlite3')
        self.connection.executescript('''
            CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE actors(id TEXT PRIMARY KEY,token_hash TEXT NOT NULL UNIQUE,stage TEXT NOT NULL);
            CREATE TABLE operations(id TEXT PRIMARY KEY,actor TEXT NOT NULL,kind TEXT NOT NULL,
                created_wall REAL NOT NULL,deadline REAL NOT NULL,input_json TEXT NOT NULL,final_json TEXT);
            CREATE TABLE native_intents(id TEXT PRIMARY KEY,operation TEXT NOT NULL,receipt TEXT,source TEXT,
                timing TEXT NOT NULL);
            CREATE TABLE sources(id TEXT PRIMARY KEY,metadata TEXT NOT NULL,bytes INTEGER NOT NULL);
            CREATE TABLE collections(native_id TEXT PRIMARY KEY,receipt TEXT NOT NULL,source TEXT);
            PRAGMA user_version=1;
        ''')
        with self.connection:
            self.connection.executemany('INSERT INTO metadata VALUES(?,?)', [
                ('schema', _canonical('computer-session/1')), ('session', _canonical(session))])
        (directory/'sources').mkdir(exist_ok=True)

    def close(self) -> None:
        self.connection.close()

    def add_actor(self, identity: str, token_hash: str) -> None:
        with self.connection:
            self.connection.execute('INSERT INTO actors VALUES(?,?,?)', (identity, token_hash, 'active'))

    def set_actor_stage(self, identity: str, stage: str) -> None:
        with self.connection:
            self.connection.execute('UPDATE actors SET stage=? WHERE id=?', (stage, identity))

    def begin(self, operation: dict, actions, input_count: int, *, deadline: float = 1e9) -> int:
        with self.connection:
            cursor = self.connection.execute('INSERT INTO operations VALUES(?,?,?,?,?,?,NULL)', (
                operation['operation_id'], operation['actor_id'], operation['kind'], operation['created_wall'],
                deadline, _canonical(actions)))
            return cursor.lastrowid

    def native_intent(self, operation_id: str, native_id: str) -> None:
        with self.connection:
            self.connection.execute('INSERT INTO native_intents(id,operation,timing) VALUES(?,?,?)',
                                    (native_id, operation_id, '{}'))

    def put_source(self, metadata: dict, png: bytes, actor_id: str, op_seq: int = 0) -> dict:
        (self.directory/'sources'/f"{metadata['source_id']}.png").write_bytes(png)
        with self.connection:
            self.connection.execute('INSERT INTO sources VALUES(?,?,?)',
                                    (metadata['source_id'], _canonical(metadata), len(png)))
        return metadata

    def native_result(self, native_id: str, value: dict, source_id: str | None, timing=None) -> None:
        with self.connection:
            self.connection.execute('UPDATE native_intents SET receipt=?,source=? WHERE id=?',
                                    (_canonical(value), source_id, native_id))

    def finish(self, result: dict, *, seal_actor: bool = False) -> None:
        with self.connection:
            self.connection.execute('UPDATE operations SET final_json=? WHERE id=? AND final_json IS NULL',
                                    (_canonical(result), result['operation_id']))


def write_memory(path: Path, records=(), programs=()) -> Path:
    with sqlite3.connect(path) as db:
        db.execute('PRAGMA user_version=2')
        db.execute('CREATE TABLE metadata(schema TEXT)')
        db.execute("INSERT INTO metadata VALUES ('player-memory/2')")
        db.execute('CREATE TABLE sources(id TEXT PRIMARY KEY, metadata TEXT, png BLOB)')
        db.execute('CREATE TABLE records(id TEXT PRIMARY KEY, document TEXT, kind TEXT, supersedes TEXT, program_id TEXT)')
        db.execute('CREATE TABLE programs(id TEXT PRIMARY KEY, document TEXT, parent_id TEXT)')
        for table in ('record_sources', 'record_supports', 'program_sources', 'program_records'):
            db.execute(f'CREATE TABLE {table}(owner TEXT, target TEXT)')
        for row in records:
            db.execute('INSERT INTO records VALUES(?,?,?,?,?)',
                       (row['id'], json.dumps(row), row['kind'], row.get('supersedes'), row.get('program_id')))
            for table, key in (('record_sources', 'sources'), ('record_supports', 'supports')):
                db.executemany(f'INSERT INTO {table} VALUES(?,?)', [(row['id'], ref) for ref in row.get(key, ())])
        for row in programs:
            db.execute('INSERT INTO programs VALUES(?,?,?)', (row['id'], json.dumps(row), row.get('parent_id')))
    return path


def rewrite_session_as_v1(directory: Path) -> Path:
    """Replace a fixture run's current `session.sqlite3` with the sealed `computer-session/1` store it stands for."""
    path = directory/'session.sqlite3'
    source = sqlite3.connect(path)
    session = json.loads(source.execute("SELECT value FROM metadata WHERE key='session'").fetchone()[0])
    actors = source.execute('SELECT id, token_hash, stage FROM actors ORDER BY ordinal').fetchall()
    operations = source.execute('SELECT id, actor, kind, created_wall, deadline, input_json, final_json '
                                'FROM operations ORDER BY seq').fetchall()
    intents = source.execute('SELECT id, operation, receipt, source, timing FROM native_intents ORDER BY rowid').fetchall()
    sources = source.execute('SELECT id, metadata, bytes FROM sources ORDER BY rowid').fetchall()
    collections = source.execute('SELECT native_id, receipt, source FROM collections ORDER BY rowid').fetchall()
    source.close()
    for name in ('session.sqlite3', 'session.sqlite3-wal', 'session.sqlite3-shm'):
        (directory/name).unlink(missing_ok=True)
    store = LegacySessionStore(directory, session)
    with store.connection:
        store.connection.executemany('INSERT INTO actors VALUES(?,?,?)', actors)
        for identity, actor, kind, created, deadline, encoded_input, final in operations:
            if final is not None:
                document = json.loads(final)
                document['schema'] = 'computer-operation/1'
                final = _canonical(document)
            store.connection.execute('INSERT INTO operations VALUES(?,?,?,?,?,?,?)',
                                     (identity, actor, kind, created, deadline, encoded_input, final))
        store.connection.executemany('INSERT INTO sources VALUES(?,?,?)', sources)
        store.connection.executemany('INSERT INTO native_intents VALUES(?,?,?,?,?)', intents)
        store.connection.executemany('INSERT INTO collections VALUES(?,?,?)', collections)
    store.close()
    return directory
