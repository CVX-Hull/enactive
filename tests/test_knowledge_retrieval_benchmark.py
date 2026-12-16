"""The #936 retrieval benchmark and curator recount on synthetic fixtures; neither test reads the sealed store."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from tools import curator_history_recount as recount
from tools import knowledge_retrieval_benchmark as bench

SEEN = {'session': 's', 'actor': 'actor-1', 'step': 1, 'order': [1, 1, 1]}


def delivered(articles: list[dict], facts: list[dict]) -> dict:
    return dict(schema='delivered-knowledge/2', version='v1', commit='a' * 40, repository_id='b' * 40,
                coverage=None, articles=articles, facts=facts)


def article(id: str, title: str, lead: str, body: list[tuple[str, list[str]]], links: list[str] = ()) -> dict:
    return dict(id=id, title=title, lead=lead, body=[dict(text=t, facts=f) for t, f in body], links=list(links),
                last_confirmed=SEEN)


def fact(id: str, subject: str, text: str, type: str = 'observation') -> dict:
    return dict(id=id, type=type, subject=subject, text=text, seen=SEEN)


@pytest.fixture
def corpus() -> bench.Corpus:
    return bench.Corpus('s', delivered(
        [article('water', 'Water boiling', 'Boil water before drinking.',
                 [('Boiling water makes it safe.', ['boil-time'])], ['Fire starting', 'Missing title']),
         article('fire', 'Fire starting', 'Light a fire first.', [('A matchbook lights a fire.', ['matchbook'])])],
        [fact('boil-time', 'Boiling', 'Boiling water takes 25 minutes on a stove.', 'recipe'),
         fact('matchbook', 'Matchbook', 'The matchbook lights a fire.', 'control'),
         fact('snow', 'Snow', 'Snow fell on the lake.')]))


def test_recomputed_scores_keep_the_production_order(corpus):
    for query in ('boiling water', 'matchbook fire', 'snow lake', 'nothing matches'):
        assert corpus.rank('prod_bm25', query) == corpus.ordered(corpus.bm25(query))[:bench.LIMIT]


def test_snapshot_mode_uses_current_delivered_reader(tmp_path, capsys):
    from test_player_knowledge_query import document, fact as player_fact

    path = tmp_path / 'delivered.json'
    path.write_text(json.dumps(document([], [player_fact('water', 'Boil water.')]), ensure_ascii=False))
    assert bench.main(['--snapshot', str(path), '--query', 'boil water']) == 0
    result = json.loads(capsys.readouterr().out)
    assert (result['delivered_schema'], result['version'], result['facts']) == ('delivered-knowledge/7', 'v1', 1)
    assert [hit['id'] for hit in result['queries'][0]['hits']] == ['water']


def test_graph_joins_citations_and_title_links_and_counts_unresolved_ones(corpus):
    position = corpus.position
    assert corpus.neighbours[position['water']] == sorted([position['fire'], position['boil-time']])
    assert corpus.neighbours[position['fire']] == sorted([position['water'], position['matchbook']])
    assert corpus.unresolved_links == 1


def test_one_hop_reaches_a_seed_neighbour_but_never_an_unreached_record(corpus):
    assert corpus.ids(corpus.rank('bm25_1hop', 'boiling water')) == ['water', 'boil-time', 'fire']
    assert 'fire' not in corpus.ids(corpus.rank('prod_bm25', 'boiling water'))
    assert corpus.rank('bm25_1hop', 'nothing matches') == []


def test_sealed_v3_projection_preserves_the_frozen_statement_mapping_and_condition_note():
    from test_player_knowledge_query import document, fact as player_fact

    kinds = ['instance_state', 'interface', 'entity_property', 'mechanic', 'strategy']
    snapshot = document([], [player_fact(kind.replace('_', '-'), 'Observation text.') for kind in kinds])
    snapshot['schema'] = 'delivered-knowledge/3'
    del snapshot['frame_clocks']
    for f, kind in zip(snapshot['facts'], kinds):
        f['seen'] = dict(f['seen'], actor='010', order=[1, '010', 1])
        del f['statement_kind']
        f.update(claim_kind=kind, evidence_basis='observed', condition_unverified=True)
    snapshot['facts'][0].update(
        scope={'game': 'example', 'world': None}, branch_relation='same',
        when={'note': 'While the latch is open.', 'requires': {'ruleset': 'standard'}},
    )
    snapshot['facts'][1]['when'] = {'note': '  ', 'requires': {}}
    original = json.loads(json.dumps(snapshot))

    from harness.historical.benchmark_knowledge import DOCUMENT, project_delivered_v3
    derived = project_delivered_v3(snapshot)
    projected, knowledge = derived.document, derived.knowledge()
    assert snapshot == original
    # Every invented field is named apart from what the sealed record says.
    assert derived.source_schema == 'delivered-knowledge/3'
    assert derived.synthesized == {DOCUMENT: ('schema', 'frame_clocks', 'archive'), 'instance-state': ('state_key',)}
    assert all(row['seen']['order'] == [1, 10, 1] for row in projected['facts'])
    assert projected['schema'] == 'delivered-knowledge/7' and projected['frame_clocks'] == {}
    assert [f['statement_kind'] for f in knowledge.records] == [
        'state', 'observation', 'observation', 'observation', 'inference',
    ]
    state, *unkeyed = knowledge.records
    assert state['state_key'] == 'legacy-key-instance-state' and state['when'] == 'While the latch is open.'
    assert all('state_key' not in f and 'when' not in f for f in unkeyed)
    assert all(not {'claim_kind', 'evidence_basis', 'condition_unverified'}.intersection(f) for f in knowledge.records)


def test_old_shapes_are_projected_only_in_the_historical_reader_and_the_sealed_records_stay_apart(corpus):
    """Pass 4 #11: the benchmark tools stamp no old shape as the current schema; the historical projection does, never
    mutating its input, and names each synthesized field in the derived record."""
    from harness.historical import benchmark_knowledge as historical
    for tool in ('tools/knowledge_retrieval_benchmark.py', 'tools/player_host_replay_benchmark.py'):
        text = (Path(__file__).resolve().parents[1] / tool).read_text()
        assert 'schema=production.SCHEMA' not in text and 'schema=SCHEMA' not in text, tool
        assert 'LEGACY_CLAIM_KINDS' not in text and '_integer_orders' not in text, tool
    value = delivered([article('a', 'A', 'Lead.', [('Claim.', ['f'])])],
                      [fact('f', 'F', 'Fact text.', 'world_observation'), fact('g', 'G', 'Other.')])
    original = json.loads(json.dumps(value))
    derived, records = historical.project_delivered_v2(value)
    assert value == original and records == value['articles'] + value['facts']      # the sealed records, unchanged
    assert derived.source_schema == 'delivered-knowledge/2' and derived.document['schema'] == bench.production.SCHEMA
    assert set(derived.synthesized['f']) >= {'statement_kind', 'citation_source_ids', 'state_key', 'scope'}
    assert 'state_key' not in derived.synthesized['g'] and 'revision' in derived.synthesized['a']
    assert corpus.records[0] is not corpus.knowledge.records[0] and 'scope' not in corpus.records[0]
    with pytest.raises(ValueError, match='delivered-knowledge/2'):
        historical.project_delivered_v2(dict(value, schema='delivered-knowledge/3'))
    with pytest.raises(ValueError, match='delivered-knowledge/3'):
        historical.project_delivered_v3(dict(value, schema='delivered-knowledge/2'))
    sealed_v4 = dict(bench.production.empty(), schema='delivered-knowledge/4',
                     history={'replaced': {'x': {'by': ['b', 'a'], 'reason': 'corrected'}}, 'ended': [], 'retracted': []},
                     facts=[dict(seen=dict(order=[1, '002', 3]))])
    before = json.loads(json.dumps(sealed_v4))
    projected = historical.project_delivered_v4(sealed_v4)
    assert sealed_v4 == before and projected.document['facts'][0]['seen']['order'] == [1, 2, 3]
    assert projected.document['history']['replaced']['x'] == {'by': ['a', 'b'], 'reason': 'corrected', 'premise': 'stale'}
    assert projected.synthesized == {historical.DOCUMENT: ('schema', 'archive')}
    with pytest.raises(ValueError, match='delivered-knowledge/4'):
        historical.project_delivered_v4(dict(sealed_v4, schema=bench.production.SCHEMA))


def test_an_isolated_record_takes_no_seed_slot(corpus, monkeypatch):
    monkeypatch.setattr(bench.production, 'SEEDS', 1)
    scores = corpus.bm25('snow lake water')
    snow, water = corpus.position['snow'], corpus.position['water']
    assert not corpus.neighbours[snow] and max(range(len(scores)), key=scores.__getitem__) == snow
    assert scores[corpus.position['fire']] == 0
    assert corpus.ids(corpus.rank('bm25_1hop', 'snow lake water'))[:2] == ['snow', 'water']
    assert 'fire' in corpus.ids(corpus.rank('bm25_1hop', 'snow lake water'))
    assert scores[water] > 0


def test_the_skip_drops_only_a_fact_that_a_kept_article_cites(corpus):
    water, boil = corpus.position['water'], corpus.position['boil-time']
    assert corpus.walk([water, boil], skip=True) == [water]
    assert corpus.walk([boil, water], skip=True) == [boil, water]
    assert corpus.ids(corpus.rank('bm25_1hop_skip', 'boiling water')) == ['water', 'fire']


def test_reads_count_zero_for_a_shown_fact_one_through_a_citing_article_and_none_otherwise(corpus):
    water, boil, snow = (corpus.position[i] for i in ('water', 'boil-time', 'snow'))
    assert bench.reads_to_answer(corpus, [boil], ('boil-time',), 5) == 0
    assert bench.reads_to_answer(corpus, [water], ('boil-time',), 5) == 1
    assert bench.reads_to_answer(corpus, [snow], ('boil-time',), 5) is None
    assert bench.reached(corpus, [water, snow]) == 3


def test_a_label_whose_detail_the_citing_prose_states_is_refused(corpus):
    stated = bench.DirectAnswer('s', 'T', 'test', 'boiling water', ('boil-time',), 'water', 'stated')
    with pytest.raises(ValueError, match='prose states'):
        bench.check_label(corpus, stated)
    absent = bench.DirectAnswer('s', 'T', 'test', 'how many minutes to boil water', ('boil-time',), '99 minutes',
                                'absent')
    with pytest.raises(ValueError, match='is not in'):
        bench.check_label(corpus, absent)
    unasked = bench.DirectAnswer('s', 'T', 'test', 'boiling water', ('boil-time',), '25 minutes', 'not asked')
    with pytest.raises(ValueError, match='does not ask'):
        bench.check_label(corpus, unasked)


def test_the_paired_comparison_drops_a_skip_that_hides_the_direct_answer(corpus):
    label = bench.DirectAnswer('s', 'T', 'test', 'minutes to boil water before drinking', ('boil-time',),
                               '25 minutes', 'omitted')
    result = bench.paired_skip({'s': corpus}, (label,))
    assert result['suppressed'] == 1
    assert result['no_skip']['fact_recall_at_5'] == 1.0 and result['skip']['fact_recall_at_5'] == 0.0
    assert (result['no_skip']['reads_at_5'], result['skip']['reads_at_5']) == (0, 1)
    assert result['decision'] == 'DROP coverage skip'
    with pytest.raises(ValueError, match='empty'):
        bench.paired_skip({'s': corpus}, ())


def test_suppressing_a_gold_fact_ranked_six_to_ten_adds_a_read(monkeypatch):
    fillers = [fact(f'filler-{n}', 'Filler', f'Filler record {n}.') for n in range(10)]
    wide = bench.Corpus('w', delivered(
        [article('guide', 'Guide', 'A guide.', [('The guide cites the boiling time.', ['gold'])])],
        [fact('gold', 'Boiling', 'Boiling water takes 25 minutes.'), *fillers]))
    position = wide.position
    order = [position[i] for i in ('guide', *(f'filler-{n}' for n in range(4)), 'gold',
                                   *(f'filler-{n}' for n in range(4, 10)))]
    monkeypatch.setattr(wide, 'rank', lambda method, query: wide.walk(order, skip=method == 'bm25_1hop_skip'))
    label = bench.DirectAnswer('w', 'T', 'test', 'how many minutes', ('gold',), '25 minutes', 'rank six')
    result = bench.paired_skip({'w': wide}, (label,))
    assert result['rows'][0]['no_skip']['fact_rank_at_10'] == 6 and result['suppressed'] == 1
    assert (result['no_skip']['reads_at_5'], result['skip']['reads_at_5']) == (1, 1)
    assert (result['no_skip']['reads_at_10'], result['skip']['reads_at_10']) == (0, 1)
    assert result['adds_reads'] == {'at_5': False, 'at_10': True}
    conditions = result['conditions']
    assert conditions['raises_reached_at_10'] and conditions['keeps_fact_recall_at_5']
    assert conditions['keeps_fact_mrr_at_5'] and conditions['adds_no_reads'] is False
    assert result['decision'] == 'DROP coverage skip'


def test_the_shipped_labels_are_explicit_questions_beside_the_frozen_924_queries():
    queries = {(q.corpus, q.label): q.text for q in bench.QUERIES}
    assert len(bench.QUERIES) == 30 and len(bench.LIVE) == 2
    assert bench.DIRECT_ANSWERS
    for label in bench.DIRECT_ANSWERS:
        corpus, _, number = label.topic.rpartition(' ')
        assert (label.corpus, number) in queries and corpus == f'#924 {label.corpus}'
        assert label.text not in queries.values()


# The recount, on a two-version synthetic history with one admission, one grooming and one aborted admission.

def git(cwd: Path, *arguments: str) -> str:
    return subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                           '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=/dev/null', *arguments],
                          cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def stored_fact(id: str, citations: list[str], level: str = 'game', **extra) -> dict:
    return dict(schema='curator-fact/4', record='fact', id=id, type='control', subject='S', text=f'{id} text',
                known='observed', scope=dict(game='cdda', level=level), citations=citations, **extra)


def stored_article(id: str, body: list[tuple[str, list[str]]], **extra) -> dict:
    return dict(schema='curator-fact/4', record='article', id=id, title=id, lead='Lead.',
                body=[dict(text=t, facts=f) for t, f in body], links=[], **extra)


def write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value if isinstance(value, str) else json.dumps(value))


def jsonl(rows: list[dict]) -> str:
    return ''.join(json.dumps(r) + '\n' for r in rows)


def session(state: Path, name: str, kind: str, base: str, window: str, sealed: bool, log: list[dict],
            submissions: dict[str, list[dict]]) -> None:
    write(state / 'sessions' / name / 'manifest.json', dict(
        inputs=dict(session_kind=kind, window=dict(session=window)),
        lifecycle=dict(state='sealed' if sealed else 'aborted', started_wall=len(name)),
        pinned=dict(knowledge_version=base, host=dict(max_requests=120))))
    write(state / 'sessions' / name / 'host-output.log', jsonl(log))
    for submission, changes in submissions.items():
        write(state / 'sessions' / name / 'submissions' / submission / 'submission.json',
              dict(schema='curator-submission/1', base_version=base, changes=changes))


@pytest.fixture
def history(tmp_path) -> Path:
    evidence = tmp_path / 'evidence'
    final = evidence / recount.FINAL / 'knowledge'
    repo, state = final / 'cdda', final / 'cdda.state'
    repo.mkdir(parents=True)
    git(repo, 'init', '-q', '-b', 'main')
    f1, f2 = stored_fact('f1', ['c1', 'c2']), stored_fact('f2', ['c3'], level='world')
    a1 = stored_article('a1', [('x', ['f1']), ('y', ['f2'])])
    f1b, a2 = stored_fact('f1b', ['c1']), stored_article('a2', [('x2', ['f1b'])])
    for version, records, types in (('v0', [], []), ('v1', [f1, f2, a1], [{'name': 'control'}]),
                                    ('v2', [dict(f1, superseded_by='f1b'), f2, dict(a1, superseded_by='a2'), f1b, a2],
                                     [{'name': 'control'}])):
        write(repo / 'facts.jsonl', jsonl(records))
        write(repo / 'ontology' / 'types.json', types)
        git(repo, 'add', '-A')
        git(repo, 'commit', '-q', '--allow-empty', '-m', version)
        git(repo, 'tag', version)
    write(state / 'gate.jsonl', jsonl([
        dict(operation='submission', session='s1', submission='one', status='published', version='v1',
             diagnostics=[], restored_from=None),
        dict(operation='submission', session='groom-seven-day-896-b-a01-x-1', submission='two', status='published',
             version='v2', diagnostics=[], restored_from=None)]))
    ok = lambda prompt, completion: dict(type='request-end', status=200, prompt_tokens=prompt,  # noqa: E731
                                          completion_tokens=completion)
    session(state, 's1', 'admission', 'v0', 'seven-day-896-b-a01-x', True,
            [ok(1000, 10), dict(type='host-end', reason='finished')],
            {'one': [dict(op='add_fact', fact=f1), dict(op='add_fact', fact=f2), dict(op='add_article', article=a1)]})
    session(state, 'groom-seven-day-896-b-a01-x-1', 'grooming', 'v1', 'seven-day-896-b-a01-x', True,
            [ok(2000, 20), *(dict(type='tool-call', name='read_file', bytes=n) for n in (5, 300, 200, 100)),
             dict(type='host-end', reason='finished')],
            {'two': [dict(op='supersede_fact', ids=['f1'], fact=f1b), dict(op='revise_article', id='a1', article=a2)]})
    session(state, 's2-lost', 'admission', 'v2', 'seven-day-896-b-a02-y', False,
            [dict(type='request-end', status=429, prompt_tokens=None, completion_tokens=None),
             dict(type='host-end', reason='provider-error')],
            {'lost': [dict(op='add_fact', fact=stored_fact('f9', ['c9']))]})
    for n, ends in ((1, [dict(event='end', session_id='s1', outcome='accepted')]),
                    (2, [dict(event='end', session_id='s2-lost', outcome='aborted', stop='spend-reservation-refused')])):
        write(evidence / f'{recount.LINEAGE}-admission-{n:02d}' / 'run' / 'curator-runner' / 'examined.jsonl', jsonl(ends))
    write(evidence / f'{recount.LINEAGE}-admission-02' / 'run' / 'curator-runner' / 'status.json', dict(
        state='stopped', stop_reason='spend-reservation-refused', backlog=7))
    write(evidence / f'{recount.LINEAGE}-admission-01' / 'grooming' / 'grooming-summary.json', dict(
        status='completed', reason=None, published_before='v1', published_after='v2', cost_usd='0.10',
        cap_usd='2.50', proxy=dict(max_reserved_usd='1.00', refusals=0, refusal_reasons=[])))
    return evidence


def snapshot(root: Path) -> dict[str, str]:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}


def test_the_recount_reads_tags_gates_and_sessions_and_writes_nothing(history):
    before = snapshot(history)
    result = recount.recount(history)
    assert snapshot(history) == before
    assert result['versions'] == dict(tags=3, first='v0', last='v2', published=2)
    assert result['gate']['statuses'] == {'published': 2}
    assert result['operations'] == {'add_article': 1, 'add_fact': 2, 'revise_article': 1, 'supersede_fact': 1}
    assert result['facts']['current'] == 2 and result['facts']['scope'] == {'world': 1, 'game': 1}
    assert result['restatements'] == dict(count=1, replaced=1, merges=0, by_replaced={1: 1}, reused_all=0,
                                          omitted_some=1, omitted_citations=1)
    assert result['articles']['revisions'] == 1
    assert result['articles']['dropped_facts'] == {'cited_elsewhere': 0, 'orphaned': 1, 'superseded': 1}
    assert result['articles']['dropped_total'] == 2
    assert [(d['fact'], d['to'], d['superseded_later_in']) for d in result['articles']['unaccounted_drops']] == [
        ('f2', 'a2', None)]
    assert result['lost_submissions'] == 1
    assert [(x['id'], x['failed_status'], x['stop']) for x in result['aborted']] == [
        ('s2-lost', 429, 'spend-reservation-refused')]
    assert result['admission_tokens'] == dict(prompt=1000, completion=10, ratio=100.0)
    assert (result['per_admission'][2]['runner_backlog'], result['per_admission'][2]['runner_stop']) == (
        7, 'spend-reservation-refused')
    assert result['per_admission'][1]['runner_backlog'] is None
    base = len(jsonl([stored_fact('f1', ['c1', 'c2']), stored_fact('f2', ['c3'], level='world'),
                      stored_article('a1', [('x', ['f1']), ('y', ['f2'])])]).encode())
    assert [(g['admission'], g['status'], g['published'], g['read_file_bytes'], g['largest_three_read_bytes'],
             g['facts_jsonl_bytes'], g['largest_three_over_facts_jsonl']) for g in result['grooming']] == [
        (1, 'completed', 1, 605, 600, base, 600 - base)]
    text = recount.markdown(result)
    assert '| Published versions | `2` |' in text and '| `a02` | `1` | `1` | no | `stopped` / ' in text


def test_original_folding_misses_each_of_the_five_pairs():
    pairs = bench.folding_pairs()
    assert [tuple(row['words']) for row in pairs] == [
        ('zombie', 'zombies'), ('speed', 'speeds'), ('focus', 'focused'), ('spring', 'springs'), ('bleed', 'bleeding')]
    assert all(not row['original_conflates'] and row['porter2_conflates'] is None for row in pairs)


def test_optional_english_porter2_conflates_the_five_pairs():
    snowball = pytest.importorskip('snowballstemmer')
    english = snowball.stemmer('english')
    results = bench.folding_pairs(lambda word: english.stemWord(word.casefold()))
    assert all(row['porter2_conflates'] for row in results)


def test_porter2_arm_rebuilds_the_index_and_restores_the_original_fold(monkeypatch):
    value = delivered([article('guide', 'Zombie', 'A warning.', [('A claim.', ['detail'])])],
                      [fact('detail', 'Warning', 'A detail.')])
    query = bench.Query('v91', 'query-label', 'group', 'zombies', ('guide',))
    original = bench.retrieval(bench.Corpus('v91', value), [query], 1)
    monkeypatch.setattr(bench, 'QUERIES', (query,))
    monkeypatch.setattr(bench.Corpus, 'load', lambda name, path: bench.Corpus(name, value))
    saved = bench.production._fold
    gate = bench.compare_porter2(Path('.'), {'v91': original}, 1,
                                 lambda word: 'zombi' if word in ('zombie', 'zombies') else saved(word))
    assert original['rows'][0]['ranks']['bm25_1hop'] is None
    assert original['rows'][0]['ranks'][bench.PORTER2] == 1
    assert all(gate['v91'].values()) and bench.production._fold is saved


def test_compact_hits_use_exact_envelopes_canonical_bytes_and_sorted_distinct_citations():
    from harness.jsonio import canonical

    unicode_text = 'é' * 245
    articles = [article(rid, rid, 'A short lead.', [('An indirect citation.', ['match'])])
                for rid in ('z-article', 'a-article', 'm-article', 'b-article')]
    value = delivered(articles, [fact('match', 'Water', unicode_text, 'control')])
    corpus = bench.Corpus('v91', value)
    query = bench.Query('v91', 'query-label', 'group', 'water', ('a-article',))
    full, compact = bench.query_envelopes(corpus, query.text)
    assert full == dict(schema='player-knowledge/2', version='v1', grants_authority=False, identity='water',
                        resolution='query', resolved_from=None,
                        records=[value['facts'][0], *articles])
    assert compact['schema'] == 'player-knowledge/5' and 'records' not in compact
    assert compact['hits'][0] == dict(id='match', kind='fact', subject='Water', statement_kind='observation',
                                     scope={'game': 'cdda'}, snippet='é' * 239 + '…',
                                     cited_by_articles=['a-article', 'b-article', 'm-article'], via='match')
    assert compact['hits'][1] == dict(id='z-article', kind='article', revision='z-article@v1', title='z-article',
                                     snippet='A short lead.', tags=[], via='hop')
    measured = bench.compact_serialization(corpus, [query], 2)
    for name, envelope in (('full', full), ('compact', compact)):
        assert measured[name]['total_bytes'] == len(canonical(envelope).encode('utf-8'))
        assert measured[name]['total_bytes'] > len(canonical(envelope))
        assert measured[name]['samples'] == 2


def test_998_probe_definitions_and_snippet_matching():
    start, fire, rv, crafting = bench.PROBES_998
    assert [(p.label, p.group, p.as_of_status) for p in bench.PROBES_998] == [
        ('start-time', 'live_998_a04', 'current'),
        ('fire-ring', 'live_998_a03', 'mixed-stale'),
        ('rv-door', 'diagnostic_998', 'partial-stale'),
        ('crafting-filter', 'diagnostic_998', 'current'),
    ]
    assert start.latest_facts == ('wilderness-default-calendar',)
    assert len(fire.gold_facts) == 10
    assert all(set(p.latest_facts) <= set(p.gold_facts) and p.note for p in bench.PROBES_998)
    assert bench.snippet_matches('It starts at 8:00 AM.', start)
    assert bench.snippet_matches('WEST-SIDE driver DOOR', rv)
    assert not bench.snippet_matches('West-side window', rv)
    assert bench.snippet_matches('Use Backspace', crafting)
    assert not bench.snippet_matches('Open the filter', crafting)


def test_998_probes_use_production_snippets_and_full_rank_without_mutation():
    from dataclasses import replace

    from test_player_knowledge_query import article as player_article, document, fact as player_fact

    start = bench.PROBES_998[0]
    article_id = start.gold_articles[0]
    latest_id = start.latest_facts[0]
    value = document(
        [player_article(article_id, 'Clock', 'Character creation', ('A claim', ['clock-detail']))],
        [player_fact('clock-detail', 'Clock starts at 8:00 AM.', 'Clock'),
         *[player_fact(f'clock-{i}', 'Clock', 'Clock') for i in range(10)],
         player_fact(latest_id, 'Clock with several unrelated words prolonging this record')],
    )
    before = json.dumps(value)
    knowledge = bench.production.Knowledge.from_dict(value)
    probe = replace(start, text='clock', gold_facts=('clock-detail', latest_id))
    lead_probe = replace(probe, label='lead', snippet_all=('character creation',))
    report = bench.evaluate_probes_998(knowledge, (probe, lead_probe), 2, label='synthetic')
    detail, lead = report['rows']
    assert report['samples'] == 4
    assert report['hit_at_5'] == 1.0
    assert detail['top5_snippet_pass'] is True
    assert detail['gold_article_snippet_pass'] is False
    assert lead['gold_article_snippet_pass'] is True
    assert detail['latest_fact_rank_at_10'] is None
    assert detail['latest_fact_full_rank'] == 13
    assert json.dumps(value) == json.dumps(knowledge.value) == before


def test_rank_bounded_1hop_controls_addition_target_degree_and_fuzzy_fallback():
    from test_player_knowledge_query import article as player_article, document, fact as player_fact

    world = dict(scope={'game': 'example', 'world': None}, branch_relation='same')
    # Two seeds match 'lantern'; art-shared receives two incoming hops, while art-hub has higher target degree than art-leaf.
    facts = [
        player_fact('seed-a', 'Lantern fuel check.', 'Lantern', step=1,
                    links=[dict(rel='see_also', target='art-shared'), dict(rel='see_also', target='art-leaf')]),
        player_fact('seed-b', 'Lantern spare wick check.', 'Lantern', step=2,
                    links=[dict(rel='see_also', target='art-shared'), dict(rel='see_also', target='art-hub')]),
        player_fact('hub-p1', 'Unrelated.', step=3),
        player_fact('hub-p2', 'Unrelated.', step=4),
        player_fact('hub-p3', 'Unrelated.', step=5),
        player_fact('shadowed-lantern', 'Lantern shadowed.', 'Lantern', step=6, **world,
                    links=[dict(rel='contradicts', target='narrow-lantern')], shadowed_by=['narrow-lantern']),
        player_fact('narrow-lantern', 'Unrelated.', step=7, scope={'game': 'example', 'world': None, 'mode': 'hard'},
                    branch_relation='same'),
    ]
    articles = [
        player_article('art-shared', 'Shared', 'Lead.', ('Claim.', ['seed-a'])),
        player_article('art-leaf', 'Leaf', 'Lead.', ('Claim.', ['seed-a'])),
        player_article('art-hub', 'Hub', 'Lead.', ('Claim.', ['seed-b', 'hub-p1', 'hub-p2', 'hub-p3'])),
    ]
    doc = document(articles, facts)
    reader = bench.production.Knowledge.from_dict(doc)

    assert bench.rank_bounded_1hop(reader, 'lantern', mode='max')[:2] == ['seed-a', 'seed-b']
    degree_rank = bench.rank_bounded_1hop(reader, 'lantern', mode='target_degree')
    assert degree_rank.index('art-leaf') < degree_rank.index('art-hub')
    combined_rank = bench.rank_bounded_1hop(reader, 'lantern', mode='combined')
    assert 'shadowed-lantern' not in combined_rank
    assert combined_rank.index('art-leaf') < combined_rank.index('art-hub')
    # Zero-hit queries fall back to char-trigram fuzzy matching.
    assert bench.rank_bounded_1hop(reader, 'lanter', mode='max')[:2] == ['seed-a', 'seed-b']
    with pytest.raises(ValueError, match='unsupported bounded-1hop mode'):
        bench.rank_bounded_1hop(reader, 'lantern', mode='invalid')


def test_fts5_index_supports_porter_weights_facets_and_empty_queries():
    from test_player_knowledge_query import article as player_article, document, fact as player_fact

    world = dict(scope={'game': 'example', 'world': None}, branch_relation='same')
    facts = [
        player_fact('f-jug', 'Empty jug at A-23.', 'A-23 jug', step=1, kind='state', state_key='jug-state',
                    tags=['container'], **world),
        player_fact('f-craft', 'Craft spear from wood.', 'Spear craft', step=2, kind='observation',
                    tags=['craft', 'spear']),
        player_fact('f-fence', 'Perimeter check recorded here.', None, step=3),
        player_fact('f-zombie-shadow', 'Zombies spotted near fence.', 'Zombies', step=4, **world,
                    links=[dict(rel='contradicts', target='f-zombie-narrow')], shadowed_by=['f-zombie-narrow']),
        player_fact('f-zombie-narrow', 'Zombie spotted at fence.', 'Fence', step=5,
                    scope={'game': 'example', 'world': None, 'mode': 'hard'}, branch_relation='same'),
    ]
    articles = [
        player_article('a-zombie', 'Zombies', 'Watch.', ('Perimeter check.', ['f-craft']),
                       tags=['threat']),
    ]
    doc = document(articles, facts)
    with bench.FTS5Index(doc) as idx:
        assert idx.search('') == [] and idx.search('?!') == []
        # Porter stemming conflates 'zombie' and 'Zombies'; shadowed record is excluded.
        z_hits = idx.search('zombie')
        assert z_hits[0] == 'a-zombie' and 'f-zombie-shadow' not in z_hits
        # Query-inferred facets (Arm 4b) and explicit/oracle facets (Arm 4c).
        assert idx.search('A-23 state jug', facets=True)[0] == 'f-jug'
        assert idx.search('craft wood', facets={'gold_ids': ['f-craft']})[0] == 'f-craft'
        assert idx.search('perimeter check', facets=False)[0] == 'f-fence'
        assert idx.search('perimeter check', facets={'kinds': {'article'}})[0] == 'a-zombie'


def test_evaluate_adjudicated_queries_semantic_gate_and_attempt3_cli(tmp_path, capsys):
    from test_player_knowledge_query import article as player_article, document, fact as player_fact

    doc = document(
        [player_article('a1', 'Water', 'Boil water.', ('Boil safely.', ['f1']))],
        [
            player_fact('f1', 'Boil murky water for 10 minutes.', 'Water', step=1),
            player_fact('f-stale', 'Old murky water check.', 'Water', step=2, needs_review=True),
            player_fact('f-can', 'Metal tin can boils water.', 'Can', step=3),
            player_fact('f-a23', 'Sector A-23 locker has tools.', 'A-23', step=4),
        ],
    )
    # 5 available queries + 2 unavailable queries so +3 recovered @10 and +5 pp @3 can be checked cleanly.
    queries = [
        dict(number=1, version='v1', query='water', acceptable_fact_ids=['f1'], acceptable_article_ids=['a1'],
             read_proxies=[{'target': 'f1'}], stale_competitors=[]),
        dict(number=2, version='v1', query='can', acceptable_fact_ids=['f-can'], acceptable_article_ids=[],
             read_proxies=[], stale_competitors=[]),
        dict(number=3, version='v1', query='A-23', acceptable_fact_ids=['f-a23'], acceptable_article_ids=[],
             read_proxies=[], stale_competitors=[]),
        dict(number=4, version='v1', query='boil', acceptable_fact_ids=['f1'], acceptable_article_ids=[],
             read_proxies=[], stale_competitors=[]),
        dict(number=5, version='v1', query='locker', acceptable_fact_ids=['f-a23'], acceptable_article_ids=[],
             read_proxies=[], stale_competitors=[]),
        dict(number=6, version='v1', query='missing one', acceptable_fact_ids=[], acceptable_article_ids=[],
             read_proxies=[], stale_competitors=[]),
        dict(number=7, version='v1', query='missing two', acceptable_fact_ids=[], acceptable_article_ids=[],
             read_proxies=[], stale_competitors=[]),
    ]
    orders_ref = [['f-stale', 'a1', 'f1'], ['f1', 'a1', 'f-a23', 'f-can'], ['f1'], ['f1'], [], [], ['f1']]
    orders_good = [['f1', 'a1'], ['f-can'], ['f-a23'], ['f1'], ['f-a23'], [], []]
    orders_small = [['f1', 'a1'], ['f-can'], ['f-a23'], ['f1'], ['f1'], [], []]
    res = bench.evaluate_adjudicated_queries(
        queries,
        {'ref': orders_ref, 'good': orders_good, 'small': orders_small},
        snapshots={'v1': doc},
        reference='ref',
    )
    ref_o = res['arms']['ref']['overall']
    assert ref_o['fact_hits'] == [1, 2, 3]
    assert ref_o['article_hits'] == [0, 1, 1]
    assert ref_o['stale'] == 1 and ref_o['flagged'] == 1
    assert ref_o['correct_abstentions'] == 1 and ref_o['abstentions'] == 2
    assert ref_o['abstention_precision'] == 0.5
    assert ref_o['unavailable_abstention_rate'] == 0.5
    assert ref_o['read_proxy_mrr'] == round(1 / 3, 6)
    # `good` vs `ref` recovers only 2 @10 (#3, #5) -> gate is False even with +60 pp @3 lift.
    assert res['arms']['good']['vs_reference']['10']['recovered'] == [3, 5]
    assert res['arms']['good']['vs_reference']['gate'] is False
    # Recovering >= 3 @10 (#2, #3, #5) AND >= +5 pp @3 passes the semantic gate.
    orders_ref2 = [['f-stale', 'a1', 'f1'], ['f1'], ['f1'], ['f1'], ['f1'], [], []]
    res2 = bench.evaluate_adjudicated_queries(queries, {'ref': orders_ref2, 'good': orders_good}, reference='ref')
    gate = res2['arms']['good']['vs_reference']
    assert gate['10']['recovered'] == [2, 3, 5] and gate['lift_available_pp'] == 60.0 and gate['gate'] is True
    assert res['arms']['small']['vs_reference']['gate'] is False

    # Exercise CLI mode `--attempt3-adjudications ... --attempt3-snapshots ...`
    import hashlib
    adj_path = tmp_path / 'adjudications.json'
    snap_dir = tmp_path / 'snapshots'
    snap_dir.mkdir()
    snap_bytes = json.dumps(doc).encode('utf-8')
    snap_sha = hashlib.sha256(snap_bytes).hexdigest()
    (snap_dir / 'v1.json').write_bytes(snap_bytes)
    sealed_queries = [dict(q, snapshot='v1.json', sha256=snap_sha) for q in queries]
    adj_path.write_text(json.dumps({'queries': sealed_queries}))
    assert bench.main(['--attempt3-adjudications', str(adj_path), '--attempt3-snapshots', str(snap_dir), '--json']) == 0
    cli_out = json.loads(capsys.readouterr().out)
    assert cli_out['schema'] == 'attempt3-lexical-benchmark/1'
    assert set(cli_out['arms']) == {
        'bm25_1hop', 'bounded_max', 'bounded_target_degree', 'bounded_combined',
        'fts5', 'fts5_facets', 'fts5_oracle',
    }
    assert bench.main(['--attempt3-adjudications', str(adj_path), '--attempt3-snapshots', str(snap_dir), '--markdown']) == 0
    assert 'Attempt 3 lexical retrieval evaluation' in capsys.readouterr().out

    # Missing sha256 must fail closed on sealed adjudications.
    missing_path = tmp_path / 'missing-sha-adjudications.json'
    missing_path.write_text(json.dumps({'queries': [queries[0]]}))
    with pytest.raises(ValueError, match='sha256 required'):
        bench.run_attempt3_lexical(missing_path, snap_dir)

    # Declared sha256 mismatch must fail closed instead of scoring an unverified snapshot.
    bad_queries = [dict(queries[0], snapshot='v1.json', sha256='0' * 64)]
    bad_path = tmp_path / 'bad-adjudications.json'
    bad_path.write_text(json.dumps({'queries': bad_queries}))
    with pytest.raises(ValueError, match='sha256 mismatch'):
        bench.run_attempt3_lexical(bad_path, snap_dir)

    # A second distinct snapshot file claiming a cached version + digest must not bypass SHA verification.
    alt_doc = dict(doc, commit='1' * 40)
    (snap_dir / 'v1-alt.json').write_bytes(json.dumps(alt_doc).encode('utf-8'))
    conflicting_path = tmp_path / 'conflict-path-adjudications.json'
    conflicting_path.write_text(json.dumps({'queries': [
        dict(queries[0], snapshot='v1.json', sha256=snap_sha),
        dict(queries[1], snapshot='v1-alt.json', sha256=snap_sha),
    ]}))
    with pytest.raises(ValueError, match='sha256 mismatch'):
        bench.run_attempt3_lexical(conflicting_path, snap_dir)


def test_python_and_js_knowledge_rank_identical_orders_on_parity_fixture():
    import shutil
    from test_player_knowledge_query import article as player_article, document, fact as player_fact

    node = shutil.which('node')
    assert node is not None
    facts = []
    articles = []
    for n in range(1, 12):
        sid, aid = f'seed-{n}', f'art-{n}'
        pad = ' '.join(f'pad{i}' for i in range(n * 2))
        facts.append(player_fact(sid, f'Lantern {pad}.', 'Lantern' if n == 1 else 'Item', step=n,
                                 links=[dict(rel='see_also', target=aid)]))
        articles.append(player_article(aid, f'Target {n}', 'Lead.', ('Claim.', [sid])))
    facts.extend([
        player_fact('f-a23', 'Sector A-23 locker.', 'A-23', step=20, tags=['a-23']),
        player_fact('f-can', 'Metal tin can.', 'Metal can', step=21, tags=['container']),
        player_fact('f-stop', 'For after or is no.', 'After or', step=22),
        player_fact('f-eclair', 'Sweet éclair pastry.', 'Éclair', step=23),
        player_fact('f-greek1', 'Greek ᾈ entry.', 'ᾈ', step=24),
        player_fact('f-greek2', 'Greek ἀι entry.', 'ἀι', step=25),
        player_fact('f-tie1', 'Identical tie payload.', 'Tie', step=26),
        player_fact('f-tie2', 'Identical tie payload.', 'Tie', step=27),
        player_fact('f-dot-i', 'i', 'Single i', step=28),
        player_fact('f-cafe', 'cafe', 'Plain cafe', step=29),
        player_fact('f-comb-ab', 'a\u0301b', 'Combining split', step=30),
        player_fact('f-alpha', 'α', 'Greek alpha', step=31),
        player_fact('f-shadow', 'Old A-23 can.', 'A-23 can', step=32, scope={'game': 'example'},
                    links=[dict(rel='contradicts', target='f-narrow')], shadowed_by=['f-narrow']),
        player_fact('f-narrow', 'Mode A-23 can.', 'A-23 can', step=33,
                    scope={'game': 'example', 'mode': 'hard'}),
    ])
    doc = document(articles, facts)
    reader = bench.production.Knowledge.from_dict(doc)
    queries = [
        'A-23', 'can', 'for after or is no', 'lantern', 'ÉCLAIR', 'A-23 can',
        'ἀι', 'tie payload', 'İ', 'cafe\u0301', 'a', 'ᾶ',
        'lanter', 'zzzz-no-match-anywhere', '',
    ]
    py_orders = {q: [[hit['id'], hit['via']] for hit in reader.query(q)['hits']] for q in queries}

    # Exact three-record BM25 float-precision counterexample (shared IEEE-754 ln prevents Math.log/math.log drift).
    oak_doc = document([], [
        player_fact('short', 'oak oak', None, step=1),
        player_fact('long', 'oak oak oak oak oak red red', None, step=2),
        player_fact('other', 'red red red', None, step=3),
    ])
    oak_py = [[hit['id'], hit['via']] for hit in bench.production.Knowledge.from_dict(oak_doc).query('oak')['hits']]

    script = (
        "import { pathToFileURL } from 'node:url';"
        "const mod = await import(pathToFileURL('tools/player_host/knowledge.mjs').href);"
        "const { doc, queries, oakDoc } = JSON.parse(await new Promise(r => {"
        "  let s=''; process.stdin.on('data', d => s += d); process.stdin.on('end', () => r(s));"
        "}));"
        "console.log(JSON.stringify({"
        "  orders: Object.fromEntries(queries.map(q => [q, mod.queryKnowledge(doc, q).hits.map(h => [h.id, h.via])])),"
        "  oak: mod.queryKnowledge(oakDoc, 'oak').hits.map(h => [h.id, h.via]),"
        "}));"
    )
    js_out = json.loads(subprocess.run(
        [node, '--input-type=module', '-e', script],
        cwd=Path(__file__).resolve().parents[1],
        input=json.dumps({'doc': doc, 'queries': queries, 'oakDoc': oak_doc}),
        text=True, capture_output=True, check=True,
    ).stdout)
    for query in queries:
        assert js_out['orders'][query] == py_orders[query], query
        assert not any(hit[0] == 'f-shadow' for hit in js_out['orders'][query])
    assert js_out['oak'] == oak_py and len(oak_py) == 2


def test_rrf_fuse_weights_dedup_tie_break_article_preservation_and_validation():
    # Duplicate IDs inside a channel keep only their first rank; ties break by first appearance across channels.
    fused, margin = bench.rrf_fuse([(['a', 'a', 'b'], 1.0), (['b', 'c'], 1.0)], k=10, limit=10)
    # a: 1/11; b: 1/13 + 1/11; c: 1/12
    assert fused == ['b', 'a', 'c']
    b_score = 1 / 13 + 1 / 11
    a_score = 1 / 11
    assert margin == pytest.approx((b_score - a_score) / b_score)

    tied, tie_margin = bench.rrf_fuse([(['x', 'y'], 1.0), (['z', 'w'], 1.0)], k=10, limit=10)
    assert tied == ['x', 'z', 'y', 'w']
    assert tie_margin == 0.0

    # Pre-protection margin is retained even when slot-preserving article retention reorders the top 3.
    bm25_order = ['f1', 'art-1', 'art-2', 'art-late']
    fts_order = ['f2', 'f1', 'f3']
    sem_order = ['f3', 'f2', 'f1']
    unprotected, unprotected_margin = bench.rrf_fuse(
        [(bm25_order, 0.25), (fts_order, 1.0), (sem_order, 1.0)],
        k=10, limit=3,
    )
    assert unprotected == ['f1', 'f2', 'f3']
    preserved, preserved_margin = bench.rrf_fuse(
        [(bm25_order, 0.25), (fts_order, 1.0), (sem_order, 1.0)],
        k=10, limit=3,
        preserve_articles={'art-1', 'art-2', 'art-late'},
        preserve_from=bm25_order,
        preserve_slots=3,
    )
    assert preserved == ['f1', 'art-1', 'art-2']
    assert 'art-late' not in preserved
    assert preserved_margin == pytest.approx(unprotected_margin)

    assert bench.rrf_fuse([(['only'], 1.0)], k=10) == (['only'], 1.0)
    assert bench.rrf_fuse([], k=10) == ([], 0.0)
    assert bench.rrf_fuse([(['a', 'b'], 0.0)], k=10) == (['a', 'b'], 0.0)

    for bad_kwargs in (
        dict(channels=[(['a'], 1.0)], k=0),
        dict(channels=[(['a'], 1.0)], k=True),
        dict(channels=[(['a'], -0.1)], k=10),
        dict(channels=[(['a'], float('nan'))], k=10),
        dict(channels=[(['a'], 1.0)], limit=-1),
        dict(channels=[(['a'], 1.0)], preserve_slots=-1),
        # Absent baseline article must fail closed instead of being injected into an invalid slot.
        dict(channels=[(['f1'], 1.0)], limit=2, preserve_articles={'art-absent'},
             preserve_from=['f1', 'art-absent'], preserve_slots=3),
        # Slot 2 cannot be honored when the fusion union only has one distinct item.
        dict(channels=[(['art-3'], 1.0)], limit=10, preserve_articles={'art-3'},
             preserve_from=['x', 'y', 'art-3'], preserve_slots=3),
    ):
        with pytest.raises(ValueError):
            bench.rrf_fuse(**bad_kwargs)

    # Protected slot indices respect `limit`: rank-3 article is not promoted into rank 2 when limit=2.
    lim_order, _ = bench.rrf_fuse(
        [(['f1', 'f2', 'art-3'], 1.0)],
        k=10, limit=2,
        preserve_articles={'art-3'},
        preserve_from=['f1', 'f2', 'art-3'],
        preserve_slots=3,
    )
    assert lim_order == ['f1', 'f2']


def test_bm25_margin_route_computes_gap_and_escalation():
    from test_player_knowledge_query import document, fact as player_fact

    world = dict(scope={'game': 'example', 'world': None}, branch_relation='same')
    doc = document([], [
        player_fact('f-unique', 'Beacon check.', 'Beacon', step=1),
        player_fact('f-lantern-a', 'Lantern wick.', 'Lantern', step=2),
        player_fact('f-lantern-b', 'Lantern brass reservoir spare mantle notes.', 'Lantern', step=3),
        player_fact('f-shadow', 'Lantern shadowed entry.', 'Lantern', step=4, **world,
                    links=[dict(rel='contradicts', target='f-narrow')], shadowed_by=['f-narrow']),
        player_fact('f-narrow', 'Unrelated hard mode.', step=5,
                    scope={'game': 'example', 'world': None, 'mode': 'hard'}, branch_relation='same'),
    ])
    reader = bench.production.Knowledge.from_dict(doc)

    hits_single, margin_single, esc_single = bench.bm25_margin_route(reader, 'beacon', threshold=0.7)
    assert hits_single == ['f-unique'] and margin_single == 1.0 and esc_single is False

    hits_pair, margin_pair, esc_high = bench.bm25_margin_route(reader, 'lantern', threshold=0.9)
    assert hits_pair == ['f-lantern-a', 'f-lantern-b']
    assert 'f-shadow' not in hits_pair
    assert 0.0 < margin_pair < 0.9 and esc_high is True
    _, _, esc_exact = bench.bm25_margin_route(reader, 'lantern', threshold=margin_pair)
    assert esc_exact is False

    # Zero positive BM25+1hop scores fall back to fuzzy hits with margin 0.0 and force escalation, even at threshold 0.0.
    hits_fuzzy, margin_fuzzy, esc_fuzzy = bench.bm25_margin_route(reader, 'beaco', threshold=0.1)
    assert hits_fuzzy == ['f-unique'] and margin_fuzzy == 0.0 and esc_fuzzy is True
    hits_fuzzy0, margin_fuzzy0, esc_fuzzy0 = bench.bm25_margin_route(reader, 'beaco', threshold=0.0)
    assert hits_fuzzy0 == ['f-unique'] and margin_fuzzy0 == 0.0 and esc_fuzzy0 is True

    hits_none, margin_none, esc_none = bench.bm25_margin_route(reader, 'zzzz-unmatched', threshold=0.0)
    assert hits_none == [] and margin_none == 0.0 and esc_none is True

    with pytest.raises(ValueError):
        bench.bm25_margin_route(reader, 'beacon', threshold=float('nan'))
    with pytest.raises(ValueError):
        bench.bm25_margin_route(reader, 'beacon', threshold=0.5, limit=-1)


def test_evaluate_abstention_curve_grid_and_best_zero_loss():
    rows = [
        # Unavailable, lexical zero -> caught by use_zero=True or tight cos/margin
        dict(available=False, fact_rank=None, article_rank=None, read_rank=None,
             max_sim=0.35, rrf_margin=0.02, lexical_zero=True),
        # Unavailable, non-zero lexical -> caught by (cos_t>=0.40, margin_t>=0.05)
        dict(available=False, fact_rank=None, article_rank=None, read_rank=None,
             max_sim=0.40, rrf_margin=0.05, lexical_zero=False),
        # Available, only article_rank<=3 & read_rank<=10 (not fact) -> tie-breaker penalty if abstained
        dict(available=True, fact_rank=None, article_rank=2, read_rank=2,
             max_sim=0.45, rrf_margin=0.08, lexical_zero=False),
        # Available with fact_rank<=3 -> disqualifies any threshold reaching max_sim>=0.60, rrf_margin>=0.10
        dict(available=True, fact_rank=1, article_rank=None, read_rank=None,
             max_sim=0.60, rrf_margin=0.10, lexical_zero=False),
    ]
    curve = bench.evaluate_abstention_curve(
        rows,
        sim_thresholds=(0.30, 0.40, 0.45, 0.60),
        margin_thresholds=(0.02, 0.05, 0.10),
        zero_lexical_options=(False, True),
        min_precision=0.85,
    )
    assert (curve['n'], curve['available'], curve['unavailable']) == (4, 2, 2)
    assert len(curve['grid']) == 4 * 3 * 2
    zero_pt = next(p for p in curve['grid'] if p['cos_t'] == 0.30 and p['margin_t'] == 0.02 and p['use_zero'] is False)
    assert zero_pt['abstentions'] == 0 and zero_pt['abstention_precision'] is None
    best = curve['best_zero_loss']
    assert best is not None
    assert (best['cos_t'], best['margin_t'], best['use_zero']) == (0.40, 0.05, True)
    assert best['correct_abstentions'] == 2 and best['abstentions'] == 2
    assert best['abstention_precision'] == 1.0 and best['unavailable_abstention_rate'] == 1.0
    assert (best['lost_fact_at_3'], best['lost_fact_at_10'], best['lost_article_at_3'], best['lost_read_at_10']) == (0, 0, 0, 0)

    # Tie-breakers prefer fewer article/read losses, then use_zero=True, then tighter (-cos_t, -margin_t).
    tie_rows = [
        dict(available=False, fact_rank=None, article_rank=None, read_rank=None,
             max_sim=0.30, rrf_margin=0.05, lexical_zero=True),
        dict(available=True, fact_rank=None, article_rank=1, read_rank=1,
             max_sim=0.40, rrf_margin=0.05, lexical_zero=False),
    ]
    tie_curve = bench.evaluate_abstention_curve(
        tie_rows,
        sim_thresholds=(0.30, 0.35),
        margin_thresholds=(0.05, 0.10),
        zero_lexical_options=(False, True),
        min_precision=0.85,
    )
    assert (tie_curve['best_zero_loss']['cos_t'], tie_curve['best_zero_loss']['margin_t'], tie_curve['best_zero_loss']['use_zero']) == (0.30, 0.05, True)

    # Impossible min_precision / zero-loss constraint returns None.
    infeasible = bench.evaluate_abstention_curve(
        [dict(available=True, fact_rank=1, article_rank=None, read_rank=None,
              max_sim=0.20, rrf_margin=0.01, lexical_zero=True)],
        sim_thresholds=(0.20,),
        margin_thresholds=(0.01,),
        zero_lexical_options=(True,),
        min_precision=0.85,
    )
    assert infeasible['best_zero_loss'] is None

    # Malformed ranks (NaN, 0, negative, float, bool), non-finite scores, and non-bool flags must fail closed.
    base_row = dict(available=True, fact_rank=1, article_rank=None, read_rank=None,
                    max_sim=0.20, rrf_margin=0.01, lexical_zero=False)
    for field, bad_value in (
        ('fact_rank', float('nan')),
        ('fact_rank', 0),
        ('fact_rank', -1),
        ('fact_rank', True),
        ('fact_rank', 1.5),
        ('article_rank', 0),
        ('read_rank', float('nan')),
        ('max_sim', float('nan')),
        ('rrf_margin', float('inf')),
        ('available', 1),
        ('lexical_zero', 'no'),
    ):
        with pytest.raises(ValueError):
            bench.evaluate_abstention_curve(
                [dict(base_row, **{field: bad_value})],
                sim_thresholds=(0.5,),
                margin_thresholds=(0.1,),
            )

    # Missing required rank keys (e.g., passing `fact` instead of `fact_rank`) must fail closed.
    for req_key in ('fact_rank', 'article_rank', 'read_rank', 'available', 'lexical_zero', 'max_sim', 'rrf_margin'):
        incomplete = {k: v for k, v in base_row.items() if k != req_key}
        if req_key == 'fact_rank':
            incomplete['fact'] = 1
        with pytest.raises(ValueError, match=f'missing required key {req_key!r}'):
            bench.evaluate_abstention_curve(
                [incomplete],
                sim_thresholds=(0.5,),
                margin_thresholds=(0.1,),
            )


def test_evaluate_adjudicated_arm_avoids_version_collisions_across_lineages():
    from test_player_knowledge_query import document, fact as player_fact

    doc_a = document([], [
        player_fact('f-shared', 'Boil water.', 'Water', step=1),
        player_fact('f-flag-a', 'Flagged in lineage A.', 'Water', step=2, needs_review=True),
        player_fact('f-flag-b', 'Clean in lineage A.', 'Water', step=3),
    ])
    doc_b = document([], [
        player_fact('f-shared', 'Boil water.', 'Water', step=1),
        player_fact('f-flag-a', 'Clean in lineage B.', 'Water', step=2),
        player_fact('f-flag-b', 'Flagged in lineage B.', 'Water', step=3, needs_review=True),
    ])
    assert doc_a['version'] == doc_b['version'] == 'v1'

    queries = [
        dict(number=1, lineage='lin-a', version='v1', snapshot='lin-a/v1.json', sha256='a' * 64,
             query='water', acceptable_fact_ids=['f-shared'], acceptable_article_ids=[], read_proxies=[], stale_competitors=[]),
        dict(number=2, lineage='lin-b', version='v1', snapshot='lin-b/v1.json', sha256='b' * 64,
             query='water', acceptable_fact_ids=['f-shared'], acceptable_article_ids=[], read_proxies=[], stale_competitors=[]),
    ]
    # Lineage A sees f-flag-b first (clean in A!), Lineage B sees f-flag-b first (flagged in B!).
    orders = [['f-flag-b', 'f-shared'], ['f-flag-b', 'f-shared']]

    by_path_ver = bench.evaluate_adjudicated_arm(
        queries, orders, snapshots={('lin-a/v1.json', 'v1'): doc_a, ('lin-b/v1.json', 'v1'): doc_b},
    )
    assert [(r['flagged'], r['exposed']) for r in by_path_ver['queries']] == [(False, False), (True, True)]

    by_sha = bench.evaluate_adjudicated_arm(queries, orders, snapshots={'a' * 64: doc_a, 'b' * 64: doc_b})
    assert [(r['flagged'], r['exposed']) for r in by_sha['queries']] == [(False, False), (True, True)]

    # Version-only snapshot map must NOT borrow flags across lineages when queries carry explicit path/sha256.
    with pytest.raises(ValueError, match='unresolved snapshot identity'):
        bench.evaluate_adjudicated_arm(queries, orders, snapshots={'v1': doc_a})

    # Conflicting path/version and sha256 entries must fail closed instead of silently overriding digest.
    with pytest.raises(ValueError, match='conflicting snapshot mappings'):
        bench.evaluate_adjudicated_arm(
            queries,
            orders,
            snapshots={('lin-a/v1.json', 'v1'): doc_b, 'a' * 64: doc_a, 'b' * 64: doc_b},
        )

    # Missing digest mapping must fail closed instead of borrowing flags via a weaker (path, version) mapping.
    shared_path_queries = [
        dict(number=1, lineage='lin-a', version='v1', snapshot='v1.json', sha256='a' * 64,
             query='water', acceptable_fact_ids=['f-shared'], acceptable_article_ids=[], read_proxies=[], stale_competitors=[]),
        dict(number=2, lineage='lin-b', version='v1', snapshot='v1.json', sha256='b' * 64,
             query='water', acceptable_fact_ids=['f-shared'], acceptable_article_ids=[], read_proxies=[], stale_competitors=[]),
    ]
    with pytest.raises(ValueError, match='missing digest snapshot mapping'):
        bench.evaluate_adjudicated_arm(
            shared_path_queries,
            orders,
            snapshots={'a' * 64: doc_a, ('v1.json', 'v1'): doc_a},
        )

    # Path-only mapping must reject a snapshot document whose version disagrees with query['version'].
    v2_query = [dict(queries[0], version='v2', sha256=None)]
    with pytest.raises(ValueError, match='snapshot version mismatch'):
        bench.evaluate_adjudicated_arm(v2_query, [orders[0]], snapshots={'lin-a/v1.json': doc_a})

    # Conflicting sha256 and snapshot_sha256 aliases on the same query must fail closed.
    alias_conflict = [dict(queries[0], snapshot_sha256='c' * 64)]
    with pytest.raises(ValueError, match='conflicting sha256'):
        bench.evaluate_adjudicated_arm(alias_conflict, [orders[0]], snapshots={'a' * 64: doc_a})


def test_semantic_gate_is_order_invariant_across_duplicate_numbers_and_rejects_mismatches():
    # Five distinct lineages each using number=1; one genuine recovery and zero losses must NEVER false-pass when reordered.
    multi_queries = [
        dict(number=1, lineage=f'lin-{i}', query=f'q{i}',
             acceptable_fact_ids=[f'f{i}'], acceptable_article_ids=[], read_proxies=[], stale_competitors=[])
        for i in range(5)
    ]
    ref_orders = [[], ['f1'], ['f2'], [], []]
    cand_orders = [['f0'], ['f1'], ['f2'], [], []]
    ref_arm = bench.evaluate_adjudicated_arm(multi_queries, ref_orders)
    cand_arm = bench.evaluate_adjudicated_arm(multi_queries, cand_orders)
    aligned = bench.semantic_gate(cand_arm, ref_arm)
    assert aligned['10'] == dict(recovered=['lin-0:1'], lost=[], net=1)
    assert aligned['gate'] is False

    # Reordering candidate rows (e.g., rotating) must yield the exact same gate and lineage-qualified identities.
    reordered_cand = dict(cand_arm, queries=list(reversed(cand_arm['queries'])))
    rotated = bench.semantic_gate(reordered_cand, ref_arm)
    assert rotated == aligned

    # Explicit query_id is lineage-qualified so two different lineages reusing q1..q3 are rejected as mismatched sets.
    lin_a_q = [dict(query_id=f'q{i}', lineage='lin-a', query=f'a{i}', acceptable_fact_ids=[f'f{i}'],
                    acceptable_article_ids=[], read_proxies=[], stale_competitors=[]) for i in range(3)]
    lin_b_q = [dict(query_id=f'q{i}', lineage='lin-b', query=f'b{i}', acceptable_fact_ids=[f'f{i}'],
                    acceptable_article_ids=[], read_proxies=[], stale_competitors=[]) for i in range(3)]
    with pytest.raises(ValueError, match='mismatched query sets'):
        bench.semantic_gate(
            bench.evaluate_adjudicated_arm(lin_b_q, [['f0'], ['f1'], ['f2']]),
            bench.evaluate_adjudicated_arm(lin_a_q, [[], [], []]),
        )

    # Unnumbered calls with distinct tool_call_id reordered BEFORE scoring stay aligned and never false-pass.
    unnumbered = [
        dict(lineage='lin-x', tool_call_id=f'tc-{i}', query=f'q{i}',
             acceptable_fact_ids=[f'f{i}'], acceptable_article_ids=[], read_proxies=[], stale_competitors=[])
        for i in range(5)
    ]
    perm = [0, 3, 4, 1, 2]
    ref_unnum = bench.evaluate_adjudicated_arm(unnumbered, [[], ['f1'], ['f2'], [], []])
    cand_unnum_aligned = bench.evaluate_adjudicated_arm(unnumbered, [['f0'], ['f1'], ['f2'], [], []])
    cand_unnum_perm = bench.evaluate_adjudicated_arm(
        [unnumbered[i] for i in perm],
        [['f0'], [], [], ['f1'], ['f2']],
    )
    gate_aligned = bench.semantic_gate(cand_unnum_aligned, ref_unnum)
    gate_perm = bench.semantic_gate(cand_unnum_perm, ref_unnum)
    assert gate_aligned['gate'] is False and gate_aligned['10'] == dict(recovered=['lin-x:tc-0'], lost=[], net=1)
    assert gate_perm == gate_aligned

    # Mismatched query sets and duplicate identities must raise ValueError.
    with pytest.raises(ValueError, match='mismatched query sets'):
        bench.semantic_gate(dict(cand_arm, queries=cand_arm['queries'][:-1]), ref_arm)
    with pytest.raises(ValueError, match='duplicate query identity'):
        bench.semantic_gate(dict(cand_arm, queries=[cand_arm['queries'][0], cand_arm['queries'][0]]), ref_arm)


def test_open_snapshot_reader_preserves_original_historical_schemas():
    from test_player_knowledge_query import document, fact as player_fact

    doc_v2 = delivered(
        [article('a-clay', 'Clay', 'Dig clay.', [('Use digging stick.', ['f-clay'])])],
        [fact('f-clay', 'Clay', 'Digging stick extracts clay.', 'procedure')],
    )
    doc_v3 = document([], [player_fact('f-clock', 'Starts at 8:00 AM.', 'Clock', step=1)])
    doc_v3['schema'] = 'delivered-knowledge/3'
    del doc_v3['frame_clocks']
    doc_v3['facts'][0]['seen'] = dict(doc_v3['facts'][0]['seen'], actor='001', order=[1, '001', 1])
    del doc_v3['facts'][0]['statement_kind']
    doc_v3['facts'][0].update(claim_kind='interface', evidence_basis='observed', condition_unverified=True)

    doc_v4 = document([], [player_fact('f-water', 'Boil water.', 'Water', step=1)])
    doc_v4['schema'] = 'delivered-knowledge/4'
    del doc_v4['archive']

    for expected_schema, raw_doc in (
        ('delivered-knowledge/2', doc_v2),
        ('delivered-knowledge/3', doc_v3),
        ('delivered-knowledge/4', doc_v4),
    ):
        before = json.dumps(raw_doc)
        reader, snap_doc = bench._open_snapshot_reader(raw_doc, expected_schema)
        assert snap_doc['schema'] == expected_schema
        assert reader.value['schema'] == expected_schema
        assert json.dumps(raw_doc) == before


def test_run_multilin_lexical_schemas_grouping_security_and_cli(tmp_path, capsys):
    from test_player_knowledge_query import article as player_article, document, fact as player_fact

    root = tmp_path / 'snapshots'
    root.mkdir()

    # Lineage 1: current delivered-knowledge/7 (v1)
    doc_v7 = document(
        [player_article('a-water', 'Water purification', 'Boil water.', ('Boil safely.', ['f-boil']))],
        [
            player_fact('f-boil', 'Boil murky water for 10 minutes.', 'Water', step=1),
            player_fact('f-old-water', 'Stale murky water guess.', 'Water', step=2, needs_review=True),
        ],
    )
    # Lineage 2: historical delivered-knowledge/6 ALSO at v1 (different facts & flags -> no collision)
    doc_v6 = document(
        [player_article('a-fire', 'Fire craft', 'Use bow drill.', ('Sparks catch.', ['f-drill']))],
        [
            player_fact('f-drill', 'Bow drill lights dry tinder.', 'Fire', step=1),
            player_fact('f-old-water', 'Normal note in v6.', 'Water', step=2),
        ],
    )
    doc_v6['schema'] = 'delivered-knowledge/6'
    # Lineage 3: historical delivered-knowledge/5 ALSO at v1
    doc_v5 = document([], [player_fact('f-spear', 'Carve a wooden spear.', 'Spear', step=1)])
    doc_v5['schema'] = 'delivered-knowledge/5'
    # Lineage 4: historical delivered-knowledge/1 ALSO at v1
    doc_v1 = dict(
        schema='delivered-knowledge/1',
        version='v1',
        coverage=None,
        articles=[article('a-shelter', 'Shelter', 'Secure windows.', [('Curtains block sight.', ['f-curtain'])], ['Missing'])],
        facts=[fact('f-curtain', 'Window', 'Closing curtains hides movement.', 'procedure')],
    )
    # Lineages 5 & 6: historical delivered-knowledge/2 and delivered-knowledge/3
    doc_v2 = delivered(
        [article('a-clay', 'Clay', 'Dig clay.', [('Use digging stick.', ['f-clay'])])],
        [fact('f-clay', 'Clay', 'Digging stick extracts clay.', 'procedure')],
    )
    doc_v3 = document([], [player_fact('f-clock', 'Starts at 8:00 AM.', 'Clock', step=1)])
    doc_v3['schema'] = 'delivered-knowledge/3'
    del doc_v3['frame_clocks']
    doc_v3['facts'][0]['seen'] = dict(doc_v3['facts'][0]['seen'], actor='001', order=[1, '001', 1])
    del doc_v3['facts'][0]['statement_kind']
    doc_v3['facts'][0].update(claim_kind='interface', evidence_basis='observed', condition_unverified=True)

    files = {
        'lin-v7/v1.json': doc_v7,
        'lin-v6/v1.json': doc_v6,
        'lin-v5/v1.json': doc_v5,
        'lin-v1/v1.json': doc_v1,
        'lin-v2/v1.json': doc_v2,
        'lin-v3/v1.json': doc_v3,
    }
    hashes: dict[str, str] = {}
    for rel, payload in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(payload).encode('utf-8')
        path.write_bytes(raw)
        hashes[rel] = hashlib.sha256(raw).hexdigest()

    queries = [
        dict(number=1, lineage='lin-v7', version='v1', delivered_schema='delivered-knowledge/7',
             snapshot='lin-v7/v1.json', sha256=hashes['lin-v7/v1.json'], query='murky water',
             acceptable_fact_ids=['f-boil'], acceptable_article_ids=['a-water'],
             read_proxies=[{'target': 'f-boil'}], stale_competitors=[]),
        dict(number=2, lineage='lin-v6', version='v1', delivered_schema='delivered-knowledge/6',
             snapshot='lin-v6/v1.json', sha256=hashes['lin-v6/v1.json'], query='bow drill tinder',
             acceptable_fact_ids=['f-drill'], acceptable_article_ids=['a-fire'],
             read_proxies=[], stale_competitors=[]),
        dict(number=3, lineage='lin-v5', version='v1', delivered_schema='delivered-knowledge/5',
             snapshot='lin-v5/v1.json', sha256=hashes['lin-v5/v1.json'], query='wooden spear',
             acceptable_fact_ids=['f-spear'], acceptable_article_ids=[],
             read_proxies=[], stale_competitors=[]),
        dict(number=4, lineage='lin-v1', version='v1', delivered_schema='delivered-knowledge/1',
             snapshot='lin-v1/v1.json', sha256=hashes['lin-v1/v1.json'], query='curtains window',
             acceptable_fact_ids=['f-curtain'], acceptable_article_ids=['a-shelter'],
             read_proxies=[], stale_competitors=[]),
        dict(number=5, lineage='lin-v2', version='v1', delivered_schema='delivered-knowledge/2',
             snapshot='lin-v2/v1.json', sha256=hashes['lin-v2/v1.json'], query='digging stick clay',
             acceptable_fact_ids=['f-clay'], acceptable_article_ids=['a-clay'],
             read_proxies=[], stale_competitors=[]),
        dict(number=6, lineage='lin-v3', version='v1', delivered_schema='delivered-knowledge/3',
             snapshot='lin-v3/v1.json', sha256=hashes['lin-v3/v1.json'], query='8:00 AM clock',
             acceptable_fact_ids=['f-clock'], acceptable_article_ids=[],
             read_proxies=[], stale_competitors=[]),
        dict(number=7, lineage='lin-v7', version='v1', delivered_schema='delivered-knowledge/7',
             snapshot='lin-v7/v1.json', sha256=hashes['lin-v7/v1.json'], query='missing topic',
             acceptable_fact_ids=[], acceptable_article_ids=[],
             read_proxies=[], stale_competitors=[]),
    ]
    adj_path = tmp_path / 'multilin.json'
    adj_path.write_text(json.dumps({'queries': queries}))

    before_disk = snapshot(root)
    result = bench.run_multilin_lexical(adj_path, root)
    assert snapshot(root) == before_disk  # sealed files stay untouched on disk
    assert result['schema'] == 'multilin-lexical-benchmark/1'
    assert result['reference'] == 'fts5_facets'
    assert result['queries'] == 7 and result['snapshots'] == 6 and result['digests'] == 6
    assert set(result['arms']) == {'bm25_1hop', 'bounded_max', 'fts5', 'fts5_facets', 'lex_rrf'}
    assert result['best_observed_lexical'] in result['arms']
    assert set(result['groups']) == {'lin-v7', 'lin-v6', 'lin-v5', 'lin-v1', 'lin-v2', 'lin-v3'}
    assert result['groups']['lin-v7']['queries'] == 2
    assert all('vs_reference' in arm for arm in result['arms'].values())
    assert all('vs_reference' in arm for g in result['groups'].values() for arm in g['arms'].values())
    assert result['arms']['bm25_1hop']['overall']['fact_hits'][2] == 6

    # CLI JSON & Markdown modes
    assert bench.main(['--multilin-adjudications', str(adj_path), '--snapshots-root', str(root), '--json']) == 0
    cli_json = json.loads(capsys.readouterr().out)
    assert cli_json['schema'] == 'multilin-lexical-benchmark/1'
    assert bench.main(['--multilin-adjudications', str(adj_path), '--snapshots-root', str(root), '--markdown']) == 0
    cli_md = capsys.readouterr().out
    assert 'Multi-lineage lexical retrieval evaluation' in cli_md and 'Per-lineage summary (6 groups)' in cli_md

    # Exclusivity and paired-flag validation
    for bad_argv in (
        ['--multilin-adjudications', str(adj_path)],
        ['--snapshots-root', str(root)],
        ['--multilin-adjudications', str(adj_path), '--snapshots-root', str(root),
         '--attempt3-adjudications', str(adj_path), '--attempt3-snapshots', str(root)],
        ['--multilin-adjudications', str(adj_path), '--snapshots-root', str(root), '--evidence', str(root)],
        ['--multilin-adjudications', str(adj_path), '--snapshots-root', str(root), '--porter2'],
    ):
        with pytest.raises(SystemExit) as exc:
            bench.main(bad_argv)
        assert exc.value.code == 2

    # Security checks: missing sha256, mismatch sha256, conflicting cached sha256, traversal, absolute path, symlink escape
    outside = tmp_path / 'outside.json'
    outside_raw = json.dumps(doc_v7).encode('utf-8')
    outside.write_bytes(outside_raw)
    outside_sha = hashlib.sha256(outside_raw).hexdigest()
    (root / 'escape-link.json').symlink_to(outside)

    bad_cases = [
        ('sha256 required', [dict(queries[0], sha256='')]),
        ('sha256 mismatch', [dict(queries[0], sha256='0' * 64)]),
        ('sha256 mismatch', [queries[0], dict(queries[0], sha256='1' * 64)]),
        ('strictly relative', [dict(queries[0], snapshot=str((root / 'lin-v7/v1.json').resolve()))]),
        ('strictly relative', [dict(queries[0], snapshot='../outside.json', sha256=outside_sha)]),
        ('strictly relative', [dict(queries[0], snapshot='lin-v7/../../outside.json', sha256=outside_sha)]),
        ('escapes snapshots_root', [dict(queries[0], snapshot='escape-link.json', sha256=outside_sha)]),
        ('version mismatch', [dict(queries[0], version='v99')]),
        ('schema mismatch', [dict(queries[0], delivered_schema='delivered-knowledge/6')]),
    ]
    for pattern, bad_queries in bad_cases:
        bad_file = tmp_path / 'bad-multilin.json'
        bad_file.write_text(json.dumps({'queries': bad_queries}))
        with pytest.raises(ValueError, match=pattern):
            bench.run_multilin_lexical(bad_file, root)

    # Default grouping when `lineage` key is absent falls back cleanly to 'default'.
    no_group = [{k: v for k, v in queries[0].items() if k != 'lineage'}]
    no_group_file = tmp_path / 'default-group.json'
    no_group_file.write_text(json.dumps({'queries': no_group}))
    default_res = bench.run_multilin_lexical(no_group_file, root)
    assert list(default_res['groups']) == ['default']
