"""Protect the spectator's shared schema identifiers from drift."""

import ast
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from harness import contracts
from harness.viewer.delivered import _published
from tools.check import BROWSER_SUITES, check_contract_literals


def test_contract_generator_checks_the_current_file_and_reports_drift(tmp_path):
    command = [sys.executable, '-m', 'harness.contracts']
    current = subprocess.run([*command, '--check'], cwd=contracts.ROOT, capture_output=True, text=True)
    assert current.returncode == 0, current.stderr

    package = tmp_path / 'harness'
    package.mkdir()
    (package / '__init__.py').touch()
    shutil.copyfile(contracts.__file__, package / 'contracts.py')
    generated = tmp_path / contracts.GENERATED_PATH
    generated.parent.mkdir(parents=True)
    generated.write_bytes(contracts.render_js().replace(b'computer-status/3', b'computer-status/2'))
    drifted = subprocess.run([*command, '--check'], cwd=tmp_path, capture_output=True, text=True)
    assert drifted.returncode == 1
    assert 'web/app/contracts.js:' in drifted.stderr
    assert 'computer-status/2' in drifted.stderr and 'computer-status/3' in drifted.stderr
    assert 'python -m harness.contracts --write' in drifted.stderr
    subprocess.run([*command, '--write'], cwd=tmp_path, check=True)
    assert generated.read_bytes() == (contracts.ROOT / contracts.GENERATED_PATH).read_bytes()


@pytest.mark.parametrize('relative', ['web/app/control.js', 'harness/viewer/catalog.py',
                                      *(f'tests/{suite}.cjs' for suite in BROWSER_SUITES)])
def test_bare_contract_lint_requires_constants_except_for_browser_rejection_tests(tmp_path, relative):
    path = tmp_path / relative
    path.parent.mkdir(parents=True)
    for suite in BROWSER_SUITES:
        test_file = tmp_path / 'tests' / f'{suite}.cjs'
        test_file.parent.mkdir(exist_ok=True)
        test_file.touch()

    path.write_text("schema = 'computer-status/2'\n")
    assert check_contract_literals(tmp_path) == [
        f"{relative}:1: bare contract literal 'computer-status/2'. Import its current constant."
    ]

    imports = ("from harness.contracts import COMPUTER_STATUS\nschema = COMPUTER_STATUS\n"
               if path.suffix == '.py' else
               "import {COMPUTER_STATUS} from './contracts.js';\nconst schema = COMPUTER_STATUS;\n")
    path.write_text(imports)
    assert check_contract_literals(tmp_path) == []

    marker = '# allow-bare-contract-literal' if path.suffix == '.py' else '// allow-bare-contract-literal'
    path.write_text(f"schema = 'computer-status/2'  {marker}\n")
    assert bool(check_contract_literals(tmp_path)) == (path.suffix != '.cjs')

    path.write_text(f'schema = {contracts.COMPUTER_STATUS!r}  {marker}\n')
    assert check_contract_literals(tmp_path)


def test_contracts_only_imports_generator_stdlib_modules():
    source = ast.parse(Path(contracts.__file__).read_text())
    allowed = {'argparse', 'json', 'pathlib', 're', 'sys'}
    for node in ast.walk(source):
        if isinstance(node, ast.Import):
            assert {item.name for item in node.names} <= allowed
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module in allowed


def test_delivered_reader_accepts_current_publications_and_rejects_version_one(tmp_path):
    runner = tmp_path / 'curator-runner'
    runner.mkdir()
    current = dict(schema=contracts.CURATOR_RUNNER_VERSION, version='v2', baseline=False)
    obsolete = dict(schema='curator-runner-version/1', version='v3', baseline=True)
    (runner / 'versions.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in (current, obsolete)))
    assert _published(tmp_path) == {'v2': current}


def test_every_contract_constant_is_imported_by_a_live_module():
    import re
    root = Path(contracts.__file__).resolve().parents[1]
    imported: set[str] = set()
    for base in ('harness', 'tools'):
        for path in sorted((root / base).rglob('*.py')):
            if path.resolve() == Path(contracts.__file__).resolve():
                continue
            tree = ast.parse(path.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and (node.module == 'harness.contracts' or (node.level > 0 and node.module == 'contracts')):
                    imported.update(alias.name for alias in node.names)
    for path in sorted((root / 'web/app').rglob('*.js')):
        if path.resolve() == (root / contracts.GENERATED_PATH).resolve():
            continue
        text = path.read_text(encoding='utf-8')
        for match in re.finditer(r"import\s*\{([^}]+)\}\s*from\s*['\"]\.\/contracts\.js['\"]", text):
            for part in match.group(1).split(','):
                name = part.strip().split()[0] if part.strip() else ''
                if name:
                    imported.add(name)
    unused = [name for name in contracts.CONTRACTS if name not in imported]
    assert unused == []


def test_backtick_template_contract_literal_is_caught(tmp_path):
    (tmp_path / 'web/app').mkdir(parents=True)
    (tmp_path / 'harness/viewer').mkdir(parents=True)
    (tmp_path / 'tests').mkdir(parents=True)
    (tmp_path / 'web/app/sample.js').write_text("const s = `computer-status/2`;\n")
    assert check_contract_literals(tmp_path) == [
        "web/app/sample.js:1: bare contract literal 'computer-status/2'. Import its current constant."
    ]
