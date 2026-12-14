import { Directory, File, Paths } from "expo-file-system";
import { shareAsync } from "expo-sharing";

import type { FileRecord } from "@/shared/api/generated";

import { fileResponse } from "./submission-api";

export async function download(file: FileRecord) {
  const response = await fileResponse(file.id);
  const directory = new Directory(Paths.cache, "assessment-downloads", file.id);
  directory.create({ idempotent: true, intermediates: true });
  const local = new File(directory, file.name.replaceAll(/[\\/]/g, "_"));
  local.write(new Uint8Array(await response.arrayBuffer()));
  await shareAsync(local.uri, { mimeType: file.content_type });
}
