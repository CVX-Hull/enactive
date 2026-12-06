"""The `$0` live-path dress rehearsal: the real supervised stack end to end, with loopback stand-ins only.

Real `campaign_package` freezing and preflight, `campaign_supervision` (pre-admission readiness, gateway, broker),
`campaign_run` over the portable `computer-wire/1` target, `tools/player_host/run.mjs` with the stdio MCP adapter,
Sleep, the viewer and (where available) sandboxed Chrome, then Resume preparation. Every byte stays below
`tmp_path`: the supervisor and custodian take an explicit Python `root`, and the broker's only upstream is the
in-process loopback stand-in bound by `upstream_override` with the fixed stand-in key. No credential is read.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time

import pytest

from harness.computer.launch import group_alive
from harness.contracts import COMPUTER_STATUS, SLEEP_CONSOLIDATION, SPECTATOR_VIEW
from harness.jsonio import file_sha256
from harness.watch_terminal import verify_watch_terminal_on_disk
from tests.fixtures.openrouter_stand_in import (
    CACHE_WRITE_USAGE, COMPLETION_USAGE, ROUTE, TEXT_USAGE, TOOL_USAGE, OpenRouterStandIn, message_text, pilot_usage,
    recorded_usage,
)
from tests.test_campaign_run import SESSION, package
from tools import campaign_resume, campaign_supervision as guard
from tools.campaign_package import freeze_manifest
from tools.curator_host.providers import OPENROUTER, reported_cost
from tools.lineage_head import Lineage, supervisor_live
from tools.spend_authorization import Ledger

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / 'tests/fixtures/transport_target.py'
SUPPORT = ROOT / 'tests/fixtures/spectator/support.cjs'
NODE = shutil.which('node')
WORLD, LINEAGE = 'Dress World', 'Rehearsal'
# The frozen MCP template names the checkout's interpreter; the player host needs its Node packages.
PLAYER_STACK = (NODE is not None and (ROOT / 'tools/player_host/node_modules').is_dir()
                and (ROOT / '.venv/bin/python').is_file())


def _browser_available(profile_dir: Path) -> bool:
    """True only when Puppeteer resolves AND its installed Chrome executable is actually present on disk."""
    if NODE is None:
        return False
    profile_dir.mkdir(parents=True, exist_ok=True)
    probe = subprocess.run(
        [NODE, '-e', 'Promise.resolve(require("puppeteer").executablePath()).then(p => process.stdout.write(p || ""))'],
        cwd=ROOT, env=dict(os.environ, PUPPETEER_TMP_DIR=str(profile_dir)),
        capture_output=True, text=True, check=False)
    return probe.returncode == 0 and bool(probe.stdout.strip()) and Path(probe.stdout.strip()).is_file()


CUSTODIAN = ('import sys; from pathlib import Path; from tools.campaign_run import main; '
             'raise SystemExit(main(sys.argv[1:-1], root=Path(sys.argv[-1])))')


live_stack = pytest.mark.skipif(not PLAYER_STACK, reason='requires Node, the player-host packages and the checkout .venv')
macos_curator_stack = pytest.mark.skipif(
    sys.platform != 'darwin' or not PLAYER_STACK or not (ROOT / 'tools/curator_host/node_modules').is_dir(),
    reason='requires macOS Seatbelt, Node, the player-host and curator-host packages, and the checkout .venv')


def test_stand_in_streams_recorded_usage_with_numeric_cost():
    """Each lane answers in OpenRouter's shape and the costs read exactly as the shared fixture records them."""
    cases = {case['name']: case for case in json.loads((ROOT / 'tests/fixtures/provider-usage-cost.json').read_bytes())['cases']}
    seed = dict(schema='operational-notes/2', revision=1)

    def player(_body):
        return [('computer_observe', {'intent': 'Look'})]

    with OpenRouterStandIn(player=player, sleep=lambda body: json.loads(body['messages'][1]['content'])['seed']) as stand_in:
        replies = {}
        for name, body in [
                ('player', dict(model='m', stream=True, messages=[dict(role='user', content='go')],
                                tools=[dict(type='function', function=dict(name='computer_observe'))])),
                ('curator', dict(model='m', stream=True, messages=[dict(role='user', content='go')],
                                 tools=[dict(type='function', function=dict(name='read_file'))])),
                ('sleep', dict(model='m', stream=False, messages=[dict(role='system', content='s'),
                                                                  dict(role='user', content=json.dumps(dict(seed=seed)))]))]:
            connection = HTTPConnection('127.0.0.1', int(stand_in.origin.rsplit(':', 1)[1]), timeout=5)
            try:
                connection.request('POST', ROUTE, json.dumps(body), {'Content-Type': 'application/json'})
                response = connection.getresponse()
                replies[name] = (response.status, response.getheader('content-type'), response.read())
            finally:
                connection.close()
        assert [request['lane'] for request in stand_in.requests] == ['player', 'curator', 'sleep']
    for name, usage_name in (('player', TOOL_USAGE), ('curator', TOOL_USAGE), ('sleep', COMPLETION_USAGE)):
        status, media, raw = replies[name]
        assert status == 200 and media == ('application/json' if name == 'sleep' else 'text/event-stream')
        assert reported_cost(raw) == Decimal(cases[usage_name]['curator'])
        if name != 'sleep':
            assert raw.startswith(b': OPENROUTER PROCESSING\n\n') and raw.endswith(b'data: [DONE]\n\n')
            usage = json.loads(raw.split(b'data: ')[-2])['usage']
            assert type(usage['cost']) is float and usage == cases[usage_name]['usage']
    assert json.loads(json.loads(replies['sleep'][2])['choices'][0]['message']['content']) == seed
    text = json.loads(json.dumps(pilot_usage(TEXT_USAGE)), parse_float=Decimal)
    assert OPENROUTER.usage_cost(text) == Decimal(cases[TEXT_USAGE]['curator']) == Decimal(cases[TEXT_USAGE]['player_host'])


def test_transport_target_speaks_the_wire_and_quits_with_eof(tmp_path):
    """The portable target announces itself after its startup delay, captures, saves, and quits with EOF."""
    import socket

    from harness.computer.channel import NATIVE_EOF_REASON, NativeChannel

    parent, child = socket.socketpair()
    process = subprocess.Popen([sys.executable, str(TARGET), '--userdir', str(tmp_path / 'user'), '--startup-delay-ms', '150'],
                               env={'ENACTIVE_COMPUTER_FD': str(child.fileno()), 'ENACTIVE_COMPUTER_SESSION': SESSION,
                                    'PATH': '/usr/bin:/bin'}, pass_fds=(child.fileno(),))
    child.close()
    channel = NativeChannel(parent, SESSION, process.pid)
    try:
        started = time.monotonic()
        while channel.target() is None:
            assert time.monotonic() - started < 10
            time.sleep(.01)
        assert time.monotonic() - started >= .1 and channel.target()['window_id'] == 1
        def request(kind, value=None):
            reply, png = channel.request(kind, value, time.monotonic() + 5)
            if reply['disposition'] == 'delivered':
                channel.release(reply['id'])
            return reply, png

        first, image = request('observe')
        assert first['disposition'] == 'delivered' and image.startswith(b'\x89PNG\r\n\x1a\n')
        assert (first['frame']['width'], first['frame']['height']) == (960, 640)
        moved, _ = request('input', dict(type='key', key='j', modifiers=[]))
        assert moved['disposition'] == 'delivered' and moved['emitted_events'] == 1
        second, changed = request('observe')
        assert second['frame']['capture_id'] == 2 and changed != image
        quit_reply, _ = request('input', dict(type='key', key='q', modifiers=[]))
        assert quit_reply['disposition'] == 'unknown' and process.wait(5) == 0
        assert channel.stopped_by_native_eof and channel.stop_reason == NATIVE_EOF_REASON
    finally:
        channel.close()
        if process.poll() is None:
            process.kill()
    assert (tmp_path / 'user/save/fixture.sav').read_text() == 'j\nq\n'


def _head() -> str:
    return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()


def live_package(root: Path, *, curator: dict | None = None, live: bool = False,
                 drain_seconds: int = 60) -> tuple[Path, dict]:
    """Freeze a current package under `root` with the real player host and the portable target."""
    run, profile = package(root, world=WORLD, lineage=LINEAGE, curator=curator, live=live, name='rehearsal',
                           drain_seconds=drain_seconds)
    (root / '.runtime/user').mkdir(parents=True)
    routing = dict(only=['stand-in'], order=['stand-in'], allow_fallbacks=False, require_parameters=True)
    route = dict(json.loads((run / 'route.json').read_bytes()), max_context_images=4, context_image_block=1,
                 context_reserve_tokens=4096, request_timeout_seconds=60, model=dict(
                     id='fixture', name='Fixture', api='openai-completions', provider='openrouter',
                     baseUrl='https://openrouter.ai/api/v1', input=['text', 'image'], reasoning=False,
                     cost=dict(input=.45, output=1.8, cacheRead=.045, cacheWrite=.45), contextWindow=200000,
                     maxTokens=4096, compat=dict(openRouterRouting=routing)))
    target = dict(argv=['/usr/bin/env', sys.executable, str(TARGET), '--userdir', str(root / '.runtime/user'),
                        '--startup-delay-ms', '150'], cwd=str(root), env={})
    for name, value in (('route.json', route), ('target.json', target)):
        (run / name).write_text(json.dumps(value))
        profile['files'][name] = file_sha256(run / name)
    selected = {key: value for key, value in profile.items()
                if key not in ('schema', 'lineage', 'storage', 'recovery', 'finish_up')}
    selected.update(source_commit=_head(), host=dict(argv=[NODE, str(ROOT / 'tools/player_host/run.mjs')]),
                    port=guard.free_loopback_port())
    (run / 'manifest.json').unlink()
    lineage = Lineage(root / '.runtime', profile['lineage']['key'])
    frozen = freeze_manifest(run, selected, lineage.read_config(), root=root)
    Ledger.create(frozen['lineage']['key'], '5', '1', '2099-01-01T00:00:00Z',
                  path=Ledger.path_for(root / '.runtime', frozen['authorization']['id']),
                  policy_sha256=frozen['authorization']['policy_sha256'])
    return run, frozen


def custodian_at(root: Path, launched: dict):
    """Run the real custodian entry point with the same explicit root; every other launch is unchanged."""
    def popen(argv, **kwargs):
        name = next((label for module, label in (('tools.campaign_run', 'custodian'), ('harness.viewer', 'viewer'),
                                                 ('tools.curator_host.live_runner', 'curator')) if module in argv),
                    Path(argv[0]).name)
        if name == 'custodian':
            argv = [sys.executable, '-c', CUSTODIAN, *argv[argv.index('--run'):], str(root)]
        launched[name] = subprocess.Popen(argv, **kwargs)
        return launched[name]
    return popen


def gateway_ports(monkeypatch) -> list[int]:
    real, ports = guard.watch_gateway, []

    def published(*args, **kwargs):
        server = real(*args, **kwargs)
        ports.append(server.server_port)
        return server

    monkeypatch.setattr(guard, 'watch_gateway', published)
    return ports


def get(port: int, path: str) -> tuple[int, dict | bytes]:
    connection = HTTPConnection('127.0.0.1', port, timeout=5)
    try:
        connection.request('GET', path)
        response = connection.getresponse()
        data = response.read()
        media = response.getheader('Content-Type') or ''
        return response.status, json.loads(data) if media.startswith('application/json') else data
    finally:
        connection.close()


def pause(port: int, reason: str = 'other') -> int:
    connection = HTTPConnection('127.0.0.1', port, timeout=10)
    try:
        connection.request('POST', '/api/pause', json.dumps(dict(reason=reason)), {'Content-Type': 'application/json'})
        return connection.getresponse().status
    finally:
        connection.close()


def wait_until(predicate, what: str, seconds: float, *, ended: threading.Event | None = None) -> None:
    end = time.monotonic() + seconds
    while not predicate():
        if ended is not None and ended.is_set():
            raise AssertionError(f'Supervision ended before {what}')
        if time.monotonic() >= end:
            raise AssertionError(f'Timed out after {seconds} s waiting for {what}')
        time.sleep(.05)


def supervise_while(observe, run: Path, ports: list[int], **options) -> dict:
    """Supervise on this (the signal-owning) thread while `observe(ended)` checks the live run beside it.

    A failed observation Pauses the run so supervision always ends, then is raised here.
    """
    ended = threading.Event()
    with ThreadPoolExecutor(max_workers=1) as pool:
        def watched():
            try:
                return observe(ended)
            except BaseException:
                if ports and not ended.is_set():
                    pause(ports[0], 'fault')
                raise

        observation = pool.submit(watched)
        try:
            terminal = guard.run_supervised(run, **options)
        finally:
            ended.set()
        return terminal, observation.result(timeout=240)


class Player:
    """The deciding player's script: move, record its plan, hand off, then hold for the spectator checks, then Quit."""

    PLAN = dict(intent='Record the survey plan before handing off', situation='Moved once in the fixture window.',
                items=[dict(text='Survey the fixture window', status='active')])

    def __init__(self):
        self.release = threading.Event()
        self.quit_sent = False
        self.holds = 0

    def __call__(self, body: dict):
        text = '\n'.join(message_text(message) for message in body['messages'])
        actor = re.search(r'your actor=(actor-[0-9]+)', text).group(1)
        turn = sum(1 for message in body['messages'] if message.get('role') == 'assistant')
        if actor == 'actor-1':
            return [
                [('computer_observe', {'intent': 'Look at the fixture window'})],
                [('computer_input', {'actions': [dict(type='key', key='j', modifiers=[])], 'intent': 'Move once'})],
                [('computer_observe', {'intent': 'See the effect of the move'})],
                [('update_plan', self.PLAN)],
                [('player_handoff', {'summary': 'Moved once in the fixture window.',
                                     'intent': 'Hand off with the survey plan'})],
            ][turn]
        if self.quit_sent:
            return [('player_finish', {'summary': 'Saved and quit the fixture.',
                                       'intent': 'Finish after the game saved and quit', 'disposition': 'task_complete',
                                       'report': 'Moved once, then saved and quit.', 'source_ids': [], 'control_id': None})]
        if turn > 0 and self.release.wait(2):
            self.quit_sent = True
            return [('computer_input', {'actions': [dict(type='key', key='q', modifiers=[])], 'intent': 'Save and quit'})]
        self.holds += 1
        return [('computer_observe', {'intent': 'Keep watching while the spectator looks'})]


def long_context(kind: str, calls) -> dict:
    """Player turns report a long context (the recorded cache-write record, its tokens scaled) so that 5% of
    Wake funds one Sleep prompt and the spend shows in cents; the numeric `cost` stays the recorded one."""
    if kind != 'player':
        return recorded_usage(kind, calls)
    record = pilot_usage(CACHE_WRITE_USAGE)
    record.update(prompt_tokens=24000, total_tokens=24005)
    record['prompt_tokens_details']['cache_write_tokens'] = 23900
    return record


def sleep_reply(body: dict) -> dict:
    """Return a valid compact Sleep delta (no-op resolved) that the host materializes for the gate."""
    assert body['response_format']['type'] == 'json_schema'
    return dict(evidence_resolved=True, upserts=[], prunes=[])


def run_sleep(root: Path, run: Path, broker_url: str, out: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, '-m', 'tools.curator_host.sleep', '--runtime-root', str(root / '.runtime'),
                           '--world', WORLD, '--lineage', LINEAGE, '--run', str(run), '--session', SESSION,
                           '--broker-url', broker_url, '--model', 'fixture', '--out', str(out)],
                          cwd=ROOT, capture_output=True, text=True, timeout=120, check=False)


BROWSER_SCRIPT = r"""
const [S, url, userDataDir] = [require(process.argv[1]), process.argv[2], process.argv[3]];
(async () => {
  const browser = await S.launch({userDataDir});
  const result = {};
  try {
    const page = await S.open(browser, url);
    await S.ready(page);
    result.frame = await page.$eval('#frame', img => [img.naturalWidth, img.naturalHeight, img.hidden]);
    await page.focus('#pause');
    await page.keyboard.press('Enter');
    await S.visible(page, '#sheet');
    result.sheet = await S.text(page, '#sheetfacts');
    await page.click('#sheetcancel');
    await S.until(page, () => document.getElementById('sheet').hidden);
    await page.$eval('#working-state-dock > details', n => { n.open = true; });
    await S.visible(page, '[data-plan-sha]');
    result.plan = await S.text(page, '[data-plan-progression]');
    result.dock = await S.text(page, '#working-state-dock');
    await S.go(page, '#memory', '#delivery-diff[data-kind="opening_briefing"]');
    result.memory = await S.text(page, '#delivery-diff');
    await S.go(page, '#curator', '#cur-sleep');
    await page.$eval('#cur-sleep', n => { n.open = true; });
    await S.visible(page, '#cur-sleep-tax');
    result.sleep = [await S.text(page, '#cur-sleep-tax'), await page.$eval('#cur-sleep-spend', n => n.title)];
    await S.go(page, '#diagnostics/requests', '#kpi-spend');
    result.spend = await S.text(page, '#kpi-spend');
    result.sleepSpend = await S.text(page, '#spend-sleep');
    result.problems = page.problems;
  } finally {
    await browser.close();
  }
  process.stdout.write(JSON.stringify(result) + '\n');
})().catch(error => { console.error(error.stack || error); process.exit(1); });
"""


def spectate(url: str, profile_dir: Path) -> dict:
    profile_dir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PUPPETEER_TMP_DIR=str(profile_dir))
    done = subprocess.run([NODE, '-e', BROWSER_SCRIPT, str(SUPPORT), url, str(profile_dir)], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=180, check=False)
    assert done.returncode == 0, done.stderr[-4000:]
    return json.loads(done.stdout.strip().splitlines()[-1])


@live_stack
def test_live_path_dress_rehearsal_end_to_end(tmp_path, monkeypatch):
    profile_dir = tmp_path / 'chrome-profile'
    use_browser = _browser_available(profile_dir)
    if os.environ.get('ENACTIVE_REQUIRE_BROWSER') == '1':
        assert use_browser, 'ENACTIVE_REQUIRE_BROWSER=1 requires Puppeteer and an installed Chrome binary'
    player = Player()
    launched = {}
    ports = gateway_ports(monkeypatch)
    with OpenRouterStandIn(player=player, sleep=sleep_reply, usage=long_context) as stand_in:
        run, profile = live_package(tmp_path)
        lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
        summary_path = lineage.path / 'sleep' / SESSION / 'sleep-summary.json'

        def observe(ended):
            try:
                wait_until(lambda: (run / 'private/admission-release.json').exists(), 'admission release', 60,
                           ended=ended)
                # Readiness preceded admission: the viewer answered and the custodian held Actor 1 back.
                assert launched['viewer'].poll() is None and 'curator' not in launched
                wait_until(lambda: (run / 'actors/actor-2').is_dir() and player.holds > 0, 'the second actor', 120,
                           ended=ended)
                status, body = get(ports[0], '/api/status')
                assert status == 200 and body['schema'] == COMPUTER_STATUS and body['session'] == SESSION
                broker_url = (run / 'private/sleep-broker-url').read_text().strip()
                slept = run_sleep(tmp_path, run, broker_url, summary_path)
                assert slept.returncode == 0, slept.stdout + slept.stderr
                summary = json.loads(summary_path.read_bytes())
                status, view = get(ports[0], '/api/view/runs')
                assert status == 200 and view['schema'] == SPECTATOR_VIEW
                return summary, (spectate(f'http://127.0.0.1:{ports[0]}/', profile_dir)
                                 if use_browser else None)
            finally:
                player.release.set()

        terminal, (summary, seen) = supervise_while(observe, run, ports, popen=custodian_at(tmp_path, launched),
                                                    root=tmp_path, upstream_override=stand_in.origin)
        assert [r['lane'] for r in stand_in.requests if r['lane'] != 'player'] == ['sleep']
    assert summary['schema'] == SLEEP_CONSOLIDATION and Decimal(summary['spend_usd']) > 0
    assert summary['tokens']['rsi_tax_ratio'] is not None
    if seen is not None:
        assert seen['problems'] == [] and seen['frame'] == [960, 640, False]
        assert 'Pause permanently ends this run' in seen['sheet']
        assert 'r0' in seen['plan'] and 'r1' in seen['plan'], seen['plan']
        assert not re.search(r'\b(?:undefined|NaN|null)\b|reflection|Board', seen['dock']), seen['dock']
        assert 'Opening briefing' in seen['memory'] and 'delivered' in seen['memory'].lower(), seen['memory']
        assert 'undefined' not in seen['memory']
        assert re.search(r'\$0\.0\d*[1-9]', seen['spend']), seen['spend']
        assert seen['sleep'][1] == summary['spend_usd']
        assert '$' in seen['sleepSpend'] and 'undefined' not in seen['sleepSpend']
    assert terminal['outcome'] == 'completed', terminal
    bound, receipt = verify_watch_terminal_on_disk(run, expected_session=SESSION)
    assert bound == terminal and receipt['outcome'] == 'completed' and Decimal(receipt['spend']['reported_usd']) > 0
    driver = json.loads((run / 'driver.json').read_bytes())
    assert driver['terminal_unacknowledged_input']['reason'].startswith('Native')
    # The plan update, the handoff that carries its summary, then the finish.
    assert driver['actor_count'] == 2 and driver['board_tip']['ordinal'] == 3
    assert (tmp_path / '.runtime/user/save/fixture.sav').read_text() == 'j\nq\n'
    assert not supervisor_live(run) and not (run / 'private/sleep-broker-url').exists()
    assert all(process.poll() is not None and not group_alive(process.pid) for process in launched.values())
    head = lineage.read()[0]
    assert head['claim'] is None and head['checkpoint']['session'] == SESSION
    resumed = campaign_resume.prepare_resume(run, root=tmp_path)
    assert resumed['key'] == lineage.key and resumed['config_sha256'] == head['config_sha256']


@macos_curator_stack
def test_macos_seatbelt_curator_dress_rehearsal(tmp_path, monkeypatch):
    """macOS pre-launch variant: pre-admission curator readiness, real Seatbelt curator tail drain, and Resume."""
    launched = {}
    after_custodian_exit = []
    ports = gateway_ports(monkeypatch)
    from tests.curator_stand_in import script as curator_script

    def single_actor_player(body: dict):
        turn = sum(1 for message in body['messages'] if message.get('role') == 'assistant')
        return [
            [('computer_observe', {'intent': 'Look at the fixture window'})],
            [('computer_input', {'actions': [dict(type='key', key='j', modifiers=[])], 'intent': 'Move once'})],
            [('computer_observe', {'intent': 'See the effect of the move'})],
            [('computer_input', {'actions': [dict(type='key', key='q', modifiers=[])], 'intent': 'Save and quit'})],
            [('player_finish', {'summary': 'Saved and quit the fixture.',
                                'intent': 'Finish after the game saved and quit', 'disposition': 'task_complete',
                                'report': 'Moved once, then saved and quit.', 'source_ids': [], 'control_id': None})],
        ][turn]

    def tracked_curator(body: dict):
        custodian = launched.get('custodian')
        if custodian is not None:
            # Synchronize deterministically on custodian exit so the broker's post-exit survival is always proven.
            custodian.wait(timeout=15)
            after_custodian_exit.append(custodian.poll() is not None)
        return curator_script(body['messages'])

    with OpenRouterStandIn(player=single_actor_player, curator=tracked_curator, usage=long_context) as stand_in:
        curator = dict(schema='curator-runner-config/4', arm='terra', service_tier='default',
                       knowledge_root=str(tmp_path / '.runtime/knowledge/dress-curator'),
                       upstream=stand_in.origin, trigger_steps=20, ceiling_steps=20,
                       poll_seconds=.1, watch_seconds=.1, hygiene=dict(enabled=False))
        run, profile = live_package(tmp_path, curator=curator, live=True)
        lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
        polled_before_release = {}

        def observe(ended):
            wait_until(lambda: (run / 'private/admission-release.json').exists(), 'admission release with curator',
                       60, ended=ended)
            status = json.loads((run / 'curator-runner/status.json').read_bytes())
            polls = [json.loads(line) for line in (run / 'curator-runner/polls.jsonl').read_bytes().splitlines() if line]
            polled_before_release.update(status=status, polls=polls)
            assert launched['curator'].poll() is None and launched['viewer'].poll() is None

        terminal, _ = supervise_while(observe, run, ports, popen=custodian_at(tmp_path, launched),
                                      root=tmp_path, upstream_override=stand_in.origin)
        curator_requests = stand_in.lane_requests('curator')
    assert polled_before_release['status']['schema'] == 'curator-runner-status/3'
    assert polled_before_release['status']['session'] == SESSION
    assert any(row.get('outcome') == 'read' for row in polled_before_release['polls'])
    assert terminal['outcome'] == 'completed', terminal
    assert curator_requests and all(after_custodian_exit), 'curator must keep broker capability through planned tail drain'
    receipt = json.loads((run / 'receipt.json').read_bytes())
    settled = receipt['store_seal']['settled_through']
    final_status = json.loads((run / 'curator-runner/status.json').read_bytes())
    assert final_status['schema'] == 'curator-runner-status/3' and final_status['session'] == SESSION
    assert final_status['drain']['state'] == 'drained'
    assert settled > 0 and final_status['drain']['target_settled_through'] == settled
    assert final_status['covered_prefix']['settled_through'] == settled
    from harness.curator.knowledge import Repository

    assert (Repository(tmp_path / '.runtime/knowledge/dress-curator', 'cdda').state / 'gate.jsonl').is_file()
    assert final_status['publication_count'] >= 1 and final_status['latest_version'] >= 1
    assert all(process.poll() is not None and not group_alive(process.pid) for process in launched.values())
    head = lineage.read()[0]
    assert head['claim'] is None and head['checkpoint']['session'] == SESSION
    resumed = campaign_resume.prepare_resume(run, root=tmp_path)
    assert resumed['key'] == lineage.key and resumed['config_sha256'] == head['config_sha256']


@macos_curator_stack
def test_macos_seatbelt_and_compiled_sdl_dress_rehearsal(tmp_path, monkeypatch):
    """Composed macOS pre-launch rehearsal against exact current-HEAD compiled SDL fixture + bridge.dylib + Seatbelt."""
    roots = [ROOT]
    common = subprocess.run(['git', 'rev-parse', '--git-common-dir'], cwd=ROOT, capture_output=True, text=True)
    if common.returncode == 0 and common.stdout.strip():
        main_root = (ROOT / common.stdout.strip()).resolve().parent
        if main_root not in roots:
            roots.append(main_root)
    resources = next((r / '.runtime/Cataclysm.app/Contents/Resources' for r in roots
                      if (r / '.runtime/Cataclysm.app/Contents/Resources').is_dir()), None)
    head_sha = _head()
    build_dir = next((r / '.runtime/computer-builds' / head_sha for r in roots
                      if (r / '.runtime/computer-builds' / head_sha / 'build.json').is_file()
                      and (r / '.runtime/computer-builds' / head_sha / 'fixture').is_file()
                      and (r / '.runtime/computer-builds' / head_sha / 'bridge.dylib').is_file()), None)
    if build_dir is None or resources is None:
        pytest.skip(f'no compiled macOS SDL build for exact HEAD {head_sha[:8]} or prepared Cataclysm.app resources')
    build_meta = json.loads((build_dir / 'build.json').read_bytes())
    assert build_meta['schema'] == 'computer-build/1'
    assert build_meta['source_commit'] == head_sha and build_meta['source_dirty'] is False
    assert file_sha256(build_dir / 'fixture') == build_meta['outputs']['fixture']
    assert file_sha256(build_dir / 'bridge.dylib') == build_meta['outputs']['bridge.dylib']

    # Stage read-only copies of the exact-HEAD compiled fixture & bridge.dylib inside tmp_path for explicit-root preflight.
    staged = tmp_path / '.runtime/staged-build'
    staged.mkdir(parents=True)
    fixture_bin = staged / 'fixture'
    bridge_lib = staged / 'bridge.dylib'
    shutil.copy2(build_dir / 'fixture', fixture_bin)
    shutil.copy2(build_dir / 'bridge.dylib', bridge_lib)

    launched = {}
    after_custodian_exit = []
    ports = gateway_ports(monkeypatch)
    from tests.curator_stand_in import script as curator_script

    def sdl_player(body: dict):
        turn = sum(1 for message in body['messages'] if message.get('role') == 'assistant')
        return [
            [('computer_observe', {'intent': 'Look at the compiled SDL fixture'})],
            [('computer_input', {'actions': [dict(type='key', key='RIGHT', modifiers=[])], 'intent': 'Send RIGHT'})],
            [('computer_observe', {'intent': 'Observe updated SDL frame'})],
            [('computer_input', {'actions': [dict(type='key', key='ESC', modifiers=[])], 'intent': 'Exit SDL fixture'})],
            [('player_finish', {'summary': 'Exited the SDL fixture cleanly.',
                                'intent': 'Finish after normal SDL exit', 'disposition': 'task_complete',
                                'report': 'Observed SDL frame, pressed RIGHT, exited via ESC.',
                                'source_ids': [], 'control_id': None})],
        ][turn]

    def tracked_curator(body: dict):
        custodian = launched.get('custodian')
        if custodian is not None:
            custodian.wait(timeout=15)
            after_custodian_exit.append(custodian.poll() is not None)
        return curator_script(body['messages'])

    with OpenRouterStandIn(player=sdl_player, curator=tracked_curator, usage=long_context) as stand_in:
        curator = dict(schema='curator-runner-config/4', arm='terra', service_tier='default',
                       knowledge_root=str(tmp_path / '.runtime/knowledge/dress-sdl'),
                       upstream=stand_in.origin, trigger_steps=20, ceiling_steps=20,
                       poll_seconds=.1, watch_seconds=.1, hygiene=dict(enabled=False))
        run, profile = live_package(tmp_path, curator=curator, live=True)
        # Rebind target.json and library/native pins to the exact-HEAD compiled SDL fixture + bridge.dylib.
        sdl_target = dict(
            argv=[str(fixture_bin), str(run / 'sdl-events.jsonl'), '--hidden', '--exit-after-ms', '30000'],
            cwd=str(run),
            env=dict(DYLD_FRAMEWORK_PATH=str(resources), DYLD_LIBRARY_PATH=str(resources)),
        )
        (run / 'target.json').write_text(json.dumps(sdl_target))
        profile['files']['target.json'] = file_sha256(run / 'target.json')
        profile['native'] = dict(path=str(fixture_bin), sha256=file_sha256(fixture_bin))
        profile['library'] = dict(path=str(bridge_lib), sha256=file_sha256(bridge_lib))
        selected = {k: v for k, v in profile.items()
                    if k not in ('schema', 'lineage', 'storage', 'recovery', 'finish_up')}
        (run / 'manifest.json').unlink()
        lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
        freeze_manifest(run, selected, lineage.read_config(), root=tmp_path)

        def observe(ended):
            wait_until(lambda: (run / 'private/admission-release.json').exists(), 'SDL admission release',
                       60, ended=ended)
            assert launched['curator'].poll() is None and launched['viewer'].poll() is None

        terminal, _ = supervise_while(observe, run, ports, popen=custodian_at(tmp_path, launched),
                                      root=tmp_path, upstream_override=stand_in.origin)
        curator_requests = stand_in.lane_requests('curator')
    assert terminal['outcome'] == 'completed', terminal
    receipt = json.loads((run / 'receipt.json').read_bytes())
    assert receipt['custody']['normal_native_exit_zero'] is True
    assert curator_requests and all(after_custodian_exit)
    final_status = json.loads((run / 'curator-runner/status.json').read_bytes())
    assert final_status['drain']['state'] == 'drained'
    assert final_status['drain']['target_settled_through'] == receipt['store_seal']['settled_through']
    resumed = campaign_resume.prepare_resume(run, root=tmp_path)
    assert resumed['key'] == lineage.key
