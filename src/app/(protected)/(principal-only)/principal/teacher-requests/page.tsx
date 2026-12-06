"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowLeft, BookOpen, Building2, GraduationCap, Plus, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/ui/page-header";
import { Button } from "@/components/ui/button";
import { GlassCard } from "@/components/ui/glass-card";
import { EmptyState } from "@/components/ui/empty-state";
import { Spinner } from "@/components/ui/loading";
import { ApprovalCategoryPicker } from "@/components/approvals/ApprovalCategoryPicker";
import { StatusFilterBar } from "@/components/approvals/StatusFilterBar";
import { RequestCard } from "@/components/approvals/RequestCard";
import { RollNumberDialog, type RollNoChoice } from "@/components/approvals/RollNumberDialog";
import { useJoinRequestStore, useTeacherRequestStore } from "@/stores";
import { api } from "@/lib/axios";
import {
  categoryFromTab,
  countPending,
  filterRequests,
  type ApprovalCategory,
  type ApprovalStatusFilter,
} from "@/lib/approvals";
import type { ClassJoinRequest } from "@/types";

const POLL_MS = 12_000;

function PrincipalTeacherRequestsContent() {
  const router = useRouter();
  const tabParam = useSearchParams().get("tab");

  const [schoolId, setSchoolId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [processingId, setProcessingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [category, setCategory] = useState<ApprovalCategory>(() => categoryFromTab(tabParam) ?? "TEACHER_SCHOOL");
  const [statusTab, setStatusTab] = useState<ApprovalStatusFilter>("PENDING");
  const [search, setSearch] = useState("");
  const [approvingStudentReq, setApprovingStudentReq] = useState<ClassJoinRequest | null>(null);
  const [studentActionError, setStudentActionError] = useState<string | null>(null);

  useEffect(() => {
    const fromTab = categoryFromTab(tabParam);
    if (fromTab) setCategory(fromTab);
  }, [tabParam]);

  const {
    schoolTeacherSchoolRequests,
    schoolTeacherClassRequests,
    fetchSchoolTeacherSchoolRequests,
    fetchSchoolTeacherClassRequests,
    decideTeacherSchoolRequest,
    decideTeacherClassRequest,
  } = useTeacherRequestStore();
  const {
    schoolRequests: studentRequests,
    fetchSchoolRequests: fetchStudentRequests,
    decideRequest: decideStudentRequest,
  } = useJoinRequestStore();

  const loadData = useCallback(
    async (silent = false) => {
      if (!silent) {
        setLoading(true);
        setError(null);
      }
      try {
        const schoolRes = await api.get<{ id: string }>("/api/v1/schools/me");
        const sid = schoolRes.data?.id || null;
        setSchoolId(sid);
        if (sid) {
          await Promise.allSettled([
            fetchSchoolTeacherSchoolRequests(sid),
            fetchSchoolTeacherClassRequests(sid),
            fetchStudentRequests(sid),
          ]);
        }
      } catch (err: unknown) {
        const response = (err as { response?: { status?: number; data?: { detail?: string } } })?.response;
        if (response?.status === 404) setSchoolId(null);
        else if (!silent) setError(response?.data?.detail ?? "Failed to load school requests.");
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [fetchSchoolTeacherSchoolRequests, fetchSchoolTeacherClassRequests, fetchStudentRequests],
  );

  useEffect(() => {
    loadData(false);
    // Poll for new requests, but not from a background tab.
    const interval = setInterval(() => {
      if (document.visibilityState === "visible") loadData(true);
    }, POLL_MS);
    return () => clearInterval(interval);
  }, [loadData]);

  const decide = async (requestId: string, action: () => Promise<{ success: boolean; error?: string }>, fallback: string) => {
    setProcessingId(requestId);
    const res = await action();
    if (!res.success) toast.error(res.error || fallback);
    setProcessingId(null);
    return res.success;
  };

  const handleConfirmStudentApprove = async (choice: RollNoChoice) => {
    if (!approvingStudentReq) return;
    setProcessingId(approvingStudentReq.id);
    setStudentActionError(null);
    const res = await decideStudentRequest(approvingStudentReq.id, "APPROVED", {
      rollNo: choice.autoRollNo ? undefined : choice.rollNo,
      autoRollNo: choice.autoRollNo,
    });
    if (res.success) {
      setApprovingStudentReq(null);
      if (schoolId) fetchStudentRequests(schoolId);
    } else {
      setStudentActionError(res.error || "Failed to approve student request");
    }
    setProcessingId(null);
  };

  const handleRejectStudent = async (requestId: string) => {
    const ok = await decide(requestId, () => decideStudentRequest(requestId, "REJECTED"), "Failed to reject student request");
    if (ok && schoolId) fetchStudentRequests(schoolId);
  };

  const selectCategory = (next: ApprovalCategory) => {
    setCategory(next);
    setStatusTab("PENDING");
  };

  const teacherSchool = filterRequests(schoolTeacherSchoolRequests, statusTab, search, (r) => [
    r.teacherName,
    r.teacherEmail,
    r.teacherDepartment,
  ]);
  const teacherClass = filterRequests(schoolTeacherClassRequests, statusTab, search, (r) => [
    r.teacherName,
    r.teacherEmail,
    r.className,
  ]);
  const students = filterRequests(studentRequests, statusTab, search, (r) => [r.studentName, r.studentEmail, r.className]);

  const renderList = () => {
    if (category === "TEACHER_SCHOOL") {
      if (teacherSchool.length === 0) {
        return <EmptyState icon={Building2} title="No teacher requests" description="No teachers currently have join requests under the selected status." />;
      }
      return teacherSchool.map((req) => (
        <RequestCard
          key={req.id}
          name={req.teacherName}
          email={req.teacherEmail}
          status={req.status}
          requestedAt={req.requestedAt}
          details={req.teacherDepartment && <span>Dept: {req.teacherDepartment}</span>}
          busy={processingId === req.id}
          rejectLabel="Decline"
          approveLabel="Accept Faculty"
          onReject={() => decide(req.id, () => decideTeacherSchoolRequest(req.id, "REJECTED"), "Failed to update teacher school request")}
          onApprove={() => decide(req.id, () => decideTeacherSchoolRequest(req.id, "APPROVED"), "Failed to update teacher school request")}
        />
      ));
    }
    if (category === "TEACHER_CLASS") {
      if (teacherClass.length === 0) {
        return <EmptyState icon={BookOpen} title="No class teaching requests" description="No teachers currently have class teaching requests under this status." />;
      }
      return teacherClass.map((req) => (
        <RequestCard
          key={req.id}
          name={req.teacherName}
          email={req.teacherEmail}
          status={req.status}
          requestedAt={req.requestedAt}
          details={
            <>
              <ClassFact name={req.className} />
              {req.subject && <span>Subject: {req.subject}</span>}
            </>
          }
          busy={processingId === req.id}
          rejectLabel="Reject"
          approveLabel="Approve & Assign"
          onReject={() => decide(req.id, () => decideTeacherClassRequest(req.id, "REJECTED"), "Failed to update teacher class request")}
          onApprove={() => decide(req.id, () => decideTeacherClassRequest(req.id, "APPROVED"), "Failed to update teacher class request")}
        />
      ));
    }
    if (students.length === 0) {
      return <EmptyState icon={GraduationCap} title="No student admission requests" description="No student class enrollment requests under the selected status." />;
    }
    return students.map((req) => (
      <RequestCard
        key={req.id}
        name={req.studentName}
        email={req.studentEmail}
        status={req.status}
        requestedAt={req.requestedAt}
        details={<ClassFact name={req.className} />}
        busy={processingId === req.id}
        rejectLabel="Reject"
        approveLabel="Approve & Assign Roll No"
        onReject={() => handleRejectStudent(req.id)}
        onApprove={() => {
          setStudentActionError(null);
          setApprovingStudentReq(req);
        }}
      />
    ));
  };

  return (
    <div className="page-shell">
      <div className="max-w-6xl mx-auto space-y-8 animate-fade-in-up">
        <PageHeader
          title="Approvals"
          subtitle="Teachers asking to join your school, class teaching assignments, and students waiting for a class place."
          actions={
            <div className="flex items-center gap-2">
              <Button variant="outline" size="sm" onClick={() => loadData(false)} disabled={loading} className="flex items-center gap-2 text-xs">
                <RefreshCw size={14} className={loading ? "animate-spin" : ""} aria-hidden="true" /> Refresh
              </Button>
              <Button variant="ghost" size="sm" onClick={() => router.push("/principal")} className="flex items-center gap-2 text-xs">
                <ArrowLeft size={14} aria-hidden="true" /> Back to home
              </Button>
            </div>
          }
        />

        <ApprovalCategoryPicker
          value={category}
          onChange={selectCategory}
          pendingCounts={{
            TEACHER_SCHOOL: countPending(schoolTeacherSchoolRequests),
            TEACHER_CLASS: countPending(schoolTeacherClassRequests),
            STUDENT_ENROLLMENT: countPending(studentRequests),
          }}
        />
        <StatusFilterBar status={statusTab} onStatusChange={setStatusTab} search={search} onSearchChange={setSearch} />

        {loading ? (
          <div className="py-20 text-center">
            <Spinner className="h-8 w-8 text-primary mx-auto" />
            <p className="mt-2 text-sm text-muted-foreground">Loading requests...</p>
          </div>
        ) : error ? (
          // Checked before "no school": a failed load also leaves schoolId empty.
          <GlassCard padding="lg" className="text-center py-12 space-y-3">
            <p className="text-destructive font-bold">{error}</p>
            <Button onClick={() => loadData(false)} variant="outline" size="sm">
              Retry
            </Button>
          </GlassCard>
        ) : !schoolId ? (
          <EmptyState
            icon={Building2}
            title="No school associated yet"
            description="You must establish or join a school before receiving faculty and student enrollment requests."
            action={
              <div className="flex items-center justify-center gap-3">
                <Button onClick={() => router.push("/signup/principal/create-school")}>
                  <Plus className="mr-2 h-4 w-4" aria-hidden="true" /> Create School
                </Button>
                <Button variant="outline" onClick={() => loadData(false)}>
                  <RefreshCw className="mr-2 h-4 w-4" aria-hidden="true" /> Refresh
                </Button>
              </div>
            }
          />
        ) : (
          <div className="grid gap-4">{renderList()}</div>
        )}

        {approvingStudentReq && (
          <RollNumberDialog
            request={approvingStudentReq}
            busy={processingId === approvingStudentReq.id}
            error={studentActionError}
            onCancel={() => setApprovingStudentReq(null)}
            onConfirm={handleConfirmStudentApprove}
            onInvalid={setStudentActionError}
          />
        )}
      </div>
    </div>
  );
}

function ClassFact({ name }: { name: string }) {
  return (
    <span className="flex items-center gap-1 font-semibold text-primary">
      <BookOpen size={14} aria-hidden="true" /> Class: {name}
    </span>
  );
}

export default function PrincipalTeacherRequestsPage() {
  return (
    <React.Suspense
      fallback={
        <div className="flex min-h-[60vh] items-center justify-center">
          <Spinner className="h-8 w-8 border-4" />
        </div>
      }
    >
      <PrincipalTeacherRequestsContent />
    </React.Suspense>
  );
}
