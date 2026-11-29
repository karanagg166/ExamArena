import React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import StudentExamsPage from "@/app/(protected)/(student-only)/student/exams/page";
import { api } from "@/lib/axios";

const params = vi.hoisted(() => ({ tab: null as string | null }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => ({ get: () => params.tab }),
  useRouter: () => ({ push: vi.fn() }),
}));
vi.mock("@/lib/axios", () => ({ api: { get: vi.fn() } }));

const exam = (id: string, name: string, studentStatus: string) => ({
  id, name, studentStatus, attemptId: studentStatus === "NOT_ATTEMPTED" ? null : `att-${id}`,
  type: "QUIZ", duration: 30, maxMarks: 10, scheduledAt: "2026-01-01T00:00:00Z", isPublic: true,
});

describe("student exams page", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.get).mockResolvedValue({
      data: [exam("e1", "Fresh Quiz", "NOT_ATTEMPTED"), exam("e2", "Half Done", "IN_PROGRESS"), exam("e3", "Timed Out", "EXPIRED")],
    });
  });

  it("keeps resumable attempts under 'to take' and expired ones under results", async () => {
    params.tab = "pending";
    render(<StudentExamsPage />);
    expect(await screen.findByText("Half Done")).toBeInTheDocument();
    expect(screen.getByText("Fresh Quiz")).toBeInTheDocument();
    expect(screen.queryByText("Timed Out")).not.toBeInTheDocument();
    expect(screen.getByText("Half Done").closest("a")).toHaveAttribute("href", "/student/exams/e2/attempt");
  });

  it("links an expired attempt to its result", async () => {
    params.tab = "results";
    render(<StudentExamsPage />);
    expect(await screen.findByText("Timed Out")).toBeInTheDocument();
    expect(screen.queryByText("Half Done")).not.toBeInTheDocument();
    expect(screen.getByText("Timed Out").closest("a")).toHaveAttribute("href", "/student/exams/e3/result");
  });

  it("shows a retryable error instead of an empty list when loading fails", async () => {
    params.tab = null;
    vi.mocked(api.get).mockRejectedValue({ response: { status: 500, data: { detail: "Database unavailable" } } });
    render(<StudentExamsPage />);
    expect(await screen.findByText("We couldn’t load your exams")).toBeInTheDocument();
    expect(screen.getByText("Database unavailable")).toBeInTheDocument();
  });
});
