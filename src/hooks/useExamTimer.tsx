import { useEffect, useState, useCallback } from 'react';
import { useAttemptStore } from '@/stores/useAttemptStore';
import { remainingSeconds } from '@/lib/exam-clock';

/**
 * Seconds left in the attempt, ticking once a second. Measured against the
 * server deadline (startedAt + duration, corrected for device clock skew);
 * falls back to a plain countdown when the start time is unknown.
 */
export function useExamTimer() {
  const status = useAttemptStore((state) => state.status);
  const startedAt = useAttemptStore((state) => state.startedAt);
  const durationSeconds = useAttemptStore((state) => state.durationSeconds);
  const storeTimeRemaining = useAttemptStore((state) => state.timeRemainingSeconds);

  const fromDeadline = useCallback((): number | null => {
    const state = useAttemptStore.getState();
    if (!state.startedAt || !state.durationSeconds) return null;
    return remainingSeconds(state.startedAt, state.durationSeconds, state.clockOffsetMs || 0);
  }, []);

  const [remaining, setRemaining] = useState<number | null>(() => {
    const state = useAttemptStore.getState();
    return fromDeadline() ?? (state.timeRemainingSeconds !== null ? Math.max(0, state.timeRemainingSeconds) : null);
  });

  useEffect(() => {
    if (status !== "IN_PROGRESS") return;

    const tick = () => {
      const state = useAttemptStore.getState();
      let nextRemaining = fromDeadline();
      if (nextRemaining === null && state.timeRemainingSeconds !== null) {
        nextRemaining = Math.max(0, state.timeRemainingSeconds - 1);
      }

      setRemaining(nextRemaining);
      if (nextRemaining !== null) {
        useAttemptStore.getState().setAllState({ timeRemainingSeconds: nextRemaining });
      }
    };

    const timer = setInterval(tick, 1000);

    return () => clearInterval(timer);
  }, [status, startedAt, durationSeconds, fromDeadline]);

  return {
    timeRemainingSeconds: remaining ?? storeTimeRemaining,
    decrementTime: () => {},
  };
}
