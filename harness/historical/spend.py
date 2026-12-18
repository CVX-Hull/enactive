"""Read a frozen spend-authorization/3 ledger for historical inspection."""

from contextlib import closing
from pathlib import Path
import sqlite3


def read_spend_ledger(path: Path) -> dict:
    """Return the original envelope, holds and breaker rows from a read-only WAL snapshot."""
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN')
        if db.execute('PRAGMA user_version').fetchone()[0] != 3:
            raise ValueError('Expected historical spend-authorization/3 ledger')
        envelopes = db.execute('SELECT * FROM envelopes LIMIT 2').fetchall()
        if len(envelopes) != 1 or envelopes[0]['schema'] != 'spend-authorization/3':
            raise ValueError('Expected one historical spend-authorization/3 envelope')
        envelope = dict(envelopes[0])
        holds = [dict(row) for row in db.execute(
            'SELECT * FROM holds WHERE envelope_id = ? ORDER BY created_wall, hold_id', (envelope['id'],))]
        breakers = [dict(row) for row in db.execute('SELECT * FROM rate_breakers ORDER BY route_key')]
        return dict(envelope=envelope, holds=holds, rate_breakers=breakers)
