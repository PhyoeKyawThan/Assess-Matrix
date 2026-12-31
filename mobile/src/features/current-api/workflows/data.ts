import { Platform } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { File, Paths } from "expo-file-system";
import * as Sharing from "expo-sharing";

import { apiData, apiRequest, idempotencyKey } from "../client";
import type { Page } from "../types";

type Entry = { value: unknown; expires: number };
const cache = new Map<string, Entry>();
const pending = new Map<string, Promise<unknown>>();
const mutationKeys = new Map<string, string>();
let generation = 0;

function invalidateWorkflowReads() {
  generation += 1;
  cache.clear();
  pending.clear();
}

export function clearWorkflowCache() {
  invalidateWorkflowReads();
  mutationKeys.clear();
}

export function peekWorkflow<T>(key: string): T | undefined {
  const value = cache.get(key);
  return value && value.expires > Date.now() ? value.value as T : undefined;
}

export async function loadWorkflow<T>(key: string, load: () => Promise<T>, force = false): Promise<T> {
  if (!force) {
    const cached = peekWorkflow<T>(key);
    if (cached !== undefined) return cached;
    const inFlight = pending.get(key);
    if (inFlight) return inFlight as Promise<T>;
  }
  const current = generation;
  const request = load();
  pending.set(key, request);
  try {
    const value = await request;
    if (current === generation) cache.set(key, { value, expires: Date.now() + 20_000 });
    return value;
  } finally {
    if (pending.get(key) === request) pending.delete(key);
  }
}

export function pagePath(path: string, page = 1, size = 100) {
  return path + (path.includes("?") ? "&" : "?") + `page=${page}&page_size=${size}`;
}

// Use only for a scoped selection/directory endpoint. Pages stay bounded.
export async function listAll<T>(path: string): Promise<T[]> {
  const first = await apiData<Page<T>>(pagePath(path));
  const pages = Math.ceil(first.page.total / first.page.size);
  const rows = [...first.results];
  // Limit concurrent requests to four; avoid a sequential request per page.
  for (let start = 2; start <= pages; start += 4) {
    const slice = await Promise.all(Array.from({ length: Math.min(4, pages - start + 1) }, (_, i) =>
      apiData<Page<T>>(pagePath(path, start + i, first.page.size))));
    for (const page of slice) rows.push(...page.results);
  }
  return rows;
}

export async function writeWorkflow<T>(path: string, method: "POST" | "PATCH" | "PUT" | "DELETE", body: unknown = {}, revision?: number) {
  const payload = JSON.stringify(body);
  // A network-failed retry of the exact same action reuses its request key.
  const fingerprint = JSON.stringify([method, path, revision ?? null, payload]);
  let key = mutationKeys.get(fingerprint);
  if (!key) { key = idempotencyKey("workflow"); mutationKeys.set(fingerprint, key); }
  const headers: Record<string, string> = { "Idempotency-Key": key };
  if (revision !== undefined) headers["If-Match"] = `"${revision}"`;
  const result = await apiData<T>(path, { method, headers, body: payload });
  mutationKeys.delete(fingerprint);
  invalidateWorkflowReads();
  return result;
}

export async function pickWorkbook(fields: Record<string, string>): Promise<FormData | null> {
  const picker = await DocumentPicker.getDocumentAsync({ type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", copyToCacheDirectory: true });
  if (picker.canceled || !picker.assets[0]) return null;
  const asset = picker.assets[0];
  if (!asset.name.toLowerCase().endsWith(".xlsx")) throw new Error("Select an .xlsx workbook.");
  const form = new FormData();
  for (const [key, value] of Object.entries(fields)) form.append(key, value);
  if (Platform.OS === "web") {
    const blob = asset.file ?? await (await fetch(asset.uri)).blob();
    form.append("file", blob, asset.name);
  } else {
    form.append("file", { uri: asset.uri, name: asset.name, type: asset.mimeType || "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" } as unknown as Blob);
  }
  return form;
}

export async function previewWorkbook<T>(path: string, form: FormData) {
  return apiData<T>(path, { method: "POST", headers: { "Idempotency-Key": idempotencyKey("workbook") }, body: form });
}

export async function downloadWorkflow(path: string, filename: string) {
  const response = await apiRequest(path);
  if (!response.ok) throw new Error(`Download failed (${response.status}).`);
  if (Platform.OS === "web") {
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } else {
    const file = new File(Paths.cache, filename);
    file.create({ overwrite: true });
    file.write(new Uint8Array(await response.arrayBuffer()));
    if (await Sharing.isAvailableAsync()) await Sharing.shareAsync(file.uri);
    else throw new Error("File sharing is unavailable on this device.");
  }
}
