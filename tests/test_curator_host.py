"""The Pi curator host, its proxy and the shadow runner, end to end with no network and no spend (#454).

A local stand-in streams scripted OpenRouter chat completions. The real Node host runs through the
real model proxy and, on macOS, the real Seatbelt sandbox via `run_session` over a synthetic sealed
trace. The portable tests (runner argument handling, prices) run everywhere; the sandboxed ones are a
native lane and skip off macOS. Missing curator-host Node packages fail explicitly rather than skipping.
"""
from __future__ import annotations

from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

from harness.curator import sandbox
from harness.curator.knowledge import Repository
from harness.curator.proxy import ModelProxy
from harness.curator.session import SessionConfig, run_session
from harness.curator.window import FULL, Window, restrict
from harness.trace.projection import project
from tests.curator_stand_in import StandIn
from tests.curator_trace import make_long_session
from tests.test_curator_sandbox import custodian  # noqa: F401 - the escape suite's real listeners
from tests.test_trace_projection import make_session, make_store
from tools.curator_host import shadow
from tools.curator_host.providers import OPENROUTER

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


def _require_curator_host() -> str:
    assert (shadow.HOST_DIR/'node_modules').is_dir(), INSTALL_HINT
    node = shutil.which('node')
    assert node is not None, 'node is required to run curator host tests'
    return node


def host_config(tmp_path: Path, arm='terra', **override):
    values = dict(effort='medium', max_requests=10, max_output_tokens=4096, request_timeout_seconds=30, wall_seconds=60,
                  max_context_images=4, workbench_timeout_seconds=30, budget_usd=1.0)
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
    proxy = ModelProxy(provider=OPENROUTER, upstream=upstream, key=KEY, prices={shadow.ARMS[arm].model: PRICES[shadow.ARMS[arm].model]},
                       cap_usd=Decimal(cap), ledger=tmp_path/'proxy-ledger.jsonl', max_output_tokens=4096)
    port = proxy.start()
    return proxy, SessionConfig(argv=argv or shadow.host_argv(tools, path), tools=(*tools['roots'], directory), limits=sandbox.Limits(wall_seconds=90),
                                proxy=proxy, proxy_port=port, extra_env=tools['env'],
                                host=shadow.host_identity(tools, config), grooming_brief=shadow.HOST_DIR/'grooming.md')


@pytest.fixture
def world(tmp_path):
    return Repository(tmp_path/'knowledge', 'testgame'), [make_session(tmp_path/'evidence')]


def events(record_dir: Path):
    return shadow._lines(record_dir/'host-output.log')


# ---------------------------------------------------------------- the host through the proxy and the sandbox
def test_shadow_verdict_summary_distinguishes_submissions_and_unresolved_results():
    from tools.curator_host.shadow import verdict_summary
    def result(operation, status, schema='curator-gate/2'):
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
        proxy, config = session_config(tmp_path, stand_in.url)
        try:
            record = run_session(repo, trace, config)
            spent, revoked, breaches = proxy.spent, proxy.revoked, proxy.breaches
        finally:
            proxy.close()
    life = record['manifest']['lifecycle']
    log = repo.state/'sessions'/record['manifest']['id']
    assert life['state'] == 'sealed' and life['returncode'] == 0 and life['stopped'] is None, (life, (log/'host-output.log').read_text())
    # A valid submission reached the gate and was published; the draft was kept.
    assert [v['status'] for v in record['verdicts']] == ['published'] and record['published_after'] == 'v1'
    assert [f['text'] for f in repo.facts('v1')] == ['stand-in statement']
    assert record['drafts']['created'] == ['notes']
    # Every request passed the proxy's allowlist; the provider saw only the proxy's key.
    ledger = shadow._lines(tmp_path/'proxy-ledger.jsonl')
    assert len(ledger) == len(stand_in.requests) == 3
    assert all(not row.get('refused') and row['status'] == 200 and not row['usage_missing'] for row in ledger)
    assert all(request['headers']['authorization'] == f'Bearer {KEY}' for request in stand_in.requests)
    assert spent == Decimal('0.0036') and not revoked and breaches == 0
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
    assert proxy.token not in text and KEY not in text
    for artifact in log.rglob('*'):
        if artifact.is_file():
            assert proxy.token.encode() not in artifact.read_bytes() and KEY.encode() not in artifact.read_bytes()


@native
def test_the_opus_arm_passes_the_same_allowlist_with_anthropic_cache_markers(tmp_path, world):
    repo, trace = world
    with StandIn() as stand_in:
        proxy, config = session_config(tmp_path, stand_in.url, arm='opus')
        try:
            record = run_session(repo, trace, config)
        finally:
            proxy.close()
    assert record['manifest']['lifecycle']['state'] == 'sealed' and record['published_after'] == 'v1'
    ledger = shadow._lines(tmp_path/'proxy-ledger.jsonl')
    assert len(ledger) == len(stand_in.requests) == 3 and all(not row.get('refused') and row['status'] == 200 for row in ledger)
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
        proxy, config = session_config(tmp_path, stand_in.url)
        try:
            record = run_session(repo, trace, config)
        finally:
            proxy.close()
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
        proxy, config = session_config(tmp_path, stand_in.url)
        try:
            record = run_session(repo, trace, config)
        finally:
            proxy.close()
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
        make_session(evidence/shadow.LINEAGES[lineage]['directory']/'computer-sessions', name)
    return evidence


def run_cli(tmp_path, upstream, *extra, names=('sd1a1',), monkeypatch=None, key=KEY, lineage='397'):
    _require_curator_host()
    runtime = tmp_path/'runtime'
    evidence = synthetic_evidence(tmp_path, lineage, names)
    assert monkeypatch is not None
    monkeypatch.setenv(shadow.KEY_VARIABLE, key)
    out = runtime/'curator-shadow'/'dry-run'
    code = shadow.main(['--arm', 'terra', '--lineage', lineage, '--sessions', *names, '--cap-usd', '1', '--upstream', upstream,
                        '--runtime-root', str(runtime), '--evidence-root', str(evidence), '--out', str(out),
                        '--max-output-tokens', '4096', '--wall-seconds', '120', *extra])
    return code, out, runtime


def test_the_runner_refuses_held_out_and_unsampled_names(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(shadow.KEY_VARIABLE, KEY)
    out = tmp_path/'runtime'/'curator-shadow'/'x'
    base = ['--arm', 'terra', '--cap-usd', '1', '--runtime-root', str(tmp_path/'runtime'), '--out', str(out)]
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


@pytest.fixture(autouse=True)
def no_keychain(monkeypatch):
    """The runner falls back to the operator's keychain map; tests never reach a real keychain."""
    seen = []

    def stub(name, *, mapping):
        seen.append(mapping)
        return os.environ.get(name) or None

    monkeypatch.setattr(shadow, 'credential', stub)
    return seen


def test_the_key_map_is_looked_up_under_the_runtime_root(tmp_path, monkeypatch, no_keychain):
    monkeypatch.delenv(shadow.KEY_VARIABLE, raising=False)
    shadow.main(['--arm', 'terra', '--lineage', '397', '--cap-usd', '1', '--runtime-root', str(tmp_path/'rt'),
                 '--out', str(tmp_path/'rt'/'curator-shadow'/'x')])
    assert no_keychain == [tmp_path/'rt'/'credentials.json']


def test_the_runner_needs_the_key_in_its_variable_and_only_loopback_or_openrouter(tmp_path, monkeypatch, capsys):
    base = ['--arm', 'terra', '--lineage', '397', '--cap-usd', '1', '--runtime-root', str(tmp_path/'runtime'),
            '--out', str(tmp_path/'runtime'/'curator-shadow'/'x')]
    monkeypatch.delenv(shadow.KEY_VARIABLE, raising=False)
    assert shadow.main(base) == 2 and shadow.KEY_VARIABLE in capsys.readouterr().err
    monkeypatch.setenv(shadow.KEY_VARIABLE, KEY)
    for upstream in ('https://example.com', 'http://192.168.0.5:80', 'http://127.0.0.1.evil.example:80'):
        assert shadow.main([*base, '--upstream', upstream]) == 2
        assert 'upstream' in capsys.readouterr().err
    assert shadow.main([*base[:-1], str(tmp_path/'elsewhere')]) == 2 and 'inside' in capsys.readouterr().err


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
    for needed in ('curator-submission/4', 'curator-fact/7', 'add_fact', 'supersede_fact', 'narrow_fact',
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
    for needed in ('`subject`', '`text`', '`seen`', '`last_confirmed`', 'retire_fact',
                   'add_article', 'revise_article', 'retire_article', 'grooming.md', 'hypotheses'):
        assert needed in prompt, needed
    for path in ('knowledge/coverage.json', 'knowledge/provenance.json', 'grooming.md'):
        assert f'| `{path}` |' in prompt, path
    for brief in ('prompt.md', 'grooming.md'):
        assert not re.search(r'\b(places?|goods|items?|hazards?)\b', (shadow.HOST_DIR/brief).read_text().lower()), brief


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


def test_long_prompt_prices_bound_reservation_and_fallback_without_repricing_reported_cost(tmp_path):
    model = 'openai/gpt-6.1-terra'
    price = PRICES[model]
    usage = dict(prompt_tokens=280000, completion_tokens=16384)
    response = json.dumps(dict(usage=usage)).encode()
    fallback = OPENROUTER.cost(price, usage, response)
    standard_long_charge = (280000 * Decimal(2) + 16384 * Decimal('7.5')) / Decimal(1000000)
    assert fallback == Decimal('0.82288') >= standard_long_charge == Decimal('0.68288')
    for prompt, expected in [(271999, '0.42191875'), (272000, '0.80288')]:
        use = dict(usage, prompt_tokens=prompt)
        assert OPENROUTER.cost(price, use, json.dumps(dict(usage=use)).encode()) == Decimal(expected)
        assert price.reservation(prompt, 16384) == Decimal(expected)
    proxy = ModelProxy(provider=OPENROUTER, upstream='http://127.0.0.1:1', key=KEY, prices=PRICES,
                       cap_usd=Decimal(2), ledger=tmp_path/'ledger.jsonl', max_output_tokens=16384)
    request = json.dumps(dict(messages=[dict(role='user', content='x' * 280000)])).encode()
    assert proxy._reserve(model, request, 16384) >= fallback
    # Reported actual fees remain authoritative, even for a base-tier response.
    assert OPENROUTER.cost(price, usage, json.dumps(dict(usage=dict(usage, cost=0.01))).encode()) == Decimal('0.01')


def test_both_arms_configure_a_host_the_proxy_allows():
    for arm in shadow.ARMS.values():
        config = shadow.host_configuration(arm, PRICES, effort=arm.effort, max_requests=5, max_output_tokens=4096,
                                           request_timeout_seconds=30, wall_seconds=60, max_context_images=4,
                                           workbench_timeout_seconds=30, budget_usd=1.0)
        assert config['model']['compat']['maxTokensField'] == 'max_completion_tokens'
        assert config['model']['compat']['openRouterRouting']['only'] == [arm.provider]
        script = ("import {validateConfiguration} from './host.mjs';"
                  "validateConfiguration(JSON.parse(process.argv[1]));console.log('valid')")
        node = _require_curator_host()
        done = subprocess.run([node, '--input-type=module', '-e', script, json.dumps(config)], cwd=shadow.HOST_DIR,
                              capture_output=True, text=True)
        assert done.stdout.strip() == 'valid', done.stderr


@pytest.mark.parametrize('override, provider', [({}, 'openai/flex'), (dict(provider='openai'), 'openai')])
def test_terra_flex_provider_can_be_overridden(tmp_path, override, provider):
    config, _, _ = host_config(tmp_path, service_tier='flex', **override)
    routing = config['model']['compat']['openRouterRouting']
    assert routing['only'] == routing['order'] == [provider]


SUMMARY_FIELDS = {'window', 'coverage', 'schema', 'kind', 'arm', 'model', 'effort', 'lineage', 'trace_session', 'memory', 'cap_usd', 'started_wall',
                  'run_state', 'wall_seconds', 'cost_usd', 'proxy', 'stopped_by_cap', 'session_id', 'record', 'session_state',
                  'sandbox', 'errors', 'refused', 'submissions', 'accepted', 'rejected', 'unresolved', 'verdicts', 'drafts', 'published_after',
                  'requests', 'time_to_first_request_seconds', 'first_request_prompt_tokens', 'requested_service_tier', 'applied_service_tiers',
                  'tokens', 'host_reported_cost_usd', 'escalation_reason',
                  'tool_calls', 'host_end', 'model_status', 'host_budget_usd', 'published_before', 'session_kind'}


@native
def test_a_dry_run_writes_a_complete_summary_per_session_and_per_run(tmp_path, monkeypatch):
    with StandIn() as stand_in:
        code, out, runtime = run_cli(tmp_path, stand_in.url, monkeypatch=monkeypatch)
    assert code == 0
    session = json.loads((out/'397'/'sd1a1'/'summary.json').read_text())
    assert set(session) == SUMMARY_FIELDS, set(session) ^ SUMMARY_FIELDS
    assert session['schema'] == 'curator-shadow/2' and session['kind'] == 'session' and session['session_state'] == 'sealed'
    assert session['escalation_reason'] is None
    assert session['cost_usd'] == '0.0036' and session['requests'] == 3 and session['first_request_prompt_tokens'] == 1000
    assert session['tokens'] == dict(prompt=3300, completion=120, cached=1600, cache_write=0, reasoning=30)
    proxy = dict(session['proxy'])
    assert Decimal(proxy.pop('pending_reserved_usd')) == 0
    assert Decimal(proxy.pop('max_reserved_usd')) > 0 and proxy.pop('charged_usd') == '0.0036'
    assert proxy == dict(revoked=False, breaches=0, entries=3, refusals=0, refusal_reasons=[], forwarded=3,
                         cap_refused=False, usage_missing=0, settled=True, unsettled_requests=0, receipt_error=None)
    closure = json.loads((out/'397/sd1a1/proxy-close.json').read_text())
    assert closure['schema'] == 'curator-proxy-close/1' and closure['settled']
    assert closure['spent_snapshot_usd'] == session['cost_usd']
    assert session['stopped_by_cap'] is False and session['submissions'] == 1 and (session['accepted'], session['rejected']) == (1, 0)
    assert session['verdicts'][0]['status'] == 'published' and session['drafts']['created'] == ['notes']
    assert session['tool_calls']['by_name']['write_file'] == 2 and session['tool_calls']['failed'] == 1
    assert session['time_to_first_request_seconds'] > 0 and session['host_end'] == dict(reason='finished', ok=True)
    assert session['memory']['passed'] is False and Path(session['record']).is_dir()
    run = json.loads((out/'summary.json').read_text())
    assert run['schema'] == 'curator-shadow/2' and run['kind'] == 'run' and run['complete'] is True and run['stopped'] is None
    assert run['total_cost_usd'] == '0.0036' and run['published_version'] == 'v1' and run['sessions_run'] == 1
    # Each run has its own fresh repository, named by its output directory.
    assert (runtime/'knowledge'/'shadow-454'/'dry-run'/'terra'/'397'/'cdda').is_dir()
    assert json.loads((out/'397'/'sd1a1'/'summary.json').read_text())['published_before'] == 'v0'
    assert KEY not in ''.join(p.read_text(errors='replace') for p in out.rglob('*') if p.is_file())
    assert [r['status'] for r in shadow._lines(out/'397'/'sd1a1'/'proxy-ledger.jsonl')] == [200, 200, 200]


def run_windows(tmp_path, upstream, windows, monkeypatch, *extra, out_name='windows', steps=12, lineage='397', session='sd1a1'):
    runtime = tmp_path/'runtime'
    evidence = tmp_path/'evidence'
    if not (evidence/shadow.LINEAGES[lineage]['directory']).exists():
        make_long_session(evidence/shadow.LINEAGES[lineage]['directory']/'computer-sessions', session, steps=steps)
    monkeypatch.setenv(shadow.KEY_VARIABLE, KEY)
    listing = tmp_path/'windows.json'
    listing.write_text(json.dumps(windows))
    out = runtime/'curator-shadow'/out_name
    code = shadow.main(['--arm', 'terra', '--lineage', lineage, '--windows-file', str(listing), '--cap-usd', '1',
                        '--upstream', upstream, '--runtime-root', str(runtime), '--evidence-root', str(evidence),
                        '--out', str(out), '--max-output-tokens', '4096', '--wall-seconds', '120', *extra])
    return code, out, runtime


@native
def test_a_window_run_goes_through_the_stand_in_one_window_after_another_on_one_repository(tmp_path, monkeypatch):
    windows = [dict(session='sd1a1', actor='001', first=1, last=4),
               dict(session='sd1a1', actor='001', first=5, last=8)]
    with StandIn() as stand_in:
        code, out, runtime = run_windows(tmp_path, stand_in.url, windows, monkeypatch)
    assert code == 0
    first = json.loads((out/'397'/'sd1a1-001-1-4'/'summary.json').read_text())
    second = json.loads((out/'397'/'sd1a1-001-5-8'/'summary.json').read_text())
    assert first['window'] == dict(session='sd1a1', actor='001', first=1, last=4)
    assert first['session_state'] == 'sealed' and (first['accepted'], first['rejected']) == (1, 0)
    assert first['coverage'] == dict(schema='curator-coverage/2', session='sd1a1', actor='001', last_step=4)
    assert first['published_before'] == 'v0' and second['published_before'] == 'v1'  # the store as the last left it
    assert second['coverage']['last_step'] == 8
    assert (second['accepted'], second['rejected']) == (0, 1)  # the stand-in repeats its fact id: the gate refuses it
    for summary in (first, second):
        assert summary['cost_usd'] == '0.0036' and summary['wall_seconds'] > 0 and summary['memory']['passed'] is False
    run = json.loads((out/'summary.json').read_text())
    assert run['complete'] is True and run['sessions_planned'] == ['sd1a1-001-1-4', 'sd1a1-001-5-8']
    assert run['windows'] == windows
    assert run['windows_sha256'] == shadow.windows_digest([shadow.Window.read(w) for w in windows])
    assert [(s['label'], s['cost_usd'], s['ledger_charged_usd'], s['stopped_by_cap']) for s in run['sessions']] == [
        ('sd1a1-001-1-4', '0.0036', '0.0036', False), ('sd1a1-001-5-8', '0.0036', '0.0036', False)]
    assert all(s['wall_seconds'] > 0 for s in run['sessions']) and run['total_cost_usd'] == '0.0072'
    prompt = hashlib.sha256((shadow.HOST_DIR/'prompt.md').read_bytes()).hexdigest()
    assert run['host']['prompt_sha256'] == prompt
    for summary in (first, second):
        pinned = json.loads((Path(summary['record'])/'manifest.json').read_text())['pinned']
        assert pinned['host']['prompt_sha256'] == prompt
    repo = Repository(runtime/'knowledge'/'shadow-454'/'windows'/'terra'/'397', 'cdda')
    assert repo.published() == 'v1' and [f['id'] for f in repo.facts()] == ['f1']


def test_windows_are_one_list_written_two_ways_and_selected_with_the_runners_refusals(tmp_path):
    from argparse import Namespace
    plan = Namespace(windows_file=None, window_plan=['sd1a1', '001', '1', '20', '10'], sessions=None)
    windows = shadow.read_windows(plan)
    assert [(w.first, w.last) for w in windows] == [(n * 20 + 1, n * 20 + 20) for n in range(10)]
    listing = tmp_path/'w.json'
    listing.write_text(json.dumps([w.record() for w in windows]))
    assert shadow.read_windows(Namespace(windows_file=str(listing), window_plan=None, sessions=None)) == windows
    assert shadow.windows_digest(windows) == shadow.windows_digest(shadow.read_windows(Namespace(
        windows_file=str(listing), window_plan=None, sessions=None)))
    spec, units = shadow.select_units('397', None, windows)
    assert spec is shadow.LINEAGES['397'] and units[0] == ('sd1a1-001-1-20', 'sd1a1', windows[0]) and len(units) == 10
    assert shadow.read_windows(Namespace(windows_file=None, window_plan=None, sessions=None)) is None
    for bad in (Namespace(windows_file=str(listing), window_plan=['sd1a1', '001', '1', '20', '2'], sessions=None),
                Namespace(windows_file=None, window_plan=['sd1a1', '001', '1', '20', '2'], sessions=['sd1a1']),
                Namespace(windows_file=None, window_plan=['sd1a1', '001', '0', '20', '2'], sessions=None),
                Namespace(windows_file=None, window_plan=['sd1a1', '001', 'x', '20', '2'], sessions=None)):
        with pytest.raises(shadow.ShadowError):
            shadow.read_windows(bad)
    for held_out in ('lh1a1', 'lh4b1', 'sd1a9'):
        with pytest.raises(shadow.ShadowError):
            shadow.select_units('397', None, [shadow.Window(held_out, '001', 1, 2)])
    with pytest.raises(shadow.ShadowError, match='listed once'):
        shadow.select_units('397', None, [shadow.Window('sd1a1', '001', 1, 2)]*2)


def test_a_double_cap_run_names_one_session_and_needs_the_cap_it_doubles(tmp_path, monkeypatch, capsys):
    one = [dict(session='sd1a1', actor='001', first=1, last=4)]
    two = one + [dict(session='sd1a1', actor='001', first=5, last=8)]
    for windows, extra in ((two, ['--session-cap-usd', '0.5', '--double-session-cap']), (one, ['--double-session-cap'])):
        code, out, _ = run_windows(tmp_path, 'http://127.0.0.1:9', windows, monkeypatch, *extra)
        assert code == 2 and 'double-session-cap' in capsys.readouterr().err and not out.exists()


@native
def test_a_double_cap_rerun_applies_twice_the_cap_on_the_repository_it_continues(tmp_path, monkeypatch):
    one = [dict(session='sd1a1', actor='001', first=1, last=4)]
    with StandIn() as stand_in:
        code, out, runtime = run_windows(tmp_path, stand_in.url, one, monkeypatch, '--session-cap-usd', '0.25',
                                         out_name='first')
        assert code == 0
        root = runtime/'knowledge'/'shadow-454'/'first'/'terra'/'397'
        again, redo, _ = run_windows(tmp_path, stand_in.url, one, monkeypatch, '--session-cap-usd', '0.25',
                                     '--double-session-cap', '--knowledge-root', str(root), out_name='redo')
    assert again == 0
    first, second = (json.loads((path/'summary.json').read_text()) for path in (out, redo))
    assert (first['session_cap_usd'], first['session_cap_doubled'], first['published_before_run']) == ('0.25', False, 'v0')
    assert (second['session_cap_usd'], second['session_cap_doubled'], second['published_before_run']) == ('0.50', True, 'v1')
    assert json.loads((redo/'397'/'sd1a1-001-1-4'/'summary.json').read_text())['cap_usd'] == '0.50'
    assert second['knowledge_root'] == str(root.resolve())
    assert not (runtime/'knowledge'/'shadow-454'/'redo').exists()  # no fresh repository was made for the re-run
    bad, _, _ = run_windows(tmp_path, 'http://127.0.0.1:9', one, monkeypatch, '--knowledge-root',
                            str(tmp_path/'elsewhere'), out_name='elsewhere')
    assert bad == 2


@pytest.mark.parametrize('rows', [
    [dict(session='sd1a1', actor='../001', first=1, last=4)], [dict(session='sd1a1/x', actor='001', first=1, last=4)],
    [dict(session='sd1a1', actor='001', first='1', last=4)], [dict(session='sd1a1', actor='001', first=5, last=4)],
    [dict(session='sd1a1', actor='001', first=1)], [dict(session='sd1a1', actor='001', first=1, last=2.5)]])
def test_a_malformed_window_is_a_refusal_not_a_traceback(tmp_path, monkeypatch, capsys, rows):
    code, out, _ = run_windows(tmp_path, 'http://127.0.0.1:9', rows, monkeypatch)
    assert code == 2 and 'curator_shadow: windows:' in capsys.readouterr().err and not out.exists()


@pytest.mark.parametrize('cap', ['0', '-1', '-0.5'])
def test_a_session_cap_that_is_not_positive_is_refused(tmp_path, monkeypatch, capsys, cap):
    one = [dict(session='sd1a1', actor='001', first=1, last=4)]
    code, out, _ = run_windows(tmp_path, 'http://127.0.0.1:9', one, monkeypatch, '--session-cap-usd', cap)
    assert code == 2 and '--session-cap-usd must be positive' in capsys.readouterr().err and not out.exists()


@native
def test_stop_on_reject_stops_the_run_at_the_first_rejected_submission(tmp_path, monkeypatch):
    windows = [dict(session='sd1a1', actor='001', first=n, last=n + 3) for n in (1, 5, 9)]
    with StandIn() as stand_in:  # the stand-in repeats its fact id, so every window after the first is rejected
        code, out, _ = run_windows(tmp_path, stand_in.url, windows, monkeypatch, '--stop-on-reject', out_name='stopped')
        again, free, _ = run_windows(tmp_path, stand_in.url, windows, monkeypatch, out_name='free')
    assert code == again == 0
    stopped, free_run = (json.loads((path/'summary.json').read_text()) for path in (out, free))
    assert stopped['stopped'] == 'submission-rejected' and stopped['sessions_run'] == 2 and stopped['complete'] is False
    assert not (out/'397'/'sd1a1-001-9-12').exists()
    assert free_run['stopped'] is None and free_run['sessions_run'] == 3 and free_run['complete'] is True


@native
def test_a_sessions_cap_is_bounded_by_what_the_run_cap_leaves(tmp_path, monkeypatch):
    windows = [dict(session='sd1a1', actor='001', first=2*n + 1, last=2*n + 2) for n in range(6)]
    run_cap, session_cap = Decimal('0.30'), Decimal('0.24')
    with StandIn(cost=0.025) as stand_in:  # three base-tier requests cost $0.075
        code, out, _ = run_windows(tmp_path, stand_in.url, windows, monkeypatch, '--cap-usd', str(run_cap),
                                   '--session-cap-usd', str(session_cap))
    assert code == 0
    run = json.loads((out/'summary.json').read_text())
    caps, spent = [], Decimal(0)
    for session in run['sessions']:
        caps.append(Decimal(session['cap_usd']))
        assert caps[-1] == min(run_cap - spent, session_cap)
        spent += Decimal(session['cost_usd'])
    assert len(caps) > 1 and caps[0] == session_cap and caps[1] < session_cap and caps == sorted(caps, reverse=True)
    assert run['stopped'] == 'cap-reached' and run['sessions_run'] < 6 and spent <= run_cap


@native
@pytest.mark.parametrize('how', ['outside', 'symlink', 'dotdot'])
def test_a_continued_repository_outside_the_runtimes_knowledge_directory_is_refused(tmp_path, monkeypatch, capsys, how):
    one = [dict(session='sd1a1', actor='001', first=1, last=4)]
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
    code, out, _ = run_windows(tmp_path, 'http://127.0.0.1:9', one, monkeypatch, '--knowledge-root', str(root),
                               out_name='refused')
    assert code == 2 and 'must be an existing repository root inside' in capsys.readouterr().err and not out.exists()


@native
def test_a_window_never_exposes_the_memory_store_to_the_session(tmp_path, monkeypatch):
    one = [dict(session='aidB3', actor='001', first=1, last=4)]
    store = tmp_path/'evidence'/shadow.LINEAGES['372']['directory']/'player-memory-aidB3.sqlite3'
    make_long_session(store.parent/'computer-sessions', 'aidB3')
    make_store(store)
    with StandIn() as stand_in:
        code, out, _ = run_windows(tmp_path, stand_in.url, one, monkeypatch, lineage='372', session='aidB3',
                                   out_name='windowed')
        runtime, evidence = tmp_path/'runtime', tmp_path/'evidence'
        again = shadow.main(['--arm', 'terra', '--lineage', '372', '--sessions', 'aidB3', '--cap-usd', '1',
                             '--upstream', stand_in.url, '--runtime-root', str(runtime), '--evidence-root', str(evidence),
                             '--out', str(runtime/'curator-shadow'/'whole'), '--max-output-tokens', '4096',
                             '--wall-seconds', '120'])
    assert code == again == 0
    windowed = json.loads((out/'372'/'aidB3-001-1-4'/'summary.json').read_text())
    assert windowed['memory']['passed'] is False and windowed['memory']['note'].startswith('a window never reads')
    control = json.loads((runtime/'curator-shadow'/'whole'/'372'/'aidB3'/'summary.json').read_text())
    assert control['memory']['passed'] is True  # the store is there to be read: the window refused it, not its absence


def test_restrict_removes_the_memory_store_a_projection_carries(tmp_path):
    session = make_long_session(tmp_path/'evidence')
    store = tmp_path/'m.sqlite3'
    make_store(store)
    whole = tmp_path/'whole'
    restrict(whole, project([session], whole, memory=store), FULL)
    assert (whole/'memory.json').is_file()  # the full window keeps it
    out = tmp_path/'trace'
    manifest = restrict(out, project([session], out, memory=store), Window('s1', '001', 1, 3))
    assert not (out/'memory.json').exists() and 'memory.json' not in manifest['files']


def test_a_continued_repository_must_belong_to_the_arm_and_lineage_of_the_run(tmp_path, monkeypatch, capsys):
    one = [dict(session='sd1a1', actor='001', first=1, last=4)]
    runtime = tmp_path/'runtime'
    for arm, lineage in (('opus', '397'), ('terra', '372')):  # a real repository, of the wrong arm or lineage
        root = runtime/'knowledge'/'shadow-454'/'earlier'/arm/lineage
        Repository(root, 'cdda').ensure()
        code, out, _ = run_windows(tmp_path, 'http://127.0.0.1:9', one, monkeypatch, '--knowledge-root', str(root),
                                   out_name=f'wrong-{arm}-{lineage}')
        assert code == 2 and f'arm {arm!r}, lineage {lineage!r}' in capsys.readouterr().err and not out.exists()


@native
def test_an_upstream_429_retry_is_counted_and_recovers_through_the_real_proxy_and_sandbox(tmp_path, world):
    repo, trace = world
    with StandIn(mode='rate-limit-once') as stand_in:
        proxy, config = session_config(tmp_path, stand_in.url)
        try:
            record = run_session(repo, trace, config)
            spent, revoked, breaches = proxy.spent, proxy.revoked, proxy.breaches
        finally:
            proxy.close()
    life = record['manifest']['lifecycle']
    assert life['state'] == 'sealed' and life['survivors'] == [] and record['published_after'] == 'v1'
    ledger = shadow._lines(tmp_path/'proxy-ledger.jsonl')
    assert [r['status'] for r in ledger] == [429, 200, 200, 200]
    assert ledger[0]['usage_missing'] and ledger[0]['provider_refused'] and Decimal(ledger[0]['charged']) == 0
    assert spent == sum(Decimal(r['charged']) for r in ledger) and not revoked and breaches == 0
    assert stand_in.requests[0]['body'] == stand_in.requests[1]['body']
    log = repo.state/'sessions'/record['manifest']['id']
    telemetry = shadow.telemetry(events(log))
    assert telemetry['requests'] == 4 and telemetry['host_end'] == dict(reason='finished', ok=True)
    assert len([e for e in events(log) if e.get('retry')]) == 1


@native
def test_an_upstream_retry_veto_survives_the_real_proxy(tmp_path, world):
    repo, trace = world
    with StandIn(mode='rate-limit-veto') as stand_in:
        proxy, config = session_config(tmp_path, stand_in.url)
        try:
            record = run_session(repo, trace, config)
        finally:
            proxy.close()
    life = record['manifest']['lifecycle']
    assert life['state'] == 'sealed' and life['stopped'] == 'provider-error' and life['survivors'] == [] and record['published_after'] == 'v0'
    assert len(stand_in.requests) == 1
    ledger = shadow._lines(tmp_path/'proxy-ledger.jsonl')
    assert len(ledger) == 1 and ledger[0]['status'] == 429 and ledger[0]['usage_missing']
    log = repo.state/'sessions'/record['manifest']['id']
    assert not [e for e in events(log) if e.get('retry')]


@native
def test_the_shadow_runner_grooms_after_each_admission_that_publishes(tmp_path, monkeypatch):
    # #618: the paid scoring run needs a grooming session after each admission; without --groom the runner
    # makes admissions only, and grooming would never run over a sealed lineage.
    from harness.curator.gate import current
    from harness.curator.knowledge import Repository

    with StandIn() as stand_in:
        code, out, runtime = run_cli(tmp_path, stand_in.url, '--groom', names=('sd1a1', 'sd1a2'), monkeypatch=monkeypatch)
    assert code == 0
    run = json.loads((out/'summary.json').read_text())
    kinds = [(s['label'], s['session_kind'], s['trace_session']) for s in run['sessions']]
    # The stand-in's second admission repeats its fact id, is rejected and publishes nothing, so no grooming follows it.
    assert kinds == [('sd1a1', 'admission', 'sd1a1'), ('sd1a1-grooming', 'grooming', 'sd1a1'),
                     ('sd1a2', 'admission', 'sd1a2')], kinds
    assert run['grooming_skipped'] == [dict(after='sd1a2', reason='the admission published nothing')]
    assert run['groom'] is True and run['complete'] is True and run['stopped'] is None
    groomed = json.loads((out/'397'/'sd1a1-grooming'/'summary.json').read_text())
    assert groomed['session_kind'] == 'grooming' and groomed['session_state'] == 'sealed' and groomed['accepted'] == 1
    repo = Repository(runtime/'knowledge'/'shadow-454'/'dry-run'/'terra'/'397', shadow.GAME)
    facts = {f['id'] for f in repo.facts() if current(f)}
    filed = {f for a in repo.articles() if current(a) for claim in a['body'] for f in claim['facts']}
    assert facts and facts <= filed


def test_grooming_cannot_follow_windows(tmp_path, monkeypatch, capsys):
    listing = tmp_path/'windows.json'
    listing.write_text(json.dumps([dict(session='sd1a1', actor='001', first=1, last=20)]))
    monkeypatch.setenv(shadow.KEY_VARIABLE, KEY)
    code = shadow.main(['--arm', 'terra', '--lineage', '397', '--windows-file', str(listing), '--groom', '--cap-usd', '1',
                        '--runtime-root', str(tmp_path/'rt'), '--evidence-root', str(synthetic_evidence(tmp_path)),
                        '--out', str(tmp_path/'rt'/'curator-shadow'/'w')])
    assert code == 2 and 'not a window' in capsys.readouterr().err


@native
def test_the_run_stops_when_the_cap_is_reached(tmp_path, monkeypatch):
    # Leave room for the full authoring prompt on the first request and only $0.022 after settlement.
    # The next request must reach the smaller prefix-suffix reservation and still be refused.
    first_cost = Decimal('0.038')
    cap = first_cost + Decimal('0.022')
    with StandIn(cost=float(first_cost)) as stand_in:
        runtime = tmp_path/'runtime'
        evidence = synthetic_evidence(tmp_path, '397', ('sd1a1', 'sd1a2'))
        monkeypatch.setenv(shadow.KEY_VARIABLE, KEY)
        out = runtime/'curator-shadow'/'cap'
        code = shadow.main(['--arm', 'terra', '--lineage', '397', '--sessions', 'sd1a1', 'sd1a2', '--cap-usd', str(cap), '--upstream', stand_in.url, '--runtime-root', str(runtime),
                            '--evidence-root', str(evidence), '--out', str(out), '--max-output-tokens', '4096', '--wall-seconds', '120'])
    assert code == 0
    run = json.loads((out/'summary.json').read_text())
    first = json.loads((out/'397'/'sd1a1'/'summary.json').read_text())
    assert run['stopped'] == 'cap-reached' and run['sessions_run'] == 1 and not (out/'397'/'sd1a2').exists()
    assert first['stopped_by_cap'] is True and 'spend cap reached' in first['proxy']['refusal_reasons']
    assert len(stand_in.requests) == 1
    assert Decimal(run['total_cost_usd']) == first_cost <= cap
    assert first['session_state'] == 'sealed' and first['host_end'] == dict(reason='spend-reservation-refused', ok=True)
    assert first['model_status'] == [200, 429] and first['published_after'] == 'v0' and first['submissions'] == 0
    ledger = shadow._lines(out/'397'/'sd1a1'/'proxy-ledger.jsonl')
    assert [row.get('reservation_mode') for row in ledger] == ['full-bound', 'prefix-suffix']


@native
def test_a_revoked_proxy_stops_the_run(tmp_path, monkeypatch):
    with StandIn(mode='no-usage') as stand_in:
        runtime = tmp_path/'runtime'
        evidence = synthetic_evidence(tmp_path, '397', ('sd1a1', 'sd1a2'))
        monkeypatch.setenv(shadow.KEY_VARIABLE, KEY)
        out = runtime/'curator-shadow'/'revoked'
        code = shadow.main(['--arm', 'terra', '--lineage', '397', '--sessions', 'sd1a1', 'sd1a2', '--cap-usd', '1', '--upstream', stand_in.url, '--runtime-root', str(runtime),
                            '--evidence-root', str(evidence), '--out', str(out), '--max-output-tokens', '4096', '--wall-seconds', '120'])
    assert code == 0
    run = json.loads((out/'summary.json').read_text())
    first = json.loads((out/'397'/'sd1a1'/'summary.json').read_text())
    assert run['stopped'] == 'proxy-revoked' and run['sessions_run'] == 1 and first['proxy']['revoked'] is True
    assert first['proxy']['usage_missing'] == 1 and not (out/'397'/'sd1a2').exists()
    assert os.path.exists(out/'summary.json')


@native
@pytest.mark.parametrize('file_all', [True, False], ids=['files-every-fact', 'advises-about-unfiled-fact'])
def test_grooming_runs_end_to_end_with_the_stand_in_and_advises_about_unfiled_facts(tmp_path, world, file_all):
    from harness.curator.gate import current

    repo, trace = world
    with StandIn(mode='good' if file_all else 'grooming-unfiled') as stand_in:
        proxy, config = session_config(tmp_path, stand_in.url)
        try:
            from dataclasses import replace
            custom_brief = tmp_path/'configured-grooming.md'
            custom_brief.write_text((shadow.HOST_DIR/'grooming.md').read_text() + '\nConfigured brief marker.\n')
            config = replace(config, grooming_brief=custom_brief)
            admission = run_session(repo, trace, config, session_id='admission')
            assert admission['published_after'] == 'v1', admission
            grooming = run_session(repo, trace, config, session_id='grooming', session_kind='grooming')
        finally:
            proxy.close()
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
    assert any('Grooming instructions' in str(m) for m in messages if m['role'] == 'tool')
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
        if turns == 1:
            tools = '\n'.join(curator_stand_in._text(m) for m in messages if m.get('role') == 'tool')
            version = re.search(r'Published knowledge: `(v[0-9]+)`', tools).group(1)
            submission = dict(schema='curator-submission/4', base_version=version, summary='stand-in hygiene',
                              changes=[dict(op='retag', assignments={'f1': ['unfiled']})])
            return [('write_file', {'path': 'submissions/hygiene/submission.json', 'content': json.dumps(submission)}),
                    ('validate_submission', {'submission': 'hygiene'})]
        return [('finish', {'summary': 'stand-in hygiene done'})] if turns == 2 else None

    monkeypatch.setattr(curator_stand_in, 'script', script)
    repo = Repository(tmp_path/'knowledge', 'testgame')
    trace_dir = make_long_session(tmp_path/'evidence', 's1', steps=2, actors=('001',))
    record_package(trace_dir, labels=dict(arm='test', start='S1', scenario='s', world='camp', lineage='main', admission=1),
                   context={'ruleset': 'standard'})
    trace = [trace_dir]
    with StandIn() as stand_in:
        proxy, config = session_config(tmp_path, stand_in.url)
        try:
            assert run_session(repo, trace, config, session_id='admission')['published_after'] == 'v1'
        finally:
            proxy.close()
        assert repo.facts('v1')[0]['scope']['ruleset'] == 'standard'
        proxy, config = session_config(tmp_path, stand_in.url, max_requests=8, max_context_images=0, text_only=True)
        try:
            config = replace(config, grooming_brief=shadow.HOST_DIR/'grooming.md')
            hygiene = run_session(repo, trace, config, session_id='hygiene', session_kind='hygiene')
        finally:
            proxy.close()
    log = repo.state/'sessions'/'hygiene'
    assert hygiene['manifest']['lifecycle']['state'] == 'sealed', (hygiene, (log/'host-output.log').read_text())
    assert [v['status'] for v in hygiene['verdicts']] == ['published'] and hygiene['published_after'] == 'v2'
    requests = [r for r in events(log) if r['type'] == 'request-end']
    assert 0 < len(requests) <= 8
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
    trace_dir = make_long_session(tmp_path/'evidence', 's1', steps=5, actors=('001',))
    record_package(trace_dir, labels=dict(arm='test', start='S1', scenario='s', world='camp', lineage='main', admission=1),
                   context={'ruleset': 'standard'})
    f_old, f_pickup, f_activate, f_menu, f_end = (frame_id(1, step) for step in range(1, 6))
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
                sub = dict(schema='curator-submission/4', base_version='v0', summary='initial state',
                           changes=[dict(op='add_fact', fact=dict(
                               schema='curator-fact/7', record='fact', id='lamp-off', statement_kind='state',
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
            sub = dict(schema='curator-submission/4', base_version='v1',
                       summary='align transition bracket and reconcile container counts',
                       changes=[
                           dict(op='supersede_fact', ids=['lamp-off'], reason_kind='changed', fact=dict(
                               schema='curator-fact/7', record='fact', id='lamp-on', statement_kind='state',
                               state_key='lamp-power', tags=['power'],
                               text='The lamp is active at the bench.', links=[], citations=on_frames)),
                           dict(op='add_fact', fact=dict(
                               schema='curator-fact/7', record='fact', id='storage-rations-count',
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
        proxy, config = session_config(tmp_path, stand_in.url)
        try:
            assert run_session(repo, [trace_dir], config, session_id='w1',
                               window=Window('s1', '001', 1, 1))['published_after'] == 'v1'
        finally:
            proxy.close()
        proxy, config = session_config(tmp_path, stand_in.url)
        try:
            second = run_session(repo, [trace_dir], config, session_id='w2', window=Window('s1', '001', 2, 5))
        finally:
            proxy.close()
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
    assert json.loads(repo._show('v2', 'knowledge.json'))['schema'] == 'curator-knowledge/6'
