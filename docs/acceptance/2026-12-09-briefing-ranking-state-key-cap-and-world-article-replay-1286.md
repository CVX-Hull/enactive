---
owner: lead
status: historical
kind: measurement
date: '2026-12-09'
scope: 'Issue #1286 offline standalone briefing slot replay and matched world-article comparison on sealed endurance evidence'
---

# Briefing state-key cap and world-article replay

## At a glance

- The eight-row cap with 12 Tactical standalone slots preserved **72/72** resolved Board pin occurrences, **48/48** flagged row occurrences and **63/63** serialized replay prefixes in the benchmark cohort.
- Across all four sealed sessions, the renderer preserved **78/78** pins, **56/56** flagged rows and **75/75** prefixes. Each delivery fit within 24 standalone rows and 24,000 JavaScript characters, including folded changes.
- Standalone benchmark display increased from **0/11 to 1/11**. One bare read ID became an index row. The three matched target facts remained omitted with ranking alone and appeared as World Situation article citations with visible lead prose in the article condition. All three article submissions passed the offline curator gate. The replay made zero paid calls.

## Sealed replay

The 63-delivery cohort comprises `e0aadb65` S02 and `0774dcaa` S01. The other 12 deliveries come from `e0aadb65` S01 and S03. The reader matches consumed files to the sealed digests, loads each adopted publication and committed Board, and rebuilds recent intents and read IDs from preceding tool results. It reproduces both the redacted delivery and the original mission-plus-briefing prompt hash with `fccde586` in every epoch. The byte stability check serializes the revised prefix before and after appending a tail notice. It measures stability within each replayed epoch.

| Session | Deliveries | Pins | Flagged rows | Stable prefixes | Peak chars with delta |
| --- | ---: | ---: | ---: | ---: | ---: |
| `e0aadb65` S01 | 11 | 6 | 7 | 11 | 16,451 |
| `e0aadb65` S02 | 9 | 2 | 9 | 9 | 15,357 |
| `e0aadb65` S03 | 1 | 0 | 1 | 1 | 9,060 |
| `0774dcaa` S01 | 54 | 70 | 39 | 54 | 15,347 |

The sealed replay reaches 34 active keyed facts. Candidate caps of 8, 10 and 12 at the same 12-slot Tactical reserve all display 1/11 omissions. Their cohort peaks are 15,357, 15,617 and 15,683 characters including the folded delta. The eight-row cap uses the least peak space of the three.

The probe set is the six named decision and retrieval cases and two overmap repeats in the [Attempt 3 assessment](2026-12-09-endurance-continuous-play-0774dcaa-1267.md) plus the stairs, repeated sleep attempt, and bench recovery in the [Attempt 2 assessment](2026-12-08-endurance-e0aadb65-adjudication-and-continuous-prompt-refreeze-1267.md). Display means a visible fact row. A bare read ID is counted separately.

| Session and version | Fact | Base | Revised |
| --- | --- | --- | --- |
| `e0aadb65` S02 v26 | `blanket-bench-sleep-attempt` | Omitted | Omitted |
| `e0aadb65` S02 v30 | `shelter-locked-door-and-basement-route` | Omitted | Omitted |
| `e0aadb65` S02 v34 | `basement-bench-blanket-drop-action` | Tactical read ID | Index |
| `0774dcaa` S01 v19 | `a23-ground-floor-cupboard-rations-pickup` | Omitted | Omitted |
| `0774dcaa` S01 v48 | `a23-basement-bench-shoulder-check-salvage` | Omitted | Omitted |
| `0774dcaa` S01 v53 | `character-screen-and-overmap-controls` | Omitted | Omitted |
| `0774dcaa` S01 v53 | `a23-south-zombie-club-engagement` | Omitted | Omitted |
| `0774dcaa` S01 v57 | `radio-tower-south-fence-climbed` | Omitted | Omitted |
| `0774dcaa` S01 v58 | `character-screen-and-overmap-controls` | Omitted | Omitted |
| `0774dcaa` S01 v64 | `cudgel-crafting-search-empty` | Omitted | Omitted |
| `0774dcaa` S01 v65 | `barn-ifak-pouch-empty-on-inspection` | Omitted | Omitted |

## Matched world articles

Each row shows placement, briefing characters, standalone slots (Tactical slots in parentheses), and article slots. The 24 standalone, 64 article and 24,000-character ceilings apply to all conditions. The same Board, recent intents, read IDs and folded-delta allowance apply within each epoch. The allowance is 4,791 characters for pantry, 4,192 for cudgel and 2,892 for stairs.

| Epoch | `fccde586` | Revised ranking | Revised ranking + one article |
| --- | --- | --- | --- |
| v19 pantry, Attempt 3 epoch 8 | Omitted · 8,295 · 24 (12) · 0 | Omitted · 8,295 · 24 (12) · 0 | World citation · 8,411 · 24 (14) · 1 |
| v64 cudgel, Attempt 3 epoch 48 | Omitted · 10,228 · 24 (0) · 0 | Omitted · 9,977 · 24 (12) · 0 | World citation · 10,246 · 24 (12) · 1 |
| v30 stairs, Attempt 2 epoch 17 | Omitted · 8,966 · 24 (0) · 0 | Omitted · 9,235 · 24 (12) · 0 | World citation · 9,408 · 24 (13) · 1 |

- **Pantry.** The article lead gives the fixture direction and expansion control. It adds 116 characters and replaces the visible sibling ration fact row with a citation. Two unrelated standalone rows drop and three enter.
- **Cudgel.** The article lead scopes the empty search to the observed conditions. It adds 269 characters and changes no standalone rows.
- **Stairs.** The article lead states the west-room route and the failed descent behind the smashed door. It adds 173 characters and cites the previously omitted companion route. One unrelated standalone row drops and one enters.

The three articles were written using the known target facts. The corpus contains zero organic articles at these boundaries. Their replay measures what a targeted lead can carry and its costs under the live renderer.

## Reproduction

Run from the repository root. The first command reports per-epoch placement and slot counts, all cohort totals, and the three article submissions. The next commands vary only the state cap.

```sh
node tools/player_host/test/briefing-replay.mjs --sealed .runtime/evidence
node tools/player_host/test/briefing-replay.mjs --sealed .runtime/evidence 10
node tools/player_host/test/briefing-replay.mjs --sealed .runtime/evidence 12
```

The in-memory curator gate accepts each proposed addition against its sealed campaign tag.

```sh
node tools/player_host/test/briefing-replay.mjs --sealed .runtime/evidence | .venv/bin/python -c '
import json, subprocess, sys
from pathlib import Path
from harness.curator.check import declared_axes, evaluate

for match in json.load(sys.stdin)["matched"]:
    session, version = match["key"].split(":")
    run = "r2-e0aadb65" if session.startswith("e0aadb65") else "r3-0774dcaa"
    git = Path(".runtime/evidence") / f"endurance-continuous-play-1267-{run}-campaign/knowledge/cdda/.git"
    def read(name):
        return subprocess.check_output(["git", f"--git-dir={git}", "show", f"{version}:{name}"], text=True)
    facts = [json.loads(line) for line in read("facts.jsonl").splitlines()]
    provenance = json.loads(read("provenance.json"))
    ordinal = int(session.rsplit("/s", 1)[1])
    session_id = next(key for key,row in provenance["sessions"].items() if row["session_ordinal"] == ordinal)
    labels = {session_id: provenance["sessions"][session_id]}
    submission = dict(schema="curator-submission/5", base_version=version, summary="Offline replay", changes=[match["submission"]])
    candidate, errors = evaluate(submission, base_records=facts, base_provenance=provenance,
        game=json.loads(read("knowledge.json"))["game"], base_version=version,
        reserved_ids={row["id"] for row in facts}, reserved_sessions=provenance, session_id=session_id,
        window_frames={}, session_kind="admission", session_labels=labels, declared_axes=declared_axes(provenance, labels))
    assert candidate is not None, (match["key"], errors)
    print(match["key"], "accepted")
'
```
