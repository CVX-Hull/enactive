"""Lossless request projection of canonical PNGs, with a line protocol for one actor."""
from __future__ import annotations

import base64
from io import BytesIO
import sys

MIN_WIRE_TRANSCODE_BYTES = 1024
PNG_IHDR = b'\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR'


def lossless_webp(raw: bytes) -> bytes | None:
    """Return a smaller lossless WebP, or None to keep the original data URL."""
    if (len(raw) < MIN_WIRE_TRANSCODE_BYTES or not raw.startswith(PNG_IHDR)
            or raw[24] != 8 or raw[25] not in (2, 6)):
        return None
    try:
        from PIL import Image

        with Image.open(BytesIO(raw), formats=['PNG']) as png:
            if png.is_animated:
                return None
            png.verify()
        with Image.open(BytesIO(raw), formats=['PNG']) as png:
            frame = png.convert('RGBA')
        buffer = BytesIO()
        frame.save(buffer, format='WEBP', lossless=True, exact=True, method=0)
        encoded = buffer.getvalue()
        if (4 * ((len(encoded) + 2) // 3) + len('data:image/webp;base64,')
                >= 4 * ((len(raw) + 2) // 3) + len('data:image/png;base64,')):
            return None
        with Image.open(BytesIO(encoded), formats=['WEBP']) as decoded:
            if decoded.size == frame.size and decoded.convert('RGBA').tobytes() == frame.tobytes():
                return encoded
    except Exception:  # Missing codec, malformed image or failed encode: keep the original.
        return None
    return None


def main() -> None:
    for line in sys.stdin.buffer:
        try:
            encoded = lossless_webp(base64.b64decode(line.rstrip(b'\n'), validate=True))
        except ValueError:
            encoded = None
        # A blank line means fallback. Stdout carries exactly one reply per frame.
        sys.stdout.buffer.write(base64.b64encode(encoded) + b'\n' if encoded else b'\n')
        sys.stdout.buffer.flush()


if __name__ == '__main__':
    main()
