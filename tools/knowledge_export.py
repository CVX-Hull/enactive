"""Freeze one published version and its independent per-unit withholding draw."""
from __future__ import annotations

import argparse
from collections import defaultdict
import copy
import hashlib
import json
from pathlib import Path
import random
import re
import sys

import numpy as np

from harness.curator import check, temporal
from harness.curator.knowledge import KnowledgeError, Repository, _git
from harness.jsonio import canonical, strict_loads
from harness.player.knowledge import _classified
from harness.trace.projection import valid_context

PRIVATE_FILES = {'knowledge-full.json', 'units.json'}
STUDY_DRAW_SCHEMA = 'withholding-study-draw/2'
WORLD_LABEL = re.compile(r'[ -~]{1,40}')
COMMIT_SHA = re.compile(r'[0-9a-f]{40}')
SELECTION_FIELDS = {'world', 'lineage', 'context', 'session_aliases', 'excluded_unknown_axis', 'delivered_sha256'}


DELIVERY = 'delivered-knowledge/5'
MAX_ARCHIVE_RECORD_BYTES = 30_720
REASON_ORDER = {'restated': 0, 'narrowed': 1, 'changed': 2, 'corrected': 3}


def _empty_history() -> dict:
    return dict(replaced={}, ended=[], retracted=[])


def empty() -> dict:
    return dict(schema=DELIVERY, version=None, commit=None, repository_id=None, coverage=None,
                frame_clocks={}, articles=[], facts=[], history=_empty_history(), archive={'records': []})


def _validate_delivery(value: dict) -> None:
    # The producer validates against the frozen wire schema independently of the player reader.
    error = next(check._validator('delivered-knowledge.schema.json').iter_errors(value), None)
    if error is not None:
        path = '.'.join(map(str, error.path)) or 'root'
        raise ValueError(f'unsupported delivered knowledge at {path}: {error.message}')
    records = value['facts'] + value['articles']
    versioned = value['version'] is not None
    metadata = (value['commit'], value['repository_id'], value['coverage'])
    if ((versioned and any(item is None for item in metadata))
            or (not versioned and (any(item is not None for item in metadata) or value != empty()))
            or any(not row.get('seen', row.get('last_confirmed'))['actor'].strip() for row in records)):
        raise ValueError('unsupported delivered knowledge metadata or position')
    json.dumps(value, ensure_ascii=False, allow_nan=False).encode('utf-8')
    archive = value['archive']['records']
    archive_ids = [row['id'] for row in archive]
    facts = {row['id'] for row in value['facts']}
    articles = {row['id'] for row in value['articles']}
    revisions = {row['revision'] for row in value['articles']}
    qualified_facts = facts | {row['id'] for row in archive if row['kind'] == 'fact'}
    current_sources = {source for row in value['facts'] for source in row['citation_source_ids']}
    if (archive_ids != sorted(set(archive_ids)) or set(archive_ids) & (facts | articles | revisions)
            or any(_archive_size(row) > MAX_ARCHIVE_RECORD_BYTES
                   or any(source['source_id'] not in current_sources for source in row['sources'])
                   or not set(row['successor_ids']) <= (facts if row['kind'] == 'fact' else articles)
                   or (row['kind'] == 'article' and not check.cited_facts(row) <= qualified_facts)
                   for row in archive)):
        raise ValueError('unsupported delivered knowledge archive')


def world_label(world: str | None) -> str | None:
    if world is not None and (not isinstance(world, str) or WORLD_LABEL.fullmatch(world) is None):
        raise ValueError('world must be null or 1 to 40 printable ASCII characters')
    return world


def target_labels(world: str | None, lineage: str | None, context: dict | None) -> tuple[str | None, str | None, dict]:
    world_label(world)
    if lineage is not None and (not isinstance(lineage, str) or not WORLD_LABEL.fullmatch(lineage) or world is None):
        raise ValueError('lineage must be null or 1 to 40 printable ASCII characters and requires a world')
    if context is None:
        context = {}
    if not valid_context(context):
        raise ValueError('context must hold up to eight curator axes with printable ASCII values of length 1 to 64')
    return world, lineage, dict(context)


def selection_matches(selection: object, manifest: dict) -> bool:
    return (isinstance(selection, dict) and set(selection) == SELECTION_FIELDS
            and all(label in manifest['labels'] and selection[label] == manifest['labels'][label]
                    for label in ('world', 'lineage'))
            and selection['context'] == manifest['context']
            and selection['delivered_sha256'] == manifest['files']['delivered-knowledge.json'])


def units(knowledge: dict) -> dict:
    """The one unit rule: exclusive facts in units; multiply cited facts in shared."""
    cited = {}
    for article in knowledge['articles']:
        for identity in {f for claim in article['body'] for f in claim['facts']}:
            cited.setdefault(identity, set()).add(article['id'])
    result = [dict(id=a['id'], article_id=a['id'],
                   fact_ids=sorted(f for f, owners in cited.items() if owners == {a['id']}))
              for a in knowledge['articles']]
    result.extend(dict(id=f['id'], article_id=None, fact_ids=[f['id']])
                  for f in knowledge['facts'] if f['id'] not in cited)
    return dict(units=sorted(result, key=lambda u: u['id']),
                shared=[dict(fact_id=f, article_ids=sorted(owners)) for f, owners in sorted(cited.items()) if len(owners) > 1])


def delivered_fact_ids(record: dict) -> set[str]:
    """Resolve the recorded draw, including shared facts, for export and the judges."""
    articles = {u['article_id'] for u in record['units'] if not u['withheld'] and u['article_id'] is not None}
    return ({f for u in record['units'] if not u['withheld'] for f in u['fact_ids']}
            | {row['fact_id'] for row in record['shared'] if articles.intersection(row['article_ids'])})


def draw(knowledge: dict, seed: int | None) -> tuple[dict, dict]:
    record = _draw_record(knowledge, seed)
    return filter_delivery(knowledge, record), record


def _draw_record(knowledge: dict, seed: int | None) -> dict:
    rng = random.Random(seed)
    layout = units(knowledge)
    drawn = [dict(u, withheld=seed is not None and rng.random() < .5) for u in layout['units']]
    return dict(schema='knowledge-units/1', version=knowledge['version'], seed=seed, units=drawn, shared=layout['shared'])


def filter_delivery(knowledge: dict, record: dict) -> dict:
    if knowledge.get('schema') != DELIVERY:
        raise ValueError(f'unsupported delivered knowledge: expected {DELIVERY}')
    withholds = (record['schema'] == 'knowledge-units/2' or record['seed'] is not None
                 or any(unit['withheld'] for unit in record['units']))
    return _project(knowledge, record, withholds=withholds)


def _subset(knowledge: dict, record: dict) -> dict:
    article_ids = {u['article_id'] for u in record['units'] if not u['withheld'] and u['article_id'] is not None}
    fact_ids = delivered_fact_ids(record)
    delivered = copy.deepcopy(knowledge)
    delivered['articles'] = [a for a in delivered['articles'] if a['id'] in article_ids]
    delivered['facts'] = [f for f in delivered['facts'] if f['id'] in fact_ids]
    cited_frames = {src for f in delivered['facts'] for src in f['citation_source_ids']}
    delivered['frame_clocks'] = {fid: label for fid, label in sorted(delivered.get('frame_clocks', {}).items())
                                 if fid in cited_frames}
    return delivered


def blocked_assignment(rng: np.random.Generator, sizes: list[int], count: int,
                       half_sizes: np.ndarray | None = None, draws: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """Independent permutations per unit/block; odd blocks first toss a fair half-size coin."""
    result = np.zeros((draws, count, sum(sizes)), dtype=bool)
    halves = np.zeros((draws, count, len(sizes)), dtype=int)
    offset = 0
    for b, size in enumerate(sizes):
        k = (size // 2 + rng.integers(0, 2, (draws, count)) * (size % 2)
             if half_sizes is None else np.broadcast_to(half_sizes[:, b], (draws, count)))
        ranks = rng.random((draws, count, size)).argsort(axis=-1).argsort(axis=-1)
        result[:, :, offset:offset + size] = ranks < k[:, :, None]
        halves[:, :, b] = k
        offset += size
    return result, halves


def study_draw(knowledge: dict, starts: int, blocks: list[str], seed: int,
               placebo: list[str] = (), *, commit: str, world: str | None = None) -> dict:
    layout = units(knowledge)
    return layout_draw(knowledge['version'], layout, starts, blocks, seed, placebo, commit=commit, world=world)


def layout_draw(version: str, layout: dict, starts: int, blocks: list[str], seed: int,
                placebo: list[str], *, commit: str, world: str | None = None) -> dict:
    if not isinstance(commit, str) or COMMIT_SHA.fullmatch(commit) is None:
        raise ValueError('study draw commit must be a 40-hex commit SHA')
    world_label(world)
    parsed = []
    for spec in blocks:
        label, size = spec.rsplit(':', 1)
        if not label or int(size) < 2 or label in [b['label'] for b in parsed]:
            raise ValueError('blocks need unique labels and counts >= 2')
        parsed.append(dict(label=label, count=int(size)))
    if starts < 2 or sum(b['count'] for b in parsed) != starts:
        raise ValueError('blocks must sum to starts, with starts >= 2')
    identities = [u['id'] for u in layout['units']]
    if len(set(placebo)) != len(placebo) or set(placebo) - set(identities):
        raise ValueError('placebo IDs must be unique units of the layout')
    assignment, halves = blocked_assignment(np.random.default_rng(seed), [b['count'] for b in parsed], len(identities))
    ordered = []
    for block in parsed:
        offset = len(ordered)
        ordered.extend(dict(index=i, block=block['label']) for i in range(offset, offset + block['count']))
    rows = []
    for u, identity in enumerate(identities):
        for b, block in enumerate(parsed):
            indices = [s['index'] for s in ordered if s['block'] == block['label']]
            rows.append(dict(unit_id=identity, block=block['label'], half_size=int(halves[0, u, b]),
                             withheld=[i for i in indices if assignment[0, u, i]]))
    return dict(schema=STUDY_DRAW_SCHEMA, version=version, commit=commit, world=world, layout=layout, seed=seed,
                blocks=parsed, starts=ordered, placebo=list(placebo), assignment=rows)


def read_study_draw(path: Path) -> dict:
    return _checked_study_draw(path.read_bytes())


def _checked_study_draw(data: bytes) -> dict:
    value = strict_loads(data)
    if not isinstance(value, dict) or value.get('schema') != STUDY_DRAW_SCHEMA:
        raise ValueError(f'expected {STUDY_DRAW_SCHEMA}')
    expected = layout_draw(value['version'], value['layout'], len(value['starts']),
                           [f"{b['label']}:{b['count']}" for b in value['blocks']], value['seed'], value['placebo'],
                           commit=value['commit'], world=value['world'])
    if expected != value:
        raise ValueError('study draw differs from its seeded blocked assignment')
    return value


def study_record(knowledge: dict, path: Path, index: int, *, commit: str | None, world: str | None) -> dict:
    data = path.read_bytes()
    value = _checked_study_draw(data)
    if (value['version'], value['commit'], value['world'], value['layout']) != (
            knowledge['version'], commit, world, units(knowledge)):
        raise ValueError('study draw version, commit, world or layout differs from knowledge')
    if not 0 <= index < len(value['starts']):
        raise ValueError('start index is outside the study draw')
    block = value['starts'][index]['block']
    rows = {r['unit_id']: r for r in value['assignment'] if r['block'] == block}
    return dict(schema='knowledge-units/2', version=value['version'], seed=value['seed'],
                draw_sha256=hashlib.sha256(data).hexdigest(), start_index=index, block=block,
                units=[dict(u, withheld=index in rows[u['id']]['withheld'], placebo=u['id'] in value['placebo'])
                       for u in value['layout']['units']], shared=value['layout']['shared'])


def tag_commit(path: Path, version: str) -> str:
    repo = Repository(path.parent, path.name)
    return _git(repo.path, 'rev-parse', f'{version}^{{commit}}').decode().strip()


def _reason(row: dict) -> str:
    if 'superseded_reason' in row:
        return row['superseded_reason']
    if row['lifecycle_state'] == 'retracted':
        return 'corrected'
    return 'narrowed' if len(row.get('superseded_by', ())) > 1 else 'restated'


class _Snapshot(temporal.Snapshot):
    def __init__(self, repo: Repository, version: str):
        self.rows = {}
        for row in repo.records(version):
            if (not isinstance(row, dict) or row.get('schema') != check.FACT
                    or row.get('record') not in ('fact', 'article') or not isinstance(row.get('scope'), dict)
                    or row['scope'].get('game') != repo.game):
                raise KnowledgeError(f'{version}: invalid record, expected {check.FACT} for {repo.game}')
            self.rows[row['id']] = row
        self.provenance = repo.provenance(version)
        super().__init__(list(self.rows.values()), self.provenance)
        self._pos_clocks: dict[tuple[str, str, int], str] = {}
        self._segment_clocks: dict[tuple[str, str], list[tuple[int, str]]] = defaultdict(list)
        for fid, label in self.frame_clocks.items():
            pos = self.provenance['frames'].get(fid)
            if pos is not None:
                self._pos_clocks[(pos['session'], pos['actor'], pos['step'])] = label
                self._segment_clocks[(pos['session'], pos['actor'])].append((pos['step'], label))
        for items in self._segment_clocks.values():
            items.sort()

    def decorate_position(self, position: dict) -> dict:
        """Attach direct `clock_label` or nearest earlier same-segment `prior_clock` to a position copy."""
        out = dict(position)
        key = (out['session'], out['actor'], out['step'])
        direct = self._pos_clocks.get(key)
        if direct is not None:
            out['clock_label'] = direct
            return out
        lineage = self.lineages.get(out['session'])
        earlier = None
        for step, label in self._segment_clocks.get((out['session'], out['actor']), ()):
            if step >= out['step']:
                break
            # Do not carry across a restore boundary inside the same actor segment.
            if lineage is not None and any(
                    r['restored_at']['session'] == out['session']
                    and r['restored_at']['actor'] == out['actor']
                    and step < r['restored_at']['step'] <= out['step']
                    for r in self.restores.get(lineage, ())):
                continue
            earlier = (step, label)
        if earlier is not None:
            out['prior_clock'] = {'label': earlier[1], 'step_offset': out['step'] - earlier[0]}
        return out



class _TargetView(temporal.BranchView):
    def __init__(self, repo: Repository, version: str, world: str | None, lineage: str | None, context: dict):
        self.repo, self.version = repo, version
        self.world, self.lineage, self.context = world, lineage, context
        self.coverages = {}
        self.internal = {}
        super().__init__(version, self.load(version))

    def load(self, version: str) -> _Snapshot:
        result = _Snapshot(self.repo, version)
        result.coverage = self.coverage(version)
        return result

    def at(self, version: str) -> _Snapshot:
        if version not in self.snapshots:
            self.snapshots[version] = self.load(version)
        return self.snapshots[version]

    def coverage(self, version: str) -> dict | None:
        if version not in self.coverages:
            files = _git(self.repo.path, 'ls-tree', '--name-only', version, 'coverage.json').splitlines()
            self.coverages[version] = json.loads(self.repo._show(version, 'coverage.json')) if files else None
        return self.coverages[version]

    def applicable(self, row: dict) -> bool | None:
        scope = row['scope']
        if 'world' in scope and scope['world'] != self.world:
            return False
        return temporal._match(check._axes(scope), self.context)

    def _anchor_display(self, anchor: str, delivered_facts: list[dict], archive: dict) -> str:
        readings = [row for row in delivered_facts if row.get('state_key') == anchor]
        if readings:
            subjects = [row for row in readings if row.get('subject')]
            return (max(subjects, key=lambda r: (r['seen']['order'], r['id']))['subject']
                    if subjects else anchor.replace('-', ' '))
        historical = [row for row in archive['records']
                      if row.get('state_key') == anchor and row.get('subject')
                      and row['disposition'] not in ('corrected', 'retracted')]
        if historical:
            return max(historical, key=lambda r: (r['observed']['order'], r['id']))['subject']
        return anchor.replace('-', ' ')

    def eligible(self) -> tuple[dict, int]:
        self.internal = {}
        selected = self.resolved(self.lineage, self.version) if self.lineage is not None else {}
        candidates = {identity: (row, None) for identity, row in self.snapshot.rows.items() if check.current(row)}
        candidates.update(selected)
        facts, articles, excluded = {}, {}, 0
        resolver = temporal.Resolver(self, {}, self.lineage, self.context, world=self.world)
        for kind, result in (('fact', facts), ('article', articles)):
            for identity, (row, relation) in sorted(candidates.items(),
                                                    key=lambda item: (check.owner(item[1][0]), temporal._publication(item[1][0]))):
                if row['record'] != kind:
                    continue
                matches = self.applicable(row)
                if matches is None:
                    excluded += 1
                if matches is not True:
                    continue
                if 'world' in row['scope']:
                    if identity in selected:
                        if resolver.falsified(row) is True:
                            continue
                    elif (self.relation(row, self.lineage) == 'unknown'
                          and self.snapshot.survives(row, self.lineage)
                          and temporal.origin_link(row) is None):
                        relation = 'unknown'
                    else:
                        continue
                if kind == 'article' and not check.cited_facts(row) <= facts.keys():
                    continue
                identity = check.owner(row)
                result[identity] = _public_record(row, relation, facts, self.snapshot)
                self.internal[identity] = (row, relation)
        cited_frames = {src for f in facts.values() for src in f['citation_source_ids']}
        frame_clocks = {fid: label for fid, label in sorted(self.snapshot.frame_clocks.items()) if fid in cited_frames}
        return dict(frame_clocks=frame_clocks, articles=list(articles.values()), facts=list(facts.values())), excluded

    def disclose_old_id(self, row: dict, live: set[str], withholds: bool) -> bool:
        return (not withholds and row['id'] not in live and self.applicable(row) is True
                and ('world' not in row['scope'] or self.relation(row, self.lineage) in ('same', 'inherited')))

    def disclose_old_body(self, record: dict, allowed_facts: set[str], unsafe, size: int) -> bool:
        return (size <= MAX_ARCHIVE_RECORD_BYTES and not unsafe(record)
                and (record['kind'] == 'fact' or check.cited_facts(record) <= allowed_facts))

    def disclose_old_source(self, row: dict, source: str, public_sources: set[str]) -> bool:
        if source not in public_sources or self.applicable(row) is not True:
            return False
        if self.lineage is None or self.world is None:
            return False
        return (check._labels(source, self.snapshot.provenance).get('world') == self.world
                and self.evidence([self.snapshot.provenance['frames'][source]],
                                  self.lineage, self.snapshot) is True)

    def disclose_terminal_pointer(self, old: dict, terminal: dict, public: dict[str, dict],
                                  live: set[str]) -> bool:
        identity = check.owner(terminal)
        return (self.disclose_old_id(old, live, False) and old['record'] == terminal['record']
                and identity in public and public[identity].get('revision', identity) == terminal['id'])

    def _disposition(self, row: dict) -> str | None:
        if self.withdrawn(row, self.lineage) is True:
            return 'corrected' if row.get('superseded_reason') == 'corrected' else 'retracted'
        if any(self.applicable(child) is True and self.transition(row, child, self.lineage) is True
               for child in (self.snapshot.rows[i] for i in row.get('superseded_by', ()))):
            return row.get('superseded_reason', 'restated')
        if self.visible_end(row, self.lineage, self.snapshot):
            return 'ended'
        return None

    def support(self) -> temporal.Resolver:
        resolver = temporal.Resolver(self, self.internal, self.lineage, self.context, world=self.world,
                                     contested=temporal.contested_ids(self.internal))
        resolver.certify_full_graph()
        return resolver

    def public_history(self, delivered: dict, public: dict[str, dict], resolver: temporal.Resolver) -> tuple[dict, dict]:
        history = _empty_history()
        rows = self.snapshot.rows
        live = {row['id'] for row, _ in self.internal.values()}
        public_ids = {row.get('revision', identity) for identity, row in public.items()}
        terminal_paths = {}

        def follow(identity: str) -> tuple[set[str], str, str]:
            if identity in terminal_paths:
                return terminal_paths[identity]
            old = rows[identity]
            reason, premise, by = 'restated', 'ok', set()
            if identity in live:
                if identity in public_ids:
                    by.add(identity)
                else:
                    premise = 'stale'
            else:
                paths = [(rows[i], self.transition(old, rows[i], self.lineage))
                         for i in old.get('superseded_by', ())
                         if self.applicable(rows[i]) is not False]
                if not paths:
                    premise = 'stale'
                for successor, applies in paths:
                    if applies is False:
                        continue
                    if applies is None or self.applicable(successor) is not True:
                        premise = max(premise, 'uncertain', key=temporal.PREMISE_ORDER.get)
                        continue
                    endpoints, later_reason, later_premise = follow(successor['id'])
                    by.update(endpoints)
                    reason = max(reason, later_reason, _reason(old), key=REASON_ORDER.get)
                    premise = max(premise, resolver.hop(old, successor), later_premise,
                                  key=temporal.PREMISE_ORDER.get)
                if not by:
                    premise = 'stale'
            terminal_paths[identity] = by, reason, premise
            return terminal_paths[identity]

        historical = {}
        for identity, row in sorted(rows.items()):
            if not self.disclose_old_id(row, live, False) or not (disposition := self._disposition(row)):
                continue
            by, reason, premise = follow(identity)
            successors = sorted({check.owner(rows[i]) for i in by
                                 if self.disclose_terminal_pointer(row, rows[i], public, live)})
            if successors:
                if row['record'] == 'article':
                    reason, premise = 'restated', 'uncertain'
                history['replaced'][identity] = dict(reason=reason, by=successors, premise=premise)
            elif check.owner(row) not in public:
                if disposition == 'ended' or (disposition == 'changed' and self.visible_end(row, self.lineage, self.snapshot)):
                    history['ended'].append(check.owner(row))
                elif disposition in ('retracted', 'corrected'):
                    history['retracted'].append(check.owner(row))
            historical[identity] = (row, disposition, successors)
        for key in ('ended', 'retracted'):
            history[key] = sorted(set(history[key]))
        # Article slugs can have several historical revisions; terminal states are disjoint.
        history['ended'] = sorted(set(history['ended']) - set(history['retracted']))
        return history, self._archive(delivered, public, historical, history)

    def _archive(self, delivered: dict, public: dict, historical: dict, history: dict) -> dict:
        snap = self.snapshot
        public_facts = {row['id'] for row in delivered['facts'] if not row['unverified_branch']}
        current_sources = {row['id']: row['citation_source_ids'] for row in delivered['facts']
                           if row['id'] in public_facts}
        entries = {}
        for identity, (row, disposition, successors) in historical.items():
            certificate = history['replaced'].get(identity, {}).get('premise')
            # A substantive successor cannot by itself independently disclose the old citation.
            shared_sources = {source for fact_id, frames in current_sources.items()
                              if certificate == 'ok' or fact_id not in successors for source in frames}
            scope = dict(row['scope'])
            if 'world' in scope:
                scope['world'] = None
            fact = row['record'] == 'fact'
            if fact:
                fields = ('statement_kind', 'text', 'subject', 'when', 'state_key')
                citations = set(row['citations'])
            else:
                fields = ('title', 'lead', 'body')
                citations = {frame for fid in check.cited_facts(row)
                             for frame in snap.rows[fid]['citations']
                             if self.disclose_old_source(snap.rows[fid], frame, shared_sources)}
            sources = [dict(source_id=frame, clickable=False) for frame in sorted(citations)
                       if self.disclose_old_source(row, frame, shared_sources)]
            observed = dict(row['seen' if fact else 'last_confirmed'])
            if any(snap.provenance['frames'][source['source_id']] == observed for source in sources):
                decorated = snap.decorate_position(observed)
                if 'clock_label' in decorated:
                    observed['clock_label'] = decorated['clock_label']
            entries[identity] = dict(id=identity, kind=row['record'], scope=scope,
                                     branch_relation=self.relation(row, self.lineage), tags=sorted(row['tags']),
                                     observed=observed, disposition=disposition, successor_ids=successors,
                                     sources=sources, **{field: row[field] for field in fields if field in row})

        labels = {label for session in snap.provenance['sessions'].values()
                  for label in (session['world'], session['lineage'], session['name']) if label}
        internal_ids = set(snap.rows) | {check.owner(row) for row in snap.rows.values()}
        named_history = set(history['replaced']) | set(history['ended']) | set(history['retracted'])
        while entries:
            permitted = named_history | set(public) | {row.get('revision', row['id']) for row in public.values()} | set(entries)
            unsafe = _unsafe_strings(internal_ids - permitted | labels)
            allowed_facts = public_facts | {i for i, row in entries.items() if row['kind'] == 'fact'}
            probe = copy.deepcopy(dict(delivered, archive={'records': list(entries.values())}))
            _alias_sessions(probe, snap)
            checked = {record['id']: record for record in probe['archive']['records']}
            rejected = {i for i, record in entries.items()
                        if not self.disclose_old_body(record, allowed_facts, unsafe, _archive_size(checked[i]))}
            if not rejected:
                break
            for identity in rejected:
                del entries[identity]
        return {'records': [entries[identity] for identity in sorted(entries)]}

    def knowledge(self) -> tuple[dict, int]:
        coverage = self.coverage(self.version)
        if coverage is None:
            if self.snapshot.rows:
                raise KnowledgeError(f'{self.version}: records without a coverage stamp')
            return empty(), 0
        records, excluded = self.eligible()
        version = self.version
        return dict(empty(), version=version, commit=tag_commit(self.repo.path, version),
                    repository_id=tag_commit(self.repo.path, 'v0'), coverage=coverage, **records), excluded


def _archive_size(record: dict) -> int:
    return len(canonical(record, sort_keys=True).encode('utf-8'))


def _unsafe_strings(private: set[str]):
    pattern = re.compile(r'(?<![a-z0-9@-])(?:' + '|'.join(map(re.escape, sorted(private))) +
                         r')(?![a-z0-9@-])', re.IGNORECASE | re.ASCII) if private else None

    def unsafe(value) -> bool:
        if pattern is None:
            return False
        if isinstance(value, str):
            return pattern.search(value) is not None
        if isinstance(value, list):
            return any(unsafe(item) for item in value)
        if isinstance(value, dict):
            return any(unsafe(item) for field, item in value.items()
                       if field in ('text', 'title', 'lead', 'subject', 'when', 'state_key', 'anchor_display',
                                    'body', 'tags', 'scope', 'facts', 'clock_label')
                       or field not in ('id', 'kind', 'branch_relation', 'disposition',
                                        'successor_ids', 'sources', 'statement_kind', 'world', 'game', 'session', 'actor', 'order'))
        return False

    return unsafe


def _public_record(row: dict, relation: str | None, facts: dict, snapshot: _Snapshot) -> dict:
    scope = dict(row['scope'])
    if 'world' in scope:
        scope['world'] = None
    article = row['record'] == 'article'
    fields = ('title', 'lead', 'body') if article else (
        'statement_kind', 'state_key', 'anchor', 'depiction_source_id', 'text', 'subject', 'when')
    value = {key: row[key] for key in fields if key in row}
    value.update(id=check.owner(row), scope=scope, branch_relation=relation, tags=sorted(row['tags']),
                 links=[dict(rel=link['rel'], target=link['target']) for link in row['links']
                        if link['rel'] != 'derived_from_history'],
                 unverified_branch=relation == 'unknown')
    if article:
        cited = [facts[i] for i in check.cited_facts(row)]
        value.update(revision=row['id'], last_confirmed=snapshot.decorate_position(row['last_confirmed']),
                     unverified_branch=value['unverified_branch'] or any(f['unverified_branch'] for f in cited))
    else:
        value.update(citation_source_ids=sorted(row['citations']), seen=snapshot.decorate_position(row['seen']))
    return value


def _project(eligible: dict, draw_record: dict, *, withholds: bool, target: _TargetView | None = None) -> dict:
    if target is None and not withholds and not any(unit['withheld'] for unit in draw_record['units']):
        return copy.deepcopy(eligible)
    resolver = target.support() if target is not None else None
    delivered = _subset(eligible, draw_record)
    records = delivered['articles'] + delivered['facts']
    public = {r['id']: r for r in records}
    eligible_rows = eligible['articles'] + eligible['facts']
    eligible_by_id = {row['id']: row for row in eligible_rows}
    delivered_by_key: dict[str, list[str]] = defaultdict(list)
    for fact in delivered['facts']:
        if 'state_key' in fact:
            delivered_by_key[fact['state_key']].append(fact['id'])

    # Classify before withholding, then rebuild the public graph without its hidden peers.
    full_links = {(row['id'], lk['rel'], lk['target']) for row in eligible_rows for lk in row['links']
                  if lk['target'] in eligible_by_id and lk['target'] != row['id']}
    _, conflicts = _classified(eligible_rows, full_links)
    full_contested = {identity for identity, peers in conflicts.items() if peers}
    full_contested.update(a['id'] for a in eligible['articles'] if check.cited_facts(a) & full_contested)

    kept_links = {row['id']: sorted(
        ({'rel': lk['rel'], 'target': lk['target']} for lk in row['links']
         if lk['rel'] != 'derived_from_history' and lk['target'] != row['id']
         and (lk['target'] in public or (lk['rel'] == 'depends_on' and lk['target'] in delivered_by_key
                                        and lk['target'] != row.get('state_key')))),
         key=lambda lk: (lk['rel'], lk['target'])) for row in records}
    graph_links = {(identity, lk['rel'], lk['target']) for identity, links in kept_links.items()
                   for lk in links if lk['target'] in public}
    shadowed, contradicted = _classified(records, graph_links)
    contested = {identity for identity, peers in contradicted.items() if peers}
    contested.update(a['id'] for a in delivered['articles'] if check.cited_facts(a) & contested)

    if resolver is not None:
        original = {identity: row for identity, (row, _) in target.internal.items()}
        stale_by_id, review, _ = temporal.review(resolver, original)
        if not withholds:
            delivered['history'], delivered['archive'] = target.public_history(delivered, public, resolver)
    else:
        stale_by_id = {row['id']: row['stale_citations'] for row in eligible_rows}
        review = {row['id'] for row in eligible_rows if row['needs_review']}
    if withholds:
        delivered['history'] = _empty_history()
        delivered['archive'] = {'records': []}
    history = delivered['history']
    named_history = set(history['replaced']) | set(history['ended']) | set(history['retracted'])
    review.update(full_contested - contested)
    _scrub_projection(delivered, eligible, target)

    for fact in delivered['facts']:
        if 'anchor' in fact:
            anchor = fact['anchor']
            if target is not None:
                fact['anchor_display'] = target._anchor_display(anchor, delivered['facts'], delivered['archive'])
            else:
                candidates = [r for r in delivered['facts'] if r.get('state_key') == anchor and r.get('subject')]
                fact['anchor_display'] = (max(candidates, key=lambda r: (r['seen']['order'], r['id']))['subject']
                                          if candidates else anchor.replace('-', ' '))

    # Emit backlinks: depends_on state_key targets attach backlinks to every delivered reading carrying that key.
    backlink_tuples: set[tuple[str, str, str]] = set()
    for row in records:
        row['links'] = kept_links[row['id']]
        for link in row['links']:
            rel, dst = link['rel'], link['target']
            if rel == 'depends_on' and dst in delivered_by_key:
                for fid in delivered_by_key[dst]:
                    backlink_tuples.add((row['id'], rel, fid))
            else:
                backlink_tuples.add((row['id'], rel, dst))
    backlinks: dict[str, list[dict]] = defaultdict(list)
    for source, rel, destination in sorted(backlink_tuples):
        backlinks[destination].append(dict(rel=rel, source=source))

    citing: dict[str, list[str]] = defaultdict(list)
    for article in delivered['articles']:
        for fact in check.cited_facts(article):
            citing[fact].append(article['id'])

    for row in records:
        identity = row['id']
        row.update(lifecycle_state='contested' if identity in contested else 'active',
                   needs_review=identity in review,
                   stale_citations=sorted(set(stale_by_id.get(identity, ())) & named_history),
                   backlinks=backlinks[identity], shadowed_by=sorted(shadowed[identity]),
                   contradicted_by=sorted(contradicted[identity]))
        if 'body' not in row:
            row['cited_by_articles'] = sorted(citing[identity])
    return delivered


def _scrub_projection(delivered: dict, eligible: dict, target: _TargetView | None) -> None:
    """Keep indirect references through authored display fields inside disclosure."""
    def identities(document: dict) -> set[str]:
        history = document['history']
        return ({i for row in document['facts'] + document['articles']
                 for i in (row['id'], row.get('revision', row['id']))}
                | {row['id'] for row in document['archive']['records']}
                | set(history['replaced']) | set(history['ended']) | set(history['retracted']))

    known = identities(eligible)
    private_labels = set()
    if target is not None:
        known.update(target.snapshot.rows)
        known.update(check.owner(row) for row in target.snapshot.rows.values())
        for session in target.snapshot.provenance['sessions'].values():
            private_labels.update(value for value in (session['name'], session['world'], session['lineage']) if value)
    unsafe = _unsafe_strings((known - identities(delivered)) | private_labels)
    for row in delivered['articles'] + delivered['facts']:
        for field in ('title', 'lead', 'text'):
            if field in row and unsafe(row[field]):
                row[field] = row['id'].replace('-', ' ') if field == 'title' else 'Details unavailable.'
        for field in ('subject', 'when'):
            if field in row and unsafe(row[field]):
                del row[field]
        row['tags'] = [tag for tag in row['tags'] if not unsafe(tag)]
        for claim in row.get('body', ()):
            if unsafe(claim['text']):
                claim['text'] = 'Details unavailable.'
        position = row.get('seen', row.get('last_confirmed'))
        for field in ('clock_label', 'prior_clock'):
            if field in position and unsafe(position[field]):
                del position[field]
    delivered['frame_clocks'] = {frame: label for frame, label in delivered['frame_clocks'].items()
                                 if not unsafe(label)}


def _alias_sessions(delivered: dict, snapshot: _Snapshot, assigned: dict[str, str] | None = None) -> dict[str, str]:
    positions = [a['last_confirmed'] for a in delivered['articles']] + [f['seen'] for f in delivered['facts']]
    coverage = delivered['coverage']
    archived = [row['observed'] for row in delivered['archive']['records']]
    current = {p['session'] for p in positions}
    if coverage is not None:
        current.add(coverage['session'])
    names = current | {p['session'] for p in archived}
    first = {}
    for position in snapshot.provenance['frames'].values():
        name = position['session']
        order = tuple(position['order'])
        if name in names and (name not in first or order < first[name]):
            first[name] = order
    aliases = {name: alias for alias, name in (assigned or {}).items()}
    for group in (current, names - current):
        remaining = sorted(group - aliases.keys(), key=lambda name: (name not in first, first.get(name), name))
        aliases.update({name: f's{index:02d}' for index, name in enumerate(remaining, len(aliases) + 1)})
    for position in positions + archived:
        position['session'] = aliases[position['session']]
    if coverage is not None:
        coverage['session'] = aliases[coverage['session']]
    return {alias: name for name, alias in aliases.items()}


def _target(repository: Path | Repository, version: str, world: str | None,
            lineage: str | None, context: dict | None) -> _TargetView:
    world, lineage, context = target_labels(world, lineage, context)
    repo = repository if isinstance(repository, Repository) else Repository(repository.parent, repository.name)
    return _TargetView(repo, version, world, lineage, context)


def published(repository: Path | Repository, version: str, *, world: str | None = None,
              lineage: str | None = None, context: dict | None = None) -> dict:
    target = _target(repository, version, world, lineage, context)
    eligible, _ = target.knowledge()
    delivered = _project(eligible, _draw_record(eligible, None), withholds=False, target=target)
    _alias_sessions(delivered, target.snapshot)
    _validate_delivery(delivered)
    return delivered


def export(package: Path, knowledge: dict | Path | Repository, seed: int | None = None, *,
           study: Path | None = None, start_index: int | None = None, version: str | None = None,
           world: str | None = None, lineage: str | None = None, context: dict | None = None,
           commit: str | None = None) -> dict:
    """Freeze a tagged repository view or an already public knowledge file (including the empty file)."""
    world, lineage, context = target_labels(world, lineage, context)
    target, excluded = None, 0
    if isinstance(knowledge, dict):
        _validate_delivery(knowledge)
    else:
        if version is None:
            raise ValueError('exporting a repository requires a version')
        target = _target(knowledge, version, world, lineage, context)
        knowledge, excluded = target.knowledge()
        commit = knowledge['commit']

    if study is not None:
        if seed is not None or start_index is None:
            raise ValueError('study draw needs start index and excludes withhold seed')
        record = study_record(knowledge, study, start_index, commit=commit, world=world)
    else:
        if start_index is not None:
            raise ValueError('start index needs study draw')
        record = _draw_record(knowledge, seed)

    delivered = _project(knowledge, record, withholds=seed is not None or study is not None, target=target)
    full = knowledge
    aliases = {}
    if target is not None:
        aliases = _alias_sessions(delivered, target.snapshot)
        full = _project(knowledge, _draw_record(knowledge, None), withholds=False, target=target)
        # The private map resolves both files. Private-only sessions get aliases after the public ones.
        aliases = _alias_sessions(full, target.snapshot, aliases)
    _validate_delivery(delivered)
    _validate_delivery(full)

    package.mkdir(parents=True, exist_ok=True)
    (package / 'private').mkdir(exist_ok=True)

    def write(name: str, value: dict) -> str:
        data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
        with (package / name).open('xb') as stream:
            stream.write(data)
        return hashlib.sha256(data).hexdigest()

    delivered_sha256 = write('delivered-knowledge.json', delivered)
    selection = dict(world=world, lineage=lineage, context=context, session_aliases=aliases,
                     excluded_unknown_axis=excluded, delivered_sha256=delivered_sha256)
    return {'delivered-knowledge.json': delivered_sha256,
            'private/knowledge-full.json': write('private/knowledge-full.json', dict(full, selection=selection)),
            'private/units.json': write('private/units.json', record)}


def _context_arguments(values: list[str]) -> dict:
    context = {}
    for pair in values:
        key, separator, value = pair.partition('=')
        if not separator or key in context:
            raise ValueError('--context needs a distinct KEY=VALUE for each axis')
        context[key] = value
    return context


def main(argv=None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--world', type=world_label)
    parser.add_argument('--lineage')
    parser.add_argument('--context', action='append', default=[], metavar='KEY=VALUE')

    def target(args) -> dict:
        try:
            world, lineage, context = target_labels(args.world, args.lineage, _context_arguments(args.context))
        except ValueError as exc:
            parser.error(str(exc))
        return dict(world=world, lineage=lineage, context=context)

    if argv and argv[0] == 'draw-study':
        parser.add_argument('repository', type=Path)
        parser.add_argument('--version', required=True)
        parser.add_argument('--starts', type=int, required=True)
        parser.add_argument('--blocks', nargs='+', required=True)
        parser.add_argument('--seed', type=int, required=True)
        parser.add_argument('--placebo', nargs='*', default=[])
        parser.add_argument('--out', type=Path, required=True)
        args = parser.parse_args(argv[1:])
        value = study_draw(published(args.repository, args.version, **target(args)), args.starts, args.blocks,
                           args.seed, args.placebo, commit=tag_commit(args.repository, args.version), world=args.world)
        with args.out.open('x') as stream:
            stream.write(json.dumps(value, sort_keys=True, indent=2) + '\n')
        return
    parser.add_argument('repository', type=Path, nargs='?')
    parser.add_argument('--version')
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--withhold-seed', type=int)
    parser.add_argument('--empty', action='store_true')
    parser.add_argument('--study-draw', type=Path)
    parser.add_argument('--start-index', type=int)
    args = parser.parse_args(argv)
    if args.empty:
        if args.repository or args.version or args.withhold_seed is not None or args.study_draw or args.start_index is not None:
            parser.error('--empty takes no repository, version or draw')
        value = empty()
    else:
        if args.repository is None or args.version is None:
            parser.error('Select repository and --version, or --empty')
        value = args.repository
    print(json.dumps(export(args.package, value, args.withhold_seed, study=args.study_draw, start_index=args.start_index,
                            version=args.version, **target(args)), sort_keys=True))


if __name__ == '__main__':
    main()
