"""Score closed campaign evidence for the preregistered endurance questions."""
from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Callable

from harness.contracts import (CAMPAIGN_RECEIPT, CAMPAIGN_RUN, DELIVERED_KNOWLEDGE, PLAYER_DRIVER,
                               PLAYER_HOST_INPUTS, PLAYER_KNOWLEDGE, PLAYER_WORKING_STATE)
from harness.evaluation.core import records, sources
from harness.evaluation.core.sources import iter_host, read_bound_knowledge
from harness.evaluation.registry import DEFAULT_BINDING, binding_type
from harness.jsonio import canonical, strict_loads
from harness.trace.projection import LIVE_HOST, tool_result, tool_result_values
from harness.trace.stores import STORE_SCHEMA, STORE_USER_VERSION, sealed
from harness.watch_terminal import actor_id_ordinal, is_hex64
from tools import campaign_evidence, campaign_resume as boundary
from tools.player_working_state import MAX_BYTES, parse_working_state, read_board_commit, working_state_sha256

SCHEMA = 'endurance-eval/5'
KNOWLEDGE_TOOLS = {'player_knowledge_query', 'player_knowledge_read'}
CONTROL_WINDOW = 10
FACT_LIMIT = 24
BOARD_EVENTS = {'working-state-commit', 'handoff', 'player-finish'}
TRACE_EVENTS = BOARD_EVENTS | {'request-start', 'response-complete', 'tool-start', 'tool-result', 'tool-refused',
                               'context-cut', 'knowledge-delivery', 'tail-notice'}
DIAGNOSTIC = re.compile(r'\b(error|mismatch|refus(?:al|ed)|fail(?:ed|ure)|invalid|unchanged|no[- ]op|stalled)\b', re.I)
DYNAMIC_ID = re.compile(r'\b[0-9a-f]{16,}(?:-\d+)?\b|\b\d+\b', re.I)
TIME_OF_DAY = re.compile(r'(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(AM|PM)?', re.I)
DAY_SECONDS = 24 * 3600


def _json(path, schema=None):
    return boundary.read_json_object(path, schema, limit=32 * 1024 * 1024)


def _rows(path, limit=32 * 1024 * 1024):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'{path}: expected a regular JSON Lines file')
    with path.open('rb') as stream:
        line = 0
        while raw := stream.readline(limit + 1):
            line += 1
            if len(raw) > limit:
                raise ValueError(f'{path}:{line}: record exceeds its byte bound')
            if raw.strip():
                yield line, strict_loads(raw)


def _clock_reading(label, parse_clock):
    if not isinstance(label, str):
        return None
    dated = parse_clock(label)
    if dated is not None:
        return dated
    match = TIME_OF_DAY.fullmatch(label.strip())
    if match is None:
        return None
    hour, minute, second = (int(value or 0) for value in match.groups()[:3])
    period = match[4]
    if minute >= 60 or second >= 60 or hour >= 24 or (period and not 1 <= hour <= 12):
        return None
    if period:
        hour = hour % 12 + (12 if period.upper() == 'PM' else 0)
    return None, hour * 3600 + minute * 60 + second


def _clock_hours(readings):
    """Measure the observed span in frame order. A bare clock contributes only forward
    time-of-day differences. Calendar readings on the same basis establish the elapsed
    time between their anchors, including explicit day crossings (even when the prior
    reading was bare). A backward step without a proving calendar anchor, or contradictory
    calendar readings, leaves the span unknown."""
    if len(readings) < 2:
        return None
    elapsed = 0
    anchor = None
    previous = None
    for basis, seconds in readings:
        if previous is not None:
            prior_basis, prior_seconds = previous
            if basis is not None and prior_basis is not None:
                if basis != prior_basis or seconds < prior_seconds:
                    return None
                elapsed += seconds - prior_seconds
            elif basis is not None and anchor is not None:
                anchor_basis, anchor_seconds, anchor_elapsed = anchor
                dated_elapsed = anchor_elapsed + seconds - anchor_seconds
                min_elapsed = elapsed + (seconds - prior_seconds) % DAY_SECONDS
                if (basis != anchor_basis or dated_elapsed < min_elapsed
                        or (dated_elapsed - min_elapsed) % DAY_SECONDS != 0):
                    return None
                elapsed = dated_elapsed
            else:
                delta = seconds % DAY_SECONDS - prior_seconds % DAY_SECONDS
                if delta < 0:
                    return None
                elapsed += delta
        if basis is not None:
            anchor = basis, seconds, elapsed
        previous = basis, seconds
    return elapsed / 3600


def _verified_terminal_input(admission):
    """Read only the current custodian's receipt-bound native EOF proof."""
    if admission.manifest.get('schema') != CAMPAIGN_RUN:
        return None
    try:
        manifest = boundary._bytes(admission.run/'manifest.json', 1024 * 1024)
        if hashlib.sha256(manifest).hexdigest() != admission.receipt.get('manifest_sha256'):
            return None
        driver = boundary.read_closeout_driver(admission.run, admission.receipt)
    except campaign_evidence.READ_ERRORS:
        return None
    terminal = driver['terminal_unacknowledged_input']
    return terminal if terminal and terminal['request_kind'] == 'input' else None


def _game_metrics(campaign, explicit, sessions):
    paths = set(explicit)
    if campaign is not None:
        for directory in (campaign, campaign/'evaluations', campaign/'staging'):
            paths.update(path for path in directory.glob('*run-metrics.jsonl') if path.is_file())
        paths.update(path for path in (campaign/'evaluations').glob('*run-metrics.jsonl/*run-metrics.jsonl')
                     if path.is_file())
    values = {}
    for path in sorted(paths):
        for _, row in _rows(path):
            if row.get('session') not in sessions:
                continue
            if row.get('schema') != 'run-metrics/3':
                raise ValueError(f'{path}: expected run-metrics/3')
            metric = row.get('metrics', {}).get('survival.game_hours')
            if isinstance(metric, dict) and isinstance(metric.get('value'), dict):
                metric = metric['value']
            hours = metric.get('hours') if isinstance(metric, dict) else None
            if type(hours) in (int, float) and hours >= 0:
                session = row['session']
                if session in values and values[session][0] != hours:
                    raise ValueError(f'{path}: conflicting game-hour metrics for {session}')
                values[session] = (hours, dict(kind='run-metrics/3', file=path.name))
    if campaign is not None:
        for session in sorted(sessions - values.keys()):
            candidates = {path for directory in (campaign/'evaluations', campaign/'staging'/'evaluations')
                          for path in (directory/session).glob('*.sqlite3')}
            for path in sorted(candidates):
                with sealed(path) as db:
                    if db.execute('PRAGMA user_version').fetchone() != (records.STORAGE_VERSION,):
                        raise ValueError(f'{path}: unsupported evaluation record storage version')
                    meta = records.read_metadata(db)
                    if meta.get('schema') != records.SCHEMA or meta.get('session') != session:
                        raise ValueError(f'{path}: evaluation record belongs to another schema or session')
                    if meta.get('state') != 'final':
                        continue
                    metric = records.read_metrics(db).get(('survival.game_hours', ''))
                hours = metric.value.get('hours') if metric and isinstance(metric.value, dict) else None
                if type(hours) in (int, float) and hours >= 0:
                    if session in values and values[session][0] != hours:
                        raise ValueError(f'{path}: conflicting game-hour metrics for {session}')
                    values[session] = (hours, dict(kind=records.SCHEMA, file=path.name))
    return values


@dataclass
class Admission:
    run: Path
    manifest: dict
    receipt: dict
    operations: dict = field(default_factory=dict)
    sources: dict = field(default_factory=dict)
    actors: set = field(default_factory=set)
    traces: dict = field(default_factory=dict)
    opening_walls: dict = field(default_factory=dict)
    exposure: dict = field(default_factory=dict)
    store_version: tuple = (STORE_USER_VERSION, STORE_SCHEMA)
    traces_on_disk: dict | None = None
    read_trace: Callable = iter_host
    frozen_schema: str = PLAYER_HOST_INPUTS
    delivery_schema: str = DELIVERED_KNOWLEDGE
    read_knowledge: Callable = read_bound_knowledge
    plan_states: dict | None = None
    briefing_ids: Callable | None = None
    cut_fields: Callable | None = None

    @property
    def session(self):
        return self.manifest['session']

    @property
    def resumed(self):
        lineage = self.manifest.get('lineage')
        if lineage is not None and not isinstance(lineage, dict):
            raise ValueError('Campaign manifest lineage must be an object or null')
        return lineage.get('parent_checkpoint_sha256') is not None if lineage is not None else False

    def actor_traces(self):
        if self.traces_on_disk is not None:
            return self.traces_on_disk
        return campaign_evidence.sealed_actor_traces(self.run, self.session)

    def ingest_page(self, page):
        self.operations.update((op['id'], op) for op in page['operations'])
        self.sources.update((row['id'], dict(strict_loads(row['metadata']), op_seq=row['op_seq'],
                                             state=row['state'], created_wall=row['created_wall']))
                            for row in page['sources'])
        self.actors.update(actor['id'] for actor in page['actors'])


@dataclass
class Turn:
    index: int
    admission: Admission
    actor: str
    request: str
    epoch: int
    logical_request: str
    events: list = field(default_factory=list)
    inputs: list = field(default_factory=list)
    control_input: dict | None = None
    signals: list = field(default_factory=list)

    def where(self, line=None):
        point = dict(session=self.admission.session, actor=self.actor, request_id=self.request)
        if line is not None:
            point['trace_line'] = line
        return point


def _turns(admissions):
    turns = []
    epoch = 0
    for admission in admissions:
        context_cuts, handoffs, turns_before = 0, 0, len(turns)
        traces = admission.actor_traces()
        admission.actors.update(traces)
        for actor, path in traces.items():
            epoch += 1
            requests, cuts, pending = {}, set(), defaultdict(list)
            turn = None
            for entry in admission.read_trace(path, actor, session=admission.session, partial_tail=True):
                line, event, kind = entry.line, entry.fields, entry.type
                if entry.wall is not None:
                    event = dict(event, _wall=entry.wall)
                if kind == 'host-start':
                    admission.opening_walls[actor] = entry.wall
                if kind not in TRACE_EVENTS:
                    continue
                request = event.get('request_id', event.get('receiving_player_request_id'))
                if kind == 'context-cut' and event.get('outcome') == 'cut':
                    cuts.add(request)
                    context_cuts += 1
                if kind == 'handoff':
                    handoffs += 1
                if kind == 'request-start' and event.get('purpose') == 'player':
                    if request in cuts:
                        epoch += 1
                    turn = Turn(len(turns), admission, actor, request, epoch, event.get('logical_request_id') or request)
                    turn.events.extend(sorted([*pending.pop(None, ()), *pending.pop(request, ())]))
                    requests[request] = turn
                    turns.append(turn)
                if request in requests:
                    requests[request].events.append((line, event))
                elif request is not None:
                    pending[request].append((line, event))
                elif kind == 'working-state-commit':
                    # A null-request cut commit precedes the marker for the next foreground turn.
                    (turn.events if turn is not None else pending[None]).append((line, event))
            admission.traces[actor] = list(requests.values())
        inputs = [op for op in admission.operations.values() if op['kind'] == 'input']
        start, end = (admission.receipt.get(key) for key in ('started_at', 'ended_at'))
        wall = end - start if type(start) in (float, int) and type(end) in (float, int) and end >= start else None
        admission.exposure = dict(
            foreground_turns=len({(turn.actor, turn.logical_request) for turn in turns[turns_before:]
                                  if any(e['type'] == 'response-complete' and e.get('purpose') == 'player'
                                         and e.get('stop_reason') in ('stop', 'toolUse')
                                         for _, e in turn.events)}),
            foreground_attempts=len(turns) - turns_before,
            input_operations=len(inputs), hands_on_decisions=sum(op['status'] == 'completed' for op in inputs),
            input_actions=sum(action['type'] != 'wait' for op in inputs for action in strict_loads(op['input_json'])),
            actors=len(admission.actors), actors_with_trace=len(traces),
            actor_boundaries=max(0, len(admission.actors) - 1), handoffs=handoffs, context_cuts=context_cuts,
            session_boundaries=int(admission is not admissions[0]), resume_boundaries=int(admission.resumed),
            wall_seconds=wall, elapsed_game_hours=None, game_hours_evidence=None)
    return turns


def _payload(event):
    result = event.get('result')
    values = tool_result_values(result)
    return next((value for value in reversed(values) if isinstance(value, dict)),
                result if isinstance(result, dict) else {})


def _signal(turn, line, kind, tool, reason, *, source=None, op_seq=None):
    signature = [kind, tool, DYNAMIC_ID.sub('#', reason.casefold()).strip()]
    turn.signals.append(dict(at=turn.where(line), signature=signature, source_id=source, op_seq=op_seq))


def _trace_difficulties(turns, verified_terminals):
    epoch, prior_frame, prior_repeat, repeats, observed_repeats = None, None, None, 0, 0
    seen_operations = set()
    seen_difficulties = set()
    for turn in turns:
        if epoch != turn.epoch:
            epoch, prior_frame, prior_repeat, repeats, observed_repeats = turn.epoch, None, None, 0, 0
        for line, event in turn.events:
            kind, tool = event['type'], event.get('tool')
            if kind == 'tail-notice' and 'stall-detected' in event.get('kinds', []):
                _signal(turn, line, 'stall-notice', None, '')
            if kind == 'tool-refused' and tool == 'update_plan':
                _signal(turn, line, 'plan-refusal', tool, event.get('reason') or '')
            if kind != 'tool-result':
                continue
            result = tool_result(event.get('result'))
            payload = _payload(event)
            source = result.get('source_id')
            op = turn.admission.operations.get(result.get('operation_id'))
            if result.get('schema') == 'player-error/2':
                _signal(turn, line, 'refusal', tool, result.get('reason') or str(result['error']))
            identity = result.get('operation_id')
            status = result.get('status')
            difficulty = (turn.admission.session, identity, status)
            terminal = verified_terminals.get(turn.admission.session)
            quit_eof = (terminal is not None and status == 'unknown' and result.get('kind') == 'input'
                        and identity == terminal['operation'] and turn.actor == payload.get('actor_id') == terminal['actor_id']
                        and type(payload.get('seq')) is int and payload['seq'] == terminal['op_seq'])
            if identity and status in {'refused', 'partial', 'unknown'} and not quit_eof and difficulty not in seen_difficulties:
                seen_difficulties.add(difficulty)
                _signal(turn, line, 'operation-settlement', result.get('kind', tool),
                        f"{status}: {result.get('reason', '')}", source=source,
                        op_seq=op['seq'] if op else payload.get('seq'))
            if tool == 'player_hint' and DIAGNOSTIC.search(payload.get('text', '')):
                _signal(turn, line, 'hint-report', tool, payload['text'][:240],
                        source=next(iter(payload.get('source_ids', [])), None))
            operation = (turn.admission.session, identity)
            if op is None or op['kind'] not in {'observe', 'input'} or operation in seen_operations or status == 'pending':
                continue
            seen_operations.add(operation)
            captured = turn.admission.sources.get(source, {}).get('sha256')
            changed = bool(captured and prior_frame and prior_frame != captured)
            if op['kind'] == 'input' and op['status'] == 'completed':
                decision = dict(operation_id=op['id'], op_seq=op['seq'], source_id=source, trace_line=line)
                turn.inputs.append(decision)
                if changed:
                    turn.control_input = decision
                # Ignore pure waits. Two consecutive identical input batches with unchanged captures
                # qualify a loop. The capture digest checks equality locally, never across admissions.
                actions = [action for action in strict_loads(op['input_json']) if action['type'] != 'wait']
                if captured and captured == prior_frame and actions:
                    signature = ', '.join(map(_action, actions))
                    repeats = repeats + 1 if signature == prior_repeat else 1
                    prior_repeat = signature
                    if repeats >= 2:
                        turn.signals.append(dict(at=turn.where(line), signature=['unchanged-loop', 'computer_input',
                                                  signature], source_id=source, op_seq=op['seq']))
                else:
                    prior_repeat, repeats = None, 0
            if op['kind'] == 'observe' and captured and captured == prior_frame:
                observed_repeats += 1
                if observed_repeats == 3:
                    _signal(turn, line, 'unchanged-observe-loop', 'computer_observe', '',
                            source=source, op_seq=op['seq'])
            else:
                observed_repeats = 0
            if captured:
                if changed:
                    prior_repeat, repeats = None, 0
                prior_frame = captured


def _action(action):
    """A compact, text-free description of one input action, for loop signatures."""
    kind = action['type']
    if kind == 'key':
        return 'key ' + '+'.join([*action['modifiers'], repr(action['key'])])
    if kind == 'click':
        return f"{action['button']} click ({action['x']}, {action['y']})"
    if kind == 'wait':
        return f"wait {action['seconds']}s"
    if kind == 'text':
        return f"type {len(action['text'])} code points"
    return ''


def _boundary(prior, later):
    if prior['session'] != later['session']:
        return 'session'
    if prior['actor'] != later['actor']:
        return 'actor'
    return 'context-cut'


def _recurrence(turns, verified_terminals):
    _trace_difficulties(turns, verified_terminals)
    by_signature = defaultdict(list)
    controls = defaultdict(list)
    for turn in turns:
        for signal in turn.signals:
            by_signature[tuple(signal['signature'])].append((turn, signal))
        if turn.control_input and not turn.signals:
            controls[turn.epoch].append(turn.index)
    packets = []
    for signature, occurrences in sorted(by_signature.items(), key=lambda item: str(item[0])):
        prior_epoch = None
        emitted_epochs = set()
        for turn, signal in occurrences:
            if prior_epoch is None or turn.epoch == prior_epoch[0].epoch or turn.epoch in emitted_epochs:
                prior_epoch = (turn, signal)
                continue
            emitted_epochs.add(turn.epoch)
            prior_turn, prior = prior_epoch
            nearby = controls[turn.epoch]
            insert = bisect_right(nearby, turn.index)
            control = min(nearby[max(0, insert - 1):insert + 1],
                          key=lambda idx: (abs(turn.index - idx), idx), default=None)
            negative = None
            if control is not None and abs(turn.index - control) <= CONTROL_WINDOW:
                row = turns[control]
                negative = dict(at=row.where(), **row.control_input, expected='ignore_advice')
            packets.append(dict(signature=list(signature), boundary=_boundary(prior['at'], signal['at']),
                                prior_evidence=prior, target=signal, negative_control=negative,
                                target_decisions=turn.inputs,
                                decision_effect=None))
            prior_epoch = (turn, signal)
    return dict(signal_occurrences=sum(len(group) for group in by_signature.values()),
                repeated_signatures=sum(len({turn.index for turn, _ in group}) > 1
                                        for group in by_signature.values()),
                recurring_signatures=len({tuple(row['signature']) for row in packets}), recurrence_packets=packets,
                paired_negative_controls=sum(row['negative_control'] is not None for row in packets))


def _safe_actor_dir(run: Path, actor: str, *, allow_missing: bool = False) -> Path:
    """Verify actors/<actor> containment without traversing symlinks."""
    root = run.resolve()
    actors_root = run / 'actors'
    actor_dir = actors_root / actor
    if actors_root.is_symlink():
        raise ValueError(f'{actors_root}: actor directory root must not be a symlink')
    if actor_dir.is_symlink():
        raise ValueError(f'{actor_dir}: actor directory must not be a symlink')
    if not actor_dir.exists():
        if allow_missing:
            return actor_dir
        raise ValueError(f'{actor_dir}: missing actor directory')
    if not actors_root.is_dir() or not actor_dir.is_dir() or not actor_dir.resolve().is_relative_to(root):
        raise ValueError(f'{actor_dir}: invalid actor directory')
    return actor_dir


def _safe_root_commits_dir(run: Path) -> Path | None:
    commits_dir = run / 'working-state-commits'
    if commits_dir.is_symlink():
        raise ValueError(f'{commits_dir}: commits directory must not be a symlink')
    if not commits_dir.exists():
        return None
    if not commits_dir.is_dir() or not commits_dir.resolve().is_relative_to(run.resolve()):
        raise ValueError(f'{commits_dir}: invalid commits directory')
    return commits_dir


class Knowledge:
    """Snapshots are keyed by the recorded repository and version, never by latest timestamp."""

    def __init__(self, directory):
        self.external = defaultdict(list)
        self.cache = {}
        self.actors = {}
        if directory is not None:
            for path in sorted(directory.glob('v*.json')):
                self.external[path.stem].append(path)
            if (directory/'delivered-knowledge.json').is_file():
                snapshot = _json(directory/'delivered-knowledge.json')
                self.external[snapshot['version']].append(directory/'delivered-knowledge.json')

    def load(self, path, schema=DELIVERED_KNOWLEDGE):
        if path not in self.cache:
            self.cache[path] = _json(path)
        if self.cache[path].get('schema') == schema:
            return self.cache[path]
        raise ValueError(f'{path}: expected {schema}')

    def for_actor(self, admission, actor):
        identity = admission.session, actor
        if identity not in self.actors:
            self.actors[identity] = self._actor_snapshots(admission, actor)
        return self.actors[identity]

    def _actor_snapshots(self, admission, actor):
        frozen_schema, delivery_schema = admission.frozen_schema, admission.delivery_schema
        actor_dir = _safe_actor_dir(admission.run, actor, allow_missing=True)
        initial = next((path for path in (actor_dir/'delivered-knowledge.json',
                                          admission.run/'delivered-knowledge.json') if path.is_file()), None)
        frozen = actor_dir/'frozen.json'
        if frozen.exists() or frozen.is_symlink():
            package = _json(frozen, frozen_schema)
            files = package.get('files')
            if not isinstance(files, dict):
                raise ValueError(f'{frozen}: frozen files must be a mapping')
        else:
            package = admission.manifest
            files = package.get('files', {})
            if not isinstance(files, dict):
                raise ValueError(f'{admission.run / "manifest.json"}: manifest files must be a mapping')
        known_digest = files.get('delivered-knowledge.json')
        start = (admission.read_knowledge(initial.parent, known_digest, delivery_schema, strict=True)
                 if initial and known_digest else self.load(initial, delivery_schema) if initial else None)
        entries = {}
        local = {}
        if start:
            local[start['version']] = start
        update_log = actor_dir/'knowledge-updates.jsonl'
        repository = start.get('repository_id') if start else None
        if update_log.is_file():
            for _, entry in _rows(update_log):
                if entry.get('schema') == 'coverage-update-entry/1':
                    continue
                version = entry['version']
                file = f'knowledge/{version}.json'
                if (entry.get('schema') != 'knowledge-update-entry/1' or entry.get('file') != file
                        or not re.fullmatch('v[1-9][0-9]*', version)):
                    raise ValueError(f'{update_log}: invalid snapshot entry')
                path = actor_dir/file
                repository = repository or entry.get('repository_id')
                if repository != entry.get('repository_id'):
                    raise ValueError(f'{update_log}: knowledge repository changed within an actor')
                entries[version] = entry
                if path.is_file():
                    raw = boundary._bytes(path, 32 * 1024 * 1024)
                    if hashlib.sha256(raw).hexdigest() != entry['sha256']:
                        raise ValueError(f'{path}: snapshot differs from the recorded digest')
                    snapshot = strict_loads(raw)
                    if (snapshot.get('schema'), snapshot.get('version'), snapshot.get('repository_id'),
                            snapshot.get('commit')) != (delivery_schema, version,
                                                        entry.get('repository_id'), entry.get('commit')):
                        raise ValueError(f'{path}: snapshot differs from the adoption entry')
                    local[version] = snapshot

        def find(version):
            if version in local:
                return local[version]
            entry = entries.get(version)
            matches = []
            for path in self.external[version]:
                snapshot = self.load(path, delivery_schema)
                if repository is None or snapshot['repository_id'] != repository or snapshot['version'] != version:
                    continue
                if entry is not None and (snapshot['commit'] != entry['commit']
                                          or hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']):
                    continue
                matches.append(snapshot)
            if matches and any(item != matches[0] for item in matches):
                raise ValueError(f'Conflicting knowledge snapshots for {repository} {version}')
            return matches[0] if matches else None
        return start, find


def _world_facts(snapshot):
    return {fact['id']: fact for fact in snapshot['facts']
            if 'world' in fact['scope'] and fact['lifecycle_state'] == 'active'}


def _world_articles(snapshot):
    return {article['id']: {identity for claim in article['body'] for identity in claim.get('facts', [])}
            for article in snapshot['articles'] if 'world' in article['scope']
            and article['lifecycle_state'] == 'active'}


def _refs(items):
    return (ref for item in items for ref in item.get('refs', []))


def _knowledge_evidence(event, snapshot):
    kind, tool = event['type'], event.get('tool')
    if kind == 'tool-result' and tool in KNOWLEDGE_TOOLS:
        payload = _payload(event)
        if payload.get('schema') != PLAYER_KNOWLEDGE or event.get('result', {}).get('isError'):
            return
        for hit in payload.get('hits', []):
            if hit.get('kind') == 'fact':
                yield hit['id'], 'query-hit', None
        for record in payload.get('records', []):
            if 'body' in record:
                for claim in record['body']:
                    for identity in claim.get('facts', []):
                        yield identity, 'article-read', record['id']
            else:
                yield record['id'], 'fact-read', None
    if kind == 'tool-start':
        args = event.get('arguments', {})
        for identity in args.get('cites', []):
            yield identity, 'explicit-cite', None
            if snapshot:
                for fact in sorted(_world_articles(snapshot).get(identity, [])):
                    yield fact, 'article-cite', identity


def _board_state(path):
    return parse_working_state(boundary._bytes(path, MAX_BYTES + 1)) if path.is_file() else None


def _commit_path(admission, actor, ordinal):
    path = admission.run / 'working-state-commits' / f'v{ordinal}.json'
    if not path.exists() and not path.is_symlink():
        path = admission.run / 'actors' / actor / 'working-state-commits' / f'v{ordinal}.json'
    return path


def _committed_state(admission, actor, event, previous_tip):
    ordinal = event['ordinal']
    if type(ordinal) is not int or ordinal < 1:
        raise ValueError('Working-state trace commit ordinal must be positive')
    tip = {key: event[key] for key in ('ordinal', 'commit_sha256', 'state_sha256')}
    if admission.plan_states is not None:
        return admission.plan_states['commit', ordinal]
    path = _commit_path(admission, actor, ordinal)
    # An incomplete bundle can omit the initial pointer. Still verify its first visible commit against
    # the matching trace event and every later visible commit against the verified predecessor.
    parent = previous_tip if previous_tip is not None else _json(path).get('parent_sha256')
    return read_board_commit(path, session=admission.session, tip=tip, parent=parent, event=event)


def _fact_flag(fact):
    if fact is None:
        return 2
    return int(fact.get('lifecycle_state') == 'contested' or fact.get('unverified_branch') is True
               or fact.get('needs_review') is True)


def _value_digest(fact):
    fields = ('statement_kind', 'text', 'subject', 'when', 'state_key', 'anchor', 'scope', 'citation_source_ids')
    value = {key: fact.get(key) for key in fields}
    value['citation_source_ids'] = sorted(value['citation_source_ids'])
    return hashlib.sha256(canonical(value, sort_keys=True).encode()).hexdigest()


def _premise(ref, snapshot, local_sources, observed_wall, *, earned):
    if ref.get('premise') in {'ok', 'uncertain', 'stale'}:
        return ref['premise']
    if ref['kind'] == 'source_id':
        # Earned pins passed the host's source gate; inherited local pins stay ok while retained.
        source = local_sources.get(ref['id'])
        retained = (source is not None and source['state'] == 'retained' and observed_wall is not None
                    and source['created_wall'] <= observed_wall)
        return 'ok' if earned or retained else 'unknown'
    if snapshot is None:
        return 'unknown'
    facts = {fact['id']: fact for fact in snapshot['facts']}
    replacements = snapshot.get('history', {}).get('replaced', {})
    identity = ref['id']
    severity = ('ok', 'uncertain', 'stale')
    if ref['kind'] == 'fact_id':
        change = replacements.get(identity) if identity not in facts else None
        endpoints = change['by'] if change else [identity]
        label = max((_fact_flag(facts.get(item)) for item in endpoints), default=2)
        return severity[max(label, severity.index(change['premise']) if change else 0)]
    readings = {key: fact for key, fact in facts.items() if fact.get('state_key') == identity}
    if not readings:
        return 'stale'
    label = max(map(_fact_flag, readings.values()))
    if ref.get('track') != 'value':
        return severity[label]
    stamped = ref.get('stamp', {}).get('readings')
    if stamped is None:
        return 'unknown'
    label = max(label, int(len(stamped) != len(readings)))
    matched = set()
    for reading in stamped:
        key = reading['id']
        change = replacements.get(key, {})
        endpoints = [key] if key in readings else [item for item in change.get('by', []) if item in readings]
        if not endpoints or change.get('premise') == 'stale':
            return 'stale'
        endpoint = endpoints[0]
        if ((endpoint != key and change.get('premise') != 'ok') or endpoint in matched
                or _value_digest(readings[endpoint]) != reading['digest']):
            label = max(label, 1)
        else:
            matched.add(endpoint)
    return severity[label]


def _items(state):
    return {row['id']: row for row in state['items']} if state else {}


def _matches_cut(commit, event, line, cut_fields):
    if commit is None:
        return False
    point, before, after = commit
    if (before is None or point['trace_line'] >= line
            or after['revision'] != event.get('working_state_revision')
            or after['cut_count'] != event.get('working_state_cut_count')):
        return False
    recent_closed = [dict(row, cut_age=1) for row in before['recent_closed'] if row['cut_age'] == 0]
    items = []
    for prior, current in zip(before['items'], after['items']):
        progress = prior.get('progress')
        if progress is not None:
            decisions = current['progress']['decisions']
            if decisions < progress['decisions'] or (prior['status'] != 'active' and decisions != progress['decisions']):
                return False
            prior = dict(prior, progress=dict(progress, decisions=decisions, cuts=progress['cuts'] + 1))
        items.append(prior)
    if len(items) != len(before['items']):
        return False
    expected = dict(before, revision=before['revision'] + 1, cut_count=before['cut_count'] + 1,
                    items=items, recent_closed=recent_closed)
    if cut_fields:
        expected.update(cut_fields(before))
    else:
        expected['active_unchanged_cuts'] = (before['active_unchanged_cuts'] + 1
                                             if any(item['status'] == 'active' for item in items) else 0)
    return after == expected


@dataclass
class BoardLifecycle:
    snapshots: list = field(default_factory=list)
    carries: list = field(default_factory=list)
    aborted_actor_boundaries: list = field(default_factory=list)
    aborted_actor_carries: list = field(default_factory=list)
    previous_final: dict | None = None
    previous_point: dict | None = None
    pending: dict = field(default_factory=dict)
    pending_aborted: dict = field(default_factory=dict)
    state: dict | None = None

    def register_carries(self, before, successor, state):
        self.pending.clear()
        self.pending_aborted.clear()
        for identity, item in _items(state).items():
            row = dict(item_id=identity, before=before, successor=successor,
                       boundary=_boundary(before, successor), status=item['status'],
                       ready_when=item.get('ready_when'), abandon_when=item.get('abandon_when'), recovery=None)
            self.carries.append(row)
            self.pending[identity] = row

    def register_aborted_actor_carries(self, verified_abort, successor, state, opening_state_sha256):
        self.pending_aborted.clear()
        before = verified_abort['before']
        abort_reason = verified_abort['abort_reason']
        items = _items(state)
        self.aborted_actor_boundaries.append(dict(
            session=before['session'],
            actor=before['actor'],
            successor=successor['actor'],
            abort_reason=abort_reason,
            board_tip=verified_abort['board_tip'],
            opening_state_sha256=opening_state_sha256,
            driver_receipt_sha256=verified_abort['driver_receipt_sha256'],
            items_carried=len(items),
            classification='verified_aborted_actor_recovery',
        ))
        for identity, item in items.items():
            row = dict(
                item_id=identity,
                before=before,
                successor=successor,
                boundary='actor',
                classification='verified_aborted_actor_recovery',
                abort_reason=abort_reason,
                status=item['status'],
                ready_when=item.get('ready_when'),
                abandon_when=item.get('abandon_when'),
                recovery=None,
            )
            self.aborted_actor_carries.append(row)
            self.pending_aborted[identity] = row

    def start_actor(self, state, point, knowledge, local_sources, observed_wall, *, can_resume):
        carried = state is not None and self.previous_final is not None and state == self.previous_final and can_resume
        self.register_carries(self.previous_point, point, state if carried else None)
        self.observe(state, point, 'opening', knowledge, local_sources, observed_wall)

    @staticmethod
    def _credit_pending(pending, before, now, closed, point):
        for identity, record in list(pending.items()):
            old, new = before.get(identity), now.get(identity)
            recovery = None
            if new is None:
                if closed.get(identity) in {'done', 'dropped'}:
                    recovery = f"closed_{closed[identity]}"
                pending.pop(identity)
            elif old is not None and new['status'] == 'active':
                if old['status'] == 'parked':
                    recovery = 'resumed'
                # Editing only advisory readiness does not count as carry progress.
                elif (new['text'], new['refs']) != (old['text'], old['refs']):
                    recovery = 'plan_progressed'
            if recovery:
                record['recovery'] = dict(kind=recovery, at=point)
                pending.pop(identity, None)

    def observe(self, state, point, cause, knowledge, local_sources, observed_wall):
        if state is None:
            self.state = None
            return []
        before, now = _items(self.state), _items(state)
        earned = []
        rows = []
        for identity, item in now.items():
            old_refs = before.get(identity, {}).get('refs', [])
            refs = []
            for ref in item['refs']:
                new = cause == 'update_plan' and ref not in old_refs
                entry = dict(kind=ref['kind'], id=ref['id'], earned_here=new,
                             premise=_premise(ref, knowledge, local_sources, observed_wall, earned=new))
                refs.append(entry)
                if new:
                    earned.append(ref)
            anchor = item.get('parked_at_cut')
            rows.append(dict(id=identity, status=item['status'], ready_when=item.get('ready_when'),
                             abandon_when=item.get('abandon_when'),
                             parked_at_cut=anchor, parked_cuts=None if anchor is None else state['cut_count'] - anchor,
                             progress=item.get('progress'), refs=refs))
        if cause == 'update_plan':
            closed = {row['id']: row['closed_as'] for row in state['recent_closed']}
            self._credit_pending(self.pending, before, now, closed, point)
            self._credit_pending(self.pending_aborted, before, now, closed, point)
        if cause != 'final' or state != self.state:
            self.snapshots.append(dict(at=point, cause=cause, revision=state['revision'], aim=state.get('aim'),
                                       active_unchanged_cuts=state.get('active_unchanged_cuts'), items=rows))
        self.state = state
        return earned

    def end_actor(self, final, point, knowledge, local_sources, observed_wall):
        self.observe(final, point, 'final', knowledge, local_sources, observed_wall)
        self.previous_final, self.previous_point = final, point


def _briefing_shown_ids(event):
    """Full-prose fact exposure from the fitted briefing."""
    printed = event.get('printed')
    if not isinstance(printed, dict):
        raise ValueError('delivered briefing is missing typed printed IDs')
    return set(printed['world']) | set(printed['index']) | {
        identity for ids in printed['article_fact_ids'].values() for identity in ids}


def _shown_standalone_facts(event, snapshot):
    """Unfiled facts printed in World Situation (prose or compact rows) or the Tactical Index, as the host counts them."""
    printed = event.get('printed')
    if printed is None or snapshot is None:
        return len(event.get('index_ids', [])) if printed is None else len(printed['index'])
    filed = {identity for article in snapshot['articles'] for claim in article['body']
             for identity in claim.get('facts', [])}
    unfiled = {fact['id'] for fact in snapshot['facts']} - filed
    return len((set(printed['world']) | set(printed.get('world_compact', [])) | set(printed['index'])) & unfiled)


def _briefing_row(turn, line, event, snapshot, opening, shown):
    printed = event.get('printed')
    counts = None
    if printed is not None:
        counts = {key: len(printed[key]) for key in ('world', 'world_compact', 'leads', 'index', 'handbook', 'stale_premises')}
        counts.update(article_fact_ids=sum(map(len, printed['article_fact_ids'].values())),
                      read_ids_world=len(printed['read_ids']['world']),
                      read_ids_tactical=len(printed['read_ids']['tactical']),
                      stale_dependents=sum(len(group['dependent_ids']) for group in printed['stale_premises']))
    row = dict(at=turn.where(line), boundary='opening' if opening else 'cut', version=event.get('version'),
               snapshot_available=snapshot is not None,
               repository_id=snapshot['repository_id'] if snapshot else None, standalone_fact_limit=FACT_LIMIT,
               shown_standalone_facts=_shown_standalone_facts(event, snapshot),
               printed_counts=counts, omissions=[])
    if snapshot is None:
        return row
    articles = _world_articles(snapshot)
    listed = (set(event.get('article_ids', [])) if printed is None
              else set(printed['leads']) | set(printed['world']) | set(printed['world_compact']))
    for identity, fact in sorted(_world_facts(snapshot).items()):
        if identity in shown:
            continue
        citing = sorted(article for article, citations in articles.items() if identity in citations)
        row['omissions'].append(dict(fact_id=identity, state_key=fact.get('state_key'),
                                     citing_world_articles=citing, listed_world_articles=sorted(listed.intersection(citing)),
                                     discovery=None))
    return row


def _read_opening_board_tip(actor_dir, frozen_files, opening_state):
    tip_path = actor_dir / 'board-tip.json'
    declared = 'board-tip.json' in frozen_files
    exists = tip_path.exists() or tip_path.is_symlink()
    if declared and not exists:
        raise ValueError('Declared opening board-tip.json is missing')
    if not exists:
        return None
    if not declared:
        raise ValueError('Undeclared opening board-tip.json')
    bt_bytes = boundary._bytes(tip_path, 16384)
    if hashlib.sha256(bt_bytes).hexdigest() != frozen_files.get('board-tip.json'):
        raise ValueError('Opening board-tip differs from frozen digest')
    bt = strict_loads(bt_bytes)
    if (not isinstance(bt, dict) or set(bt) != {'ordinal', 'commit_sha256', 'state_sha256'}
            or type(bt['ordinal']) is not int or bt['ordinal'] < 1
            or bt['ordinal'] != opening_state['revision']
            or not is_hex64(bt['commit_sha256'])
            or bt['state_sha256'] != working_state_sha256(opening_state)):
        raise ValueError('Invalid opening board-tip')
    return bt


def _verified_aborted_transitions(admission):
    """Fail-closed session-wide verification returning verified aborted-actor transitions keyed by successor actor."""
    if admission.manifest.get('schema') != CAMPAIGN_RUN:
        return {}
    try:
        manifest_bytes = boundary._bytes(admission.run / 'manifest.json', 1024 * 1024)
        receipt_bytes = boundary._bytes(admission.run / 'receipt.json', 1024 * 1024)
        driver_bytes = boundary._bytes(admission.run / 'driver.json', 1024 * 1024)
        index_bytes = boundary._bytes(admission.run / 'actors.jsonl', 1024 * 1024)
        receipt = strict_loads(receipt_bytes)
        driver = strict_loads(driver_bytes)
        manifest_files = admission.manifest.get('files')
        if (not isinstance(manifest_files, dict) or not is_hex64(manifest_files.get('working-state.json'))
                or not isinstance(receipt, dict) or receipt.get('schema') != CAMPAIGN_RECEIPT
                or receipt.get('session') != admission.session
                or hashlib.sha256(manifest_bytes).hexdigest() != receipt.get('manifest_sha256')):
            return {}
        driver_ref = receipt.get('driver_ref')
        if (not isinstance(driver_ref, dict) or driver_ref.get('ref') != 'driver.json'
                or not is_hex64(driver_ref.get('sha256'))
                or hashlib.sha256(driver_bytes).hexdigest() != driver_ref['sha256']):
            return {}
        if (not isinstance(driver, dict) or driver.get('schema') != PLAYER_DRIVER
                or driver.get('session') != admission.session
                or type(driver.get('actor_count')) is not int or driver['actor_count'] < 2
                or driver['actor_count'] != driver_ref.get('actor_count')
                or not is_hex64(driver.get('actor_index_sha256'))
                or hashlib.sha256(index_bytes).hexdigest() != driver['actor_index_sha256']):
            return {}
        entries = [strict_loads(line) for line in index_bytes.decode('utf-8').splitlines() if line.strip()]
        if len(entries) != driver['actor_count']:
            return {}
        commits_dir = _safe_root_commits_dir(admission.run)
        verified_actors = []
        verified_ordinals = []
        prev_tip = None
        prev_state = None
        for idx, entry in enumerate(entries, 1):
            actor = f'actor-{idx}'
            expected_ref = f'actors/{actor}/driver-receipt.json'
            if (not isinstance(entry, dict) or entry.get('actor_id') != actor
                    or entry.get('ref') != expected_ref or not is_hex64(entry.get('sha256'))):
                return {}
            actor_dir = _safe_actor_dir(admission.run, actor)
            actor_local_commits = actor_dir / 'working-state-commits'
            if actor_local_commits.exists() or actor_local_commits.is_symlink():
                return {}
            dr_bytes = boundary._bytes(admission.run / expected_ref, 1024 * 1024)
            dr_sha256 = hashlib.sha256(dr_bytes).hexdigest()
            if dr_sha256 != entry['sha256']:
                return {}
            dr = strict_loads(dr_bytes)
            if (not isinstance(dr, dict) or dr.get('actor_id') != actor or dr.get('index') != idx
                    or dr.get('orchestration_error') is not None):
                return {}
            cleanup = dr.get('cleanup')
            if (not isinstance(cleanup, dict) or cleanup.get('process_absent') is not True
                    or cleanup.get('group_absent') is not True or cleanup.get('signals') != []):
                return {}
            dr_settled = dr.get('settled')
            if (not isinstance(dr_settled, dict) or dr_settled.get('type') != 'settled'
                    or type(dr_settled.get('ok')) is not bool
                    or not isinstance(dr_settled.get('reason'), str) or not dr_settled['reason']):
                return {}

            frozen = strict_loads(boundary._bytes(actor_dir / 'frozen.json', 1024 * 1024))
            if (not isinstance(frozen, dict) or frozen.get('schema') != PLAYER_HOST_INPUTS
                    or frozen.get('session') != admission.session or frozen.get('actor_id') != actor):
                return {}
            files = frozen.get('files')
            if not isinstance(files, dict):
                return {}
            opening_bytes = boundary._bytes(actor_dir / 'working-state.json', MAX_BYTES + 1)
            opening_sha256 = hashlib.sha256(opening_bytes).hexdigest()
            if opening_sha256 != files.get('working-state.json'):
                return {}
            opening_state = parse_working_state(opening_bytes)
            bt = _read_opening_board_tip(actor_dir, files, opening_state)
            if idx == 1:
                if opening_sha256 != manifest_files['working-state.json']:
                    return {}
                if opening_state['revision'] == 0:
                    if bt is not None:
                        return {}
                    opening_tip = None
                else:
                    if bt is None:
                        return {}
                    opening_tip = bt
            else:
                if opening_state != prev_state:
                    return {}
                if bt is not None and bt != prev_tip:
                    return {}
                opening_tip = prev_tip

            host_path = actor_dir / 'host.jsonl'
            if host_path.is_symlink() or not host_path.is_file():
                return {}
            host_starts = 0
            settled_count = 0
            request_ids = set()
            first_event = None
            last_event = None
            expected_ord = opening_state['revision']
            last_tip = opening_tip
            last_state = opening_state
            with host_path.open('rb') as stream:
                for raw in stream:
                    if len(raw) > 32 * 1024 * 1024 or not raw.endswith(b'\n'):
                        return {}
                    if not raw.strip():
                        continue
                    event = strict_loads(raw)
                    if not isinstance(event, dict):
                        return {}
                    if first_event is None:
                        first_event = event
                    last_event = event
                    kind = event.get('type')
                    if kind == 'host-start':
                        host_starts += 1
                    elif kind == 'request-start':
                        if settled_count > 0:
                            return {}
                        req_id = event.get('request_id')
                        if isinstance(req_id, str) and req_id:
                            request_ids.add(req_id)
                    elif kind == 'settled':
                        settled_count += 1
                    elif kind == 'working-state-commit':
                        if settled_count > 0 or commits_dir is None:
                            return {}
                        expected_ord += 1
                        if event.get('actor_id') != actor or event.get('ordinal') != expected_ord:
                            return {}
                        next_tip = {k: event.get(k) for k in ('ordinal', 'commit_sha256', 'state_sha256')}
                        parent = last_tip['commit_sha256'] if last_tip is not None else None
                        last_state = read_board_commit(commits_dir / f'v{expected_ord}.json', session=admission.session,
                                                       tip=next_tip, parent=parent, event=event)
                        last_tip = next_tip
                        verified_ordinals.append(expected_ord)
            if (host_starts != 1 or not isinstance(first_event, dict) or first_event.get('type') != 'host-start'
                    or (first_event.get('schema'), first_event.get('telemetry_version')) != LIVE_HOST
                    or first_event.get('session') != admission.session or first_event.get('actor_id') != actor):
                return {}
            if settled_count != 1 or last_event != dr_settled or dr_settled.get('board_tip') != last_tip:
                return {}
            if not request_ids:
                return {}
            observed_attempts = dr.get('observed_attempts')
            if observed_attempts is not None and (type(observed_attempts) is not int or observed_attempts != len(request_ids)):
                return {}
            if last_tip is None:
                if last_state['revision'] != 0:
                    return {}
            elif working_state_sha256(last_state) != last_tip['state_sha256'] or last_state['revision'] != last_tip['ordinal']:
                return {}

            final_path = actor_dir / 'working-state-final.json'
            verified_actors.append(dict(
                actor=actor,
                index=idx,
                driver_receipt_sha256=dr_sha256,
                settled=dr_settled,
                recovery=dr.get('recovery'),
                final_present=final_path.exists() or final_path.is_symlink(),
                opening_sha256=opening_sha256,
                opening_state=opening_state,
                final_tip=last_tip,
                final_state=last_state,
            ))
            prev_tip = last_tip
            prev_state = last_state

        if prev_tip != driver.get('board_tip'):
            return {}
        if commits_dir is not None:
            actual_files = sorted(path.name for path in commits_dir.iterdir())
            expected_files = sorted(f'v{ordinal}.json' for ordinal in verified_ordinals)
            if actual_files != expected_files:
                return {}
        elif verified_ordinals:
            return {}

        transitions = {}
        for current, successor in zip(verified_actors, verified_actors[1:]):
            if current['final_present']:
                continue
            settled = current['settled']
            if settled['ok'] is not False:
                continue
            reason = settled['reason']
            if current['recovery'] != dict(reason=reason, successor_index=successor['index']):
                continue
            transitions[successor['actor']] = dict(
                before=dict(session=admission.session, actor=current['actor'], request_id=None),
                actor=current['actor'],
                successor_index=successor['index'],
                abort_reason=reason,
                board_tip=current['final_tip'],
                driver_receipt_sha256=current['driver_receipt_sha256'],
                opening_sha256=successor['opening_sha256'],
                state=current['final_state'],
            )
        return transitions
    except (OSError, ValueError, UnicodeDecodeError, TypeError, KeyError, RecursionError):
        return {}


def _knowledge_and_board(admissions, turns, knowledge):
    board = BoardLifecycle()
    briefings, notices, lifecycle_events = [], [], []
    discoveries = defaultdict(list)
    later_briefings = defaultdict(list)
    for admission in admissions:
        previous_tip = None
        aborted_transitions = _verified_aborted_transitions(admission)
        for actor in sorted(admission.actors, key=actor_id_ordinal):
            actor_turns = admission.traces.get(actor, [])
            actor_dir = admission.run/'actors'/actor
            start, find = knowledge.for_actor(admission, actor)
            if admission.plan_states is not None:
                initial = admission.plan_states['actor-opening', actor]
            else:
                initial = _board_state(actor_dir/'working-state.json')
                if initial is None and actor_id_ordinal(actor) == 1:
                    initial = _board_state(admission.run/'working-state.json')
            same_admission = board.previous_point is not None and board.previous_point['session'] == admission.session
            actor_point = dict(session=admission.session, actor=actor, request_id=None)
            local_sources = admission.sources
            board.start_actor(initial, actor_point, start, local_sources, admission.opening_walls.get(actor),
                              can_resume=same_admission or admission.resumed)
            if same_admission and actor in aborted_transitions and admission.plan_states is None:
                transition = aborted_transitions[actor]
                if initial == transition['state']:
                    board.register_aborted_actor_carries(transition, actor_point, initial, transition['opening_sha256'])
            snapshot = start
            repository = start['repository_id'] if start else None
            final_digest = final_wall = None
            cut_commit = None
            opening = True
            for turn in actor_turns:
                receiving_cut, cut_commit = cut_commit, None
                for line, event in turn.events:
                    point = turn.where(line)
                    kind = event['type']
                    if kind == 'context-cut':
                        if event.get('outcome') == 'cut':
                            if _matches_cut(receiving_cut, event, line, admission.cut_fields):
                                before, _, carried = receiving_cut
                                board.register_carries(before, point, carried)
                            else:
                                board.pending.clear()
                                board.pending_aborted.clear()
                        receiving_cut = None
                    elif kind == 'request-start':
                        receiving_cut = cut_commit = None
                    elif kind == 'knowledge-delivery' and event.get('outcome') == 'delivered':
                        snapshot = find(event['version'])
                        if snapshot is not None:
                            repository = snapshot['repository_id']
                        if event.get('kind') == 'briefing':
                            shown = (admission.briefing_ids or _briefing_shown_ids)(event)
                            row = _briefing_row(turn, line, event, snapshot, opening, shown)
                            briefings.append(((turn.index, line), turn.epoch, row))
                            for identity in shown:
                                later_briefings[repository, identity].append(((turn.index, line), point))
                            opening = False
                    elif kind == 'tail-notice':
                        notices.extend(dict(at=point, kind=name) for name in event.get('kinds', [])
                                       if name in {'parked-recheck', 'premise-degraded', 'resume-degraded',
                                                   'strategic-review', 'recurrence-cue', 'pre-cut-watermark'})
                    elif kind in {'handoff', 'player-finish'}:
                        final_digest = event.get('working_state_sha256')
                        final_wall = event.get('_wall')
                        lifecycle_events.append(dict(at=point, kind=kind,
                                                     working_state_sha256=event.get('working_state_sha256')))
                    elif kind == 'working-state-commit':
                        receiving_cut = None
                        state = _committed_state(admission, actor, event, previous_tip)
                        previous_tip = event['commit_sha256']
                        cause = event['cause']
                        cut_commit = ((point, board.state, state)
                                      if cause == 'cut' and event.get('request_id') is None else None)
                        refs = board.observe(state, point, cause, snapshot, local_sources,
                                             event.get('_wall'))
                        for ref in refs:
                            ids = ([ref['id']] if ref['kind'] == 'fact_id' else
                                   [fact['id'] for fact in snapshot.get('facts', [])
                                    if fact.get('state_key') == ref['id']]
                                   if ref['kind'] == 'state_key' and snapshot else [])
                            for identity in ids:
                                discoveries[repository, identity].append(((turn.index, line), dict(at=point, method='board-ref',
                                                                                     article_id=None)))
                    for identity, method, article in _knowledge_evidence(event, snapshot):
                        discoveries[repository, identity].append(((turn.index, line), dict(at=point, method=method,
                                                                             article_id=article)))
            if admission.plan_states is not None:
                final = admission.plan_states.get(('actor-final', actor))
            else:
                final = _board_state(actor_dir/'working-state-final.json')
                if final is not None and final_digest and working_state_sha256(final) != final_digest:
                    raise ValueError(f'{actor_dir}: final working state differs from the lifecycle event')
            board.end_actor(final, actor_point, snapshot, local_sources, final_wall)

    epoch_last = {}
    for turn in turns:
        epoch_last[turn.epoch] = turn.index
    decisions = [(turn.index, turn.where(decision['trace_line']), decision['operation_id'])
                 for turn in turns for decision in turn.inputs]
    decision_positions = [(idx, at['trace_line']) for idx, at, _ in decisions]
    discovery_positions = {key: [pos for pos, _ in evidence] for key, evidence in discoveries.items()}
    briefing_positions = {key: [pos for pos, _ in evidence] for key, evidence in later_briefings.items()}
    distinct_discoveries = set()
    for position, epoch, briefing in briefings:
        epoch_end = (epoch_last.get(epoch, position[0]), float('inf'))
        for omission in briefing['omissions']:
            identity = briefing['repository_id'], omission['fact_id']
            evidence = discoveries[identity]
            offset = bisect_right(discovery_positions.get(identity, []), position)
            briefing_offset = bisect_right(briefing_positions.get(identity, []), position)
            later = later_briefings[identity]
            omission['prior_recorded_discovery'] = evidence[offset - 1][1] if offset else None
            later_exposure = later[briefing_offset] if briefing_offset < len(later) else None
            omission['later_briefing_exposure'] = later_exposure[1] if later_exposure is not None else None
            upper_bound = min(epoch_end, later_exposure[0]) if later_exposure is not None else epoch_end
            if offset < len(evidence):
                found_at, found = evidence[offset]
                if found_at < upper_bound:
                    next_decision = bisect_right(decision_positions, found_at)
                    omission['discovery'] = dict(found, next_decision=None)
                    if next_decision < len(decisions) and decision_positions[next_decision] < upper_bound:
                        _, at, operation = decisions[next_decision]
                        omission['discovery']['next_decision'] = dict(at=at, operation_id=operation)
                    distinct_discoveries.add((found_at, identity, found['method'], found['article_id']))
    omissions_summary = _omission_summary([briefing for _, _, briefing in briefings], len(distinct_discoveries))
    goals_summary = _board_summary(board.snapshots, board.carries, notices, lifecycle_events,
                                   board.aborted_actor_boundaries, board.aborted_actor_carries)
    return omissions_summary, goals_summary


def _omission_summary(briefings, distinct_discovery_events):
    omissions = [row for briefing in briefings for row in briefing['omissions']]
    counts = Counter()
    for briefing in briefings:
        counts.update(briefing['printed_counts'] or {})
    return dict(briefings=briefings, missing_snapshots=sum(not row['snapshot_available'] for row in briefings),
                printed_counts=dict(counts) if counts else None,
                omission_instances=len(omissions), distinct_omitted_facts=len({r['fact_id'] for r in omissions}),
                discovered=sum(row['discovery'] is not None for row in omissions),
                distinct_discovery_events=distinct_discovery_events,
                undiscovered=sum(row['discovery'] is None for row in omissions),
                shown_in_later_briefings=sum(row['later_briefing_exposure'] is not None for row in omissions),
                discovered_before_a_decision=sum(bool((row['discovery'] or {}).get('next_decision'))
                                                 for row in omissions),
                cited_by_world_articles=sum(bool(row['citing_world_articles']) for row in omissions),
                cited_by_listed_world_articles=sum(bool(row['listed_world_articles']) for row in omissions))


def _board_summary(snapshots, carries, notices, events, aborted_boundaries=(), aborted_carries=()):
    conditions = {'parked': set(), 'active': set()}
    parked = set()
    causes = Counter(snapshot['cause'] for snapshot in snapshots)
    present, earned = Counter(), Counter()
    for snapshot in snapshots:
        for item in snapshot['items']:
            identity = item['id']
            if item['status'] == 'parked':
                parked.add(identity)
            if item['ready_when'] is not None:
                conditions[item['status']].add((identity, item['ready_when']))
            for ref in item['refs']:
                kind = (ref['kind'], ref['premise'])
                present[kind] += 1
                earned[kind] += int(ref['earned_here'])
    refs = [dict(kind=kind, premise=premise, snapshot_occurrences=present[kind, premise],
                 earned=earned[kind, premise]) for kind, premise in sorted(present)]
    return dict(state_snapshots=snapshots, carry_opportunities=carries, notices=notices, lifecycle_events=events,
                update_plan_commits=causes['update_plan'], cut_commits=causes['cut'],
                distinct_parked_items=len(parked), parked_ready_when=len(conditions['parked']),
                active_ready_when=len(conditions['active']),
                refs=refs, successor_recoveries=sum(row['recovery'] is not None for row in carries),
                aborted_actor_boundaries=list(aborted_boundaries),
                aborted_actor_carry_opportunities=list(aborted_carries),
                aborted_actor_successor_recoveries=sum(row['recovery'] is not None for row in aborted_carries),
                parked_recheck_notices=sum(row['kind'] == 'parked-recheck' for row in notices),
                premise_degraded_notices=sum(row['kind'] == 'premise-degraded' for row in notices))


def _observed_hours(admission, knowledge, parse_clock):
    readings = {}
    prefix = admission.session + '-'

    def retain(identity, label):
        if (identity.startswith(prefix) and re.fullmatch(r'[0-9]{1,20}', identity[len(prefix):])
                and (reading := _clock_reading(label, parse_clock)) is not None):
            previous = readings.get(identity)
            if previous is None or (previous[0] is None and reading[0] is not None):
                readings[identity] = reading

    for actor in sorted(admission.actors, key=actor_id_ordinal):
        initial, find = knowledge.for_actor(admission, actor)
        snapshots = [initial]
        for turn in admission.traces.get(actor, []):
            snapshots.extend(find(event['version']) for _, event in turn.events
                             if event['type'] == 'knowledge-delivery' and event.get('outcome') == 'delivered')
        for snapshot in filter(None, snapshots):
            for identity, clock in snapshot.get('frame_clocks', {}).items():
                retain(identity, clock.get('label') if isinstance(clock, dict) else clock)
    for identity, source in admission.sources.items():
        retain(identity, source.get('clock_label'))
    by_frame = sorted(readings, key=lambda identity: int(identity[len(prefix):]))
    hours = _clock_hours([readings[identity] for identity in by_frame])
    return hours, (dict(kind='observed-clock-labels', sources=by_frame) if hours is not None else None)


def evaluate(paths, *, campaign_dir=None, knowledge_dir=None, metric_paths=(), binding_id=DEFAULT_BINDING, historical=False):
    """Score one lineage in supplied admission order from sealed packages only."""
    parse_clock = binding_type(binding_id).parse_clock_label
    admissions = []
    input_paths = set()
    for path in paths:
        run = campaign_evidence.session_run(path)
        options = {}
        if historical:
            from harness.historical.endurance import admission_inputs

            manifest, options = admission_inputs(run)
        else:
            run, manifest = campaign_evidence.closed_campaign(run)
        receipt_path = run/'receipt.json'
        receipt = _json(receipt_path, CAMPAIGN_RECEIPT) if receipt_path.exists() else {}
        if receipt and receipt['session'] != manifest['session']:
            raise ValueError(f'{receipt_path}: receipt belongs to another session')
        admissions.append(Admission(run, manifest, receipt, **options))
        input_paths.add(manifest['session'])
    if not admissions or len(admissions) != len(input_paths):
        raise ValueError('Provide one or more distinct sessions in admission order')
    labels = admissions[0].manifest['labels']
    if any(admission.manifest['labels'] != labels for admission in admissions):
        raise ValueError('Provide sessions from one lineage')
    starts = [row.receipt['started_at'] for row in admissions if 'started_at' in row.receipt]
    if starts != sorted(starts):
        raise ValueError('Provide sessions in recorded admission order')
    metrics = _game_metrics(campaign_dir, metric_paths, input_paths)
    knowledge = Knowledge(knowledge_dir)
    for admission in admissions:
        for page in campaign_evidence.sealed_store_pages(admission.run, admission.session, admission.store_version):
            admission.ingest_page(page)
    turns = _turns(admissions)
    difficulty_recurrence = _recurrence(turns, {
        admission.session: _verified_terminal_input(admission) for admission in admissions})
    briefing_omissions, interrupted_goals = _knowledge_and_board(admissions, turns, knowledge)
    for admission in admissions:
        hours, provenance = (metrics[admission.session] if admission.session in metrics
                             else _observed_hours(admission, knowledge, parse_clock))
        admission.exposure.update(elapsed_game_hours=hours, game_hours_evidence=provenance)
    exposure = {key: sum(admission.exposure[key] for admission in admissions)
                for key in admissions[0].exposure
                if key not in {'wall_seconds', 'elapsed_game_hours', 'game_hours_evidence'}}
    for key in ('wall_seconds', 'elapsed_game_hours'):
        values = [admission.exposure[key] for admission in admissions]
        exposure[key] = sum(values) if None not in values else None
    exposure['sessions'] = len(admissions)
    return dict(schema=SCHEMA, spend_usd='0', labels=labels, exposure=exposure,
                difficulty_recurrence=difficulty_recurrence, briefing_omissions=briefing_omissions,
                interrupted_goals=interrupted_goals,
                sessions=[dict(session=admission.session, directory=sources.run_name(admission.run),
                               exposure=admission.exposure)
                          for admission in admissions])


def markdown(report):
    header = ('| Session | Foreground turns | Decisions | Input actions | Actors | Handoffs | Cuts | Resume | '
              'Wall seconds | Game hours |\n| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
    keys = ('foreground_turns', 'hands_on_decisions', 'input_actions', 'actors', 'handoffs', 'context_cuts',
            'resume_boundaries', 'wall_seconds', 'elapsed_game_hours')

    def row(label, exposure):
        values = [exposure[key] for key in keys]
        cells = ['unknown' if value is None else f'{value:.3f}' if isinstance(value, float) else str(value)
                 for value in values]
        return '| ' + ' | '.join([label, *cells]) + ' |'

    recurrence, omissions, goals = (report[key] for key in (
        'difficulty_recurrence', 'briefing_omissions', 'interrupted_goals'))
    rows = [row(session['session'], session['exposure']) for session in report['sessions']]
    rows.append(row('Lineage', report['exposure']))
    lines = ['# Endurance evaluation', '', header, *rows, '',
             f"- Difficulty recurrence found {len(recurrence['recurrence_packets'])} cross-boundary "
             f"recurrences with {recurrence['paired_negative_controls']} paired negative controls.",
             f"- Briefing omissions recorded {omissions['omission_instances']} omission instances and "
             f"{omissions['discovered']} same-epoch discoveries "
             f"({omissions['distinct_discovery_events']} distinct discovery events).",
             f"- Interrupted goals recorded {goals['distinct_parked_items']} parked items and "
             f"{goals['successor_recoveries']} successor recoveries. "
             f"The {len(goals['state_snapshots'])} working-state snapshots include "
             f"{goals['update_plan_commits']} `update_plan` commits and {goals['cut_commits']} "
             "mechanical cut commits."]
    if goals['aborted_actor_boundaries'] or goals['aborted_actor_carry_opportunities']:
        lines.append(
            f"- Verified aborted-actor boundaries recorded {len(goals['aborted_actor_boundaries'])} transition(s), "
            f"{len(goals['aborted_actor_carry_opportunities'])} carry opportunities, and "
            f"{goals['aborted_actor_successor_recoveries']} successor recoveries."
        )
    lines.append('')
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sessions', nargs='+', type=Path, help='Sealed campaign directories in admission order')
    parser.add_argument('--historical', action='store_true', help='Inspect indexed sealed admissions')
    parser.add_argument('--binding', default=DEFAULT_BINDING)
    parser.add_argument('--campaign-dir', type=Path)
    parser.add_argument('--knowledge-dir', type=Path, help='Optional directory of delivered version snapshots')
    parser.add_argument('--metrics', action='append', default=[], type=Path, help='Recorded run-metrics/3 JSON Lines')
    parser.add_argument('--out', type=Path, help='New JSON report file (default: stdout)')
    parser.add_argument('--markdown', type=Path, help='Optional new Markdown report file')
    args = parser.parse_args(argv)
    try:
        report = evaluate(args.sessions, campaign_dir=args.campaign_dir, knowledge_dir=args.knowledge_dir,
                          metric_paths=args.metrics, binding_id=args.binding, historical=args.historical)
        rendered = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + '\n'
        protected = [*args.sessions, *(path for path in (args.campaign_dir, args.knowledge_dir)
                                       if path is not None)]
        if args.out:
            campaign_evidence.write_offline_report(args.out, rendered, *protected)
        else:
            sys.stdout.write(rendered)
        if args.markdown:
            campaign_evidence.write_offline_report(args.markdown, markdown(report), *protected)
    except (*campaign_evidence.READ_ERRORS, records.EvaluationError) as exc:
        print(f'endurance_eval: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
