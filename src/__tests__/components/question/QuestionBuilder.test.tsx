import React, { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QuestionList } from "@/components/question/QuestionList";
import type { QuestionUpsert } from "@/types";

function Builder({ initial, onState }: { initial: QuestionUpsert[]; onState: (q: QuestionUpsert[]) => void }) {
  const [questions, setQuestions] = useState(initial);
  return (
    <>
      <QuestionList
        questions={questions}
        onChange={(q) => {
          setQuestions(q);
          onState(q);
        }}
      />
      <button onClick={() => setQuestions((prev) => [...prev, { ...prev[0], text: "Imported", section: "Section C" }])}>
        simulate import
      </button>
    </>
  );
}

const essay: QuestionUpsert = {
  text: "Explain inertia",
  marks: 5,
  questionNumber: 1,
  section: "Section A",
  questionType: "ESSAY",
};

describe("QuestionList builder", () => {
  it("shows sections that appear after mount (paper import reload)", async () => {
    render(<Builder initial={[essay]} onState={vi.fn()} />);
    expect(screen.queryByText("Imported")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "simulate import" }));
    // regression: questions in a section unknown at mount were never rendered
    expect(screen.getByText("Imported")).toBeInTheDocument();
  });

  it("records difficulty and category on a question", async () => {
    const onState = vi.fn();
    render(<Builder initial={[essay]} onState={onState} />);
    await userEvent.click(screen.getByText("Explain inertia"));
    await userEvent.selectOptions(screen.getByLabelText("Difficulty"), "HARD");
    expect(onState).toHaveBeenLastCalledWith([expect.objectContaining({ difficulty: "HARD" })]);
    await userEvent.type(screen.getByLabelText(/category/i), "M");
    expect(onState).toHaveBeenLastCalledWith([expect.objectContaining({ category: "M" })]);
  });
});
