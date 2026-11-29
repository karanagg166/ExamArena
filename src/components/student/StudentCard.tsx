import Link from "next/link";
import { Phone } from "lucide-react";
import { initialsOf } from "@/components/navbars/nav-config";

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
  return (
    <Link
      href={`/students/${student.id}`}
      className="group block rounded-lg border border-border bg-card p-5 transition-colors duration-150 hover:border-input"
    >
      <div className="flex items-start gap-3">
        <span
          aria-hidden="true"
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-muted text-sm font-semibold text-foreground"
        >
          {initialsOf(student.name)}
        </span>
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-base font-semibold text-foreground group-hover:underline group-hover:decoration-border group-hover:underline-offset-4">
            {student.name}
          </h3>
          <p className="truncate text-sm text-muted-foreground">{student.email}</p>
          {student.schoolName && <p className="truncate text-xs text-muted-foreground">{student.schoolName}</p>}
        </div>
        <div className="shrink-0 text-right text-xs">
          <p className="font-semibold tabular-nums text-foreground">Roll {student.rollNo}</p>
          {student.className && <p className="mt-0.5 text-muted-foreground">{student.className}</p>}
        </div>
      </div>

      {student.phoneNo && (
        <p className="mt-3 flex items-center gap-2 text-xs text-muted-foreground">
          <Phone className="h-3.5 w-3.5" aria-hidden="true" />
          {student.phoneNo}
        </p>
      )}
    </Link>
  );
}
