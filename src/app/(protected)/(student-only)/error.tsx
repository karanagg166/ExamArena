"use client";

import { ErrorUI } from "@/components/ui/error-ui";

export default function StudentError({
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
      subtitle="Something went wrong while loading it. If you were in an exam, your saved answers are safe. Try again."
    />
  );
}
