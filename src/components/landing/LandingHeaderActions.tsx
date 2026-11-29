"use client";

import Link from "next/link";
import { Button } from "@/components/ui/button";
import { ThemeToggle } from "@/components/navbars/ThemeToggle";
import { useAuthStore } from "@/stores/useAuthStore";

/** Header actions that depend on whether someone is signed in. */
export function LandingHeaderActions() {
  const user = useAuthStore((state) => state.user);

  return (
    <div className="flex items-center gap-1 sm:gap-2">
      <ThemeToggle collapsed className="h-10 w-10" />
      {user ? (
        <Button asChild>
          <Link href="/dashboard">Go to dashboard</Link>
        </Button>
      ) : (
        <>
          <Button asChild variant="ghost" className="hidden sm:inline-flex">
            <Link href="/login">Sign in</Link>
          </Button>
          <Button asChild>
            <Link href="/signup">Create an account</Link>
          </Button>
        </>
      )}
    </div>
  );
}

/** Hero calls to action; hidden once signed in (the header has the way back). */
export function LandingHeroActions() {
  const user = useAuthStore((state) => state.user);
  if (user) {
    return (
      <Button asChild size="lg">
        <Link href="/dashboard">Go to your dashboard</Link>
      </Button>
    );
  }
  return (
    <div className="flex flex-col gap-3 sm:flex-row">
      <Button asChild size="lg">
        <Link href="/signup">Create an account</Link>
      </Button>
      <Button asChild size="lg" variant="outline">
        <Link href="/login">Sign in</Link>
      </Button>
    </div>
  );
}
