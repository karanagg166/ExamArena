import type { ReactNode } from "react";
import { Calendar, UserCheck, UserX } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { GlassCard } from "@/components/ui/glass-card";
import { formatDateIST } from "@/lib/date";
import { humanizeStatus } from "@/lib/format";

interface RequestCardProps {
  name: string;
  email: string;
  status: string;
  requestedAt: string;
  /** Extra facts shown before the request date (class, subject, department). */
  details?: ReactNode;
  busy: boolean;
  rejectLabel: string;
  approveLabel: string;
  onReject: () => void;
  onApprove: () => void;
}

const STATUS_BADGE = { APPROVED: "success", REJECTED: "danger" } as const;

/** One join/teaching/enrollment request, with decide buttons while pending. */
export function RequestCard({
  name,
  email,
  status,
  requestedAt,
  details,
  busy,
  rejectLabel,
  approveLabel,
  onReject,
  onApprove,
}: RequestCardProps) {
  return (
    <GlassCard
      padding="md"
      className="flex flex-col md:flex-row md:items-center justify-between gap-4 hover:border-primary/30 transition-colors"
    >
      <div className="space-y-1.5">
        <div className="flex items-center gap-3">
          <h4 className="font-bold text-foreground text-base">{name}</h4>
          <Badge variant={STATUS_BADGE[status as keyof typeof STATUS_BADGE] ?? "warning"}>
            {humanizeStatus(status)}
          </Badge>
        </div>
        <p className="text-xs text-muted-foreground">{email}</p>
        <div className="flex flex-wrap items-center gap-4 text-xs text-muted-foreground pt-1">
          {details}
          <span className="flex items-center gap-1">
            <Calendar size={13} aria-hidden="true" />
            Requested on {formatDateIST(requestedAt)}
          </span>
        </div>
      </div>

      {status === "PENDING" && (
        <div className="flex items-center gap-2 self-end md:self-center">
          <Button
            size="sm"
            variant="outline"
            disabled={busy}
            onClick={onReject}
            className="border-destructive/30 text-destructive hover:bg-danger-soft"
          >
            <UserX size={15} className="mr-1.5" aria-hidden="true" />
            {rejectLabel}
          </Button>
          <Button size="sm" variant="primary" disabled={busy} onClick={onApprove}>
            <UserCheck size={15} className="mr-1.5" aria-hidden="true" />
            {approveLabel}
          </Button>
        </div>
      )}
    </GlassCard>
  );
}
