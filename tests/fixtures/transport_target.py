"""A portable `computer-wire/1` target for `$0` custody tests: real framing, real PNG frames, real save files.

The custodian launches it as the frozen `target.json` argv and hands it the socket named by
`ENACTIVE_COMPUTER_FD`. After an optional startup delay it announces its window, then answers each request:

- `observe`: a deterministic 960x640 RGBA PNG whose colour changes with every capture and input;
- `input`: one key or text event, appended to `<userdir>/save/fixture.sav` before the receipt;
- `pause`: an empty receipt, then a paused state.

The quit key saves, closes the wire without a receipt and exits 0, as a game does when it handles Quit,
so the custodian sees a normal native exit and a channel EOF. Launch it through `/usr/bin/env` on macOS:
the custodian sets `DYLD_INSERT_LIBRARIES` to the frozen library, which only a real native build loads.

    /usr/bin/env PYTHON tests/fixtures/transport_target.py --userdir DIR [--startup-delay-ms N] [--quit-key q]
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
from random import Random
import socket
import struct
import sys
import time
import zlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from harness.computer.protocol import decode_json, encode_packet, wire_header  # noqa: E402
from harness.contracts import COMPUTER_RECEIPT, COMPUTER_TARGET  # noqa: E402

WIDTH, HEIGHT = 960, 640


def png(width: int, height: int, step: int, *, realistic=False) -> bytes:
    """A valid RGBA PNG with an optional high-entropy band sized like a live capture."""
    background = bytes(((step * 53) % 200 + 30, (step * 97) % 200 + 30, (step * 31) % 200 + 30, 255))
    band = bytes((240, 240, 240, 255))
    top = (step * 37) % (height - 40)
    plain, marked = b'\0' + background * width, b'\0' + band * width
    rows = [marked if top <= y < top + 40 else plain for y in range(height)]
    if realistic:
        random = Random(step)
        for y in range(72):
            rgb = random.randbytes(width * 3)
            row = bytearray(plain)
            for channel in range(3):
                row[1 + channel::4] = rgb[channel::3]
            rows[y] = row
    raw = b''.join(rows)

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data))

    header = struct.pack('!IIBBBBB', width, height, 8, 6, 0, 0, 0)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b'')


def frames(stream):
    """Yield each request header's value until the custodian closes the wire."""
    while prefix := stream.read(4):
        size, = struct.unpack('!I', prefix)
        header = wire_header(decode_json(stream.read(size)))
        if header['kind'] != 'request':
            raise ValueError('The custodian sends only requests')
        yield header['value']


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--userdir', type=Path, required=True)
    parser.add_argument('--startup-delay-ms', type=int, default=0)
    parser.add_argument('--quit-key', default='q')
    parser.add_argument('--realistic-png', action='store_true')
    args = parser.parse_args(argv)
    session = os.environ['ENACTIVE_COMPUTER_SESSION']
    wire = socket.socket(fileno=int(os.environ['ENACTIVE_COMPUTER_FD']))
    stage_fd_raw = os.environ.get('ENACTIVE_COMPUTER_STAGE_FD_0')
    stage_fd = int(stage_fd_raw) if stage_fd_raw is not None else None
    if stage_fd is not None:
        os.write(stage_fd, b'enactive-bridge-stage {"ev":"segment","sequence":0,"dropped":0}\n')
    save = args.userdir / 'save' / 'fixture.sav'
    save.parent.mkdir(parents=True, exist_ok=True)
    save.touch()
    time.sleep(args.startup_delay_ms / 1000)
    target = dict(schema=COMPUTER_TARGET, session=session, pid=os.getpid(), window_id=1, paused=False,
                  takeover_generation=0, latest_frame=None, error='')
    wire.sendall(encode_packet('state', target))
    captures = inputs = 0

    def receipt(identity, *, events=0, frame=None, reason='Fixture target handled the request'):
        return dict(schema=COMPUTER_RECEIPT, id=identity, session=session, disposition='delivered',
                    emitted_events=events, reason=reason, frame=frame)

    try:
        with wire, wire.makefile('rb') as stream:
            for request in frames(stream):
                kind, identity, value = request['kind'], request['id'], request['input']
                if kind == 'observe':
                    captures += 1
                    image = png(WIDTH, HEIGHT, captures + inputs, realistic=args.realistic_png)
                    frame = dict(name=f'frame-{captures}.png', capture_id=captures, presented_ms=int(time.time() * 1000),
                                 width=WIDTH, height=HEIGHT, window_width=WIDTH, window_height=HEIGHT,
                                 viewport=[0, 0, WIDTH, HEIGHT])
                    wire.sendall(encode_packet('receipt', receipt(identity, frame=frame), image))
                elif kind == 'input':
                    typed = value.get('key') or value.get('text') or value.get('type')
                    with save.open('a') as record:
                        record.write(f'{typed}\n')
                        record.flush()
                        os.fsync(record.fileno())
                    if value.get('type') == 'key' and value.get('key') == args.quit_key:
                        return 0  # saved and quit: the wire closes before any receipt
                    inputs += 1
                    wire.sendall(encode_packet('receipt', receipt(identity, events=1)))
                elif kind == 'pause':
                    wire.sendall(encode_packet('receipt', receipt(identity, reason='Paused')))
                    wire.sendall(encode_packet('state', dict(target, paused=True, error='Native Pause')))
                else:
                    wire.sendall(encode_packet('receipt', dict(receipt(identity), disposition='rejected',
                                                               reason=f'Unsupported request {kind}')))
        return 0
    finally:
        if stage_fd is not None:
            now_ms = int(time.time() * 1000)
            mono_ms = int(time.monotonic() * 1000)
            line = (f'enactive-bridge-stage {{"ev":"shutdown","session":"{session}",'
                    f'"takeover":0,"gen":0,"dropped":0,"mono_ms":{mono_ms},"wall_ms":{now_ms}}}\n')
            try:
                os.write(stage_fd, line.encode('utf-8'))
            except OSError:
                pass


if __name__ == '__main__':
    raise SystemExit(main())
