"use client";

import { useState, type FormEvent } from "react";
import { Loader2, Sparkles } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { aiApi, aiErrorMessage, draftToQuestionCreate } from "@/lib/api/ai";
import { useQuestionStore } from "@/stores/useQuestionStore";
import type { Question } from "@/types";
import type { Difficulty, GeneratedQuestionType, QuestionDraft } from "@/types/ai";
import { QuestionDraftCard } from "./QuestionDraftCard";

const TYPES: { value: GeneratedQuestionType; label: string }[] = [
  { value: "MULTIPLE_CHOICE", label: "Multiple choice" },
  { value: "TRUE_FALSE", label: "True / False" },
  { value: "SHORT_ANSWER", label: "Short answer" },
  { value: "ESSAY", label: "Essay" },
];

interface QuestionGeneratorProps {
  examId: string;
  /** Number of questions already on the exam, used for numbering accepted drafts. */
  existingCount: number;
  onAccepted?: (question: Question) => void;
}

export function QuestionGenerator({ examId, existingCount, onAccepted }: QuestionGeneratorProps) {
  const createQuestion = useQuestionStore((s) => s.createQuestion);
  const [topic, setTopic] = useState("");
  const [count, setCount] = useState(3);
  const [types, setTypes] = useState<GeneratedQuestionType[]>(["MULTIPLE_CHOICE"]);
  const [difficulty, setDifficulty] = useState<Difficulty>("MEDIUM");
  const [marks, setMarks] = useState(2);
  const [sourceText, setSourceText] = useState("");
  const [drafts, setDrafts] = useState<QuestionDraft[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [savingId, setSavingId] = useState<string | null>(null);
  const [accepted, setAccepted] = useState(0);

  const toggleType = (value: GeneratedQuestionType) =>
    setTypes((current) =>
      current.includes(value) ? current.filter((t) => t !== value) : [...current, value],
    );

  const generate = async (event: FormEvent) => {
    event.preventDefault();
    if (topic.trim().length < 3) {
      setError("Enter a topic of at least 3 characters.");
      return;
    }
    if (types.length === 0) {
      setError("Choose at least one question type.");
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const result = await aiApi.generateQuestions({
        examId,
        topic: topic.trim(),
        count,
        questionTypes: types,
        difficulty,
        marksPerQuestion: marks,
        sourceText: sourceText.trim() || undefined,
      });
      setDrafts(result.drafts);
      setWarnings(result.warnings);
    } catch (err) {
      setError(aiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const accept = async (draft: QuestionDraft) => {
    setSavingId(draft.draftId);
    const payload = draftToQuestionCreate(draft, examId, existingCount + accepted + 1);
    const result = await createQuestion(payload);
    setSavingId(null);
    if (result.success && result.data) {
      setAccepted((n) => n + 1);
      setDrafts((list) => list.filter((d) => d.draftId !== draft.draftId));
      toast.success("Question added to the exam");
      onAccepted?.(result.data);
    } else {
      toast.error(result.error ?? "Could not add the question");
    }
  };

  const reject = (draftId: string) => setDrafts((list) => list.filter((d) => d.draftId !== draftId));

  return (
    <section className="space-y-4" aria-label="AI question generator">
      <form onSubmit={generate} className="grid gap-3 sm:grid-cols-2">
        <label className="space-y-1 text-sm sm:col-span-2">
          <span className="text-[var(--text-secondary)]">Topic</span>
          <input
            value={topic}
            maxLength={300}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="e.g. Photosynthesis and the light reactions"
            className="w-full rounded-xl border border-[var(--border-default)] bg-white/[0.04] px-3 py-2 text-sm text-[var(--text-primary)]"
          />
        </label>
        <fieldset className="space-y-1 text-sm sm:col-span-2">
          <legend className="text-[var(--text-secondary)]">Question types</legend>
          <div className="flex flex-wrap gap-3">
            {TYPES.map((t) => (
              <label key={t.value} className="flex items-center gap-1.5">
                <input type="checkbox" checked={types.includes(t.value)} onChange={() => toggleType(t.value)} />
                {t.label}
              </label>
            ))}
          </div>
        </fieldset>
        <label className="space-y-1 text-sm">
          <span className="text-[var(--text-secondary)]">How many</span>
          <input type="number" min={1} max={10} value={count} onChange={(e) => setCount(Number(e.target.value))}
            className="w-full rounded-xl border border-[var(--border-default)] bg-white/[0.04] px-3 py-2" />
        </label>
        <label className="space-y-1 text-sm">
          <span className="text-[var(--text-secondary)]">Marks each</span>
          <input type="number" min={1} max={20} value={marks} onChange={(e) => setMarks(Number(e.target.value))}
            className="w-full rounded-xl border border-[var(--border-default)] bg-white/[0.04] px-3 py-2" />
        </label>
        <label className="space-y-1 text-sm">
          <span className="text-[var(--text-secondary)]">Difficulty</span>
          <select value={difficulty} onChange={(e) => setDifficulty(e.target.value as Difficulty)}
            className="w-full rounded-xl border border-[var(--border-default)] bg-transparent px-3 py-2">
            <option value="EASY">Easy</option>
            <option value="MEDIUM">Medium</option>
            <option value="HARD">Hard</option>
          </select>
        </label>
        <label className="space-y-1 text-sm sm:col-span-2">
          <span className="text-[var(--text-secondary)]">Source notes (optional)</span>
          <Textarea value={sourceText} maxLength={12000} onChange={(e) => setSourceText(e.target.value)}
            placeholder="Paste lesson notes to ground the questions" />
        </label>
        {error && <p role="alert" className="text-sm text-red-400 sm:col-span-2">{error}</p>}
        <div className="sm:col-span-2">
          <Button type="submit" variant="primary" disabled={loading}>
            {loading ? <Loader2 className="animate-spin" /> : <Sparkles />}
            {loading ? "Generating…" : "Generate drafts"}
          </Button>
        </div>
      </form>
      {warnings.length > 0 && (
        <ul className="list-disc pl-5 text-xs text-amber-300">
          {warnings.map((w) => <li key={w}>{w}</li>)}
        </ul>
      )}
      <div className="space-y-3">
        {drafts.map((draft, index) => (
          <QuestionDraftCard key={draft.draftId} draft={draft} index={index}
            busy={savingId !== null} onAccept={accept} onReject={reject} />
        ))}
      </div>
    </section>
  );
}
