"""Tests for shared `harness.watch_terminal` contract validators."""
from __future__ import annotations

from pathlib import Path
import pytest

from harness.jsonio import canonical, file_sha256
from harness.watch_terminal import (
    MAX_SAFE_INT,
    OPERATIONAL_NOTES_HEAD_SCHEMA,
    PAUSE_REQUESTED_FILE,
    RECEIPT_FILE,
    RECEIPT_SCHEMA,
    WATCH_START_SCHEMA,
    WATCH_TERMINAL_FILE,
    WATCH_TERMINAL_SCHEMA,
    actor_id_ordinal,
    read_watch_start,
    validate_operational_notes_head,
    validate_sighting_order,
    validate_watch_terminal,
    verify_watch_terminal_on_disk,
    write_watch_start_atomic,
)

SESSION = '1' * 32
CLAIM = '2' * 32
MANIFEST_SHA = '3' * 64
COMMIT = '4' * 40


def _write_json(path: Path, payload: dict) -> str:
    path.write_text(canonical(payload, sort_keys=True) + '\n', encoding='utf-8')
    return file_sha256(path)


def test_watch_start_atomic_roundtrip(tmp_path: Path) -> None:
    payload = {
        'schema': WATCH_START_SCHEMA,
        'session': SESSION,
        'claim_id': CLAIM,
        'manifest_sha256': MANIFEST_SHA,
        'viewer_port': 8765,
        'source_commit': COMMIT,
    }
    write_watch_start_atomic(tmp_path, payload)
    loaded = read_watch_start(
        tmp_path,
        expected_session=SESSION,
        expected_claim_id=CLAIM,
        expected_manifest_sha256=MANIFEST_SHA,
    )
    assert loaded == payload


def test_watch_terminal_outcomes_and_marker_absence(tmp_path: Path) -> None:
    manifest_sha = _write_json(tmp_path / 'manifest.json', {'session': SESSION})
    receipt_sha = _write_json(tmp_path / RECEIPT_FILE, {
        'schema': RECEIPT_SCHEMA,
        'session': SESSION,
        'manifest_sha256': manifest_sha,
        'outcome': 'completed',
        'driver_ref': {'actor_count': 2},
    })
    terminal = {
        'schema': WATCH_TERMINAL_SCHEMA,
        'session': SESSION,
        'claim_id': CLAIM,
        'manifest_sha256': manifest_sha,
        'outcome': 'completed',
        'ended_at': 1700000000.5,
        'receipt_sha256': receipt_sha,
        'receipt_ref': RECEIPT_FILE,
        'pause_requested': False,
        'reason': None,
    }
    _write_json(tmp_path / WATCH_TERMINAL_FILE, terminal)
    verified, receipt = verify_watch_terminal_on_disk(
        tmp_path, expected_session=SESSION, expected_claim_id=CLAIM, expected_manifest_sha256=manifest_sha
    )
    assert verified['outcome'] == 'completed'
    assert receipt is not None

    # Presence of pause-requested.json invalidates every non-Pause outcome.
    (tmp_path / PAUSE_REQUESTED_FILE).write_text('{}\n', encoding='utf-8')
    with pytest.raises(ValueError, match='pause-requested.json'):
        verify_watch_terminal_on_disk(tmp_path)

    # Paused outcome accepts planned-outcome receipt sealed before Pause won during drain.
    paused = dict(terminal, outcome='paused', pause_requested=True, reason='Operator paused during drain')
    _write_json(tmp_path / WATCH_TERMINAL_FILE, paused)
    verified_paused, receipt_paused = verify_watch_terminal_on_disk(tmp_path)
    assert verified_paused['outcome'] == 'paused'
    assert verified_paused['reason'] == 'Operator paused during drain'
    assert receipt_paused is not None


def test_watch_terminal_pre_store_and_paired_receipt_rules(tmp_path: Path) -> None:
    manifest_sha = _write_json(tmp_path / 'manifest.json', {'session': SESSION})
    pre_actor = {
        'schema': WATCH_TERMINAL_SCHEMA,
        'session': SESSION,
        'claim_id': CLAIM,
        'manifest_sha256': manifest_sha,
        'outcome': 'failed_pre_actor',
        'ended_at': 1700000001.0,
        'receipt_sha256': None,
        'receipt_ref': None,
        'pause_requested': False,
        'reason': 'supervisor-crashed-pre-spawn',
    }
    _write_json(tmp_path / WATCH_TERMINAL_FILE, pre_actor)
    verified, receipt = verify_watch_terminal_on_disk(tmp_path)
    assert verified['outcome'] == 'failed_pre_actor'
    assert receipt is None

    # Mixed receipt_sha256 / receipt_ref rejected.
    with pytest.raises(ValueError, match='strictly paired'):
        validate_watch_terminal(dict(pre_actor, receipt_sha256='a' * 64, receipt_ref=None))

    # failed_pre_actor rejected if an actor dir exists.
    (tmp_path / 'actors' / 'actor-1').mkdir(parents=True)
    with pytest.raises(ValueError, match='actor directories exist'):
        verify_watch_terminal_on_disk(tmp_path)


def test_sighting_order_and_actor_ordinal_and_notes_head() -> None:
    assert actor_id_ordinal('actor-1') == 1
    assert actor_id_ordinal('actor-10') == 10
    for bad in ('actor-0', 'actor-01', '001', 'actor-1.0', ''):
        with pytest.raises(ValueError):
            actor_id_ordinal(bad)

    assert validate_sighting_order([1, 10, 42]) == [1, 10, 42]
    assert [1, 10, 1] > [1, 2, 999]
    for bad in ([1.0, 2, 3], [1, 1.0000000000000001, 3], [1, 2, MAX_SAFE_INT + 1], [0, 1, 1], [True, 1, 1], [1, 2]):
        with pytest.raises(ValueError):
            validate_sighting_order(bad)

    head = {
        'schema': OPERATIONAL_NOTES_HEAD_SCHEMA,
        'lineage_key': 'main-run',
        'session_id': SESSION,
        'claim_id': CLAIM,
        'parent_checkpoint_sha256': 'a' * 64,
        'notes_sha256': 'b' * 64,
        'notes_cursor': 128,
        'pinned_inputs_sha256': 'c' * 64,
    }
    assert validate_operational_notes_head(head) == head
