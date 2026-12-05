"""S-MIGRATION negative tests: retired live paths stay removed (#1187).

The live curator, Sleep and lineage tools do not import the offline shadow replay tool, accept only the
current campaign contracts, and no longer carry the grooming session kind, the resume template option or
the seven-day start coupling.
"""
from __future__ import annotations

import ast
import builtins
from pathlib import Path
import subprocess
import sys

import pytest

from harness.curator import session
from harness.evaluation.core import sources
from tests.test_campaign_resume import clean_admission, convert, put, rebind, update_manifest_pin  # noqa: F401
from tests.test_sleep_consolidation import wake  # noqa: F401
from tools import campaign_resume, starts
from tools.curator_host import sleep

ROOT = Path(__file__).resolve().parents[1]
LIVE_MODULES = ('tools/curator_host/live_runner.py', 'tools/curator_host/sleep.py', 'tools/curator_host/sleep_model.py',
                'tools/lineage_head.py', 'tools/campaign_resume.py')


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


def test_importing_live_modules_leaves_shadow_unloaded():
    code = (f'import sys, importlib\nsys.path.insert(0, {str(ROOT)!r})\n'
            f'for name in {[m[:-3].replace("/", ".") for m in LIVE_MODULES]!r}:\n'
            '    importlib.import_module(name)\n'
            "assert 'tools.curator_host.shadow' not in sys.modules\n")
    result = subprocess.run([sys.executable, '-I', '-c', code], cwd=ROOT, capture_output=True, text=True,
                            env={'PATH': '/usr/bin:/bin'})
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize('retired', ['manifest', 'receipt'])
def test_sleep_refuses_retired_contracts(wake, retired):  # noqa: F811
    run, runtime, _, _ = wake
    path = run / ('manifest.json' if retired == 'manifest' else 'receipt.json')
    value = campaign_resume._object(path)
    put(path, dict(value, schema='campaign-run/15' if retired == 'manifest' else 'campaign-receipt/7'))
    with pytest.raises(ValueError):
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


@pytest.mark.parametrize('schemas', [('campaign-run/15', 'campaign-receipt/7', 'player-driver/7')])
def test_lineage_conversion_refuses_retired_contracts(tmp_path, clean_admission, schemas):  # noqa: F811
    args, profile, receipt, userdir, _ = clean_admission
    profile['schema'], receipt['schema'], receipt['driver']['schema'] = schemas
    put(args.run / 'manifest.json', profile)
    update_manifest_pin(args.run)
    rebind(args.run, receipt, userdir, root=tmp_path)
    with pytest.raises(ValueError, match='Unsupported predecessor campaign schema'):
        convert(args, tmp_path)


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
