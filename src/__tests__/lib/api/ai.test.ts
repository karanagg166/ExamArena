import { beforeEach, describe, expect, it, vi } from "vitest";

import { aiApi, aiErrorMessage, draftToQuestionCreate } from "@/lib/api/ai";
import { api } from "@/lib/axios";
import type { QuestionDraft } from "@/types/ai";

vi.mock("@/lib/axios", () => ({ api: { get: vi.fn(), post: vi.fn() } }));

beforeEach(() => vi.resetAllMocks());

describe("aiApi", () => {
  it("hits the agent endpoints", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: { agents: [{ name: "tutor" }] } });
    expect(await aiApi.listAgents()).toEqual([{ name: "tutor" }]);
    expect(api.get).toHaveBeenCalledWith("/api/v1/ai/agents");

    vi.mocked(api.post).mockResolvedValue({ data: { status: "ok" } });
    await aiApi.chat({ message: "hi", context: { examId: "e1" } });
    expect(api.post).toHaveBeenCalledWith("/api/v1/ai/agents/chat", { message: "hi", context: { examId: "e1" } });

    await aiApi.proctoringSummary("a/1");
    expect(api.post).toHaveBeenLastCalledWith("/api/v1/ai/proctoring/attempts/a%2F1/summary");

    await aiApi.insights({ scope: "class", id: "c1" });
    expect(api.post).toHaveBeenLastCalledWith("/api/v1/ai/analytics/insights", { scope: "class", id: "c1" });
  });
});

describe("draftToQuestionCreate", () => {
  it("maps subjective drafts with rubric and no options", () => {
    const draft: QuestionDraft = {
      draftId: "d", questionType: "SHORT_ANSWER", text: "  Define osmosis. ", marks: 3, difficulty: "EASY",
      options: [], referenceAnswer: "Water moves across a membrane.", explanation: null,
      gradingRubric: [{ criterion: "Definition", marks: 3, description: "" }], topic: "cells", warnings: [],
    };
    expect(draftToQuestionCreate(draft, "e1", 2, "Section B")).toEqual({
      examId: "e1", questionNumber: 2, section: "Section B", text: "Define osmosis.", marks: 3,
      questionType: "SHORT_ANSWER", explanation: undefined, referenceAnswer: "Water moves across a membrane.",
      gradingRubric: [{ criterion: "Definition", marks: 3, description: "" }], options: [],
    });
  });
});

describe("aiErrorMessage", () => {
  it("maps status codes to friendly text", () => {
    expect(aiErrorMessage({ response: { status: 429, data: {} } })).toMatch(/Too many/);
    expect(aiErrorMessage({ response: { status: 403, data: { detail: "Nope" } } })).toBe("Nope");
    expect(aiErrorMessage({ response: { status: 502, data: {} } })).toMatch(/temporarily unavailable/);
    expect(aiErrorMessage(new Error("x"))).toMatch(/Something went wrong/);
  });
});
