"""Shared helpers for the offline replay and retrieval tools: host text sizing and the read-only projection of a sealed tag.

`chars` and `tokens` size text as the player host does. `export_sealed_v3_tag` projects a sealed `curator-knowledge/4`
tag into `delivered-knowledge/3` without the live exporter, so sealed replays keep working after the live store changes.
"""
from __future__ import annotations

from collections import defaultdict
import json
import os
from pathlib import Path
import subprocess

IMAGE_CHARS = 4_800


def chars(text: str) -> int:
    """Count UTF-16 code units, as the host does."""
    return len(text.encode('utf-16-le')) // 2


def tokens(characters: int) -> int:
    return (2 * characters + 6) // 7  # ceil(chars / 3.5)


class SealedRepository:
    """The sealed curator repository, read at tags only."""

    def __init__(self, path: Path):
        self.path = path

    def git(self, *arguments: str) -> str:
        env = dict(os.environ, GIT_OPTIONAL_LOCKS='0')
        result = subprocess.run(['git', '--no-optional-locks', '-C', str(self.path), *arguments],
                                capture_output=True, text=True, timeout=60, env=env, check=False)
        if result.returncode:
            raise RuntimeError(f'git {" ".join(arguments)}: {result.stderr.strip()}')
        return result.stdout

    def show(self, version: str, path: str) -> str | None:
        try:
            return self.git('show', f'{version}:{path}')
        except RuntimeError:
            return None

    def records(self, version: str) -> list[dict]:
        text = self.show(version, 'facts.jsonl') or ''
        return [json.loads(line) for line in text.splitlines() if line.strip()]


def export_sealed_v3_tag(repo_path: Path, version: str, selection: dict) -> dict:
    """Read-only benchmark projection of a sealed `curator-knowledge/4` tag into `delivered-knowledge/3`.

    Avoids calling the live exporter so sealed `#998` replays continue working after the live store changes.
    """
    repo = SealedRepository(repo_path)
    meta_raw = repo.show(version, 'knowledge.json')
    meta = json.loads(meta_raw) if meta_raw else {}
    if meta.get('schema') != 'curator-knowledge/4':
        raise ValueError(f'{version}: expected sealed curator-knowledge/4, got {meta.get("schema")!r}')
    world = selection['world']
    context = selection.get('context', {})
    if version == 'v0':
        return dict(schema='delivered-knowledge/3', version=None, commit=None, repository_id=None, coverage=None,
                    articles=[], facts=[], history={'replaced': {}, 'ended': [], 'retracted': []})
    commit = repo.git('rev-parse', f'{version}^{{commit}}').strip()
    repo_id = repo.git('rev-parse', 'v0^{commit}').strip()
    coverage = json.loads(repo.git('show', f'{version}:coverage.json'))
    provenance = json.loads(repo.git('show', f'{version}:provenance.json'))
    raw_records = repo.records(version)

    def _applicable(row: dict) -> bool:
        scope = row['scope']
        if 'world' in scope and scope['world'] != world:
            return False
        axes = {k: v for k, v in scope.items() if k not in ('game', 'world', 'lineage')}
        if any(context.get(k) != v for k, v in axes.items()):
            return False
        if 'when' in row:
            reqs = row['when'].get('requires', {})
            if any(k in context and context[k] != v for k, v in reqs.items()):
                return False
        return True

    def _cond_unverified(row: dict) -> bool:
        if 'when' not in row:
            return False
        reqs = row['when'].get('requires', {})
        return not reqs or not reqs.keys() <= context.keys()

    facts_by_id: dict[str, dict] = {}
    articles_list: list[dict] = []
    facts_list: list[dict] = []
    rows_by_id = {r['id']: r for r in raw_records}
    for row in raw_records:
        if 'superseded_by' in row or 'retired' in row or not _applicable(row):
            continue
        scope = dict(row['scope'])
        bound = 'world' in scope
        if bound:
            scope['world'] = None
        if row['record'] == 'fact':
            item = dict(
                id=row['id'], claim_kind=row['claim_kind'], evidence_basis=row['evidence_basis'],
                tags=list(row['tags']), text=row['text'], scope=scope,
                branch_relation='same' if bound else None, lifecycle_state=row['lifecycle_state'],
                stale_citations=[], needs_review=row['needs_review'],
                condition_unverified=_cond_unverified(row), unverified_branch=False,
                links=list(row['links']), backlinks=[], shadowed_by=[], contradicted_by=[],
                cited_by_articles=[], citation_source_ids=list(row['citations']),
                seen=dict(row['seen']),
            )
            if 'subject' in row:
                item['subject'] = row['subject']
            if 'when' in row:
                item['when'] = dict(row['when'])
            facts_by_id[item['id']] = item
            facts_list.append(item)
    for row in raw_records:
        if row['record'] != 'article' or 'superseded_by' in row or 'retired' in row or not _applicable(row):
            continue
        cited = [fid for claim in row['body'] for fid in claim['facts']]
        if not set(cited) <= facts_by_id.keys():
            continue
        scope = dict(row['scope'])
        bound = 'world' in scope
        if bound:
            scope['world'] = None
        articles_list.append(dict(
            id=row['slug'], revision=row['id'], title=row['title'], lead=row['lead'],
            body=[dict(text=c['text'], facts=list(c['facts'])) for c in row['body']],
            tags=list(row['tags']), scope=scope, branch_relation='same' if bound else None,
            lifecycle_state=row['lifecycle_state'], stale_citations=[],
            needs_review=row['needs_review'],
            condition_unverified=any(facts_by_id[f]['condition_unverified'] for f in cited),
            unverified_branch=False, links=list(row['links']), backlinks=[],
            shadowed_by=[], contradicted_by=[], last_confirmed=dict(row['last_confirmed']),
        ))

    facts_list.sort(key=lambda r: r['id'])
    articles_list.sort(key=lambda r: r['id'])

    public = {r['id'] for r in [*articles_list, *facts_list]}
    citing: dict[str, set[str]] = defaultdict(set)
    for a in articles_list:
        for c in a['body']:
            for f in c['facts']:
                citing[f].add(a['id'])
    backlinks: dict[str, list[dict]] = defaultdict(list)
    for r in [*articles_list, *facts_list]:
        r['links'] = [lk for lk in r['links'] if lk['target'] in public and lk['target'] != r['id']]
        for lk in r['links']:
            backlinks[lk['target']].append(dict(rel=lk['rel'], source=r['id']))
    for r in [*articles_list, *facts_list]:
        r['backlinks'] = sorted(backlinks[r['id']], key=lambda x: (x['source'], x['rel']))
    for f in facts_list:
        f['cited_by_articles'] = sorted(citing[f['id']])

    # Build public history map (replaced, ended, retracted) so production.Knowledge validates cleanly.
    history: dict[str, object] = dict(replaced={}, ended=[], retracted=[])
    article_rev = {a['id']: int(a['revision'].rsplit('@v', 1)[1]) for a in articles_list}
    ranks = {'restated': 0, 'narrowed': 1, 'corrected': 2}

    def _follow(fid: str) -> dict[str, str]:
        row = rows_by_id[fid]
        if fid in facts_by_id:
            return {fid: 'restated'}
        out: dict[str, str] = {}
        reason = ('corrected' if row['lifecycle_state'] == 'retracted'
                  else 'narrowed' if len(row.get('superseded_by', ())) > 1 else 'restated')
        for succ in row.get('superseded_by', ()):
            for target, r_name in _follow(succ).items():
                out[target] = max(r_name, reason, out.get(target, 'restated'), key=ranks.get)
        return out

    for row in sorted(raw_records, key=lambda x: x['id']):
        if ('superseded_by' not in row and 'retired' not in row) or not _applicable(row):
            continue
        if row['record'] == 'article':
            slug = row['slug']
            if slug in article_rev and int(row['published_in'][1:]) < article_rev[slug]:
                history['replaced'][row['id']] = dict(reason='restated', by=[slug])
        elif row.get('superseded_by'):
            paths = _follow(row['id'])
            if paths:
                history['replaced'][row['id']] = dict(reason=max(paths.values(), key=ranks.get), by=sorted(paths))
        elif row['lifecycle_state'] == 'ended':
            history['ended'].append(row['id'])
        elif row['lifecycle_state'] == 'retracted':
            history['retracted'].append(row['id'])
    history['ended'].sort()
    history['retracted'].sort()

    # Alias raw session names as the live exporter does.
    positions = [a['last_confirmed'] for a in articles_list] + [f['seen'] for f in facts_list]
    names = {p['session'] for p in positions} | {coverage['session']}
    first: dict[str, tuple] = {}
    for pos in provenance.get('frames', {}).values():
        sname, order = pos['session'], tuple(pos['order'])
        if sname in names and (sname not in first or order < first[sname]):
            first[sname] = order
    ordered_names = sorted(names, key=lambda n: (n not in first, first.get(n), n))
    aliases = {n: f's{idx:02d}' for idx, n in enumerate(ordered_names, 1)}
    for pos in positions:
        pos['session'] = aliases[pos['session']]
    coverage['session'] = aliases[coverage['session']]

    return dict(schema='delivered-knowledge/3', version=version, commit=commit, repository_id=repo_id,
                coverage=coverage, articles=articles_list, facts=facts_list, history=history)
