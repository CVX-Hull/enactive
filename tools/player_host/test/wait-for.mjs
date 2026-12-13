import { setTimeout as delay } from 'node:timers/promises';

export async function waitFor(predicate, description, { timeout = 5000, interval = 10 } = {}) {
  const deadline = performance.now() + timeout;
  do {
    const value = await predicate();
    if (value) return value;
    await delay(interval);
  } while (performance.now() < deadline);
  throw new Error(`Timed out waiting for ${description}`);
}
