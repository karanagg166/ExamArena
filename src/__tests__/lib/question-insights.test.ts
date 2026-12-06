import { describe, expect, it } from "vitest";
import { hardestFirst, isHardQuestion, mostPickedWrongOption } from "@/lib/question-insights";
import type { QuestionAnalyticsItem } from "@/types/analytics";

function question(n: number, average: number | null, picks: Array<[string, boolean, number]> = []): QuestionAnalyticsItem {
  return {
    questionId: `q${n}`,
    questionNumber: n,
    text: `Question ${n}`,
    questionType: "MULTIPLE_CHOICE",
    marks: 4,
    answeredCount: 0,
    skippedCount: 0,
    correctCount: 0,
    partialCount: 0,
    pendingCount: 0,
    correctRate: null,
    averageScorePercent: average,
    options: picks.map(([text, isCorrect, pickedCount]) => ({ optionId: text, text, isCorrect, pickedCount })),
  };
}

describe("question insights", () => {
  it("finds the most tempting wrong option and ignores the right one", () => {
    const q = question(1, 50, [
      ["right", true, 9],
      ["close", false, 4],
      ["far", false, 1],
    ]);
    expect(mostPickedWrongOption(q)?.text).toBe("close");
    expect(mostPickedWrongOption(question(2, 90, [["right", true, 5], ["unused", false, 0]]))).toBeNull();
  });

  it("flags questions with a low mean score, not ungraded ones", () => {
    expect(isHardQuestion(question(1, 25))).toBe(true);
    expect(isHardQuestion(question(2, 75))).toBe(false);
    expect(isHardQuestion(question(3, null))).toBe(false);
  });

  it("orders hardest first and keeps ungraded questions last", () => {
    const order = hardestFirst([question(1, 80), question(2, null), question(3, 20), question(4, 20)]);
    expect(order.map((q) => q.questionNumber)).toEqual([3, 4, 1, 2]);
  });
});
