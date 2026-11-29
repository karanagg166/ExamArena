"use client";

import React, { useState, useCallback, useMemo, useRef, useEffect } from 'react';
import { useRouter, useParams } from 'next/navigation';
import { useAttemptEngine } from '@/hooks/useAttemptEngine';
import { useAttemptStore } from '@/stores/useAttemptStore';
import { api } from '@/lib/axios';
import { AttemptQuestion } from '@/components/attempt/AttemptQuestion';
import { AttemptSummary } from '@/components/attempt/AttemptSummary';
import { ExamTimer } from '@/components/attempt/ExamTimer';
import { DraftStatusBadge } from '@/components/attempt/DraftStatusBadge';
import { ConfirmSubmitDialog } from '@/components/attempt/ConfirmSubmitDialog';
import { Button } from '@/components/ui/button';
import { ChevronRight, ChevronLeft, Send, AlertCircle, Maximize, PanelRightOpen, PanelRightClose, X } from 'lucide-react';
import { GlassCard } from '@/components/ui/glass-card';
import { useProctoring } from '@/hooks/useProctoring';
import { useDraftAutosave } from '@/hooks/useDraftAutosave';
import { useAttemptSession } from '@/hooks/useAttemptSession';
import { ProctoringWarning } from '@/components/attempt/ProctoringWarning';
import { toast } from 'sonner';
import type { Question } from '@/types';
import { getErrorMessage } from '@/lib/error';
import { buildSubmitAnswers, isAttemptClosedError, MAX_PROCTORING_WARNINGS } from '@/lib/attempt-status';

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

    const handleSubmit = useCallback(async () => {
        if (!attemptId || submittingRef.current) return;
        submittingRef.current = true;
        setSubmitting(true);
        setShowConfirmSubmit(false);
        try {
            // Fresh read from the store so the latest answers are always submitted
            await api.post('/api/v1/attempts/submit', {
                id: attemptId,
                answers: buildSubmitAnswers(useAttemptStore.getState().answers),
            });
            submitAttemptLocal();
            // Only after a successful submission, leave fullscreen
            if (typeof document !== 'undefined' && document.fullscreenElement) {
                try {
                    await document.exitFullscreen();
                } catch (fsErr) {
                    console.warn("Fullscreen exit on submit:", fsErr);
                }
            }
            toast.success("Exam submitted successfully!");
            router.replace(`/student/exams/${examId}/result`);
        } catch (err: unknown) {
            console.error("Submission failed", err);
            const msg = getErrorMessage(err) || "Failed to submit exam. Please check your connection and try again.";
            if (isAttemptClosedError(msg)) {
                // Already submitted, or the deadline passed and the server
                // scored the saved draft: the result page is the only way on.
                toast.info("This attempt has been closed. Showing your result.");
                goToResult();
                return;
            }
            submittingRef.current = false;
            toast.error(msg);
            setSubmitting(false);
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
            <div className="min-h-screen bg-[var(--background)] flex items-center justify-center">
                <div className="w-10 h-10 border-4 border-[var(--accent)]/30 border-t-[var(--accent)] rounded-full animate-spin" />
            </div>
        );
    }

    if (error || !exam) {
        return (
             <div className="min-h-screen bg-[var(--background)] flex items-center justify-center p-6">
                <GlassCard className="max-w-md w-full p-8 text-center space-y-6">
                    <AlertCircle className="w-12 h-12 text-red-500 mx-auto" />
                    <p className="text-[var(--text-primary)] text-lg">{error || "Unable to load this exam."}</p>
                    <Button onClick={() => window.location.reload()} variant="primary">Retry</Button>
                </GlassCard>
            </div>
        );
    }

    const unansweredCount = Object.values(answers).filter(a => a.status === 'NOT_VISITED' || a.status === 'VISITED_NOT_ANSWERED').length;
    const hasUnanswered = unansweredCount > 0;

    if (!activeQuestionId && questions && questions.length > 0) {
       return null;
    }

    return (
        <div className="min-h-screen h-screen bg-[var(--background)] text-[var(--text-primary)] flex flex-col font-sans overflow-hidden select-none">
            
            {/* ─── Proctoring Warning Modal (z-[9999], above EVERYTHING) ─── */}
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

            {/* ─── Fullscreen Re-entry Banner ─── */}
            {!proctoring.isFullscreen && !warningVisible && !submitting && (
                <div className="bg-red-500/10 border-b border-red-500/20 px-4 py-2 flex items-center justify-center gap-4 z-[100] shrink-0">
                    <span className="text-red-400 text-xs md:text-sm font-medium">⚠ You are not in fullscreen mode. Please re-enter to continue your exam.</span>
                    <Button 
                        variant="secondary" 
                        size="sm" 
                        onClick={proctoring.enterFullscreen} 
                        className="h-7 text-xs bg-red-600/20 border-red-500/30 text-red-300 hover:bg-red-600/40"
                    >
                        <Maximize className="w-3 h-3 mr-1" /> Re-enter Fullscreen
                    </Button>
                </div>
            )}

            {/* ─── Top Header Bar ─── */}
            <header className="sticky top-0 z-50 bg-[var(--background)]/95 backdrop-blur-xl border-b border-[var(--border-subtle)] shrink-0">
                <div className="px-3 sm:px-4 md:px-6 py-2.5 flex items-center justify-between gap-3 md:gap-4">
                    {/* Left: Exam Name & Question Progress */}
                    <div className="flex items-center gap-3 min-w-0">
                        <div className="min-w-0">
                            <h1 className="text-sm md:text-base font-bold text-[var(--text-primary)] tracking-tight truncate max-w-[150px] sm:max-w-[240px] md:max-w-[360px]">
                                {exam.name}
                            </h1>
                            {activeQuestion?.section && (
                                <p className="text-[11px] text-indigo-400 font-medium truncate">
                                    {activeQuestion.section}
                                </p>
                            )}
                        </div>
                        <span className="inline-flex items-center text-xs font-semibold text-white bg-indigo-500/20 border border-indigo-500/30 px-2.5 py-1 rounded-lg shrink-0">
                            Question {currentIndex + 1} of {questions.length}
                        </span>
                    </div>
                    
                    {/* Right: Autosave Status, Timer, Sidebar Toggle, Submit */}
                    <div className="flex items-center gap-2 sm:gap-3 shrink-0">
                        <DraftStatusBadge status={draftStatus} onRetry={() => flushDraft(true)} />

                        <ExamTimer 
                            examId={examId} 
                            durationMinutes={exam.duration} 
                            onTimeUp={handleSubmit} 
                        />
                        
                        {/* Sidebar toggle */}
                        <button
                            onClick={() => setSidebarOpen(!sidebarOpen)}
                            className="w-9 h-9 rounded-lg bg-white/5 border border-white/10 flex items-center justify-center text-[var(--text-muted)] hover:text-white hover:bg-white/10 transition-all"
                            title={sidebarOpen ? "Hide question palette" : "Show question palette"}
                            aria-label="Toggle Question Palette"
                        >
                            {sidebarOpen ? <PanelRightClose className="w-4 h-4" /> : <PanelRightOpen className="w-4 h-4" />}
                        </button>

                        <Button 
                            variant="primary" 
                            className="bg-emerald-600 hover:bg-emerald-500 text-white border-none text-xs sm:text-sm h-9 px-3 sm:px-4"
                            onClick={() => {
                                if (hasUnanswered) {
                                    setShowConfirmSubmit(true);
                                } else {
                                    handleSubmit();
                                }
                            }}
                            disabled={submitting}
                        >
                            {submitting ? (
                                <span className="flex items-center gap-2">
                                    <span className="w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
                                    Submitting...
                                </span>
                            ) : (
                                <><Send className="w-3.5 h-3.5 mr-1.5" /> Submit Exam</>
                            )}
                        </Button>
                    </div>
                </div>
            </header>

            {/* ─── Main Content Area ─── */}
            <div className="flex-1 flex overflow-hidden">
                
                {/* Left: Question Panel */}
                <div className="flex-1 flex flex-col overflow-hidden transition-all duration-300">
                    {/* Question content - scrollable */}
                    <div className="flex-1 overflow-y-auto p-4 md:p-6" style={{ scrollbarWidth: 'thin', scrollbarColor: 'rgba(255,255,255,0.1) transparent' }}>
                        <div className="max-w-4xl mx-auto">
                            {activeQuestion ? (
                                <AttemptQuestion 
                                    question={activeQuestion} 
                                    questionIndex={currentIndex} 
                                    totalQuestions={questions.length} 
                                />
                            ) : (
                                <div className="flex-1 flex items-center justify-center bg-[var(--surface-1)] rounded-2xl border border-[var(--border-subtle)] min-h-[400px]">
                                    <p className="text-[var(--text-muted)]">No questions available.</p>
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Bottom Navigation Bar - fixed at bottom */}
                    {activeQuestion && (
                        <div className="shrink-0 border-t border-[var(--border-subtle)] bg-[var(--background)]/95 backdrop-blur-xl px-4 md:px-6 py-3">
                            <div className="max-w-4xl mx-auto flex items-center justify-between">
                                <Button 
                                    variant="outline" 
                                    size="sm"
                                    onClick={goToPrev} 
                                    disabled={currentIndex <= 0}
                                    className="h-9"
                                >
                                    <ChevronLeft className="w-4 h-4 mr-1" /> Previous
                                </Button>

                                <div className="flex items-center gap-2">
                                    <span className="text-xs sm:text-sm font-semibold text-[var(--text-secondary)]">
                                        Question {currentIndex + 1} of {questions.length}
                                    </span>

                                    {/* Mobile palette toggle */}
                                    <button
                                        onClick={() => setSidebarOpen(!sidebarOpen)}
                                        className="lg:hidden w-8 h-8 rounded-lg bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center text-indigo-400"
                                        aria-label="Toggle Question Palette Mobile"
                                    >
                                        <PanelRightOpen className="w-4 h-4" />
                                    </button>
                                </div>

                                <Button 
                                    variant="outline" 
                                    size="sm"
                                    onClick={goToNext} 
                                    disabled={currentIndex >= questions.length - 1}
                                    className="h-9"
                                >
                                    Next <ChevronRight className="w-4 h-4 ml-1" />
                                </Button>
                            </div>
                        </div>
                    )}
                </div>

                {/* Right: Sidebar / Question Palette */}
                {/* Desktop: slides in/out. Mobile: overlay */}
                <>
                    {/* Mobile overlay backdrop */}
                    {sidebarOpen && (
                        <div 
                            className="lg:hidden fixed inset-0 bg-black/60 backdrop-blur-sm z-[60]"
                            onClick={() => setSidebarOpen(false)}
                        />
                    )}

                    <aside className={`
                        ${sidebarOpen ? 'translate-x-0' : 'translate-x-full'}
                        fixed lg:relative right-0 top-0 h-full
                        w-[300px] lg:w-[320px]
                        bg-[var(--background)] lg:bg-transparent
                        border-l border-[var(--border-subtle)]
                        z-[70] lg:z-auto
                        transition-transform duration-300 ease-in-out
                        flex flex-col
                        ${!sidebarOpen ? 'lg:hidden' : ''}
                    `}>
                        {/* Mobile close button */}
                        <div className="lg:hidden flex items-center justify-between px-4 py-3 border-b border-white/[0.06]">
                            <span className="text-sm font-semibold text-white">Question Palette</span>
                            <button 
                                onClick={() => setSidebarOpen(false)}
                                className="w-8 h-8 rounded-lg bg-white/5 border border-white/10 flex items-center justify-center text-[var(--text-muted)] hover:text-white"
                                aria-label="Close Question Palette"
                            >
                                <X className="w-4 h-4" />
                            </button>
                        </div>

                        <div className="flex-1 overflow-y-auto p-4" style={{ scrollbarWidth: 'thin', scrollbarColor: 'rgba(255,255,255,0.1) transparent' }}>
                            <AttemptSummary questions={questions} />
                        </div>
                    </aside>
                </>
            </div>

            {/* ─── Confirm Submit Modal ─── */}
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
