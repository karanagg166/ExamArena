import type { StudentAnswer } from "@/types";

export type ReviewOutcome = "correct" | "partial" | "incorrect" | "skipped" | "pending";
export type ReviewFilter = "all" | "mistakes" | "skipped";

export function isAnswered(answer: StudentAnswer | undefined): boolean {
  return Boolean(answer?.selectedOptions?.length || answer?.textAnswer?.trim());
}

/** How one released answer turned out, from the student's point of view. */
export function reviewOutcome(answer: StudentAnswer | undefined): ReviewOutcome {
  if (!isAnswered(answer)) return "skipped";
  switch (answer?.isCorrect) {
    case "FULLY_CORRECT":
      return "correct";
    case "PARTIALLY_CORRECT":
      return "partial";
    case "INCORRECT":
      return "incorrect";
    default:
      // A written answer the teacher has not marked yet.
      return answer?.marksAwarded == null ? "pending" : "incorrect";
  }
}

export function matchesReviewFilter(outcome: ReviewOutcome, filter: ReviewFilter): boolean {
  if (filter === "mistakes") return outcome === "incorrect" || outcome === "partial";
  if (filter === "skipped") return outcome === "skipped";
  return true;
}

export function countOutcomes(outcomes: ReviewOutcome[]): Record<ReviewOutcome, number> {
  const counts: Record<ReviewOutcome, number> = { correct: 0, partial: 0, incorrect: 0, skipped: 0, pending: 0 };
  for (const outcome of outcomes) counts[outcome] += 1;
  return counts;
}
