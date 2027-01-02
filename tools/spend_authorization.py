"""Single-pool rolling spend authorization (`spend-authorization/4`, SQLite WAL).

One envelope (`limit_usd`, `finish_reserve_usd`, `expires_at`) is shared by the foreground player
and live curator/hygiene with no per-admission slices and no background sub-caps.
Every upstream request takes a transient *hold* first; the spend broker (`tools/spend_broker.py`)
settles it best-effort. A hold that never settles (broker crash, dropped stream) is recovered
diagnostically. Dispatched holds retain unresolved exposure; unsent holds release their ceiling.
Wire USD uses exact canonical decimal text (`harness.money`).
"""
from __future__ import annotations

import argparse
from collections import deque
from collections.abc import Callable
from contextlib import ExitStack, closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import MAX_EMAX, MIN_EMIN, Context, Decimal, localcontext
import json
import math
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time
from urllib.parse import quote

from harness.jsonio import canonical, strict_loads
from harness.money import format_usd, parse_usd

SCHEMA = 'spend-authorization/4'
USER_VERSION = 4
LANES = frozenset(('player', 'curator'))
PLAYER_SIDE_LANES = ('player',)
MAX_PLAYER_SIDE_CONCURRENT_HOLDS = 3
LIVE_STATES = ('held', 'dispatched')
SETTLED_STATES = ('settled', 'missing_usage', 'capacity_deferred')
_TOTAL_COLUMNS = {
    'tracked_spend': 'tracked_units',
    'active_holds': 'active_units',
    'unresolved_exposure': 'exposure_units',
    'finish_spent_or_held': 'finish_units',
}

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
    revoked INTEGER NOT NULL DEFAULT 0,
    unit_places INTEGER NOT NULL DEFAULT 9,
    tracked_units BLOB NOT NULL DEFAULT 0, active_units BLOB NOT NULL DEFAULT 0,
    exposure_units BLOB NOT NULL DEFAULT 0, finish_units BLOB NOT NULL DEFAULT 0
);
CREATE TABLE holds (
    hold_id TEXT PRIMARY KEY, envelope_id TEXT NOT NULL REFERENCES envelopes(id),
    session TEXT NOT NULL,
    lane TEXT NOT NULL CHECK (lane IN ('player', 'curator')),
    actor_id TEXT, request_id TEXT, broker_instance_id TEXT NOT NULL, hold_usd TEXT NOT NULL,
    finish_up INTEGER NOT NULL DEFAULT 0,
    state TEXT NOT NULL CHECK (state IN ('held', 'dispatched', 'settled', 'released', 'missing_usage', 'capacity_deferred')),
    settled_usd TEXT NOT NULL DEFAULT '0', expires_wall REAL NOT NULL, created_wall REAL NOT NULL,
    updated_wall REAL NOT NULL, diagnostic_json TEXT
);
CREATE INDEX holds_envelope_state ON holds (envelope_id, state);
CREATE INDEX holds_live_expiry ON holds (broker_instance_id, expires_wall)
    WHERE state IN ('held', 'dispatched');
CREATE INDEX holds_live_session ON holds (envelope_id, session, lane)
    WHERE state IN ('held', 'dispatched');
CREATE TABLE rate_breakers (
    route_key TEXT PRIMARY KEY, failure_walls_json TEXT NOT NULL,
    open_until_wall REAL NOT NULL DEFAULT 0, consecutive_opens INTEGER NOT NULL DEFAULT 0,
    probe_attempt_id TEXT, probe_expires_wall REAL, probe_broker_instance_id TEXT
);
"""


def _usd_context(*amounts: Decimal) -> Context:
    """Cover all places from the largest operand to the smallest, plus a carry digit."""
    highest = max(amount.adjusted() for amount in amounts)
    lowest = min(amount.as_tuple().exponent for amount in amounts)
    return Context(prec=highest - lowest + 2, Emin=MIN_EMIN, Emax=MAX_EMAX)


def unresolved_exposure(state: str, held: Decimal, settled: Decimal) -> Decimal:
    if state != 'missing_usage' or settled >= held:
        return Decimal(0)
    return _usd_context(held, settled).subtract(held, settled)


def _read_units(value: int | bytes) -> int:
    return int.from_bytes(value, 'big') if isinstance(value, bytes) else value


def _store_units(units: int) -> int | bytes:
    # SQLite INTEGER is signed 64-bit. Use the same integer in binary when the
    # precision or magnitude exceeds that range.
    if units < 2**63:
        return units
    return units.to_bytes((units.bit_length() + 7) // 8, 'big')


def _as_units(amount: Decimal, places: int) -> int:
    numerator, denominator = amount.as_integer_ratio()
    return numerator * 10**places // denominator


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


@dataclass(frozen=True)
class CommitmentIncrease:
    envelope_id: str
    session: str
    lane: str
    hold_id: str
    previous_usd: str
    committed_usd: str
    observed_at: float
    mutation: str


@dataclass(frozen=True)
class BreakerDecision:
    admitted: bool
    retry_after_seconds: int | None = None
    code: str | None = None
    message: str | None = None
    probe: bool = False

    def __bool__(self) -> bool:
        return self.admitted


class DispatchRefused(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def breaker_cooldown(consecutive_opens: int) -> float:
    """60, 120, 240, then 300 seconds for the first, second, third and later opens."""
    return min(BREAKER_BASE_COOLDOWN_SECONDS * 2 ** max(0, consecutive_opens - 1), BREAKER_MAX_COOLDOWN_SECONDS)


class Ledger:
    def __init__(self, path: Path):
        self.path = Path(path).absolute()
        if self.path != self.path.resolve():
            raise ValueError('Spend ledger path must be canonical and symlink-free')
        self._envelope_id: str | None = None
        self._commitment_lock = threading.Lock()
        self._commitment_observers: dict[str, dict[object, tuple[Callable, deque[CommitmentIncrease]]]] = {}

    @staticmethod
    def path_for(runtime: Path, authorization_id: str) -> Path:
        return Path(runtime).absolute() / 'state/spend-authorizations' / identifier(authorization_id) / 'ledger.sqlite3'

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
            db.execute('INSERT INTO envelopes (id, schema, lineage_key, limit_usd, finish_reserve_usd, expires_at,'
                       ' expires_wall, policy_sha256, created_wall) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                       (envelope_id, SCHEMA, lineage_key, format_usd(limit), format_usd(reserve), expires_at,
                        expires_wall, policy_sha256, created))
            db.execute(f'PRAGMA user_version = {USER_VERSION}')
            db.execute('COMMIT')
        ledger._envelope_id = envelope_id
        return ledger

    @contextmanager
    def _transaction(self, *, timeout: float | None = None):
        deadline = None if timeout is None else time.monotonic() + max(0.0, timeout)
        busy_ms = 5000 if timeout is None else max(1, int(timeout * 1000))
        with closing(sqlite3.connect(self.path.as_uri() + '?mode=rw', uri=True, isolation_level=None,
                                     timeout=busy_ms / 1000.0)) as db:
            db.row_factory = sqlite3.Row
            if deadline is not None:
                db.set_progress_handler(lambda: time.monotonic() >= deadline, 1000)
            db.execute('PRAGMA foreign_keys = ON')
            db.execute(f'PRAGMA busy_timeout = {busy_ms}')
            db.execute('PRAGMA synchronous = FULL')
            if db.execute('PRAGMA journal_mode').fetchone()[0] != 'wal':
                raise ValueError('Spend authorization requires SQLite WAL')
            if db.execute('PRAGMA user_version').fetchone()[0] != USER_VERSION:
                raise ValueError(f'Unsupported spend ledger version; expected {SCHEMA}')
            db.execute('BEGIN IMMEDIATE')
            with db:
                self._envelope(db)
                yield db

    @contextmanager
    def _read_connection(self, *, timeout: float | None = None):
        """Read-only WAL snapshot connection without taking a SQLite write lock."""
        deadline = None if timeout is None else time.monotonic() + max(0.0, timeout)
        busy_ms = 5000 if timeout is None else max(1, int(max(0.0, timeout) * 1000))
        uri = f'file:{quote(str(self.path), safe="/")}?mode=ro'
        with closing(sqlite3.connect(uri, uri=True, isolation_level=None,
                                     timeout=busy_ms / 1000.0)) as db:
            db.row_factory = sqlite3.Row
            if deadline is not None:
                db.set_progress_handler(lambda: time.monotonic() >= deadline, 1000)
            db.execute(f'PRAGMA busy_timeout = {busy_ms}')
            if db.execute('PRAGMA journal_mode').fetchone()[0] != 'wal':
                raise ValueError('Spend authorization requires SQLite WAL')
            if db.execute('PRAGMA user_version').fetchone()[0] != USER_VERSION:
                raise ValueError(f'Unsupported spend ledger version; expected {SCHEMA}')
            db.execute('BEGIN DEFERRED')
            try:
                yield db
            finally:
                try:
                    db.execute('ROLLBACK')
                except sqlite3.Error:
                    pass

    @property
    def envelope_id(self) -> str:
        if self._envelope_id is None:
            with self._read_connection() as db:
                self._envelope_id = self._envelope(db)['id']
        return self._envelope_id

    def expires_wall(self) -> float:
        with self._read_connection() as db:
            return self._envelope(db)['expires_wall']

    def _envelope(self, db, envelope_id: str | None = None) -> dict:
        row = db.execute('SELECT * FROM envelopes' + (' WHERE id = ?' if envelope_id else ''),
                         (envelope_id,) if envelope_id else ()).fetchone()
        if row is None or row['schema'] != SCHEMA:
            raise ValueError('Unsupported or missing spend authorization envelope')
        return dict(row)

    @staticmethod
    def _totals(envelope: dict) -> dict[str, Decimal]:
        places = envelope['unit_places']
        return {name: Decimal((0, Decimal(_read_units(envelope[column])).as_tuple().digits, -places))
                for name, column in _TOTAL_COLUMNS.items()}

    @staticmethod
    def _update_totals(db, envelope, *, tracked=Decimal(0), active=Decimal(0),
                       exposure=Decimal(0), finish=Decimal(0)):
        # Start with nano-USD and increase the common scale only for finer amounts.
        prior_places = envelope['unit_places']
        deltas = (tracked, active, exposure, finish)
        places = max(prior_places, *(-delta.as_tuple().exponent for delta in deltas if delta), 0)
        multiplier = 10 ** (places - prior_places)
        units = [_store_units(_read_units(envelope[column]) * multiplier + _as_units(delta, places))
                 for column, delta in zip(_TOTAL_COLUMNS.values(), deltas)]
        db.execute('UPDATE envelopes SET unit_places = ?, tracked_units = ?, active_units = ?,'
                   ' exposure_units = ?, finish_units = ? WHERE id = ?', (places, *units, envelope['id']))

    @staticmethod
    def _session_commitment(db, envelope_id: str, session: str) -> Decimal:
        total = Decimal(0)
        for state, hold_usd, settled_usd in db.execute(
                "SELECT state, hold_usd, settled_usd FROM holds WHERE envelope_id = ? AND session = ?"
                " AND state NOT IN ('released', 'capacity_deferred')", (envelope_id, session)):
            if state in LIVE_STATES:
                amount = parse_usd(hold_usd)
            else:
                # For missing usage, settled spend plus unresolved exposure is max(held, settled).
                amount = parse_usd(settled_usd)
                if state == 'missing_usage':
                    amount = max(amount, parse_usd(hold_usd))
            total = _usd_context(total, amount).add(total, amount)
        return total

    def session_commitment(self, session: str, *, timeout: float = 5.0) -> str:
        """Read exact all-lane commitment for one session from a read-only WAL snapshot."""
        with self._read_connection(timeout=timeout) as db:
            envelope_id = self._envelope_id or self._envelope(db)['id']
            return format_usd(self._session_commitment(db, envelope_id, session))

    def observe_session_commitment(self, session: str, observer: Callable[[CommitmentIncrease], None]) -> Callable[[], None]:
        """Subscribe on this Ledger instance. Return a function that removes the subscription."""
        subscription = object()
        with self._commitment_lock:
            self._commitment_observers.setdefault(session, {})[subscription] = (observer, deque())

        def unsubscribe():
            with self._commitment_lock:
                observers = self._commitment_observers.get(session)
                if observers is not None:
                    removed = observers.pop(subscription, None)
                    if removed is not None:
                        removed[1].clear()
                    if not observers:
                        del self._commitment_observers[session]

        return unsubscribe

    def _record_commitment_increase(self, events, db, envelope_id, session, lane, hold_id, now, mutation, increase):
        with self._commitment_lock:
            if increase <= 0 or session not in self._commitment_observers:
                return
        previous = self._session_commitment(db, envelope_id, session)
        committed = _usd_context(previous, increase).add(previous, increase)
        events.append(CommitmentIncrease(envelope_id, session, lane, hold_id, format_usd(previous),
                                         format_usd(committed), now, mutation))

    @contextmanager
    def _commitment_transaction(self):
        events = []
        ready = []
        with ExitStack() as after_commit:
            with self._transaction() as db:
                yield db, events
                if not events:
                    return
                # Take the queue lock before releasing SQLite's writer lock to preserve commit order.
                after_commit.enter_context(self._commitment_lock)
            for event in events:
                for observer, pending in self._commitment_observers.get(event.session, {}).values():
                    if not pending:
                        ready.append((observer, pending))
                    pending.append(event)
        for observer, pending in ready:
            while True:
                with self._commitment_lock:
                    if not pending:
                        break
                    event = pending[0]
                try:
                    observer(event)
                except Exception:
                    # Accounting already committed. Observer errors must never reach the caller.
                    pass
                with self._commitment_lock:
                    if pending:
                        pending.popleft()

    def status(self, *, include_holds: bool = False, now: float | None = None, timeout: float | None = None) -> dict:
        now = time.time() if now is None else now
        with self._read_connection(timeout=timeout) as db:
            envelope = self._envelope(db)
            totals = self._totals(envelope)
            if include_holds:
                envelope['holds'] = [dict(row) for row in db.execute(
                    'SELECT * FROM holds WHERE envelope_id = ? ORDER BY created_wall, hold_id', (envelope['id'],))]
        for column in ('unit_places', *_TOTAL_COLUMNS.values()):
            del envelope[column]
        return dict(envelope, revoked=bool(envelope['revoked']), expired=now >= envelope['expires_wall'],
                    **{name: format_usd(value) for name, value in totals.items()})

    # -- holds --------------------------------------------------------------------------
    def place_hold(self, envelope_id: str, session: str, lane: str, hold_usd: str, broker_instance_id: str,
                   expires_wall: float, *, actor_id: str | None = None, request_id: str | None = None,
                   finish_up: bool = False, now: float | None = None) -> HoldDecision:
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
        with self._commitment_transaction() as (db, events):
            envelope = self._envelope(db, envelope_id)
            now = time.time() if now is None else now
            refused = self._refusal(db, envelope, session, lane, amount, finish_up, now)
            if refused is not None:
                return HoldDecision(False, None, *refused)
            hold_id = secrets.token_hex(16)
            self._record_commitment_increase(events, db, envelope_id, session, lane, hold_id, now, 'place_hold', amount)
            db.execute('INSERT INTO holds (hold_id, envelope_id, session, lane, actor_id, request_id, broker_instance_id,'
                       " hold_usd, finish_up, state, settled_usd, expires_wall, created_wall, updated_wall)"
                       " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'held', '0', ?, ?, ?)",
                       (hold_id, envelope_id, session, lane, actor_id, request_id, broker_instance_id,
                        format_usd(amount), int(finish_up), float(expires_wall), now, now))
            self._update_totals(db, envelope, active=amount, finish=amount if finish_up else Decimal(0))
        return HoldDecision(True, hold_id)

    def _refusal(self, db, envelope, session, lane, amount, finish_up, now) -> tuple[str, str] | None:
        if refused := self._dispatch_refusal(envelope, now):
            return refused
        if finish_up and lane != 'player':
            return 'finish-up-foreground-only', 'Only the foreground player may draw the finish-up reserve'
        if lane in PLAYER_SIDE_LANES:
            count = db.execute("SELECT COUNT(*) FROM (SELECT 1 FROM holds WHERE envelope_id = ? AND session = ? AND lane = 'player'"
                               " AND state IN ('held', 'dispatched') LIMIT ?)",
                               (envelope['id'], session, MAX_PLAYER_SIDE_CONCURRENT_HOLDS)).fetchone()[0]
            if count >= MAX_PLAYER_SIDE_CONCURRENT_HOLDS:
                return 'concurrency-limit', 'Too many concurrent player-side holds'
        totals = self._totals(envelope)
        limit, reserve = parse_usd(envelope['limit_usd']), parse_usd(envelope['finish_reserve_usd'])
        tracked, active, finishing = totals['tracked_spend'], totals['active_holds'], totals['finish_spent_or_held']
        exposure = totals['unresolved_exposure']
        with localcontext(_usd_context(tracked, active, amount, reserve, finishing, exposure)):
            committed = tracked + active + exposure + amount
            if finish_up:
                if finishing + amount > reserve or committed > limit:
                    return 'finish-reserve-exhausted', 'The finish-up reserve cannot cover this request'
                return None
            if committed + max(Decimal(0), reserve - finishing) > limit:
                if finishing < reserve:
                    code = 'spend-reserve-reached' if lane == 'player' else 'reserve-protected'
                    return code, 'Ordinary spend reached the protected finish-up reserve'
                return 'envelope-exhausted', 'The spend envelope is exhausted'
        return None

    @staticmethod
    def _hold(db, hold_id):
        row = db.execute('SELECT * FROM holds WHERE hold_id = ?', (hold_id,)).fetchone()
        if row is None:
            raise ValueError('Unknown spend hold')
        return row

    @staticmethod
    def _dispatch_refusal(envelope, now):
        if envelope['revoked']:
            return 'envelope-revoked', 'The spend envelope is revoked'
        if now >= envelope['expires_wall']:
            return 'envelope-expired', 'The spend envelope has expired'
        return None

    def mark_dispatched(self, hold_id: str, *, now: float | None = None, diagnostic: dict | None = None) -> float:
        """Authorize dispatch and return the envelope deadline for the first upstream write."""
        with self._transaction() as db:
            row = self._hold(db, hold_id)
            if row['state'] != 'held':
                raise ValueError(f"Spend hold is {row['state']}, not held")
            envelope = self._envelope(db, row['envelope_id'])
            now = time.time() if now is None else now
            refused = self._dispatch_refusal(envelope, now)
            if refused:
                self._set_terminal(db, row, 'released', Decimal(0), dict(diagnostic or {}, release=refused[0]), now)
            else:
                db.execute("UPDATE holds SET state = 'dispatched', updated_wall = ? WHERE hold_id = ?", (now, hold_id))
        if refused:
            raise DispatchRefused(*refused)
        return envelope['expires_wall']

    def _set_terminal(self, db, row, state, settled, diagnostic, now, *, commitment_events=None):
        settled = parse_usd(format_usd(settled))
        held = parse_usd(row['hold_usd'])
        exposure = unresolved_exposure(state, held, settled)
        committed = held if exposure else settled
        if commitment_events is not None and committed > held:
            increase = _usd_context(committed, held).subtract(committed, held)
            self._record_commitment_increase(commitment_events, db, row['envelope_id'], row['session'], row['lane'],
                                             row['hold_id'], now, 'settle_hold', increase)
        finish_delta = _usd_context(committed, held).subtract(committed, held) if row['finish_up'] else Decimal(0)
        self._update_totals(db, self._envelope(db, row['envelope_id']), tracked=settled,
                            active=held.copy_negate(), exposure=exposure, finish=finish_delta)
        db.execute('UPDATE holds SET state = ?, settled_usd = ?, updated_wall = ?, diagnostic_json = ? WHERE hold_id = ?',
                   (state, format_usd(settled), now, canonical(diagnostic, sort_keys=True) if diagnostic else None,
                    row['hold_id']))
        return dict(self._hold(db, row['hold_id']))

    def _finish(self, hold_id, state, settled, diagnostic, now, *, unsent=False) -> dict:
        with self._commitment_transaction() as (db, events):
            row = self._hold(db, hold_id)
            if row['state'] not in LIVE_STATES:
                return dict(row)
            if state == 'released' and row['state'] == 'dispatched' and not unsent:
                raise ValueError('A dispatched hold cannot be released as a pre-dispatch abort')
            if state == 'capacity_deferred' and row['state'] != 'dispatched':
                raise ValueError('A capacity deferral requires a dispatched hold')
            return self._set_terminal(db, row, state, settled, diagnostic, now, commitment_events=events)

    def release_pre_dispatch(self, hold_id: str, *, reason: str = 'pre-dispatch-abort', diagnostic: dict | None = None,
                             now: float | None = None) -> dict:
        now = time.time() if now is None else now
        return self._finish(hold_id, 'released', Decimal(0), dict(diagnostic or {}, release=reason), now)

    def release_unsent(self, hold_id: str, *, reason: str, diagnostic: dict | None = None) -> dict:
        """The dispatch owner verified it did not write any request bytes after marking the hold."""
        return self._finish(hold_id, 'released', Decimal(0), dict(diagnostic or {}, release=reason),
                            time.time(), unsent=True)

    def defer_capacity(self, hold_id: str, *, diagnostic: dict, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        return self._finish(hold_id, 'capacity_deferred', Decimal(0), diagnostic, now)

    def settle_hold(self, hold_id: str, actual_usd: Decimal | None = None, *, estimated_usd: Decimal | None = None,
                    diagnostic: dict | None = None, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        if actual_usd is not None:
            return self._finish(hold_id, 'settled', actual_usd, diagnostic, now)
        if estimated_usd is not None:
            return self._finish(hold_id, 'missing_usage', estimated_usd,
                                dict(diagnostic or {}, missing_usage='estimated-from-tokens'), now)
        return self._finish(hold_id, 'missing_usage', Decimal(0), dict(diagnostic or {}, missing_usage='no-usage'), now)

    def _recover_hold(self, db, row, now):
        diagnostic = dict(recovery='orphaned-broker-hold', previous_state=row['state'],
                          broker_instance_id=row['broker_instance_id'])
        state = 'missing_usage' if row['state'] == 'dispatched' else 'released'
        return self._set_terminal(db, row, state, Decimal(0), diagnostic, now)

    def expire_broker_holds(self, envelope_id: str, broker_instance_id: str, *, now: float | None = None,
                            active_hold_ids: frozenset[str] = frozenset()) -> list[dict]:
        now = time.time() if now is None else now
        where = (" WHERE broker_instance_id = ? AND expires_wall <= ?"
                 " AND envelope_id = ? AND state IN ('held', 'dispatched')")
        args = (broker_instance_id, now, envelope_id)
        with self._read_connection() as db:
            if db.execute('SELECT 1 FROM holds' + where + ' LIMIT 1', args).fetchone() is None:
                return []
        with self._transaction() as db:
            rows = db.execute('SELECT * FROM holds' + where, args).fetchall()
            return [self._recover_hold(db, row, now) for row in rows if row['hold_id'] not in active_hold_ids]

    def recover_orphaned_holds(self, envelope_id: str, *, active_broker_instance_id: str | None = None,
                               dead_broker_instance_ids=(), now: float | None = None) -> list[dict]:
        now = time.time() if now is None else now
        dead = set(dead_broker_instance_ids)

        def orphaned(owner, expiry):
            return (expiry <= now or owner in dead
                    or (active_broker_instance_id is not None and owner != active_broker_instance_id))

        with self._transaction() as db:
            self._envelope(db, envelope_id)
            rows = db.execute("SELECT * FROM holds WHERE envelope_id = ? AND state IN ('held', 'dispatched')",
                              (envelope_id,)).fetchall()
            recovered = [self._recover_hold(db, row, now) for row in rows
                         if orphaned(row['broker_instance_id'], row['expires_wall'])]
            for state in db.execute('SELECT route_key, probe_attempt_id, probe_broker_instance_id, probe_expires_wall'
                                    ' FROM rate_breakers WHERE probe_attempt_id IS NOT NULL').fetchall():
                if orphaned(state['probe_broker_instance_id'], state['probe_expires_wall']):
                    self._clear_probe(db, state['route_key'], state['probe_attempt_id'])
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
                        probe_attempt_id=None, probe_expires_wall=None, probe_broker_instance_id=None)
        state = dict(row)
        state['failures'] = [wall for wall in strict_loads(state.pop('failure_walls_json'))
                             if now - wall < BREAKER_WINDOW_SECONDS]
        return state

    @staticmethod
    def _store_breaker(db, state):
        db.execute('INSERT INTO rate_breakers VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(route_key) DO UPDATE SET'
                   ' failure_walls_json = excluded.failure_walls_json, open_until_wall = excluded.open_until_wall,'
                   ' consecutive_opens = excluded.consecutive_opens, probe_attempt_id = excluded.probe_attempt_id,'
                   ' probe_expires_wall = excluded.probe_expires_wall,'
                   ' probe_broker_instance_id = excluded.probe_broker_instance_id',
                   (state['route_key'], json.dumps(state['failures']), state['open_until_wall'],
                    state['consecutive_opens'], state['probe_attempt_id'], state['probe_expires_wall'],
                    state['probe_broker_instance_id']))

    @staticmethod
    def _breaker_status(state, now) -> dict:
        label = 'closed'
        if state['open_until_wall'] > now:
            label = 'open'
        elif state['consecutive_opens']:
            label = 'half_open'
        return dict(state=label, failures=len(state['failures']),
                    open_until_wall=state['open_until_wall'] if state['consecutive_opens'] else None)

    def rate_breaker_status(self, route_key: str, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        with self._read_connection() as db:
            self._envelope(db)
            return self._breaker_status(self._breaker_row(db, route_key, now), now)

    def session_live_holds(self, session: str, *, lanes: tuple[str, ...] | None = None, timeout: float = 5.0) -> list[dict]:
        """Return currently live holds for one session (optionally filtered by lanes) on a WAL read snapshot."""
        if lanes is not None and not lanes:
            return []
        with self._read_connection(timeout=timeout) as db:
            envelope_id = self._envelope_id or self._envelope(db)['id']
            sql = "SELECT * FROM holds WHERE envelope_id = ? AND session = ? AND state IN ('held', 'dispatched')"
            params: list[object] = [envelope_id, session]
            if lanes is not None:
                placeholders = ', '.join('?' for _ in lanes)
                sql += f' AND lane IN ({placeholders})'
                params.extend(lanes)
            sql += ' ORDER BY created_wall, hold_id'
            return [dict(row) for row in db.execute(sql, params).fetchall()]

    def rate_breaker_admit(self, route_key: str, attempt_id: str, expires_wall: float,
                           broker_instance_id: str, *, now: float | None = None) -> BreakerDecision:
        """Atomically verify envelope standing and admit a closed-route request or one half-open probe."""
        with self._transaction() as db:
            now = time.time() if now is None else now
            if (refused := self._dispatch_refusal(self._envelope(db), now)) is not None:
                return BreakerDecision(False, None, refused[0], refused[1])
            state = self._breaker_row(db, route_key, now)
            label = self._breaker_status(state, now)['state']
            if label == 'closed':
                return BreakerDecision(True)
            if label == 'open':
                return BreakerDecision(False, max(1, math.ceil(state['open_until_wall'] - now)),
                                       'rate-breaker-open', 'The route failure-loop breaker is open')
            if state['probe_attempt_id'] and state['probe_expires_wall'] > now:
                return BreakerDecision(False, min(10, max(1, math.ceil(state['probe_expires_wall'] - now))),
                                       'rate-breaker-open', 'The route failure-loop breaker is open')
            state.update(probe_attempt_id=attempt_id, probe_expires_wall=expires_wall,
                         probe_broker_instance_id=broker_instance_id)
            self._store_breaker(db, state)
            return BreakerDecision(True, probe=True)

    @staticmethod
    def _clear_probe(db, route_key, attempt_id):
        db.execute('UPDATE rate_breakers SET probe_attempt_id = NULL, probe_expires_wall = NULL,'
                   ' probe_broker_instance_id = NULL WHERE route_key = ? AND probe_attempt_id = ?',
                   (route_key, attempt_id))

    def rate_breaker_finish(self, route_key: str, attempt_id: str) -> None:
        with self._transaction() as db:
            self._clear_probe(db, route_key, attempt_id)

    def rate_breaker_record(self, route_key: str, attempt_id: str, success: bool, *, now: float | None = None) -> dict:
        with self._transaction() as db:
            now = time.time() if now is None else now
            state = self._breaker_row(db, route_key, now)
            # A timed-out probe can record failure if its slot has not been reclaimed.
            probing = state['probe_attempt_id'] == attempt_id
            if success:
                if not probing:
                    return self._breaker_status(state, now)
                state.update(failures=[], open_until_wall=0.0, consecutive_opens=0)
            else:
                state['failures'].append(now)
                if probing or (not state['consecutive_opens'] and len(state['failures']) >= BREAKER_FAILURES):
                    state['consecutive_opens'] += 1
                    state['open_until_wall'] = now + breaker_cooldown(state['consecutive_opens'])
            self._store_breaker(db, state)
            return self._breaker_status(state, now)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-root', type=Path, default=Path(__file__).resolve().parents[1] / '.runtime')
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ('create', 'status', 'revoke', 'recover'):
        sub = commands.add_parser(command)
        sub.add_argument('authorization_id')
        if command == 'status':
            sub.add_argument('--include-holds', action='store_true')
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
        print(json.dumps(ledger.status(include_holds=getattr(args, 'include_holds', False)), sort_keys=True))
    except (OSError, ValueError, sqlite3.Error, KeyError, TypeError, ArithmeticError) as exc:
        parser.exit(1, f'spend_authorization: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
