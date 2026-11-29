import { AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";

interface LoadErrorProps {
  title: string;
  message?: string | null;
  onRetry?: () => void;
}

/** Inline failed-to-load state with an optional retry action. */
export function LoadError({ title, message, onRetry }: LoadErrorProps) {
  return (
    <div
      role="alert"
      className="mx-auto flex max-w-xl items-start gap-3 rounded-lg border border-border bg-card p-5"
    >
      <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-destructive" aria-hidden="true" />
      <div className="min-w-0 flex-1 space-y-1">
        <p className="font-semibold text-foreground">{title}</p>
        <p className="text-sm text-muted-foreground">
          {message || "Check your connection and try again."}
        </p>
        {onRetry && (
          <Button variant="outline" size="sm" className="mt-3" onClick={onRetry}>
            Try again
          </Button>
        )}
      </div>
    </div>
  );
}
