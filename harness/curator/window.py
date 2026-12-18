"""A window of decisions: the part of one actor's trace a curator session reads (#460).

A whole-admission session reads every actor of its sealed sessions. A window narrows that to one
actor of one session and a range of its steps (`seq` in `steps.jsonl`, which is the store's canonical
`operations.seq`, first and last inclusive; an actor's steps are not numbered from 1).
Both run the same path: `harness.trace.projection.project` writes the whole projection, then
`restrict` edits it in place, and with the full window it changes nothing.

What a window keeps: the actor's steps in the range, the tool calls that belong to them and the
frames those steps returned, the actor's received prompt and guide. What it drops, because each
reports on the actor beyond the range: the other actors, sealed handoff packets, the player's memory
store and the actor's final report. A tool call belongs to the step its result names
(`operation_id`); a call that names none (memory and handoff tools, an unanswered call) belongs to
the step of the next call that does, and a call after the last such call belongs to the last step.

The manifest says what the window is under `window`, and lists what it dropped. Frames outside the
range are not in `trace/frames/`, so the gate's provenance check refuses a citation of one.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import hashlib
from itertools import zip_longest
import json
from pathlib import Path
import re
import shutil

from harness.contracts import PLAYER_HINT, valid_hint_about, valid_hint_kind
from harness.trace.manifest import read as read_manifest, require_current
from harness.trace.projection import excluded_evidence
from harness.watch_terminal import actor_id_ordinal

from .gate import COVERAGE

MANIFEST = 'manifest.json'
STAGED_SLICE = 'staged_slice'  # trace manifest key: the `Window` record of a bounded hygiene input
OPENING_BATCH = 4  # one `view_frame` call
NAME = re.compile(r'[A-Za-z0-9_-]+')
DROPPED = ('every other actor', 'sealed handoff packets', 'standalone store artifacts',
           "the actor's final report", 'steps, tool calls and frames outside the window')


class WindowError(ValueError):
    """The window does not fit the trace it was given."""


@dataclass(frozen=True)
class Window:
    """`Window()` covers everything. A restricted window names a session, an actor directory and
    canonical operation sequences `first` to `last` (inclusive)."""

    session: str | None = None
    actor: str | None = None
    first: int = 1
    last: int | None = None

    def __post_init__(self):
        if (self.session is None) != (self.actor is None):
            raise WindowError('a window names both a session and an actor, or neither')
        if self.session is None:
            if (self.first, self.last) != (1, None):
                raise WindowError('the full window takes no range')
            return
        for name, value in (('session', self.session), ('actor', self.actor)):
            if not (isinstance(value, str) and NAME.fullmatch(value)):
                raise WindowError(f'window {name} must match [A-Za-z0-9_-]+: {value!r}')
        if not (isinstance(self.first, int) and not isinstance(self.first, bool) and self.first >= 1):
            raise WindowError('window first step must be an integer of at least 1')
        if not (isinstance(self.last, int) and not isinstance(self.last, bool) and self.last >= self.first):
            raise WindowError('window last step must be an integer not before the first')

    @property
    def full(self) -> bool:
        return self.session is None

    @classmethod
    def read(cls, row: object) -> 'Window':
        if not isinstance(row, dict) or set(row) - {'session', 'actor', 'first', 'last'}:
            raise WindowError(f'a window is an object with session, actor, first and last: {row!r}')
        return cls(**row)

    def record(self) -> dict:
        return {} if self.full else dict(session=self.session, actor=self.actor, first=self.first, last=self.last)


FULL = Window()


def coverage(window: Window, sessions: list[str], manifest: dict) -> dict:
    """What a session read, for the gate to publish with the version it makes: the session, the actor and
    the last verified step before an unavailable frame. A whole-admission session has no single actor or last step."""
    require_current(manifest)
    if window.full:
        return dict(schema=COVERAGE, session=','.join(sessions), actor=None, last_step=None)
    return dict(schema=COVERAGE, session=window.session, actor=window.actor, last_step=manifest['window'].get('verified_last', manifest['window']['last']))


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _write(path: Path, rows: list[dict]) -> None:
    with path.open('w') as stream:
        for row in rows:
            stream.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + '\n')


def _owners(calls: list[dict], seq_of: dict[str, int], last: int) -> list[int]:
    """The step each tool call belongs to, by the rule in the module's docstring."""
    owners: list[int | None] = [seq_of.get((call.get('outcome') or {}).get('operation_id')) for call in calls]
    following = last
    for index in range(len(calls) - 1, -1, -1):
        if owners[index] is None:
            owners[index] = following
        else:
            following = owners[index]
    return owners


def require_public_trace(out: Path, manifest: dict) -> None:
    require_current(manifest)
    if out.is_symlink() or any(path.is_symlink() or excluded_evidence(path.relative_to(out))
                               for path in out.rglob('*')):
        raise WindowError('excluded evidence in trace workspace')
    on_disk = read_manifest(out)
    paths = (Path(name) for files in (manifest['files'], on_disk['files']) for name in files)
    if any(path.is_absolute() or '..' in path.parts or excluded_evidence(path) for path in paths):
        raise WindowError('excluded evidence in trace manifest')


def restrict(out: Path, manifest: dict, window: Window) -> dict:
    """Narrow the projection in `out` to `window` in place; return the rewritten manifest."""
    out = Path(out)
    require_public_trace(out, manifest)
    if window.full:
        return manifest
    sessions = manifest['sessions']
    if [s['name'] for s in sessions] != [window.session]:
        raise WindowError(f'a window needs exactly the one session it names, {window.session!r}')
    entry = sessions[0]
    actor = next((a for a in entry['actors'] if a['directory'] == window.actor), None)
    if actor is None:
        raise WindowError(f'session {window.session!r} has no actor {window.actor!r}')
    directory = out/window.session/window.actor
    steps = _jsonl(directory/'steps.jsonl')
    newest = max((s['seq'] for s in steps), default=0)
    if window.first > newest:
        raise WindowError(f'{window.actor!r} has {len(steps)} steps ending at op_seq {newest}; '
                          f'the window starts at {window.first}')
    last = min(window.last, newest)
    kept = [s for s in steps if window.first <= s['seq'] <= last]
    frames = {s['frame'] for s in kept if s['frame']}
    calls = _jsonl(directory/'tools.jsonl')
    owners = _owners(calls, {s['operation_id']: s['seq'] for s in steps}, max((s['seq'] for s in steps), default=0))
    calls = [c for c, owner in zip(calls, owners) if window.first <= owner <= last]
    _write(directory/'steps.jsonl', kept)
    _write(directory/'tools.jsonl', calls)
    for other in (out/window.session).iterdir():
        if other != directory:
            shutil.rmtree(other)
    (directory/'final.txt').unlink(missing_ok=True)
    for frame in (out/'frames').iterdir():
        if frame.stem not in frames:
            frame.unlink()
    for artifact in out.glob('*.json'):
        if artifact.name != MANIFEST:
            artifact.unlink()
    manifest['hints'] = 'in-window tool calls only'
    entry['actors'] = [dict(actor, steps=len(kept), frames=len(frames), tool_calls=len(calls))]
    entry['handoffs'] = []
    manifest['files'] = {str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in sorted(out.rglob('*')) if p.is_file() and p.name != MANIFEST}
    manifest['window'] = dict(window.record(), last=last, steps_available=len(steps))
    unverified = next((step['seq'] for step in kept if step.get('frame_state') in ('evicted', 'missing') or step.get('unverified_frame')), None)
    if unverified is not None:
        manifest['window']['verified_last'] = unverified - 1
    manifest['dropped'] = [*manifest['dropped'], *DROPPED]
    (out/MANIFEST).write_text(json.dumps(manifest, sort_keys=True, indent=1))
    return manifest


class FramePositions(dict[str, dict]):
    """The gate's frame positions, with session provenance keyed by sealed identifier.

    The `.sessions` attribute does not survive copying into a plain mapping or
    JSON serialization. Use `session_labels` to recover it from the projection manifest.
    """

    def __init__(self, sessions: dict[str, dict]):
        super().__init__()
        self.sessions = sessions


def _answered_hints(out: Path, manifest: dict):
    """Read only answered, visibly successful hint calls from the selected trace."""
    for session in manifest.get('sessions', ()):
        if not isinstance(session, dict) or not isinstance(session.get('name'), str):
            continue
        for actor in session.get('actors', ()):
            if not isinstance(actor, dict) or not isinstance(actor.get('directory'), str):
                continue
            path = out/session['name']/actor['directory']/'tools.jsonl'
            if not path.is_file():
                continue
            try:
                calls = _jsonl(path)
            except (OSError, UnicodeDecodeError, ValueError):
                continue
            for call in calls:
                if not isinstance(call, dict) or call.get('tool') != 'player_hint':
                    continue
                outcome = call.get('outcome')
                # Only the direct current hint projection names a hint; a transport envelope or operation ID never does.
                if (not isinstance(outcome, dict) or outcome.get('schema') != PLAYER_HINT
                        or type(outcome.get('id')) is not str or not outcome['id']
                        or outcome.get('error')
                        or outcome.get('refused') or outcome.get('unfinished')
                        or outcome.get('status') not in (None, 'completed')):
                    continue
                arguments = call.get('arguments')
                if isinstance(arguments, dict):
                    yield outcome, arguments


def window_hints(out: Path, manifest: dict) -> list[dict]:
    """Public reports eligible for editorial resolution in this trace window."""
    hints = {}
    for outcome, arguments in _answered_hints(out, manifest):
        hint_id = outcome.get('id')
        text, intent = arguments.get('text'), arguments.get('intent')
        about, kind = arguments.get('about', []), arguments.get('kind')
        source_ids, cites = arguments.get('source_ids', []), arguments.get('cites', [])
        if (type(hint_id) is not str or not 1 <= len(hint_id) <= 128 or len(hint_id.splitlines()) != 1
                or '\n' in hint_id or '\r' in hint_id
                or type(text) is not str or not 1 <= len(text) <= 8192 or not valid_hint_about(about)
                or ('kind' in arguments and not valid_hint_kind(kind))
                or not _hint_references(source_ids) or not _hint_references(cites)):
            continue
        hints.setdefault(hint_id, dict(hint_id=hint_id, text=text, source_ids=source_ids, about=about,
                                       kind=kind, intent=intent, cites=cites))
    return list(hints.values())


def _hint_references(value: object) -> bool:
    return (type(value) is list and len(value) <= 16
            and all(type(item) is str and 1 <= len(item) <= 128 for item in value)
            and len(set(value)) == len(value))


def hint_sources(out: Path, manifest: dict, frames: dict[str, dict]) -> list[str]:
    """Verified cited frames, taking each hint's first source before any hint's second."""
    cited = [[source for source in sources if isinstance(source, str) and source in frames]
             for _, arguments in _answered_hints(out, manifest)
             if isinstance(sources := arguments.get('source_ids'), list)]
    return list(dict.fromkeys(source for turn in zip_longest(*cited) for source in turn if source is not None))


def opening_frames(frames: dict[str, dict], *, hint_frames: Sequence[str] = ()) -> list[tuple[str, dict]]:
    """One view_frame batch, in trace order, to check for early changes in a window.

    It holds the earliest frame, then up to three of `hint_frames` in the order given, then the
    earliest remaining frames.
    """
    ordered = sorted(frames.items(), key=lambda item: (item[1]['order'], item[0]))
    chosen = {frame for frame, _ in ordered[:1]}
    chosen.update([frame for frame in dict.fromkeys(hint_frames) if frame in frames and frame not in chosen]
                  [:OPENING_BATCH - 1])
    for frame, _ in ordered:
        if len(chosen) >= OPENING_BATCH:
            break
        chosen.add(frame)
    return [item for item in ordered if item[0] in chosen]


def session_labels(manifest: dict) -> dict[str, dict]:
    """Return labels for the gate and projection diagnostics keyed by sealed identifier."""
    require_current(manifest)
    fields = ('name', 'world', 'lineage', 'parent_checkpoint_sha256', 'label_check', 'label_error')
    return {
        session['session_id']: {key: session[key] for key in fields}
        | {'context': session.get('context', {})}
        | {key: session[key] for key in ('branch', 'branches', 'restores') if key in session}
        for session in manifest['sessions']
    }


def positions(out: Path, manifest: dict, previous: dict[str, dict], reserved: dict | None = None) -> FramePositions:
    """Keep each frame's recorded position, or its earliest occurrence in this window.

    A position's `order` is integer `[session_ordinal, actor_ordinal, op_seq]`: the session's
    repository-wide ordinal, the number of `actor-<N>` (so `actor-10` follows `actor-2`) and the
    operation's canonical sequence. A session keeps the ordinal the cross-version reservations
    (`reserved`, every session of every published version, including those a restore dropped) already
    hold; a new one takes the next above the highest ever reserved, so a restore never reuses one.
    """
    result = FramePositions(session_labels(manifest))
    known = {row['name']: row['session_ordinal'] for row in (reserved or {'sessions': {}})['sessions'].values()}
    for position in previous.values():
        known.setdefault(position['session'], position['order'][0])
    next_ordinal = max(known.values(), default=0) + 1
    admissions = {}
    for session in manifest['sessions']:
        if session['name'] in known:
            admissions[session['name']] = known[session['name']]
        else:
            admissions[session['name']] = known[session['name']] = next_ordinal
            next_ordinal += 1
        result.sessions[session['session_id']]['session_ordinal'] = admissions[session['name']]
    for session in manifest['sessions']:
        for actor in session['actors']:
            ordinal = actor_id_ordinal(actor['directory'], error=WindowError)
            for step in _jsonl(out/session['name']/actor['directory']/'steps.jsonl'):
                frame = step.get('frame')
                if not frame:
                    continue
                if frame in previous:
                    result[frame] = previous[frame]
                    continue
                order = [admissions[session['name']], ordinal, step['seq']]
                if frame not in result or order < result[frame]['order']:
                    result[frame] = dict(session=session['name'], actor=actor['directory'], step=step['seq'], order=order)
    missing = {Path(name).stem for name in manifest['files'] if name.startswith('frames/')} - result.keys()
    if missing:
        raise WindowError(f'frames without trace positions: {sorted(missing)}')
    return result


def _before_slice(out: Path, manifest: dict, absent: set[str], recorded: dict[str, dict]) -> set[str]:
    """The ids in `absent` that a bounded staged slice cannot hold: no projected step names them, and
    their recorded position is in the slice's session before its first operation."""
    bounds = Window.read(manifest[STAGED_SLICE])
    named = {s.get(key) for session in manifest['sessions'] for actor in session['actors']
             for s in _jsonl(out/session['name']/actor['directory']/'steps.jsonl')
             for key in ('frame', 'frame_source')}
    return {frame for frame in absent - named
            if (position := recorded.get(frame)) is not None
            and position['session'] == bounds.session and position['step'] < bounds.first}


def grooming_context(out: Path, manifest: dict, citations: set[str], recorded: dict[str, dict] | None = None) -> dict:
    """Retain the last admission's citations and each actor's boundary observations.

    Every citation must be in the trace, as a frame or as a step's tombstone. A trace whose manifest
    carries `staged_slice` (the bounds of the operations that were staged) is the exception: a citation
    that `recorded` (provenance frame positions) places before the slice, and that no step in it names,
    is left out. The gate takes such inherited citations from provenance.
    """
    require_current(manifest)
    available = {Path(name).stem for name in manifest['files'] if name.startswith('frames/')}
    if STAGED_SLICE in manifest:
        citations = citations - _before_slice(out, manifest, citations - available, recorded or {})
    unavailable = set()
    if citations - available:
        # A cited frame whose pixels were evicted (or are gone) cannot be shown again, and is never covered;
        # any other absence is a broken trace.
        gone = {s['frame_source'] for session in manifest['sessions'] for actor in session['actors']
                for s in _jsonl(out/session['name']/actor['directory']/'steps.jsonl')
                if s.get('frame_state') in ('evicted', 'missing') and s.get('frame_source')}
        if citations - available - gone:
            raise WindowError(f'last admission citations missing from trace: {sorted(citations - available - gone)}')
        unavailable = citations - available
        citations = citations & available
    boundaries = set()
    for session in manifest['sessions']:
        for actor in session['actors']:
            directory = out/session['name']/actor['directory']
            all_steps = _jsonl(directory/'steps.jsonl')
            framed = [s for s in all_steps if s.get('frame')]
            ends = {framed[0]['seq'], framed[-1]['seq']} if framed else set()
            steps = [s for s in framed if s['frame'] in citations or s['seq'] in ends]
            boundaries.update(s['frame'] for s in framed if s['seq'] in ends)
            calls = _jsonl(directory/'tools.jsonl')
            owners = _owners(calls, {s['operation_id']: s['seq'] for s in all_steps},
                             max((s['seq'] for s in all_steps), default=0))
            kept_seq = {s['seq'] for s in steps if s['frame'] in citations}
            calls = [call for call, owner in zip(calls, owners) if owner in kept_seq]
            for path in directory.iterdir():
                if path.name not in ('steps.jsonl', 'tools.jsonl'):
                    if path.is_dir():
                        shutil.rmtree(path)
                    else:
                        path.unlink()
            _write(directory/'steps.jsonl', steps)
            _write(directory/'tools.jsonl', calls)
            actor.update(steps=len(steps), frames=len({s['frame'] for s in steps}), tool_calls=len(calls))
        handoffs = out/session['name']/'handoffs'
        if handoffs.exists():
            shutil.rmtree(handoffs)
        session['handoffs'] = []
    for frame in (out/'frames').iterdir():
        if frame.stem not in citations and frame.stem not in boundaries:
            frame.unlink()
    for artifact in out.glob('*.json'):
        if artifact.name != MANIFEST:
            artifact.unlink()
    manifest['hints'] = 'cited-step tool calls only'
    manifest['files'] = {str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in sorted(out.rglob('*')) if p.is_file() and p.name != MANIFEST}
    manifest['grooming_citations'] = sorted(citations)
    manifest['grooming_unavailable_citations'] = sorted(unavailable)
    manifest['grooming_boundary_frames'] = sorted(boundaries)
    (out/MANIFEST).write_text(json.dumps(manifest, sort_keys=True, indent=1))
    return manifest
