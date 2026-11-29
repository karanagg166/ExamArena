"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { AlertTriangle, RefreshCw, Home } from "lucide-react";
import { Button } from "@/components/ui/button";
import { GlassCard } from "@/components/ui/glass-card";

export interface ErrorUIProps {
  error: Error & { digest?: string };
  reset?: () => void;
  title?: string;
  subtitle?: string;
}

export function ErrorUI({
  error,
  reset,
  title = "This page didn’t load",
  subtitle = "Something broke while we were drawing it. Your saved work is not affected. Try again, or head back to the start.",
}: ErrorUIProps) {
  const router = useRouter();

  useEffect(() => {
    console.error("Captured boundary error:", error);
  }, [error]);

  return (
    <div className="flex min-h-[60vh] w-full items-center justify-center p-6">
      <GlassCard padding="lg" role="alert" className="w-full max-w-lg">
        <AlertTriangle className="h-6 w-6 text-destructive" aria-hidden="true" />

        <h2 className="mt-4 font-heading text-xl font-semibold text-foreground">{title}</h2>
        <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{subtitle}</p>

        {error?.message && (
          <pre className="mt-4 max-h-32 overflow-auto whitespace-pre-wrap rounded-md bg-muted p-3 font-mono text-xs text-foreground">
            {error.message}
          </pre>
        )}

        {error?.digest && (
          <p className="mt-2 font-mono text-xs text-muted-foreground">Reference: {error.digest}</p>
        )}

        <div className="mt-6 flex flex-col gap-2 sm:flex-row">
          {reset && (
            <Button onClick={() => reset()} className="w-full sm:w-auto">
              <RefreshCw aria-hidden="true" />
              Try again
            </Button>
          )}
          <Button variant="outline" className="w-full sm:w-auto" onClick={() => router.push("/")}>
            <Home aria-hidden="true" />
            Go to home page
          </Button>
        </div>
      </GlassCard>
    </div>
  );
}

export default ErrorUI;
