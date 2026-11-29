"use client";

import { useRouter } from "next/navigation";

export type StudentListItem = {
  id: string;
  userId: string;
  rollNo: string;
  classId: string;
  className?: string | null;
  schoolId: string;
  schoolName?: string | null;
  name: string;
  email: string;
  phoneNo?: string | null;
};

interface StudentCardProps {
  student: StudentListItem;
}

export default function StudentCard({ student }: StudentCardProps) {
  const router = useRouter();

  return (
    <div
      onClick={() => router.push(`/students/${student.id}`)}
      className="group relative overflow-hidden rounded-2xl border border-border bg-card p-5 shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md cursor-pointer"
    >
      {/* top accent bar */}
      <div className="absolute left-0 top-0 h-1 w-full bg-[var(--brand)] opacity-0 transition-opacity duration-200 group-hover:opacity-100" />

      <div className="mb-4 flex items-start justify-between gap-3">
        {/* Avatar initial */}
        <div className="flex items-center gap-3 min-w-0 flex-1">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-info-soft text-sm font-bold text-primary">
            {student.name.charAt(0).toUpperCase()}
          </div>
          <div className="min-w-0">
            <h3 className="truncate text-base font-semibold text-foreground">
              {student.name}
            </h3>
            <p className="mt-0.5 text-xs text-primary truncate">
              {student.email}
            </p>
            {student.schoolName && (
              <p className="mt-0.5 text-[11px] text-muted-foreground truncate font-medium">
                🏫 {student.schoolName}
              </p>
            )}
          </div>
        </div>
        <div className="flex flex-col items-end gap-1">
          <span className="shrink-0 rounded-full border border-violet-500/30 bg-info-soft px-2.5 py-1 text-xs font-medium text-primary">
            Roll #{student.rollNo}
          </span>
          {student.className && (
            <span className="shrink-0 rounded-full border border-indigo-500/30 bg-info-soft px-2 py-0.5 text-[10px] font-medium text-primary">
              {student.className}
            </span>
          )}
        </div>
      </div>

      {student.phoneNo && (
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <span>📞</span>
          <span className="truncate text-xs">{student.phoneNo}</span>
        </div>
      )}
    </div>
  );
}
