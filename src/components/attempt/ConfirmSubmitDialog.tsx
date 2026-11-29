import { useEffect } from "react";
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
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !submitting) onCancel();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onCancel, submitting]);

  const answered = totalQuestions - unansweredCount;

  return (
    <div className="fixed inset-0 z-[9998] flex items-end justify-center bg-black/50 p-4 sm:items-center">
      <div
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="confirm-submit-title"
        aria-describedby="confirm-submit-body"
        className="w-full max-w-md rounded-lg border border-border bg-popover p-6 shadow-lg animate-scale-in"
      >
        <h3 id="confirm-submit-title" className="font-heading text-xl font-semibold text-foreground">
          Submit with questions unanswered?
        </h3>
        <div id="confirm-submit-body" className="mt-3 space-y-2 text-[0.9375rem] leading-relaxed text-muted-foreground">
          <p>
            You have answered <strong className="font-semibold text-foreground">{answered}</strong> of{" "}
            <strong className="font-semibold text-foreground">{totalQuestions}</strong>.{" "}
            <strong className="font-semibold text-warning">{unansweredCount}</strong>{" "}
            {unansweredCount === 1 ? "question is" : "questions are"} still blank.
          </p>
          <p>Once you submit, your answers can’t be changed.</p>
        </div>
        <div className="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <Button variant="outline" onClick={onCancel} disabled={submitting} autoFocus>
            Keep working
          </Button>
          <Button onClick={onConfirm} disabled={submitting}>
            {submitting ? "Submitting..." : "Submit Anyway"}
          </Button>
        </div>
      </div>
    </div>
  );
}
