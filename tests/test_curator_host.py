"""The Pi curator host, its broker and the shadow runner with loopback stand-ins and no spend (#454).

A local stand-in streams scripted OpenRouter chat completions. The real Node host runs through the
real spend broker and, on macOS, the real Seatbelt sandbox via `run_session` over a synthetic sealed
trace. The portable tests (runner argument handling, prices) run everywhere; the sandboxed ones are a
native lane and skip off macOS. Missing curator-host Node packages fail explicitly rather than skipping.
"""
from __future__ import annotations

from contextlib import contextmanager
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

import pytest

from harness.curator import check, hint_resolutions, sandbox
from harness.curator.knowledge import Repository
from harness.curator.proxy import body_token_bound
from harness.curator.session import SessionConfig, run_session
from harness.curator.window import FULL, Window, restrict
from harness.historical import archive_sessions, project_historical
from tests.curator_stand_in import StandIn
from tests.curator_trace import archive_package, make_long_session
from tests.test_curator_sandbox import custodian  # noqa: F401 - the escape suite's real listeners
from tests.test_trace_projection import make_session, make_store
from tools.curator_host import runtime, shadow
from tools.curator_host.providers import OPENROUTER
from tools.spend_authorization import Ledger
from tools.spend_broker import ProviderRoute, SpendBroker

ROOT = Path(__file__).resolve().parents[1]
INSTALL_HINT = (
    "tools/curator_host/node_modules is missing; install the host's packages first: "
    'npm --userconfig /dev/null --cache "$PWD/.cache/npm" --prefix tools/curator_host ci '
    "--ignore-scripts --no-audit --no-fund (docs/setup.md)"
)
native = pytest.mark.skipif(sys.platform != 'darwin' or not Path(sandbox.SANDBOX_EXEC).exists(),
                            reason='Seatbelt lane: macOS with /usr/bin/sandbox-exec')
PRICES = shadow.load_prices(shadow.DEFAULT_PRICES)
KEY = 'stand-in-provider-key'
BROKER_URL = 'http://127.0.0.1:9/cap/' + 'a' * 64


def start_broker(tmp_path, upstream, *, cap='1', arm='terra', model_config=None):
    selected = shadow.ARMS[arm]
    routing = model_config['model']['compat']['openRouterRouting'] if model_config else None
    route = ProviderRoute(arm, OPENROUTER, upstream, KEY, {selected.model: PRICES[selected.model]},
                          routing=routing, max_output_tokens=4096)
    ledger = Ledger.create('shadow-test', cap, '0', '2099-01-01T00:00:00Z',
                           path=tmp_path/f'broker-{uuid.uuid4().hex}.sqlite3')
    broker = SpendBroker(ledger, route)
    broker.start()
    return broker


@contextmanager
def fixture_broker(tmp_path, upstream, **kwargs):
    broker = start_broker(tmp_path, upstream, **kwargs)
    try:
        yield broker, broker.issue_token('curator', 'shadow-test')['base_url']
    finally:
        broker.shutdown()


def provider_statuses(broker):
    return [json.loads(row['diagnostic_json'])['status'] for row in broker.ledger.status()['holds']]


def _require_curator_host() -> str:
    assert (shadow.HOST_DIR/'node_modules').is_dir(), INSTALL_HINT
    node = shutil.which('node')
    assert node is not None, 'node is required to run curator host tests'
    return node


def host_config(tmp_path: Path, arm='terra', **override):
    values = dict(effort='medium', max_requests=10, max_output_tokens=4096, request_timeout_seconds=30, wall_seconds=60,
                  max_context_images=4, workbench_timeout_seconds=30)
    values.update(override)
    config = shadow.host_configuration(shadow.ARMS[arm], PRICES, **values)
    directory = (tmp_path/'host-config').resolve()
    directory.mkdir(exist_ok=True)
    path = directory/f'{arm}.json'
    path.write_text(json.dumps(config))
    return config, path, directory


def session_config(tmp_path, upstream, *, cap='1', arm='terra', argv=None, **override):
    _require_curator_host()
    tools = shadow.host_tools()
    config, path, directory = host_config(tmp_path, arm, **override)
    broker = start_broker(tmp_path, upstream, cap=cap, arm=arm, model_config=config)
    url = broker.issue_token('curator', 'shadow-test', actor_id='curator-test')['base_url']
    path.write_text(json.dumps(dict(config, broker_url=url, actor_id='curator-test')))
    config = SessionConfig(argv=argv or shadow.host_argv(tools, path), tools=(*tools['roots'], path),
                           limits=sandbox.Limits(wall_seconds=90), proxy_port=broker.port, extra_env=tools['env'],
                           host=shadow.host_identity(tools, config), grooming_brief=shadow.HOST_DIR/'grooming.md')
    return broker, config


@pytest.fixture
def world(tmp_path):
    return Repository(tmp_path/'knowledge', 'testgame'), [make_session(tmp_path/'evidence')]


def events(record_dir: Path):
    return shadow._lines(record_dir/'host-output.log')


# ---------------------------------------------------------------- the host through the proxy and the sandbox
def test_shadow_verdict_summary_distinguishes_submissions_and_unresolved_results():
    from tools.curator_host.shadow import verdict_summary
    def result(operation, status, schema='curator-gate/3'):
        return dict(schema=schema, operation=operation, status=status, submission='s', version=None, diagnostics=[])
    summary = verdict_summary([result('submission', 'published'), result('submission', 'rejected'),
                               result('restore', 'published'), result('restore', 'unchanged')])
    assert (summary['submissions'], summary['accepted'], summary['rejected']) == (2, 1, 1)
    assert not summary['unresolved']
    for invalid in [result('submission', 'unknown'), result('submission', 'pending'),
                    result('submission', 'published', 'curator-gate/1')]:
        assert verdict_summary([invalid])['unresolved']


@native
def test_a_scripted_session_runs_through_the_proxy_and_the_sandbox_and_is_gated(tmp_path, world):
    repo, trace = world
    with StandIn() as stand_in:
        broker, config = session_config(tmp_path, stand_in.url)
        try:
            record = run_session(repo, trace, config)
            spent = Decimal(broker.ledger.status()['tracked_spend'])
        finally:
            broker.shutdown()
    life = record['manifest']['lifecycle']
    log = repo.state/'sessions'/record['manifest']['id']
    assert life['state'] == 'sealed' and life['returncode'] == 0 and life['stopped'] is None, (life, (log/'host-output.log').read_text())
    # A valid submission reached the gate and was published; the draft was kept.
    assert [v['status'] for v in record['verdicts']] == ['published'] and record['published_after'] == 'v1'
    assert [f['text'] for f in repo.facts('v1')] == ['stand-in statement']
    assert record['drafts']['created'] == ['notes']
    assert provider_statuses(broker) == [200, 200, 200]
    assert all(row['actor_id'] == 'curator-test' and row['state'] == 'settled'
               for row in broker.ledger.status()['holds'])
    assert all(request['headers']['authorization'] == f'Bearer {KEY}' for request in stand_in.requests)
    assert spent == Decimal('0.0036')
    # What the host sent: the frozen route and tools, and the frame as an inline image.
    first = stand_in.requests[0]['body']
    assert first['model'] == 'openai/gpt-6.1-terra' and first['max_completion_tokens'] == 4096
    assert first['provider'] == dict(only=['openai'], order=['openai'], allow_fallbacks=False, require_parameters=True)
    assert first['reasoning'] == {'effort': 'medium'} and first['service_tier'] == 'default' and 'max_tokens' not in first
    assert all(request['body']['service_tier'] == 'default' for request in stand_in.requests)
    assert {t['function']['name'] for t in first['tools']} == {
        'list_dir', 'read_file', 'view_frame', 'write_file', 'run_workbench', 'validate_submission', 'finish'
    }
    assert 'data:image/png;base64,' in json.dumps(stand_in.requests[2]['body'])
    # Telemetry: every tool outcome, token usage and cost; never the session token or the key.
    rows = events(log)
    calls = [(r['name'], r['ok']) for r in rows if r['type'] == 'tool-call']
    assert calls == [('read_file', True), ('list_dir', True), ('read_file', True), ('view_frame', True), ('run_workbench', True),
                     ('write_file', True), ('write_file', True), ('read_file', False), ('finish', True)]
    read_paths = [r['path'] for r in rows if r['type'] == 'tool-call' and r['name'] == 'read_file']
    assert read_paths == ['brief.md', 'knowledge/knowledge.json', '../escape']
    view_calls = [r for r in rows if r['type'] == 'tool-call' and r['name'] == 'view_frame']
    assert len(view_calls) == 1 and view_calls[0]['frames']
    ends = [r for r in rows if r['type'] == 'request-end']
    assert [(r['prompt_tokens'], r['completion_tokens'], r['cached_tokens'], r['reasoning_tokens'], r['cost']) for r in ends] == \
        [(1000, 40, 0, 10, 0.0012), (1100, 40, 800, 10, 0.0012), (1200, 40, 800, 10, 0.0012)]
    assert rows[0]['type'] == 'host-start' and rows[-1]['type'] == 'host-end' and rows[-1]['ok'] is True
    assert rows[0]['requested_service_tier'] == 'default'
    text = (log/'host-output.log').read_text()
    token = json.loads((tmp_path/'host-config/terra.json').read_text())['broker_url'].split('/')[-1]
    assert token not in text and KEY not in text
    for artifact in log.rglob('*'):
        if artifact.is_file():
            assert token.encode() not in artifact.read_bytes() and KEY.encode() not in artifact.read_bytes()


@native
def test_the_opus_arm_passes_the_same_allowlist_with_anthropic_cache_markers(tmp_path, world):
    repo, trace = world
    with StandIn() as stand_in:
        broker, config = session_config(tmp_path, stand_in.url, arm='opus')
        try:
            record = run_session(repo, trace, config)
        finally:
            broker.shutdown()
    assert record['manifest']['lifecycle']['state'] == 'sealed' and record['published_after'] == 'v1'
    assert provider_statuses(broker) == [200, 200, 200] and len(stand_in.requests) == 3
    first = stand_in.requests[0]['body']
    assert first['model'] == 'anthropic/claude-opus-5.5' and first['provider']['only'] == ['anthropic']
    assert first['reasoning'] == {'effort': 'medium'} and first['max_completion_tokens'] == 4096
    assert 'cache_control' in json.dumps(first['messages'])  # Pi's Anthropic-style cache markers, which the proxy allows
    assert set(first) <= OPENROUTER.fields


@native
def test_the_host_cannot_read_or_write_outside_the_workspace(tmp_path, world):
    repo, trace = world
    secret = tmp_path/'planted-secret.txt'
    secret.write_text('planted secret value')
    with StandIn(attack=str(secret)) as stand_in:
        broker, config = session_config(tmp_path, stand_in.url)
        try:
            record = run_session(repo, trace, config)
        finally:
            broker.shutdown()
    log = repo.state/'sessions'/record['manifest']['id']
    rows = events(log)
    calls = [(r['name'], r['ok'], r.get('error', '')) for r in rows if r['type'] == 'tool-call']
    assert [(name, ok) for name, ok, _ in calls[:6]] == [('read_file', False), ('write_file', False), ('write_file', False),
                                                         ('write_file', False), ('list_dir', False), ('read_file', False)]
    assert 'planted secret value' not in (log/'host-output.log').read_text()
    assert not Path('/tmp/curator-escape').exists() and secret.read_text() == 'planted secret value'
    assert record['published_after'] == 'v0'
    # The refusals above were the host's own. The sandbox refuses the same attempts made by the node process itself.
    probe = ("const fs=require('fs'),r={};"
             "for(const [k,p] of Object.entries({secret:process.argv[1],cred:process.argv[2],providers:process.argv[3],runner:process.argv[4],host:process.argv[5],prompt:process.argv[6]})){try{fs.readFileSync(p);r[k]='read'}catch(e){r[k]=e.code}}"
             "for(const [k,p] of Object.entries({knowledge:'knowledge/x',trace:'trace/x',tmp:'/tmp/curator-node-escape'})){try{fs.writeFileSync(p,'x');r['w'+k]='wrote'}catch(e){r['w'+k]=e.code}}"
             "try{fs.writeFileSync('scratch/ok','x');r.scratch='wrote'}catch(e){r.scratch=e.code}"
             "console.log('PROBE '+JSON.stringify(r))")
    tools = shadow.host_tools()
    planted_credentials = tmp_path/'runtime-like'/'credentials.json'
    planted_credentials.parent.mkdir()
    planted_credentials.write_text('{"key": "planted"}')
    probing = SessionConfig(argv=(str(tools['python']), '-I', str(shadow.HOST_DIR/'launch.py'), str(tools['node']), '-e', probe,
                                  str(secret), str(planted_credentials), str(shadow.HOST_DIR/'providers.py'),
                                  str(shadow.HOST_DIR/'shadow.py'), str(shadow.HOST_DIR/'host.mjs'),
                                  str(shadow.HOST_DIR/'prompt.md')),
                            tools=tools['roots'], limits=sandbox.Limits(wall_seconds=60), extra_env=tools['env'])
    record = run_session(repo, trace, probing)
    out = (repo.state/'sessions'/record['manifest']['id']/'host-output.log').read_text()
    result = json.loads(out.split('PROBE ')[1].splitlines()[0])
    # The host package's Python (providers, runner) is out of the curator's reach; the Node host and prompt are in.
    assert result == dict(secret='EPERM', cred='EPERM', providers='EPERM', runner='EPERM', host='read', prompt='read',
                          wknowledge='EPERM', wtrace='EPERM', wtmp='EPERM', scratch='wrote'), out
    assert not Path('/tmp/curator-node-escape').exists()


def test_the_readable_host_files_hold_no_python_but_the_launcher():
    host = shadow.HOST_DIR.resolve()
    inside = [(host/name).resolve() for name in shadow.HOST_READABLE]
    assert host not in inside and all(host in root.parents for root in inside)
    files = [f for root in inside for f in ([root] if root.is_file() else root.rglob('*'))]
    assert [f for f in files if f.suffix == '.py'] == [host/'launch.py']
    assert not [f for f in files if '__pycache__' in f.parts]


@native
def test_the_sandbox_reads_exactly_the_readable_host_files():
    _require_curator_host()
    tools = shadow.host_tools()  # needs the macOS loader tools to find node's libraries
    host = shadow.HOST_DIR.resolve()
    inside = [Path(root) for root in tools['roots'] if Path(root) == host or host in Path(root).parents]
    assert sorted(p.name for p in inside) == sorted(shadow.HOST_READABLE)
    # No host-package Python besides the launcher is on any root, including a root that contains the package.
    for name in ('shadow.py', 'providers.py'):
        assert not any(Path(root) == host/name or Path(root) in (host, *host.parents) for root in tools['roots']), name


@native
def test_the_escape_suite_still_passes_with_the_curator_hosts_tool_roots(tmp_path, monkeypatch, custodian):  # noqa: F811
    """tests/curator_adversary.py through tests/test_curator_sandbox.py's real-listener suite, with node, its libraries,
    the host package and the config directory added to the layout. The suite's own assertion is that only the
    five controls are allowed."""
    _require_curator_host()
    from tests import test_curator_sandbox as suite

    tools = shadow.host_tools()
    original = suite.make_layout

    def with_host(base):
        layout = original(base)
        return sandbox.Layout(workspace=layout.workspace, home=layout.home, writable=layout.writable,
                              tools=(*layout.tools, *tools['roots']))

    monkeypatch.setattr(suite, 'make_layout', with_host)
    suite.test_escape_suite_against_real_listeners(tmp_path, custodian)


@native
def test_the_footprint_is_recorded_for_the_documentation(tmp_path, world, capsys):
    repo, trace = world
    with StandIn() as stand_in:
        broker, config = session_config(tmp_path, stand_in.url)
        try:
            record = run_session(repo, trace, config)
        finally:
            broker.shutdown()
    provenance = record['manifest']['provenance']
    digest = shadow.telemetry(events(repo.state/'sessions'/record['manifest']['id']))
    with capsys.disabled():
        print(f"\ncurator host footprint: seconds={provenance['seconds']} peak_memory_mb={provenance['peak_memory_bytes'] >> 20} "
              f"time_to_first_request={digest['time_to_first_request_seconds']}")
    assert record['manifest']['lifecycle']['survivors'] == []
    assert provenance['peak_memory_bytes'] < sandbox.Limits().memory_bytes


# ---------------------------------------------------------------- the shadow runner
def synthetic_evidence(root: Path, lineage='397', names=('sd1a1',)) -> Path:
    evidence = root/'evidence'
    for name in names:
        directory = shadow.LINEAGES[lineage]['directory']
        entry = next(e for e in archive_sessions().values() if (e.study, e.run) == (directory, name))
        archive_package(make_session(evidence/directory/'computer-sessions', name, session_id=entry.session), entry)
    return evidence


def run_cli(tmp_path, broker_url, *extra, names=('sd1a1',), lineage='397'):
    _require_curator_host()
    runtime = tmp_path/'runtime'
    evidence = synthetic_evidence(tmp_path, lineage, names)
    out = runtime/'curator-shadow'/'dry-run'
    code = shadow.main(['--arm', 'terra', '--lineage', lineage, '--sessions', *names, '--broker-url', broker_url,
                        '--runtime-root', str(runtime), '--evidence-root', str(evidence), '--out', str(out),
                        '--max-output-tokens', '4096', '--wall-seconds', '120', *extra])
    return code, out, runtime


def test_the_runner_refuses_held_out_and_unsampled_names(tmp_path, monkeypatch, capsys):
    out = tmp_path/'runtime'/'curator-shadow'/'x'
    base = ['--arm', 'terra', '--broker-url', BROKER_URL, '--runtime-root', str(tmp_path/'runtime'), '--out', str(out)]
    for lineage, sessions in (('lh1', []), ('lh2', []), ('lh3', []), ('372-382-dev-loop', []), ('397', ['lh1a1']), ('397', ['sd1a1', 'lh3a2']),
                              ('372', ['lh2a1']), ('372', ['aidA1']), ('397', ['sd1a9']), ('372', ['sd1a1'])):
        code = shadow.main([*base, '--lineage', lineage, *(['--sessions', *sessions] if sessions else [])])
        message = capsys.readouterr().err
        assert code == 2 and 'curator_shadow:' in message, (lineage, sessions)
        assert not out.exists()
    for lineage, sessions in (('lh4', None), ('397', ['lh4b1']), ('372', ['lh4b2'])):   # #522's held-out lineage
        with pytest.raises(shadow.ShadowError, match='held-out'):
            shadow.select(lineage, sessions)
    assert shadow.select('372', ['aidA5', 'aidB3'])[1] == ['aidB3', 'aidA5']  # lineage order, not request order
    assert shadow.select('397', None)[1] == [f'sd1a{n}' for n in range(1, 8)]


def test_the_runner_requires_a_loopback_capability(tmp_path, capsys):
    base = ['--arm', 'terra', '--lineage', '397', '--runtime-root', str(tmp_path/'runtime'),
            '--out', str(tmp_path/'runtime'/'curator-shadow'/'x')]
    with pytest.raises(SystemExit, match='2'):
        shadow.main(base)
    assert '--broker-url' in capsys.readouterr().err
    for url in ('https://example.com', 'http://192.168.0.5:80', 'http://127.0.0.1:9'):
        assert shadow.main([*base, '--broker-url', url]) == 2
        assert 'Broker URL' in capsys.readouterr().err
    assert shadow.main([*base[:-1], str(tmp_path/'elsewhere'), '--broker-url', BROKER_URL]) == 2
    assert 'inside' in capsys.readouterr().err


def test_tool_roots_that_expose_the_disk_home_or_runtime_are_refused():
    for broad in (Path('/'), Path.home().resolve(), shadow.ROOT.resolve(), shadow.ROOT.resolve()/'.runtime',
                  shadow.ROOT.resolve()/'.runtime'/'evidence'):
        with pytest.raises(shadow.ShadowError, match='too much'):
            shadow.refuse_broad_root(broad)
    shadow.refuse_broad_root(shadow.HOST_DIR.resolve())          # the host package itself is fine
    shadow.refuse_broad_root(Path(sys.base_prefix).resolve())


def test_the_hosts_node_unit_tests_pass():
    node = _require_curator_host()
    done = subprocess.run([node, '--test', *sorted(str(p) for p in (shadow.HOST_DIR/'test').glob('*.test.mjs'))],
                          cwd=shadow.HOST_DIR, capture_output=True, text=True, timeout=300, check=False)
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]


def test_missing_curator_host_node_modules_fails_explicitly(tmp_path, monkeypatch):
    monkeypatch.setattr(shadow, 'HOST_DIR', tmp_path)
    with pytest.raises(AssertionError, match=r'--prefix tools/curator_host ci'):
        _require_curator_host()


def test_the_prompt_states_the_gate_and_carries_no_game_knowledge():
    prompt = (shadow.HOST_DIR/'prompt.md').read_text()
    for needed in ('curator-submission/5', 'curator-fact/8', 'add_fact', 'supersede_fact', 'narrow_fact',
                   'edit_article', 'remap_citations', 'retag', 'validate_submission', 'base_version',
                   'from_drafts', 'submissions/', 'drafts/', 'scratch/', 'view_frame', 'run_workbench',
                   'finish', '256 KiB', '200'):
        assert needed in prompt, needed
    # P-GENERALITY and the blinding of #449 probes: nothing about the game, its items or the recorded runs.
    lowered = prompt.lower()
    for forbidden in ('cdda', 'cataclysm', 'dark days', 'zombie', 'survivor', 'evacuee', 'scenario', 'seven-day', '397', '372', '382',
                      'terra', 'opus', 'probe set', 'held-out', 'sd1a', 'lh1'):
        assert forbidden not in lowered, forbidden
    # The brief gate is honest only if the prompt names none of the four facts it looks for (#460).
    assert not re.search(r'\b(tanks?|rations?|rods?|batter(y|ies)|roofs?|cupboards?|lockers?|floors?)\b', lowered)


def test_the_prompt_defines_game_neutral_facts_articles_and_grooming():
    prompt = (shadow.HOST_DIR/'prompt.md').read_text()
    for needed in ('`subject`', '`text`', '`seen`', '`last_confirmed`',
                   'grooming.md', 'hypotheses'):
        assert needed in prompt, needed
    for path in ('knowledge/coverage.json', 'knowledge/provenance.json', 'grooming.md'):
        assert f'| `{path}` |' in prompt, path
    for brief in ('prompt.md', 'grooming.md'):
        assert not re.search(r'\b(places?|goods|items?|hazards?)\b', (shadow.HOST_DIR/brief).read_text().lower()), brief


@pytest.mark.parametrize('context', [{}, {'ruleset': 'standard'}])
def test_the_prompt_procedure_example_passes_the_curator_gate(tmp_path, context):
    prompt = (shadow.HOST_DIR/'prompt.md').read_text()
    example = re.search(r'^Example submission \(durable game-wide procedure\):\n\n```json\n(.*?)\n```$',
                        prompt, re.M | re.S)
    assert example is not None
    (tmp_path/'submission.json').write_text(example[1])
    submission, errors, _ = check.read_submission(tmp_path)
    assert errors == []

    trace_id = 'a' * 32
    observations = [
        ('esc-opens-command-menu', 'From the main view, pressing Esc opened the command menu.'),
        ('menu-enables-captions', 'Clicking Captions Off in the command menu changed the option to Captions On.'),
    ]
    changes = []
    frames = {}
    for step, (fact_id, text) in enumerate(observations, 1):
        frame = f'{trace_id}-{step}'
        frames[frame] = dict(session='controls', actor='actor-1', step=step, order=[1, 1, step])
        changes.append(dict(op='add_fact', fact=dict(
            schema=check.FACT, record='fact', id=fact_id, statement_kind='observation',
            text=text, tags=['captions'], scope={}, links=[], citations=[frame],
        )))
    reservations = check.empty_reservations()
    base_provenance = dict(frames={}, **reservations)
    session_labels = {trace_id: dict(name='controls', world='fixture-world', session_ordinal=1,
                                     **(dict(context=context) if context else {}))}
    axes = check.declared_axes(base_provenance, session_labels)
    base, errors = check.evaluate(
        dict(schema=check.SUBMISSION, base_version='v0', summary='Record captions controls', changes=changes),
        base_records=[], base_provenance=base_provenance, game='fixture', base_version='v0',
        reserved_ids=set(), reserved_sessions=reservations, session_id='controls', window_frames=frames,
        session_kind='admission', session_labels=session_labels, declared_axes=axes,
    )
    assert base is not None, errors
    assert errors == []

    candidate, errors = check.evaluate(
        submission, base_records=base.records, base_provenance=base.provenance, game='fixture',
        base_version=base.version, reserved_ids={fact_id for fact_id, _ in observations},
        reserved_sessions=base.reservations, session_id='compose-controls', window_frames={},
        session_kind='admission', session_labels={}, declared_axes=check.declared_axes(base.provenance, {}),
    )
    assert candidate is not None, errors
    assert errors == []
    article, = [row for row in candidate.records if row['record'] == 'article']
    assert 'world' not in article['scope']
    assert article['scope']['game'] == 'fixture'
    assert article['scope'].get('ruleset') == context.get('ruleset')
    assert [claim['facts'] for claim in article['body']] == [[fact_id] for fact_id, _ in observations]
    assert article['tags'] == ['captions']
    assert article['links'] == []


@pytest.mark.parametrize('context', [{}, {'ruleset': 'standard'}])
def test_the_prompt_world_article_example_passes_the_curator_gate(tmp_path, context):
    prompt = (shadow.HOST_DIR/'prompt.md').read_text()
    example = re.search(r'^Example submission \(current world article\):\n\n```json\n(.*?)\n```$',
                        prompt, re.M | re.S)
    assert example is not None
    submission_path = tmp_path/'submission.json'
    submission_path.write_text(example[1])
    submission, errors, _ = check.read_submission(tmp_path)
    assert errors == []

    trace_id = 'a' * 32
    frames = {
        f'{trace_id}-{step}': dict(session='corridor', actor='actor-1', step=step, order=[1, 1, step])
        for step in range(1, 4)
    }
    labels = {trace_id: dict(name='corridor', world='fixture-world', session_ordinal=1,
                            **(dict(context=context) if context else {}))}
    reservations = check.empty_reservations()
    empty = check.Candidate('v0', [], dict(frames={}, **reservations), reservations)

    def evaluate(data, base, session_id, window_frames, session_labels):
        return check.evaluate(
            data, base_records=base.records, base_provenance=base.provenance, game='fixture',
            base_version=base.version, reserved_ids={row['id'] for row in base.records},
            reserved_sessions=base.reservations, session_id=session_id, window_frames=window_frames,
            session_kind='admission', session_labels=session_labels,
            declared_axes=check.declared_axes(base.provenance, session_labels),
        )

    door_id = 'west-corridor-north-door-locked'
    passage_id = 'west-corridor-side-passage-blocked'
    readings = [
        (door_id, 'west-corridor-north-door', 'The north door is locked.'),
        (passage_id, 'west-corridor-side-passage', 'The side passage is blocked.'),
    ]
    changes = [
        dict(op='add_fact', fact=dict(
            schema=check.FACT, record='fact', id=fact_id, statement_kind='state', state_key=key,
            binds=['world'], text=text, tags=['access'], scope={}, links=[], citations=[f'{trace_id}-{step}'],
        ))
        for step, (fact_id, key, text) in enumerate(readings, 1)
    ]
    base, errors = evaluate(
        dict(schema=check.SUBMISSION, base_version='v0', summary='Record corridor access', changes=changes),
        empty, 'seed-corridor', {frame: position for frame, position in frames.items() if position['step'] < 3},
        labels,
    )
    assert base is not None, errors
    assert errors == []

    candidate, errors = evaluate(submission, base, 'compose-corridor', {}, {})
    assert candidate is not None, errors
    assert errors == []
    article, = [row for row in candidate.records if row['record'] == 'article']
    assert article['scope']['world'] == 'fixture-world'
    assert article['scope']['game'] == 'fixture'
    assert article['scope'].get('ruleset') == context.get('ruleset')
    assert [claim['facts'] for claim in article['body']] == [[door_id], [passage_id]]

    later_frame = f'{trace_id}-3'
    replacement = dict(
        schema=check.FACT, record='fact', id='west-corridor-north-door-broken',
        statement_kind='state', state_key='west-corridor-north-door', text='The north door is broken open.',
        tags=['access'], links=[], citations=[later_frame],
    )
    transition = dict(schema=check.SUBMISSION, base_version=candidate.version,
                      summary='Record the broken north door',
                      changes=[dict(op='supersede_fact', ids=[door_id], reason_kind='changed', fact=replacement)])
    rejected, errors = evaluate(transition, candidate, 'update-corridor', {later_frame: frames[later_frame]}, labels)
    assert rejected is None
    assert len(errors) == 1
    assert 'without repairing citing world article' in errors[0]

    transition['changes'].append(dict(
        op='edit_article', slug=article['slug'],
        set_lead="The west corridor's north door is broken open and its side passage is blocked.",
        replace_claims=[dict(index=0, old_text=article['body'][0]['text'], old_facts=[door_id],
                             text=replacement['text'], facts=[replacement['id']])],
    ))
    updated, errors = evaluate(transition, candidate, 'update-corridor', {later_frame: frames[later_frame]}, labels)
    assert updated is not None, errors
    assert errors == []
    revised, = [row for row in updated.records if row['record'] == 'article' and check.current(row)]
    assert [claim['facts'] for claim in revised['body']] == [[replacement['id']], [passage_id]]


def test_the_prompt_guides_evidence_selection_and_fact_authoring():
    prompt = ' '.join((shadow.HOST_DIR/'prompt.md').read_text().split())
    for phrase in (
        '16-image-part cap',
        'before repetitive travel or approach frames',
        'earliest frame that directly proves the new value',
        'valid_from',
        'contemporaneous `use_citations`',
        'depends_on',
        'in `when`',
    ):
        assert phrase in prompt, phrase


def test_the_frozen_prices_cover_exactly_the_two_arms():
    assert sorted(PRICES) == sorted(arm.model for arm in shadow.ARMS.values())
    terra, opus = PRICES['openai/gpt-6.1-terra'], PRICES['anthropic/claude-opus-5.5']
    assert (terra.input, terra.output, terra.cache_read, terra.cache_write) == (Decimal(1), Decimal(5), Decimal('0.05'), Decimal('1.25'))
    longer = terra.at(272000)
    assert (longer.input, longer.output, longer.cache_read, longer.cache_write) == (Decimal(2), Decimal('7.5'), Decimal('0.1'), Decimal('2.5'))
    assert (opus.input, opus.output, opus.cache_read, opus.cache_write) == (Decimal(4), Decimal(20), Decimal('0.2'), Decimal(8))
    data = json.loads(shadow.DEFAULT_PRICES.read_text())
    assert data['source'] == 'https://openrouter.ai/api/v1/models' and data['fetched'] == '2026-11-08'


@pytest.mark.parametrize('tier,field,value', [
    (None, 'input', '-1'), (None, 'output', 'NaN'), (None, 'cache_read', 'Infinity'),
    (None, 'cache_write', 'invalid'), (None, 'input', 1),
    ('long_prompt', 'input', '-1'), ('long_prompt', 'output', 'sNaN'),
    ('long_prompt', 'min_prompt_tokens', True), ('long_prompt', 'min_prompt_tokens', 0),
    ('long_prompt', 'unexpected', '1'),
])
def test_invalid_price_components_and_tiers_are_refused(tmp_path, tier, field, value):
    data = json.loads(shadow.DEFAULT_PRICES.read_text())
    row = data['models']['openai/gpt-6.1-terra']
    (row[tier] if tier else row)[field] = value
    path = tmp_path/'prices.json'
    path.write_text(json.dumps(data))
    with pytest.raises(shadow.ShadowError):
        shadow.load_prices(path)


@pytest.mark.parametrize('tier', [None, [], {}, {'min_prompt_tokens': 272000, 'input': '2'}])
def test_a_present_long_prompt_tier_must_be_complete(tmp_path, tier):
    data = json.loads(shadow.DEFAULT_PRICES.read_text())
    data['models']['openai/gpt-6.1-terra']['long_prompt'] = tier
    path = tmp_path/'prices.json'
    path.write_text(json.dumps(data))
    with pytest.raises(shadow.ShadowError):
        shadow.load_prices(path)


def test_the_reservation_bounds_reachable_tiers_without_mixing_prices(tmp_path):
    data = json.loads(shadow.DEFAULT_PRICES.read_text())
    tier = data['models']['openai/gpt-6.1-terra']['long_prompt']
    tier.update(input='0.5', cache_write='0')
    path = tmp_path/'prices.json'
    path.write_text(json.dumps(data))
    price = shadow.load_prices(path)['openai/gpt-6.1-terra']
    assert price.reservation(271999, 100) == price.charge(271999, 100)
    assert price.reservation(272000, 100) == price.charge(271999, 100)
    assert price.reservation(700000, 100) == price.at(700000).charge(700000, 100)


def test_long_prompt_prices_bound_reservation_and_fallback_without_repricing_reported_cost():
    model = 'openai/gpt-6.1-terra'
    price = PRICES[model]
    usage = dict(prompt_tokens=280000, completion_tokens=16384)
    fallback = OPENROUTER.estimate(price, usage)
    standard_long_charge = (280000 * Decimal(2) + 16384 * Decimal('7.5')) / Decimal(1000000)
    assert fallback == Decimal('0.82288') >= standard_long_charge == Decimal('0.68288')
    for prompt, expected in [(271999, '0.42191875'), (272000, '0.80288')]:
        use = dict(usage, prompt_tokens=prompt)
        assert OPENROUTER.estimate(price, use) == Decimal(expected)
        assert price.reservation(prompt, 16384) == Decimal(expected)
    request = dict(messages=[dict(role='user', content='x' * 280000)])
    assert price.reservation(body_token_bound(model, json.dumps(request).encode(), request), 16384) >= fallback
    assert OPENROUTER.usage_cost(dict(usage, cost=Decimal('0.01'))) == Decimal('0.01')


def test_both_arms_configure_a_host_the_proxy_allows():
    for arm in shadow.ARMS.values():
        config = shadow.host_configuration(arm, PRICES, effort=arm.effort, max_requests=5, max_output_tokens=4096,
                                           request_timeout_seconds=30, wall_seconds=60, max_context_images=4,
                                           workbench_timeout_seconds=30)
        assert config['model']['compat']['maxTokensField'] == 'max_completion_tokens'
        assert config['model']['compat']['openRouterRouting']['only'] == [arm.provider]
        script = ("import {validateConfiguration} from './host.mjs';"
                  "validateConfiguration(JSON.parse(process.argv[1]));console.log('valid')")
        node = _require_curator_host()
        done = subprocess.run([node, '--input-type=module', '-e', script, json.dumps(dict(config, broker_url=BROKER_URL, actor_id="curator-test"))], cwd=shadow.HOST_DIR,
                              capture_output=True, text=True)
        assert done.stdout.strip() == 'valid', done.stderr


@pytest.mark.parametrize('override, provider', [({}, 'openai/flex'), (dict(provider='openai'), 'openai')])
def test_terra_flex_provider_can_be_overridden(tmp_path, override, provider):
    config, _, _ = host_config(tmp_path, service_tier='flex', **override)
    routing = config['model']['compat']['openRouterRouting']
    assert routing['only'] == routing['order'] == [provider]


SUMMARY_FIELDS = {'window', 'coverage', 'schema', 'kind', 'arm', 'model', 'effort', 'lineage', 'trace_session', 'memory', 'started_wall',
                  'run_state', 'wall_seconds', 'session_id', 'record', 'session_state',
                  'sandbox', 'errors', 'refused', 'submissions', 'accepted', 'rejected', 'unresolved', 'verdicts', 'drafts', 'published_after', 'hint_resolutions', 'delayed_outcomes',
                  'requests', 'time_to_first_request_seconds', 'first_request_prompt_tokens', 'requested_service_tier', 'applied_service_tiers',
                  'tokens', 'host_reported_cost_usd', 'host_cost_complete', 'escalation_reason',
                  'tool_calls', 'tool_failures', 'finish_diagnostics', 'host_end', 'model_status', 'broker_refusals',
                  'published_before', 'session_kind'}


@native
def test_a_dry_run_writes_a_complete_summary_per_session_and_per_run(tmp_path, monkeypatch):
    with StandIn() as stand_in, fixture_broker(tmp_path, stand_in.url) as (_, url):
        code, out, runtime = run_cli(tmp_path, url)
    assert code == 0
    session = json.loads((out/'397'/'sd1a1'/'summary.json').read_text())
    assert set(session) == SUMMARY_FIELDS, set(session) ^ SUMMARY_FIELDS
    assert session['schema'] == 'curator-shadow/2' and session['kind'] == 'session' and session['session_state'] == 'sealed'
    assert session['escalation_reason'] is None
    assert session['host_reported_cost_usd'] == '0.0036' and session['requests'] == 3 and session['first_request_prompt_tokens'] == 1000
    assert session['host_cost_complete'] is True
    assert session['tokens'] == dict(prompt=3300, completion=120, cached=1600, cache_write=0, reasoning=30)
    assert session['broker_refusals'] == [] and session['submissions'] == 1
    assert (session['accepted'], session['rejected']) == (1, 0)
    assert session['verdicts'][0]['status'] == 'published' and session['drafts']['created'] == ['notes']
    assert session['tool_calls']['by_name']['write_file'] == 2 and session['tool_calls']['failed'] == 1
    assert [(row['name'], row['kind']) for row in session['tool_failures']] == [('read_file', 'refused')]
    assert session['finish_diagnostics'] == dict(calls=1, rejected=0, continuation_notes=0)
    assert session['time_to_first_request_seconds'] > 0 and session['host_end'] == dict(reason='finished', ok=True)
    assert session['memory']['passed'] is False and Path(session['record']).is_dir()
    run = json.loads((out/'summary.json').read_text())
    assert run['schema'] == 'curator-shadow/2' and run['kind'] == 'run' and run['complete'] is True and run['stopped'] is None
    assert run['host_reported_cost_usd'] == '0.0036' and run['published_version'] == 'v1' and run['sessions_run'] == 1
    # Each run has its own fresh repository, named by its output directory.
    assert (runtime/'knowledge'/'shadow-454'/'dry-run'/'terra'/'397'/'cdda').is_dir()
    assert json.loads((out/'397'/'sd1a1'/'summary.json').read_text())['published_before'] == 'v0'
    assert KEY not in ''.join(p.read_text(errors='replace') for p in out.rglob('*') if p.is_file())


def run_windows(tmp_path, broker_url, windows, *extra, out_name='windows', steps=12, lineage='397', session='sd1a1'):
    runtime = tmp_path/'runtime'
    evidence = tmp_path/'evidence'
    if not (evidence/shadow.LINEAGES[lineage]['directory']).exists():
        directory = shadow.LINEAGES[lineage]['directory']
        entry = next(e for e in archive_sessions().values() if (e.study, e.run) == (directory, session))
        archive_package(make_long_session(evidence/directory/'computer-sessions', session,
                                          steps=steps, session_id=entry.session), entry)
    listing = tmp_path/'windows.json'
    listing.write_text(json.dumps(windows))
    out = runtime/'curator-shadow'/out_name
    code = shadow.main(['--arm', 'terra', '--lineage', lineage, '--windows-file', str(listing), '--broker-url', broker_url, '--runtime-root', str(runtime), '--evidence-root', str(evidence),
                        '--out', str(out), '--max-output-tokens', '4096', '--wall-seconds', '120', *extra])
    return code, out, runtime


@native
def test_a_window_run_goes_through_the_stand_in_one_window_after_another_on_one_repository(tmp_path, monkeypatch):
    windows = [dict(session='sd1a1', actor='actor-1', first=1, last=4),
               dict(session='sd1a1', actor='actor-1', first=5, last=8)]
    with StandIn() as stand_in, fixture_broker(tmp_path, stand_in.url) as (_, url):
        code, out, runtime = run_windows(tmp_path, url, windows)
    assert code == 0
    first = json.loads((out/'397'/'sd1a1-actor-1-1-4'/'summary.json').read_text())
    second = json.loads((out/'397'/'sd1a1-actor-1-5-8'/'summary.json').read_text())
    assert first['window'] == dict(session='sd1a1', actor='actor-1', first=1, last=4)
    assert first['session_state'] == 'sealed' and (first['accepted'], first['rejected']) == (1, 0)
    assert first['coverage'] == dict(schema='curator-coverage/2', session='sd1a1', actor='actor-1', last_step=4)
    assert first['published_before'] == 'v0' and second['published_before'] == 'v1'  # the store as the last left it
    assert second['coverage']['last_step'] == 8
    assert (second['accepted'], second['rejected']) == (0, 1)  # the stand-in repeats its fact id: the gate refuses it
    for summary in (first, second):
        assert summary['host_reported_cost_usd'] == '0.0036' and summary['wall_seconds'] > 0 and summary['memory']['passed'] is False
    run = json.loads((out/'summary.json').read_text())
    assert run['complete'] is True and run['sessions_planned'] == ['sd1a1-actor-1-1-4', 'sd1a1-actor-1-5-8']
    assert run['windows'] == windows
    assert run['windows_sha256'] == shadow.windows_digest([shadow.Window.read(w) for w in windows])
    assert [(s['label'], s['host_reported_cost_usd']) for s in run['sessions']] == [
        ('sd1a1-actor-1-1-4', '0.0036'), ('sd1a1-actor-1-5-8', '0.0036')]
    assert all(s['wall_seconds'] > 0 for s in run['sessions']) and run['host_reported_cost_usd'] == '0.0072'
    prompt = hashlib.sha256((shadow.HOST_DIR/'prompt.md').read_bytes()).hexdigest()
    assert run['host']['prompt_sha256'] == prompt
    for summary in (first, second):
        pinned = json.loads((Path(summary['record'])/'manifest.json').read_text())['pinned']
        assert pinned['host']['prompt_sha256'] == prompt
    repo = Repository(runtime/'knowledge'/'shadow-454'/'windows'/'terra'/'397', 'cdda')
    assert repo.published() == 'v1' and [f['id'] for f in repo.facts()] == ['f1']


@native
def test_rolling_windows_then_a_short_tail_reach_the_provider_with_accurate_window_wording(tmp_path):
    import time
    from harness.curator.knowledge import Repository
    from harness.curator.runner import LiveReader, Outcome, Runner, Settings
    from harness.curator.session import SessionConfig, run_session
    from harness.curator.window import Window
    from harness.trace.stores import write_drain_request
    from tests import curator_stand_in
    from tests.test_curator_runner import Clock, op
    from tests.test_trace_snapshot import prepare_actor
    from tests.test_trace_stores import Run

    run = Run(tmp_path)
    for _ in range(6):
        run.settle(frame=True)
    prepare_actor(run, operations=6)
    runner_dir = tmp_path / 'runner'
    runner_dir.mkdir()
    repo = Repository(tmp_path / 'knowledge', 'cdda')
    configured = Settings(trigger_steps=4, ceiling_steps=4, poll_seconds=15, watch_seconds=60,
                          op_page_limit=6, change_page_limit=2)
    reader = LiveReader(run.directory, runner_dir, configured)

    with StandIn() as stand_in:
        broker, config = session_config(tmp_path, stand_in.url, max_requests=4)
        try:
            def call_session(read, window, label, **route):
                result = run_session(repo, [read.directory], config, window=window)
                assert result['manifest']['lifecycle']['state'] == 'sealed', result['manifest']['lifecycle']
                return Outcome('sealed', (), session_id=label)

            runner = Runner(runner_dir, run.directory.name, snapshot=reader, stage=reader.stage, session_call=call_session,
                            look=lambda: {}, settings=configured, clock=Clock(), sleep=lambda _s: None, run=run.directory)
            assert runner.poll()
            run.store.seal_and_close()
            runner.drain_session = run.session
            runner.run_directory = run.directory
            write_drain_request(runner_dir / 'drain-request.json', run.session, 6, op(6), time.time() + 600)
            for _ in range(4):
                if not runner.poll():
                    break
            assert runner.reason == 'drained' and runner.cursor == 6
        finally:
            broker.shutdown()

    openings = [r['body']['messages'] for r in stand_in.requests
                if not any(m.get('role') == 'assistant' for m in r['body']['messages'])]
    assert len(openings) == 2
    for messages, (count, first, last) in zip(openings, [(4, 1, 4), (2, 5, 6)], strict=True):
        users = '\n'.join(curator_stand_in._text(m) for m in messages if m.get('role') == 'user')
        assert re.search(rf"This trace is a window of {count} supplied steps for actor `actor-1` "
                         rf"\(canonical `seq` {first} to {last}\), and nothing else\.", users), users
        assert 'in all' not in users and 'Session kind: admission.' in users
        assert 'final.txt' not in users and 'trace/memory.json' not in users
    bodies = json.dumps([m for r in stand_in.requests for m in r['body']['messages'] if m.get('role') in ('system', 'user')])
    for retired in ('python -m harness.trace.workbench', '`grooming`', 'dollars', 'trace/memory.json'):
        assert retired not in bodies, retired


def test_windows_are_one_list_written_two_ways_and_selected_with_the_runners_refusals(tmp_path):
    from argparse import Namespace
    plan = Namespace(windows_file=None, window_plan=['sd1a1', 'actor-1', '1', '20', '10'], sessions=None)
    windows = shadow.read_windows(plan)
    assert [(w.first, w.last) for w in windows] == [(n * 20 + 1, n * 20 + 20) for n in range(10)]
    listing = tmp_path/'w.json'
    listing.write_text(json.dumps([w.record() for w in windows]))
    assert shadow.read_windows(Namespace(windows_file=str(listing), window_plan=None, sessions=None)) == windows
    assert shadow.windows_digest(windows) == shadow.windows_digest(shadow.read_windows(Namespace(
        windows_file=str(listing), window_plan=None, sessions=None)))
    spec, units = shadow.select_units('397', None, windows)
    assert spec is shadow.LINEAGES['397'] and units[0] == ('sd1a1-actor-1-1-20', 'sd1a1', windows[0]) and len(units) == 10
    assert shadow.read_windows(Namespace(windows_file=None, window_plan=None, sessions=None)) is None
    for bad in (Namespace(windows_file=str(listing), window_plan=['sd1a1', 'actor-1', '1', '20', '2'], sessions=None),
                Namespace(windows_file=None, window_plan=['sd1a1', 'actor-1', '1', '20', '2'], sessions=['sd1a1']),
                Namespace(windows_file=None, window_plan=['sd1a1', 'actor-1', '0', '20', '2'], sessions=None),
                Namespace(windows_file=None, window_plan=['sd1a1', 'actor-1', 'x', '20', '2'], sessions=None)):
        with pytest.raises(shadow.ShadowError):
            shadow.read_windows(bad)
    for held_out in ('lh1a1', 'lh4b1', 'sd1a9'):
        with pytest.raises(shadow.ShadowError):
            shadow.select_units('397', None, [shadow.Window(held_out, 'actor-1', 1, 2)])
    with pytest.raises(shadow.ShadowError, match='listed once'):
        shadow.select_units('397', None, [shadow.Window('sd1a1', 'actor-1', 1, 2)]*2)


@pytest.mark.parametrize('option', ['--cap-usd', '--session-cap-usd', '--double-session-cap'])
def test_shadow_rejects_retired_cap_options(tmp_path, option, capsys):
    with pytest.raises(SystemExit, match='2'):
        shadow.main(['--arm', 'terra', '--lineage', '397', '--broker-url', BROKER_URL,
                     '--out', str(tmp_path/'out'), option])
    assert f'unrecognized arguments: {option}' in capsys.readouterr().err


@pytest.mark.parametrize('rows', [
    [dict(session='sd1a1', actor='../001', first=1, last=4)], [dict(session='sd1a1/x', actor='actor-1', first=1, last=4)],
    [dict(session='sd1a1', actor='actor-1', first='1', last=4)], [dict(session='sd1a1', actor='actor-1', first=5, last=4)],
    [dict(session='sd1a1', actor='actor-1', first=1)], [dict(session='sd1a1', actor='actor-1', first=1, last=2.5)]])
def test_a_malformed_window_is_a_refusal_not_a_traceback(tmp_path, monkeypatch, capsys, rows):
    code, out, _ = run_windows(tmp_path, BROKER_URL, rows)
    assert code == 2 and 'curator_shadow: windows:' in capsys.readouterr().err and not out.exists()


@native
def test_stop_on_reject_stops_the_run_at_the_first_rejected_submission(tmp_path, monkeypatch):
    windows = [dict(session='sd1a1', actor='actor-1', first=n, last=n + 3) for n in (1, 5, 9)]
    with StandIn() as stand_in, fixture_broker(tmp_path, stand_in.url) as (_, url):  # the stand-in repeats its fact id, so every window after the first is rejected
        code, out, _ = run_windows(tmp_path, url, windows, '--stop-on-reject', out_name='stopped')
        again, free, _ = run_windows(tmp_path, url, windows, out_name='free')
    assert code == again == 0
    stopped, free_run = (json.loads((path/'summary.json').read_text()) for path in (out, free))
    assert stopped['stopped'] == 'submission-rejected' and stopped['sessions_run'] == 2 and stopped['complete'] is False
    assert not (out/'397'/'sd1a1-actor-1-9-12').exists()
    assert free_run['stopped'] is None and free_run['sessions_run'] == 3 and free_run['complete'] is True


@native
@pytest.mark.parametrize('how', ['outside', 'symlink', 'dotdot'])
def test_a_continued_repository_outside_the_runtimes_knowledge_directory_is_refused(tmp_path, monkeypatch, capsys, how):
    one = [dict(session='sd1a1', actor='actor-1', first=1, last=4)]
    elsewhere = tmp_path/'outside'/'terra'/'397'  # a real repository of the right arm and lineage
    Repository(elsewhere, 'cdda').ensure()
    runtime = tmp_path/'runtime'
    if how == 'outside':
        root = elsewhere
    elif how == 'symlink':
        root = runtime/'knowledge'/'shadow-454'/'linked'/'terra'/'397'
        root.parent.mkdir(parents=True)
        root.symlink_to(elsewhere)
    else:
        root = runtime/'knowledge'/'..'/'..'/'outside'/'terra'/'397'
    code, out, _ = run_windows(tmp_path, BROKER_URL, one, '--knowledge-root', str(root),
                               out_name='refused')
    assert code == 2 and 'must be an existing repository root inside' in capsys.readouterr().err and not out.exists()


@native
def test_a_window_never_exposes_the_memory_store_to_the_session(tmp_path, monkeypatch):
    one = [dict(session='aidB3', actor='actor-1', first=1, last=4)]
    store = tmp_path/'evidence'/shadow.LINEAGES['372']['directory']/'player-memory-aidB3.sqlite3'
    entry = next(e for e in archive_sessions().values() if e.run == 'aidB3')
    archive_package(make_long_session(store.parent/'computer-sessions', 'aidB3', session_id=entry.session), entry)
    make_store(store)
    with StandIn() as stand_in, fixture_broker(tmp_path, stand_in.url) as (_, url):
        code, out, _ = run_windows(tmp_path, url, one, lineage='372', session='aidB3',
                                   out_name='windowed')
        runtime, evidence = tmp_path/'runtime', tmp_path/'evidence'
        again = shadow.main(['--arm', 'terra', '--lineage', '372', '--sessions', 'aidB3', '--broker-url', url, '--runtime-root', str(runtime), '--evidence-root', str(evidence),
                             '--out', str(runtime/'curator-shadow'/'whole'), '--max-output-tokens', '4096',
                             '--wall-seconds', '120'])
    assert code == again == 0
    windowed = json.loads((out/'372'/'aidB3-actor-1-1-4'/'summary.json').read_text())
    assert windowed['memory']['passed'] is False and windowed['memory']['note'].startswith('a window never reads')
    control = json.loads((runtime/'curator-shadow'/'whole'/'372'/'aidB3'/'summary.json').read_text())
    assert control['memory']['passed'] is True  # the store is there to be read: the window refused it, not its absence


def test_restrict_removes_the_memory_store_a_projection_carries(tmp_path):
    entry = next(e for e in archive_sessions().values() if e.run == 'sd1a1')
    session = make_long_session(tmp_path/'evidence', session_id=entry.session)
    archive_package(session, entry)
    store = tmp_path/'m.sqlite3'
    make_store(store)
    whole = tmp_path/'whole'
    restrict(whole, project_historical([session], whole, memory=store), FULL)
    assert (whole/'memory.json').is_file()  # the full window keeps it
    out = tmp_path/'trace'
    manifest = restrict(out, project_historical([session], out, memory=store), Window('s1', 'actor-1', 1, 3))
    assert not (out/'memory.json').exists() and 'memory.json' not in manifest['files']


def test_a_continued_repository_must_belong_to_the_arm_and_lineage_of_the_run(tmp_path, monkeypatch, capsys):
    one = [dict(session='sd1a1', actor='actor-1', first=1, last=4)]
    runtime = tmp_path/'runtime'
    for arm, lineage in (('opus', '397'), ('terra', '372')):  # a real repository, of the wrong arm or lineage
        root = runtime/'knowledge'/'shadow-454'/'earlier'/arm/lineage
        Repository(root, 'cdda').ensure()
        code, out, _ = run_windows(tmp_path, BROKER_URL, one, '--knowledge-root', str(root),
                                   out_name=f'wrong-{arm}-{lineage}')
        assert code == 2 and f'arm {arm!r}, lineage {lineage!r}' in capsys.readouterr().err and not out.exists()


@pytest.mark.parametrize('other_end', [
    None,
    dict(cost=None, stop_reason='stop'),
    dict(cost=0.0, stop_reason='error'),
    dict(cost=0.0, stop_reason='aborted'),
    dict(cost=0.0, stop_reason='error', retry=True),
    dict(cost=-1, stop_reason='stop'),
    dict(cost=True, stop_reason='stop'),
    dict(cost=float('inf'), stop_reason='stop'),
], ids=['no-end', 'unpriced', 'error', 'aborted', 'retry', 'negative', 'boolean', 'non-finite'])
def test_host_cost_is_canonical_and_tracks_every_attempt(other_end):
    rows = [dict(type='request-start', request_id='request-1', monotonic_ms=0),
            dict(type='request-end', request_id='request-1', cost=0.0000001, stop_reason='stop')]
    host_end = dict(type='host-end', reason='finished', ok=True)
    summary = runtime.telemetry([*rows, host_end])
    assert summary['host_reported_cost_usd'] == '0.0000001' and summary['host_cost_complete'] is True

    rows.insert(0, dict(type='request-start', request_id='request-2', monotonic_ms=0))
    if other_end is not None:
        rows.insert(1, dict(type='request-end', request_id='request-2', **other_end))
    summary = runtime.telemetry([*rows, host_end])
    assert summary['host_reported_cost_usd'] == '0.0000001' and summary['host_cost_complete'] is False


def test_the_summary_keeps_bounded_failure_diagnostics_for_an_unfinished_session():
    """#1402: a session that ended without finish after rejected finish calls says why in its summary."""
    call = lambda name, ok=True, **extra: dict(type='tool-call', request_id='request-1', name=name, ok=ok, bytes=1, **extra)  # noqa: E731
    rows = [call('read_file', False, error_kind='refused', error='no such file: notes.txt'),
            *[call('run_workbench', False, error_kind='nonzero-exit', error='exit code 1') for _ in range(20)],
            call('write_file'),
            call('finish', False, error_kind='submission-rejected', error='1 of 1 submissions rejected; first 01: ' + 'x' * 400),
            dict(type='continuation-note', request_id='request-2', count=1),
            call('finish', False, error_kind='Not A Code', error=7),
            dict(type='continuation-note', request_id='request-3', count=2),
            dict(type='host-end', reason='ended-without-finish', ok=False)]
    summary = runtime.telemetry(rows)
    assert summary['tool_calls']['failed'] == 23 and summary['host_end'] == dict(reason='ended-without-finish', ok=False)
    failures = summary['tool_failures']
    assert len(failures) == runtime.MAX_TOOL_FAILURES
    assert [row['name'] for row in failures[-2:]] == ['finish', 'finish']
    assert failures[-2]['kind'] == 'submission-rejected' and len(failures[-2]['error']) == runtime.TOOL_FAILURE_CHARS
    assert failures[-1] == dict(request_id='request-1', name='finish', kind='unclassified', error=None)
    assert summary['finish_diagnostics'] == dict(calls=2, rejected=2, continuation_notes=2)
    clean = runtime.telemetry([call('finish'), dict(type='host-end', reason='finished', ok=True)])
    assert clean['tool_failures'] == [] and clean['finish_diagnostics'] == dict(calls=1, rejected=0, continuation_notes=0)


@native
def test_an_upstream_429_retry_is_counted_and_recovers_through_the_real_proxy_and_sandbox(tmp_path, world):
    repo, trace = world
    with StandIn(mode='rate-limit-once') as stand_in:
        broker, config = session_config(tmp_path, stand_in.url)
        try:
            record = run_session(repo, trace, config)
            spent = Decimal(broker.ledger.status()['tracked_spend'])
        finally:
            broker.shutdown()
    life = record['manifest']['lifecycle']
    assert life['state'] == 'sealed' and life['survivors'] == [] and record['published_after'] == 'v1'
    assert provider_statuses(broker) == [429, 200, 200, 200]
    assert spent == Decimal('0.0036')
    assert stand_in.requests[0]['body'] == stand_in.requests[1]['body']
    log = repo.state/'sessions'/record['manifest']['id']
    telemetry = shadow.telemetry(events(log))
    assert telemetry['requests'] == 4 and telemetry['host_end'] == dict(reason='finished', ok=True)
    assert len([e for e in events(log) if e.get('retry')]) == 1


@native
def test_an_upstream_retry_veto_survives_the_real_proxy(tmp_path, world):
    repo, trace = world
    with StandIn(mode='rate-limit-veto') as stand_in:
        broker, config = session_config(tmp_path, stand_in.url)
        try:
            record = run_session(repo, trace, config)
        finally:
            broker.shutdown()
    life = record['manifest']['lifecycle']
    assert life['state'] == 'sealed' and life['stopped'] == 'provider-error' and life['survivors'] == [] and record['published_after'] == 'v0'
    assert len(stand_in.requests) == 1
    assert provider_statuses(broker) == [429]
    assert broker.ledger.status()['tracked_spend'] == '0'
    log = repo.state/'sessions'/record['manifest']['id']
    assert not [e for e in events(log) if e.get('retry')]


@native
@pytest.mark.parametrize('revoked', [False, True])
def test_the_shadow_run_stops_on_a_broker_refusal_or_revocation(tmp_path, revoked):
    with StandIn() as stand_in, fixture_broker(tmp_path, stand_in.url, cap='0.000001') as (broker, url):
        if revoked:
            broker.revoke_all()
        code, out, _ = run_cli(tmp_path, url, names=('sd1a1', 'sd1a2'))
    assert code == 0
    reason = 'broker-revoked' if revoked else 'broker-refusal'
    run = json.loads((out/'summary.json').read_text())
    first = json.loads((out/'397'/'sd1a1'/'summary.json').read_text())
    assert (run['stopped'], run['sessions_run'], run['complete']) == (reason, 1, False)
    assert first['host_end']['reason'] == reason and first['published_after'] == 'v0'
    assert len(first['broker_refusals']) == 1
    assert not stand_in.requests and not (out/'397'/'sd1a2').exists()


@native
@pytest.mark.parametrize('file_all', [True, False], ids=['files-every-fact', 'advises-about-unfiled-fact'])
def test_grooming_runs_end_to_end_with_the_stand_in_and_advises_about_unfiled_facts(tmp_path, world, file_all):
    from harness.curator.gate import current

    repo, trace = world
    with StandIn(mode='good' if file_all else 'grooming-unfiled') as stand_in:
        broker, config = session_config(tmp_path, stand_in.url)
        try:
            from dataclasses import replace
            custom_brief = tmp_path/'configured-grooming.md'
            custom_brief.write_text((shadow.HOST_DIR/'grooming.md').read_text() + '\nConfigured brief marker.\n')
            config = replace(config, grooming_brief=custom_brief)
            admission = run_session(repo, trace, config, session_id='admission')
            assert admission['published_after'] == 'v1', admission
            grooming = run_session(repo, trace, config, session_id='grooming', session_kind='hygiene')
        finally:
            broker.shutdown()
    assert grooming['manifest']['lifecycle']['state'] == 'sealed', grooming
    assert [v['status'] for v in grooming['verdicts']] == ['published'], grooming
    assert grooming['published_after'] == 'v2'
    session_brief = (repo.state/'sessions'/'grooming'/'brief.md').read_text()
    assert '### Advisory' in session_brief and '`f1` (active): unfiled' in session_brief
    if not file_all:
        assert repo.articles() == []
        assert repo.facts()[0]['tags'] == ['unfiled']
        return
    stored_brief = repo.state/'sessions'/'grooming'/'grooming.md'
    assert 'Configured brief marker.' in stored_brief.read_text()
    assert hashlib.sha256(stored_brief.read_bytes()).hexdigest() == grooming['manifest']['pinned']['grooming_sha256']
    facts = {f['id']: f for f in repo.facts() if current(f)}
    articles = [a for a in repo.articles() if current(a)]
    assert facts.keys() == {f for a in articles for claim in a['body'] for f in claim['facts']}
    assert articles[0]['last_confirmed'] == facts['f1']['seen']
    assert repo.provenance()['last_admission']['citations'] == facts['f1']['citations']
    messages = [m for request in stand_in.requests for m in request['body']['messages']]
    assert any('Hygiene instructions' in str(m) for m in messages if m['role'] == 'tool')
    assert any('grooming_boundary_frames' in str(m) for m in messages if m['role'] == 'tool')


@native
def test_a_text_only_hygiene_pass_completes_within_eight_requests_and_publishes_a_valid_snapshot(tmp_path, monkeypatch):
    from dataclasses import replace

    from tests import curator_stand_in
    from tests.curator_trace import record_package

    original = curator_stand_in.script

    def script(messages, attack=None, *, unfiled=False):
        if not any('Session kind: hygiene.' in curator_stand_in._text(m) for m in messages if m.get('role') == 'user'):
            return original(messages, attack, unfiled=unfiled)
        turns = sum(1 for message in messages if message.get('role') == 'assistant')
        if turns == 0:
            return [('read_file', {'path': 'brief.md'}), ('read_file', {'path': 'knowledge/index.md'})]
        if turns < 4:
            return [('read_file', {'path': 'knowledge/index.md'})]
        tools = '\n'.join(curator_stand_in._text(m) for m in messages if m.get('role') == 'tool')
        version = re.search(r'Published knowledge: `(v[0-9]+)`', tools).group(1)

        def submission(summary, base=version):
            body = dict(schema='curator-submission/5', base_version=base, summary=summary,
                        changes=[dict(op='retag', assignments={'f1': ['unfiled']})])
            return ('write_file', {'path': 'submissions/hygiene/submission.json', 'content': json.dumps(body)})
        if turns == 4:  # request 5: the read is refused, the write and validation are not
            return [('read_file', {'path': 'knowledge/index.md'}), submission('stand-in hygiene'),
                    ('validate_submission', {'submission': 'hygiene'})]
        if turns == 5:  # replacing the validated submission makes the earlier validation stale
            return [submission('stand-in hygiene, wrong base', base='v91'), ('finish', {'summary': 'check replacement'})]
        if turns == 6:
            return [('validate_submission', {'submission': 'hygiene'})]
        return [submission('stand-in hygiene, repaired'),
                ('finish', {'summary': 'stand-in hygiene done'})] if turns == 7 else None

    monkeypatch.setattr(curator_stand_in, 'script', script)
    repo = Repository(tmp_path/'knowledge', 'testgame')
    trace_dir = make_long_session(tmp_path/'evidence', 's1', steps=2, actors=('actor-1',))
    record_package(trace_dir, labels=dict(world='camp', lineage='main'),
                   context={'ruleset': 'standard'})
    trace = [trace_dir]
    with StandIn() as stand_in:
        broker, config = session_config(tmp_path, stand_in.url)
        try:
            assert run_session(repo, trace, config, session_id='admission')['published_after'] == 'v1'
        finally:
            broker.shutdown()
        assert repo.facts('v1')[0]['scope']['ruleset'] == 'standard'
        before = len(stand_in.requests)
        broker, config = session_config(tmp_path, stand_in.url, max_requests=8, max_context_images=0, text_only=True)
        try:
            config = replace(config, grooming_brief=shadow.HOST_DIR/'grooming.md')
            hygiene = run_session(repo, trace, config, session_id='hygiene', session_kind='hygiene')
        finally:
            broker.shutdown()
    log = repo.state/'sessions'/'hygiene'
    assert hygiene['manifest']['lifecycle']['state'] == 'sealed', (hygiene, (log/'host-output.log').read_text())
    assert [v['status'] for v in hygiene['verdicts']] == ['published'] and hygiene['published_after'] == 'v2'
    requests = [r for r in events(log) if r['type'] == 'request-end']
    assert len(requests) == 8
    sent = [r['body'] for r in stand_in.requests[before:]]
    assert len(sent) == 8
    first = sent[0]
    assert 'Hygiene instructions' in curator_stand_in._text(first['messages'][0])  # grooming.md is pre-loaded
    assert 'view_frame' not in json.dumps(first)
    assert sorted(t['function']['name'] for t in first['tools']) == [
        'finish', 'list_dir', 'read_file', 'run_workbench', 'validate_submission', 'write_file']
    assert 'Session kind: hygiene.' in '\n'.join(curator_stand_in._text(m) for m in first['messages'] if m.get('role') == 'user')
    note = lambda index: curator_stand_in._text(sent[index]['messages'][-1])  # noqa: E731
    for index in range(4):  # requests 1 to 4 may still read
        assert note(index).startswith(f'Budget: {index} of 8 requests used') and 'Reading tools are now refused' not in note(index)
    for index in range(4, 8):  # requests 5 to 8 may not
        assert note(index).startswith(f'Budget: {index} of 8 requests used') and 'Reading tools are now refused' in note(index)
    results = lambda index: [curator_stand_in._text(m) for m in sent[index]['messages'] if m.get('role') == 'tool']  # noqa: E731
    assert not any('refused' in text for text in results(4))
    assert any(text.startswith('refused: the budget is nearly spent') for text in results(5))
    assert any('based on v91 but the published version is v1' in text for text in results(6))
    assert len(results(7)) == len(results(6)) + 1  # the explicit check still returns diagnostics
    calls = [r for r in events(log) if r['type'] == 'tool-call']
    assert [(r['request_id'], r['name'], r['ok']) for r in calls[-2:]] == [
        ('request-8', 'write_file', True), ('request-8', 'finish', True)]
    assert repo.facts('v2')[0]['tags'] == ['unfiled']
    assert repo.facts('v2')[0]['scope']['ruleset'] == 'standard'


@native
def test_host_prompt_guides_transition_bracket_closure_and_count_reconciliation(tmp_path, monkeypatch):
    import base64
    import io
    import sqlite3
    from PIL import Image

    from tests import curator_stand_in
    from tests.curator_trace import frame_id, png, record_package

    repo = Repository(tmp_path/'knowledge', 'testgame')
    trace_dir = make_long_session(tmp_path/'evidence', 's1', steps=5, actors=('actor-1',))
    record_package(trace_dir, labels=dict(world='camp', lineage='main'),
                   context={'ruleset': 'standard'})
    f_old, f_pickup, f_activate, f_menu, f_end = (frame_id(step) for step in range(1, 6))
    # Give each step distinct visual pixels: old=off (10,10,10), pickup=(3,3,2), activate=on (255,220,0),
    # later menu=on+aggregate (255,220,8), end=off (10,10,10).
    encoded_pixels = {
        f_old: (10, 10, 10),
        f_pickup: (3, 3, 2),
        f_activate: (255, 220, 0),
        f_menu: (255, 220, 8),
        f_end: (10, 10, 10),
    }
    db = sqlite3.connect(trace_dir/'session.sqlite3')
    for fid, color in encoded_pixels.items():
        data = png(color)
        (trace_dir/'sources'/f'{fid}.png').write_bytes(data)
        db.execute('UPDATE sources SET metadata=?, bytes=? WHERE id=?',
                   (json.dumps(dict(source_id=fid, sha256=hashlib.sha256(data).hexdigest())), len(data), fid))
    db.commit()
    db.close()

    seen_prompts = []
    decoded_delivered: dict[str, tuple[int, int, int]] = {}

    def _decode_delivered_frames(messages: list[dict]) -> dict[str, tuple[int, int, int]]:
        found: dict[str, tuple[int, int, int]] = {}
        pending_ids: list[str] = []
        for msg in messages:
            if msg.get('role') == 'tool':
                pending_ids.extend(re.findall(r'^frame ([A-Za-z0-9._-]+) \(\d+ bytes\)$',
                                              curator_stand_in._text(msg), flags=re.MULTILINE))
                continue
            content = msg.get('content')
            if not isinstance(content, list):
                continue
            urls = [(part.get('image_url') or {}).get('url', '') for part in content
                    if isinstance(part, dict) and part.get('type') == 'image_url']
            if urls:
                assert len(urls) == len(pending_ids), (pending_ids, len(urls))
                for fid, url in zip(pending_ids, urls, strict=True):
                    raw = base64.b64decode(url.split(',', 1)[1])
                    with Image.open(io.BytesIO(raw)) as img:
                        found[fid] = img.convert('RGB').getpixel((0, 0))
                pending_ids.clear()
        assert not pending_ids, pending_ids
        return found

    def script(messages, attack=None, *, unfiled=False):
        if not seen_prompts:
            seen_prompts.extend(curator_stand_in._text(m) for m in messages if m.get('role') == 'system')
        turns = sum(1 for message in messages if message.get('role') == 'assistant')
        is_second = any('Published knowledge: `v1`' in curator_stand_in._text(m)
                        for m in messages if m.get('role') in ('user', 'tool'))
        if not is_second:
            if turns == 0:
                return [('read_file', {'path': 'brief.md'})]
            if turns == 1:
                sub = dict(schema='curator-submission/5', base_version='v0', summary='initial state',
                           changes=[dict(op='add_fact', fact=dict(
                               schema='curator-fact/8', record='fact', id='lamp-off', statement_kind='state',
                               state_key='lamp-power', binds=['world'], tags=['power'],
                               text='The lamp is off at the bench.', scope={}, links=[], citations=[f_old]))])
                return [('write_file', {'path': 'submissions/01/submission.json', 'content': json.dumps(sub)}),
                        ('validate_submission', {'submission': '01'})]
            return [('finish', {'summary': 'seeded v1'})] if turns == 2 else None
        if turns == 0:
            return [('read_file', {'path': 'brief.md'}), ('read_file', {'path': 'knowledge/index.md'})]
        if turns == 1:
            return [('view_frame', {'frames': [f_pickup, f_activate, f_menu]})]
        if turns == 2:
            delivered = _decode_delivered_frames(messages)
            decoded_delivered.update(delivered)
            # Derive the earliest active transition frame and reconciled counts from the actual delivered PNG bytes.
            on_frames = [fid for fid in (f_pickup, f_activate, f_menu)
                         if fid in delivered and delivered[fid][:2] == (255, 220)]
            assert len(on_frames) == 2, delivered
            pickup_counts = delivered[f_pickup]
            aggregate = delivered[f_menu][2]
            assert sum(pickup_counts) == aggregate, (pickup_counts, aggregate)
            sub = dict(schema='curator-submission/5', base_version='v1',
                       summary='align transition bracket and reconcile container counts',
                       changes=[
                           dict(op='supersede_fact', ids=['lamp-off'], reason_kind='changed', fact=dict(
                               schema='curator-fact/8', record='fact', id='lamp-on', statement_kind='state',
                               state_key='lamp-power', tags=['power'],
                               text='The lamp is active at the bench.', links=[], citations=on_frames)),
                           dict(op='add_fact', fact=dict(
                               schema='curator-fact/8', record='fact', id='storage-rations-count',
                               statement_kind='observation', binds=['world'], tags=['storage'],
                               text=(f'Collected {pickup_counts[0]}, {pickup_counts[1]}, and {pickup_counts[2]} '
                                     f'rations across three lockers, matching the {aggregate} total shown.'),
                               scope={}, links=[], citations=[f_pickup, f_menu])),
                       ])
            return [('write_file', {'path': 'submissions/02/submission.json', 'content': json.dumps(sub)}),
                    ('validate_submission', {'submission': '02'})]
        return [('finish', {'summary': 'published aligned transition and reconciled count'})] if turns == 3 else None

    monkeypatch.setattr(curator_stand_in, 'script', script)
    with StandIn() as stand_in:
        broker, config = session_config(tmp_path, stand_in.url)
        try:
            assert run_session(repo, [trace_dir], config, session_id='w1',
                               window=Window('s1', 'actor-1', 1, 1))['published_after'] == 'v1'
        finally:
            broker.shutdown()
        broker, config = session_config(tmp_path, stand_in.url)
        try:
            second = run_session(repo, [trace_dir], config, session_id='w2', window=Window('s1', 'actor-1', 2, 5))
        finally:
            broker.shutdown()
    assert second['manifest']['lifecycle']['state'] == 'sealed'
    assert [v['status'] for v in second['verdicts']] == ['published'] and second['published_after'] == 'v2'
    system_prompt = '\n'.join(seen_prompts)
    assert 'inspect every intervening in-window framed step' in system_prompt
    assert 'reconcile itemized' in system_prompt and 'aggregate total' in system_prompt
    # Verify the real curator host actually delivered all three requested frames in its tool result.
    log_events = events(repo.state/'sessions'/'w2')
    view_events = [e for e in log_events if e.get('type') == 'tool-call' and e.get('name') == 'view_frame']
    assert view_events and view_events[0].get('ok') is True
    assert view_events[0].get('appended_frames') == [f_pickup, f_activate, f_menu]
    assert decoded_delivered == {f_pickup: (3, 3, 2), f_activate: (255, 220, 0), f_menu: (255, 220, 8)}
    rows = {row['id']: row for row in repo.facts('v2')}
    assert rows['lamp-off']['valid_to']['step'] == 3
    assert rows['lamp-on']['valid_from']['step'] == 3 and rows['lamp-on']['scope']['ruleset'] == 'standard'
    assert rows['lamp-on']['citations'] == [f_activate, f_menu]
    assert rows['lamp-on']['text'] == 'The lamp is active at the bench.'
    assert rows['storage-rations-count']['citations'] == [f_pickup, f_menu]
    assert '3, 3, and 2' in rows['storage-rations-count']['text'] and '8 total' in rows['storage-rations-count']['text']
    assert rows['storage-rations-count']['scope']['ruleset'] == 'standard'
    assert json.loads(repo._show('v2', 'knowledge.json'))['schema'] == 'curator-knowledge/7'


# ---------------------------------------------------------------- live hygiene over a bounded trailing slice (#1280)
def live_hygiene_world(tmp_path):
    """One admission published twice across a handoff: v1 cites a source the trailing slice does not stage,
    v2 cites two it does, one of which is evicted afterwards.

    Operations 1 to 3 are actor-1's and 4 to 6 actor-2's. With a ceiling of 5, hygiene asks for 2 to 6 and
    stages actor-2's 4 to 6, so the cited source of operation 2 is before the slice."""
    from harness.curator.gate import gate
    from harness.curator.runner import LiveReader, Settings
    from harness.curator.window import positions
    from harness.trace.projection import project
    from tests.test_trace_snapshot import prepare_actor
    from tests.test_trace_stores import Run

    run = Run(tmp_path)
    sources = {}
    for number in range(1, 7):
        if number == 4:
            run.store.set_actor_stage('actor-1', 'quiescent')
        sources[number] = run.settle('actor-1' if number <= 3 else 'actor-2', frame=True)[2]
    prepare_actor(run, 'actor-1', operations=3)
    log = prepare_actor(run, 'actor-2', operations=6)/'host.jsonl'
    log.write_text(''.join(line for line in log.read_text().splitlines(keepends=True)
                           if not re.search(r'"c[1-3]"', line)))
    directory = tmp_path/'runner'
    (directory/'snapshots').mkdir(parents=True)
    reader = LiveReader(run.directory, directory, Settings(trigger_steps=5, ceiling_steps=5))
    read = reader(0, 5)
    repo = Repository(tmp_path/'knowledge'/'live', 'cdda')
    repo.ensure()

    def fact(identity, *numbers):
        return dict(op='add_fact', fact=dict(
            schema='curator-fact/8', record='fact', id=identity, statement_kind='observation', tags=['control'],
            text=f'statement {identity}', scope={}, links=[], citations=[sources[n] for n in numbers],
            subject='one subject'))

    for actor, first, last, changes in (('actor-1', 1, 3, [fact('early', 2)]),
                                        ('actor-2', 4, 6, [fact('late', 6), fact('evicted-later', 5)])):
        parent = tmp_path/f'admission-{actor}'
        parent.mkdir()
        staged = reader.stage(read, Window(run.directory.name, actor, first, last), parent)
        out = parent/'trace'
        frames = positions(out, project([staged.directory], out), repo.provenance()['frames'])
        submission = parent/'submission'
        submission.mkdir()
        (submission/'submission.json').write_text(json.dumps(dict(
            schema='curator-submission/5', base_version=repo.published(), summary=actor, changes=changes)))
        verdict = gate(repo, submission, session_id=actor, window_frames=frames, session_kind='admission',
                       coverage=dict(schema='curator-coverage/2', session=run.directory.name, actor=actor,
                                     last_step=last))
        assert verdict['status'] == 'published', verdict
    run.evict(sources[5])
    assert repo.provenance()['last_admission']['citations'] == sorted(sources[n] for n in (2, 5, 6))
    return run, reader, read, repo, directory, sources


def live_hygiene_config(tmp_path, upstream):
    from tools.curator_host import live_runner

    path = tmp_path/'runner.json'
    path.write_text(json.dumps(dict(
        schema='curator-runner-config/5', arm='terra', knowledge_root=str(tmp_path/'knowledge'/'live'),
        upstream=upstream, service_tier='default', trigger_steps=5, ceiling_steps=5,
        host=dict(max_output_tokens=4096, request_timeout_seconds=30),
        hygiene=dict(max_requests=8, wall_seconds=90))))
    return live_runner.read_config(path, tmp_path)


@native
def test_live_hygiene_merges_a_fact_cited_before_the_staged_slice(tmp_path, monkeypatch):
    from harness.curator.gate import current, gate
    from tests import curator_stand_in
    from tools.curator_host import live_runner

    _require_curator_host()
    run, reader, read, repo, directory, sources = live_hygiene_world(tmp_path)
    before, cursors = repo.provenance(), reader.model.cursors()
    coverage = json.loads(repo.snapshot(repo.published())['coverage.json'])

    def script(messages, attack=None, *, unfiled=False):
        turns = sum(1 for message in messages if message.get('role') == 'assistant')
        if turns == 0:
            return [('read_file', {'path': 'brief.md'}), ('read_file', {'path': 'trace/manifest.json'})]
        if turns == 1:
            merged = dict(schema='curator-fact/8', record='fact', id='merged', statement_kind='observation',
                          tags=['control'], text='one statement', scope={}, links=[], citations=[],
                          subject='one subject')
            body = dict(schema='curator-submission/5', base_version='v2', summary='merge', changes=[
                dict(op='supersede_fact', ids=['early', 'late'], reason_kind='restated', fact=merged)])
            return [('write_file', {'path': 'submissions/merge/submission.json', 'content': json.dumps(body)}),
                    ('validate_submission', {'submission': 'merge'})]
        return [('finish', {'summary': 'merged'})] if turns == 2 else None

    monkeypatch.setattr(curator_stand_in, 'script', script)
    with StandIn() as stand_in:
        config = live_hygiene_config(tmp_path, stand_in.url)
        model = live_runner.session_host_configuration(config, PRICES, text_only=True, max_requests=8,
                                                       wall_seconds=90, max_output_tokens=4096)
        broker = start_broker(tmp_path, stand_in.url, model_config=model)
        try:
            url = broker.issue_token('curator', 'shadow-test', actor_id='hygiene-1')['base_url']
            sessions = live_runner.Sessions(directory, config, repo, url, reader=reader)
            outcome = sessions.hygiene(read, 'hygiene-1')
        finally:
            broker.shutdown()
            run.store.connection.close()
    assert outcome.state == 'sealed', outcome
    assert [v['status'] for v in outcome.verdicts] == ['published'], outcome
    assert len(stand_in.requests) == 3

    record = repo.state/'sessions'/outcome.session_id
    brief = (record/'brief.md').read_text()
    assert 'bounded trailing slice of the last admission, for actor `actor-2` (canonical `seq` 4 to 6)' in brief
    tool_messages = [curator_stand_in._text(m) for m in stand_in.requests[-1]['body']['messages']
                     if m.get('role') == 'tool']
    manifest_text = next(text for text in tool_messages if '"staged_slice"' in text)
    manifest = json.loads(manifest_text)
    assert manifest['staged_slice'] == dict(session=run.directory.name, actor='actor-2', first=4, last=6)
    assert manifest['grooming_unavailable_citations'] == [sources[5]]

    merged = next(f for f in repo.facts() if f['id'] == 'merged' and current(f))
    assert sorted(merged['citations']) == sorted([sources[2], sources[6]])
    assert repo.provenance()['last_admission'] == before['last_admission']
    assert repo.provenance()['frames'][sources[2]] == before['frames'][sources[2]]
    assert json.loads(repo.snapshot(repo.published())['coverage.json']) == coverage
    assert reader.model.cursors() == cursors

    # A new fact gets no authority over the off-slice source from having it in the admission's citations.
    submission = tmp_path/'claim'
    submission.mkdir()
    (submission/'submission.json').write_text(json.dumps(dict(
        schema='curator-submission/5', base_version=repo.published(), summary='claim', changes=[dict(
            op='add_fact', fact=dict(schema='curator-fact/8', record='fact', id='claimed', tags=['control'],
                                     statement_kind='observation', text='claimed', scope={}, links=[],
                                     citations=[sources[2]], subject='another subject'))])))
    in_slice = {sources[6]: before['frames'][sources[6]]}
    verdict = gate(repo, submission, session_id='claim', window_frames=in_slice, coverage=coverage,
                   session_kind='hygiene', session_labels={})
    assert verdict['status'] == 'rejected' and 'outside the trace window' in verdict['diagnostics'][0], verdict


@native
def test_live_hygiene_still_aborts_when_the_projection_loses_an_in_slice_citation(tmp_path, monkeypatch):
    from tools.curator_host import live_runner

    _require_curator_host()
    run, reader, read, repo, directory, sources = live_hygiene_world(tmp_path)
    project = live_runner.project

    def losing(sessions, out):
        manifest = project(sessions, out)
        steps = out/run.directory.name/'actor-2'/'steps.jsonl'
        steps.write_text(''.join(line for line in steps.read_text().splitlines(keepends=True)
                                 if sources[6] not in line))
        (out/'frames'/f'{sources[6]}.png').unlink()
        del manifest['files'][f'frames/{sources[6]}.png']
        return manifest

    monkeypatch.setattr(live_runner, 'project', losing)
    sessions = live_runner.Sessions(directory, live_hygiene_config(tmp_path, 'http://127.0.0.1:9'), repo,
                                    BROKER_URL, reader=reader)
    try:
        outcome = sessions.hygiene(read, 'hygiene-1')
    finally:
        run.store.connection.close()
    assert outcome.state == 'aborted' and not outcome.verdicts
    closed = json.loads((repo.state/'sessions'/outcome.session_id/'close-out.json').read_text())
    error, = closed['manifest']['lifecycle']['errors']
    assert error == f"session: WindowError: last admission citations missing from trace: ['{sources[6]}']"
    assert repo.published() == 'v2'


@native
@pytest.mark.parametrize('case', ['post_tombstone_citation', 'handoff_first_evicted', 'session_first_evicted'])
def test_live_hygiene_handles_evicted_frame_before_later_citation_or_first_op(tmp_path, monkeypatch, case):
    from harness.curator.gate import gate
    from harness.curator.knowledge import Repository
    from harness.curator.runner import LiveReader, Settings
    from harness.curator.window import Window, positions
    from harness.trace.projection import project
    from tests import curator_stand_in
    from tests.test_trace_snapshot import prepare_actor
    from tests.test_trace_stores import Run
    from tools.curator_host import live_runner

    _require_curator_host()
    run = Run(tmp_path)
    sources = {}
    if case == 'post_tombstone_citation':
        for number in range(1, 7):
            sources[number] = run.settle('actor-1', frame=True)[2]
        prepare_actor(run, 'actor-1', operations=6)
        run.evict(sources[5])
        admissions = [('actor-1', 1, 6, 4, [dict(
            op='add_fact', fact=dict(schema='curator-fact/8', record='fact', id='after-gap',
                                     statement_kind='observation', tags=['control'], text='after gap',
                                     scope={}, links=[], citations=[sources[6]], subject='gap'))])]
        expected_slice = dict(session=run.directory.name, actor='actor-1', first=2, last=6)
        expected_coverage_last = 4
    elif case == 'handoff_first_evicted':
        for number in range(1, 7):
            if number == 4:
                run.store.set_actor_stage('actor-1', 'quiescent')
            sources[number] = run.settle('actor-1' if number <= 3 else 'actor-2', frame=True)[2]
        prepare_actor(run, 'actor-1', operations=3)
        log = prepare_actor(run, 'actor-2', operations=6)/'host.jsonl'
        log.write_text(''.join(line for line in log.read_text().splitlines(keepends=True)
                               if not re.search(r'"c[1-3]"', line)))
        run.evict(sources[4])
        admissions = [
            ('actor-1', 1, 3, 3, [dict(
                op='add_fact', fact=dict(schema='curator-fact/8', record='fact', id='early',
                                         statement_kind='observation', tags=['control'], text='early',
                                         scope={}, links=[], citations=[sources[2]], subject='early'))]),
            ('actor-2', 4, 6, 3, [dict(
                op='supersede_fact', ids=['early'], reason_kind='restated',
                fact=dict(schema='curator-fact/8', record='fact', id='early-restated',
                          statement_kind='observation', tags=['control'], text='early restated',
                          scope={}, links=[], citations=[], subject='early'))]),
        ]
        expected_slice = dict(session=run.directory.name, actor='actor-2', first=4, last=4)
        expected_coverage_last = 3
    else:
        (tmp_path/'prior').mkdir()
        prior_run = Run(tmp_path/'prior', session='b' * 32)
        prior_source = prior_run.settle('actor-1', frame=True)[2]
        prepare_actor(prior_run, 'actor-1', operations=1)
        prior_run.store.seal_and_close()
        prior_dir = prior_run.directory.rename(tmp_path/'prior'/'prior-session')
        for number in range(1, 4):
            sources[number] = run.settle('actor-1', frame=True)[2]
        prepare_actor(run, 'actor-1', operations=3)
        run.evict(sources[1])
        admissions = [('actor-1', 1, 3, 0, [dict(
            op='supersede_fact', ids=['prior-fact'], reason_kind='restated',
            fact=dict(schema='curator-fact/8', record='fact', id='prior-restated',
                      statement_kind='observation', tags=['control'], text='prior restated',
                      scope={}, links=[], citations=[], subject='prior'))])]
        expected_slice = dict(session=run.directory.name, actor='actor-1', first=1, last=1)
        expected_coverage_last = 0

    directory = tmp_path/'runner'
    (directory/'snapshots').mkdir(parents=True)
    reader = LiveReader(run.directory, directory, Settings(trigger_steps=5, ceiling_steps=5))
    read = reader(0, 6)
    repo = Repository(tmp_path/'knowledge'/'live', 'cdda')
    repo.ensure()
    if case == 'session_first_evicted':
        out = tmp_path/'prior-trace'
        frames = positions(out, project([prior_dir], out), repo.provenance()['frames'])
        submission = tmp_path/'prior-submission'
        submission.mkdir()
        (submission/'submission.json').write_text(json.dumps(dict(
            schema='curator-submission/5', base_version=repo.published(), summary='prior', changes=[dict(
                op='add_fact', fact=dict(schema='curator-fact/8', record='fact', id='prior-fact',
                                         statement_kind='observation', tags=['control'], text='prior',
                                         scope={}, links=[], citations=[prior_source], subject='prior'))])))
        verdict = gate(repo, submission, session_id='prior', window_frames=frames, session_kind='admission',
                       coverage=dict(schema='curator-coverage/2', session=prior_dir.name,
                                     actor='actor-1', last_step=1))
        assert verdict['status'] == 'published', verdict
    for actor, first, last, verified, changes in admissions:
        parent = tmp_path/f'admission-{actor}'
        parent.mkdir()
        staged = reader.stage(read, Window(run.directory.name, actor, first, last), parent)
        out = parent/'trace'
        frames = positions(out, project([staged.directory], out), repo.provenance()['frames'])
        submission = parent/'submission'
        submission.mkdir()
        (submission/'submission.json').write_text(json.dumps(dict(
            schema='curator-submission/5', base_version=repo.published(), summary=actor, changes=changes)))
        verdict = gate(repo, submission, session_id=actor, window_frames=frames, session_kind='admission',
                       coverage=dict(schema='curator-coverage/2', session=run.directory.name, actor=actor,
                                     last_step=verified))
        assert verdict['status'] == 'published', verdict

    def script(messages, attack=None, *, unfiled=False):
        turns = sum(1 for message in messages if message.get('role') == 'assistant')
        if turns == 0:
            return [('read_file', {'path': 'trace/manifest.json'})]
        return [('finish', {'summary': 'nothing needed'})] if turns == 1 else None

    monkeypatch.setattr(curator_stand_in, 'script', script)
    with StandIn() as stand_in:
        config = live_hygiene_config(tmp_path, stand_in.url)
        model = live_runner.session_host_configuration(config, PRICES, text_only=True, max_requests=4,
                                                       wall_seconds=90, max_output_tokens=4096)
        broker = start_broker(tmp_path, stand_in.url, model_config=model)
        try:
            url = broker.issue_token('curator', 'shadow-test', actor_id='hygiene-1')['base_url']
            sessions = live_runner.Sessions(directory, config, repo, url, reader=reader)
            outcome = sessions.hygiene(read, 'hygiene-1')
        finally:
            broker.shutdown()
            run.store.connection.close()
    assert outcome.state == 'sealed', outcome
    tool_messages = [curator_stand_in._text(m) for m in stand_in.requests[-1]['body']['messages']
                     if m.get('role') == 'tool']
    manifest_text = next(text for text in tool_messages if '"staged_slice"' in text)
    manifest = json.loads(manifest_text)
    assert manifest['staged_slice'] == expected_slice
    assert json.loads(repo.snapshot(repo.published())['coverage.json'])['last_step'] == expected_coverage_last


def _prompt_example(title):
    prompt = (shadow.HOST_DIR/'prompt.md').read_text()
    example = re.search(rf'^{re.escape(title)}:\n\n```json\n(.*?)\n```$', prompt, re.M | re.S)
    assert example is not None, title
    return json.loads(example[1])


def _absence_world(tmp_path):
    trace_id = '0f1e2d3c4b5a69788796a5b4c3d2e1f0'
    frames = {f'{trace_id}-{step}': dict(session='yard', actor='actor-1', step=step, order=[1, 1, step])
              for step in (1, 5, 9)}
    labels = {trace_id: dict(name='yard', world='fixture-world', session_ordinal=1, lineage='a' * 40,
                                     parent_checkpoint_sha256=None)}
    reservations = check.empty_reservations()
    empty = check.Candidate('v0', [], dict(frames={}, **reservations), reservations)

    def evaluate(data, base, session_id, window_frames, session_labels):
        return check.evaluate(
            dict(data, base_version=base.version), base_records=base.records,
            base_provenance=base.provenance, game='fixture', base_version=base.version,
            reserved_ids={row['id'] for row in base.records}, reserved_sessions=base.reservations,
            session_id=session_id, window_frames=window_frames, session_kind='admission',
            session_labels=session_labels, declared_axes=check.declared_axes(base.provenance, session_labels))

    seed = dict(schema=check.SUBMISSION, base_version='v0', summary='Record lamp', changes=[dict(
        op='add_fact', fact=dict(schema=check.FACT, record='fact', id='yard-lamp-lit', statement_kind='state',
                                 state_key='yard-lamp', binds=['world'], text='The yard lamp is lit.', tags=['yard'],
                                 scope={}, links=[], citations=[f'{trace_id}-5']))])
    base, errors = evaluate(seed, empty, 'seed-yard', {f'{trace_id}-5': frames[f'{trace_id}-5']}, labels)
    assert base is not None, errors
    return trace_id, frames, labels, base, evaluate


def test_the_prompt_absence_example_ends_the_stale_reading_and_frees_the_key(tmp_path):
    example = _prompt_example('Example submission (end an unbracketed stale reading by `absence`, then record its replacement)')
    trace_id, frames, labels, base, evaluate = _absence_world(tmp_path)
    later = f'{trace_id}-9'
    # Same-submission reuse of the key after `ended/absence` passes the gate.
    candidate, errors = evaluate(example, base, 'end-lamp', {later: frames[later]}, labels)
    assert candidate is not None, errors
    states = {row['id']: row['lifecycle_state'] for row in candidate.records}
    assert states == {'yard-lamp-lit': 'ended', 'yard-lamp-dark': 'active'}

    # Subsequent-submission reuse: retire alone, then add the new reading afterwards.
    retire_only = dict(example, changes=example['changes'][:1])
    ended, errors = evaluate(retire_only, base, 'end-lamp', {later: frames[later]}, labels)
    assert ended is not None, errors
    follow = dict(example, changes=example['changes'][1:])
    candidate, errors = evaluate(follow, ended, 'end-lamp-2', {later: frames[later]}, labels)
    assert candidate is not None, errors


@pytest.mark.parametrize('end_frame,window,expected_fragment', [
    ('1', 'earlier', 'must be after seen'),
    ('9', 'missing', 'outside the trace window'),
])
def test_absence_retirement_without_later_evidence_is_refused(tmp_path, end_frame, window, expected_fragment):
    example = _prompt_example('Example submission (end an unbracketed stale reading by `absence`, then record its replacement)')
    trace_id, frames, labels, base, evaluate = _absence_world(tmp_path)
    retire = dict(example['changes'][0], end_citations=[f'{trace_id}-{end_frame}'])
    rejected, errors = evaluate(dict(example, changes=[retire]), base, 'end-lamp',
                                {} if window == 'missing' else {f'{trace_id}-1': frames[f'{trace_id}-1']}, labels)
    assert rejected is None and any(expected_fragment in err for err in errors), errors


def test_the_prompt_hint_resolution_example_is_valid_and_malformed_rows_are_refused(tmp_path):
    prompt = (shadow.HOST_DIR/'prompt.md').read_text()
    match = re.search(r'^Example `resolutions/hint-resolutions.json`.*?```json\n(.*?)\n```$', prompt, re.M | re.S)
    assert match is not None
    document = json.loads(match[1])
    directory = tmp_path/'resolutions'
    directory.mkdir()
    (directory/'hint-resolutions.json').write_text(match[1])
    refused = []
    proposals = hint_resolutions.collect(directory, refused)
    assert refused == [] and {row['outcome'] for row in proposals} == {'incorporated', 'duplicate', 'unsupported', 'deferred'}
    validator = hint_resolutions._validator('hint-resolution', 'proposal')
    assert all(validator.is_valid(row) for row in document['resolutions'])
    bad = [dict(proposals[0], publication_version=None), dict(proposals[3], fact_ids=['x']), dict(proposals[2], extra=1)]
    assert not any(validator.is_valid(row) for row in bad)
