import * as React from "react";
import { cn } from "@/lib/utils";

interface GlassCardProps extends React.HTMLAttributes<HTMLDivElement> {
  /** Linked/clickable sheet: the border darkens on hover. */
  interactive?: boolean;
  /** Padding preset */
  padding?: "none" | "sm" | "md" | "lg";
}

const paddingMap = {
  none: "",
  sm: "p-4",
  md: "p-5 md:p-6",
  lg: "p-6 md:p-8",
};

/**
 * A sheet of paper on the desk: card background, hairline border, no shadow.
 * (The name is historical; there is no glass effect any more.)
 */
export function GlassCard({
  className,
  interactive = false,
  padding = "md",
  children,
  ...props
}: GlassCardProps) {
  return (
    <div
      className={cn(
        "glass-card",
        paddingMap[padding],
        interactive && "transition-colors duration-150 hover:border-input",
        className,
      )}
      {...props}
    >
      {children}
    </div>
  );
}
