"""Read-only projections of sealed delivered-knowledge snapshots for the offline retrieval and briefing benchmarks.

The benchmarks measure today's production reader (`harness.player.knowledge`) and host renderer over sealed corpora,
so a sealed `delivered-knowledge/2`, `/3` or `/4` snapshot is projected to the current reader shape here, and only
here: nothing outside `harness/historical/` stamps an old shape as the current schema. A projection never mutates its
input. Every field a projection synthesizes (absent from the sealed record, invented only so the current reader
accepts it) is named in the derived record's `synthesized` map, kept apart from what the sealed record says.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
import re

from harness.player import knowledge as production
from harness.watch_terminal import validate_sighting_order

#: The frozen mapping of a sealed `claim_kind` to today's `statement_kind`.
LEGACY_CLAIM_KINDS = {
    'instance_state': 'state', 'interface': 'observation', 'entity_property': 'observation',
    'mechanic': 'observation', 'strategy': 'inference',
}
DOCUMENT = ''   # the `synthesized` key of document-level fields


@dataclass(frozen=True)
class DerivedKnowledge:
    """A benchmark-only derived record: `document` in the current reader shape, the sealed schema it came from, and
    `synthesized` (record ID, or `DOCUMENT`, to the fields the projection invented rather than read)."""
    source_schema: str
    document: dict
    synthesized: dict[str, tuple[str, ...]] = field(default_factory=dict)
    links: int = 0
    unresolved_links: int = 0

    def knowledge(self, where: str = 'benchmark knowledge') -> production.Knowledge:
        return production.Knowledge.from_dict(self.document, where)


def _note(synthesized: dict[str, list[str]], key: str, *names: str) -> None:
    synthesized.setdefault(key, []).extend(names)


def _frozen(synthesized: dict[str, list[str]]) -> dict[str, tuple[str, ...]]:
    return {key: tuple(dict.fromkeys(names)) for key, names in synthesized.items()}


def _sorted_history(document: dict) -> None:
    document['history'].setdefault('retirement_evidence_candidates', {})
    for entry in document['history']['replaced'].values():
        entry['by'].sort()
        entry['premise'] = 'stale' if entry['reason'] == 'corrected' else 'uncertain'


def project_delivered_v2(value: dict, where: str = 'delivered knowledge') -> tuple[DerivedKnowledge, list[dict]]:
    """A sealed `delivered-knowledge/2` corpus in the current reader shape, with its sealed records in order.

    Links resolve by article title; a fact's old `type` becomes its tag, and a `world_observation` a world-bound
    state. Sessions are aliased `s01`, `s02`, ... and sighting orders take integer actor ordinals."""
    if (not isinstance(value, dict) or value.get('schema') != 'delivered-knowledge/2'
            or not isinstance(value.get('articles'), list) or not isinstance(value.get('facts'), list)):
        raise ValueError(f'{where}: expected sealed delivered-knowledge/2 benchmark input')
    version = value['version']
    aliases: dict[str, str] = {}
    synthesized: dict[str, list[str]] = {}
    links = unresolved = 0

    def alias(position: dict) -> dict:
        projected = dict(position, session=aliases.setdefault(position['session'], f's{len(aliases) + 1:02}'))
        order = projected.get('order')
        if isinstance(order, list) and len(order) == 3:
            actor_ord = int(order[1]) if isinstance(order[1], str) and order[1].isdigit() else order[1]
            projected['order'] = [int(order[0]), actor_ord, int(order[2])]
        return projected

    common_fields = ('scope', 'branch_relation', 'lifecycle_state', 'needs_review', 'unverified_branch',
                     'stale_citations', 'shadowed_by', 'contradicted_by')

    def common(record: dict, *, bound: bool = False) -> dict:
        _note(synthesized, record['id'], *common_fields)
        scope = {'game': 'cdda', 'world': None} if bound else {'game': 'cdda'}
        return dict(id=record['id'], tags=[], scope=scope, branch_relation='same' if bound else None,
                    lifecycle_state='active', needs_review=False, unverified_branch=False,
                    stale_citations=[], links=[], backlinks=[], shadowed_by=[], contradicted_by=[])

    titles = {a['title']: a['id'] for a in value['articles']}
    articles, facts = [], []
    for old in value['articles']:
        article = dict(common(old), revision=f"{old['id']}@{version}", title=old['title'], lead=old['lead'],
                       body=old['body'], last_confirmed=alias(old['last_confirmed']))
        _note(synthesized, old['id'], 'revision')
        targets = []
        for title in old.get('links', ()):
            links += 1
            target = titles.get(title)
            if target is None:
                unresolved += 1
            elif target != old['id']:
                targets.append(target)
        article['links'] = [dict(rel='see_also', target=target) for target in dict.fromkeys(targets)]
        articles.append(article)
    for n, old in enumerate(value['facts'], 1):
        bound = old['type'] == 'world_observation'
        fact = dict(common(old, bound=bound), statement_kind='state' if bound else 'observation',
                    tags=[old['type'].replace('_', '-')], text=old['text'], seen=alias(old['seen']),
                    cited_by_articles=[], citation_source_ids=[f'{n:032x}-1'])
        _note(synthesized, old['id'], 'statement_kind', 'citation_source_ids')
        if 'subject' in old:
            fact['subject'] = old['subject']
        if bound:
            fact['state_key'] = f"legacy-v2-key-{n}"
            _note(synthesized, old['id'], 'state_key')
        facts.append(fact)
    by_id = {record['id']: record for record in articles + facts}
    for article in articles:
        for link in article['links']:
            by_id[link['target']]['backlinks'].append(dict(rel=link['rel'], source=article['id']))
        for identity in dict.fromkeys(f for claim in article['body'] for f in claim['facts']):
            by_id[identity]['cited_by_articles'].append(article['id'])
    document = dict(production.empty(), version=version, commit=value['commit'],
                    repository_id=value['repository_id'],
                    coverage=alias(value['coverage']) if value['coverage'] else None, articles=articles, facts=facts)
    _note(synthesized, DOCUMENT, 'schema', 'frame_clocks', 'archive', 'history')
    derived = DerivedKnowledge('delivered-knowledge/2', document, _frozen(synthesized), links, unresolved)
    return derived, value['articles'] + value['facts']


def project_delivered_v3(snapshot: dict) -> DerivedKnowledge:
    """A sealed `delivered-knowledge/3` snapshot (the #998 replay) in the current reader shape: the frozen
    `claim_kind` mapping, `when` notes kept as text, integer actor ordinals, and a key for each state fact."""
    if not isinstance(snapshot, dict) or snapshot.get('schema') != 'delivered-knowledge/3':
        raise ValueError('expected sealed delivered-knowledge/3 benchmark input')
    value = copy.deepcopy(snapshot)
    value.update(schema=production.SCHEMA, frame_clocks={}, archive={'records': []})
    synthesized: dict[str, list[str]] = {DOCUMENT: ['schema', 'frame_clocks', 'archive']}
    _sorted_history(value)
    for records, key in ((value['articles'], 'last_confirmed'), (value['facts'], 'seen')):
        for record in records:
            record.pop('condition_unverified', None)
            position = record[key]
            session_order, actor, op_seq = position['order']
            actor_order = int(actor) if isinstance(actor, str) and re.fullmatch(r'[0-9]+', actor) else actor
            order = [session_order, actor_order, op_seq]
            validate_sighting_order(order)
            position['order'] = order
            position['actor'] = f'actor-{actor_order}'
    coverage = value['coverage']
    if coverage is not None and isinstance(coverage['actor'], str) and re.fullmatch(r'[0-9]+', coverage['actor']):
        coverage['actor'] = f"actor-{int(coverage['actor'])}"
    for fact in value['facts']:
        fact['statement_kind'] = LEGACY_CLAIM_KINDS[fact.pop('claim_kind')]
        if fact['statement_kind'] == 'state':
            fact['state_key'] = f"legacy-key-{fact['id']}"
            _note(synthesized, fact['id'], 'state_key')
        fact.pop('evidence_basis', None)
        when = fact.pop('when', None)
        if when and when['note'].strip():
            fact['when'] = when['note']
    return DerivedKnowledge('delivered-knowledge/3', value, _frozen(synthesized))


def _integer_orders(node) -> None:
    """Give every recorded sighting `order` the current integer form: a frozen `[session, "001", step]` takes its
    actor's number (`[session, 1, step]`)."""
    if isinstance(node, dict):
        order = node.get('order')
        if isinstance(order, list) and len(order) == 3 and isinstance(order[1], str) and order[1].isdecimal():
            node['order'] = [order[0], int(order[1]), order[2]]
        for item in node.values():
            _integer_orders(item)
    elif isinstance(node, list):
        for item in node:
            _integer_orders(item)


def project_delivered_v4(value: dict) -> DerivedKnowledge:
    """A sealed `delivered-knowledge/4` view (the #1060 and #1084 briefing schedules) in the current reader shape, so
    today's host renderer replays it. Frozen `/4` tags carry neither certificates nor explicit-read archive bodies."""
    if not isinstance(value, dict) or value.get('schema') != 'delivered-knowledge/4':
        raise ValueError('expected the archived delivered-knowledge/4 shape')
    document = copy.deepcopy(value)
    document.update(schema=production.SCHEMA, archive={'records': []})
    _integer_orders(document)
    _sorted_history(document)
    return DerivedKnowledge('delivered-knowledge/4', document, {DOCUMENT: ('schema', 'archive')})
