"use client";

import { ErrorUI } from "@/components/ui/error-ui";

export default function TeacherError({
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
      title="This teacher page didn’t load"
      subtitle="Something went wrong while loading it. Your exams and marks are safe. Try again, or go back to the home page."
    />
  );
}
