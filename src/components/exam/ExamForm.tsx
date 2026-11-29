import React from "react";
import { blockNonDigits } from "@/lib/utils";
import { GlassCard } from "@/components/ui/glass-card";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Select } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import type { ExamType, Subject } from "@/types";
import { ExamMarkingSettings } from "./ExamMarkingSettings";

interface ExamFormProps {
  exam: {
    name: string;
    description: string;
    scheduledAt: string;
    duration: number;
    type: ExamType;
    maxMarks: number;
    isPublished: boolean;
    isPublic?: boolean;
    examCode?: string;
    accessPassword?: string;
    hasAccessPassword?: boolean;
    negativeMarking?: boolean;
    negativeMarks?: number;
    subject?: Subject;
    instructions?: string;
  };
  onChange: (updates: Partial<ExamFormProps["exam"]>) => void;
}

const EXAM_TYPES: { label: string; value: ExamType }[] = [
  { label: "Midterm", value: "MIDTERM" },
  { label: "Final Exam", value: "FINAL" },
  { label: "Quiz", value: "QUIZ" },
  { label: "Assignment", value: "ASSIGNMENT" },
  { label: "Mock Exam", value: "MOCK" },
  { label: "JEE Main", value: "JEE_MAINS" },
  { label: "NEET", value: "NEET" },
  { label: "Custom", value: "CUSTOM" },
];

// Competitive formats deduct for wrong answers by default.
const NEGATIVE_MARKING_TYPES: ExamType[] = ["JEE_MAINS", "NEET"];

const SUBJECTS: { label: string; value: Subject }[] = [
  { label: "Mathematics", value: "MATHS" },
  { label: "Science", value: "SCIENCE" },
  { label: "History", value: "HISTORY" },
  { label: "Literature", value: "LITERATURE" },
  { label: "Art", value: "ART" },
  { label: "Music", value: "MUSIC" },
  { label: "Physical Education", value: "PHYSICAL_EDUCATION" },
];

import { toISTInputString, fromISTInputStringToISO } from "@/lib/date";

export function ExamForm({ exam, onChange }: ExamFormProps) {
  // Convert standard ISO date to datetime-local format in IST (+05:30)
  const scheduledDateString = toISTInputString(exam.scheduledAt);

  const handleDateChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.value) {
      onChange({ scheduledAt: "" });
      return;
    }
    // Convert IST datetime-local input back to full ISO string
    onChange({ scheduledAt: fromISTInputStringToISO(e.target.value) });
  };

  const generateRandomCode = () => {
    const chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
    let code = "EXM-";
    for (let i = 0; i < 6; i++) {
      code += chars.charAt(Math.floor(Math.random() * chars.length));
    }
    onChange({ examCode: code });
  };

  return (
    <GlassCard padding="lg" className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-[var(--text-primary)]">
          Exam Details & Settings
        </h2>
        <p className="text-[var(--text-muted)] text-sm mb-6 mt-1">
          Configure title, scheduling, search identifier, privacy password, and marking rules.
        </p>
      </div>

      <div className="space-y-5">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <div className="space-y-1.5 md:col-span-2">
            <Label htmlFor="title">Exam Title <span className="text-destructive">*</span></Label>
            <Input
              id="title"
              placeholder="e.g., Midterm: Algebra & Geometry"
              value={exam.name}
              onChange={(e) => onChange({ name: e.target.value })}
            />
          </div>

          {/* Exam Search Code / Identifier */}
          <div className="space-y-1.5 md:col-span-2">
            <Label htmlFor="examCode">Exam Search Code / Identifier</Label>
            <div className="flex gap-2">
              <Input
                id="examCode"
                placeholder="e.g., Np008, mock-test1, chem-term1"
                value={exam.examCode || ""}
                onChange={(e) => onChange({ examCode: e.target.value })}
                className="font-mono"
              />
              <Button type="button" variant="outline" size="sm" onClick={generateRandomCode}>
                Generate Code
              </Button>
            </div>
            <p className="text-[11px] text-[var(--text-muted)]">
              🔍 A quick identifier for your exam. Students can search for this exam using this code or by title (case-insensitive, e.g. &quot;np008&quot; or &quot;mock-test1&quot;).
            </p>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="examType">Exam Type <span className="text-destructive">*</span></Label>
            <Select
              id="examType"
              value={exam.type}
              onChange={(e) => {
                const type = e.target.value as ExamType;
                // Pre-fill JEE/NEET marking only while the teacher has not set it.
                if (NEGATIVE_MARKING_TYPES.includes(type) && !exam.negativeMarking) {
                  onChange({ type, negativeMarking: true, negativeMarks: 1 });
                } else {
                  onChange({ type });
                }
              }}
            >
              <option value="" disabled>Select Type...</option>
              {EXAM_TYPES.map((t) => (
                <option key={t.value} value={t.value}>{t.label}</option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="subject">Subject</Label>
            <Select
              id="subject"
              value={exam.subject || ""}
              onChange={(e) => onChange({ subject: (e.target.value || undefined) as Subject })}
            >
              <option value="">No Subject Specified</option>
              {SUBJECTS.map((s) => (
                <option key={s.value} value={s.value}>{s.label}</option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="scheduledAt">Scheduled Start Date & Time (IST) <span className="text-destructive">*</span></Label>
            <Input
              id="scheduledAt"
              type="datetime-local"
              value={scheduledDateString}
              onChange={handleDateChange}
            />
            <p className="text-[11px] text-[var(--text-muted)]">
              ℹ️ Time is in Indian Standard Time (IST, UTC+5:30). Students can take this exam at any time on or after this scheduled start time.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <Label htmlFor="duration">Duration (mins) <span className="text-destructive">*</span></Label>
              <Input
                id="duration"
                type="number"
                min="5"
                step="5"
                inputMode="numeric"
                onKeyDown={blockNonDigits}
                value={exam.duration || ""}
                onChange={(e) => onChange({ duration: parseInt(e.target.value) || 0 })}
                error={exam.duration !== undefined && exam.duration < 5 ? "Minimum duration is 5 mins" : undefined}
              />
            </div>
            <div className="space-y-1.5 flex flex-col justify-end">
              <Label className="text-[var(--text-muted)] text-xs">Total / Max Marks (Auto-Calculated)</Label>
              <div className="h-10 px-3 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-2)]/60 flex items-center justify-between">
                <span className="text-xs text-[var(--text-muted)]">Sum of all question marks</span>
                <span className="font-semibold text-foreground bg-indigo-600/30 border border-indigo-500/40 px-2.5 py-0.5 rounded-md text-sm">
                  {exam.maxMarks || 0} Marks
                </span>
              </div>
            </div>
          </div>
        </div>

        <ExamMarkingSettings
          negativeMarking={exam.negativeMarking}
          negativeMarks={exam.negativeMarks}
          onChange={onChange}
        />

        {/* Privacy, Public Exam & Access Password */}
        <div className="p-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-2)]/40 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <Label className="text-sm font-semibold text-[var(--text-primary)]">Exam Visibility & Access</Label>
              <p className="text-xs text-[var(--text-muted)]">
                Choose whether this exam is open to any student in the school, or protected with a secret password.
              </p>
            </div>
            <div className="inline-flex rounded-xl border border-[var(--border-default)] p-1 bg-[var(--surface-1)] shrink-0">
              <Button
                type="button"
                size="sm"
                variant={exam.isPublic !== false ? "secondary" : "ghost"}
                onClick={() => onChange({ isPublic: true })}
              >
                Public Exam
              </Button>
              <Button
                type="button"
                size="sm"
                variant={exam.isPublic === false ? "secondary" : "ghost"}
                onClick={() => onChange({ isPublic: false })}
              >
                Password Protected
              </Button>
            </div>
          </div>

          <p className="text-[11px] text-[var(--text-muted)]">
            💡 Teachers and Principals can switch an exam between Public and Password-Protected at any time in the future.
          </p>

          {exam.isPublic === false && (
            <div className="space-y-2 pt-2 border-t border-[var(--border-subtle)]">
              <div className="flex items-center justify-between">
                <Label htmlFor="accessPassword">Exam Access Password / Secret Key</Label>
                {exam.hasAccessPassword && (
                  <span className="text-xs bg-emerald-950/60 border border-emerald-500/30 text-success px-2 py-0.5 rounded font-medium">
                    Password configured
                  </span>
                )}
              </div>
              <Input
                id="accessPassword"
                type="password"
                placeholder={
                  exam.hasAccessPassword
                    ? "Leave blank to keep existing password, or enter new password"
                    : "e.g., SECRET-PASS-123"
                }
                value={exam.accessPassword || ""}
                onChange={(e) => onChange({ accessPassword: e.target.value })}
                className="font-mono tracking-wider"
              />
              <p className="text-xs text-[var(--text-muted)]">
                {exam.hasAccessPassword
                  ? "A secret password is configured for this exam. To change it, enter a new password above."
                  : "Students must enter this password to begin the exam."}
              </p>
            </div>
          )}
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="description">Short Description <span className="text-destructive">*</span></Label>
          <Textarea
            id="description"
            className="min-h-20"
            placeholder="A brief overview of what this exam evaluates..."
            value={exam.description}
            onChange={(e) => onChange({ description: e.target.value })}
          />
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="instructions">Student Instructions</Label>
          <Textarea
            id="instructions"
            placeholder="Any specific rules or instructions for students..."
            value={exam.instructions || ""}
            onChange={(e) => onChange({ instructions: e.target.value })}
          />
        </div>

        <div className="space-y-2">
          <Label>Publish Status</Label>
          <div className="inline-flex rounded-xl border border-[var(--border-default)] p-1 bg-[var(--surface-1)]">
            <Button
              type="button"
              size="sm"
              variant={exam.isPublished ? "ghost" : "secondary"}
              onClick={() => onChange({ isPublished: false })}
            >
              Draft
            </Button>
            <Button
              type="button"
              size="sm"
              variant={exam.isPublished ? "secondary" : "ghost"}
              onClick={() => onChange({ isPublished: true })}
            >
              Published
            </Button>
          </div>
          <p className="text-xs text-[var(--text-muted)]">
            Draft exams are visible only to you. Published exams are visible to students.
          </p>
        </div>
      </div>
    </GlassCard>
  );
}
