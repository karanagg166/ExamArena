import { useState } from "react";
import {
  Search,
  SlidersHorizontal,
  X,
  Hash,
  User,
  Building2,
  RotateCcw,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { GlassCard } from "@/components/ui/glass-card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";

export interface FilterState {
  name: string;
  code: string;
  type: string;
  teacherName: string;
  schoolName: string;
  subject: string;
}

interface ExamSearchFiltersProps {
  filters: FilterState;
  setFilters: (filters: FilterState) => void;
  onClear: () => void;
}

export function ExamSearchFilters({
  filters,
  setFilters,
  onClear,
}: ExamSearchFiltersProps) {
  const [isOpenMobile, setIsOpenMobile] = useState(false);

  const handleChange = (
    e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>
  ) => {
    const { name, value } = e.target;
    setFilters({ ...filters, [name]: value });
  };

  const removeFilter = (key: keyof FilterState) => {
    setFilters({ ...filters, [key]: "" });
  };

  const activeFilterEntries = Object.entries(filters).filter(
    ([, val]) => val.trim() !== ""
  );
  const activeCount = activeFilterEntries.length;
  const hasFilters = activeCount > 0;

  return (
    <GlassCard
      padding="none"
      className="overflow-hidden lg:sticky lg:top-6"
    >
      {/* Mobile Toggle Bar */}
      <div className="flex items-center justify-between border-b border-border p-3 lg:hidden">
        <button
          type="button"
          onClick={() => setIsOpenMobile((prev) => !prev)}
          aria-expanded={isOpenMobile}
          className="flex min-h-10 items-center gap-2.5 rounded-md px-1 text-sm font-semibold text-foreground"
        >
          <SlidersHorizontal className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
          <span>Filters</span>
          {hasFilters && (
            <span className="rounded-sm bg-accent px-1.5 text-xs font-semibold text-accent-foreground">
              {activeCount}
            </span>
          )}
        </button>

        <div className="flex items-center gap-2">
          {hasFilters && (
            <button
              type="button"
              onClick={onClear}
              className="flex min-h-10 items-center gap-1 rounded-md px-2 text-xs font-semibold text-muted-foreground hover:bg-muted hover:text-foreground"
            >
              <RotateCcw className="w-3 h-3" /> Clear
            </button>
          )}
          <button
            type="button"
            onClick={() => setIsOpenMobile((prev) => !prev)}
            className="flex h-10 w-10 items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground"
            aria-label={isOpenMobile ? "Hide filters" : "Show filters"}
          >
            {isOpenMobile ? (
              <ChevronUp className="w-4 h-4" />
            ) : (
              <ChevronDown className="w-4 h-4" />
            )}
          </button>
        </div>
      </div>

      {/* Main Filter Content */}
      <div className={`${isOpenMobile ? "block" : "hidden"} space-y-5 p-5 lg:block`}>
        <div className="hidden items-center justify-between lg:flex">
          <h2 className="text-sm font-semibold text-foreground">Filters</h2>
          {hasFilters && (
            <Button type="button" variant="ghost" size="xs" onClick={onClear}>
              <RotateCcw aria-hidden="true" /> Clear all
            </Button>
          )}
        </div>

        {hasFilters && (
          <ul className="flex flex-wrap gap-1.5" aria-label="Active filters">
            {activeFilterEntries.map(([key, val]) => (
              <li
                key={key}
                className="inline-flex items-center gap-1 rounded-sm bg-accent py-0.5 pl-2 pr-0.5 text-xs text-accent-foreground"
              >
                <span>
                  {filterLabels[key as keyof FilterState] ?? key}: <span className="font-semibold">{val}</span>
                </span>
                <button
                  type="button"
                  onClick={() => removeFilter(key as keyof FilterState)}
                  aria-label={`Remove ${filterLabels[key as keyof FilterState] ?? key} filter`}
                  className="rounded-sm p-1 hover:bg-[var(--brand-muted)]"
                >
                  <X className="h-3 w-3" aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        )}

        <div className="space-y-4">
          <Field id="filter-name" label="Exam name" icon={Search}>
            <Input id="filter-name" name="name" placeholder="Search by exam name" value={filters.name} onChange={handleChange} className="pl-9" />
          </Field>
          <Field id="filter-code" label="Exam code" icon={Hash}>
            <Input id="filter-code" name="code" placeholder="e.g. NP008" value={filters.code} onChange={handleChange} className="pl-9 font-mono" />
          </Field>

          <div className="space-y-1.5">
            <Label htmlFor="filter-type">Type</Label>
            <Select id="filter-type" name="type" value={filters.type} onChange={handleChange}>
              <option value="">All types</option>
              <option value="MIDTERM">Midterm</option>
              <option value="FINAL">Final</option>
              <option value="QUIZ">Quiz</option>
              <option value="ASSIGNMENT">Assignment</option>
              <option value="MOCK">Mock test</option>
              <option value="JEE_MAINS">JEE Main</option>
              <option value="NEET">NEET</option>
              <option value="CUSTOM">Other</option>
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="filter-subject">Subject</Label>
            <Select id="filter-subject" name="subject" value={filters.subject} onChange={handleChange}>
              <option value="">All subjects</option>
              <option value="MATHS">Maths</option>
              <option value="SCIENCE">Science</option>
              <option value="HISTORY">History</option>
              <option value="LITERATURE">Literature</option>
              <option value="ART">Art</option>
              <option value="MUSIC">Music</option>
              <option value="PHYSICAL_EDUCATION">Physical education</option>
            </Select>
          </div>

          <Field id="filter-teacher" label="Teacher" icon={User}>
            <Input id="filter-teacher" name="teacherName" placeholder="Teacher’s name" value={filters.teacherName} onChange={handleChange} className="pl-9" />
          </Field>
          <Field id="filter-school" label="School" icon={Building2}>
            <Input id="filter-school" name="schoolName" placeholder="School name" value={filters.schoolName} onChange={handleChange} className="pl-9" />
          </Field>
        </div>
      </div>
    </GlassCard>
  );
}

const filterLabels: Record<keyof FilterState, string> = {
  name: "Name",
  code: "Code",
  type: "Type",
  teacherName: "Teacher",
  schoolName: "School",
  subject: "Subject",
};

function Field({ id, label, icon: Icon, children }: { id: string; label: string; icon: typeof Search; children: React.ReactNode }) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id}>{label}</Label>
      <div className="relative">
        {children}
        <Icon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
      </div>
    </div>
  );
}
