"""Durable dollar authorization for bounded campaign and curator work."""
from __future__ import annotations

import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Context, Decimal, Inexact
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import time

from harness.jsonio import canonical, strict_loads

SCHEMA = 'spend-authorization/1'
REF_SCHEMA = 'spend-authorization-ref/1'
KEY_FIELDS = ('player_reservation_key', 'reflection_reservation_key', 'curator_reservation_key')
LANES = frozenset(('player', 'reflection', 'curator', 'sleep'))
EXACT = Context(prec=4000)
EXACT.traps[Inexact] = True


def identifier(value, *, limit=80):
    if not isinstance(value, str) or re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,%d}' % (limit - 1), value) is None:
        raise ValueError('Invalid spend authorization identifier or reservation key')
    return value


def lineage_scope(value):
    if not isinstance(value, str) or re.fullmatch(r'[0-9a-f]{32}', value) is None:
        raise ValueError('Invalid spend lineage key')
    return value


def money(value) -> Decimal:
    if not isinstance(value, (str, Decimal)):
        raise ValueError('Expected exact decimal dollars')
    if isinstance(value, Decimal):
        if not value.is_finite() or not -1000 <= value.adjusted() <= 1000:
            raise ValueError('Invalid decimal dollars')
        value = format(value, 'f')
    if len(value) > 1800 or re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', value) is None:
        raise ValueError('Invalid nonnegative decimal dollars')
    return Decimal(value)


def dollars(value: Decimal) -> str:
    result = format(value, 'f')
    return result.rstrip('0').rstrip('.') if '.' in result else result



def proxy_money(value) -> Decimal:
    """The existing proxy writes Decimal's text, including exponent notation."""
    if not isinstance(value, str) or len(value) > 1800 or re.fullmatch(r'[0-9]+(?:\.[0-9]+)?(?:[Ee][+-]?[0-9]+)?', value) is None:
        raise ValueError('Invalid exact proxy amount')
    return money(Decimal(value))

def total(values) -> Decimal:
    result = Decimal(0)
    for value in values:
        result = EXACT.add(result, money(value))
    return result


def utc_deadline(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError('Expected an ISO-8601 UTC authorization deadline')
    deadline = datetime.fromisoformat(value)
    if deadline.utcoffset() != timedelta(0) or 'T' not in value:
        raise ValueError('Authorization deadline must be an ISO-8601 UTC timestamp')
    return deadline


def check_deadline(value: str, wall_seconds: float = 0) -> None:
    deadline = utc_deadline(value)
    now = datetime.now(timezone.utc)
    if now >= deadline:
        raise ValueError('Spend authorization deadline has expired')
    if wall_seconds < 0 or now + timedelta(seconds=wall_seconds) > deadline:
        raise ValueError('Planned wall_seconds exceeds the authorization deadline')


def validate_ref(ref: dict) -> None:
    if (not isinstance(ref, dict) or set(ref) != {'schema', 'authorization_id', 'deadline_utc', *KEY_FIELDS}
            or ref['schema'] != REF_SCHEMA):
        raise ValueError('Invalid spend authorization reference')
    identifier(ref['authorization_id'])
    utc_deadline(ref['deadline_utc'])
    keys = [identifier(ref[key], limit=160) for key in KEY_FIELDS if ref[key] is not None]
    if ref[KEY_FIELDS[0]] is None or len(keys) != len(set(keys)):
        raise ValueError('Spend authorization requires distinct lane keys and a player reservation')


def read_proof(path: Path) -> tuple[dict, str]:
    if path != path.resolve() or not path.is_file():
        raise ValueError(f'{path}: close-out proof must be a canonical regular file')
    with path.open('rb') as stream:
        payload = stream.read(16 * 1024 * 1024 + 1)
    if len(payload) > 16 * 1024 * 1024:
        raise ValueError(f'{path}: close-out proof exceeds byte limit')
    value = strict_loads(payload)
    if not isinstance(value, dict):
        raise ValueError(f'{path}: invalid close-out proof')
    return value, hashlib.sha256(payload).hexdigest()


def _has_proxy_artifacts(root):
    def unreadable(error):
        if not isinstance(error, FileNotFoundError) or error.filename != str(root):
            raise error

    artifacts = {'proxy-start.json', 'proxy-close.json', 'proxy-ledger.jsonl'}
    if root != root.resolve():
        return True
    return any(artifacts.intersection((*directories, *files)) or any(Path(path, name).is_symlink() for name in directories)
               for path, directories, files in os.walk(root, onerror=unreadable))


class Ledger:
    def __init__(self, runtime: Path, authorization_id: str):
        self.authorization_id = identifier(authorization_id)
        self.path = runtime.absolute() / 'spend-authorizations' / authorization_id / 'ledger.sqlite3'
        if self.path != self.path.resolve():
            raise ValueError('Spend ledger path must be canonical and symlink-free')

    @classmethod
    def create(cls, runtime, authorization_id, authorized_envelope_usd, envelope_finish_up_reserve_usd,
               deadline_utc, allowed_lineages):
        ledger = cls(runtime, authorization_id)
        limit, reserve = money(authorized_envelope_usd), money(envelope_finish_up_reserve_usd)
        if limit <= 0 or reserve > limit:
            raise ValueError('Invalid authorized envelope or finish-up reserve')
        check_deadline(deadline_utc)
        if allowed_lineages is not None and allowed_lineages != ['*']:
            if not isinstance(allowed_lineages, list) or not allowed_lineages:
                raise ValueError('Expected a list of allowed lineage keys')
            allowed_lineages = sorted(set(map(lineage_scope, allowed_lineages)))
        ledger.path.parent.mkdir(parents=True, mode=0o700)
        with closing(sqlite3.connect(ledger.path, isolation_level=None)) as db:
            if db.execute('PRAGMA journal_mode = WAL').fetchone()[0] != 'wal':
                raise ValueError('Spend authorization requires SQLite WAL')
            db.execute('PRAGMA synchronous = FULL')
            db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE envelope (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    schema TEXT NOT NULL, authorization_id TEXT NOT NULL,
                    authorized_envelope_usd TEXT NOT NULL, envelope_finish_up_reserve_usd TEXT NOT NULL,
                    deadline_utc TEXT NOT NULL, lineages TEXT NOT NULL, breached INTEGER NOT NULL,
                    breach_detail TEXT, closed INTEGER NOT NULL, created_wall REAL NOT NULL
                );
                CREATE TABLE reservation (
                    reservation_key TEXT PRIMARY KEY NOT NULL,
                    lane TEXT NOT NULL, lineage TEXT NOT NULL, amount TEXT NOT NULL, metadata TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('reserved', 'settled')),
                    started INTEGER NOT NULL DEFAULT 0, charge TEXT, proof TEXT
                );
                CREATE TABLE proxy_session (
                    reservation_key TEXT NOT NULL REFERENCES reservation(reservation_key),
                    path TEXT NOT NULL UNIQUE, cap TEXT NOT NULL, charge TEXT, proof TEXT,
                    PRIMARY KEY (reservation_key, path)
                );
            """)
            db.execute("INSERT INTO envelope VALUES (1, ?, ?, ?, ?, ?, ?, 0, NULL, 0, ?)",
                       (SCHEMA, authorization_id, dollars(limit), dollars(reserve), deadline_utc,
                        canonical(allowed_lineages), time.time()))
            db.commit()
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
            db.execute('BEGIN IMMEDIATE')
            with db:
                yield db

    def _envelope(self, db):
        row = db.execute('SELECT * FROM envelope WHERE singleton = 1').fetchone()
        if row is None or row['schema'] != SCHEMA or row['authorization_id'] != self.authorization_id:
            raise ValueError('Unsupported or mismatched spend authorization')
        result = dict(row)
        del result['singleton']
        for name in ('lineages', 'breach_detail'):
            result[name] = strict_loads(result[name]) if result[name] is not None else None
        for name in ('closed', 'breached'):
            result[name] = bool(result[name])
        rows = db.execute('SELECT lane, amount, charge, status FROM reservation').fetchall()
        for reservation in rows:
            if reservation['lane'] not in LANES:
                raise ValueError(f"Unsupported spend authorization lane {reservation['lane']!r}")
        result['settled_usd'] = dollars(total(row['charge'] for row in rows if row['status'] == 'settled'))
        result['pending_conservative_usd'] = dollars(total(row['amount'] for row in rows if row['status'] == 'reserved'))
        return result

    def status(self):
        with self._transaction() as db:
            result = self._envelope(db)
            result['reservations'] = [dict(row, metadata=strict_loads(row['metadata']))
                                      for row in db.execute('SELECT * FROM reservation ORDER BY reservation_key')]
            return result

    @staticmethod
    def _admit(envelope, lineage, wall_seconds=0):
        if envelope['closed'] or envelope['breached']:
            raise ValueError('Spend authorization is closed or breached')
        check_deadline(envelope['deadline_utc'], wall_seconds)
        scope = envelope['lineages']
        if scope is not None and scope != ['*'] and lineage not in scope:
            raise ValueError('Spend authorization excludes this lineage')

    @staticmethod
    def _parameters(key, lane, lineage, amount, metadata):
        identifier(key, limit=160)
        lineage_scope(lineage)
        if lane not in LANES or money(amount) <= 0 or not isinstance(metadata, dict):
            raise ValueError('Invalid spend lane, amount or reservation metadata')
        return key, lane, lineage, dollars(money(amount)), canonical(metadata, sort_keys=True)

    @staticmethod
    def _row(db, key):
        return db.execute('SELECT * FROM reservation WHERE reservation_key = ?', (key,)).fetchone()

    def reserve(self, reservation_key, lane, lineage_key, amount, metadata, *, wall_seconds=0):
        return self.reserve_many([(reservation_key, lane, lineage_key, amount, metadata)],
                                 wall_seconds=wall_seconds)[0]

    def reserve_many(self, requests, *, wall_seconds=0):
        rows = [self._parameters(*request) for request in requests]
        if len({row[0] for row in rows}) != len(rows):
            raise ValueError('Reservation batch repeats a key')
        with self._transaction() as db:
            envelope = self._envelope(db)
            additions = []
            for row in rows:
                existing = self._row(db, row[0])
                if existing is None:
                    self._admit(envelope, row[2], wall_seconds)
                    additions.append(row)
                elif tuple(existing)[:5] != row:
                    raise ValueError(f'Conflicting spend reservation key {row[0]}')
            exposure = total([envelope['settled_usd'], envelope['pending_conservative_usd'],
                              envelope['envelope_finish_up_reserve_usd'], *(row[3] for row in additions)])
            if additions and exposure > money(envelope['authorized_envelope_usd']):
                raise ValueError('Spend reservations exceed the authorized envelope with finish-up reserve')
            db.executemany('INSERT INTO reservation (reservation_key, lane, lineage, amount, metadata, status)'
                           " VALUES (?, ?, ?, ?, ?, 'reserved')", additions)
            return [dict(self._row(db, row[0])) for row in rows]

    def verify(self, requests, *, deadline, wall_seconds=0, start=False):
        """Verify exact package slices and optionally consume their one-shot start in one transaction."""
        rows = [self._parameters(*request) for request in requests]
        with self._transaction() as db:
            envelope = self._envelope(db)
            if deadline != envelope['deadline_utc']:
                raise ValueError('Spend authorization deadline differs from its frozen reference')
            for row in rows:
                self._admit(envelope, row[2], wall_seconds)
                existing = self._row(db, row[0])
                if existing is None or tuple(existing)[:5] != row or existing['status'] != 'reserved':
                    raise ValueError(f'Spend reservation {row[0]} differs from the frozen package')
                if start and existing['started']:
                    raise ValueError(f'Spend reservation {row[0]} already started')
            if start:
                db.executemany('UPDATE reservation SET started = 1 WHERE reservation_key = ?', [(row[0],) for row in rows])

    def _settle(self, db, charges):
        envelope = self._envelope(db)
        for key, charge, proof in charges:
            row = self._row(db, key)
            if row is None or not row['started']:
                raise ValueError(f'Spend reservation {key} has no bound launch')
            amount = dollars(money(charge))
            if row['status'] == 'settled':
                if row['charge'] != amount or row['proof'] != proof:
                    raise ValueError(f'Conflicting close-out for spend reservation {key}')
                continue
            db.execute("UPDATE reservation SET status = 'settled', charge = ?, proof = ? WHERE reservation_key = ?",
                       (amount, proof, key))
        settled = self._envelope(db)['settled_usd']
        if not envelope['breached'] and money(settled) > money(envelope['authorized_envelope_usd']):
            detail = canonical(dict(settled_usd=settled, authorized_envelope_usd=envelope['authorized_envelope_usd'],
                                    reservation_keys=[key for key, _, _ in charges]))
            db.execute('UPDATE envelope SET breached = 1, breach_detail = ?', (detail,))

    def close(self):
        with self._transaction() as db:
            self._envelope(db)
            if db.execute("SELECT 1 FROM reservation WHERE status = 'reserved' LIMIT 1").fetchone():
                raise ValueError('Spend authorization has unsettled reservations')
            db.execute('UPDATE envelope SET closed = 1')

    def assert_settled(self, keys=None, *, lineage=None):
        if lineage is not None:
            lineage_scope(lineage)
        with self._transaction() as db:
            self._envelope(db)
            if keys is None:
                rows = db.execute('SELECT status FROM reservation' if lineage is None else
                                  'SELECT status FROM reservation WHERE lineage = ?',
                                  () if lineage is None else (lineage,))
            else:
                rows = [self._row(db, key) for key in keys]
                if any(row is None for row in rows):
                    raise ValueError('Attached spend authorization is missing a required reservation')
            if any(row['status'] == 'reserved' for row in rows):
                raise ValueError('Attached spend authorization has open or unsettled reservations')

    @staticmethod
    def _release_unstarted(db, row, *, kind, evidence):
        key = row['reservation_key']
        if row['started'] != 0 or db.execute(
                'SELECT 1 FROM proxy_session WHERE reservation_key = ? LIMIT 1', (key,)).fetchone():
            raise ValueError(f'Spend reservation {key} already started')
        if row['status'] == 'settled':
            recorded = strict_loads(row['proof'])
            if row['charge'] != '0' or (recorded.get('kind'), recorded.get('evidence')) != (kind, evidence):
                raise ValueError(f'Conflicting release for spend reservation {key}')
            return
        proof = canonical(dict(kind=kind, evidence=evidence, released_wall=time.time()), sort_keys=True)
        db.execute("UPDATE reservation SET status = 'settled', charge = '0', proof = ? WHERE reservation_key = ?",
                   (proof, key))

    def _release_package_unstarted(self, directory, profile, lineage, *, manifest_sha256, lanes=KEY_FIELDS,
                                   allow_missing=False):
        """Called after the lineage disposition has checked package custody under paired locks."""
        ref = profile['spend_authorization']
        validate_ref(ref)
        with self._transaction() as db:
            envelope = self._envelope(db)
            if (ref['authorization_id'] != self.authorization_id or ref['deadline_utc'] != envelope['deadline_utc']):
                raise ValueError('Release differs from the frozen authorization')
            rows = [(field, self._row(db, ref[field])) for field in lanes if ref[field] is not None]
            if allow_missing and all(row is None for _, row in rows):
                return  # A prepared claim can survive a crash before the batch commits.
            for field, row in rows:
                if row is None or row['lineage'] != lineage or row['lane'] != field.split('_', 1)[0]:
                    raise ValueError('Release names a missing or foreign reservation')
                metadata = strict_loads(row['metadata'])
                if (metadata.get('directory'), metadata.get('session')) != (str(directory), profile['session']):
                    raise ValueError('Release differs from the bound package')
                self._release_unstarted(db, row, kind='abandoned-unstarted', evidence=manifest_sha256)

    def settle_player(self, directory: Path):
        receipt, receipt_hash = read_proof(directory / 'receipt.json')
        ref = receipt.get('spend_authorization')
        validate_ref(ref)
        ended = receipt.get('ended_wall')
        if (receipt.get('schema') != 'campaign-receipt/8' or ref['authorization_id'] != self.authorization_id
                or type(ended) not in (int, float) or not 0 < ended < math.inf
                or receipt.get('deciding_hosts_quiescent') is not True):
            raise ValueError('Mismatched player close-out proof')
        accounting = receipt['accounting']
        if accounting.get('spend_complete') is not True:
            raise ValueError('Incomplete player spend proof; reservations remain pending')
        bound = money(accounting['unpriced_request_usd'])
        driver_path = directory / 'driver.json'
        if receipt.get('driver') is None:
            if (os.path.lexists(driver_path) or accounting.get('reported_usd') != '0'
                    or any(type(accounting.get(field)) is not int or accounting[field] != 0
                           for field in ('observed_attempts', 'unpriced_requests'))):
                raise ValueError('Incomplete zero-actor spend proof; reservations remain pending')
            charge = reflection = Decimal(0)
            proof = receipt_hash
        else:
            driver, driver_hash = read_proof(driver_path)
            if (driver.get('schema') != 'player-driver/8' or receipt['driver'] != driver
                    or driver.get('spend_authorization') != ref or driver.get('lineage_head') != receipt.get('lineage_head')):
                raise ValueError('Mismatched player close-out proof')
            if driver.get('spend_complete') is not True:
                raise ValueError('Incomplete player spend proof; reservations remain pending')
            reported, reflected = money(accounting['reported_usd']), money(driver['reflection_reported_usd'])
            attempts, reflection_attempts = accounting['unpriced_requests'], driver['reflection_unpriced_requests']
            if (reported != money(driver['reported_usd']) or attempts != driver['unpriced_requests']
                    or type(attempts) is not int or type(reflection_attempts) is not int
                    or not 0 <= reflection_attempts <= attempts or reflected > reported):
                raise ValueError('Inconsistent player and reflection spend proof')
            reflection = EXACT.add(reflected, EXACT.multiply(bound, Decimal(reflection_attempts)))
            charge = EXACT.add(reported, EXACT.multiply(bound, Decimal(attempts)))
            proof = receipt_hash + ':' + driver_hash
        keys = [ref[key] for key in KEY_FIELDS[:2]]
        if keys[1] is None and reflection:
            raise ValueError('A disabled reflection lane reported spend')
        with self._transaction() as db:
            self._envelope(db)
            rows = []
            for key, lane in zip(keys, ('player', 'reflection')):
                if key is None:
                    continue
                row = self._row(db, key)
                if row is None or row['lane'] != lane:
                    raise ValueError('Player close-out names a missing or foreign lane')
                metadata = strict_loads(row['metadata'])
                if (metadata.get('directory') != str(directory) or metadata.get('session') != receipt.get('session')
                        or money(metadata.get('unpriced_request_usd')) != bound
                        or money(metadata.get('spend_limit_usd')) != money(accounting['spend_limit_usd'])
                        or metadata.get('spend_authorization') != ref):
                    raise ValueError('Player close-out differs from the bound reservation')
                rows.append(row)
            if receipt.get('driver') is None:
                starts = {row['started'] for row in rows}
                if starts == {0}:
                    for row in rows:
                        self._release_unstarted(db, row, kind='zero-actor-unstarted', evidence=receipt_hash)
                    return
                if starts != {1}:
                    raise ValueError('Zero-actor close-out requires matching reservation starts')
            charges = [(keys[0], EXACT.subtract(charge, reflection), proof)]
            if keys[1] is not None:
                charges.append((keys[1], reflection, proof))
            self._settle(db, charges)

    def start_proxy(self, key, path: Path, cap, *, wall_seconds=0):
        """Register one proxy before dispatch against a started curator reservation."""
        amount = money(cap)
        if path != path.resolve() or amount <= 0:
            raise ValueError('Invalid bounded proxy path or cap')
        with self._transaction() as db:
            envelope = self._envelope(db)
            row = self._row(db, key)
            if row is None or row['lane'] not in ('curator', 'sleep') or not row['started'] or row['status'] != 'reserved':
                raise ValueError('Proxy requires a started, reserved curator or Sleep slice')
            self._admit(envelope, row['lineage'], wall_seconds)
            metadata = strict_loads(row['metadata'])
            if not path.is_relative_to(Path(metadata['proxy_root'])):
                raise ValueError('Proxy close-out path is outside its bound reservation')
            if row['lane'] == 'curator' and os.path.lexists(Path(metadata['proxy_root']).parent / 'spend-close.json'):
                raise ValueError('The curator spend slice has already closed')
            prior = db.execute('SELECT cap, charge FROM proxy_session WHERE reservation_key = ?', (key,)).fetchall()
            if total([amount, *(item['charge'] if item['charge'] is not None else item['cap'] for item in prior)]) > money(row['amount']):
                raise ValueError('Proxy cap exceeds remaining curator or Sleep reservation')
            db.execute('INSERT INTO proxy_session (reservation_key, path, cap) VALUES (?, ?, ?)',
                       (key, str(path), dollars(amount)))

    def _proxy_proof(self, session):
        path = Path(session['path'])
        start, _ = read_proof(path / 'proxy-start.json')
        proof, digest = read_proof(path / 'proxy-close.json')
        fields = {'schema', 'settled', 'unsettled_requests', 'pending_reserved_usd',
                  'spent_snapshot_usd', 'revoked', 'breaches', 'receipt_error'}
        if (set(start) != {'cap_usd'} or proxy_money(start['cap_usd']) != money(session['cap']) or set(proof) != fields
                or proof['schema'] != 'curator-proxy-close/1' or proof['settled'] is not True
                or type(proof['unsettled_requests']) is not int or proof['unsettled_requests'] != 0
                or proxy_money(proof['pending_reserved_usd']) != 0 or proof['receipt_error'] is not None
                or type(proof['revoked']) is not bool or type(proof['breaches']) is not int or proof['breaches'] < 0):
            raise ValueError(f'{path}: incomplete or mismatched proxy close-out; reservation remains pending')
        for artifact in (path / 'proxy-start.json', path / 'proxy-close.json', path, path.parent, path.parent.parent):
            descriptor = os.open(artifact, os.O_RDONLY | os.O_NOFOLLOW)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        return dollars(proxy_money(proof['spent_snapshot_usd'])), digest

    def record_proxy_close(self, key, path: Path):
        with self._transaction() as db:
            self._envelope(db)
            session = db.execute('SELECT * FROM proxy_session WHERE reservation_key = ? AND path = ?',
                                 (key, str(path))).fetchone()
            if session is None:
                raise ValueError('Unknown proxy session')
            charge, proof = self._proxy_proof(session)
            if session['proof'] is not None and (charge, proof) != (session['charge'], session['proof']):
                raise ValueError('Conflicting proxy close-out')
            db.execute('UPDATE proxy_session SET charge = ?, proof = ? WHERE reservation_key = ? AND path = ?',
                       (charge, proof, key, str(path)))

    def _release_curator_without_runner(self, db, row, metadata):
        directory = Path(metadata['directory'])
        runner = Path(metadata['proxy_root']).parent
        if any(os.path.lexists(path) for path in (directory / 'watch-start.json', runner)):
            raise ValueError('Curator reservation requires runner close-out proof')
        receipt, digest = read_proof(directory / 'receipt.json')
        ref = receipt.get('spend_authorization')
        validate_ref(ref)
        if (receipt.get('driver') is not None or os.path.lexists(directory / 'driver.json')
                or receipt.get('session') != metadata['session'] or ref['authorization_id'] != self.authorization_id
                or ref['curator_reservation_key'] != row['reservation_key']):
            raise ValueError('Mismatched zero-actor curator close-out')
        player = self._row(db, ref['player_reservation_key'])
        if (player is None or player['lane'] != 'player' or player['lineage'] != row['lineage']
                or player['status'] != 'settled' or player['charge'] != '0'):
            raise ValueError('Reconcile the zero-actor player receipt before releasing the curator reservation')
        # The player settlement already verified the receipt and its package binding.
        proof = player['proof']
        if not player['started']:
            recorded = strict_loads(proof)
            proof = recorded.get('evidence') if recorded.get('kind') == 'zero-actor-unstarted' else None
        if proof != digest:
            raise ValueError('Curator close-out differs from the settled zero-actor player receipt')
        manifest, manifest_hash = read_proof(directory / 'manifest.json')
        if manifest.get('session') != metadata['session'] or manifest.get('spend_authorization') != ref:
            raise ValueError('Curator close-out differs from the frozen package')
        self._envelope(db)
        self._release_unstarted(db, row, kind='abandoned-unstarted', evidence=manifest_hash)

    def settle(self, key):
        """Reconcile a curator or Sleep reservation from its close-out evidence."""
        with self._transaction() as db:
            row = self._row(db, key)
            if row is None or row['lane'] not in ('curator', 'sleep'):
                raise ValueError('Expected a curator or Sleep reservation')
            sessions = db.execute('SELECT * FROM proxy_session WHERE reservation_key = ? ORDER BY path', (key,)).fetchall()
            runner_digest = None
            if row['lane'] == 'curator':
                metadata = strict_loads(row['metadata'])
                close_path = Path(metadata['proxy_root']).parent / 'spend-close.json'
                if not row['started'] and not os.path.lexists(close_path):
                    self._release_curator_without_runner(db, row, metadata)
                    return
                finish, runner_digest = read_proof(close_path)
                if finish != dict(schema='curator-spend-close/1', reservation_key=key, session=metadata['session']):
                    raise ValueError('Mismatched curator admission close-out')
                if not row['started']:
                    self._envelope(db)
                    self._release_unstarted(db, row, kind='abandoned-unstarted', evidence=runner_digest)
                    return
            elif not sessions:
                if row['lane'] == 'sleep' and not row['started']:
                    proxy_root = Path(strict_loads(row['metadata'])['proxy_root'])
                    if not _has_proxy_artifacts(proxy_root):
                        evidence = hashlib.sha256(canonical({field: row[field] for field in (
                            'reservation_key', 'lane', 'lineage')}, sort_keys=True).encode()).hexdigest()
                        self._envelope(db)
                        self._release_unstarted(db, row, kind='abandoned-unstarted', evidence=evidence)
                        return
                raise ValueError('No proxy close-out proof; reservation remains pending')
            if row['lane'] == 'sleep' and any(not os.path.lexists(Path(session['path']) / 'proxy-close.json')
                                              for session in sessions):
                raise ValueError('No proxy close-out proof; reservation remains pending')
            proofs = [self._proxy_proof(session) for session in sessions]
            for session, (charge, proof) in zip(sessions, proofs):
                if session['proof'] is not None and (charge, proof) != (session['charge'], session['proof']):
                    raise ValueError('Conflicting proxy close-out')
            amount = total(charge for charge, _ in proofs)
            digest = hashlib.sha256(canonical([runner_digest, *(proof for _, proof in proofs)]).encode()).hexdigest()
            self._settle(db, [(key, amount, digest)])


def player_requests(directory, profile, route, lineage):
    ref = profile['spend_authorization']
    validate_ref(ref)
    limit = money(profile['spend_limit_usd'])
    ending = money(profile['ending_reserve']['usd'])
    bound = money(route['unpriced_request_usd'])
    reflection = money(profile['reflection']['spend_cap_usd']) if profile['reflection'] else Decimal(0)
    if profile['reflection'] and reflection < bound:
        raise ValueError('Reflection spend slice must cover its own request bound')
    if ending <= 0 or bound <= 0 or total((ending, bound, reflection)) > limit:
        raise ValueError('Player and reflection spend slices do not preserve the ending reserve')
    if bool(reflection) != (ref['reflection_reservation_key'] is not None):
        raise ValueError('Spend reflection reservation does not match the package sub-cap')
    metadata = dict(directory=str(directory), session=profile['session'], spend_limit_usd=dollars(limit),
                    unpriced_request_usd=dollars(bound), ending_reserve_usd=dollars(ending),
                    reflection_cap_usd=dollars(reflection), spend_authorization=ref)
    rows = [(ref['player_reservation_key'], 'player', lineage, EXACT.subtract(limit, reflection), metadata)]
    if reflection:
        rows.append((ref['reflection_reservation_key'], 'reflection', lineage, reflection, metadata))
    return rows


def curator_request(directory, runner_dir, profile, config, lineage):
    key = profile['spend_authorization']['curator_reservation_key']
    if key is None:
        raise ValueError('Package has no frozen curator spend reservation')
    return (key, 'curator', lineage, config['cap'],
            dict(directory=str(directory), session=profile['session'], proxy_root=str(runner_dir / 'sessions')))


def package_ref(ledger, session, *, reflection, curator):
    return dict(schema=REF_SCHEMA, authorization_id=ledger.authorization_id,
                deadline_utc=ledger.status()['deadline_utc'], player_reservation_key=f'{session}-player',
                reflection_reservation_key=f'{session}-reflection' if reflection else None,
                curator_reservation_key=f'{session}-curator' if curator else None)


def reserve_package(directory: Path, authorization_id: str, *, curator_config: Path | None = None,
                    root: Path | None = None) -> dict:
    """Bind and reserve the exact slices for a fresh first admission."""
    from tools import campaign_package, campaign_resume, lineage_head
    from tools.curator_host import live_runner

    root = campaign_package.ROOT if root is None else root.resolve()
    runtime = root / '.runtime'
    directory = campaign_resume._project_path(directory, root / campaign_resume.SESSIONS)
    manifest = directory / 'manifest.json'
    observed, digest = read_proof(manifest)
    labels = observed['labels']
    key = lineage_head.lineage_key(labels['world'], labels['lineage'])
    with lineage_head.Lineage(runtime, key).paired():
        if any(os.path.lexists(directory / name) for name in (
                'started.json', 'session.sqlite3', 'native-process.json', 'watch-start.json',
                'watch-terminal.json', 'receipt.json', 'driver.json', campaign_package.RUNNER_DIRECTORY)):
            raise ValueError('Spend reservations require an unstarted package')
        profile, route, _ = campaign_package.preflight(directory)
        if read_proof(manifest)[1] != digest or profile != observed:
            raise ValueError('Package changed before reservation')
        if labels['admission'] != 1 or profile['lineage_head'] is not None:
            raise ValueError('reserve-package requires an admission-1 package')
        ledger = Ledger(runtime, authorization_id)
        ref = profile['spend_authorization']
        if ref is None:
            ref = package_ref(ledger, profile['session'], reflection=profile['reflection'], curator=curator_config is not None)
        if (ref['authorization_id'] != authorization_id
                or (ref['curator_reservation_key'] is not None) != (curator_config is not None)):
            raise ValueError('Requested authorization or curator lane differs from the frozen reference')
        deadline = ledger.status()['deadline_utc']
        if ref['deadline_utc'] != deadline:
            raise ValueError('Spend authorization deadline differs from its frozen reference')
        check_deadline(deadline, profile['wall_seconds'])
        profile = dict(profile, spend_authorization=ref)
        frozen = directory / 'curator-runner-config.json'
        frozen_data = None
        rows = player_requests(directory, profile, route, key)
        if curator_config is not None:
            data = campaign_resume._bytes(curator_config)
            config = live_runner.read_config(curator_config, runtime)
            if data != campaign_resume._bytes(curator_config):
                raise ValueError('Curator configuration changed before reservation')
            pin = hashlib.sha256(data).hexdigest()
            initial = profile['initial_files']
            if initial.get(str(frozen), pin) != pin or len(initial.keys() | {str(frozen)}) > 16:
                raise ValueError('Curator configuration differs from the package or exceeds its initial-file limit')
            if os.path.lexists(frozen):
                if campaign_resume._bytes(frozen) != data:
                    raise ValueError('Curator configuration differs from the existing frozen file')
            else:
                frozen_data = data
            profile['initial_files'] = {**initial, str(frozen): pin}
            rows.append(curator_request(directory, directory / campaign_package.RUNNER_DIRECTORY, profile, config, key))
        campaign_package.lease_bounds(profile)
        if (str(frozen) in profile['initial_files']) != (ref['curator_reservation_key'] is not None):
            raise ValueError('Curator reservation must match the frozen runner configuration')
        if frozen_data is not None:
            campaign_resume.atomic_sidecar(frozen, frozen_data, durable=True)
        if profile != observed:
            # Publish the binding first. A crash leaves a package that requires the
            # same reservation on retry and fails launch while any slice is missing.
            campaign_resume.atomic_sidecar(manifest, profile, replace=True, durable=True)
        reserved = ledger.reserve_many(rows, wall_seconds=profile['wall_seconds'])
        if any(row['started'] or row['status'] != 'reserved' for row in reserved):
            raise ValueError('Spend reservations require an unstarted package')
        ledger.verify(rows, deadline=deadline, wall_seconds=profile['wall_seconds'])
        return ref


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-root', type=Path, default=Path(__file__).resolve().parents[1] / '.runtime')
    commands = parser.add_subparsers(dest='command', required=True)
    package = commands.add_parser('reserve-package')
    package.add_argument('--package', required=True, type=Path)
    package.add_argument('--authorization-id', required=True)
    package.add_argument('--curator-config', type=Path)
    for command in ('create', 'status', 'reconcile', 'close'):
        sub = commands.add_parser(command)
        sub.add_argument('authorization_id')
        if command == 'create':
            sub.add_argument('--authorized-envelope-usd', required=True)
            sub.add_argument('--envelope-finish-up-reserve-usd', default='0')
            sub.add_argument('--deadline-utc', required=True)
            sub.add_argument('--lineage', action='append')
        if command == 'reconcile':
            proof = sub.add_mutually_exclusive_group(required=True)
            proof.add_argument('--run', type=Path)
            proof.add_argument('--reservation-key')
    args = parser.parse_args(argv)
    try:
        if args.command == 'create':
            ledger = Ledger.create(args.runtime_root, args.authorization_id, args.authorized_envelope_usd,
                                   args.envelope_finish_up_reserve_usd, args.deadline_utc, args.lineage)
        else:
            ledger = Ledger(args.runtime_root, args.authorization_id)
            if args.command == 'reserve-package':
                if args.runtime_root.resolve().name != '.runtime':
                    raise ValueError('reserve-package uses the package checkout’s .runtime directory')
                reserve_package(args.package, args.authorization_id, curator_config=args.curator_config,
                                root=args.runtime_root.resolve().parent)
            elif args.command == 'close':
                ledger.close()
            elif args.command == 'reconcile':
                if args.run is not None:
                    ledger.settle_player(args.run.resolve(strict=True))
                else:
                    ledger.settle(args.reservation_key)
        print(json.dumps(ledger.status(), sort_keys=True))
    except (OSError, ValueError, sqlite3.Error, KeyError, TypeError, ArithmeticError, subprocess.SubprocessError) as exc:
        parser.exit(1, f'spend_authorization: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
