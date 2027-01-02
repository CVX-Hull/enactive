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
from harness.prepared_app import game_lock_path, prepared_executable, prepared_userdir, wrapper_source
from harness.trace.projection import PACKAGE_LABELS, valid_context
from harness.watch_terminal import is_hex32, is_hex64
from tools.campaign_resume import atomic_sidecar
from tools.lineage_head import Lineage, lineage_key
from tools.configure_player_tools import ROOT,configuration

FILES={'route.json','mcp-template.json','context.txt','prompt.txt','delivered-knowledge.json','source-index.json','working-state.json'}
FIELDS = {'schema', 'session', 'source_commit', 'files', 'initial_files', 'target', 'player_store', 'host',
          'effort', 'port', 'recovery', 'lineage', 'authorization', 'storage', 'finish_up', 'labels',
          'context', 'private_files'}
#: The one bound prepared-target descriptor: the installed game executable and the qualified bridge
#: adapter (each with its frozen digest), the launch argv, cwd and environment, the prepared userdir
#: and the shared game lock. Nothing about the target is derived from another path.
TARGET_FIELDS = {'executable', 'adapter', 'argv', 'cwd', 'env', 'userdir', 'lock'}
TARGET_ENV = {'PATH', 'LANG', 'SDL_AUDIODRIVER', 'SDL_VIDEODRIVER', 'DYLD_LIBRARY_PATH', 'DYLD_FRAMEWORK_PATH'}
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
    """Validate the closed `player-host/20` adapter selection and return its argv."""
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
    if not directory.is_relative_to(root / '.runtime/state/computer-sessions'):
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


def canonical_directory(value: object, root: Path) -> Path:
    """A canonical project-local directory that is not a symbolic link."""
    path = Path(value) if isinstance(value, str) else None
    if (path is None or not path.is_absolute() or path != path.resolve() or not path.is_relative_to(root)
            or path.is_symlink() or not path.is_dir()):
        raise ControlError('Target directory must be a canonical project-local directory')
    return path


def _bind_launch(target: dict, launched: Path, base: Path) -> None:
    """The launch itself must name the attested executable and userdir.

    Either `argv` is exactly the prepared wrapper whose bytes `harness.prepared_app` generates for
    this root (it executes the prepared executable with the prepared userdir), or `argv[0]` is the
    attested executable either leading with `[executable, '--userdir', userdir]` (optional trailing
    `/`) or running with `cwd == userdir`, with no equals-form, duplicate, preceding, or conflicting
    directory flag anywhere in the remaining arguments."""
    argv, executable, userdir = target['argv'], target['executable']['path'], target['userdir']
    if argv[0] == executable:
        rest = argv[1:]
        if any(arg.startswith('--userdir=') for arg in rest):
            raise ControlError('Direct target launch must use split --userdir PATH, not --userdir=')
        has_leading_userdir = (len(rest) >= 2 and rest[0] == '--userdir'
                               and rest[1] in (userdir, userdir + '/'))
        if has_leading_userdir:
            tail = rest[2:]
        elif target['cwd'] == userdir:
            tail = rest
        else:
            raise ControlError(
                'Direct target launch must lead with [executable, "--userdir", attested_userdir] '
                'or set cwd == userdir'
            )
        for arg in tail:
            if (arg in ('--userdir', '-u', '--datadir', '--savedir', '--basepath', '--configdir', '--memorialdir')
                    or arg.startswith(('--datadir=', '--savedir=', '--basepath=', '--configdir=', '--memorialdir='))):
                raise ControlError(f'Direct target launch contains extra or conflicting directory flag {arg!r}')
        return
    if (len(argv) != 1 or launched.read_bytes() != wrapper_source(base).encode()
            or executable != str(prepared_executable(base)) or userdir != str(prepared_userdir(base))):
        raise ControlError('Target wrapper must be the prepared wrapper for the attested executable and userdir')


def verify_fresh_save_root(target: dict) -> None:
    """Refuse non-empty `<userdir>/save/` when starting a fresh lineage (`parent_checkpoint_sha256 is None`)."""
    save_root = Path(target['userdir']) / 'save'
    if save_root.is_symlink() or (save_root.exists() and not save_root.is_dir()):
        raise ControlError(f'Fresh lineage save root must be a directory or absent: {save_root}')
    if not save_root.exists():
        return
    with os.scandir(save_root) as it:
        entries = sorted(
            entry.name for entry in it
            if entry.name != '.DS_Store' or entry.is_symlink() or not entry.is_file(follow_symlinks=False)
        )
    if entries:
        listed = ', '.join(entries[:20]) + (f', ... (+{len(entries) - 20} more)' if len(entries) > 20 else '')
        raise ControlError(
            f'Fresh lineage requires empty save root {save_root}; archive or move existing entries before launch: {listed}'
        )


def _is_same_or_descendant(child: Path, parent: Path) -> bool:
    """Return True if `child` equals or sits inside `parent` by case-folded path or existing ancestor inode."""
    c_parts = tuple(part.casefold() for part in child.parts)
    p_parts = tuple(part.casefold() for part in parent.parts)
    if len(c_parts) >= len(p_parts) and c_parts[:len(p_parts)] == p_parts:
        return True
    try:
        p_stat = os.lstat(parent)
    except OSError:
        return False
    p_id = (p_stat.st_dev, p_stat.st_ino)
    cur = child
    while True:
        try:
            c_stat = os.lstat(cur)
            if (c_stat.st_dev, c_stat.st_ino) == p_id:
                return True
        except OSError:
            pass
        if cur == cur.parent:
            break
        cur = cur.parent
    return False


def verify_userdir_isolated(
    userdir: Path, *, root: Path, player_store: str | Path | None = None,
    knowledge_root: str | Path | None = None, error_cls: type[Exception] = ControlError,
) -> None:
    """Refuse any userdir that overlaps the game lock, runtime/evidence/spend/curator state, or player store."""
    runtime = (root / '.runtime').resolve()
    if _is_same_or_descendant(game_lock_path(runtime), userdir):
        raise error_cls('Prepared userdir contains the shared game lock')
    protected = [
        runtime / 'state' / 'computer-sessions',
        runtime / 'state' / 'lineages',
        runtime / 'state' / 'knowledge',
        runtime / 'state' / 'spend-authorizations',
        runtime / 'state' / 'journal',
        runtime / 'evidence',
    ]
    if knowledge_root is not None:
        protected.append(Path(knowledge_root).resolve())
    for path in protected:
        if _is_same_or_descendant(userdir, path) or _is_same_or_descendant(path, userdir):
            raise error_cls('Prepared userdir overlaps protected runtime state or evidence')
    if player_store is not None:
        store = Path(player_store).resolve()
        if _is_same_or_descendant(store, userdir) or _is_same_or_descendant(userdir, store):
            raise error_cls('Prepared userdir overlaps the selected player store')


def verify_target(target: object, initial_files: dict, *, root: Path | None = None) -> dict:
    """Verify the bound prepared-target descriptor against the bytes and paths it names.

    Preflight calls this, and the custodian calls it again under the held game lock immediately
    before launch, so the launched executable, adapter, wrapper, cwd and userdir are the frozen ones."""
    base = ROOT if root is None else root
    closed(target, TARGET_FIELDS)
    for name in ('executable', 'adapter'):
        closed(target[name], {'path', 'sha256'})
        if not is_hex64(target[name]['sha256']) or file_sha256(local_file(target[name]['path'], root=base)) != target[name]['sha256']:
            raise ControlError('Frozen target executable or adapter bytes differ')
    argv = target['argv']
    if (type(argv) is not list or not 1 <= len(argv) <= 32
            or any(not isinstance(a, str) or not a or len(a) > 8192 for a in argv)):
        raise ControlError('Select explicit bounded target argv')
    launched = local_file(argv[0], root=base)
    if file_sha256(launched) != initial_files.get(argv[0]):
        raise ControlError('Target argv[0] must be a frozen initial file')
    canonical_directory(target['cwd'], base)
    userdir = canonical_directory(target['userdir'], base)
    verify_userdir_isolated(userdir, root=base, error_cls=ControlError)
    _bind_launch(target, launched, base)
    if type(target['env']) is not dict or any(key not in TARGET_ENV or not isinstance(value, str) or len(value) > 8192
                                              for key, value in target['env'].items()):
        raise ControlError('Target environment contains unsupported or credential settings')
    if target['lock'] != str(game_lock_path(base / '.runtime').resolve()):
        raise ControlError('Current game admission must share the exact preparation/userdir lock')
    lock = Path(target['lock'])
    if lock.is_symlink() or lock.exists() and not lock.is_file():
        raise ControlError('Game lock must be a regular project-local file')
    return target


def _bounds(profile: dict) -> None:
    integer(profile['port'], 1024, 65535)
    recovery = profile['recovery']
    closed(recovery, RECOVERY_FIELDS)
    integer(recovery['consecutive_failures'], 0, 100)
    integer(recovery['failures_per_hour'], 0, 3600)
    integer(recovery['backoff_seconds'], 0, 300)
    validate_storage_policy(profile['storage'])
    closed(profile['finish_up'], {'grace_seconds'})
    integer(profile['finish_up']['grace_seconds'], 1, 1800)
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
    if not directory.is_relative_to(base/'.runtime/state/computer-sessions') or directory.is_symlink():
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
    try:
        drawn = strict_loads(units_path.read_bytes(), ControlError)
    except (ValueError, RecursionError) as exc:
        raise ControlError('Invalid private unit record') from exc
    if not isinstance(drawn, dict):
        raise ControlError('Invalid private unit record')
    def _exact_json(value: object) -> str:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))

    if _exact_json(drawn) != _exact_json(draw_record(full)):
        raise ControlError('private/units.json must be exactly the knowledge-units/2 layout of the frozen knowledge')
    delivered_path = local_file(str(directory / 'delivered-knowledge.json'), root=base)
    try:
        delivered = strict_loads(delivered_path.read_bytes(), ControlError)
    except (ValueError, RecursionError) as exc:
        raise ControlError('Invalid delivered knowledge') from exc
    expected_public = {key: value for key, value in full.items() if key != 'selection'}
    if _exact_json(delivered) != _exact_json(expected_public):
        raise ControlError('delivered-knowledge.json omits or alters units relative to private/knowledge-full.json; withholding is retired')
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
    target = verify_target(profile['target'], initial, root=base)
    if profile['lineage']['parent_checkpoint_sha256'] is None:
        verify_fresh_save_root(target)
    player = Path(profile['player_store'])
    if not player.is_absolute() or player != player.resolve() or not player.is_relative_to(base) or player.is_symlink():
        raise ControlError('Selected mutable store must be canonical and project-local')
    knowledge_root = None
    if config['curator'] is not None:
        curator_doc = read_json(directory / 'curator-runner-config.json', 65536)
        if isinstance(curator_doc, dict) and isinstance(curator_doc.get('knowledge_root'), str):
            knowledge_root = curator_doc['knowledge_root']
        from harness.curator.knowledge import KnowledgeError
        from tools.lineage_head import Lineage
        lineage_obj = Lineage(base / '.runtime', profile['lineage']['key'])
        try:
            lineage_obj.verify_knowledge_not_invalidated(directory, config)
        except (OSError, ValueError, KnowledgeError) as exc:
            raise ControlError(f'Frozen knowledge failed recovery validation: {exc}') from exc
    verify_userdir_isolated(Path(target['userdir']), root=base, player_store=player,
                            knowledge_root=knowledge_root, error_cls=ControlError)
    route=read_json(directory/'route.json',1048576)
    if type(route) is not dict or route.get('schema')!=HOST_SCHEMA:
        raise ControlError('Unsupported player host route; old routes are inert history')
    if {'reflection', 'reflection_broker_url'} & route.keys():
        raise ControlError('Unsupported reflection field in current player host route')
    template=read_json(directory/'mcp-template.json',1048576)
    if template!=configuration('@ACTOR_CONFIG@'):raise ControlError('Only the current explicit actor MCP profile is supported')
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
