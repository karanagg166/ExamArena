/**
 * @vitest-environment jsdom
 */
import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, act } from "@testing-library/react";
import {
  BackendAvailabilityProvider,
  useBackendAvailability,
} from "@/context/backend-availability-context";
import { BackendStatusBanner } from "@/components/ui/BackendStatusBanner";

function TestConsumer() {
  const { status, isReady, isWaking, isDegraded, elapsedSeconds, errorMessage, retry } =
    useBackendAvailability();
  return (
    <div>
      <span data-testid="status">{status}</span>
      <span data-testid="ready">{String(isReady)}</span>
      <span data-testid="waking">{String(isWaking)}</span>
      <span data-testid="degraded">{String(isDegraded)}</span>
      <span data-testid="elapsed">{elapsedSeconds}</span>
      <span data-testid="error-msg">{errorMessage || ""}</span>
      <button data-testid="retry-btn" onClick={() => retry()}>
        Retry
      </button>
    </div>
  );
}

describe("ExamArena BackendAvailabilityProvider & Banner", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "setInterval", "clearInterval", "Date"] });
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it.each(["connected", "degraded", "unresponsive", "not_configured"])(
    "keeps exams accessible when the API is ready and Redis is %s",
    async (redis) => {
      const fetchMock = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          status: "ready",
          database: "connected",
          redis,
        }),
      });
      global.fetch = fetchMock;

      render(
        <BackendAvailabilityProvider>
          <TestConsumer />
          <BackendStatusBanner />
        </BackendAvailabilityProvider>
      );

      await act(async () => {
        await Promise.resolve();
      });

      expect(screen.getByTestId("status").textContent).toBe("ready");
      expect(screen.getByTestId("ready").textContent).toBe("true");
    },
  );

  it("transitions to waking when backend is warming from cold start", async () => {
    let resolveReady: (value: unknown) => void;
    const readyPromise = new Promise((res) => {
      resolveReady = res;
    });

    const fetchMock = vi.fn().mockImplementation(() => readyPromise);
    global.fetch = fetchMock;

    render(
      <BackendAvailabilityProvider>
        <TestConsumer />
        <BackendStatusBanner />
      </BackendAvailabilityProvider>
    );

    act(() => {
      vi.advanceTimersByTime(2000);
    });

    expect(screen.getByTestId("status").textContent).toBe("waking");
    expect(screen.getByTestId("waking").textContent).toBe("true");

    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(parseInt(screen.getByTestId("elapsed").textContent || "0", 10)).toBeGreaterThanOrEqual(4);

    await act(async () => {
      resolveReady!({
        ok: true,
        status: 200,
        json: async () => ({ status: "ready", database: "connected", redis: "connected" }),
      });
      await Promise.resolve();
    });

    await act(async () => {
      vi.advanceTimersByTime(3000);
      await Promise.resolve();
    });

    expect(screen.getByTestId("status").textContent).toBe("ready");
  });

  it("keeps retrying after a probe times out instead of stalling on 'waking'", async () => {
    // First probe hangs until aborted by the 15 s timeout; the retry succeeds.
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(
        (_url: string, init: { signal: AbortSignal }) =>
          new Promise((_resolve, reject) => {
            init.signal.addEventListener("abort", () =>
              reject(Object.assign(new Error("aborted"), { name: "AbortError" })),
            );
          }),
      )
      .mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({ status: "ready", database: "connected", redis: "connected" }),
      });
    global.fetch = fetchMock;

    render(
      <BackendAvailabilityProvider>
        <TestConsumer />
      </BackendAvailabilityProvider>
    );

    await act(async () => {
      vi.advanceTimersByTime(15_000);
      await Promise.resolve();
    });
    expect(screen.getByTestId("status").textContent).toBe("waking");

    await act(async () => {
      vi.advanceTimersByTime(10_000);
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(screen.getByTestId("status").textContent).toBe("ready");
  });

  it("classifies 401/403/404 as configuration errors and halts scale-to-zero waking loop", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 404,
      json: async () => ({ detail: "Not Found" }),
    });
    global.fetch = fetchMock;

    render(
      <BackendAvailabilityProvider>
        <TestConsumer />
      </BackendAvailabilityProvider>
    );

    await act(async () => {
      await Promise.resolve();
    });

    expect(screen.getByTestId("status").textContent).toBe("degraded");
    expect(screen.getByTestId("degraded").textContent).toBe("true");
    expect(screen.getByTestId("error-msg").textContent).toContain("404");
  });

  it("forces revalidation when tab resumes after inactivity (visibilitychange)", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        status: "ready",
        database: "connected",
        redis: "connected",
      }),
    });
    global.fetch = fetchMock;

    render(
      <BackendAvailabilityProvider>
        <TestConsumer />
      </BackendAvailabilityProvider>
    );

    await act(async () => {
      await Promise.resolve();
    });

    expect(screen.getByTestId("status").textContent).toBe("ready");
    const initialCalls = fetchMock.mock.calls.length;

    // Simulate 65 seconds elapsed and tab coming into focus
    vi.advanceTimersByTime(65000);

    Object.defineProperty(document, "visibilityState", {
      configurable: true,
      value: "visible",
    });

    await act(async () => {
      document.dispatchEvent(new Event("visibilitychange"));
      await Promise.resolve();
    });

    expect(fetchMock.mock.calls.length).toBeGreaterThan(initialCalls);
  });
});
