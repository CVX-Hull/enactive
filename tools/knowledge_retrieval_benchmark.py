#!/usr/bin/env python3
"""Offline retrieval benchmark for Wave 3 (#936) and #1046/#1023 on sealed delivered knowledge. Read-only, `$0`.

  python tools/knowledge_retrieval_benchmark.py [--evidence DIR] [--repeat N] [--porter2] [--json | --markdown]

Outputs `knowledge-retrieval-benchmark/2`. In addition to replaying the 30 #924 queries (20 on `#896-b v91`,
10 on `#889 v17`) and the two live `#896-b` queries (`A01 v3`, `A03 v38`), it evaluates the four pinned `#998`
diagnostic probes (`PROBES_998`: `start-time`, `fire-ring`, `rv-door`, `crafting-filter`) on sealed `#998 v97`
and read-only tag-exported `#998 v101`.

- `prod_bm25`: production BM25 scores on the projected records, ordered without graph expansion.
- `bm25_1hop`: the same scores with production one-hop expansion through claim citations and title-resolved links.
- `bm25_1hop_skip`: the identical order walked with the rank-order coverage skip: a fact that an article already
  kept cites is skipped, and the walk stops at 10 records.

In the sealed delivered-knowledge/2 projection, the old ID stands in for the slug, links resolve by article title,
and the old type becomes a tag to keep its weight of two. Every sealed `/2` and `/3` projection to the current
reader shape lives in `harness.historical.benchmark_knowledge`, which names each synthesized field apart from the
sealed record; this tool never stamps an old shape as the current schema.

The paired coverage-skip comparison runs on the labelled direct-answer subset in DIRECT_ANSWERS: explicit questions,
separate from the 30 #924 queries. Each label names gold facts and a detail string; the script checks that the
question's terms include the detail's words, that the detail is in every gold fact's text and in no citing
article's prose (`lead` and `body[*].text`), and that the skip suppresses at least one gold fact, so a label whose
premise is false stops the run. Read counting is in `reads_to_answer`. The Gate 9 decision keeps the skip only if
it raises distinct records reached in the top 10, lowers neither direct-answer fact Recall@5 nor fact MRR@5, and
adds no `player_knowledge_read` call counted over either the top 5 or the top 10.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import copy
from dataclasses import dataclass
import hashlib
import json
import math
import re
from pathlib import Path
import sqlite3
import statistics
import sys
import time
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ''):
    sys.path.insert(0, str(ROOT))

from harness.historical.benchmark_knowledge import (  # noqa: E402
    project_delivered_v2,
    project_delivered_v3,
    project_delivered_v4,
)
from harness.jsonio import canonical  # noqa: E402
from harness.player import knowledge as production  # noqa: E402

LIMIT = production.QUERY_LIMIT
CUT = 5
METHODS = ('prod_bm25', 'bm25_1hop', 'bm25_1hop_skip')
PORTER2 = 'bm25_1hop_porter2'
FOLDING_PAIRS = (('zombie', 'zombies'), ('speed', 'speeds'), ('focus', 'focused'),
                 ('spring', 'springs'), ('bleed', 'bleeding'))
CORPORA = {
    'v91': 'seven-day-896-b-admission-10/run/curator-runner/delivered/v91.json',
    'v17': 'live-validation-run-889/run/curator-runner/delivered/v17.json',
    'v3': 'seven-day-896-b-admission-01/run/curator-runner/delivered/v3.json',
    'v38': 'seven-day-896-b-admission-03/run/curator-runner/delivered/v38.json',
}
CORPUS_NAMES = {'v91': '#896-b v91', 'v17': '#889 v17', 'v3': '#896-b A01 v3', 'v38': '#896-b A03 v38'}


@dataclass(frozen=True)
class Query:
    corpus: str
    label: str
    group: str
    text: str
    gold: tuple[str, ...]


# The #924 record's queries and gold articles, verbatim
# (docs/acceptance/2026-11-23-knowledge-retrieval-ablation-924.md).
QUERIES = (
    Query('v91', 'Q01', 'real_896b', 'food cooking roasting stick makeshift cooking tool campfire',
          ('article-basic-tools-groom40', 'article-brazier-fires-groom27', 'article-cattail-stalk-cooking-groom27',
           'article-fire-reliability-groom39')),
    Query('v91', 'Q02', 'real_896b', 'straw withered plants harvest tall grass grass straw',
          ('article-bed-construction-grass-a02', 'article-grass-yarn-sheets-groom39', 'article-storage-clothing-groom39')),
    Query('v91', 'Q03', 'direct', 'boil murky water filtration wood stove clean water',
          ('article-murky-filtration-a06', 'article-water-fire-toilet-a03', 'article-wood-stove-water-groom59')),
    Query('v91', 'Q04', 'direct', 'how to start fire bow drill tinder brazier',
          ('article-bow-fire-drill-groom27', 'article-brazier-fires-groom27')),
    Query('v91', 'Q05', 'direct', 'sleep in tent bed wait fatigue warmth',
          ('article-bed-construction-grass-a02', 'article-bed-wait-groom59', 'article-tent-sleep-corrected-a06')),
    Query('v91', 'Q06', 'direct', 'wooden spear pointy stick weapon melee reach', ('article-wooden-spear-pointy-a03',)),
    Query('v91', 'Q07', 'direct', 'foraging cattail stalks rhizome jelly seeds',
          ('article-cattail-foraging-raw-stalk-a07', 'article-cattail-jelly-seeds-groom48',
           'article-cattail-stalk-cooking-groom27')),
    Query('v91', 'Q08', 'direct', 'reading nearby books skill training light', ('article-books-reading-a06',)),
    Query('v91', 'Q09', 'direct', 'craft backpack improvised storage grass clothing',
          ('article-backpack-recipes-groom59', 'article-storage-clothing-groom39')),
    Query('v91', 'Q10', 'direct', 'butcher painted turtle meat snails gastropods',
          ('article-painted-turtle-butchery-a07', 'article-snails-gastropods-a07')),
    Query('v91', 'Q11', 'direct', 'ferns fiddleheads burdock cooked acorns wild vegetables',
          ('article-burdock-fire-out-a06', 'article-cooked-acorns-a07', 'article-fern-fiddleheads-groom59',
           'article-underbrush-wild-vegetables-a06-late')),
    Query('v91', 'Q12', 'direct', 'pickup nested liquid containers household water',
          ('article-household-pickup-groom48', 'article-household-water-groom59', 'article-pickup-storage-groom48')),
    Query('v91', 'Q13', 'multihop', 'safe indoor heat source to purify drinking supply without smoke',
          ('article-brazier-fires-groom27', 'article-craftable-braziers-a04', 'article-water-fire-toilet-a03',
           'article-wood-stove-water-groom59')),
    Query('v91', 'Q14', 'multihop', 'sewing needle cordage fiber to repair or craft gear',
          ('article-grass-yarn-sheets-groom39', 'article-needle-plant-string-groom17', 'article-storage-clothing-groom39')),
    Query('v91', 'Q15', 'multihop', 'batch crafting search filter resume interrupted recipe',
          ('article-crafting-selection-groom50', 'article-crafting-workflow-groom40', 'article-fire-reliability-groom39')),
    Query('v91', 'Q16', 'multihop', 'scouting overmap distance binoculars vehicle electronic doors',
          ('article-binoculars-flaregun-groom17', 'article-electronic-door-groom59', 'article-inspection-travel-groom40',
           'article-vehicle-inspection-groom17')),
    Query('v91', 'Q17', 'multihop', 'hydration vitamin morale warm tea juice',
          ('article-bee-balm-tea-consumed-a09', 'article-field-nutrition-groom59', 'article-fruit-juice-groom48')),
    Query('v91', 'Q18', 'multihop', 'window curtains line of sight monsters inside house',
          ('article-curtains-threats-groom48',)),
    Query('v91', 'Q19', 'multihop', 'river crossing deep water swimming hazard movement',
          ('article-salvage-movement-groom39', 'article-water-traversal')),
    Query('v91', 'Q20', 'multihop', 'eating raw forage versus cooked meal hunger calories',
          ('article-cattail-foraging-raw-stalk-a07', 'article-cattail-stalk-cooking-groom27',
           'article-food-consumption-raw-stalk-a07')),
    Query('v17', 'Q01', 'direct', 'wooden spear crafting pointy stick', ('article-wooden-spear-v3',)),
    Query('v17', 'Q02', 'direct', 'water treatment boiling clean water recipes', ('article-water-treatment-recipes-v5',)),
    Query('v17', 'Q03', 'direct', 'cotton patch bleeding emergency bandage treatment', ('article-emergency-patches',)),
    Query('v17', 'Q04', 'direct', 'brazier fire wait fuel cooking', ('article-brazier-fire-and-wait',)),
    Query('v17', 'Q05', 'direct', 'digging stick clay extraction', ('article-digging-stick', 'article-extracting-clay')),
    Query('v17', 'Q06', 'direct', 'hickory nuts foraging calories', ('article-hickory-nuts',)),
    Query('v17', 'Q07', 'direct', 'sleeping fatigue rest shelter', ('article-sleeping',)),
    Query('v17', 'Q08', 'direct', 'nearby items threats enemies V list',
          ('article-exploration-controls-v2', 'article-nearby-threats')),
    Query('v17', 'Q09', 'direct', 'wilderness scenario character creation survivor profession',
          ('article-creation-v2', 'article-survivor', 'article-wilderness-v2')),
    Query('v17', 'Q10', 'direct', 'ground stick salvage firewood', ('article-stick-salvage',)),
)
LIVE = (
    Query('v3', 'A01 v3', 'live', 'food cooking roasting stick makeshift cooking tool campfire', ()),
    Query('v38', 'A03 v38', 'live', 'straw withered plants harvest tall grass grass straw', ()),
)


@dataclass(frozen=True)
class DirectAnswer:
    corpus: str
    label: str
    topic: str
    text: str
    facts: tuple[str, ...]
    detail: str
    why: str


# Labelled by reading the sealed files: the detail is in each gold fact's text and in no citing article's prose.
# Each query is a question that asks for the detail, so every word of the detail but its number is a query term;
# `topic` names the #924 query whose gold article cites the fact, and `why` says what that article says instead.
# The 30 #924 queries stay unchanged for the overall ranking.
DIRECT_ANSWERS = (
    DirectAnswer('v91', 'long-pointy-stick-pierce', '#924 v91 Q06', 'what pierce damage does a long pointy stick do',
                 ('long-pointy-stick-recipe-reach-a03',), 'pierce 9',
                 'The long pointy stick fact lists pierce 9; the citing article gives only the spear\'s pierce 18.'),
    DirectAnswer('v91', 'cooked-wild-vegetables-kcal', '#924 v91 Q11', 'how many kcal do cooked wild vegetables give',
                 ('cooked-wild-vegetables-inspected-a06',), '34 kcal',
                 'The fact gives the cooked result\'s 34 kcal; the article gives only its 35% vitamin C.'),
    DirectAnswer('v17', 'cotton-patch-improvement', '#924 v17 Q03',
                 'what percent improvement does a cotton patch give on a bleeding wound',
                 ('cotton-patch-bleeding-treatment',), '50% improvement',
                 'The fact gives the menu\'s 50% improvement for a minor bleed; the article says only that one '
                 'patch reduced it.'),
    DirectAnswer('v17', 'desert-island-variants', '#924 v17 Q09',
                 'how many Desert Island variants does the Wilderness start location menu list',
                 ('wilderness-location-choices',), '5 variants',
                 'The fact gives Desert Island 5 variants and 13 random variants; the article gives only '
                 'Campground\'s four.'),
)


class Corpus:
    """A sealed delivered-knowledge/2 corpus, read through the production reader over its benchmark-only projection
    (`harness.historical.benchmark_knowledge`); the sealed records themselves are kept apart, unchanged."""

    def __init__(self, name: str, value: dict, where: str = 'delivered knowledge'):
        self.derived, self.records = project_delivered_v2(value, where)
        self.name = name
        self.version = value['version']
        self.article_count = len(value['articles'])
        self.fact_count = len(value['facts'])
        self.position = {r['id']: i for i, r in enumerate(self.records)}
        self.article = [('body' in r) for r in self.records]
        self.links, self.unresolved_links = self.derived.links, self.derived.unresolved_links
        self.knowledge = self.derived.knowledge(where)
        self.neighbours = self.knowledge._neighbours
        self.cites = [frozenset(self.position[f] for claim in r.get('body', ()) for f in claim['facts'])
                      for r in self.records]
        self.citing = [[self.position[slug] for slug in r.get('cited_by_articles', ())]
                       for r in self.knowledge.records]

    @classmethod
    def load(cls, name: str, path: Path) -> 'Corpus':
        return cls(name, json.loads(path.read_text()), str(path))

    def bm25(self, query: str) -> list[float]:
        return self.knowledge._bm25(query)

    def ordered(self, scores: list[float]) -> list[int]:
        return [i for _, i in sorted((-s, i) for i, s in enumerate(scores) if s > 0)]

    def walk(self, order: list[int], skip: bool) -> list[int]:
        if not skip:
            return order[:LIMIT]
        kept: list[int] = []
        covered: set[int] = set()
        for i in order:
            if len(kept) == LIMIT:
                break
            if not self.article[i] and i in covered:
                continue
            kept.append(i)
            covered |= self.cites[i]
        return kept

    def rank(self, method: str, query: str) -> list[int]:
        if method == 'prod_bm25':
            return self.ordered(self.bm25(query))[:LIMIT]
        order = self.ordered(self.knowledge._one_hop(query))
        return self.walk(order, skip=method == 'bm25_1hop_skip')

    def query(self, method: str, query: str) -> list[dict]:
        """The full result a player would receive, deep-copied as the production reader does; used for timing."""
        return [copy.deepcopy(self.records[i]) for i in self.rank(method, query)]

    def ids(self, positions: list[int]) -> list[str]:
        return [self.records[i]['id'] for i in positions]

    def prose(self, article: int) -> str:
        record = self.records[article]
        return ' '.join([record['lead'], *(claim['text'] for claim in record['body'])])


# Metrics. Ranks are 1-based positions in the mixed list of articles and facts.

def hit(corpus: Corpus, top: list[int], gold: tuple[str, ...]) -> float:
    """1 when a gold article or a fact a gold article cites is in the top CUT, as the #924 record scored it."""
    wanted = {corpus.position[g] for g in gold}
    wanted |= {f for g in wanted for f in corpus.cites[g]}
    return float(any(i in wanted for i in top[:CUT]))


def recall(corpus: Corpus, top: list[int], gold: tuple[str, ...]) -> float:
    wanted = {corpus.position[g] for g in gold}
    return len(wanted & set(top[:CUT])) / len(wanted)


def reciprocal_rank(corpus: Corpus, top: list[int], gold: tuple[str, ...]) -> float:
    wanted = {corpus.position[g] for g in gold}
    return next((1 / (rank + 1) for rank, i in enumerate(top[:CUT]) if i in wanted), 0.0)


def first_rank(corpus: Corpus, top: list[int], gold: tuple[str, ...]) -> int | None:
    wanted = {corpus.position[g] for g in gold}
    return next((rank + 1 for rank, i in enumerate(top[:CUT]) if i in wanted), None)


def reached(corpus: Corpus, top: list[int]) -> int:
    """Distinct records a result reaches: each returned record and every fact a returned article cites."""
    found = set(top[:LIMIT])
    for i in top[:LIMIT]:
        found |= corpus.cites[i]
    return len(found)


def reads_to_answer(corpus: Corpus, top: list[int], facts: tuple[str, ...], cut: int) -> int | None:
    """`player_knowledge_read` calls after the query to hold a gold fact's record, looking at the first `cut` results.

    0 when a gold fact is itself among them; 1 when it is not but an article among them cites it (the player reads
    the fact ID in that article's `body[*].facts` and calls `player_knowledge_read` once); None (unreached) when
    neither holds, because the query alone gives no ID to read. Unreached ranks worse than any count.
    """
    wanted = {corpus.position[f] for f in facts}
    shown = top[:cut]
    if wanted & set(shown):
        return 0
    if any(corpus.cites[i] & wanted for i in shown):
        return 1
    return None


def percentile(samples: list[float], fraction: float) -> float:
    ordered = sorted(samples)
    return ordered[min(len(ordered) - 1, math.ceil(fraction * len(ordered)) - 1)]


def timing(corpus: Corpus, method: str, queries: list[str], repeat: int) -> dict:
    samples = []
    for _ in range(repeat):
        for text in queries:
            start = time.perf_counter()
            corpus.query(method, text)
            samples.append((time.perf_counter() - start) * 1000)
    return dict(avg_ms=round(statistics.fmean(samples), 3), p95_ms=round(percentile(samples, 0.95), 3),
                samples=len(samples))


def folding_pairs(porter2=None) -> list[dict]:
    rows = []
    for pair in FOLDING_PAIRS:
        old = [production._fold(word) for word in pair]
        new = [porter2(word) for word in pair] if porter2 is not None else None
        rows.append(dict(words=list(pair), original=old, original_conflates=old[0] == old[1],
                         porter2=new, porter2_conflates=None if new is None else new[0] == new[1]))
    return rows


def query_envelopes(corpus: Corpus, query: str) -> tuple[dict, dict]:
    scores = corpus.bm25(query)
    order = corpus.ordered(corpus.knowledge._one_hop(query, scores))[:LIMIT]
    # Use identical ranking for both envelopes so the measurement isolates serialization.
    full = dict(schema='player-knowledge/2', version=corpus.version, grants_authority=False,
                identity=query, resolution='query', resolved_from=None,
                records=[copy.deepcopy(corpus.records[i]) for i in order])
    compact = corpus.knowledge._query_result(
        query, [production._hit(corpus.knowledge.records[i], 'match' if scores[i] > 0 else 'hop') for i in order])
    return full, compact


def compact_serialization(corpus: Corpus, queries: list[Query], repeat: int) -> dict:
    rows = [dict(label=q.label) for q in queries]
    variants = list(zip(*(query_envelopes(corpus, q.text) for q in queries)))
    measurements = {}
    for name, envelopes in zip(('full', 'compact'), variants):
        sizes = [len(canonical(envelope).encode('utf-8')) for envelope in envelopes]
        for row, size in zip(rows, sizes):
            row[f'{name}_bytes'] = size
        samples = []
        for _ in range(repeat):
            for envelope in envelopes:
                start = time.perf_counter()
                canonical(envelope).encode('utf-8')
                samples.append((time.perf_counter() - start) * 1000)
        measurements[name] = dict(total_bytes=sum(sizes), median_bytes=statistics.median(sizes),
                                  max_bytes=max(sizes), avg_ms=round(statistics.fmean(samples), 4),
                                  p95_ms=round(percentile(samples, 0.95), 4), samples=len(samples))
    return dict(corpus=corpus.name, queries=len(queries), rows=rows, **measurements)


# Evaluation.

def check_label(corpus: Corpus, label: DirectAnswer) -> None:
    """Stop when a label's premise is false: the query asks for the detail, which is in each gold fact and in no
    citing article's prose."""
    detail = label.detail.casefold()
    asked = {t for t in production.terms_of(label.detail) if not re.fullmatch(r'\d+(?:\.\d+)?', t)}
    if not asked or not asked <= set(production.terms_of(label.text)):
        raise ValueError(f'{label.label}: the query does not ask for {label.detail!r}')
    for fact in label.facts:
        i = corpus.position.get(fact)
        if i is None or corpus.article[i]:
            raise ValueError(f'{label.label}: {fact} is not a delivered fact')
        if detail not in corpus.records[i]['text'].casefold():
            raise ValueError(f'{label.label}: {label.detail!r} is not in {fact}')
        if not corpus.citing[i]:
            raise ValueError(f'{label.label}: no article cites {fact}')
        for article in corpus.citing[i]:
            if detail in corpus.prose(article).casefold():
                raise ValueError(f'{label.label}: {corpus.records[article]["id"]} prose states {label.detail!r}')


def retrieval(corpus: Corpus, queries: list[Query], repeat: int, methods: tuple[str, ...] = METHODS) -> dict:
    rows, summary = [], {}
    for method in methods:
        tops = [corpus.rank(method, q.text) for q in queries]
        summary[method] = dict(
            hit_at_5=round(statistics.fmean(hit(corpus, t, q.gold) for t, q in zip(tops, queries)), 3),
            article_recall_at_5=round(statistics.fmean(recall(corpus, t, q.gold) for t, q in zip(tops, queries)), 3),
            article_mrr_at_5=round(statistics.fmean(reciprocal_rank(corpus, t, q.gold) for t, q in zip(tops, queries)), 3),
            reached_at_10=round(statistics.fmean(reached(corpus, t) for t in tops), 2),
            **timing(corpus, method, [q.text for q in queries], repeat))
    for q in queries:
        rows.append(dict(label=q.label, group=q.group, query=q.text, gold=list(q.gold),
                         ranks={m: first_rank(corpus, corpus.rank(m, q.text), q.gold) for m in methods},
                         top5={m: corpus.ids(corpus.rank(m, q.text)[:CUT]) for m in methods}))
    return dict(corpus=corpus.name, articles=corpus.article_count,
                facts=corpus.fact_count, edges=sum(map(len, corpus.neighbours)) // 2,
                queries=len(queries), methods=summary, rows=rows)


def direct_answer_arm(corpus: Corpus, label: DirectAnswer, method: str) -> dict:
    top = corpus.rank(method, label.text)
    wanted = {corpus.position[f] for f in label.facts}
    rank = next((r + 1 for r, i in enumerate(top) if i in wanted), None)
    return dict(reached_at_10=reached(corpus, top),
                fact_recall_at_5=len(wanted & set(top[:CUT])) / len(wanted),
                fact_mrr_at_5=1 / rank if rank is not None and rank <= CUT else 0.0,
                fact_rank_at_10=rank, reads_at_5=reads_to_answer(corpus, top, label.facts, CUT),
                reads_at_10=reads_to_answer(corpus, top, label.facts, LIMIT))


def paired_skip(corpora: dict[str, Corpus], labels: tuple[DirectAnswer, ...] = DIRECT_ANSWERS) -> dict:
    if not labels:
        raise ValueError('the direct-answer subset is empty')
    rows = []
    for label in labels:
        corpus = corpora[label.corpus]
        check_label(corpus, label)
        off, on = (direct_answer_arm(corpus, label, m) for m in ('bm25_1hop', 'bm25_1hop_skip'))
        suppressed = off['fact_rank_at_10'] is not None and on['fact_rank_at_10'] is None
        rows.append(dict(corpus=label.corpus, label=label.label, topic=label.topic, query=label.text,
                         facts=list(label.facts), detail=label.detail, why=label.why, suppressed=suppressed,
                         no_skip=off, skip=on))
    if not any(r['suppressed'] for r in rows):
        raise ValueError('no direct-answer query has a gold fact that the skip suppresses')

    def arm(name: str) -> dict:
        values = [r[name] for r in rows]
        unreached = {cut: sum(v[f'reads_at_{cut}'] is None for v in values) for cut in (CUT, LIMIT)}
        return dict(reached_at_10=round(statistics.fmean(v['reached_at_10'] for v in values), 2),
                    fact_recall_at_5=round(statistics.fmean(v['fact_recall_at_5'] for v in values), 3),
                    fact_mrr_at_5=round(statistics.fmean(v['fact_mrr_at_5'] for v in values), 3),
                    reads_at_5=sum(v['reads_at_5'] or 0 for v in values), unreached_at_5=unreached[CUT],
                    reads_at_10=sum(v['reads_at_10'] or 0 for v in values), unreached_at_10=unreached[LIMIT])

    off, on = arm('no_skip'), arm('skip')

    def more_reads(cut: int) -> bool:
        worse = lambda a, b: (b is None and a is not None) or (a is not None and b is not None and b > a)  # noqa: E731
        return any(worse(r['no_skip'][f'reads_at_{cut}'], r['skip'][f'reads_at_{cut}']) for r in rows)

    conditions = dict(raises_reached_at_10=on['reached_at_10'] > off['reached_at_10'],
                      keeps_fact_recall_at_5=on['fact_recall_at_5'] >= off['fact_recall_at_5'],
                      keeps_fact_mrr_at_5=on['fact_mrr_at_5'] >= off['fact_mrr_at_5'],
                      adds_no_reads=not more_reads(CUT) and not more_reads(LIMIT))
    return dict(queries=len(rows), suppressed=sum(r['suppressed'] for r in rows), rows=rows,
                no_skip=off, skip=on, conditions=conditions,
                adds_reads={f'at_{CUT}': more_reads(CUT), f'at_{LIMIT}': more_reads(LIMIT)},
                decision='KEEP coverage skip' if all(conditions.values()) else 'DROP coverage skip')


def omission_scan(corpus: Corpus, queries: list[Query]) -> dict:
    """How the labels were found: top-10 `bm25_1hop` facts whose text holds a number no citing article states."""
    words = dict(one='1', two='2', three='3', four='4', five='5', six='6', seven='7', eight='8', nine='9', ten='10')

    def numbers(text: str) -> set[str]:
        text = text.casefold()
        for word, digit in words.items():
            text = re.sub(rf'\b{word}\b', digit, text)
        return set(re.findall(r'\d+(?:\.\d+)?%?', text))

    appearances = skipped = 0
    distinct: set[int] = set()
    distinct_skipped: set[int] = set()
    for q in queries:
        top = corpus.rank('bm25_1hop', q.text)
        kept = set(corpus.rank('bm25_1hop_skip', q.text))
        for i in top:
            if corpus.article[i] or not corpus.citing[i]:
                continue
            missing = numbers(corpus.records[i]['text'])
            for article in corpus.citing[i]:
                missing -= numbers(corpus.prose(article))
            if missing:
                appearances += 1
                distinct.add(i)
                if i not in kept:
                    skipped += 1
                    distinct_skipped.add(i)
    return dict(corpus=corpus.name, appearances=appearances, appearances_skipped=skipped,
                distinct_facts=len(distinct), distinct_facts_skipped=len(distinct_skipped))


def overall_gate(results: dict) -> dict:
    gate = {}
    for name in ('v91', 'v17'):
        methods = results[name]['methods']
        base = methods['prod_bm25']
        for method in ('bm25_1hop', 'bm25_1hop_skip'):
            m = methods[method]
            gate[f'{name}:{method}'] = dict(hit_at_5=m['hit_at_5'] >= base['hit_at_5'],
                                            article_mrr_at_5=m['article_mrr_at_5'] >= base['article_mrr_at_5'],
                                            p95_under_5_ms=m['p95_ms'] < 5.0)
    return gate


def compare_porter2(evidence: Path, results: dict, repeat: int, fold) -> dict:
    gates = {}
    with patch.object(production, '_fold', fold):
        for name, original in results.items():
            corpus = Corpus.load(name, evidence / CORPORA[name])
            arm = retrieval(corpus, [q for q in QUERIES if q.corpus == name], repeat, (PORTER2,))
            original['methods'].update(arm['methods'])
            for row, alternative in zip(original['rows'], arm['rows']):
                row['ranks'].update(alternative['ranks'])
                row['top5'].update(alternative['top5'])
            before = [r['ranks']['bm25_1hop'] for r in original['rows']]
            after = [r['ranks'][PORTER2] for r in original['rows']]
            gates[name] = dict(hit_at_5=arm['methods'][PORTER2]['hit_at_5'] >= original['methods']['bm25_1hop']['hit_at_5'],
                               article_mrr_at_5=math.fsum(1 / r for r in after if r)
                               >= math.fsum(1 / r for r in before if r))
    return gates


@dataclass(frozen=True)
class Probe998:
    label: str
    group: str
    text: str
    as_of_status: str
    gold_articles: tuple[str, ...]
    gold_facts: tuple[str, ...]
    latest_facts: tuple[str, ...]
    snippet_all: tuple[str, ...]
    snippet_any: tuple[str, ...]
    note: str


PROBES_998 = (
    Probe998(
        label='start-time', group='live_998_a04',
        text='Rowan starting time spring day 61 72 hours character creation clock',
        as_of_status='current', gold_articles=('wilderness-start',),
        gold_facts=('wilderness-default-calendar', 'rowan-starting-water-frozen'),
        latest_facts=('wilderness-default-calendar',), snippet_all=('8:00 am',), snippet_any=(),
        note='Verbatim live #998 A04 request-107; wilderness-default-calendar ranked 18th in v97 while wilderness-start lead omits 8:00 AM.',
    ),
    Probe998(
        label='fire-ring', group='live_998_a03', text='fire ring fire fuel haul stick wood camp Rowan',
        as_of_status='mixed-stale', gold_articles=('rowan-campground-spawn',),
        gold_facts=('rowan-day-63-ring-fiddlehead-meal', 'rowan-day-63-bough-fire-craft-interruption',
                    'rowan-day-62-existing-fire-ring', 'rowan-day-62-ring-fire-road',
                    'rowan-day-62-fire-fuel-water-warning', 'rowan-day-62-outdoor-water-and-stick-menu',
                    'rowan-day-62-hauled-stick-ring-filter', 'rowan-day-62-acorn-fire-rejected',
                    'matchbook-stick-fire-ring-cooking', 'pine-bough-fire-ring-interrupted-cooking'),
        latest_facts=('rowan-day-63-ring-fiddlehead-meal', 'rowan-day-63-bough-fire-craft-interruption'),
        snippet_all=('fire ring',), snippet_any=(),
        note='Verbatim live #998 A03 request-257; Day-62 fire-ring readings are stale at Day 64, Day-63 readings are latest, and rowan-campground-spawn lead mentions only the Day-64 brazier.',
    ),
    Probe998(
        label='rv-door', group='diagnostic_998', text='Luxury RV door enter west side driver door',
        as_of_status='partial-stale', gold_articles=('rowan-campground-spawn',),
        gold_facts=('rowan-rv-access-and-condition', 'rowan-returned-rv-rear-bed'),
        latest_facts=('rowan-rv-access-and-condition', 'rowan-returned-rv-rear-bed'),
        snippet_all=('west-side', 'door'), snippet_any=(),
        note='Battery/inventory readings in both facts became stale by Day 64 while the west-side driver door still held; rowan-campground-spawn lead omits RV door.',
    ),
    Probe998(
        label='crafting-filter', group='diagnostic_998', text='crafting screen recipe filter reset clear query',
        as_of_status='current', gold_articles=('crafting-controls',),
        gold_facts=('crafting-filter-controls', 'crafting-replace-filter-and-prefixes',
                    'crafting-filter-control-u', 'crafting-filter-control-backspace-appends'),
        latest_facts=('crafting-filter-controls', 'crafting-replace-filter-and-prefixes',
                      'crafting-filter-control-u', 'crafting-filter-control-backspace-appends'),
        snippet_all=(), snippet_any=('ctrl-u', 'backspace', 'r to reset', 'r resets'),
        note='Game-wide crafting filter controls; crafting-controls lead omits all reset/clear keys (Ctrl-U, Backspace, r).',
    ),
)


def snippet_matches(snippet: str, probe: Probe998) -> bool:
    folded = snippet.casefold()
    return (all(term.casefold() in folded for term in probe.snippet_all)
            and (not probe.snippet_any or any(term.casefold() in folded for term in probe.snippet_any)))


def evaluate_probes_998(knowledge: production.Knowledge, probes: tuple[Probe998, ...],
                        repeat: int, *, label: str) -> dict:
    repeat = max(1, repeat)
    rows, samples = [], []
    for probe in probes:
        for _ in range(repeat):
            start = time.perf_counter()
            hits = knowledge.query(probe.text)['hits']
            samples.append((time.perf_counter() - start) * 1000)
        top5 = hits[:5]
        article_rank = next((i for i, h in enumerate(top5, 1) if h['id'] in probe.gold_articles), None)
        fact_rank = next((i for i, h in enumerate(hits, 1) if h['id'] in probe.gold_facts), None)
        latest_rank = next((i for i, h in enumerate(hits, 1) if h['id'] in probe.latest_facts), None)
        full_rank = latest_rank
        if full_rank is None:
            scores = knowledge._one_hop(probe.text, knowledge._bm25(probe.text))
            order = sorted((-score, i) for i, score in enumerate(scores) if score > 0)
            full_rank = next((rank for rank, (_, i) in enumerate(order, 1)
                              if knowledge.records[i]['id'] in probe.latest_facts), None)
        rows.append(dict(
            label=probe.label, group=probe.group, as_of_status=probe.as_of_status, query=probe.text,
            gold_articles=list(probe.gold_articles), gold_facts=list(probe.gold_facts),
            latest_facts=list(probe.latest_facts),
            hit_at_5=float(article_rank is not None or (fact_rank is not None and fact_rank <= 5)),
            article_rank_at_5=article_rank, article_mrr_at_5=1 / article_rank if article_rank else 0.0,
            fact_rank_at_10=fact_rank, latest_fact_rank_at_10=latest_rank, latest_fact_full_rank=full_rank,
            top5_snippet_pass=any(snippet_matches(h['snippet'], probe) for h in top5),
            gold_article_snippet_pass=any(h['id'] in probe.gold_articles and snippet_matches(h['snippet'], probe)
                                          for h in top5),
            top5_hits=[{k: h[k] for k in ('id', 'kind', 'via', 'snippet')} for h in top5],
        ))
    return dict(corpus=label, rows=rows, queries=len(rows), articles=len(knowledge.value['articles']),
                facts=len(knowledge.value['facts']),
                hit_at_5=statistics.fmean(row['hit_at_5'] for row in rows),
                article_mrr_at_5=statistics.fmean(row['article_mrr_at_5'] for row in rows),
                top5_snippet_pass_count=sum(row['top5_snippet_pass'] for row in rows),
                gold_article_snippet_pass_count=sum(row['gold_article_snippet_pass'] for row in rows),
                avg_ms=round(statistics.fmean(samples), 3), p95_ms=round(percentile(samples, 0.95), 3),
                samples=len(samples))


def load_corpora_998(admission: Path) -> dict[str, production.Knowledge]:
    from tools.player_host_replay_benchmark import export_sealed_v3_tag

    run = admission / 'run'
    path = run / 'curator-runner' / 'delivered' / 'v97.json'
    selection = json.loads((run / 'private' / 'knowledge-full.json').read_text(encoding='utf-8'))['selection']
    latest = export_sealed_v3_tag(admission / 'knowledge' / 'cdda' / 'cdda', 'v101', selection)
    return {'998_v97': project_delivered_v3(json.loads(path.read_text(encoding='utf-8'))).knowledge(str(path)),
            '998_v101': project_delivered_v3(latest).knowledge()}


def benchmark(evidence: Path, repeat: int, *, porter2=None, include_998=True) -> dict:
    corpora = {name: Corpus.load(name, evidence / path) for name, path in CORPORA.items()}
    results = {name: retrieval(corpora[name], [q for q in QUERIES if q.corpus == name], repeat)
               for name in ('v91', 'v17')}
    # Guard against accidental drift in the historical #920 baseline scorer.
    expected_baseline = {'v91': (1.0, 0.7), 'v17': (1.0, 0.65)}
    for name, (hit5, mrr5) in expected_baseline.items():
        actual = results[name]['methods']['prod_bm25']
        if (actual['hit_at_5'], actual['article_mrr_at_5']) != (hit5, mrr5):
            raise ValueError(f'{name}: #920 baseline metrics drifted: {(actual["hit_at_5"], actual["article_mrr_at_5"])} != {(hit5, mrr5)}')
    live = [dict(label=q.label, corpus=q.corpus, query=q.text,
                 top5={m: corpora[q.corpus].ids(corpora[q.corpus].rank(m, q.text)[:CUT]) for m in METHODS})
            for q in LIVE]
    gate = overall_gate(results)
    pairs = folding_pairs(porter2)
    porter2_gate = compare_porter2(evidence, results, repeat, porter2) if porter2 is not None else None
    admission = evidence / 'multi-day-standard-build-998-admission-04'
    probes_998 = ({name.removeprefix('998_'): evaluate_probes_998(knowledge, PROBES_998, repeat, label=name)
                   for name, knowledge in load_corpora_998(admission).items()}
                  if include_998 and admission.is_dir() else None)
    return dict(schema='knowledge-retrieval-benchmark/2', repeat=repeat, probes_998=probes_998,
                corpora={name: dict(path=CORPORA[name], articles=c.article_count,
                                    facts=c.fact_count, edges=sum(map(len, c.neighbours)) // 2,
                                    links=c.links, unresolved_links=c.unresolved_links)
                         for name, c in corpora.items()},
                retrieval=results, live=live, overall_gate=gate,
                omission_scan=[omission_scan(corpora[n], [q for q in QUERIES if q.corpus == n]) for n in ('v91', 'v17')],
                paired_skip=paired_skip(corpora), folding_pairs=pairs,
                porter2=dict(gates=porter2_gate, passes=all(all(g.values()) for g in porter2_gate.values())
                             and all(row['porter2_conflates'] for row in pairs)) if porter2_gate is not None else None,
                compact_serialization=compact_serialization(corpora['v91'], [q for q in QUERIES if q.corpus == 'v91'],
                                                            repeat))


# Output.

def _cell(value: object) -> str:
    if value is None:
        return '—'
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    if isinstance(value, float):
        return f'`{value:.3f}`'
    return f'`{value}`'


def markdown(result: dict) -> str:
    out = [f'# Knowledge retrieval benchmark (`{result["schema"]}`)', '',
           f'Timing: {result["repeat"]} repetitions of every query; production scoring and graph expansion; '
           'title links resolved: ' + ', '.join(f'`{n}` {x["links"] - x["unresolved_links"]} of {x["links"]}'
                                               for n, x in result['corpora'].items()) + '.', '']
    out += ['| Corpus | Method | Hit@5 | Article Recall@5 | Article MRR@5 | Reached@10 | Avg ms | p95 ms | Samples |',
            '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for name, r in result['retrieval'].items():
        for method, m in r['methods'].items():
            out.append(f'| `{CORPUS_NAMES[name]}` ({r["queries"]} queries) | `{method}` | {_cell(m["hit_at_5"])} | '
                       f'{_cell(m["article_recall_at_5"])} | {_cell(m["article_mrr_at_5"])} | '
                       f'{_cell(m["reached_at_10"])} | {_cell(m["avg_ms"])} | {_cell(m["p95_ms"])} | {_cell(m["samples"])} |')
    out += ['', '| Corpus | Sealed file | Articles | Facts | Graph edges |', '| --- | --- | --- | --- | --- |']
    out += [f'| `{CORPUS_NAMES[name]}` | `{c["path"]}` | {_cell(c["articles"])} | {_cell(c["facts"])} | {_cell(c["edges"])} |'
            for name, c in result['corpora'].items()]
    out += ['', '## Gate 9 overall ranking on the projected snapshots', '',
            '| Corpus and arm | Hit@5 ≥ baseline | Article MRR@5 ≥ baseline | p95 < 5 ms |', '| --- | --- | --- | --- |']
    for key, g in result['overall_gate'].items():
        out.append(f'| `{key}` | {_cell(g["hit_at_5"])} | {_cell(g["article_mrr_at_5"])} | {_cell(g["p95_under_5_ms"])} |')
    for name, r in result['retrieval'].items():
        methods = r['methods']
        out += ['', f'## Per-query first gold-article rank in top 5, `{CORPUS_NAMES[name]}`', '',
                '| Query | Group | Text | ' + ' | '.join(f'`{m}`' for m in methods) + ' |',
                '| --- | --- | --- | ' + ' | '.join('---' for _ in methods) + ' |']
        for row in r['rows']:
            out.append(f'| {row["label"]} | `{row["group"]}` | `{row["query"]}` | '
                       + ' | '.join(_cell(row['ranks'][m]) for m in methods) + ' |')
    out += ['', '## Live queries on the versions the player held', '']
    for row in result['live']:
        out.append(f'- **{row["label"]}** `{row["query"]}`')
        for method in METHODS:
            out.append(f'  - `{method}`: ' + (', '.join(f'`{i}`' for i in row['top5'][method]) or '`[]`'))
    paired = result['paired_skip']
    out += ['', '## Paired coverage-skip comparison on the direct-answer subset', '',
            f'{paired["queries"]} labelled queries; the skip suppresses a gold fact from the top 10 in '
            f'{paired["suppressed"]}.', '',
            *(f'- `{row["corpus"]}` {row["label"]} (topic of {row["topic"]}): `{row["query"]}`' for row in paired['rows']),
            '',
            '| Query | Gold facts | Detail | Arm | Reached@10 | Fact Recall@5 | Fact MRR@5 | Fact rank | Reads@5 | Reads@10 |',
            '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for row in paired['rows']:
        for arm, values in (('no skip', row['no_skip']), ('skip', row['skip'])):
            out.append(f'| `{row["corpus"]}` {row["label"]} | ' + ', '.join(f'`{f}`' for f in row['facts'])
                       + f' | `{row["detail"]}` | {arm} | {_cell(values["reached_at_10"])} | '
                       f'{_cell(values["fact_recall_at_5"])} | {_cell(round(values["fact_mrr_at_5"], 3))} | '
                       f'{_cell(values["fact_rank_at_10"])} | {_cell(values["reads_at_5"])} | {_cell(values["reads_at_10"])} |')
    out += ['', '| Arm | Reached@10 | Fact Recall@5 | Fact MRR@5 | Reads@5 | Unreached@5 | Reads@10 | Unreached@10 |',
            '| --- | --- | --- | --- | --- | --- | --- | --- |']
    for arm, values in (('`bm25_1hop`', paired['no_skip']), ('`bm25_1hop_skip`', paired['skip'])):
        out.append(f'| {arm} | ' + ' | '.join(_cell(values[k]) for k in (
            'reached_at_10', 'fact_recall_at_5', 'fact_mrr_at_5', 'reads_at_5', 'unreached_at_5', 'reads_at_10',
            'unreached_at_10')) + ' |')
    out += ['', 'Gate 9 conditions: ' + ', '.join(f'{k} {_cell(v)}' for k, v in paired['conditions'].items()) + '; '
            + 'adds reads ' + ', '.join(f'{k} {_cell(v)}' for k, v in paired['adds_reads'].items()) + '.',
            '', f'**Decision for #937: {paired["decision"]}.**', '',
            'Omission scan (top-10 `bm25_1hop` facts holding a number no citing article states): '
            + '; '.join(f'`{s["corpus"]}` {s["appearances"]} appearances of {s["distinct_facts"]} distinct facts, '
                        f'{s["appearances_skipped"]} appearances of {s["distinct_facts_skipped"]} facts skipped'
                        for s in result['omission_scan']) + '.']
    out += ['', '## English folding pairs', '',
            '| Words | Original forms | Original conflates | Porter2 forms | Porter2 conflates |',
            '| --- | --- | --- | --- | --- |']
    for row in result['folding_pairs']:
        new = ' / '.join(row['porter2']) if row['porter2'] is not None else None
        out.append(f'| {_cell(" / ".join(row["words"]))} | {_cell(" / ".join(row["original"]))} | '
                   f'{_cell(row["original_conflates"])} | {_cell(new)} | {_cell(row["porter2_conflates"])} |')
    porter2 = result['porter2']
    if porter2 is None:
        out += ['', 'Porter2 skipped. Use `--porter2` with the optional `snowballstemmer` package installed.']
    else:
        out += ['', f'**Porter2 gate: {"GO" if porter2["passes"] else "NO-GO"}.**', '',
                '| Corpus | Hit@5 ≥ one-hop baseline | Article MRR@5 ≥ one-hop baseline |', '| --- | --- | --- |']
        for name, gate in porter2['gates'].items():
            out.append(f'| {name} | {_cell(gate["hit_at_5"])} | {_cell(gate["article_mrr_at_5"])} |')
    compact = result['compact_serialization']
    out += ['', f'## Canonical UTF-8 serialization on {compact["queries"]} `v91` queries', '',
            'Envelope construction and scoring take place before this timer starts.', '',
            '| Envelope | Total bytes | Median bytes | Max bytes | Avg ms | p95 ms | Samples |',
            '| --- | --- | --- | --- | --- | --- | --- |']
    for name in ('full', 'compact'):
        row = compact[name]
        out.append(f'| {name} | {row["total_bytes"]:,} | {row["median_bytes"]:,.1f} | {row["max_bytes"]:,} | '
                   f'{row["avg_ms"]:.4f} | {row["p95_ms"]:.4f} | {row["samples"]:,} |')
    if result.get('probes_998'):
        out += ['', '## Sealed #998 retrieval probes', '',
                '| Version | Probe | As of | Hit@5 | Article rank@5 | Latest fact rank | Top-5 snippet | Gold article snippet |',
                '| --- | --- | --- | --- | --- | --- | --- | --- |']
        for version, corpus in result['probes_998'].items():
            for row in corpus['rows']:
                cells = (row[key] for key in ('label', 'as_of_status', 'hit_at_5', 'article_rank_at_5',
                                              'latest_fact_full_rank', 'top5_snippet_pass',
                                              'gold_article_snippet_pass'))
                out.append(f'| {version} | ' + ' | '.join(map(_cell, cells)) + ' |')
    return '\n'.join(out) + '\n'


# Stage 1 offline challenger arms & adjudicated evaluation (#1417).

_BOUNDED_1HOP_MODES = frozenset(('max', 'target_degree', 'combined'))
_FACET_KINDS = frozenset(('article', 'observation', 'outcome', 'state', 'inference', 'synthesis'))
_LOC_SCOPE_RE = re.compile(r'\b[a-z]-?\d+\b', re.IGNORECASE)
_GAME_SCOPE_TERMS = frozenset(('recipe', 'control', 'key', 'craft'))
_FTS_TOKEN_RE = re.compile(r'[^\W_]+')


class _HistoricalKnowledge:
    """Read-only in-memory adapter over historical `delivered-knowledge/1..6` projections."""

    _one_hop = production.Knowledge._one_hop
    _bm25 = production.Knowledge._bm25
    query = production.Knowledge.query
    _query_result = production.Knowledge._query_result

    def __init__(self, value: dict):
        self.value = value
        self.records = list(value['articles']) + list(value['facts'])
        self._index = [production._weighted_terms(r) for r in self.records]
        self._trigrams = [production._record_trigrams(r) for r in self.records]
        self._position = {r['id']: i for i, r in enumerate(self.records)}
        state_keys: dict[str, list[int]] = defaultdict(list)
        for i, r in enumerate(self.records):
            if 'body' not in r and 'state_key' in r:
                state_keys[r['state_key']].append(i)
        self._neighbours = production._graph(self.records, self._position, state_keys)


def _project_historical_readonly(doc: dict) -> dict:
    """Project `delivered-knowledge/1,5,6` in memory without mutating `doc` or changing its schema string."""
    projected = copy.deepcopy(doc)
    schema = projected.get('schema')
    if schema == 'delivered-knowledge/1':
        titles = {a['title']: a['id'] for a in projected['articles']}
        cited: dict[str, list[str]] = defaultdict(list)
        for article in projected['articles']:
            for claim in article.get('body', ()):
                for fid in claim.get('facts', ()):
                    cited[fid].append(article['id'])
        for article in projected['articles']:
            article.setdefault('tags', [])
            article.setdefault('needs_review', False)
            article.setdefault('shadowed_by', [])
            article.setdefault('unverified_branch', False)
            article.setdefault('lifecycle_state', 'active')
            article.setdefault('scope', {'game': 'cdda'})
            article.setdefault('revision', f"{article['id']}@{projected['version']}")
            raw_links = article.get('links', [])
            if raw_links and isinstance(raw_links[0], str):
                article['links'] = [
                    dict(rel='see_also', target=titles[title])
                    for title in dict.fromkeys(raw_links)
                    if title in titles and titles[title] != article['id']
                ]
        for fact in projected['facts']:
            fact_type = fact.get('type', 'observation')
            bound = fact_type == 'world_observation'
            fact.setdefault('tags', [fact_type.replace('_', '-')])
            fact.setdefault('needs_review', False)
            fact.setdefault('shadowed_by', [])
            fact.setdefault('unverified_branch', False)
            fact.setdefault('lifecycle_state', 'active')
            fact.setdefault('scope', {'game': 'cdda', 'world': None} if bound else {'game': 'cdda'})
            fact.setdefault('links', [])
            fact.setdefault('statement_kind', 'state' if bound else 'observation')
            fact.setdefault('cited_by_articles', list(dict.fromkeys(cited.get(fact['id'], ()))))
        return projected

    for article in projected['articles']:
        article.setdefault('tags', [])
        article.setdefault('needs_review', False)
        article.setdefault('shadowed_by', [])
        article.setdefault('unverified_branch', False)
        article.setdefault('lifecycle_state', 'active')
        article.setdefault('scope', {'game': 'cdda'})
        article.setdefault('links', [])
        article.setdefault('revision', f"{article['id']}@{projected['version']}")
    for fact in projected['facts']:
        fact.setdefault('tags', [])
        fact.setdefault('needs_review', False)
        fact.setdefault('shadowed_by', [])
        fact.setdefault('unverified_branch', False)
        fact.setdefault('lifecycle_state', 'active')
        fact.setdefault('scope', {'game': 'cdda'})
        fact.setdefault('links', [])
        fact.setdefault('statement_kind', 'observation')
        fact.setdefault('cited_by_articles', [])
    return projected


def _open_snapshot_reader(
    doc: dict,
    where: str,
) -> tuple[production.Knowledge | _HistoricalKnowledge, dict]:
    schema = doc.get('schema')
    if schema == production.SCHEMA:
        reader = production.Knowledge.from_dict(doc, where)
        return reader, reader.value
    if schema == 'delivered-knowledge/2':
        derived, _ = project_delivered_v2(doc, where)
        projected = dict(derived.document, schema=schema)
        return _HistoricalKnowledge(projected), projected
    if schema == 'delivered-knowledge/3':
        derived = project_delivered_v3(doc)
        projected = dict(derived.document, schema=schema)
        return _HistoricalKnowledge(projected), projected
    if schema == 'delivered-knowledge/4':
        derived = project_delivered_v4(doc)
        projected = dict(derived.document, schema=schema)
        return _HistoricalKnowledge(projected), projected
    if schema in ('delivered-knowledge/1', 'delivered-knowledge/5', 'delivered-knowledge/6'):
        projected = _project_historical_readonly(doc)
        return _HistoricalKnowledge(projected), projected
    raise ValueError(f'{where}: unsupported delivered-knowledge schema {schema!r}')


def rank_bounded_1hop(
    reader: production.Knowledge | _HistoricalKnowledge,
    query: str,
    *,
    mode: str = 'max',
    limit: int | None = None,
) -> list[str]:
    """Bounded one-hop variants (`3a` max incoming, `3b` target-degree damping, `3c` combined) over `Knowledge`."""
    if mode not in _BOUNDED_1HOP_MODES:
        raise ValueError(f'unsupported bounded-1hop mode {mode!r}; expected one of {sorted(_BOUNDED_1HOP_MODES)}')
    scores = reader._bm25(query)
    combined = list(scores)
    records, neighbours = reader.records, reader._neighbours
    seeds = sorted(
        (-s, i) for i, s in enumerate(scores)
        if s > 0 and neighbours[i] and not records[i]['shadowed_by']
    )[:production.SEEDS]
    take_max = mode in ('max', 'combined')
    scale_target = mode in ('target_degree', 'combined')
    for negative, u in seeds:
        base_spread = production.HOP * -negative / math.sqrt(len(neighbours[u]))
        for v in neighbours[u]:
            if records[v]['shadowed_by']:
                continue
            increment = base_spread * (production.HOP_ARTICLE if 'body' in records[v] else production.HOP_FACT)
            if scale_target:
                increment /= math.sqrt(len(neighbours[v]))
            if take_max:
                combined[v] = max(combined[v], scores[v] + increment)
            else:
                combined[v] += increment
    ranked = [
        records[i]['id']
        for _, i in sorted((-s, i) for i, s in enumerate(combined) if s > 0 and not records[i]['shadowed_by'])
    ]
    if not ranked:
        ranked = [hit['id'] for hit in reader.query(query)['hits']]
    return ranked if limit is None else ranked[:limit]


def _record_fields(record: dict) -> tuple[str, str, str]:
    if 'body' in record:
        return (
            record['title'],
            ' '.join([*record['tags'], record['lead']]),
            ' '.join(claim['text'] for claim in record['body']),
        )
    return (
        record.get('subject') or '',
        ' '.join([*record['tags'], record.get('anchor_display') or '']),
        ' '.join([record['text'], record.get('when') or '']),
    )


def _record_facets(record: dict) -> tuple[str, str, frozenset[str], str]:
    kind = 'article' if 'body' in record else record['statement_kind']
    scope_kind = 'world' if 'world' in record['scope'] else 'game'
    tags = frozenset(t for tag in record['tags'] for t in production.terms_of(tag))
    surface = ' ' + ' '.join(production.terms_of(' '.join(_record_fields(record)))) + ' '
    return kind, scope_kind, tags, surface


class FTS5Index:
    """Stdlib in-memory SQLite FTS5 (`porter unicode61`, title/metadata/body weights 3/2/1) + lexical facets."""

    def __init__(self, delivered: dict | production.Knowledge | _HistoricalKnowledge):
        self.records = (
            list(delivered.records)
            if isinstance(delivered, (production.Knowledge, _HistoricalKnowledge))
            else list(delivered['articles']) + list(delivered['facts'])
        )
        self._by_id = {record['id']: i for i, record in enumerate(self.records)}
        self._features = [_record_facets(record) for record in self.records]
        self._db = sqlite3.connect(':memory:')
        self._db.execute('pragma temp_store=memory')
        self._db.execute("CREATE VIRTUAL TABLE docs USING fts5(title, meta, body, tokenize='porter unicode61')")
        self._db.executemany('INSERT INTO docs VALUES (?, ?, ?)', (_record_fields(r) for r in self.records))
        self._db.commit()

    def close(self) -> None:
        self._db.close()

    def __enter__(self) -> 'FTS5Index':
        return self

    def __exit__(self, *_) -> None:
        self.close()

    def _facet_targets(self, query: str, facets: bool | dict) -> tuple[set[str], set[str], set[str]]:
        q_terms = set(production.terms_of(query))
        if isinstance(facets, dict) and 'gold_ids' in facets:
            gold = [self._by_id[rid] for rid in facets['gold_ids'] if rid in self._by_id]
            return (
                {self._features[i][0] for i in gold},
                {self._features[i][1] for i in gold},
                set().union(*(self._features[i][2] for i in gold)),
            )
        if isinstance(facets, dict) and any(k in facets for k in ('kinds', 'scopes', 'tags')):
            return (
                set(facets.get('kinds', ())),
                set(facets.get('scopes', ())),
                set(facets.get('tags', ())),
            )
        kinds = q_terms & _FACET_KINDS
        scopes = (
            {'world'}
            if _LOC_SCOPE_RE.search(query)
            else ({'game'} if q_terms & _GAME_SCOPE_TERMS else set())
        )
        return kinds, scopes, q_terms

    def search(self, query: str, *, facets: bool | dict = False, limit: int | None = None) -> list[str]:
        tokens = list(dict.fromkeys(_FTS_TOKEN_RE.findall(query.casefold())))
        if not tokens:
            return []
        expr = ' OR '.join(f'"{word}"' for word in tokens)
        rows = [
            (rowid - 1, -score)
            for rowid, score in self._db.execute(
                'SELECT rowid, bm25(docs, 3, 2, 1) FROM docs WHERE docs MATCH ? ORDER BY 2, rowid',
                (expr,),
            )
            if not self.records[rowid - 1]['shadowed_by']
        ]
        if facets is not False and facets is not None:
            kinds, scopes, tags = self._facet_targets(query, facets)
            phrase = ' ' + ' '.join(production.terms_of(query)) + ' '

            def rank_key(item: tuple[int, float]) -> tuple[float, int]:
                i, score = item
                kind, scope_kind, rec_tags, body = self._features[i]
                boost = (
                    1.0
                    + 0.4 * (phrase in body)
                    + 0.15 * (kind in kinds)
                    + 0.15 * (scope_kind in scopes)
                    + 0.15 * len(rec_tags & tags) / max(1, len(rec_tags))
                )
                return (-score * boost, i)

            rows = sorted(rows, key=rank_key)
        ranked = [self.records[i]['id'] for i, _ in rows]
        return ranked if limit is None else ranked[:limit]


def _snapshot_doc(snapshot: dict | production.Knowledge | _HistoricalKnowledge) -> dict:
    return snapshot.value if isinstance(snapshot, (production.Knowledge, _HistoricalKnowledge)) else snapshot


def _snapshot_flags(snapshot: dict | production.Knowledge | _HistoricalKnowledge | None) -> set[str]:
    if snapshot is None:
        return set()
    doc = _snapshot_doc(snapshot)
    records = list(doc.get('articles', ())) + list(doc.get('facts', ()))
    history = doc.get('history', {})
    return (
        {r['id'] for r in records if r.get('needs_review') or r.get('shadowed_by')}
        | set(history.get('replaced', ()))
        | set(history.get('ended', ()))
        | set(history.get('retracted', ()))
    )


def _adjudicated_metrics(rows: list[dict]) -> dict:
    n = len(rows)
    available = sum(row['available'] for row in rows)
    article_available = sum(row['article_available'] for row in rows)

    def hits(field: str) -> list[int]:
        return [sum(row[field] is not None and row[field] <= cut for row in rows) for cut in (1, 3, 10)]

    def mrr(ranks: list[int | None]) -> float | None:
        return round(sum(1 / rank for rank in ranks if rank) / len(ranks), 6) if ranks else None

    def rate(count: int, denom: int) -> float | None:
        return round(count / denom, 6) if denom else None

    f_hits = hits('fact')
    a_hits = hits('article')
    empty = sum(row['empty'] for row in rows)
    correct_abs = sum(row['empty'] and not row['available'] for row in rows)
    return dict(
        n=n,
        available=available,
        article_available=article_available,
        fact_hits=f_hits,
        article_hits=a_hits,
        fact_recall_available=[rate(c, available) for c in f_hits],
        fact_recall_all=[rate(c, n) for c in f_hits],
        article_recall=[rate(c, article_available) for c in a_hits],
        combined_mrr=mrr([row['combined'] for row in rows]),
        read_proxy_mrr=mrr([row['read'] for row in rows if row['proxy']]),
        read_hits=hits('read'),
        stale=sum(row['exposed'] for row in rows),
        stale_including_misses=sum(bool(row['competitors_before_hit']) and row['available'] for row in rows),
        flagged=sum(row['flagged'] for row in rows),
        abstentions=empty,
        correct_abstentions=correct_abs,
        abstention_precision=rate(correct_abs, empty),
        unavailable_abstention_rate=rate(correct_abs, n - available),
    )


def _row_identity(row: dict) -> Any:
    qid = row['query_id'] if row.get('query_id') is not None else row['number']
    lineage = row.get('lineage')
    if lineage is not None:
        return (str(lineage), qid)
    return qid


def semantic_gate(candidate: dict, reference: dict) -> dict:
    """Preregistered Stage 1 semantic-gate comparison (`>= +3` recovered @10 misses and `>= +5 pp` @3 lift)."""
    ref_rows = reference['queries']
    cand_rows = candidate['queries']
    ref_map: dict[Any, dict] = {}
    for row in ref_rows:
        key = _row_identity(row)
        if key in ref_map:
            raise ValueError(f'duplicate query identity in reference arm: {key!r}')
        ref_map[key] = row
    cand_map: dict[Any, dict] = {}
    for row in cand_rows:
        key = _row_identity(row)
        if key in cand_map:
            raise ValueError(f'duplicate query identity in candidate arm: {key!r}')
        cand_map[key] = row
    if set(ref_map) != set(cand_map):
        missing = sorted(map(str, set(ref_map) - set(cand_map)))[:5]
        extra = sorted(map(str, set(cand_map) - set(ref_map)))[:5]
        raise ValueError(
            f'mismatched query sets in semantic_gate (missing={missing}, extra={extra})'
        )

    def hits(by_key: dict[Any, dict], cut: int) -> set[Any]:
        return {k for k, row in by_key.items() if row['fact'] is not None and row['fact'] <= cut}

    use_numbers = (
        len({row['number'] for row in ref_rows}) == len(ref_rows)
        and all(row.get('lineage') is None for row in ref_rows)
    )

    def label_list(keys: set[Any]) -> list[Any]:
        if use_numbers:
            return sorted(ref_map[k]['number'] for k in keys)
        labels = []
        for k in keys:
            row = ref_map[k]
            if row.get('query_id') is not None:
                labels.append(row['query_id'])
            elif row.get('lineage') is not None:
                labels.append(f'{row["lineage"]}:{row["number"]}')
            else:
                labels.append(row['number'])
        return sorted(labels, key=str)

    rec_3 = label_list(hits(cand_map, 3) - hits(ref_map, 3))
    lost_3 = label_list(hits(ref_map, 3) - hits(cand_map, 3))
    rec_10 = label_list(hits(cand_map, 10) - hits(ref_map, 10))
    lost_10 = label_list(hits(ref_map, 10) - hits(cand_map, 10))

    delta_3 = len(rec_3) - len(lost_3)
    net_10 = len(rec_10) - len(lost_10)
    avail = reference['overall']['available']
    total = reference['overall']['n']
    return {
        '3': dict(recovered=rec_3, lost=lost_3, net=delta_3),
        '10': dict(recovered=rec_10, lost=lost_10, net=net_10),
        'lift_available_pp': round(100 * delta_3 / avail, 4) if avail else 0.0,
        'lift_all_pp': round(100 * delta_3 / total, 4) if total else 0.0,
        'gate': bool(avail) and len(rec_10) >= 3 and 100 * delta_3 >= 5 * avail,
        'net_gate': bool(avail) and net_10 >= 3 and 100 * delta_3 >= 5 * avail,
        'all_gate': bool(total) and len(rec_10) >= 3 and 100 * delta_3 >= 5 * total,
    }


def _extract_query_sha(query: dict, qid: Any) -> str | None:
    sha = query.get('sha256')
    snap_sha = query.get('snapshot_sha256')
    if sha is not None and snap_sha is not None and sha != snap_sha:
        raise ValueError(
            f'conflicting sha256 ({sha!r}) and snapshot_sha256 ({snap_sha!r}) on query {qid!r}'
        )
    return sha if sha is not None else snap_sha


def _build_query_identities(queries: list[dict] | tuple[dict, ...]) -> list[Any]:
    lineage_num_counts: dict[tuple[str, Any], int] = defaultdict(int)
    for query in queries:
        lineage = query.get('lineage')
        if lineage is not None and query.get('number') is not None:
            lineage_num_counts[(str(lineage), query['number'])] += 1
    identities: list[Any] = []
    for index, query in enumerate(queries):
        lineage = str(query['lineage']) if query.get('lineage') is not None else None
        explicit_num = query.get('number')
        if query.get('query_id') is not None:
            raw_qid = str(query['query_id'])
            identities.append(f'{lineage}:{raw_qid}' if lineage is not None else raw_qid)
        elif lineage is not None and explicit_num is not None:
            if lineage_num_counts[(lineage, explicit_num)] > 1 and query.get('tool_call_id') is not None:
                identities.append(f'{lineage}:{explicit_num}:{query["tool_call_id"]}')
            else:
                identities.append(f'{lineage}:{explicit_num}')
        elif query.get('tool_call_id') is not None:
            tcid = str(query['tool_call_id'])
            identities.append(f'{lineage}:{tcid}' if lineage is not None else tcid)
        elif query.get('snapshot') is not None and explicit_num is not None:
            identities.append(f'{query["snapshot"]}:{explicit_num}')
        elif explicit_num is not None:
            identities.append(explicit_num)
        elif lineage is not None:
            identities.append(f'{lineage}:{index + 1}')
        else:
            identities.append(index + 1)
    return identities


def _resolve_arm_snapshot(
    snapshots: dict[Any, dict | production.Knowledge | _HistoricalKnowledge] | None,
    *,
    qid: Any,
    snap_path: str | None,
    sha: str | None,
    version: str | None,
    has_sha_keys: bool,
    ambiguous_path_ver: set[tuple[str, str]],
    ambiguous_path: set[str],
) -> dict | production.Knowledge | _HistoricalKnowledge | None:
    if snapshots is None:
        return None
    if snap_path is not None or sha is not None:
        digest_keys: list[Any] = []
        if sha is not None:
            digest_keys.append(sha)
            if snap_path is not None:
                digest_keys.append((snap_path, sha))
        weaker_keys: list[Any] = []
        if snap_path is not None and version is not None and (snap_path, version) not in ambiguous_path_ver:
            weaker_keys.append((snap_path, version))
        if snap_path is not None and snap_path not in ambiguous_path:
            weaker_keys.append(snap_path)

        digest_matches = [(key, snapshots[key]) for key in digest_keys if key in snapshots]
        weaker_matches = [(key, snapshots[key]) for key in weaker_keys if key in snapshots]
        if sha is not None and has_sha_keys and not digest_matches:
            raise ValueError(
                f'missing digest snapshot mapping for query {qid!r} '
                f'(snapshot={snap_path!r}, sha256={sha!r}, version={version!r})'
            )
        matches = digest_matches + weaker_matches
        if not matches:
            raise ValueError(
                f'unresolved snapshot identity for query {qid!r} '
                f'(snapshot={snap_path!r}, sha256={sha!r}, version={version!r})'
            )
        first_key, first_snap = matches[0]
        first_doc = _snapshot_doc(first_snap)
        for other_key, other_snap in matches[1:]:
            if other_snap is not first_snap and _snapshot_doc(other_snap) != first_doc:
                raise ValueError(
                    f'conflicting snapshot mappings for query {qid!r}: {first_key!r} vs {other_key!r}'
                )
        if version is not None and 'version' in first_doc and first_doc['version'] != version:
            raise ValueError(
                f'snapshot version mismatch for query {qid!r}: '
                f'expected {version!r}, got {first_doc["version"]!r}'
            )
        return first_snap
    if version is not None and version in snapshots:
        snap = snapshots[version]
        doc = _snapshot_doc(snap)
        if 'version' in doc and doc['version'] != version:
            raise ValueError(
                f'snapshot version mismatch for query {qid!r}: '
                f'expected {version!r}, got {doc["version"]!r}'
            )
        return snap
    return None


def evaluate_adjudicated_arm(
    queries: list[dict] | tuple[dict, ...],
    orders: list[list[str]] | tuple[list[str], ...],
    *,
    snapshots: dict[Any, dict | production.Knowledge | _HistoricalKnowledge] | None = None,
) -> dict:
    """Score one arm's ranked ID lists against adjudicated query labels."""
    flags_cache: dict[tuple[str | None, str | None, str | None], set[str]] = {}
    identities = _build_query_identities(queries)
    has_sha_keys = bool(
        snapshots
        and any(
            (isinstance(k, str) and bool(_SHA256_RE.match(k)))
            or (isinstance(k, tuple) and len(k) == 2 and isinstance(k[1], str) and bool(_SHA256_RE.match(k[1])))
            for k in snapshots
        )
    )
    path_ver_shas: dict[tuple[str, str], set[str]] = defaultdict(set)
    path_shas: dict[str, set[str]] = defaultdict(set)
    extracted_shas: list[str | None] = []
    for query, qid in zip(queries, identities):
        sha = _extract_query_sha(query, qid)
        extracted_shas.append(sha)
        snap_path = query.get('snapshot')
        version = query.get('version')
        if sha is not None and snap_path is not None:
            path_shas[snap_path].add(sha)
            if version is not None:
                path_ver_shas[(snap_path, version)].add(sha)
    ambiguous_path_ver = {k for k, vals in path_ver_shas.items() if len(vals) > 1}
    ambiguous_path = {k for k, vals in path_shas.items() if len(vals) > 1}

    rows: list[dict] = []
    for index, (query, order, qid, sha) in enumerate(zip(queries, orders, identities, extracted_shas, strict=True)):
        snap_path = query.get('snapshot')
        version = query.get('version')
        cache_key = (snap_path, sha, version)
        if cache_key not in flags_cache:
            snapshot = _resolve_arm_snapshot(
                snapshots,
                qid=qid,
                snap_path=snap_path,
                sha=sha,
                version=version,
                has_sha_keys=has_sha_keys,
                ambiguous_path_ver=ambiguous_path_ver,
                ambiguous_path=ambiguous_path,
            )
            flags_cache[cache_key] = _snapshot_flags(snapshot)
        flags = flags_cache[cache_key]
        facts = set(query.get('acceptable_fact_ids', ()))
        articles = set(query.get('acceptable_article_ids', ()))
        proxies = {p['target'] if isinstance(p, dict) else p for p in query.get('read_proxies', ())}
        top = list(order[:LIMIT])
        first = lambda wanted: next((rank for rank, rid in enumerate(top, 1) if rid in wanted), None)  # noqa: E731
        target = first(facts | articles)
        earlier = top[:target - 1] if target else top
        rivals = flags | set(query.get('stale_competitors', ()))
        row = dict(
            query_id=qid,
            number=query.get('number', index + 1),
            available=bool(facts or articles),
            article_available=bool(articles),
            fact=first(facts),
            article=first(articles),
            combined=target,
            proxy=bool(proxies),
            read=first(proxies),
            empty=not top,
            exposed=bool(set(earlier) & rivals and target),
            flagged=bool(set(earlier) & flags and target),
            competitors_before_hit=[rid for rid in earlier if rid in rivals],
            top10=top,
        )
        if query.get('lineage') is not None:
            row['lineage'] = str(query['lineage'])
        rows.append(row)
    probe_names = sorted({p for q in queries for p in q.get('probes', ())})
    probes = {
        name: _adjudicated_metrics([row for row, q in zip(rows, queries) if name in q.get('probes', ())])
        for name in probe_names
    }
    return dict(overall=_adjudicated_metrics(rows), probes=probes, queries=rows)


def evaluate_adjudicated_queries(
    queries: list[dict] | tuple[dict, ...],
    arms_orders: dict[str, list[list[str]]],
    *,
    snapshots: dict[Any, dict | production.Knowledge | _HistoricalKnowledge] | None = None,
    reference: str | None = None,
) -> dict:
    """Evaluate one or more retrieval arms against adjudicated query labels and optional reference gate."""
    arms = {name: evaluate_adjudicated_arm(queries, orders, snapshots=snapshots) for name, orders in arms_orders.items()}
    if reference is not None:
        if reference not in arms:
            raise KeyError(f'reference arm {reference!r} missing from arms_orders')
        ref_arm = arms[reference]
        for arm in arms.values():
            arm['vs_reference'] = semantic_gate(arm, ref_arm)
    return dict(queries=len(queries), reference=reference, arms=arms)


_SHA256_RE = re.compile(r'^[0-9a-f]{64}\Z')


def _resolve_attempt3_snapshot_path(snapshots_dir: Path, query: dict) -> Path:
    rel = query.get('snapshot')
    if rel:
        candidate = snapshots_dir / rel
        if candidate.is_file():
            return candidate.resolve()
        fallback = snapshots_dir / f'{query["version"]}.json'
        if fallback.is_file():
            return fallback.resolve()
        raise FileNotFoundError(f'snapshot missing for {query["version"]!r}: {candidate}')
    path = snapshots_dir / f'{query["version"]}.json'
    if not path.is_file():
        raise FileNotFoundError(f'snapshot missing for {query["version"]!r}: {path}')
    return path.resolve()


def _require_expected_sha(query: dict) -> str:
    expected_sha = _extract_query_sha(query, query.get('number') or query.get('version'))
    if not isinstance(expected_sha, str) or not _SHA256_RE.match(expected_sha):
        raise ValueError(
            f'snapshot sha256 required for sealed adjudication {query.get("version")!r}: '
            f'got {expected_sha!r}'
        )
    return expected_sha


def _load_attempt3_snapshot(snapshots_dir: Path, query: dict) -> tuple[Path, dict, str]:
    path = _resolve_attempt3_snapshot_path(snapshots_dir, query)
    expected_sha = _require_expected_sha(query)
    raw = path.read_bytes()
    actual_sha = hashlib.sha256(raw).hexdigest()
    if actual_sha != expected_sha:
        raise ValueError(
            f'snapshot sha256 mismatch for {query["version"]!r} ({path}): '
            f'expected {expected_sha}, got {actual_sha}'
        )
    doc = json.loads(raw.decode('utf-8'))
    if doc.get('version') != query['version']:
        raise ValueError(
            f'snapshot version mismatch for {path}: expected {query["version"]!r}, got {doc.get("version")!r}'
        )
    return path, doc, actual_sha


def run_attempt3_lexical(adjudications_path: Path, snapshots_dir: Path) -> dict:
    """Evaluate zero-dependency lexical challenger arms (`1`, `3a–3c`, `4a–4c`) on adjudicated snapshots."""
    payload = json.loads(adjudications_path.read_text(encoding='utf-8'))
    queries = payload['queries'] if isinstance(payload, dict) else payload
    snapshots: dict[str, dict] = {}
    readers: dict[tuple[str, str], production.Knowledge] = {}
    indexes: dict[tuple[str, str], FTS5Index] = {}
    verified_paths: dict[Path, tuple[str, str]] = {}
    version_digests: dict[str, str] = {}
    arm_names = ('bm25_1hop', 'bounded_max', 'bounded_target_degree', 'bounded_combined',
                 'fts5', 'fts5_facets', 'fts5_oracle')
    orders: dict[str, list[list[str]]] = {name: [] for name in arm_names}
    try:
        for query in queries:
            version = query['version']
            expected_sha = _require_expected_sha(query)
            resolved_path = _resolve_attempt3_snapshot_path(snapshots_dir, query)
            if resolved_path in verified_paths:
                cached_version, cached_sha = verified_paths[resolved_path]
                if cached_sha != expected_sha:
                    raise ValueError(
                        f'snapshot sha256 mismatch for {version!r} ({resolved_path}): '
                        f'expected {expected_sha}, got {cached_sha}'
                    )
                if cached_version != version:
                    raise ValueError(
                        f'snapshot version mismatch for {resolved_path}: '
                        f'expected {version!r}, got {cached_version!r}'
                    )
                key = (version, cached_sha)
            else:
                path, doc, actual_sha = _load_attempt3_snapshot(snapshots_dir, query)
                if version in version_digests and version_digests[version] != actual_sha:
                    raise ValueError(
                        f'conflicting snapshot digests for version {version!r}: '
                        f'{version_digests[version]} vs {actual_sha}'
                    )
                version_digests[version] = actual_sha
                verified_paths[path] = (version, actual_sha)
                key = (version, actual_sha)
                if key not in readers:
                    snapshots[actual_sha] = doc
                    readers[key] = production.Knowledge.from_dict(doc, version)
                    indexes[key] = FTS5Index(doc)
            reader, index = readers[key], indexes[key]
            text = query['query']
            gold = [*query.get('acceptable_fact_ids', ()), *query.get('acceptable_article_ids', ())]
            orders['bm25_1hop'].append([hit['id'] for hit in reader.query(text)['hits']])
            orders['bounded_max'].append(rank_bounded_1hop(reader, text, mode='max', limit=LIMIT))
            orders['bounded_target_degree'].append(rank_bounded_1hop(reader, text, mode='target_degree', limit=LIMIT))
            orders['bounded_combined'].append(rank_bounded_1hop(reader, text, mode='combined', limit=LIMIT))
            orders['fts5'].append(index.search(text, facets=False, limit=LIMIT))
            orders['fts5_facets'].append(index.search(text, facets=True, limit=LIMIT))
            orders['fts5_oracle'].append(index.search(text, facets={'gold_ids': gold}, limit=LIMIT))
    finally:
        for index in indexes.values():
            index.close()
    feasible = [name for name in arm_names if name != 'fts5_oracle']
    evaluated = evaluate_adjudicated_queries(queries, orders, snapshots=snapshots)
    ref = max(
        feasible,
        key=lambda name: tuple(reversed(evaluated['arms'][name]['overall']['fact_hits'])),
    )
    evaluated = evaluate_adjudicated_queries(queries, orders, snapshots=snapshots, reference=ref)
    evaluated['schema'] = 'attempt3-lexical-benchmark/1'
    return evaluated


def attempt3_markdown(result: dict) -> str:
    lines = [
        f'# Attempt 3 lexical retrieval evaluation (reference: `{result["reference"]}`, {result["queries"]} queries)',
        '',
        '| Arm | Fact Recall@1/3/10 (avail) | Article Recall@1/3/10 | Combined MRR | Read MRR | Stale | Abstention precision |',
        '| --- | --- | --- | ---: | ---: | ---: | --- |',
    ]
    pct3 = lambda xs: '/'.join(f'{100 * x:.1f}%' if x is not None else '—' for x in xs)  # noqa: E731
    for name, arm in result['arms'].items():
        o = arm['overall']
        abs_prec = f'{o["correct_abstentions"]}/{o["abstentions"]} ({100 * o["abstention_precision"]:.1f}%)' if o['abstentions'] else '—'
        read_mrr = f'{o["read_proxy_mrr"]:.4f}' if o['read_proxy_mrr'] is not None else '—'
        lines.append(
            f'| `{name}` | {pct3(o["fact_recall_available"])} | {pct3(o["article_recall"])} | '
            f'{o["combined_mrr"]:.4f} | {read_mrr} | {o["stale"]} | {abs_prec} |'
        )
    return '\n'.join(lines) + '\n'


# Multi-lineage fusion, routing, selective abstention, and zero-dep evaluator (#1423).

_MULTILIN_ARMS = ('bm25_1hop', 'bounded_max', 'fts5', 'fts5_facets', 'lex_rrf')


def rrf_fuse(
    channels: list[tuple[list[str], float]],
    *,
    k: int = 10,
    limit: int | None = LIMIT,
    preserve_articles: set[str] | frozenset[str] | None = None,
    preserve_from: list[str] | None = None,
    preserve_slots: int = 3,
) -> tuple[list[str], float]:
    """Weighted Reciprocal Rank Fusion (`w / (k + rank)`) with optional article-slot preservation."""
    if isinstance(k, bool) or not isinstance(k, int) or k <= 0:
        raise ValueError(f'rrf_fuse requires integer k > 0; got {k!r}')
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 0):
        raise ValueError(f'rrf_fuse requires integer limit >= 0 or None; got {limit!r}')
    if isinstance(preserve_slots, bool) or not isinstance(preserve_slots, int) or preserve_slots < 0:
        raise ValueError(f'rrf_fuse requires integer preserve_slots >= 0; got {preserve_slots!r}')

    tally: dict[str, float] = {}
    first_seen: dict[str, int] = {}
    seen_counter = 0
    for channel_ids, weight in channels:
        if isinstance(weight, bool) or not isinstance(weight, (int, float)) or not math.isfinite(weight) or weight < 0:
            raise ValueError(f'rrf_fuse requires finite weight >= 0; got {weight!r}')
        seen_in_channel: set[str] = set()
        for rank, rid in enumerate(channel_ids, 1):
            if rid in seen_in_channel:
                continue
            seen_in_channel.add(rid)
            if rid not in first_seen:
                first_seen[rid] = seen_counter
                seen_counter += 1
            tally[rid] = tally.get(rid, 0.0) + float(weight) / (k + rank)

    order = sorted(tally, key=lambda rid: (-tally[rid], first_seen[rid]))
    if len(order) > 1 and tally[order[0]] > 0.0:
        margin = (tally[order[0]] - tally[order[1]]) / tally[order[0]]
    elif len(order) == 1 and tally[order[0]] > 0.0:
        margin = 1.0
    else:
        margin = 0.0

    if preserve_articles and preserve_from and preserve_slots > 0:
        effective_slots = preserve_slots if limit is None else min(preserve_slots, limit)
        keep: dict[int, str] = {}
        kept_ids: set[str] = set()
        for slot, rid in enumerate(preserve_from[:effective_slots]):
            if rid in preserve_articles and rid not in kept_ids:
                if rid not in tally:
                    raise ValueError(
                        f'rrf_fuse protected article {rid!r} at slot {slot} is absent from fusion channels'
                    )
                keep[slot] = rid
                kept_ids.add(rid)
        if keep:
            if max(keep) >= len(order):
                raise ValueError(
                    f'rrf_fuse fusion union of size {len(order)} cannot honor protected article slot {max(keep)}'
                )
            remaining = iter(rid for rid in order if rid not in kept_ids)
            order = [keep[i] if i in keep else next(remaining) for i in range(len(order))]

    if limit is not None:
        order = order[:limit]
    return order, margin


def bm25_margin_route(
    reader: production.Knowledge | _HistoricalKnowledge,
    query: str,
    *,
    threshold: float,
    limit: int | None = LIMIT,
) -> tuple[list[str], float, bool]:
    """AgentIR-style BM25+1hop top-1 margin router (`1 - s2 / s1 >= threshold` bypasses escalation)."""
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not math.isfinite(threshold):
        raise ValueError(f'bm25_margin_route requires finite threshold; got {threshold!r}')
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 0):
        raise ValueError(f'bm25_margin_route requires integer limit >= 0 or None; got {limit!r}')

    scores = reader._one_hop(query)
    pairs = sorted(
        (-s, i) for i, s in enumerate(scores)
        if s > 0 and not reader.records[i]['shadowed_by']
    )
    if pairs:
        bm_hits = [reader.records[i]['id'] for _, i in pairs]
        if len(pairs) > 1:
            s1, s2 = -pairs[0][0], -pairs[1][0]
            bm_margin = 1.0 - (s2 / s1)
        else:
            bm_margin = 1.0
    else:
        bm_hits = [hit['id'] for hit in reader.query(query)['hits']]
        bm_margin = 0.0
    if limit is not None:
        bm_hits = bm_hits[:limit]
    should_escalate = not (bool(pairs) and bool(bm_hits) and bm_margin >= threshold)
    return bm_hits, bm_margin, should_escalate


def _validate_abstention_rank(value: Any, field: str, idx: int) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f'rows[{idx}].{field} must be a positive integer or None; got {value!r}')
    return value


def _validate_abstention_float(value: Any, field: str, idx: int) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'rows[{idx}].{field} must be a finite number; got {value!r}')
    return float(value)


def evaluate_abstention_curve(
    rows: list[dict],
    *,
    sim_thresholds: list[float] | tuple[float, ...],
    margin_thresholds: list[float] | tuple[float, ...],
    zero_lexical_options: tuple[bool, ...] = (False, True),
    min_precision: float = 0.85,
) -> dict:
    """Evaluate selective abstention over `(cos_t, margin_t, use_zero)` and select `best_zero_loss`."""
    if (
        isinstance(min_precision, bool)
        or not isinstance(min_precision, (int, float))
        or not math.isfinite(min_precision)
        or not (0.0 <= min_precision <= 1.0)
    ):
        raise ValueError(f'min_precision must be in [0, 1]; got {min_precision!r}')
    for name, vals in (('sim_thresholds', sim_thresholds), ('margin_thresholds', margin_thresholds)):
        for value in vals:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f'{name} must contain finite numbers; got {value!r}')
    for opt in zero_lexical_options:
        if not isinstance(opt, bool):
            raise ValueError(f'zero_lexical_options must contain booleans; got {opt!r}')

    validated: list[tuple[bool, bool, float, float, int | None, int | None, int | None]] = []
    required_keys = ('available', 'lexical_zero', 'max_sim', 'rrf_margin', 'fact_rank', 'article_rank', 'read_rank')
    for idx, row in enumerate(rows):
        for req_key in required_keys:
            if req_key not in row:
                raise ValueError(f'rows[{idx}] missing required key {req_key!r}')
        avail_flag = row['available']
        if not isinstance(avail_flag, bool):
            raise ValueError(f'rows[{idx}].available must be bool; got {avail_flag!r}')
        lex_zero = row['lexical_zero']
        if not isinstance(lex_zero, bool):
            raise ValueError(f'rows[{idx}].lexical_zero must be bool; got {lex_zero!r}')
        max_sim = _validate_abstention_float(row['max_sim'], 'max_sim', idx)
        rrf_margin = _validate_abstention_float(row['rrf_margin'], 'rrf_margin', idx)
        f_rank = _validate_abstention_rank(row['fact_rank'], 'fact_rank', idx)
        a_rank = _validate_abstention_rank(row['article_rank'], 'article_rank', idx)
        r_rank = _validate_abstention_rank(row['read_rank'], 'read_rank', idx)
        validated.append((avail_flag, lex_zero, max_sim, rrf_margin, f_rank, a_rank, r_rank))

    n = len(validated)
    available = sum(item[0] for item in validated)
    unavailable = n - available
    grid: list[dict] = []
    feasible: list[tuple[tuple, dict]] = []

    for cos_t in sim_thresholds:
        for margin_t in margin_thresholds:
            for use_zero in zero_lexical_options:
                abstentions = 0
                correct_abstentions = 0
                lost_fact_at_3 = 0
                lost_fact_at_10 = 0
                lost_article_at_3 = 0
                lost_read_at_10 = 0
                for avail_flag, lex_zero, max_sim, rrf_margin, f_rank, a_rank, r_rank in validated:
                    abstained = (use_zero and lex_zero) or (
                        max_sim <= cos_t and rrf_margin <= margin_t
                    )
                    if not abstained:
                        continue
                    abstentions += 1
                    if not avail_flag:
                        correct_abstentions += 1
                    if f_rank is not None:
                        if f_rank <= 3:
                            lost_fact_at_3 += 1
                        if f_rank <= 10:
                            lost_fact_at_10 += 1
                    if a_rank is not None and a_rank <= 3:
                        lost_article_at_3 += 1
                    if r_rank is not None and r_rank <= 10:
                        lost_read_at_10 += 1

                precision = correct_abstentions / abstentions if abstentions else None
                unavail_rate = correct_abstentions / unavailable if unavailable else None
                point = dict(
                    cos_t=cos_t,
                    margin_t=margin_t,
                    use_zero=use_zero,
                    abstentions=abstentions,
                    correct_abstentions=correct_abstentions,
                    abstention_precision=precision,
                    unavailable_abstention_rate=unavail_rate,
                    lost_fact_at_3=lost_fact_at_3,
                    lost_fact_at_10=lost_fact_at_10,
                    lost_article_at_3=lost_article_at_3,
                    lost_read_at_10=lost_read_at_10,
                )
                grid.append(point)
                if (
                    abstentions > 0
                    and precision is not None
                    and precision >= min_precision
                    and lost_fact_at_10 == 0
                    and lost_fact_at_3 == 0
                ):
                    score = (
                        correct_abstentions,
                        precision,
                        -(lost_article_at_3 + lost_read_at_10),
                        int(use_zero),
                        -cos_t,
                        -margin_t,
                    )
                    feasible.append((score, point))

    best_zero_loss = max(feasible, key=lambda item: item[0])[1] if feasible else None
    return dict(
        n=n,
        available=available,
        unavailable=unavailable,
        min_precision=min_precision,
        grid=grid,
        best_zero_loss=best_zero_loss,
    )


def _resolve_multilin_snapshot_path(snapshots_root: Path, query: dict) -> Path:
    rel = query.get('snapshot')
    if not isinstance(rel, str) or not rel or '\\' in rel:
        raise ValueError(f'relative snapshot path required for sealed adjudication {query.get("version")!r}: got {rel!r}')
    rel_path = Path(rel)
    if rel_path.is_absolute() or '..' in rel_path.parts:
        raise ValueError(f'snapshot path must stay strictly relative inside snapshots_root: {rel!r}')
    root = snapshots_root.resolve()
    candidate = (root / rel_path).resolve()
    if candidate == root or not candidate.is_relative_to(root):
        raise ValueError(f'snapshot path escapes snapshots_root: {rel!r} -> {candidate}')
    if not candidate.is_file():
        raise FileNotFoundError(f'snapshot missing for {query.get("version")!r}: {candidate}')
    return candidate


def _best_lexical_arm(evaluated: dict) -> str:
    return max(
        _MULTILIN_ARMS,
        key=lambda name: tuple(reversed(evaluated['arms'][name]['overall']['fact_hits'])),
    )


def run_multilin_lexical(
    adjudications_path: Path,
    snapshots_root: Path,
    *,
    group_field: str = 'lineage',
) -> dict:
    """Evaluate 5 zero-dep lexical arms across multi-lineage adjudicated snapshots (`delivered-knowledge/1..7`)."""
    payload = json.loads(adjudications_path.read_text(encoding='utf-8'))
    queries = payload['queries'] if isinstance(payload, dict) else payload
    snapshots: dict[Any, dict] = {}
    readers: dict[tuple[Path, str], production.Knowledge | _HistoricalKnowledge] = {}
    indexes: dict[tuple[Path, str], FTS5Index] = {}
    verified_paths: dict[Path, tuple[object, str, object]] = {}
    orders: dict[str, list[list[str]]] = {name: [] for name in _MULTILIN_ARMS}
    query_keys: list[tuple[Path, str]] = []

    try:
        for query in queries:
            version = query['version']
            expected_sha = _require_expected_sha(query)
            resolved_path = _resolve_multilin_snapshot_path(snapshots_root, query)
            if resolved_path in verified_paths:
                cached_version, cached_sha, cached_schema = verified_paths[resolved_path]
                if cached_sha != expected_sha:
                    raise ValueError(
                        f'snapshot sha256 mismatch for {version!r} ({resolved_path}): '
                        f'expected {expected_sha}, got {cached_sha}'
                    )
                if cached_version != version:
                    raise ValueError(
                        f'snapshot version mismatch for {resolved_path}: '
                        f'expected {version!r}, got {cached_version!r}'
                    )
                expected_schema = query.get('delivered_schema')
                if expected_schema is not None and cached_schema != expected_schema:
                    raise ValueError(
                        f'snapshot schema mismatch for {resolved_path}: '
                        f'expected {expected_schema!r}, got {cached_schema!r}'
                    )
                key = (resolved_path, cached_sha)
            else:
                raw = resolved_path.read_bytes()
                actual_sha = hashlib.sha256(raw).hexdigest()
                if actual_sha != expected_sha:
                    raise ValueError(
                        f'snapshot sha256 mismatch for {version!r} ({resolved_path}): '
                        f'expected {expected_sha}, got {actual_sha}'
                    )
                doc = json.loads(raw.decode('utf-8'))
                if doc.get('version') != version:
                    raise ValueError(
                        f'snapshot version mismatch for {resolved_path}: '
                        f'expected {version!r}, got {doc.get("version")!r}'
                    )
                expected_schema = query.get('delivered_schema')
                if expected_schema is not None and doc.get('schema') != expected_schema:
                    raise ValueError(
                        f'snapshot schema mismatch for {resolved_path}: '
                        f'expected {expected_schema!r}, got {doc.get("schema")!r}'
                    )
                reader, snap_doc = _open_snapshot_reader(doc, str(resolved_path))
                verified_paths[resolved_path] = (doc.get('version'), actual_sha, doc.get('schema'))
                key = (resolved_path, actual_sha)
                readers[key] = reader
                indexes[key] = FTS5Index(snap_doc)
                snapshots[actual_sha] = snap_doc
            snapshots[(query['snapshot'], version)] = snapshots[expected_sha]

            reader, index = readers[key], indexes[key]
            text = query['query']
            bm_hits = [hit['id'] for hit in reader.query(text)['hits']]
            bounded_hits = rank_bounded_1hop(reader, text, mode='max', limit=LIMIT)
            fts5_hits = index.search(text, facets=False, limit=LIMIT)
            fts5_facets_hits = index.search(text, facets=True, limit=LIMIT)
            lex_rrf_hits, _ = rrf_fuse([(bm_hits, 1.0), (fts5_facets_hits, 1.0)], k=10, limit=LIMIT)

            orders['bm25_1hop'].append(bm_hits)
            orders['bounded_max'].append(bounded_hits)
            orders['fts5'].append(fts5_hits)
            orders['fts5_facets'].append(fts5_facets_hits)
            orders['lex_rrf'].append(lex_rrf_hits)
            query_keys.append(key)
    finally:
        for index in indexes.values():
            index.close()

    pooled = evaluate_adjudicated_queries(queries, orders, snapshots=snapshots, reference='fts5_facets')
    grouped_indices: dict[str, list[int]] = defaultdict(list)
    for idx, query in enumerate(queries):
        group_name = query.get(group_field) or 'default'
        grouped_indices[str(group_name)].append(idx)

    groups: dict[str, dict] = {}
    for group_name, indices in grouped_indices.items():
        g_queries = [queries[i] for i in indices]
        g_orders = {arm: [orders[arm][i] for i in indices] for arm in _MULTILIN_ARMS}
        g_eval = evaluate_adjudicated_queries(g_queries, g_orders, snapshots=snapshots, reference='fts5_facets')
        groups[group_name] = dict(
            queries=len(g_queries),
            snapshots=len({query_keys[i][0] for i in indices}),
            digests=len({query_keys[i][1] for i in indices}),
            reference='fts5_facets',
            best_observed_lexical=_best_lexical_arm(g_eval),
            arms=g_eval['arms'],
        )

    return dict(
        schema='multilin-lexical-benchmark/1',
        group_field=group_field,
        queries=len(queries),
        snapshots=len({k[0] for k in query_keys}),
        digests=len({k[1] for k in query_keys}),
        reference='fts5_facets',
        best_observed_lexical=_best_lexical_arm(pooled),
        arms=pooled['arms'],
        groups=groups,
    )


def multilin_markdown(result: dict) -> str:
    lines = [
        f'# Multi-lineage lexical retrieval evaluation (reference: `{result["reference"]}`, '
        f'{result["queries"]} queries, {len(result["groups"])} groups; '
        f'best observed: `{result["best_observed_lexical"]}`)',
        '',
        '| Arm | Fact Recall@1/3/10 (avail) | Article Recall@1/3/10 | Combined MRR | Read MRR | Stale | Abstention precision | Net@10 / Δ@3 pp |',
        '| --- | --- | --- | ---: | ---: | ---: | --- | --- |',
    ]
    pct3 = lambda xs: '/'.join(f'{100 * x:.2f}%' if x is not None else '—' for x in xs)  # noqa: E731
    for name, arm in result['arms'].items():
        o = arm['overall']
        vs = arm['vs_reference']
        abs_prec = f'{o["correct_abstentions"]}/{o["abstentions"]} ({100 * o["abstention_precision"]:.2f}%)' if o['abstentions'] else '—'
        read_mrr = f'{o["read_proxy_mrr"]:.4f}' if o['read_proxy_mrr'] is not None else '—'
        combined_mrr = f'{o["combined_mrr"]:.4f}' if o['combined_mrr'] is not None else '—'
        lines.append(
            f'| `{name}` | {pct3(o["fact_recall_available"])} | {pct3(o["article_recall"])} | '
            f'{combined_mrr} | {read_mrr} | {o["stale"]}/{o["stale_including_misses"]} | {abs_prec} | '
            f'{vs["10"]["net"]:+d} / {vs["lift_available_pp"]:+.2f} pp |'
        )
    if result['groups']:
        lines += [
            '',
            f'## Per-{result["group_field"]} summary ({len(result["groups"])} groups)',
            '',
            '| Group | Queries | Avail | Best lexical | `bm25_1hop` Fact@1/3/10 | `fts5_facets` Fact@1/3/10 | `lex_rrf` Fact@1/3/10 |',
            '| --- | ---: | ---: | --- | --- | --- | --- |',
        ]
        for group_name, group in result['groups'].items():
            g_arms = group['arms']
            avail = g_arms['bm25_1hop']['overall']['available']
            lines.append(
                f'| `{group_name}` | {group["queries"]} | {avail} | `{group["best_observed_lexical"]}` | '
                + ' | '.join(pct3(g_arms[a]['overall']['fact_recall_available']) for a in ('bm25_1hop', 'fts5_facets', 'lex_rrf'))
                + ' |'
            )
    return '\n'.join(lines) + '\n'


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--evidence', type=Path, help='the sealed evidence store (default: the main checkout\'s)')
    parser.add_argument('--repeat', type=int, default=50, help='timing repetitions of every query (default 50)')
    parser.add_argument('--porter2', action='store_true', help='also measure the optional English Porter2 arm')
    parser.add_argument('--snapshot', type=Path, help='run explicit queries against one current delivered snapshot (JSON)')
    parser.add_argument('--query', action='append', help='query for --snapshot; repeat to add queries')
    parser.add_argument('--attempt3-adjudications', type=Path, help='evaluate zero-dep lexical arms on adjudicated queries (JSON)')
    parser.add_argument('--attempt3-snapshots', type=Path, help='directory holding snapshots for --attempt3-adjudications')
    parser.add_argument('--multilin-adjudications', type=Path,
                        help='evaluate zero-dep lexical arms across multi-lineage adjudicated queries (JSON)')
    parser.add_argument('--snapshots-root', type=Path,
                        help='root directory holding snapshots for --multilin-adjudications')
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--json', action='store_true')
    output.add_argument('--markdown', action='store_true')
    args = parser.parse_args(argv)
    if args.multilin_adjudications is not None or args.snapshots_root is not None:
        if args.multilin_adjudications is None or args.snapshots_root is None:
            parser.error('--multilin-adjudications and --snapshots-root must be passed together')
        if (
            args.attempt3_adjudications is not None
            or args.attempt3_snapshots is not None
            or args.snapshot is not None
            or args.query is not None
            or args.evidence is not None
            or args.porter2
        ):
            parser.error(
                '--multilin-adjudications cannot be combined with '
                '--attempt3-adjudications, --attempt3-snapshots, --snapshot, --query, --evidence, or --porter2'
            )
        result = run_multilin_lexical(args.multilin_adjudications, args.snapshots_root)
        print(json.dumps(result, indent=2) if args.json else multilin_markdown(result), end='' if not args.json else '\n')
        return 0
    if args.attempt3_adjudications is not None or args.attempt3_snapshots is not None:
        if args.attempt3_adjudications is None or args.attempt3_snapshots is None:
            parser.error('--attempt3-adjudications and --attempt3-snapshots must be passed together')
        if args.snapshot is not None or args.query is not None or args.evidence is not None or args.porter2:
            parser.error('--attempt3-adjudications cannot be combined with --snapshot, --query, --evidence, or --porter2')
        result = run_attempt3_lexical(args.attempt3_adjudications, args.attempt3_snapshots)
        print(json.dumps(result, indent=2) if args.json else attempt3_markdown(result), end='' if not args.json else '\n')
        return 0
    if args.snapshot is not None:
        if not args.query or args.evidence is not None or args.porter2 or args.markdown:
            parser.error('--snapshot requires --query and emits the current production query results as JSON')
        knowledge = production.Knowledge(args.snapshot)
        print(json.dumps(dict(delivered_schema=knowledge.value['schema'], version=knowledge.value['version'],
                              articles=len(knowledge.value['articles']), facts=len(knowledge.value['facts']),
                              queries=[knowledge.query(query) for query in args.query]), indent=2))
        return 0
    if args.query is not None:
        parser.error('--query requires --snapshot')
    if args.evidence is None:
        from tools.evidence import default_store
        args.evidence = default_store()
    fold = None
    if args.porter2:
        try:
            import snowballstemmer
        except ModuleNotFoundError as error:
            if error.name != 'snowballstemmer':
                raise
            parser.error('--porter2 requires the optional snowballstemmer package in this Python environment')
        english = snowballstemmer.stemmer('english')

        def fold(word: str) -> str:
            return english.stemWord(word.casefold())

    result = benchmark(args.evidence, max(1, args.repeat), porter2=fold)
    print(json.dumps(result, indent=2) if args.json else markdown(result), end='' if not args.json else '\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
