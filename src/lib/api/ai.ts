import { api } from "@/lib/axios";
import type { QuestionCreate } from "@/types";
import type {
  AgentInfo,
  ChatRequest,
  ChatResponse,
  InsightsRequest,
  InsightsResponse,
  ProctoringSummary,
  QuestionDraft,
  QuestionGenerationRequest,
  QuestionGenerationResponse,
} from "@/types/ai";

const base = "/api/v1/ai";

export const aiApi = {
  async listAgents() {
    return (await api.get<{ agents: AgentInfo[] }>(`${base}/agents`)).data.agents;
  },
  async chat(payload: ChatRequest) {
    return (await api.post<ChatResponse>(`${base}/agents/chat`, payload)).data;
  },
  async generateQuestions(payload: QuestionGenerationRequest) {
    return (
      await api.post<QuestionGenerationResponse>(`${base}/questions/generate`, payload)
    ).data;
  },
  async proctoringSummary(attemptId: string) {
    return (
      await api.post<ProctoringSummary>(
        `${base}/proctoring/attempts/${encodeURIComponent(attemptId)}/summary`,
      )
    ).data;
  },
  async insights(payload: InsightsRequest) {
    return (await api.post<InsightsResponse>(`${base}/analytics/insights`, payload)).data;
  },
};

/** Map an AI draft to the existing question-create payload (POST /api/v1/questions). */
export function draftToQuestionCreate(
  draft: QuestionDraft,
  examId: string,
  questionNumber: number,
  section = "Section A",
): QuestionCreate & { examId: string } {
  return {
    examId,
    questionNumber,
    section,
    text: draft.text.trim(),
    marks: draft.marks,
    questionType: draft.questionType,
    explanation: draft.explanation ?? undefined,
    referenceAnswer: draft.referenceAnswer ?? undefined,
    gradingRubric: draft.gradingRubric ?? undefined,
    options: draft.options.map((option, index) => ({
      text: option.text,
      isCorrect: option.isCorrect,
      optionNumber: index + 1,
    })),
  };
}

/** Friendly message for AI request failures (429 rate limit, 403, provider down). */
export function aiErrorMessage(error: unknown): string {
  const response = (error as { response?: { status?: number; data?: { detail?: unknown } } })
    ?.response;
  const detail = typeof response?.data?.detail === "string" ? response.data.detail : null;
  if (response?.status === 429) return detail ?? "Too many AI requests. Please wait a minute.";
  if (response?.status === 403) return detail ?? "You don't have access to this AI feature.";
  if (response?.status === 502) return "The AI service is temporarily unavailable.";
  return detail ?? "Something went wrong. Please try again.";
}
