import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AssistantPanel, scopeFromPath } from "@/components/ai/AssistantPanel";
import { aiApi } from "@/lib/api/ai";
import { useAuthStore } from "@/stores";
import type { ChatResponse } from "@/types/ai";

let pathname = "/teacher/exams/exam-1/edit";
vi.mock("next/navigation", () => ({ usePathname: () => pathname }));
vi.mock("@/lib/api/ai", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/ai")>();
  return { ...actual, aiApi: { listAgents: vi.fn(), chat: vi.fn() } };
});

const reply = (overrides: Partial<ChatResponse>): ChatResponse => ({
  agent: "analytics",
  answer: "Class average is 64%.",
  status: "ok",
  reason: null,
  toolCalls: [{ name: "get_exam_performance", status: "ok" }],
  drafts: [],
  advisory: false,
  provider: "groq",
  requestId: "r1",
  ...overrides,
});

function setRole(role: string | null) {
  useAuthStore.setState({ user: role ? ({ id: "u1", role } as never) : null });
}

async function openAndSend(text: string) {
  const user = userEvent.setup();
  render(<AssistantPanel />);
  await user.click(screen.getByRole("button", { name: "Open AI assistant" }));
  await user.type(screen.getByLabelText("Message"), text);
  await user.click(screen.getByRole("button", { name: /send/i }));
}

beforeEach(() => {
  vi.mocked(aiApi.listAgents).mockReset().mockResolvedValue([
    { name: "analytics", title: "Class insights", description: "" },
  ]);
  vi.mocked(aiApi.chat).mockReset();
  pathname = "/teacher/exams/exam-1/edit";
  setRole("TEACHER");
});

describe("AssistantPanel", () => {
  it("sends the message with route-derived scope and renders the answer and tool chips", async () => {
    vi.mocked(aiApi.chat).mockResolvedValue(reply({}));
    await openAndSend("How did the class do?");
    expect(await screen.findByText("Class average is 64%.")).toBeInTheDocument();
    expect(screen.getByText(/get exam performance/i)).toBeInTheDocument();
    expect(aiApi.chat).toHaveBeenCalledWith({
      message: "How did the class do?",
      agent: null,
      context: { examId: "exam-1" },
    });
  });

  it("renders blocked and refused states with their reason", async () => {
    vi.mocked(aiApi.chat).mockResolvedValue(
      reply({ status: "refused", reason: "ACADEMIC_INTEGRITY_ACTIVE_EXAM", answer: "Paused.", toolCalls: [] }),
    );
    setRole("STUDENT");
    pathname = "/student/dashboard";
    await openAndSend("help");
    expect(await screen.findByText("Paused during your exam")).toBeInTheDocument();
    expect(screen.getByText("Paused.").closest("[data-status]")).toHaveAttribute("data-status", "refused");
  });

  it("shows the advisory badge for advisory agents", async () => {
    vi.mocked(aiApi.chat).mockResolvedValue(reply({ agent: "grading", advisory: true, answer: "Draft 7/10" }));
    await openAndSend("grade this");
    expect(await screen.findByText(/a teacher makes the final decision/i)).toBeInTheDocument();
  });

  it("handles rate limiting gracefully", async () => {
    vi.mocked(aiApi.chat).mockRejectedValue({ response: { status: 429, data: { detail: "Too many AI requests." } } });
    await openAndSend("again");
    expect(await screen.findByRole("alert")).toHaveTextContent("Too many AI requests.");
  });

  it("does not render for logged-out users or during an exam attempt", async () => {
    setRole(null);
    const { container, rerender } = render(<AssistantPanel />);
    expect(container).toBeEmptyDOMElement();
    setRole("STUDENT");
    pathname = "/student/exams/e1/attempt";
    rerender(<AssistantPanel />);
    await waitFor(() => expect(container).toBeEmptyDOMElement());
  });
});

describe("scopeFromPath", () => {
  it("extracts exam, attempt and class ids but ignores create/new routes", () => {
    expect(scopeFromPath("/teacher/exams/e1/results/a1")).toEqual({ examId: "e1", attemptId: "a1" });
    expect(scopeFromPath("/teacher/classes/c9/students")).toEqual({ classId: "c9" });
    expect(scopeFromPath("/teacher/exams/create")).toEqual({});
    expect(scopeFromPath("/teacher/classes/new")).toEqual({});
  });
});
