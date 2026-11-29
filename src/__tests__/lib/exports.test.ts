import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/lib/axios";
import { buildResultsCsv, csvCell, downloadExamResults, safeFileBase } from "@/lib/api/exports";

vi.mock("@/lib/axios", () => ({ api: { get: vi.fn() } }));

describe("results exports", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.URL.createObjectURL = vi.fn(() => "blob:mock");
    window.URL.revokeObjectURL = vi.fn();
  });

  it("escapes quotes and neutralises formula injection in CSV cells", () => {
    expect(csvCell('O"Brien')).toBe('"O""Brien"');
    expect(csvCell("=HYPERLINK(evil)")).toBe(`"'=HYPERLINK(evil)"`);
    expect(csvCell("@cmd")).toBe(`"'@cmd"`);
    // negative scores under negative marking stay numeric
    expect(csvCell(-2)).toBe("-2");
  });

  it("builds a header row plus one row per result", () => {
    const csv = buildResultsCsv([
      { rank: 1, studentName: "A, B", rollNo: "01", marksObtained: 9, maxMarks: 10, percentage: 90, status: "GRADED" },
    ]);
    const lines = csv.split("\n");
    expect(lines).toHaveLength(2);
    expect(lines[1]).toBe('1,"A, B","01",9,10,"90%","GRADED"');
  });

  it("sanitises the download file name", () => {
    expect(safeFileBase("Mid/term: Algebra?")).toBe("Midterm_Algebra");
    expect(safeFileBase("")).toBe("exam");
  });

  it("requests the backend export as a blob and downloads it", async () => {
    vi.mocked(api.get).mockResolvedValueOnce({ data: new Blob(["xlsx"]) });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    await downloadExamResults("exam1", "excel", "Final Exam");
    expect(api.get).toHaveBeenCalledWith("/api/v1/exams/exam1/export/excel", { responseType: "blob" });
    expect(click).toHaveBeenCalled();
    click.mockRestore();
  });

  it("surfaces the backend detail hidden inside a blob error body", async () => {
    vi.mocked(api.get).mockRejectedValueOnce({
      response: { status: 403, data: new Blob([JSON.stringify({ detail: "Not allowed to export" })]) },
    });
    await expect(downloadExamResults("exam1", "pdf")).rejects.toThrow("Not allowed to export");
  });
});
