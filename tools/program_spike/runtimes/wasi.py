"""Stock WASI drivers with synchronous, bounded WASI fd_write request/reply framing."""
import hashlib
import json
import struct
from importlib.metadata import version
from time import perf_counter_ns

import wasmtime as wt

from ..envelope import canonical_ascii, require, unique_object
from ..setup_env import HERE
from . import RuntimeDriver, StepTrap


MEMORY = 64 * 1024**2
FUEL = 80_000_000
PYTHON_FUEL = 1_000_000_000
LINE_LIMIT = 512 * 1024

PY_BOOTSTRAP = """
import json
import os
import runpy
import sys

buffer = bytearray(524288)
def send(message, raw=False):
    data = json.dumps(message, separators=(",", ":"), allow_nan=False).encode()
    if len(data) > len(buffer) - 4:
        raise ValueError("Guest message too large")
    buffer[:4] = len(data).to_bytes(4, "little")
    buffer[4:4+len(data)] = data
    os.write(1, buffer)
    size = int.from_bytes(buffer[:4], "little")
    if size:
        if raw:
            return bytes(buffer[4:4+size])
        return json.loads(buffer[4:4+size])

def exchange(name, *args):
    return send(["call", name, args], name == "pixels")

entry = runpy.run_path(sys.argv[1])
send(["result", entry["run"](send(["input"]), exchange)])
"""

JS_BOOTSTRAP = """
import * as os from 'qjs:os';
import {run} from '/bundle/ENTRY';
const buffer = new ArrayBuffer(524288);
const data = new Uint8Array(buffer);
const header = new DataView(buffer);
function send(message, raw) {
    const payload = JSON.stringify(message);
    // Encode JS UTF-16 text as ASCII JSON before writing the shared buffer.
    const ascii = payload.replace(/[^\\x00-\\x7f]/g, c =>
        '\\\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
    if (ascii.length > data.length - 4)
        throw new Error('Guest message too large');
    header.setUint32(0, ascii.length, true);
    for (let i = 0; i < ascii.length; ++i)
        data[i + 4] = ascii.charCodeAt(i);
    if (os.write(1, buffer, 0, data.length) < 0)
        throw new Error('Host exchange failed');
    const size = header.getUint32(0, true);
    if (raw) return data.slice(4, 4 + size);
    let reply = '';
    for (let i = 0; i < size; i += 4096)
        reply += String.fromCharCode(...data.subarray(i + 4, Math.min(size, i + 4096) + 4));
    return size ? JSON.parse(reply) : null;
}
function exchange(name, ...args) {
    return send(['call', name, args], name === 'pixels');
}
function step() {
    send(['result', run(send(['input']), exchange)]);
}
BOOT_ACTION
"""


class Channel:
    """Synchronous RPC through a guest-owned, length-prefixed fd 1 buffer."""

    def __init__(self):
        self.diagnostic = bytearray()

    def start(self, step, abi, functions):
        self.step = step
        self.abi = abi
        self.functions = functions
        self.result = None
        self.received = False
        self.input_read = False
        self.error = None
        self.bridge_service_ns = 0

    def write(self, caller, fd, iovs, count, written):
        if fd not in (1, 2):
            return 8  # EBADF: the only writable descriptors are stdio.
        if self.error and fd == 1:
            return 29  # EIO
        memory = caller.get("memory")
        try:
            limit = memory.data_len(caller)
            require(0 <= iovs <= limit - 8 * count and 0 < count <= 16
                    and 0 <= written <= limit - 4, "Invalid WASI iovec")
            vectors = list(struct.iter_unpack("<II", memory.read(caller, iovs, iovs + 8 * count)))
            require(all(size <= limit - address for address, size in vectors), "Invalid WASI buffer")
            if fd == 2:
                for address, size in vectors:
                    self.diagnostic.extend(memory.read(
                        caller, address, address + min(size, 1024 - len(self.diagnostic))))
            else:
                require(count == 1, "RPC requires one iovec")
                address, size = vectors[0]
                require(4 <= size <= LINE_LIMIT, "Invalid WASI RPC buffer")
                length, = struct.unpack("<I", memory.read(caller, address, address + 4))
                require(0 < length <= size - 4, "Invalid WASI RPC length")
                raw = memory.read(caller, address + 4, address + 4 + length)
                message = json.loads(raw, object_pairs_hook=unique_object)
                reply = self._request(message)
                require(len(reply) <= size - 4, "RPC response exceeds buffer")
                memory.write(caller, struct.pack("<I", len(reply)) + reply, address)
            memory.write(caller, struct.pack("<I", sum(size for _, size in vectors)), written)
            return 0
        except (ValueError, TypeError, RecursionError, struct.error) as exc:
            self.error = str(exc)
            return 29

    def _request(self, message):
        require(type(message) is list and not self.received, "Bad guest protocol order")
        if message == ["input"] and not self.input_read:
            self.input_read = True
            return canonical_ascii(self.step).encode("ascii")
        require(self.input_read, "Guest must request step input first")
        if len(message) == 3 and message[0] == "call":
            start = perf_counter_ns()
            value = self.abi.call(self.functions, message[1], message[2])
            reply = value if isinstance(value, bytes) else canonical_ascii(value).encode("ascii")
            self.bridge_service_ns += perf_counter_ns() - start
            return reply
        if len(message) == 2 and message[0] == "result":
            self.result = message[1]
            self.received = True
            return b""
        raise ValueError("Invalid guest frame")

    def finish(self):
        require(not self.error, self.error)
        require(self.received, "Missing guest result")
        return self.result


class WasiDriver(RuntimeDriver):
    def configure(self, artifact):
        self.artifact = artifact
        pin = json.loads((HERE / "wasm-artifacts.json").read_text())[artifact]
        self.sha256 = pin["sha256"]
        self.runtime_build = f"wasmtime-py/{version('wasmtime')}:{artifact}@{self.sha256}"
        self.channel = self.store = self.exports = None
        self.engine = self.module = None
        self.last_bridge_service_ns = 0
        self.retain_on_trap = False

    def cold_start(self):
        self.reset_after_trap()
        config = wt.Config()
        config.consume_fuel = True
        self.engine = wt.Engine(config)
        raw = (self.root / "wasm" / self.artifact).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == self.sha256, "Wasm artifact digest mismatch")
        self.module = wt.Module(self.engine, raw)

    def _new_instance(self, step, abi, argv):
        self.channel = Channel()
        self.channel.start(step, abi, self.functions)
        config = wt.WasiConfig()
        config.argv = argv
        config.preopen_dir(str(self.bundle), "/bundle", fs_mutable=False)
        self.store = wt.Store(self.engine)
        self.store.set_limits(memory_size=MEMORY, instances=1, memories=1)
        self.store.set_fuel(self.fuel)
        self.store.set_wasi(config)
        with wt.Linker(self.engine) as linker:
            linker.define_wasi()
            linker.allow_shadowing = True
            linker.define_func("wasi_snapshot_preview1", "fd_write",
                               wt.FuncType([wt.ValType.i32()] * 4, [wt.ValType.i32()]),
                               self.channel.write, access_caller=True)
            # poll_oneoff can block in the host, where Wasm fuel cannot interrupt
            # it. These synchronous policies have no polling or socket ABI.
            for imp in self.module.imports:
                if imp.module == "wasi_snapshot_preview1" and (
                        imp.name == "poll_oneoff" or imp.name.startswith("sock_")):
                    linker.define_func(imp.module, imp.name, imp.type, lambda *args: 52)
            self.exports = linker.instantiate(self.store, self.module).exports(self.store)

    def _execute(self, step, abi):
        failed = False
        try:
            self._guest_step(step, abi)
            return self.channel.finish()
        except (wt.WasmtimeError, wt.Trap, StepTrap) as exc:
            failed = True
            if self.channel and self.channel.error:
                raise StepTrap("protocol", self.channel.error) from exc
            stderr = bytes(self.channel.diagnostic).decode("utf-8", "replace") if self.channel else ""
            message = stderr or str(exc)
            lower = message.lower()
            if isinstance(exc, wt.Trap) and exc.trap_code == wt.TrapCode.OUT_OF_FUEL:
                kind = "cpu"
            elif any(s in lower for s in ("out of memory", "memoryerror", "cannot allocate memory")):
                kind = "memory"
            else:
                kind = "guest"
            raise StepTrap(kind, message[:1024]) from exc
        finally:
            if self.channel:
                self.last_bridge_service_ns = self.channel.bridge_service_ns
            if not self.persistent or (failed and not self.retain_on_trap):
                self.reset_after_trap()

    def _command(self):
        try:
            self.exports["_start"](self.store)
        except wt.ExitTrap as exc:
            if exc.code != 0:
                raise

    def reset_after_trap(self):
        self.exports = None
        if self.store is not None:
            self.store.close()
            self.store = None
        self.channel = None

    def close(self):
        self.reset_after_trap()
        super().close()


class CPythonWasi(WasiDriver):
    runtime_id = "cpython_wasi"
    persistent = False
    fuel = PYTHON_FUEL

    def __init__(self, root, bundle):
        super().__init__(root, bundle)
        self.configure("python-3.12.0.wasm")

    def _guest_step(self, step, abi):
        bootstrap = "import sys; sys.path.insert(0, '/bundle')\n" + PY_BOOTSTRAP
        self._new_instance(step, abi, [
            "python", "-B", "-S", "-c", bootstrap, "/bundle/" + self.manifest["entrypoint"],
        ])
        self._command()


class QuickJSWasi(WasiDriver):
    runtime_id = "quickjs_wasm"
    fuel = FUEL

    def __init__(self, root, bundle, *, command=False):
        super().__init__(root, bundle)
        self.persistent = not command
        self.configure("qjs-wasi-reactor.wasm" if self.persistent else "qjs-wasi.wasm")

    def _guest_step(self, step, abi):
        argv = [
            "qjs", "-m", "-e", JS_BOOTSTRAP.replace(
                "ENTRY", self.manifest["entrypoint"]).replace(
                "BOOT_ACTION", "globalThis.__spike_step = step;" if self.persistent else "step();"),
        ]
        if not self.persistent:
            self._new_instance(step, abi, argv)
            self._command()
            return
        if self.store is None:
            self._new_instance(step, abi, argv)
            self.exports["_initialize"](self.store)
            pointers = [self._allocate(arg.encode() + b"\0") for arg in argv]
            pointer_table = self._allocate(struct.pack(f"<{len(pointers) + 1}I", *pointers, 0))
            code = self.exports["qjs_init_argv"](self.store, len(argv), pointer_table)
            if code != 0:
                raise StepTrap("guest", "QuickJS reactor initialization failed")
            # CLI helpers may retain argv. Keep those tiny allocations alive.
            self.context = self.exports["qjs_get_context"](self.store)
            self.expression = self._allocate(b"globalThis.__spike_step()\0")
            self.label = self._allocate(b"<step>\0")
        else:
            self.store.set_fuel(self.fuel)
            self.channel.diagnostic.clear()
            self.channel.start(step, abi, self.functions)
        result = self.exports["JS_Eval"](
            self.store, self.context, self.expression, len("globalThis.__spike_step()"), self.label, 0)
        if result >> 32 == 6:  # JS_TAG_EXCEPTION in QuickJS-NG's wasm32 JSValue representation.
            self.exports["js_std_dump_error"](self.store, self.context)
            raise StepTrap("guest", "QuickJS evaluation failed")
        self.exports["JS_FreeValue"](self.store, self.context, result)

    def _allocate(self, data):
        pointer = self.exports["malloc"](self.store, len(data))
        require(pointer != 0, "Could not allocate QuickJS guest input")
        self.exports["memory"].write(self.store, data, pointer)
        return pointer
