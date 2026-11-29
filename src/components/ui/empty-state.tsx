import * as React from "react";
import { cn } from "@/lib/utils";
import { type LucideIcon, Inbox } from "lucide-react";

interface EmptyStateProps {
  /** Lucide icon OR custom JSX */
  icon?: LucideIcon | React.ReactNode;
  /** Main message: say what is missing, plainly. */
  title: string;
  /** What will fill this space, or what to do next. */
  description?: string;
  /** Optional action button/link */
  action?: React.ReactNode;
  /** Additional className */
  className?: string;
}

export function EmptyState({ icon, title, description, action, className }: EmptyStateProps) {
  const isElement = React.isValidElement(icon);
  const Icon = (!isElement && icon ? icon : Inbox) as LucideIcon;

  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-3 rounded-lg border border-dashed border-border px-6 py-12 text-center",
        className,
      )}
    >
      <span className="text-muted-foreground" aria-hidden="true">
        {isElement ? icon : <Icon className="h-6 w-6" strokeWidth={1.75} />}
      </span>

      <div className="max-w-sm space-y-1">
        <h2 className="text-[0.9375rem] font-semibold text-foreground">{title}</h2>
        {description && <p className="text-sm text-muted-foreground">{description}</p>}
      </div>

      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}
