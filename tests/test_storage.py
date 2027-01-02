"""A survey must not traverse published links or hide unclassified work."""
import json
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
