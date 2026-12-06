import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import ExamResultPage from "@/app/(protected)/(student-only)/student/exams/[examId]/result/page";
import { api } from "@/lib/axios";

vi.mock("next/navigation", () => ({
  useParams: () => ({ examId: "e1" }),
  useRouter: () => ({ push: vi.fn() }),
}));
vi.mock("@/lib/axios", () => ({ api: { get: vi.fn() } }));

const exam = {
  id: "e1",
  name: "Physics",
  maxMarks: 12,
  isResultsReleased: true,
  questions: [
    { id: "q1", text: "Right one", marks: 4, questionType: "MULTIPLE_CHOICE", options: [{ id: "o1", text: "Yes", isCorrect: true }] },
    { id: "q2", text: "Wrong one", marks: 4, questionType: "MULTIPLE_CHOICE", options: [{ id: "o2", text: "Trap", isCorrect: false }] },
    { id: "q3", text: "Explain inertia", marks: 4, questionType: "SHORT_ANSWER", options: [] },
    { id: "q4", text: "Left blank", marks: 4, questionType: "SHORT_ANSWER", options: [] },
  ],
};
const attempt = {
  id: "att1",
  status: "GRADED",
  marksObtained: 7,
  answers: [
    { id: "a1", questionId: "q1", isCorrect: "FULLY_CORRECT", marksAwarded: 4, selectedOptions: [{ optionId: "o1" }] },
    { id: "a2", questionId: "q2", isCorrect: "INCORRECT", marksAwarded: 0, selectedOptions: [{ optionId: "o2" }] },
    {
      id: "a3",
      questionId: "q3",
      isCorrect: "PARTIALLY_CORRECT",
      marksAwarded: 3,
      textAnswer: "Objects keep moving",
      feedback: "Mention the net force.",
    },
    { id: "a4", questionId: "q4", textAnswer: "" },
  ],
};

function mockApi() {
  vi.mocked(api.get).mockImplementation(async (url: string) => {
    if (url === "/api/v1/exams/e1") return { data: exam };
    if (url === "/api/v1/exams/student") return { data: [{ id: "e1", attemptId: "att1" }] };
    if (url === "/api/v1/attempts/att1") return { data: attempt };
    throw new Error(`unexpected ${url}`);
  });
}

describe("student result review", () => {
  it("shows the written answer and teacher feedback", async () => {
    mockApi();
    render(<ExamResultPage />);
    const card = (await screen.findByText("Explain inertia")).closest("article")!;
    expect(within(card).getByText("Objects keep moving")).toBeInTheDocument();
    expect(within(card).getByText("Mention the net force.")).toBeInTheDocument();
  });

  it("filters the review to mistakes or unanswered questions", async () => {
    mockApi();
    render(<ExamResultPage />);
    await screen.findByText("Right one");
    expect(screen.getByText(/1 correct · 1 partly correct · 1 incorrect · 1 not answered/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /Mistakes/ }));
    expect(screen.queryByText("Right one")).toBeNull();
    expect(screen.getByText("Wrong one")).toBeInTheDocument();
    expect(screen.getByText("Explain inertia")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /Not answered/ }));
    expect(screen.getByText("Left blank")).toBeInTheDocument();
    expect(screen.queryByText("Wrong one")).toBeNull();
  });
});
