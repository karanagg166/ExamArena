"use client";

import type { Teacher } from "@/types/teacher";
import { useRouter } from "next/navigation";

interface TeacherCardProps {
  teacher: Teacher;
}

export default function TeacherCard({ teacher }: TeacherCardProps) {
  const router = useRouter();

  return (
    <div
      onClick={() => router.push(`/teachers/${teacher.id}`)}
      className="group relative overflow-hidden rounded-2xl border border-border bg-card p-5 shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md cursor-pointer"
    >
      <div className="absolute left-0 top-0 h-1 w-full bg-[var(--brand)] opacity-0 transition-opacity duration-200 group-hover:opacity-100" />

      <div className="mb-4 flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-base font-semibold text-foreground">
            {teacher.name}
          </h3>
          <p className="mt-0.5 text-xs text-primary">{teacher.department}</p>
        </div>
        <span className="shrink-0 rounded-full border border-violet-500/30 bg-info-soft px-2.5 py-1 text-xs font-medium text-primary">
          {teacher.experience} yr{teacher.experience !== 1 ? "s" : ""} exp
        </span>
      </div>

      <div className="space-y-2 text-sm">
        <Detail icon="📧" value={teacher.email} />
        <Detail icon="📞" value={teacher.phoneNo} />
      </div>

      {teacher.subjects.length > 0 && (
        <div className="mt-4">
          <p className="mb-1.5 text-[10px] uppercase tracking-wide text-muted-foreground">
            Subjects
          </p>
          <div className="flex flex-wrap gap-1.5">
            {teacher.subjects.map((subject) => (
              <span
                key={subject}
                className="rounded-full border border-indigo-500/30 bg-info-soft px-2 py-0.5 text-xs text-primary"
              >
                {subject}
              </span>
            ))}
          </div>
        </div>
      )}

      {teacher.qualifications.length > 0 && (
        <div className="mt-3">
          <p className="mb-1.5 text-[10px] uppercase tracking-wide text-muted-foreground">
            Qualifications
          </p>
          <div className="flex flex-wrap gap-1.5">
            {teacher.qualifications.map((q) => (
              <span
                key={q}
                className="rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground"
              >
                {q}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function Detail({ icon, value }: { icon: string; value: string }) {
  return (
    <div className="flex items-center gap-2 truncate text-muted-foreground">
      <span className="shrink-0">{icon}</span>
      <span className="truncate text-xs">{value || "-"}</span>
    </div>
  );
}
