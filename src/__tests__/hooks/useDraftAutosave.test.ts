import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, renderHook } from "@testing-library/react";
import { useDraftAutosave } from "@/hooks/useDraftAutosave";
import { useAttemptStore } from "@/stores/useAttemptStore";
import { api } from "@/lib/axios";

vi.mock("@/lib/axios", () => ({ api: { put: vi.fn() } }));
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
});
