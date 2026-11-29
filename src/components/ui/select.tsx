import * as React from "react";
import { cn } from "@/lib/utils";
import { controlClass } from "@/components/ui/input";

export const Select = React.forwardRef<
  HTMLSelectElement,
  React.SelectHTMLAttributes<HTMLSelectElement>
>(({ className, children, ...props }, ref) => {
  return (
    <div className="relative">
      <select
        ref={ref}
        className={cn(
          controlClass,
          "flex h-10 appearance-none py-2 pr-9 [&>option]:bg-popover [&>option]:text-foreground",
          className
        )}
        {...props}
      >
        {children}
      </select>
      {/* Custom Chevron Icon */}
      <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-3 text-muted-foreground">
        <svg
          xmlns="http://www.w3.org/2000/svg"
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="m6 9 6 6 6-6" />
        </svg>
      </div>
    </div>
  );
});

Select.displayName = "Select";
