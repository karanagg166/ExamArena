import React from "react";
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { StudentPerformancePanel } from "@/components/analytics/StudentPerformancePanel";
import type { StudentResults } from "@/types/analytics";

const summary = {
  studentId: "s1",
  studentName: "Asha",
  rollNo: "7",
  totalExams: 2,
  averagePercentage: 72.5,
  highestPercentage: 90,
  lowestPercentage: 55,
  passed: 2,
  failed: 0,
  pendingSubjectiveGradingExams: 1,
};

const base = { limit: 50, offset: 0, totalCount: 2 };

describe("StudentPerformancePanel", () => {
  it("shows the summary and hides scores of unreleased exams", () => {
    const data: StudentResults = {
      ...base,
      summary,
      history: [
        {
          attemptId: "a1", examId: "e1", examTitle: "Algebra", examCode: "ALG", subject: "MATHS",
          date: "2026-11-01T10:00:00Z", marksObtained: 18, maxMarks: 20, percentage: 90, status: "GRADED",
          isFinalized: true, isResultsReleased: true, classId: null, className: null,
        },
        {
          attemptId: "a2", examId: "e2", examTitle: "Physics", examCode: "PHY", subject: "SCIENCE",
          date: null, marksObtained: null, maxMarks: 20, percentage: null, status: "SUBMITTED",
          isFinalized: false, isResultsReleased: false, classId: null, className: null,
        },
      ],
    };
    render(<StudentPerformancePanel data={data} />);
    expect(screen.getByText("72.5%")).toBeInTheDocument();
    expect(screen.getByText("18 / 20")).toBeInTheDocument();
    expect(screen.getByText("Pending release")).toBeInTheDocument();
    expect(screen.getByText(/1 awaiting grading/)).toBeInTheDocument();
  });

  it("renders an empty state with no history", () => {
    render(<StudentPerformancePanel data={{ ...base, totalCount: 0, summary, history: [] }} />);
    expect(screen.getByText(/no completed exams yet/i)).toBeInTheDocument();
  });
});
