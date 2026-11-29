import React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ResultsExportButtons } from "@/components/exam/ResultsExportButtons";
import { downloadExamResults } from "@/lib/api/exports";
import { toast } from "sonner";

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));
vi.mock("@/lib/api/exports", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/exports")>();
  return { ...actual, downloadExamResults: vi.fn(), downloadBlob: vi.fn() };
});

const rows = [
  { rank: 1, studentName: "A", rollNo: "1", marksObtained: 5, maxMarks: 5, percentage: 100, status: "GRADED" },
];

describe("ResultsExportButtons", () => {
  beforeEach(() => vi.clearAllMocks());

  it("downloads the Excel report and confirms", async () => {
    vi.mocked(downloadExamResults).mockResolvedValueOnce();
    render(<ResultsExportButtons examId="e1" examName="Final" rows={rows} />);
    await userEvent.click(screen.getByRole("button", { name: /export excel/i }));
    expect(downloadExamResults).toHaveBeenCalledWith("e1", "excel", "Final");
    await waitFor(() => expect(toast.success).toHaveBeenCalled());
  });

  it("shows an error toast instead of a blocking alert when PDF export fails", async () => {
    vi.mocked(downloadExamResults).mockRejectedValueOnce(new Error("Exam not found"));
    render(<ResultsExportButtons examId="e1" rows={rows} />);
    await userEvent.click(screen.getByRole("button", { name: /export pdf/i }));
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith(expect.stringContaining("Exam not found")));
  });

  it("disables exports when there are no results", () => {
    render(<ResultsExportButtons examId="e1" rows={[]} />);
    expect(screen.getByRole("button", { name: /export excel/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /export pdf/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /csv/i })).toBeDisabled();
  });
});
