import type { SchoolClass } from "@/types/index";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Copy, Trash2, Check } from "lucide-react";
import { useSchoolClassStore, useAuthStore } from "@/stores";
import { toast } from "sonner";
import { formatDateIST } from "@/lib/date";

interface SchoolClassCardProps {
  schoolClass: SchoolClass;
  basePath?: string;
  showDelete?: boolean;
  isTeacherAssigned?: boolean;
  onRequestJoin?: (classId: string) => void;
}

export default function SchoolClassCard({
  schoolClass,
  basePath = "/principal/school/classes",
  showDelete = false,
  isTeacherAssigned,
  onRequestJoin,
}: SchoolClassCardProps) {
  const user = useAuthStore((s) => s.user);
  const deleteClass = useSchoolClassStore((s) => s.deleteClass);

  const isAssigned = Boolean(
    isTeacherAssigned ||
      (user?.id &&
        schoolClass.teachers?.some(
          (t) => t.userId === user?.id || t.id === user?.id
        ))
  );

  const handleDelete = async (e: React.MouseEvent) => {
    e.stopPropagation();
    if (window.confirm(`Are you sure you want to delete class '${schoolClass.name}'?`)) {
      const success = await deleteClass(schoolClass.id);
      if (success) {
        toast.success(`Class '${schoolClass.name}' deleted successfully`);
      } else {
        toast.error("Failed to delete class");
      }
    }
  };

  const handleCopyCode = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (schoolClass.joinCode) {
      navigator.clipboard.writeText(schoolClass.joinCode);
      toast.success(`Copied join code: ${schoolClass.joinCode}`);
    }
  };

  const handleRequestClick = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (onRequestJoin) {
      onRequestJoin(schoolClass.id);
    }
  };

  const teacherCount = schoolClass.teachers?.length ?? 0;

  return (
    <article className="group relative flex flex-col justify-between rounded-lg border border-border bg-card p-5 transition-colors duration-150 hover:border-input">
      <div>
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h3 className="text-base font-semibold text-foreground">
              {/* The whole card is clickable through this link's stretched hit area. */}
              <Link
                href={`${basePath}/${schoolClass.id}`}
                className="after:absolute after:inset-0 after:rounded-lg group-hover:underline group-hover:decoration-border group-hover:underline-offset-4 focus-visible:outline-none focus-visible:after:outline-2 focus-visible:after:outline-ring"
              >
                {schoolClass.name}
              </Link>
            </h3>
            <p className="mt-0.5 text-xs text-muted-foreground">
              {schoolClass.year && schoolClass.section
                ? `Year ${schoolClass.year} · Section ${schoolClass.section}`
                : schoolClass.schoolName || ""}
              {` · ${teacherCount} teacher${teacherCount !== 1 ? "s" : ""}`}
            </p>
          </div>
          <div className="relative z-10 flex items-center gap-1">
            {schoolClass.joinCode && (
              <button
                type="button"
                onClick={handleCopyCode}
                title="Copy class join code"
                aria-label={`Copy join code ${schoolClass.joinCode}`}
                className="flex h-8 items-center gap-1.5 rounded-sm px-2 font-mono text-xs font-semibold text-foreground hover:bg-muted"
              >
                <Copy className="h-3 w-3 text-muted-foreground" aria-hidden="true" />
                {schoolClass.joinCode}
              </button>
            )}
            {showDelete && (
              <button
                type="button"
                onClick={handleDelete}
                title="Delete class"
                aria-label={`Delete class ${schoolClass.name}`}
                className="flex h-8 w-8 items-center justify-center rounded-sm text-muted-foreground hover:bg-danger-soft hover:text-destructive"
              >
                <Trash2 className="h-4 w-4" aria-hidden="true" />
              </button>
            )}
          </div>
        </div>

        {isAssigned && (
          <p className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-success">
            <Check className="h-3.5 w-3.5" aria-hidden="true" /> You teach this class
          </p>
        )}

        {schoolClass.teachers && schoolClass.teachers.length > 0 ? (
          <ul className="mt-4 divide-y divide-border border-y border-border text-sm">
            {schoolClass.teachers.map((teacher) => (
              <li key={teacher.id} className="flex items-baseline justify-between gap-3 py-2">
                <span className="min-w-0">
                  <span className="block truncate font-medium text-foreground">{teacher.name}</span>
                  <span className="block truncate text-xs text-muted-foreground">
                    {Array.isArray(teacher.subjects) && teacher.subjects.length > 0
                      ? teacher.subjects.join(", ")
                      : teacher.department || "Faculty"}
                  </span>
                </span>
                <span className="shrink-0 text-xs text-muted-foreground">{teacher.experience ?? 0} yrs</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-4 text-xs text-muted-foreground">No teachers assigned yet.</p>
        )}
      </div>

      <div className="mt-4 flex items-center justify-between gap-2 text-xs text-muted-foreground">
        <span>Created {formatDateIST(schoolClass.createdAt)}</span>
        {!isAssigned && onRequestJoin ? (
          <Button type="button" size="xs" onClick={handleRequestClick} className="relative z-10">
            Request to teach
          </Button>
        ) : (
          !isAssigned && <span>Updated {formatDateIST(schoolClass.updatedAt)}</span>
        )}
      </div>
    </article>
  );
}
