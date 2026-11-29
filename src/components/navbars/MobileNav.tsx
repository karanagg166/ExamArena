"use client";

import React from "react";
import Link from "next/link";
import { LogOut, Menu } from "lucide-react";
import { cn } from "@/lib/utils";
import type { User } from "@/types";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { ThemeToggle } from "@/components/navbars/ThemeToggle";
import { initialsOf, isNavItemActive, type NavItem } from "@/components/navbars/nav-config";

interface MobileNavProps {
  items: NavItem[];
  pathname: string;
  searchParams: { get(key: string): string | null };
  roleLabel: string;
  user: User | null;
  onLogout: () => void;
}

/**
 * Phone navigation: the four most-used destinations in a bottom bar, and
 * everything else (including theme and sign out) behind "More".
 */
export function MobileNav({ items, pathname, searchParams, roleLabel, user, onLogout }: MobileNavProps) {
  const [open, setOpen] = React.useState(false);
  const primary = items.filter((i) => i.group === "work").slice(0, 4);
  const moreActive = items.some((i) => !primary.includes(i) && isNavItemActive(i, pathname, searchParams, items));

  return (
    <>
      <nav
        aria-label="Main navigation"
        className="fixed inset-x-0 bottom-0 z-30 flex border-t border-border bg-card pb-[env(safe-area-inset-bottom)] md:hidden"
      >
        {primary.map((item) => {
          const active = isNavItemActive(item, pathname, searchParams, items);
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={cn(
                "flex min-h-14 flex-1 flex-col items-center justify-center gap-1 text-[0.6875rem] font-semibold",
                active ? "text-primary" : "text-muted-foreground",
              )}
            >
              <item.icon className="h-5 w-5" strokeWidth={active ? 2.25 : 1.75} aria-hidden="true" />
              <span className="max-w-full truncate px-1">{item.label}</span>
            </Link>
          );
        })}
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-haspopup="dialog"
          aria-expanded={open}
          className={cn(
            "flex min-h-14 flex-1 flex-col items-center justify-center gap-1 text-[0.6875rem] font-semibold",
            moreActive ? "text-primary" : "text-muted-foreground",
          )}
        >
          <Menu className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
          More
        </button>
      </nav>

      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="bottom" className="max-h-[85vh] overflow-y-auto rounded-t-lg pb-[env(safe-area-inset-bottom)]">
          <div className="border-b border-border px-5 pb-4 pt-5">
            <SheetTitle className="text-base font-semibold">Menu</SheetTitle>
            {user && (
              <div className="mt-3 flex items-center gap-3">
                <span
                  aria-hidden="true"
                  className="flex h-9 w-9 items-center justify-center rounded-full bg-muted text-xs font-semibold"
                >
                  {initialsOf(user.name)}
                </span>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-foreground">{user.name}</p>
                  <p className="truncate text-xs text-muted-foreground">{roleLabel} · {user.email}</p>
                </div>
              </div>
            )}
          </div>
          <ul className="grid grid-cols-2 gap-1 px-3 py-3">
            {items.map((item) => {
              const active = isNavItemActive(item, pathname, searchParams, items);
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    onClick={() => setOpen(false)}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      "flex min-h-11 items-center gap-2.5 rounded-md px-3 text-sm",
                      active ? "bg-accent font-semibold text-accent-foreground" : "text-foreground hover:bg-muted",
                    )}
                  >
                    <item.icon className="h-[18px] w-[18px] shrink-0 text-muted-foreground" strokeWidth={1.75} aria-hidden="true" />
                    <span className="truncate">{item.label}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
          <div className="flex gap-2 border-t border-border px-3 py-3">
            <ThemeToggle className="min-h-11 flex-1" />
            <button
              type="button"
              onClick={() => {
                setOpen(false);
                onLogout();
              }}
              className="flex min-h-11 flex-1 items-center gap-3 rounded-md px-2.5 text-sm text-muted-foreground hover:bg-muted hover:text-foreground"
            >
              <LogOut className="h-[18px] w-[18px]" strokeWidth={1.75} aria-hidden="true" />
              Sign out
            </button>
          </div>
        </SheetContent>
      </Sheet>
    </>
  );
}
