"""Read one frozen current campaign package; never inspect unrelated history."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import subprocess
from uuid import uuid4

from tools.player_working_state import empty_working_state
from tools.source_index import read_board

from harness.computer.protocol import ControlError, closed, decode_json, integer, read_json, validate_storage_policy
from harness.contracts import valid_world_label
from harness.evaluation.core.sources import HOST_SCHEMA, MANIFEST_SCHEMA
from harness.jsonio import file_sha256, strict_loads
from harness.prepared_app import game_lock_path
from harness.trace.projection import PACKAGE_LABELS, valid_context
from harness.watch_terminal import is_hex32, is_hex64
from tools.campaign_resume import atomic_sidecar
from tools.lineage_head import Lineage, lineage_key
from tools.configure_player_tools import ROOT,configuration

FILES={'route.json','mcp-template.json','context.txt','prompt.txt','target.json','delivered-knowledge.json','source-index.json','working-state.json'}
FIELDS = {'schema', 'session', 'source_commit', 'files', 'initial_files', 'native', 'library',
          'shared_lock', 'player_store', 'host', 'effort', 'port', 'operation_bounds', 'recovery',
          'experiment_overlay', 'lineage', 'authorization', 'storage', 'finish_up', 'labels',
          'context', 'private_files'}
RUNNER_DIRECTORY = 'curator-runner'
DELIVERED_DIRECTORY = 'delivered'
PACKAGE_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}')
EXPECTED_SAVE_MANIFEST = 'expected-save-manifest.jsonl'
SAVE_MANIFEST = 'save-manifest.jsonl'
RECOVERY_FIELDS = {'consecutive_failures', 'backoff_seconds', 'failures_per_hour'}


def labels(value) -> None:
    """Validate the closed operator-only analysis labels.

    The evaluator and spectator receive the labels. World also determines which
    facts the exporter selects for delivery.
    """
    closed(value, PACKAGE_LABELS)
    for field in PACKAGE_LABELS:
        text = value[field]
        if type(text) is not str or not valid_world_label(text):
            raise ControlError('World and lineage labels must be bounded printable text')


def local_file(value: str, *, root: Path | None = None) -> Path:
    """A canonical regular file under the selected project root."""
    root = ROOT if root is None else root
    path=Path(value)
    if not path.is_absolute() or path!=path.resolve() or not path.is_relative_to(root) or path.is_symlink() or not path.is_file():
        raise ControlError('Frozen artifact must be a canonical project-local regular file')
    return path


def host_argv(host) -> list[str]:
    """Validate the closed `player-host/19` adapter selection and return its argv."""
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


def preflight(directory: Path, *, root: Path | None = None) -> tuple[dict,dict,dict]:
    """Validate a package; an explicit `root` (tests only) owns `.runtime` while source stays at `ROOT`."""
    profile, route, target, _ = _preflight(directory, root=root)
    return profile, route, target


def freeze_manifest(directory: Path, selected: dict, config: dict, *, root: Path | None = None) -> dict:
    """Publish a prepared campaign and its lineage policy without acquiring a launch claim."""
    root = ROOT if root is None else root
    directory = directory.resolve(strict=True)
    if not directory.is_relative_to(root / '.runtime/computer-sessions'):
        raise ControlError('Select a project-local computer session package')
    if directory.name == 'run' or PACKAGE_NAME.fullmatch(directory.name) is None:
        raise ControlError('Package directory name must be a bounded identifier ([A-Za-z0-9][A-Za-z0-9._-]{0,79}) and not "run"')
    closed(selected, FIELDS - {'schema', 'lineage', 'storage', 'recovery', 'finish_up'})
    labels(selected['labels'])
    key = lineage_key(selected['labels']['world'], selected['labels']['lineage'])
    if config['lineage_key'] != key or config['world'] != selected['labels']['world']:
        raise ControlError('Lineage policy differs from the selected world and lineage')
    lineage = Lineage(root / '.runtime', key)
    digest = lineage.write_config(config)
    head, _ = lineage.read()
    profile = dict(selected, schema=MANIFEST_SCHEMA,
        lineage=dict(key=key, config_sha256=digest, parent_checkpoint_sha256=head['checkpoint_sha256'],
                     claim_id=uuid4().hex),
        storage=config['storage'], recovery=config['recovery'], finish_up=config['finish_up'])
    _bounds(profile)
    atomic_sidecar(directory / 'manifest.json', profile, durable=True)
    return profile


def read_lineage_config(profile: dict, *, root: Path | None = None, verify_parent: bool = True) -> dict:
    """Verify the selected immutable configuration and parent against the current lineage."""
    runtime = (ROOT if root is None else root) / '.runtime'
    binding = profile['lineage']
    lineage = Lineage(runtime, binding['key'])
    head, _ = lineage.read()
    config = lineage.read_config()
    if (binding['config_sha256'] != head['config_sha256']
            or verify_parent and binding['parent_checkpoint_sha256'] != head['checkpoint_sha256']):
        raise ControlError('Campaign lineage configuration or checkpoint changed')
    if config['world'] != profile['labels']['world']:
        raise ControlError('Lineage world differs from the campaign')
    for name in ('storage', 'recovery', 'finish_up'):
        if config[name] != profile[name]:
            raise ControlError(f'Campaign {name} differs from the frozen lineage configuration')
    return config


def _bounds(profile: dict) -> None:
    if profile.get('experiment_overlay') is not None:
        raise ControlError('Experiment overlays are retired; experiment_overlay must be null')
    integer(profile['port'], 1024, 65535)
    recovery = profile['recovery']
    closed(recovery, RECOVERY_FIELDS)
    integer(recovery['consecutive_failures'], 0, 100)
    integer(recovery['failures_per_hour'], 0, 3600)
    integer(recovery['backoff_seconds'], 0, 300)
    validate_storage_policy(profile['storage'])
    closed(profile['finish_up'], {'grace_seconds'})
    integer(profile['finish_up']['grace_seconds'], 1, 1800)
    bounds = profile['operation_bounds']
    if not isinstance(bounds, dict) or set(bounds) & {'max_inputs', 'max_requests', 'max_frames', 'max_bytes'}:
        raise ControlError('Invalid per-operation policy')
    binding, authorization = profile['lineage'], profile['authorization']
    closed(binding, {'key', 'config_sha256', 'parent_checkpoint_sha256', 'claim_id'})
    closed(authorization, {'id', 'policy_sha256'})
    labels = profile['labels']
    if (binding['key'] != lineage_key(labels['world'], labels['lineage'])
            or not is_hex64(binding['config_sha256']) or not is_hex32(binding['claim_id'])
            or binding['parent_checkpoint_sha256'] is not None and not is_hex64(binding['parent_checkpoint_sha256'])
            or not is_hex64(authorization['policy_sha256'])):
        raise ControlError('Invalid lineage or spend binding')
    from tools.spend_authorization import identifier
    identifier(authorization['id'])


def _preflight(directory: Path, *, root: Path | None = None) -> tuple[dict, dict, dict, str]:
    base = ROOT if root is None else root.resolve(strict=True)
    directory=directory.resolve(strict=True)
    if not directory.is_relative_to(base/'.runtime/computer-sessions') or directory.is_symlink():
        raise ControlError('Select a fresh explicit project-local computer session package')
    if directory.name == 'run' or PACKAGE_NAME.fullmatch(directory.name) is None:
        raise ControlError('Package directory name must be a bounded identifier ([A-Za-z0-9][A-Za-z0-9._-]{0,79}) and not "run"')
    manifest = local_file(str(directory/'manifest.json'), root=base)
    manifest_limit = 1048576
    with manifest.open('rb') as stream:
        manifest_bytes = stream.read(manifest_limit + 1)
    profile = decode_json(manifest_bytes, manifest_limit)
    if type(profile) is not dict or profile.get('schema') != MANIFEST_SCHEMA:
        raise ControlError('Unsupported campaign package; old admissions are inert history')
    closed(profile,FIELDS)
    labels(profile['labels'])
    _bounds(profile)
    config = read_lineage_config(profile, root=root)
    if not valid_context(profile['context']):
        raise ControlError('Invalid package context axes')
    host_argv(profile['host'])
    if not isinstance(profile['session'],str) or re.fullmatch('[0-9a-f]{32}',profile['session']) is None:
        raise ControlError('Invalid fresh mechanical session')
    current=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    if root is None:
        if profile['source_commit']!=current or subprocess.check_output(['git','status','--porcelain'],cwd=ROOT):
            raise ControlError('Campaign requires its exact inspected clean source checkpoint')
        # Clean status omits ignored files; tracked plus clean binds adapter bytes to the commit.
        adapter={str(Path(entry).relative_to(ROOT)) for entry in profile['host']['argv'][1:]}
        tracked=subprocess.check_output(['git','ls-files','-z','--',*sorted(adapter)],cwd=ROOT).split(b'\0') if adapter else []
        if adapter-{name.decode() for name in tracked if name}:
            raise ControlError('Player host adapter files must be tracked by the clean source commit')
    elif profile['source_commit']!=current:
        raise ControlError('Campaign requires its exact inspected clean source checkpoint')
    if set(profile['files'])!=FILES:raise ControlError('Freeze every selected driver input')
    for name,sha in profile['files'].items():
        path=local_file(str(directory/name), root=base)
        if ((name not in ('delivered-knowledge.json', 'working-state.json', 'source-index.json')
             and path.stat().st_size > 1048576)
                or file_sha256(path) != sha):
            raise ControlError('Frozen driver input differs')
    from harness.player.knowledge import Knowledge, SCHEMA
    from harness.player.source_index import SourceIndex, SourceIndexError
    from tools.knowledge_export import draw_record, selection_matches
    Knowledge(directory/'delivered-knowledge.json')
    try:
        SourceIndex.from_file(
            directory/'source-index.json',
            root_dir=base,
            expected_world=profile['labels']['world'],
            expected_lineage=profile['labels']['lineage'],
            check_labels=True,
        )
        board_path = directory / 'working-state.json'
        board_bytes, board = read_board(board_path)
        if board_path.stat().st_mode & 0o777 != 0o600 or sha256(board_bytes).hexdigest() != profile['files'][board_path.name]:
            raise ValueError('Frozen working state mode or digest differs')
        if profile['lineage']['parent_checkpoint_sha256'] is None and board != empty_working_state():
            raise ValueError('A fresh lineage requires an empty working state')
    except (OSError, ValueError, RecursionError, SourceIndexError) as exc:
        raise ControlError(f'Invalid frozen source index or working state: {exc}') from exc
    closed(profile['private_files'],{'knowledge-full.json','units.json'})
    full_bytes = local_file(str(directory/'private/knowledge-full.json'), root=base).read_bytes()
    units_path = local_file(str(directory/'private/units.json'), root=base)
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
    if profile['experiment_overlay'] is not None:
        raise ControlError('Experiment overlays are retired; experiment_overlay must be null')
    try:
        drawn = strict_loads(units_path.read_bytes(), ControlError)
    except (ValueError, RecursionError) as exc:
        raise ControlError('Invalid private unit record') from exc
    if not isinstance(drawn, dict):
        raise ControlError('Invalid private unit record')
    def _exact_json(value: object) -> str:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))

    if _exact_json(drawn) != _exact_json(draw_record(full)):
        raise ControlError('private/units.json records withholding or a draw, which are retired; it must be exactly the unwithheld knowledge-units/1 layout of the frozen knowledge')
    delivered_path = local_file(str(directory / 'delivered-knowledge.json'), root=base)
    try:
        delivered = strict_loads(delivered_path.read_bytes(), ControlError)
    except (ValueError, RecursionError) as exc:
        raise ControlError('Invalid delivered knowledge') from exc
    expected_public = {key: value for key, value in full.items() if key != 'selection'}
    if _exact_json(delivered) != _exact_json(expected_public):
        raise ControlError('delivered-knowledge.json omits or alters units relative to private/knowledge-full.json; withholding is retired')
    for name in ('native','library'):
        closed(profile[name],{'path','sha256'})
        if file_sha256(local_file(profile[name]['path'], root=base))!=profile[name]['sha256']:
            raise ControlError('Frozen target/adapter bytes differ')
    initial=profile['initial_files']
    if type(initial) is not dict or not 1<=len(initial)<=16:raise ControlError('Freeze bounded initial target files')
    if profile['lineage']['parent_checkpoint_sha256'] is not None and str(directory / EXPECTED_SAVE_MANIFEST) not in initial:
        raise ControlError('Resumed package must freeze its expected save manifest')
    curator = str(directory / 'curator-runner-config.json')
    if (config['curator'] is not None) != (curator in initial):
        raise ControlError('Freeze the curator runner selected by the lineage configuration')
    if config['curator'] is not None:
        closed(config['curator'], {'config_sha256', 'drain_seconds'})
        duration = config['curator']['drain_seconds']
        if (config['curator']['config_sha256'] != initial[curator] or type(duration) not in (int, float)
                or not math.isfinite(duration) or not 0 < duration <= 1800):
            raise ControlError('Curator runner or drain bound differs from the frozen lineage configuration')
    for name,sha in initial.items():
        if file_sha256(local_file(name, root=base))!=sha:raise ControlError('Initial target configuration differs')
    if any((directory/name).exists() for name in ('started.json','session.sqlite3','native-process.json','actors','contexts')):
        raise ControlError('Selected package has prior/partial application; never reopen it')
    lock=Path(profile['shared_lock']);player=Path(profile['player_store'])
    if lock!=game_lock_path(base/'.runtime').resolve():
        raise ControlError('Current game admission must share the exact preparation/userdir lock')
    for path in (lock,player):
        if not path.is_absolute() or path!=path.resolve() or not path.is_relative_to(base) or path.is_symlink():
            raise ControlError('Selected mutable store/lock must be canonical and project-local')
    route=read_json(directory/'route.json',1048576)
    if type(route) is not dict or route.get('schema')!=HOST_SCHEMA:
        raise ControlError('Unsupported player host route; old routes are inert history')
    if {'reflection', 'reflection_broker_url'} & route.keys():
        raise ControlError('Unsupported reflection field in current player host route')
    template=read_json(directory/'mcp-template.json',1048576)
    if template!=configuration('@ACTOR_CONFIG@'):raise ControlError('Only the current explicit actor MCP profile is supported')
    target=read_json(directory/'target.json',1048576)
    closed(target,{'argv','cwd','env'})
    if (type(target['argv']) is not list or not 1<=len(target['argv'])<=32
            or any(not isinstance(a,str) or not a or len(a)>8192 for a in target['argv'])
            or not Path(target['argv'][0]).is_absolute()):raise ControlError('Select explicit bounded target argv')
    if not Path(target['cwd']).is_absolute() or Path(target['cwd']).resolve()!=Path(target['cwd']) or not Path(target['cwd']).is_relative_to(base):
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
    return profile, route, target, sha256(manifest_bytes).hexdigest()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Validate one prepared campaign package offline.')
    parser.add_argument('--run', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        profile, _, _, manifest_digest = _preflight(args.run)
        print(json.dumps(dict(session=profile['session'], manifest_sha256=manifest_digest)))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(1, f'Package refused: {error}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
