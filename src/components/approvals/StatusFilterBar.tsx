import { CheckCircle2, Clock, Search, XCircle } from "lucide-react";
import { SegmentedTabs, type SegmentedTab } from "@/components/ui/segmented-tabs";
import type { ApprovalStatusFilter } from "@/lib/approvals";

const STATUS_TABS: SegmentedTab<ApprovalStatusFilter>[] = [
  { value: "PENDING", label: "Pending", icon: Clock },
  { value: "APPROVED", label: "Approved", icon: CheckCircle2 },
  { value: "REJECTED", label: "Rejected", icon: XCircle },
  { value: "ALL", label: "All" },
];

interface StatusFilterBarProps {
  status: ApprovalStatusFilter;
  onStatusChange: (status: ApprovalStatusFilter) => void;
  search: string;
  onSearchChange: (search: string) => void;
}

export function StatusFilterBar({ status, onStatusChange, search, onSearchChange }: StatusFilterBarProps) {
  return (
    <div className="flex flex-col sm:flex-row items-stretch sm:items-end justify-between gap-4">
      <SegmentedTabs items={STATUS_TABS} value={status} onChange={onStatusChange} label="Request status" />
      <div className="relative max-w-xs w-full">
        <Search
          size={15}
          aria-hidden="true"
          className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground"
        />
        <input
          type="search"
          aria-label="Search requests"
          placeholder="Search by name, email, class..."
          value={search}
          onChange={(e) => onSearchChange(e.target.value)}
          className="w-full pl-9 pr-4 py-2 rounded-xl border border-border bg-card text-sm focus:outline-none focus:ring-2 focus:ring-ring"
        />
      </div>
    </div>
  );
}
