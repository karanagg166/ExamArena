import React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import LoginPage from "@/app/(public)/login/page";
import { api } from "@/lib/axios";
import { useAuthStore } from "@/stores/useAuthStore";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/lib/axios", () => ({ api: { post: vi.fn(), get: vi.fn() } }));

const user = (role: string) => ({ id: `u-${role}`, name: "U", email: "u@x.io", role });

async function login() {
  await userEvent.type(screen.getByLabelText(/email/i), "u@x.io");
  await userEvent.type(screen.getByLabelText(/^password/i), "Secret123!");
  await userEvent.click(screen.getByRole("button", { name: /sign in|log in/i }));
}

describe("LoginPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    // a previous anonymous visit leaves the store initialized with no user
    useAuthStore.setState({ user: null, initialized: true, loading: false, error: null });
  });

  it.each([
    ["STUDENT", "/student"],
    ["TEACHER", "/teacher"],
    ["PRINCIPAL", "/principal"],
    ["ADMIN", "/dashboard"],
  ])("sends a %s to %s", async (role, path) => {
    vi.mocked(api.post).mockResolvedValueOnce({ status: 200, data: user(role) });
    render(<LoginPage />);
    await login();
    await waitFor(() => expect(push).toHaveBeenCalledWith(path));
  });

  it("stores the signed-in user so role guards do not bounce back to /login", async () => {
    vi.mocked(api.post).mockResolvedValueOnce({ status: 200, data: user("STUDENT") });
    render(<LoginPage />);
    await login();
    await waitFor(() => expect(useAuthStore.getState().user?.role).toBe("STUDENT"));
    expect(useAuthStore.getState().initialized).toBe(true);
  });

  it("shows the backend error for bad credentials", async () => {
    const err = Object.assign(new Error("401"), {
      isAxiosError: true,
      response: { status: 401, data: { detail: "Invalid email or password" } },
    });
    vi.mocked(api.post).mockRejectedValueOnce(err);
    render(<LoginPage />);
    await login();
    expect(await screen.findByText("Invalid email or password")).toBeInTheDocument();
    expect(push).not.toHaveBeenCalled();
  });

  it("shows a readable message instead of crashing on a 422 validation list", async () => {
    const err = Object.assign(new Error("422"), {
      isAxiosError: true,
      response: {
        status: 422,
        data: { detail: [{ loc: ["body", "email"], msg: "value is not a valid email address" }] },
      },
    });
    vi.mocked(api.post).mockRejectedValueOnce(err);
    render(<LoginPage />);
    await login();
    expect(await screen.findByText(/email address doesn.t look right/i)).toBeInTheDocument();
  });

  it("says the server is unreachable when there is no response", async () => {
    const err = Object.assign(new Error("Network Error"), { isAxiosError: true });
    vi.mocked(api.post).mockRejectedValueOnce(err);
    render(<LoginPage />);
    await login();
    expect(await screen.findByText(/couldn.t reach the exam server/i)).toBeInTheDocument();
  });
});
