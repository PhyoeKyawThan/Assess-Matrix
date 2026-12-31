import { Platform } from "react-native";
import * as SecureStore from "expo-secure-store";

import type { Envelope, Role } from "./types";

// Keep browser requests same-origin so Django session and CSRF cookies work
// through Metro's /api/v2 proxy. Native builds can point at a reachable host.
const API_BASE = Platform.OS === "web"
  ? "/api/v2"
  : process.env.EXPO_PUBLIC_API_URL ?? `http://${Platform.OS === "android" ? "10.0.2.2" : "localhost"}:8000/api/v2`;
const ACCESS_KEY = "assess-matrix.v2.access";
const REFRESH_KEY = "assess-matrix.v2.refresh";
const ROLE_KEY = "assess-matrix.v2.role";

let accessToken: string | null = null;
let refreshToken: string | null = null;
let sessionRole: Role | null = null;
let csrfToken: string | null = null;
let refreshInFlight: Promise<boolean> | null = null;

function cookie(name: string): string | undefined {
  if (Platform.OS !== "web" || typeof document === "undefined") return undefined;
  return document.cookie.split("; ").find((entry) => entry.startsWith(`${name}=`))?.slice(name.length + 1);
}

function currentCsrfToken(): string | null {
  // Django rotates the CSRF cookie during login. The cookie is shared by the
  // browser and is therefore newer than this module's cached bootstrap token.
  const currentCookie = cookie("csrftoken");
  return currentCookie ? decodeURIComponent(currentCookie) : csrfToken;
}

export async function initializeCsrf(): Promise<void> {
  if (Platform.OS !== "web") return;
  const response = await fetch(`${API_BASE}/auth/csrf-token`, { credentials: "include" });
  if (!response.ok) throw new Error("Could not initialize the secure browser session.");
  const body = await response.json() as Envelope<{ csrf_token?: string }>;
  csrfToken = body.data.csrf_token ?? null;
  if (!csrfToken) throw new Error("The server did not return a CSRF token. Refresh the page and try again.");
}

export async function saveSession(role: Role, tokens: { access_token: string | null; refresh_token: string | null }): Promise<void> {
  sessionRole = role;
  accessToken = tokens.access_token;
  refreshToken = tokens.refresh_token;
  if (Platform.OS === "web") {
    window.sessionStorage.setItem(ROLE_KEY, role);
  } else if (accessToken && refreshToken) {
    await Promise.all([
      SecureStore.setItemAsync(ACCESS_KEY, accessToken),
      SecureStore.setItemAsync(REFRESH_KEY, refreshToken),
      SecureStore.setItemAsync(ROLE_KEY, role),
    ]);
  }
}

export async function clearSession(): Promise<void> {
  accessToken = null;
  refreshToken = null;
  sessionRole = null;
  if (Platform.OS === "web") {
    window.sessionStorage.removeItem(ROLE_KEY);
  } else {
    await Promise.all([ACCESS_KEY, REFRESH_KEY, ROLE_KEY].map((key) => SecureStore.deleteItemAsync(key)));
  }
}

export async function restoreStoredSession(): Promise<Role | null> {
  if (Platform.OS === "web") {
    sessionRole = window.sessionStorage.getItem(ROLE_KEY) as Role | null;
  } else {
    const [access, refresh, role] = await Promise.all([
      SecureStore.getItemAsync(ACCESS_KEY), SecureStore.getItemAsync(REFRESH_KEY), SecureStore.getItemAsync(ROLE_KEY),
    ]);
    accessToken = access;
    refreshToken = refresh;
    sessionRole = role as Role | null;
  }
  return sessionRole;
}

export async function apiRequest(path: string, init: RequestInit = {}): Promise<Response> {
  const send = () => {
    const headers = new Headers(init.headers);
    headers.set("Accept", "application/json");
    if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
    const csrf = currentCsrfToken();
    if (csrf && init.method && init.method !== "GET") headers.set("X-CSRFToken", csrf);
    return fetch(`${API_BASE}${path}`, {
      ...init,
      headers,
      credentials: Platform.OS === "web" ? "include" : "omit",
    });
  };
  let response = await send();
  if (response.status === 401 && !path.startsWith("/auth/") && await refreshSession()) response = await send();
  return response;
}

async function refreshSession(): Promise<boolean> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    try {
      const csrf = currentCsrfToken();
      const response = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json", ...(csrf ? { "X-CSRFToken": csrf } : {}) },
        credentials: Platform.OS === "web" ? "include" : "omit",
        body: JSON.stringify(refreshToken ? { refresh_token: refreshToken } : {}),
      });
      if (!response.ok) return false;
      const body = await response.json() as Envelope<{ access_token: string | null; refresh_token: string | null }>;
      accessToken = body.data.access_token;
      refreshToken = body.data.refresh_token ?? refreshToken;
      if (Platform.OS !== "web" && accessToken && refreshToken) {
        await Promise.all([SecureStore.setItemAsync(ACCESS_KEY, accessToken), SecureStore.setItemAsync(REFRESH_KEY, refreshToken)]);
      }
      return true;
    } catch {
      return false;
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
}

export async function apiData<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiRequest(path, init);
  // Successful no-content operations (e.g. logout) have no JSON envelope.
  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null) as { data?: T; error?: { detail?: string; fields?: { field?: string; message?: string }[] } } | null;
  if (!response.ok) {
    const fields = body?.error?.fields;
    const fieldDetail = Array.isArray(fields) ? fields.map(issue => [issue.field, issue.message].filter(Boolean).join(": ")).filter(Boolean).join("; ") : "";
    const detail = [body?.error?.detail, fieldDetail].filter(Boolean).join(" ");
    throw new Error(detail || `Request failed (${response.status}).`);
  }
  if (!body || !("data" in body)) throw new Error("The API returned an unexpected response.");
  return body.data as T;
}

export function jsonBody(value: unknown): RequestInit {
  return { method: "POST", body: JSON.stringify(value) };
}

export function idempotencyKey(prefix: string): string {
  const random = globalThis.crypto?.randomUUID?.().replaceAll("-", "") ?? Math.random().toString(36).slice(2) + Date.now().toString(36);
  return `${prefix}-${random}`.slice(0, 128).padEnd(16, "0");
}

export function apiBaseForDisplay(): string {
  return API_BASE;
}
