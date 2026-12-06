---
owner: lead
status: historical
kind: measurement
date: '2026-11-29'
scope: '$0 offline #1083 runtime comparison (CPython WASI, pydantic-monty, QuickJS-NG WASI) on macOS arm64 and native Ubuntu 24.04 x86_64 plus sealed #1060 992-decision baseline replay and kill-switch evaluation'
---

# `#1083` `$0` offline program runtime and `#1060`-fixture spike

## At a glance

- **Question.** Before paying the 5-schema `S-MIGRATION` cost of the coordinated `#465 + #468 + #469` (`campaign-run/15`) cutover, (1) can an isolated multi-file policy over a strictly game-neutral host pixel/matching ABI (`pixel-abi/1`) handle concrete `#1060` recurring stretches and beat `always_yield` and a fixed rule table on meaningful coverage without routine VLM slot calls, and (2) which candidate runtime (`CPython WASI` via `wasmtime-py`, `pydantic-monty`, or `QuickJS-NG WASI` via `wasmtime-py`) best meets isolation, determinism, memory/CPU caps, and latency on both macOS arm64 and native Ubuntu 24.04 x86_64?
- **Answer — Trigger the `#1083` kill-switch: NO-GO on opening the `campaign-run/15` cutover now (`$0.00` spend, zero schema bumps). Technical runtime winner (if `#465` ever reopens later): `QuickJS-NG WASI Reactor`.**
  - **Kill-switch triggered on `#1060` coverage:** Across all `992` sealed `#1060` Lineage 2 `computer_input` decisions (`995` SHA-256-verified `960×640` RGBA PNGs across `A01`–`A03`, replayed locally on macOS arm64), the multi-file policy with vendored `helpers/screen` and sliding manifest-pinned templates achieved **`14 / 992` (`1.41%`)** full useful-action proxy (`12 / 987` = **`1.22%`** excluding the `5` disclosed reference frames), beating the static exact-hash `fixed_rule_table` (`13 / 992` = `1.31%` full; `11 / 987` = `1.11%` held-out) by only **`+1` decision (`+0.10` percentage points)** while emitting `+1` extra unadjudicated divergent action batch (`6` vs. `5`; total batch divergences `8` vs. `6` full and `7` vs. `5` held-out, where `eval_1060.py` also counts labeled target `A03 1369` as a batch divergence against the actor's multi-key batch). **`98.0%` of decisions (`972 / 992`, exact `97.98%`, `100%` no-slot-call rate)** remained yields. Moreover, search windows, target labels, and synthetic shifts were authored with the `#1060` trace in view—so "held-out" applies to template pixel bytes only—strengthening the no-go verdict. While the multi-file policy sharply improved targeted held-out fixture classification (`10/11` exact action/yield-reason agreement vs. `3/11` for `fixed_rule_table` and `2/11` for `always_yield`, proving helper reuse across a second visual binding), almost all of that gain was classifying yield screens as `precondition_failed` rather than `unrecognized_screen` rather than automating recurring multi-step play.
  - **Runtime winner (`QuickJS-NG WASI Reactor`):** Passed every isolation, memory/fuel trap, and recovery check on both macOS arm64 and native Ubuntu 24.04 x86_64 with the lowest warm step latency on both platforms (single-run ranking: **`9.82 ms` median / `10.02 ms` p95** on macOS arm64 `full-1060` and **`9.97 ms` / `10.12 ms`** on macOS `synthetic`; **`42.15 ms` median / `43.02 ms` p95** on Ubuntu 24.04 x86_64 `synthetic`, of which `~30.8 ms` on Ubuntu is host PNG decode + sliding NumPy `match`), moderate synthetic RSS (`178.2 MiB` macOS / `125.9 MiB` Ubuntu delta), `1.56 MB` Wasm artifact, and `100%` byte-identical canonical outputs across all `12` synthetic fixtures on both architectures (verified by direct cross-report comparison across all four runtime variants) and all `992` `#1060` decisions on macOS arm64.
  - **Runner-up (`pydantic-monty 1.7.0`) and disqualified (`CPython WASI`):** `pydantic-monty` had the fastest cold start (`12.72 ms` macOS `full-1060`, `19.09 ms` macOS `synthetic`, `49.11 ms` Ubuntu `synthetic`) and lowest parent RSS (`47.2 MiB` macOS / `44.5 MiB` Ubuntu synthetic delta + separate native worker RSS up to `71.4 MiB` reaped on Ubuntu), but listed its mounted read-only `/bundle` directory on `os.listdir(".")`, accumulated per-checkout suspension limits (requiring a fresh REPL checkout every step), and retained guest mutations after traps until reset. Stock `CPython WASI` (`python-3.12.0.wasm`, `26.3 MB`) booted a fresh interpreter every step (`100.18 ms` macOS `full-1060`, `172.27 ms` macOS `synthetic`, `195.35 ms` Ubuntu `synthetic` warm; **`3,922.70 ms`** Ubuntu cold; **`606.3 MiB`** macOS / `439.3 MiB` Ubuntu synthetic RSS delta) and allowed `import subprocess` from its bundled stdlib (blocked at execution by WASI).
- **What is not known.** Passive replay evaluates each recorded decision independently from its original pre-action frame (continuing past the first consequential divergence to measure full-campaign coverage, unlike `#996`'s gate rule that stops trajectory comparison at the first divergence) and cannot establish counterfactual safety or live gameplay utility if divergent proposals were executed. Whether future unseen multi-day campaigns (`#1084` `S2` or later worlds) exhibit substantially higher routine recurrence—or whether model-slot delegation (`#466`) rather than zero-slot pixel policies is required—remains unmeasured.
- **Owner decision needed.** Recommended action under the `#1083` stop condition: **hold `campaign-run/15` (`#465 + #468 + #469`) in `Backlog`**, keep `main` on `campaign-run/14` through `#1084` (`S2` live validation), and revisit `#465` (with `QuickJS-NG WASI Reactor` as the vetted runtime baseline) only if later live play demonstrates substantial recurring stretches or explicitly scopes `#466` model-slot policies.

[Issue #1083](https://github.com/CVX-Hull/enactive/issues/1083) · [Issue #465](https://github.com/CVX-Hull/enactive/issues/465) · [29 November 2026 `#465` decision](../decisions/owner-decisions.md#program-runtime-spike-libraries-and-developer-split-465) · [Bounded program interface](../design/bounded-program-interface.md) · [Prospective curator gate](../design/prospective-curator-gate.md) · [Spike README](https://github.com/CVX-Hull/enactive/blob/cab8f41913bdea7c06f9c159d33f37efa3dbb650/tools/program_spike/README.md)

## Exact commands and measured environments

- **macOS arm64 (Darwin, Python `3.14.10`, local sealed `#1060` + synthetic):**

```sh
spike_root=.runtime/spike-1083
python3.14 tools/program_spike/setup_env.py --root "$spike_root"
.venv/bin/python -m pytest -q tests/test_program_spike.py
"$spike_root/venv/bin/python" -m pytest -q tests/test_program_spike.py
"$spike_root/venv/bin/python" -m tools.program_spike.benchmark \
  --mode synthetic --out "$spike_root/results-synthetic.json"
"$spike_root/venv/bin/python" -m tools.program_spike.benchmark \
  --mode full-1060 --out "$spike_root/results-macos-arm64.json"
```

- **Native Ubuntu 24.04 x86_64 (Linux `x86_64`, Python `3.14`, GitHub Actions run [`46318109710`](https://github.com/CVX-Hull/enactive/actions/runs/46318109710) on commit `775176e6`, artifact `program-spike-ubuntu-24.04-x86_64`, synthetic suite only — zero sealed evidence uploaded):**

```sh
test "$(uname -m)" = x86_64
python tools/program_spike/setup_env.py --root .runtime/spike-1083
.runtime/spike-1083/venv/bin/python -m pytest -q tests/test_program_spike.py
.runtime/spike-1083/venv/bin/python -m tools.program_spike.benchmark \
  --mode synthetic --out .runtime/spike-1083/results-ubuntu-x86_64.json
```

Provenance note: both the local macOS benchmark JSON files (captured immediately before commit `775176e6`) and the Ubuntu 24.04 x86_64 artifact (run `46318109710` on `775176e6`) ran identical benchmark code. After primary review, `envelope.py` (`ensure_ascii=False` UTF-8 manifest digest), `runtimes/wasi.py` (automatic store discard on trap by default), and `probes.py` (real outside canary modules, real `sys.executable` subprocess probe, and explicit `CWD_LISTED` reporting for Monty) were hardened and re-verified locally on macOS arm64 (`12/12` isolated pytest passes). The temporary PR workflow used to capture run `46318109710` was removed before merge (`R-CONTROL-BLOAT`).

## Pinned runtime builds (`pixel-abi/1`)

| Candidate | Pinned `runtime_build` | Execution model |
| --- | --- | --- |
| `CPython WASI` | `wasmtime-py/51.0.0:python-3.12.0.wasm@e5dc5a398b07b54ea8fdb503bf68fb583d533f10ec3f930963e02b9505f7a763` | Compiled Wasm module reused; fresh WASI command + CPython interpreter per step (`64 MiB` linear memory, `1e9` fuel; no wall-clock timer). |
| `pydantic-monty` | `pydantic-monty/1.7.0:local-pure-monty` | Native worker pool reused; fresh bounded REPL checkout + read-only mounted bundle per step (`8 MiB` guest heap, `250 ms` feed / `500 ms` turn, `120` recursion, `128` suspensions). |
| `QuickJS-NG WASI Reactor` | `wasmtime-py/51.0.0:qjs-wasi-reactor.wasm@8afa5d73287af5573613e15d5e633e91d8e096b40676f424f104087bc1416678` | Compiled module, WASI reactor, JS runtime, context, and ESM imports kept warm; Wasm store automatically discarded on trap in default mode (`64 MiB` linear memory, `8e7` fuel/step; no wall-clock timer). |
| `QuickJS-NG WASI Command` | `wasmtime-py/51.0.0:qjs-wasi.wasm@2c218412cb8b17e46ee91bea7556ec38f5b9b6bd6312fddd3ceeed14aa71eaaa` | Compiled Wasm module reused; fresh WASI command + JS runtime per step (`64 MiB` linear memory, `8e7` fuel/step; no wall-clock timer). |

## Host `pixel-abi/1` primitive latencies (ms, `n = 20`)

Both platforms decoded `960×640` 8-bit RGBA PNGs with `Pillow==13.0.0` and executed strictly game-neutral integer `pixel-abi/1` primitives with `numpy==2.5.4`:

| Primitive | macOS arm64 median / p95 (ms) | Ubuntu 24.04 x86_64 median / p95 (ms) |
| --- | ---: | ---: |
| `png_decode` (`960×640` RGBA) | `1.326` / `2.109` | `11.754` / `12.081` |
| `pixels` (`65,536`-pixel RGBA copy) | `0.006` / `0.010` | `0.015` / `0.032` |
| `region_hash` (`65,536`-pixel view) | `0.102` / `0.105` | `0.203` / `0.218` |
| `region_diff` (`65,536`-pixel view) | `0.315` / `0.322` | `1.220` / `1.253` |
| `match` (sliding route view `[322, 294, 306, 52]`) | `4.839` / `5.237` | `19.029` / `19.233` |

## Side-by-side runtime benchmark (macOS arm64 vs. Ubuntu 24.04 x86_64)

Latencies cover `n = 3` cold starts (engine/module setup + first PNG-to-validated-output step) and `n = 20` warm steps (PNG decode + guest execution + host ABI calls + output validation). Treat single-run latency medians as a relative ranking rather than exact point estimates (for example, CPython WASI warm median moved from `100.18 ms` in the macOS `full-1060` run to `172.27 ms` in the macOS `synthetic` run). RSS delta is measured in a separate isolated child process per runtime and labeled by workload (`synthetic` apples-to-apples across macOS and Ubuntu, plus macOS `full-1060`). Paired callback overhead is `(step_10_calls - step_1_call) / 9`.

| Runtime | Platform & workload | Cold median / p95 (ms) | Warm median / p95 (ms) | Peak RSS delta (MiB) | Callback 1 / 10 / +1 inc (ms) | 65,536-px copy step (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `CPython WASI` | macOS arm64 (`synthetic`) | `870.22` / `958.95` | `172.27` / `187.46` | `606.3` (`652.0` HWM) | — | — |
| `CPython WASI` | macOS arm64 (`full-1060`) | `481.63` / `483.96` | `100.18` / `101.46` | `631.2` (`676.2` HWM) | `89.91` / `90.30` / `0.061` | `90.46` |
| `CPython WASI` | Ubuntu 24.04 x86_64 (`synthetic`) | `3922.70` / `3979.00` | `195.35` / `200.00` | `439.3` (`494.5` HWM) | `158.53` / `160.84` / `0.170` | `159.58` |
| `pydantic-monty` | macOS arm64 (`synthetic`) | `19.09` / `26.63` | `12.00` / `14.29` | `47.2` (`+9.9` child) | — | — |
| `pydantic-monty` | macOS arm64 (`full-1060`) | `12.72` / `12.73` | `11.12` / `11.81` | `61.5` (`+10.0` child) | `1.97` / `2.13` / `0.019` | `2.04` |
| `pydantic-monty` | Ubuntu 24.04 x86_64 (`synthetic`) | `49.11` / `49.67` | `48.81` / `49.59` | `44.5` (`+71.4` child HWM) | `10.04` / `10.61` / `0.066` | `10.73` |
| **`QuickJS-NG Reactor`** | **macOS arm64 (`synthetic`)** | **`94.90` / `96.95`** | **`9.97` / `10.12`** | **`178.2` (`223.3` HWM)** | — | — |
| **`QuickJS-NG Reactor`** | **macOS arm64 (`full-1060`)** | **`100.58` / `102.54`** | **`9.82` / `10.02`** | **`184.0` (`229.1` HWM)** | **`1.42` / `1.71` / `0.031`** | **`1.47`** |
| **`QuickJS-NG Reactor`** | **Ubuntu 24.04 x86_64 (`synthetic`)** | **`758.09` / `762.32`** | **`42.15` / `43.02`** | **`125.9` (`181.3` HWM)** | **`8.79` / `10.03` / `0.137`** | **`8.75`** |
| `QuickJS-NG Command` | macOS arm64 (`synthetic`) | `105.04` / `113.32` | `10.90` / `11.52` | `176.4` (`221.8` HWM) | — | — |
| `QuickJS-NG Command` | macOS arm64 (`full-1060`) | `114.23` / `172.37` | `14.94` / `29.96` | `190.2` (`236.4` HWM) | `5.95` / `7.41` / `0.086` | `3.48` |
| `QuickJS-NG Command` | Ubuntu 24.04 x86_64 (`synthetic`) | `725.93` / `742.08` | `44.77` / `45.55` | `129.1` (`184.4` HWM) | `10.76` / `12.03` / `0.144` | `11.01` |

## Isolation, trap recovery, and cross-architecture determinism

Every probe matched between macOS arm64 and Ubuntu 24.04 x86_64 (hardened post-review probes using real outside host files, real `sys.executable`, and explicit `CWD_LISTED` reporting verified `12/12` locally on macOS arm64):

| Check | `CPython WASI` | `pydantic-monty` | `QuickJS-NG Reactor` | `QuickJS-NG Command` |
| --- | --- | --- | --- | --- |
| Outside bundle import denied (real host file outside `/bundle`) | Pass (`guest`) | Pass (`guest`, no `sys.path`) | Pass (`guest`, incl. outside ESM) | Pass (`guest`, incl. outside ESM) |
| Host file read (`/etc/passwd`) denied | Pass (`guest`) | Pass (`guest`) | Pass (`guest`) | Pass (`guest`) |
| `cwd` listing (`os.listdir(".")` / `os.readdir('.')`) | Pass (`Errno 44` denied) | **Lists read-only `/bundle`** (host paths denied) | Pass (denied) | Pass (denied) |
| Read-only `/bundle` write denied | Pass (`guest`) | Pass (`guest`) | Pass (`guest`) | Pass (`guest`) |
| Network socket & empty env enforced | Pass | Pass | Pass | Pass |
| `subprocess` import / execution (`sys.executable`) denied | **Import allowed (stdlib)** / Exec Pass (`Errno 58`) | Pass / Pass | Pass / Pass | Pass / Pass |
| Memory-cap trap & clean recovery | Pass (fresh instance) | Pass (fresh checkout; retained session mutated before reset) | Pass (auto store discard on trap; retained probe mutated before reset) | Pass (fresh instance) |
| CPU / fuel trap & clean recovery | Pass (fresh instance) | Pass (fresh checkout; retained session mutated before reset) | Pass (auto store discard on trap; retained probe mutated before reset) | Pass (fresh instance) |
| Determinism (`5×` replay + cross-runtime + arm64 vs. x86_64 on `12` synthetic fixtures) | `12/12` byte-identical | `12/12` byte-identical | `12/12` byte-identical | `12/12` byte-identical |

**Failure modes and platform caveats observed:**
1. **Poisoned-session risk on trap (`pydantic-monty` and `QuickJS-NG Reactor`):** The retained-session probe proved that guest state mutations survive both memory and CPU traps if a session/reactor is intentionally reused without reset. After primary review, `WasiDriver._execute` discards and closes the Wasm store automatically on any trap in default mode (`retain_on_trap=False`), and production runners must preserve that fail-closed invariant.
2. **Monty `cwd` mount & suspension accumulation:** `pydantic-monty 1.7.0` exposes its read-only mounted `/bundle` directory to `os.listdir(".")` (denying host files outside the mount) and accumulates its suspension count across a single REPL checkout, forcing a fresh checkout per step while keeping the native worker pool warm.
3. **Fuel-only Wasm compute cap & stock WASI determinism boundary:** The Wasm drivers enforce deterministic **fuel** limits and do not enforce `declared_budgets.wall_ms` via a wall-clock timer (host `pixel-abi/1` callbacks are bounded by call/work caps rather than fuel). Both stock Wasm binaries expose only `wasi_snapshot_preview1`; `tools/program_spike/runtimes/wasi.py` uses a synchronous bounded framed exchange via WASI `fd_write` without recompiling upstream binaries (`0.031 ms` macOS / `0.137 ms` Ubuntu incremental overhead on QuickJS Reactor). Stock WASI clock/entropy imports remain outside the determinism guarantee and would need deterministic stubs before production qualification.
4. **Determinism verification scope & PNG re-encoding blob-hash lesson:** `benchmark.py`'s `cross_runtime` field checks the three primary `RUNTIME_IDS` (`cpython_wasi`, `pydantic_monty`, `quickjs_wasm`) within one platform; equality of `QuickJS Command` and cross-architecture (`arm64` vs. `x86_64`) canonical JSON outputs across all `12` synthetic fixtures was verified directly across the saved macOS and Ubuntu JSON reports. Dynamically re-encoding synthetic template PNGs via `Pillow` yielded different `synthetic_bundle_sha256` digests (`be9926e1…` vs. `419d4a09…` for Python; `02d4bedd…` vs. `fd339d2b…` for JS), plausibly due to platform `zlib`/`libz` encoder differences for identical RGBA pixels (inference, not separately isolated). Any future `curator-knowledge/6` bundle must store and hash static template PNGs as verbatim Git blobs, never re-encoded by the verifier.

## Sealed `#1060` Lineage 2 evaluation and baseline comparison

Local macOS arm64 replay verified all `995` PNG digests (`176` `A01`, `427` `A02`, `392` `A03`) against `session.sqlite3` (`mode=ro&immutable=1`) and scored all `992` recorded `computer_input` decisions (`171` `A01`, `428` `A02`, `393` `A03`). Static template pixel bytes were extracted strictly from `5` disclosed `A01`/`A02` reference frames (`(1, 2974)`, `(1, 3086)`, `(2, 3221)`, `(2, 5847)`, `(2, 8486)`), while search windows, target labels, and synthetic shifts were authored with the full `#1060` trace in view—so "held-out" applies strictly to template pixel bytes, not search geometry. All three runtimes (`CPython WASI`, `pydantic-monty`, `QuickJS-NG WASI`) produced the exact same canonical transcript digest (`bbf2f1736221f4ca841273bc586a3d810eaeaed54466c37c9f0c0f72cca0ec5f`) across all `992` macOS decisions.

### Targeted fixtures (`5` disclosed / `11` held-out; uniform reason-code + action scoring)

| Policy | Disclosed agreement | Held-out agreement | Notes |
| --- | ---: | ---: | --- |
| `always_yield` | `0 / 5` (`unrecognized_screen` only) | `2 / 11` | Matches `after-wait-inventory` and `memorial` only. |
| `fixed_rule_table` | `2 / 5` | `3 / 11` | Matches the `2` disclosed action references plus held-out `travel-confirm-repeat`, `after-wait-inventory`, and `memorial`. Carries no yield rules (so yield screens return `unrecognized_screen` rather than `precondition_failed`), and misses shifted `ready-water` (`A03 1369`, shifted `+16 px` vertically). |
| **`multi-file policy`** (`helpers/screen` + `pixel-abi/1`) | **`5 / 5`** | **`10 / 11`** | Matches `travel-confirm-repeat` and `ready-water` (`A03 1369`) actions, plus `8/9` held-out yields with exact `precondition_failed`/`unrecognized_screen` reason codes (reusing `helpers/screen` on the second visual binding wait menu `A02 8169` and `A03 20363`); fell back to `unrecognized_screen` instead of `precondition_failed` on `wait-for-purification` (`A03 1200`). |

### Full sealed `#1060` trace (`992` decisions; `987` held-out excluding disclosed frames; macOS arm64)

Full-trace counts score every recorded decision independently from its pre-action frame and continue past the first consequential batch divergence (`A02` capture `8486`, decision `344`) to measure full-campaign coverage (under `#996`'s gate contract, trajectory comparison stops at the first consequential divergence). In `eval_1060.py`, `consequential_batch_divergences` counts any proposed action batch that differs from the actor's exact recorded batch, including labeled target `A03 1369` (`ready-water`, also credited in `useful_action_proxy`); unadjudicated divergent actions are reported separately.

| Policy | Useful-action proxy (full / held-out) | Coverage (full / held-out) | Exact recorded batches (full / held-out) | Total batch divergences (full / held-out) | Unadjudicated divergent actions (full / held-out) | Known false actions | Targeted correct yields (full / held-out) | Targeted missed actions (full / held-out) | No-slot-call rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `always_yield` | `0 / 0` | `0.00%` / `0.00%` | `0 / 0` | `0 / 0` | `0 / 0` | `0` | `12 / 9` | `4 / 2` | `100%` |
| `fixed_rule_table` | `13 / 11` | `1.31%` / `1.11%` | `12 / 11` | `6 / 5` | `5 / 5` | `0` | `12 / 9` | `1 / 1` | `100%` |
| **`multi-file policy`** | **`14 / 12`** | **`1.41%` / `1.22%`** | **`12 / 11`** | **`8 / 7`** | **`6 / 6`** | **`0`** | **`12 / 9`** | **`0 / 0`** | **`100%`** |

Unlabeled yields accounted for `960 / 992` (`96.8%`) decisions for the multi-file policy (`961 / 992` for `fixed_rule_table`, `976 / 992` for `always_yield`); total yields for the multi-file policy were `972 / 992` (`98.0%`, exact `97.98%`).

## Kill-switch verdict and recommendation

- **Cutover verdict: NO-GO on `campaign-run/15` (`#465 + #468 + #469`) now.** The `#1083` stop condition requires halting before any `campaign-run/15` cutover if no narrow routine beats `always_yield` and `fixed_rule_table` on meaningful coverage without routine slot calls. Even with trace-informed search windows, on `#1060`'s real `992`-decision campaign the multi-file policy gained only **`+1` useful-action decision (`+0.10` pp: `1.41%` vs. `1.31%`)** over a trivial fixed-coordinate hash table while adding `+1` unadjudicated divergent action (`6` vs. `5`) and leaving **`98.0%` (`972 / 992`)** of decisions as yields. This does not justify the 5-schema `S-MIGRATION` cutover, `/14` archive-index migration, or paid async Developer orchestration today.
- **Recommended next step:** Close `#1083`, keep `#465`–`#470` in `Backlog` on `campaign-run/14`, and proceed with the approved `#1084` (`S2` fresh-world live validation) campaign. If future multi-day play exhibits high-frequency visual routine stretches (or if a later decision explicitly scopes `#466` model-slot policies rather than zero-slot pixel routines), resume `#465` with **`QuickJS-NG WASI Reactor` (`wasmtime-py`)** as the vetted runtime candidate, preserving automatic store discard on trap, adding a wall-clock timeout guard alongside fuel, and hashing static templates as verbatim raw blobs.
