"""Monty 1.7 local process pool with explicit snapshot mediation."""
import datetime
import sys
from pathlib import Path
from time import perf_counter_ns

import pydantic_monty as pm

from . import RuntimeDriver, StepTrap


LIMITS = pm.ResourceLimits(
    max_feed_duration_secs=0.25, max_turn_duration_secs=0.5,
    max_memory=8 * 1024**2, gc_interval=512, max_recursion_depth=120,
    max_suspensions=128, max_total_sleep_secs=0,
)


class MontyDriver(RuntimeDriver):
    runtime_id = "pydantic_monty"
    runtime_build = f"pydantic-monty/{pm.__version__}:local-pure-monty"

    def __init__(self, root, bundle):
        super().__init__(root, bundle)
        self.mount = pm.MountDir(virtual_path="/bundle", host_path=self.bundle, mode="read-only")
        self.entry = self.files[self.manifest["entrypoint"]].decode()
        self.pool = self.session = None
        self.last_bridge_service_ns = 0
        self.retain_session = False
        self.worker_pid = None

    def cold_start(self):
        self.reset_after_trap()
        if self.pool is not None:
            self.pool.__exit__(None, None, None)
        self.pool = pm.Monty(
            binary_path=Path(sys.executable).absolute().with_name("monty"),
            min_processes=1, max_processes=1, request_timeout=2, max_checkouts_per_worker=4096,
            feed_duration_limit_grace=0.25, turn_duration_limit_grace=0.25,
        )
        self.pool.__enter__()

    def _execute(self, step, abi):
        self.last_bridge_service_ns = 0
        try:
            if self.session is None:
                checkout = self.pool.checkout(
                    limits=LIMITS, os_policy={
                        "datetime": datetime.datetime(2000, 1, 1, tzinfo=datetime.timezone.utc),
                        "sleep": "zero", "random_start": {"seed": 0},
                    })
                checkout.__enter__()
                self.session = checkout
                self._drive(self.session.feed_start(
                    self.entry, cwd="/bundle", mount=self.mount, print_callback=discard), abi)
            result = self._drive(self.session.feed_start(
                "run(step_input, pixel_exchange)", inputs={"step_input": step},
                external_lookup={"pixel_exchange": unused}, cwd="/bundle",
                mount=self.mount, print_callback=discard), abi)
            self.worker_pid = self.session.worker_pid
            return result
        except pm.MontyRuntimeError as exc:
            error = exc.exception()
            kind = {MemoryError: "memory", TimeoutError: "cpu"}.get(type(error), "guest")
            raise StepTrap(kind, str(error)) from exc
        except pm.MontyError as exc:
            raise StepTrap("guest", str(exc)) from exc
        finally:
            # ResourceLimits.max_suspensions is cumulative for a checked-out
            # session in 1.7. Keep the worker warm while bounding each step.
            if not self.retain_session:
                self.reset_after_trap()

    def _drive(self, snapshot, abi):
        while not isinstance(snapshot, pm.MontyComplete):
            if isinstance(snapshot, pm.FunctionSnapshot) and snapshot.function_name == "pixel_exchange":
                start = perf_counter_ns()
                name, *args = snapshot.args
                value = abi.call(self.functions, name, args)
                self.last_bridge_service_ns += perf_counter_ns() - start
                snapshot = snapshot.resume({"return_value": value})
            elif isinstance(snapshot, (pm.FunctionSnapshot, pm.NameLookupSnapshot)):
                # The only supplied external value is the pixel callback marker.
                # Native Monty file import resolution can use just its read-only mount.
                snapshot = snapshot.resume_auto()
            else:
                raise StepTrap("protocol", "Unsupported Monty suspension")
        return snapshot.output

    def reset_after_trap(self):
        if self.session is not None:
            self.session.__exit__(None, None, None)
            self.session = None

    def close(self):
        self.reset_after_trap()
        if self.pool is not None:
            self.pool.__exit__(None, None, None)
            self.pool = None
        self.mount.close()
        super().close()


def unused(*args):
    raise AssertionError("Pixel exchange must be handled through an explicit snapshot")


def discard(*args):
    pass
