import { useCallback, useEffect, useRef, useState, type MutableRefObject } from "react";
import { toast } from "sonner";
import { api, API_BASE_URL, ATTEMPT_REQUEST_TIMEOUT_MS } from "@/lib/axios";
import { getErrorMessage } from "@/lib/error";
import { isAttemptClosedError } from "@/lib/attempt-status";
import { useAttemptStore } from "@/stores/useAttemptStore";
import { clockOffsetFromServer } from "@/lib/exam-clock";

export type DraftStatus = "idle" | "unsaved" | "saving" | "saved" | "conflict" | "offline" | "error";

const DEBOUNCE_MS = 1500;
const MAX_AUTO_RETRIES = 3;

interface DraftAutosaveOptions {
  attemptId: string | null;
  status: string;
  /** True while a final submission is running; autosave must stand down. */
  submitting: boolean;
  submittingRef: MutableRefObject<boolean>;
  /** Server says the attempt is closed (submitted or deadline passed). */
  onAttemptClosed: () => void;
}

/**
 * Debounced, revision-checked server draft autosave for an exam attempt.
 * Retries transient failures with exponential backoff, re-syncs on reconnect
 * and queues edits made while a save is in flight.
 */
export function useDraftAutosave({
  attemptId,
  status,
  submitting,
  submittingRef,
  onAttemptClosed,
}: DraftAutosaveOptions) {
  const [draftStatus, setDraftStatus] = useState<DraftStatus>("idle");
  const answers = useAttemptStore((s) => s.answers);
  const draftSequenceRef = useRef(0);
  const currentRevisionRef = useRef(useAttemptStore.getState().draftRevision || 0);
  const inFlightRef = useRef(false);
  const retryCountRef = useRef(0);
  const retryTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const queuedSaveRef = useRef(false);
  const draftTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const onClosedRef = useRef(onAttemptClosed);
  onClosedRef.current = onAttemptClosed;

  const syncRevision = useCallback((revision: number) => {
    currentRevisionRef.current = revision;
    useAttemptStore.getState().setAllState({ draftRevision: revision });
  }, []);

  const flushDraft = useCallback(
    async (isManualRetry = false) => {
      if (!attemptId || status !== "IN_PROGRESS" || submittingRef.current) return;
      if (isManualRetry) retryCountRef.current = 0;

      if (typeof navigator !== "undefined" && !navigator.onLine) {
        setDraftStatus("offline");
        return;
      }
      if (inFlightRef.current) {
        queuedSaveRef.current = true;
        return;
      }
      if (retryTimerRef.current) {
        clearTimeout(retryTimerRef.current);
        retryTimerRef.current = null;
      }

      inFlightRef.current = true;
      setDraftStatus("saving");
      const flushStartTime = Date.now();

      try {
        const seq = ++draftSequenceRef.current;
        const baseRevision = currentRevisionRef.current;
        const res = await api.put(`/api/v1/attempts/${attemptId}/draft`, draftPayload(seq, baseRevision), {
          timeout: ATTEMPT_REQUEST_TIMEOUT_MS,
        });

        const data = res.data;
        if (data?.conflict || !data?.applied) {
          syncRevision(data?.revision ?? currentRevisionRef.current);
          setDraftStatus("conflict");
          retryCountRef.current = 0;
          toast.error("Draft conflict: Answers were updated in another session. Please refresh or resolve before saving.");
        } else {
          syncRevision(data?.revision ?? baseRevision + 1);
          learnServerClock(data?.timeRemainingSeconds);
          useAttemptStore.getState().markAnswersSaved(flushStartTime);
          const remainingDirty = Object.values(useAttemptStore.getState().answers).some((a) => a.isDirty);
          if (remainingDirty) {
            setDraftStatus("unsaved");
            queuedSaveRef.current = true;
          } else {
            setDraftStatus("saved");
            retryCountRef.current = 0;
          }
        }
      } catch (err: unknown) {
        console.warn("Draft autosave error:", err);
        const statusCode = (err as { response?: { status?: number } })?.response?.status;
        if (statusCode && statusCode >= 400 && statusCode < 500) {
          setDraftStatus("error");
          retryCountRef.current = 0;
          if (isAttemptClosedError(getErrorMessage(err))) {
            queuedSaveRef.current = false;
            onClosedRef.current();
            return;
          }
        } else {
          const offline = typeof navigator !== "undefined" && !navigator.onLine;
          setDraftStatus(offline ? "offline" : "error");
          if (retryCountRef.current < MAX_AUTO_RETRIES) {
            const delay = Math.min(1000 * Math.pow(2, retryCountRef.current), 8000);
            retryCountRef.current += 1;
            retryTimerRef.current = setTimeout(() => {
              flushDraftRef.current(false);
            }, delay);
          }
        }
      } finally {
        inFlightRef.current = false;
        if (queuedSaveRef.current) {
          queuedSaveRef.current = false;
          if (draftTimerRef.current) {
            clearTimeout(draftTimerRef.current);
            draftTimerRef.current = null;
          }
          setTimeout(() => {
            flushDraftRef.current(false);
          }, 100);
        }
      }
    },
    [attemptId, status, submittingRef, syncRevision],
  );

  const flushDraftRef = useRef(flushDraft);
  flushDraftRef.current = flushDraft;

  // Debounced save whenever local answers become dirty.
  useEffect(() => {
    if (!attemptId || status !== "IN_PROGRESS" || submitting) return;
    const hasDirty = Object.values(useAttemptStore.getState().answers).some((a) => a.isDirty);
    if (!hasDirty) return;

    setDraftStatus("unsaved");
    if (draftTimerRef.current) clearTimeout(draftTimerRef.current);
    draftTimerRef.current = setTimeout(() => {
      flushDraftRef.current(false);
    }, DEBOUNCE_MS);

    return () => {
      if (draftTimerRef.current) clearTimeout(draftTimerRef.current);
    };
  }, [answers, attemptId, status, submitting]);

  // Re-sync after reconnect; surface offline state immediately.
  useEffect(() => {
    const handleOnline = () => {
      if (status === "IN_PROGRESS" && !submittingRef.current) {
        toast.info("Connection restored. Syncing draft answers...");
        flushDraftRef.current(true);
      }
    };
    const handleOffline = () => {
      setDraftStatus("offline");
      toast.warning("You are currently offline. Answers will sync once reconnected.");
    };
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, [status, submittingRef]);

  // Leaving the page: the 1.5 s debounce would drop the last edits, so send
  // them now. A hidden tab may come back, so it uses the normal save; a page
  // that is unloading can only finish a keepalive request.
  useEffect(() => {
    if (!attemptId || status !== "IN_PROGRESS") return;
    const hasDirty = () => Object.values(useAttemptStore.getState().answers).some((a) => a.isDirty);
    const handleVisibility = () => {
      if (document.visibilityState === "hidden" && hasDirty() && !submittingRef.current) {
        flushDraftRef.current(false);
      }
    };
    const handlePageHide = () => {
      if (!hasDirty() || submittingRef.current || inFlightRef.current) return;
      sendDraftKeepalive(attemptId, ++draftSequenceRef.current, currentRevisionRef.current);
    };
    document.addEventListener("visibilitychange", handleVisibility);
    window.addEventListener("pagehide", handlePageHide);
    return () => {
      document.removeEventListener("visibilitychange", handleVisibility);
      window.removeEventListener("pagehide", handlePageHide);
    };
  }, [attemptId, status, submittingRef]);

  // Never leave a retry timer running after unmount.
  useEffect(
    () => () => {
      if (retryTimerRef.current) clearTimeout(retryTimerRef.current);
      if (draftTimerRef.current) clearTimeout(draftTimerRef.current);
    },
    [],
  );

  return { draftStatus, flushDraft, syncRevision, currentRevisionRef };
}

/** Correct the local countdown with the server's view of the time left. */
function learnServerClock(serverRemainingSeconds: unknown) {
  if (typeof serverRemainingSeconds !== "number") return;
  const { startedAt, durationSeconds } = useAttemptStore.getState();
  if (!startedAt || !durationSeconds) return;
  useAttemptStore.getState().setAllState({
    clockOffsetMs: clockOffsetFromServer(startedAt, durationSeconds, serverRemainingSeconds),
  });
}

/** Browsers cap keepalive bodies at 64 KiB; larger drafts rely on local storage. */
const KEEPALIVE_MAX_BYTES = 60_000;

function draftPayload(clientSequence: number, baseRevision: number) {
  return {
    clientSequence,
    baseRevision,
    answers: Object.values(useAttemptStore.getState().answers).map((ans) => ({
      id: ans.id || undefined,
      questionId: ans.questionId,
      textAnswer: ans.textAnswer,
      selectedOptions: ans.selectedOptions,
    })),
  };
}

/** Fire-and-forget draft save that survives the page unloading. */
export function sendDraftKeepalive(attemptId: string, clientSequence: number, baseRevision: number) {
  const body = JSON.stringify(draftPayload(clientSequence, baseRevision));
  if (body.length > KEEPALIVE_MAX_BYTES || typeof fetch !== "function") return false;
  void fetch(`${API_BASE_URL}/api/v1/attempts/${attemptId}/draft`, {
    method: "PUT",
    body,
    keepalive: true,
    credentials: "include",
    headers: { "content-type": "application/json" },
  }).catch(() => {
    // The page is gone; the answers are still in local storage for next time.
  });
  return true;
}
