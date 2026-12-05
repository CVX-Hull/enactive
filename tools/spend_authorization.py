"""Single-pool rolling spend authorization (`spend-authorization/2`, SQLite WAL).

One envelope (`limit_usd`, `finish_reserve_usd`, `expires_at`) is shared by the foreground player,
reflection, live curator/hygiene and Sleep with no per-admission slices and no background sub-caps.
Every upstream request takes a transient *hold* first; the spend broker (`tools/spend_broker.py`)
settles it best-effort. A hold that never settles (broker crash, dropped stream) is recovered
diagnostically and never wedges or revokes the envelope. All wire USD is canonical decimal text
(`harness.money`); arithmetic is exact `Decimal`.
"""
from __future__ import annotations

import argparse
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
import json
import math
from pathlib import Path
import re
import secrets
import sqlite3
import time

from harness.jsonio import canonical, strict_loads
from harness.money import format_usd, parse_usd

SCHEMA = 'spend-authorization/2'
USER_VERSION = 2
LANES = frozenset(('player', 'reflection', 'curator', 'sleep'))
PLAYER_SIDE_LANES = ('player', 'reflection')
MAX_PLAYER_SIDE_CONCURRENT_HOLDS = 3
LIVE_STATES = ('held', 'dispatched')
SETTLED_STATES = ('settled', 'missing_usage')

BREAKER_WINDOW_SECONDS = 300.0
BREAKER_FAILURES = 3
BREAKER_BASE_COOLDOWN_SECONDS = 60.0
BREAKER_MAX_COOLDOWN_SECONDS = 300.0

_IDENTIFIER = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,159}')
_RFC3339_UTC = re.compile(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)')

_DDL = """
CREATE TABLE envelopes (
    id TEXT PRIMARY KEY, schema TEXT NOT NULL, lineage_key TEXT NOT NULL,
    limit_usd TEXT NOT NULL, finish_reserve_usd TEXT NOT NULL, expires_at TEXT NOT NULL,
    expires_wall REAL NOT NULL, policy_sha256 TEXT NOT NULL, created_wall REAL NOT NULL,
    revoked INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE holds (
    hold_id TEXT PRIMARY KEY, envelope_id TEXT NOT NULL REFERENCES envelopes(id),
    session TEXT NOT NULL,
    lane TEXT NOT NULL CHECK (lane IN ('player', 'reflection', 'curator', 'sleep')),
    actor_id TEXT, request_id TEXT, broker_instance_id TEXT NOT NULL, hold_usd TEXT NOT NULL,
    finish_up INTEGER NOT NULL DEFAULT 0,
    state TEXT NOT NULL CHECK (state IN ('held', 'dispatched', 'settled', 'released', 'missing_usage')),
    settled_usd TEXT NOT NULL DEFAULT '0', expires_wall REAL NOT NULL, created_wall REAL NOT NULL,
    updated_wall REAL NOT NULL, diagnostic_json TEXT
);
CREATE INDEX holds_envelope_state ON holds (envelope_id, state);
CREATE INDEX holds_broker_state ON holds (broker_instance_id, state);
CREATE TABLE rate_breakers (
    route_key TEXT PRIMARY KEY, failure_walls_json TEXT NOT NULL,
    open_until_wall REAL NOT NULL DEFAULT 0, consecutive_opens INTEGER NOT NULL DEFAULT 0,
    half_open_in_flight INTEGER NOT NULL DEFAULT 0, updated_wall REAL NOT NULL
);
"""


def identifier(value, *, what: str = 'identifier') -> str:
    if not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None:
        raise ValueError(f'Invalid spend authorization {what}')
    return value


def utc_deadline(value: str) -> datetime:
    """Strict RFC 3339 UTC timestamp (`Z` or `+00:00`)."""
    if not isinstance(value, str) or _RFC3339_UTC.fullmatch(value) is None:
        raise ValueError('Expected a strict RFC 3339 UTC timestamp')
    deadline = datetime.fromisoformat(value)
    if deadline.utcoffset() != timedelta(0):
        raise ValueError('Expected a strict RFC 3339 UTC timestamp')
    return deadline


@dataclass(frozen=True)
class HoldDecision:
    admitted: bool
    hold_id: str | None = None
    code: str | None = None
    message: str | None = None


def breaker_cooldown(consecutive_opens: int) -> float:
    """60, 120, 240, then 300 seconds for the first, second, third and later opens."""
    return min(BREAKER_BASE_COOLDOWN_SECONDS * 2 ** max(0, consecutive_opens - 1), BREAKER_MAX_COOLDOWN_SECONDS)


class Ledger:
    def __init__(self, path: Path):
        self.path = Path(path).absolute()
        if self.path != self.path.resolve():
            raise ValueError('Spend ledger path must be canonical and symlink-free')
        self._envelope_id: str | None = None

    @staticmethod
    def path_for(runtime: Path, authorization_id: str) -> Path:
        return Path(runtime).absolute() / 'spend-authorizations' / identifier(authorization_id) / 'ledger.sqlite3'

    @classmethod
    def create(cls, lineage_key, limit_usd, finish_reserve_usd, expires_at, *, path: Path,
               policy_sha256: str | None = None, now: float | None = None) -> 'Ledger':
        limit, reserve = parse_usd(limit_usd), parse_usd(finish_reserve_usd)
        if limit <= 0 or reserve > limit:
            raise ValueError('Invalid envelope limit or finish-up reserve')
        identifier(lineage_key, what='lineage key')
        expires_wall = utc_deadline(expires_at).timestamp()
        created = time.time() if now is None else now
        if expires_wall <= created:
            raise ValueError('Spend authorization expiry is already in the past')
        if policy_sha256 is None:
            policy_sha256 = '0' * 64
        elif not isinstance(policy_sha256, str) or re.fullmatch(r'[0-9a-f]{64}', policy_sha256) is None:
            raise ValueError('Invalid policy digest')
        ledger = cls(path)
        ledger.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if ledger.path.exists():
            raise ValueError('Spend ledger already exists')
        envelope_id = secrets.token_hex(16)
        with closing(sqlite3.connect(ledger.path, isolation_level=None)) as db:
            if db.execute('PRAGMA journal_mode = WAL').fetchone()[0] != 'wal':
                raise ValueError('Spend authorization requires SQLite WAL')
            db.execute('PRAGMA synchronous = FULL')
            db.execute('PRAGMA foreign_keys = ON')
            db.execute('PRAGMA busy_timeout = 5000')
            db.execute('BEGIN IMMEDIATE')
            for statement in filter(None, (part.strip() for part in _DDL.split(';\n'))):
                db.execute(statement)
            db.execute('INSERT INTO envelopes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)',
                       (envelope_id, SCHEMA, lineage_key, format_usd(limit), format_usd(reserve), expires_at,
                        expires_wall, policy_sha256, created))
            db.execute(f'PRAGMA user_version = {USER_VERSION}')
            db.execute('COMMIT')
        ledger._envelope_id = envelope_id
        return ledger

    @contextmanager
    def _transaction(self):
        with closing(sqlite3.connect(self.path.as_uri() + '?mode=rw', uri=True, isolation_level=None)) as db:
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA foreign_keys = ON')
            db.execute('PRAGMA busy_timeout = 5000')
            db.execute('PRAGMA synchronous = FULL')
            if db.execute('PRAGMA journal_mode').fetchone()[0] != 'wal':
                raise ValueError('Spend authorization requires SQLite WAL')
            if db.execute('PRAGMA user_version').fetchone()[0] != USER_VERSION:
                raise ValueError(f'Unsupported spend ledger version; expected {SCHEMA}')
            db.execute('BEGIN IMMEDIATE')
            with db:
                yield db

    @property
    def envelope_id(self) -> str:
        if self._envelope_id is None:
            with self._transaction() as db:
                self._envelope_id = self._envelope(db)['id']
        return self._envelope_id

    def expires_wall(self) -> float:
        with self._transaction() as db:
            return self._envelope(db)['expires_wall']

    def _envelope(self, db, envelope_id: str | None = None) -> dict:
        row = db.execute('SELECT * FROM envelopes' + (' WHERE id = ?' if envelope_id else ''),
                         (envelope_id,) if envelope_id else ()).fetchone()
        if row is None or row['schema'] != SCHEMA:
            raise ValueError('Unsupported or missing spend authorization envelope')
        return dict(row)

    @staticmethod
    def _totals(db, envelope: dict) -> dict:
        tracked = active = finish = Decimal(0)
        for row in db.execute('SELECT hold_usd, settled_usd, finish_up, state FROM holds WHERE envelope_id = ?',
                              (envelope['id'],)):
            if row['state'] in SETTLED_STATES:
                amount = parse_usd(row['settled_usd'])
                tracked += amount
            elif row['state'] in LIVE_STATES:
                amount = parse_usd(row['hold_usd'])
                active += amount
            else:
                continue
            if row['finish_up']:
                finish += amount
        return dict(tracked_spend=tracked, active_holds=active, finish_spent_or_held=finish)

    def status(self, *, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        with self._transaction() as db:
            envelope = self._envelope(db)
            totals = self._totals(db, envelope)
            holds = [dict(row) for row in db.execute('SELECT * FROM holds WHERE envelope_id = ? ORDER BY created_wall, hold_id',
                                                     (envelope['id'],))]
        return dict(envelope, revoked=bool(envelope['revoked']), expired=now >= envelope['expires_wall'],
                    **{name: format_usd(value) for name, value in totals.items()}, holds=holds)

    # -- holds --------------------------------------------------------------------------
    def place_hold(self, envelope_id: str, session: str, lane: str, hold_usd: str, broker_instance_id: str,
                   expires_wall: float, *, actor_id: str | None = None, request_id: str | None = None,
                   finish_up: bool = False, now: float | None = None) -> HoldDecision:
        now = time.time() if now is None else now
        amount = parse_usd(hold_usd)
        if lane not in LANES:
            raise ValueError(f'Unsupported spend lane {lane!r}')
        identifier(session, what='session')
        identifier(broker_instance_id, what='broker instance')
        for value in (actor_id, request_id):
            if value is not None:
                identifier(value, what='correlation id')
        if not isinstance(expires_wall, (int, float)) or not 0 < expires_wall < math.inf:
            raise ValueError('Invalid hold expiry')
        with self._transaction() as db:
            envelope = self._envelope(db, envelope_id)
            refused = self._refusal(db, envelope, session, lane, amount, finish_up, now)
            if refused is not None:
                return HoldDecision(False, None, *refused)
            hold_id = secrets.token_hex(16)
            db.execute('INSERT INTO holds (hold_id, envelope_id, session, lane, actor_id, request_id, broker_instance_id,'
                       " hold_usd, finish_up, state, settled_usd, expires_wall, created_wall, updated_wall)"
                       " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'held', '0', ?, ?, ?)",
                       (hold_id, envelope_id, session, lane, actor_id, request_id, broker_instance_id,
                        format_usd(amount), int(finish_up), float(expires_wall), now, now))
            return HoldDecision(True, hold_id)

    def _refusal(self, db, envelope, session, lane, amount, finish_up, now) -> tuple[str, str] | None:
        if envelope['revoked']:
            return 'envelope-revoked', 'The spend envelope is revoked'
        if now >= envelope['expires_wall']:
            return 'envelope-expired', 'The spend envelope has expired'
        if finish_up and lane != 'player':
            return 'finish-up-foreground-only', 'Only the foreground player may draw the finish-up reserve'
        if lane in PLAYER_SIDE_LANES:
            count = db.execute("SELECT COUNT(*) FROM holds WHERE envelope_id = ? AND session = ? AND lane IN ('player', 'reflection')"
                               " AND state IN ('held', 'dispatched')", (envelope['id'], session)).fetchone()[0]
            if count >= MAX_PLAYER_SIDE_CONCURRENT_HOLDS:
                return 'concurrency-limit', 'Too many concurrent player-side holds'
        totals = self._totals(db, envelope)
        limit, reserve = parse_usd(envelope['limit_usd']), parse_usd(envelope['finish_reserve_usd'])
        committed = totals['tracked_spend'] + totals['active_holds'] + amount
        finishing = totals['finish_spent_or_held']
        if finish_up:
            if finishing + amount > reserve or committed > limit:
                return 'finish-reserve-exhausted', 'The finish-up reserve cannot cover this request'
            return None
        if committed + max(Decimal(0), reserve - finishing) > limit:
            if finishing < reserve:
                return 'spend-reserve-reached', 'Ordinary spend reached the protected finish-up reserve'
            return 'envelope-exhausted', 'The spend envelope is exhausted'
        return None

    @staticmethod
    def _hold(db, hold_id):
        row = db.execute('SELECT * FROM holds WHERE hold_id = ?', (hold_id,)).fetchone()
        if row is None:
            raise ValueError('Unknown spend hold')
        return row

    def mark_dispatched(self, hold_id: str, *, now: float | None = None) -> None:
        now = time.time() if now is None else now
        with self._transaction() as db:
            row = self._hold(db, hold_id)
            if row['state'] != 'held':
                raise ValueError(f"Spend hold is {row['state']}, not held")
            db.execute("UPDATE holds SET state = 'dispatched', updated_wall = ? WHERE hold_id = ?", (now, hold_id))

    def _finish(self, hold_id, state, settled, diagnostic, now) -> dict:
        with self._transaction() as db:
            row = self._hold(db, hold_id)
            if row['state'] not in LIVE_STATES:
                return dict(row)  # already terminal (settled, or recovered after a broker crash)
            db.execute('UPDATE holds SET state = ?, settled_usd = ?, updated_wall = ?, diagnostic_json = ? WHERE hold_id = ?',
                       (state, format_usd(settled), now, canonical(diagnostic, sort_keys=True) if diagnostic else None,
                        hold_id))
            return dict(self._hold(db, hold_id))

    def release_pre_dispatch(self, hold_id: str, *, reason: str = 'pre-dispatch-abort', now: float | None = None) -> dict:
        now = time.time() if now is None else now
        with self._transaction() as db:
            if self._hold(db, hold_id)['state'] == 'dispatched':
                raise ValueError('A dispatched hold cannot be released as a pre-dispatch abort')
        return self._finish(hold_id, 'released', Decimal(0), dict(release=reason), now)

    def settle_hold(self, hold_id: str, actual_usd: Decimal | None = None, *, estimated_usd: Decimal | None = None,
                    diagnostic: dict | None = None, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        if actual_usd is not None:
            return self._finish(hold_id, 'settled', actual_usd, diagnostic, now)
        if estimated_usd is not None:
            return self._finish(hold_id, 'missing_usage', estimated_usd,
                                dict(diagnostic or {}, missing_usage='estimated-from-tokens'), now)
        return self._finish(hold_id, 'missing_usage', Decimal(0), dict(diagnostic or {}, missing_usage='no-usage'), now)

    def recover_orphaned_holds(self, envelope_id: str, *, active_broker_instance_id: str | None = None,
                               dead_broker_instance_ids=(), now: float | None = None) -> list[dict]:
        now = time.time() if now is None else now
        dead = set(dead_broker_instance_ids)
        recovered = []
        with self._transaction() as db:
            self._envelope(db, envelope_id)
            for row in db.execute("SELECT * FROM holds WHERE envelope_id = ? AND state IN ('held', 'dispatched')",
                                  (envelope_id,)).fetchall():
                foreign = active_broker_instance_id is not None and row['broker_instance_id'] != active_broker_instance_id
                if not (foreign or row['broker_instance_id'] in dead or row['expires_wall'] <= now):
                    continue
                diagnostic = dict(recovery='orphaned-broker-hold', previous_state=row['state'],
                                  broker_instance_id=row['broker_instance_id'])
                db.execute("UPDATE holds SET state = 'missing_usage', settled_usd = '0', updated_wall = ?, diagnostic_json = ?"
                           ' WHERE hold_id = ?', (now, canonical(diagnostic, sort_keys=True), row['hold_id']))
                recovered.append(dict(self._hold(db, row['hold_id'])))
        return recovered

    def revoke(self) -> None:
        with self._transaction() as db:
            db.execute('UPDATE envelopes SET revoked = 1')

    # -- persisted failure-loop rate breaker ---------------------------------------------
    @staticmethod
    def _breaker_row(db, route_key, now):
        row = db.execute('SELECT * FROM rate_breakers WHERE route_key = ?', (route_key,)).fetchone()
        if row is None:
            return dict(route_key=route_key, failures=[], open_until_wall=0.0, consecutive_opens=0,
                        half_open_in_flight=0, updated_wall=now)
        failures = [wall for wall in strict_loads(row['failure_walls_json']) if now - wall < BREAKER_WINDOW_SECONDS]
        return dict(route_key=route_key, failures=failures, open_until_wall=row['open_until_wall'],
                    consecutive_opens=row['consecutive_opens'], half_open_in_flight=row['half_open_in_flight'],
                    updated_wall=row['updated_wall'])

    @staticmethod
    def _store_breaker(db, state, now):
        db.execute('INSERT INTO rate_breakers (route_key, failure_walls_json, open_until_wall, consecutive_opens,'
                   ' half_open_in_flight, updated_wall) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(route_key) DO UPDATE SET'
                   ' failure_walls_json = excluded.failure_walls_json, open_until_wall = excluded.open_until_wall,'
                   ' consecutive_opens = excluded.consecutive_opens, half_open_in_flight = excluded.half_open_in_flight,'
                   ' updated_wall = excluded.updated_wall',
                   (state['route_key'], json.dumps(state['failures']), state['open_until_wall'],
                    state['consecutive_opens'], state['half_open_in_flight'], now))

    @staticmethod
    def _breaker_state(state, now) -> str:
        if state['open_until_wall'] > now:
            return 'open'
        return 'half_open' if state['consecutive_opens'] > 0 else 'closed'

    def rate_breaker_status(self, route_key: str, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        with self._transaction() as db:
            state = self._breaker_row(db, route_key, now)
        label = self._breaker_state(state, now)
        return dict(state=label, failures=len(state['failures']),
                    open_until_wall=state['open_until_wall'] if state['consecutive_opens'] else None)

    def rate_breaker_admit(self, route_key: str, now: float | None = None) -> bool:
        """Closed admits; open refuses; half-open admits one probe until it reports an outcome."""
        now = time.time() if now is None else now
        with self._transaction() as db:
            state = self._breaker_row(db, route_key, now)
            label = self._breaker_state(state, now)
            if label == 'closed':
                return True
            if label == 'open':
                return False
            if state['half_open_in_flight'] and now - state['updated_wall'] < BREAKER_MAX_COOLDOWN_SECONDS:
                return False
            state['half_open_in_flight'] = 1
            self._store_breaker(db, state, now)
            return True

    def rate_breaker_cancel_probe(self, route_key: str, now: float | None = None) -> None:
        now = time.time() if now is None else now
        with self._transaction() as db:
            state = self._breaker_row(db, route_key, now)
            if state['half_open_in_flight']:
                state['half_open_in_flight'] = 0
                self._store_breaker(db, state, now)

    def rate_breaker_record(self, route_key: str, success: bool, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        with self._transaction() as db:
            state = self._breaker_row(db, route_key, now)
            probing = self._breaker_state(state, now) == 'half_open'
            if success:
                if probing or not state['consecutive_opens']:
                    state.update(failures=[], open_until_wall=0.0, consecutive_opens=0)
                state['half_open_in_flight'] = 0
            else:
                state['failures'].append(now)
                if probing:
                    state['consecutive_opens'] += 1
                    state['open_until_wall'] = now + breaker_cooldown(state['consecutive_opens'])
                elif len(state['failures']) >= BREAKER_FAILURES and state['open_until_wall'] <= now:
                    state['consecutive_opens'] = 1
                    state['open_until_wall'] = now + breaker_cooldown(1)
                state['half_open_in_flight'] = 0
            self._store_breaker(db, state, now)
        label = self._breaker_state(state, now)
        return dict(state=label, failures=len(state['failures']),
                    open_until_wall=state['open_until_wall'] if state['consecutive_opens'] else None)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-root', type=Path, default=Path(__file__).resolve().parents[1] / '.runtime')
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ('create', 'status', 'revoke', 'recover'):
        sub = commands.add_parser(command)
        sub.add_argument('authorization_id')
        if command == 'create':
            sub.add_argument('--lineage-key', required=True)
            sub.add_argument('--limit-usd', required=True)
            sub.add_argument('--finish-reserve-usd', default='0')
            sub.add_argument('--expires-at', required=True)
            sub.add_argument('--policy-sha256')
        if command == 'recover':
            sub.add_argument('--dead-broker-instance', action='append', default=[])
    args = parser.parse_args(argv)
    try:
        path = Ledger.path_for(args.runtime_root, args.authorization_id)
        if args.command == 'create':
            ledger = Ledger.create(args.lineage_key, args.limit_usd, args.finish_reserve_usd, args.expires_at,
                                   path=path, policy_sha256=args.policy_sha256)
        else:
            ledger = Ledger(path)
            if args.command == 'revoke':
                ledger.revoke()
            elif args.command == 'recover':
                ledger.recover_orphaned_holds(ledger.envelope_id, dead_broker_instance_ids=args.dead_broker_instance)
        print(json.dumps(ledger.status(), sort_keys=True))
    except (OSError, ValueError, sqlite3.Error, KeyError, TypeError, ArithmeticError) as exc:
        parser.exit(1, f'spend_authorization: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
