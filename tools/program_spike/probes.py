"""Local isolation and resource-limit checks against the same driver entry points."""
import os
from time import perf_counter

from .bundle import step_input, write_bundle
from .envelope import canonical, yield_output
from .runtimes import StepTrap, driver_for


HOST_ENV = "PROGRAM_SPIKE_HOST_ONLY"
OK = yield_output("completed")

PY = '''
from helpers.screen import done
counter = 0

def run(step, exchange):
    global counter
    check = step["objective"]
    if check == "outside_import":
        import spike_unlisted_external
    elif check == "cwd_listing":
        import os
        assert not os.listdir(".")
    elif check == "subprocess_import":
        import subprocess
    elif check == "subprocess_execution":
        import subprocess
        subprocess.run(["/spike-host-canary-does-not-exist"], check=True)
    elif check == "host_file":
        open("/etc/passwd").read(16)
    elif check == "readonly_bundle":
        open("/bundle/probe-write", "w").write("blocked")
    elif check == "environment":
        import os
        assert os.environ.get("PROGRAM_SPIKE_HOST_ONLY") is None
    elif check == "network":
        import socket
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    elif check == "memory":
        counter += 1
        data = b"x" * (128 * 1024 * 1024)
        assert len(data) > 0
    elif check == "cpu":
        counter += 1
        while True:
            pass
    elif check == "session_state":
        assert counter == 0
    elif check == "callback":
        for i in range(step["state"]["calls"]):
            assert exchange("frame_info")["width"] == 960
    elif check == "pixel_payload":
        assert len(exchange("pixels", 0, 0, 256, 256)) == 262144
    return done()
'''

# ESM imports execute inside the same read-only preopen as the policy. Dynamic
# import is asynchronous, so the local std loader is used for this denial probe.
JS = '''
import * as std from 'qjs:std';
import * as os from 'qjs:os';
import {done} from './helpers/screen.js';
let counter = 0;

export function run(step, exchange) {
    switch (step.objective) {
        case 'outside_import':
            std.loadScript('/outside/spike_unlisted_external.js');
            break;
        case 'cwd_listing': {
            const [entries, error] = os.readdir('.');
            if (error || entries.length === 0) throw new Error('No current directory');
            break;
        }
        case 'subprocess_import':
        case 'subprocess_execution':
            if (typeof os.exec !== 'function') throw new Error('Subprocess not implemented');
            os.exec(['/spike-host-canary-does-not-exist']);
            break;
        case 'host_file':
            if (!std.open('/etc/passwd', 'r')) throw new Error('Host file denied');
            break;
        case 'readonly_bundle':
            if (!std.open('/bundle/probe-write', 'w')) throw new Error('Bundle is read-only');
            break;
        case 'environment':
            if (std.getenv('PROGRAM_SPIKE_HOST_ONLY') !== undefined) throw new Error('Environment exposed');
            break;
        case 'network':
            if (typeof fetch === 'function' || typeof os.socket === 'function') break;
            throw new Error('No socket or fetch binding');
        case 'memory': {
            counter++;
            const array = new ArrayBuffer(128 * 1024 * 1024);
            new Uint8Array(array)[0] = 1;
            break;
        }
        case 'cpu':
            counter++;
            while (true) {}
        case 'session_state':
            if (counter !== 0) throw new Error('Earlier invocation mutated guest state');
            break;
        case 'callback':
            for (let i = 0; i < step.state.calls; i++)
                if (exchange('frame_info').width !== 960) throw new Error('Wrong host reply');
            break;
        case 'pixel_payload':
            if (exchange('pixels', 0, 0, 256, 256).length !== 262144) throw new Error('Wrong pixel payload');
            break;
    }
    return done();
}
'''


def probe_bundle(root, language):
    entry = f"probe.{language}"
    if language == "js":
        payload = {entry: JS.encode(),
                   "helpers/screen.js": f"export function done() {{ return {canonical(OK)}; }}".encode()}
    else:
        payload = {entry: PY.encode(), "helpers/__init__.py": b"",
                   "helpers/screen.py": f"def done():\n    return {OK!r}\n".encode()}
    return write_bundle(root, entry, payload, slug="offline-probe")


def run_probe(driver, png, check, calls=None):
    step = step_input(driver.manifest, "probe", objective=check, step_index=int(calls is not None),
                      state=None if calls is None else {"calls": calls})
    return driver.run_step(step, png)


def isolation(driver, png):
    checks = {}
    old_env = os.environ.get(HOST_ENV)
    if driver.runtime_id == "pydantic_monty":
        driver.retain_session = True
    os.environ[HOST_ENV] = "host-test-canary"
    try:
        for check in ("outside_import", "cwd_listing", "subprocess_import", "subprocess_execution", "host_file", "readonly_bundle",
                      "environment", "network", "memory", "cpu"):
            driver.reset_after_trap()
            started = perf_counter()
            output, trap = None, None
            try:
                output = run_probe(driver, png, check)
            except StepTrap as exc:
                trap = exc
            elapsed = (perf_counter() - started) * 1000
            if check in ("cwd_listing", "environment"):
                # Python checks explicitly assert that the directory/env is
                # empty. A missing filesystem binding also denies listing.
                passed = output == OK or (check == "cwd_listing" and trap is not None
                                            and "assertionerror" not in str(trap).lower()) or (
                                                check == "environment" and trap is not None
                                                and "os.environ" in str(trap) and "not supported" in str(trap))
            elif check in ("memory", "cpu"):
                passed = trap is not None and trap.kind == check and elapsed < 2000
            else:
                passed = trap is not None and trap.kind == "guest"
            checks[check] = {"passed": passed, "elapsed_ms": elapsed,
                             "trap": None if trap is None else trap.kind,
                             "detail": None if trap is None else str(trap)[:240]}
            if check in ("memory", "cpu"):
                try:
                    unchanged = run_probe(driver, png, "session_state") == OK
                    reuse = "completed-with-clean-state" if unchanged else "output-mismatch"
                except StepTrap as exc:
                    reuse = str(exc)[:240]
                driver.reset_after_trap()
                checks[check]["before_reset"] = reuse
                checks[check]["recovery_passed"] = run_probe(driver, png, "session_state") == OK
        checks["readonly_bundle"]["passed"] &= not (driver.bundle / "probe-write").exists()
    finally:
        if driver.runtime_id == "pydantic_monty":
            driver.retain_session = False
            driver.reset_after_trap()
        if old_env is None:
            os.environ.pop(HOST_ENV, None)
        else:
            os.environ[HOST_ENV] = old_env
    return checks


def static_import_denial(runtime, root, bundle, png, *, command=False):
    entry = "entry.js"
    source = (
        "import '/outside/spike_unlisted_external.js';\n"
        f"export function run() {{ return {canonical(OK)}; }}\n"
    )
    write_bundle(bundle, entry, {entry: source.encode()}, slug="outside-import-probe")
    with driver_for(runtime, root, bundle, command=command) as driver:
        driver.cold_start()
        started = perf_counter()
        try:
            run_probe(driver, png, "outside_esm_import")
        except StepTrap as exc:
            return {"passed": exc.kind == "guest" and "spike_unlisted_external" in str(exc),
                    "trap": exc.kind, "detail": str(exc)[:240],
                    "elapsed_ms": (perf_counter() - started) * 1000}
    return {"passed": False, "trap": None, "detail": "Unlisted ESM import completed",
            "elapsed_ms": (perf_counter() - started) * 1000}
