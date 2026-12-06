"use client";

import { useEffect, useState } from "react";
import { GlassCard } from "@/components/ui/glass-card";
import { Spinner } from "@/components/ui/loading";
import { SegmentedTabs } from "@/components/ui/segmented-tabs";
import { fetchExamQuestionAnalytics } from "@/lib/api/analytics";
import { getErrorMessage } from "@/lib/error";
import { hardestFirst, isHardQuestion, mostPickedWrongOption } from "@/lib/question-insights";
import { cn } from "@/lib/utils";
import type { ExamQuestionAnalytics, QuestionAnalyticsItem } from "@/types/analytics";

type Order = "PAPER" | "HARDEST";

const ORDER_TABS = [
  { value: "PAPER" as const, label: "Paper order" },
  { value: "HARDEST" as const, label: "Hardest first" },
];

const percent = (value: number | null) => (value === null ? "—" : `${Math.round(value)}%`);

/** Per-question results for an exam: who answered, who got it right, which wrong answer tempted them. */
export function QuestionBreakdown({ examId }: { examId: string }) {
  const [data, setData] = useState<ExamQuestionAnalytics | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [order, setOrder] = useState<Order>("PAPER");

  useEffect(() => {
    let active = true;
    fetchExamQuestionAnalytics(examId)
      .then((result) => active && setData(result))
      .catch((err) => active && setError(getErrorMessage(err) || "Couldn't load the question breakdown."));
    return () => {
      active = false;
    };
  }, [examId]);

  const questions = data ? (order === "HARDEST" ? hardestFirst(data.questions) : data.questions) : [];

  return (
    <GlassCard padding="none" className="overflow-hidden">
      <div className="flex flex-col gap-3 border-b border-border px-5 pt-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="pb-3">
          <h2 className="font-heading text-lg font-semibold text-foreground">Question breakdown</h2>
          <p className="text-sm text-muted-foreground">
            {data
              ? `Across ${data.finishedAttempts} finished attempt${data.finishedAttempts === 1 ? "" : "s"}. Skipped questions count as zero.`
              : "How each question went."}
          </p>
        </div>
        {data && data.questions.length > 1 && (
          <SegmentedTabs items={ORDER_TABS} value={order} onChange={setOrder} label="Question order" className="border-b-0" />
        )}
      </div>

      {error ? (
        <p role="alert" className="px-5 py-8 text-sm text-destructive">
          {error}
        </p>
      ) : !data ? (
        <div className="flex justify-center py-10">
          <Spinner className="h-6 w-6 text-primary" />
        </div>
      ) : data.finishedAttempts === 0 ? (
        <p className="px-5 py-8 text-sm text-muted-foreground">No one has finished this exam yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase tracking-wide text-muted-foreground">
              <tr className="border-b border-border">
                <th scope="col" className="px-5 py-3 font-semibold">Question</th>
                <th scope="col" className="px-4 py-3 font-semibold text-right">Answered</th>
                <th scope="col" className="px-4 py-3 font-semibold text-right">Correct</th>
                <th scope="col" className="px-4 py-3 font-semibold">Average score</th>
                <th scope="col" className="px-5 py-3 font-semibold">Most picked wrong answer</th>
              </tr>
            </thead>
            <tbody>
              {questions.map((question) => (
                <QuestionRow key={question.questionId} question={question} total={data.finishedAttempts} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </GlassCard>
  );
}

function QuestionRow({ question, total }: { question: QuestionAnalyticsItem; total: number }) {
  const hard = isHardQuestion(question);
  const wrong = mostPickedWrongOption(question);
  return (
    <tr className="border-b border-border last:border-0 align-top">
      <th scope="row" className="max-w-sm px-5 py-3 font-normal">
        <span className="font-semibold text-foreground">Q{question.questionNumber}</span>
        {hard && <span className="ml-2 rounded bg-warning-soft px-1.5 py-0.5 text-xs font-semibold text-warning">Hard</span>}
        <span className="mt-0.5 block truncate text-muted-foreground" title={question.text}>
          {question.text}
        </span>
      </th>
      <td className="px-4 py-3 text-right tabular-nums">
        {question.answeredCount}/{total}
        {question.pendingCount > 0 && (
          <span className="block text-xs text-muted-foreground">{question.pendingCount} to grade</span>
        )}
      </td>
      <td className="px-4 py-3 text-right tabular-nums">{percent(question.correctRate)}</td>
      <td className="px-4 py-3">
        <div className="flex items-center gap-2">
          <div className="h-1.5 w-24 overflow-hidden rounded-full bg-muted" aria-hidden="true">
            <div
              className={cn("h-full rounded-full", hard ? "bg-warning" : "bg-primary")}
              style={{ width: `${Math.min(100, question.averageScorePercent ?? 0)}%` }}
            />
          </div>
          <span className="tabular-nums">{percent(question.averageScorePercent)}</span>
        </div>
      </td>
      <td className="px-5 py-3 text-muted-foreground">
        {wrong ? (
          <>
            <span className="text-foreground">{wrong.text}</span> · {wrong.pickedCount}
          </>
        ) : (
          "—"
        )}
      </td>
    </tr>
  );
}
