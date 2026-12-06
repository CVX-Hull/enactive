"""Read-only hygiene replay over synthetic and sealed histories for R-REGRESSION.

Run `python -m tests.test_curator_hygiene_replay` to compare the sealed #1060 and #1084
snapshots against base 83b2a156. Pytest also checks a synthetic store without sealed evidence.
"""
from collections import Counter
import json
from pathlib import Path
import subprocess

import pytest

from harness.curator import check, hygiene
from harness.curator.knowledge import Repository
from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder, session_hex
from tests.test_curator_gate import current_contracts  # noqa: F401  (the autouse fixture applies the current contracts)


CAMPAIGNS = [
    (1060, 39, 'continuous-memory-1060-lineage2-admission-03/knowledge/cdda/cdda',
     [('rowan-starting-skills-and-proficiencies', 'rowan-fabrication-two')]),
    (1084, 30, 'post-wave-s2-validation-1084-admission-02/knowledge/cdda',
     [('morgan-vale-initial-condition', 'morgan-fabrication-two'),
      ('morgan-shelter-looted-supplies', 'morgan-wears-gas-mask-pouch')]),
]


def git(*args):
    return subprocess.check_output(('git', *args), text=True)


EVIDENCE = Path(git('rev-parse', '--git-common-dir').strip()).parent / '.runtime/evidence'


BASELINE = '83b2a156:harness/curator/hygiene.py'


def sealed_availability() -> list[str]:
    missing = []
    if not available('cat-file', '-e', BASELINE):
        missing.append(f'baseline source {BASELINE}')
    for _, end, relative, _ in CAMPAIGNS:
        store = EVIDENCE / relative
        if not store.is_dir() or not available('-C', str(store), 'rev-parse', '--show-toplevel'):
            missing.append(f'sealed repository {relative}')
            continue
        if Path(git('-C', str(store), 'rev-parse', '--show-toplevel').strip()).resolve() != store.resolve():
            missing.append(f'sealed repository {relative}')
            continue
        for n in range(end + 1):
            tag = f'refs/tags/v{n}'
            if not all(available('-C', str(store), 'cat-file', '-e', f'{tag}:{name}')
                       for name in ('facts.jsonl', 'provenance.json')):
                missing.append(f'{relative} {tag} facts/provenance')
    return missing


def available(*args: str) -> bool:
    return subprocess.run(('git', *args), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def test_sealed_hygiene_replay():
    missing = sealed_availability()
    if missing:
        pytest.skip('unavailable sealed replay inputs: ' + ', '.join(missing))
    main()


def test_synthetic_hygiene_replay(tmp_path):
    builder = SyntheticKnowledgeBuilder(tmp_path)
    sid = session_hex(1)
    builder.add_session(sid, 'visit', world='camp', lineage='main', admission=1)

    def fact(identity, text, frame, **fields):
        return builder.make_fact(fact_id=identity, text=text, citations=[frame], bind_world=True,
                                 published_in=builder.next_version(), session='curator', **fields)

    first = builder.add_frame(sid, 1, 1)
    builder.records.extend([
        fact('north-reading', 'North door is closed and has a brass handle.', first,
             subject='North door', statement_kind='state', state_key='north-door'),
        fact('marked-reading', 'The marked door is closed.', first,
             subject='Marked door', statement_kind='state', state_key='marked-door'),
        fact('door-route', 'An intact door shelters the landing.', first,
             links=[dict(rel='depends_on', target='north-reading')]),
    ])
    builder.commit_version(coverage_session='visit', last_step=1, admission_citations=[first])
    second = builder.add_frame(sid, 2, 2)
    builder.records.append(fact('door-inspection', '`North-door` and `marked-door` are the same door.', second))
    builder.commit_version(coverage_session='visit', last_step=2, admission_citations=[second])
    third = builder.add_frame(sid, 3, 3)
    builder.supersede_fact(['north-reading'], fact('north-open', 'North door is open.', third,
                           subject='North door', statement_kind='state', state_key='north-door'),
                           reason_kind='changed')
    builder.commit_version(coverage_session='visit', last_step=3, admission_citations=[third])

    repo = Repository(tmp_path, builder.game)
    reports = []
    for version in ('v0', 'v1', 'v2', 'v3'):
        rows, provenance = repo.records(version), repo.provenance(version)
        report = hygiene.worklist(rows, provenance=provenance, limit=None)
        assert report == hygiene.worklist(rows[::-1], provenance=provenance, limit=None)
        assert report['potential_contradictions'] == []
        assert not hygiene.hygiene_trigger(rows, provenance=provenance)['triggered']
        reports.append(report)
    assert [row['active_facts'] for row in reports] == [0, 3, 4, 4]
    assert [len(row['key_alias_candidates']) for row in reports] == [0, 0, 1, 1]
    assert [len(row['unresolved_review']) for row in reports] == [0, 0, 0, 0]
    cue, = reports[-1]['content_loss']
    assert (cue['previous'], cue['successor']) == ('north-reading', 'north-open')


def main():
    old = {'__package__': 'harness.curator'}
    exec(compile(git('show', BASELINE), '<baseline hygiene.py>', 'exec'), old)
    for campaign, end, path, targets in CAMPAIGNS:
        store = EVIDENCE / path
        totals, old_pairs, stale_keys = Counter(), {'contradictions': set(), 'aliases': set()}, set()
        last_digest = {}
        old_eligible_new_ineligible, old_run_new_suppressed = [], []
        for n in range(end + 1):
            version = f'v{n}'
            rows = [json.loads(line) for line in git('-C', str(store), 'show', f'{version}:facts.jsonl').splitlines() if line]
            prov = json.loads(git('-C', str(store), 'show', f'{version}:provenance.json'))
            previous = old['worklist'](rows, limit=None)
            report = hygiene.worklist(rows, provenance=prov, limit=None)
            assert report['key_alias_candidates'] == [], (campaign, version, report['key_alias_candidates'])
            assert report['potential_contradictions'] == [], (campaign, version, report['potential_contradictions'])
            triggers = (old['hygiene_trigger'](rows), hygiene.hygiene_trigger(rows, provenance=prov))
            for title, listing, ids in [
                ('contradictions', 'potential_contradictions', ('left', 'right')),
                ('aliases', 'key_alias_candidates', ('left_id', 'right_id')),
            ]:
                totals[f'old_{title}'] += len(previous[listing])
                totals[f'new_{title}'] += len(report[listing])
                old_pairs[title].update(tuple(item[k] for k in ids) for item in previous[listing])
            pending = {(owner, item['target']) for item in report['unresolved_review']
                       if item['kind'] == 'stale support' and item['awaiting_observation']
                       for owner in item['owners']}
            stale_keys.update(pending)
            if pending:
                totals['versions_with_awaiting_stale_support'] += 1
                stripped = [dict(row, stale_citations=[target for target in row['stale_citations']
                            if (check.owner(row), target) not in pending])
                            if row.get('stale_citations') else row for row in rows]
                assert hygiene.hygiene_trigger(stripped, provenance=prov) == triggers[1], version
                totals['awaiting_stale_digest_invariant'] += 1
                if triggers[0]['triggered'] and not triggers[1]['triggered']:
                    old_eligible_new_ineligible.append(version)
                if triggers[0]['triggered'] and triggers[0]['digest'] != last_digest.get('old') and (
                        not triggers[1]['triggered'] or triggers[1]['digest'] == last_digest.get('new')):
                    old_run_new_suppressed.append(version)
            for label, trigger in zip(('old', 'new'), triggers):
                totals[f'{label}_eligible_versions'] += trigger['triggered']
                if trigger['triggered'] and trigger['digest'] != last_digest.get(label):
                    totals[f'{label}_simulated_clean_passes'] += 1
                    last_digest[label] = trigger['digest']
            for field in ('content_loss', 'key_churn'):
                totals[field + '_snapshot_emissions'] += len(report[field])
        print(f'#{campaign}, v0..v{end}')
        print('totals', json.dumps(totals, sort_keys=True))
        print('unique old pairs', {key: len(pairs) for key, pairs in old_pairs.items()})
        print('tip contradictions/aliases', [len(previous[key]) for key in ('potential_contradictions', 'key_alias_candidates')],
              '->', [len(report[key]) for key in ('potential_contradictions', 'key_alias_candidates')])
        print('tip content-loss cues / changed keys', len(report['content_loss']), len(report['key_churn']))
        rendered = '\n'.join(hygiene.worklist_section(rows, provenance=prov))
        for target in targets:
            assert all(f'`{identity}`' in rendered for identity in target), target
            for rank, cue in enumerate(report['content_loss'], start=1):
                if (cue['previous'], cue['successor']) == target:
                    print('cue', rank, cue)
                    assert rank <= hygiene.MAX_ITEMS_PER_SECTION
                    break
            else:
                raise AssertionError(target)
        print('unique awaiting stale owner-target pairs', len(stale_keys))
        print('pending versions old-triggered/new-ineligible', old_eligible_new_ineligible)
        print('pending versions old-would-run/new-suppressed', old_run_new_suppressed)


if __name__ == '__main__':
    missing = sealed_availability()
    if missing:
        raise SystemExit('unavailable sealed replay inputs: ' + ', '.join(missing))
    main()


STANDARD = {'game': 'testgame', 'ruleset': 'standard'}


def _standard_fact(identity, text='store equipment in cupboards', **extra):
    return dict(id=identity, record='fact', scope=STANDARD, tags=[], links=[], text=text,
                statement_kind='observation', lifecycle_state='active', citations=[], stale_citations=[]) | extra


def test_a_clean_standard_ruleset_store_has_zero_trigger_counts():
    rows = [_standard_fact('f1'), _standard_fact('f2', text='Boil water before drinking')]
    trigger = hygiene.hygiene_trigger(rows)
    assert not trigger['triggered'] and trigger['reasons'] == []
    assert trigger['counts'] == dict(stale_citations=0, duplicate_pairs=0, oversized_overlapping_articles=0,
                                     total_advisory=0)


def test_an_eligible_standard_ruleset_store_triggers_under_the_unchanged_thresholds():
    duplicates = [_standard_fact(f'f{i}') for i in range(3)]
    assert not hygiene.hygiene_trigger(duplicates[:2])['triggered']
    trigger = hygiene.hygiene_trigger(duplicates)
    assert trigger['triggered'] and trigger['reasons'] == ['duplicate_pairs'] and trigger['counts']['duplicate_pairs'] == 3
    stale = hygiene.hygiene_trigger([_standard_fact('f1', stale_citations=['older']), _standard_fact('f2', 'Boil water')])
    assert stale['triggered'] and stale['reasons'] == ['stale_citations'] and stale['counts']['stale_citations'] == 1
