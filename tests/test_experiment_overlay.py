import json
import hashlib

import pytest

from harness.computer.protocol import ControlError
from tools import experiment_overlay as overlay
from tools.lineage_head import Lineage
from harness.watch_terminal import write_watch_start_atomic
from tests.test_campaign_run import package


def put(path, value):
    path.write_text(json.dumps(value))


def freeze(run, manifest):
    put(run/'manifest.json',manifest)
    (run / 'watch-start.json').unlink(missing_ok=True)
    write_watch_start_atomic(run, dict(schema='campaign-watch-start/5', session=manifest['session'],
        claim_id=manifest['lineage']['claim_id'], source_commit=manifest['source_commit'], viewer_port=12345,
        manifest_sha256=hashlib.sha256((run / 'manifest.json').read_bytes()).hexdigest()))


@pytest.fixture
def frozen(tmp_path):
    run, manifest = package(tmp_path)
    labels = dict(arm='ceiling', start='S1', scenario='Evacuee')
    manifest['experiment_overlay'] = dict(schema=overlay.SCHEMA, plan_id='pilot', **labels,
        lineage_key=manifest['lineage']['key'], live_knowledge_updates=False, withholding=None,
        stop=dict(kind='scorecard-completion', source='read-only-scorecard', checks=['complete', 'adjudicated']))
    freeze(run, manifest)
    return run, manifest



def test_scorecard_stop_uses_the_existing_operator_sidecar(frozen, tmp_path):
    run,manifest=frozen
    def evidence(cursor, complete):
        return dict(cursor=cursor,source='read-only-scorecard',value=dict(complete=complete,adjudicated=True))
    first=overlay.evaluate(run,[evidence(1,False)],root=tmp_path)
    assert first['cursor']==1 and first['triggered_rule'] is None
    manifest_bytes=(run/'manifest.json').read_bytes()
    second=overlay.evaluate(run,[evidence(1,False),evidence(2,True),evidence(3,True)],root=tmp_path)
    assert second['cursor']==2 and second['triggered_rule']=='scorecard-completion'
    stop=run/'finish-up-request.json'
    data=stop.read_bytes()
    request=json.loads(data)
    assert request['schema']=='finish-up-request/1' and request['session']==manifest['session']
    assert request['cause'] == 'experiment-policy'
    assert overlay.evaluate(run,[],root=tmp_path)==second and stop.read_bytes()==data
    assert (run/'manifest.json').read_bytes()==manifest_bytes


def test_sequential_e_value_resumes_at_its_frozen_cursor(frozen, tmp_path):
    run,manifest=frozen
    manifest['experiment_overlay']['stop']=dict(kind='sequential-e-value',source='observations',
        null_mean='0.5',bet='1',boundary='2')
    freeze(run,manifest)
    evidence=[dict(cursor=i, source='observations',value='1') for i in range(1,4)]
    first=overlay.evaluate(run,evidence[:1],root=tmp_path)
    assert first['e_value']=='1.5' and first['triggered_rule'] is None
    with pytest.raises(ControlError,match='out of order'):
        overlay.evaluate(run,evidence[2:],root=tmp_path)
    second=overlay.evaluate(run,evidence,root=tmp_path)
    assert second['e_value']=='2.25' and second['cursor']==2
    assert second['triggered_rule']=='sequential-e-value'


def test_frozen_overlay_refuses_live_delivery_with_withholding(frozen, tmp_path):
    run,manifest=frozen
    digest='b'*64
    units=run/'private/units.json'
    put(units,dict(schema='knowledge-units/2',draw_sha256=digest))
    policy=manifest['experiment_overlay']
    policy['withholding']=digest
    config = Lineage(tmp_path / '.runtime', manifest['lineage']['key']).read_config()
    overlay.validate_binding(policy, manifest, units, config)
    with pytest.raises(ControlError,match='cannot be combined'):
        overlay.validate_binding(dict(policy, live_knowledge_updates=True), manifest, units, dict(config, live_knowledge_updates=True))
    with pytest.raises(ControlError,match='differs'):
        overlay.validate_binding(dict(policy,withholding='c'*64), manifest, units, config)


def test_frozen_overlay_requires_a_start_code(frozen, tmp_path):
    run, manifest = frozen
    policy = dict(manifest['experiment_overlay'], start=None)
    config = Lineage(tmp_path / '.runtime', manifest['lineage']['key']).read_config()
    with pytest.raises(ControlError, match='Invalid frozen experiment start code'):
        overlay.validate_binding(policy, manifest, run / 'private/units.json', config)


def test_mutated_experiment_plan_cannot_request_a_stop(frozen,tmp_path):
    run,manifest=frozen
    manifest['experiment_overlay']['plan_id']='changed-after-start'
    put(run/'manifest.json',manifest)
    with pytest.raises(ValueError, match='manifest_sha256'):
        overlay.evaluate(run,[],root=tmp_path)
    assert not (run/'finish-up-request.json').exists()
    assert not (run/overlay.PROGRESS).exists()
