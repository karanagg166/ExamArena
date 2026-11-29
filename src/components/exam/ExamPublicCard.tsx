import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Calendar, Clock, Lock } from "lucide-react";
import { formatDateTimeIST } from "@/lib/date";
import { humanizeEnum } from "@/lib/format";
import type { Exam } from "@/types";
import { isAttemptFinished, studentExamHref } from "@/lib/attempt-status";

interface ExamPublicCardProps {
  exam: Exam & { studentStatus?: string; attemptId?: string | null };
  isStudent?: boolean;
}

export function ExamPublicCard({ exam, isStudent }: ExamPublicCardProps) {
  const formattedDate = formatDateTimeIST(exam.scheduledAt);
  const isSubmitted = isAttemptFinished(exam.studentStatus);
  const targetHref = isStudent ? studentExamHref(exam.id, exam.studentStatus) : `/exams/${exam.id}`;

  return (
    <Link
      href={targetHref}
      className="group flex h-full flex-col rounded-lg border border-border bg-card p-5 transition-colors duration-150 hover:border-input"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge variant="secondary">{humanizeEnum(exam.type)}</Badge>
          {exam.subject && <Badge variant="neutral">{humanizeEnum(exam.subject)}</Badge>}
          {exam.studentStatus === "IN_PROGRESS" && <Badge variant="warning">In progress</Badge>}
          {isSubmitted && (
            <Badge variant="success">
              {exam.studentStatus === "GRADED" ? "Marked" : exam.studentStatus === "EXPIRED" ? "Time ran out" : "Submitted"}
            </Badge>
          )}
        </div>
        <span className="shrink-0 text-sm font-semibold tabular-nums text-foreground">{exam.maxMarks} marks</span>
      </div>

      <h2 className="mt-3 line-clamp-2 text-lg font-semibold leading-snug text-foreground group-hover:underline group-hover:decoration-border group-hover:underline-offset-4">
        {exam.name}
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">
        {exam.teacher?.user.name || "Unknown Teacher"}
        {exam.teacher?.school ? ` · ${exam.teacher.school.name}` : ""}
      </p>

      <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
        {exam.examCode && <span className="font-mono font-semibold text-foreground">{exam.examCode}</span>}
        {exam.isPublic === false && (
          <span className="inline-flex items-center gap-1 font-semibold text-warning">
            <Lock className="h-3 w-3" aria-hidden="true" /> Password needed
          </span>
        )}
      </div>

      <div className="min-h-5 flex-1" aria-hidden="true" />
      <div className="flex items-center justify-between gap-3 border-t border-border pt-4 text-sm text-muted-foreground">
        <span className="flex min-w-0 items-center gap-1.5">
          <Calendar className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span className="truncate">{formattedDate}</span>
        </span>
        <span className="flex shrink-0 items-center gap-1.5">
          <Clock className="h-4 w-4" aria-hidden="true" />
          {exam.duration} min
        </span>
      </div>
    </Link>
  );
}
