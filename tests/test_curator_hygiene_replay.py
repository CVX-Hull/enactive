"""Opt-in read-only replay of the sealed #1060 and #1084 snapshots against base 83b2a156.

Run with `python -m tests.test_curator_hygiene_replay` from the implementation worktree.
Requires the two sealed stores. No evidence is copied or modified.
"""
from collections import Counter
import json
from pathlib import Path
import subprocess

from harness.curator import check, hygiene

def git(*args):
    return subprocess.check_output(('git', *args), text=True)

def main():
    old = {'__package__': 'harness.curator'}
    exec(compile(git('show', '83b2a156:harness/curator/hygiene.py'), '<baseline hygiene.py>', 'exec'), old)
    root = Path(git('rev-parse', '--git-common-dir').strip()).parent / '.runtime/evidence'
    campaigns = [
        (1060, 39, 'continuous-memory-1060-lineage2-admission-03/knowledge/cdda/cdda',
         [('rowan-starting-skills-and-proficiencies', 'rowan-fabrication-two')]),
        (1084, 30, 'post-wave-s2-validation-1084-admission-02/knowledge/cdda',
         [('morgan-vale-initial-condition', 'morgan-fabrication-two'),
          ('morgan-shelter-looted-supplies', 'morgan-wears-gas-mask-pouch')]),
    ]
    for campaign, end, path, targets in campaigns:
        store = root / path
        totals, old_pairs, stale_keys = Counter(), {'contradictions': set(), 'aliases': set()}, set()
        last_digest = {}
        old_eligible_new_ineligible, old_run_new_suppressed = [], []
        for n in range(end + 1):
            version = f'v{n}'
            rows = [json.loads(line) for line in git('-C', str(store), 'show', f'{version}:facts.jsonl').splitlines() if line]
            prov = json.loads(git('-C', str(store), 'show', f'{version}:provenance.json'))
            previous = old['worklist'](rows, limit=None)
            report = hygiene.worklist(rows, provenance=prov, limit=None)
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
    main()
