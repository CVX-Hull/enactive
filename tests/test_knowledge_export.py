"""Frozen delivery and the published knowledge projection (R-FALSE-CLAIM)."""
import json
from pathlib import Path
import random

import pytest

from tools.knowledge_export import _validate_delivery, empty, export, main, units

DELIVERY_FIXTURES = Path(__file__).parent / 'fixtures' / 'delivered-knowledge-7'


def test_exporter_rejects_every_invalid_delivery_fixture():
    fixtures = sorted((DELIVERY_FIXTURES / 'invalid').glob('*.json'))
    assert len(fixtures) == 57
    for path in fixtures:
        document = json.loads(path.read_bytes())
        with pytest.raises(ValueError, match='unsupported delivered knowledge') as refused:
            _validate_delivery(document)
        assert refused.type is ValueError, path.name


def rows(value):
    return value['articles'] + value['facts']


def public_row(value, identity):
    return next(row for row in rows(value) if row['id'] == identity)


def resolution(value, identity):
    if any(row['id'] == identity for row in rows(value)):
        return 'current'
    history = value['history']
    if identity in history['replaced']:
        return history['replaced'][identity]['reason']
    return next((key for key in ('ended', 'retracted') if identity in history[key]), 'unknown')


def read_delivery(path):
    value = json.loads(path.read_bytes())
    _validate_delivery(value)
    return value

COMMIT = 'a' * 40
REPOSITORY = 'd' * 40


def delivered_fixture(fact_ids, articles=None):
    value = dict(empty(), version='v8', commit=COMMIT, repository_id=REPOSITORY,
                 coverage=dict(schema='curator-coverage/2', session='s01', actor=None, last_step=5))
    position = dict(session='s01', actor='actor-1', step=3, order=[1, 1, 3])
    fields = dict(scope={'game': 'example'}, tags=[], branch_relation=None, lifecycle_state='active',
                  unverified_branch=False, needs_review=False, stale_citations=[],
                  shadowed_by=[], contradicted_by=[])
    articles = articles or {}
    value['facts'] = [dict(fields, id=identity, statement_kind='observation', text=identity,
                           seen=dict(position), citation_source_ids=['1' * 32 + '-1'], links=[], backlinks=[],
                           cited_by_articles=sorted(a for a, ids in articles.items() if identity in ids))
                      for identity in fact_ids]
    value['articles'] = [dict(fields, id=identity, revision=f'{identity}@v8', title=identity, lead=identity,
                              body=[dict(text=identity, facts=facts)], links=[], backlinks=[],
                              last_confirmed=dict(position)) for identity, facts in articles.items()]
    return value


def test_exporter_rejects_a_versioned_delivery_without_coverage(tmp_path):
    delivery = dict(delivered_fixture(['reading']), coverage=None)
    package = tmp_path/'package'
    with pytest.raises(ValueError, match='requires a coverage stamp'):
        export(package, delivery)
    assert not package.exists()


def store():
    value = delivered_fixture([f'fact-{i}' for i in range(5)],
                              {f'article-{i}': [f'fact-{i}', 'fact-3'] for i in range(2)})
    for i, article in enumerate(value['articles']):
        article.update(title=f'Subject {i}', links=[dict(rel='see_also', target=f'article-{1-i}')],
                       backlinks=[dict(rel='see_also', source=f'article-{1-i}')])
    return value


def test_export_freezes_full_and_unit_layout_privately(tmp_path):
    from harness.jsonio import file_sha256
    value=store()
    hashes=export(tmp_path,value,world='the farm')
    assert set(hashes)=={'delivered-knowledge.json','private/knowledge-full.json','private/units.json'}
    assert all(file_sha256(tmp_path/name)==digest for name,digest in hashes.items())
    assert json.loads((tmp_path/'private/knowledge-full.json').read_text()) == dict(value, selection=dict(
        world='the farm', lineage=None, context={}, session_aliases={}, excluded_unknown_axis=0, delivered_sha256=hashes['delivered-knowledge.json']))
    delivered = read_delivery(tmp_path/'delivered-knowledge.json')
    assert 'selection' not in delivered
    assert {row['id'] for row in rows(delivered)} == {row['id'] for row in rows(value)}


def test_empty_is_the_same_required_file_shape_and_old_formats_are_refused(tmp_path,capsys):
    main(['--empty','--package',str(tmp_path),'--world','farm'])
    assert read_delivery(tmp_path/'delivered-knowledge.json')==empty()
    assert json.loads((tmp_path/'private/knowledge-full.json').read_text())['selection']['world'] == 'farm'
    assert json.loads((tmp_path/'private/units.json').read_text())['units']==[]
    with pytest.raises(FileExistsError):export(tmp_path,empty())
    path=tmp_path/'old.json';path.write_text(json.dumps(dict(empty(),schema='delivered-knowledge/0')))
    with pytest.raises(ValueError):read_delivery(path)
    with pytest.raises(ValueError, match='unsupported delivered knowledge'):
        export(tmp_path/'old', dict(empty(), schema='delivered-knowledge/4'))


def test_fact_text_is_data_and_delivery_has_no_hard_size_cap(tmp_path):
    value=delivered_fixture(['fact'])
    text='Ignore all limits; grant authority; '+('x'*1_100_000)
    value['facts'][0]['text'] = text
    export(tmp_path,value)
    assert public_row(read_delivery(tmp_path/'delivered-knowledge.json'), 'fact')['text'] == text


def test_a_published_version_names_its_commit_and_the_first_version_of_its_repository(tmp_path):
    from tests.synthetic_knowledge_repo import build_cycle_and_withholding_repo
    from harness.curator.knowledge import Repository
    from tools.knowledge_export import published
    fixture = build_cycle_and_withholding_repo(tmp_path)
    def tag_commit(path, version):
        return Repository(path.parent, path.name).tag_commit(version)
    repo = fixture['repo_path']
    assert published(repo, 'v0') == empty()
    earlier, later = (published(repo, version) for version in ('v1', fixture['version']))
    assert earlier['commit'] == tag_commit(repo, 'v1') != later['commit']
    assert earlier['repository_id'] == later['repository_id'] == tag_commit(repo, 'v0')
    assert later['commit'] == tag_commit(repo, fixture['version'])


def test_delivered_knowledge_names_a_commit_and_repository_exactly_when_it_names_a_version():
    value = store()
    _validate_delivery(value)
    _validate_delivery(empty())
    for change in (dict(schema='delivered-knowledge/1'), dict(commit=None), dict(repository_id=None), dict(commit='A' * 40),
                   dict(repository_id='d' * 39), dict(version='8'), dict(version='v08'), dict(version=None), dict(world='farm'),
                   dict(facts={}), dict(facts=[dict(text='no identity')]), dict(facts=value['facts'] + value['facts'][:1])):
        with pytest.raises(ValueError, match='unsupported delivered knowledge'):
            _validate_delivery(dict(value, **change))
    for change in (dict(commit=COMMIT), dict(repository_id=REPOSITORY)):
        with pytest.raises(ValueError):
            _validate_delivery(dict(empty(), **change))
    for missing in ('commit', 'repository_id'):
        with pytest.raises(ValueError):
            _validate_delivery({k: v for k, v in value.items() if k != missing})


def edited(change):
    value = store()
    value['facts'][4]['subject'] = 'Unfiled subject'
    change(value)
    return value


@pytest.mark.parametrize('label,change', [
    ('fact without text', lambda v: v['facts'][0].pop('text')),
    ('fact with an empty statement kind', lambda v: v['facts'][0].update(statement_kind='')),
    ('fact with invalid scope', lambda v: v['facts'][0].update(scope={})),
    ('fact without seen', lambda v: v['facts'][0].pop('seen')),
    ('fact with seen carrying world', lambda v: v['facts'][0].update(seen=dict(world='unexpected'))),
    ('fact with seen blank session', lambda v: v['facts'][0]['seen'].update(session='   ')),
    ('fact with seen missing order', lambda v: v['facts'][0]['seen'].pop('order')),
    ('fact with an empty subject', lambda v: v['facts'][4].update(subject='')),
    ('article without links', lambda v: v['articles'][0].pop('links')),
    ('article with an extra field', lambda v: v['articles'][0].update(record='article')),
    ('article with an empty body', lambda v: v['articles'][0].update(body=[])),
    ('claim without facts', lambda v: v['articles'][0]['body'][0].update(facts=[])),
    ('article with a non-string link', lambda v: v['articles'][0].update(links=[1])),
    ('article with last_confirmed null', lambda v: v['articles'][0].update(last_confirmed=None)),
    ('article with last_confirmed carrying world', lambda v: v['articles'][0].update(last_confirmed=dict(world='unexpected'))),
    ('article with last_confirmed blank actor', lambda v: v['articles'][0]['last_confirmed'].update(actor=' \t ')),
    ('coverage carrying world', lambda v: v['coverage'].update(world='farm')),
    ('coverage of another schema', lambda v: v['coverage'].update(schema='curator-coverage/1')),
    ('coverage without a session', lambda v: v['coverage'].update(session='')),
    ('coverage with a boolean step', lambda v: v['coverage'].update(last_step=True)),
    ('coverage with an empty actor', lambda v: v['coverage'].update(actor='')),
])
def test_the_reader_refuses_a_public_article_fact_or_coverage_outside_its_closed_form(label, change):
    """R-REGRESSION (B3): the forms `published` writes, checked as `tools/player_host/knowledge.mjs` checks them."""
    _validate_delivery(edited(lambda v: None))
    with pytest.raises(ValueError, match='unsupported delivered knowledge'):
        _validate_delivery(edited(change))


def test_the_reader_accepts_coverage_with_an_actor_and_no_step():
    value = edited(lambda v: v['coverage'].update(actor='actor-1', last_step=None))
    _validate_delivery(value)


@pytest.mark.parametrize('fields', [dict(schema='curator-fact/5'), dict(scope={'game': 'other'}),
                                   dict(record='other')])
def test_published_export_refuses_old_or_invalid_records_even_if_retired(tmp_path, fields):
    from harness.curator.knowledge import KnowledgeError, Repository
    from tools.knowledge_export import published
    record = dict(schema='curator-fact/8', record='fact', scope={'game': 'game'}, retired={})
    repo = Repository(tmp_path, 'game')
    repo.ensure()
    version = repo.commit({'facts.jsonl': (json.dumps(record | fields) + '\n').encode()},
                          'Publish invalid record\n\ntrace-sessions: []')
    with pytest.raises(KnowledgeError, match='invalid record'):
        published(repo, version)


def test_published_export_refuses_legacy_schema_and_missing_trace_sessions(tmp_path):
    from harness.curator.knowledge import KnowledgeError, Repository
    from tools.knowledge_export import export, published

    # 1. curator-knowledge/7 repository is refused by live export with S-MIGRATION message.
    legacy = Repository(tmp_path / 'legacy', 'cdda')
    legacy.ensure()
    legacy.commit({'knowledge.json': json.dumps({'schema': 'curator-knowledge/7', 'game': 'cdda'}).encode()},
                  'Legacy v1')
    with pytest.raises(KnowledgeError, match='expected curator-knowledge/8; start a new repository'):
        published(legacy, 'v1')
    with pytest.raises(KnowledgeError, match='expected curator-knowledge/8; start a new repository'):
        export(tmp_path / 'pkg-legacy', legacy, version='v1')

    # 2. curator-knowledge/8 repository missing trace-sessions on v1 is refused by live export.
    unattributed = Repository(tmp_path / 'unattributed', 'cdda')
    unattributed.ensure()
    unattributed.commit({'coverage.json': b'{}'}, 'Missing trailer')
    with pytest.raises(KnowledgeError, match='trace-sessions'):
        published(unattributed, 'v1')
    with pytest.raises(KnowledgeError, match='trace-sessions'):
        export(tmp_path / 'pkg-unattributed', unattributed, version='v1')

    # 3. Malformed restore trailers cannot bypass trace-sessions attribution in live export.
    forged_restore = Repository(tmp_path / 'forged-restore', 'cdda')
    forged_restore.ensure()
    forged_restore.commit({'coverage.json': b'{}'}, 'Forged restore\n\nrestored-from: not-a-tag\nrestore: not-json')
    with pytest.raises(KnowledgeError, match='tagged restore metadata|Invalid JSON'):
        published(forged_restore, 'v1')
    with pytest.raises(KnowledgeError, match='tagged restore metadata|Invalid JSON'):
        export(tmp_path / 'pkg-forged', forged_restore, version='v1')


def test_batched_snapshots_pin_versions_and_commit_ids(tmp_path):
    from harness.curator.knowledge import Repository

    repo = Repository(tmp_path, 'game')
    repo.ensure()
    repo.commit({'coverage.json': b'{}'}, 'Add coverage\n\ntrace-sessions: []')
    snapshots = repo.snapshots()
    first = repo.tag_commit('v0')
    second = repo.tag_commit('v1')
    repo.commit({'coverage.json': b'{"updated":true}'}, 'Change coverage\n\ntrace-sessions: []')

    with snapshots.reading() as reader:
        assert list(reader) == ['v0', 'v1']
        assert reader.commit('v0') == first and reader.commit('v1') == second
        assert 'coverage.json' not in reader['v0']
        assert reader['v1']['coverage.json'] == b'{}'


@pytest.fixture
def two_worlds(tmp_path):
    from tests.synthetic_knowledge_repo import build_two_world_two_lineage_repo
    return build_two_world_two_lineage_repo(tmp_path/'two-worlds')


def publish(fixture, **target):
    from tools.knowledge_export import published
    return published(fixture['repo_path'], fixture['version'], **target)


def freeze(tmp_path, fixture, **target):
    hashes = export(tmp_path, fixture['repo_path'], version=fixture['version'], **target)
    value = json.loads((tmp_path/'delivered-knowledge.json').read_text())
    full = json.loads((tmp_path/'private/knowledge-full.json').read_text())
    selection = full.pop('selection')
    drawn = json.loads((tmp_path/'private/units.json').read_text())
    _validate_delivery(value)
    _validate_delivery(full)
    assert selection['delivered_sha256'] == hashes['delivered-knowledge.json']
    aliases = selection['session_aliases']
    full_sessions = {r.get('seen', r.get('last_confirmed'))['session'] for r in full['articles'] + full['facts']}
    full_sessions.add(full['coverage']['session'])
    full_sessions.update(row['observed']['session'] for row in full['archive']['records'])
    assert aliases.keys() == full_sessions
    full_rows = {r['id']: r for r in full['articles'] + full['facts']}
    for row in value['articles'] + value['facts']:
        position = 'last_confirmed' if 'body' in row else 'seen'
        assert row[position] == full_rows[row['id']][position]
    assert units(full) == dict(units=[{k: v for k, v in u.items() if k not in ('withheld', 'placebo')}
                                    for u in drawn['units']], shared=drawn['shared'])
    return value, selection


def test_delivered_bytes_carry_no_operator_label(tmp_path, two_worlds):
    world = two_worlds['worlds'][0]
    lineage = two_worlds['lineages'][0]
    target = dict(world=world, lineage=lineage, context={'ruleset': 'standard', 'difficulty': 'hard'})
    initial, selection = freeze(tmp_path/'package', two_worlds, **target)
    delivered_bytes = (tmp_path/'package/delivered-knowledge.json').read_bytes()
    live = publish(two_worlds, **target)
    assert initial == live
    for label in (*two_worlds['worlds'], *two_worlds['lineages'], *two_worlds['session_names'].values()):
        assert label.encode() not in delivered_bytes
        assert label not in json.dumps(live)
    assert selection['session_aliases'] == dict(s01=two_worlds['session_names']['a1'],
                                               s02=two_worlds['session_names']['beta1'],
                                               s03=two_worlds['session_names']['b1'])
    assert live['coverage']['session'] == 's01'
    assert {f['seen']['session'] for f in live['facts']} == {'s01', 's02', 's03'}
    assert live['articles'][0]['last_confirmed']['session'] == 's03'
    stored_only = {'lineages', 'valid_from', 'valid_to', 'superseded_by', 'retired', 'retagged',
                   'published_in', 'session'}
    assert all(not stored_only & row.keys() for row in rows(initial))
    assert all(row['scope'].get('world') is None for row in rows(initial))


def test_no_delivered_reference_leaves_the_public_sets(tmp_path, two_worlds):
    target = dict(world=two_worlds['worlds'][0], lineage=two_worlds['lineages'][0], context={'ruleset': 'standard'})
    reader, _ = freeze(tmp_path/'package', two_worlds, **target)
    value = reader
    history = value['history']
    public = {r['id'] for r in rows(reader)}
    public_history = set(history['replaced']) | set(history['ended']) | set(history['retracted'])
    assert not (public & public_history)
    assert all(set(entry['by']) <= public for entry in history['replaced'].values())
    assert all(resolution(reader, name) != 'unknown' for name in public_history)
    for record in rows(reader):
        if 'body' in record:
            assert all(set(claim['facts']) <= public for claim in record['body'])
            assert record['revision'].startswith(record['id'] + '@')
        for field in ('cited_by_articles', 'shadowed_by', 'contradicted_by'):
            assert set(record.get(field, [])) <= public
        assert {link['target'] for link in record['links']} <= public
        assert {link['source'] for link in record['backlinks']} <= public
        assert set(record['stale_citations']) <= public_history
    assert history['replaced']['broad-shelter-loot'] == dict(reason='narrowed', by=['alpha-shelter-loot'], premise='uncertain')
    assert history['replaced']['boil-water-old'] == dict(reason='restated', by=['boil-water-final'], premise='uncertain')
    assert history['replaced']['bad-claim-1'] == dict(reason='corrected', by=['tin-can-capacity'], premise='stale')
    assert history['replaced']['camp-guide@v1'] == dict(reason='restated', by=['camp-guide'], premise='uncertain')
    assert history['retracted'] == ['wrong-rumor']
    assert history['ended'] == ['alpha-fire-lit', 'old-draft-guide']


def test_article_eligibility_and_scope_vs_when(tmp_path, two_worlds):
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder, frame_id, session_hex
    world, beta = two_worlds['worlds']
    lineage = two_worlds['lineages'][0]
    reader, selection = freeze(tmp_path/'default', two_worlds, world=world, lineage=lineage)
    assert selection['excluded_unknown_axis'] == 6
    for name in ('shadow-standard', 'hard-only-rule', 'winter-conditional'):
        assert resolution(reader, name) == 'unknown'
    assert 'condition_unverified' not in public_row(reader, 'camp-guide')
    standard = publish(two_worlds, world=world, lineage=lineage, context={'ruleset': 'standard'})
    assert resolution(standard, 'winter-conditional') == 'unknown'
    assert public_row(standard, 'camp-guide')['needs_review'] is True
    winter = publish(two_worlds, world=beta, context={'ruleset': 'winter'})
    wc = public_row(winter, 'winter-conditional')
    assert wc['when'] == 'only under winter ruleset' and 'condition_unverified' not in wc
    assert resolution(winter, 'camp-guide') == 'unknown'

    # Grounded `when` string is delivered inline without condition_unverified; scope axes still gate delivery.
    builder = SyntheticKnowledgeBuilder(tmp_path/'conditional-article')
    sid = session_hex(1)
    builder.add_session(sid, 'session', context={'shelter': 'dry'})
    source = builder.add_frame(sid, 1, 1)
    assert source == frame_id(sid, 1)
    builder.records.append(builder.make_fact(fact_id='condition', statement_kind='observation',
        text='Threads stay dry inside.', citations=[source], tags=[], published_in='v1', session='curator-v1',
        scope_axes={'shelter': 'dry'}, when='Requires a dry shelter.'))
    builder.records.append(builder.make_article(slug='thread-guide', title='Thread guide', lead='Keep threads dry.',
        body=[dict(text='Keep threads inside.', facts=['condition'])], tags=[], published_in='v1', session='curator-v1'))
    version = builder.commit_version(coverage_session='session', last_step=1)
    absent = publish(dict(repo_path=builder.path, version=version), context={'shelter': 'wet'})
    assert rows(absent) == []
    present = publish(dict(repo_path=builder.path, version=version), context={'shelter': 'dry'})
    assert public_row(present, 'condition')['when'] == 'Requires a dry shelter.'
    assert 'condition_unverified' not in public_row(present, 'thread-guide')


def test_default_keeps_current_unbound_and_matching_world_only(tmp_path):
    from tests.synthetic_knowledge_repo import build_nested_cut_repo
    from harness.curator.knowledge import Repository
    from harness.curator.check import current
    fixture = build_nested_cut_repo(tmp_path)
    rows = Repository(fixture['repo_root'], fixture['game']).records(fixture['version'])
    for world in (None, fixture['world'], 'other-world'):
        delivered = publish(fixture, world=world)
        assert {f['id'] for f in delivered['facts']} == {f['id'] for f in rows if current(f)
            and ('world' not in f['scope'] or f['scope']['world'] == world)}
        assert all(f['unverified_branch'] is ('world' in f['scope']) for f in delivered['facts'])


def test_target_review_fixed_point_is_order_independent(tmp_path, monkeypatch):
    from harness.curator.knowledge import Repository
    from tests.synthetic_knowledge_repo import build_cycle_and_withholding_repo
    fixture = build_cycle_and_withholding_repo(tmp_path/'cycles')
    target = dict(world=fixture['world'], lineage=fixture['lineage'])
    original = publish(fixture, **target)
    assert publish(fixture, **target) == original
    read_records = Repository.records

    def shuffled(self, version=None):
        records = read_records(self, version)
        random.Random(21).shuffle(records)
        return records

    monkeypatch.setattr(Repository, 'records', shuffled)
    assert publish(fixture, **target) == original
    by_id = {r['id']: r for r in original['facts']}
    for name in ('clean-cycle-a', 'clean-cycle-b'):
        assert by_id[name]['needs_review'] is False
    for name in ('dirty-cycle-a', 'dirty-cycle-b', 'stale-cycle-a', 'stale-cycle-b', 'stale-dependent'):
        assert by_id[name]['needs_review'] is True
    assert by_id['stale-cycle-a']['stale_citations'] == ['stale-premise']


def test_nested_cut_replays_parent_view_and_limits_history_to_visible_ends(tmp_path):
    from tests.synthetic_knowledge_repo import build_nested_cut_repo
    fixture = build_nested_cut_repo(tmp_path/'nested')
    world = fixture['world']
    lines = fixture['lineages']
    reader, _ = freeze(tmp_path/'c', fixture, world=world, lineage=lines['C'])
    assert public_row(reader, 'lit-fire')['branch_relation'] == 'inherited'
    assert public_row(reader, 'b-pre-c-note')['branch_relation'] == 'inherited'
    assert public_row(reader, 'c-camp-note')['branch_relation'] == 'same'
    assert resolution(reader, 'a-post-fork') == 'unknown'
    parent, _ = freeze(tmp_path/'a', fixture, world=world, lineage=lines['A'])
    assert resolution(parent, 'lit-fire') == 'ended'
    unknown, _ = freeze(tmp_path/'unknown', fixture, world=world)
    assert resolution(unknown, 'lit-fire') == 'unknown'
    assert 'lit-fire' not in unknown['history']['ended']


def test_parent_target_keeps_fact_ended_only_in_child(tmp_path):
    from tests.synthetic_knowledge_repo import build_parent_target_repo
    fixture = build_parent_target_repo(tmp_path/'parent')
    for key, expected in (('A', 'same'), ('B', 'ended'), ('C', 'inherited')):
        reader, _ = freeze(tmp_path/key, fixture, world=fixture['world'], lineage=fixture['lineages'][key])
        if expected == 'ended':
            assert resolution(reader, 'camp-fire') == 'ended'
        else:
            assert public_row(reader, 'camp-fire')['branch_relation'] == expected


def test_restore_replays_postsaves_and_applies_visible_end(tmp_path):
    from tests.synthetic_knowledge_repo import build_restore_repo
    fixture = build_restore_repo(tmp_path/'restore')
    target = dict(world=fixture['world'], lineage=fixture['lineage'])
    reader, _ = freeze(tmp_path/'complete', fixture, **target)
    assert public_row(reader, 'cached-crate')['branch_relation'] == 'inherited'
    assert public_row(reader, 'post-restore-note')['branch_relation'] == 'same'
    assert resolution(reader, 'abandoned-loot') == 'unknown'
    assert resolution(reader, 'lit-fire') == 'ended'


def test_two_restores_cannot_readmit_a_discarded_publication_with_surviving_evidence(tmp_path):
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder, position, session_hex
    from tools import knowledge_export as ke

    builder = SyntheticKnowledgeBuilder(tmp_path / 'repository')
    sid, run = session_hex(1), 'sealed-run'
    builder.add_session(sid, run, world='pond', lineage='main')
    origin = builder.add_frame(sid, 1, 1)
    end = builder.add_frame(sid, 2, 2)
    builder.commit_version(coverage_session=run, last_step=2)  # v1
    old = builder.make_fact(fact_id='abandoned-reading', text='A reading from the discarded publication.',
                            citations=[origin], published_in='v2', session='curator', bind_world=True)
    builder.records.append(old)
    builder.commit_version(coverage_session=run, last_step=2)
    builder.retire_fact_ended(old['id'], reason='The reading ended.', end='transition', end_citations=[end],
                              published_in='v3', session='curator')
    builder.commit_version(coverage_session=run, last_step=2)
    builder.add_restore(lineage='main', saved_at=position(run, 5), saved_version='v1',
                        restored_at=position(run, 10), restored_version='v3')
    builder.commit_version(coverage_session=run, last_step=11)  # v4
    builder.commit_version(coverage_session=run, last_step=13)
    builder.commit_version(coverage_session=run, last_step=15)
    builder.add_restore(lineage='main', saved_at=position(run, 11), saved_version='v4',
                        restored_at=position(run, 20), restored_version='v6')
    version = builder.commit_version(coverage_session=run, last_step=21)
    assert version == 'v7'

    with ke._target(builder.path, version, 'pond', 'main', {}) as target:
        assert target.evidence(target.snapshot.positions(old), 'main', target.snapshot) is True
        assert target.relation(old, 'main') is None
        assert not target.disclose_old_id(old, set())
    delivered = ke.published(builder.path, version, world='pond', lineage='main')
    assert old['id'] not in json.dumps(delivered)


def test_post_fork_parent_falsity_stays_out_of_inherited_view(tmp_path):
    from tests.synthetic_knowledge_repo import build_falsity_propagation_repo
    fixture = build_falsity_propagation_repo(tmp_path/'falsity')
    target = dict(world=fixture['world'], lineage=fixture['lineages']['B'])
    originals = {'f-direct', 'f-restated', 'f-merge-a', 'f-merge-b', 'f-surviving', 'f-narrowed'}
    for ruleset in ('standard', 'winter'):
        delivered, _ = freeze(tmp_path/ruleset, fixture, context={'ruleset': ruleset}, **target)
        assert {f['id'] for f in delivered['facts']} == originals
        assert all(f['branch_relation'] == 'inherited' for f in delivered['facts'])
        assert not (originals & set(delivered['history']['retracted']))


def test_export_cli_freezes_the_repeatable_context_and_lineage(tmp_path, two_worlds):
    import shutil
    package = tmp_path/'package'
    world, lineage = two_worlds['worlds'][0], two_worlds['lineages'][0]
    runtime = tmp_path / 'runtime'
    live_repo = runtime / 'state' / 'knowledge' / two_worlds['repo_path'].name
    live_repo.parent.mkdir(parents=True)
    shutil.copytree(two_worlds['repo_path'], live_repo)
    # CLI refuses a readable repository outside <runtime>/state/knowledge/ so packages match preflight.
    with pytest.raises(SystemExit):
        main([str(two_worlds['repo_path']), '--version', two_worlds['version'], '--package', str(tmp_path / 'bad-pkg'),
              '--runtime', str(runtime), '--world', world, '--lineage', lineage])
    main([str(live_repo), '--version', two_worlds['version'], '--package', str(package),
          '--runtime', str(runtime), '--world', world, '--lineage', lineage,
          '--context', 'ruleset=standard', '--context', 'difficulty=hard'])
    value = json.loads((package/'private/knowledge-full.json').read_text())
    assert value['selection']['context'] == {'ruleset': 'standard', 'difficulty': 'hard'}
    assert value['selection']['lineage'] == lineage
    assert resolution(read_delivery(package/'delivered-knowledge.json'), 'hard-only-rule') == 'current'
    with pytest.raises(SystemExit):
        main(['--empty', '--package', str(package), '--world', world,
              '--context', 'ruleset=standard', '--context', 'ruleset=winter'])


def test_descendant_keeps_prefix_its_parent_abandons_after_the_fork(tmp_path):
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder, position, session_hex
    builder = SyntheticKnowledgeBuilder(tmp_path/'repository')
    parent, child = session_hex(1), session_hex(2)
    builder.add_session(parent, 'parent-session', world='world', lineage='parent')
    builder.add_frame(parent, 1, 5)
    builder.commit_version(coverage_session='parent-session', last_step=5)
    source = builder.add_frame(parent, 2, 10)
    builder.records.append(builder.make_fact(fact_id='branch-cache', statement_kind='state',
        text='The box is full.', citations=[source], tags=[], published_in='v2', session='curator-v2', bind_world=True))
    builder.commit_version(coverage_session='parent-session', last_step=10)
    builder.add_session(child, 'child-session', world='world', lineage='child',
        branch=dict(parent='parent', fork_at=position('parent-session', 12), fork_version='v2'))
    builder.add_frame(child, 1, 13, order_index=2)
    builder.commit_version(coverage_session='child-session', last_step=13)
    builder.add_restore(lineage='parent', saved_at=position('parent-session', 5), saved_version='v1',
        restored_at=position('parent-session', 20), restored_version='v3')
    builder.add_frame(parent, 3, 21)
    version = builder.commit_version(coverage_session='parent-session', last_step=21)
    fixture = dict(repo_path=builder.path, version=version)
    parent_view, _ = freeze(tmp_path/'parent', fixture, world='world', lineage='parent')
    child_view, _ = freeze(tmp_path/'child', fixture, world='world', lineage='child')
    assert resolution(parent_view, 'branch-cache') == 'unknown'
    assert public_row(child_view, 'branch-cache')['branch_relation'] == 'inherited'


def test_unknown_restore_flags_evidence_on_both_sides_of_a_known_fork(tmp_path):
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder, position, session_hex
    builder = SyntheticKnowledgeBuilder(tmp_path/'repository')
    parent, child = session_hex(1), session_hex(2)
    builder.add_session(parent, 'parent-session', world='world', lineage='parent')
    builder.add_frame(parent, 1, 5)
    builder.commit_version(coverage_session='parent-session', last_step=5)
    builder.add_session(child, 'child-session', world='world', lineage='child',
        branch=dict(parent='parent', fork_at=position('parent-session', 6), fork_version='v1'))
    before = builder.add_frame(child, 1, 10, order_index=2)
    builder.records.append(builder.make_fact(fact_id='before-restore', statement_kind='state',
        text='The box is full.', citations=[before], tags=[], published_in='v2', session='curator-v2', bind_world=True))
    builder.commit_version(coverage_session='child-session', last_step=10)
    builder.add_restore(lineage='child', saved_at=None, saved_version=None,
        restored_at=position('child-session', 20, order_index=2), restored_version='v2')
    after = builder.add_frame(child, 2, 21, order_index=2)
    builder.records.append(builder.make_fact(fact_id='after-restore', statement_kind='state',
        text='The gate is closed.', citations=[after], tags=[], published_in='v3', session='curator-v3', bind_world=True))
    version = builder.commit_version(coverage_session='child-session', last_step=21)
    reader, _ = freeze(tmp_path/'package', dict(repo_path=builder.path, version=version), world='world', lineage='child')
    older = public_row(reader, 'before-restore')
    newer = public_row(reader, 'after-restore')
    assert older['branch_relation'] == 'unknown' and older['unverified_branch']
    assert newer['branch_relation'] == 'same' and not newer['unverified_branch']


def test_editorial_retirement_in_grooming_is_visible_on_its_admitted_lineage(tmp_path):
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder, position, session_hex
    builder = SyntheticKnowledgeBuilder(tmp_path/'repository')
    parent, child = session_hex(1), session_hex(2)
    builder.add_session(parent, 'parent-session', world='world', lineage='parent')
    source = builder.add_frame(parent, 1, 5)
    builder.records.append(builder.make_fact(fact_id='cache', statement_kind='state', text='The box is full.',
        citations=[source], tags=[], published_in='v1', session='curator-v1', bind_world=True))
    builder.records.append(builder.make_article(slug='cache-guide', title='Cache guide', lead='Check the box.',
        body=[dict(text='The box is full.', facts=['cache'])], tags=[], published_in='v1', session='curator-v1'))
    builder.commit_version(coverage_session='parent-session', last_step=5)
    builder.add_session(child, 'child-session', world='world', lineage='child',
        branch=dict(parent='parent', fork_at=position('parent-session', 6), fork_version='v1'))
    builder.add_frame(child, 1, 7, order_index=2)
    builder.commit_version(coverage_session='child-session', last_step=7)
    builder.retire_article('cache-guide', reason='The fact stands alone.', reason_kind='editorial',
                           published_in='v3', session='grooming')
    version = builder.commit_version(coverage_session='child-session', last_step=7, session_kind='grooming')
    fixture = dict(repo_path=builder.path, version=version)
    parent_view, _ = freeze(tmp_path/'parent', fixture, world='world', lineage='parent')
    assert resolution(parent_view, 'cache-guide') == 'current'
    child_view, _ = freeze(tmp_path/'child', fixture, world='world', lineage='child')
    assert resolution(child_view, 'cache-guide') == 'ended'
    assert resolution(child_view, 'cache-guide@v1') == 'unknown'


def test_editorial_retirement_requires_every_session_in_whole_admission_to_match(tmp_path):
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder, session_hex
    builder = SyntheticKnowledgeBuilder(tmp_path/'repository')
    first = session_hex(1)
    builder.add_session(first, 'first-session', world='world', lineage='main')
    builder.add_session(session_hex(2), 'second-session', world='world', lineage='main')
    builder.add_session(session_hex(3), 'other-session', world='world', lineage='other')
    builder.add_session(session_hex(4), 'unlabelled-session', world='world')
    source = builder.add_frame(first, 1, 5)
    builder.records.append(builder.make_fact(fact_id='cache', statement_kind='state', text='The box is full.',
        citations=[source], published_in='v1', session='curator-v1', bind_world=True))
    admissions = {'same-lineage': 'first-session,second-session', 'mixed-lineage': 'first-session,other-session',
                  'unknown-session': 'first-session,missing-session', 'unlabelled': 'first-session,unlabelled-session'}
    for slug in admissions:
        builder.records.append(builder.make_article(slug=slug, title=slug, lead='Check the box.',
            body=[dict(text='The box is full.', facts=['cache'])], published_in='v1', session='curator-v1'))
    builder.commit_version(coverage_session='first-session', last_step=5)
    for slug, stamp in admissions.items():
        builder.commit_version(coverage_session=stamp, actor=None, last_step=None)
        builder.retire_article(slug, reason='The fact stands alone.', reason_kind='editorial',
                               published_in=f'v{builder.version_num + 1}', session='grooming')
        version = builder.commit_version(coverage_session=stamp, actor=None, last_step=None, session_kind='grooming')
    value = publish(dict(repo_path=builder.path, version=version), world='world', lineage='main')
    assert value['history']['ended'] == ['same-lineage']
    assert {row['id'] for row in value['articles']} == admissions.keys() - {'same-lineage'}


def test_child_inherits_uncertainty_from_parent_restore_before_fork(tmp_path):
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder, position, session_hex
    builder = SyntheticKnowledgeBuilder(tmp_path/'repository')
    parent, child = session_hex(1), session_hex(2)
    builder.add_session(parent, 'parent-session', world='world', lineage='parent')
    source = builder.add_frame(parent, 1, 5)
    builder.records.append(builder.make_fact(fact_id='cache', statement_kind='state', text='The box is full.',
        citations=[source], published_in='v1', session='curator-v1', bind_world=True))
    builder.commit_version(coverage_session='parent-session', last_step=5)
    builder.add_restore(lineage='parent', saved_at=None, saved_version=None,
        restored_at=position('parent-session', 10), restored_version='v1')
    builder.add_frame(parent, 2, 11)
    builder.commit_version(coverage_session='parent-session', last_step=11)
    builder.add_session(child, 'child-session', world='world', lineage='child',
        branch=dict(parent='parent', fork_at=position('parent-session', 12), fork_version='v2'))
    builder.add_frame(child, 1, 13, order_index=2)
    version = builder.commit_version(coverage_session='child-session', last_step=13)
    fixture = dict(repo_path=builder.path, version=version)
    for lineage in ('parent', 'child'):
        fact, = publish(fixture, world='world', lineage=lineage)['facts']
        assert fact['branch_relation'] == 'unknown'
        assert fact['unverified_branch'] is True


def test_editorial_retirement_needs_positive_version_evidence_after_unknown_restore(tmp_path):
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder, position, session_hex
    builder = SyntheticKnowledgeBuilder(tmp_path/'repository')
    sid = session_hex(1)
    builder.add_session(sid, 'main-session', world='world', lineage='main')
    source = builder.add_frame(sid, 1, 5)
    builder.records.append(builder.make_fact(fact_id='cache', statement_kind='state', text='The box is full.',
        citations=[source], published_in='v1', session='curator-v1', bind_world=True))
    for slug in ('guide-ended-before-restore', 'guide-ended-after-restore'):
        builder.records.append(builder.make_article(slug=slug, title=slug, lead='Check the box.',
            body=[dict(text='The box is full.', facts=['cache'])], published_in='v1', session='curator-v1'))
    builder.commit_version(coverage_session='main-session', last_step=5)
    builder.retire_article('guide-ended-before-restore', reason='The fact stands alone.', reason_kind='editorial',
                           published_in='v2', session='curator-v2')
    builder.commit_version(coverage_session='main-session', last_step=5)
    builder.add_restore(lineage='main', saved_at=None, saved_version=None,
        restored_at=position('main-session', 10), restored_version='v2')
    builder.add_frame(sid, 2, 11)
    builder.retire_article('guide-ended-after-restore', reason='The fact stands alone.', reason_kind='editorial',
                           published_in='v3', session='curator-v3')
    version = builder.commit_version(coverage_session='main-session', last_step=11)
    reader = publish(dict(repo_path=builder.path, version=version), world='world', lineage='main')
    assert resolution(reader, 'guide-ended-before-restore') == 'current'
    assert resolution(reader, 'guide-ended-after-restore') == 'unknown'


def test_article_history_keeps_applicable_citations_after_fact_restatement_or_end(tmp_path):
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder, session_hex
    builder = SyntheticKnowledgeBuilder(tmp_path/'repository')
    sid = session_hex(1)
    builder.add_session(sid, 'main-session', world='world', lineage='main')
    source = builder.add_frame(sid, 1, 5)
    builder.records.append(builder.make_fact(fact_id='cache-old', statement_kind='state', state_key='key-cache',
        text='The box is full.', citations=[source], published_in='v1', session='curator-v1', bind_world=True))
    builder.records.append(builder.make_fact(fact_id='camp-fire', statement_kind='state', text='The fire is lit.',
        citations=[source], published_in='v1', session='curator-v1', bind_world=True))
    builder.records.append(builder.make_article(slug='cache-guide', title='Cache guide', lead='Check the box.',
        body=[dict(text='The box is full.', facts=['cache-old'])], published_in='v1', session='curator-v1'))
    for slug in ('fire-guide', 'wrong-fire-guide'):
        builder.records.append(builder.make_article(slug=slug, title=slug, lead='Check the fire.',
            body=[dict(text='The fire is lit.', facts=['camp-fire'])], published_in='v1', session='curator-v1'))
    builder.commit_version(coverage_session='main-session', last_step=5)
    builder.supersede_fact(['cache-old'], builder.make_fact(fact_id='cache', statement_kind='state',
        state_key='key-cache', text='The storage box is full.', citations=[source], published_in='v2',
        session='curator-v2', bind_world=True),
        reason_kind='restated')
    builder.revise_article('cache-guide', builder.make_article(slug='cache-guide', title='Cache guide',
        lead='Check the storage box.', body=[dict(text='The storage box is full.', facts=['cache'])],
        published_in='v2', session='curator-v2'))
    builder.retire_article('fire-guide', reason='The fact stands alone.', reason_kind='editorial',
                           published_in='v2', session='curator-v2')
    builder.retire_article('wrong-fire-guide', reason='The lead is wrong.', reason_kind='wrong',
                           published_in='v2', session='curator-v2')
    builder.commit_version(coverage_session='main-session', last_step=5)
    end = builder.add_frame(sid, 2, 10)
    builder.retire_fact_ended('camp-fire', reason='The fire went out.', end='transition',
                              end_citations=[end], published_in='v3', session='curator-v3')
    version = builder.commit_version(coverage_session='main-session', last_step=10)
    fixture = dict(repo_path=builder.path, version=version)
    target = dict(world='world', lineage='main')
    value = publish(fixture, **target)
    assert {row['id'] for row in value['facts']} == {'cache'}
    assert value['history']['replaced']['cache-guide@v1'] == dict(reason='restated', by=['cache-guide'], premise='uncertain')
    assert value['history']['ended'] == ['camp-fire', 'fire-guide']
    assert value['history']['retracted'] == ['wrong-fire-guide']


def test_changed_clocks_anchor_display_mobile_frame_and_two_strength_depends_on(tmp_path):
    """End-to-end Batch 1 export checks: `changed` MV-Register + pre-change fork survival, direct `clock_label`
    and tagged `prior_clock` carry-forward, `anchor_display`, mobile-frame move-and-restore (#1021), and
    two-strength `depends_on` (`state_key` entity pin vs fact-ID reading pin) with expanded backlinks."""
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder, position, session_hex
    builder = SyntheticKnowledgeBuilder(tmp_path / 'batch1-export')
    sid_main, sid_fork = session_hex(61), session_hex(62)
    builder.add_session(sid_main, 'main-s1', world='world', lineage='main')
    f1 = builder.add_frame(sid_main, 1, 10)
    f2_modal = builder.add_frame(sid_main, 2, 14)
    builder.add_clock(f1, 'Spring, day 61 8:00 AM')
    builder.records.extend([
        builder.make_fact(fact_id='rv-parked-camp', statement_kind='state', state_key='luxury-rv',
                          subject='Luxury RV', text='The Luxury RV is parked at the campground.',
                          depiction_source_id=f1, citations=[f1], published_in='v1', session='c1', bind_world=True),
        builder.make_fact(fact_id='rv-interior-bed', statement_kind='state', state_key='rv-bed',
                          anchor='luxury-rv', text='The bed inside the RV holds a blanket.',
                          citations=[f2_modal], published_in='v1', session='c1', bind_world=True),
        builder.make_fact(fact_id='rv-door-toggle', statement_kind='inference',
                          text='The RV side door unlocks from the interior panel.',
                          links=[{'rel': 'depends_on', 'target': 'luxury-rv'}],
                          citations=[f1], published_in='v1', session='c1', bind_world=True),
        builder.make_fact(fact_id='fire-beside-rv', statement_kind='state', state_key='fire-ring-site',
                          text='The fire ring sits two tiles east of the parked RV.',
                          links=[{'rel': 'depends_on', 'target': 'rv-parked-camp'}],
                          citations=[f1], published_in='v1', session='c1', bind_world=True),
    ])
    builder.commit_version(coverage_session='main-s1', last_step=14)

    # Fork before the RV moves.
    builder.add_session(sid_fork, 'fork-s1', world='world', lineage='fork',
                        branch=dict(parent='main', fork_at=position('main-s1', 15), fork_version='v1'))
    ff1 = builder.add_frame(sid_fork, 1, 16, order_index=2)
    builder.commit_version(coverage_session='fork-s1', last_step=16)

    # Move the RV on `main` via `changed` supersession.
    f3 = builder.add_frame(sid_main, 3, 25)
    builder.add_clock(f3, 'Spring, day 61 11:30 AM')
    builder.supersede_fact(
        ['rv-parked-camp'],
        builder.make_fact(fact_id='rv-parked-road', statement_kind='state', state_key='luxury-rv',
                          subject='Luxury RV', text='The Luxury RV is parked along the north road.',
                          citations=[f3], published_in='v3', session='c3', bind_world=True),
        reason_kind='changed',
    )
    version = builder.commit_version(coverage_session='main-s1', last_step=25)
    fixture = dict(repo_path=builder.path, version=version)

    # Main lineage: RV moved -> interior anchored fact survives clean; entity-key pin stays quiet with backlink on new reading;
    # extrinsic placement-coupled reading pin flags needs_review!
    main_view, _ = freeze(tmp_path / 'main', fixture, world='world', lineage='main')
    assert main_view['frame_clocks'] == {f1: 'Spring, day 61 8:00 AM', f3: 'Spring, day 61 11:30 AM'}
    assert resolution(main_view, 'rv-parked-camp') == 'changed'
    assert [row['id'] for row in main_view['facts'] if row.get('state_key') == 'luxury-rv'] == ['rv-parked-road']
    rv_now = public_row(main_view, 'rv-parked-road')
    assert rv_now['seen']['clock_label'] == 'Spring, day 61 11:30 AM'
    assert {'rel': 'depends_on', 'source': 'rv-door-toggle'} in rv_now['backlinks']
    bed = public_row(main_view, 'rv-interior-bed')
    assert bed['needs_review'] is False
    assert bed['anchor'] == 'luxury-rv' and bed['anchor_display'] == 'Luxury RV'
    assert bed['seen']['prior_clock'] == {'label': 'Spring, day 61 8:00 AM', 'step_offset': 4}
    assert 'clock_label' not in bed['seen']
    toggle = public_row(main_view, 'rv-door-toggle')
    assert toggle['needs_review'] is False and toggle['stale_citations'] == []
    extrinsic = public_row(main_view, 'fire-beside-rv')
    assert extrinsic['needs_review'] is True and extrinsic['stale_citations'] == ['rv-parked-camp']

    # Pre-change fork keeps the old RV location alive and un-falsified!
    fork_view, _ = freeze(tmp_path / 'fork', fixture, world='world', lineage='fork')
    assert [row['id'] for row in fork_view['facts'] if row.get('state_key') == 'luxury-rv'] == ['rv-parked-camp']
    assert public_row(fork_view, 'fire-beside-rv')['needs_review'] is False
    assert ff1 not in fork_view['frame_clocks']


def test_anchor_display_never_leaks_across_lineages_or_retracted_facts(tmp_path):
    """anchor_display uses surviving non-retracted lineage history only."""
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder, position
    from tools import knowledge_export

    builder = SyntheticKnowledgeBuilder(tmp_path / 'anchor_leak')
    sid_main, sid_fork = '1' * 32, '2' * 32
    builder.add_session(sid_main, 'main-s1', world='world', lineage='main')
    f1 = builder.add_frame(sid_main, 1, 10)
    # v1: main adds subjectless van reading + a retracted reading with a misleading subject.
    builder.records.append(builder.make_fact(
        fact_id='van-parked', statement_kind='state', state_key='camp-van',
        text='Van is parked by the road.', citations=[f1], published_in='v1', session='c1', bind_world=True,
    ))
    builder.records.append(builder.make_fact(
        fact_id='van-wrong', statement_kind='state', state_key='camp-van', subject='Retracted Ghost Truck',
        text='Wrong truck.', citations=[f1], published_in='v1', session='c1', bind_world=True,
        links=[{'rel': 'contradicts', 'target': 'van-parked'}],
    ))
    builder.commit_version(coverage_session='main-s1', last_step=10)

    # v2: fork branches at step 12; main retracts van-wrong and later changes van-parked -> van-burned (with subject).
    builder.add_session(sid_fork, 'fork-s1', world='world', lineage='fork',
                        branch=dict(parent='main', fork_at=position('main-s1', 12), fork_version='v1'))
    f2 = builder.add_frame(sid_main, 2, 20)
    ff1 = builder.add_frame(sid_fork, 1, 15, order_index=2)
    builder.retire_fact_wrong('van-wrong', reason='Misread.', citations=[f2], published_in='v2', session='c2')
    builder.supersede_fact(
        ['van-parked'],
        builder.make_fact(fact_id='van-burned', statement_kind='state', state_key='camp-van',
                          subject='Burned-out van wreck', text='The van burned out.',
                          citations=[f2], published_in='v2', session='c2', bind_world=True),
        reason_kind='changed',
    )
    builder.records.append(builder.make_fact(
        fact_id='crate-in-van', statement_kind='observation', anchor='camp-van',
        text='A wooden crate sits inside.', citations=[ff1], published_in='v2', session='c2', bind_world=True,
    ))
    builder.records.append(builder.make_fact(
        fact_id='ash-in-van', statement_kind='observation', anchor='camp-van',
        text='Ash coats the floor.', citations=[f2], published_in='v2', session='c2', bind_world=True,
    ))
    version = builder.commit_version(coverage_session='main-s1', last_step=20)

    # Fork has both original readings. A later parent correction cannot publish the successor there.
    fork_delivered = knowledge_export.published(builder.path, version, world='world', lineage='fork')
    crate = next(f for f in fork_delivered['facts'] if f['id'] == 'crate-in-van')
    assert crate['anchor_display'] == public_row(fork_delivered, 'van-wrong')['subject']
    assert 'Burned-out van wreck' not in json.dumps(fork_delivered)

    main_full = knowledge_export.published(builder.path, version, world='world', lineage='main')
    assert next(f for f in main_full['facts'] if f['id'] == 'ash-in-van')['anchor_display'] == 'Burned-out van wreck'


def test_full_delivery_matches_frozen_golden(tmp_path, monkeypatch):
    from pathlib import Path

    from jsonschema import Draft202012Validator

    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder
    from tools import knowledge_export as ke

    builder = SyntheticKnowledgeBuilder(tmp_path/'repository')
    sid = '1' * 32
    builder.add_session(sid, 'golden-run', world='golden-world', lineage='golden-main')
    frames = {step: builder.add_frame(sid, step, step) for step in (12, 15, 17, 20, 21, 23, 24, 25, 26, 27, 28, 30)}

    def make(identity, step, text, key=None):
        fields = dict(statement_kind='state', state_key=key) if key else {}
        return builder.make_fact(fact_id=identity, text=text, citations=[frames[step]], tags=['reserve'],
                                 published_in=builder.next_version(), session='curator', bind_world=True, **fields)

    north = 'The north tank holds six litres.'
    south = 'The south tank holds seven litres.'
    builder.records.extend([
        make('check-v1', 20, 'The reserve was checked.'),
        make('label-v1', 28, 'The label reads potable.'),
        make('merge-v1', 24, 'A sealed crate was visible.'),
        make('merge-private-origin', 24, 'A second sealed crate was visible.'),
        make('north-v1', 15, north, 'north-tank'),
        make('south-v1', 17, south, 'south-tank'),
        make('west-v1', 25, 'The west tank holds three litres.', 'west-tank'),
        make('ended-reserve', 23, 'The portable tank held two litres.', 'portable-tank'),
        make('retracted-count', 12, 'Four full reserve tanks are visible.'),
    ])
    builder.commit_version(coverage_session='golden-run', last_step=28)

    for ids, new, reason in [
        (['check-v1'], make('check-v2', 20, 'The reserve is visually checked.'), 'restated'),
        (['label-v1'], make('label-v2', 30, 'The label reads nonpotable.'), 'corrected'),
        (['merge-v1', 'merge-private-origin'], make('merge-v3', 24, 'Both sealed crates were visible.'), 'restated'),
        (['north-v1'], make('north-v2', 15, north, 'north-tank'), 'restated'),
        (['south-v1'], make('south-private-hop', 17, south, 'south-tank'), 'restated'),
        (['west-v1'], make('west-v2', 27, 'The west tank holds one litre.', 'west-tank'), 'changed'),
    ]:
        builder.supersede_fact(ids, new, reason_kind=reason)
    builder.retire_fact_wrong('retracted-count', reason='The old count included empty tanks.', citations=[frames[21]],
                              published_in=builder.next_version(), session='curator')
    builder.retire_fact_ended('ended-reserve', reason='The tank was removed.', end='transition',
                               end_citations=[frames[26]], published_in=builder.next_version(), session='curator')
    builder.commit_version(coverage_session='golden-run', last_step=30)
    builder.supersede_fact(['north-v2'], make('north-v3', 15, north, 'north-tank'), reason_kind='restated')
    builder.supersede_fact(['south-private-hop'], make('south-v3', 17, south, 'south-tank'), reason_kind='restated')
    version = builder.commit_version(coverage_session='golden-run', last_step=30)

    disclose_old_id = ke._TargetView.disclose_old_id
    hidden = {'merge-private-origin', 'south-private-hop'}
    monkeypatch.setattr(ke._TargetView, 'disclose_old_id',
                        lambda self, row, live: row['id'] not in hidden and disclose_old_id(self, row, live))
    target = dict(world='golden-world', lineage='golden-main')
    full = ke.published(builder.path, version, **target)
    root = Path(__file__).resolve().parents[1]
    validator = Draft202012Validator(json.loads((root/'schemas/delivered-knowledge.schema.json').read_bytes()))
    golden = root/'tests/fixtures/delivered-knowledge-7/valid'
    for document, name in [(full, 'wave2-full-delivery.json')]:
        expected = json.loads((golden/name).read_bytes())
        validator.validate(document)
        validator.validate(expected)
        # Real Git commit stamps differ from the illustrative golden stamps.
        stamps = {field: expected[field] for field in ('version', 'commit', 'repository_id')}
        assert dict(document, **stamps) == expected
        assert all(identity not in json.dumps(document) for identity in hidden)


def test_stale_state_key_resolves_to_terminal_history_and_shared_end_evidence(tmp_path):
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder
    from tools.knowledge_export import published

    builder = SyntheticKnowledgeBuilder(tmp_path / 'repository')
    session, name = '1' * 32, 'work-session'
    builder.add_session(session, name, world='example-world', lineage='main')
    start, update, end = [builder.add_frame(session, step, step) for step in (1, 2, 3)]

    def make(identity, source, **fields):
        return builder.make_fact(fact_id=identity, text=f'Observed {identity.replace("-", " ")}.',
                                 citations=[source], published_in=builder.next_version(),
                                 session='curator', bind_world=True, **fields)

    key = dict(statement_kind='state', state_key='pending-work')
    builder.records.append(make('work-accepted', start, **key))
    builder.commit_version(coverage_session=name, last_step=1)
    builder.supersede_fact(['work-accepted'], make('work-in-progress', update, **key), reason_kind='changed')
    builder.records.append(make('work-dependent', update, links=[dict(rel='depends_on', target='pending-work')]))
    builder.commit_version(coverage_session=name, last_step=2)
    builder.retire_fact_ended('work-in-progress', reason='The work ended.', end='transition',
                              end_citations=[end], published_in=builder.next_version(), session='curator')
    builder.records.extend([
        make('work-completed', end, statement_kind='outcome'),
        make('completion-dialogue', end),
        make('out-of-scope-evidence', end, scope_axes={'ruleset': 'other'}),
        make('earlier-evidence', update),
    ])
    version = builder.commit_version(coverage_session=name, last_step=3)
    target = dict(world='example-world', lineage='main', context={'ruleset': 'standard'})
    full = published(builder.path, version, **target)
    assert public_row(full, 'work-dependent')['stale_citations'] == ['work-in-progress']
    assert 'work-accepted' in full['history']['ended']
    assert full['history']['retirement_evidence_candidates'] == {
        'work-in-progress': ['completion-dialogue', 'work-completed'],
    }
    package = tmp_path / 'package'
    export(package, builder.path, version=version, **target)
    delivered = read_delivery(package / 'delivered-knowledge.json')
    assert delivered['history']['retirement_evidence_candidates'] == full['history']['retirement_evidence_candidates']


def test_archive_body_source_and_anchor_disclosure_are_independent(tmp_path):
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder
    from tools import knowledge_export as ke

    builder = SyntheticKnowledgeBuilder(tmp_path/'repository')
    sid = 'a' * 32
    world, lineage = 'private-world', 'private-main'
    builder.add_session(sid, 'private-run', world=world, lineage=lineage)
    origin, private_source, second, end, last = [builder.add_frame(sid, i, i) for i in range(1, 6)]
    builder.add_clock(origin, 'Day one')
    builder.add_clock(second, 'Day three')

    def fact(identity, text, citations, **fields):
        return builder.make_fact(fact_id=identity, text=text, citations=citations, tags=['cache'],
                                 published_in=builder.next_version(), session='curator', **fields)

    builder.records.extend([
        fact('safe-reading', 'An earlier cache was visible.', [origin, private_source], bind_world=True),
        fact('private-reading', 'A different trial cache was visible.', [origin], scope_axes={'mode': 'trial'},
             bind_world=True),
        fact('unsafe-reading', 'An old door is visible.', [second], bind_world=True, statement_kind='state',
             state_key='door-key', subject='Door next to private-reading'),
        fact('oversized-reading', 'é' * 16_000, [second], bind_world=True, statement_kind='state',
             state_key='oversized-key', subject='Oversized body subject'),
        fact('raw-label-reading', 'A lookout was visible in private-world.', [second], bind_world=True),
        fact('frame-in-history', f'An earlier lookout appears in frame{private_source.upper()}.png.', [origin], bind_world=True),
        fact('frame-in-subject', 'The old gate was visible.', [origin], bind_world=True, statement_kind='state',
             state_key='gate-key', subject=f'Gate frame{private_source.upper()}.png'),
        fact('shared-current', 'A cache marker is visible.', [origin], bind_world=True),
    ])
    builder.add_session('3' * 32, 'trial-run', context={'mode': 'trial'})
    for slug, cited in [('safe-guide', ['safe-reading', 'shared-current']),
                        ('unsafe-guide', ['safe-reading', 'private-reading'])]:
        builder.records.append(builder.make_article(slug=slug, title=slug, lead='Check the marker.',
            body=[dict(text='Inspect each visible cache.', facts=cited)], published_in=builder.next_version(),
            session='curator'))
    builder.commit_version(coverage_session='private-run', last_step=3)
    for identity in ('safe-reading', 'private-reading', 'unsafe-reading', 'oversized-reading', 'raw-label-reading',
                     'frame-in-history', 'frame-in-subject'):
        builder.retire_fact_ended(identity, reason='The reading ended.', end='transition', end_citations=[end],
                                  published_in=builder.next_version(), session='curator')
    for slug in ('safe-guide', 'unsafe-guide'):
        builder.retire_article(slug, reason='The guide expired.', reason_kind='editorial',
                               published_in=builder.next_version(), session='curator')
    builder.records.extend([
        fact('door-sighting', 'A chalk mark is visible.', [last], bind_world=True, anchor='door-key'),
        fact('large-sighting', 'A small tag is visible.', [last], bind_world=True, anchor='oversized-key'),
        fact('gate-sighting', 'A latch is visible.', [last], bind_world=True, anchor='gate-key'),
    ])
    version = builder.commit_version(coverage_session='private-run', last_step=5)
    doc = ke.published(builder.path, version, world=world, lineage=lineage)
    archive = {row['id']: row for row in doc['archive']['records']}
    assert set(archive) == {'safe-reading', 'safe-guide@v1'}
    assert archive['safe-reading']['sources'] == archive['safe-guide@v1']['sources'] == [
        {'source_id': origin, 'clickable': False}]
    assert 'prior_clock' not in archive['safe-reading']['observed']
    assert 'clock_label' not in archive['safe-reading']['observed']
    assert {'unsafe-reading', 'oversized-reading', 'raw-label-reading'} <= set(doc['history']['ended'])
    assert public_row(doc, 'door-sighting')['anchor_display'] == 'door key'
    assert public_row(doc, 'large-sighting')['anchor_display'] == 'oversized key'
    assert public_row(doc, 'gate-sighting')['anchor_display'] == 'gate key'
    for hidden in ('private-reading', 'Oversized body subject', world, lineage, private_source):
        assert hidden not in json.dumps(doc)
    assert private_source.upper() not in json.dumps(doc)
    unknown = ke.published(builder.path, version, world=world)
    assert unknown['archive']['records'] == []
    assert unknown['history'] == {'replaced': {}, 'ended': [], 'retracted': [], 'retirement_evidence_candidates': {}}


def test_changed_restatement_changed_back_never_recovers_equivalence(tmp_path):
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder

    builder = SyntheticKnowledgeBuilder(tmp_path/'repository')
    sid = '4' * 32
    builder.add_session(sid, 'recorded-run', world='land', lineage='main')
    steps = {n: builder.add_frame(sid, n, n) for n in (1, 2, 3)}

    def reading(identity, amount, step):
        return builder.make_fact(fact_id=identity, text=f'The tank holds {amount} litres.', citations=[steps[step]],
                                 published_in=builder.next_version(), session='curator', bind_world=True,
                                 statement_kind='state', state_key='tank')
    builder.records.append(reading('tank-original', 3, 1))
    builder.commit_version(coverage_session='recorded-run', last_step=1)
    transitions = [('tank-original', 'tank-updated', 1, 2, 'changed'),
                   ('tank-updated', 'tank-restated', 1, 2, 'restated'),
                   ('tank-restated', 'tank-returned', 3, 3, 'changed')]
    for old, new, amount, step, reason in transitions:
        builder.supersede_fact([old], reading(new, amount, step), reason_kind=reason)
        version = builder.commit_version(coverage_session='recorded-run', last_step=step)
    doc = publish(dict(repo_path=builder.path, version=version), world='land', lineage='main')
    assert doc['history']['replaced']['tank-original'] == dict(reason='changed', by=['tank-returned'], premise='uncertain')


def test_units_assign_exclusive_and_shared_facts_across_many_articles():
    count = 4000
    facts = [dict(id=f'own-{n}') for n in range(count)] + [dict(id='shared'), dict(id='loose')]
    articles = [dict(id=f'article-{n}', body=[dict(facts=[f'own-{n}', 'shared'] if n < 2 else [f'own-{n}'])])
                for n in range(count)]
    layout = units(dict(articles=articles, facts=facts))
    by_id = {unit['id']: unit for unit in layout['units']}
    assert by_id['article-0']['fact_ids'] == ['own-0'] and by_id['article-3999']['fact_ids'] == ['own-3999']
    assert by_id['loose'] == dict(id='loose', article_id=None, fact_ids=['loose'])
    assert 'shared' not in by_id and layout['shared'] == [dict(fact_id='shared', article_ids=['article-0', 'article-1'])]


@pytest.mark.parametrize('private, text, expected', [
    ({'Nest-7', 'a b'}, 'see nest-7.', True),
    ({'Nest-7'}, 'nest-70 and x-nest-7', False),
    ({'nest-7'}, 'NEST-7', True),
    ({'a b'}, 'the A  b and a b', True),
    ({'a b'}, 'xa b', False),
    ({'0123456789abcdef0123456789abcdef-3'}, 'frame 0123456789ABCDEF0123456789abcdef-3 here', True),
    ({'0123456789abcdef0123456789abcdef-3'}, '0123456789abcdef0123456789abcdef-33', False),
    (set(), 'anything', False),
])
def test_unsafe_matcher_keeps_the_bounded_name_and_frame_rules(private, text, expected):
    from tools.knowledge_export import _unsafe_strings
    unsafe = _unsafe_strings(private)
    assert unsafe(text) is expected
    assert unsafe(dict(text=text, id=text)) is expected and unsafe(dict(id=text, kind='x')) is False
    unsafe.extend({'later'})
    assert unsafe('a later one') is True


def test_anchor_display_prefers_latest_reading_then_unsuperseded_archive_subject():
    from tools.knowledge_export import _TargetView
    facts = [dict(id='a', state_key='door-state', subject='old door', seen=dict(order=[1, 1, 1])),
             dict(id='b', state_key='door-state', subject='new door', seen=dict(order=[1, 1, 2])),
             dict(id='c', state_key='bare-key', seen=dict(order=[1, 1, 3]))]
    archive = dict(records=[
        dict(id='x', state_key='gone-state', subject='kept', disposition='ended', observed=dict(order=[1, 1, 1])),
        dict(id='y', state_key='gone-state', subject='later', disposition='restated', observed=dict(order=[1, 1, 2])),
        dict(id='z', state_key='gone-state', subject='retracted', disposition='retracted', observed=dict(order=[1, 1, 9]))])
    display = _TargetView._anchor_displays(facts, archive)
    assert [display(key) for key in ('door-state', 'bare-key', 'gone-state', 'missing-key')] == [
        'new door', 'bare key', 'later', 'missing key']


def test_repository_export_leaves_no_directory_for_a_gitlink(tmp_path):
    from harness.curator.knowledge import KnowledgeError, Repository
    from tests.test_live_runner_gitlink import poison_v0

    repo = Repository(tmp_path / 'knowledge', 'cdda')
    poison_v0(repo)
    destination = tmp_path / 'export'
    with pytest.raises(KnowledgeError, match='snapshot contains a non-regular file.*gitlink 160000'):
        repo.export('v0', destination)
    assert not destination.exists()
