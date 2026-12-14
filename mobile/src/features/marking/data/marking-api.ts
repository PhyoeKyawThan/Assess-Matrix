import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type { BulkMarks, Feedback, FeedbackInput, MarkbookPage, MarkRecordPage, TransitionReceipt } from "@/shared/api/generated";

async function request<T>(path: string, method = "GET", etag?: string, data?: object) {
  const response = await authenticatedFetch(path, {
    method,
    headers: etag ? { "If-Match": etag } : undefined,
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  return { data: await readJson<T>(response), etag: response.headers.get("ETag") ?? "" };
}

export const markbook = (id: string, page: number) =>
  request<MarkbookPage>(`/assessment-items/${id}/markbook/?page=${page}`);
export const saveMarks = (id: string, etag: string, data: BulkMarks) =>
  request<MarkRecordPage>(`/assessment-items/${id}/marks/bulk/`, "POST", etag, data);
export const loadFeedback = (markId: string) => request<Feedback>(`/assessment-marks/${markId}/feedback/`);
export const saveFeedback = (markId: string, etag: string, data: FeedbackInput) =>
  request<Feedback>(`/assessment-marks/${markId}/feedback/`, "POST", etag, data);
export const transition = (id: string, etag: string, action: "complete" | "release-marks") =>
  request<TransitionReceipt>(`/assessment-items/${id}/${action}/`, "POST", etag, {});
