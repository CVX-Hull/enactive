"""Validate tagged curator history and publish checked snapshots under the writer lock."""
from __future__ import annotations

import argparse
from collections.abc import Iterator, Mapping
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from dataclasses import dataclass
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import time
import uuid

from harness.contracts import CURATOR_COVERAGE as COVERAGE, CURATOR_GATE as VERDICT
from harness.finish_up import sync_directory
from harness.jsonio import strict_loads

from . import check, hint_resolutions, temporal
from .check import DRAFT_ID, FACT as FACT, SUBMISSION as SUBMISSION, VERSION as _VERSION, current as current
from .containers import Drafts
from .knowledge import (
    SCHEMA, KnowledgeError, Repository, _git, _knowledge_metadata, _restore_record,
    clear_recovery_in_progress, parse_records,
    read_recovered_sessions, read_recovery_in_progress, record_recovered_session,
    recovery_invalidated_sessions, recovery_invalidated_versions, tagged_restore,
    write_recovery_in_progress,
)

_COVERAGE_KEYS = {'schema', 'session', 'actor', 'last_step'}

_RESULT_KEYS = {'schema', 'operation', 'operation_id', 'status', 'base_version', 'restored_from',
                'version', 'submission', 'session', 'from_drafts', 'diagnostics', 'restore'}


def _validate_verdict(row: object, number: int) -> None:
    if (not isinstance(row, dict) or set(row) != _RESULT_KEYS or row['schema'] != VERDICT
            or row['operation'] not in ('submission', 'restore')
            or row['status'] not in ('published', 'rejected', 'unchanged', 'unknown')
            or not isinstance(row['operation_id'], str) or not re.fullmatch(r'[0-9a-f]{32}', row['operation_id'])
            or not isinstance(row['diagnostics'], list)
            or not all(isinstance(d, str) for d in row['diagnostics'])
            or not isinstance(row['from_drafts'], list)
            or not all(isinstance(d, str) and DRAFT_ID.fullmatch(d) for d in row['from_drafts'])
            or any(v is not None and (not isinstance(v, str) or not _VERSION.fullmatch(v))
                   for v in (row['base_version'], row['restored_from'], row['version']))
            or (row['operation'] == 'restore' and
                (row['submission'] is not None or row['session'] is not None or row['from_drafts']
                 or row['base_version'] is None or row['restored_from'] is None))
            or (row['operation'] == 'submission' and
                (not _text(row['submission']) or not _text(row['session']) or row['restored_from'] is not None))
            or (row['status'] == 'rejected' and row['version'] is not None)
            or (row['status'] in ('published', 'unchanged') and row['version'] is None)
            or (row['status'] == 'published' and row['base_version'] is None)
            or (row['status'] == 'unchanged' and row['operation'] != 'restore')
            or (row['restore'] is not None and (
                row['operation'] != 'restore' or row['status'] not in ('published', 'unknown')
                or not _restore_record(row['restore']) or row['restore']['seq'] != number
                or row['restore']['target_version'] != int(row['restored_from'][1:])))
            or (row['operation'] == 'restore' and row['status'] == 'published' and row['restore'] is None)):
        raise ValueError('unsupported result')


def journal_since(repo: Repository, offset: int, number: int, *, live: bool = False) -> tuple[int, int, list[dict]]:
    """Read complete appended journal rows and return the new byte and row positions."""
    path = repo.state / 'gate.jsonl'
    rows = []
    try:
        with path.open('rb') as stream:
            stream.seek(offset)
            while line := stream.readline():
                if not line.endswith(b'\n'):
                    if live:
                        break
                    raise ValueError('incomplete gate journal row')
                offset += len(line)
                if line.strip():
                    number += 1
                    row = strict_loads(line)
                    _validate_verdict(row, number)
                    rows.append(row)
    except FileNotFoundError:
        if offset:
            raise KnowledgeError('active gate journal disappeared') from None
    except (OSError, ValueError, RecursionError, UnicodeError) as error:
        raise KnowledgeError('unsupported active gate journal; use fresh state') from error
    return offset, number, rows


def journal(repo: Repository) -> list[dict]:
    """Read the active journal only under the current result contract."""
    return journal_since(repo, 0, 0)[2]


def _tagged_trace_sessions(message: bytes) -> list[str] | None:
    """Read the software-owned trace-sessions trailer from a published submission commit."""
    for line in message.decode().splitlines():
        if line.startswith('trace-sessions: '):
            value = strict_loads(line.removeprefix('trace-sessions: '), KnowledgeError)
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                raise KnowledgeError('tagged trace-sessions metadata is invalid')
            return value
    return None


def _tagged_recovery_claim(message: bytes) -> str | None:
    """Read the software-owned recovery-claim trailer from an aborted-session restore commit."""
    for line in message.decode().splitlines():
        if line.startswith('recovery-claim: '):
            value = line.removeprefix('recovery-claim: ').strip()
            return value or None
    return None


def _read_journal_prefix(repo: Repository) -> tuple[list[dict], int, bool]:
    """Read valid journal rows; report `(rows, valid_end_offset, has_torn_tail)` when only the
    very last line is incomplete or corrupted so `_recovered_journal` can repair a torn restore append."""
    path = repo.state / 'gate.jsonl'
    rows: list[dict] = []
    offset = 0
    try:
        with path.open('rb') as stream:
            data = stream.read()
    except FileNotFoundError:
        return [], 0, False
    except OSError as error:
        raise KnowledgeError('unsupported active gate journal; use fresh state') from error
    lines = data.splitlines(keepends=True)
    for idx, line in enumerate(lines):
        is_last = idx == len(lines) - 1
        if not line.endswith(b'\n'):
            if is_last:
                return rows, offset, True
            raise KnowledgeError('unsupported active gate journal; use fresh state')
        if line.strip():
            try:
                row = strict_loads(line)
                _validate_verdict(row, len(rows) + 1)
            except (ValueError, RecursionError, UnicodeError) as error:
                raise KnowledgeError('unsupported active gate journal; use fresh state') from error
            rows.append(row)
        offset += len(line)
    return rows, offset, False


def _recovered_journal(repo: Repository) -> list[dict]:
    """The journal, with the newest tag's restore row appended first when a writer stopped between tagging that
    restore and appending its row (or left a torn trailing line while appending it). Called under the writer
    lock before every append, so at most the newest tag can lack its row."""
    rows, valid_offset, torn_tail = _read_journal_prefix(repo)
    if not (repo.path / '.git').exists():
        if torn_tail:
            raise KnowledgeError('unsupported active gate journal; use fresh state')
        return rows
    current = _git(repo.path, 'for-each-ref', '--sort=-v:refname', '--count=1', '--format=%(refname:strip=2)',
                   'refs/tags/v*').decode().strip()
    if not _VERSION.fullmatch(current):
        if torn_tail:
            raise KnowledgeError('unsupported active gate journal; use fresh state')
        return rows
    message = _git(repo.path, 'show', '-s', '--format=%B', f'refs/tags/{current}')
    target, record = tagged_restore(message)
    if target is None:
        if torn_tail:
            raise KnowledgeError('unsupported active gate journal; use fresh state')
        return rows
    fields = dict(line.split(': ', 1) for line in message.decode().splitlines() if ': ' in line)
    seq = record['seq']
    if not torn_tail and seq <= len(rows):
        held = rows[seq - 1]
        if (held['operation'] == 'restore' and held['status'] in ('published', 'unknown')
                and held['operation_id'] == fields.get('operation') and held['restore'] == record
                and held['version'] in (None, current)):
            return rows
    if seq != len(rows) + 1:
        raise KnowledgeError(f'{current}: tagged restore sequence {seq} has no place in the gate journal; '
                             'use fresh state')
    row = dict(schema=VERDICT, operation='restore', operation_id=fields.get('operation'), status='published',
               base_version=fields.get('base'), restored_from=target, version=current, submission=None, session=None,
               from_drafts=[], diagnostics=['recovered from the tagged restore commit'], restore=record)
    try:
        _validate_verdict(row, record['seq'])
    except ValueError as error:
        raise KnowledgeError(f'{current}: tagged restore commit cannot be recovered') from error
    journal_path = repo.state / 'gate.jsonl'
    encoded = (json.dumps(row, ensure_ascii=False) + '\n').encode('utf-8')
    if torn_tail:
        with journal_path.open('r+b') as handle:
            handle.seek(valid_offset)
            handle.truncate(valid_offset)
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
    else:
        with journal_path.open('ab') as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
    sync_directory(repo.state)
    return [*rows, row]


def _append_journal(repo: Repository, record: Mapping[str, object], *, atomic: bool = False) -> None:
    """Durably append one validated gate verdict row to `gate.jsonl`.

    When `atomic` is true, publish `existing + row` via a synced temp file and `os.replace`
    so a mid-write crash cannot leave a torn trailing line when no restore tag backs recovery."""
    repo.state.mkdir(parents=True, exist_ok=True)
    path = repo.state / 'gate.jsonl'
    encoded = (json.dumps(record, ensure_ascii=False) + '\n').encode('utf-8')
    if atomic:
        existing = path.read_bytes() if path.exists() else b''
        tmp = repo.state / f'.gate.jsonl.tmp.{uuid.uuid4().hex}'
        try:
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'wb') as handle:
                handle.write(existing)
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, path)
            sync_directory(repo.state)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        return
    with path.open('a', encoding='utf-8') as handle:
        handle.write(encoded.decode('utf-8'))
        handle.flush()
        os.fsync(handle.fileno())
    sync_directory(repo.state)


def _sync_journal(repo: Repository) -> None:
    """Sync an existing `gate.jsonl` and its directory before publishing a restore tag."""
    path = repo.state / 'gate.jsonl'
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    except FileNotFoundError:
        return
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise KnowledgeError('unsupported active gate journal; use fresh state')
        os.fsync(fd)
    finally:
        os.close(fd)
    sync_directory(repo.state)


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _coverage(coverage: object) -> dict:
    if not (isinstance(coverage, dict) and set(coverage) == _COVERAGE_KEYS and coverage['schema'] == COVERAGE
            and _text(coverage['session']) and (coverage['actor'] is None or _text(coverage['actor']))
            and (coverage['last_step'] is None or type(coverage['last_step']) is int)):
        raise KnowledgeError(f'coverage must be a {COVERAGE} stamp from the runner')
    return coverage


def _failed_publication(repo: Repository, version: str) -> tuple[str, str | None]:
    """A failed lookup cannot establish that publication did not happen."""
    try:
        return ('unknown', version) if version in repo._tags() else ('rejected', None)
    except KnowledgeError:
        return 'unknown', None


@dataclass(frozen=True)
class _ValidatedHistory:
    game: str
    commits: dict[str, str]
    origins: dict[str, tuple[str, str, str]]
    identities: set[str]
    state_keys: set[str]
    reservations: dict


def published_history(repo: Repository) -> tuple[Mapping[str, dict[str, bytes]], set[str], dict, set[str]]:
    """Return every verified published version's files, retired keys, aliases, and claims."""
    return _history(repo)


def _history(repo: Repository) -> tuple[Mapping[str, dict[str, bytes]], set[str], dict, set[str]]:
    """Verify every tagged commit on each call, read snapshot files lazily, and validate new tags in causal order."""
    required = {'knowledge.json', 'facts.jsonl', 'provenance.json'}
    snapshots = repo.snapshots()
    commits = {version: snapshots.commit(version) for version in snapshots}

    cached = repo._validated_history
    if cached is not None and cached.game != repo.game:
        cached = None
    if cached is None:
        origins, identities, keys, reservations = {}, set(), set(), check.empty_reservations()
    else:
        for version, oid in cached.commits.items():
            if commits.get(version) != oid:
                raise KnowledgeError(f'incompatible history at {version}: published commit changed')
        origins, identities, keys = cached.origins.copy(), cached.identities.copy(), cached.state_keys.copy()
        reservations = deepcopy(cached.reservations)

    schema_valid: set[str] = set()
    history = temporal.PinnedHistory(snapshots)
    uncached = [version for version in snapshots if cached is None or version not in cached.commits]
    if uncached:
        with snapshots.reading():
            for version in uncached:
                files = snapshots[version]
                try:
                    # Live curation accepts only the current snapshot layout.
                    if set(files) - {'coverage.json'} != required:
                        raise ValueError('unsupported snapshot layout')
                    if _knowledge_metadata(files['knowledge.json']) != {'schema': SCHEMA, 'game': repo.game}:
                        raise ValueError('foreign knowledge metadata')
                    provenance = strict_loads(files['provenance.json'])
                    raw_lines = [line for line in files['facts.jsonl'].decode().split('\n') if line.strip()]
                    rows = [strict_loads(line) for line in raw_lines]
                    json.dumps((rows, provenance), ensure_ascii=False, allow_nan=False).encode('utf-8')
                    coverage = _coverage(strict_loads(files['coverage.json'])) if 'coverage.json' in files else None
                    records = check.validate_snapshot(rows, provenance, repo.game, version, coverage=coverage,
                                                      _raw_lines=raw_lines, _schema_valid=schema_valid, history=history)
                    if 'last_admission' in provenance:
                        admission = provenance['last_admission']
                        citations = admission['citations']
                        if (set(admission) != {'coverage', 'citations'} or not isinstance(citations, list)
                                or len(citations) != len(set(citations))
                                or any(frame not in provenance['frames'] for frame in citations)):
                            raise ValueError('invalid admission provenance')
                        _coverage(admission['coverage'])
                    check._merge_sessions(reservations, provenance)
                    for identity, record in records.items():
                        claimed = record['published_in'], record['record'], record['session']
                        if claimed[0] == version:
                            origins.setdefault(identity, claimed)
                        if origins.get(identity) != claimed:
                            raise ValueError('invalid record origin')
                    if version != 'v0':
                        msg = _git(repo.path, 'show', '-s', '--format=%B', f'refs/tags/{version}')
                        if tagged_restore(msg)[0] is None and _tagged_trace_sessions(msg) is None:
                            raise ValueError('publication lacks required trace-sessions attribution')
                except (ValueError, KeyError, TypeError, RecursionError) as error:
                    raise KnowledgeError(f'incompatible history at {version}: {error}') from error
                identities.update(check.owner(record) for record in rows)
                keys.update(check.state_keys(rows))
                if identities & keys:
                    raise KnowledgeError(f'incompatible history at {version}: state_key collides with record ID or slug')
    repo._validated_history = _ValidatedHistory(repo.game, commits, origins, identities, keys, reservations)
    return snapshots, identities.copy(), deepcopy(reservations), keys.copy()


def _publication(candidate: check.Candidate, coverage: dict, session_kind: str) -> dict[str, bytes]:
    coverage = _coverage(coverage)
    provenance = candidate.provenance
    if session_kind == 'admission':
        citations = set(candidate.admission_citations)
        previous = provenance.get('last_admission', {})
        if previous.get('coverage', {}).get('session') == coverage['session']:
            citations.update(previous['citations'])
        provenance['last_admission'] = dict(coverage=coverage, citations=sorted(citations))
    return {'facts.jsonl': ''.join(json.dumps(item, ensure_ascii=False) + '\n'
                                   for item in candidate.records).encode(),
            'coverage.json': (json.dumps(coverage, indent=2) + '\n').encode(),
            'provenance.json': (json.dumps(provenance, indent=2) + '\n').encode()}


def _verify_state_and_repo(repo: Repository) -> None:
    repo._verify_repo_path()
    for name in ('lock', 'gate.jsonl'):
        candidate = repo.state / name
        if candidate.is_symlink():
            raise KnowledgeError(f'{candidate}: symlink inside curator state directory is not allowed')


def gate(repo: Repository, submission_dir: Path, *, session_id: str,
         window_frames: dict[str, dict], coverage: dict, session_kind: str,
         session_labels: dict[str, dict] | None = None) -> dict:
    """Check and publish one submission, with a software-owned coverage stamp."""
    if session_kind not in check.SESSION_KINDS:
        raise KnowledgeError('unknown session kind')
    if session_labels is None:
        session_labels = getattr(window_frames, 'sessions', {})
    _verify_state_and_repo(repo)
    repo.state.mkdir(parents=True, exist_ok=True)
    _recovered_journal(repo)
    submission_dir = Path(submission_dir)
    data, diagnostics, _ = check.read_submission(submission_dir)
    base = data.get('base_version') if isinstance(data, dict) else None
    drafts = data.get('from_drafts') if isinstance(data, dict) else None
    verdict = {
        'schema': VERDICT, 'operation': 'submission', 'operation_id': uuid.uuid4().hex,
        'submission': submission_dir.name, 'session': session_id, 'status': 'rejected',
        'base_version': base if isinstance(base, str) and _VERSION.fullmatch(base) else None,
        'restored_from': None, 'version': None, 'restore': None,
        'from_drafts': drafts if isinstance(drafts, list)
        and all(isinstance(item, str) and DRAFT_ID.fullmatch(item) for item in drafts) else [],
        'diagnostics': diagnostics,
    }
    attempted_version = None
    try:
        if not diagnostics:
            base = repo.published()
            diagnostics.extend(check.base_diagnostics(data, base))
        if not diagnostics:
            in_progress = read_recovery_in_progress(repo.state)
            if in_progress is not None:
                diagnostics.append(
                    f'aborted-session recovery rollback for session {in_progress["session_id"]} '
                    'is still in progress'
                )
        if not diagnostics:
            snapshots, reserved_ids, reserved_sessions, reserved_state_keys = _history(repo)
            recovered_sessions = {
                **read_recovered_sessions(repo.state),
                **recovery_invalidated_sessions(snapshots),
            }
            blocked_sessions = sorted({
                sid for sid in (session_id, *session_labels)
                if sid in recovered_sessions
            })
            if blocked_sessions:
                for sid in blocked_sessions:
                    diagnostics.append(
                        f'session {sid} was invalidated by aborted-session recovery {recovered_sessions[sid]}'
                    )
            else:
                snapshot = snapshots[base]
                records = [json.loads(line) for line in snapshot['facts.jsonl'].decode().split('\n') if line.strip()]
                candidate, problems = check.evaluate(
                    data, base_records=records, base_provenance=json.loads(snapshot['provenance.json']),
                    game=repo.game, base_version=base, reserved_ids=reserved_ids, reserved_sessions=reserved_sessions,
                    session_id=session_id, window_frames=window_frames, session_kind=session_kind,
                    session_labels=session_labels, declared_axes=check.declared_axes(reserved_sessions, session_labels),
                    reserved_state_keys=reserved_state_keys, history=temporal.PinnedHistory(snapshots), coverage=coverage)
                diagnostics.extend(problems)
                if candidate is not None and recovered_sessions:
                    prefixes = tuple((f'{sid}-', sid) for sid in recovered_sessions)
                    cited_recovered = {
                        sid
                        for row in candidate.records
                        if row.get('record') == 'fact'
                        for citation in (row.get('citations') or ())
                        if isinstance(citation, str)
                        for prefix, sid in prefixes
                        if citation.startswith(prefix)
                    }
                    if cited_recovered:
                        for sid in sorted(cited_recovered):
                            diagnostics.append(
                                f'submission cites recovered session {sid} '
                                f'(invalidated by {recovered_sessions[sid]})'
                            )
                        candidate = None
                if candidate is not None:
                    files = _publication(candidate, coverage, session_kind)
                    summary = data['summary'].strip().splitlines()[0] if data['summary'].strip() else 'no summary'
                    trace_sessions = sorted(session_labels)
                    message = (f'Publish {candidate.version}: {summary!r}\n\noperation: {verdict["operation_id"]}\n'
                               f'session: {session_id}\nsubmission: {submission_dir.name!r}\n'
                               f'trace-sessions: {json.dumps(trace_sessions)}')
                    repo.reconcile()
                    attempted_version = candidate.version
                    verdict['version'] = repo.commit(files, message)
                    verdict['status'] = 'published'
    except (KnowledgeError, OSError, UnicodeError) as error:
        if attempted_version is not None:
            verdict['status'], verdict['version'] = _failed_publication(repo, attempted_version)
        diagnostics.append(f'publication failed: {error}')
    try:
        _append_journal(repo, verdict, atomic=True)
    except OSError:
        verdict['status'] = 'unknown'
        diagnostics.append('result reporting failed')
    return verdict


def restore(repo: Repository, *, expected_base: str, target: str) -> dict:
    """Restore an existing compatible snapshot while holding the session writer lock."""
    if not all(isinstance(v, str) and _VERSION.fullmatch(v) for v in (expected_base, target)):
        raise KnowledgeError('restore versions must be version tags')
    with hold_repository_lock(repo):
        position = len(_recovered_journal(repo)) + 1
        result = dict(schema=VERDICT, operation='restore', operation_id=uuid.uuid4().hex,
                      status='rejected', base_version=expected_base, restored_from=target, version=None,
                      submission=None, session=None, from_drafts=[], diagnostics=[], restore=None)
        next_version = None
        failure = 'incompatible or unavailable history'
        try:
            current = repo.published()
            in_progress = read_recovery_in_progress(repo.state)
            if in_progress is not None:
                failure = 'recovery rollback in progress'
                raise KnowledgeError(
                    f'aborted-session recovery rollback for session {in_progress["session_id"]} '
                    'is still in progress'
                )
            try:
                hint_resolutions.validate_editorial_generation(repo.state)
            except (OSError, ValueError, RecursionError) as error:
                failure = 'incompatible editorial state'
                raise KnowledgeError(f'incompatible editorial state: {error}') from error
            snapshots, _, _, _ = _history(repo)
            if expected_base != current:
                failure = 'stale base'
                raise KnowledgeError('stale base')
            if target not in snapshots:
                failure = 'unknown target'
                raise KnowledgeError('unknown target')
            invalidated = recovery_invalidated_versions(snapshots)
            if target in invalidated:
                failure = 'recovery-invalidated target'
                raise KnowledgeError(
                    f'{target} was invalidated by aborted-session recovery {invalidated[target]}'
                )
            # Verify both target and current snapshot bytes before modifying the worktree.
            target_files = snapshots[target]
            current_files = snapshots[current]
            failure = 'publication failed'
            repo.reconcile()
            if target_files == current_files:
                result['status'], result['version'] = 'unchanged', current
            else:
                _sync_journal(repo)
                next_version = f'v{int(current[1:]) + 1}'
                result['restore'] = dict(seq=position, wall=time.time(), target_version=int(target[1:]))
                metadata = json.dumps(result['restore'])
                message = (f'Restore {target} as {next_version}\n\noperation: {result["operation_id"]}\n'
                           f'base: {current}\nrestored-from: {target}\nrestore: {metadata}')
                result['version'] = repo.commit_snapshot(target_files, message)
                result['status'] = 'published'
        except (KnowledgeError, OSError, UnicodeError) as error:
            if next_version:
                result['status'], result['version'] = _failed_publication(repo, next_version)
            result['diagnostics'].append(failure)
        if result['status'] == 'rejected':
            result['restore'] = None
        try:
            _append_journal(repo, result, atomic=result['status'] in ('rejected', 'unchanged'))
        except OSError:
            result['status'] = 'unknown'
            result['diagnostics'].append('result reporting failed')
        return result


def _open_repository_lock(repo: Repository, *, shared: bool = False, error_cls=KnowledgeError):
    """Validate repo/state and acquire a non-blocking non-truncating O_NOFOLLOW lock file."""
    try:
        _verify_state_and_repo(repo)
    except KnowledgeError as error:
        if error_cls is KnowledgeError:
            raise
        raise error_cls(str(error)) from error
    repo.state.mkdir(parents=True, exist_ok=True)
    lock_path = repo.state / 'lock'
    state_fd = -1
    lock = None
    try:
        try:
            state_fd = os.open(repo.state, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            fd = os.open('lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600, dir_fd=state_fd)
        except OSError as error:
            raise error_cls(f'{lock_path}: cannot open curator lock: {error}') from error
        lock = os.fdopen(fd, 'r+b')
        mode = (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | fcntl.LOCK_NB
        try:
            fcntl.flock(lock, mode)
        except BlockingIOError as error:
            raise error_cls('Another curator session holds this repository') from error
        try:
            _verify_state_and_repo(repo)
            state_fd_stat = os.fstat(state_fd)
            state_path_stat = os.lstat(repo.state)
            lock_fd_stat = os.fstat(lock.fileno())
            lock_dir_stat = os.lstat('lock', dir_fd=state_fd)
            lock_path_stat = os.lstat(lock_path)
        except (KnowledgeError, OSError) as error:
            raise error_cls(f'{lock_path}: curator lock verification failed: {error}') from error
        if (not stat.S_ISDIR(state_path_stat.st_mode)
                or (state_fd_stat.st_dev, state_fd_stat.st_ino) != (state_path_stat.st_dev, state_path_stat.st_ino)
                or not stat.S_ISREG(lock_fd_stat.st_mode)
                or (lock_fd_stat.st_dev, lock_fd_stat.st_ino) != (lock_dir_stat.st_dev, lock_dir_stat.st_ino)
                or (lock_fd_stat.st_dev, lock_fd_stat.st_ino) != (lock_path_stat.st_dev, lock_path_stat.st_ino)):
            raise error_cls(f'{lock_path}: repository lock or state directory replaced during lock acquisition')
        return lock
    except BaseException:
        if lock is not None:
            lock.close()
        raise
    finally:
        if state_fd >= 0:
            os.close(state_fd)


@contextmanager
def hold_repository_lock(repo: Repository, *, shared: bool = False, error_cls=KnowledgeError) -> Iterator[None]:
    """Hold the repository's non-blocking exclusive (or shared) lock for the duration of an operation."""
    lock = _open_repository_lock(repo, shared=shared, error_cls=error_cls)
    try:
        yield
    finally:
        try:
            fcntl.flock(lock, fcntl.LOCK_UN)
        finally:
            lock.close()


def _verify_clean_after_recovery(repo: Repository, snapshots: Mapping[str, dict[str, bytes]],
                                 recovery_version: str, session_id: str,
                                 *, claim_id: str | None = None) -> None:
    """Verify no tag after `recovery_version`, live fact, or editorial state reintroduced `session_id`."""
    current = repo.published()
    version_num = int(recovery_version[1:])
    current_num = int(current[1:])
    if current_num < version_num:
        raise ValueError(f'Current curator version {current} precedes recovery tag {recovery_version}')
    repo.sync_tag(recovery_version)
    sync_directory(repo.state)
    aborted_versions: set[str] = set()
    for num in range(1, version_num + 1):
        ver = f'v{num}'
        msg = _git(repo.path, 'show', '-s', '--format=%B', f'refs/tags/{ver}')
        if tagged_restore(msg)[0] is not None:
            continue
        trace_sessions = _tagged_trace_sessions(msg)
        if trace_sessions is not None and session_id in trace_sessions:
            aborted_versions.add(ver)
    for num in range(version_num + 1, current_num + 1):
        ver = f'v{num}'
        msg = _git(repo.path, 'show', '-s', '--format=%B', f'refs/tags/{ver}')
        restored_target = tagged_restore(msg)[0]
        if restored_target is not None:
            if restored_target in aborted_versions:
                raise ValueError(
                    f'Curator recovery invalidated: {ver} restored aborted version {restored_target}')
            continue
        trace_sessions = _tagged_trace_sessions(msg)
        if trace_sessions is None:
            raise ValueError(
                f'Curator recovery invalidated: {ver} lacks required trace-sessions attribution')
        if session_id in trace_sessions:
            raise ValueError(
                f'Curator recovery invalidated: {ver} attributes new publication to aborted session {session_id}')
    session_prefix = f'{session_id}-'
    for row in parse_records(snapshots[current]['facts.jsonl']):
        if row.get('record') != 'fact':
            continue
        if row.get('published_in') in aborted_versions:
            raise ValueError(
                f'Curator recovery invalidated: current {current} contains fact from aborted version '
                f'{row.get("published_in")}')
        if any(isinstance(c, str) and c.startswith(session_prefix) for c in (row.get('citations') or ())):
            raise ValueError(
                f'Curator recovery invalidated: current {current} cites aborted session {session_id}')
    hint_resolutions.verify_aborted_editorial_clean(
        repo.state, session_id, aborted_versions, claim_id=claim_id,
    )
    if (repo.state / 'drafts').is_dir():
        drafts_store = Drafts(repo.state)
        for manifest in drafts_store.list():
            if drafts_store._touches_excluded(manifest, {session_id}):
                raise ValueError(
                    f'Curator recovery invalidated: active draft {manifest["id"]!r} still touches '
                    f'aborted session {session_id}'
                )


_HEX32 = re.compile(r'^[0-9a-f]{32}\Z')


def restore_aborted_session(repo: Repository, *, target: str, session_id: str,
                            claim_id: str, lineage: str | None = None,
                            _locked: bool = False) -> dict:
    """Atomically verify that every publication after `target` came only from `session_id`
    (with no intervening operator restore or foreign provenance change) and restore `target`
    while holding the repository writer lock."""
    if not isinstance(target, str) or not _VERSION.fullmatch(target):
        raise KnowledgeError('restore target must be a version tag')
    if not isinstance(session_id, str) or not _HEX32.fullmatch(session_id):
        raise KnowledgeError('restore session_id must be a 32-hex identifier')
    if not isinstance(claim_id, str) or not _HEX32.fullmatch(claim_id):
        raise KnowledgeError('restore claim_id must be a 32-hex identifier')
    _verify_state_and_repo(repo)
    repo.state.mkdir(parents=True, exist_ok=True)
    with (nullcontext() if _locked else hold_repository_lock(repo)):
        _verify_state_and_repo(repo)
        in_progress = read_recovery_in_progress(repo.state)
        if in_progress is not None and (
            in_progress.get('claim_id') != claim_id or in_progress.get('session_id') != session_id
        ):
            raise KnowledgeError(
                f'another aborted-session recovery rollback ({in_progress["session_id"]}) is still in progress'
            )
        position = len(_recovered_journal(repo)) + 1
        current = repo.published()
        snapshots, _, _, _ = _history(repo)
        if target not in snapshots:
            raise KnowledgeError(f'unknown target {target}')
        target_files = snapshots[target]
        current_files = snapshots[current]
        target_num = int(target[1:])
        current_num = int(current[1:])
        if current_num < target_num:
            raise KnowledgeError(f'current version {current} precedes target {target}')
        # `target` (from frozen delivered-knowledge.json) is a lower bound: unrelated versions
        # published before `session_id`'s first publication remain intact. Find the first commit
        # attributed to `session_id` after `target` (if any) and treat its predecessor as the exact
        # pre-admission rollback target.
        first_aborted_num = None
        for num in range(target_num + 1, current_num + 1):
            ver = f'v{num}'
            msg = _git(repo.path, 'show', '-s', '--format=%B', f'refs/tags/{ver}')
            if tagged_restore(msg)[0] is not None:
                continue
            trace_sessions = _tagged_trace_sessions(msg)
            if trace_sessions is None:
                raise KnowledgeError(
                    f'{ver}: publication lacks required trace-sessions attribution for aborted-session recovery')
            if session_id in trace_sessions:
                first_aborted_num = num
                break
        if first_aborted_num is None:
            effective_target_num = current_num
            effective_target = current
            target_files = current_files
            rolled_back_versions: set[str] = set()
            already_restored = True
        else:
            effective_target_num = first_aborted_num - 1
            effective_target = f'v{effective_target_num}'
            target_files = snapshots[effective_target]
            rolled_back_versions = {f'v{num}' for num in range(first_aborted_num, current_num + 1)}
            already_restored = False
            session_prefix = f'{session_id}-'
            prior_sessions: dict[str, dict] = {}
            for num in range(0, effective_target_num + 1):
                prov = strict_loads(snapshots[f'v{num}']['provenance.json'].decode('utf-8'), KnowledgeError)
                for sid, meta in (prov.get('sessions') or {}).items():
                    prior_sessions.setdefault(sid, meta)
            for num in range(first_aborted_num, current_num + 1):
                ver, prev_ver = f'v{num}', f'v{num - 1}'
                msg = _git(repo.path, 'show', '-s', '--format=%B', f'refs/tags/{ver}')
                restored_target = tagged_restore(msg)[0]
                if restored_target is not None:
                    if (claim_id is not None and _tagged_recovery_claim(msg) == claim_id
                            and restored_target == effective_target):
                        if num == current_num and target_files == current_files:
                            already_restored = True
                            break
                        if snapshots[ver] == target_files:
                            try:
                                Drafts(repo.state).invalidate_sessions({session_id})
                                _verify_clean_after_recovery(
                                    repo, snapshots, ver, session_id, claim_id=claim_id,
                                )
                            except (OSError, ValueError) as error:
                                raise KnowledgeError(str(error)) from error
                            record_recovered_session(repo.state, session_id, ver)
                            clear_recovery_in_progress(repo.state)
                            return dict(
                                schema=VERDICT, operation='restore', operation_id=None, status='unchanged',
                                base_version=current, restored_from=effective_target, version=ver,
                                submission=None, session=None, from_drafts=[], diagnostics=[], restore=None,
                            )
                        raise KnowledgeError(f'{ver}: subsequent publication followed recovery restore for claim {claim_id}')
                    raise KnowledgeError(f'{ver}: intervening restore cannot be overwritten by aborted-session recovery')
                trace_sessions = _tagged_trace_sessions(msg)
                if trace_sessions != [session_id]:
                    raise KnowledgeError(
                        f'{ver}: publication is not attributed exclusively to aborted session {session_id}')
                prev_prov = strict_loads(snapshots[prev_ver]['provenance.json'].decode('utf-8'), KnowledgeError)
                cur_prov = strict_loads(snapshots[ver]['provenance.json'].decode('utf-8'), KnowledgeError)
                prev_sessions = prev_prov.get('sessions') or {}
                cur_sessions = cur_prov.get('sessions') or {}
                for sid, meta in prev_sessions.items():
                    if sid != session_id and cur_sessions.get(sid) != meta:
                        raise KnowledgeError(f'{ver}: modified or deleted provenance for session {sid}')
                for sid, meta in cur_sessions.items():
                    if sid != session_id and prev_sessions.get(sid) != meta and prior_sessions.get(sid) != meta:
                        raise KnowledgeError(f'{ver}: contains publication from another session {sid}')
                prev_frames = prev_prov.get('frames') or {}
                cur_frames = cur_prov.get('frames') or {}
                for fid, meta in prev_frames.items():
                    if not fid.startswith(session_prefix) and cur_frames.get(fid) != meta:
                        raise KnowledgeError(f'{ver}: modified or deleted frame provenance {fid}')
                for fid, meta in cur_frames.items():
                    if not fid.startswith(session_prefix) and prev_frames.get(fid) != meta:
                        raise KnowledgeError(f'{ver}: contains frame from another session {fid}')
                for row in parse_records(snapshots[ver]['facts.jsonl']):
                    if row.get('published_in') == ver and row.get('record') == 'fact':
                        for citation in row.get('citations') or ():
                            if not isinstance(citation, str):
                                raise KnowledgeError(f'{ver}: fact cites non-string frame')
                            if not citation.startswith(session_prefix) and citation not in prev_frames:
                                raise KnowledgeError(f'{ver}: fact cites frame outside aborted session')
        try:
            editorial_action, editorial_baseline = hint_resolutions.plan_aborted_editorial_rollback(
                repo.state, session_id, rolled_back_versions, claim_id=claim_id,
            )
        except (OSError, ValueError, RecursionError) as error:
            raise KnowledgeError(f'editorial rollback check failed: {error}') from error
        if already_restored or target_files == current_files:
            write_recovery_in_progress(
                repo.state, claim_id=claim_id, session_id=session_id, target=effective_target,
            )
            repo.sync_tag(current)
            sync_directory(repo.state)
            try:
                hint_resolutions.apply_aborted_editorial_rollback(
                    repo.state, session_id, editorial_action, editorial_baseline, claim_id=claim_id,
                )
                Drafts(repo.state).invalidate_sessions({session_id})
            except (OSError, ValueError, RecursionError) as error:
                raise KnowledgeError(f'editorial rollback failed: {error}') from error
            record_recovered_session(repo.state, session_id, current)
            clear_recovery_in_progress(repo.state)
            return dict(schema=VERDICT, operation='restore', operation_id=None, status='unchanged',
                        base_version=current, restored_from=effective_target, version=current,
                        submission=None, session=None, from_drafts=[], diagnostics=[], restore=None)
        write_recovery_in_progress(
            repo.state, claim_id=claim_id, session_id=session_id, target=effective_target,
        )
        result = dict(schema=VERDICT, operation='restore', operation_id=uuid.uuid4().hex,
                      status='rejected', base_version=current, restored_from=effective_target, version=None,
                      submission=None, session=None, from_drafts=[], diagnostics=[], restore=None)
        next_version = f'v{current_num + 1}'
        try:
            repo.reconcile()
            _sync_journal(repo)
            result['restore'] = dict(seq=position, wall=time.time(), target_version=effective_target_num)
            metadata = json.dumps(result['restore'])
            claim_trailer = f'\nrecovery-claim: {claim_id}'
            recovered_trailer = f'\nrecovered-session: {session_id}'
            message = (f'Restore {effective_target} as {next_version}\n\noperation: {result["operation_id"]}\n'
                       f'base: {current}\nrestored-from: {effective_target}\nrestore: {metadata}'
                       f'{claim_trailer}{recovered_trailer}')
            result['version'] = repo.commit_snapshot(target_files, message)
            result['status'] = 'published'
        except (KnowledgeError, OSError, UnicodeError) as error:
            result['status'], result['version'] = _failed_publication(repo, next_version)
            detail = str(error) if ('stale Git index lock' in str(error) or 'stale Git ref lock' in str(error)) else 'publication failed'
            result['diagnostics'].append(detail)
        if result['status'] == 'rejected':
            result['restore'] = None
        try:
            _append_journal(repo, result, atomic=result['status'] in ('rejected', 'unchanged'))
        except OSError:
            result['status'] = 'unknown'
            result['diagnostics'].append('result reporting failed')
        if result['status'] == 'published':
            try:
                hint_resolutions.apply_aborted_editorial_rollback(
                    repo.state, session_id, editorial_action, editorial_baseline, claim_id=claim_id,
                )
                Drafts(repo.state).invalidate_sessions({session_id})
            except (OSError, ValueError, RecursionError) as error:
                raise KnowledgeError(f'editorial rollback failed: {error}') from error
            record_recovered_session(repo.state, session_id, result['version'])
            clear_recovery_in_progress(repo.state)
        elif result['status'] == 'rejected':
            clear_recovery_in_progress(repo.state)
        return result


def verify_recovery_tag(repo: Repository, version: str, commit: str, claim_id: str, *,
                        status: str, session_id: str, _locked: bool = False) -> None:
    """Revalidate a previously persisted curator recovery tag, live tip, and editorial generation under lock."""
    if status not in ('published', 'unchanged'):
        raise ValueError(f'Invalid curator recovery completion status: {status!r}')
    if not isinstance(claim_id, str) or not _HEX32.fullmatch(claim_id):
        raise ValueError(f'Invalid curator recovery claim_id: {claim_id!r}')
    if not isinstance(session_id, str) or not _HEX32.fullmatch(session_id):
        raise ValueError(f'Invalid curator recovery session_id: {session_id!r}')
    with (nullcontext() if _locked else hold_repository_lock(repo)):
        if not isinstance(version, str) or not isinstance(commit, str) or version not in repo._tags():
            raise ValueError(f'Curator recovery completion tag {version!r} is missing from repository')
        if repo.tag_commit(version) != commit:
            raise ValueError(f'Curator recovery completion tag {version!r} commit disagrees with repository')
        if status == 'published':
            message = _git(repo.path, 'show', '-s', '--format=%B', f'refs/tags/{version}')
            if _tagged_recovery_claim(message) != claim_id:
                raise ValueError(f'Curator recovery completion tag {version!r} does not bind claim {claim_id}')
        snapshots, _, _, _ = _history(repo)
        _verify_clean_after_recovery(repo, snapshots, version, session_id, claim_id=claim_id)


def main() -> None:
    parser = argparse.ArgumentParser(description='Restore a compatible published knowledge snapshot')
    parser.add_argument('operation', choices=['restore'])
    parser.add_argument('root', type=Path)
    parser.add_argument('--game', required=True)
    parser.add_argument('--expected-base', required=True)
    parser.add_argument('--target', required=True)
    args = parser.parse_args()
    print(json.dumps(restore(Repository(args.root, args.game), expected_base=args.expected_base, target=args.target)))


if __name__ == '__main__':
    main()
