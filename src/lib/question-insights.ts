import type { QuestionAnalyticsItem, QuestionOptionPick } from "@/types/analytics";

/** Below this mean score a question is called out as hard. */
export const HARD_QUESTION_PERCENT = 40;

/** The wrong option picked most often, if it drew at least one pick. */
export function mostPickedWrongOption(question: QuestionAnalyticsItem): QuestionOptionPick | null {
  let best: QuestionOptionPick | null = null;
  for (const option of question.options) {
    if (option.isCorrect || option.pickedCount === 0) continue;
    if (!best || option.pickedCount > best.pickedCount) best = option;
  }
  return best;
}

export function isHardQuestion(question: QuestionAnalyticsItem): boolean {
  return question.averageScorePercent !== null && question.averageScorePercent < HARD_QUESTION_PERCENT;
}

/** Questions ordered hardest first; ungraded ones go last. */
export function hardestFirst(questions: QuestionAnalyticsItem[]): QuestionAnalyticsItem[] {
  return [...questions].sort((a, b) => {
    const pa = a.averageScorePercent ?? Number.POSITIVE_INFINITY;
    const pb = b.averageScorePercent ?? Number.POSITIVE_INFINITY;
    return pa - pb || a.questionNumber - b.questionNumber;
  });
}
