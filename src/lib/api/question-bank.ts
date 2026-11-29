import { api } from "@/lib/axios";
import type { Question, QuestionBankItem, QuestionDifficulty, QuestionType } from "@/types";

export type QuestionBankFilters = {
  difficulty?: QuestionDifficulty | "";
  category?: string;
  questionType?: QuestionType | "";
  search?: string;
  limit?: number;
  offset?: number;
};

/** Drop empty filters so the backend applies no constraint for them. */
function cleanParams(filters: QuestionBankFilters) {
  return Object.fromEntries(
    Object.entries(filters).filter(([, v]) => v !== undefined && v !== null && String(v).trim() !== ""),
  );
}

export async function fetchQuestionBank(filters: QuestionBankFilters = {}): Promise<QuestionBankItem[]> {
  return (await api.get<QuestionBankItem[]>("/api/v1/questions/bank", { params: cleanParams(filters) })).data;
}

export async function fetchQuestionBankCategories(): Promise<string[]> {
  return (await api.get<string[]>("/api/v1/questions/bank/categories")).data;
}

export async function copyQuestionsToExam(
  examId: string,
  questionIds: string[],
  section?: string,
): Promise<Question[]> {
  const body: { examId: string; questionIds: string[]; section?: string } = { examId, questionIds };
  if (section?.trim()) body.section = section.trim();
  return (await api.post<Question[]>("/api/v1/questions/bank/copy", body)).data;
}
