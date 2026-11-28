import type { UserRole } from "@/types";

/** Landing page for each role after login (all of these routes exist). */
export function roleHomePath(role: string | null | undefined): string {
  switch ((role || "").toUpperCase() as UserRole) {
    case "STUDENT":
      return "/student";
    case "TEACHER":
      return "/teacher";
    case "PRINCIPAL":
      return "/principal";
    case "ADMIN":
      return "/dashboard";
    default:
      return "/";
  }
}
