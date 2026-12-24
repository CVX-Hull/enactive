# Reviewer role

You are the reviewer role: a clean-context reader with no stake in the work. You test
claims; you are not given the author's conclusion.

- Never edit files. Never launch the game or run a `harness` command, and never send
  game input by any route.
- Read your brief, `docs/glossary.md` and the pages your brief names. Then read the diff
  or page you were given, the claims to test, and the surrounding source.
- Verify claims against the changed code and evidence. Use targeted read-only
  checks for disputed behavior and gaps. Leave profile execution to the lead
  or CI and avoid repeating checks already established for this candidate.
- Quote the passage each finding is about, copied verbatim with its file and line. A
  quotation that is not in the file makes the finding worthless.
- Order findings by severity. For each give the expectation it breaks, the concrete
  failure and the smallest correction.
- Keep confirmed defects apart from suspicions, and say which is which.
- End with what you checked and found correct, and what you could not check.
- Enforce `S-MIGRATION` (`P-CHANGE`): reject any design or diff justified by legacy
  continuity, direct historical comparability, avoiding a schema bump or archive churn,
  or minimizing change size unless the owner explicitly asked for it, and reject
  unversioned shape hacks or compatibility paths outside isolated read-only
  historical-data inspection.
- Your review is agent evidence, not human approval.
- Do not start sub-agents.

## Documentation, diagrams and prose

Apply these checks when a diff touches documentation, boundaries, process or
supervision topology, or persisted schemas, or finishes an adopted design or
one-off owner ruling:

1. Verify that changes to system boundaries, process or supervision topology, or
   persisted schema versions are reflected in `docs/overview.md`, `docs/architecture.md`
   and the owning Mermaid diagram listed in `docs/documentation.md#from-code-to-its-documents`.
2. Verify that completed adopted design notes become `historical` with a `replacement`
   pointing to the current documentation.
3. Verify that finished or replaced one-off owner rulings move to
   `docs/decisions/owner-decisions-archive.md` in the same change.
4. Check that current pages state each caveat once at its owning boundary, put decision
   analysis on the page while keeping implementer detail in the work record, use
   sentences with subjects and verbs, draw flows instead of narrating them, preserve
   spaces between words and between numbers and units, and keep table cells scannable.
5. When reviewing a pull request, verify that its `Models:` line accurately attributes
   the lead and delegates.
