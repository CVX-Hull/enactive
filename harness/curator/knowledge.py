"""The curator's knowledge repository: one Git repository per game (ADR 009's
one-repository-per-game direction; #453).

Only the gate commits (see `gate.py`). A publish is one commit on `main` and one tag `v<N>`;
the highest tag is the published version, so a commit that fails before its tag leaves the
published version unchanged. Nothing here runs anything the repository contains.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
from typing import BinaryIO

from harness.finish_up import sync_directory
from harness.jsonio import strict_loads
from harness.watch_terminal import MAX_SAFE_INT

SCHEMA = 'curator-knowledge/8'
BRANCH = 'main'
IDENTITY = ('-c', 'user.name=enactive-gate', '-c', 'user.email=gate@localhost',
            '-c', 'commit.gpgsign=false', '-c', 'tag.gpgsign=false', '-c', 'core.hooksPath=/dev/null',
            '-c', 'core.fsync=all')
_VERSION = re.compile(r'v(0|[1-9][0-9]*)')
_OID = re.compile(rb'(?:[0-9a-f]{40}|[0-9a-f]{64})')
_SCHEMA_ERROR = f'unsupported knowledge schema: expected {SCHEMA}; start a new repository'
_RESTORE_KEYS = {'seq', 'wall', 'target_version'}


class KnowledgeError(ValueError):
    """The repository could not be read or published."""


def _environment() -> dict[str, str]:
    # An inherited GIT_DIR, GIT_INDEX_FILE or GIT_WORK_TREE (from a hook running the suite, for
    # example) would point every command, rollback's clean included, at another repository.
    environment = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    environment['GIT_CONFIG_GLOBAL'] = '/dev/null'
    environment['GIT_CONFIG_SYSTEM'] = '/dev/null'
    environment['GIT_TERMINAL_PROMPT'] = '0'
    environment['GIT_NO_REPLACE_OBJECTS'] = '1'
    environment['GIT_NO_LAZY_FETCH'] = '1'
    environment['GIT_OPTIONAL_LOCKS'] = '0'
    return environment


def _git(cwd: Path, *args: str) -> bytes:
    try:
        done = subprocess.run(['git', *IDENTITY, *args], cwd=cwd, env=_environment(),
                              capture_output=True, check=False)
    except OSError as error:
        raise KnowledgeError(f'git {args[0]} could not run: {error}') from error
    if done.returncode != 0:
        detail = done.stderr.decode('utf-8', 'replace').strip()
        raise KnowledgeError(f'git {args[0]} failed ({done.returncode}): {detail}')
    return done.stdout


def _number(version: str) -> int:
    if not isinstance(version, str) or not _VERSION.fullmatch(version):
        raise KnowledgeError(f'not a version: {version!r}')
    return int(version[1:])


def _safe(relative: str) -> PurePosixPath:
    path = PurePosixPath(relative)
    if (not relative or path.is_absolute() or '\\' in relative
            or any(part in ('', '.', '..', '.git') for part in path.parts)):
        raise KnowledgeError(f'unsafe repository path: {relative!r}')
    return path


def _sync_file(path: Path) -> None:
    if path.is_file() and not path.is_symlink():
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _sync_published_tag(repo_path: Path, tag: str) -> None:
    git_dir = repo_path / '.git'
    for candidate in (
        git_dir / 'refs' / 'tags' / tag,
        git_dir / 'refs' / 'heads' / BRANCH,
        git_dir / 'packed-refs',
        git_dir / 'HEAD',
    ):
        _sync_file(candidate)
    for directory in (
        git_dir / 'refs' / 'tags',
        git_dir / 'refs' / 'heads',
        git_dir / 'refs',
        git_dir,
    ):
        if directory.is_dir() and not directory.is_symlink():
            sync_directory(directory)


def _reject_nested_git(path: Path) -> None:
    def fail(error):
        raise error

    if not os.path.lexists(path):
        return
    for directory, children, files in os.walk(path, onerror=fail):
        if Path(directory) == path:
            children[:] = [name for name in children if name.casefold() != '.git']
        elif any(name.casefold() == '.git' for name in (*children, *files)) or os.path.lexists(Path(directory) / '.git'):
            raise KnowledgeError(f'Nested Git metadata could create a gitlink (mode 160000): {Path(directory) / ".git"}')


def _reject_staged_nonregular(path: Path) -> None:
    if not (path / '.git').exists():
        return
    for entry in _git(path, 'ls-files', '--stage', '-z').split(b'\0'):
        if entry and (mode := entry.split(b' ', 1)[0]) != b'100644':
            detail = 'gitlink (mode 160000)' if mode == b'160000' else f'non-regular mode {mode.decode()}'
            raise KnowledgeError(f'Knowledge publication refused staged {detail}')


class _GitObjects:
    """Read raw objects from one Git process, checking the hash of each distinct object."""

    def __init__(self, requests: BinaryIO, responses: BinaryIO):
        self.requests, self.responses = requests, responses
        self.objects: dict[bytes, tuple[bytes, bytes]] = {}

    def _read(self, oid: bytes) -> tuple[bytes, bytes]:
        self.requests.write(oid + b'\n')
        self.requests.flush()
        header = self.responses.readline().split()
        if len(header) != 3 or header[0] != oid or not header[2].isdigit():
            raise KnowledgeError(f'missing or unreadable Git object {oid.decode()}')
        kind, size = header[1], int(header[2])
        body = self.responses.read(size)
        if len(body) != size or self.responses.read(1) != b'\n':
            raise KnowledgeError(f'incomplete Git object {oid.decode()}')
        return kind, body

    def read(self, oid: bytes, expected_kind: bytes) -> bytes:
        if oid not in self.objects:
            if not _OID.fullmatch(oid):
                raise KnowledgeError('invalid Git object ID')
            kind, body = self._read(oid)
            digest = hashlib.sha1() if len(oid) == 40 else hashlib.sha256()
            digest.update(kind + b' ' + str(len(body)).encode() + b'\0')
            digest.update(body)
            if digest.hexdigest().encode() != oid:
                raise KnowledgeError(f'Git object hash mismatch for {oid.decode()}')
            self.objects[oid] = kind, body
        kind, body = self.objects[oid]
        if kind != expected_kind:
            raise KnowledgeError(f'unexpected Git object type for {oid.decode()}')
        return body

    def read_root_file(self, tree_oid: bytes, filename: str) -> bytes | None:
        """Read one regular top-level file from a Git tree without expanding subdirectories."""
        tree = self.read(tree_oid, b'tree')
        if not tree:
            raise KnowledgeError('unsupported snapshot layout')
        width = len(tree_oid) // 2
        cursor = 0
        target = filename.encode('utf-8')
        while cursor < len(tree):
            end = tree.find(b'\0', cursor)
            if end < 0 or end + 1 + width > len(tree):
                raise KnowledgeError('invalid Git tree entry')
            mode, sep, raw = tree[cursor:end].partition(b' ')
            cursor = end + 1 + width
            if not sep:
                raise KnowledgeError('invalid Git tree entry')
            if raw == target:
                if mode != b'100644':
                    detail = ' (gitlink 160000)' if mode == b'160000' else ''
                    raise KnowledgeError('snapshot contains a non-regular file' + detail)
                return self.read(tree[end + 1:cursor].hex().encode(), b'blob')
        return None
    def snapshot(self, oid: bytes) -> dict[str, bytes]:
        files: dict[str, bytes] = {}
        self._read_tree(oid, '', files)
        return files

    def _read_tree(self, oid: bytes, prefix: str, files: dict[str, bytes]) -> None:
        tree = self.read(oid, b'tree')
        if not tree:
            raise KnowledgeError('unsupported snapshot layout')
        width = len(oid) // 2
        cursor, names = 0, set()
        while cursor < len(tree):
            end = tree.find(b'\0', cursor)
            if end < 0 or end + 1 + width > len(tree):
                raise KnowledgeError('invalid Git tree entry')
            mode, sep, raw = tree[cursor:end].partition(b' ')
            cursor = end + 1 + width
            if not sep:
                raise KnowledgeError('invalid Git tree entry')
            name = raw.decode()
            if '/' in name or name in ('.', '..') or name in names:
                raise KnowledgeError(f'unsafe repository path: {name!r}')
            _safe(name)
            names.add(name)
            child = tree[end + 1:cursor].hex().encode()
            if mode == b'40000':
                self._read_tree(child, prefix + name + '/', files)
            elif mode == b'100644':
                files[prefix + name] = self.read(child, b'blob')
            else:
                detail = ' (gitlink 160000)' if mode == b'160000' else ''
                raise KnowledgeError('snapshot contains a non-regular file' + detail)


@contextmanager
def _git_objects(path: Path) -> Iterator[_GitObjects]:
    try:
        with subprocess.Popen(['git', *IDENTITY, 'cat-file', '--batch'], cwd=path, env=_environment(),
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
            yield _GitObjects(process.stdin, process.stdout)
    except OSError as error:
        raise KnowledgeError(f'git cat-file failed: {error}') from error
    if process.returncode:
        raise KnowledgeError(f'git cat-file failed ({process.returncode})')


def _knowledge_metadata(data: bytes) -> dict:
    try:
        metadata = strict_loads(data)
    except (ValueError, RecursionError) as error:
        raise KnowledgeError(_SCHEMA_ERROR) from error
    if not isinstance(metadata, dict) or metadata.get('schema') != SCHEMA:
        raise KnowledgeError(_SCHEMA_ERROR)
    return metadata


def _restore_record(value: object) -> bool:
    """The durable `{seq, wall, target_version}` of one restore publication."""
    return (isinstance(value, dict) and set(value) == _RESTORE_KEYS
            and type(value['seq']) is int and 1 <= value['seq'] <= MAX_SAFE_INT
            and type(value['wall']) in (int, float) and 0 < value['wall'] < math.inf
            and type(value['target_version']) is int and 0 <= value['target_version'] <= MAX_SAFE_INT)


def tagged_restore(message: bytes) -> tuple[str | None, dict | None]:
    """Recover the restore record from the immutable commit reached by a published tag."""
    target = None
    record = None
    try:
        lines = message.decode().splitlines()
    except UnicodeDecodeError as error:
        raise KnowledgeError('tagged restore metadata is missing or invalid') from error
    for line in lines:
        if line.startswith('restored-from: '):
            target = line.removeprefix('restored-from: ')
        elif line.startswith('restore: '):
            try:
                record = strict_loads(line.removeprefix('restore: '), KnowledgeError)
            except (ValueError, RecursionError) as error:
                raise KnowledgeError('tagged restore metadata is missing or invalid') from error
    if target is not None and (not _VERSION.fullmatch(target) or not _restore_record(record)
                               or record['target_version'] != int(target[1:])):
        raise KnowledgeError('tagged restore metadata is missing or invalid')
    if target is None and record is not None:
        raise KnowledgeError('tagged restore metadata has no target')
    return target, record


def _validate_trace_attribution(version: str, message: str,
                                tree_by_version: Mapping[str, bytes] | None = None) -> None:
    """Require software-owned trace-sessions attribution on every non-restore v1+ publication,
    and require every restore tag's tree to match its target tag's tree."""
    target, record = tagged_restore(message.encode('utf-8'))
    if target is not None and record is not None:
        if int(target[1:]) >= _number(version):
            raise KnowledgeError(f'{version}: tagged restore target {target} is not earlier than {version}')
        if tree_by_version is not None:
            if target not in tree_by_version or tree_by_version[version] != tree_by_version[target]:
                raise KnowledgeError(f'{version}: tagged restore tree differs from target {target}')
        return
    lines = message.splitlines()
    trailer = next((line.removeprefix('trace-sessions: ') for line in lines if line.startswith('trace-sessions: ')), None)
    if trailer is None:
        raise KnowledgeError(f'{version}: publication lacks required trace-sessions attribution')
    try:
        value = strict_loads(trailer, KnowledgeError)
    except (ValueError, RecursionError) as error:
        raise KnowledgeError(f'{version}: tagged trace-sessions metadata is invalid') from error
    if not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value):
        raise KnowledgeError(f'{version}: tagged trace-sessions metadata is invalid')


def _message_session_ids(message: str) -> tuple[str | None, list[str]]:
    """Extract software-owned `session:` and `trace-sessions:` identifiers from a publication commit."""
    session_id = None
    trace_sessions: list[str] = []
    for line in message.splitlines():
        if line.startswith('session: '):
            value = line.removeprefix('session: ').strip()
            if value:
                session_id = value
        elif line.startswith('trace-sessions: '):
            try:
                parsed = strict_loads(line.removeprefix('trace-sessions: '), KnowledgeError)
            except (ValueError, RecursionError):
                parsed = None
            if isinstance(parsed, list):
                trace_sessions = [item for item in parsed if isinstance(item, str) and item]
    return session_id, trace_sessions


def _message_recovered_session(message: str) -> str | None:
    """Extract software-owned `recovered-session:` from an aborted-session recovery restore commit."""
    for line in message.splitlines():
        if line.startswith('recovered-session: '):
            value = line.removeprefix('recovered-session: ').strip()
            if value:
                return value
    return None


def recovery_invalidated(snapshots: LazySnapshots) -> tuple[dict[str, str], dict[str, str]]:
    """Return `(invalidated_versions, recovered_sessions)` from verified Git tag history.

    `invalidated_versions` maps every tag rolled back by an aborted-session recovery restore,
    any later restore tag that directly or transitively restored an invalidated version, and
    any later publication attributed to a recovered session to the recovery tag that invalidated it.
    `recovered_sessions` maps each recovered session ID to its recovery tag."""
    invalidated: dict[str, str] = {}
    recovered_sessions: dict[str, str] = {}
    for version in sorted(snapshots, key=_number):
        if _number(version) < 1:
            continue
        message = snapshots.commit_message(version)
        target, record = tagged_restore(message.encode('utf-8'))
        if target is not None and record is not None:
            has_claim = any(
                line.startswith('recovery-claim: ') and line.removeprefix('recovery-claim: ').strip()
                for line in message.splitlines()
            )
            if has_claim:
                for num in range(_number(target) + 1, _number(version)):
                    ver = f'v{num}'
                    invalidated[ver] = version
                    ver_msg = snapshots.commit_message(ver)
                    if tagged_restore(ver_msg.encode('utf-8'))[0] is None:
                        sess, trace_sids = _message_session_ids(ver_msg)
                        for sid in (sess, *trace_sids):
                            if sid:
                                recovered_sessions.setdefault(sid, version)
                rec_sid = _message_recovered_session(message)
                if rec_sid:
                    recovered_sessions[rec_sid] = version
            elif target in invalidated:
                invalidated[version] = invalidated[target]
            continue
        sess, trace_sids = _message_session_ids(message)
        for sid in (sess, *trace_sids):
            if sid and sid in recovered_sessions:
                invalidated[version] = recovered_sessions[sid]
                break
    return invalidated, recovered_sessions


def recovery_invalidated_versions(snapshots: LazySnapshots) -> dict[str, str]:
    """Return `{version: recovery_tag}` for every tag invalidated by an aborted-session recovery."""
    return recovery_invalidated(snapshots)[0]


def recovery_invalidated_sessions(snapshots: LazySnapshots) -> dict[str, str]:
    """Return `{session_id: recovery_tag}` for every session invalidated by an aborted-session recovery."""
    return recovery_invalidated(snapshots)[1]


def read_recovered_sessions(state_dir: Path) -> dict[str, str]:
    """Read durable repository-boundary recovered session markers (`recovered-sessions.json`)."""
    path = state_dir / 'recovered-sessions.json'
    if not path.exists():
        return {}
    if path.is_symlink() or not path.is_file():
        raise KnowledgeError('recovered-sessions marker must be a regular file')
    try:
        data = strict_loads(path.read_bytes(), KnowledgeError)
    except (OSError, UnicodeDecodeError, ValueError, RecursionError) as error:
        raise KnowledgeError(f'unreadable recovered-sessions marker: {error}') from error
    if (not isinstance(data, dict) or data.get('schema') != 'curator-recovered-sessions/1'
            or not isinstance(data.get('sessions'), dict)
            or any(not isinstance(k, str) or not k or not isinstance(v, str) or not v
                   for k, v in data['sessions'].items())):
        raise KnowledgeError('invalid recovered-sessions marker')
    return dict(data['sessions'])


def record_recovered_session(state_dir: Path, session_id: str, marker: str) -> None:
    """Persist a recovered session identity atomically at the curator repository boundary."""
    state_dir.mkdir(parents=True, exist_ok=True)
    sessions = read_recovered_sessions(state_dir)
    if sessions.get(session_id) == marker:
        return
    sessions[session_id] = marker
    payload = (json.dumps({'schema': 'curator-recovered-sessions/1', 'sessions': dict(sorted(sessions.items()))},
                          indent=2, sort_keys=True) + '\n').encode('utf-8')
    path = state_dir / 'recovered-sessions.json'
    tmp = state_dir / f'.recovered-sessions-{os.getpid()}.tmp'
    with tmp.open('wb') as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)
    sync_directory(state_dir)


def read_recovery_in_progress(state_dir: Path) -> dict[str, str] | None:
    """Read durable repository-boundary rollback reservation (`recovery-in-progress.json`), if present."""
    path = state_dir / 'recovery-in-progress.json'
    if not path.exists():
        return None
    if path.is_symlink() or not path.is_file():
        raise KnowledgeError('recovery-in-progress marker must be a regular file')
    try:
        data = strict_loads(path.read_bytes(), KnowledgeError)
    except (OSError, UnicodeDecodeError, ValueError, RecursionError) as error:
        raise KnowledgeError(f'unreadable recovery-in-progress marker: {error}') from error
    if (not isinstance(data, dict) or data.get('schema') != 'curator-recovery-in-progress/1'
            or not isinstance(data.get('session_id'), str) or not data['session_id']
            or not isinstance(data.get('target'), str) or not _VERSION.fullmatch(data['target'])
            or (data.get('claim_id') is not None and (not isinstance(data['claim_id'], str) or not data['claim_id']))):
        raise KnowledgeError('invalid recovery-in-progress marker')
    return data


def write_recovery_in_progress(state_dir: Path, *, claim_id: str | None, session_id: str, target: str) -> None:
    """Atomically reserve the repository before publishing either half of an aborted-session rollback."""
    state_dir.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(dict(
        schema='curator-recovery-in-progress/1',
        claim_id=claim_id,
        session_id=session_id,
        target=target,
    ), indent=2, sort_keys=True) + '\n').encode('utf-8')
    path = state_dir / 'recovery-in-progress.json'
    tmp = state_dir / f'.recovery-in-progress-{os.getpid()}.tmp'
    with tmp.open('wb') as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)
    sync_directory(state_dir)


def clear_recovery_in_progress(state_dir: Path) -> None:
    """Clear the rollback reservation after both Git and editorial rollback halves have completed."""
    path = state_dir / 'recovery-in-progress.json'
    try:
        path.unlink()
    except FileNotFoundError:
        return
    sync_directory(state_dir)


def parse_records(data: bytes) -> list[dict]:
    return [strict_loads(line, KnowledgeError) for line in data.decode('utf-8').split('\n') if line.strip()]


class LazySnapshots(Mapping[str, dict[str, bytes]]):
    """Published versions pinned to a verified Git commit chain, with lazy, hash-checked files."""

    def __init__(self, path: Path, tags: list[tuple[str, bytes, bytes]], cache: int = 32,
                 messages: Mapping[str, str] | None = None):
        self.path, self.limit = path, cache
        self._tags = {version: (commit, tree) for version, commit, tree in tags}
        self._messages = dict(messages or {})
        self.recent: dict[str, dict[str, bytes]] = {}
        self.open: _GitObjects | None = None

    def commit(self, version: str) -> str:
        """Return the pinned commit ID for a version in this mapping."""
        return self._tags[version][0].decode('ascii')

    def commit_message(self, version: str) -> str:
        """Return the pinned commit message body for a version in this mapping."""
        return self._messages[version]

    @contextmanager
    def reading(self) -> Iterator[LazySnapshots]:
        """Share one Git process across reads in this context."""
        if self.open is not None:
            yield self
            return
        with _git_objects(self.path) as objects:
            self.open = objects
            try:
                yield self
            finally:
                self.open = None

    def __getitem__(self, version: str) -> dict[str, bytes]:
        _, tree = self._tags[version]
        if version in self.recent:
            self.recent[version] = files = self.recent.pop(version)
            return files
        try:
            if self.open is not None:
                files = self.open.snapshot(tree)
                self.open.objects.clear()
            else:
                with _git_objects(self.path) as objects:
                    files = objects.snapshot(tree)
        except (ValueError, OSError, RecursionError) as error:
            raise KnowledgeError(f'incompatible history at {version}: {error}') from error
        self.recent[version] = files
        while len(self.recent) > self.limit:
            del self.recent[next(iter(self.recent))]
        return files

    def __iter__(self):
        return iter(self._tags)

    def __len__(self) -> int:
        return len(self._tags)

    def __contains__(self, version: object) -> bool:
        return version in self._tags


class Repository:
    def __init__(self, root: Path, game: str):
        if not game or '/' in game or game.startswith('.'):
            raise KnowledgeError(f'bad game name: {game!r}')
        self.game = game
        self.path = Path(root) / game
        self.state = Path(root) / f'{game}.state'
        self._validated_history = None
        self._verified_schema_commit: bytes | None = None

    def _verify_repo_path(self) -> None:
        """Reject symlinked repository/state directories or redirected Git worktrees/gitdirs."""
        for candidate in (self.path.parent, self.path, self.state):
            if candidate.is_symlink():
                raise KnowledgeError(f'{candidate}: symlinked knowledge repository path is not allowed')
        git_entry = self.path / '.git'
        if git_entry.is_symlink() or (git_entry.exists() and not git_entry.is_dir()):
            raise KnowledgeError(f'{git_entry}: knowledge repository .git must be a plain directory')
        if git_entry.is_dir():
            rev = _git(
                self.path, 'rev-parse', '--path-format=absolute',
                '--show-toplevel', '--git-dir', '--git-common-dir',
            ).decode('utf-8').splitlines()
            if len(rev) != 3:
                raise KnowledgeError(f'{self.path}: unexpected git rev-parse output')
            toplevel = Path(rev[0].strip()).resolve()
            expected_root = self.path.resolve()
            if toplevel != expected_root:
                raise KnowledgeError(f'{self.path}: Git worktree {toplevel} does not match configured repository path')
            git_dir = Path(rev[1].strip()).resolve()
            expected_git = git_entry.resolve()
            if git_dir != expected_git:
                raise KnowledgeError(f'{self.path}: Git directory {git_dir} does not match configured repository .git')
            common_dir = Path(rev[2].strip()).resolve()
            if common_dir != expected_git:
                raise KnowledgeError(
                    f'{self.path}: Git common directory {common_dir} does not match configured repository .git'
                )

    def _tags(self) -> list[str]:
        self._verify_repo_path()
        if not (self.path / '.git').exists():
            return []
        out = _git(self.path, 'tag', '--list', 'v*').decode('utf-8')
        return [line for line in out.splitlines() if _VERSION.fullmatch(line)]

    def ensure(self) -> str:
        """Create the repository at v0 if absent. Idempotent; returns the published version."""
        self._verify_repo_path()
        _reject_nested_git(self.path)
        _reject_staged_nonregular(self.path)
        if 'v0' in self._tags():
            version = self.published()
            self.snapshots()
            self.snapshot(version)
            return version
        self.path.mkdir(parents=True, exist_ok=True)
        if not (self.path / '.git').exists():
            _git(self.path, 'init', '-q', '-b', BRANCH)
        else:
            try:
                _git(self.path, 'rev-parse', '--verify', '-q', 'HEAD')
            except KnowledgeError:
                pass
            else:
                raise KnowledgeError(f'{self.path} has commits without v0; start a fresh repository')
        files = {
            'knowledge.json': _dump({'schema': SCHEMA, 'game': self.game}),
            'facts.jsonl': b'',
            'provenance.json': _dump({'frames': {}, 'frame_clocks': {}, 'sessions': {}, 'branches': {}, 'restores': []}),
        }
        self._publish(files, f'Initialize {self.game} knowledge repository', 'v0')
        return self.published()

    def published(self) -> str:
        tags = self._tags()
        if not tags:
            raise KnowledgeError(f'{self.path} has no published version; call ensure()')
        version = f'v{max(_number(tag) for tag in tags)}'
        self._check_schema(version)
        return version

    def _resolve(self, version: str | None) -> str:
        if version is None:
            return self.published()
        _number(version)
        if version not in self._tags():
            raise KnowledgeError(f'unknown version {version}')
        self._check_schema(version)
        return version

    def _check_schema(self, version: str, *, tag: str | None = None) -> None:
        try:
            data = self._show(version, 'knowledge.json')
        except KnowledgeError as error:
            raise KnowledgeError(_SCHEMA_ERROR) from error
        _knowledge_metadata(data)
        label = tag if tag is not None else (version if _VERSION.fullmatch(version) else None)
        if label is not None and _number(label) >= 1:
            ref = f'refs/tags/{version}' if tag is None else version
            msg = _git(self.path, 'show', '-s', '--format=%B', ref).decode('utf-8', 'replace')
            target, record = tagged_restore(msg.encode('utf-8'))
            if target is not None and record is not None:
                if int(target[1:]) >= _number(label):
                    raise KnowledgeError(f'{label}: tagged restore target {target} is not earlier than {label}')
                cur_tree = _git(self.path, 'rev-parse', '--verify', f'{ref}^{{tree}}').strip()
                tgt_tree = _git(self.path, 'rev-parse', '--verify', f'refs/tags/{target}^{{tree}}').strip()
                if cur_tree != tgt_tree:
                    raise KnowledgeError(f'{label}: tagged restore tree differs from target {target}')
            else:
                _validate_trace_attribution(label, msg)

    def _show(self, version: str, relative: str) -> bytes:
        return _git(self.path, 'show', f'{version}:{relative}')

    def export(self, version: str, dest: Path) -> None:
        """Write the files at `version` into the new directory `dest`, without `.git`."""
        self.export_snapshot(self.snapshot(version), dest)

    def export_snapshot(self, files: dict[str, bytes], dest: Path) -> None:
        """Write an already-verified snapshot mapping into the new directory `dest`, without `.git`."""
        dest = Path(dest)
        if dest.exists():
            raise KnowledgeError(f'export destination exists: {dest}')
        dest.mkdir(parents=True)
        for raw in sorted(files):
            target = dest.joinpath(*_safe(raw).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(files[raw])

    def records(self, version: str | None = None) -> list[dict]:
        return parse_records(self._show(self._resolve(version), 'facts.jsonl'))

    def facts(self, version: str | None = None) -> list[dict]:
        return [item for item in self.records(version) if item.get('record') == 'fact']

    def articles(self, version: str | None = None) -> list[dict]:
        return [item for item in self.records(version) if item.get('record') == 'article']

    def provenance(self, version: str | None = None) -> dict:
        return strict_loads(self._show(self._resolve(version), 'provenance.json'), KnowledgeError)

    def coverage(self, version: str) -> dict | None:
        """Read the optional coverage stamp at a published tag."""
        _number(version)
        ref = f'refs/tags/{version}'
        files = _git(self.path, 'ls-tree', '--name-only', ref, 'coverage.json')
        return strict_loads(self._show(ref, 'coverage.json'), KnowledgeError) if files else None

    def tag_commit(self, version: str) -> str:
        """Resolve an exact published version tag to its commit ID."""
        _number(version)
        return _git(self.path, 'rev-parse', '--verify', f'refs/tags/{version}^{{commit}}').strip().decode('ascii')

    def commit(self, files: dict[str, bytes], message: str) -> str:
        """Write `files`, commit and tag the next version; on any failure restore the tree."""
        next_version = f'v{_number(self.published()) + 1}'
        self._publish(files, message, next_version)
        return next_version

    def snapshot(self, version: str) -> dict[str, bytes]:
        """Read a published tree, refusing non-regular Git entries."""
        version = self._resolve(version)
        tree = _git(self.path, 'rev-parse', '--verify', f'refs/tags/{version}^{{tree}}').strip()
        with _git_objects(self.path) as objects:
            return objects.snapshot(tree)

    def snapshots(self) -> LazySnapshots:
        """Pin the published Git history for lazy or batched reads of multiple versions."""
        tags, messages = self._verified_tags_with_messages()
        return LazySnapshots(self.path, tags, messages=messages)

    def _verified_tags(self) -> list[tuple[str, bytes, bytes]]:
        return self._verified_tags_with_messages()[0]

    def _verified_tags_with_messages(self) -> tuple[list[tuple[str, bytes, bytes]], dict[str, str]]:
        """Read version tags by object ID and verify the chain of published commits.

        Only commit objects are read; each tag's snapshot bytes stay in Git until a caller asks for them."""
        self._verify_repo_path()
        if not (self.path / '.git').exists():
            return [], {}
        refs = _git(self.path, 'for-each-ref', '--format=%(refname) %(objectname)', 'refs/tags', 'refs/replace')
        tags = {}
        for line in refs.splitlines():
            ref, oid = line.rsplit(b' ', 1)
            if ref.startswith(b'refs/replace/'):
                raise KnowledgeError('incompatible or unavailable history: Git replacement refs')
            version = ref.removeprefix(b'refs/tags/').decode('utf-8')
            if _VERSION.fullmatch(version):
                tags[version] = oid
        verified, messages = [], {}
        with _git_objects(self.path) as objects:
            parents = []
            for number, version in enumerate(sorted(tags, key=_number)):
                oid = tags[version]
                try:
                    commit = objects.read(oid, b'commit')
                    head, _, body = commit.partition(b'\n\n')
                    headers = head.split(b'\n')
                    commit_parents = []
                    for line in headers[1:]:
                        if not line.startswith(b'parent '):
                            break
                        commit_parents.append(line[7:])
                    if version != f'v{number}' or not headers[0].startswith(b'tree ') or commit_parents != parents:
                        raise KnowledgeError('version tags do not form a consecutive commit history')
                    messages[version] = body.decode('utf-8')
                except (ValueError, OSError, RecursionError) as error:
                    raise KnowledgeError(f'incompatible history at {version}: {error}') from error
                verified.append((version, oid, headers[0][5:]))
                parents = [oid]
            if verified:
                latest_oid = verified[-1][1]
                if self._verified_schema_commit != latest_oid:
                    for _, _, tree in verified:
                        meta_bytes = objects.read_root_file(tree, 'knowledge.json')
                        if meta_bytes is None:
                            raise KnowledgeError(_SCHEMA_ERROR)
                        _knowledge_metadata(meta_bytes)
                    self._verified_schema_commit = latest_oid
                tree_by_version = {ver: tree for ver, _, tree in verified}
                for version, _, _ in verified:
                    if _number(version) >= 1:
                        _validate_trace_attribution(version, messages[version], tree_by_version)
        return verified, messages

    def _check_stale_git_locks(self, tag: str | None = None) -> None:
        git_dir = self.path / '.git'
        index_lock = git_dir / 'index.lock'
        if index_lock.exists() or index_lock.is_symlink():
            raise KnowledgeError(
                f'Curator repository has a stale Git index lock at {index_lock} from an interrupted Git process; '
                'confirm no Git process is running, remove the stale lock file, and rerun recovery with the same package and reason'
            )
        ref_locks: list[Path] = []
        for candidate in (git_dir / 'HEAD.lock', git_dir / 'packed-refs.lock'):
            if candidate.exists() or candidate.is_symlink():
                ref_locks.append(candidate)
        if tag is not None:
            tag_lock = git_dir / 'refs' / 'tags' / f'{tag}.lock'
            if tag_lock.exists() or tag_lock.is_symlink():
                ref_locks.append(tag_lock)
        refs_dir = git_dir / 'refs'
        if refs_dir.is_dir() and not refs_dir.is_symlink():
            for lock_path in sorted(refs_dir.rglob('*.lock')):
                if lock_path not in ref_locks:
                    ref_locks.append(lock_path)
        if ref_locks:
            first_lock = ref_locks[0]
            raise KnowledgeError(
                f'Curator repository has a stale Git ref lock at {first_lock} from an interrupted Git process; '
                'confirm no Git process is running, remove the stale lock file, and rerun recovery with the same package and reason'
            )

    def reconcile(self) -> None:
        """Discard unpublished work and return the writer to the highest tag."""
        self._verify_repo_path()
        _reject_nested_git(self.path)
        _reject_staged_nonregular(self.path)
        self._check_stale_git_locks()
        version = self.published()
        _git(self.path, 'reset', '-q', '--hard', version)
        _git(self.path, 'clean', '-fdxq')

    def commit_snapshot(self, files: dict[str, bytes], message: str) -> str:
        """Publish an exact tree, removing files omitted from the snapshot."""
        current = self.snapshot(self.published())
        next_version = f'v{_number(self.published()) + 1}'
        self._publish(files, message, next_version, delete=set(current) - set(files))
        return next_version

    def sync_tag(self, tag: str) -> None:
        """Durably sync a published Git tag ref and its enclosing ref directories."""
        _sync_published_tag(self.path, tag)

    def _reject_symlink_target(self, relative: Path) -> None:
        cursor = self.path
        for part in relative.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                raise KnowledgeError(f'{cursor}: symlink inside knowledge repository is not allowed')

    def _publish(self, files: dict[str, bytes], message: str, tag: str, *, delete: set[str] = frozenset()) -> None:
        self._verify_repo_path()
        _reject_nested_git(self.path)
        _reject_staged_nonregular(self.path)
        self._check_stale_git_locks(tag)
        targets = {_safe(name): data for name, data in files.items()}
        delete_paths = [_safe(name) for name in delete]
        for relative in delete_paths:
            self._reject_symlink_target(relative)
        for relative in targets:
            self._reject_symlink_target(relative)
        try:
            head = _git(self.path, 'rev-parse', '--verify', '-q', 'HEAD').decode().strip()
        except KnowledgeError:
            head = None
        try:
            for relative in delete_paths:
                self.path.joinpath(*relative.parts).unlink()
            for relative, data in targets.items():
                target = self.path.joinpath(*relative.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                self._reject_symlink_target(relative)
                fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o644)
                try:
                    with os.fdopen(fd, 'wb') as stream:
                        stream.write(data)
                except BaseException:
                    try:
                        os.close(fd)
                    except OSError:
                        pass
                    raise
            _git(self.path, 'add', '-A')
            _reject_staged_nonregular(self.path)
            _git(self.path, 'commit', '-q', '--no-verify', '-m', message)
            _git(self.path, 'tag', tag)
            _sync_published_tag(self.path, tag)
        except BaseException:
            # A tag may have been created even if the tagging command reported failure.
            # Never reset the branch away from a known published commit.
            try:
                published = tag in self._tags()
            except KnowledgeError:
                published = None
            if published is False:
                self._rollback(head)
            raise

    def _rollback(self, head: str | None) -> None:
        """Best effort: return the branch, index and tree to `head`. The tag is the last step,
        so a failure never leaves a new version published."""
        try:
            if head is None:
                subprocess.run(['git', 'update-ref', '-d', 'HEAD'], cwd=self.path,
                               env=_environment(), capture_output=True, check=False)
                subprocess.run(['git', 'read-tree', '--empty'], cwd=self.path,
                               env=_environment(), capture_output=True, check=False)
            else:
                subprocess.run(['git', 'reset', '-q', '--hard', head], cwd=self.path,
                               env=_environment(), capture_output=True, check=False)
            subprocess.run(['git', 'clean', '-fdxq'], cwd=self.path, env=_environment(),
                           capture_output=True, check=False)
        except OSError:
            pass


def _dump(value: object) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
