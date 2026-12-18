import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync, spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { createServer } from 'node:http';
import { chmod, lstat, mkdir, mkdtemp, readFile, readdir, writeFile, rm, stat, symlink } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { once } from 'node:events';
import { readOperationalNotes } from '../operational-notes.mjs';
import { advanceWorkingStateCut, emptyWorkingState, serializeWorkingState, serializeWorkingStateCommit,
  workingStateSha256 } from '../working-state.mjs';
import { plan, item as legacyItem } from './plan-fixture.mjs';
import { brokerRefusal, brokerUrl, emptyKnowledge, png, reply } from './host-scenario.mjs';

const item = (ordinal, fields = {}) => legacyItem(ordinal, {progress:{decisions:0, rewrites:0, cuts:0}, ...fields});

const python=process.env.ENACTIVE_TEST_PYTHON;
const runner=fileURLToPath(new URL('../run.mjs',import.meta.url));
const fixture=fileURLToPath(new URL('./lifecycle-mcp.py',import.meta.url));
async function cli(t, handle, extraEnv = {}, enabledTools = ['observe'], extraArgs = () => [], setup = () => {}) {
  const dir=await mkdtemp(join(tmpdir(),'pi-host-cli-'));
  t.after(()=>rm(dir,{recursive:true,force:true}));
  const server=createServer((req, res) => {
    assert.match(req.url, /^\/cap\/[ab][ab]{63}\/chat\/completions$/);
    assert.equal(req.headers['x-enactive-actor-id'], 'actor-3');
    assert.match(req.headers['x-enactive-request-id'], /^request-[1-9][0-9]*$/);
    assert.equal(req.headers.authorization, undefined);
    return handle(req, res);
  }); server.listen(0,'127.0.0.1'); await once(server,'listening');
  t.after(()=>{server.closeAllConnections();server.close();});
  const model={id:'fixture',name:'fixture',api:'openai-completions',provider:'fixture',baseUrl:`http://127.0.0.1:${server.address().port}/v1`,input:['text','image'],reasoning:false,cost:{input:0,output:0,cacheRead:0,cacheWrite:0},contextWindow:10000,maxTokens:100};
  const route={schema:'player-host/20',endpoint_costs:null,context_cut:null,context_reserve_tokens:512,service_tier:'default',model,broker_url:`http://127.0.0.1:${server.address().port}/cap/${'a'.repeat(64)}`,max_context_images:4,context_image_block:1,request_timeout_seconds:5};
  const mcp={command:resolve(python),args:[fixture,join(dir,'log'),join(dir,'pid')],cwd:dir,enabled:true,required:true,enabled_tools:enabledTools,startup_timeout_sec:3,tool_timeout_sec:1};
  const paths={route:join(dir,'route.json'),mcp:join(dir,'mcp.json'),context:join(dir,'context.txt'),knowledge:join(dir,'delivered-knowledge.json'),prompt:join(dir,'prompt.txt'),opening:join(dir,'opening.txt'),final:join(dir,'final.txt'), boardIn:join(dir,'working-state.json'), boardOut:join(dir,'working-state-final.json')};
  await Promise.all([writeFile(paths.route,JSON.stringify(route)),writeFile(paths.mcp,JSON.stringify(mcp)),writeFile(paths.context,'Frozen player guide'),writeFile(paths.prompt,'Offline mission'),writeFile(paths.opening,'Actor opening: offline fixture.'),writeFile(paths.final,'reserved'),writeFile(paths.boardIn,serializeWorkingState(emptyWorkingState())),writeFile(paths.knowledge,JSON.stringify(emptyKnowledge()))]);
  await setup(paths, dir);
  const child=spawn(process.execPath,[runner,'run','--config',paths.route,'--mcp-config',paths.mcp,'--context',paths.context,'--prompt',paths.prompt,'--opening',paths.opening,'--session','2'.repeat(32),'--actor-id','actor-3','--pending-control-id','none','--delivered-knowledge',paths.knowledge,'--working-state',paths.boardIn,'--working-state-out',paths.boardOut,'--model','fixture','--effort','off','-o',paths.final,...await extraArgs(dir)],{cwd:dir,env:{PATH:process.env.PATH,CLI_FIXTURE_KEY:'sentinel-private-key',...extraEnv},stdio:['pipe','pipe','pipe']});
  t.after(()=>{if(child.exitCode===null) child.kill('SIGKILL');});
  let stdout='',stderr='';child.stdout.on('data',chunk=>stdout+=chunk);child.stderr.on('data',chunk=>stderr+=chunk);
  child.stdin.on('error',()=>{});
  const finished=once(child,'exit');
  return {child,finished,paths,dir,read:()=>({events:stdout.trim().split('\n').filter(Boolean).map(JSON.parse),stderr})};
}
for(const signal of ['SIGINT','SIGTERM']) test(`CLI ${signal} exits nonzero and closes actual MCP child`,async t=>{
  let received;
  const request=new Promise(resolve=>received=resolve);
  const run=await cli(t,()=>received());
  await request;
  const mcpPid=Number(await readFile(join(run.dir,'pid'),'utf8'));
  run.child.kill(signal);
  const [code,exitSignal]=await run.finished;
  assert.equal(code,1);assert.equal(exitSignal,null);
  assert.throws(()=>process.kill(mcpPid,0),{code:'ESRCH'});
  assert.equal(await readFile(run.paths.final,'utf8'),'reserved');
  assert.equal(run.read().events.at(-1).reason,'cancelled');
  assert.equal(run.read().stderr,'');
});
test('CLI provider API error exits nonzero and redacts response detail',async t=>{
  const run=await cli(t,(_req,res)=>{res.writeHead(403,{'content-type':'application/json'});res.end(JSON.stringify({error:{message:'sentinel-private-key should never escape',type:'forbidden'}}));});
  const [code]=await run.finished;
  assert.equal(code,1);
  assert.equal(run.read().events.at(-1).reason,'provider-error');
  assert.ok(!JSON.stringify(run.read()).includes('sentinel-private-key'));
  assert.equal(await readFile(run.paths.final,'utf8'),'reserved');
});
test('CLI writes the driver-reserved final path only after terminal success',async t=>{
  const run=await cli(t,(_req,res)=>{res.writeHead(200,{'content-type':'text/event-stream'});res.end('data: '+JSON.stringify({id:'fixture',model:'fixture-backend',choices:[{index:0,delta:{role:'assistant',tool_calls:[{index:0,id:'finish',type:'function',function:{name:'player_finish',arguments:JSON.stringify({summary:'',intent:'Report the fixture result',disposition:'task_complete',report:'final answer',source_ids:[],control_id:null})}}]},finish_reason:'tool_calls'}],usage:{prompt_tokens:11,completion_tokens:5,total_tokens:16,cost:0.000038}})+'\n\ndata: [DONE]\n\n');});
  const [code]=await run.finished;
  assert.equal(code,0);assert.equal(await readFile(run.paths.final,'utf8'),'final answer\n');
  const sink=run.read().events.at(-1).event_output;
  assert.ok(sink.events>0&&sink.bytes>0);
  assert.ok(sink.json_ms>=0&&sink.enqueue_ms>=0);
});

test('CLI accepts the optional update list once, whether or not the file exists yet, and refuses it repeated or misnamed',async t=>{
  const finish=(_req,res)=>{res.writeHead(200,{'content-type':'text/event-stream'});res.end('data: '+JSON.stringify({id:'fixture',model:'fixture-backend',choices:[{index:0,delta:{role:'assistant',tool_calls:[{index:0,id:'finish',type:'function',function:{name:'player_finish',arguments:JSON.stringify({summary:'',intent:'Report the fixture result',disposition:'task_complete',report:'final answer',source_ids:[],control_id:null})}}]},finish_reason:'tool_calls'}],usage:{prompt_tokens:11,completion_tokens:5,total_tokens:16,cost:0.000038}})+'\n\ndata: [DONE]\n\n');};
  const list=dir=>['--knowledge-updates',join(dir,'knowledge-updates.jsonl')];
  const accepted=await cli(t,finish,{},['observe'],list);
  assert.equal((await accepted.finished)[0],0);
  assert.equal(accepted.read().events.at(-1).reason,'task_complete');
  for (const args of [dir=>[...list(dir),...list(dir)],dir=>['--knowledge-update',list(dir)[1]],()=>['--knowledge-updates']]) {
    const refused=await cli(t,()=>assert.fail('no request follows refused arguments'),{},['observe'],args);
    assert.equal((await refused.finished)[0],1);
    assert.equal(refused.read().events.at(-1).reason,'invalid-arguments');
  }
});

for(const name of ['OPENAI_LOG','OPENAI_CUSTOM_HEADERS','OPENAI_ORG_ID','OPENAI_PROJECT_ID']) test(`CLI refuses ambient SDK ${name} without inference or secret output`, async t=>{
  let requests=0;
  const run=await cli(t,()=>{requests++;},{[name]:'sentinel-ambient-private-value'});
  const [code]=await run.finished;
  assert.equal(code,1);assert.equal(requests,0);
  assert.equal(run.read().events.at(-1).reason,'ambient-provider-configuration');
  assert.ok(!JSON.stringify(run.read()).includes('sentinel-ambient-private-value'));
  assert.equal(run.read().stderr,'');
});

test('CLI completed handoff exits zero, leaves the reserved final path unchanged and sends no extra HTTP request',async t=>{
  let requests=0;
  const args={summary:'Retain current context',intent:'Continue the fixture'};
  const run=await cli(t,(_req,res)=>{
    requests++;res.writeHead(200,{'content-type':'text/event-stream'});
    res.end('data: '+JSON.stringify({id:'fixture',model:'fixture-backend',choices:[{index:0,delta:{role:'assistant',tool_calls:[{index:0,id:'handoff-call',type:'function',function:{name:'player_handoff',arguments:JSON.stringify(args)}}]},finish_reason:'tool_calls'}],usage:{prompt_tokens:11,completion_tokens:5,total_tokens:16,cost:0.000038}})+'\n\ndata: [DONE]\n\n');
  },{},['player_handoff']);
  const [code]=await run.finished;
  assert.equal(code,0);assert.equal(requests,1);
  assert.equal(run.read().events.at(-1).reason,'handoff');
  assert.equal(await readFile(run.paths.final,'utf8'),'reserved');
  const pid=Number(await readFile(join(run.dir,'pid'),'utf8'));
  assert.throws(()=>process.kill(pid,0),{code:'ESRCH'});
});

async function modeRun(t, args) {
  const child=spawn(process.execPath,[runner,...args],{env:{PATH:process.env.PATH},stdio:['ignore','pipe','pipe']});
  t.after(()=>{if(child.exitCode===null) child.kill('SIGKILL');});
  let stdout='',stderr='';child.stdout.on('data',chunk=>stdout+=chunk);child.stderr.on('data',chunk=>stderr+=chunk);
  const [code]=await once(child,'exit');
  return {code,stdout,stderr};
}
async function validateFiles(t, mutate = ()=>{}) {
  const dir=await mkdtemp(join(tmpdir(),'pi-host-validate-'));
  t.after(()=>rm(dir,{recursive:true,force:true}));
  const model={id:'fixture',name:'fixture',api:'openai-completions',provider:'fixture',baseUrl:'http://127.0.0.1:1/v1',input:['text','image'],reasoning:false,cost:{input:0,output:0,cacheRead:0,cacheWrite:0},contextWindow:10000,maxTokens:100};
  const route={schema:'player-host/20',endpoint_costs:null,context_cut:null,context_reserve_tokens:512,service_tier:'default',model,broker_url:brokerUrl,max_context_images:4,context_image_block:1,request_timeout_seconds:5};
  const mcp={command:resolve(python),args:[fixture],cwd:dir,enabled:true,required:true,enabled_tools:['observe'],startup_timeout_sec:3,tool_timeout_sec:1};
  mutate(route,mcp);
  const paths={route:join(dir,'route.json'),mcp:join(dir,'mcp.json')};
  await Promise.all([writeFile(paths.route,JSON.stringify(route)),writeFile(paths.mcp,JSON.stringify(mcp))]);
  return ['validate','--config',paths.route,'--mcp-config',paths.mcp,'--model','fixture','--effort','off'];
}
test('CLI validate accepts the route and MCP table silently without a credential',async t=>{
  const result=await modeRun(t,await validateFiles(t));
  assert.equal(result.code,0);assert.equal(result.stdout,'');
});
test('CLI validate refuses an old route schema, a disabled MCP table and repeated or missing flags',async t=>{
  for (const mutate of [route=>{route.schema='pi-player-host/7';},route=>{route.schema='player-host/12';},route=>{route.recall=null;},(_route,mcp)=>{mcp.enabled=false;}]) {
    const result=await modeRun(t,await validateFiles(t,mutate));
    assert.equal(result.code,1);assert.equal(result.stdout,'');
  }
  const good=await validateFiles(t);
  assert.equal((await modeRun(t,[...good,'--effort','off'])).code,1);
  assert.equal((await modeRun(t,good.slice(0,-2))).code,1);
  assert.equal((await modeRun(t,['validate'])).code,1);
});
test('CLI requires a leading mode word and settles unsuccessfully without one',async t=>{
  const files=await validateFiles(t);
  for (const args of [[],files.slice(1),['unknown',...files.slice(1)]]) {
    const result=await modeRun(t,args);
    assert.equal(result.code,1);
    const last=result.stdout.trim().split('\n').filter(Boolean).map(JSON.parse).at(-1);
    assert.equal(last.type,'settled');assert.equal(last.ok,false);assert.equal(last.reason,'invalid-arguments');
  }
});

test('CLI stages the working state privately and persists exact bytes before accepting finish', async t => {
  const carried = plan([item(1, {text:'Retained task'})], {revision:4, cut_count:2});
  const run = await cli(t, async (req, res) => {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    assert.match(Buffer.concat(chunks).toString(), /Retained task/);
    const response = reply(null, [['player_finish', {
      summary:'Next task',
      disposition:'task_complete', report:'Done', source_ids:[], control_id:null,
    }]]);
    res.writeHead(200, {'content-type':'text/event-stream'});
    res.end(await response.text());
  }, {}, ['observe'], undefined, paths => writeFile(paths.boardIn,serializeWorkingState(carried)));
  assert.equal((await run.finished)[0], 0);
  assert.equal(await readFile(run.paths.boardIn, 'utf8'), serializeWorkingState(carried));
  const savedBytes = await readFile(run.paths.boardOut, 'utf8');
  const saved = JSON.parse(savedBytes);
  assert.equal(savedBytes, serializeWorkingState(saved));
  assert.deepEqual([saved.revision,saved.situation,saved.items], [5,'Next task',carried.items]);
  assert.equal((await stat(run.paths.boardOut)).mode & 0o777, 0o600);
  const {events} = run.read();
  assert.equal(events.find(event => event.type === 'player-finish').working_state_sha256,workingStateSha256(saved));
  assert.doesNotMatch(JSON.stringify(events), /Retained task|Revised task|Next task/);
  assert.equal(events.at(-1).type, 'settled');
});

const privatePlan = plan([item(1, {text:'Private plan task – café'})]);
const privateSituation = 'Private situation – verify the route';
const commitDir = dir => join(dir, 'working-state-commits');
const firstCommit = dir => join(commitDir(dir), 'v1.json');
const configureBoardRun = async (paths, settings) => {
  const route = JSON.parse(await readFile(paths.route, 'utf8'));
  await writeFile(paths.route, JSON.stringify({...route, ...settings, model:{...route.model, ...settings.model}}));
  await writeFile(paths.boardIn, serializeWorkingState(privatePlan));
};
const cutRoute = {context_cut:{low_mark:7_000, high_mark:8_000, min_free:1}};

async function serveReply(res, response) {
  res.writeHead(200, {'content-type':'text/event-stream'});
  res.end(await response.text());
}

function assertPrivateTelemetry(run) {
  const {events, stderr} = run.read();
  assert.doesNotMatch(JSON.stringify(events), /Private plan task|Private situation/);
  assert.equal(stderr, '');
  return events;
}

async function assertCommitFile(run, cause, expected, {terminal = false} = {}) {
  const events = assertPrivateTelemetry(run);
  const commit = events.find(event => event.type === 'working-state-commit' && event.cause === cause);
  assert.equal(commit?.ordinal, 1);
  const bytes = await readFile(firstCommit(run.dir));
  assert.deepEqual(JSON.parse(bytes), {session:'2'.repeat(32), actor:'actor-3', ordinal:1, parent_sha256:null, cause,
    request_id:commit.request_id, tool_call_id:commit.tool_call_id, state_sha256:workingStateSha256(expected), state:expected});
  assert.equal(commit.commit_sha256, createHash('sha256').update(bytes).digest('hex'));
  assert.equal(commit.state_sha256, workingStateSha256(expected));
  if (!terminal) assert.deepEqual(events.at(-1).board_tip,
    {commit_sha256:commit.commit_sha256, ordinal:commit.ordinal, state_sha256:commit.state_sha256});
  assert.equal(Object.hasOwn(commit, 'state'), false);
  assert.deepEqual((await readdir(commitDir(run.dir))).sort(), terminal ? ['v1.json','v2.json'] : ['v1.json']);
  assert.equal((await stat(commitDir(run.dir))).mode & 0o777, 0o700);
  assert.equal((await stat(firstCommit(run.dir))).mode & 0o777, 0o600);
  await assertNoCommitStaging(run);
  return {events, commit};
}

async function assertNoCommitStaging(run) {
  assert.ok((await readdir(run.dir)).every(name => !name.startsWith('.player-working-state-')));
}

async function cliWithCut(t, {terminal, held = false, refuseNext = false, obstruct = () => {}} = {}) {
  let requests = 0;
  const run = await cli(t, async (_req, res) => {
    if (++requests <= 2) {
      // This test drives a heuristic cut. Report the charge without token counts.
      const usage = {cost:0};
      await serveReply(res, reply(null, [['observe', {}]], usage, undefined, `look-${requests}`));
      return;
    }
    assert.equal(requests, 3);
    if (refuseNext) {
      const refusal = brokerRefusal('envelope-exhausted');
      res.writeHead(refusal.status, Object.fromEntries(refusal.headers));
      res.end(await refusal.text());
      return;
    }
    assert.ok(terminal);
    await serveReply(res, reply(null, [[terminal, {
      ...(terminal === 'player_finish' ? {disposition:'task_complete',report:'Done',source_ids:[],control_id:null} : {}),
    }]]));
  }, {}, terminal === 'player_handoff' ? ['observe', terminal] : ['observe'], undefined, async (paths, dir) => {
    await configureBoardRun(paths, {
      context_cut:{...cutRoute.context_cut, min_free:held ? 10 : 1},
      model:{contextWindow:40_000},
    });
    await obstruct(paths, dir);
  });
  return {...run, requestCount:() => requests};
}

for (const terminal of ['player_handoff', 'player_finish']) {
  test(`CLI persists an applied cut before the ${terminal} commit`, async t => {
    const run = await cliWithCut(t, {terminal});
    assert.equal((await run.finished)[0], 0, JSON.stringify(run.read()));
    const {events, commit} = await assertCommitFile(run, 'cut', advanceWorkingStateCut(privatePlan), {terminal:true});
    const cut = events.find(event => event.type === 'context-cut' && event.outcome === 'cut');
    const confirmation = events.find(event => event.type === 'working-state-commit' && event.cause === terminal.slice(7));
    assert.equal(cut.working_state_revision, commit.ordinal);
    assert.ok(['target', 'best_effort'].includes(cut.cut_result), cut.cut_result);
    assert.ok(events.indexOf(commit) < events.indexOf(cut));
    assert.equal(confirmation.ordinal, 2);
    const record = JSON.parse(await readFile(join(commitDir(run.dir), 'v2.json')));
    assert.equal(record.parent_sha256, commit.commit_sha256);
    assert.equal(await readFile(run.paths.boardOut, 'utf8'), serializeWorkingState(record.state));
  });
}

test('CLI leaves no intermediate artifact for a held-back cut', async t => {
  const run = await cliWithCut(t, {terminal:'player_finish', held:true});
  assert.equal((await run.finished)[0], 0, JSON.stringify(run.read()));
  const events = assertPrivateTelemetry(run);
  assert.ok(events.some(event => event.type === 'context-cut' && event.outcome === 'held-back'));
  assert.deepEqual(await readdir(commitDir(run.dir)), ['v1.json']);
  assert.deepEqual(events.filter(event => event.type === 'working-state-commit').map(event => event.cause), ['finish']);
  await assertNoCommitStaging(run);
});

test('CLI retains an applied cut when the broker refuses the next request', async t => {
  const run = await cliWithCut(t, {refuseNext:true});
  assert.equal((await run.finished)[0], 1);
  const {events, commit} = await assertCommitFile(run, 'cut', advanceWorkingStateCut(privatePlan));
  const cut = events.find(event => event.type === 'context-cut' && event.outcome === 'cut');
  assert.equal(cut.working_state_revision, commit.ordinal);
  assert.equal(events.at(-1).reason, 'envelope-exhausted');
  assert.equal(run.requestCount(), 3);
  assert.ok(events.some(event => event.type === 'broker-refusal' && event.request_id === cut.request_id));
});

async function cliWithUpdatePlan(t, obstruct = () => {}) {
  let requests = 0;
  return cli(t, async (_req, res) => {
    if (++requests === 1) {
      await serveReply(res, reply(null, [['update_plan', {
        intent:'Record the current plan', situation:privateSituation,
        items:[{id:'p1', text:privatePlan.items[0].text, status:'active', abandon_when:null}],
      }]]));
    } else {
      const refusal = brokerRefusal('envelope-exhausted');
      res.writeHead(refusal.status, Object.fromEntries(refusal.headers));
      res.end(await refusal.text());
    }
  }, {}, ['observe'], undefined, async (paths, dir) => {
    await configureBoardRun(paths, {});
    await obstruct(paths, dir);
  });
}

test('CLI persists an update before emitting the update_plan result', async t => {
  const run = await cliWithUpdatePlan(t);
  assert.equal((await run.finished)[0], 1);
  const state = {...privatePlan, revision:1, situation:privateSituation,
    items:[{...privatePlan.items[0], status:'active', ready_when:null, abandon_when:null, parked_at_cut:null,
      progress:{decisions:0, rewrites:1, cuts:0}}]};
  const {events, commit} = await assertCommitFile(run, 'update_plan', state);
  assert.equal(events.at(-1).reason, 'envelope-exhausted');
  assert.ok(events.indexOf(commit) < events.findIndex(event => event.type === 'tool-result' && event.tool === 'update_plan'));
});

const resumedState = {...emptyWorkingState(), revision:3, situation:'Resumed at the checkpoint'};
const inheritedTip = {ordinal:3, commit_sha256:'a'.repeat(64), state_sha256:workingStateSha256(resumedState)};
const parentTipPath = dir => join(dir, 'board-tip.json');
const parentTipArgs = dir => ['--parent-board-tip', parentTipPath(dir)];

async function writeParentTip(paths, dir, tip = inheritedTip) {
  await writeFile(paths.boardIn, serializeWorkingState(resumedState));
  await writeFile(parentTipPath(dir), JSON.stringify(tip));
}

for (const update of [true, false]) {
  test(`CLI ${update ? 'links its next commit to' : 'settles without a new commit and retains'} the inherited tip`, async t => {
    let requests = 0;
    const run = await cli(t, async (_req, res) => {
      if (++requests === 1 && update) {
        await serveReply(res, reply(null, [['update_plan', {
          intent:'Update the resumed plan', situation:'Checked the new window', items:[],
        }]]));
        return;
      }
      const refusal = brokerRefusal('envelope-exhausted');
      res.writeHead(refusal.status, Object.fromEntries(refusal.headers));
      res.end(await refusal.text());
    }, {}, ['observe'], parentTipArgs, writeParentTip);
    assert.equal((await run.finished)[0], 1);
    const {events} = run.read(), settled = events.at(-1);
    assert.equal(settled.reason, 'envelope-exhausted');
    if (update) {
      const bytes = await readFile(join(commitDir(run.dir), 'v4.json'));
      assert.equal(JSON.parse(bytes).parent_sha256, inheritedTip.commit_sha256);
      assert.equal(settled.board_tip.commit_sha256, createHash('sha256').update(bytes).digest('hex'));
    } else {
      assert.deepEqual(settled.board_tip, inheritedTip);
      await assert.rejects(stat(commitDir(run.dir)), {code:'ENOENT'});
    }
  });
}

test('CLI rejects a parent tip that differs from the opening state or a local commit', async t => {
  for (const [tip, local] of [
    [{...inheritedTip, state_sha256:'0'.repeat(64)}, false],
    [{...inheritedTip, ordinal:2}, false],
    [{...inheritedTip, extra:true}, false],
    [inheritedTip, true],
  ]) {
    const run = await cli(t, () => assert.fail('a conflicting tip must fail before broker contact'),
      {}, ['observe'], parentTipArgs, async (paths, dir) => {
        await writeParentTip(paths, dir, tip);
        if (local) {
          await mkdir(commitDir(dir));
          await writeFile(join(commitDir(dir), 'v3.json'), serializeWorkingStateCommit({
            session:'2'.repeat(32), actor:'actor-2', ordinal:3, parent_sha256:'b'.repeat(64), cause:'update_plan',
            request_id:'request-3', tool_call_id:'call-3', state_sha256:inheritedTip.state_sha256, state:resumedState,
          }));
        }
      });
    assert.equal((await run.finished)[0], 1);
    const {events} = run.read();
    assert.equal(events.length, 1);
    assert.equal(events[0].reason, 'invalid-board-tip');
  }
});

for (const [name, prepare, verify] of [
  ['symlinked output parent', async (paths, dir) => {
    const parent = join(dir, 'linked-parent');
    await symlink(dir, parent, 'dir');
    paths.boardOut = join(parent, 'working-state-final.json');
  }, async dir => assert.rejects(stat(commitDir(dir)), {code:'ENOENT'})],
  ['symlinked commit directory', async (_paths, dir) => {
    const destination = join(dir, 'private-destination');
    await mkdir(destination);
    await symlink(destination, commitDir(dir), 'dir');
  }, async dir => {
    assert.ok((await lstat(commitDir(dir))).isSymbolicLink());
    assert.deepEqual(await readdir(join(dir, 'private-destination')), []);
  }],
  ['existing target', async (_paths, dir) => {
    await mkdir(commitDir(dir));
    await writeFile(firstCommit(dir), 'existing evidence');
  }, async dir => assert.equal(await readFile(firstCommit(dir), 'utf8'), 'existing evidence')],
  ['nonwritable commit directory', async (_paths, dir) => {
    await mkdir(commitDir(dir));
    await chmod(commitDir(dir), 0o500);
  }, async dir => {
    assert.deepEqual(await readdir(commitDir(dir)), []);
    await chmod(commitDir(dir), 0o700);
  }],
]) {
  for (const cause of ['cut', 'update_plan']) {
    test(`CLI fails closed for a ${cause} blocked by ${name}`, {
      skip:name === 'nonwritable commit directory' && process.getuid() === 0,
    }, async t => {
      const run = cause === 'cut' ? await cliWithCut(t, {obstruct:prepare}) : await cliWithUpdatePlan(t, prepare);
      assert.equal((await run.finished)[0], 1);
      const events = assertPrivateTelemetry(run);
      assert.equal(events.at(-1).reason, 'working-state-persist-failed');
      assert.ok(!events.some(event => event.type === 'working-state-commit'
        || (event.type === 'context-cut' && event.outcome === 'cut')));
      if (cause === 'cut') assert.equal(run.requestCount(), 2);
      else assert.ok(!events.some(event => event.type === 'tool-result' && event.tool === 'update_plan'));
      await assert.rejects(stat(run.paths.boardOut), {code:'ENOENT'});
      await assertNoCommitStaging(run);
      await verify(run.dir);
    });
  }
}

test('CLI keeps indexed ancestor provenance on opening and badges unavailable images stale', async t => {
  const delivery = JSON.parse(await readFile(new URL('../../../tests/fixtures/delivered-knowledge-7/valid/wave2-full-delivery.json', import.meta.url)));
  const ids = [...new Set(delivery.facts.filter(fact => Object.hasOwn(fact.scope, 'world')
    && ['same','inherited'].includes(fact.branch_relation) && !fact.unverified_branch)
    .flatMap(fact => fact.citation_source_ids))].slice(0, 5);
  assert.equal(ids.length, 5);
  const unindexed = 'c'.repeat(32) + '-99';
  const original = Buffer.from(png, 'base64');
  const changed = Buffer.concat([original, Buffer.from('changed bytes')]);
  const invalid = Buffer.from('corrupt header');
  const digests = [original, original, invalid, original, original]
    .map(bytes => createHash('sha256').update(bytes).digest('hex'));
  let projected, opening;
  const run = await cli(t, async (req, res) => {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const payload = JSON.parse(Buffer.concat(chunks));
    opening = JSON.stringify(payload.messages);
    const content = payload.messages[1].content;
    const prompt = Array.isArray(content) ? content.map(part => part.text).join('') : content;
    projected = JSON.parse(prompt.split('BEGIN FALLIBLE KNOWLEDGE')[1].split('\n')[1]).working_state;
    res.writeHead(200, {'content-type':'text/event-stream'});
    res.end(await reply().text());
  }, {}, ['observe'], undefined, async (paths, dir) => {
    const actor = join(dir, 'actors', 'actor-3');
    const origin = '.runtime/ancestor';
    const linked = '.runtime/linked-ancestor';
    await mkdir(actor, {recursive:true});
    await mkdir(join(dir, origin, 'sources'), {recursive:true});
    await symlink('ancestor', join(dir, linked), 'dir');
    await symlink('sources', join(dir, origin, 'frames'), 'dir');
    paths.boardIn = join(actor, 'working-state.json');
    const boardState = plan([...ids, unindexed].map((id, i) => item(i + 1, {refs:[{kind:'source_id', id}]})));
    const session_id = ids[0].split('-')[0];
    const index = {schema:'player-source-index/2', roots:{ancestor:{path:origin, session_id}, linked:{path:linked, session_id}},
      sources:Object.fromEntries(ids.map((id, i) => [id, {root:i === 3 ? 'linked' : 'ancestor',
        relpath:`${i === 4 ? 'frames' : 'sources'}/${id}.png`,
        source:{sha256:digests[i]}}]))};
    const images = [original, changed, invalid, original, original];
    await Promise.all([writeFile(paths.boardIn, serializeWorkingState(boardState)),
      writeFile(paths.knowledge, JSON.stringify(delivery)), writeFile(join(dir, 'source-index.json'), JSON.stringify(index)),
      ...ids.map((id, i) => writeFile(join(dir, origin, 'sources', `${id}.png`), images[i]))]);
  });
  assert.equal((await run.finished)[0], 0);
  const badges = new Map(projected.items.map(row => [row.refs[0].id, row.refs[0].premise]));
  assert.deepEqual(ids.map(id => badges.get(id)), ['ok', 'stale', 'stale', 'stale', 'stale']);
  assert.equal(badges.get(unindexed), 'stale');
  assert.match(opening, new RegExp(`Carried premise degraded on opening for p6: source_id ${unindexed}`));
  assert.doesNotMatch(opening, /Carried premise degraded on opening for p[1-5]: source_id/);
});

test('CLI refuses the retired flags and invalid Board input before provider contact', async t => {
  const invalid = await cli(t, () => assert.fail('no inference for an invalid Board'), {}, ['observe'],
    undefined, paths => writeFile(paths.boardIn,JSON.stringify({...emptyWorkingState(), unexpected:true})));
  assert.equal((await invalid.finished)[0], 1);
  assert.deepEqual(invalid.read().events.map(({type,reason,requests})=>[type,reason,requests]),
    [['settled','invalid-working-state',0]]);
  const retired = await cli(t, () => assert.fail('no inference for a retired flag'), {}, ['observe'],
    dir => ['--agenda',join(dir,'retired.json')]);
  assert.equal((await retired.finished)[0], 1);
  assert.equal(retired.read().events.at(-1).reason,'invalid-arguments');
});

test('CLI refuses finish and preserves attempted spend when Board persistence fails', async t => {
  let requests = 0;
  const run = await cli(t, async (_req, res) => {
    res.writeHead(200, {'content-type':'text/event-stream'});
    if (++requests === 1) res.end(await reply().text());
    else res.end('data: {"error":{"message":"offline fixture stopped"}}\n\n');
  }, {}, ['observe'], undefined, paths => writeFile(paths.boardOut,'reserved'));
  assert.equal((await run.finished)[0], 1);
  const {events} = run.read();
  assert.equal(events.some(event => event.type === 'player-finish'),false);
  assert.ok(events.at(-1).requests >= 1);
  assert.equal(await readFile(run.paths.final, 'utf8'), 'reserved');
  assert.equal(await readFile(run.paths.boardOut, 'utf8'), 'reserved');
});

const privateGuidance = 'Private Notes sentinel for the loopback model';
const noteArgs = dir => ['--inputs-manifest', join(dir,'frozen.json'), '--operational-notes', join(dir,'operational-notes.json')];
const noteManifest = data => JSON.stringify({schema:'player-host-inputs/9', session:'2'.repeat(32),
  actor_id:'actor-3', knowledge_updates:null, files:{},
  operational_notes_sha256:createHash('sha256').update(data).digest('hex')});

test('the startup reader applies the shared Operational Notes cases to published bytes', async t => {
  const cases = JSON.parse(await readFile(new URL('../../../tests/fixtures/operational-notes-adversarial.json',
    import.meta.url), 'utf8'));
  const published = JSON.parse(execFileSync(python, ['-c', `
import hashlib, json
from harness.curator import operational_notes as notes
from tests.test_operational_notes import ADVERSARIAL, adversarial_bytes, adversarial_document
out = {}
for name, case in ADVERSARIAL.items():
    doc = adversarial_document(case)
    raw = adversarial_bytes(doc)
    digest = hashlib.sha256(raw).hexdigest()
    expected = notes.render_operational_notes_block(doc, digest) if case['accept'] else None
    out[name] = {
        'raw': raw.hex(),
        'expected': expected,
        'expected_sha256': None if expected is None else hashlib.sha256(expected.encode('utf-8')).hexdigest(),
    }
print(json.dumps(out))
`], {cwd:new URL('../../../', import.meta.url), encoding:'utf8'}));
  for (const [name, {accept, empty}] of Object.entries(cases)) {
    await t.test(name, async () => {
      const {raw, expected, expected_sha256} = published[name];
      const bytes = Buffer.from(raw, 'hex');
      const read = () => readOperationalNotes({
        '--inputs-manifest':'manifest', '--operational-notes':'notes',
        '--session':'2'.repeat(32), '--actor-id':'actor-3',
      }, path => path === 'manifest' ? Buffer.from(noteManifest(bytes)) : bytes);
      if (!accept) await assert.rejects(read, {message:'invalid-operational-notes'});
      else if (empty) assert.equal(await read(), null);
      else {
        const rendered = await read();
        assert.equal(rendered, expected);
        assert.equal(createHash('sha256').update(rendered, 'utf8').digest('hex'), expected_sha256);
      }
    });
  }
});


async function writeNotes(paths, dir, corrupt = false) {
  const lineageKey = createHash('sha256').update(JSON.stringify(['fixture', 'fixture'])).digest('hex').slice(0, 32);
  const note = {schema:'operational-notes/2', lineage_key:lineageKey, world:'fixture', lineage:'fixture',
    revision:1, parent_sha256:null, max_tokens:2048, token_count:136, rejection_ledger:[], records:[{
      id:'fixture-note', polarity:'success', authority_tier:'OBSERVED_VERIFIED', status:'active',
      precondition:'The fixture presents a green tile', guidance:privateGuidance,
      provenance:{root_cause:'Missed tile', rationale:'Check color', predicted_vs_observed:'Green tile', model_id:'fixture'},
      temporal_anchor:{session:'2'.repeat(32), op_seq:1, source_id:'2'.repeat(32) + '-1',
        source_sha256:'b'.repeat(64), observed_wall:1.5, clock_label:null},
      created_revision:1, last_verified_revision:1,
    }]};
  const data = JSON.stringify(note);
  await writeFile(join(dir, 'operational-notes.json'), corrupt ? '{ corrupt' : data, {mode:0o600});
  await writeFile(join(dir, 'frozen.json'), noteManifest(data), {mode:0o600});
  await configureBoardRun(paths, {...cutRoute, model:{contextWindow:40_000}});
}

test('the CLI checks private Notes bytes before parsing or contacting the broker', async t => {
  const run = await cli(t, () => assert.fail('Notes mismatch must prevent a broker request'),
    {}, ['observe'], noteArgs, (paths, dir) => writeNotes(paths, dir, true));
  assert.equal((await run.finished)[0], 1);
  assert.equal(run.read().events.at(-1).reason, 'operational-notes-sha256-mismatch');
});

test('the CLI delivers hash-bound private Notes as a separate part across a context cut', async t => {
  const payloads = [];
  const run = await cli(t, async (req, res) => {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    payloads.push(JSON.parse(Buffer.concat(chunks)));
    if (payloads.length <= 2) {
      await serveReply(res, reply(null, [['observe', {}]], {cost:0}));
    } else {
      await serveReply(res, reply(null, [['player_finish', {
        disposition:'task_complete', report:'Done', source_ids:[], control_id:null}]]));
    }
  }, {}, ['observe'], noteArgs, writeNotes);
  assert.equal((await run.finished)[0], 0, JSON.stringify(run.read()));
  const events = run.read().events;
  assert.ok(events.some(row => row.type === 'context-cut' && row.outcome === 'cut'));
  const messagesWithNotes = payload => payload.messages.filter(row => JSON.stringify(row).includes(privateGuidance));
  for (const payload of payloads) {
    const [part, ...rest] = messagesWithNotes(payload);
    assert.deepEqual(rest, []);
    assert.equal(part.role, 'user');
    assert.match(JSON.stringify(part), /NON-AUTHORITATIVE OPERATIONAL NOTES/);
    assert.doesNotMatch(JSON.stringify(part), /Offline mission|BEGIN FALLIBLE KNOWLEDGE/);
    assert.deepEqual(part, messagesWithNotes(payloads[0])[0]);
  }
  assert.doesNotMatch(await readFile(run.paths.prompt, 'utf8'), new RegExp(privateGuidance));
  assert.doesNotMatch(JSON.stringify(events), new RegExp(privateGuidance));
});
