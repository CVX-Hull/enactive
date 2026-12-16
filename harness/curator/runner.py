"""The curator runner: curator sessions beside a run that is still being played (#845, #1191).

The runner windows and publication rules are in docs/components/curator.md. At each poll the runner
reads **one bounded page** of the live run (`harness.trace.snapshot`: an `op_cursor` and a
`change_cursor`, each advanced only with its page's read model, the only read it makes of the store),
records the position play has reached, and when the actor the examined cursor is in has enough settled
operations beyond it, stages that window (`harness.trace.snapshot.stage_window`) and runs one windowed
session over it. The read, the staging, the session call, the look at the knowledge repository's tags
and the clock are injected, so the rules here run without a sandbox; `tools/curator_host/live_runner.py`
is the process that supplies the real ones. Nothing here writes to the run's store or touches the input
path, and the only lock taken beside the custodian is the shared read lock inside the reader.

Everything the runner reports is a **bounded aggregate maintained incrementally**: no list grows with the
history of the run, no actor, session or version is enumerated per poll, and nothing is recomputed from
the whole record. Operations are numbered by the store's canonical, dense `operations.seq` (`op_seq`),
so a count of operations is a difference of `op_seq`s.

**Its files**, all in the runner's own directory:

- `examined.jsonl` (`curator-runner-examined/3`), the cursor: append-only, one `start` row when a
  session begins and one `end` row when it returns, each naming the window (one actor, `op_seq`
  `first` to `last`, with the operations at both ends) and carrying the bounded `coverage` summary at that
  moment. An `end` row says how the session ended, whether the cursor `advanced`, whether it counts as a
  `failed` session and the gate's verdicts. The cursor is the greatest `last` of the advanced rows; a
  `start` with no `end` was interrupted. The file survives a restart and is replayed once when loading.
- `versions.jsonl` (`curator-runner-version/2`): each version the runner has seen, when its last look
  without the tag began and when its first look with the tag ended, its coverage stamp, the covered prefix
  at that version when it was confirmed, and for a restore the version it restored and the gate's durable
  `{seq, wall, target_version}`. A later row for a version replaces an earlier one. Versions present at the
  runner's first look ever are its `baseline`.
- `polls.jsonl` (`curator-runner-poll/4`): one row per poll, `O(1)` whatever the run's length: its
  outcome and timings, `ended_wall`, `covered_prefix`, `examined_ops`, `unconfirmed_ops`,
  `unexamined_ops`, `latest_version`, `publication_count`, `drain`, `hygiene` and `rate_breaker`, plus
  `poll_id`, the scheduling `decision` and the latest `coverage_delivery`.
- `status.json` (`curator-runner-status/3`), replaced atomically at each poll and at each session's start
  and end: the bounded progress fields with `session`, `updated_wall`, `state` and `baseline_published`. Its size
  and the work to build it are constant. Its fields are listed in `Runner.status`.
- `stopped.json` (`curator-runner-stopped/1`), replaced atomically once when the runner stops for a
  failure; a runner restarted for the same run finds it and does not work again.
- `read-model.sqlite3`, the reader's materialized settled operations and its two cursors, and
  `snapshots/`, where each window is staged and removed when the poll ends.

On loading, each append-only file is cut back to its last newline, so a row a killed runner left
half written is dropped and never joined to the next. A value that is not known is written as
the string `unknown`, never guessed.

**How a session ends** (`outcome` of an `end` row): `accepted`, `nothing-submitted`, `rejected`
(a submission was rejected) and `unconfirmed` (a gate result is unknown) close the session and
advance the cursor, the last two as failures; `aborted` fails and does not advance;
`interrupted` (the runner was signalled), `lock-refused` (another session held the repository),
`not-started` (the broker would not start it) and `host-unavailable` (the curator host could not be
resolved) neither advance nor fail. An interruption that lands after a session returned but before its
`end` row is written is still recorded as `interrupted`: coverage is then understated, never overstated.

A reservation refusal by the shared spend broker without a gate-confirmed close-out publication leaves the
cursor in place and stops the runner cleanly with `spend-reservation-refused`. Temporary non-real-time
capacity deferrals (`flex-capacity-deferred`) delay the next ingestion attempt on regular polls without
counting against session failures. An opt-in escalation can change the tier for a bounded cooldown at the
next eligible session boundary. There are no per-admission or per-session spend caps here: the shared
rolling budget and its finish-up reserve belong to the broker.

Between ingestion windows, when the unexamined backlog is small and enough confirmed ingestion
windows have published since the last hygiene attempt, the runner may dispatch a bounded
text-only `hygiene` session (`session_kind: 'hygiene'`, `advanced: False`) recorded in
`examined.jsonl` without advancing the cursor. Consecutive hygiene failures open a bounded
cooldown before one probe becomes eligible. Ingestion continues during the cooldown.

**Why it stops** (`stop_reason`). It *ends* with `store-closing` when the closing marker refuses
its read, `store-closed` when the run directory holds the custodian's `receipt.json`, and
`interrupted` on a signal. *Stops* for the rest of the run: `2 consecutive failed sessions` (the rate
breaker opens), `3 consecutive snapshots failed or passed their bound`,
`read refused: no-read-lock` (no reader is configured), `error: <type>`, or a session's own stop reason:
`broker-revoked`, `spend-reservation-refused`, `cleanup-unconfirmed` and
`host-unavailable: <why>`.

**Coverage.** A version is confirmed when its tag was seen, an examined session's verdicts report
it published, and its coverage stamp is that session's window. The covered prefix is the longest
unbroken run of `op_seq` from the run's first operation that the windows of confirmed versions cover,
kept as one end (`actor_id`, `op_seq`, `operation`) and a few windows beyond a gap, never a list of
versions. It is computed from confirmed versions alone, never from the cursor or the failures. The gate
records `{seq, wall, target_version}` durably for each restore publication; the runner reports it as
`covered_prefix.restore` and the prefix falls back to the one recorded when the nearest confirmed version
at or below `target_version` was confirmed (versions between that target and the restore no longer count).

**Drain** (`curator-drain-request/2`). A planned stop writes one settled prefix,
`{settled_through, last_operation, drain_deadline_wall}`, whatever the number of actors; the runner reads
the closed store page by page up to it (the read model must hold exactly that last operation), examines
every operation through `settled_through` and reads every committed amendment of that prefix (its change
cursor exhausts the closed store's changes), and ends `drained`, or `deadline-reached`.
"""
from __future__ import annotations

from bisect import bisect_right, insort
from dataclasses import dataclass, field, replace
import json
import math
import os
from pathlib import Path
import shutil
import threading
import time
from typing import Callable
import uuid

from harness.contracts import (
    CURATOR_RUNNER_EXAMINED as EXAMINED_SCHEMA,
    CURATOR_RUNNER_POLL as POLL_SCHEMA,
    CURATOR_RUNNER_STATUS as STATUS_SCHEMA,
    CURATOR_RUNNER_STOPPED as STOPPED_SCHEMA,
    CURATOR_RUNNER_VERSION as VERSION_SCHEMA,
    coverage_delivery_key, wall_seconds,
)
from harness.trace.snapshot import (BoundExceeded, READ_MODEL, ReadModel, ReadRefused, SnapshotError, read_page,
                                    stage_window)
from harness.trace.stores import DRAIN_REQUEST, STORE_CLOSING_MARKER, SealedStoreError, read_drain_request

from .gate import COVERAGE, journal_since, tagged_restore
from .knowledge import KnowledgeError, Repository, _git
from .window import Window

STATUS, EXAMINED, VERSIONS, POLLS, STOPPED, SNAPSHOTS = (
    'status.json', 'examined.jsonl', 'versions.jsonl', 'polls.jsonl', 'stopped.json', 'snapshots')
RECEIPT = 'receipt.json'  # the custodian's terminal receipt, written as it exits
SPEND_REFUSED = 'spend-reservation-refused'
FLEX_DEFERRED = 'flex-capacity-deferred'
REQUEST_LIMIT = 'request-limit'
REQUEST_LIMIT_REJECTED = 'request-limit-rejected'
UNKNOWN = 'unknown'
NOT_RUN = ('lock-refused', 'not-started', 'host-unavailable')  # endings in which no session ran
SESSION_FAILURES = 2  # consecutive failed sessions that open the rate breaker and stop the runner
FLEX_BACKOFF_SECONDS = (30, 60, 120, 240, 300)
HYGIENE_BACKOFF_SECONDS = (60, 120, 240, 480, 600)
MAX_BROKER_RETRY_AFTER_SECONDS = 3600.0
FLEX_ESCALATION_REASON = 'consecutive-flex-deferrals'
SNAPSHOT_FAILURES = 3  # consecutive snapshots that failed or passed their bound
COVERAGE_DELIVERY_FILE = 'coverage-delivery.json'
HARD_STOP_REASONS = ('broker-revoked', 'cleanup-unconfirmed')
PENDING_RANGES = 16  # confirmed windows kept beyond a gap in the covered prefix; further ones are not counted
BREAKER_STATES = ('closed', 'open', 'half_open')


class RunnerError(ValueError):
    """The runner's own files cannot be read under the current contract."""


@dataclass(frozen=True)
class Settings:
    """Window threshold and ceiling, poll and tag-watch intervals, and reader page limits."""

    trigger_steps: int = 40
    ceiling_steps: int = 60
    poll_seconds: float = 15.0
    watch_seconds: float = 5.0
    op_page_limit: int = 256
    change_page_limit: int = 256

    def __post_init__(self):
        for name in ('trigger_steps', 'ceiling_steps', 'op_page_limit', 'change_page_limit'):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f'{name} must be a positive integer')
        if self.trigger_steps > self.ceiling_steps:
            raise ValueError('trigger_steps must not exceed ceiling_steps')
        for name in ('poll_seconds', 'watch_seconds'):
            value = getattr(self, name)
            if type(value) not in (int, float) or not 0 < value < 86400:
                raise ValueError(f'{name} must be a positive number of seconds')


@dataclass(frozen=True)
class FlexEscalation:
    """Explicit permission to use the real-time tier for a bounded cooldown."""

    after_deferrals: int = 3
    cooldown_windows: int = 2
    cooldown_seconds: int = 600

    def __post_init__(self):
        for name in ('after_deferrals', 'cooldown_windows', 'cooldown_seconds'):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f'flex_escalation.{name} must be a positive integer')
        if self.cooldown_windows > 2 or self.cooldown_seconds > 600:
            raise ValueError('flex_escalation cooldown must not exceed 2 windows or 600 seconds')


@dataclass(frozen=True)
class HygieneSettings:
    """Cadence, request/wall bounds and failure threshold for interleaved hygiene-only grooming. Spend is not
    capped here: it is drawn from the shared rolling budget."""

    enabled: bool = True
    min_windows: int = 3
    max_unexamined_steps: int = 25
    max_requests: int = 8
    wall_seconds: int = 150
    max_consecutive_failures: int = 2

    def __post_init__(self):
        if type(self.enabled) is not bool:
            raise ValueError('hygiene.enabled must be a boolean')
        for name in ('min_windows', 'max_requests', 'max_consecutive_failures'):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f'hygiene.{name} must be a positive integer')
        if type(self.max_unexamined_steps) is not int or self.max_unexamined_steps < 0:
            raise ValueError('hygiene.max_unexamined_steps must be a non-negative integer')
        if type(self.wall_seconds) is not int or self.wall_seconds <= 30:
            raise ValueError('hygiene.wall_seconds must be an integer exceeding 30')


@dataclass(frozen=True)
class Reading:
    """What one poll shows, bounded whatever the run's length: where the settled prefix ends, how far the
    reader has materialized it, and the leading run of one actor's operations beyond the examined cursor
    (at most the window ceiling, within the drain target when draining). `directory` is the staged window,
    set once a window is staged."""

    settled_through: int
    op_cursor: int
    end: dict | None  # {actor_id, op_seq, operation} of the last materialized operation
    run: tuple[dict, ...]  # each {actor_id, op_seq, operation}
    ended: bool  # the run's actor has ended
    hold_seconds: float = 0.0
    transaction_seconds: float = 0.0
    staging_seconds: float = 0.0
    directory: Path | None = None
    verified_last: int | None = None
    #: The reader's change cursor has caught up with every committed amendment of the settled prefix; a drain
    #: ends only once this holds as well as the examined cursor reaching its target.
    changes_exhausted: bool = True


@dataclass(frozen=True)
class Outcome:
    """What one session call returned. `state` is the session record's `sealed` or `aborted`, or None
    when no record came back; `refused` when the repository lock refused it before anything ran;
    `stop` a session stop reason, which the runner can act on."""

    state: str | None
    verdicts: tuple[dict, ...] = ()
    session_id: str | None = None
    refused: bool = False
    stop: str | None = None
    error: str | None = None
    details: dict = field(default_factory=dict)
    provider_error: bool = False
    retry_after_seconds: float | None = None


# Read one poll: `(after, limit, *, upto, closed, bound) -> Reading`, where `after` is the examined cursor.
Snapshotter = Callable[..., Reading]
Stager = Callable[[Reading, Window, Path], Reading]  # stage this window into this new parent
Session = Callable[[Reading, Window, str], Outcome]  # run one session over a window, under a label
HygieneSession = Callable[[Reading, str], Outcome]  # run one text-only hygiene session, under a label
HygieneCheck = Callable[[], dict]  # deterministic hygiene_trigger(records) result
Look = Callable[[], dict[str, dict]]  # new or updated tags: {version: {coverage, restored_from, restore}}


class LiveReader:
    """The real reader: a `ReadModel` beside the runner's files, one bounded page per call. Its `stage`
    builds a window's trace input from the model and the run directory."""

    def __init__(self, run: Path, directory: Path, settings: Settings = Settings()):
        self.run, self.settings = Path(run), settings
        self.model = ReadModel(Path(directory)/READ_MODEL)

    def __call__(self, after: int, limit: int, *, upto: int | None = None, closed: bool = False,
                 bound: float | None = None) -> Reading:
        kwargs = dict(op_page_limit=self.settings.op_page_limit, change_page_limit=self.settings.change_page_limit)
        if bound is not None:
            kwargs['transaction_bound'] = bound
        started = time.monotonic()
        op_cursor, change_cursor = self.model.cursors()
        page = read_page(self.run, op_cursor, change_cursor, closed_store=closed, **kwargs)
        position = self.model.apply(page)
        hold, transaction = page.hold_seconds, page.transaction_seconds
        run = tuple(self.model.next_run(after, limit, upto))
        ended = bool(run) and self.model.actor_ended(run[0]['actor_id'])
        return Reading(position.settled_through, position.op_cursor, position.last_operation, run, ended,
                       hold, transaction, time.monotonic() - started, changes_exhausted=page.changes_exhausted)

    def stage(self, reading: Reading, window: Window, parent: Path) -> Reading:
        began = time.monotonic()
        staged = stage_window(self.model, self.run, parent, window.actor, window.first, window.last)
        return replace(reading, directory=staged.directory, staging_seconds=time.monotonic() - began,
                       verified_last=staged.verified_last)


class TagLook:
    """Read appended journal rows and probe only consecutive new tag ordinals."""

    def __init__(self, repo: Repository):
        self.repo = repo
        self.next_tag = 0
        self.offset = self.journal_rows = 0

    def __call__(self) -> dict[str, dict]:
        offset, number, rows = journal_since(self.repo, self.offset, self.journal_rows, live=True)
        found = {}
        if not (self.repo.path/'.git').exists():
            return found
        restores = {row['version']: row for row in rows if row['restore'] is not None and row['version'] is not None}
        ordinal = self.next_tag
        while True:
            tag = f'v{ordinal}'
            ref = f'refs/tags/{tag}'
            oid = _git(self.repo.path, 'rev-parse', '--revs-only', '--no-flags', ref).decode().strip()
            if not oid:
                break
            self.repo._check_schema(oid)
            provenance = json.loads(self.repo._show(oid, 'provenance.json'))
            target, record = tagged_restore(_git(self.repo.path, 'show', '-s', '--format=%B', oid))
            row = restores.pop(tag, None)
            if row is not None and (row['restored_from'], row['restore']) != (target, record):
                raise KnowledgeError(f'{tag}: restore journal disagrees with the tagged commit')
            found[tag] = dict(coverage=provenance.get('last_admission', {}).get('coverage'),
                              restored_from=target, restore=record)
            ordinal += 1
        for tag, row in restores.items():
            target, record = tagged_restore(_git(self.repo.path, 'show', '-s', '--format=%B', f'refs/tags/{tag}'))
            if (target, record) != (row['restored_from'], row['restore']):
                raise KnowledgeError(f'{tag}: restore journal disagrees with the tagged commit')
        self.next_tag = ordinal
        self.offset, self.journal_rows = offset, number
        return found


def choose(read: Reading, settings: Settings, session: str) -> Window | None:
    """The next window by the design's rule, or None when none is due.

    The reading holds the leading run of one actor's settled operations beyond the examined cursor, at
    most `ceiling_steps` of them. A running actor's window is due at `trigger_steps`. An ended
    actor's tail remains eligible at any size. The window takes operations in `op_seq` order.
    """
    if not read.run:
        return None
    if read.ended or len(read.run) >= settings.trigger_steps:
        run = read.run[:settings.ceiling_steps]
        return Window(session, run[0]['actor_id'], run[0]['op_seq'], run[-1]['op_seq'])
    return None


class Coverage:
    """The covered prefix as one end and a few windows beyond a gap: `O(1)` to hold and to extend."""

    def __init__(self):
        self.end = 0
        self.actor_id: str | None = None
        self.operation: str | None = None
        self.pending: list[tuple[int, int, str, str]] = []

    def add(self, first: int, last: int, actor_id: str, operation: str) -> None:
        self.pending.append((first, last, actor_id, operation))
        self.pending.sort()
        kept = []
        for window in self.pending:
            if window[0] <= self.end + 1:
                if window[1] > self.end:
                    self.end, self.actor_id, self.operation = window[1], window[2], window[3]
            else:
                kept.append(window)
        self.pending = kept[:PENDING_RANGES]

    def snapshot(self) -> dict | None:
        return None if self.end == 0 else dict(actor_id=self.actor_id, op_seq=self.end, operation=self.operation)

    def reset(self, snapshot: dict | None) -> None:
        self.pending = []
        if snapshot is None:
            self.end, self.actor_id, self.operation = 0, None, None
        else:
            self.end, self.actor_id, self.operation = snapshot['op_seq'], snapshot['actor_id'], snapshot['operation']


def classify(outcome: Outcome) -> tuple[str, bool, bool]:
    """How a session ended, whether the cursor advances over its window, and whether it failed."""
    if (outcome.refused
            and not any(v.get('status') in ('published', 'unknown') for v in outcome.verdicts)):
        return 'lock-refused', False, False
    if (outcome.stop == FLEX_DEFERRED
            and not any(v.get('status') in ('published', 'unknown') for v in outcome.verdicts)):
        return FLEX_DEFERRED, False, False
    if (outcome.stop == SPEND_REFUSED and outcome.state == 'sealed'
            and not any(v.get('status') in ('published', 'unknown') for v in outcome.verdicts)):
        return SPEND_REFUSED, False, False
    if outcome.state is None and outcome.error is None and outcome.stop is not None:
        return ('host-unavailable' if outcome.stop.startswith('host-unavailable') else 'not-started'), False, False
    if outcome.state != 'sealed':
        return 'aborted', False, True
    statuses = [v.get('status') for v in outcome.verdicts if v.get('operation', 'submission') == 'submission']
    if outcome.provider_error:
        label = 'unconfirmed' if 'unknown' in statuses else 'rejected' if 'rejected' in statuses else 'provider-error'
        return label, any(status in ('published', 'unknown') for status in statuses), True
    if 'rejected' in statuses:
        return 'rejected', True, True
    if 'unknown' in statuses:
        return 'unconfirmed', True, True
    if 'published' in statuses:
        return 'accepted', True, False
    return 'nothing-submitted', True, False


def _number(version: str) -> int:
    return int(version[1:])


def _valid_retry_after(value: object) -> float | None:
    if type(value) in (int, float) and math.isfinite(value) and value >= 0:
        return min(float(value), MAX_BROKER_RETRY_AFTER_SECONDS)
    return None


def _cut(path: Path) -> bytes:
    """An append-only file's whole lines, after cutting the file itself back to its last newline."""
    if not path.is_file():
        return b''
    data = path.read_bytes()
    whole = data.rfind(b'\n') + 1
    if whole < len(data):
        os.truncate(path, whole)
    return data[:whole]


def _lines(path: Path) -> list[dict]:
    """An append-only file's rows. A last line cut short by a killed writer is removed from the file
    before anything appends to it, so it is never joined to the next row."""
    rows = []
    for number, line in enumerate(_cut(path).splitlines(), 1):
        try:
            rows.append(json.loads(line))
        except ValueError:
            raise RunnerError(f'{path}:{number}: unreadable row') from None
    return rows


def _replace(path: Path, value: dict, *, indent: int | None = None) -> None:
    """Write a JSON file whole: a temporary file beside it, then a rename over it."""
    partial = path.with_name(f'.{path.name}.partial')
    partial.write_text(json.dumps(value, indent=indent, sort_keys=True, default=str) + '\n')
    os.replace(partial, path)


class Runner:
    """One runner over one live run. `poll` does one poll; `run` polls until the runner ends."""

    def __init__(self, directory: Path, session: str, *, snapshot: Snapshotter, session_call: Session, look: Look,
                 settings: Settings = Settings(), clock=time, sleep: Callable[[float], None] = time.sleep,
                 run: Path | None = None, hygiene_call: HygieneSession | None = None,
                 hygiene_check: HygieneCheck | None = None, hygiene_settings: HygieneSettings = HygieneSettings(),
                 flex_escalation: FlexEscalation | None = None, drain_session: str | None = None,
                 stage: Stager | None = None):
        """`run` is the live run directory, checked at each poll for the custodian's receipt. `snapshot` reads
        one poll; `stage` (if any) stages a window for the session call."""
        self.directory, self.session, self.run_directory = Path(directory), session, run
        self.snapshot, self.session_call, self.look, self.stage = snapshot, session_call, look, stage
        self.hygiene_call, self.hygiene_check, self.hygiene_settings = hygiene_call, hygiene_check, hygiene_settings
        self.settings, self.clock, self.sleep = settings, clock, sleep
        self.flex_escalation = flex_escalation
        self.drain_session = drain_session
        self.drain = None
        self.drain_end = None
        self.directory.mkdir(parents=True, exist_ok=True)
        shutil.rmtree(self.directory/SNAPSHOTS, ignore_errors=True)  # a killed runner's staged window
        self.poll_id = 0
        self.confirmation: tuple[str, float] | None = None
        for row in _lines(self.directory/POLLS):
            if (not isinstance(row, dict) or row.get('schema') != POLL_SCHEMA
                    or type(row.get('poll_id')) is not int or row['poll_id'] <= self.poll_id):
                raise RunnerError(f'{self.directory/POLLS}: expected increasing {POLL_SCHEMA} poll IDs')
            self.poll_id = row['poll_id']
            delivery = row.get('coverage_delivery')
            if (isinstance(delivery, dict) and coverage_delivery_key(delivery) is not None
                    and wall_seconds(delivery.get('confirmed_wall'))):
                self.confirmation = delivery['version'], delivery['confirmed_wall']
        self.rows = _lines(self.directory/EXAMINED)
        if any(row.get('schema') != EXAMINED_SCHEMA or row.get('event') == 'start'
               and (type(row.get('poll_id')) is not int or not 1 <= row['poll_id'] <= self.poll_id) for row in self.rows):
            raise RunnerError(f'{self.directory/EXAMINED}: not {EXAMINED_SCHEMA}')
        self.versions: dict[str, dict] = {}
        for row in _lines(self.directory/VERSIONS):
            if row.get('schema') != VERSION_SCHEMA:
                raise RunnerError(f'{self.directory/VERSIONS}: not {VERSION_SCHEMA}')
            self.versions[row['version']] = row
        self.baseline = not self.versions and not (self.directory/VERSIONS).exists()
        self.lock = threading.RLock()
        self.last_look_began: float | None = None
        self.look_error: str | None = None
        self.last: Reading | None = None
        self.read_wall: dict | None = None
        self.current: dict | None = None
        self.snapshot_failures = 0
        self.state, self.reason = 'polling', None
        self._replay()
        if (self.directory/STOPPED).is_file():
            stopped = json.loads((self.directory/STOPPED).read_text())
            self.state, self.reason = 'stopped', stopped.get('reason', UNKNOWN)

    # The aggregates -------------------------------------------------------------------------------

    def _replay(self) -> None:
        """Rebuild every incremental aggregate from the two append-only files, once, when loading."""
        self.cursor = 0
        self.session_failure_count = 0
        self.hygiene_failure_count = 0
        self.last_hygiene_ended_wall: float | None = None
        self.windows_since_hygiene = 0
        self.hygiene_state = 'not-evaluated'
        self.last_hygiene_version: int | None = None
        self.hygiene_digest: str | None = None
        self.last_hygiene_index = -1  # the index in `rows` of the last hygiene attempt that ran
        self.coverage = Coverage()
        self.prefix_at: dict[int, dict | None] = {}  # confirmed version number -> covered prefix when confirmed
        self.confirmed_numbers: list[int] = []
        self.dead: list[tuple[int, int]] = []  # (restore target, restore version): versions strictly between are dropped
        self.pending_claims: dict[str, dict] = {}  # label -> {window, version|None}
        self.unconfirmed_ops = 0
        self.restore: dict | None = None
        self.latest_version: int | None = None
        self.publication_count = 0
        self.baseline_published = False
        self.broker_backoff_until: dict[bool, float] = {False: 0.0, True: 0.0}
        for index, row in enumerate(self.rows):
            if row['event'] == 'end':
                self._account_end(row, row.get('session_kind') == 'hygiene', index)
        for version, entry in sorted(self.versions.items(), key=lambda item: _number(item[0])):
            self._absorb(version, entry, record_confirmation=False)

    def _account_broker_backoff(self, row: dict) -> None:
        details = row.get('details') or {}
        escalated_route = bool(details.get('escalation_reason'))
        retry_after = _valid_retry_after(details.get('broker_retry_after_seconds'))
        if retry_after is not None and retry_after > 0 and wall_seconds(row.get('ended_wall')):
            self.broker_backoff_until[escalated_route] = max(
                self.broker_backoff_until[escalated_route], row['ended_wall'] + retry_after)
        elif row['outcome'] not in (*NOT_RUN, 'interrupted'):
            self.broker_backoff_until[escalated_route] = 0.0

    def _account_end(self, row: dict, hygiene: bool, index: int) -> None:
        self._account_broker_backoff(row)
        if hygiene:
            for verdict in row['verdicts']:
                if verdict.get('status') == 'published' and verdict.get('version'):
                    self.last_hygiene_version = _number(verdict['version'])
            if row['outcome'] in (*NOT_RUN, 'interrupted', FLEX_DEFERRED):
                return
            if row['failed']:
                self.hygiene_failure_count += 1
            elif row['outcome'] != REQUEST_LIMIT:
                self.hygiene_failure_count = 0
            self.last_hygiene_ended_wall = row['ended_wall']
            self.last_hygiene_index, self.windows_since_hygiene = index, 0
            if not row['failed'] and row['outcome'] in ('accepted', 'nothing-submitted'):
                digest = (row.get('details') or {}).get('hygiene_digest')
                if isinstance(digest, str):
                    self.hygiene_digest = digest
            return
        if row['advanced'] and isinstance(row.get('window'), dict):
            self.cursor = max(self.cursor, row['window']['last'])
        if row['outcome'] not in (*NOT_RUN, 'interrupted', SPEND_REFUSED, FLEX_DEFERRED):
            self.session_failure_count = self.session_failure_count + 1 if row['failed'] else 0
        for verdict in row['verdicts']:
            if verdict.get('status') in ('published', 'unknown') and isinstance(row.get('window'), dict):
                if row['label'] not in self.pending_claims:
                    self.unconfirmed_ops += row['window']['last'] - row['window']['first'] + 1
                self.pending_claims[row['label']] = dict(window=row['window'], version=verdict.get('version'),
                                                         verified_last=row.get('verified_last', row['window']['last']),
                                                         operation=row.get('verified_operation', row.get('last_operation_id')),
                                                         index=index)

    def _stamp(self, window: dict) -> dict:
        return dict(schema=COVERAGE, session=window['session'], actor=window['actor'], last_step=window['last'])

    def _live(self, number: int) -> bool:
        return not any(target < number < version for target, version in self.dead)

    def _absorb(self, version: str, entry: dict, *, record_confirmation: bool = True) -> None:
        """Fold one seen version into the aggregates: its publication count, a restore's fall-back, or
        the confirmation of the window that claims it."""
        number = _number(version)
        self.latest_version = number if self.latest_version is None else max(self.latest_version, number)
        if entry['baseline']:
            self.baseline_published = self.baseline_published or number > 0
        else:
            self.publication_count += 1
        restored = entry['restored_from']
        if restored not in (None, UNKNOWN) and not entry['baseline']:
            target = _number(restored)
            self.dead.append((target, number))
            kept = bisect_right(self.confirmed_numbers, target)  # confirmed versions at or below the target
            for dropped in self.confirmed_numbers[kept:]:
                del self.prefix_at[dropped]
            del self.confirmed_numbers[kept:]
            self.coverage.reset(self.prefix_at[self.confirmed_numbers[-1]] if self.confirmed_numbers else None)
            record = entry.get('restore')
            self.restore = record if isinstance(record, dict) else dict(seq=UNKNOWN, wall=UNKNOWN, target_version=target)
            return
        self._confirm_claims(record=record_confirmation, through=number if not record_confirmation else None)

    def _confirm_claims(self, *, record: bool = True, through: int | None = None) -> None:
        for label, claim in sorted(self.pending_claims.items(), key=lambda item: item[1]['version'] and _number(item[1]['version']) or 0):
            version = claim['version']
            entry = self.versions.get(version) if version else None
            number = _number(version) if version else None
            window = claim['window']
            last = claim['verified_last']
            if (entry is None or (through is not None and number > through) or entry['restored_from'] is not None
                    or entry['coverage'] != self._stamp(dict(window, last=last)) or not self._live(number)):
                continue
            if last >= window['first']:
                self.coverage.add(window['first'], last, window['actor'], claim['operation'] or UNKNOWN)
            insort(self.confirmed_numbers, number)
            covered_end = self.coverage.snapshot()
            self.prefix_at[number] = covered_end
            if claim['index'] > self.last_hygiene_index:
                self.windows_since_hygiene += 1
            self.unconfirmed_ops -= window['last'] - window['first'] + 1
            del self.pending_claims[label]
            # A watcher can see a tag before the session returns its publication claim.
            if record:
                if self.confirmation is None or number >= _number(self.confirmation[0]):
                    self.confirmation = version, self.clock.time()
                if 'covered_end' in entry and entry['covered_end'] != covered_end:
                    updated = dict(entry, covered_end=covered_end)
                    self.versions[version] = updated
                    self._append(VERSIONS, updated)

    def covered_prefix(self) -> dict:
        settled = 0 if self.last is None else self.last.settled_through
        return dict(settled_through=settled, end=self.coverage.snapshot(), restore=self.restore)

    def counts(self) -> dict:
        settled = 0 if self.last is None else self.last.settled_through
        return dict(examined_ops=self.cursor, unconfirmed_ops=self.unconfirmed_ops,
                    unexamined_ops=max(0, settled - self.cursor))

    def breaker(self) -> dict:
        failures = self.session_failure_count
        state = 'open' if failures >= SESSION_FAILURES else 'half_open' if failures else 'closed'
        return dict(state=state, failures=failures, open_until_wall=None)

    def hygiene_summary(self) -> dict:
        return dict(state=self._hygiene_breaker() or self.hygiene_state, last_version=self.last_hygiene_version,
                    pending_count=self.windows_since_hygiene)

    def _hygiene_breaker(self) -> str | None:
        if not self.hygiene_settings.enabled:
            return None
        excess = self.hygiene_failure_count - self.hygiene_settings.max_consecutive_failures
        if excess < 0 or self.last_hygiene_ended_wall is None:
            return None
        delay = HYGIENE_BACKOFF_SECONDS[min(excess, len(HYGIENE_BACKOFF_SECONDS) - 1)]
        return 'cooldown' if self.clock.time() < self.last_hygiene_ended_wall + delay else 'half-open'

    def drain_summary(self) -> dict | None:
        if self.drain is None:
            return None
        return dict(state=self.drain['state'], target_settled_through=self.drain['target']['settled_through'],
                    target_last_operation=self.drain['target']['last_operation'],
                    deadline_wall=self.drain['target']['drain_deadline_wall'],
                    examined_ops=self.cursor, confirmed_covered_ops=self.coverage.end)

    def summary(self) -> dict:
        """The bounded aggregates shared by the poll rows, the examined rows and the status."""
        return dict(covered_prefix=self.covered_prefix(), **self.counts(),
                    latest_version=self.latest_version, publication_count=self.publication_count,
                    baseline_published=self.baseline_published,
                    drain=self.drain_summary(), hygiene=self.hygiene_summary(), rate_breaker=self.breaker())

    # The record -----------------------------------------------------------------------------------

    def _append(self, name: str, row: dict) -> None:
        with (self.directory/name).open('a') as stream:
            stream.write(json.dumps(row, sort_keys=True, default=str) + '\n')

    def session_failures(self) -> int:
        return self.session_failure_count

    def hygiene_failures(self) -> int:
        return self.hygiene_failure_count

    def flex_deferrals(self) -> int:
        return self._flex_streak()[0]

    def _flex_streak(self) -> tuple[int, float | None]:
        count = 0
        last = None
        for row in reversed(self.rows):
            if row.get('session_kind') == 'hygiene':
                continue
            if row['event'] == 'start':
                if 'flex_cooldown_until' in (row.get('details') or {}):
                    break  # the next Flex probe starts a fresh streak
                continue
            if row['outcome'] in (*NOT_RUN, 'interrupted'):
                continue
            if row.get('stop') != FLEX_DEFERRED:
                break
            if last is None:
                last = row['ended_wall']
            count += 1
        return count, last

    def _active_escalation_deadline(self, now: float) -> float | None:
        settings = self.flex_escalation
        if settings is None:
            return None
        completed = 0
        for row in reversed(self.rows):
            if row.get('session_kind') == 'hygiene':
                continue
            if row['event'] == 'end':
                completed += row['advanced']
                if completed >= settings.cooldown_windows:
                    break
            else:
                deadline = (row.get('details') or {}).get('flex_cooldown_until')
                if deadline is not None:
                    return deadline if now < deadline else None
        return None

    def _active_escalation(self, now: float) -> str | None:
        return FLEX_ESCALATION_REASON if self._active_escalation_deadline(now) is not None else None

    def _ingestion_escalation(self, now: float) -> tuple[str | None, float | None]:
        """Return `(escalation_reason, flex_cooldown_until)` for the next ingestion session at `now`."""
        reason = self._active_escalation(now)
        if reason is not None:
            return reason, None
        policy = self.flex_escalation
        if policy is not None and self.flex_deferrals() >= policy.after_deferrals:
            return FLEX_ESCALATION_REASON, now + policy.cooldown_seconds
        return None, None

    def _flex_backoff(self) -> float | None:
        deferrals, last_deferral = self._flex_streak()
        if last_deferral is None:
            return None
        return last_deferral + FLEX_BACKOFF_SECONDS[min(deferrals, len(FLEX_BACKOFF_SECONDS)) - 1]

    def _broker_backoff(self, now: float, *, escalated: bool) -> float | None:
        deadline = self.broker_backoff_until.get(escalated, 0.0)
        return deadline if now < deadline else None

    def _next_dispatch_wall(self, now: float, *, escalated: bool, backoff: float) -> float:
        """Earliest wall time an ingestion route can dispatch, allowing escalation expiry back to Flex."""
        if not escalated:
            return backoff
        esc_deadline = self._active_escalation_deadline(now)
        if esc_deadline is None or esc_deadline >= backoff:
            return backoff
        policy = self.flex_escalation
        if policy is not None and self.flex_deferrals() >= policy.after_deferrals:
            return backoff
        flex_candidates = [esc_deadline]
        flex_backoff = self._flex_backoff()
        if flex_backoff is not None:
            flex_candidates.append(flex_backoff)
        flex_broker = self._broker_backoff(esc_deadline, escalated=False)
        if flex_broker is not None:
            flex_candidates.append(flex_broker)
        return min(backoff, max(flex_candidates))

    # The publication watch ------------------------------------------------------------------------

    def _look(self) -> None:
        began = self.clock.time()
        try:
            seen = self.look()
        except Exception as exc:  # noqa: BLE001 - a failed look is recorded, and the next one tries again
            with self.lock:
                self.look_error = f'{type(exc).__name__}: {exc}'
            return
        ended = self.clock.time()
        with self.lock:
            self.look_error = None
            for version, info in sorted(seen.items(), key=lambda item: _number(item[0])):
                entry = self.versions.get(version)
                if entry is None:
                    entry = dict(schema=VERSION_SCHEMA, version=version, baseline=self.baseline,
                                 last_absent_began_wall=UNKNOWN if self.baseline or self.last_look_began is None
                                 else self.last_look_began,
                                 first_present_ended_wall=ended, coverage=info['coverage'],
                                 restored_from=info['restored_from'], restore=info.get('restore'))
                    fresh = True
                elif ((entry['coverage'], entry['restored_from'], entry.get('restore'))
                      != (info['coverage'], info['restored_from'], info.get('restore'))
                      and UNKNOWN not in (info['coverage'], info['restored_from'])):
                    entry = dict(entry, coverage=info['coverage'], restored_from=info['restored_from'],
                                 restore=info.get('restore'))
                    fresh = False
                else:
                    continue
                self.versions[version] = entry
                if fresh:
                    self._absorb(version, entry)
                elif entry['restored_from'] is not None:
                    # Rebuild in publication order once when an earlier restore is resolved.
                    self._replay()
                else:
                    self._confirm_claims()
                number = _number(version)
                row = dict(entry, covered_end=self.prefix_at.get(number))
                self.versions[version] = row
                self._append(VERSIONS, row)
            self.baseline = False
            self.last_look_began = began
            self._confirm_claims()

    def _watching(self) -> tuple[threading.Event, threading.Thread]:
        stop = threading.Event()

        def loop():
            while not stop.wait(self.settings.watch_seconds):
                self._look()

        thread = threading.Thread(target=loop, name='curator-runner-watch', daemon=True)
        thread.start()
        return stop, thread

    # Status ---------------------------------------------------------------------------------------

    def status(self) -> dict:
        """The status file's content: `curator-runner-status/3`, `O(1)` in the length of the run, in the
        number of actors, sessions and versions. Counts are as of the last successful read. `restore` in
        the covered prefix is the gate's durable `{seq, wall, target_version}` of the latest restore."""
        with self.lock:
            return dict(schema=STATUS_SCHEMA, session=self.session, updated_wall=self.clock.time(), state=self.state,
                        **self.summary())

    def _write_status(self) -> None:
        with self.lock:
            _replace(self.directory/STATUS, self.status(), indent=1)

    def coverage_delivery(self) -> dict | None:
        return None

    def _poll_row(self, row: dict, outcome: str, **extra) -> None:
        delivery = self.coverage_delivery()
        with self.lock:
            self._append(POLLS, dict(row, **extra, schema=POLL_SCHEMA, ended_wall=self.clock.time(), outcome=outcome,
                                     coverage_delivery=delivery, **self.summary()))

    def _finish(self, state: str, reason: str) -> None:
        try:
            self._read_drain()
        except (OSError, ValueError):
            pass  # a malformed request has already refused drain admission
        if self.drain is not None:
            if reason == 'drained':
                disposition = reason
            elif reason == SPEND_REFUSED:
                disposition = 'budget-reached'
            elif self.clock.monotonic() >= self.drain_end or reason == 'deadline-reached':
                disposition = 'deadline-reached'
            elif reason == 'interrupted' or reason.startswith(('read refused:', 'error:')) or self.snapshot_failures:
                disposition = 'interrupted'
            else:
                disposition = 'provider-limited'
            self.drain['state'] = disposition
        self.state, self.reason = state, reason
        if state == 'stopped' and not (self.directory/STOPPED).exists():
            _replace(self.directory/STOPPED, dict(schema=STOPPED_SCHEMA, reason=reason, wall=self.clock.time()))
        self._write_status()

    def _read_drain(self) -> None:
        if self.drain_session is None or self.drain is not None:
            return
        request = read_drain_request(self.directory/DRAIN_REQUEST, self.drain_session)
        if request is not None:
            deadline = request['drain_deadline_wall']
            self.drain_end = self.clock.monotonic() + (max(0., deadline - self.clock.time()) if deadline is not None
                                                       else 31536000.)
            self.drain = dict(target=request, state='draining')

    def _closing(self) -> bool:
        return self.run_directory is not None and (self.run_directory/STORE_CLOSING_MARKER).exists()

    # Polling --------------------------------------------------------------------------------------

    @property
    def done(self) -> bool:
        return self.state in ('stopped', 'ended')

    def poll(self) -> bool:
        """One poll; False once the runner has ended or stopped, after which it never reads again."""
        if self.done:
            return False
        parent = self.directory/SNAPSHOTS/uuid.uuid4().hex
        try:
            parent.mkdir(parents=True)
            return self._poll(parent)
        except KeyboardInterrupt:
            if self.current is not None:  # the session leaves its own aborted record
                self._end(self.current['label'], Outcome(state=None, error='interrupted'), ('interrupted', False, False))
            self._finish('ended', 'interrupted')
            raise
        finally:
            shutil.rmtree(parent, ignore_errors=True)  # a staged window is never kept past its poll

    def _drained(self) -> bool:
        """The drain target is examined and the closed-store read has every committed amendment of it."""
        return (self.drain is not None and self.cursor >= self.drain['target']['settled_through']
                and self.last is not None and self.last.changes_exhausted)

    def _poll(self, parent: Path) -> bool:
        began = self.clock.time()
        self.poll_id += 1
        decision = dict(leading_actor=None, leading_run_length=None, actor_ended=None,
                        regular_threshold=self.settings.trigger_steps, disposition='unevaluated', window_label=None)
        row = dict(poll_id=self.poll_id, began_wall=began, decision=decision)
        self._read_drain()
        if self.drain is not None and self.clock.monotonic() >= self.drain_end:
            self._poll_row(row, 'deadline-reached')
            self._finish('ended', 'deadline-reached')
            return False
        if self.drain is None and self.run_directory is not None and os.path.lexists(self.run_directory/RECEIPT):
            self._read_drain()  # re-read the drain request once more before treating the receipt as a non-drain closeout
        if self.drain is not None and self.clock.monotonic() >= self.drain_end:
            self._poll_row(row, 'deadline-reached')
            self._finish('ended', 'deadline-reached')
            return False
        if self.drain is None and self.run_directory is not None and os.path.lexists(self.run_directory/RECEIPT):
            # The custodian has ended, with or without a closing marker (one that died writes none).
            self._poll_row(row, 'custodian-ended')
            self._finish('ended', 'store-closed')
            return False
        try:
            if self.drain is None:
                read = self.snapshot(self.cursor, self.settings.ceiling_steps)
            else:
                target = self.drain['target']
                read = self.snapshot(self.cursor, self.settings.ceiling_steps, upto=target['settled_through'], closed=True,
                                     bound=max(.05, min(1., self.drain_end - self.clock.monotonic())))
                last = target['last_operation']
                if (read.settled_through != target['settled_through']
                        or (last is not None and read.end != last and read.op_cursor == target['settled_through'])):
                    raise SnapshotError('Closed store differs from the frozen curator drain prefix')
        except ReadRefused as refused:
            self._poll_row(row, f'refused:{refused.reason}')
            if refused.reason == 'closing':
                if self.drain_session is not None:
                    return True  # wait for the explicit drain request or the custodian receipt
                self._finish('ended', 'store-closing')  # the custodian is closing: no further read
                return False
            if refused.reason == 'no-store':
                self._write_status()  # play has not begun: wait for the next poll
                return True
            self._finish('stopped', f'read refused: {refused.reason}')
            return False
        except (SnapshotError, SealedStoreError) as error:
            self.snapshot_failures += 1
            kind = 'over-bound' if isinstance(error, BoundExceeded) else 'failed'
            self._poll_row(row, kind, error=str(error)[:400])
            if self.snapshot_failures >= SNAPSHOT_FAILURES:
                self._finish('stopped', f'{SNAPSHOT_FAILURES} consecutive snapshots failed or passed their bound')
                return False
            self._write_status()
            return True
        self.snapshot_failures = 0
        with self.lock:
            self.last, self.read_wall = read, dict(began=began, ended=self.clock.time())
        actor = read.run[0]['actor_id'] if read.run else None
        count = len(read.run)
        decision.update(leading_actor=actor, leading_run_length=count, actor_ended=read.ended)
        window = trigger = label = None
        backoff = None
        try:
            if self.drain is None and self.drain_session is not None and self._closing():
                decision['disposition'] = 'blocked'
                return True
            window = choose(read, self.settings, self.session)
            if window is None:
                decision['disposition'] = 'below_threshold'
                if self.drain is None:
                    trigger = self._due_hygiene(read)
                    if trigger is not None:
                        label = f'hygiene-{uuid.uuid4().hex[:8]}'
            else:
                self.hygiene_state = 'ingestion-due'
                now = self.clock.time()
                escalation_reason, _ = self._ingestion_escalation(now)
                escalated = escalation_reason is not None
                flex_backoff = None if escalated else self._flex_backoff()
                broker_backoff = self._broker_backoff(now, escalated=escalated)
                candidates = [ts for ts in (flex_backoff, broker_backoff) if ts is not None and now < ts]
                if candidates:
                    backoff = max(candidates)
                    decision['disposition'] = 'blocked'
                else:
                    backoff = None
                    decision['disposition'] = 'regular' if count >= self.settings.trigger_steps else 'ended_tail'
                    label = f'{window.actor}-{window.first}-{window.last}-{uuid.uuid4().hex[:8]}'
            decision['window_label'] = label if window is not None else None
        finally:
            self._poll_row(row, 'read', hold_seconds=read.hold_seconds, transaction_seconds=read.transaction_seconds,
                           staging_seconds=read.staging_seconds)
        if window is None:
            if self.drain is not None and self._drained():
                self._finish('ended', 'drained')
                return False
            if trigger is not None:
                return self._hygiene_session(read, trigger, label)
            self._write_status()
            return True
        if backoff is not None:
            deadline = None if self.drain is None else self.drain['target']['drain_deadline_wall']
            if deadline is not None and self._next_dispatch_wall(now, escalated=escalated, backoff=backoff) >= deadline:
                self._finish('stopped', 'provider-backoff')
                return False
            self._write_status()
            return True
        return self._session(read, window, parent, label)

    def _evaluate_hygiene(self, read: Reading) -> tuple[str, dict | None]:
        """Evaluate hygiene eligibility; return the disposition and the trigger payload when eligible."""
        hs = self.hygiene_settings
        backlog = self.counts()['unexamined_ops']
        if not hs.enabled or self.hygiene_call is None or self.hygiene_check is None:
            return 'disabled', None
        breaker = self._hygiene_breaker()
        if breaker == 'cooldown':
            return breaker, None
        if backlog > hs.max_unexamined_steps:
            return 'backlog', None
        required_windows = min(hs.min_windows, 1) if breaker == 'half-open' else hs.min_windows
        if self.windows_since_hygiene < required_windows:
            return 'min-windows', None
        available = getattr(self.hygiene_call, 'available', None)
        if callable(available):
            try:
                if not available():
                    return 'unavailable', None
            except Exception:  # noqa: BLE001 - a hygiene preflight error never halts ingestion
                return 'unavailable', None
        try:
            trigger = self.hygiene_check()
        except Exception:  # noqa: BLE001 - a hygiene check error never halts ingestion
            return 'check-error', None
        if not isinstance(trigger, dict):
            return 'check-error', None
        raw_triggered = trigger.get('triggered')
        raw_reasons = trigger.get('reasons', [])
        raw_counts = trigger.get('counts', {})
        raw_digest = trigger.get('digest')
        if (type(raw_triggered) is not bool or not isinstance(raw_reasons, (list, tuple))
                or not all(isinstance(item, str) for item in raw_reasons)
                or not isinstance(raw_counts, dict)
                or not all(isinstance(k, str) and type(v) is int and v >= 0 for k, v in raw_counts.items())
                or (raw_digest is not None and not isinstance(raw_digest, str))):
            return 'check-error', None
        validated = dict(triggered=raw_triggered, reasons=list(raw_reasons), counts=dict(raw_counts), digest=raw_digest)
        if not raw_triggered:
            return 'no-work', None
        if raw_digest is not None and raw_digest == self.hygiene_digest:
            return 'digest-seen', None
        now = self.clock.time()
        if self._broker_backoff(now, escalated=self._active_escalation(now) is not None) is not None:
            return 'unavailable', None
        return 'eligible', validated

    def _due_hygiene(self, read: Reading) -> dict | None:
        """Return the deterministic hygiene trigger payload when an interleaved hygiene pass is eligible."""
        self.hygiene_state, trigger = self._evaluate_hygiene(read)
        return trigger

    def _recorded_outcome(self, outcome: Outcome, escalation_reason: str | None,
                          *, extra_details: dict | None = None) -> Outcome:
        details = dict(outcome.details)
        if extra_details:
            details.update(extra_details)
        retry_after = _valid_retry_after(outcome.retry_after_seconds)
        if retry_after is not None and retry_after > 0:
            details['broker_retry_after_seconds'] = retry_after
        if escalation_reason is not None and details.get('escalation_reason') is None:
            details['escalation_reason'] = escalation_reason
        return Outcome(
            state=outcome.state, verdicts=outcome.verdicts, session_id=outcome.session_id,
            refused=outcome.refused, stop=outcome.stop, error=outcome.error, details=details,
            provider_error=outcome.provider_error, retry_after_seconds=outcome.retry_after_seconds,
        )

    def _hygiene_session(self, read: Reading, trigger: dict, label: str) -> bool:
        self._look()
        if self.drain_session is not None and self._closing():
            return True
        start = dict(schema=EXAMINED_SCHEMA, event='start', poll_id=self.poll_id, session_kind='hygiene', label=label, window=None,
                     hygiene_trigger=dict(digest=trigger.get('digest'), reasons=trigger.get('reasons', []),
                                          counts=trigger.get('counts', {})),
                     started_wall=self.clock.time(), coverage=self.summary())
        escalation_reason = self._active_escalation(start['started_wall'])
        if self._broker_backoff(start['started_wall'], escalated=escalation_reason is not None) is not None:
            self.state = 'polling'
            self._write_status()
            return True
        with self.lock:
            self.rows.append(start)
            self._append(EXAMINED, start)
            self.current = dict(label=label, session_kind='hygiene', window=None, started_wall=start['started_wall'])
        self.state = 'in-session'
        self._write_status()
        stop, watcher = self._watching()
        try:
            route = {'escalation_reason': escalation_reason} if escalation_reason else {}
            outcome = self.hygiene_call(read, label, **route)
        except Exception as exc:  # noqa: BLE001 - a failed hygiene pass never crashes ingestion
            outcome = Outcome(state=None, error=f'{type(exc).__name__}: {str(exc)[:400]}')
        finally:
            stop.set()
            watcher.join()
        self._look()
        name, _, failed = classify(outcome)
        if outcome.stop == SPEND_REFUSED:
            failed = True
        elif outcome.state == 'sealed' and not failed:
            if outcome.stop == REQUEST_LIMIT_REJECTED:
                name, failed = 'rejected', True
            elif outcome.stop == REQUEST_LIMIT and not outcome.verdicts:
                name = REQUEST_LIMIT
        extra = {}
        if (not failed and outcome.stop != REQUEST_LIMIT and name in ('accepted', 'nothing-submitted')
                and isinstance(trigger.get('digest'), str)):
            extra['hygiene_digest'] = trigger['digest']
        self._end(label, self._recorded_outcome(outcome, escalation_reason, extra_details=extra), (name, False, failed))
        if outcome.stop in HARD_STOP_REASONS:
            self._finish('stopped', outcome.stop)
            return False
        self.state = 'polling'
        self._write_status()
        return True

    def _session(self, read: Reading, window: Window, parent: Path, label: str) -> bool:
        record = window.record()
        self._look()  # once before the session starts
        if self.drain is None and self.drain_session is not None and self._closing():
            return True
        if self.drain is not None and self.clock.monotonic() >= self.drain_end:
            self._finish('ended', 'deadline-reached')
            return False
        first_run, last_run = read.run[0], next(op for op in read.run if op['op_seq'] == window.last)
        start = dict(schema=EXAMINED_SCHEMA, event='start', poll_id=self.poll_id, label=label, window=record,
                     first_operation=first_run['operation'], last_operation=last_run['operation'],
                     started_wall=self.clock.time(), coverage=self.summary())
        escalation_reason, cooldown_until = self._ingestion_escalation(start['started_wall'])
        escalated = escalation_reason is not None
        broker_backoff = self._broker_backoff(start['started_wall'], escalated=escalated)
        if broker_backoff is not None:
            deadline = None if self.drain is None else self.drain['target']['drain_deadline_wall']
            if deadline is not None and self._next_dispatch_wall(
                    start['started_wall'], escalated=escalated, backoff=broker_backoff) >= deadline:
                self._finish('stopped', 'provider-backoff')
                return False
            self.state = 'polling'
            self._write_status()
            return True
        if cooldown_until is not None:
            start['details'] = dict(flex_cooldown_until=cooldown_until)
        with self.lock:
            self.rows.append(start)
            self._append(EXAMINED, start)
            self.current = dict(label=label, window=record, started_wall=start['started_wall'])
        self.state = 'in-session'
        self._write_status()
        stop, watcher = self._watching()
        verified_last = window.last
        try:
            route = {'escalation_reason': escalation_reason} if escalation_reason else {}
            if self.drain is not None:
                route['drain_deadline'] = self.drain_end
            staged = self.stage(read, window, parent) if self.stage is not None else read
            verified_last = staged.verified_last if staged.verified_last is not None else window.last
            outcome = self.session_call(staged, window, label, **route)
        except Exception as exc:  # noqa: BLE001 - a session that raised is a failed session, not a crashed runner
            outcome = Outcome(state=None, error=f'{type(exc).__name__}: {str(exc)[:400]}')
        finally:
            stop.set()
            watcher.join()
        self._look()  # once after it returns
        recorded = self._recorded_outcome(outcome, escalation_reason)
        how = classify(recorded)
        verified_operation = next((op['operation'] for op in read.run if op['op_seq'] == verified_last), None)
        self._end(label, recorded, how, verified=(verified_last, verified_operation))
        if outcome.stop == SPEND_REFUSED:
            self._finish('stopped', SPEND_REFUSED)
            return False
        elif outcome.stop not in (None, FLEX_DEFERRED):
            self._finish('stopped', outcome.stop)
            return False
        if self.session_failures() >= SESSION_FAILURES:
            self._finish('stopped', f'{SESSION_FAILURES} consecutive failed sessions')
            return False
        self.state = 'polling'
        self._write_status()
        return True

    def _end(self, label: str, outcome: Outcome, how: tuple[str, bool, bool], *,
             verified: tuple[int, str | None] | None = None) -> None:
        name, advanced, failed = how
        start = next(row for row in reversed(self.rows) if row['event'] == 'start' and row['label'] == label)
        end = dict(schema=EXAMINED_SCHEMA, event='end', label=label, window=start['window'],
                   session_id=outcome.session_id, outcome=name, advanced=advanced, failed=failed,
                   state=outcome.state, error=outcome.error, stop=outcome.stop,
                   verdicts=[dict(operation=v.get('operation'), status=v.get('status'), version=v.get('version'))
                             for v in outcome.verdicts],
                   details=outcome.details, ended_wall=self.clock.time(),
                   last_operation_id=start.get('last_operation'))
        if verified is not None and verified[0] != start['window']['last']:
            end['verified_last'], end['verified_operation'] = verified
        if start.get('session_kind') == 'hygiene':
            end['session_kind'] = 'hygiene'
        with self.lock:
            self.rows.append(end)
            self.current = None
            hygiene = start.get('session_kind') == 'hygiene'
            self._account_end(end, hygiene, len(self.rows) - 1)
            self._confirm_claims()
            end['coverage'] = self.summary()  # with this session's own result counted
            self._append(EXAMINED, end)

    def run(self) -> str:
        """Poll until the runner ends or stops; returns why. An interruption is recorded and raised; so
        is an unexpected exception, recorded as a stop for `error: <type>` as far as the files allow."""
        if self.done:
            self._write_status()
            return self.reason
        try:
            self._look()
            self._write_status()
            while self.poll():
                seconds = self.settings.poll_seconds
                if self.drain_end is not None:
                    seconds = min(seconds, max(0., self.drain_end-self.clock.monotonic()))
                if self.drain_session is None or self.drain_end is not None:
                    self.sleep(seconds)
                else:
                    next_poll = self.clock.monotonic() + seconds
                    while seconds > 0:
                        self.sleep(min(.1, seconds))
                        if self._closing() or (self.directory/DRAIN_REQUEST).exists():
                            break
                        seconds = next_poll - self.clock.monotonic()
        except KeyboardInterrupt:
            if not self.done:
                self._finish('ended', 'interrupted')
            raise
        except Exception as exc:
            if not self.done:
                self.current = None
                try:
                    self._finish('stopped', f'error: {type(exc).__name__}')
                except Exception as failure:  # noqa: BLE001 - the original exception stays primary
                    exc.add_note(f'Recording the stop failed: {type(failure).__name__}')
            raise
        return self.reason
