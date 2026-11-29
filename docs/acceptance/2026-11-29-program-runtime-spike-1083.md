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
  - **Kill-switch triggered on `#1060` coverage:** Across all `992` sealed `#1060` Lineage 2 `computer_input` decisions (`995` SHA-256-verified `960×640` RGBA PNGs across `A01`–`A03`), the multi-file policy with vendored `helpers/screen` and sliding manifest-pinned templates achieved **`14 / 992` (`1.41%`)** full useful-action proxy (`12 / 987` = **`1.22%`** excluding the `5` disclosed reference frames), beating the static exact-hash `fixed_rule_table` (`13 / 992` = `1.31%` full; `11 / 987` = `1.11%` held-out) by only **`+1` decision (`+0.10` percentage points)** while adding `+2` extra divergent action batches (`8` vs. `6` full; `7` vs. `5` held-out). `98.6%` of decisions (`972 / 992`, `100%` no-slot-call rate) remained yields. While the multi-file policy sharply improved targeted held-out fixture classification (`10/11` exact action/yield-reason agreement vs. `3/11` for `fixed_rule_table` and `2/11` for `always_yield`, proving helper reuse across a second visual binding), almost all of that gain was classifying yield screens as `precondition_failed` rather than `unrecognized_screen` rather than automating recurring multi-step play.
  - **Runtime winner (`QuickJS-NG WASI Reactor`):** Passed every isolation, memory/fuel trap, and recovery check on both macOS arm64 and native Ubuntu 24.04 x86_64 with the lowest warm step latency on both platforms (**`9.82 ms` median / `10.02 ms` p95** on macOS arm64; **`42.15 ms` median / `43.02 ms` p95** on Ubuntu 24.04 x86_64, of which `~30.8 ms` on Ubuntu is host PNG decode + sliding NumPy `match`), moderate RSS (`184.0 MiB` macOS / `125.9 MiB` Ubuntu delta), `1.56 MB` Wasm artifact, and `100%` byte-identical canonical outputs across all `12` synthetic fixtures on both architectures and all `992` `#1060` decisions.
  - **Runner-up (`pydantic-monty 1.7.0`) and disqualified (`CPython WASI`):** `pydantic-monty` had the fastest cold start (`12.72 ms` macOS / `49.11 ms` Ubuntu) and lowest parent RSS (`61.5 MiB` macOS / `44.5 MiB` Ubuntu + separate native worker RSS up to `71.4 MiB` reaped on Ubuntu), but hit per-checkout suspension accumulation (requiring a fresh REPL checkout every step) and retained guest mutations after traps until reset. Stock `CPython WASI` (`python-3.12.0.wasm`, `26.3 MB`) booted a fresh interpreter every step (`100.18 ms` macOS / `195.35 ms` Ubuntu warm; **`3,922.70 ms`** Ubuntu cold; **`631.2 MiB`** macOS / `439.3 MiB` Ubuntu RSS delta) and allowed `import subprocess` from its bundled stdlib (blocked at execution by WASI).
- **What is not known.** Passive replay evaluates each recorded decision from its original pre-action frame and cannot establish counterfactual safety or live gameplay utility if divergent proposals were executed. Whether future unseen multi-day campaigns (`#1084` `S2` or later worlds) exhibit substantially higher routine recurrence—or whether model-slot delegation (`#466`) rather than zero-slot pixel policies is required—remains unmeasured.
- **Owner decision needed.** Recommended action under the `#1083` stop condition: **hold `campaign-run/15` (`#465 + #468 + #469`) in `Backlog`**, keep `main` on `campaign-run/14` through `#1084` (`S2` live validation), and revisit `#465` (with `QuickJS-NG WASI Reactor` as the vetted runtime baseline) only if later live play demonstrates substantial recurring stretches or explicitly scopes `#466` model-slot policies.

[Issue #1083](https://github.com/CVX-Hull/enactive/issues/1083) · [Issue #465](https://github.com/CVX-Hull/enactive/issues/465) · [29 November 2026 `#465` decision](../decisions/owner-decisions.md#program-runtime-spike-libraries-and-developer-split-465) · [Bounded program interface](../design/bounded-program-interface.md) · [Prospective curator gate](../design/prospective-curator-gate.md) · [Spike README](../../tools/program_spike/README.md)

## Exact commands and measured environments

- **macOS arm64 (Darwin, Python `3.14.10`, local sealed `#1060` + synthetic):**

```sh
spike_root=.runtime/spike-1083
python3.14 tools/program_spike/setup_env.py --root "$spike_root"
.venv/bin/python -m pytest -q tests/test_program_spike.py
"$spike_root/venv/bin/python" -m pytest -q tests/test_program_spike.py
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

The temporary PR workflow used to capture run `46318109710` was removed before merge once the Ubuntu 24.04 x86_64 measurement completed (`R-CONTROL-BLOAT`).

## Pinned runtime builds (`pixel-abi/1`)

| Candidate | Pinned `runtime_build` | Execution model |
| --- | --- | --- |
| `CPython WASI` | `wasmtime-py/51.0.0:python-3.12.0.wasm@e5dc5a398b07b54ea8fdb503bf68fb583d533f10ec3f930963e02b9505f7a763` | Compiled Wasm module reused; fresh WASI command + CPython interpreter per step (`64 MiB` linear memory, `1e9` fuel). |
| `pydantic-monty` | `pydantic-monty/1.7.0:local-pure-monty` | Native worker pool reused; fresh bounded REPL checkout + read-only mounted bundle per step (`8 MiB` guest heap, `250 ms` feed / `500 ms` turn, `120` recursion, `128` suspensions). |
| `QuickJS-NG WASI Reactor` | `wasmtime-py/51.0.0:qjs-wasi-reactor.wasm@8afa5d73287af5573613e15d5e633e91d8e096b40676f424f104087bc1416678` | Compiled module, WASI reactor, JS runtime, context, and ESM imports kept warm; Wasm store discarded after any trap (`64 MiB` linear memory, `8e7` fuel/step). |
| `QuickJS-NG WASI Command` | `wasmtime-py/51.0.0:qjs-wasi.wasm@2c218412cb8b17e46ee91bea7556ec38f5b9b6bd6312fddd3ceeed14aa71eaaa` | Compiled Wasm module reused; fresh WASI command + JS runtime per step (`64 MiB` linear memory, `8e7` fuel/step). |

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

Latencies cover `n = 3` cold starts (engine/module setup + first PNG-to-validated-output step) and `n = 20` warm steps (PNG decode + guest execution + host ABI calls + output validation). RSS delta is measured in a separate isolated child process per runtime so runtimes do not contaminate each other's high-water mark. Paired callback overhead is `(step_10_calls - step_1_call) / 9`.

| Runtime | Platform | Cold median / p95 (ms) | Warm median / p95 (ms) | Peak RSS delta (MiB) | Callback 1 / 10 / +1 inc (ms) | 65,536-px copy step (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `CPython WASI` | macOS arm64 | `481.63` / `483.96` | `100.18` / `101.46` | `631.2` (`676.2` HWM) | `89.91` / `90.30` / `0.061` | `90.46` |
| `CPython WASI` | Ubuntu 24.04 x86_64 | `3922.70` / `3979.00` | `195.35` / `200.00` | `439.3` (`494.5` HWM) | `158.53` / `160.84` / `0.170` | `159.58` |
| `pydantic-monty` | macOS arm64 | `12.72` / `12.73` | `11.12` / `11.81` | `61.5` (`+10.0` child) | `1.97` / `2.13` / `0.019` | `2.04` |
| `pydantic-monty` | Ubuntu 24.04 x86_64 | `49.11` / `49.67` | `48.81` / `49.59` | `44.5` (`+71.4` child HWM) | `10.04` / `10.61` / `0.066` | `10.73` |
| **`QuickJS-NG Reactor`** | **macOS arm64** | **`100.58` / `102.54`** | **`9.82` / `10.02`** | **`184.0` (`229.1` HWM)** | **`1.42` / `1.71` / `0.031`** | **`1.47`** |
| **`QuickJS-NG Reactor`** | **Ubuntu 24.04 x86_64** | **`758.09` / `762.32`** | **`42.15` / `43.02`** | **`125.9` (`181.3` HWM)** | **`8.79` / `10.03` / `0.137`** | **`8.75`** |
| `QuickJS-NG Command` | macOS arm64 | `114.23` / `172.37` | `14.94` / `29.96` | `190.2` (`236.4` HWM) | `5.95` / `7.41` / `0.086` | `3.48` |
| `QuickJS-NG Command` | Ubuntu 24.04 x86_64 | `725.93` / `742.08` | `44.77` / `45.55` | `129.1` (`184.4` HWM) | `10.76` / `12.03` / `0.144` | `11.01` |

## Isolation, trap recovery, and cross-architecture determinism

Every probe had `100%` pass/fail parity between macOS arm64 and Ubuntu 24.04 x86_64:

| Check | `CPython WASI` | `pydantic-monty` | `QuickJS-NG Reactor` | `QuickJS-NG Command` |
| --- | --- | --- | --- | --- |
| Outside bundle import denied | Pass (`guest`) | Pass (`guest`) | Pass (`guest`, incl. outside ESM) | Pass (`guest`, incl. outside ESM) |
| Host file read (`/etc/passwd`) & `cwd` listing denied | Pass (`guest`) | Pass (`guest`) | Pass (`guest`) | Pass (`guest`) |
| Read-only `/bundle` write denied | Pass (`guest`) | Pass (`guest`) | Pass (`guest`) | Pass (`guest`) |
| Network socket & empty env enforced | Pass | Pass | Pass | Pass |
| `subprocess` import / execution denied | **Import allowed (stdlib)** / Exec Pass (`guest`) | Pass / Pass | Pass / Pass | Pass / Pass |
| Memory-cap trap & clean recovery | Pass (fresh instance) | Pass (fresh checkout; retained session mutated before reset) | Pass (store discarded; retained reactor mutated before reset) | Pass (fresh instance) |
| CPU / fuel trap & clean recovery | Pass (fresh instance) | Pass (fresh checkout; retained session mutated before reset) | Pass (store discarded; retained reactor mutated before reset) | Pass (fresh instance) |
| Determinism (`5×` replay + cross-runtime + arm64 vs. x86_64 on `12` synthetic fixtures) | `12/12` byte-identical | `12/12` byte-identical | `12/12` byte-identical | `12/12` byte-identical |

**Failure modes and platform caveats observed:**
1. **Poisoned-session risk on trap (`pydantic-monty` and `QuickJS-NG Reactor`):** The retained-session probe proved that guest state mutations survive both memory and CPU traps if a session/reactor is reused without reset. Production runners must unconditionally discard and recreate the Wasm store (or Monty checkout) on any trap or error.
2. **Monty suspension accumulation:** `pydantic-monty 1.7.0` accumulates its suspension count across a single REPL checkout, forcing a fresh checkout per step while keeping the native worker pool warm.
3. **Stock WASI bridge & determinism boundary:** Both stock Wasm binaries expose only `wasi_snapshot_preview1`; `tools/program_spike/runtimes/wasi.py` implemented a synchronous bounded framed exchange via WASI `fd_write` without recompiling upstream binaries (`0.031 ms` macOS / `0.137 ms` Ubuntu incremental overhead on QuickJS Reactor). Stock WASI clock/entropy imports are outside the determinism guarantee and would need deterministic stubs before production qualification.
4. **Cross-platform PNG re-encoding divergence (blob-hashing lesson):** All `12` synthetic fixtures produced `100%` byte-identical canonical JSON outputs on macOS arm64 and Ubuntu 24.04 x86_64, but dynamically re-encoding synthetic template PNGs via `Pillow` yielded different `synthetic_bundle_sha256` digests (`be9926e1…` vs. `419d4a09…` for Python; `02d4bedd…` vs. `fd339d2b…` for JS) because macOS and Ubuntu `libz` emit different compressed `IDAT` bytes for identical RGBA pixels. Any future `curator-knowledge/6` bundle must store and hash static template PNGs as verbatim Git blobs, never re-encoded by the verifier.

## Sealed `#1060` Lineage 2 evaluation and baseline comparison

Local macOS arm64 replay verified all `995` PNG digests (`176` `A01`, `427` `A02`, `392` `A03`) against `session.sqlite3` (`mode=ro&immutable=1`) and scored all `992` recorded `computer_input` decisions (`171` `A01`, `428` `A02`, `393` `A03`). Static templates were extracted strictly from `5` disclosed `A01`/`A02` reference frames (`(1, 2974)`, `(1, 3086)`, `(2, 3221)`, `(2, 5847)`, `(2, 8486)`) and evaluated on `11` held-out targeted fixtures (water treatment, overmap travel, monitored waits, ambiguous-screen yields, and the second visual binding wait-duration menu) plus the full `992`-decision trace (`987` excluding disclosed frames). All three runtimes (`CPython WASI`, `pydantic-monty`, `QuickJS-NG WASI`) produced the exact same canonical transcript digest (`bbf2f1736221f4ca841273bc586a3d810eaeaed54466c37c9f0c0f72cca0ec5f`) across all `992` decisions.

### Targeted fixtures (`5` disclosed / `11` held-out)

| Policy | Disclosed agreement | Held-out agreement | Notes |
| --- | ---: | ---: | --- |
| `always_yield` | `0 / 5` (`unrecognized_screen` only) | `2 / 11` | Matches `after-wait-inventory` and `memorial` only. |
| `fixed_rule_table` | `5 / 5` | `3 / 11` | Matches `after-wait-inventory`, `memorial`, and `travel-confirm-repeat`; misses shifted prompts, wait-menu clock changes, and `ready-water`. |
| **`multi-file policy`** (`helpers/screen` + `pixel-abi/1`) | **`5 / 5`** | **`10 / 11`** | Matches `travel-confirm-repeat` and `ready-water` (`A03 1369`) actions, plus `8/9` held-out yields with exact `precondition_failed`/`unrecognized_screen` reason codes (reusing `helpers/screen` on the second visual binding wait menu `A02 8169` and `A03 20363`); fell back to `unrecognized_screen` instead of `precondition_failed` on `wait-for-purification` (`A03 1200`). |

### Full sealed `#1060` trace (`992` decisions; `987` held-out excluding disclosed frames)

| Policy | Useful-action proxy (full / held-out) | Coverage (full / held-out) | Exact recorded batches (full / held-out) | Divergent action batches (full / held-out) | Known false actions | Targeted correct yields (full / held-out) | Targeted missed actions (full / held-out) | No-slot-call rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `always_yield` | `0 / 0` | `0.00%` / `0.00%` | `0 / 0` | `0 / 0` | `0` | `12 / 9` | `4 / 2` | `100%` |
| `fixed_rule_table` | `13 / 11` | `1.31%` / `1.11%` | `12 / 11` | `6 / 5` | `0` | `12 / 9` | `1 / 1` | `100%` |
| **`multi-file policy`** | **`14 / 12`** | **`1.41%` / `1.22%`** | **`12 / 11`** | **`8 / 7`** | **`0`** | **`12 / 9`** | **`0 / 0`** | **`100%`** |

First consequential batch divergence occurred at `A02` capture `8486` (decision `344`) for both `fixed_rule_table` and `multi-file policy`. Unlabeled yields accounted for `960 / 992` (`96.8%`) decisions for the multi-file policy (`961 / 992` for `fixed_rule_table`, `976 / 992` for `always_yield`).

## Kill-switch verdict and recommendation

- **Cutover verdict: NO-GO on `campaign-run/15` (`#465 + #468 + #469`) now.** The `#1083` stop condition requires halting before any `campaign-run/15` cutover if no narrow routine beats `always_yield` and `fixed_rule_table` on meaningful coverage without routine slot calls. On `#1060`'s real `992`-decision campaign, the multi-file policy gained only **`+1` useful-action decision (`+0.10` pp: `1.41%` vs. `1.31%`)** over a trivial fixed-coordinate hash table while incurring `+2` extra divergent action batches and leaving `98.6%` of decisions as yields. This does not justify the 5-schema `S-MIGRATION` cutover, `/14` archive-index migration, or paid async Developer orchestration today.
- **Recommended next step:** Close `#1083`, keep `#465`–`#470` in `Backlog` on `campaign-run/14`, and proceed with the approved `#1084` (`S2` fresh-world live validation) campaign. If future multi-day play exhibits high-frequency visual routine stretches (or if a later decision explicitly scopes `#466` model-slot policies rather than zero-slot pixel routines), resume `#465` with **`QuickJS-NG WASI Reactor` (`wasmtime-py`)** as the vetted runtime candidate, enforcing unconditional store discard after any trap and raw-blob hashing of static templates.
