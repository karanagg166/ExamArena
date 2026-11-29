import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { RubricEditor } from "@/components/question/RubricEditor";
import { api } from "@/lib/axios";
import type { Question } from "@/types";

vi.mock("@/lib/axios", () => ({ api: { patch: vi.fn() } }));

it("edits a subjective rubric and saves only when criterion marks balance", async () => {
  const question: Question = {
    id: "design-question",
    questionNumber: 1,
    text: "Design a queue consumer.",
    section: "Design",
    marks: 5,
    questionType: "ESSAY",
    examId: "design-exam",
    createdAt: "",
    updatedAt: "",
  };
  const onSaved = vi.fn();
  vi.mocked(api.patch).mockResolvedValueOnce({ data: question });
  const user = userEvent.setup();
  render(<RubricEditor question={question} onSaved={onSaved} />);

  await user.click(screen.getByRole("button", { name: "Edit grading rubric" }));
  await user.type(screen.getByLabelText("Reference answer"), "Use idempotent handlers.");
  await user.click(screen.getByRole("button", { name: "Add criterion" }));
  const first = within(screen.getByRole("group", { name: "Criterion 1" }));
  await user.type(first.getByLabelText("Criterion name"), "Retry handling");
  await user.type(first.getByLabelText("Marks"), "3");
  expect(screen.getByRole("button", { name: "Save rubric" })).toBeDisabled();
  await user.click(screen.getByRole("button", { name: "Add criterion" }));
  const second = within(screen.getByRole("group", { name: "Criterion 2" }));
  await user.type(second.getByLabelText("Criterion name"), "Idempotency");
  await user.type(second.getByLabelText("Marks"), "2");
  await user.click(screen.getByRole("button", { name: "Save rubric" }));

  expect(api.patch).toHaveBeenCalledWith("/api/v1/questions/design-question", {
    referenceAnswer: "Use idempotent handlers.",
    gradingRubric: [
      { criterion: "Retry handling", marks: 3 },
      { criterion: "Idempotency", marks: 2 },
    ],
  });
  expect(onSaved).toHaveBeenCalledWith(question);
});
