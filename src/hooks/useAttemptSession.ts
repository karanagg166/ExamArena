import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/axios";
import { isAttemptFinished } from "@/lib/attempt-status";
import { useAttemptStore } from "@/stores/useAttemptStore";
import type { Exam } from "@/types";

type ServerAnswer = {
  id: string;
  questionId: string;
  textAnswer?: string | null;
  selectedOptions?: { optionId: string }[] | null;
};

type ServerAttempt = {
  status?: string;
  startedAt?: string;
  draftRevision?: number;
  warningCount?: number;
  studentId?: string;
  answers?: ServerAnswer[] | null;
};

interface AttemptSessionOptions {
  examId: string;
  /** Skip loading once the attempt has been submitted from this page. */
  disabled: boolean;
  syncRevision: (revision: number) => void;
  /** Attempt is already finished server-side (submitted/graded/expired). */
  onFinished: () => void;
  /** No in-progress attempt exists for this exam. */
  onMissing: () => void;
}

function waitForHydration(): Promise<void> {
  if (typeof window === "undefined" || useAttemptStore.persist.hasHydrated()) return Promise.resolve();
  return new Promise<void>((resolve) => {
    const unsub = useAttemptStore.persist.onFinishHydration(() => {
      unsub();
      resolve();
    });
    setTimeout(resolve, 500);
  });
}

function hasActiveAttempt(examId: string) {
  const s = useAttemptStore.getState();
  return Boolean(s.attemptId) && s.status === "IN_PROGRESS" && s.examId === examId;
}

/** Recover the attempt id from the server when local storage has nothing. */
async function recoverFromServer(examId: string): Promise<"active" | "finished" | "none"> {
  try {
    const res = await api.get("/api/v1/exams/student");
    if (!Array.isArray(res.data)) return "none";
    const match = res.data.find((e: { id: string }) => e.id === examId);
    if (match?.attemptId && match.studentStatus === "IN_PROGRESS") {
      useAttemptStore.getState().setAllState({ examId, attemptId: match.attemptId, status: "IN_PROGRESS" });
      return "active";
    }
    if (match?.attemptId && isAttemptFinished(match.studentStatus)) return "finished";
  } catch {
    // transient recovery failure: fall through to the start page
  }
  return "none";
}

/**
 * Merge the server copy of the attempt into the local store. The server id of
 * every answer is always adopted (submit references answers by id), while the
 * local text/options win when the student has unsaved edits.
 */
function mergeServerAttempt(attempt: ServerAttempt, durationSeconds: number | null) {
  const store = useAttemptStore.getState();
  // The server start time is authoritative: a recovered or tampered local
  // copy must not restart the countdown.
  if (attempt.startedAt) {
    store.setAllState({
      startedAt: attempt.startedAt,
      ...(durationSeconds ? { durationSeconds } : {}),
    });
  }
  if (attempt.studentId) store.setAllState({ userId: attempt.studentId });
  if (!attempt.answers?.length) return;

  const localAnswers = useAttemptStore.getState().answers;
  for (const srv of attempt.answers) {
    const local = localAnswers[srv.questionId];
    if (local?.isDirty) {
      if (!local.id) store.setAnswerState(srv.questionId, { id: srv.id }, false);
      continue;
    }
    const options = srv.selectedOptions ?? [];
    const hasContent = Boolean(srv.textAnswer?.trim()) || options.length > 0;
    store.setAnswerState(
      srv.questionId,
      {
        id: srv.id,
        textAnswer: srv.textAnswer || "",
        selectedOptions: options.map((o) => ({ optionId: o.optionId })),
        status: hasContent ? "ANSWERED" : (local?.status ?? "VISITED_NOT_ANSWERED"),
        isDirty: false,
      },
      false,
    );
  }
  // Do not mark everything saved here: locally dirty answers must still be
  // flushed by the autosave (the merged ones were already set clean above).
}

/** Loads the exam and reconciles the local attempt with the server copy. */
export function useAttemptSession({ examId, disabled, syncRevision, onFinished, onMissing }: AttemptSessionOptions) {
  const [exam, setExam] = useState<Exam | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [initialWarningCount, setInitialWarningCount] = useState(0);
  const callbacks = useRef({ syncRevision, onFinished, onMissing });
  callbacks.current = { syncRevision, onFinished, onMissing };
  const loadedRef = useRef(false);

  useEffect(() => {
    if (disabled || loadedRef.current) return;
    let cancelled = false;

    const run = async () => {
      if (!hasActiveAttempt(examId)) {
        await waitForHydration();
        const hydrated = useAttemptStore.getState();
        if (typeof hydrated.draftRevision === "number") callbacks.current.syncRevision(hydrated.draftRevision);
      }
      if (!hasActiveAttempt(examId)) {
        const recovered = await recoverFromServer(examId);
        if (cancelled) return;
        if (recovered === "finished") return callbacks.current.onFinished();
      }
      if (cancelled) return;
      if (!hasActiveAttempt(examId)) return callbacks.current.onMissing();

      try {
        const res = await api.get<Exam>(`/api/v1/exams/${examId}`);
        if (cancelled) return;
        const durationSeconds = res.data?.duration ? res.data.duration * 60 : null;
        const store = useAttemptStore.getState();
        if (durationSeconds && (!store.durationSeconds || store.timeRemainingSeconds === null)) {
          store.setAllState({
            durationSeconds,
            startedAt: store.startedAt || new Date().toISOString(),
            timeRemainingSeconds: store.timeRemainingSeconds ?? durationSeconds,
          });
        }

        try {
          const attemptId = useAttemptStore.getState().attemptId;
          const attemptRes = await api.get<ServerAttempt>(`/api/v1/attempts/${attemptId}`);
          if (cancelled) return;
          const attempt = attemptRes.data;
          if (isAttemptFinished(attempt?.status)) return callbacks.current.onFinished();
          if (typeof attempt?.draftRevision === "number") callbacks.current.syncRevision(attempt.draftRevision);
          if (typeof attempt?.warningCount === "number") setInitialWarningCount(attempt.warningCount);
          mergeServerAttempt(attempt ?? {}, durationSeconds);
        } catch {
          // Non-fatal: the local copy keeps the exam usable offline.
        }
        loadedRef.current = true;
        setExam(res.data);
      } catch {
        if (!cancelled) setError("Failed to load exam data. Check your connection.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    void run();
    return () => {
      cancelled = true;
    };
  }, [examId, disabled]);

  return { exam, loading, error, initialWarningCount };
}
