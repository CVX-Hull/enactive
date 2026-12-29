"""Read-only discovery and caching of evaluation stores and run directories.

`Catalog` scans `<root>/<session>/<core>-<binding>-<version>.sqlite3` files read-only, keeps the newest binding
version per session, resolves each session to its run directory (the store's recorded path, else a scan of the
`--runs` directories and the live run) and caches one digest per store state (size and modification time of the
file and its WAL). Nothing here writes.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
import re
import sqlite3
import threading
from typing import Any

from harness.contracts import SPECTATOR_VIEW as API
from harness.evaluation.core.records import (CORE_VERSION, EvaluationError, open_readonly, read_metadata, read_metrics, read_run_facts)
from harness.evaluation.core.sources import MANIFEST_SCHEMA, read_json_file, read_json_lines, read_manifest

#: Bounds shared by the projections: a text is cut and says so, an identifier is whole or absent, a list states its omissions.
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
TEXT_LIMIT = 1024
ID_LIMIT = 512
LIST_LIMIT = 100
DATA_DIR = Path(__file__).resolve().parents[2] / 'data' / 'evaluation'

# Withhold absolute filesystem paths in producer diagnostics and free-text fields.
# Covers file:// URIs, known double-slash roots (not URL schemes like https://home/...),
# UNC paths (\\server\share\...), key-prefixed `:/path` or `=/path`, POSIX (including interior commas),
# and Windows drive paths. Space-containing path tails remain a documented limitation to avoid swallowing prose.
HOST_PATH = re.compile(
    r"""(?:file://(?:[^\s'"\x60;)}\]<>]*[^\s'"\x60,;)}\]<>])?"""
    r"""|(?<![\w:/])//(?:Users|home|private|var|tmp|opt|Volumes|Library|System|etc|usr)/(?:[^\s'"\x60;)}\]<>]*[^\s'"\x60,;)}\]<>])?"""
    r"""|(?<!\\)\\\\[A-Za-z0-9._-]+\\[^\s'"\x60;)}\]<>]*[^\s'"\x60,;)}\]<>]"""
    r"""|(?<![\w/])(?:(?<=[:=])/|(?<!:)/)(?![/\s])(?:[^\s'"\x60;)}\]<>]*[^\s'"\x60,;)}\]<>])?"""
    r"""|(?<![\w:/])[A-Za-z]:[\\/](?:[^\s'"\x60;)}\]<>]*[^\s'"\x60,;)}\]<>])?)"""
)
PATH_PLACEHOLDER = '[path withheld]'


def public(value):
    if isinstance(value, dict):
        return {HOST_PATH.sub(PATH_PLACEHOLDER, key) if isinstance(key, str) else key: public(item)
                for key, item in value.items()
                if key != 'record' or not isinstance(item, str) or not any(c in item for c in ('/', chr(92)))}
    if isinstance(value, (list, tuple)):
        return [public(item) for item in value]
    if isinstance(value, str):
        return HOST_PATH.sub(PATH_PLACEHOLDER, value)
    return value


def clip_public(value: str, limit: int) -> str:
    """Scrub host paths and clip to `limit` without emitting a truncated placeholder."""
    scrubbed = public(value)
    if len(scrubbed) <= limit:
        return scrubbed
    clipped = scrubbed[:limit]
    tail = clipped.rfind('[')
    if tail != -1 and tail + len(PATH_PLACEHOLDER) > len(clipped) and scrubbed.startswith(PATH_PLACEHOLDER, tail):
        return clipped[:tail].rstrip()
    return clipped


class ViewError(Exception):
    def __init__(self, status: int, code: str, detail: str = '') -> None:
        super().__init__(code)
        self.status, self.code, self.detail = status, code, detail


@dataclass
class RunInfo:
    session: str
    run: str
    path: Path
    run_dir: Path | None
    meta: dict
    facts: dict
    metrics: dict[tuple[str, str], Any]
    decisions: int
    dollars: float

    @property
    def state(self) -> str:
        return self.meta.get('state', 'final')

    @property
    def labels(self) -> dict:
        return self.facts.get('labels') or {}

    def metric(self, name: str, key: str = '') -> Any:
        row = self.metrics.get((name, key))
        return None if row is None else row.value

    @property
    def survival(self) -> dict | None:
        value = self.metric('survival.game_hours')
        return value if isinstance(value, dict) else None

    @property
    def lost(self) -> bool:
        return bool(self.metric('run.lost'))


def stamp(path: Path) -> tuple:
    """The record's and its write-ahead log's (mtime, size). A symlinked record is stamped by its target,
    whose directory holds the `-wal` SQLite writes, so a commit through the link changes the stamp."""
    parts = []
    target = Path(path).resolve()
    for suffix in ('', '-wal'):
        try:
            status = Path(str(target) + suffix).stat()
            parts.append((status.st_mtime_ns, status.st_size))
        except OSError:
            parts.append(None)
    return tuple(parts)


class Catalog:
    def __init__(self, root: Path, runs_dirs: tuple[Path, ...] = (), live_run: Path | None = None,
                 data_dir: Path = DATA_DIR) -> None:
        self.root = Path(root)
        self.runs_dirs = tuple(Path(p) for p in runs_dirs)
        self.live_run = Path(live_run) if live_run is not None else None
        self.data_dir = Path(data_dir)
        self._cache: dict[Path, tuple[tuple, RunInfo | str]] = {}
        self._dirs: dict[str, Path] = {}
        self._lock = threading.Lock()
        self._scan_lock = threading.Lock()
        self._skipped_non_current = 0

    # Discovery -----------------------------------------------------------------------------------

    def _directories(self) -> dict[str, Path]:
        found: dict[str, Path] = {}
        candidates = [self.live_run] if self.live_run is not None else []
        for directory in self.runs_dirs:
            try:
                if directory.is_dir():
                    candidates.extend(sorted(p for p in directory.iterdir() if p.is_dir()))
            except OSError:
                continue
        for candidate in candidates:
            for package in (candidate, candidate / 'run'):
                if not (package / 'manifest.json').is_file():
                    continue
                try:
                    session = read_manifest(package).get('session')
                except (OSError, EvaluationError):
                    continue
                if isinstance(session, str):
                    found.setdefault(session, package)
        return found

    @staticmethod
    def _package_for_session(directory: Path, session: str) -> Path | None:
        """Return the exact package directory (`directory` or `directory / 'run'`) whose manifest names `session`."""
        for package in (directory, directory / 'run'):
            try:
                if not (package / 'manifest.json').is_file():
                    continue
                if read_manifest(package).get('session') == session:
                    return package
            except (OSError, EvaluationError):
                continue
        return None

    def run_dir_for(self, session: str, meta: dict) -> Path | None:
        recorded = meta.get('run_dir')
        if isinstance(recorded, str):
            matched = self._package_for_session(Path(recorded), session)
            if matched is not None:
                return matched
        with self._lock:
            cached_dir = self._dirs.get(session)
            if cached_dir is not None and self._package_for_session(cached_dir, session) == cached_dir:
                return cached_dir
            self._dirs = self._directories()
            return self._dirs.get(session)

    def _load(self, path: Path) -> RunInfo | str | None:
        state = stamp(path)
        cached = self._cache.get(path)
        if cached is not None and cached[0] == state:
            item = cached[1]
            if isinstance(item, RunInfo):
                run_dir = self.run_dir_for(item.session, item.meta)
                if run_dir != item.run_dir:
                    item = replace(item, run_dir=run_dir)
                    self._cache[path] = (state, item)
            return item
        try:
            connection = open_readonly(path)
        except (EvaluationError, sqlite3.Error, OSError):
            return None
        try:
            meta = read_metadata(connection)
            session = meta.get('session')
            if not isinstance(session, str):
                return None
            if meta.get('core_version') != CORE_VERSION:
                self._cache[path] = (state, session)
                return session
            facts = read_run_facts(connection)
            if facts.get('manifest_schema') != MANIFEST_SCHEMA:
                self._cache[path] = (state, session)
                return session
            metrics = read_metrics(connection)
            decisions, dollars = connection.execute('SELECT MAX(decision), MAX(dollars) FROM steps').fetchone()
            spend = connection.execute('SELECT SUM(dollars) FROM requests').fetchone()[0]
        except (EvaluationError, sqlite3.Error, ValueError, RecursionError):
            return None
        finally:
            connection.close()
        info = RunInfo(session, str(meta.get('run') or session), path, self.run_dir_for(session, meta), meta, facts, metrics,
            decisions or 0, float(spend if spend is not None else dollars or 0.0))
        self._cache[path] = (state, info)
        return info

    def runs(self) -> list[RunInfo]:
        """One entry per session: the newest binding version's store, sorted by run name."""
        with self._scan_lock:
            newest: dict[str, RunInfo] = {}
            current, non_current = set(), set()
            paths = sorted(self.root.glob('*/*.sqlite3')) if self.root.is_dir() else []
            self._cache = {path: self._cache[path] for path in paths if path in self._cache}
            for path in paths:
                info = self._load(path)
                if isinstance(info, str):
                    non_current.add(info)
                elif info is not None:
                    current.add(info.session)
                    best = newest.get(info.session)
                    if best is None or info.meta.get('binding_version', 0) >= best.meta.get('binding_version', 0):
                        newest[info.session] = info
            self._skipped_non_current = len(non_current - current)
            return sorted(newest.values(), key=lambda i: (i.run, i.session))

    def skipped_non_current(self) -> int:
        """The number of sessions with only non-current stores at the last scan."""
        with self._scan_lock:
            return self._skipped_non_current

    def find(self, identifier: str) -> RunInfo:
        """A run by session ID, or by its run directory name."""
        runs = self.runs()
        for info in runs:
            if info.session == identifier:
                return info
        for info in runs:
            if info.run == identifier:
                return info
        raise ViewError(404, 'unknown_run', identifier)

    def connect(self, info: RunInfo) -> sqlite3.Connection:
        try:
            return open_readonly(info.path)
        except (EvaluationError, sqlite3.Error) as exc:
            raise ViewError(503, 'record_unavailable') from exc

    def need_run_dir(self, info: RunInfo) -> Path:
        if info.run_dir is None:
            raise ViewError(404, 'run_directory_unavailable', info.run)
        return info.run_dir

    # Human-authored data -------------------------------------------------------------------------

    def data_json(self, name: str, default: Any) -> Any:
        path = self.data_dir / name
        if not path.is_file():
            return default
        try:
            return read_json_file(path)
        except EvaluationError as exc:
            raise ViewError(500, 'bad_data_file', f'{name}: {exc}') from exc

    def labels(self) -> list[dict]:
        path = self.data_dir / 'labels.jsonl'
        if not path.is_file():
            return []
        try:
            return read_json_lines(path)
        except EvaluationError as exc:
            raise ViewError(500, 'bad_data_file', f'labels.jsonl: {exc}') from exc

    def taxonomy(self) -> dict:
        return self.data_json('taxonomy.json', dict(version=1, codes=[]))

    def changes(self) -> list[dict]:
        return self.data_json('changes.json', [])

    def validation(self) -> dict:
        return self.data_json('reader-validation.json', {})
