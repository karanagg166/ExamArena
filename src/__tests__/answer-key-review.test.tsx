import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { AnswerKeyImportReview } from "@/components/imports/AnswerKeyImportReview";
import type { AnswerKeyImport } from "@/types/answer-key-import";
import type { Question } from "@/types/question";

function review(questionType: Question["questionType"]) {
  const onConfirm = vi.fn();
  const question: Question = {
    id: "q", questionNumber: 1, questionType, text: "Pick a planet",
    section: "1", marks: 2, examId: "exam", createdAt: "", updatedAt: "",
    options: ["Venus", "Mars"].map((text, index) => ({
      text, id: text, questionId: "q", optionNumber: index + 1, isCorrect: false,
    })),
  };
  const importData: AnswerKeyImport = {
    id: "draft", teacherId: "teacher", examId: "exam", status: "NEEDS_REVIEW",
    originalFileName: "key.pdf", fileType: "application/pdf", fileSize: 100,
    sourceType: "PDF_TEXT", createdAt: "", updatedAt: "", warnings: [],
    totalAnswers: 1, matchedCount: 1, ambiguousCount: 0, unmatchedCount: 0,
    answers: [{
      question_reference: "1", matched_question_id: "q", status: "MATCHED",
      matched_option_ids: ["Mars"], selected_options: ["B"], confidence: "HIGH",
      warnings: [], rubric: [], candidate_question_ids: [], match_confidence: 1,
    }],
  };
  render(<AnswerKeyImportReview importData={importData} examQuestions={[question]}
    onSaveDraft={vi.fn()} onConfirm={onConfirm} onCancel={vi.fn()}
    isConfirming={false} isSaving={false} />);
  return () => {
    fireEvent.click(screen.getByRole("button", { name: "Apply to Exam Questions" }));
    return onConfirm.mock.calls[0][1][0].matched_option_ids;
  };
}

it("shows the matched option and sends the teacher's correction", () => {
  const confirm = review("MULTIPLE_CHOICE");
  const select = screen.getByRole("combobox", { name: /Correct Option/ }) as HTMLSelectElement;
  expect(select.value).toBe("Mars");
  fireEvent.change(select, { target: { value: "Venus" } });
  expect(confirm()).toEqual(["Venus"]);
});

it("preserves an existing selection when adding another correct answer", () => {
  const confirm = review("MULTIPLE_SELECT");
  fireEvent.click(screen.getByRole("checkbox", { name: "Venus" }));
  expect(confirm()).toEqual(["Mars", "Venus"]);
});
