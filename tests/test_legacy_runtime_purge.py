"""S-MIGRATION negative tests: retired live paths stay removed (#1187).

The live curator, Sleep and lineage tools do not import the offline shadow replay tool, accept only the
current campaign contracts, and no longer carry the grooming session kind, the resume template option or
the seven-day start coupling.
"""
from __future__ import annotations

import ast
import builtins
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from harness.curator import session
from harness.viewer import curator_ops, curator_runner
from tests.test_campaign_resume import clean_admission, convert, put, rebind, update_manifest_pin  # noqa: F401
from tests.test_sleep_consolidation import wake  # noqa: F401
from tools import campaign_resume, lineage_head, starts
from tools.curator_host import sleep

ROOT = Path(__file__).resolve().parents[1]
LIVE_MODULES = ('tools/curator_host/live_runner.py', 'tools/curator_host/sleep.py', 'tools/curator_host/sleep_model.py',
                'tools/lineage_head.py', 'tools/campaign_resume.py', 'tools/campaign_supervision.py', 'tools/evaluate.py')


def imported_modules(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ''
            found.add(base)
            found.update(f'{base}.{alias.name}' for alias in node.names)
    return found


@pytest.mark.parametrize('relative', LIVE_MODULES)
def test_live_modules_do_not_import_the_shadow_replay_tool(relative):
    assert 'tools.curator_host.shadow' not in imported_modules(ROOT / relative)


def test_live_imports_and_default_evaluation_leave_offline_modules_unloaded(tmp_path):
    from tests.test_evaluation_core import main_scenario

    run = main_scenario(tmp_path / 'run')
    assert json.loads((run / 'manifest.json').read_text())['schema'] == 'campaign-run/16'
    code = f"""
import sys, importlib
from argparse import Namespace
from pathlib import Path
sys.path.insert(0, {str(ROOT)!r})
for name in {[m[:-3].replace("/", ".") for m in LIVE_MODULES]!r}:
    importlib.import_module(name)
from tools.evaluate import evaluate_run, load_binding
result = evaluate_run(Namespace(paths=[Path({str(run)!r})], root=Path({str(tmp_path / 'evaluation')!r}),
                                memory=None, arm=None, replace=False), load_binding('cdda'))
assert Path(result['record']).is_file() and result['metrics'], result
assert 'tools.curator_host.shadow' not in sys.modules
assert not any(m == 'harness.historical' or m.startswith('harness.historical.') for m in sys.modules)
"""
    result = subprocess.run([sys.executable, '-I', '-c', code], cwd=ROOT, capture_output=True, text=True,
                            env={'PATH': '/usr/bin:/bin'})
    assert result.returncode == 0, result.stderr


def retire_member(run, member, manifest, receipt):
    if member == 'manifest':
        manifest['schema'] = 'campaign-run/15'
        put(run / 'manifest.json', manifest)
        update_manifest_pin(run)
    if member == 'receipt':
        receipt['schema'] = 'campaign-receipt/7'
    if member == 'driver':
        receipt['driver']['schema'] = 'player-driver/7'
    put(run / 'receipt.json', receipt)
    terminal = campaign_resume._object(run / 'watch-terminal.json')
    put(run / 'watch-terminal.json', dict(terminal, custodian_receipt=receipt))


@pytest.mark.parametrize('member,diagnostic', [
    ('manifest', 'unsupported Wake campaign schema'),
    ('receipt', 'expected campaign-receipt/8'),
    ('driver', 'unsupported Wake driver schema'),
])
def test_sleep_refuses_each_retired_contract(wake, member, diagnostic):  # noqa: F811
    run, runtime, _, _ = wake
    retire_member(run, member, campaign_resume._object(run / 'manifest.json'),
                  campaign_resume._object(run / 'receipt.json'))
    with pytest.raises(ValueError, match=diagnostic):
        sleep.read_wake_range([run], runtime)


@pytest.mark.parametrize('index', ['absent', 'malformed'])
def test_sleep_reads_current_runs_without_the_archive_index(wake, tmp_path, monkeypatch, index):  # noqa: F811
    run, runtime, _, session_id = wake
    archive = tmp_path / 'archive-sessions.json'
    if index == 'malformed':
        archive.write_text('{not json')
    from harness.historical import archive as historical_archive
    monkeypatch.setattr(historical_archive, 'ARCHIVE_INDEX', archive)
    real_open, real_path_open = builtins.open, Path.open

    def refuse(file):
        assert Path(file).name != 'archive-sessions.json', file

    def checked_open(file, *args, **kwargs):
        if isinstance(file, (str, Path)):
            refuse(file)
        return real_open(file, *args, **kwargs)

    def checked_path_open(self, *args, **kwargs):
        refuse(self)
        return real_path_open(self, *args, **kwargs)

    monkeypatch.setattr(builtins, 'open', checked_open)
    monkeypatch.setattr(Path, 'open', checked_path_open)
    selected, = sleep.read_wake_range([run], runtime)
    assert selected.session == session_id


@pytest.mark.parametrize('member,diagnostic', [
    ('manifest', 'Unsupported predecessor campaign schema'),
    ('receipt', 'expected campaign-receipt/8'),
    ('driver', 'clean driver settlement and complete spend'),
])
def test_lineage_conversion_refuses_each_retired_contract(tmp_path, clean_admission, member, diagnostic):  # noqa: F811
    args, profile, receipt, userdir, _ = clean_admission
    retire_member(args.run, member, profile, receipt)
    rebind(args.run, receipt, userdir, root=tmp_path)
    with pytest.raises(ValueError, match=diagnostic):
        convert(args, tmp_path)
    assert not list((tmp_path / '.runtime/lineages').rglob('head.json'))


@pytest.mark.parametrize('operation', ['advance', 'relocate'])
def test_retired_head_is_rejected_before_writing(tmp_path, clean_admission, monkeypatch, capsys, operation):  # noqa: F811
    args, _, _, _, _ = clean_admission
    head = convert(args, tmp_path)
    lineage = lineage_head.Lineage(tmp_path / '.runtime', head['lineage_key'])
    head_path = lineage.path / 'head.json'
    snapshot = lineage.path / 'heads/1.json'
    retired = dict(head, contracts=dict(head['contracts'], campaign_run='campaign-run/15'))
    for path in (head_path, snapshot):
        put(path, retired)
    raw = head_path.read_bytes()
    previous = hashlib.sha256(raw).hexdigest()
    if operation == 'advance':
        candidate = dict(head, previous_sha256=previous, sequence=2, generation=2)
        with pytest.raises(ValueError, match='Lineage head uses retired contracts'):
            lineage.advance(candidate, previous_sha256=previous, sequence=1)
    else:
        from functools import partial
        from tests.test_lineage_head import seal_run

        retained, _ = seal_run(tmp_path, args.run, 'retained-checkpoint')
        monkeypatch.setattr(lineage_head, 'convert', partial(lineage_head.convert, root=tmp_path))
        with pytest.raises(SystemExit) as stopped:
            lineage_head.main(['convert', '--run', str(retained), '--relocate'])
        assert stopped.value.code == 1
        assert 'Lineage head uses retired contracts' in capsys.readouterr().err
    assert head_path.read_bytes() == snapshot.read_bytes() == raw
    assert list((lineage.path / 'heads').iterdir()) == [snapshot]


def test_spend_rejects_a_persisted_grooming_reservation(tmp_path):
    from tests.test_spend_authorization import LINEAGE, envelope

    ledger = envelope(tmp_path)
    ledger.reserve('recorded', 'curator', LINEAGE, '0.2', {})
    with closing(sqlite3.connect(ledger.path)) as db, db:
        db.execute("UPDATE reservation SET lane='grooming' WHERE reservation_key='recorded'")
    with pytest.raises(ValueError, match='Unsupported spend authorization lane.*grooming'):
        ledger.status()


def test_viewer_rejects_a_persisted_grooming_runner_kind(tmp_path):
    path = tmp_path / 'status.json'
    put(path, dict(schema=curator_runner.SCHEMA, state='in-session',
                   current=dict(session_kind='grooming')))
    status = curator_runner.status(path, now=1)
    assert status['source_status'] == 'available'
    assert status['status']['current']['session_kind'] == curator_runner.UNKNOWN


def test_viewer_does_not_relabel_a_persisted_grooming_summary(tmp_path):
    group, label = 'curation', 'hygiene-01234567'
    directory = tmp_path.joinpath(*curator_ops.SESSIONS, group, label)
    directory.mkdir(parents=True)
    path = directory / 'summary.json'
    put(path, dict(session_kind='grooming'))
    assert curator_ops._compact(tmp_path, group, label)['session_kind'] is None
    put(path, dict(session_kind='hygiene'))
    assert curator_ops._compact(tmp_path, group, label)['session_kind'] == 'hygiene'


def test_curator_sessions_refuse_the_retired_grooming_kind(tmp_path):
    from tests.test_curator_gate import make_repo

    assert session.check.SESSION_KINDS == frozenset(('admission', 'hygiene'))
    with pytest.raises(session.SessionError, match='unknown session kind'):
        session.run_session(make_repo(tmp_path), [], session.SessionConfig(argv=('unused',)), session_kind='grooming')


def test_resume_refuses_the_retired_template_option(tmp_path, capsys):
    with pytest.raises(SystemExit) as stopped:
        campaign_resume.main(['resume', '--world', 'w', '--lineage', 'l', '--out', str(tmp_path / 'out'),
                              '--template', str(tmp_path), '--spend-authorization', 'a', '--spend-limit-usd', '1'])
    assert stopped.value.code != 0
    assert 'unrecognized arguments: --template' in capsys.readouterr().err


def test_starts_require_an_explicit_source_study(capsys):
    assert not hasattr(starts, 'STUDY') and not hasattr(starts, 'PLAYER_STORE')
    with pytest.raises(SystemExit) as stopped:
        starts.main(['create', 'a-descriptive-start'])
    assert stopped.value.code != 0
    assert '--from' in capsys.readouterr().err
    assert '397-seven-day' not in (ROOT / 'tools/starts.py').read_text()
