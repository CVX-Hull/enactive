import test from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { createServer } from 'node:http';
import { mkdir, mkdtemp, readFile, writeFile, rm, stat, symlink } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { once } from 'node:events';
import { emptyWorkingState, serializeWorkingState, workingStateSha256 } from '../working-state.mjs';
import { board, node } from './board-fixture.mjs';
import { emptyKnowledge, png, reply } from './host-scenario.mjs';

const python=process.env.ENACTIVE_TEST_PYTHON;
const runner=fileURLToPath(new URL('../run.mjs',import.meta.url));
const fixture=fileURLToPath(new URL('../../../tests/fixtures/player_host_mcp.py',import.meta.url));
async function cli(t, handle, extraEnv = {}, enabledTools = ['observe'], extraArgs = () => [], setup = () => {}) {
  const dir=await mkdtemp(join(tmpdir(),'pi-host-cli-'));
  t.after(()=>rm(dir,{recursive:true,force:true}));
  const server=createServer(handle); server.listen(0,'127.0.0.1'); await once(server,'listening');
  t.after(()=>{server.closeAllConnections();server.close();});
  const model={id:'fixture',name:'fixture',api:'openai-completions',provider:'fixture',baseUrl:`http://127.0.0.1:${server.address().port}/v1`,input:['text','image'],reasoning:false,cost:{input:0,output:0,cacheRead:0,cacheWrite:0},contextWindow:10000,maxTokens:100};
  const route={schema:'player-host/14',reflection:null,endpoint_costs:null,context_cut:null,context_reserve_tokens:512,service_tier:'default',model,api_key_env:'CLI_FIXTURE_KEY',spend_limit_usd:'1',unpriced_request_usd:'0.25',max_context_images:4,context_image_block:1,request_timeout_seconds:5};
  const mcp={command:resolve(python),args:[fixture,join(dir,'log'),join(dir,'pid')],cwd:dir,enabled:true,required:true,enabled_tools:enabledTools,startup_timeout_sec:3,tool_timeout_sec:1};
  const paths={route:join(dir,'route.json'),mcp:join(dir,'mcp.json'),context:join(dir,'context.txt'),knowledge:join(dir,'delivered-knowledge.json'),prompt:join(dir,'prompt.txt'),final:join(dir,'final.txt'), boardIn:join(dir,'working-state.json'), boardOut:join(dir,'working-state-final.json')};
  await Promise.all([writeFile(paths.route,JSON.stringify(route)),writeFile(paths.mcp,JSON.stringify(mcp)),writeFile(paths.context,'Frozen player guide'),writeFile(paths.prompt,'Offline mission'),writeFile(paths.final,'reserved'),writeFile(paths.boardIn,serializeWorkingState(emptyWorkingState())),writeFile(paths.knowledge,JSON.stringify(emptyKnowledge()))]);
  await setup(paths, dir);
  const child=spawn(process.execPath,[runner,'run','--config',paths.route,'--mcp-config',paths.mcp,'--context',paths.context,'--prompt',paths.prompt,'--session','2'.repeat(32),'--actor-id','3'.repeat(32),'--pending-control-id','none','--delivered-knowledge',paths.knowledge,'--working-state',paths.boardIn,'--working-state-out',paths.boardOut,'--finish-reserve-usd','0','--model','fixture','--effort','off','--timeout-seconds','10','-o',paths.final,...await extraArgs(dir)],{cwd:dir,env:{PATH:process.env.PATH,CLI_FIXTURE_KEY:'sentinel-private-key',...extraEnv},stdio:['pipe','pipe','pipe']});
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
  const run=await cli(t,(_req,res)=>{res.writeHead(200,{'content-type':'text/event-stream'});res.end('data: '+JSON.stringify({id:'fixture',model:'fixture-backend',choices:[{index:0,delta:{role:'assistant',tool_calls:[{index:0,id:'finish',type:'function',function:{name:'player_finish',arguments:JSON.stringify({summary:'',board:{mode:'confirm',base_version:0},intent:'Report the fixture result',disposition:'task_complete',report:'final answer',source_ids:[],control_id:null})}}]},finish_reason:'tool_calls'}],usage:{prompt_tokens:11,completion_tokens:5,total_tokens:16,cost:0.000038}})+'\n\ndata: [DONE]\n\n');});
  const [code]=await run.finished;
  assert.equal(code,0);assert.equal(await readFile(run.paths.final,'utf8'),'final answer\n');
  const sink=run.read().events.at(-1).event_output;
  assert.ok(sink.events>0&&sink.bytes>0);
  assert.ok(sink.json_ms>=0&&sink.enqueue_ms>=0);
});

test('CLI accepts the optional update list once, whether or not the file exists yet, and refuses it repeated or misnamed',async t=>{
  const finish=(_req,res)=>{res.writeHead(200,{'content-type':'text/event-stream'});res.end('data: '+JSON.stringify({id:'fixture',model:'fixture-backend',choices:[{index:0,delta:{role:'assistant',tool_calls:[{index:0,id:'finish',type:'function',function:{name:'player_finish',arguments:JSON.stringify({summary:'',board:{mode:'confirm',base_version:0},intent:'Report the fixture result',disposition:'task_complete',report:'final answer',source_ids:[],control_id:null})}}]},finish_reason:'tool_calls'}],usage:{prompt_tokens:11,completion_tokens:5,total_tokens:16,cost:0.000038}})+'\n\ndata: [DONE]\n\n');};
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
  const args={summary:'Retain current context',intent:'Continue the fixture',board:{mode:'confirm',base_version:0}};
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
  const route={schema:'player-host/14',reflection:null,endpoint_costs:null,context_cut:null,context_reserve_tokens:512,service_tier:'default',model,api_key_env:'CLI_FIXTURE_KEY',spend_limit_usd:'1',unpriced_request_usd:'0.25',max_context_images:4,context_image_block:1,request_timeout_seconds:5};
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

test('CLI stages the Board privately and persists exact bytes before accepting finish', async t => {
  const carried = board([node(1, {title:'Retained task'})], {version:4, cut_count:2});
  const run = await cli(t, async (req, res) => {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    assert.match(Buffer.concat(chunks).toString(), /Retained task/);
    const response = reply(null, [['player_finish', {
      summary:'Next task', board:{mode:'edit', base_version:4, base_revs:[{id:'b1',rev:1}],
        ops:[{op:'update',id:'b1',patch:{title:'Revised task'}}]},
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
  assert.deepEqual([saved.version,saved.situation,saved.nodes[0].rev,saved.nodes[0].title], [5,'Next task',2,'Revised task']);
  assert.equal((await stat(run.paths.boardOut)).mode & 0o777, 0o600);
  const {events} = run.read();
  assert.equal(events.find(event => event.type === 'player-finish').working_state_sha256,workingStateSha256(saved));
  assert.doesNotMatch(JSON.stringify(events), /Retained task|Revised task|Next task/);
  assert.equal(events.at(-1).type, 'settled');
});

test('CLI marks ancestor Board pins stale for invalid PNGs and symlinked directories', async t => {
  const delivery = JSON.parse(await readFile(new URL('../../../tests/fixtures/delivered-knowledge-5/valid/wave2-full-delivery.json', import.meta.url)));
  const ids = [...new Set(delivery.facts.filter(fact => Object.hasOwn(fact.scope, 'world')
    && ['same','inherited'].includes(fact.branch_relation) && !fact.unverified_branch)
    .flatMap(fact => fact.citation_source_ids))].slice(0, 5);
  assert.equal(ids.length, 5);
  const original = Buffer.from(png, 'base64');
  const changed = Buffer.concat([original, Buffer.from('changed bytes')]);
  const invalid = Buffer.from('corrupt header');
  const digests = [original, original, invalid, original, original]
    .map(bytes => createHash('sha256').update(bytes).digest('hex'));
  let projected;
  const run = await cli(t, async (req, res) => {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const payload = JSON.parse(Buffer.concat(chunks));
    const content = payload.messages[1].content;
    const prompt = Array.isArray(content) ? content.map(part => part.text).join('') : content;
    projected = JSON.parse(prompt.split('BEGIN FALLIBLE KNOWLEDGE')[1].split('\n')[1]).strategic_board;
    res.writeHead(200, {'content-type':'text/event-stream'});
    res.end(await reply().text());
  }, {}, ['observe'], undefined, async (paths, dir) => {
    const actor = join(dir, 'actors', '001');
    const origin = '.runtime/ancestor';
    const linked = '.runtime/linked-ancestor';
    await mkdir(actor, {recursive:true});
    await mkdir(join(dir, origin, 'sources'), {recursive:true});
    await symlink('ancestor', join(dir, linked), 'dir');
    await symlink('sources', join(dir, origin, 'frames'), 'dir');
    paths.boardIn = join(actor, 'working-state.json');
    const boardState = board(ids.map((id, i) => node(i + 1, {refs:[{kind:'source_id', id}]})));
    const session_id = ids[0].split('-')[0];
    const index = {schema:'player-source-index/1', roots:{ancestor:{path:origin, session_id}, linked:{path:linked, session_id}},
      sources:Object.fromEntries(ids.map((id, i) => [id, {root:i === 3 ? 'linked' : 'ancestor',
        relpath:`${i === 4 ? 'frames' : 'sources'}/${id}.png`,
        source:{sha256:digests[i]}}]))};
    const images = [original, changed, invalid, original, original];
    await Promise.all([writeFile(paths.boardIn, serializeWorkingState(boardState)),
      writeFile(paths.knowledge, JSON.stringify(delivery)), writeFile(join(dir, 'source-index.json'), JSON.stringify(index)),
      ...ids.map((id, i) => writeFile(join(dir, origin, 'sources', `${id}.png`), images[i]))]);
  });
  assert.equal((await run.finished)[0], 0);
  const badges = new Map(projected.rows.map(row => [row.refs[0].id, row.refs[0].premise]));
  assert.deepEqual(ids.map(id => badges.get(id)), ['ok', 'stale', 'stale', 'stale', 'stale']);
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
