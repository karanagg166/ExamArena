import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, renderHook } from "@testing-library/react";
import { sendDraftKeepalive, useDraftAutosave } from "@/hooks/useDraftAutosave";
import { useAttemptStore } from "@/stores/useAttemptStore";
import { api } from "@/lib/axios";

vi.mock("@/lib/axios", () => ({
  api: { put: vi.fn() },
  API_BASE_URL: "http://api.test",
  ATTEMPT_REQUEST_TIMEOUT_MS: 30_000,
}));
vi.mock("sonner", () => ({ toast: { error: vi.fn(), info: vi.fn(), warning: vi.fn() } }));

function setup(onAttemptClosed = vi.fn()) {
  const submittingRef = { current: false };
  const hook = renderHook(() =>
    useDraftAutosave({ attemptId: "att1", status: "IN_PROGRESS", submitting: false, submittingRef, onAttemptClosed }),
  );
  return { ...hook, onAttemptClosed };
}

describe("useDraftAutosave", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.clearAllMocks();
    useAttemptStore.getState().clearAttempt();
    useAttemptStore.getState().setAllState({ attemptId: "att1", examId: "e1", status: "IN_PROGRESS" });
  });
  afterEach(() => vi.useRealTimers());

  it("debounces dirty answers into one revision-checked draft save", async () => {
    vi.mocked(api.put).mockResolvedValue({ data: { applied: true, conflict: false, revision: 1 } });
    const { result } = setup();
    act(() => {
      useAttemptStore.getState().setAnswerState("q1", { id: "a1", selectedOptions: [{ optionId: "o1" }] });
    });
    expect(result.current.draftStatus).toBe("unsaved");
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1600);
    });
    expect(api.put).toHaveBeenCalledTimes(1);
    expect(vi.mocked(api.put).mock.calls[0][0]).toBe("/api/v1/attempts/att1/draft");
    expect(vi.mocked(api.put).mock.calls[0][1]).toMatchObject({
      baseRevision: 0,
      answers: [{ id: "a1", questionId: "q1", selectedOptions: [{ optionId: "o1" }] }],
    });
    expect(result.current.draftStatus).toBe("saved");
    expect(useAttemptStore.getState().draftRevision).toBe(1);
  });

  it("hands off to the result page when the server says the attempt is closed", async () => {
    // regression: backend says "already submitted attempt", which the old
    // check ("already been submitted") never matched
    vi.mocked(api.put).mockRejectedValue({
      response: { status: 400, data: { detail: "Cannot modify answers for an already submitted attempt" } },
    });
    const { result, onAttemptClosed } = setup();
    await act(async () => {
      await result.current.flushDraft(true);
    });
    expect(onAttemptClosed).toHaveBeenCalledTimes(1);
  });

  it("retries transient failures with backoff", async () => {
    vi.mocked(api.put)
      .mockRejectedValueOnce({ response: { status: 503 } })
      .mockResolvedValueOnce({ data: { applied: true, revision: 1 } });
    const { result } = setup();
    await act(async () => {
      await result.current.flushDraft(true);
    });
    expect(result.current.draftStatus).toBe("error");
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1100);
    });
    expect(api.put).toHaveBeenCalledTimes(2);
    expect(result.current.draftStatus).toBe("saved");
  });

  describe("leaving the page", () => {
    const fetchMock = vi.fn(() => Promise.resolve(new Response(null)));
    beforeEach(() => vi.stubGlobal("fetch", fetchMock));
    afterEach(() => vi.unstubAllGlobals());

    function editAnswer() {
      act(() => {
        useAttemptStore.getState().setAnswerState("q1", { id: "a1", textAnswer: "last words" });
      });
    }

    it("saves at once when the tab is hidden instead of waiting for the debounce", async () => {
      vi.mocked(api.put).mockResolvedValue({ data: { applied: true, revision: 1 } });
      setup();
      editAnswer();
      Object.defineProperty(document, "visibilityState", { configurable: true, value: "hidden" });
      await act(async () => {
        document.dispatchEvent(new Event("visibilitychange"));
        await vi.advanceTimersByTimeAsync(0);
      });
      Object.defineProperty(document, "visibilityState", { configurable: true, value: "visible" });

      expect(api.put).toHaveBeenCalledTimes(1);
      expect(vi.mocked(api.put).mock.calls[0][2]).toMatchObject({ timeout: 30_000 });
    });

    it("sends unsaved answers with a keepalive request on pagehide", () => {
      setup();
      editAnswer();
      act(() => {
        window.dispatchEvent(new Event("pagehide"));
      });

      expect(api.put).not.toHaveBeenCalled();
      expect(fetchMock).toHaveBeenCalledTimes(1);
      const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
      expect(url).toBe("http://api.test/api/v1/attempts/att1/draft");
      expect(init).toMatchObject({ method: "PUT", keepalive: true, credentials: "include" });
      expect(JSON.parse(String(init.body)).answers).toEqual([
        expect.objectContaining({ questionId: "q1", textAnswer: "last words" }),
      ]);
    });

    it("sends nothing on pagehide when every answer is saved", () => {
      setup();
      act(() => {
        window.dispatchEvent(new Event("pagehide"));
      });
      expect(fetchMock).not.toHaveBeenCalled();
    });

    it("skips keepalive bodies over the browser's 64 KiB cap", () => {
      useAttemptStore.getState().setAnswerState("q1", { textAnswer: "x".repeat(70_000) });
      expect(sendDraftKeepalive("att1", 1, 0)).toBe(false);
      expect(fetchMock).not.toHaveBeenCalled();
    });
  });
});
