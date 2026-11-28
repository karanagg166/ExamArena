import React, { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ExamForm } from "@/components/exam/ExamForm";
import { validateExam } from "@/lib/exam-validation";
import type { ExamType } from "@/types";

type FormExam = Parameters<typeof ExamForm>[0]["exam"];

function Harness({ onState }: { onState: (exam: FormExam) => void }) {
  const [exam, setExam] = useState<FormExam>({
    name: "Mock JEE",
    description: "d",
    scheduledAt: "2026-12-01T04:30:00.000Z",
    duration: 60,
    type: "MOCK" as ExamType,
    maxMarks: 0,
    isPublished: false,
    isPublic: true,
    negativeMarking: false,
    negativeMarks: 0,
  });
  return (
    <ExamForm
      exam={exam}
      onChange={(u) =>
        setExam((prev) => {
          const next = { ...prev, ...u };
          onState(next);
          return next;
        })
      }
    />
  );
}

describe("ExamForm marking and access settings", () => {
  it("lets the teacher enable negative marking with a deduction", async () => {
    const onState = vi.fn();
    render(<Harness onState={onState} />);
    await userEvent.click(screen.getByRole("button", { name: "On" }));
    const input = screen.getByLabelText(/marks deducted per wrong answer/i);
    expect(input).toHaveValue(1);
    await userEvent.clear(input);
    await userEvent.type(input, "0.25");
    expect(onState).toHaveBeenLastCalledWith(expect.objectContaining({ negativeMarking: true, negativeMarks: 0.25 }));
  });

  it("asks for an access password when switching to password protected", async () => {
    render(<Harness onState={vi.fn()} />);
    await userEvent.click(screen.getByRole("button", { name: /password protected/i }));
    expect(screen.getByLabelText(/exam access password/i)).toBeInTheDocument();
  });
});

describe("validateExam access and marking rules", () => {
  const base = {
    name: "E",
    description: "d",
    scheduledAt: "2026-12-01T04:30:00.000Z",
    duration: 30,
    type: "QUIZ" as ExamType,
    maxMarks: 1,
    isPublished: false,
    questions: [
      {
        text: "Q",
        marks: 1,
        questionNumber: 1,
        section: "Section A",
        questionType: "SHORT_ANSWER" as const,
      },
    ],
  };

  it("rejects a private exam without a password unless one is already configured", () => {
    expect(validateExam({ ...base, isPublic: false, accessPassword: "" })).toMatch(/access password/i);
    expect(validateExam({ ...base, isPublic: false, hasAccessPassword: true })).toBeNull();
    expect(validateExam({ ...base, isPublic: false, accessPassword: "s3cret" })).toBeNull();
  });

  it("rejects negative marking with no deduction", () => {
    expect(validateExam({ ...base, negativeMarking: true, negativeMarks: 0 })).toMatch(/deducted/i);
    expect(validateExam({ ...base, negativeMarking: true, negativeMarks: 1 })).toBeNull();
  });
});
