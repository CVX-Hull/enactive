"""Free checks for the memory screen (#590) on sealed evidence. Read-only: no game or model call.

  python -m tools.memory_screen_checks store REPOSITORY... [--find LABEL=REGEX ...] [--runs RUNS...] [--json]
  python -m tools.memory_screen_checks replay RUNS... --loss LABEL:need=FRAME[,record=ID][,fact=ID] ...
        [--records ROOT] [--knowledge REPOSITORY] [--lags N ...] [--json]
  python -m tools.memory_screen_checks cut RUNS... [--lags N ...] [--turn-tokens N] [model options] [--json]
  python -m tools.memory_screen_checks cut RUN --coverage schedule --schedule FILE [--recorded-deliveries] [model options] [--json]
  python -m tools.memory_screen_checks schedule RUN [--output FILE]

`store` lists every published version of a curator knowledge repository (its facts, articles and the bytes of `facts.jsonl`)
and, for each --find pattern, the facts whose ID or text matches: the version and session that first published
each, the frames it cites and whether a later version changed or dropped it. It uses read-only Git commands
to resolve loose and packed objects and tags.

`replay` places a known loss on the lineage's request sequence: the request that returned the frame at which play
needed the fact, when the player's own record was written, when a briefing at each actor's start would first have
shown it, and when the curator's fact would have reached the actor under sessions at admission boundaries only or
at handoffs too.

`cut` simulates the context design's cut over the recorded request sequences. Every figure it prints except the
`recorded` row is simulated from the model below, not measured. With `--coverage schedule` it replays a run's
recorded covered prefix (`curator-coverage-schedule/2`, by `op_seq`; `/1` for a sealed historical run) over that one run in place of the lag rows; `schedule`
writes that file from the run's `curator-runner/polls.jsonl` and final `status.json`. The mapping is in
docs/contracts/measurement-tools.md, "Runner records and schedule replay".
`--recorded-deliveries` estimates tokens from the delivered text in each actor's host trace.

RUNS are as in `tools.memory_reads`, in lineage order. A lineage request number counts requests over those runs'
actors in order. The context design is docs/design/coverage-gated-context-cut.md.
"""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from collections import deque
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import re
import subprocess
from typing import Sequence

from harness.curator.runner import POLL_SCHEMA, POLLS, STATUS, STATUS_SCHEMA, UNKNOWN
from harness.evaluation.core.host import LARGE_REWRITE_CACHE_TOKENS, HostFacts, frame_source, host_facts
from harness.evaluation.core.metrics import nearest_rank
from harness.evaluation.core.sources import read_carry, read_operations
from harness.historical import CREATING_TOOLS, memory_reads, read_historical_carry, read_historical_host, run_archive_entry
from harness.historical import schedule as historical_schedule
from harness.watch_terminal import actor_id_ordinal
from tools.memory_reads import actor_directories, game_clock, run_dirs

LAGS = (10, 20, 47, 94)
DELIVERY_BYTES_PER_TOKEN = 4  # Simulation approximation: four UTF-8 bytes per text token.
DELIVERY_COUNT_KEYS = ('update_count', 'update_tokens', 'reminder_count', 'reminder_tokens', 'unmatched_deliveries')
BRIEFING_CONFLICT = '--recorded-deliveries requires --briefing-tokens to be zero'


# --- the lineage's requests -------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Actor:
    """One actor's place in the lineage. `first` is the lineage number of its first request."""

    run: str
    name: str
    actor: str
    first: int
    requests: int
    successor: bool
    wall: float | None


@dataclass(frozen=True)
class Run:
    name: str
    facts: HostFacts
    carry: dict[str, frozenset[str]]
    offset: int  # lineage requests before this run
    directories: tuple[str, ...]  # each actor's directory name, in the order of `facts.actors`
    path: Path | None = None
    archived: bool = False  # a sealed historical run, read through `harness/historical/`
    flat_archive: bool = False

    @property
    def legacy_schedule(self) -> bool:
        return self.archived and not self.flat_archive


def read_lineage(runs: Sequence[Path]) -> tuple[list[Run], list[Actor]]:
    lineage, actors, offset = [], [], 0
    for run in runs:
        entry = run_archive_entry(run)
        host, names = {}, {}
        flat_archive = historical_schedule.uses_flat_runner_records(entry)
        for directory in actor_directories(run, entry is not None and not flat_archive):
            actor, events = read_historical_host(directory / 'host.jsonl', directory.name, entry)
            host[actor], names[actor] = events, directory.name
        facts = host_facts(tuple(host), host)
        carry_reader = read_historical_carry if entry is not None and not flat_archive else read_carry
        lineage.append(Run(run.name, facts, carry_reader(run), offset,
            tuple(names[actor] for actor in host), run, entry is not None, flat_archive))
        spans: dict[str, list] = {}
        for request in facts.requests:
            if request.role != 'player':continue
            span = spans.setdefault(request.actor, [request.decision, request.decision, request.wall])
            span[0], span[1] = min(span[0], request.decision), max(span[1], request.decision)
        for position, actor in enumerate(host):
            if actor in spans:
                low, high, wall = spans[actor]
                actors.append(Actor(run.name, names[actor], actor, offset + low, high - low + 1, position > 0, wall))
        offset += max((request.decision for request in facts.requests if request.role == 'player'), default=0)
    return lineage, actors


def place(actors: Sequence[Actor], number: int) -> dict:
    """A lineage request number as run, actor and the actor's own request number."""
    actor = next(a for a in reversed(actors) if a.first <= number)
    return dict(lineage_request=number, run=actor.run, actor=actor.name, request=number - actor.first + 1,
        actor_requests=actor.requests)


def frame_index(lineage: Sequence[Run]) -> dict[str, tuple[int, float | None]]:
    """Each frame's lineage request number (the request whose call returned it) and wall time."""
    found = {}
    for run in lineage:
        for call in run.facts.calls:
            source = frame_source(call)
            if source is not None and call.decision is not None:
                found.setdefault(source, (run.offset + call.decision, call.wall))
    return found


def day(seconds: int | None) -> str | None:
    return None if seconds is None else f'day {seconds // 86400 + 1} {seconds % 86400 // 3600:02d}:{seconds % 3600 // 60:02d}'


# --- the curator's knowledge repository --------------------------------------------------------------------------

class StoreError(ValueError):
    """The repository could not be read as a versioned knowledge store."""


def read_versions(repository: Path) -> list[dict]:
    """Every curator-knowledge/7 snapshot: facts and articles separately, with its byte size."""
    # Keep inherited Git routing/config overrides out, and forbid object replacement and lazy fetching.
    env = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
    env.update(GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_SYSTEM='/dev/null',
               GIT_NO_REPLACE_OBJECTS='1', GIT_NO_LAZY_FETCH='1')
    git_dir = repository / '.git'

    def read_git(*arguments: str) -> bytes:
        try:
            result = subprocess.run(['git', '--no-optional-locks', f'--git-dir={git_dir}', *arguments],
                                    env=env, capture_output=True, check=True)
        except subprocess.CalledProcessError as error:
            detail = error.stderr.decode('utf-8', 'replace').strip()
            raise StoreError(f'{repository}: git {" ".join(arguments)} failed: {detail}') from error
        except OSError as error:
            raise StoreError(f'{repository}: could not run git: {error}') from error
        if arguments[0] == 'for-each-ref' and result.stderr:
            # Git can warn about broken refs and still exit successfully.
            raise StoreError(f'{repository}: {result.stderr.decode("utf-8", "replace").strip()}')
        return result.stdout

    refs = read_git('for-each-ref', '--format=%(refname:strip=2) %(objectname) %(objecttype)', 'refs/tags/v*')
    tags = [line.split() for line in refs.decode('utf-8', 'replace').splitlines()]
    tags = sorted((tag for tag in tags if re.fullmatch(r'v[0-9]+', tag[0])), key=lambda tag: int(tag[0][1:]))
    if not tags:
        raise StoreError(f'{repository}: no version tags')
    versions = []
    for tag, commit, kind in tags:
        if kind != 'commit':
            raise StoreError(f'{repository}: {tag} is a {kind}, not a commit')
        body = read_git('cat-file', 'commit', commit)
        message = f'{repository} {tag}: unsupported knowledge schema: expected curator-knowledge/7; start a new repository'
        try:
            metadata = json.loads(read_git('cat-file', 'blob', f'{commit}:knowledge.json'))
        except (ValueError, RecursionError) as error:
            raise StoreError(message) from error
        if not isinstance(metadata, dict) or metadata.get('schema') != 'curator-knowledge/7':
            raise StoreError(message)
        data = read_git('cat-file', 'blob', f'{commit}:facts.jsonl')
        try:
            records = [json.loads(line) for line in data.decode('utf-8').split('\n') if line.strip()]
            message_lines = body.partition(b'\n\n')[2].decode('utf-8').splitlines()
        except (ValueError, RecursionError) as error:
            raise StoreError(f'{repository} {tag}: unreadable snapshot: {error}') from error
        for record in records:
            if not isinstance(record, dict) or record.get('schema') != 'curator-fact/8':
                raise StoreError(f'{repository} {tag}: unsupported record schema; expected curator-fact/8')
            if record.get('record') not in ('fact', 'article'):
                raise StoreError(f'{repository} {tag}: unsupported record kind; expected fact or article')
        session = next((line.removeprefix('session: ') for line in message_lines if line.startswith('session: ')), None)
        versions.append(dict(version=tag, commit=commit, session=session, bytes=len(data),
                             facts=[r for r in records if r['record'] == 'fact'],
                             articles=[r for r in records if r['record'] == 'article']))
    return versions


def session_runs(repository: Path) -> dict[str, list[str]]:
    """The trace sessions each curator session was given, from the session manifests beside the repository."""
    found = {}
    for path in sorted((repository.parent / f'{repository.name}.state' / 'sessions').glob('*/manifest.json')):
        manifest = json.loads(path.read_text())
        found[path.parent.name] = list(manifest.get('inputs', {}).get('trace_sessions') or ())
    return found


def fact_history(versions: Sequence[dict], identity: str) -> dict | None:
    """Where a fact first appears and what later versions did to it."""
    first, changed, dropped, last = None, [], None, None
    for version in versions:
        fact = next((f for f in version['facts'] if f.get('id') == identity), None)
        if fact is None:
            if first is not None and dropped is None:
                dropped = version['version']
            continue
        if first is None:
            first = dict(fact, version=version['version'])
        elif fact != last:
            changed.append(version['version'])
        last = fact
    return None if first is None else dict(id=identity, version=first['version'], session=first.get('session'),
        statement_kind=first.get('statement_kind'), text=first.get('text'), scope=first.get('scope'),
        tags=first.get('tags'),
        citations=first.get('citations') or [],
        changed_in=changed, dropped_in=dropped, latest_text=last.get('text'))


def store_report(repositories: Sequence[Path], finds: Sequence[str], runs: Sequence[Path]) -> list[dict]:
    lineage, actors = read_lineage(runs) if runs else ([], [])
    frames = frame_index(lineage)
    reports = []
    for repository in repositories:
        versions, sessions = read_versions(repository), session_runs(repository)
        rows, previous = [], {}
        for version in versions:
            facts = {fact['id']: fact for fact in version['facts']}
            session = version['session']
            rows.append(dict(version=version['version'], session=session, covers=sessions.get(session, []),
                facts=len(facts), articles=len(version['articles']),
                current_facts=sum('superseded_by' not in f and 'retired' not in f for f in facts.values()),
                current_articles=sum('superseded_by' not in a and 'retired' not in a for a in version['articles']),
                bytes=version['bytes'], added=sum(i not in previous for i in facts),
                changed=sorted(i for i in facts if i in previous and facts[i] != previous[i]),
                dropped=sorted(i for i in previous if i not in facts)))
            previous = facts
        found = {}
        for find in finds:
            label, _, pattern = find.partition('=')
            match = re.compile(pattern, re.IGNORECASE)
            ids = dict.fromkeys(fact['id'] for version in versions for fact in version['facts']
                if match.search(f"{fact['id']} {fact.get('text', '')}"))
            found[label] = []
            for identity in ids:
                history = fact_history(versions, identity)
                history['cited'] = [dict(frame=frame, **place(actors, frames[frame][0])) for frame in history['citations']
                    if frame in frames]
                found[label].append(history)
        reports.append(dict(repository=str(repository), versions=rows, found=found))
    return reports


# --- replay of a loss against the design's delivery ---------------------------------------------------------------
def replay(runs: Sequence[Path], losses: Sequence[str], records: Path | None, knowledge: Path | None,
           lags: Sequence[int]) -> list[dict]:
    lineage, actors = read_lineage(runs)
    frames, clock = frame_index(lineage), game_clock(records)
    versions = read_versions(knowledge) if knowledge else []
    sessions = session_runs(knowledge) if knowledge else {}
    written: dict[str, tuple[int, float | None]] = {}  # record ID -> lineage request and wall of its append
    held: dict[tuple[str, str], list[tuple[int, str, str]]] = {}  # (run, actor) -> (lineage request, record ID, how)
    for run in lineage:
        order = list(run.facts.actors)
        start = {a.actor: a for a in actors if a.run == run.name}
        for giver, taker in zip(order, order[1:]):
            if taker in start:
                held.setdefault((run.name, taker), []).extend((start[taker].first, identity, 'handoff')
                    for identity in run.carry.get(giver, ()))
        for call in run.facts.calls:
            value = call.result if isinstance(call.result, dict) else {}
            if call.tool == 'player_memory_append' and call.finished and not call.error and isinstance(value.get('id'), str) \
                    and call.decision is not None:
                written.setdefault(value['id'], (run.offset + call.decision, call.wall))
        for read in memory_reads(run.facts, run.carry):
            if read.call.decision is not None:
                held.setdefault((run.name, read.call.actor), []).extend((run.offset + read.call.decision, record['id'],
                    'read') for record in read.records)

    def moment(number: int, wall: float | None) -> dict:
        return dict(place(actors, number), game_time=day(clock(wall)))

    def start_of(actor: Actor) -> dict:
        return moment(actor.first, actor.wall)

    rows = []
    for loss in losses:
        label, _, rest = loss.partition(':')
        spec = dict(part.split('=', 1) for part in rest.split(','))
        if spec['need'] not in frames:
            raise ValueError(f'{label}: frame {spec["need"]} is not returned by any call of the selected runs')
        need_number, need_wall = frames[spec['need']]
        needing = next(a for a in reversed(actors) if a.first <= need_number)
        row = dict(label=label, need=moment(need_number, need_wall), needing_actor_start=start_of(needing))
        if 'record' in spec:
            identity = next((i for i in written if i.startswith(spec['record'])), None)
            if identity is None:
                raise ValueError(f'{label}: no append of a record starting {spec["record"]} in the selected runs')
            number, wall = written[identity]
            after = [a for a in actors if a.first > number]
            got = sorted((n, how) for moments in held.values() for n, i, how in moments
                if i == identity and n >= needing.first)  # the needing actor or any actor after it
            row['record'] = dict(id=identity[:6], written=moment(number, wall),
                first_briefing=start_of(after[0]) if after else None,
                briefing_to_needing_actor=start_of(needing) if needing.first > number else None,
                requests_before_need=need_number - needing.first if needing.first > number else None,
                recorded=dict(place(actors, got[0][0]), how=got[0][1]) if got else None)
        if 'fact' in spec:
            history = fact_history(versions, spec['fact'])
            if history is None:
                raise ValueError(f'{label}: fact {spec["fact"]} is in no version of {knowledge}')
            covered = sessions.get(history['session'], [])
            cited = sorted(frames[frame] for frame in history['citations'] if frame in frames)
            entry = dict(id=history['id'], text=history['text'], version=history['version'], session=history['session'], covers=covered,
                estimate='publication timing only',
                first_cited=moment(*cited[0]) if cited else None)
            order = [run.name for run in lineage]
            last = max((order.index(name) for name in covered if name in order), default=None)
            later = [] if last is None else [a for a in actors if order.index(a.run) > last]
            entry['at_admission_boundaries'] = start_of(later[0]) if later else None
            entry['boundary_before_need'] = bool(later) and later[0].first <= need_number
            if cited:  # a session at the handoff reads the citing actor's trace; the successor gets the difference
                citing = next(a for a in reversed(actors) if a.first <= cited[0][0])
                following = [a for a in actors if a.first > citing.first]
                entry['with_handoff_sessions'] = []
                for lag in lags:
                    if not following:
                        break
                    successor = following[0]
                    waits = successor.run != citing.run  # an admission boundary: the next admission waits
                    number = successor.first if waits else min(successor.first + lag, successor.first + successor.requests - 1)
                    entry['with_handoff_sessions'].append(dict(lag=lag, **place(actors, number), before_need=number <= need_number))
            row['fact'] = entry
        rows.append(row)
    return rows


# --- simulation of the cut ------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class CutModel:
    """The simulated window. Tokens; the defaults are the context design's fitted figures.

    A turn (a tool call with its short result) costs `turn_tokens` when it carries one image: `image_tokens` for the
    image and the rest for text. A request's prompt is the fixed head, the briefing and the turns still in the
    window. The high and low marks count tokens above the briefing. An image the host drops outside a cut leaves
    `marker_tokens` in its turn. A request that extends the one
    before it writes only the new turn to the cache; a request that cuts or drops images writes everything after
    `cached_head_tokens`. `coverage` says which turns a snapshot covers at lag L when the actor has made t turns:
    `steady` covers the first t - L; `sessions` runs one curator session after another, each L turns long and
    covering what existed when it started, so the first L * (t // L - 1); `schedule` takes the covered turns at each
    request from a recorded schedule (`schedule_coverage`) and has no lag."""

    head_tokens: int = 4500
    cached_head_tokens: int = 3900
    briefing_tokens: int = 0
    turn_tokens: int = 950
    image_tokens: int = 758
    marker_tokens: int = 100
    high_mark: int = 60000
    low_mark: int = 20000
    image_peak: int = 39
    image_block: int = 20
    min_free: int = 1
    coverage: str = 'steady'


def covered_turns(turns: int, lag: int, coverage: str) -> int:
    return max(0, turns - lag if coverage == 'steady' else lag * (turns // lag - 1))


def delivery_tokens_from_bytes(n: int) -> int:
    return math.ceil(n / DELIVERY_BYTES_PER_TOKEN)


def simulate(images: Sequence[int], model: CutModel, lag: int | None,
             covered: Sequence[int] | None = None, *, briefing_tokens: int | None = None,
             delivery_tokens: Sequence[int] | None = None) -> list[dict]:
    """One actor's requests under the model. `images[i]` is the images the conversation held at request i + 1, kept
    or omitted, so turn i carries `images[i] - images[i - 1]`. Each turn also carries the tokens of deliveries first
    sent with it. `lag` None disables the cut unless `covered` gives the number of turns covered at each request.
    Each row has the prompt tokens, the tokens written to the cache, `freed` (None when no cut was due, 0 when one
    was held back, else the turns removed) and whether an image block was dropped."""
    if delivery_tokens is not None and len(delivery_tokens) != len(images):
        raise ValueError('delivery_tokens must have one entry per request')
    briefing = model.briefing_tokens if briefing_tokens is None else briefing_tokens
    text = model.turn_tokens - model.image_tokens
    window: deque[list] = deque()  # [turn number, images, images dropped, delivery tokens]
    tokens, held, rows = model.head_tokens + briefing, 0, []

    def cost(turn: list) -> int:
        return text + turn[1] * (model.marker_tokens if turn[2] else model.image_tokens) + turn[3]

    for index in range(len(images)):
        added = delivery_tokens[index] if delivery_tokens is not None else 0
        if index:
            turn = [index, max(0, images[index] - images[index - 1]), False, added]
            window.append(turn)
            added = cost(turn)
            held += turn[1]
        tokens += added
        freed = None
        if (lag is not None or covered is not None) and (tokens - briefing > model.high_mark or held > model.image_peak):
            limit = covered[index] if covered is not None else covered_turns(index, lag, model.coverage)
            plan, after = 0, tokens
            for turn in window:
                if after - briefing <= model.low_mark or turn[0] > limit:
                    break
                after -= cost(turn)
                plan += 1
            freed = plan if plan >= model.min_free else 0
            for _ in range(freed):
                turn = window.popleft()
                tokens -= cost(turn)
                held -= 0 if turn[2] else turn[1]
        dropped = held > model.image_peak
        if dropped:
            block = model.image_block
            for turn in window:
                if block <= 0:
                    break
                if turn[1] and not turn[2]:
                    turn[2] = True
                    block -= turn[1]
                    held -= turn[1]
                    tokens -= turn[1] * (model.image_tokens - model.marker_tokens)
        rewrite = bool(freed) or dropped
        rows.append(dict(prompt=tokens, freed=freed, image_drop=dropped, rewrite=rewrite,
            write=tokens - model.cached_head_tokens if rewrite else tokens if index == 0 else added))
    return rows


def summarise(label: str, actors: Sequence[Sequence[dict]], recorded_write: float) -> dict:
    """One table row over every actor's requests. A cut is held back when it was due and freed nothing;
    `cuts_held_back` counts each unbroken run of such requests once and `requests_held_back` counts the requests.
    `rewritten` is the part of `cache_write` written by requests that rewrote the conversation."""
    rows = [row for actor in actors for row in actor]
    prompts = [row['prompt'] for row in rows]
    write = sum(row['write'] for row in rows)
    return dict(row=label, requests=len(rows), prompt_p50=nearest_rank(prompts, 0.5), prompt_p95=nearest_rank(prompts, 0.95),
        prompt_max=max(prompts, default=None), cuts=sum(bool(row['freed']) for row in rows),
        cuts_under_ten_turns=sum(bool(row['freed']) and row['freed'] < 10 for row in rows),
        cuts_held_back=sum(row['freed'] == 0 and (not at or actor[at - 1]['freed'] != 0)
            for actor in actors for at, row in enumerate(actor)),
        requests_held_back=sum(row['freed'] == 0 for row in rows), image_drops=sum(row['image_drop'] for row in rows),
        cache_write=round(write), rewritten=round(sum(row['write'] for row in rows if row['rewrite'])),
        cache_write_of_recorded=round(write / recorded_write, 3) if recorded_write else None,
        under_40000=round(sum(p < 40000 for p in prompts) / len(prompts), 3) if prompts else None,
        under_60000=round(sum(p < 60000 for p in prompts) / len(prompts), 3) if prompts else None)


# --- a recorded coverage schedule -----------------------------------------------------------------------------------

#: A current run's schedule places each change by the store's `op_seq`; a sealed historical run's schedule
#: (`curator-coverage-schedule/1`, read through `harness/historical/schedule.py`) places it by actor and step. A
#: schedule of one kind is never replayed over a run of the other.
SCHEDULE_SCHEMA = 'curator-coverage-schedule/2'
HISTORICAL_SCHEDULE_SCHEMA = historical_schedule.SCHEDULE_SCHEMA
ScheduleError = historical_schedule.ScheduleError


def _finite(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def check_schedule(value: object, actors: Sequence[str], *, archived: bool = False) -> list[dict]:
    """A schedule's changes, refused with the change named when a field is missing or of the wrong type, when a time
    decreases, when a prefix moves backwards without a restore or names an actor not in `actors` (the run's actor
    directories in admission order). A `curator-coverage-schedule/2` change is `{wall, end, restore}` with `end` null
    or `{actor_id, op_seq, operation}`; its `op_seq` is at least one and, without a restore, never decreases.
    Nothing is repaired or reordered. A schedule whose kind differs from the run's (`archived`) is refused."""
    found = value.get('schema') if isinstance(value, dict) else None
    if found == HISTORICAL_SCHEDULE_SCHEMA:
        if not archived:
            raise ScheduleError(f'{found} is the sealed historical schedule; a current run takes {SCHEDULE_SCHEMA}')
        return historical_schedule.check_schedule(value, actors)
    if found != SCHEDULE_SCHEMA:
        raise ScheduleError(f'unsupported coverage schedule schema; expected {SCHEDULE_SCHEMA}')
    if archived:
        raise ScheduleError(f'{found} is the current schedule; a sealed historical run takes {HISTORICAL_SCHEDULE_SCHEMA}')
    changes = value.get('changes')
    if not isinstance(changes, list):
        raise ScheduleError('the schedule has no list of changes')
    before = None
    for number, change in enumerate(changes, 1):
        name = f'change {number}'
        if not isinstance(change, dict):
            raise ScheduleError(f'{name} is not an object')
        wall, end = change.get('wall'), change.get('end')
        if not _finite(wall):
            raise ScheduleError(f'{name}: wall is missing or not a number')
        if type(change.get('restore')) is not bool:
            raise ScheduleError(f'{name}: restore is missing or not true or false')
        if 'end' not in change or end is not None and not (isinstance(end, dict) and type(end.get('actor_id')) is str
                and type(end.get('op_seq')) is int and type(end.get('operation')) is str):
            raise ScheduleError(f'{name}: end is missing or not null or an actor_id, an op_seq and an operation')
        if end is not None and end['op_seq'] < 1:
            raise ScheduleError(f'{name}: op_seq {end["op_seq"]} is below one')
        if end is not None and end['actor_id'] not in actors:
            raise ScheduleError(f'{name}: actor {end["actor_id"]} is not an actor of the run')
        position = 0 if end is None else end['op_seq']
        if before is not None and wall < before[0]:
            raise ScheduleError(f'{name}: its time is earlier than the change before it')
        if before is not None and position < before[1] and not change['restore']:
            raise ScheduleError(f'{name}: the covered prefix moves backwards without a restore')
        before = (wall, position)
    return changes


def schedule_from_runner(run: Path) -> dict:
    """The run's recorded covered prefix as a schedule. A sealed historical poll goes through
    `harness/historical/schedule.py`. A current run's schedule has one change for each row of
    `curator-runner/polls.jsonl` (`curator-runner-poll/4`), then the final `status.json`
    (`curator-runner-status/3`), whose `covered_prefix` differs from the row before, timed by the poll's `ended_wall`
    and the status file's `updated_wall`. A change whose row shows a restore the row before did not show takes
    coverage away from the moment of that restore (`covered_prefix.restore.wall`). A last line a killed runner left
    half written is not read. Reads only."""
    archive = run_archive_entry(run)
    if archive is not None and not historical_schedule.uses_flat_runner_records(archive):
        return historical_schedule.schedule_from_runner(run)
    directory = run / 'curator-runner'
    data = (directory / POLLS).read_text()
    rows = []
    for number, line in enumerate(data[:data.rfind('\n') + 1].splitlines(), 1):
        try:
            row = json.loads(line)
        except ValueError:
            raise ScheduleError(f'{POLLS} row {number}: unreadable') from None
        if archive is not None:
            try:
                row = historical_schedule.read_flat_poll(archive, row)
            except ScheduleError as error:
                raise ScheduleError(f'{POLLS} row {number}: {error}') from None
        rows.append((f'{POLLS} row {number}', row, row['schema'] if archive is not None else POLL_SCHEMA, 'ended_wall'))
    try:
        rows.append((STATUS, json.loads((directory / STATUS).read_text()), STATUS_SCHEMA, 'updated_wall'))
    except ValueError:
        raise ScheduleError(f'{STATUS}: unreadable') from None
    changes, before = [], None  # before: the restore the previous row showed
    for name, row, schema, time in rows:
        if not isinstance(row, dict) or row.get('schema') != schema:
            raise ScheduleError(f'{name}: unsupported schema; expected {schema}')
        try:
            prefix = row['covered_prefix']
            end, restore, wall = prefix['end'], prefix['restore'], row[time]
            change = dict(wall=wall, end=None if end is None else {key: end[key] for key in ('actor_id', 'op_seq', 'operation')},
                          restore=restore is not None)
            restored = None if restore is None else restore['wall']
        except (KeyError, TypeError):
            raise ScheduleError(f'{name}: no {time} and covered prefix') from None
        if not _finite(wall):
            raise ScheduleError(f'{name}: {time} is not a number')
        if not changes or (change['end'], change['restore']) != (changes[-1]['end'], changes[-1]['restore']):
            if restore is not None and restore != before:
                if not _finite(restored):
                    raise ScheduleError(f'{name}: the restore has no wall')
                change['wall'] = max(changes[-1]['wall'] if changes else restored, min(wall, restored))
            changes.append(change)
        before = restore
    schedule = dict(schema=SCHEDULE_SCHEMA, changes=changes)
    check_schedule(schedule, [p.name for p in actor_directories(run, False)])
    return schedule



def coverage_wait_diagnosis(polls: Sequence[dict], actor: str, start_wall: float | None = None,
                            end_wall: float | None = None) -> str | None:
    """Classify an observed interval from scoped opportunities and coverage milestones."""
    decisions, evaluated = [], False
    for poll in polls:
        decision = poll.get('decision')
        if not isinstance(decision, dict):
            continue
        if decision.get('disposition') not in ('unevaluated', None):
            evaluated = True
        if decision.get('leading_actor') == actor and decision.get('disposition') not in ('unevaluated', 'blocked', None):
            decisions.append(decision)
    for poll in polls:
        delivery = poll.get('coverage_delivery')
        if (isinstance(delivery, dict) and delivery.get('actor_id') == actor
                and _finite(delivery.get('confirmed_wall')) and delivery.get('restore_wall') is None
                and (start_wall is None or not _finite(delivery.get('host_adopted_wall'))
                     or delivery['host_adopted_wall'] > start_wall)
                and (end_wall is None or delivery['confirmed_wall'] <= end_wall)
                and (not _finite(delivery.get('host_adopted_wall'))
                     or delivery['host_adopted_wall'] > poll.get('ended_wall', 0))):
            return 'delivery-lag'
    if not evaluated:
        return None
    if any(decision['disposition'] in ('regular', 'ended_tail') for decision in decisions):
        return 'slow-completion'
    return 'no-opportunity'

def turn_starts(run: Run) -> dict[str, list[tuple[int, float | None]]]:
    """Each actor's player requests in turn order, by actor ID: the decision and the start wall of its first attempt
    that has one, since a retry sends the same context again."""
    found: dict[str, dict[int, float | None]] = {}
    for request in run.facts.requests:  # the first attempt with a start time
        if request.decision is not None and found.setdefault(request.actor, {}).get(request.decision) is None:
            found[request.actor][request.decision] = request.wall
    return {actor: sorted(walls.items()) for actor, walls in found.items()}


def schedule_coverage(run: Run, changes: Sequence[dict], requests: dict[str, Sequence[tuple[int, float | None]]]
                      ) -> tuple[dict[str, list[int]], int]:
    """The turns covered at each request when checked `changes` are replayed over `run`, by actor ID, and the number
    of changes left out. `requests` is each actor's (decision, start wall) in turn order, a retried request timed by
    its first attempt. A prefix's operation is found in the result of a call that creates an operation
    (`CREATING_TOOLS`) and is not an error in its actor's host log; it covers that call's turn only when it is the last operation that
    request created, and every turn of an earlier actor. A change no such result places, or whose operation is
    `unknown`, is left out and the change before it stays in force, except that a restore left out covers nothing. For
    a current run a prefix's operation is the one the session store numbers `op_seq` for that actor; one the store
    does not hold, or holds for another actor, is left out in the same way. A
    request takes the latest change timed strictly before its start, or a restore timed at or before it; with no
    start time it takes the coverage of the request before it. A change without a restore whose placed turns are
    below those of the change placed before it is refused."""
    created, last = {}, {}
    numbered = {} if run.legacy_schedule else {operation.seq: operation for operation in read_operations(run.path)[1]}
    for call in run.facts.calls:
        if call.tool in CREATING_TOOLS and not call.error and call.operation_id is not None and call.decision is not None:
            created.setdefault((call.actor, call.operation_id), call.decision)
            last[(call.actor, call.decision)] = call.operation_id
    turns = {actor: {decision: turn for turn, (decision, _) in enumerate(rows, 1)} for actor, rows in requests.items()}
    placed, left_out = [], 0  # (wall, restore, (position of the prefix's actor, its covered turns))
    for number, change in enumerate(changes, 1):
        end, reach = change['end'], (-1, 0)
        if end is not None:
            position = run.directories.index(end['actor'] if run.legacy_schedule else end['actor_id'])
            actor = run.facts.actors[position]
            operation = end['operation']
            if not run.legacy_schedule:
                held = numbered.get(end['op_seq'])
                operation = (None if held is None or held.actor != actor
                             or end['operation'] not in (UNKNOWN, held.operation_id) else held.operation_id)
            decision = created.get((actor, operation))
            if end['operation'] == UNKNOWN or operation is None or decision not in turns.get(actor, {}):
                left_out += 1
                if not change['restore']:
                    continue
            else:
                reach = (position, turns[actor][decision] - (last[(actor, decision)] != operation))
        if placed and not change['restore'] and reach < placed[-1][2]:
            raise ScheduleError(f'change {number}: its operation is placed before the change before it, without a restore')
        placed.append((change['wall'], change['restore'], reach))
    walls = [wall for wall, _, _ in placed]
    covered = {}
    for actor, rows in requests.items():
        position, limits = run.facts.actors.index(actor), []
        for _, wall in rows:
            if wall is None:
                limits.append(limits[-1] if limits else 0)
                continue
            at = bisect_left(walls, wall) - 1  # the last change strictly before, or a restore at the same time after it
            at = max([at, *(index for index in range(at + 1, bisect_right(walls, wall)) if placed[index][1])])
            reach, count = placed[at][2] if at >= 0 else (-1, 0)
            limits.append(len(rows) if position < reach else count if position == reach else 0)
        covered[actor] = limits
    return covered, left_out


def recorded_deliveries_for_run(run: Run) -> dict[str, tuple[int, list[int], dict]]:
    """By trace actor ID, return starting briefing tokens, extra tokens per logical player request, and delivery
    counts. The update and reminder totals describe deliveries placed in the simulation."""
    indices = {actor: {decision: index for index, (decision, _) in enumerate(requests)}
        for actor, requests in turn_starts(run).items()}
    receiving = {(request.actor, key): indices[request.actor][request.decision]
        for request in run.facts.requests if request.role == 'player' for key in (request.key, request.logical)}
    deliveries = {actor: (0, [0] * len(indices.get(actor, ())), dict.fromkeys(DELIVERY_COUNT_KEYS, 0))
        for actor in run.facts.actors}
    seen_briefing: set[str] = set()
    for delivery in run.facts.deliveries:
        briefing, extras, counts = deliveries[delivery.actor]
        tokens = delivery_tokens_from_bytes(delivery.text_bytes)
        if delivery.kind == 'briefing':
            # Only the actor's initial starting briefing sets its baseline; later cut briefings replace it.
            if delivery.actor not in seen_briefing:
                seen_briefing.add(delivery.actor)
                deliveries[delivery.actor] = (tokens, extras, counts)
            continue
        index = receiving.get((delivery.actor, delivery.request_id))
        if index is None:
            counts['unmatched_deliveries'] += 1
            continue
        extras[index] += tokens
        counts[f'{delivery.kind}_count'] += 1
        counts[f'{delivery.kind}_tokens'] += tokens
    return deliveries


def cut_report(runs: Sequence[Path], model: CutModel, lags: Sequence[int], schedule: object = None, *,
               recorded_deliveries: bool = False) -> dict:
    """The cut's table. With `coverage` `schedule`, an operation-sequence (`/2`) or historical
    actor-step (`/1`) schedule is replayed over one run and takes the place of the lag rows."""
    if recorded_deliveries and model.briefing_tokens != 0:
        raise ScheduleError(BRIEFING_CONFLICT)
    if (model.coverage == 'schedule') != (schedule is not None):
        raise ScheduleError('a schedule is given with --coverage schedule and only with it')
    if schedule is not None and len(runs) != 1:
        raise ScheduleError(f'a schedule is replayed over exactly one run; {len(runs)} were given')
    lineage, actors = read_lineage(runs)
    changes = None if schedule is None else check_schedule(schedule, lineage[0].directories, archived=lineage[0].legacy_schedule)
    sequences, recorded = [], []
    briefings = {}
    diagnoses = {}
    delivery_totals = dict.fromkeys(DELIVERY_COUNT_KEYS, 0)
    for path, run in zip(runs, lineage):
        if not run.archived:
            try:
                raw = (path / 'curator-runner' / POLLS).read_bytes()
                polls = [json.loads(line) for line in raw.split(b'\n')[:-1]]
            except (OSError, ValueError, RecursionError):
                polls = []
            polls = [row for row in polls if isinstance(row, dict) and row.get('schema') == POLL_SCHEMA]
            for actor in run.facts.actors:
                if (diagnosis := coverage_wait_diagnosis(polls, actor)) is not None:
                    diagnoses[f'{path.name}/{actor}'] = diagnosis
        deliveries = {}
        if recorded_deliveries:
            deliveries = recorded_deliveries_for_run(run)
            for actor, directory in zip(run.facts.actors, run.directories):
                briefing, _, counts = deliveries[actor]
                briefings[directory if len(runs) == 1 else str(path / directory)] = briefing
                for key, value in counts.items():
                    delivery_totals[key] += value
        by_actor: dict[str, dict[int, dict]] = {}
        for request in run.facts.requests:  # a retried player request keeps its last attempt
            if request.role != 'player':continue
            images = run.facts.images.get((request.actor, request.key))
            omitted = run.facts.omitted.get((request.actor, request.key), 0)
            row = by_actor.setdefault(request.actor, {}).setdefault(request.decision, dict(images=0, omitted=0))
            row.update(images=row['images'] if images is None else images, omitted=omitted)
            if request.usage_available:
                row.update(prompt=(request.input_tokens or 0) + (request.cache_read_tokens or 0)
                    + int(request.cache_write_tokens or 0), write=int(request.cache_write_tokens or 0))
        for name, requests in by_actor.items():
            ordered = [requests[key] for key in sorted(requests)]
            briefing, extras, _ = deliveries.get(name, (None, None, None))
            sequences.append((name, [row['images'] for row in ordered], briefing, extras))
            was, actor = 0, []
            for row in ordered:
                if 'prompt' in row:  # a response without usage has no recorded prompt; its turn is still simulated
                    actor.append(dict(prompt=row['prompt'], write=row['write'], freed=None, image_drop=row['omitted'] > was,
                        rewrite=row['write'] > LARGE_REWRITE_CACHE_TOKENS))
                was = row['omitted']
            recorded.append(actor)
    total = sum(row['write'] for actor in recorded for row in actor)
    table = [summarise('recorded', recorded, total)]
    for label, lag in [('no cut', None), *((f'lag {lag}', lag) for lag in (lags if changes is None else ()))]:
        table.append(summarise(label, [simulate(images, model, lag, briefing_tokens=briefing, delivery_tokens=extras)
            for _, images, briefing, extras in sequences], total))
    report = dict(runs=len(lineage), actors=len(actors), model=asdict(model), rows=table)
    if changes is not None:
        covered, left_out = schedule_coverage(lineage[0], changes, turn_starts(lineage[0]))
        table.append(summarise('schedule', [simulate(images, model, None, covered[name], briefing_tokens=briefing,
            delivery_tokens=extras) for name, images, briefing, extras in sequences], total))
        report['schedule'] = dict(read=len(changes), applied=len(changes) - left_out, left_out=left_out)
    if diagnoses:
        report['coverage_diagnosis_by_actor'] = diagnoses
    if recorded_deliveries:
        report['deliveries'] = dict(bytes_per_token=DELIVERY_BYTES_PER_TOKEN, briefing_tokens_by_actor=briefings,
            **delivery_totals)
    return report


# --- rendering ------------------------------------------------------------------------------------------------------

def _where(value: dict | None) -> str:
    if value is None:
        return 'never'
    text = f"{value['run']}/{value['actor']} request {value['request']} of {value['actor_requests']} (lineage request " \
        f"{value['lineage_request']})"
    return text + (f", game {value['game_time']}" if value.get('game_time') else '')


def render_store(reports: Sequence[dict]) -> str:
    lines = []
    for report in reports:
        lines.append(f"== {report['repository']}")
        for row in report['versions']:
            lines.append(f"{row['version']} session {row['session']} covers {','.join(row['covers']) or '-'}: {row['facts']} "
                f"facts ({row['current_facts']} current), {row['articles']} articles ({row['current_articles']} current), "
                f"{row['bytes']} bytes; added {row['added']}, changed {row['changed'] or 'none'}, dropped "
                f"{row['dropped'] or 'none'}")
        for label, found in report['found'].items():
            lines.append(f"find {label}: {len(found)} facts")
            for fact in found:
                cited = '; '.join(f"{c['frame']} = {_where(c)}" for c in fact['cited']) or ', '.join(fact['citations'])
                lines.append(f"  {fact['id']} ({fact['statement_kind']}) first in {fact['version']} by {fact['session']}; changed in "
                    f"{fact['changed_in'] or 'none'}; dropped in {fact['dropped_in'] or 'none'}; cites {cited}\n"
                    f"    {fact['text']}")
    return '\n'.join(lines)


def render_replay(rows: Sequence[dict]) -> str:
    lines = []
    for row in rows:
        lines.append(f"== {row['label']}\n  needed at {_where(row['need'])}\n  that actor started at "
            f"{_where(row['needing_actor_start'])}")
        if 'record' in row:
            record = row['record']
            lines.append(f"  player record {record['id']} written at {_where(record['written'])}\n"
                f"    first briefing that would hold it: {_where(record['first_briefing'])}\n"
                f"    briefing to the actor that needed it: {_where(record['briefing_to_needing_actor'])}, "
                f"{record['requests_before_need']} requests before the need\n"
                f"    recorded: from that actor on, first held at {_where(record['recorded'])}"
                f"{' by ' + record['recorded']['how'] if record['recorded'] else ''}")
        if 'fact' in row:
            fact = row['fact']
            lines.append(f"  curator fact {fact['id']} ({fact['estimate']}) first in {fact['version']} by {fact['session']} (covers "
                f"{','.join(fact['covers']) or '-'}); first cited frame returned at {_where(fact['first_cited'])}\n"
                f"    sessions at admission boundaries only: briefing at {_where(fact['at_admission_boundaries'])}; "
                f"before the need: {fact['boundary_before_need']}")
            for entry in fact.get('with_handoff_sessions', ()):
                lines.append(f"    sessions at handoffs too, lag {entry['lag']}: difference at {_where(entry)}; before the "
                    f"need: {entry['before_need']}")
    return '\n'.join(lines)


def render_cut(report: dict) -> str:
    keys = ('row', 'requests', 'prompt_p50', 'prompt_p95', 'prompt_max', 'cuts', 'cuts_under_ten_turns', 'cuts_held_back',
        'requests_held_back', 'image_drops', 'cache_write', 'rewritten', 'cache_write_of_recorded', 'under_40000',
        'under_60000')
    lines = [f"{report['runs']} runs, {report['actors']} actors; model {json.dumps(report['model'])}",
        'simulated rows are from the model, not measured; `recorded` is from the traces', ' | '.join(keys)]
    lines.extend(' | '.join(str(row[key]) for key in keys) for row in report['rows'])
    if 'schedule' in report:
        count = report['schedule']
        lines.append(f"schedule: {count['read']} changes read, {count['applied']} applied, {count['left_out']} left out "
            'because no tool result places them')
    for actor, diagnosis in report.get('coverage_diagnosis_by_actor', {}).items():
        lines.append(f"coverage diagnosis for {actor} | {diagnosis}")
    if 'deliveries' in report:
        deliveries = report['deliveries']
        briefings = ', '.join(f'{actor} = {tokens}' for actor, tokens in deliveries['briefing_tokens_by_actor'].items())
        lines.append(f"recorded deliveries ({deliveries['bytes_per_token']} bytes per token) | "
            f"updates {deliveries['update_count']} ({deliveries['update_tokens']} tokens) | "
            f"reminders {deliveries['reminder_count']} ({deliveries['reminder_tokens']} tokens) | "
            f"{deliveries['unmatched_deliveries']} without a matching player request")
        if briefings:
            lines.append(f"briefing tokens by actor: {briefings}")
    return '\n'.join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    store = commands.add_parser('store', help='versions of a curator knowledge repository and the facts that match')
    store.add_argument('repositories', nargs='+', type=Path)
    store.add_argument('--find', action='append', default=[], metavar='LABEL=REGEX')
    store.add_argument('--runs', nargs='+', type=Path, default=[], help='run directories, to place cited frames')
    again = commands.add_parser('replay', help='a known loss against the briefing and the snapshot differences')
    again.add_argument('runs', nargs='+', type=Path)
    again.add_argument('--loss', action='append', required=True, metavar='LABEL:need=FRAME[,record=ID][,fact=ID]')
    again.add_argument('--records', type=Path, help='evaluation records root, for game time')
    again.add_argument('--knowledge', type=Path, help='the curator knowledge repository that holds each fact=ID')
    again.add_argument('--lags', nargs='+', type=int, default=list(LAGS))
    cut = commands.add_parser('cut', help='simulate the cut over the recorded request sequences')
    cut.add_argument('runs', nargs='+', type=Path)
    cut.add_argument('--lags', nargs='+', type=int, default=list(LAGS))
    for name, value in asdict(CutModel()).items():
        cut.add_argument(f"--{name.replace('_', '-')}", type=type(value), default=value,
            **(dict(choices=('steady', 'sessions', 'schedule')) if name == 'coverage' else {}))
    cut.add_argument('--schedule', type=Path,
                     help='an operation-sequence (/2) or historical actor-step (/1) schedule, with --coverage schedule')
    cut.add_argument('--recorded-deliveries', action='store_true', help="estimate tokens for each actor's delivered knowledge")
    for command in (store, again, cut):
        command.add_argument('--json', action='store_true')
    recorded = commands.add_parser('schedule', help="a run's recorded covered prefix as a coverage schedule")
    recorded.add_argument('run', type=Path)
    recorded.add_argument('--output', type=Path, help='the file to write, outside RUN; standard output when not given')
    args = parser.parse_args(argv)
    if args.command == 'schedule':
        if args.output and args.output.resolve().is_relative_to(args.run.resolve()):
            raise ScheduleError(f'{args.output}: the schedule is not written inside the run it is read from')
        text = json.dumps(schedule_from_runner(args.run), indent=1) + '\n'
        if args.output:
            args.output.write_text(text)
        else:
            print(text, end='')
        return 0
    if args.command == 'store':
        result, text = store_report(args.repositories, args.find, run_dirs(args.runs) if args.runs else []), render_store
    elif args.command == 'replay':
        result, text = replay(run_dirs(args.runs), args.loss, args.records, args.knowledge, args.lags), render_replay
    else:
        model = CutModel(**{name: getattr(args, name) for name in asdict(CutModel())})
        if args.recorded_deliveries and model.briefing_tokens != 0:
            cut.error(BRIEFING_CONFLICT)
        try:
            schedule = None if args.schedule is None else json.loads(args.schedule.read_text())
        except ValueError:
            raise ScheduleError(f'{args.schedule}: not a JSON schedule') from None
        result, text = cut_report(run_dirs(args.runs), model, args.lags, schedule,
            recorded_deliveries=args.recorded_deliveries), render_cut
    print(json.dumps(result, indent=1, ensure_ascii=False) if args.json else text(result))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
