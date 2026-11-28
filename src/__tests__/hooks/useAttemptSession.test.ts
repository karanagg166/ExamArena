import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { useAttemptSession } from "@/hooks/useAttemptSession";
import { useAttemptStore } from "@/stores/useAttemptStore";
import { api } from "@/lib/axios";

vi.mock("@/lib/axios", () => ({ api: { get: vi.fn() } }));

const exam = { id: "e1", name: "Algebra", duration: 30, questions: [{ id: "q1" }] };

function mockServer(attempt: Record<string, unknown>, studentExams: unknown[] = []) {
  vi.mocked(api.get).mockImplementation(async (url: string) => {
    if (url === "/api/v1/exams/student") return { data: studentExams };
    if (url === "/api/v1/exams/e1") return { data: exam };
    if (url === "/api/v1/attempts/att1") return { data: attempt };
    throw new Error(`unexpected ${url}`);
  });
}

function render(overrides: Partial<Parameters<typeof useAttemptSession>[0]> = {}) {
  const callbacks = { syncRevision: vi.fn(), onFinished: vi.fn(), onMissing: vi.fn() };
  const hook = renderHook(() => useAttemptSession({ examId: "e1", disabled: false, ...callbacks, ...overrides }));
  return { ...hook, ...callbacks };
}

describe("useAttemptSession", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAttemptStore.getState().clearAttempt();
  });

  it("adopts server answer ids even for locally dirty answers (submit needs them)", async () => {
    useAttemptStore.getState().setAllState({ examId: "e1", attemptId: "att1", status: "IN_PROGRESS" });
    // dirty local answer created before the server shells were known: id ""
    useAttemptStore.getState().setAnswerState("q1", { textAnswer: "my essay" }, true);
    mockServer({ status: "IN_PROGRESS", startedAt: "2026-01-01T10:00:00Z", answers: [{ id: "ans1", questionId: "q1" }] });

    const { result } = render();
    await waitFor(() => expect(result.current.loading).toBe(false));
    const answer = useAttemptStore.getState().answers.q1;
    expect(answer.id).toBe("ans1");
    expect(answer.textAnswer).toBe("my essay");
    expect(answer.isDirty).toBe(true);
  });

  it("uses the server start time so a recovered attempt does not restart the timer", async () => {
    useAttemptStore.getState().setAllState({ examId: "e1", attemptId: "att1", status: "IN_PROGRESS" });
    mockServer({ status: "IN_PROGRESS", startedAt: "2026-01-01T10:00:00Z", draftRevision: 4, warningCount: 2 });

    const { result, syncRevision } = render();
    await waitFor(() => expect(result.current.exam?.id).toBe("e1"));
    expect(useAttemptStore.getState().startedAt).toBe("2026-01-01T10:00:00Z");
    expect(useAttemptStore.getState().durationSeconds).toBe(1800);
    expect(syncRevision).toHaveBeenCalledWith(4);
    expect(result.current.initialWarningCount).toBe(2);
  });

  it("sends an EXPIRED attempt to the result page instead of the attempt UI", async () => {
    useAttemptStore.getState().setAllState({ examId: "e1", attemptId: "att1", status: "IN_PROGRESS" });
    mockServer({ status: "EXPIRED" });
    const { onFinished } = render();
    await waitFor(() => expect(onFinished).toHaveBeenCalled());
  });

  it("recovers an attempt from the server when local storage is empty", async () => {
    mockServer({ status: "IN_PROGRESS", startedAt: "2026-01-01T10:00:00Z" }, [
      { id: "e1", attemptId: "att1", studentStatus: "IN_PROGRESS" },
    ]);
    const { result } = render();
    await waitFor(() => expect(result.current.exam?.id).toBe("e1"));
    expect(useAttemptStore.getState().attemptId).toBe("att1");
  });

  it("redirects to start when no attempt exists anywhere", async () => {
    mockServer({}, [{ id: "e1", attemptId: null, studentStatus: "NOT_ATTEMPTED" }]);
    const { onMissing } = render();
    await waitFor(() => expect(onMissing).toHaveBeenCalled());
  });
});
