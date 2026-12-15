"use client";

import React, {
  createContext,
  useContext,
  useEffect,
  useState,
  useRef,
  useCallback,
  useMemo,
  type ReactNode,
} from "react";

export type BackendStatus = "checking" | "waking" | "ready" | "degraded" | "offline";

export interface BackendAvailabilityContextType {
  status: BackendStatus;
  isReady: boolean;
  isWaking: boolean;
  isChecking: boolean;
  isDegraded: boolean;
  isOffline: boolean;
  databaseStatus: "checking" | "connected" | "disconnected";
  redisStatus: "checking" | "connected" | "disconnected" | "not_configured" | "in_memory" | "degraded" | "unresponsive";
  elapsedSeconds: number;
  retryCount: number;
  lastChecked: number | null;
  errorMessage: string | null;
  checkAvailability: (force?: boolean) => Promise<boolean>;
  retry: () => Promise<boolean>;
}

const BackendAvailabilityContext = createContext<
  BackendAvailabilityContextType | undefined
>(undefined);

export const AVAILABILITY_CONFIG = {
  INITIAL_FAST_WAIT_MS: 1800,
  PROBE_TIMEOUT_MS: 15000,
  TOTAL_STARTUP_DEADLINE_MS: 90000,
  BASE_RETRY_DELAY_MS: 2000,
  MAX_RETRY_DELAY_MS: 8000,
  BACKOFF_FACTOR: 1.35,
  STALE_THRESHOLD_MS: 60000,
};

function calculateBackoffDelay(attempt: number): number {
  const base = Math.min(
    AVAILABILITY_CONFIG.MAX_RETRY_DELAY_MS,
    AVAILABILITY_CONFIG.BASE_RETRY_DELAY_MS *
      Math.pow(AVAILABILITY_CONFIG.BACKOFF_FACTOR, attempt)
  );
  // Add ±20% jitter to prevent thundering herd
  const jitter = (Math.random() * 0.4 - 0.2) * base;
  return Math.round(base + jitter);
}

export function BackendAvailabilityProvider({ children }: { children: ReactNode }) {
  const [status, setStatusState] = useState<BackendStatus>("checking");
  const [databaseStatus, setDatabaseStatus] = useState<"checking" | "connected" | "disconnected">("checking");
  const [redisStatus, setRedisStatus] = useState<BackendAvailabilityContextType["redisStatus"]>("checking");
  const [elapsedSeconds, setElapsedSeconds] = useState<number>(0);
  const [retryCount, setRetryCountState] = useState<number>(0);
  const [lastChecked, setLastChecked] = useState<number | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const statusRef = useRef<BackendStatus>("checking");
  const retryCountRef = useRef<number>(0);
  const lastCheckedRef = useRef<number | null>(null);

  const setStatus = useCallback((next: BackendStatus) => {
    statusRef.current = next;
    setStatusState(next);
  }, []);

  const setRetryCount = useCallback((next: number) => {
    retryCountRef.current = next;
    setRetryCountState(next);
  }, []);

  const activeCheckPromiseRef = useRef<Promise<boolean> | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const retryTimerRef = useRef<NodeJS.Timeout | null>(null);
  const elapsedIntervalRef = useRef<NodeJS.Timeout | null>(null);
  const wakeStartTimeRef = useRef<number | null>(null);
  const isMountedRef = useRef<boolean>(true);
  const triggerCheckRef = useRef<(force?: boolean) => Promise<boolean>>(() =>
    Promise.resolve(false)
  );

  const clearTimers = useCallback(() => {
    if (retryTimerRef.current) {
      clearTimeout(retryTimerRef.current);
      retryTimerRef.current = null;
    }
    if (elapsedIntervalRef.current) {
      clearInterval(elapsedIntervalRef.current);
      elapsedIntervalRef.current = null;
    }
  }, []);

  const stopElapsedTracking = useCallback(() => {
    if (elapsedIntervalRef.current) {
      clearInterval(elapsedIntervalRef.current);
      elapsedIntervalRef.current = null;
    }
    wakeStartTimeRef.current = null;
  }, []);

  const startElapsedTracking = useCallback(() => {
    if (!wakeStartTimeRef.current) {
      wakeStartTimeRef.current = Date.now();
    }
    if (!elapsedIntervalRef.current) {
      elapsedIntervalRef.current = setInterval(() => {
        if (!isMountedRef.current) return;
        const elapsed = wakeStartTimeRef.current
          ? Math.max(1, Math.floor((Date.now() - wakeStartTimeRef.current) / 1000))
          : 0;
        setElapsedSeconds((prev) => Math.max(prev + 1, elapsed));
      }, 1000);
    }
  }, []);

  const onBecameReady = useCallback(() => {
    stopElapsedTracking();
    clearTimers();
    setElapsedSeconds(0);
    setRetryCount(0);
    setErrorMessage(null);
    const now = Date.now();
    lastCheckedRef.current = now;
    setLastChecked(now);
    setStatus("ready");
  }, [clearTimers, stopElapsedTracking, setStatus, setRetryCount]);

  /** Back off and probe again while the server is still waking (visible tabs only). */
  const scheduleRetry = useCallback(() => {
    const nextAttempt = retryCountRef.current + 1;
    setRetryCount(nextAttempt);
    if (typeof document !== "undefined" && document.visibilityState !== "visible") return;
    if (retryTimerRef.current) clearTimeout(retryTimerRef.current);
    retryTimerRef.current = setTimeout(() => {
      if (isMountedRef.current && (statusRef.current === "waking" || statusRef.current === "checking")) {
        triggerCheckRef.current(false);
      }
    }, calculateBackoffDelay(nextAttempt));
  }, [setRetryCount]);

  const executeCheck = useCallback(
    async (isManualRetry = false): Promise<boolean> => {
      if (!wakeStartTimeRef.current) {
        wakeStartTimeRef.current = Date.now();
      }

      if (typeof navigator !== "undefined" && !navigator.onLine) {
        stopElapsedTracking();
        clearTimers();
        setStatus("offline");
        setDatabaseStatus("disconnected");
        setErrorMessage("You’re offline. Check your internet connection.");
        return false;
      }

      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
      const controller = new AbortController();
      abortControllerRef.current = controller;

      // A slow probe is a cold start still in progress, not a cancelled check:
      // remember it so the catch below keeps retrying instead of going quiet.
      let timedOut = false;
      const probeTimeout = setTimeout(() => {
        timedOut = true;
        controller.abort();
      }, AVAILABILITY_CONFIG.PROBE_TIMEOUT_MS);

      let fastWakingTimer: NodeJS.Timeout | null = null;
      if (statusRef.current === "checking" || isManualRetry) {
        fastWakingTimer = setTimeout(() => {
          if (isMountedRef.current && statusRef.current !== "ready") {
            setStatus("waking");
            startElapsedTracking();
          }
        }, AVAILABILITY_CONFIG.INITIAL_FAST_WAIT_MS);
      }

      try {
        const rawBaseUrl = process.env.NEXT_PUBLIC_API_URL || "";
        const normalizedBase = rawBaseUrl.replace(/\/api\/?$/, "").replace(/\/+$/, "");
        const checkUrl = normalizedBase ? `${normalizedBase}/api/health/ready` : "/api/health/ready";

        const res = await fetch(checkUrl, {
          signal: controller.signal,
          cache: "no-store",
        });

        // Classify 401/403/404 as configuration/auth errors rather than perpetual scale-to-zero
        if (res.status === 401 || res.status === 403 || res.status === 404) {
          if (isMountedRef.current) {
            stopElapsedTracking();
            clearTimers();
            setStatus("degraded");
            setErrorMessage(
              `The exam server turned the request down (${res.status}). Ask your school’s administrator to check the setup.`
            );
          }
          return false;
        }

        const data = await res.json().catch(() => ({}));
        const isDbConnected = data?.database === "connected";
        const cacheAllowsAccess =
          data?.redis === "connected" ||
          data?.redis === "not_configured" ||
          data?.redis === "in_memory" ||
          data?.redis === "degraded" ||
          (data?.status === "ready" && data?.redis === "unresponsive");

        if (isMountedRef.current) {
          setDatabaseStatus(isDbConnected ? "connected" : "disconnected");
          setRedisStatus(data?.redis || "checking");
        }

        if (res.ok && isDbConnected && cacheAllowsAccess) {
          if (isMountedRef.current) {
            onBecameReady();
          }
          return true;
        }

        // Database or serverless function is warming up / scaling from zero
        if (isMountedRef.current) {
          setStatus("waking");
          startElapsedTracking();
          setErrorMessage(
            !isDbConnected
              ? "Its database is starting up. This usually takes under a minute."
              : "It is starting up. This usually takes under a minute."
          );
        }

        const currentElapsed = wakeStartTimeRef.current ? Date.now() - wakeStartTimeRef.current : 0;
        if (currentElapsed >= AVAILABILITY_CONFIG.TOTAL_STARTUP_DEADLINE_MS) {
          stopElapsedTracking();
          clearTimers();
          setStatus("degraded");
          setErrorMessage("The exam server is taking longer than usual to start. Try again in a minute.");
          return false;
        }

        scheduleRetry();
        return false;
      } catch (err: unknown) {
        if (!isMountedRef.current) return false;
        // Superseded or unmounted checks stop here; a probe timeout retries.
        if (err instanceof Error && err.name === "AbortError" && !timedOut) return false;

        const currentElapsed = wakeStartTimeRef.current ? Date.now() - wakeStartTimeRef.current : 0;
        if (currentElapsed >= AVAILABILITY_CONFIG.TOTAL_STARTUP_DEADLINE_MS) {
          stopElapsedTracking();
          clearTimers();
          setStatus("offline");
          setErrorMessage("The exam server can’t be reached right now. Try again in a minute.");
          return false;
        }

        setStatus("waking");
        startElapsedTracking();
        scheduleRetry();
        return false;
      } finally {
        clearTimeout(probeTimeout);
        if (fastWakingTimer) clearTimeout(fastWakingTimer);
      }
    },
    [onBecameReady, clearTimers, startElapsedTracking, stopElapsedTracking, setStatus, scheduleRetry]
  );

  const checkAvailability = useCallback(
    (force = false): Promise<boolean> => {
      if (force) {
        if (abortControllerRef.current) {
          abortControllerRef.current.abort();
          abortControllerRef.current = null;
        }
        activeCheckPromiseRef.current = null;
      } else if (activeCheckPromiseRef.current) {
        return activeCheckPromiseRef.current;
      }

      if (statusRef.current === "ready" && !force) {
        return Promise.resolve(true);
      }

      const promise = executeCheck(force).finally(() => {
        activeCheckPromiseRef.current = null;
      });

      activeCheckPromiseRef.current = promise;
      return promise;
    },
    [executeCheck]
  );

  useEffect(() => {
    triggerCheckRef.current = checkAvailability;
  }, [checkAvailability]);

  const retry = useCallback(async (): Promise<boolean> => {
    clearTimers();
    wakeStartTimeRef.current = Date.now();
    setElapsedSeconds(0);
    setRetryCount(0);
    setErrorMessage(null);
    setStatus("checking");
    return checkAvailability(true);
  }, [clearTimers, checkAvailability, setStatus, setRetryCount]);

  useEffect(() => {
    isMountedRef.current = true;
    checkAvailability(false);

    const handleVisibilityChange = () => {
      if (document.visibilityState === "visible") {
        const isStale = !lastCheckedRef.current || (Date.now() - lastCheckedRef.current > AVAILABILITY_CONFIG.STALE_THRESHOLD_MS);
        if (isStale) {
          // Tab resumed after inactivity: force a fresh verification probe
          checkAvailability(true);
        } else if (statusRef.current !== "ready") {
          checkAvailability(false);
        }
      }
    };

    const handleOnline = () => {
      if (statusRef.current !== "ready") {
        retry();
      }
    };

    document.addEventListener("visibilitychange", handleVisibilityChange);
    window.addEventListener("online", handleOnline);

    return () => {
      isMountedRef.current = false;
      clearTimers();
      document.removeEventListener("visibilitychange", handleVisibilityChange);
      window.removeEventListener("online", handleOnline);
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
    };
  }, [checkAvailability, clearTimers, retry]);

  const value = useMemo<BackendAvailabilityContextType>(
    () => ({
      status,
      isReady: status === "ready",
      isWaking: status === "waking",
      isChecking: status === "checking",
      isDegraded: status === "degraded",
      isOffline: status === "offline",
      databaseStatus,
      redisStatus,
      elapsedSeconds,
      retryCount,
      lastChecked,
      errorMessage,
      checkAvailability,
      retry,
    }),
    [
      status,
      databaseStatus,
      redisStatus,
      elapsedSeconds,
      retryCount,
      lastChecked,
      errorMessage,
      checkAvailability,
      retry,
    ]
  );

  return (
    <BackendAvailabilityContext.Provider value={value}>
      {children}
    </BackendAvailabilityContext.Provider>
  );
}

export function useBackendAvailability(): BackendAvailabilityContextType {
  const context = useContext(BackendAvailabilityContext);
  if (!context) {
    throw new Error(
      "useBackendAvailability must be used within a BackendAvailabilityProvider"
    );
  }
  return context;
}
