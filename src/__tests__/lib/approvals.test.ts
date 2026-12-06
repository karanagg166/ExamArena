import { describe, expect, it } from "vitest";
import { categoryFromTab, cleanRollNo, countPending, filterRequests } from "@/lib/approvals";

const requests = [
  { id: "1", status: "PENDING", name: "Asha Rao", email: "asha@school.edu", dept: "Physics" },
  { id: "2", status: "APPROVED", name: "Vikram Sen", email: "vikram@school.edu", dept: null },
  { id: "3", status: "PENDING", name: "Meera Iyer", email: "meera@school.edu", dept: "Maths" },
];
const fields = (r: (typeof requests)[number]) => [r.name, r.email, r.dept];

describe("approvals helpers", () => {
  it("maps dashboard deep links to categories", () => {
    expect(categoryFromTab("students")).toBe("STUDENT_ENROLLMENT");
    expect(categoryFromTab("teaching")).toBe("TEACHER_CLASS");
    expect(categoryFromTab("faculty")).toBe("TEACHER_SCHOOL");
    expect(categoryFromTab("nonsense")).toBeNull();
    expect(categoryFromTab(null)).toBeNull();
  });

  it("filters by status and searches every field, ignoring empty ones", () => {
    expect(filterRequests(requests, "PENDING", "", fields).map((r) => r.id)).toEqual(["1", "3"]);
    expect(filterRequests(requests, "ALL", "  MATHS ", fields).map((r) => r.id)).toEqual(["3"]);
    expect(filterRequests(requests, "APPROVED", "asha", fields)).toEqual([]);
  });

  it("counts pending requests", () => {
    expect(countPending(requests)).toBe(2);
  });

  it("keeps only the digits of a roll number", () => {
    expect(cleanRollNo(" 10a2 ")).toBe("102");
    expect(cleanRollNo("abc")).toBe("");
  });
});
