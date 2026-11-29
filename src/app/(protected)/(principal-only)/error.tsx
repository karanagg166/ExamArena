"use client";

import { ErrorUI } from "@/components/ui/error-ui";

export default function PrincipalError({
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
      title="This page didn’t load"
      subtitle="Something went wrong while loading it. Try again, or go back to the home page."
    />
  );
}
