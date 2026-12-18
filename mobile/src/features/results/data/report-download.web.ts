import { reportResponse, type ExportFormat } from "./publication-api";

export async function downloadReport(id: string, format: ExportFormat) {
  const response = await reportResponse(id, format);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = `assessment-results-${id}.${format}`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
