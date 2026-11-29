import * as React from "react";
import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

export interface SegmentedTab<T extends string> {
  value: T;
  label: string;
  count?: number;
  icon?: LucideIcon;
}

interface SegmentedTabsProps<T extends string> {
  items: SegmentedTab<T>[];
  value: T;
  onChange: (value: T) => void;
  label: string;
  className?: string;
}

/**
 * Underlined view switcher for a page (All / To take / Results...). One look
 * everywhere, so a tab never gets mistaken for a primary button.
 */
export function SegmentedTabs<T extends string>({ items, value, onChange, label, className }: SegmentedTabsProps<T>) {
  return (
    <div role="tablist" aria-label={label} className={cn("flex gap-1 overflow-x-auto border-b border-border", className)}>
      {items.map((item) => {
        const active = item.value === value;
        return (
          <button
            key={item.value}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(item.value)}
            className={cn(
              "-mb-px flex shrink-0 items-center gap-2 border-b-2 px-3 py-2.5 text-sm transition-colors duration-150 focus-visible:-outline-offset-2",
              active
                ? "border-primary font-semibold text-foreground"
                : "border-transparent text-muted-foreground hover:border-input hover:text-foreground",
            )}
          >
            {item.icon && <item.icon className="h-4 w-4" aria-hidden="true" />}
            {item.label}
            {typeof item.count === "number" && (
              <span
                className={cn(
                  "rounded-sm px-1.5 text-xs font-semibold tabular-nums",
                  active ? "bg-accent text-accent-foreground" : "bg-muted text-muted-foreground",
                )}
              >
                {item.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
