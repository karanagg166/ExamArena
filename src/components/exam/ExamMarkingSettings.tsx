import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

interface ExamMarkingSettingsProps {
  negativeMarking?: boolean;
  negativeMarks?: number;
  onChange: (updates: { negativeMarking?: boolean; negativeMarks?: number }) => void;
}

/**
 * Exam-wide negative marking (JEE/NEET style). Sections may override it;
 * the backend applies the section policy first and falls back to this one.
 */
export function ExamMarkingSettings({ negativeMarking, negativeMarks, onChange }: ExamMarkingSettingsProps) {
  const enabled = Boolean(negativeMarking);
  return (
    <div className="p-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-2)]/40 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <Label className="text-sm font-semibold text-[var(--text-primary)]">Negative Marking</Label>
          <p className="text-xs text-[var(--text-muted)]">
            Deduct marks for wrong objective answers. Unattempted questions are never penalised.
          </p>
        </div>
        <div className="inline-flex rounded-xl border border-[var(--border-default)] p-1 bg-[var(--surface-1)] shrink-0">
          <Button
            type="button"
            size="sm"
            variant={enabled ? "ghost" : "secondary"}
            aria-pressed={!enabled}
            onClick={() => onChange({ negativeMarking: false, negativeMarks: 0 })}
          >
            Off
          </Button>
          <Button
            type="button"
            size="sm"
            variant={enabled ? "secondary" : "ghost"}
            aria-pressed={enabled}
            onClick={() => onChange({ negativeMarking: true, negativeMarks: negativeMarks && negativeMarks > 0 ? negativeMarks : 1 })}
          >
            On
          </Button>
        </div>
      </div>

      {enabled && (
        <div className="space-y-1.5 pt-2 border-t border-[var(--border-subtle)] max-w-xs">
          <Label htmlFor="negativeMarks">Marks deducted per wrong answer</Label>
          <Input
            id="negativeMarks"
            type="number"
            min="0.25"
            step="0.25"
            inputMode="decimal"
            value={negativeMarks ?? ""}
            onChange={(e) => {
              const value = parseFloat(e.target.value);
              onChange({ negativeMarks: Number.isFinite(value) ? value : 0 });
            }}
            error={enabled && !(negativeMarks && negativeMarks > 0) ? "Enter a deduction greater than 0" : undefined}
          />
        </div>
      )}
    </div>
  );
}
