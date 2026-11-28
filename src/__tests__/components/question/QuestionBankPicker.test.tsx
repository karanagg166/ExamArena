import React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QuestionBankPicker } from "@/components/question-bank/QuestionBankPicker";
import { api } from "@/lib/axios";
import { toast } from "sonner";

vi.mock("@/lib/axios", () => ({ api: { get: vi.fn(), post: vi.fn() } }));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

const bank = [
  {
    id: "q1", examId: "other", examName: "Unit Test 1", text: "Define velocity", questionType: "SHORT_ANSWER",
    marks: 2, difficulty: "EASY", category: "Kinematics", questionNumber: 1, section: "Section A",
    createdAt: "", updatedAt: "",
  },
  {
    id: "q2", examId: "e1", examName: "This exam", text: "Already here", questionType: "SHORT_ANSWER",
    marks: 2, questionNumber: 1, section: "Section A", createdAt: "", updatedAt: "",
  },
];

describe("QuestionBankPicker", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.get).mockImplementation(async (url: string) =>
      url.endsWith("/categories") ? { data: ["Kinematics"] } : { data: bank },
    );
  });

  it("lists bank questions from other exams with difficulty and category", async () => {
    render(<QuestionBankPicker examId="e1" onCopied={vi.fn()} />);
    expect(await screen.findByText("Define velocity")).toBeInTheDocument();
    expect(screen.getByText("EASY")).toBeInTheDocument();
    expect(screen.getAllByText("Kinematics").length).toBeGreaterThan(0);
    expect(screen.queryByText("Already here")).not.toBeInTheDocument();
  });

  it("sends difficulty filters to the backend", async () => {
    render(<QuestionBankPicker examId="e1" onCopied={vi.fn()} />);
    await screen.findByText("Define velocity");
    await userEvent.selectOptions(screen.getByLabelText("Difficulty"), "HARD");
    await waitFor(() =>
      expect(api.get).toHaveBeenCalledWith("/api/v1/questions/bank", { params: { difficulty: "HARD" } }),
    );
  });

  it("copies the selected questions into the exam", async () => {
    vi.mocked(api.post).mockResolvedValueOnce({ data: [{ id: "new1" }] });
    const onCopied = vi.fn();
    render(<QuestionBankPicker examId="e1" onCopied={onCopied} />);
    await userEvent.click(await screen.findByLabelText(/select question: define velocity/i));
    await userEvent.type(screen.getByLabelText(/target section/i), "Section B");
    await userEvent.click(screen.getByRole("button", { name: /add 1 selected/i }));
    expect(api.post).toHaveBeenCalledWith("/api/v1/questions/bank/copy", {
      examId: "e1",
      questionIds: ["q1"],
      section: "Section B",
    });
    await waitFor(() => expect(onCopied).toHaveBeenCalledWith(1));
    expect(toast.success).toHaveBeenCalled();
  });
});
