"use client";

import { useEffect, useState } from "react";
import { humanizeEnum } from "@/lib/format";
import { Library, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { GlassCard } from "@/components/ui/glass-card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Spinner } from "@/components/ui/loading";
import { LoadError } from "@/components/ui/load-error";
import { QuestionBankFilters } from "./QuestionBankFilters";
import { useAsyncData } from "@/hooks/useAsyncData";
import { getErrorMessage } from "@/lib/error";
import { DIFFICULTY_BADGE } from "@/lib/question-difficulty";
import {
  copyQuestionsToExam,
  fetchQuestionBank,
  fetchQuestionBankCategories,
  type QuestionBankFilters as Filters,
} from "@/lib/api/question-bank";

interface QuestionBankPickerProps {
  examId: string;
  onCopied: (count: number) => void;
}

/** Browse questions from exams the caller manages and copy a selection into this exam. */
export function QuestionBankPicker({ examId, onCopied }: QuestionBankPickerProps) {
  const [filters, setFilters] = useState<Filters>({});
  const [debounced, setDebounced] = useState<Filters>({});
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [section, setSection] = useState("");
  const [copying, setCopying] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(filters), 300);
    return () => clearTimeout(timer);
  }, [filters]);

  const categories = useAsyncData(fetchQuestionBankCategories, []);
  const bank = useAsyncData(() => fetchQuestionBank(debounced), [debounced]);
  // Questions already in this exam cannot usefully be copied into it again.
  const items = (bank.data ?? []).filter((q) => q.examId !== examId);

  const toggle = (id: string) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const copy = async () => {
    setCopying(true);
    try {
      const created = await copyQuestionsToExam(examId, [...selected], section);
      toast.success(`Added ${created.length} question${created.length === 1 ? "" : "s"} to the exam.`);
      setSelected(new Set());
      onCopied(created.length);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setCopying(false);
    }
  };

  return (
    <div className="space-y-6">
      <QuestionBankFilters filters={filters} categories={categories.data ?? []} onChange={setFilters} />

      {bank.loading ? (
        <div className="flex min-h-[20vh] items-center justify-center" role="status" aria-label="Loading question bank">
          <Spinner className="h-8 w-8 border-4" />
        </div>
      ) : bank.error ? (
        <LoadError title="We couldn’t load the question bank" message={bank.error} onRetry={() => void bank.reload()} />
      ) : items.length === 0 ? (
        <EmptyState icon={Library} title="No matching questions" description="Questions from your other exams appear here." />
      ) : (
        <ul className="space-y-2" aria-label="Question bank">
          {items.map((q) => (
            <li key={q.id}>
              <GlassCard padding="sm" className="flex items-start gap-3">
                <input
                  type="checkbox"
                  className="mt-1"
                  aria-label={`Select question: ${q.text}`}
                  checked={selected.has(q.id)}
                  onChange={() => toggle(q.id)}
                />
                <div className="min-w-0 flex-1 space-y-1">
                  <p className="text-sm text-[var(--text-primary)]">{q.text}</p>
                  <div className="flex flex-wrap gap-1.5 text-xs">
                    <Badge variant="neutral">{humanizeEnum(q.questionType)}</Badge>
                    <Badge variant="default">{q.marks} marks</Badge>
                    {q.difficulty && <Badge variant={DIFFICULTY_BADGE[q.difficulty]}>{q.difficulty}</Badge>}
                    {q.category && <Badge variant="info">{q.category}</Badge>}
                    <span className="text-[var(--text-muted)]">from {q.examName}</span>
                  </div>
                </div>
              </GlassCard>
            </li>
          ))}
        </ul>
      )}

      <div className="flex flex-col sm:flex-row sm:items-end gap-3 border-t border-[var(--border-subtle)] pt-4">
        <div className="space-y-1.5 sm:max-w-xs">
          <Label htmlFor="bank-target-section">Target section (optional)</Label>
          <Input
            id="bank-target-section"
            placeholder="Section A"
            value={section}
            onChange={(e) => setSection(e.target.value)}
          />
        </div>
        <Button variant="primary" onClick={copy} disabled={selected.size === 0 || copying}>
          {copying && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
          Add {selected.size || ""} selected to exam
        </Button>
      </div>
    </div>
  );
}
