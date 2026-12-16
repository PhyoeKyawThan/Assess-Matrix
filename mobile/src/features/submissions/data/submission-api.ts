import type { DocumentPickerAsset } from "expo-document-picker";
import { Platform } from "react-native";

import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type {
  AssessmentCategoriesRecord, AssessmentPlansRecord, FileRecord, FileRecordPage, StudentItem, StudentItemPage,
  SubmissionRecord, SubmissionRecordPage, Version, VersionPage,
} from "@/shared/api/generated";

async function get<T>(path: string): Promise<T> {
  return readJson<T>(await authenticatedFetch(path));
}

function itemPath(id: string) {
  return `/assessment-items/${id}`;
}

export const studentItems = (page: number, pageSize = 20) =>
  get<StudentItemPage>(`/me/assessments/?page=${page}&page_size=${pageSize}`);

export async function allStudentItems(): Promise<StudentItem[]> {
  const items: StudentItem[] = [];
  for (let page = 1; ; page++) {
    const result = await studentItems(page, 100);
    items.push(...result.results);
    if (!result.next) return items;
  }
}
export const attachments = (id: string, page = 1) => get<FileRecordPage>(`${itemPath(id)}/attachments/?page=${page}`);
export const submissions = (id: string, page = 1) => get<SubmissionRecordPage>(`${itemPath(id)}/submissions/?page=${page}`);
export const versions = (id: string, page = 1) => get<VersionPage>(`/submissions/${id}/versions/?page=${page}`);

export async function isDraftAssessmentPlan(categoryId: string): Promise<boolean> {
  const category = await get<AssessmentCategoriesRecord>(`/assessment-categories/${categoryId}/`);
  const plan = await get<AssessmentPlansRecord>(`/assessment-plans/${category.assessment_plan_id}/`);
  return plan.state === "DRAFT";
}

function appendFile(body: FormData, key: string, asset: DocumentPickerAsset) {
  if (Platform.OS === "web") {
    if (!asset.file) throw new Error("Choose the file again.");
    body.append(key, asset.file, asset.name);
  } else {
    // React Native FormData accepts URI descriptors for files on the device.
    body.append(key, { uri: asset.uri, name: asset.name, type: asset.mimeType ?? "application/octet-stream" } as unknown as Blob);
  }
}

export async function submitWork(
  itemId: string,
  current: SubmissionRecord | undefined,
  payload: { text: string; link: string; files: DocumentPickerAsset[] },
  key: string,
) {
  const body = new FormData();
  if (payload.text.trim()) body.append("text", payload.text.trim());
  if (payload.link.trim()) body.append("links", payload.link.trim());
  for (const file of payload.files) appendFile(body, "files", file);
  const options = { method: "POST", headers: { "Idempotency-Key": key }, body };
  if (current) {
    return readJson<Version>(await authenticatedFetch(`/submissions/${current.id}/versions/`, options), "files");
  }
  return readJson<SubmissionRecord>(await authenticatedFetch(`${itemPath(itemId)}/submissions/`, options), "files");
}

export async function uploadAttachment(itemId: string, file: DocumentPickerAsset) {
  const body = new FormData();
  appendFile(body, "file", file);
  return readJson<FileRecord>(
    await authenticatedFetch(`${itemPath(itemId)}/attachments/`, { method: "POST", body }),
    "files",
  );
}

export async function fileResponse(id: string): Promise<Response> {
  const response = await authenticatedFetch(`/files/${id}/download/`);
  if (!response.ok) await readJson(response);
  return response;
}
