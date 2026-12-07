#!/usr/bin/env python3
"""Read and record current development runs in data/evaluation/runs.jsonl."""
from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
from decimal import Context, Decimal, DivisionByZero, Inexact, InvalidOperation, Overflow, localcontext
import json
from pathlib import Path
import sqlite3
import sys
import time

from harness.money import format_usd, parse_usd
from harness.watch_terminal import RECEIPT_SCHEMA
from tools import spend_authorization

#: Dollar arithmetic never rounds: it runs in this context, which raises instead of dropping a digit.
EXACT = Context(prec=4000, traps=[Inexact, InvalidOperation, DivisionByZero, Overflow])
ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'data' / 'evaluation' / 'runs.jsonl'
SCHEMA = 'dev-run/4'


class LedgerError(ValueError):
    pass


def validator():
    try:
        from jsonschema import Draft202012Validator
    except ImportError as error:
        raise SystemExit('Development dependencies are missing; use .venv/bin/python (see docs/setup.md).') from error
    schema = json.loads((ROOT / 'schemas' / 'dev-run.schema.json').read_text())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def read_ledger(path: Path = LEDGER) -> list[dict]:
    """Every row, validated; an unversioned or invalid row, or a repeated (study, run), is an error."""
    check = validator()
    rows, seen, sessions = [], set(), set()
    for number, line in enumerate(path.read_text().splitlines(), 1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            raise LedgerError(f'{path.name}:{number}: not JSON ({error.msg})') from None
        if not isinstance(row, dict) or row.get('schema') != SCHEMA:
            raise LedgerError(f'{path.name}:{number}: unsupported row version {row.get("schema") if isinstance(row, dict) else None!r}')
        errors = sorted(check.iter_errors(row), key=lambda e: str(e.json_path))
        if errors:
            raise LedgerError(f'{path.name}:{number}: {errors[0].json_path}: {errors[0].message}')
        if (row['study'], row['run']) in seen:
            raise LedgerError(f'{path.name}:{number}: duplicate run {row["run"]} in study {row["study"]}')
        seen.add((row['study'], row['run']))
        try:
            validate_accounting(row)
        except LedgerError as error:
            raise LedgerError(f'{path.name}:{number}: {error}') from None
        if row['session'] in sessions:
            raise LedgerError(f'{path.name}:{number}: session {row["session"]} is already recorded')
        sessions.add(row['session'])
        rows.append(row)
    return rows


RECEIPT_SPEND_FIELDS = frozenset({'reported_usd', 'observed_attempts', 'unreported_attempts', 'complete'})


def _validate_receipt_spend(name: str, raw_spend: object) -> dict | None:
    """Validate receipt spend. Observed attempts include the driver's verified zero-dispatch refusals."""
    if raw_spend is None:
        return None
    if type(raw_spend) is not dict or set(raw_spend) != RECEIPT_SPEND_FIELDS:
        raise LedgerError(f'{name}: receipt spend must be a closed {RECEIPT_SCHEMA} spend object or null')
    parse_usd(raw_spend['reported_usd'], error=LedgerError)
    observed, unreported, complete = (
        raw_spend['observed_attempts'], raw_spend['unreported_attempts'], raw_spend['complete'],
    )
    if type(observed) is not int or observed < 0:
        raise LedgerError(f'{name}: receipt observed_attempts must be a non-negative integer')
    if type(unreported) is not int or not 0 <= unreported <= observed:
        raise LedgerError(f'{name}: receipt unreported_attempts must be an integer between 0 and observed_attempts')
    if type(complete) is not bool:
        raise LedgerError(f'{name}: receipt complete must be a boolean')
    return raw_spend


PRE_ACTOR_OUTCOMES = frozenset({'failed_pre_actor', 'cancelled_starting'})


def validate_accounting(row: dict) -> None:
    attempts = row['attempts']
    unreported = row['unreported_attempts']
    complete = row['spend_complete']
    reported, spent = row['provider_usd'], row['spend_usd']
    if attempts is not None and (type(attempts) is not int or attempts < 0):
        raise LedgerError('attempts must be a non-negative integer')
    if unreported is not None and (type(unreported) is not int or unreported < 0):
        raise LedgerError('unreported_attempts must be a non-negative integer')
    if complete is not None and type(complete) is not bool:
        raise LedgerError('spend_complete must be a boolean')
    if row['accounting_basis'] in ('terminal-only', 'unaccounted'):
        if any(value is not None for value in (attempts, unreported, complete, reported, spent)):
            raise LedgerError(f'{row["accounting_basis"]} row must carry null receipt accounting')
        return
    if attempts is None or unreported is None or complete is None or reported is None:
        raise LedgerError('receipt row requires attempts, unreported_attempts, spend_complete and provider_usd')
    if unreported > attempts:
        raise LedgerError('unreported_attempts cannot exceed attempts')
    reported_amount = parse_usd(reported, error=LedgerError)
    verified = complete and unreported == 0
    if verified:
        if spent is None:
            raise LedgerError('complete receipt accounting requires recorded spend_usd')
        if reported_amount != parse_usd(spent, error=LedgerError):
            raise LedgerError('complete receipt spend_usd must match provider_usd')
    elif spent is not None:
        raise LedgerError('incomplete receipt accounting must leave spend_usd null')


def _timestamp(value: object) -> datetime:
    if isinstance(value, str):
        date = datetime.fromisoformat(value)
        if date.tzinfo is not None:
            return date.astimezone(timezone.utc)
    elif type(value) in (int, float):
        return datetime.fromtimestamp(value, timezone.utc)
    raise LedgerError('terminal timestamp must carry a UTC offset')


def package_row(package: Path, *, study: int, label: str) -> dict:
    """Derive a ledger row from the validated terminal and its bound receipt."""
    from harness.evaluation.core.sources import EvaluationError, is_pre_store_terminal, read_manifest, read_terminal, run_name
    name = run_name(package)
    try:
        manifest = read_manifest(package)
        terminal, receipt = read_terminal(package, manifest)
    except EvaluationError as exc:
        raise LedgerError(str(exc)) from exc
    if terminal is None or (receipt is None and not is_pre_store_terminal(package, terminal)):
        raise LedgerError(f'{name}: a verified terminal and its receipt are required')
    ended = _timestamp(terminal['ended_at'])
    labels = manifest.get('labels') or {}
    overlay = manifest.get('experiment_overlay')
    arm = overlay.get('arm') if isinstance(overlay, dict) else None
    start = overlay.get('start') if isinstance(overlay, dict) else None
    if receipt is not None and 'spend' not in receipt:
        raise LedgerError(f'{name}: bound receipt is missing spend')
    spend = _validate_receipt_spend(name, receipt['spend'] if receipt is not None else None)
    reported = spend['reported_usd'] if spend is not None else None
    attempts = spend['observed_attempts'] if spend is not None else None
    unreported = spend['unreported_attempts'] if spend is not None else None
    complete = spend['complete'] if spend is not None else None
    verified = bool(complete and unreported == 0) if spend is not None else False
    if spend is not None:
        basis = 'receipt'
    elif terminal['outcome'] in PRE_ACTOR_OUTCOMES and (receipt is None or receipt.get('driver_ref') is None):
        basis = 'terminal-only'
    else:
        basis = 'unaccounted'
    elapsed = round((_timestamp(receipt['ended_at']) - _timestamp(receipt['started_at'])).total_seconds()) if receipt else None
    return dict(schema=SCHEMA, study=study, run=name, label=label, arm=arm, start=start,
        lineage=labels.get('lineage'), session=manifest['session'], source_commit=manifest['source_commit'],
        ended=ended.strftime('%Y-%m-%dT%H:%M:%SZ'),
        outcome=terminal['outcome'],
        attempts=attempts, unreported_attempts=unreported, spend_complete=complete, wall_seconds=elapsed,
        accounting_basis=basis, spend_usd=reported if verified else None, provider_usd=reported)


def record(arguments: argparse.Namespace) -> dict:
    from harness.evaluation.core.sources import run_name
    row = package_row(arguments.package, study=arguments.study, label=arguments.label or run_name(arguments.package))
    rows = read_ledger(arguments.ledger)
    if any((r['study'], r['run']) == (row['study'], row['run']) for r in rows):
        raise LedgerError(f'{row["run"]} is already recorded for study {row["study"]}')
    errors = list(validator().iter_errors(row))
    if errors:
        raise LedgerError(f'derived row is invalid: {errors[0].message}')
    validate_accounting(row)
    # One admission is one session (`read_ledger` refuses a repeat): the same package reached under another
    # name, such as a sealed `<bundle>/run` beside its original directory, must not become a second row.
    same = next((r for r in rows if r['session'] == row['session']), None)
    if same is not None:
        raise LedgerError(f'{row["run"]}: session {row["session"]} is already recorded as study {same["study"]} '
                          f'run {same["run"]}')
    with arguments.ledger.open('a') as stream:
        stream.write(json.dumps(row, sort_keys=True) + '\n')
    return row


def _incomplete(row: dict) -> bool:
    return row['accounting_basis'] == 'unaccounted' or (
        row['accounting_basis'] == 'receipt'
        and (not row['spend_complete'] or row['unreported_attempts'] > 0 or row['spend_usd'] is None))


def _conservative_totals(path: Path, rows: list[dict], envelope: Decimal, forecast: Decimal | None,
                         expected_reserve: Decimal | None,
                         min_finish_reserve: Decimal | None = None,
                         min_remaining_seconds: float | None = None) -> dict:
    # A read transaction sees committed WAL entries, including holds written since the last checkpoint.
    uri = path.resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db, localcontext(EXACT):
        db.row_factory = sqlite3.Row
        db.execute('BEGIN')
        if db.execute('PRAGMA user_version').fetchone()[0] != spend_authorization.USER_VERSION:
            raise LedgerError(f'Expected {spend_authorization.SCHEMA} spend ledger')
        envelopes = db.execute('SELECT * FROM envelopes LIMIT 2').fetchall()
        if len(envelopes) != 1 or envelopes[0]['schema'] != spend_authorization.SCHEMA:
            raise LedgerError(f'Expected one {spend_authorization.SCHEMA} envelope')
        authorization = envelopes[0]
        limit = parse_usd(authorization['limit_usd'], error=LedgerError)
        reserve = parse_usd(authorization['finish_reserve_usd'], error=LedgerError)
        settled = defaultdict(Decimal)
        player_settled = defaultdict(Decimal)
        exposure = defaultdict(Decimal)
        finish_by_session = defaultdict(Decimal)
        player_sessions = set()
        finish_spent = Decimal(0)
        active = False
        for hold in db.execute('SELECT session, lane, state, hold_usd, settled_usd, finish_up '
                               'FROM holds WHERE envelope_id = ?', (authorization['id'],)):
            session, lane, state = hold['session'], hold['lane'], hold['state']
            if lane == 'player':
                player_sessions.add(session)
            if state in spend_authorization.LIVE_STATES:
                active = True
            if state not in spend_authorization.SETTLED_STATES:
                continue
            amount = parse_usd(hold['settled_usd'], error=LedgerError)
            settled[session] += amount
            if lane == 'player':
                player_settled[session] += amount
            if hold['finish_up']:
                finish_spent += amount
                finish_by_session[session] += amount
            if state == 'missing_usage':
                exposure[session] += max(Decimal(0), parse_usd(hold['hold_usd'], error=LedgerError) - amount)
        # Count every lane and session in the authorization. Keep receipt spend as a floor.
        for row in rows:
            if row['provider_usd'] is not None:
                session = row['session']
                settled[session] += max(Decimal(0), Decimal(row['provider_usd']) - player_settled[session])
        conservative = [amount + exposure[session] for session, amount in settled.items()]
        total_exposure = sum(exposure.values(), Decimal(0))
        remaining_reserve = max(Decimal(0), reserve - finish_spent)
        largest_prior_finish = max(finish_by_session.values(), default=Decimal(0))
        remaining_seconds = max(0.0, float(authorization['expires_wall']) - time.time())
        reserve_ok = (min_finish_reserve is None
                      or remaining_reserve >= max(min_finish_reserve, largest_prior_finish))
        time_ok = (remaining_seconds > min_remaining_seconds
                   if min_remaining_seconds is not None else remaining_seconds > 0.0)
        largest = max(conservative, default=forecast or Decimal(0))
        headroom = envelope - sum(conservative, Decimal(0)) - 2 * largest - remaining_reserve
        verified = (envelope == limit and reserve <= limit
                    and (expected_reserve is None or expected_reserve == reserve)
                    and authorization['revoked'] == 0 and time_ok and reserve_ok
                    and not active and all(not _incomplete(row) or row['session'] in player_sessions for row in rows))
    return dict(conservative_exposure_usd=format_usd(total_exposure),
                conservative_headroom_usd=format(headroom, 'f') if verified else None,
                remaining_finish_reserve_usd=format_usd(remaining_reserve),
                largest_prior_finish_spend_usd=format_usd(largest_prior_finish),
                remaining_seconds=round(remaining_seconds, 3),
                admit=verified and headroom >= 0)


def totals(rows: list[dict], study: int, envelope: Decimal | None, forecast: Decimal | None = None, *,
           spend_ledger: Path | None = None, finish_reserve: Decimal | None = None,
           min_finish_reserve: Decimal | None = None, min_remaining_seconds: float | None = None) -> dict:
    """Provider subtotal and separately the amounts used to calculate study headroom."""
    if spend_ledger is not None and envelope is None:
        raise LedgerError('--spend-ledger requires --envelope')
    if finish_reserve is not None and spend_ledger is None:
        raise LedgerError('--finish-reserve requires --spend-ledger')
    if min_finish_reserve is not None and spend_ledger is None:
        raise LedgerError('--min-finish-reserve requires --spend-ledger')
    if min_remaining_seconds is not None:
        if spend_ledger is None:
            raise LedgerError('--min-remaining-seconds requires --spend-ledger')
        if not (min_remaining_seconds >= 0):
            raise LedgerError('--min-remaining-seconds must be non-negative')
    chosen = [r for r in rows if r['study'] == study]
    amounts = [Decimal(r['spend_usd']) for r in chosen if r['spend_usd'] is not None]
    reported = [Decimal(r['provider_usd']) for r in chosen if r['provider_usd'] is not None]
    incomplete = sum(map(_incomplete, chosen))
    with localcontext(EXACT):
        admission_total = sum(amounts, Decimal(0))
        provider_subtotal = sum(reported, Decimal(0))
    largest = max(amounts, default=forecast or Decimal(0))
    result = dict(study=study, admissions=len(chosen), attempts=sum(r['attempts'] or 0 for r in chosen),
                  unreported_attempts=sum(r['unreported_attempts'] or 0 for r in chosen),
                  wall_seconds=sum(r['wall_seconds'] or 0 for r in chosen), provider_usd=format_usd(provider_subtotal),
                  admissions_without_provider_subtotal=len(chosen)-len(reported),
                  incomplete_admissions=incomplete, accounting_complete=incomplete == 0,
                  spend_usd=format_usd(admission_total), largest_run_usd=format_usd(largest))
    if envelope is not None:
        if incomplete > 0:
            result.update(envelope_usd=str(envelope), headroom_usd=None, admit=False)
        else:
            with localcontext(EXACT):
                headroom = envelope - admission_total - 2 * largest
            result.update(envelope_usd=str(envelope), headroom_usd=str(headroom), admit=headroom >= 0)
        if spend_ledger is not None:
            result.update(_conservative_totals(
                spend_ledger, chosen, envelope, forecast, finish_reserve,
                min_finish_reserve=min_finish_reserve, min_remaining_seconds=min_remaining_seconds))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--ledger', type=Path, default=LEDGER)
    commands = parser.add_subparsers(dest='command', required=True)
    add = commands.add_parser('record', help='append one finished admission')
    add.add_argument('package', type=Path)
    add.add_argument('--study', type=int, required=True)
    add.add_argument('--label', help="the run's short name in its study's dated record (default: the run name: the package directory name, or its bundle name for a sealed <bundle>/run)")
    total = commands.add_parser('totals', help="a study's provider subtotal and admission amounts, optionally against an envelope")
    total.add_argument('--study', type=int, required=True)
    total.add_argument('--envelope', help='decimal envelope in dollars')
    total.add_argument('--spend-ledger', type=Path, help='read-only spend authorization ledger for conservative admission')
    total.add_argument('--finish-reserve', help='expected finish-up reserve in the spend authorization ledger')
    total.add_argument('--min-finish-reserve', help='minimum remaining finish-up reserve in dollars (also checked against largest prior finish spend)')
    total.add_argument('--min-remaining-seconds', type=float, help='minimum remaining seconds before envelope expiry')
    total.add_argument('--forecast-largest', help='decimal largest admission assumed before the first one completes')
    commands.add_parser('check', help='validate every row')
    arguments = parser.parse_args(argv)
    try:
        if arguments.command == 'record':
            print(json.dumps(record(arguments), sort_keys=True))
        elif arguments.command == 'totals':
            envelope = parse_usd(arguments.envelope, error=LedgerError) if arguments.envelope else None
            forecast = (parse_usd(arguments.forecast_largest, error=LedgerError)
                        if arguments.forecast_largest else None)
            reserve = (parse_usd(arguments.finish_reserve, error=LedgerError)
                       if arguments.finish_reserve is not None else None)
            min_reserve = (parse_usd(arguments.min_finish_reserve, error=LedgerError)
                           if arguments.min_finish_reserve is not None else None)
            result = totals(read_ledger(arguments.ledger), arguments.study, envelope, forecast,
                            spend_ledger=arguments.spend_ledger, finish_reserve=reserve,
                            min_finish_reserve=min_reserve, min_remaining_seconds=arguments.min_remaining_seconds)
            print(json.dumps(result, sort_keys=True))
        else:
            print(f'Run ledger: {len(read_ledger(arguments.ledger))} rows valid.')
        return 0
    except (LedgerError, OSError, KeyError, TypeError, ArithmeticError, sqlite3.Error) as error:
        print(f'Run ledger: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
