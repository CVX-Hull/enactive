"""Delivery routes and request dollars are facts of the trace."""
import json

import pytest

from harness.evaluation.core.host import host_facts


def test_recall_has_no_player_decision_and_never_charges_a_successor_briefing_to_its_predecessor():
    from harness.evaluation.core.sources import HostEvent
    def request(actor,key,cost):
        return [HostEvent(actor,1,'request-start',1,0,dict(request_id=key), purpose='recall' if key.startswith('recall-') else 'player'),
                HostEvent(actor,2,'response-complete',2,1,dict(request_id=key,stop_reason='stop',usage_available=True,
                    usage=dict(input=1,output=0,cacheRead=0,cacheWrite=0,cost=dict(total=cost)),reported_cost_usd=str(cost)))]
    facts=host_facts(['a','b','c'],{'a':request('a','request-1',.1),
        'b':request('b','recall-1',.7)+request('b','request-1',.2),'c':request('c','recall-1',.9)})
    assert [r.decision for r in facts.requests]==[1,None,2,None]
    assert facts.cumulative(1)==(1,.1)
    tokens,cost=facts.cumulative(2)
    assert tokens==3 and cost==pytest.approx(1)
    assert facts.cumulative(None)==(0,0)
    assert [r.request_id for r in facts.request_rows()]==['request-1','recall-1','request-1','recall-1']


def test_end_facts_docstring_names_the_current_receipt_and_driver_versions():
    from harness.evaluation.core.sources import read_end_facts,RECEIPT_SCHEMA,DRIVER_SCHEMA
    assert RECEIPT_SCHEMA in read_end_facts.__doc__ and DRIVER_SCHEMA in read_end_facts.__doc__


def test_the_newly_archived_spend_limit_run_retains_its_recorded_spend(tmp_path):
    from tools.host_analysis import campaign_evidence
    from harness.historical import run_archive_entry
    run=tmp_path/'spend-limit-run-555';actor=run/'actors/001';actor.mkdir(parents=True)
    (run/'manifest.json').write_text(json.dumps(dict(schema='campaign-run/6',session='c60d96bb52bd296f4da71210b1113b3a')))
    (run/'receipt.json').write_text(json.dumps(dict(schema='campaign-receipt/4',driver=dict(schema='player-driver/4',
        reported_usd='0.1135458',unpriced_requests=0,unpriced_request_usd='0.4096',spent_usd='0.1135458',spend_complete=True))))
    value=campaign_evidence(actor/'host.jsonl',run_archive_entry(run))
    assert value['metadata_coverage']['receipt.json']=='recorded'
    driver=value['receipt.json']['driver']
    assert driver['spent_usd']=='0.1135458' and driver['unpriced_requests']==0
    assert 'unpriced_recall_requests' not in driver


@pytest.mark.parametrize('reported', [None, '0.5', '0'])
def test_a_requests_dollars_are_the_configured_rate_estimate_whatever_the_provider_reported(reported):
    from harness.evaluation.core.sources import HostEvent
    fields = dict(request_id='request-1', stop_reason='stop', usage_available=True,
                  usage=dict(input=1, output=0, cacheRead=0, cacheWrite=0, cost=dict(total=.1, cacheWrite=.04)))
    if reported is not None:
        fields['reported_cost_usd'] = reported
    facts = host_facts(['a'], {'a': [HostEvent('a', 1, 'request-start', 1, 0, dict(request_id='request-1'), purpose='player'),
                                     HostEvent('a', 2, 'response-complete', 2, 1, fields)]})
    (request,) = facts.requests
    assert request.dollars == pytest.approx(.1) and request.cache_write_dollars == pytest.approx(.04)
