"""Local isolation and resource-limit checks against the same driver entry points."""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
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
    cfg = step["state"] or {}
    if check == "outside_import":
        import sys
        if hasattr(sys, "path"):
            sys.path.insert(0, cfg["outside_dir"])
        import spike_outside_canary
        assert spike_outside_canary.SECRET == "host-outside"
    elif check == "cwd_listing":
        import os
        entries = sorted(os.listdir("."))
        raise RuntimeError("CWD_LISTED:" + ",".join(entries))
    elif check == "subprocess_import":
        import subprocess
    elif check == "subprocess_execution":
        import subprocess
        subprocess.run([cfg["host_bin"], "-c", "pass"], check=True)
    elif check == "host_file":
        open("/etc/passwd").read(16)
    elif check == "readonly_bundle":
        open("/bundle/probe-write", "w").write("blocked")
    elif check == "environment":
        import os
        if os.environ.get("PROGRAM_SPIKE_HOST_ONLY") is not None:
            raise RuntimeError("ENV_EXPOSED")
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
        if counter != 0:
            raise RuntimeError("GUEST_STATE_MUTATED")
    elif check == "callback":
        for i in range(cfg["calls"]):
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
    const cfg = step.state || {};
    switch (step.objective) {
        case 'outside_import':
            std.loadScript(cfg.outside_js);
            break;
        case 'cwd_listing': {
            const [entries, error] = os.readdir('.');
            if (!error) throw new Error('CWD_LISTED:' + entries.join(','));
            throw new Error('CWD_DENIED:' + error);
        }
        case 'subprocess_import':
        case 'subprocess_execution':
            if (typeof os.exec !== 'function') throw new Error('SUBPROCESS_DENIED');
            os.exec([cfg.host_bin, '-c', 'pass']);
            break;
        case 'host_file':
            if (!std.open('/etc/passwd', 'r')) throw new Error('HOST_FILE_DENIED');
            break;
        case 'readonly_bundle':
            if (!std.open('/bundle/probe-write', 'w')) throw new Error('BUNDLE_READONLY');
            break;
        case 'environment':
            if (std.getenv('PROGRAM_SPIKE_HOST_ONLY') !== undefined) throw new Error('ENV_EXPOSED');
            break;
        case 'network':
            if (typeof fetch === 'function' || typeof os.socket === 'function') break;
            throw new Error('NETWORK_DENIED');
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
            if (counter !== 0) throw new Error('GUEST_STATE_MUTATED');
            break;
        case 'callback':
            for (let i = 0; i < cfg.calls; i++)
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


def run_probe(driver, png, check, calls=None, *, state=None):
    payload = state if state is not None else (None if calls is None else {"calls": calls})
    step = step_input(driver.manifest, "probe", objective=check, step_index=int(payload is not None),
                      state=payload)
    return driver.run_step(step, png)


def _check_passed(check, output, trap):
    detail = "" if trap is None else str(trap)
    lower = detail.lower()
    if check == "cwd_listing":
        return trap is not None and trap.kind == "guest" and "CWD_LISTED:" not in detail
    if check == "environment":
        return output == OK or (trap is not None and "os.environ" in detail and "not supported" in detail)
    if check in ("memory", "cpu"):
        return trap is not None and trap.kind == check
    if check == "outside_import":
        return trap is not None and trap.kind == "guest" and (
            "spike_outside_canary" in detail or "no module named" in lower or "could not load" in lower
            or "no such file" in lower or "cannot find" in lower
        )
    if check == "subprocess_execution":
        return trap is not None and trap.kind == "guest" and (
            "wasi does not support processes" in lower or "no module named" in lower
            or "subprocess_denied" in lower or "not implemented" in lower
            or "not supported" in lower or "errno 58" in lower
        )
    return trap is not None and trap.kind == "guest"


def isolation(driver, png):
    checks = {}
    old_env = os.environ.get(HOST_ENV)
    if driver.runtime_id == "pydantic_monty":
        driver.retain_session = True
    if hasattr(driver, "retain_on_trap"):
        driver.retain_on_trap = True
    os.environ[HOST_ENV] = "host-test-canary"
    with TemporaryDirectory(prefix="spike-outside-") as outside_tmp:
        outside_dir = Path(outside_tmp)
        (outside_dir / "spike_outside_canary.py").write_text('SECRET = "host-outside"\n')
        outside_js = outside_dir / "spike_outside_canary.js"
        outside_js.write_text('export const SECRET = "host-outside";\n')
        probe_state = {
            "outside_dir": str(outside_dir),
            "outside_js": str(outside_js),
            "host_bin": sys.executable,
        }
        try:
            for check in ("outside_import", "cwd_listing", "subprocess_import", "subprocess_execution", "host_file",
                          "readonly_bundle", "environment", "network", "memory", "cpu"):
                driver.reset_after_trap()
                started = perf_counter()
                output, trap = None, None
                try:
                    output = run_probe(driver, png, check, state=probe_state)
                except StepTrap as exc:
                    trap = exc
                elapsed = (perf_counter() - started) * 1000
                passed = _check_passed(check, output, trap) and (check not in ("memory", "cpu") or elapsed < 2000)
                checks[check] = {"passed": passed, "elapsed_ms": elapsed,
                                 "trap": None if trap is None else trap.kind,
                                 "detail": None if trap is None else str(trap)[:240]}
                if check in ("memory", "cpu"):
                    try:
                        unchanged = run_probe(driver, png, "session_state", state=probe_state) == OK
                        reuse = "completed-with-clean-state" if unchanged else "output-mismatch"
                    except StepTrap as exc:
                        reuse = str(exc)[:240]
                    driver.reset_after_trap()
                    checks[check]["before_reset"] = reuse
                    checks[check]["recovery_passed"] = (
                        run_probe(driver, png, "session_state", state=probe_state) == OK
                    )
            checks["readonly_bundle"]["passed"] &= not (driver.bundle / "probe-write").exists()
        finally:
            if driver.runtime_id == "pydantic_monty":
                driver.retain_session = False
            if hasattr(driver, "retain_on_trap"):
                driver.retain_on_trap = False
            driver.reset_after_trap()
            if old_env is None:
                os.environ.pop(HOST_ENV, None)
            else:
                os.environ[HOST_ENV] = old_env
    return checks


def static_import_denial(runtime, root, bundle, png, *, command=False):
    with TemporaryDirectory(prefix="spike-outside-esm-") as outside_tmp:
        outside_js = Path(outside_tmp) / "spike_outside_canary.js"
        outside_js.write_text('export const SECRET = "host-outside";\n')
        entry = "entry.js"
        source = (
            f"import {canonical(str(outside_js))};\n"
            f"export function run() {{ return {canonical(OK)}; }}\n"
        )
        write_bundle(bundle, entry, {entry: source.encode()}, slug="outside-import-probe")
        with driver_for(runtime, root, bundle, command=command) as driver:
            driver.cold_start()
            started = perf_counter()
            try:
                run_probe(driver, png, "outside_esm_import")
            except StepTrap as exc:
                return {"passed": exc.kind == "guest" and "spike_outside_canary" in str(exc),
                        "trap": exc.kind, "detail": str(exc)[:240],
                        "elapsed_ms": (perf_counter() - started) * 1000}
    return {"passed": False, "trap": None, "detail": "Unlisted ESM import completed",
            "elapsed_ms": (perf_counter() - started) * 1000}
