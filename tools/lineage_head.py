"""Atomic clean-checkpoint lineage heads and explicit offline conversion."""
from __future__ import annotations

import argparse
from contextlib import closing, contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
import stat
import subprocess
import time
from uuid import uuid4

from harness.curator import operational_notes
from harness.curator.knowledge import SCHEMA as KNOWLEDGE_SCHEMA, Repository
from harness.evaluation.core.sources import DRIVER_SCHEMA, HOST_SCHEMA, MANIFEST_SCHEMA, RECEIPT_SCHEMA, EvaluationError
from harness.jsonio import canonical, file_sha256, strict_loads
from harness.player.source_index import SOURCE_INDEX_SCHEMA
from harness.prepared_app import game_lock_path
from tools import campaign_resume as boundary
from tools import source_index, spend_authorization

SCHEMA = 'lineage-head/1'
REF_SCHEMA = 'lineage-head-ref/1'
MODES = frozenset(('native-exit-zero', 'save-to-title'))
CONTRACTS = dict(campaign_run=MANIFEST_SCHEMA, player_driver=DRIVER_SCHEMA, campaign_receipt=RECEIPT_SCHEMA,
                 player_host=HOST_SCHEMA, working_state='player-working-state/1', source_index=SOURCE_INDEX_SCHEMA,
                 curator_knowledge=KNOWLEDGE_SCHEMA)
RUN_FIELDS = {'session', 'run_path', 'manifest_sha256', 'receipt_sha256', 'watch_terminal_sha256', 'persistence_mode'}
CHECKPOINT_FIELDS = {'userdir_fingerprint_path', 'userdir_relpath', 'entries_sha256', 'file_count', 'total_bytes',
                     'receipt_sha256'}
BOARD_FIELDS = {'working_state_sha256', 'provenance_sha256'}
REF_FIELDS = {'schema', 'lineage_key', 'sequence', 'head_sha256', 'predecessor_session', 'persistence_mode',
              'claim_id', 'working_state_sha256'}


def lineage_key(world: str, lineage: str) -> str:
    if any(not isinstance(label, str) or not label.strip() for label in (world, lineage)):
        raise ValueError('A lineage requires nonempty world and lineage labels')
    return hashlib.sha256(canonical([world, lineage]).encode()).hexdigest()[:32]


def _closed(value, fields):
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError('Invalid closed lineage fields: ' + ', '.join(sorted(fields)))


def _digest(value, length=64):
    if not boundary._hex(value, length):
        raise ValueError('Invalid lineage digest or identity')
    return value


def _integer(value, minimum=1):
    if type(value) is not int or value < minimum:
        raise ValueError('Invalid lineage ordinal or count')
    return value


def _relative(value):
    if not isinstance(value, str) or '\\' in value or '\x00' in value:
        raise ValueError('Invalid project-relative lineage path')
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or '..' in path.parts or path.as_posix() != value:
        raise ValueError('Invalid project-relative lineage path')
    return path


def _project_runtime_path(value):
    path = _relative(value)
    if len(path.parts) < 2 or path.parts[0] != '.runtime':
        raise ValueError('Lineage path must be inside the project runtime')
    return path


def validate_ref(value, *, world, lineage):
    _closed(value, REF_FIELDS)
    if value['schema'] != REF_SCHEMA or value['lineage_key'] != lineage_key(world, lineage):
        raise ValueError('Lineage head reference differs from package labels or schema')
    _integer(value['sequence'])
    _digest(value['claim_id'], 32)
    _digest(value['predecessor_session'], 32)
    _digest(value['head_sha256'])
    _digest(value['working_state_sha256'])
    if value['persistence_mode'] not in MODES:
        raise ValueError('Invalid lineage persistence mode')


def validate_head(value, *, current=True):
    _closed(value, {'schema', 'world', 'lineage', 'lineage_key', 'generation', 'sequence', 'previous_sha256',
                    'admission', 'last_clean_session', 'checkpoint', 'board', 'source_roots', 'knowledge',
                    'operational_notes', 'contracts', 'spend_authorization'})
    if value['schema'] != SCHEMA or value['lineage_key'] != lineage_key(value['world'], value['lineage']):
        raise ValueError('Invalid lineage head schema or lineage key')
    _integer(value['generation'])
    _integer(value['sequence'])
    _integer(value['admission'])
    if value['sequence'] == 1:
        if value['previous_sha256'] is not None:
            raise ValueError('First lineage head must have a null previous digest')
    else:
        _digest(value['previous_sha256'])
    clean, checkpoint, board = value['last_clean_session'], value['checkpoint'], value['board']
    _closed(clean, RUN_FIELDS)
    _closed(checkpoint, CHECKPOINT_FIELDS)
    _closed(board, BOARD_FIELDS)
    _digest(clean['session'], 32)
    _project_runtime_path(clean['run_path'])
    for key in ('manifest_sha256', 'receipt_sha256', 'watch_terminal_sha256'):
        _digest(clean[key])
    if clean['persistence_mode'] not in MODES:
        raise ValueError('Invalid lineage persistence mode')
    _project_runtime_path(checkpoint['userdir_fingerprint_path'])
    _project_runtime_path(checkpoint['userdir_relpath'])
    _digest(checkpoint['entries_sha256'])
    _integer(checkpoint['file_count'])
    _integer(checkpoint['total_bytes'])
    if checkpoint['receipt_sha256'] != clean['receipt_sha256']:
        raise ValueError('Checkpoint receipt differs from last clean session')
    for digest in board.values():
        _digest(digest)
    source_index.index_from_roots(value['world'], value['lineage'], value['source_roots'])
    if any(entry['admission'] > value['admission'] for entry in value['source_roots']):
        raise ValueError('Lineage source root is newer than the checkpoint')
    pin = value['knowledge']
    if pin is not None:
        _closed(pin, {'root', 'version', 'commit', 'uncovered_operations'})
        if _project_runtime_path(pin['root']).parts[:2] != ('.runtime', 'knowledge'):
            raise ValueError('Lineage knowledge pin must be inside the project knowledge directory')
        if not isinstance(pin['version'], str) or re.fullmatch(r'v(?:0|[1-9][0-9]*)', pin['version']) is None:
            raise ValueError('Invalid lineage knowledge version')
        _digest(pin['commit'], 40)
        _integer(pin['uncovered_operations'], 0)
    if value['operational_notes'] is not None:
        _digest(value['operational_notes'])
    _closed(value['contracts'], set(CONTRACTS))
    if any(not isinstance(version, str) or re.fullmatch(r'[a-z0-9-]+/[1-9][0-9]*', version) is None
           for version in value['contracts'].values()):
        raise ValueError('Invalid lineage contract version')
    if current and value['contracts'] != CONTRACTS:
        raise ValueError('Lineage contracts need explicit offline conversion')
    if value['spend_authorization'] is not None:
        spend_authorization.identifier(value['spend_authorization'])
    return value


@contextmanager
def exclusive_lock(path: Path, *, create=False):
    flags = os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC | (os.O_CREAT if create else 0)
    with closing(os.fdopen(os.open(path, flags, 0o600), 'rb+')) as lock:
        if not stat.S_ISREG(os.fstat(lock.fileno()).st_mode):
            raise ValueError(f'{path}: expected a regular lock file')
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(f'{path}: an active process holds the lock') from exc
        yield


def _mkdir(path):
    if path != path.resolve():
        raise ValueError(f'{path}: expected a canonical lineage directory')
    if not path.exists():
        _mkdir(path.parent)
        path.mkdir(mode=0o700, exist_ok=True)
        boundary.sync_directory(path.parent)


class Lineage:
    def __init__(self, runtime: Path, key: str):
        self.runtime = runtime.absolute()
        self.key = _digest(key, 32)
        self.path = self.runtime / 'lineages' / key
        if self.path != self.path.resolve():
            raise ValueError('Lineage path must be canonical and symlink-free')

    @contextmanager
    def locked(self):
        """Lineage lock only. Any required game/shared lock must already be held."""
        _mkdir(self.path)
        with exclusive_lock(self.path / 'lineage.lock', create=True):
            yield self

    @contextmanager
    def paired(self):
        """Always acquire game/shared lock before lineage.lock."""
        game = game_lock_path(self.runtime)
        _mkdir(game.parent)
        with exclusive_lock(game, create=True), self.locked():
            yield self

    def _snapshot(self, sequence):
        return self.path / 'heads' / f'{sequence}.json'

    def read(self, *, current=True):
        raw = boundary._bytes(self.path / 'head.json', 64 * 1024 * 1024)
        value = validate_head(strict_loads(raw), current=current)
        sequence = value['sequence']
        if value['lineage_key'] != self.key or boundary._bytes(self._snapshot(sequence), 64 * 1024 * 1024) != raw:
            raise ValueError('Lineage head differs from its immutable snapshot')
        if sequence > 1 and hashlib.sha256(boundary._bytes(self._snapshot(sequence - 1), 64 * 1024 * 1024)).hexdigest() != value['previous_sha256']:
            raise ValueError('Lineage head differs from its previous immutable snapshot')
        return value, hashlib.sha256(raw).hexdigest()

    def advance(self, value, *, previous_sha256, sequence):
        """Compare and swap under lineage.lock."""
        with self.locked():
            return self._advance_locked(value, previous_sha256=previous_sha256, sequence=sequence)

    def _advance_locked(self, value, *, previous_sha256, sequence):
        """Recover an uncommitted next snapshot while the current sequence still owns the CAS."""
        validate_head(value)
        try:
            current, digest = self.read(current=False)
        except FileNotFoundError:
            if boundary._present(self.path / 'head.json'):
                raise
            current, digest = None, None
        active = current['sequence'] if current else 0
        if ((sequence, previous_sha256) != (active, digest) or value['sequence'] != active + 1
                or value['previous_sha256'] != digest or value['lineage_key'] != self.key):
            raise ValueError('Stale lineage head CAS sequence or previous digest')
        if current:
            same_session = value['last_clean_session']['session'] == current['last_clean_session']['session']
            if (value['generation'] != current['generation'] + int(same_session)
                    or value['admission'] != current['admission'] + int(not same_session)):
                raise ValueError('Lineage head did not advance by one admission or offline generation')
        elif value['generation'] != 1:
            raise ValueError('First lineage head must start at generation one')
        pin = value['operational_notes']
        if pin is not None:
            self.read_operational_notes(pin, world=value['world'], lineage=value['lineage'])
        raw = (canonical(value, sort_keys=True) + '\n').encode()
        snapshot = self._snapshot(value['sequence'])
        _mkdir(snapshot.parent)
        try:
            boundary.atomic_sidecar(snapshot, raw, durable=True)
        except FileExistsError:
            if boundary._bytes(snapshot, 64 * 1024 * 1024) != raw:
                record = self.archive(snapshot, 'uncommitted-next-snapshot')
                self._archive_member(snapshot, record)
                boundary.atomic_sidecar(snapshot, raw, durable=True)
        boundary.atomic_sidecar(self.path / 'head.json', raw, replace=True, durable=True)
        return hashlib.sha256(raw).hexdigest()

    def _operational_notes_path(self, digest):
        path = self.path / 'operational-notes' / f'{_digest(digest)}.json'
        if path != path.resolve():
            raise ValueError(f'{path}: expected a canonical, symlink-free Operational Notes path')
        return path

    def write_operational_notes(self, document) -> str:
        operational_notes.validate(document, lineage_key=self.key)
        raw = operational_notes.encoded(document)
        digest = hashlib.sha256(raw).hexdigest()
        path = self._operational_notes_path(digest)
        _mkdir(path.parent)
        try:
            boundary.atomic_sidecar(path, raw, durable=True)
        except FileExistsError:
            self.read_operational_notes(digest, world=document['world'], lineage=document['lineage'])
        return digest

    def read_operational_notes(self, digest, *, world=None, lineage=None) -> dict:
        path = self._operational_notes_path(digest)
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
        with os.fdopen(os.open(path, flags), 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600:
                raise ValueError(f'{path}: expected a regular 0600 Operational Notes file')
            raw = stream.read()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError('Operational Notes file differs from its pinned digest')
        document = operational_notes.validate(strict_loads(raw), lineage_key=self.key, world=world, lineage=lineage)
        if raw != operational_notes.encoded(document):
            raise ValueError('Operational Notes file is not canonical JSON')
        return document

    def pin_operational_notes(self, document, *, previous_sha256, sequence) -> tuple[dict, str, str]:
        with self.locked():
            return self._pin_operational_notes_locked(document, previous_sha256=previous_sha256, sequence=sequence)

    def _notes_update(self, document, *, previous_sha256, sequence):
        current, digest = self.read()
        if (sequence, previous_sha256) != (current['sequence'], digest):
            raise ValueError('Stale lineage head CAS sequence or previous digest')
        self.assert_unclaimed(digest)
        operational_notes.validate(document, lineage_key=self.key, world=current['world'], lineage=current['lineage'])
        old_digest = current['operational_notes']
        revision = self.read_operational_notes(old_digest, world=current['world'],
                                               lineage=current['lineage'])['revision'] if old_digest else 0
        if (document['parent_sha256'], document['revision']) != (old_digest, revision + 1):
            raise ValueError('Operational Notes revision does not extend the current pin')
        notes_digest = hashlib.sha256(operational_notes.encoded(document)).hexdigest()
        return dict(current, operational_notes=notes_digest, sequence=sequence + 1,
                    previous_sha256=digest, generation=current['generation'] + 1)

    def _pin_operational_notes_locked(self, document, *, previous_sha256, sequence):
        head = self._notes_update(document, previous_sha256=previous_sha256, sequence=sequence)
        notes_digest = self.write_operational_notes(document)
        digest = self._advance_locked(head, previous_sha256=previous_sha256, sequence=sequence)
        return head, digest, notes_digest

    def _claim_path(self, digest):
        return self.path / 'claims' / f'{_digest(digest)}.json'

    def assert_unclaimed(self, digest):
        if boundary._present(self._claim_path(digest)):
            raise ValueError('The parent lineage head already has a durable successor claim')

    def claim(self, digest, session, claim_id, directory, *, manifest_sha256):
        """Publish the sole successor claim while the game and lineage locks are held."""
        _, active = self.read()
        if digest != active:
            raise ValueError('Cannot claim a stale parent lineage head')
        path = self._claim_path(digest)
        self.assert_unclaimed(digest)
        _mkdir(path.parent)
        payload = dict(parent_head_sha256=digest, successor_session=_digest(session, 32),
                       claim_id=_digest(claim_id, 32), created_wall=time.time(), package_dir=str(directory),
                       manifest_sha256=_digest(manifest_sha256))
        boundary.atomic_sidecar(path, payload, durable=True)

    def require_claim(self, ref, session, directory, *, manifest_sha256, launch=False):
        """Verify the selected package against the active parent and its immutable launch claim."""
        head, digest = self.read()
        expected = reference(head, digest, ref['claim_id'])
        if ref != expected or session == head['last_clean_session']['session']:
            raise ValueError('Package references a stale or mismatched lineage head')
        path = self._claim_path(digest)
        claim = boundary._object(path, limit=4096)
        created = claim.get('created_wall')
        if not boundary._positive_wall(created) or claim != dict(
                parent_head_sha256=digest, successor_session=session, claim_id=ref['claim_id'],
                created_wall=created, package_dir=str(directory), manifest_sha256=manifest_sha256):
            raise ValueError('Package differs from the durable parent launch claim')
        marker = path.with_suffix('.launched.json')
        if launch:
            try:
                boundary.atomic_sidecar(marker, dict(claim_sha256=file_sha256(path)), durable=True)
            except FileExistsError:
                raise ValueError('The parent lineage launch claim has already been consumed') from None
        return head

    def archive(self, selected: Path, reason: str, *, evidence=None):
        archive = self.path / 'archived'
        _mkdir(archive)
        record = archive / f'{time.time_ns()}-{uuid4().hex}.json'
        details = dict(path=str(selected), reason=reason, archived_wall=time.time())
        if evidence is not None:
            details['evidence_sha256'] = evidence
        boundary.atomic_sidecar(record, details, durable=True)
        return record

    @staticmethod
    def _archive_member(path, record):
        path.replace(record.with_name(f'{record.stem}-{path.name}'))
        boundary.sync_directory(record.parent)
        boundary.sync_directory(path.parent)

    def archive_claim(self, digest, reason, *, evidence):
        """Archive the validated successor claim under the paired locks."""
        claim = self._claim_path(digest)
        record = self.archive(claim, reason, evidence=evidence)
        marker = claim.with_suffix('.launched.json')
        if boundary._present(marker):
            self._archive_member(marker, record)
        self._archive_member(claim, record)
        return record

    def profile(self, head):
        digest = head['last_clean_session']['manifest_sha256']
        raw = boundary._bytes(self.path / 'profiles' / f'{digest}.json')
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError('Retained lineage package profile differs from the head')
        return strict_loads(raw)


def reference(head, digest, claim_id):
    clean = head['last_clean_session']
    return dict(schema=REF_SCHEMA, lineage_key=head['lineage_key'], sequence=head['sequence'], head_sha256=digest,
                predecessor_session=clean['session'], persistence_mode=clean['persistence_mode'], claim_id=claim_id,
                working_state_sha256=head['board']['working_state_sha256'])


def verify_checkpoint(head, path, userdir, *, root, frozen_sha256=None):
    checkpoint = head['checkpoint']
    value = boundary.verify_userdir_fingerprint(path, userdir, root=root,
        session=head['last_clean_session']['session'], receipt_sha256=checkpoint['receipt_sha256'],
        frozen_sha256=frozen_sha256)
    if any(value[key] != checkpoint[key] for key in CHECKPOINT_FIELDS - {'userdir_fingerprint_path'}):
        raise ValueError('Userdir checkpoint differs from the lineage head')
    return value


def _knowledge_pin(knowledge_root, root, run, session, operations):
    from harness.curator.gate import published_history
    from tools import knowledge_export
    from tools.curator_host.shadow import GAME

    if knowledge_root is None:
        return None
    knowledge_root = boundary._project_path(knowledge_root, root / '.runtime' / 'knowledge')
    repo = Repository(knowledge_root, GAME)
    if repo.path != repo.path.resolve() or repo.state != repo.state.resolve() or not (repo.path / '.git').is_dir():
        raise ValueError('Lineage needs a canonical published knowledge repository')
    _mkdir(repo.state)
    with exclusive_lock(repo.state / 'lock', create=True):
        version = repo.published()
        snapshots, _, _, _ = published_history(repo)
        snapshot = snapshots[version]
        commit = knowledge_export.tag_commit(repo.path, version)
        gap = boundary._tail_gap(run, session, operations, strict_loads(snapshot.get('coverage.json', b'null')),
                                 strict_loads(snapshot['provenance.json']))
        return dict(root=knowledge_root.relative_to(root).as_posix(), version=version, commit=commit,
                    uncovered_operations=gap['uncovered_operations'])


def _retained_profile(lineage, raw, digest):
    path = lineage.path / 'profiles' / f'{digest}.json'
    _mkdir(path.parent)
    try:
        boundary.atomic_sidecar(path, raw, durable=True)
    except FileExistsError:
        if boundary._bytes(path) != raw:
            raise ValueError('Retained lineage profile has different frozen bytes') from None


def convert(run: Path, *, root: Path = boundary.ROOT, persistence_mode='native-exit-zero',
            knowledge_root: Path | None = None, archive_refusal=False, advance=False, relocate=False) -> dict:
    """Offline conversion or post-supervision advancement from verified closed evidence."""
    root = root.resolve()
    runtime = root / '.runtime'
    run = boundary._project_path(run, runtime)
    if not (run.is_relative_to(root / boundary.SESSIONS) or run.is_relative_to(runtime / 'evidence')):
        raise ValueError('Select a run under computer-sessions or retained evidence')
    raw = boundary._bytes(run / 'manifest.json')
    profile = strict_loads(raw)
    labels = profile['labels']
    lineage = Lineage(runtime, lineage_key(labels['world'], labels['lineage']))
    try:
        with lineage.paired():
            return _convert_locked(lineage, run, root, raw, profile, persistence_mode, knowledge_root, advance, relocate)
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError, sqlite3.Error,
            subprocess.SubprocessError, EvaluationError) as exc:
        if archive_refusal:
            with lineage.locked():
                lineage.archive(run, str(exc))
        raise


def _convert_locked(lineage, run, root, raw, profile, mode, knowledge_root, advancing, relocate):
    session, labels = _digest(profile['session'], 32), profile['labels']
    admission = _integer(labels['admission'])
    manifest_digest = hashlib.sha256(raw).hexdigest()
    if raw != boundary._bytes(run / 'manifest.json') or mode not in MODES:
        raise ValueError('Predecessor manifest changed or selected persistence mode is invalid')
    versions = {MANIFEST_SCHEMA: (RECEIPT_SCHEMA, DRIVER_SCHEMA),
                'campaign-run/15': ('campaign-receipt/7', 'player-driver/7')}
    if profile['schema'] not in versions:
        raise ValueError('Unsupported predecessor campaign schema for offline conversion')
    receipt_schema, driver_schema = versions[profile['schema']]
    seal, seal_digest = source_index.evidence_seal(run, root)
    if seal is not None:
        for name in ('manifest.json', 'receipt.json', 'watch-terminal.json', 'source-index.json', 'session.sqlite3',
                     'working-state-final.json', boundary.WORKING_STATE_PROVENANCE, boundary.FINGERPRINT):
            source_index._sealed_file(run / name, seal)
    receipt = boundary._object(run / 'receipt.json', receipt_schema)
    if receipt.get('session') != session or not boundary._positive_wall(receipt.get('ended_wall')):
        raise ValueError('Predecessor receipt does not establish closure for the session')
    if profile['schema'] == MANIFEST_SCHEMA and (receipt.get('lineage_head') != profile.get('lineage_head')
            or receipt.get('spend_authorization') != profile.get('spend_authorization')):
        raise ValueError('Close-out receipt differs from the frozen lineage or spend reference')
    attached = profile.get('spend_authorization')
    if attached is not None:
        spend_authorization.validate_ref(attached)
        ledger = spend_authorization.Ledger(lineage.runtime, attached['authorization_id'])
        keys = [attached[field] for field in spend_authorization.KEY_FIELDS if attached[field] is not None]
        ledger.assert_settled(keys if advancing else None, lineage=lineage.key)
    normal_exit, operations = boundary._clean_stop(run, profile, receipt, driver_schema=driver_schema)
    if mode == 'native-exit-zero' and not normal_exit:
        raise ValueError('Lineage checkpoint requires normal native exit zero or explicit save-to-title')
    try:
        current, previous = lineage.read(current=False)
    except FileNotFoundError:
        if boundary._present(lineage.path / 'head.json'):
            raise
        current, previous = None, None
    if relocate and (advancing or current is None or current['contracts'] != CONTRACTS):
        raise ValueError('Relocation requires an existing current head for the same checkpoint')
    notes = current['operational_notes'] if current else None
    if notes is not None:
        lineage.read_operational_notes(notes, world=labels['world'], lineage=labels['lineage'])
    if current is not None:
        attached_id = current['spend_authorization']
        if attached_id is not None and attached_id != (attached or {}).get('authorization_id'):
            spend_authorization.Ledger(lineage.runtime, attached_id).assert_settled(lineage=lineage.key)
        if advancing:
            ref = profile.get('lineage_head')
            if ref is None:
                raise ValueError('Advancement requires a claimed successor of the current head')
            lineage.require_claim(ref, session, run, manifest_sha256=manifest_digest)
            marker = lineage._claim_path(previous).with_suffix('.launched.json')
            if boundary._object(marker, limit=4096) != dict(claim_sha256=file_sha256(lineage._claim_path(previous))):
                raise ValueError('Advancement requires the consumed lineage launch claim')
        else:
            lineage.assert_unclaimed(previous)
            if current['last_clean_session']['session'] != session or current['admission'] != admission:
                raise ValueError('Offline conversion cannot replace another clean lineage checkpoint')
            if current['contracts'] == CONTRACTS and not relocate:
                raise ValueError('Lineage already has a current checkpoint')
    elif profile.get('lineage_head') is not None:
        raise ValueError('A claimed successor needs its existing lineage head')
    fingerprint_path = run / boundary.FINGERPRINT
    receipt_hash = file_sha256(run / 'receipt.json')
    fingerprint = boundary.verify_userdir_fingerprint(fingerprint_path, lineage.runtime / 'user', root=root,
                                                       session=session, receipt_sha256=receipt_hash)
    if mode == 'save-to-title':
        expected = run / boundary.EXPECTED_FINGERPRINT
        if boundary._present(expected):
            if seal is not None:
                pins = [digest for path, digest in profile['initial_files'].items() if Path(path).name == expected.name]
                valid = pins == [source_index._sealed_file(expected, seal)]
            else:
                valid = file_sha256(expected) == profile['initial_files'].get(str(expected))
            if not valid:
                raise ValueError('Save-to-title requires the frozen launch fingerprint')
            if boundary._object(expected, limit=64 * 1024 * 1024)['entries_sha256'] == fingerprint['entries_sha256']:
                raise ValueError('Save-to-title refused: userdir fingerprint is unchanged from predecessor launch')
    board_digest = boundary._carried_working_state(run, session, receipt)
    sidecar = run / 'source-index.json'
    encoded, inherited = source_index._read_json(sidecar)
    if hashlib.sha256(encoded).hexdigest() != profile['files']['source-index.json']:
        raise ValueError('Predecessor source index differs from its frozen package')
    source_index.validate_source_index(inherited, root_dir=root, expected_world=labels['world'],
                                       expected_lineage=labels['lineage'], check_labels=True)
    roots = source_index.roots_from_index(inherited)
    if any(entry['admission'] >= admission for entry in roots):
        raise ValueError('Predecessor source index contains non-ancestor admission')
    if current is not None and not advancing:
        clean = current['last_clean_session']
        if ((clean['manifest_sha256'], clean['receipt_sha256'], clean['watch_terminal_sha256'])
                != (manifest_digest, receipt_hash, file_sha256(run / 'watch-terminal.json'))
                or board_digest != current['board']['working_state_sha256']
                or fingerprint['entries_sha256'] != current['checkpoint']['entries_sha256']):
            raise ValueError('Offline conversion evidence differs from the previous lineage head')
    if current is not None and advancing and roots != current['source_roots']:
        raise ValueError('Successor source index differs from the claimed lineage source roots')
    roots = source_index.resolve_source_roots(labels['world'], labels['lineage'], roots, root=root)
    roots.append(dict(path=run.relative_to(root).as_posix(), provenance='sealed-evidence' if seal else 'closed-session',
                      session_id=session, admission=admission, evidence_manifest_sha256=seal_digest,
                      sources=dict(source_index.closed_source_rows(run, session, seal=seal, strict=True))))
    source_index.index_from_roots(labels['world'], labels['lineage'], roots, root=root)
    if knowledge_root is None and current is not None and current['knowledge'] is not None:
        knowledge_root = root / current['knowledge']['root']
    pin = current['knowledge'] if relocate else _knowledge_pin(knowledge_root, root, run, session, operations)
    sequence = current['sequence'] if current else 0
    generation = current['generation'] + int(not advancing) if current else 1
    head = dict(schema=SCHEMA, world=labels['world'], lineage=labels['lineage'], lineage_key=lineage.key,
                generation=generation, sequence=sequence + 1, previous_sha256=previous, admission=admission,
                last_clean_session=dict(session=session, run_path=run.relative_to(root).as_posix(),
                    manifest_sha256=manifest_digest, receipt_sha256=receipt_hash,
                    watch_terminal_sha256=file_sha256(run / 'watch-terminal.json'), persistence_mode=mode),
                checkpoint={**{key: fingerprint[key] for key in CHECKPOINT_FIELDS - {'userdir_fingerprint_path'}},
                            'userdir_fingerprint_path': fingerprint_path.relative_to(root).as_posix()},
                board=dict(working_state_sha256=board_digest,
                           provenance_sha256=file_sha256(run / boundary.WORKING_STATE_PROVENANCE)),
                source_roots=roots, knowledge=pin, operational_notes=notes, contracts=CONTRACTS,
                spend_authorization=(attached or {}).get('authorization_id'))
    if relocate:
        clean, checkpoint = current['last_clean_session'], current['checkpoint']
        old_run = root / clean['run_path']
        if old_run != run:
            relocated, _, _ = source_index.resolve_sealed_run(root, old_run, session)
            if run != relocated:
                raise ValueError('Relocation must select the indexed sealed copy of the deleted checkpoint')
        expected_roots = source_index.resolve_source_roots(labels['world'], labels['lineage'],
                                                           current['source_roots'], root=root)
        if (head['last_clean_session'] != dict(clean, run_path=head['last_clean_session']['run_path'])
                or head['checkpoint'] != dict(checkpoint, userdir_fingerprint_path=head['checkpoint']['userdir_fingerprint_path'])
                or head['board'] != current['board'] or head['spend_authorization'] != current['spend_authorization']
                or roots != expected_roots or (old_run == run and roots == current['source_roots'])):
            raise ValueError('Relocation requires the exact same checkpoint and verified replacement source roots')
    _retained_profile(lineage, raw, manifest_digest)
    lineage._advance_locked(head, previous_sha256=previous, sequence=sequence)
    return head


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('convert', 'advance'):
        command = commands.add_parser(name)
        command.add_argument('--run', required=True, type=Path)
        command.add_argument('--knowledge-root', type=Path)
        command.add_argument('--persistence-mode', choices=sorted(MODES), default='native-exit-zero')
        command.add_argument('--archive-refusal', action='store_true')
        if name == 'convert':
            command.add_argument('--relocate', action='store_true')
    key = commands.add_parser('key')
    key.add_argument('--world', required=True)
    key.add_argument('--lineage', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'key':
            print(lineage_key(args.world, args.lineage))
        else:
            print(json.dumps(convert(args.run, knowledge_root=args.knowledge_root, persistence_mode=args.persistence_mode,
                                     archive_refusal=args.archive_refusal, advance=args.command == 'advance',
                                     relocate=getattr(args, 'relocate', False)), sort_keys=True))
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError, sqlite3.Error,
            subprocess.SubprocessError, EvaluationError) as exc:
        parser.exit(1, f'lineage_head: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
