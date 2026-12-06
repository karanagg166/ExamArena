"use client";

import React, { useEffect, useState, useMemo, useCallback } from "react";
import { humanizeStatus } from "@/lib/format";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Award,
  Search,
  Users,
  TrendingUp,
  CheckCircle2,
  ChevronRight,
} from "lucide-react";

import { StatCard } from "@/components/ui/stat-card";
import { controlClass } from "@/components/ui/input";
import { humanizeEnum } from "@/lib/format";
import { PageHeader } from "@/components/ui/page-header";
import { Button } from "@/components/ui/button";
import { GlassCard } from "@/components/ui/glass-card";
import { Badge } from "@/components/ui/badge";
import { Spinner } from "@/components/ui/loading";
import { BulkGradingCard } from "@/components/teacher/grading/BulkGradingCard";
import { ResultsExportButtons } from "@/components/exam/ResultsExportButtons";
import { QuestionBreakdown } from "@/components/exam/QuestionBreakdown";
import { api } from "@/lib/axios";
import type { Exam } from "@/types";

interface StudentScoreboardResult {
  rank: number;
  attemptId: string;
  studentId: string;
  studentName: string;
  rollNo: string;
  marksObtained: number;
  maxMarks: number;
  percentage: number;
  status: string;
  warningCount?: number;
  /** Subjective answers still need a teacher grade. */
  hasPendingGrading?: boolean;
  startedAt: string;
  submittedAt?: string | null;
}

export default function ExamResultsLeaderboardPage() {
  const { examId } = useParams<{ examId: string }>();
  const router = useRouter();

  const [exam, setExam] = useState<Exam | null>(null);
  const [results, setResults] = useState<StudentScoreboardResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"ALL" | "PASSED" | "FAILED" | "DISTINCTION">("ALL");
  const [sortBy, setSortBy] = useState<"RANK_ASC" | "SCORE_DESC" | "SCORE_ASC" | "NAME_ASC" | "ROLL_ASC">("RANK_ASC");

  const fetchExamAndResults = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [examRes, resultsRes] = await Promise.all([
        api.get<Exam>(`/api/v1/exams/${examId}`),
        api.get<StudentScoreboardResult[]>(`/api/v1/exams/${examId}/results`),
      ]);
      setExam(examRes.data);
      setResults(resultsRes.data);
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response
          ?.data?.detail;
      setError(detail ?? "Failed to load exam results.");
    } finally {
      setLoading(false);
    }
  }, [examId]);

  useEffect(() => {
    if (examId) fetchExamAndResults();
  }, [examId, fetchExamAndResults]);


  const proctoringSignals = results.reduce((count, result) => count + (result.warningCount ?? 0), 0);
  const filteredResults = useMemo(() => {
    let list = [...results];

    // Search query filter
    if (search.trim()) {
      const q = search.toLowerCase();
      list = list.filter(
        (r) =>
          r.studentName.toLowerCase().includes(q) ||
          r.rollNo.toLowerCase().includes(q),
      );
    }

    // Performance Bracket Filter
    if (statusFilter === "PASSED") {
      list = list.filter((r) => r.percentage >= 40);
    } else if (statusFilter === "FAILED") {
      list = list.filter((r) => r.percentage < 40);
    } else if (statusFilter === "DISTINCTION") {
      list = list.filter((r) => r.percentage >= 80);
    }

    // Sorting
    list.sort((a, b) => {
      if (sortBy === "RANK_ASC") return a.rank - b.rank;
      if (sortBy === "SCORE_DESC") return b.marksObtained - a.marksObtained;
      if (sortBy === "SCORE_ASC") return a.marksObtained - b.marksObtained;
      if (sortBy === "NAME_ASC") return a.studentName.localeCompare(b.studentName);
      if (sortBy === "ROLL_ASC") return (a.rollNo || "").localeCompare(b.rollNo || "");
      return 0;
    });

    return list;
  }, [results, search, statusFilter, sortBy]);

  const stats = useMemo(() => {
    if (results.length === 0) {
      return { total: 0, avg: 0, highest: 0, passRate: 0 };
    }
    const total = results.length;
    const totalMarksSum = results.reduce((acc, curr) => acc + curr.marksObtained, 0);
    const avg = Math.round(totalMarksSum / total);
    const highest = Math.max(...results.map((r) => r.marksObtained));
    const passed = results.filter((r) => r.percentage >= 40).length;
    const passRate = Math.round((passed / total) * 100);
    return { total, avg, highest, passRate };
  }, [results]);

  if (loading) {
    return (
      <div className="page-shell flex items-center justify-center min-h-[60vh]">
        <div className="flex flex-col items-center gap-4">
          <Spinner className="h-10 w-10 text-primary border-4" />
          <p className="text-[var(--text-muted)] animate-pulse">Loading exam results...</p>
        </div>
      </div>
    );
  }

  if (error || !exam) {
    return (
      <div className="page-shell">
        <GlassCard className="max-w-xl mx-auto p-8 text-center space-y-4">
          <p className="text-destructive font-bold">{error || "Exam not found"}</p>
          <Button onClick={() => router.push("/teacher/exams")} variant="secondary">
            <ArrowLeft className="mr-2 h-4 w-4" /> Back to My Exams
          </Button>
        </GlassCard>
      </div>
    );
  }

  return (
    <div className="page-shell">
      <div className="max-w-6xl mx-auto space-y-8 animate-fade-in-up">
        <PageHeader
          title={exam.name}
          subtitle={`Results${exam.subject ? ` · ${humanizeEnum(exam.subject)}` : ""}. Ranks, marks and what still needs marking.`}
          actions={
            <>
              <Button variant="ghost" size="sm" asChild>
                <Link href={`/teacher/exams/${examId}`}>
                  <ArrowLeft aria-hidden="true" /> Exam details
                </Link>
              </Button>
              <ResultsExportButtons examId={examId} examName={exam.name} rows={results} />
            </>
          }
        />

        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <StatCard label="Attempts" value={stats.total} icon={Users} />
          <StatCard label="Average" value={`${stats.avg} / ${exam.maxMarks}`} icon={TrendingUp} />
          <StatCard label="Highest" value={`${stats.highest} / ${exam.maxMarks}`} icon={Award} />
          <StatCard label="Pass rate" value={`${stats.passRate}%`} icon={CheckCircle2} />
        </div>

        {/* Subjective Grading Summary & Bulk Evaluation */}
        {proctoringSignals > 0 && (
          <p role="note" className="rounded-md bg-warning-soft px-4 py-3 text-sm text-foreground">
            {proctoringSignals} proctoring {proctoringSignals === 1 ? "warning was" : "warnings were"} recorded during this exam. Open a student’s answers to see when and why.
          </p>
        )}

        <BulkGradingCard examId={examId} onGradingEvaluated={fetchExamAndResults} />

        {/* Search & Filter Bar */}
        <div className="flex flex-col md:flex-row items-stretch md:items-center justify-between gap-4">
          <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 flex-1">
            <div className="relative max-w-sm w-full">
              <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-muted-foreground" />
              <input
                type="search"
                aria-label="Search students"
                placeholder="Search by name or roll number"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className={`${controlClass} h-10 pl-10`}
              />
            </div>

            <div role="group" aria-label="Filter by result" className="flex items-center gap-1 overflow-x-auto rounded-md bg-muted p-1">
              {([
                ["ALL", `All (${results.length})`],
                ["DISTINCTION", "80% and above"],
                ["PASSED", "Passed"],
                ["FAILED", "Below 40%"],
              ] as const).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  aria-pressed={statusFilter === value}
                  onClick={() => setStatusFilter(value)}
                  className={`shrink-0 rounded-sm px-3 py-1.5 text-xs font-semibold transition-colors ${
                    statusFilter === value ? "bg-card text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-3 justify-between sm:justify-end">
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
              aria-label="Sort students"
              className={`${controlClass} h-10 w-auto text-sm`}
            >
              <option value="RANK_ASC">Rank</option>
              <option value="SCORE_DESC">Highest marks first</option>
              <option value="SCORE_ASC">Lowest marks first</option>
              <option value="NAME_ASC">Name, A to Z</option>
              <option value="ROLL_ASC">Roll number</option>
            </select>

            <span className="text-xs font-medium text-muted-foreground shrink-0">
              Showing {filteredResults.length} of {results.length} students
            </span>
          </div>
        </div>

        {/* Results Leaderboard Table */}
        {filteredResults.length === 0 ? (
          <GlassCard padding="lg" className="text-center py-16 space-y-3">
            <Users size={40} className="mx-auto text-muted-foreground" />
            <h3 className="text-lg font-semibold text-foreground">
              {results.length === 0 ? "No Submissions Yet" : "No Matching Students Found"}
            </h3>
            <p className="text-sm text-muted-foreground max-w-md mx-auto">
              {results.length === 0
                ? "Students enrolled in your school will appear on this leaderboard once they submit their exam."
                : "Try adjusting your search query."}
            </p>
          </GlassCard>
        ) : (
          <div className="overflow-hidden rounded-2xl border border-border bg-card shadow-sm">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-border bg-muted text-xs font-semibold text-muted-foreground">
                    <th className="py-3.5 px-4 text-center w-16">Rank</th>
                    <th className="py-3.5 px-4">Student Name</th>
                    <th className="py-3.5 px-4">Roll Number</th>
                    <th className="py-3.5 px-4 text-center">Score</th>
                    <th className="py-3.5 px-4 text-center">Percentage</th>
                    <th className="py-3.5 px-4 text-center">Status</th>
                    <th className="py-3.5 px-4 text-right">Submission</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border text-sm">
                  {filteredResults.map((row) => (
                    <tr key={row.studentId || row.rank} className="hover:bg-muted transition-colors">
                      <td className="py-3.5 px-4 text-center">
                        <span
                          className={`inline-flex items-center justify-center w-7 h-7 rounded-full text-xs font-bold ${
                            row.rank === 1
                              ? "bg-warning-soft text-warning shadow-sm"
                              : row.rank === 2
                              ? "bg-[var(--surface-3)] text-foreground"
                              : row.rank === 3
                              ? "bg-warning-soft text-warning"
                              : "text-muted-foreground"
                          }`}
                        >
                          {row.rank}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 font-semibold text-foreground">
                        {row.studentName}
                      </td>
                      <td className="py-3.5 px-4 font-mono text-muted-foreground">
                        {row.rollNo || "—"}
                      </td>
                      <td className="py-3.5 px-4 text-center font-bold text-foreground">
                        {row.marksObtained} <span className="text-muted-foreground font-normal">/ {row.maxMarks}</span>
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        <span
                          className={`font-semibold ${
                            row.percentage >= 80
                              ? "text-success"
                              : row.percentage >= 50
                              ? "text-warning"
                              : "text-destructive"
                          }`}
                        >
                          {row.percentage}%
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        <Badge
                          variant={
                            row.status === "GRADED"
                              ? "success"
                              : row.status === "SUBMITTED"
                              ? "info"
                              : "warning"
                          }
                        >
                          {humanizeStatus(row.status)}
                        </Badge>
                        {row.hasPendingGrading && (
                          <Badge variant="warning" className="ml-1">Grading pending</Badge>
                        )}
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        {row.attemptId && ["SUBMITTED", "GRADED", "EXPIRED"].includes(row.status) ? (
                          <Link href={`/teacher/exams/${examId}/results/${row.attemptId}`}>
                            <Button variant="ghost" size="sm" className="text-primary hover:text-primary">
                              Review answers <ChevronRight size={14} className="ml-1" />
                            </Button>
                          </Link>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {examId && <QuestionBreakdown examId={examId} />}
      </div>
    </div>
  );
}
