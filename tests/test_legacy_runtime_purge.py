"""S-MIGRATION negative tests: retired live paths stay removed (#1187).

The live curator, Sleep and lineage tools do not import the offline shadow replay tool, accept only the
current campaign contracts, and no longer carry the grooming session kind, the resume template option or
the seven-day start coupling.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path
import subprocess
import sys

import pytest

from harness.curator import session
from harness.viewer import curator_ops, curator_runner
from tools import campaign_resume, starts

def put(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value))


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
    assert json.loads((run / 'manifest.json').read_text())['schema'] == 'campaign-run/17'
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


def test_spend_refuses_the_retired_grooming_lane(tmp_path):
    from tests.test_spend_authorization import hold, make
    from tools import spend_authorization

    assert spend_authorization.LANES == frozenset(('player', 'reflection', 'curator', 'sleep'))
    ledger = make(tmp_path)
    with pytest.raises(ValueError, match="Unsupported spend lane 'grooming'"):
        hold(ledger, lane='grooming')
    assert ledger.status()['holds'] == []


def test_viewer_projects_no_persisted_grooming_runner_kind(tmp_path):
    path = tmp_path / 'status.json'
    put(path, dict(schema=curator_runner.SCHEMA, session='a' * 32, state='in-session',
                   current=dict(session_kind='grooming')))
    status = curator_runner.status(path, now=1)
    assert status['source_status'] == 'available'
    assert 'current' not in status['status'] and 'grooming' not in json.dumps(status['status'])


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
        campaign_resume.main(['resume', '--run', str(tmp_path / 'run'), '--template', str(tmp_path)])
    assert stopped.value.code != 0
    assert 'unrecognized arguments: --template' in capsys.readouterr().err


def test_starts_require_an_explicit_source_study(capsys):
    assert not hasattr(starts, 'STUDY') and not hasattr(starts, 'PLAYER_STORE')
    with pytest.raises(SystemExit) as stopped:
        starts.main(['create', 'a-descriptive-start'])
    assert stopped.value.code != 0
    assert '--from' in capsys.readouterr().err
    assert '397-seven-day' not in (ROOT / 'tools/starts.py').read_text()
