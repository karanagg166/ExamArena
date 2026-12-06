export type ApprovalCategory = "TEACHER_SCHOOL" | "TEACHER_CLASS" | "STUDENT_ENROLLMENT";
export type ApprovalStatusFilter = "ALL" | "PENDING" | "APPROVED" | "REJECTED";

const TAB_CATEGORIES: Record<string, ApprovalCategory> = {
  faculty: "TEACHER_SCHOOL",
  teacher: "TEACHER_SCHOOL",
  teachers: "TEACHER_SCHOOL",
  teaching: "TEACHER_CLASS",
  class: "TEACHER_CLASS",
  classes: "TEACHER_CLASS",
  student: "STUDENT_ENROLLMENT",
  students: "STUDENT_ENROLLMENT",
};

/** `?tab=` deep links (dashboard cards, notifications) to a request category. */
export function categoryFromTab(tab: string | null): ApprovalCategory | null {
  return (tab && TAB_CATEGORIES[tab]) || null;
}

/** Status filter plus a case-insensitive search across the given text fields. */
export function filterRequests<T extends { status: string }>(
  requests: T[],
  status: ApprovalStatusFilter,
  search: string,
  fields: (request: T) => Array<string | null | undefined>,
): T[] {
  const q = search.trim().toLowerCase();
  return requests.filter((request) => {
    if (status !== "ALL" && request.status !== status) return false;
    if (!q) return true;
    return fields(request).some((value) => value?.toLowerCase().includes(q));
  });
}

export function countPending(requests: Array<{ status: string }>): number {
  return requests.filter((r) => r.status === "PENDING").length;
}

/** Digits only; empty when nothing usable was typed. */
export function cleanRollNo(raw: string): string {
  return raw.trim().replace(/\D/g, "");
}
