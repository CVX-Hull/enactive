---
owner: maintainer
review_trigger: Responsibility, supported behavior, interfaces or qualification change
status: active
---

# Testing: responsibilities, selection and overlap

Start with the changed [responsibility](architecture.md), then the exact
[computer-control](contracts/computer-control.md) or [player-ports](contracts/player-ports.md) contract and assertions.
[Testing standards](standards/testing.md) and [protected CI policy](workflows/ci-profiles.md#protected-ci-profiles)
own mandatory checks. This page explains selection, not a passing-run inventory.

The checker gives pytest a fresh private `--basetemp` directory beside
the [check log](operations/evidence-cleanup.md#evidence-retention-and-cleanup).
It removes that directory after pytest succeeds and its output pipe closes.
A failure, interruption or undrained pipe keeps the fixtures for inspection.
Direct pytest calls still use pytest’s own defaults. For focused runs with
large fixtures, use a fresh [disposable job](operations/evidence-cleanup.md#disposable-commands),
for example `.venv/bin/python -m tools.storage run focused -- .venv/bin/python -m pytest -q tests/test_storage.py`.

## What the test families add

| Layer | Representative current assertions | Limit |
| --- | --- | --- |
| Mechanical schema/wire | [Protocol](../tests/test_computer_protocol.py), [wire](../tests/test_computer_wire.py) and [channel](../tests/test_computer_channel.py) tests | Synthetic packet/socket cases cannot establish real game effects. |
| Writer and composition | [Runtime](../tests/test_computer_runtime.py), [application](../tests/test_player_application.py), [MCP](../tests/test_player_host_adapter.py) | Exercise original resources/IDs, custody, service isolation and collection using explicit doubles. |
| Player journal and hints | [Journal](../tests/test_player_journal.py), [application](../tests/test_player_application.py) | Public intent, hint/source provenance, original collection and summary-only handoff; no knowledge-usefulness claim. |
| Player host and orchestration | [Contract suite](../tests/test_player_host_contract.py), [adapter](../tests/test_player_host_adapter.py), [driver](../tests/test_campaign_player.py), [custodian](../tests/test_campaign_run.py) | Host conformance and actual adapter/MCP with a synthetic provider and owned children. |
| Finite-test supervision | [Guardian/process](../tests/test_campaign_supervision.py), [HTTP/socket](../tests/test_campaign_watch.py), [control strip](../tests/test_investigation_session.cjs), [live-path dress rehearsal](../tests/test_live_path_dress_rehearsal.py) | Pre-admission readiness handshake, post-admission viewer isolation, Pause and its recorded reason, full loopback `$0` launch-to-browser-to-Resume composition, and macOS Seatbelt curator tail drain; synthetic protocol and loopback provider evidence, not physical attention or real gameplay. |
| Compiled adapter | [Native check](../tests/computer_native_check.py), [lock check](../tests/computer_lock_check.py), [pipeline check](../tests/computer_pipeline_check.py) | Actual SDL/socket/inherited-lock behavior in a fixture; separate from CDDA usability. |
| Spectator control path | [HTTP boundary](../tests/test_server.py), [gateway and viewer forwarding](../tests/test_campaign_watch.py), [player isolation](../tests/test_player_isolation.py) | Custodian routes, forwarding limits and viewer-outage independence, Pause reasons, and that the player driver and host never name the evaluator or viewer; rendered browser/native evidence remains separate. |
| Real game | [Native acceptance](operations/native-acceptance.md) | Actual visible input effects, authentic useful work, save/new-child reload and separate normal exit on frozen source. |

## Select checks from the changed responsibility

For a development checkpoint, use the fast check (the enabled commit hook
counts on matching inputs) and relevant focused tests. The default `.venv/bin/python tools/check.py` runs full
portable regression with the routine test suite. Add `--scale` to include the
72-hour synthetic soak of 262,144 operations and 4,096 PNGs. For just the scale
test file, run `ENACTIVE_RUN_SCALE=1 .venv/bin/python -m pytest -q
tests/test_continuous_play_scale.py`. Small-store checks still cover the query plan,
eviction and amendment pagination, along with WAL integration.
Use the explicit CI profiles under the protected CI policy. Broad
source changes require full regression before merge. Checks never install packages.
Use [one complete profile](workflows/ci-profiles.md#jobs-of-the-check) for
the integrated candidate. For a focused browser check use
`PYTHON="$PWD/.venv/bin/python" node tests/test_viewer.cjs`.
When the checker prints a failure log path, open it under `.runtime/ephemeral/checks/`.
Routine checks, including the pre-commit hook, validate the tracked evidence index
and manifests and check each indexed study directory when the store is present.
Run `python -m tools.evidence verify` for the retained file set, total bytes, and
read-only permissions. Run `python -m tools.evidence verify --full` or add
`--verify-evidence-full` to the checker to also hash every retained file.
The [cleanup procedure](operations/evidence-cleanup.md) explains when to verify
the full store and how to cite a log.

A schema change needs ingress/version/negative cases at each affected consumer.
A player/test-context change also needs typed nested result projection with opaque
authored data intact, original operator accounting, rejected executable old views
and fresh-store refusal. External-control checks cover identity, bounded lines,
duplicates/EOF, direct finish origin, unsent-call suppression, inherited stop
before successor MCP/fetch and independent stopping without a model reply or save.
Context estimates and validators do not prove capacity adequacy: before a finite
test, the lead forecasts burst/in-flight delay against all ending reserves.
A custody or handoff change needs original collection, cancellation, permanent
Pause, quiescence and no renewed limits. A source/native change needs compiled
interoperability and real-game qualification as applicable.

## Responsibility assurance

Parent [architecture assurance](architecture.md#responsibility-assurance) routes
to component-specific invariants and evidence limits. Tests should observe failure
responsibility, not mirror implementation literals. Strict ingress/version tests,
compiled interoperability and independent migration review own the boundary.

## Engineering assurance

The strict lane includes metadata/local references, document checks, import boundaries,
syntax/lint and whitespace in the declared profile. Metadata and parser success
cannot establish content truth. Independent review
compares changed claims/flows with actual contracts and source.

## Review overlap by failure responsibility

Keep a test at the layer that owns the invariant; retain another only where it
adds a distinct consumer/failure boundary. The portable suite, compiled native
fixtures, actual gameplay and protected PR checks are separate lanes.
Record each executed command, exact result and unrun lane. A passing double never
replaces a real failure; a repaired source does not relabel prior outcomes.

## Keep state, clocks and cost honest

Tests and reports preserve original operation/source IDs, deadlines, capacities,
partial delivery and unknowns. Do not replay uncertain input or reopen a used
package. Host HTTP attempts, configured estimates, conservative reservations and
invoices are distinct. Monotonic elapsed time, original capture time and read
time are distinct. [Production outcomes](acceptance/2026-10-29-computer-control.md)
retain actual play and its limits separately from source and protected CI receipts.
