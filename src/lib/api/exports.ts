import { api } from "@/lib/axios";
import { getErrorMessage } from "@/lib/error";

export type ResultsExportFormat = "excel" | "pdf";

const MIME: Record<ResultsExportFormat, string> = {
  excel: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  pdf: "application/pdf",
};
const EXTENSION: Record<ResultsExportFormat, string> = { excel: "xlsx", pdf: "pdf" };

/** Filesystem-safe base name for a downloaded report. */
export function safeFileBase(name: string | null | undefined): string {
  const cleaned = (name || "exam").replace(/[^\w\- ]+/g, "").trim().replace(/\s+/g, "_");
  return cleaned || "exam";
}

/** Trigger a browser download for an in-memory blob. */
export function downloadBlob(blob: Blob, filename: string): void {
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.rel = "noopener";
  document.body.appendChild(a);
  a.click();
  a.remove();
  // Revoke on the next tick so the download has started in every browser.
  setTimeout(() => window.URL.revokeObjectURL(url), 0);
}

/**
 * With `responseType: "blob"`, axios hands back error bodies as Blobs, so the
 * backend's JSON `detail` must be read out of the blob to be shown.
 */
async function readBlobError(err: unknown): Promise<string> {
  const data = (err as { response?: { data?: unknown } })?.response?.data;
  if (typeof Blob !== "undefined" && data instanceof Blob) {
    try {
      const parsed = JSON.parse(await data.text());
      if (typeof parsed?.detail === "string") return parsed.detail;
    } catch {
      // not JSON: fall through to the generic message
    }
  }
  return getErrorMessage(err);
}

/** Download the server-generated Excel/PDF results report for an exam. */
export async function downloadExamResults(
  examId: string,
  format: ResultsExportFormat,
  examName?: string,
): Promise<void> {
  try {
    const res = await api.get(`/api/v1/exams/${examId}/export/${format}`, { responseType: "blob" });
    const blob = res.data instanceof Blob ? res.data : new Blob([res.data], { type: MIME[format] });
    downloadBlob(blob, `${safeFileBase(examName)}_results.${EXTENSION[format]}`);
  } catch (err) {
    throw new Error(await readBlobError(err));
  }
}

export type CsvResultRow = {
  rank: number;
  studentName: string;
  rollNo: string;
  marksObtained: number;
  maxMarks: number;
  percentage: number;
  status: string;
};

/** Quote a CSV cell and neutralise spreadsheet formula injection (=,+,-,@). */
export function csvCell(value: unknown): string {
  // Numbers (incl. negative scores under negative marking) are data, not formulas.
  if (typeof value === "number") return Number.isFinite(value) ? String(value) : "";
  let text = value === null || value === undefined ? "" : String(value);
  if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return `"${text.replace(/"/g, '""')}"`;
}

export function buildResultsCsv(rows: CsvResultRow[]): string {
  const header = ["Rank", "Student Name", "Roll Number", "Marks Obtained", "Max Marks", "Percentage", "Status"];
  const lines = rows.map((r) =>
    [r.rank, r.studentName, r.rollNo, r.marksObtained, r.maxMarks, `${r.percentage}%`, r.status].map(csvCell).join(","),
  );
  return [header.map(csvCell).join(","), ...lines].join("\n");
}
