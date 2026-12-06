import { describe, expect, it } from "vitest";
import { countOutcomes, matchesReviewFilter, reviewOutcome } from "@/lib/answer-review";
import type { StudentAnswer } from "@/types";

const answer = (fields: Partial<StudentAnswer>) => ({ id: "a", questionId: "q", ...fields }) as StudentAnswer;

describe("answer review", () => {
  it("classifies released answers", () => {
    expect(reviewOutcome(undefined)).toBe("skipped");
    expect(reviewOutcome(answer({ textAnswer: "   " }))).toBe("skipped");
    expect(reviewOutcome(answer({ selectedOptions: [{ optionId: "o" }] as never, isCorrect: "FULLY_CORRECT" }))).toBe("correct");
    expect(reviewOutcome(answer({ selectedOptions: [{ optionId: "o" }] as never, isCorrect: "PARTIALLY_CORRECT" }))).toBe("partial");
    expect(reviewOutcome(answer({ textAnswer: "essay", isCorrect: "INCORRECT", marksAwarded: 0 }))).toBe("incorrect");
    expect(reviewOutcome(answer({ textAnswer: "essay" }))).toBe("pending");
  });

  it("filters to mistakes or skipped questions", () => {
    expect(matchesReviewFilter("partial", "mistakes")).toBe(true);
    expect(matchesReviewFilter("incorrect", "mistakes")).toBe(true);
    expect(matchesReviewFilter("correct", "mistakes")).toBe(false);
    expect(matchesReviewFilter("skipped", "skipped")).toBe(true);
    expect(matchesReviewFilter("pending", "all")).toBe(true);
  });

  it("counts outcomes", () => {
    expect(countOutcomes(["correct", "correct", "skipped"])).toMatchObject({ correct: 2, skipped: 1, incorrect: 0 });
  });
});
