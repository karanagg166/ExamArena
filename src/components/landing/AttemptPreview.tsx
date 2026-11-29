import { Check, Clock } from "lucide-react";
import { cn } from "@/lib/utils";

const options = ["2 m/s²", "4 m/s²", "5 m/s²", "100 m/s²"];
const palette: ("answered" | "current" | "review" | "open")[] = [
  "answered", "answered", "review", "current", "open", "open", "open", "open",
];

/**
 * A static, scaled-down rendering of the real exam screen, built from the
 * same tokens as the app. Decorative: hidden from assistive technology.
 */
export function AttemptPreview({ className }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={cn("select-none overflow-hidden rounded-lg border border-border bg-card text-left", className)}
    >
      <div className="flex items-center justify-between gap-3 border-b border-border px-4 py-3">
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-foreground">Physics Unit Test 2: Motion</p>
          <p className="text-xs text-muted-foreground">Section A · Question 4 of 8</p>
        </div>
        <div className="flex shrink-0 items-center gap-3">
          <span className="hidden items-center gap-1 text-xs text-success sm:flex">
            <Check className="h-3.5 w-3.5" /> Saved
          </span>
          <span className="flex items-center gap-1.5 rounded-md bg-muted px-2.5 py-1 font-mono text-sm font-semibold tabular-nums text-foreground">
            <Clock className="h-3.5 w-3.5 text-muted-foreground" />
            32:14
          </span>
        </div>
      </div>

      <div className="grid gap-0 sm:grid-cols-[1fr_9.5rem]">
        <div className="space-y-4 p-5">
          <div className="flex items-baseline justify-between gap-3">
            <p className="font-heading text-[0.9375rem] font-semibold text-foreground">Question 4</p>
            <p className="text-xs text-muted-foreground">2 marks</p>
          </div>
          <p className="text-[0.9375rem] leading-relaxed text-foreground">
            A car accelerates uniformly from rest to 20 m/s in 5 s. What is its acceleration?
          </p>
          <ul className="space-y-2">
            {options.map((o, i) => (
              <li
                key={o}
                className={cn(
                  "flex items-center gap-3 rounded-md border px-3 py-2 text-sm",
                  i === 1 ? "border-primary bg-accent text-foreground" : "border-border text-foreground",
                )}
              >
                <span
                  className={cn(
                    "flex h-4 w-4 items-center justify-center rounded-full border",
                    i === 1 ? "border-primary" : "border-input",
                  )}
                >
                  {i === 1 && <span className="h-2 w-2 rounded-full bg-primary" />}
                </span>
                {o}
              </li>
            ))}
          </ul>
        </div>

        <div className="hidden border-l border-border bg-muted/50 p-4 sm:block">
          <p className="mb-2 text-xs font-semibold text-muted-foreground">Questions</p>
          <div className="grid grid-cols-4 gap-1.5">
            {palette.map((s, i) => (
              <span
                key={i}
                className={cn(
                  "flex aspect-square items-center justify-center rounded-sm border text-xs font-semibold tabular-nums",
                  s === "answered" && "border-primary bg-primary text-primary-foreground",
                  s === "review" && "border-warning bg-warning-soft text-warning",
                  s === "current" && "border-foreground bg-card text-foreground ring-2 ring-foreground/15",
                  s === "open" && "border-border bg-card text-muted-foreground",
                )}
              >
                {i + 1}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
