import type { FileRecord } from "@/shared/api/generated";

import { fileResponse } from "./submission-api";

export async function download(file: FileRecord) {
  const response = await fileResponse(file.id);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = file.name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
