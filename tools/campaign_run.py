"""One frozen gameplay admission with a sole mechanical custodian and the selected player host."""
from __future__ import annotations

import argparse
from decimal import Decimal
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import threading
import time

ROOT=Path(__file__).resolve().parents[1]
if __package__ in (None,''):sys.path.insert(0,str(ROOT))

from harness.application import Application
from harness.computer.launch import OwnedTarget
from harness.computer.runtime import ComputerRuntime
from harness.evaluation.core.sources import RECEIPT_SCHEMA
from harness.jsonio import file_sha256,strict_loads
from harness.player.journal import Journal
from harness.player.knowledge import Knowledge
from harness.player.source_index import SourceIndex
from harness.server import serve
from harness.trace.snapshot import drain_prefix,stage
from harness.trace.stores import (CURATOR_READ_LOCK,DRAIN_REQUEST,DRAIN_REQUEST_SCHEMA,PLANNED_OUTCOMES,
                                  READ_HOLD_BOUND_SECONDS,STORE_CLOSING_MARKER)
from tools.campaign_package import DELIVERED_DIRECTORY,RUNNER_DIRECTORY,preflight,usd_text
from tools.campaign_player import run_hosts,write_new
from tools.source_index import board_source_pins, read_board
from tools.campaign_resume import (EXPECTED_FINGERPRINT,FINGERPRINT,RESUME_SCHEMA,RESUME_SUMMARY,atomic_sidecar,
    capture_userdir_fingerprint,check_envelope_deadline,prepared_userdir,verify_userdir_fingerprint)


def accounting(profile: dict,route: dict,driver: dict | None,hosts_started: bool) -> dict:
    """Preserve the observed provider subtotal and the unknown cost counts separately."""
    bound=Decimal(route['unpriced_request_usd'])
    recall_bound=Decimal(0)
    reported=Decimal(driver['reported_usd']) if driver else Decimal(0)
    unpriced=driver['unpriced_requests'] if driver else 0
    return dict(spend_limit_usd=profile['spend_limit_usd'],reported_usd=usd_text(reported),unpriced_requests=unpriced,
        unpriced_request_usd=usd_text(bound),unpriced_recall_requests=0,unpriced_recall_request_usd=usd_text(recall_bound),
        spent_usd=usd_text(reported),
        observed_attempts=driver['observed_attempts'] if driver else 0,
        observed_recall_attempts=0,
        spend_complete=driver['spend_complete'] if driver else not hosts_started)


def close_store(directory: Path,session: str,close,attempt) -> None:
    """Close-out only, after input is revoked: refuse new curator reads, wait within the bound for admitted ones, then close.

    Without a configured reader (no `curator-read.lock`) the store closes at once. A reader
    holds a shared lock from admission until its connection closes and is refused once the
    marker exists; the exclusive lock is held, when acquired, until the store is closed.
    """
    lock=directory/CURATOR_READ_LOCK
    if not attempt('curator_read_lock',lock.exists):
        attempt('store_close',close);return
    attempt('store_closing_marker',lambda:write_new(directory/STORE_CLOSING_MARKER,
        dict(schema='store-closing/1',session=session,closing_wall=time.time())))
    def wait():
        descriptor=os.open(lock,os.O_RDONLY);end=time.monotonic()+READ_HOLD_BOUND_SECONDS
        try:
            while True:
                try:fcntl.flock(descriptor,fcntl.LOCK_EX|fcntl.LOCK_NB);return descriptor
                except BlockingIOError:
                    if time.monotonic()>=end:return descriptor
                    time.sleep(.01)
        except BaseException:
            os.close(descriptor);raise
    descriptor=attempt('curator_read_wait',wait)
    attempt('store_close',close)
    if descriptor is not None:attempt('curator_read_release',lambda:os.close(descriptor))


def _verify_resume_launch(directory: Path, profile: dict, *, board_sha256: str,
                          require_userdir_fingerprint: bool) -> str | None:
    """Return the verified persistence mode while the owner holds the launch lock."""
    expected = directory / EXPECTED_FINGERPRINT
    summary = directory / RESUME_SUMMARY
    initial_files = profile['initial_files']
    has_fingerprint = expected.exists() or expected.is_symlink() or str(expected) in initial_files
    has_summary = summary.exists() or summary.is_symlink() or str(summary) in initial_files
    if not has_summary:
        if has_fingerprint and (profile['labels']['admission'] or 0) > 1:
            raise ValueError(f'Missing required {RESUME_SUMMARY}')
        if has_fingerprint:
            verify_userdir_fingerprint(expected, prepared_userdir(profile), root=ROOT,
                                       frozen_sha256=initial_files.get(str(expected)))
        elif require_userdir_fingerprint:
            raise ValueError(f'Missing required {EXPECTED_FINGERPRINT}')
        return None

    if summary.is_symlink() or not summary.is_file():
        raise ValueError(f'Invalid {RESUME_SUMMARY}')
    raw = summary.read_bytes()
    if hashlib.sha256(raw).hexdigest() != initial_files.get(str(summary)):
        raise ValueError(f'{RESUME_SUMMARY}: missing manifest pin or frozen bytes differ')
    resume = strict_loads(raw)
    if (not isinstance(resume, dict) or resume.get('schema') != RESUME_SCHEMA
            or resume.get('session') != profile['session']
            or resume.get('predecessor_session') == profile['session']
            or resume.get('working_state_sha256') != board_sha256
            or resume.get('persistence_mode') not in ('native-exit-zero', 'save-to-title')):
        raise ValueError(f'Invalid or mismatched {RESUME_SUMMARY}')
    check_envelope_deadline(resume['spend']['deadline_utc'], wall_seconds=profile['wall_seconds'])

    if str(expected) not in initial_files:
        raise ValueError(f'{EXPECTED_FINGERPRINT}: missing manifest pin')
    fingerprint = verify_userdir_fingerprint(expected, prepared_userdir(profile), root=ROOT,
        frozen_sha256=initial_files[str(expected)])
    if resume.get('predecessor_session') != fingerprint['session']:
        raise ValueError(f'{RESUME_SUMMARY}: predecessor session differs from {EXPECTED_FINGERPRINT}')
    return resume['persistence_mode']


def run_campaign(directory: Path, *, require_userdir_fingerprint: bool=False) -> dict:
    directory=directory.resolve(strict=True)
    profile,route,target=preflight(directory)
    secret=os.environ.get(route['api_key_env'])
    if not secret:raise ValueError('Selected provider credential is unavailable; supply only its explicit environment variable')
    started=time.monotonic();deadline=started+profile['wall_seconds']
    owner=OwnedTarget(directory,profile['session'],target,Path(profile['library']['path']),Path(profile['shared_lock']),deadline)
    runtime=memory=server=server_thread=None
    stopped=threading.Event();driver=None
    fingerprint=None
    report=dict(schema=RECEIPT_SCHEMA,session=profile['session'],source_commit=profile['source_commit'],
                started_wall=time.time(),outcome='incomplete',lineage_head=None,spend_authorization=None,normal_save_claimed_by_harness=False,
                deciding_hosts_quiescent=False,native_absence_verified=False,input_authority_revoked=False)
    def cancel(signum,frame):
        stopped.set()
        if owner.channel is not None:owner.channel.stop('Operator signal cancellation')
    def attempt(name,function):
        try:return function()
        except BaseException as exc:
            report[name+'_error']=type(exc).__name__;return None
    def capture_before_unlock(_cleanup):
        nonlocal fingerprint
        userdir=prepared_userdir(profile)
        if userdir.exists():
            value=capture_userdir_fingerprint(userdir,profile['session'],root=ROOT)
            atomic_sidecar(directory/FINGERPRINT,value)
            fingerprint=value
    def close_native():
        cleanup=attempt('native_cleanup',lambda:owner.close(before_unlock=capture_before_unlock))
        if cleanup is None:return False
        report['cleanup']=cleanup
        report['native_absence_verified']=cleanup['native_absence_verified']
        native=cleanup.get('native',{})
        normal=(cleanup['normal_native_exit_zero'] is True and native.get('returncode')==0
                and native.get('signals')==[])
        report['normal_native_exit_zero']=normal
        return normal and not stopped.is_set()
    previous={sig:signal.signal(sig,cancel) for sig in (signal.SIGINT,signal.SIGTERM)}
    try:
        owner.reserve()
        board_bytes, board = read_board(directory / 'working-state.json')
        board_sha256 = hashlib.sha256(board_bytes).hexdigest()
        if board_sha256 != profile['files']['working-state.json']:
            raise ValueError('Frozen working state digest differs')
        verified_resume_mode = _verify_resume_launch(directory, profile, board_sha256=board_sha256,
            require_userdir_fingerprint=require_userdir_fingerprint)
        # Unsupported selected player stores reject before a native child exists.
        player_path=Path(profile['player_store']);player_path.parent.mkdir(parents=True,exist_ok=True)
        memory=Journal(player_path)
        if stopped.is_set():raise ValueError('Cancelled before native launch')
        (Path(profile['shared_lock']).parent.parent/'logs').mkdir(parents=True,exist_ok=True)
        channel=owner.start()
        if stopped.is_set():
            channel.stop('Cancelled during native launch')
            raise ValueError('Cancelled during native launch')
        runtime=ComputerRuntime(directory,profile['session'],channel,owner.process,deadline,profile['limits'],max_actors=profile['max_actors'])
        owner.wait_target()
        if stopped.is_set():raise ValueError('Cancelled before actor admission')
        source_index=SourceIndex.from_file(
            directory/'source-index.json',
            root_dir=ROOT,
            expected_world=profile['labels']['world'],
            expected_lineage=profile['labels']['lineage'],
            check_labels=True,
        )
        pins = board_source_pins(board, source_index, Knowledge(directory / 'delivered-knowledge.json').value,
                                 session=profile['session'])
        application=Application(
            runtime,memory,directory/'contexts',
            knowledge=directory/'delivered-knowledge.json',
            source_index=source_index,
            initial_agenda_refs=pins['retrievable'],
        )
        server,server_thread=serve(application,profile['port'],operator_stopped=stopped)
        write_new(directory/'ready.json',dict(schema='computer-ready/1',session=profile['session'],pid=owner.process.pid,
            viewer_url=f"http://127.0.0.1:{profile['port']}/",ready_wall=time.time()))
        # A package that delivers newer knowledge versions reads them where the curator runner leaves them.
        live_updates=directory/RUNNER_DIRECTORY/DELIVERED_DIRECTORY if profile['live_knowledge_updates'] else None
        driver=run_hosts(directory,profile,route,application,secret,stopped,deadline,live_updates,
            native_exit_zero=close_native,verified_resume_mode=verified_resume_mode,board_bytes=board_bytes)
        report['driver']=driver
        report['deciding_hosts_quiescent']=all(r['cleanup']['process_absent'] and r['cleanup']['group_absent'] for r in driver['actors'])
        report['outcome']=driver['outcome']
    except (Exception,KeyboardInterrupt) as exc:
        report['reason']=f'{type(exc).__name__}: {str(exc)[:600]}'
    finally:
        if runtime is not None:attempt('pause',lambda:runtime.stop('Custodian closeout; no rearm'))
        # An accepted finish after EOF can ask for the cleanup evidence early.
        if 'cleanup' not in report and 'native_cleanup_error' not in report:close_native()
        report['input_authority_revoked']=bool(owner.channel and owner.channel.stopped.is_set()) or report['native_absence_verified']
        if server is not None:
            attempt('server_shutdown',server.shutdown);attempt('server_close',server.server_close)
            attempt('server_join',lambda:server_thread.join(2))
        # Input is revoked above; only the store's closing may wait for an admitted curator read.
        if runtime is not None:close_store(directory,profile['session'],runtime.store.close,attempt)
        if memory is not None:attempt('player_store_close',memory.close)
        if stopped.is_set():
            report['outcome']='interrupted'
        drain=profile['curator_drain']
        if (drain is not None and (directory/CURATOR_READ_LOCK).is_file()
                and report['outcome'] in PLANNED_OUTCOMES and 'store_close_error' not in report
                and all(report[field] is True for field in ('input_authority_revoked','native_absence_verified',
                                                           'deciding_hosts_quiescent'))):
            def request_drain():
                prefix=stage(directory,None,closed_store=True)
                actors=drain_prefix(prefix)
                if prefix.session_id!=profile['session'] or stopped.is_set():
                    return
                now=time.time()
                drain_deadline=min(now+drain['max_seconds'],
                    now+deadline-time.monotonic()-drain['closeout_reserve_seconds'])
                atomic_sidecar(directory/RUNNER_DIRECTORY/DRAIN_REQUEST,
                    dict(schema=DRAIN_REQUEST_SCHEMA,session=profile['session'],actors=actors,
                         last_operation=next((actor['last_operation'] for actor in reversed(actors) if actor['steps']),None),
                         drain_deadline_wall=drain_deadline))
            attempt('curator_drain',request_drain)
        if driver is None:
            # Without a completed driver report, do not call an actor absent.
            # Before any actor directory exists, zero hosts were launched.
            report['deciding_hosts_quiescent']=not (directory/'actors').exists()
        report['ended_wall']=time.time();report['elapsed_seconds']=time.monotonic()-started
        report['accounting']=accounting(profile,route,driver,(directory/'actors').exists())
        def write_receipt():
            receipt=directory/'receipt.json'
            if stopped.is_set():
                report['outcome']='interrupted'
            write_new(receipt,report)
            if fingerprint is not None:
                try:
                    atomic_sidecar(directory/FINGERPRINT,
                        dict(fingerprint,receipt_sha256=file_sha256(receipt)),replace=True)
                except OSError as exc:
                    print(f'campaign_run: could not bind {FINGERPRINT} to receipt: {exc}',file=sys.stderr)
        attempt('receipt',write_receipt)
        for sig,handler in previous.items():attempt('signal_restore',lambda sig=sig,handler=handler:signal.signal(sig,handler))
    return report


def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,required=True)
    parser.add_argument('--require-userdir-fingerprint',action='store_true')
    args=parser.parse_args(argv)
    result=run_campaign(args.run,require_userdir_fingerprint=args.require_userdir_fingerprint)
    print(json.dumps(result))
    # This exit code certifies bounded orchestration/owned cleanup, not game save,
    # native normal exit, a win or a qualified gameplay outcome.
    return 0 if (result['outcome'] in PLANNED_OUTCOMES and result['deciding_hosts_quiescent']
                 and result['native_absence_verified'] and result['input_authority_revoked']) else 1


if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,KeyError) as exc:raise SystemExit(f'Campaign refused: {type(exc).__name__}: {exc}')
