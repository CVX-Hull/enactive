"""Local publishing protects retained evidence and verifies both link collections."""

import argparse
import json
import os

import pytest

from tools import evidence, storage_media

STUDY = 'day-one'
SOURCE = 'production/episode cut.mp4'
CONTENT = b'simulated retained media'


@pytest.fixture
def media(tmp_path, monkeypatch):
    runtime = tmp_path / '.runtime'
    manifests = tmp_path / 'data/evidence'
    incoming = tmp_path / 'incoming'
    incoming.mkdir()
    (incoming / 'episode cut.mp4').write_bytes(CONTENT)
    evidence.seal(STUDY, [('production', incoming, 'incoming')], ['docs/overview.md'], 'fixture',
                  store=runtime / 'evidence', manifests=manifests)
    # A linked worktree may have an older or unmerged index.
    monkeypatch.setattr(evidence, 'MANIFESTS', tmp_path / 'unrelated-worktree/data/evidence')
    parser = argparse.ArgumentParser()
    storage_media.add_commands(parser.add_subparsers(required=True))

    def run(*argv):
        args = parser.parse_args(argv)
        return args.handler(args, runtime)

    return runtime, manifests, run


def test_publishes_relative_links_in_both_collections_and_retries_without_replacing(media):
    runtime, _, run = media
    for collection, name in (('assets', 'episode.mp4'), ('releases', 'willowdale/day-one/episode.mp4')):
        assert run('publish', collection, name, STUDY, SOURCE) == 0
        link = runtime / collection / name
        raw_target = os.readlink(link)
        assert raw_target == os.path.relpath(runtime / 'evidence' / STUDY / SOURCE, start=link.parent)
        assert link.read_bytes() == CONTENT
        identity = link.lstat().st_ino
        assert run('publish', collection, name, STUDY, SOURCE) == 0
        assert link.lstat().st_ino == identity
        assert not (link.stat().st_mode & 0o222)
    assert run('verify-links') == 0


@pytest.mark.parametrize('existing', ['regular', 'dangling', 'unrelated', 'directory'])
def test_publish_refuses_to_replace_an_existing_destination(media, existing, capsys):
    runtime, _, run = media
    assets = runtime / 'assets'
    assets.mkdir()
    destination = assets / 'episode.mp4'
    if existing == 'regular':
        destination.write_bytes(CONTENT)
    elif existing == 'directory':
        destination.mkdir()
    else:
        target = runtime / 'original.mp4'
        if existing == 'unrelated':
            target.write_bytes(CONTENT)
        destination.symlink_to(target)
    identity = destination.lstat().st_ino

    assert run('publish', 'assets', destination.name, STUDY, SOURCE) == 1
    assert 'destination already exists' in capsys.readouterr().err
    assert destination.lstat().st_ino == identity


@pytest.mark.parametrize('name,study,filename', [
    ('../episode.mp4', STUDY, SOURCE),
    ('/episode.mp4', STUDY, SOURCE),
    ('willowdale//episode.mp4', STUDY, SOURCE),
    ('willowdale/./episode.mp4', STUDY, SOURCE),
    ('willowdale/episode.mp4', '../day-one', SOURCE),
    ('willowdale/episode.mp4', STUDY, 'production/../episode.mp4'),
    ('willowdale/episode.mp4', STUDY, '/episode.mp4'),
])
def test_publish_refuses_noncanonical_paths(media, name, study, filename):
    runtime, _, run = media
    assert run('publish', 'assets', name, study, filename) == 1
    assert not (runtime / 'assets').exists()


@pytest.mark.parametrize('location', ['evidence', 'study', 'source-directory', 'source-file',
                                      'collection', 'destination-directory'])
def test_publish_refuses_symlink_ancestors_and_sources(media, tmp_path, location):
    runtime, _, run = media
    source = runtime / 'evidence' / STUDY / SOURCE
    linked = {
        'evidence': runtime / 'evidence',
        'study': runtime / 'evidence' / STUDY,
        'source-directory': source.parent,
        'source-file': source,
        'collection': runtime / 'assets',
        'destination-directory': runtime / 'assets' / 'willowdale',
    }[location]
    outside = tmp_path / 'outside'
    linked.parent.mkdir(exist_ok=True)
    linked.parent.chmod(0o755)
    if linked.exists():
        if linked.is_dir():
            linked.chmod(0o755)  # macOS updates the moved directory's parent entry
        linked.rename(outside)
    else:
        outside.mkdir()
    linked.symlink_to(outside)

    assert run('publish', 'assets', 'willowdale/episode.mp4', STUDY, SOURCE) == 1
    assert not (runtime / 'assets' / 'willowdale' / 'episode.mp4').exists()


@pytest.mark.parametrize('change,reason', [
    ('remove', 'No such file'),
    ('content', 'file content differs'),
    ('permission', 'read-only sealed file'),
    ('manifest', 'manifest missing or changed'),
    ('availability', 'not indexed as present'),
])
def test_verify_links_reports_lost_or_changed_evidence(media, capsys, change, reason):
    runtime, manifests, run = media
    assert run('publish', 'releases', 'day-one.mp4', STUDY, SOURCE) == 0
    source = runtime / 'evidence' / STUDY / SOURCE
    if change == 'remove':
        source.parent.chmod(0o755)
        source.unlink()
    elif change == 'content':
        source.chmod(0o644)
        source.write_bytes(CONTENT[::-1])
        source.chmod(0o444)
    elif change == 'permission':
        source.chmod(0o644)
    elif change == 'manifest':
        with (manifests / f'{STUDY}.sha256').open('a') as manifest:
            manifest.write(f'{"0" * 64}  extra.mp4\n')
    else:
        index = evidence.read_index(manifests)
        index['studies'][STUDY]['availability'] = 'removed'
        (manifests / 'index.json').write_text(json.dumps(index), encoding='utf-8')

    assert run('verify-links') == 1
    assert reason in capsys.readouterr().err


def test_verify_links_reports_unrelated_paths_and_continues_in_both_collections(media, capsys):
    runtime, _, run = media
    assert run('publish', 'assets', 'good.mp4', STUDY, SOURCE) == 0
    assert run('publish', 'releases', 'good.mp4', STUDY, SOURCE) == 0
    (runtime / 'assets' / 'foreign.mp4').symlink_to('../outside.mp4')
    (runtime / 'assets' / 'absolute.mp4').symlink_to(runtime / 'evidence' / STUDY / SOURCE)
    (runtime / 'assets' / 'store').symlink_to('../evidence')
    (runtime / 'releases' / 'copy.mp4').write_bytes(CONTENT)
    (runtime / 'releases' / 'unlisted.mp4').symlink_to(f'../evidence/{STUDY}/unlisted.mp4')

    assert run('verify-links') == 1
    errors = capsys.readouterr().err
    assert all(name in errors for name in ('foreign.mp4', 'absolute.mp4', '/store', 'copy.mp4', 'unlisted.mp4'))
    assert 'good.mp4' not in errors


def test_worktree_audit_uses_main_manifest_and_citation_root(media, monkeypatch):
    from tools import storage
    runtime, _, run = media
    assert run('publish', 'assets', 'episode.mp4', STUDY, SOURCE) == 0
    monkeypatch.setattr(evidence, 'default_store', lambda: runtime / 'evidence')
    assert storage.main(['audit']) == 1  # main checkout has no citing record yet
    (runtime.parent / 'docs').mkdir()
    (runtime.parent / 'docs/overview.md').touch()
    assert storage.main(['audit']) == 0
