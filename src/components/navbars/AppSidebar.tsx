"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { LogOut, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuthStore, useSchoolStore } from "@/stores";
import type { UserRole } from "@/types/user";
import { useAbility } from "@/lib/casl";
import { BrandMark } from "@/components/brand/BrandMark";
import { ThemeToggle } from "@/components/navbars/ThemeToggle";
import { MobileNav } from "@/components/navbars/MobileNav";
import {
  initialsOf,
  isNavItemActive,
  navGroupLabels,
  navItemsByRole,
  roleLabels,
  type NavGroup,
  type NavItem,
} from "@/components/navbars/nav-config";

interface AppSidebarProps {
  collapsed: boolean;
  setCollapsed: (collapsed: boolean | ((prev: boolean) => boolean)) => void;
}

/** Nav items for the signed-in role, filtered by permissions and school state. */
export function useRoleNav() {
  const pathname = usePathname();
  const user = useAuthStore((s) => s.user);
  const school = useSchoolStore((s) => s.school);
  const ability = useAbility();

  const inferredRole: UserRole | null = pathname.startsWith("/principal")
    ? "PRINCIPAL"
    : pathname.startsWith("/teacher")
      ? "TEACHER"
      : pathname.startsWith("/student")
        ? "STUDENT"
        : null;
  const roleRaw = user?.role ?? inferredRole;
  const role: UserRole | null = roleRaw ? (roleRaw.toUpperCase() as UserRole) : null;

  const items = (role ? navItemsByRole[role] ?? [] : []).filter((item) => {
    if (item.action && item.subject && !ability.can(item.action, item.subject)) return false;
    if (role === "TEACHER") {
      if (school && item.href === "/teacher/school/join") return false;
      if (!school && item.href === "/teacher/school") return false;
    }
    return true;
  });

  return { role, user, school, items };
}

function NavLink({ item, active, collapsed }: { item: NavItem; active: boolean; collapsed: boolean }) {
  return (
    <Link
      href={item.href}
      title={collapsed ? item.label : undefined}
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex items-center gap-3 rounded-md px-2.5 py-2 text-sm transition-colors duration-150",
        active
          ? "bg-sidebar-accent font-semibold text-sidebar-accent-foreground"
          : "text-muted-foreground hover:bg-[var(--surface-3)] hover:text-foreground",
        collapsed && "justify-center px-0",
      )}
    >
      <item.icon className="h-[18px] w-[18px] shrink-0" strokeWidth={active ? 2.25 : 1.75} aria-hidden="true" />
      {collapsed ? <span className="sr-only">{item.label}</span> : <span className="truncate">{item.label}</span>}
    </Link>
  );
}

export function AppSidebar({ collapsed, setCollapsed }: AppSidebarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();
  const logout = useAuthStore((s) => s.logout);
  const { role, user, school, items } = useRoleNav();

  // The exam attempt screen is deliberately chrome-free.
  if (!role || pathname.includes("/attempt")) return null;

  const handleLogout = async () => {
    await logout();
    router.push("/login");
  };

  const groups = (["work", "people", "account"] as NavGroup[])
    .map((g) => ({ group: g, items: items.filter((i) => i.group === g) }))
    .filter((g) => g.items.length > 0);

  return (
    <>
      <aside
        aria-label="Main navigation"
        className={cn(
          "fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-sidebar-border bg-sidebar transition-[width] duration-200 ease-[var(--ease-out)] md:flex",
          collapsed ? "w-[68px]" : "w-[248px]",
        )}
      >
        <div className={cn("flex h-16 items-center px-4", collapsed && "justify-center px-0")}>
          <BrandMark href="/dashboard" compact={collapsed} />
        </div>

        {!collapsed && (
          <div className="px-4 pb-3">
            <p className="text-[0.8125rem] font-semibold text-foreground">{roleLabels[role]}</p>
            {school?.name && <p className="truncate text-[0.8125rem] text-muted-foreground">{school.name}</p>}
          </div>
        )}

        <nav className="flex-1 overflow-y-auto px-3 pb-3">
          {groups.map(({ group, items: groupItems }, idx) => (
            <div key={group} className={cn(idx > 0 && "mt-4 border-t border-sidebar-border pt-4")}>
              {!collapsed && navGroupLabels[group] && (
                <p className="mb-1 px-2.5 text-xs font-semibold text-muted-foreground">{navGroupLabels[group]}</p>
              )}
              <ul className="space-y-0.5">
                {groupItems.map((item) => (
                  <li key={item.href}>
                    <NavLink item={item} active={isNavItemActive(item, pathname, searchParams, items)} collapsed={collapsed} />
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        <div className="space-y-1 border-t border-sidebar-border p-3">
          {user && !collapsed && (
            <div className="flex items-center gap-2.5 px-1.5 py-1.5">
              <span
                aria-hidden="true"
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[var(--surface-3)] text-xs font-semibold text-foreground"
              >
                {initialsOf(user.name)}
              </span>
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-foreground">{user.name}</p>
                <p className="truncate text-xs text-muted-foreground">{user.email}</p>
              </div>
            </div>
          )}

          <ThemeToggle collapsed={collapsed} />

          <button
            type="button"
            onClick={handleLogout}
            title={collapsed ? "Sign out" : undefined}
            aria-label="Sign out"
            className={cn(
              "flex w-full items-center gap-3 rounded-md px-2.5 py-2 text-sm text-muted-foreground transition-colors duration-150 hover:bg-[var(--surface-3)] hover:text-foreground",
              collapsed && "justify-center px-0",
            )}
          >
            <LogOut className="h-[18px] w-[18px] shrink-0" strokeWidth={1.75} aria-hidden="true" />
            {!collapsed && <span>Sign out</span>}
          </button>

          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className={cn(
              "flex w-full items-center gap-3 rounded-md px-2.5 py-2 text-sm text-muted-foreground transition-colors duration-150 hover:bg-[var(--surface-3)] hover:text-foreground",
              collapsed && "justify-center px-0",
            )}
          >
            {collapsed ? (
              <PanelLeftOpen className="h-[18px] w-[18px]" strokeWidth={1.75} aria-hidden="true" />
            ) : (
              <>
                <PanelLeftClose className="h-[18px] w-[18px]" strokeWidth={1.75} aria-hidden="true" />
                <span>Collapse</span>
              </>
            )}
          </button>
        </div>
      </aside>

      <MobileNav
        items={items}
        pathname={pathname}
        searchParams={searchParams}
        roleLabel={roleLabels[role]}
        user={user}
        onLogout={handleLogout}
      />
    </>
  );
}

/* ─── Layout wrapper that adds sidebar spacing ─── */

export function SidebarLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isExamAttempt = pathname.includes("/attempt");
  const [collapsed, setCollapsed] = useState(false);

  React.useEffect(() => {
    try {
      if (localStorage.getItem("sidebar-collapsed") === "true") setCollapsed(true);
    } catch {
      // Storage can be unavailable (private mode); the sidebar just starts open.
    }
  }, []);

  const handleSetCollapsed = (val: boolean | ((prev: boolean) => boolean)) => {
    setCollapsed((prev) => {
      const next = typeof val === "function" ? val(prev) : val;
      try {
        localStorage.setItem("sidebar-collapsed", String(next));
      } catch {
        // Non-essential preference; ignore storage failures.
      }
      return next;
    });
  };

  return (
    <div className="flex min-h-screen">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-card focus:px-3 focus:py-2 focus:text-sm focus:font-semibold focus:shadow-md"
      >
        Skip to content
      </a>
      <React.Suspense fallback={null}>
        <AppSidebar collapsed={collapsed} setCollapsed={handleSetCollapsed} />
      </React.Suspense>
      <main
        id="main"
        className={cn(
          "min-w-0 flex-1 transition-[margin-left] duration-200 ease-[var(--ease-out)]",
          !isExamAttempt && (collapsed ? "md:ml-[68px]" : "md:ml-[248px]"),
          !isExamAttempt && "pb-20 md:pb-0",
        )}
      >
        {children}
      </main>
    </div>
  );
}
