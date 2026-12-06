import { useAttemptStore } from '@/stores/useAttemptStore';
import { useQuestionPalette } from './useQuestionPalette';
import { useExamLifeCycle } from './useExamLifeCycle';

// Facade combining the attempt hooks for UI components. The clock is not part
// of it: every caller would run its own one-second interval. Use useExamTimer.
export function useAttemptEngine() {
  const store = useAttemptStore();
  const palette = useQuestionPalette();
  const lifecycle = useExamLifeCycle();

  return {
    // State
    examId: store.examId,
    attemptId: store.attemptId,
    answers: store.answers,
    status: store.status,
    startedAt: store.startedAt,
    activeQuestionId: store.activeQuestionId,

    // Orchestrated Actions
    initializeAttempt: lifecycle.initializeAttempt,
    setActiveQuestion: palette.setActiveQuestion,
    updateAnswer: palette.updateAnswer,
    markQuestionForReview: palette.markQuestionForReview,
    unmarkQuestionForReview: palette.unmarkQuestionForReview,
    submitAttemptLocal: lifecycle.submitAttemptLocal,
    clearAttempt: lifecycle.clearAttemptLocal,
  };
}
