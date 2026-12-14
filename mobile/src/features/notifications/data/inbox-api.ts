import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type { Dashboard, DeviceReceipt, NotificationPage, Preferences } from "@/shared/api/generated";

async function json<T>(path: string, options?: RequestInit): Promise<T> {
  return readJson(await authenticatedFetch(path, options));
}

export const inbox = (page: number) => json<NotificationPage>(`/notifications/?page=${page}`);
export const preferences = () => json<Preferences>("/me/notification-preferences/");
export const dashboard = () => json<Dashboard>("/dashboard/");
export const savePreferences = (value: Partial<Preferences>) => json<Preferences>("/me/notification-preferences/", {
  method: "PATCH", body: JSON.stringify(value),
});
export const registerDevice = (token: string) => json<DeviceReceipt>("/me/devices/", {
  method: "POST", body: JSON.stringify({ token, platform: "ANDROID" }),
});

export async function readNotice(id?: string): Promise<void> {
  const path = id ? `/notifications/${id}/read/` : "/notifications/read-all/";
  const response = await authenticatedFetch(path, { method: "POST", body: "{}" });
  if (!response.ok) await readJson(response);
}

export async function removeDevice(id: string): Promise<void> {
  const response = await authenticatedFetch(`/me/devices/${id}/`, { method: "DELETE" });
  if (!response.ok && response.status !== 404) await readJson(response);
}
