/**
 * Exam clock arithmetic.
 *
 * The countdown runs locally every second, but the deadline belongs to the
 * server (startedAt + duration). A device clock that is a few minutes fast
 * would otherwise auto-submit early, and a slow one would keep showing time
 * after the server has closed the attempt. Draft saves return the server's
 * own `timeRemainingSeconds`; from that we derive how far the device clock is
 * off and correct the local countdown by it.
 */

/** Offsets smaller than this are rounding and network latency, not skew. */
export const CLOCK_SKEW_THRESHOLD_MS = 2000;

/** Seconds left, measured on the server's clock (device time + offset). */
export function remainingSeconds(
  startedAt: string,
  durationSeconds: number,
  clockOffsetMs: number,
  nowMs: number = Date.now(),
): number | null {
  const start = new Date(startedAt).getTime();
  if (Number.isNaN(start) || durationSeconds <= 0) return null;
  const elapsed = Math.floor((nowMs + clockOffsetMs - start) / 1000);
  return Math.max(0, durationSeconds - elapsed);
}

/**
 * How far the server clock is ahead of this device (ms; negative = behind),
 * from a server-reported remaining time. Returns 0 for negligible skew.
 */
export function clockOffsetFromServer(
  startedAt: string,
  durationSeconds: number,
  serverRemainingSeconds: number,
  nowMs: number = Date.now(),
): number {
  const start = new Date(startedAt).getTime();
  if (Number.isNaN(start) || durationSeconds <= 0 || serverRemainingSeconds <= 0) return 0;
  const serverNow = start + (durationSeconds - serverRemainingSeconds) * 1000;
  const offset = serverNow - nowMs;
  return Math.abs(offset) < CLOCK_SKEW_THRESHOLD_MS ? 0 : offset;
}
