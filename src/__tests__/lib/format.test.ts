import { describe, expect, it } from "vitest";
import { humanizeEnum, humanizeStatus, plural } from "@/lib/format";

describe("humanizeEnum", () => {
  it("turns API enums into sentence case", () => {
    expect(humanizeEnum("PHYSICAL_EDUCATION")).toBe("Physical education");
    expect(humanizeEnum("MIDTERM")).toBe("Midterm");
  });

  it("keeps known acronyms and friendly names", () => {
    expect(humanizeEnum("JEE_MAINS")).toBe("JEE Main");
    expect(humanizeEnum("NEET")).toBe("NEET");
    expect(humanizeEnum("SHORT_ANSWER")).toBe("Short answer");
  });

  it("tolerates missing values (exam payloads without a type)", () => {
    expect(humanizeEnum(undefined)).toBe("");
    expect(humanizeEnum(null)).toBe("");
    expect(humanizeEnum("")).toBe("");
  });
});

describe("humanizeStatus", () => {
  it("names attempt and request states in plain words", () => {
    expect(humanizeStatus("GRADED")).toBe("Marked");
    expect(humanizeStatus("EXPIRED")).toBe("Time ran out");
    expect(humanizeStatus("REJECTED")).toBe("Declined");
    expect(humanizeStatus("SOMETHING_NEW")).toBe("Something new");
  });
});

describe("plural", () => {
  it("picks the singular for exactly one", () => {
    expect(plural(1, "question")).toBe("1 question");
    expect(plural(2, "question")).toBe("2 questions");
    expect(plural(0, "mark")).toBe("0 marks");
  });
});
