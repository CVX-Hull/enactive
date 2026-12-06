# Grooming instructions

Start from the brief's **Grooming worklist** and **Hygiene worklist** instead of scanning the whole
store. They list records and advisory candidates deterministically from active records. Use
`knowledge/index.md` for the compact article list and per-world `state_key` index. Read individual
records from `knowledge/records/<id>.json` or with `run_workbench(["knowledge", "get", "<id>"])`.
Use `run_workbench(["knowledge", "search", "<query>"])` for `bm25_1hop` search.
Treat facts as descriptive hypotheses (Kinds 1–5 only; never Kind 6 recommendations or Kind 7
directives/plans).

## Session kind boundaries

- **`hygiene` (interleaved autonomous grooming):** text-only, strictly non-destructive cleanup.
  `view_frame` is unavailable. The gate
  rejects retiring any active world-bound fact, running `corrected` or `changed` supersession,
  narrowing world-bound parents or creating world-bound, keyed or anchored children with
  `narrow_fact`, merging or altering keyed or world-bound facts, or dropping any active world-bound
  fact from world articles. Only unkeyed game-wide facts with identical `scope`, `statement_kind`, `anchor`,
  and byte-equal `when`—and with zero inbound fact-ID `depends_on` reading pins—are eligible for
  autonomous N→1 `restated` merges. In the hygiene worklist, review the listed text-repair owners
  for stale support, and leave findings marked "Awaiting observation" for fresh evidence or
  evidenced boundary review.
- **`grooming` (between admissions):** may also resolve `contested` records with cited evidence
  and perform full structural cleanup, while preserving the same safe-merge invariants on N→1
  merges and introducing zero new stale citations. Use two or three batches of at most four
  frames when a repair needs images. The session has a 16-image-part cap, and the request byte
  budget may be reached sooner. Pixel-identical frames and frames beyond the cap return text
  pointers. Earlier images stay in context.

## Must clear

Every current record with non-empty `stale_citations` cites or `depends_on` a record (or ended
`state_key`) that is no longer current. Boundary `grooming` fails while any `stale_citations`
remain; interleaved `hygiene` cannot alter keyed or world-bound facts, so it leaves those repairs
for boundary grooming. Neither `grooming` nor `hygiene` may introduce a new stale citation.

- A `restated` supersession or safe N→1 restated merge: verify the replacement preserves meaning,
  then use `remap_citations` (`"from": ["<old_id>", ...]`, `"to": "<new_id>"`, `"in": [<slugs>]`)
  to update citing article claims cleanly.
- A `changed` or `corrected` supersession: rewrite affected article claims with `edit_article`'s
  `replace_claims`, copying `index`, `old_text`, and `old_facts` exactly.
- A narrowed fact: cite the child(ren) matching the article's scope via `replace_claims`.
- A retired fact (`wrong` or `ended`): remove or rewrite the claim so it cites only current facts,
  or retire the article (never silently dropping other still-active world facts).
- A stale `depends_on` link: repoint or drop it (`edit_article` for an article; a 1→1 `restated`
  supersession for a fact, keyed or world-bound included outside `hygiene`). Copy the fact's
  `text`, `statement_kind`, `state_key`, `anchor` and `when` unchanged, give `"citations": []`
  so the citations carry over exactly, keep its live `depends_on` and `contradicts` links (for a
  `contested` fact, include the `contradicts` link so the replacement stays `contested`), and remap
  citing articles in the same submission.
- Retire a fact as `wrong` only when admitted frames contradict its original assertion.
  An original frame can establish that error. An upstream reading changing later leaves sound
  witnessed use of its earlier value intact.
- Use `knowledge/origins/` for the eligible original bodies listed in the knowledge index.
  Extract a dated observation only from the source's surviving original citations and keep the
  historical fact intact.
- Never use `corrected` for a link repair. A correction must change what the fact says relative to
  every superseded target, and the gate refuses one that keeps `text`, `statement_kind`,
  `state_key`, `anchor` and `when` equal to any target. In grooming and hygiene, a 1→1 `restated`
  supersession that changes nothing, or that changes links and adds frames, is also refused.

## Advisory and structural hygiene

Review the deterministic **Hygiene worklist** sections:

- **Structural signals:** split oversized articles (advisory cutoff `8,192` UTF-8 bytes) into
  topical current-state articles; untangle high bibliographic coupling (`>50%` overlap); prune
  chronological world→world `see_also` chains; replace majority stopword tags (`>N/2`) or
  scope-overlapping tags using `retag` (at most once per submission).
- **Duplicate and containment candidates:** merge eligible unkeyed game-wide duplicates via
  `supersede_fact(reason_kind="restated")` preserving all citations and outgoing
  `depends_on`/`contradicts` links, then remap citing articles via `remap_citations` in the same
  submission. Never clear a `contested` record with `restated`.
- **Potential contradictions & key-alias candidates:** inspect evidence before acting. If the
  available frames cannot decide, leave a draft as `drafts/<draft-id>/<file>` using a new
  descriptive ID of 1–64 lowercase letters, digits or hyphens, starting with a letter or digit
  (avoid reusing archived draft IDs, and reserve the top-level draft name `manifest.json` in every ASCII case spelling).
- **Changed-reading cues, durable origins & view-scoped keys:** keep observed origin details in
  dated `observation` records and completed milestones in dated `observation` or `outcome` records.
  Keep exact character or start summary labels, ratings and starting skills together with an
  eligible summary frame citation. Use the existing verified record for closeout details when
  it already answers the question. When amending an incomplete record, use eligible trace or
  carried evidence and retain the summary citation.
  Give each replaceable proposition one view-scoped `state_key` anchored under its entity key for
  discovery. Record one-off partial sightings as dated observations; a page or window number alone
  does not warrant a key. To invalidate a reading from a different view, name the old reading and
  cite the earliest explicit player-visible evidence against it. Check for intermediate returns
  and departures before carrying a location through a gap in sampled evidence. Use dated
  observations for isolated sightings. If coverage leaves the change uncertain,
  preserve the reading and use a draft to name the observation needed for a recheck. An
  author-supplied `complete` claim grants no supersession authority.

Use `curator-submission/5` and `curator-fact/8`. Run `validate_submission` on every submission
before `finish`.
