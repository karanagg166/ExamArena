import { AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { GlassCard } from "@/components/ui/glass-card";

interface LoadErrorProps {
  title: string;
  message?: string | null;
  onRetry?: () => void;
}

/** Inline failed-to-load state with an optional retry action. */
export function LoadError({ title, message, onRetry }: LoadErrorProps) {
  return (
    <GlassCard role="alert" className="max-w-xl mx-auto p-8 text-center space-y-4">
      <AlertCircle className="w-10 h-10 text-red-400 mx-auto" aria-hidden="true" />
      <p className="font-semibold text-[var(--text-primary)]">{title}</p>
      {message && <p className="text-sm text-[var(--text-muted)]">{message}</p>}
      {onRetry && (
        <Button variant="secondary" onClick={onRetry}>
          Try again
        </Button>
      )}
    </GlassCard>
  );
}
