import React from "react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { AttemptQuestion } from "@/components/attempt/AttemptQuestion";
import * as attemptEngine from "@/hooks/useAttemptEngine";
import type { Question } from "@/types/question";

vi.mock("@/hooks/useAttemptEngine", () => ({ useAttemptEngine: vi.fn() }));

const mcq = {
  id: "q1",
  examId: "e1",
  text: "2 + 2 = ?",
  questionNumber: 1,
  marks: 4,
  questionType: "MULTIPLE_CHOICE",
  options: [
    { id: "o1", text: "3" },
    { id: "o2", text: "4" },
  ],
} as unknown as Question;

const engine = {
  answers: {},
  updateAnswer: vi.fn(),
  markQuestionForReview: vi.fn(),
  unmarkQuestionForReview: vi.fn(),
};

function renderQuestion(props: Partial<React.ComponentProps<typeof AttemptQuestion>> = {}) {
  const onNext = vi.fn();
  const onPrev = vi.fn();
  render(<AttemptQuestion question={mcq} shortcutsEnabled onNext={onNext} onPrev={onPrev} {...props} />);
  return { onNext, onPrev };
}

describe("AttemptQuestion keyboard shortcuts", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.localStorage.clear();
    vi.mocked(attemptEngine.useAttemptEngine).mockReturnValue(
      engine as unknown as ReturnType<typeof attemptEngine.useAttemptEngine>,
    );
  });

  it("selects an option by its letter", () => {
    renderQuestion();
    fireEvent.keyDown(window, { key: "b" });
    expect(engine.updateAnswer).toHaveBeenCalledWith("q1", undefined, [{ optionId: "o2" }]);
  });

  it("moves between questions with the arrow keys", () => {
    const { onNext, onPrev } = renderQuestion();
    fireEvent.keyDown(window, { key: "ArrowRight" });
    fireEvent.keyDown(window, { key: "ArrowLeft" });
    expect(onNext).toHaveBeenCalledTimes(1);
    expect(onPrev).toHaveBeenCalledTimes(1);
  });

  it("flags the question for review with R", () => {
    renderQuestion();
    fireEvent.keyDown(window, { key: "r" });
    expect(engine.markQuestionForReview).toHaveBeenCalledWith("q1");
  });

  it("does nothing while shortcuts are off (e.g. a dialog is open)", () => {
    const { onNext } = renderQuestion({ shortcutsEnabled: false });
    fireEvent.keyDown(window, { key: "a" });
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(engine.updateAnswer).not.toHaveBeenCalled();
    expect(onNext).not.toHaveBeenCalled();
    expect(screen.queryByText(/Keyboard:/)).toBeNull();
  });

  it("lets the student turn the single-key shortcuts off, and remembers it (WCAG 2.1.4)", () => {
    const { onNext } = renderQuestion();
    fireEvent.click(screen.getByRole("button", { name: "Turn off shortcuts" }));
    fireEvent.keyDown(window, { key: "a" });
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(engine.updateAnswer).not.toHaveBeenCalled();
    expect(onNext).not.toHaveBeenCalled();
    expect(screen.getByText(/Keyboard shortcuts are off/)).toBeInTheDocument();
    expect(window.localStorage.getItem("examArena.examShortcutsOff")).toBe("1");

    fireEvent.click(screen.getByRole("button", { name: "Turn on shortcuts" }));
    fireEvent.keyDown(window, { key: "a" });
    expect(engine.updateAnswer).toHaveBeenCalledWith("q1", undefined, [{ optionId: "o1" }]);
  });
});
