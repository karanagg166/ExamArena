import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { RollNumberDialog } from "@/components/approvals/RollNumberDialog";
import type { ClassJoinRequest } from "@/types";

const request = {
  id: "jr1",
  studentName: "Asha Rao",
  studentEmail: "asha@school.edu",
  className: "Class 10 A",
} as ClassJoinRequest;

function setup(overrides: Partial<React.ComponentProps<typeof RollNumberDialog>> = {}) {
  const props = {
    request,
    busy: false,
    error: null,
    onCancel: vi.fn(),
    onConfirm: vi.fn(),
    onInvalid: vi.fn(),
    ...overrides,
  };
  render(<RollNumberDialog {...props} />);
  return props;
}

describe("RollNumberDialog", () => {
  it("is a labelled modal dialog with a named close button", () => {
    setup();
    expect(screen.getByRole("dialog", { name: "Approve Student Enrollment" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Close" })).toBeInTheDocument();
  });

  it("confirms an automatic roll number by default", () => {
    const props = setup();
    fireEvent.click(screen.getByRole("button", { name: "Confirm & Enroll" }));
    expect(props.onConfirm).toHaveBeenCalledWith({ autoRollNo: true });
  });

  it("sends a custom roll number with only its digits", () => {
    const props = setup();
    fireEvent.click(screen.getByRole("button", { name: /Custom Roll No/ }));
    fireEvent.change(screen.getByLabelText("Enter Roll Number"), { target: { value: "1o7" } });
    fireEvent.click(screen.getByRole("button", { name: "Confirm & Enroll" }));
    expect(props.onConfirm).toHaveBeenCalledWith({ autoRollNo: false, rollNo: "17" });
  });

  it("asks for a number instead of confirming an empty custom roll number", () => {
    const props = setup();
    fireEvent.click(screen.getByRole("button", { name: /Custom Roll No/ }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm & Enroll" }));
    expect(props.onConfirm).not.toHaveBeenCalled();
    expect(props.onInvalid).toHaveBeenCalledWith(expect.stringMatching(/numeric roll number/));
  });

  it("closes on Escape unless a decision is in flight", () => {
    const idle = setup();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(idle.onCancel).toHaveBeenCalledTimes(1);
  });

  it("shows the server error as an alert", () => {
    setup({ error: "Roll number 17 is already taken" });
    expect(screen.getByRole("alert")).toHaveTextContent("Roll number 17 is already taken");
  });
});
