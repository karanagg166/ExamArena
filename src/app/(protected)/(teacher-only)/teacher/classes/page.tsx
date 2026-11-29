"use client";

import { useEffect, useState } from "react";
import { useSchoolStore, useSchoolClassStore, useAuthStore } from "@/stores";
import SchoolClassCard from "@/components/school-class/SchoolClassCard";
import { Spinner } from "@/components/ui/loading";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { useRouter } from "next/navigation";
import { ArrowLeft, UserPlus, Check, X } from "lucide-react";
import { api } from "@/lib/axios";
import { getErrorMessage } from "@/lib/error";

export default function TeacherClassesPage() {
  const router = useRouter();
  const user = useAuthStore((s) => s.user);
  const { school, loading: schoolLoading, hasFetched, fetchSchool } = useSchoolStore();
  const {
    classes,
    loading: classesLoading,
    fetchClassesBySchool,
  } = useSchoolClassStore();

  const [currentTeacherId, setCurrentTeacherId] = useState<string>("");
  const [assignedClassIds, setAssignedClassIds] = useState<string[]>([]);
  const [requestModalOpen, setRequestModalOpen] = useState(false);
  const [selectedClassId, setSelectedClassId] = useState("");
  const [selectedSubject, setSelectedSubject] = useState("MATHS");
  const [requesting, setRequesting] = useState(false);
  const [requestSuccess, setRequestSuccess] = useState<string | null>(null);
  const [requestError, setRequestError] = useState<string | null>(null);

  useEffect(() => {
    if (!hasFetched) fetchSchool();
  }, [hasFetched, fetchSchool]);

  useEffect(() => {
    if (school?.id) fetchClassesBySchool(school.id);
  }, [school?.id, fetchClassesBySchool]);

  useEffect(() => {
    api
      .get("/api/v1/teachers/me")
      .then((res) => {
        if (res.data?.id) {
          setCurrentTeacherId(res.data.id);
        }
        const teaches = res.data?.teaches || [];
        const ids = teaches.map((t: { classId: string }) => t.classId);
        setAssignedClassIds(ids);
      })
      .catch(() => {});
  }, []);

  const handleSendRequest = async () => {
    if (!selectedClassId) {
      setRequestError("Please select a class.");
      return;
    }
    setRequesting(true);
    setRequestError(null);
    setRequestSuccess(null);
    try {
      await api.post("/api/v1/teacher-requests", {
        classId: selectedClassId,
        subject: selectedSubject || null,
      });
      setRequestSuccess("Your request to teach this class has been sent to the Principal for approval!");
      setTimeout(() => {
        setRequestModalOpen(false);
        setRequestSuccess(null);
      }, 2500);
    } catch (err: unknown) {
      setRequestError(getErrorMessage(err));
    } finally {
      setRequesting(false);
    }
  };

  if (schoolLoading || classesLoading) {
    return (
      <div className="flex min-h-[80vh] items-center justify-center">
        <Spinner className="h-10 w-10 text-primary border-4" />
      </div>
    );
  }

  if (!school) {
    return (
      <div className="flex min-h-[70vh] flex-col items-center justify-center p-6 text-center">
        <div className="max-w-lg rounded-2xl border border-border bg-muted p-8 shadow-xl space-y-4">
          <h2 className="text-2xl font-bold text-foreground">No School Associated</h2>
          <p className="text-sm text-muted-foreground">
            You must be connected to a school to view or manage classes. You can join an existing school or become a Principal to start your own school.
          </p>
          <div className="flex flex-col sm:flex-row gap-3 justify-center pt-2">
            <Button onClick={() => router.push("/teacher/school/join")}>
              Join a School →
            </Button>
            <Button variant="secondary" onClick={() => router.push("/signup/principal/create-school")}>
              Start Your Own School
            </Button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="page-shell text-foreground p-6 max-w-6xl mx-auto space-y-8">
      <div className="flex items-center gap-4">
        <Button
          variant="ghost"
          className="text-muted-foreground hover:text-foreground"
          onClick={() => router.back()}
        >
          <ArrowLeft className="w-4 h-4 mr-2" /> Back
        </Button>
      </div>

      <Card className="border-border bg-muted">
        <CardHeader className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div>
            <CardTitle className="text-3xl font-bold tracking-tight">
              Classes Directory
            </CardTitle>
            <CardDescription className="text-muted-foreground">
              Overview of all classes in {school.name}. Click into a class to view
              its specific details and student roster.
            </CardDescription>
          </div>
          <div className="flex items-center gap-3">
            <Button
              variant="outline"
              onClick={() => {
                setRequestModalOpen(true);
                if (classes.length > 0 && !selectedClassId) {
                  setSelectedClassId(classes[0].id);
                }
              }}
              className="border-indigo-500/40 text-primary hover:bg-indigo-950/30"
            >
              <UserPlus className="mr-2 h-4 w-4" />
              Request to Teach Class
            </Button>
          </div>
        </CardHeader>
      </Card>

      {/* Modal for Requesting to Teach a Class */}
      {requestModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-md rounded-2xl border border-border bg-card p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-bold text-foreground flex items-center gap-2">
                <UserPlus size={18} className="text-primary" />
                Request to Teach a Class
              </h3>
              <button
                onClick={() => setRequestModalOpen(false)}
                className="text-muted-foreground hover:text-foreground"
              >
                <X size={18} />
              </button>
            </div>

            <p className="text-xs text-muted-foreground">
              Select a class and your primary subject. Your request will be sent to the Principal for review and approval.
            </p>

            {requestSuccess ? (
              <div className="rounded-xl bg-emerald-950/50 border border-emerald-500/40 p-4 text-success text-sm flex items-center gap-3">
                <Check className="h-5 w-5 text-success shrink-0" />
                {requestSuccess}
              </div>
            ) : (
              <div className="space-y-4 pt-2">
                {requestError && (
                  <div className="rounded-xl bg-red-950/50 border border-red-500/40 p-3 text-destructive text-xs">
                    {requestError}
                  </div>
                )}

                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-muted-foreground">Target Class</label>
                  <select
                    value={selectedClassId}
                    onChange={(e) => setSelectedClassId(e.target.value)}
                    className="w-full rounded-lg border border-border bg-muted px-3 py-2 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  >
                    <option value="">Select a class</option>
                    {classes.map((cls) => (
                      <option key={cls.id} value={cls.id}>
                        {cls.name} (Section {cls.section}) — Year {cls.year}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-muted-foreground">Subject</label>
                  <select
                    value={selectedSubject}
                    onChange={(e) => setSelectedSubject(e.target.value)}
                    className="w-full rounded-lg border border-border bg-muted px-3 py-2 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  >
                    <option value="MATHS">Mathematics</option>
                    <option value="SCIENCE">Science (Physics / Chemistry / Biology)</option>
                    <option value="LITERATURE">English / Literature</option>
                    <option value="HISTORY">History & Social Studies</option>
                    <option value="ART">Art & Design</option>
                    <option value="MUSIC">Music</option>
                    <option value="PHYSICAL_EDUCATION">Physical Education</option>
                  </select>
                </div>

                <div className="flex items-center justify-end gap-3 pt-3">
                  <Button
                    variant="ghost"
                    onClick={() => setRequestModalOpen(false)}
                    disabled={requesting}
                    className="text-muted-foreground"
                  >
                    Cancel
                  </Button>
                  <Button
                    onClick={handleSendRequest}
                    disabled={requesting || !selectedClassId}
                    className="bg-indigo-600 hover:bg-indigo-500 text-white"
                  >
                    {requesting ? "Sending..." : "Submit Request"}
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {classes.length === 0 ? (
        <div className="flex min-h-[40vh] items-center justify-center rounded-2xl border border-border border-dashed bg-muted">
          <p className="text-muted-foreground">No classes found in this school.</p>
        </div>
      ) : (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {classes.map((cls) => {
            const isAssigned =
              assignedClassIds.includes(cls.id) ||
              Boolean(
                currentTeacherId &&
                  (cls.teacherId === currentTeacherId ||
                    cls.teachers?.some((t) => t.id === currentTeacherId))
              ) ||
              Boolean(
                user?.id && cls.teachers?.some((t) => t.userId === user.id)
              );

            return (
              <SchoolClassCard
                key={cls.id}
                schoolClass={cls}
                basePath="/teacher/classes"
                showDelete={false}
                isTeacherAssigned={isAssigned}
                onRequestJoin={(classId) => {
                  setSelectedClassId(classId);
                  setRequestModalOpen(true);
                }}
              />
            );
          })}
        </div>
      )}
    </div>
  );
}
