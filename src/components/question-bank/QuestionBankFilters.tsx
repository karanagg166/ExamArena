import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { DIFFICULTIES } from "@/lib/question-difficulty";
import type { QuestionBankFilters as Filters } from "@/lib/api/question-bank";
import type { QuestionDifficulty, QuestionType } from "@/types";

const TYPES: { value: QuestionType; label: string }[] = [
  { value: "MULTIPLE_CHOICE", label: "Multiple choice" },
  { value: "MULTIPLE_SELECT", label: "Multiple select" },
  { value: "TRUE_FALSE", label: "True / False" },
  { value: "SHORT_ANSWER", label: "Short answer" },
  { value: "ESSAY", label: "Essay" },
];

interface QuestionBankFiltersProps {
  filters: Filters;
  categories: string[];
  onChange: (filters: Filters) => void;
}

export function QuestionBankFilters({ filters, categories, onChange }: QuestionBankFiltersProps) {
  const set = (patch: Partial<Filters>) => onChange({ ...filters, ...patch });
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      <div className="space-y-1.5">
        <Label htmlFor="bank-search">Search</Label>
        <Input
          id="bank-search"
          placeholder="Question text..."
          value={filters.search ?? ""}
          onChange={(e) => set({ search: e.target.value })}
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="bank-difficulty">Difficulty</Label>
        <Select
          id="bank-difficulty"
          value={filters.difficulty ?? ""}
          onChange={(e) => set({ difficulty: e.target.value as QuestionDifficulty | "" })}
        >
          <option value="">Any difficulty</option>
          {DIFFICULTIES.map((d) => (
            <option key={d.value} value={d.value}>{d.label}</option>
          ))}
        </Select>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="bank-category">Category</Label>
        <Select id="bank-category" value={filters.category ?? ""} onChange={(e) => set({ category: e.target.value })}>
          <option value="">Any category</option>
          {categories.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </Select>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="bank-type">Type</Label>
        <Select
          id="bank-type"
          value={filters.questionType ?? ""}
          onChange={(e) => set({ questionType: e.target.value as QuestionType | "" })}
        >
          <option value="">Any type</option>
          {TYPES.map((t) => (
            <option key={t.value} value={t.value}>{t.label}</option>
          ))}
        </Select>
      </div>
    </div>
  );
}
