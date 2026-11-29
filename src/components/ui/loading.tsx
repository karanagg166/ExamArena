import { cn } from "@/lib/utils";

export function Spinner({ className, label = "Loading" }: { className?: string; label?: string }) {
  return (
    <div
      role="status"
      aria-label={label}
      className={cn(
        "h-5 w-5 animate-spin rounded-full border-2 border-[var(--brand-muted)] border-t-primary motion-reduce:animate-none",
        className,
      )}
    />
  );
}

/** @deprecated Use Skeleton from @/components/ui/skeleton instead */
export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("skeleton h-4", className)} />;
}
