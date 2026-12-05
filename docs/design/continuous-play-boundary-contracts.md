---
owner: lead
status: active
date: '2026-12-05'
scope: 'Approved target boundary contracts, single coordinated S-MIGRATION cutover, disjoint worktree ownership, and shared verification plan for cap-free continuous play (#1188-#1191)'
review_trigger: 'Coordinated #1188-#1191 cutover merges into active contracts and components, or an owner decision alters these target boundaries'
---

# Cap-free continuous-play boundary contracts (`#1193`)

## At a glance

- **Purpose.** Pin the shared boundaries across `#1188` (cap-free custody and storage), `#1189` (rolling envelope spend and brokered upstream access), `#1190` (continuous lineage lifecycle, Board, Notes, and rolling Sleep), and `#1191` (bounded multi-day curator, viewer, and evaluation polling) so all four leaves land in **one coordinated `S-MIGRATION` contract cutover** with zero redundant schema bumps, zero double fixture rewrites, and one serialized compiled native qualification.
- **Target vs. current enforced behavior.** This page specifies the **approved target** contracts to implement in `#1188`–`#1191` ([5 December 2026 decision](../decisions/owner-decisions.md#continuous-play-boundary-contracts-1193-2026-12-05)). Currently enforced behavior on `main` remains `campaign-run/16`, `campaign-receipt/8`, `player-driver/8`, `player-host/14`, `lineage-head/1`, `spend-authorization/1`, `curator-runner-config/3`, `sleep-consolidation/1`, `operational-notes/1`, `computer-session/1`, and `spectator-view/7` (with isolated historical reading under `harness/historical/` from `#1187`). `#1170` Stage 2 remains held at `$0` until `#1186` lands, Stage 2 is re-frozen and re-priced, and fresh `C-SPEND` approval is granted.
- **Settled owner policies ([5 December 2026](../decisions/owner-decisions.md#continuous-play-boundary-contracts-1193-2026-12-05)).**
  1. **Single shared rolling budget with no artificial internal sub-caps:** once the overall owner budget envelope is set, foreground play, reflection, live curator/hygiene, and Sleep allocate freely from it toward playing the game — zero per-admission slices and zero artificial background share caps. Intentional gameplay/efficiency controls stay: the overall envelope + external provider key cap, the protected foreground finish-up reserve `R`, Sleep's `<5%` RSI-tax token efficiency bound, and failure-loop rate breakers.
  2. **Best-effort local cost tracking:** record exact provider-reported costs in canonical decimal USD when present; if a stream drops or returns without usage, log the gap diagnostically and release/estimate best-effort rather than permanently wedging or revoking the envelope (within a handful-of-dollars tolerance backed by the external provider key cap).
  3. **Oldest-unpinned pixel eviction with explicit `evicted` markers:** retain immutable frame metadata/SHA-256 forever, retain recent pixels and all active `frame_pins`, reclaim oldest unpinned pixels in bounded batches before the free-disk floor, mark evicted frame reads distinctly as `evicted` (never awarding unverified coverage), trigger orderly finish-up if active pins prevent headroom, and offer an opt-in full-retention study flag.
  4. **Emergency Pause is strictly terminal:** neither operator-attested checkpoint continuation nor prior-head rollback is allowed after Emergency Pause — zero Pause continuation code and zero rollback save-clone machinery. Planned stops and continuation use orderly finish-up exclusively.

## 1. Single coordinated `S-MIGRATION` contract cutover

All live contract changes across `#1188`–`#1191` land together in one coordinated cutover under [S-MIGRATION](../standards/migration.md) (no mixed live versions, no compatibility shims; sealed historical runs stay isolated under `harness/historical/`):

| Contract | Current enforced | Approved target | Coordinated changes |
| --- | --- | --- | --- |
| `campaign-run` | `campaign-run/16` | `campaign-run/17` | Drops `labels.admission`, `wall_seconds`, `max_actors`, mechanical `limits.max_*`, `ending_reserve`, and per-package `spend_limit_usd`. Binds `lineage` (`{key, config_sha256, parent_checkpoint_sha256, claim_id}`), `authorization` (`{id, policy_sha256}`), `storage` (`{floor_bytes, finish_bytes, recent_frame_seconds, pin_all_frames}`), `operation_bounds`, `recovery`, and `finish_up` (`{grace_seconds}`). Moves live knowledge, reflection, curator, and persistence settings to frozen `lineage-config/1`. |
| `player-driver` | `player-driver/8` | `player-driver/9` | Bounded `O(1)` root summary (`{schema, session, outcome, finish_up, actor_count, last_actor, actor_index_sha256, board_tip, operation_tail, settled_through}`). Removes embedded unbounded `actors[]` array and zeroed `recall` fields; actor settlements stream to an ordered digest-verified actor log. |
| `campaign-receipt` | `campaign-receipt/8` | `campaign-receipt/9` | Bounded `O(1)` root summary (`{schema, session, manifest_sha256, started_at, ended_at, outcome, custody, pause, driver_ref, spend, store_seal, save_evidence_ref}`). Removes triple-embedded driver actor arrays and zeroed `recall` fields. |
| `player-host` & inputs | `player-host/14` (`player-host-inputs/6`) | `player-host/15` (`player-host-inputs/7`, telemetry 15) | Removes `api_key_env`, local `spend_limit_usd`, `unpriced_*`, reflection dollar cap, and 24.8-day lease-duration timers (retaining per-request deadlines). Adds scoped loopback spend-broker capability + correlation header (`actor_id` + `request_id`), hash-bound separate private `operational-notes.json`, and distinct `broker-refusal` telemetry event. |
| `lineage-head` | `lineage-head/1` | `lineage-head/2` + `lineage-config/1` | Drops 7-contract pins, `admission` counter, and inline `source_roots`. Immutable checkpoint record binds `{session, parent_checkpoint_sha256, closeout_sha256, save_manifest_sha256, board_commit, knowledge_commit, notes_tip, source_catalog_tip}`. Ordinary verified close-out advances the head automatically via short CAS; Emergency Pause leaves the session permanently terminal. |
| `spend-authorization` | `spend-authorization/1` | `spend-authorization/2` | One shared rolling SQLite WAL envelope across foreground player, reflection, live curator/hygiene, and Sleep with protected finish-up reserve `R` and best-effort cost tracking. Drops per-package lane reservations, session slices, artificial background sub-caps, and second player reserve. Canonical exact decimal USD strings everywhere. |
| `curator-runner-config` | `curator-runner-config/3` | `curator-runner-config/4` | Drops admission/session spend caps and lifetime `12/admission` SSE release counters; retains explicit request, response, window, stall, and tail-drain bounds. |
| `sleep-consolidation` | `sleep-consolidation/1` | `sleep-consolidation/2` | Consumes rolling closed Wake segments (`{session, op_seq_range, attempt_range}`) strictly below `settled_through` instead of admission lists. |
| `operational-notes` | `operational-notes/1` | `operational-notes/2` | Retains polarity, `[iff]`, provenance, authority rules, and 2,048-token / 32-record / 64-rejection bounds; anchors each record to `{session, op_seq, source_id, source_sha256, observed_wall, clock_label}`. |
| `computer-session` | `computer-session/1` (`user_version=1`) | `computer-session/2` (`user_version=2`) | Explicit `operations(seq INTEGER PRIMARY KEY AUTOINCREMENT, ..., status, settled)`, append-only `changes(seq INTEGER PRIMARY KEY AUTOINCREMENT, ...)`, indexed `native_intents(op_seq)` + partial index `WHERE receipt IS NULL`, `sources(..., state)`, `frame_pins(...)`, and `session_state(singleton, session, settled_through, sealed)`. |
| `spectator-view` | `spectator-view/7` | `spectator-view/8` | Adds `settled_through`, typed frame availability (`retained`/`evicted`/`missing`), `finish_up`, cursor-paged actors and Board commits, and unified continuous Wake/Sleep lineage timeline. |

Dependent wire and support contracts updated in the same cutover: `computer-request/4`, `computer-operation/2`, `player-computer-operation/2`, `computer-start/2`, `computer-ready/2`, `computer-status/3`, `campaign-watch-terminal/5`, `player-source-index/2`, `trace-projection/4`, and `dev-run/4`.

## 2. Custody, monotonic native IDs, WAL hygiene, and settled watermark (`#1188` ↔ `#1191`)

### Monotonic 128-bit native IDs and Pause latch

- Replace the fixed 65,536-entry `seen` hash set in `harness/computer/native/bridge.mm` (`seen.size() < 65536`) with an `O(1)` canonical 32-lowercase-hex high-water mark (`id > last_seen`). A repeated or decreasing native ID permanently fences without issuing a second receipt. Operation IDs remain client-chosen idempotency keys.
- Lock hierarchy (deadlock-free, zero store I/O on Pause):
  - Normal operations serialize under existing `ComputerRuntime.serial`: allocate a strictly increasing 128-bit ID under a tiny `_id_lock` → durably commit `native_intents` to SQLite (`_send_lock` is **not** held during disk I/O) → acquire `_send_lock` → check the `stopped` latch (if Pause overtook, refuse `NoDispatch` before any byte; the allocated ID stays consumed) → verify `id > _last_published_id` → write wire frame → update `_last_published_id`.
  - Emergency Pause latches `stopped = True` immediately → acquires `_send_lock` (`0.25 s` bounded, never blocked by `serial` or SQLite I/O) → allocates `pause_id` under `_id_lock` → registers `_pending[pause_id]` under `_condition` (lock order `_send_lock` → `_id_lock` → `_condition`, zero store I/O) → writes Pause frame.

### Canonical sequence, settled watermark, and multi-day SQLite WAL discipline

- One canonical insertion order `operations.seq` (`INTEGER PRIMARY KEY AUTOINCREMENT`) replaces both implicit `rowid` (previously used by evaluation) and wall-clock `(created_wall, id)` (previously used by curator, snapshot, and source index), preventing wall-clock regressions from diverging step numbers.
- An append-only `changes(seq INTEGER PRIMARY KEY AUTOINCREMENT, ...)` log records every mutation (`finish`, `native_result`, `add_collection`, `link_native_source`, `put_source`, `evict_source`) in the same transaction.
- `session_state.settled_through` advances transactionally to the greatest `seq` before the first unsettled operation. An operation settles only when its terminal receipt (including late `collections` rows) and any captured source bytes, metadata, and receipt link are durable. Unknown deliveries never settle; unresolved suffixes stay preserved separately at shutdown.
- **SQLite WAL hygiene (preventing `-wal` starvation and `0.25 s` busy-timeout self-Pause):**
  - Writer configures `PRAGMA journal_mode = WAL`, `PRAGMA synchronous = FULL`, `PRAGMA journal_size_limit = 67108864` (64 MiB), and passive autocheckpoint.
  - Only the executor's own connection runs opportunistic `PRAGMA wal_checkpoint(TRUNCATE)` under the store lock between operations with busy timeout `0` (never from a second connection or background thread, which could block writers past the `0.25 s` timeout and stop the run). Recorded `-wal` size feeds disk-pressure accounting.
  - Every reader (curator snapshot, evaluation, live viewer, Sleep) runs one short explicit `BEGIN ... COMMIT` transaction with a progress-handler bound, closes its connection between polls, reads `(cursor, settled_through]` incrementally, and coordinates via the shared read lock + `store-closing.json` marker so close-out cleanly truncates `-wal` to `0` bytes before sealing.
- Replace 3-digit `actors/{index:03d}` folders with canonical actor IDs (`actor-<N>` sorted numerically by `ordinal`, never lexically).

### Free-disk floor and pin-safe rolling frame retention

- `frame_pins(owner_kind, owner_id, source_id, expires_at)` protects: latest actor view, in-flight sources/results, active Board/Notes/knowledge citations, checkpoint evidence, active curator/Sleep windows, evaluation selections, and sealed evidence.
- A single retention writer tombstones unpinned frames (`sources.state = 'evicted'`) before unlink, retries interrupted unlinks, preserves immutable SHA-256 and metadata rows forever, and replaces journal PNG copies with references to the retained source.
- Before large writes, measure available volume space accounting for worst-case operation, WAL, and staging bytes. Reclaim oldest unpinned pixels in bounded batches before `storage.floor_bytes`, trigger `request_finish_up` at `storage.finish_bytes` if active pins prevent headroom, and return `evicted` distinctly from missing or corrupt bytes (never awarding unverified coverage). An optional `storage.pin_all_frames` study flag pins every frame at higher disk cost.

## 3. Unified local spend broker, rolling budget, and shared finish-up (`#1188` ↔ `#1189`)

### Unified trusted local spend broker (`tools/spend_broker.py`)

Generalize `harness/curator/proxy.py` (`ModelProxy`) into one custodian-owned local loopback HTTP spend broker shared by foreground player, reflection, live curator/hygiene, and Sleep, backed by SQLite WAL `spend-authorization/2`:

- The broker holds the upstream provider credential; all hosts receive scoped loopback capability tokens only (eliminating raw provider keys from the player host process).
- Six required integration guarantees from the Round 2 code audit:
  1. Upstream origin and routing pinning move into the broker; the player host validates its loopback broker capability URL.
  2. Transparently forward `content-type`, `request-id`, `x-request-id`, `retry-after`, `retry-after-ms`, and `x-should-retry` response headers so provider request IDs and millisecond retry delays remain intact.
  3. Derive stable player session affinity from the mechanical `session` ID (never a random per-session curator token) so successor actors keep prompt-cache locality.
  4. Return a distinct broker refusal status/header classified **before** upstream 429 retry logic, emitting a dedicated `broker-refusal` telemetry event distinct from `provider-refusal`.
  5. **Aborts:** after placing a hold and before connecting upstream, check the client socket for EOF and release pre-dispatch aborts as `$0`; on post-dispatch client disconnect (including Emergency Pause), cancel the upstream connection immediately so upstream generation halts.
  6. Pass a correlation header (`actor_id` + `request_id`) to bind broker settlement rows directly to host telemetry.
- **Canonical wire money format:** exact plain decimal USD strings (`0` or `[1-9][0-9]*` with optional `.[0-9]+`, no scientific notation, no sign, no leading/trailing zeros, no JSON floats), parsed once at provider ingress into Python `Decimal`.

### Rolling budget allocation, best-effort accounting, and SSE stall recovery

- **Single shared rolling pool:** foreground player, reflection, live curator/hygiene, and Sleep draw freely from one overall `spend-authorization/2` envelope (`limit_usd`, `finish_reserve_usd`, `expires_at`) with **zero per-admission slices and zero artificial background sub-caps**.
- **Protected finish-up reserve `R`:** ordinary requests across all lanes require `tracked_spend + active_holds + new_hold + max(0, R - finish_spent_or_held) <= limit_usd`. Once `request_finish_up` is active, only the finishing foreground actor may draw `R` (`finish_spent_or_held + new_hold <= R` and `tracked_spend + active_holds + new_hold <= limit_usd`). Every dispatch checks `expires_at`. Hold concurrency admits up to three concurrent player-side holds (foreground + stall retry + reflection).
- **Best-effort cost tracking:** when upstream returns authoritative cost, settle the hold to that exact decimal USD amount; when a stream drops, is cancelled, or completes without usable cost, log the missing-usage diagnostic, estimate from recorded token usage if available or release the transient hold (never permanently wedging or revoking the envelope across restarts). The owner's external provider key cap remains the hard ceiling.
- **Curator SSE stall recovery (replacing `12/admission`):** replace the lifetime `12/admission` release counter with bounded header, semantic-progress idle (keepalives do not reset), and absolute request deadlines; allow at most one retry of a pre-output stalled window with backoff, and enforce a persisted route/lane failure-loop rate breaker (`3` failures in `5 min`, `60 s` half-open probe, exponential cooldown capped at `5 min`).
- **Shared finish-up trigger interface (strictly independent of Pause):** `request_finish_up(session, cause, observed_at, hard_deadline) -> finish_up_id` is invoked by disk pressure, imminent envelope expiry, spend reserve exhaustion, broker crash, operator finish-up request, or experiment policy. First cause wins durably; the driver delivers one `orderly_stop` across normal handoff and suppresses optional paid work. Emergency Pause uses its own immediate latch and outranks finish-up, tail drain, and head publication.

## 4. Continuous lineage, strictly terminal Pause, Board, Notes, and rolling Sleep (`#1190` ↔ `#1191`)

- **Lineage lifecycle and strictly terminal Emergency Pause:**
  - Ordinary verified close-out automatically advances `lineage-head/2` under game-lock → lineage-lock ordering via short CAS and releases the launch claim (retiring manual `convert`/`advance` ceremony, 7-contract pins, and `labels.admission`).
  - **Emergency Pause is strictly terminal:** `POST /api/pause` immediately fences native input, tears down owned processes, seals the interrupted receipt and custody proof, and ends that session permanently with **neither checkpoint continuation nor prior-head rollback** (no rollback backup clones, no Pause-attestation persistence mode). Planned stops and resumed lineages use orderly finish-up (`request_finish_up`) exclusively.
- **Authoritative Board commit stream and bounded close-out:**
  - Every authored, cut, or reflection Board mutation appends one durable fsynced commit (`{session, actor, ordinal, parent_sha256, cause, request_id, tool_call_id, state_sha256, state}`) before acknowledgement. Host telemetry carries pointers only; viewers page commits incrementally without re-verifying history.
  - Actor settlements and save manifests stream as ordered digest-verified records; root `driver.json`, `receipt.json`, and `watch-terminal.json` remain `O(1)` in actor count, eliminating fixed-byte proof-reader ceilings.
- **First-class private `operational-notes/2` and rolling Wake-segment Sleep:**
  - The driver delivers hash-bound `operational-notes.json` separately to the player host at initial start and each verified handoff; the host renders it as a dedicated non-authoritative model-input part surviving context cuts.
  - Curator trace projection copies only an explicit allowlist of public files (`prompt.txt` → `received.txt`); `operational-notes.json`, its rendered parts, and private manifest entries are excluded (verified by negative sentinel tests on both initial start and mid-lease handoff).
  - Sleep claims disjoint closed Wake segments strictly below `settled_through` and the foreground attempt frontier, stages and runs model calls **outside** game and lineage locks (enforcing the `<5%` RSI-tax token efficiency bound `floor((W - 1) / 20)` across all attempts, retries, and rejections), and publishes via short CAS on `(branch_epoch, notes_base, expected_cursor, pinned_inputs)`. The next actor handoff adopts newly pinned Notes by default.

## 5. Disjoint worktree ownership and shared verification (`#1188`–`#1191`)

| Leaf / Owner | Exclusive Paths | Sequencing |
| --- | --- | --- |
| **`#1188` Custody & storage** | `harness/computer/**`, `tests/test_computer_*.py`, `tests/computer_*_check.py` | **Ready now (Parallel Phase B with `#1189`).** Freezes 128-bit monotonic IDs, `computer-session/2`, `settled_through`, `frame_pins`, WAL hygiene, and disk-floor API. |
| **`#1189` Spend broker & rolling envelope** | `tools/spend_authorization.py`, `tools/spend_broker.py` (new), `harness/curator/proxy.py`, `tools/curator_host/providers.py`, spend/broker/proxy tests | **Ready now (Parallel Phase B with `#1188`).** Freezes `spend-authorization/2`, broker capability/header/refusal/correlation API, exact decimal USD, best-effort settlement, and `request_finish_up`. |
| **`#1190` Lineage, Board, Notes & Sleep** | `tools/lineage_head.py`, `tools/campaign_resume.py`, `tools/source_index.py`, `harness/player/source_index.py`, focused lineage/Pause-terminal/Notes tests | Starts once `#1188` + `#1189` interfaces freeze; disjoint from `#1191`. |
| **`#1191` Bounded readers & scale verification** | `harness/trace/**`, `harness/evaluation/**`, `harness/viewer/**`, `web/**`, `harness/curator/{hygiene,runner,window,operational_notes}.py`, `tools/curator_host/{sleep,sleep_gate,sleep_model,wake_metrics}.py`, focused reader + synthetic multi-day scale tests | Parallelizable with `#1190` against frozen `computer-session/2` and `lineage-head/2` interfaces. |
| **Single Lead Integrator** | `tools/campaign_{package,player,run,supervision,watch}.py`, `tools/player_host/**`, `tools/curator_host/live_runner.py`, `harness/application.py`, `harness/player/journal.py`, schemas, shared fixtures, current docs | Integrates all four leaves into **one coordinated `S-MIGRATION` cutover** with full portable regression, the shared multi-day synthetic scale fixture, and one serialized compiled native qualification. |

### Shared verification checkpoints

1. **Shared multi-day synthetic scale fixture (`#1191` + integrated cutover):** deterministic 72-hour synthetic run (`262,144` operations, `>= 131,072` native publications, `1,024` actors, all spend lanes, real current producers, synthetic clock, provider stand-ins) proving:
   - `O(1)` early vs. late per-poll cost and constant root summary sizes independent of actor count;
   - exact cursor/page union with zero duplicates across wall-clock regressions, restart at `settled_through`, and late original `collections` receipts;
   - WAL checkpointing under active readers without tripping the `0.25 s` write timeout;
   - disk-pressure oldest-unpinned eviction preserving every active pin class, returning distinct `evicted` markers, and never awarding unverified coverage;
   - best-effort missing-usage recovery without wedging the rolling envelope and reserve protection restricted to the finishing actor;
   - strictly terminal Emergency Pause (refusing both checkpoint advancement and rollback);
   - Sleep CAS race (single winner, zero token double-counting), default next-actor Notes adoption, and negative sentinel proof that `operational-notes/2` never leaks into curator `received.txt` or projected traces.
2. **Single serialized compiled macOS SDL native qualification (integrated checkpoint, `#1188` is the sole bridge edit):** build adapter and fixture once from pinned source and serially run `tests.computer_native_check` (`qual-native`), `tests.computer_pipeline_check` (`qual-pipeline`, extended with multi-actor turnover), and `tests.computer_lock_check` (`qual-lock`), verifying strictly monotonic 128-bit IDs fence repeats/decreases, Pause beats blocked store I/O and backpressure, retired actor tokens cannot act, and single-writer exclusion holds until child exit.

[Documentation map](../documentation.md) · [Owner decision log](../decisions/owner-decisions.md#continuous-play-boundary-contracts-1193-2026-12-05)
