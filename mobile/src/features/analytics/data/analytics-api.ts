import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type { ClassAnalytics, HistoryEntry, HistoryPage, MePerformanceTargetsPage, MePerformanceTargetsRecord, PeriodAnalyticsPage, Progress } from "@/shared/api/generated";

async function json<T>(path: string, options?: RequestInit): Promise<T> {
  return readJson(await authenticatedFetch(path, options));
}

export const history = (page: number, pageSize = 20) =>
  json<HistoryPage>(`/me/academic-history/?page=${page}&page_size=${pageSize}`);

export async function allHistory(): Promise<HistoryEntry[]> {
  const entries: HistoryEntry[] = [];
  for (let page = 1; ; page++) {
    const result = await history(page, 100);
    entries.push(...result.results);
    if (!result.next) return entries;
  }
}
export const progress = (id: string) => json<Progress>(`/me/progress/?module_offering_id=${encodeURIComponent(id)}`);
export const periodAnalytics = (id: string, page: number, search: string) =>
  json<PeriodAnalyticsPage>(`/analytics/academic-periods/${id}/?${new URLSearchParams({ page: String(page), search })}`);
export const offeringAnalytics = (id: string) => json<ClassAnalytics>(`/analytics/module-offerings/${id}/`);

export async function setTarget(id: string, target: string): Promise<MePerformanceTargetsRecord> {
  for (let page = 1; ; page++) {
    const data = await json<MePerformanceTargetsPage>(`/me/performance-targets/?page=${page}`);
    const current = data.results.find((row) => row.module_offering_id === id);
    if (current) return json(`/me/performance-targets/${current.id}/`, {
      method: "PATCH", body: JSON.stringify({ target_percentage: target }),
    });
    if (!data.next) return json("/me/performance-targets/", {
      method: "POST", body: JSON.stringify({ module_offering_id: id, target_percentage: target }),
    });
  }
}
