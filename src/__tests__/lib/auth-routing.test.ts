import { describe, expect, it } from "vitest";
import { roleHomePath } from "@/lib/auth-routing";

describe("roleHomePath", () => {
  it("maps every role to an existing landing route", () => {
    expect(roleHomePath("STUDENT")).toBe("/student");
    expect(roleHomePath("teacher")).toBe("/teacher");
    expect(roleHomePath("PRINCIPAL")).toBe("/principal");
    // regression: admins were sent to the non-existent /admin/profile
    expect(roleHomePath("ADMIN")).toBe("/dashboard");
    expect(roleHomePath(undefined)).toBe("/");
  });
});
