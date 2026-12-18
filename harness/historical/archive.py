"""Index and version tuples for read-only inspection of sealed runs."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from harness.evaluation.core.records import EvaluationError
from harness.evaluation.core.sources import read_json_file

#: Admitted historical telemetry versions where `briefing` and `reminder` `knowledge-delivery` events predated `outcome`.
HISTORICAL_DELIVERY_TELEMETRY = frozenset((5, 8, 9, 11))
BOARD_ARCHIVE_MANIFEST_SCHEMA = 'campaign-run/15'
BOARD_MANIFEST_SCHEMAS = (BOARD_ARCHIVE_MANIFEST_SCHEMA,)
AGENDA_MANIFEST_SCHEMA = 'campaign-run/14'
#: These package versions use player-journal/1 and player-handoff-context/2.
JOURNAL_MANIFEST_SCHEMAS = (*BOARD_MANIFEST_SCHEMAS, AGENDA_MANIFEST_SCHEMA, 'campaign-run/13', 'campaign-run/12', 'campaign-run/10')
#: The first archived manifest whose run ending is the `campaign-watch-terminal/5` that binds a `campaign-receipt/11`
#: (and through its `driver_ref` a `player-driver/11`), and whose plan is a `player-working-state/2`.
BOUND_TERMINAL_MANIFEST_SCHEMA = 'campaign-run/18'
ATTEMPT_FOUR_MANIFEST_SCHEMA = 'campaign-run/19'
BOUND_TERMINAL_SCHEMA = 'campaign-watch-terminal/5'

#: The closed archive index (S-MIGRATION, Historical-data readers): the sealed sessions the evaluator reads, keyed by
#: session ID, each with the record versions its files carry and, for the `campaign-run/4` sessions, the operator
#: labels their manifests predate. Register a historical reader when there is a technical need to inspect its data.
#:
#: An entry's presence does not by itself make an old version readable. The reader accepts an old version of a
#: record only where the index lists that exact version for that session.
ARCHIVE_INDEX = Path(__file__).resolve().parents[2] / 'data' / 'evaluation' / 'archive-sessions.json'
ARCHIVE_INDEX_SCHEMA = 'archive-sessions/1'
#: What `versions` names in an index entry: the manifest, the receipt, the receipt's driver record, the host traces
#: with their telemetry version, and the run-ending record (`watch-terminal.json`). Combinations that share all of
#: these (the `player-host/19` sessions) also name their plan version as `working_state`.
ARCHIVE_VERSION_KEYS = ('manifest', 'receipt', 'driver', 'host', 'host_telemetry', 'run_ending')


@dataclass(frozen=True)
class ArchiveCombination:
    """One accepted set of record versions. `fields` names, for each record whose version here is not the current
    one, the fields read from it; `labels` says whether its entries carry the operator labels; `working_state` names
    the plan version its sealed working-state snapshots and commits carry, where a historical reader reads them."""

    versions: dict
    fields: dict[str, tuple[str, ...]]
    labels: bool = False
    inputs: tuple[str, str, str] | None = None
    working_state: str | None = None


#: An old manifest is returned whole, as a current one is; its fields are the ones `read_run`, `facts.run_facts`
#: and the viewer take from a manifest. Before the dollar limit, the manifest's `accounting` recorded the
#: worst-case reservation that `facts.run_facts` uses to derive the spend allowance.
_MANIFEST_4 = ('schema', 'session', 'player_store', 'source_commit', 'effort', 'files', 'accounting', 'limits',
               'ending_reserve', 'wall_seconds', 'host_seconds', 'max_hosts', 'max_http_attempts')
_MANIFEST_5 = (*_MANIFEST_4, 'labels')
_MANIFEST_10 = (*(key for key in _MANIFEST_5 if key not in ('accounting', 'max_http_attempts')),
                'spend_limit_usd', 'total_host_seconds', 'private_files')
_MANIFEST_12 = (*_MANIFEST_10, 'live_knowledge_updates')
#: `read_end_facts` takes `outcome`, `normal_native_exit_zero` and `driver`; host-summary takes the rest.
_RECEIPT_3 = ('session', 'source_commit', 'outcome', 'normal_save_claimed_by_harness', 'native_absence_verified',
              'normal_native_exit_zero', 'deciding_hosts_quiescent', 'input_authority_revoked', 'driver')
#: `read_end_facts` takes `actors` (each one's `settled` and `player_finish`) and `ending_request`; host-summary
#: takes the rest.
_DRIVER_3 = ('schema', 'outcome', 'attempts_charged', 'host_seconds_used', 'configured_estimate_usd',
             'missing_usage_attempts', 'actors', 'ending_request')
_DRIVER_4 = (*_DRIVER_3, 'reported_usd', 'unpriced_requests', 'unpriced_request_usd', 'spent_usd', 'spend_complete')
_DRIVER_5 = (*_DRIVER_4, 'unpriced_recall_requests', 'unpriced_recall_request_usd')
_RECEIPT_7 = (*_RECEIPT_3, 'cleanup', 'accounting', 'started_wall', 'ended_wall', 'elapsed_seconds')
_DRIVER_7 = (*_DRIVER_5, 'observed_attempts', 'observed_recall_attempts',
             'reflection_requests_used', 'reflection_reported_usd', 'reflection_unpriced_requests')
_COST_ARCHIVE_FIELDS = dict(receipt=_RECEIPT_7, driver=_DRIVER_7)
#: An old host trace is returned whole, event by event, as a current one is. These are the `host-start` fields
#: the reader checks (`schema`, `telemetry_version`, `session`) and the ones the reader and `facts.run_facts` take.
#: Nothing else differs for a reader: the dollar-limit fields a current trace adds are read by no evaluator code.
_HOST_3 = ('schema', 'telemetry_version', 'session', 'actor_id', 'model', 'provider', 'effort', 'provider_routing')
#: The manifest fields `read_run` and `facts.run_facts` take from a `campaign-run/18` manifest.
_MANIFEST_18 = ('schema', 'session', 'player_store', 'source_commit', 'effort', 'files', 'labels', 'context', 'lineage',
                'authorization', 'experiment_overlay', 'finish_up', 'operation_bounds', 'recovery', 'storage')
_SHARED = dict(receipt=_RECEIPT_3, driver=_DRIVER_3, host=_HOST_3)
#: Every accepted historical combination, bound to exact sealed session IDs. An index entry with any other is an error
#: at load. `read_end_facts` applies the receipt, driver and run-ending fields and takes nothing else from an old
#: record.
ARCHIVE_COMBINATIONS = (
    # The 30 development-loop sessions. Their manifests predate the operator labels, which the index holds, and
    # their terminals predate Pause reasons.
    ArchiveCombination(
        dict(manifest='campaign-run/4', receipt='campaign-receipt/3', driver='player-driver/3', host='player-host/3',
             host_telemetry=3, run_ending='campaign-watch-terminal/2'),
        dict(_SHARED, manifest=_MANIFEST_4, run_ending=('reason',)),
        labels=True),
    # The 22 sessions whose terminal is one version old. `session` is checked against the manifest's.
    ArchiveCombination(
        dict(manifest='campaign-run/5', receipt='campaign-receipt/3', driver='player-driver/3', host='player-host/3',
             host_telemetry=3, run_ending='campaign-watch-terminal/3'),
        dict(_SHARED, manifest=_MANIFEST_5, run_ending=('session', 'reason', 'pause_reason'))),
    # The two sessions of the supervised launch check: only their run-ending record is current.
    ArchiveCombination(
        dict(manifest='campaign-run/5', receipt='campaign-receipt/3', driver='player-driver/3', host='player-host/3',
             host_telemetry=3, run_ending='campaign-watch-terminal/4'),
        dict(_SHARED, manifest=_MANIFEST_5)),
    # Owner decision, 13 November 2026: the one sealed dollar-limit run.
    ArchiveCombination(
        dict(manifest='campaign-run/6', receipt='campaign-receipt/4', driver='player-driver/4', host='player-host/4',
             host_telemetry=4, run_ending='campaign-watch-terminal/4'),
        dict(manifest=(*(key for key in _MANIFEST_5 if key != 'accounting'), 'spend_limit_usd'),
             receipt=_RECEIPT_3, driver=_DRIVER_4, host=_HOST_3)),
    # Memory adoption #463 preserves these exact sealed pre-migration sessions.
    ArchiveCombination(
        dict(manifest='campaign-run/7', receipt='campaign-receipt/5', driver='player-driver/5', host='player-host/5',
             host_telemetry=5, run_ending='campaign-watch-terminal/4'),
        dict(manifest=(*(key for key in _MANIFEST_5 if key != 'accounting'), 'spend_limit_usd'),
             receipt=_RECEIPT_3, driver=_DRIVER_5, host=_HOST_3)),
    # #835 preserves 12 sealed sessions whose manifests predate the world label. Their host traces are one
    # version old since #838: they predate delivery of a newer knowledge version to a running actor.
    ArchiveCombination(
        dict(manifest='campaign-run/10', receipt='campaign-receipt/7', driver='player-driver/7', host='player-host/8',
             host_telemetry=8, run_ending='campaign-watch-terminal/4'),
        dict(_COST_ARCHIVE_FIELDS, manifest=_MANIFEST_10, host=_HOST_3)),
    # Owner decision, 22 November 2026: #889's sealed live validation and initial zero-spend aborted launch.
    ArchiveCombination(
        dict(manifest='campaign-run/12', receipt='campaign-receipt/7', driver='player-driver/7', host='player-host/9',
             host_telemetry=9, run_ending='campaign-watch-terminal/4'),
        dict(_COST_ARCHIVE_FIELDS, manifest=_MANIFEST_12, host=_HOST_3)),
    # Owner decision, 24 November 2026: #896's 11 sealed seven-day campaign admissions (`campaign-run/12`, `player-host/11`).
    ArchiveCombination(
        dict(manifest='campaign-run/12', receipt='campaign-receipt/7', driver='player-driver/7', host='player-host/11',
             host_telemetry=11, run_ending='campaign-watch-terminal/4'),
        dict(_COST_ARCHIVE_FIELDS, manifest=_MANIFEST_12, host=_HOST_3)),
    # Owner-approved sealed #963 validation and #998 multi-day admissions.
    ArchiveCombination(
        dict(manifest='campaign-run/13', receipt='campaign-receipt/7', driver='player-driver/7', host='player-host/12',
             host_telemetry=12, run_ending='campaign-watch-terminal/4'),
        dict(_COST_ARCHIVE_FIELDS, manifest=(*_MANIFEST_12, 'context'), host=_HOST_3),
        inputs=('player-host-inputs/4', 'delivered-knowledge/3', 'player-knowledge/3')),
    # Sealed continuous-memory and post-Wave-S2 validation admissions.
    ArchiveCombination(
        dict(manifest=AGENDA_MANIFEST_SCHEMA, receipt='campaign-receipt/7', driver='player-driver/7',
             host='player-host/13', host_telemetry=13, run_ending='campaign-watch-terminal/4'),
        dict(_COST_ARCHIVE_FIELDS, manifest=(*_MANIFEST_12, 'context'), host=_HOST_3),
        inputs=('player-host-inputs/5', 'delivered-knowledge/4', 'player-knowledge/4')),
    # Owner-approved Strategic Board sessions from #1104, #1115, #1128, #1142 and #1156.
    ArchiveCombination(
        dict(manifest=BOARD_ARCHIVE_MANIFEST_SCHEMA, receipt='campaign-receipt/7', driver='player-driver/7',
             host='player-host/14', host_telemetry=14, run_ending='campaign-watch-terminal/4'),
        dict(_COST_ARCHIVE_FIELDS, manifest=(*_MANIFEST_12, 'context', 'reflection')),
        inputs=('player-host-inputs/6', 'delivered-knowledge/5', 'player-knowledge/5')),
    # Owner decision, 9 December 2026: #1267's four sealed endurance admissions (`e0aadb65` and `0774dcaa`), kept
    # for read-only inspection of their `player-working-state/2` plans after the `player-working-state/3` cutover.
    # Their terminal, receipt and driver summary are verified and read whole, as the bound ending they record.
    ArchiveCombination(
        dict(manifest=BOUND_TERMINAL_MANIFEST_SCHEMA, receipt='campaign-receipt/11', driver='player-driver/11',
             host='player-host/16', host_telemetry=16, run_ending=BOUND_TERMINAL_SCHEMA),
        dict(manifest=_MANIFEST_18, host=_HOST_3),
        inputs=('player-host-inputs/8', 'delivered-knowledge/6', 'player-knowledge/5'),
        working_state='player-working-state/2'),
    ArchiveCombination(
        dict(manifest=ATTEMPT_FOUR_MANIFEST_SCHEMA, receipt='campaign-receipt/11', driver='player-driver/11',
             host='player-host/17', host_telemetry=17, run_ending=BOUND_TERMINAL_SCHEMA),
        dict(host=_HOST_3),
        inputs=('player-host-inputs/8', 'delivered-knowledge/6', 'player-knowledge/5'),
        working_state='player-working-state/3'),
    ArchiveCombination(
        dict(manifest=ATTEMPT_FOUR_MANIFEST_SCHEMA, receipt='campaign-receipt/11', driver='player-driver/11',
             host='player-host/18', host_telemetry=18, run_ending=BOUND_TERMINAL_SCHEMA),
        dict(host=_HOST_3),
        inputs=('player-host-inputs/8', 'delivered-knowledge/7', 'player-knowledge/5'),
        working_state='player-working-state/4'),
    # Sealed post-continuity Attempt 3 shares the current outer records and carries a frozen /4 plan.
    ArchiveCombination(
        dict(manifest=ATTEMPT_FOUR_MANIFEST_SCHEMA, receipt='campaign-receipt/11', driver='player-driver/11',
             host='player-host/19', host_telemetry=19, run_ending=BOUND_TERMINAL_SCHEMA,
             working_state='player-working-state/4'),
        {},
        inputs=('player-host-inputs/8', 'delivered-knowledge/7', 'player-knowledge/5'),
        working_state='player-working-state/4'),
    # Sealed `player-host/19` sessions on the current outer records and current /5 plan (the #1424 Stage 2
    # campaigns), read only here after the `player-host/20` message-lifetime cutover (#1445).
    ArchiveCombination(
        dict(manifest=ATTEMPT_FOUR_MANIFEST_SCHEMA, receipt='campaign-receipt/11', driver='player-driver/11',
             host='player-host/19', host_telemetry=19, run_ending=BOUND_TERMINAL_SCHEMA,
             working_state='player-working-state/5'),
        {},
        inputs=('player-host-inputs/8', 'delivered-knowledge/7', 'player-knowledge/5'),
        working_state='player-working-state/5'),
)
#: The manifest versions `read_manifest` names when it refuses one: the archived ones, then the current one.
MANIFEST_SCHEMAS = tuple(dict.fromkeys(c.versions['manifest'] for c in ARCHIVE_COMBINATIONS))


@dataclass(frozen=True)
class ArchiveSession:
    """One entry of the archive index."""

    session: str
    study: str
    run: str
    combination: ArchiveCombination
    labels: dict | None


def archive_sessions(*, index: Path | None = None) -> dict[str, ArchiveSession]:
    """The closed archive index, by session ID. The whole index is checked on every load: an entry whose versions
    are not one of `ARCHIVE_COMBINATIONS`, or whose shape is not that combination's, is an error naming the index."""
    path = index if index is not None else ARCHIVE_INDEX
    if not path.is_file():
        raise EvaluationError(f'{path}: missing archive index')
    value = read_json_file(path)
    found = value.get('schema') if isinstance(value, dict) else None
    if found != ARCHIVE_INDEX_SCHEMA or not isinstance(value.get('sessions'), dict):
        raise EvaluationError(f'{path}: unsupported archive index version {found!r}; expected {ARCHIVE_INDEX_SCHEMA}')
    sessions = {}
    for session, entry in value['sessions'].items():
        versions = entry.get('versions') if isinstance(entry, dict) else None
        combination = (next((c for c in ARCHIVE_COMBINATIONS if c.versions == versions), None)
                       if isinstance(versions, dict) and type(versions.get('host_telemetry')) is int else None)
        if combination is None:
            raise EvaluationError(f'{path}: session {session!r} records a version combination that is not accepted: {versions!r}')
        expected = {'study', 'run', 'versions'} | ({'labels'} if combination.labels else set())
        if (set(entry) != expected or not isinstance(entry['study'], str) or not isinstance(entry['run'], str)
                or not isinstance(entry.get('labels', {}), dict)):
            raise EvaluationError(f'{path}: session {session!r} must hold exactly {", ".join(sorted(expected))}')
        sessions[session] = ArchiveSession(session, entry['study'], entry['run'], combination, entry.get('labels'))
    return sessions


def archive_entry(manifest: dict, *, index: Path | None = None) -> ArchiveSession | None:
    """The index entry of this manifest's session, when the index lists exactly this manifest version for it."""
    session = manifest.get('session')
    entry = archive_sessions(index=index).get(session) if isinstance(session, str) else None
    if entry is not None and entry.combination.versions['manifest'] != manifest.get('schema'):
        raise EvaluationError(f'{(index or ARCHIVE_INDEX).name}: session {session!r} requires manifest '
            f'{entry.combination.versions["manifest"]!r}, found {manifest.get("schema")!r}')
    return entry


def accepted_versions(entry: ArchiveSession | None, record: str, current: str | int) -> tuple[str | int, ...]:
    """The exact record version in the admitted archive tuple, or the current version."""
    return (entry.combination.versions[record] if entry is not None else current,)
