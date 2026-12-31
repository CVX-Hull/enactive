"""Read-only sealed-evidence adapter backed by current and legacy readers."""

from __future__ import annotations

import json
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


def historical_quote_sources(
    session_dir: str | Path,
    *,
    session_label: str,
    index: Path | None = None,
) -> dict[str, str]:
    """Extract verified contestant quote texts from sealed session logs and commits."""
    require(isinstance(session_label, str) and bool(session_label.strip()),
            "session_label must be non-empty")
    directory = Path(session_dir).resolve()
    load_historical_session(directory, index=index)
    quotes: dict[str, str] = {}
    ambiguous_short: set[str] = set()

    actors_dir = directory / "actors"
    require(not actors_dir.is_symlink(), f"actors directory cannot be a symlink: {actors_dir}")
    if actors_dir.is_dir():
        require(actors_dir.resolve().is_relative_to(directory),
                f"actors directory escapes session root {directory}")
        for actor_dir in sorted(actors_dir.iterdir()):
            require(not actor_dir.is_symlink(), f"actor directory cannot be a symlink: {actor_dir}")
            if not actor_dir.is_dir():
                continue
            require(actor_dir.resolve().is_relative_to(directory),
                    f"actor directory escapes session root {directory}")
            host_log = actor_dir / "host.jsonl"
            require(not host_log.is_symlink(), f"host log cannot be a symlink: {host_log}")
            if not host_log.is_file():
                continue
            verified_log = resolve_contained_path(host_log, directory)
            try:
                lines = verified_log.read_text(encoding="utf-8").splitlines()
            except OSError as exc:
                raise ContractError(f"cannot read host log {verified_log}: {exc}") from exc
            for line in lines:
                if not line.strip():
                    continue
                try:
                    event = json.loads(line)
                except ValueError as exc:
                    raise ContractError(f"invalid JSON in host log {verified_log}: {exc}") from exc
                if not isinstance(event, dict) or event.get("type") != "tool-start":
                    continue
                args = event.get("arguments")
                if not isinstance(args, dict):
                    continue
                intent = args.get("intent")
                if not (isinstance(intent, str) and intent.strip()):
                    continue
                req_id = event.get("request_id")
                call_id = event.get("tool_call_id")
                if not (isinstance(req_id, str) and req_id.strip()):
                    continue
                if isinstance(call_id, str) and call_id.strip():
                    full_key = f"intent:{session_label}:{req_id}:{call_id}"
                    quotes[full_key] = intent
                short_key = f"intent:{session_label}:{req_id}"
                if short_key in ambiguous_short:
                    continue
                if short_key in quotes and quotes[short_key] != intent:
                    ambiguous_short.add(short_key)
                    del quotes[short_key]
                else:
                    quotes[short_key] = intent

    commits_dir = directory / "working-state-commits"
    require(not commits_dir.is_symlink(), f"working-state-commits cannot be a symlink: {commits_dir}")
    if commits_dir.is_dir():
        require(commits_dir.resolve().is_relative_to(directory),
                f"working-state-commits escapes session root {directory}")
        for child in sorted(commits_dir.iterdir()):
            match = _COMMIT_FILE.fullmatch(child.name)
            if match is None:
                continue
            require(not child.is_symlink(), f"commit record cannot be a symlink: {child}")
            verified_commit = resolve_contained_path(child, directory)
            try:
                doc = read_document(verified_commit)
            except (OSError, ValueError) as exc:
                raise ContractError(f"cannot read commit record {verified_commit}: {exc}") from exc
            if not isinstance(doc, dict) or not isinstance(doc.get("state"), dict):
                continue
            state = doc["state"]
            ver = f"v{match.group(1)}"
            for field in ("aim", "situation"):
                value = state.get(field)
                if isinstance(value, str) and value.strip():
                    quotes[f"commit:{session_label}:{ver}:{field}"] = value
            items = state.get("items")
            if isinstance(items, list):
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    item_id = item.get("id")
                    text = item.get("text")
                    if (isinstance(item_id, str) and item_id.strip()
                            and isinstance(text, str) and text.strip()):
                        quotes[f"commit:{session_label}:{ver}:{item_id}"] = text
    return quotes
