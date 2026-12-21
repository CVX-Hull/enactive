import json
import subprocess
import traceback
from functools import partial
from unittest.mock import Mock

import pytest

from tools import campaign_supervision, credentials


@pytest.fixture
def mapping(tmp_path):
    path = tmp_path / 'credentials.json'
    path.write_text(json.dumps({'KEY': {'keychain_service': 'test-service'}}))
    return path


@pytest.fixture
def run():
    return Mock(side_effect=AssertionError('unexpected Keychain call'))


def test_environment_bypasses_invalid_map_and_keychain(mapping, run):
    mapping.write_text('invalid JSON')
    options = dict(environ={'KEY': 'fake-env-secret'}, mapping=mapping, run=run)
    assert credentials.credential('KEY', **options) == 'fake-env-secret'
    assert credentials.require_credential('KEY', **options) == 'fake-env-secret'
    run.assert_not_called()


def test_missing_map_and_name(mapping, run):
    options = dict(environ={}, mapping=mapping, run=run)
    assert credentials.credential('UNKNOWN', **options) is None
    mapping.unlink()
    assert credentials.read_credential_map(mapping) == {}
    assert credentials.credential('KEY', **options) is None
    with pytest.raises(ValueError, match='KEY') as error:
        credentials.require_credential('KEY', **options)
    assert str(mapping) in str(error.value)
    run.assert_not_called()


def test_keychain_lookup_validates_only_the_requested_entry(mapping, run):
    mapping.write_text(json.dumps({'KEY': {'keychain_service': 'test-service'}, 'OTHER': None}))
    run.side_effect = None
    run.return_value = subprocess.CompletedProcess([], 0, 'fake-keychain-secret\n', '')
    assert credentials.credential('KEY', environ={'KEY': ''}, mapping=mapping, run=run) == 'fake-keychain-secret'
    run.assert_called_once_with(
        ['/usr/bin/security', 'find-generic-password', '-s', 'test-service', '-w'],
        capture_output=True, text=True, timeout=60,
    )
    with pytest.raises(ValueError, match='Invalid credential map entry for OTHER'):
        credentials.read_credential_map(mapping)


@pytest.mark.parametrize('shape', ['malformed', 'directory', 'dangling', 'symlink', 'oversized'])
def test_invalid_map_file_fails_closed(shape, mapping, run):
    if shape == 'malformed':
        mapping.write_text('{"KEY":"fake-secret"')
    elif shape == 'directory':
        mapping.unlink()
        mapping.mkdir()
    elif shape in {'dangling', 'symlink'}:
        target = mapping.with_name('target.json')
        if shape == 'symlink':
            mapping.rename(target)
        else:
            mapping.unlink()
        mapping.symlink_to(target)
    else:
        mapping.write_text(' ' * 65537)
    with pytest.raises(ValueError, match='is not a bounded regular JSON file'):
        credentials.read_credential_map(mapping)
    with pytest.raises(ValueError, match='is not a bounded regular JSON file'):
        credentials.credential('KEY', environ={}, mapping=mapping, run=run)
    run.assert_not_called()


def test_non_object_json(mapping, run):
    mapping.write_text('[]')
    with pytest.raises(ValueError, match='must be a JSON object'):
        credentials.read_credential_map(mapping)
    with pytest.raises(ValueError, match='must be a JSON object'):
        credentials.credential('KEY', environ={}, mapping=mapping, run=run)
    run.assert_not_called()


@pytest.mark.parametrize('name', ['', 'X' * 129, 'KEY SPACE', 'KEY\u00a0SPACE', 'KEY\x7f', 'KEY\x00'])
def test_invalid_names(mapping, name):
    mapping.write_text(json.dumps({name: {'keychain_service': 'test-service'}}))
    with pytest.raises(ValueError, match='Invalid credential map entry name'):
        credentials.read_credential_map(mapping)


@pytest.mark.parametrize('entry', [
    'fake-secret', {'api_key': 'fake-secret'}, {'keychain_service': 'test-service', 'api_key': 'fake-secret'},
    *({'keychain_service': value} for value in ['', 'a' * 257, 'a\nb', 'a\rb', 'a\0b', 123]),
])
def test_invalid_entries(mapping, run, entry):
    mapping.write_text(json.dumps({'KEY': entry}))
    with pytest.raises(ValueError, match='Invalid credential map entry for KEY') as error:
        credentials.credential('KEY', environ={}, mapping=mapping, run=run)
    assert 'fake-secret' not in str(error.value)
    run.assert_not_called()


@pytest.mark.parametrize('failure', ['timeout', 'nonzero', 'empty'])
def test_lookup_failure_never_reports_subprocess_output(failure, mapping, run, capsys):
    secret = 'fake-keychain-secret'
    if failure == 'timeout':
        run.side_effect = subprocess.TimeoutExpired('security', 60, output=secret, stderr=secret)
    else:
        run.side_effect = None
        run.return_value = subprocess.CompletedProcess([], 1, secret, secret) if failure == 'nonzero' else (
            subprocess.CompletedProcess([], 0, '\n', secret)
        )
    message = 'timed out' if failure == 'timeout' else 'is unavailable'
    with pytest.raises(ValueError, match=message) as error:
        credentials.credential('KEY', environ={}, mapping=mapping, run=run)
    assert secret not in ''.join(traceback.format_exception(error.value))
    assert capsys.readouterr() == ('', '')


def test_environment_status_reports_nonempty_and_falls_through_on_empty(mapping, run):
    mapping.write_text('invalid JSON')
    status = credentials.credential_status('KEY', environ={'KEY': 'fake-secret'}, mapping=mapping, run=run)
    assert status == dict(name='KEY', source='env', keychain_service=None, present=True, mapping=str(mapping))
    assert 'fake-secret' not in json.dumps(status)
    run.assert_not_called()

    mapping.write_text(json.dumps({'KEY': {'keychain_service': 'test-service'}}))
    run.side_effect = None
    run.return_value = subprocess.CompletedProcess([], 0, 'ignored', '')
    empty_status = credentials.credential_status('KEY', environ={'KEY': ''}, mapping=mapping, run=run)
    assert empty_status == dict(name='KEY', source='keychain', keychain_service='test-service',
                                present=True, mapping=str(mapping))
    run.assert_called_once_with(
        ['/usr/bin/security', 'find-generic-password', '-s', 'test-service'],
        capture_output=True, text=True, timeout=15,
    )
    unmapped = credentials.credential_status('OTHER', environ={'OTHER': ''}, mapping=mapping, run=run)
    assert unmapped == dict(name='OTHER', source=None, keychain_service=None, present=False, mapping=str(mapping))


@pytest.mark.parametrize('returncode', [0, 1])
def test_keychain_status_does_not_request_password(mapping, run, returncode):
    run.side_effect = None
    run.return_value = subprocess.CompletedProcess([], returncode, 'ignored-output', 'ignored-error')
    status = credentials.credential_status('KEY', environ={}, mapping=mapping, run=run)
    assert status == dict(name='KEY', source='keychain', keychain_service='test-service',
                          present=returncode == 0, mapping=str(mapping))
    run.assert_called_once_with(
        ['/usr/bin/security', 'find-generic-password', '-s', 'test-service'],
        capture_output=True, text=True, timeout=15,
    )


@pytest.mark.parametrize(('names', 'code'), [([], 0), (['KEY', 'ENV_KEY'], 0), (['KEY', 'MISSING'], 1)])
def test_check_cli_only_prints_metadata(names, code, mapping, run, monkeypatch, capsys):
    run.side_effect = None
    run.return_value = subprocess.CompletedProcess([], 0, 'fake-keychain-secret', '')
    monkeypatch.setattr(credentials, 'CREDENTIALS', mapping)
    monkeypatch.setattr(credentials, 'credential_status',
                        partial(credentials.credential_status, environ={'ENV_KEY': 'fake-env-secret'}, run=run))
    monkeypatch.setattr(credentials, 'credential', Mock(side_effect=AssertionError('unexpected credential read')))
    assert credentials.main(['check', *names]) == code
    captured = capsys.readouterr()
    assert captured.err == ''
    assert 'secret' not in captured.out
    statuses = json.loads(captured.out)
    assert [status['name'] for status in statuses] == (names or ['KEY'])
    assert [status['present'] for status in statuses] == [name != 'MISSING' for name in (names or ['KEY'])]
    run.assert_called_once()
    assert '-w' not in run.call_args.args[0]


def test_check_cli_exits_nonzero_when_no_credentials_mapped(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(credentials, 'CREDENTIALS', tmp_path / 'missing.json')
    assert credentials.main(['check']) == 1
    captured = capsys.readouterr()
    assert captured.err == ''
    assert json.loads(captured.out) == []


def test_supervisor_uses_shared_credential_resolver():
    assert campaign_supervision.credential is credentials.credential
