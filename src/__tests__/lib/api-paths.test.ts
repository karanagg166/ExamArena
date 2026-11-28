import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

function sourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) return name === "__tests__" ? [] : sourceFiles(full);
    return /\.(ts|tsx)$/.test(name) ? [full] : [];
  });
}

describe("frontend API paths", () => {
  const files = sourceFiles(join(process.cwd(), "src"));

  it("never calls a collection route with a trailing slash (forces a 307 redirect)", () => {
    const offenders = files.filter((file) =>
      /["'`]\/api\/v1\/[a-z0-9\-/{}$]*\/(["'`?])/i.test(readFileSync(file, "utf8")),
    );
    expect(offenders).toEqual([]);
  });

  it("does not call backend routes that do not exist", () => {
    const removed = ["/api/v1/exams/student/me/history", "/api/v1/students/user/", "/api/v1/students/class/"];
    const offenders = files.filter((file) => removed.some((path) => readFileSync(file, "utf8").includes(path)));
    expect(offenders).toEqual([]);
  });
});
