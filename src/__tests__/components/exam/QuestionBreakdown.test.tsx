import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { QuestionBreakdown } from "@/components/exam/QuestionBreakdown";
import { fetchExamQuestionAnalytics } from "@/lib/api/analytics";

vi.mock("@/lib/api/analytics", () => ({ fetchExamQuestionAnalytics: vi.fn() }));

const base = {
  questionType: "MULTIPLE_CHOICE",
  marks: 4,
  skippedCount: 0,
  partialCount: 0,
  pendingCount: 0,
};

describe("QuestionBreakdown", () => {
  beforeEach(() => vi.clearAllMocks());

  it("lists each question with its results and can sort hardest first", async () => {
    vi.mocked(fetchExamQuestionAnalytics).mockResolvedValue({
      examId: "e1",
      finishedAttempts: 10,
      questions: [
        { ...base, questionId: "q1", questionNumber: 1, text: "Easy one", answeredCount: 10, correctCount: 9, correctRate: 90, averageScorePercent: 90, options: [] },
        {
          ...base,
          questionId: "q2",
          questionNumber: 2,
          text: "Tricky one",
          answeredCount: 8,
          correctCount: 2,
          correctRate: 25,
          averageScorePercent: 20,
          options: [
            { optionId: "a", text: "Right", isCorrect: true, pickedCount: 2 },
            { optionId: "b", text: "Trap", isCorrect: false, pickedCount: 6 },
          ],
        },
      ],
    });

    render(<QuestionBreakdown examId="e1" />);

    expect(await screen.findByText("Across 10 finished attempts. Skipped questions count as zero.")).toBeInTheDocument();
    const rows = () => screen.getAllByRole("row").slice(1);
    expect(within(rows()[0]).getByText("Q1")).toBeInTheDocument();
    expect(within(rows()[1]).getByText("Hard")).toBeInTheDocument();
    expect(within(rows()[1]).getByText("Trap")).toBeInTheDocument();
    expect(within(rows()[1]).getByText("8/10")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Hardest first" }));
    expect(within(rows()[0]).getByText("Q2")).toBeInTheDocument();
  });

  it("explains when nobody has finished yet", async () => {
    vi.mocked(fetchExamQuestionAnalytics).mockResolvedValue({ examId: "e1", finishedAttempts: 0, questions: [] });
    render(<QuestionBreakdown examId="e1" />);
    expect(await screen.findByText("No one has finished this exam yet.")).toBeInTheDocument();
  });

  it("shows a load failure as an alert", async () => {
    vi.mocked(fetchExamQuestionAnalytics).mockRejectedValue({ response: { status: 403, data: { detail: "Not authorized" } } });
    render(<QuestionBreakdown examId="e1" />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Not authorized");
  });
});
