import { AlertCircle, Check, Loader2, WifiOff } from "lucide-react";
import type { DraftStatus } from "@/hooks/useDraftAutosave";

const base = "hidden sm:inline-flex items-center gap-1.5 text-xs font-medium px-2 py-1 rounded-md border";

interface DraftStatusBadgeProps {
  status: DraftStatus;
  onRetry: () => void;
}

/** Header indicator for the attempt's server draft autosave state. */
export function DraftStatusBadge({ status, onRetry }: DraftStatusBadgeProps) {
  switch (status) {
    case "saving":
      return (
        <span className={`${base} text-amber-400 bg-amber-400/10 border-amber-400/20`}>
          <Loader2 className="w-3 h-3 animate-spin" /> Saving draft...
        </span>
      );
    case "saved":
      return (
        <span className={`${base} text-emerald-400 bg-emerald-400/10 border-emerald-400/20`}>
          <Check className="w-3 h-3" /> Draft saved
        </span>
      );
    case "unsaved":
      return (
        <span className={`${base} text-amber-300 bg-amber-300/10 border-amber-300/20`}>
          <span className="w-2 h-2 rounded-full bg-amber-400 animate-pulse" /> Unsaved changes
        </span>
      );
    case "conflict":
      return (
        <span className={`${base} text-amber-500 bg-amber-500/10 border-amber-500/20`}>
          <AlertCircle className="w-3 h-3" /> Conflict
          <button onClick={onRetry} className="underline hover:text-white ml-1">Retry</button>
        </span>
      );
    case "offline":
      return (
        <span className={`${base} text-yellow-400 bg-yellow-400/10 border-yellow-400/20`}>
          <WifiOff className="w-3 h-3" /> Offline (will sync)
        </span>
      );
    case "error":
      return (
        <span className={`${base} text-rose-400 bg-rose-400/10 border-rose-400/20`}>
          <AlertCircle className="w-3 h-3" /> Save failed
          <button onClick={onRetry} className="underline hover:text-white ml-1">Retry</button>
        </span>
      );
    default:
      return null;
  }
}
