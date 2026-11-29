"use client";

import { ErrorUI } from "@/components/ui/error-ui";

export default function ProtectedError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <ErrorUI
      error={error}
      reset={reset}
      title="Your home page didn’t load"
      subtitle="Something went wrong while loading it. Try again, or go back to the home page."
    />
  );
}
