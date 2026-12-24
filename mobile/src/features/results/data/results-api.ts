import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type { ResultSheet, ResultSheetPage } from "@/shared/api/generated";

export type ReviewAction = "submit" | "return" | "verify" | "lock";

export async function reviewQueue(page: number, pageSize = 20, filters: Record<string,string> = {}): Promise<ResultSheetPage> {
  const query = Object.entries(filters).filter(([, value]) => value.trim())
    .map(([key, value]) => `&${key}=${encodeURIComponent(value.trim())}`).join("");
  return readJson(await authenticatedFetch(`/result-sheets/?page=${page}&page_size=${pageSize}${query}`));
}

export async function offeringSheet(offeringId: string, ensureDraft: boolean): Promise<ResultSheet> {
  return readJson(await authenticatedFetch(`/module-offerings/${offeringId}/result-sheet/`,
    ensureDraft ? { method: "POST", body: "{}" } : undefined));
}

export async function changeSheet(sheet: ResultSheet, action: ReviewAction, reason?: string): Promise<ResultSheet> {
  return readJson(await authenticatedFetch(`/result-sheets/${sheet.id}/${action}/`, {
    method: "POST", headers: { "If-Match": `"${sheet.revision}"` },
    body: JSON.stringify(action==="submit"?{withdraw:!!sheet.my_ready}:reason === undefined ? {} : { reason }),
  }));
}
