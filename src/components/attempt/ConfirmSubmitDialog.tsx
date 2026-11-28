import { AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";

interface ConfirmSubmitDialogProps {
  unansweredCount: number;
  totalQuestions: number;
  submitting: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}

/** Confirmation shown when the student submits with unanswered questions. */
export function ConfirmSubmitDialog({
  unansweredCount,
  totalQuestions,
  submitting,
  onCancel,
  onConfirm,
}: ConfirmSubmitDialogProps) {
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-submit-title"
      className="fixed inset-0 z-[9998] flex items-center justify-center bg-black/70 backdrop-blur-sm"
    >
      <div className="bg-[var(--surface-1)] border border-[var(--border-default)] rounded-2xl p-6 sm:p-8 max-w-md w-full mx-4 space-y-6 shadow-2xl">
        <div className="text-center space-y-3">
          <div className="w-14 h-14 rounded-full bg-amber-500/10 border border-amber-500/20 flex items-center justify-center mx-auto">
            <AlertCircle className="w-7 h-7 text-amber-500" />
          </div>
          <h3 id="confirm-submit-title" className="text-lg font-bold text-[var(--text-primary)]">
            Confirm Submission
          </h3>
          <p className="text-[var(--text-muted)] text-sm">
            You have <span className="text-amber-400 font-bold">{unansweredCount}</span> unanswered question
            {unansweredCount !== 1 ? "s" : ""} out of <span className="text-white font-bold">{totalQuestions}</span>.
            Once submitted, you cannot change your answers.
          </p>
        </div>
        <div className="flex gap-3">
          <Button variant="outline" className="flex-1" onClick={onCancel} disabled={submitting}>
            Go Back
          </Button>
          <Button
            variant="primary"
            className="flex-1 bg-emerald-600 hover:bg-emerald-500 border-none"
            onClick={onConfirm}
            disabled={submitting}
          >
            {submitting ? "Submitting..." : "Submit Anyway"}
          </Button>
        </div>
      </div>
    </div>
  );
}
