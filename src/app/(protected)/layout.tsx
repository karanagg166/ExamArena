import type { ReactNode } from "react";
import { AssistantPanel } from "@/components/ai/AssistantPanel";
import { SidebarLayout } from "@/components/navbars/AppSidebar";

export default function ProtectedLayout({
  children,
}: {
  children: ReactNode;
}) {
  return (
    <SidebarLayout>
      {children}
      <AssistantPanel />
    </SidebarLayout>
  );
}
