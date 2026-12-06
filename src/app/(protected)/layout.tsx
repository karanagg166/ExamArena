import type { ReactNode } from "react";
import { AssistantPanel } from "@/components/ai/AssistantPanel";
import { BackendAvailability } from "@/components/BackendAvailability";
import { SidebarLayout } from "@/components/navbars/AppSidebar";

export default function ProtectedLayout({
  children,
}: {
  children: ReactNode;
}) {
  return (
    <BackendAvailability>
      <SidebarLayout>
        {children}
        <AssistantPanel />
      </SidebarLayout>
    </BackendAvailability>
  );
}
