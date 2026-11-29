import * as React from "react";
import { cn } from "@/lib/utils";

export interface InputProps
  extends React.InputHTMLAttributes<HTMLInputElement> {
  error?: string;
  containerClassName?: string;
}

/** Shared control styling, also used by Textarea and native selects. */
export const controlClass =
  "w-full rounded-md border border-input bg-card px-3 text-sm text-foreground placeholder:text-[var(--text-dimmed)] transition-[border-color,box-shadow] duration-150 focus-visible:outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-[var(--brand-muted)] disabled:cursor-not-allowed disabled:bg-muted disabled:opacity-70";

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className, type = "text", error, containerClassName, ...props }, ref) => {
    const errorId = React.useId();
    return (
      <div className={cn("w-full", containerClassName)}>
        <input
          ref={ref}
          type={type}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          className={cn(
            controlClass,
            "flex h-10 py-2",
            error &&
              "border-destructive focus-visible:border-destructive focus-visible:ring-[var(--danger-soft)]",
            className,
          )}
          {...props}
        />
        {error && (
          <p id={errorId} className="mt-1.5 text-[0.8125rem] font-medium text-destructive">
            {error}
          </p>
        )}
      </div>
    );
  },
);

Input.displayName = "Input";
