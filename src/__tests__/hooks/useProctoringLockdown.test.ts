import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderHook } from "@testing-library/react";
import { useProctoring } from "@/hooks/useProctoring";

vi.mock("@/lib/axios", () => ({
  api: { post: vi.fn().mockResolvedValue({ data: { warningCount: 1 } }) },
}));

function dispatchClipboard(type: "copy" | "cut" | "paste") {
  const event = new Event(type, { bubbles: true, cancelable: true });
  document.body.dispatchEvent(event);
  return event.defaultPrevented;
}

describe("useProctoring lockdown", () => {
  beforeEach(() => vi.clearAllMocks());

  it("blocks copy, cut and paste while the exam is active", () => {
    renderHook(() => useProctoring({ onWarning: vi.fn(), onAutoSubmit: vi.fn(), enabled: true }));
    expect(dispatchClipboard("copy")).toBe(true);
    expect(dispatchClipboard("cut")).toBe(true);
    // regression: paste (menu/drag paths) was not blocked, only Ctrl+V keydown
    expect(dispatchClipboard("paste")).toBe(true);
  });

  it("does not block the clipboard once the exam is disabled", () => {
    renderHook(() => useProctoring({ onWarning: vi.fn(), onAutoSubmit: vi.fn(), enabled: false }));
    expect(dispatchClipboard("paste")).toBe(false);
  });

  it("auto-submits a resumed attempt that already reached the warning limit", () => {
    const onAutoSubmit = vi.fn();
    const { rerender } = renderHook(
      ({ count, enabled }) =>
        useProctoring({ maxWarnings: 3, initialWarningCount: count, onWarning: vi.fn(), onAutoSubmit, enabled }),
      { initialProps: { count: 0, enabled: false } },
    );
    expect(onAutoSubmit).not.toHaveBeenCalled();
    rerender({ count: 3, enabled: true });
    expect(onAutoSubmit).toHaveBeenCalledTimes(1);
    rerender({ count: 3, enabled: true });
    expect(onAutoSubmit).toHaveBeenCalledTimes(1);
  });

  it("does not auto-submit a resumed attempt below the limit", () => {
    const onAutoSubmit = vi.fn();
    renderHook(() =>
      useProctoring({ maxWarnings: 3, initialWarningCount: 2, onWarning: vi.fn(), onAutoSubmit, enabled: true }),
    );
    expect(onAutoSubmit).not.toHaveBeenCalled();
  });
});
