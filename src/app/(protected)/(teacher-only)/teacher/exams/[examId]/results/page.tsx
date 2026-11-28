"use client";

import React, { useEffect, useState, useMemo, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Award,
  Search,
  Users,
  TrendingUp,
  Download,
  FileSpreadsheet,
  FileText,
  CheckCircle2,
  ChevronRight,
} from "lucide-react";

import { PageHeader } from "@/components/ui/page-header";
import { Button } from "@/components/ui/button";
import { GlassCard } from "@/components/ui/glass-card";
import { Badge } from "@/components/ui/badge";
import { Spinner } from "@/components/ui/loading";
import { BulkGradingCard } from "@/components/teacher/grading/BulkGradingCard";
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

  const handleExportCSV = () => {
    if (results.length === 0) return;
    const header = "Rank,Student Name,Roll Number,Marks Obtained,Max Marks,Percentage,Status\n";
    const rows = results.map(
      (r) =>
        `${r.rank},"${r.studentName}","${r.rollNo}",${r.marksObtained},${r.maxMarks},${r.percentage}%,${r.status}`,
    );
    const blob = new Blob([header + rows.join("\n")], { type: "text/csv" });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${exam?.name || "exam"}_results.csv`;
    a.click();
  };

  const handleExportExcel = async () => {
    try {
      const res = await api.get(`/api/v1/exams/${examId}/export/excel`, {
        responseType: "blob",
      });
      const blob = new Blob([res.data], {
        type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${exam?.name || "exam"}_results.xlsx`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch {
      alert("Failed to export Excel results.");
    }
  };

  const handleExportPDF = async () => {
    try {
      const res = await api.get(`/api/v1/exams/${examId}/export/pdf`, {
        responseType: "blob",
      });
      const blob = new Blob([res.data], { type: "application/pdf" });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${exam?.name || "exam"}_results.pdf`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch {
      alert("Failed to export PDF results.");
    }
  };

  if (loading) {
    return (
      <div className="page-shell flex items-center justify-center min-h-[60vh]">
        <div className="flex flex-col items-center gap-4">
          <Spinner className="h-10 w-10 text-indigo-600 border-4" />
          <p className="text-[var(--text-muted)] animate-pulse">Loading exam results...</p>
        </div>
      </div>
    );
  }

  if (error || !exam) {
    return (
      <div className="page-shell">
        <GlassCard className="max-w-xl mx-auto p-8 text-center space-y-4">
          <p className="text-red-500 font-bold">{error || "Exam not found"}</p>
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
          overline="Exam Analytics & Results"
          title={`${exam.name} — Student Leaderboard`}
          subtitle={`Scoreboard, student rankings, and performance metrics for ${exam.subject || "General"}.`}
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <Link href={`/teacher/exams/${examId}`}>
                <Button variant="ghost" size="sm">
                  <ArrowLeft className="mr-2 h-4 w-4" /> Exam Details
                </Button>
              </Link>
              <Button
                variant="outline"
                size="sm"
                onClick={handleExportExcel}
                disabled={results.length === 0}
                className="flex items-center gap-1.5 border-emerald-500/40 text-emerald-600 dark:text-emerald-400 hover:bg-emerald-50 dark:hover:bg-emerald-950/30"
              >
                <FileSpreadsheet size={15} />
                Export Excel
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={handleExportPDF}
                disabled={results.length === 0}
                className="flex items-center gap-1.5 border-blue-500/40 text-blue-600 dark:text-blue-400 hover:bg-blue-50 dark:hover:bg-blue-950/30"
              >
                <FileText size={15} />
                Export PDF
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={handleExportCSV}
                disabled={results.length === 0}
                className="flex items-center gap-1.5"
              >
                <Download size={15} />
                CSV
              </Button>
            </div>
          }
        />

        {/* Stats Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <GlassCard padding="md" className="space-y-1">
            <div className="flex items-center justify-between text-slate-400">
              <span className="text-xs font-semibold uppercase">Total Attempts</span>
              <Users size={18} className="text-indigo-500" />
            </div>
            <p className="text-2xl font-bold text-slate-900 dark:text-slate-100">{stats.total}</p>
          </GlassCard>

          <GlassCard padding="md" className="space-y-1">
            <div className="flex items-center justify-between text-slate-400">
              <span className="text-xs font-semibold uppercase">Average Score</span>
              <TrendingUp size={18} className="text-emerald-500" />
            </div>
            <p className="text-2xl font-bold text-slate-900 dark:text-slate-100">
              {stats.avg} <span className="text-xs font-normal text-slate-400">/ {exam.maxMarks}</span>
            </p>
          </GlassCard>

          <GlassCard padding="md" className="space-y-1">
            <div className="flex items-center justify-between text-slate-400">
              <span className="text-xs font-semibold uppercase">Highest Mark</span>
              <Award size={18} className="text-amber-500" />
            </div>
            <p className="text-2xl font-bold text-amber-600 dark:text-amber-400">
              {stats.highest} <span className="text-xs font-normal text-slate-400">/ {exam.maxMarks}</span>
            </p>
          </GlassCard>

          <GlassCard padding="md" className="space-y-1">
            <div className="flex items-center justify-between text-slate-400">
              <span className="text-xs font-semibold uppercase">Pass Rate</span>
              <CheckCircle2 size={18} className="text-blue-500" />
            </div>
            <p className="text-2xl font-bold text-blue-600 dark:text-blue-400">{stats.passRate}%</p>
          </GlassCard>
        </div>

        {/* Subjective Grading Summary & Bulk Evaluation */}
        {proctoringSignals > 0 && (
          <p role="note" className="rounded-xl border border-[var(--border-default)] p-4 text-sm">
            {proctoringSignals} reported proctoring {proctoringSignals === 1 ? "signal" : "signals"}. Review browser focus and fullscreen reports in context.
          </p>
        )}

        <BulkGradingCard examId={examId} onGradingEvaluated={fetchExamAndResults} />

        {/* Search & Filter Bar */}
        <div className="flex flex-col md:flex-row items-stretch md:items-center justify-between gap-4">
          <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 flex-1">
            <div className="relative max-w-sm w-full">
              <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                placeholder="Search student or roll number..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="w-full pl-10 pr-4 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            {/* Performance Bracket Pills */}
            <div className="flex items-center gap-1.5 overflow-x-auto pb-1 sm:pb-0">
              <button
                type="button"
                onClick={() => setStatusFilter("ALL")}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                  statusFilter === "ALL"
                    ? "bg-indigo-600 text-white"
                    : "bg-slate-800/60 text-slate-400 hover:text-slate-200"
                }`}
              >
                All ({results.length})
              </button>
              <button
                type="button"
                onClick={() => setStatusFilter("DISTINCTION")}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                  statusFilter === "DISTINCTION"
                    ? "bg-emerald-600 text-white"
                    : "bg-slate-800/60 text-slate-400 hover:text-slate-200"
                }`}
              >
                ≥ 80%
              </button>
              <button
                type="button"
                onClick={() => setStatusFilter("PASSED")}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                  statusFilter === "PASSED"
                    ? "bg-blue-600 text-white"
                    : "bg-slate-800/60 text-slate-400 hover:text-slate-200"
                }`}
              >
                Passed (≥40%)
              </button>
              <button
                type="button"
                onClick={() => setStatusFilter("FAILED")}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                  statusFilter === "FAILED"
                    ? "bg-red-600 text-white"
                    : "bg-slate-800/60 text-slate-400 hover:text-slate-200"
                }`}
              >
                Failed (&lt;40%)
              </button>
            </div>
          </div>

          <div className="flex items-center gap-3 justify-between sm:justify-end">
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs font-medium focus:outline-none focus:ring-2 focus:ring-indigo-500 text-slate-300"
            >
              <option value="RANK_ASC">Sort: Rank (High to Low)</option>
              <option value="SCORE_DESC">Sort: Marks (Highest First)</option>
              <option value="SCORE_ASC">Sort: Marks (Lowest First)</option>
              <option value="NAME_ASC">Sort: Student Name (A-Z)</option>
              <option value="ROLL_ASC">Sort: Roll Number (A-Z)</option>
            </select>

            <span className="text-xs font-medium text-slate-400 shrink-0">
              Showing {filteredResults.length} of {results.length} students
            </span>
          </div>
        </div>

        {/* Results Leaderboard Table */}
        {filteredResults.length === 0 ? (
          <GlassCard padding="lg" className="text-center py-16 space-y-3">
            <Users size={40} className="mx-auto text-slate-300 dark:text-slate-600" />
            <h3 className="text-lg font-semibold text-slate-700 dark:text-slate-300">
              {results.length === 0 ? "No Submissions Yet" : "No Matching Students Found"}
            </h3>
            <p className="text-sm text-slate-500 max-w-md mx-auto">
              {results.length === 0
                ? "Students enrolled in your school will appear on this leaderboard once they submit their exam."
                : "Try adjusting your search query."}
            </p>
          </GlassCard>
        ) : (
          <div className="overflow-hidden rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-sm">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/50 text-xs font-semibold uppercase text-slate-500">
                    <th className="py-3.5 px-4 text-center w-16">Rank</th>
                    <th className="py-3.5 px-4">Student Name</th>
                    <th className="py-3.5 px-4">Roll Number</th>
                    <th className="py-3.5 px-4 text-center">Score</th>
                    <th className="py-3.5 px-4 text-center">Percentage</th>
                    <th className="py-3.5 px-4 text-center">Status</th>
                    <th className="py-3.5 px-4 text-right">Submission</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-sm">
                  {filteredResults.map((row) => (
                    <tr key={row.studentId || row.rank} className="hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors">
                      <td className="py-3.5 px-4 text-center">
                        <span
                          className={`inline-flex items-center justify-center w-7 h-7 rounded-full text-xs font-bold ${
                            row.rank === 1
                              ? "bg-amber-100 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300 shadow-sm"
                              : row.rank === 2
                              ? "bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-200"
                              : row.rank === 3
                              ? "bg-amber-50 text-amber-800 dark:bg-amber-950/30 dark:text-amber-400"
                              : "text-slate-500"
                          }`}
                        >
                          {row.rank}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 font-semibold text-slate-900 dark:text-slate-100">
                        {row.studentName}
                      </td>
                      <td className="py-3.5 px-4 font-mono text-slate-600 dark:text-slate-300">
                        {row.rollNo || "—"}
                      </td>
                      <td className="py-3.5 px-4 text-center font-bold text-slate-900 dark:text-slate-100">
                        {row.marksObtained} <span className="text-slate-400 font-normal">/ {row.maxMarks}</span>
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        <span
                          className={`font-semibold ${
                            row.percentage >= 80
                              ? "text-emerald-600 dark:text-emerald-400"
                              : row.percentage >= 50
                              ? "text-amber-600 dark:text-amber-400"
                              : "text-red-600 dark:text-red-400"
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
                          {row.status}
                        </Badge>
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        {row.attemptId && ["SUBMITTED", "GRADED", "EXPIRED"].includes(row.status) ? (
                          <Link href={`/teacher/exams/${examId}/results/${row.attemptId}`}>
                            <Button variant="ghost" size="sm" className="text-indigo-600 hover:text-indigo-800">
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
      </div>
    </div>
  );
}
