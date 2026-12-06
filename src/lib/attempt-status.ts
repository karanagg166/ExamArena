/**
 * Attempt lifecycle helpers shared by the student exam pages.
 *
 * The backend closes overdue attempts as EXPIRED (scored from saved drafts),
 * so EXPIRED is a finished state exactly like SUBMITTED/GRADED: the student
 * must land on the result page, never back in the attempt UI.
 */

export const FINISHED_ATTEMPT_STATUSES = ["SUBMITTED", "GRADED", "EXPIRED", "COMPLETED"] as const;

export function isAttemptFinished(status: string | null | undefined): boolean {
  return !!status && (FINISHED_ATTEMPT_STATUSES as readonly string[]).includes(status);
}

/** Where a student's exam card/link should go for a given attempt status. */
export function studentExamHref(examId: string, status: string | null | undefined): string {
  if (isAttemptFinished(status)) return `/student/exams/${examId}/result`;
  if (status === "IN_PROGRESS") return `/student/exams/${examId}/attempt`;
  return `/student/exams/${examId}/start`;
}

/**
 * Backend error messages (400 detail) meaning the attempt can no longer be
 * changed: it was already submitted, or the deadline passed and the server
 * closed it from the saved draft.
 */
export function isAttemptClosedError(message: string | null | undefined): boolean {
  if (!message) return false;
  const text = message.toLowerCase();
  return (
    text.includes("already been submitted") ||
    text.includes("already submitted") ||
    text.includes("already attempted") ||
    text.includes("time exceeded") ||
    text.includes("time has expired") ||
    text.includes("deadline") ||
    text.includes("can no longer be submitted") ||
    text.includes("only active attempts")
  );
}

type LocalAnswer = {
  id?: string;
  textAnswer?: string;
  selectedOptions?: { optionId: string }[];
};

/**
 * Build the `/attempts/submit` answers payload. The backend references
 * answers by their server id; entries without one (never synced) cannot be
 * submitted and would fail the whole request with a 422, so they are skipped
 * (their content already reached the server through the draft autosave).
 */
export function buildSubmitAnswers(answers: Record<string, LocalAnswer>) {
  return Object.values(answers)
    .filter((ans) => Boolean(ans.id))
    .map((ans) => ({
      id: ans.id as string,
      textAnswer: ans.textAnswer,
      selectedOptions: ans.selectedOptions,
    }));
}

/** True when the student has written or selected something for the question. */
export function hasResponse(answer: LocalAnswer): boolean {
  return Boolean(answer.textAnswer?.trim()) || (answer.selectedOptions?.length ?? 0) > 0;
}

/**
 * Questions with no response, whatever their palette status: a question
 * flagged for review but left blank is still unanswered and must trigger the
 * submit confirmation.
 */
export function countUnanswered(answers: Record<string, LocalAnswer>): number {
  return Object.values(answers).filter((answer) => !hasResponse(answer)).length;
}

/** Warnings allowed before the attempt is auto-submitted. */
export const MAX_PROCTORING_WARNINGS = 3;
