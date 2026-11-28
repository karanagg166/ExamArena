import type { ReactNode } from "react";
import { RoleGuard } from "@/components/auth/RoleGuard";

/**
 * Pages any signed-in role may use. The guard still sends anonymous visitors
 * to /login instead of rendering half-empty pages whose API calls 401.
 */
export default function AnyAuthLayout({ children }: { children: ReactNode }) {
  return (
    <RoleGuard allowedRoles={["STUDENT", "TEACHER", "PRINCIPAL", "ADMIN"]}>
      {children}
    </RoleGuard>
  );
}
