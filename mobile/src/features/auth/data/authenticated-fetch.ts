import { apiFetch } from "@/shared/api/client";
import { readTokens } from "@/shared/storage/token-storage";

import { restoreSession } from "./auth-api";

let refresh: ReturnType<typeof restoreSession> | undefined;

export async function authenticatedFetch(path: string, options?: RequestInit): Promise<Response> {
  const response = await apiFetch(path, options, await readTokens());
  if (response.status !== 401) return response;
  refresh ??= restoreSession().finally(() => { refresh = undefined; });
  const session = await refresh;
  return apiFetch(path, options, session.tokens);
}
