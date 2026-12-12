"""Read public data from a sealed player journal without opening the live writer."""
from __future__ import annotations

from pathlib import Path
import sqlite3

from harness.contracts import PLAYER_HINT, PLAYER_HINT_FIELDS as HINT_FIELDS, PLAYER_JOURNAL as SCHEMA
from harness.contracts import valid_hint_about, valid_hint_kind
from harness.jsonio import strict_loads

from .stores import SealedStoreError, sealed

class StoreError(ValueError):
    """The sealed journal is missing, incomplete or unsupported."""


def _object(text: str, where: str) -> dict:
    try:
        value = strict_loads(text)
    except (ValueError, TypeError) as exc:
        raise StoreError(f'{where}: unreadable document') from exc
    if not isinstance(value, dict):
        raise StoreError(f'{where}: document is not an object')
    return value


def read(path: Path) -> dict:
    """Return source metadata, public calls and hints, never image bytes."""
    try:
        with sealed(path) as db:
            return read_connection(db, path)
    except SealedStoreError as exc:
        raise StoreError(str(exc)) from exc
    except sqlite3.Error as exc:
        raise StoreError(f'{path}: {exc}') from exc


def read_connection(db: sqlite3.Connection, path: Path) -> dict:
    """Decode current public rows; the caller owns its read-only connection."""
    schemas = [row[0] for row in db.execute('SELECT schema FROM metadata')]
    version = db.execute('PRAGMA user_version').fetchone()[0]
    if schemas != [SCHEMA] or version != 3:
        raise StoreError(f'{path}: schema {schemas!r}, user_version {version}; expected {SCHEMA}, 3')
    sources = [dict(source_id=sid, sha256=digest)
               for sid, digest in db.execute('SELECT source_id, sha256 FROM sources ORDER BY rowid')]
    calls = [dict(id=cid, actor_id=actor, tool=tool, arguments=_object(args, f'call {cid}'))
             for cid, actor, tool, args in db.execute('SELECT id, actor, tool, args FROM calls ORDER BY rowid')]
    hints = []
    for hid, document in db.execute('SELECT id, document FROM hints ORDER BY rowid'):
        doc = _object(document, f'hint {hid}')
        if set(doc) != set(HINT_FIELDS) or doc['schema'] != PLAYER_HINT or doc['id'] != hid:
            raise StoreError(f'hint {hid}: unsupported schema or mismatched id')
        if not valid_hint_about(doc['about']) or (doc['kind'] is not None and not valid_hint_kind(doc['kind'])):
            raise StoreError(f'hint {hid}: invalid about or kind')
        hints.append(doc)
    return dict(schema=SCHEMA, sources=sources, calls=calls, hints=hints)
