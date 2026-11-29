import type { ReactNode } from "react";
import { RoleGuard } from "@/components/auth/RoleGuard";

/**
 * Exam authoring, results and grading. Principals manage exams too (backend
 * RBAC grants PRINCIPAL exams/grading/results) and their sidebar links here,
 * so this group is wider than the teacher-only area.
 */
export default function ExamStaffLayout({ children }: { children: ReactNode }) {
  return <RoleGuard allowedRoles={["TEACHER", "PRINCIPAL", "ADMIN"]}>{children}</RoleGuard>;
}
