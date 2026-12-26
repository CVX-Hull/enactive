"""Evaluation core (ADR008, evaluation-record/2) on synthetic runs and a pure fake binding.

The runs are built with the real SessionStore and Memory schemas but contain no game
screenshots: a frame is a tiny generated PNG whose first pixels encode what the fake
binding "reads". These tests establish the core's contract, not any game reader.
"""
from __future__ import annotations

import dataclasses
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import sqlite3

from PIL import Image
import pytest

from harness.computer.store import SessionStore
from harness.finish_up import request_finish_up
from harness.evaluation.core.binding import FrameReading, Reading, Rung, Vital
from harness.evaluation.core.lineage import stitch
from harness.evaluation.core.pipeline import evaluate
from harness.evaluation.core.records import (CORE_VERSION, STORAGE_VERSION, EvaluationError, RecordWriter, open_readonly, read_events, read_metadata,
    read_metrics, read_readings, read_requests, read_run_facts, read_steps, read_tool_calls, record_path)
from harness.evaluation.core.survival import (Observation, bootstrap_rmst, compare, kaplan_meier, logrank,
    restricted_mean, rmst)
from tests.legacy_player_store import LegacySessionStore, rewrite_session_as_v1, write_memory
from tests.test_historical_isolation import legacy_player_archive
from harness import historical
from harness.historical import evaluate_historical, read_historical_end_facts, read_historical_host, read_historical_manifest, read_historical_run
from harness.historical import archive as historical_index
from tools.evaluate import main

SESSION = 'a' * 32
BASE = 1_700_000_000.0
MODES = ['loading', 'menu', 'in_play', 'prompt', 'dead', 'unknown', 'ui']
THREATS = [None, 'none', 'low', 'high', 'lethal']
LIMITS = dict(max_inputs=10**6, max_requests=10**6, max_frames=10**6, max_bytes=10**9)
AUTHORIZATION = dict(id='9' * 32, policy_sha256='8' * 64)
STORAGE = dict(finish_bytes=0, recent_frame_seconds=10, pin_all_frames=False)
RECOVERY = dict(consecutive_failures=3, backoff_seconds=5)
CLAIM = dict(key='fixture', config_sha256='d' * 64, parent_checkpoint_sha256=None, claim_id='e' * 32)


# ---------------------------------------------------------------------------------------------
# A pure fake binding: frames encode their reading in the first pixels of a 16x16 image.

@dataclass(frozen=True)
class F:
    mode: str = 'in_play'
    t: int | None = None
    threat: str | None = None
    death: bool = False
    critical: bool = False
    identity: int = 0
    vital: int = 255
    ate: bool = False
    fill: int = 0
    cause: bool = False


def png_bytes(frame: F) -> bytes:
    image = Image.new('RGB', (16, 16), (0, 0, 0))
    pixels = image.load()
    pixels[0, 0] = (MODES.index(frame.mode), 0, 0)
    t = (255, 255, 255) if frame.t is None else (frame.t >> 16, (frame.t >> 8) & 255, frame.t & 255)
    pixels[1, 0] = t
    pixels[2, 0] = (THREATS.index(frame.threat), int(frame.death), int(frame.critical))
    pixels[3, 0] = (frame.identity, 0, 0)
    pixels[4, 0] = (frame.vital, 0, 0)
    pixels[5, 0] = (int(frame.ate), int(frame.cause), 0)
    shade = (frame.fill * 37) % 256  # one fill step is a clearly visible change (over the 16-level delta)
    for x in range(16):
        for y in range(8, 16):
            pixels[x, y] = (shade, shade, shade)
    out = io.BytesIO()
    image.save(out, format='PNG')
    return out.getvalue()


class FakeBinding:
    binding_id = 'fake'
    binding_version = 3
    game_time_unit = 'seconds'
    long_activity_seconds = 900
    max_clock_jump_seconds = 7200
    game_day_seconds = 86400
    play_screen_modes = frozenset({'ui'})
    death_detail_reader = 'death_cause'
    map_region = (0, 8, 16, 16)
    movement_keys = frozenset({'h', 'j', 'k', 'l'})
    ladder = (Rung('play', 'In play', 'reader'), Rung('armed', 'Armed', 'human'), Rung('ate', 'Ate', 'reader'))

    def read_frame(self, png: Path) -> FrameReading:
        with Image.open(png) as image:
            pixels = image.convert('RGB').load()
        mode = MODES[pixels[0, 0][0]]
        raw = pixels[1, 0]
        t = None if raw == (255, 255, 255) else raw[0] * 65536 + raw[1] * 256 + raw[2]
        threat_code, death, critical = pixels[2, 0]
        identity = None if pixels[3, 0][0] == 0 else f'id{pixels[3, 0][0]}'
        vitals = (Vital('hunger', 'whole', pixels[4, 0][0] / 255, bool(critical)),) if mode == 'in_play' else ()
        readings = [Reading('mode', 1, mode, 0.9),
            Reading('clock', 1, t, 0.99) if t is not None else Reading('clock', 1, None, None, 'unreadable'),
            Reading('ate', 1, True, 0.8) if pixels[5, 0][0] else Reading('ate', 1, None, None, 'absent')]
        if death:
            readings.append(Reading('death_cause', 1, 'combat', 0.7))
        return FrameReading(mode, t, identity, vitals, THREATS[threat_code], 1 if THREATS[threat_code] else None,
            bool(death), tuple(readings))

    def severe_needs(self, values) -> list[str] | None:
        frame = values.get('core.frame')
        if not isinstance(frame, dict) or frame.get('mode') != 'in_play' or not frame.get('vitals'):
            return None
        return [v['name'] for v in frame['vitals'] if v['critical']]

    def rung_reached(self, rung: Rung, history) -> int | None:
        if rung.evidence == 'human':
            return None
        for index, frame in enumerate(history):
            if rung.id == 'play' and frame.mode == 'in_play':
                return index
            if rung.id == 'ate' and any(r.reader == 'ate' and r.value for r in frame.readings):
                return index
        return None

    def advance_rungs(self, state, frame):
        return {rung.id for rung in self.ladder if self.rung_reached(rung, [frame]) == 0}


# ---------------------------------------------------------------------------------------------
# Synthetic run directories.

def iso(wall: float) -> str:
    return datetime.fromtimestamp(wall, timezone.utc).isoformat()


class Run:
    """Builds `session.sqlite3`, `sources/`, `actors/NNN/host.jsonl`, `manifest.json` and contexts."""

    def __init__(self, directory: Path, session: str = SESSION, base: float = BASE, hosts: bool = True, historical: bool = False) -> None:
        self.directory, self.session, self.base, self.hosts = directory, session, base, hosts
        self.historical = historical
        directory.mkdir(parents=True, exist_ok=True)
        self.store = (LegacySessionStore(directory, session) if historical else SessionStore(
            directory, session, dict(finish_bytes=0, recent_frame_seconds=10, pin_all_frames=False)))
        self.actors: list[str] = []
        self.host: dict[str, list[dict]] = {}
        self.count = 0
        self.captures = 0
        self.monotonic = 0.0
        self.requests = 0
        self.manifest: dict = {}
        self.records: dict[str, dict] = {}

    def actor(self, name: str | None = None) -> str:
        if self.actors:
            self.store.set_actor_stage(self.actors[-1], 'sealed')
        actor = f'actor-{int(name, 16) if name and not name.startswith("actor-") else len(self.actors) + 1}'
        self.store.add_actor(actor, hashlib.sha256(actor.encode()).hexdigest())
        self.actors.append(actor)
        self.host[actor] = [self.event(actor, 'host-start', schema='player-host/5' if self.historical else 'player-host/20', telemetry_version=5 if self.historical else 20, actor_id=actor,
            session=self.session)]
        return actor

    def wall(self) -> float:
        return self.base + 10 * self.count

    def event(self, actor: str, event_type: str, wall: float | str | None = None, **fields) -> dict:
        if not self.historical and event_type in ('request-start', 'response-complete'):
            fields.setdefault('purpose', 'player')
        if not self.historical and event_type == 'knowledge-delivery':
            fields.setdefault('delivered_knowledge_schema', 'delivered-knowledge/7')
        self.monotonic += 1
        value = dict(type=event_type, monotonic_ms=self.monotonic, **fields)
        if wall is not None:
            value['wall_time'] = wall if isinstance(wall, str) else iso(wall)
        return value

    def request(self, actor: str, usage: dict | None = None, stop: str = 'toolUse', wall: float | None = None) -> str:
        """One logical request with a priced response."""
        self.requests += 1
        key = f'request-{self.requests}'
        start = self.monotonic + 1
        wall = self.wall() - 5 if wall is None else wall
        events = self.host[actor]
        events.append(self.event(actor, 'request-start', wall, request_id=key, logical_request_id=key))
        events.append(self.event(actor, 'request-fetch-start', wall, request_id=key))
        self.monotonic += 9
        events.append(self.event(actor, 'response-first-chunk', wall, request_id=key))
        self.monotonic += 190
        usage = self.usage() if usage is None else usage
        events.append(self.event(actor, 'response-complete', wall, request_id=key, stop_reason=stop,
            usage_available=bool(usage), usage=usage or None))
        # Fixed intervals make the latency figures exact: 200 ms response, 100 ms to the first chunk.
        events[-4]['monotonic_ms'], events[-3]['monotonic_ms'] = start, start + 10
        events[-2]['monotonic_ms'], events[-1]['monotonic_ms'] = start + 110, start + 200
        self.monotonic = start + 200
        return key

    @staticmethod
    def usage(cache_write: int = 1000, total: float = 0.01, cache_dollars: float = 0.004) -> dict:
        return dict(input=100, output=50, cacheRead=1000, cacheWrite=cache_write,
            cost=dict(total=total, cacheWrite=cache_dollars))

    def call(self, actor: str, tool: str, arguments: dict, result: object, *, key: str | None = None,
             error: bool = False, wall: float | None = None) -> None:
        key = key or f'request-{self.requests}'
        wall = self.wall() - 4 if wall is None else wall
        call_id = f'call-{len(self.host[actor])}'
        self.host[actor].append(self.event(actor, 'tool-start', wall, request_id=key, tool_call_id=call_id, tool=tool,
            arguments=arguments))
        content = [{'type': 'text', 'text': json.dumps(result)}]
        self.host[actor].append(self.event(actor, 'tool-result', wall, request_id=key, tool_call_id=call_id, tool=tool,
            result=dict(content=content, isError=error)))

    def step(self, actor: str, kind: str = 'input', actions: list | None = None, frame: F | None = None,
             status: str = 'completed', receipt: str = 'delivered', usage: dict | None = None,
             request: bool = True, handoff: dict | None = None, pending: bool = False, reason: str = 'fixture',
             receipt_reason: str = 'fixture') -> str:
        self.count += 1
        wall = self.wall()
        operation = f'{0x1000 + self.count:032x}'
        if self.hosts and request:
            self.request(actor, usage)
            tool = dict(input='computer_input', observe='computer_observe', handoff='player_handoff')[kind]
            self.call(actor, tool, dict(actions=actions or []), dict(operation_id=operation), wall=wall - 1)
        record = dict(schema='computer-operation/1' if self.historical else 'computer-operation/3', operation_id=operation, session=self.session, actor_id=actor,
            kind=kind, status=status, created_wall=wall, deadline_monotonic=1e9, receipts=[], source=None,
            remaining={}, reason=reason, handoff=handoff)
        seq = (self.store.begin(record, actions if kind == 'input' else None, len(actions or []), deadline=1e9)
               if self.historical else self.store.begin(record, actions if kind == 'input' else None, deadline=1e9))
        native = f'{self.count:032x}'
        if kind != 'handoff':
            if self.historical:
                self.store.native_intent(operation, native)
            else:
                self.store.native_intent(operation, native, *(('input', 0) if kind == 'input' else ('observe', None)))
            metadata = None
            if frame is not None:
                png = png_bytes(frame)
                self.captures += 1
                metadata = dict(schema='computer-source/1', source_id=f'{self.session}-{self.captures}',
                    session=self.session, capture_id=self.captures, sha256=hashlib.sha256(png).hexdigest(),
                    media_type='image/png', presented_ms=self.captures, received_wall=wall, width=16, height=16,
                    window_width=16, window_height=16, viewport=[0, 0, 16, 16])
                self.store.put_source(metadata, png, actor, seq)
                record['source'] = metadata
            self.store.native_result(native, dict(schema='computer-receipt/2', id=native, session=self.session,
                disposition=receipt, emitted_events=0 if receipt == 'rejected' else 1, reason=receipt_reason, frame=metadata),
                metadata['source_id'] if metadata else None)
        self.records[operation] = record
        if not pending:
            self.store.finish(record)
        return operation

    def settle(self, operation: str) -> None:
        self.store.finish(self.records[operation])

    def finish(self, memory: Path | None = None, close: bool = True, settled: dict | None = None, **manifest) -> Path:
        """Write the host traces and manifest. `close=False` leaves the store open to keep growing, and the traces
        append-only as a real host writes them: an actor's terminal `settled` event is written only when the store
        closes. `settled` replaces the last actor's terminal `settled` fields (default: ok, task_complete)."""
        if close:
            self.store.close()
        for index, actor in enumerate(self.actors, 1):
            directory = self.directory / 'actors' / (f'{index:03d}' if self.historical else actor)
            directory.mkdir(parents=True, exist_ok=True)
            fields = dict(ok=True, reason='task_complete')
            if settled is not None and actor == self.actors[-1]:
                fields = settled
            events = [*self.host[actor], *([self.event(actor, 'settled', **fields,
                requests=sum(e['type'] == 'request-start' for e in self.host[actor]))] if close else [])]
            trace, text = directory / 'host.jsonl', ''.join(json.dumps(e) + '\n' for e in events)
            written = trace.read_text() if trace.is_file() else None
            if written is not None and text.startswith(written):
                if text != written:              # a growing trace is appended to, as a host writes it
                    with trace.open('a') as stream:
                        stream.write(text[len(written):])
            else:
                trace.write_text(text)
            (directory / 'actor.json').write_text(json.dumps(dict(schema='player-adapter/1' if self.historical else 'player-adapter/2', actor_id=actor)))
            (directory / 'context.txt').write_text('GUIDE')
            (directory / 'prompt.txt').write_text(f'ASSIGNMENT {index}')
        self.manifest = dict(schema='campaign-run/7' if self.historical else 'campaign-run/20', session=self.session,
                             source_commit='fixture', **({} if self.historical else {'context': {}, 'lineage': CLAIM}), **manifest)
        if memory is not None:
            self.manifest['player_store'] = str(memory)
        (self.directory / 'manifest.json').write_text(json.dumps(self.manifest))
        return self.directory

    def context(self, actor: str, records: list[str]) -> str:
        directory = self.directory / 'contexts'
        directory.mkdir(exist_ok=True)
        identity = f'{len(list(directory.iterdir())) + 1:032x}'
        (directory / f'{identity}.json').write_text(json.dumps(dict(schema='player-handoff-context/1' if self.historical else 'player-handoff-context/2', context_id=identity,
            session=self.session, actor_id=actor, summary='carry', grants_authority=False,
            **(dict(knowledge=dict(records=[dict(id=r) for r in records], programs=[])) if self.historical else dict(summary_is_hint=True)))))
        return identity


def key(name: str) -> dict:
    return dict(type='key', key=name, modifiers=[])


def main_scenario(directory: Path, *, labels=None, **options) -> Path:
    """The scenario used for most event and metric checks (see each assertion)."""
    run = Run(directory, **options)
    a = run.actor()
    step = lambda *args, **kwargs: run.step(a, *args, **kwargs)  # noqa: E731
    step('observe', [], F('loading'))
    step('input', [key('ENTER')], F('menu'))
    step('input', [key('j')], F('in_play', 3600, 'none', identity=1, fill=1))
    step('input', [key('h')], F('in_play', 3660, 'none', identity=1, fill=2))
    step('input', [key('h')], F('in_play', 3720, 'none', identity=1, fill=3))
    for t in (3780, 3840, 3900):  # three more 'h' with the map unchanged
        step('input', [key('h')], F('in_play', t, 'none', identity=1, fill=3))
    crit = dict(critical=True, vital=100, identity=1)
    step('input', [key('j')], F('in_play', 4000, 'low', fill=4, **crit))
    step('input', [key('l'), key('l'), key('l')], F('in_play', 5900, 'high', fill=5, **crit),
        usage=Run.usage(cache_write=40000))
    step('input', [key('j')], F('in_play', 5960, 'high', fill=6, ate=True, **crit))
    step('input', [key('h')], F('in_play', 6020, 'high', fill=7, **crit))
    step('input', [key('j')], F('in_play', 6080, 'high', fill=8, **crit))
    step('input', [key('j')], F('dead', 6140, 'high', death=True, cause=True, fill=9, identity=1))
    run.finish(**({} if labels is None else {'labels': labels}))
    return directory


def metrics_of(path: Path) -> dict:
    connection = open_readonly(path)
    try:
        # A keyless metric is found by its name, a member of a multi-valued one by (name, key).
        return {(name if not key else (name, key)): row for (name, key), row in read_metrics(connection).items()}
    finally:
        connection.close()


def events_of(path: Path, kind: str | None = None) -> list[dict]:
    connection = open_readonly(path)
    try:
        return [e for e in read_events(connection) if kind is None or e['kind'] == kind]
    finally:
        connection.close()


def run_and_evaluate(tmp_path: Path, build=main_scenario, **options) -> Path:
    directory = build(tmp_path / 'run')
    return evaluate(directory, FakeBinding(), tmp_path / 'evaluations', created_wall=1.0, **options)


# ---------------------------------------------------------------------------------------------
# Record format, refusal and incremental append.

def test_record_follows_the_contract_tables(tmp_path):
    path = run_and_evaluate(tmp_path)
    assert path == record_path(tmp_path / 'evaluations', SESSION, 'fake', 3)
    assert CORE_VERSION == 6
    assert path.name == f'{CORE_VERSION}-fake-3.sqlite3'
    connection = open_readonly(path)
    tables = {r[0]: [c[1] for c in connection.execute(f'PRAGMA table_info({r[0]})')]
        for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert tables['metadata'] == ['key', 'value']
    assert tables['steps'] == ['seq', 'operation_id', 'actor', 'kind', 'wall', 'decision', 'tokens', 'dollars', 'game_time',
        'mode', 'source_id', 'frame_sha256', 'frame_changed', 'frame_state', 'frame_amended']
    assert tables['host_traces'] == ['directory', 'actor', 'offset', 'line', 'count', 'closed']
    assert tables['host_events'] == ['actor', 'offset', 'line', 'type', 'wall', 'monotonic_ms', 'fields']
    assert tables['host_purposes'] == ['directory', 'request_id', 'purpose']
    assert connection.execute('PRAGMA user_version').fetchone()[0] == STORAGE_VERSION == 5
    assert tables['readings'] == ['seq', 'reader', 'reader_version', 'value', 'confidence', 'abstain']
    assert tables['events'] == ['id', 'seq_start', 'seq_end', 'kind', 'source', 'confidence', 'payload']
    assert tables['metrics'] == ['name', 'key', 'version', 'value', 'count', 'denominator', 'missing']
    assert tables['run_facts'] == ['key', 'value']
    assert tables['tool_calls'] == ['request_id', 'tool_call_id', 'actor', 'decision', 'tool', 'status', 'latency_ms',
        'result_bytes', 'wall', 'operation_id']
    assert tables['requests'] == ['request_id', 'actor', 'wall', 'attempt', 'input_tokens', 'cache_read', 'cache_write',
        'output_tokens', 'dollars', 'retry_class', 'omitted_images', 'manifest']
    assert [r[1] for r in connection.execute("PRAGMA table_info(metrics)") if r[5]] == ['name', 'key']
    meta = read_metadata(connection)
    assert meta['state'] == 'final' and meta['labels'] == dict(lineage=None, world=None)
    assert (meta['schema'], meta['core_version'], meta['binding_id'], meta['binding_version'], meta['session']) == (
        'evaluation-record/2', CORE_VERSION, 'fake', 3, SESSION)
    assert meta['last_seq'] == 14 and meta['first_in_play_seq'] == 3 and meta['created_wall'] == 1.0
    assert set(meta['inputs']) == {'manifest.json', 'session.sqlite3', 'actors/actor-1/host.jsonl'}
    steps = read_steps(connection)
    assert [s.seq for s in steps] == list(range(1, 15))
    # a decision is a completed input operation: the observe has none yet, the first input is decision 1
    assert [s.decision for s in steps[:4]] == [0, 1, 2, 3] and steps[2].tokens == 2150 * 3 and steps[2].dollars == pytest.approx(0.03)
    assert steps[2].mode == 'in_play' and steps[2].game_time == 3600 and steps[0].game_time is None
    assert steps[0].frame_changed is None and steps[1].frame_changed is True
    assert steps[9].tokens == 2150 * 10 + 39000
    connection.close()


def test_refuses_to_overwrite_unless_replaced(tmp_path):
    path = run_and_evaluate(tmp_path)
    first = path.read_bytes()
    with pytest.raises(EvaluationError, match='exists'):
        evaluate(tmp_path / 'run', FakeBinding(), tmp_path / 'evaluations', created_wall=1.0)
    assert path.read_bytes() == first
    assert evaluate(tmp_path / 'run', FakeBinding(), tmp_path / 'evaluations', replace=True, created_wall=1.0) == path
    other = FakeBinding()
    other.binding_version = 4  # new versions write a new file beside the old one
    second = evaluate(tmp_path / 'run', other, tmp_path / 'evaluations', created_wall=1.0)
    assert second != path and second.name == f'{CORE_VERSION}-fake-4.sqlite3' and path.exists()
    with pytest.raises(EvaluationError, match='exists'):
        RecordWriter.create(path, {})


def dump(path: Path) -> dict:
    connection = open_readonly(path)
    try:
        meta = read_metadata(connection)
        meta.pop('inputs')
        return dict(meta=meta, steps=read_steps(connection), readings=read_readings(connection),
            events=read_events(connection), metrics={k: v for k, v in read_metrics(connection).items()},
            run_facts=read_run_facts(connection), tool_calls=read_tool_calls(connection),
            requests=read_requests(connection))
    finally:
        connection.close()


def test_a_full_pass_is_deterministic(tmp_path):
    first = run_and_evaluate(tmp_path / 'one')
    second = run_and_evaluate(tmp_path / 'two')
    one, two = dump(first), dump(second)
    for part in ('steps', 'readings', 'events', 'metrics', 'run_facts', 'tool_calls', 'requests'):
        assert one[part] == two[part]
    assert one['meta']['created_wall'] == two['meta']['created_wall']


def growing_run(directory: Path) -> tuple[Run, str, list]:
    """A run whose store stays open, so it can grow between evaluation passes."""
    run = Run(directory)
    a = run.actor()
    sequence = [('observe', [], F('loading')), ('input', [key('ENTER')], F('menu')),
        ('input', [key('j')], F('in_play', 3600, 'none', identity=1, fill=1)),
        ('input', [key('h')], F('in_play', 3660, 'none', identity=1, fill=2)),
        ('input', [key('h')], F('in_play', 3720, 'none', identity=1, fill=2)),   # the map stops changing here
        ('input', [key('h')], F('in_play', 3780, 'none', identity=1, fill=2)),
        ('input', [key('h')], F('in_play', 3840, 'none', identity=1, fill=2))]
    return run, a, sequence


def test_incremental_append_equals_a_full_pass_over_the_grown_run(tmp_path):
    run_dir = tmp_path / 'run'
    run, a, sequence = growing_run(run_dir)
    for item in sequence[:4]:
        run.step(a, *item)
    run.finish(close=False)
    root = tmp_path / 'evals'
    path = evaluate(run_dir, FakeBinding(), root, created_wall=1.0, state='live')
    assert dump(path)['meta']['last_seq'] == 4
    assert events_of(path, 'ineffective_repeat') == []
    for item in sequence[4:]:  # the live store grows; the host trace grows with it
        run.step(a, *item)
    run.finish(close=False)
    with pytest.raises(EvaluationError, match='does not continue'):
        evaluate(run_dir, FakeBinding(), root, after_seq=3, state='live')
    assert evaluate(run_dir, FakeBinding(), root, after_seq=4, created_wall=1.0, state='live') == path
    incremental = dump(path)
    full = dump(evaluate(run_dir, FakeBinding(), tmp_path / 'full-evals', created_wall=1.0))
    assert incremental['meta']['last_seq'] == 7
    for part in ('steps', 'readings', 'events', 'metrics', 'run_facts', 'tool_calls', 'requests'):
        assert incremental[part] == full[part], part
    stuck = [e for e in incremental['events'] if e['kind'] == 'ineffective_repeat']
    assert [(e['seq_start'], e['seq_end'], e['payload']['inputs']) for e in stuck] == [(5, 7, 3)]
    # A second incremental pass with nothing new changes nothing.
    evaluate(run_dir, FakeBinding(), root, after_seq=7, created_wall=1.0, state='live')
    assert dump(path) == incremental
    run.store.close()
    with pytest.raises(EvaluationError, match='missing evaluation record'):
        evaluate(run_dir, FakeBinding(), tmp_path / 'nowhere', after_seq=7, state='live')


def test_lagging_host_trace_rebinds_step_accounting_to_match_final(tmp_path):
    run, actor, sequence = growing_run(tmp_path / 'run')
    binding = FakeBinding()
    root = tmp_path / 'live'
    for item in sequence[:3]:
        run.step(actor, *item)
    run.finish(close=False)
    path = evaluate(run.directory, binding, root, state='live')

    trace = run.host[actor]
    published = len(trace)
    for item in sequence[3:6]:
        run.step(actor, *item)
    pending = trace[published:]
    del trace[published:]
    evaluate(run.directory, binding, root, state='live', after_seq=3)
    assert [step.tokens for step in dump(path)['steps'][3:6]] == [6450] * 3

    trace.extend(pending)
    operation = run.step(actor, *sequence[6], request=False)
    wall = run.wall() - 1
    request = 'late-completion'
    trace.append(run.event(actor, 'request-start', wall, request_id=request))
    run.call(actor, 'computer_input', dict(actions=sequence[6][1]), dict(operation_id=operation), key=request, wall=wall)
    run.finish(close=False)
    evaluate(run.directory, binding, root, state='live', after_seq=6)
    assert [step.tokens for step in dump(path)['steps'][3:]] == [8600, 10750, 12900, 12900]

    trace.append(run.event(actor, 'response-complete', run.wall(), request_id=request,
                           stop_reason='toolUse', usage_available=True, usage=run.usage()))
    run.finish()
    evaluate(run.directory, binding, root, state='live', after_seq=7)
    live = dump(path)
    final = dump(evaluate(run.directory, binding, tmp_path / 'final', state='final'))
    assert live['steps'][-1].tokens == 15050 and live['steps'][-1].dollars == pytest.approx(0.07)
    for part in ('readings', 'events', 'metrics', 'run_facts', 'tool_calls', 'requests', 'steps'):
        assert live[part] == final[part], part


def test_a_final_record_is_never_continued_or_overwritten_by_a_live_pass(tmp_path):
    run_dir = tmp_path / 'run'
    run, a, sequence = growing_run(run_dir)
    for item in sequence[:4]:
        run.step(a, *item)
    run.finish(close=False)
    root = tmp_path / 'evals'
    path = evaluate(run_dir, FakeBinding(), root, created_wall=1.0)
    for item in sequence[4:]:
        run.step(a, *item)
    run.finish(close=False)
    before = path.read_bytes()
    with pytest.raises(EvaluationError, match='cannot continue'):
        evaluate(run_dir, FakeBinding(), root, after_seq=4, created_wall=1.0)
    with pytest.raises(EvaluationError, match='cannot continue|never touches'):
        evaluate(run_dir, FakeBinding(), root, after_seq=4, created_wall=1.0, state='live')
    for replace in (False, True):
        with pytest.raises(EvaluationError, match='never touches'):
            evaluate(run_dir, FakeBinding(), root, created_wall=1.0, state='live', replace=replace)
    assert path.read_bytes() == before
    connection = open_readonly(path)
    assert read_metadata(connection)['inputs']  # the final input digests survive
    connection.close()
    # An operator's explicit final replacement is still allowed.
    assert evaluate(run_dir, FakeBinding(), root, created_wall=1.0, replace=True) == path
    assert dump(path)['meta']['last_seq'] == 7
    run.store.close()


def test_sources_read_only_the_settled_prefix_and_resume_after_a_sequence(tmp_path):
    from harness.evaluation.core.sources import read_run
    run_dir = tmp_path / 'live'
    run, a, sequence = growing_run(run_dir)
    for item in sequence[:2]:
        run.step(a, *item)
    pending = run.step(a, *sequence[2], pending=True)
    run.step(a, *sequence[3])
    run.finish(close=False)
    # An unsettled operation, and every operation after it, stays out of the settled prefix.
    inputs = read_run(run_dir)
    assert [op.seq for op in inputs.operations] == [1, 2] and inputs.settled_through == 2
    assert [op.seq for op in read_run(run_dir, after_seq=1).operations] == [2]
    full = evaluate(run_dir, FakeBinding(), tmp_path / 'full', created_wall=1.0)
    connection = open_readonly(full)
    assert [s.seq for s in read_steps(connection)] == [1, 2]
    connection.close()
    run.settle(pending)
    run.finish(close=False)
    assert [op.seq for op in read_run(run_dir).operations] == [1, 2, 3, 4]
    assert [op.seq for op in read_run(run_dir, after_seq=2).operations] == [3, 4]
    assert read_run(run_dir).operations[2].operation_id == pending
    run.store.close()


class PassCost:
    """Count returned SQLite rows, VM work, writes and the bytes of each decoded host tail."""

    def __init__(self, monkeypatch):
        from harness.evaluation.core import pipeline, sources
        from harness.trace import snapshot
        self.reset()
        tail = pipeline.read_host_tail

        def counted(stream, name, hint, cursor, **kwargs):
            found = tail(stream, name, hint, cursor, **kwargs)
            self.tails.append((cursor.offset, found.read_bytes))
            return found

        def whole(*_args, **_kwargs):
            raise AssertionError('a live pass re-parsed a whole host trace')

        close = RecordWriter.close
        open_record = RecordWriter.open
        query = snapshot._query

        def source_query(*args, **kwargs):
            columns, rows = query(*args, **kwargs)
            self.source_rows += len(rows)
            return columns, rows

        def row(_cursor, values):
            self.rows += 1
            return values

        def vm():
            self.instructions += 1
            return 0

        def opening(_cls, path):
            writer = open_record(path)
            writer.connection.row_factory = row
            writer.connection.set_progress_handler(vm, 100)
            return writer

        def closing(writer):
            self.changes = writer.connection.total_changes
            close(writer)

        monkeypatch.setattr(pipeline, 'read_host_tail', counted)
        monkeypatch.setattr(sources, 'read_host', whole)
        monkeypatch.setattr(snapshot, '_query', source_query)
        monkeypatch.setattr(RecordWriter, 'open', classmethod(opening))
        monkeypatch.setattr(RecordWriter, 'close', closing)

    def reset(self):
        self.tails, self.changes = [], None
        self.rows = self.source_rows = self.instructions = 0


def long_live_run(directory: Path, steps: int) -> tuple[Run, str]:
    run = Run(directory)
    a = run.actor()
    for index in range(steps):
        run.step(a, 'input', [key('j' if index % 2 else 'h')], F('in_play', 3600 + 60 * index, 'none', identity=1, fill=index % 3))
    run.finish(close=False)
    return run, a


def test_a_live_pass_reads_only_appended_trace_bytes_and_touches_o1_derived_rows(tmp_path, monkeypatch):
    """Pass 4 #6: an eviction-only or idle tick reads no host-trace byte and changes no derived row; a single-page
    append reads exactly the appended bytes, never an already-decoded one, and changes a number of rows that does
    not grow with the run's history."""
    short = live_pass_costs(tmp_path / 'short', monkeypatch, 12)
    long = live_pass_costs(tmp_path / 'long', monkeypatch, 96)
    assert short[0] == long[0] < 80                                     # rows an append changes: independent of history
    assert long[0] * 8 < long[1]                                        # against the rows a full rewrite would write
    assert short[2:] == long[2:]                                        # append and eviction rows read


def live_pass_costs(tmp_path: Path, monkeypatch, history: int) -> tuple[int, int, int, int]:
    run_dir = tmp_path / 'run'
    run, a = long_live_run(run_dir, history)
    root = tmp_path / 'evals'
    path = evaluate(run_dir, FakeBinding(), root, created_wall=1.0, state='live')
    trace = run_dir / 'actors' / a / 'host.jsonl'
    decoded = trace.stat().st_size
    before = dump(path)
    cost = PassCost(monkeypatch)

    # Idle: every trace is at its cursor, so no trace is even opened, and no derived row is written.
    evaluate(run_dir, FakeBinding(), root, after_seq=history, created_wall=1.0, state='live')
    assert cost.tails == []
    assert dump(path) == before

    # Eviction only: the custodian reclaims the oldest settled frame after it was read.
    free = iter([0])                                                    # one byte short once, then plenty
    evicted = run.store.evict_oldest_unpinned(BASE + 10**6, needed_bytes=1, max_batch=1,
                                              free_bytes_fn=lambda _path: next(free, 10**12))
    assert evicted['evicted_count'] == 1
    cost.reset()
    evaluate(run_dir, FakeBinding(), root, after_seq=history, created_wall=1.0, state='live')
    after = dump(path)
    eviction_reads = cost.rows + cost.source_rows
    assert cost.tails == []                                             # zero host-trace bytes read
    assert cost.instructions < 15 and eviction_reads < 60
    amended = [s for s in after['steps'] if s.frame_state == 'evicted']
    assert [s.seq for s in amended] == [1]                              # the evicted frame's step, amended in place
    for part in ('readings', 'events', 'metrics', 'run_facts', 'tool_calls', 'requests'):
        assert after[part] == before[part], part                        # no derived row depends on an eviction
    assert cost.changes <= 3                                            # the step row and two metadata cursors
    assert after['meta']['frame_amended_through'] == 1 and amended[0].frame_state == 'evicted'

    # One more page: only the appended bytes of the one trace that grew are decoded.
    run.step(a, 'input', [key('k')], F('in_play', 3600 + 60 * history, 'none', identity=1, fill=1))
    run.finish(close=False)
    appended = trace.stat().st_size - decoded
    cost.reset()
    evaluate(run_dir, FakeBinding(), root, after_seq=history, created_wall=1.0, state='live')
    assert cost.tails == [(decoded, appended)]                          # started at the cursor; read only the new bytes
    assert cost.instructions < 100 and cost.rows + cost.source_rows < 150
    grown = dump(path)
    assert grown['meta']['last_seq'] == history + 1
    assert [s.frame_state for s in grown['steps']][:2] == ['evicted', 'retained']
    run.store.close()
    monkeypatch.undo()
    # The rows a full rewrite writes from scratch: every step's clock reading and game time, every event, every host
    # row. An append writes the new step, its readings and the changed tail only.
    return (cost.changes, len(grown['steps']) + len(grown['readings']) + len(grown['events']) + len(grown['tool_calls'])
            + len(grown['requests']), cost.rows + cost.source_rows, eviction_reads)


def test_an_unsettled_operation_is_read_once_it_settles(tmp_path):
    run_dir = tmp_path / 'live'
    run, a, sequence = growing_run(run_dir)
    for item in sequence[:2]:
        run.step(a, *item)
    run.finish(close=False)
    root = tmp_path / 'evals'
    path = evaluate(run_dir, FakeBinding(), root, created_wall=1.0, state='live')
    assert dump(path)['meta']['last_seq'] == 2
    pending = run.step(a, *sequence[2], pending=True)
    run.step(a, *sequence[3])
    run.finish(close=False)
    evaluate(run_dir, FakeBinding(), root, after_seq=2, created_wall=1.0, state='live')
    waiting = dump(path)
    assert waiting['meta']['last_seq'] == 2 and waiting['meta']['settled_through'] == 2
    assert [s.seq for s in waiting['steps']] == [1, 2]
    run.settle(pending)
    run.finish(close=False)
    evaluate(run_dir, FakeBinding(), root, after_seq=2, created_wall=1.0, state='live')
    caught_up = dump(path)
    assert caught_up['meta']['last_seq'] == 4 and [s.source_id is not None for s in caught_up['steps']] == [True] * 4
    assert [s.decision for s in caught_up['steps']] == [0, 1, 2, 3]
    full = dump(evaluate(run_dir, FakeBinding(), tmp_path / 'full', created_wall=1.0))
    for part in ('steps', 'readings', 'events', 'metrics', 'run_facts', 'tool_calls', 'requests'):
        assert caught_up[part] == full[part], part
    run.store.close()


def test_live_steps_rebind_only_host_events_at_the_settlement_frontier(tmp_path, monkeypatch):
    run = Run(tmp_path / 'run')
    actor = run.actor()
    for index in range(300):
        run.step(actor, 'observe', request=False)
        run.host[actor].append(run.event(actor, 'tool-refused', run.wall() + 1, tool='computer_observe', reason=f'old-{index}'))
    for offset in (12, 14, 16):
        run.host[actor].append(run.event(actor, 'tool-refused', run.wall() + offset, tool='computer_observe',
                                         reason=f'pending-{offset}'))
    run.finish(close=False)
    root = tmp_path / 'evaluations'
    path = evaluate(run.directory, FakeBinding(), root, state='live')
    evaluate(run.directory, FakeBinding(), root, state='live', after_seq=256)
    indexed = {e['payload']['reason']: (e['id'], e['seq_start']) for e in events_of(path, 'tool_refused')}
    assert indexed['pending-12'][1] == indexed['pending-16'][1] == 300
    pending = run.step(actor, 'observe', pending=True, request=False)
    run.step(actor, 'observe', request=False)
    run.settle(pending)
    with monkeypatch.context() as patch:
        cost = PassCost(patch)
        evaluate(run.directory, FakeBinding(), root, state='live', after_seq=300)
        assert cost.tails == [] and cost.rows < 100 and cost.instructions < 100
    found = {e['payload']['reason']: (e['id'], e['seq_start']) for e in events_of(path, 'tool_refused')}
    assert len(found) == len(indexed)
    assert {key: value for key, value in found.items() if key.startswith('old-')} == {
        key: value for key, value in indexed.items() if key.startswith('old-')}
    assert [found[f'pending-{offset}'] for offset in (12, 14, 16)] == [
        (indexed[f'pending-{offset}'][0], 301) for offset in (12, 14, 16)]
    run.base -= 3000
    run.step(actor, 'observe', request=False)
    with monkeypatch.context() as patch:
        cost = PassCost(patch)
        evaluate(run.directory, FakeBinding(), root, state='live', after_seq=302)
        assert cost.tails == [] and cost.rows < 100 and cost.instructions < 100
    assert {e['payload']['reason']: (e['id'], e['seq_start']) for e in events_of(path, 'tool_refused')} == found
    run.store.close()


@pytest.mark.parametrize('restart', ['clock', 'identity', 'identity_with_interleaved_clock', 'identity_then_clock_reset'])
def test_a_live_episode_confirmation_across_pages_retains_the_candidate_rungs(tmp_path, restart):
    from contextlib import closing

    run = Run(tmp_path / 'run', hosts=False)
    actor = run.actor()
    first, candidate = (3600, 10_000) if restart == 'identity' else (200_000, 100)
    if restart == 'identity_then_clock_reset':
        first, candidate = 300_000, 200_000
    new_identity = 1 if restart == 'clock' else 2
    for clock, who, ate in ((first, 1, False), (first + 60, 1, False), (candidate, new_identity, True)):
        run.step(actor, 'input', [key('j')], F('in_play', clock, identity=who, ate=ate))
    run.finish(close=False)
    root = tmp_path / 'live'
    path = evaluate(run.directory, FakeBinding(), root, state='live')
    assert not events_of(path, 'episode')
    between = {'identity_with_interleaved_clock': (201_000,), 'identity_then_clock_reset': (100, 160)}.get(restart, (None,))
    for clock in between:
        run.step(actor, 'input', [key('j')], F('in_play', clock))
    run.finish(close=False)
    evaluate(run.directory, FakeBinding(), root, after_seq=3, state='live')
    confirmation = 220 if restart == 'identity_then_clock_reset' else candidate + 60
    run.step(actor, 'input', [key('j')], F('in_play', confirmation, identity=new_identity))
    run.finish(close=False)
    evaluate(run.directory, FakeBinding(), root, after_seq=3 + len(between), state='live')
    final = evaluate(run.directory, FakeBinding(), tmp_path / 'final')
    with closing(open_readonly(path)) as live_db, closing(open_readonly(final)) as final_db:
        assert read_steps(live_db) == read_steps(final_db)
        assert read_readings(live_db) == read_readings(final_db)
        assert read_metrics(live_db) == read_metrics(final_db)

    def event_values(record, kind):
        return sorted(json.dumps({key: value for key, value in event.items() if key != 'id'}, sort_keys=True)
                      for event in events_of(record, kind))

    for kind in ('episode', 'milestone', 'long_activity'):
        assert event_values(path, kind) == event_values(final, kind)
    run.store.close()


# ---------------------------------------------------------------------------------------------
# The plausibility guard.

def test_implausible_jump_is_marked_in_the_record(tmp_path):
    def build(directory):
        run = Run(directory)
        a = run.actor()
        for t in (3600, 3660, 90000, 3720, 3780):  # one wild reading, then back on track
            run.step(a, 'input', [key('j')], F('in_play', t, 'none', fill=t % 200))
        run.finish()
        return directory
    path = run_and_evaluate(tmp_path, build)
    connection = open_readonly(path)
    clock = {r.seq: r for r in read_readings(connection) if r.reader == 'core.game_time'}
    assert clock[3].abstain == 'implausible_jump' and clock[3].value is None
    assert [r.value for r in clock.values()] == [3600, 3660, None, 3720, 3780]
    assert [s.game_time for s in read_steps(connection)] == [3600, 3660, None, 3720, 3780]
    connection.close()


# ---------------------------------------------------------------------------------------------
# Events.

def test_mode_vital_threat_long_activity_milestone_and_death_events(tmp_path):
    path = run_and_evaluate(tmp_path)
    events = events_of(path)
    by_kind = lambda kind: [e for e in events if e['kind'] == kind]  # noqa: E731
    assert [(e['seq_start'], e['payload']['previous'], e['payload']['mode']) for e in by_kind('mode_change')] == [
        (2, 'loading', 'menu'), (3, 'menu', 'in_play'), (14, 'in_play', 'dead')]
    assert all(e['source'] == 'reader' for e in by_kind('mode_change'))
    long = by_kind('long_activity')
    assert len(long) == 1 and (long[0]['seq_start'], long[0]['seq_end']) == (9, 10)
    assert long[0]['payload']['seconds'] == 1900
    vitals = by_kind('vital_change')
    assert len(vitals) == 1 and vitals[0]['seq_start'] == 9 and vitals[0]['payload']['critical'] is True
    assert vitals[0]['confidence'] == pytest.approx(0.9)  # the weakest legible reading on the frame
    assert [(e['seq_start'], e['payload']['previous'], e['payload']['threat']) for e in by_kind('threat_change')] == [
        (9, 'none', 'low'), (10, 'low', 'high')]
    milestones = {e['payload']['rung']: e for e in by_kind('milestone')}
    assert set(milestones) == {'play', 'ate'}  # the human rung is never fired by a reader
    assert milestones['play']['seq_start'] == 3 and milestones['play']['payload']['decisions_to_reach'] == 0
    assert milestones['ate']['seq_start'] == 11 and milestones['ate']['payload']['decisions_to_reach'] == 8
    assert milestones['ate']['payload']['clocks'] == dict(wall=BASE + 110, decision=10, tokens=2150 * 11 + 39000,
        dollars=pytest.approx(0.11), game_time=5960)
    death = by_kind('death')
    assert len(death) == 1 and death[0]['seq_start'] == 14 and death[0]['payload']['cause'] == 'combat'
    assert death[0]['source'] == 'reader' and death[0]['confidence'] == pytest.approx(0.7)
    for event in events:
        assert event['source'] in ('harness', 'reader', 'derived', 'player_claim', 'human')
        assert event['confidence'] is None or 0 <= event['confidence'] <= 1


def test_ineffective_repeat_needs_three_same_inputs_with_an_unchanged_map(tmp_path):
    path = run_and_evaluate(tmp_path)
    stuck = events_of(path, 'ineffective_repeat')
    assert len(stuck) == 1
    assert (stuck[0]['seq_start'], stuck[0]['seq_end']) == (6, 8)
    assert stuck[0]['payload'] == dict(key='h', inputs=3, max_change=0.0)

    def build(directory):
        run = Run(directory)
        a = run.actor()
        run.step(a, 'input', [key('h')], F('in_play', 3600, fill=1))
        run.step(a, 'input', [key('h')], F('in_play', 3660, fill=1))
        run.step(a, 'input', [key('j')], F('in_play', 3720, fill=1))  # a different key breaks the run
        run.step(a, 'input', [key('h')], F('in_play', 3780, fill=1))
        run.step(a, 'input', [key('h'), key('h')], F('in_play', 3840, fill=1))  # not a single movement input
        run.step(a, 'input', [key('h')], F('in_play', 3900, fill=1))
        run.step(a, 'input', [dict(type='key', key='h', modifiers=['CTRL'])], F('in_play', 3960, fill=1))
        run.finish()
        return directory
    assert events_of(run_and_evaluate(tmp_path / 'other', build), 'ineffective_repeat') == []


def test_frame_progress_and_mode_runs_use_distinct_evidence(tmp_path):
    run = Run(tmp_path / 'run')
    actor = run.actor()
    packet = [key('ESC')]
    run.step(actor, 'observe', [], F('menu', fill=20))
    for _ in range(3):
        run.step(actor, 'input', packet, F('menu', fill=20))
    for index in range(8):
        run.step(actor, 'input', packet, F('in_play', 3600 + index % 2, fill=30 + index % 2))
    for index in range(16):
        run.step(actor, 'input', packet, F('ui', 3610 + index, fill=index))
    run.host[actor].append(run.event(actor, 'tail-notice', kinds=['stall-detected']))
    run.finish()
    path = evaluate(run.directory, FakeBinding(), tmp_path / 'evals')
    metrics = metrics_of(path)
    assert metrics['no_effect.longest'].value == 3
    assert metrics['no_effect.count'].value == 1
    assert metrics['no_effect.count'].denominator == 27
    assert metrics['loop.longest'].value == 8 and metrics['loop.count'].value == 1
    assert metrics['host.stall_notices'].value == 1
    assert metrics['mode.out_of_play_run', 'p50'].value == 3
    assert metrics['mode.out_of_play_run', 'p95'].value == metrics['mode.out_of_play_run', 'max'].value == 16
    assert [event['payload'] for event in events_of(path, 'no_effect')] == [dict(decisions=3)]
    assert [event['payload'] for event in events_of(path, 'loop')] == [dict(decisions=8)]


@pytest.mark.parametrize(('frames', 'no_effect', 'loops'), [
    ([0] * 8 + [1] * 8, 2, 0),
    ([0, 0, 1, 1, 0, 0, 0, 0], 1, 0),
    ([0, 1] * 4, 0, 1),
    ([0, 0, 1, 1, 0, 0, 1, 1], 0, 1),
])
def test_only_repeated_frame_transitions_count_as_loops(tmp_path, frames, no_effect, loops):
    run = Run(tmp_path / 'run', hosts=False)
    actor = run.actor()
    for fill in frames:
        run.step(actor, 'input', [key('ESC')], F('in_play', 3600, fill=fill))
    run.finish()
    path = evaluate(run.directory, FakeBinding(), tmp_path / 'records')
    metrics = metrics_of(path)
    assert metrics['no_effect.count'].value == no_effect
    assert metrics['loop.count'].value == loops
    assert len(events_of(path, 'loop')) == loops


@pytest.mark.parametrize(('mode', 'threat', 'count', 'message'), [
    ('in_paly', None, None, 'unknown mode'),
    ('in_play', 'severe', 1, 'unknown threat bucket'),
    ('in_play', 'low', -1, 'nonnegative integer'),
])
def test_frame_reading_rejects_invalid_mode_and_threat(mode, threat, count, message):
    with pytest.raises(ValueError, match=message):
        FrameReading(mode, None, None, (), threat, count, False, ())


def test_custody_stop_handoff_and_host_events(tmp_path):
    def build(directory):
        run = Run(directory)
        a = run.actor()
        run.step(a, 'input', [key('j')], F('in_play', 3600, fill=1))
        run.step(a, 'input', [key('j')], F('in_play', 3660, fill=2), receipt='partial')
        context = run.context(a, [])
        run.step(a, 'handoff', None, None, status='sealed', handoff=dict(schema='player-handoff/1', operation_id='x',
            session=SESSION, actor_id=a, context_id=context, context_sha256='b' * 64, sealed_wall=BASE, grants_authority=False))
        run.host[a].append(run.event(a, 'control-accepted', iso(BASE + 35), control_id='c' * 32, control_type='orderly_stop'))
        run.host[a].append(run.event(a, 'tool-refused', iso(BASE + 36), request_id='request-1', tool_call_id='x',
            tool='computer_input', reason='orderly-stop', dispatched=False, delivery='undelivered'))
        run.host[a].append(run.event(a, 'context-image-projection', iso(BASE + 37), request_id='request-3',
            projection_ms=1.0, input_images=9, omitted_images=3, retained_images=6, blocked=True))
        run.host[a].append(run.event(a, 'context-image-projection', iso(BASE + 38), request_id='request-3',
            projection_ms=1.0, input_images=4, omitted_images=0, retained_images=4))
        run.finish()
        return directory
    path = run_and_evaluate(tmp_path, build)
    stops = events_of(path, 'custody_stop')
    # An accepted orderly stop is a run_end, never a custody stop; only a settled partial delivery is
    # (an unknown delivery never settles, so it is never read).
    assert [(e['payload']['cause'], e['source'], e['confidence']) for e in stops] == [('partial', 'harness', None)]
    assert stops[0]['seq_start'] == 2
    ends = events_of(path, 'run_end')
    assert [(e['payload']['reason'], e['payload']['orderly_stop'], e['source']) for e in ends] == [('orderly_stop', True, 'harness')]
    handoff = events_of(path, 'handoff')
    assert len(handoff) == 1 and handoff[0]['payload']['context_sha256'] == 'b' * 64 and handoff[0]['seq_start'] == 3
    refused = events_of(path, 'tool_refused')
    assert [e['payload'] for e in refused] == [dict(actor=refused[0]['payload']['actor'], tool='computer_input',
        reason='orderly-stop', delivery='undelivered')]
    evictions = events_of(path, 'context_eviction')
    assert len(evictions) == 1  # only the projection that omitted images or blocked
    assert evictions[0]['payload'] == dict(actor=evictions[0]['payload']['actor'], omitted_images=3, retained_images=6, blocked=True)
    assert evictions[0]['source'] == 'harness' and evictions[0]['confidence'] is None
    metrics = metrics_of(path)
    # A custody stop is its own boolean; it never enters the receipt rate.
    assert metrics['custody.uncertain_receipts'].value == pytest.approx(0.5)
    assert (metrics['custody.uncertain_receipts'].count, metrics['custody.uncertain_receipts'].denominator) == (1, 2)
    assert metrics['custody.stopped'].value is True and metrics['custody.stopped'].count == 1


def record_doc(kind: str = 'work') -> dict:
    return dict(schema='player-record/1', kind=kind, text='note', data={}, sources=[], supports=[], supersedes=None,
        applicability=None, program_id=None)


def memory_scenario(directory: Path) -> Path:
    """Two actors: memory writes/reads, programs, a handoff with carried context and a resume."""
    run = Run(directory, historical=True)
    memory_path = directory.parent / 'memory.sqlite3'
    first, second, third = '1'*32, '2'*32, '3'*32
    write_memory(memory_path, [dict(record_doc(kind), id=identity, actor_id=actor, created_wall=BASE)
        for identity, actor, kind in ((first, 'actor-a', 'work'), (second, 'actor-a', 'decision'), (third, 'actor-b', 'claim'))],
        [dict(id='prog-old', actor_id='actor-prior', created_wall=1.0, sha256='0'*64)])
    a = run.actor(f'{1:032x}')
    run.step(a, 'input', [key('j')], F('in_play', 3600, fill=1))
    run.call(a, 'player_memory_append', dict(record=record_doc()), dict(id=first, kind='work', supports=[], sources=['s1']))
    run.call(a, 'player_memory_append', dict(record=record_doc()), dict(id=second, kind='decision', supports=[first], sources=[]))
    run.call(a, 'player_memory_append', dict(record=record_doc()), dict(id='broken'), error=True)  # failed writes do not count
    run.step(a, 'input', [key('j')], F('in_play', 3660, fill=2))
    run.call(a, 'player_program_save', dict(program={}), dict(id='prog-new', parent_id=None))
    run.call(a, 'player_program_run', dict(program_id='prog-new'), dict(program_id='prog-new', status='done', run_id='r1'))
    for index in range(7):  # the last six calls of this actor start after the last write
        run.step(a, 'input', [key('j')], F('in_play', 3720 + 60 * index, fill=3 + index))
    run.call(a, 'player_memory_append', dict(record=record_doc()), dict(id=third, kind='claim', supports=[], sources=[]))
    context = run.context(a, [first])
    run.step(a, 'handoff', None, None, status='sealed', handoff=dict(schema='player-handoff/1', operation_id='x',
        session=SESSION, actor_id=a, context_id=context, context_sha256='c' * 64, sealed_wall=BASE, grants_authority=False))
    run.host[a].append(run.event(a, 'context-estimate', iso(BASE + 99), request_id='request-10', tokens=8000))
    b = run.actor(f'{2:032x}')
    run.host[b].append(run.event(b, 'context-estimate', iso(BASE + 101), request_id='request-11', tokens=2000))
    run.step(b, 'input', [key('j')], F('in_play', 4200, fill=20))  # one action: not yet a resume
    run.call(b, 'player_memory_read', dict(record_id=first), dict(id=first, kind='work'))  # carried: not beyond carry
    run.call(b, 'player_memory_query', dict(), dict(schema='player-query/1', records=[dict(id=first), dict(id=second), dict(id=third)]))
    run.call(b, 'player_memory_context', dict(ids=[second]), dict(schema='player-context/1', records=[dict(id=second)], programs=[]))
    run.call(b, 'player_program_run', dict(program_id='prog-new'), dict(program_id='prog-new', status='yield', run_id='r2'))
    run.call(b, 'player_program_run', dict(program_id='prog-old'), dict(program_id='prog-old', status='done', run_id='r3'))
    run.step(b, 'input', [key('h'), key('j'), key('k')], F('in_play', 4260, fill=21))  # three actions and a changed frame
    run.finish(memory=memory_path)
    return directory


def test_memory_program_and_handoff_events_and_metrics(tmp_path, legacy_player_archive):
    path = evaluate_historical(memory_scenario(tmp_path / 'run'), FakeBinding(), tmp_path / 'evals')
    writes = events_of(path, 'memory_write')
    assert [e['payload']['record_kind'] for e in writes] == ['work', 'decision', 'claim']
    assert all(e['source'] == 'player_claim' and e['confidence'] is None for e in writes)
    reads = events_of(path, 'memory_read')
    assert [e['payload']['tool'] for e in reads] == ['player_memory_read', 'player_memory_query', 'player_memory_context']
    assert [len(e['payload']['record_ids']) for e in reads] == [1, 3, 1]
    assert reads[0]['payload']['record_ids'] == [writes[0]['payload']['record_id']]
    assert [e['payload']['program_id'] for e in events_of(path, 'program_save')] == ['prog-new']
    runs = events_of(path, 'program_run')
    assert [(e['payload']['program_id'], e['payload']['status'], e['payload']['reused']) for e in runs] == [
        ('prog-new', 'done', False), ('prog-new', 'yield', True), ('prog-old', 'done', True)]
    assert runs[2]['payload']['author'] == 'actor-prior'  # from the memory store, not this run
    metrics = metrics_of(path)
    assert metrics['memory.writes'].value == 3 and metrics['memory.writes'].count == 3
    assert metrics['memory.reads'].value == 3
    assert 'knowledge.reads' not in metrics
    # Reads returned first, second and third; the carry from actor 1 is just the first record.
    carry = metrics['memory.retrieved_beyond_carry']
    assert (carry.count, carry.denominator, carry.value) == (2, 3, pytest.approx(2 / 3)) and carry.missing is None
    # Actor 1 made 16 tool calls; its third write is call 14, inside the last six. The first two are not.
    late = metrics['memory.late_write_share']
    assert late.denominator == 3 and late.count == 1 and late.value == pytest.approx(1 / 3)
    assert metrics['programs.saved'].value == 1 and metrics['programs.runs'].value == 3
    assert metrics['programs.reused'].value == 2
    assert [metrics['programs.outcomes', s].value for s in ('done', 'yield')] == [2, 1]
    assert metrics['programs.outcomes', 'done'].denominator == 3 and 'programs.outcomes' not in metrics
    assert [metrics['memory.records', k].value for k in ('claim', 'decision', 'work')] == [1, 1, 1]
    resume = metrics['handoff.decisions_to_resume']
    assert resume.denominator == 1 and resume.count == 1 and resume.value == dict(value=2, excluded=0)
    assert metrics['handoff.decisions_to_resume', '0'].value == 2  # per-handoff values are keyed by index
    ratio = metrics['handoff.carry_ratio']
    assert ratio.count == 1 and ratio.value['value'] == pytest.approx(0.25) and ratio.missing is None
    assert metrics['handoff.carry_ratio', '0'].value == pytest.approx(0.25)


def test_knowledge_metrics_missing_without_a_host_trace(tmp_path):
    def build(directory):
        run = Run(directory, hosts=False)
        a = run.actor()
        run.step(a, 'input', [key('j')], F('in_play', 3600, fill=1))
        run.finish()
        return directory
    metrics = metrics_of(run_and_evaluate(tmp_path, build))
    assert metrics['knowledge.reads'].value is None and metrics['knowledge.reads'].missing == 'no_host_requests'
    for name, denominator in [('knowledge.deliveries', None), ('context.uncovered_cuts', 0),
                             ('source.ancestor_reads', None)]:
        row = metrics[name]
        assert (row.value, row.count, row.denominator, row.missing) == (None, 0, denominator, 'no_host_requests')
    assert metrics['host.dollars_per_decision'].missing == 'no_host_requests'
    assert metrics['pace.dollars_per_game_hour'].missing == 'no_host_requests'
    assert metrics['host.retry_share'].value['value'] is None


def test_current_knowledge_and_context_metrics(tmp_path):
    run = Run(tmp_path / 'run')
    actor = run.actor()
    request = run.request(actor)
    for kind, outcome in [('briefing', 'delivered'), ('update', 'delivered'), ('update', 'empty-suppressed'),
                          ('update', 'refused')]:
        run.host[actor].append(run.event(actor, 'knowledge-delivery', kind=kind, outcome=outcome, version='v1'))
    run.host[actor].append(run.event(actor, 'knowledge-undelivered', kind='update', version='v2', reason='actor-ended'))
    for outcome, uncovered in [('cut', 0), ('cut', 2), ('held-back', 8)]:
        run.host[actor].append(run.event(actor, 'context-cut', outcome=outcome, uncovered_turns=uncovered))
    for tool in ('player_knowledge_read', 'player_knowledge_query'):
        run.call(actor, tool, {}, {})
    run.call(actor, 'player_knowledge_read', {}, {}, error=True)
    # Only an origin whose scope is an ancestor session counts; the capturing actor is not the reader. A retired
    # `player-source-read/2` result fails the live trace reader outright (tests/test_trace_projection.py).
    for schema, clickable, origin in [
        ('player-source-read/3', False, dict(session='a' * 32, actor='actor-2', op_seq=1, scope='ancestor-session')),
        ('player-source-read/3', True, dict(session='b' * 32, actor='actor-1', op_seq=4, scope='current-session')),
        ('player-source-read/3', True, dict(session='b' * 32, actor='actor-2', op_seq=1, scope='current-session')),
        ('player-source-read/3', False, None),
    ]:
        run.call(actor, 'player_source', {}, dict(schema=schema, clickable=clickable, origin=origin))
    run.host[actor].append(run.event(actor, 'tool-refused', tool='player_source', request_id=request, tool_call_id='refused'))
    path = evaluate(run.finish(), FakeBinding(), tmp_path / 'evals')
    metrics = metrics_of(path)
    expected = {
        'knowledge.reads': (2, 2, None),
        'knowledge.deliveries': (3, 3, 5),
        ('knowledge.deliveries', 'delivered'): (2, 2, 5),
        ('knowledge.deliveries', 'empty-suppressed'): (1, 1, 5),
        ('knowledge.deliveries', 'refused'): (1, 1, 5),
        ('knowledge.deliveries', 'undelivered'): (1, 1, 5),
        'context.uncovered_cuts': (1, 1, 2),
        'source.ancestor_reads': (1, 1, 5),
    }
    for name, values in expected.items():
        row = metrics[name]
        assert (row.value, row.count, row.denominator) == values and row.missing is None
    assert all(not row.name.startswith(('memory.', 'programs.')) for row in metrics.values())
    assert [event['payload']['tool'] for event in events_of(path, 'memory_read')] == [
        'player_knowledge_read', 'player_knowledge_query']


def test_uncovered_cuts_distinguishes_missing_field_and_opening_knowledge_refuses_symlinks(tmp_path):
    run = Run(tmp_path / 'run')
    actor = run.actor()
    run.request(actor)
    run.host[actor].append(run.event(actor, 'context-cut', outcome='cut'))
    directory = run.finish()
    outside = tmp_path / 'outside.json'
    outside.write_text(json.dumps(dict(schema='delivered-knowledge/5', version='v99')))
    (directory / 'delivered-knowledge.json').symlink_to(outside)
    path = evaluate(directory, FakeBinding(), tmp_path / 'evals')
    metrics = metrics_of(path)
    cut_row = metrics['context.uncovered_cuts']
    assert (cut_row.value, cut_row.count, cut_row.denominator, cut_row.missing) == (None, 0, 0, 'unrecorded_uncovered_turns')
    with open_readonly(path) as connection:
        assert read_run_facts(connection)['opening_knowledge_version'] is None
    # Malformed snapshot or bare schema prefix also leaves opening version unknown rather than aborting live evaluation.
    (directory / 'delivered-knowledge.json').unlink()
    (directory / 'delivered-knowledge.json').write_text('{broken')
    live_path = evaluate(directory, FakeBinding(), tmp_path / 'live-evals', state='live')
    with open_readonly(live_path) as connection:
        assert read_run_facts(connection)['opening_knowledge_version'] is None
    (directory / 'delivered-knowledge.json').write_text(json.dumps(dict(schema='delivered-knowledge/', version='v99')))
    live_path = evaluate(directory, FakeBinding(), tmp_path / 'live-evals-2', state='live')
    with open_readonly(live_path) as connection:
        assert read_run_facts(connection)['opening_knowledge_version'] is None
    # Mixed cuts (one with uncovered_turns=0, one missing) keep denominator=1 and still report unrecorded_uncovered_turns.
    mixed = Run(tmp_path / 'mixed-cuts')
    ma = mixed.actor()
    mixed.request(ma)
    mixed.host[ma].append(mixed.event(ma, 'context-cut', outcome='cut', uncovered_turns=0))
    mixed.host[ma].append(mixed.event(ma, 'context-cut', outcome='cut'))
    mixed_row = metrics_of(evaluate(mixed.finish(), FakeBinding(), tmp_path / 'mixed-evals'))['context.uncovered_cuts']
    assert (mixed_row.value, mixed_row.count, mixed_row.denominator, mixed_row.missing) == (0, 0, 1, 'unrecorded_uncovered_turns')


# ---------------------------------------------------------------------------------------------
# Metrics: denominator and missing rule for each row of the table.

def test_every_metric_row_is_present_with_count_and_denominator(tmp_path):
    metrics = metrics_of(run_and_evaluate(tmp_path))
    expected = {'survival.game_hours', 'pace.routine_seconds_per_decision', 'pace.long_activities',
        'pace.dollars_per_game_hour', 'mode.out_of_play_share', 'mode.ui_share', 'mode.interruption_share',
        'no_effect.longest', 'no_effect.count',
        'input.actions_per_call', 'input.unseen_action_share', 'input.frame_unchanged_rate',
        'custody.uncertain_receipts', 'custody.stopped', 'knowledge.reads', 'knowledge.deliveries',
        'context.uncovered_cuts', 'source.ancestor_reads',
        'handoff.decisions_to_resume', 'handoff.carry_ratio', 'host.dollars_per_decision', 'host.cache_write_share',
        'host.large_rewrite_share', 'host.retry_share', 'needs.severe_share', 'ladder.reached',
        'lineage.continuity', 'run.infrastructure_loss'}
    assert expected <= set(metrics)
    for name, denominator, missing in [('knowledge.deliveries', None, None),
                                       ('context.uncovered_cuts', 0, 'no_cuts'),
                                       ('source.ancestor_reads', None, 'no_source_reads')]:
        row = metrics[name]
        assert (row.value, row.count, row.denominator, row.missing) == (0, 0, denominator, missing)
    keyed = {n: {k for item in metrics if isinstance(item, tuple) for name, k in [item] if name == n}
        for n in ('reader.coverage', 'host.latency', 'tools.calls')}
    assert keyed['reader.coverage'] >= {'core.frame', 'clock', 'mode', 'core.game_time', 'core.map_change'}
    assert keyed['host.latency'] == {'response.p50', 'response.p95', 'first_chunk.p50', 'first_chunk.p95'}
    assert {'computer_input', 'player_source+zoom'} <= keyed['tools.calls']
    assert all(row.version in (1, 2) for row in metrics.values())


def test_survival_pace_and_cost_metrics(tmp_path):
    metrics = metrics_of(run_and_evaluate(tmp_path))
    survival = metrics['survival.game_hours']
    assert survival.value['outcome'] == 'died' and survival.value['hours'] == pytest.approx(2540 / 3600)
    assert survival.denominator is None and survival.count == 12
    routine = metrics['pace.routine_seconds_per_decision']
    assert routine.value == 60 and routine.count == routine.denominator == 10 and routine.missing is None
    assert metrics['pace.long_activities'].value == dict(count=1, total_game_seconds=1900)
    hours = 2540 / 3600
    dollars = metrics['pace.dollars_per_game_hour']
    assert dollars.value == pytest.approx(0.11 / hours) and dollars.denominator == pytest.approx(hours)
    per = metrics['host.dollars_per_decision']
    assert per.value['value'] == pytest.approx(0.14 / 13) and per.denominator == 13 and per.value['excluded'] == 0
    cache = metrics['host.cache_write_share']
    assert cache.value == pytest.approx(0.4) and cache.denominator == pytest.approx(0.14)
    large = metrics['host.large_rewrite_share']
    assert large.value == pytest.approx(1 / 14) and large.count == 1
    for series, expected in (('response', 200), ('first_chunk', 100)):
        for percentile in ('p50', 'p95'):
            latency = metrics['host.latency', f'{series}.{percentile}']
            assert latency.value == expected and latency.count == 14 and latency.denominator == 14
    retry = metrics['host.retry_share']
    assert retry.value['value'] == 0 and retry.count == 0 and retry.denominator == 14


def test_large_rewrite_attribution_preserves_aggregate_and_exposes_unknowns(tmp_path):
    run = Run(tmp_path / 'run')
    actor = run.actor()
    trace = run.host[actor]
    baseline = run.request(actor, run.usage(cache_write=30_000))
    trace.append(run.event(actor, 'context-manifest', request_id=baseline, base_request_id=None))
    evicted = run.request(actor, run.usage(cache_write=30_001))
    trace.append(run.event(actor, 'context-manifest', request_id=evicted, base_request_id=baseline, omitted_image_indexes=[6]))
    held = run.request(actor, run.usage(cache_write=31_000))
    trace.append(run.event(actor, 'context-cut', request_id=held, outcome='held-back'))
    trace.append(run.event(actor, 'context-manifest', request_id=held, base_request_id=evicted))
    trace.append(run.event(actor, 'context-cut', request_id='request-4', outcome='cut', uncovered_turns=0))
    cut = run.request(actor, run.usage(cache_write=31_000))
    trace.append(run.event(actor, 'context-manifest', request_id=cut, base_request_id=held, omitted_image_indexes=[7, 8]))
    trace.append(run.event(actor, 'provider-retry', stage='started', request_id='request-5', previous_request_id=cut))
    run.request(actor, run.usage(cache_write=31_000))
    trace[-4]['logical_request_id'] = cut
    run.request(actor, run.usage(cache_write=31_000))
    projected = run.request(actor)
    trace.append(run.event(actor, 'context-image-projection', request_id=projected, omitted_images=0))
    projected_next = run.request(actor, run.usage(cache_write=31_000))
    trace.append(run.event(actor, 'context-image-projection', request_id=projected_next, omitted_images=2))
    metrics = metrics_of(evaluate(run.finish(), FakeBinding(), tmp_path / 'evals'))
    aggregate = metrics['host.large_rewrite_share']
    assert aggregate.count == 6
    assert aggregate.value == pytest.approx(6 / 8)
    for cause, expected in [('cut', 2), ('eviction', 2), ('unknown', 2)]:
        row = metrics['host.large_rewrite_share_by_cause', cause]
        assert row.count == expected
        assert row.denominator == aggregate.denominator
        assert row.value == pytest.approx(expected / 8)


def test_large_rewrite_attribution_resets_per_actor_and_handles_unknown_base_fallback(tmp_path):
    run = Run(tmp_path / 'run')
    a1 = run.actor()
    t1 = run.host[a1]
    r1 = run.request(a1, run.usage(cache_write=10_000))
    t1.append(run.event(a1, 'context-manifest', request_id=r1, base_request_id=None, omitted_image_indexes=[1, 2]))
    # Unknown base_request_id leaves manifest omissions None, falling back to projection counts (0 -> 2 => eviction).
    r2 = run.request(a1, run.usage(cache_write=10_000))
    t1.append(run.event(a1, 'context-image-projection', request_id=r2, omitted_images=0))
    t1.append(run.event(a1, 'context-manifest', request_id=r2, base_request_id='missing-req'))
    r3 = run.request(a1, run.usage(cache_write=31_000))
    t1.append(run.event(a1, 'context-image-projection', request_id=r3, omitted_images=2))
    t1.append(run.event(a1, 'context-manifest', request_id=r3, base_request_id='missing-req'))
    # Second actor starts fresh at 0 omissions, so a first-request cold-start rewrite is `unknown` (not affected by a1).
    a2 = run.actor()
    t2 = run.host[a2]
    b1 = run.request(a2, run.usage(cache_write=31_000))
    t2.append(run.event(a2, 'context-manifest', request_id=b1, base_request_id=None))
    # Cut emitted later in the trace still attributes by request_id.
    b2 = run.request(a2, run.usage(cache_write=31_000))
    t2.append(run.event(a2, 'context-cut', request_id=b2, outcome='cut', uncovered_turns=0))
    metrics = metrics_of(evaluate(run.finish(), FakeBinding(), tmp_path / 'evals'))
    assert metrics['host.large_rewrite_share'].count == 3
    assert metrics['host.large_rewrite_share_by_cause', 'eviction'].count == 1
    assert metrics['host.large_rewrite_share_by_cause', 'unknown'].count == 1
    assert metrics['host.large_rewrite_share_by_cause', 'cut'].count == 1


@pytest.mark.parametrize('bad_event', ['request-start', 'response-complete'])
def test_live_evaluation_rejects_reflection_attempts(tmp_path, bad_event):
    run = Run(tmp_path/'run')
    actor = run.actor()
    run.step(actor, 'input', [key('j')], F('in_play', 3600))
    run.host[actor].append(run.event(actor, bad_event, request_id='request-7', purpose='reflection'))
    run.finish()
    with pytest.raises(EvaluationError, match='invalid attempt purpose'):
        evaluate(run.directory, FakeBinding(), tmp_path/'records')


def test_pace_routine_is_missing_with_fewer_than_five_intervals(tmp_path):
    def build(directory):
        run = Run(directory)
        a = run.actor()
        for index, t in enumerate((3600, 3660, 3720, 3780, 3840)):  # four pairs
            run.step(a, 'input', [key('j')], F('in_play', t, fill=index))
        run.finish()
        return directory
    routine = metrics_of(run_and_evaluate(tmp_path, build))['pace.routine_seconds_per_decision']
    assert routine.value is None and routine.missing == 'insufficient' and routine.count == 4


def test_mode_input_and_needs_metrics(tmp_path):
    metrics = metrics_of(run_and_evaluate(tmp_path))
    mode = metrics['mode.out_of_play_share']
    # The opening observe precedes any input (decision 0), so it is no decision; the menu input is the one setup decision.
    assert mode.value == dict(value=pytest.approx(1 / 12), excluded=0, setup_decisions=1)
    assert (mode.count, mode.denominator, mode.missing) == (1, 12, None)
    # The one out-of-play decision is the death screen: an interruption, not a game screen.
    assert (metrics['mode.ui_share'].count, metrics['mode.interruption_share'].count) == (0, 1)
    assert metrics['no_effect.longest'].value == 0 and metrics['no_effect.count'].value == 0
    apc = metrics['input.actions_per_call']
    assert apc.value == pytest.approx(15 / 13) and (apc.count, apc.denominator) == (15, 13)
    unseen = metrics['input.unseen_action_share']
    assert unseen.value == pytest.approx(2 / 15) and unseen.denominator == 15
    unchanged = metrics['input.frame_unchanged_rate']
    assert unchanged.value == dict(value=0.0, excluded=0) and (unchanged.count, unchanged.denominator) == (0, 13)
    needs = metrics['needs.severe_share']
    assert needs.value == dict(value=pytest.approx(5 / 11), excluded=0) and (needs.count, needs.denominator) == (5, 11)
    uncertain = metrics['custody.uncertain_receipts']
    assert uncertain.value == 0 and uncertain.denominator == 14 and uncertain.count == 0
    assert metrics['custody.stopped'].value is False


def test_abstentions_and_missing_captures_are_excluded_and_counted(tmp_path):
    def build(directory):
        run = Run(directory)
        a = run.actor()
        run.step(a, 'input', [key('j')], F('in_play', 3600, fill=1))
        run.step(a, 'input', [key('j')], F('unknown', fill=2))             # no legible mode: abstains
        run.step(a, 'input', [key('j')], F('in_play', 3660, fill=3))
        run.step(a, 'input', [key('j')], F('in_play', 3720, fill=3), usage={})  # same fill but time differs: still changed
        run.step(a, 'input', [key('j')], None, status='partial', receipt='partial')  # no capture
        run.step(a, 'input', [key('j')], F('in_play', 3720, fill=3))
        run.step(a, 'input', [key('j')], F('in_play', 3720, fill=3))       # byte-identical capture: unchanged
        run.finish()
        return directory
    metrics = metrics_of(run_and_evaluate(tmp_path, build))
    mode = metrics['mode.out_of_play_share']
    assert mode.missing == 'abstentions_excluded' and mode.value['excluded'] == 1 and mode.value['value'] == 0
    rate = metrics['input.frame_unchanged_rate']
    # excluded and counted: the first input (no earlier capture) and the one with no capture at all
    assert rate.missing == 'no_capture_excluded' and rate.value['excluded'] == 2
    # the capture after the missing one is compared with the last real capture; two are byte-identical
    assert (rate.count, rate.denominator) == (2, 5) and rate.value['value'] == pytest.approx(0.4)
    per = metrics['host.dollars_per_decision']
    assert per.denominator == 6  # the partial input never completed
    assert per.missing == 'missing_usage_excluded' and per.value['excluded'] == 1
    coverage = metrics['reader.coverage', 'core.frame']
    assert coverage.denominator == 6 and coverage.count == 6  # six captures; the unknown frame is still a legible frame
    assert metrics['reader.coverage', 'clock'].count == 5  # the unknown-mode frame carries no time
    uncertain = metrics['custody.uncertain_receipts']
    assert uncertain.count == 1 and uncertain.denominator == 7 and uncertain.value == pytest.approx(1 / 7)
    assert metrics['custody.stopped'].value is True


def test_ladder_marks_human_rungs_not_assessed_and_accepts_a_human_confirmation(tmp_path):
    path = run_and_evaluate(tmp_path, state='live')
    ladder = metrics_of(path)['ladder.reached']
    assert ladder.value['highest'] == 'ate'
    assert [(r['id'], r['status']) for r in ladder.value['rungs']] == [('play', 'reached'), ('armed', 'not_assessed'),
        ('ate', 'reached')]
    assert ladder.value['rungs'][2]['decisions'] == 8 and ladder.missing == 'human_rungs_not_assessed'
    assert (ladder.count, ladder.denominator) == (2, 3)
    # A hand-recorded event survives re-evaluation and confirms the rung.
    with RecordWriter.open(path) as writer:
        writer.connection.execute("INSERT INTO events(seq_start,seq_end,kind,source,confidence,payload) "
            "VALUES(5,5,'milestone','human',NULL,?)", (json.dumps(dict(rung='armed')),))
    again = evaluate(tmp_path / 'run', FakeBinding(), tmp_path / 'evaluations', replace=False, after_seq=14, created_wall=1.0, state='live')
    events = events_of(again, 'milestone')
    assert {e['source'] for e in events} == {'reader', 'human'}
    ladder = metrics_of(again)['ladder.reached']
    assert [r['status'] for r in ladder.value['rungs']] == ['reached', 'confirmed', 'reached'] and ladder.missing is None


def test_survival_is_missing_without_a_clock_or_an_in_play_reading(tmp_path):
    def build(directory):
        run = Run(directory)
        a = run.actor()
        run.step(a, 'input', [key('j')], F('menu'))
        run.step(a, 'input', [key('j')], F('menu', fill=1))
        run.finish()
        return directory
    row = metrics_of(run_and_evaluate(tmp_path, build))['survival.game_hours']
    assert row.value is None and row.missing == 'no_clock_reading'

    def failed_before_clock(directory):
        run = Run(directory)
        a = run.actor()
        run.step(a, 'input', [key('j')], F('menu'))
        run.finish(settled=dict(ok=False, reason='provider-error'))
        return directory
    failed_metrics = metrics_of(run_and_evaluate(tmp_path / 'f', failed_before_clock))
    assert failed_metrics['survival.game_hours'].missing == 'no_clock_reading'
    assert failed_metrics['run.lost'].value == 1
    assert failed_metrics['run.infrastructure_loss'].value == 1
    assert failed_metrics['run.lost'].missing is None

    def spend_before_clock(directory):
        run = Run(directory)
        a = run.actor()
        run.step(a, 'input', [key('j')], F('menu'))
        run.finish(settled=dict(ok=False, reason='spend-limit'))
        return directory
    spend_metrics = metrics_of(run_and_evaluate(tmp_path / 's', spend_before_clock))
    assert spend_metrics['survival.game_hours'].missing == 'no_clock_reading'
    assert spend_metrics['run.lost'].value == 0
    assert spend_metrics['run.infrastructure_loss'].value == 0
    assert spend_metrics['run.lost'].missing is None

    def censored(directory):
        run = Run(directory)
        a = run.actor()
        run.step(a, 'input', [key('j')], F('in_play', 3600))
        run.step(a, 'input', [key('j')], F('in_play', 7200, fill=1))
        run.finish()
        return directory
    row = metrics_of(run_and_evaluate(tmp_path / 'c', censored))['survival.game_hours']
    assert row.value['outcome'] == 'censored' and row.value['hours'] == pytest.approx(1.0)


def test_retries_aborts_and_non_tool_stops_share_one_denominator(tmp_path):
    def build(directory):
        run = Run(directory)
        a = run.actor()
        run.step(a, 'input', [key('j')], F('in_play', 3600, fill=1))                  # request-1 ok
        failing = run.request(a, usage={}, stop='error')                               # request-2 fails
        run.host[a].append(run.event(a, 'provider-retry', stage='started', request_id='request-3', previous_request_id=failing))
        run.step(a, 'input', [key('j')], F('in_play', 3660, fill=2))                  # request-3 is the retry
        next(e for e in run.host[a] if e['type'] == 'request-start' and e['request_id'] == 'request-3')['logical_request_id'] = failing
        key_four = run.request(a, stop='stop')                                          # a non-tool stop
        run.host[a].append(run.event(a, 'abort', reason='cancelled', request_id=key_four))
        run.finish()
        return directory
    retry = metrics_of(run_and_evaluate(tmp_path, build))['host.retry_share']
    assert retry.denominator == 3 and retry.count == 2
    assert retry.value == dict(value=pytest.approx(2/3), retries=1, aborts=1, non_tool_stops=1)


# ---------------------------------------------------------------------------------------------
# Survival statistics.

def test_kaplan_meier_rmst_and_logrank_on_a_hand_computed_example():
    runs = [Observation(3, True), Observation(4, False), Observation(5, True), Observation(8, True), Observation(10, False)]
    curve = kaplan_meier(runs)
    assert curve['times'] == [3, 4, 5, 8, 10]
    assert curve['survival'] == pytest.approx([0.8, 0.8, 0.8 * 2 / 3, 0.8 * 2 / 3 * 0.5, 0.8 * 2 / 3 * 0.5])
    assert curve['lower'][0] < 0.8 < curve['upper'][0] <= 1.0  # Greenwood-based interval around the first step
    # Hand integral to 10: 3*1 + 1*0.8 + 1*0.8 + 3*(8/15) + 2*(4/15) = 6.7333...
    expected = 3 + 0.8 + 0.8 + 3 * 8 / 15 + 2 * 4 / 15
    assert expected == pytest.approx(6.733333, abs=1e-5)
    assert restricted_mean(curve['times'], curve['survival'], 10) == pytest.approx(expected)
    assert rmst(runs, 10) == pytest.approx(expected)
    assert restricted_mean(curve['times'], curve['survival'], 2) == pytest.approx(2.0)  # before any event
    assert restricted_mean(curve['times'], curve['survival'], 4) == pytest.approx(3 + 0.8)
    with pytest.raises(ValueError):
        rmst(runs, 11)  # beyond the observed range
    # Censoring is kept: the same times all treated as deaths give a lower mean.
    assert rmst([Observation(o.time, True) for o in runs], 10) < expected
    a = [Observation(3, True), Observation(5, True), Observation(8, True), Observation(9, True)]
    b = [Observation(10, False), Observation(11, False), Observation(12, True), Observation(13, False)]
    test = logrank(a, b)
    assert test['pvalue'] is not None and 0 <= test['pvalue'] < 0.05
    assert logrank(a, a)['pvalue'] == pytest.approx(1.0)


def test_bootstrap_interval_is_deterministic_and_brackets_the_estimate():
    runs = [Observation(float(t), t % 3 != 0) for t in range(2, 14)]
    one = bootstrap_rmst(runs, 8.0, resamples=200, seed=7)
    two = bootstrap_rmst(runs, 8.0, resamples=200, seed=7)
    assert one == two and one['low'] <= rmst(runs, 8.0) <= one['high']
    assert bootstrap_rmst(runs[:1], 1.0)['low'] is None
    result = compare({'a': runs, 'b': [Observation(float(t + 3), True) for t in range(2, 8)]}, 5.0, resamples=100)
    assert set(result['arms']) == {'a', 'b'} and set(result['logrank']) == {'a|b'}
    assert result['arms']['a']['censored'] + result['arms']['a']['deaths'] == 12
    assert compare({'a': runs}, 100.0, resamples=10)['arms']['a']['rmst']['reason'] == 'horizon_beyond_observed_range'


# ---------------------------------------------------------------------------------------------
# Lineage.

def lineage_run(directory: Path, session: str, times: list[int], identity: int, base: float) -> Path:
    run = Run(directory, session=session, base=base)
    a = run.actor()
    for index, t in enumerate(times):
        run.step(a, 'input', [key('j')], F('in_play', t, identity=identity, fill=index))
    run.finish()
    return directory


DAY = 24 * 3600


def day_lineage(tmp_path: Path, name: str, *, critical: bool = False, death: bool = False) -> list[Path]:
    """Two admissions: the second opens with the first's closing knowledge and crosses one game day."""
    one = Run(tmp_path / f'{name}-one', session=f'{name}1'.ljust(32, '0')[:32], base=BASE)
    a = one.actor()
    one.step(a, 'input', [key('j')], F('in_play', 3600, identity=1, fill=0))
    one.host[a].append(one.event(a, 'knowledge-delivery', kind='briefing', outcome='delivered', version='v1'))
    one.step(a, 'input', [key('j')], F('in_play', 3660, identity=1, fill=1, death=death))
    one.step(a, 'input', [key('j')], F('in_play', 3720, identity=1, fill=2))
    one.host[a].append(one.event(a, 'knowledge-delivery', kind='update', outcome='delivered', version='v2'))
    one.host[a].append(one.event(a, 'knowledge-delivery', kind='update', outcome='empty-suppressed', version='v3'))
    one.host[a].append(one.event(a, 'knowledge-delivery', kind='update', outcome='undelivered', version='v4'))
    one.finish()
    two = Run(tmp_path / f'{name}-two', session=f'{name}2'.ljust(32, '0')[:32], base=BASE + 1000)
    b = two.actor()
    two.step(b, 'input', [key('j')], F('in_play', 3600 + DAY - 60, identity=1, fill=0))
    two.host[b].append(two.event(b, 'knowledge-delivery', kind='briefing', outcome='delivered', version='v2'))
    two.host[b].append(two.event(b, 'knowledge-delivery', kind='briefing', outcome='delivered', version='v3'))
    two.step(b, 'input', [key('j')], F('in_play', 3600 + DAY + 60, identity=1, fill=1, critical=critical))
    two.step(b, 'input', [key('j')], F('in_play', 3600 + DAY + 120, identity=1, fill=2))
    two.finish()
    return [tmp_path / f'{name}-one', tmp_path / f'{name}-two']


@pytest.mark.parametrize('case, expected', [
    ('drained', True), ('same-version-different-bytes', False), ('no-drain', True),
    ('missing-export', None), ('newer-tag', None), ('unbound-opening', None),
    ('final-hygiene', True), ('restore', None), ('wrong-session', None), ('no-start', None),
    ('different-config', None), ('different-parent', None), ('wrong-operation', None), ('incomplete-drain', None),
])
def test_publication_carry_uses_confirmed_export_and_bound_resume(tmp_path, case, expected):
    from harness.jsonio import canonical, file_sha256

    one, two = day_lineage(tmp_path, 'ab')
    root = tmp_path / 'records'
    stitch([one, two], FakeBinding(), root)

    def save(path, value):
        path.write_text(json.dumps(value))
        return file_sha256(path)

    first, second = (json.loads((d / 'manifest.json').read_bytes()) for d in (one, two))
    session = first['session']
    driver = save(one / 'driver.json', dict(schema='player-driver/12', session=session, board_tip=None))
    digest = file_sha256(one / 'manifest.json')
    receipt = save(one / 'receipt.json', dict(schema='campaign-receipt/11', session=session, manifest_sha256=digest,
        outcome='orderly_stop', driver_ref=dict(ref='driver.json', sha256=driver),
        save_evidence_ref=dict(sha256='b' * 64)))
    terminal = save(one / 'watch-terminal.json', dict(schema='campaign-watch-terminal/5', session=session,
        claim_id=CLAIM['claim_id'], manifest_sha256=digest, outcome='orderly_stop', ended_at=BASE + 100,
        receipt_sha256=receipt, receipt_ref='receipt.json', pause_requested=False, reason=None))
    parent = dict(session=session, parent_checkpoint_sha256=None, closeout_sha256=terminal,
                  save_manifest_sha256='b' * 64, board_tip=None)
    checkpoint = hashlib.sha256(canonical(parent, sort_keys=True).encode()).hexdigest()

    runner = one / 'curator-runner'
    exports = runner / 'delivered'
    exports.mkdir(parents=True)
    end = dict(actor_id='actor-1', operation='f' * 32, op_seq=3)
    drain = dict(state='drained', target_settled_through=3, target_last_operation=end)
    if case == 'incomplete-drain':
        drain['state'] = 'deadline'
    save(runner / 'status.json', dict(schema='curator-runner-status/3', state='ended',
        session='1' * 32 if case == 'wrong-session' else session,
        hygiene=dict(last_version=3 if case == 'final-hygiene' else None),
        latest_version=4 if case == 'newer-tag' else 3, drain=None if case == 'no-drain' else drain,
        covered_prefix=dict(restore={} if case == 'restore' else None, end=end, settled_through=3)))
    save(exports / 'covered-prefix.json', dict(schema='curator-covered-prefix/2', session=session,
        restored=False, version='v2' if case == 'final-hygiene' else 'v3', actor_id='actor-1',
        operation_id='0' * 32 if case == 'wrong-operation' else end['operation']))
    value = dict(schema='delivered-knowledge/7', version='v3', facts=[])
    if case != 'missing-export':
        save(exports / 'v3.json', value)
    if case == 'same-version-different-bytes':
        value['facts'] = ['different']
    opening = save(two / 'delivered-knowledge.json', value)
    second['files'] = {'delivered-knowledge.json': '0' * 64 if case == 'unbound-opening' else opening}
    second['lineage']['parent_checkpoint_sha256'] = '1' * 64 if case == 'different-parent' else checkpoint
    if case == 'different-config':
        second['lineage']['config_sha256'] = '8' * 64
    manifest = save(two / 'manifest.json', second)
    save(two / 'watch-start.json', dict(schema='campaign-watch-start/5', session=second['session'],
        claim_id=CLAIM['claim_id'], manifest_sha256=manifest, viewer_port=None, source_commit='a' * 40))

    if case == 'no-start':
        (two / 'watch-start.json').unlink()
    result = stitch([one, two], FakeBinding(), root)
    item, = result['lineage.publication_carry']['boundaries']
    assert item['matches'] is expected
    assert bool(item['missing']) == (expected is None)
    if expected is not None:
        assert item['published_version'] == item['frozen_version'] == 'v3'
        assert item['drain'] == ('no_drain' if case == 'no-drain' else 'drained')
    for path in result['records']:
        row = metrics_of(Path(path))['lineage.publication_carry']
        assert (row.count, row.denominator) == (int(expected is True), int(expected is not None))
        assert row.value == result['lineage.publication_carry']
    if case == 'drained':
        stitch([one, two], FakeBinding(), root, manifest_reader=lambda d:
               first if d == one else dict(second, schema='archived'))
        row = metrics_of(Path(result['records'][0]))['lineage.publication_carry']
        assert row.denominator == 0 and row.missing == 'unverified_boundary'


def test_lineage_elapsed_day_check_and_knowledge_carry(tmp_path):
    result = stitch(day_lineage(tmp_path, 'ab'), FakeBinding(), tmp_path / 'evals')
    elapsed = result['lineage.elapsed']
    assert elapsed['game_seconds'] == DAY + 120 and elapsed['admissions'] == 2 and elapsed['decisions'] > 0
    assert elapsed['game_seconds_per_decision'] == round((DAY + 120) / elapsed['decisions'], 2)
    day = result['lineage.day_check']
    assert (day['passed'], day['severe'], day['died_before']) == (True, [], False)
    assert day['elapsed_hours'] == round((DAY + 60) / 3600, 3)
    assert result['lineage.knowledge_carry'] == dict(boundaries=[dict(previous_run='ab-one', run='ab-two',
        closing_knowledge_version='v2', opening_knowledge_version='v2', matches=True)], matched=1)
    # Every admission carries the lineage metrics; a fresh re-score drops them until the lineage is stitched again.
    for path in map(Path, result['records']):
        metrics = metrics_of(path)
        carry = metrics['lineage.knowledge_carry']
        assert metrics['lineage.day_check'].count == 1
        assert (carry.count, carry.denominator, carry.missing) == (1, 1, None)
    evaluate(tmp_path / 'ab-two', FakeBinding(), tmp_path / 'evals', replace=True)
    assert 'lineage.elapsed' not in metrics_of(Path(result['records'][1]))
    assert stitch(day_lineage(tmp_path / 'again', 'ab'), FakeBinding(), tmp_path / 'again-evals')['lineage.elapsed'] == elapsed
    # A severe need at the day point fails the check; a death read earlier in the lineage fails it too.
    severe = stitch(day_lineage(tmp_path, 'cd', critical=True), FakeBinding(), tmp_path / 'evals')['lineage.day_check']
    assert (severe['passed'], severe['severe']) == (False, ['hunger'])
    died = stitch(day_lineage(tmp_path, 'ef', death=True), FakeBinding(), tmp_path / 'evals')['lineage.day_check']
    assert (died['passed'], died['died_before']) == (False, True)
    # A lineage short of a day is reported as not reached, and a single admission has no boundaries.
    short = stitch([lineage_run(tmp_path / 'short', '9' * 32, [3600, 3660], 1, BASE)], FakeBinding(), tmp_path / 'evals')
    record = metrics_of(Path(short['records'][0]))
    assert record['lineage.day_check'].missing == 'not_reached'
    assert record['lineage.knowledge_carry'].missing == 'single_admission'


def test_lineage_uses_recorded_versions_for_mismatched_and_missing_boundaries(tmp_path):
    root = tmp_path / 'evals'
    binding = FakeBinding()
    one, two = day_lineage(tmp_path, 'ab')
    three = lineage_run(tmp_path / 'third', '9' * 32, [3600, 3660], 1, BASE + 2000)
    # Admission two retains only the frozen opening version and has no delivered closing version.
    trace = two / 'actors' / 'actor-1' / 'host.jsonl'
    trace.write_text(''.join(line + '\n' for line in trace.read_text().splitlines()
        if json.loads(line)['type'] != 'knowledge-delivery'))
    snapshot = two / 'delivered-knowledge.json'
    snapshot.write_text(json.dumps(dict(schema='delivered-knowledge/7', version='v9')))
    manifest_path = two / 'manifest.json'
    manifest = json.loads(manifest_path.read_bytes())
    manifest.setdefault('files', {})[snapshot.name] = hashlib.sha256(snapshot.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest))
    for directory in (one, two, three):
        record = evaluate(directory, binding, root)
        if directory == two:
            with open_readonly(record) as connection:
                run = read_run_facts(connection)
                assert (run['opening_knowledge_version'], run['closing_knowledge_version']) == ('v9', None)
                assert read_metadata(connection)['inputs'][snapshot.name] == hashlib.sha256(snapshot.read_bytes()).hexdigest()
        (directory / 'actors' / 'actor-1' / 'host.jsonl').unlink()
    snapshot.unlink()
    result = stitch([one, two, three], binding, root)
    carry = metrics_of(Path(result['records'][0]))['lineage.knowledge_carry']
    assert [item['matches'] for item in carry.value['boundaries']] == [False, None]
    assert (carry.count, carry.denominator, carry.missing) == (0, 1, 'no_delivered_knowledge')


def frames_lineage(tmp_path: Path, name: str, admissions: list[list[F]]) -> list[Path]:
    paths = []
    for number, frames in enumerate(admissions):
        directory = tmp_path / f'{name}-{number}'
        run = Run(directory, session=f'{name}{number}'.ljust(32, '0')[:32], base=BASE + 1000 * number)
        actor = run.actor()
        for index, frame in enumerate(frames):
            run.step(actor, 'input', [key('j')], dataclasses.replace(frame, fill=index))
        run.finish()
        paths.append(directory)
    return paths


def test_lineage_day_check_rewind_lag_start_and_episodes(tmp_path):
    day = lambda name, admissions: stitch(frames_lineage(tmp_path, name, admissions), FakeBinding(),
        tmp_path / 'evals')['lineage.day_check']
    # Start is the first in-play clock: an earlier clock on a prompt frame does not count.
    started = day('a5', [[F('prompt', 0, identity=1), F('in_play', 3600, identity=1), F('in_play', 3600 + DAY - 10, identity=1)]])
    assert started is None   # 3600 + DAY - 10 is short of a day from 3600, though a day from 0
    # A reload that rewinds below the day undoes an earlier crossing.
    rewound = stitch(frames_lineage(tmp_path, 'b6', [
        [F('in_play', 3600, identity=1), F('in_play', 3600 + DAY + 60, identity=1)],
        [F('in_play', 3600 + DAY - 600, identity=1), F('in_play', 3600 + DAY - 540, identity=1)]]),
        FakeBinding(), tmp_path / 'evals')
    assert rewound['lineage.day_check'] is None and rewound['lineage.elapsed']['game_seconds'] == DAY - 540
    assert metrics_of(Path(rewound['records'][0]))['lineage.day_check'].missing == 'not_reached'
    # A crossing on an unreadable screen is scored at the next legible step, in the next admission, with its lag.
    lagged = day('c7', [[F('in_play', 3600, identity=1), F('in_play', 3660, identity=1)],
                        [F('in_play', 3600 + DAY - 120, identity=1), F('in_play', 3600 + DAY - 60, identity=1),
                         F('prompt', 3600 + DAY + 60, identity=1)],
                        [F('in_play', 3600 + DAY + 3600, identity=1)]])
    assert (lagged['run'], lagged['scored_run'], lagged['passed'], lagged['lag_hours']) == ('c7-1', 'c7-2', True, 1.0)
    # Alive at the day, then dead before the needs could be read: unscored, not a day-check failure.
    in_lag = stitch(frames_lineage(tmp_path, 'e9', [[F('in_play', 3600, identity=1), F('in_play', 3660, identity=1)],
        [F('in_play', 3600 + DAY - 120, identity=1), F('in_play', 3600 + DAY - 60, identity=1),
         F('prompt', 3600 + DAY + 60, identity=1), F('prompt', 3600 + DAY + 120, identity=1, death=True)],
        [F('in_play', 3600 + DAY + 3600, identity=1)]]), FakeBinding(), tmp_path / 'evals')
    lagged_death = metrics_of(Path(in_lag['records'][0]))['lineage.day_check']
    assert lagged_death.missing == 'died_in_lag' and lagged_death.value['passed'] is None
    assert lagged_death.value['died_before'] is False
    # A net rewind below the start leaves no meaningful per-decision pace.
    net = stitch(frames_lineage(tmp_path, 'fa', [[F('in_play', 3600, identity=1), F('in_play', 3660, identity=1)],
        [F('in_play', 3000, identity=1), F('in_play', 3060, identity=1)]]), FakeBinding(), tmp_path / 'evals')['lineage.elapsed']
    assert net['game_seconds'] == -540 and net['game_seconds_per_decision'] is None and net['long_activity_share'] is None
    # A restarted clock inside an admission (another world) is listed for the continuity check.
    episode = stitch(frames_lineage(tmp_path, 'd8', [[F('in_play', t, identity=1) for t in (200_000, 200_060, 100, 160, 220)]]),
        FakeBinding(), tmp_path / 'evals')['lineage.elapsed']
    assert [change['run'] for change in episode['episode_changes']] == ['d8-0']


def test_lineage_reports_identity_and_rewound_game_time(tmp_path, capsys):
    first = lineage_run(tmp_path / 'one', '1' * 32, [3600, 3660, 3720], 1, BASE)
    second = lineage_run(tmp_path / 'two', '2' * 32, [3780, 3840], 1, BASE + 1000)       # continues
    third = lineage_run(tmp_path / 'three', '3' * 32, [3000, 3060], 1, BASE + 2000)      # rewound by 840 s
    fourth = lineage_run(tmp_path / 'four', '4' * 32, [3100, 3160], 2, BASE + 3000)      # another survivor
    fifth = lineage_run(tmp_path / 'five', '5' * 32, [3200, 3260], 0, BASE + 4000)       # identity unreadable
    admissions = [first, second, third, fourth, fifth]
    result = stitch(admissions, FakeBinding(), tmp_path / 'evals')
    boundaries = result['boundaries']
    assert [(b['same_identity'], b['gap_seconds'], b['rewound']) for b in boundaries] == [
        (True, 60, False), (True, -840, True), (False, 40, False), ('unknown', 40, False)]
    paths = [Path(p) for p in result['records']]
    events = events_of(paths[2], 'continuity')
    assert len(events) == 1 and events[0]['payload']['rewound'] is True and events[0]['payload']['gap_seconds'] == -840
    assert events_of(paths[0], 'continuity') == []
    metric = metrics_of(paths[0])['lineage.continuity']
    assert metric.denominator == 4 and metric.count == 1 and metric.missing == 'unknown_identity'
    assert metric.value == boundaries
    assert len(events_of(paths[1], 'continuity')) == 1 and len(events_of(paths[4], 'continuity')) == 1
    # Re-scoring one admission writes a fresh record; stitching again restores its lineage rows.
    evaluate(second, FakeBinding(), tmp_path / 'evals', replace=True)
    assert events_of(paths[1], 'continuity') == []
    assert stitch(admissions, FakeBinding(), tmp_path / 'evals')['boundaries'] == boundaries
    assert len(events_of(paths[1], 'continuity')) == 1
    # The command line stitches the same lineage; a missing admission record is scored like evaluate-run.
    paths[3].unlink()
    assert main(['evaluate-lineage', *map(str, admissions), '--binding', 'fake', '--root', str(tmp_path / 'evals')],
        binding=FakeBinding()) == 0
    assert json.loads(capsys.readouterr().out)['boundaries'] == boundaries
    assert metrics_of(paths[3])['custody.uncertain_receipts'].denominator == 2    # the run's settled receipts
    with pytest.raises(SystemExit):
        main(['evaluate-lineage', str(first), '--root', str(tmp_path / 'evals')])  # needs --binding
    capsys.readouterr()
    # A single run carries an empty continuity metric.
    solo = metrics_of(evaluate(lineage_run(tmp_path / 'solo', '6' * 32, [3600, 3660], 1, BASE), FakeBinding(),
        tmp_path / 'solo-evals'))['lineage.continuity']
    assert (solo.value, solo.count, solo.denominator) == ([], 0, 0)


# ---------------------------------------------------------------------------------------------
# Unsupported versions are refused with the file and version.

def test_unsupported_input_versions_are_errors(tmp_path):
    base = tmp_path / 'bad'
    directory = main_scenario(base)
    (directory / 'manifest.json').write_text(json.dumps(dict(schema='campaign-run/3', session=SESSION)))
    with pytest.raises(EvaluationError, match=r'manifest\.json.*campaign-run/3'):
        evaluate(directory, FakeBinding(), tmp_path / 'e1')
    # The versions the dollar limit replaced are refused like any other old version: this session is not archived.
    (directory / 'manifest.json').write_text(json.dumps(dict(schema='campaign-run/5', session=SESSION)))
    with pytest.raises(EvaluationError, match=r'manifest\.json.*campaign-run/5.*expected campaign-run/20'):
        evaluate(directory, FakeBinding(), tmp_path / 'e1')
    # The manifest version before delivery of a newer knowledge version to a running actor is refused too.
    (directory / 'manifest.json').write_text(json.dumps(dict(schema='campaign-run/11', session=SESSION)))
    with pytest.raises(EvaluationError, match=r"manifest\.json.*unsupported manifest version 'campaign-run/11'"):
        evaluate(directory, FakeBinding(), tmp_path / 'e1')
    (directory / 'manifest.json').write_text(json.dumps(dict(schema='campaign-run/20', context={}, session=SESSION)))
    host = directory / 'actors' / 'actor-1' / 'host.jsonl'
    original = host.read_text()
    # An older trace, the immediately previous version included, is not read for a session the index does not list.
    for telemetry in (3, 8, 9, 10, 11, 12, 13, 14, 16, 19):
        schema = f'player-host/{telemetry}'
        host.write_text(original.replace('"schema": "player-host/20", "telemetry_version": 20', f'"schema": "{schema}", "telemetry_version": {telemetry}'))
        assert host.read_text() != original
        with pytest.raises(EvaluationError, match=rf'host\.jsonl.*{schema}'):
            evaluate(directory, FakeBinding(), tmp_path / 'e2')
    host.write_text(original)
    connection = sqlite3.connect(directory / 'session.sqlite3')
    connection.execute("UPDATE metadata SET value='\"computer-session/1\"' WHERE key='schema'")
    connection.commit()
    connection.close()
    with pytest.raises(EvaluationError, match=r'session\.sqlite3.*computer-session/1'):
        evaluate(directory, FakeBinding(), tmp_path / 'e3')


def test_unsupported_memory_and_record_versions_are_errors(tmp_path):
    memory = tmp_path / 'old-memory.sqlite3'
    connection = sqlite3.connect(memory)
    connection.execute('CREATE TABLE metadata(schema TEXT)')
    connection.execute("INSERT INTO metadata VALUES('player-memory/1')")
    connection.execute('PRAGMA user_version=1')
    connection.commit()
    connection.close()
    directory = main_scenario(tmp_path / 'run')
    with pytest.raises(EvaluationError, match=r'old-memory\.sqlite3.*player-journal/3'):
        evaluate(directory, FakeBinding(), tmp_path / 'e', memory_store=memory)
    path = run_and_evaluate(tmp_path / 'ok')
    connection = sqlite3.connect(path)
    connection.execute('PRAGMA user_version=9')
    connection.close()
    stale = sqlite3.connect(path)
    stale.execute("UPDATE metadata SET value='\"evaluation-record/2\"' WHERE key='schema'")
    stale.commit()
    stale.close()
    with pytest.raises(EvaluationError, match='evaluation-record/2'):
        open_readonly(path)
    with pytest.raises(EvaluationError, match='evaluation-record/2'):
        RecordWriter.open(path)


def test_missing_inputs_name_their_file(tmp_path):
    directory = main_scenario(tmp_path / 'run')
    (directory / 'manifest.json').unlink()
    with pytest.raises(EvaluationError, match=r'manifest\.json'):
        evaluate(directory, FakeBinding(), tmp_path / 'e')
    with pytest.raises(EvaluationError, match='not a run directory'):
        evaluate(tmp_path / 'absent', FakeBinding(), tmp_path / 'e')


def test_a_corrupt_frame_abstains_instead_of_being_read(tmp_path):
    directory = main_scenario(tmp_path / 'run')
    victim = directory / 'sources' / f'{SESSION}-4.png'  # the fourth capture belongs to step 4
    victim.write_bytes(b'not the original bytes')
    path = evaluate(directory, FakeBinding(), tmp_path / 'e', created_wall=1.0)
    connection = open_readonly(path)
    frames = {r.seq: r for r in read_readings(connection) if r.reader == 'core.frame'}
    assert frames[4].abstain == 'frame_integrity' and frames[4].value is None
    assert sum(1 for r in frames.values() if r.abstain) == 1
    connection.close()


def test_binding_reader_names_cannot_shadow_core_readers(tmp_path):
    class Greedy(FakeBinding):
        def read_frame(self, png):
            frame = super().read_frame(png)
            return FrameReading(frame.mode, frame.game_time, frame.identity, frame.vitals, frame.threat,
                frame.threat_count, frame.death, (Reading('core.frame', 1, 1, 1.0),))
    directory = main_scenario(tmp_path / 'run')
    with pytest.raises(EvaluationError, match='core reader name'):
        evaluate(directory, Greedy(), tmp_path / 'e')
    assert not list((tmp_path / 'e').rglob('*.sqlite3'))  # nothing half-written is left behind


# ---------------------------------------------------------------------------------------------
# Command line (with a fake binding injected through the test hook).

def test_evaluate_run_and_compare_commands(tmp_path, capsys):
    directory = main_scenario(tmp_path / 'run')
    root = tmp_path / 'evals'
    assert main(['evaluate-run', str(directory), '--binding', 'fake', '--root', str(root), '--arm', 'treatment'],
        binding=FakeBinding()) == 0
    out = json.loads(capsys.readouterr().out)
    record = Path(out['record'])
    assert record == record_path(root, SESSION, 'fake', 3) and out['last_seq'] == 14
    assert 'survival.game_hours' in out['metrics']
    # Host and custody figures come from the run's own settled receipts and host trace.
    metrics = metrics_of(record)
    assert metrics['host.latency', 'response.p50'].value == pytest.approx(200)
    assert metrics['host.latency', 'first_chunk.p50'].value == pytest.approx(100)
    assert metrics['custody.uncertain_receipts'].denominator == 14  # every settled operation's native receipt
    assert read_metadata(open_readonly(record))['arm'] == 'treatment'
    assert main(['evaluate-run', str(directory), '--binding', 'fake', '--root', str(root)], binding=FakeBinding()) == 1
    assert 'exists' in capsys.readouterr().err
    assert main(['evaluate-run', str(directory), '--binding', 'fake', '--root', str(root), '--replace', '--arm', 'treatment'],
        binding=FakeBinding()) == 0
    capsys.readouterr()
    # Compare: a second record under another arm label.
    other = main_scenario(tmp_path / 'run2')
    other_record = evaluate(other, FakeBinding(), tmp_path / 'evals2', created_wall=1.0)
    assert main(['evaluate-compare', str(record), str(other_record), '--horizon', '0.5',
        '--arm', f'{other_record}=control']) == 0
    result = json.loads(capsys.readouterr().out)
    assert set(result['arms']) == {'treatment', 'control'}
    assert result['arms']['control']['deaths'] == 1 and result['arms']['control']['rmst']['horizon'] == 0.5
    assert 'control|treatment' in result['logrank']
    assert main(['evaluate-compare', str(other_record), '--horizon', '0.5']) == 1  # no arm label anywhere
    assert 'arm' in capsys.readouterr().err
    with pytest.raises(SystemExit):
        main(['evaluate-compare', str(record)])  # --horizon is required
    capsys.readouterr()
    assert main(['evaluate-run', str(directory), '--binding', 'nope', '--root', str(root)]) == 1
    assert 'Unknown binding' in capsys.readouterr().err
    # Table: one generated Markdown row per record, from a root or explicit files; nothing is written.
    before = sorted((p.name, p.read_bytes()) for p in root.rglob('*.sqlite3'))
    assert main(['evaluate-table', str(root), str(other_record)]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0].startswith('| Run | End |') and len(lines) == 4
    assert all(line.count('|') == lines[0].count('|') for line in lines)
    assert sorted((p.name, p.read_bytes()) for p in root.rglob('*.sqlite3')) == before  # the stores are unchanged


def test_evaluate_options_are_refused_for_other_commands(tmp_path, capsys):
    with pytest.raises(SystemExit):
        main(['host-summary', str(tmp_path), '--horizon', '1'])
    with pytest.raises(SystemExit):
        main(['evaluate-run', str(tmp_path)])  # needs --root and --binding
    capsys.readouterr()


# ---------------------------------------------------------------------------------------------
# Record extensions: episodes, run end, censor reasons, rows, replay.

def survival_of(path: Path) -> dict:
    return metrics_of(path)['survival.game_hours'].value


def test_a_restarted_clock_starts_a_new_episode_and_survival_uses_the_last(tmp_path):
    def build(directory):
        run = Run(directory)
        a = run.actor()
        for index, t in enumerate((200_000, 200_060, 100, 160, 220)):  # the second world starts a day or more earlier
            run.step(a, 'input', [key('j')], F('in_play', t, identity=1, fill=index))
        run.finish()
        return directory
    path = run_and_evaluate(tmp_path, build)
    episodes = events_of(path, 'episode')
    assert [(e['seq_start'], e['source'], e['payload']['index'], e['payload']['reason']) for e in episodes] == [
        (3, 'derived', 1, 'clock_backward')]
    assert episodes[0]['payload']['previous_game_time'] == 200_060 and episodes[0]['payload']['game_time'] == 100
    value = survival_of(path)
    assert value['hours'] == pytest.approx(120 / 3600) and value['episode'] == 1 and value['episodes'] == 2
    assert value['start_game_time'] == 100 and value['end_game_time'] == 220
    # The first episode's long stretch is not mistaken for a long activity or a pace interval.
    assert events_of(path, 'long_activity') == []


def test_a_small_backward_step_is_still_a_rejected_reading_not_an_episode(tmp_path):
    def build(directory):
        run = Run(directory)
        a = run.actor()
        for index, t in enumerate((3600, 3660, 3000, 3720)):
            run.step(a, 'input', [key('j')], F('in_play', t, identity=1, fill=index))
        run.finish()
        return directory
    path = run_and_evaluate(tmp_path, build)
    assert events_of(path, 'episode') == [] and survival_of(path)['hours'] == pytest.approx(120 / 3600)


def identity_run(directory: Path, readings: list[tuple[int, int]]) -> Path:
    run = Run(directory)
    a = run.actor()
    for index, (t, who) in enumerate(readings):
        run.step(a, 'input', [key('j')], F('in_play', t, identity=who, fill=index))
    run.finish()
    return directory


def test_a_confirmed_identity_change_starts_a_new_episode(tmp_path):
    path = evaluate(identity_run(tmp_path / 'a', [(3600, 1), (3660, 1), (3720, 2), (3780, 2), (3840, 2)]), FakeBinding(),
        tmp_path / 'evals', created_wall=1.0)
    episodes = events_of(path, 'episode')
    assert [(e['seq_start'], e['payload']['reason'], e['payload']['identity'], e['payload']['previous_identity'])
        for e in episodes] == [(3, 'identity_change', 'id2', 'id1')]
    assert survival_of(path)['hours'] == pytest.approx(120 / 3600)
    # An identity seen once is not confirmed, so it starts nothing.
    lone = evaluate(identity_run(tmp_path / 'b', [(3600, 1), (3660, 2), (3720, 1), (3780, 1)]), FakeBinding(),
        tmp_path / 'e2', created_wall=1.0)
    assert events_of(lone, 'episode') == []


def test_a_long_tentative_identity_branch_settles_a_bounded_part_per_live_pass(tmp_path, monkeypatch):
    """Pass 4 R2 #8: an identity seen once at the end of a page stays tentative while illegible frames follow it
    for several pages, each saving an alternative clock. When it is confirmed, its accumulated rows settle at most
    one page per live pass (idle passes included) instead of in one history-sized pass, and the record then agrees
    with a full pass."""
    from harness.evaluation.core import live_rows
    from harness.evaluation.core.live_timeline import RECONCILE_ROWS
    branch = 600
    run = Run(tmp_path / 'run')
    a = run.actor()
    for index in range(3):
        run.step(a, 'input', [key('j')], F('in_play', 50000 + 60 * index, identity=1, fill=index % 3))
    run.step(a, 'input', [key('j')], F('in_play', 3600, identity=2, fill=0))     # seen once, last of its page
    run.finish(close=False)
    root = tmp_path / 'root'
    path = evaluate(run.directory, FakeBinding(), root, created_wall=1.0, state='live')
    for index in range(1, branch + 1):
        run.step(a, 'input', [key('j')], F('in_play', 3600 + 60 * index, identity=0, fill=index % 3))
    run.step(a, 'input', [key('j')], F('in_play', 3600 + 60 * (branch + 1), identity=2, fill=1))   # confirmed
    run.finish(close=False)
    amended, real = [], live_rows.LiveRows.clock

    def counted(self, seq, value, abstain, version, *, amend=False):
        if amend:
            amended[-1] += 1
        return real(self, seq, value, abstain, version, amend=amend)

    monkeypatch.setattr(live_rows.LiveRows, 'clock', counted)
    for _ in range(10):
        amended.append(0)
        evaluate(run.directory, FakeBinding(), root, after_seq=dump(path)['meta']['last_seq'], created_wall=1.0, state='live')
        connection = open_readonly(path)
        try:
            queued = connection.execute('SELECT COUNT(*) FROM live_clock_alternatives').fetchone()[0]
        finally:
            connection.close()
        if dump(path)['meta']['last_seq'] == branch + 5 and not queued:
            break
    assert max(amended) <= RECONCILE_ROWS < sum(amended) and sum(amended) >= branch
    assert len([n for n in amended if n]) >= 3                            # settled over several passes, idle ones too
    live = dump(path)
    full = dump(evaluate(run.directory, FakeBinding(), tmp_path / 'full', created_wall=1.0))
    for part in ('steps', 'readings'):
        assert live[part] == full[part], part
    unnumbered = lambda events: sorted((json.dumps({k: v for k, v in e.items() if k != 'id'}, sort_keys=True) for e in events))
    assert unnumbered(live['events']) == unnumbered(full['events'])     # the same events, whatever order they were written
    run.store.close()


def test_idle_reconciliation_passes_keep_the_counts_and_coverage_they_amend(tmp_path):
    """Pass 4 R3 #8: an idle live pass that settles part of a queued branch amends clocks, so the clock count and
    the clock reader's coverage change. It saves them with its frontier, so the next pass reloads them and the
    settled record's metrics equal a full sealed pass's."""
    branch = 600                       # settles over one advancing pass and at least two idle ones
    run = Run(tmp_path / 'run')
    a = run.actor()
    for index in range(3):
        run.step(a, 'input', [key('j')], F('in_play', 50000 + 60 * index, identity=1, fill=index % 3))
    run.step(a, 'input', [key('j')], F('in_play', 3600, identity=2, fill=0))     # seen once, last of its page
    run.finish(close=False)
    root = tmp_path / 'root'
    path = evaluate(run.directory, FakeBinding(), root, created_wall=1.0, state='live')
    for index in range(1, branch + 1):
        run.step(a, 'input', [key('j')], F('in_play', 3600 + 60 * index, identity=0, fill=index % 3))
    run.step(a, 'input', [key('j')], F('in_play', 3600 + 60 * (branch + 1), identity=2, fill=1))   # confirmed
    run.finish(close=False)
    idle = 0
    for _ in range(10):
        before = dump(path)['meta']['last_seq']
        evaluate(run.directory, FakeBinding(), root, after_seq=before, created_wall=1.0, state='live')
        idle += dump(path)['meta']['last_seq'] == before
        connection = open_readonly(path)
        try:
            queued = connection.execute('SELECT COUNT(*) FROM live_clock_alternatives').fetchone()[0]
        finally:
            connection.close()
        if dump(path)['meta']['last_seq'] == branch + 5 and not queued:
            break
    assert idle >= 2
    live = dump(path)
    full = dump(evaluate(run.directory, FakeBinding(), tmp_path / 'full', created_wall=1.0))

    def rounded(value):   # running sums and a full pass's sums differ in the last float bits only
        if isinstance(value, float):
            return round(value, 9)
        if isinstance(value, dict):
            return {k: rounded(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [rounded(v) for v in value]
        return value

    metrics = lambda record: {key: rounded(dataclasses.asdict(row)) for key, row in record['metrics'].items()}
    assert metrics(live) == metrics(full)
    assert ('reader.coverage', 'core.game_time') in live['metrics']
    run.store.close()


def write_terminal(directory: Path, outcome: str, *, reason: str | None = None, receipt: bool = True,
                   session: str = SESSION, store_seal: dict | None = None) -> None:
    """The supervisor's `campaign-watch-terminal/5` and the `campaign-receipt/11` it binds."""
    manifest = hashlib.sha256((directory / 'manifest.json').read_bytes()).hexdigest()
    sha = None
    if receipt:
        contents = dict(schema='campaign-receipt/11', session=session, manifest_sha256=manifest)
        if store_seal is not None:
            contents['store_seal'] = store_seal
        (directory / 'receipt.json').write_text(json.dumps(contents))
        sha = hashlib.sha256((directory / 'receipt.json').read_bytes()).hexdigest()
    (directory / 'watch-terminal.json').write_text(json.dumps(dict(
        schema='campaign-watch-terminal/5', session=session, claim_id=CLAIM['claim_id'], manifest_sha256=manifest,
        outcome=outcome, ended_at=BASE + 100, receipt_sha256=sha, receipt_ref='receipt.json' if receipt else None,
        pause_requested=outcome == 'paused', reason=reason)))


def ended_run(directory: Path, *, finish: list[dict] = (), controls: list[dict] = (), settled: dict | None = None,
              status: str = 'completed', receipt: str = 'delivered', files: dict | None = None, hosts: bool = True,
              dead: bool = False, session: str = SESSION, labels=None, terminal: dict | None = None,
              finish_up: str | None = None) -> Path:
    """`terminal` (`outcome`, `reason`, `receipt`) and `finish_up` (a cause) write the current ending files;
    `files` writes raw ones, for the sealed historical versions."""
    run = Run(directory, hosts=hosts, session=session)
    a = run.actor()
    for index, t in enumerate((3600, 3660, 3720)):
        run.step(a, 'input', [key('j')], F('in_play', t, identity=1, fill=index))
    if status != 'completed' or receipt != 'delivered':
        run.step(a, 'input', [key('j')], F('in_play', 3780, identity=1, fill=9), status=status, receipt=receipt)
    if dead:
        run.step(a, 'input', [key('j')], F('dead', 3840, death=True, identity=1, fill=10))
    for index, fields in enumerate(controls):
        run.host[a].append(run.event(a, 'control-accepted', iso(BASE + 40 + index), session=SESSION, actor_id=a, **fields))
    for index, fields in enumerate(finish):
        run.host[a].append(run.event(a, 'player-finish', iso(BASE + 50 + index), request_id='request-1', report='r', **fields))
    run.finish(settled=settled, **({} if labels is None else {'labels': labels}))
    files = dict(files or {})
    watch = files.get('watch-terminal.json')
    if watch and watch['schema'] == 'campaign-watch-terminal/4':
        receipt_record = dict(files.get('receipt.json', {'schema': 'campaign-receipt/7'}), session=session)
        files['receipt.json'] = receipt_record
        files['watch-terminal.json'] = dict(watch, session=session, custodian_receipt=receipt_record)
    elif 'receipt.json' in files:
        files['receipt.json'] = dict(files['receipt.json'], session=session)
    for name, value in files.items():
        (directory / name).write_text(json.dumps(value))
    if terminal is not None:
        write_terminal(directory, session=session, **terminal)
    if finish_up is not None:
        request_finish_up(directory, session, finish_up, observed_at=BASE + 60)
    return directory


@pytest.mark.parametrize('name, options, reason', [
    ('died', dict(dead=True), 'died'),
    ('player', dict(finish=[dict(disposition='cannot_continue', control_id=None)]), 'player_stop'),
    ('complete', dict(finish=[dict(disposition='task_complete', control_id=None)]), 'player_stop'),
    ('budget', dict(controls=[dict(control_id='c' * 32, control_type='orderly_stop')],
        finish=[dict(disposition='external_stop_complete', control_id='c' * 32)]), 'budget'),
    ('handoff', dict(settled=dict(ok=True, reason='handoff')), 'budget'),
    ('spend-limit', dict(settled=dict(ok=False, reason='spend-limit')), 'budget'),
    ('spend-reserve-timeout', dict(settled=dict(ok=False, reason='spend-reserve-timeout')), 'budget'),
    ('cost-unreported', dict(settled=dict(ok=False, reason='cost-unreported')), 'infrastructure'),
    ('infra', dict(settled=dict(ok=False, reason='provider-error')), 'infrastructure'),
    ('spend-limit-died', dict(dead=True, settled=dict(ok=False, reason='spend-limit')), 'died'),
    ('spend-limit-pause', dict(settled=dict(ok=False, reason='spend-limit'),
        terminal=dict(outcome='paused', reason='spend')), 'owner_pause'),
    ('receiptless-pause', dict(terminal=dict(outcome='paused', reason='operator', receipt=False)), 'owner_pause'),
    ('spend-reserve-timeout-custody', dict(settled=dict(ok=False, reason='spend-reserve-timeout'),
        terminal=dict(outcome='failed_post_actor')), 'custody'),
    ('custody', dict(terminal=dict(outcome='failed_post_actor')), 'custody'),
    ('partial-delivery', dict(receipt='partial'), 'custody'),
    ('not-paused', dict(terminal=dict(outcome='completed')), None),
    ('orderly-stop', dict(terminal=dict(outcome='orderly_stop'), finish_up='spend-reserve-reached'), 'budget'),
    ('operator-finish', dict(terminal=dict(outcome='orderly_stop'), finish_up='operator'), 'operator_stop'),
    ('operator-finish-custody', dict(terminal=dict(outcome='failed_post_actor'), finish_up='operator'), 'custody'),
    ('operator-finish-player-stop', dict(finish=[dict(disposition='task_complete', control_id=None)],
        terminal=dict(outcome='completed'), finish_up='operator'), 'player_stop'),
    ('operator-finish-provider-error', dict(settled=dict(ok=False, reason='provider-error'),
        terminal=dict(outcome='completed'), finish_up='operator'), 'infrastructure'),
    ('live', dict(hosts=False), None)])
def test_censor_reasons(tmp_path, name, options, reason):
    path = evaluate(ended_run(tmp_path / name, **options), FakeBinding(), tmp_path / 'evals', created_wall=1.0)
    value = survival_of(path)
    assert value['censor_reason'] == reason
    assert value['outcome'] == ('died' if reason == 'died' else 'censored')
    assert metrics_of(path)['run.lost'].value == int(reason in ('infrastructure', 'custody'))
    assert metrics_of(path)['run.infrastructure_loss'].value == int(reason == 'infrastructure')


@pytest.mark.parametrize('scenario,expected_stop,expected_censor', [
    ('task_complete', False, 'player_stop'),
    ('external_stop_complete', False, 'budget'),
    ('cannot_continue', False, 'player_stop'),
    ('unknown_delivery_fails_the_run', True, 'custody'),
    ('unknown_delivery_after_a_finish', True, 'custody'),
    ('provider_error', False, 'infrastructure'),
    ('mid_run_partial', True, 'custody'),
    ('operator_pause', True, 'owner_pause'),
])
def test_an_unknown_delivery_never_settles_and_the_supervisor_terminal_classifies_the_end(
        tmp_path, scenario, expected_stop, expected_censor):
    from harness.evaluation.core.sources import read_run

    directory = tmp_path / 'run'
    run = Run(directory)
    actor = run.actor()
    run.step(actor, 'input', [key('j')], F('in_play', 3600))
    run.step(actor, 'input', [key('s')], F('menu'))
    eof = 'Native receive failed: Native channel EOF'
    unknown = scenario in ('unknown_delivery_fails_the_run', 'unknown_delivery_after_a_finish')
    delivery = 'unknown' if unknown else 'partial' if scenario == 'mid_run_partial' else 'delivered'
    quit_op = run.step(actor, 'input', [key('y'), dict(type='wait', seconds=2)],
                       status=delivery if unknown else 'completed', receipt=delivery, reason=eof, receipt_reason=eof)
    if scenario == 'mid_run_partial':
        run.step(actor, 'observe', frame=F('menu'))

    disposition = scenario if scenario in ('external_stop_complete', 'task_complete') else 'cannot_continue'
    control_id = 'c' * 32 if disposition == 'external_stop_complete' else None
    finish = None if scenario in ('provider_error', 'unknown_delivery_fails_the_run') else dict(
        disposition=disposition, control_id=control_id)
    if finish:
        run.host[actor].append(run.event(actor, 'player-finish', iso(BASE + 50), report='fixture', **finish))
    settled = dict(ok=scenario != 'provider_error', reason='provider-error' if scenario == 'provider_error' else disposition,
                   control_id=control_id)
    run.finish(settled=settled)
    outcome = ('failed_post_actor' if unknown else 'paused' if scenario == 'operator_pause' else 'orderly_stop'
               if control_id else 'completed')
    write_terminal(directory, outcome, reason='operator' if outcome == 'paused' else None)
    if control_id:
        request_finish_up(directory, SESSION, 'spend-reserve-reached', observed_at=BASE + 45)

    path = evaluate(directory, FakeBinding(), tmp_path / 'evals', created_wall=1.0)
    inputs = read_run(directory)
    # An unknown delivery never settles, so the reader never sees it or anything after it.
    assert (quit_op in [op.operation_id for op in inputs.operations]) is (not unknown)
    assert [op.seq for op in inputs.operations] == list(range(1, len(inputs.operations) + 1))
    stops = events_of(path, 'custody_stop')
    assert [event['payload']['operation_id'] for event in stops] == ([quit_op] if scenario == 'mid_run_partial' else [])
    assert survival_of(path)['censor_reason'] == expected_censor
    metrics = metrics_of(path)
    assert metrics['run.lost'].value == int(expected_censor in ('custody', 'infrastructure'))
    assert metrics['custody.stopped'].value is (expected_stop and scenario != 'operator_pause')
    uncertain = metrics['custody.uncertain_receipts']
    assert (uncertain.count, uncertain.denominator) == (int(scenario == 'mid_run_partial'), len(inputs.operations))
    if finish:
        assert [event['payload']['reason'] for event in events_of(path, 'run_end')] == [disposition]


def test_live_end_facts_read_the_verified_terminal_and_the_finish_up_request(tmp_path):
    from harness.evaluation.core.sources import read_end_facts
    session = 'f' * 32
    current = dict(schema='campaign-run/20', context={}, session=session, lineage=CLAIM)
    directory = tmp_path / 'end'
    directory.mkdir()
    (directory / 'manifest.json').write_text(json.dumps(current))
    assert read_end_facts(directory, current).outcome is None
    # An ordinary clean terminal binds its receipt and carries no Pause.
    write_terminal(directory, 'orderly_stop', session=session)
    facts = read_end_facts(directory, current)
    assert (facts.outcome, facts.paused, facts.custody_failed, facts.normal_native_exit_zero) == (
        'orderly_stop', False, False, True)
    # A Pause keeps the operator's reason, with or without a receipt.
    (directory / 'receipt.json').unlink()
    write_terminal(directory, 'paused', reason='loop', receipt=False, session=session)
    facts = read_end_facts(directory, current)
    assert facts.paused is True and facts.pause_reason == 'loop'
    write_terminal(directory, 'failed_post_actor', session=session)
    assert read_end_facts(directory, current).custody_failed is True
    # The first finish-up cause is the ending trigger.
    request_finish_up(directory, session, 'disk-pressure', observed_at=BASE)
    assert read_end_facts(directory, current).ending_trigger == 'disk-pressure'
    # Every other terminal or receipt shape is refused with the file named.
    terminal = directory / 'watch-terminal.json'
    written = json.loads(terminal.read_text())
    for damage, message in ((dict(schema='campaign-watch-terminal/4'), 'campaign-watch-terminal/5'),
                            (dict(session='a' * 32), 'session mismatch'),
                            (dict(claim_id='b' * 32), 'claim_id mismatch'),
                            (dict(pause_requested=True), 'requires pause_requested=False'),
                            (dict(receipt_ref=None), 'strictly paired')):
        terminal.write_text(json.dumps(dict(written, **damage)))
        with pytest.raises(EvaluationError, match=rf'watch-terminal\.json.*{message}'):
            read_end_facts(directory, current)
    terminal.write_text(json.dumps(written))
    receipt = directory / 'receipt.json'
    receipt.write_text(json.dumps(dict(schema='campaign-receipt/8', session=session)))
    with pytest.raises(EvaluationError, match=r'watch-terminal\.json.*receipt\.json does not match|receipt_sha256'):
        read_end_facts(directory, current)
    receipt.unlink()
    with pytest.raises(EvaluationError, match=r'watch-terminal\.json.*receipt\.json but file is missing'):
        read_end_facts(directory, current)
    # A terminal beside a retired manifest is refused before any file is read.
    with pytest.raises(EvaluationError, match='campaign-run/18.*expected campaign-run/20'):
        read_end_facts(directory, dict(current, schema='campaign-run/18'))


def test_historical_end_facts_read_only_the_indexed_receipt_and_terminal_versions(tmp_path, monkeypatch):
    archive_of(tmp_path, monkeypatch, {SESSION: dict(run='old01')})
    archived = dict(schema='campaign-run/4', session=SESSION)
    directory = tmp_path / 'end'
    directory.mkdir()
    terminal = directory / 'watch-terminal.json'
    receipt = directory / 'receipt.json'
    # The archived /2 terminal is read for the Pause only, and only for an archived session; it has no reason of its own.
    terminal.write_text(json.dumps(dict(schema='campaign-watch-terminal/2', reason='operator_pause', pause_reason='loop')))
    facts = read_historical_end_facts(directory, archived)
    assert facts.paused is True and facts.pause_reason is None
    with pytest.raises(EvaluationError, match=r'not listed'):
        read_historical_end_facts(directory, dict(archived, session='f' * 32))
    for found in ('campaign-watch-terminal/1', 'campaign-watch-terminal/3', 'campaign-watch-terminal/4',
                  'campaign-watch-terminal/5', None):
        terminal.write_text(json.dumps(dict(schema=found, reason='operator_pause')))
        with pytest.raises(EvaluationError, match=rf'watch-terminal\.json.*{found}'):
            read_historical_end_facts(directory, archived)
    terminal.unlink()
    actor = dict(settled=dict(ok=True, reason='task_complete'), player_finish=dict(disposition='task_complete'))
    driver = dict(schema='player-driver/3', actors=[actor], ending_request=dict(trigger='http_attempts'))
    old_receipt = dict(schema='campaign-receipt/3', session=SESSION, outcome='complete', driver=driver)
    receipt.write_text(json.dumps(old_receipt))
    facts = read_historical_end_facts(directory, archived)
    assert (facts.outcome, facts.ending_trigger, facts.settled, facts.finishes) == (
        'complete', 'http_attempts', (actor['settled'],), ('task_complete',))
    # Only the exact receipt and driver versions the index lists for the session are read.
    with pytest.raises(EvaluationError, match=r'not listed'):
        read_historical_end_facts(directory, dict(archived, session='f' * 32))
    for found in ('player-driver/2', 'player-driver/4', None):
        receipt.write_text(json.dumps(dict(old_receipt, driver=dict(driver, schema=found))))
        with pytest.raises(EvaluationError, match=rf'receipt\.json: unsupported driver record version.*{found}'):
            read_historical_end_facts(directory, archived)
    for found in ('campaign-receipt/2', 'campaign-receipt/4', 'campaign-receipt/9', 'campaign-receipt/11', None):
        receipt.write_text(json.dumps(dict(schema=found, outcome='complete')))
        with pytest.raises(EvaluationError, match=rf'receipt\.json.*{found}'):
            read_historical_end_facts(directory, archived)


def test_a_run_with_an_unsupported_terminal_is_an_error_and_an_unbound_receipt_is_not_read(tmp_path):
    directory = ended_run(tmp_path / 'watch', files={'watch-terminal.json': dict(schema='campaign-watch-terminal/1')})
    with pytest.raises(EvaluationError, match=r'watch-terminal\.json.*Invalid campaign-watch-terminal/5 fields'):
        evaluate(directory, FakeBinding(), tmp_path / 'evals')
    # A receipt is read only through the supervisor's terminal that binds it, so a stray one beside none is not.
    directory = ended_run(tmp_path / 'receipt', files={'receipt.json': dict(schema='campaign-receipt/3')})
    assert evaluate(directory, FakeBinding(), tmp_path / 'evals').is_file()


def test_a_listed_sealed_session_reads_its_v3_terminal_and_no_other_session_does(tmp_path, monkeypatch):
    import harness.evaluation.core.sources as sources
    archive_of(tmp_path, monkeypatch, {}, {SESSION: dict(study='sealed', run='old01')})
    listed = dict(schema='campaign-run/5', session=SESSION)
    directory = tmp_path / 'end'
    directory.mkdir()
    terminal = directory / 'watch-terminal.json'
    # A /3 terminal as it was written: only its reason and Pause reason are read.
    written = dict(schema='campaign-watch-terminal/3', session=SESSION, reason='operator_pause', pause_reason='spend',
                   attention='best-effort', watch_seconds=None, accepted=[])
    terminal.write_text(json.dumps(written))
    facts = read_historical_end_facts(directory, listed)
    assert facts.paused is True and facts.pause_reason == 'spend'
    assert not {'attention', 'watch_seconds', 'accepted'} & set(vars(facts))
    # A listed session's terminal must be its own: another session's, or none, is refused.
    for other in ('f' * 32, None):
        terminal.write_text(json.dumps(dict(written, session=other)))
        with pytest.raises(EvaluationError, match=r'watch-terminal\.json.*campaign-watch-terminal/3 session.*differs'):
            read_historical_end_facts(directory, listed)
    terminal.write_text(json.dumps(written))
    with pytest.raises(EvaluationError, match='not listed'):
        read_historical_end_facts(directory, dict(listed, session='f' * 32))
    with pytest.raises(EvaluationError, match='requires manifest'):
        read_historical_end_facts(directory, dict(schema='campaign-run/4', session=SESSION))
    for found in ('campaign-watch-terminal/1', 'campaign-watch-terminal/2'):
        terminal.write_text(json.dumps(dict(schema=found, reason='operator_pause')))
        with pytest.raises(EvaluationError, match=rf'watch-terminal\.json.*{found}'):
            read_historical_end_facts(directory, listed)
    terminal.write_text(json.dumps(dict(schema='campaign-watch-terminal/4', reason='operator_pause', pause_reason='loop')))
    with pytest.raises(EvaluationError, match='unsupported version.*campaign-watch-terminal/4'):
        read_historical_end_facts(directory, listed)
    # Through the pipeline: the listed run evaluates, the same run unlisted is an error, and so is a current run
    # beside that terminal.
    files = {'watch-terminal.json': dict(schema='campaign-watch-terminal/3', session=SESSION, reason='operator_pause',
        pause_reason='fault', attention='best-effort')}
    run = as_archived(ended_run(tmp_path / 'sealed', files=files), OLD_TERMINAL)
    path = evaluate_historical(run, FakeBinding(), tmp_path / 'evals', created_wall=1.0)
    assert survival_of(path)['censor_reason'] == 'owner_pause'
    with pytest.raises(EvaluationError, match=r'watch-terminal\.json.*campaign-watch-terminal/5'):
        evaluate(ended_run(tmp_path / 'current', session='f' * 32, files=files), FakeBinding(), tmp_path / 'current-evals')
    archive_of(tmp_path, monkeypatch, {})
    with pytest.raises(EvaluationError, match=r'manifest\.json.*campaign-run/5.*not listed'):
        evaluate_historical(run, FakeBinding(), tmp_path / 'again')


def test_a_sealed_pre_world_session_reads_its_older_host_trace_and_no_other_session_does(tmp_path):
    """S-MIGRATION, closed archive reads (#838): the 12 sealed `campaign-run/10` sessions carry `player-host/8`
    traces. The index lists that version for them, so they stay readable; the same files under a session the
    index does not list, or with a trace version it does not list, are refused."""
    from harness.evaluation.core import sources
    pre_world = ('campaign-run/10', 'campaign-receipt/7', 'player-driver/7', 'player-host/8', 8, 'campaign-watch-terminal/4')
    listed = '2cda0867c34442f394299555aece7009'  # the paid live curator run (#859)
    assert tuple(historical_index.archive_sessions()[listed].combination.versions.values()) == pre_world
    run = as_archived(ended_run(tmp_path / 'sealed', session=listed), pre_world)
    inputs = read_historical_run(run, digests=False)
    start = inputs.host[inputs.actors[0]][0].fields
    assert (inputs.manifest['schema'], start['schema'], start['telemetry_version']) == ('campaign-run/10', 'player-host/8', 8)
    assert survival_of(evaluate_historical(run, FakeBinding(), tmp_path / 'evals', created_wall=1.0)) is not None
    unlisted = as_archived(ended_run(tmp_path / 'unlisted'), pre_world)
    with pytest.raises(EvaluationError, match=r'manifest\.json.*campaign-run/10.*not listed'):
        read_historical_run(unlisted, digests=False)
    other = as_archived(ended_run(tmp_path / 'other', session=listed), pre_world[:3] + ('player-host/7', 7) + pre_world[5:])
    with pytest.raises(EvaluationError, match=r'host\.jsonl.*unsupported host trace version.*player-host/7'):
        read_historical_run(other, digests=False)


OLD_MANIFEST = ('campaign-run/4', 'campaign-receipt/3', 'player-driver/3', 'player-host/3', 3, 'campaign-watch-terminal/2')
OLD_TERMINAL = ('campaign-run/5', 'campaign-receipt/3', 'player-driver/3', 'player-host/3', 3, 'campaign-watch-terminal/3')
CURRENT_TERMINAL = ('campaign-run/5', 'campaign-receipt/3', 'player-driver/3', 'player-host/3', 3, 'campaign-watch-terminal/4')
BOUND_TERMINAL_ARCHIVE = ('campaign-run/18', 'campaign-receipt/11', 'player-driver/11', 'player-host/16', 16,
                          'campaign-watch-terminal/5')
#: #1267's sealed endurance admissions whose plans are `player-working-state/2`, each its own study and run.
ENDURANCE_1267_SESSIONS = {
    '666e69fded464bb685c63570e0b394b6': 'endurance-continuous-play-1267-r2-e0aadb65-s01',
    'b5ff58bc963a42dfb3ede6cfd8446c61': 'endurance-continuous-play-1267-r2-e0aadb65-s02',
    '3eaef4e8c2ee411f9f03455f36127ad4': 'endurance-continuous-play-1267-r2-e0aadb65-s03',
    'e24db242a9a046b19798ba8ced66a9a1': 'endurance-continuous-play-1267-r3-0774dcaa-s01',
}
PRE_CONTEXT_CUT = ('campaign-run/12', 'campaign-receipt/7', 'player-driver/7', 'player-host/9', 9, 'campaign-watch-terminal/4')
SEVEN_DAY_896 = ('campaign-run/12', 'campaign-receipt/7', 'player-driver/7', 'player-host/11', 11, 'campaign-watch-terminal/4')
MULTI_DAY_ARCHIVE = ('campaign-run/13', 'campaign-receipt/7', 'player-driver/7', 'player-host/12', 12, 'campaign-watch-terminal/4')
MULTI_DAY_SESSIONS = {
    '088ba6385ed4d42f6e728ad34d8fe943': 'multi-day-standard-build-998-admission-01',
    '3bf4413b14c83ceff112ca69a99e2715': 'wave3-wave4-validation-963',
    'a6979727b98c9fde6e8e0f502fea128d': 'multi-day-standard-build-998-admission-04',
    'f0e2b12efcfa5d83de53b49776897fdf': 'multi-day-standard-build-998-admission-03',
    'f91a383e469ae6722febb75cf90a7bbd': 'multi-day-standard-build-998-admission-02',
}

LIVE_VALIDATION_ARCHIVES = {
    '49964eb42a7d4dabaef0c5ff6230a9be': ('live-validation-run-889-aux', 'aborted-launch'),
    'a02d8069d0434813a41acc7009217da6': ('live-validation-run-889', 'run'),
}
SEVEN_DAY_896_ARCHIVES = {
    'b55e1a8d35000e10190c07f499284d60': ('seven-day-896-admission-01', 'seven-day-896-a01-b55e1a8d3500'),
    'c949ed5cecf2cc637b89cb7da82a8add': ('seven-day-896-b-admission-01', 'seven-day-896-b-a01-c949ed5cecf2'),
    '20551a8e9e25b17798593d66d4aca321': ('seven-day-896-b-admission-02', 'seven-day-896-b-a02-20551a8e9e25'),
    'b312d2c8e50907120e580a67bb7f5b4b': ('seven-day-896-b-admission-03', 'seven-day-896-b-a03-b312d2c8e509'),
    '9d8f05986ffa0490c4edcbddddcb5deb': ('seven-day-896-b-admission-04', 'seven-day-896-b-a04-9d8f05986ffa'),
    '4d06a351c23c9927ecc00ef30d0607ad': ('seven-day-896-b-admission-05', 'seven-day-896-b-a05-4d06a351c23c'),
    'aaf541c340e10bccbbfe699f3bda2ec4': ('seven-day-896-b-admission-06', 'seven-day-896-b-a06-aaf541c340e1'),
    '1d14589af7c24170c8a3d28d1e92b3f8': ('seven-day-896-b-admission-07', 'seven-day-896-b-a07-1d14589af7c2'),
    '17610f3033b2e8dc90ac0fcbcb6848de': ('seven-day-896-b-admission-08', 'seven-day-896-b-a08-17610f3033b2'),
    'a6a0013cd0397da8fb47a5e316ab5ef3': ('seven-day-896-b-admission-09', 'seven-day-896-b-a09-a6a0013cd039'),
    '7a28b7bea730dce80c4ea14cbb16e421': ('seven-day-896-b-admission-10', 'seven-day-896-b-a10-7a28b7bea730'),
}


def as_archived(directory: Path, versions: tuple, *, receipt: bool = False) -> Path:
    """Rewrite a fixture run's records to the versions of one archived combination, as its sealed files carry them:
    the manifest and every host trace, and with `receipt` a receipt whose driver record ended the run on its
    request reserve."""
    manifest_schema, receipt_schema, driver_schema, host_schema, telemetry, _ = versions
    rewrite_session_as_v1(directory)
    path = directory / 'manifest.json'
    manifest = json.loads(path.read_text())
    manifest.pop('context', None)
    path.write_text(json.dumps(manifest | dict(schema=manifest_schema)))
    for trace in sorted(directory.glob('actors/*/host.jsonl')):
        lines = trace.read_text().splitlines()
        lines[0] = json.dumps(json.loads(lines[0]) | dict(schema=host_schema, telemetry_version=telemetry))
        trace.write_text(''.join(line + '\n' for line in lines))
    if receipt:
        (directory / 'receipt.json').write_text(json.dumps(dict(schema=receipt_schema, session=manifest['session'],
            outcome='player_external_stop_complete_unassessed',
            accounting=dict(attempts_charged=3, reservation_is_not_invoice=True),
            driver=dict(schema=driver_schema, outcome='player_external_stop_complete_unassessed', attempts_charged=3,
                configured_estimate_usd=0.03, ending_request=dict(trigger='http_attempts'),
                actors=[dict(settled=dict(ok=True, reason='external_stop_complete'),
                             player_finish=dict(disposition='external_stop_complete'))]))))
    return directory


@pytest.mark.parametrize('session', [*MULTI_DAY_SESSIONS, SESSION])
def test_campaign_13_and_host_12_read_only_for_indexed_sessions(tmp_path, session):
    from harness.evaluation.core.sources import read_host
    from harness.historical import archive_entry, read_historical_host, read_historical_manifest

    manifest = dict(schema='campaign-run/13', session=session, context={})
    (tmp_path/'manifest.json').write_text(json.dumps(manifest))
    trace = tmp_path/'host.jsonl'
    trace.write_text(json.dumps(dict(type='host-start', schema='player-host/12', telemetry_version=12,
                                    session=session, actor_id='actor')) + '\n')
    if session not in MULTI_DAY_SESSIONS:
        with pytest.raises(EvaluationError, match=r'campaign-run/13.*not listed'):
            read_historical_manifest(tmp_path)
        with pytest.raises(EvaluationError, match=r'unsupported host trace version.*player-host/12'):
            read_host(trace, 'unknown')
        return
    assert read_historical_manifest(tmp_path) == manifest
    actor, events = read_historical_host(trace, 'unknown', archive_entry(manifest))
    assert actor == 'actor' and events[0].fields['telemetry_version'] == 12


def test_the_shipped_archive_index_preserves_exact_approved_sessions():
    from collections import Counter
    import harness.evaluation.core.sources as sources
    sessions = historical_index.archive_sessions()
    assert len(sessions) == 196 and all(len(key) == 32 and set(key) <= set('0123456789abcdef') for key in sessions)
    assert all(key == item.session for key, item in sessions.items())
    assert len({(item.study, item.run) for item in sessions.values()}) == 196
    spend_limit = ('campaign-run/6','campaign-receipt/4','player-driver/4','player-host/4',4,'campaign-watch-terminal/4')
    memory_adoption = ('campaign-run/7','campaign-receipt/5','player-driver/5','player-host/5',5,'campaign-watch-terminal/4')
    pre_world = ('campaign-run/10', 'campaign-receipt/7', 'player-driver/7', 'player-host/8', 8, 'campaign-watch-terminal/4')
    agenda_archive = ('campaign-run/14', 'campaign-receipt/7', 'player-driver/7', 'player-host/13', 13, 'campaign-watch-terminal/4')
    board_archive = ('campaign-run/15', 'campaign-receipt/7', 'player-driver/7', 'player-host/14', 14, 'campaign-watch-terminal/4')
    attempt_four_archive = ('campaign-run/19', 'campaign-receipt/11', 'player-driver/11', 'player-host/17', 17, 'campaign-watch-terminal/5')
    coverage_archive = ('campaign-run/19', 'campaign-receipt/11', 'player-driver/11', 'player-host/18', 18, 'campaign-watch-terminal/5')
    # The two sealed player-host/19 combinations share every outer record and differ only in their plan version.
    stale_plan_archive = ('campaign-run/19', 'campaign-receipt/11', 'player-driver/11', 'player-host/19', 19,
                          'campaign-watch-terminal/5', 'player-working-state/4')
    stage_two_archive = (*stale_plan_archive[:-1], 'player-working-state/5')
    assert [tuple(c.versions.items()) for c in historical_index.ARCHIVE_COMBINATIONS] == [
        tuple(zip((*historical_index.ARCHIVE_VERSION_KEYS, 'working_state'), versions)) for versions in (
            OLD_MANIFEST, OLD_TERMINAL, CURRENT_TERMINAL, spend_limit, memory_adoption, pre_world, PRE_CONTEXT_CUT, SEVEN_DAY_896, MULTI_DAY_ARCHIVE, agenda_archive, board_archive, BOUND_TERMINAL_ARCHIVE, attempt_four_archive, coverage_archive, stale_plan_archive, stage_two_archive)]
    assert Counter(tuple(item.combination.versions.values()) for item in sessions.values()) == {
        OLD_MANIFEST: 30, OLD_TERMINAL: 22, CURRENT_TERMINAL: 2, spend_limit: 1, memory_adoption: 80, pre_world: 12,
        PRE_CONTEXT_CUT: 2, SEVEN_DAY_896: 11, MULTI_DAY_ARCHIVE: 5, agenda_archive: 6, board_archive: 9,
        BOUND_TERMINAL_ARCHIVE: 4, attempt_four_archive: 3, coverage_archive: 2, stale_plan_archive: 1, stage_two_archive: 6}
    assert {item.run for item in sessions.values() if tuple(item.combination.versions.values()) == stage_two_archive} == {
        f'authentic-campaign-{arm}-1424-r1-984932c4-s0{n}' for arm in ('ref', 'div') for n in (1, 2, 3)}
    # A combination names the fields read from exactly the records the reader takes in an old version.
    # The frozen reader decodes the last pre-cutover versions in full, so only older records name their fields;
    # a bound-terminal combination's terminal, receipt and driver summary are verified and read whole.
    from harness.historical import evaluation as frozen
    last = dict(manifest='campaign-run/16', receipt=frozen.RECEIPT_SCHEMA, driver=frozen.DRIVER_SCHEMA,
                host='player-host/14', run_ending=frozen.WATCH_TERMINAL_SCHEMA)
    for combination in historical_index.ARCHIVE_COMBINATIONS[:-5]:
        assert set(combination.fields) == {key for key, value in last.items() if combination.versions[key] != value}
        assert (combination.versions['host_telemetry'] != 14) == ('host' in combination.fields)
    bound, attempt_four, coverage, stale_plan, stage_two = historical_index.ARCHIVE_COMBINATIONS[-5:]
    assert bound.versions['run_ending'] == historical_index.BOUND_TERMINAL_SCHEMA and set(bound.fields) == {'manifest', 'host'}
    assert (bound.inputs, bound.working_state) == (
        ('player-host-inputs/8', 'delivered-knowledge/6', 'player-knowledge/5'), 'player-working-state/2')
    assert attempt_four.versions['run_ending'] == historical_index.BOUND_TERMINAL_SCHEMA and set(attempt_four.fields) == {'host'}
    assert (attempt_four.inputs, attempt_four.working_state) == (
        ('player-host-inputs/8', 'delivered-knowledge/6', 'player-knowledge/5'), 'player-working-state/3')
    assert (coverage.inputs, coverage.working_state, set(coverage.fields)) == (
        ('player-host-inputs/8', 'delivered-knowledge/7', 'player-knowledge/5'), 'player-working-state/4', {'host'})
    assert (stale_plan.inputs, stale_plan.working_state, stale_plan.fields) == (coverage.inputs, coverage.working_state, {})
    assert (stage_two.inputs, stage_two.working_state, stage_two.fields) == (coverage.inputs, 'player-working-state/5', {})
    assert [c.versions.get('working_state') for c in (stale_plan, stage_two)] == [stale_plan.working_state, stage_two.working_state]
    assert not any(c.working_state for c in historical_index.ARCHIVE_COMBINATIONS[:-5])
    combinations = historical_index.ARCHIVE_COMBINATIONS
    assert combinations[6].fields['manifest'] == (*combinations[5].fields['manifest'], 'live_knowledge_updates')
    assert combinations[7].fields == combinations[6].fields
    assert combinations[8].fields['manifest'] == (*combinations[7].fields['manifest'], 'context')
    assert combinations[10].inputs == ('player-host-inputs/6', 'delivered-knowledge/5', 'player-knowledge/5')
    assert {key: (item.study, item.run) for key, item in sessions.items()
            if item.combination.versions['manifest'] == 'campaign-run/13'} == {
                key: (name, name) for key, name in MULTI_DAY_SESSIONS.items()}
    assert historical_index.MANIFEST_SCHEMAS == ('campaign-run/4', 'campaign-run/5', 'campaign-run/6', 'campaign-run/7',
                                       'campaign-run/10', 'campaign-run/12', 'campaign-run/13', 'campaign-run/14', 'campaign-run/15',
                                       'campaign-run/18', 'campaign-run/19')
    assert [c.fields.get('run_ending') for c in historical_index.ARCHIVE_COMBINATIONS] == [
        ('reason',), ('session', 'reason', 'pause_reason'), None, None, None, None, None, None, None, None, None, None, None, None, None, None]
    assert ['labels' in c.fields.get('manifest', ()) for c in historical_index.ARCHIVE_COMBINATIONS] == [False] + [True] * 11 + [False] * 4
    assert all('accounting' in c.fields['manifest'] for c in historical_index.ARCHIVE_COMBINATIONS[:3])
    assert 'spend_limit_usd' in historical_index.ARCHIVE_COMBINATIONS[3].fields['manifest']
    # The operator labels are on the 30 older sessions and nowhere else.
    labelled = {key for key, item in sessions.items() if item.labels is not None}
    assert labelled == {key for key, item in sessions.items() if item.combination.versions['manifest'] == 'campaign-run/4'}
    assert len(labelled) == 30
    assert all(set(sessions[key].labels) == {'arm', 'start', 'scenario', 'lineage', 'admission'} for key in labelled)
    assert Counter(item.study for item in sessions.values() if item.combination.versions['manifest'] in (
            'campaign-run/4', 'campaign-run/5', 'campaign-run/6')) == {
        '372-382-dev-loop': 37, '522-held-out': 8, '397-seven-day': 7, 'supervised-launch-check-558': 2, 'spend-limit-run-555': 1}
    assert {session: (item.study, item.run) for session, item in sessions.items()
            if tuple(item.combination.versions.values()) == BOUND_TERMINAL_ARCHIVE} == {
                session: (name, name) for session, name in ENDURANCE_1267_SESSIONS.items()}
    assert {session for session, item in sessions.items() if tuple(item.combination.versions.values()) == pre_world} == {
        'd16ea238c2794897a7839549df297a69', '86c65109a79743ed9fd60d9cdadcc5bd', '8a4badef08b94ed78a8a031bf6751354',
        '747a4e62780740e9bab2e83a12d3d466', '60715e9f959e4fc1844ee8d1a327f061', 'e3da8d1f2714457da32a0f8ec812209d',
        '28c285bd86824a8793ec9d398ce27eb8', '9613db5a64244830b0a7865fa09e8d00', 'bc5d04d07c3e454d96447f3f05e22002',
        '813c7e1ed845445e966cedb0a85b82d1', 'ec996e56741745bb9f99b485cfdc13f6', '2cda0867c34442f394299555aece7009',
    }
    assert {session: (item.study, item.run) for session, item in sessions.items()
            if tuple(item.combination.versions.values()) == PRE_CONTEXT_CUT} == {
        session: (study, f'live-validation-run-889-{session[:12]}') for session, (study, _) in LIVE_VALIDATION_ARCHIVES.items()}
    assert {session: (item.study, item.run) for session, item in sessions.items()
            if tuple(item.combination.versions.values()) == SEVEN_DAY_896} == SEVEN_DAY_896_ARCHIVES


def test_only_the_listed_sessions_can_read_pre_context_cut_host_traces(tmp_path):
    from harness.evaluation.core.sources import HostTraceUnsupported, read_host
    from harness.historical import run_archive_entry, read_historical_host

    trace = tmp_path/'actors'/'actor-1'/'host.jsonl'
    trace.parent.mkdir(parents=True)
    session = 'a02d8069d0434813a41acc7009217da6'
    start = dict(type='host-start', schema='player-host/9', telemetry_version=9, session=session, actor_id='b'*32)
    trace.write_text(json.dumps(start) + '\n')
    manifest = tmp_path/'manifest.json'
    manifest.write_text(json.dumps(dict(schema='campaign-run/12', session=SESSION)))
    with pytest.raises(EvaluationError, match='campaign-run/12.*not listed'):
        read_historical_host(trace, '001', run_archive_entry(tmp_path))
    manifest.write_text(json.dumps(dict(schema='campaign-run/12', session=session)))
    entry = run_archive_entry(tmp_path)
    actor, (event,) = read_historical_host(trace, '001', entry)
    assert actor == start['actor_id'] and event.fields == start
    trace.write_text(json.dumps(dict(start, session=SESSION)) + '\n')
    with pytest.raises(HostTraceUnsupported, match='player-host/9'):
        read_historical_host(trace, '001', entry)


def test_only_the_listed_896_sessions_can_read_campaign_run_12_with_host_11(tmp_path):
    import harness.evaluation.core.sources as sources

    listed = '7a28b7bea730dce80c4ea14cbb16e421'
    run = as_archived(ended_run(tmp_path / 'listed', session=listed), SEVEN_DAY_896)
    inputs = read_historical_run(run, digests=False)
    assert inputs.manifest['schema'] == 'campaign-run/12'
    assert survival_of(evaluate_historical(run, FakeBinding(), tmp_path / 'evals', created_wall=1.0)) is not None
    unlisted = as_archived(ended_run(tmp_path / 'unlisted', session='e' * 32), SEVEN_DAY_896)
    with pytest.raises(EvaluationError, match=r'manifest\.json.*campaign-run/12.*not listed'):
        read_historical_run(unlisted, digests=False)


def sealed_store() -> Path:
    from tools.evidence import default_store
    return default_store()


def recorded_versions(directory: Path) -> dict:
    """The record versions one run directory's files carry, read as plain JSON."""
    receipt = json.loads((directory / 'receipt.json').read_text())
    starts = []
    for trace in sorted(directory.glob('actors/*/host.jsonl')):
        with trace.open('rb') as stream:
            starts.append(json.loads(stream.readline()))
    assert all(start['type'] == 'host-start' for start in starts), directory
    hosts = {(start['schema'], start['telemetry_version']) for start in starts}
    assert len(hosts) <= 1, directory
    versions = dict(manifest=json.loads((directory/'manifest.json').read_text())['schema'], receipt=receipt['schema'])
    if receipt.get('driver'): versions['driver'] = receipt['driver']['schema']
    if hosts:
        (host, telemetry), = hosts
        versions.update(host=host, host_telemetry=telemetry)
    terminal = directory/'watch-terminal.json'
    if terminal.is_file(): versions['run_ending'] = json.loads(terminal.read_text())['schema']
    return versions



@pytest.mark.skipif(not (sealed_store() / '522-held-out' / 'computer-sessions').is_dir(),
                    reason='sealed evidence store not on this checkout')
def test_the_archive_index_matches_the_sealed_store():
    import harness.evaluation.core.sources as sources
    from harness.historical.ledger import read_ledger
    store, sessions = sealed_store(), historical_index.archive_sessions()
    ledger = {row['session']: row for row in read_ledger()}
    listed = set()
    manifests = {}
    for path in store.rglob('manifest.json'):
        value = json.loads(path.read_text())
        if isinstance(value, dict) and str(value.get('schema', '')).startswith('campaign-run/'):
            manifests[value['session']] = path.parent
    for session, item in sessions.items():
        directory = manifests[session]
        assert directory.relative_to(store).parts[0] == item.study
        manifest = read_historical_manifest(directory)
        assert manifest['session'] == session, directory
        versions = recorded_versions(directory)
        if manifest['schema'] == 'campaign-run/10':
            row = ledger[session]
            assert item.run == row['run'] and manifest['labels']['admission'] == row['admission']
            assert directory.name == (f"admission-{row['admission']}" if row['admission'] is not None else 'run')
            assert versions == item.combination.versions
            inputs = read_historical_run(directory, digests=False)
            assert all(not ids for ids in inputs.carry.values())
        elif session in LIVE_VALIDATION_ARCHIVES:
            assert directory.relative_to(store) == Path(*LIVE_VALIDATION_ARCHIVES[session])
            assert all(item.combination.versions[key] == value for key, value in versions.items()), directory
            for trace in directory.glob('actors/*/host.jsonl'):
                assert next(historical.iter_historical_host(trace, trace.parent.name, item)).fields['schema'] == 'player-host/9'
        elif session in SEVEN_DAY_896_ARCHIVES:
            assert directory.relative_to(store) == Path(item.study, 'run')
            assert item.run == ledger[session]['run']
            assert all(item.combination.versions[key] == value for key, value in versions.items()), directory
            for trace in directory.glob('actors/*/host.jsonl'):
                assert next(historical.iter_historical_host(trace, trace.parent.name, item)).fields['schema'] == 'player-host/11'
        elif manifest['schema'] == 'campaign-run/14':
            assert directory.relative_to(store) == Path(item.run, 'run')
            assert versions == item.combination.versions
            inputs = read_historical_run(directory, digests=False)
            assert inputs.actors and inputs.session == session
            from harness.historical.evaluation import _opening_knowledge
            for name, actor in zip(sorted(directory.glob('actors/*/host.jsonl')), inputs.actors, strict=True):
                pins = json.loads(name.with_name('frozen.json').read_bytes())
                assert pins['schema'] == 'player-host-inputs/5' and pins['actor_id'] == actor
                value = historical.read_historical_knowledge(name.parent,
                    pins['files']['delivered-knowledge.json'], 'delivered-knowledge/4')
                assert value['schema'] == 'delivered-knowledge/4'
            delivery = json.loads((directory/'delivered-knowledge.json').read_bytes())
            assert delivery['schema'] == 'delivered-knowledge/4'
            if delivery['version'] is not None:
                assert _opening_knowledge(directory, manifest, item)[0] == delivery['version']
        elif manifest['schema'] == 'campaign-run/15':
            assert directory.relative_to(store) == Path(item.study, 'run')
            assert item.run == ledger[session]['run']
            assert versions == item.combination.versions
            inputs = read_historical_run(directory, digests=False)
            assert inputs.actors and inputs.session == session
            raw = json.loads((directory/'receipt.json').read_text())
            assert inputs.end.outcome == raw['outcome']
            assert inputs.end.settled == tuple(a['settled'] for a in raw['driver']['actors'])
        elif manifest['schema'] == 'campaign-run/18':
            # The bound terminal names its receipt, whose `driver_ref` names the separate driver summary.
            assert directory.relative_to(store) == Path(item.study) and item.run == ENDURANCE_1267_SESSIONS[session]
            assert versions == {key: value for key, value in item.combination.versions.items() if key != 'driver'}
            raw = json.loads((directory/'receipt.json').read_text())
            assert json.loads((directory/raw['driver_ref']['ref']).read_text())['schema'] == item.combination.versions['driver']
            # The ending is the verified terminal's outcome, as a live run's is, not the receipt's own.
            terminal = json.loads((directory/'watch-terminal.json').read_text())
            assert read_historical_end_facts(directory, manifest).outcome == terminal['outcome']
            for trace in directory.glob('actors/*/host.jsonl'):
                assert next(historical.iter_historical_host(trace, trace.parent.name, item)).fields['schema'] == 'player-host/16'
            plans = historical.read_historical_plans(directory)
            assert {plan.state['schema'] for plan in plans} == {'player-working-state/2'}
            assert [plan.source for plan in plans[:3]] == ['opening', 'actor-opening', 'actor-final']
        elif session in MULTI_DAY_SESSIONS:
            assert directory.relative_to(store) == Path(item.study, 'run')
            assert versions == item.combination.versions
            for trace in directory.glob('actors/*/host.jsonl'):
                assert next(historical.iter_historical_host(trace, trace.parent.name, item)).fields['schema'] == 'player-host/12'
        else:
            assert directory.name == item.run
            assert all(item.combination.versions[key] == value for key, value in versions.items()), directory
        facts = read_historical_end_facts(directory, manifest)
        assert isinstance(facts.paused, bool) and (facts.pause_reason is None or facts.paused)
        listed.add(directory)
    # Unindexed bundles may be readable as current sealed runs. Older schemas still require an exact index entry.
    refused = set()
    for path in sorted(store.rglob('manifest.json')):
        try:
            found = json.loads(path.read_text())
        except ValueError:
            continue
        if path.parent in listed or not isinstance(found, dict) or not str(found.get('schema')).startswith('campaign-run/'):
            continue
        assert found.get('session') not in sessions, path
        try:
            inputs = sources.read_run(path.parent, digests=False)
        except EvaluationError:
            refused.add(path.parent.name)
            continue
        assert found['schema'] == sources.MANIFEST_SCHEMA, path
        assert not (path.parent / sources.snapshot.STORE_READ_LOCK).exists(), path
        _, receipt = sources.read_terminal(path.parent, found)
        assert receipt['store_seal']['sealed'] is True, path
        settled = receipt['store_seal'].get('settled_through')
        assert type(settled) is int and settled >= 0 and inputs.settled_through == settled, path
    assert refused >= {'terra164-development', 'alex164-ongoing', 'alex164-replacement', 'terra164-next', 'lh0a2',
                       'lh1a1-build1'}


def archive_of(tmp_path: Path, monkeypatch, labelled: dict, sealed: dict | None = None, launch: dict | None = None) -> Path:
    """Point the reader at an index of its own: `labelled` are campaign-run/4 sessions (`run` and their operator
    labels), `sealed` campaign-run/5 sessions with a campaign-watch-terminal/3 terminal and `launch` ones with a
    campaign-watch-terminal/4 terminal (`study` and `run`)."""
    import harness.evaluation.core.sources as sources
    entries = {session: dict(study='sealed', run=item['run'], versions=dict(zip(historical_index.ARCHIVE_VERSION_KEYS, OLD_MANIFEST)),
        labels={key: value for key, value in item.items() if key != 'run'}) for session, item in labelled.items()}
    for versions, group in ((OLD_TERMINAL, sealed), (CURRENT_TERMINAL, launch)):
        entries.update({session: dict(item, versions=dict(zip(historical_index.ARCHIVE_VERSION_KEYS, versions)))
            for session, item in (group or {}).items()})
    path = tmp_path / 'archive-sessions.json'
    path.write_text(json.dumps(dict(schema=historical_index.ARCHIVE_INDEX_SCHEMA, sessions=entries)))
    monkeypatch.setattr(historical_index, 'ARCHIVE_INDEX', path)
    return path


def test_an_index_entry_with_an_unlisted_version_combination_is_refused_at_load(tmp_path, monkeypatch):
    import harness.evaluation.core.sources as sources
    path = archive_of(tmp_path, monkeypatch, {SESSION: dict(run='old01', arm='pilot')}, {'b' * 32: dict(study='sealed', run='old02')})
    assert {key: item.labels for key, item in historical_index.archive_sessions().items()} == {SESSION: dict(arm='pilot'), 'b' * 32: None}
    index = json.loads(path.read_text())

    def rewritten(session: str, **changes) -> None:
        entry = {key: value for key, value in dict(index['sessions'][session], **changes).items() if value is not None}
        path.write_text(json.dumps(dict(index, sessions=dict(index['sessions'], **{session: entry}))))

    # A campaign-run/4 manifest beside a /3 terminal, an older receipt, another telemetry version, a missing version:
    # no sealed session has any of them, so the index is refused whole and nothing is read through it.
    versions = index['sessions'][SESSION]['versions']
    for changed in (dict(versions, run_ending='campaign-watch-terminal/3'), dict(versions, receipt='campaign-receipt/2'),
                    dict(versions, host_telemetry=2), {key: value for key, value in versions.items() if key != 'driver'}, None):
        rewritten(SESSION, versions=changed)
        with pytest.raises(EvaluationError, match=r'archive-sessions\.json.*version combination that is not accepted'):
            historical_index.archive_sessions()
        with pytest.raises(EvaluationError, match=r'archive-sessions\.json'):
            read_historical_end_facts(tmp_path, dict(schema='campaign-run/5', session='b' * 32))
    # The labels belong to the campaign-run/4 combination and to no other.
    for session, changes in ((SESSION, dict(labels=None)), ('b' * 32, dict(labels=dict(arm='pilot')))):
        rewritten(session, **changes)
        with pytest.raises(EvaluationError, match=rf'archive-sessions\.json.*{session}.*must hold exactly'):
            historical_index.archive_sessions()
    # Another index version, or no index, is an error naming the file.
    path.write_text(json.dumps(dict(index, schema='archive-sessions/2')))
    with pytest.raises(EvaluationError, match=r"archive-sessions\.json: unsupported archive index version 'archive-sessions/2'"):
        historical_index.archive_sessions()
    path.unlink()
    with pytest.raises(EvaluationError, match=r'archive-sessions\.json: missing archive index'):
        historical_index.archive_sessions()


def archived_run(directory: Path, session: str = SESSION) -> Path:
    run = Run(directory, session=session)
    a = run.actor()
    for index, t in enumerate((3600, 3660, 3720)):
        run.step(a, 'input', [key('j')], F('in_play', t, identity=1, fill=index))
    run.finish()
    rewrite_session_as_v1(directory)
    manifest = json.loads((directory / 'manifest.json').read_text())
    manifest.update(schema='campaign-run/4', max_http_attempts=250)
    (directory / 'manifest.json').write_text(json.dumps(manifest))
    trace = directory/'actors'/'actor-1'/'host.jsonl'
    events = [json.loads(line) for line in trace.read_text().splitlines()]
    events[0].update(schema='player-host/3', telemetry_version=3)
    trace.write_text(''.join(json.dumps(e) + '\n' for e in events))
    return directory


def test_a_campaign_run_4_manifest_is_read_only_for_a_listed_session(tmp_path, monkeypatch):
    listed = dict(run='old01', arm='pilot', start='S1', scenario='Evacuee', lineage=None, admission=None)
    archive_of(tmp_path, monkeypatch, {SESSION: listed})
    path = evaluate_historical(archived_run(tmp_path / 'old01'), FakeBinding(), tmp_path / 'evals', created_wall=1.0)
    connection = open_readonly(path)
    assert read_run_facts(connection)['labels'] == dict(
        arm='pilot', start='S1', scenario='Evacuee', lineage=None, admission=None, world=None)
    assert read_run_facts(connection)['manifest_schema'] == 'campaign-run/4'
    assert read_run_facts(connection)['max_http_attempts'] == 250
    connection.close()
    metrics = metrics_of(path)
    assert metrics['memory.reads'].value == metrics['memory.writes'].value == metrics['programs.runs'].value == 0
    assert 'knowledge.reads' not in metrics
    # The directory name is not the key: a renamed run directory is the same listed session.
    renamed = evaluate_historical(archived_run(tmp_path / 'renamed'), FakeBinding(), tmp_path / 'other', created_wall=1.0)
    assert metrics_of(renamed)['survival.game_hours'].value['hours'] == pytest.approx(120 / 3600)


def test_a_campaign_run_4_manifest_of_an_unlisted_session_is_an_error(tmp_path, monkeypatch):
    archive_of(tmp_path, monkeypatch, {'f' * 32: dict(run=SESSION)})
    with pytest.raises(EvaluationError, match=r'manifest\.json.*campaign-run/4.*not listed'):
        evaluate_historical(archived_run(tmp_path / SESSION), FakeBinding(), tmp_path / 'evals')
    archive_of(tmp_path, monkeypatch, {})
    with pytest.raises(EvaluationError, match='campaign-run/4'):
        evaluate_historical(archived_run(tmp_path / 'again'), FakeBinding(), tmp_path / 'evals')


def test_an_archived_session_reads_its_v2_terminal_for_the_owner_pause(tmp_path, monkeypatch):
    archive_of(tmp_path, monkeypatch, {SESSION: dict(run='old01', arm='pilot', start='S1', scenario='Evacuee',
                                                     lineage=None, admission=None)})
    directory = archived_run(tmp_path / 'old01')
    (directory / 'watch-terminal.json').write_text(json.dumps(
        dict(schema='campaign-watch-terminal/2', reason='operator_pause')))
    path = evaluate_historical(directory, FakeBinding(), tmp_path / 'evals', created_wall=1.0)
    assert survival_of(path)['censor_reason'] == 'owner_pause'


def test_a_current_run_with_a_v2_terminal_is_an_error(tmp_path, monkeypatch):
    # An indexed session cannot be relabeled as a current run.
    archive_of(tmp_path, monkeypatch, {SESSION: dict(run='old01')})
    directory = ended_run(tmp_path / 'current', files={'watch-terminal.json': dict(
        schema='campaign-watch-terminal/2', reason='operator_pause')})
    assert json.loads((directory / 'manifest.json').read_text())['schema'] == 'campaign-run/20'
    with pytest.raises(EvaluationError, match='watch-terminal.json.*campaign-watch-terminal/5'):
        evaluate(directory, FakeBinding(), tmp_path / 'evals')


@pytest.mark.parametrize('versions', [OLD_MANIFEST, OLD_TERMINAL, CURRENT_TERMINAL])
def test_an_archived_session_of_each_combination_is_read_in_the_versions_the_index_lists(tmp_path, monkeypatch, versions):
    """One session of each combination, with every record in its sealed version: a reservation manifest, a /3
    receipt and driver record, telemetry-3 host traces and the combination's own run-ending record."""
    import harness.evaluation.core.sources as sources
    labels = dict(arm='pilot', start='S1', scenario='Evacuee', lineage=None, admission=None)
    listed = dict(study='sealed', run='old01')
    archive_of(tmp_path, monkeypatch, *({SESSION: dict(run='old01', **labels)} if versions == OLD_MANIFEST else {},
        {SESSION: listed} if versions == OLD_TERMINAL else {}, {SESSION: listed} if versions == CURRENT_TERMINAL else {}))

    def build(directory: Path, session: str = SESSION) -> Path:
        run = Run(directory, session=session)
        a = run.actor()
        for index, t in enumerate((3600, 3660, 3720)):
            run.step(a, 'input', [key('j')], F('in_play', t, identity=1, fill=index))
        run.finish(accounting=dict(prior_attempts=0, prior_reserved_usd='10', ceiling_usd='25.5', prospective_reserved_usd='12'),
            limits=LIMITS, **({} if versions == OLD_MANIFEST else dict(labels=labels)))
        terminal = dict(schema=versions[-1], reason='operator_pause')
        if versions != OLD_MANIFEST:
            terminal.update(session=session, pause_reason='spend')
        as_archived(directory, versions, receipt=True)
        if versions[-1] == 'campaign-watch-terminal/4':
            terminal['custodian_receipt'] = json.loads((directory / 'receipt.json').read_bytes())
        (directory / 'watch-terminal.json').write_text(json.dumps(terminal))
        return directory

    directory = build(tmp_path / 'old01')
    inputs = read_historical_run(directory)
    assert inputs.manifest['schema'] == versions[0] and inputs.host[inputs.actors[0]][0].fields['schema'] == 'player-host/3'
    assert (inputs.end.outcome, inputs.end.ending_trigger, inputs.end.finishes, inputs.end.paused, inputs.end.pause_reason) == (
        'player_external_stop_complete_unassessed', 'http_attempts', ('external_stop_complete',), True,
        None if versions == OLD_MANIFEST else 'spend')
    path = evaluate_historical(directory, FakeBinding(), tmp_path / 'evals', created_wall=1.0)
    connection = open_readonly(path)
    facts = read_run_facts(connection)
    connection.close()
    # The spend allowance of an archived run is still its ceiling minus what earlier admissions had reserved.
    assert (facts['manifest_schema'], facts['labels'], facts['declared_ceiling_usd'], facts['prior_reserved_usd'],
            facts['spend_allowance_usd'], facts['limits']) == (versions[0], dict(labels, world=None), 25.5, 10.0, 15.5, LIMITS)
    assert survival_of(path)['censor_reason'] == 'owner_pause'
    # The same files under a session the index does not list are refused, and so is a listed session's trace that
    # names another session.
    with pytest.raises(EvaluationError, match=rf'manifest\.json.*{versions[0]}.*not listed'):
        read_historical_run(build(tmp_path / 'other', session='f' * 32))
    trace = directory / 'actors' / 'actor-1' / 'host.jsonl'
    lines = trace.read_text().splitlines()
    trace.write_text(''.join(line + '\n' for line in [json.dumps(json.loads(lines[0]) | dict(session='f' * 32)), *lines[1:]]))
    with pytest.raises(EvaluationError, match=r'host\.jsonl: unsupported host trace version.*player-host/3'):
        read_historical_run(directory)


def test_run_end_events_for_finishes_and_orderly_stops(tmp_path):
    control = dict(control_id='c' * 32, control_type='orderly_stop')
    path = evaluate(ended_run(tmp_path / 'one', controls=[control],
        finish=[dict(disposition='external_stop_complete', control_id='c' * 32)]), FakeBinding(), tmp_path / 'evals', created_wall=1.0)
    ends = events_of(path, 'run_end')
    assert [(e['payload']['reason'], e['payload']['orderly_stop'], e['payload']['control_id']) for e in ends] == [
        ('external_stop_complete', True, 'c' * 32)]
    assert events_of(path, 'custody_stop') == []
    two = evaluate(ended_run(tmp_path / 'two', finish=[dict(disposition='cannot_continue', control_id=None)]), FakeBinding(),
        tmp_path / 'e2', created_wall=1.0)
    assert [(e['payload']['reason'], e['payload']['orderly_stop']) for e in events_of(two, 'run_end')] == [('cannot_continue', False)]


def test_run_facts_labels_and_host_rows(tmp_path):
    def build(directory):
        run = Run(directory)
        a = run.actor()
        run.host[a][0].update(model='m/x', provider='p', provider_routing=dict(only=['p']))
        run.step(a, 'input', [key('j')], F('in_play', 3600, fill=1))
        run.call(a, 'computer_input', dict(actions=[]), dict(operation_id='o' * 32), error=True)
        run.host[a].append(run.event(a, 'tool-refused', iso(BASE + 20), request_id='request-1', tool_call_id='gone',
            tool='computer_input', reason='orderly-stop', dispatched=False, delivery='undelivered'))
        run.host[a].append(run.event(a, 'provider-retry', iso(BASE + 21), stage='eligible', request_id='request-1',
            retry_class='stream-start-error'))
        run.host[a].append(run.event(a, 'context-image-projection', iso(BASE + 22), request_id='request-1', omitted_images=2))
        run.finish(labels=dict(arm='X', start='S1', scenario='s', lineage=None, world='farm'),
            effort='medium', files={'context.txt': 'g' * 64, 'prompt.txt': 'p' * 64},
            authorization=AUTHORIZATION, storage=STORAGE, recovery=RECOVERY,
            finish_up=dict(grace_seconds=60))
        return directory
    path = run_and_evaluate(tmp_path, build)
    connection = open_readonly(path)
    facts = read_run_facts(connection)
    assert facts['labels'] == dict(lineage=None, world='farm')
    assert (facts['model'], facts['provider'], facts['route'], facts['effort']) == ('m/x', 'p', dict(only=['p']), 'medium')
    assert (facts['guide_sha256'], facts['assignment_sha256']) == ('g' * 64, 'p' * 64)
    # A current run records the frozen bindings that replaced the per-package limits.
    assert (facts['manifest_schema'], facts['lineage'], facts['authorization']) == (
        'campaign-run/20', CLAIM, AUTHORIZATION)
    assert 'operation_bounds' not in facts
    assert (facts['storage'], facts['recovery'], facts['finish_up']) == (STORAGE, RECOVERY, dict(grace_seconds=60))
    assert not {'limits', 'spend_allowance_usd', 'declared_ceiling_usd', 'prior_reserved_usd'} & set(facts)
    assert read_metadata(connection)['labels'] == facts['labels'] and read_metadata(connection)['arm'] is None
    calls = read_tool_calls(connection)
    by_status = {c.status: c for c in calls}
    assert len(calls) == 3 and set(by_status) == {'ok', 'error', 'refused'} and {c.tool for c in calls} == {'computer_input'}
    assert by_status['ok'].operation_id == f'{0x1001:032x}' and by_status['error'].operation_id == 'o' * 32
    assert by_status['error'].result_bytes > 0 and by_status['error'].latency_ms is not None
    assert by_status['refused'].latency_ms is None and by_status['refused'].tool_call_id == 'gone'
    requests = read_requests(connection)
    assert [(r.request_id, r.attempt, r.manifest, r.dollars) for r in requests] == [('request-1', 1, 'absent', 0.01)]
    assert (requests[0].retry_class, requests[0].omitted_images, requests[0].cache_write) == ('stream-start-error', 2, 1000)
    connection.close()
    assert metrics_of(path)['tools.calls', 'computer_input'].value == dict(calls=3, refused=1, errors=1)
    assert metrics_of(path)['tools.calls', 'player_source+zoom'].value == 0


def test_archived_manifests_use_supplied_labels(tmp_path, monkeypatch):
    archive_of(tmp_path, monkeypatch, {SESSION: dict(run='old01', arm='pilot')})
    directory = archived_run(tmp_path / 'old01')
    path = evaluate_historical(directory, FakeBinding(), tmp_path / 'evals', created_wall=1.0,
                               labels=dict(arm='Old', start='S2'))
    connection = open_readonly(path)
    assert read_run_facts(connection)['labels']['arm'] == 'Old' and read_metadata(connection)['arm'] == 'Old'
    connection.close()


def test_manifest_replay_is_exact_and_rejects_a_broken_chain():
    from harness.evaluation.core.context import replay_manifests
    from harness.evaluation.core.sources import HostEvent

    def event(line, **fields):
        return HostEvent('actor', line, 'context-manifest', None, None, dict(type='context-manifest', **fields))

    def part(index, role, kind, **extra):
        return dict(index=index, role=role, kind=kind, bytes=10 + index, sha256=f'{index:064x}', **extra)
    first = [part(0, 'system', 'text'), part(1, 'user', 'text'), part(2, 'assistant', 'tool_call', tool_call_id='t1', tool='x')]
    second = [part(3, 'tool', 'tool_result_text', tool_call_id='t1', tool='x'),
        part(4, 'tool', 'image', state='sent', tool_call_id='t1', image_index=0, source_id='s-1')]
    events = [
        event(1, request_id='request-1', base_request_id=None, reused_prefix_parts=0, part_count=3, parts=first),
        event(2, request_id='request-2', base_request_id='request-1', reused_prefix_parts=3, part_count=5, parts=second),
        event(3, request_id='request-3', base_request_id='request-2', reused_prefix_parts=5, part_count=5),  # a retry resends
        event(4, request_id='request-4', base_request_id='request-3', reused_prefix_parts=4, part_count=5,
            parts=[part(4, 'tool', 'image', state='omitted', tool_call_id='t1', image_index=0)], omitted_image_indexes=[4]),
        event(5, request_id='request-5', base_request_id='request-4', reused_prefix_parts=5, part_count=5)]
    replayed = replay_manifests(events)
    assert [replayed[f'request-{n}']['part_count'] for n in range(1, 6)] == [3, 5, 5, 5, 5]
    assert replayed['request-3']['parts'] == replayed['request-2']['parts'] and replayed['request-3']['omitted_image_indexes'] == []
    assert replayed['request-4']['parts'][4]['state'] == 'omitted' and replayed['request-4']['parts'][:4] == replayed['request-2']['parts'][:4]
    assert replayed['request-5']['omitted_image_indexes'] == [4]  # absent means unchanged from the base
    assert [p['index'] for p in replayed['request-5']['parts']] == [0, 1, 2, 3, 4]
    for broken in (event(9, request_id='r', base_request_id='nope', reused_prefix_parts=0, part_count=0),
            event(9, request_id='r', base_request_id='request-1', reused_prefix_parts=9, part_count=9),
            event(9, request_id='r', base_request_id='request-1', reused_prefix_parts=3, part_count=4, parts=[])):
        with pytest.raises(EvaluationError):
            replay_manifests([*events[:1], broken])


def test_context_is_exact_with_a_manifest_and_reconstructed_without(tmp_path):
    from harness.evaluation.core.context import request_context
    from harness.evaluation.core.sources import read_run

    def build(directory):
        run = Run(directory)
        a = run.actor()
        run.step(a, 'input', [key('j')], F('in_play', 3600, fill=1))
        run.host[a].append(run.event(a, 'context-image-projection', iso(BASE + 30), request_id='request-2', omitted_images=1,
            omissions=[dict(tool_call_id='call-1', image_index=0, sha256='a' * 64)]))
        run.host[a].append(run.event(a, 'request-start', iso(BASE + 31), request_id='request-2', logical_request_id='request-2'))
        run.host[a].append(run.event(a, 'context-manifest', iso(BASE + 31), request_id='request-2', base_request_id=None,
            reused_prefix_parts=0, part_count=1, parts=[dict(index=0, role='system', kind='text', bytes=5, sha256='b' * 64)]))
        run.finish()
        return directory
    directory = build(tmp_path / 'run')
    inputs = read_run(directory)
    actor = inputs.actors[0]
    exact = request_context(directory, actor, inputs.host[actor], 'request-2')
    assert exact['exact'] is True and exact['part_count'] == 1 and exact['parts'][0]['sha256'] == 'b' * 64
    built = request_context(directory, actor, inputs.host[actor], 'request-1')
    assert built['exact'] is False and built['missing'] == ['assistant_text', 'reasoning']
    assert [(p['role'], p['kind']) for p in built['parts']] == [('system', 'text'), ('user', 'text')]
    assert built['parts'][0]['bytes'] == 5 and built['parts'][1]['bytes'] == len('ASSIGNMENT 1')
    with pytest.raises(EvaluationError, match='no request'):
        request_context(directory, actor, inputs.host[actor], 'request-99')


def test_the_evaluation_decoder_rejects_what_it_would_have_to_guess():
    from harness.evaluation.core.records import loads
    assert loads(None) is None and loads(b'{"a": [1, 2.5]}', 'x') == {'a': [1, 2.5]}
    for text, reason in (('{"a": 1, "a": 2}', 'duplicate key'), ('{"a": NaN}', 'non-finite'), ('{"a": Infinity}', 'non-finite'),
            ('{"a": ', 'Expecting value'), (b'\xff', 'codec')):
        with pytest.raises(EvaluationError, match=f'where-it-came-from: malformed JSON .*{reason}'):
            loads(text, 'where-it-came-from')


def test_json_files_are_read_through_one_bounded_reader(tmp_path):
    from harness.evaluation.core.sources import read_json_file, read_json_lines
    path = tmp_path / 'value.json'
    path.write_text('{"a": 1}')
    assert read_json_file(path) == {'a': 1}
    with pytest.raises(EvaluationError, match='larger than 4 bytes'):
        read_json_file(path, 4)
    path.write_text('{"a": 1}\n\n[2]\n')
    assert read_json_lines(path) == [{'a': 1}, [2]]
    with pytest.raises(EvaluationError, match='larger than 4 bytes'):
        read_json_lines(path, 4)
    path.write_text('{"a": 1}\n{"b"\n')
    with pytest.raises(EvaluationError, match=r'value\.json:2'):
        read_json_lines(path)


def test_input_digests_are_the_sha256_of_each_file(tmp_path):
    from harness.evaluation.core.sources import read_run
    run = Run(tmp_path / 'run')
    a = run.actor()
    run.step(a, 'input', [key('j')], F('in_play', 3600, fill=1))
    run.finish()
    directory = tmp_path / 'run'
    inputs = read_run(directory)
    assert inputs.digests['manifest.json'] == hashlib.sha256((directory / 'manifest.json').read_bytes()).hexdigest()
    assert inputs.digests['session.sqlite3'] == hashlib.sha256((directory / 'session.sqlite3').read_bytes()).hexdigest()
    assert set(read_run(directory, digests=False).digests.values()) == {''}
    run.store.close()


def test_the_host_parser_reads_z_times_and_names_unsupported_traces(tmp_path):
    from harness.evaluation.core.sources import HostTraceUnsupported, read_host
    start = dict(type='host-start', schema='player-host/20', telemetry_version=20, actor_id='actor-1', monotonic_ms=0,
        wall_time='2026-11-07T01:02:03.500Z')
    path = tmp_path / 'host.jsonl'
    path.write_text(json.dumps(start) + '\n' + json.dumps(dict(type='settled', monotonic_ms=1, wall_time='not a time')) + '\n')
    actor, events = read_host(path, 'hint')
    assert actor == 'actor-1' and events[0].wall == pytest.approx(datetime(2026, 11, 7, 1, 2, 3, 500000, timezone.utc).timestamp())
    assert events[1].wall is None and events[1].line == 2
    for lines, kind in (([], 'empty'), ([dict(type='thread.started')], 'format'),
            ([dict(start, schema='player-host/3', telemetry_version=3)], 'version'), ([dict(start, schema='player-host/3')], 'version'),
            ([dict(start, schema='player-host/8', telemetry_version=8)], 'version'),
            ([dict(start, schema='player-host/11', telemetry_version=11)], 'version'),
            ([dict(start, schema='player-host/14', telemetry_version=14)], 'version'),
            ([dict(start, schema='player-host/16', telemetry_version=16)], 'version'),
            ([dict(start, telemetry_version=3)], 'version'), ([dict(start, telemetry_version=20.0)], 'version')):
        path.write_text(''.join(json.dumps(line) + '\n' for line in lines))
        with pytest.raises(HostTraceUnsupported) as error:
            read_host(path, 'hint')
        assert error.value.kind == kind and isinstance(error.value, EvaluationError)
    path.write_text(json.dumps(start) + '\n{"type":"x"}\n{"monotonic_ms": 1}\n')
    with pytest.raises(EvaluationError, match=r'host\.jsonl:3'):
        read_host(path, 'hint')


# ---------------------------------------------------------------------------------------------
# Out of play split into game screens and interruptions (core version 3).

def test_out_of_play_splits_into_game_ui_and_interruptions(tmp_path):
    def build(directory):
        run = Run(directory)
        a = run.actor()
        run.step(a, 'input', [key('j')], F('in_play', 3600, fill=1))
        for k in range(3):  # three decisions on a game screen the player works in
            run.step(a, 'input', [key('i')], F('ui', 3600 + k, fill=2 + k))
        run.step(a, 'input', [key('y')], F('prompt', fill=6))  # one interrupting dialog
        run.step(a, 'input', [key('j')], F('in_play', 3700, fill=7))
        run.finish()
        return directory
    metrics = metrics_of(run_and_evaluate(tmp_path, build))
    out, ui, interruption = (metrics[name] for name in ('mode.out_of_play_share', 'mode.ui_share', 'mode.interruption_share'))
    assert (out.count, ui.count, interruption.count) == (4, 3, 1)
    assert out.denominator == ui.denominator == interruption.denominator == 6
    assert ui.value == dict(value=pytest.approx(3 / 6), excluded=0, setup_decisions=0)
    assert interruption.value == dict(value=pytest.approx(1 / 6), excluded=0, setup_decisions=0)
    assert out.value['value'] == pytest.approx(ui.value['value'] + interruption.value['value'])
    assert metrics['mode.out_of_play_run', 'max'].value == 4


# ---------------------------------------------------------------------------------------------
# Sealed read-only stores and sealed bundle run names.

def set_writable(directory: Path, writable: bool) -> None:
    """`chmod a-w` a directory tree as the sealed evidence store does, or undo it."""
    for path in [directory, *directory.rglob('*')]:
        path.chmod((0o755 if path.is_dir() else 0o644) if writable else (0o555 if path.is_dir() else 0o444))


@pytest.fixture
def sealing():
    sealed: list[Path] = []

    def seal(directory: Path) -> None:
        sealed.append(directory)
        set_writable(directory, False)
    yield seal
    for directory in sealed:
        set_writable(directory, True)


@pytest.mark.parametrize('readonly', [True, False])
def test_evaluation_reads_a_verified_sealed_run_without_a_lock(tmp_path, sealing, readonly):
    from harness.evaluation.core import sources

    run = Run(tmp_path / 'bundle' / 'run')
    operation = run.step(run.actor(), 'observe', [], F('in_play', 3600))
    directory = run.finish()
    seal = run.store.close()
    write_terminal(directory, 'completed', store_seal=seal)
    (directory / sources.snapshot.STORE_READ_LOCK).unlink()
    assert not (directory / 'session.sqlite3-wal').exists()
    if readonly:
        sealing(directory.parent)

    inputs = sources.read_run(directory)
    assert inputs.end.outcome == 'completed'
    assert inputs.settled_through == seal['settled_through'] == 1
    assert [row.operation_id for row in inputs.operations] == [operation]
    assert sources.read_operations(directory) == (SESSION, list(inputs.operations))
    record = evaluate(directory, FakeBinding(), tmp_path / 'evaluations', created_wall=1.0)
    with closing(open_readonly(record)) as db:
        assert read_metadata(db)['state'] == 'final'


@pytest.mark.parametrize('damage, message', [
    ('unsealed', 'expected a sealed store'),
    ('watermark', 'settled_through 1 differs from receipt store_seal 2'),
    ('missing_watermark', 'no store-read.lock'),
    ('bool_watermark', 'no store-read.lock'),
    ('negative_watermark', 'no store-read.lock'),
    ('session_mismatch', 'differs from the session database'),
    ('receipt', r'receipt_sha256 does not match receipt\.json'),
])
def test_evaluation_refuses_unverified_or_inconsistent_store_seals(tmp_path, sealing, damage, message):
    from harness.evaluation.core import sources

    run = Run(tmp_path / 'run')
    run.step(run.actor(), 'observe', [], F('in_play', 3600))
    directory = run.finish()
    seal = run.store.close()
    if damage == 'unsealed':
        with closing(sqlite3.connect(directory / 'session.sqlite3')) as db, db:
            db.execute('UPDATE session_state SET sealed=0 WHERE singleton=1')
    elif damage == 'watermark':
        seal['settled_through'] += 1
    elif damage == 'missing_watermark':
        seal.pop('settled_through')
    elif damage == 'bool_watermark':
        seal['settled_through'] = True
    elif damage == 'negative_watermark':
        seal['settled_through'] = -1
    elif damage == 'session_mismatch':
        with closing(sqlite3.connect(directory / 'session.sqlite3')) as db, db:
            db.execute("UPDATE metadata SET value=? WHERE key='session'", (json.dumps('9' * 32),))
    write_terminal(directory, 'completed', store_seal=seal)
    if damage == 'receipt':
        receipt = directory / 'receipt.json'
        receipt.write_text(receipt.read_text() + '\n')
    (directory / sources.snapshot.STORE_READ_LOCK).unlink()
    sealing(directory)

    for reader in (sources.read_run, sources.read_operations):
        with pytest.raises(EvaluationError, match=message):
            reader(directory)


@pytest.mark.parametrize('terminal', [False, True])
def test_evaluation_requires_the_read_lock_without_a_verified_seal(tmp_path, terminal):
    from harness.evaluation.core import sources

    run = Run(tmp_path / 'live')
    try:
        run.step(run.actor(), 'observe', [], F('in_play', 3600))
        directory = run.finish(close=False)
        if terminal:
            write_terminal(directory, 'failed_post_actor', store_seal=dict(sealed=False))
        lock = directory / sources.snapshot.STORE_READ_LOCK
        lock.unlink()
        try:
            for reader in (sources.read_run, sources.read_operations):
                with pytest.raises(EvaluationError, match='no store-read.lock') as refused:
                    reader(directory)
                assert refused.value.__cause__.reason == 'no-read-lock'
        finally:
            lock.touch()
    finally:
        run.store.close()


@pytest.mark.parametrize('sealed', [False, True])
def test_evaluation_uses_read_admission_when_the_lock_exists(tmp_path, monkeypatch, sealed):
    from harness.evaluation.core import sources

    run = Run(tmp_path / 'live')
    admitted = sources.snapshot.admitted
    attempts = []

    def record_admission(directory):
        attempts.append(directory)
        return admitted(directory)

    monkeypatch.setattr(sources.snapshot, 'admitted', record_admission)
    try:
        run.step(run.actor(), 'observe', [], F('in_play', 3600))
        directory = run.finish(close=sealed)
        if sealed:
            write_terminal(directory, 'completed', store_seal=run.store.close())
        assert len(sources.read_run(directory).operations) == 1
        assert len(sources.read_operations(directory)[1]) == 1
        assert attempts == [directory, directory]
    finally:
        run.store.close()


def test_a_sealed_run_and_record_are_read_immutably_when_their_log_is_empty(tmp_path, sealing):
    from harness.evaluation.core.sources import read_operations
    directory = main_scenario(tmp_path / 'bundle' / 'run')
    record = evaluate(directory, FakeBinding(), tmp_path / 'evaluations', created_wall=1.0)
    expected, operations = dump(record), read_operations(directory)
    # The run keeps an empty log and the record none; neither keeps the shared-memory file a reader would need.
    for path in (directory / 'session.sqlite3-shm', Path(f'{record}-shm'), Path(f'{record}-wal')):
        path.unlink(missing_ok=True)
    Path(directory / 'session.sqlite3-wal').write_bytes(b'')
    sealing(tmp_path / 'bundle')
    sealing(record.parent)
    plain = sqlite3.connect((directory / 'session.sqlite3').resolve().as_uri() + '?mode=ro', uri=True)
    with pytest.raises(sqlite3.Error):  # a plain read-only open of a sealed WAL store fails
        plain.execute('SELECT COUNT(*) FROM operations').fetchone()
    plain.close()
    assert read_operations(directory) == operations
    assert dump(record) == expected
    again = evaluate(directory, FakeBinding(), tmp_path / 'again', created_wall=1.0)
    assert dump(again) == expected


def test_a_sealed_store_with_an_unflushed_log_is_refused(tmp_path, sealing):
    from harness.evaluation.core.sources import _connect_readonly
    record = run_and_evaluate(tmp_path)
    writer = RecordWriter.open(record)
    try:
        writer.connection.execute('PRAGMA wal_autocheckpoint=0')
        writer.set_metadata(dict(note='only in the log'))
        assert Path(f'{record}-wal').stat().st_size > 0
        sealing(record.parent)
        for opener in (open_readonly, lambda path: _connect_readonly(path)):
            with pytest.raises(EvaluationError, match='un-checkpointed write-ahead log'):
                opener(record)
    finally:
        set_writable(record.parent, True)
        writer.close()


def test_a_writable_live_record_shows_rows_still_in_its_log(tmp_path):
    # The live viewer reads a record a live pass is still writing: its log must stay visible.
    record = run_and_evaluate(tmp_path)
    writer = RecordWriter.open(record)
    try:
        writer.connection.execute('PRAGMA wal_autocheckpoint=0')
        reader = open_readonly(record)
        writer.set_metadata(dict(last_seq=99))
        assert Path(f'{record}-wal').stat().st_size > 0
        assert read_metadata(reader)['last_seq'] == 99
        reader.close()
        fresh = open_readonly(record)
        assert read_metadata(fresh)['last_seq'] == 99
        fresh.close()
    finally:
        writer.close()


def test_sealed_bundle_run_directories_are_named_for_their_bundle(tmp_path, capsys):
    from harness.evaluation.core.sources import run_name
    for bundle, session in (('study-a-admission-01', 'a' * 32), ('study-b-admission-01', 'b' * 32)):
        main_scenario(tmp_path / bundle / 'run', session=session)
    main_scenario(tmp_path / 'lh1a1', session='c' * 32)
    assert [run_name(tmp_path / name) for name in ('study-a-admission-01/run', 'lh1a1', 'study-a-admission-01')] == [
        'study-a-admission-01', 'lh1a1', 'study-a-admission-01']
    root = tmp_path / 'evaluations'
    names = [read_metadata(open_readonly(evaluate(tmp_path / bundle / 'run', FakeBinding(), root, created_wall=1.0)))['run']
             for bundle in ('study-a-admission-01', 'study-b-admission-01')]
    assert names == ['study-a-admission-01', 'study-b-admission-01']
    assert read_metadata(open_readonly(evaluate(tmp_path / 'lh1a1', FakeBinding(), root, created_wall=1.0)))['run'] == 'lh1a1'
    # evaluate-runs names a bundle's run directory for its bundle, and the table keeps the two runs apart.
    assert main(['evaluate-runs', str(tmp_path / 'study-b-admission-01'), '--binding', 'fake', '--root',
                 str(tmp_path / 'other'), '--replace'], binding=FakeBinding()) == 0
    assert [r['run'] for r in json.loads(capsys.readouterr().out)['runs']] == ['study-b-admission-01']
    assert main(['evaluate-table', str(root)]) == 0
    rows = capsys.readouterr().out.strip().splitlines()[2:]
    assert sorted(line.split(' | ')[0] for line in rows) == ['| lh1a1', '| study-a-admission-01', '| study-b-admission-01']


def test_a_symlink_to_a_sealed_store_with_an_unflushed_log_is_refused(tmp_path, sealing):
    # The link sits in a writable directory; the store and its log sit beside the sealed target, so the
    # sealed check and the log it inspects are the target's, never the link's.
    record = run_and_evaluate(tmp_path)
    writer = RecordWriter.open(record)
    try:
        writer.connection.execute('PRAGMA wal_autocheckpoint=0')
        writer.set_metadata(dict(note='only in the log'))
        assert Path(f'{record}-wal').stat().st_size > 0
        sealing(record.parent)
        link = tmp_path / 'links' / 'record.sqlite3'
        link.parent.mkdir()
        link.symlink_to(record)
        with pytest.raises(EvaluationError, match='un-checkpointed write-ahead log'):
            open_readonly(link)
    finally:
        set_writable(record.parent, True)
        writer.close()


def test_a_run_without_input_has_no_decisions(tmp_path):
    # A run that observed once and sent no input (the sealed lh4a1 session) made no decision: its opening
    # observe is no out-of-play decision, no abstention and no stall.
    def build(directory):
        run = Run(directory)
        run.step(run.actor(), 'observe', [], F('prompt'))
        run.finish()
        return directory
    metrics = metrics_of(run_and_evaluate(tmp_path, build))
    for name in ('mode.out_of_play_share', 'mode.ui_share', 'mode.interruption_share'):
        row = metrics[name]
        assert row.value == dict(value=None, excluded=0, setup_decisions=0)
        assert (row.count, row.denominator, row.missing) == (0, 0, 'no_mode_readings')
    assert metrics['no_effect.longest'].value == 0 and metrics['no_effect.count'].value == 0


def test_a_symlinked_run_directory_keeps_its_supplied_name(tmp_path, capsys, monkeypatch):
    import tools.evaluate as evaluate_tool
    from harness.evaluation.core.sources import run_name
    main_scenario(tmp_path / 'ordinary')
    runs = tmp_path / 'runs'
    runs.mkdir()
    (runs / 'baseline').symlink_to(tmp_path / 'ordinary')
    assert run_name(runs / 'baseline') == 'baseline'
    memory_dir = tmp_path / 'memory'
    memory_dir.mkdir()
    (memory_dir / 'player-memory-baseline.sqlite3').write_bytes(b'')
    chosen: list[Path | None] = []

    # Records the memory store evaluate-runs chose and evaluates without it (the file is a placeholder) and
    # without the external trace summaries, which refuse a symlinked trace path on their own.
    def recording(run, binding, arguments, memory, label=None):
        chosen.append(memory)
        return evaluate(run, binding, arguments.root, replace=arguments.replace, created_wall=1.0)
    monkeypatch.setattr(evaluate_tool, 'evaluate_one', recording)
    assert main(['evaluate-runs', str(runs), '--binding', 'fake', '--root', str(tmp_path / 'evaluations'),
                 '--memory-dir', str(memory_dir)], binding=FakeBinding()) == 0
    assert chosen == [memory_dir / 'player-memory-baseline.sqlite3']
    result = json.loads(capsys.readouterr().out)['runs']
    assert [r['run'] for r in result] == ['baseline']
    assert read_metadata(open_readonly(Path(result[0]['record'])))['run'] == 'baseline'


def test_control_analysis_reports_why_a_sealed_session_cannot_be_read(tmp_path, sealing):
    from harness.computer.protocol import ControlError
    from tools.control_analysis import session_database
    directory = main_scenario(tmp_path / 'bundle' / 'run')
    writer = sqlite3.connect(directory / 'session.sqlite3')
    try:
        writer.execute('PRAGMA wal_autocheckpoint=0')
        writer.execute("INSERT OR REPLACE INTO metadata(key, value) VALUES ('note', '\"only in the log\"')")
        writer.commit()
        wal = directory / 'session.sqlite3-wal'
        assert wal.stat().st_size > 0
        sealing(tmp_path / 'bundle')
        with pytest.raises(ControlError, match=rf'un-checkpointed write-ahead log \(.*session\.sqlite3-wal, {wal.stat().st_size} bytes\)'):
            with session_database(directory):
                pass
    finally:
        set_writable(tmp_path / 'bundle', True)
        writer.close()


AGENDA_SESSIONS = {
    'f92b35a8c21d725d3a456da073f92b2b': 'continuous-memory-1060-admission-01',
    '2b837f3aecbb3da2ac53cc654aa04c91': 'continuous-memory-1060-lineage2-admission-01',
    '5866ccc0749e7f96c9d27b3625a2cc8a': 'continuous-memory-1060-lineage2-admission-02',
    '0b3243f3447ddf1777afe64cd044c4bb': 'continuous-memory-1060-lineage2-admission-03',
    'cec6d63f68d54156be9f2ffc87ca5b82': 'post-wave-s2-validation-1084-admission-01',
    '43d3fb93ab1c4a578cf55f01569b357d': 'post-wave-s2-validation-1084-admission-02',
}


def agenda_delivery():
    return dict(schema='delivered-knowledge/4', version='v1', commit='a' * 40, repository_id='b' * 40,
                coverage=dict(schema='curator-coverage/2', session='s01', actor='001', last_step=1),
                frame_clocks={}, articles=[], facts=[], history=dict(replaced={}, ended=[], retracted=[]))


def agenda_delivery_with_graph():
    delivery = agenda_delivery()
    source = f'{SESSION}-1'
    position = dict(session='s01', actor='001', step=1.0, order=[1, '001', 1], clock_label='Day one')
    shared = dict(tags=['water'], scope=dict(game='example', world=None), branch_relation='same',
                  lifecycle_state='active', stale_citations=[], needs_review=False, unverified_branch=False,
                  links=[], backlinks=[], shadowed_by=[], contradicted_by=[])
    delivery['facts'] = [dict(shared, id='tank-reading', statement_kind='state', state_key='water-level',
                             text='The tank is full.', cited_by_articles=['camp-water'],
                             citation_source_ids=[source], seen=position, depiction_source_id=source,
                             backlinks=[dict(rel='depends_on', source='camp-water')])]
    delivery['articles'] = [dict(shared, id='camp-water', revision='camp-water@v1', title='Camp water',
                                lead='Check the tank.', body=[dict(text='The tank is full.', facts=['tank-reading'])],
                                last_confirmed=dict(position, order=position['order'].copy()),
                                links=[dict(rel='depends_on', target='water-level')])]
    delivery['history']['replaced'] = {'old-tank-reading': dict(reason='restated', by=['tank-reading']),
                                      'camp-water@v0': dict(reason='restated', by=['camp-water'])}
    delivery['frame_clocks'][source] = 'Day one'
    return delivery


@pytest.mark.parametrize('version', [None, 'v0', 'v9007199254740991'])
def test_bound_agenda_delivery_accepts_historical_values(tmp_path, version):
    from harness.historical import read_historical_knowledge as read_bound_knowledge

    if version is None:
        document = dict(agenda_delivery(), version=None, commit=None, repository_id=None, coverage=None)
    elif version == 'v0':
        document = dict(agenda_delivery(), version=version)
    else:
        document = dict(agenda_delivery_with_graph(), version=version)
    payload = json.dumps(document).encode()
    (tmp_path / 'delivered-knowledge.json').write_bytes(payload)
    assert read_bound_knowledge(tmp_path, hashlib.sha256(payload).hexdigest(), 'delivered-knowledge/4',
                                strict=True) == document


@pytest.mark.parametrize('path, invalid', [
    (('version',), 'v9007199254740992'),
    (('version',), 'v1\n'),
    (('version',), None),
    (('archive',), {}),
    (('coverage', 'session'), 'raw-run-name'),
    (('coverage', 'last_step'), 2**53),
    (('history', 'ended'), ['old-tank-reading']),
    (('history', 'replaced', 'camp-water@v0', 'by'), ['tank-reading']),
    (('frame_clocks',), {f'{SESSION}-2': 'Day two'}),
    (('facts', 0, 'seen', 'order', 1), '\ud800'),
    (('facts', 0, 'seen', 'order', 1), ['001']),
    (('facts', 0, 'seen', 'step'), 0.5),
    (('facts', 0, 'seen', 'prior_clock'), dict(label='Day zero', step_offset=1)),
    (('facts', 0, 'scope', 'world'), 'private-world'),
    (('facts', 0, 'scope', 'lineage'), 'private-lineage'),
    (('facts', 0, 'state_key'), 'camp-water'),
    (('facts', 0, 'id'), 'camp-water'),
    (('facts', 0, 'tags'), ['Water']),
    (('facts', 0, 'depiction_source_id'), f'{SESSION}-2'),
    (('facts', 0, 'backlinks'), []),
    (('facts', 0, 'cited_by_articles'), []),
    (('articles', 0, 'lifecycle_state'), 'contested'),
    (('articles', 0, 'links', 0, 'target'), 'unknown-key'),
    (('articles', 0, 'body', 0, 'facts'), ['missing-fact']),
    (('articles', 0, 'title'), '\u0085'),
])
def test_bound_agenda_delivery_rejects_historical_violations_with_matching_digest(tmp_path, path, invalid):
    from harness.historical import read_historical_knowledge as read_bound_knowledge

    document = agenda_delivery_with_graph()
    field = document
    for component in path[:-1]:
        field = field[component]
    field[path[-1]] = invalid
    payload = json.dumps(document).encode()
    (tmp_path / 'delivered-knowledge.json').write_bytes(payload)
    with pytest.raises(EvaluationError, match=r'delivered-knowledge\.json: expected delivered-knowledge/4'):
        read_bound_knowledge(tmp_path, hashlib.sha256(payload).hexdigest(), 'delivered-knowledge/4', strict=True)


@pytest.fixture
def two_actor_agenda_archive(tmp_path):
    session = next(iter(AGENDA_SESSIONS))
    run = Run(tmp_path / 'run', session=session)
    for _ in range(2):
        actor = run.actor()
        run.host[actor][0].update(schema='player-host/13', telemetry_version=13)
        run.step(actor, 'observe', [], F('in_play', 3600))
        run.call(actor, 'player_agenda', {}, {}, error=len(run.actors) == 2)
        run.host[actor].append(run.event(actor, 'tool-refused', tool='player_agenda',
                                        request_id='request-1', tool_call_id='refused'))
    payload = json.dumps(agenda_delivery()).encode()
    digest = hashlib.sha256(payload).hexdigest()
    directory = run.finish(files={'delivered-knowledge.json': digest})
    rewrite_session_as_v1(directory)
    for ordinal, actor in enumerate(run.actors, 1):  # sealed actor directories are numbered, not named
        (directory / 'actors' / actor).rename(directory / 'actors' / f'{ordinal:03d}')
    (directory / 'manifest.json').write_text(json.dumps(dict(run.manifest, schema='campaign-run/14')))
    receipt = dict(schema='campaign-receipt/7', session=session,
                   driver=dict(schema='player-driver/7', actors=[dict(actor_id=actor) for actor in run.actors]))
    (directory / 'receipt.json').write_text(json.dumps(receipt))
    (directory / 'delivered-knowledge.json').write_bytes(payload)
    for ordinal, actor in enumerate(run.actors, 1):
        actor_dir = directory / 'actors' / f'{ordinal:03d}'
        frozen = dict(schema='player-host-inputs/5', session=session, actor_id=actor,
                      files={'delivered-knowledge.json': digest})
        (actor_dir / 'frozen.json').write_text(json.dumps(frozen))
        (actor_dir / 'delivered-knowledge.json').write_bytes(payload)
    return directory, tuple(run.actors)


def test_agenda_archive_checks_every_actors_frozen_delivery(tmp_path, two_actor_agenda_archive):

    directory, actors = two_actor_agenda_archive
    assert read_historical_run(directory).actors == actors
    evaluated = evaluate_historical(directory, FakeBinding(), tmp_path / 'valid-evals')
    agenda = metrics_of(evaluated)['agenda.calls']
    assert (agenda.value, agenda.count, agenda.denominator, agenda.missing) == (2, 2, None, None)
    frozen_path = directory / 'actors' / '002' / 'frozen.json'
    delivery_path = frozen_path.with_name('delivered-knowledge.json')
    frozen = json.loads(frozen_path.read_bytes())
    payload = delivery_path.read_bytes()
    frozen_path.write_text(json.dumps(dict(frozen, schema='player-host-inputs/6')))
    with pytest.raises(EvaluationError, match=r'002/frozen\.json: expected player-host-inputs/5'):
        evaluate_historical(directory, FakeBinding(), tmp_path / 'evals')

    for bad in (dict(json.loads(payload), schema='delivered-knowledge/5'),
                dict(schema='delivered-knowledge/4', version='v1')):
        malformed = json.dumps(bad).encode()
        delivery_path.write_bytes(malformed)
        frozen_path.write_text(json.dumps(dict(frozen, files={delivery_path.name: hashlib.sha256(malformed).hexdigest()})))
        with pytest.raises(EvaluationError, match=r'002/delivered-knowledge\.json: expected delivered-knowledge/4'):
            evaluate_historical(directory, FakeBinding(), tmp_path / 'evals')

    delivery_path.write_bytes(payload)
    with pytest.raises(EvaluationError, match=r'002/delivered-knowledge\.json: frozen knowledge digest differs'):
        evaluate_historical(directory, FakeBinding(), tmp_path / 'evals')


def test_agenda_archive_rejects_a_missing_actor_directory(tmp_path, two_actor_agenda_archive):

    directory, actors = two_actor_agenda_archive
    inputs = read_historical_run(directory)
    assert inputs.actors == actors
    assert {operation.actor for operation in inputs.operations} == set(actors)
    (directory / 'actors' / '002').rename(tmp_path / 'omitted-actor')
    with pytest.raises(EvaluationError, match='archived driver actor list differs from discovered actor directories'):
        read_historical_run(directory)


def test_terminal_and_receipt_must_belong_to_the_manifest_session(tmp_path):
    reader = read_historical_end_facts
    first, second = list(AGENDA_SESSIONS)[:2]
    session = first
    manifest = dict(schema='campaign-run/14', session=session)
    receipt = dict(schema='campaign-receipt/7', session=session)
    terminal = dict(schema='campaign-watch-terminal/4', session=session, custodian_receipt=receipt)
    receipt_path = tmp_path / 'receipt.json'
    terminal_path = tmp_path / 'watch-terminal.json'
    receipt_path.write_text(json.dumps(receipt))
    terminal_path.write_text(json.dumps(terminal))
    reader(tmp_path, manifest)

    foreign_receipt = dict(receipt, session=second)
    terminal_path.write_text(json.dumps(dict(terminal, session=second, custodian_receipt=foreign_receipt)))
    with pytest.raises(EvaluationError, match=r'watch-terminal\.json: campaign-watch-terminal/4 session .* differs'):
        reader(tmp_path, manifest)

    terminal_path.write_text(json.dumps(dict(terminal, custodian_receipt=foreign_receipt)))
    with pytest.raises(EvaluationError, match='custodian receipt differs from receipt.json'):
        reader(tmp_path, manifest)

    receipt_path.write_text(json.dumps(foreign_receipt))
    with pytest.raises(EvaluationError, match=r'receipt\.json: session differs'):
        reader(tmp_path, manifest)
    terminal_path.unlink()
    with pytest.raises(EvaluationError, match=r'receipt\.json: session differs'):
        reader(tmp_path, manifest)


def test_terminal_custodian_receipt_compares_json_types(tmp_path):
    from harness.evaluation.core.sources import read_end_facts

    session = next(iter(AGENDA_SESSIONS))
    manifest = dict(schema='campaign-run/14', session=session)
    receipt = dict(schema='campaign-receipt/7', session=session, normal_native_exit_zero=True,
                   cleanup=dict(native=dict(returncode=0, signals=[])))
    terminal = dict(schema='campaign-watch-terminal/4', session=session)
    (tmp_path / 'receipt.json').write_text(json.dumps(receipt))
    terminal_path = tmp_path / 'watch-terminal.json'
    terminal_path.write_text(json.dumps(dict(terminal, custodian_receipt=receipt)))
    assert read_historical_end_facts(tmp_path, manifest).normal_native_exit_zero is True
    terminal_path.write_text(json.dumps(dict(terminal, custodian_receipt=dict(receipt, normal_native_exit_zero=1))))
    with pytest.raises(EvaluationError, match='custodian receipt differs from receipt.json'):
        read_historical_end_facts(tmp_path, manifest)


def test_receipt_requires_a_manifest_session_even_without_a_terminal(tmp_path):
    from harness.evaluation.core.sources import read_run

    run = Run(tmp_path)
    actor = run.actor()
    run.step(actor, 'observe', [], F('in_play', 3600))
    directory = run.finish()
    run.manifest.pop('session')
    (directory / 'manifest.json').write_text(json.dumps(run.manifest))
    (directory / 'receipt.json').write_text(json.dumps(dict(schema='campaign-receipt/11', outcome='complete')))

    # The retired session-less manifest is refused as a current one, before any receipt is read.
    with pytest.raises(EvaluationError, match=r'manifest\.json: (missing|invalid).*session'):
        read_run(directory)


@pytest.mark.parametrize('session, run_name', AGENDA_SESSIONS.items())
def test_agenda_archive_requires_the_exact_tuple(tmp_path, session, run_name):
    from harness.evaluation.core import sources
    from harness.historical.evaluation import _opening_knowledge

    manifest = dict(schema='campaign-run/14', session=session, context={})
    path = tmp_path/'manifest.json'
    path.write_text(json.dumps(manifest))
    entry = historical_index.archive_entry(read_historical_manifest(tmp_path))
    assert (entry.study, entry.run) == (run_name, run_name)
    assert entry.combination.inputs == ('player-host-inputs/5', 'delivered-knowledge/4', 'player-knowledge/4')
    trace = tmp_path/'host.jsonl'
    current = dict(type='host-start', schema='player-host/14', telemetry_version=14, session=session)
    trace.write_text(json.dumps(current) + '\n')
    with pytest.raises(sources.HostTraceUnsupported, match='expected player-host/13 telemetry 13'):
        read_historical_host(trace, '001', entry)
    historical = dict(current, schema='player-host/13', telemetry_version=13)
    trace.write_text(json.dumps(historical) + '\n')
    assert read_historical_host(trace, '001', entry)[1][0].fields == historical

    delivery = tmp_path/'delivered-knowledge.json'
    delivery.write_text(json.dumps(dict(schema='delivered-knowledge/5', version='v1')))
    manifest['files'] = {delivery.name: hashlib.sha256(delivery.read_bytes()).hexdigest()}
    with pytest.raises(EvaluationError, match='expected delivered-knowledge/4'):
        _opening_knowledge(tmp_path, manifest, entry)
    delivery.write_text(json.dumps(agenda_delivery()))
    with pytest.raises(EvaluationError, match='digest differs'):
        _opening_knowledge(tmp_path, manifest, entry)
    manifest['files'][delivery.name] = hashlib.sha256(delivery.read_bytes()).hexdigest()
    assert _opening_knowledge(tmp_path, manifest, entry)[0] == 'v1'

    path.write_text(json.dumps(dict(manifest, schema='campaign-run/15')))
    with pytest.raises(EvaluationError, match='requires manifest'):
        read_historical_manifest(tmp_path)
    path.write_text(json.dumps(dict(manifest, session='f' * 32)))
    with pytest.raises(EvaluationError, match='campaign-run/14.*not listed'):
        read_historical_manifest(tmp_path)


def test_indexed_board_archive_rejects_a_mixed_receipt_or_driver_and_unlisted_session(tmp_path):
    from harness.evaluation.core import sources

    session='8ff70a6508e82f4a0927ca135ff2967f'
    manifest=dict(schema='campaign-run/15',session=session,context={})
    path=tmp_path/'manifest.json'
    path.write_text(json.dumps(manifest))
    assert read_historical_manifest(tmp_path)==manifest
    settled=dict(ok=False,reason='provider-error')
    driver=dict(schema='player-driver/7',outcome='incomplete',actors=[dict(settled=settled)])
    receipt=dict(schema='campaign-receipt/7',session=session,outcome='incomplete',driver=driver)
    evidence=tmp_path/'receipt.json'
    evidence.write_text(json.dumps(receipt))
    assert read_historical_end_facts(tmp_path,manifest).final_settled==settled
    evidence.write_text(json.dumps(dict(receipt,schema='campaign-receipt/8')))
    with pytest.raises(EvaluationError,match='expected campaign-receipt/7'):
        read_historical_end_facts(tmp_path,manifest)
    evidence.write_text(json.dumps(dict(receipt,driver=dict(driver,schema='player-driver/8'))))
    with pytest.raises(EvaluationError,match='expected player-driver/7'):
        read_historical_end_facts(tmp_path,manifest)
    path.write_text(json.dumps(dict(manifest,session='f'*32)))
    with pytest.raises(EvaluationError,match='not listed'):
        read_historical_manifest(tmp_path)


def test_final_evaluation_matches_paged_live_fold(tmp_path):
    run = Run(tmp_path / 'run')
    actor = run.actor()
    ongoing = tmp_path / 'live'
    for index in range(19):
        run.step(actor, 'input', [key('ESC')], F('menu', identity=1, fill=index))
    run.step(actor, 'input', [key('j')], F('in_play', 180_000, identity=1, fill=22))
    run.step(actor, 'input', [key('j')], F('menu', 10_000, identity=2, fill=23))
    run.finish(close=False)
    live = evaluate(run.directory, FakeBinding(), ongoing, state='live')
    last = run.count

    run.step(actor, 'input', [key('j')], F('in_play', 10_060, identity=2, fill=25))
    marker = run.event(actor, 'knowledge-delivery', outcome='refused', reason='context-capacity')
    marker['kind'] = 'update'
    run.host[actor].append(marker)
    marker = run.event(actor, 'knowledge-delivery', outcome='recorded-outcome')
    marker['kind'] = 'update'
    run.host[actor].append(marker)
    for _ in range(4):
        run.step(actor, 'input', [key('j')], F('in_play', 10_060, identity=2, fill=25))
    run.finish(close=False)
    evaluate(run.directory, FakeBinding(), ongoing, after_seq=last, state='live')
    final = evaluate(run.directory, FakeBinding(), tmp_path / 'final')
    live_rows, final_rows = dump(live), dump(final)
    event_identity = lambda data: sorted(
        (event['seq_start'], event['seq_end'], event['kind'], event['source'], event['confidence'],
         json.dumps(event['payload'], sort_keys=True)) for event in data['events'])
    assert event_identity(live_rows) == event_identity(final_rows)
    for name in ('steps', 'readings', 'metrics', 'run_facts', 'requests', 'tool_calls'):
        assert live_rows[name] == final_rows[name], name
    rows = metrics_of(final)
    assert rows['knowledge.deliveries', 'recorded-outcome'].value == 1
    assert rows['no_effect.longest'].value == 4
    assert rows['mode.out_of_play_run', 'max'].value == 19
    assert rows['survival.game_hours'].value['episode'] == 1
    run.store.close()


def test_lagging_host_trace_rebinds_milestone_clocks_to_match_final(tmp_path):
    """R2 #1447 I4: a milestone rung first reached while host trace lags refreshes its clocks to match final."""
    run = Run(tmp_path / 'run')
    actor = run.actor()
    ongoing = tmp_path / 'live'
    # First step stays in menu with host trace written.
    run.step(actor, 'input', [key('ESC')], F('menu', identity=1, fill=1))
    run.finish(close=False)
    live = evaluate(run.directory, FakeBinding(), ongoing, state='live')
    last = run.count

    # Second step reaches in_play (first rung!) while host trace lags behind on disk.
    saved_host = list(run.host[actor])
    run.step(actor, 'input', [key('j')], F('in_play', 3600, identity=1, fill=2),
             usage=Run.usage(cache_write=4000, total=0.05))
    lagged_host = list(run.host[actor])
    run.host[actor] = saved_host
    run.finish(close=False)
    evaluate(run.directory, FakeBinding(), ongoing, after_seq=last, state='live')
    last = run.count

    # Third step flushes the lagged host trace plus a new step.
    run.host[actor] = lagged_host
    run.step(actor, 'input', [key('j')], F('in_play', 3660, identity=1, fill=3),
             usage=Run.usage(cache_write=2000, total=0.02))
    run.finish(close=False)
    evaluate(run.directory, FakeBinding(), ongoing, after_seq=last, state='live')
    final = evaluate(run.directory, FakeBinding(), tmp_path / 'final')

    live_rows, final_rows = dump(live), dump(final)
    event_identity = lambda data: sorted(
        (event['seq_start'], event['seq_end'], event['kind'], event['source'], event['confidence'],
         json.dumps(event['payload'], sort_keys=True)) for event in data['events'])
    assert event_identity(live_rows) == event_identity(final_rows)
    for name in ('steps', 'readings', 'metrics', 'run_facts', 'requests', 'tool_calls'):
        assert live_rows[name] == final_rows[name], name
    run.store.close()
