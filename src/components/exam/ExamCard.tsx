import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Calendar, Clock, FileText, Globe, Lock } from "lucide-react";
import { formatDateTimeIST } from "@/lib/date";
import { humanizeEnum, plural } from "@/lib/format";
import type { Exam } from "@/types";

interface ExamCardProps {
  exam: Exam;
}

/** A teacher's exam in a list: name first, state second, logistics last. */
export function ExamCard({ exam }: ExamCardProps) {
  const formattedDate = formatDateTimeIST(exam.scheduledAt);

  return (
    <Link
      href={`/teacher/exams/${exam.id}`}
      className="group flex h-full flex-col rounded-lg border border-border bg-card p-5 transition-colors duration-150 hover:border-input"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge variant="secondary">{humanizeEnum(exam.type)}</Badge>
          {exam.subject && <Badge variant="neutral">{humanizeEnum(exam.subject)}</Badge>}
        </div>
        {exam.isPublished ? (
          <Badge variant="success" className="shrink-0">Published</Badge>
        ) : (
          <Badge variant="warning" className="shrink-0">Draft</Badge>
        )}
      </div>

      <h2 className="mt-3 line-clamp-2 text-lg font-semibold leading-snug text-foreground group-hover:underline group-hover:decoration-border group-hover:underline-offset-4">
        {exam.name}
      </h2>
      {exam.description && (
        <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">{exam.description}</p>
      )}

      <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
        {exam.examCode && <span className="font-mono font-semibold text-foreground">{exam.examCode}</span>}
        <span className="inline-flex items-center gap-1">
          {exam.isPublic === false ? <Lock className="h-3 w-3" aria-hidden="true" /> : <Globe className="h-3 w-3" aria-hidden="true" />}
          {exam.isPublic === false ? "Password needed" : "Public"}
        </span>
        {exam.isResultsReleased && <span className="font-semibold text-success">Results released</span>}
      </div>

      <div className="min-h-5 flex-1" aria-hidden="true" />
      <dl className=" grid grid-cols-2 gap-x-3 gap-y-2 border-t border-border pt-4 text-sm text-muted-foreground">
        <div className="col-span-2 flex items-center gap-1.5">
          <Calendar className="h-4 w-4 shrink-0" aria-hidden="true" />
          <dt className="sr-only">Starts</dt>
          <dd className="truncate">{formattedDate}</dd>
        </div>
        <div className="flex items-center gap-1.5">
          <Clock className="h-4 w-4 shrink-0" aria-hidden="true" />
          <dt className="sr-only">Duration</dt>
          <dd>{exam.duration} min</dd>
        </div>
        <div className="flex items-center gap-1.5">
          <FileText className="h-4 w-4 shrink-0" aria-hidden="true" />
          <dt className="sr-only">Length</dt>
          <dd>{plural(exam.questions?.length ?? 0, "question")} · {exam.maxMarks} marks</dd>
        </div>
      </dl>
    </Link>
  );
}
