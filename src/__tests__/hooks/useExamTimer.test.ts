import { describe, it, expect, beforeEach, vi, afterEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { useAttemptStore } from '@/stores/useAttemptStore';
import { useExamTimer } from '@/hooks/useExamTimer';

describe('useExamTimer', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    useAttemptStore.getState().clearAttempt();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('decrements timeRemainingSeconds every second when status is IN_PROGRESS', () => {
    useAttemptStore.getState().setAllState({
      status: 'IN_PROGRESS',
      timeRemainingSeconds: 100,
    });

    renderHook(() => useExamTimer());

    expect(useAttemptStore.getState().timeRemainingSeconds).toBe(100);

    act(() => {
      vi.advanceTimersByTime(1000);
    });

    expect(useAttemptStore.getState().timeRemainingSeconds).toBe(99);

    act(() => {
      vi.advanceTimersByTime(3000);
    });

    expect(useAttemptStore.getState().timeRemainingSeconds).toBe(96);
  });

  it('does not tick when status is NOT_ATTEMPTED or SUBMITTED', () => {
    useAttemptStore.getState().setAllState({
      status: 'NOT_ATTEMPTED',
      timeRemainingSeconds: 100,
    });

    renderHook(() => useExamTimer());

    act(() => {
      vi.advanceTimersByTime(3000);
    });

    expect(useAttemptStore.getState().timeRemainingSeconds).toBe(100);
  });

  it('clamps return value to 0 if time is 0 or negative', () => {
    useAttemptStore.getState().setAllState({
      status: 'IN_PROGRESS',
      timeRemainingSeconds: 0,
    });

    const { result } = renderHook(() => useExamTimer());

    expect(result.current.timeRemainingSeconds).toBe(0);
  });
});

describe('exam clock skew', () => {
  it('counts down against the server clock once a draft reports the time left', async () => {
    const { clockOffsetFromServer, remainingSeconds } = await import('@/lib/exam-clock');
    const startedAt = '2026-01-01T09:00:00.000Z';
    const start = Date.parse(startedAt);
    // Device clock is 5 minutes fast: it thinks 20 min passed, the server says 15.
    const deviceNow = start + 20 * 60_000;
    const offset = clockOffsetFromServer(startedAt, 3600, 45 * 60, deviceNow);

    expect(offset).toBe(-5 * 60_000);
    expect(remainingSeconds(startedAt, 3600, offset, deviceNow)).toBe(45 * 60);
    expect(remainingSeconds(startedAt, 3600, 0, deviceNow)).toBe(40 * 60);
  });

  it('ignores sub-second rounding and latency', async () => {
    const { clockOffsetFromServer } = await import('@/lib/exam-clock');
    const startedAt = '2026-01-01T09:00:00.000Z';
    const deviceNow = Date.parse(startedAt) + 600_400;
    expect(clockOffsetFromServer(startedAt, 3600, 3000, deviceNow)).toBe(0);
  });
});
