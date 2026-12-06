"use client";

import React, { useEffect, useState } from "react";
import { humanizeStatus } from "@/lib/format";
import { useRouter } from "next/navigation";
import { isAxiosError } from "axios";
import {
  User,
  BookOpen,
  Mail,
  Edit2,
  Save,
  X,
  KeyRound,
  Clock3,
  CircleCheck,
  CircleX,
} from "lucide-react";
import { api } from "@/lib/axios";
import { toast } from "sonner";
import { Spinner } from "@/components/ui/loading";
import { Button } from "@/components/ui/button";
import { IndiaStateCitySelect } from "@/components/ui/IndiaStateCitySelect";
import { Input } from "@/components/ui/input";
import { useJoinRequestStore } from "@/stores";
import {
  blockNonAlpha,
  blockNonPhone,
  sanitizeAlpha,
  sanitizePhoneNo,
  validateEmailField,
  validatePhoneField,
  validateNameField,
} from "@/lib/utils";

export default function StudentDashboard() {
  const [loading, setLoading] = useState(true);
  const [hasStudentProfile, setHasStudentProfile] = useState<boolean | null>(null);
  const [joinCode, setJoinCode] = useState("");
  const [isEditing, setIsEditing] = useState(false);
  const [touched, setTouched] = useState(false);
  const [formData, setFormData] = useState({
    name: "",
    email: "",
    phoneNo: "",
    city: "",
    state: "",
    country: "",
    pincode: "",
    rollNo: "",
    dob: "",
    class: "",
    parentName: "",
    parentEmail: "",
    fatherName: "",
    fatherEmail: "",
    fatherPhoneNo: "",
    motherName: "",
    motherEmail: "",
    motherPhoneNo: "",
    guardianName: "",
    guardianRelation: "",
    guardianEmail: "",
    guardianPhoneNo: "",
  });
  const router = useRouter();
  const {
    myRequests,
    loading: joinRequestLoading,
    error: joinRequestError,
    fetchMyRequests,
    joinByCode,
  } = useJoinRequestStore();

  const getFieldErrors = () => {
    return {
      name: validateNameField(formData.name, "Full Name", false),
      email: validateEmailField(formData.email, false),
      phoneNo: validatePhoneField(formData.phoneNo, false),
      fatherName: validateNameField(formData.fatherName, "Father's Name", false),
      fatherEmail: validateEmailField(formData.fatherEmail, false),
      fatherPhoneNo: validatePhoneField(formData.fatherPhoneNo, false),
      motherName: validateNameField(formData.motherName, "Mother's Name", false),
      motherEmail: validateEmailField(formData.motherEmail, false),
      motherPhoneNo: validatePhoneField(formData.motherPhoneNo, false),
      guardianName: validateNameField(formData.guardianName, "Guardian Name", false),
      guardianEmail: validateEmailField(formData.guardianEmail, false),
      guardianPhoneNo: validatePhoneField(formData.guardianPhoneNo, false),
    };
  };

  const fieldErrors = getFieldErrors();

  useEffect(() => {
    const fetchData = async () => {
      try {
        const response = await api.get("/api/v1/students/me", {
          withCredentials: true,
        });
        const data = response.data;
        setHasStudentProfile(true);
        const userObj = data?.user || {};

        let displayClass = data?.className || "";
        if (!displayClass && data?.classId) {
          try {
            const classRes = await api.get(`/api/v1/classes/${data.classId}`);
            displayClass = classRes.data?.name || "Assigned Class";
          } catch {
            displayClass = "Assigned Class";
          }
        }

        setFormData({
          name: userObj.name || "",
          email: userObj.email || "",
          phoneNo: userObj.phoneNo || "",
          city: userObj.city || "",
          state: userObj.state || "",
          country: userObj.country || "",
          pincode: userObj.pincode || "",
          rollNo: data?.rollNo || "",
          dob: userObj.dateOfBirth
            ? userObj.dateOfBirth.split("T")[0]
            : data?.dob
              ? data.dob.split("T")[0]
              : "",
          class: displayClass,
          parentName: data?.parentName || "",
          parentEmail: data?.parentEmail || "",
          fatherName: data?.fatherName || "",
          fatherEmail: data?.fatherEmail || "",
          fatherPhoneNo: data?.fatherPhoneNo || "",
          motherName: data?.motherName || "",
          motherEmail: data?.motherEmail || "",
          motherPhoneNo: data?.motherPhoneNo || "",
          guardianName: data?.guardianName || "",
          guardianRelation: data?.guardianRelation || "",
          guardianEmail: data?.guardianEmail || "",
          guardianPhoneNo: data?.guardianPhoneNo || "",
        });
      } catch (error: unknown) {
        console.error("Error fetching student data:", error);
        if (isAxiosError(error)) {
          const status = error.response?.status;
          if (status === 404) {
            await fetchMyRequests();
            setHasStudentProfile(false);
            return;
          }
          if (status === 403) {
            toast.error("Access restricted. Redirecting to dashboard.");
            router.push("/dashboard");
            return;
          }
          if (status === 401) {
            toast.error("Session expired. Please log in again.");
            router.push("/login");
            return;
          }
        }
        toast.error("Failed to load student profile. Please refresh.");
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [fetchMyRequests, router]);

  const handleJoinClass = async (event: React.FormEvent) => {
    event.preventDefault();
    const result = await joinByCode(joinCode.trim().toUpperCase());
    if (!result.success) {
      toast.error(result.error ?? "Unable to submit the join request.");
      return;
    }
    setJoinCode("");
    toast.success("Join request sent to your teacher.");
  };

  const handleSave = async () => {
    setTouched(true);

    const currentErrors = getFieldErrors();
    if (Object.values(currentErrors).some(Boolean)) {
      toast.error("Please fix invalid fields before saving.");
      return;
    }

    try {
      const computedParentName =
        formData.fatherName ||
        formData.motherName ||
        formData.guardianName ||
        formData.parentName;

      const computedParentEmail =
        formData.fatherEmail ||
        formData.motherEmail ||
        formData.guardianEmail ||
        formData.parentEmail;

      // Update student data (includes user data)
      await api.put(
        "/api/v1/students/me",
        {
          user: {
            name: formData.name,
            email: formData.email,
            phoneNo: formData.phoneNo,
            city: formData.city,
            state: formData.state,
            country: formData.country,
            pincode: formData.pincode,
            dateOfBirth: formData.dob ? new Date(formData.dob).toISOString() : undefined,
          },
          parentName: computedParentName,
          parentEmail: computedParentEmail,
          fatherName: formData.fatherName || undefined,
          fatherEmail: formData.fatherEmail || undefined,
          fatherPhoneNo: formData.fatherPhoneNo || undefined,
          motherName: formData.motherName || undefined,
          motherEmail: formData.motherEmail || undefined,
          motherPhoneNo: formData.motherPhoneNo || undefined,
          guardianName: formData.guardianName || undefined,
          guardianRelation: formData.guardianRelation || undefined,
          guardianEmail: formData.guardianEmail || undefined,
          guardianPhoneNo: formData.guardianPhoneNo || undefined,
        },
        { withCredentials: true },
      );

      setIsEditing(false);
      toast.success("Profile updated successfully!");
    } catch (error: unknown) {
      console.error("Error saving data:", error);
      toast.error("Failed to update profile. Please try again.");
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Spinner className="h-8 w-8 border-4" />
      </div>
    );
  }

  if (!hasStudentProfile) {
    const latestRequest = myRequests[0];
    const requestIcon =
      latestRequest?.status === "APPROVED" ? (
        <CircleCheck className="h-6 w-6 text-success" />
      ) : latestRequest?.status === "REJECTED" ? (
        <CircleX className="h-6 w-6 text-destructive" />
      ) : (
        <Clock3 className="h-6 w-6 text-warning" />
      );

    return (
      <div className="page-shell text-foreground">
        <div className="mx-auto max-w-2xl space-y-6">
          <div>
            <h1 className="text-3xl font-bold">Class & School Enrollment</h1>
            <p className="mt-1 text-muted-foreground">
              Enter the 8-character join code provided by your teacher or principal. Once approved, you will be enrolled in the school & class, assigned a roll number, and gain access to all class exams.
            </p>
          </div>

          {latestRequest && latestRequest.status !== "REJECTED" ? (
            <div className="rounded-2xl border border-border bg-card p-6">
              <div className="flex items-start gap-4">
                <div className="rounded-xl bg-card p-3">{requestIcon}</div>
                <div>
                  <p className="text-sm font-medium text-muted-foreground">{humanizeStatus(latestRequest.status)}</p>
                  <h2 className="mt-1 text-xl font-semibold">{latestRequest.className}</h2>
                  <p className="mt-2 text-sm text-muted-foreground">
                    {latestRequest.status === "PENDING"
                      ? "Your teacher will review your request. You will be enrolled automatically after approval."
                      : "Your enrollment was approved. Refresh this page in a moment to see your assigned profile."}
                  </p>
                </div>
              </div>
              {latestRequest.status === "APPROVED" && (
                <Button className="mt-5" variant="outline" onClick={() => window.location.reload()}>
                  Refresh enrollment
                </Button>
              )}
            </div>
          ) : (
            <form onSubmit={handleJoinClass} className="rounded-2xl border border-border bg-card p-6">
              {latestRequest?.status === "REJECTED" && (
                <div className="mb-5 flex gap-3 rounded-xl border border-destructive/20 bg-destructive/5 p-3 text-sm text-destructive">
                  {requestIcon}
                  Your request for {latestRequest.className} was rejected. Check the code with your teacher and submit a new request if appropriate.
                </div>
              )}
              <label htmlFor="profile-join-code" className="mb-2 flex items-center gap-2 text-sm font-medium text-foreground">
                <KeyRound className="h-4 w-4 text-primary" /> Class join code
              </label>
              <div className="flex flex-col gap-3 sm:flex-row">
                <Input
                  id="profile-join-code"
                  value={joinCode}
                  onChange={(event) => setJoinCode(event.target.value.toUpperCase())}
                  placeholder="e.g. 8F2KQ9XA"
                  autoCapitalize="characters"
                  className="font-mono"
                  required
                />
                <Button type="submit" disabled={joinRequestLoading || !joinCode.trim()}>
                  {joinRequestLoading ? "Sending…" : "Request to join"}
                </Button>
              </div>
              {joinRequestError && <p className="mt-3 text-sm text-destructive">{joinRequestError}</p>}
            </form>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="page-shell text-foreground">
      <div className="max-w-6xl mx-auto">
        <div className="flex justify-between items-center mb-8">
          <div>
            <h1 className="page-title">Profile</h1>
            <p className="page-subtitle">Your details and your parents’ contacts. Your school sets your roll number and class.</p>
          </div>
          <button
            onClick={() => setIsEditing(!isEditing)}
            className="inline-flex h-10 items-center gap-2 rounded-md bg-primary px-4 text-sm font-semibold text-primary-foreground transition-colors hover:bg-[var(--brand-hover)]"
          >
            {isEditing ? (
              <X className="w-4 h-4" />
            ) : (
              <Edit2 className="w-4 h-4" />
            )}
            {isEditing ? "Cancel" : "Edit profile"}
          </button>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Personal Information */}
          <div className="lg:col-span-2 bg-card border border-border rounded-xl p-6">
            <h2 className="text-xl font-semibold mb-4 flex items-center gap-2">
              <User className="w-5 h-5 text-primary" />
              Personal Information
            </h2>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-sm text-muted-foreground">Full Name</label>
                <input
                  type="text"
                  value={formData.name}
                  onKeyDown={blockNonAlpha}
                  onChange={(e) =>
                    setFormData({ ...formData, name: sanitizeAlpha(e.target.value) })
                  }
                  disabled={!isEditing}
                  className={`w-full mt-1 bg-card border rounded-lg px-3 py-2 disabled:opacity-50 ${isEditing && (touched || formData.name) && fieldErrors.name ? "border-destructive" : "border-zinc-800"}`}
                />
                {isEditing && (touched || formData.name) && fieldErrors.name && (
                  <p className="text-xs text-destructive mt-1">{fieldErrors.name}</p>
                )}
              </div>
              <div>
                <label className="text-sm text-muted-foreground">Email</label>
                <input
                  type="email"
                  value={formData.email}
                  onChange={(e) =>
                    setFormData({ ...formData, email: e.target.value })
                  }
                  disabled={!isEditing}
                  className={`w-full mt-1 bg-card border rounded-lg px-3 py-2 disabled:opacity-50 ${isEditing && (touched || formData.email) && fieldErrors.email ? "border-destructive" : "border-zinc-800"}`}
                />
                {isEditing && (touched || formData.email) && fieldErrors.email && (
                  <p className="text-xs text-destructive mt-1">{fieldErrors.email}</p>
                )}
              </div>
              <div>
                <label className="text-sm text-muted-foreground">Phone Number</label>
                <input
                  type="tel"
                  value={formData.phoneNo}
                  onKeyDown={blockNonPhone}
                  onChange={(e) =>
                    setFormData({ ...formData, phoneNo: sanitizePhoneNo(e.target.value) })
                  }
                  disabled={!isEditing}
                  className={`w-full mt-1 bg-card border rounded-lg px-3 py-2 disabled:opacity-50 ${isEditing && (touched || formData.phoneNo) && fieldErrors.phoneNo ? "border-destructive" : "border-zinc-800"}`}
                />
                {isEditing && (touched || formData.phoneNo) && fieldErrors.phoneNo && (
                  <p className="text-xs text-destructive mt-1">{fieldErrors.phoneNo}</p>
                )}
              </div>
              <div className="md:col-span-2">
                <IndiaStateCitySelect
                  selectedState={formData.state}
                  selectedCity={formData.city}
                  onStateChange={(state) => setFormData((prev) => ({ ...prev, state }))}
                  onCityChange={(city) => setFormData((prev) => ({ ...prev, city }))}
                  disabled={!isEditing}
                  stateClassName="bg-card border-border text-foreground"
                  cityClassName="bg-card border-border text-foreground"
                />
              </div>
              <div>
                <label className="text-sm text-muted-foreground">Country</label>
                <input
                  type="text"
                  value={formData.country}
                  onChange={(e) =>
                    setFormData({ ...formData, country: e.target.value })
                  }
                  disabled={!isEditing}
                  className="w-full mt-1 bg-card border border-border rounded-lg px-3 py-2 disabled:opacity-50"
                />
              </div>
            </div>
          </div>

          {/* Student Specific Info */}
          <div className="bg-card border border-border rounded-xl p-6">
            <h2 className="text-xl font-semibold mb-4 flex items-center gap-2">
              <BookOpen className="w-5 h-5 text-primary" />
              Student Details
            </h2>
            <div className="space-y-4">
              <div>
                <div className="flex items-center justify-between">
                  <label className="text-sm text-muted-foreground">Roll Number</label>
                  <span className="rounded-sm bg-muted px-2 py-0.5 text-xs font-semibold text-muted-foreground">
                    Set by your school
                  </span>
                </div>
                <input
                  type="text"
                  value={formData.rollNo}
                  disabled
                  readOnly
                  className="w-full mt-1 bg-muted border border-border rounded-lg px-3 py-2 text-muted-foreground font-mono cursor-not-allowed opacity-90"
                />
                <p className="text-xs text-muted-foreground mt-1">
                  Assigned by school administration upon enrollment approval. Cannot be changed.
                </p>
              </div>
              <div>
                <label className="text-sm text-muted-foreground">Date of Birth</label>
                <input
                  type="date"
                  value={formData.dob}
                  onChange={(e) =>
                    setFormData({ ...formData, dob: e.target.value })
                  }
                  disabled={!isEditing}
                  className="w-full mt-1 bg-card border border-border rounded-lg px-3 py-2 disabled:opacity-50"
                />
              </div>
              <div>
                <label className="text-sm text-muted-foreground">Class (Read-only)</label>
                <input
                  type="text"
                  value={formData.class}
                  disabled
                  readOnly
                  className="w-full mt-1 bg-muted border border-border rounded-lg px-3 py-2 text-muted-foreground cursor-not-allowed opacity-75"
                />
              </div>
            </div>
          </div>

          {/* Parent & Guardian Information */}
          <div className="lg:col-span-3 bg-card border border-border rounded-xl p-6 space-y-6">
            <h2 className="text-xl font-semibold flex items-center gap-2">
              <Mail className="w-5 h-5 text-primary" />
              Parent & Guardian Information
            </h2>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {/* Father Details */}
              <div className="p-4 rounded-xl bg-muted border border-border space-y-3">
                <h3 className="text-sm font-semibold text-foreground">
                  Father&apos;s details
                </h3>
                <div>
                  <label className="text-xs text-muted-foreground">Father&apos;s Name</label>
                  <input
                    type="text"
                    value={formData.fatherName}
                    onKeyDown={blockNonAlpha}
                    onChange={(e) =>
                      setFormData({ ...formData, fatherName: sanitizeAlpha(e.target.value) })
                    }
                    disabled={!isEditing}
                    placeholder="e.g. John Doe"
                    className={`w-full mt-1 bg-card border rounded-lg px-3 py-1.5 text-sm disabled:opacity-50 ${isEditing && fieldErrors.fatherName ? "border-destructive" : "border-zinc-800"}`}
                  />
                  {isEditing && fieldErrors.fatherName && (
                    <p className="text-xs text-destructive mt-1">{fieldErrors.fatherName}</p>
                  )}
                </div>
                <div>
                  <label className="text-xs text-muted-foreground">Father&apos;s Email</label>
                  <input
                    type="email"
                    value={formData.fatherEmail}
                    onChange={(e) =>
                      setFormData({ ...formData, fatherEmail: e.target.value })
                    }
                    disabled={!isEditing}
                    placeholder="father@example.com"
                    className={`w-full mt-1 bg-card border rounded-lg px-3 py-1.5 text-sm disabled:opacity-50 ${isEditing && fieldErrors.fatherEmail ? "border-destructive" : "border-zinc-800"}`}
                  />
                  {isEditing && fieldErrors.fatherEmail && (
                    <p className="text-xs text-destructive mt-1">{fieldErrors.fatherEmail}</p>
                  )}
                </div>
                <div>
                  <label className="text-xs text-muted-foreground">Father&apos;s Phone Number</label>
                  <input
                    type="tel"
                    value={formData.fatherPhoneNo}
                    onKeyDown={blockNonPhone}
                    onChange={(e) =>
                      setFormData({ ...formData, fatherPhoneNo: sanitizePhoneNo(e.target.value) })
                    }
                    disabled={!isEditing}
                    placeholder="+1 234 567 890"
                    className={`w-full mt-1 bg-card border rounded-lg px-3 py-1.5 text-sm disabled:opacity-50 ${isEditing && fieldErrors.fatherPhoneNo ? "border-destructive" : "border-zinc-800"}`}
                  />
                  {isEditing && fieldErrors.fatherPhoneNo && (
                    <p className="text-xs text-destructive mt-1">{fieldErrors.fatherPhoneNo}</p>
                  )}
                </div>
              </div>

              {/* Mother Details */}
              <div className="p-4 rounded-xl bg-muted border border-border space-y-3">
                <h3 className="text-sm font-semibold text-foreground">
                  Mother&apos;s details
                </h3>
                <div>
                  <label className="text-xs text-muted-foreground">Mother&apos;s Name</label>
                  <input
                    type="text"
                    value={formData.motherName}
                    onKeyDown={blockNonAlpha}
                    onChange={(e) =>
                      setFormData({ ...formData, motherName: sanitizeAlpha(e.target.value) })
                    }
                    disabled={!isEditing}
                    placeholder="e.g. Jane Doe"
                    className={`w-full mt-1 bg-card border rounded-lg px-3 py-1.5 text-sm disabled:opacity-50 ${isEditing && fieldErrors.motherName ? "border-destructive" : "border-zinc-800"}`}
                  />
                  {isEditing && fieldErrors.motherName && (
                    <p className="text-xs text-destructive mt-1">{fieldErrors.motherName}</p>
                  )}
                </div>
                <div>
                  <label className="text-xs text-muted-foreground">Mother&apos;s Email</label>
                  <input
                    type="email"
                    value={formData.motherEmail}
                    onChange={(e) =>
                      setFormData({ ...formData, motherEmail: e.target.value })
                    }
                    disabled={!isEditing}
                    placeholder="mother@example.com"
                    className={`w-full mt-1 bg-card border rounded-lg px-3 py-1.5 text-sm disabled:opacity-50 ${isEditing && fieldErrors.motherEmail ? "border-destructive" : "border-zinc-800"}`}
                  />
                  {isEditing && fieldErrors.motherEmail && (
                    <p className="text-xs text-destructive mt-1">{fieldErrors.motherEmail}</p>
                  )}
                </div>
                <div>
                  <label className="text-xs text-muted-foreground">Mother&apos;s Phone Number</label>
                  <input
                    type="tel"
                    value={formData.motherPhoneNo}
                    onKeyDown={blockNonPhone}
                    onChange={(e) =>
                      setFormData({ ...formData, motherPhoneNo: sanitizePhoneNo(e.target.value) })
                    }
                    disabled={!isEditing}
                    placeholder="+1 234 567 890"
                    className={`w-full mt-1 bg-card border rounded-lg px-3 py-1.5 text-sm disabled:opacity-50 ${isEditing && fieldErrors.motherPhoneNo ? "border-destructive" : "border-zinc-800"}`}
                  />
                  {isEditing && fieldErrors.motherPhoneNo && (
                    <p className="text-xs text-destructive mt-1">{fieldErrors.motherPhoneNo}</p>
                  )}
                </div>
              </div>

              {/* Guardian Details */}
              <div className="p-4 rounded-xl bg-muted border border-border space-y-3">
                <h3 className="text-sm font-semibold text-foreground">
                  Guardian details (optional)
                </h3>
                <div>
                  <label className="text-xs text-muted-foreground">Guardian Name</label>
                  <input
                    type="text"
                    value={formData.guardianName}
                    onKeyDown={blockNonAlpha}
                    onChange={(e) =>
                      setFormData({ ...formData, guardianName: sanitizeAlpha(e.target.value) })
                    }
                    disabled={!isEditing}
                    placeholder="e.g. Robert Smith"
                    className={`w-full mt-1 bg-card border rounded-lg px-3 py-1.5 text-sm disabled:opacity-50 ${isEditing && fieldErrors.guardianName ? "border-destructive" : "border-zinc-800"}`}
                  />
                  {isEditing && fieldErrors.guardianName && (
                    <p className="text-xs text-destructive mt-1">{fieldErrors.guardianName}</p>
                  )}
                </div>
                <div>
                  <label className="text-xs text-muted-foreground">Relation to Student</label>
                  <input
                    type="text"
                    value={formData.guardianRelation}
                    onChange={(e) =>
                      setFormData({
                        ...formData,
                        guardianRelation: e.target.value,
                      })
                    }
                    disabled={!isEditing}
                    placeholder="e.g. Uncle / Grandparent"
                    className="w-full mt-1 bg-card border border-border rounded-lg px-3 py-1.5 text-sm disabled:opacity-50"
                  />
                </div>
                <div>
                  <label className="text-xs text-muted-foreground">Guardian Email</label>
                  <input
                    type="email"
                    value={formData.guardianEmail}
                    onChange={(e) =>
                      setFormData({ ...formData, guardianEmail: e.target.value })
                    }
                    disabled={!isEditing}
                    placeholder="guardian@example.com"
                    className={`w-full mt-1 bg-card border rounded-lg px-3 py-1.5 text-sm disabled:opacity-50 ${isEditing && fieldErrors.guardianEmail ? "border-destructive" : "border-zinc-800"}`}
                  />
                  {isEditing && fieldErrors.guardianEmail && (
                    <p className="text-xs text-destructive mt-1">{fieldErrors.guardianEmail}</p>
                  )}
                </div>
                <div>
                  <label className="text-xs text-muted-foreground">Guardian Phone Number</label>
                  <input
                    type="tel"
                    value={formData.guardianPhoneNo}
                    onKeyDown={blockNonPhone}
                    onChange={(e) =>
                      setFormData({
                        ...formData,
                        guardianPhoneNo: sanitizePhoneNo(e.target.value),
                      })
                    }
                    disabled={!isEditing}
                    placeholder="+1 234 567 890"
                    className={`w-full mt-1 bg-card border rounded-lg px-3 py-1.5 text-sm disabled:opacity-50 ${isEditing && fieldErrors.guardianPhoneNo ? "border-destructive" : "border-zinc-800"}`}
                  />
                  {isEditing && fieldErrors.guardianPhoneNo && (
                    <p className="text-xs text-destructive mt-1">{fieldErrors.guardianPhoneNo}</p>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>

        {isEditing && (
          <div className="mt-6 flex justify-end">
            <button
              onClick={handleSave}
              className="flex items-center gap-2 px-6 py-3 bg-success text-success-foreground hover:bg-success/90 rounded-lg transition-colors"
            >
              <Save className="w-4 h-4" />
              Save Changes
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
