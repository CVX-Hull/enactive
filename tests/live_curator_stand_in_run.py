"""Run the supervisor and curator against local synthetic operations and a loopback provider.

The synthetic custodian seals a real store and exits. The production broker and curator
remain alive for its planned tail drain. Every artifact is written below the selected output.
"""
from __future__ import annotations

from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
from unittest.mock import patch

from harness.computer.protocol import DEFAULT_STORAGE_POLICY
from harness.jsonio import canonical, file_sha256
from harness.watch_terminal import verify_watch_terminal_on_disk
from tests import curator_stand_in
from tests.curator_stand_in import StandIn
from tests.curator_trace import _Writer
from tests.test_campaign_run import SESSION, package, write_manifest
from tools import campaign_package, campaign_supervision
from tools.campaign_resume import atomic_sidecar
from tools.campaign_run import _drain, _save_evidence
from tools.spend_authorization import Ledger

ROOT = Path(__file__).resolve().parents[1]


def writer(run: Path, actors: int, steps: int, pace: float, port: int) -> int:
    started = time.time()
    profile = json.loads((run / 'manifest.json').read_bytes())
    session = profile['session']
    atomic_sidecar(run / 'started.json', dict(schema='computer-start/2', session=session, started_wall=started,
                   seq=0, settled_through=0, storage=DEFAULT_STORAGE_POLICY))
    source = _Writer(run, session)
    atomic_sidecar(run / 'ready.json', dict(schema='computer-ready/2', session=session, pid=0, ready_wall=time.time(),
                   viewer_url=f'http://127.0.0.1:{port}/', seq=0, settled_through=0, storage=DEFAULT_STORAGE_POLICY))
    try:
        digest = hashlib.sha256()
        with (run / 'actors.jsonl').open('wb') as log:
            for index in range(1, actors + 1):
                actor = source.new_actor()
                for _ in range(steps):
                    source.step()
                    if pace:
                        time.sleep(pace)
                if index < actors:
                    source.handoff()
                actor_id = actor['actor_id']
                evidence = run / 'actors' / actor_id / 'driver-receipt.json'
                atomic_sidecar(evidence, dict(actor_id=actor_id, synthetic=True), durable=True)
                last = dict(actor_id=actor_id, ref=evidence.relative_to(run).as_posix(), sha256=file_sha256(evidence))
                line = (canonical(last) + '\n').encode()
                log.write(line)
                digest.update(line)
        end = source.store.settled_through()
        operation = source.store.connection.execute('SELECT actor, id FROM operations WHERE seq=?', (end,)).fetchone()
        seal = source.store.seal_and_close()
        tail = dict(actor_id=operation[0], op_seq=end, operation=operation[1]) if operation is not None else None
        driver = run / 'driver.json'
        atomic_sidecar(driver, dict(schema='player-driver/10', session=session, outcome='orderly_stop', finish_up=None,
            actor_count=actors, last_actor=last, actor_index_sha256=digest.hexdigest(), board_tip=None,
            operation_tail=tail, settled_through=end, terminal_unacknowledged_input=None), durable=True)
        _drain(run, session, end, time.time() + 45)
        prepared = run / 'synthetic-saves'
        prepared.mkdir()
        save_ref = _save_evidence(run, prepared)
        atomic_sidecar(run / 'receipt.json', dict(schema='campaign-receipt/10', session=session,
            manifest_sha256=file_sha256(run / 'manifest.json'), started_at=started, ended_at=time.time(),
            outcome='orderly_stop', pause=False, custody=dict(native_absence_verified=True, normal_native_exit_zero=True,
                deciding_hosts_quiescent=True, input_authority_revoked=True),
            driver_ref=dict(ref=driver.name, sha256=file_sha256(driver), actor_count=actors),
            spend=dict(reported_usd='0', observed_attempts=0, unreported_attempts=0, complete=True),
            store_seal=seal, save_evidence_ref=save_ref), durable=True)
    finally:
        source.store.close()
    return 0


def rehearse(output: Path, *, actors: int, steps: int, pace: float) -> dict:
    output.mkdir(parents=True, exist_ok=False)
    runtime = output / '.runtime'
    original = curator_stand_in.script

    def distinct_facts(messages, *args, **kwargs):
        calls = original(messages, *args, **kwargs)
        for index, (tool, arguments) in enumerate(calls or ()):
            if tool == 'write_file' and arguments['path'] == 'submissions/stand-in/submission.json':
                value = json.loads(arguments['content'])
                for change in value['changes']:
                    fact = change['fact']
                    if fact['citations']:
                        fact['id'] = 'f-' + fact['citations'][0].rsplit('-', 1)[-1]
                calls[index] = (tool, dict(arguments, content=json.dumps(value)))
        return calls

    with patch.object(curator_stand_in, 'script', distinct_facts), StandIn(cost=0) as provider:
        upstream = dict(schema='curator-runner-config/4', arm='terra', service_tier='default',
            knowledge_root=str(runtime / 'knowledge' / 'stand-in'), upstream=provider.url,
            trigger_steps=steps * actors + 1, ceiling_steps=steps * actors + 1, poll_seconds=.1, watch_seconds=.1,
            hygiene=dict(enabled=False))
        run, profile = package(output, world='World', lineage='Fixture', live=True, curator=upstream)
        profile['port'] = campaign_supervision.free_loopback_port()
        write_manifest(run, profile)
        path = Ledger.path_for(runtime, profile['authorization']['id'])
        ledger = Ledger.create(profile['lineage']['key'], '100', '1', '2099-01-01T00:00:00Z',
            path=path, policy_sha256=profile['authorization']['policy_sha256'])
        route = json.loads((run / 'route.json').read_bytes())
        target = json.loads((run / 'target.json').read_bytes())
        handles = {}
        after_exit = []

        class Requests(list):
            def append(self, request):
                custodian = handles.get('custodian')
                after_exit.append(custodian is not None and custodian.poll() is not None)
                super().append(request)

        provider.requests = Requests()

        def spawn(argv, **kwargs):
            if 'tools.campaign_run' in argv:
                argv = [sys.executable, '-m', 'tests.live_curator_stand_in_run', 'writer', str(run),
                        '--actors', str(actors), '--steps', str(steps), '--pace', str(pace), '--port', str(profile['port'])]
                label = 'custodian'
            elif 'tools.curator_host.live_runner' in argv:
                argv.extend(('--runtime-root', str(runtime)))
                label = 'curator'
            else:
                label = 'auxiliary'
            handle = subprocess.Popen(argv, **dict(kwargs, cwd=ROOT))
            handles[label] = handle
            return handle

        with patch.object(campaign_supervision, 'ROOT', output), patch.object(campaign_package, 'ROOT', output),                 patch.object(campaign_supervision, 'preflight', return_value=(profile, route, target)),                 patch.object(campaign_supervision, 'credential', return_value='offline-test-credential'):
            campaign_supervision.run_supervised(run, popen=spawn)
        status_path = run / 'curator-runner/status.json'
        status = json.loads(status_path.read_bytes())
        outcome, receipt = verify_watch_terminal_on_disk(run, expected_session=SESSION)
        holds = ledger.status()['holds']
        report = dict(session=SESSION, outcome=outcome['outcome'], curator_status=status,
                      custodian_reaped=handles['custodian'].poll() is not None,
                      curator_reaped=handles['curator'].poll() is not None,
                      brokered_requests=len(provider.requests), tail_brokered_requests=sum(after_exit), lanes=sorted({row['lane'] for row in holds}),
                      last_operation=status['drain']['target_last_operation'] if status.get('drain') else None,
                      actors=receipt['driver_ref']['actor_count'])
        atomic_sidecar(output / 'report.json', report, durable=True)
        return report


def main(argv=None) -> int:
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    run = sub.add_parser('run')
    run.add_argument('--output', type=Path, required=True)
    write = sub.add_parser('writer')
    write.add_argument('directory', type=Path)
    write.add_argument('--port', type=int, required=True)
    for command in (run, write):
        command.add_argument('--actors', type=int, default=2)
        command.add_argument('--steps', type=int, default=2)
        command.add_argument('--pace', type=float, default=.05)
    args = parser.parse_args(argv)
    if args.actors <= 0 or args.steps <= 0 or args.pace < 0:
        parser.error('Select positive actor and operation counts and a nonnegative pace')
    if args.mode == 'writer':
        return writer(args.directory, args.actors, args.steps, args.pace, args.port)
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / '.runtime'):
        parser.error('Choose a fresh directory inside this checkout runtime')
    report = rehearse(output, actors=args.actors, steps=args.steps, pace=args.pace)
    print(json.dumps(report))
    return 0 if (report['outcome'] == 'orderly_stop' and report['tail_brokered_requests'] > 0
                 and report['curator_status']['drain']['state'] == 'drained') else 1


if __name__ == '__main__':
    raise SystemExit(main())
