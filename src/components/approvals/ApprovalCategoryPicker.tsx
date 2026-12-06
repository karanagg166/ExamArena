import { BookOpen, Building2, GraduationCap, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ApprovalCategory } from "@/lib/approvals";

interface CategoryOption {
  value: ApprovalCategory;
  title: string;
  description: string;
  icon: LucideIcon;
}

const CATEGORIES: CategoryOption[] = [
  {
    value: "TEACHER_SCHOOL",
    title: "Faculty Join Requests",
    description: "Teachers requesting to join your school",
    icon: Building2,
  },
  {
    value: "TEACHER_CLASS",
    title: "Class Teaching Requests",
    description: "Faculty requesting to teach classes",
    icon: BookOpen,
  },
  {
    value: "STUDENT_ENROLLMENT",
    title: "Student Admissions",
    description: "Class enrollment & roll number assignment",
    icon: GraduationCap,
  },
];

interface ApprovalCategoryPickerProps {
  value: ApprovalCategory;
  pendingCounts: Record<ApprovalCategory, number>;
  onChange: (category: ApprovalCategory) => void;
}

export function ApprovalCategoryPicker({ value, pendingCounts, onChange }: ApprovalCategoryPickerProps) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
      {CATEGORIES.map(({ value: option, title, description, icon: Icon }) => {
        const active = option === value;
        const pending = pendingCounts[option];
        return (
          <button
            key={option}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(option)}
            className={cn(
              "p-4 rounded-2xl border text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              active ? "border-primary bg-primary/10" : "border-border bg-card hover:border-primary/40",
            )}
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-xl bg-muted text-primary">
                  <Icon size={18} aria-hidden="true" />
                </div>
                <span className="font-bold text-sm text-foreground">{title}</span>
              </div>
              {pending > 0 && (
                <span className="px-2.5 py-0.5 text-xs rounded-full bg-warning-soft text-warning font-bold">
                  {pending}
                  <span className="sr-only"> pending</span>
                </span>
              )}
            </div>
            <p className="mt-2 text-xs text-muted-foreground">{description}</p>
          </button>
        );
      })}
    </div>
  );
}
