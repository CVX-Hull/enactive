import { setTimeout as delay } from 'node:timers/promises';

export async function waitFor(predicate, description, { timeout = 5000, interval = 10 } = {}) {
  const deadline = performance.now() + timeout;
  while (true) {
    const value = await predicate();
    if (value) return value;
    if (performance.now() >= deadline) break;
    await delay(interval);
  }
  throw new Error(`Timed out waiting for ${description}`);
}
