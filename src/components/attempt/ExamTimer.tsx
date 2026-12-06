import React, { useEffect, useRef, useState } from 'react';
import { useExamTimer } from '@/hooks/useExamTimer';
import { useAttemptStore } from '@/stores/useAttemptStore';
import { Clock } from 'lucide-react';
import { cn } from '@/lib/utils';

export interface ExamTimerProps {
  examId?: string;
  durationMinutes?: number;
  /**
   * Called once when the clock reaches zero. Resolve to `false` when the
   * submit failed (e.g. a dropped connection) and it will be tried again.
   */
  onTimeUp: () => void | boolean | Promise<void | boolean>;
}

/** Retry gap for a failed time-up submit; the server allows a 60 s grace. */
export const TIME_UP_RETRY_MS = 5000;
/**
 * Retries cover the server grace and then stop: past it the server closes the
 * attempt from the saved draft, and the reconnect sync takes the student to
 * the result. Without a cap an outage meant an error toast every five seconds.
 */
export const MAX_TIME_UP_RETRIES = 12;

/**
 * The exam clock. Calm by default; amber under five minutes, red in the last
 * minute. It never flashes: urgency comes from colour and a spoken notice.
 */
export const ExamTimer = ({ durationMinutes, onTimeUp }: ExamTimerProps) => {
  const { timeRemainingSeconds } = useExamTimer();
  const status = useAttemptStore((state) => state.status);
  const hasCalledTimeUp = useRef(false);
  const retryTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const retries = useRef(0);
  const [retryTick, setRetryTick] = useState(0);

  useEffect(() => {
    if (status !== 'IN_PROGRESS') return;
    if (timeRemainingSeconds === null) return;

    if (timeRemainingSeconds <= 0 && !hasCalledTimeUp.current) {
      hasCalledTimeUp.current = true;
      void Promise.resolve(onTimeUp()).then((submitted) => {
        if (submitted !== false || retries.current >= MAX_TIME_UP_RETRIES) return;
        retries.current += 1;
        retryTimer.current = setTimeout(() => {
          hasCalledTimeUp.current = false;
          setRetryTick((tick) => tick + 1);
        }, TIME_UP_RETRY_MS);
      });
    }
  }, [timeRemainingSeconds, status, onTimeUp, retryTick]);

  useEffect(() => () => {
    if (retryTimer.current) clearTimeout(retryTimer.current);
  }, []);

  // Fallback to durationMinutes if timeRemainingSeconds is not yet loaded while in progress
  const displaySeconds = timeRemainingSeconds ?? (status === 'IN_PROGRESS' && durationMinutes ? durationMinutes * 60 : null);

  if (displaySeconds === null) {
    return null;
  }

  const safeTime = Math.max(0, displaySeconds);
  const hours = Math.floor(safeTime / 3600);
  const minutes = Math.floor((safeTime % 3600) / 60);
  const seconds = safeTime % 60;

  const isWarning = safeTime < 300 && safeTime > 60; // less than 5 mins
  const isCritical = safeTime <= 60; // less than 1 min
  const state = isCritical ? 'critical' : isWarning ? 'warning' : 'normal';

  return (
    <div
      role="timer"
      aria-label="Exam Time Remaining"
      data-state={state}
      className={cn(
        "flex shrink-0 items-center gap-2 rounded-md border px-3 py-1.5 transition-colors duration-300",
        isCritical
          ? "border-destructive/40 bg-danger-soft text-destructive"
          : isWarning
            ? "border-warning/40 bg-warning-soft text-warning"
            : "border-border bg-card text-foreground"
      )}
    >
      <Clock className="h-4 w-4 shrink-0 opacity-80" aria-hidden="true" />
      <span className="hidden text-xs font-semibold sm:inline">Time left</span>
      <div className="flex items-center font-mono text-base font-semibold tabular-nums md:text-lg">
        {hours > 0 && <span>{hours.toString().padStart(2, '0')}:</span>}
        <span>{minutes.toString().padStart(2, '0')}:</span>
        <span>{seconds.toString().padStart(2, '0')}</span>
      </div>
      <span className="sr-only" aria-live="polite">
        {isCritical ? 'Less than one minute left.' : isWarning ? 'Less than five minutes left.' : ''}
      </span>
    </div>
  );
};
