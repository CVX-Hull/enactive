---
owner: lead
status: historical
kind: measurement
date: '2026-12-12'
scope: 'Issue #1326 offline development measurements of sealed Attempt 4 (aa0683c3), admissions s01–s03 and campaign artifacts, using player-host/17.'
---

# Attempt 4 offline continuity and cache-write baselines (#1326)

## At a glance

- **Question.** Are the five offline replay and evaluation tools compatible with `player-host/17` on sealed `#1304` Attempt 4 (`aa0683c3`), and what are the exact reproducible pre-change baselines for stale-premise exposure, article omissions, image-omission cache writes, and stall/commitment churn?
- **Answer.** Four of the five tools run cleanly on Attempt 4 (`knowledge_retrieval_benchmark`, `player_host_replay_benchmark`, `strategic_planning_probe`, `endurance_eval`); `eviction_prefix_replay` runs cleanly on `s01`–`s02` and stops on `s03` `request-1591` (owned by `#1328`). Pre-change Attempt 4 baselines:
  - The four flagged mission-statement derivatives appeared **420 times** in the **105 briefings at v45 or later**, against **4** appearances of the completion outcome (`frances-cattail-jelly-job-completed`). Across all **140** briefings the counts were **445** and **4**.
  - **43 of 140** briefings omitted at least one article. The original briefing envelopes ranged from **1,368 to 22,559 UTF-16 code units**, with a median of **20,092**, under the **24,000** JavaScript-character cap. The final v187 and v189 briefings omitted **8** and **10** articles.
  - **169** usage-bearing requests increased image omissions outside the applied-cut group, writing **6,410,673** cache tokens at **$8.01334125** observed group charge.
  - The logs contain **one** stall notice. Commit retention for `p26` and `p29` was **52** and **61**, with **15** and **30** actual text, status, or `ready_when` rewrites after creation. The S03 actor-1 crafting windows contained **33** and **43** `computer_input` starts with the endpoints below.
- **Not known.** Avoidable cache-write savings under alternate scheduling policies (`#1328`), provider TTFB / serving latency, retrieval quality on unseen lineages, Layer-2 probe responses, and any visual-frame claim (`$0.00`, `0` PNGs viewed visually).
- **Owner decision needed.** None; this is a `$0.00` offline measurement baseline on the designated development fixture. The [sealed run record](2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md) names the source, artifacts and tracked SHA-256 manifests. This record corrects the rewrite labels and the first crafting range in the [scaling audit](2026-12-12-attempt-4-deep-dive-and-scaling-audit-1304.md).

## Compatibility

Reader changes are based on `6aafcd37`. The fixture was recorded on `aa0683c3d812dfed87e6ea73f9dc45acf080eb7d` and carries `player-host/17` telemetry 17, `player-working-state/3` and `delivered-knowledge/6`. Commands below used the main checkout's Python 3.14.10 and Node 26.13.1 on macOS.

| Tool | Attempt 4 result |
| --- | --- |
| `knowledge_retrieval_benchmark` | Exit 0 in current snapshot mode. v189 supplies 38 articles and 694 delivered facts. The first query ranks `frances-cattail-jelly-job-completed` second. The second ranks `patchwork-ground-resume-wields-workpiece` second. Each returns five ranked IDs in the projection below. The study-defined ranking gates still use their pinned corpora. |
| `player_host_replay_benchmark` | Exit 0 in recorded briefing mode. Five actor traces yielded 140 deliveries. The `player-host/12` predicate selects the sealed recall event interpretation. Current host traces use the current reader and the recorded delivery envelope. |
| `eviction_prefix_replay` | Exit 0 for s01–s02 (three actors, 1,751 foreground attempts). Its observed result shows 33 applied cuts, 56 evictions and $2.64793500 in eviction cache writes. The baseline policy has zero usage mismatches, hard-limit failures or projected savings. Exit 1 for s03 alone and for all three admissions. S03 actor-2 `request-1591` has a manifest and an orderly-stop tail notice after the reserve refusal on `request-1590`. It has neither a logical projection nor an estimate, so the tool returns no full-campaign simulation JSON (`#1328` owns extending `tools/eviction_prefix_replay.py` to handle this S03 close-out request and run the full-campaign matched scheduling replay). |
| `strategic_planning_probe` | Development dry-run exit 0, `strategic-planning-probe/2`, one lineage, 16 planned trials across `flat_1a_prime`, `no_working_state`, `prompt_echo` and `prose_1d`, with `provisional-defaults`. Default held-out invocation rejects the Attempt 4 lineage (exit 1). The opening adapter uses the recorded opening `player-working-state/3` plan (revision 76, cut 33) and the first redacted briefing. It supplies zero image digests because the opening request has zero images. There are no trial responses, Layer-2 scores or held-out claims. |
| `endurance_eval` | Exit 0 on s01–s03 plus the campaign bundle, `endurance-eval/3`, `spend_usd: "0"`. Five traces, 135 cuts and 140 briefings with zero missing snapshots. Reading printed fact rows and inline article fact IDs from the delivered text (excluding read-next pointer IDs in `world_situation.read_ids` and `tactical.read_ids`) gives 33,546 world-fact omission instances across 579 distinct facts, including 968 instances discovered later within their epoch. The prior snapshot-based approximation returned 34,025 instances across 581 facts and 1,034 discovered. This is a reader correction on the same fixture. |

## Definitions and denominators

The premise (`frances-cattail-job-accepted`, `state_key: frances-cattail-job`) is archived at v45 (`git -C "$CAMPAIGN/knowledge/cdda" show v44:facts.jsonl` vs `v45:facts.jsonl`) and the completion outcome (`frances-cattail-jelly-job-completed`) is present at v45. Exposure counts distinct appearances of each pinned ID per briefing in the displayed World Situation, lead and Tactical index rows (excluding read-next pointer lists). The four derivatives are all flagged `needs_review` at v45. Before v45 there are 25 appearances of these same IDs. Exactly one briefing used v45, with four derivatives and zero completion exposures. Strictly after v45 the counts are 416 and 4 across 104 briefings.

An omitted article is counted by `memory_map.unlisted.articles`. The largest omission is 14 articles. The v187 envelope is 21,046 JS chars and the v189 envelope is 20,357 JS chars. Their redacted telemetry lengths are 20,275 and 19,643. The 24,000-character budget includes space reserved by the producer for cut changes where applicable. The envelope histogram uses floor division by 1,000 and reports lengths of the reconstructed briefing itself.

| JS chars (thousands, lower bound inclusive) | 1 | 5 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Briefings | 1 | 1 | 1 | 2 | 1 | 5 | 1 | 2 | 3 | 4 | 7 | 3 | 10 | 15 | 12 | 40 | 28 | 4 |

The cache-write groups give applied cuts precedence, then a rise in the recorded number of omitted images compared with the previous request within the same actor. A request with no projection carries forward the previous count for grouping. Among 6,415 foreground attempts, 6,399 have usage: 135 applied cuts, 169 increases and 6,095 other. The other group has all 16 attempts without usage. Charges use cache-write tokens and recorded endpoint rates. The observed group charge gives neither matched-policy savings nor a serving-latency estimate.

S03 actor-1 line 7,804 is the sole `stall-detected` tail notice (`request-594`). Both crafting windows and both commitments had no recorded stall notice during those spans. The first window includes the distance check at line **33,996** through **34,414**. The audit's narrower **34,009–34,414** range contains **32** computer_input starts. The second window spans **38,535–39,123** and also contains two update_plan starts, excluded from the 43. Each window is an identified text-trace episode, with no visual validation or general false-negative rate. p26's 52 commits comprise 27 cuts and 25 update_plan commits. p29's 61 comprise 28 cuts and 33 update_plan commits. The rewrite measure requires the row at both consecutive commits and a change to its text, status or ready_when on an update_plan commit. Creation, carry, cut counters and reference edits do not count as rewrites.

## Reproduction

Run from the repository root of the branch containing these readers. Inputs stay read-only. Set up the paths and scratch output directory.

```sh
ROOT="$(git rev-parse --git-common-dir)/.."
PY="$ROOT/.venv/bin/python"
P="$ROOT/.runtime/evidence/post-1285-multi-day-validation-1304-r4-aa0683c3"
D="$(mktemp -d)"
```

### Recorded briefings, retrieval, endurance and eviction

```sh
"$PY" -m tools.player_host_replay_benchmark --recorded-briefings "$P-s01"/actors/*/host.jsonl "$P-s02"/actors/*/host.jsonl "$P-s03"/actors/*/host.jsonl > "$D/briefings.json"
"$PY" -m tools.knowledge_retrieval_benchmark --snapshot "$P-s03/curator-runner/delivered/v189.json" --query 'Frances cattail jelly mission completed' --query 'crafting interrupted resume wielded workpiece' > "$D/retrieval.json"
jq '{delivered_schema,version,articles,facts,queries:[.queries[]|{query:.identity,top5:[.hits[:5][].id]}]}' "$D/retrieval.json"
"$PY" -m tools.endurance_eval "$P-s01" "$P-s02" "$P-s03" --campaign-dir "$P-campaign" > "$D/endurance.json"
jq '{schema,spend_usd,exposure,briefings:(.briefing_omissions.briefings|length),omissions:(.briefing_omissions|del(.briefings))}' "$D/endurance.json"
"$PY" -m tools.eviction_prefix_replay "$P-s01" "$P-s02" --details > "$D/eviction-s01-s02.json"
jq '.total | {actors,foreground_attempts,observed,baseline:.policies.baseline}' "$D/eviction-s01-s02.json"
"$PY" -m tools.eviction_prefix_replay "$P-s03" --details > "$D/eviction-s03.json"
"$PY" -m tools.eviction_prefix_replay "$P-s01" "$P-s02" "$P-s03" --details > "$D/eviction.json"
```

The two retrieval top fives, in command order, were:

| Rank | Mission query | Interrupted crafting query |
| ---: | --- | --- |
| 1 | `road-mission-screen-no-active-day-sixty-four` | `trailhead-door-frame-supplies` |
| 2 | `frances-cattail-jelly-job-completed` | `patchwork-ground-resume-wields-workpiece` |
| 3 | `cattail-jelly-bite-treatment` | `trailhead-jelly-resume-drops-spear-at-door` |
| 4 | `post-trade-seventeen-stalks-against-cattail-job` | `shelter-roast-completed-after-wielding` |
| 5 | `cattail-jelly-recipe` | `trailhead-water-batch-overheat-and-fire-loss` |

### Strategic planning dry-run

```sh
"$PY" - "$P-s03" > "$D/windows.json" <<'PY'
import json, sys
from pathlib import Path
actor = Path(sys.argv[1]) / 'actors/actor-1'
state = json.loads((actor / 'working-state.json').read_text())
with (actor / 'host.jsonl').open() as stream:
    opening = next(row for row in map(json.loads, stream)
                   if row['type'] == 'knowledge-delivery' and row['kind'] == 'briefing'
                   and row['outcome'] == 'delivered')
plan = {key: state[key] for key in ('cut_count', 'situation', 'items', 'recent_closed')}
print(json.dumps([dict(lineage='post-1285-multi-day-validation-1304-r4',
                       window_id='s03-actor-1-opening', kind='gameplay', plan=plan,
                       prefix=[dict(role='user', content=opening['text'])], png_digests=[])]))
PY
"$PY" -m tools.strategic_planning_probe dry-run --windows "$D/windows.json" --allow-development > "$D/planning.json"
"$PY" -m tools.strategic_planning_probe dry-run --windows "$D/windows.json" > "$D/planning-held-out.json"
jq '{schema,lineages,calibration_status,trial_count:(.trials|length),arms:([.trials[].arm]|unique)}' "$D/planning.json"
```

### Verify the original briefing lengths

The host redacts the working-state projection from the logged briefing. At each request's manifest, take the most recent committed working state (or the actor's opening state), project it against the adopted snapshot, and restore the omitted JSON field. Try the possible availability markings for the referenced sources using IDs only. Keep a reconstruction only if the SHA-256 of the frozen prompt, separator and reconstructed envelope matches the recorded user message digest. All 140 matched. The script emits lengths, versions and omission counts.

```sh
node --input-type=module - "$P-s01" "$P-s02" "$P-s03" > "$D/chars.json" <<'JS'
import {readFileSync, readdirSync} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {boardEvidence, planProjection} from './tools/player_host/working-state.mjs';
import {WORKING_STATE_CHARS} from './tools/player_host/knowledge.mjs';

const json = path => JSON.parse(readFileSync(path, 'utf8'));
const sha = text => createHash('sha256').update(text).digest('hex');
const runs = process.argv.slice(2);
const versions = new Map();
for (const run of runs) {
  const delivered = join(run, 'curator-runner', 'delivered');
  for (const name of readdirSync(delivered).filter(name => /^v\d+\.json$/.test(name)))
    versions.set(name.slice(0, -5), join(delivered, name));
}
const lengths = [], misses = [];
for (const run of runs) for (const name of readdirSync(join(run, 'actors')).filter(name => /^actor-\d+$/.test(name))) {
  const actor = join(run, 'actors', name);
  const prompt = readFileSync(join(actor, 'prompt.txt'), 'utf8');
  let state = json(join(actor, 'working-state.json'));
  const opening = json(join(actor, 'delivered-knowledge.json'));
  const manifests = new Map();
  for (const [offset, line] of readFileSync(join(actor, 'host.jsonl'), 'utf8').trimEnd().split('\n').entries()) {
    const event = JSON.parse(line);
    if (event.type === 'working-state-commit')
      state = json(join(run, 'working-state-commits', 'v' + event.ordinal + '.json')).state;
    if (event.type === 'context-manifest') {
      const part = event.parts.find(part => part.index === 1 && part.role === 'user' && part.kind === 'text');
      if (part) manifests.set(event.request_id, {part, state});
    }
    if (event.type !== 'knowledge-delivery' || event.kind !== 'briefing' || event.outcome !== 'delivered') continue;
    const manifest = manifests.get(event.receiving_player_request_id);
    const knowledge = opening.version === event.version ? opening : json(versions.get(event.version));
    const [header, body, footer] = event.text.split('\n');
    const payload = JSON.parse(body);
    const refs = [...new Set(manifest?.state.items.flatMap(item => item.refs
      .filter(ref => ref.kind === 'source_id').map(ref => ref.id)))];
    let matched;
    for (let mask = 0; manifest && mask < 2 ** refs.length; mask++) {
      const available = new Set(refs.filter((_, i) => (mask & (1 << i)) !== 0));
      const projected = planProjection(manifest.state, boardEvidence(knowledge, available), WORKING_STATE_CHARS);
      const entries = Object.entries(payload);
      entries.splice(entries.findIndex(([key]) => key === 'memory_map') + 1, 0, ['working_state', projected]);
      const text = [header, JSON.stringify(Object.fromEntries(entries)), footer].join('\n');
      if (sha(prompt + '\n\n' + text) === manifest.part.sha256) {
        matched = {version:event.version, chars:text.length, omitted:payload.memory_map.unlisted.articles};
        break;
      }
    }
    if (matched) lengths.push(matched);
    else misses.push([run.split('-').at(-1), name, offset + 1, event.receiving_player_request_id, !!manifest]);
  }
}
console.log(JSON.stringify({lengths, misses}));
JS
```

### Count exposure, pack sizes, charges and Board activity

```sh
"$PY" - "$P" "$D" <<'PY'
import json, sys
from collections import Counter
from decimal import Decimal
from pathlib import Path
from statistics import median
from tools.eviction_prefix_replay import charge, rates_for

prefix, output = map(Path, sys.argv[1:])
stale = {'cattail-count-against-frances-request', 'forest-consume-view-cattail-job-gap',
         'forest-eighteen-stalks-against-cattail-job', 'post-trade-seventeen-stalks-against-cattail-job'}
completion = 'frances-cattail-jelly-job-completed'
briefings = json.loads((output / 'briefings.json').read_text())
for label, selection in [
    ('all', briefings),
    ('v45+', [row for row in briefings if row['version'] and int(row['version'][1:]) >= 45]),
    ('v46+', [row for row in briefings if row['version'] and int(row['version'][1:]) >= 46]),
]:
    print(label, len(selection), sum(len(stale.intersection(row['row_ids'])) for row in selection),
          sum(completion in row['row_ids'] for row in selection))
reconstruction = json.loads((output / 'chars.json').read_text())
assert not reconstruction['misses'] and len(reconstruction['lengths']) == len(briefings)
print('omitted article counts', sorted(Counter(row['omitted_articles'] for row in briefings).items()))
for label, sizes in [('sealed', [row['chars'] for row in reconstruction['lengths']]),
                     ('redacted', [row['redacted_chars'] for row in briefings])]:
    print(label, min(sizes), median(sizes), max(sizes), sorted(Counter(n // 1000 for n in sizes).items()))
print('final', [row for row in reconstruction['lengths'] if row['version'] in {'v187', 'v189'}])

attempts = Counter()
usage = Counter()
writes = Counter()
charges = Counter()
stalls = []
commits = {item: Counter() for item in ('p26', 'p29')}
spans = {span: Counter() for span in ((33996, 34414), (34009, 34414), (38535, 39123))}
previous_board = {}
for session in ('s01', 's02', 's03'):
    run = prefix.with_name(prefix.name + '-' + session)
    for path in sorted((run / 'actors').glob('actor-*/host.jsonl')):
        route = json.loads(path.with_name('route.json').read_text())
        projection, cuts, groups = {}, set(), {}
        previous_omissions = 0
        with path.open() as stream:
            for line, event in enumerate(map(json.loads, stream), 1):
                kind, request = event['type'], event.get('request_id')
                if kind == 'context-image-projection':
                    projection[request] = event['omitted_images']
                if kind == 'context-cut' and event['outcome'] == 'cut':
                    cuts.add(request)
                if kind == 'request-start' and event['purpose'] == 'player':
                    logical = event['logical_request_id']
                    omitted = projection.get(logical, previous_omissions)
                    group = ('cut' if logical in cuts and logical == request
                             else 'increase' if omitted > previous_omissions else 'other')
                    groups[request] = group
                    attempts[group] += 1
                    previous_omissions = omitted
                if kind == 'response-complete' and request in groups and event['usage_available']:
                    group = groups[request]
                    tokens = event['usage']['cacheWrite']
                    usage[group] += 1
                    writes[group] += tokens
                    charges[group] += charge(tokens, rates_for(route, event)['cacheWrite'])
                if kind == 'tail-notice' and 'stall-detected' in event['kinds']:
                    stalls.append((session, path.parent.name, line, request))
                if kind == 'working-state-commit':
                    cause = event['cause']
                    payload = (run / 'working-state-commits' / f'v{event["ordinal"]}.json').read_bytes()
                    items = json.loads(payload)['state']['items']
                    board = {row['id']: tuple(row.get(k) for k in ('text', 'status', 'ready_when')) for row in items}
                    for item, counts in commits.items():
                        if item in board:
                            counts[cause] += 1
                            if cause == 'update_plan' and item in previous_board and board[item] != previous_board[item]:
                                counts['rewrites'] += 1
                    previous_board = board
                if session == 's03' and path.parent.name == 'actor-1' and kind == 'tool-start':
                    for (start, end), counts in spans.items():
                        if start <= line <= end:
                            counts[event['tool']] += 1
print('attempts', dict(sorted(attempts.items())), sum(attempts.values()))
print('usage', dict(sorted(usage.items())), sum(usage.values()))
print('image group', usage['increase'], writes['increase'], charges['increase'])
print('stall', stalls)
print('board', {item: dict(counts) for item, counts in commits.items()})
print('crafting', {span: dict(counts) for span, counts in spans.items()})
PY
```

## Scope and controls

The current reader uses the host and delivered-knowledge contracts to reject incompatible inputs. Focused fixtures exercise printed IDs, UTF-16 counting, the delivered snapshot reader and the development-lineage exclusion. These checks address `R-REGRESSION` and `R-FALSE-CLAIM` at the cost of three new test cases plus one extended parameter list in existing suites. The read-only commands and prompt digest comparison tie the results to kept evidence under `R-EVIDENCE-LOSS`. The fixture supports descriptive baselines and offline compatibility checks. It does not establish retrieval quality, alternate-policy cache savings, stall-detector recall across unseen lineages, native or graphical behavior, or live acceptance.
