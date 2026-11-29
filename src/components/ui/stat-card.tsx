import * as React from "react";
import { cn } from "@/lib/utils";
import { ArrowDown, ArrowUp, type LucideIcon } from "lucide-react";

interface StatCardProps extends React.HTMLAttributes<HTMLDivElement> {
  /** Title label */
  label: string;
  /** Main stat value */
  value: string | number;
  /** Optional description or change indicator */
  description?: string;
  /** Lucide icon component */
  icon?: LucideIcon;
  /** Trend direction for styling */
  trend?: "up" | "down" | "neutral";
}

/** A labelled figure. Label first, number second, like a row in a register. */
export function StatCard({
  label,
  value,
  description,
  icon: Icon,
  trend,
  className,
  ...props
}: StatCardProps) {
  return (
    <div className={cn("glass-card p-4 md:p-5", className)} {...props}>
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm text-muted-foreground">{label}</p>
        {Icon && <Icon className="h-4 w-4 text-muted-foreground" aria-hidden="true" />}
      </div>
      <p className="mt-1.5 text-2xl font-semibold tabular-nums text-foreground" data-numeric>
        {value}
      </p>
      {description && (
        <p
          className={cn(
            "mt-1 flex items-center gap-1 text-[0.8125rem]",
            trend === "up" && "text-success",
            trend === "down" && "text-destructive",
            (!trend || trend === "neutral") && "text-muted-foreground",
          )}
        >
          {trend === "up" && <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />}
          {trend === "down" && <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />}
          {description}
        </p>
      )}
    </div>
  );
}
