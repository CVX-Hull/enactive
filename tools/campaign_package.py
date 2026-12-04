"""Read one frozen current campaign package; never inspect unrelated history."""
from __future__ import annotations

import argparse
from decimal import ROUND_DOWN,Context,Decimal,DivisionByZero,Inexact,InvalidOperation,Overflow
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

from tools.player_working_state import empty_working_state
from tools.source_index import read_board

from harness.computer.protocol import MAX_FRAME_BYTES, ControlError, closed, decode_json, integer, read_json
from harness.evaluation.core.sources import DRIVER_SCHEMA, HOST_SCHEMA, MANIFEST_SCHEMA
from harness.jsonio import file_sha256, strict_loads
from harness.prepared_app import game_lock_path
from harness.trace.projection import valid_context
from tools.configure_player_tools import ROOT,configuration
from tools.run_ledger import validator as ledger_validator

FILES={'route.json','mcp-template.json','context.txt','prompt.txt','target.json','delivered-knowledge.json','source-index.json','working-state.json'}
FIELDS={'schema','session','source_commit','files','initial_files','native','library','shared_lock','player_store',
        'host','effort','port','wall_seconds','max_actors','limits','ending_reserve','recovery','curator_drain',
        'experiment_overlay','lineage_head','spend_authorization',
        'spend_limit_usd','labels','context','private_files','live_knowledge_updates','reflection'}
BRIDGE_REQUEST_CAPACITY = 65_536
CLOSEOUT_SECONDS = 30
#: The curator runner's own directory inside a run directory, and inside that the versions it leaves for
#: delivery to a running actor when the package sets `live_knowledge_updates`.
RUNNER_DIRECTORY='curator-runner'
DELIVERED_DIRECTORY='delivered'
LABEL_FIELDS={'arm','start','scenario','lineage','admission','world'}
PRINTABLE_ASCII=re.compile('[ -~]+')
#: A declared dollar amount (a package's limit and reserve, a route's limit and bound): plain decimal text, never a
#: JSON number, with at most twelve whole and eighteen fractional digits. The player host accepts the same text
#: (tools/player_host/host.mjs, AMOUNT_TEXT).
USD_TEXT=re.compile(r'(0|[1-9][0-9]{0,11})(\.[0-9]{1,18})?')
#: A counted amount (a host trace's cost records and totals, and the driver and receipt figures summed from them):
#: the same plain text with no cap on digits, because the host writes the provider's own digits, which can be
#: longer than a declared amount may be.
COUNTED_USD_TEXT=re.compile(r'(0|[1-9][0-9]*)(\.[0-9]+)?')
#: Dollar arithmetic never rounds: it runs in this context, which raises instead of dropping a digit.
EXACT=Context(prec=4000,traps=[Inexact,InvalidOperation,DivisionByZero,Overflow])


def usd(value,name: str) -> Decimal:
    """A declared dollar amount: decimal text, so a number, an exponent, a sign or a non-finite word is refused."""
    if type(value) is not str or USD_TEXT.fullmatch(value) is None:
        raise ControlError(f'{name} must be a plain decimal string of dollars')
    return Decimal(value)


def counted_usd(value,name: str) -> Decimal:
    """A counted dollar amount from a host trace: plain decimal text of any length; nothing else is an amount."""
    if type(value) is not str or COUNTED_USD_TEXT.fullmatch(value) is None:
        raise ControlError(f'{name} must be a plain decimal string of dollars')
    return Decimal(value)


def usd_sum(amounts,start: Decimal=Decimal(0)) -> Decimal:
    """The exact sum of dollar amounts."""
    total=start
    for amount in amounts:total=EXACT.add(total,amount)
    return total


def declared_floor(amount: Decimal) -> Decimal:
    """The largest declarable amount not above `amount`: digits past the eighteenth fractional one are dropped,
    so a route never gives an actor more than the run has left."""
    return amount.quantize(Decimal('1E-18'),rounding=ROUND_DOWN,context=Context(prec=4000))


def usd_text(amount: Decimal) -> str:
    """The one written form of an amount: no exponent, no trailing zeros, `0` for zero. No digit is rounded away."""
    text=format(amount,'f')
    return (text.rstrip('0').rstrip('.') or '0') if '.' in text else text


def unpriced_request_usd(route: dict) -> Decimal:
    """Planning bound for a pending request: the whole context window at the route's most expensive
    input rate plus the output limit at the output rate, from the configured dollars per million tokens.
    The adapter validates these as per-category maximum rates on two-endpoint routes.
    The route file carries the bound to the host and the driver."""
    model=route['model'];costs=model['cost']
    rate=max(Decimal(str(costs[k])) for k in ('input','cacheRead','cacheWrite'))
    return (Decimal(model['contextWindow'])*rate+Decimal(model['maxTokens'])*Decimal(str(costs['output'])))/Decimal(10**6)


def labels(value) -> None:
    """Validate the closed operator-only analysis labels.

    The evaluator and spectator receive the labels. World also determines which
    facts the exporter selects for delivery.
    """
    closed(value,LABEL_FIELDS)
    for name,high in (('arm',40),('start',40),('scenario',80),('lineage',40),('world',40)):
        text=value[name]
        if text is None:continue
        if type(text) is not str or not 1<=len(text)<=high or PRINTABLE_ASCII.fullmatch(text) is None:
            raise ControlError('Operator label must be 1 to its bound of printable ASCII characters')
    ledger = ledger_validator()
    start_schema = ledger.schema['properties']['start']
    if value['start'] is not None and not ledger.evolve(schema=start_schema).is_valid(value['start']):
        raise ControlError('Operator start label must be a valid development run ledger start code')
    if value['admission'] is not None:integer(value['admission'],1,10000)
    if (value['lineage'] is None)!=(value['admission'] is None):
        raise ControlError('Lineage and admission position are both set or both null')
    if value['lineage'] is not None and value['world'] is None:
        raise ControlError('A lineage requires a world label')


def local_file(value: str) -> Path:
    path=Path(value)
    if not path.is_absolute() or path!=path.resolve() or not path.is_relative_to(ROOT) or path.is_symlink() or not path.is_file():
        raise ControlError('Frozen artifact must be a canonical project-local regular file')
    return path


def host_argv(host) -> list[str]:
    """Validate the closed `player-host/14` adapter selection and return its argv."""
    closed(host,{'argv'})
    argv=host['argv']
    if (type(argv) is not list or not 1<=len(argv)<=8
            or any(type(a) is not str or not a or len(a)>8192 for a in argv)):
        raise ControlError('Select explicit bounded player host argv')
    executable=Path(argv[0])
    if not executable.is_absolute() or not executable.is_file():
        raise ControlError('Player host argv[0] must be an absolute existing regular file')
    for entry in argv[1:]:local_file(entry)
    return argv


def preflight(directory: Path) -> tuple[dict,dict,dict]:
    profile, route, target, _ = _preflight(directory)
    return profile, route, target


def lease_bounds(profile: dict) -> None:
    closed(profile['limits'], {'max_inputs','max_requests','max_frames','max_bytes'})
    for value in profile['limits'].values():
        integer(value, 1, 2**40)
    limits = profile['limits']
    if limits['max_inputs'] + limits['max_requests'] + 1 > BRIDGE_REQUEST_CAPACITY:
        raise ControlError('Original input and request limits must leave a native Pause identity')
    for name, low, high in (('port', 1024, 65535), ('wall_seconds', 60, 86400), ('max_actors', 1, 999)):
        integer(profile[name], low, high)
    recovery = profile['recovery']
    closed(recovery, {'max_consecutive_recoveries','max_lease_recoveries','backoff_seconds'})
    for name, high in (('max_consecutive_recoveries', 5), ('max_lease_recoveries', 10), ('backoff_seconds', 300)):
        integer(recovery[name], 0, high)
    drain = profile['curator_drain']
    if drain is not None:
        closed(drain, {'max_seconds','closeout_reserve_seconds'})
        integer(drain['max_seconds'], 1, 1800)
        integer(drain['closeout_reserve_seconds'], 10, min(300, profile['wall_seconds'] - CLOSEOUT_SECONDS - 1))
    from tools import lineage_head, spend_authorization

    parent, spend = profile['lineage_head'], profile['spend_authorization']
    labels = profile['labels']
    try:
        if parent is not None:
            lineage_head.validate_ref(parent, world=labels['world'], lineage=labels['lineage'])
            if (labels['admission'] is None or labels['admission'] < 2 or spend is None
                    or parent['predecessor_session'] == profile['session']
                    or parent['working_state_sha256'] != profile['files']['working-state.json']):
                raise ValueError('Resumed package must bind its parent Board and spend authorization')
        elif (labels['admission'] or 0) > 1:
            raise ValueError('A successor requires a lineage head and spend authorization')
        if spend is not None:
            spend_authorization.validate_ref(spend)
            lineage_head.lineage_key(labels['world'], labels['lineage'])
            if bool(profile['reflection']) != (spend['reflection_reservation_key'] is not None):
                raise ValueError('Reflection reservation differs from the package configuration')
    except (KeyError, TypeError, ValueError) as exc:
        raise ControlError(f'Invalid lineage or spend reference: {exc}') from exc


def _preflight(directory: Path) -> tuple[dict, dict, dict, str]:
    directory=directory.resolve(strict=True)
    if not directory.is_relative_to(ROOT/'.runtime/computer-sessions') or directory.is_symlink():
        raise ControlError('Select a fresh explicit project-local computer session package')
    manifest = local_file(str(directory/'manifest.json'))
    manifest_limit = 1048576
    with manifest.open('rb') as stream:
        manifest_bytes = stream.read(manifest_limit + 1)
    profile = decode_json(manifest_bytes, manifest_limit)
    if type(profile) is not dict or profile.get('schema') != MANIFEST_SCHEMA:
        raise ControlError('Unsupported campaign package; old admissions are inert history')
    closed(profile,FIELDS)
    if type(profile['live_knowledge_updates']) is not bool:
        raise ControlError('live_knowledge_updates must be true or false')
    labels(profile['labels'])
    lease_bounds(profile)
    if not valid_context(profile['context']):
        raise ControlError('Invalid package context axes')
    host_argv(profile['host'])
    if not isinstance(profile['session'],str) or re.fullmatch('[0-9a-f]{32}',profile['session']) is None:
        raise ControlError('Invalid fresh mechanical session')
    current=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    if profile['source_commit']!=current or subprocess.check_output(['git','status','--porcelain'],cwd=ROOT):
        raise ControlError('Campaign requires its exact inspected clean source checkpoint')
    # Clean status omits ignored files; tracked plus clean binds adapter bytes to the commit.
    adapter={str(Path(entry).relative_to(ROOT)) for entry in profile['host']['argv'][1:]}
    tracked=subprocess.check_output(['git','ls-files','-z','--',*sorted(adapter)],cwd=ROOT).split(b'\0') if adapter else []
    if adapter-{name.decode() for name in tracked if name}:
        raise ControlError('Player host adapter files must be tracked by the clean source commit')
    if set(profile['files'])!=FILES:raise ControlError('Freeze every selected driver input')
    for name,sha in profile['files'].items():
        path=local_file(str(directory/name))
        if name != 'working-state.json' and ((name != 'delivered-knowledge.json' and path.stat().st_size > 1048576)
                or file_sha256(path) != sha):
            raise ControlError('Frozen driver input differs')
    from harness.player.knowledge import Knowledge, SCHEMA
    from harness.player.source_index import SourceIndex, SourceIndexError
    from tools.knowledge_export import selection_matches
    knowledge=Knowledge(directory/'delivered-knowledge.json')
    try:
        SourceIndex.from_file(
            directory/'source-index.json',
            root_dir=ROOT,
            expected_world=profile['labels']['world'],
            expected_lineage=profile['labels']['lineage'],
            check_labels=True,
        )
        board_path = directory / 'working-state.json'
        board_bytes, board = read_board(board_path)
        if board_path.stat().st_mode & 0o777 != 0o600 or sha256(board_bytes).hexdigest() != profile['files'][board_path.name]:
            raise ValueError('Frozen working state mode or digest differs')
        if profile['labels']['admission'] in (None, 1) and board != empty_working_state():
            raise ValueError('A fresh lineage requires an empty working state')
    except (OSError, ValueError, RecursionError, SourceIndexError) as exc:
        raise ControlError(f'Invalid frozen source index or working state: {exc}') from exc
    closed(profile['private_files'],{'knowledge-full.json','units.json'})
    full_bytes = local_file(str(directory/'private/knowledge-full.json')).read_bytes()
    units_path = local_file(str(directory/'private/units.json'))
    if (sha256(full_bytes).hexdigest() != profile['private_files']['knowledge-full.json']
            or file_sha256(units_path) != profile['private_files']['units.json']):
        raise ControlError('Frozen private knowledge differs')
    try:
        full = strict_loads(full_bytes, ControlError)
    except (ValueError, RecursionError) as exc:
        raise ControlError('Invalid private full knowledge') from exc
    if not isinstance(full, dict) or full.get('schema') != SCHEMA:
        raise ControlError(f'Unsupported private full knowledge; expected {SCHEMA}')
    if not selection_matches(full.get('selection'), profile):
        raise ControlError('Private knowledge selection differs from the package world, lineage, context or delivered SHA-256')
    if profile['live_knowledge_updates']:
        # A newer version is exported whole, so it would deliver what a draw withheld.
        try:
            drawn = strict_loads(units_path.read_bytes(), ControlError)
        except (ValueError, RecursionError) as exc:
            raise ControlError('Invalid private unit record') from exc
        if (not isinstance(drawn, dict) or drawn.get('schema') == 'knowledge-units/2'
                or 'draw_sha256' in drawn or drawn.get('seed') is not None):
            raise ControlError('live_knowledge_updates cannot be combined with withholding: private/units.json '
                               'records a withholding seed or a study draw')
    if profile['experiment_overlay'] is not None:
        from tools.experiment_overlay import validate_binding
        validate_binding(profile['experiment_overlay'], profile['labels'], units_path, profile['live_knowledge_updates'])
    else:
        try:
            drawn = strict_loads(units_path.read_bytes(), ControlError)
        except (ValueError, RecursionError) as exc:
            raise ControlError('Invalid private unit record') from exc
        if not isinstance(drawn, dict):
            raise ControlError('Invalid private unit record')
        if drawn.get('schema') == 'knowledge-units/2' or 'draw_sha256' in drawn:
            raise ControlError('Study draw requires an experiment_overlay binding')
    for name in ('native','library'):
        closed(profile[name],{'path','sha256'})
        if file_sha256(local_file(profile[name]['path']))!=profile[name]['sha256']:
            raise ControlError('Frozen target/adapter bytes differ')
    initial=profile['initial_files']
    if type(initial) is not dict or not 1<=len(initial)<=16:raise ControlError('Freeze bounded initial target files')
    if profile['lineage_head'] is not None and str(directory / 'expected-userdir-fingerprint.json') not in initial:
        raise ControlError('Resumed package must freeze its expected userdir fingerprint')
    if profile['spend_authorization'] is not None:
        curator_reserved = profile['spend_authorization']['curator_reservation_key'] is not None
        if curator_reserved != (str(directory / 'curator-runner-config.json') in initial):
            raise ControlError('Curator reservation must match the frozen runner configuration')
    for name,sha in initial.items():
        if file_sha256(local_file(name))!=sha:raise ControlError('Initial target configuration differs')
    if any((directory/name).exists() for name in ('started.json','session.sqlite3','native-process.json','actors','contexts')):
        raise ControlError('Selected package has prior/partial application; never reopen it')
    lock=Path(profile['shared_lock']);player=Path(profile['player_store'])
    if lock!=game_lock_path(ROOT/'.runtime').resolve():
        raise ControlError('Current game admission must share the exact preparation/userdir lock')
    for path in (lock,player):
        if not path.is_absolute() or path!=path.resolve() or not path.is_relative_to(ROOT) or path.is_symlink():
            raise ControlError('Selected mutable store/lock must be canonical and project-local')
    route=read_json(directory/'route.json',1048576)
    if type(route) is not dict or route.get('schema')!=HOST_SCHEMA:
        raise ControlError('Unsupported player host route; old routes are inert history')
    if 'recall' in route:
        raise ControlError('Unsupported player host route: recall is retired')
    if route.get('service_tier')!='default':raise ControlError('This campaign allocation supports only the selected default serving tier')
    # The dollar limit: the most this run may count as spent. The route repeats it, and the driver
    # narrows it to what remains for each actor.
    limit=usd(profile['spend_limit_usd'],'spend_limit_usd')
    if limit<=0:raise ControlError('spend_limit_usd must be above zero')
    if usd(route.get('spend_limit_usd'),'route.json spend_limit_usd')!=limit:
        raise ControlError(f"route.json spend_limit_usd must be the package's spend_limit_usd, {profile['spend_limit_usd']}")
    if 'reflection' not in route or route['reflection'] != profile['reflection']:
        raise ControlError('Route reflection must match the package reflection configuration')
    declared_bound = usd(route.get('unpriced_request_usd'), 'unpriced_request_usd')
    reflection_config(route['reflection'], limit=limit, bound=declared_bound)
    reflection_config(profile['reflection'], limit=limit, bound=declared_bound)
    reserve=profile['ending_reserve']
    closed(reserve,{'seconds','inputs','requests','frames','frame_bytes','usd'})
    bounds=dict(seconds=profile['wall_seconds']-CLOSEOUT_SECONDS,
                inputs=profile['limits']['max_inputs'],requests=profile['limits']['max_requests'],
                frames=profile['limits']['max_frames'],frame_bytes=profile['limits']['max_bytes'])
    for name,maximum in bounds.items():integer(reserve[name],1,maximum-1)
    if not 0<usd(reserve['usd'],'ending_reserve.usd')<limit:
        raise ControlError('ending_reserve.usd must be above zero and below spend_limit_usd')
    template=read_json(directory/'mcp-template.json',1048576)
    if template!=configuration('@ACTOR_CONFIG@'):raise ControlError('Only the current explicit actor MCP profile is supported')
    target=read_json(directory/'target.json',1048576)
    closed(target,{'argv','cwd','env'})
    if (type(target['argv']) is not list or not 1<=len(target['argv'])<=32
            or any(not isinstance(a,str) or not a or len(a)>8192 for a in target['argv'])
            or not Path(target['argv'][0]).is_absolute()):raise ControlError('Select explicit bounded target argv')
    if not Path(target['cwd']).is_absolute() or Path(target['cwd']).resolve()!=Path(target['cwd']) or not Path(target['cwd']).is_relative_to(ROOT):
        raise ControlError('Target working directory must be canonical and project-local')
    if type(target['env']) is not dict:raise ControlError('Select explicit target environment')
    for key,value in target['env'].items():
        if (key not in {'PATH','LANG','SDL_AUDIODRIVER','SDL_VIDEODRIVER','DYLD_LIBRARY_PATH','DYLD_FRAMEWORK_PATH'}
                or not isinstance(value,str) or len(value)>8192):raise ControlError('Target environment contains unsupported or credential settings')
    # Static refusals precede any adapter code; the bound below relies on the
    # adapter having accepted the route's closed model shape.
    subprocess.run([*profile['host']['argv'],'validate','--config',str(directory/'route.json'),
        '--mcp-config',str(directory/'mcp-template.json'),'--model',route['model']['id'],'--effort',profile['effort']],cwd=ROOT,check=True,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10,
        env=dict(PATH=os.environ.get('PATH','/usr/bin:/bin'),LANG='en_US.UTF-8'))
    bound=unpriced_request_usd(route)
    # A rate-derived bound must reserve resources for a pending request.
    if bound<=0:raise ControlError("The route's configured rates give no in-flight request bound")
    if declared_bound!=bound:
        raise ControlError(f"route.json unpriced_request_usd must be {usd_text(bound)} for this route's rates")
    # Allow for an in-flight player request before an orderly finish, and leave room to start ordinary work.
    if Decimal(reserve['usd'])<bound:
        raise ControlError(f"ending_reserve.usd {reserve['usd']} must be at least unpriced_request_usd {usd_text(bound)}, "
            'so an in-flight attempt still leaves an orderly finish')
    if usd_sum([Decimal(reserve['usd']),bound])>=limit:
        raise ControlError(f"ending_reserve.usd {reserve['usd']} plus unpriced_request_usd {usd_text(bound)} "
            f"must be below spend_limit_usd {profile['spend_limit_usd']}, "
            'so ordinary work can start before the ending reserve is reached')
    # Same slice rule as spend authorization: ending reserve, request bound and reflection cap fit in the limit.
    if profile['reflection'] is not None:
        cap=usd(profile['reflection']['spend_cap_usd'],'reflection.spend_cap_usd')
        if usd_sum([Decimal(reserve['usd']),bound,cap])>limit:
            raise ControlError(f"ending_reserve.usd {reserve['usd']} plus unpriced_request_usd {usd_text(bound)} plus "
                f"reflection.spend_cap_usd {profile['reflection']['spend_cap_usd']} must not exceed spend_limit_usd "
                f"{profile['spend_limit_usd']}, so the player and reflection slices preserve the ending reserve")
    return profile, route, target, sha256(manifest_bytes).hexdigest()


def reflection_config(value, *, limit: Decimal, bound: Decimal) -> None:
    if value is None:
        return
    closed(value, {'every_decisions', 'max_requests', 'spend_cap_usd', 'timeout_seconds'})
    for field, maximum in (('every_decisions', 1000), ('max_requests', 100), ('timeout_seconds', 120)):
        integer(value[field], 1, maximum)
    cap = usd(value['spend_cap_usd'], 'reflection.spend_cap_usd')
    if not 0 < cap < limit or cap < bound:
        raise ControlError('Reflection cap must be below the spend limit and at least the unpriced request bound')


def capture_headroom(profile: dict, *, work_before_bytes: int, ending_before_bytes: int | None = None) -> dict:
    """Check cumulative retained bytes before the last planned capture in each phase."""
    total = profile['limits']['max_bytes']
    reserve = profile['ending_reserve']['frame_bytes']
    checkpoints = [('work', work_before_bytes)]
    integer(work_before_bytes, 0, 2**40)
    if ending_before_bytes is not None:
        integer(ending_before_bytes, work_before_bytes, 2**40)
        checkpoints.append(('ending', ending_before_bytes))

    results = {}
    for phase, retained in checkpoints:
        remaining = total - retained
        detail = (f'{phase} capture with {retained} retained bytes, {remaining} remaining bytes, '
                  f'{MAX_FRAME_BYTES} pending capture bytes and a {reserve}-byte ending reserve')
        if remaining < MAX_FRAME_BYTES:
            raise ControlError(f'Insufficient pending capture headroom for {detail}')
        if phase == 'work' and remaining <= reserve:
            raise ControlError(f'Ending reserve reached before planned {detail}')
        results[phase] = dict(retained_bytes=retained, remaining_bytes=remaining)
    return dict(total_bytes=total, pending_capture_bytes=MAX_FRAME_BYTES, ending_reserve_bytes=reserve,
                checkpoints=results)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Validate one frozen package and check planned capture headroom offline.')
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--work-before-bytes', type=int, required=True,
                        help='cumulative retained PNG bytes before the last planned work capture')
    parser.add_argument('--ending-before-bytes', type=int,
                        help='cumulative retained PNG bytes before the last planned finish-up capture, if any')
    args = parser.parse_args(argv)
    try:
        profile, _, _, manifest_digest = _preflight(args.run)
        plan = capture_headroom(profile, work_before_bytes=args.work_before_bytes,
                                ending_before_bytes=args.ending_before_bytes)
        print(json.dumps(dict(session=profile['session'], manifest_sha256=manifest_digest, **plan)))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(1, f'Capture plan refused: {error}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
