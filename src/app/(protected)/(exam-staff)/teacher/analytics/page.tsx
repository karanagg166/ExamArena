"use client";

import { useMemo, useState } from "react";
import { BarChart3, CheckCircle2, ClipboardList, Clock, GraduationCap } from "lucide-react";
import { PageHeader } from "@/components/ui/page-header";
import { StatCard } from "@/components/ui/stat-card";
import { Spinner } from "@/components/ui/loading";
import { Select } from "@/components/ui/select";
import { Label } from "@/components/ui/label";
import { EmptyState } from "@/components/ui/empty-state";
import { LoadError } from "@/components/ui/load-error";
import { ClassAnalyticsPanel } from "@/components/analytics/ClassAnalyticsPanel";
import { useAsyncData } from "@/hooks/useAsyncData";
import { api } from "@/lib/axios";
import { fetchTeacherOverview } from "@/lib/api/analytics";
import { useAuthStore } from "@/stores/useAuthStore";
import type { SchoolClass } from "@/types";

type TeacherMe = { id: string; teaches?: { classId: string }[] };

/** Classes the caller may analyse: principals see the school, teachers their own classes. */
async function loadAnalyticsScope(role: string | undefined) {
  const overview = await fetchTeacherOverview();
  let classes: SchoolClass[] = [];
  try {
    const school = (await api.get<{ id: string }>("/api/v1/schools/me")).data;
    if (school?.id) classes = (await api.get<SchoolClass[]>(`/api/v1/classes/school/${school.id}`)).data ?? [];
    if (role === "TEACHER") {
      const me = (await api.get<TeacherMe>("/api/v1/teachers/me")).data;
      const taught = new Set((me.teaches ?? []).map((t) => t.classId));
      classes = classes.filter((c) => taught.has(c.id) || c.teacherId === me.id);
    }
  } catch {
    classes = []; // unaffiliated: overview still renders
  }
  return { overview, classes };
}

export default function TeacherAnalyticsPage() {
  const role = useAuthStore((s) => s.user?.role);
  const { data, loading, error, reload } = useAsyncData(() => loadAnalyticsScope(role), [role]);
  const [classId, setClassId] = useState("");
  const classes = useMemo(() => data?.classes ?? [], [data]);
  // Default to the first class until the user picks one.
  const selectedClassId = classes.some((c) => c.id === classId) ? classId : (classes[0]?.id ?? "");

  return (
    <div className="page-shell">
      <div className="max-w-6xl mx-auto space-y-8">
        <PageHeader
          overline="Analytics"
          title="Class Performance"
          subtitle="Aggregate results across your exams and the classes you teach."
        />
        {loading ? (
          <div className="flex min-h-[40vh] items-center justify-center" role="status" aria-label="Loading analytics">
            <Spinner className="h-8 w-8 border-4" />
          </div>
        ) : error || !data ? (
          <LoadError title="Could not load analytics" message={error} onRetry={() => void reload()} />
        ) : (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <StatCard label="Exams" value={data.overview.totalExams} icon={ClipboardList} />
              <StatCard label="Attempts" value={data.overview.totalAttempts} icon={GraduationCap} />
              <StatCard label="Average" value={`${data.overview.averagePercentage.toFixed(1)}%`} icon={BarChart3} />
              <StatCard
                label="Pending grading"
                value={data.overview.pendingGradingAttempts}
                icon={data.overview.pendingGradingAttempts > 0 ? Clock : CheckCircle2}
              />
            </div>

            {classes.length === 0 ? (
              <EmptyState
                icon={GraduationCap}
                title="No classes to analyse"
                description="Class analytics appear once you are assigned to a class."
              />
            ) : (
              <div className="space-y-4">
                <div className="max-w-xs space-y-1.5">
                  <Label htmlFor="analytics-class">Class</Label>
                  <Select id="analytics-class" value={selectedClassId} onChange={(e) => setClassId(e.target.value)}>
                    {classes.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name || `${c.year} - ${c.section}`}
                      </option>
                    ))}
                  </Select>
                </div>
                {selectedClassId && <ClassAnalyticsPanel classId={selectedClassId} />}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
