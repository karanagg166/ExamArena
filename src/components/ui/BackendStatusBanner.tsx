"use client";

import React from "react";
import { useBackendAvailability } from "@/context/backend-availability-context";
import { Loader2, RefreshCw, AlertTriangle, WifiOff } from "lucide-react";

export function BackendStatusBanner() {
  const {
    status,
    isWaking,
    isDegraded,
    isOffline,
    elapsedSeconds,
    errorMessage,
    retry,
  } = useBackendAvailability();

  if (status === "ready" || status === "checking") {
    return null;
  }

  return (
    <aside
      aria-label="Server connectivity status"
      className="fixed bottom-20 right-4 left-4 z-50 sm:left-auto sm:max-w-sm md:bottom-4 rounded-lg border bg-popover p-3.5 shadow-lg transition-all animate-in fade-in slide-in-from-bottom-2 dark:border-border pointer-events-none"
    >
      <div className="flex items-start gap-3 pointer-events-auto">
        {isWaking && (
          <div className="mt-0.5 rounded-sm bg-warning-soft p-1 text-warning">
            <Loader2 className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden="true" />
          </div>
        )}
        {isDegraded && (
          <div className="mt-0.5 rounded-sm bg-warning-soft p-1 text-warning">
            <AlertTriangle className="h-4 w-4" />
          </div>
        )}
        {isOffline && (
          <div className="mt-0.5 rounded-sm bg-danger-soft p-1 text-destructive">
            <WifiOff className="h-4 w-4" />
          </div>
        )}

        <div className="flex-1 text-xs">
          <div className="font-semibold text-foreground">
            {isWaking && `Connecting to the exam server… ${elapsedSeconds}s`}
            {isDegraded && "The server is slow to respond"}
            {isOffline && "Can’t reach the exam server"}
          </div>
          <p className="mt-0.5 text-muted-foreground">
            {errorMessage ||
              (isWaking
                ? "It starts up after a quiet spell. This usually takes under a minute."
                : "Check your internet connection. If you are sitting an exam, your answers stay saved on this device until it reconnects.")}
          </p>

          {(isDegraded || isOffline || elapsedSeconds > 40) && (
            <button
              onClick={() => retry()}
              className="mt-2 inline-flex items-center gap-1.5 rounded-sm bg-primary px-2.5 py-1 text-xs font-semibold text-primary-foreground hover:bg-primary/90 transition-colors"
            >
              <RefreshCw className="h-3 w-3" />
              Try again
            </button>
          )}
        </div>
      </div>
    </aside>
  );
}
