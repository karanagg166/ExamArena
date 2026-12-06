import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/lib/axios";
import { fetchStreamCredentials, streamTokenProvider } from "@/lib/stream-token";

vi.mock("@/lib/axios", () => ({ api: { get: vi.fn() } }));

const noWait = () => Promise.resolve();

describe("stream token", () => {
  beforeEach(() => vi.clearAllMocks());

  it("rejects a response without a token or API key", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: { token: "", apiKey: "k" } });
    await expect(fetchStreamCredentials()).rejects.toThrow(/unavailable/);
  });

  it("hands out the initial token first, then fetches a fresh one on expiry", async () => {
    vi.mocked(api.get).mockResolvedValue({ data: { token: "fresh", apiKey: "k" } });
    const provide = streamTokenProvider("initial", noWait);

    await expect(provide()).resolves.toBe("initial");
    expect(api.get).not.toHaveBeenCalled();
    await expect(provide()).resolves.toBe("fresh");
    expect(api.get).toHaveBeenCalledWith("/api/v1/auth/stream-token");
  });

  it("retries a failed refresh before giving up", async () => {
    vi.mocked(api.get)
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce({ data: { token: "after-retry", apiKey: "k" } });
    const provide = streamTokenProvider("initial", noWait);
    await provide();

    await expect(provide()).resolves.toBe("after-retry");
    expect(api.get).toHaveBeenCalledTimes(2);
  });

  it("surfaces the error after three failed refreshes", async () => {
    vi.mocked(api.get).mockRejectedValue(new Error("offline"));
    const provide = streamTokenProvider("initial", noWait);
    await provide();

    await expect(provide()).rejects.toThrow("offline");
    expect(api.get).toHaveBeenCalledTimes(3);
  });
});
