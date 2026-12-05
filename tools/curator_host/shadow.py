"""Shadow runner for the curator host (tools/curator_host) over sealed traces (#454; ADR 009's owner decision on
the curator's spend cap and model).

Replays recorded lineages through curator sessions, one `run_session` per admission or run in
lineage order, against a per-arm, per-lineage knowledge repository. The arm picks the model
(`terra` or `opus`, both through OpenRouter). Every model request goes through a `ModelProxy`
that holds the provider key and enforces the dollar cap; the host presents only a per-session
token. The key comes from `OPENROUTER_API_KEY`, or else from the operator's keychain item mapped in
the git-ignored `.runtime/credentials.json` (the campaign's own `credential()`), and is never
printed or written.

    python -m tools.curator_host.shadow --arm terra --lineage 397 --sessions sd1a1 --cap-usd 2 \
        --out .runtime/curator-shadow/pilot-1

    python -m tools.curator_host.shadow --arm terra --lineage 397 --window-plan sd1a1 001 1 20 10 \
        --cap-usd 20 --session-cap-usd 3 --out .runtime/curator-shadow/windows

runs ten windows of 20 steps of one actor in order against one repository (`--windows-file` takes the same list as
JSON; see docs/operations/curator-shadow-run.md). Only the sampled sessions of the two development lineages can be named. The held-out lineages
(#382's three, stored as `lh1`, `lh2` and `lh3`, and #522's fourth, stored as `lh4`) are refused by name.
Summaries are `curator-shadow/2`, one per session and one per run. Prices are the frozen `curator-prices/1` file in `data/curator/`.
"""
from __future__ import annotations

import argparse
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
if __package__ in (None, ''):
    sys.path.insert(0, str(ROOT))

from harness.curator.knowledge import Repository  # noqa: E402
from harness.curator.gate import journal  # noqa: E402
from harness.curator.window import FULL, Window, WindowError  # noqa: E402
from harness.historical.trace import project_historical  # noqa: E402
from tools.curator_host.runtime import (  # noqa: E402,F401 - re-exported for the replay tests
    ARMS, ARMS_FILE, ARMS_SCHEMA, DEFAULT_PRICES, GAME, HOST_BUDGET_SHARE, HOST_DIR, HOST_READABLE, HOST_SCHEMA,
    HOST_DEFAULTS, KEY_VARIABLE, LOOPBACK_KEY, MIN_UPSTREAM_TIMEOUT_SECONDS, OPENROUTER_ORIGIN, PRICES_SCHEMA, SCHEMA,
    SERVICE_TIERS, Arm, CuratorHostError, _ledger, _lines, _write, checked_upstream, host_argv, host_configuration,
    host_identity, host_tools, load_arms, load_prices, node_tool_roots, refuse_broad_root, route_key, run_one,
    telemetry, verdict_summary)

ShadowError = CuratorHostError


# Sampled sessions only, in lineage order. 397: the seven admissions. 372: the six runs named by
# the issue. Nothing else can be selected.
LINEAGES = {
    '397': dict(directory='397-seven-day', sessions=('sd1a1', 'sd1a2', 'sd1a3', 'sd1a4', 'sd1a5', 'sd1a6', 'sd1a7'),
                memory=None),
    '372': dict(directory='372-382-dev-loop', sessions=('aidB3', 'ceil09', 'ceil07', 'ceil05', 'aidB9', 'aidA5'),
                memory='player-memory-{name}.sqlite3'),
}
HELD_OUT = re.compile(r'lh[1-4]')

def select(lineage: str, sessions: list[str] | None) -> tuple[dict, list[str]]:
    """The lineage and its sessions, in lineage order. Held-out and unsampled names are refused."""
    for name in [lineage, *(sessions or [])]:
        if HELD_OUT.search(name):
            raise ShadowError(f'{name!r} names a held-out lineage (#382, #522); it can never be selected')
    if lineage not in LINEAGES:
        raise ShadowError(f'unknown lineage {lineage!r}; choose one of {", ".join(LINEAGES)}')
    spec = LINEAGES[lineage]
    if sessions:
        unknown = [name for name in sessions if name not in spec['sessions']]
        if unknown:
            raise ShadowError(f'not in the sampled {lineage} sessions: {", ".join(unknown)}')
        if len(set(sessions)) != len(sessions):
            raise ShadowError('a session can be named once')
        return spec, [name for name in spec['sessions'] if name in sessions]
    return spec, list(spec['sessions'])


def read_windows(args: argparse.Namespace) -> list[Window] | None:
    """The windows to run, in the order given, or None for whole admissions. Two ways to write the same list:
    a JSON file of `{session, actor, first, last}` rows, or a plan of equal windows of one actor."""
    if args.windows_file and args.window_plan:
        raise ShadowError('--windows-file and --window-plan are two ways to write the same list; give one')
    if not (args.windows_file or args.window_plan):
        return None
    if args.sessions:
        raise ShadowError('windows and --sessions are two ways to choose what to run; give one')
    try:
        if args.windows_file:
            rows = json.loads(Path(args.windows_file).read_text())
            if not isinstance(rows, list) or not rows:
                raise ShadowError(f'{args.windows_file}: a non-empty JSON list of windows')
            return [Window.read(row) for row in rows]
        session, actor, start, size, count = args.window_plan
        start, size, count = int(start), int(size), int(count)
        if min(start, size, count) < 1:
            raise ShadowError('--window-plan START, SIZE and COUNT are positive integers')
        return [Window(session, actor, start + number * size, start + (number + 1) * size - 1)
                for number in range(count)]
    except (ValueError, WindowError) as error:
        if isinstance(error, ShadowError):
            raise
        raise ShadowError(f'windows: {error}') from error


def windows_digest(windows: list[Window]) -> str:
    """The frozen identity of a list of windows: sha256 of its canonical JSON."""
    rows = json.dumps([w.record() for w in windows], sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(rows.encode()).hexdigest()


def select_units(lineage: str, sessions: list[str] | None, windows: list[Window] | None) -> tuple[dict, list[tuple[str, str, Window]]]:
    """What to run, in order, as (label, trace session, window). Whole admissions are units with the full window,
    so both go through one path. The same refusals apply to the session each window names."""
    if windows is None:
        spec, names = select(lineage, sessions)
        return spec, [(name, name, FULL) for name in names]
    if any(window.full for window in windows):
        raise ShadowError('a window names a session and an actor')
    spec, _ = select(lineage, sorted({window.session for window in windows}))
    units = [(f'{w.session}-{w.actor}-{w.first}-{w.last}', w.session, w) for w in windows]
    if len({label for label, _, _ in units}) != len(units):
        raise ShadowError('a window can be listed once')
    return spec, units


def run_shadow(args: argparse.Namespace, key: str) -> dict:
    windows = read_windows(args)
    spec, units = select_units(args.lineage, args.sessions, windows)
    names = [label for label, _, _ in units]
    runtime = Path(args.runtime_root).resolve()
    out = Path(args.out).resolve()
    if runtime/'curator-shadow' not in out.parents:
        raise ShadowError(f'--out must be inside {runtime/"curator-shadow"}')
    if out.exists():
        raise ShadowError(f'{out} exists; every run writes a fresh directory')
    upstream = checked_upstream(args.upstream)
    evidence = Path(args.evidence_root) if args.evidence_root else runtime/'evidence'
    traces = {}
    for name in dict.fromkeys(session for _, session, _ in units):
        trace = evidence/spec['directory']/'computer-sessions'/name
        if not (trace/'session.sqlite3').is_file():
            raise ShadowError(f'{trace} is not a sealed session')
        traces[name] = trace
    prices = load_prices(Path(args.prices))
    arm = ARMS[args.arm]
    if arm.model not in prices:
        raise ShadowError(f'{arm.model} has no frozen price')
    cap = Decimal(str(args.cap_usd))
    if cap <= 0:
        raise ShadowError('--cap-usd must be positive')
    session_cap = Decimal(str(args.session_cap_usd)) if args.session_cap_usd is not None else None
    if session_cap is not None and session_cap <= 0:
        raise ShadowError('--session-cap-usd must be positive')
    if args.double_session_cap:
        # One named session, once, with twice the cap it reached. Nothing retries by itself.
        if len(units) != 1 or session_cap is None:
            raise ShadowError('--double-session-cap re-runs exactly one named session or window and needs --session-cap-usd')
        session_cap *= 2
    # Each run starts its own knowledge repository, named by its output directory, so no run can
    # replay a trace against knowledge that later sessions built.
    # `--knowledge-root` continues an earlier run's repository instead (for the one re-run of a session that
    # reached its cap); the version it holds before the first session is recorded in the summary.
    knowledge = runtime/'knowledge'/'shadow-454'/out.name/args.arm/args.lineage
    if args.knowledge_root:
        knowledge = Path(args.knowledge_root).resolve()
        if runtime/'knowledge' not in knowledge.parents or not (knowledge/GAME/'.git').is_dir():
            raise ShadowError(f'--knowledge-root must be an existing repository root inside {runtime/"knowledge"}')
        if (knowledge.parent.name, knowledge.name) != (args.arm, args.lineage):
            raise ShadowError(f'--knowledge-root {knowledge} belongs to arm {knowledge.parent.name!r}, lineage '
                              f'{knowledge.name!r}; this run is arm {args.arm!r}, lineage {args.lineage!r}')
    elif knowledge.exists():
        raise ShadowError(f'{knowledge} exists; every run starts a fresh knowledge repository')
    journal(Repository(knowledge, GAME))
    host = host_tools()  # after every refusal above, so a refused run needs no host tools
    model_config = host_configuration(
        arm, prices, effort=args.effort or arm.effort, max_requests=args.max_requests,
        max_output_tokens=args.max_output_tokens, request_timeout_seconds=args.request_timeout_seconds,
        wall_seconds=args.wall_seconds - 30, max_context_images=args.max_context_images,
        workbench_timeout_seconds=60, budget_usd=float(cap),
        service_tier=args.service_tier, provider=args.provider)
    out.mkdir(parents=True)
    config_dir = out/'host-config'
    config_dir.mkdir()
    config_path = _write(config_dir/f'{args.arm}.json', model_config)
    repo = Repository(knowledge, GAME)
    repo.ensure()
    run = dict(schema=SCHEMA, kind='run', arm=args.arm, model=arm.model, effort=model_config['effort'],
               lineage=args.lineage, sessions_planned=names, cap_usd=str(cap), session_cap_usd=str(session_cap) if session_cap else None,
               session_cap_doubled=bool(args.double_session_cap),
               knowledge_root=str(knowledge),
               published_before_run=repo.published(),
               windows=[w.record() for w in windows] if windows else None,
               windows_sha256=windows_digest(windows) if windows else None,
               upstream=upstream, prices=str(Path(args.prices).relative_to(ROOT)) if Path(args.prices).is_relative_to(ROOT)
               else str(args.prices), knowledge=str(repo.path), host=host_identity(host, model_config),
               started_wall=time.time(), sessions=[], stopped=None)
    spent = Decimal(0)

    def session(label: str, session_name: str, window: Window, memory: Path | None, note: str) -> str | None:
        """Run one session and record it; return why the run stops (or None) and the session summary."""
        nonlocal spent
        remaining = cap - spent
        if remaining <= 0:
            return 'cap-reached'
        summary = run_one(arm_name=args.arm, lineage=args.lineage, name=label, trace=traces[session_name], repo=repo,
                          host=host, config_path=config_path, config_dir=config_dir, model_config=model_config,
                          prices=prices, key=key, upstream=upstream, cap=min(remaining, session_cap or remaining), out=out,
                          wall_seconds=args.wall_seconds, max_output_tokens=args.max_output_tokens, window=window,
                          projector=lambda sources, target: project_historical(sources, target, memory=memory))
        summary['memory'] = dict(passed=memory is not None, note=note)
        _write(out/args.lineage/label/'summary.json', summary)
        spent += Decimal(summary['cost_usd'])
        run['sessions'].append(dict(label=label, trace_session=session_name, session_kind='admission', window=window.record() or None,
                                    summary=str((out/args.lineage/label/'summary.json').relative_to(out)),
                                    session_state=summary.get('session_state', summary['run_state']), cost_usd=summary['cost_usd'],
                                    ledger_charged_usd=summary['proxy'].get('charged_usd'), wall_seconds=summary.get('wall_seconds'),
                                    stopped_by_cap=summary['stopped_by_cap'], cap_usd=summary.get('cap_usd'),
                                    accepted=summary.get('accepted'), rejected=summary.get('rejected'),
                                    published_before=summary.get('published_before'), published_after=summary.get('published_after')))
        print(f'{args.arm} {args.lineage} {label}: {summary.get("session_state", summary["run_state"])}, '
              f'{summary.get("requests")} requests, ${summary["cost_usd"]}, {summary.get("wall_seconds")} s, '
              f'accepted {summary.get("accepted")}, '
              f'rejected {summary.get("rejected")}', flush=True)
        reason = None
        if summary['proxy']['revoked'] or summary['proxy']['breaches']:
            reason = 'proxy-revoked'
        elif summary['stopped_by_cap'] or cap - spent <= 0:
            reason = 'cap-reached'
        elif not summary['proxy']['settled']:
            reason = 'proxy-unsettled'
        elif summary.get('sandbox', {}).get('survivors') != []:
            reason = 'cleanup-unconfirmed'
        elif summary.get('unresolved'):
            reason = 'unresolved-result'
        elif args.stop_on_abort and summary.get('session_state') != 'sealed':
            reason = 'session-aborted'
        elif args.stop_on_reject and summary.get('rejected'):
            reason = 'submission-rejected'
        return reason

    for name, session_name, window in units:
        memory, note = None, 'no sealed per-session memory store for this lineage (the lineage store would carry later sessions)'
        if window.record():
            note = 'a window never reads the sealed memory store (it holds records from outside the range)'
        elif spec['memory']:
            candidate = evidence/spec['directory']/spec['memory'].format(name=name)
            memory, note = (candidate, 'per-run sealed player-memory/2 store') if candidate.is_file() else (None, 'store absent')
        run['stopped'] = session(name, session_name, window, memory, note)
        if run['stopped']:
            break
    run.update(ended_wall=time.time(), total_cost_usd=str(spent), sessions_run=len(run['sessions']),
               published_version=repo.published(), complete=run['stopped'] is None and len(run['sessions']) == len(names))
    _write(out/'summary.json', run)
    return run


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--arm', required=True, choices=sorted(ARMS))
    p.add_argument('--lineage', required=True, help='397 (sd1a1..sd1a7) or 372 (aidB3 ceil09 ceil07 ceil05 aidB9 aidA5)')
    p.add_argument('--sessions', nargs='+', help='a subset of the lineage, run in lineage order')
    p.add_argument('--cap-usd', required=True, type=float, help='whole-run dollar cap, enforced by the proxy')
    p.add_argument('--session-cap-usd', type=float, help='optional ceiling for each session (default: what remains)')
    p.add_argument('--out', required=True, help='a new directory under <runtime-root>/curator-shadow/')
    p.add_argument('--prices', default=str(DEFAULT_PRICES))
    p.add_argument('--runtime-root', default=str(ROOT/'.runtime'))
    p.add_argument('--evidence-root', help='default: <runtime-root>/evidence (or ENACTIVE_EVIDENCE_ROOT)')
    p.add_argument('--upstream', default=OPENROUTER_ORIGIN, help='OpenRouter, or a local http origin for tests')
    p.add_argument('--effort', choices=['low', 'medium', 'high', 'xhigh', 'max'], help="default: the arm's frozen effort")
    p.add_argument('--max-requests', type=int, default=HOST_DEFAULTS['max_requests'])
    p.add_argument('--max-output-tokens', type=int, default=HOST_DEFAULTS['max_output_tokens'])
    p.add_argument('--request-timeout-seconds', type=int, default=HOST_DEFAULTS['request_timeout_seconds'])
    p.add_argument('--wall-seconds', type=int, default=HOST_DEFAULTS['wall_seconds'], help='sandbox wall-clock limit for each session')
    p.add_argument('--service-tier', default='default', choices=list(SERVICE_TIERS),
                   help='service tier requested on every provider call (default or flex)')
    p.add_argument('--provider', default=None, help="optional provider slug override (e.g. 'openai/flex')")
    # Sixteen native 960x640 frames fit under the proxy's 8 MiB body limit with zero mid-session eviction.
    p.add_argument('--max-context-images', type=int, default=HOST_DEFAULTS['max_context_images'])
    p.add_argument('--stop-on-abort', action='store_true')
    p.add_argument('--stop-on-reject', action='store_true',
                   help="stop the run when the gate rejects a session's submission (its facts are then lost)")
    p.add_argument('--windows-file', help='JSON list of {session, actor, first, last}: one session over each '
                   'window (one actor, steps first to last inclusive), in this order against one repository, instead of '
                   'whole admissions')
    p.add_argument('--window-plan', nargs=5, metavar=('SESSION', 'ACTOR', 'START', 'SIZE', 'COUNT'),
                   help='the same list as COUNT consecutive windows of SIZE steps of one actor from step START')
    p.add_argument('--knowledge-root', help='continue the knowledge repository of an earlier run (its `knowledge_root`) '
                   'instead of starting a fresh one; for the single re-run of a session that reached its cap')
    p.add_argument('--double-session-cap', action='store_true',
                   help='run the one named session or window once more with twice --session-cap-usd')
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.evidence_root is None and os.environ.get('ENACTIVE_EVIDENCE_ROOT'):
        args.evidence_root = os.environ['ENACTIVE_EVIDENCE_ROOT']
    try:
        select_units(args.lineage, args.sessions, read_windows(args))  # refuse held-out and unsampled names before anything else
        key = route_key(args.upstream, Path(args.runtime_root))
        if not key:
            raise ShadowError(f'{KEY_VARIABLE} is not set and not mapped to a keychain item (docs/setup.md)')
        run = run_shadow(args, key)
    except (ShadowError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'curator_shadow: {error}', file=sys.stderr)
        return 2
    print(json.dumps({k: run[k] for k in ('arm', 'lineage', 'sessions_run', 'total_cost_usd', 'stopped', 'complete')}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
