"""Current contract identifiers shared by producers, both hosts and the spectator."""

import argparse
import json
import re
from pathlib import Path
import sys

SPECTATOR_VIEW = 'spectator-view/17'
COMPUTER_STATUS = 'computer-status/4'
COMPUTER_SOURCE = 'computer-source/1'
COMPUTER_PAUSE = 'computer-pause/1'
COMPUTER_REQUEST = 'computer-request/4'
COMPUTER_OPERATION = 'computer-operation/3'
COMPUTER_START = 'computer-start/2'
COMPUTER_READY = 'computer-ready/3'
COMPUTER_SESSION = 'computer-session/3'
COMPUTER_WIRE = 'computer-wire/1'
COMPUTER_TARGET = 'computer-target/2'
COMPUTER_RECEIPT = 'computer-receipt/2'
CAMPAIGN_RUN = 'campaign-run/20'
PLAYER_DRIVER = 'player-driver/12'
CAMPAIGN_RECEIPT = 'campaign-receipt/11'
PLAYER_HOST = 'player-host/20'
PLAYER_HOST_TELEMETRY = 20
PLAYER_HOST_INPUTS = 'player-host-inputs/10'
DELIVERED_KNOWLEDGE = 'delivered-knowledge/7'
PLAYER_KNOWLEDGE = 'player-knowledge/5'
PLAYER_SOURCE_READ = 'player-source-read/3'
#: The custodian's per-actor projection of which frozen Board source pins are indexed and still retained.
SOURCE_AVAILABILITY = 'player-source-availability/1'
#: The actor-frozen file holding that projection; `player-host-inputs/10` binds it by SHA-256.
SOURCE_AVAILABILITY_FILE = 'source-availability.json'
#: Where a `player-source-read/3` frame came from: the current mechanical session or a same-lineage ancestor.
SOURCE_ORIGIN_SCOPES = ('current-session', 'ancestor-session')
#: The fixed recall label on every available `player-source-read/3` result (LLM-visible).
SOURCE_RECALL_NOTE = ('Recalled frame captured at origin.op_seq by origin.actor; '
                      'not a new observation of the current screen.')
PLAYER_JOURNAL = 'player-journal/3'
PLAYER_WORKING_STATE = 'player-working-state/5'
PLAYER_HINT = 'player-hint/2'
HINT_RESOLUTION = 'hint-resolution/2'
CURATOR_HINT_RESOLUTIONS = 'curator-hint-resolutions/1'
DELAYED_OUTCOME_QUEUE = 'delayed-outcome-queue/1'
HINT_KINDS = ('dispute', 'question', 'lesson')
HINT_ID_PATTERN = r'^[a-z0-9][a-z0-9-]{0,63}$'
PLAYER_HINT_FIELDS = ('schema', 'id', 'actor_id', 'created_wall', 'text', 'source_ids',
                      'about', 'kind', 'intent', 'cites')
WORLD_LABEL_PATTERN = r'[ -~]{1,40}'
MAX_SOURCE_IMAGE_BYTES = 16 * 1024 * 1024
MAX_CURATOR_ARTIFACT_BYTES = 262_144


def valid_world_label(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(WORLD_LABEL_PATTERN, value) is not None


def valid_hint_about(value: object) -> bool:
    return (type(value) is list and len(value) <= 16
            and all(type(item) is str and re.fullmatch(HINT_ID_PATTERN, item) for item in value)
            and len(set(value)) == len(value))


def hint_excerpt(text: str) -> str:
    """Single-line printable UTF-8 text, capped by bytes."""
    text = ' '.join(text.split())
    text = ''.join(character for character in text if character.isprintable())
    return ' '.join(text.split()).encode('utf-8')[:256].decode('utf-8', errors='ignore').strip()

def valid_hint_kind(value: object) -> bool:
    return type(value) is str and value in HINT_KINDS

def wall_seconds(value: object) -> bool:
    return type(value) in (int, float) and 0 <= value <= 1e12


def coverage_delivery_key(value: dict) -> tuple[str, str, str] | None:
    actor, version, operation = (value.get(key) for key in ('actor_id', 'version', 'operation_id'))
    if (isinstance(actor, str) and re.fullmatch(r'actor-[1-9][0-9]{0,8}', actor)
            and isinstance(version, str) and re.fullmatch(r'v[1-9][0-9]{0,15}', version)
            and isinstance(operation, str) and re.fullmatch(r'[0-9a-f]{32}', operation)):
        return actor, version, operation
    return None


COVERAGE_REFUSAL_REASONS = (
    'invalid-entry', 'not-newer', 'superseded', 'repository-mismatch', 'file-unreadable', 'sha256-mismatch',
    'invalid-delivered-knowledge', 'entry-mismatch', 'update-check-failed', 'context-capacity',
)


def host_coverage_milestone(value: dict) -> dict | None:
    """Project the closed host event fields carried into spectator and driver telemetry."""
    stage, actor = value.get('stage'), value.get('actor_id')
    version, operation, wall = (value.get(key) for key in ('version', 'operation_id', 'milestone_wall'))
    if (not isinstance(actor, str) or not re.fullmatch(r'actor-[1-9][0-9]{0,8}', actor)
            or version is not None and (not isinstance(version, str) or not re.fullmatch(r'v[1-9][0-9]{0,15}', version))
            or operation is not None and coverage_delivery_key(value) is None or not wall_seconds(wall)):
        return None
    result = dict(stage=stage, actor_id=actor, version=version, operation_id=operation, milestone_wall=wall)
    if stage == 'adopted':
        request, count = value.get('request_id'), value.get('ops_uncovered_at_request_start')
        if (coverage_delivery_key(value) is None or not isinstance(request, str)
                or not re.fullmatch(r'request-[1-9][0-9]{0,8}', request) or type(count) is not int or not 0 <= count < 10**9):
            return None
        result.update(request_id=request, ops_uncovered_at_request_start=count)
    elif stage == 'refused':
        if value.get('reason') not in COVERAGE_REFUSAL_REASONS:
            return None
        result['reason'] = value['reason']
    elif stage == 'restored':
        if version is not None or operation is not None:
            return None
    elif stage != 'staged':
        return None
    return result


PLAYER_SERVICE_RESULT = 'player-service-result/2'
CURATOR_RUNNER_STATUS = 'curator-runner-status/3'
CURATOR_RUNNER_POLL = 'curator-runner-poll/4'
CURATOR_RUNNER_VERSION = 'curator-runner-version/2'
CURATOR_RUNNER_EXAMINED = 'curator-runner-examined/3'
CURATOR_RUNNER_STOPPED = 'curator-runner-stopped/1'
CURATOR_GATE = 'curator-gate/3'
CURATOR_COVERAGE = 'curator-coverage/2'
CONTAINER_INDEX = 'container-index/1'
CONTAINER_MANIFEST = 'container-manifest/1'
SEALED_PROBE_EPISODES = 'sealed-probe-episodes/1'
SEALED_PROBE_SOURCE = 'probe-episodes/1'  # Source schema of decoded sealed episodes.
LIVE_PROBE_EPISODES = 'probe-episodes/2'

CONTRACTS: dict[str, str] = dict(
    SPECTATOR_VIEW=SPECTATOR_VIEW,
    COMPUTER_STATUS=COMPUTER_STATUS,
    COMPUTER_SOURCE=COMPUTER_SOURCE,
    COMPUTER_PAUSE=COMPUTER_PAUSE,
    COMPUTER_REQUEST=COMPUTER_REQUEST,
    COMPUTER_OPERATION=COMPUTER_OPERATION,
    COMPUTER_START=COMPUTER_START,
    COMPUTER_READY=COMPUTER_READY,
    COMPUTER_SESSION=COMPUTER_SESSION,
    COMPUTER_WIRE=COMPUTER_WIRE,
    COMPUTER_TARGET=COMPUTER_TARGET,
    COMPUTER_RECEIPT=COMPUTER_RECEIPT,
    CAMPAIGN_RUN=CAMPAIGN_RUN,
    PLAYER_DRIVER=PLAYER_DRIVER,
    CAMPAIGN_RECEIPT=CAMPAIGN_RECEIPT,
    PLAYER_HOST=PLAYER_HOST,
    PLAYER_HOST_INPUTS=PLAYER_HOST_INPUTS,
    DELIVERED_KNOWLEDGE=DELIVERED_KNOWLEDGE,
    PLAYER_KNOWLEDGE=PLAYER_KNOWLEDGE,
    PLAYER_SOURCE_READ=PLAYER_SOURCE_READ,
    SOURCE_AVAILABILITY=SOURCE_AVAILABILITY,
    PLAYER_JOURNAL=PLAYER_JOURNAL,
    PLAYER_WORKING_STATE=PLAYER_WORKING_STATE,
    PLAYER_HINT=PLAYER_HINT,
    HINT_RESOLUTION=HINT_RESOLUTION,
    CURATOR_HINT_RESOLUTIONS=CURATOR_HINT_RESOLUTIONS,
    DELAYED_OUTCOME_QUEUE=DELAYED_OUTCOME_QUEUE,
    PLAYER_SERVICE_RESULT=PLAYER_SERVICE_RESULT,
    CURATOR_RUNNER_STATUS=CURATOR_RUNNER_STATUS,
    CURATOR_RUNNER_POLL=CURATOR_RUNNER_POLL,
    CURATOR_RUNNER_VERSION=CURATOR_RUNNER_VERSION,
    CURATOR_RUNNER_EXAMINED=CURATOR_RUNNER_EXAMINED,
    CURATOR_RUNNER_STOPPED=CURATOR_RUNNER_STOPPED,
    CURATOR_GATE=CURATOR_GATE,
    CURATOR_COVERAGE=CURATOR_COVERAGE,
    CONTAINER_INDEX=CONTAINER_INDEX,
    CONTAINER_MANIFEST=CONTAINER_MANIFEST,
    SEALED_PROBE_EPISODES=SEALED_PROBE_EPISODES,
    SEALED_PROBE_SOURCE=SEALED_PROBE_SOURCE,
    LIVE_PROBE_EPISODES=LIVE_PROBE_EPISODES,
)

ROOT = Path(__file__).resolve().parents[1]
#: The browser's copy: the spectator serves only `web/app/`, so it keeps its own generated module.
GENERATED_PATH = Path('web/app/contracts.js')
#: The neutral copy the player and curator hosts import, outside the spectator application (ADR 008).
SHARED_PATH = Path('tools/host_shared/contracts.mjs')
GENERATED_PATHS = (SHARED_PATH, GENERATED_PATH)
HEADER = '// Generated from harness/contracts.py — run: python -m harness.contracts --write'


def render_js() -> bytes:
    mapping = json.dumps(CONTRACTS, indent=2)
    exports = '\n'.join(f'export const {name} = CONTRACTS.{name};' for name in CONTRACTS)
    fields = dict(PLAYER_HOST_TELEMETRY=PLAYER_HOST_TELEMETRY, MAX_SOURCE_IMAGE_BYTES=MAX_SOURCE_IMAGE_BYTES,
                  MAX_CURATOR_ARTIFACT_BYTES=MAX_CURATOR_ARTIFACT_BYTES)
    shared = '\n'.join(f'export const {name} = {json.dumps(value)};' for name, value in fields.items())
    return f'{HEADER}\nexport const CONTRACTS = Object.freeze({mapping});\n\n{exports}\n\n{shared}\n'.encode('utf-8')


def _check_one(root: Path, relative: Path, expected: bytes) -> str | None:
    path = root / relative
    remedy = 'Run: python -m harness.contracts --write'
    try:
        actual = path.read_bytes()
    except FileNotFoundError:
        return f'{relative} is missing. {remedy}'
    if actual == expected:
        return None
    actual_lines = actual.decode('utf-8', errors='replace').splitlines(keepends=True)
    expected_lines = expected.decode('utf-8').splitlines(keepends=True)
    for number, (old, new) in enumerate(zip(actual_lines, expected_lines), start=1):
        if old != new:
            return f'{relative}:{number} differs from harness/contracts.py. {remedy}\n- {old!r}\n+ {new!r}'
    return f'{relative} has {len(actual_lines)} lines, expected {len(expected_lines)}. {remedy}'


def check_generated(root: Path = ROOT) -> str | None:
    """Both generated modules must hold exactly the current rendering."""
    expected = render_js()
    errors = [error for relative in GENERATED_PATHS if (error := _check_one(root, relative, expected))]
    return '\n'.join(errors) or None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true', help='regenerate the JavaScript modules')
    mode.add_argument('--check', action='store_true', help='check that the generated modules are current')
    args = parser.parse_args()
    if args.write:
        for relative in GENERATED_PATHS:
            (ROOT / relative).parent.mkdir(parents=True, exist_ok=True)
            (ROOT / relative).write_bytes(render_js())
    elif error := check_generated():
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
