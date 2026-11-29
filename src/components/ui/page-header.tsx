import * as React from "react";
import { cn } from "@/lib/utils";

interface PageHeaderProps {
  /** Page title */
  title: string;
  /** Optional subtitle / description */
  subtitle?: string;
  /** Optional alias for subtitle (for flexibility) */
  description?: string;
  /**
   * @deprecated Kicker labels above titles are no longer rendered: the title
   * carries the page on its own. Kept so existing call sites compile.
   */
  overline?: string;
  /** Right-side actions (buttons, badges, etc.) */
  actions?: React.ReactNode;
  /** Additional className */
  className?: string;
}

export function PageHeader({
  title,
  subtitle,
  description,
  actions,
  className,
}: PageHeaderProps) {
  const text = subtitle || description;

  return (
    <header
      className={cn(
        "flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-end sm:justify-between",
        className,
      )}
    >
      <div className="min-w-0 space-y-1.5">
        <h1 className="page-title">{title}</h1>
        {text && <p className="page-subtitle mt-0">{text}</p>}
      </div>

      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}
