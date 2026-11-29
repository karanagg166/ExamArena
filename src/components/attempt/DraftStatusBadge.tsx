import { AlertCircle, Check, Loader2, WifiOff } from "lucide-react";
import type { DraftStatus } from "@/hooks/useDraftAutosave";
import { cn } from "@/lib/utils";
import type { ReactNode } from "react";

const base = "inline-flex items-center gap-1.5 text-[0.8125rem] font-semibold";

interface DraftStatusBadgeProps {
  status: DraftStatus;
  onRetry: () => void;
}

function Label({ short, long }: { short: string; long: string }) {
  return (
    <>
      <span className="sm:hidden">{short}</span>
      <span className="hidden sm:inline">{long}</span>
    </>
  );
}

const retryClass = "ml-1 rounded-sm underline underline-offset-2 hover:no-underline";

/**
 * Header indicator for the attempt's autosave. Always visible, so a student
 * never has to wonder whether an answer has been kept.
 */
export function DraftStatusBadge({ status, onRetry }: DraftStatusBadgeProps) {
  let content: ReactNode = null;
  switch (status) {
    case "saving":
      content = (
        <span className={cn(base, "text-muted-foreground")}>
          <Loader2 className="h-3.5 w-3.5 animate-spin motion-reduce:animate-none" aria-hidden="true" />
          <Label short="Saving" long="Saving draft..." />
        </span>
      );
      break;
    case "saved":
      content = (
        <span className={cn(base, "text-success")}>
          <Check className="h-3.5 w-3.5" aria-hidden="true" />
          <Label short="Saved" long="Draft saved" />
        </span>
      );
      break;
    case "unsaved":
      content = (
        <span className={cn(base, "text-muted-foreground")}>
          <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
          <Label short="Not saved yet" long="Unsaved changes" />
        </span>
      );
      break;
    case "conflict":
      content = (
        <span className={cn(base, "text-warning")}>
          <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" /> Conflict
          <button type="button" onClick={onRetry} className={retryClass}>Retry</button>
        </span>
      );
      break;
    case "offline":
      content = (
        <span className={cn(base, "text-warning")}>
          <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
          <Label short="Offline" long="Offline (will sync)" />
        </span>
      );
      break;
    case "error":
      content = (
        <span className={cn(base, "text-destructive")}>
          <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" /> Save failed
          <button type="button" onClick={onRetry} className={retryClass}>Retry</button>
        </span>
      );
      break;
    default:
      return null;
  }
  return (
    <span role="status" aria-live="polite" className="shrink-0">
      {content}
    </span>
  );
}
