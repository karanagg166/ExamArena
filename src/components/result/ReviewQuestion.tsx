import { Check } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { ReviewOutcome } from "@/lib/answer-review";
import type { Question, StudentAnswer } from "@/types";

interface ReviewQuestionProps {
  question: Question;
  number: number;
  answer: StudentAnswer | undefined;
  outcome: ReviewOutcome;
}

function OutcomeBadge({ outcome, awarded, marks }: { outcome: ReviewOutcome; awarded: number; marks: number }) {
  switch (outcome) {
    case "correct":
      return (
        <Badge variant="success">
          <Check aria-hidden="true" /> Correct · +{awarded}
        </Badge>
      );
    case "partial":
      return <Badge variant="warning">Partly correct · {awarded} / {marks}</Badge>;
    case "incorrect":
      return <Badge variant="danger">Incorrect · {awarded < 0 ? awarded : 0} / {marks}</Badge>;
    case "pending":
      return <Badge variant="info">Awaiting marks</Badge>;
    default:
      return <Badge variant="neutral">Not answered · 0 / {marks}</Badge>;
  }
}

function optionStyle(selected: boolean, correct: boolean): { className: string; note: string | null } {
  if (selected && correct) return { className: "border-success/50 bg-success-soft", note: "Your answer, correct" };
  if (selected) return { className: "border-destructive/50 bg-danger-soft", note: "Your answer" };
  if (correct) return { className: "border-dashed border-success/60", note: "Correct answer" };
  return { className: "border-border", note: null };
}

/** One released question: the student's answer, the key, feedback and explanation. */
export function ReviewQuestion({ question, number, answer, outcome }: ReviewQuestionProps) {
  const selected = new Set(answer?.selectedOptions?.map((o) => o.optionId) ?? []);
  const written = answer?.textAnswer?.trim();

  return (
    <article className="rounded-lg border border-border bg-card" aria-labelledby={`review-q-${question.id}`}>
      <header className="flex flex-col gap-2 border-b border-border px-5 py-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <h3 id={`review-q-${question.id}`} className="text-xs font-semibold text-muted-foreground">
            Question {number}
            {question.questionType === "MULTIPLE_SELECT" && " · more than one answer, partial marks"}
          </h3>
          <p className="mt-1 whitespace-pre-wrap text-[0.9375rem] leading-relaxed text-foreground">{question.text}</p>
        </div>
        <div className="shrink-0">
          <OutcomeBadge outcome={outcome} awarded={answer?.marksAwarded ?? 0} marks={question.marks} />
        </div>
      </header>

      {question.options && question.options.length > 0 && (
        <ul className="space-y-1.5 px-5 py-4">
          {question.options.map((option, idx) => {
            const { className, note } = optionStyle(selected.has(option.id), option.isCorrect);
            return (
              <li
                key={option.id}
                className={`flex items-center justify-between gap-3 rounded-md border px-3 py-2 text-sm text-foreground ${className}`}
              >
                <span className="flex items-center gap-2.5">
                  <span className="font-semibold text-muted-foreground">{String.fromCharCode(65 + idx)}</span>
                  {option.text}
                </span>
                {note && (
                  <span className={`shrink-0 text-xs font-semibold ${option.isCorrect ? "text-success" : "text-destructive"}`}>
                    {note}
                  </span>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {written && (
        <div className="space-y-1 px-5 py-4">
          <p className="text-xs font-semibold text-muted-foreground">Your answer</p>
          <p className="whitespace-pre-wrap rounded-md bg-muted px-3 py-2 text-sm leading-relaxed text-foreground">{written}</p>
        </div>
      )}

      {answer?.feedback && (
        <p className="border-t border-border px-5 py-3 text-sm leading-relaxed text-muted-foreground">
          <span className="font-semibold text-foreground">Teacher feedback. </span>
          {answer.feedback}
        </p>
      )}

      {question.explanation && (
        <p className="border-t border-border px-5 py-3 text-sm leading-relaxed text-muted-foreground">
          <span className="font-semibold text-foreground">Explanation. </span>
          {question.explanation}
        </p>
      )}
    </article>
  );
}
