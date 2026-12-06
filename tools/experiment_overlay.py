"""Frozen experiment policy over read-only observation or evaluation evidence."""
from __future__ import annotations

from decimal import Context, Decimal, ROUND_FLOOR
import fcntl
import hashlib
from pathlib import Path
import re

from harness.computer.protocol import ControlError, closed, decode_json, integer, read_json
from harness.evaluation.core.sources import MANIFEST_SCHEMA
from harness.finish_up import CAUSE_EXPERIMENT_POLICY, request_finish_up
from harness.watch_terminal import PAUSE_REQUESTED_FILE, RECEIPT_FILE, WATCH_TERMINAL_FILE, read_watch_start
from tools.campaign_resume import SESSIONS, _project_path, atomic_sidecar
from tools.campaign_package import read_lineage_config
from tools.run_ledger import validator as ledger_validator

SCHEMA = 'experiment-overlay/2'
PROGRESS_SCHEMA = 'experiment-overlay-progress/1'
PROGRESS = 'experiment-overlay-progress.json'
IDENTIFIER = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}')
DECIMAL = re.compile(r'(0|[1-9][0-9]{0,11})(\.[0-9]{1,18})?')
SHA256 = re.compile(r'[a-f0-9]{64}')
ARITHMETIC = Context(prec=80, rounding=ROUND_FLOOR)


def _name(value) -> None:
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ControlError('Expected a bounded experiment identifier')


def _number(value) -> Decimal:
    if not isinstance(value, str) or not DECIMAL.fullmatch(value):
        raise ControlError('Expected a bounded plain decimal in the experiment policy or evidence')
    return Decimal(value)


def validate_binding(overlay: dict, manifest: dict, units: Path, config: dict) -> None:
    """Validate the frozen study labels, private draw linkage and optional stop rule."""
    closed(overlay, {'schema', 'plan_id', 'arm', 'start', 'scenario', 'lineage_key', 'live_knowledge_updates', 'withholding', 'stop'})
    if overlay['schema'] != SCHEMA:
        raise ControlError(f'Expected {SCHEMA}')
    _name(overlay['plan_id'])
    for field in ('arm', 'scenario'):
        if not isinstance(overlay[field], str) or not re.fullmatch(r'[ -~]{1,80}', overlay[field]):
            raise ControlError(f'Invalid frozen experiment {field} label')
    ledger = ledger_validator()
    start = overlay['start']
    if not isinstance(start, str) or not ledger.evolve(schema=ledger.schema['properties']['start']).is_valid(start):
        raise ControlError('Invalid frozen experiment start code')
    if overlay['lineage_key'] != manifest['lineage']['key'] or overlay['lineage_key'] != config['lineage_key']:
        raise ControlError('Experiment lineage differs from the frozen lineage')
    if overlay['live_knowledge_updates'] is not config['live_knowledge_updates']:
        raise ControlError('Experiment knowledge update policy differs from the frozen lineage')
    draw = overlay['withholding']
    private = read_json(units, 16 * 1024 * 1024)
    if not isinstance(private, dict):
        raise ControlError('Invalid private unit record')
    has_draw = private.get('schema') == 'knowledge-units/2' or 'draw_sha256' in private
    if draw is None and has_draw:
        raise ControlError('Study draw requires an experiment binding')
    if draw is not None:
        if config['live_knowledge_updates']:
            raise ControlError('live_knowledge_updates cannot be combined with withholding')
        if (not isinstance(draw, str) or not SHA256.fullmatch(draw)
                or not has_draw or private.get('draw_sha256') != draw):
            raise ControlError('Withholding draw differs from the frozen unit record')
    rule = overlay['stop']
    if rule is None:
        return
    if not isinstance(rule, dict):
        raise ControlError('Expected a closed experiment stop rule')
    if rule.get('kind') == 'scorecard-completion':
        closed(rule, {'kind', 'source', 'checks'})
        checks = rule['checks']
        if not isinstance(checks, list) or not 1 <= len(checks) <= 100:
            raise ControlError('Expected one to 100 scorecard checks')
        for check in checks:
            _name(check)
        if len(set(checks)) != len(checks):
            raise ControlError('Scorecard checks must be distinct')
    elif rule.get('kind') == 'sequential-e-value':
        closed(rule, {'kind', 'source', 'null_mean', 'bet', 'boundary'})
        mean, bet, boundary = map(_number, (rule['null_mean'], rule['bet'], rule['boundary']))
        if not 0 < mean < 1 or not 0 < bet or ARITHMETIC.multiply(bet, mean) > 1 or boundary <= 1:
            raise ControlError('Invalid e-value null mean, bet or boundary')
    else:
        raise ControlError('Unknown experiment stop rule')
    _name(rule['source'])


def evaluate(run: Path, observations, *, root: Path) -> dict:
    """Advance a consecutive evidence cursor and request orderly stop on the first crossing.

    The source supplies predeclared observations as `cursor, source, value` records.
    For sequential stopping the null is a conditional mean at most `null_mean`
    for the frozen bounded observation stream. The fixed predictable bet uses
    factors `1 + bet * (value - null_mean)`. Flooring the product is conservative.
    A scorecard observation supplies a closed mapping of checks to booleans.
    """
    run = _project_path(run, root/SESSIONS)
    with (run/'manifest.json').open('rb') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        raw = stream.read(1048577)
        manifest = decode_json(raw, 1048576)
        if not isinstance(manifest, dict) or manifest.get('schema') != MANIFEST_SCHEMA:
            raise ControlError('The experiment requires a current campaign manifest')
        read_watch_start(run, expected_session=manifest['session'],
                         expected_manifest_sha256=hashlib.sha256(raw).hexdigest(),
                         expected_claim_id=manifest['lineage']['claim_id'])
        return _advance(run, manifest, observations, root=root)


def _advance(run: Path, manifest: dict, observations, *, root: Path) -> dict:
    if manifest.get('schema') != MANIFEST_SCHEMA or manifest.get('experiment_overlay') is None:
        raise ControlError('No frozen experiment overlay on this current admission')
    overlay = manifest['experiment_overlay']
    validate_binding(overlay, manifest, run/'private/units.json', read_lineage_config(manifest, root=root, verify_parent=False))
    rule = overlay['stop']
    if rule is None:
        raise ControlError('No prospective stop rule was frozen')
    name = rule['kind']
    session = manifest['session']
    path = run/PROGRESS
    binding = dict(schema=PROGRESS_SCHEMA, session=session, plan_id=overlay['plan_id'], rule=rule)
    state = dict(**binding, cursor=0, e_value='1', triggered_rule=None)
    if path.exists():
        state = read_json(path, 65536)
        closed(state, {*binding, 'cursor', 'e_value', 'triggered_rule'})
        if any(state[key] != value for key, value in binding.items()):
            raise ControlError('Experiment progress differs from its frozen rule or session')
    product = Decimal(state['e_value'])
    if state['triggered_rule'] is None:
        for item in observations:
            closed(item, {'cursor', 'source', 'value'})
            cursor = item['cursor']
            integer(cursor, 1, 2**53-1)
            if cursor <= state['cursor']:
                continue
            if cursor != state['cursor'] + 1 or item['source'] != rule['source']:
                raise ControlError('Experiment evidence is out of order or from another source')
            value = item['value']
            if name == 'scorecard-completion':
                closed(value, set(rule['checks']))
                if any(type(passed) is not bool for passed in value.values()):
                    raise ControlError('Scorecard observations must be boolean')
                triggered = all(value.values())
            else:
                sample = _number(value)
                if sample > 1:
                    raise ControlError('E-value observations must be in [0, 1]')
                centered = ARITHMETIC.subtract(sample, _number(rule['null_mean']))
                factor = ARITHMETIC.add(Decimal(1), ARITHMETIC.multiply(_number(rule['bet']), centered))
                product = ARITHMETIC.multiply(product, factor)
                triggered = product >= _number(rule['boundary'])
            state.update(cursor=cursor, e_value=str(product), triggered_rule=name if triggered else None)
            if triggered:
                break
        atomic_sidecar(path, state, replace=True)
    if state['triggered_rule'] is not None and not any(
            (run / name).exists() for name in (RECEIPT_FILE, WATCH_TERMINAL_FILE, PAUSE_REQUESTED_FILE)):
        request_finish_up(run, session, CAUSE_EXPERIMENT_POLICY,
                          reason=f'Experiment {overlay["plan_id"]} reached {name} at evidence {state["cursor"]}')
    return state
