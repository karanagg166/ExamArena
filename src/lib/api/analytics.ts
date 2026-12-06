import { api } from "@/lib/axios";
import type {
  ClassLeaderboard,
  ClassResults,
  ExamQuestionAnalytics,
  StudentResults,
  TeacherResultsOverview,
} from "@/types/analytics";

export async function fetchTeacherOverview(): Promise<TeacherResultsOverview> {
  return (await api.get<TeacherResultsOverview>("/api/v1/teacher/results/overview")).data;
}

export async function fetchClassAnalytics(classId: string): Promise<ClassResults> {
  return (await api.get<ClassResults>(`/api/v1/classes/${encodeURIComponent(classId)}/analytics`)).data;
}

export async function fetchClassLeaderboard(classId: string, limit = 10): Promise<ClassLeaderboard> {
  return (
    await api.get<ClassLeaderboard>(`/api/v1/classes/${encodeURIComponent(classId)}/leaderboard`, {
      params: { limit },
    })
  ).data;
}

export async function fetchStudentResults(studentId: string, limit = 50): Promise<StudentResults> {
  return (
    await api.get<StudentResults>(`/api/v1/students/${encodeURIComponent(studentId)}/results`, {
      params: { limit },
    })
  ).data;
}

/** The signed-in student's own analytics (resolves their Student id first). */
export async function fetchMyStudentResults(): Promise<StudentResults> {
  const me = await api.get<{ id: string }>("/api/v1/students/me");
  return fetchStudentResults(me.data.id);
}

export async function fetchExamQuestionAnalytics(examId: string): Promise<ExamQuestionAnalytics> {
  return (
    await api.get<ExamQuestionAnalytics>(`/api/v1/exams/${encodeURIComponent(examId)}/question-analytics`)
  ).data;
}
