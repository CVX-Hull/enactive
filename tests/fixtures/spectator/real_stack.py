"""Loopback browser fixture with the current spectator services and deterministic test inputs."""
from __future__ import annotations

from collections import Counter
from contextlib import ExitStack, contextmanager
import hashlib
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import select
import signal
import socket
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time
from urllib.parse import parse_qs, urlsplit

from PIL import Image

from harness.application import Application
from harness.computer.channel import NativeChannel
from harness.computer.protocol import decode_json, encode_packet, wire_header
from harness.computer.runtime import ComputerRuntime
from harness.contracts import (CAMPAIGN_RECEIPT, CAMPAIGN_RUN, COMPUTER_START, COMPUTER_TARGET, CURATOR_COVERAGE, CURATOR_GATE, CURATOR_RUNNER_EXAMINED,
                               DELAYED_OUTCOME_QUEUE, DELIVERED_KNOWLEDGE, HINT_RESOLUTION, PLAYER_HOST, PLAYER_HOST_INPUTS)
from harness.curator.runner import LiveReader, Runner
from harness.evaluation.core.pipeline import evaluate
from harness.evaluation.core.records import EventRow, MetricRow, RecordWriter, StepRow, record_path
from harness.player.journal import Journal
from harness.server import serve
from harness.watch_terminal import WATCH_START_SCHEMA, write_watch_start_atomic
from tests.test_computer_channel import native_receipt
from tests.test_computer_runtime import Process
from tests.test_evaluation_core import CLAIM, F, FakeBinding, Run, iso, key, png_bytes
from tests.test_viewer_api import (SESSION, article_record, bind_opening_delivery, bind_receipt, commit_record,
                                   delivered_document, draft_manifest, fact_record, host_summary, plan_bytes, plan_item,
                                   published, runner_status, write_draft)
from tools.campaign_resume import atomic_sidecar
from tools.campaign_supervision import PauseArbiter, _fence, _terminal, free_loopback_port
from tools.campaign_watch import gateway
from tools.lineage_head import lineage_key

ROOT = Path(__file__).resolve().parents[3]
SOURCE = 'f' * 40
ACTOR = 'actor-1'
HINT_ID = 'water-question'
HINT_ARGS = dict(text='Does the stream stay accessible after the rain?', about=['water-location'],
                 kind='question', intent='Track later access')
XSS = '<img src=x onerror="window.__xss=1">'
SESSIONS = dict(live=SESSION, complete='b' * 32, receipt='c' * 32, partial='d' * 32,
                unfinished='e' * 32, scale='f' * 32, hostile='9' * 32)
SPEND = dict(reported_usd='0.102442', observed_attempts=4, unreported_attempts=1, complete=False)
CUSTODY = dict(normal_native_exit_zero=True, native_absence_verified=True,
               deciding_hosts_quiescent=True, input_authority_revoked=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def labels(name):
    # Reuse a lineage name across worlds to exercise the composite grouping key.
    world = 'Pine Valley' if name in ('live', 'complete', 'receipt') else 'River Valley'
    return dict(world=world, lineage='Trail survey')


def opening_delivery(directory, session, hostile=False):
    mark = f' {XSS}' if hostile else ''
    article = article_record('article-water', ['fact-water'], title='Finding water' + mark,
                             body=[dict(text='The stream is east of the trail.', facts=['fact-water'])])
    fact = fact_record('fact-water', [f'{session}-1'], subject='Stream' + mark,
                       text="Water marker !'()* beside the trail." + mark, tags=['water'])
    articles, facts = published([article], [fact])
    document = delivered_document('v1', articles, facts)
    bind_opening_delivery(directory, document)
    return document


def write_lines(path, events):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as stream:
        for event in events:
            stream.write(json.dumps(event) + '\n')


def recorded_runs(runs, records):
    for name in ('complete', 'receipt', 'partial', 'unfinished', 'scale', 'hostile'):
        session = SESSIONS[name]
        directory = runs / (f'Hostile {XSS}' if name == 'hostile' else name)
        traced = name not in ('receipt', 'scale')
        run = Run(directory, session=session, hosts=traced)
        actor = run.actor()
        for n in range(1, 5 if traced else 2):
            operation = run.step(actor, 'input', [key('j')], F('in_play', 3600 + n * 60, fill=n))
            if traced:
                response = next(e for e in reversed(run.host[actor]) if e['type'] == 'response-complete')
                if name != 'partial' or n == 1:
                    response.update(reported_cost_usd='0.025', reported_provider='Fixture endpoint')
                if name == 'partial' and n == 4:
                    run.host[actor].append(run.event(actor, 'request-start', run.wall(), request_id='unanswered'))
                if name == 'hostile' and n == 1:
                    run.call(actor, XSS, dict(intent=XSS), dict(operation_id=operation))
        run_labels = labels(name)
        run.finish(labels=run_labels, settled=dict(ok=True, reason='task_complete', player_requests=4))
        lineage = dict(CLAIM, key=lineage_key(run_labels['world'], run_labels['lineage']))
        atomic_sidecar(directory / 'manifest.json', dict(run.manifest, source_commit=SOURCE, lineage=lineage), replace=True)
        if name == 'partial':
            session_root = directory / 'curator-runner' / 'sessions' / 'admission-partial' / 'window'
            session_root.mkdir(parents=True)
            atomic_sidecar(session_root / 'summary.json', host_summary('curator-partial', '0.005'))
        if not traced:
            (directory / 'actors' / actor / 'host.jsonl').unlink()
        if name == 'hostile':
            opening_delivery(directory, session, hostile=True)
            open_plan = plan_bytes(0, f'Camp {XSS}', items=[
                plan_item(1, f'Cross {XSS}', 'active', ready=f'Clear {XSS}'),
            ])
            open_sha = hashlib.sha256(open_plan).hexdigest()
            (directory / 'working-state.json').write_bytes(open_plan)
            actor_dir = directory / 'actors' / actor
            (actor_dir / 'working-state.json').write_bytes(open_plan)
            manifest = json.loads((directory / 'manifest.json').read_text())
            manifest['files'] = dict(manifest.get('files') or {}, **{'working-state.json': open_sha})
            atomic_sidecar(directory / 'manifest.json', manifest, replace=True)
            frozen_path = actor_dir / 'frozen.json'
            frozen_doc = json.loads(frozen_path.read_text()) if frozen_path.is_file() else dict(
                schema=PLAYER_HOST_INPUTS, actor_id=actor, session=session, files={})
            frozen_doc['files'] = dict(frozen_doc.get('files') or {}, **{'working-state.json': open_sha})
            atomic_sidecar(frozen_path, frozen_doc, replace=True)
            parked_plan = plan_bytes(1, f'Camp {XSS}', items=[
                plan_item(1, f'Cross {XSS}', 'parked', ready=f'Later {XSS}', parked_at=0),
            ])
            commits = directory / 'working-state-commits'
            commits.mkdir()
            commit_bytes, commit_event = commit_record(actor, 1, parked_plan, session=session, request='request-1', tool='call-plan')
            (commits / 'v1.json').write_bytes(commit_bytes)
            write_lines(actor_dir / 'host.jsonl', [dict(type='working-state-commit', monotonic_ms=900, wall_time=iso(run.wall()), **commit_event)])
        if name != 'unfinished':
            bind_receipt(directory, session, spend=SPEND if name in ('receipt', 'partial') else None, custody=CUSTODY)
        path = evaluate(directory, FakeBinding(), records, state='live' if name == 'unfinished' else 'final')
        if name == 'complete':
            pair = dict(previous_run='before', run=name, opening_knowledge_version='v17',
                        closing_knowledge_version='v15', matches=False)
            carried = dict(previous_run='before', run=name, published_version='v17',
                           frozen_version='v17', matches=True, drain='drained', missing=[])
            with RecordWriter.open(path) as writer, writer.transaction():
                writer.upsert_metrics([
                    MetricRow('lineage.knowledge_carry', 1, dict(boundaries=[pair], matched=0), 0, 1, None),
                    MetricRow('lineage.publication_carry', 1, dict(boundaries=[carried], matched=1), 1, 1, None),
                ])
        if name == 'scale':
            seed_scale(path, session)
        if name == 'hostile':
            with RecordWriter.open(path) as writer, writer.transaction():
                writer.replace_events([EventRow(1, 1, 'tool_refused', 'harness', None, dict(tool=XSS, reason=XSS))])


def seed_scale(path, session):
    """Bulk append the long tail with the current record writer and its eviction index."""
    with RecordWriter.open(path) as writer, writer.transaction():
        writer.append_steps((StepRow(seq, f'{seq + 10000:032x}', ACTOR, 'input', 1_700_000_000 + seq,
                                    None, None, None, 3600 + seq, 'in_play',
                                    f'{session}-{seq}', None, None, 'missing')
                             for seq in range(2, 9001)), ())
        writer.set_metadata(dict(last_seq=9000, op_cursor=9000, settled_through=9000))
        writer.amend_evicted(f'{session}-{seq}' for seq in (2, 4200, 8999))


@contextmanager
def pixel_receiver():
    """Serve synthetic pixels over the real framed wire on a local socket pair."""
    with Image.open(Path(__file__).with_name('frame.png')) as image:
        canvas = image.convert('RGB')
    client, receiver = socket.socketpair()
    channel = NativeChannel(client, SESSION, Process.pid)
    stopped = threading.Event()
    # `reject_after`: deliver that many more input actions, then reject the next one over the real wire.
    wire = dict(reject_after=None)
    ready = dict(schema=COMPUTER_TARGET, session=SESSION, pid=Process.pid, window_id=1, paused=False,
                 takeover_generation=0, latest_frame=None, error='')

    def serve_pixels():
        capture = 0
        previous = None
        with receiver, receiver.makefile('rb') as stream:
            try:
                receiver.sendall(encode_packet('state', ready))
                while prefix := stream.read(4):
                    size, = struct.unpack('!I', prefix)
                    header = wire_header(decode_json(stream.read(size)))
                    request = header['value']
                    kind, identity = request['kind'], request['id']
                    frame, png = None, b''
                    # An observation after the plan changes can return the same native capture.
                    if kind == 'observe' and capture == 2:
                        capture += 1
                        frame, png = previous
                    elif kind == 'observe':
                        capture += 1
                        sample = png_bytes(F('in_play', 3600 + capture * 60, fill=capture))
                        with Image.open(io.BytesIO(sample)) as image:
                            canvas.paste(image, (0, 0))
                        output = io.BytesIO()
                        pixels = canvas.convert('RGBA')
                        # Keep the synthetic evaluator's readings in the top-left corner intact.
                        pixels.paste((255, 0, 0, 0) if capture % 2 == 0 else (255, 0, 0, 255), (632, 352, 640, 360))
                        pixels.save(output, format='PNG')
                        png = output.getvalue()
                        frame = dict(name=f'frame-{capture}.png', capture_id=capture, presented_ms=int(time.time() * 1000),
                                     width=640, height=360, window_width=640, window_height=360, viewport=[0, 0, 640, 360])
                        previous = frame, png
                    elif kind == 'pause':
                        stopped.set()
                    elif kind != 'input':
                        raise ValueError(f'Unexpected fixture wire request {kind}')
                    reply = native_receipt(identity, emitted_events=2 if kind == 'input' else 0, frame=frame)
                    if kind == 'input' and wire['reject_after'] is not None:
                        if wire['reject_after'] == 0:
                            reply = native_receipt(identity, disposition='rejected', emitted_events=0,
                                                   reason='Fixture target rejected the action')
                            wire['reject_after'] = None
                        else:
                            wire['reject_after'] -= 1
                    receiver.sendall(encode_packet('receipt', reply, png))
                    if kind == 'pause':
                        receiver.sendall(encode_packet('state', dict(ready, paused=True)))
            except OSError:
                if not channel.closed.is_set():
                    raise

    worker = threading.Thread(target=serve_pixels, name='fixture-pixels', daemon=True)
    worker.start()
    try:
        deadline = time.monotonic() + 1
        while channel.target() is None:
            if time.monotonic() >= deadline:
                raise RuntimeError('Fixture receiver did not announce a target')
            time.sleep(.005)
        yield channel, stopped, wire
    finally:
        channel.close()
        worker.join(2)


class LiveRun:
    def __init__(self, directory, records, channel, receiver_stopped):
        self.directory, self.records, self.receiver_stopped = directory, records, receiver_stopped
        self.runtime = ComputerRuntime(directory, SESSION, channel, Process())
        self.trace = directory / 'actors' / ACTOR / 'host.jsonl'
        self.lines = 0
        self.final = False
        self.runtime.add_actor()
        self.emit('host-start', schema=PLAYER_HOST, telemetry_version=int(PLAYER_HOST.split('/')[-1]),
                  actor_id=ACTOR, session=SESSION)
        atomic_sidecar(self.trace.parent / 'actor.json', dict(schema='player-adapter/2', actor_id=ACTOR))
        reach = plan_item(1, 'Reach the trailhead.')
        active = plan_bytes(0, 'At the trailhead.', items=[reach])
        plan = directory / 'working-state.json'
        plan.write_bytes(active)
        (self.trace.parent / plan.name).write_bytes(active)
        (self.trace.parent / 'context.txt').write_text('Fixture guide. Survey the trail.')
        (self.trace.parent / 'prompt.txt').write_text('Record a water source.')
        run_labels = labels('live')
        lineage = dict(CLAIM, key=lineage_key(run_labels['world'], run_labels['lineage']))
        self.manifest = dict(schema=CAMPAIGN_RUN, session=SESSION, source_commit=SOURCE,
                             labels=run_labels, context={}, lineage=lineage, spend_limit_usd='5.00',
                             files={plan.name: digest(plan)}, player_store=str(directory / 'player.sqlite3'))
        atomic_sidecar(directory / 'manifest.json', self.manifest)
        opening = opening_delivery(directory, SESSION)
        delivery = directory / 'delivered-knowledge.json'
        (self.trace.parent / delivery.name).write_bytes(delivery.read_bytes())
        atomic_sidecar(self.trace.parent / 'frozen.json', dict(schema=PLAYER_HOST_INPUTS, actor_id=ACTOR,
                       session=SESSION, files={plan.name: digest(plan), delivery.name: digest(delivery)}))
        latest = directory / 'curator-runner' / 'delivered' / 'v2.json'
        latest.parent.mkdir(parents=True)
        atomic_sidecar(latest, dict(opening, version='v2'))
        briefing_payload = dict(
            leads=[dict(id='article-water', kind='article', title='Finding water',
                        lead='The stream is east of the trail.', fact_ids=['fact-water'])],
            index=[dict(id='fact-water', kind='fact', title='Stream location',
                        index='The stream is east of the trail.', state_key='water-location')],
        )
        self.emit('knowledge-delivery', delivered_knowledge_schema=DELIVERED_KNOWLEDGE,
                  kind='briefing', outcome='delivered', version='v1', receiving_player_request_id='request-1',
                  printed=dict(world=[], world_compact=[], leads=['article-water'], index=['fact-water'],
                               article_fact_ids={'article-water': ['fact-water']},
                               read_ids=dict(world=[], tactical=[]), handbook=[], stale_premises=[]),
                  text=f'BEGIN BRIEFING\n{json.dumps(briefing_payload)}\nEND BRIEFING')
        self.advance(2)
        self.emit('knowledge-coverage', stage='adopted', actor_id=ACTOR, version='v1', operation_id='2' * 32,
                  milestone_wall=time.time(), request_id='request-2', ops_uncovered_at_request_start=3)
        # The player replaces its plan with `update_plan`: the reached goal closes as done, the water goal becomes
        # active on the delivered fact with its readiness condition kept, and the ridge is parked behind an observable
        # readiness condition at cut count 0, so it reads as parked 0 cuts until the cut below ages it to 1.
        items = [plan_item(2, 'Fill the canteen at the stream.', ready='The stream is in reach.', abandon='The stream becomes inaccessible.',
                           progress=dict(decisions=2, rewrites=1, cuts=0),
                           refs=[dict(kind='fact_id', id='fact-water')]),
                 plan_item(3, 'Scout the ridge.', 'parked', ready='The fog lifts.', parked_at=0)]
        updated = plan_bytes(1, 'Water is east of the trail.', items=items,
                             aim='Establish clean water and shelter.',
                             recent_closed=[dict(id='p1', text='Reach the trailhead.', closed_as='done', cut_age=0)])
        commit, event = commit_record(ACTOR, 1, updated, request='request-2', tool='call-plan')
        commits = directory / 'working-state-commits'
        commits.mkdir()
        (commits / 'v1.json').write_bytes(commit)
        self.emit('working-state-commit', **event)
        cut_items = [plan_item(2, 'Fill the canteen at the stream.', ready='The stream is in reach.', abandon='The stream becomes inaccessible.',
                               progress=dict(decisions=3, rewrites=1, cuts=1),
                               refs=[dict(kind='fact_id', id='fact-water')]),
                     plan_item(3, 'Scout the ridge.', 'parked', ready='The fog lifts.', parked_at=0,
                               progress=dict(decisions=0, rewrites=0, cuts=1))]
        cut = plan_bytes(2, 'Water is east of the trail.', items=cut_items, cut_count=1,
                         aim='Establish clean water and shelter.',
                         active_unchanged_cuts=1,
                         recent_closed=[dict(id='p1', text='Reach the trailhead.', closed_as='done', cut_age=1)])
        commit, event = commit_record(ACTOR, 2, cut, cause='cut', parent=event['commit_sha256'])
        (commits / 'v2.json').write_bytes(commit)
        self.emit('working-state-commit', **event)
        self.emit('context-cut', request_id='request-3', triggers=['high_mark'], outcome='cut', cut_result='target',
                  removed_turns=1, tokens_before=2000, tokens_after=1000, knowledge_version='v2', uncovered_turns=0,
                  working_state_revision=2, working_state_cut_count=1)
        self.emit('knowledge-delivery', delivered_knowledge_schema=DELIVERED_KNOWLEDGE,
                  kind='update', outcome='delivered', version='v2', previous_version='v1',
                  receiving_player_request_id='request-3', article_ids=['article-water'], fact_ids=['fact-water'])
        self.emit('tail-notice', request_id='request-3', kinds=['parked-recheck'], tokens=40)
        self.advance(2)

    def emit(self, event_type, **fields):
        self.lines += 1
        write_lines(self.trace, [dict(type=event_type, monotonic_ms=self.lines * 10, wall_time=iso(time.time()), **fields)])

    def advance(self, n):
        for _ in range(n):
            seq = self.runtime.status()['seq'] + 1
            request, call = f'request-{seq}', f'call-{seq}'
            observe = seq % 2 == 1
            actions = [] if observe else [key('j')]
            tool = 'computer_observe' if observe else 'computer_input'
            self.emit('request-start', request_id=request, logical_request_id=request, purpose='player')
            self.emit('request-fetch-start', request_id=request)
            self.emit('response-first-chunk', request_id=request)
            self.emit('response-complete', request_id=request, purpose='player', stop_reason='toolUse',
                      usage_available=True, usage=Run.usage(total=0.007),
                      reported_cost_usd='0.003', reported_provider='Fixture endpoint')
            self.emit('tool-start', request_id=request, tool_call_id=call, tool=tool,
                      arguments=dict(intent='Survey the trail.', **({} if observe else {'actions': actions})))
            operation, _ = self.runtime.observe(ACTOR) if observe else self.runtime.input(ACTOR, actions)
            assert operation['status'] == 'completed', operation
            result = dict(schema='player-computer-operation/1', operation_id=operation['operation_id'],
                          status=operation['status'], reason=operation['reason'], receipts=operation['receipts'],
                          source=operation['source'])
            self.emit('tool-result', request_id=request, tool_call_id=call,
                      result=dict(structuredContent=result, content=[dict(type='text', text=json.dumps(result))],
                                  isError=False))
        return dict(seq=self.runtime.status()['seq'])

    def partial_input(self):
        """One two-key input whose second key the target rejects: a real `partial` operation that fences input."""
        self.wire['reject_after'] = 1
        operation, _ = self.runtime.input(ACTOR, [key('j'), key('k')])
        assert (operation['status'], operation['delivery']['delivered']) == ('partial', 1), operation
        return dict(seq=operation['seq'], status=operation['status'])

    def amend_eviction(self, seq):
        binding = FakeBinding()
        path = record_path(self.records, SESSION, binding.binding_id, binding.binding_version)
        with RecordWriter.open(path) as writer, writer.transaction():
            source, = writer.connection.execute('SELECT source_id FROM steps WHERE seq=?', (seq,)).fetchone()
            changed = writer.amend_evicted([source])
            return dict(changed=changed, amended_through=writer.metadata_value('frame_amended_through', 0))

    def finalize(self, arbiter, close_custodian):
        requests = self.runtime.status()['seq']
        self.emit('settled', ok=True, reason='task_complete', player_requests=requests, requests=requests)
        close_custodian()
        self.runtime.close()
        digest_value = digest(self.directory / 'manifest.json')
        receipt = dict(schema=CAMPAIGN_RECEIPT, session=SESSION, manifest_sha256=digest_value, custody=CUSTODY)
        atomic_sidecar(self.directory / 'receipt.json', receipt, durable=True)
        assert arbiter.publish_clean(_terminal(self.directory, self.manifest, digest_value, receipt,
                                               'orderly_stop', None, time))
        evaluate(self.directory, FakeBinding(), self.records)
        self.final = True
        return dict(state='final')


def paired_runner_status(directory, runs, scenario):
    """Match runner values across routes, with distinct session IDs and snapshot times."""
    hygiene = {
        'drained': dict(state='ingestion-due', pending_count=13, last_version=None),
        'reset': dict(state='eligible', pending_count=0, last_version=2),
        'cooldown': dict(state='cooldown', pending_count=1, last_version=None),
        'half-open': dict(state='half-open', pending_count=1, last_version=None),
        'unavailable': {},
    }[scenario]
    snapshot = runner_status(hygiene=hygiene, latest_version=14, publication_count=14)
    if scenario == 'drained':
        end = snapshot['covered_prefix']['end']
        snapshot.update(state='ended', covered_prefix=dict(settled_through=25, end=end, restore=None),
                        unexamined_ops=0, drain=dict(state='drained', target_settled_through=25,
                            target_last_operation=end, deadline_wall=snapshot['updated_wall'],
                            examined_ops=25, confirmed_covered_ops=25))
    elif scenario == 'unavailable':
        # Exercise the real projection's parent-level withholding markers.
        snapshot.update(drain='private/drain', rate_breaker='private/breaker')
    for key, run in [('live', directory), ('complete', runs / 'complete')]:
        path = run / 'curator-runner' / 'status.json'
        path.parent.mkdir(exist_ok=True)
        written = snapshot['updated_wall'] - (1 if key == 'complete' else 0)
        atomic_sidecar(path, dict(snapshot, session=SESSIONS[key], updated_wall=written), replace=True)


def curator_inputs(directory):
    root = directory / 'curator-runner'
    status = root / 'status.json'
    reader = LiveReader(directory, root)

    def unexpected_session(*_):
        raise AssertionError('The fixture starts below the curator session threshold')

    try:
        runner = Runner(root, SESSION, run=directory, snapshot=reader, session_call=unexpected_session, look=dict)
        assert runner.poll()
        assert status.is_file()
    finally:
        reader.model.close()
    session = root / 'sessions' / 'admission-live' / 'water-session' / 'summary.json'
    session.parent.mkdir(parents=True)
    summary = host_summary('curator-water', '0.006')
    gate = root / 'gate.jsonl'
    verdict = dict(schema=CURATOR_GATE, operation='submission', operation_id='1' * 32,
                   status='published', base_version='v0', restored_from=None, version='v1',
                   submission='water-knowledge', session='curator-water', from_drafts=[], diagnostics=[], restore=None)
    write_lines(gate, [verdict])
    close_out = session.with_name('close-out.json')
    stamp = time.time()
    manifest = dict(schema='container-manifest/1', kind='curator-session', id='curator-water', owner_role='curator',
        inputs=dict(session_kind='admission', trace_sessions=['s01'], window_frames=3, drafts=[],
                    window=dict(session='s01', actor=ACTOR, first=1, last=3),
                    coverage=dict(schema=CURATOR_COVERAGE, session='s01', actor=ACTOR, last_step=3)),
        pinned=dict(knowledge_version='v0', trace_manifest_sha256='a' * 64, brief_sha256='b' * 64),
        budgets=dict(wall_seconds=60, memory_bytes=1024, disk_bytes=1024, cap_usd=None),
        provenance=dict(seconds=1, peak_memory_bytes=512, peak_disk_bytes=512), retention={},
        lifecycle=dict(state='sealed', started_wall=stamp - 1, ended_wall=stamp, stopped=None,
                       returncode=0, survivors=[], errors=[], refused=[]))
    frame = f'{SESSION}-1'
    editorial = [dict(schema=HINT_RESOLUTION, hint_id=HINT_ID, about=HINT_ARGS['about'],
                      outcome='incorporated', publication_version='v1', fact_ids=['fact-water'],
                      session_id='curator-water', recorded_wall=stamp)]
    queue = dict(schema=DELAYED_OUTCOME_QUEUE, max_open=32, max_history=64, max_age_windows=10,
                 open=[], history=[dict(question_id=HINT_ID, hint_id=HINT_ID, world=labels('live')['world'],
                    about=HINT_ARGS['about'], question_text=HINT_ARGS['text'], source_ids=[frame],
                    seeded_session='curator-water', windows_elapsed=0, status='resolved',
                    resolved_session='curator-water', resolved_by_fact_id='fact-water',
                    resolved_in_version='v1', resolved_citations=[frame])])
    delayed = dict(open_count=0, resolved_count=1, dismissed_count=0, expired_count=0,
                   seeded_in_session=1, resolved_in_session=1)
    pending = dict(schema=HINT_RESOLUTION, hint_id='cellar-lesson', about=['cellar'], outcome='deferred',
                   publication_version=None, fact_ids=[], session_id='curator-water', recorded_wall=stamp,
                   excerpt='Check the cellar before moving supplies.', world=labels('live')['world'], source_ids=[frame])
    write_lines(root / 'hint-resolutions.jsonl', [
        dict(pending, hint_id=HINT_ID, outcome='open'), *editorial, pending,
    ])
    editorial.append(pending)
    poll_file = root / 'polls.jsonl'
    poll = json.loads(poll_file.read_bytes())
    endpoint = '2' * 32
    poll.update(decision=dict(leading_actor=ACTOR, leading_run_length=40, actor_ended=False,
                              regular_threshold=40, disposition='regular',
                              window_label='water-session'),
                coverage_delivery=dict(actor_id=ACTOR, version='v1', operation_id=endpoint,
                    confirmed_wall=stamp - .9, export_ready_wall=stamp - .8, driver_list_ready_wall=stamp - .7,
                    host_staged_wall=stamp - .6, host_adopted_wall=stamp - .5, host_adopted_request_id='request-2',
                    ops_uncovered_at_request_start=3, restore_wall=None, restore_list_ready_wall=None,
                    host_restored_wall=None, host_refused_wall=None, host_refusal_reason=None))
    write_lines(poll_file, [poll])
    write_lines(root / 'examined.jsonl', [dict(schema=CURATOR_RUNNER_EXAMINED, event='start',
                                             poll_id=poll['poll_id'], label='water-session')])
    atomic_sidecar(root / 'delayed-outcomes.json', queue)
    summary.update(hint_resolutions=editorial, delayed_outcomes=delayed)
    atomic_sidecar(session, summary)
    atomic_sidecar(close_out, dict(manifest=manifest, verdicts=[verdict], drafts={}, published_after='v1',
                                   hint_resolutions=editorial, delayed_outcomes=delayed))
    drafts = root / 'drafts'
    draft = draft_manifest('water-draft')
    draft['provenance']['sessions'] = ['curator-water']
    write_draft(drafts, 'drafts', draft)
    return ['--curator-runner-status', str(status), '--curator-results', f'Gate={gate}', '--curator-sessions',
            f'Sessions={close_out}', '--curator-drafts', f'Drafts={drafts}']


class Viewer:
    def __init__(self, directory, records, runs, options):
        self.port = free_loopback_port()
        self.child = None
        self.command = [sys.executable, '-m', __spec__.name, '--viewer', '--run', str(directory), '--root', str(records),
                        '--runs', str(runs), '--port', str(self.port), '--binding', 'fixture', *options]

    def up(self):
        if self.child is not None:
            return
        self.child = subprocess.Popen(self.command, cwd=ROOT, stdout=sys.stderr)
        deadline = time.monotonic() + 15
        while self.child.poll() is None and time.monotonic() < deadline:
            try:
                with request(self.port, f'/api/view/run/{SESSION}/summary') as response:
                    if response.status == 200:
                        return
            except OSError:
                pass
            time.sleep(.03)
        raise RuntimeError('Viewer did not serve a live run summary')

    def down(self):
        if self.child is None:
            return
        if self.child.poll() is None:
            self.child.terminate()
            try:
                self.child.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self.child.kill()
                self.child.wait()
        self.child = None


@contextmanager
def request(port, path):
    connection = HTTPConnection('127.0.0.1', port, timeout=1)
    try:
        connection.request('GET', path)
        yield connection.getresponse()
    finally:
        connection.close()


class Requests:
    """Count actual requests as the gateway forwards them to the two upstream services."""

    def __init__(self):
        self.lock = threading.Lock()
        self.counts = Counter()

    def record(self, method, path):
        with self.lock:
            self.counts[f'{method} {path}'] += 1

    def snapshot(self):
        with self.lock:
            return dict(self.counts)

    def connection(self, *args, **kwargs):
        counts = self

        class CountingConnection(HTTPConnection):
            def request(self, method, url, *args, **kwargs):
                counts.record(method, url)
                return super().request(method, url, *args, **kwargs)

        return CountingConnection(*args, **kwargs)


@contextmanager
def serving(server, thread=None):
    if thread is None:
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .05}, daemon=True)
        thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}'
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def control(live, viewer, arbiter, requests, close_custodian, pause_mode):
    lock = threading.Lock()

    class Controls(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, status, value):
            data = json.dumps(value).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path != '/__ctl/state':
                return self.reply(404, {})
            return self.reply(200, dict(requests=requests.snapshot(), paused=arbiter.paused.is_set(),
                                        reason=arbiter.reason, channel_stopped=live.receiver_stopped.is_set()))

        def do_POST(self):
            route = urlsplit(self.path)
            query = parse_qs(route.query)
            try:
                with lock:
                    if route.path == '/__ctl/advance' and not live.final:
                        n = int(query['n'][0])
                        if not 1 <= n <= 100:
                            raise ValueError('Advance requires 1 to 100 operations')
                        result = live.advance(n)
                    elif route.path == '/__ctl/partial_input' and not live.final:
                        result = live.partial_input()
                    elif route.path == '/__ctl/viewer':
                        action = {'up': viewer.up, 'down': viewer.down}[query['mode'][0]]
                        action()
                        result = dict(mode=query['mode'][0])
                    elif route.path == '/__ctl/finalize' and not live.final:
                        result = live.finalize(arbiter, close_custodian)
                    elif route.path == '/__ctl/amend_eviction':
                        result = live.amend_eviction(int(query['seq'][0]))
                    elif route.path == '/__ctl/pause_mode':
                        mode = query['mode'][0]
                        if mode not in ('normal', 'reject'):
                            raise ValueError(f'Unknown pause mode: {mode}')
                        pause_mode['mode'] = mode
                        result = dict(mode=mode)
                    elif route.path == '/__ctl/custodian' and query['mode'][0] == 'down':
                        close_custodian()
                        result = dict(mode='down')
                    else:
                        return self.reply(404, {})
            except Exception as error:
                return self.reply(500, dict(error=f'{type(error).__name__}: {error}'))
            return self.reply(200, result)

    return ThreadingHTTPServer(('127.0.0.1', 0), Controls)


def run_fixture():
    stopped = threading.Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stopped.set())
    with TemporaryDirectory(prefix='spectator-browser-') as temp, ExitStack() as stack:
        root = Path(temp).resolve()
        runs, records, directory = root / 'runs', root / 'evaluations', root / 'live'
        recorded_runs(runs, records)
        directory.mkdir()
        channel, receiver_stopped, wire = stack.enter_context(pixel_receiver())
        live = LiveRun(directory, records, channel, receiver_stopped)
        live.wire = wire
        stack.callback(live.runtime.close)
        viewer = Viewer(directory, records, runs, curator_inputs(directory))
        if sys.argv[1:2] == ['--runner-case']:
            paired_runner_status(directory, runs, sys.argv[2])
        stack.callback(viewer.down)
        viewer.up()
        manifest_digest = digest(directory / 'manifest.json')
        write_watch_start_atomic(directory, dict(schema=WATCH_START_SCHEMA, session=SESSION, claim_id=CLAIM['claim_id'],
            source_commit=SOURCE, manifest_sha256=manifest_digest, viewer_port=viewer.port))
        atomic_sidecar(directory / 'started.json', dict(schema=COMPUTER_START, session=SESSION, started_wall=time.time(),
                                                       seq=0, settled_through=0, storage=live.runtime.store.storage))
        memory = Journal(directory / 'player.sqlite3')
        stack.callback(memory.close)
        memory.record_call(HINT_ID, ACTOR, 'player_hint', HINT_ARGS)
        memory.hint(HINT_ID, ACTOR, HINT_ARGS['text'], [], HINT_ARGS['intent'], [],
                    about=HINT_ARGS['about'], kind=HINT_ARGS['kind'])
        app = Application(live.runtime, memory, directory / 'contexts', knowledge=directory / 'delivered-knowledge.json')
        custodian = stack.enter_context(ExitStack())
        port, token = free_loopback_port(), 'a' * 64
        arbiter = PauseArbiter(directory, SESSION, lambda: _fence(port, token))
        requests = Requests()

        pause_mode = dict(mode='normal')

        def pause(reason):
            requests.record('POST', '/api/pause')
            if pause_mode['mode'] == 'reject':
                return 503, dict(error='Pause disposition is not yet durable')
            return arbiter.request(reason)

        watch = gateway(directory, SESSION, SOURCE, port, pause, viewer_port=viewer.port,
                        connection_factory=requests.connection)
        origin = stack.enter_context(serving(watch))
        native, thread = serve(app, port, fence_token=token, supervisor_pause_url=origin + '/api/pause')
        custodian.enter_context(serving(native, thread))
        atomic_sidecar(directory / 'ready.json', live.runtime.ready(port))
        ctl = stack.enter_context(serving(control(live, viewer, arbiter, requests, custodian.close, pause_mode)))
        print(json.dumps(dict(url=origin + '/', control=ctl, sessions=SESSIONS, hostile=XSS)), flush=True)
        # EOF on the owning Node process's pipe also tears down the fixture after a forced exit.
        while not stopped.is_set():
            if select.select([sys.stdin], [], [], .1)[0] and not sys.stdin.buffer.read1(1):
                break


if __name__ == '__main__':
    if sys.argv[1:2] == ['--viewer']:
        from harness.viewer import __main__ as viewer_command

        viewer_command.BINDINGS['fixture'] = ('tests.test_evaluation_core', 'FakeBinding')
        raise SystemExit(viewer_command.main(sys.argv[2:]))
    run_fixture()
