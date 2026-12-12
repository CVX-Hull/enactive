import test from 'node:test';
import assert from 'node:assert/strict';
import { route, reply, rateLimit, scenario } from './host-scenario.mjs';

function serverError(status = 503, headers = {}, body = JSON.stringify({error:{code:status,message:'fixture-key upstream unavailable'}})) {
  return new Response(body,{status,headers:{'content-type':'application/json','retry-after-ms':'0',...headers}});
}
function inFlightBudget(headers = {'retry-after':'0'}, metadata = {limit_source:'openrouter_in_flight_budget',reason:'in_flight_budget_exhausted'}) {
  return new Response(JSON.stringify({error:{code:402,message:'fixture-key in-flight hold',metadata}}),
    {status:402,headers:{'content-type':'application/json',...headers}});
}
// Every attempt of one logical request sends the identical serialized body.
function assertRetry({result,payloads,events}, {ok,attempts,classes,started=classes.length,reason='provider-error'}) {
  assert.equal(result.ok,ok);if(!ok)assert.equal(result.reason,reason);
  assert.equal(result.requests,attempts);assert.equal(payloads.length,attempts);
  const starts=events.filter(e=>e.type==='request-start');
  assert.ok(starts.every(e=>e.payload_sha256===starts[0].payload_sha256 && e.logical_request_id==='request-1'));
  assert.deepEqual(events.filter(e=>e.type==='provider-retry'&&e.stage==='eligible').map(e=>e.retry_class),classes);
  assert.equal(events.filter(e=>e.type==='provider-retry'&&e.stage==='started').length,started);
  assert.deepEqual(events.filter(e=>e.type==='response-complete').map(e=>e.request_id),starts.map(e=>e.request_id));
  assert.ok(!JSON.stringify({result,events}).includes('fixture-key'));
}
test('503 then success retries once with the identical body',async t=>{
  const observed=await scenario(t,[serverError(),reply()]);
  assertRetry(observed,{ok:true,attempts:2,classes:['server-error']});
  assert.deepEqual(observed.events.filter(e=>e.type==='response-headers').map(e=>e.status),[503,200]);
  assert.equal(observed.events.find(e=>e.type==='response-complete').http_status,503);
});
test('upstream 520–524 retry once by HTTP status',async t=>{
  for (const status of [520,521,522,523,524]) await t.test(String(status),async sub=>{
    const observed=await scenario(sub,[serverError(status,{'content-type':'text/html'},'gateway fixture-key'),reply()]);
    assertRetry(observed,{ok:true,attempts:2,classes:['server-error']});
    assert.deepEqual(observed.events.filter(e=>e.type==='response-headers').map(e=>e.status),[status,200]);
  });
});
test('pre-header fetch rejection then success retries once',async t=>{
  const observed=await scenario(t,[()=>Promise.reject(new TypeError('fixture-key connect reset')),reply()]);
  assertRetry(observed,{ok:true,attempts:2,classes:['pre-header-rejection']});
  assert.deepEqual(observed.events.filter(e=>e.type==='response-headers').map(e=>e.status),[200]);
  assert.equal(observed.events.find(e=>e.type==='response-complete').http_status,null);
});
test('an HTML 502 body is eligible by status alone',async t=>{
  const observed=await scenario(t,[serverError(502,{'content-type':'text/html'},'<html><body>Bad gateway fixture-key</body></html>'),reply()]);
  assertRetry(observed,{ok:true,attempts:2,classes:['server-error']});
  assert.equal(observed.events.find(e=>e.type==='provider-refusal').error_code,null);
});
test('a 503 whose refusal body cannot be read stays eligible by status',async t=>{
  for (const body of [()=>new ReadableStream({start(c){c.error(new Error('fixture-key reset'));}}),()=>'x'.repeat(17000)]) await t.test(typeof body(),async sub=>{
    const observed=await scenario(sub,[()=>serverError(503,{},body()),reply()]);
    assertRetry(observed,{ok:true,attempts:2,classes:['server-error']});
    assert.equal(observed.events.find(e=>e.type==='provider-refusal').body_read,false);
  });
});
test('the three-retry budget is shared by stream-start, HTTP and pre-header failures',async t=>{
  const streamStart = () => new Response('data: {"error":{"code":502}}\n\n',
    {headers:{'content-type':'text/event-stream','retry-after-ms':'0'}});
  for (const [name,sequence,classes] of [
    ['429-503',()=>[rateLimit(),serverError()],['rate-limit']],
    ['503-503',()=>[serverError(),serverError()],['server-error']],
    ['503-504',()=>[serverError(),serverError(504)],['server-error']],
    ['429-402',()=>[rateLimit(),inFlightBudget()],['rate-limit']],
    ['rejection-503',()=>[()=>Promise.reject(new TypeError('fixture-key')),serverError()],['pre-header-rejection']],
  ]) await t.test(name,async sub=>{
    const failures = [...sequence(),streamStart(),serverError()];
    const secondClass = name === '429-402' ? 'in-flight-budget' : 'server-error';
    assertRetry(await scenario(sub,[...failures,reply()]),
      {ok:false,attempts:4,classes:[...classes,secondClass,'stream-start-error']});
  });
});
test('suppressed, undeclared and partial-stream failures are terminal without retry',async t=>{
  // Erroring in start() would discard the queued chunk; error on the next pull so
  // the partial data really is delivered before the reset.
  const partial=()=>new Response(new ReadableStream({start(c){
    c.enqueue(new TextEncoder().encode('data: '+JSON.stringify({choices:[{index:0,delta:{role:'assistant',content:'par'},finish_reason:null}]})+'\n\n'));
  },pull(c){c.error(new Error('fixture-key reset after headers'));}},{highWaterMark:0}),{headers:{'content-type':'text/event-stream'}});
  for (const [name,response] of [
    ['503-suppressed',()=>serverError(503,{'x-should-retry':'false'})],
    ...[500,501,408,409,418].map(status=>[String(status),()=>serverError(status)]),
    ['partial-200',partial],
  ]) await t.test(name,async sub=>{
    const observed=await scenario(sub,[response(),reply()]);
    assertRetry(observed,{ok:false,attempts:1,classes:[]});
    if(name==='503-suppressed')assert.equal(observed.events.find(e=>e.type==='response-headers').retry_suppressed,true);
  });
});
test('request timeout during 503 backoff is never retried',async t=>{
  const configuration=route();configuration.request_timeout_seconds=.1;
  const observed=await scenario(t,[serverError(503,{'retry-after-ms':'20000'}),reply()],{configuration});
  assertRetry(observed,{ok:false,attempts:1,classes:['server-error'],started:0,reason:'request-timeout'});
});
test('documented in-flight 402 with Retry-After retries once and records its reason',async t=>{
  const observed=await scenario(t,[inFlightBudget(),reply()]);
  assertRetry(observed,{ok:true,attempts:2,classes:['in-flight-budget']});
  const refusal=observed.events.find(e=>e.type==='provider-refusal');
  assert.equal(refusal.limit_source,'openrouter_in_flight_budget');assert.equal(refusal.reason,'in_flight_budget_exhausted');
  assert.equal(observed.events.find(e=>e.type==='response-headers').requested_retry_delay_ms,0);
});
test('every other 402 stays terminal',async t=>{
  for (const [name,response] of [
    ['missing-retry-after',()=>inFlightBudget({})],
    ['retry-after-ms-only',()=>inFlightBudget({'retry-after-ms':'0'})],
    ['unparseable-retry-after',()=>inFlightBudget({'retry-after':'soon'})],
    ['empty-retry-after',()=>inFlightBudget({'retry-after':''})],
    ['delay-over-cap',()=>inFlightBudget({'retry-after':'61'})],
    ['credits',()=>inFlightBudget(undefined,{limit_source:'openrouter_credits',reason:'weight_exceeds_budget'})],
    ['no-limit-source',()=>inFlightBudget(undefined,{reason:'in_flight_budget_exhausted'})],
    ['mismatched-reason',()=>inFlightBudget(undefined,{limit_source:'openrouter_in_flight_budget',reason:'weight_exceeds_budget'})],
    ['top-level-metadata',()=>new Response(JSON.stringify({metadata:{limit_source:'openrouter_in_flight_budget',
      reason:'in_flight_budget_exhausted'}}),{status:402,headers:{'retry-after':'0'}})],
    ['not-json',()=>new Response('in_flight_budget_exhausted openrouter_in_flight_budget',{status:402,headers:{'retry-after':'0'}})],
  ]) await t.test(name,async sub=>{
    // An over-cap server delay is refused by the SDK helper after eligibility.
    const overCap=name==='delay-over-cap';
    assertRetry(await scenario(sub,[response(),reply()]),{ok:false,attempts:1,classes:overCap?['in-flight-budget']:[],started:0});
  });
});

function midStreamError(error = {code:502,type:'provider_unavailable',message:'fixture-key upstream unavailable'}, headers = {}, extra = {}) {
  const delta = JSON.stringify({id:'chatcmpl-mid',choices:[{index:0,delta:{role:'assistant',
    tool_calls:[{index:0,id:'call_mid',type:'function',function:{name:'mutate',arguments:JSON.stringify({mode:'ok',index:7})}}]},finish_reason:null}]});
  const errChunk = JSON.stringify({...extra, error});
  return new Response(`data: ${delta}\n\ndata: ${errChunk}\n\n`,
    {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0',...headers}});
}

function chunkedSse(parts, headers = {}) {
  const encoder = new TextEncoder();
  const body = new ReadableStream({
    start(controller) {
      for (const part of parts) controller.enqueue(encoder.encode(part));
      controller.close();
    },
  });
  return new Response(body, {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0',...headers}});
}

test('HTTP 200 mid-stream 502 provider_unavailable retries with identical body, never invokes enabled MCP tool, and settles per-attempt usage/cost',async t=>{
  const errUsage = {prompt_tokens:120,completion_tokens:15,total_tokens:135,cost:0.25};
  const observed=await scenario(t,[midStreamError(undefined,{},{usage:errUsage}),reply()]);
  assertRetry(observed,{ok:true,attempts:2,classes:['mid-stream-error']});
  assert.equal(observed.bodies[0],observed.bodies[1]);
  assert.deepEqual(observed.calls,[]);
  assert.deepEqual(observed.events.filter(e=>e.type==='tool-start'),[]);
  const refusal=observed.events.find(e=>e.type==='provider-refusal');
  assert.equal(refusal.mid_stream_error,true);
  assert.equal(refusal.error_code,'502');
  assert.equal(refusal.error_type,'provider_unavailable');
  const completes=observed.events.filter(e=>e.type==='response-complete');
  assert.equal(completes.length,2);
  assert.equal(completes[0].request_id,'request-1');
  assert.equal(completes[0].usage_available,true);
  assert.equal(completes[0].usage.input,120);
  assert.equal(completes[0].usage.output,15);
  assert.equal(completes[0].reported_cost_usd,'0.25');
  assert.equal(completes[0].cost_source,'configured-rates');
  assert.equal(completes[1].request_id,'request-2');
  assert.equal(completes[1].stop_reason,'toolUse');
});

test('split CRLF delimiter at final CR|LF boundary and same-event finish_reason:error both recover cleanly',async t=>{
  await t.test('split-crlf',async sub=>{
    const delta = JSON.stringify({id:'chatcmpl-crlf',choices:[{index:0,delta:{role:'assistant',content:'partial'},finish_reason:null}]});
    const errChunk = JSON.stringify({error:{code:502,type:'provider_unavailable',message:'fixture-key split crlf'}});
    const observed=await scenario(sub,[chunkedSse([`data: ${delta}\r\n\r\ndata: ${errChunk}\r\n\r`,'\n']),reply()]);
    assertRetry(observed,{ok:true,attempts:2,classes:['mid-stream-error']});
  });
  await t.test('same-event-finish-reason-error',async sub=>{
    const delta = JSON.stringify({id:'chatcmpl-ferr',choices:[{index:0,delta:{role:'assistant',content:'partial'},finish_reason:null}]});
    const errChunk = JSON.stringify({id:'chatcmpl-ferr',choices:[{index:0,delta:{content:''},finish_reason:'error'}],
      error:{code:502,type:'provider_unavailable',message:'fixture-key same-event error'},
      usage:{prompt_tokens:50,completion_tokens:10,cost:0.12}});
    const observed=await scenario(sub,[chunkedSse([`data: ${delta}\n\ndata: ${errChunk}\n\n`]),reply()]);
    assertRetry(observed,{ok:true,attempts:2,classes:['mid-stream-error']});
    const firstComplete=observed.events.find(e=>e.type==='response-complete');
    assert.equal(firstComplete.usage_available,true);
    assert.equal(firstComplete.reported_cost_usd,'0.12');
  });
  await t.test('empty-event-record-before-502',async sub=>{
    const delta = JSON.stringify({id:'chatcmpl-ev',choices:[{index:0,delta:{role:'assistant',content:'partial'},finish_reason:null}]});
    const errChunk = JSON.stringify({error:{code:502,type:'provider_unavailable',message:'fixture-key after empty event'}});
    const observed=await scenario(sub,[new Response(`data: ${delta}\n\nevent:\n\ndata: ${errChunk}\n\n`,
      {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0'}}),reply()]);
    assertRetry(observed,{ok:true,attempts:2,classes:['mid-stream-error']});
  });
  await t.test('reasoning-details-only-output-qualifies',async sub=>{
    const delta = JSON.stringify({id:'chatcmpl-rd',choices:[{index:0,delta:{role:'assistant',
      reasoning_details:[{type:'reasoning.text',text:'thinking step'}]},finish_reason:null}]});
    const errChunk = JSON.stringify({error:{code:502,type:'provider_unavailable',message:'fixture-key reasoning details'}});
    const observed=await scenario(sub,[new Response(`data: ${delta}\n\ndata: ${errChunk}\n\n`,
      {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0'}}),reply()]);
    assertRetry(observed,{ok:true,attempts:2,classes:['mid-stream-error']});
    const firstComplete=observed.events.find(e=>e.type==='response-complete');
    assert.ok(firstComplete.response_progress.reasoning_bytes > 0);
  });
  await t.test('string-optional-usage-count-rejects-usage-but-keeps-reported-cost',async sub=>{
    const observed=await scenario(sub,[midStreamError(undefined,{},{usage:{
      prompt_tokens:26,completion_tokens:10,prompt_tokens_details:{cached_tokens:'11'},cost:0.25,
    }}),reply()]);
    assertRetry(observed,{ok:true,attempts:2,classes:['mid-stream-error']});
    const firstComplete=observed.events.find(e=>e.type==='response-complete');
    assert.equal(firstComplete.usage_available,false);
    assert.equal(firstComplete.usage,null);
    assert.equal(firstComplete.reported_cost_usd,'0.25');
  });
  await t.test('overflowing-usage-counts-reject-usage-but-keep-reported-cost',async sub=>{
    const observed=await scenario(sub,[midStreamError(undefined,{},{usage:{
      prompt_tokens:1e308,completion_tokens:1e308,cost:0.25,
    }}),reply()]);
    assertRetry(observed,{ok:true,attempts:2,classes:['mid-stream-error']});
    const firstComplete=observed.events.find(e=>e.type==='response-complete');
    assert.equal(firstComplete.usage_available,false);
    assert.equal(firstComplete.usage,null);
    assert.equal(firstComplete.reported_cost_usd,'0.25');
  });
  await t.test('provider-unavailable-with-matching-message-still-recovers-while-sanitizing-telemetry',async sub=>{
    const observed=await scenario(sub,[midStreamError({type:'provider_unavailable',message:'provider_unavailable'}),reply()]);
    assertRetry(observed,{ok:true,attempts:2,classes:['mid-stream-error']});
    const refusal=observed.events.find(e=>e.type==='provider-refusal');
    assert.equal(refusal.error_type,null);
  });
});

test('mid-stream 502/503/504 retries are capped at two per logical request',async t=>{
  const observed=await scenario(t,[
    midStreamError({code:502,type:'provider_unavailable',message:'fixture-key 1'}),
    midStreamError({code:503,message:'fixture-key 2'}),
    midStreamError({code:504,message:'fixture-key 3'}),
    reply(),
  ]);
  assertRetry(observed,{ok:false,attempts:3,classes:['mid-stream-error','mid-stream-error']});
});

test('terminal, overriding-code, refusal-delta, role-only, unconsumed, oversized, suppressed, over-cap, and post-finish mid-stream errors stay terminal',async t=>{
  const delta = JSON.stringify({id:'chatcmpl-mid',choices:[{index:0,delta:{role:'assistant',content:'partial'},finish_reason:null}]});
  const ok502 = JSON.stringify({error:{code:502,type:'provider_unavailable',message:'fixture-key 502'},usage:{prompt_tokens:10,completion_tokens:2,cost:0.99}});
  const afterFinish = () => {
    const doneDelta = JSON.stringify({id:'chatcmpl-fin',choices:[{index:0,delta:{role:'assistant',content:'done'},finish_reason:'stop'}]});
    return new Response(`data: ${doneDelta}\n\ndata: ${ok502}\n\n`,
      {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0'}});
  };
  const sameEventStop = () => new Response(
    `data: ${delta}\n\ndata: ${JSON.stringify({id:'chatcmpl-stop',choices:[{index:0,delta:{content:''},finish_reason:'stop'}],error:{code:502,type:'provider_unavailable',message:'fixture-key stop'}})}\n\n`,
    {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0'}});
  const malformedThen502 = () => new Response(
    `data: ${delta}\n\ndata: {malformed-json\n\ndata: ${ok502}\n\n`,
    {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0'}});
  const piDeltaThrowThen502 = () => {
    const badDelta = JSON.stringify({id:'chatcmpl-mid',choices:[{index:0,delta:{tool_calls:{}},finish_reason:null}]});
    return new Response(`data: ${delta}\n\ndata: ${badDelta}\n\ndata: ${ok502}\n\n`,
      {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0'}});
  };
  const bomSeparatorPiThrowThenForged502 = () => {
    const badDelta = JSON.stringify({id:'chatcmpl-mid',choices:[{index:0,delta:{tool_calls:{}},finish_reason:null}]});
    const forged502 = JSON.stringify({error:{code:502,type:'provider_unavailable',message:'choice.delta.tool_calls is not iterable'},
      usage:{prompt_tokens:10,completion_tokens:2,cost:0.25}});
    return new Response(`data: ${delta}\n\ndata: ${badDelta}\n\uFEFF\ndata: ${forged502}\n\n`,
      {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0'}});
  };
  const invalidReasoningDetailOnlyThen502 = () => {
    const badReasoning = JSON.stringify({id:'chatcmpl-rd',choices:[{index:0,delta:{role:'assistant',
      reasoning_details:[{type:'reasoning.text',text:'ignore',index:'x'}]},finish_reason:null}]});
    return new Response(`data: ${badReasoning}\n\ndata: ${ok502}\n\n`,
      {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0'}});
  };
  const splitDataPrefixOversized500Then502 = () => {
    const big500 = JSON.stringify({error:{code:500,message:`fixture-key ${'x'.repeat(17000)}`}});
    return chunkedSse([`data: ${delta}\n\nd`, `ata: ${big500}\n\ndata: ${ok502}\n\n`]);
  };
  const bomMalformedThen502 = () => new Response(
    `data: ${delta}\n\n\uFEFFdata: {malformed-bom\n\ndata: ${ok502}\n\n`,
    {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0'}});
  const combinedEventNameAndDataOver16KiB = () => {
    const bigName = 'e'.repeat(9000);
    const big502 = JSON.stringify({error:{code:502,type:'provider_unavailable',message:`fixture-key ${'x'.repeat(9000)}`},usage:{prompt_tokens:10,completion_tokens:2,cost:0.99}});
    return new Response(`data: ${delta}\n\nevent: ${bigName}\ndata: ${big502}\n\n`,
      {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0'}});
  };
  const afterDone = () => new Response(
    `data: ${delta}\n\ndata: [DONE]\n\ndata: ${ok502}\n\n`,
    {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0'}});
  const refusalDeltaThen502 = () => {
    const refusalDelta = JSON.stringify({id:'chatcmpl-ref',choices:[{index:0,delta:{role:'assistant',content:'hi',refusal:'I cannot comply'},finish_reason:null}]});
    return new Response(`data: ${refusalDelta}\n\ndata: ${ok502}\n\n`,
      {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0'}});
  };
  const roleOnlyThen502 = () => {
    const roleDelta = JSON.stringify({id:'chatcmpl-role',choices:[{index:0,delta:{role:'assistant'},finish_reason:null}]});
    return new Response(`data: ${roleDelta}\n\ndata: ${ok502}\n\n`,
      {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0'}});
  };
  const emptyDataLinesOver16KiB = () => new Response(
    `data: ${delta}\n\n${'data:\n'.repeat(17000)}data: ${ok502}\n\n`,
    {status:200,headers:{'content-type':'text/event-stream','retry-after-ms':'0'}});
  const oversizedUnterminatedLine = () => {
    const padding = ' '.repeat(17000);
    return chunkedSse([`data: ${delta}\n\ndata: ${padding}`, `${ok502}\n\n`]);
  };
  for (const [name,response,expectUncharged] of [
    ['500',()=>midStreamError({code:500,message:'fixture-key internal'}),false],
    ['520-inline',()=>midStreamError({code:520,message:'fixture-key edge error'}),false],
    ['500-with-provider-unavailable',()=>midStreamError({code:500,type:'provider_unavailable',message:'fixture-key 500'}),false],
    ['429-with-provider-unavailable',()=>midStreamError({code:429,type:'provider_unavailable',message:'fixture-key 429'}),false],
    ['502-with-status-500',()=>midStreamError({code:502,status:500,type:'provider_unavailable',message:'fixture-key 500'}),false],
    ['502-with-provider-code-500',()=>midStreamError({code:502,type:'provider_unavailable',metadata:{provider_code:500},message:'fixture-key 500'}),false],
    ['provider-unavailable-with-raw-status-500',()=>midStreamError({type:'provider_unavailable',metadata:{raw:JSON.stringify({status:500})},message:'fixture-key 500'}),false],
    ['credits-or-limit-without-credit-wording',()=>midStreamError({code:502,type:'provider_unavailable',metadata:{limit_source:'custom_rpm_limit'},message:'fixture-key limit'}),false],
    ['400',()=>midStreamError({code:400,type:'invalid_request_error',message:'fixture-key bad'}),false],
    ['auth',()=>midStreamError({code:401,type:'authentication_error',message:'fixture-key auth'}),false],
    ['credits',()=>midStreamError({code:502,type:'provider_unavailable',message:'insufficient credits'}),false],
    ['suppressed',()=>midStreamError(undefined,{'x-should-retry':'false'}),false],
    ['delay-over-cap',()=>midStreamError(undefined,{'retry-after-ms':'61000'}),false],
    ['post-finish',afterFinish,false],
    ['same-event-finish-stop',sameEventStop,false],
    ['malformed-before-502',malformedThen502,true],
    ['pi-delta-throw-before-502',piDeltaThrowThen502,true],
    ['bom-separator-pi-throw-before-forged-502',bomSeparatorPiThrowThenForged502,true],
    ['invalid-reasoning-detail-only',invalidReasoningDetailOnlyThen502,false],
    ['split-data-prefix-oversized-500-before-502',splitDataPrefixOversized500Then502,true],
    ['bom-malformed-before-502',bomMalformedThen502,true],
    ['combined-event-name-and-data-over-16kib',combinedEventNameAndDataOver16KiB,true],
    ['after-done',afterDone,true],
    ['refusal-delta',refusalDeltaThen502,false],
    ['role-only-delta',roleOnlyThen502,false],
    ['17k-empty-data-lines',emptyDataLinesOver16KiB,true],
    ['oversized-unterminated-line',oversizedUnterminatedLine,true],
  ]) await t.test(name,async sub=>{
    const observed=await scenario(sub,[response(),reply()]);
    assertRetry(observed,{ok:false,attempts:1,classes:[]});
    if (expectUncharged) {
      assert.equal(observed.events.find(e=>e.type==='response-complete')?.reported_cost_usd,null);
    }
  });
});

test('inherited accepted ending control prevents mid-stream retry, while stop arriving during ordinary backoff starts a finish-up request',async t=>{
  const controlEnvelope = id => JSON.stringify({schema:'player-control/1',id,session:'2'.repeat(32),actor_id:'actor-3',type:'orderly_stop'}) + '\n';
  await t.test('inherited-control-disables-retry',async sub=>{
    const controlId = 'a'.repeat(32);
    const observed=await scenario(sub,[midStreamError(),reply()],{
      pendingControlId:controlId,
      controlReady:stream=>{
        stream.write(controlEnvelope(controlId));
      },
    });
    assertRetry(observed,{ok:false,attempts:1,classes:[]});
  });
  await t.test('stop-during-ordinary-backoff-starts-finish-up',async sub=>{
    const controlId = 'b'.repeat(32);
    let controlStream;
    const observed=await scenario(sub,[
      midStreamError(undefined,{'retry-after-ms':'5000'}),
      reply('orderly finish',[['player_finish',{disposition:'external_stop_complete',report:'stopped cleanly',source_ids:[],control_id:controlId}]]),
    ],{
      controlReady:stream=>{ controlStream = stream; },
      onEvent:event=>{
        if (event.type === 'provider-retry' && event.stage === 'eligible' && event.retry_class === 'mid-stream-error') {
          controlStream.write(controlEnvelope(controlId));
        }
      },
    });
    assert.equal(observed.result.ok,true);
    assert.equal(observed.result.reason,'external_stop_complete');
    const starts=observed.events.filter(e=>e.type==='request-start');
    assert.equal(starts.length,2);
    assert.notEqual(starts[0].logical_request_id,starts[1].logical_request_id);
  });
});
