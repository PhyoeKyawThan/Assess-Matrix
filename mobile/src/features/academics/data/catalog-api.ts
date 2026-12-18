import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import type { EnrollmentStudentOptionPage, TransitionReceipt } from "@/shared/api/generated";

import type { CatalogResource } from "../domain/catalog";
import { cohortParams } from "../domain/teaching";

export type CatalogRow = { id: string } & Record<string, string | number | boolean | string[] | null>;
export type CatalogPayload = Record<string, string | number | boolean | string[]>;
type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] };

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await authenticatedFetch(path, options);
  const data = await response.json();
  if (!response.ok) {
    const fieldErrors = Object.entries(data.fields ?? {})
      .map(([name, errors]) => `${name.replaceAll("_", " ")}: ${errors}`);
    throw new Error(fieldErrors.length ? fieldErrors.join("\n") : data.detail ?? "Request failed.");
  }
  return data as T;
}

function catalogPage<T>(resource: CatalogResource, page: number, size: number): Promise<Page<T>> {
  return request(`/${resource}/?page=${page}&page_size=${size}`);
}

export function listCatalog(
  resource: CatalogResource, page = 1, size = 20, section = "",
): Promise<Page<CatalogRow>> {
  if (resource === "semester-enrollments" && section.trim()) {
    const params = new URLSearchParams({ page: String(page), page_size: String(size) });
    cohortParams(params, "", section);
    return request(`/semester-enrollments/?${params.toString()}`);
  }
  return catalogPage(resource, page, size);
}

export function searchEnrollmentStudents(search: string): Promise<EnrollmentStudentOptionPage> {
  return request(`/semester-enrollments/student-options/?search=${encodeURIComponent(search)}&page_size=8`);
}

export async function listChoices<T = CatalogRow>(resource: CatalogResource): Promise<T[]> {
  const results: T[] = [];
  for (let page = 1; ; page++) {
    const response = await catalogPage<T>(resource, page, 100);
    results.push(...response.results);
    if (!response.next) return results;
  }
}

export function saveCatalog<T = CatalogRow>(
  resource: CatalogResource,
  payload: CatalogPayload,
  id?: string,
): Promise<T> {
  return request(id ? `/${resource}/${id}/` : `/${resource}/`, {
    method: id ? "PATCH" : "POST",
    body: JSON.stringify(payload),
  });
}


export async function deleteSemesterModule(id: string): Promise<void> {
  const response = await authenticatedFetch(`/modules/${id}/`, { method: "DELETE" });
  if (response.status === 204) return;
  const data = await response.json();
  const fieldErrors = Object.entries(data.fields ?? {})
    .map(([name, errors]) => `${name.replaceAll("_", " ")}: ${errors}`);
  throw new Error(fieldErrors.length ? fieldErrors.join("\n") : data.detail ?? "Request failed.");
}

export function applyDecision(id: string, payload: CatalogPayload): Promise<CatalogRow> {
  return request(`/progression-decisions/${id}/apply/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function transitionAssessment(
  resource: "assessment-plans" | "assessment-items",
  id: string,
  action: "publish" | "revise" | "close",
  reason?: string,
): Promise<TransitionReceipt> {
  return request(`/${resource}/${id}/${action}/`, {
    method: "POST",
    body: JSON.stringify(reason === undefined ? {} : { reason }),
  });
}
