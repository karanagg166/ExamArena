"use client";

import React, { useState, useEffect } from 'react';
import { useRouter, useParams } from 'next/navigation';
import { PageHeader } from '@/components/ui/page-header';
import { GlassCard } from '@/components/ui/glass-card';
import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import { api } from '@/lib/axios';
import { AlertCircle, CheckCircle2, Globe, Lock } from 'lucide-react';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { FormMessage } from '@/components/ui/form-message';
import { Spinner } from '@/components/ui/loading';
import { useAttemptEngine } from '@/hooks/useAttemptEngine';
import { getErrorMessage } from '@/lib/error';
import type { Exam } from '@/types';
import { isAttemptFinished, studentExamHref } from '@/lib/attempt-status';

export default function ExamStartPage() {
  const { examId } = useParams();
  const router = useRouter();
  const [exam, setExam] = useState<Exam | null>(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [examCodeInput, setExamCodeInput] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [alreadyAttempted, setAlreadyAttempted] = useState(false);

  const { initializeAttempt } = useAttemptEngine();

  useEffect(() => {
    const fetchExam = async () => {
      try {
        const res = await api.get(`/api/v1/exams/${examId}`);
        setExam(res.data);

        // Already finished (submitted/graded/expired)? Show the result path.
        // An in-progress attempt resumes directly, without re-entering the
        // access password.
        try {
          const studentExamsRes = await api.get('/api/v1/exams/student');
          const match = Array.isArray(studentExamsRes.data)
            ? studentExamsRes.data.find((e: { id: string }) => e.id === examId)
            : undefined;
          if (isAttemptFinished(match?.studentStatus)) {
            setAlreadyAttempted(true);
          } else if (match?.studentStatus === "IN_PROGRESS" && match.attemptId) {
            router.replace(studentExamHref(examId as string, match.studentStatus));
          }
        } catch {
          // Non-fatal: /attempts/start reports an existing attempt anyway.
        }
      } catch {
        setError("Failed to load exam details. It may not exist or not be published.");
      } finally {
        setLoading(false);
      }
    };
    if (examId) fetchExam();
  }, [examId, router]);

  const handleStart = async () => {
    if (!accepted) return;
    if (exam && exam.isPublic === false && !examCodeInput.trim()) {
      setError("Please enter the secret exam code provided by your teacher.");
      return;
    }
    
    setStarting(true);
    setError(null);
    try {
      // Create attempt backend side with optional examCode
      const res = await api.post('/api/v1/attempts/start', {
        examId,
        accessPassword: examCodeInput.trim() || undefined,
      });
      const attemptData = res.data; // StudentExamResponse

      if (isAttemptFinished(attemptData.status)) {
        setAlreadyAttempted(true);
        setStarting(false);
        return;
      }

      // Initialize local state
      initializeAttempt(
         examId as string, 
         attemptData.id, 
         attemptData.answers, 
         attemptData.startedAt,
         exam?.duration ? exam.duration * 60 : undefined // Assuming duration is in minutes in DB
      );

      // Force full screen
      try {
          if (document.documentElement.requestFullscreen) {
              await document.documentElement.requestFullscreen();
          }
      } catch (fsErr) {
          console.warn("Fullscreen request failed", fsErr);
      }

      router.push(`/student/exams/${examId}/attempt`);
    } catch (err: unknown) {
        setError(getErrorMessage(err) || "Failed to start the exam. You might have already submitted it.");
        setStarting(false);
    }
  };

  if (loading) {
    return (
      <div className="page-shell flex min-h-[60vh] items-center justify-center">
        <Spinner className="h-6 w-6" label="Loading exam details" />
      </div>
    );
  }

  if (alreadyAttempted) {
    return (
      <div className="page-shell">
        <GlassCard padding="lg" className="mx-auto max-w-xl">
          <CheckCircle2 className="h-6 w-6 text-success" aria-hidden="true" />
          <h1 className="mt-3 font-heading text-2xl font-semibold text-foreground">You’ve already sat this exam</h1>
          <p className="mt-2 text-muted-foreground">
            Your answers were submitted, and each exam can only be taken once. Your result appears once your teacher releases it.
          </p>
          <div className="mt-6 flex flex-wrap gap-2">
            <Button onClick={() => router.push(`/student/exams/${examId}/result`)}>View result</Button>
            <Button variant="outline" onClick={() => router.push('/dashboard')}>Back to home</Button>
          </div>
        </GlassCard>
      </div>
    );
  }

  if (!exam) {
    return (
      <div className="page-shell">
        <GlassCard padding="lg" className="mx-auto max-w-xl" role="alert">
          <AlertCircle className="h-6 w-6 text-destructive" aria-hidden="true" />
          <h1 className="mt-3 font-heading text-2xl font-semibold text-foreground">We couldn’t open this exam</h1>
          <p className="mt-2 text-muted-foreground">{error || "Failed to load exam details. It may not exist or not be published."}</p>
          <Button className="mt-6" onClick={() => router.push('/student/exams')}>Back to my exams</Button>
        </GlassCard>
      </div>
    );
  }

  const questionCount = exam.questionCount ?? exam.questions?.length ?? 0;
  const facts = [
    { label: "Time allowed", value: `${exam.duration} min` },
    { label: "Maximum marks", value: String(exam.maxMarks) },
    { label: "Questions", value: String(questionCount) },
    { label: "Type", value: exam.type.replace(/_/g, " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase()) },
  ];

  return (
    <div className="page-shell">
      <div className="mx-auto max-w-3xl space-y-8">
        <PageHeader
          title={exam.name}
          subtitle="Read the instructions, then begin when you are ready. The clock starts when you press Begin exam."
        />

        <dl className="grid grid-cols-2 overflow-hidden rounded-lg border border-border bg-card sm:grid-cols-4">
          {facts.map((f, i) => (
            <div
              key={f.label}
              className={`px-4 py-3.5 ${i % 2 === 1 ? "border-l border-border" : ""} ${i >= 2 ? "border-t border-border sm:border-t-0" : ""} ${i === 2 ? "sm:border-l" : ""}`}
            >
              <dt className="text-xs text-muted-foreground">{f.label}</dt>
              <dd className="mt-0.5 text-lg font-semibold tabular-nums text-foreground">{f.value}</dd>
            </div>
          ))}
        </dl>

        <section aria-labelledby="instructions-title" className="space-y-3">
          <h2 id="instructions-title" className="section-title">Instructions from your teacher</h2>
          <div className="whitespace-pre-wrap rounded-lg border border-border bg-card p-5 text-[0.9375rem] leading-relaxed text-foreground">
            {exam.instructions || "No specific instructions provided by the teacher. Please answer all questions to the best of your ability."}
          </div>
          {exam.negativeMarking && exam.negativeMarks > 0 && (
            <p className="text-sm text-muted-foreground">
              Wrong objective answers lose <span className="font-semibold text-foreground">{exam.negativeMarks}</span> marks each. Leaving a question blank costs nothing.
            </p>
          )}
        </section>

        <section aria-labelledby="conditions-title" className="space-y-3">
          <h2 id="conditions-title" className="section-title">Exam conditions</h2>
          <ul className="divide-y divide-border rounded-lg border border-border bg-card text-[0.9375rem] text-foreground">
            {[
              "The exam runs in full screen.",
              "Leaving the window or switching tabs is recorded as a warning. After 3 warnings the exam is submitted for you.",
              "When the clock reaches zero, your answers are submitted automatically.",
              "Answers save as you go. If your connection drops they are kept on this device, but you need to be online to submit.",
            ].map((c) => (
              <li key={c} className="flex gap-3 px-5 py-3">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
                {c}
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="access-title" className="space-y-3">
          <h2 id="access-title" className="section-title">Access</h2>
          <p className="flex items-center gap-2 text-sm text-foreground">
            {exam.isPublic !== false ? (
              <><Globe className="h-4 w-4 text-muted-foreground" aria-hidden="true" /> Public Exam: open to students in your school.</>
            ) : (
              <><Lock className="h-4 w-4 text-warning" aria-hidden="true" /> Code-Protected Exam: your teacher will give you the password.</>
            )}
          </p>

          {exam.isPublic === false && (
            <div className="max-w-sm space-y-1.5">
              <Label htmlFor="exam-code-input">Enter exam access password</Label>
              <Input
                id="exam-code-input"
                type="password"
                autoComplete="off"
                value={examCodeInput}
                onChange={(e) => setExamCodeInput(e.target.value)}
                className="h-11 tracking-wider"
              />
            </div>
          )}
        </section>

        <FormMessage type="error" message={error ?? undefined} />

        <div className="space-y-5 border-t border-border pt-6">
          <label className="flex cursor-pointer items-start gap-3 rounded-md border border-border bg-card p-4 transition-colors hover:border-input">
            <Checkbox
              checked={accepted}
              onCheckedChange={(c: boolean | 'indeterminate') => setAccepted(c === true)}
              className="mt-0.5 shrink-0"
            />
            <span className="text-[0.9375rem] leading-relaxed text-foreground">
              I have read the instructions and conditions, and I will do this exam on my own.
            </span>
          </label>

          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Button variant="ghost" onClick={() => router.push('/student/exams')} disabled={starting}>
              Not now
            </Button>
            <Button size="lg" className="min-w-40" disabled={!accepted || starting} onClick={handleStart}>
              {starting ? (
                <>
                  <Spinner className="h-4 w-4 border-primary-foreground/40 border-t-primary-foreground" label="Starting" />
                  Starting
                </>
              ) : "Begin exam"}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
