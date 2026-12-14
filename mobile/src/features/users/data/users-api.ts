import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import type { AdminUser, UserCreateWritable, UserPage, UserPatchWritable } from "@/shared/api/generated";

export type UserFilters = {
  search: string;
  role: AdminUser["role"] | "";
  status: "" | "true" | "false";
};

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await authenticatedFetch(path, options);
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const errors = Object.entries(data?.fields ?? {})
      .map(([field, message]) => `${field.replaceAll("_", " ")}: ${message}`);
    throw new Error(errors.join("\n") || data?.detail || "The request could not be completed.");
  }
  return data as T;
}

export function listUsers(filters: UserFilters, page: number): Promise<UserPage> {
  const params = new URLSearchParams({ page: String(page) });
  if (filters.search.trim()) params.set("search", filters.search.trim());
  if (filters.role) params.set("role", filters.role);
  if (filters.status) params.set("is_active", filters.status);
  return request(`/users/?${params.toString()}`);
}

export function createUser(payload: UserCreateWritable): Promise<AdminUser> {
  return request("/users/", { method: "POST", body: JSON.stringify(payload) });
}

export function updateUser(id: string, payload: UserPatchWritable): Promise<AdminUser> {
  return request(`/users/${id}/`, { method: "PATCH", body: JSON.stringify(payload) });
}
