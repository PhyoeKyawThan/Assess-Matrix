import { Directory, File, Paths } from "expo-file-system";
import { shareAsync } from "expo-sharing";

import { reportResponse, type ExportFormat } from "./publication-api";

export async function downloadReport(id: string, format: ExportFormat) {
  const response = await reportResponse(id, format);
  const directory = new Directory(Paths.cache, "official-assessment-reports");
  directory.create({ idempotent: true, intermediates: true });
  const file = new File(directory, `assessment-results-${id}.${format}`);
  file.write(new Uint8Array(await response.arrayBuffer()));
  try {
    await shareAsync(file.uri, { mimeType: format === "pdf" ? "application/pdf" : "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
  } finally {
    if (file.exists) file.delete();
  }
}
