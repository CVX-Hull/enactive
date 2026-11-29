"""Bounded integer pixel operations over immutable RGBA frames."""
import hashlib
from io import BytesIO

import numpy as np
from PIL import Image

from .envelope import integer, require


MAX_PIXELS = 65536
MAX_MATCH_WORK = 16_777_216
MAX_STEP_MATCH_WORK = 4 * MAX_MATCH_WORK
MATCH_CHUNK_PIXELS = 262144
CALLS = 64


def decode_png(png, max_pixels=4096 * 4096):
    with Image.open(BytesIO(png), formats=["PNG"]) as original:
        require(original.width * original.height <= max_pixels, "Frame exceeds pixel bound")
        return np.asarray(original.convert("RGBA"))


class PixelABI:
    def __init__(self, frame, previous=None, templates=None):
        self.frame = frame
        self.previous = previous
        self.templates = templates or {}
        self.calls = 0
        self.match_work = 0

    def frame_info(self):
        h, w, _ = self.frame.shape
        return {"width": w, "height": h}

    def _region(self, frame, x, y, w, h):
        height, width, _ = frame.shape
        require(integer(x, 0, width - 1) and integer(y, 0, height - 1)
                and integer(w, 1, width - x) and integer(h, 1, height - y)
                and w * h <= MAX_PIXELS, "Invalid pixel region")
        return frame[y:y+h, x:x+w]

    def pixels(self, x, y, w, h):
        return self._region(self.frame, x, y, w, h).tobytes()

    def region_hash(self, x, y, w, h):
        region = self._region(self.frame, x, y, w, h)
        checksum = hashlib.sha256()
        for row in region:
            checksum.update(row)
        return checksum.hexdigest()

    def region_diff(self, x, y, w, h):
        region = self._region(self.frame, x, y, w, h)
        if self.previous is None or self.previous.shape != self.frame.shape:
            return -1
        return int(np.count_nonzero(np.any(region != self.previous[y:y+h, x:x+w], axis=2)))

    def match(self, x, y, w, h, template_id):
        region = self._region(self.frame, x, y, w, h)
        require(isinstance(template_id, str) and template_id in self.templates, "Unknown template")
        template = self.templates[template_id]
        th, tw, _ = template.shape
        cols, rows = w - tw + 1, h - th + 1
        work = cols * rows * tw * th
        require(cols > 0 and rows > 0 and work <= MAX_MATCH_WORK, "Invalid template search bound")
        self.match_work += work
        require(self.match_work <= MAX_STEP_MATCH_WORK, "Step template search budget exhausted")
        mask = template[:, :, 3] != 0
        count = int(np.count_nonzero(mask))
        require(count > 0, "Template is fully transparent")
        windows = np.lib.stride_tricks.sliding_window_view(region, (th, tw), axis=(0, 1))
        windows = windows.transpose(0, 1, 3, 4, 2)
        batch = max(1, MATCH_CHUNK_PIXELS // (tw * th))
        best, point = -1, 0
        for start in range(0, rows * cols, batch):
            indices = np.arange(start, min(start + batch, rows * cols))
            candidates = windows[indices // cols, indices % cols]
            equal = np.all(candidates == template, axis=3)
            scores = np.count_nonzero(equal & mask, axis=(1, 2))
            offset = int(np.argmax(scores))
            matches = int(scores[offset])
            if matches > best:
                best, point = matches, start + offset
            if best == count:
                break
        return {"score": best * 10000 // count, "x": x + point % cols, "y": y + point // cols}

    def call(self, functions, name, args):
        require(isinstance(name, str) and name in functions and isinstance(args, (tuple, list)),
                "Undeclared host call")
        self.calls += 1
        require(self.calls <= CALLS, "Host call budget exhausted")
        return getattr(self, name)(*args)
