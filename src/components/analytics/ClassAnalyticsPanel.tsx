"use client";

import { BarChart3, CheckCircle2, ClipboardList, Users } from "lucide-react";
import { humanizeEnum } from "@/lib/format";
import { StatCard } from "@/components/ui/stat-card";
import { GlassCard } from "@/components/ui/glass-card";
import { EmptyState } from "@/components/ui/empty-state";
import { Spinner } from "@/components/ui/loading";
import { LoadError } from "@/components/ui/load-error";
import { useAsyncData } from "@/hooks/useAsyncData";
import { fetchClassAnalytics, fetchClassLeaderboard } from "@/lib/api/analytics";

const pct = (n: number) => `${n.toFixed(1)}%`;

/** Class summary, per-exam breakdown and multi-exam leaderboard. */
export function ClassAnalyticsPanel({ classId }: { classId: string }) {
  const { data, loading, error, reload } = useAsyncData(
    async () => {
      const [results, leaderboard] = await Promise.all([
        fetchClassAnalytics(classId),
        fetchClassLeaderboard(classId),
      ]);
      return { results, leaderboard };
    },
    [classId],
  );

  if (loading) {
    return (
      <div className="flex min-h-[30vh] items-center justify-center" role="status" aria-label="Loading class analytics">
        <Spinner className="h-8 w-8 border-4" />
      </div>
    );
  }
  if (error || !data) {
    return <LoadError title="We couldn’t load class analytics" message={error} onRetry={() => void reload()} />;
  }

  const { summary, exams } = data.results;
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Students" value={summary.totalStudents} icon={Users} />
        <StatCard label="Exams" value={summary.totalExams} icon={ClipboardList} />
        <StatCard label="Class average" value={pct(summary.classAveragePercentage)} icon={BarChart3} />
        <StatCard label="Pass rate" value={pct(summary.passRate)} icon={CheckCircle2} />
      </div>

      {exams.length === 0 ? (
        <EmptyState icon={ClipboardList} title="No exam attempts yet" description="Class results appear once students submit exams." />
      ) : (
        <GlassCard padding="none" className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <caption className="sr-only">Exam performance for {summary.className}</caption>
            <thead className="text-xs text-[var(--text-muted)] border-b border-[var(--border-subtle)]">
              <tr>
                <th scope="col" className="py-3 px-4">Exam</th>
                <th scope="col" className="py-3 px-4 text-center">Attempted</th>
                <th scope="col" className="py-3 px-4 text-center">Average</th>
                <th scope="col" className="py-3 px-4 text-center">Highest</th>
                <th scope="col" className="py-3 px-4 text-center">Pass rate</th>
                <th scope="col" className="py-3 px-4 text-center">To grade</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {exams.map((exam) => (
                <tr key={exam.examId}>
                  <td className="py-3 px-4">
                    <p className="font-medium text-[var(--text-primary)]">{exam.examTitle}</p>
                    <p className="text-xs text-[var(--text-muted)]">{humanizeEnum(exam.subject)}</p>
                  </td>
                  <td className="py-3 px-4 text-center">{exam.studentsAttempted}</td>
                  <td className="py-3 px-4 text-center">{pct(exam.averagePercentage)}</td>
                  <td className="py-3 px-4 text-center">{pct(exam.highestPercentage)}</td>
                  <td className="py-3 px-4 text-center">{pct(exam.passRate)}</td>
                  <td className="py-3 px-4 text-center">{exam.pendingSubjectiveCount}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </GlassCard>
      )}

      <div className="space-y-3">
        <h3 className="text-lg font-semibold text-[var(--text-primary)]">Class leaderboard</h3>
        {data.leaderboard.leaderboard.length === 0 ? (
          <p className="text-sm text-[var(--text-muted)]">No finalized results to rank yet.</p>
        ) : (
          <ol className="space-y-2">
            {data.leaderboard.leaderboard.map((row) => (
              <li
                key={row.studentId}
                className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] px-4 py-2 text-sm"
              >
                <span>
                  <span className="font-bold mr-3">#{row.rank}</span>
                  {row.studentName}
                  <span className="text-[var(--text-muted)] ml-2">{row.rollNo}</span>
                </span>
                <span className="font-semibold">{pct(row.averagePercentage)}</span>
              </li>
            ))}
          </ol>
        )}
      </div>
    </div>
  );
}
