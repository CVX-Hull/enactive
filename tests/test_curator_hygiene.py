"""Offline #1089 witness and trigger cases for R-REGRESSION and R-FALSE-CLAIM."""
import pytest

from harness.curator.hygiene import ARTICLE_CUTOFF_BYTES, hygiene_trigger, worklist, worklist_section
from tests.synthetic_knowledge_repo import position


def _fact(identity, **extra):
    return dict(dict(id=identity, record='fact', scope={'game': 'testgame'}, tags=[], links=[],
                     text='store equipment in cupboards', statement_kind='observation', lifecycle_state='active',
                     citations=[], stale_citations=[]), **extra)


def _article(slug, *, lead):
    return dict(id=f'{slug}@v1', slug=slug, record='article', scope={'game': 'testgame'},
                title=slug, lead=lead, tags=[], links=[], lifecycle_state='active', stale_citations=[],
                body=[dict(text='Storage', facts=['f1'])])


def test_must_clear_stale_citation_triggers_and_changes_digest():
    rows = [_fact('f1', stale_citations=['older']), _fact('f2', text='Boil water')]
    trigger = hygiene_trigger(rows)
    assert trigger['triggered'] and trigger['reasons'] == ['stale_citations']
    assert trigger['counts']['stale_citations'] == 1
    assert trigger == hygiene_trigger(rows[::-1])
    assert len(trigger['digest']) == 64
    assert hygiene_trigger([dict(rows[0], stale_citations=['different']), rows[1]])['digest'] != trigger['digest']
    assert not hygiene_trigger([dict(rows[0], stale_citations=[]), rows[1]])['triggered']


def test_three_duplicate_pairs_trigger():
    rows = [_fact(f'f{i}') for i in range(3)]
    below = hygiene_trigger(rows[:2])
    assert below['counts']['duplicate_pairs'] == 1 and not below['triggered']
    trigger = hygiene_trigger(rows)
    assert trigger['reasons'] == ['duplicate_pairs']
    assert trigger['counts']['duplicate_pairs'] == 3


def test_oversized_article_triggers_when_it_overlaps():
    rows = [_fact('f1'), _article('expanded', lead='x' * ARTICLE_CUTOFF_BYTES)]
    assert not hygiene_trigger(rows)['triggered']
    trigger = hygiene_trigger([*rows, _article('other', lead='short')])
    assert trigger['reasons'] == ['oversized_overlapping_articles']
    assert trigger['counts']['oversized_overlapping_articles'] == 1


def test_eight_total_advisories_trigger():
    tags = [f'tag{i}' for i in range(8)]
    rows = [_fact('f1', tags=tags), _fact('f2', tags=tags, text='Boil water', statement_kind='inference')]
    trigger = hygiene_trigger(rows)
    assert trigger['reasons'] == ['total_advisory'] and trigger['counts']['total_advisory'] == 8
    below = hygiene_trigger([dict(row, tags=tags[:7]) for row in rows])
    assert below['counts']['total_advisory'] == 7 and not below['triggered']


WORLD = {'game': 'testgame', 'world': 'camp'}
FRAMES = {f'trace-{step}': position('visit', step) for step in (1, 2, 3, 4, 5)}
PROVENANCE = dict(
    sessions={'trace': dict(name='visit', world='camp', lineage='main')},
    frames=FRAMES, branches={}, restores=[],
)


def _reading(identity, text, *, first=1, last=None, **extra):
    last = last if last is not None else first
    frames = list(dict.fromkeys((f'trace-{first}', f'trace-{last}')))
    fields = dict(text=text, subject='Cabinet', scope=WORLD, lineages=['main'],
                  citations=frames, valid_from=FRAMES[frames[0]], seen=FRAMES[frames[-1]], valid_to=None)
    return _fact(identity, **(fields | extra))


def _link(relation, target):
    return dict(rel=relation, target=target)


def _report(*records, provenance=PROVENANCE):
    return worklist(list(records), provenance=provenance, limit=None)


def test_keyed_contests_form_one_cfd_witness_with_transitive_dependents():
    readings = [
        _reading('meter-a', 'Cabinet temperature is 12°C.',
                 state_key='cabinet-temperature', statement_kind='state', lifecycle_state='contested'),
        _reading('meter-b', 'Cabinet temperature is 9°C.', first=2, state_key='cabinet-temperature',
                 statement_kind='state', lifecycle_state='contested',
                 links=[_link('contradicts', 'meter-a')]),
        _reading('meter-c', 'Cabinet temperature is 8°C.', first=3, state_key='cabinet-temperature',
                 statement_kind='state', lifecycle_state='contested',
                 links=[_link('contradicts', 'meter-a'), _link('contradicts', 'meter-b')]),
    ]
    dependent = _reading('plan', 'Keep samples cool.', links=[_link('depends_on', 'meter-b')])
    article = _article('guide', lead='Storage') | {'body': [dict(text='See plan.', facts=['plan'])]}
    report = _report(*readings, dependent, article)
    witness, = report['potential_contradictions']
    assert witness['state_key'] == 'cabinet-temperature' and witness['timeline'] == 'main'
    assert witness['pairs'] == [('meter-a', 'meter-b'), ('meter-a', 'meter-c'), ('meter-b', 'meter-c')]
    assert witness['dependents'] == ['guide', 'plan']
    assert report['unresolved_review'] == []
    assert not hygiene_trigger([*readings, dependent, article], provenance=PROVENANCE)['triggered']
    assert not _report(*(dict(row, links=[]) for row in readings))['potential_contradictions']


def test_unbound_prose_conflict_between_overlapping_closed_spans():
    left = _reading('left', 'Cabinet is closed.', first=1, last=3, when='During the inspection')
    right = _reading('right', 'Cabinet is open.', first=2, last=4, when='During the inspection')
    witness, = _report(left, right)['potential_contradictions']
    assert witness['subject'] == 'cabinet' and witness['state_key'] is None
    assert witness['pairs'] == [('left', 'right')]


@pytest.mark.parametrize('case', ['disjoint', 'unknown', 'different view', 'different when',
                                 'different unit', 'different scope', 'branch restore', 'same value'])
def test_contradiction_abstains_without_comparable_co_valid_readings(case):
    left = _reading('left', 'Cabinet temperature is 12°C.', first=1, last=3, when='Control panel')
    right = _reading('right', 'Cabinet temperature is 9°C.', first=2, last=4, when='Control panel')
    provenance = PROVENANCE
    if case == 'disjoint':
        right = _reading('right', 'Cabinet temperature is 9°C.', first=4, last=5, when='Control panel')
    elif case == 'unknown':
        provenance = None  # Order labels alone do not establish a shared branch.
    elif case == 'different view':
        right['text'] = 'Cabinet interior temperature is 9°C.'
    elif case == 'different when':
        right['when'] = 'Remote meter'
    elif case == 'different unit':
        right['text'] = 'Cabinet temperature is 9°F.'
    elif case == 'different scope':
        right['scope'] = WORLD | {'mode': 'hard'}
    elif case == 'branch restore':
        provenance = PROVENANCE | {'restores': [dict(lineage='main', saved_at=None, restored_at=FRAMES['trace-3'])]}
    elif case == 'same value':
        right['text'] = 'Cabinet temperature is 12.0°C.'
    assert _report(left, right, provenance=provenance)['potential_contradictions'] == []


def test_alias_requires_direct_identity_and_compatible_roles_without_chain_closure():
    keys = ['brass-cabinet', 'east-cabinet', 'marked-cabinet', 'west-cabinet']
    facts = [
        _reading(key + '-reading', f'{key} is closed.', subject=key, state_key=key,
                 anchor='room', statement_kind='state')
        for key in keys
    ]
    first = _reading('label-match', 'brass-cabinet is the same instance as east-cabinet.', first=2)
    second = _reading('inspect-mark', '`east-cabinet` is the same instance as `marked-cabinet`.', first=3)
    wrong_role = _reading('west-role', 'west-cabinet temperature is 9°C.',
                          subject='west-cabinet', state_key='west-cabinet', anchor='room', statement_kind='state')
    third = _reading('west-location', 'west-cabinet is the same instance as marked-cabinet.', first=4)
    assert _report(*facts)['key_alias_candidates'] == []
    report = _report(*facts[:-1], wrong_role, first, second, third)
    assert [(row['left_key'], row['right_key'], row['evidence']) for row in report['key_alias_candidates']] == [
        ('brass-cabinet', 'east-cabinet', ['label-match']), ('east-cabinet', 'marked-cabinet', ['inspect-mark']),
    ]


def test_content_loss_checks_current_facts_and_churn_is_only_an_inspection_cue():
    def changed(old_id, new_id, text, key):
        return _reading(old_id, text, state_key=key, lifecycle_state='ended',
                        superseded_reason='changed', superseded_by=[new_id])

    records = [
        changed('start', 'later', 'Started tailoring and metalworking skills.', 'survivor'),
        _reading('later', 'Survivor fabrication is 2.', state_key='survivor'),
        _reading('tailoring', 'The original tailoring skill was one.'),
        changed('bottle-a', 'bottle-b', 'Bottle contains 3 units.', 'bottle'),
        changed('bottle-b', 'bottle-c', 'Bottle contains 0 units.', 'bottle'),
        _reading('bottle-c', 'Bottle contains 5 units.', state_key='bottle'),
    ]
    report = _report(*records)
    loss, = report['content_loss']
    assert (loss['previous'], loss['successor'], loss['missing']) == ('start', 'later', ['metalworking', 'skills', 'started'])
    assert report['key_churn'][0] == dict(world='camp', state_key='bottle', changes=2)
    assert not report['potential_contradictions'] and not report['key_alias_candidates']
    assert not hygiene_trigger(records, provenance=PROVENANCE)['triggered']


def test_stale_world_premise_groups_dependents_and_does_not_retrigger_text_pass():
    support = _reading('prior', 'Cabinet is closed.', retired={}, lifecycle_state='ended')
    owners = [
        _reading(identity, text, first=2, stale_citations=['prior'], needs_review=True,
                 links=[_link('depends_on', 'prior')])
        for identity, text in [('first', 'The visit was interrupted.'), ('second', 'The inspection was completed.')]
    ]
    article = _article('guide', lead='Storage') | {'body': [dict(text='Visit.', facts=['first'])], 'scope': WORLD}
    rows = [support, *owners, article]
    review, = _report(*rows)['unresolved_review']
    assert review['target'] == 'prior' and review['owners'] == ['first', 'second']
    assert review['dependents'] == ['first', 'guide', 'second'] and review['awaiting_observation']
    assert 'Awaiting observation' in '\n'.join(worklist_section(rows, provenance=PROVENANCE))
    assert not hygiene_trigger(rows, provenance=PROVENANCE)['triggered']

    text_repair = _fact('unbound', stale_citations=['older'])
    before = hygiene_trigger([text_repair], provenance=PROVENANCE)
    after = hygiene_trigger([text_repair, *rows], provenance=PROVENANCE)
    assert before['triggered'] and before['digest'] == after['digest']
    # A new scope makes the support review actionable in text and changes the digest.
    scoped = [text_repair, support, dict(owners[0], scope={'game': 'testgame'}), owners[1], article]
    assert hygiene_trigger(scoped, provenance=PROVENANCE)['digest'] != before['digest']
