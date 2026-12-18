#!/usr/bin/env node
// Runs one curator session in the current working directory (the session workspace).
//   node run.mjs --config <curator-host/3 JSON file>
// Reads brief.md from the workspace and prompt.md from this package. A text-only session (hygiene) also gets the
// workspace's grooming.md inside its instructions and none of the `view_frame` text. The configuration carries the spend
// broker's loopback capability URL (`broker_url`) and an optional correlation `actor_id`; the workbench
// interpreter comes from the environment the sandbox provides (CURATOR_PYTHON). Telemetry is JSON lines on stdout.
// Exit codes: 0 when the session finished, PROVIDER_ERROR_EXIT_CODE (75) when the provider failed (close-out then
// gates only a validated prefix), FLEX_DEFERRED_EXIT_CODE (76) when Flex capacity is unavailable,
// and 1 for every other failure.
import { lstat, open } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { MAX_CURATOR_ARTIFACT_BYTES } from '../host_shared/contracts.mjs';
import { CONFIG_LIMIT_BYTES, FLEX_DEFERRED_EXIT_CODE, HostError, PROVIDER_ERROR_EXIT_CODE, instructionsFor, runCurator } from './host.mjs';

async function readBounded(path, limit, reason) {
  const info = await lstat(path);
  if (!info.isFile() || info.size > limit) throw new HostError(reason);
  const file = await open(path, 'r');
  try { return (await file.readFile()).toString('utf8'); } finally { await file.close(); }
}

const emit = event => process.stdout.write(JSON.stringify(event) + '\n');
const controller = new AbortController();
process.on('SIGINT', () => controller.abort());
process.on('SIGTERM', () => controller.abort());
try {
  const [flag, configPath, ...rest] = process.argv.slice(2);
  if (flag !== '--config' || !configPath || rest.length) throw new HostError('invalid-arguments');
  const [configuration, systemPrompt, brief] = await Promise.all([
    readBounded(configPath, CONFIG_LIMIT_BYTES, 'invalid-configuration-file').then(JSON.parse),
    readBounded(fileURLToPath(new URL('./prompt.md', import.meta.url)), MAX_CURATOR_ARTIFACT_BYTES, 'invalid-prompt'),
    readBounded('brief.md', MAX_CURATOR_ARTIFACT_BYTES, 'invalid-brief'),
  ]);
  const grooming = configuration.text_only === true
    ? await readBounded('grooming.md', MAX_CURATOR_ARTIFACT_BYTES, 'invalid-grooming').catch(error => {
      throw error instanceof HostError ? error : new HostError('invalid-grooming');
    }) : undefined;
  const result = await runCurator({ configuration, systemPrompt: instructionsFor({ prompt: systemPrompt, grooming, textOnly: configuration.text_only === true }), brief, cwd: process.cwd(), onEvent: emit, signal: controller.signal });
  if (result.ok) process.exitCode = 0;
  else if (result.reason === 'flex-capacity-deferred') process.exitCode = FLEX_DEFERRED_EXIT_CODE;
  else if (result.reason === 'provider-error') process.exitCode = PROVIDER_ERROR_EXIT_CODE;
  else process.exitCode = 1;
} catch (error) {
  emit({ type: 'host-end', wall_time: new Date().toISOString(), monotonic_ms: performance.now(), ok: false,
    reason: error instanceof HostError ? error.reason : 'invalid-input', requests: 0, tool_calls: 0 });
  process.exitCode = 1;
}
