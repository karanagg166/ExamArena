"use client";

import { useAuthStore } from "@/stores/useAuthStore";
import { useSchoolStore } from "@/stores";
import { RoleHome } from "@/components/dashboard/RoleHome";

export default function PrincipalDashboard() {
  const { user } = useAuthStore();
  const { school, hasFetched } = useSchoolStore();

  return (
    <RoleHome
      role="PRINCIPAL"
      name={user?.name}
      schoolName={school?.name}
      // Only nudge about joining a school once we actually know there isn't one.
      context={{ hasSchool: !hasFetched || !!school, hasStudentProfile: true }}
    />
  );
}
