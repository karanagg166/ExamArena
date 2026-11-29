import Link from "next/link";
import { Mail, Phone } from "lucide-react";
import type { Teacher } from "@/types/teacher";

interface TeacherCardProps {
  teacher: Teacher;
}

export default function TeacherCard({ teacher }: TeacherCardProps) {
  return (
    <Link
      href={`/teachers/${teacher.id}`}
      className="group block rounded-lg border border-border bg-card p-5 transition-colors duration-150 hover:border-input"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h2 className="truncate text-base font-semibold text-foreground group-hover:underline group-hover:decoration-border group-hover:underline-offset-4">
            {teacher.name}
          </h2>
          <p className="mt-0.5 text-sm text-muted-foreground">{teacher.department}</p>
        </div>
        <span className="shrink-0 text-xs text-muted-foreground">
          {teacher.experience} yr{teacher.experience !== 1 ? "s" : ""} teaching
        </span>
      </div>

      <div className="mt-4 space-y-1.5 text-sm">
        <Detail icon={Mail} value={teacher.email} />
        <Detail icon={Phone} value={teacher.phoneNo} />
      </div>

      {teacher.subjects.length > 0 && (
        <div className="mt-4 flex flex-wrap gap-1.5" aria-label="Subjects">
          {teacher.subjects.map((subject) => (
            <span key={subject} className="rounded-sm bg-info-soft px-2 py-0.5 text-xs font-semibold text-accent-foreground">
              {subject}
            </span>
          ))}
        </div>
      )}

      {teacher.qualifications.length > 0 && (
        <p className="mt-3 text-xs text-muted-foreground">{teacher.qualifications.join(" · ")}</p>
      )}
    </Link>
  );
}

function Detail({ icon: Icon, value }: { icon: typeof Mail; value: string }) {
  return (
    <div className="flex items-center gap-2 text-muted-foreground">
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span className="truncate text-xs">{value || "Not given"}</span>
    </div>
  );
}
