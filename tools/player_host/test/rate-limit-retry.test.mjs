import test from 'node:test';
import assert from 'node:assert/strict';
import { route, reply, rateLimit, scenario, eventStream } from './host-scenario.mjs';

test('eligible 429 consumes a separate attempt with identical context and one tool execution',async t=>{
  const {result,events,payloads,calls}=await scenario(t,[
    rateLimit({type:'rate_limit_error',message:'Rate limited; fixture-key private upstream text'}),
    reply(null,[['mutate',{mode:'ok',index:1}]]),reply()]);
  assert.equal(result.ok,true);assert.equal(result.requests,3);
  assert.deepEqual(payloads[0],payloads[1]);
  assert.ok(payloads.every(payload=>!JSON.stringify(payload).includes('charged before this request')));
  const starts=events.filter(e=>e.type==='request-start');
  assert.deepEqual(starts.map(e=>e.request_id),['request-1','request-2','request-3']);
  assert.equal(starts[0].payload_sha256,starts[1].payload_sha256);
  assert.deepEqual(events.filter(e=>e.type==='response-headers').map(e=>e.status),[429,200,200]);
  const completed=events.filter(e=>e.type==='response-complete');
  assert.deepEqual(completed.map(e=>e.request_id),starts.map(e=>e.request_id));
  assert.equal(completed[0].http_status,429);assert.equal(completed[0].usage,null);
  assert.equal(completed[0].usage_available,false);assert.equal(completed[0].cost_source,null);
  assert.equal(completed[1].usage_available,true);
  assert.deepEqual(calls.map(c=>[c.index,c.phase]),[[1,'start'],[1,'end']]);
  assert.equal(events.find(e=>e.type==='tool-start').request_id,'request-2');
  assert.ok(!JSON.stringify({result,events}).includes('fixture-key'));
});

test('a stream that fails before its first data event is retried once',async t=>{
  const keepAlive=': OPENROUTER PROCESSING\n\n'.repeat(3);
  for (const failed of [keepAlive+'data: {"error":{"message":"Upstream error","code":502}}\n\n', keepAlive]) {
    const {result,events}=await scenario(t,[eventStream(failed),reply()]);
    assert.equal(result.ok,true);assert.equal(result.requests,2);
    assert.equal(events.find(e=>e.type==='provider-retry').retry_class,'stream-start-error');
  }
});
/** An event stream delivered as exactly these chunks. */
function chunkedStream(chunks) {
  const encoder=new TextEncoder();
  let next=0;
  return new Response(new ReadableStream({
    pull(controller) { if (next<chunks.length) controller.enqueue(encoder.encode(chunks[next++])); else controller.close(); },
  }),{headers:{'content-type':'text/event-stream'}});
}
test('the first event is read the same wherever chunk boundaries fall',async t=>{
  // R-REGRESSION (#946): the peek matched one data line per event over a text whose lone CRs became LFs chunk by
  // chunk, so a CR LF split across chunks or a two-line data field hid a stream-start error from the retry.
  const error=['data: {"error":{"message":"Upstream error",','data: "code":502}}'];
  for (const chunks of [
    [error[0]+'\r','\n'+error[1]+'\r\n','\r\n'],
    [error[0]+'\n'+error[1].slice(0,9),error[1].slice(9)+'\n','\n'],
    [': keep-alive\r\n\r\n'+error[0]+'\r',`\n${error[1]}\r`,'\r'],
  ]) await t.test(JSON.stringify(chunks),async sub=>{
    const {result,events}=await scenario(sub,[chunkedStream(chunks),reply()]);
    assert.equal(result.ok,true);assert.equal(result.requests,2);
    assert.equal(events.find(e=>e.type==='provider-retry').retry_class,'stream-start-error');
  });
});
test('a retry retains the charge returned by the failed first attempt',async t=>{
  const body=JSON.stringify({error:{message:'Upstream error',code:502},usage:{cost:0.25}});
  for (const failed of [eventStream(`data: ${body}\n\n`),new Response(body,{status:502,headers:{'retry-after-ms':'0'}})]) {
    const {result,events}=await scenario(t,[failed,reply()]);
    assert.equal(result.ok,true);
    assert.equal(result.requests,2);
    const settlement=events.find(e=>e.type==='settled');
    assert.equal(settlement.spent_usd,'0.250038');
    assert.equal(settlement.unpriced_requests,0);
    assert.deepEqual(events.filter(e=>e.type==='response-complete').map(e=>e.reported_cost_usd),['0.25','0.000038']);
  }
});
test('a stream error after delivered data is not retried',async t=>{
  const first={id:'fixture-response',model:'fixture-backend',choices:[{index:0,delta:{role:'assistant',content:'partial'},finish_reason:null}]};
  const late=eventStream('data: '+JSON.stringify(first)+'\n\ndata: {"error":{"message":"Upstream error","code":502}}\n\n');
  const {result,events}=await scenario(t,[late,reply()]);
  assert.equal(result.ok,false);assert.equal(result.requests,1);
  assert.ok(!events.some(e=>e.type==='provider-retry'));
});
test('repeated stream-start errors stop after four charged attempts',async t=>{
  const failed=()=>streamError({message:'Upstream error',code:502},{usage:{cost:0.25}});
  const {result,payloads,events}=await scenario(t,[failed,failed,failed,failed,reply()]);
  assert.equal(result.reason,'provider-error');assert.equal(result.requests,4);assert.equal(payloads.length,4);
  assert.deepEqual(events.filter(e=>e.type==='response-complete').map(e=>e.reported_cost_usd),['0.25','0.25','0.25','0.25']);
  assert.equal(events.find(e=>e.type==='settled').spent_usd,'1');
});

function streamError(error, {usage, headers} = {}) {
  return new Response(`data: ${JSON.stringify({error,usage})}\n\n`,
    {headers:{'content-type':'text/event-stream','retry-after-ms':'0',...headers}});
}

// R-PROVIDER-FAILURE, R-KEY-LEAK and R-OVERSPEND: reproduce #1142's recorded
// wire size and pre-output failure with synthetic identifiers, no live traffic.
test('every 431-byte stream-start refusal is parsed, closed and accounted for',async t=>{
  const privateMessage = 'private upstream error text fixture-key';
  const error = {message:privateMessage, code:502, metadata:{
    provider_name:'Fixture Endpoint', error_type:'upstream_unavailable',
    provider_code:'backend_unavailable', reason:'upstream_unavailable',
    raw:'private upstream response body',
  }};
  const serialize = () => `data: ${JSON.stringify({error})}\n\n`;
  error.metadata.raw += 'x'.repeat(431 - Buffer.byteLength(serialize()));
  const bytes = new TextEncoder().encode(serialize());
  assert.equal(bytes.length,431);
  for (const recover of [true,false]) await t.test(recover ? 'recovery' : 'terminal',async sub=>{
    let cancelled = 0;
    const failed = () => new Response(new ReadableStream({
      start(controller) { controller.enqueue(bytes); },
      cancel() { cancelled++; return new Promise(()=>{}); },
    }),{headers:{'content-type':'text/event-stream','retry-after-ms':'0'}});
    const failures = recover ? 3 : 4;
    const configuration = {...route(),unpriced_request_usd:'0.4096'};
    const {result,events,bodies} = await scenario(sub,[...Array(failures).fill(failed),reply()],{configuration});
    assert.equal(result.reason,recover ? 'task_complete' : 'provider-error');
    assert.equal(result.requests,4);
    assert.equal(cancelled,failures);
    assert.ok(bodies.every(body=>body===bodies[0]));
    const refusals = events.filter(e=>e.type==='provider-refusal');
    const completions = events.filter(e=>e.type==='response-complete');
    assert.equal(refusals.length,failures);
    assert.equal(completions.length,4);
    for (const [i,event] of refusals.entries()) {
      const {type,monotonic_ms,wall_time,...diagnostic} = event;
      assert.deepEqual(diagnostic,{request_id:`request-${i+1}`,status:200,body_read:true,stream_start_error:true,
        refusal_class:'upstream-provider',provider_name:'Fixture Endpoint',error_type:'upstream_unavailable',
        error_code:'502',provider_error_code:'backend_unavailable',reason:'upstream_unavailable',limit_source:null});
      const completion = completions[i];
      assert.equal(completion.request_id,event.request_id);
      assert.equal(completion.response_progress.body_bytes,431);
      assert.equal(completion.response_progress.provider_events,0);
      assert.equal(completion.cost_counted_as,'unpriced');
      assert.equal(completion.reported_cost_usd,null);
      assert.equal(completion.counted_cost_usd,null);
    }
    const settlement = events.at(-1);
    assert.equal(settlement.unpriced_requests,failures);
    assert.equal(settlement.spent_usd,recover ? '0.000038' : '0');
    const trace = JSON.stringify({result,events});
    for (const value of [privateMessage,'private upstream response body','fixture-key']) assert.ok(!trace.includes(value));
  });
});

test('terminal stream-start evidence wins over upstream attribution and rate-limit wording',async t=>{
  for (const [name,error,refusalClass,headers] of [
    ['moderation',{metadata:{reasons:['content_filter'],flagged_input:'private input'}},'moderation'],
    ['auth',{code:401,metadata:{provider_code:'invalid_api_key'}},'auth'],
    ['forbidden',{message:'Forbidden'},'auth'],
    ['invalid-request',{type:'invalid_request_error'},'unknown'],
    ['invalid-arguments',{code:'invalid_arguments',message:'Invalid arguments'},'unknown'],
    ['bad-request',{code:400},'unknown'],
    ['http-400',{message:'Upstream returned HTTP 400'},'unknown'],
    ['context',{metadata:{raw:'{"error":{"code":"context_length_exceeded"}}'}},'unknown'],
    ...['billing','credits','quota','payment','spend','account','key'].map(kind=>
      [kind,{metadata:{provider_code:`${kind}_limit_exceeded`}},'credits-or-limit']),
    ['suppressed',{code:429},'credits-or-limit',{'x-should-retry':'false'}],
  ]) await t.test(name,async sub=>{
    const failure = streamError({message:'fixture-key; too many requests',...error,
      metadata:{provider_name:'Fixture Endpoint',...error.metadata}},{headers});
    const {result,events} = await scenario(sub,[failure,reply()]);
    assert.equal(result.reason,'provider-error');
    assert.equal(result.requests,1);
    assert.equal(events.some(e=>e.type==='provider-retry'),false);
    const [refusal] = events.filter(e=>e.type==='provider-refusal');
    assert.equal(refusal.stream_start_error,true);
    assert.equal(refusal.refusal_class,refusalClass);
    assert.ok(!JSON.stringify({result,events}).includes('fixture-key'));
  });
});

// R-PROVIDER-FAILURE and R-OVERSPEND: account limits must end either response path before another attempt.
test('OpenRouter spend and usage limits stop retries on both response paths',async t=>{
  for (const limit_source of ['openrouter_spend','openrouter_spending','openrouter_usage']) {
    const error = {code:429,metadata:{limit_source}};
    for (const [name,failure] of [['stream start',streamError(error)],['HTTP 429',rateLimit(error)]]) {
      await t.test(`${limit_source} on ${name}`,async sub=>{
        const {result,events} = await scenario(sub,[failure,reply()]);
        assert.equal(result.reason,'provider-error');
        assert.equal(result.requests,1);
        assert.equal(events.some(e=>e.type==='provider-retry'),false);
      });
    }
  }
});

test('stream-start 429 deferrals retain rate-limit identifiers without echoing credentials',async t=>{
  const {result,events} = await scenario(t,[streamError({code:429, type:'rate_limit_error',
    metadata:{provider_name:'Fixture Endpoint',provider_code:'throttled-fixture-key',
      limit_source:'shared_pool',reason:'capacity_busy',raw:'private upstream response body'}}),reply()]);
  assert.equal(result.ok,true);
  assert.equal(result.requests,2);
  const refusal = events.find(e=>e.type==='provider-refusal');
  assert.deepEqual([refusal.refusal_class,refusal.error_type,refusal.error_code,refusal.provider_error_code,
    refusal.limit_source,refusal.reason],['credits-or-limit','rate_limit_error','429',null,'shared_pool','capacity_busy']);
  assert.ok(!JSON.stringify({result,events}).includes('fixture-key'));
});
test('unpriced stream-start attempts use the full configured bound before retry admission',async t=>{
  const failed = () => streamError({code:502});
  const configuration = {...route(),unpriced_request_usd:'0.4096',spend_limit_usd:'1.3'};
  const controller = new AbortController();
  const {result,events} = await scenario(t,[failed,failed,reply()],{
    configuration,finishReserveUsd:'0.1',signal:controller.signal,
    onEvent:event=>{if (event.type === 'spend-reserve-reached') controller.abort();},
  });
  // The first two $0.4096 bounds and the proposed third leave less than $0.10.
  assert.equal(result.reason,'cancelled');
  assert.equal(result.requests,2);
  const reserve = events.find(e=>e.type==='spend-reserve-reached');
  assert.equal(reserve.unpriced_bound_usd,'0.4096');
  assert.equal(reserve.spent_usd,'0');
  assert.equal(events.at(-1).unpriced_requests,2);
});

test('message-less OpenRouter admission-control 429 is retried once',async t=>{
  const {result,events}=await scenario(t,[
    rateLimit({code:429,metadata:{limit_source:'openrouter_admission_control'}}),reply()]);
  assert.equal(result.ok,true);assert.equal(result.requests,2);
  assert.deepEqual(events.filter(e=>e.type==='response-headers').map(e=>e.status),[429,200]);
  assert.equal(events.find(e=>e.type==='provider-retry').retry_class,'rate-limit');
  // Balance wording under admission control stays transient while refill catches up.
  const balance=await scenario(t,[
    rateLimit({code:429,message:'Insufficient credits; add credits to continue',metadata:{limit_source:'openrouter_admission_control'}}),reply()]);
  assert.equal(balance.result.ok,true);assert.equal(balance.result.requests,2);
  // Authorization and malformed-request errors stay terminal even under admission control.
  for (const message of ['Invalid API key','Malformed request','Context length exceeded']) {
    const terminal=await scenario(t,[
      rateLimit({code:429,message,metadata:{limit_source:'openrouter_admission_control'}}),reply()]);
    assert.equal(terminal.result.ok,false);assert.equal(terminal.result.requests,1);
  }
});
test('repeated 429 stops after exactly four attempts',async t=>{
  const {result,payloads,events,calls}=await scenario(t,[rateLimit(),rateLimit(),rateLimit(),rateLimit(),reply()]);
  assert.equal(result.ok,false);assert.equal(result.reason,'provider-error');
  assert.equal(result.requests,4);assert.equal(payloads.length,4);assert.equal(calls.length,0);
  assert.deepEqual(events.filter(e=>e.type==='response-complete').map(e=>e.request_id),['request-1','request-2','request-3','request-4']);
});
test('top-level 429 message does not authorize a retry', async t => {
  const refusal = new Response(JSON.stringify({message:'Too many requests'}), {status:429,
    headers:{'content-type':'application/json', 'retry-after-ms':'0'}});
  const {result, bodies, events} = await scenario(t, [refusal, reply()]);
  assert.equal(result.reason, 'provider-error');
  assert.equal(bodies.length, 1);
  assert.equal(events.some(event => event.type === 'provider-retry'), false);
});
test('quota, authorization and malformed 429 errors remain terminal despite retry-looking text',async t=>{
  for (const error of [
    {code:'insufficient_quota',message:'Rate limited'},
    {type:'quota_exceeded',message:'Rate limited'},
    {code:429,message:'Rate limited',metadata:{error_type:'quota_exceeded'}},
    {code:429,message:'Rate limit exceeded',metadata:{limit_source:'openrouter_credits'}},
    {type:'authentication_error',code:'invalid_api_key',message:'Rate limit exceeded'},
    {type:'auth_error',message:'Rate limit exceeded'},
    {type:'invalid_request_error',code:'invalid_parameter',message:'HTTP 429'},
    {type:'rate_limit_error',message:'Invalid API key; too many requests'},
    {message:'Billing limit reached; rate limit exceeded'},
    {message:'Quota exhausted; too many requests'},
    {message:'Payment required; too many requests'},
    {message:'Your account has exhausted its credits. Rate limit exceeded.'},
    {message:'Unknown fixture-key private detail'},
  ]) await t.test(JSON.stringify(error),async sub=>{
    const {result,payloads,events}=await scenario(sub,[rateLimit(error),reply()]);
    assert.equal(result.reason,'provider-error');assert.equal(result.requests,1);assert.equal(payloads.length,1);
    assert.ok(!JSON.stringify({result,events}).includes('fixture-key'));
  });
});
test('retry suppression header and excessive server delay do not send another attempt',async t=>{
  for (const headers of [{'x-should-retry':'false'},{'retry-after-ms':'61000'}]) await t.test(JSON.stringify(headers),async sub=>{
    const {result,payloads,events}=await scenario(sub,[rateLimit(undefined,headers),reply()]);
    assert.equal(result.reason,'provider-error');assert.equal(result.requests,1);assert.equal(payloads.length,1);
    assert.equal(events.filter(e=>e.type==='response-complete').length,1);
    const observed=events.find(e=>e.type==='response-headers');
    assert.equal(observed.requested_retry_delay_ms,headers['retry-after-ms'] === '61000' ? 61000 : 0);
    assert.equal(observed.retry_suppressed,headers['x-should-retry'] === 'false');
    assert.equal(observed.max_retry_delay_ms,60000);
  });
});
test('malformed and oversized refusal bodies cannot authorize a retry',async t=>{
  for (const body of ['not JSON',JSON.stringify({error:{message:'Rate limit '+ 'x'.repeat(17000)}})]) await t.test(String(body.length),async sub=>{
    const {result,payloads}=await scenario(sub,[new Response(body,{status:429}),reply()]);
    assert.equal(result.reason,'provider-error');assert.equal(result.requests,1);assert.equal(payloads.length,1);
  });
});
