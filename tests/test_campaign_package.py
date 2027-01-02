"""Preflight binds a frozen lineage and never consumes its claim."""
import json
from pathlib import Path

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
        record['units'].append(dict(id='a', article_id=None, fact_ids=[]))
    return record['units'][0]


def unit_record_cases():
    """Each departs from the one `knowledge-units/2` assignment: every unit delivered, no draw."""
    return dict(
        seed=lambda r: r.update(seed=214),
        draw_marker=lambda r: r.update(draw_sha256='0' * 64),
        retired_schema=lambda r: r.update(schema='knowledge-units/1'),
        schema_only=lambda r: [r.pop(k) for k in ('version', 'units', 'shared')],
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
    with git(), pytest.raises(ControlError, match='lineage|withholding|reflection|knowledge-units/2'):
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
    assert frozen['schema'] == 'campaign-run/20' and frozen['lineage']['config_sha256'] == profile['lineage']['config_sha256']
    assert path.read_bytes() != original and lineage.read()[0]['claim'] is None


def _prepared_target(root):
    """The real prepared-wrapper descriptor shape under `root`."""
    from harness.prepared_app import game_lock_path, prepared_executable, prepared_userdir, wrapper_source
    executable = prepared_executable(root)
    executable.parent.mkdir(parents=True)
    executable.write_bytes(b'game')
    prepared_userdir(root).mkdir(parents=True)
    wrapper = root / '.runtime/cache/Cataclysm.app/Contents/MacOS/Cataclysm.sh'
    wrapper.parent.mkdir(parents=True)
    wrapper.write_text(wrapper_source(root))
    (root / 'library').write_bytes(b'library')
    pin = lambda path: dict(path=str(path), sha256=file_sha256(path))  # noqa: E731
    target = dict(executable=pin(executable), adapter=pin(root / 'library'), argv=[str(wrapper)],
                  cwd=str(root), env={}, userdir=str(prepared_userdir(root)),
                  lock=str(game_lock_path(root / '.runtime').resolve()))
    return target, {str(wrapper): file_sha256(wrapper)}


def test_prepared_wrapper_target_binds_its_executable_and_userdir(tmp_path):
    root = tmp_path.resolve()
    target, initial = _prepared_target(root)
    assert campaign_package.verify_target(target, initial, root=root) == target
    other = root / 'other-game'
    other.write_bytes(b'other')
    (root / 'other-user').mkdir()
    wrapper = target['argv'][0]
    for case in (dict(executable=dict(path=str(other), sha256=file_sha256(other))),
                 dict(userdir=str(root / 'other-user')),
                 dict(argv=[wrapper, '--userdir', str(root / 'other-user')])):
        with pytest.raises(ControlError, match='prepared wrapper|attested'):
            campaign_package.verify_target(dict(target, **case), initial, root=root)
    # A correctly frozen wrapper that executes a different binary or userdir is refused.
    with open(wrapper, 'a') as stream:
        stream.write('exec /bin/sh\n')
    with pytest.raises(ControlError, match='prepared wrapper'):
        campaign_package.verify_target(target, {wrapper: file_sha256(Path(wrapper))}, root=root)


def test_direct_target_launch_must_name_the_attested_executable_and_userdir(tmp_path):
    root = tmp_path.resolve()
    target, _ = _prepared_target(root)
    executable = target['executable']['path']
    initial = {executable: target['executable']['sha256']}
    direct = dict(target, argv=[executable, '--userdir', target['userdir']])
    assert campaign_package.verify_target(direct, initial, root=root) == direct
    assert campaign_package.verify_target(dict(direct, argv=[executable], cwd=target['userdir']),
                                          initial, root=root)
    assert campaign_package.verify_target(
        dict(direct, argv=[executable, '--userdir', target['userdir'], '--startup-delay-ms', '150']),
        initial, root=root)
    assert campaign_package.verify_target(
        dict(direct, argv=[executable, '--hidden'], cwd=target['userdir']),
        initial, root=root)
    (root / 'other-user').mkdir()
    for argv in ([executable], [executable, '--userdir', str(root / 'other-user')],
                 [executable, f'--userdir={root / "other-user"}'],
                 [executable, f'--userdir={target["userdir"]}'],
                 [executable, '--seed', '--userdir', target['userdir']],
                 [executable, '--userdir'],
                 [executable, '--userdir', target['userdir'], '--userdir', str(root / 'other-user')],
                 [executable, '--savedir', str(root / 'other-user')],
                 [executable, '--userdir', target['userdir'], '--basepath', str(root / 'other-user')],
                 [executable, '--userdir', target['userdir'], f'--configdir={root / "other-user"}'],
                 [executable, '--userdir', target['userdir'], '--memorialdir', str(root / 'other-user')]):
        with pytest.raises(ControlError, match='split --userdir|attested_userdir|directory flag'):
            campaign_package.verify_target(
                dict(direct, argv=argv, cwd=target['userdir'] if argv != [executable] else str(root)),
                initial, root=root)


def test_preflight_and_launch_reverification_refuse_unbound_target(tmp_path):
    from tools import campaign_run
    directory, profile = package(tmp_path)
    unrelated = tmp_path / 'unrelated-wrapper'
    unrelated.write_bytes(b'#!/bin/sh\nexec /elsewhere\n')
    profile['target']['argv'] = [str(unrelated)]
    profile['initial_files'][str(unrelated)] = file_sha256(unrelated)
    write_manifest(directory, profile)
    with pytest.raises(ControlError, match='prepared wrapper'):
        validate(directory, tmp_path)
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    manifest_sha = file_sha256(directory / 'manifest.json')
    with pytest.raises(ControlError, match='prepared wrapper'):
        campaign_run._require_launch(directory, profile, profile['target'], manifest_sha, lineage, tmp_path, 'a' * 64)
    # The launch consumes only the frozen descriptor: a substituted one is refused before any check passes.
    substituted = dict(profile['target'], userdir=str(tmp_path))
    with pytest.raises(ValueError, match='launch target changed'):
        campaign_run._require_launch(directory, profile, substituted, manifest_sha, lineage, tmp_path, 'a' * 64)


def test_fresh_lineage_refuses_non_empty_save_root_and_resume_is_unaffected(tmp_path):
    directory, profile = package(tmp_path)
    save_root = tmp_path / 'user' / 'save'
    save_root.mkdir(parents=True)
    # Regular .DS_Store alone is treated as empty.
    (save_root / '.DS_Store').write_bytes(b'finder')
    assert validate(directory, tmp_path)[0] == profile

    # Any world folder or file refuses and names the existing entries.
    (save_root / 'prior-world').mkdir()
    (save_root / 'stray-file').write_bytes(b'data')
    with pytest.raises(ControlError, match=r'empty save root.*prior-world.*stray-file'):
        validate(directory, tmp_path)

    # A resumed lineage bypasses the fresh-save check (launch-time hashing is tested in test_campaign_run.py).
    manifest_path = directory / campaign_package.EXPECTED_SAVE_MANIFEST
    manifest_path.write_text('')
    profile['initial_files'][str(manifest_path)] = file_sha256(manifest_path)
    from hashlib import sha256
    from harness.jsonio import canonical
    head, _ = Lineage(tmp_path / '.runtime', profile['lineage']['key']).read()
    checkpoint = dict(
        session='d' * 32, parent_checkpoint_sha256=None, closeout_sha256='e' * 64,
        save_manifest_sha256='0' * 64, board_tip=None)
    parent_sha = sha256(canonical(checkpoint, sort_keys=True).encode()).hexdigest()
    Lineage(tmp_path / '.runtime', profile['lineage']['key'])._write_head(
        dict(head, checkpoint_sha256=parent_sha, checkpoint=checkpoint))
    profile['lineage']['parent_checkpoint_sha256'] = parent_sha
    write_manifest(directory, profile)
    assert validate(directory, tmp_path)[0]['lineage']['parent_checkpoint_sha256'] == parent_sha


def test_fresh_lineage_refuses_symlink_save_root_and_ds_store_directory(tmp_path):
    directory, profile = package(tmp_path)
    save_root = tmp_path / 'user' / 'save'
    elsewhere = tmp_path / 'elsewhere'
    elsewhere.mkdir()
    save_root.symlink_to(elsewhere)
    with pytest.raises(ControlError, match='directory or absent'):
        validate(directory, tmp_path)
    save_root.unlink()
    (save_root / '.DS_Store').mkdir(parents=True)
    with pytest.raises(ControlError, match=r'empty save root.*\.DS_Store'):
        validate(directory, tmp_path)


def test_freeze_manifest_and_read_manifest_reject_a_retired_experiment_overlay(tmp_path):
    from harness.evaluation.core.sources import EvaluationError, read_manifest

    directory, profile = package(tmp_path)
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    selected = {key: value for key, value in profile.items()
                if key not in ('schema', 'lineage', 'storage', 'recovery', 'finish_up')}
    selected['experiment_overlay'] = dict(schema='experiment-overlay/2', arm='treatment')
    with pytest.raises(ControlError, match='Invalid mechanical object fields'):
        campaign_package.freeze_manifest(directory, selected, lineage.read_config(), root=tmp_path)

    profile['experiment_overlay'] = dict(schema='experiment-overlay/2', arm='treatment')
    write_manifest(directory, profile)
    with pytest.raises(EvaluationError, match='experiment overlays are retired'):
        read_manifest(directory)


def test_preflight_rejects_numeric_withheld_and_omitted_public_unit(tmp_path, monkeypatch):
    from tests.test_knowledge_export import delivered_fixture

    knowledge = delivered_fixture(['fact-a', 'fact-b'])

    # Numeric 0 in withheld must fail type-sensitive JSON comparison on a real existing unit.
    directory_num, profile_num = package(tmp_path, knowledge=knowledge, name='numeric-withheld')
    units_path = directory_num / 'private/units.json'
    units_record = json.loads(units_path.read_text())
    assert len(units_record['units']) == 2
    units_record['units'][0]['withheld'] = 0
    units_path.write_text(json.dumps(units_record))
    profile_num['private_files']['units.json'] = file_sha256(units_path)
    write_manifest(directory_num, profile_num)
    monkeypatch.setattr(campaign_package, 'ROOT', tmp_path)
    with git(), pytest.raises(ControlError, match='knowledge-units/2'):
        campaign_package.preflight(directory_num)

    # Omitting a public unit while recomputing both public and private digests must fail preflight.
    directory_omit, profile_omit = package(tmp_path, knowledge=knowledge, name='omitted-public')
    delivered_path = directory_omit / 'delivered-knowledge.json'
    delivered_doc = json.loads(delivered_path.read_text())
    delivered_doc['facts'] = delivered_doc['facts'][:1]
    delivered_path.write_text(json.dumps(delivered_doc, sort_keys=True, indent=2) + '\n')
    new_delivered_sha = file_sha256(delivered_path)
    profile_omit['files']['delivered-knowledge.json'] = new_delivered_sha
    full_path = directory_omit / 'private/knowledge-full.json'
    full_doc = json.loads(full_path.read_text())
    full_doc['selection']['delivered_sha256'] = new_delivered_sha
    full_path.write_text(json.dumps(full_doc, sort_keys=True, indent=2) + '\n')
    profile_omit['private_files']['knowledge-full.json'] = file_sha256(full_path)
    write_manifest(directory_omit, profile_omit)
    with git(), pytest.raises(ControlError, match='omits or alters units'):
        campaign_package.preflight(directory_omit)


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
