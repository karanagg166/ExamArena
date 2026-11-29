"use client";

import { useId, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/axios";
import type { Question } from "@/types";

type Criterion = NonNullable<Question["gradingRubric"]>[number];

export function RubricEditor({
  question,
  onSaved,
}: {
  question: Question;
  onSaved: (question: Question) => void;
}) {
  const id = useId();
  const [editing, setEditing] = useState(false);
  const [reference, setReference] = useState(question.referenceAnswer ?? "");
  const [criteria, setCriteria] = useState<Criterion[]>(question.gradingRubric ?? []);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const total = criteria.reduce((sum, item) => sum + Math.round(item.marks * 100), 0);
  const totalMatches = !criteria.length || total === question.marks * 100;

  function begin() {
    setReference(question.referenceAnswer ?? "");
    setCriteria(question.gradingRubric ?? []);
    setError("");
    setEditing(true);
  }

  function update(index: number, changes: Partial<Criterion>) {
    setCriteria((current) => current.map((item, i) => i === index ? { ...item, ...changes } : item));
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const rubric = criteria.map((item) => ({ ...item, criterion: item.criterion.trim() }));
    const uniqueNames = new Set(rubric.map((item) => item.criterion.toLowerCase()));
    if (!totalMatches || uniqueNames.size !== rubric.length || rubric.some(
      (item) => !item.criterion || !Number.isFinite(item.marks) || item.marks <= 0,
    )) {
      setError("Enter unique criterion names and positive marks that add up to the question total.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      const { data } = await api.patch<Question>(`/api/v1/questions/${question.id}`, {
        referenceAnswer: reference.trim() || null,
        gradingRubric: rubric,
      });
      onSaved(data);
      setEditing(false);
    } catch {
      setError("Could not save the rubric. Check the criteria and try again.");
    } finally {
      setSaving(false);
    }
  }

  if (!editing) {
    return <Button type="button" variant="outline" size="sm" onClick={begin}>Edit grading rubric</Button>;
  }

  return (
    <form onSubmit={save} className="space-y-4 rounded-xl border border-[var(--border-default)] p-4">
      <div className="space-y-1">
        <Label htmlFor={`${id}-reference`}>Reference answer</Label>
        <Textarea
          id={`${id}-reference`}
          value={reference}
          onChange={(event) => setReference(event.target.value)}
          rows={3}
        />
      </div>
      <p aria-live="polite" className="text-sm text-[var(--text-muted)]">
        Rubric marks {total / 100} / {question.marks}
      </p>
      {criteria.map((item, index) => (
        <fieldset key={index} className="grid gap-3 rounded-lg border border-[var(--border-default)] p-3 sm:grid-cols-[1fr_7rem]">
          <legend className="px-1 text-sm">Criterion {index + 1}</legend>
          <div className="space-y-1">
            <Label htmlFor={`${id}-name-${index}`}>Criterion name</Label>
            <Input id={`${id}-name-${index}`} value={item.criterion} maxLength={200} required
              onChange={(event) => update(index, { criterion: event.target.value })} />
          </div>
          <div className="space-y-1">
            <Label htmlFor={`${id}-marks-${index}`}>Marks</Label>
            <Input id={`${id}-marks-${index}`} type="number" min={0.01} max={question.marks} step={0.01}
              value={item.marks || ""} required onChange={(event) => update(index, { marks: Number(event.target.value) })} />
          </div>
          <div className="space-y-1 sm:col-span-2">
            <Label htmlFor={`${id}-description-${index}`}>What earns credit</Label>
            <Textarea id={`${id}-description-${index}`} rows={2} value={item.description ?? ""} maxLength={1000}
              onChange={(event) => update(index, { description: event.target.value })} />
          </div>
          <Button type="button" variant="ghost" size="sm" className="justify-self-start"
            aria-label={`Remove criterion ${index + 1}`}
            onClick={() => setCriteria((current) => current.filter((_, i) => i !== index))}>
            Remove
          </Button>
        </fieldset>
      ))}
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="outline" size="sm" disabled={saving || criteria.length >= 12}
          onClick={() => setCriteria((current) => [...current, { criterion: "", marks: 0 }])}>
          Add criterion
        </Button>
        <Button type="submit" size="sm" disabled={saving || !totalMatches}>
          {saving ? "Saving…" : "Save rubric"}
        </Button>
        <Button type="button" variant="ghost" size="sm" disabled={saving} onClick={() => setEditing(false)}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
