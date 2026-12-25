---
owner: lead
status: historical
kind: study
date: '2026-12-24'
scope: 'Sealed CDDA inputs, creation summaries and two sleep-key lookups for #1516'
---

# What the CDDA player actually had to do

## At a glance

The retained campaigns barely exercised pointing. Five starts with the same
creation paragraph converged on the same scenario and profession. On one
repeated lookup the game visibly answered the player twice. These observations
motivate separate tests of control, perception and recall. They cannot establish
that an aid would improve play.

## Input exposure

A one-off read of the sealed session databases produced the table below.
Under `.runtime/evidence/` select `authentic-campaign-*` sessions for #1385
and #1424 and `post-1442-val-ref-1461-r1-d8ce5f45-s0?`. Include each direct
`session.sqlite3` once, read with `mode=ro&immutable=1`. Include all outcomes.
Sum the following groups across databases. Count input operations before
expanding their actions. An independent iteration over the decoded JSON agreed.

```sql
SELECT count(*) FROM operations WHERE kind='input';
SELECT json_extract(a.value,'$.type'), count(*)
FROM operations o, json_each(o.input_json) a
WHERE o.kind='input' GROUP BY 1;
```

| Sessions | Input operations | Key | Text | Wait | Click |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 14 | 11,496 | 37,746 | 1,177 | 1,855 | 5 |

The units are requested actions, including waits and unresolved delivery.
Each click was alone in its operation. Read `final_json.receipts[0]` and
compare `seq` with the session maximum. #1385 attempt three session three
at 1843 and #1424 Diverse session three at 586 received delivery receipts.
The other clicks ended at channel EOF with unknown delivery, each at the
last operation (#1385 attempt two session one at 1056, attempt three session
three at 2203 and #1424 Reference session one at 733). Neither #1461 session
requested a click. This sample cannot estimate pointer reliability or
qualify scaled gestures and [human takeover](https://github.com/CVX-Hull/enactive/issues/290).

## A lookup that recurred

In #1461 session two, join actor one's `host.jsonl` tool starts and results
by call ID. Resolve the returned source IDs in `sources/`. I matched the
PNG hashes to the image references and read the following frames. The
numbers in the last column are source ID suffixes within this session.

| Request | What the player requested and what was visible afterward | Frame |
| --- | --- | --- |
| 134 | Filter key, sleep text, Enter and wait. The filter was empty and the list showed movement controls. | 4702 |
| 136 | After opening the filter separately, text and wait left a visible Sleep row bound to `$`. | 4847 |
| 164 | A later search displayed the same binding. | 6179 |
| 165 | Two Escapes and `$`, then a wait, yielded a confirmation offering sleep, save before sleep or decline. | 6233 |

A reader could report the row in the two filtered views. It could not infer
that binding from the first view. A lookup of prior evidence could answer
a different question about what the player saw before. Rechecking may
have been prudent. These frames establish neither why the player repeated
the search nor why the earlier batch left an empty filter. The final dialog
is evidence of a choice, not of sleep or a completed save.

## Creation choices

For each first admission only, compare the blank-line-delimited paragraph
containing `story_teller` in `actors/actor-1/prompt.txt`. Read the earliest
numeric `curator-runner/delivered/v*.json` creation summary mentioning
Evacuee or Bow Hunter. The three #1385 attempts (v2, v2, v1), #1424 Reference
(v1) and #1461 (v2) had identical creation instructions. All five summaries
report Evacuee, Survivor and four attributes of eight. #1424 Diverse (v2)
reports Wilderness, Campground and Bow Hunter with different instructions.
These are recorded summaries, without new creation-frame adjudication.
The [two-start study](2026-12-17-multi-start-authentic-campaign-stage2-1424.md)
varied several factors. It cannot isolate a theme effect or establish that
the player chose defaults for a particular reason.

This was descriptive development analysis across different revisions.
Keep these examples out of a claim-deciding holdout. No new play, replay
through a model or revision of the [Reference verdict](2026-12-24-reference-campaign-1461.md)
was involved.
