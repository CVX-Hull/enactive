"""Durable lineage configuration, launch authority, and clean checkpoints."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import os
from pathlib import Path
import re
import stat
import time
from uuid import uuid4

from harness.contracts import valid_world_label
from harness.computer.protocol import validate_storage_policy
from harness.jsonio import canonical, strict_loads
from harness.prepared_app import game_lock_path
from harness.watch_terminal import (
    ADVANCE_ELIGIBLE_OUTCOMES, OPERATIONAL_NOTES_HEAD_SCHEMA, PAUSE_REQUESTED_FILE,
    RECEIPT_FILE, WATCH_START_FILE, WATCH_START_SCHEMA, WATCH_TERMINAL_FILE,
    WATCH_TERMINAL_SCHEMA, is_hex32, is_hex64, list_actor_dirs, read_watch_start,
    validate_operational_notes_head, validate_watch_start, validate_watch_terminal,
    verify_watch_terminal_on_disk, write_watch_start_atomic,
)
from tools import campaign_resume as boundary

LINEAGE_HEAD_SCHEMA = 'lineage-head/3'
LINEAGE_CONFIG_SCHEMA = 'lineage-config/2'
SUPERVISOR_LIVE_LOCK = 'supervisor-live.lock'
NOTES_HEAD_SCHEMA = OPERATIONAL_NOTES_HEAD_SCHEMA
DEFAULT_DRAIN_SECONDS = 420
_CONFIG_FIELDS = {
    'schema', 'lineage_key', 'world', 'live_knowledge_updates', 'curator',
    'persistence', 'storage', 'recovery', 'finish_up',
}
_HEAD_FIELDS = {'schema', 'lineage_key', 'config_sha256', 'checkpoint_sha256', 'checkpoint', 'claim'}
_CHECKPOINT_FIELDS = {
    'session', 'parent_checkpoint_sha256', 'closeout_sha256', 'save_manifest_sha256',
    'board_tip', 'knowledge_commit', 'notes_tip', 'source_catalog_tip',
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
    for field in ('curator', 'persistence', 'recovery'):
        optional = field == 'curator'
        if not isinstance(value[field], dict) and not (optional and value[field] is None):
            raise ValueError(f'Invalid lineage {field} settings')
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
        for field in _CHECKPOINT_FIELDS - {'session', 'closeout_sha256', 'save_manifest_sha256', 'board_tip'}:
            if checkpoint[field] is not None and not is_hex64(checkpoint[field]):
                raise ValueError(f'Invalid checkpoint {field}')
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
        yield


@contextmanager
def hold_supervisor_live(run_dir: Path):
    """Held by one supervisor for its whole lifetime; recovery refuses while it is held."""
    with exclusive_lock(Path(run_dir) / SUPERVISOR_LIVE_LOCK, create=True):
        yield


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
        self.path = self.runtime / 'lineages' / self.key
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
                        or profile.get('source_commit', source_commit) != source_commit):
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

    def advance_on_closeout(self, run_dir, *, closeout_sha256, save_manifest_sha256, board_tip=None,
                            knowledge_commit=None, source_catalog_tip=None) -> dict:
        run_dir = self._run_directory(run_dir)
        with self.locked():
            head, _ = self.read()
            claim = _claim_in(head, 'active')
            terminal, _ = verify_watch_terminal_on_disk(run_dir, **_binding(claim), fsync_dir=True)
            if terminal['outcome'] not in ADVANCE_ELIGIBLE_OUTCOMES:
                raise ValueError(f'Cannot advance from {terminal["outcome"]} terminal')
            parent = head['checkpoint']
            notes = self._claim_notes(head, claim)
            checkpoint = dict(
                session=claim['session'], parent_checkpoint_sha256=head['checkpoint_sha256'],
                closeout_sha256=closeout_sha256, save_manifest_sha256=save_manifest_sha256,
                board_tip=board_tip, knowledge_commit=knowledge_commit, source_catalog_tip=source_catalog_tip,
                notes_tip=notes['notes_sha256'] if notes is not None else parent['notes_tip'] if parent else None,
            )
            return self._write_head(dict(head, checkpoint=checkpoint, checkpoint_sha256=_sha256(checkpoint), claim=None))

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

    def read_notes_head(self) -> dict | None:
        path = self.path / 'notes-head.json'
        if not boundary._present(path):
            return None
        notes = validate_operational_notes_head(boundary.read_json_object(path, limit=4096))
        if notes['lineage_key'] != self.key:
            raise ValueError('Notes pointer lineage key mismatch')
        return notes

    def _claim_notes(self, head, claim) -> dict | None:
        notes = self.read_notes_head()
        if notes is None or (notes['session_id'], notes['claim_id']) != (claim['session'], claim['claim_id']):
            return None
        if notes['parent_checkpoint_sha256'] != head['checkpoint_sha256']:
            raise ValueError('Notes pointer parent checkpoint mismatch')
        return notes

    def publish_operational_notes(
        self, *, session_id: str, claim_id: str, parent_checkpoint_sha256: str | None,
        notes_base: str | None, expected_cursor: int, pinned_inputs_sha256: str,
        new_notes_sha256: str, new_notes_cursor: int, expected_pinned_inputs_sha256: str,
    ) -> dict:
        with self.locked():
            head, _ = self.read()
            claim = _claim_in(head, 'active')
            if (session_id, claim_id, parent_checkpoint_sha256) != (
                    claim['session'], claim['claim_id'], head['checkpoint_sha256']):
                raise ValueError('Operational Notes CAS session, claim or parent checkpoint mismatch')
            current = self._claim_notes(head, claim)
            parent = head['checkpoint']
            base = current['notes_sha256'] if current else parent['notes_tip'] if parent else None
            cursor = current['notes_cursor'] if current else 0
            if notes_base != base or type(expected_cursor) is not int or expected_cursor != cursor:
                raise ValueError('Operational Notes CAS base or cursor mismatch')
            if type(new_notes_cursor) is not int or new_notes_cursor <= cursor:
                raise ValueError('Operational Notes cursor must advance')
            if (pinned_inputs_sha256 != expected_pinned_inputs_sha256
                    or current is not None and current['pinned_inputs_sha256'] != expected_pinned_inputs_sha256):
                raise ValueError('Operational Notes CAS pinned inputs mismatch')
            notes = validate_operational_notes_head(dict(
                schema=NOTES_HEAD_SCHEMA, lineage_key=self.key, session_id=session_id, claim_id=claim_id,
                parent_checkpoint_sha256=parent_checkpoint_sha256, notes_sha256=new_notes_sha256,
                notes_cursor=new_notes_cursor, pinned_inputs_sha256=pinned_inputs_sha256,
            ))
            boundary.atomic_sidecar(self.path / 'notes-head.json', notes, replace=True, durable=True)
            return notes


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
