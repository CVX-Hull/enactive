"""Incremental evaluation of the live run into its `live` store, about once a second.

This is the viewer's only write: the live run's own `live` evaluation store under the evaluation root. A
`final` store of the same versions is never touched (the viewer serves it read-only and stops live
evaluation), and the live run directory is only read. A pass that
fails is recorded in `status` and retried on the next tick; it never stops the viewer.
"""
from __future__ import annotations

from pathlib import Path
import threading
import time
from typing import Any

from harness.evaluation.core.pipeline import evaluate
from harness.evaluation.core.records import (CORE_VERSION, EvaluationError, RecordIncompatible, open_readonly,
                                             read_metadata, record_path)
from harness.evaluation.core.sources import read_manifest


class LiveEvaluator:
    def __init__(self, run_dir: Path, root: Path, binding: Any, interval: float = 1.0) -> None:
        self.run_dir, self.root, self.binding, self.interval = Path(run_dir), Path(root), binding, interval
        self.status: dict = dict(running=False, passes=0, error=None, last_pass_wall=None, last_seq=None, finished=False)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def session(self) -> str | None:
        try:
            value = read_manifest(self.run_dir).get('session')
        except (OSError, EvaluationError):
            return None
        return value if isinstance(value, str) else None

    def record(self) -> Path | None:
        session = self.session()
        return None if session is None else record_path(self.root, session, self.binding.binding_id, self.binding.binding_version)

    @staticmethod
    def recorded(path: Path) -> tuple[str | None, int | None]:
        """`(state, last_seq)` of the record at `path`, `(None, None)` when there is none or it is not a current
        record (`RecordIncompatible`: it cannot be continued, so a full pass replaces it). Any other failure to read
        it is raised: it says nothing about the record, which is kept."""
        if not path.is_file():
            return None, None
        try:
            connection = open_readonly(path)
        except RecordIncompatible:
            return None, None
        try:
            metadata = read_metadata(connection)
        finally:
            connection.close()
        if metadata.get('core_version') != CORE_VERSION:
            return None, None
        state = metadata.get('state')
        return (state, metadata.get('last_seq')) if state in ('live', 'final') else (None, None)

    def step(self) -> None:
        """One pass: a full live pass when there is no record (or one no pass can continue), else incremental.

        A failed incremental pass (a source that could not be read just now, a derivation error, a timeout) leaves
        the record and both of its committed cursors as they were; the next tick continues from them. Readings of
        frames evicted since they were recorded are only in the record, so it is never rebuilt for such a failure."""
        path = self.record()
        if path is None:
            raise EvaluationError(f'{self.run_dir}: no manifest with a session yet')
        state, last = self.recorded(path)
        if state == 'final':
            self.status.update(finished=True, error=None)
            self._stop.set()
            return
        if state == 'live':
            evaluate(self.run_dir, self.binding, self.root, after_seq=last, state='live')
        else:
            evaluate(self.run_dir, self.binding, self.root, state='live', replace=True)
        self.status.update(last_seq=self.recorded(path)[1])

    def tick(self) -> None:
        try:
            self.step()
            self.status.update(error=None, passes=self.status['passes'] + 1, last_pass_wall=time.time())
        except Exception as exc:  # a failed pass is retried; the viewer keeps serving what is recorded
            self.status.update(error=f'{type(exc).__name__}: {exc}')

    def _run(self) -> None:
        while not self._stop.is_set():
            self.tick()
            self._stop.wait(self.interval)
        self.status.update(running=False)

    def start(self) -> None:
        self.status.update(running=True)
        self._thread = threading.Thread(target=self._run, name='live-evaluator', daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=10)
