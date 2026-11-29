import {
  LayoutDashboard,
  User,
  School,
  GraduationCap,
  BookOpen,
  ClipboardList,
  Plus,
  Users,
  UserCheck,
  Building2,
  Search,
  MessageSquare,
  Award,
  BarChart3,
  type LucideIcon,
} from "lucide-react";
import type { UserRole } from "@/types/user";
import type { AppAction, AppSubject } from "@/lib/casl";

export type NavGroup = "work" | "people" | "account";

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  group: NavGroup;
  /** Match paths starting with this prefix */
  matchPrefix?: string;
  action?: AppAction;
  subject?: AppSubject;
}

export const navGroupLabels: Record<NavGroup, string | null> = {
  work: null,
  people: "School",
  account: "You",
};

export const navItemsByRole: Record<UserRole, NavItem[]> = {
  STUDENT: [
    { label: "Home", href: "/dashboard", icon: LayoutDashboard, group: "work" },
    { label: "My exams", href: "/student/exams", icon: ClipboardList, group: "work" },
    { label: "Results", href: "/student/exams?tab=results", icon: Award, group: "work" },
    { label: "Find an exam", href: "/exams", icon: Search, matchPrefix: "/exams", group: "work" },
    { label: "Progress", href: "/student/analytics", icon: BarChart3, matchPrefix: "/student/analytics", group: "work" },
    { label: "My class", href: "/student/class", icon: GraduationCap, matchPrefix: "/student/class", group: "people" },
    { label: "Classmates", href: "/students", icon: Users, matchPrefix: "/students", group: "people" },
    { label: "Teachers", href: "/teachers", icon: BookOpen, matchPrefix: "/teachers", group: "people" },
    { label: "My school", href: "/student/school", icon: School, matchPrefix: "/student/school", group: "people" },
    { label: "Profile", href: "/student/profile", icon: User, matchPrefix: "/student/profile", group: "account" },
    { label: "Messages", href: "/chat", icon: MessageSquare, matchPrefix: "/chat", group: "account" },
  ],
  TEACHER: [
    { label: "Home", href: "/dashboard", icon: LayoutDashboard, group: "work" },
    { label: "Exams", href: "/teacher/exams", icon: ClipboardList, group: "work" },
    { label: "New exam", href: "/teacher/exams/create", icon: Plus, matchPrefix: "/teacher/exams/create", group: "work" },
    { label: "Results", href: "/teacher/exams?tab=results", icon: Award, group: "work" },
    { label: "Analytics", href: "/teacher/analytics", icon: BarChart3, matchPrefix: "/teacher/analytics", group: "work" },
    { label: "Join requests", href: "/teacher/requests?tab=students", icon: UserCheck, matchPrefix: "/teacher/requests", group: "work" },
    { label: "Classes", href: "/teacher/classes", icon: GraduationCap, matchPrefix: "/teacher/classes", group: "people" },
    { label: "Students", href: "/students", icon: Users, matchPrefix: "/students", group: "people" },
    { label: "Teachers", href: "/teachers", icon: BookOpen, matchPrefix: "/teachers", group: "people" },
    { label: "School", href: "/teacher/school", icon: Building2, matchPrefix: "/teacher/school", group: "people" },
    { label: "Join a school", href: "/teacher/school/join", icon: School, matchPrefix: "/teacher/school/join", group: "people" },
    { label: "All exams", href: "/exams", icon: Search, matchPrefix: "/exams", group: "people" },
    { label: "Profile", href: "/teacher/profile", icon: User, matchPrefix: "/teacher/profile", group: "account" },
    { label: "Messages", href: "/chat", icon: MessageSquare, matchPrefix: "/chat", group: "account" },
  ],
  PRINCIPAL: [
    { label: "Home", href: "/dashboard", icon: LayoutDashboard, group: "work" },
    { label: "Exams", href: "/teacher/exams", icon: ClipboardList, group: "work" },
    { label: "New exam", href: "/teacher/exams/create", icon: Plus, matchPrefix: "/teacher/exams/create", group: "work" },
    { label: "Results", href: "/teacher/exams?tab=results", icon: Award, group: "work" },
    { label: "Analytics", href: "/teacher/analytics", icon: BarChart3, matchPrefix: "/teacher/analytics", group: "work" },
    { label: "Approvals", href: "/principal/teacher-requests", icon: UserCheck, matchPrefix: "/principal/teacher-requests", group: "work" },
    { label: "Classes", href: "/principal/school/classes", icon: GraduationCap, matchPrefix: "/principal/school/classes", group: "people" },
    { label: "Students", href: "/students", icon: Users, matchPrefix: "/students", group: "people" },
    { label: "Teachers", href: "/teachers", icon: BookOpen, matchPrefix: "/teachers", group: "people" },
    { label: "School", href: "/principal/school", icon: Building2, matchPrefix: "/principal/school", group: "people" },
    { label: "All exams", href: "/exams", icon: Search, matchPrefix: "/exams", group: "people" },
    { label: "Profile", href: "/principal/profile", icon: User, matchPrefix: "/principal/profile", group: "account" },
    { label: "Messages", href: "/chat", icon: MessageSquare, matchPrefix: "/chat", group: "account" },
  ],
  ADMIN: [
    { label: "Home", href: "/dashboard", icon: LayoutDashboard, group: "work" },
    { label: "Schools", href: "/schools", icon: School, matchPrefix: "/schools", group: "work" },
    { label: "Teachers", href: "/teachers", icon: BookOpen, matchPrefix: "/teachers", group: "people" },
    { label: "Students", href: "/students", icon: Users, matchPrefix: "/students", group: "people" },
    { label: "All exams", href: "/exams", icon: Search, matchPrefix: "/exams", group: "people" },
    { label: "Profile", href: "/profile", icon: User, matchPrefix: "/profile", group: "account" },
    { label: "Messages", href: "/chat", icon: MessageSquare, matchPrefix: "/chat", group: "account" },
  ],
};

export const roleLabels: Record<UserRole, string> = {
  STUDENT: "Student",
  TEACHER: "Teacher",
  PRINCIPAL: "Principal",
  ADMIN: "Administrator",
};

type Params = URLSearchParams | { get(key: string): string | null };

/**
 * Whether a nav item matches the current path and query string. Pass the
 * sibling items so that only the most specific match is active
 * (/principal/school/classes highlights "Classes", not also "School").
 */
export function isNavItemActive(item: NavItem, pathname: string, searchParams: Params, siblings?: NavItem[]): boolean {
  if (!matches(item, pathname, searchParams)) return false;
  if (!siblings) return true;
  const len = (i: NavItem) => (i.matchPrefix ?? i.href.split("?")[0]).length;
  return !siblings.some((o) => o !== item && len(o) > len(item) && matches(o, pathname, searchParams));
}

function matches(item: NavItem, pathname: string, searchParams: Params): boolean {
  if (item.href.includes("?")) {
    const [itemPath, itemQuery] = item.href.split("?");
    if (pathname !== itemPath) return false;
    const itemParams = new URLSearchParams(itemQuery);
    for (const [key, val] of itemParams.entries()) {
      if (searchParams.get(key) !== val) return false;
    }
    return true;
  }

  const currentTab = searchParams.get("tab");
  if (currentTab && (pathname === item.href || (item.matchPrefix && pathname.startsWith(item.matchPrefix)))) {
    return false;
  }

  if (item.matchPrefix) return pathname.startsWith(item.matchPrefix);
  return pathname === item.href;
}

export function initialsOf(name: string | undefined | null): string {
  if (!name) return "?";
  const parts = name.trim().split(/\s+/).filter((p) => !/^(dr|mr|mrs|ms)\.?$/i.test(p));
  return ((parts[0]?.[0] ?? "") + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase() || "?";
}
