"use client";

import React from "react";
import { useTheme } from "next-themes";
import { Moon, Sun } from "lucide-react";
import { cn } from "@/lib/utils";

interface ThemeToggleProps {
  /** Icon-only, for the collapsed sidebar and compact headers. */
  collapsed?: boolean;
  className?: string;
}

/** Switches between the paper (light) and blackboard (dark) themes. */
export function ThemeToggle({ collapsed = false, className }: ThemeToggleProps) {
  const { resolvedTheme, setTheme } = useTheme();
  const [mounted, setMounted] = React.useState(false);
  React.useEffect(() => setMounted(true), []);

  const isDark = mounted && resolvedTheme === "dark";
  const label = isDark ? "Use light theme" : "Use dark theme";

  return (
    <button
      type="button"
      onClick={() => setTheme(isDark ? "light" : "dark")}
      aria-label={label}
      title={collapsed ? label : undefined}
      className={cn(
        "flex items-center gap-3 rounded-md px-2.5 py-2 text-sm text-muted-foreground transition-colors duration-150 hover:bg-[var(--surface-3)] hover:text-foreground",
        collapsed ? "justify-center px-0" : "w-full",
        className,
      )}
    >
      {isDark ? (
        <Sun className="h-[18px] w-[18px] shrink-0" strokeWidth={1.75} aria-hidden="true" />
      ) : (
        <Moon className="h-[18px] w-[18px] shrink-0" strokeWidth={1.75} aria-hidden="true" />
      )}
      {!collapsed && <span>{isDark ? "Light theme" : "Dark theme"}</span>}
    </button>
  );
}
