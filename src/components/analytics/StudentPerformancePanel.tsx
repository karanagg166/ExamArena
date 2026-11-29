"use client";

import { Award, BarChart3, CheckCircle2, Clock, TrendingDown, TrendingUp } from "lucide-react";
import { humanizeStatus } from "@/lib/format";
import { StatCard } from "@/components/ui/stat-card";
import { EmptyState } from "@/components/ui/empty-state";
import { GlassCard } from "@/components/ui/glass-card";
import { Badge } from "@/components/ui/badge";
import { formatDateTimeIST } from "@/lib/date";
import type { StudentResults } from "@/types/analytics";

const pct = (value: number | null | undefined) => (typeof value === "number" ? `${value.toFixed(1)}%` : "—");

/** Summary tiles plus per-exam history for one student's results. */
export function StudentPerformancePanel({ data }: { data: StudentResults }) {
  const { summary, history } = data;

  if (history.length === 0) {
    return (
      <EmptyState
        icon={BarChart3}
        title="No completed exams yet"
        description="Your performance analytics appear here once you submit an exam."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Exams taken" value={summary.totalExams} icon={BarChart3} />
        <StatCard label="Average" value={pct(summary.averagePercentage)} icon={TrendingUp} />
        <StatCard label="Highest" value={pct(summary.highestPercentage)} icon={Award} trend="up" />
        <StatCard label="Lowest" value={pct(summary.lowestPercentage)} icon={TrendingDown} trend="down" />
      </div>

      <div className="flex flex-wrap gap-3 text-sm text-[var(--text-muted)]">
        <span className="inline-flex items-center gap-1.5">
          <CheckCircle2 className="w-4 h-4 text-success" /> Passed {summary.passed}
        </span>
        <span>Failed {summary.failed}</span>
        {summary.pendingSubjectiveGradingExams > 0 && (
          <span className="inline-flex items-center gap-1.5">
            <Clock className="w-4 h-4 text-warning" /> {summary.pendingSubjectiveGradingExams} awaiting grading
          </span>
        )}
      </div>

      <GlassCard padding="none" className="overflow-x-auto">
        <table className="w-full text-sm text-left">
          <caption className="sr-only">Exam history</caption>
          <thead className="text-xs text-[var(--text-muted)] border-b border-[var(--border-subtle)]">
            <tr>
              <th scope="col" className="py-3 px-4">Exam</th>
              <th scope="col" className="py-3 px-4">Date</th>
              <th scope="col" className="py-3 px-4 text-center">Score</th>
              <th scope="col" className="py-3 px-4 text-center">Percentage</th>
              <th scope="col" className="py-3 px-4 text-center">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-subtle)]">
            {history.map((item) => {
              const released = item.isResultsReleased ?? item.marksObtained !== null;
              return (
                <tr key={item.attemptId}>
                  <td className="py-3 px-4">
                    <p className="font-medium text-[var(--text-primary)]">{item.examTitle}</p>
                    <p className="text-xs text-[var(--text-muted)]">{item.subject}</p>
                  </td>
                  <td className="py-3 px-4 text-[var(--text-muted)]">
                    {item.date ? formatDateTimeIST(item.date) : "—"}
                  </td>
                  <td className="py-3 px-4 text-center">
                    {released && item.marksObtained !== null ? `${item.marksObtained} / ${item.maxMarks}` : "Pending release"}
                  </td>
                  <td className="py-3 px-4 text-center">{released ? pct(item.percentage) : "—"}</td>
                  <td className="py-3 px-4 text-center">
                    <Badge variant={item.isFinalized ? "success" : "warning"}>{humanizeStatus(item.status)}</Badge>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </GlassCard>
    </div>
  );
}
