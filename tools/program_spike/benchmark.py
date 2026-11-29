"""Run the offline comparison with a separate measurement process per runtime."""
import argparse
import json
import math
import os
import platform
import resource
import statistics
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from .abi import PixelABI, decode_png
from .baselines import always_yield, fixed_rule_table
from .eval_1060 import DISCLOSED, read_trace, score_trace
from .fixtures import TEMPLATES, agrees, crop_templates, execute_case, policy_bundle, replay, synthetic
from .envelope import CAPABILITY_VERSION, canonical, require
from .probes import OK, isolation, probe_bundle, run_probe, static_import_denial
from .runtimes import RUNTIME_IDS, driver_for


WARM = 20
COLD = 3
COMMAND_VARIANT = "quickjs_wasm_command"
VARIANTS = (*RUNTIME_IDS, COMMAND_VARIANT)
MIB = 1024**2


def interval(operation):
    start = perf_counter_ns()
    result = operation()
    return (perf_counter_ns() - start) / 1_000_000, result


def summary(values):
    ordered = sorted(values)
    return {"n": len(values), "min": ordered[0], "median": statistics.median(ordered),
            "p95": ordered[math.ceil(len(ordered) * 0.95) - 1], "max": ordered[-1]}


def measure(operation, samples=WARM):
    return summary([interval(operation)[0] for _ in range(samples)])


def rss_mib(kind):
    unit = 1 if platform.system() == "Darwin" else 1024
    return resource.getrusage(kind).ru_maxrss * unit / MIB


def sample_monty_worker(driver):
    pid = driver.worker_pid
    status = Path(f"/proc/{pid}/status")
    if status.is_file():
        for line in status.read_text().splitlines():
            if line.startswith("VmHWM:"):
                return {"pid": pid, "mib": int(line.split()[1]) / 1024, "source": "/proc VmHWM"}
    sample = subprocess.check_output(["ps", "-o", "rss=", "-p", str(pid)], text=True)
    return {"pid": pid, "mib": int(sample.strip()) / 1024, "source": "ps RSS sampled while warm"}


def host_costs(reference, png):
    decode = measure(lambda: decode_png(png))
    frame = decode_png(png)
    templates = {name: decode_png(raw) for name, raw in crop_templates(reference).items()}
    abi = PixelABI(frame, frame, templates)
    box = (0, 0, 256, 256)
    return {
        "png_decode": decode,
        "pixels_65536_rgba_copy": measure(lambda: abi.pixels(*box)),
        "region_hash_65536_view": measure(lambda: abi.region_hash(*box)),
        "region_diff_65536_view": measure(lambda: abi.region_diff(*box)),
        "match_sliding_route_view": measure(lambda: abi.match(*TEMPLATES["route"].search, "route")),
        "match_search_box": TEMPLATES["route"].search,
    }


def latency(driver, case):
    def cold():
        driver.cold_start()
        return execute_case(driver, case)

    cold_samples = []
    for _ in range(COLD):
        elapsed, output = interval(cold)
        require(agrees(case, output), "Cold step disagrees with the synthetic oracle")
        cold_samples.append(elapsed)
    return {"cold_compile_and_first_step": summary(cold_samples),
            "warm_decode_execute_validate": measure(lambda: execute_case(driver, case))}


def callback_costs(driver, png):
    for calls in (1, 10):
        require(run_probe(driver, png, "callback", calls) == OK, "Callback probe disagrees")
    samples = {calls: [] for calls in (1, 10)}
    service = {calls: [] for calls in (1, 10)}
    deltas = []
    for index in range(WARM):
        timings = {}
        for calls in ((1, 10) if index % 2 == 0 else (10, 1)):
            timings[calls], result = interval(lambda: run_probe(driver, png, "callback", calls))
            require(result == OK and driver.last_calls == calls, "Callback probe call count differs")
            samples[calls].append(timings[calls])
            service[calls].append(driver.last_bridge_service_ns / 1_000_000)
        deltas.append((timings[10] - timings[1]) / 9)
    require(run_probe(driver, png, "pixel_payload") == OK, "Full bounded pixel payload differs")
    return {"step_1_call": summary(samples[1]), "step_10_calls": summary(samples[10]),
            "paired_incremental_per_call": summary(deltas), "host_service_1_call": summary(service[1]),
            "host_service_10_calls": summary(service[10]),
            "full_bounded_pixel_payload_step": measure(lambda: run_probe(driver, png, "pixel_payload"))}


def targeted_baselines(reference, cases):
    result = {}
    for name, baseline in (("always_yield", always_yield), ("fixed_rule_table", fixed_rule_table(reference))):
        result[name] = {}
        for case in cases:
            output = baseline(decode_png(case.png))
            result[name][case.label] = {"oracle_agreement": agrees(case, output), "output": output}
    return result


def worker(name, root, evidence, mode):
    reference, cases = synthetic()
    command = name == COMMAND_VARIANT
    runtime = "quickjs_wasm" if command else name
    language = "js" if runtime == "quickjs_wasm" else "py"
    worker_samples = []
    report = {"execution_model": {
        "cpython_wasi": "compiled module reused; fresh WASI command and Python interpreter every step",
        "pydantic_monty": "native worker pool reused; fresh bounded REPL checkout and module imports each step",
        "quickjs_wasm": "compiled module, WASI reactor, JS runtime and context reused; discard store after trap",
        COMMAND_VARIANT: "compiled module reused; fresh WASI command and JS runtime every step",
    }[name]}
    with TemporaryDirectory(prefix="measure-", dir=root) as directory:
        work = Path(directory)
        bundle = policy_bundle(work / "synthetic", language, reference)
        probe = probe_bundle(work / "probes", language)
        baseline_rss = rss_mib(resource.RUSAGE_SELF)
        with driver_for(runtime, root, bundle, command=command) as driver:
            report["runtime_build"] = driver.runtime_build
            report["synthetic_bundle_sha256"] = driver.manifest["artifact_sha256"]
            report["latency_ms"] = latency(driver, cases[3])
            report["synthetic"] = replay(driver, cases)
            if runtime == "pydantic_monty":
                worker_samples.append(sample_monty_worker(driver))
        with driver_for(runtime, root, probe, command=command) as driver:
            driver.cold_start()
            report["isolation"] = isolation(driver, cases[0].png)
            report["callback_ms"] = callback_costs(driver, cases[0].png)
            if runtime == "pydantic_monty":
                worker_samples.append(sample_monty_worker(driver))
        if runtime == "quickjs_wasm":
            report["isolation"]["outside_esm_import"] = static_import_denial(
                runtime, root, work / "outside-import", cases[0].png, command=command)

        if mode == "full-1060" and not command:
            trace = read_trace(evidence)
            local_refs, local_cases = trace.suites()
            bundle = policy_bundle(work / "sealed-policy", language, local_refs)
            with driver_for(runtime, root, bundle) as driver:
                driver.cold_start()
                report["full_1060"] = {
                    "bundle_sha256": driver.manifest["artifact_sha256"],
                    "disclosed": replay(driver, (case for key, case in local_cases.items() if key in DISCLOSED)),
                    "held_out": replay(driver, (case for key, case in local_cases.items() if key not in DISCLOSED)),
                    "trace": score_trace(trace, local_cases, driver=driver),
                }
                if runtime == "pydantic_monty":
                    worker_samples.append(sample_monty_worker(driver))
        peak = rss_mib(resource.RUSAGE_SELF)
        report["rss_mib"] = {"measurement_worker_high_water": peak,
                             "pre_runtime_high_water": baseline_rss,
                             "measurement_worker_peak_delta": max(0, peak - baseline_rss)}
        if worker_samples:
            report["rss_mib"]["monty_native_worker_samples"] = worker_samples
            report["rss_mib"]["reaped_child_max_rss"] = rss_mib(resource.RUSAGE_CHILDREN)
    return report


def cross_runtime(reports, suite):
    outputs = {
        name: {label: canonical(result["output"]) for label, result in suite(reports[name]).items()}
        for name in RUNTIME_IDS
    }
    baseline = outputs[RUNTIME_IDS[0]]
    return {"canonical_output_agreement": all(output == baseline for output in outputs.values()),
            "fixtures": len(baseline),
            "mismatches": {name: [key for key in baseline if output.get(key) != baseline[key]]
                           for name, output in outputs.items()}}


def aggregate(root, evidence, mode):
    reference, cases = synthetic()
    reports = {}
    for variant in VARIANTS:
        child = subprocess.run([
            sys.executable, "-m", "tools.program_spike.benchmark", "--worker", variant,
            "--root", str(root), "--evidence", str(evidence), "--mode", mode,
        ], env={"PATH": os.defpath, "TMPDIR": str(root), "LANG": "C.UTF-8"},
            capture_output=True, text=True, timeout=420, check=False)
        if child.returncode:
            raise RuntimeError(f"{variant} measurement worker exited {child.returncode}\n{child.stderr}")
        reports[variant] = json.loads(child.stdout)
    report = {
        "schema": "program-spike-report/1", "mode": mode, "system": platform.system(),
        "arch": platform.machine(), "host_capability_version": CAPABILITY_VERSION,
        "latency_notes": {
            "percentile": "nearest-rank p95; milliseconds",
            "cold": "runtime build setup or compilation, then the first PNG-to-validated-output step",
            "warm": "PNG decode, runtime step, host calls and output validation",
            "callback": "paired 10-call minus 1-call step time divided by 9; includes guest and bridge costs",
            "host_views": "hash and matching inputs are views; diff and match allocate comparison arrays",
        },
        "host_abi_ms": host_costs(reference, cases[3].png),
        "synthetic_baselines": targeted_baselines(reference, cases),
        "synthetic_cross_runtime": cross_runtime(reports, lambda row: row["synthetic"]),
        "runtimes": reports,
    }
    if mode == "full-1060":
        trace = read_trace(evidence)
        local_refs, local_cases = trace.suites()
        held_out = [case for key, case in local_cases.items() if key not in DISCLOSED]
        report["full_1060"] = {
            "frame_count": len(trace.frames), "computer_input_count": len(trace.decisions),
            "disclosure_set": sorted(DISCLOSED), "held_out_fixture_count": len(held_out),
            "held_out_cross_runtime": cross_runtime(reports, lambda row: row["full_1060"]["held_out"]),
            "disclosed_cross_runtime": cross_runtime(reports, lambda row: row["full_1060"]["disclosed"]),
            "trace_canonical_agreement": len({
                reports[name]["full_1060"]["trace"]["canonical_transcript_sha256"] for name in RUNTIME_IDS
            }) == 1,
            "held_out_targeted_baselines": targeted_baselines(local_refs, held_out),
            "trace_baselines": {
                "always_yield": score_trace(trace, local_cases, baseline=always_yield),
                "fixed_rule_table": score_trace(trace, local_cases, baseline=fixed_rule_table(local_refs)),
            },
            "oracle_limits": (
                "Individual recorded decisions are evaluated from their original pre-action frames. "
                "Useful-action proxy credits exact action batches or an explicitly labeled targeted action. "
                "Yield correctness is counted only on labeled targets. Recorded action agreement "
                "and passive visual replay do not establish effects, utility, or safety."
            ),
        }
    return report


def default_root():
    executable = Path(sys.executable).absolute()
    if executable.parent.parent.name == "venv":
        return executable.parent.parent.parent
    return Path(".runtime/spike-1083")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=default_root())
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--mode", choices=("synthetic", "full-1060"), required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--worker", choices=VARIANTS, help=argparse.SUPPRESS)
    args = parser.parse_args()
    root = args.root.resolve()
    evidence = (args.evidence or root.parent / "evidence").resolve()
    if args.worker:
        print(canonical(worker(args.worker, root, evidence, args.mode)))
    else:
        if not args.out or not args.out.resolve().is_relative_to(root):
            parser.error("--out must be inside the isolated spike root")
        report = aggregate(root, evidence, args.mode)
        args.out.write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
