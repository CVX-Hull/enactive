"""Frozen computer-session/1 and computer-operation/1 record decoding, and the sealed paged-store versions."""
from pathlib import Path
import sqlite3

from harness.contracts import COMPUTER_OPERATION, COMPUTER_SESSION
from harness.evaluation.core.records import EvaluationError, loads
from harness.evaluation.core.sources import Operation, _connect_readonly
from harness.trace.stores import STORE_USER_VERSION

SESSION_SCHEMA = 'computer-session/1'
OPERATION_SCHEMA = 'computer-operation/1'
#: Paged session stores the shared snapshot reader can page, by `(user_version, schema)`, with the operation
#: version their final records carry. `computer-session/2` stores (the `campaign-run/18` and `/19` archives)
#: share every column the page reader selects; their native intents predate request kinds and action ordinals.
PAGED_STORES = {
    (2, 'computer-session/2'): 'computer-operation/2',
    (STORE_USER_VERSION, COMPUTER_SESSION): COMPUTER_OPERATION,
}


def paged_store(db: sqlite3.Connection, where: str) -> tuple[tuple[int, str], str]:
    """The `(user_version, schema)` of one sealed paged store and its operation version, or refuse."""
    version = db.execute('PRAGMA user_version').fetchone()[0]
    row = db.execute("SELECT value FROM metadata WHERE key='schema'").fetchone()
    store = (version, loads(row[0], where) if row else None)
    if store not in PAGED_STORES:
        raise EvaluationError(f'{where}: unsupported session store {store[1]!r} (user_version {version})')
    return store, PAGED_STORES[store]


def _session_connection(path: Path) -> tuple[sqlite3.Connection, str]:
    connection = _connect_readonly(path)
    try:
        version = connection.execute('PRAGMA user_version').fetchone()[0]
        rows = dict(connection.execute("SELECT key,value FROM metadata WHERE key IN ('schema','session')"))
    except sqlite3.Error as exc:
        connection.close()
        raise EvaluationError(f'{path}: cannot read {SESSION_SCHEMA} ({exc})') from exc
    schema = loads(rows['schema'], str(path)) if 'schema' in rows else None
    if version != 1 or schema != SESSION_SCHEMA:
        connection.close()
        raise EvaluationError(f'{path}: unsupported session version {schema!r} (user_version {version}); expected {SESSION_SCHEMA}')
    session = loads(rows.get('session', 'null'), str(path))
    if not isinstance(session, str) or not session:
        connection.close()
        raise EvaluationError(f'{path}: missing session identity')
    return connection, session


def read_operations(run_dir: Path, *, after_seq: int | None = None, settled_only: bool = False) -> tuple[str, list[Operation]]:
    """Operations in created order; `seq` is the store's insertion row number."""
    path = run_dir / 'session.sqlite3'
    connection, session = _session_connection(path)
    try:
        sources = {identity: loads(encoded, f'{path}:sources') for identity, encoded in connection.execute(
            'SELECT id,metadata FROM sources')}
        receipts: dict[str, list[dict]] = {}
        for operation, encoded in connection.execute(
                'SELECT operation,receipt FROM native_intents WHERE receipt IS NOT NULL ORDER BY rowid'):
            receipts.setdefault(operation, []).append(loads(encoded, f'{path}:native_intents'))
        operations = []
        rows = connection.execute('SELECT rowid,id,actor,kind,created_wall,input_json,final_json FROM operations '
            'WHERE rowid > ? ORDER BY rowid', (after_seq or 0,)).fetchall()
    except sqlite3.Error as exc:
        raise EvaluationError(f'{path}: cannot read {SESSION_SCHEMA} operations ({exc})') from exc
    finally:
        connection.close()
    for seq, identity, actor, kind, created, encoded_input, encoded_final in rows:
        final = loads(encoded_final, f'{path}:{identity}')
        if encoded_final is None and settled_only:
            break
        if final is not None and (not isinstance(final, dict) or final.get('schema') != OPERATION_SCHEMA
                or final.get('operation_id') != identity):
            found = final.get('schema') if isinstance(final, dict) else None
            raise EvaluationError(f'{path}: operation {identity} has unsupported version {found!r}; expected {OPERATION_SCHEMA}')
        final = final or {}
        source = final.get('source')
        source_id = source.get('source_id') if isinstance(source, dict) else None
        sha = None
        if source_id is not None:
            indexed = sources.get(source_id)
            sha = (indexed or source).get('sha256')
        png = run_dir / 'sources' / f'{source_id}.png' if source_id is not None else None
        actions = loads(encoded_input, f'{path}:{identity}')
        operations.append(Operation(seq, identity, actor, kind, float(created), final.get('status', 'pending'),
            final.get('reason'), tuple(actions) if isinstance(actions, list) else None, source_id, sha,
            png if png is not None and png.is_file() else None, tuple(receipts.get(identity, ())),
            final.get('handoff') if isinstance(final.get('handoff'), dict) else None))
    return session, operations
