"""Read-only sealed-evidence adapter backed by current and legacy readers."""

from __future__ import annotations

import errno
import hashlib
import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path
import re

from harness.evaluation.core import sources as current_sources
from harness.evaluation.core.records import EvaluationError
from harness.historical import read_historical_manifest, read_historical_run

from .schema import ContractError, local_path, read_document, require, sha256

_SHA256 = re.compile(r"[0-9a-f]{64}\Z")


@dataclass(frozen=True)
class SessionOperations:
    """Minimal read-only view of settled operations for a current-contract session."""

    session: str
    operations: tuple[current_sources.Operation, ...]


def resolve_contained_path(raw_path: str | Path, root: str | Path) -> Path:
    """Resolve a local file path and enforce strict containment inside ``root``."""
    try:
        return Path(local_path(str(raw_path), root, contain=True))
    except OSError as exc:
        raise ContractError(f"cannot resolve file {raw_path}: {exc}") from exc


def verify_receipt_file(
    raw_path: str | Path,
    root: str | Path,
    expected_sha256: str | None = None,
) -> dict[str, str]:
    """Validate containment and digest of a local sealed evidence or asset file."""
    try:
        resolved = resolve_contained_path(raw_path, root)
    except OSError as exc:
        raise ContractError(f"cannot resolve receipt file {raw_path}: {exc}") from exc
    if expected_sha256 is not None:
        require(
            isinstance(expected_sha256, str) and bool(_SHA256.fullmatch(expected_sha256)),
            f"invalid SHA-256 digest for {resolved}",
        )
    try:
        actual = sha256(resolved)
    except OSError as exc:
        raise ContractError(f"cannot read receipt file {resolved}: {exc}") from exc
    if expected_sha256 is not None:
        require(actual == expected_sha256, f"SHA-256 mismatch for {resolved}")
    return {"path": str(resolved), "sha256": actual}


def load_ref_index(path: str | Path, *, root: str | Path | None = None) -> dict[str, dict]:
    """Load a sealed reference index mapping reference IDs to records."""
    try:
        source = resolve_contained_path(path, root) if root is not None else Path(local_path(str(path), "."))
        document = read_document(source)
    except OSError as exc:
        raise ContractError(f"cannot read ref_index {path}: {exc}") from exc
    require(isinstance(document, dict) and isinstance(document.get("references"), dict),
            "ref_index must be an object with a references map")
    return document["references"]


def index_operations(references: dict[str, dict]) -> dict[tuple[str, str], tuple[str, dict]]:
    """Index ``op:`` records by ``(session_label, capture_suffix)``."""
    indexed: dict[tuple[str, str], tuple[str, dict]] = {}
    for ref, record in references.items():
        if not isinstance(ref, str) or not ref.startswith("op:") or not isinstance(record, dict):
            continue
        source_id = record.get("observed_source_id")
        if not isinstance(source_id, str) or "-" not in source_id:
            continue
        parts = ref.split(":")
        if len(parts) < 2:
            continue
        key = (parts[1], source_id.rsplit("-", 1)[-1])
        existing = indexed.get(key)
        # Never let a bare op:<id> overwrite a session-qualified op:<session>:<id|seq> entry.
        if existing is not None and len(existing[0].split(":")) >= 3 and len(parts) == 2:
            continue
        indexed[key] = (ref, record)
    return indexed


def load_historical_session(session_dir: str | Path, *, index: Path | None = None):
    """Read a sealed session via ``harness.evaluation.core.sources`` or ``harness.historical``."""
    directory = Path(session_dir)
    manifest_path = directory / "manifest.json"
    try:
        raw_manifest = current_sources.read_json_file(manifest_path) if manifest_path.is_file() else None
        if isinstance(raw_manifest, dict) and raw_manifest.get("schema") == current_sources.MANIFEST_SCHEMA:
            manifest = current_sources.read_manifest(directory)
            closed_store, expected_settled, manifest_session = current_sources._closed_store_target(directory)
            require(
                closed_store and expected_settled is not None,
                f"current-contract session {directory} is not sealed with a verified terminal",
            )
            session, operations, _, _, _ = current_sources._operation_pages(
                directory,
                op_cursor=0,
                change_cursor=0,
                one_page=False,
                closed_store=True,
                expected_settled=expected_settled,
            )
            require(
                session == manifest["session"] and (manifest_session is None or session == manifest_session),
                f"session mismatch between manifest ({manifest['session']}) and store ({session})",
            )
            return manifest, SessionOperations(session=session, operations=tuple(operations))
        manifest = read_historical_manifest(directory, index=index)
        run_inputs = read_historical_run(directory, index=index)
    except (EvaluationError, OSError, ValueError) as exc:
        raise ContractError(f"cannot load sealed historical session {directory}: {exc}") from exc
    return manifest, run_inputs


def historical_source_receipts(
    session_dir: str | Path,
    *,
    index: Path | None = None,
) -> dict[str, dict[str, str]]:
    """Extract verified source capture receipts from an indexed sealed session."""
    directory = Path(session_dir).resolve()
    _, run_inputs = load_historical_session(directory, index=index)
    receipts: dict[str, dict[str, str]] = {}
    for operation in run_inputs.operations:
        if operation.source_id is None or operation.png is None:
            continue
        require(operation.sha256 is not None, f"missing indexed SHA-256 digest for source:{operation.source_id}")
        verified = verify_receipt_file(operation.png, directory, operation.sha256)
        ref = f"source:{operation.source_id}"
        row = {
            **verified,
            "source_id": operation.source_id,
            "operation_id": operation.operation_id,
            "actor": operation.actor,
        }
        if getattr(operation, "seq", None) is not None:
            row["seq"] = str(operation.seq)
        if ref in receipts:
            existing = receipts[ref]
            require(
                existing["path"] == row["path"]
                and existing["sha256"] == row["sha256"]
                and existing["source_id"] == row["source_id"],
                f"inconsistent receipt {ref}",
            )
        else:
            receipts[ref] = row
    return receipts


def resolve_historical_sessions(
    session_dirs: dict[str, str | Path],
    *,
    root: str | Path,
    index: Path | None = None,
) -> dict[str, dict[str, dict[str, str]]]:
    """Load and verify source receipts for each named sealed historical session."""
    base = Path(root).resolve()
    resolved: dict[str, dict[str, dict[str, str]]] = {}
    for label, raw_dir in session_dirs.items():
        require(isinstance(label, str) and bool(label.strip()), "historical session label must be non-empty")
        candidate = Path(raw_dir)
        target = candidate.resolve() if candidate.is_absolute() else (base / candidate).resolve()
        require(target.is_relative_to(base), f"historical session escapes root {base}: {raw_dir}")
        require(target.is_dir(), f"missing historical session directory {target}")
        resolved[label] = historical_source_receipts(target, index=index)
    return resolved


def lookup_session_capture(
    session_receipts: dict[str, dict[str, dict[str, str]]],
    session_label: str,
    capture_suffix: str,
) -> tuple[str, dict[str, str]]:
    """Find one verified capture receipt in a loaded historical session by suffix."""
    require(session_label in session_receipts, f"unloaded historical session {session_label!r}")
    suffix = str(capture_suffix)
    matches = [
        (ref, row)
        for ref, row in session_receipts[session_label].items()
        if row["source_id"].rsplit("-", 1)[-1] == suffix or row["source_id"] == suffix
    ]
    require(len(matches) == 1, f"expected one verified capture for ({session_label}, {suffix}), found {len(matches)}")
    return matches[0]


_COMMIT_FILE = re.compile(r"v([1-9][0-9]*)\.json\Z")
_MAX_QUOTE_FILE_BYTES = 16 * 1024 * 1024


def _open_dir_nofollow(path: Path, *, parent_fd: int | None = None, name: str | None = None) -> int | None:
    target = name if (parent_fd is not None and name is not None) else path
    try:
        if parent_fd is not None:
            return os.open(target, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
        return os.open(target, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except FileNotFoundError:
        return None
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise ContractError(f"symlink directory refused: {path}") from exc
        raise ContractError(f"cannot safely open directory {path}: {exc}") from exc


def _read_regular_nofollow(dir_fd: int, name: str, display: Path) -> bytes | None:
    fd = None
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=dir_fd)
        st = os.fstat(fd)
        require(stat.S_ISREG(st.st_mode), f"expected regular file: {display}")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(_MAX_QUOTE_FILE_BYTES + 1)
        require(len(data) <= _MAX_QUOTE_FILE_BYTES, f"file exceeds size bound: {display}")
        return data
    except FileNotFoundError:
        return None
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise ContractError(f"symlink file refused: {display}") from exc
        raise ContractError(f"cannot safely read file {display}: {exc}") from exc
    finally:
        if fd is not None:
            os.close(fd)


def _record_quote(quotes: dict[str, str], ambiguous: set[str], key: str, value: str) -> None:
    if key in ambiguous:
        return
    if key in quotes and quotes[key] != value:
        ambiguous.add(key)
        del quotes[key]
        return
    quotes[key] = value


def historical_quote_sources(
    session_dir: str | Path,
    *,
    session_label: str,
    index: Path | None = None,
) -> dict[str, str]:
    """Extract verified contestant quote texts from sealed session logs and commits."""
    require(isinstance(session_label, str) and bool(session_label.strip()),
            "session_label must be non-empty")
    require(":" not in session_label, "session_label must not contain ':'")
    directory = Path(session_dir).resolve()
    load_historical_session(directory, index=index)
    quotes: dict[str, str] = {}
    ambiguous: set[str] = set()
    recorded_commits: dict[int, str] = {}
    conflicting_ordinals: set[int] = set()

    root_fd = _open_dir_nofollow(directory)
    require(root_fd is not None, f"missing session directory: {directory}")
    try:
        actors_dir = directory / "actors"
        actors_fd = _open_dir_nofollow(actors_dir, parent_fd=root_fd, name="actors")
        if actors_fd is not None:
            try:
                try:
                    actor_names = sorted(os.listdir(actors_fd))
                except OSError as exc:
                    raise ContractError(f"cannot list actors directory {actors_dir}: {exc}") from exc
                for actor_name in actor_names:
                    actor_path = actors_dir / actor_name
                    try:
                        entry_st = os.lstat(actor_name, dir_fd=actors_fd)
                    except OSError as exc:
                        raise ContractError(f"cannot inspect actor entry {actor_path}: {exc}") from exc
                    if stat.S_ISLNK(entry_st.st_mode):
                        raise ContractError(f"actor directory cannot be a symlink: {actor_path}")
                    if not stat.S_ISDIR(entry_st.st_mode):
                        continue
                    actor_fd = _open_dir_nofollow(actor_path, parent_fd=actors_fd, name=actor_name)
                    if actor_fd is None:
                        continue
                    try:
                        log_path = actor_path / "host.jsonl"
                        raw_log = _read_regular_nofollow(actor_fd, "host.jsonl", log_path)
                        if raw_log is None:
                            continue
                        try:
                            text_lines = raw_log.decode("utf-8").splitlines()
                        except UnicodeDecodeError as exc:
                            raise ContractError(f"invalid UTF-8 in host log {log_path}: {exc}") from exc
                        for line in text_lines:
                            if not line.strip():
                                continue
                            try:
                                event = json.loads(line)
                            except json.JSONDecodeError as exc:
                                raise ContractError(f"invalid JSON in host log {log_path}: {exc}") from exc
                            if not isinstance(event, dict):
                                continue
                            ev_type = event.get("type")
                            if ev_type == "working-state-commit":
                                ordinal = event.get("ordinal")
                                commit_sha = event.get("commit_sha256")
                                if (type(ordinal) is int and ordinal >= 1
                                        and isinstance(commit_sha, str) and _SHA256.fullmatch(commit_sha)):
                                    if ordinal in conflicting_ordinals:
                                        continue
                                    if ordinal in recorded_commits and recorded_commits[ordinal] != commit_sha:
                                        conflicting_ordinals.add(ordinal)
                                        del recorded_commits[ordinal]
                                    else:
                                        recorded_commits[ordinal] = commit_sha
                                continue
                            if ev_type != "tool-start":
                                continue
                            args = event.get("arguments")
                            if not isinstance(args, dict):
                                continue
                            intent = args.get("intent")
                            if not (isinstance(intent, str) and intent.strip()):
                                continue
                            req_id = event.get("request_id")
                            call_id = event.get("tool_call_id")
                            if not (isinstance(req_id, str) and req_id.strip()) or ":" in req_id:
                                continue
                            if isinstance(call_id, str) and call_id.strip():
                                if ":" in call_id:
                                    continue
                                full_key = f"intent:{session_label}:{req_id}:{call_id}"
                                _record_quote(quotes, ambiguous, full_key, intent)
                            short_key = f"intent:{session_label}:{req_id}"
                            _record_quote(quotes, ambiguous, short_key, intent)
                    finally:
                        os.close(actor_fd)
            finally:
                os.close(actors_fd)

        commits_dir = directory / "working-state-commits"
        commits_fd = _open_dir_nofollow(commits_dir, parent_fd=root_fd, name="working-state-commits")
        if commits_fd is not None:
            try:
                try:
                    commit_names = sorted(os.listdir(commits_fd))
                except OSError as exc:
                    raise ContractError(f"cannot list commits directory {commits_dir}: {exc}") from exc
                for name in commit_names:
                    match = _COMMIT_FILE.fullmatch(name)
                    if match is None:
                        continue
                    ordinal = int(match.group(1))
                    commit_path = commits_dir / name
                    raw_commit = _read_regular_nofollow(commits_fd, name, commit_path)
                    if raw_commit is None:
                        continue
                    raw_sha = hashlib.sha256(raw_commit).hexdigest()
                    expected_sha = recorded_commits.get(ordinal)
                    if expected_sha is None or raw_sha != expected_sha:
                        continue
                    try:
                        doc = json.loads(raw_commit.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                        raise ContractError(f"cannot parse commit record {commit_path}: {exc}") from exc
                    if not isinstance(doc, dict) or not isinstance(doc.get("state"), dict):
                        continue
                    state = doc["state"]
                    ver = f"v{match.group(1)}"
                    for field in ("aim", "situation"):
                        value = state.get(field)
                        if isinstance(value, str) and value.strip():
                            _record_quote(quotes, ambiguous, f"commit:{session_label}:{ver}:{field}", value)
                    items = state.get("items")
                    if isinstance(items, list):
                        for item in items:
                            if not isinstance(item, dict):
                                continue
                            item_id = item.get("id")
                            text = item.get("text")
                            if (isinstance(item_id, str) and item_id.strip() and ":" not in item_id
                                    and isinstance(text, str) and text.strip()):
                                _record_quote(quotes, ambiguous, f"commit:{session_label}:{ver}:item:{item_id}", text)
                                if item_id not in {"aim", "situation"}:
                                    _record_quote(quotes, ambiguous, f"commit:{session_label}:{ver}:{item_id}", text)
            finally:
                os.close(commits_fd)
    finally:
        os.close(root_fd)
    return quotes
