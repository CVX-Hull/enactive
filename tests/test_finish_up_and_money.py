"""Tests for shared `harness.finish_up` and `harness.money` primitives."""
from __future__ import annotations

from decimal import Decimal
import json
from pathlib import Path
import pytest

from harness.finish_up import (
    CAUSE_DISK_PRESSURE,
    CAUSE_SPEND_RESERVE,
    FINISH_UP_REQUEST,
    FINISH_UP_SCHEMA,
    finish_up_requested,
    read_finish_up_request,
    request_finish_up,
)
from harness.money import format_usd, is_canonical_usd, parse_provider_usd, parse_usd

SESSION = 'a' * 32


def test_finish_up_first_cause_wins_and_cleans_temps(tmp_path: Path) -> None:
    assert not finish_up_requested(tmp_path, SESSION)
    first_id = request_finish_up(
        tmp_path, SESSION, CAUSE_SPEND_RESERVE, 1000.0, 1120.0, reason='Reserve reached'
    )
    second_id = request_finish_up(
        tmp_path, SESSION, CAUSE_DISK_PRESSURE, 1005.0, 1100.0, reason='Disk pressure'
    )
    assert second_id == first_id
    record = read_finish_up_request(tmp_path, SESSION)
    assert record is not None
    assert record['schema'] == FINISH_UP_SCHEMA
    assert record['finish_up_id'] == first_id
    assert record['cause'] == CAUSE_SPEND_RESERVE
    assert record['observed_at'] == 1000.0
    assert record['hard_deadline'] == 1120.0
    assert record['reason'] == 'Reserve reached'
    assert finish_up_requested(tmp_path, SESSION)
    assert not list(tmp_path.glob(f'.{FINISH_UP_REQUEST}.*'))


def test_losing_finish_up_writer_flushes_the_winners_link_before_returning(tmp_path, monkeypatch):
    from harness import finish_up

    fsync = finish_up.sync_directory
    trace = []

    def interleave(directory):
        if not trace:
            trace.append('winner linked')
            loser = request_finish_up(directory, SESSION, CAUSE_DISK_PRESSURE, 1001.0)
            assert trace[-1] == 'directory durable'
            trace.append(('loser returned', loser))
        fsync(directory)
        trace.append('directory durable')

    monkeypatch.setattr(finish_up, 'sync_directory', interleave)
    winner = request_finish_up(tmp_path, SESSION, CAUSE_SPEND_RESERVE, 1000.0)
    assert trace == ['winner linked', 'directory durable', ('loser returned', winner), 'directory durable']


def test_finish_up_rejects_mismatched_session_or_symlink(tmp_path: Path) -> None:
    request_finish_up(tmp_path, SESSION, CAUSE_SPEND_RESERVE, 1000.0, None)
    with pytest.raises(ValueError, match='session mismatch'):
        read_finish_up_request(tmp_path, 'b' * 32)

    target = tmp_path / 'other.json'
    target.write_text(json.dumps({}))
    sym_dir = tmp_path / 'sym'
    sym_dir.mkdir()
    (sym_dir / FINISH_UP_REQUEST).symlink_to(target)
    with pytest.raises(ValueError, match='symlink'):
        read_finish_up_request(sym_dir, SESSION)


@pytest.mark.parametrize('valid,expected', [
    ('0', Decimal('0')),
    ('0.025', Decimal('0.025')),
    ('10', Decimal('10')),
    ('12.5', Decimal('12.5')),
    ('0.0000001', Decimal('0.0000001')),
])
def test_canonical_usd_valid(valid: str, expected: Decimal) -> None:
    assert is_canonical_usd(valid)
    assert parse_usd(valid) == expected
    assert format_usd(expected) == valid


@pytest.mark.parametrize('invalid', [
    '0\n', '10\n', '\n0', '01', '00', '1.0', '0.0', '1.20', '+1', '-1', '1e-3', '1E3', '.5', '1.', '', 0, 1.5, True, None,
])
def test_canonical_usd_rejected(invalid: object) -> None:
    assert not is_canonical_usd(invalid)
    with pytest.raises(ValueError):
        parse_usd(invalid)


def test_format_and_provider_usd() -> None:
    assert format_usd(Decimal('0.000')) == '0'
    assert format_usd(Decimal('-0')) == '0'
    assert format_usd(Decimal('1E-7')) == '0.0000001'
    assert format_usd(Decimal('1E+3')) == '1000'
    assert format_usd(0) == '0'
    with pytest.raises(ValueError):
        format_usd(0.5)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        format_usd(Decimal('-0.01'))
    assert parse_provider_usd(0.025) == Decimal('0.025')
    assert parse_provider_usd('1e-5') == Decimal('0.00001')
    assert format_usd(parse_provider_usd('1e-5')) == '0.00001'
    with pytest.raises(ValueError):
        parse_provider_usd('0\n')
    with pytest.raises(ValueError):
        parse_provider_usd(float('nan'))
