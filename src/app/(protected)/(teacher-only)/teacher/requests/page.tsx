"use client";

import React, { useEffect, useState, useCallback } from "react";
import { humanizeStatus } from "@/lib/format";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import {
  UserCheck,
  UserX,
  Clock,
  Building2,
  Calendar,
  BookOpen,
  ArrowLeft,
  Search,
  GraduationCap,
  RefreshCw,
  Plus,
  ArrowRight,
  School,
} from "lucide-react";

import { PageHeader } from "@/components/ui/page-header";
import { Button } from "@/components/ui/button";
import { GlassCard } from "@/components/ui/glass-card";
import { Badge } from "@/components/ui/badge";
import { formatDateIST } from "@/lib/date";
import { Spinner } from "@/components/ui/loading";
import {
  useJoinRequestStore,
  useTeacherRequestStore,
  useSchoolStore,
} from "@/stores";
import { api } from "@/lib/axios";
import type { ClassJoinRequest } from "@/types";
import { toast } from "sonner";

function TeacherRequestsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const tabParam = searchParams.get("tab");

  const [schoolId, setSchoolId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [processingId, setProcessingId] = useState<string | null>(null);
  const [, setError] = useState<string | null>(null);

  // Top Category Tab: STUDENT_ENROLLMENT | MY_SCHOOL_JOIN | MY_CLASS_TEACHING
  const [category, setCategory] = useState<
    "STUDENT_ENROLLMENT" | "MY_SCHOOL_JOIN" | "MY_CLASS_TEACHING"
  >(() => {
    if (tabParam === "school" || tabParam === "join-school") return "MY_SCHOOL_JOIN";
    if (tabParam === "teaching" || tabParam === "classes") return "MY_CLASS_TEACHING";
    return "STUDENT_ENROLLMENT";
  });

  useEffect(() => {
    if (tabParam === "school" || tabParam === "join-school") setCategory("MY_SCHOOL_JOIN");
    else if (tabParam === "teaching" || tabParam === "classes") setCategory("MY_CLASS_TEACHING");
    else if (tabParam === "student" || tabParam === "students") setCategory("STUDENT_ENROLLMENT");
  }, [tabParam]);

  // Status Tab: ALL | PENDING | APPROVED | REJECTED
  const [statusTab, setStatusTab] = useState<"ALL" | "PENDING" | "APPROVED" | "REJECTED">(
    "PENDING"
  );
  const [search, setSearch] = useState("");

  // Student Roll Number Approval Modal state
  const [approvingStudentReq, setApprovingStudentReq] = useState<ClassJoinRequest | null>(null);
  const [rollNoMode, setRollNoMode] = useState<"AUTO" | "CUSTOM">("AUTO");
  const [customRollNo, setCustomRollNo] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);

  const { school, fetchSchool, hasFetched } = useSchoolStore();

  const {
    mySchoolRequests,
    myClassRequests,
    fetchMySchoolRequests,
    fetchMyClassRequests,
  } = useTeacherRequestStore();

  const {
    schoolRequests: studentRequests,
    fetchSchoolRequests: fetchStudentRequests,
    decideRequest: decideStudentRequest,
  } = useJoinRequestStore();

  useEffect(() => {
    if (!hasFetched) fetchSchool();
  }, [hasFetched, fetchSchool]);

  const loadData = useCallback(async (silent = false) => {
    if (!silent) {
      setLoading(true);
      setError(null);
    }
    try {
      const teacherRes = await api.get<{
        schoolId?: string;
        teaches?: { classId: string; schoolClass?: { schoolId: string } }[];
      }>("/api/v1/teachers/me");
      let sid = teacherRes.data?.schoolId;
      if (!sid && teacherRes.data?.teaches?.length) {
        sid = teacherRes.data.teaches[0].schoolClass?.schoolId;
      }
      if (!sid && school?.id) {
        sid = school.id;
      }
      setSchoolId(sid || null);

      await Promise.allSettled([
        fetchMySchoolRequests(),
        fetchMyClassRequests(),
        fetchStudentRequests(sid || "me"),
      ]);
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response
          ?.data?.detail;
      setError(detail ?? "Failed to load requests.");
    } finally {
      setLoading(false);
    }
  }, [fetchMySchoolRequests, fetchMyClassRequests, fetchStudentRequests, school?.id]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Student request handlers
  const handleDecideStudent = async (status: "APPROVED" | "REJECTED") => {
    if (!approvingStudentReq) return;
    setProcessingId(approvingStudentReq.id);
    setActionError(null);
    try {
      const cleanedRollNo = rollNoMode === "CUSTOM" ? customRollNo.trim().replace(/\D/g, "") : undefined;
      if (status === "APPROVED" && rollNoMode === "CUSTOM" && !cleanedRollNo) {
        setActionError("Please enter a numeric roll number (numbers only).");
        setProcessingId(null);
        return;
      }

      const result = await decideStudentRequest(approvingStudentReq.id, status, {
        autoRollNo: rollNoMode === "AUTO",
        rollNo: cleanedRollNo,
      });
      if (result.success) {
        toast.success(`Request ${status.toLowerCase()} successfully`);
        setApprovingStudentReq(null);
        setCustomRollNo("");
        await fetchStudentRequests(schoolId || "me");
      } else {
        setActionError(result.error ?? "Failed to process request");
      }
    } catch {
      setActionError("Unexpected error occurred while processing request.");
    } finally {
      setProcessingId(null);
    }
  };

  const pendingStudentCount = studentRequests.filter((r) => r.status === "PENDING").length;
  const pendingMySchoolCount = mySchoolRequests.filter((r) => r.status === "PENDING").length;
  const pendingMyClassCount = myClassRequests.filter((r) => r.status === "PENDING").length;

  const filteredStudents = studentRequests.filter((r) => {
    const matchesStatus = statusTab === "ALL" || r.status === statusTab;
    const matchesSearch =
      !search.trim() ||
      r.studentName?.toLowerCase().includes(search.toLowerCase()) ||
      r.studentEmail?.toLowerCase().includes(search.toLowerCase()) ||
      r.className?.toLowerCase().includes(search.toLowerCase());
    return matchesStatus && matchesSearch;
  });

  return (
    <div className="page-shell space-y-8">
      <div className="max-w-6xl mx-auto space-y-8 animate-fade-in-up">
        {/* Header */}
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <Button
                variant="ghost"
                size="sm"
                className="text-muted-foreground hover:text-foreground pl-0"
                onClick={() => router.push("/dashboard")}
              >
                <ArrowLeft className="w-4 h-4 mr-1.5" /> Back to home
              </Button>
            </div>
            <PageHeader
              title="Requests"
              subtitle="Students asking to join your classes, and the status of your own request to join a school."
            />
          </div>
          <div className="flex items-center gap-3">
            <Button
              variant="outline"
              size="sm"
              onClick={() => loadData(true)}
              disabled={loading}
            >
              <RefreshCw className={`w-4 h-4 mr-2 ${loading ? "animate-spin" : ""}`} /> Refresh
            </Button>
          </div>
        </div>

        {/* Category Tab Switcher */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 border-b border-border pb-4">
          <button
            type="button"
            onClick={() => {
              setCategory("STUDENT_ENROLLMENT");
              setStatusTab("PENDING");
            }}
            className={`flex items-center justify-between p-4 rounded-2xl border text-left transition-all ${
              category === "STUDENT_ENROLLMENT"
                ? "bg-indigo-500/15 border-indigo-500/40 text-foreground shadow-sm"
                : "bg-muted border-border text-muted-foreground hover:border-border hover:text-foreground"
            }`}
          >
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-indigo-500/20 text-primary">
                <GraduationCap className="h-5 w-5" />
              </div>
              <div>
                <p className="text-sm font-bold">Student Class Enrollments</p>
                <p className="text-xs text-muted-foreground">Students joining with code</p>
              </div>
            </div>
            {pendingStudentCount > 0 && (
              <Badge variant="warning" className="text-xs">
                {pendingStudentCount} Pending
              </Badge>
            )}
          </button>

          <button
            type="button"
            onClick={() => {
              setCategory("MY_SCHOOL_JOIN");
              setStatusTab("ALL");
            }}
            className={`flex items-center justify-between p-4 rounded-2xl border text-left transition-all ${
              category === "MY_SCHOOL_JOIN"
                ? "bg-emerald-500/15 border-emerald-500/40 text-foreground shadow-sm"
                : "bg-muted border-border text-muted-foreground hover:border-border hover:text-foreground"
            }`}
          >
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-emerald-500/20 text-success">
                <School className="h-5 w-5" />
              </div>
              <div>
                <p className="text-sm font-bold">My School Join Status</p>
                <p className="text-xs text-muted-foreground">Institutional membership</p>
              </div>
            </div>
            {pendingMySchoolCount > 0 && (
              <Badge variant="warning" className="text-xs">
                {pendingMySchoolCount}
              </Badge>
            )}
          </button>

          <button
            type="button"
            onClick={() => {
              setCategory("MY_CLASS_TEACHING");
              setStatusTab("ALL");
            }}
            className={`flex items-center justify-between p-4 rounded-2xl border text-left transition-all ${
              category === "MY_CLASS_TEACHING"
                ? "bg-violet-500/15 border-violet-500/40 text-foreground shadow-sm"
                : "bg-muted border-border text-muted-foreground hover:border-border hover:text-foreground"
            }`}
          >
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-violet-500/20 text-primary">
                <BookOpen className="h-5 w-5" />
              </div>
              <div>
                <p className="text-sm font-bold">Class Teaching Requests</p>
                <p className="text-xs text-muted-foreground">Classes you requested</p>
              </div>
            </div>
            {pendingMyClassCount > 0 && (
              <Badge variant="warning" className="text-xs">
                {pendingMyClassCount}
              </Badge>
            )}
          </button>
        </div>

        {/* ─── TAB 1: STUDENT ENROLLMENT REQUESTS ─── */}
        {category === "STUDENT_ENROLLMENT" && (
          <div className="space-y-6">
            {/* Filter Bar */}
            <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4">
              <div className="flex items-center gap-2 overflow-x-auto pb-1 sm:pb-0">
                {(["ALL", "PENDING", "APPROVED", "REJECTED"] as const).map((st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => setStatusTab(st)}
                    className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold transition-colors ${
                      statusTab === st
                        ? "bg-indigo-600 text-white"
                        : "bg-muted text-muted-foreground hover:text-white"
                    }`}
                  >
                    {st === "ALL" ? "All Requests" : st}
                    {st === "PENDING" && pendingStudentCount > 0 && ` (${pendingStudentCount})`}
                  </button>
                ))}
              </div>

              <div className="relative max-w-xs w-full">
                <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
                <input
                  type="text"
                  placeholder="Search student or class..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="w-full pl-9 pr-3 py-1.5 rounded-xl border border-border bg-card text-xs text-foreground focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
            </div>

            {loading ? (
              <div className="flex min-h-[30vh] items-center justify-center">
                <Spinner className="h-8 w-8 border-4" />
              </div>
            ) : filteredStudents.length === 0 ? (
              <GlassCard padding="lg" className="text-center py-12 text-muted-foreground space-y-3">
                <GraduationCap size={36} className="mx-auto text-muted-foreground" />
                <p className="text-base font-semibold text-foreground">No Student Enrollment Requests</p>
                <p className="text-xs text-muted-foreground max-w-md mx-auto">
                  When students enter your 8-character class join code, their enrollment applications will appear right here for approval.
                </p>
                <Button size="sm" variant="outline" className="mt-2 text-xs" asChild>
                  <Link href="/teacher/classes">
                    View Class Join Codes <ArrowRight className="w-3.5 h-3.5 ml-1" />
                  </Link>
                </Button>
              </GlassCard>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {filteredStudents.map((req) => (
                  <div
                    key={req.id}
                    className="p-5 rounded-2xl border border-border bg-muted space-y-4"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h4 className="text-base font-bold text-foreground">{req.studentName || "Student"}</h4>
                        <p className="text-xs text-muted-foreground">{req.studentEmail}</p>
                        <p className="text-xs text-primary font-semibold mt-1">
                          Class: {req.className || "Assigned Class"}
                        </p>
                      </div>
                      <Badge
                        variant={
                          req.status === "APPROVED"
                            ? "success"
                            : req.status === "PENDING"
                            ? "warning"
                            : "destructive"
                        }
                      >
                        {humanizeStatus(req.status)}
                      </Badge>
                    </div>

                    <div className="text-xs text-muted-foreground flex items-center gap-1.5">
                      <Calendar size={13} />
                      Requested on {formatDateIST(req.requestedAt)}
                    </div>

                    {req.status === "PENDING" && (
                      <div className="flex items-center gap-2 pt-2 border-t border-border">
                        <Button
                          size="sm"
                          className="w-full bg-emerald-600 hover:bg-emerald-700 text-white text-xs"
                          onClick={() => {
                            setApprovingStudentReq(req);
                            setRollNoMode("AUTO");
                            setCustomRollNo("");
                            setActionError(null);
                          }}
                        >
                          <UserCheck className="w-3.5 h-3.5 mr-1" /> Approve Request
                        </Button>
                        <Button
                          size="sm"
                          variant="destructive"
                          className="w-full text-xs"
                          onClick={() => {
                            setApprovingStudentReq(req);
                            handleDecideStudent("REJECTED");
                          }}
                        >
                          <UserX className="w-3.5 h-3.5 mr-1" /> Reject
                        </Button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* ─── TAB 2: MY SCHOOL JOIN STATUS ─── */}
        {category === "MY_SCHOOL_JOIN" && (
          <div className="space-y-6">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-lg font-bold text-foreground">Your School Affiliation</h3>
                <p className="text-xs text-muted-foreground">Track and manage your requests to join educational institutions.</p>
              </div>
              {!school && (
                <Button size="sm" className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs" asChild>
                  <Link href="/teacher/school/join">
                    <Plus className="w-3.5 h-3.5 mr-1" /> Browse Schools to Join
                  </Link>
                </Button>
              )}
            </div>

            {school && (
              <div className="p-5 rounded-2xl border border-emerald-500/40 bg-emerald-950/20 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                <div className="flex items-start gap-3">
                  <div className="p-2.5 rounded-xl bg-emerald-500/15 text-success">
                    <Building2 className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <h4 className="text-base font-bold text-foreground">Currently Enrolled: {school.name}</h4>
                      <Badge variant="success" className="text-xs font-semibold">Active Faculty</Badge>
                    </div>
                    <p className="text-xs text-muted-foreground mt-1">
                      School Code: <span className="text-foreground font-mono font-bold">{school.schoolCode}</span> • You are actively enrolled in this institution.
                    </p>
                  </div>
                </div>
                <Button size="sm" className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs" asChild>
                  <Link href="/teacher/school">
                    View School Profile <ArrowRight className="w-3.5 h-3.5 ml-1" />
                  </Link>
                </Button>
              </div>
            )}

            {mySchoolRequests.length === 0 ? (
              <GlassCard padding="lg" className="text-center py-12 text-muted-foreground space-y-3">
                <Building2 size={36} className="mx-auto text-muted-foreground" />
                <p className="text-base font-semibold text-foreground">
                  {school ? "Active School Enrollment" : "No School Join Requests"}
                </p>
                <p className="text-xs text-muted-foreground max-w-md mx-auto">
                  {school
                    ? `You are an active faculty member of ${school.name}. You cannot submit new join requests while affiliated with an active school.`
                    : "You have not submitted any join requests to schools yet. Browse registered institutions to join their faculty."}
                </p>
                {!school && (
                  <Button size="sm" variant="outline" className="mt-2 text-xs" asChild>
                    <Link href="/teacher/school/join">
                      Browse Schools <ArrowRight className="w-3.5 h-3.5 ml-1" />
                    </Link>
                  </Button>
                )}
              </GlassCard>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {mySchoolRequests.map((req) => (
                  <div
                    key={req.id}
                    className="p-5 rounded-2xl border border-border bg-muted space-y-3"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h4 className="text-base font-bold text-foreground">{req.schoolName}</h4>
                        <p className="text-xs text-muted-foreground">School ID: {req.schoolId}</p>
                      </div>
                      <Badge
                        variant={
                          req.status === "APPROVED"
                            ? "success"
                            : req.status === "PENDING"
                            ? "warning"
                            : "destructive"
                        }
                      >
                        {humanizeStatus(req.status)}
                      </Badge>
                    </div>

                    <div className="text-xs text-muted-foreground flex items-center gap-1.5 pt-2 border-t border-border">
                      <Clock size={13} />
                      Status: {humanizeStatus(req.status)} • Submitted on {formatDateIST(req.requestedAt)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* ─── TAB 3: MY CLASS TEACHING REQUESTS ─── */}
        {category === "MY_CLASS_TEACHING" && (
          <div className="space-y-6">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-lg font-bold text-foreground">Class Teaching Requests</h3>
                <p className="text-xs text-muted-foreground">Classes you have requested to teach sent to your Principal.</p>
              </div>
              <Button size="sm" className="bg-indigo-600 hover:bg-indigo-700 text-white text-xs" asChild>
                <Link href="/teacher/classes">
                  <GraduationCap className="w-3.5 h-3.5 mr-1" /> Request New Class
                </Link>
              </Button>
            </div>

            {myClassRequests.length === 0 ? (
              <GlassCard padding="lg" className="text-center py-12 text-muted-foreground space-y-3">
                <BookOpen size={36} className="mx-auto text-muted-foreground" />
                <p className="text-base font-semibold text-foreground">No Class Teaching Requests</p>
                <p className="text-xs text-muted-foreground max-w-md mx-auto">
                  Browse your school&apos;s available classes to request teaching privileges for specific batches.
                </p>
                <Button size="sm" variant="outline" className="mt-2 text-xs" asChild>
                  <Link href="/teacher/classes">
                    View School Classes <ArrowRight className="w-3.5 h-3.5 ml-1" />
                  </Link>
                </Button>
              </GlassCard>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {myClassRequests.map((req) => (
                  <div
                    key={req.id}
                    className="p-5 rounded-2xl border border-border bg-muted space-y-3"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h4 className="text-base font-bold text-foreground">{req.className}</h4>
                        <p className="text-xs text-muted-foreground">Subject: {req.subject || "General"}</p>
                      </div>
                      <Badge
                        variant={
                          req.status === "APPROVED"
                            ? "success"
                            : req.status === "PENDING"
                            ? "warning"
                            : "destructive"
                        }
                      >
                        {humanizeStatus(req.status)}
                      </Badge>
                    </div>

                    <div className="text-xs text-muted-foreground flex items-center gap-1.5 pt-2 border-t border-border">
                      <Clock size={13} />
                      Submitted on {formatDateIST(req.requestedAt)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* ─── APPROVAL MODAL WITH ROLL NUMBER ─── */}
        {approvingStudentReq && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 animate-fade-in">
            <div className="w-full max-w-md rounded-2xl border border-border bg-card p-6 space-y-5">
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="text-lg font-bold text-foreground">Approve Student Enrollment</h3>
                  <p className="text-xs text-muted-foreground">
                    Assign a roll number for {approvingStudentReq.studentName} in {approvingStudentReq.className}.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setApprovingStudentReq(null)}
                  className="text-muted-foreground hover:text-foreground"
                >
                  ✕
                </button>
              </div>

              {actionError && (
                <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-xs text-destructive">
                  {actionError}
                </div>
              )}

              <div className="space-y-3">
                <label className="text-xs font-semibold text-muted-foreground block">Roll Number Assignment</label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setRollNoMode("AUTO")}
                    className={`py-2 px-3 rounded-xl text-xs font-semibold border text-center transition-colors ${
                      rollNoMode === "AUTO"
                        ? "bg-indigo-600 border-indigo-500 text-white"
                        : "bg-card border-border text-muted-foreground hover:border-border"
                    }`}
                  >
                    Auto Generate Next
                  </button>
                  <button
                    type="button"
                    onClick={() => setRollNoMode("CUSTOM")}
                    className={`py-2 px-3 rounded-xl text-xs font-semibold border text-center transition-colors ${
                      rollNoMode === "CUSTOM"
                        ? "bg-indigo-600 border-indigo-500 text-white"
                        : "bg-card border-border text-muted-foreground hover:border-border"
                    }`}
                  >
                    Custom Roll Number
                  </button>
                </div>

                {rollNoMode === "CUSTOM" && (
                  <div className="pt-2">
                    <input
                      type="text"
                      inputMode="numeric"
                      pattern="[0-9]*"
                      placeholder="e.g. 101, 102, 103 (numbers only)"
                      value={customRollNo}
                      onChange={(e) => setCustomRollNo(e.target.value.replace(/\D/g, ""))}
                      className="w-full px-3.5 py-2 rounded-xl border border-border bg-card text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>
                )}
              </div>

              <div className="flex items-center gap-3 pt-3">
                <Button
                  className="w-full bg-emerald-600 hover:bg-emerald-700 text-white"
                  disabled={processingId !== null || (rollNoMode === "CUSTOM" && !customRollNo.trim())}
                  onClick={() => handleDecideStudent("APPROVED")}
                >
                  {processingId ? "Approving..." : "Confirm & Enroll"}
                </Button>
                <Button
                  variant="secondary"
                  className="w-full"
                  onClick={() => setApprovingStudentReq(null)}
                >
                  Cancel
                </Button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default function TeacherRequestsPage() {
  return (
    <React.Suspense
      fallback={
        <div className="flex min-h-[60vh] items-center justify-center">
          <Spinner className="h-8 w-8 border-4" />
        </div>
      }
    >
      <TeacherRequestsContent />
    </React.Suspense>
  );
}
