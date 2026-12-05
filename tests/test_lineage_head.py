"""Offline clean lineage conversion and durable parent claims."""
import fcntl
from concurrent.futures import ThreadPoolExecutor
import shutil

import pytest

from harness.jsonio import file_sha256
from tests.test_campaign_resume import clean_admission, convert, read, put, rebind, update_manifest_pin
from tools import campaign_resume as resume, evidence, lineage_head as heads, source_index, spend_authorization
from tests.test_campaign_run import git
from tests.test_source_index import PNG_1X1, _make_closed_run
from tests.test_spend_authorization import envelope


def test_converter_pins_current_contracts_and_preserves_original_save(tmp_path, clean_admission):
    args, profile, receipt, userdir, _ = clean_admission
    assert profile['schema'] == 'campaign-run/16'
    before = (userdir / 'checkpoint').read_bytes()
    head = convert(args, tmp_path)
    lineage = heads.Lineage(tmp_path / '.runtime', head['lineage_key'])
    actual, digest = lineage.read()
    assert actual == head and head['contracts'] == heads.CONTRACTS and head['operational_notes'] is None
    assert head['board']['working_state_sha256'] == file_sha256(args.run / 'working-state-final.json')
    assert head['board']['provenance_sha256'] == file_sha256(args.run / resume.WORKING_STATE_PROVENANCE)
    assert head['knowledge']['version'] == 'v0'
    assert head['checkpoint']['receipt_sha256'] == file_sha256(args.run / 'receipt.json')
    assert (userdir / 'checkpoint').read_bytes() == before
    assert digest == file_sha256(lineage.path / 'heads/1.json')
    assert read(lineage.path / 'head.json') == head


def test_converter_refuses_run_before_the_strategic_board(tmp_path, clean_admission):
    args, profile, _, _, _ = clean_admission
    put(args.run / 'manifest.json', dict(profile, schema='campaign-run/14'))
    with pytest.raises(ValueError, match='Unsupported predecessor campaign schema'):
        convert(args, tmp_path)


def test_converter_refuses_retired_campaign_run_15_and_its_supporting_contracts(tmp_path, clean_admission):
    args, profile, receipt, userdir, _ = clean_admission
    profile['schema'] = 'campaign-run/15'
    receipt['schema'] = 'campaign-receipt/7'
    receipt['driver']['schema'] = 'player-driver/7'
    put(args.run / 'manifest.json', profile)
    update_manifest_pin(args.run)
    rebind(args.run, receipt, userdir, root=tmp_path)
    with pytest.raises(ValueError, match='Unsupported predecessor campaign schema'):
        convert(args, tmp_path)
    assert not (tmp_path / '.runtime/lineages').exists() or not list((tmp_path / '.runtime/lineages').rglob('head.json'))


def seal_run(root, run, name):
    store = root / '.runtime/evidence'
    entry = evidence.seal(name, [('run', run, run.relative_to(root).as_posix())], ['docs/architecture.md'],
                          'Offline lineage fixture', store=store, manifests=root / 'data/evidence')
    sealed = store / name / 'run'
    shutil.rmtree(run)
    return sealed, entry['manifest_sha256']


@pytest.mark.parametrize('damage', [None, 'seal', 'image'])
def test_convert_resolves_deleted_ancestor_and_verifies_original_image(tmp_path, clean_admission, damage):
    args, profile, receipt, userdir, _ = clean_admission
    session = 'd' * 32
    source_id = session + '-1'
    ancestor = _make_closed_run(tmp_path, '.runtime/computer-sessions/ancestor', session=session, world=args.world,
                                lineage=args.lineage, admission=1, sources={source_id: PNG_1X1})
    index = source_index.build_source_index(root=tmp_path, world=args.world, lineage=args.lineage, before_admission=2,
                                           extra_runs=[ancestor], include_sealed_evidence=False)
    sealed, digest = seal_run(tmp_path, ancestor, 'ancestor')
    sidecar = args.run / 'source-index.json'
    put(sidecar, index)
    profile['files'][sidecar.name] = file_sha256(sidecar)
    profile['labels']['admission'] = 2
    put(args.run / 'manifest.json', profile)
    update_manifest_pin(args.run)
    rebind(args.run, receipt, userdir, root=tmp_path)
    if damage:
        path = (tmp_path / 'data/evidence/ancestor.sha256' if damage == 'seal'
                else sealed / 'sources' / f'{source_id}.png')
        path.chmod(0o600)
        path.write_bytes(path.read_bytes() + b'changed')
        with pytest.raises(ValueError, match='seal is missing or changed|SHA-256 differs from frozen index'):
            convert(args, tmp_path)
        return
    head = convert(args, tmp_path)
    first = head['source_roots'][0]
    assert (first['path'], first['provenance'], first['evidence_manifest_sha256']) == (
        sealed.relative_to(tmp_path).as_posix(), 'sealed-evidence', digest)
    assert first['sources'][source_id]['source']['sha256'] == file_sha256(sealed / 'sources' / f'{source_id}.png')


def test_relocating_current_head_requires_deleted_live_copy_then_resume_succeeds(tmp_path, clean_admission):
    args, profile, receipt, userdir, _ = clean_admission
    config = args.run / 'curator-runner-config.json'
    put(config, dict(schema='curator-runner-config/3', arm='terra', cap_usd='0.2',
                     knowledge_root=str(args.knowledge_root)))
    profile['initial_files'][str(config)] = file_sha256(config)
    put(args.run / 'manifest.json', profile)
    update_manifest_pin(args.run)
    rebind(args.run, receipt, userdir, root=tmp_path)
    head = convert(args, tmp_path)
    lineage = heads.Lineage(tmp_path / '.runtime', head['lineage_key'])
    from tests.test_operational_notes import document

    head, old_digest, notes_digest = lineage.pin_operational_notes(document(args.world, args.lineage),
        previous_sha256=lineage.read()[1], sequence=head['sequence'])
    with pytest.raises(ValueError, match='exact same checkpoint'):
        convert(args, tmp_path, relocate=True)
    live = args.run
    args.run, seal_digest = seal_run(tmp_path, live, 'last-clean')
    with pytest.raises(ValueError, match='already has a current checkpoint'):
        convert(args, tmp_path)
    moved = convert(args, tmp_path, relocate=True)
    assert moved['previous_sha256'] == old_digest
    assert (moved['generation'], moved['sequence'], moved['admission']) == (3, 3, 1)
    assert moved['operational_notes'] == notes_digest
    assert moved['board'] == head['board']
    assert moved['source_roots'][-1]['evidence_manifest_sha256'] == seal_digest
    with git():
        successor = resume.prepare_resume(args, root=tmp_path)
    assert successor['lineage_head']['sequence'] == 3
    assert successor['initial_files'][str(tmp_path / 'options')] == profile['initial_files'][str(tmp_path / 'options')]
    assert str(config) not in successor['initial_files']
    assert read(args.out / 'source-index.json')['roots']['s01']['path'] == args.run.relative_to(tmp_path).as_posix()


def test_key_cli_prints_the_lineage_scope(capsys):
    assert heads.main(['key', '--world', 'Forest', '--lineage', 'Survivor']) == 0
    assert capsys.readouterr().out == heads.lineage_key('Forest', 'Survivor') + '\n'


def test_compare_and_swap_preserves_snapshots_and_refuses_stale_writers(tmp_path, clean_admission):
    args, _, _, _, _ = clean_admission
    head = convert(args, tmp_path)
    lineage = heads.Lineage(tmp_path / '.runtime', head['lineage_key'])
    old = (lineage.path / 'heads/1.json').read_bytes()
    parent, digest = lineage.read()

    def advance(_):
        try:
            return lineage.advance(dict(parent, sequence=2, generation=2, previous_sha256=digest),
                                   previous_sha256=digest, sequence=1)
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(result is not None for result in pool.map(advance, range(2))) == 1
    with pytest.raises(ValueError, match='Stale lineage'):
        lineage.advance(dict(head, sequence=2, generation=2, previous_sha256=digest),
                        previous_sha256=digest, sequence=1)
    assert (lineage.path / 'heads/1.json').read_bytes() == old
    assert (lineage.path / 'head.json').read_bytes() == (lineage.path / 'heads/2.json').read_bytes()
    assert heads.validate_head(dict(head, operational_notes='f' * 64))['operational_notes'] == 'f' * 64


def test_cas_archives_a_conflicting_uncommitted_next_snapshot(tmp_path, clean_admission):
    args, _, _, _, _ = clean_admission
    head = convert(args, tmp_path)
    lineage = heads.Lineage(tmp_path / '.runtime', head['lineage_key'])
    digest = lineage.read()[1]
    candidate = dict(head, sequence=2, generation=2, previous_sha256=digest)
    snapshot = lineage.path / 'heads/2.json'
    put(snapshot, dict(candidate, spend_authorization='uncommitted'))
    orphan = snapshot.read_bytes()
    lineage.advance(candidate, previous_sha256=digest, sequence=1)
    audit, = (lineage.path / 'archived').glob('*-2.json')
    assert audit.read_bytes() == orphan
    assert read(audit.with_name(audit.name.removesuffix('-2.json') + '.json'))['reason'] == 'uncommitted-next-snapshot'
    assert file_sha256(lineage.path / 'heads/1.json') == digest
    assert lineage.read()[0] == candidate


def test_convert_and_switch_envelopes_with_another_lineage_pending(tmp_path, clean_admission):
    args, profile, receipt, userdir, _ = clean_admission
    ledger = envelope(tmp_path / '.runtime', authorization_id='shared')
    other = heads.lineage_key(args.world, 'Other')
    ledger.reserve('other-player', 'player', other, '0.2', {})
    ledger.verify([('other-player', 'player', other, '0.2', {})],
                  deadline=ledger.status()['deadline_utc'], start=True)
    ref = spend_authorization.package_ref(ledger, profile['session'], reflection=False, curator=False)
    profile['spend_authorization'] = receipt['spend_authorization'] = ref
    put(args.run / 'manifest.json', profile)
    update_manifest_pin(args.run)
    rebind(args.run, receipt, userdir, root=tmp_path)
    assert convert(args, tmp_path)['spend_authorization'] == 'shared'
    with git():
        successor = resume.prepare_resume(args, root=tmp_path)
    assert successor['spend_authorization']['authorization_id'] == 'study'
    assert ledger.status()['pending_conservative_usd'] == '0.2'


def test_paired_lock_excludes_conversion_under_game_custody(tmp_path, clean_admission):
    args, profile, _, _, _ = clean_admission
    key = heads.lineage_key(args.world, args.lineage)
    with open(profile['shared_lock'], 'rb+') as game:
        fcntl.flock(game, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ValueError, match='active process holds the lock'):
            convert(args, tmp_path)
        assert not heads.Lineage(tmp_path / '.runtime', key).path.exists()
    assert convert(args, tmp_path)['lineage_key'] == key


def test_converter_refuses_and_archives_pending_spend_without_touching_save(tmp_path, clean_admission):
    args, profile, receipt, userdir, _ = clean_admission
    ledger = envelope(tmp_path / '.runtime', authorization_id='incomplete')
    key = heads.lineage_key(args.world, args.lineage)
    ledger.reserve('orphan', 'player', key, '0.9', {})
    ref = dict(schema=spend_authorization.REF_SCHEMA, authorization_id='incomplete',
               deadline_utc=ledger.status()['deadline_utc'], player_reservation_key='orphan',
               reflection_reservation_key=None, curator_reservation_key=None)
    profile['spend_authorization'] = receipt['spend_authorization'] = ref
    put(args.run / 'manifest.json', profile)
    update_manifest_pin(args.run)
    rebind(args.run, receipt, userdir, root=tmp_path)
    before = (userdir / 'checkpoint').read_bytes()
    with pytest.raises(ValueError, match='open or unsettled'):
        convert(args, tmp_path, archive_refusal=True)
    target = heads.Lineage(tmp_path / '.runtime', key)
    archived, = (target.path / 'archived').glob('*.json')
    assert 'open or unsettled' in read(archived)['reason']
    assert not (target.path / 'head.json').exists()
    assert (userdir / 'checkpoint').read_bytes() == before


def test_launch_claim_cannot_be_transferred_or_reused(tmp_path, clean_admission):
    args, _, _, _, _ = clean_admission
    head = convert(args, tmp_path)
    lineage = heads.Lineage(tmp_path / '.runtime', head['lineage_key'])
    with lineage.paired():
        value, digest = lineage.read()
        claim_id, session, sha = 'a' * 32, 'c' * 32, 'f' * 64
        ref = heads.reference(value, digest, claim_id)
        lineage.claim(digest, session, claim_id, args.out, manifest_sha256=sha)
        with pytest.raises(ValueError, match='durable successor claim'):
            lineage.claim(digest, 'd' * 32, 'e' * 32, args.out, manifest_sha256=sha)
        with pytest.raises(ValueError, match='durable parent launch claim'):
            lineage.require_claim(ref, session, args.out.with_name('fork'), manifest_sha256=sha, launch=True)
        lineage.require_claim(ref, session, args.out, manifest_sha256=sha, launch=True)
        with pytest.raises(ValueError, match='already been consumed'):
            lineage.require_claim(ref, session, args.out, manifest_sha256=sha, launch=True)
