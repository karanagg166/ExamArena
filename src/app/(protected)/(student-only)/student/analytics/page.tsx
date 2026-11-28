"use client";

import { PageHeader } from "@/components/ui/page-header";
import { Spinner } from "@/components/ui/loading";
import { LoadError } from "@/components/ui/load-error";
import { StudentPerformancePanel } from "@/components/analytics/StudentPerformancePanel";
import { useAsyncData } from "@/hooks/useAsyncData";
import { fetchMyStudentResults } from "@/lib/api/analytics";

export default function StudentAnalyticsPage() {
  const { data, loading, error, reload } = useAsyncData(fetchMyStudentResults, []);

  return (
    <div className="page-shell">
      <div className="max-w-6xl mx-auto space-y-8">
        <PageHeader
          overline="Performance"
          title="My Analytics"
          subtitle="Scores, averages and history across the exams you have completed."
        />
        {loading ? (
          <div className="flex min-h-[40vh] items-center justify-center" role="status" aria-label="Loading analytics">
            <Spinner className="h-8 w-8 border-4" />
          </div>
        ) : error || !data ? (
          <LoadError title="Could not load your analytics" message={error} onRetry={() => void reload()} />
        ) : (
          <StudentPerformancePanel data={data} />
        )}
      </div>
    </div>
  );
}
