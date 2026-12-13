import { Platform } from "react-native";

import { apiFetch, initializeCsrf, readJson } from "@/shared/api/client";
import type { WebSession } from "@/shared/api/generated/types.gen";
import {
  clearTokens,
  readTokens,
  writeTokens,
  type TokenPair,
} from "@/shared/storage/token-storage";

import type { User } from "../domain/types";

export async function signIn(
  username: string,
  password: string,
): Promise<{ user: User; tokens: TokenPair | null }> {
  await initializeCsrf();
  const response = await apiFetch("/auth/login/", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
  if (Platform.OS === "web") {
    const session = await readJson<WebSession>(response);
    return { user: session.user, tokens: null };
  }
  const tokens = await readJson<TokenPair>(response);
  await writeTokens(tokens);
  const user = await currentUser(tokens);
  return { user, tokens };
}

export async function currentUser(tokens?: TokenPair | null): Promise<User> {
  return readJson<User>(await apiFetch("/me/", {}, tokens ?? (await readTokens())));
}

export async function restoreSession(): Promise<{
  user: User;
  tokens: TokenPair | null;
}> {
  const tokens = await readTokens();
  if (Platform.OS === "web") {
    const profile = await apiFetch("/me/");
    if (profile.status !== 401) {
      return { user: await readJson<User>(profile), tokens: null };
    }
    await initializeCsrf();
    const response = await apiFetch("/auth/refresh/", { method: "POST" });
    const session = await readJson<WebSession>(response);
    return { user: session.user, tokens: null };
  }
  if (!tokens) throw new Error("No saved session");
  try {
    return { user: await currentUser(tokens), tokens };
  } catch {
    const response = await apiFetch("/auth/refresh/", {
      method: "POST",
      body: JSON.stringify({ refresh: tokens.refresh }),
    });
    const rotated = await readJson<TokenPair>(response);
    await writeTokens(rotated);
    return { user: await currentUser(rotated), tokens: rotated };
  }
}

export async function signOut(tokens: TokenPair | null): Promise<void> {
  await initializeCsrf();
  try {
    const response = await apiFetch("/auth/logout/", {
      method: "POST",
      body: JSON.stringify(tokens ? { refresh: tokens.refresh } : {}),
    });
    if (!response.ok) throw new Error("Could not end the server session.");
  } finally {
    await clearTokens();
  }
}
