"""Preflight binds a frozen lineage and never consumes its claim."""
import json

import pytest

from harness.computer.protocol import ControlError
from tests.test_campaign_run import git, package, validate, write_manifest
from harness.player.source_index import empty_source_index
from tools import campaign_package
from harness.jsonio import file_sha256
from tools.lineage_head import Lineage


def test_only_selected_fresh_package_is_read(tmp_path):
    directory, profile = package(tmp_path)
    unrelated = tmp_path / '.runtime/historical'
    unrelated.mkdir()
    for index in range(20):
        (unrelated / f'{index}.json').write_text('{unsupported partial old data')
    assert validate(directory, tmp_path)[0] == profile
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    assert lineage.read()[0]['claim'] is None
    assert not (directory / 'watch-start.json').exists()
    assert not (directory / 'session.sqlite3').exists()


def first_unit(record):
    if not record['units']:
        record['units'].append(dict(id='a', article_id=None, fact_ids=[], withheld=False))
    return record['units'][0]


def unit_record_cases():
    return dict(
        seed=lambda r: r.update(seed=214),
        draw_marker=lambda r: r.update(draw_sha256='0' * 64),
        schema_only=lambda r: [r.pop(k) for k in ('version', 'seed', 'units', 'shared')],
        missing_field=lambda r: first_unit(r).pop('fact_ids'),
        withheld=lambda r: first_unit(r).update(withheld=True),
    )


@pytest.mark.parametrize('field', ['authorization', 'config', 'parent', 'reflection', 'withholding',
                                   *unit_record_cases()])
def test_package_rejects_wrong_lineage_authorization_or_private_policy(tmp_path, monkeypatch, field):
    directory, profile = package(tmp_path, live=field == 'withholding')
    if field == 'withholding' or field in unit_record_cases():
        units = directory / 'private/units.json'
        record = json.loads(units.read_text())
        if field == 'withholding':
            record['seed'] = 214
        else:
            unit_record_cases()[field](record)
        units.write_text(json.dumps(record))
        profile['private_files']['units.json'] = file_sha256(units)
    if field == 'authorization':
        profile['authorization']['policy_sha256'] = 'invalid'
    elif field == 'config':
        profile['lineage']['config_sha256'] = '9' * 64
    elif field == 'parent':
        profile['lineage']['parent_checkpoint_sha256'] = '9' * 64
    elif field == 'reflection':
        from tests.test_campaign_run import rewrite_route
        rewrite_route(directory, profile, reflection=dict(every_decisions=2, max_requests=5, timeout_seconds=10))
    write_manifest(directory, profile)
    monkeypatch.setattr(campaign_package, 'ROOT', tmp_path)
    with git(), pytest.raises(ControlError, match='lineage|withholding|reflection'):
        campaign_package.preflight(directory)


def test_freezing_writes_current_contract_without_consuming_the_claim(tmp_path):
    directory, profile = package(tmp_path)
    path = directory / 'manifest.json'
    original = path.read_bytes()
    path.unlink()
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    selected = {key: value for key, value in profile.items()
                if key not in ('schema', 'lineage', 'storage', 'recovery', 'finish_up')}
    frozen = campaign_package.freeze_manifest(directory, selected, lineage.read_config(), root=tmp_path)
    assert validate(directory, tmp_path)[0] == frozen
    assert frozen['schema'] == 'campaign-run/19' and frozen['lineage']['config_sha256'] == profile['lineage']['config_sha256']
    assert path.read_bytes() != original and lineage.read()[0]['claim'] is None


def test_multi_day_lineage_source_index_above_one_mebibyte_passes_preflight(tmp_path):
    directory, profile = package(tmp_path)
    index = empty_source_index(profile['labels']['world'], profile['labels']['lineage'])
    for number in range(18000):
        alias = f'{number:032x}'
        index['roots'][alias] = dict(path=f'.runtime/evidence/ancestor-{number}', provenance='closed-session',
                                     session_id=alias, evidence_manifest_sha256=None)
    path = directory / 'source-index.json'
    path.write_text(json.dumps(index))
    assert path.stat().st_size > 3_500_000
    profile['files'][path.name] = file_sha256(path)
    write_manifest(directory, profile)
    assert validate(directory, tmp_path)[0] == profile
