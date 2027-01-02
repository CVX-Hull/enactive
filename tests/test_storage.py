"""A survey must not traverse published links or hide unclassified work."""
import json
import os
from tools import storage


def test_status_separates_links_and_unknown_files(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(storage, 'ROOT', tmp_path)
    root = tmp_path / '.runtime'
    (root / 'assets').mkdir(parents=True)
    original = root / 'incoming'
    original.write_bytes(b'123')
    (root / 'assets/picture').symlink_to(original)
    assert storage.main(['status', '--json']) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['unclassified'] == ['incoming']
    assert report['usage']['incoming']['bytes'] == 3
    assert report['usage']['assets'] == dict(bytes=0, files=0, links=1)
    assert report['free_bytes'] > 0

def test_survey_counts_long_fixture_paths_without_following_links(tmp_path):
    fd = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for _ in range(10):
            name = 'd' * 120
            os.mkdir(name, dir_fd=fd)
            nested = os.open(name, os.O_RDONLY | os.O_DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = nested
        with open('payload', 'wb', opener=lambda name, flags: os.open(name, flags, dir_fd=fd)) as stream:
            stream.write(b'data')
        os.symlink(tmp_path, 'parent', dir_fd=fd)
        assert storage._usage(tmp_path) == dict(bytes=4, files=1, links=1)
    finally:
        os.close(fd)
