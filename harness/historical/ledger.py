"""Validate the frozen development ledger and its paired headline snapshot."""
from pathlib import Path
from decimal import Context, Decimal, Inexact, InvalidOperation, localcontext

from jsonschema import Draft202012Validator

from harness.evaluation.core.records import EvaluationError, loads

DATA = Path(__file__).resolve().parents[2] / 'data' / 'evaluation'
LEDGER = DATA / 'runs-historical-v3.jsonl'
SNAPSHOT = DATA / 'run-metrics-historical-v1.jsonl'


def _rows(path: Path, contract: str) -> list[dict]:
    schema = Path(__file__).with_name(contract.replace('/', '-v') + '.schema.json')
    validator = Draft202012Validator(loads(schema.read_bytes(), str(schema)))
    rows = []
    for number, line in enumerate(path.read_bytes().splitlines(), 1):
        where = f'{path}:{number}'
        row = loads(line, where)
        if errors := sorted(validator.iter_errors(row), key=lambda e: e.json_path):
            raise EvaluationError(f'{where}: {errors[0].message}')
        rows.append(row)
    return rows


def read_ledger(path: Path = LEDGER) -> list[dict]:
    """Read the archive with the original accounting invariants."""
    rows = _rows(path, 'dev-run/3')
    sessions, runs = set(), set()
    for number, row in enumerate(rows, 1):
        where = f'{path}:{number}'
        session, run = row['session'], (row['study'], row['run'])
        if session in sessions or run in runs:
            raise EvaluationError(f'{where}: duplicate session or study run')
        sessions.add(session)
        runs.add(run)
        reported = row['provider_usd']
        count, bound = row['unpriced_attempts'], row['unpriced_attempt_usd']
        recall, recall_bound = row['unpriced_recall_attempts'], row['unpriced_recall_attempt_usd']
        spent = Decimal(row['spend_usd'])
        basis, upper = row['accounting_basis'], row['spend_upper_bound_usd']
        if basis == 'historical':
            parts = (reported, count, bound, recall, recall_bound)
            if all(part is not None for part in parts):
                with localcontext(Context(prec=4000, traps=[Inexact, InvalidOperation])):
                    expected = Decimal(reported) + count * Decimal(bound) + recall * Decimal(recall_bound)
                if expected != spent:
                    raise EvaluationError(f'{where}: inconsistent historical subtotal')
            elif any(part is not None for part in parts):
                raise EvaluationError(f'{where}: incomplete historical subtotal')
        elif (reported is None or count is None or recall is None or spent != Decimal(reported)
              or bound is not None or recall_bound is not None):
            raise EvaluationError(f'{where}: inconsistent provider subtotal')
        if (upper is not None) != (basis == 'incomplete-trace') or upper is not None and Decimal(upper) < spent:
            raise EvaluationError(f'{where}: invalid historical spend upper bound')
        if count is not None and count + recall > row['attempts']:
            raise EvaluationError(f'{where}: more unpriced attempts than attempts')
    return rows


def read_snapshot(path: Path = SNAPSHOT) -> list[dict]:
    return _rows(path, 'run-metrics/1')


def read_pair(ledger: Path = LEDGER, snapshots: tuple[Path, ...] = (SNAPSHOT,)) -> tuple[list[dict], list[dict]]:
    runs = read_ledger(ledger)
    metrics = [row for snapshot in snapshots for row in read_snapshot(snapshot)]
    keys = [(r['session'], r['core_version'], r['binding_id'], r['binding_version']) for r in metrics]
    if len(set(keys)) != len(keys):
        raise EvaluationError('historical metrics snapshot repeats an evaluation key')
    if {r['session'] for r in runs} != {key[0] for key in keys}:
        raise EvaluationError('historical ledger and metrics snapshot cover different sessions')
    return runs, metrics


TABLE_COLUMNS = ('Run', 'Arm', 'Start', 'End', 'Game h', 'Decisions', 'Setup', 'Routine pace', 'Long activities',
                 'Out of play', 'Longest stall', '$ / decision', 'Large rewrites')
#: Shown after 'Out of play' only when a selected row carries the split (core version 3 and later), so a table of
#: earlier rows keeps its columns.
SPLIT_COLUMNS = ('UI', 'Interruptions')



def render_table(rows: list[dict]) -> str:
    """The Markdown table of headline metrics, one row per run-metrics/1 row."""
    split = any('mode.ui_share' in row['metrics'] for row in rows)
    columns = (*TABLE_COLUMNS[:10], *SPLIT_COLUMNS, *TABLE_COLUMNS[10:]) if split else TABLE_COLUMNS
    lines = []
    for row in rows:
        value = row['metrics'].get
        inner = lambda item: item.get('value') if isinstance(item, dict) else item
        survival = value('survival.game_hours') or {}
        setup = (value('mode.out_of_play_share') or {}).get('setup_decisions') if isinstance(value('mode.out_of_play_share'), dict) else None
        long = value('pace.long_activities') or {}
        share = lambda item: '—' if item is None else f'{round(item * 100)}%'
        number = lambda item, digits: '—' if item is None else f'{item:.{digits}f}'
        splits = tuple(share(inner(value(name))) for name in ('mode.ui_share', 'mode.interruption_share')) if split else ()
        lines.append((row['run'], row['arm'], row['start'],
            survival.get('censor_reason', '—'), number(survival.get('hours'), 2), str(row['decisions']),
            '—' if setup is None else str(setup), number(value('pace.routine_seconds_per_decision'), 1),
            f"{long.get('count', 0)} · {(long.get('total_game_seconds') or 0) / 3600:.2f} h",
            share(inner(value('mode.out_of_play_share'))), *splits,
            '—' if value('stall.longest') is None else str(value('stall.longest')),
            number(inner(value('host.dollars_per_decision')), 4), share(value('host.large_rewrite_share'))))
    order = {'pilot': 0, 'pre-loop': 1, 'ceiling': 2, 'zoom-aid': 3, 'game-help-aid': 4, 'reflection-aid': 5}
    lines.sort(key=lambda line: (order.get(line[1], 9), str(line[0])))
    header = f'| {" | ".join(columns)} |\n| {" | ".join("---" if k < 4 else "---:" for k in range(len(columns)))} |'
    cell = lambda item: '—' if item is None or item == '' else str(item).replace('\\', '\\\\').replace('|', r'\|').replace('\r', ' ').replace('\n', ' ')
    return '\n'.join([header, *(f'| {" | ".join(cell(item) for item in line)} |' for line in lines)])
