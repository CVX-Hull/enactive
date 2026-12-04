"""Player reserve uses the adapter-validated maximum endpoint rates."""
from decimal import Decimal
import json

import pytest

from tools.campaign_package import unpriced_request_usd


@pytest.mark.parametrize("context, output, expected", [(1000, 100, "0.0047"), (2000, 200, "0.0094")],
    ids=["small-window", "large-window"])
def test_unpriced_request_bound_uses_per_category_maximum_rates(context, output, expected):
    route = dict(
        endpoint_costs={
            "primary": dict(input=2, output=7, cacheRead=0.1, cacheWrite=0),
            "secondary": dict(input=1, output=3, cacheRead=0, cacheWrite=4),
        },
        model=dict(contextWindow=context, maxTokens=output,
            cost=dict(input=2, output=7, cacheRead=0.1, cacheWrite=4)),
    )
    bound = unpriced_request_usd(route)
    assert bound == Decimal(expected)
    for costs in route["endpoint_costs"].values():
        assert bound > unpriced_request_usd(dict(model=dict(route["model"], cost=costs)))


def test_preflight_refuses_a_missing_frozen_resume_fingerprint(tmp_path):
    from unittest.mock import patch

    from harness.computer.protocol import ControlError
    from tests.test_campaign_run import git, package
    from tools import campaign_package
    from tools.campaign_resume import EXPECTED_FINGERPRINT

    directory, profile = package(tmp_path)
    fingerprint = directory / EXPECTED_FINGERPRINT
    profile['initial_files'][str(fingerprint)] = 'e' * 64
    (directory / 'manifest.json').write_text(json.dumps(profile))
    with patch.object(campaign_package, 'ROOT', tmp_path), git():
        with pytest.raises(ControlError, match='canonical project-local regular file'):
            campaign_package.preflight(directory)


@pytest.mark.parametrize('with_curator', [False, True])
def test_reserve_package_cli_funds_admission_one_and_pins_every_selected_lane(
        tmp_path, monkeypatch, capsys, with_curator):
    from harness.jsonio import file_sha256
    from tests.test_campaign_run import git, package, rewrite_route
    from tests.test_spend_authorization import envelope
    from tools import campaign_package, lineage_head, spend_authorization as spend

    root = tmp_path
    runtime = root / '.runtime'
    directory, profile = package(root, world='Forest', lineage='Survivor')
    reflection = dict(every_decisions=3, max_requests=1, spend_cap_usd='0.25', timeout_seconds=12)
    rewrite_route(directory, profile, reflection=reflection)
    manifest = directory / 'manifest.json'
    manifest.write_text(json.dumps(dict(profile, reflection=reflection)))
    key = lineage_head.lineage_key('Forest', 'Survivor')
    ledger = envelope(runtime, limit='2', scope=[key])
    monkeypatch.setattr(campaign_package, 'ROOT', root)
    monkeypatch.setattr(campaign_package.subprocess, 'run', lambda *a, **kw: None)
    config_args = []
    if with_curator:
        config = root / 'runner.json'
        config.write_text(json.dumps(dict(schema='curator-runner-config/3', arm='terra', cap_usd='0.5',
                                          knowledge_root=str(runtime / 'knowledge' / 'survivor'))))
        config_args = ['--curator-config', str(config)]
    argv = ['--runtime-root', str(runtime), 'reserve-package', '--package', str(directory), '--authorization-id', 'test']
    with git():
        assert spend.main([*argv, *config_args]) == 0
        prepared, _, _ = campaign_package.preflight(directory)
        if with_curator:
            frozen = directory / 'curator-runner-config.json'
            assert prepared['initial_files'][str(frozen)] == file_sha256(frozen)
            assert frozen.read_bytes() == config.read_bytes()
        assert spend.main([*argv, *config_args]) == 0
        (directory / 'watch-start.json').touch()
        with pytest.raises(ValueError, match='unstarted'):
            spend.reserve_package(directory, 'test', root=root)
    assert len(capsys.readouterr().out.splitlines()) == 2
    rows = ledger.status()['reservations']
    expected = {'player': '0.75', 'reflection': '0.25'}
    if with_curator:
        expected['curator'] = '0.5'
    assert {row['lane']: row['amount'] for row in rows if row['lineage'] == key and row['started'] == 0} == expected


@pytest.mark.parametrize('cap, passes', [('0.89937', True), ('0.89938', False)], ids=['boundary', 'over'])
def test_preflight_bounds_reserve_request_and_reflection_by_the_spend_limit(tmp_path, cap, passes):
    from unittest.mock import patch

    from harness.computer.protocol import ControlError
    from tests.test_campaign_run import git, package, rewrite_route
    from tools import campaign_package

    # reserve 0.1 + request bound 0.00063 + cap == limit 1 at the boundary.
    directory, profile = package(tmp_path)
    reflection = dict(every_decisions=5, max_requests=3, spend_cap_usd=cap, timeout_seconds=30)
    profile['reflection'] = reflection
    rewrite_route(directory, profile, reflection=reflection)
    (directory / 'manifest.json').write_text(json.dumps(profile))
    with patch.object(campaign_package, 'ROOT', tmp_path), git(), patch.object(campaign_package.subprocess, 'run'):
        if passes:
            campaign_package.preflight(directory)
        else:
            with pytest.raises(ControlError, match='must not exceed spend_limit_usd'):
                campaign_package.preflight(directory)


def test_preflight_without_reflection_ignores_the_reflection_slice(tmp_path):
    from unittest.mock import patch

    from tests.test_campaign_run import git, package
    from tools import campaign_package

    directory, _ = package(tmp_path)
    with patch.object(campaign_package, 'ROOT', tmp_path), git(), patch.object(campaign_package.subprocess, 'run'):
        campaign_package.preflight(directory)
