import { api } from "@/lib/axios";

export interface StreamCredentials {
  token: string;
  apiKey: string;
}

const STREAM_TOKEN_PATH = "/api/v1/auth/stream-token";
const REFRESH_ATTEMPTS = 3;
const REFRESH_BACKOFF_MS = 1000;

export async function fetchStreamCredentials(): Promise<StreamCredentials> {
  const { data } = await api.get<StreamCredentials>(STREAM_TOKEN_PATH);
  if (!data?.token || !data?.apiKey) {
    throw new Error("Chat authentication tokens are unavailable.");
  }
  return data;
}

/**
 * Token provider for `connectUser`. Stream tokens expire after an hour; when
 * one does, Stream calls the provider again and reconnects. The first call
 * reuses the token fetched with the API key; later calls fetch a fresh one,
 * retrying briefly so a network blip doesn't drop the chat connection.
 */
export function streamTokenProvider(initialToken: string, wait = sleep): () => Promise<string> {
  let pending: string | null = initialToken;
  return async () => {
    if (pending) {
      const token = pending;
      pending = null;
      return token;
    }
    for (let attempt = 1; ; attempt += 1) {
      try {
        return (await fetchStreamCredentials()).token;
      } catch (err) {
        if (attempt >= REFRESH_ATTEMPTS) throw err;
        await wait(REFRESH_BACKOFF_MS * attempt);
      }
    }
  };
}

function sleep(ms: number) {
  return new Promise<void>((resolve) => setTimeout(resolve, ms));
}
