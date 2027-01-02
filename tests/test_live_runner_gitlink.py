"""Reject unsafe knowledge roots and tagged gitlinks before starting the live runner."""
import json

import pytest

from harness.curator.knowledge import KnowledgeError, Repository, _git
from tools.curator_host import live_runner


def poison_v0(repo):
    repo.ensure()
    original = repo.tag_commit('v0')
    _git(repo.path, 'update-index', '--add', '--cacheinfo', f'160000,{original},nested')
    _git(repo.path, 'commit', '--amend', '-qm', 'Fixture gitlink')
    _git(repo.path, 'tag', '-f', 'v0')
    _git(repo.path, 'update-index', '--force-remove', 'nested')


@pytest.fixture
def runner_config(tmp_path):
    runtime = tmp_path / '.runtime'
    boundary = runtime / 'state/knowledge'
    knowledge = boundary / 'family/root'
    knowledge.mkdir(parents=True)
    config = tmp_path / 'curator.json'
    config.write_text(json.dumps(dict(schema=live_runner.CONFIG_SCHEMA, knowledge_root=str(knowledge), arm='terra')))
    return runtime, boundary, knowledge, config


@pytest.mark.parametrize('level', ['root', 'ancestor', 'boundary'])
def test_read_config_rejects_any_git_entry_within_knowledge_boundary(runner_config, level):
    runtime, boundary, root, config = runner_config
    directory = {'root': root, 'ancestor': root.parent, 'boundary': boundary}[level]
    (directory / '.git').symlink_to(directory / 'missing')
    with pytest.raises(live_runner.ConfigError, match='inside a Git repository'):
        live_runner.read_config(config, runtime)


def test_read_config_ignores_git_above_knowledge_boundary(runner_config):
    runtime, _, root, config = runner_config
    (runtime.parent / '.git').mkdir()
    assert live_runner.read_config(config, runtime)['knowledge_root'] == root


def test_startup_rejects_poisoned_v0_before_starting_sessions(runner_config, monkeypatch, capsys):
    runtime, _, root, config = runner_config
    repo = Repository(root, live_runner.DEFAULT_BINDING)
    poison_v0(repo)
    with pytest.raises(KnowledgeError, match='snapshot contains a non-regular file.*gitlink 160000'):
        repo.ensure()

    run = runtime / 'run'
    run.mkdir()
    directory = run / live_runner.RUNNER_DIRECTORY
    monkeypatch.setattr(live_runner, 'delivery_target', lambda *_, **__: (False, None, None, None, 'fixture'))
    with monkeypatch.context() as signals:
        signals.setattr(live_runner.signal, 'signal', lambda *_: None)
        assert live_runner.main(['--run', str(run), '--directory', str(directory), '--config', str(config),
                                 '--session', 'fixture', '--runtime-root', str(runtime)]) == live_runner.FAILED
    assert 'gitlink 160000' in capsys.readouterr().err
    assert not directory.exists()
