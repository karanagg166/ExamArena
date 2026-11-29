"use client";

import React, { useEffect, useState } from 'react';
import { useRouter, useParams } from 'next/navigation';
import { Spinner } from '@/components/ui/loading';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { useAttemptStore } from '@/stores/useAttemptStore';
import { api } from '@/lib/axios';
import { CheckCircle2, Clock, ArrowRight, Award, Check } from 'lucide-react';
import type { Exam, StudentExam } from '@/types';

export default function ExamResultPage() {
    const { examId } = useParams<{ examId: string }>();
    const router = useRouter();
    const [exam, setExam] = useState<Exam | null>(null);
    const [attempt, setAttempt] = useState<StudentExam | null>(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        // Ensure active timer is cleared
        useAttemptStore.getState().clearAttempt();

        const loadExamAndAttempt = async () => {
            if (!examId) return;
            try {
                const [examRes, studentExamsRes] = await Promise.all([
                    api.get(`/api/v1/exams/${examId}`).catch(() => null),
                    api.get('/api/v1/exams/student').catch(() => null),
                ]);

                if (examRes?.data) {
                    setExam(examRes.data);
                }

                if (studentExamsRes?.data && Array.isArray(studentExamsRes.data)) {
                    const match = studentExamsRes.data.find((e: { id: string; attemptId?: string }) => e.id === examId);
                    if (match?.attemptId) {
                        const attRes = await api.get(`/api/v1/attempts/${match.attemptId}`).catch(() => null);
                        if (attRes?.data) {
                            setAttempt(attRes.data);
                        }
                    }
                }
            } catch (e) {
                console.error("Error loading result details:", e);
            } finally {
                setLoading(false);
            }
        };

        void loadExamAndAttempt();
    }, [examId]);

    const isReleased = exam?.isResultsReleased ?? attempt?.isResultsReleased ?? false;
    const isExpired = attempt?.status === "EXPIRED";
    const marks = typeof attempt?.marksObtained === "number" ? attempt.marksObtained : null;
    const statusLabel = attempt?.status === "GRADED" ? "Graded" : isExpired ? "Time expired" : "Submitted";

    if (loading) {
        return (
            <div className="page-shell flex min-h-[60vh] items-center justify-center">
                <Spinner className="h-6 w-6" label="Loading your result" />
            </div>
        );
    }

    const percentage = exam && exam.maxMarks > 0 && marks !== null ? `${((marks / exam.maxMarks) * 100).toFixed(1)}%` : "N/A";

    return (
        <div className="page-shell">
            <div className="mx-auto max-w-3xl space-y-8">
                <section className="rounded-lg border border-border bg-card p-6 sm:p-8">
                    <p className="flex items-center gap-2 text-sm font-semibold text-muted-foreground">
                        {isReleased ? <Award className="h-4 w-4" aria-hidden="true" /> : <CheckCircle2 className="h-4 w-4 text-success" aria-hidden="true" />}
                        {exam?.name ?? "Your exam"}
                    </p>
                    <h1 className="mt-2 font-heading text-2xl font-semibold text-foreground sm:text-[1.75rem]">
                        {isReleased ? "Exam results released" : isExpired ? "Exam time expired" : "Exam submitted successfully"}
                    </h1>
                    <p className="mt-2 max-w-[60ch] leading-relaxed text-muted-foreground">
                        {isReleased
                            ? "Your teacher has marked this exam and released the results. Your score and a question-by-question breakdown are below."
                            : isExpired
                              ? "Time ran out. Everything you saved before the deadline was submitted automatically and will be marked."
                              : "Your submission has been securely recorded. You’ll see your score and the answer key here once your teacher releases the results."}
                    </p>

                    {isReleased && attempt && exam && (
                        <dl className="mt-6 grid grid-cols-2 gap-px overflow-hidden rounded-md border border-border bg-border sm:grid-cols-3">
                            <div className="bg-card px-4 py-3">
                                <dt className="text-xs text-muted-foreground">Score Obtained</dt>
                                <dd className="mt-0.5 text-xl font-semibold tabular-nums text-foreground">
                                    {marks ?? "—"} <span className="text-sm font-normal text-muted-foreground">/ {exam.maxMarks}</span>
                                </dd>
                            </div>
                            <div className="bg-card px-4 py-3">
                                <dt className="text-xs text-muted-foreground">Percentage</dt>
                                <dd className="mt-0.5 text-xl font-semibold tabular-nums text-foreground">{percentage}</dd>
                            </div>
                            <div className="col-span-2 bg-card px-4 py-3 sm:col-span-1">
                                <dt className="text-xs text-muted-foreground">Status</dt>
                                <dd className="mt-1">
                                    <Badge variant={attempt.status === "GRADED" ? "success" : "info"}>{statusLabel}</Badge>
                                </dd>
                            </div>
                        </dl>
                    )}

                    {!isReleased && (
                        <p className="mt-6 flex items-center gap-2 rounded-md bg-muted px-4 py-3 text-sm text-foreground">
                            <Clock className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
                            Results and the answer key are waiting for your teacher to release them.
                        </p>
                    )}

                    <div className="mt-6 border-t border-border pt-6">
                        <Button onClick={() => router.push('/student/exams')}>
                            Back to my exams <ArrowRight aria-hidden="true" />
                        </Button>
                    </div>
                </section>

                {isReleased && exam?.questions && exam.questions.length > 0 && (
                    <section aria-labelledby="breakdown-title" className="space-y-4">
                        <h2 id="breakdown-title" className="section-title">Answer key and explanations</h2>

                        {exam.questions.map((q, idx) => {
                            const studentAns = (attempt?.answers || []).find((a) => a.questionId === q.id);
                            const selectedOptIds = new Set(studentAns?.selectedOptions?.map((o) => o.optionId) || []);
                            const isAttempted = Boolean(
                              (studentAns?.selectedOptions && studentAns.selectedOptions.length > 0) ||
                              (studentAns?.textAnswer && studentAns.textAnswer.trim() !== "")
                            );
                            const correctness = studentAns?.isCorrect;
                            const marksAwarded = studentAns?.marksAwarded ?? 0;

                            return (
                                <article key={q.id} className="rounded-lg border border-border bg-card">
                                    <header className="flex flex-col gap-2 border-b border-border px-5 py-4 sm:flex-row sm:items-start sm:justify-between">
                                        <div className="min-w-0">
                                            <p className="text-xs font-semibold text-muted-foreground">
                                                Question {idx + 1}
                                                {q.questionType === "MULTIPLE_SELECT" && " · more than one answer, partial marks"}
                                            </p>
                                            <p className="mt-1 text-[0.9375rem] leading-relaxed text-foreground">{q.text}</p>
                                        </div>
                                        <div className="shrink-0">
                                            {correctness === "FULLY_CORRECT" && (
                                              <Badge variant="success"><Check aria-hidden="true" /> Correct · +{marksAwarded}</Badge>
                                            )}
                                            {correctness === "PARTIALLY_CORRECT" && (
                                              <Badge variant="warning">Partly correct · {marksAwarded} / {q.marks}</Badge>
                                            )}
                                            {correctness === "INCORRECT" && isAttempted && (
                                              <Badge variant="danger">Incorrect · {marksAwarded < 0 ? `${marksAwarded}` : "0"} / {q.marks}</Badge>
                                            )}
                                            {!isAttempted && (
                                              <Badge variant="neutral">Not answered · 0 / {q.marks}</Badge>
                                            )}
                                        </div>
                                    </header>

                                    {q.options && q.options.length > 0 && (
                                        <ul className="space-y-1.5 px-5 py-4">
                                            {q.options.map((opt) => {
                                                const isSelected = selectedOptIds.has(opt.id);
                                                const isCorrect = opt.isCorrect;
                                                let itemStyle = "border-border text-foreground";
                                                let note: string | null = null;
                                                if (isSelected && isCorrect) {
                                                    itemStyle = "border-success/50 bg-success-soft text-foreground";
                                                    note = "Your answer, correct";
                                                } else if (isSelected && !isCorrect) {
                                                    itemStyle = "border-destructive/50 bg-danger-soft text-foreground";
                                                    note = "Your answer";
                                                } else if (!isSelected && isCorrect) {
                                                    itemStyle = "border-dashed border-success/60 text-foreground";
                                                    note = "Correct answer";
                                                }

                                                return (
                                                    <li key={opt.id} className={`flex items-center justify-between gap-3 rounded-md border px-3 py-2 text-sm ${itemStyle}`}>
                                                        <span className="flex items-center gap-2.5">
                                                            <span className="font-semibold text-muted-foreground">{String.fromCharCode(64 + (opt.optionNumber || 1))}</span>
                                                            {opt.text}
                                                        </span>
                                                        {note && (
                                                            <span className={`shrink-0 text-xs font-semibold ${isCorrect ? "text-success" : "text-destructive"}`}>{note}</span>
                                                        )}
                                                    </li>
                                                );
                                            })}
                                        </ul>
                                    )}

                                    {q.explanation && (
                                        <p className="border-t border-border px-5 py-3 text-sm leading-relaxed text-muted-foreground">
                                            <span className="font-semibold text-foreground">Explanation. </span>
                                            {q.explanation}
                                        </p>
                                    )}
                                </article>
                            );
                        })}
                    </section>
                )}
            </div>
        </div>
    );
}
