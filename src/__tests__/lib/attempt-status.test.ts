import { describe, expect, it } from "vitest";
import {
  buildSubmitAnswers,
  countUnanswered,
  isAttemptClosedError,
  isAttemptFinished,
  studentExamHref,
} from "@/lib/attempt-status";

describe("attempt-status", () => {
  it("treats EXPIRED like SUBMITTED/GRADED (server closes overdue attempts)", () => {
    expect(isAttemptFinished("EXPIRED")).toBe(true);
    expect(isAttemptFinished("SUBMITTED")).toBe(true);
    expect(isAttemptFinished("GRADED")).toBe(true);
    expect(isAttemptFinished("IN_PROGRESS")).toBe(false);
    expect(isAttemptFinished(undefined)).toBe(false);
  });

  it("routes exam cards by attempt status", () => {
    expect(studentExamHref("e1", "EXPIRED")).toBe("/student/exams/e1/result");
    expect(studentExamHref("e1", "IN_PROGRESS")).toBe("/student/exams/e1/attempt");
    expect(studentExamHref("e1", "NOT_ATTEMPTED")).toBe("/student/exams/e1/start");
  });

  it("recognises every backend 'attempt closed' message", () => {
    // attempts/crud.py submit + draft error strings
    expect(isAttemptClosedError("This exam has already been submitted and attempted.")).toBe(true);
    expect(isAttemptClosedError("Cannot modify answers for an already submitted attempt")).toBe(true);
    expect(isAttemptClosedError("Exam submission time exceeded. The deadline for this exam has passed.")).toBe(true);
    expect(isAttemptClosedError("Exam time has expired")).toBe(true);
    // Submit after the server already closed the attempt as EXPIRED (e.g. a
    // teacher opened the results page while this tab was offline).
    expect(isAttemptClosedError("This attempt is closed and can no longer be submitted.")).toBe(true);
    expect(isAttemptClosedError("Network Error")).toBe(false);
    expect(isAttemptClosedError(undefined)).toBe(false);
  });

  it("never sends answers without a server id (would 422 the whole submit)", () => {
    const payload = buildSubmitAnswers({
      q1: { id: "a1", selectedOptions: [{ optionId: "o1" }] },
      q2: { id: "", textAnswer: "unsynced" },
      q3: { id: "a3", textAnswer: "essay" },
    });
    expect(payload).toEqual([
      { id: "a1", textAnswer: undefined, selectedOptions: [{ optionId: "o1" }] },
      { id: "a3", textAnswer: "essay", selectedOptions: undefined },
    ]);
  });

  it("counts a question flagged for review but left blank as unanswered", () => {
    const answers = {
      q1: { status: "ANSWERED", selectedOptions: [{ optionId: "o1" }] },
      q2: { status: "MARKED_FOR_REVIEW", selectedOptions: [] },
      q3: { status: "MARKED_FOR_REVIEW", textAnswer: "flagged but answered" },
      q4: { status: "VISITED_NOT_ANSWERED", textAnswer: "   " },
    };
    expect(countUnanswered(answers)).toBe(2);
  });
});
