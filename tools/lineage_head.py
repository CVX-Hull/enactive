"""Durable lineage configuration, launch authority, and clean checkpoints."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import time
from uuid import uuid4

from harness.contracts import LINEAGE_RECOVERY, valid_world_label
from harness.computer.channel import non_takeover_fence
from harness.computer.launch import NATIVE_DIAGNOSTICS_SCHEMA, group_alive, stage_takeover_free_through_exit
from harness.computer.protocol import validate_storage_policy
from harness.jsonio import canonical, file_sha256, strict_loads
from harness.prepared_app import game_lock_path
from harness.watch_terminal import (
    ADVANCE_ELIGIBLE_OUTCOMES, PAUSE_REQUESTED_FILE,
    RECEIPT_FILE, WATCH_START_FILE, WATCH_START_SCHEMA, WATCH_TERMINAL_FILE,
    WATCH_TERMINAL_SCHEMA, is_hex32, is_hex64, list_actor_dirs, read_watch_start,
    validate_watch_start, validate_watch_terminal,
    verify_watch_terminal_on_disk, write_watch_start_atomic,
)
from tools import campaign_resume as boundary

LINEAGE_HEAD_SCHEMA = 'lineage-head/5'
LINEAGE_CONFIG_SCHEMA = 'lineage-config/3'
SUPERVISOR_LIVE_LOCK = 'supervisor-live.lock'
DEFAULT_DRAIN_SECONDS = 420
_CONFIG_FIELDS = {
    'schema', 'lineage_key', 'world', 'live_knowledge_updates', 'curator',
    'storage', 'recovery', 'finish_up',
}
_HEAD_FIELDS = {'schema', 'lineage_key', 'config_sha256', 'checkpoint_sha256', 'checkpoint', 'claim'}
_CHECKPOINT_FIELDS = {
    'session', 'parent_checkpoint_sha256', 'closeout_sha256', 'save_manifest_sha256', 'board_tip',
}
_CLAIM_FIELDS = {'claim_id', 'session', 'manifest_sha256', 'state', 'started_wall', 'reason'}


def _validate_label(label: object, field: str) -> None:
    if type(label) is not str or not valid_world_label(label) or not label.strip():
        raise ValueError(f'The {field} label must be a nonblank string of 1–40 printable ASCII characters')


def lineage_key(world: str, lineage: str) -> str:
    _validate_label(world, 'world')
    _validate_label(lineage, 'lineage')
    return _sha256([world, lineage])[:32]


def _sha256(value) -> str:
    return hashlib.sha256(canonical(value, sort_keys=True).encode()).hexdigest()


def _closed(value, fields):
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError('Invalid closed lineage fields: ' + ', '.join(sorted(fields)))


def _key(value):
    if not isinstance(value, str) or re.fullmatch(r'[a-z0-9][a-z0-9._-]{0,63}', value) is None:
        raise ValueError('Invalid lineage key')
    return value


def validate_lineage_config(value: object) -> dict:
    _closed(value, _CONFIG_FIELDS)
    if value['schema'] != LINEAGE_CONFIG_SCHEMA:
        raise ValueError(f'Expected {LINEAGE_CONFIG_SCHEMA}')
    _key(value['lineage_key'])
    _validate_label(value['world'], 'world')
    if type(value['live_knowledge_updates']) is not bool:
        raise ValueError('live_knowledge_updates must be Boolean')
    if value['curator'] is not None and not isinstance(value['curator'], dict):
        raise ValueError('Invalid lineage curator settings')
    if not isinstance(value['recovery'], dict):
        raise ValueError('Invalid lineage recovery settings')
    validate_storage_policy(value['storage'])
    finish_up = value['finish_up']
    _closed(finish_up, {'grace_seconds'})
    if not boundary._positive_wall(finish_up['grace_seconds']):
        raise ValueError('finish_up.grace_seconds must be positive and finite')
    canonical(value, sort_keys=True)
    return value


def validate_head(value: object) -> dict:
    _closed(value, _HEAD_FIELDS)
    if value['schema'] != LINEAGE_HEAD_SCHEMA:
        raise ValueError(f'Expected {LINEAGE_HEAD_SCHEMA}')
    _key(value['lineage_key'])
    if not is_hex64(value['config_sha256']):
        raise ValueError('Invalid config_sha256')
    checkpoint = value['checkpoint']
    if checkpoint is None:
        if value['checkpoint_sha256'] is not None:
            raise ValueError('Genesis checkpoint digest must be null')
    else:
        _closed(checkpoint, _CHECKPOINT_FIELDS)
        if not is_hex32(checkpoint['session']):
            raise ValueError('Invalid checkpoint session')
        for field in ('closeout_sha256', 'save_manifest_sha256'):
            if not is_hex64(checkpoint[field]):
                raise ValueError(f'Invalid checkpoint {field}')
        parent = checkpoint['parent_checkpoint_sha256']
        if parent is not None and not is_hex64(parent):
            raise ValueError('Invalid checkpoint parent_checkpoint_sha256')
        boundary.validate_board_tip(checkpoint['board_tip'])
        if value['checkpoint_sha256'] != _sha256(checkpoint):
            raise ValueError('Checkpoint digest does not match the checkpoint')

    claim = value['claim']
    if claim is not None:
        _closed(claim, _CLAIM_FIELDS)
        if (not is_hex32(claim['claim_id']) or not is_hex32(claim['session'])
                or not is_hex64(claim['manifest_sha256']) or not boundary._positive_wall(claim['started_wall'])
                or claim['state'] not in ('starting', 'active', 'paused_terminal')):
            raise ValueError('Invalid lineage launch claim')
        reason = claim['reason']
        if reason is not None and (claim['state'] != 'paused_terminal' or not isinstance(reason, str)
                                   or not reason.strip() or len(reason) > 600):
            raise ValueError('Invalid lineage claim reason')
    return value


@contextmanager
def exclusive_lock(path: Path, *, create=False, wait=False, timeout=0.0):
    """Hold an exclusive flock; `timeout` bounds retries of a non-blocking attempt."""
    flags = os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC | (os.O_CREAT if create else 0)
    with os.fdopen(os.open(path, flags, 0o600), 'rb+') as lock:
        if not stat.S_ISREG(os.fstat(lock.fileno()).st_mode):
            raise ValueError(f'{path}: expected a regular lock file')
        deadline = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError as exc:
                if wait or time.monotonic() >= deadline:
                    raise ValueError(f'{path}: an active process holds the lock') from exc
                time.sleep(0.05)
        yield lock


SUPERVISOR_LAUNCH_SCHEMA = 'supervisor-launch/1'
_SUPERVISOR_LAUNCH_FIELDS = frozenset(('schema', 'session', 'claim_id', 'manifest_sha256', 'admission_token_sha256'))


def _validate_supervisor_launch(value: object) -> dict:
    _closed(value, _SUPERVISOR_LAUNCH_FIELDS)
    if (value['schema'] != SUPERVISOR_LAUNCH_SCHEMA or not is_hex32(value['session'])
            or not is_hex32(value['claim_id']) or not is_hex64(value['manifest_sha256'])
            or not is_hex64(value['admission_token_sha256'])):
        raise ValueError('Invalid supervisor launch transaction binding')
    return value


@contextmanager
def hold_supervisor_live(run_dir: Path, binding: dict | None = None):
    """Held by one supervisor for its whole lifetime; recovery refuses while it is held.

    Yields a binder that records the supervisor-owned launch transaction inside the locked file,
    cryptographically binding the active lock holder to its admission release credential."""
    with exclusive_lock(Path(run_dir) / SUPERVISOR_LIVE_LOCK, create=True) as lock:
        def bind(payload: dict) -> None:
            data = (canonical(_validate_supervisor_launch(payload), sort_keys=True) + '\n').encode('utf-8')
            lock.seek(0)
            lock.truncate()
            lock.write(data)
            lock.flush()
            os.fsync(lock.fileno())

        if binding is not None:
            bind(binding)
        yield bind


def supervisor_live(run_dir: Path) -> bool:
    """True while a supervisor holds the lifetime lock of this run directory."""
    path = Path(run_dir) / SUPERVISOR_LIVE_LOCK
    if not boundary._present(path):
        return False
    try:
        with exclusive_lock(path):
            return False
    except ValueError as exc:
        if 'holds the lock' in str(exc):
            return True
        raise


def supervisor_live_binding(run_dir: Path) -> dict | None:
    """Return the validated launch-transaction binding only while a live supervisor holds the lock."""
    path = Path(run_dir) / SUPERVISOR_LIVE_LOCK
    if not supervisor_live(run_dir):
        return None
    try:
        raw = boundary._read_bounded_regular(path, 4096)
        if not raw:
            return None
        return _validate_supervisor_launch(strict_loads(raw))
    except (OSError, ValueError, RecursionError):
        return None


def _mkdir(path: Path):
    if path != path.resolve():
        raise ValueError(f'{path}: expected a canonical lineage directory')
    if not path.exists():
        _mkdir(path.parent)
        path.mkdir(mode=0o700, exist_ok=True)
        boundary.sync_directory(path.parent)


def _binding(claim: dict) -> dict:
    return {f'expected_{field}': claim[field] for field in ('session', 'claim_id', 'manifest_sha256')}


def _claim_in(head: dict, *states: str) -> dict:
    claim = head['claim']
    if claim is not None and claim['state'] == 'paused_terminal':
        raise ValueError('Emergency Pause permanently fenced this lineage (paused_terminal)')
    if claim is None or claim['state'] not in states:
        raise ValueError(f'Lineage requires a claim in state {" or ".join(states)}')
    return claim


class Lineage:
    def __init__(self, runtime: Path, key: str):
        self.runtime = runtime.absolute()
        self.key = _key(key)
        self.path = self.runtime / 'state/lineages' / self.key
        if self.path != self.path.resolve():
            raise ValueError('Lineage path must be canonical and symlink-free')

    @contextmanager
    def locked(self):
        """Take the lineage lock after any required game lock."""
        _mkdir(self.path)
        with exclusive_lock(self.path / 'lineage.lock', create=True, wait=True):
            yield self

    @contextmanager
    def game_locked(self, timeout=0.0):
        game = game_lock_path(self.runtime)
        _mkdir(game.parent)
        with exclusive_lock(game, create=True, timeout=timeout):
            yield self

    @contextmanager
    def paired(self):
        with self.game_locked(), self.locked():
            yield self

    def write_config(self, value: dict) -> str:
        """Freeze the configuration and initialize its genesis head, safely retryable."""
        validate_lineage_config(value)
        curator = value['curator']
        if curator is not None and 'drain_seconds' not in curator:
            value = dict(value, curator=dict(curator, drain_seconds=DEFAULT_DRAIN_SECONDS))
        if value['lineage_key'] != self.key:
            raise ValueError('Config lineage key differs from its directory')
        raw = (canonical(value, sort_keys=True) + '\n').encode()
        digest = hashlib.sha256(raw).hexdigest()
        path = self.path / 'config.json'
        with self.locked():
            if boundary._present(path):
                if hashlib.sha256(boundary._bytes(path)).hexdigest() != digest:
                    raise ValueError('Lineage configuration is already frozen')
                boundary.sync_directory(self.path)
            else:
                if boundary._present(self.path / 'head.json'):
                    raise ValueError('Lineage head is missing its frozen configuration')
                boundary.atomic_sidecar(path, raw, durable=True)
            if boundary._present(self.path / 'head.json'):
                self.read()
            else:
                self._write_head(dict(schema=LINEAGE_HEAD_SCHEMA, lineage_key=self.key, config_sha256=digest,
                                      checkpoint_sha256=None, checkpoint=None, claim=None))
        return digest

    def _read_config(self, head: dict | None) -> dict:
        raw = boundary._bytes(self.path / 'config.json')
        value = validate_lineage_config(strict_loads(raw))
        if value['lineage_key'] != self.key:
            raise ValueError('Config lineage key differs from its directory')
        if head is not None and hashlib.sha256(raw).hexdigest() != head['config_sha256']:
            raise ValueError('Config digest differs from the lineage head')
        return value

    def read_config(self) -> dict:
        if boundary._present(self.path / 'head.json'):
            head, _ = self._read_head()
        else:
            head = None
        return self._read_config(head)

    def _read_head(self) -> tuple[dict, str]:
        raw = boundary._bytes(self.path / 'head.json', 16384)
        head = validate_head(strict_loads(raw))
        if head['lineage_key'] != self.key:
            raise ValueError('Head lineage key differs from its directory')
        return head, hashlib.sha256(raw).hexdigest()

    def read(self) -> tuple[dict, str]:
        """Read the verified head and the digest of its on-disk bytes."""
        head, digest = self._read_head()
        self._read_config(head)
        return head, digest

    def _write_head(self, head: dict) -> dict:
        validate_head(head)
        boundary.atomic_sidecar(self.path / 'head.json', head, replace=True, durable=True)
        return head

    def _begin(self, head, session, manifest_sha256, claim_id, now) -> dict:
        if head['claim'] is not None:
            raise ValueError(f'Lineage already has a {head["claim"]["state"]} launch claim')
        if head['checkpoint'] is not None and session == head['checkpoint']['session']:
            raise ValueError('Cannot launch the checkpoint session again')
        claim = dict(claim_id=uuid4().hex if claim_id is None else claim_id, session=session,
                     manifest_sha256=manifest_sha256, state='starting',
                     started_wall=time.time() if now is None else now, reason=None)
        self._write_head(dict(head, claim=claim))
        return claim

    def begin_launch_claim(self, session, manifest_sha256, *, claim_id=None, now=None) -> dict:
        with self.locked():
            head, _ = self.read()
            return self._begin(head, session, manifest_sha256, claim_id, now)

    def _activate(self, head, session, claim_id, manifest_sha256) -> dict:
        claim = _claim_in(head, 'starting')
        if (claim['session'], claim['claim_id'], claim['manifest_sha256']) != (session, claim_id, manifest_sha256):
            raise ValueError('Launch claim identity mismatch')
        active = dict(claim, state='active')
        self._write_head(dict(head, claim=active))
        return active

    def activate_launch_claim(self, session, claim_id, manifest_sha256) -> dict:
        with self.locked():
            head, _ = self.read()
            return self._activate(head, session, claim_id, manifest_sha256)

    def launch_start_two_phase(self, run_dir, *, session, manifest_sha256, viewer_port, source_commit,
                               claim_id=None, after_starting_hook=None, after_watch_start_hook=None) -> dict:
        run_dir = self._run_directory(run_dir)
        if claim_id is None:
            claim_id = uuid4().hex
        payload = validate_watch_start(dict(schema=WATCH_START_SCHEMA, session=session, claim_id=claim_id,
                                            manifest_sha256=manifest_sha256, viewer_port=viewer_port,
                                            source_commit=source_commit))
        with self.locked():
            head, _ = self.read()
            if any(boundary._present(run_dir / name) for name in (WATCH_START_FILE, WATCH_TERMINAL_FILE)):
                raise ValueError('Launch requires a fresh run directory')
            self._verify_pre_spawn_absence(run_dir)
            manifest = run_dir / 'manifest.json'
            if boundary._present(manifest):
                raw = boundary._bytes(manifest)
                profile = strict_loads(raw)
                expected = dict(key=self.key, config_sha256=head['config_sha256'],
                                parent_checkpoint_sha256=head['checkpoint_sha256'], claim_id=claim_id)
                if (hashlib.sha256(raw).hexdigest() != manifest_sha256
                        or not isinstance(profile, dict) or profile.get('schema') != boundary.MANIFEST_SCHEMA
                        or profile.get('session') != session or profile.get('lineage') != expected
                        or profile.get('source_commit') != source_commit):
                    raise ValueError('Launch manifest does not bind the current lineage and checkpoint')
            self._begin(head, session, manifest_sha256, claim_id, None)
            if after_starting_hook is not None:
                after_starting_hook()
            write_watch_start_atomic(run_dir, payload)
            if after_watch_start_hook is not None:
                after_watch_start_hook()
            starting_head, _ = self.read()
            return self._activate(starting_head, session, claim_id, manifest_sha256)

    @staticmethod
    def _run_directory(run_dir) -> Path:
        run_dir = Path(run_dir).absolute()
        if run_dir != run_dir.resolve() or not run_dir.is_dir():
            raise ValueError('Expected a canonical run directory')
        return run_dir

    @staticmethod
    def _verify_pre_spawn_absence(run_dir: Path) -> None:
        for name in (PAUSE_REQUESTED_FILE, 'session.sqlite3', RECEIPT_FILE):
            if boundary._present(run_dir / name):
                raise ValueError(f'Pre-spawn recovery refused while {name} exists')
        actors = run_dir / 'actors'
        if actors.is_symlink() or list_actor_dirs(run_dir):
            raise ValueError('Pre-spawn recovery refused with actor evidence')

    def recover_pre_spawn_claim(self, run_dir, *, processes_alive_fn) -> dict:
        """Clear a pre-spawn claim only with proof that no supervisor or child is alive."""
        run_dir = self._run_directory(run_dir)
        with self.locked():
            if supervisor_live(run_dir) or processes_alive_fn() is not False:
                raise ValueError('Supervisor, gateway, or children may be running')
            head, _ = self.read()
            claim = _claim_in(head, 'starting', 'active')
            binding = _binding(claim)
            starting = claim['state'] == 'starting'
            terminal_path = run_dir / WATCH_TERMINAL_FILE
            terminal_present = boundary._present(terminal_path)
            if starting or not terminal_present:
                self._verify_pre_spawn_absence(run_dir)
                manifest = run_dir / 'manifest.json'
                if (boundary._present(manifest)
                        and hashlib.sha256(boundary._bytes(manifest)).hexdigest() != claim['manifest_sha256']):
                    raise ValueError('Recovery manifest does not match the claim')
            if starting and not boundary._present(run_dir / WATCH_START_FILE):
                if terminal_present:
                    raise ValueError('Unexpected terminal without watch-start')
                for path in run_dir.glob(f'.{WATCH_START_FILE}.*.tmp'):
                    path.unlink()
                boundary.sync_directory(run_dir)
                self._write_head(dict(head, claim=None))
                return {'action': 'cleared_starting_no_watch_start'}

            outcome = 'cancelled_starting' if starting else 'failed_pre_actor'
            if starting or not terminal_present:
                read_watch_start(run_dir, **binding)
            if not terminal_present:
                terminal = validate_watch_terminal(dict(
                    schema=WATCH_TERMINAL_SCHEMA, session=claim['session'], claim_id=claim['claim_id'],
                    manifest_sha256=claim['manifest_sha256'], outcome=outcome, ended_at=time.time(),
                    receipt_sha256=None, receipt_ref=None, pause_requested=False,
                    reason='supervisor-crashed-starting' if starting else 'supervisor-crashed-pre-spawn',
                ))
                boundary.atomic_sidecar(terminal_path, terminal, replace=True, durable=True)
            terminal, _ = verify_watch_terminal_on_disk(run_dir, **binding)
            if terminal['outcome'] != outcome:
                raise ValueError(f'Pre-spawn recovery requires {outcome} terminal')
            self._write_head(dict(head, claim=None))
            return {'action': outcome}

    def advance_on_closeout(self, run_dir, *, closeout_sha256, save_manifest_sha256, board_tip) -> dict:
        run_dir = self._run_directory(run_dir)
        with self.locked():
            head, _ = self.read()
            claim = _claim_in(head, 'active')
            terminal, receipt = verify_watch_terminal_on_disk(run_dir, **_binding(claim), fsync_dir=True)
            if terminal['outcome'] not in ADVANCE_ELIGIBLE_OUTCOMES:
                raise ValueError(f'Cannot advance from {terminal["outcome"]} terminal')
            if receipt is None:
                raise ValueError('Cannot advance without a verified closeout receipt')
            save_ref = receipt.get('save_evidence_ref')
            if not isinstance(save_ref, dict) or save_ref.get('sha256') != save_manifest_sha256:
                raise ValueError('Checkpoint save digest disagrees with bound receipt')
            boundary._verify_save_manifest(run_dir, receipt)
            snapshots = self.path / 'save-snapshots'
            snapshot_dir = snapshots / save_manifest_sha256
            if not boundary._present(snapshot_dir) or not stat.S_ISDIR(snapshot_dir.lstat().st_mode):
                raise ValueError('Replacement save snapshot is missing or is not a real directory')
            boundary.verify_userdir_digest(snapshot_dir, save_manifest_sha256)
            checkpoint = dict(
                session=claim['session'], parent_checkpoint_sha256=head['checkpoint_sha256'],
                closeout_sha256=closeout_sha256, save_manifest_sha256=save_manifest_sha256, board_tip=board_tip,
            )
            advanced = self._write_head(dict(head, checkpoint=checkpoint, checkpoint_sha256=_sha256(checkpoint), claim=None))
            parent = head['checkpoint']
            if parent is not None and parent['save_manifest_sha256'] != save_manifest_sha256:
                try:
                    self._prune_verified_snapshot(parent['save_manifest_sha256'], save_manifest_sha256)
                except OSError:
                    pass
            return advanced

    def recover_aborted_post_actor(self, run_dir, *, reason: str) -> dict:
        """Archive an aborted userdir, restore its clean parent and release the active claim."""
        run_dir = self._run_directory(run_dir)
        sessions = self.runtime / 'state/computer-sessions'
        boundary._project_path(run_dir, sessions)
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 600:
            raise ValueError('Recovery requires a nonblank reason of at most 600 characters')
        with self.paired():
            head, _ = self.read()
            claim = _claim_in(head, 'active')
            parent = head['checkpoint']
            if parent is None:
                raise ValueError('Aborted recovery requires a clean parent checkpoint')
            profile, digest = boundary._read_profile(run_dir)
            expected_lineage = dict(key=self.key, config_sha256=head['config_sha256'],
                                    parent_checkpoint_sha256=head['checkpoint_sha256'], claim_id=claim['claim_id'])
            if (digest != claim['manifest_sha256'] or profile.get('session') != claim['session']
                    or profile.get('lineage') != expected_lineage):
                raise ValueError('Recovery manifest does not match the active claim and parent checkpoint')
            start = read_watch_start(run_dir, **_binding(claim))
            if start['source_commit'] != profile.get('source_commit'):
                raise ValueError('Recovery watch-start does not match the frozen source commit')
            aborted_sha = self._verify_aborted_custody(run_dir, claim, profile.get('port'), start['viewer_port'])
            save_sha = parent['save_manifest_sha256']
            snapshot = boundary.verified_checkpoint_snapshot(self, parent)
            if parent['board_tip'] is not None:
                boundary.read_lineage_board_commit(self, parent['board_tip'])
            target = profile.get('target')
            if not isinstance(target, dict) or not isinstance(target.get('userdir'), str):
                raise ValueError('Recovery manifest has no prepared userdir')
            userdir = boundary._project_path(boundary.target_userdir(target), self.runtime.parent)
            config = self._read_config(head)
            curator_target = self._prepare_aborted_curator(config, run_dir, profile)
            knowledge_root = curator_target[0].path.parent if curator_target is not None else None
            from tools.campaign_package import verify_userdir_isolated
            verify_userdir_isolated(userdir, root=self.runtime.parent, player_store=profile.get('player_store'),
                                    knowledge_root=knowledge_root, error_cls=ValueError)

            archives = self.path / 'aborted-userdirs'
            recoveries = self.path / 'recoveries'
            _mkdir(archives)
            _mkdir(recoveries)
            boundary.sync_directory(self.path)
            if userdir.parent.stat().st_dev != archives.stat().st_dev:
                raise ValueError('Prepared userdir and aborted-userdirs must share a filesystem')
            archive = archives / claim['session']
            record_path = recoveries / f'{claim["claim_id"]}.json'
            record = dict(schema=LINEAGE_RECOVERY, lineage_key=self.key, claim_id=claim['claim_id'],
                          session=claim['session'], manifest_sha256=digest, reason=reason,
                          terminal_sha256=file_sha256(run_dir / WATCH_TERMINAL_FILE),
                          checkpoint_sha256=head['checkpoint_sha256'], save_manifest_sha256=save_sha,
                          userdir=str(userdir), archived_userdir=str(archive.relative_to(self.path)))
            record_bytes = (canonical(record, sort_keys=True) + '\n').encode()
            recorded = boundary._present(record_path)
            if recorded and boundary._bytes(record_path) != record_bytes:
                raise ValueError('Existing lineage recovery record differs from this recovery')
            self._preflight_aborted_userdir(userdir, archive, save_sha, aborted_sha, recorded)
            if recorded:
                boundary.sync_directory(recoveries)
            else:
                boundary.atomic_sidecar(record_path, record_bytes, durable=True)
            if curator_target is not None:
                from contextlib import ExitStack
                from harness.curator import gate
                from harness.curator.knowledge import KnowledgeError
                repo, target_version, lineage_label = curator_target
                curator_done_path = recoveries / f'{claim["claim_id"]}.curator-done.json'
                with ExitStack() as stack:
                    try:
                        stack.enter_context(gate.hold_repository_lock(repo))
                    except KnowledgeError as exc:
                        raise ValueError(f'Curator recovery lock failed: {exc}') from exc
                    if boundary._present(curator_done_path):
                        done = boundary.read_json_object(curator_done_path, 'lineage-recovery-curator-done/1')
                        expected_keys = {
                            'schema', 'claim_id', 'session', 'target_version',
                            'restored_version', 'restored_commit', 'status',
                        }
                        if (set(done) != expected_keys
                                or done['claim_id'] != claim['claim_id']
                                or done['session'] != claim['session']
                                or done['target_version'] != target_version):
                            raise ValueError('Existing curator recovery completion record differs from this claim')
                        try:
                            gate.verify_recovery_tag(
                                repo, done['restored_version'], done['restored_commit'],
                                claim['claim_id'], status=done['status'], session_id=claim['session'],
                                _locked=True,
                            )
                        except KnowledgeError as exc:
                            raise ValueError(f'Curator recovery completion verification failed: {exc}') from exc
                        boundary.sync_directory(recoveries)
                    else:
                        restored_version, restored_commit, status = self._execute_aborted_curator_restore(
                            repo, target_version, claim['session'], lineage_label, claim['claim_id'],
                            _locked=True,
                        )
                        curator_done_payload = (canonical(dict(
                            schema='lineage-recovery-curator-done/1',
                            claim_id=claim['claim_id'],
                            session=claim['session'],
                            target_version=target_version,
                            restored_version=restored_version,
                            restored_commit=restored_commit,
                            status=status,
                        ), sort_keys=True) + '\n').encode()
                        boundary.atomic_sidecar(curator_done_path, curator_done_payload, durable=True)
                    self._restore_aborted_userdir(userdir, archive, snapshot, save_sha, aborted_sha, False)
                    self._reclaim_speculative_snapshot(aborted_sha, save_sha)
                    self._write_head(dict(head, claim=None))
            else:
                self._restore_aborted_userdir(userdir, archive, snapshot, save_sha, aborted_sha, False)
                self._reclaim_speculative_snapshot(aborted_sha, save_sha)
                self._write_head(dict(head, claim=None))
            return dict(action='recovered_aborted', **record)

    def _prune_verified_snapshot(self, expected_sha: str, keep_sha: str) -> None:
        """Prune a retired/speculative snapshot directory only when its contents still match its expected digest."""
        if expected_sha == keep_sha:
            return
        snapshots = self.path / 'save-snapshots'
        candidate = snapshots / expected_sha
        if not boundary._present(candidate) or snapshots != snapshots.resolve():
            return
        if not stat.S_ISDIR(candidate.lstat().st_mode):
            return
        try:
            boundary.verify_userdir_digest(candidate, expected_sha)
        except (OSError, ValueError):
            return
        shutil.rmtree(candidate)
        boundary.sync_directory(snapshots)

    def _reclaim_speculative_snapshot(self, aborted_sha: str, save_sha: str) -> None:
        """Remove any speculative snapshot captured for the failed admission's digest once its archive is verified."""
        self._prune_verified_snapshot(aborted_sha, save_sha)

    def verify_knowledge_not_invalidated(self, run_dir: Path, config: dict) -> None:
        """Verify frozen package knowledge was not rolled back or invalidated by an aborted-session recovery."""
        delivered_path = run_dir / 'delivered-knowledge.json'
        if delivered_path.is_symlink() or not delivered_path.is_file():
            raise ValueError('Launch requires the frozen delivered-knowledge.json')

        from harness.curator.gate import _tagged_recovery_claim, _tagged_trace_sessions
        from harness.curator.knowledge import (
            KnowledgeError, Repository, parse_records, read_recovered_sessions, read_recovery_in_progress,
            recovery_invalidated_sessions, recovery_invalidated_versions, tagged_restore,
        )
        from harness.player.contracts import PlayerError
        from harness.player.knowledge import Knowledge
        from tools.curator_host import live_runner

        try:
            delivered = Knowledge(delivered_path).value
        except (OSError, ValueError, RecursionError, PlayerError) as exc:
            raise ValueError(f'Frozen delivered-knowledge.json is invalid: {exc}') from exc

        delivered_version = delivered.get('version')
        curator = config.get('curator')
        if curator is None:
            if delivered_version is None:
                return
            knowledge_base = self.runtime / 'state' / 'knowledge'
            if not knowledge_base.is_dir():
                raise ValueError(
                    f'Frozen knowledge version {delivered_version} cannot be verified: '
                    f'no live curator repository root at {knowledge_base}'
                )
            delivered_commit = delivered.get('commit')
            delivered_repo_id = delivered.get('repository_id')
            matched_repo = False
            for git_dir in sorted(knowledge_base.rglob('.git')):
                if not git_dir.is_dir() or git_dir.is_symlink():
                    continue
                repo_dir = git_dir.parent
                if not repo_dir.parent.is_relative_to(knowledge_base):
                    continue
                repo = Repository(repo_dir.parent, repo_dir.name)
                try:
                    tags = repo._tags()
                    if 'v0' not in tags or repo.tag_commit('v0') != delivered_repo_id:
                        continue
                    if delivered_version not in tags or repo.tag_commit(delivered_version) != delivered_commit:
                        continue
                except KnowledgeError:
                    continue
                snapshots = repo.snapshots()
                matched_repo = True
                in_progress = read_recovery_in_progress(repo.state)
                if in_progress is not None:
                    raise ValueError(
                        f'aborted-session recovery rollback for session {in_progress["session_id"]} '
                        'is still in progress'
                    )
                invalidated = recovery_invalidated_versions(snapshots)
                if delivered_version in invalidated:
                    raise ValueError(
                        f'Frozen knowledge version {delivered_version} was invalidated by '
                        f'aborted-session recovery {invalidated[delivered_version]}'
                    )
                repo_recovered = {
                    **read_recovered_sessions(repo.state),
                    **recovery_invalidated_sessions(snapshots),
                }
                if repo_recovered:
                    if int(delivered_version[1:]) >= 1:
                        msg_bytes = snapshots.commit_message(delivered_version).encode('utf-8')
                        trace_sessions = _tagged_trace_sessions(msg_bytes) or []
                        for sid in repo_recovered:
                            if sid in trace_sessions:
                                raise ValueError(
                                    f'Frozen knowledge version {delivered_version} attributes publication '
                                    f'to recovered aborted session {sid}'
                                )
                    snap = snapshots[delivered_version]
                    prov = strict_loads(snap['provenance.json'].decode('utf-8'))
                    prov_frames = (prov.get('frames') or {}) if isinstance(prov, dict) else {}
                    for frame_id in prov_frames:
                        if isinstance(frame_id, str):
                            for sid in repo_recovered:
                                if frame_id.startswith(f'{sid}-'):
                                    raise ValueError(
                                        f'Frozen knowledge version {delivered_version} contains frame provenance '
                                        f'from recovered aborted session {sid}'
                                    )
                    for row in parse_records(snap['facts.jsonl']):
                        if row.get('record') != 'fact':
                            continue
                        if row.get('published_in') in invalidated:
                            raise ValueError(
                                f'Frozen knowledge version {delivered_version} contains fact from '
                                f'recovery-invalidated version {row.get("published_in")}'
                            )
                        for citation in row.get('citations') or ():
                            if isinstance(citation, str):
                                for sid in repo_recovered:
                                    if citation.startswith(f'{sid}-'):
                                        raise ValueError(
                                            f'Frozen knowledge version {delivered_version} cites '
                                            f'recovered aborted session {sid}'
                                        )
            if not matched_repo:
                raise ValueError(
                    f'Frozen knowledge version {delivered_version} ({delivered_commit}) was not found '
                    f'in any live curator repository under {knowledge_base}'
                )
            return

        curator_cfg_path = run_dir / 'curator-runner-config.json'
        if curator_cfg_path.is_symlink() or not curator_cfg_path.is_file():
            raise ValueError('Launch requires the frozen curator-runner-config.json')

        done_records: list[dict] = []
        done_expected_keys = {
            'schema', 'claim_id', 'session', 'target_version',
            'restored_version', 'restored_commit', 'status',
        }
        recoveries = self.path / 'recoveries'
        if boundary._present(recoveries):
            if recoveries.is_symlink() or not recoveries.is_dir():
                raise ValueError('Lineage recoveries path is not a regular directory')
            seen_done: set[str] = set()
            for entry in sorted(recoveries.iterdir()):
                if entry.name.startswith('.') or not entry.name.endswith('.json'):
                    continue
                if entry.name.endswith('.curator-done.json'):
                    done = boundary.read_json_object(entry, 'lineage-recovery-curator-done/1')
                    if set(done) != done_expected_keys or done['status'] not in ('published', 'unchanged'):
                        raise ValueError(f'Invalid curator recovery completion record {entry.name}')
                    if done['claim_id'] not in seen_done:
                        done_records.append(done)
                        seen_done.add(done['claim_id'])
                    continue
                rec = boundary.read_json_object(entry, LINEAGE_RECOVERY)
                claim_id = rec.get('claim_id')
                session_id = rec.get('session')
                if not is_hex32(claim_id) or not is_hex32(session_id):
                    raise ValueError(f'Invalid lineage recovery record {entry.name}')
                done_path = recoveries / f'{claim_id}.curator-done.json'
                if not boundary._present(done_path):
                    raise ValueError(f'Missing curator recovery completion record for claim {claim_id}')
                done = boundary.read_json_object(done_path, 'lineage-recovery-curator-done/1')
                if (set(done) != done_expected_keys
                        or done['claim_id'] != claim_id
                        or done['session'] != session_id
                        or done['status'] not in ('published', 'unchanged')):
                    raise ValueError(f'Curator recovery completion record disagrees with recovery {claim_id}')
                if claim_id not in seen_done:
                    done_records.append(done)
                    seen_done.add(claim_id)

        delivered_version = delivered.get('version')
        curator_cfg = live_runner.read_config(curator_cfg_path, self.runtime)
        repo = Repository(curator_cfg['knowledge_root'], curator_cfg['binding_id'])
        in_progress = read_recovery_in_progress(repo.state)
        if in_progress is not None:
            raise ValueError(
                f'aborted-session recovery rollback for session {in_progress["session_id"]} is still in progress'
            )
        if delivered_version is None and not done_records:
            return
        if 'v0' not in repo._tags():
            raise ValueError('Curator repository is missing required v0 tag')
        snapshots = repo.snapshots()

        aborted_sessions: set[str] = set()
        for done in done_records:
            aborted_sessions.add(done['session'])
            restored_ver = done['restored_version']
            if restored_ver not in snapshots or snapshots.commit(restored_ver) != done['restored_commit']:
                raise ValueError(f'Curator recovery completion tag {restored_ver!r} disagrees with repository')
            if done['status'] == 'published':
                msg_bytes = snapshots.commit_message(restored_ver).encode('utf-8')
                effective_target, restore_rec = tagged_restore(msg_bytes)
                if (effective_target is None or restore_rec is None
                        or _tagged_recovery_claim(msg_bytes) != done['claim_id']):
                    raise ValueError(f'Curator recovery completion tag {restored_ver!r} lacks matching recovery metadata')
                if (delivered_version is not None
                        and int(effective_target[1:]) < int(delivered_version[1:]) < int(restored_ver[1:])):
                    raise ValueError(
                        f'Frozen knowledge version {delivered_version} was invalidated by '
                        f'lineage recovery {done["claim_id"]} ({restored_ver})'
                    )

        if delivered_version is None:
            return
        if delivered_version not in snapshots:
            raise ValueError(f'Frozen knowledge version {delivered_version} is missing from repository')
        if delivered.get('commit') != snapshots.commit(delivered_version):
            raise ValueError(f'Frozen knowledge commit for {delivered_version} disagrees with repository')
        invalidated = recovery_invalidated_versions(snapshots)
        if delivered_version in invalidated:
            raise ValueError(
                f'Frozen knowledge version {delivered_version} was invalidated by '
                f'aborted-session recovery {invalidated[delivered_version]}'
            )
        aborted_sessions.update(read_recovered_sessions(repo.state))
        aborted_sessions.update(recovery_invalidated_sessions(snapshots))
        if aborted_sessions:
            if int(delivered_version[1:]) >= 1:
                msg_bytes = snapshots.commit_message(delivered_version).encode('utf-8')
                trace_sessions = _tagged_trace_sessions(msg_bytes) or []
                for sid in aborted_sessions:
                    if sid in trace_sessions:
                        raise ValueError(
                            f'Frozen knowledge version {delivered_version} attributes publication '
                            f'to recovered aborted session {sid}'
                        )
            snap = snapshots[delivered_version]
            prov = strict_loads(snap['provenance.json'].decode('utf-8'))
            prov_frames = (prov.get('frames') or {}) if isinstance(prov, dict) else {}
            for frame_id in prov_frames:
                if isinstance(frame_id, str):
                    for sid in aborted_sessions:
                        if frame_id.startswith(f'{sid}-'):
                            raise ValueError(
                                f'Frozen knowledge version {delivered_version} contains frame provenance from '
                                f'recovered aborted session {sid}'
                            )
            for row in parse_records(snap['facts.jsonl']):
                if row.get('record') != 'fact':
                    continue
                if row.get('published_in') in invalidated:
                    raise ValueError(
                        f'Frozen knowledge version {delivered_version} contains fact from '
                        f'recovery-invalidated version {row.get("published_in")}'
                    )
                for citation in row.get('citations') or ():
                    if isinstance(citation, str):
                        for sid in aborted_sessions:
                            if citation.startswith(f'{sid}-'):
                                raise ValueError(
                                    f'Frozen knowledge version {delivered_version} cites '
                                    f'recovered aborted session {sid}'
                                )

    def _prepare_aborted_curator(self, config: dict, run_dir: Path, profile: dict):
        curator = config.get('curator')
        if curator is None:
            return None
        curator_cfg_path = run_dir / 'curator-runner-config.json'
        if curator_cfg_path.is_symlink() or not curator_cfg_path.is_file():
            raise ValueError('Recovery requires the frozen curator-runner-config.json')
        if file_sha256(curator_cfg_path) != curator.get('config_sha256'):
            raise ValueError('Frozen curator-runner-config.json disagrees with lineage configuration')
        delivered_path = run_dir / 'delivered-knowledge.json'
        if delivered_path.is_symlink() or not delivered_path.is_file():
            raise ValueError('Recovery requires the frozen delivered-knowledge.json')
        files = profile.get('files')
        if not isinstance(files, dict) or files.get('delivered-knowledge.json') != file_sha256(delivered_path):
            raise ValueError('Frozen delivered-knowledge.json disagrees with recovery manifest')
        from harness.player.contracts import PlayerError
        from harness.player.knowledge import Knowledge

        try:
            delivered = Knowledge(delivered_path).value
        except (OSError, ValueError, RecursionError, PlayerError) as exc:
            raise ValueError(f'Frozen delivered-knowledge.json is invalid: {exc}') from exc

        from harness.curator.knowledge import Repository
        from tools.curator_host import live_runner

        curator_cfg = live_runner.read_config(curator_cfg_path, self.runtime)
        repo = Repository(curator_cfg['knowledge_root'], curator_cfg['binding_id'])
        if 'v0' not in repo._tags():
            raise ValueError('Curator repository is missing required v0 tag for configured curator recovery')
        target = delivered.get('version') or 'v0'
        if not isinstance(target, str) or target not in repo._tags():
            raise ValueError(f'Pre-aborted curator version {target!r} is missing from repository')
        if delivered.get('version') is not None and repo.tag_commit(target) != delivered.get('commit'):
            raise ValueError('Curator target commit disagrees with frozen delivered-knowledge.json')
        lineage_label = (profile.get('labels') or {}).get('lineage')
        return repo, target, lineage_label

    @staticmethod
    def _execute_aborted_curator_restore(
        repo, target: str, session_id: str, lineage_label: str | None, claim_id: str,
        *, _locked: bool = False,
    ) -> tuple[str, str, str]:
        from harness.curator import gate
        from harness.curator.knowledge import KnowledgeError

        try:
            verdict = gate.restore_aborted_session(
                repo, target=target, session_id=session_id, lineage=lineage_label, claim_id=claim_id,
                _locked=_locked,
            )
            status = verdict.get('status')
            if status not in ('published', 'unchanged'):
                raise ValueError(f'Curator rollback failed: {verdict.get("diagnostics")}')
            version = verdict.get('version')
            if not isinstance(version, str):
                raise ValueError('Curator rollback did not report a published version')
            return version, repo.tag_commit(version), status
        except KnowledgeError as exc:
            raise ValueError(f'Curator rollback failed: {exc}') from exc

    @staticmethod
    def _preflight_aborted_userdir(userdir, archive, save_sha, aborted_sha, recorded):
        archived = boundary._present(archive)
        if archived and not recorded:
            raise ValueError('Pre-existing aborted userdir archive requires a matching recovery intent')
        if archived and not stat.S_ISDIR(archive.lstat().st_mode):
            raise ValueError('Aborted userdir archive must be a real directory')
        if archived:
            boundary.verify_userdir_digest(archive, aborted_sha)
        live = boundary._present(userdir)
        if archived:
            if live:
                if not stat.S_ISDIR(userdir.lstat().st_mode):
                    raise ValueError('Restored userdir is not a real directory')
                boundary.verify_userdir_digest(userdir, save_sha)
            return
        if not (live and stat.S_ISDIR(userdir.lstat().st_mode)):
            raise ValueError('Aborted userdir is missing or is not a real directory')
        boundary.verify_userdir_digest(userdir, aborted_sha)

    @staticmethod
    def _verify_aborted_custody(run_dir, claim, gateway_port, viewer_port):
        if type(gateway_port) is not int or not 0 < gateway_port < 65536:
            raise ValueError('Recovery manifest has no valid gateway port')
        if supervisor_live(run_dir) or any(boundary._port_listening(port) for port in (gateway_port, viewer_port)):
            raise ValueError('Cannot recover while the supervisor, gateway or viewer may be live')
        process_path = run_dir / 'native-process.json'
        if boundary._present(process_path):
            process = boundary.read_json_object(process_path, 'computer-process/1')
            pgid = process.get('pgid')
            if process.get('session') != claim['session'] or type(pgid) is not int or not 1 < pgid < 2**31:
                raise ValueError('Invalid native process evidence for recovery')
            if group_alive(pgid):
                raise ValueError('Cannot recover while the native process group is live')
        terminal, receipt = verify_watch_terminal_on_disk(run_dir, **_binding(claim), fsync_dir=True)
        if terminal['outcome'] != 'failed_post_actor' or terminal['pause_requested'] is not False:
            raise ValueError('Recovery requires a non-Pause failed_post_actor terminal')
        from harness.contracts import CAMPAIGN_RECEIPT
        custody = receipt.get('custody') if receipt is not None else None
        if (receipt is None or receipt.get('schema') != CAMPAIGN_RECEIPT
                or set(receipt) != boundary.RECEIPT_FIELDS
                or receipt.get('session') != claim['session']
                or receipt.get('manifest_sha256') != claim['manifest_sha256']
                or receipt.get('outcome') not in boundary.CUSTODIAN_RECEIPT_OUTCOMES
                or receipt.get('pause') is not False or not isinstance(custody, dict)
                or any(custody.get(fact) is not True for fact in
                       ('native_absence_verified', 'input_authority_revoked', 'deciding_hosts_quiescent'))):
            raise ValueError('Recovery requires a bound non-Pause receipt with verified custody')
        diagnostics = boundary.read_json_object(run_dir / 'native-diagnostics.json', NATIVE_DIAGNOSTICS_SCHEMA)
        _closed(diagnostics, {
            'schema', 'session', 'first_fence', 'automatic_fence_pause_id',
            'native_cleanup', 'native_takeover_free_through_exit', 'aborted_userdir_sha256',
        })
        fence = diagnostics['first_fence']
        if diagnostics['session'] != claim['session']:
            raise ValueError('Invalid native diagnostics for recovery')
        cleanup = diagnostics['native_cleanup']
        if (not isinstance(cleanup, dict)
                or set(cleanup) != {
                    'native_returncode', 'native_signals', 'normal_exit_zero_before_forced_signal',
                    'process_absent', 'group_absent', 'channel_cleanup_error', 'before_unlock_error',
                }):
            raise ValueError('Recovery requires positive native shutdown proof without Pause or takeover')
        rc = cleanup['native_returncode']
        signals = cleanup['native_signals']
        normal_before = cleanup['normal_exit_zero_before_forced_signal']
        if (type(rc) is not int
                or not isinstance(signals, list)
                or any(type(sig) is not str or sig not in {'SIGTERM', 'SIGKILL'} for sig in signals)
                or len(signals) != len(set(signals))
                or type(normal_before) is not bool
                or (normal_before and rc != 0)
                or cleanup['process_absent'] is not True or cleanup['group_absent'] is not True
                or cleanup['channel_cleanup_error'] is not None or cleanup['before_unlock_error'] is not None):
            raise ValueError('Recovery requires positive native shutdown proof without Pause or takeover')
        auto_pause_id = diagnostics['automatic_fence_pause_id']
        if auto_pause_id is not None and not is_hex32(auto_pause_id):
            raise ValueError('Invalid automatic fence pause ID in native diagnostics')
        if (not non_takeover_fence(fence) or diagnostics['native_takeover_free_through_exit'] is not True
                or not stage_takeover_free_through_exit(run_dir, claim['session'], allowed_pause_id=auto_pause_id)):
            raise ValueError('Recovery requires positive native shutdown proof without Pause or takeover')
        aborted_sha = diagnostics.get('aborted_userdir_sha256')
        save_ref = receipt.get('save_evidence_ref')
        if (not is_hex64(aborted_sha) or not isinstance(save_ref, dict)
                or save_ref.get('sha256') != aborted_sha):
            raise ValueError('Recovery requires a bound aborted userdir digest')
        boundary._verify_save_manifest(run_dir, receipt)
        return aborted_sha

    @staticmethod
    def _restore_aborted_userdir(userdir, archive, snapshot, save_sha, aborted_sha, recorded):
        archived = boundary._present(archive)
        if archived and not stat.S_ISDIR(archive.lstat().st_mode):
            raise ValueError('Aborted userdir archive must be a real directory')
        if archived:
            boundary.verify_userdir_digest(archive, aborted_sha)
        live = boundary._present(userdir)
        if recorded and not (archived and live):
            raise ValueError('Recorded recovery is missing its archive or restored userdir')
        if not archived or not live:
            if not archived and not (live and stat.S_ISDIR(userdir.lstat().st_mode)):
                raise ValueError('Aborted userdir is missing or is not a real directory')
            with boundary.staged_userdir(snapshot, archive.with_name(f'.stage-{archive.name}'), save_sha) as stage:
                if not archived:
                    boundary.verify_userdir_digest(userdir, aborted_sha)
                    boundary.sync_tree(userdir)
                    userdir.rename(archive)
                boundary.sync_directory(archive.parent)
                boundary.sync_directory(userdir.parent)
                # Re-verify the archived tree after rename and before installing the parent
                # so a concurrent edit during sync_tree preserves the edited tree at `archive`
                # and never installs the parent or clears the claim.
                boundary.verify_userdir_digest(archive, aborted_sha)
                stage.rename(userdir)
        boundary.sync_directory(archive.parent)
        boundary.sync_directory(userdir.parent)
        boundary.verify_userdir_digest(archive, aborted_sha)
        boundary.verify_userdir_digest(userdir, save_sha)

    def abandon_pre_actor(self, run_dir) -> dict:
        run_dir = self._run_directory(run_dir)
        with self.locked():
            head, _ = self.read()
            claim = _claim_in(head, 'active')
            terminal, _ = verify_watch_terminal_on_disk(run_dir, **_binding(claim))
            if terminal['outcome'] != 'failed_pre_actor':
                raise ValueError('Abandon requires failed_pre_actor terminal')
            return self._write_head(dict(head, claim=None))

    def record_paused_terminal(self, run_dir, *, reason=None) -> dict:
        """Persist the supervisor's winning Pause decision, including sidecar failure paths."""
        run_dir = self._run_directory(run_dir)
        with self.locked():
            head, _ = self.read()
            claim = head['claim']
            if claim is None:
                raise ValueError('Pause requires an existing launch claim')
            binding = _binding(claim)
            if boundary._present(run_dir / WATCH_START_FILE):
                read_watch_start(run_dir, **binding)
            if boundary._present(run_dir / WATCH_TERMINAL_FILE):
                terminal, _ = verify_watch_terminal_on_disk(run_dir, **binding)
                if terminal['outcome'] != 'paused':
                    raise ValueError('Cannot record Pause over an existing non-Pause terminal')
                if reason is None:
                    reason = terminal['reason']
            if claim['state'] == 'paused_terminal':
                boundary.sync_directory(self.path)
                return head
            return self._write_head(dict(head, claim=dict(claim, state='paused_terminal', reason=reason)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    key = commands.add_parser('key')
    key.add_argument('--world', required=True)
    key.add_argument('--lineage', required=True)
    args = parser.parse_args(argv)
    print(lineage_key(args.world, args.lineage))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
