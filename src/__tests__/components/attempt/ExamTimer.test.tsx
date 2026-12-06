import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { act, render, screen } from '@testing-library/react';
import { ExamTimer, MAX_TIME_UP_RETRIES, TIME_UP_RETRY_MS } from '@/components/attempt/ExamTimer';
import * as examTimer from '@/hooks/useExamTimer';
import { useAttemptStore } from '@/stores/useAttemptStore';
import type { AttemptStatus } from '@/types';

vi.mock('@/hooks/useExamTimer', () => ({
  useExamTimer: vi.fn(),
}));

function mockEngineState(timeRemaining: number | null, status: AttemptStatus = 'IN_PROGRESS') {
  useAttemptStore.setState({ status });
  return { timeRemainingSeconds: timeRemaining, decrementTime: vi.fn() };
}

describe('Component: ExamTimer (C20-C21)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('C20: renders formatted MM:SS time string for normal time', () => {
    vi.mocked(examTimer.useExamTimer).mockReturnValue(mockEngineState(600));

    render(<ExamTimer onTimeUp={vi.fn()} />);
    expect(screen.getByText('10:')).toBeInTheDocument();
    expect(screen.getByText('00')).toBeInTheDocument();
  });

  it('C21: applies warning styling when under 5 minutes (<300s)', () => {
    vi.mocked(examTimer.useExamTimer).mockReturnValue(mockEngineState(240));

    const { container } = render(<ExamTimer onTimeUp={vi.fn()} />);
    expect(container.firstChild).toHaveAttribute('data-state', 'warning');
    expect(container.firstChild).toHaveClass('text-warning');
  });

  it('applies critical styling (without flashing) when under 1 minute (<60s)', () => {
    vi.mocked(examTimer.useExamTimer).mockReturnValue(mockEngineState(45));

    const { container } = render(<ExamTimer onTimeUp={vi.fn()} />);
    expect(container.firstChild).toHaveAttribute('data-state', 'critical');
    expect(container.firstChild).toHaveClass('text-destructive');
    // Urgency is colour plus a spoken notice; the clock never flashes.
    expect(container.firstChild).not.toHaveClass('animate-pulse');
    expect(screen.getByText('Less than one minute left.')).toBeInTheDocument();
  });

  it('calls onTimeUp when time reaches 0', () => {
    const handleTimeUp = vi.fn();
    vi.mocked(examTimer.useExamTimer).mockReturnValue(mockEngineState(0));

    render(<ExamTimer onTimeUp={handleTimeUp} />);
    expect(handleTimeUp).toHaveBeenCalledTimes(1);
  });

  it('renders null if timeRemainingSeconds is null', () => {
    vi.mocked(examTimer.useExamTimer).mockReturnValue(mockEngineState(null, 'NOT_ATTEMPTED'));

    const { container } = render(<ExamTimer onTimeUp={vi.fn()} />);
    expect(container.firstChild).toBeNull();
  });

  it('retries the time-up submit when it fails, and stops once it succeeds', async () => {
    vi.useFakeTimers();
    vi.mocked(examTimer.useExamTimer).mockReturnValue(mockEngineState(0));
    const onTimeUp = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true);

    render(<ExamTimer onTimeUp={onTimeUp} />);
    await act(async () => { await Promise.resolve(); });
    expect(onTimeUp).toHaveBeenCalledTimes(1);

    await act(async () => {
      vi.advanceTimersByTime(TIME_UP_RETRY_MS);
      await Promise.resolve();
    });
    expect(onTimeUp).toHaveBeenCalledTimes(2);

    await act(async () => {
      vi.advanceTimersByTime(TIME_UP_RETRY_MS * 3);
      await Promise.resolve();
    });
    expect(onTimeUp).toHaveBeenCalledTimes(2);
    vi.useRealTimers();
  });

  it("gives up retrying after the server grace instead of retrying forever", async () => {
    vi.useFakeTimers();
    vi.mocked(examTimer.useExamTimer).mockReturnValue(mockEngineState(0));
    const onTimeUp = vi.fn().mockResolvedValue(false);

    render(<ExamTimer onTimeUp={onTimeUp} />);
    await act(async () => { await Promise.resolve(); });
    for (let i = 0; i < MAX_TIME_UP_RETRIES + 5; i += 1) {
      await act(async () => {
        vi.advanceTimersByTime(TIME_UP_RETRY_MS);
        await Promise.resolve();
      });
    }
    expect(onTimeUp).toHaveBeenCalledTimes(MAX_TIME_UP_RETRIES + 1);
    vi.useRealTimers();
  });
});
