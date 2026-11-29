"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/axios";
import { Spinner } from "@/components/ui/loading";
import { RoleHome } from "@/components/dashboard/RoleHome";

import { useSchoolStore } from "@/stores";

type User = {
  name: string;
  role: "STUDENT" | "TEACHER" | "PRINCIPAL" | "ADMIN";
  email: string;
};

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [hasStudentProfile, setHasStudentProfile] = useState<boolean>(false);
  const [loading, setLoading] = useState(true);
  const { school, hasFetched, fetchSchool } = useSchoolStore();

  useEffect(() => {
    if (!hasFetched) fetchSchool();
  }, [hasFetched, fetchSchool]);

  useEffect(() => {
    api
      .get("/api/v1/auth/me")
      .then((r) => {
        setUser(r.data);
        if (r.data.role === "STUDENT") {
          api
            .get("/api/v1/students/me")
            .then(() => setHasStudentProfile(true))
            .catch(() => setHasStudentProfile(false));
        }
      })
      .catch(() => router.push("/login"))
      .finally(() => setLoading(false));
  }, [router]);

  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <Spinner className="h-6 w-6" label="Loading your home page" />
      </div>
    );
  }

  const role = user?.role ?? "STUDENT";

  return (
    <RoleHome
      role={role}
      name={user?.name}
      schoolName={school?.name}
      context={{ hasSchool: !hasFetched || !!school, hasStudentProfile }}
    />
  );
}
