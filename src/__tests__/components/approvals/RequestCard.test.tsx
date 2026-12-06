import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { RequestCard } from "@/components/approvals/RequestCard";

const base = {
  name: "Vikram Sen",
  email: "vikram@school.edu",
  requestedAt: "2026-11-02T10:00:00Z",
  rejectLabel: "Decline",
  approveLabel: "Accept Faculty",
};

describe("RequestCard", () => {
  it("offers both decisions while pending and wires them up", () => {
    const onReject = vi.fn();
    const onApprove = vi.fn();
    render(<RequestCard {...base} status="PENDING" busy={false} onReject={onReject} onApprove={onApprove} />);
    fireEvent.click(screen.getByRole("button", { name: /Decline/ }));
    fireEvent.click(screen.getByRole("button", { name: /Accept Faculty/ }));
    expect(onReject).toHaveBeenCalledTimes(1);
    expect(onApprove).toHaveBeenCalledTimes(1);
  });

  it("disables the decisions while one is being saved", () => {
    render(<RequestCard {...base} status="PENDING" busy onReject={vi.fn()} onApprove={vi.fn()} />);
    expect(screen.getByRole("button", { name: /Decline/ })).toBeDisabled();
    expect(screen.getByRole("button", { name: /Accept Faculty/ })).toBeDisabled();
  });

  it("hides the decisions once a request is decided", () => {
    render(<RequestCard {...base} status="APPROVED" busy={false} onReject={vi.fn()} onApprove={vi.fn()} />);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByText("Approved")).toBeInTheDocument();
  });
});
