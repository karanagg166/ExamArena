"use client";

import React, { useEffect, useMemo, Suspense } from "react";
import Link from "next/link";
import { useSearchParams, useRouter } from "next/navigation";
import { Plus, BookOpen, Award, ClipboardList, CheckCircle2 } from "lucide-react";
import { PageHeader } from "@/components/ui/page-header";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/loading";
import { SegmentedTabs } from "@/components/ui/segmented-tabs";
import { EmptyState } from "@/components/ui/empty-state";
import { ExamCard } from "@/components/exam/ExamCard";
import { useExamStore } from "@/stores/useExamStore";

function TeacherExamsContent() {
  const { exams, loading, error, fetchExams } = useExamStore();
  const searchParams = useSearchParams();
  const router = useRouter();

  const tabParam = searchParams.get("tab");
  const activeTab: "all" | "published" | "results" =
    tabParam === "results" ? "results" : tabParam === "published" ? "published" : "all";

  useEffect(() => {
    fetchExams();
  }, [fetchExams]);

  const handleTabChange = (tab: "all" | "published" | "results") => {
    if (tab === "all") {
      router.push("/teacher/exams");
    } else {
      router.push(`/teacher/exams?tab=${tab}`);
    }
  };

  const publishedCount = useMemo(
    () => exams.filter((e) => e.isPublished).length,
    [exams]
  );
  const resultsCount = useMemo(
    () => exams.filter((e) => e.isPublished || e.isResultsReleased).length,
    [exams]
  );

  const displayedExams = useMemo(() => {
    if (activeTab === "published") {
      return exams.filter((e) => e.isPublished);
    }
    if (activeTab === "results") {
      return exams.filter((e) => e.isPublished || e.isResultsReleased);
    }
    return exams;
  }, [exams, activeTab]);

  return (
    <div className="page-shell">
      <div className="max-w-6xl mx-auto space-y-8 animate-fade-in-up">
        {/* Header */}
        <PageHeader
          title={activeTab === "results" ? "Results" : "Exams"}
          subtitle={
            activeTab === "results"
              ? "Pick an exam to see scores, mark written answers and release results."
              : "Every exam you have drafted or published."
          }
          actions={
            <Button variant="primary" asChild>
              <Link href="/teacher/exams/create">
                <Plus aria-hidden="true" /> New exam
              </Link>
            </Button>
          }
        />

        <SegmentedTabs
          label="Exam views"
          value={activeTab as "all" | "published" | "results"}
          onChange={(v) => handleTabChange(v)}
          items={[
            { value: "all", label: "All exams", count: exams.length, icon: ClipboardList },
            { value: "published", label: "Published", count: publishedCount, icon: CheckCircle2 },
            { value: "results", label: "Results", count: resultsCount, icon: Award },
          ]}
        />

        {/* State Handling */}
        {loading && (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-[220px] skeleton rounded-lg" />
            ))}
          </div>
        )}

        {error && !loading && (
          <div className="p-4 rounded-xl bg-[var(--error-muted)] text-[var(--error)] border border-[var(--error)]/20">
            {error}
          </div>
        )}

        {!loading && !error && displayedExams.length === 0 && (
          <EmptyState
            icon={activeTab === "results" ? Award : BookOpen}
            title={activeTab === "results" ? "No results yet" : "No exams yet"}
            description={
              activeTab === "results"
                ? "Results appear here once a published exam has student submissions."
                : "Create a paper, add questions, then publish it to your classes."
            }
                        action={
              <Button variant="primary" asChild>
                <Link href="/teacher/exams/create">
                  <Plus aria-hidden="true" /> Create your first exam
                </Link>
              </Button>
            }
          />
        )}

        {/* Results Grid */}
        {!loading && !error && displayedExams.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {displayedExams.map((exam) => (
              <ExamCard key={exam.id} exam={exam} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default function ExamsListPage() {
  return (
    <Suspense
      fallback={
        <div className="page-shell flex items-center justify-center min-h-[60vh]">
          <Spinner className="h-6 w-6" label="Loading exams" />
        </div>
      }
    >
      <TeacherExamsContent />
    </Suspense>
  );
}
