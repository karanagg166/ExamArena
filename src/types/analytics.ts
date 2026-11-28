// Mirrors backend/app/analytics/schemas.py

export type TeacherResultsOverview = {
  totalExams: number;
  totalAttempts: number;
  gradedAttempts: number;
  pendingGradingAttempts: number;
  averagePercentage: number;
  classes: number;
};

export type ClassExamPerformance = {
  examId: string;
  examTitle: string;
  examCode: string;
  subject: string;
  maxMarks: number;
  studentsAttempted: number;
  averagePercentage: number;
  highestPercentage: number;
  lowestPercentage: number;
  passRate: number;
  pendingSubjectiveCount: number;
  aiSuggestionsReadyCount: number;
  teacherGradedSubjectiveCount: number;
  isResultsReleased: boolean;
};

export type ClassAnalyticsSummary = {
  classId: string;
  className: string;
  year: string;
  section: string;
  totalStudents: number;
  totalExams: number;
  totalAttempts: number;
  gradedAttempts: number;
  pendingGradingAttempts: number;
  classAveragePercentage: number;
  highestPercentage: number;
  lowestPercentage: number;
  passRate: number;
  gradingCompletionRate: number;
};

export type ClassResults = {
  summary: ClassAnalyticsSummary;
  exams: ClassExamPerformance[];
};

export type ClassLeaderboardEntry = {
  rank: number;
  studentId: string;
  studentName: string;
  rollNo: string;
  examsAttempted: number;
  finalizedExamsCount: number;
  averagePercentage: number;
  passedExamsCount: number;
};

export type ClassLeaderboard = {
  classId: string;
  className: string;
  totalStudents: number;
  leaderboard: ClassLeaderboardEntry[];
  limit: number;
  offset: number;
};

export type StudentPerformanceSummary = {
  studentId: string;
  studentName: string;
  rollNo: string;
  totalExams: number;
  averagePercentage: number;
  highestPercentage: number;
  lowestPercentage: number;
  passed: number;
  failed: number;
  pendingSubjectiveGradingExams: number;
};

export type StudentResultHistoryItem = {
  attemptId: string;
  examId: string;
  examTitle: string;
  examCode: string;
  subject: string;
  date: string | null;
  /** null while results are unreleased for a student viewer */
  marksObtained: number | null;
  maxMarks: number;
  percentage: number | null;
  status: string;
  isFinalized: boolean;
  isResultsReleased?: boolean;
  classId: string | null;
  className: string | null;
};

export type StudentResults = {
  summary: StudentPerformanceSummary;
  history: StudentResultHistoryItem[];
  limit: number;
  offset: number;
  totalCount: number;
};
