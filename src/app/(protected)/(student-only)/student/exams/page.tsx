"use client";

import React, { useCallback, useEffect, useMemo, useState, Suspense } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { api } from "@/lib/axios";
import { ExamPublicCard } from "@/components/exam/ExamPublicCard";
import { ExamSearchFilters } from "@/components/exam/ExamSearchFilters";
import { PageHeader } from "@/components/ui/page-header";
import { Spinner } from "@/components/ui/loading";
import { SegmentedTabs } from "@/components/ui/segmented-tabs";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { Search, GraduationCap, Award, ClipboardList, Clock } from "lucide-react";
import type { Exam } from "@/types";
import { LoadError } from "@/components/ui/load-error";
import { getErrorMessage } from "@/lib/error";
import { isAttemptFinished } from "@/lib/attempt-status";

interface StudentExam extends Exam {
  studentStatus: string;
  attemptId: string | null;
}

function StudentExamsContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const tabParam = searchParams.get("tab");
  const activeTab: "all" | "pending" | "results" =
    tabParam === "results" ? "results" : tabParam === "pending" ? "pending" : "all";

  const [exams, setExams] = useState<StudentExam[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [filters, setFilters] = useState({
    name: "",
    code: "",
    type: "",
    teacherName: "",
    schoolName: "",
    subject: "",
  });

  const fetchExams = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const params = new URLSearchParams();

      Object.entries(filters).forEach(([key, value]) => {
        if (!value) return;
        const apiKey =
          key === "teacherName"
            ? "teacher_name"
            : key === "schoolName"
              ? "school_name"
              : key;
        params.append(apiKey, value);
      });

      const response = await api.get(
        `/api/v1/exams/student?${params.toString()}`
      );
      setExams(response.data);
    } catch (error) {
      console.error("Failed to fetch student exams:", error);
      setLoadError(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    const timer = setTimeout(fetchExams, 400);
    return () => clearTimeout(timer);
  }, [fetchExams]);

  const handleTabChange = (tab: "all" | "pending" | "results") => {
    if (tab === "all") {
      router.push("/student/exams");
    } else {
      router.push(`/student/exams?tab=${tab}`);
    }
  };

  // "To take" includes attempts to resume; "results" only finished ones
  // (submitted, graded, or closed by the deadline).
  const pendingExams = useMemo(() => exams.filter((e) => !isAttemptFinished(e.studentStatus)), [exams]);
  const finishedExams = useMemo(() => exams.filter((e) => isAttemptFinished(e.studentStatus)), [exams]);
  const pendingCount = pendingExams.length;
  const resultsCount = finishedExams.length;

  const displayedExams =
    activeTab === "pending" ? pendingExams : activeTab === "results" ? finishedExams : exams;

  const hasActiveFilters = Object.values(filters).some(Boolean);

  return (
    <div className="container mx-auto py-8 px-4">
      <PageHeader
        title={activeTab === "results" ? "Results" : "My exams"}
        description={
          activeTab === "results"
            ? "Marks, answer keys and feedback for exams your teachers have released."
            : "Exams your teachers have set for you, and ones you have already sat."
        }
        className="mb-8"
      />

      <SegmentedTabs
        label="Exam views"
        className="mb-8"
        value={activeTab as "all" | "pending" | "results"}
        onChange={(v) => handleTabChange(v)}
        items={[
          { value: "all", label: "All exams", count: exams.length, icon: ClipboardList },
          { value: "pending", label: "To take", count: pendingCount, icon: Clock },
          { value: "results", label: "Results", count: resultsCount, icon: Award },
        ]}
      />

      {hasActiveFilters && (
        <div className="flex items-center gap-2 mb-6 text-sm text-muted-foreground">
          <Search className="w-4 h-4" />
          <span>Filtered results</span>
        </div>
      )}

      <div className="flex flex-col lg:grid lg:grid-cols-4 gap-8">
        <aside className="lg:col-span-1">
          <ExamSearchFilters
            filters={filters}
            setFilters={setFilters}
            onClear={() =>
              setFilters({
                name: "",
                code: "",
                type: "",
                teacherName: "",
                schoolName: "",
                subject: "",
              })
            }
          />
        </aside>

        <main className="lg:col-span-3">
          {loading ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {[1, 2, 3, 4].map((i) => (
                <Skeleton key={i} className="h-[220px] w-full rounded-lg" />
              ))}
            </div>
          ) : loadError ? (
            <LoadError title="We couldn’t load your exams" message={loadError} onRetry={() => void fetchExams()} />
          ) : displayedExams.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {displayedExams.map((exam) => (
                <div key={exam.id} className="relative">
                  <ExamPublicCard exam={exam} isStudent={true} />
                  {exam.studentStatus !== "NOT_ATTEMPTED" && (
                    <div className="absolute top-4 right-4 z-10">
                      <span className={`px-2 py-1 text-[10px] font-bold uppercase tracking-wider rounded-full border ${
                        exam.studentStatus === "IN_PROGRESS" 
                          ? "bg-amber-500/10 text-warning border-amber-500/20" 
                          : "bg-emerald-500/10 text-success border-emerald-500/20"
                      }`}>
                        {exam.studentStatus.replace("_", " ")}
                      </span>
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <EmptyState
              icon={activeTab === "results" ? <Award className="h-6 w-6" /> : <GraduationCap className="h-6 w-6" />}
              title={activeTab === "results" ? "No results yet" : hasActiveFilters ? "No exams match" : "No exams yet"}
              description={
                hasActiveFilters
                  ? "Try fewer filters, or check the exam code with your teacher."
                  : activeTab === "results"
                  ? "Results appear here once you have sat an exam and your teacher releases the marks."
                  : "When a teacher publishes an exam for your school, it appears here."
              }
            />
          )}
        </main>
      </div>
    </div>
  );
}

export default function StudentExamsDashboardPage() {
  return (
    <Suspense fallback={
      <div className="page-shell flex min-h-[60vh] items-center justify-center">
        <Spinner className="h-6 w-6" label="Loading your exams" />
      </div>
    }>
      <StudentExamsContent />
    </Suspense>
  );
}
