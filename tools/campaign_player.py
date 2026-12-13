"""Finite actors of the selected player host over one live mechanical custodian."""
from __future__ import annotations

from collections import deque
from collections.abc import Callable
from itertools import count
from datetime import datetime
from decimal import Context, Decimal
import hashlib
import json
from math import isfinite
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

from harness.computer.channel import NATIVE_EOF_REASON
from harness.computer.launch import close_group
from harness.contracts import (
    PLAYER_DRIVER as DRIVER_SCHEMA,
    PLAYER_HOST as HOST_SCHEMA,
    PLAYER_HOST_INPUTS, PLAYER_HOST_TELEMETRY, coverage_delivery_key, host_coverage_milestone, wall_seconds,
)
from harness.computer.protocol import ControlError,canonical,read_json
from harness.curator.operational_notes import MAX_PERSISTED_BYTES, validate as validate_operational_notes
from harness.curator.runner import COVERAGE_DELIVERY_FILE, CUT_DEMAND_FILE, CUT_DEMAND_TTL_SECONDS
from harness.finish_up import finish_up_requested, read_finish_up_request, sync_directory
from harness.money import format_usd, parse_usd, verified_pre_dispatch_refusal
from harness.watch_terminal import actor_id_ordinal
from harness.jsonio import file_sha256,strict_loads
from harness.player.knowledge import Knowledge,version_number
from tools.campaign_package import RUNNER_DIRECTORY
from tools.campaign_resume import atomic_sidecar, read_lineage_board_commit
from tools.lineage_head import Lineage
from tools.player_working_state import read_board_commit, serialize_working_state
from tools.spend_broker import validate_broker_url
from tools.configure_player_tools import ROOT,configuration
from tools.source_index import read_board

#: An actor's append-only list of adopted versions and covered-prefix updates, beside its frozen inputs.
UPDATES_FILE='knowledge-updates.jsonl'
UPDATE_ENTRY_SCHEMA='knowledge-update-entry/1'
COVERAGE_ENTRY_SCHEMA='coverage-update-entry/1'
COVERED_PREFIX_FILE='covered-prefix.json'
COVERED_PREFIX_SCHEMA='curator-covered-prefix/1'
VERSION_FILE=re.compile(r'v(0|[1-9][0-9]*)\.json')
HEX_ID=re.compile(r'[0-9a-f]{32}')
#: The longest one host telemetry line may be.
EVENT_LINE_LIMIT=32*1048576
POST_FENCE_TURNS = 2
EXACT = Context(prec=4000)


def write_new(path: Path,value,*,text=False) -> None:
    with path.open('x') as stream:
        stream.write(value if text else canonical(value)+'\n')
    path.chmod(0o600)


class CoverageDelivery:
    """Best-effort latest delivery from the background list writer and the host telemetry drain."""

    def __init__(self, path: Path, session: str):
        self.path, self.session = path, session
        self.lock = threading.Lock()
        self.latest = {}

    def update(self, identity: dict, **fields) -> None:
        key = coverage_delivery_key(identity)
        with self.lock:
            previous = coverage_delivery_key(self.latest)
            if key is not None and key != previous:
                if previous and int(key[1][1:]) < int(previous[1][1:]):
                    return
                self.latest = dict(zip(('actor_id', 'version', 'operation_id'), key))
            for field, value in fields.items():
                if field in ('driver_list_ready_wall', 'host_staged_wall') and field in self.latest:
                    value = min(value, self.latest[field])
                self.latest[field] = value
            try:
                atomic_sidecar(self.path, dict(session=self.session, **self.latest), replace=True)
            except OSError:
                pass  # telemetry cannot stop play

    def list_ready(self, entries: list[dict], wall: float) -> None:
        for entry in entries:
            if entry['schema'] == COVERAGE_ENTRY_SCHEMA:
                if entry['restored']:
                    self.update(entry, restore_list_ready_wall=wall)
                else:
                    self.update(entry, driver_list_ready_wall=wall)

    def host_event(self, value: dict) -> None:
        event = host_coverage_milestone(value)
        if event is None:
            return
        stage, wall = event['stage'], event['milestone_wall']
        if stage == 'restored':
            self.update(event, host_restored_wall=wall)
        elif coverage_delivery_key(event) is not None:
            if stage == 'staged':
                self.update(event, host_staged_wall=wall)
            elif stage == 'adopted':
                self.update(event, host_adopted_wall=wall, host_adopted_request_id=event['request_id'],
                            ops_uncovered_at_request_start=event['ops_uncovered_at_request_start'])
            elif stage == 'refused':
                self.update(event, host_refused_wall=wall, host_refusal_reason=event['reason'])


class LiveKnowledge:
    """Newer delivered-knowledge versions for the actors of one run (`live_knowledge_updates`).

    The curator runner leaves each confirmed version whole as `vN.json` in `source`. `poll` adopts the
    highest one above the current version that is `delivered-knowledge/7`, names version `vN` and comes
    from the repository of the version already held (any repository after the empty file). For the
    running actor (`begin`) it copies the file to `knowledge/vN.json` in the actor's directory, publishes
    the actor's update list with one more `knowledge-update-entry/1` line and has the application serve the
    version; the host reads that list. Between actors (after `end`) a version is adopted for the next
    actor's frozen file alone, which `begin` returns.

    The runner also leaves its unbroken covered prefix. The driver lists verified coverage alongside
    the knowledge entry or after it. A restore closes the coverage path for the admission, and a
    successor's update list starts with that invalidation.

    During a run `start` makes the looks on a daemon thread, so a slow or stalled read of `source` never
    holds up the driver's deadline checks, settlement or handoff. `lock` protects the adopted state
    and actor generation. Background list writes happen outside it and are rolled back when stale.
    `begin` and `end` never read `source`. The next look decides again for the successor.

    Source and publication failures are reported on stderr while play continues with the state
    already held. A refused version is never tried again. Coverage is retried on later looks.
    """
    def __init__(self,source: Path | None,package: Path,session: str | None=None, *, delivery: CoverageDelivery | None=None):
        self.delivery = delivery
        self.source=source
        self.session=session
        self.data=package.read_bytes()
        self.current=Knowledge(package)
        self.refused=set()
        self.last_coverage_bytes: bytes | None = None
        self.current_coverage: dict | None = None
        self.actor_coverage: dict | None = None
        self.restored = False
        self.coverage_reports: set[str] = set()
        self.lock=threading.Lock()
        # One look at a time; held across reads of `source`, so only the looking thread ever waits on it.
        self.looking=threading.Lock()
        self.target=None;self.generation=0;self.closed=False
        self.stopping=threading.Event();self.thread=None

    @property
    def number(self) -> int:
        number=version_number(self.current.value['version'])
        return -1 if number is None else number

    def begin(self,target: Path) -> bytes:
        """Attach the running actor and return the adopted version's bytes for its frozen file. `target`
        holds the actor's update list already (empty). Never reads `source`."""
        with self.lock:
            self.actor_coverage = None
            if self.restored:
                try:
                    listing, _, _ = self._prepare_listing(target,[self.current_coverage])
                    self._replace_listing(listing)
                    self.actor_coverage = self.current_coverage
                except OSError as exc:
                    self._report_coverage(exc)
            self.target=target;self.generation+=1
            return self.data

    def end(self) -> None:
        """Detach the actor that has stopped; later versions wait for the next actor."""
        with self.lock:
            self.target=None;self.generation+=1

    def start(self,application,interval: float=.1) -> None:
        """Look every `interval` seconds on a daemon thread until `close`."""
        if self.source is None or self.thread is not None:return
        def looks():
            while not self.stopping.is_set():
                self.poll(application)
                self.stopping.wait(interval)
        self.thread=threading.Thread(target=looks,name='live-knowledge',daemon=True)
        self.thread.start()

    def close(self) -> None:
        """No adoption after this returns; a look stalled on `source` is left to the daemon thread."""
        with self.lock:
            self.closed=True;self.target=None;self.generation+=1
        self.stopping.set()

    def poll(self,application) -> None:
        """One look at the source, for the running actor if one is attached."""
        if self.source is None:return
        with self.looking:
            with self.lock:
                if self.closed:return
                target,generation,held=self.target,self.generation,self.current
            try:names=os.listdir(self.source)
            except OSError:names=()  # no version has been left yet
            numbers={int(match[1]) for name in names if (match:=VERSION_FILE.fullmatch(name))}
            least=version_number(held.value['version'])
            for number in sorted((n for n in numbers if n>(-1 if least is None else least) and n not in self.refused),reverse=True):
                try:
                    self._adopt(number,application,target,generation,held)
                    break
                except Exception as exc:
                    self.refused.add(number)
                    print(f'campaign_player: live knowledge v{number} refused: {type(exc).__name__}: {str(exc)[:300]}',
                          file=sys.stderr,flush=True)
            else:
                self._poll_coverage(target,generation)

    def _coverage_entry(self,data: bytes,number: int) -> dict:
        value = strict_loads(data)
        fields = {'schema', 'session', 'actor', 'actor_id', 'operation_id', 'version', 'restored'}
        if not isinstance(value,dict) or set(value) != fields or value['schema'] != COVERED_PREFIX_SCHEMA:
            raise ControlError(f'Expected a closed {COVERED_PREFIX_SCHEMA} record')
        session = value['session']
        if (not isinstance(session,str) or not HEX_ID.fullmatch(session)
                or self.session is not None and session != self.session):
            raise ControlError('Covered prefix belongs to an invalid or different session')
        if type(value['restored']) is not bool:
            raise ControlError('Covered prefix restore flag must be a boolean')
        if value['restored']:
            if any(value[key] is not None for key in ('actor','actor_id','operation_id','version')):
                raise ControlError('A restored prefix must have a null endpoint and version')
        else:
            actor_id_ordinal(value['actor_id'], error=ControlError)
            if value['actor'] != value['actor_id'] or not isinstance(value['operation_id'], str) or not HEX_ID.fullmatch(value['operation_id']):
                raise ControlError('Covered prefix has an invalid endpoint')
            version = version_number(value['version'])
            if version is None or not 1 <= version <= number:
                raise ControlError('Covered prefix must name an adopted publication')
        return dict(schema=COVERAGE_ENTRY_SCHEMA,session=session,actor_id=value['actor_id'],
                    operation_id=value['operation_id'],version=value['version'],restored=value['restored'])

    def _report_coverage(self,exc: Exception) -> None:
        report = f'{type(exc).__name__}: {str(exc)[:300]}'
        if report not in self.coverage_reports:
            self.coverage_reports.add(report)
            print(f'campaign_player: live coverage refused: {report}',file=sys.stderr,flush=True)

    def _read_coverage(self,target: Path | None,generation: int,number: int) -> tuple[bytes,dict,bool] | None:
        with self.lock:
            if self.closed or self.generation != generation:
                return
            previous, entry = self.last_coverage_bytes, self.current_coverage
            restored, actor_coverage = self.restored, self.actor_coverage
        try:
            if restored:
                data = previous
            else:
                try:
                    data = (self.source/COVERED_PREFIX_FILE).read_bytes()
                except FileNotFoundError:
                    return
            if data != previous:
                entry = self._coverage_entry(data,number)
            elif entry is None or target is None or entry == actor_coverage:
                return

            return data, entry, target is not None and entry != actor_coverage
        except Exception as exc:  # noqa: BLE001 - live coverage is optional and is retried off the driver thread
            self._report_coverage(exc)

    def _adopt_coverage(self,data: bytes,entry: dict,target: Path | None) -> None:
        self.last_coverage_bytes, self.current_coverage = data, entry
        if target is not None:
            self.actor_coverage = entry
        self.restored = entry['restored']

    def _poll_coverage(self,target: Path | None,generation: int) -> None:
        coverage = self._read_coverage(target,generation,self.number)
        if coverage is None:
            return
        data, entry, publish = coverage
        try:
            self._publish_entries([entry],target if publish else None,generation,
                                  lambda: self._adopt_coverage(data,entry,target))
        except Exception as exc:  # noqa: BLE001 - live coverage is optional and is retried off the driver thread
            self._report_coverage(exc)

    def _adopt(self,number: int,application,target: Path | None,generation: int,held: Knowledge) -> None:
        data=(self.source/f'v{number}.json').read_bytes()
        knowledge=Knowledge.from_dict(strict_loads(data),f'live knowledge v{number}')
        value=knowledge.value
        if value['version']!=f'v{number}':raise ControlError('The file names another version')
        repository=held.value['repository_id']
        if repository is not None and value['repository_id']!=repository:
            raise ControlError('The version comes from another knowledge repository')
        entries=[]
        if target is not None:
            (target/'knowledge').mkdir(mode=0o700,exist_ok=True)
            name=f'knowledge/v{number}.json'
            temporary=target/'knowledge'/f'.v{number}.json.tmp'
            with temporary.open('wb') as stream:
                stream.write(data);stream.flush();os.fsync(stream.fileno())
            temporary.chmod(0o600)
            os.replace(temporary,target/name)
            entries.append(dict(schema=UPDATE_ENTRY_SCHEMA,version=value['version'],commit=value['commit'],
                repository_id=value['repository_id'],file=name,sha256=hashlib.sha256(data).hexdigest(),coverage=value['coverage']))

        coverage = self._read_coverage(target,generation,number)
        if coverage is not None and coverage[2]:
            entries.append(coverage[1])

        def adopt() -> None:
            application.set_knowledge(knowledge)
            self.current,self.data=knowledge,data
            if coverage is not None:
                self._adopt_coverage(coverage[0],coverage[1],target)

        self._publish_entries(entries,target,generation,adopt)

    @staticmethod
    def _write_listing(path: Path,data: bytes) -> None:
        try:
            with path.open('wb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            path.chmod(0o600)
        except BaseException:
            path.unlink(missing_ok=True)
            raise

    def _prepare_listing(self,target: Path,entries: list[dict]) -> tuple[tuple[Path,Path],bytes,bool]:
        path = target/UPDATES_FILE
        try:
            prefix, existed = path.read_bytes(), True
        except FileNotFoundError:
            prefix, existed = b'', False
        listing = (target/f'.{UPDATES_FILE}.tmp',path)
        self._write_listing(listing[0],prefix+''.join(canonical(entry)+'\n' for entry in entries).encode('utf-8'))
        return listing,prefix,existed

    @staticmethod
    def _replace_listing(listing: tuple[Path,Path]) -> None:
        try:
            os.replace(*listing)
        except BaseException:
            listing[0].unlink(missing_ok=True)
            raise

    def _publish_entries(self,entries: list[dict],target: Path | None,generation: int,adopt: Callable[[],None]) -> None:
        # The host reads either the old list or the complete new list. Adopt only after the rename,
        # then roll back on this background thread if the actor stopped while the rename was in flight.
        listing = None
        if target is not None:
            listing,prefix,existed = self._prepare_listing(target,entries)
        with self.lock:
            stale = self.closed or self.generation != generation
        if stale:
            # Another actor began, or this one ended, while the version was prepared: the next look decides again.
            if listing is not None:listing[0].unlink(missing_ok=True)
            return
        if listing is not None:
            # Keep the background rename outside `self.lock` so it cannot block actor lifecycle calls.
            self._replace_listing(listing)
            list_ready_wall = time.time()
        with self.lock:
            stale = self.closed or self.generation != generation
            if not stale:
                adopt()
        if not stale and listing is not None and self.delivery is not None:
            self.delivery.list_ready(entries, list_ready_wall)
        if stale and listing is not None:
            # The actor ended (or the driver closed) while `os.replace` was in flight: restore the old actor's
            # list to its prior bytes on this background thread so it never records an unadopted version.
            try:
                if existed:
                    self._write_listing(listing[0],prefix)
                    self._replace_listing(listing)
                else:
                    listing[1].unlink(missing_ok=True)
            except OSError as error:
                listing[0].unlink(missing_ok=True)
                print(f'campaign_player: live knowledge list rollback failed: {type(error).__name__}: {error}',file=sys.stderr)


def configured_estimate(amounts) -> float | None:
    """Keep optional diagnostics from blocking the provider subtotal."""
    total=0.0
    for amount in amounts:
        if amount is None:return None
        total+=amount
    return total if isfinite(total) else None


def clear_cut_demand(path: Path) -> bool:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        return False
    return True


class HostEvents:
    """Reconcile reported charges and unpriced attempts with a complete host settlement."""
    def __init__(self,path: Path, *, delivery: CoverageDelivery | None=None):
        self.stream=path.open('rb');self.buffer=b''
        self.delivery = delivery
        self.actor = None
        self.demand_origin = None
        self.first_published_wall = None
        self.requests=set();self.settled=None;self.handoff=None;self.player_finish=None;self.last_response_wall=None
        self.usage={};self.error=None;self.started=False
        self.open_tools=set()
        self.tool_requests=set()
        self.tool_use_pending=False
        self.tool_trace_valid=True
        self.uncertain_input=False
        self.abort=None
        self.successful_response=False
        self.commits=[]
        self.pre_dispatch_refusals=set()
        self.cut_demand = False
        self.cut_demand_published = False
        self.cut_demand_refresh = 0.
        # A present key with value None has a finished attempt and unknown provider cost.
        self.costs={}

    def in_flight(self) -> bool:
        settling = self.settled is None and (self.handoff is not None or self.player_finish is not None)
        return bool(self.requests - self.costs.keys() or self.open_tools or self.tool_use_pending or settling)

    def sync_cut_demand(self, path: Path, session: str, *, restored: bool) -> None:
        if restored:
            self.cut_demand = False
        if not self.cut_demand:
            if self.cut_demand_published:
                self.cut_demand_published = not clear_cut_demand(path)
            self.cut_demand_refresh = 0.
            self.demand_origin = self.first_published_wall = None
            return
        if self.demand_origin is None:
            return
        now = time.monotonic()
        if now < self.cut_demand_refresh:
            return
        self.cut_demand_refresh = now + 1.
        try:
            if path.parent.is_dir():
                request_id, generation, armed_wall = self.demand_origin
                refreshed_wall = max(time.time(), armed_wall, self.first_published_wall or 0)
                first = self.first_published_wall
                if first is None:
                    try:
                        previous = read_json(path, maximum=2048)
                        recorded = previous.get('first_published_wall') if isinstance(previous, dict) else None
                        if (wall_seconds(recorded) and armed_wall <= recorded <= refreshed_wall
                                and all(previous.get(key) == value for key, value in (
                                    ('session', session), ('actor', self.actor), ('demand_generation', generation)))):
                            first = recorded
                    except (OSError, ValueError, RecursionError):
                        pass
                if first is None:
                    first = refreshed_wall
                atomic_sidecar(path, dict(session=session, actor=self.actor, demand_generation=generation,
                                         request_id=request_id, armed_wall=armed_wall, refreshed_wall=refreshed_wall,
                                         first_published_wall=first), replace=True)
                self.first_published_wall = first
                self.cut_demand_published = True
                self.cut_demand_refresh = now + CUT_DEMAND_TTL_SECONDS / 4
        except OSError:
            pass

    def counted_usd(self) -> Decimal:
        total = Decimal(0)
        for amount in self.costs.values():
            if amount is not None:
                total = EXACT.add(total, amount)
        return total

    def _count(self, value: dict) -> None:
        identity = value.get('request_id')
        if (identity not in self.requests or identity in self.costs or value.get('purpose') != 'player'
                or 'request_role' in value or 'reported_cost_usd' not in value):
            raise ControlError('Host cost record lacks its matching request or purpose')
        reported = value['reported_cost_usd']
        if verified_pre_dispatch_refusal(value):
            self.pre_dispatch_refusals.add(identity)
        elif value.get('cost_source') == 'pre-dispatch-refusal' or value.get('upstream_dispatched') is False:
            reported = None
        self.costs[identity] = parse_usd(reported, error=ControlError) if reported is not None else None

    def spend(self, complete: bool) -> dict:
        unreported = len(self.requests) - sum(amount is not None for amount in self.costs.values())
        return dict(reported_usd=format_usd(self.counted_usd()),
                    unreported_attempts=unreported, spend_complete=complete and unreported == 0)

    def _host_agrees(self) -> bool:
        return parse_usd(self.settled.get('spent_usd'), error=ControlError) == self.counted_usd()

    def read(self) -> bool:
        if self.error is not None:
            raise ControlError(self.error)
        try:
            return self._read()
        except Exception as exc:
            # Cleanup may call finish() after the initial read failed. Consumed
            # bytes cannot make that invalid trace valid on the second read.
            self.error='Host trace failed validation: '+type(exc).__name__
            raise

    def _read(self) -> bool:
        chunk=self.stream.read(1048576)
        if not chunk:return False
        self.buffer+=chunk
        lines=self.buffer.split(b'\n');self.buffer=lines.pop()
        # The bound is per line: each complete line, and the line still arriving.
        if any(len(line)>EVENT_LINE_LIMIT for line in (*lines,self.buffer)):
            raise ControlError('Host event line exceeds original telemetry bound')
        for line in lines:
            if not line:continue
            value=json.loads(line)
            kind=value.get('type')
            if self.settled is not None:raise ControlError('Host event follows settlement')
            if kind in ('handoff','player-finish','settled'):
                # These records are copied into the receipt. Reject data the writer cannot retain.
                canonical(value).encode('utf-8')
            if not self.started and kind != 'host-start' and not (kind == 'settled' and value.get('ok') is False):
                raise ControlError('Host event lacks current origin')
            if kind=='host-start':
                if (self.started or type(value.get('telemetry_version')) is not int or value['telemetry_version']!=PLAYER_HOST_TELEMETRY
                        or value.get('schema')!=HOST_SCHEMA or 'reflection' in value):raise ControlError('Unsupported/repeated current host trace')
                self.started=True
                self.actor = value.get('actor_id')
            elif kind == 'knowledge-coverage' and self.delivery is not None and value.get('actor_id') == self.actor:
                self.delivery.host_event(value)
            elif kind in ('tool-start','tool-result'):
                key=tuple(value.get(field) for field in ('request_id','tool_call_id','tool'))
                if (not all(isinstance(part,str) and part for part in key) or key[0] not in self.requests
                        or (key in self.open_tools) != (kind == 'tool-result')):
                    self.tool_trace_valid=False
                elif kind == 'tool-start':
                    self.tool_use_pending=False
                    self.open_tools.add(key)
                    self.tool_requests.add(key[0])
                else:
                    self.open_tools.remove(key)
            elif kind=='tool-refused' and value.get('reason')=='uncertain-input':
                self.uncertain_input=True
            elif kind=='abort':
                self.abort=value
            elif kind=='context-cut' and value.get('outcome') in ('held-back', 'cut'):
                armed = value['outcome'] == 'held-back'
                if armed and not self.cut_demand:
                    request = value.get('request_id')
                    if isinstance(request, str) and re.fullmatch(r'request-[1-9][0-9]{0,8}', request):
                        try:
                            ordinal = actor_id_ordinal(self.actor, error=ControlError)
                            wall = datetime.fromisoformat(value['wall_time']).timestamp()
                            # Actor and request ordinals are frozen in the trace, so replaying a held edge
                            # reconstructs its generation without a durable counter file.
                            generation = (ordinal - 1) * 10**9 + int(request[8:])
                            self.demand_origin = request, generation, wall
                        except (KeyError, TypeError, ValueError, OverflowError, OSError):
                            self.demand_origin = None
                        self.first_published_wall = None
                        self.cut_demand_refresh = 0.
                self.cut_demand = armed
            elif kind=='working-state-commit':
                self.commits.append(value)
            elif kind=='request-start':
                identity=value.get('request_id')
                purpose=value.get('purpose')
                if (identity != f'request-{len(self.requests)+1}' or purpose != 'player'
                        or 'request_role' in value):
                    raise ControlError('Host request lacks current origin or purpose')
                self.tool_use_pending=False
                self.requests.add(identity)
            elif kind=='response-complete':
                self._count(value)
                self.tool_use_pending=value.get('stop_reason') == 'toolUse'
                self.successful_response |= value.get('stop_reason') in ('stop', 'toolUse', 'length')
                try:self.last_response_wall=datetime.fromisoformat(value['wall_time']).timestamp()
                except (KeyError,ValueError,TypeError):pass
                if value.get('usage_available') is True:
                    usage=value.get('usage')
                    rates=usage.get('cost',{}) if isinstance(usage,dict) else None
                    total=rates.get('total',0) if isinstance(rates,dict) else None
                    try:estimate=float(total) if type(total) in (int,float) else None
                    except OverflowError:estimate=None
                    if estimate is None or not isfinite(estimate) or estimate<0:
                        raise ControlError('Malformed host usage record')
                    self.usage[value['request_id']]=estimate
            elif kind=='handoff':
                if self.handoff is not None or self.player_finish is not None:raise ControlError('Conflicting host terminal signal')
                self.tool_use_pending=False
                self.handoff=value
            elif kind=='player-finish':
                if self.player_finish is not None or self.handoff is not None:raise ControlError('Conflicting host terminal signal')
                self.tool_use_pending=False
                self.player_finish=value
            elif kind=='settled':
                self.tool_use_pending=False
                self.cut_demand = False
                self.settled=value
        return True

    def settlement_complete(self) -> bool:
        counts=dict(requests=len(self.requests),player_requests=len(self.requests))
        return (not self.buffer and self.settled is not None and self.requests==self.costs.keys()
               and (self.started or self.settled.get('ok') is False)
               and all(type(self.settled.get(name)) is int and self.settled[name]==count for name,count in counts.items())
               and self._host_agrees())

    def finish(self) -> dict:
        while self.read():pass
        spend = self.spend(self.settlement_complete())
        return dict(accounting_complete=spend['spend_complete'],settled=self.settled,
                    handoff=self.handoff,player_finish=self.player_finish,**self.observations(),**spend)

    def observations(self) -> dict:
        # These are lower bounds when the trace cannot be reconciled to settlement.
        return dict(observed_attempts=len(self.requests),
            configured_estimate_usd=configured_estimate(self.usage.values()),
            usage_available_attempts=len(self.usage),missing_usage_attempts=len(self.requests - self.usage.keys() - self.pre_dispatch_refusals))

    def close(self):self.stream.close()


def _handoff_context(application,actor,event) -> dict:
    session, actor_id = application.runtime.session, actor['actor_id']
    if event.get('actor_id') != actor_id or event.get('session') != session:
        raise ControlError('Host handoff names a different actor/session')
    handoff_id, context_id, digest = (event.get(key) for key in ('handoff_id', 'context_id', 'context_sha256'))
    if not all(isinstance(value, str) and HEX_ID.fullmatch(value) for value in (handoff_id, context_id)):
        raise ControlError('Invalid host handoff identities')
    result=application.runtime.store.operation(handoff_id,actor_id)
    issuance=result.get('handoff')
    origin=dict(operation_id=handoff_id, actor_id=actor_id, session=session)
    if (result.get('kind')!='handoff' or result.get('status')!='sealed' or not isinstance(issuance,dict)
            or any(result.get(key) != value or issuance.get(key) != value for key, value in origin.items())
            or issuance.get('schema')!='player-handoff/1' or issuance.get('grants_authority') is not False
            or issuance.get('context_id')!=context_id or issuance.get('context_sha256')!=digest):
        raise ControlError('Host hint does not match canonical handoff issuance')
    path=application.context_directory/(context_id+'.json')
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=digest:
        raise ControlError('Frozen handoff context changed')
    context = strict_loads(data)
    if (not isinstance(context, dict) or context.get('schema') != 'player-handoff-context/2'
            or context.get('context_id') != context_id or context.get('session') != session
            or context.get('actor_id') != actor_id or not isinstance(context.get('summary'), str)):
        raise ControlError('Invalid frozen handoff context')
    return context


def _send_control(child,target,session,actor_id,request):
    command=dict(schema='player-control/1',id=request['finish_up_id'],session=session,actor_id=actor_id,type='orderly_stop')
    # Retain intent before publication. Failure/unknown write is not a new request.
    write_new(target/'control.json',command)
    data=(canonical(command)+'\n').encode('utf-8')
    if len(data)>4096:raise ControlError('Bounded player control command exceeded')
    child.stdin.write(data);child.stdin.flush()


def finish_interruption(channel, *, accepted_finish: bool=True, native_exit_zero: Callable[[], bool] | None=None):
    """Classify the first fence. Only accepted cleanup can excuse a stop origin."""
    if not channel.stopped.is_set():return None
    origin=channel.stop_origin()
    if accepted_finish:
        if getattr(channel, 'stopped_by_native_eof', False) and native_exit_zero is not None and native_exit_zero():return None
    return dict(reason='Input permanently fenced outside accepted host cleanup',stop=origin)


def _final_board(target: Path, event: dict) -> tuple[bytes, dict]:
    data, board = read_board(target / 'working-state-final.json')
    if hashlib.sha256(serialize_working_state(board)).hexdigest() != event.get('working_state_sha256'):
        raise ControlError('Final working state differs from the host terminal digest')
    return data, board


RECOVERABLE_REASONS = {'provider-error','request-timeout','incomplete-provider-stream'}


def _pre_dispatch(events: HostEvents, record: dict) -> bool:
    settled = record['settled']
    abort = events.abort
    progress = abort.get('response_progress') if abort is not None else None
    terminal_request = f'request-{len(events.requests)}' if events.requests else None
    reason = settled.get('reason')
    recoverable = (reason in RECOVERABLE_REASONS
                   or reason == 'upstream-stall' and terminal_request in events.pre_dispatch_refusals)
    return (settled.get('ok') is False and recoverable
            and events.settlement_complete() and events.started and events.tool_trace_valid
            and not events.open_tools and not events.uncertain_input
            and terminal_request not in events.tool_requests
            and record['player_finish'] is None and record['handoff'] is None
            and (abort is None or (abort.get('reason') == settled['reason'] and isinstance(progress,dict)
                 and type(progress.get('tool_argument_bytes')) is int and progress['tool_argument_bytes'] == 0)))


def _notes_for_actor(lineage: Lineage, profile: dict, *, standalone=False) -> tuple[bytes | None, str | None]:
    """Adopt the newest verified revision for this active claim, or its parent's notes."""
    head, _ = lineage.read()
    binding = profile['lineage']
    claim = head['claim']
    if standalone and claim is None:
        return None, None
    if (claim is None or claim['state'] != 'active' or claim['session'] != profile['session']
            or claim['claim_id'] != binding['claim_id']
            or head['checkpoint_sha256'] != binding['parent_checkpoint_sha256']):
        raise ControlError('Operational Notes require the matching active lineage claim')
    pointer = lineage.read_notes_head()
    if pointer and (pointer['session_id'], pointer['claim_id']) == (claim['session'], claim['claim_id']):
        if pointer['parent_checkpoint_sha256'] != head['checkpoint_sha256']:
            raise ControlError('Operational Notes pointer names a different checkpoint')
        digest = pointer['notes_sha256']
    else:
        digest = head['checkpoint']['notes_tip'] if head['checkpoint'] else None
    if digest is None:
        return None, None
    path = lineage.path / 'operational-notes' / f'{digest}.json'
    if path.is_symlink() or path.parent.is_symlink():
        raise ControlError('Operational Notes revision must be a regular lineage file')
    with path.open('rb') as stream:
        raw = stream.read(MAX_PERSISTED_BYTES + 1)
    if len(raw) > MAX_PERSISTED_BYTES or hashlib.sha256(raw).hexdigest() != digest:
        raise ControlError('Operational Notes revision differs from its digest')
    labels = profile['labels']
    validate_operational_notes(strict_loads(raw), lineage_key=lineage.key, world=labels['world'], lineage=labels['lineage'])
    return raw, digest


def _parent_board_tip(lineage, profile, board_bytes, *, standalone=False):
    """Bind the opening Board to the checkpoint selected for this admission."""
    head, _ = lineage.read()
    binding = profile['lineage']
    claim = head['claim']
    if (head['checkpoint_sha256'] != binding['parent_checkpoint_sha256']
            or (claim is not None if standalone else
                claim is None or (claim['state'], claim['session'], claim['claim_id'])
                != ('active', profile['session'], binding['claim_id']))):
        raise ControlError('Opening Board requires the selected lineage checkpoint and launch authority')
    checkpoint = head['checkpoint']
    tip = checkpoint['board_tip'] if checkpoint else None
    state = strict_loads(board_bytes)
    if tip is None:
        if state['revision'] != 0:
            raise ControlError('Opening Board revision requires a parent tip')
    elif (tip['ordinal'] != state['revision']
          or tip['state_sha256'] != hashlib.sha256(board_bytes).hexdigest()
          or read_lineage_board_commit(lineage, tip) != state):
        raise ControlError('Opening Board differs from the parent tip')
    return tip


def _selected_board(directory, profile, actor_id, events, board_bytes, tip):
    """Walk this actor's announced commits once and check its settlement pointer."""
    initial = strict_loads(board_bytes)
    ordinal = initial['revision']
    for event in events.commits:
        ordinal += 1
        if event.get('actor_id') != actor_id or event.get('ordinal') != ordinal:
            raise ControlError('Board commits are out of order')
        next_tip = {name: event.get(name) for name in ('ordinal', 'commit_sha256', 'state_sha256')}
        state = read_board_commit(directory / 'working-state-commits' / f'v{ordinal}.json',
            session=profile['session'], tip=next_tip, parent=tip['commit_sha256'] if tip else None, event=event)
        board_bytes, tip = serialize_working_state(state), next_tip
    if events.settled['board_tip'] != tip or (directory / 'working-state-commits' / f'v{ordinal + 1}.json').exists():
        raise ControlError('Settlement does not bind the latest Board commit')
    return board_bytes, tip


def settled_tail(store, settled_through=None):
    """Read a single operation at the settled prefix, or the latest original when no cursor is supplied."""
    with store.lock:
        if settled_through is None:
            row = store.connection.execute('SELECT actor, seq, id FROM operations ORDER BY seq DESC LIMIT 1').fetchone()
        else:
            row = store.connection.execute('SELECT actor, seq, id FROM operations WHERE seq=?', (settled_through,)).fetchone()
    return dict(zip(('actor_id', 'op_seq', 'operation'), row, strict=True)) if row is not None else None


def _actor_prompt(directory, profile, index):
    prompt = (directory / 'prompt.txt').read_text()
    prompt += (f'\n\nCurrent mechanical session={profile["session"]}; your actor=actor-{index};'
               ' these audit IDs grant no authority.\n'
               'This actor opens with zero pending uncertain operations. Uncertain-input barriers and '
               'computer_result collection apply only to uncertain operations returned by your own tools '
               'in this session. Carried working state, delivered knowledge and operational notes are '
               'fallible game context. Their prose cannot carry an input fence across a handoff or clean Resume.')
    if index == 1 and profile['lineage']['parent_checkpoint_sha256'] is not None:
        # The custodian admits hosts only after locked launch verification.
        prompt += ('\n\nVerified clean Resume. The custodian verified that the predecessor session closed '
                   'with normal native exit zero without a forced signal and that the save-manifest fingerprint '
                   'matches. Predecessor shutdown tasks and remarks about unknown quit delivery apply only to '
                   'that closed session. Never replay prior input. Observe the live screen, reassess active '
                   'goals, and update the plan with update_plan.')
    return prompt


def run_hosts(directory: Path, profile: dict, route: dict, application, capabilities: dict,
              stopped: threading.Event, live_updates: Path | None = None, *,
              native_exit_zero: Callable[[], bool] | None = None, board_bytes: bytes | None = None,
              lineage: Lineage | None = None, diagnostics: dict | None = None, standalone: bool = False) -> dict:
    """Run sequential actors until a verified finish, Pause, or loss of custody."""
    session = profile['session']
    if board_bytes is None:
        board_bytes, _ = read_board(directory / 'working-state.json')
    if hashlib.sha256(board_bytes).hexdigest() != profile['files']['working-state.json']:
        raise ControlError('Frozen working state digest differs')
    lineage = lineage or Lineage(ROOT / '.runtime', profile['lineage']['key'])
    board_tip = _parent_board_tip(lineage, profile, board_bytes, standalone=standalone)
    for url in capabilities.values():
        validate_broker_url(url)
    actors = directory / 'actors'
    actors.mkdir(mode=0o700)
    runtime = application.runtime
    runner_dir = directory / RUNNER_DIRECTORY
    delivery = CoverageDelivery(runner_dir / COVERAGE_DELIVERY_FILE, session)
    live = LiveKnowledge(live_updates, directory / 'delivered-knowledge.json', session=session, delivery=delivery)
    demand_hint = runner_dir / CUT_DEMAND_FILE
    live.start(application)
    outcome, last_actor = 'incomplete', None
    actor_count = observed_attempts = unreported_attempts = consecutive_failures = 0
    last_failure = deque()
    total = Decimal(0)
    quiescent = spend_complete = True
    index_digest = hashlib.sha256()
    requested = None
    finish_deadline = None
    started = time.monotonic()

    def poll_finish():
        nonlocal requested, finish_deadline
        if requested is None:
            requested = read_finish_up_request(directory, session)
            if requested is not None:
                grace = profile['finish_up']['grace_seconds']
                deadline = requested['observed_at'] + grace
                if requested['hard_deadline'] is not None:
                    deadline = min(deadline, requested['hard_deadline'])
                finish_deadline = time.monotonic() + max(0, deadline - time.time())
        return requested

    try:
        with (directory / 'actors.jsonl').open('xb') as index_stream:
            os.fchmod(index_stream.fileno(), 0o600)
            for index in count(1):
                if stopped.is_set() or not runtime.lease_healthy():
                    outcome = 'interrupted'
                    break
                poll_finish()
                if finish_deadline is not None and time.monotonic() >= finish_deadline:
                    break
                actor_id = f'actor-{index}'
                target = actors / actor_id
                target.mkdir(mode=0o700)
                child = events = None
                settled = False
                record = dict(index=index, actor_id=actor_id)
                try:
                    actor = runtime.add_actor()
                    if actor['actor_id'] != actor_id:
                        raise ControlError('Computer issued a different actor ordinal')
                    actor_file = target / 'actor.json'
                    write_new(actor_file, dict(schema='player-adapter/2', base_url=f"http://127.0.0.1:{profile['port']}",
                                               session=session, **actor))
                    actor_route = dict(route, broker_url=capabilities['player'])
                    write_new(target / 'route.json', actor_route)
                    write_new(target / 'mcp.json', configuration(str(actor_file)))
                    write_new(target / 'context.txt', (directory / 'context.txt').read_text(), text=True)
                    write_new(target / 'prompt.txt', _actor_prompt(directory, profile, index), text=True)
                    write_new(target / 'player-final.txt', '', text=True)
                    if live_updates is not None:
                        write_new(target / UPDATES_FILE, '', text=True)
                    atomically_frozen = {
                        'delivered-knowledge.json': live.begin(target), 'working-state.json': board_bytes,
                    }
                    if board_tip is not None:
                        local_commit = directory / 'working-state-commits' / f'v{board_tip["ordinal"]}.json'
                        if not (local_commit.exists() or local_commit.is_symlink()):
                            atomically_frozen['board-tip.json'] = board_tip
                    notes, notes_sha = _notes_for_actor(lineage, profile, standalone=standalone)
                    if notes is not None:
                        atomically_frozen['operational-notes.json'] = notes
                    for name, data in atomically_frozen.items():
                        atomic_sidecar(target / name, data, durable=True)
                    frozen = target / 'frozen.json'
                    inputs = ('actor.json', 'route.json', 'mcp.json', 'context.txt', 'prompt.txt', *atomically_frozen)
                    atomic_sidecar(frozen, dict(schema=PLAYER_HOST_INPUTS, session=session, actor_id=actor_id,
                        operational_notes_sha256=notes_sha, knowledge_updates=UPDATES_FILE if live_updates else None,
                        files={name: file_sha256(target / name) for name in inputs}), durable=True)

                    poll_finish()
                    control_id = requested['finish_up_id'] if requested else 'none'
                    arguments = [*profile['host']['argv'], 'run', '--config', str(target / 'route.json'),
                        '--mcp-config', str(target / 'mcp.json'), '--context', str(target / 'context.txt'),
                        '--prompt', str(target / 'prompt.txt'), '--delivered-knowledge', str(target / 'delivered-knowledge.json'),
                        '--working-state', str(target / 'working-state.json'), '--working-state-out',
                        str(target / 'working-state-final.json'), '--inputs-manifest', str(frozen),
                        '--session', session, '--actor-id', actor_id, '--model', route['model']['id'],
                        '--pending-control-id', control_id, '--effort', profile['effort'], '-o', str(target / 'player-final.txt'),
                        *(['--parent-board-tip', str(target / 'board-tip.json')] if 'board-tip.json' in atomically_frozen else []),
                        *(['--operational-notes', str(target / 'operational-notes.json')] if notes is not None else []),
                        *(['--knowledge-updates', str(target / UPDATES_FILE)] if live_updates is not None else [])]
                    env = dict(PATH=os.environ.get('PATH', '/usr/bin:/bin'), LANG='en_US.UTF-8')
                    with (target / 'host.jsonl').open('x') as output, (target / 'host-stderr.log').open('x') as errors:
                        if stopped.is_set() or not runtime.lease_healthy():
                            raise ControlError('Custody stopped before host launch')
                        child = subprocess.Popen(arguments, cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=output,
                                                 stderr=errors, start_new_session=True)
                        write_new(target / 'host-process.json', dict(pid=child.pid, pgid=child.pid, argv=arguments))
                        events = HostEvents(target / 'host.jsonl', delivery=delivery)
                        control_sent = False
                        final_report_deadline = None
                        while child.poll() is None:
                            events.read()
                            events.sync_cut_demand(demand_hint, session, restored=live.restored)
                            now = time.monotonic()
                            application.host = dict(index=index, model=route['model']['id'], provider=route['model']['provider'],
                                observed_attempts=observed_attempts + len(events.requests),
                                host_seconds_remaining=None if finish_deadline is None else max(0., finish_deadline - now),
                                latest_response_wall=events.last_response_wall)
                            if stopped.is_set():
                                outcome = 'interrupted'
                                break
                            if poll_finish() and not control_sent:
                                _send_control(child, target, session, actor_id, requested)
                                control_sent = True
                            if finish_deadline is not None and now >= finish_deadline:
                                runtime.stop('Finish-up grace expired')
                                break
                            if runtime.process.poll() is not None or runtime.channel.stopped.is_set():
                                if final_report_deadline is None:
                                    request_timeout = float(route['request_timeout_seconds'])
                                    final_report_deadline = now + POST_FENCE_TURNS * request_timeout
                                    final_report_hard_deadline = final_report_deadline + request_timeout + 10.0
                                if (now >= final_report_hard_deadline
                                        or (now >= final_report_deadline and not events.in_flight())):
                                    break
                            stopped.wait(.1)
                    clear_cut_demand(demand_hint)
                    cleanup = record['cleanup'] = close_group(child)
                    record.update(events.finish())
                    if stopped.is_set():
                        outcome = 'interrupted'
                        break
                    if not (events.settlement_complete() and cleanup['process_absent'] and
                            cleanup['group_absent'] and not cleanup['signals']):
                        raise ControlError('Host settlement or exact group quiescence is unresolved')
                    board_bytes, board_tip = _selected_board(directory, profile, actor_id, events, board_bytes, board_tip)
                    end = record['settled']
                    disposition = end['reason']
                    if child.returncode != 0 or end['ok'] is not True:
                        if events.successful_response:
                            consecutive_failures = 0
                        if not _pre_dispatch(events, record) or finish_up_requested(directory, session):
                            break
                        now = time.monotonic()
                        while last_failure and last_failure[0] <= now - 3600:
                            last_failure.popleft()
                        last_failure.append(now)
                        consecutive_failures += 1
                        policy = profile['recovery']
                        if (consecutive_failures > policy['consecutive_failures']
                                or len(last_failure) >= policy['failures_per_hour']):
                            break
                        with runtime.serial:
                            if not runtime.store.deliveries_settled() or not runtime.retire_actor(actor_id).get('retired'):
                                runtime.stop('Recovery could not verify idle custody')
                                break
                        backoff_end = now + policy['backoff_seconds']
                        while not stopped.is_set() and time.monotonic() < backoff_end and not poll_finish():
                            stopped.wait(min(.1, max(0, backoff_end - time.monotonic())))
                        record['recovery'] = dict(reason=disposition, successor_index=index + 1)
                        settled = True
                    elif disposition == 'handoff':
                        event = record['handoff']
                        context = _handoff_context(application, actor, event)
                        _, final = _final_board(target, event)
                        if serialize_working_state(final) != board_bytes or final['situation'] != context['summary']:
                            raise ControlError('Handoff Board differs from its authoritative commit')
                        runtime.confirm_quiescent(actor_id, event['handoff_id'], host_quiescent=True)
                        consecutive_failures = 0
                        settled = True
                    elif disposition in ('task_complete', 'cannot_continue', 'external_stop_complete'):
                        event = record['player_finish']
                        if not isinstance(event, dict) or event.get('disposition') != disposition:
                            raise ControlError('Missing verified player finish signal')
                        if disposition == 'external_stop_complete':
                            if (not poll_finish() or event.get('control_id') != requested['finish_up_id']
                                    or end['control_id'] != requested['finish_up_id']):
                                raise ControlError('Player finish differs from the finish-up request')
                        elif event.get('control_id') is not None or end.get('control_id') is not None:
                            raise ControlError('Player finish names unrelated control')
                        _, final = _final_board(target, event)
                        if serialize_working_state(final) != board_bytes:
                            raise ControlError('Final Board differs from its authoritative commit')
                        interruption = finish_interruption(runtime.channel, native_exit_zero=native_exit_zero)
                        if interruption is not None or stopped.is_set():
                            outcome = 'interrupted'
                            break
                        outcome = 'orderly_stop' if requested else 'completed'
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    runtime.stop('Actor orchestration failed')
                    record['orchestration_error'] = f'{type(exc).__name__}: {str(exc)[:500]}'
                finally:
                    clear_cut_demand(demand_hint)
                    live.end()
                    if 'cleanup' not in record:
                        record['cleanup'] = close_group(child) if child else dict(process_absent=True, group_absent=True)
                    if child is not None and child.stdin is not None:
                        try:
                            child.stdin.close()
                        except OSError:
                            pass
                    if events is not None:
                        try:
                            record.update(events.finish())
                        except (OSError, ValueError, TypeError) as exc:
                            record.update(events.spend(False), **events.observations(), trace_error=type(exc).__name__)
                        finally:
                            events.close()
                        total = EXACT.add(total, parse_usd(record['reported_usd']))
                        observed_attempts += record['observed_attempts']
                        unreported_attempts += record['unreported_attempts']
                        spend_complete &= record['spend_complete']
                    elif child is not None:
                        spend_complete = False
                    cleanup = record['cleanup']
                    quiescent &= cleanup['process_absent'] and cleanup['group_absent']
                    evidence = target / 'driver-receipt.json'
                    atomic_sidecar(evidence, record, durable=True)
                    last_actor = dict(actor_id=actor_id, ref=f'actors/{actor_id}/{evidence.name}', sha256=file_sha256(evidence))
                    line = (canonical(last_actor) + '\n').encode()
                    index_stream.write(line)
                    index_stream.flush()
                    os.fsync(index_stream.fileno())
                    index_digest.update(line)
                    actor_count += 1
                if not settled or not quiescent:
                    break
        sync_directory(directory)
    finally:
        live.close()
    if diagnostics is not None:
        diagnostics.update(deciding_hosts_quiescent=quiescent,
            spend=dict(reported_usd=format_usd(total), observed_attempts=observed_attempts,
                       unreported_attempts=unreported_attempts, complete=spend_complete),
            elapsed_seconds=time.monotonic() - started)
    return dict(schema=DRIVER_SCHEMA, session=session, outcome='interrupted' if stopped.is_set() else outcome,
                finish_up=poll_finish(), actor_count=actor_count, last_actor=last_actor,
                actor_index_sha256=index_digest.hexdigest(), board_tip=board_tip,
                operation_tail=settled_tail(runtime.store), settled_through=runtime.store.settled_through(),
                terminal_unacknowledged_input=None)
