"use client";
import React from "react";
import { usePathname } from "next/navigation";
import { useAuthStore } from "@/stores";

function isPublicPathname(pathname: string): boolean {
  return (
    pathname === "/" ||
    pathname.startsWith("/login") ||
    pathname.startsWith("/signup") ||
    pathname.startsWith("/forgot-password")
  );
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  const { user, loading, initialized, fetchMe } = useAuthStore();
  const pathname = usePathname() || "/";
  const isPublicPage = isPublicPathname(pathname);

  React.useEffect(() => {
    if (isPublicPage || (initialized && user)) {
      return;
    }
    fetchMe();
  }, [fetchMe, initialized, isPublicPage, user]);

  if ((loading || !initialized) && !isPublicPage && !user) {
    return (
      <div className="flex h-screen items-center justify-center">
        <div className="text-muted-foreground text-sm animate-pulse">Loading authorization...</div>
      </div>
    );
  }

  return <>{children}</>;
};
