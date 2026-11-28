import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { DIFFICULTIES } from "@/lib/question-difficulty";
import type { QuestionDifficulty } from "@/types";

interface QuestionMetaFieldsProps {
  idPrefix: string;
  difficulty?: QuestionDifficulty | null;
  category?: string | null;
  onChange: (updates: { difficulty?: QuestionDifficulty | null; category?: string | null }) => void;
}

/** Question bank metadata: difficulty level and a free-form topic category. */
export function QuestionMetaFields({ idPrefix, difficulty, category, onChange }: QuestionMetaFieldsProps) {
  return (
    <>
      <div className="space-y-1.5">
        <Label htmlFor={`${idPrefix}-difficulty`}>Difficulty</Label>
        <Select
          id={`${idPrefix}-difficulty`}
          value={difficulty ?? ""}
          onChange={(e) => onChange({ difficulty: (e.target.value || null) as QuestionDifficulty | null })}
        >
          <option value="">Not set</option>
          {DIFFICULTIES.map((d) => (
            <option key={d.value} value={d.value}>
              {d.label}
            </option>
          ))}
        </Select>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor={`${idPrefix}-category`}>Category / Topic</Label>
        <Input
          id={`${idPrefix}-category`}
          placeholder="e.g. Kinematics, Algebra"
          maxLength={100}
          value={category ?? ""}
          onChange={(e) => onChange({ category: e.target.value })}
        />
      </div>
    </>
  );
}
