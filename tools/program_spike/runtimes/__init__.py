"""Shared contract and entry points for the offline runtime candidates."""
from abc import ABC, abstractmethod
from pathlib import Path
from tempfile import TemporaryDirectory

from ..abi import PixelABI, decode_png
from ..envelope import require, validate_input, validate_output, verify_bundle


class StepTrap(RuntimeError):
    """A sandbox step was aborted. Its output is discarded."""

    def __init__(self, kind, detail):
        super().__init__(detail)
        self.kind = kind


class RuntimeDriver(ABC):
    runtime_id: str
    runtime_build: str

    def __init__(self, root, bundle):
        self.root = root
        self.manifest, self.files = verify_bundle(bundle)
        host = self.manifest["host_capabilities"]
        self.functions = host["functions"]
        self.templates = {key: decode_png(self.files[path], 65536)
                          for key, path in host["templates"].items()}
        self.temp = TemporaryDirectory(prefix=self.runtime_id + "-", dir=root)
        self.scratch = Path(self.temp.name)
        self.bundle = self.scratch / "bundle"
        self.bundle.mkdir()
        for name, data in self.files.items():
            path = self.bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.last_calls = 0

    @abstractmethod
    def cold_start(self):
        """Prepare a fresh runtime build and discard all guest state."""

    def run_step(self, step, png, previous=None):
        validate_input(step)
        require(step["program_pin"]["slug"] == self.manifest["slug"] and
                step["program_pin"]["artifact_sha256"] == self.manifest["artifact_sha256"],
                "Step pin does not match verified bundle")
        frame = decode_png(png)
        prior = None if previous is None or step["step_index"] == 0 else decode_png(previous)
        abi = PixelABI(frame, prior, self.templates)
        require(abi.frame_info() == {k: step["frame"][k] for k in ("width", "height")},
                "Frame dimensions do not match pixels")
        try:
            result = self._execute(step, abi)
            return validate_output(result, step, self.manifest["declared_slots"])
        except (ValueError, TypeError, RecursionError) as exc:
            raise StepTrap("protocol", str(exc)) from exc
        finally:
            self.last_calls = abi.calls

    @abstractmethod
    def _execute(self, step, abi):
        pass

    @abstractmethod
    def reset_after_trap(self):
        pass

    def close(self):
        self.temp.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


RUNTIME_IDS = ("cpython_wasi", "pydantic_monty", "quickjs_wasm")


def driver_for(name, root, bundle, *, command=False):
    if name == "pydantic_monty":
        from .monty import MontyDriver
        return MontyDriver(root, bundle)
    from .wasi import CPythonWasi, QuickJSWasi
    if name == "cpython_wasi":
        return CPythonWasi(root, bundle)
    if name == "quickjs_wasm":
        return QuickJSWasi(root, bundle, command=command)
    raise ValueError(f"Unknown runtime {name}")
