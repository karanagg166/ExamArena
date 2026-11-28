"use client";

import { useState } from "react";
import { Download, FileSpreadsheet, FileText, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  buildResultsCsv,
  downloadBlob,
  downloadExamResults,
  safeFileBase,
  type CsvResultRow,
  type ResultsExportFormat,
} from "@/lib/api/exports";

interface ResultsExportButtonsProps {
  examId: string;
  examName?: string;
  rows: CsvResultRow[];
}

/** Excel/PDF (server-rendered) and CSV (client-side) result exports. */
export function ResultsExportButtons({ examId, examName, rows }: ResultsExportButtonsProps) {
  const [busy, setBusy] = useState<ResultsExportFormat | null>(null);
  const empty = rows.length === 0;

  const exportServer = async (format: ResultsExportFormat) => {
    setBusy(format);
    try {
      await downloadExamResults(examId, format, examName);
      toast.success(format === "excel" ? "Excel report downloaded." : "PDF report downloaded.");
    } catch (err) {
      const label = format === "excel" ? "Excel" : "PDF";
      toast.error(`Failed to export ${label} results: ${(err as Error).message}`);
    } finally {
      setBusy(null);
    }
  };

  const exportCsv = () => {
    const blob = new Blob([buildResultsCsv(rows)], { type: "text/csv;charset=utf-8" });
    downloadBlob(blob, `${safeFileBase(examName)}_results.csv`);
  };

  return (
    <>
      <Button
        variant="outline"
        size="sm"
        onClick={() => exportServer("excel")}
        disabled={empty || busy !== null}
        className="flex items-center gap-1.5 border-emerald-500/40 text-emerald-600 dark:text-emerald-400 hover:bg-emerald-50 dark:hover:bg-emerald-950/30"
      >
        {busy === "excel" ? <Loader2 size={15} className="animate-spin" /> : <FileSpreadsheet size={15} />}
        Export Excel
      </Button>
      <Button
        variant="outline"
        size="sm"
        onClick={() => exportServer("pdf")}
        disabled={empty || busy !== null}
        className="flex items-center gap-1.5 border-blue-500/40 text-blue-600 dark:text-blue-400 hover:bg-blue-50 dark:hover:bg-blue-950/30"
      >
        {busy === "pdf" ? <Loader2 size={15} className="animate-spin" /> : <FileText size={15} />}
        Export PDF
      </Button>
      <Button variant="outline" size="sm" onClick={exportCsv} disabled={empty} className="flex items-center gap-1.5">
        <Download size={15} />
        CSV
      </Button>
    </>
  );
}
