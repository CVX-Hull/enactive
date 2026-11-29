# Offline program runtime spike

This isolated #1083 comparison runs passive visual policies against portable fixtures and the three sealed #1060 admissions. It needs CPython 3.14 on macOS arm64 or Linux x86_64. Setup fetches hash-pinned wheels and Wasm artifacts. Tests and the benchmark run offline.

From the worktree:

```sh
spike_root=../../../.runtime/spike-1083
python3.14 tools/program_spike/setup_env.py --root "$spike_root"
../../../.venv/bin/python -m pytest -q tests/test_program_spike.py
"$spike_root/venv/bin/python" -m pytest -q tests/test_program_spike.py
../../../.venv/bin/python tools/check.py --fast
"$spike_root/venv/bin/python" -m tools.program_spike.benchmark \
  --mode synthetic --out "$spike_root/results-synthetic.json"
"$spike_root/venv/bin/python" -m tools.program_spike.benchmark \
  --mode full-1060 --out "$spike_root/results-macos-arm64.json"
```

Run from the main checkout with `spike_root=.runtime/spike-1083` and the project interpreter at `.venv/bin/python`. The full replay reads `<spike root>/../evidence` unless given `--evidence`. It opens both SQLite databases using `mode=ro&immutable=1` and checks each PNG against its sealed source digest. Keep evidence and full reports local. Native Ubuntu 24.04 x86_64 synthetic numbers were recorded in GitHub Actions run `46318109710` (commit `775176e6`) and summarized in `docs/acceptance/2026-11-29-program-runtime-spike-1083.md`.

## Runtime measurements

| Candidate | Warm step | Limits and bridge |
| --- | --- | --- |
| CPython WASI | Compiled Wasm module and engine. A fresh command instance runs each step. The VMware module contains its own standard library. | 64 MiB Wasm linear memory and a 1 billion fuel allowance including interpreter startup. |
| Monty 1.7 | Local worker pool with a fresh bounded REPL checkout each step. The mounted Python package and helper imports work directly through a read-only mount. | 8 MiB guest heap accounting, 250 ms feed and 500 ms turn budgets, recursion depth 120, GC interval 512, and 128 suspensions per checkout. Host calls pause and resume via the Python client and local worker protocol. |
| QuickJS-NG WASI | The reactor keeps the Wasm instance, JS runtime, context, and ESM imports warm; any trap automatically discards the Wasm store in default mode. A separate command measurement uses a fresh instance each step. | 64 MiB Wasm linear memory and 80 million fuel per step (no wall-clock timer). |

Both Wasm guests use a synchronous framed exchange through a guest buffer passed to WASI `fd_write`. The host validates the iovec and copies the bounded request and reply. Pixel payloads use raw RGBA bytes. The guest imports source under the read-only `/bundle` preopen, and WASI receives an empty environment. Socket and blocking poll imports are denied. The CPython standard library exposes imports such as `subprocess` while the WASI process boundary denies execution. The report records both observations.

The runner validates the closed input metadata beside its verified original PNG, exposes frame data through `pixel-abi/1`, and validates the output. A declared slot request becomes `slot_unavailable`. Proposed actions are marked high risk and are returned as data. Pixel matching scores exact RGBA equality over visible template pixels and picks the first row-major position on ties. The host bounds individual regions, template search work, and calls per step.

Monty's suspension limit accumulates per checkout. The recovery probe retains the session temporarily to check whether a trapped step left a mutation behind. Reactor recovery discards the Wasm store. The determinism check applies to these policies and fixtures. Stock WASI clock and entropy imports are outside the determinism guarantee. Resource bounds and isolation probes cover the reported capabilities and inputs.

The report measures three cold starts and at least 20 warm steps per runtime variant. It also reports host PNG decode and ABI costs, paired one-call versus ten-call timings, and memory from a separate measurement process per runtime. For Monty, the client high-water mark and the sampled native worker RSS are distinct values.

## Replay interpretation

The synthetic scenes use generated pixels at the original frame size and relevant coordinates. The Python and JavaScript policies use parallel vendored helpers and identical template bytes within each suite. The sealed run uses declared A01 and A02 disclosure frames to pin the templates. Held-out targeted cases and the full 992-decision trace report separate counts.

A wait menu or hazard interrupt yields. A confirmed travel prompt can propose the previously observed confirmation batch. The highlighted clean-water row supports selecting the recognized clean-water item. In A03 capture 1369 the water was already clean and visible in the consume menu. That frame supports distinguishing readiness from the purifying screen.

The fixed rule table uses only exact hashes at fixed coordinates from the disclosed references. In the full trace, the useful-action proxy credits exact recorded batches and independently specified actions on targeted fixtures. A differing non-yield action is a batch divergence. Only labeled fixture yields count as known correct, and unlabeled yields remain unadjudicated. Each replay uses its recorded pre-action frame, so these results measure proposal agreement and coverage on observed frames. They cannot establish what would have happened had the proposal been executed.
