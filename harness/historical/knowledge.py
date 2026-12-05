"""Frozen delivered-knowledge/4 validation for sealed campaign-run/14 evidence.

Ported from the historical player reader at dd4ea04c. The historical reader owns
this archive contract independently of the live player and its schema.
"""
from __future__ import annotations

from collections import defaultdict
import math
import re

SCHEMA = 'delivered-knowledge/4'
MAX_SAFE_INT = (1 << 53) - 1
FIELDS = frozenset(('schema', 'version', 'commit', 'repository_id', 'coverage', 'frame_clocks', 'articles', 'facts', 'history'))
# `\Z`, never `$`: `$` also matches before a final newline, so `fullmatch` alone would not refuse `v1\n`.
VERSION = re.compile(r'v(0|[1-9][0-9]*)\Z')
COMMIT = re.compile(r'[0-9a-f]{40}\Z')
IDENTIFIER = re.compile(r'[a-z0-9][a-z0-9-]{0,63}\Z')
REVISION = re.compile(r'([a-z0-9][a-z0-9-]{0,63})@v(0|[1-9][0-9]*)\Z')
SOURCE = re.compile(r'[0-9a-f]{32}-[1-9][0-9]*\Z')
ALIAS = re.compile(r's(?:0[1-9]|[1-9][0-9]+)\Z')
TAG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*\Z')
AXIS = re.compile(r'[a-z][a-z0-9_]{0,31}\Z')
ASCII = re.compile(r'[ -~]{1,64}\Z')
CONTROL_CHARS = re.compile(r'[\x00-\x1f\x7f]')
STATEMENT_KINDS = frozenset(('observation', 'state', 'outcome', 'inference', 'synthesis'))
LIFECYCLE_STATES = frozenset(('active', 'contested'))
BRANCH_RELATIONS = frozenset(('same', 'inherited', 'unknown'))
RELATIONS = frozenset(('depends_on', 'contradicts', 'part_of', 'see_also'))
REASONS = frozenset(('restated', 'narrowed', 'corrected', 'changed'))
EMPTY_HISTORY = {'replaced': {}, 'ended': [], 'retracted': []}


def _safe_digits(digits: str) -> int | None:
    if len(digits) > 16:
        return None
    number = int(digits)
    return number if 0 <= number <= MAX_SAFE_INT else None


def _safe_nonneg_int(value: object) -> bool:
    if type(value) is int:
        return 0 <= value <= MAX_SAFE_INT
    if isinstance(value, float):
        return math.isfinite(value) and value.is_integer() and 0.0 <= value <= MAX_SAFE_INT and 0 <= int(value) <= MAX_SAFE_INT
    return False


def version_number(version: object) -> int | None:
    """The number N of a published version `vN` within 0..2**53-1, else None."""
    if not isinstance(version, str):
        return None
    match = VERSION.fullmatch(version)
    return _safe_digits(match.group(1)) if match is not None else None


def revision_parts(value: object) -> tuple[str, int] | None:
    """The `(slug, number)` of `<slug>@vM` with `0 <= M <= 2**53-1`, else None."""
    if not isinstance(value, str):
        return None
    match = REVISION.fullmatch(value)
    if match is None:
        return None
    number = _safe_digits(match.group(2))
    return None if number is None else (match.group(1), number)


COVERAGE_FIELDS = frozenset(('schema', 'session', 'actor', 'last_step'))
POSITION_REQUIRED = frozenset(('session', 'actor', 'step', 'order'))
POSITION_FIELDS = POSITION_REQUIRED | {'clock_label', 'prior_clock'}
FLAGS = ('needs_review', 'unverified_branch')
SHARED_FIELDS = frozenset(('id', 'tags', 'scope', 'branch_relation', 'lifecycle_state', 'stale_citations', *FLAGS,
                           'links', 'backlinks', 'shadowed_by', 'contradicted_by'))
ARTICLE_FIELDS = SHARED_FIELDS | {'revision', 'title', 'lead', 'body', 'last_confirmed'}
FACT_REQUIRED = SHARED_FIELDS | {'statement_kind', 'text', 'cited_by_articles', 'citation_source_ids', 'seen'}
FACT_FIELDS = FACT_REQUIRED | {'subject', 'when', 'state_key', 'anchor', 'anchor_display', 'depiction_source_id'}


def _matches(pattern: re.Pattern, value: object) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _member(value: object, allowed: frozenset[str]) -> bool:
    """A string in `allowed`. The type is checked first, so an unhashable JSON value is refused, never a `TypeError`."""
    return isinstance(value, str) and value in allowed


def _valid_utf8(value: object) -> bool:
    """Reject unpaired UTF-16 surrogates (which JSON `\\uD800` escapes allow but UTF-8 encoding rejects)."""
    return isinstance(value, str) and not any(0xD800 <= ord(ch) <= 0xDFFF for ch in value)


def _nonblank(value: object) -> bool:
    return _valid_utf8(value) and bool(value.strip())


def _clock_label(value: object) -> bool:
    return (_nonblank(value) and 1 <= len(value) <= 64 and CONTROL_CHARS.search(value) is None)


def _prior_clock(value: object) -> bool:
    return (isinstance(value, dict) and set(value) == {'label', 'step_offset'}
            and _clock_label(value['label'])
            and _safe_nonneg_int(value['step_offset']) and int(value['step_offset']) >= 1)


def _identifier(value: str) -> bool:
    return IDENTIFIER.fullmatch(value) is not None


def _distinct(value: object, allowed=None, *, nonempty: bool = False) -> bool:
    """A list of distinct strings, each in `allowed` when given (a set, or a predicate). Strings are checked before
    the set is built, so an unhashable member is refused, never a `TypeError`."""
    if not isinstance(value, list) or (nonempty and not value) or not all(isinstance(v, str) for v in value):
        return False
    if len(set(value)) != len(value):
        return False
    return allowed is None or all((allowed(v) if callable(allowed) else v in allowed) for v in value)


def _coverage(value: object) -> bool:
    return value is None or (
        isinstance(value, dict) and set(value) == COVERAGE_FIELDS and value['schema'] == 'curator-coverage/2'
        and _matches(ALIAS, value['session']) and (value['actor'] is None or _nonblank(value['actor']))
        and (value['last_step'] is None or _safe_nonneg_int(value['last_step'])))


def _position(value: object) -> bool:
    if not isinstance(value, dict) or not POSITION_REQUIRED <= set(value) <= POSITION_FIELDS:
        return False
    if 'clock_label' in value and 'prior_clock' in value:
        return False
    if 'clock_label' in value and not _clock_label(value['clock_label']):
        return False
    if 'prior_clock' in value and not _prior_clock(value['prior_clock']):
        return False
    return (_matches(ALIAS, value['session']) and _nonblank(value['actor']) and _safe_nonneg_int(value['step'])
            and isinstance(value['order'], list) and len(value['order']) == 3
            and _safe_nonneg_int(value['order'][0]) and _valid_utf8(value['order'][1])
            and _safe_nonneg_int(value['order'][2]))


def _frame_clocks(value: object, cited_sources: set[str]) -> bool:
    if not isinstance(value, dict):
        return False
    for frame_id, label in value.items():
        if not _matches(SOURCE, frame_id) or not _clock_label(label):
            return False
        if frame_id not in cited_sources:
            return False
    return True


def _tags(value: object) -> bool:
    return _distinct(value, lambda t: len(t) <= 32 and TAG.fullmatch(t) is not None) and len(value) <= 8


def _scope(value: object) -> bool:
    """1..8 axes including `game`; a world-bound record's `world` is delivered as null, and `lineage` is reserved."""
    return (isinstance(value, dict) and 1 <= len(value) <= 8 and 'game' in value
            and all(_matches(AXIS, k) and k != 'lineage' and (v is None if k == 'world' else _matches(ASCII, v))
                    for k, v in value.items()))


def _links(value: object, end: str, owner: str, public, *, delivered_keys=None, own_key: str | None = None) -> bool:
    """Distinct typed links to other records (or `state_key`s for outgoing `depends_on`)."""
    if not isinstance(value, list):
        return False
    pairs = set()
    for link in value:
        if (not isinstance(link, dict) or set(link) != {'rel', end} or not _member(link['rel'], RELATIONS)
                or not isinstance(link[end], str) or link[end] == owner):
            return False
        target = link[end]
        if end == 'target' and link['rel'] == 'depends_on' and delivered_keys is not None:
            if target == own_key:
                return False
            if not (public(target) or delivered_keys(target)):
                return False
        elif not public(target):
            return False
        pairs.add((link['rel'], target))
    return len(pairs) == len(value)


def _record(value: dict, public, history, *, delivered_keys=None) -> bool:
    """The fields articles and facts share, checked against predicates for the public set `P` and the public history
    set `H`. A world-bound record of unknown lineage is always delivered `unverified_branch`."""
    owner = value['id']
    if not _matches(IDENTIFIER, owner):
        return False
    bound = isinstance(value['scope'], dict) and 'world' in value['scope']
    own_key = value.get('state_key') if isinstance(value.get('state_key'), str) else None

    def others(other: str) -> bool:
        return other != owner and public(other)
    return (_tags(value['tags']) and _scope(value['scope'])
            and (_member(value['branch_relation'], BRANCH_RELATIONS) if bound
                 else value['branch_relation'] is None and value['unverified_branch'] is False)
            and _member(value['lifecycle_state'], LIFECYCLE_STATES) and all(type(value[flag]) is bool for flag in FLAGS)
            and (value['branch_relation'] != 'unknown' or value['unverified_branch'] is True)
            and _distinct(value['stale_citations'], history)
            and _links(value['links'], 'target', owner, public, delivered_keys=delivered_keys, own_key=own_key)
            and _links(value['backlinks'], 'source', owner, public)
            and _distinct(value['shadowed_by'], others) and _distinct(value['contradicted_by'], others))


def _article(value: object, facts, public, history, version: int, *, delivered_keys=None) -> bool:
    """An article whose revision `<slug>@vM` is no later than the file's version `vN` (M <= N)."""
    if not isinstance(value, dict) or set(value) != ARTICLE_FIELDS:
        return False
    revision = revision_parts(value['revision'])
    return (revision is not None and revision[0] == value['id'] and revision[1] <= version
            and _nonblank(value['title']) and _nonblank(value['lead']) and _position(value['last_confirmed'])
            and isinstance(value['body'], list) and bool(value['body'])
            and all(isinstance(c, dict) and set(c) == {'text', 'facts'} and _nonblank(c['text'])
                    and _distinct(c['facts'], facts, nonempty=True) for c in value['body'])
            and _record(value, public, history, delivered_keys=delivered_keys))


def _fact(value: object, articles, public, history, *, delivered_keys=None) -> bool:
    if not isinstance(value, dict) or not FACT_REQUIRED <= set(value) <= FACT_FIELDS:
        return False
    bound = isinstance(value['scope'], dict) and 'world' in value['scope']
    kind = value['statement_kind']
    if not _member(kind, STATEMENT_KINDS):
        return False
    if kind == 'state' and (not bound or 'state_key' not in value):
        return False
    if 'state_key' in value:
        if not bound or kind not in ('state', 'synthesis') or not _matches(IDENTIFIER, value['state_key']):
            return False
    if 'anchor' in value:
        if (not bound or not _matches(IDENTIFIER, value['anchor'])
                or value['anchor'] == value.get('state_key')
                or 'anchor_display' not in value or not _nonblank(value['anchor_display'])):
            return False
    elif 'anchor_display' in value:
        return False
    if 'depiction_source_id' in value:
        if not _matches(SOURCE, value['depiction_source_id']):
            return False
        if not isinstance(value['citation_source_ids'], list) or value['depiction_source_id'] not in value['citation_source_ids']:
            return False
    return (_nonblank(value['text']) and ('subject' not in value or _nonblank(value['subject']))
            and ('when' not in value or _nonblank(value['when'])) and _position(value['seen'])
            and _distinct(value['cited_by_articles'], articles)
            and _distinct(value['citation_source_ids'], lambda s: SOURCE.fullmatch(s) is not None, nonempty=True)
            and _record(value, public, history, delivered_keys=delivered_keys))


def _history(value: object, articles: set[str], facts: set[str], revisions: dict[str, int]) -> bool:
    """Old identifiers name only public replacements; `ended` and `retracted` name fact IDs and retired slugs. An
    earlier revision `<slug>@vK` is strictly earlier than the delivered `<slug>@vM` (K < M); `revisions` maps each
    delivered slug to M."""
    if not isinstance(value, dict) or set(value) != set(EMPTY_HISTORY):
        return False
    replaced, ended, retracted = value['replaced'], value['ended'], value['retracted']
    public = articles | facts
    if not isinstance(replaced, dict) or not _distinct(ended, _identifier) or not _distinct(retracted, _identifier):
        return False
    gone = set(ended) | set(retracted)
    if set(ended) & set(retracted) or gone & public:
        return False
    for key, entry in replaced.items():
        if (not isinstance(key, str) or key in public or key in gone or not isinstance(entry, dict)
                or set(entry) != {'reason', 'by'} or not _distinct(entry['by'], nonempty=True)):
            return False
        revision = revision_parts(key)
        if revision is not None:  # An earlier revision of a delivered slug redirects to that slug alone.
            slug, number = revision
            if (entry['reason'] != 'restated' or entry['by'] != [slug] or slug not in articles
                    or slug not in revisions or number >= revisions[slug]):
                return False
        elif not _identifier(key) or not _member(entry['reason'], REASONS) or not set(entry['by']) <= facts:
            return False
    return True


def _classified(records: list[dict], links: set[tuple[str, str, str]]) -> tuple[dict, dict]:
    """`shadowed_by` and `contradicted_by` derived from delivered `contradicts` pairs."""
    by_id = {r['id']: r for r in records}
    shadowed: dict[str, set[str]] = {r['id']: set() for r in records}
    contradicted: dict[str, set[str]] = {r['id']: set() for r in records}
    for pair in {frozenset((source, target)) for source, rel, target in links if rel == 'contradicts'}:
        a, b = (by_id[i] for i in sorted(pair))
        left, right = a['scope'], b['scope']
        if any(left[k] != right[k] for k in left.keys() & right.keys()):
            continue
        general, specific = left.items(), right.items()
        if general < specific:
            shadowed[a['id']].add(b['id'])
        elif specific < general:
            shadowed[b['id']].add(a['id'])
        else:
            contradicted[a['id']].add(b['id'])
            contradicted[b['id']].add(a['id'])
    return shadowed, contradicted


def _derived(articles: list[dict], facts: list[dict]) -> bool:
    """The derived fields agree with what they derive from: `cited_by_articles`, `backlinks` (including expanded
    `state_key` `depends_on` targets), `shadowed_by`, `contradicted_by`, `lifecycle_state`, and inherited
    `unverified_branch` on articles."""
    records = articles + facts
    by_state_key: dict[str, set[str]] = defaultdict(set)
    for f in facts:
        if 'state_key' in f:
            by_state_key[f['state_key']].add(f['id'])
    expected_backlinks: set[tuple[str, str, str]] = set()
    record_links: set[tuple[str, str, str]] = set()
    for r in records:
        for link in r['links']:
            rel, target = link['rel'], link['target']
            if rel == 'depends_on' and target in by_state_key:
                for fid in by_state_key[target]:
                    expected_backlinks.add((r['id'], rel, fid))
            else:
                expected_backlinks.add((r['id'], rel, target))
                record_links.add((r['id'], rel, target))
    if expected_backlinks != {(back['source'], back['rel'], r['id']) for r in records for back in r['backlinks']}:
        return False
    shadowed, contradicted = _classified(records, record_links)
    if any(set(r['shadowed_by']) != shadowed[r['id']] or set(r['contradicted_by']) != contradicted[r['id']]
           for r in records):
        return False
    by_id = {f['id']: f for f in facts}
    contested = {r['id'] for r in records if contradicted[r['id']]}
    citing: dict[str, set[str]] = {f['id']: set() for f in facts}
    for a in articles:
        cited = [by_id[f] for claim in a['body'] for f in claim['facts']]
        for f in cited:
            citing[f['id']].add(a['id'])
        if any(f['unverified_branch'] for f in cited) and a['unverified_branch'] is not True:
            return False
        if any(f['id'] in contested for f in cited):
            contested.add(a['id'])
    if any(set(f['cited_by_articles']) != citing[f['id']] for f in facts):
        return False
    return all(r['lifecycle_state'] == ('contested' if r['id'] in contested else 'active') for r in records)


def valid_archive_delivery(value: object) -> bool:
    if not isinstance(value, dict) or set(value) != FIELDS or value['schema'] != SCHEMA:
        return False
    if not all(isinstance(value[name], list) for name in ('articles', 'facts')):
        return False
    # The empty file names no version, commit, repository, coverage, frame_clocks, record or history.
    if value['version'] is None:
        return (value['commit'] is None and value['repository_id'] is None and value['coverage'] is None
                and value['frame_clocks'] == {} and value['articles'] == [] and value['facts'] == []
                and value['history'] == EMPTY_HISTORY)
    number = version_number(value['version'])
    if number is None or not _matches(COMMIT, value['commit']):
        return False
    if not _matches(COMMIT, value['repository_id']) or not _coverage(value['coverage']):
        return False
    records = value['articles'] + value['facts']
    if not all(isinstance(r, dict) and _matches(IDENTIFIER, r.get('id')) for r in records):
        return False
    articles, facts = {a['id'] for a in value['articles']}, {f['id'] for f in value['facts']}
    if len(articles | facts) != len(records):
        return False
    delivered_keys = {f['state_key'] for f in value['facts'] if isinstance(f.get('state_key'), str)}
    public = articles | facts
    if delivered_keys & public:
        return False
    # Only well-formed revisions enter the map; an article with any other `revision` fails its own check below.
    revisions = {parts[0]: parts[1] for a in value['articles']
                 if (parts := revision_parts(a.get('revision'))) is not None}
    if not _history(value['history'], articles, facts, revisions):
        return False
    history = value['history']
    public_history = set(history['replaced']) | set(history['ended']) | set(history['retracted'])
    if delivered_keys & public_history:
        return False
    cited_sources = {
        src for f in value['facts']
        if isinstance(f.get('citation_source_ids'), list)
        for src in f['citation_source_ids']
        if isinstance(src, str)
    }
    if not _frame_clocks(value['frame_clocks'], cited_sources):
        return False
    return (all(_article(a, facts, public.__contains__, public_history, number,
                         delivered_keys=delivered_keys.__contains__) for a in value['articles'])
            and all(_fact(f, articles, public.__contains__, public_history,
                          delivered_keys=delivered_keys.__contains__) for f in value['facts'])
            and _derived(value['articles'], value['facts']))
