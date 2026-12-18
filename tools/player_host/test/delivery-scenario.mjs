import { appendFile, mkdir, mkdtemp, rename, rm, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { PassThrough } from 'node:stream';
import { runHost } from '../host.mjs';
import { model, route, reply, article, fact, position } from './host-scenario.mjs';
import emptyFixture from '../../../tests/fixtures/empty-delivered-knowledge.json' with {type:'json'};

export const emptyKnowledge = () => structuredClone(emptyFixture);

/** The scenario's store as version `version`; its articles are revised at that version, never later than it. */
export const knowledge = (version = 'v2') => ({...emptyKnowledge(),version,commit:'c'.repeat(40),repository_id:'d'.repeat(40),
  coverage:{schema:'curator-coverage/2',session:'s01',actor:null,last_step:4},
  articles:[
    article('article-a',{revision:`article-a@${version}`,title:'A subject',lead:'A useful first lead.',body:[{text:'First claim.',facts:['fact-a']}],
      links:[{rel:'see_also',target:'article-b'}],last_confirmed:position(1)}),
    article('article-b',{revision:`article-b@${version}`,title:'B subject',lead:'A useful later lead.',body:[{text:'Second claim.',facts:['fact-b']}],
      backlinks:[{rel:'see_also',source:'article-a'}],last_confirmed:position(2)})],
  facts:[fact('fact-a',{text:'First claim.',cited_by_articles:['article-a'],seen:position(1)}),
    fact('fact-b',{text:'Second claim.',cited_by_articles:['article-b'],seen:position(2)}),
    fact('fact-alone',{subject:'Unfiled subject',text:'An unfiled claim.',seen:position(3)})]});

/** Make records `from` and `to` of `value` contradict each other as a valid file states it: one `contradicts` link
 * and its backlink, each in the other's `contradicted_by`, and both contested. The two must have equal or
 * incomparable compatible scopes, so the pair conflicts rather than one shadowing the other; an article citing
 * either must then be marked contested too. */
export function contest(value, from, to) {
  const byId = id => [...value.articles, ...value.facts].find(item => item.id === id);
  const source = byId(from), target = byId(to);
  source.links.push({rel:'contradicts',target:to});
  target.backlinks.push({rel:'contradicts',source:from});
  source.contradicted_by.push(to);
  target.contradicted_by.push(from);
  source.lifecycle_state = target.lifecycle_state = 'contested';
  return value;
}

async function prepareUpdate(actor, value, change) {
  await mkdir(actor+'/knowledge',{recursive:true});
  const data = JSON.stringify(value);
  if (!change.skipFile) await writeFile(`${actor}/knowledge/${value.version}.json`,change.data ?? data);
  return {schema:'knowledge-update-entry/1',version:value.version,commit:value.commit,repository_id:value.repository_id,
    file:`knowledge/${value.version}.json`,sha256:createHash('sha256').update(data).digest('hex'),coverage:value.coverage,...change.entry};
}

/** A version listed for the scenario's running actor as the driver lists it: the file under `knowledge/`, then one
 * whole `knowledge-update-entry/1` line. `change` makes the faults a test needs: other `data` in the file, no file
 * (`skipFile`), other `entry` fields, a raw `line`, or a line still without its newline (`partial`). */
export async function listUpdate(directory, value, change = {}) {
  const actor = `${directory}/actors/${change.actorDir ?? 'actor-1'}`;
  const entry = await prepareUpdate(actor,value,change);
  await appendFile(actor+'/knowledge-updates.jsonl',(change.line ?? JSON.stringify(entry))+(change.partial ? '' : '\n'));
  return entry;
}

/** Publish the fixture actor's initial list with all version files and lines in place. */
export async function publishUpdateBatch(directory, values) {
  const actor = `${directory}/actors/actor-1`;
  const list = actor+'/knowledge-updates.jsonl';
  const lines = [];
  for (const value of values) lines.push(JSON.stringify(await prepareUpdate(actor,value,{}))+'\n');
  await writeFile(list+'.tmp',lines.join(''));
  await rename(list+'.tmp',list);
}

export async function deliveryScenario(directory, overrides = {}) {
  const value = overrides.knowledge ?? knowledge();
  const actorDir = overrides.actorDir ?? 'actor-1';
  const actorId = overrides.actorId ?? 'actor-1';
  const actor = `${directory}/actors/${actorDir}`;
  await mkdir(actor,{recursive:true});
  const path = directory+'/delivered-knowledge.json';
  if (!overrides.preserveKnowledgeFile) await writeFile(path,JSON.stringify(value));
  const configuration = route();
  Object.assign(configuration,overrides.configuration);
  const events = [], payloads = [];
  let player = 0;
  const control = new PassThrough();
  const workspace = await mkdtemp(join(directory,'enactive-player-fixture-'));
  try {
    const result = await runHost({configuration,knowledge:value,workingState:overrides.workingState,
      knowledgeUpdates:overrides.knowledgeUpdatesPath ?? (overrides.knowledgeUpdates ? actor+'/knowledge-updates.jsonl' : null),
      updateReadTimeoutMs:overrides.updateReadTimeoutMs,
      session:'a'.repeat(32),actorId,pendingControlId:overrides.pendingControlId ?? null,control,
      context:overrides.context ?? 'Frozen stand-in guide',operationalNotes:overrides.operationalNotes,
      opening:'Actor opening: offline fixture.', prompt:overrides.prompt ?? 'Inspect the receiver stand-in.',model:model.id,effort:'off',mcpConfig:{command:process.env.ENACTIVE_TEST_PYTHON,
        args:[fileURLToPath(new URL('./delivery-mcp.py',import.meta.url)),path,'--stdio','--workspace',workspace,
          ...(overrides.unknownInput ? ['--unknown-input'] : [])],
        cwd:fileURLToPath(new URL('../../../',import.meta.url)),enabled:true,required:true,
        enabled_tools:overrides.enabledTools ?? ['computer_input','player_knowledge_read','player_knowledge_query'],startup_timeout_sec:5,tool_timeout_sec:2},
      fetch:async (_url,init) => {
        const payload = JSON.parse(init.body);payloads.push(payload);
        player++;
        if (overrides.playerFetch) return overrides.playerFetch(player,init,payload,control);
        if (player === 2) return reply(null,[['player_knowledge_read',{id_or_title:'article-b'}]]);
        if (player <= 4) return reply(null,[['computer_input',{actions:[{type:'key',key:'x',modifiers:[]}]}]]);
        return reply('Stand-in finished');
      },onEvent:event => {events.push(event);overrides.onEvent?.(event,control,configuration);}});
    await writeFile(actor+'/host.jsonl',events.map(e => JSON.stringify(e)+'\n').join(''));
    return {result,events,payloads,configuration};
  } finally {
    await rm(workspace,{recursive:true,force:true});
  }
}
