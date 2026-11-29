"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useTheme } from "next-themes";
import {
  LayoutDashboard,
  User,
  School,
  GraduationCap,
  BookOpen,
  ClipboardList,
  Plus,
  LogOut,
  ChevronLeft,
  ChevronRight,
  Users,
  UserCheck,
  Building2,
  Search,
  Sun,
  Moon,
  MessageSquare,
  Award,
  BarChart3,
  type LucideIcon,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuthStore, useSchoolStore } from "@/stores";
import type { UserRole } from "@/types/user";
import { useAbility, type AppAction, type AppSubject } from "@/lib/casl";

/* ─── Nav item config per role ─── */

interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  /** Match paths starting with this prefix */
  matchPrefix?: string;
  action?: AppAction;
  subject?: AppSubject;
}

const navItemsByRole: Record<UserRole, NavItem[]> = {
  STUDENT: [
    { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
    { label: "Take Exam", href: "/exams", icon: Search, matchPrefix: "/exams" },
    { label: "My Assessments", href: "/student/exams", icon: ClipboardList },
    { label: "Results & Scores", href: "/student/exams?tab=results", icon: Award },
    { label: "My Analytics", href: "/student/analytics", icon: BarChart3, matchPrefix: "/student/analytics" },
    { label: "My Class", href: "/student/class", icon: GraduationCap, matchPrefix: "/student/class" },
    { label: "Classmates", href: "/students", icon: Users, matchPrefix: "/students" },
    { label: "Teachers", href: "/teachers", icon: BookOpen, matchPrefix: "/teachers" },
    { label: "My School", href: "/student/school", icon: School, matchPrefix: "/student/school" },
    { label: "My Profile", href: "/student/profile", icon: User, matchPrefix: "/student/profile" },
    { label: "Chat Support", href: "/chat", icon: MessageSquare, matchPrefix: "/chat" },
  ],
  TEACHER: [
    { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
    { label: "Create Exam", href: "/teacher/exams/create", icon: Plus, matchPrefix: "/teacher/exams/create" },
    { label: "My Exams", href: "/teacher/exams", icon: ClipboardList },
    { label: "Exam Results", href: "/teacher/exams?tab=results", icon: Award },
    { label: "Analytics", href: "/teacher/analytics", icon: BarChart3, matchPrefix: "/teacher/analytics" },
    { label: "Student Requests", href: "/teacher/requests?tab=students", icon: UserCheck, matchPrefix: "/teacher/requests" },
    { label: "My Classes", href: "/teacher/classes", icon: GraduationCap, matchPrefix: "/teacher/classes" },
    { label: "Students", href: "/students", icon: Users, matchPrefix: "/students" },
    { label: "Teachers", href: "/teachers", icon: BookOpen, matchPrefix: "/teachers" },
    { label: "School", href: "/teacher/school", icon: Building2, matchPrefix: "/teacher/school" },
    { label: "Join a School", href: "/teacher/school/join", icon: School, matchPrefix: "/teacher/school/join" },
    { label: "Browse Exams", href: "/exams", icon: Search, matchPrefix: "/exams" },
    { label: "My Profile", href: "/teacher/profile", icon: User, matchPrefix: "/teacher/profile" },
    { label: "Chat Support", href: "/chat", icon: MessageSquare, matchPrefix: "/chat" },
  ],
  PRINCIPAL: [
    { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
    { label: "Create Exam", href: "/teacher/exams/create", icon: Plus, matchPrefix: "/teacher/exams/create" },
    { label: "Exams & Tests", href: "/teacher/exams", icon: ClipboardList },
    { label: "Results & Leaderboards", href: "/teacher/exams?tab=results", icon: Award },
    { label: "Analytics", href: "/teacher/analytics", icon: BarChart3, matchPrefix: "/teacher/analytics" },
    { label: "Requests & Approvals", href: "/principal/teacher-requests", icon: UserCheck, matchPrefix: "/principal/teacher-requests" },
    { label: "Classes & Rosters", href: "/principal/school/classes", icon: GraduationCap, matchPrefix: "/principal/school/classes" },
    { label: "Students", href: "/students", icon: Users, matchPrefix: "/students" },
    { label: "Teachers", href: "/teachers", icon: BookOpen, matchPrefix: "/teachers" },
    { label: "My School", href: "/principal/school", icon: Building2, matchPrefix: "/principal/school" },
    { label: "Browse Exams", href: "/exams", icon: Search, matchPrefix: "/exams" },
    { label: "My Profile", href: "/principal/profile", icon: User, matchPrefix: "/principal/profile" },
    { label: "Chat Support", href: "/chat", icon: MessageSquare, matchPrefix: "/chat" },
  ],
  ADMIN: [
    { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
    { label: "Schools", href: "/schools", icon: School, matchPrefix: "/schools" },
    { label: "Teachers", href: "/teachers", icon: BookOpen, matchPrefix: "/teachers" },
    { label: "Students", href: "/students", icon: Users, matchPrefix: "/students" },
    { label: "Browse Exams", href: "/exams", icon: Search, matchPrefix: "/exams" },
    { label: "Profile", href: "/profile", icon: User, matchPrefix: "/profile" },
    { label: "Chat Support", href: "/chat", icon: MessageSquare, matchPrefix: "/chat" },
  ],
};

/* ─── Role badge colors — light/dark compatible ─── */
const roleBadgeColors: Record<UserRole, string> = {
  PRINCIPAL: "border-violet-200 bg-violet-50 text-violet-700 dark:border-violet-800 dark:bg-violet-950/50 dark:text-violet-300",
  TEACHER: "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300",
  STUDENT: "border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-800 dark:bg-blue-950/50 dark:text-blue-300",
  ADMIN: "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-300",
};

const roleDotColors: Record<UserRole, string> = {
  PRINCIPAL: "bg-violet-500",
  TEACHER: "bg-emerald-500",
  STUDENT: "bg-blue-500",
  ADMIN: "bg-amber-500",
};

/* ─── Sidebar component ─── */

interface AppSidebarProps {
  collapsed: boolean;
  setCollapsed: (collapsed: boolean | ((prev: boolean) => boolean)) => void;
}

export function AppSidebar({ collapsed, setCollapsed }: AppSidebarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);
  
  // Theme handling
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = React.useState(false);

  React.useEffect(() => {
    setMounted(true);
  }, []);

  // Check if we are in exam attempt view to hide sidebar
  const isExamAttempt = pathname.includes("/attempt");

  const inferredRole: UserRole | null = pathname.startsWith("/principal")
    ? "PRINCIPAL"
    : pathname.startsWith("/teacher")
      ? "TEACHER"
      : pathname.startsWith("/student")
        ? "STUDENT"
        : null;

  const roleRaw = user?.role ?? inferredRole;
  const school = useSchoolStore((s) => s.school);
  const role: UserRole | null = roleRaw ? (roleRaw.toUpperCase() as UserRole) : null;
  const ability = useAbility();
  
  if (!role || isExamAttempt) return null;

  const rawNavItems = navItemsByRole[role] ?? [];
  const navItems = rawNavItems.filter((item) => {
    if (item.action && item.subject && !ability.can(item.action, item.subject)) {
      return false;
    }
    if (role === "TEACHER") {
      if (school && item.href === "/teacher/school/join") return false;
      if (!school && item.href === "/teacher/school") return false;
    }
    return true;
  });

  const handleLogout = async () => {
    await logout();
    router.push("/login");
  };

  const isActive = (item: NavItem) => {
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
  };

  return (
    <>
      {/* ─── Desktop Sidebar ─── */}
      <aside
        className={cn(
          "glass-nav fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-border transition-[width] duration-200 ease-out md:flex",
          collapsed ? "w-[68px]" : "w-[240px]",
        )}
      >
        {/* Logo / Brand */}
        <div className="flex h-14 items-center gap-3 border-b border-border px-4">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-sm font-bold text-white shadow-sm">
            EA
          </div>
          {!collapsed && (
            <span className="text-sm font-semibold text-foreground animate-fade-in">
              Exam Arena
            </span>
          )}
        </div>

        {/* Role Badge */}
        <div className="px-3 pt-4 pb-2">
          {!collapsed ? (
            <span
              className={cn(
                "inline-flex rounded-full border px-3 py-1 text-[10px] font-semibold uppercase tracking-widest",
                roleBadgeColors[role],
              )}
            >
              {role}
            </span>
          ) : (
            <div className={cn("mx-auto h-2 w-2 rounded-full", roleDotColors[role])} />
          )}
        </div>

        {/* Nav Items */}
        <nav className="flex-1 space-y-0.5 px-3 py-2 overflow-y-auto">
          {navItems.map((item) => {
            const active = isActive(item);
            return (
              <Link
                key={item.href}
                href={item.href}
                title={collapsed ? item.label : undefined}
                className={cn(
                  "group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors duration-150",
                  active
                    ? "bg-indigo-50 text-indigo-600 dark:bg-indigo-950/40 dark:text-indigo-400 shadow-sm"
                    : "text-muted-foreground hover:bg-accent hover:text-accent-foreground",
                  collapsed && "justify-center px-2",
                )}
              >
                <item.icon
                  className={cn(
                    "h-[18px] w-[18px] shrink-0 transition-colors",
                    active
                      ? "text-indigo-600 dark:text-indigo-400"
                      : "text-muted-foreground group-hover:text-foreground",
                  )}
                />
                {!collapsed && (
                  <span className="animate-fade-in">{item.label}</span>
                )}
                {/* Active indicator */}
                {active && !collapsed && (
                  <div className="ml-auto h-1.5 w-1.5 rounded-full bg-indigo-500" />
                )}
              </Link>
            );
          })}
        </nav>

        {/* Bottom section */}
        <div className="border-t border-border p-3 space-y-1.5">
          {/* User info */}
          {!collapsed && user && (
            <div className="rounded-xl bg-muted px-3 py-2.5 animate-fade-in">
              <p className="truncate text-sm font-medium text-foreground">
                {user.name}
              </p>
              <p className="truncate text-xs text-muted-foreground">
                {user.email}
              </p>
            </div>
          )}

          {/* Theme Toggle */}
          {mounted && (
            <button
              type="button"
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
              title={collapsed ? (theme === "dark" ? "Light Mode" : "Dark Mode") : undefined}
              aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
              className={cn(
                "flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-muted-foreground transition-colors duration-150 hover:bg-accent hover:text-accent-foreground",
                collapsed && "justify-center px-2",
              )}
            >
              {theme === "dark" ? (
                <Sun className="h-[18px] w-[18px] shrink-0" aria-hidden="true" />
              ) : (
                <Moon className="h-[18px] w-[18px] shrink-0" aria-hidden="true" />
              )}
              {!collapsed && <span>{theme === "dark" ? "Light Mode" : "Dark Mode"}</span>}
            </button>
          )}

          {/* Logout */}
          <button
            type="button"
            onClick={handleLogout}
            title={collapsed ? "Logout" : undefined}
            aria-label="Logout"
            className={cn(
              "flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-red-600 dark:text-red-400 transition-colors duration-150 hover:bg-red-50 dark:hover:bg-red-950/30",
              collapsed && "justify-center px-2",
            )}
          >
            <LogOut className="h-[18px] w-[18px] shrink-0" aria-hidden="true" />
            {!collapsed && <span>Logout</span>}
          </button>

          {/* Collapse toggle */}
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="flex w-full items-center justify-center rounded-xl py-1.5 text-[var(--text-dimmed)] transition-colors hover:bg-[var(--surface-2)] hover:text-[var(--text-primary)]"
          >
            {collapsed ? (
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            ) : (
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
        </div>
      </aside>

      {/* ─── Mobile Bottom Tab Bar ─── */}
      <nav className="glass-nav fixed inset-x-0 bottom-0 z-30 flex border-t border-border md:hidden">
        {navItems.slice(0, 5).map((item) => {
          const active = isActive(item);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex flex-1 flex-col items-center gap-0.5 py-2 text-[10px] font-medium transition-colors",
                active ? "text-indigo-600 dark:text-indigo-400" : "text-muted-foreground",
              )}
            >
              <item.icon className="h-5 w-5" />
              {item.label}
            </Link>
          );
        })}
      </nav>
    </>
  );
}

/* ─── Layout wrapper that adds sidebar spacing ─── */

export function SidebarLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isExamAttempt = pathname.includes("/attempt");
  const [collapsed, setCollapsed] = useState(false);

  // Sync collapsed state from localStorage on mount
  React.useEffect(() => {
    const saved = localStorage.getItem("sidebar-collapsed");
    if (saved === "true") {
      setCollapsed(true);
    }
  }, []);

  const handleSetCollapsed = (val: boolean | ((prev: boolean) => boolean)) => {
    setCollapsed((prev) => {
      const next = typeof val === "function" ? val(prev) : val;
      localStorage.setItem("sidebar-collapsed", String(next));
      return next;
    });
  };

  return (
    <div className="flex min-h-screen">
      <React.Suspense fallback={null}>
        <AppSidebar collapsed={collapsed} setCollapsed={handleSetCollapsed} />
      </React.Suspense>
      {/* Main content area — offset by sidebar width unless in exam attempt view */}
      <main
        className={cn(
          "flex-1 transition-[margin-left] duration-200 ease-out",
          !isExamAttempt && (collapsed ? "md:ml-[68px]" : "md:ml-[240px]"),
          "pb-16 md:pb-0"
        )}
      >
        {children}
      </main>
    </div>
  );
}
