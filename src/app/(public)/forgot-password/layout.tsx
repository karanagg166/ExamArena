import type { ReactNode } from "react";
import { BackendAvailability } from "@/components/BackendAvailability";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return <BackendAvailability>{children}</BackendAvailability>;
}
