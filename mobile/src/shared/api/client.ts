import { Platform } from "react-native";

import type { TokenPair } from "../storage/token-storage";

const API_URL =
  process.env.EXPO_PUBLIC_API_URL ??
  (Platform.OS === "web" ? "/api/v1" : "http://10.0.2.2:8000/api/v1");

function csrfToken(): string | undefined {
  if (Platform.OS !== "web" || typeof document === "undefined") return undefined;
  return document.cookie
    .split("; ")
    .find((entry) => entry.startsWith("csrftoken="))
    ?.split("=")[1];
}

export async function initializeCsrf(): Promise<void> {
  if (Platform.OS === "web") {
    await fetch(`${API_URL}/auth/csrf/`, { credentials: "include" });
  }
}

export async function apiFetch(
  path: string,
  init: RequestInit = {},
  tokens?: TokenPair | null,
): Promise<Response> {
  const headers = new Headers(init.headers);
  if (!headers.has("Accept")) headers.set("Accept", "application/json");
  if (!headers.has("Content-Type") && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  headers.set("Client-Type", Platform.OS === "web" ? "web" : "mobile");
  if (tokens?.access) headers.set("Authorization", `Bearer ${tokens.access}`);
  const csrf = csrfToken();
  if (csrf) headers.set("X-CSRFToken", decodeURIComponent(csrf));
  return fetch(`${API_URL}${path}`, {
    ...init,
    headers,
    credentials: Platform.OS === "web" ? "include" : "omit",
  });
}

export async function readJson<T>(response: Response, errorField?: string): Promise<T> {
  if (!response.ok) {
    const error = (await response.json().catch(() => null)) as
      | { detail?: string; fields?: Record<string, unknown> }
      | null;
    const fieldErrors = errorField ? error?.fields?.[errorField] : undefined;
    const fieldMessage = typeof fieldErrors === "string" ? fieldErrors
      : Array.isArray(fieldErrors) ? fieldErrors.find((value): value is string => typeof value === "string")
      : undefined;
    throw new Error(fieldMessage ?? error?.detail ?? "The request could not be completed.");
  }
  return response.json() as Promise<T>;
}
