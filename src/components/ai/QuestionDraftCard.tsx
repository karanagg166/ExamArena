"use client";

import { useState } from "react";
import { AlertTriangle, Check, CheckCircle2, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import type { QuestionDraft } from "@/types/ai";

interface QuestionDraftCardProps {
  draft: QuestionDraft;
  index: number;
  busy: boolean;
  onAccept: (draft: QuestionDraft) => void;
  onReject: (draftId: string) => void;
}

const TYPE_LABELS: Record<QuestionDraft["questionType"], string> = {
  MULTIPLE_CHOICE: "Multiple choice",
  TRUE_FALSE: "True / False",
  SHORT_ANSWER: "Short answer",
  ESSAY: "Essay",
};

export function QuestionDraftCard({ draft, index, busy, onAccept, onReject }: QuestionDraftCardProps) {
  const [text, setText] = useState(draft.text);
  const [marks, setMarks] = useState(draft.marks);
  const rubricTotal = draft.gradingRubric?.reduce((sum, item) => sum + item.marks, 0) ?? 0;
  const invalid = !text.trim() || marks < 1 || (draft.gradingRubric !== null && rubricTotal !== marks);

  return (
    <article
      className="space-y-3 rounded-xl border border-[var(--border-subtle)] bg-white/[0.03] p-4"
      aria-label={`Draft question ${index + 1}`}
    >
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="rounded-md bg-indigo-500/15 px-2 py-0.5 text-indigo-200">{TYPE_LABELS[draft.questionType]}</span>
        <span className="rounded-md bg-zinc-500/20 px-2 py-0.5 text-zinc-300">{draft.difficulty}</span>
        <span className="text-[var(--text-dimmed)]">AI-generated draft — review before adding</span>
      </div>
      <label className="block text-xs text-[var(--text-dimmed)]" htmlFor={`draft-text-${draft.draftId}`}>
        Question text
      </label>
      <Textarea
        id={`draft-text-${draft.draftId}`}
        value={text}
        onChange={(e) => setText(e.target.value)}
        className="min-h-16"
      />
      <label className="flex items-center gap-2 text-xs text-[var(--text-dimmed)]">
        Marks
        <input
          type="number"
          min={1}
          max={20}
          value={marks}
          onChange={(e) => setMarks(Number(e.target.value))}
          className="w-16 rounded-md border border-[var(--border-default)] bg-transparent px-2 py-1 text-sm text-[var(--text-primary)]"
        />
      </label>
      {draft.options.length > 0 && (
        <ul className="space-y-1 text-sm">
          {draft.options.map((option, i) => (
            <li key={`${draft.draftId}-${i}`} className="flex items-center gap-2">
              {option.isCorrect ? (
                <CheckCircle2 className="size-4 text-emerald-400" aria-label="Correct option" />
              ) : (
                <span className="inline-block size-4 rounded-full border border-zinc-500" aria-hidden />
              )}
              <span>{option.text}</span>
            </li>
          ))}
        </ul>
      )}
      {draft.referenceAnswer && (
        <p className="text-sm"><span className="text-[var(--text-dimmed)]">Reference answer: </span>{draft.referenceAnswer}</p>
      )}
      {draft.gradingRubric && (
        <ul className="list-disc pl-5 text-xs text-[var(--text-secondary)]">
          {draft.gradingRubric.map((item) => (
            <li key={item.criterion}>{item.criterion} — {item.marks} marks</li>
          ))}
          {rubricTotal !== marks && (
            <li className="text-amber-300">Rubric totals {rubricTotal}; set marks to match before accepting.</li>
          )}
        </ul>
      )}
      {draft.warnings.map((warning) => (
        <p key={warning} className="flex items-center gap-1 text-xs text-amber-300">
          <AlertTriangle className="size-3" aria-hidden /> {warning}
        </p>
      ))}
      <div className="flex justify-end gap-2">
        <Button variant="ghost" size="sm" onClick={() => onReject(draft.draftId)} disabled={busy}>
          <X /> Reject
        </Button>
        <Button
          variant="primary"
          size="sm"
          disabled={busy || invalid}
          onClick={() => onAccept({ ...draft, text: text.trim(), marks })}
        >
          <Check /> Accept
        </Button>
      </div>
    </article>
  );
}
