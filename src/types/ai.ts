// Contracts for the AI agent endpoints (backend/app/ai/api/schemas.py).

export type AgentName =
  | "tutor"
  | "question_generation"
  | "grading"
  | "analytics"
  | "proctoring";

export type ChatStatus = "ok" | "blocked" | "refused" | "error";

export type GeneratedQuestionType =
  | "MULTIPLE_CHOICE"
  | "TRUE_FALSE"
  | "SHORT_ANSWER"
  | "ESSAY";

export type Difficulty = "EASY" | "MEDIUM" | "HARD";

export interface AgentInfo {
  name: AgentName;
  title: string;
  description: string;
}

export interface ChatScope {
  examId?: string;
  attemptId?: string;
  classId?: string;
  answerId?: string;
}

export interface ChatRequest {
  message: string;
  agent?: AgentName | null;
  context?: ChatScope;
}

export interface QuestionDraft {
  draftId: string;
  questionType: GeneratedQuestionType;
  text: string;
  marks: number;
  difficulty: Difficulty;
  options: { text: string; isCorrect: boolean }[];
  referenceAnswer: string | null;
  explanation: string | null;
  gradingRubric: { criterion: string; marks: number; description: string }[] | null;
  topic: string;
  warnings: string[];
}

export interface ChatResponse {
  agent: AgentName | null;
  answer: string;
  status: ChatStatus;
  reason: string | null;
  toolCalls: { name: string; status: "ok" | "denied" | "error" }[];
  drafts: QuestionDraft[];
  advisory: boolean;
  provider: string | null;
  requestId: string;
}

export interface QuestionGenerationRequest {
  examId: string;
  topic: string;
  count: number;
  questionTypes: GeneratedQuestionType[];
  difficulty: Difficulty;
  marksPerQuestion?: number;
  sourceText?: string;
}

export interface QuestionGenerationResponse {
  drafts: QuestionDraft[];
  warnings: string[];
  provider: string | null;
  requestId: string;
}

export interface ProctoringSummary {
  attemptId: string;
  summary: string;
  riskLevel: "LOW" | "MEDIUM" | "HIGH";
  signals: { type: string; count: number }[];
  advisory: true;
  provider: string | null;
}

export interface InsightsRequest {
  scope: "overview" | "class" | "exam";
  id?: string;
}

export interface InsightsResponse {
  scope: string;
  insights: string;
  highlights: string[];
  provider: string | null;
}

export const AI_MESSAGE_LIMIT = 4000;
