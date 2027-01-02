"""Production owner/channel/SQLite/player composition against independent SDL.

Run explicitly under the lead's native turn. This has no provider, host or game;
it cannot establish organic play, real host succession or game save/reload.
"""
import hashlib
import json
import os
from pathlib import Path
import time
import uuid

from harness.application import Application
from harness.computer.launch import OwnedTarget
from harness.computer.protocol import ControlError
from harness.computer.runtime import ComputerRuntime
from harness.player.journal import Journal
from tests.computer_native_check import arguments,exclusion,records


def check_stage_tail(directory, session):
    prefix = b'enactive-bridge-stage '
    segments = []
    for index in range(2):
        data = (directory / f'bridge-stage-{index}.log').read_bytes()
        assert len(data) <= 2 * 1024 * 1024
        assert not data or data.endswith(b'\n')
        rows = [json.loads(line.removeprefix(prefix)) for line in data.split(b'\n')[:-1]]
        if rows:
            header = rows[0]
            assert header['ev'] == 'segment' and header['sequence'] % 2 == index
            assert type(header['dropped']) is int and header['dropped'] >= 0
            segments.append(rows)
    segments.sort(key=lambda rows: rows[0]['sequence'])
    assert segments and any('id' in row for rows in segments for row in rows)
    shutdown = segments[-1][-1]
    assert shutdown['ev'] == 'shutdown' and shutdown['session'] == session
    assert shutdown['takeover'] == shutdown['gen'] == 0
    assert shutdown['dropped'] >= segments[-1][0]['dropped']
    if len(segments) == 2:
        older, newer = segments
        assert older[-1]['ev'] == 'rotated'
        assert older[-1]['sequence'] + 1 == newer[0]['sequence']
        assert older[-1]['dropped'] <= newer[0]['dropped']
    assert prefix not in (directory / 'native-console.log').read_bytes()
    return [rows[0]['sequence'] for rows in segments]


def check(options):
    options.output.mkdir(parents=True,exist_ok=False)
    session=uuid.uuid4().hex
    target=dict(argv=[str(options.fixture),str(options.output/'events.jsonl'),'--hidden','--exit-after-ms','20000'],
        cwd=str(options.output),env=dict(DYLD_FRAMEWORK_PATH=str(options.resources),DYLD_LIBRARY_PATH=str(options.resources)))
    owner=OwnedTarget(options.output,session,target,options.library,options.output/'shared.lock')
    runtime=memory=None;report=dict(passed=False,scope=__doc__)
    try:
        owner.reserve();channel=owner.start()
        runtime=ComputerRuntime(options.output,session,channel,owner.process)
        memory=Journal(options.output/'player.sqlite3')
        app=Application(runtime,memory,options.output/'contexts',knowledge=Path(__file__).with_name('fixtures')/'empty-delivered-knowledge.json');actor=runtime.add_actor()
        assert actor['actor_id'] == 'actor-1'
        owner.wait_target();exclusion(owner.shared_lock,True)
        def call(tool,args):return app.call(actor['token'],tool,dict(intent='Check the fixture through '+tool,**args),uuid.uuid4().hex)[0]
        end=time.monotonic()+3
        while True:
            observed=call('computer_observe',{})
            if observed['source'] is not None:break
            assert time.monotonic()<end,'No actual fixture image'
            time.sleep(.03)
        source=observed['source'];_,png=runtime.source(source['source_id'])
        hint=call('player_hint',dict(text='Fixture background from actual pixels',source_ids=[source['source_id']]))
        assert hint['schema']=='player-hint/2' and not any(r.get('key')==1073741903 for r in records(options.output/'events.jsonl'))
        moved=call('computer_input',dict(actions=[dict(type='key',key='RIGHT',modifiers=[])]))
        assert moved['status']=='completed' and moved['source']['source_id']!=source['source_id']
        assert any(row.get('key')==1073741903 and row.get('type')==768 for row in records(options.output/'events.jsonl'))
        retired = actor
        sealed = runtime.seal_actor(actor['actor_id'], uuid.uuid4().hex, uuid.uuid4().hex, 'd' * 64)
        runtime.confirm_quiescent(actor['actor_id'], sealed['operation_id'], host_quiescent=True)
        actor = runtime.add_actor()
        assert actor['actor_id'] == 'actor-2'
        try:
            runtime.authorize(retired['token'], write=True)
        except ControlError:
            assert runtime.authorize(retired['token']) == retired['actor_id']
        else:
            raise AssertionError('Retired actor still has writer authority')
        assert runtime.result(retired['actor_id'], moved['operation_id'])[0]['seq'] == moved['seq']
        ending=call('computer_input',dict(actions=[dict(type='key',key='ESC',modifiers=[])]))
        assert ending['seq'] > sealed['seq'] > moved['seq']
        owner.process.wait(timeout=5)
        report['stage_segments'] = check_stage_tail(options.output, session)
        if os.environ.get('ENACTIVE_EXPECT_STAGE_ROTATION') == '1':
            assert len(report['stage_segments']) == 2, report['stage_segments']
        report.update(passed=True,initial_source=source,initial_png_sha256=hashlib.sha256(png).hexdigest(),
            hint=hint,direct_operation=moved,handoff=sealed,ending_operation=ending)
    finally:
        report['cleanup']=owner.close()
        if runtime is not None:report['store_seal'] = runtime.close()
        if memory is not None:memory.close()
        (options.output/'check.json').write_text(json.dumps(report,indent=2)+'\n')
    assert report['cleanup']['native_absence_verified'] and report['cleanup']['normal_native_exit_zero'],report['cleanup']
    exclusion(owner.shared_lock,False)


if __name__=='__main__':check(arguments())
