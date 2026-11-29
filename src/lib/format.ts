/** Display helpers for enum-like values coming from the API. */

const SPECIAL: Record<string, string> = {
  JEE_MAINS: "JEE Main",
  NEET: "NEET",
  MATHS: "Maths",
  MULTIPLE_CHOICE: "Single choice",
  MULTIPLE_SELECT: "Multiple choice",
  TRUE_FALSE: "True or false",
  SHORT_ANSWER: "Short answer",
  ESSAY: "Long answer",
};

/** `"PHYSICAL_EDUCATION"` → `"Physical education"`; known acronyms keep their case. */
export function humanizeEnum(value: string | null | undefined): string {
  if (!value) return "";
  if (SPECIAL[value]) return SPECIAL[value];
  const words = value.toLowerCase().split(/[_\s]+/).filter(Boolean);
  if (!words.length) return "";
  return [words[0][0].toUpperCase() + words[0].slice(1), ...words.slice(1)].join(" ");
}

/** `1` → `"1 mark"`, `2.5` → `"2.5 marks"`. */
export function plural(n: number, singular: string, pluralForm = `${singular}s`): string {
  return `${n} ${n === 1 ? singular : pluralForm}`;
}

const STATUS: Record<string, string> = {
  GRADED: "Marked",
  SUBMITTED: "Submitted",
  EXPIRED: "Time ran out",
  IN_PROGRESS: "In progress",
  NOT_ATTEMPTED: "Not started",
  PENDING: "Pending",
  APPROVED: "Approved",
  REJECTED: "Declined",
};

/** Attempt and request statuses in plain words. Unknown values are humanized. */
export function humanizeStatus(value: string | null | undefined): string {
  if (!value) return "";
  return STATUS[value] ?? humanizeEnum(value);
}
