"use client";

import type { ReactNode } from "react";
import { BackendAvailabilityProvider } from "@/context/backend-availability-context";
import { BackendStatusBanner } from "@/components/ui/BackendStatusBanner";

/**
 * Probes the exam server and shows the "starting up" banner.
 *
 * Mounted only where a visitor is about to use the server (sign-in, sign-up
 * and every signed-in page), not on the landing page: probing from "/" woke a
 * scale-to-zero backend for every visitor and crawler and cost a request on
 * the most performance-sensitive page.
 */
export function BackendAvailability({ children }: { children: ReactNode }) {
  return (
    <BackendAvailabilityProvider>
      {children}
      <BackendStatusBanner />
    </BackendAvailabilityProvider>
  );
}
