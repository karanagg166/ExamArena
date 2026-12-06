import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { act, render, screen } from '@testing-library/react';
import { ExamTimer, TIME_UP_RETRY_MS } from '@/components/attempt/ExamTimer';
import * as attemptEngine from '@/hooks/useAttemptEngine';
import type { AttemptStatus } from '@/types';

vi.mock('@/hooks/useAttemptEngine', () => ({
  useAttemptEngine: vi.fn(),
}));

function mockEngineState(timeRemaining: number | null, status: AttemptStatus = 'IN_PROGRESS') {
  return {
    timeRemainingSeconds: timeRemaining,
    status,
    examId: 'exm_1',
    attemptId: 'att_1',
    answers: {},
    startedAt: '2026-01-01T00:00:00Z',
    activeQuestionId: null,
    initializeAttempt: vi.fn(),
    setActiveQuestion: vi.fn(),
    updateAnswer: vi.fn(),
    markQuestionForReview: vi.fn(),
    unmarkQuestionForReview: vi.fn(),
    decrementTime: vi.fn(),
    submitAttemptLocal: vi.fn(),
    clearAttempt: vi.fn(),
  };
}

describe('Component: ExamTimer (C20-C21)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('C20: renders formatted MM:SS time string for normal time', () => {
    vi.mocked(attemptEngine.useAttemptEngine).mockReturnValue(mockEngineState(600));

    render(<ExamTimer onTimeUp={vi.fn()} />);
    expect(screen.getByText('10:')).toBeInTheDocument();
    expect(screen.getByText('00')).toBeInTheDocument();
  });

  it('C21: applies warning styling when under 5 minutes (<300s)', () => {
    vi.mocked(attemptEngine.useAttemptEngine).mockReturnValue(mockEngineState(240));

    const { container } = render(<ExamTimer onTimeUp={vi.fn()} />);
    expect(container.firstChild).toHaveAttribute('data-state', 'warning');
    expect(container.firstChild).toHaveClass('text-warning');
  });

  it('applies critical styling (without flashing) when under 1 minute (<60s)', () => {
    vi.mocked(attemptEngine.useAttemptEngine).mockReturnValue(mockEngineState(45));

    const { container } = render(<ExamTimer onTimeUp={vi.fn()} />);
    expect(container.firstChild).toHaveAttribute('data-state', 'critical');
    expect(container.firstChild).toHaveClass('text-destructive');
    // Urgency is colour plus a spoken notice; the clock never flashes.
    expect(container.firstChild).not.toHaveClass('animate-pulse');
    expect(screen.getByText('Less than one minute left.')).toBeInTheDocument();
  });

  it('calls onTimeUp when time reaches 0', () => {
    const handleTimeUp = vi.fn();
    vi.mocked(attemptEngine.useAttemptEngine).mockReturnValue(mockEngineState(0));

    render(<ExamTimer onTimeUp={handleTimeUp} />);
    expect(handleTimeUp).toHaveBeenCalledTimes(1);
  });

  it('renders null if timeRemainingSeconds is null', () => {
    vi.mocked(attemptEngine.useAttemptEngine).mockReturnValue(mockEngineState(null, 'NOT_ATTEMPTED'));

    const { container } = render(<ExamTimer onTimeUp={vi.fn()} />);
    expect(container.firstChild).toBeNull();
  });

  it('retries the time-up submit when it fails, and stops once it succeeds', async () => {
    vi.useFakeTimers();
    vi.mocked(attemptEngine.useAttemptEngine).mockReturnValue(mockEngineState(0));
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
});
