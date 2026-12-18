import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type { AnnouncementsInput, AnnouncementsPage, AnnouncementsRecord, OfficialResultPage, ResultSheetPage, ResultSheetSummary } from "@/shared/api/generated";

export type ExportFormat = "xlsx" | "pdf";

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  return readJson(await authenticatedFetch(path, init));
}

export const announcements = (page: number) => json<AnnouncementsPage>(`/announcements/?page=${page}`);
export const prepareAnnouncement = (data: AnnouncementsInput) => json<AnnouncementsRecord>("/announcements/", { method: "POST", body: JSON.stringify(data) });
export const publishAnnouncement = (id: string) => json<AnnouncementsRecord>(`/announcements/${id}/publish/`, { method: "POST", body: "{}" });
export const officialResults = (page: number) => json<OfficialResultPage>(`/me/results/?page=${page}`);

export async function lockedSheets(period: string, semester: number): Promise<ResultSheetSummary[]> {
  const rows: ResultSheetSummary[] = [];
  for (let page = 1; ; page++) {
    const query = new URLSearchParams({ academic_period_id: period, semester: String(semester), status: "LOCKED", page: String(page), page_size: "100" });
    const result = await json<ResultSheetPage>(`/result-sheets/?${query}`);
    rows.push(...result.results);
    if (!result.next) return rows;
  }
}

export async function reportResponse(id: string, format: ExportFormat): Promise<Response> {
  const response = await authenticatedFetch(`/announcements/${id}/export/?file_format=${format}`);
  if (!response.ok) await readJson(response);
  return response;
}
