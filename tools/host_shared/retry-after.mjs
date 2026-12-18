// The one Retry-After reading shared by the player and curator hosts. Each host keeps its own retry policy;
// only the header grammar lives here.

const DECIMAL = /^\d+(?:\.\d+)?$/;

/** Milliseconds a `Retry-After` value asks to wait: delta-seconds (a decimal fraction is accepted) or an exact
 * IMF-fixdate, which may lie in the past. Null for an absent or malformed value, including partial dates such as
 * `Wed, 1`, suffixed numbers such as `10seconds`, and digit runs too long to be a finite number. */
export function retryAfterMs(value, now = Date.now()) {
  const after = typeof value === 'string' ? value.trim() : '';
  if (!after) return null;
  if (DECIMAL.test(after)) {
    const milliseconds = Number(after) * 1000;
    return Number.isFinite(milliseconds) ? milliseconds : null;
  }
  const date = Date.parse(after);
  return Number.isFinite(date) && new Date(date).toUTCString() === after ? date - now : null;
}

/** Milliseconds a response's headers ask to wait: a decimal `retry-after-ms`, else `Retry-After`, else null. */
export function requestedRetryDelayMs(headers, now = Date.now()) {
  const milliseconds = headers?.get('retry-after-ms')?.trim();
  if (milliseconds && DECIMAL.test(milliseconds) && Number.isFinite(Number(milliseconds))) return Number(milliseconds);
  return retryAfterMs(headers?.get('retry-after'), now);
}
