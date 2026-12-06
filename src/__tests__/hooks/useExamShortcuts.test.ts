import { describe, expect, it } from "vitest";
import { resolveExamShortcut } from "@/hooks/useExamShortcuts";

function input(type: string) {
  const el = document.createElement("input");
  el.type = type;
  return el;
}

describe("resolveExamShortcut", () => {
  it("maps option letters, arrows and R", () => {
    expect(resolveExamShortcut({ key: "b" }, 4)).toEqual({ type: "option", index: 1 });
    expect(resolveExamShortcut({ key: "D" }, 4)).toEqual({ type: "option", index: 3 });
    expect(resolveExamShortcut({ key: "ArrowRight" }, 4)).toEqual({ type: "next" });
    expect(resolveExamShortcut({ key: "ArrowLeft" }, 4)).toEqual({ type: "prev" });
    expect(resolveExamShortcut({ key: "r" }, 4)).toEqual({ type: "review" });
  });

  it("ignores letters past the last option", () => {
    expect(resolveExamShortcut({ key: "e" }, 4)).toBeNull();
    expect(resolveExamShortcut({ key: "a" }, 0)).toBeNull();
  });

  it("never fires while typing or with a modifier held", () => {
    expect(resolveExamShortcut({ key: "a", target: document.createElement("textarea") }, 4)).toBeNull();
    expect(resolveExamShortcut({ key: "ArrowRight", target: input("text") }, 4)).toBeNull();
    expect(resolveExamShortcut({ key: "c", ctrlKey: true }, 4)).toBeNull();
    expect(resolveExamShortcut({ key: "r", metaKey: true }, 4)).toBeNull();
  });

  it("leaves arrow keys to radio groups but still accepts letters there", () => {
    expect(resolveExamShortcut({ key: "ArrowRight", target: input("radio") }, 4)).toBeNull();
    expect(resolveExamShortcut({ key: "a", target: input("radio") }, 4)).toEqual({ type: "option", index: 0 });
  });
});
