import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";

import { ProctoringSummaryCard } from "@/components/ai/ProctoringSummaryCard";
import { aiApi } from "@/lib/api/ai";

vi.mock("@/lib/api/ai", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/ai")>();
  return { ...actual, aiApi: { proctoringSummary: vi.fn() } };
});

it("loads an advisory summary with deterministic risk level and signal counts", async () => {
  vi.mocked(aiApi.proctoringSummary).mockResolvedValue({
    attemptId: "a1", summary: "Two tab switches early in the attempt.", riskLevel: "MEDIUM",
    signals: [{ type: "TAB_SWITCH", count: 2 }], advisory: true, provider: "stub",
  });
  const user = userEvent.setup();
  render(<ProctoringSummaryCard attemptId="a1" />);
  await user.click(screen.getByRole("button", { name: /summarise signals/i }));
  expect(await screen.findByText("MEDIUM")).toBeInTheDocument();
  expect(screen.getByText("TAB_SWITCH: 2")).toBeInTheDocument();
  expect(screen.getByText(/nothing is penalised automatically/i)).toBeInTheDocument();
  expect(aiApi.proctoringSummary).toHaveBeenCalledWith("a1");
});

it("shows an error message when the summary fails", async () => {
  vi.mocked(aiApi.proctoringSummary).mockRejectedValue({ response: { status: 403, data: { detail: "Not authorized or not found." } } });
  const user = userEvent.setup();
  render(<ProctoringSummaryCard attemptId="a2" />);
  await user.click(screen.getByRole("button", { name: /summarise signals/i }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Not authorized");
});
