"""Ephemeral curator sessions (ADR 009's coding-agent curator direction; #453).

`run_session` builds a fresh workspace (trace window, published knowledge, brief, workbench,
open drafts), runs a coding-agent host in it under the curator sandbox, and always closes out:
it collects submissions and drafts, gates each submission in order (after a clean exit or a validated provider-error prefix),
updates draft lifecycles, seals the session record and deletes the workspace. One session runs
at a time per knowledge repository. See docs/design/curator-session.md.

Everything the curator wrote is examined without following links before it is copied: a
symbolic link or special file in a writable directory, or a writable directory replaced by one,
is refused and never followed.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from copy import deepcopy
from dataclasses import dataclass, field
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import time
import uuid

from harness.contracts import CONTAINER_MANIFEST, MAX_CURATOR_ARTIFACT_BYTES
from harness.jsonio import canonical, strict_loads
from harness.trace.projection import excluded_evidence, project, verified_world
from harness.trace.sidecar import validate

from . import check, hint_resolutions, hygiene, sandbox, temporal, type_usage
from .containers import Drafts, UnsafeTree, discard_staging, read_tree, write_generation, write_tree
from .gate import _history, gate, journal as gate_journal
from .window import (FULL, STAGED_SLICE, Window, coverage as window_coverage, restrict, positions, grooming_context,
                     hint_sources, opening_frames, window_hints)
from .knowledge import KnowledgeError, Repository

TRACE_PACKAGE = Path(__file__).resolve().parents[1]/'trace'
WRITABLE = ('submissions', 'drafts', 'resolutions', 'scratch')
WORKBENCH_DEPENDENCIES = ('numpy', 'PIL', 'jsonschema', 'jsonschema_specifications', 'referencing', 'attrs', 'rpds')
PROVIDER_ERROR_EXIT_CODE = 75
FLEX_DEFERRED_EXIT_CODE = 76
REQUEST_LIMIT = 'request-limit'
REQUEST_LIMIT_REJECTED = 'request-limit-rejected'
MAX_SUBMISSIONS_BYTES = 16 << 20
GROOMING_MAX_ROWS = 40
GROOMING_MAX_BYTES = 12_288


class SessionError(RuntimeError):
    """A session could not start (another is running, or its inputs are missing)."""


@dataclass(frozen=True)
class SessionConfig:
    """How to run the host. `argv` runs with the workspace as its working directory."""
    argv: tuple[str, ...]
    tools: tuple[Path, ...] = ()
    grooming_brief: Path | None = None
    limits: sandbox.Limits = field(default_factory=lambda: sandbox.Limits(wall_seconds=600))
    proxy_port: int | None = None
    extra_env: dict[str, str] = field(default_factory=dict)
    host: dict = field(default_factory=dict)  # recorded identity: name, version, model
    expected_brief_sha256: str | None = None
    expected_trace_manifest_sha256: str | None = None


def _remove(path: Path) -> None:
    """Delete a tree the curator may have made unreadable, read-only or immutable."""
    def unlock(target: str) -> None:
        try:
            chflags = getattr(os, 'chflags', None)
            if chflags is not None:
                chflags(target, 0, follow_symlinks=False)
        except (OSError, NotImplementedError):
            pass

    def fix(function, target, _excinfo):
        parent = os.path.dirname(target)
        unlock(parent)
        os.chmod(parent, stat.S_IRWXU)
        unlock(target)
        if os.path.isdir(target) and not os.path.islink(target):
            os.chmod(target, stat.S_IRWXU)
        function(target)

    def open_up(directory_fd: int) -> None:
        # Make every directory searchable and writable through descriptors, never by path, so a
        # writer that survived the stop cannot redirect the change with a swapped link.
        with os.scandir(directory_fd) as listing:
            children = [entry.name for entry in listing if entry.is_dir(follow_symlinks=False)]
        for name in children:
            try:
                os.chmod(name, stat.S_IRWXU, dir_fd=directory_fd, follow_symlinks=False)
                child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory_fd)
            except (OSError, NotImplementedError):
                continue
            try:
                open_up(child)
            finally:
                os.close(child)

    if not os.path.lexists(path):
        return
    if os.path.isdir(path) and not os.path.islink(path):
        unlock(str(path))
        try:
            root = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        except OSError:
            root = None
        if root is not None:
            try:
                open_up(root)
            except OSError:
                pass
            finally:
                os.close(root)
        # rmtree is descriptor-based; file flags are cleared only for an entry it cannot remove
        # (Python has no descriptor-relative chflags on macOS; recorded as a residual risk).
        shutil.rmtree(path, onexc=fix)
    else:
        os.unlink(path)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dependency_roots() -> tuple[Path, ...]:
    """Directories holding the workbench's third-party packages, readable and importable in a session."""
    roots: list[Path] = []
    for name in WORKBENCH_DEPENDENCIES:
        spec = importlib.util.find_spec(name)
        if spec is None or spec.origin is None:
            raise SessionError(f'The workbench needs {name}, which is not installed')
        root = Path(spec.origin).resolve().parents[1]
        if root not in roots:
            roots.append(root)
    return tuple(roots)


def _plain_directory(path: Path) -> bool:
    try:
        return stat.S_ISDIR(os.lstat(path).st_mode)
    except OSError:
        return False


def _error(exc: BaseException) -> str:
    return f'{type(exc).__name__}: {exc}'


def brief(repo: Repository, version: str, trace_manifest: dict, drafts: list[dict], session_kind: str = 'admission',
          *, history: temporal.PinnedHistory | None = None, window_frames: dict | None = None,
          hint_frames: Sequence[str] = (), player_hints: Sequence[dict] = (),
          pending_hints: Sequence[dict] = (), delayed_questions: Sequence[dict] = ()) -> str:
    """Software-written brief: what is new, open and stale drafts, recent gate results, axes and tag usage.

    Names the curator chose (submission and draft directories) are shown `repr`-escaped, so a
    name cannot inject Markdown or lines into a later session's brief.
    """
    lines = ['# Session brief', '', f'Session kind: {session_kind}.', '', f'Published knowledge: `{version}` (read-only copy in `knowledge/`).', '',
             '## Trace window', '']
    for session in trace_manifest['sessions']:
        actors = ', '.join(f"{a['directory']} ({a['steps']} steps, {a['frames']} frames)" for a in session['actors'])
        lines.append(f"- `{session['name']}`: {actors}")
    window = trace_manifest.get('window')
    if window:
        lines += ['', f"This trace is a window of {window['steps_available']} supplied steps for actor `{window['actor']}` "
                      f"(canonical `seq` {window['first']} to {window['last']}), and nothing else. "
                      'Frames outside it are not in the trace and cannot be cited. The step numbers are the store\'s '
                      'canonical `seq` in `steps.jsonl`.']
        opening = opening_frames(window_frames or {}, hint_frames=hint_frames)
        if opening:
            lines += ['', 'Inspect these opening frames in order before spending the image budget on other steps:',
                      *(f"- Step {position['step']}: `{frame}`"
                        + (' (cited by a player hint)' if frame in hint_frames else '')
                        for frame, position in opening)]
    if session_kind == 'hygiene':
        staged = trace_manifest.get(STAGED_SLICE)
        contents = ('The trace contains the last admission\'s cited frames and the first and last framed '
                    'operations of each actor.' if staged is None else
                    f"The trace is a bounded trailing slice of the last admission, for actor `{staged['actor']}` "
                    f"(canonical `seq` {staged['first']} to {staged['last']}): it contains the cited frames "
                    'available in that slice and its first and last framed operations. Earlier cited frames can be '
                    'absent from the trace when no staged step names them. A replacement may still carry the '
                    'recorded citations of the facts it supersedes.')
        lines += ['', 'Follow `grooming.md` for this session; a text-only host already includes it in your instructions, '
                  f'and it is also in the workspace. {contents}']
    lines += ['', 'Read `knowledge/index.md` and targeted `knowledge/records/<id>.json` files. '
              'Use `run_workbench(["knowledge", "search", "<query>"])` to find records or '
              '`run_workbench(["knowledge", "get", "<id>"])` to fetch a specific record.']
    lines += ['', 'Frames are in `trace/frames/`. `run_workbench(["--help"])` lists the trace analysis commands.',
              '', '## Drafts', '']
    lines += [f"- `{d['id']}` ({d['lifecycle']['state']}, untouched for {d['lifecycle'].get('untouched_sessions', 0)} "
              f"sessions) in `drafts/{d['id']}/`" for d in drafts] or ['None.']
    verdicts = gate_journal(repo)[-10:]
    lines += ['', '## Recent gate results', '']
    lines += [f"- {v['operation']} {v['submission']!r} from session `{v['session']}`: "
              + (f"{v['status']} as `{v['version']}`" if v['version'] is not None else v['status'])
              + (': ' + '; '.join(repr(d) for d in v['diagnostics']) if v['diagnostics'] else '')
              for v in verdicts] or ['None.']
    lines += ['', *_report_section('PLAYER HINTS', (*player_hints, *pending_hints))]
    if session_kind == 'admission':
        lines += ['', *_report_section('OPEN DELAYED-OUTCOME QUESTIONS', delayed_questions)]
    records = repo.records(version)
    lines += ['', *_axes_section(trace_manifest, records), '', *type_usage.section(records)]
    closeout = ['', '## Close-out', '',
                'Put each proposed change in `submissions/<id>/submission.json`; work to continue later in '
                '`drafts/<id>/`. Put editorial proposals in `resolutions/hint-resolutions.json`.', '']
    if session_kind == 'admission':
        sessions = trace_manifest['sessions']
        active_world = verified_world(sessions[-1]) if sessions else None
        if active_world is not None:
            base_bytes = len('\n'.join([*lines, *closeout]).encode('utf-8'))
            # Reserve 2 bytes for the blank separator line and newline around the optional section.
            remaining = MAX_CURATOR_ARTIFACT_BYTES - base_bytes - 2
            if remaining > 0:
                cues = hygiene.changed_reading_section(
                    records, world=active_world, max_bytes=min(hygiene.MAX_SECTION_BYTES, remaining))
                if cues:
                    lines += ['', *cues]
    if session_kind == 'hygiene':
        lines += ['', *_grooming_worklist(records), '',
                  *hygiene.worklist_section(records, provenance=repo.provenance(version), version=version, history=history)]
    lines += closeout
    return '\n'.join(lines)


def _report_section(label: str, rows: Sequence[dict]) -> list[str]:
    opening, closing = hint_resolutions.report_fence(label)
    return [opening, *(text for _, text in hint_resolutions.report_rows(label, rows)), closing]


def _axes_section(trace_manifest: dict, records: list[dict]) -> list[str]:
    sessions = trace_manifest['sessions']
    active = sessions[-1].get('context', {}) if sessions else {}
    counts = Counter(key for row in records if check.current(row) for key in row['scope']
                     if key not in ('game', 'world', 'lineage'))
    return ['## Scope axes', '',
            'Active package: ' + (', '.join(f'`{key}` = {value!r}' for key, value in sorted(active.items())) or 'none'),
            'Current usage: ' + (', '.join(f'`{key}` ({n})' for key, n in sorted(counts.items())) or 'none')]


def _grooming_worklist(records: list[dict]) -> list[str]:
    rows = sorted((row for row in records if check.current(row)), key=check.owner)
    articles = [row for row in rows if row['record'] == 'article']
    filed = set().union(*(check.cited_facts(row) for row in articles))
    worlds = {row['scope'].get('world') for row in articles}
    section = ['## Store worklist', '', 'Review stale support under Unresolved review in the hygiene worklist.',
               '', '### Advisory', '']
    overflow = 'Omitted {} of {} advisory rows.'
    bytes_left = GROOMING_MAX_BYTES - len(('\n'.join(section) + '\n' +
                                           overflow.format(len(rows), len(rows)) + '\n').encode('utf-8'))
    shown = total = 0
    for row in rows:
        identity = check.owner(row)
        notes = []
        lineages = row.get('lineages', [])
        if len(lineages) > 1 or None in lineages:
            notes.append(f'lineages {lineages!r}')
        world = row['scope'].get('world')
        if row['record'] == 'fact' and identity not in filed and (world is None or world in worlds):
            notes.append('unfiled')
        if notes:
            total += 1
            if shown == GROOMING_MAX_ROWS or bytes_left <= 0:
                continue
            names = {link['target'] for link in row['links']}
            if row['record'] == 'article':
                names.update(check.cited_facts(row))
            references = f' (references {", ".join(sorted(names))})' if names else ''
            entry = f'- `{identity}` ({row["lifecycle_state"]}): {", ".join(notes)}{references}'
            bytes_left -= len((entry + '\n').encode('utf-8'))
            if bytes_left >= 0:
                section.append(entry)
                shown += 1
    if shown < total:
        section.append(overflow.format(total - shown, total))
    elif not total:
        section.append('None.')
    return section


def _stage_knowledge(knowledge: Path, backing: Path, records: list[dict], world: str | None) -> None:
    directory = knowledge / 'records'
    directory.mkdir(parents=True)
    for name in ('knowledge.json', 'provenance.json', 'coverage.json'):
        source = backing / name
        if source.is_file():
            target = knowledge / name
            shutil.copyfile(source, target)
            target.chmod(0o444)

    lines = ['# Knowledge index', '', '## Articles', '']
    for record in sorted(records, key=check.owner):
        identity = check.owner(record)
        (directory / f'{identity}.json').write_text(json.dumps(record, ensure_ascii=False, separators=(',', ':')) + '\n',
                                                    encoding='utf-8')
        if record['record'] == 'article':
            title = ' '.join(record['title'].split())
            lead = ' '.join(record['lead'].split())
            if len(lead) > 160:
                lead = lead[:159].rstrip() + '…'
            lines.append(f'- {identity}: {title} — {lead}')
    lines += ['', *hygiene.state_key_section(records, world=world), '']
    (knowledge / 'index.md').write_text('\n'.join(lines), encoding='utf-8')


def _stage_origins(knowledge: Path, records: list[dict], provenance: dict, version: str,
                   history: temporal.PinnedHistory, labels: dict) -> None:
    """Expose a bounded set of original bodies eligible for this curator's trace."""
    lineage = labels.get('lineage')
    if lineage is None:
        return
    view = temporal.BranchView(version, temporal.Snapshot(records, provenance), history)
    origins = []
    remaining = hygiene.MAX_SECTION_BYTES
    for row in sorted(records, key=lambda r: (int(r['published_in'][1:]), r['id']), reverse=True):
        if row['scope'].get('world') != labels.get('world') or check.current(row):
            continue
        if not temporal.origin_eligible(row, view, lineage, labels.get('context', {})):
            continue
        body = json.dumps(row, ensure_ascii=False, separators=(',', ':')).encode('utf-8') + b'\n'
        if len(body) > remaining:
            continue
        origins.append((row['id'], body))
        remaining -= len(body)
        if len(origins) == hygiene.MAX_ITEMS_PER_SECTION:
            break
    if origins:
        (knowledge / 'origins').mkdir()
        for identity, body in origins:
            (knowledge / 'origins' / f'{identity}.json').write_bytes(body)
        with (knowledge / 'index.md').open('a', encoding='utf-8') as index:
            index.write('\n## Historical observation sources\n\n')
            index.writelines(f'- origins/{identity}.json\n' for identity, _ in origins)


def _stage_workbench(workspace: Path) -> None:
    workbench = workspace / 'workbench'
    harness = workbench / 'harness'
    def private_paths(directory, names):
        return [name for name in names if name == '__pycache__' or excluded_evidence(Path(name))
                or (Path(directory)/name).is_symlink()]

    shutil.copytree(TRACE_PACKAGE, harness / 'trace', ignore=private_paths)
    (harness / '__init__.py').write_text('')
    curator = harness / 'curator'
    curator.mkdir()
    (curator / '__init__.py').write_text('')
    for name in ('check.py', 'validate.py', 'hygiene.py', 'search.py', 'temporal.py',
                 'containers.py', 'hint_resolutions.py'):
        shutil.copyfile(Path(__file__).with_name(name), curator / name)
    for name in ('contracts.py', 'jsonio.py', 'watch_terminal.py', 'finish_up.py'):  # `check` validates sighting order with the shared module
        shutil.copyfile(Path(__file__).resolve().parents[1] / name, harness / name)
    schemas = workbench / 'schemas'
    schemas.mkdir()
    for name in ('curator-submission.schema.json', 'curator-fact.schema.json'):
        shutil.copyfile(check._SCHEMA_DIR / name, schemas / name)
    name = "hint-resolution.schema.json"
    shutil.copyfile(hint_resolutions.SCHEMAS / name, schemas / name)


def _commit_editorial(state: Path, rows: list[dict], queue: dict,
                      trace_sessions: tuple[str, ...] = ()) -> None:
    """Publish the resolution history, derived queue, and commit attribution atomically under the session lock."""
    hint_resolutions.validate_queue(queue)
    if trace_sessions:
        hint_resolutions.capture_editorial_baseline(state, trace_sessions)
    generation = state / hint_resolutions.EDITORIAL
    history = hint_resolutions.read_history(state)
    history_bytes = hint_resolutions.editorial_history_bytes(state, commit_sessions=trace_sessions)
    additions = ''.join(canonical(row) + '\n' for row in rows).encode()
    discard_staging(state)
    write_generation({hint_resolutions.LEDGER: history + additions,
                      hint_resolutions.QUEUE: (canonical(queue) + '\n').encode(),
                      hint_resolutions.BASELINE_HISTORY: history_bytes},
                     generation, state)


def run_session(repo: Repository, trace_sessions: list[Path], config: SessionConfig, *, window: Window = FULL,
                journal: Path | None = None, session_id: str | None = None,
                session_kind: str = 'admission', projector=None) -> dict:
    if session_kind not in check.SESSION_KINDS:
        raise SessionError('unknown session kind')
    if session_kind == 'hygiene' and not window.full:
        raise SessionError(f'{session_kind} takes the last admission citations, not a window')
    session_id = session_id or uuid.uuid4().hex[:16]
    repo.state.mkdir(parents=True, exist_ok=True)
    lock = (repo.state/'lock').open('w')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        lock.close()
        raise SessionError('Another curator session holds this repository') from exc
    record_dir = repo.state/'sessions'/session_id
    cleanup: list[str] = []
    try:
        gate_journal(repo)
        hint_resolutions.validate_editorial_generation(repo.state)
        record_dir.mkdir(parents=True)
        if projector is None:
            def projector(sessions, out):
                return project(sessions, out, journal=journal)
        return _run(repo, trace_sessions, config, projector, window, session_id, record_dir, session_kind)
    finally:
        for name in (session_id, f'{session_id}.home', f'{session_id}.backing'):
            target = repo.state/'workspaces'/name
            try:
                _remove(target)
            except OSError as exc:
                cleanup.append(f'{target.name}: {_error(exc)}')
        if cleanup and record_dir.is_dir():
            try:
                (record_dir/'cleanup-failed.json').write_text(json.dumps(cleanup, indent=1))
            except OSError:
                pass
        try:
            fcntl.flock(lock, fcntl.LOCK_UN)
        finally:
            lock.close()


def _run(repo: Repository, trace_sessions: list[Path], config: SessionConfig, projector, window: Window,
         session_id: str, record_dir: Path, session_kind: str) -> dict:
    """Prepare, run and close out one session. Any failure seals the record `aborted` with its error."""
    manifest: dict | None = None
    result: sandbox.Result | None = None
    errors: list[str] = []
    window_frames: dict[str, dict] = {}
    coverage: dict | None = None
    workspace = repo.state/'workspaces'/session_id
    drafts = before = None
    player_hints = {}
    worlds = {}
    active_world: str | None = None
    try:
        repo.ensure()
        (repo.state/'workspaces').mkdir(exist_ok=True)
        workspace.mkdir()
        workspace = workspace.resolve()
        home = repo.state/'workspaces'/f'{session_id}.home'
        home.mkdir()
        home = home.resolve()
        version = repo.published()
        from .knowledge import (
            read_recovered_sessions, read_recovery_in_progress, recovery_invalidated_sessions,
        )
        in_progress = read_recovery_in_progress(repo.state)
        if in_progress is not None:
            raise SessionError(
                f'aborted-session recovery rollback for session {in_progress["session_id"]} is still in progress'
            )
        snapshots, reserved_ids, reservations, reserved_state_keys = _history(repo)
        base_files = snapshots[version]
        records = [strict_loads(line, KnowledgeError) for line in base_files['facts.jsonl'].decode('utf-8').split('\n')
                   if line.strip()]
        backing = (repo.state/'workspaces'/f'{session_id}.backing').resolve()
        repo.export_snapshot(base_files, backing)
        trace_manifest = restrict(workspace/'trace', projector(trace_sessions, workspace/'trace'), window)
        provenance = strict_loads(base_files['provenance.json'], KnowledgeError)
        if session_kind == 'hygiene':
            last = provenance.get('last_admission')
            if last is None:
                raise SessionError(f'{session_kind} needs a published admission')
            if ','.join(p.name for p in trace_sessions) != last['coverage']['session']:
                raise SessionError(f'{session_kind} trace must be the last admission')
            trace_manifest = grooming_context(workspace/'trace', trace_manifest, set(last['citations']),
                                              provenance['frames'])
            coverage = last['coverage']
        else:
            coverage = window_coverage(window, [p.name for p in trace_sessions], trace_manifest)
        window_frames = positions(workspace/'trace', trace_manifest, provenance['frames'], reservations)
        labels = window_frames.sessions
        recovered_sessions = {
            **read_recovered_sessions(repo.state),
            **recovery_invalidated_sessions(snapshots),
        }
        for sid in (session_id, *sorted(labels)):
            if sid in recovered_sessions:
                raise SessionError(
                    f'session {sid} was invalidated by aborted-session recovery {recovered_sessions[sid]}'
                )
        context = dict(base_version=version, session_id=session_id, reserved_ids=sorted(reserved_ids),
                       reserved_state_keys=sorted(reserved_state_keys),
                       reserved_sessions=reservations, session_kind=session_kind, window_frames=window_frames,
                       session_labels=labels, declared_axes=sorted(check.declared_axes(reservations, labels)),
                       publication_coverage=coverage)
        history = temporal.PinnedHistory(snapshots)
        prefixes = temporal.required_prefixes(records, provenance, labels, version, history)
        prefix_dir = backing / 'publication-prefixes'
        prefix_dir.mkdir()
        for tag in sorted(prefixes):
            path = prefix_dir / f'{tag}.json'
            path.write_text(json.dumps(history[tag], ensure_ascii=False), encoding='utf-8')
            path.chmod(0o444)
        # The active trace labels can make an off-timeline end irrelevant on this lineage.
        timeline = deepcopy(provenance)
        try:
            incoming = check._incoming_provenance(labels, reservations)
            check._merge_sessions(timeline, reservations)
            check._merge_sessions(timeline, incoming)
        except ValueError:
            # The shared candidate check reports conflicting labels in its normal stage.
            timeline = provenance
        active_labels = next(reversed(labels.values()), {})
        active_world = verified_world(active_labels)
        by_id = {r['id']: r for r in records if r['record'] == 'fact'}
        visible = [record for record in records
                   if check.current(record) or check.ended_still_alive(record, active_labels, timeline, by_id)]
        _stage_knowledge(workspace / 'knowledge', backing, visible, active_world)
        if session_kind == 'hygiene':
            _stage_origins(workspace / 'knowledge', records, timeline, version, history, active_labels)
        for name in WRITABLE:
            (workspace/name).mkdir()
        drafts = Drafts(repo.state)
        drafts.invalidate_sessions(recovered_sessions)
        before = drafts.checkout(workspace/'drafts', excluded_sessions=recovered_sessions,
                                 require_trace_sessions=True)
        open_drafts = drafts.list(excluded_sessions=recovered_sessions,
                                  require_trace_sessions=True)
        for entry in trace_manifest['sessions']:
            for hint in window_hints(workspace/'trace', dict(sessions=[entry])):
                player_hints[hint['hint_id']] = hint
                worlds[hint['hint_id']] = verified_world(entry)
        prior = hint_resolutions.latest_resolutions(repo.state)
        pending = hint_resolutions.eligible_pending(prior, player_hints, active_world)
        questions = hint_resolutions.eligible_questions(hint_resolutions.read_queue(repo.state), session_kind,
                                                        active_world)
        context['eligible_hints'] = {hid: row['about'] for hid, row in (questions | pending | player_hints).items()}
        context['published_hint_versions'] = sorted(hint_resolutions.published_versions(repo))
        validation_context = backing / 'validation-context.json'
        validation_context.write_text(json.dumps(context, ensure_ascii=False), encoding='utf-8')
        validation_context.chmod(0o444)
        hinted = (hint_sources(workspace/'trace', trace_manifest, window_frames)
                  if trace_manifest.get('window') else [])
        (workspace/'brief.md').write_text(brief(repo, version, trace_manifest, open_drafts, session_kind,
                                                history=history, window_frames=window_frames, hint_frames=hinted,
                                                player_hints=list(player_hints.values()), pending_hints=list(pending.values()),
                                                delayed_questions=list(questions.values())))
        if session_kind == 'hygiene':
            if config.grooming_brief is None:
                raise SessionError(f'{session_kind} needs a configured grooming brief')
            repo_root = Path(__file__).resolve().parents[2]
            brief_paths = [Path(config.grooming_brief.name)]
            resolved_brief = config.grooming_brief.resolve()
            if not config.grooming_brief.is_absolute():
                brief_paths.append(config.grooming_brief)
            elif resolved_brief.is_relative_to(repo_root):
                brief_paths.append(resolved_brief.relative_to(repo_root))
            if any(excluded_evidence(path) for path in brief_paths):
                raise SessionError('excluded evidence in grooming brief')
            shutil.copyfile(config.grooming_brief, workspace/'grooming.md')
        if (config.expected_brief_sha256 is not None
                and _sha(workspace/'brief.md') != config.expected_brief_sha256):
            raise SessionError('retained-prefix next brief differs from its frozen input')
        if (config.expected_trace_manifest_sha256 is not None
                and _sha(workspace/'trace'/'manifest.json') != config.expected_trace_manifest_sha256):
            raise SessionError('retained-prefix next trace projection differs from its frozen input')
        _stage_workbench(workspace)
        dependencies = dependency_roots()
        manifest = dict(
            schema=CONTAINER_MANIFEST, id=session_id, kind='curator-session', owner_role='curator',
            inputs=dict(session_kind=session_kind, trace_sessions=[p.name for p in trace_sessions], window_frames=len(window_frames), window=window.record(), coverage=coverage,
                        drafts=[d['id'] for d in open_drafts]),
            pinned=dict(knowledge_version=version, trace_manifest_sha256=_sha(workspace/'trace'/'manifest.json'),
                        brief_sha256=_sha(workspace/'brief.md'), host=config.host),
            budgets=dict(wall_seconds=config.limits.wall_seconds, memory_bytes=config.limits.memory_bytes,
                         disk_bytes=config.limits.disk_bytes),
            lifecycle=dict(state='active', started_wall=time.time()),
            provenance=dict(repository=str(repo.path)), retention=dict(policy='session record kept; workspace deleted'))
        if session_kind == 'hygiene':
            manifest['pinned']['grooming_sha256'] = _sha(workspace/'grooming.md')
            shutil.copyfile(workspace/'grooming.md', record_dir/'grooming.md')
        validate(manifest)
        (record_dir/'manifest.json').write_text(json.dumps(manifest, indent=1, sort_keys=True))
        shutil.copyfile(workspace/'brief.md', record_dir/'brief.md')
        layout = sandbox.Layout(workspace=workspace, home=home, writable=tuple(workspace/n for n in WRITABLE),
                                tools=(*config.tools, *(r for r in dependencies if r not in config.tools)),
                                readable=(backing,))
        env = dict(PYTHONPATH=os.pathsep.join([str(workspace/'workbench'), *map(str, dependencies)]),
                   **config.extra_env)
        env['CURATOR_KNOWLEDGE_BACKING'] = str(backing)
        with (record_dir/'host-output.log').open('wb') as output:
            result = sandbox.run(list(config.argv), layout, proxy_port=config.proxy_port,
                                 limits=config.limits,
                                 extra_env=env, stdout=output, stderr=output)
    except KeyboardInterrupt as interrupt:
        # sandbox.run's finally has attempted owned process cleanup. Without its Result, exit and
        # survivor observations remain unknown: retain an abort, gate nothing and preserve SIGINT.
        errors.append('session: KeyboardInterrupt')
        errors.extend(note for note in getattr(interrupt, '__notes__', [])
                      if note.startswith('Sandbox cleanup failed: '))
        try:
            _close_out(repo, session_id, record_dir, workspace, manifest, result, errors, window_frames,
                       coverage, drafts, before, session_kind, tuple(player_hints.values()), worlds, active_world)
        except Exception as exc:  # noqa: BLE001 - the original interruption must remain primary
            interrupt.add_note(f'Interrupted close-out failed: {type(exc).__name__}')
            try:
                (record_dir/'close-out-failed.json').write_text(json.dumps(dict(interrupted=True, error=type(exc).__name__)))
            except OSError as failure:
                interrupt.add_note(f'Could not retain close-out failure: {type(failure).__name__}')
        raise
    except Exception as exc:  # noqa: BLE001 - every failure is sealed into the record
        errors.append(f'session: {_error(exc)}')
    return _close_out(repo, session_id, record_dir, workspace, manifest, result, errors, window_frames,
                       coverage, drafts, before, session_kind, tuple(player_hints.values()), worlds, active_world)


def _host_events(record_dir: Path):
    events = record_dir / 'host-output.log'
    if not events.is_file():
        return
    with events.open(encoding='utf-8', errors='replace') as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if isinstance(event, dict):
                yield event


def _validated_prefix(record_dir: Path, submissions: list[Path]) -> tuple[int, bool]:
    """Find the longest passing prefix and whether a rejection matches the retained bytes."""
    expected = []
    for directory in submissions:
        path = directory / 'submission.json'
        if not path.is_file():
            break
        expected.append((path.relative_to(record_dir).as_posix(), _sha(path)))
    longest = rejected = 0
    if expected:
        for event in _host_events(record_dir):
            if event.get('type') != 'submission-validated':
                continue
            passed = event.get('all_passed') is True
            prefix = event.get('prefix' if passed else 'rejected')
            if not isinstance(prefix, list) or not 0 < len(prefix) <= len(expected):
                continue
            try:
                actual = [(entry['path'], entry['sha256']) for entry in prefix]
            except (TypeError, KeyError):
                continue
            if actual == expected[:len(actual)]:
                if passed:
                    longest = max(longest, len(actual))
                else:
                    rejected = max(rejected, len(actual))
    return longest, rejected > longest


def _close_out(repo, session_id, record_dir, workspace, manifest, result, errors, window_frames,
               coverage, drafts, before, session_kind='admission', player_hints=(), worlds=None,
               active_world=None) -> dict:
    """Keep what is safe to keep, gate it after a clean exit, and seal the record."""
    survivors = list(result.survivors) if result is not None else None
    if survivors:
        errors.append(f'close-out: {len(survivors)} host processes survived; nothing was collected')
    provider_error = (result is not None and result.stopped is None
                      and result.returncode == PROVIDER_ERROR_EXIT_CODE)
    flex_deferred = (result is not None and result.stopped is None
                     and result.returncode == FLEX_DEFERRED_EXIT_CODE)
    request_limit = False
    if (session_kind == 'hygiene' and result is not None and result.stopped is None
            and result.returncode == 1 and not errors):
        try:
            reason = None
            for event in _host_events(record_dir):
                if event.get('type') == 'host-end' and event.get('ok') is False:
                    reason = event.get('reason')
            request_limit = reason == REQUEST_LIMIT
        except OSError as exc:
            errors.append(f'close-out: host events: {_error(exc)}')
    prefix_stop = ('provider-error' if provider_error else 'flex-capacity-deferred' if flex_deferred
                   else REQUEST_LIMIT if request_limit else None)
    prefix_closeout = prefix_stop is not None
    aborted = bool(errors) or result is None or result.stopped is not None or (result.returncode != 0 and not prefix_closeout)
    collectable = result is not None and not survivors
    refused: list[str] = []
    draft_report: dict = {}
    verdicts: list[dict] = []
    if collectable:
        # Everything below reads the workspace through directory descriptors (containers.read_tree),
        # so a writer that escaped the stop cannot redirect it with a swapped link.
        for name in WRITABLE:
            if not _plain_directory(workspace/name):
                refused.append(f'{name}: replaced by a link or special file; not collected')
        if _plain_directory(workspace/'submissions'):
            try:
                files = read_tree(workspace/'submissions', limit=MAX_SUBMISSIONS_BYTES)
                write_tree(files, record_dir/'submissions')
            except UnsafeTree as exc:
                refused.append(f'submissions: {exc}; none gated')
            except Exception as exc:  # noqa: BLE001 - sealed into the record
                errors.append(f'close-out: submissions: {_error(exc)}')
            if any(r.startswith('submissions:') for r in refused) or errors:
                try:
                    _remove(record_dir/'submissions')
                except Exception as exc:  # noqa: BLE001
                    errors.append(f'close-out: removing partial submissions: {_error(exc)}')
        aborted = aborted or bool(errors)
        recovered_blocked = False
        recovered_sessions: dict[str, str] = {}
        if window_frames is not None:
            try:
                from .knowledge import (
                    read_recovered_sessions, read_recovery_in_progress, recovery_invalidated_sessions,
                )
                in_progress = read_recovery_in_progress(repo.state)
                if in_progress is not None:
                    raise ValueError(
                        f'aborted-session recovery rollback for session {in_progress["session_id"]} '
                        'is still in progress'
                    )
                recovered_sessions = {
                    **read_recovered_sessions(repo.state),
                    **recovery_invalidated_sessions(repo.snapshots()),
                }
                for sid in (session_id, *sorted(getattr(window_frames, 'sessions', ()))):
                    if sid in recovered_sessions:
                        raise ValueError(
                            f'session {sid} was invalidated by aborted-session recovery {recovered_sessions[sid]}'
                        )
            except (OSError, ValueError, KnowledgeError) as exc:
                recovered_blocked = True
                errors.append(f'close-out: recovered trace guard: {_error(exc)}')
        aborted = aborted or bool(errors)
        try:
            if not recovered_blocked and drafts is not None and _plain_directory(workspace/'drafts'):
                trace_sids = tuple(sorted(getattr(window_frames, 'sessions', ()))) if window_frames is not None else ()
                draft_report = drafts.collect(workspace/'drafts', session_id, before or {},
                                              age=not aborted and not prefix_closeout,
                                              trace_sessions=trace_sids,
                                              excluded_sessions=recovered_sessions)
        except Exception as exc:  # noqa: BLE001
            errors.append(f'close-out: drafts: {_error(exc)}')
        aborted = aborted or bool(errors)
        gated = record_dir/'submissions'
        if not aborted and gated.is_dir() and not any(r.startswith('submissions:') for r in refused):
            submissions = sorted(path for path in gated.iterdir() if path.is_dir())
            if prefix_closeout:
                try:
                    count, rejected = _validated_prefix(record_dir, submissions)
                    if request_limit and rejected:
                        prefix_stop = REQUEST_LIMIT_REJECTED
                except OSError as exc:
                    errors.append(f'close-out: validation events: {_error(exc)}')
                    count = 0
                refused.extend(f'submission {path.name!r}: outside the validated {prefix_stop} prefix'
                               for path in submissions[count:])
                submissions = submissions[:count]
            for submission in submissions:
                try:
                    verdict = gate(repo, submission, session_id=session_id, window_frames=window_frames,
                                   coverage=coverage, session_kind=session_kind, session_labels=window_frames.sessions)
                    verdicts.append(verdict)
                    if verdict['status'] == 'published' and verdict['operation'] == 'submission':
                        drafts.promote(verdict.get('from_drafts', []), session_id,
                                       excluded_sessions=recovered_sessions)
                    if verdict['status'] == 'unknown':
                        break
                except Exception as exc:  # noqa: BLE001
                    errors.append(f'close-out: gate {submission.name!r}: {_error(exc)}')
                    break
    editorial_rows = []
    delayed = None
    if collectable and not aborted and manifest is not None:
        try:
            from .knowledge import read_recovered_sessions, recovery_invalidated_sessions

            trace_session_ids = tuple(sorted(getattr(window_frames, 'sessions', ())))
            recovered_sessions = {
                **read_recovered_sessions(repo.state),
                **recovery_invalidated_sessions(repo.snapshots()),
            }
            for sid in (session_id, *trace_session_ids):
                if sid in recovered_sessions:
                    raise ValueError(
                        f'session {sid} was invalidated by aborted-session recovery {recovered_sessions[sid]}'
                    )
            proposals = []
            if not errors and _plain_directory(workspace/'resolutions'):
                editorial_refusals = []
                proposals = hint_resolutions.collect(workspace/'resolutions', editorial_refusals)
                refused.extend(f'resolutions: {item}' for item in editorial_refusals)
            prior = hint_resolutions.latest_resolutions(repo.state)
            current_queue = hint_resolutions.read_queue(repo.state)
            rows, facts = hint_resolutions.resolve(repo, session_id, player_hints, proposals, prior, refused,
                                                   worlds=worlds or {}, active_world=active_world,
                                                   session_kind=session_kind, queue=current_queue)
            queue, summary = hint_resolutions.advance(
                current_queue, session_id, session_kind, player_hints,
                worlds or {}, prior, rows, facts, set(window_frames),
                active_world=active_world, age=not prefix_closeout)
            _commit_editorial(repo.state, rows, queue, trace_sessions=trace_session_ids)
            editorial_rows = rows
            delayed = summary
        except (OSError, ValueError, RecursionError) as exc:
            errors.append(f'close-out: editorial state: {_error(exc)}')
    try:
        published_after = repo.published()
    except Exception as exc:  # noqa: BLE001
        published_after = None
        errors.append(f'close-out: published version: {_error(exc)}')
    aborted = aborted or bool(errors)
    if manifest is None:
        manifest = dict(schema=CONTAINER_MANIFEST, id=session_id, kind='curator-session', owner_role='curator',
                        inputs={}, pinned={}, budgets={}, lifecycle=dict(state='aborted'), provenance={},
                        retention=dict(policy='session record kept; workspace deleted'))
    stopped_label = prefix_stop or getattr(result, 'stopped', None)
    manifest['lifecycle'] = dict(manifest['lifecycle'], state='aborted' if aborted else 'sealed', ended_wall=time.time(),
                                 stopped=stopped_label,
                                 returncode=getattr(result, 'returncode', None),
                                 survivors=survivors, errors=errors, refused=refused)
    if result is not None:
        manifest['provenance'].update(peak_memory_bytes=result.peak_memory_bytes,
                                      peak_disk_bytes=result.peak_disk_bytes, seconds=round(result.seconds, 3))
    record = dict(manifest=manifest, verdicts=verdicts, drafts=draft_report, published_after=published_after,
                  hint_resolutions=editorial_rows, delayed_outcomes=delayed)
    validate(manifest)
    (record_dir/'manifest.json').write_text(json.dumps(manifest, indent=1, sort_keys=True))
    (record_dir/'close-out.json').write_text(json.dumps(record, indent=1, sort_keys=True, default=str))
    return record
