"use client";

import React, { useState, useCallback, useMemo, useRef, useEffect } from 'react';
import { useRouter, useParams } from 'next/navigation';
import { useAttemptEngine } from '@/hooks/useAttemptEngine';
import { useAttemptStore } from '@/stores/useAttemptStore';
import { api, ATTEMPT_REQUEST_TIMEOUT_MS } from '@/lib/axios';
import { AttemptQuestion } from '@/components/attempt/AttemptQuestion';
import { AttemptSummary } from '@/components/attempt/AttemptSummary';
import { ExamTimer } from '@/components/attempt/ExamTimer';
import { DraftStatusBadge } from '@/components/attempt/DraftStatusBadge';
import { ConfirmSubmitDialog } from '@/components/attempt/ConfirmSubmitDialog';
import { Button } from '@/components/ui/button';
import { ChevronRight, ChevronLeft, Send, AlertCircle, Maximize, PanelRightOpen, PanelRightClose, X, LayoutGrid } from 'lucide-react';
import { Spinner } from '@/components/ui/loading';
import { cn } from '@/lib/utils';
import { useProctoring } from '@/hooks/useProctoring';
import { useDraftAutosave } from '@/hooks/useDraftAutosave';
import { useAttemptSession } from '@/hooks/useAttemptSession';
import { ProctoringWarning } from '@/components/attempt/ProctoringWarning';
import { toast } from 'sonner';
import type { Question } from '@/types';
import { getErrorMessage } from '@/lib/error';
import { buildSubmitAnswers, countUnanswered, isAttemptClosedError, MAX_PROCTORING_WARNINGS } from '@/lib/attempt-status';

export default function ExamAttemptPage() {
    const { examId } = useParams<{ examId: string }>();
    const router = useRouter();
    const {
        attemptId,
        status,
        activeQuestionId,
        setActiveQuestion,
        answers,
        submitAttemptLocal,
    } = useAttemptEngine();

    const [submitting, setSubmitting] = useState(false);
    const [sidebarOpen, setSidebarOpen] = useState(true);
    const [mobilePaletteOpen, setMobilePaletteOpen] = useState(false);
    const [showConfirmSubmit, setShowConfirmSubmit] = useState(false);
    const [warningVisible, setWarningVisible] = useState(false);
    const [warningReason, setWarningReason] = useState("");
    const [warningDisplayCount, setWarningDisplayCount] = useState(0);
    const submittingRef = useRef(false);

    const goToResult = useCallback(() => {
        submitAttemptLocal();
        router.replace(`/student/exams/${examId}/result`);
    }, [submitAttemptLocal, router, examId]);

    const { draftStatus, flushDraft, syncRevision } = useDraftAutosave({
        attemptId,
        status,
        submitting,
        submittingRef,
        onAttemptClosed: goToResult,
    });

    const { exam, loading, error, initialWarningCount } = useAttemptSession({
        examId,
        disabled: submitting || status === 'SUBMITTED',
        syncRevision,
        onFinished: goToResult,
        onMissing: () => router.replace(`/student/exams/${examId}/start`),
    });

    const handleWarning = useCallback((count: number, reason: string) => {
        setWarningReason(reason);
        setWarningDisplayCount(count);
        setWarningVisible(true);
    }, []);

    /** Resolves to false when the submit failed and may be retried. */
    const handleSubmit = useCallback(async (): Promise<boolean> => {
        if (!attemptId || submittingRef.current) return false;
        submittingRef.current = true;
        setSubmitting(true);
        setShowConfirmSubmit(false);
        try {
            // Fresh read from the store so the latest answers are always submitted
            await api.post('/api/v1/attempts/submit', {
                id: attemptId,
                answers: buildSubmitAnswers(useAttemptStore.getState().answers),
            }, { timeout: ATTEMPT_REQUEST_TIMEOUT_MS });
            submitAttemptLocal();
            // Only after a successful submission, leave fullscreen
            if (typeof document !== 'undefined' && document.fullscreenElement) {
                try {
                    await document.exitFullscreen();
                } catch (fsErr) {
                    console.warn("Fullscreen exit on submit:", fsErr);
                }
            }
            toast.success("Your exam has been submitted.");
            router.replace(`/student/exams/${examId}/result`);
            return true;
        } catch (err: unknown) {
            console.error("Submission failed", err);
            const msg = getErrorMessage(err) || "We couldn’t submit just now. Your answers are saved; check your connection and press Submit again.";
            if (isAttemptClosedError(msg)) {
                // Already submitted, or the deadline passed and the server
                // scored the saved draft: the result page is the only way on.
                toast.info("This exam has already closed. Here is your result.");
                goToResult();
                return true;
            }
            submittingRef.current = false;
            toast.error(msg);
            setSubmitting(false);
            return false;
        }
    }, [attemptId, submitAttemptLocal, examId, router, goToResult]);

    const proctoring = useProctoring({
        maxWarnings: MAX_PROCTORING_WARNINGS,
        initialWarningCount: initialWarningCount,
        attemptId: attemptId,
        onWarning: handleWarning,
        onAutoSubmit: handleSubmit,
        onFullscreenExit: () => {},
        enabled: !!(exam && status === 'IN_PROGRESS' && !submitting)
    });

    const questions = useMemo(() => exam?.questions || [], [exam?.questions]);
    const currentIndex = questions.findIndex((q: Question) => q.id === activeQuestionId);
    const activeQuestion = currentIndex !== -1 ? questions[currentIndex] : questions[0];

    const goToNext = () => {
        if (currentIndex < questions.length - 1) {
            setActiveQuestion(questions[currentIndex + 1].id);
        }
    };

    const goToPrev = () => {
        if (currentIndex > 0) {
            setActiveQuestion(questions[currentIndex - 1].id);
        }
    };

    useEffect(() => {
        if (!activeQuestionId && questions && questions.length > 0) {
           setActiveQuestion(questions[0].id);
        }
    }, [activeQuestionId, questions, setActiveQuestion]);

    if (loading) {
        return (
            <div className="flex min-h-screen flex-col items-center justify-center gap-3 bg-background" role="status">
                <Spinner className="h-6 w-6" label="Loading your exam" />
                <p className="text-sm text-muted-foreground">Opening your paper…</p>
            </div>
        );
    }

    if (error || !exam) {
        return (
            <div className="flex min-h-screen items-center justify-center bg-background p-6">
                <div role="alert" className="w-full max-w-md rounded-lg border border-border bg-card p-6">
                    <AlertCircle className="h-6 w-6 text-destructive" aria-hidden="true" />
                    <h1 className="mt-3 font-heading text-xl font-semibold text-foreground">This exam didn’t open</h1>
                    <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                        {error || "Unable to load this exam."} Any answers you already gave are saved and will be there when it loads.
                    </p>
                    <Button onClick={() => window.location.reload()} className="mt-5">Retry</Button>
                </div>
            </div>
        );
    }

    const unansweredCount = countUnanswered(answers);
    const hasUnanswered = unansweredCount > 0;

    if (!activeQuestionId && questions && questions.length > 0) {
       return null;
    }

    const requestSubmit = () => {
        if (hasUnanswered) {
            setShowConfirmSubmit(true);
        } else {
            handleSubmit();
        }
    };

    return (
        <div className="flex h-screen min-h-screen select-none flex-col overflow-hidden bg-background text-foreground">

            {/* ─── Proctoring warning (above everything) ─── */}
            {warningVisible && (
                <ProctoringWarning
                    count={warningDisplayCount}
                    max={MAX_PROCTORING_WARNINGS}
                    reason={warningReason}
                    onDismiss={() => {
                        setWarningVisible(false);
                        proctoring.enterFullscreen();
                    }}
                />
            )}

            {/* ─── Full-screen re-entry ─── */}
            {!proctoring.isFullscreen && !warningVisible && !submitting && (
                <div role="status" className="z-[100] flex shrink-0 flex-wrap items-center justify-center gap-x-4 gap-y-2 border-b border-warning/30 bg-warning-soft px-4 py-2">
                    <span className="flex items-center gap-2 text-sm font-semibold text-warning">
                        <Maximize className="h-4 w-4" aria-hidden="true" />
                        You are out of full screen. The exam needs it to continue.
                    </span>
                    <Button variant="outline" size="sm" onClick={proctoring.enterFullscreen}>
                        Return to full screen
                    </Button>
                </div>
            )}

            {/* ─── Header: what, where, how long, saved? ─── */}
            <header className="z-50 shrink-0 border-b border-border bg-card">
                <div className="flex items-center justify-between gap-3 px-3 py-2.5 sm:px-5 md:gap-5">
                    <div className="min-w-0">
                        <h1 className="truncate font-sans text-sm font-semibold text-foreground md:text-base">
                            {exam.name}
                        </h1>
                        <p className="truncate text-xs text-muted-foreground">
                            {activeQuestion?.section ? `${activeQuestion.section} · ` : ''}
                            Question {currentIndex + 1} of {questions.length}
                        </p>
                    </div>

                    <div className="flex shrink-0 items-center gap-2 sm:gap-4">
                        <DraftStatusBadge status={draftStatus} onRetry={() => flushDraft(true)} />

                        <ExamTimer
                            examId={examId}
                            durationMinutes={exam.duration}
                            onTimeUp={handleSubmit}
                        />

                        <button
                            type="button"
                            onClick={() => setSidebarOpen(!sidebarOpen)}
                            className="hidden h-10 w-10 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-muted hover:text-foreground lg:flex"
                            aria-label={sidebarOpen ? "Hide question list" : "Show question list"}
                            aria-expanded={sidebarOpen}
                        >
                            {sidebarOpen ? <PanelRightClose className="h-[18px] w-[18px]" aria-hidden="true" /> : <PanelRightOpen className="h-[18px] w-[18px]" aria-hidden="true" />}
                        </button>

                        <Button onClick={requestSubmit} disabled={submitting} className="hidden sm:inline-flex">
                            {submitting ? (
                                <>
                                    <Spinner className="h-4 w-4 border-primary-foreground/40 border-t-primary-foreground" label="Submitting" />
                                    Submitting...
                                </>
                            ) : (
                                <><Send aria-hidden="true" /> Submit Exam</>
                            )}
                        </Button>
                    </div>
                </div>
            </header>

            {/* ─── Paper + question list ─── */}
            <div className="flex flex-1 overflow-hidden">
                <div className="flex flex-1 flex-col overflow-hidden">
                    <div className="flex-1 overflow-y-auto px-3 py-5 sm:px-6 md:py-8">
                        <div className="mx-auto max-w-3xl">
                            {activeQuestion ? (
                                <AttemptQuestion
                                    question={activeQuestion}
                                    questionIndex={currentIndex}
                                    totalQuestions={questions.length}
                                    shortcutsEnabled={status === 'IN_PROGRESS' && !submitting && !showConfirmSubmit && !warningVisible}
                                    onNext={goToNext}
                                    onPrev={goToPrev}
                                />
                            ) : (
                                <div className="rounded-lg border border-dashed border-border p-10 text-center text-muted-foreground">
                                    This exam has no questions yet. Let your teacher know.
                                </div>
                            )}
                        </div>
                    </div>

                    {activeQuestion && (
                        <nav aria-label="Question navigation" className="shrink-0 border-t border-border bg-card px-3 py-2.5 sm:px-6">
                            <div className="mx-auto flex max-w-3xl items-center justify-between gap-2">
                                <Button variant="outline" onClick={goToPrev} disabled={currentIndex <= 0}>
                                    <ChevronLeft aria-hidden="true" /> Previous
                                </Button>

                                <button
                                    type="button"
                                    onClick={() => setMobilePaletteOpen(true)}
                                    className="flex h-10 items-center gap-2 rounded-md px-3 text-sm font-semibold text-foreground hover:bg-muted lg:hidden"
                                    aria-haspopup="dialog"
                                >
                                    <LayoutGrid className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                                    <span className="tabular-nums">{currentIndex + 1} / {questions.length}</span>
                                </button>
                                <span className="hidden text-sm tabular-nums text-muted-foreground lg:inline">
                                    Question {currentIndex + 1} of {questions.length}
                                </span>

                                {currentIndex >= questions.length - 1 ? (
                                    <Button onClick={requestSubmit} disabled={submitting} className="sm:hidden">
                                        Submit
                                    </Button>
                                ) : null}
                                <Button
                                    variant="outline"
                                    onClick={goToNext}
                                    disabled={currentIndex >= questions.length - 1}
                                    className={cn(currentIndex >= questions.length - 1 && "hidden sm:inline-flex")}
                                >
                                    Next <ChevronRight aria-hidden="true" />
                                </Button>
                            </div>
                        </nav>
                    )}
                </div>

                {/* Desktop question list */}
                {sidebarOpen && (
                    <aside className="hidden w-[300px] shrink-0 overflow-y-auto border-l border-border bg-sidebar p-5 lg:block">
                        <AttemptSummary questions={questions} />
                    </aside>
                )}
            </div>

            {/* Phone question list: a sheet that only opens on request */}
            {mobilePaletteOpen && (
                <div className="fixed inset-0 z-[70] lg:hidden" role="dialog" aria-modal="true" aria-label="Question list">
                    <div className="absolute inset-0 bg-black/40" onClick={() => setMobilePaletteOpen(false)} aria-hidden="true" />
                    <div className="absolute inset-x-0 bottom-0 max-h-[80vh] overflow-y-auto rounded-t-lg border-t border-border bg-card p-5 pb-[max(1.25rem,env(safe-area-inset-bottom))] shadow-lg animate-fade-in-up">
                        <div className="mb-3 flex justify-end">
                            <Button variant="ghost" size="sm" onClick={() => setMobilePaletteOpen(false)} autoFocus>
                                <X aria-hidden="true" /> Close
                            </Button>
                        </div>
                        <AttemptSummary questions={questions} onNavigate={() => setMobilePaletteOpen(false)} />
                        <Button onClick={() => { setMobilePaletteOpen(false); requestSubmit(); }} disabled={submitting} className="mt-5 w-full">
                            <Send aria-hidden="true" /> Submit Exam
                        </Button>
                    </div>
                </div>
            )}

            {showConfirmSubmit && (
                <ConfirmSubmitDialog
                    unansweredCount={unansweredCount}
                    totalQuestions={questions.length}
                    submitting={submitting}
                    onCancel={() => setShowConfirmSubmit(false)}
                    onConfirm={handleSubmit}
                />
            )}
        </div>
    );
}
