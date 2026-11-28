import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { QuestionGenerator } from "@/components/ai/QuestionGenerator";
import { aiApi } from "@/lib/api/ai";
import { useQuestionStore } from "@/stores/useQuestionStore";
import type { QuestionDraft } from "@/types/ai";

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));
vi.mock("@/lib/api/ai", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/ai")>();
  return { ...actual, aiApi: { generateQuestions: vi.fn() } };
});

const mcq: QuestionDraft = {
  draftId: "d1",
  questionType: "MULTIPLE_CHOICE",
  text: "Which organelle makes ATP?",
  marks: 2,
  difficulty: "MEDIUM",
  options: [
    { text: "Mitochondria", isCorrect: true },
    { text: "Nucleus", isCorrect: false },
    { text: "Ribosome", isCorrect: false },
  ],
  referenceAnswer: null,
  explanation: "Mitochondria run respiration.",
  gradingRubric: null,
  topic: "cells",
  warnings: [],
};
const essay: QuestionDraft = {
  ...mcq,
  draftId: "d2",
  questionType: "ESSAY",
  text: "Explain respiration.",
  options: [],
  referenceAnswer: "Glucose is oxidised to release energy.",
  gradingRubric: [{ criterion: "Process", marks: 2, description: "" }],
  warnings: ["Rubric was rebuilt as a single criterion; please review it."],
};

const createQuestion = vi.fn();

beforeEach(() => {
  vi.mocked(aiApi.generateQuestions).mockReset().mockResolvedValue({
    drafts: [mcq, essay], warnings: [], provider: "stub", requestId: "r",
  });
  createQuestion.mockReset().mockResolvedValue({ success: true, data: { id: "q-new" } });
  useQuestionStore.setState({ createQuestion });
});

async function generate() {
  const user = userEvent.setup();
  const onAccepted = vi.fn();
  render(<QuestionGenerator examId="exam-1" existingCount={4} onAccepted={onAccepted} />);
  await user.type(screen.getByLabelText("Topic"), "cells");
  await user.click(screen.getByRole("button", { name: /generate drafts/i }));
  await screen.findByLabelText("Draft question 1");
  return { user, onAccepted };
}

describe("QuestionGenerator", () => {
  it("validates the topic before calling the API", async () => {
    const user = userEvent.setup();
    render(<QuestionGenerator examId="exam-1" existingCount={0} />);
    await user.click(screen.getByRole("button", { name: /generate drafts/i }));
    expect(screen.getByRole("alert")).toHaveTextContent("at least 3 characters");
    expect(aiApi.generateQuestions).not.toHaveBeenCalled();
  });

  it("requests drafts with the chosen settings and shows warnings and the disclaimer", async () => {
    await generate();
    expect(aiApi.generateQuestions).toHaveBeenCalledWith(expect.objectContaining({
      examId: "exam-1", topic: "cells", count: 3, questionTypes: ["MULTIPLE_CHOICE"], difficulty: "MEDIUM",
    }));
    expect(screen.getAllByText(/AI-generated draft/)).toHaveLength(2);
    expect(screen.getByText(/Rubric was rebuilt/)).toBeInTheDocument();
  });

  it("accepts a draft through the existing question-create path with mapped payload", async () => {
    const { user, onAccepted } = await generate();
    const card = within(screen.getByLabelText("Draft question 1"));
    await user.click(card.getByRole("button", { name: /accept/i }));
    expect(createQuestion).toHaveBeenCalledWith({
      examId: "exam-1",
      questionNumber: 5,
      section: "Section A",
      text: "Which organelle makes ATP?",
      marks: 2,
      questionType: "MULTIPLE_CHOICE",
      explanation: "Mitochondria run respiration.",
      referenceAnswer: undefined,
      gradingRubric: undefined,
      options: [
        { text: "Mitochondria", isCorrect: true, optionNumber: 1 },
        { text: "Nucleus", isCorrect: false, optionNumber: 2 },
        { text: "Ribosome", isCorrect: false, optionNumber: 3 },
      ],
    });
    expect(onAccepted).toHaveBeenCalledWith({ id: "q-new" });
    expect(screen.queryByText("Which organelle makes ATP?")).not.toBeInTheDocument();
  });

  it("rejects a draft locally without saving", async () => {
    const { user } = await generate();
    const card = within(screen.getByLabelText("Draft question 2"));
    await user.click(card.getByRole("button", { name: /reject/i }));
    expect(screen.queryByLabelText("Draft question 2")).not.toBeInTheDocument();
    expect(createQuestion).not.toHaveBeenCalled();
  });

  it("blocks accepting when edited marks no longer match the rubric", async () => {
    const { user } = await generate();
    const card = within(screen.getByLabelText("Draft question 2"));
    const marks = card.getByLabelText("Marks");
    await user.clear(marks);
    await user.type(marks, "5");
    expect(card.getByRole("button", { name: /accept/i })).toBeDisabled();
  });

  it("shows a friendly error when generation fails", async () => {
    vi.mocked(aiApi.generateQuestions).mockRejectedValue({ response: { status: 502, data: {} } });
    const user = userEvent.setup();
    render(<QuestionGenerator examId="exam-1" existingCount={0} />);
    await user.type(screen.getByLabelText("Topic"), "cells");
    await user.click(screen.getByRole("button", { name: /generate drafts/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("temporarily unavailable");
  });
});
