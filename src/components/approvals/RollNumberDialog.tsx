import { useEffect, useState } from "react";
import { Hash, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { cleanRollNo } from "@/lib/approvals";
import type { ClassJoinRequest } from "@/types";

export type RollNoChoice = { autoRollNo: true } | { autoRollNo: false; rollNo: string };

interface RollNumberDialogProps {
  request: ClassJoinRequest;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onConfirm: (choice: RollNoChoice) => void;
  onInvalid: (message: string) => void;
}

const MODES = [
  { value: "AUTO", title: "Automatic Next", hint: "Sequential roll number" },
  { value: "CUSTOM", title: "Custom Roll No", hint: "Enter manual number" },
] as const;

/** Approve a student into a class, choosing an automatic or custom roll number. */
export function RollNumberDialog({ request, busy, error, onCancel, onConfirm, onInvalid }: RollNumberDialogProps) {
  const [mode, setMode] = useState<"AUTO" | "CUSTOM">("AUTO");
  const [customRollNo, setCustomRollNo] = useState("");

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busy) onCancel();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [busy, onCancel]);

  const confirm = () => {
    if (mode === "AUTO") return onConfirm({ autoRollNo: true });
    const rollNo = cleanRollNo(customRollNo);
    if (!rollNo) return onInvalid("Please enter a numeric roll number (numbers only) or choose Auto.");
    onConfirm({ autoRollNo: false, rollNo });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/80 p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="roll-number-dialog-title"
        className="w-full max-w-md bg-card rounded-3xl p-6 border border-border space-y-5"
      >
        <div className="flex items-start justify-between">
          <div>
            <h3 id="roll-number-dialog-title" className="text-xl font-bold text-foreground">
              Approve Student Enrollment
            </h3>
            <p className="text-xs text-muted-foreground mt-1">
              Assign student to <strong>{request.className}</strong>
            </p>
          </div>
          <button
            type="button"
            onClick={onCancel}
            aria-label="Close"
            className="rounded-md p-1 text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <X size={16} aria-hidden="true" />
          </button>
        </div>

        <div className="rounded-xl bg-muted p-3.5 border border-border text-xs space-y-1">
          <p>
            <strong>Student:</strong> {request.studentName}
          </p>
          <p>
            <strong>Email:</strong> {request.studentEmail}
          </p>
          <p className="text-warning font-semibold pt-1">Note: Roll numbers cannot be changed once assigned.</p>
        </div>

        {error && (
          <div role="alert" className="rounded-xl border border-destructive/30 bg-danger-soft p-3 text-xs text-destructive">
            {error}
          </div>
        )}

        <fieldset className="space-y-3">
          <legend className="text-xs font-bold text-muted-foreground">Roll Number Assignment</legend>
          <div className="grid grid-cols-2 gap-2">
            {MODES.map((option) => (
              <button
                key={option.value}
                type="button"
                aria-pressed={mode === option.value}
                onClick={() => setMode(option.value)}
                className={cn(
                  "p-3 rounded-xl border text-left text-xs font-semibold transition-colors",
                  mode === option.value
                    ? "border-primary bg-primary/10 text-primary ring-2 ring-primary/20"
                    : "border-border text-muted-foreground",
                )}
              >
                {option.title}
                <span className="block text-xs font-normal text-muted-foreground mt-0.5">{option.hint}</span>
              </button>
            ))}
          </div>

          {mode === "CUSTOM" && (
            <div className="space-y-1.5 pt-1">
              <label htmlFor="custom-roll-no" className="text-xs text-muted-foreground">
                Enter Roll Number
              </label>
              <div className="relative">
                <Hash
                  size={14}
                  aria-hidden="true"
                  className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground"
                />
                <input
                  id="custom-roll-no"
                  type="text"
                  inputMode="numeric"
                  pattern="[0-9]*"
                  autoFocus
                  value={customRollNo}
                  onChange={(e) => setCustomRollNo(cleanRollNo(e.target.value))}
                  placeholder="e.g. 101, 102 (numbers only)"
                  className="w-full pl-8 pr-4 py-2 text-sm rounded-xl border border-border bg-card focus:ring-2 focus:ring-ring focus:outline-none"
                />
              </div>
            </div>
          )}
        </fieldset>

        <div className="flex items-center justify-end gap-2 pt-2 border-t border-border">
          <Button variant="ghost" size="sm" onClick={onCancel} disabled={busy}>
            Cancel
          </Button>
          <Button variant="primary" size="sm" onClick={confirm} disabled={busy}>
            {busy ? "Enrolling..." : "Confirm & Enroll"}
          </Button>
        </div>
      </div>
    </div>
  );
}
