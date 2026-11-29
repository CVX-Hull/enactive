"""Focused offline interface, runtime and replay regressions for #1083."""
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from tools.program_spike.bundle import step_input, write_bundle
from tools.program_spike.envelope import (
    artifact_digest, canonical, validate_input, validate_output, verify_bundle, yield_output,
)


def unit_bundle(tmp_path):
    root = write_bundle(tmp_path / "program", "main.py", {"main.py": b"pass\n"})
    manifest, _ = verify_bundle(root)
    return root, manifest


def test_closed_envelopes_and_slot_unavailable(tmp_path):
    _, manifest = unit_bundle(tmp_path)
    step = step_input(manifest, "capture")
    assert validate_input(step) is step
    result = {"schema": "player-computer-result/2", "status": "completed"}
    assert validate_input({**step, "step_index": 1, "last_result": result})["last_result"] == result
    with pytest.raises(ValueError):
        validate_input({**step, "step_index": 1, "last_result": {**result, "unexpected": True}})
    valid = yield_output("precondition_failed")
    assert validate_output(valid, step) is valid
    for mutation in (
        {**step, "schema": "player-program/2"}, {**step, "unexpected": True},
        {**step, "frame": {**step["frame"], "unexpected": True}}, {**step, "step_index": False},
    ):
        with pytest.raises(ValueError):
            validate_input(mutation)
    for mutation in (
        {**valid, "schema": "player-program/1"}, {**valid, "reason_code": "unknown"},
        {**valid, "unexpected": True}, {**valid, "emissions": {"intent": "line\nbreak"}},
        {k: v for k, v in valid.items() if k != "detail"},
    ):
        with pytest.raises(ValueError):
            validate_output(mutation, step)
    slot = {"schema": "program-step-output/1", "kind": "slot_request", "slot": "offline-model",
            "request": {"prompt": "Describe region"}, "emissions": {"intent": "Inspect"}, "state": None}
    assert validate_output(slot, step, ["offline-model"])["reason_code"] == "slot_unavailable"
    with pytest.raises(ValueError, match="Undeclared slot"):
        validate_output(slot, step)


def test_basic_actions_and_risk_length_are_closed(tmp_path):
    _, manifest = unit_bundle(tmp_path)
    step = step_input(manifest, "capture")
    click = {"type": "click", "x": 15, "y": 21, "button": "right"}
    output = {"schema": "program-step-output/1", "kind": "actions",
              "actions": [click], "source_id": "capture", "declared_risks": ["high"],
              "state": None, "emissions": {"intent": "Inspect the visible point", "cites": ["fact-id"]}}
    assert validate_output(output, step) is output
    for change in (
        {"declared_risks": []}, {"source_id": None}, {"source_id": "another-frame"},
        {"actions": []}, {"actions": [click] * 33}, {"actions": [{**click, "x": True}]},
        {"actions": [{**click, "geometry": {}}]}, {"actions": [{**click, "y": 640}]},
        {"emissions": {"cites": ["missing-intent"]}}, {"state": "x" * 5000},
    ):
        with pytest.raises(ValueError):
            validate_output({**output, **change}, step)


def test_bundle_identity_pins_bytes_files_and_capabilities(tmp_path):
    root, manifest = unit_bundle(tmp_path)
    artifact = manifest.pop("artifact_sha256")
    assert artifact == artifact_digest(manifest)
    # Non-ASCII manifest fields must hash with ensure_ascii=False UTF-8 per bounded-program-interface.md.
    unicode_manifest = {**manifest, "summary": "café"}
    assert '"café"' in canonical(unicode_manifest)
    assert artifact_digest(unicode_manifest) == hashlib.sha256(
        canonical(unicode_manifest).encode("utf-8")
    ).hexdigest()
    manifest["host_capabilities"]["functions"] = ["frame_info"]
    assert artifact != artifact_digest(manifest)
    manifest["schema"] = "player-program/1"
    manifest["artifact_sha256"] = artifact_digest(manifest)
    (root / "manifest.json").write_text(canonical(manifest))
    with pytest.raises(ValueError, match="Unsupported bundle"):
        verify_bundle(root)


def test_wasi_channel_rejects_bad_fd_write_bounds(live_root):
    import struct
    from tools.program_spike.runtimes.wasi import Channel

    class FakeMemory:
        def __init__(self, size=64):
            self.buf = bytearray(size)

        def data_len(self, _caller):
            return len(self.buf)

        def read(self, _caller, start, end):
            return bytes(self.buf[start:end])

        def write(self, _caller, data, offset):
            self.buf[offset:offset + len(data)] = data

    class FakeCaller:
        def __init__(self, mem):
            self.mem = mem

        def get(self, name):
            assert name == "memory"
            return self.mem

    # Bad fd -> EBADF (8)
    ch = Channel()
    ch.start({}, None, ())
    assert ch.write(FakeCaller(FakeMemory()), 3, 0, 1, 0) == 8
    # iovec pointer outside memory -> EIO (29) + sticky error
    mem = FakeMemory(32)
    ch = Channel()
    ch.start({}, None, ())
    assert ch.write(FakeCaller(mem), 1, 28, 1, 0) == 29
    assert ch.error is not None
    # RPC length exceeds buffer -> EIO (29)
    mem = FakeMemory(64)
    mem.buf[0:8] = struct.pack("<II", 16, 12)  # buffer at 16, size 12
    mem.buf[16:20] = struct.pack("<I", 20)  # declared length 20 > 12 - 4
    ch = Channel()
    ch.start({}, None, ())
    assert ch.write(FakeCaller(mem), 1, 0, 1, 56) == 29
    assert "length" in ch.error.lower()


def test_eval_1060_frame_pairing_and_scoring():
    from io import BytesIO
    from PIL import Image
    from tools.program_spike.baselines import always_yield
    from tools.program_spike.eval_1060 import Decision, Frame, Trace, score_trace
    from tools.program_spike.fixtures import Case

    buf = BytesIO()
    Image.new("RGBA", (8, 8), (0, 0, 0, 255)).save(buf, "PNG")
    png_bytes = buf.getvalue()
    sha = hashlib.sha256(png_bytes).hexdigest()

    class MemFrame(Frame):
        def read(self):
            return png_bytes

    frames = {(1, 10): MemFrame(Path("unused"), sha), (1, 20): MemFrame(Path("unused"), sha)}
    trace = Trace(
        frames=frames,
        decisions=[
            Decision(1, 10, [{"type": "key", "key": "Y", "modifiers": ["SHIFT"]}]),
            Decision(1, 20, [{"type": "key", "key": "N", "modifiers": ["SHIFT"]}]),
        ],
    )
    cases = {
        (1, 10): Case("action-case", "overmap", png_bytes, [{"type": "key", "key": "Y", "modifiers": ["SHIFT"]}], None),
        (1, 20): Case("yield-case", "overmap", png_bytes, None, "precondition_failed"),
    }
    res = score_trace(trace, cases, baseline=always_yield)
    assert res["full"]["decisions"] == 2
    assert res["full"]["targeted_missed_actions"] == 1
    assert res["full"]["targeted_correct_yields"] == 1
    assert res["full"]["useful_action_proxy"] == 0
    assert res["first_consequential_batch_divergence"] is None


def test_bundle_rejects_extra_missing_mismatched_and_linked_files(tmp_path):
    root, _ = unit_bundle(tmp_path)
    path = root / "main.py"
    outside = tmp_path / "outside.py"
    outside.write_bytes(path.read_bytes())
    extra = root / "unlisted.py"
    extra.write_bytes(b"")
    with pytest.raises(ValueError, match="Unexpected file"):
        verify_bundle(root)
    extra.unlink()
    path.write_bytes(b"fail\n")
    with pytest.raises(ValueError, match="digest"):
        verify_bundle(root)
    path.unlink()
    with pytest.raises(ValueError, match="Missing"):
        verify_bundle(root)
    path.symlink_to(outside)
    with pytest.raises(ValueError, match="regular file"):
        verify_bundle(root)


@pytest.fixture(scope="module")
def live_root():
    root = Path(sys.executable).absolute().parent.parent.parent
    if Path(sys.prefix).name != "venv" or root.name != "spike-1083":
        pytest.skip("Run live tests in .runtime/spike-1083/venv")
    from tools.program_spike.setup_env import HERE

    for filename in json.loads((HERE / "wasm-artifacts.json").read_text()):
        assert (root / "wasm" / filename).is_file(), f"Missing pinned artifact {filename}"
    return root


@pytest.fixture(scope="module")
def portable_bundles(live_root):
    from tools.program_spike.fixtures import policy_bundle, synthetic
    from tools.program_spike.probes import probe_bundle

    with TemporaryDirectory(dir=live_root) as directory:
        work = Path(directory)
        reference, cases = synthetic()
        policy = {lang: policy_bundle(work / f"policy-{lang}", lang, reference) for lang in ("py", "js")}
        probes = {lang: probe_bundle(work / f"probe-{lang}", lang) for lang in ("py", "js")}
        yield policy, probes, cases


def test_pixel_abi_bounds_mask_ties_hash_and_diff(live_root):
    import numpy as np

    from tools.program_spike.abi import PixelABI

    frame = np.zeros((2, 6, 4), dtype=np.uint8)
    frame[0, (1, 4)] = [10, 20, 30, 255]
    template = np.array([[[10, 20, 30, 255], [255, 255, 255, 0]]], dtype=np.uint8)
    abi = PixelABI(frame, np.ones_like(frame), {"masked": template})
    assert abi.frame_info() == {"width": 6, "height": 2}
    assert abi.pixels(1, 0, 2, 1) == bytes((10, 20, 30, 255, 0, 0, 0, 0))
    assert abi.region_hash(1, 0, 2, 2) == hashlib.sha256(frame[:, 1:3].tobytes()).hexdigest()
    assert abi.region_diff(1, 0, 2, 2) == 4
    assert PixelABI(frame, frame[:1]).region_diff(0, 0, 1, 1) == -1
    assert PixelABI(frame).region_diff(0, 0, 1, 1) == -1
    assert abi.match(0, 0, 6, 2, "masked") == {"score": 10000, "x": 1, "y": 0}
    for box in ((0, 0, 7, 2), (-1, 0, 1, 1), (False, 0, 1, 1), (0, 0, 0, 1)):
        with pytest.raises(ValueError, match="pixel region"):
            abi.pixels(*box)
    with pytest.raises(ValueError, match="pixel region"):
        PixelABI(np.zeros((257, 256, 4), dtype=np.uint8)).pixels(0, 0, 256, 257)


def test_cross_runtime_replays_and_multi_file_helpers(live_root, portable_bundles):
    from tools.program_spike.fixtures import replay
    from tools.program_spike.runtimes import RUNTIME_IDS, driver_for

    policy, _, cases = portable_bundles
    outputs = []
    for name in RUNTIME_IDS:
        with driver_for(name, live_root, policy["js" if name == "quickjs_wasm" else "py"]) as runtime:
            runtime.cold_start()
            observations = replay(runtime, cases)
            assert all(row["replays"] == 5 and row["deterministic"] and row["oracle_agreement"]
                       for row in observations.values()), (name, observations)
            outputs.append(canonical({label: row["output"] for label, row in observations.items()}))
            by_label = {case.label: case for case in cases}
            route = by_label["travel-confirm-translated"]
            unknown = by_label["ambiguous-modal"]
            step = step_input(runtime.manifest, route.label, step_index=1)
            assert runtime.run_step(step, route.png, route.png)["actions"] == route.actions
            assert runtime.run_step(step, route.png, unknown.png) == yield_output("precondition_failed")
    assert len(set(outputs)) == 1


@pytest.mark.parametrize("name", ("cpython_wasi", "pydantic_monty", "quickjs_wasm"))
def test_live_isolation_and_recovery(live_root, portable_bundles, name):
    from tools.program_spike.probes import OK, isolation, run_probe
    from tools.program_spike.runtimes import StepTrap, driver_for

    _, bundles, cases = portable_bundles
    language = "js" if name == "quickjs_wasm" else "py"
    with driver_for(name, live_root, bundles[language]) as runtime:
        runtime.cold_start()
        matrix = isolation(runtime, cases[0].png)
        for check, row in matrix.items():
            if check == "subprocess_import":
                assert row["passed"] == (name != "cpython_wasi"), (name, row)
            elif check == "cwd_listing":
                # Monty mounts its read-only /bundle as cwd; CPython/QuickJS deny cwd listing.
                assert row["passed"] == (name != "pydantic_monty"), (name, row)
                if name == "pydantic_monty":
                    assert "CWD_LISTED:" in (row["detail"] or ""), row
            else:
                assert row["passed"], (name, check, row)
        assert all(matrix[check]["recovery_passed"] for check in ("memory", "cpu"))
        # Default production behavior: a trap automatically discards/resets state on the next step.
        with pytest.raises(StepTrap):
            run_probe(runtime, cases[0].png, "cpu")
        assert run_probe(runtime, cases[0].png, "session_state") == OK
        for calls in (1, 10):
            assert run_probe(runtime, cases[0].png, "callback", calls) == OK
            assert runtime.last_calls == calls
        assert run_probe(runtime, cases[0].png, "pixel_payload") == OK


def test_quickjs_command_and_esm_denial(live_root, portable_bundles):
    from tools.program_spike.fixtures import agrees, execute_case
    from tools.program_spike.probes import static_import_denial
    from tools.program_spike.runtimes import driver_for

    policy, _, cases = portable_bundles
    with driver_for("quickjs_wasm", live_root, policy["js"], command=True) as runtime:
        runtime.cold_start()
        assert agrees(cases[3], execute_case(runtime, cases[3]))
    with TemporaryDirectory(dir=live_root) as directory:
        for command in (False, True):
            result = static_import_denial("quickjs_wasm", live_root, Path(directory) / str(command),
                                          cases[0].png, command=command)
            assert result["passed"], result
