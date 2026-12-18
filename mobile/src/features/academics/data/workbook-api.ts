import { authenticatedFetch } from "@/features/auth/data/authenticated-fetch";
import { readJson } from "@/shared/api/client";
import type { AcademicImportPreview, AcademicImportReceipt } from "@/shared/api/generated/types.gen";

import { workbookMime, type Term } from "../domain/workbook";

export type WorkbookFile = { name: string; file: File } | { name: string; uri: string };

export async function getImports() {
  return readJson<AcademicImportReceipt[]>(await authenticatedFetch("/academic-imports/"));
}

export async function getTemplate() {
  const response = await authenticatedFetch("/academic-imports/template/", { headers: { Accept: workbookMime } });
  if (!response.ok) throw new Error("Could not download the workbook.");
  return response;
}

export function uploadWorkbook(file: WorkbookFile, term: Term): Promise<AcademicImportPreview>;
export function uploadWorkbook(file: WorkbookFile, term: Term, token: string): Promise<AcademicImportReceipt>;
export async function uploadWorkbook(file: WorkbookFile, term: Term, token?: string) {
  const body = new FormData();
  body.append("term", String(term));
  body.append("file", "file" in file ? file.file : {
    uri: file.uri, name: file.name, type: workbookMime,
  } as unknown as Blob);
  if (token) body.append("preview_token", token);
  const action = token ? "commit" : "preview";
  const response = await authenticatedFetch("/academic-imports/" + action + "/", { method: "POST", body });
  return readJson<AcademicImportPreview | AcademicImportReceipt>(response, "file");
}
